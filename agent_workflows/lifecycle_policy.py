"""The lifecycle automation policy predicate (spec ``96neb-muh63``; plan ``31dov-jij72``).

ONE pure predicate, :func:`evaluate_transition`, answers "may this actor perform this lifecycle
transition now?" for every artifact type, so no verb hardcodes its own answer (spec Section 7). It is
keyed on the ``(artifact_type, transition)`` pair written ``<type>:<old>-><new>`` (Section 5.1), reads
authority metadata from ``attention_contract.TRANSITION_AUTHORITY`` (Section 8.2, no parallel table),
and returns exactly one of three verdicts: ``PERMIT``, ``REFUSE`` or ``PERMIT_WITH_ATTESTATION``.

IMPORT DISCIPLINE (Section 7.4, Criterion 1). Stdlib plus ``attention_contract``, ``config`` and
``ipd_schema`` only. NO runner module (``runner_shared``, ``runners.*``, ``run_*``, including
``run_selection_policy``) and NO ``status_set``: both host drivers and ``status_set`` itself consult this
module, so it must sit below all of them. A behavioral test imports it in a fresh interpreter and
checks ``sys.modules``.

PURITY. The caller supplies ``condition_state`` (the artifact's answers to the Section 4.1 POLICY
conditions) and the resolved policy; nothing here reads the filesystem, a TTY, or a run. A
``ConditionState`` field may be a value or a zero-argument accessor; an accessor that raises is
handled per :data:`FAIL_DIRECTIONS` rather than propagated (Section 7.2, Criterion 12).

WHO THE POLICY GOVERNS. A POLICY closure (configured, default, or condition) forbids a transition TO
AUTOMATION (spec Section 2, "POLICY-CLOSED"), so it applies only when ``condition_state.is_automated``.
Invariants, contract-closed refusals of automated actors, configuration errors and TIGHTENING overrides
apply to every caller. ``is_automated`` defaults to True so a caller that forgets to say is treated as
the stricter case.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import (
    Any,
    Callable,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import attention_contract as _ac
from agent_workflows import config as _config
from agent_workflows import ipd_schema as _ipd_schema

# --------------------------------------------------------------------------------------
# Verdicts and closure kinds
# --------------------------------------------------------------------------------------

PERMIT = "PERMIT"
REFUSE = "REFUSE"
PERMIT_WITH_ATTESTATION = "PERMIT_WITH_ATTESTATION"
VERDICTS: Tuple[str, ...] = (PERMIT, REFUSE, PERMIT_WITH_ATTESTATION)

#: No override and no policy setting can open it (spec Section 6.3/6.4).
CLOSURE_CONTRACT = "contract-closed"
#: Closed by configuration, a condition, or a tightening override; a loosening override may open the
#: first two (Section 6.3).
CLOSURE_POLICY = "policy-closed"
#: The configured policy could not be honored (Section 6.1, Criterion 9).
CLOSURE_CONFIG_ERROR = "config-error"
#: A Section 4.1 invariant or the Section 5.4 distinguishability rule refused.
CLOSURE_INVARIANT = "invariant"
#: An override token was malformed, unknown, or named an invariant (Section 4.2).
CLOSURE_INVALID_OVERRIDE = "invalid-override"
#: The transition itself was not expressible (unknown type, empty or unknown status, illegal pair).
CLOSURE_INVALID_INPUT = "invalid-input"
#: An unexpected failure inside the predicate; fails closed.
CLOSURE_INTERNAL = "internal-error"

CLOSURE_KINDS: Tuple[str, ...] = (
    CLOSURE_CONTRACT,
    CLOSURE_POLICY,
    CLOSURE_CONFIG_ERROR,
    CLOSURE_INVARIANT,
    CLOSURE_INVALID_OVERRIDE,
    CLOSURE_INVALID_INPUT,
    CLOSURE_INTERNAL,
)

ALLOW = "allow"
DENY = "deny"

# --------------------------------------------------------------------------------------
# Transition sets (spec Sections 6.4 and 6.5)
# --------------------------------------------------------------------------------------

#: The CLOSED contract-closed enumeration of amended Section 6.4 of specification ``96neb-muh63``
#: (backlog ``24nub-wum69`` moved ``spec:*->implemented`` to policy condition ``C-7`` with a
#: fail-closed ``C-8`` worker-role invariant in ``status_set``). Adding a row is a spec amendment.
#: Each row is a wildcard-source key, evaluated against every legal source for its type.
CONTRACT_CLOSED_TRANSITIONS: Tuple[str, ...] = (
    "ipd:*->approved",
    "spec:*->approved",
)

#: The shipped default fail-closed set (Section 6.5; plan OQ-01). It is exactly the contract-closed set,
#: so nothing `--full-auto` or any other shipped automation performs today is closed on day one
#: (Section 5.2). Listing it here as well as in CONTRACT_CLOSED_TRANSITIONS is the "not redundant"
#: requirement of Section 6.5: one says no override opens them, this says the default posture is closed.
DEFAULT_CLOSED_TRANSITIONS: Tuple[str, ...] = CONTRACT_CLOSED_TRANSITIONS

#: The Section 4.1 POLICY conditions, and NOTHING else (Section 4.2). Each value is the operator-facing
#: description. ``C-5`` and ``C-6`` name only their POLICY halves; their invariant halves are separate
#: keys in INVARIANT_CONDITION_KEYS and can never be configured.
POLICY_CONDITIONS: Mapping[str, str] = {
    "C-1": "an unresolved BLOCKING open question",
    "C-2": "an unresolved NON-BLOCKING open question",
    "C-3": (
        "unfixed review findings BELOW the review_findings_gate threshold (the threshold itself is "
        "config.findings_gate_threshold; a finding AT OR ABOVE it is an invariant floor)"
    ),
    "C-5": "an automated actor ANSWERING a --scope-reason demand",
    "C-6": "a Blocks-Release gate on a WARNED transition (->parked, priority demotion)",
    "C-7": "an automated actor writing a TERMINAL status",
}

#: The default rule for each policy condition when nothing is configured. Matches shipped behavior:
#: only C-1 refuses today (and is waived by --allow-open-questions), so only C-1 defaults to deny.
DEFAULT_CONDITION_RULES: Mapping[str, str] = {
    "C-1": DENY,
    "C-2": ALLOW,
    "C-3": ALLOW,
    "C-5": ALLOW,
    "C-6": ALLOW,
    "C-7": ALLOW,
}

#: Keys naming a Section 4.1 INVARIANT. The configuration reader and the override parser REJECT them,
#: which is how Section 4.2's "MUST NOT be expressible" is enforced. Matched case-insensitively.
INVARIANT_CONDITION_KEYS: Mapping[str, str] = {
    "C-4": "a stale `aw ipd begin` receipt",
    "C-5-DEMAND": "the demand that out-of-scope changes carry --scope-reason",
    "C-6-DONE": "the Blocks-Release gate on ->done",
    "C-8": "the worker/coordinator role and live plan holder",
    "C-9": "a non-empty, parenthesis-free actor",
    "C-10": "nested tool identity",
}

# --------------------------------------------------------------------------------------
# Fail directions (spec Section 7.2, Criterion 12)
# --------------------------------------------------------------------------------------

#: Per branch: the direction it fails in when its input is unreadable or its helper raises, and why.
FAIL_DIRECTIONS: Mapping[str, Tuple[str, str]] = {
    "contract_closed_lookup": (
        "closed",
        "a raising authority lookup could hide a contract-closed transition; refusing is the only "
        "direction that cannot let automation assert human approval",
    ),
    "config_policy_read": (
        "closed",
        "the default is PERMISSIVE, so an unreadable policy treated as absent would silently drop "
        "every maintainer closure (Section 6.1)",
    ),
    "actor_validity_check": (
        "closed",
        "an unattributed or unverifiable actor is not a record (C-9), and distinguishability "
        "(Section 5.4) cannot be shown without it",
    ),
    "c3_findings_floor_check": (
        "closed",
        "the C-3 floor has no override today; failing open would add one",
    ),
    "release_blocker_check": (
        "closed",
        "a gate whose absence lets a release blocker close must fail closed (Section 7.2, C-6)",
    ),
    "policy_condition_check": (
        "closed",
        "a C-1/C-3/C-5/C-7 accessor that raises cannot show the condition is clear, and those "
        "conditions exist to withhold an advance",
    ),
    "override_parse": (
        "closed",
        "an override that cannot be understood must not be guessed at in either direction",
    ),
    "optional_nonblocking_metadata_check": (
        "open",
        "C-2 non-blocking open-question metadata withholds nothing under its default-open posture, "
        "so its absence refuses nothing (as in plan_readiness.approval_refusals); when C-2 is "
        "configured or overridden to deny, the read falls under policy_condition_check instead",
    ),
}

# --------------------------------------------------------------------------------------
# Typed inputs and output
# --------------------------------------------------------------------------------------

Accessor = Union[Any, Callable[[], Any]]


@dataclass(frozen=True)
class ConditionState:
    """The artifact's answers to the policy conditions and invariants, supplied by the caller.

    Every field may be a plain value or a zero-argument callable returning it, so a caller can defer an
    expensive or failure-prone lookup and the predicate can apply its documented fail direction.
    """

    #: The automated-vs-human split (Section 2). Defaults to True: an unspecified caller is automated.
    is_automated: Accessor = True
    #: The caller passed --by-human.
    by_human: Accessor = False
    #: The artifact carries (or the write would add) the human `Approval:` field.
    has_approval_field: Accessor = False
    #: C-1: ids of unresolved blocking open questions (e.g. ``("OQ-02",)``); empty means none.
    blocking_open_questions: Accessor = ()
    #: C-2: ids of unresolved non-blocking open questions.
    nonblocking_open_questions: Accessor = ()
    #: C-3 FLOOR (invariant): an unfixed review finding is at or above the effective threshold.
    review_findings_at_or_above_threshold: Accessor = False
    #: C-3 policy half: count of unfixed review findings BELOW the threshold.
    review_findings_below_threshold: Accessor = 0
    #: C-5 policy half: an automated actor is supplying --scope-reason for out-of-scope changes.
    automated_scope_reason: Accessor = False
    #: C-6 policy half: the transition is a WARNED Blocks-Release transition (->parked, demotion).
    release_blocker_warned: Accessor = False
    #: C-6 invariant half: `check_engine.evaluate_blocking_close` refused this ->done.
    release_gate_close_refused: Accessor = False
    #: C-7: override for whether the target is terminal; None derives it from TRANSITION_AUTHORITY.
    terminal_target: Accessor = None


@dataclass(frozen=True)
class PolicyOverride:
    """Directional command-line overrides: ``--policy-allow`` (loosen) and ``--policy-deny`` (tighten).

    Each token is a transition key (``ipd:reviewed->auto-approved``, ``backlog:*->done``) or a policy
    condition id (``C-1``). When both directions name the same rule, tightening wins (Section 5.3).
    """

    allow: Tuple[str, ...] = ()
    deny: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PolicyVerdict:
    """The single result of :func:`evaluate_transition`."""

    verdict: str
    closure_kind: Optional[str]
    reason: str
    effective_target_status: Optional[str]
    attested_actor: Optional[str]
    effective_overrides: Tuple[str, ...] = ()
    remedy_flag: Optional[str] = None
    transition_key: Optional[str] = None
    diagnostics: Tuple[str, ...] = ()

    @property
    def permitted(self) -> bool:
        return self.verdict != REFUSE


@dataclass(frozen=True)
class TransitionOutcome:
    """Structured result of :func:`perform_policy_transition` (spec ``96neb-muh63`` Section 7.3)."""

    permitted: bool
    site_id: str
    verdict: PolicyVerdict
    closure_kind: Optional[str]
    reason: str
    remedy_flag: Optional[str] = None
    effective_target_status: Optional[str] = None
    effective_overrides: Tuple[str, ...] = ()
    command: Optional[Tuple[str, ...]] = None
    result: Any = None
    used_console_fallback: bool = False


# --------------------------------------------------------------------------------------
# Pair-key helpers (spec Section 5.1)
# --------------------------------------------------------------------------------------

_KEY_RE = re.compile(r"^\s*([a-z]+)\s*:\s*(\*|[a-z][a-z-]*)\s*->\s*([a-z][a-z-]*)\s*$")
_CONDITION_RE = re.compile(r"^C-\d+(?:-[A-Z]+)?$")


def format_transition_key(
    artifact_type: str, current_status: str, target_status: str
) -> str:
    """Render the canonical ``<type>:<old>-><new>`` key (``old`` may be ``*``)."""

    kind = (
        _ac.canonical_artifact_type(artifact_type)
        or (artifact_type or "").strip().lower()
    )
    return f"{kind}:{(current_status or '').strip().lower()}->{(target_status or '').strip().lower()}"


def parse_transition_key(key: Any) -> Optional[Tuple[str, str, str]]:
    """Parse ``<type>:<old>-><new>`` (or ``<type>:*-><new>``) into ``(type, old, new)``, else None.

    Valid only when the type is canonical (a plural resolver name is accepted and normalized), both
    statuses belong to that type's native vocabulary, and the transition is legal for at least one
    source (``attention_contract.transition_legal``). Total: never raises.
    """

    if not isinstance(key, str):
        return None
    match = _KEY_RE.match(key.strip().lower())
    if match is None:
        return None
    kind = _ac.canonical_artifact_type(match.group(1))
    old, new = match.group(2), match.group(3)
    if kind is None:
        return None
    vocab = _ac.ARTIFACT_STATUS_VOCABULARY.get(kind, frozenset())
    if new not in vocab:
        return None
    if old == "*":
        if not any(_ac.transition_legal(kind, src, new) for src in vocab):
            return None
    elif old not in vocab or not _ac.transition_legal(kind, old, new):
        return None
    return kind, old, new


def matches_transition_key(
    key: str, artifact_type: str, current_status: str, target_status: str
) -> bool:
    """True iff ``key`` (exact or wildcard-source) names ``(artifact_type, current -> target)``."""

    parsed = parse_transition_key(key)
    if parsed is None:
        return False
    kind, old, new = parsed
    if kind != _ac.canonical_artifact_type(artifact_type):
        return False
    if new != (target_status or "").strip().lower():
        return False
    return old == "*" or old == (current_status or "").strip().lower()


def _normalize_condition(token: Any) -> Optional[str]:
    if not isinstance(token, str):
        return None
    norm = token.strip().upper()
    return norm if _CONDITION_RE.match(norm) else None


def _resolve_rule(
    rules: Mapping[str, str], kind: str, old: str, new: str
) -> Tuple[Optional[str], Optional[str]]:
    """Return ``(rule, key)`` for the most specific configured key: exact beats wildcard."""

    exact = f"{kind}:{old}->{new}"
    if exact in rules:
        return rules[exact], exact
    wildcard = f"{kind}:*->{new}"
    if wildcard in rules:
        return rules[wildcard], wildcard
    return None, None


def _value(accessor: Accessor) -> Any:
    return accessor() if callable(accessor) else accessor


def _refuse(
    kind: str,
    reason: str,
    *,
    key: Optional[str],
    remedy: Optional[str] = None,
    diagnostics: Sequence[str] = (),
) -> PolicyVerdict:
    return PolicyVerdict(
        verdict=REFUSE,
        closure_kind=kind,
        reason=reason,
        effective_target_status=None,
        attested_actor=None,
        remedy_flag=remedy,
        transition_key=key,
        diagnostics=tuple(diagnostics),
    )


def _fail(
    branch: str, exc: BaseException, key: Optional[str], kind: str
) -> PolicyVerdict:
    direction, why = FAIL_DIRECTIONS[branch]
    return _refuse(
        kind,
        f"{branch} failed ({type(exc).__name__}: {exc}); failing {direction}: {why}",
        key=key,
    )


# Heuristic for Section 8.3's "bare human-looking actor": a human role word, a --by-human marker, an
# email address, or two or more capitalized alphabetic words (a personal name). Automated actors in this
# toolkit carry a tool prefix or a key=value qualifier (`aw oc run model=x`, `review-split`).
_HUMAN_ROLE_WORDS = frozenset(
    ("human", "maintainer", "user", "owner", "me", "operator")
)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PERSONAL_NAME_RE = re.compile(r"^[A-Z][a-z'.]+(?: [A-Z][a-z'.]*)+$")


def actor_is_human_looking(actor: Optional[str]) -> bool:
    """True iff ``actor`` would read as a human's attribution (spec Section 8.3). Total."""

    text = (actor or "").strip()
    if not text:
        return False
    lowered = text.lower()
    if lowered in _HUMAN_ROLE_WORDS or "by-human" in lowered or "by_human" in lowered:
        return True
    return bool(_EMAIL_RE.match(text) or _PERSONAL_NAME_RE.match(text))


# --------------------------------------------------------------------------------------
# The predicate (spec Section 7.1)
# --------------------------------------------------------------------------------------


def evaluate_transition(
    artifact_type: str,
    current_status: str,
    target_status: str,
    condition_state: Optional[ConditionState] = None,
    resolved_policy: Any = None,
    override: Optional[PolicyOverride] = None,
    actor: Optional[str] = None,
) -> PolicyVerdict:
    """Decide one lifecycle transition. Returns exactly one verdict and NEVER raises.

    Order (each step returns on refusal):

    1. CONTRACT-CLOSED (Section 6.4): an automated actor on a contract-closed pair, or ANY loosening
       override naming a contract-closed pair, refuses with ``contract-closed`` regardless of
       configuration errors, policy entries or overrides.
    2. CONFIG-ERROR (Section 6.1): any ``resolved_policy.errors`` refuses, listing each.
    3. INVARIANTS: actor validity (C-9), distinguishability (Section 5.4: no automated --by-human, no
       automated `Approval:`, no `Approval:` outside ``approved``, no bare human-looking automated
       actor), the C-3 floor, and the C-6 ``->done`` gate. No override reaches these.
    4. POLICY: override validation, the transition rule (exact over wildcard, then
       DEFAULT_CLOSED_TRANSITIONS, then permitted), and the policy conditions. Tightening beats
       loosening on the same rule.
    5. ``PERMIT_WITH_ATTESTATION`` for an automated actor or when a loosening override opened a closed
       rule (only effective loosening overrides are recorded, never tightening ones); else ``PERMIT``.

    ``resolved_policy`` is a :class:`config.LifecyclePolicyConfigResult`, a zero-argument callable
    returning one, or None for the shipped default.
    """

    try:
        return _evaluate(
            artifact_type,
            current_status,
            target_status,
            condition_state or ConditionState(),
            resolved_policy,
            override or PolicyOverride(),
            actor,
        )
    except Exception as exc:  # noqa: BLE001 - the predicate must never raise (Section 7.2)
        return _refuse(
            CLOSURE_INTERNAL,
            f"lifecycle policy evaluation failed ({type(exc).__name__}: {exc}); failing closed",
            key=None,
        )


def _evaluate(
    artifact_type: str,
    current_status: str,
    target_status: str,
    state: ConditionState,
    resolved_policy: Any,
    override: PolicyOverride,
    actor: Optional[str],
) -> PolicyVerdict:
    kind = _ac.canonical_artifact_type(artifact_type)
    old = (current_status or "").strip().lower()
    new = (target_status or "").strip().lower()
    key = f"{kind}:{old}->{new}" if kind else None
    if kind is None:
        return _refuse(
            CLOSURE_INVALID_INPUT, f"unknown artifact type {artifact_type!r}", key=None
        )
    if not new or new not in _ac.ARTIFACT_STATUS_VOCABULARY.get(kind, frozenset()):
        return _refuse(
            CLOSURE_INVALID_INPUT,
            f"unknown {kind} target status {target_status!r}",
            key=key,
        )

    try:
        automated = bool(_value(state.is_automated))
    except Exception as exc:  # noqa: BLE001
        return _fail("actor_validity_check", exc, key, CLOSURE_INVARIANT)

    try:
        allow_tokens = tuple(override.allow or ())
        deny_tokens = tuple(override.deny or ())
    except Exception as exc:  # noqa: BLE001
        return _fail("override_parse", exc, key, CLOSURE_INVALID_OVERRIDE)

    # ---- 1. Contract-closed ------------------------------------------------------------------
    try:
        authority = _ac.transition_authority_for(kind, old, new)
        contract_closed = bool(authority.get("contract_closed")) or any(
            matches_transition_key(row, kind, old, new)
            for row in CONTRACT_CLOSED_TRANSITIONS
        )
        override_hits_contract = []
        for token in allow_tokens:
            parsed = parse_transition_key(token)
            if parsed is None:
                continue
            p_kind, p_old, p_new = parsed
            if p_old == "*":
                closed_hit = _ac.transition_authority_for(p_kind, "", p_new).get(
                    "contract_closed"
                )
            else:
                closed_hit = _ac.transition_authority_for(p_kind, p_old, p_new).get(
                    "contract_closed"
                )
            if closed_hit:
                override_hits_contract.append(token)
    except Exception as exc:  # noqa: BLE001
        return _fail("contract_closed_lookup", exc, key, CLOSURE_CONTRACT)

    if contract_closed and automated:
        sibling = authority.get("automated_sibling_status")
        honest = (
            f" The honest automated route is {kind}:{old}->{sibling}."
            if isinstance(sibling, str) and sibling
            else ""
        )
        return _refuse(
            CLOSURE_CONTRACT,
            f"{key} is CONTRACT-CLOSED to automated actors (spec 96neb-muh63 Section 6.4): performing "
            "it would make the record assert a human act no human performed, so no policy setting "
            f"and no override can open it.{honest}",
            key=key,
        )
    if override_hits_contract:
        return _refuse(
            CLOSURE_CONTRACT,
            f"--policy-allow {', '.join(override_hits_contract)} names a CONTRACT-CLOSED transition "
            "(spec 96neb-muh63 Section 6.4); no override can open it",
            key=key,
        )

    # ---- 2. Configuration errors ---------------------------------------------------------------
    try:
        policy = _value(resolved_policy) if resolved_policy is not None else None
        if policy is None:
            policy = _config.default_lifecycle_automation_policy()
        errors = tuple(policy.errors or ())
        configured_transitions: Mapping[str, str] = dict(policy.transitions or {})
        configured_conditions: Mapping[str, str] = dict(policy.conditions or {})
    except Exception as exc:  # noqa: BLE001
        return _fail("config_policy_read", exc, key, CLOSURE_CONFIG_ERROR)
    if errors:
        listed = "; ".join(
            f"{getattr(e, 'location', '?')}: {getattr(e, 'message', e)}" for e in errors
        )
        return _refuse(
            CLOSURE_CONFIG_ERROR,
            f"the lifecycle_automation_policy configuration cannot be honored, so every policy-"
            f"governed transition fails closed until it is fixed: {listed}",
            key=key,
        )

    # ---- 3. Invariants -------------------------------------------------------------------------
    try:
        actor_problem = _ac.actor_refusal(actor)
        by_human = bool(_value(state.by_human))
        has_approval = bool(_value(state.has_approval_field))
        human_looking = actor_is_human_looking(actor)
    except Exception as exc:  # noqa: BLE001
        return _fail("actor_validity_check", exc, key, CLOSURE_INVARIANT)
    if actor_problem is not None:
        return _refuse(
            CLOSURE_INVARIANT, f"actor invalid (C-9): {actor_problem}", key=key
        )
    if automated and by_human:
        return _refuse(
            CLOSURE_INVARIANT,
            "an automated actor may not pass --by-human (spec 96neb-muh63 Sections 5.4 and 8.3)",
            key=key,
        )
    if automated and has_approval:
        return _refuse(
            CLOSURE_INVARIANT,
            "an automated actor may not write the human Approval: field (spec 96neb-muh63 Section 8.3)",
            key=key,
        )
    if has_approval and kind == "ipd" and new not in _ipd_schema.APPROVAL_STATUSES:
        return _refuse(
            CLOSURE_INVARIANT,
            f"the human Approval: field is legal only at status "
            f"{', '.join(sorted(_ipd_schema.APPROVAL_STATUSES))}, not {new!r} "
            "(spec 96neb-muh63 Section 5.4)",
            key=key,
        )
    if automated and human_looking:
        return _refuse(
            CLOSURE_INVARIANT,
            f"automated actor {actor!r} reads as a human's attribution; an automated transition must "
            "record an automated actor string, e.g. 'aw oc run model=<model>' "
            "(spec 96neb-muh63 Section 8.3)",
            key=key,
        )
    try:
        floor_hit = bool(_value(state.review_findings_at_or_above_threshold))
    except Exception as exc:  # noqa: BLE001
        return _fail("c3_findings_floor_check", exc, key, CLOSURE_INVARIANT)
    if floor_hit:
        return _refuse(
            CLOSURE_INVARIANT,
            "an unfixed review finding is at or above the review_findings_gate threshold "
            "(C-3 floor); no override reaches this refusal",
            key=key,
        )
    try:
        release_refused = bool(_value(state.release_gate_close_refused))
    except Exception as exc:  # noqa: BLE001
        return _fail("release_blocker_check", exc, key, CLOSURE_INVARIANT)
    if release_refused:
        return _refuse(
            CLOSURE_INVARIANT,
            "the Blocks-Release gate refuses this ->done (C-6); fix it by HANDOFF, SATISFIED "
            "evidence, or DE-GATING, not by override",
            key=key,
        )

    # ---- 4. Policy and overrides ---------------------------------------------------------------
    allow_conditions = set()
    deny_conditions = set()
    allow_transitions: List[str] = []
    deny_transitions: List[str] = []
    try:
        for direction, tokens in (("allow", allow_tokens), ("deny", deny_tokens)):
            for token in tokens:
                cond = _normalize_condition(token)
                if cond is not None:
                    if cond in INVARIANT_CONDITION_KEYS:
                        return _refuse(
                            CLOSURE_INVALID_OVERRIDE,
                            f"--policy-{direction} {token} names a Section 4.1 INVARIANT "
                            f"({INVARIANT_CONDITION_KEYS[cond]}); invariants accept no override",
                            key=key,
                        )
                    if cond not in POLICY_CONDITIONS:
                        return _refuse(
                            CLOSURE_INVALID_OVERRIDE,
                            f"--policy-{direction} {token} is not a policy condition; known: "
                            f"{', '.join(POLICY_CONDITIONS)}",
                            key=key,
                        )
                    (allow_conditions if direction == "allow" else deny_conditions).add(
                        cond
                    )
                    continue
                if parse_transition_key(token) is None:
                    return _refuse(
                        CLOSURE_INVALID_OVERRIDE,
                        f"--policy-{direction} {token!r} is neither a policy condition id nor a "
                        "'<type>:<old>-><new>' transition key",
                        key=key,
                    )
                (
                    allow_transitions if direction == "allow" else deny_transitions
                ).append(token)
    except Exception as exc:  # noqa: BLE001
        return _fail("override_parse", exc, key, CLOSURE_INVALID_OVERRIDE)

    effective: List[str] = []
    diagnostics: List[str] = []

    deny_hit = [
        t for t in deny_transitions if matches_transition_key(t, kind, old, new)
    ]
    if deny_hit:
        return _refuse(
            CLOSURE_POLICY,
            f"{key} is closed by the tightening override --policy-deny {deny_hit[0]}",
            key=key,
        )
    if automated:
        rule, rule_key = _resolve_rule(configured_transitions, kind, old, new)
        if rule is None:
            default_hit = [
                row
                for row in DEFAULT_CLOSED_TRANSITIONS
                if matches_transition_key(row, kind, old, new)
            ]
            if default_hit:
                rule, rule_key = DENY, default_hit[0]
        if rule == DENY:
            allow_hit = [
                t
                for t in allow_transitions
                if matches_transition_key(t, kind, old, new)
            ]
            if not allow_hit:
                return _refuse(
                    CLOSURE_POLICY,
                    f"{key} is POLICY-CLOSED to automated actors by lifecycle_automation_policy "
                    f"rule {rule_key}; a recorded loosening override may open it",
                    key=key,
                    remedy=f"--policy-allow {key}",
                )
            effective.append(allow_hit[0])

    def _condition(cond: str, present: bool) -> Optional[PolicyVerdict]:
        if not present:
            return None
        if cond in deny_conditions:
            return _refuse(
                CLOSURE_POLICY,
                f"{key} is closed by the tightening override --policy-deny {cond} "
                f"({POLICY_CONDITIONS[cond]})",
                key=key,
            )
        if not automated:
            return None
        rule = configured_conditions.get(cond, DEFAULT_CONDITION_RULES[cond])
        if rule != DENY:
            return None
        if cond in allow_conditions:
            effective.append(cond)
            return None
        return _refuse(
            CLOSURE_POLICY,
            f"{key} is POLICY-CLOSED to automated actors by condition {cond} "
            f"({POLICY_CONDITIONS[cond]}); a recorded loosening override may open it",
            key=key,
            remedy=f"--policy-allow {cond}",
        )

    def _rule_closes(cond: str) -> bool:
        if cond in deny_conditions:
            return True
        return (
            automated
            and configured_conditions.get(cond, DEFAULT_CONDITION_RULES[cond]) == DENY
        )

    try:
        blocking = tuple(_value(state.blocking_open_questions) or ())
        below = _value(state.review_findings_below_threshold) or 0
        scope_reason = bool(_value(state.automated_scope_reason))
        terminal_override = _value(state.terminal_target)
    except Exception as exc:  # noqa: BLE001
        return _fail("policy_condition_check", exc, key, CLOSURE_POLICY)
    terminal = (
        bool(terminal_override)
        if terminal_override is not None
        else bool(authority.get("terminal"))
    )

    try:
        nonblocking = tuple(_value(state.nonblocking_open_questions) or ())
    except Exception as exc:  # noqa: BLE001
        if _rule_closes("C-2"):
            return _fail("policy_condition_check", exc, key, CLOSURE_POLICY)
        nonblocking = ()
        diagnostics.append(
            f"C-2 metadata unavailable ({type(exc).__name__}); failing open per "
            "FAIL_DIRECTIONS['optional_nonblocking_metadata_check']"
        )

    try:
        warned = bool(_value(state.release_blocker_warned))
    except Exception as exc:  # noqa: BLE001
        return _fail("release_blocker_check", exc, key, CLOSURE_POLICY)

    for cond, present in (
        ("C-1", bool(blocking)),
        ("C-2", bool(nonblocking)),
        ("C-3", bool(below)),
        ("C-5", scope_reason and automated),
        ("C-6", warned),
        ("C-7", terminal and automated),
    ):
        refusal = _condition(cond, present)
        if refusal is not None:
            if cond == "C-1":
                refusal = replace(
                    refusal, reason=f"{refusal.reason} [{', '.join(blocking)}]"
                )
            return refusal

    if nonblocking:
        diagnostics.append(
            f"C-2: non-blocking open questions present: {', '.join(nonblocking)}"
        )
    if warned:
        diagnostics.append("C-6: this transition carries a Blocks-Release warning")

    # ---- 5. Permit -----------------------------------------------------------------------------
    recorded = tuple(dict.fromkeys(effective))
    base_actor = (actor or "").strip()
    attested = base_actor + "".join(f", --policy-allow {tok}" for tok in recorded)
    if recorded or automated:
        return PolicyVerdict(
            verdict=PERMIT_WITH_ATTESTATION,
            closure_kind=None,
            reason=(
                f"{key} permitted with attestation"
                + (
                    f"; opened by {', '.join(recorded)}"
                    if recorded
                    else "; automated actor"
                )
            ),
            effective_target_status=new,
            attested_actor=attested,
            effective_overrides=recorded,
            transition_key=key,
            diagnostics=tuple(diagnostics),
        )
    return PolicyVerdict(
        verdict=PERMIT,
        closure_kind=None,
        reason=f"{key} permitted",
        effective_target_status=new,
        attested_actor=base_actor,
        transition_key=key,
        diagnostics=tuple(diagnostics),
    )


def is_automated_sibling_status(artifact_type: str, status: str) -> bool:
    """True iff ``status`` is the automated ready-to-execute tier (``auto-approved``), via ``ipd_schema``."""

    return (
        _ac.canonical_artifact_type(artifact_type) == "ipd"
        and status in _ipd_schema.READY_TO_EXECUTE
        and status not in _ipd_schema.APPROVAL_STATUSES
    )


# --------------------------------------------------------------------------------------
# The automated-transition inventory (spec Sections 3 and 3.10, Criteria 4 and 14)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class AutomatedTransitionSite:
    """One automated lifecycle-status write in this package, carried as data (Criterion 4)."""

    site_id: str
    module: str
    symbol: str
    artifact_type: str
    transitions: Tuple[str, ...]
    actor_shape: str
    spec_ref: str
    live: bool = True


@dataclass(frozen=True)
class ExcludedOperation:
    """An operation the exhaustiveness search finds that is deliberately NOT a policy-governed site."""

    operation_id: str
    module: str
    symbol: str
    reason: str


#: Every automated lifecycle-status write found by the Section 3.9 searches (re-run with `argv_builder(`
#: added, Section 3.9 limit 2) at HEAD `6249c9c8a`, re-verified at `4ea3f09a5` and `09ce37400`. The
#: `site_id`s are consumed verbatim by plans `39jox-yih87` and `54rus-hug83`.
AUTOMATED_TRANSITION_INVENTORY: Tuple[AutomatedTransitionSite, ...] = (
    AutomatedTransitionSite(
        "full_auto.set_plan_approved",
        "agent_workflows.runner_shared",
        "set_plan_approved",
        "ipd",
        ("ipd:reviewed->auto-approved",),
        "aw <host> run --full-auto",
        "96neb-muh63 3.1 (queue-build and post-review sites, plus the queue re-dispatch)",
    ),
    AutomatedTransitionSite(
        "runner.driver_finalize",
        "agent_workflows.runner_shared",
        "driver_finalize",
        "ipd",
        ("ipd:*->executed",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.3",
    ),
    AutomatedTransitionSite(
        "runner.retire_orchestrator",
        "agent_workflows.runner_shared",
        "dispatch_orchestrator_item",
        "ipd",
        ("ipd:*->executed",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.6 (via ipd_lifecycle.retire_orchestrator)",
    ),
    AutomatedTransitionSite(
        "runner.close_backlog_item",
        "agent_workflows.runner_shared",
        "close_backlog_item",
        "backlog",
        ("backlog:open->done", "backlog:blocked->done", "backlog:graduated->done"),
        "aw <host> run model=<model>",
        "96neb-muh63 3.4 and 3.10 A-5",
    ),
    AutomatedTransitionSite(
        "runner.spec_implementing",
        "agent_workflows.runner_shared",
        "execute_item_core",
        "spec",
        ("spec:approved->implementing",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.10 A-1",
    ),
    AutomatedTransitionSite(
        "runner.backlog_graduated",
        "agent_workflows.runner_shared",
        "execute_item_core",
        "backlog",
        ("backlog:open->graduated",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.10 A-2",
    ),
    AutomatedTransitionSite(
        "runner.backlog_rollback_open",
        "agent_workflows.runner_shared",
        "execute_item_core",
        "backlog",
        ("backlog:graduated->open",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.10 A-3 (reversal)",
    ),
    AutomatedTransitionSite(
        "runner.review_orchestrator_demote",
        "agent_workflows.runner_shared",
        "handle_review_orchestrator_readiness",
        "ipd",
        ("ipd:reviewed->to-review",),
        "aw <host> run model=<model>",
        "96neb-muh63 3.10 A-4 (reversal)",
    ),
    AutomatedTransitionSite(
        "runner.promote_reviewed_plan",
        "agent_workflows.runner_shared",
        "_promote_reviewed_plan",
        "ipd",
        ("ipd:to-review->reviewed",),
        "aw <host> run model=<model>",
        "31dov-jij72 F-03 (landed after 96neb-muh63's ad9213cc6 audit)",
    ),
    AutomatedTransitionSite(
        "runner.rereview_demote",
        "agent_workflows.runner_shared",
        "execute_item_core",
        "ipd",
        (
            "ipd:reviewed->to-review",
            "ipd:approved->to-review",
            "ipd:auto-approved->to-review",
        ),
        "aw <host> run model=<model>",
        "31dov-jij72 F-03 (re-review demotion, reversal)",
    ),
    AutomatedTransitionSite(
        "review_split.retire_original",
        "agent_workflows.review_split",
        "apply_split_graph_and_retire",
        "ipd",
        ("ipd:*->superseded",),
        "review-split",
        "31dov-jij72 F-03 (split retirement)",
    ),
    AutomatedTransitionSite(
        "prompt_run.mark_executed",
        "agent_workflows.prompt_run",
        "run_prompt_command",
        "prompt",
        ("prompt:pending->executed",),
        "aw prompt run runner=<runner>",
        "31dov-jij72 F-03 (--mark-executed)",
    ),
    AutomatedTransitionSite(
        "oc.finalize_orchestrator_legacy",
        "agent_workflows.runners.oc",
        "finalize_orchestrator",
        "ipd",
        ("ipd:*->executed",),
        "aw oc run step=orchestrator-rollup",
        "96neb-muh63 3.6 (callerless sibling, governed if ever wired up)",
        live=False,
    ),
    AutomatedTransitionSite(
        "autoclose.close_backlog_item",
        "agent_workflows.autoclose",
        "close_backlog_autoclose",
        "backlog",
        ("backlog:open->done", "backlog:graduated->done"),
        "aw autoclose run",
        "96neb-muh63 4.1 C-7 and backlog 24nub-wum69 (deterministic backlog auto-closeout)",
    ),
    AutomatedTransitionSite(
        "autoclose.spec_implementing",
        "agent_workflows.autoclose",
        "close_spec_autoclose",
        "spec",
        ("spec:approved->implementing",),
        "aw autoclose run",
        "96neb-muh63 4.1 C-7 and backlog 24nub-wum69 (deterministic spec auto-closeout step 1)",
    ),
    AutomatedTransitionSite(
        "autoclose.spec_implemented",
        "agent_workflows.autoclose",
        "close_spec_autoclose",
        "spec",
        ("spec:implementing->implemented",),
        "aw autoclose run",
        "96neb-muh63 4.1 C-7 and backlog 24nub-wum69 (deterministic spec auto-closeout step 2)",
    ),
)

#: Hits of the exhaustiveness search that are NOT automated lifecycle-status writes, each with why.
INVENTORY_EXCLUDED_OPERATIONS: Tuple[ExcludedOperation, ...] = (
    ExcludedOperation(
        "runner.driver_begin",
        "agent_workflows.runner_shared",
        "driver_begin",
        "aw ipd begin writes the execution-authority receipt, not a status (96neb-muh63 3.2)",
    ),
    ExcludedOperation(
        "runner.perform_coordinator_proposal_file",
        "agent_workflows.runner_shared",
        "perform_coordinator_proposal_file",
        "aw ipd scaffold / aw backlog new CREATE an artifact at its initial status (closed OQ-06)",
    ),
    ExcludedOperation(
        "runner.spec_note",
        "agent_workflows.runner_shared",
        "execute_item_core",
        "aw specs note on an implementing source records a note, not a status write (3.10 A-1)",
    ),
    ExcludedOperation(
        "work_cmd.run_finish",
        "agent_workflows.work_cmd",
        "run_finish",
        "interactive CLI wrapper delegating to status_set, governed through the CLI setter",
    ),
    ExcludedOperation(
        "ipd_lifecycle.finalize_transaction",
        "agent_workflows.ipd_lifecycle",
        "_finalize_transaction",
        "internal transaction helper covered by ipd_lifecycle.finalize and retire_orchestrator",
    ),
    ExcludedOperation(
        "release_readiness.gate_leak_scan",
        "agent_workflows.release_readiness",
        "gate_leak_scan",
        "read-only aw sanitize",
    ),
    ExcludedOperation(
        "release_readiness.gate_ipd_lint",
        "agent_workflows.release_readiness",
        "gate_ipd_lint",
        "read-only aw ipd lint",
    ),
    ExcludedOperation(
        "upgrade_rehearsal.run_install",
        "agent_workflows.upgrade_rehearsal",
        "run_install",
        "sandbox install, no lifecycle status",
    ),
)


def inventory_site(site_id: str) -> Optional[AutomatedTransitionSite]:
    """The inventory row for ``site_id``, or None when the site is not registered."""

    for site in AUTOMATED_TRANSITION_INVENTORY:
        if site.site_id == site_id:
            return site
    return None


def assert_registered_site(site_id: str) -> AutomatedTransitionSite:
    """Return the inventory row for ``site_id`` or raise ValueError fail-closed (Criterion 4)."""

    site = inventory_site(site_id) if isinstance(site_id, str) else None
    if site is None:
        raise ValueError(
            f"unregistered automated transition site_id {site_id!r}; every automated caller must "
            "be listed in AUTOMATED_TRANSITION_INVENTORY (spec 96neb-muh63 Criterion 4)"
        )
    return site


def validate_inventory_completeness(observed_sites: Iterable[str]) -> Tuple[str, ...]:
    """Verify ``observed_sites`` against ``AUTOMATED_TRANSITION_INVENTORY`` and ``INVENTORY_EXCLUDED_OPERATIONS``.

    Pure data validation with zero source-file inspection (``GUIDING_PRINCIPLES.md`` P16).
    Raises ``ValueError`` if either table carries duplicate IDs, if the two tables collide, or if
    any observed site is missing from both tables. Returns the sorted deduplicated tuple of
    validated observed sites on success.
    """

    registered_ids = [s.site_id for s in AUTOMATED_TRANSITION_INVENTORY]
    excluded_ids = [o.operation_id for o in INVENTORY_EXCLUDED_OPERATIONS]
    reg_set = set(registered_ids)
    exc_set = set(excluded_ids)

    problems: List[str] = []
    if len(reg_set) != len(registered_ids):
        dups = sorted({sid for sid in registered_ids if registered_ids.count(sid) > 1})
        problems.append(
            f"duplicate site_id(s) in AUTOMATED_TRANSITION_INVENTORY: {', '.join(dups)}"
        )
    if len(exc_set) != len(excluded_ids):
        dups = sorted({oid for oid in excluded_ids if excluded_ids.count(oid) > 1})
        problems.append(
            f"duplicate operation_id(s) in INVENTORY_EXCLUDED_OPERATIONS: {', '.join(dups)}"
        )
    overlap = sorted(reg_set & exc_set)
    if overlap:
        problems.append(
            f"overlapping ID(s) in AUTOMATED_TRANSITION_INVENTORY and INVENTORY_EXCLUDED_OPERATIONS: {', '.join(overlap)}"
        )

    known = reg_set | exc_set
    validated: List[str] = []
    unlisted: List[str] = []
    for raw in observed_sites:
        token = raw.strip() if isinstance(raw, str) else ""
        if not token or token not in known:
            unlisted.append(repr(raw) if not token else token)
        else:
            validated.append(token)
    if unlisted:
        problems.append(
            "unlisted automated site(s) missing from AUTOMATED_TRANSITION_INVENTORY and "
            f"INVENTORY_EXCLUDED_OPERATIONS: {', '.join(sorted(set(unlisted)))}"
        )
    if problems:
        raise ValueError("; ".join(problems))
    return tuple(sorted(set(validated)))


def _build_transition_sub_args(
    command_prefix: Optional[Sequence[str]],
    effective_target_status: str,
    selector: str,
    *,
    actor: str,
    message: Optional[str],
    repo_root: Union[str, Path],
    commit_flag: Optional[str],
    effective_overrides: Sequence[str],
    deny_overrides: Sequence[str],
    extra_args: Sequence[str],
) -> List[str]:
    """Construct the canonical CLI subcommand argv once for primary and fallback calls."""

    prefix = tuple(command_prefix) if command_prefix is not None else ("set",)
    if prefix == ("ipd", "finalize"):
        sub_args: List[str] = [*prefix, selector, "--actor", actor]
        if commit_flag:
            sub_args.append(commit_flag)
        sub_args.extend(["--dir", str(repo_root)])
        if message is not None:
            sub_args.extend(["-m", message])
    elif prefix in (("specs", "set"), ("backlog", "set")):
        sub_args = [*prefix, selector, "--status", effective_target_status, "--yes"]
        if commit_flag:
            sub_args.append(commit_flag)
        sub_args.extend(["--dir", str(repo_root)])
        if message is not None:
            sub_args.extend(["--message", message])
    elif prefix == ("prompts", "set"):
        sub_args = [*prefix, effective_target_status, selector, "--yes"]
        if commit_flag:
            sub_args.append(commit_flag)
        sub_args.extend(["--dir", str(repo_root)])
        if message is not None:
            sub_args.extend(["--message", message])
    else:
        sub_args = [
            *prefix,
            effective_target_status,
            selector,
            "--actor",
            actor,
            "--yes",
        ]
        if commit_flag:
            sub_args.append(commit_flag)
        sub_args.extend(["--dir", str(repo_root)])
        if message is not None:
            sub_args.extend(["-m", message])

    for tok in effective_overrides:
        sub_args.extend(["--policy-allow", tok])
    for tok in deny_overrides:
        sub_args.extend(["--policy-deny", tok])
    if extra_args:
        sub_args.extend(extra_args)
    return sub_args


def perform_policy_transition(
    site_id: str,
    repo_root: Union[str, Path],
    artifact_type: str,
    current_status: str,
    target_status: str,
    selector: str,
    *,
    actor: str,
    message: Optional[str],
    condition_state: Optional[ConditionState],
    override: Optional[PolicyOverride] = None,
    argv_builder: Callable[[Sequence[str]], List[str]],
    run_checked: Callable[..., Any],
    command_prefix: Optional[Sequence[str]] = None,
    extra_args: Sequence[str] = (),
    commit_flag: Optional[str] = None,
    cwd: Optional[Union[str, Path]] = None,
    allow_console_fallback: bool = False,
    policy_root: Optional[Union[str, Path]] = None,
    resolved_policy: Any = None,
) -> TransitionOutcome:
    """Evaluate policy and perform one automated lifecycle transition (spec ``96neb-muh63`` 7.3).

    Single driver-agnostic transition performer shared by all runner hosts and automated callers.
    Refuses fail-closed without invoking any subprocess when ``site_id`` is not registered in
    :data:`AUTOMATED_TRANSITION_INVENTORY` or when :func:`evaluate_transition` returns ``REFUSE``.
    On ``PERMIT`` or ``PERMIT_WITH_ATTESTATION``, builds the canonical setter command once with the
    base automated ``actor`` and any effective ``--policy-allow <tok>`` flags so the CLI setter's
    ``_prepare_status_change`` folds each loosening override into the recorded actor string exactly
    once (never double-appending).
    """

    site = inventory_site(site_id) if isinstance(site_id, str) else None
    if site is None:
        key = (
            format_transition_key(artifact_type, current_status, target_status)
            if artifact_type
            else None
        )
        verdict = _refuse(
            CLOSURE_INVALID_INPUT,
            f"unregistered automated transition site_id {site_id!r}; every automated caller must "
            "be listed in AUTOMATED_TRANSITION_INVENTORY (spec 96neb-muh63 Criterion 4)",
            key=key,
        )
        return TransitionOutcome(
            permitted=False,
            site_id=str(site_id),
            verdict=verdict,
            closure_kind=verdict.closure_kind,
            reason=verdict.reason,
        )

    eff_policy_root = repo_root if policy_root is None else policy_root
    policy_input: Any = (
        resolved_policy
        if resolved_policy is not None
        else (lambda: _config.read_lifecycle_automation_policy(eff_policy_root))
    )
    verdict = evaluate_transition(
        artifact_type,
        current_status,
        target_status,
        condition_state
        if condition_state is not None
        else ConditionState(is_automated=True),
        policy_input,
        override,
        actor=actor,
    )
    if not verdict.permitted:
        return TransitionOutcome(
            permitted=False,
            site_id=site_id,
            verdict=verdict,
            closure_kind=verdict.closure_kind,
            reason=verdict.reason,
            remedy_flag=verdict.remedy_flag,
        )

    effective_status = verdict.effective_target_status or target_status
    base_actor = (actor or "").strip()
    deny_tokens: Tuple[str, ...] = ()
    if override is not None and override.deny:
        deny_tokens = tuple(override.deny)
    sub_args = _build_transition_sub_args(
        command_prefix,
        effective_status,
        selector,
        actor=base_actor,
        message=message,
        repo_root=repo_root,
        commit_flag=commit_flag,
        effective_overrides=verdict.effective_overrides,
        deny_overrides=deny_tokens,
        extra_args=extra_args,
    )
    eff_cwd = repo_root if cwd is None else cwd
    cmd = list(argv_builder(sub_args))
    used_fallback = False
    try:
        res = run_checked(cmd, cwd=eff_cwd)
    except (FileNotFoundError, OSError):
        if not allow_console_fallback:
            raise
        if not shutil.which("aw"):
            raise FileNotFoundError(
                f"Unable to run 'aw {' '.join(sub_args[:3])}': aw command not available"
            )
        cmd = ["aw", *sub_args]
        used_fallback = True
        res = run_checked(cmd, cwd=eff_cwd)

    return TransitionOutcome(
        permitted=True,
        site_id=site_id,
        verdict=verdict,
        closure_kind=None,
        reason=verdict.reason,
        remedy_flag=None,
        effective_target_status=effective_status,
        effective_overrides=verdict.effective_overrides,
        command=tuple(cmd),
        result=res,
        used_console_fallback=used_fallback,
    )


__all__ = [
    "ALLOW",
    "AUTOMATED_TRANSITION_INVENTORY",
    "AutomatedTransitionSite",
    "CLOSURE_KINDS",
    "CONTRACT_CLOSED_TRANSITIONS",
    "ConditionState",
    "DEFAULT_CLOSED_TRANSITIONS",
    "DEFAULT_CONDITION_RULES",
    "DENY",
    "ExcludedOperation",
    "FAIL_DIRECTIONS",
    "INVARIANT_CONDITION_KEYS",
    "INVENTORY_EXCLUDED_OPERATIONS",
    "POLICY_CONDITIONS",
    "PERMIT",
    "PERMIT_WITH_ATTESTATION",
    "PolicyOverride",
    "PolicyVerdict",
    "REFUSE",
    "TransitionOutcome",
    "actor_is_human_looking",
    "assert_registered_site",
    "evaluate_transition",
    "format_transition_key",
    "inventory_site",
    "is_automated_sibling_status",
    "matches_transition_key",
    "parse_transition_key",
    "perform_policy_transition",
    "validate_inventory_completeness",
]

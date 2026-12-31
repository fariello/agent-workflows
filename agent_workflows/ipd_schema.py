"""Canonical IPD structural schema: the single source of truth for the IPD contract.

This module OWNS the machine-checkable IPD structural contract defined by the specification
``.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`` and the
post-cutover metadata storage model of spec ``45xew-rij49``. The linter, authoring tools, templates,
``ipd-spec``, and review/lifecycle integration all derive from or are checked against THIS module so
the structural contract cannot fork or drift.

Post-cutover metadata storage (spec ``45xew-rij49`` 4.1-4.2): all ``aw``-owned plan metadata and event
history live in the tracked per-artifact JSONL log ``.aw/records/meta/<id6>.jsonl`` and are managed
through ``aw`` commands (``aw ipd scaffold``, ``aw ipd set``, ``aw ipd dependencies set``,
``aw ipd coverage``, ``aw meta log-review``, ``aw ipd finalize``, ``aw describe``) and inspected with
``aw show <id6>`` and ``aw show <id6> --history``. Each ``.ipd.md`` file carries a two-key YAML
front-matter mirror (``id`` and ``status``) plus the ``aw-managed`` banner, and no metadata bullet
block or ``## Workflow history`` section.

Scope (Set ``ipd-structure`` Order 01): definitions + pure validation helpers ONLY. This module has
no side effects: it does not read the filesystem, call a model, use the network, or write anything.
It is stdlib-only (zero runtime dependencies, D46) and Python 3.9 compatible.

Readiness vocabulary is NOT re-defined here; it is imported from ``agent_workflows.plans`` (the
existing single source of truth, D52/D65) so the two can never diverge.
"""

from __future__ import annotations

import datetime
import functools
import re
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    FrozenSet,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
    TypeVar,
    Union,
)

from agent_workflows import artifact_core as _core
from agent_workflows import backlog as _backlog
from agent_workflows import home_path_patterns as _home_paths
from agent_workflows import lifecycle_dirs as _LD
from agent_workflows import plans as _plans
from agent_workflows import project_schema as _project_schema

if TYPE_CHECKING:
    from agent_workflows.federation import QualifiedId

# --------------------------------------------------------------------------------------
# Plan kinds
# --------------------------------------------------------------------------------------

KIND_CHILD = "child"
KIND_ORCHESTRATOR = "orchestrator"
KINDS: FrozenSet[str] = frozenset((KIND_CHILD, KIND_ORCHESTRATOR))

# --------------------------------------------------------------------------------------
# H2 heading orders per kind (spec Section 4.3), matching the post-cutover templates under
# `.aw/system/workflows/assess/templates/`. Post-cutover (spec `45xew-rij49` 4.1), records carry no
# `## Workflow history` section (`aw show <id6> --history` renders the event log); `H_WORKFLOW_HISTORY`
# is retained here as the historical heading constant for legacy callers and `m0001`. In BOTH kinds
# the execution checklist is the H2 immediately after "## Goal" and the validation checklist is the
# H2 immediately before "## Approval and execution gate" (spec Section 4.2).
# --------------------------------------------------------------------------------------

H_WORKFLOW_HISTORY = "Workflow history"
H_GOAL = "Goal"
H_EXECUTION = "Detailed Implementation Checklist (TODO)"
H_PROJECT_CONVENTIONS = "Project conventions discovered (Step 0)"
H_FINDINGS = "Findings"
H_PROPOSED = "Proposed changes (ordered, validatable)"
H_DEFERRED = "Deferred / out of scope (with reason)"
H_SCOPE_CHECK = "Scope check"
H_REQUIRED_TESTS = "Required tests / validation"
H_SPEC_SYNC = "Spec / documentation sync"
H_OPEN_QUESTIONS = "Open questions"
H_VALIDATION_CHILD = "Validation and cross-check (verify before reporting done)"
H_VALIDATION_ORCH = (
    "Validation and cross-check (verify before reporting the Set complete)"
)
H_APPROVAL_GATE = "Approval and execution gate"
# Optional coverage findings heading (spec 76hik-sih74 Section 2.5e, plan 66zag-kat16):
H_COVERAGE_FINDINGS = "Coverage findings"
OPTIONAL_H2: FrozenSet[str] = frozenset((H_COVERAGE_FINDINGS,))
# Orchestrator-only headings:
H_CHILD_IPDS = "Child IPDs, sequence, and dependencies"
H_COMPLETION = "Completion criteria (the whole Set is done only when)"
H_CROSS_IPD = "Cross-IPD validation"

CHILD_H2_ORDER: Tuple[str, ...] = (
    H_GOAL,
    H_EXECUTION,
    H_PROJECT_CONVENTIONS,
    H_FINDINGS,
    H_PROPOSED,
    H_DEFERRED,
    H_SCOPE_CHECK,
    H_REQUIRED_TESTS,
    H_SPEC_SYNC,
    H_OPEN_QUESTIONS,
    H_VALIDATION_CHILD,
    H_APPROVAL_GATE,
)

ORCHESTRATOR_H2_ORDER: Tuple[str, ...] = (
    H_GOAL,
    H_EXECUTION,
    H_CHILD_IPDS,
    H_COMPLETION,
    H_CROSS_IPD,
    H_DEFERRED,
    H_SCOPE_CHECK,
    H_REQUIRED_TESTS,
    H_OPEN_QUESTIONS,
    H_VALIDATION_ORCH,
    H_APPROVAL_GATE,
)

H2_ORDER_BY_KIND: Dict[str, Tuple[str, ...]] = {
    KIND_CHILD: CHILD_H2_ORDER,
    KIND_ORCHESTRATOR: ORCHESTRATOR_H2_ORDER,
}

# The validation heading text differs by kind (kind-specific, spec Section 4.3).
VALIDATION_HEADING_BY_KIND: Dict[str, str] = {
    KIND_CHILD: H_VALIDATION_CHILD,
    KIND_ORCHESTRATOR: H_VALIDATION_ORCH,
}


def execution_follows_goal(kind: str) -> bool:
    """True when the schema places the execution checklist as the H2 immediately after Goal.

    True for both kinds (spec Section 4.2). Encoded as a helper so the linter reads the rule from
    the schema rather than restating it.
    """
    order = H2_ORDER_BY_KIND[kind]
    return order.index(H_EXECUTION) == order.index(H_GOAL) + 1


def validation_precedes_gate(kind: str) -> bool:
    """True when the validation checklist is the H2 immediately before the approval gate."""
    order = H2_ORDER_BY_KIND[kind]
    return (
        order.index(VALIDATION_HEADING_BY_KIND[kind])
        == order.index(H_APPROVAL_GATE) - 1
    )


# --------------------------------------------------------------------------------------
# Metadata schema (spec `45xew-rij49` 4.1-4.2 and IPD structure spec Section 4.4).
#
# Post-cutover, aw-owned plan metadata lives in `.aw/records/meta/<id6>.jsonl`, managed by `aw`
# commands (`aw ipd scaffold`, `aw ipd set`, `aw ipd dependencies set`, `aw ipd coverage`,
# `aw meta log-review`, `aw ipd finalize`, `aw describe`) and read through `artifact_meta`
# (`aw show <id6>`). The `.ipd.md` file carries only the two-key YAML front-matter mirror
# (`id`, `status`) and the `aw-managed` banner. The field constants below name the logical metadata
# fields validated by `validate_metadata` (replacing the quoted legacy `- Field: value` bullet block).
# --------------------------------------------------------------------------------------

META_REQUIRED: Tuple[str, ...] = (
    "Date",
    "Kind",
    "Concern",
    "Scope",
    "Status",
    "Author",
    "Id",
)
# Post-cutover log-format required logical metadata fields (spec `45xew-rij49` 4.1 and patched
# ipd-structure-and-linting spec Section 4.4): Concern and Scope live as optional body sections
# rather than required metadata bullets. META_REQUIRED above stays unchanged for legacy bullet calls.
META_REQUIRED_LOG: Tuple[str, ...] = (
    "Date",
    "Kind",
    "Status",
    "Author",
    "Id",
)
# Fields REQUIRED together (all-or-none groups):
META_PAIRED_SET_ORDER: Tuple[str, ...] = ("Set", "Order")
META_QUARANTINE_TRIO: Tuple[str, ...] = (
    "Quarantine",
    "Quarantine owner",
    "Quarantine follow-up",
)
META_WATERMARK = "Highest E allocated"
META_APPROVAL = "Approval"
# The reserved template placeholder for the Date metadata field.
TEMPLATE_DATE_PLACEHOLDER = "<YYYY-MM-DD>"
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
# Scope-Paths (Order 74set-jog30): a machine-readable allowlist of the repo-relative paths a plan may
# change, so a later finalize transaction (Order 93quh-zoq35) can compare declared vs actually-changed
# paths. Recognized-but-OPTIONAL: it is NOT in META_REQUIRED (adding it there would fail every
# existing pending plan at the always-on `author` metadata check and defeat the grandfather
# guarantee). Its requirement is CONDITIONAL and lives in the checkpoint layer (ipd_lint,
# check_checkpoint) at the ready-to-execute gate, not here.
META_SCOPE_PATHS = "Scope-Paths"
# The reserved sentinel value that grandfathers a pre-cutoff plan (OQ-01): a plan whose logged
# `scope_paths` carries `grandfathered` is advisory-satisfied at the gate (non-blocking) instead of
# declaring a real allowlist. It is stored in the plan's metadata log (`.aw/records/meta/<id6>.jsonl`)
# so it travels with the plan across clones.
SCOPE_PATHS_GRANDFATHERED = "grandfathered"
# Item-Dependencies (Order 90sut-kay64, ipddeps Set; spec 76hik-sih74 2.7): the machine-readable, id6-grounded
# statement of a plan's CROSS-IPD prerequisites - a DIFFERENT layer from the intra-plan `Depends on:`
# E-item field (`parse_depends_on`), which orders steps WITHIN one plan. Recognized-but-OPTIONAL at
# the schema layer (NOT in META_REQUIRED, mirroring META_SCOPE_PATHS / META_BLOCKS_RELEASE /
# META_FROM_BACKLOG): recognition here only stops the IPD-M103 "unknown field" lint error so existing
# plans are not mass-failed (the grandfather guarantee). Its CONDITIONAL mandatoriness, edge-target
# resolution, and the DAG (dangling / cycle / ambiguity) live in child 02's shared predicate + the
# phased `aw ipd lint` / `aw check` rules, NOT here. Positioned immediately after `Scope-Paths`
# (spec 2.7). The canonical field position for the write primitive is enforced in
# the record's log, through `artifact_meta.append` (spec `45xew-rij49` 4.3).
META_ITEM_DEPENDENCIES = "Item-Dependencies"
# The reserved scaffold sentinel: a freshly scaffolded plan carries `Item-Dependencies: unresolved`
# (never blank, never `none`) so a not-yet-triaged plan is an HONEST not-ready draft. `unresolved`
# parses as "declared-but-not-ready" (outside the execution edge grammar): it is a legal, recognized
# value that child 02's ready-to-execute gate treats as unsatisfied, distinct from `none` (an
# explicit assertion of zero dependencies).
ITEM_DEPENDENCIES_UNRESOLVED = "unresolved"
# The explicit "no cross-IPD prerequisites" value (distinct from the `unresolved` scaffold sentinel).
ITEM_DEPENDENCIES_NONE = "none"
# Blocks-Release (Order 93kog-weq56): an optional, single-valued release-gate field (a release id6 or the
# sentinel `next`) declaring that this plan must be done before that release ships, matching the
# semantics the field already has on backlog items and specs (AGENTS.md "Release gates"). Recognized
# but OPTIONAL (NOT in META_REQUIRED), mirroring META_SCOPE_PATHS: recognition here only stops the
# IPD-M103 "unknown field" lint error; value validation (does the target resolve to a release
# record) lives in the `aw check` surface (child 03), not the schema layer.
META_BLOCKS_RELEASE = "Blocks-Release"
# From-Backlog (Order 70jiq-dep36; extended to comma-separated multi-ID declarations by backlog
# 20voc-xoc18 / IPD 34yew-cit60): an optional, multi-valued link field naming one or more backlog
# item artifact IDs (`id6` or canonical 10-character IDs, comma-separated in text or stored as a
# list of strings in JSONL metadata) that this plan or spec graduated from, so the backlog->plan
# graduation relationship is machine-readable across carrier indexing, release-gate consistency,
# and runner close evaluation. `From-Spec` remains single-valued (classified via
# `classify_source_link`); `From-Backlog` is classified via `classify_from_backlog` and
# `parse_from_backlog_ids`. Recognized but OPTIONAL (NOT in META_REQUIRED), mirroring
# META_SCOPE_PATHS / META_BLOCKS_RELEASE: recognition here only stops the IPD-M103 "unknown field"
# lint error; value validation (do all targets resolve to backlog items, are any tokens malformed,
# empty, or duplicated) lives in the `aw check` surface (`check.from-backlog-dangling` and
# `check.from-backlog-malformed`), not the schema layer.
META_FROM_BACKLOG = "From-Backlog"
# Graduation-source link absent sentinels (plan 16xeb-ver48): these literal values mean "no source item"
# and every reader of a graduation-source link (`From-Backlog` AND `From-Spec`) treats them as if
# the field were absent; comparison is case-insensitive after stripping surrounding quotes.
SOURCE_LINK_ABSENT_SENTINELS: FrozenSet[str] = frozenset({"-", "none", "unresolved"})


def source_link_is_absent(value: Optional[str]) -> bool:
    """Return True if the graduation-source link value is None, empty, or an absent sentinel."""
    if value is None:
        return True
    cleaned = value.strip().strip("\"'").strip()
    if not cleaned:
        return True
    return cleaned.lower() in SOURCE_LINK_ABSENT_SENTINELS


SOURCE_LINK_ABSENT = "absent"
SOURCE_LINK_USABLE = "usable"
SOURCE_LINK_MALFORMED = "malformed"


class SourceLinkClassification(NamedTuple):
    """Three-way classification verdict for a graduation-source link value (`From-Backlog` or `From-Spec`).

    `verdict` is one of `SOURCE_LINK_ABSENT` ("absent"), `SOURCE_LINK_USABLE` ("usable"), or
    `SOURCE_LINK_MALFORMED` ("malformed"). `id6` is populated with the cleaned 6-char id6 string
    only when `verdict == SOURCE_LINK_USABLE`, else None.
    """

    verdict: str
    id6: Optional[str] = None

    @property
    def is_absent(self) -> bool:
        return self.verdict == SOURCE_LINK_ABSENT

    @property
    def is_usable(self) -> bool:
        return self.verdict == SOURCE_LINK_USABLE

    @property
    def is_malformed(self) -> bool:
        return self.verdict == SOURCE_LINK_MALFORMED


def classify_source_link(value: Optional[str]) -> SourceLinkClassification:
    """Classify a single-valued graduation-source link value (such as `From-Spec`).

    Returns a three-way verdict:
      - absent: None, empty string, or an absent sentinel (`-`, `none`, `unresolved`),
        delegated to the existing `source_link_is_absent`.
      - usable: exactly one valid canonical artifact ID token, judged by the existing
        `artifact_core.is_valid_artifact_id`.
      - malformed: anything else, including any comma-bearing or multi-token value.

    `From-Spec` remains single-valued; multi-ID `From-Backlog` values use
    `classify_from_backlog` and `parse_from_backlog_ids`. Built strictly on
    `source_link_is_absent` and `artifact_core.is_valid_artifact_id`; introduces no new
    regex and no duplicate validator (GUIDING_PRINCIPLES P8).
    """
    if source_link_is_absent(value):
        return SourceLinkClassification(SOURCE_LINK_ABSENT, None)
    assert value is not None
    cleaned = value.strip().strip("\"'").strip()
    if _core.is_valid_artifact_id(cleaned):
        return SourceLinkClassification(SOURCE_LINK_USABLE, cleaned)
    return SourceLinkClassification(SOURCE_LINK_MALFORMED, None)


classify_source_link_value = classify_source_link


class FromBacklogClassification(NamedTuple):
    """Three-way classification verdict for a multi-valued `From-Backlog` declaration.

    `verdict` is one of `SOURCE_LINK_ABSENT` ("absent"), `SOURCE_LINK_USABLE` ("usable"), or
    `SOURCE_LINK_MALFORMED` ("malformed"). `ids` holds the canonical artifact IDs in declaration
    order only when `verdict == SOURCE_LINK_USABLE`, else `()`. `malformed_tokens` and
    `duplicate_tokens` capture every invalid/empty segment and repeated ID when malformed.
    """

    verdict: str
    ids: Tuple[str, ...] = ()
    malformed_tokens: Tuple[str, ...] = ()
    duplicate_tokens: Tuple[str, ...] = ()

    @property
    def is_absent(self) -> bool:
        return self.verdict == SOURCE_LINK_ABSENT

    @property
    def is_usable(self) -> bool:
        return self.verdict == SOURCE_LINK_USABLE

    @property
    def is_malformed(self) -> bool:
        return self.verdict == SOURCE_LINK_MALFORMED


def classify_from_backlog(value: object) -> FromBacklogClassification:
    """Classify a `From-Backlog` declaration (single ID, comma-separated string, or string sequence).

    Returns a three-way verdict:
      - absent: `None`, empty string, empty sequence, or a single absent sentinel (`-`, `none`,
        `unresolved`), delegated to `source_link_is_absent`.
      - usable: one or more unique valid canonical artifact IDs (validated by
        `artifact_core.is_valid_artifact_id`) in declaration order.
      - malformed: any empty comma segment (leading, trailing, or consecutive commas), any
        non-valid artifact ID token, any duplicate ID within the declaration, or any unsupported
        value type.
    """
    if value is None:
        return FromBacklogClassification(SOURCE_LINK_ABSENT)

    raw_segments: List[object] = []
    if isinstance(value, str):
        if source_link_is_absent(value):
            return FromBacklogClassification(SOURCE_LINK_ABSENT)
        raw_segments = list(value.split(","))
    elif isinstance(value, (list, tuple)):
        if not value:
            return FromBacklogClassification(SOURCE_LINK_ABSENT)
        if len(value) == 1 and (
            value[0] is None
            or (isinstance(value[0], str) and source_link_is_absent(value[0]))
        ):
            return FromBacklogClassification(SOURCE_LINK_ABSENT)
        for elem in value:
            if isinstance(elem, str):
                if "," in elem:
                    raw_segments.extend(elem.split(","))
                else:
                    raw_segments.append(elem)
            else:
                raw_segments.append(elem)
    else:
        return FromBacklogClassification(
            SOURCE_LINK_MALFORMED,
            (),
            (str(value),),
            (),
        )

    valid_ids: List[str] = []
    seen: set[str] = set()
    malformed_tokens: List[str] = []
    duplicate_tokens: List[str] = []
    for seg in raw_segments:
        if not isinstance(seg, str):
            malformed_tokens.append(str(seg))
            continue
        cleaned = seg.strip().strip("\"'").strip()
        if not cleaned:
            malformed_tokens.append("")
            continue
        if not _core.is_valid_artifact_id(cleaned):
            malformed_tokens.append(cleaned)
            continue
        norm = _core.normalize_artifact_id_lookup(cleaned) or cleaned
        if norm in seen:
            if norm not in duplicate_tokens:
                duplicate_tokens.append(norm)
        else:
            seen.add(norm)
            valid_ids.append(norm)

    if malformed_tokens or duplicate_tokens or not valid_ids:
        return FromBacklogClassification(
            SOURCE_LINK_MALFORMED,
            (),
            tuple(malformed_tokens),
            tuple(duplicate_tokens),
        )
    return FromBacklogClassification(SOURCE_LINK_USABLE, tuple(valid_ids))


def parse_from_backlog_ids(value: object) -> Tuple[str, ...]:
    """Return canonical `From-Backlog` artifact IDs when usable, else `()`."""
    cls = classify_from_backlog(value)
    return cls.ids if cls.verdict == SOURCE_LINK_USABLE else ()


# From-Spec (detrun Order 22qur-peh16, spec 76hik-sih74; the surviving residue of an otherwise-shipped Set): the
# SPEC-side sibling of META_FROM_BACKLOG - an optional, single-valued link field naming the spec id6
# this plan graduated from, so the spec->plan graduation relationship is machine-readable in the same
# shape the backlog->plan one already is. This is a SECOND graduation SOURCE, not a second mechanism:
# `From-Backlog` and `From-Spec` are the two legitimate carriers of one handoff (AGENTS.md already
# treats a spec as "an equally valid gate carrier" for a release gate), so recognizing both here is
# what makes that documented parity true of the schema instead of only of the prose.
# Recognized but OPTIONAL (NOT in META_REQUIRED), mirroring META_FROM_BACKLOG exactly: recognition
# here only stops the IPD-M103 "unknown field" lint error, so no existing plan is mass-failed (the
# grandfather guarantee). Value validation (does the target resolve to a spec id6) lives in the
# `aw check` surface (check.from-spec-dangling), NOT the schema layer - the same split every other
# recognized-but-optional field uses (Scope-Paths / Blocks-Release / From-Backlog / Priority).
META_FROM_SPEC = "From-Spec"
# Graduated-To (setidhard Order 39rez-moq17, spec 77sin-div76 G3/G5): the FORWARD half of the graduation link,
# naming the plan Set (or Sets) a source became, so graduation is machine-readable in BOTH directions
# rather than only from the child back to its source. It is MULTI-VALUED (`<setid>[, <setid>...]`),
# which is the one structural difference from every other link field here, because a source may
# graduate more than once over its life. Its primary home is the SOURCE (a backlog item or a spec),
# the mirror image of `From-Backlog`, whose primary home is the plan; it is recognized HERE because
# the `aw check` scan that validates it tolerates the field on plans too for symmetry, so a plan
# carrying it must not fail lint (measured before this entry existed: `IPD-M103`, exit 1).
# Recognized but OPTIONAL (NOT in META_REQUIRED), mirroring META_FROM_BACKLOG/META_FROM_SPEC exactly:
# recognition here only stops the IPD-M103 "unknown field" lint error, so no existing plan is
# mass-failed (the grandfather guarantee). Value validation (do the setids resolve to real plan Sets,
# is a token malformed, is an entry repeated) lives in the `aw check` surface
# (check.graduated-to-dangling / -malformed / -duplicate, in `releases.check_graduated_to`), NOT the
# schema layer - the same split every other recognized-but-optional field uses.
META_GRADUATED_TO = "Graduated-To"
# xprio Order 11het-haw85 (graduated from backlog 49joz-mup55): a UNIFORM, recognized-but-OPTIONAL `Priority`
# field (the shared low/medium/high vocab is backlog.PRIORITIES; do NOT fork it). Recognition here
# only stops the IPD-M103 "unknown field" lint error; the ENUM value check lives in the `aw check`
# surface (check.priority-invalid), NOT the schema layer, mirroring Scope-Paths/Blocks-Release/
# From-Backlog. Absent = unprioritized (no forced default; existing plans are not mass-failed).
# Required at the ready-to-execute gate (planprio 17mox-xoc89 E-02).
META_PRIORITY = "Priority"
# The reserved sentinel values that grandfather a pre-cutoff plan or mark an untriaged scaffold draft
# (planprio 17mox-xoc89 E-02; mirroring SCOPE_PATHS_GRANDFATHERED and ITEM_DEPENDENCIES_UNRESOLVED).
PLAN_PRIORITY_GRANDFATHERED = "grandfathered"
PLAN_PRIORITY_UNRESOLVED = "unresolved"
# wkindname Order 78dur-sej19 (graduated from backlog 90sen-voq15): a recognized-but-OPTIONAL `Work-Kind` field
# recording the NATURE of the work (bug/feature/chore/security/followup). The shared vocabulary is
# `backlog.KINDS` (imported by the `aw check` rule; do NOT fork it and do NOT define a per-type
# subset). The name is `Work-Kind`, NOT `Kind`, because `Kind` is already booked four times over on
# disjoint vocabularies: this schema's own REQUIRED structural `Kind` (KINDS = child|orchestrator),
# `research_contract.KINDS` (17 document types), `comms.KINDS` (ask|reply|task|handoff|fyi), and
# `backlog.KINDS` (the work-nature set, renamed on disk to `- Work-Kind:` by Order 76ben-hen46).
# Recognition here only stops the IPD-M103 "unknown field" lint error; the ENUM value check lives in
# the `aw check` surface (check.work-kind-invalid), NOT the schema layer, mirroring Priority/
# Scope-Paths/Blocks-Release/From-Backlog. Absent = unclassified (no forced default; existing plans
# are not mass-failed). Required at the ready-to-execute gate (planprio 17mox-xoc89 E-02).
META_WORK_KIND = "Work-Kind"
PLAN_WORK_KIND_GRANDFATHERED = "grandfathered"
PLAN_WORK_KIND_UNRESOLVED = "unresolved"
# fullauto Order 62haf-ser76 / spec 45xew-rij49 4.1a, 4.4: the STRUCTURED readiness signal a gate review
# records in `.aw/records/meta/<id6>.jsonl` via `aw meta log-review` (replacing the quoted legacy
# `- Readiness:` bullet and prose regex over history lines). The closed values are `go`,
# `go-pending-approval`, and `no-go` (mapped from `/plan-review`'s readiness vocabulary). Recognized
# but OPTIONAL at drafting/review; ABSENT MEANS UNKNOWN, NOT CLEAR, and `IPD-M113` requires a valid
# recorded readiness once a plan reaches `reviewed`, `approved`, or `auto-approved`. A generic `set`
# of `readiness` is refused; only a gate `review` event writes it.
META_READINESS = "Readiness"
# The closed value enum. `read_readiness` returns None for anything outside it (fail closed).
READINESS_VALUES: FrozenSet[str] = frozenset(("go", "go-pending-approval", "no-go"))
# The readiness values that clear a plan for automated approval. `go` is included per OQ-01: in the
# workflow's vocabulary `go` means the clean bar is met AND the human already approved, a strictly
# stronger condition than `go-pending-approval`, so refusing it would be surprising.
READINESS_APPROVABLE: FrozenSet[str] = frozenset(("go", "go-pending-approval"))
# Coverage attestation fields (spec 76hik-sih74 Section 2.5e; spec 45xew-rij49 4.4). Written only by an
# `op: coverage` event via `aw ipd coverage <id6>` in `.aw/records/meta/<id6>.jsonl`; never hand-edited.
META_COVERAGE = "Coverage"
META_COVERAGE_FINGERPRINT = "Coverage-Fingerprint"
META_COVERAGE_CHECKED = "Coverage-Checked"
COVERAGE_VALUES: FrozenSet[str] = frozenset(("pass", "fail"))
META_SCOPE_EXCEEDED = "Scope-Exceeded"
# `attended: required` (stored in `.aw/records/meta/<id6>.jsonl`, replacing the quoted legacy
# `- Attended: required` bullet) marks a plan that needs a human present while it runs (for example
# it asks the maintainer live questions). The runners NEVER dispatch such a plan headlessly: its
# queue entry is held as needs-input with the remedy to run it by hand (`aw work begin <id6>`).
# Recognized but OPTIONAL; absent means the plan may run unattended. Any value other than `required`
# is refused by lint.
META_ATTENDED = "Attended"
ATTENDED_REQUIRED = "required"
# `main_checkout: required` (Set fixisolrunner, IPD 40yav-sod75) marks a plan that must execute
# directly in the main checkout without git worktree isolation. Recognized and OPTIONAL; must be
# paired with `attended: required`. Any value other than `required` or any unpaired use is refused.
META_MAIN_CHECKOUT = "Main-Checkout"
MAIN_CHECKOUT_REQUIRED = "required"
# `local_inputs` (Set fixisolrunner, IPD 40yav-sod75) lists concrete repo-relative file paths
# (for example gitignored main-checkout artifacts) to stage into an isolated lane worktree.
# Recognized and OPTIONAL; empty lists, directories, globs, `.git`, traversal, drive prefixes,
# absolute paths, and control characters are refused.
META_LOCAL_INPUTS = "Local-Inputs"
_LOCAL_INPUT_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_LOCAL_INPUT_GLOB_CHARS = ("*", "?", "[", "]")
# `review_depth` (`simple | standard | complex | orchestrator`; spec 34var-nim29 Section 7.2; spec 45xew-rij49
# 4.2c). Recorded in `.aw/records/meta/<id6>.jsonl` by `aw meta log-review --review-depth ...` during
# review finalization (replacing the quoted legacy `- Review-Depth:` bullet). Recognized but OPTIONAL;
# absent means no tier has been recorded.
META_REVIEW_DEPTH = "Review-Depth"
REVIEW_DEPTH_VALUES: FrozenSet[str] = frozenset(
    ("simple", "standard", "complex", "orchestrator")
)
# `short_description` (spec 45xew-rij49 4.2; Set metastore, IPD 74nuq-siq95). Set at creation with
# `aw ipd scaffold --summary "<text>"` or updated with `aw describe <id6> --summary "<text>" --apply`
# (replacing the quoted legacy `- Short-Description:` bullet). Recognized but OPTIONAL so plans
# without one stay valid.
META_SHORT_DESCRIPTION = "Short-Description"
# `pipeline` (`standard | quick`; spec 96kuv-bif43 R-06, Set qpipe, IPD 90bof-xow27). Matches the
# `pipeline` closed enum in `artifact_meta.REGISTRY`. Recognized but OPTIONAL: absent reads as
# `standard`, so existing plans stay valid. A PRESENT value outside the enum is an IPD-M104 error.
META_PIPELINE = "Pipeline"
PIPELINE_STANDARD = "standard"
PIPELINE_QUICK = "quick"
PIPELINE_VALUES: FrozenSet[str] = frozenset((PIPELINE_STANDARD, PIPELINE_QUICK))

# The full set of recognized field names (unknown fields are errors for new IPDs).
META_RECOGNIZED: FrozenSet[str] = frozenset(
    META_REQUIRED
    + META_PAIRED_SET_ORDER
    + META_QUARANTINE_TRIO
    + (
        META_WATERMARK,
        META_APPROVAL,
        META_SCOPE_PATHS,
        META_ITEM_DEPENDENCIES,
        META_BLOCKS_RELEASE,
        META_FROM_BACKLOG,
        META_FROM_SPEC,
        META_GRADUATED_TO,
        META_PRIORITY,
        META_WORK_KIND,
        META_READINESS,
        META_COVERAGE,
        META_COVERAGE_FINGERPRINT,
        META_COVERAGE_CHECKED,
        META_SCOPE_EXCEEDED,
        META_ATTENDED,
        META_MAIN_CHECKOUT,
        META_LOCAL_INPUTS,
        META_REVIEW_DEPTH,
        META_SHORT_DESCRIPTION,
        META_PIPELINE,
    )
)

# Readiness vocabulary imported from the existing single source of truth (no fork).
PRE_TERMINAL: Tuple[str, ...] = tuple(_plans.PRE_TERMINAL)
TERMINAL: Tuple[str, ...] = tuple(_plans.TERMINAL)
STANDING: Tuple[str, ...] = tuple(_plans.STANDING)
RECOGNIZED_STATUS: FrozenSet[str] = frozenset(_plans.RECOGNIZED)
# Statuses that require (and only they may carry) an Approval field.
APPROVAL_STATUSES: FrozenSet[str] = frozenset(("approved",))
# `auto-approved` is a sibling ready-to-execute tier (D65); it records an automated clear, NOT human
# approval, so it does NOT require the human `Approval` field.
READY_TO_EXECUTE: FrozenSet[str] = frozenset(("approved", "auto-approved"))


def plan_requires_attended(text: str) -> bool:
    """True when the plan's metadata marks ``attended`` as ``required`` (case-insensitive).

    Reads through ``artifact_meta.read_text`` (replaying metadata managed in
    ``.aw/records/meta/<id6>.jsonl``; for in-memory legacy text, bounded to the quoted legacy
    ``- Attended: required`` metadata region).
    """
    if not text or "Attended:" not in text:
        return False
    from agent_workflows import artifact_meta as _meta

    state = _meta.read_text(_meta.metadata_region(text), record_type="ipd")
    value = state.fields.get("attended")
    return str(value or "").strip().lower() == ATTENDED_REQUIRED


def plan_requires_main_checkout(text: str) -> bool:
    """True when the plan's metadata marks ``main_checkout`` as ``required`` (case-insensitive).

    Reads through ``artifact_meta.read_text`` (replaying metadata managed in
    ``.aw/records/meta/<id6>.jsonl``; for in-memory legacy text, bounded to the quoted legacy
    ``- Main-Checkout: required`` metadata region).
    """
    if not text or "Main-Checkout:" not in text:
        return False
    from agent_workflows import artifact_meta as _meta

    state = _meta.read_text(_meta.metadata_region(text), record_type="ipd")
    value = state.fields.get("main_checkout")
    return str(value or "").strip().lower() == MAIN_CHECKOUT_REQUIRED


def _normalize_local_input_path(path: str) -> str:
    """Normalize a validated local_inputs path to forward slashes without leading ``./``."""
    norm = path.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def validate_local_input_path(path: str) -> Optional[str]:
    """Validate one ``local_inputs`` file path entry.

    Returns ``None`` when ``path`` is a safe, concrete repo-relative file path, or a concise
    error string when invalid. Pure; performs no filesystem access.
    """
    if not isinstance(path, str):
        return "local_inputs entry must be a string"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        return "local_inputs path must not contain control characters"
    stripped = path.strip()
    if not stripped:
        return "local_inputs path must not be empty"
    if (
        stripped.startswith("/")
        or stripped.startswith("\\")
        or _LOCAL_INPUT_DRIVE_RE.match(stripped)
    ):
        return f"local_inputs path must be repo-relative (got {stripped!r})"
    if stripped.endswith("/") or stripped.endswith("\\"):
        return f"local_inputs path must name a file, not a directory (got {stripped!r})"
    if any(ch in stripped for ch in _LOCAL_INPUT_GLOB_CHARS):
        return f"local_inputs path must name a concrete file, not a glob (got {stripped!r})"
    norm = _normalize_local_input_path(stripped)
    if not norm or norm == ".":
        return f"local_inputs path must name a concrete file (got {stripped!r})"
    if norm.startswith("/") or _LOCAL_INPUT_DRIVE_RE.match(norm):
        return f"local_inputs path must be repo-relative (got {stripped!r})"
    for seg in norm.split("/"):
        if seg == "":
            return (
                f"local_inputs path must not contain empty segments (got {stripped!r})"
            )
        if seg in (".", ".."):
            return f"local_inputs path must not contain '{seg}' segments (got {stripped!r})"
        if seg.lower() == ".git":
            return f"local_inputs path must not reference '.git' (got {stripped!r})"
    return None


def parse_local_inputs(raw: Any) -> Tuple[List[str], Optional[str]]:
    """Parse, validate, normalize, and deduplicate a ``local_inputs`` declaration.

    Accepts a non-empty ``list[str]`` or a non-empty comma-separated ``str``. Normalizes
    backslashes to ``/``, strips repeated leading ``./``, preserves first-seen order, and
    returns ``(paths, None)`` or ``([], error_message)``. Pure.
    """
    entries: List[str] = []
    if isinstance(raw, list):
        if not raw:
            return [], "local_inputs must not be empty"
        for elem in raw:
            if not isinstance(elem, str):
                return [], "local_inputs entries must be strings"
            entries.append(elem)
    elif isinstance(raw, str):
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return [], "local_inputs path must not contain control characters"
        if not raw.strip():
            return [], "local_inputs must not be empty"
        entries = raw.split(",")
    else:
        return (
            [],
            "local_inputs must be a non-empty list of paths or comma-separated string",
        )

    seen: set[str] = set()
    normalized: List[str] = []
    for item in entries:
        err = validate_local_input_path(item)
        if err is not None:
            return [], err
        norm = _normalize_local_input_path(item)
        if norm not in seen:
            seen.add(norm)
            normalized.append(norm)
    if not normalized:
        return [], "local_inputs must not be empty"
    return normalized, None


class MetaError(NamedTuple):
    field: str
    message: str


def read_readiness(text: str) -> Optional[str]:
    """The plan's ``readiness`` value NORMALIZED to the closed enum, or None (fullauto 62haf-ser76).

    Post-cutover (spec ``45xew-rij49`` 4.1a, 4.4), ``readiness`` is written into
    ``.aw/records/meta/<id6>.jsonl`` only by a gate ``review`` event via ``aw meta log-review`` and
    inspected with ``aw show <id6>``. Returns one of ``READINESS_VALUES`` for a recognized value,
    and None when absent or outside the enum. Absent and unrecognized return the same value here so
    downstream consumers fail closed on corrupt values while treating absence as unknown (refused at
    ``reviewed`` and above by ``IPD-M113``). Value matching is case-insensitive.

    Pure; reads through ``artifact_meta.read_text`` bounded to the metadata region, so any quoted
    legacy ``- Readiness:`` line inside body prose is ignored. Enum validation for lint and
    ``aw check`` reporting is a separate concern; this helper never raises.
    """
    if not text or "Readiness:" not in text:
        return None
    from agent_workflows import artifact_meta as _meta

    state = _meta.read_text(_meta.metadata_region(text), record_type="ipd")
    raw = state.fields.get("readiness")
    value = str(raw or "").strip().lower()
    return value if value in READINESS_VALUES else None


def validate_metadata(
    fields: Dict[str, str],
    *,
    directory: Optional[str] = None,
    log_format: bool = False,
) -> List[MetaError]:
    """Validate a parsed metadata field map against the spec Section 4.4 contract.

    ``directory`` is the plan's disposition directory name (e.g. ``pending``, ``executed``) when
    known, used for the path/status combination checks; pass None to skip those. When
    ``log_format`` is True, validates required fields against ``META_REQUIRED_LOG``
    (``Date``, ``Kind``/``plan_role``, ``Status``, ``Author``, ``Id``), omitting ``Concern`` and
    ``Scope`` which live as optional body sections post-cutover.
    """
    errors: List[MetaError] = []
    # Required fields present.
    required_fields = META_REQUIRED_LOG if log_format else META_REQUIRED
    for req in required_fields:
        if req not in fields:
            errors.append(
                MetaError(
                    req,
                    # Name the tooled fix for the one field a tool can supply.
                    "required field missing (add it with `aw ipd sync <file> --apply`)"
                    if req == "Id"
                    else "required field missing",
                )
            )

    kind = fields.get("Kind")
    if kind is not None and kind not in KINDS:
        errors.append(
            MetaError("Kind", "unknown kind (expected child or orchestrator)")
        )

    status = fields.get("Status")
    if status is not None and status not in RECOGNIZED_STATUS:
        errors.append(MetaError("Status", "unrecognized readiness status"))

    attended = fields.get(META_ATTENDED)
    if attended is not None and attended.strip().lower() != ATTENDED_REQUIRED:
        errors.append(
            MetaError(
                META_ATTENDED, f"invalid value (only '{ATTENDED_REQUIRED}' is accepted)"
            )
        )

    main_checkout = fields.get(META_MAIN_CHECKOUT)
    if main_checkout is not None:
        mc_norm = main_checkout.strip().lower()
        if mc_norm != MAIN_CHECKOUT_REQUIRED:
            errors.append(
                MetaError(
                    META_MAIN_CHECKOUT,
                    f"invalid value (only '{MAIN_CHECKOUT_REQUIRED}' is accepted)",
                )
            )
        elif (attended or "").strip().lower() != ATTENDED_REQUIRED:
            errors.append(
                MetaError(
                    META_MAIN_CHECKOUT,
                    "Main-Checkout: required requires Attended: required",
                )
            )

    if META_LOCAL_INPUTS in fields:
        _, li_err = parse_local_inputs(fields[META_LOCAL_INPUTS])
        if li_err is not None:
            errors.append(MetaError(META_LOCAL_INPUTS, li_err))

    # Review-Depth (revsteps 34xuv-kep69 E-01; spec 34var-nim29 Section 7.2): OPTIONAL, so absence is silent;
    # but a PRESENT value outside the closed enum is an error, reported by `ipd_lint.check_metadata`
    # as IPD-M104.
    review_depth = fields.get(META_REVIEW_DEPTH)
    if review_depth is not None and review_depth.strip() not in REVIEW_DEPTH_VALUES:
        errors.append(
            MetaError(
                META_REVIEW_DEPTH,
                "unrecognized review-depth value (expected one of "
                + ", ".join(sorted(REVIEW_DEPTH_VALUES))
                + ")",
            )
        )

    # Pipeline (qpipe 90bof-xow27; spec 96kuv-bif43 R-06): OPTIONAL, so absence is silent and reads as
    # `standard`; a PRESENT value outside the closed enum is an IPD-M104 error, never a silent default.
    pipeline = fields.get(META_PIPELINE)
    if pipeline is not None and pipeline.strip() not in PIPELINE_VALUES:
        errors.append(
            MetaError(
                META_PIPELINE,
                "unrecognized pipeline value (expected one of "
                + ", ".join(sorted(PIPELINE_VALUES))
                + ")",
            )
        )

    # Readiness (fullauto 62haf-ser76): OPTIONAL, so absence is silent; but a PRESENT value outside the
    # closed enum is an error, reported by `ipd_lint.check_metadata` as IPD-M104. This enum check
    # lives HERE rather than in the `aw check` surface that Priority/Work-Kind use, and the
    # distinction is the vocabulary's OWNER: `backlog.PRIORITIES`/`backlog.KINDS` are owned by
    # another module (so their check sits where the shared vocab is imported, avoiding a fork),
    # whereas `READINESS_VALUES` is defined in THIS module, exactly like the `Kind` and `Status`
    # enums validated a few lines above. No existing plan carries `Readiness:`, so this cannot
    # mass-fail the corpus. NOTE the auto-approve gate does NOT depend on this diagnostic: an
    # unrecognized value already fails closed at `read_readiness` (returns None -> refuse).
    readiness = fields.get(META_READINESS)
    if readiness is not None and readiness.strip().lower() not in READINESS_VALUES:
        errors.append(
            MetaError(
                META_READINESS,
                "unrecognized readiness value (expected one of "
                + ", ".join(sorted(READINESS_VALUES))
                + ")",
            )
        )

    # Id: the stable plan citation handle (legacy id6 or current MNCuVCu-CuVCuMN, from the shared core).
    plan_id = fields.get("Id")
    if plan_id is not None and not _core.is_valid_artifact_id(plan_id.strip()):
        errors.append(
            MetaError(
                "Id",
                "Id must be a legacy 6-char base36-lowercase id or a "
                "MNCuVCu-CuVCuMN id such as 43bim-tox82",
            )
        )

    # Date: required field whose value must be an ISO calendar date (YYYY-MM-DD),
    # exempting the literal <YYYY-MM-DD> template placeholder. Sited here beside
    # the Kind/Status/Readiness/Id checks because the grammar is owned by this module
    # and the check is pure (no repo, no cutover, no date.today()).
    date_val = fields.get("Date")
    if date_val is not None:
        clean_date = date_val.strip()
        if clean_date != TEMPLATE_DATE_PLACEHOLDER:
            m = _DATE_RE.match(clean_date)
            valid_date = False
            if m:
                y, month, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                try:
                    datetime.date(y, month, d)
                    valid_date = True
                except ValueError:
                    valid_date = False
            if not valid_date:
                errors.append(
                    MetaError(
                        "Date",
                        "Date must be an ISO calendar date (YYYY-MM-DD)",
                    )
                )

    # Set/Order pairing + Order rules.
    has_set = "Set" in fields
    has_order = "Order" in fields
    if has_set != has_order:
        errors.append(MetaError("Set/Order", "Set and Order are required together"))
    # setidlen 90noc-joc23 E-05 (catalog I-17): the setid LENGTH refusal. Only the ERROR tier lives here,
    # because this validator is PURE (no repo, so no cutover to read) and an error is the one tier
    # that is unconditional: a setid over the maximum is refused on any plan a human is currently
    # authoring, and a TERMINAL plan never reaches this check at all (`ipd_lint.lint_text` returns the
    # `legacy` disposition for a terminal directory before calling `check_metadata`). The 15-24 WARNING
    # tier is deliberately NOT here: it is a non-blocking authoring nudge and belongs in
    # `LintResult.advisories`, where it cannot flip a disposition (see `ipd_lint.check_setid_length`).
    #
    # THE THRESHOLD IS THE SHIPPED DEFAULT, NOT A SECOND POLICY. `config.SETID_MAX_LENGTH_DEFAULT` is
    # imported rather than re-spelled so this file cannot disagree with `config.get_setid_policy`
    # about the boundary that has zero margin (the longest real setid is EXACTLY 24, so the comparison
    # must be `>` and not `>=`). A repository that RAISES `setids.max_length` is honored by the
    # repo-aware surfaces (`aw check`, the authoring guards); this pure check applies the default
    # floor, which is the same compromise `carrier_severity_for_plan` makes with its own constant.
    if has_set:
        from agent_workflows import config as _config

        setid = (fields.get("Set") or "").split("(")[0].strip().split(" ")[0].strip()
        if setid and len(setid) > _config.SETID_MAX_LENGTH_DEFAULT:
            errors.append(
                MetaError(
                    "Set",
                    f"setid is {len(setid)} characters, over the "
                    f"{_config.SETID_MAX_LENGTH_DEFAULT}-character maximum "
                    f"(<= {_config.SETID_WARN_LENGTH_DEFAULT} preferred)",
                )
            )
    if has_order:
        order_raw = fields.get("Order", "").strip()
        try:
            order_val: Optional[int] = int(order_raw)
        except ValueError:
            order_val = None
            errors.append(MetaError("Order", "Order must be an integer"))
        if order_val is not None and kind == KIND_ORCHESTRATOR and order_val != 0:
            errors.append(MetaError("Order", "orchestrator Order must be 0"))
        if order_val is not None and kind == KIND_CHILD and order_val < 1:
            errors.append(MetaError("Order", "child Order must be an integer >= 1"))

    # Approval iff Status is approved (auto-approved does NOT carry human Approval).
    has_approval = META_APPROVAL in fields
    if status == "approved" and not has_approval:
        errors.append(
            MetaError(META_APPROVAL, "Approval is required when Status is approved")
        )
    if status != "approved" and has_approval:
        errors.append(
            MetaError(
                META_APPROVAL, "Approval must be absent unless Status is approved"
            )
        )

    # Quarantine trio: all-or-none, nonterminal only.
    present_q = [f for f in META_QUARANTINE_TRIO if f in fields]
    if present_q and len(present_q) != len(META_QUARANTINE_TRIO):
        errors.append(
            MetaError(
                "Quarantine",
                "Quarantine, Quarantine owner, and Quarantine follow-up are required together",
            )
        )
    if present_q and status is not None and status in TERMINAL:
        errors.append(
            MetaError("Quarantine", "only nonterminal plans may be quarantined")
        )

    # Path/status combination (when directory known).
    if status is not None and directory is not None:
        errors.extend(_check_path_status(status, directory))

    return errors


def _check_path_status(status: str, directory: str) -> List[MetaError]:
    errors: List[MetaError] = []
    if status in TERMINAL:
        # For terminal statuses the disposition directory name equals the status
        # (executed/superseded/not-executed); `done` is an accepted alias handled upstream.
        if directory != status:
            errors.append(
                MetaError(
                    "Status",
                    "terminal Status must live in the matching terminal directory",
                )
            )
    elif status in STANDING:
        if directory != "reusable":
            errors.append(
                MetaError(
                    "Status", "reusable Status must live in the reusable directory"
                )
            )
    else:  # pre-terminal
        if directory not in ("pending", ""):
            errors.append(
                MetaError(
                    "Status",
                    "pre-terminal Status must live under the pending/ directory",
                )
            )
    return errors


# --------------------------------------------------------------------------------------
# Scope-Paths allowlist grammar (Order 74set-jog30)
# --------------------------------------------------------------------------------------
#
# A plan's `Scope-Paths` value is EITHER the reserved sentinel `grandfathered` OR a
# comma-separated allowlist of repo-relative literal paths / bounded pathspecs the plan may
# change. The grammar is deliberately conservative so a later finalize transaction can compare
# it against the real changed paths without ambiguity:
#
#   * repo-relative only: an absolute path (leading `/`) or a Windows drive/UNC path is rejected;
#   * no parent escape: any `..` path segment is rejected (a plan cannot scope outside the repo);
#   * no repo-wide blast radius: a bare `*`/`**`, a root-level `**`/`*` (e.g. `**`, `**/x`,
#     `*.py` at the root, `*`), or the repo root `.`/`/` is rejected;
#   * a directory-bounded pathspec IS allowed (e.g. `tests/`, `agent_workflows/**`,
#     `agent_workflows/*.py`, `docs/**/*.md`) because its blast radius is bounded by a leading
#     concrete directory segment;
#   * the plan's OWN lifecycle artifacts are IMPLICIT and need not be listed: the plan file
#     itself under `.aw/records/plans/**` and its metadata log `.aw/records/meta/<id6>.jsonl`
#     (legacy `.aw/records/plans/INDEX.md` and `.aw/records/**/index.md` entries remain in
#     `SCOPE_PATHS_IMPLICIT_ALLOWANCES` only until cutover cleanup);
#   * a GENERATED file that a plan produces MUST be declared like any other path (there is no
#     implicit generated-file exception beyond the lifecycle artifacts above).
#
# `grandfathered` is a whole-value sentinel: it may not be mixed with real entries.

# Repo-relative lifecycle artifacts every plan may touch without declaring them.
SCOPE_PATHS_IMPLICIT_ALLOWANCES: Tuple[str, ...] = (
    ".aw/records/plans/**",  # the plan file itself moving through the lifecycle
    ".aw/records/plans/INDEX.md",  # the plans index refresh
    ".aw/records/**/index.md",  # a records-tree manifest/index refresh
)

# A path SEGMENT that is a bare repo-wide glob (rejected at the ROOT position only).
_SCOPE_ROOT_GLOB_SEGMENTS: FrozenSet[str] = frozenset(("*", "**"))
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")


def scope_paths_implicit_allowances() -> Tuple[str, ...]:
    """Return the repo-relative lifecycle-artifact pathspecs every plan may touch implicitly."""
    return SCOPE_PATHS_IMPLICIT_ALLOWANCES


def _scope_path_entry_error(entry: str) -> Optional[str]:
    """Validate ONE Scope-Paths allowlist entry (not the `grandfathered` sentinel).

    Returns an error string, or None when the entry is a legal repo-relative literal path or
    bounded pathspec. Pure; performs no filesystem access.
    """
    raw = entry.strip()
    if not raw:
        return "empty path entry"
    # Reject absolute / drive / UNC paths.
    if raw.startswith("/") or raw.startswith("\\"):
        return "absolute paths are not allowed (use a repo-relative path): {0}".format(
            raw
        )
    if _WINDOWS_DRIVE_RE.match(raw):
        return "absolute paths are not allowed (use a repo-relative path): {0}".format(
            raw
        )
    # Normalize separators for segment analysis (a stored pathspec may use `/`).
    norm = raw.replace("\\", "/")
    if norm in (".", "./", "/"):
        return "the repo root is too broad to be a scope path: {0}".format(raw)
    segments = [seg for seg in norm.split("/") if seg != ""]
    if not segments:
        return "empty path entry"
    # No parent escape anywhere in the path.
    if any(seg == ".." for seg in segments):
        return "parent-directory escape ('..') is not allowed: {0}".format(raw)
    # No repo-wide blast radius at the ROOT position (first segment). A `**`/`*` deeper in the
    # path is bounded by the concrete leading directory and is allowed.
    if segments[0] in _SCOPE_ROOT_GLOB_SEGMENTS:
        return "repo-wide glob is too broad (bound it under a directory): {0}".format(
            raw
        )
    # A root-level filename glob (e.g. `*.py`, `*.md` at the repo root) is also too broad.
    if len(segments) == 1 and "*" in segments[0]:
        return "root-level glob is too broad (bound it under a directory): {0}".format(
            raw
        )
    return None


def is_todo_scope_placeholder(value: Any) -> bool:
    """True when a ``scope_paths`` value (string or list) still carries a scaffold ``TODO`` placeholder."""
    if isinstance(value, str):
        s = value.strip()
        return s == "TODO" or s.startswith(("TODO ", "TODO(", "TODO:"))
    if isinstance(value, (list, tuple)):
        return any(is_todo_scope_placeholder(item) for item in value)
    return False


def parse_scope_paths(value: str) -> Tuple[List[str], bool, List[str]]:
    """Parse a `Scope-Paths` metadata value.

    Returns ``(paths, is_grandfathered, errors)`` where ``paths`` is the list of declared
    allowlist entries (empty when grandfathered), ``is_grandfathered`` is True iff the value is
    exactly the reserved sentinel, and ``errors`` lists grammar violations. Pure.
    """
    v = value.strip()
    if v == SCOPE_PATHS_GRANDFATHERED:
        return [], True, []
    if v == "":
        return [], False, ["Scope-Paths must not be empty"]
    # planprio 17mox-xoc89 E-12: the scaffold's placeholder (`TODO (comma-separated repo-relative paths or
    # pathspecs)`) is NOT a path. Before this, it parsed as one relative entry and passed the
    # ready-to-execute gate, so a plan approved with the placeholder still in place linted clean. The
    # test is the leading `TODO` token, the marker every scaffold placeholder in this module uses.
    if is_todo_scope_placeholder(v):
        return (
            [],
            False,
            [
                "Scope-Paths is still the scaffold placeholder; declare the repo-relative paths this "
                "plan may change"
            ],
        )
    entries = [tok.strip() for tok in v.split(",")]
    errors: List[str] = []
    # The sentinel may not be mixed with real entries.
    if any(tok == SCOPE_PATHS_GRANDFATHERED for tok in entries):
        errors.append(
            "the 'grandfathered' sentinel must be the whole Scope-Paths value, not one entry"
        )
    paths = [tok for tok in entries if tok]
    if not paths:
        errors.append("Scope-Paths must list at least one path")
    for entry in paths:
        if entry == SCOPE_PATHS_GRANDFATHERED:
            continue
        err = _scope_path_entry_error(entry)
        if err:
            errors.append(err)
    return paths, False, errors


def canonical_scope_paths(
    value: Union[str, Sequence[str]],
) -> Tuple[Optional[List[str]], Optional[str]]:
    """Validate and canonicalize a ``Scope-Paths`` value into its metadata-log ``list[str]`` form.

    Accepts either a comma-separated string or a sequence of space/comma-separated tokens. Returns
    ``(canonical_list, None)`` on success (``["grandfathered"]`` for the sentinel, or a
    deduplicated order-preserving list of repo-relative paths/pathspecs), or ``(None, error)`` on
    any grammar violation or scaffold ``TODO`` placeholder. Pure.
    """
    if isinstance(value, str):
        raw = value
    else:
        raw = ", ".join(str(tok) for tok in value if tok is not None)
    paths, is_grandfathered, errors = parse_scope_paths(raw)
    if errors:
        return None, "; ".join(errors)
    if is_grandfathered:
        return [SCOPE_PATHS_GRANDFATHERED], None
    return list(dict.fromkeys(paths)), None


def parse_plan_priority(value: str) -> Tuple[Optional[str], bool, Optional[str]]:
    """Parse a `Priority` metadata value on an IPD (planprio 17mox-xoc89 E-02).

    Returns ``(priority, is_grandfathered, error)`` where ``is_grandfathered`` is True
    iff value is PLAN_PRIORITY_GRANDFATHERED. When valid, ``priority`` is the vocabulary
    value (or None if grandfathered). Pure.
    """
    from agent_workflows import backlog as _backlog

    v = value.strip()
    if v == PLAN_PRIORITY_GRANDFATHERED:
        return None, True, None
    if v in _backlog.PRIORITIES:
        return v, False, None
    if v == PLAN_PRIORITY_UNRESOLVED:
        return (
            None,
            False,
            "Priority is still the 'unresolved' scaffold sentinel; declare low, medium, or high",
        )
    if not v:
        return None, False, "Priority must not be empty"
    return None, False, f"priority not in {sorted(_backlog.PRIORITIES)}: {v!r}"


def parse_plan_work_kind(value: str) -> Tuple[Optional[str], bool, Optional[str]]:
    """Parse a `Work-Kind` metadata value on an IPD (planprio 17mox-xoc89 E-02).

    Returns ``(work_kind, is_grandfathered, error)`` where ``is_grandfathered`` is True
    iff value is PLAN_WORK_KIND_GRANDFATHERED. When valid, ``work_kind`` is the vocabulary
    value (or None if grandfathered). Pure.
    """
    from agent_workflows import backlog as _backlog

    v = value.strip()
    if v == PLAN_WORK_KIND_GRANDFATHERED:
        return None, True, None
    if v in _backlog.KINDS:
        return v, False, None
    if v == PLAN_WORK_KIND_UNRESOLVED:
        return (
            None,
            False,
            "Work-Kind is still the 'unresolved' scaffold sentinel; declare bug, feature, chore, security, or followup",
        )
    if not v:
        return None, False, "Work-Kind must not be empty"
    return None, False, f"work kind not in {sorted(_backlog.KINDS)}: {v!r}"


# --------------------------------------------------------------------------------------
# Item-Dependencies grammar (Order 90sut-kay64, ipddeps Set; spec 76hik-sih74 2.7-2.8)
# --------------------------------------------------------------------------------------
#
# A whole-plan, id6-grounded statement of CROSS-IPD prerequisites. The value is one of:
#   * `none`        - an explicit assertion of zero cross-IPD dependencies (parses to []).
#   * `unresolved`  - the reserved scaffold sentinel: declared-but-not-ready (parses to [] with
#                     ``ready=False``; a legal recognized value, NOT an execution edge).
#   * a comma-separated list of typed edges, each one of:
#         executed:<id6>              (target is an IPD that must be in the executed state)
#         exists:<type>:<id6>         (target of <type> must simply exist)
#         state:<type>:<status>:<id6> (target of <type> must be in <status>)
#     where <type> in {ipd, spec, backlog}. `state:ipd:executed:<id6>` is ILLEGAL and must be
#     written as `executed:<id6>` (so the "must be executed" edge has ONE canonical spelling).
#
# This parser validates SYNTAX only (Order 90sut-kay64 scope). Edge-target RESOLUTION (does the id6
# name a real artifact) and the DAG (dangling / cycle / ambiguity) live in child 02's shared
# predicate. Kept deliberately disjoint from the intra-plan `parse_depends_on` (E-ids): an E-id is
# never a legal Item-Dependencies token, and an id6 is never a legal `Depends on:` token.

ITEM_DEP_TYPES: Tuple[str, ...] = ("ipd", "spec", "backlog")
# Valid target statuses per type (used only to reject an obviously wrong pairing at the syntax
# layer; the authoritative status vocabulary lives in the plans/specs/backlog modules and is
# re-checked at resolution time by child 02). `ipd` deliberately omits `executed` here because
# `state:ipd:executed:` is redirected to the canonical `executed:` edge.
_ITEM_DEP_STATE_STATUSES: Dict[str, FrozenSet[str]] = {
    "ipd": frozenset(
        ("draft", "to-review", "reviewed", "approved", "auto-approved", "reusable")
    ),
    # Set placelib (74jeb-zah88) E-05: DERIVED from `lifecycle_dirs.LIFECYCLE_SUBDIRS["specs"]`, never re-listed.
    "spec": frozenset(_LD.LIFECYCLE_SUBDIRS["specs"]),
    # bklgrad Order 01 (34fux-siv85) E-08: DERIVED from `backlog.STATUSES`, never re-listed. A second
    # hardcoded copy here is what made `state:backlog:graduated:<id6>` unparseable when `graduated`
    # was added to the backlog vocabulary, so the two sets are now provably identical by construction
    # (GUIDING_PRINCIPLES P8) and a future status addition cannot silently desync this gate.
    "backlog": _backlog.STATUSES,
}
# Kind rank for canonical ordering: executed < exists < state, then type, then status, then project, then id6.
_ITEM_DEP_KIND_RANK: Dict[str, int] = {"executed": 0, "exists": 1, "state": 2}
# Matches artifact_naming._LEGACY_KEBAB_SETID_RE so both mnemonic and legacy/singleton setids parse
# while rejecting path traversal, uppercase, whitespace, and trailing newlines (OQ-02 Option 1).
_ITEM_DEP_SETID_RE = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\Z", re.ASCII)


class ItemDependency(NamedTuple):
    """One parsed cross-IPD dependency edge (R4.1, OQ-02 Option 1).

    ``kind`` is ``executed`` | ``exists`` | ``state``. ``target_type`` is the artifact type
    (``ipd``/``spec``/``backlog``; always ``ipd`` for an artifact ``executed`` edge) or ``"set"``
    for a Set target (``executed:[<name>/]set/<setid>``, ``exists:set:[<name>/]set/<setid>``).
    ``status`` is the required status for a ``state`` edge (else None). ``id6`` is the target's
    stable artifact ID, or the ``<setid>`` when ``target_type == "set"``. ``project`` is the
    optional federation project qualifier (``None`` for local targets).
    """

    kind: str
    target_type: str
    status: Optional[str]
    id6: str
    project: Optional[str] = None

    @property
    def is_set_target(self) -> bool:
        """True when this edge targets a Set rather than an individual artifact."""
        return self.target_type == "set"

    @property
    def set_id(self) -> Optional[str]:
        """Return the target Set ID when ``is_set_target`` is True, else None."""
        return self.id6 if self.target_type == "set" else None

    def canonical(self) -> str:
        """Render this edge back to its canonical token form."""
        if self.is_set_target:
            target = (
                "{0}/set/{1}".format(self.project, self.id6)
                if self.project
                else "set/{0}".format(self.id6)
            )
        else:
            target = (
                "{0}/{1}".format(self.project, self.id6) if self.project else self.id6
            )
        if self.kind == "executed":
            return "executed:{0}".format(target)
        if self.kind == "exists":
            return "exists:{0}:{1}".format(self.target_type, target)
        return "state:{0}:{1}:{2}".format(self.target_type, self.status, target)

    def _sort_key(self) -> Tuple[int, str, str, str, str]:
        return (
            _ITEM_DEP_KIND_RANK.get(self.kind, 99),
            self.target_type,
            self.status or "",
            self.project or "",
            self.id6,
        )


def normalize_self_qualified(
    edge: ItemDependency, local_project: Optional[str]
) -> ItemDependency:
    """Normalize a self-qualified edge to its unqualified local form (D9).

    When ``edge.project`` matches ``local_project`` (a non-empty federation name), returns a
    copy of ``edge`` with ``project=None``. Otherwise returns ``edge`` unchanged. Pure.
    """
    if local_project and edge.project is not None and edge.project == local_project:
        return edge._replace(project=None)
    return edge


def _parse_item_dependency_target(
    raw_target: str,
    *,
    kind: str,
    tok: str,
    allow_set: bool,
    require_set: bool,
) -> Tuple[Optional[str], Optional[str], bool, Optional[str]]:
    """Parse an edge target into ``(project, target_id, is_set, error)``. Pure.

    Recognizes:
      * ``<id6>`` (local artifact)
      * ``<name>/<id6>`` (qualified artifact)
      * ``set/<setid>`` (local Set target, when ``allow_set=True``)
      * ``<name>/set/<setid>`` (qualified Set target, when ``allow_set=True``)
    """
    if not raw_target:
        return None, None, False, "{0} target is empty in {1!r}".format(kind, tok)
    if "/" not in raw_target:
        if require_set:
            return (
                None,
                None,
                False,
                "exists:set target {0!r} must be 'set/<setid>' or '<name>/set/<setid>' "
                "in {1!r}".format(raw_target, tok),
            )
        if not _core.is_valid_artifact_id(raw_target):
            return (
                None,
                None,
                False,
                "{0} target {1!r} is not a legacy 6-char base36 id or a "
                "MNCuVCu-CuVCuMN id".format(kind, raw_target),
            )
        return None, raw_target, False, None

    segs = raw_target.split("/")
    if any(not s for s in segs):
        return (
            None,
            None,
            False,
            "malformed {0} target {1!r} (empty slash segment) in {2!r}".format(
                kind, raw_target, tok
            ),
        )
    if len(segs) == 2:
        first, second = segs
        if first == "set":
            if not allow_set:
                return (
                    None,
                    None,
                    False,
                    "Set target {0!r} is not valid for this edge type in {1!r}".format(
                        raw_target, tok
                    ),
                )
            if not _ITEM_DEP_SETID_RE.match(second):
                return (
                    None,
                    None,
                    False,
                    "invalid Set id {0!r} in {1!r} (must be lowercase ASCII "
                    "alphanumeric/kebab)".format(second, tok),
                )
            return None, second, True, None
        if require_set:
            return (
                None,
                None,
                False,
                "exists:set target {0!r} must be 'set/<setid>' or '<name>/set/<setid>' "
                "in {1!r}".format(raw_target, tok),
            )
        if not _project_schema.validate_federation_name(first):
            return (
                None,
                None,
                False,
                "invalid project qualifier {0!r} in {1!r} (must be lowercase ASCII "
                "kebab-case)".format(first, tok),
            )
        if not _core.is_valid_artifact_id(second):
            return (
                None,
                None,
                False,
                "{0} target {1!r} is not a legacy 6-char base36 id or a "
                "MNCuVCu-CuVCuMN id".format(kind, second),
            )
        return first, second, False, None
    if len(segs) == 3:
        project, mid, setid = segs
        if mid != "set":
            return (
                None,
                None,
                False,
                "malformed {0} target {1!r} (expected '<name>/set/<setid>') in {2!r}".format(
                    kind, raw_target, tok
                ),
            )
        if not allow_set:
            return (
                None,
                None,
                False,
                "Set target {0!r} is not valid for this edge type in {1!r}".format(
                    raw_target, tok
                ),
            )
        if not _project_schema.validate_federation_name(project):
            return (
                None,
                None,
                False,
                "invalid project qualifier {0!r} in {1!r} (must be lowercase ASCII "
                "kebab-case)".format(project, tok),
            )
        if not _ITEM_DEP_SETID_RE.match(setid):
            return (
                None,
                None,
                False,
                "invalid Set id {0!r} in {1!r} (must be lowercase ASCII "
                "alphanumeric/kebab)".format(setid, tok),
            )
        return project, setid, True, None
    return (
        None,
        None,
        False,
        "malformed {0} target {1!r} (too many '/' segments) in {2!r}".format(
            kind, raw_target, tok
        ),
    )


def _parse_item_dependency_edge(
    tok: str,
) -> Tuple[Optional[ItemDependency], Optional[str]]:
    """Parse ONE edge token. Returns (edge, error). Pure."""
    parts = tok.split(":")
    kind = parts[0]
    if kind == "executed":
        if len(parts) != 2:
            return (
                None,
                "executed edge must be 'executed:[<name>/]<id6>' or "
                "'executed:[<name>/]set/<setid>' in {0!r}".format(tok),
            )
        project, target_id, is_set, err = _parse_item_dependency_target(
            parts[1],
            kind="executed",
            tok=tok,
            allow_set=True,
            require_set=False,
        )
        if err is not None or target_id is None:
            return None, err
        ttype = "set" if is_set else "ipd"
        return ItemDependency("executed", ttype, None, target_id, project), None
    if kind == "exists":
        if len(parts) != 3:
            return (
                None,
                "exists edge must be 'exists:<type>:[<name>/]<id6>' or "
                "'exists:set:[<name>/]set/<setid>' in {0!r}".format(tok),
            )
        target_type, raw_target = parts[1], parts[2]
        if target_type == "set":
            project, target_id, _is_set, err = _parse_item_dependency_target(
                raw_target,
                kind="exists",
                tok=tok,
                allow_set=True,
                require_set=True,
            )
            if err is not None or target_id is None:
                return None, err
            return ItemDependency("exists", "set", None, target_id, project), None
        if target_type not in ITEM_DEP_TYPES:
            return None, "exists edge type {0!r} must be one of {1} in {2!r}".format(
                target_type, list(ITEM_DEP_TYPES) + ["set"], tok
            )
        project, target_id, _is_set, err = _parse_item_dependency_target(
            raw_target,
            kind="exists",
            tok=tok,
            allow_set=False,
            require_set=False,
        )
        if err is not None or target_id is None:
            return None, err
        return ItemDependency("exists", target_type, None, target_id, project), None
    if kind == "state":
        if len(parts) != 4:
            return (
                None,
                "state edge must be 'state:<type>:<status>:[<name>/]<id6>' in {0!r}".format(
                    tok
                ),
            )
        target_type, status, raw_target = parts[1], parts[2], parts[3]
        if target_type == "set":
            return (
                None,
                "state edge does not support 'set' targets in {0!r}; use "
                "'executed:[<name>/]set/<setid>' or 'exists:set:[<name>/]set/<setid>'".format(
                    tok
                ),
            )
        if target_type not in ITEM_DEP_TYPES:
            return None, "state edge type {0!r} must be one of {1} in {2!r}".format(
                target_type, list(ITEM_DEP_TYPES), tok
            )
        if target_type == "ipd" and status == "executed":
            return (
                None,
                "state:ipd:executed:<id6> is illegal; use the canonical 'executed:<id6>' "
                "edge in {0!r}".format(tok),
            )
        if status not in _ITEM_DEP_STATE_STATUSES.get(target_type, frozenset()):
            return (
                None,
                "state edge status {0!r} is not valid for type {1!r} in {2!r}".format(
                    status, target_type, tok
                ),
            )
        project, target_id, _is_set, err = _parse_item_dependency_target(
            raw_target,
            kind="state",
            tok=tok,
            allow_set=False,
            require_set=False,
        )
        if err is not None or target_id is None:
            return None, err
        return ItemDependency("state", target_type, status, target_id, project), None
    if E_ID_STRICT.match(tok):
        return (
            None,
            "{0!r} is an E-* id (intra-plan 'Depends on:'), not a cross-IPD "
            "Item-Dependencies edge".format(tok),
        )
    return (
        None,
        "unrecognized Item-Dependencies edge {0!r} (expected "
        "executed:/exists:/state:)".format(tok),
    )


def parse_item_dependencies(
    value: str,
) -> Tuple[List[ItemDependency], bool, Optional[str]]:
    """Parse an `Item-Dependencies` metadata value (spec 76hik-sih74 2.7).

    Returns ``(edges, ready, error)``:
      * ``edges``  - the parsed edges in CANONICAL order (empty for `none`/`unresolved`/empty).
      * ``ready``  - False iff the value is the `unresolved` scaffold sentinel (or an error);
                     True for `none` and for any well-formed edge list.
      * ``error``  - a specific message for the FIRST violation, else None.

    Rejects: a self-edge is NOT detectable here (the parser does not know the plan's own id6 -
    that check lives in child 02's resolver, which has the owning plan). This function rejects
    duplicate edges, `none`/`unresolved` mixed with edges, malformed tokens, bad type/status
    pairings, E-ids, and `state:ipd:executed:`. Pure.
    """
    v = value.strip()
    if v == "":
        # An empty value is treated as an explicit `none` for tolerance, but is NOT ready-blocking.
        return [], True, None
    if v == ITEM_DEPENDENCIES_UNRESOLVED:
        return [], False, None
    if v == ITEM_DEPENDENCIES_NONE:
        return [], True, None
    tokens = [tok.strip() for tok in v.split(",")]
    # A sentinel may not be mixed with real edges.
    if any(tok == ITEM_DEPENDENCIES_NONE for tok in tokens):
        return (
            [],
            True,
            "'none' must be the whole Item-Dependencies value, not one edge",
        )
    if any(tok == ITEM_DEPENDENCIES_UNRESOLVED for tok in tokens):
        return (
            [],
            False,
            "'unresolved' must be the whole Item-Dependencies value, not one edge",
        )
    edges: List[ItemDependency] = []
    seen: set = set()
    for tok in tokens:
        if not tok:
            return [], True, "empty Item-Dependencies edge (stray comma)"
        edge, err = _parse_item_dependency_edge(tok)
        if err:
            return [], True, err
        assert edge is not None
        canon = edge.canonical()
        if canon in seen:
            return [], True, "duplicate Item-Dependencies edge {0!r}".format(canon)
        seen.add(canon)
        edges.append(edge)
    edges.sort(key=lambda e: e._sort_key())
    return edges, True, None


def canonical_item_dependencies(value: str) -> Tuple[Optional[str], Optional[str]]:
    """Return (canonical_value, error) for an `Item-Dependencies` input.

    The canonical value is `none`, `unresolved`, or the canonically-ordered comma+space-joined
    edge list. On error, returns (None, error). Used by the `aw ipd dependencies set` setter to
    normalize before writing. Pure.
    """
    edges, ready, err = parse_item_dependencies(value)
    if err:
        return None, err
    v = value.strip()
    if v == ITEM_DEPENDENCIES_UNRESOLVED:
        return ITEM_DEPENDENCIES_UNRESOLVED, None
    if not edges:
        return ITEM_DEPENDENCIES_NONE, None
    return ", ".join(e.canonical() for e in edges), None


# --------------------------------------------------------------------------------------
# Cross-IPD dependency RULE FAMILY (ipddeps Order 75zec-yag10; spec 76hik-sih74 2.9-2.11).
# One shared rule-id vocabulary consumed by the check_engine evaluator, phased ipd lint, and the
# child-03 hook, so the surfaces cannot diverge.
# --------------------------------------------------------------------------------------

RULE_IPD_DEP_MISSING = "check.ipd-missing-dependency-statement"
RULE_IPD_DEP_UNRESOLVED = "check.ipd-dependency-unresolved"
RULE_IPD_DEP_MALFORMED = "check.ipd-dependency-malformed"
RULE_IPD_DEP_DANGLING = "check.ipd-dependency-dangling"
RULE_IPD_DEP_AMBIGUOUS = "check.ipd-dependency-ambiguous"
RULE_IPD_DEP_CYCLE = "check.ipd-dependency-cycle"
RULE_IPD_DEP_RETIRED_TARGET = "check.ipd-dependency-retired-target"
# Federated dependency and federation-config rule vocabulary (Set awfed Order 03, 88nir-mam44).
RULE_IPD_DEP_UNDECLARED_PEER = "check.ipd-dependency-undeclared-peer"
RULE_IPD_DEP_PEER_UNAVAILABLE = "check.ipd-dependency-peer-unavailable"
RULE_IPD_DEP_AMBIGUOUS_PEER = "check.ipd-dependency-ambiguous-peer"
RULE_IPD_DEP_SELF_QUALIFIED = "check.ipd-dependency-self-qualified"
RULE_FEDERATION_INVALID_CONFIG = "check.federation-invalid-config"
RULE_FEDERATION_UNSUPPORTED_BACKEND = "check.federation-unsupported-backend"

# The type token used in an edge maps to the artifact record_type used by the resolver.
ITEM_DEP_TYPE_TO_RECORD_TYPE: Dict[str, str] = {
    "ipd": "plans",
    "spec": "specs",
    "backlog": "backlog",
}

_CycleNode = TypeVar("_CycleNode", str, "QualifiedId")


def _cycle_node_sort_key(node: Any) -> Tuple[int, str, str]:
    """None-safe deterministic sort key for bare ``str`` or ``QualifiedId(project, id6)`` nodes (D2)."""
    if isinstance(node, str):
        return (0, "", node)
    if hasattr(node, "project") and hasattr(node, "id6"):
        return (1, getattr(node, "project") or "", str(getattr(node, "id6")))
    if isinstance(node, tuple) and len(node) == 2:
        return (1, str(node[0] or ""), str(node[1]))
    return (2, "", str(node))


def item_dependency_cycles(
    edges_by_plan: Mapping[_CycleNode, Sequence[_CycleNode]],
) -> List[List[_CycleNode]]:
    """Detect directed cycles in the IPD->IPD dependency graph. Pure.

    Accepts either legacy ``Dict[str, List[str]]`` (bare ``id6`` nodes) or federated
    ``Dict[QualifiedId, List[QualifiedId]]`` (collision-safe ``(project, id6)`` nodes per D2).
    Only IPD-typed artifact edges participate; spec/backlog/Set targets are graph leaves. Returns
    each detected cycle as a list of nodes in visitation order (the first repeated node closes the
    cycle); returns ``[]`` when the graph is acyclic. Deterministic: nodes and neighbors are
    visited in ``None``-safe sorted order so the reported cycles are stable.
    """
    WHITE, GRAY, BLACK = 0, 1, 2
    color: Dict[_CycleNode, int] = {}
    cycles: List[List[_CycleNode]] = []
    nodes = sorted(edges_by_plan.keys(), key=_cycle_node_sort_key)

    def visit(node: _CycleNode, stack: List[_CycleNode]) -> None:
        color[node] = GRAY
        stack.append(node)
        for nxt in sorted(edges_by_plan.get(node, ()), key=_cycle_node_sort_key):
            if nxt not in edges_by_plan:
                # target is not itself an owner in the graph (leaf / external) - no cycle through it
                continue
            state = color.get(nxt, WHITE)
            if state == GRAY:
                # found a back-edge: close the cycle from where nxt appears in the stack
                if nxt in stack:
                    idx = stack.index(nxt)
                    cycles.append(stack[idx:] + [nxt])
            elif state == WHITE:
                visit(nxt, stack)
        stack.pop()
        color[node] = BLACK

    for n in nodes:
        if color.get(n, WHITE) == WHITE:
            visit(n, [])
    # De-duplicate cycles by their normalized node set (a cycle may be discovered from several starts).
    seen: set = set()
    unique: List[List[_CycleNode]] = []
    for cyc in cycles:
        key = frozenset(cyc)
        if key not in seen:
            seen.add(key)
            unique.append(cyc)
    return unique


# --------------------------------------------------------------------------------------
# Identifier grammar + allocation watermark (spec Sections 5.1, 5.6)
# --------------------------------------------------------------------------------------

# Execution / validation identifiers. `\b`-clean so `grep -E '\bE-01\b'` matches in name and prose.
E_ID_RE = re.compile(r"\bE-([0-9]{2,})\b")
V_ID_RE = re.compile(r"\bV-([0-9]{2,})\b")
# A validation row header: "- [ ] V-NN validates E-MM".
V_ROW_RE = re.compile(r"^- \[[ x]\] (V-[0-9]{2,}) validates (E-[0-9]{2,})\b")
# An execution leaf header: "- [ ] E-NN <action>".
E_ROW_RE = re.compile(r"^- \[[ x]\] (E-[0-9]{2,})\b")
_DEPENDS_TOKEN_RE = re.compile(r"^E-[0-9]{2,}$")

E_ID_STRICT = re.compile(r"^E-[0-9]{2,}$")
V_ID_STRICT = re.compile(r"^V-[0-9]{2,}$")


def suffix_of(identifier: str) -> Optional[int]:
    """Return the integer suffix of an E-*/V-* id, or None if malformed."""
    if E_ID_STRICT.match(identifier) or V_ID_STRICT.match(identifier):
        return int(identifier.split("-", 1)[1])
    return None


def next_suffix(watermark: int) -> int:
    """The next allocatable suffix is watermark + 1 (NOT max-present-id), so a deleted highest id
    is never reused (spec Section 5.6)."""
    return watermark + 1


def watermark_error(
    watermark: Optional[int], present_e_suffixes: Sequence[int]
) -> Optional[str]:
    """Validate the allocation watermark against the present E ids (spec Section 5.6).

    Returns an error string, or None if valid. If any E exists the watermark is REQUIRED and MUST be
    >= the largest present E suffix.
    """
    if present_e_suffixes:
        if watermark is None:
            return "Highest E allocated is required once any E-* item exists"
        if watermark < max(present_e_suffixes):
            return "Highest E allocated must be >= the largest present E-* suffix"
    return None


def parse_depends_on(value: str) -> Tuple[List[str], Optional[str]]:
    """Parse a ``Depends on:`` value. Returns (ids, error). ``none`` (or empty) -> []."""
    v = value.strip()
    if v == "" or v.lower() == "none":
        return [], None
    ids = [tok.strip() for tok in v.split(",") if tok.strip()]
    for tok in ids:
        if not _DEPENDS_TOKEN_RE.match(tok):
            return ids, "Depends on must be 'none' or comma-separated E-* ids"
    return ids, None


def dependency_errors(edges: Dict[str, List[str]]) -> List[str]:
    """Given {E-id: [dep E-ids]}, return errors for missing targets, self-refs, and cycles."""
    errors: List[str] = []
    known = set(edges)
    for node, deps in edges.items():
        for dep in deps:
            if dep == node:
                errors.append("{0} depends on itself".format(node))
            elif dep not in known:
                errors.append("{0} depends on missing {1}".format(node, dep))
    # Cycle detection (DFS).
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in edges}

    def visit(n: str) -> bool:
        color[n] = GRAY
        for d in edges.get(n, []):
            if d not in color:
                continue
            if color[d] == GRAY:
                return True
            if color[d] == WHITE and visit(d):
                return True
        color[n] = BLACK
        return False

    for n in edges:
        if color[n] == WHITE and visit(n):
            errors.append("dependency cycle detected involving {0}".format(n))
            break
    return errors


def bijection_errors(e_ids: Sequence[str], v_targets: Dict[str, str]) -> List[str]:
    """Verify the 1:1 E<->V bijection (spec Section 5.3).

    ``e_ids`` = the execution ids present; ``v_targets`` = {V-id: targeted E-id}.
    """
    errors: List[str] = []
    e_set = set(e_ids)
    targeted: Dict[str, int] = {}
    for v_id, e_target in v_targets.items():
        # Suffix match rule: V-NN validates E-NN.
        if suffix_of(v_id) != suffix_of(e_target):
            errors.append("{0} must validate the matching-suffix E item".format(v_id))
        if e_target not in e_set:
            errors.append("{0} targets missing {1}".format(v_id, e_target))
        targeted[e_target] = targeted.get(e_target, 0) + 1
    for e_id in e_ids:
        cnt = targeted.get(e_id, 0)
        if cnt == 0:
            errors.append("{0} has no validation item".format(e_id))
        elif cnt > 1:
            errors.append("{0} has more than one validation item".format(e_id))
    return errors


# --------------------------------------------------------------------------------------
# Execution / validation state tables (spec Sections 5.2, 5.3)
# --------------------------------------------------------------------------------------

EXEC_STATES: FrozenSet[str] = frozenset(("pending", "performed", "blocked", "failed"))
VALIDATION_RESULTS: FrozenSet[str] = frozenset(("pending", "pass", "blocked", "failed"))

# Execution state -> whether the checkbox must be checked.
_EXEC_CHECKBOX = {
    "pending": False,
    "performed": True,
    "blocked": False,
    "failed": False,
}
# Execution states that REQUIRE an Execution note.
_EXEC_NOTE_REQUIRED: FrozenSet[str] = frozenset(("blocked", "failed"))


def execution_row_error(state: str, checked: bool, has_note: bool) -> Optional[str]:
    if state not in EXEC_STATES:
        return (
            f"unknown execution state '{state}' (expected one of "
            + ", ".join(sorted(EXEC_STATES))
            + ")"
        )
    if _EXEC_CHECKBOX[state] != checked:
        return "execution checkbox does not agree with state '{0}'".format(state)
    if state in _EXEC_NOTE_REQUIRED and not has_note:
        return "state '{0}' requires an Execution note".format(state)
    return None


# Validation result -> (checkbox checked, observed-evidence must be nonempty).
_VALIDATION_RULES = {
    "pending": (False, False),
    "pass": (True, True),
    "blocked": (False, True),
    "failed": (False, True),
}


def validation_row_error(
    result: str, checked: bool, observed_nonempty: bool
) -> Optional[str]:
    if result not in VALIDATION_RESULTS:
        return (
            f"unknown validation result '{result}' (expected one of "
            + ", ".join(sorted(VALIDATION_RESULTS))
            + ")"
        )
    want_checked, want_obs = _VALIDATION_RULES[result]
    if want_checked != checked:
        return "validation checkbox does not agree with result '{0}'".format(result)
    if want_obs and not observed_nonempty:
        return "result '{0}' requires nonempty Observed evidence".format(result)
    if not want_obs and observed_nonempty:
        return "result 'pending' must have empty Observed evidence"
    return None


def cross_state_error(exec_state: str, validation_result: str) -> Optional[str]:
    """E/V cross-constraints (spec Section 5.3)."""
    if validation_result in ("pass", "failed") and exec_state != "performed":
        return "validation '{0}' requires execution state 'performed'".format(
            validation_result
        )
    if exec_state in ("blocked", "failed") and validation_result == "pass":
        return "execution '{0}' must not have validation result 'pass'".format(
            exec_state
        )
    return None


# --------------------------------------------------------------------------------------
# Lint checkpoints (spec Section 9)
# --------------------------------------------------------------------------------------

CHECKPOINTS: Tuple[str, ...] = (
    "author",
    "review-finalize",
    "pre-execution",
    "pre-transition",
    "post-transition",
)


def checkpoint_allows_status(
    checkpoint: str, status: str, directory: Optional[str] = None
) -> bool:
    """Coarse compatibility of a requested checkpoint with a persisted status/directory.

    An incompatible combination is an error (spec Section 9.1). This encodes the conservative,
    deterministic subset; the linter adds the per-row state checks of Section 9.2.
    """
    if checkpoint not in CHECKPOINTS:
        return False
    if checkpoint == "pre-transition":
        # Must not already be terminal.
        return status not in TERMINAL
    if checkpoint == "post-transition":
        # Only meaningful once terminal.
        return status in TERMINAL
    if checkpoint == "pre-execution":
        # Must be at a ready-to-execute readiness tier or a standing reusable plan.
        # READY_TO_EXECUTE stays strictly {"approved", "auto-approved"} so approval-gated
        # consumers do not widen; standing reusable plans are admitted only at pre-execution.
        return status in READY_TO_EXECUTE or status in STANDING
    # author / review-finalize apply to pre-terminal drafting/review.
    return status in PRE_TERMINAL


# --------------------------------------------------------------------------------------
# Size thresholds (spec Section 8)
# --------------------------------------------------------------------------------------

MAX_TASK_GROUPS = 5  # warn when task-group H3 count exceeds this
MAX_E_LEAVES = 18  # warn when executable E-* leaf count exceeds this
SIZE_ASSESSMENTS: FrozenSet[str] = frozenset(("standard", "exception"))


def size_warning(task_group_count: int, e_leaf_count: int) -> bool:
    """True when either size threshold is exceeded (a warning + review trigger, not a cap)."""
    return task_group_count > MAX_TASK_GROUPS or e_leaf_count > MAX_E_LEAVES


# --------------------------------------------------------------------------------------
# Followability guidance (spec Section 8.2; research `22weq-nix66`, 2026-11-08) - ADVISORY ONLY
# --------------------------------------------------------------------------------------
#
# WHY THESE NUMBERS. Measured over 425 runner execute turns (research `22weq-nix66`): plans with at most 5
# E-items finished cleanly on the first attempt 62 to 66% of the time, plans with 8 or more 40%; plans
# declaring more than 8 Scope-Paths ran longer and retried more; a typical clean E-item changed about
# one file. The maintainer's ruling (2026-11-08) is that these are GUIDANCE, not caps: "We don't want
# overly large and complex plans. ... We want agents to make plans that obtuse and not-too-smart agents
# won't mess up when they can't hold too much in their head." So nothing here changes a disposition.

#: Advise splitting when a plan holds more E-items than this.
FOLLOWABLE_MAX_E_ITEMS = 5
#: Advise splitting when a plan declares more Scope-Paths entries than this (the plan's own file and
#: `.spec.md` files it amends are not counted: they are bookkeeping, not work surface).
FOLLOWABLE_MAX_SCOPE_PATHS = 8
#: Advise splitting one E-item that names more distinct concrete units (code paths, `module.symbol`
#: references, test modules) than this: past it an executor must track a list, not a step.
FOLLOWABLE_MAX_UNITS_PER_ITEM = 8

_UNIT_RE = re.compile(
    r"`([A-Za-z_][\w]*\.[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?|[\w./-]+\.(?:py|md|toml|json|yaml|yml|sh))`"
)


_CODE_SPAN_ANY_RE = re.compile(r"`([^`]+)`")
_PATH_IN_SPAN_RE = re.compile(
    r"(?<![\w/.-])([\w-]+(?:/[\w.-]+)*\.(?:py|md|toml|json|yaml|yml|sh))\b"
)


def count_named_units(text: str) -> int:
    """Distinct concrete units a plan item names: backticked `module.symbol` refs, and file paths
    anywhere inside a code span (so a path inside a quoted command, such as
    `python3 -m pytest tests/test_x.py`, counts as the unit it names)."""
    text = text or ""
    units = set(_UNIT_RE.findall(text))
    for span in _CODE_SPAN_ANY_RE.findall(text):
        units.update(_PATH_IN_SPAN_RE.findall(span))
    return len(units)


def countable_scope_paths(scope_paths: Sequence[str]) -> int:
    """Scope-Paths entries that are work surface (excludes `.ipd.md` plan files and `.spec.md`)."""
    return sum(
        1
        for p in scope_paths
        if p.strip() and not p.strip().endswith((".ipd.md", ".spec.md"))
    )


#: A suite-level pass line is acceptable evidence only alongside something specific; on its own it
#: cannot show that every unit an item covers was done (research `22weq-nix66`: 23% of executed V-items had
#: exactly that shape).
_SUITE_ONLY_RE = re.compile(
    r"\b(summary line|suite|core (gate|tier)|full (suite|tier)|all tests|tests pass|pytest)\b",
    re.IGNORECASE,
)
#: Evidence that is SPECIFIC even without a named file: a diff, a listing, a per-item output, a
#: before/after comparison, a named failing node id, a search result.
_SPECIFIC_EVIDENCE_RE = re.compile(
    r"\b(diff|git (status|show|log)|ls\b|listing|per[- ](path|item|module|test|row|site)|each (named|listed)|"
    r"before (and|/) after|before-?/after|node ids?|test ids?|rg\b|grep\b|search|classified|table|"
    r"output of `|outputs?\b of each|transcript)",
    re.IGNORECASE,
)


#: Words that show the evidence describes a SPECIFIC behavior even when it names no file: a test
#: run "showing <something>", a demonstrated case, an exit code, a named assertion.
_BEHAVIOR_EVIDENCE_RE = re.compile(
    r"\b(showing|shows|demonstrat\w*|exit codes?|assertion|cases?\b|both|red before|green after|"
    r"failed\b|failing\b|mutant|mutation|excerpt|refus\w*|guard tests?|\(a\)|baseline|narrowed|"
    r"focused|new test|regression test|named in|--help|--collect-only|result per|delta|pre-exist\w*)",
    re.IGNORECASE,
)


def evidence_names_no_unit(required_evidence: str) -> bool:
    """True when a V-item's Required evidence asks ONLY for a suite-level pass.

    That is: it mentions the suite, names no concrete unit, and asks for nothing specific (a diff,
    a listing, a per-item output, a before/after comparison, a demonstrated behavior). Tuned on this
    repository's 1,762 plans (research `22weq-nix66`): the remaining hits are evidence like "paste the
    final summary line of the bare `python3 -m pytest` run" as a V-item's whole demand, which is the
    shape that cannot show every unit of the item was done. A suite line is FINE beside specific
    evidence; this only fires when it is the entire demand."""
    text = required_evidence or ""
    if not _SUITE_ONLY_RE.search(text):
        return False
    if count_named_units(text) > 0:
        return False
    stripped = _CODE_SPAN_ANY_RE.sub(" ", text)
    if _SPECIFIC_EVIDENCE_RE.search(text) or _BEHAVIOR_EVIDENCE_RE.search(stripped):
        return False
    return True


# --------------------------------------------------------------------------------------
# Per-E-item density heuristic (spec Section 8.1, Order 07)
# --------------------------------------------------------------------------------------

DENSITY_DELIVERABLE_NOUNS: FrozenSet[str] = frozenset(
    (
        "ledger",
        "ledgers",
        "compiler",
        "compilers",
        "runtime",
        "runtimes",
        "engine",
        "engines",
        "validator",
        "validators",
        "suite",
        "suites",
        "schema",
        "schemas",
        "service",
        "services",
        "endpoint",
        "endpoints",
        "workflow",
        "workflows",
        "adapter",
        "adapters",
        "registry",
        "registries",
        "wizard",
        "wizards",
        "harness",
        "harnesses",
        "framework",
        "frameworks",
        "parser",
        "parsers",
        "generator",
        "generators",
        "cli",
        "subcommand",
        "subcommands",
        "database",
        "databases",
        "pipeline",
        "pipelines",
        "recovery",
        "controller",
        "controllers",
        "interface",
        "interfaces",
        "dashboard",
        "dashboards",
        "infrastructure",
        "subsystem",
        "subsystems",
        "gateway",
        "gateways",
        "management",
        "storage",
        "frontend",
        "backend",
        "documentation",
        "ui",
    )
)

DENSITY_ACTION_VERBS: FrozenSet[str] = frozenset(
    (
        "add",
        "create",
        "implement",
        "build",
        "define",
        "update",
        "refactor",
        "rewrite",
        "migrate",
        "wire",
        "enforce",
        "integrate",
        "support",
        "surface",
        "replace",
        "introduce",
        "deploy",
        "delete",
        "write",
    )
)

_E_LEAF_PREFIX_RE = re.compile(
    r"^(?:-\s*\[[ x]\]\s*)?(?:E-[0-9]{2,}\b\s*:?\s*)?(.*)$", re.DOTALL
)
_CODE_SPAN_RE = re.compile(r"`[^`]+`")
_ENUM_PARTS_RE = re.compile(
    r"(?:\((?:a|1|i)\)|1\)|a\))\s+(.*?)(?:\((?:b|2|ii)\)|2\)|b\))\s+(.*?)(?:\((?:c|3|iii)\)|3\)|c\))\s+(.*)",
    re.IGNORECASE | re.DOTALL,
)
_SINGLE_TEST_ITEM_RE = re.compile(
    r"^(?:add\s+)?(?:falsifiable\s+|regression\s+|unit\s+)?(?:tests?|test\s+suite)\b",
    re.IGNORECASE,
)
_TEST_SURFACES_RE = re.compile(
    r"\b(unit\s+tests?|integration\s+tests?|end-to-end\s+tests?|e2e\s+tests?|regression\s+tests?|benchmark\s+harness|performance\s+benchmarks?)\b",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(
    r",\s*(?:and|plus|along with|as well as)\b|[,;]|\b(?:and|plus|along with|as well as)\b",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"\b[a-z]+\b")
_PREP_START_RE = re.compile(
    r"^(?:in|under|across|from|between|through|for|into|with)\s+", re.IGNORECASE
)
_E_ITEM_PREFIX_RE = re.compile(r"^E-[0-9]{2,}\b\s*:?\s*(.*)$", re.DOTALL)
_PARENS_SPAN_RE = re.compile(r"\([^)]*\)")


@functools.lru_cache(maxsize=4096)
def e_item_density_advisory(action: str) -> Optional[str]:
    """Evaluate whether an E-item action text may bundle multiple independent concerns.

    Advisory only: returns a human-readable reason if the action text names multiple
    independent deliverables or test-surfaces, or None if single-concern. Uses the
    "one concern / executable-in-one-focused-pass" definition canonically stated in
    plan-review.md (Order 06 15jac-jey50).
    """
    if not action or not action.strip():
        return None

    text = action.strip()
    if text.startswith("- [ ] ") or text.startswith("- [x] "):
        text = text[6:].strip()
    if text.startswith("E-"):
        m = _E_ITEM_PREFIX_RE.match(text)
        if m:
            text = m.group(1).strip()
    if not text:
        return None

    # Exclude code spans to analyze natural language structure
    cleaned = _CODE_SPAN_RE.sub("CODE", text) if "`" in text else text

    # 1. Multi-part explicit enumeration of distinct major actions / deliverables: (a)...(b)...(c)
    # Exclude single test file assertion breakdowns (e.g. "Add tests/test_x.py: (a) ... (b) ...")
    if "(" in cleaned and not _SINGLE_TEST_ITEM_RE.match(cleaned):
        enum_match = _ENUM_PARTS_RE.search(cleaned)
        if enum_match:
            part_a, part_b, part_c = (
                enum_match.group(1),
                enum_match.group(2),
                enum_match.group(3),
            )

            def _has_action_clause(p: str) -> bool:
                w = set(_WORD_RE.findall(p.lower()))
                return bool(
                    w & DENSITY_ACTION_VERBS
                    and (w & DENSITY_DELIVERABLE_NOUNS or len(w) >= 4)
                )

            if (_has_action_clause(part_a) and _has_action_clause(part_b)) or (
                _has_action_clause(part_b) and _has_action_clause(part_c)
            ):
                return "explicit multi-part enumeration with multiple independent actions or deliverables"

    # 2. Multiple independent test surfaces across subsystems
    test_surface_matches = _TEST_SURFACES_RE.findall(cleaned)
    if (
        len(set(m.lower() for m in test_surface_matches)) >= 2
        and len(test_surface_matches) >= 3
    ):
        return "names multiple distinct test surfaces across subsystems"

    # 3. Three or more distinct action verb clauses targeting deliverables joined by commas/conjunctions/semicolons
    cleaned_no_parens = _PARENS_SPAN_RE.sub("", cleaned) if "(" in cleaned else cleaned
    segments = [
        s.strip() for s in _CLAUSE_SPLIT_RE.split(cleaned_no_parens) if s.strip()
    ]
    if len(segments) >= 3:
        matched_clauses = []
        for seg in segments:
            words = set(_WORD_RE.findall(seg.lower()))
            has_verb = bool(words & DENSITY_ACTION_VERBS)
            has_noun = bool(words & DENSITY_DELIVERABLE_NOUNS)
            is_prep = bool(_PREP_START_RE.match(seg))
            if (has_verb and has_noun and not is_prep) or (
                has_noun and len(words) >= 2 and not is_prep
            ):
                matched_clauses.append(seg)
        if len(matched_clauses) >= 3:
            snippets = ", ".join(
                f"'{c[:28]}...'" if len(c) > 28 else f"'{c}'"
                for c in matched_clauses[:3]
            )
            return f"names multiple independent deliverables or action clauses (likely multi-concern; {len(matched_clauses)} clauses: {snippets})"

    # 4. Semicolon-separated chain of 3+ distinct action verb clauses
    if ";" in cleaned:
        semi_parts = [p.strip() for p in cleaned.split(";") if p.strip()]
    else:
        semi_parts = []
    if len(semi_parts) >= 3:
        verb_clauses = []
        for p in semi_parts:
            words = set(_WORD_RE.findall(p.lower()))
            if words & DENSITY_ACTION_VERBS and (
                words & DENSITY_DELIVERABLE_NOUNS or len(words) >= 4
            ):
                verb_clauses.append(p)
        if len(verb_clauses) >= 3:
            snippets = ", ".join(
                f"'{c[:28]}...'" if len(c) > 28 else f"'{c}'" for c in verb_clauses[:3]
            )
            return f"chains multiple semicolon-separated action clauses (likely multi-concern; {len(verb_clauses)} clauses: {snippets})"

    return None


# --------------------------------------------------------------------------------------
# Open-question grammar (spec Section 7)
# --------------------------------------------------------------------------------------

OQ_HEADING_RE = re.compile(r"^### (OQ-[0-9]{2,}):\s*(.+)$")
OQ_BLOCKING_VALUES: FrozenSet[str] = frozenset(("yes", "no"))
OQ_STATUS_VALUES: FrozenSet[str] = frozenset(("open", "resolved", "deferred"))
#: The open-question subfields this repo names. DOCUMENTATION, NOT ENFORCEMENT: verified that
#: `OQ_FIELDS` has NO consumer anywhere in the codebase (it is defined here and never read), and
#: `open_question_error` below validates its four arguments POSITIONALLY, so it is unaffected by any
#: extra subfield. The parser (`ipd_lint`, the `- Field: value` capture under an `### OQ-NN:` heading)
#: is deliberately OPEN-ENDED and carries any subfield into the parsed dict.
#:
#: `Finding` is the 12qof-dog93 E-08 convention: a blocking question ESCALATING an unfixed review finding
#: names it as `- Finding: F-3` (comma-separate several). `check.review-finding-unescalated` matches
#: THIS TYPED FIELD, never the rationale prose - a substring search over prose would be spoofable by
#: any incidental mention and brittle against rewording. It is OPTIONAL: only a question escalating a
#: gating finding needs it.
#:
#: Because the tuple has no consumer, adding `Finding` here changes NO behavior; it is recorded so an
#: author reading the schema finds the convention. If a future change makes `OQ_FIELDS` a CLOSED
#: allowlist, `Finding` must stay in it or every escalation becomes a structural error.
#:
#: durablecapture `77fuj-dij49` E-01 adds `Carrier` on the same terms and for the same reason. A question or
#: a deferred row that names an UNFIXED DEFECT must hand it to something that is revisited, and the
#: reference is matched STRUCTURALLY (`- Carrier: <id6>`), never by prose. See `CARRIER_FIELD` below for
#: the full vocabulary (`Carrier`, `Carrier-Evidence`, `Carrier-Declined`) and why prose is refused.
OQ_FIELDS: Tuple[str, ...] = (
    "Blocking",
    "Status",
    "Owner",
    "Resolution or deferral rationale",
    "Finding",
    "Carrier",
    "Carrier-Evidence",
    "Carrier-Declined",
)


# --------------------------------------------------------------------------------------
# Durable-carrier vocabulary (durablecapture `77fuj-dij49` E-01)
#
# WHAT THIS EXISTS TO STOP, in the maintainer's words (2026-09-05): "A note in an executed IPD is 100%
# guaranteed to be the same as not writing it anywhere." That is literally true. `attention_contract`
# maps a plan's `executed` status to the `done` class, so an unfixed defect named only in a terminal
# plan's prose leaves every "what needs attention" view, permanently and silently, with no record that
# anything was dropped. `## Deferred / out of scope (with reason)` is MANDATORY in both H2 orders
# (`H_DEFERRED` above) and, before this change, its CONTENTS were read by nothing.
#
# THE MAINTAINER'S RULING (2026-09-10, recorded as this plan's OQ-05) is narrow and strong: "All
# defects require one or more backlogs or plans to address. The report is not needed. A backlog item or
# IPD is. This is a MUST, not a should." So a durable CARRIER is the requirement; the accepted carrier
# set is a backlog item or a NON-TERMINAL plan, and a spec is NEVER sufficient (OQ-01, same ruling: a
# spec is supporting material).
#
# TYPED FIELDS ONLY, WHICH IS THE `Finding` PRECEDENT APPLIED AGAIN. A substring search over prose
# would be spoofable by any incidental mention and brittle against rewording (`ipd_schema` comment on
# `Finding`, above). The corpus proves the point rather than merely illustrating it: measured 2026-09-18
# at HEAD 94345381, 2225 `## Deferred / out of scope` rows exist across 539 plans and EVERY ONE is
# prose, several literally saying "tracked as `<id6>`". A prose matcher would accept all of them and
# verify nothing, so a row saying "tracked in the backlog" with no typed field is REFUSED by design.
#
# THIS IS A DECLARATION GATE, NOT A DETECTOR, and saying so is required honesty (OQ-04). Nothing here
# can tell that an author mentioned a defect and wrote no field; the predicate only ever decides
# mechanical facts (does a typed field exist, does its id6 resolve, is the target non-terminal).
# --------------------------------------------------------------------------------------

#: The HANDOFF field: `- Carrier: <id6>` names the backlog item or non-terminal plan that carries the
#: defect onward. Comma-separate several. Resolution (does the id6 exist, is the target non-terminal)
#: is repo-aware and therefore lives in `check_engine`, never in this pure module.
CARRIER_FIELD = "Carrier"

#: The SATISFIED field: `- Carrier-Evidence: <repo-relative path>` cites an in-tree artifact showing the
#: defect is already addressed. Same shape `aw backlog set done --evidence` accepts, resolved by the
#: same shared `check_engine.resolve_evidence_artifact` (which checks safety, containment, existence,
#: and records-tree location only, while `evaluate_blocking_close` and `evaluate_carrier_obligation`
#: enforce that a cited plan must be executed and a cited spec must be implemented, and the carrier
#: predicate defers to `- Carrier:` when one is present).
CARRIER_EVIDENCE_FIELD = "Carrier-Evidence"

#: The DECLINED field: `- Carrier-Declined: <reason>` is the explicit recorded decision not to carry it,
#: the analogue of `aw backlog set done --blocks-release -`. A reason is REQUIRED (an empty value does
#: not decline anything); the reason's MERIT is the reviewer's job, exactly as `open_question_error`
#: says of an OQ rationale.
CARRIER_DECLINED_FIELD = "Carrier-Declined"

#: The three fields in one tuple, so a consumer enumerates the vocabulary from the schema rather than
#: restating it. Order is the verdict-path order (HANDOFF, SATISFIED, DECLINED).
CARRIER_FIELDS: Tuple[str, ...] = (
    CARRIER_FIELD,
    CARRIER_EVIDENCE_FIELD,
    CARRIER_DECLINED_FIELD,
)

#: A `## Deferred / out of scope` row's carrier subfields are written INDENTED under the bullet, e.g.
#:
#:     - MAKING WALKTHROUGHS READABLE: they are `tracked=False` by design.
#:       - Carrier: 88mih-zor94
#:
#: which is the same indented `- Key: value` shape an `E-*`/`V-*` leaf already uses, so no new grammar
#: is introduced. This pattern captures ONE such subfield line; the section walker owns the pairing of a
#: subfield with its parent row.
DEFERRED_SUBFIELD_RE = re.compile(
    r"^\s+- (?P<field>Carrier|Carrier-Evidence|Carrier-Declined):\s?(?P<value>.*)$"
)

#: A canonical artifact ID reference (legacy id6 or MNCuVCu-CuVCuMN), as it appears in a
#: `- Carrier:` value. Bare canonical ID only: a path or a title is NOT a carrier reference,
#: because only an artifact ID can be resolved against the trees deterministically.
CARRIER_ID6_RE = re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)


def parse_carrier_ids(
    value: Optional[str],
) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """Split a `- Carrier:` value into (well-formed id6 tokens, malformed tokens). PURE.

    Comma-separated, whitespace-tolerant. A malformed token is RETURNED rather than raised, following
    the parse-then-diagnose split the sibling evaluators use: a bad token becomes a finding while the
    good tokens beside it still parse. Resolving a well-formed id6 against the backlog/plans trees is
    repo-aware and belongs to `check_engine`, not here.
    """
    good: List[str] = []
    bad: List[str] = []
    for raw in (value or "").split(","):
        tok = raw.strip()
        if not tok:
            continue
        (good if CARRIER_ID6_RE.match(tok) else bad).append(tok)
    return tuple(good), tuple(bad)


def carrier_fields_present(fields: Dict[str, str]) -> bool:
    """True when a parsed field dict carries ANY non-empty carrier field. PURE.

    Presence only. Whether the reference RESOLVES, and whether it points somewhere non-terminal, is the
    repo-aware half and is decided by `check_engine.evaluate_durable_carrier`.
    """
    return any((fields.get(f) or "").strip() for f in CARRIER_FIELDS)


def open_question_error(
    blocking: str, status: str, has_rationale: bool, has_owner: bool
) -> Optional[str]:
    """Structural consistency of an OQ item (spec Section 7). Semantics are the reviewer's job."""
    if blocking not in OQ_BLOCKING_VALUES:
        return "OQ Blocking must be yes or no"
    if status not in OQ_STATUS_VALUES:
        return "OQ Status must be open, resolved, or deferred"
    if blocking == "yes" and status == "deferred":
        return "a blocking question may not be deferred"
    if status == "resolved" and not has_rationale:
        return "a resolved question requires a rationale"
    if status == "deferred" and (
        blocking != "no" or not has_owner or not has_rationale
    ):
        return "a deferred question requires Blocking: no, an owner or trigger, and a rationale"
    return None


# --------------------------------------------------------------------------------------
# Quarantine + legacy dispositions (spec Sections 13.2, 13.3)
# --------------------------------------------------------------------------------------

# Non-passing dispositions the linter reports (distinct from a conforming pass).
DISPOSITION_CONFORMING = "conforming"
DISPOSITION_QUARANTINED = "quarantined"
DISPOSITION_LEGACY = "legacy/not evaluated"
DISPOSITION_ERROR = "error"
DISPOSITIONS: FrozenSet[str] = frozenset(
    (
        DISPOSITION_CONFORMING,
        DISPOSITION_QUARANTINED,
        DISPOSITION_LEGACY,
        DISPOSITION_ERROR,
    )
)
# Only `conforming` is a pass; the rest are non-passing (informational or error).
PASSING_DISPOSITIONS: FrozenSet[str] = frozenset((DISPOSITION_CONFORMING,))


def is_quarantined(fields: Dict[str, str]) -> bool:
    return "Quarantine" in fields


# --------------------------------------------------------------------------------------
# Execution action receipts and concrete validation evidence (Set execevidence, Order 01)
# --------------------------------------------------------------------------------------

ACTION_RECEIPT_FIELDS: Tuple[str, ...] = ("Action receipt", "Artifact binding")
EVIDENCE_BINDING_FIELDS: Tuple[str, ...] = (
    "Evidence binding",
    "Evidence ID",
    "Evidence ref",
)

_PLACEHOLDER_SINGLE_WORDS: FrozenSet[str] = frozenset(
    (
        "todo",
        "tbd",
        "fixme",
        "xxx",
        "pending",
        "n/a",
        "none",
        "-",
        "done",
        "ok",
        "pass",
        "passed",
        "yes",
        "true",
        "performed",
        "complete",
        "completed",
        "verified",
        "confirmed",
        "lgtm",
    )
)
_PLACEHOLDER_PHRASES: FrozenSet[str] = _PLACEHOLDER_SINGLE_WORDS | frozenset(
    (
        "looks good",
        "see above",
        "same as above",
    )
)

_RECOGNIZED_ROOT_FILENAMES: FrozenSet[str] = frozenset(
    (
        "AGENTS.md",
        "README.md",
        "DECISIONS.md",
        "CHANGELOG.md",
        "Makefile",
        "pyproject.toml",
    )
)
_EXTENSIONLESS_PATH_NAMES: FrozenSet[str] = frozenset(
    (
        "Makefile",
        "Dockerfile",
        "LICENSE",
        "NOTICE",
        "Jenkinsfile",
        "Procfile",
        "CODEOWNERS",
    )
)

_URL_SPAN_RE = re.compile(r"https?://[^\s,;\])}>\"'`]+", re.IGNORECASE)
_POSIX_ABS_PATH_RE = re.compile(
    r"(?:^|[\s,;(\[{\"'`=:])(?:/[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]*)*|/(?=$|[\s,;)\]}\"'`]))"
)
_WIN_DRIVE_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_])[A-Za-z]:(?:[\\/]|[^\s,;:)\]}\"'`])"
)
_UNC_OR_BS_PATH_RE = re.compile(
    r"(?:^|[\s,;(\[{\"'`=:])\\[^\s,;)\]}\"'`]*|\\\\[^\s,;)\]}\"'`]+"
)
_TRAVERSAL_WHOLE_RE = re.compile(
    r"(?:^|[\s,;(\[{\"'`=:/\\])\.\.(?:$|[\s,;)\]}\"'`/\\])"
)
_TRAVERSAL_TOKEN_RE = re.compile(r"(^|[/\\])\.\.($|[/\\])")

_CMD_BACKTICK_RE = re.compile(r"`\s*cmd\s*:\s*([^`\n]+?)\s*`", re.IGNORECASE)
_CMD_INLINE_RE = re.compile(
    r"(?<![A-Za-z0-9_])cmd\s*:\s*(.+?)(?=(?:\s*;\s*|\n|,\s*(?:commit(?::|\s+[0-9a-fA-F]{7,40}\b)|git:|sha256:|receipt:|ev:|evidence:|run:|turn:|artifact:|cmd:)|$))",
    re.IGNORECASE,
)
_COMMIT_TYPED_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:commit:|git:|commit\s+)([0-9a-fA-F]{7,40})(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_SHA256_TYPED_RE = re.compile(
    r"(?<![A-Za-z0-9_])sha256:([0-9a-fA-F]{12,64})(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_RECEIPT_TYPED_RE = re.compile(
    r"(?<![A-Za-z0-9_])(receipt|ev|evidence|run):([A-Za-z0-9][A-Za-z0-9._:@/-]*)(?![A-Za-z0-9._:@/-])",
    re.IGNORECASE,
)
_TURN_TYPED_RE = re.compile(
    r"(?<![A-Za-z0-9_])turn:([0-9]+)(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_ARTIFACT_TYPED_RE = re.compile(
    r"(?<![A-Za-z0-9_])artifact:([^\s,;\])}>\"'`]+)",
    re.IGNORECASE,
)
_MULTI_SEG_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./:-])([A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)+(?:(?:::[A-Za-z_][A-Za-z0-9_.]*)|(?:#[A-Za-z0-9_.-]+)|(?::\d+(?:-\d+)?))?)(?![A-Za-z0-9_./-])"
)
_ROOT_FILE_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./:-])((?:AGENTS\.md|README\.md|DECISIONS\.md|CHANGELOG\.md|Makefile|pyproject\.toml)(?:(?:::[A-Za-z_][A-Za-z0-9_.]*)|(?:#[A-Za-z0-9_.-]+)|(?::\d+(?:-\d+)?))?)(?![A-Za-z0-9_./-])"
)
_PATH_ANCHOR_SUFFIX_RE = re.compile(
    r"(?:::[A-Za-z_][A-Za-z0-9_.]*|#[A-Za-z0-9_.-]+|:\d+(?:-\d+)?)$"
)
_FILE_EXT_RE = re.compile(r"[^.]\.[A-Za-z][A-Za-z0-9]{0,9}$")
_UNTAGGED_ID10_RE = re.compile(
    rf"(?<![A-Za-z0-9_/:.-])({_core.ID10_PATTERN})(?!\.[A-Za-z0-9_])(?![A-Za-z0-9_/:@-])",
    re.ASCII,
)
_UNTAGGED_ID6_DIGIT_RE = re.compile(
    r"(?<![A-Za-z0-9_/:.-])((?=[0-9a-z]*\d)[0-9a-z]{6})(?!\.[A-Za-z0-9_])(?![A-Za-z0-9_/:@-])",
    re.ASCII,
)

_HOME_PATH_FUSED_RE = re.compile(_home_paths.fused_home_path_pattern())

_VAL_COMMAND_SIGNAL_RE = re.compile(
    r"(?:"
    r"\bpytest\b"
    r"|\bpython3(?:\.\d+)?\b"
    r"|\bpython\s+-m\b"
    r"|\baw\s+[a-z][a-z0-9-]*\b"
    r"|\bgit\s+(?:diff|status|log|show|rev-parse|branch|ls-files|check-ignore)\b"
    r"|\bmake\s+[A-Za-z0-9_.-]+\b"
    r"|\b(?:ruff|mypy|cargo|npm|node)\b"
    r"|\bgo\s+test\b"
    r"|(?<![A-Za-z0-9_.-])(?:sh|bash)\s+(?:-[A-Za-z]+|[A-Za-z0-9_./-]+)"
    r")",
)
_VAL_EXIT_STATUS_RE = re.compile(
    r"\b(?:exit(?:ed)?(?:\s+with)?(?:\s+code|\s+status)?|returncode|rc)\s*(?:=|:|\s)\s*\d+\b",
    re.IGNORECASE,
)
_VAL_TEST_SUMMARY_RE = re.compile(
    r"(?:"
    r"\b\d+\s+passed\b"
    r"|\bcollected\s+\d+\s+items?\b"
    r"|\bOK\s*\(\s*\d+\s+tests?\s*\)"
    r"|\bRan\s+\d+\s+tests?\b"
    r")",
    re.IGNORECASE,
)
_VAL_DIFF_HEADER_RE = re.compile(
    r"(?:(?:^|\s)diff --git\s+|@@\s*-\d+(?:,\d+)?\s+\+\d+(?:,\d+)?\s*@@)"
)
_VAL_ANCHOR_SIGNAL_RE = re.compile(
    r"(?:[A-Za-z0-9_.-]+::[A-Za-z_][A-Za-z0-9_.]*|[A-Za-z0-9_.-]+\.(?:md|rst|txt)#[A-Za-z0-9_.-]+)"
)
_VAL_COMMIT_CONTEXT_RE = re.compile(
    r"(?:"
    r"\b(?:commit|HEAD|git)\s*(?:=|:|\s)\s*[0-9a-fA-F]{7,40}\b"
    r"|\b(?:commit|HEAD|git)\b[^\n]{0,40}\b(?=[0-9a-fA-F]*\d)[0-9a-fA-F]{7,40}\b"
    r")",
    re.IGNORECASE,
)


def _has_forbidden_control_chars(text: str) -> bool:
    return any(
        (ord(ch) < 32 and ch not in ("\n", "\t")) or ord(ch) == 127 for ch in text
    )


def _is_bare_placeholder(text: str) -> bool:
    cleaned = text.strip().strip("\"'`").strip()
    if not cleaned:
        return True
    if cleaned == "-":
        return True
    norm = re.sub(r"\s+", " ", cleaned.strip(".,;:!?()[]{}")).strip().lower()
    if not norm or norm in _PLACEHOLDER_PHRASES:
        return True
    parts = [
        p.strip(".,;:!?()[]{}\"'`").lower()
        for p in re.split(r"[,;/\s]+", cleaned)
        if p.strip(".,;:!?()[]{}\"'`")
    ]
    return bool(parts) and all(p in _PLACEHOLDER_SINGLE_WORDS for p in parts)


def _mask_span(buf: List[str], start: int, end: int) -> None:
    for idx in range(start, end):
        if buf[idx] != "\n":
            buf[idx] = " "


def _normalize_valid_repo_path(candidate: str) -> Optional[str]:
    cleaned = candidate.strip()
    while cleaned and cleaned[-1] in ".,;:":
        cleaned = cleaned[:-1]
    if not cleaned:
        return None
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if not cleaned:
        return None
    base = _PATH_ANCHOR_SUFFIX_RE.sub("", cleaned)
    if not base:
        return None
    if base.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", base):
        return None
    segs = base.split("/")
    if any(seg in ("", ".", "..") for seg in segs):
        return None
    if len(segs) == 1:
        return cleaned if base in _RECOGNIZED_ROOT_FILENAMES else None
    last = segs[-1]
    if _FILE_EXT_RE.search(last):
        return cleaned
    if last in _EXTENSIONLESS_PATH_NAMES:
        return cleaned
    if last.startswith(".") and len(last) >= 2 and any(ch.isalnum() for ch in last[1:]):
        return cleaned
    return None


def parse_action_receipt_tokens(
    value: str,
) -> Tuple[List[Tuple[str, str]], List[str]]:
    """Parse concrete action-receipt tokens and safety errors from a receipt string.

    Pure, stdlib-only. Returns ``(tokens, errors)`` where ``tokens`` is a deduplicated,
    left-to-right list of ``(kind, ref)`` pairs with ``kind`` in
    ``{"commit", "path", "receipt", "artifact_id", "command"}``.
    """
    if not isinstance(value, str):
        return [], ["action receipt must be a string"]

    errors: List[str] = []

    def _add_err(msg: str) -> None:
        if msg not in errors:
            errors.append(msg)

    if _has_forbidden_control_chars(value):
        _add_err("must not contain ASCII control characters")

    # Mask URLs before checking POSIX absolute paths so http(s)://... never false-matches.
    url_masked_chars = list(value)
    for m in _URL_SPAN_RE.finditer(value):
        _mask_span(url_masked_chars, m.start(), m.end())
    url_masked = "".join(url_masked_chars)

    if _POSIX_ABS_PATH_RE.search(url_masked):
        _add_err("must not contain absolute POSIX paths")
    if _WIN_DRIVE_PREFIX_RE.search(url_masked):
        _add_err("must not contain Windows drive-prefixed paths")
    if _UNC_OR_BS_PATH_RE.search(url_masked):
        _add_err("must not contain UNC or backslash-prefixed paths")
    if _TRAVERSAL_WHOLE_RE.search(value):
        _add_err("must not contain '..' path-traversal segments")

    # Per-candidate-token safety sweep (catches any token-boundary unsafe forms).
    for raw_tok in re.split(r"[\s,;]+", url_masked):
        tok = raw_tok.strip("\"'`()[]{}")
        if not tok:
            continue
        if tok.startswith("/"):
            _add_err("must not contain absolute POSIX paths")
        elif tok.startswith("\\"):
            _add_err("must not contain UNC or backslash-prefixed paths")
        elif re.match(r"^[A-Za-z]:", tok):
            _add_err("must not contain Windows drive-prefixed paths")
        if _TRAVERSAL_TOKEN_RE.search(tok):
            _add_err("must not contain '..' path-traversal segments")

    work = list(url_masked)
    found: List[Tuple[int, str, str]] = []

    # 1. Backticked and inline cmd:<command> references.
    for m in _CMD_BACKTICK_RE.finditer("".join(work)):
        cmd_text = m.group(1).strip()
        if cmd_text and any(ch.isalnum() for ch in cmd_text):
            found.append((m.start(), "command", cmd_text))
        _mask_span(work, m.start(), m.end())

    for m in _CMD_INLINE_RE.finditer("".join(work)):
        cmd_text = m.group(1).strip().strip("`")
        if cmd_text and any(ch.isalnum() for ch in cmd_text):
            found.append((m.start(), "command", cmd_text))
        _mask_span(work, m.start(), m.end())

    # 2. Typed commit references.
    for m in _COMMIT_TYPED_RE.finditer("".join(work)):
        found.append((m.start(), "commit", m.group(1)))
        _mask_span(work, m.start(), m.end())

    # 3. Typed receipt / sha256 / turn references.
    for m in _SHA256_TYPED_RE.finditer("".join(work)):
        found.append((m.start(), "receipt", f"sha256:{m.group(1)}"))
        _mask_span(work, m.start(), m.end())

    for m in _RECEIPT_TYPED_RE.finditer("".join(work)):
        tag = m.group(1).lower()
        ref_id = m.group(2).rstrip(".,;:")
        if (
            ref_id
            and not ref_id.startswith("/")
            and not _TRAVERSAL_TOKEN_RE.search(ref_id)
        ):
            found.append((m.start(), "receipt", f"{tag}:{ref_id}"))
        _mask_span(work, m.start(), m.end())

    for m in _TURN_TYPED_RE.finditer("".join(work)):
        found.append((m.start(), "receipt", f"turn:{m.group(1)}"))
        _mask_span(work, m.start(), m.end())

    # 4. Explicitly tagged artifact:<ref>.
    for m in _ARTIFACT_TYPED_RE.finditer("".join(work)):
        raw_ref = m.group(1).rstrip(".,;:")
        if _core.is_valid_artifact_id(raw_ref):
            found.append((m.start(), "artifact_id", raw_ref))
        else:
            norm_path = _normalize_valid_repo_path(raw_ref)
            if norm_path is not None:
                found.append((m.start(), "path", norm_path))
        _mask_span(work, m.start(), m.end())

    # 5. Repo-relative POSIX file paths and recognized root filenames.
    for m in _MULTI_SEG_PATH_RE.finditer("".join(work)):
        norm_path = _normalize_valid_repo_path(m.group(1))
        if norm_path is not None:
            found.append((m.start(), "path", norm_path))
            _mask_span(work, m.start(), m.end())

    for m in _ROOT_FILE_PATH_RE.finditer("".join(work)):
        norm_path = _normalize_valid_repo_path(m.group(1))
        if norm_path is not None:
            found.append((m.start(), "path", norm_path))
            _mask_span(work, m.start(), m.end())

    # 6. Unambiguous untagged artifact IDs (ID10_PATTERN or digit-bearing legacy id6).
    for m in _UNTAGGED_ID10_RE.finditer("".join(work)):
        found.append((m.start(), "artifact_id", m.group(1)))
        _mask_span(work, m.start(), m.end())

    for m in _UNTAGGED_ID6_DIGIT_RE.finditer("".join(work)):
        found.append((m.start(), "artifact_id", m.group(1)))
        _mask_span(work, m.start(), m.end())

    found.sort(key=lambda item: item[0])
    tokens: List[Tuple[str, str]] = []
    seen: set[Tuple[str, str]] = set()
    for _pos, kind, ref in found:
        pair = (kind, ref)
        if pair not in seen:
            seen.add(pair)
            tokens.append(pair)
    return tokens, errors


def execution_receipt_error(value: str) -> Optional[str]:
    """Validate an E-* leaf's Action receipt / Artifact binding value.

    Pure, stdlib-only. Returns ``None`` when ``value`` is non-empty, not a bare placeholder,
    passes all path/control-character safety checks, and contains at least one concrete
    reference from :func:`parse_action_receipt_tokens`; otherwise returns an actionable error.
    """
    if not isinstance(value, str) or not value.strip():
        return (
            "missing Action receipt (record commit:<sha>, a repo-relative file path, "
            "a typed receipt/artifact ID, or cmd:<command>)"
        )
    if _is_bare_placeholder(value):
        return (
            f"Action receipt cannot be a bare placeholder ({value.strip()!r}); record "
            "commit:<sha>, a repo-relative file path, a typed receipt/artifact ID, or cmd:<command>"
        )
    tokens, errors = parse_action_receipt_tokens(value)
    if errors:
        return "unsafe Action receipt: " + "; ".join(errors)
    if not tokens:
        return (
            "Action receipt must contain at least one concrete reference "
            "(commit:<sha>, repo-relative path, receipt/evidence/run/turn/artifact ID, or cmd:<command>)"
        )
    return None


def _has_concrete_validation_signal(observed_evidence: str) -> bool:
    if _VAL_COMMAND_SIGNAL_RE.search(observed_evidence):
        return True
    if _VAL_EXIT_STATUS_RE.search(observed_evidence):
        return True
    if _VAL_TEST_SUMMARY_RE.search(observed_evidence):
        return True
    if _VAL_DIFF_HEADER_RE.search(observed_evidence):
        return True
    if _VAL_ANCHOR_SIGNAL_RE.search(observed_evidence):
        return True
    if _VAL_COMMIT_CONTEXT_RE.search(observed_evidence):
        return True
    tokens, _errs = parse_action_receipt_tokens(observed_evidence)
    return bool(tokens)


def validation_evidence_error(
    observed_evidence: str,
    *,
    evidence_binding: str = "",
    matching_e_bound: bool = True,
) -> Optional[str]:
    """Validate a V-* leaf's Observed evidence, optional Evidence binding, and E-* binding.

    Pure, stdlib-only. Reports ``observed_evidence`` and ``evidence_binding`` defects first
    and combines them with ``matching_e_bound=False`` so an executor fixes all issues in one
    retry turn. Returns ``None`` only when all checks pass.
    """
    problems: List[str] = []

    if not isinstance(observed_evidence, str) or not observed_evidence.strip():
        problems.append(
            "Observed evidence must be non-empty and cite concrete command output, exit status, "
            "diff, repo-relative path/anchor, commit SHA, or typed evidence reference"
        )
    else:
        if _has_forbidden_control_chars(observed_evidence):
            problems.append(
                "Observed evidence must not contain ASCII control characters"
            )
        if _HOME_PATH_FUSED_RE.search(observed_evidence):
            problems.append(
                "Observed evidence contains an unredacted machine home-directory path; "
                "redact or use repo-relative paths"
            )
        if _is_bare_placeholder(observed_evidence):
            problems.append(
                f"Observed evidence cannot be a bare placeholder ({observed_evidence.strip()!r}); "
                "paste real command output, exit status, test summary, diff, or concrete reference"
            )
        elif not _has_concrete_validation_signal(observed_evidence):
            problems.append(
                "Observed evidence lacks concrete observable evidence (include a command "
                "invocation, exit status, test summary, diff header, repo-relative path/anchor, "
                "commit SHA, or unambiguous artifact/receipt reference)"
            )

    if isinstance(evidence_binding, str) and evidence_binding.strip():
        bind_err = execution_receipt_error(evidence_binding)
        if bind_err is not None:
            problems.append(f"Evidence binding: {bind_err}")
    elif evidence_binding and not isinstance(evidence_binding, str):
        problems.append("Evidence binding must be a string")

    if not matching_e_bound:
        problems.append("matching E-* item lacks a valid performed Action receipt")

    if problems:
        return "; ".join(problems)
    return None

"""Frozen contracts for the cross-tree attention view (Set attnview, Order 01).

This module is the SINGLE HOME for the machine-usable contracts the attention view rests on. It is
data + validators only; it contains no scanner, no CLI, and no writer (those are Orders 02/03). It is
stdlib-only and Python 3.9 compatible (D46).

It freezes the design of the approved spec
``.agents/docs/specs/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md``:

- Section 6: the five-value attention-class enum + the PURE, TOTAL per-tree ``class_of`` mapping.
- Section 6/8.6: the tree POLICY inventory (each tree tracked-with-owner+mapping or excluded-with-reason).
- Section 7: the spec status lifecycle + the transition/authority table + the anti-self-approval floor.
- Section 8.3/8.4/8.8: the gate fields + per-kind validators + output-safety rules.
- Section 8.3: the closed catalog of stable ``--check``/``--agent`` rule ids + the record shape.
- Section 8.2/8.5: the ``## Workflow history`` record grammar + the ``last_history_at`` derivation.

The human-readable contract prose lives in THIS module docstring and the per-object docstrings below;
the machine-usable shapes live in the module-level data structures. There is deliberately no second
home (Order 01 finding L1-06).

Attention classes (Section 6):

- ``ready``   a concrete action can be taken now.
- ``active``  work is EXPLICITLY in progress (a native state says so); never inferred.
- ``blocked`` work is intended to continue but a named GATE prevents progress.
- ``done``    successfully complete, or a standing accepted reference.
- ``parked``  intentionally inactive, archived, superseded, abandoned, or not executed.

Mapping purity (Section 6): ``class_of(tree, native_status)`` depends ONLY on ``(tree, native_status)``.
It NEVER infers activity or gate state from prose, dates, mtime, lock files, or agent context. Every
native enum value of every tracked tree maps to exactly one class; an unknown value is a violation,
never a default. ``last_history_at`` derivation (Section 8.5): parse the ``## Workflow history`` records
(``artifact_meta.history_records``); ``last_history_at`` is the date of the NEWEST record, and the section is
NEWEST-FIRST, so that is the FIRST record in file order (see ``artifact_meta._newest_history_record``; corrected
by plan ``36hub-bih34`` E-02, which measured 534 artifacts reporting a date that was not their newest);
empty history yields ``None`` (not a violation here; the scanner decides whether absence is a per-tree
violation); NEVER file mtime.
"""

from __future__ import annotations

import re
from typing import (
    Any,
    Dict,
    FrozenSet,
    Mapping,
    NamedTuple,
    Optional,
    Tuple,
)

from agent_workflows import lifecycle_dirs as _LD

# --------------------------------------------------------------------------------------
# The five-value attention-class enum (spec Section 6)
# --------------------------------------------------------------------------------------

READY = "ready"
ACTIVE = "active"
BLOCKED = "blocked"
DONE = "done"
PARKED = "parked"

ATTENTION_CLASSES: FrozenSet[str] = frozenset((READY, ACTIVE, BLOCKED, DONE, PARKED))

# Fixed display/sort order for the human board and deterministic output (attention umbrella first).
ATTENTION_CLASS_ORDER: Tuple[str, ...] = (ACTIVE, READY, BLOCKED, DONE, PARKED)

# The umbrella heading groups the three that need attention; machine output keeps the distinct values.
ATTENTION_UMBRELLA: Tuple[str, ...] = (READY, ACTIVE, BLOCKED)


# --------------------------------------------------------------------------------------
# The closed ordering vocabulary for `aw next --order-by` (worksequence 80bup-tip78, E-03)
# --------------------------------------------------------------------------------------

# The CLOSED set of sort keys `aw next -o/--order-by` accepts. Declared as DATA here (one home) so
# the CLI `choices`, the shell completion list and the tests all read this tuple instead of each
# re-typing a list that would then drift.
#
# WHY THE DEFAULT IS `class` AND NOT `depth`: the `xprio` Set pinned "the shared attention sort key
# is UNCHANGED (priority not added to the sort tuple)" as required evidence in all four of its
# plans. Making `class` (the historical `(class, path, id)` tuple) the default and every other order
# an explicit opt-in is what keeps that contract LITERALLY true rather than merely approximately so.
#
# PURITY (see the mapping-purity clause above): a caller NAMING one of these keys does not violate
# this module's purity, because the selection is explicit and the key is a single declared field. A
# HEURISTIC BLEND of keys would violate it (it would infer importance from context and be
# unexplainable to the user), so this vocabulary deliberately contains no composite/scored key.
#
# Every key is a PARTIAL order on its own: the items that carry no value for the selected key sort
# LAST, and every key falls through to the `(class, path, id)` default tail so the resulting order is
# TOTAL and deterministic. Ordering NEVER filters; selection stays the job of the filter flags.
ORDER_CLASS = "class"
ORDER_KEYS: Tuple[str, ...] = (
    ORDER_CLASS,  # the DEFAULT: the historical (class order, path, id) tuple
    "priority",  # high > medium > low, then unprioritized
    "date",  # last_history_at, newest first
    "set",  # Set id from the filename grammar
    "setid",  # alias for set
    "order",  # Order number from the filename grammar
    "blocking",  # items carrying Blocks-Release first
    "depth",  # declared dependency depth: prerequisites BEFORE dependents
    "id6",  # the stable 6-char handle
    "path",  # repo-relative POSIX path
    "file",  # filename / basename
    "status",  # native status
    "tree",  # records tree / artifact type
    "type",  # alias for tree
    "readiness",  # review readiness: go > go-pending-approval > no-go
    "oqs",  # unresolved open questions count (descending)
    "rqs",  # resolved questions count (descending)
    "ctime",  # git history time, stat fallback (newest first)
    "mtime",  # git history time, stat fallback (newest first)
    "runs",  # runner session status: running > merge-retry > interrupted > merge-unchecked > queued > reviewed > approved > executed > already-landed > fail-gate > fail-depend > fail-lane > fail-begin > fail-merge > fail-verify > failed > not-run > retired > verified-split
    "run",  # alias for runs
)

# The priority ranks used by `-o priority`. DERIVED from one shared vocabulary rather than forked:
# `backlog.PRIORITIES` is the enum and `check_engine._PRIORITY_RANK` is the existing rank; this maps
# the rank into DESCENDING sort position (high first) without introducing a second rank table.
PRIORITY_ORDER: Tuple[str, ...] = ("high", "medium", "low")
READINESS_ORDER: Tuple[str, ...] = ("go", "go-pending-approval", "no-go")
RUN_SORT_ORDER: Tuple[str, ...] = (
    "running",
    "merge-retry",
    "interrupted",
    "merge-unchecked",
    "queued",
    "reviewed",
    "approved",
    "executed",
    "already-landed",
    "fail-gate",
    "fail-depend",
    "fail-lane",
    "fail-begin",
    "fail-merge",
    "fail-verify",
    "failed",
    "not-run",
    "retired",
    "verified-split",
)


# --------------------------------------------------------------------------------------
# Tree policy inventory (spec Section 6/8.6; OQ3/OQ8 resolved)
# --------------------------------------------------------------------------------------


class TreePolicy(NamedTuple):
    """A tree's disposition in the attention view: ``tracked`` (with an owner + mapping) or
    ``excluded`` (with a rationale). A scanned path under no inventoried tree is a violation
    (``attention.unclassified-tree``)."""

    name: str
    root: str  # repo-relative directory (or file) prefix
    tracked: bool
    owner: (
        str  # the verb/module that owns writes for a tracked tree, or "" when excluded
    )
    reason: str  # rationale, esp. for excluded trees


# v1 scope (OQ3): specs + plans + research + prompts tracked; comms deferred to Phase 3; walkthroughs +
# roadmaps excluded (no real lifecycle semantics yet, OQ8). READMEs and index files are not artifacts.
TREE_POLICY: Tuple[TreePolicy, ...] = (
    TreePolicy(
        "specs",
        ".agents/docs/specs",
        True,
        "aw specs",
        "design specs; owner writes via aw specs",
    ),
    TreePolicy(
        "plans",
        ".agents/plans",
        True,
        "aw ipd",
        "IPDs; owner writes via the aw ipd + noun-verb plan verbs",
    ),
    TreePolicy(
        "research",
        ".agents/docs/research",
        True,
        "aw research",
        "research corpus; owner writes via aw research",
    ),
    TreePolicy(
        "backlog",
        ".agents/backlog",
        True,
        "aw backlog",
        "attention-visible backlog tier; owner writes via aw backlog (records-class, dual-path with .aw/records/backlog)",
    ),
    TreePolicy(
        "walkthroughs",
        ".agents/docs/walkthroughs",
        False,
        "",
        "narrative records; no lifecycle status in v1 (OQ8)",
    ),
    TreePolicy(
        "roadmaps",
        ".agents/docs/roadmaps",
        False,
        "",
        "intent, not commitment; no lifecycle status in v1 (OQ8)",
    ),
    TreePolicy(
        "prompts",
        ".agents/prompts",
        True,
        "aw prompts",
        "staged prompts; lifecycle tracked by disposition directory (aw prompts)",
    ),
    TreePolicy(
        "comms",
        ".agents/comms",
        False,
        "",
        "deferred to Phase 3 (OQ3); own ack lifecycle not contracted here",
    ),
    TreePolicy(
        "docs-prompts",
        ".agents/docs/prompts",
        False,
        "",
        "the evergreen copy-paste prompt LIBRARY, not a lifecycle-tracked artifact tree",
    ),
    TreePolicy(
        "releases",
        ".agents/releases",
        True,
        "aw releases",
        "release records (ship-gate anchors); tracked lifecycle planned/blocked/shipped (awrelease)",
    ),
    # durablecapture-02 (`23nez-zab52`) E-03: `reviews` was the only consequential tree that was ABSENT
    # from this inventory rather than DECIDED, which spec 20260808-73wub-pof77-01 Section 8.6 calls a
    # violation ("every known tree is `tracked` ... or `excluded` (with rationale)"). It is EXCLUDED,
    # and the reason is decisive rather than a preference:
    #
    #   1. A REVIEW RECORD CARRIES NO `- Status:` FIELD AT ALL (measured over the whole live corpus:
    #      zero of 231 `.review.md` files contain one; the front matter is `Subject-Id`/`Subject-Type`/
    #      `Reviewed-At`/`Reviewer`/`Verdict`). This contract maps `(tree, native_status) -> class` and
    #      Section 6 requires that mapping be PURE and TOTAL over the tree's native enum while
    #      FORBIDDING the scanner to infer state from prose. A tree with no status field has no enum to
    #      be total over, so tracking it would need either a lifecycle the `reviews` owner has not
    #      defined or a class inferred from `Verdict`, and Section 6 forbids the second. This is the
    #      same rationale walkthroughs and roadmaps already carry ("no lifecycle status in v1").
    #   2. EXCLUSION LOSES NO ENFORCEMENT. `check.review-finding-unescalated` (severity `error`) and
    #      `check.review-decision-unescalated` (severity `warning`) already police review findings and
    #      decisions, so `aw attention` would add surfacing only, never a gate.
    #
    # NO SCAN ROOT IS ADDED FOR REVIEWS: `attention.scan` filters an excluded tree AFTER reading it
    # (`if not pol.tracked: continue`), so a root would cost 231 file reads per invocation for records
    # that are then discarded. Tracking the tree later is a CONTRACT change (a new native status
    # vocabulary plus an amendment to an `implemented` spec) and is maintainer scope, not a drive-by.
    TreePolicy(
        "reviews",
        ".agents/reviews",
        False,
        "",
        "review records carry NO `- Status:` field (Subject-Id/Subject-Type/Reviewed-At/Reviewer/Verdict only), so there is no native enum for the pure+total mapping Section 6 requires and inferring one from Verdict is forbidden; their findings are already policed as errors/warnings by check.review-finding-unescalated + check.review-decision-unescalated, so exclusion loses no enforcement",
    ),
)

TRACKED_TREES: Tuple[str, ...] = tuple(p.name for p in TREE_POLICY if p.tracked)


def is_nonartifact_name(name: str) -> bool:
    """True for files that live INSIDE a tracked tree but are not lifecycle artifacts (generated
    boards, templates, indexes, READMEs). They carry no status and are excluded from the view rather
    than flagged. Kept deliberately narrow and name-based so it is predictable."""

    lower = name.lower()
    if name == "README.md":
        return True
    if lower.endswith("-template.md") or lower.endswith("-index.md"):
        return True
    if lower.endswith("readme.md"):
        return True
    return False


def is_exempt_unclassified(rel_posix: str) -> bool:
    """True if an unclassified scanned path is exempt from the per-file unclassified drift.

    A repository-root document (a path with no '/' separator, structurally matching the
    non-tree SCAN_ROOTS entries) is a PROSE document and not a lifecycle artifact (it
    carries no `- Status:`, so the pure-and-total mapping Section 6 requires has no enum
    to be total over), matching the rationale that the walkthroughs and roadmaps exclusions
    already carry. Non-artifact files (such as READMEs and index files) are also exempt
    via is_nonartifact_name.
    """

    if "/" not in rel_posix:
        return True
    filename = rel_posix.rsplit("/", 1)[-1]
    return is_nonartifact_name(filename)


# --------------------------------------------------------------------------------------
# Per-tree native-status enums and the PURE, TOTAL class mapping (spec Section 6/7)
# --------------------------------------------------------------------------------------

# Specs (spec Section 7). The canonical spec status enum, pinned here so the coverage test diffs one
# symbol per tree. Derived from lifecycle_dirs.LIFECYCLE_SUBDIRS["specs"].
SPEC_STATUSES: FrozenSet[str] = frozenset(_LD.LIFECYCLE_SUBDIRS["specs"])

# Per-tree mapping fragments. Keyed by the canonical native enum for each tree:
#   plans   -> plans.RECOGNIZED
#   research-> research_contract.STATUSES
#   specs   -> SPEC_STATUSES (above)
# The plans/research enums are imported lazily by the coverage test to avoid a hard import cycle and to
# keep this module dependency-light; the mapping keys below MUST equal those enums exactly.

_SPEC_MAP: Dict[str, str] = {
    "draft": READY,
    "to-review": READY,
    "reviewed": READY,
    "approved": READY,
    "implementing": ACTIVE,
    "implemented": DONE,
    "deferred": BLOCKED,
    "parked": PARKED,
    "superseded": PARKED,
}

# Plans (over plans.RECOGNIZED). No native "executing" state exists yet (OQ5), so approved/auto-approved
# map to ready, NOT active; the scanner never infers execution. If the plans owner later adds a native
# executing state, add it here.
_PLANS_MAP: Dict[str, str] = {
    "draft": READY,
    "to-review": READY,
    "reviewed": READY,
    "approved": READY,
    "auto-approved": READY,
    "executed": DONE,
    "superseded": PARKED,
    "not-executed": PARKED,
    "reusable": READY,
}

# Research (over research_contract.STATUSES). Research has a genuine native ``active`` -> the live source
# of the attention ``active`` class in v1.
_RESEARCH_MAP: Dict[str, str] = {
    "todo": READY,  # rstodo 28fuq-tuh32: canonical hot not-yet-worked state (renamed from `intake`)
    "active": ACTIVE,
    "reference": DONE,
    "archive": PARKED,
}

# Pipeline position mapping for research prompts (IPD 62pin-xan53).
# Kept separate from _RESEARCH_MAP so MappingTotalityTests' assertion
# set(A.CLASS_MAPS["research"].keys()) == set(research_contract.STATUSES) remains exact.
_PROMPT_PIPELINE_MAP: Dict[str, str] = {
    "unrun": READY,
    "partial": ACTIVE,
    "synthesized": DONE,
}


# setupmarker Order 01: the AW operational-action ledger (and its _ACTIONS_MAP) was DELETED; it was
# redundant with the backlog tier and its scan stamped `.aw/state/` on read. The one reminder it held
# (setup-repo) is now the derived `.aw/setup-repo-needed.md` marker, not an attention tree.

# Backlog (attention-visible backlog tier; spec 20260813-85bef-zey38-01). open -> ready (committed,
# actionable), blocked -> blocked (committed but gated; carries a typed Gate-Kind/Gate-Ref),
# parked -> parked (uncommitted "maybe"; auto-hidden from the default board), done -> done.
# bklgrad Order 01 (34fux-siv85) E-02: graduated -> ACTIVE. The item's design was handed off to a
# plan/spec and implementation work explicitly exists, which is exactly this contract's definition of
# `active` ("work is EXPLICITLY in progress (a native state says so); never inferred"). It is NOT
# `ready` (no action is owed on the ITEM; the action lives on its linked plans), NOT `done` (nothing is
# implemented), and NOT `parked` (the work is intentionally live). This choice also PRESERVES the
# release gate for free: `attention.release_blockers` skips an item only when its class is `done`, so a
# graduated item carrying `Blocks-Release` stays in the outstanding blocker set. Mapping it to `done`
# would have silently dropped it from that set.
_BACKLOG_MAP: Dict[str, str] = {
    "open": READY,
    "graduated": ACTIVE,
    "blocked": BLOCKED,
    "parked": PARKED,
    "done": DONE,
}

# Release records (ship-gate anchors, awrelease): planned -> ready, blocked -> blocked, shipped -> done.
_RELEASES_MAP: Dict[str, str] = {
    "planned": READY,
    "blocked": BLOCKED,
    "shipped": DONE,
}

# Prompts (staging tree; plan `68cub-siw37`): pending -> ready, executed -> done,
# superseded -> parked, not-executed -> parked, reusable -> parked (OQ-01).
_PROMPTS_MAP: Dict[str, str] = {
    "pending": READY,
    "executed": DONE,
    "superseded": PARKED,
    "not-executed": PARKED,
    "reusable": PARKED,
}

# lanestrand-01 (`28har-haj56`) E-03: LANES, the one attention-visible thing that is NOT A FILE.
#
# THE TREE IS SYNTHETIC AND HAS NO `TreePolicy` ENTRY, DELIBERATELY. Every other fragment here keys a
# tracked directory that `iter_scan_files` walks; a lane exists only as a git branch plus a run-record
# field, so no scanned FILE may ever classify as `lanes` and adding it to `TREE_POLICY` would invite a
# `SCAN_ROOTS` growth over `.aw/worktrees`, which `13woc-sub95` ask 4 and `21xig-cog77`'s measured ruling both
# forbid (a filesystem-derived verdict rewrites history). The fragment lives HERE anyway, rather than
# as a parallel lookup in `attention.py`, so a lane state nobody mapped raises `UnknownNativeStatus`
# through the SAME `class_of` every other tree uses: a new lane state is then LOUD instead of silently
# `ready`. This adds NO sixth attention class.
#
# THE KEYS ARE `runner_shared.LANE_REPORT_STATES`, and `tests/test_attention_contract.py` pins the two
# sets equal so a state added there cannot silently go unmapped here. They are not imported at module
# level because this module is deliberately dependency-light and must not pull the runner library into
# every attention scan.
#
# THE MAPPING IS PER PREDICATE OUTCOME, NOT ONE BLANKET CLASS (plan `28har-haj56` OQ-01, resolved):
#
#   STRANDED -> blocked  Work exists and has not reached the integration target. It cannot proceed
#                        without a human act (merge it, or decide to drop it), which is what `blocked`
#                        means everywhere else in this view.
#   UNKNOWN  -> blocked  The landing question could not be answered. Fail closed: a human must look.
#                        Classing it `ready` would print a green verdict the data does not support.
#   LIVE     -> active   A live process owns the lane, so work is EXPLICITLY in progress, which is this
#                        contract's own definition of `active` ("never inferred"). It is NOT `blocked`:
#                        nothing is owed by a human, and a view that reds during every normal driver run
#                        is a view operators learn to ignore.
#   LANDED   -> done     The work is reachable from the integration target. Nothing is owed ON THE LANE.
#                        This stays `done` even when the lane's PLAN is not yet `executed`: the plan has
#                        its own row in the `plans` tree and is already reported there, so classing the
#                        lane `active` too would double-count one piece of work as two attention items.
#   EMPTY    -> done     The lane holds no commits beyond its base and its tree is clean. There is
#                        nothing to lose and nothing to do.
#   SUPERSEDED -> done   The lane's OWN commits never reached the target, but its PLAN has reached a
#                        terminal directory, so a later attempt redid the work and landed it. `done` is
#                        correct for the same reason LANDED is: nothing is OWED, and nothing is at risk.
#                        It is deliberately NOT `blocked`: no human act is required to save anything,
#                        and classing it `blocked` is exactly what held this board at `VIEW INVALID` on
#                        ten already-landed lanes (2026-09-22), which is how a gate teaches operators to
#                        stop reading it. Pruning the husk is tidy-up, not owed work, so it is reported
#                        at `info` severity rather than carried as an attention item.
_LANES_MAP: Dict[str, str] = {
    "STRANDED": BLOCKED,
    "UNKNOWN": BLOCKED,
    "LIVE": ACTIVE,
    "LANDED": DONE,
    "EMPTY": DONE,
    "SUPERSEDED": DONE,
}

# The registry of mapping fragments, one per tracked tree (plus the synthetic `lanes` tree above).
CLASS_MAPS: Dict[str, Dict[str, str]] = {
    "specs": _SPEC_MAP,
    "plans": _PLANS_MAP,
    "research": _RESEARCH_MAP,
    "backlog": _BACKLOG_MAP,
    "releases": _RELEASES_MAP,
    "prompts": _PROMPTS_MAP,
    "lanes": _LANES_MAP,
}


class UnknownNativeStatus(KeyError):
    """Raised by ``class_of`` when ``(tree, native_status)`` has no mapping. The scanner turns this into
    the ``attention.unknown-status`` / ``attention.unmapped-status`` violation, never a default class."""


def class_of(tree: str, native_status: str) -> str:
    """Return the attention class for ``(tree, native_status)``. PURE and TOTAL over each tracked tree's
    native enum; raises ``UnknownNativeStatus`` for an unmapped value (the caller renders a violation)."""

    fragment = CLASS_MAPS.get(tree)
    if fragment is None:
        raise UnknownNativeStatus(f"tree not tracked: {tree!r}")
    try:
        return fragment[native_status]
    except KeyError as exc:
        raise UnknownNativeStatus(
            f"no mapping for {tree!r} status {native_status!r}"
        ) from exc


# --------------------------------------------------------------------------------------
# Spec metadata + transition/authority contract (spec Section 7; OQ10 + the anti-self-approval floor)
# --------------------------------------------------------------------------------------

# A spec's status is a single front-matter bullet ``- Status: <bare-enum-token>`` with NO trailing
# prose; its grammar lives in ``artifact_meta.spec_status_bullet`` (IPD ``49muh-rif51``).

# Legal spec transitions (spec Section 7). Backward moves (e.g. reviewed -> to-review) are permitted and
# recorded; ``implemented``/``superseded`` are terminal-forward. Keyed old -> set of allowed new.
SPEC_TRANSITIONS: Dict[str, FrozenSet[str]] = {
    "draft": frozenset(("to-review", "deferred", "parked", "superseded")),
    "to-review": frozenset(("reviewed", "draft", "deferred", "parked", "superseded")),
    "reviewed": frozenset(
        ("approved", "to-review", "deferred", "parked", "superseded")
    ),
    "approved": frozenset(
        ("implementing", "reviewed", "deferred", "parked", "superseded")
    ),
    "implementing": frozenset(
        ("implemented", "approved", "deferred", "parked", "superseded")
    ),
    "implemented": frozenset(
        ("superseded", "deferred")
    ),  # terminal-forward; corrective only
    "deferred": frozenset(
        (
            "draft",
            "to-review",
            "reviewed",
            "approved",
            "implementing",
            "parked",
            "superseded",
        )
    ),
    "parked": frozenset(("draft", "to-review", "reviewed", "superseded")),
    "superseded": frozenset(("draft",)),  # corrective un-supersede only
}

# Legal backlog transitions (plan 35fev-jow40 E-03).
# Keyed old -> set of allowed new. Key set is validated against _LD.LIFECYCLE_SUBDIRS["backlog"].
#
# Edge justifications against measured repository practice (E-02 fence):
# - open -> {graduated, blocked, parked, done}:
#   Standard forward routes. `->graduated` for plan/spec handoff with From-Backlog;
#   `->blocked` when gated; `->parked` to shelve as an uncommitted maybe;
#   `->done` for direct fix with evidence or de-gate.
# - graduated -> {open, blocked, parked, done}:
#   `->open` is the runner's automated containment rollback when handoff verification
#   fails and the operator remedy (F-06); `->blocked` when gated during execution;
#   `->parked` to shelve active work; `->done` when linked plans execute.
# - blocked -> {open, graduated, parked, done}:
#   `->open` when gate clears; `->graduated` when gate resolves directly into active
#   handoff (measured in corpus); `->parked` to shelve; `->done` when resolved directly.
# - parked -> {open, blocked}:
#   `->open` when committed to; `->blocked` when discovered to depend on an external gate.
# - done -> {open, graduated}:
#   Deliberate corrective reopening. `->open` is pinned by shipped test suite
#   (tests/test_backlog_gate_follows_status.py, F-07) and required for release-gate
#   re-defaulting; `->graduated` is measured in the live corpus (item 16sar-ref44, F-05)
#   when partial deliverables land and active plan handoff continues.
#   The doc diagram in docs/artifact-lifecycles.md previously drew `done` as terminal,
#   which is narrower than shipped behavior and would break existing tests.
#
# Refused edges (the non-self complement over the 5x5 matrix):
# - parked -> done: parked is a deliberate set-aside ("uncommitted maybe") and must
#   be reopened to open before it can be closed done, so history records un-parking.
# - parked -> graduated: an uncommitted maybe must be reopened before design handoff.
# - done -> blocked: a done item needing more work must be reopened to open/graduated,
#   never re-blocked in place.
# - done -> parked: a done item cannot be shelved as a maybe without reopening first.
BACKLOG_TRANSITIONS: Dict[str, FrozenSet[str]] = {
    "open": frozenset(("graduated", "blocked", "parked", "done")),
    "graduated": frozenset(("open", "blocked", "parked", "done")),
    "blocked": frozenset(("open", "graduated", "parked", "done")),
    "parked": frozenset(("open", "blocked")),
    "done": frozenset(("open", "graduated")),
}

assert set(BACKLOG_TRANSITIONS.keys()) == set(
    _LD.LIFECYCLE_SUBDIRS["backlog"]
), "BACKLOG_TRANSITIONS keys must match lifecycle_dirs.LIFECYCLE_SUBDIRS['backlog']"

# Transition authority (spec Section 7). ``by_human`` means the mechanism requires an explicit
# --by-human attestation (a conscious speed bump recording attributed human approval; NOT anti-malicious crypto;
# see APPROVAL_FLOOR). ``evidence`` means a resolvable implementation-evidence citation is required.
#
# ``review_record`` (revsweep ``27xuw-yag50`` E-04, spec ``52put-kuc22`` R-11) is a THIRD requirement kind and a
# variety of ``evidence``: the citation is not passed on the command line but must EXIST in the reviews
# tree as a conforming ``.review.md`` naming this artifact. It is enforced by the one shared predicate
# ``review_findings.review_attestation_missing``, consulted by BOTH spec-setting surfaces (the forked
# ``specs.run_set`` and ``status_set.validate_transition_allowed``) and by ``aw check``.
#
# WHY ``->reviewed`` NEEDED AN ENTRY AT ALL. It had none, so ``aw specs set reviewed <id6>`` succeeded
# with no review, no findings, and no record, while the SAME claim on a plan is policed by
# ``check.review-finding-unescalated`` and the approval verdict guard. Specs AUTHORIZE plans, so the
# least-attested transition in the tree sat at the top of the authority chain.
#
# HONEST LIMIT, and the reason this is the ``evidence`` kind rather than something stronger: presence,
# type, and parseability of the record are enforced; that the review was COMPETENT is not, and cannot
# be. See APPROVAL_FLOOR's identical caveat and spec ``76hik-sih74`` Section 6.1. Do not describe this as a
# quality guarantee.
#
# TWO KEY SHAPES, ONE TABLE (lifepol ``31dov-jij72`` E-01, spec ``96neb-muh63`` Sections 5.1 and 8.2).
# The original keys are TARGET-ONLY spec keys (``->approved``), read by both spec-setting surfaces as
# ``TRANSITION_AUTHORITY.get(f"->{status}")``; they are kept byte-for-byte so those callers keep working.
# The lifecycle automation policy widened the table by the artifact-type axis with PAIR keys
# ``<type>:<old>-><new>`` (``<type>`` a singular name from ``CANONICAL_ARTIFACT_TYPES``) and wildcard-source
# keys ``<type>:*-><new>``. Every pair entry carries ``contract_closed`` (True means no policy setting and
# no override may let an automated actor perform the transition, spec Section 6.4) and
# ``automated_sibling_status`` (the honest automated route to the same stage, e.g. ``auto-approved``,
# which is a member of ``ipd_schema.READY_TO_EXECUTE`` and deliberately NOT of
# ``ipd_schema.APPROVAL_STATUSES``; it is named here, never redefined).
#
# ``lifecycle_policy`` READS THIS TABLE through ``transition_authority_for`` and defines NO parallel
# authority map: a second table answering "who may perform this transition" is exactly the divergence
# spec ``96neb-muh63`` Section 8.2 exists to end.
TRANSITION_AUTHORITY: Dict[str, Dict[str, object]] = {
    "->reviewed": {
        "who": "reviewer",
        "by_human": False,
        "human_token": False,
        "evidence": False,  # not a --evidence citation; see `review_record` below.
        "review_record": True,
    },
    "->approved": {
        "who": "human",
        "by_human": True,
        "human_token": True,
        "evidence": False,
    },
    "->implementing": {
        "who": "executor",
        "by_human": False,
        "human_token": False,
        "evidence": False,
    },
    "->implemented": {
        "who": "executor",
        "by_human": False,
        "human_token": False,
        "evidence": True,
    },
    "->deferred": {
        "who": "any",
        "by_human": False,
        "human_token": False,
        "evidence": False,
        "requires_gate": True,
    },
    # ---- Pair-keyed entries (spec 96neb-muh63 Sections 5.1, 6.4, 8.1, 8.2). ----
    # Human `approved` on a plan, from ANY source: contract-closed to automation (Section 6.4 row 1).
    "ipd:*->approved": {
        "who": "human",
        "by_human": True,
        "human_token": True,
        "evidence": False,
        "contract_closed": True,
        "automated_sibling_status": "auto-approved",
    },
    # The automated ready-to-execute tier (Section 8.1); an automated checker, never human approval.
    "ipd:*->auto-approved": {
        "who": "automated-checker",
        "by_human": False,
        "human_token": False,
        "evidence": False,
        "contract_closed": False,
        "automated_sibling_status": None,
    },
    # The gated terminal transition (Sections 3.3 and 3.6): a POLICY question (C-7), not contract-closed.
    "ipd:*->executed": {
        "who": "executor",
        "by_human": False,
        "human_token": False,
        "evidence": False,
        "terminal": True,
        "contract_closed": False,
        "automated_sibling_status": None,
    },
    # The anti-self-approval floor, from ANY source (Section 6.4 row 2).
    "spec:*->approved": {
        "who": "human",
        "by_human": True,
        "human_token": True,
        "evidence": False,
        "contract_closed": True,
        "automated_sibling_status": None,
    },
    # Deterministic tool-owned spec closeout (backlog 24nub-wum69; spec 96neb-muh63 Section 6.4
    # amendment): governed by policy condition C-7 (not contract-closed), while managed worker
    # lanes (AW_EXECUTION_ROLE=worker) remain blocked fail-closed by the C-8 worker-role invariant
    # in status_set, and the --evidence and [Deferred]-ID invariants remain non-overridable.
    "spec:*->implemented": {
        "who": "executor",
        "by_human": False,
        "human_token": False,
        "evidence": True,
        "terminal": True,
        "contract_closed": False,
        "automated_sibling_status": None,
    },
    # Automated backlog close (Sections 3.4, 3.5, 3.10 A-5): POLICY (C-7) plus the C-6 `->done` invariant.
    "backlog:*->done": {
        "who": "any",
        "by_human": False,
        "human_token": False,
        "evidence": False,
        "terminal": True,
        "release_gate": True,
        "contract_closed": False,
        "automated_sibling_status": None,
    },
    # `aw prompt run --mark-executed` (Section 3.9 re-measure): an automated terminal write (C-7).
    "prompt:pending->executed": {
        "who": "executor",
        "by_human": False,
        "human_token": False,
        "evidence": False,
        "terminal": True,
        "contract_closed": False,
        "automated_sibling_status": None,
    },
}

# The canonical SINGULAR artifact-type vocabulary of spec `76hik-sih74` Section 2.2, in that spec's order.
# It is the same vocabulary `run_selection_policy.SPEC_TYPE_BY_RESOLVER_TYPE` maps onto; it is hosted HERE
# (a module with no package import beyond `lifecycle_dirs`) so `lifecycle_policy` can share it without
# importing `run_selection_policy`, which imports `status_set` and would close a cycle once `status_set`
# consults `lifecycle_policy` (plan 73gon-zom99). A test pins the two mappings equal.
CANONICAL_ARTIFACT_TYPES: Tuple[str, ...] = (
    "ipd",
    "spec",
    "backlog",
    "prompt",
    "research",
    "release",
    "walkthrough",
)

# Plural resolver type (`status_set.canonical_type` / `detect_artifact_type`) -> singular canonical type.
RESOLVER_TYPE_TO_ARTIFACT_TYPE: Mapping[str, str] = {
    "plans": "ipd",
    "specs": "spec",
    "backlog": "backlog",
    "prompts": "prompt",
    "research": "research",
    "releases": "release",
    "walkthroughs": "walkthrough",
}

# The native status vocabulary per canonical type, DERIVED from the per-tree class maps above (each of
# which is pinned total over its tree's native enum), never re-listed. `walkthrough` has no lifecycle.
ARTIFACT_STATUS_VOCABULARY: Mapping[str, FrozenSet[str]] = {
    "ipd": frozenset(_PLANS_MAP),
    "spec": frozenset(_SPEC_MAP),
    "backlog": frozenset(_BACKLOG_MAP),
    "prompt": frozenset(_PROMPTS_MAP),
    "research": frozenset(_RESEARCH_MAP),
    "release": frozenset(_RELEASES_MAP),
    "walkthrough": frozenset(),
}

# Statuses that END an artifact's life (spec 96neb-muh63 Section 5.5), the targets condition C-7
# ("may an automated actor write a terminal state at all") applies to.
TERMINAL_STATUSES_BY_TYPE: Mapping[str, FrozenSet[str]] = {
    "ipd": frozenset(("executed", "superseded", "not-executed")),
    "spec": frozenset(("implemented", "superseded")),
    "backlog": frozenset(("done",)),
    "prompt": frozenset(("executed", "superseded", "not-executed")),
    "research": frozenset(("archive",)),
    "release": frozenset(("shipped",)),
    "walkthrough": frozenset(),
}

# The `TRANSITION_AUTHORITY` fields every `transition_authority_for` result carries, with their defaults.
_PAIR_AUTHORITY_DEFAULTS: Dict[str, object] = {
    "contract_closed": False,
    "automated_sibling_status": None,
    "terminal": False,
}


def canonical_artifact_type(artifact_type: Optional[str]) -> Optional[str]:
    """Return the singular canonical type for a singular OR plural (resolver) name, else ``None``. Total."""

    token = (artifact_type or "").strip().lower()
    if token in CANONICAL_ARTIFACT_TYPES:
        return token
    return RESOLVER_TYPE_TO_ARTIFACT_TYPE.get(token)


def transition_legal(
    artifact_type: Optional[str], current_status: str, target_status: str
) -> bool:
    """True iff ``current -> target`` is a legal move for ``artifact_type`` as far as THIS module knows.

    Specs and backlog items are checked against their full transition graphs. Plans and prompts are
    checked against their status vocabulary plus the one rule ``ipd_lifecycle`` states for every
    plan edge: no move OUT of a terminal status (``ipd_lifecycle`` itself imports ``status_set`` and so
    cannot be imported here). Research and release records are checked against their vocabulary only.
    Total: an unknown type or status returns False.
    """

    kind = canonical_artifact_type(artifact_type)
    old = (current_status or "").strip().lower()
    new = (target_status or "").strip().lower()
    if kind is None or not old or not new or old == new:
        return False
    if kind == "spec":
        return transition_allowed(old, new)
    if kind == "backlog":
        return backlog_transition_allowed(old, new)
    vocab = ARTIFACT_STATUS_VOCABULARY.get(kind, frozenset())
    if old not in vocab or new not in vocab:
        return False
    if kind in ("ipd", "prompt") and old in TERMINAL_STATUSES_BY_TYPE[kind]:
        return False
    return True


def transition_authority_for(
    artifact_type: Optional[str], current_status: str, target_status: str
) -> Dict[str, object]:
    """The authority requirements for ``(artifact_type, current -> target)``, read from ``TRANSITION_AUTHORITY``.

    Resolution, most specific last so it wins: for specs the legacy target-only ``->target`` entry, then
    the wildcard ``<type>:*->target`` entry, then the exact ``<type>:<current>->target`` entry. The result
    is a NEW dict (the table is never mutated) that always carries ``contract_closed``,
    ``automated_sibling_status`` and ``terminal`` (``terminal`` falls back to
    ``TERMINAL_STATUSES_BY_TYPE``), plus ``matched_keys``, the table keys that contributed, in order.
    Pure and total: an unknown type yields the defaults with no matched keys.
    """

    kind = canonical_artifact_type(artifact_type)
    old = (current_status or "").strip().lower()
    new = (target_status or "").strip().lower()
    result: Dict[str, object] = dict(_PAIR_AUTHORITY_DEFAULTS)
    matched = []
    if kind is not None and new:
        candidates = []
        if kind == "spec":
            candidates.append(f"->{new}")
        candidates.append(f"{kind}:*->{new}")
        if old:
            candidates.append(f"{kind}:{old}->{new}")
        for key in candidates:
            entry = TRANSITION_AUTHORITY.get(key)
            if entry is not None:
                result.update(entry)
                matched.append(key)
        if not result.get("terminal"):
            result["terminal"] = new in TERMINAL_STATUSES_BY_TYPE.get(kind, frozenset())
    result["matched_keys"] = tuple(matched)
    return result


# The anti-self-approval FLOOR (spec F11; Order 01 finding L2-01/L4-04; revised 2026-08-15).
# aw specs enforces that ``reviewed -> approved`` requires an explicit ``--by-human`` attestation.
APPROVAL_FLOOR = (
    "The reviewed -> approved mechanism requires an EXPLICIT --by-human attestation (a conscious speed "
    "bump recording attributed human approval; no TTY requirement, no false 'I am human' claim). A plain "
    "status set WITHOUT --by-human is INSUFFICIENT: it stops and refuses the transition. The "
    "implementing -> implemented transition requires a RESOLVABLE evidence citation (e.g. an existing "
    ".agents/plans/executed/ IPD path), not merely a well-formed string; aw specs enforces presence + "
    "format + resolvability, NOT semantic verification that the work truly happened. The "
    "to-review -> reviewed transition requires a CONFORMING REVIEW RECORD naming the spec as its "
    "Subject-Id (revsweep 27xuw-yag50); like the evidence citation it proves a review OCCURRED and was "
    "RECORDED, and it does NOT prove the review was competent."
)


def transition_allowed(old: str, new: str) -> bool:
    """True iff ``old -> new`` is a legal spec transition (Section 7)."""

    return new in SPEC_TRANSITIONS.get(old, frozenset())


def backlog_transition_allowed(old: str, new: str) -> bool:
    """True iff ``old -> new`` is a legal backlog transition.

    Fail-closed on unknown source status (returns False).
    """

    return new in BACKLOG_TRANSITIONS.get(old, frozenset())


# --------------------------------------------------------------------------------------
# Gate contract (spec Section 8.4; OQ6) + output-safety (Section 8.8)
# --------------------------------------------------------------------------------------

GATE_KINDS: FrozenSet[str] = frozenset(
    ("artifact", "decision", "todo", "issue", "date", "external")
)

# Gate fields are sibling front-matter bullets read through ``artifact_meta`` (``gate_kind``,
# ``gate_ref``, ``gate_summary``; spec ``45xew-rij49`` C5), the one metadata reader.

# Output-safety (Section 8.8): descriptive fields are single-line, bounded, control-char-free.
MAX_DESCRIPTIVE_LEN = 300

# Prose-class descriptive fields (Scope, Concern, Question) carry multi-sentence explanations and
# measured citations rather than one-line labels. F-05 measured that the single longest prose value
# in the live corpus is a 4216-character - Concern:; violations across bounds dropped from 1000->675,
# 1500->225, 2000->71, 2500->28, 3000->9, 3500->3, 4000->1, 4096->1, to 4300->0. 4300 is the
# smallest round value clearing the corpus with headroom (~1.02x over the 4216 live max).
# This number is a MEASURED CEILING on existing prose, not a licence to write a 4000-char field.
MAX_PROSE_DESCRIPTIVE_LEN = 4300
PROSE_DESCRIPTIVE_FIELDS: FrozenSet[str] = frozenset(("Scope", "Concern", "Question"))

# C0 (except we never allow tab/newline inside a field) + C1 + DEL; ANSI ESC included.
# Also matches the nine bidi overrides and isolates (U+202A..U+202E LRE/RLE/PDF/LRO/RLO and
# U+2066..U+2069 LRI/RLI/FSI/PDI): category Cf format characters that act as display-order
# controls (Trojan Source presentation attacks) and must be rejected from descriptive fields.
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
_HTTP_URL_RE = re.compile(r"^https?://\S+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TODO_ID_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
_DECISION_ID_RE = re.compile(r"^D\d+[a-z]*$")
# artifact: repo-relative POSIX path with an optional Markdown anchor; must not escape the repo.
_ARTIFACT_REF_RE = re.compile(r"^(?!/)(?!.*\.\.)[A-Za-z0-9._/-]+(#[A-Za-z0-9._-]+)?$")


def _is_safe_descriptive_bounded(value: Optional[str], max_len: int) -> bool:
    if value is None:
        return True
    if len(value) > max_len:
        return False
    if "\n" in value or "\r" in value:
        return False
    if _CONTROL_CHAR_RE.search(value):
        return False
    return True


def is_safe_descriptive(value: Optional[str]) -> bool:
    """Section 8.8: a descriptive field is a single, bounded, control-char-free line."""
    return _is_safe_descriptive_bounded(value, MAX_DESCRIPTIVE_LEN)


def is_safe_prose_descriptive(value: Optional[str]) -> bool:
    """Section 8.8 (prose class): multi-sentence prose field bounded at MAX_PROSE_DESCRIPTIVE_LEN."""
    return _is_safe_descriptive_bounded(value, MAX_PROSE_DESCRIPTIVE_LEN)


def validate_gate_ref(kind: str, ref: str) -> bool:
    """Per-kind ``Gate-Ref`` validator (Section 8.4). Returns False on any malformed ref."""

    if not ref or not is_safe_descriptive(ref):
        return False
    if kind == "date":
        return bool(_DATE_RE.match(ref))
    if kind == "issue":
        return bool(_HTTP_URL_RE.match(ref))  # http(s) only; no javascript:/file:/data:
    if kind == "artifact":
        return bool(_ARTIFACT_REF_RE.match(ref))
    if kind == "todo":
        return bool(_TODO_ID_RE.match(ref))
    if kind == "decision":
        return bool(_DECISION_ID_RE.match(ref))
    if kind == "external":
        return bool(ref.strip())  # nonempty opaque, treated as data
    return False


def validate_gate_flags(
    verb: str,
    kind: Optional[str],
    ref: Optional[str],
    summary: Optional[str] = None,
) -> Optional[str]:
    """Validate typed gate flags at the point of typing.

    Enforces that both flags are provided together, kind is in GATE_KINDS,
    ref is valid for that kind under validate_gate_ref, and summary (if supplied)
    is safe descriptive text using the shared Section 8.8 vocabulary.
    Returns an error message string if invalid, or None if valid.
    """
    if not kind or not ref:
        return f"{verb}: requires --gate-kind and --gate-ref"
    if kind not in GATE_KINDS:
        return f"{verb}: --gate-kind must be one of {sorted(GATE_KINDS)}"
    if not validate_gate_ref(kind, ref):
        return f"{verb}: --gate-ref is invalid for kind {kind!r}: {ref!r}"
    if summary is not None:
        refusal = refuse_unsafe_descriptive(verb, "--gate-summary", summary)
        if refusal is not None:
            return refusal
    return None


def refuse_unsafe_descriptive(
    verb: str,
    flag: str,
    value: Optional[str],
    *,
    bound_length: bool = True,
    prose: bool = False,
) -> Optional[str]:
    """Judge one descriptive value against Section 8.8 output-safety.

    When bound_length is True, delegates the verdict to is_safe_descriptive (or
    is_safe_prose_descriptive when prose=True).
    When bound_length is False (line-integrity mode), validates newlines/carriage returns
    and control characters without applying the length bound.
    Returns None if value is None or valid, else a refusal message naming verb, flag, and cause.
    """
    if value is None:
        return None
    prefix = f"{verb}: " if verb else ""
    max_len = MAX_PROSE_DESCRIPTIVE_LEN if prose else MAX_DESCRIPTIVE_LEN
    predicate = is_safe_prose_descriptive if prose else is_safe_descriptive
    if bound_length:
        if predicate(value):
            return None
        if "\n" in value or "\r" in value:
            return f"{prefix}{flag} must not contain embedded newlines"
        if _CONTROL_CHAR_RE.search(value):
            return f"{prefix}{flag} must not contain control characters"
        if len(value) > max_len:
            return (
                f"{prefix}{flag} exceeds maximum length of {max_len} "
                f"characters ({len(value)} > {max_len})"
            )
        return f"{prefix}{flag} is not a valid descriptive field"
    else:
        has_newline = "\n" in value or "\r" in value
        is_safe_line = (
            not has_newline
            and predicate(value.replace("\n", "").replace("\r", "")[:max_len])
            and not _CONTROL_CHAR_RE.search(value)
        )
        if is_safe_line:
            return None
        if has_newline:
            return f"{prefix}{flag} must not contain embedded newlines"
        if _CONTROL_CHAR_RE.search(value):
            return f"{prefix}{flag} must not contain control characters"
        return f"{prefix}{flag} is not a valid descriptive field"


# --------------------------------------------------------------------------------------
# Workflow-history record grammar (spec Section 8.2/8.5; OQ2)
# --------------------------------------------------------------------------------------

# One dated record per touch: ``- YYYY-MM-DD <free single line>``. The DATE is the machine field.
# The history block reader, the newest-record rule and the ``last_history_at`` derivation live in
# ``artifact_meta`` (``history_records``, ``_newest_history_record``, ``_last_history_at``; IPD
# ``49muh-rif51``, spec ``45xew-rij49`` C5), the one metadata reader, as does the record grammar
# (``artifact_meta.is_history_record``, ``artifact_meta.history_record_date``).


# The ONE definition of "is this actor writable into a history line" (plan 58vog-kom81 E-01).
#
# WHY IT LIVES HERE, since the placement was the one real constraint on this refactor. The check was
# born inside `ipd_lifecycle.retire_orchestrator`, but `status_set.apply_status_change` is the SINGLE
# writer of every artifact's history line and must call it too (E-07), and `ipd_lifecycle` already
# imports `status_set` (as `_ss`), so a helper hosted in `ipd_lifecycle` would force a cycle. This
# module is stdlib-only with ZERO package imports and sits beside the history-record writers'
# contract, so every caller can reach it and no cycle is possible.
#
# WHY THE REFUSAL SURVIVES THE READER WIDENING, which is the question a later reader will ask. Plan
# 58vog-kom81 E-03/E-08 made the three readers TOLERANT of a parenthesized actor (lazy captures), so this
# guard is no longer propping up a parser limitation. It now enforces the CONVENTION: every writer in
# the toolkit emits the parenthesis-free `key=value` shape (`oc_runipd.driver_actor`), one shape is
# cheaper to read and grep than two, and a nested-paren actor is still ambiguous to a human skimming
# `- <date> <status> (<actor>): <msg>`. Refusing at the setter also keeps the failure BEFORE the
# lifecycle commit, which is the whole point: the alternative was a post-commit lint failure that
# left finalize `committed-incomplete` with a resume instruction that could not succeed.
ACTOR_PARENTHESIS_REMEDY = (
    "Render qualifiers as key=value (see oc_runipd.driver_actor), e.g. "
    "'opencode model=its_direct/some-model' rather than 'opencode (its_direct/some-model)'."
)


def actor_refusal(actor: Optional[str]) -> Optional[str]:
    """The reason ``actor`` may NOT be written into a ``## Workflow history`` line, or ``None`` if it may.

    Pure and total. Two refusals, in this order: an EMPTY (or whitespace-only) actor, and an actor
    containing a parenthesis. Callers must invoke this BEFORE any mutation - that ordering is the
    defect this helper exists to close (plan 58vog-kom81).

    The returned string is operator-facing documentation: it names the accepted shape rather than only
    rejecting the bad one, because the caller who tripped it needs to know what to type instead.
    """

    if actor is None or not actor.strip():
        return "a non-empty actor is required."
    stripped = actor.strip()
    if "(" in stripped or ")" in stripped:
        return (
            f"actor {stripped!r} contains a parenthesis. The history line is "
            "'- <date> <status> (<actor>): <msg>', and every writer in this toolkit emits a "
            f"parenthesis-free actor, so a nested parenthesis is ambiguous. {ACTOR_PARENTHESIS_REMEDY}"
        )
    return None


# --------------------------------------------------------------------------------------
# Stable rule-id catalog + the agent-record shape (spec Section 8.3; Order 01 finding L1-01)
# --------------------------------------------------------------------------------------

# The CLOSED catalog of stable ``--check``/``--agent`` rule identifiers, one per F3/8.8 violation class.
# Orders 02 and 03 MUST use these ids; they do NOT free-hand new ones. The agent record is the house
# ``location<TAB>rule<TAB>detail`` form (artifact_core.Drift): the third field is ``detail``, NOT severity.
RULE_IDS: FrozenSet[str] = frozenset(
    (
        "attention.missing-status",
        "attention.unknown-status",
        "attention.unmapped-status",
        "attention.gate-missing",  # deferred without a gate
        "attention.gate-malformed",  # bad Gate-Kind / Gate-Ref
        "attention.gate-forbidden",  # gate fields on a non-deferred status
        "attention.history-missing",
        "attention.history-malformed",
        "attention.duplicate-id",
        "attention.duplicate-path",
        "attention.disposition-mismatch",  # plans dir vs terminal status
        "attention.unstable-path",  # invalid/symlink-escaping repo-relative path
        "attention.unreadable",  # unreadable / unsupported-encoding / malformed front matter
        "attention.unclassified-tree",
        # attention.uninventoried-tree is a per-DIRECTORY finding (location is a tree root),
        # distinct from attention.unclassified-tree which is a per-FILE finding (E-03).
        "attention.uninventoried-tree",
        "attention.unsafe-field",  # control-char / over-length / newline / non-http issue url
        "attention.external-state-invalid",  # invalid, unreadable, or escaping external AW state root
    )
)

# Escaping policy for untrusted, non-repr'd values rendered on single-line human surfaces
# (tab/newline/carriage-return/backslash), preventing line splits in the human `location: rule: detail`
# output, board gate-ref suffixes, and spec history lines. The name _AGENT_ESCAPES is historical:
# the retired TSV wire form is gone, and modern agent surfaces (aw.agent/v1, --json) JSON-encode
# `detail` so they need no escaping. Values already passed through repr must NOT be passed through
# escape_detail (repr already escapes control characters and backslashes, so re-escaping doubles them).
_AGENT_ESCAPES = (("\\", "\\\\"), ("\t", "\\t"), ("\n", "\\n"), ("\r", "\\r"))


def escape_detail(detail: str) -> str:
    """Keep an untrusted, non-repr'd value on one line of a human-rendered surface.

    Replaces backslash, tab, newline, and carriage return with their two-character escape
    sequences so an unescaped value cannot split a single-line human output (such as
    `location: rule: detail` checks, board gate-ref suffixes, or spec history records).

    Machine-readable surfaces (aw.agent/v1, --json) JSON-encode `detail` and require no escaping.
    Callers formatting values with `repr` must NOT pass them through `escape_detail`, as repr
    already escapes control bytes and backslashes.
    """

    out = detail
    for raw, rep in _AGENT_ESCAPES:
        out = out.replace(raw, rep)
    return out


def neutralize_control_characters(value: str) -> str:
    """Neutralize control characters in a string by replacing them with U+FFFD.

    Reuses the contract's shared ``_CONTROL_CHAR_RE`` (C0, C1, DEL, and the nine
    bidi overrides and isolates U+202A..U+202E, U+2066..U+2069) rather than
    maintaining a second character class, ensuring the renderer neutralizes
    precisely what ``is_safe_descriptive`` rejects. Zero-width format characters
    (U+200B..U+200D, U+00AD, U+FEFF) outside the bidi set are deliberately
    preserved.
    """
    if not value:
        return value
    return _CONTROL_CHAR_RE.sub("\ufffd", value)


_MARKDOWN_INLINE_ESCAPES = (
    ("\\", "\\\\"),
    ("|", "\\|"),
    ("[", "\\["),
    ("]", "\\]"),
    ("<", "\\<"),
)


def escape_markdown_inline(value: str) -> str:
    """Escape Markdown metacharacters for the attention board's inline detail line.

    Escapes with a leading backslash EXACTLY five characters in this order:
      1. ``\\`` FIRST: Escaped first so an authored backslash cannot be confused
         with an inserted escape backslash.
      2. ``|``: Table breaker (Section 8.8); prevents table column splitting.
      3. ``[`` and ``]``: Link and image delimiters (``[text](url)`` and ``![alt](url)``).
      4. ``<``: Opening delimiter for HTML tags and autolinks (``<tag>``); prevents
         raw HTML / tag injection.

    Deliberately NOT escaped (measured over the live corpus):
      - ```` ` ```` (backtick): Live corpus has zero odd counts; does not open unterminated code spans.
      - ``_``: Emphasis; intraword underscores are cosmetic rather than injection risks.
      - ``*``: Emphasis; cosmetic rather than injection risk.
      - ``#`` and ``>``: Headings and blockquotes; active only at line start, whereas detail
        text follows a fixed six-space indent and tag prefix.

    This is NOT a CommonMark-compliant escaper; it is a targeted inline-context
    transform for the attention board detail surface.
    """
    if not value:
        return value
    out = value
    for raw, rep in _MARKDOWN_INLINE_ESCAPES:
        out = out.replace(raw, rep)
    return out


# --------------------------------------------------------------------------------------
# Federation peer summary contract (Set awfed Order 05, 46gay-suz87; OQ-03 / D11)
# --------------------------------------------------------------------------------------

FEDERATION_PEER_STATUSES: FrozenSet[str] = frozenset(
    ("resolved", "unavailable", "ambiguous-peer")
)


class PeerSummary(NamedTuple):
    """Summary of one federation peer's resolution outcome for multi-project attention views.

    Uses canonical ``name`` (never ``alias``) per Decision D11 and resolved ``OQ-03``, and
    deliberately omits machine-local ``peer_root`` and raw candidate paths.
    """

    name: str
    status: str
    root_source: Optional[str] = None
    ref_name: Optional[str] = None
    commit_hash: Optional[str] = None
    local_ahead_hint: Optional[str] = None
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to the canonical JSON/agent ``peers[]`` entry shape (OQ-03)."""
        return {
            "name": self.name,
            "status": self.status,
            "root_source": self.root_source,
            "ref": self.ref_name,
            "commit": self.commit_hash,
            "local_ahead_hint": self.local_ahead_hint,
            "reason": self.reason,
        }

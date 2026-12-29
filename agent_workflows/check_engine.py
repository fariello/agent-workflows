"""Unified check engine: compose the existing per-type validators into one Drift list per record
type. Pure (returns Drift, never prints). Consumed by the `aw check <type>` verb (awcmdsurf).

THE PLANS SWEEP RUNS THE WHOLE `IPD-*` LINT FAMILY, at the `author` CHECKPOINT ONLY (lintreach
`54vor-paz95`). `check_content`'s plans branch calls :func:`check_ipd_lint_reach`, which calls the REAL
`ipd_lint.lint_file`, so `aw check` reports what `aw ipd lint` would refuse and the two surfaces cannot
drift apart in what they consider conformant. It is reported under ONE umbrella code,
`check.ipd-lint-diagnostic`, carrying the underlying `IPD-*` code and message in its detail, and it is
registered `info` so it cannot move an exit code (see that registration for why `warning` would NOT
have been advisory here, and the plan's OQ-04 for the open question of whether it should ever block).

`author` IS THE ONLY DEFENSIBLE CHECKPOINT FOR A SWEEP, and the reason is recorded here because the
obvious "improvement" is to make it configurable or to default it to the stricter value. Measured at
HEAD `cd2e6adb`: `author` -> 0 diagnostics across 702 plans, while `pre-transition` -> 1199 across all
76 pending plans, 1196 of them `IPD-S404` ("not 'performed' at pre-transition"), which is the CORRECT
state of any plan that has not executed yet. Sweeping `pre-transition` would therefore mass-fail the
tree for being in its normal condition. `aw ipd lint` and `aw ipd begin` already apply that stricter
phase where it belongs, to ONE plan that is actually transitioning."""

from __future__ import annotations

import contextlib
import functools
import importlib.util
import os
import re as _re
from collections.abc import Collection, Iterable, Sequence
from pathlib import Path, PurePosixPath
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    FrozenSet,
    List,
    NamedTuple,
    Optional,
    Set,
    Tuple,
    TypeVar,
)

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming

if TYPE_CHECKING:
    from agent_workflows import engine as _engine
else:
    from agent_workflows._lazy import lazy_module as _lazy_module

    _engine = _lazy_module("agent_workflows.engine")
from agent_workflows import (
    ipd_schema as _S,
)  # low-level; safe (no cycle) - ipddeps 75zec-yag10
from agent_workflows import layout
from agent_workflows import lifecycle_dirs as _LD
from agent_workflows import record_producers as _rp
from agent_workflows import run_selection_policy as _rsp

_F = TypeVar("_F", bound=Callable[..., Any])


def _with_scan_once(fn: _F) -> _F:
    @functools.wraps(fn)
    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import selectors as _sel

        with (
            _meta.scan_once(),
            _meta.ephemeral_if_uninitialized(),
            _sel.scan_once(),
        ):
            return fn(*args, **kwargs)

    return _wrapped  # type: ignore[return-value]


# Which check kinds each type supports today. "names" = filename-grammar conformity;
# "content" = front-matter/status/contract; "refs" = reference integrity (via the index drift).
SUPPORTED: Dict[str, tuple] = {
    "plans": ("names", "content", "refs"),
    "specs": ("names", "content"),
    "backlog": ("names", "content"),
    "research": ("names", "content", "refs"),
    "prompts": ("names", "content"),
    "walkthroughs": ("names",),
    "roadmaps": ("names",),
    "releases": ("names", "content"),
}

# Spec id6-in-filename cutover (IPD 88div-fin86 E-03 / OQ-01): specs are the last faceted type to adopt
# the id6-clustered grammar. To grandfather the existing legacy `YYYYMMDD-HHMM-NN-<slug>.spec.md`
# corpus while forcing id6 GOING FORWARD, a spec whose FILENAME date is at/after this cutover MUST
# be id6-clustered (`require_id6=True`); a pre-cutover spec stays conformant in either shape. There
# is NO pre-existing name-conformance cutover mechanism in this module to reuse (verified); this is
# the single configured boundary. Value chosen (run-20260828T035444Z-36740 DECISION 11-88div-fin86-D1):
# strictly AFTER the newest existing legacy-named spec date (20260827), so ALL existing specs remain
# grandfathered. A future migration run that mass-renames the legacy specs may lower it.
SPEC_ID6_CUTOVER_DATE = (
    "20260828"  # compact YYYYMMDD; require_id6 iff filename date >= this
)

# Prompt id6-in-filename cutover (IPD 76pux-ber13 E-03 / OQ-02): prompts adopt the id6-clustered grammar
# GOING FORWARD, so a prompt whose FILENAME date is at/after the cutover MUST be id6-clustered while
# a pre-cutover prompt stays conformant in either shape (all 17 measured 2026-09-20 are pre-cutover
# and remain valid). THIS CONSTANT IS THE FALLBACK, NOT THE BOUNDARY: `_prompt_requires_id6` resolves
# `config.resolve_cutover_date(repo_root, "prompt_id6")` FIRST, exactly as `_spec_requires_id6` does,
# so a repository moves its own boundary in `.aw/config/project.json` and never by editing Python.
# The fallback is non-`None` DELIBERATELY, which is what avoids BOTH documented failure modes: a
# config-only resolver fails open to `None` and grandfathers every prompt forever (the decoration
# mode `CARRIER_CUTOVER_DATE`'s comment records, and the reason it chose a bare constant), while a
# constant-only rule ships an immovable date in a repo that already moved that capability into
# config. Value `20260921`: strictly AFTER the only conforming prompt already in the tree
# (`20260920-plainlang-01-39nam-roq91-...`, hand-named ahead of this plan), so that file's conformance
# stays incidental rather than load-bearing, and every legacy name is grandfathered under either
# shape. A future migration that mass-renames the legacy corpus may lower it.
PROMPT_ID6_CUTOVER_DATE = (
    "20260921"  # compact YYYYMMDD; require_id6 iff filename date >= this
)

# Walkthrough id6-in-filename cutover (IPD 68bub-ret15 E-03 / D140): walkthroughs adopt the id6-clustered
# grammar GOING FORWARD, so a walkthrough whose FILENAME date is at/after the cutover MUST be
# id6-clustered while a pre-cutover walkthrough stays conformant in either shape (all 24 measured
# 2026-09-27 are pre-cutover and remain valid). THIS CONSTANT IS THE FALLBACK, NOT THE BOUNDARY:
# `_walkthrough_requires_id6` resolves `config.resolve_cutover_date(repo_root, "walkthrough_id6")`
# FIRST, exactly as `_spec_requires_id6` and `_prompt_requires_id6` do, so a repository moves its
# own boundary in `.aw/config/project.json` and never by editing Python. The fallback is non-`None`
# DELIBERATELY, avoiding both failure modes.
WALKTHROUGH_ID6_CUTOVER_DATE = (
    "20260927"  # compact YYYYMMDD; require_id6 iff filename date >= this
)

# --------------------------------------------------------------------------------------
# Versioned policy schema (agentadhere Phase 1, IPD 80raw-xed61).
#
# The shared policy engine is the host-independent deterministic core every later layer (atomic
# commands, git hooks, CI) calls, so the finding shape and the rule -> {severity, assurance,
# determinism} mapping must be STABLE and VERSIONED. This registry is that contract. Each rule id
# maps to its Phase-0 assurance class (spec 32fex-teh78: I-01..I-15) and its determinism tag; the
# `enrich_drift` helper stamps those onto a `Drift` so the machine-readable `aw check` output carries
# the full documented shape. The DATA output carries `policy_schema_version` so a hook/CI can assert
# compatibility independently; it is reconciled with (not a replacement for) the agent envelope
# `aw.agent/v1` (OQ-01). An unregistered rule id is enriched conservatively (error/repository/
# deterministic) so a new rule is never SILENTLY unclassified.
POLICY_SCHEMA_VERSION = "aw.policy/v1"

# Assurance classes (Phase-0 catalog spec 32fex-teh78 Section 2): the bare tokens used in the finding
# shape. `guidance` = cooperative agents should follow; `repository` = a noncompliant artifact must
# fail checks/merge (deterministic over the artifact; authoritative only when the same check gates
# merge in CI); `authority` = must survive a fully privileged local agent (needs external authority).
ASSURANCE_GUIDANCE = "guidance"
ASSURANCE_REPOSITORY = "repository"
ASSURANCE_AUTHORITY = "authority"

# Determinism tags (findings 7.2 / catalog): how a finding's truth was reached.
DET_DETERMINISTIC = "deterministic"
DET_HEURISTIC = "heuristic"
DET_ATTESTED = "attested"


class RuleSpec(NamedTuple):
    """One rule's stable policy metadata (agentadhere Phase 1)."""

    severity: str  # "error" | "warning" | "info"
    assurance: str  # ASSURANCE_*
    determinism: str  # DET_*
    invariant: (
        str  # the Phase-0 catalog invariant id it enforces (e.g. "I-03"), or "" if none
    )


# The versioned rule registry: stable rule id -> RuleSpec. Assurance classes trace to the Phase-0
# invariant catalog (spec 32fex-teh78). Rules not listed here fall back to a conservative default.
# See docs/cli-output-contract.md section 3 for the published contract governing what each severity tier does to an exit code.
RULE_REGISTRY: Dict[str, RuleSpec] = {
    # Naming grammar (catalog I-09).
    "check.name-nonconformant": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    # Untooled lifecycle status change (catalog I-03).
    "check.status-untooled": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # Staged illegal backlog status transition (catalog I-03, IPD 51xom-fev30).
    "check.staged-illegal-backlog-transition": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # Post-cutover log-format gates (catalog I-03, IPD 28wum-fon85 E-02, spec 45xew-rij49 4.3 "Gate rules change
    # as follows"). Both are commit-scoped and DORMANT until a `meta/<id6>.jsonl` log is in the index:
    # a staged record whose mirrored `status` differs from its replayed log state (drift), and a
    # staged log change that violates the append rules, including the OQ-30 terminal-log rules
    # (untooled). The second carries the SAME id the `meta-log-append-gate` hook reports, because both
    # read one predicate (`hooks.meta_log_append_gate.staged_log_messages`).
    "check.meta-mirror-drift": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    "check.meta-log-append": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # Setid SEMANTICS (catalog I-16, spec `53kus-woy60` N5): a setid used within ONE type with two
    # different descriptives. NOT I-09, which is filename-grammar conformance: I-09 governs a name's
    # SHAPE, while this rule governs whether one token may be REUSED, which the grammar is silent on.
    # Repointed here (spec `32fex-teh78` Section 4 held the code at I-09 deliberately until the rule was
    # re-scoped). Its two id6 neighbours below stay on I-09 on purpose: the identity-slot rule
    # genuinely does concern the filename slot.
    "check.setid-collision": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-16"
    ),
    # Setid SHAPE / LENGTH (catalog I-17, spec `53kus-woy60` N8), setidlen `90noc-joc23` E-03. A NEW invariant
    # rather than a widened I-16, and the distinction is the reason this pair is not registered under
    # its neighbour above: I-16 asserts setid SEMANTICS ("a shared cross-type topic label, not a
    # unique identity"), and a 30-character setid violates nothing that sentence says. Nor is this
    # I-09: that governs whether a FILENAME matches its type's grammar, and both naming regexes leave
    # the setid group unbounded (`artifact_naming.py` `parse_clustered`, `_UNIFORM_RE`) precisely so
    # length can be a POLICY with tiers and a cutover instead of a binary grammar refusal. The catalog
    # spec `32fex-teh78` was amended with I-17 in the same change, which is the precedent `42zuv-wuv57` set when
    # it repointed `check.setid-collision` in the commit that re-scoped it.
    #
    # TWO TIERS, NOT ONE, because the thresholds mean different things: over `warn_length` (14) is a
    # legibility preference and must not fail a tree that already holds 36 such setids, while over
    # `max_length` (24) is a refusal. Both are DETERMINISTIC (a string length and a date comparison,
    # no heuristic). Thresholds and the cutover come from `config.get_setid_policy`, never from a
    # constant in this module.
    "check.setid-length-warn": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-17"
    ),
    # lifepol `73gon-zom99` E-04 (spec `96neb-muh63` 6.1, Criterion 9): a malformed
    # `lifecycle_automation_policy` makes every setter refuse with `config-error`, so `aw check`
    # surfaces the cause once per sweep rather than leaving it to be discovered transition by transition.
    "check.lifecycle-policy-config-invalid": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # lifepol `73gon-zom99` E-04: a WARNED Blocks-Release transition (->parked, priority demotion) that
    # the lifecycle policy closes (C-6 policy half) is refused with this id.
    "check.lifecycle-policy-closed": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.setid-length-error": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-17"
    ),
    # artifact-ids 70xom-bav38 E-02 (spec 76yeh-wib20 R2.1-R2.6, AC-4): post-cutover mnemonic setid rule
    # keyed on `cutovers.mnemonic_setid` (fails open when unstamped). Checks letter-first mnemonic
    # syntax and forbids artifact IDs in `<setid>` without double-reporting pure length violations
    # owned by `check.setid-length-warn`/`check.setid-length-error`.
    "check.setid-mnemonic": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-16"
    ),
    # Filename identity-slot / id6 uniqueness (catalog I-09 family).
    "check.id6-collision": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    "check.id6-identity-slot": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    # lifecycledup 28kuz-vuy67 (backlog 67xev-kus36): one artifact identity present at more than one
    # lifecycle location across plans, specs, backlog, or prompts. Pure reader keys on both
    # the declared `- Id:` and the filename stem (the latter seeing the no-declared-Id population
    # covering 19 of 38 specs and 17 of 17 prompts).
    # Registered `error` because a multi-lifecycle placement is a real lifecycle contradiction
    # that fails the gate; `warning` fails the gate identically (artifact_core.drift_exit_code
    # exempts only `info`) while additionally entangling tests/test_work_gate_severity.py.
    # Invariant is `""`: the invariant catalog in spec 32fex-teh78 has no invariant covering artifact
    # placement (I-09 is filename grammar and I-16 is setid semantics), and inventing one is out
    # of scope. The rule id avoids the substrings `graduation` and `duplicate`.
    "check.lifecycle-placement-conflict": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # Release-gate preservation (catalog I-07).
    "check.blocking-item-closed-without-gate": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # Release-gate preservation advisory (catalog I-07; IPD 90baz-kat76 E-02).
    # Reports historical done+gated backlog items closed before the cutover date whose gates
    # were not preserved or satisfied (the grandfathered residue the at-rest arm skips).
    #
    # `info` SEVERITY IS LOAD-BEARING AND `warning` WOULD NOT WORK: `artifact_core.drift_exit_code`
    # returns 1 for ANY finding whose severity is not `info` ("an `info`-severity finding is ADVISORY
    # ... and does NOT fail the gate; only error/warning-class findings drive the nonzero exit").
    # Registering this at `warning` would turn `aw check` and CI red on the whole historical
    # population, which is the precise outcome the advisory exists to avoid. Follows the precedent
    # of `check.collisions-not-checked`, choosing `info` over a flag or error.
    #
    # Constructing each drift with `severity="info"` at emission (or via `enrich_drift`) is also
    # required because `drift_exit_code` reads `getattr(d, "severity", "") != "info"` directly on
    # the raw drift returned by `check_release_gates` before display enrichment (PR-001).
    "check.blocking-close-grandfathered": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.from-backlog-gate-mismatch": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.blocks-release-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.release-sentinel-absent": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.release-sentinel-ambiguous": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.from-backlog-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # fbcardinal Order 01 (88raj-fiy50) / multifrombk Order 01 (34yew-cit60): From-Backlog value is
    # neither an absent sentinel nor a valid single/comma-separated list of unique artifact IDs.
    # Same severity (`error`), same assurance class, and the SAME invariant I-07 as its dangling sibling,
    # because a malformed value the gate cannot read breaks the same gate-preservation invariant.
    "check.from-backlog-malformed": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # retorphan `99xak-miq88` E-03 (backlog `93cak-vah64`): a post-cutover superseded plan that
    # carried `blocks_release` without `from_backlog` and has no live or executed successor (via
    # `supersedes` or `split_from`) preserving the matching release gate. Same severity (`error`),
    # repository assurance, and invariant I-07 as its release-gate family siblings.
    "check.superseded-plan-release-gate-dropped": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # detrun Order 22qur-peh16 (spec 76hik-sih74): the SPEC-side twin of `check.from-backlog-dangling` above - a
    # plan/spec whose `From-Spec:` id6 resolves to no spec. Same severity (`error`), same assurance
    # class, and the SAME invariant I-07 as its backlog twin, because a spec is an equally valid
    # release-gate handoff carrier (AGENTS.md), so a broken `From-Spec` breaks the same gate-preservation
    # invariant a broken `From-Backlog` does. Deterministic: a literal id6 set membership test against
    # `specs._existing_spec_ids`, no inference.
    "check.from-spec-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # IPD 29sik-ruh52 (backlog 13fem-tun57): cross-check a spec's acceptance criteria against the coverage of the
    # plan Set implementing it. Advisory by design (info severity), because a token presence check is
    # necessary-not-sufficient: it proves a criterion is NAMED, not that it is genuinely validated.
    # Severity is load-bearing: artifact_core.drift_exit_code exempts ONLY `info`, so `warning` would
    # exit nonzero exactly as `error` does, and registration is not bookkeeping because an unregistered
    # id falls back to _DEFAULT_RULESPEC at `error`. Claims invariant `""` rather than claiming an
    # existing I-* row that does not fit: I-05 governs plan validation at finalize and I-07 governs
    # release-gate preservation. The rule id avoids the substrings `graduation` and `duplicate`.
    "check.spec-criteria-uncovered": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 47giw-gos49 (backlog 40jig-vit57): advisory detection of spec line-anchor citations whose cited offset
    # resolves to a different heading than the citing prose implies or lands in an invalid position.
    # Advisory by design (`info` severity), for two independent reasons:
    # 1. `artifact_core.drift_exit_code` exempts ONLY `info`, so `warning` would exit nonzero exactly
    #    as `error` does and would turn 28 pre-existing stale anchors into an immediate red check on an
    #    unswept tree;
    # 2. The rule's verdict is NECESSARY-NOT-SUFFICIENT, because an offset resolving to a different
    #    heading than the citing prose implies is strong evidence of rot and not proof of it (a
    #    citation may legitimately name a section while pointing at a line inside a neighbouring one).
    # Claims invariant `""` rather than borrowing an existing `I-*` row: no catalog invariant in spec
    # `32fex-teh78` governs citation freshness, and inventing one is out of scope.
    "check.spec-anchor-stale": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 69mur-cin48 (backlog 42xuv-tuy32): advisory opt-in report of Python comment and docstring citations
    # pointing past end of file, at a blank line, or at a punctuation-only line.
    # Advisory by design (`info` severity) because it is a heuristic over prose, and spec
    # `ipd-structure-and-linting` Section 10.2 records that "a gate that false-positives trains
    # authors to bypass it" (OQ-01).
    # Claims invariant `""` matching `check.spec-anchor-stale`: no catalog invariant governs
    # citation freshness, and inventing one is out of scope.
    "check.source-offset-stale": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 79rov-coh11 (Set revsteps2 Order 01, spec 34var-nim29 Section 11.2 / MD-10): advisory
    # existence check for durable code, heading, quoted-text, and record citations in Markdown
    # technical artifacts (`aw check citations [PATH...]`).
    # Strictly `info` severity (never `warning`) because `artifact_core.drift_exit_code` and
    # `cli._run_check` treat `warning` as exit 1, and MD-10 requires that citation problems
    # never block a plan.
    "check.citation-unresolved": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 40qad-ked18 (backlog 11kiv-koz61), amended by IPD 42tuz-wuf50: advisory pending-scoped nudge flagging a
    # pending plan whose front-matter bullets cite a resolvable spec id6 while carrying neither a valid
    # `- From-Spec:` link, an explicit "no spec source" sentinel (`none` or `-`), nor an edit of that
    # spec in its `- Scope-Paths:`.
    # Advisory by design (`info` severity) because citing a spec as a constraint does not necessarily
    # mean graduating from it (OQ-02). Scoped to `pending/` so terminal plans (executed/superseded)
    # are never examined, while the nudge remains visible on `aw check plans` throughout authoring.
    # Claims invariant `""` matching `check.spec-criteria-uncovered`.
    "check.plan-spec-link-missing": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 97wuv-qoh60 (backlog 12hor-boh54): advisory check comparing each clustered plan's filename date
    # against its own `- Date:` metadata.
    #
    # WHY `info` AND NOT `warning`: `docs/cli-output-contract.md` Section 3.2 (Severity Tier
    # Contract and Gate Semantics) states that `warning` fails the exit-code gate exactly as an
    # `error` does, and that `info` is the ONLY severity tier that does not contribute to exit 1.
    # The violating population is measured empty, so a gating rule would fail CI on an unrelated
    # future change before any true positive was evaluated. `info` ships the rule as an advisory
    # tripwire without changing any exit code today.
    #
    # Invariant is `""`: no catalog invariant in spec `32fex-teh78` covers agreement between a filename
    # date and its own front-matter `- Date:` (I-09 is filename grammar shape; I-16/I-17 are setid
    # semantics and length), and inventing one is out of scope (precedent: `check.lifecycle-placement-conflict`).
    "check.plan-date-filename-mismatch": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # planstale 24pey-dox93 (backlog 64dug-gaz91): a pending plan whose literal Scope-Paths entry under
    # .aw/records/ no longer exists at its declared path. Pure predicate reports three classifications:
    # moved-terminal (artifact moved to a retired status/path), moved (artifact moved to a non-retired
    # path), and vanished (artifact cannot be found). Registered `error` because a stale target makes
    # the plan unexecutable as written for moved-terminal and vanished, and because the registered
    # tier is the fail-closed default if an unclassified finding ever escapes the evaluator.
    # Evaluator check_scope_path_target_stale stamps `info` for plain `moved` (IPD 86qoc-red37, backlog
    # 78rex-pav21), so the severity split matches the runner's action split (moved-terminal and vanished
    # stop the work and stay `error`, while plain `moved` does not stop the work and is `info`),
    # while the reporting split deliberately does not.
    #
    # WHY `info` AND NOT `warning`: `artifact_core.drift_exit_code` exempts ONLY `info` (measured:
    # ['error'] -> 1, ['warning'] -> 1, ['info'] -> 0, [''] -> 1, [] -> 0), so `warning` fails the gate
    # identically to `error` and would still exit 1 on runnable plans. The same reasoning made every
    # advisory nudge in this registry `info` (for example `check.ipd-draft-ready-to-review`): `info`
    # is the ONLY non-failing severity, so any other tier would exit 1 on a tree that is not broken.
    #
    # Invariant is `""`: no catalog invariant in spec 32fex-teh78 covers scope-target freshness, and
    # inventing one is out of scope.
    #
    # THE RULE REPORTS ALL THREE CLASSIFICATIONS, including plain `moved`, and its detail must name
    # the classification: the check's job is "this declared path is wrong, fix it", which is true of
    # all three, while the runner refuses only moved-terminal and vanished (F-8). Do not harmonize the
    # check down to the runner's subset. A plain `moved` finding is still REPORTED and still worth
    # fixing, it just does not set an exit code.
    "check.scope-path-target-stale": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 96ves-yur18 (backlog 87sas-tij30): a spec citing a `tests/test_*.py` path that does not exist on disk.
    # Scoped to SPECS (contract claims a reader relies on) and specifically to the normative body: the
    # plans tree and the `## Workflow history` section of a spec are deliberately excluded because
    # executed plans and dated history notes are historical records whose citations were true when
    # written, and rewriting history is forbidden by AGENTS.md.
    # Severity is `error` because review F-11 measured the body-scoped specs tree as clean after E-04.
    "check.test-citation-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 29gud-xik14 (backlog 53guh-cic86): a shipped non-test source file citing a `tests/test_*.py` path that
    # does not exist on disk. Scoped to shipped non-test source (`agent_workflows/`, `tools/`).
    # Severity is `info` (advisory) because the measured live baseline would start the rule red, which
    # the backlog item explicitly sequences after cleanup; `artifact_core.drift_exit_code` ignores `info`
    # so no caller's exit contract changes. Promotion to `error` is a one-line change once the live count
    # reaches zero.
    "check.source-test-citation-dangling": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # setidhard Order 39rez-moq17 (spec 77sin-div76 G3/G5): the FORWARD half of the graduation link - a source
    # (backlog item or spec) whose `- Graduated-To:` names a plan Set that does not exist. Same severity
    # (`error`), same assurance class, and the SAME invariant I-07 as its `From-Backlog` back-link twin
    # above, for the reason the `From-Spec` twin claims it too: a graduation link is the carrier of a
    # release-gate handoff, so a link pointing at nothing breaks the same gate-preservation invariant in
    # whichever direction it points. Deterministic: a literal setid set-membership test against the
    # setids declared by real plans, no inference.
    "check.graduated-to-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # The SHAPE defect, registered separately from the RESOLUTION defect on purpose: a token that is not
    # a valid setid at all is a typo, and reporting it as "does not resolve to a plan Set" would send a
    # reader hunting for a Set that was never named. Same severity as its dangling sibling: both make the
    # link unusable as a handoff carrier.
    "check.graduated-to-malformed": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # The same setid listed twice in one multi-valued field. `warning`, NOT `error`, and the difference
    # from its two siblings is deliberate: a repeated entry is redundant rather than broken (every entry
    # still resolves, so the handoff it carries is intact), so it should be visible without blocking a
    # commit. The reader does not silently dedupe, which is what leaves this reportable at all.
    #
    # NAMED `-repeated`, NOT `-duplicate`, AND THE NAME IS LOAD-BEARING. The sibling `graduate` Set's
    # read-only pre-graduation view ships a structural PROHIBITION asserting that no rule id containing
    # `graduation` or `duplicate` is ever registered
    # (`tests/test_check_engine_spec_criteria.py::CheckEngineSpecCriteriaTests::test_rule_id_contains_neither_graduation_nor_duplicate`),
    # because its own OQ-01 ruled that a source carrying several artifacts is
    # LEGITIMATE decomposition and a rule counting them would flag correct work on every run. That
    # prohibition is about artifact CLUSTERING per source and is correct; its keyword match is simply
    # broader than its subject, and this rule is about a repeated token WITHIN ONE FIELD, which is
    # unambiguously an author error. Renaming here was the cheap correct fix: weakening another plan's
    # shipped guard to admit an unrelated rule would have traded a real invariant for a word.
    "check.graduated-to-repeated": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    "check.orphaned-live-blocker": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_HEURISTIC, "I-07"
    ),
    # 72tew-sox53 E-03: advisory for graduated backlog items whose carriers are all terminal.
    "check.graduated-item-closable": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # nobugship 11cij-qiv81 E-02 / gatekinds 43sig-guc84: a LIVE item in the repository's gating set (default
    # `bug`) carrying NO `- Blocks-Release:`. The enforcement half of the maintainer's standing rule
    # "we don't ship known bugs", written down by sibling plan `18qov-pac72` in AGENTS.md ("Every live bug
    # gates the next release") and defaulted at creation by sibling `46qeb-guw92`. This rule is what makes
    # the policy self-maintaining: documentation and a creation default both leave the HAND-AUTHORED
    # route open, which is measurably how the violations accumulated unnoticed.
    #
    # `error`, matching its four I-07 siblings above, NOT a staged `warning` with a promise to tighten
    # later: a rule left permanently at `warning` is a recorded failure mode in this repository
    # (`77fuj-dij49` E-05). Behaviorally `warning` would fail an exit code anyway
    # (`artifact_core.drift_exit_code` exempts only `info`), so the distinction would buy nothing but
    # a weaker stated contract.
    #
    # I-07 IS THE RIGHT HOME AND THE FIT WAS VERIFIED, NOT ASSUMED: read at
    # `.aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md` Section 3 ("Invariant catalog"),
    # I-07 is "Release-gate preservation", assurance class "Repository invariant", and its control
    # column already names `evaluate_blocking_close` plus `check.blocking-item-closed-without-gate`,
    # `check.from-backlog-gate-mismatch` and `check.orphaned-live-blocker`.
    #
    # ONE HONEST TENSION, RECORDED RATHER THAN PAPERED OVER: I-07's catalog TEXT is phrased for the
    # CLOSE direction ("may close `done` only if the gate is provably preserved..."), while THIS rule
    # governs the OPEN direction (a live item must CARRY a gate). It is the same invariant's other
    # half and I-07 is still the correct home - a rule about whether a release gate exists to be
    # preserved belongs with the rules about preserving it - but a future reader comparing this
    # registration against the catalog wording would otherwise see a mismatch and re-litigate it.
    # Widening the catalog wording is a SPEC edit outside this plan's `- Scope-Paths:`, so it is
    # PROPOSED (see the plan's spec-sync section) and deliberately not performed here.
    #
    # Deterministic: checks `work_kind`, `status`, `blocks_release`, and release-exemption fields
    # read through `artifact_meta` (`_meta_records_with_fields`), plus a literal carrier lookup via
    # `_from_backlog_carrier_index`. No inference.
    "check.live-bug-ungated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # qpipe Order 03 (29mem-vag24) E-01 (spec 96kuv-bif43 R-11): plan-side twin of
    # `check.live-bug-ungated`. Flags any pending plan whose `work_kind` is in
    # `config.release_gate_work_kinds` and which carries neither `blocks_release` nor a
    # valid typed release exemption. Deterministic: reads plan metadata through
    # `artifact_meta` (`_meta_records_with_fields`) and checks literal config membership.
    "check.live-plan-bug-ungated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # revgate Order 01 (57mir-sis78) E-06: a `.review.md` whose `Subject-Id:` resolves to no artifact of
    # its declared `Subject-Type:` (revsweep `63dan-juy45` made that resolution type-directed; it was
    # plans-only before). Same
    # SHAPE as the `*-dangling` rules above (an unresolvable cross-tree reference), but deliberately
    # `warning`, NOT `error` like its neighbours: a review left behind by a superseded or deleted
    # subject is UNTIDY, not dangerous, and nothing downstream reads it, so it must not block a commit
    # or set an exit code. The in-tree precedent for an advisory rule in this family is
    # `check.orphaned-live-blocker` directly above. It IS deterministic (a literal id6 set lookup,
    # no inference), hence DET_DETERMINISTIC rather than DET_HEURISTIC.
    "check.review-dangling": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # rulingcarrier 35xes-xeh76 E-03: a Gate-Kind: decision ref that names no heading in DECISIONS.md.
    # Structural twin of `check.review-dangling` (an unresolvable cross-tree reference, swept whole-tree,
    # registered `warning`), and follows its precedent: warning severity buys that NO LIFECYCLE GATE
    # consumes the finding; info was rejected because artifact_core.drift_exit_code exempts only info
    # and the corpus has no grandfathered population. Deterministic: literal heading id set membership.
    # Suppressed entirely when DECISIONS.md is absent so it never false-positives in managed target repos.
    "check.decision-ref-dangling": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # gateresolve 43qoz-poy43 E-02: a Gate-Kind: artifact or todo ref that resolves to neither an in-repo path
    # nor an id6 in the artifact inventory. Registered `error` with invariant I-07, matching the shipped
    # `check.from-backlog-dangling` and `check.from-spec-dangling` dangling-family tier (an unresolvable
    # identity reference).
    # ASYMMETRY WITH CLOSEST SIBLING `check.decision-ref-dangling` (registered `warning`): acceptable
    # because the decision rule resolves against a repo-local markdown log (DECISIONS.md) that may be
    # legitimately incomplete and was deliberately tiered as its `check.review-dangling` twin ("UNTIDY,
    # not dangerous"), whereas an id6 or path ref resolves against the artifact inventory that IS the
    # repository's identity authority, the same authority `check.from-backlog-dangling` (`error`)
    # resolves against. A dangling gate reference naming nothing is dangerous because it is the stated
    # authority for an artifact being `blocked`. Deterministic: literal path and index membership.
    "check.gate-ref-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # gateresolve 43qoz-poy43 E-03: a Gate-Ref whose target resolves in the artifact inventory but whose
    # attention_contract.class_of is `done` or `parked`. Registered `warning` with invariant I-07.
    # Severity rationale: a discharged gate indicates a record needing human disposition (unblock, repoint,
    # or close) rather than a malformed record; warning still drives a nonzero check exit because
    # artifact_core.drift_exit_code exempts only info; error was rejected because it would turn the sweep
    # red on three records this plan deliberately does not edit, converting a detector into a forced edit
    # of a release-gated item. Deterministic: attention_contract.class_of mapping over inventoried status.
    "check.gate-ref-discharged": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # revsweep 27xuw-yag50 E-04: a spec CURRENTLY at `- Status: reviewed` with no conforming review record
    # naming it. `error`, NOT the advisory severity its `check.review-dangling` neighbour directly
    # above carries, and the difference is deliberate rather than inherited: a stale review is untidy
    # leftover data nothing downstream reads, whereas a spec claiming `reviewed` with no review is a
    # FALSE LIFECYCLE CLAIM on the artifact that AUTHORIZES plans, which is exactly what invariant
    # I-03 (lifecycle-status authority) exists to police. Registration is not bookkeeping: an
    # unregistered id falls back to `_DEFAULT_RULESPEC` with an EMPTY invariant, so omitting this entry
    # would silently drop the I-03 trace. Deterministic: a literal `- Status:` token test plus the
    # shared `review_findings.review_attestation_missing` predicate (presence + declared type +
    # parseability of a record). No inference.
    "check.spec-review-unattested": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # revgate Order 02 (12qof-dog93) E-01: an unfixed finding at or above the configured severity
    # threshold that was never escalated into a `Blocking: yes` open question. UNLIKE
    # `check.review-dangling` above (advisory, an untidy leftover), this one is an `error`: an unfixed
    # High/Blocker that gates nothing is the exact hole this Set exists to close, so it must set an
    # exit code. Deterministic: a closed-vocabulary severity compared against a configured threshold
    # via the ONE shared `review_findings.is_gating` predicate, plus a literal finding-id lookup in the
    # plan's parsed open questions. No inference, hence DET_DETERMINISTIC.
    #
    # Invariant: `""`. Deliberate, with a reason rather than an omission. The Phase-0 catalog (spec
    # 32fex-teh78) invariants used above cover naming (I-09), lifecycle-status authority (I-03), release
    # gates (I-07), declared scope (I-01), dependency statements (I-08), and authoring nudges (I-12).
    # None of them is about REVIEW findings: the review tier did not exist as machine-readable data
    # until 57mir-sis78, so the catalog has no invariant for it yet. Claiming a neighbouring id would be a
    # false trace. `check.priority-invalid` above sets the precedent for a legitimately uncatalogued
    # rule id.
    "check.review-finding-unescalated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # revgate Order 04 (68sif-zek41) E-07: a self-resolved review decision marked IRREVERSIBLE that was
    # never surfaced (no `Blocking: yes` open question, no note that the maintainer was told), or a
    # decision row with no `Reversible` judgement at all.
    #
    # `warning`, NOT `error`, and the difference from its Order 02 sibling directly above is
    # deliberate rather than an oversight. The preventive control already exists in the workflow (a
    # reviewer must escalate an irreversible decision at DECISION time), so this rule is the BACKSTOP
    # for someone who skipped it. Blocking here would be a third overlapping enforcement path
    # alongside Order 02's escalation gate and Order 03's dependency cascade, which
    # GUIDING_PRINCIPLES 6 warns against ("fix by default invites gold-plating"). The plan's OQ-01
    # resolved this as report-only on exactly that evidence. Registration is NOT bookkeeping: an
    # unregistered id falls back to `_DEFAULT_RULESPEC`, which is `error` with an EMPTY invariant, so
    # omitting this entry would silently contradict the report-only posture. In-tree advisory
    # precedents: `check.orphaned-live-blocker` and `check.review-dangling`.
    #
    # DO NOT READ `warning` AS "cannot fail anything" (measured, not assumed):
    # `artifact_core.drift_exit_code` exempts only `info`, so a `warning` DOES drive a nonzero
    # findings exit. The distinction this severity buys is that it adds no LIFECYCLE gate (no `aw ipd
    # lint` checkpoint, no begin/finalize refusal, no dependency block), unlike its `error` sibling
    # which Order 02 wired into two lint checkpoints. `info` is the severity that cannot affect an
    # exit code; this is deliberately not `info`, because an unescalated irreversible decision is a
    # real obligation, not a nudge.
    #
    # Deterministic: a closed-vocabulary `Reversible` classification (shared with `aw show
    # review-decisions` via `reviews.classify_reversible`) plus a literal `Blocking: yes` lookup in the
    # plan's parsed open questions. No inference, hence DET_DETERMINISTIC.
    #
    # Invariant `""`, deliberate and for the same reason the Order 02 rule states: the Phase-0 catalog
    # (spec 32fex-teh78) covers naming (I-09), lifecycle-status authority (I-03), release gates (I-07),
    # declared scope (I-01), dependency statements (I-08), and authoring nudges (I-12). None is about
    # REVIEW-TIME DECISIONS, which did not exist as machine-readable data until this Set. Claiming a
    # neighbouring id would be a false trace.
    "check.review-decision-unescalated": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # Cross-IPD dependency statements (catalog I-08).
    "check.ipd-dependency-malformed": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-dangling": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-ambiguous": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-cycle": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-unresolved": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    # revgate Order 03 (98det-qay16) E-03: an `executed:<id6>` edge whose target RESOLVES FINE but carries
    # recorded unresolved gating findings, so it must not satisfy the edge.
    #
    # WHY A NEW ID RATHER THAN REUSING ONE. Reuse was evaluated and REJECTED on evidence. `_resolve_edge`
    # returns exactly three verdicts - `ok`, `dangling`, `ambiguous` - and all three are about IDENTITY
    # resolution: `dangling` means NO artifact has that id6, `ambiguous` means SEVERAL do. Reporting a
    # findings-blocked target (whose id6 resolves to exactly one artifact) as either would be a FALSE
    # statement about identity and would corrupt both rules' meaning for every other consumer. This
    # condition is about target QUALITY, which the existing vocabulary has no verdict for.
    #
    # Catalog invariant I-08 IS claimed here, unlike the Order 02 rule: this is a statement about a
    # cross-IPD DEPENDENCY edge's satisfaction, which is exactly what I-08 covers; only the input
    # (review findings) is new. Severity mirrors the rest of the family (`error`), and the evaluator
    # keeps the same phase split, so a pre-cutover corpus is not mass-failed.
    "check.ipd-dependency-findings-blocked": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-retired-target": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-missing-dependency-statement": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    # Federated cross-IPD dependency rules (Set awfed Order 03, 88nir-mam44; D1, D4, D5, D8(b), D9).
    "check.ipd-dependency-undeclared-peer": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-peer-unavailable": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-ambiguous-peer": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.ipd-dependency-self-qualified": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08"
    ),
    "check.federation-invalid-config": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.federation-unsupported-backend": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # Recognized-but-optional Priority enum on a plan's own metadata (xprio 11het-haw85). An out-of-vocab
    # `- Priority:` value is an error; an absent Priority is silent (optional). The shared vocab is
    # backlog.PRIORITIES (not forked). This is a plain metadata-enum check (precedent: backlog's own
    # priority-invalid guard), NOT a cross-tree dangling/reference check.
    "check.priority-invalid": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # planprio 17mox-xoc89 E-04: Priority required at the ready-to-execute gate.
    # Staged severity is warning (which drives a nonzero exit per drift_exit_code), end state error.
    # Invariant is "" because no catalog invariant (I-01..I-16) covers triage metadata.
    "check.ipd-priority-required": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # Recognized-but-optional Work-Kind enum on a plan's own metadata (wkindname 78dur-sej19). Same class
    # as its Priority sibling above: an out-of-vocab `- Work-Kind:` value is an error; an ABSENT
    # Work-Kind is silent (optional), which is what keeps the existing corpus from being mass-failed.
    # The shared vocab is backlog.KINDS (not forked). NOTE this rule covers PLANS (and specs report
    # through `spec.work-kind-invalid` in validate_spec); BACKLOG keeps its own pre-existing
    # `backlog.kind-invalid` contract-drift path, where the field is REQUIRED. Two mechanisms by
    # design; nothing routes backlog through this registry.
    "check.work-kind-invalid": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # planprio 17mox-xoc89 E-04: Work-Kind required at the ready-to-execute gate.
    # Staged severity is warning (which drives a nonzero exit per drift_exit_code), end state error.
    # Invariant is "" because no catalog invariant (I-01..I-16) covers triage metadata.
    "check.ipd-work-kind-required": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # Authoring-lifecycle nudge (catalog I-12): a finished draft should advance to to-review. This
    # is GUIDANCE and only detectable (placeholder-free draft), so info-severity + heuristic.
    "check.ipd-draft-ready-to-review": RuleSpec(
        "info", ASSURANCE_GUIDANCE, DET_HEURISTIC, "I-12"
    ),
    "check.ipd-review-may-be-stale": RuleSpec(
        "info", ASSURANCE_GUIDANCE, DET_DETERMINISTIC, ""
    ),
    # lintreach Order 01 (`54vor-paz95`) E-02: the UMBRELLA code under which the whole `IPD-*` lint family
    # becomes reachable from the repo-wide sweep. Before this, `check_engine` called `ipd_lint.parse`
    # in three places but NEVER `lint_file`, so every `IPD-*` diagnostic was invisible to `aw check`
    # and to CI: a defect `aw ipd lint` REFUSES could be committed and would sit in the tree until
    # someone linted that exact file or tried to execute it.
    #
    # ONE UMBRELLA CODE, NOT ONE PER `IPD-*` DIAGNOSTIC, and the reason is OWNERSHIP rather than taste
    # (plan OQ-01, resolved). The `IPD-*` family is large, is owned and versioned by
    # `ipd_lint`/`ipd_schema`, and GROWS whenever a lint rule is added. Registering each code here
    # would mean every new lint rule needs a second registration in a different module, and a missed
    # one would fall through to `_DEFAULT_RULESPEC` and emit a code carrying NO severity contract. The
    # underlying `IPD-*` code and message travel in the finding's DETAIL, and the `recovery` command is
    # the per-file verb that prints all of them, so nothing an operator needs is lost.
    #
    # `info`, AND THAT IS A MEASUREMENT, NOT THE PLAN'S LITERAL WORD (DECISION 02-54vor-paz95-D1). The plan
    # says "advisory" and spells it `warning`, while its own F-14 records that `warning` DOES drive a
    # nonzero findings exit, and its V-02 requires the severity be proven by MEASURING the exit code
    # rather than by choosing a word. Driving `artifact_core.drift_exit_code` directly: `error` -> 1,
    # `warning` -> 1, `info` -> 0, empty -> 1. So `info` is the UNIQUE severity that is advisory in
    # BEHAVIOR, and `warning` would have satisfied the spelling while failing the requirement.
    #
    # WHY ADVISORY AT ALL, since the corpus is clean at `author` today (0 diagnostics across 702 plans,
    # measured at HEAD `cd2e6adb`) and a clean corpus would tolerate `error`. Because clean is NOT a
    # STABLE property, which the plan's OQ-04 states and leaves OPEN for the maintainer: `IPD-Q501`
    # fires on any plan with an unanswered `Blocking: yes` question, and this repository deliberately
    # produces those, so the count returns to nonzero every time a reviewer correctly escalates and the
    # maintainer has not yet answered. Review measured exactly that state (16 findings across 10
    # plans). A blocking tree-wide rule therefore makes EVERY agent's commit depend on maintainer
    # answer latency, which is the outcome `ipd_lint.check_open_questions` records the maintainer
    # REJECTING on 2026-09-08: the wider rule "would have forced an agent to edit other agents'
    # in-flight plans to get its own commit through". Promotion is OQ-04's to decide, and is a
    # one-token change to this entry.
    #
    # I-05 ("IPD finalize requires validation"), whose catalog control column already names
    # `aw ipd lint` conformance as the structural gate: the codes this rule carries are exactly that
    # structural/state family. NOT I-03 (lifecycle-status authority, which `check.status-untooled` and
    # `check.lifecycle-transition-invalid` own) and NOT I-09 (filename grammar).
    #
    # Deterministic: it is the SAME `ipd_lint.lint_file` call the per-file verb makes, with no rule
    # re-implemented and no inference.
    "check.ipd-lint-diagnostic": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-05"
    ),
    # IPD 33tem-rom28 E-06: a per-type `aw check <type>` does NOT run the cross-tree collision scan, so a
    # clean per-type report must not be read as "collision-clean". This rule SAYS so on exactly those
    # runs. `info` is the whole point: it removes the silence without inventing a failure (a per-type
    # run examining no collisions is correct behavior, not drift), so `drift_exit_code` keeps the run
    # at exit 0. Same I-09 family as the collision rules whose absence it is reporting.
    "check.collisions-not-checked": RuleSpec(
        "info", ASSURANCE_GUIDANCE, DET_DETERMINISTIC, "I-09"
    ),
    # Event-derived lifecycle transition validity (agentadhere Phase 3, IPD 15joj-tuk98 E-01; catalog
    # I-03). A plan whose inline history event stream contains an invalid/out-of-order/unauthorized
    # transition is flagged. Repository-class + deterministic over the (locally forgeable) events.
    "check.lifecycle-transition-invalid": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # Event-derived lifecycle transition coverage companion (IPD 62joq-pay64 E-01, spec 45xew-rij49 Section 4.2b).
    # The lifecycle gate's inputs are DATE-DERIVED, and the UTC history-date ruling (spec 45xew-rij49 4.2b)
    # removes the date variation it depends on, causing groups to be treated as unordered and skipping
    # transitions. A gate that validates nothing is otherwise indistinguishable in output from a gate
    # that found nothing wrong. Advisory only (`info`), so `artifact_core.drift_exit_code` exempts it
    # and cannot fail a gate; removes the silence without inventing a failure.
    "check.lifecycle-transition-unvalidated": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # Declared-file-scope drift (agentadhere Phase 3, IPD 15joj-tuk98 E-02; catalog I-01). A plan with a
    # LIVE begin receipt whose changed paths since the frozen base fall outside its Scope-Paths. LIVE
    # excludes a receipt whose plan is in a terminal lifecycle dir or whose base is unreachable from
    # HEAD (IPD 85rer-biz97; see `_receipt_is_live`). Paths with a non-empty per-path justification
    # recorded in `receipt["scope_justifications"]` are omitted from `check.scope-drift` findings
    # while remaining subject to permanent attestation at `aw ipd finalize`.
    "check.scope-drift": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-01"
    ),
    # Declared-file-scope unauditable advisory (92nox-tiz73, IPD 75vic-kot72 E-04). An in-flight execution
    # whose isolated lane holds work but does not descend from the receipt base. Advisory only (`info`),
    # so `artifact_core.drift_exit_code` exempts it and cannot fail a gate.
    "check.scope-not-audited": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-01"
    ),
    # Pre-push authorization feedback (agentadhere Phase 4, IPD 26xoc-nix32 E-02; catalog I-02). This is
    # an AUTHORITY invariant: a LOCAL pre-push hook can only give feedback, NEVER enforce it (the
    # authoritative boundary is a protected branch / required CI / brokered credential). The
    # assurance class is `authority` precisely to make that honest limit explicit in the finding.
    "check.push-unauthorized": RuleSpec(
        "error", ASSURANCE_AUTHORITY, DET_HEURISTIC, "I-02"
    ),
    # wslayout Order 05 (97hag-wup16), spec 69pev-qin86 Section 6.2, and IPD 75keb-caz16
    # (backlog 19kat-quh92): emitted machine-readable layout document presence and drift checks.
    #
    # Gating on `.aw/system/VERSION` silences repositories where `agent-workflows` was never
    # installed or that use the legacy `.agents/` layout.
    #
    # Because `.aw/system/VERSION` is tracked in git while `.aw/system/layout.json` and
    # `.aw/system/layout.schema.json` are gitignored in `.aw/.gitignore` (spec Section 2.3),
    # fresh clones and isolated git worktrees carry `.aw/system/VERSION` without the emitted
    # layout files. Registering `check.system-layout-missing` at `info` (the only severity
    # exempt from `artifact_core.drift_exit_code`) surfaces the recovery guidance
    # (`run 'aw install' to regenerate the emitted layout document`) without causing
    # `aw check all` or `aw doctor` to exit 1 on fresh clones and worktrees, following the
    # `check.stale-index-missing` precedent.
    #
    # Keeping `check.system-layout-drift` at `warning` preserves the failing exit-1 gate
    # whenever an emitted `.aw/system/layout.json` exists and is unreadable, invalid JSON,
    # missing required schema keys, wrong `schema_version`, or stale relative to
    # `.aw/system/VERSION`.
    "check.system-layout-missing": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.system-layout-drift": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # modelvocab Order 01 (59gar-sov59) E-07: an unrecognized research model facet/key.
    # Registered at `info` severity so `aw research index --check` and `aw check research`
    # report the token as advisory drift without failing the gate (F-6, F-21).
    "unrecognized-model": RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""),
    "check.unrecognized-model": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.research-unrecognized-model": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # durablecapture Order 01 (`77fuj-dij49`) E-04: an IPD records an outstanding obligation (a
    # `## Deferred / out of scope` row, or an `open`/`deferred` question) that names NO durable
    # carrier, so reaching `executed` would delete it from every attention view.
    #
    # `error`, WHICH IS THE END STATE AND NOT THE WHOLE STORY. The maintainer's ruling (OQ-05) is
    # "This is a MUST, not a should", so the registered severity is the fail-closed one. The evaluator
    # DOWNGRADES a pre-cutover plan to `_CARRIER_LEGACY_SEVERITY` (`info`) per plan, and that direction
    # matters: registering the ADVISORY tier here instead would make an unclassified finding
    # non-failing, whereas registering `error` means anything the downgrade does not reach fails toward
    # visible. Registration is not bookkeeping either way: an unregistered id falls through to
    # `_DEFAULT_RULESPEC`, so omitting this entry would silently drop the invariant trace below.
    #
    # WHY THE STAGED TIER IS `info` AND NOT `warning` (measured, not assumed): `drift_exit_code` exempts
    # ONLY `info`, so a `warning` grandfather tier would exit 1 with 106 findings on a clean tree and
    # fail the CI that enforces `aw check plans` fail-closed. `info` is the ONLY non-failing severity,
    # so it is the only tier that can report a grandfathered corpus without turning the tree red.
    #
    # Invariant I-07, claimed deliberately rather than left empty. I-07 is the release/obligation
    # PRESERVATION invariant its `check.blocking-item-closed-without-gate` and `check.from-backlog-*`
    # neighbours claim, and this rule is the same predicate shape (`evaluate_blocking_close`'s three
    # escapes) applied to the same concern: an obligation must survive in a place that is revisited.
    # Deterministic: a typed-field presence test plus a literal id6 lookup in the artifact inventory and
    # a closed-vocabulary status comparison. No prose is read, hence no heuristic.
    "check.ipd-uncarried-obligation": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # carrierwarn Order 01 (`21xoz-nij91`) E-01: an IPD records an outstanding obligation that names
    # a carrier that is FINISHED (executed or done) but not yet verified with Carrier-Evidence.
    #
    # `info`, THE ONLY NON-FAILING SEVERITY (OQ-01, F-5, DECISION 07-77fuj-dij49-D2). `drift_exit_code`
    # exempts ONLY `info`, so `info` is required so `aw check plans` and CI do not go red on a finished
    # owner. The compensating control is the agent verification turn in a run, not CI failure.
    "check.ipd-carrier-finished-unverified": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
    ),
    # carriergate Order 01 (`25tox-bit72`) E-01: a carried open question whose plan declares no dependency
    # edge on that carrier. The population is visible and re-derivable from the shipped tooling rather
    # than by hand-written script, without pre-empting the maintainer's enforcement decision (OQ-01).
    #
    # `info`, AND THIS IS SELECTED BY THE BACKLOG ITEM'S OWN STATED GOAL, NOT AGAINST IT. Backlog 47jut-vin96
    # asks for a tier that will not "turn `aw check` red for authors who did nothing wrong" and concludes
    # `warning`. That conclusion is falsified on evidence: `artifact_core.drift_exit_code` returns 1 for
    # every severity except `info` (error -> 1, warning -> 1, info -> 0; docs/cli-output-contract.md
    # Section 3.2 (Severity Tier Contract and Gate Semantics): "to author a rule that reports
    # diagnostics without ever failing any gate or check, register the rule with severity `info`").
    # A `warning` tier would exit 1 on 19 pending plans and fail CI (which enforces `aw check plans`
    # fail-closed). Precedent: `_CARRIER_LEGACY_SEVERITY` in this same module (`info`, because it is
    # the ONLY non-failing severity).
    #
    # Invariant `""` DELIBERATELY. Do not claim I-07 (release gating / uncarried obligations) or I-08
    # (cross-IPD dependency statements). This rule reports neither a broken gate nor a malformed statement:
    # it reports the ABSENCE of a voluntary linkage between two well-formed fields. Follows
    # `check.review-decision-unescalated` ("Claiming a neighbouring id would be a false trace").
    #
    # Deterministic: a literal `- Status:` / `- Carrier:` match from `ipd_lint.parse` against parsed
    # `Item-Dependencies` edges through `ipd_schema.parse_item_dependencies`. No inference.
    "check.ipd-carrier-ungated": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # findtier Order 02 (`35gic-teh45`) E-04: a record whose declared `- Id:` or `- Set:` is ABSENT from
    # its own filename. This is the EXCEPTION SET that forces `aw find`'s content fallback, and the
    # rule exists so the set is COUNTABLE (and provably not growing) rather than invisible.
    #
    # `warning`, NOT `error`, and the reason is a measured policy constraint rather than caution.
    # Every member on this tree today is grandfathered BY DECISION: eight are pre-id6-grammar names,
    # five of them `executed/` plans whose bodies must not be re-committed (AGENTS.md, enforced by
    # the `ipd-executed-gate` hook), and the rest are pre-cutover specs that `SPEC_ID6_CUTOVER_DATE`
    # above deliberately grandfathers. An `error` would therefore fail the tree for states the
    # maintainer CHOSE, and a future tightening pass must not promote it without first renaming the
    # corpus. The in-tree precedents for exactly this posture are `check.review-dangling` and
    # `check.orphaned-live-blocker`; this rule follows `check.review-dangling` (advisory, whole-tree,
    # deterministic, consumed by no lifecycle gate).
    #
    # DO NOT READ `warning` AS "cannot fail anything": `artifact_core.drift_exit_code` exempts only
    # `info`, so a `warning` does drive a nonzero findings exit. What the severity buys here is that
    # NO error-severity finding is added, so the advisory can never turn an otherwise-green tree red,
    # and that no lifecycle gate (`aw ipd lint`, begin/finalize, dependency resolution) consumes it.
    # It is deliberately not `info` either: an unlocatable-by-name record is a real obligation to
    # watch, not a nudge.
    #
    # I-09, matching the naming-grammar family (`check.name-nonconformant`, `check.id6-collision`,
    # `check.id6-identity-slot`): the finding is about a filename failing to carry the identity that
    # locates it. It SITS BESIDE `check.id6-identity-slot` rather than extending it, and covers the
    # population that rule exempts by construction (a name with no id6 slot at all); see
    # `check_name_identity` for the recorded extend-versus-add decision.
    "check.identity-absent-from-name": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    # idcapture Order 01 (`66vip-yit47`) E-05: a metadata-shaped `- Id: <id6>` line found OUTSIDE a
    # record's METADATA REGION. The companion to bounding the identity readers to that region
    # (`artifact_meta.metadata_region`): bounding STOPS the false claim, and this rule SURFACES the
    # ambiguity instead of swallowing it silently (maintainer ruling 2026-09-05, "fix AND warn").
    #
    # `info`, AND THIS IS A MEASUREMENT RATHER THAN A PREFERENCE. The obvious choice is `warning`,
    # reasoning that the repository must not FAIL its own check for legitimately documenting its own
    # metadata format - and that reasoning is right while the label is wrong, because `warning` fails
    # the gate exactly as `error` does. Verified by driving `artifact_core.drift_exit_code` with each
    # value: `error` -> 1, `warning` -> 1, `info` -> 0, empty -> 1 (`artifact_core.py`, whose
    # docstring states only `info` is advisory). So registering `warning` would make `aw check` exit
    # nonzero on documents whose content is CORRECT, which is the failure mode backlog `68yig-zar56`
    # records as training agents to bypass a gate. The two shipped precedents for this exact
    # detect-and-nudge purpose are `check.ipd-draft-ready-to-review` and
    # `check.ipd-carrier-finished-unverified`, both `info`. Registration is NOT optional bookkeeping
    # either: an unregistered id falls through
    # to `_DEFAULT_RULESPEC` at severity `error`, so omitting this entry would fail the tree.
    #
    # I-09, joining the identity family (`check.id6-collision`, `check.id6-identity-slot`,
    # `check.identity-absent-from-name`): the finding is about WHERE a record's identity is declared.
    # Deterministic: a literal anchored-pattern position test against the region boundary, no prose
    # is interpreted and nothing is inferred.
    #
    # WHAT A FINDING MEANS, since the two cases differ and the rule cannot yet tell them apart: an
    # out-of-region `- Id:` is either a QUOTATION (harmless, and the reason this is advisory) or a
    # MISPLACED DECLARATION (a real defect whose identity no reader will ever see). Promoting the
    # severity would force the second to be fixed but would fail the tree for the first, so that
    # remains a future choice on a rule that by then has a clean corpus, not a change to make here.
    "check.id6-outside-metadata-region": RuleSpec(
        "info", ASSURANCE_GUIDANCE, DET_DETERMINISTIC, "I-09"
    ),
    # Prompts content rules (plan 68cub-siw37; catalog I-09 / I-03).
    "check.prompt-metadata-missing": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    "check.prompt-id-mismatch": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-09"
    ),
    "check.prompt-status-mismatch": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-03"
    ),
    # sevreg Order 01 (95xec-tik61) E-02: lane integration drift rules (attention.lane-stranded and
    # attention.lane-superseded).
    #
    # These values MIRROR what attention.lane_drift_severity already stamps, so registration changes
    # NO exit code today and its whole value is that the severity stops being inherited from
    # _DEFAULT_RULESPEC.
    #
    # The `info` severity on `attention.lane-superseded` is NOT a weakening but the deliberate
    # exemption whose reasoning lives in attention.lane_drift_severity's docstring: a superseded
    # lane's work landed another way, so failing on it asserts a loss that did not happen.
    #
    # Why `info` and not `warning`: artifact_core.drift_exit_code exempts ONLY `info`, so `warning`
    # would have failed the gate identically to `error` and was therefore never the middle option it
    # looks like.
    #
    # The emitter's stamp still wins by construction, because check_engine.enrich_drift computes
    # `drift.severity or spec.severity`, which is why attention.lane_drift_severity remains the
    # authority for a lane and the registry entry is a DECLARATION that matches it rather than a
    # second source of truth.
    #
    # Invariant `""` for both: the invariant catalog in spec 32fex-teh78 has no invariant covering lane
    # integration (I-14 is authorship attribution in a shared worktree, not lane landing), and
    # inventing a catalog row is out of scope.
    "attention.lane-stranded": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "attention.lane-superseded": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 71duq-cev18 E-04: bounded, single-line, control-char-free descriptive fields across specs,
    # releases, and gates (spec attention-registry-and-cross-tree-status Section 8.8, F10).
    #
    # Severity `error` is chosen because violations of Section 8.8 are stable named `--check` failures
    # (F10); `info` would make the rule advisory and non-failing (artifact_core.drift_exit_code exempts
    # ONLY `info`), and `warning` would fail the gate identically while stating a weaker contract.
    # E-01 having already cleaned the two committed spec violations first means `error` costs nothing
    # on a clean checkout, which is the condition that makes a grandfather tier unnecessary here and
    # distinguishes this case from `check.ipd-uncarried-obligation`, which needed one because 106 plans
    # were non-conforming.
    #
    # REGISTRATION IS NOT BOOKKEEPING: an unregistered rule falls through to `_DEFAULT_RULESPEC`, which
    # is already `RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")`, so the observable
    # severity and exit code are identical today. What registration buys is that the severity becomes
    # DECLARED rather than inherited, so a future change to the default cannot silently reclassify this
    # rule. An unregistered rule falls through to the default SILENTLY: nothing reports that its
    # severity was inherited rather than chosen, which is why the choice is written down here.
    #
    # Invariant is `""`: the Phase-0 catalog in spec 32fex-teh78 has no invariant covering output-safety or
    # descriptive field integrity, and inventing one would be a false trace. Precedent: the
    # `check.system-layout-*` entries with their own empty invariants.
    #
    # Deterministic: pure string length and regex control-character predicates against declared fields;
    # no inference, hence DET_DETERMINISTIC. Assurance is ASSURANCE_REPOSITORY.
    "attention.unsafe-field": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # sevreg Order 01 (95xec-tik61) E-03: dangling citation rule in research and plans indices.
    #
    # Registered `info`, because the corpus analysis (F-04) measured that 19 of its 23 distinct
    # dangling ids are documentation placeholders (`aaaaaa`, `bbbbbb`, `ccc333`, `def456`, `a1b2c3`)
    # appearing in IPD test-evidence prose across 70 live findings (65 in plans, 5 in backlog), while
    # research_contract.EXAMPLE_ID6S covers only two examples. The rule's verdict is
    # necessary-not-sufficient and the corpus has never been swept for example ids.
    #
    # GATING CONSEQUENCE: this is an intended gating change. `aw index research --check` currently
    # exits 1 on these findings; registering at `info` (and stamping at the emitter in E-04) changes
    # `aw index research --check` from exit 1 to exit 0.
    #
    # Why `warning` was rejected: artifact_core.drift_exit_code exempts ONLY `info`, so `warning`
    # would leave the gate red while stating a weaker contract, which the registry already records
    # as a failure mode for `warning` on an advisory rule.
    #
    # Invariant is `""`: no catalog invariant in spec 32fex-teh78 covers citation integrity (I-09 is
    # filename grammar).
    "dangling-citation": RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""),
    # sevreg Order 01 (95xec-tik61) E-03: adopted research doc with no declared consumer.
    #
    # Registered `info`, because 17 of the 35 live findings are in `archive/202607/`, representing
    # deep-shelved historical records that predate the metadata convention and will not be retrofitted
    # with a `consumed-by` field.
    #
    # GATING CONSEQUENCE: this is an intended gating change. Together with dangling citations and
    # stale promotion states, registering this rule at `info` allows `aw index research --check` to
    # transition from exit 1 to exit 0 once stamped in E-04.
    #
    # Why `warning` was rejected: artifact_core.drift_exit_code exempts ONLY `info`, so `warning`
    # would leave the gate red while stating a weaker contract, which the registry already records
    # as a failure mode for `warning` on an advisory rule.
    #
    # Invariant is `""`: no catalog invariant in spec 32fex-teh78 covers adopted document consumer
    # declarations.
    "adopted-without-consumer": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # sevreg Order 01 (95xec-tik61) E-03: active/todo research doc whose set is synthesized or cited by executed.
    #
    # Registered `info`, because it names a HOUSEKEEPING state ("promote this doc"), which is an
    # authoring nudge and workflow suggestion across 18 live findings, rather than a contract violation.
    #
    # GATING CONSEQUENCE: this is an intended gating change. Stamping this rule at `info` alongside the
    # other research drift rules allows `aw index research --check` to transition from exit 1 to exit 0
    # once E-04 lands.
    #
    # Why `warning` was rejected: artifact_core.drift_exit_code exempts ONLY `info`, so `warning`
    # would leave the gate red while stating a weaker contract, which the registry already records
    # as a failure mode for `warning` on an advisory rule.
    #
    # Invariant is `""`: no catalog invariant in spec 32fex-teh78 covers research promotion hot-state
    # (I-07 is release-gate preservation).
    "stale-state-to-promote": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # 68muj-xix73 Order 02 (16yad-pih35) E-03: status-versus-tier mismatch in research docs.
    # Registered at `warning` severity because artifact_core.drift_exit_code exempts ONLY `info`,
    # so `warning` fails the gate as required for a drift rule, while `error` would overstate a
    # defect that is a chore (readers key on frontmatter status and no answer is wrong).
    # The nearest precedent is check.system-layout-drift, also `warning`, also a real-but-non-answer-corrupting
    # inconsistency. An unregistered id falls through to `_DEFAULT_RULESPEC` at `error`, so
    # registration here is a deliberate downgrade and not bookkeeping.
    # Invariant is `""`: no catalog invariant in spec 32fex-teh78 covers research layout tiering.
    "status-tier-mismatch": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.status-tier-mismatch": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "check.research-status-tier-mismatch": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "status-versus-tier": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # IPD 58puw-diq85 (backlog 53paq-cez71) E-04: three backlog item validation rules.
    # Registered `error` because each is a contract violation of the backlog item format published in
    # .aw/records/backlog/README.md. `error` is not a free choice dressed as one:
    # artifact_core.drift_exit_code exempts ONLY `info`, so `warning` would fail the exit code identically
    # while stating a weaker contract (77fuj-dij49 E-05). All four are deterministic line-shape checks over
    # the file's own bytes with no inference (ASSURANCE_REPOSITORY, DET_DETERMINISTIC).
    # Invariant is `""`: the catalog in spec 32fex-teh78 has no invariant for record-metadata well-formedness
    # (I-09 is filename grammar, I-03 is lifecycle-status authority, I-07 is release-gate preservation),
    # and inventing one is out of scope.
    # Rule ids avoid the substrings `graduation` and `duplicate` (tests/test_check_engine_spec_criteria.py).
    # Repeated metadata bullet rules cover both backlog items and specs (IPD 58puw-diq85 and 56riz-wih91).
    "backlog.metadata-bullet-repeated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "spec.metadata-bullet-repeated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "backlog.gate-summary-unexpected": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    "backlog.gate-descriptive-unsafe": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # writestd Order 03 (12ruw-yiv58): em and en dashes in authored prose (spec 26suj-qic41 R-07).
    "spec.prose-dash": RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""),
    "backlog.prose-dash": RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""),
    # Repeated frontmatter key rule covers research docs in YAML dialect (Set 10buq-qoz45 / IPD 73wat-zaz36).
    # Registered `error` to match sibling bullet rules (backlog.metadata-bullet-repeated and
    # spec.metadata-bullet-repeated); `error` is not a free choice dressed as one:
    # artifact_core.drift_exit_code exempts ONLY `info`, so `warning` would fail the gate
    # identically while stating a weaker contract. The sibling bullet-dialect rule is registered `error`,
    # so any other tier here would make one defect class gate differently in two trees.
    # Deterministic line-shape check over the file's own bytes with no inference (ASSURANCE_REPOSITORY,
    # DET_DETERMINISTIC). Invariant is `""`: the catalog in spec 32fex-teh78 has no invariant for
    # record-metadata well-formedness (I-09 is filename grammar, I-03 is lifecycle-status authority,
    # I-07 is release-gate preservation), and inventing one is out of scope.
    # Rule id uses `-repeated` and avoids `duplicate`, `graduation`, and `summary-unsafe`.
    "research.frontmatter-key-repeated": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # rescomp Order 01 (33juw-zon88 E-03): orphaned companion directory under research root.
    # Registered `warning` severity (so --check fails on it), repository assurance, deterministic.
    "check.research-companion-orphaned": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # gradcover Order 03 (24fod-sut42 E-06, spec 76hik-sih74 2.5d): review-readiness check over
    # pending orchestrators heading for review/approval (`to-review`, `reviewed`, `approved`,
    # `auto-approved`). Registered `error` severity, repository assurance, deterministic.
    "check.orchestrator-not-review-ready": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # gradcover Order 10 (61faj-cof29 E-04, spec 95mon-hep29 R-13): graduation completeness check over
    # graduated backlog items and implementing specs. Registered error severity, repository
    # assurance, deterministic.
    "check.graduation-incomplete": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # instbugs Order 07 (25buy-sen69 E-04): doctor diagnostic for backticked path references in
    # installed agent docs pointing to nonexistent files. Advisory info severity.
    "doctor.dangling-doc-reference": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # doccleanup Order 01 (95yaz-jec51 E-02): doctor diagnostic for unmodified retired stock
    # scaffold READMEs upgradable via `aw install`. Advisory info severity.
    "doctor.doc-stock-outdated": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # doccleanup Order 01 (95yaz-jec51 E-02): doctor diagnostic for customized or legacy-diverged
    # scaffold READMEs carrying stale links, legacy .agents/ references, or outdated boilerplate.
    # Advisory info severity.
    "doctor.doc-customized-drift": RuleSpec(
        "info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # companion-bugs Order 02 (55gam-fin80 E-02): warning when a companion-mode target repository
    # contains a stray target-local .aw/records directory, file, or symlink.
    "doctor.companion-stray-target-records": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # comploader Order 01 (76hej-wix53 E-03): warning when an installed shell completion drop-in
    # cannot load in an interactive shell because the shell's completion loader is inactive.
    "doctor.completion-loader-inactive": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # instrdiscovery Order 06 (25ceq-cav71 E-01, backlog 40web-nos22 R4/A5): warning when eligible
    # startup instruction files exceed a verified or estimated host byte allowance.
    "doctor.instruction-truncation-risk": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    # instrdiscovery Order 06 (25ceq-cav71 E-01, backlog 40web-nos22 R4/A5): warning when an
    # eligible startup instruction file cannot be read during read-only byte calculation.
    "doctor.instruction-file-unreadable": RuleSpec(
        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
}

# Compatibility alias so callers inspecting `check_engine.RULE_SPECS` see `RULE_REGISTRY`.
RULE_SPECS = RULE_REGISTRY

# Conservative default for an unregistered rule id: treat it as an error-severity, repository-class,
# deterministic finding so a new rule is never SILENTLY unclassified (fail toward visible).
_DEFAULT_RULESPEC = RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")


def rule_spec(rule_id: str) -> RuleSpec:
    """Return the registered RuleSpec for a rule id, or the conservative default."""
    return RULE_REGISTRY.get(rule_id, _DEFAULT_RULESPEC)


def enrich_drift(
    drift: _core.Drift,
    *,
    observed: str = "",
    required: str = "",
    recovery: str = "",
) -> _core.Drift:
    """Stamp the versioned policy metadata (severity/assurance/determinism) onto a Drift.

    Looks up the rule id in RULE_REGISTRY (conservative default for an unknown rule), and fills the
    optional observed/required/recovery fields when the caller supplies them. Preserves the original
    location/rule/detail exactly. Idempotent-safe: re-enriching overwrites only the metadata fields.
    """
    spec = rule_spec(drift.rule)
    return drift._replace(
        observed=observed or drift.observed,
        required=required or drift.required,
        recovery=recovery or drift.recovery,
        assurance=drift.assurance or spec.assurance,
        determinism=drift.determinism or spec.determinism,
        severity=drift.severity or spec.severity,
    )


def finding_dict(
    drift: _core.Drift, repo_root: Optional[Path] = None
) -> Dict[str, object]:
    """Serialize a (possibly enriched) Drift into the full documented, JSON-safe finding shape.

    This is the machine-readable finding record the versioned policy engine emits (agentadhere
    Phase 1): a stable rule id, severity, assurance class, observed-vs-required, the exact recovery
    command, and the determinism tag, under a `schema_version`. Un-enriched fields are filled from
    the registry here so a raw Drift still serializes to the full shape.
    """
    spec = rule_spec(drift.rule)
    loc = drift.location
    if repo_root is not None:
        try:
            loc = str(
                Path(drift.location).resolve().relative_to(Path(repo_root).resolve())
            )
        except (ValueError, OSError):
            loc = drift.location
    return {
        "schema_version": POLICY_SCHEMA_VERSION,
        "rule": drift.rule,
        "severity": drift.severity or spec.severity,
        "assurance": drift.assurance or spec.assurance,
        "determinism": drift.determinism or spec.determinism,
        "invariant": spec.invariant,
        "location": loc,
        "detail": drift.detail,
        "observed": drift.observed,
        "required": drift.required,
        "recovery": drift.recovery,
    }


def _finding_rel_path(repo_root: Optional[Path], path: Path | str) -> str:
    """Render ONE path as repo-relative POSIX text for interpolation into finding prose.

    Delegates to :func:`agent_workflows.artifact_core.repo_relative_posix` (IPD 44sub-qek13).

    This helper exists for the finding fields that :func:`finding_dict` does not relativize
    (``detail``, ``observed``, ``required``, ``recovery``) and for a composite ``location`` that
    ``agent_schema.normalize_repo_path`` cannot relativize because that function takes a whole
    path value.
    """
    return _core.repo_relative_posix(path, repo_root)


_SKIP_NAMES = layout.RECORD_SCAN_SKIP_NAMES


def _is_record_excluded_dir(path: Path, *bases: Optional[Path]) -> bool:
    """Return True if any directory segment of ``path`` under the first matching base is excluded.

    Checks lexical ``Path.relative_to`` across ``bases`` first (zero filesystem syscalls) and falls
    back to ``Path.resolve()`` only when no lexical base matches (for example symlink aliases).
    """
    if ".." not in path.parts:
        for base in bases:
            if base is None:
                continue
            try:
                rel_parts = path.relative_to(base).parts[:-1]
                return any(
                    part in layout.RECORD_SCAN_EXCLUDED_DIRS for part in rel_parts
                )
            except ValueError:
                continue
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    for base in bases:
        if base is None:
            continue
        try:
            rel_parts = resolved.relative_to(base.resolve()).parts[:-1]
            return any(part in layout.RECORD_SCAN_EXCLUDED_DIRS for part in rel_parts)
        except (ValueError, OSError):
            continue
    return False


# The type->facet map is defined ONCE in the naming authority (IPD 48foh-kop83). check_names only checks
# clustered-facet types, so `comms` (no clustered check today) is intentionally omitted here.
_TYPE_FACET = {
    t: _naming.TYPE_FACET[t]
    for t in (
        "plans",
        "specs",
        "backlog",
        "prompts",
        "walkthroughs",
        "roadmaps",
        "releases",
    )
}


def _type_dirs(repo_root: Path, record_type: str) -> List[Path]:
    """Existing dirs to scan for a record type.

    `resolve_record_read_paths` only accepts the RecordClass values {plans, specs, research,
    prompts, comms, walkthroughs} and RAISES for `backlog`/`roadmaps`; those resolve directly.
    Also includes the literal `.aw/records/<type>` (+ legacy `.agents/<type>`) so a bare/unregistered
    repo resolves. De-duplicated by resolved path; unknown types yield [].
    """
    from agent_workflows import selectors as _selectors

    repo_root = Path(repo_root)
    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        cache_key = ("check_engine._type_dirs", str(repo_root), record_type)
        cached = scan_cache.get(cache_key)
        if cached is not None:
            return list(cached)

    out: List[Path] = []
    seen: set = set()

    def _add(p: Path) -> None:
        try:
            if not p.is_dir():
                return
            key = str(p.resolve())
        except OSError:
            return
        if key not in seen:
            seen.add(key)
            out.append(p)

    from agent_workflows.project_context import (
        has_stored_records_placement,
        project_records_dir,
    )

    records_dir = project_records_dir(repo_root)

    if record_type == "backlog":
        _add(records_dir / "backlog")
        _add(repo_root / ".agents" / "backlog")
    elif record_type == "roadmaps":
        _add(records_dir / "roadmaps")
    else:
        try:
            for p in _rp.resolve_record_read_paths(
                record_type, target_repo=str(repo_root)
            ):
                _add(p)
        except Exception:
            pass
    # Literal fallback (bare repo, or types the resolver rejects).
    _add(records_dir / record_type)
    from agent_workflows import lane_containment as _lc

    staged_root = _lc.companion_staged_records_root(repo_root)
    if staged_root is not None:
        _add(staged_root / record_type)
    if not has_stored_records_placement(repo_root):
        _add(repo_root / ".aw" / "records" / record_type)
    _add(repo_root / ".agents" / record_type)
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = tuple(out)
    return out


_RETIRED_PATH_SEGMENTS = frozenset(
    {"archive", "executed", "superseded", "not-executed", "parked", "done", "shipped"}
)
_RETIRED_STATUSES = frozenset(
    {
        "executed",
        "superseded",
        "not-executed",
        "parked",
        "done",
        "implemented",
        "shipped",
    }
)


def is_retired(path: Path, record_type: str = "") -> bool:
    """Return True if the artifact path or frontmatter status represents a retired/archived/terminal item."""
    try:
        parts_lower = [part.lower() for part in path.parts]
    except Exception:
        parts_lower = []
    if any(seg in parts_lower for seg in _RETIRED_PATH_SEGMENTS):
        return True

    from agent_workflows import artifact_meta as _meta

    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False

    st = _meta.read_text(
        text, record_type=_meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
    )
    return st.status in _RETIRED_STATUSES


def _iter_type_files(
    repo_root: Path,
    record_type: str,
    include_untracked: bool = False,
    include_retired: bool = False,
):
    """Yield each non-index *.md path for the type, de-duplicated by resolved path and skipping ignored dirs."""
    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        cache_key = (
            "check_engine._iter_type_files",
            str(repo_root),
            record_type,
            bool(include_untracked),
            bool(include_retired),
        )
        cached = scan_cache.get(cache_key)
        if cached is not None:
            yield from cached
            return

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    excluded_dir_names = set(layout.RECORD_SCAN_EXCLUDED_DIRS)
    seen: set = set()
    results: List[Path] = []
    _rc = None
    if record_type == "research":
        from agent_workflows import research_contract as _rc

    for d in _type_dirs(repo_root, record_type):
        if _core.is_ignored_path(
            d, repo_root, ignored_dirs, include_untracked=include_untracked
        ):
            continue
        # SORTED, because filesystem walk order is filesystem-dependent (ext4 hash order, APFS,
        # NTFS all differ) and first-seen-wins passes (id6/setid collision) then flag a DIFFERENT
        # file of a colliding pair per machine. Measured on CI 2026-09-25: the same tree reported
        # the collision on `-02-` locally and on `-03-` on the Linux runner.
        try:
            d_resolved: Optional[Path] = d.resolve()
        except OSError:
            d_resolved = None
        d_str = str(d)
        d_resolved_str = str(d_resolved) if d_resolved is not None else None

        collected: List[Path] = []
        for root_str, dirnames, filenames in os.walk(d_str, followlinks=False):
            cur_path = Path(root_str)
            if dirnames:
                kept_dirs: List[str] = []
                for dn in dirnames:
                    if dn in excluded_dir_names:
                        continue
                    sub = cur_path / dn
                    if (
                        _rc is not None
                        and dn.endswith(_rc.COMPANION_SUFFIX)
                        and not sub.is_symlink()
                        and _rc.parse_name(dn[: -len(_rc.COMPANION_SUFFIX)] + ".md")[0]
                        is not None
                    ):
                        continue
                    if _core.is_ignored_path(
                        sub,
                        repo_root,
                        ignored_dirs,
                        include_untracked=include_untracked,
                    ):
                        continue
                    kept_dirs.append(dn)
                dirnames[:] = kept_dirs
            for fname in filenames:
                if not fname.endswith(".md") or fname in _SKIP_NAMES:
                    continue
                collected.append(cur_path / fname)

        collected.sort()
        for p in collected:
            is_link = p.is_symlink()
            if not is_link and d_resolved_str is not None:
                p_str = str(p)
                if p_str.startswith(d_str + os.sep):
                    p_resolved_str = d_resolved_str + p_str[len(d_str) :]
                else:
                    try:
                        p_resolved_str = str(p.resolve())
                    except OSError:
                        continue
            else:
                try:
                    p_resolved = p.resolve()
                except OSError:
                    continue
                p_resolved_str = str(p_resolved)
                if d_resolved is not None:
                    try:
                        rel_parts = p_resolved.relative_to(d_resolved).parts[:-1]
                        if any(part in excluded_dir_names for part in rel_parts):
                            continue
                    except ValueError:
                        if _is_record_excluded_dir(p, d):
                            continue
                elif _is_record_excluded_dir(p, d):
                    continue
            if _core.is_ignored_path(
                p, repo_root, ignored_dirs, include_untracked=include_untracked
            ):
                continue
            if _rc is not None and _rc.companion_owner_stem(p, d) is not None:
                continue
            if not include_retired and is_retired(p, record_type):
                continue
            if p_resolved_str in seen:
                continue
            seen.add(p_resolved_str)
            results.append(p)

    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = tuple(results)
    yield from results


def _load_normalizer():
    """Load the standalone ``normalize_plan_names.py`` script layout-agnostically (source checkout
    and installed wheel) for parity checks and script callers.

    Returns the loaded module, or ``None`` if the script cannot be located. ``check_names`` and
    ``ipd_lint`` do not call this loader; they validate filenames directly through
    ``agent_workflows.artifact_naming``.
    """
    try:
        root = _engine.resolve_source_root(None)
    except SystemExit:
        return None
    script = root / "setup-repo" / "tools" / "normalize_plan_names.py"
    if not script.is_file():
        return None
    spec = importlib.util.spec_from_file_location("awcheck_npn", script)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@_with_scan_once
def check_names(
    repo_root: Path,
    record_type: str,
    legacy: bool = False,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Validate filename-grammar conformity for a record type directly through
    ``agent_workflows.artifact_naming`` rather than loading ``normalize_plan_names.py`` from disk.

    Research and any other type without a clustered facet entry in ``_TYPE_FACET`` are skipped.
    """
    facet = _TYPE_FACET.get(record_type)
    if facet is None:
        return []  # research + any type without a clustered facet
    drift: List[_core.Drift] = []
    for p in _iter_type_files(
        repo_root,
        record_type,
        include_untracked=include_untracked,
        include_retired=include_retired,
    ):
        # Spec id6 cutover (IPD 88div-fin86 E-03): a spec dated at/after the spec_id6 cutover must be
        # id6-clustered; a pre-cutover spec is grandfathered (legacy HHMM-NN name still conforms).
        # Prompt id6 cutover (IPD 76pux-ber13 E-03): the exact structural twin for prompts.
        # Walkthrough id6 cutover (IPD 68bub-ret15 E-03): the exact structural twin for walkthroughs.
        if record_type == "specs":
            require_id6 = _spec_requires_id6(p.name, repo_root=repo_root)
        elif record_type == "prompts":
            require_id6 = _prompt_requires_id6(p.name, repo_root=repo_root)
        elif record_type == "walkthroughs":
            require_id6 = _walkthrough_requires_id6(p.name, repo_root=repo_root)
        else:
            require_id6 = False
        if _naming.is_plan_name_conformant(
            p.name, expected_type=facet, require_id6=require_id6
        ):
            continue
        # D177 attribution facets (`YYYYMMDD-<set>-<NN>-<id6>-<slug>[.<ace>][.<model>].<type>.md`):
        # `meta_cli.py` explicitly enforces that filename `ace`/`model` facets match the metadata
        # log (`meta.filename-d177-drift`). Accept a D177-attributed filename when `parse_attributed`
        # parses it with the expected type facet AND the artifact's metadata log declares matching
        # `ace`/`model` fields, while continuing to reject stray unattributed dots in slugs.
        from agent_workflows import artifact_meta as _meta

        _attr = _naming.parse_attributed(p.name)
        if (
            _attr is not None
            and _attr.type == facet
            and (_attr.ace is not None or _attr.model is not None)
        ):
            try:
                _ctx = _meta.legacy_context(repo_root)
                with _meta.ephemeral_if_uninitialized():
                    _st = _meta.read(_attr.id6, project_context=_ctx)
            except Exception:
                _st = None
            if _st is not None:
                _raw_ace = _st.fields.get("ace")
                _raw_model = _st.fields.get("model")
                _exp_ace = (
                    str(_raw_ace).strip() or None if _raw_ace is not None else None
                )
                _exp_model = (
                    str(_raw_model).strip() or None if _raw_model is not None else None
                )
                if (_attr.ace or None) == _exp_ace and (
                    _attr.model or None
                ) == _exp_model:
                    continue
        # legacy=True allows a name that fails is_plan_name_conformant but matches a recognized
        # legacy shape (parse_legacy_plan_name non-None) - e.g. hyphenated-date YYYY-MM-DD-<slug>.md.
        # The classic YYYYMMDD-HHMM-NN form is already conformant, so it never reaches here. This
        # grandfather path does NOT apply once require_id6 is in force (a post-cutover legacy spec
        # must convert).
        if (
            legacy
            and not require_id6
            and _naming.parse_legacy_plan_name(p.name) is not None
        ):
            continue
        detail = f"filename does not match the {record_type} grammar"
        if require_id6:
            from agent_workflows import config as _config

            # One message shape, three features. The singular noun and the `aw rename <type>` recovery
            # command are derived from `record_type` rather than hard-coded, so the cutover
            # cannot ship a message telling an operator to run another type's converter.
            if record_type == "specs":
                feature, fallback, noun = ("spec_id6", SPEC_ID6_CUTOVER_DATE, "spec")
            elif record_type == "prompts":
                feature, fallback, noun = (
                    "prompt_id6",
                    PROMPT_ID6_CUTOVER_DATE,
                    "prompt",
                )
            else:
                feature, fallback, noun = (
                    "walkthrough_id6",
                    WALKTHROUGH_ID6_CUTOVER_DATE,
                    "walkthrough",
                )
            cutover_disp = (
                _config.resolve_cutover_date(repo_root, feature, compact=True)
                or fallback
            )
            detail = (
                f"{noun} dated at/after the id6 cutover ({cutover_disp}) must be "
                f"id6-clustered; convert it with `aw rename {record_type} {p.name} --to-id6 --apply`"
            )
        drift.append(
            _core.Drift(
                str(p),
                "check.name-nonconformant",
                detail,
            )
        )
    return drift


_SPEC_DATE_RE = _re.compile(r"\A(\d{8})-")


def _spec_requires_id6(filename: str, repo_root: Optional[Path] = None) -> bool:
    """True iff a spec filename's leading YYYYMMDD date is at/after the spec_id6 cutover date.

    When repo_root is provided, resolves dynamically via resolve_cutover_date(repo_root, 'spec_id6').
    Falls back to the deprecated SPEC_ID6_CUTOVER_DATE constant when unconfigured or repo_root is omitted.
    A name with no parseable leading date is treated as pre-cutover (require_id6=False) so an
    unusual/legacy shape is not force-failed by the cutover; the normal grammar check still applies.
    """
    m = _SPEC_DATE_RE.match(filename)
    if m is None:
        return False
    cutover = None
    if repo_root is not None:
        from agent_workflows import config as _config

        cutover = _config.resolve_cutover_date(repo_root, "spec_id6", compact=True)
    if cutover is None:
        cutover = SPEC_ID6_CUTOVER_DATE
    return m.group(1) >= cutover


def _prompt_requires_id6(filename: str, repo_root: Optional[Path] = None) -> bool:
    """True iff a prompt filename's leading YYYYMMDD date is at/after the prompt_id6 cutover date.

    IPD `76pux-ber13` E-03. The EXACT STRUCTURAL TWIN of :func:`_spec_requires_id6`, deliberately, rather
    than a second mechanism: resolve `cutovers.prompt_id6` from the repository's own
    `.aw/config/project.json` FIRST, fall back to the module constant, and treat an unparseable
    leading date as PRE-cutover so an unusual legacy shape is not force-failed by the boundary (the
    normal grammar check still applies to it). `config.resolve_cutover_date` needed no change: it
    already resolves an arbitrary feature key.

    THE FALLBACK IS WHY THIS HAS NEITHER DOCUMENTED FAILURE MODE. Config-FIRST keeps the boundary
    per-repository and movable without editing Python (which copying the deprecated bare constant
    would have lost); a non-`None` CONSTANT fallback keeps the `error` tier reachable in a repository
    that has not stamped the key, which is the `None`-grandfathers-everything decoration mode
    `CARRIER_CUTOVER_DATE`'s comment records as its reason for choosing a bare constant.
    """
    m = _SPEC_DATE_RE.match(filename)
    if m is None:
        return False
    cutover = None
    if repo_root is not None:
        from agent_workflows import config as _config

        cutover = _config.resolve_cutover_date(repo_root, "prompt_id6", compact=True)
    if cutover is None:
        cutover = PROMPT_ID6_CUTOVER_DATE
    return m.group(1) >= cutover


def _walkthrough_requires_id6(filename: str, repo_root: Optional[Path] = None) -> bool:
    """True iff a walkthrough filename's leading YYYYMMDD date is at/after the walkthrough_id6 cutover date.

    IPD `68bub-ret15` E-03. The EXACT STRUCTURAL TWIN of :func:`_prompt_requires_id6` and
    :func:`_spec_requires_id6`, deliberately, rather than a second mechanism: resolve
    `cutovers.walkthrough_id6` from the repository's own `.aw/config/project.json` FIRST, fall back
    to the module constant, and treat an unparseable leading date as PRE-cutover so an unusual legacy
    shape is not force-failed by the boundary (the normal grammar check still applies to it).
    `config.resolve_cutover_date` needed no change: it already resolves an arbitrary feature key.

    THE FALLBACK IS WHY THIS HAS NEITHER DOCUMENTED FAILURE MODE. Config-FIRST keeps the boundary
    per-repository and movable without editing Python (which copying the deprecated bare constant
    would have lost); a non-`None` CONSTANT fallback keeps the `error` tier reachable in a repository
    that has not stamped the key, which is the `None`-grandfathers-everything decoration mode
    `CARRIER_CUTOVER_DATE`'s comment records as its reason for choosing a bare constant.
    """
    m = _SPEC_DATE_RE.match(filename)
    if m is None:
        return False
    cutover = None
    if repo_root is not None:
        from agent_workflows import config as _config

        cutover = _config.resolve_cutover_date(
            repo_root, "walkthrough_id6", compact=True
        )
    if cutover is None:
        cutover = WALKTHROUGH_ID6_CUTOVER_DATE
    return m.group(1) >= cutover


@_with_scan_once
def check_content(
    repo_root: Path,
    record_type: str,
    legacy: bool = False,
    include_untracked: bool = False,
    include_retired: bool = False,
    *,
    require_peers: bool = False,
) -> List[_core.Drift]:
    """Front-matter/status/contract validation, delegated to the existing per-type validators."""
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    if record_type == "specs":
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import specs as _specs

        # Discover files via _type_dirs (robust for a bare repo), validate each with validate_spec.
        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            for p in _iter_type_files(
                repo_root,
                "specs",
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    text = p.read_text(encoding="utf-8")
                    drift.extend(_specs.validate_spec(p, text, repo_root=repo_root))
                    drift.extend(_specs.prose_dash_advisories(p, text))
                    if p.name.endswith(".spec.md"):
                        drift.extend(
                            check_spec_test_citations_for_text(repo_root, p, text)
                        )
                except OSError:
                    continue
        try:
            drift.extend(
                check_graduation_incomplete(
                    repo_root,
                    "specs",
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
    elif record_type == "backlog":
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import backlog as _backlog

        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            for p in _iter_type_files(
                repo_root,
                "backlog",
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    text = p.read_text(encoding="utf-8")
                    drift.extend(_backlog.validate_item(p, text, repo_root=repo_root))
                    drift.extend(_backlog.prose_dash_advisories(p, text))
                except OSError:
                    continue
        try:
            drift.extend(
                check_graduation_incomplete(
                    repo_root,
                    "backlog",
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
    elif record_type == "plans":
        from agent_workflows import plans_index as _pidx

        dirs = _type_dirs(repo_root, "plans")
        if dirs and include_retired:
            drift.extend(_pidx.check_drift(repo_root, dirs[0]))
        # ipddeps 75zec-yag10 (spec 76hik-sih74 2.10): the cross-IPD dependency check is a PLANS-scoped concern
        # (every dependency source is an IPD), so it runs in the plans-type content path - reached by
        # BOTH `aw check plans` and the `aw check all` fan-out, exactly once, never double-reported
        # (deliberately NOT also added to the collisions-only cross-tree sweep).
        try:
            drift.extend(
                check_ipd_dependencies(
                    repo_root,
                    include_retired=include_retired,
                    require_peers=require_peers,
                )
            )
        except Exception:
            pass
        # xprio 11het-haw85 E-02: validate the recognized-but-optional `- Priority:` enum on each plan
        # against the shared backlog.PRIORITIES (out-of-vocab -> error; absent -> silent). Runs in the
        # plans-type content path so BOTH `aw check plans` and `aw check all` surface it exactly once.
        try:
            drift.extend(
                check_plan_priority(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # wkindname 78dur-sej19 E-05: validate the recognized-but-optional `- Work-Kind:` enum on each plan
        # against the shared backlog.KINDS (out-of-vocab -> error; absent -> silent). Same placement
        # and shape as the Priority sibling above, so both surface exactly once per check run.
        try:
            drift.extend(
                check_plan_work_kind(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # datefname 97wuv-qoh60 E-02: validate that each clustered plan's filename date matches its own
        # `- Date:` metadata. Advisory (info), reached by BOTH `aw check plans` and `aw check all`.
        try:
            drift.extend(
                check_plan_date_filename_mismatch(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # planprio 17mox-xoc89 E-04: enforce Priority and Work-Kind at the ready-to-execute gate.
        try:
            drift.extend(
                check_plan_priority_required(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # agentadhere Phase 1 (IPD 80raw-xed61 E-03; catalog invariant I-12): nudge a finished draft to
        # advance to `to-review`. Detect-and-nudge only (never auto-flips status).
        try:
            drift.extend(
                check_ipd_draft_ready(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # rereview Order 02 (45hes-hab67 E-02): flag a reviewed or approved plan whose review may be stale.
        # Advisory only (info severity).
        try:
            drift.extend(
                check_ipd_review_stale(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # revgate Order 02 (12qof-dog93 E-01): an unfixed review finding at or above the configured
        # severity threshold that was never escalated into a `Blocking: yes` open question. Runs in
        # the PLANS-TYPE content path for the same documented reason `check_ipd_dependencies` above
        # does - the concern is plans-scoped (every finding names a plan) - so it is reached by BOTH
        # `aw check plans` and the `aw check all` fan-out, exactly once, and is deliberately NOT also
        # added to the collisions-only cross-tree sweep (which the full sweep alone reaches).
        try:
            drift.extend(
                check_review_finding_unescalated(
                    repo_root, include_untracked=include_untracked
                )
            )
        except Exception:
            pass
        # revgate Order 04 (68sif-zek41 E-07): a self-resolved review decision marked IRREVERSIBLE that
        # was never surfaced to the maintainer. Same PLACEMENT as the Order 02 rule directly above,
        # and for the same documented reason (`check_ipd_dependencies`' "every dependency source is
        # an IPD" precedent): the concern is keyed off the PLAN, so it belongs in the plans-type
        # content path, reached by BOTH `aw check plans` and the `aw check all` fan-out exactly once,
        # and deliberately NOT in the collisions-only cross-tree sweep (which the full sweep alone
        # reaches). Note the consequence honestly: the rule fires while checking PLANS even though
        # the artifact it reads is a REVIEW. `aw check reviews` is not a valid type today and adding
        # one is out of scope. Advisory (`warning`), so it never sets an exit code. Fail-isolated in
        # the same shape as its neighbours.
        try:
            drift.extend(
                check_review_decision_unescalated(
                    repo_root, include_untracked=include_untracked
                )
            )
        except Exception:
            pass
        # agentadhere Phase 3 (IPD 15joj-tuk98): event-derived transition validity (E-01) + declared
        # file-scope drift for a plan with an active begin receipt (E-02). Both fail-isolated.
        try:
            drift.extend(
                check_lifecycle_transitions(
                    repo_root, include_untracked=include_untracked
                )
            )
        except Exception:
            pass
        try:
            drift.extend(
                check_lifecycle_transition_coverage(
                    repo_root, include_untracked=include_untracked
                )
            )
        except Exception:
            pass
        try:
            drift.extend(
                check_scope_drift(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # durablecapture Order 01 (`77fuj-dij49`) E-04: an outstanding obligation an IPD records with no
        # durable carrier. SAME PLACEMENT as its `check_review_finding_unescalated` neighbour above and
        # for the same documented reason (`check_ipd_dependencies`' "every dependency source is an IPD"
        # precedent): the concern is keyed off the PLAN, so it belongs in the plans-type content path,
        # reached by BOTH `aw check plans` and the `aw check all` fan-out exactly once, and deliberately
        # NOT in the collisions-only cross-tree sweep (which the full sweep alone reaches). Calls the
        # SAME evaluator `aw ipd lint --phase pre-transition` calls, so the two surfaces cannot disagree.
        # Fail-isolated in the same shape as every neighbour here.
        try:
            drift.extend(
                check_durable_carrier(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # carriergate Order 01 (`25tox-bit72`) E-03: a carried open question whose plan declares no
        # dependency edge on that carrier. SAME PLACEMENT as its `check_durable_carrier` neighbour
        # above: the concern is keyed off the PLAN, so it belongs in the plans-type content path,
        # reached by BOTH `aw check plans` and the `aw check all` fan-out exactly once, and deliberately
        # NOT in the collisions-only cross-tree sweep. Advisory (`info`), so it cannot move any exit code.
        # Fail-isolated in the same shape as every neighbour here.
        try:
            drift.extend(
                check_carrier_ungated(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # lintreach Order 01 (`54vor-paz95`) E-02: run the REAL `ipd_lint.lint_file` at the `author`
        # checkpoint so the whole `IPD-*` family is reachable from the tree-wide verdict. SAME
        # PLACEMENT as every plans-scoped neighbour above and for the same documented reason
        # (`check_ipd_dependencies`' "every dependency source is an IPD" precedent): the concern is
        # keyed off the PLAN, so it belongs in the plans-type content path, reached by BOTH
        # `aw check plans` and the `aw check all` fan-out exactly once, and deliberately NOT in the
        # collisions-only cross-tree sweep. Advisory (`info`), so it cannot move any exit code. Runs
        # LAST among the plans rules so its added cost is attributable in a profile. Fail-isolated in
        # the same shape as every neighbour here.
        try:
            drift.extend(
                check_ipd_lint_reach(repo_root, include_untracked=include_untracked)
            )
        except Exception:
            pass
        # IPD 29sik-ruh52 (backlog 13fem-tun57): cross-check a spec's acceptance criteria against the coverage of
        # the plan Set implementing it. Advisory (`info`), so it cannot move any exit code. Reached by
        # BOTH `aw check plans` and the `aw check all` fan-out exactly once. Fail-isolated in its own
        # try/except matching every neighbour here.
        try:
            drift.extend(
                check_spec_criteria_uncovered(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # IPD 40qad-ked18 (backlog 11kiv-koz61): flag a pending plan citing a known spec without carrying From-Spec.
        # Advisory (`info`), so it cannot move any exit code. Reached by BOTH `aw check plans` and the
        # `aw check all` fan-out exactly once. Scoped to `pending/` so a terminal record is never
        # examined. Fail-isolated in its own try/except matching every neighbour here.
        try:
            drift.extend(
                check_plan_spec_link_missing(
                    repo_root,
                    include_untracked=include_untracked,
                )
            )
        except Exception:
            pass
        # gradcover Order 03 (24fod-sut42 E-06, spec 76hik-sih74 2.5d): review-readiness check over
        # pending orchestrators heading for review/approval (`to-review`, `reviewed`, `approved`,
        # `auto-approved`). Reached by BOTH `aw check plans` and the `aw check all` fan-out.
        # Error severity, fail-isolated in the same shape as its neighbours.
        try:
            drift.extend(
                check_orchestrator_not_review_ready(
                    repo_root, include_untracked=include_untracked
                )
            )
        except Exception:
            pass
    elif record_type == "research":
        from agent_workflows import research_index as _ridx

        dirs = _type_dirs(repo_root, "research")
        if dirs and include_retired:
            drift.extend(_ridx.check_drift(repo_root, dirs[0]))
    elif record_type == "releases":
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import releases as _releases

        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            for p in _iter_type_files(
                repo_root,
                "releases",
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    drift.extend(
                        _releases.validate_release(
                            p, p.read_text(encoding="utf-8"), repo_root=repo_root
                        )
                    )
                except OSError:
                    continue
    elif record_type == "prompts":
        for p in _iter_type_files(
            repo_root,
            "prompts",
            include_untracked=include_untracked,
            include_retired=True,
        ):
            try:
                drift.extend(validate_prompt_content(p, repo_root=repo_root))
            except OSError:
                continue
        # metastore `37koj-qic33` E-04: the prompts `name-metadata-mismatch` rule was reached only through
        # `aw index prompts --check`; it now also runs on the `--all` path, like plans and research.
        from agent_workflows import prompts_index as _pridx

        dirs = _type_dirs(repo_root, "prompts")
        if dirs and include_retired:
            drift.extend(_pridx.check_drift(repo_root, dirs[0]))
    # walkthroughs / roadmaps: no content validator today -> []
    return drift


def validate_prompt_content(
    path: Path, repo_root: Optional[Path] = None
) -> List[_core.Drift]:
    """Validate a prompt's metadata comment, id6-in-name agreement, and status-vs-bucket agreement (plan 68cub-siw37)."""
    drift: List[_core.Drift] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return drift

    if repo_root is not None:
        try:
            rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
        except Exception:
            rel = path.name
    else:
        rel = path.name

    from agent_workflows import artifact_meta as _meta

    has_comment = _meta.has_prompt_metadata_comment(text)
    requires_id6 = _prompt_requires_id6(path.name, repo_root)

    if requires_id6 and not has_comment:
        drift.append(
            enrich_drift(
                _core.Drift(
                    rel,
                    "check.prompt-metadata-missing",
                    "prompt filename date requires a leading <!-- aw-managed-prompt: ... --> metadata comment",
                )
            )
        )

    if has_comment:
        from agent_workflows import project_context as _proj_ctx

        owner = (
            Path(repo_root)
            if repo_root is not None
            else _proj_ctx.record_owner_root(path)
        )
        st_obj = (
            _meta_state_for_path(owner, path, meta_type="prompt")
            if owner is not None
            else None
        )
        if st_obj is not None:
            comment_id = _meta_declared_id6(st_obj)
            comment_status = st_obj.status or st_obj.legacy_raw_status
        else:
            # No log-backed state: read the prompt's in-file mirror comment (spec 4.6 orphan).
            st_fb = _meta.read_text(text, record_type="prompt")
            comment_id = _meta_declared_id6(st_fb)
            comment_status = st_fb.status or st_fb.legacy_raw_status

        m = _naming.parse_clustered(path.name)
        if m and not _re.fullmatch(r"\d{4}", m.group("set")):
            fn_id6 = m.group("id6")
            if comment_id and comment_id != fn_id6:
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            rel,
                            "check.prompt-id-mismatch",
                            f"comment Id {comment_id!r} != filename id6 {fn_id6!r}",
                        )
                    )
                )

        from agent_workflows.attention import _prompt_disposition_from_rel

        disp = _prompt_disposition_from_rel(rel)
        if not disp:
            try:
                disp = path.parent.name
            except Exception:
                disp = ""

        terminal_dispositions = {"executed", "superseded", "not-executed", "reusable"}
        if comment_status and disp:
            norm_status = comment_status.strip().lower()
            if disp in terminal_dispositions:
                if norm_status == "pending":
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                rel,
                                "check.prompt-status-mismatch",
                                f"comment Status 'pending' inside terminal bucket {disp!r}",
                            )
                        )
                    )
                elif norm_status in terminal_dispositions and norm_status != disp:
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                rel,
                                "check.prompt-status-mismatch",
                                f"comment Status {comment_status!r} != bucket {disp!r}",
                            )
                        )
                    )
            elif disp == "pending":
                if norm_status in terminal_dispositions:
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                rel,
                                "check.prompt-status-mismatch",
                                f"comment Status {comment_status!r} inside pending bucket",
                            )
                        )
                    )

    return drift


@_with_scan_once
def check_refs(repo_root: Path, record_type: str) -> List[_core.Drift]:
    """Reference integrity. DELEGATES to per-type ``check_drift`` (IPD 68fuf-sop72 E-04): the dangling-
    citation detection for plans and research is delivered by ``plans_index.check_drift`` /
    ``research_index.check_drift`` (invoked via ``check_content``), both of which now consume the
    ONE unified dangling policy in ``artifact_refs`` (id6 handles + dead bare-filename via the
    resolver, OQ-01 option B; setid citations not checked). This stub returns [] to avoid
    double-counting and remains the documented SEAM for future per-type ref checks (e.g. the
    awrelease Blocks-Release dangling check folds in here)."""
    return []


_HHMM_RE = _re.compile(r"\A\d{4}\Z")
_HAS_DIGIT_RE = _re.compile(r"\d")

# idcapture Order 01 (`66vip-yit47`): the CHECKER's identity readers are bounded to the same METADATA
# REGION the selector's are, via the ONE shared helper `artifact_meta.metadata_region`, so a quoted
# example block cannot be read as a declaration on EITHER surface.
#
# THIS MODULE HAD ITS OWN COPY OF THE DEFECT, and that is why bounding only the selector would have
# been a half-fix. This module's former `- Id:` / `- Set:` patterns were byte-identical twins of
# `selectors._ID_RE` / `selectors._SET_RE`, and `check_collisions` applied them to a WHOLE FILE
# BODY, so the two research documents quoting one `- Id: 59reh-rip26` block were reported as a genuine
# `check.id6-collision` with each other. Measured before this change: 17 id6-collision findings, of
# which those 2 were manufactured by the quotation. Fixing only `selectors` would have left `aw
# check` asserting a collision that no verb could any longer see - two surfaces disagreeing about
# what identity IS, which is the precise defect shape `check_collisions`'s own docstring records.
#
# ONE helper, imported rather than re-derived: a second local region parser is how the reader drift
# between the former `selectors` loose readers and their callers happened before.
#
# metastore Order 240 (`13bek-qod24`, spec `45xew-rij49` 4.3): the readers below take each value from
# `artifact_meta.read_text` over that region instead of a module-level `^- <Key>:` pattern.


def _metadata_region(text: str) -> str:
    """This module's accessor for the shared metadata-region boundary (`artifact_meta`-owned)."""

    from agent_workflows import artifact_meta as _meta

    return _meta.metadata_region(text)


def _declared_bullet_fields(text: str) -> Dict[str, Any]:
    """The `- <Key>:` bullet fields of the record's metadata region, read through `artifact_meta`.

    Bullet dialect only: a region that is a YAML `---` envelope declares no bullets, so a YAML
    record's `id:`/`set:` keys are not read as `- Id:`/`- Set:` declarations here."""

    from agent_workflows import artifact_meta as _meta

    region = _metadata_region(text or "")
    if region.startswith("---"):
        return {}
    return _meta.read_text(region).fields or {}


def _declared_id6(text: str) -> str | None:
    """The record's DECLARED `- Id:` value when it is a valid canonical artifact id, else None."""

    val = _meta_single_token(_declared_bullet_fields(text).get("id"))
    return val if (val and _ARTIFACT_ID_RE.fullmatch(val)) else None


def _read_declared_id(text: str) -> str | None:
    """The record's DECLARED `- Id:` id6, read only from its metadata region, or None."""

    return _declared_id6(text)


def _read_item_id(text: str) -> str | None:
    """The record's DECLARED `- Id:` id6, bounded to the metadata region."""

    return _declared_id6(text)


def _read_blocks_release(text: str) -> str | None:
    """The record's DECLARED single-token `- Blocks-Release:` value, bounded to the metadata region."""

    return _meta_single_token(_declared_bullet_fields(text).get("blocks_release"))


def _read_plan_status(text: str) -> str | None:
    """The record's DECLARED single-token `- Status:` value, bounded to the metadata region."""

    return _meta_single_token(_declared_bullet_fields(text).get("status"))


def _identity_slot_token(filename: str) -> str | None:
    """Return the raw ``<id6>`` token in a filename's identity slot, or None.

    Uses the naming authority's clustered parse (single source, IPD 48foh-kop83). Excludes the legacy
    ``YYYYMMDD-HHMM-NN-<slug>`` shape, whose 4-digit HHMM coincidentally matches the ``<setid>``
    segment (mirrors ``plans_index.check_drift``): a real clustered set-id is kebab, never exactly
    4 digits. The returned token may still be a slug word (e.g. ``assess``); the caller applies the
    real-id6 discriminator once the global set of declared ids is known."""

    m = _naming.parse_clustered(filename)
    if not m or _HHMM_RE.match(m.group("set")):
        return None
    return m.group("id6")


def _is_real_id6(token: str, declared_ids: set) -> bool:
    """A slot token is a REAL id6 (not a slug's first word) iff it is declared as some file's
    frontmatter Id, OR it visibly mixes digits and letters (mirrors ``tmp/find_id6_dupes.py``'s
    oracle: slug words like ``assess``/``agents`` are all-letters, so this excludes them)."""

    return token in declared_ids or bool(_HAS_DIGIT_RE.search(token))


def _parse_setid(text: str):
    """Return (setid, descriptive-or-None) from a `- Set: <terse> (<descriptive>)` line, or
    (None, None). The setid is the first whitespace token before any '('.

    Bounded to the record's METADATA REGION (IPD `66vip-yit47`), like its `- Id:` sibling above, so a
    `- Set:` line inside quoted example prose is not read as this record's own Set declaration."""
    raw = str(_declared_bullet_fields(text).get("set") or "").strip()
    if not raw:
        return None, None
    setid = raw.split("(")[0].strip().split()[0] if raw.split("(")[0].strip() else None
    desc = None
    if "(" in raw and ")" in raw:
        desc = raw[raw.index("(") + 1 : raw.rindex(")")].strip() or None
    return setid, desc


@_with_scan_once
def check_collisions(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Cross-tree id6 AND setid uniqueness, PLUS the filename identity-slot invariant (D140).

    Runs ONCE over every SUPPORTED type (collisions are global, not per-type):

    * frontmatter ``- Id:`` id6: a valid id6 declared on two different resolved files
      (``check.id6-collision``);
    * setid: the same setid used WITHIN ONE type with two different non-None descriptives
      (``check.setid-collision``). A setid appearing under two DIFFERENT types is CORRECT and is
      NOT reported: DECISIONS D153 / spec ``53kus-woy60`` N1 rule that a setid is a SHARED cross-type
      TOPIC label, not an identity (identity is the id6, see ``check.id6-collision`` below), so
      research + specs + backlog + plans on one topic are MEANT to share the token. Do NOT re-add
      a cross-type branch as a "missing" check, and do not add an ``info`` variant of it either:
      spec ``53kus-woy60`` OQ-01 rejected that from measurement (it narrated the normal state on tens of
      setids per run, which trains a reader to treat correct behavior as remarkable). The
      comparison slot is keyed per ``(type, setid)`` for the same reason: a foreign-type file must
      not occupy the slot a within-type comparison needs;
    * filename IDENTITY-SLOT id6 (DECISIONS.md D140): the ``<id6>`` in a file's
      ``YYYYMMDD-<setid>-NN-<id6>-<slug>`` filename slot is that file's UNIQUE IDENTITY. It is
      validated by the precise rule (so it flags a foreign id6 in the slot but never mass-flags
      conformant files): (a) if the file DECLARES a frontmatter ``- Id:``, its slot id6 MUST EQUAL
      that declared ``- Id:``; (b) if the file declares NO ``- Id:``, its slot id6 MUST NOT equal
      any OTHER file's declared ``- Id:`` NOR any other file's slot id6 (it must be the sole holder
      of that id6). A violation emits ``check.id6-identity-slot`` naming the offending path AND the
      file that actually owns that id6. Legacy ``YYYYMMDD-HHMM-NN-<slug>`` names (no id6 slot) are
      exempt - only a filename whose slot parses as a real id6 via the naming authority is checked.

    BOTH IDENTITY PASSES IGNORE THE LIVENESS FILTER; THE SETID PASS DOES NOT (IPD ``33tem-rom28`` E-05,
    collpop ``79zef-men57``). Every other rule in this engine skips a RETIRED artifact by default, and for
    most rules that is right: a finished plan's own conformance is nobody's action item. IT IS WRONG
    FOR IDENTITY. An executed plan's id6 is permanently cited across the repository
    (``Item-Dependencies``, ``From-Backlog``, ``From-Spec``, review filenames, prose), so an id6 shared
    with a terminal artifact is a REAL collision and re-minting it is a real defect. The same applies
    to the filename identity-slot rule: an identity slot reusing an executed plan's id6 collides with a
    permanently cited handle and breaks single-handle lookup (e.g. ``aw find <id6>``). Both identity
    rules therefore consume the terminal-inclusive corpus.

    THE SETID PASS CONSUMES THE CALLER'S CORPUS (collpop ``79zef-men57``). The file set is enumerated ONCE,
    terminal artifacts included, and each file is tagged live-or-retired. Both identity passes (frontmatter
    ``- Id:`` and filename identity-slot) consume EVERY file, while the setid pass consumes only the
    files the caller's ``include_retired`` would have shown them (omitting historical within-type
    descriptive drift on retired records by default). Note on historical documentation: an earlier
    version of this docstring labeled the slot findings on walkthroughs ``97gob-hif73``, ``63tes-sec10``, and
    ``21ren-wif52`` as 'FALSE POSITIVES' citing a parenthetical in DECISIONS.md D140's 2026-09-20 note that
    called the walkthrough slot shape a 'legitimate convention'. However, ``.aw/records/walkthroughs/README.md``
    explicitly mandates that a walkthrough 'MUST NOT reuse the id6 of the plan it documents', and
    backlog ``26caz-tus36`` (open, ``Blocks-Release: next``) tracks all three as true defects. The README and
    ``26caz-tus36`` are controlling, and the D140 parenthetical was the origin of the false-positive claim
    removed by collpop ``79zef-men57``. Additionally, the earlier docstring warned against widening with a
    stale '+47-finding regression' (39 -> 86 ``check.setid-collision`` split); that warning described
    the pre-D153 cross-type emission since removed, and at current HEAD the setid pass returns zero
    findings even across the widened corpus.
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    seen_ids: Dict[str, str] = {}
    # (type, setid) -> (descriptive-or-None, first-path). KEYED PER TYPE, deliberately, and this is
    # load-bearing rather than tidiness (spec `53kus-woy60` N5): when the key was the setid ALONE the slot
    # held whichever file was seen FIRST, and `SUPPORTED` iterates `plans` first, so a foreign-type
    # predecessor occupied the slot the within-type descriptive comparison needs and a genuine
    # same-type conflict went unreported. Measured with one plan plus two conflicting specs: the
    # setid-keyed version reported two cross-type findings and never the real spec-vs-spec conflict.
    seen_sets: Dict[tuple, tuple] = {}

    # First gather, for every file, its declared frontmatter Id and its filename identity-slot id6,
    # so the identity-slot rule (below) can be evaluated with global knowledge of who OWNS each id6.
    # A file "record": (path-str, declared_id-or-None, slot_id6-or-None).
    #
    # IPD 33tem-rom28 E-05, collpop 79zef-men57: the enumeration is ALWAYS terminal-inclusive. Both identity
    # passes take every file; the setid pass takes only what the caller asked for.
    from agent_workflows import artifact_meta as _meta

    def _has_in_file_mirror(text: str) -> bool:
        stripped = (text or "").lstrip("\ufeff")
        if stripped.startswith("---"):
            try:
                _meta.parse_artifact_mirror(stripped, allow_statusless=True)
                return True
            except ValueError:
                return False
        if stripped.startswith("<!--"):
            try:
                _meta.parse_staged_prompt_mirror(stripped)
                return True
            except ValueError:
                return False
        return False

    records: List[tuple] = []
    with _meta.ephemeral_if_uninitialized():
        for record_type in SUPPORTED:
            meta_type = _meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
            state_map = (
                _meta_state_map(repo_root, meta_type, load_fields=True)
                if meta_type
                else {}
            )
            for p in _iter_type_files(
                repo_root,
                record_type,
                include_untracked=include_untracked,
                include_retired=True,
            ):  # already deduped by resolved path
                try:
                    text = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                st_cached = state_map.get(p)
                if st_cached is None:
                    try:
                        st_cached = state_map.get(p.resolve())
                    except OSError:
                        st_cached = None

                declared_id = _meta_declared_id6(st_cached)
                if declared_id is None and _has_in_file_mirror(text):
                    mirror_id = _meta.read_mirror_id6(text)
                    if mirror_id and _ARTIFACT_ID_RE.fullmatch(mirror_id):
                        declared_id = mirror_id

                st_obj = None
                if declared_id is None:
                    st_obj = _meta.read_text(text, record_type=meta_type)
                    raw_id = (
                        st_obj.id6
                        if (st_obj.id6 and _ARTIFACT_ID_RE.fullmatch(st_obj.id6))
                        else None
                    )
                    # Preserve bullet-vs-YAML parity for legacy non-log research YAML records:
                    # legacy YAML research records declare `id:` in multi-key YAML frontmatter
                    # without a log or post-cutover mirror.
                    declared_id = (
                        raw_id
                        if (
                            raw_id
                            and not (
                                text.startswith("---")
                                and not st_obj.fields.get("Id")
                                and st_obj.fields.get("id")
                            )
                        )
                        else None
                    )
                slot_id6 = _identity_slot_token(p.name)
                records.append((str(p), declared_id, slot_id6))

                # The id6 pass: EVERY file, retired or not. A terminal id6 is permanently cited, so a
                # collision with one is real (docstring, and IPD 33tem-rom28 F-3).
                if declared_id:
                    id6 = declared_id
                    if id6 in seen_ids:
                        drift.append(
                            _core.Drift(
                                str(p),
                                "check.id6-collision",
                                f"id6 {id6} also on {_finding_rel_path(repo_root, seen_ids[id6])}",
                            )
                        )
                    else:
                        seen_ids[id6] = str(p)
                # The setid pass keeps the caller's corpus (collpop 79zef-men57): widening it would surface
                # within-type descriptive conflicts on retired records that are not active work.
                caller_visible = include_retired or not is_retired(p, record_type)
                if not caller_visible:
                    continue
                if st_cached is not None:
                    raw_set = str(
                        (st_cached.fields or {}).get("set") or st_cached.set_id or ""
                    ).strip()
                else:
                    if st_obj is None:
                        st_obj = _meta.read_text(text, record_type=meta_type)
                    raw_set = str((st_obj.fields or {}).get("set") or "").strip()
                if raw_set:
                    head = raw_set.split("(")[0].strip()
                    sid = head.split()[0] if head else None
                    desc = (
                        raw_set[raw_set.index("(") + 1 : raw_set.rindex(")")].strip()
                        or None
                        if "(" in raw_set and ")" in raw_set
                        else None
                    )
                else:
                    sid, desc = None, None
                if sid:
                    set_key = (record_type, sid)
                    if set_key in seen_sets:
                        prev_desc, prev_path = seen_sets[set_key]
                        # WITHIN-TYPE descriptive conflict ONLY. One setid carrying two different
                        # descriptives inside ONE type is a genuine inconsistency in that Set's own
                        # name. The cross-type comparison that used to live here was REMOVED per D153 /
                        # spec `53kus-woy60` N1 (see this function's docstring); it reported the endorsed
                        # normal state as an error.
                        if (
                            desc is not None
                            and prev_desc is not None
                            and desc != prev_desc
                        ):
                            drift.append(
                                _core.Drift(
                                    str(p),
                                    "check.setid-collision",
                                    f"setid {sid} conflicts with {_finding_rel_path(repo_root, prev_path)} (descriptive: {prev_desc!r} vs {desc!r})",
                                )
                            )
                    else:
                        seen_sets[set_key] = (desc, str(p))

    drift.extend(_check_identity_slots(records, repo_root))
    return drift


# --------------------------------------------------------------------------------------
# Artifact lifecycle placement (IPD 28kuz-vuy67, backlog 67xev-kus36)
# --------------------------------------------------------------------------------------

_LIFECYCLE_PLACEMENT_RULE = "check.lifecycle-placement-conflict"


class PlacementIdentity(NamedTuple):
    """An artifact identity key (either declared-id or filename stem)."""

    kind: str  # "declared-id" or "stem"
    value: str


class PlacementLocation(NamedTuple):
    """An artifact location: path, its lifecycle bucket, and its declared status."""

    path: str
    bucket: str
    status: str


def _extract_lifecycle_bucket(
    path: Path | str,
) -> Tuple[Optional[str], Optional[str]]:
    """Return (record_type, bucket) if path sits under a lifecycle directory of a supported type.

    Covers exactly the four types with lifecycle subdirectories in
    `lifecycle_dirs.LIFECYCLE_SUBDIRS`: plans, specs, backlog, prompts.
    Flat types (research, walkthroughs, roadmaps, releases) return (None, None).
    Shard-safe: resolves to the first component under the type root (e.g. executed/202609/x.ipd.md -> executed).
    """
    parts = Path(path).parts
    for r_type, subdirs in _LD.LIFECYCLE_SUBDIRS.items():
        if r_type in parts:
            indices = [i for i, part in enumerate(parts) if part == r_type]
            for idx in indices:
                if idx + 1 < len(parts):
                    cand = parts[idx + 1]
                    if cand in subdirs:
                        return r_type, cand
    return None, None


def find_lifecycle_placement_conflicts(
    records: Iterable[Tuple[Path | str, Optional[str]] | Path | str],
) -> Dict[PlacementIdentity, List[PlacementLocation]]:
    """Find artifact identities occupying more than one lifecycle location.

    Pure reader: does NO filesystem I/O and emits NO Drift findings. Can be called
    directly on synthetic path strings or enumerations from `git ls-tree`.

    Records are tuples of `(path, text_or_None)` or bare `path` strings.
    If `text` is None (or omitted), declared `- Id:` extraction is skipped and that record
    contributes only its filename stem key. Callers passing no text get stem-keyed answers
    only (sufficient for git ls-tree enumerations where stems are unique).

    Keys on both the declared `- Id:` (via `_read_declared_id`) and the filename stem,
    recording which key fired (`kind='declared-id'` or `kind='stem'`).
    Covers exactly the four types with lifecycle subdirectories (`lifecycle_dirs.LIFECYCLE_SUBDIRS`:
    plans, specs, backlog, prompts); flat types (research, walkthroughs, roadmaps, releases)
    have no lifecycle subdirectories and are skipped because more than one lifecycle location
    is undefined where there is only one location.

    Bucket resolution is shard-safe: resolves to the first component under the type root
    rather than reading parent directory name, so `executed/202609/x.ipd.md` resolves to
    bucket `executed` and not `202609`. Each type's bucket vocabulary comes from
    `LIFECYCLE_SUBDIRS[type]` rather than a plan-shaped literal.
    """

    class _Item(NamedTuple):
        path_str: str
        record_type: str
        bucket: str
        status: str
        declared_id: Optional[str]
        stem: str

    from agent_workflows import artifact_meta as _meta

    items: List[_Item] = []
    for rec in records:
        if isinstance(rec, (tuple, list)):
            p = rec[0]
            text = rec[1] if len(rec) > 1 else None
        else:
            p = rec
            text = None

        p_str = str(p)
        r_type, bucket = _extract_lifecycle_bucket(p_str)
        if r_type is None or bucket is None:
            continue

        if text:
            st_obj = _meta.read_text(
                text, record_type=_meta._LEGACY_PLURAL_TO_TYPE.get(r_type, "ipd")
            )
            status = st_obj.status or ""
            declared_id = (
                st_obj.id6
                if (st_obj.id6 and _ARTIFACT_ID_RE.fullmatch(st_obj.id6))
                else None
            )
        else:
            status = ""
            declared_id = None
        stem = Path(p_str).name

        items.append(_Item(p_str, r_type, bucket, status, declared_id, stem))

    # Group by declared_id (across all lifecycle types)
    declared_id_groups: Dict[str, List[_Item]] = {}
    # Group by (record_type, stem)
    stem_groups: Dict[Tuple[str, str], List[_Item]] = {}

    for item in items:
        if item.declared_id:
            declared_id_groups.setdefault(item.declared_id, []).append(item)
        stem_groups.setdefault((item.record_type, item.stem), []).append(item)

    conflicts: Dict[PlacementIdentity, List[PlacementLocation]] = {}
    handled_paths: set = set()

    # Pass 1: declared-id conflicts across >1 lifecycle buckets
    for decl_id, group in sorted(declared_id_groups.items()):
        buckets = set(it.bucket for it in group)
        if len(buckets) > 1:
            ident = PlacementIdentity(kind="declared-id", value=decl_id)
            locs = sorted(
                [
                    PlacementLocation(
                        path=it.path_str, bucket=it.bucket, status=it.status
                    )
                    for it in group
                ],
                key=lambda loc: loc.path,
            )
            conflicts[ident] = locs
            for it in group:
                handled_paths.add(it.path_str)

    # Pass 2: stem conflicts across >1 lifecycle buckets
    for (r_type, stem), group in sorted(stem_groups.items()):
        buckets = set(it.bucket for it in group)
        if len(buckets) > 1:
            if all(it.path_str in handled_paths for it in group):
                continue
            ident = PlacementIdentity(kind="stem", value=stem)
            locs = sorted(
                [
                    PlacementLocation(
                        path=it.path_str, bucket=it.bucket, status=it.status
                    )
                    for it in group
                ],
                key=lambda loc: loc.path,
            )
            conflicts[ident] = locs

    return conflicts


def scan_lifecycle_placement_conflicts(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = True,
) -> Dict[PlacementIdentity, List[PlacementLocation]]:
    """Scan the repository for artifact identities occupying more than one lifecycle location.

    Gathers records across exactly the four types with lifecycle subdirectories
    (`lifecycle_dirs.LIFECYCLE_SUBDIRS`: plans, specs, backlog, prompts) using
    `_iter_type_files(..., include_retired=True)` so terminal locations are visible,
    and delegates to the pure core `find_lifecycle_placement_conflicts`.
    Returns facts (mapping of identity to locations) and emits no Drift.
    """
    repo_root = Path(repo_root)
    records: List[Tuple[Path, Optional[str]]] = []
    for record_type in _LD.LIFECYCLE_SUBDIRS:
        for p in _iter_type_files(
            repo_root,
            record_type,
            include_untracked=include_untracked,
            include_retired=True,  # always terminal-inclusive to see both locations
        ):
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                text = None
            records.append((p, text))
    return find_lifecycle_placement_conflicts(records)


@_with_scan_once
def check_lifecycle_placement(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = True,
) -> List[_core.Drift]:
    """Report an artifact identity present at more than one lifecycle location (IPD 28kuz-vuy67).

    Consumes `scan_lifecycle_placement_conflicts` facts and formats a `Drift` finding
    for each conflict. Names both paths, both buckets, and both statuses, identifying
    which copy is in a terminal directory when `run_selection_policy.is_in_terminal_directory`
    identifies one (excluding `reusable`, which is not a terminal state).
    """
    conflicts = scan_lifecycle_placement_conflicts(
        repo_root,
        include_untracked=include_untracked,
        include_retired=include_retired,
    )
    drift: List[_core.Drift] = []

    for identity, locations in conflicts.items():
        if len(locations) < 2:
            continue

        terminal_locs = [
            loc
            for loc in locations
            if _rsp.is_in_terminal_directory(loc.path) and loc.bucket != "reusable"
        ]
        non_terminal_locs = [loc for loc in locations if loc not in terminal_locs]

        terminal_clause = ""
        if len(terminal_locs) == 1 and non_terminal_locs:
            term = terminal_locs[0]
            stales = non_terminal_locs
            stale_str = ", ".join(
                f"'{_finding_rel_path(repo_root, s.path)}' in '{s.bucket}' (- Status: {s.status or 'unknown'})"
                for s in stales
            )
            terminal_clause = (
                f"'{_finding_rel_path(repo_root, term.path)}' is in terminal directory '{term.bucket}' "
                f"(- Status: {term.status or 'unknown'}); {stale_str} is stale."
            )
            recovery = (
                f"remove stale copy {', '.join(_finding_rel_path(repo_root, s.path) for s in stales)} "
                f"in favor of terminal {_finding_rel_path(repo_root, term.path)}"
            )
        else:
            loc_summary = " and ".join(
                f"{_finding_rel_path(repo_root, loc.path)} (bucket: {loc.bucket}, status: {loc.status or 'unknown'})"
                for loc in locations
            )
            recovery = f"resolve placement conflict between {loc_summary}"

        loc_header = " and ".join(
            f"{_finding_rel_path(repo_root, loc.path)} (status: {loc.status or 'unknown'})"
            for loc in locations
        )
        detail_parts = [
            f"'{_finding_rel_path(repo_root, loc.path)}' (bucket: {loc.bucket}, - Status: {loc.status or 'unknown'})"
            for loc in locations
        ]
        detail = (
            f"artifact identity '{identity.value}' ({identity.kind}) present at "
            f"multiple lifecycle locations: {', '.join(detail_parts)}."
        )
        if terminal_clause:
            detail += f" {terminal_clause}"

        observed = (
            f"identity '{identity.value}' ({identity.kind}) present in "
            f"{len(locations)} lifecycle buckets: "
            f"{', '.join(sorted(set(loc.bucket for loc in locations)))}"
        )
        required = (
            f"identity '{identity.value}' must occupy at most one lifecycle directory"
        )

        drift.append(
            enrich_drift(
                _core.Drift(loc_header, _LIFECYCLE_PLACEMENT_RULE, detail),
                observed=observed,
                required=required,
                recovery=recovery,
            )
        )

    return drift


# --------------------------------------------------------------------------------------
# Setid LENGTH (catalog I-17, spec `53kus-woy60` N8), setidlen `90noc-joc23` E-04
# --------------------------------------------------------------------------------------

_SETID_LENGTH_WARN_RULE = "check.setid-length-warn"
_SETID_LENGTH_ERROR_RULE = "check.setid-length-error"
_SETID_MNEMONIC_RULE = "check.setid-mnemonic"

#: An artifact's own compact `YYYYMMDD` date, taken from the leading date segment of its FILENAME.
_ARTIFACT_DATE_RE = _re.compile(r"\A(\d{8})-")


def _artifact_compact_date(path: Path, text: str = "") -> Optional[str]:
    """The artifact's OWN date as compact ``YYYYMMDD``, from its filename, else its `- Date:`, else None.

    THE FILENAME FIRST, DELIBERATELY. Every artifact type in this repository leads with `YYYYMMDD-`,
    and the two shipped cutover precedents both read a per-artifact date rather than a per-topic one
    (`_spec_requires_id6` reads the filename's leading date; `carrier_severity_for_plan` reads the
    plan's own `- Date:`). The `- Date:` fallback exists for a legitimately unusual name.

    WHY PER-ARTIFACT AT ALL (plan `90noc-joc23` OQ-04): "the setid's date" is NOT a quantity that exists.
    A setid is a SHARED label and spans artifacts with different dates (measured:
    `backlog-medhigh-260819` spans 8 artifacts, `assess-documentation` 6, `agent-comms-broker` 3). A
    finding is always LOCATED AT A FILE, so the file's own date is the only well-defined boundary
    input. The intended consequence is that one long setid is grandfathered on an old artifact and
    refused on a new one.
    """
    m = _ARTIFACT_DATE_RE.match(path.name)
    if m is not None:
        return m.group(1)
    if text:
        return _plan_date_compact(text)
    return None


def _filename_setid(name: str) -> Optional[str]:
    """The setid segment of a clustered filename, or None for a name with no clustered setid slot.

    Excludes the legacy ``YYYYMMDD-HHMM-NN-<slug>`` form, whose 4-digit HHMM occupies the setid
    position without being one (the same discriminator `_identity_slot_token` applies, for the same
    reason: reading `2147` as a setid would invent findings on legacy names).
    """
    m = _naming.parse_clustered(name)
    if not m or _HHMM_RE.match(m.group("set")):
        return None
    return m.group("set")


LIFECYCLE_POLICY_CONFIG_INVALID_RULE = "check.lifecycle-policy-config-invalid"


def check_lifecycle_automation_policy_config(repo_root: Path) -> List[_core.Drift]:
    """One error per reason the configured `lifecycle_automation_policy` cannot be honored (lifepol `73gon-zom99` E-04).

    Delegates to `config.read_lifecycle_automation_policy`, the same reader every setter consults, so
    `aw check` and the setters cannot disagree about whether the policy is valid. An absent key, or a
    valid one, yields no findings.
    """
    from agent_workflows import config as _cfg

    result = _cfg.read_lifecycle_automation_policy(repo_root)
    source = result.source or ".aw/config/project.json"
    return [
        _core.Drift(
            f"{source}: {err.location}",
            LIFECYCLE_POLICY_CONFIG_INVALID_RULE,
            f"{err.code}: {err.message}",
        )
        for err in result.errors
    ]


def check_setid_length(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
    strict: Optional[bool] = None,
) -> List[_core.Drift]:
    """Setid LENGTH across every SUPPORTED type: warn over 14, refuse over 24 (catalog I-17).

    Runs ONCE over every type (like `check_collisions`) rather than per type, because the policy is
    repository-wide and a per-type fan-out would report one artifact's setid once per type it happens
    to be enumerated under.

    BOTH THE DECLARED AND THE FILENAME SETID ARE JUDGED, and they are judged as ONE finding per
    artifact, not two. An artifact normally carries the same token in both places; when it carries a
    long token in either, that is one defect about one file. Reporting it twice would double the count
    for a single fix. The DECLARED `- Set:` wins when both are present and differ, because that is the
    authoritative declaration (`check.setid-collision` reads the same field through `_parse_setid`).

    GRANDFATHERING IS PER ARTIFACT AND FAIL-OPEN, via `config.get_setid_policy`: an artifact dated
    before this repository's `cutovers.setid_length` boundary yields NOTHING, and a repository with NO
    boundary (the resolver's documented tier-3 `None`) yields nothing at all. That is why registering
    `setid_length` in `KNOWN_FEATURE_CUTOVERS` is load-bearing rather than cosmetic: without it the
    `error` tier is unreachable and this rule ships as decoration. ``strict`` (project policy
    `setids.strict`, or `aw check --strict-setid-length`) removes the grandfathering and applies the
    rules to every artifact, including history.

    MEASURED EXPECTATION AT EXECUTION (2026-09-23): 749 unique declared setids, 713 at <= 14, 36 in
    the 15-24 band, 0 over 24, all 36 pre-cutover. So a correct implementation adds ZERO findings to
    `aw check all` on this corpus, and a nonzero delta is a defect in this function rather than a
    discovery about the tree.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import config as _config

    repo_root = Path(repo_root)
    policy = _config.get_setid_policy(repo_root)
    if strict:
        policy = _config.SetidPolicy(
            warn_length=policy.warn_length,
            max_length=policy.max_length,
            strict=True,
            cutover_date=policy.cutover_date,
        )

    drift: List[_core.Drift] = []
    seen: set = set()
    for record_type in SUPPORTED:
        meta_type = _meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
        state_map = _meta_state_map(repo_root, meta_type) if meta_type else {}
        for p in _iter_type_files(
            repo_root,
            record_type,
            include_untracked=include_untracked,
            include_retired=include_retired,
        ):
            try:
                key = str(p.resolve())
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            st_obj, text = _meta_state_for_cached_path(
                p, state_map, record_type=meta_type or "ipd"
            )
            if st_obj is None:
                continue
            declared = st_obj.legacy_raw_set
            setid = declared or _filename_setid(p.name)
            if not setid:
                continue
            tier = policy.tier_for(setid)
            if tier is None:
                continue
            if declared and record_type == "research":
                if text is None:
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        text = ""
                if text.startswith("---"):
                    # Preserve _parse_setid bullet-only parity on YAML-envelope research records.
                    declared = None
                    setid = _filename_setid(p.name)
                    if not setid:
                        continue
                    tier = policy.tier_for(setid)
                    if tier is None:
                        continue
            compact_date = _artifact_compact_date(p)
            if compact_date is None:
                if text is None:
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        text = ""
                compact_date = _artifact_compact_date(p, text)
            if not policy.applies_to_artifact_date(compact_date):
                continue
            where = "declared `- Set:`" if declared else "filename setid segment"
            if tier == "error":
                rule = _SETID_LENGTH_ERROR_RULE
                detail = (
                    f"setid {setid!r} is {len(setid)} characters, over the {policy.max_length}"
                    f"-character maximum ({where})"
                )
                required = f"a setid of at most {policy.max_length} characters (<= {policy.warn_length} preferred)"
            else:
                rule = _SETID_LENGTH_WARN_RULE
                detail = (
                    f"setid {setid!r} is {len(setid)} characters, over the preferred "
                    f"{policy.warn_length}-character length ({where})"
                )
                required = f"a setid of at most {policy.warn_length} characters (preferred); over {policy.max_length} is refused"
            drift.append(
                enrich_drift(
                    _core.Drift(str(p), rule, detail),
                    observed=f"setid {setid!r} ({len(setid)} characters)",
                    required=required,
                    recovery=(
                        f"aw group {record_type} {setid} --set <shorter-setid> --rename --apply"
                    ),
                )
            )
    return drift


def _filename_setid_any(name: str) -> Optional[str]:
    """Return the filename `<setid>` for closed-facet or research clustered names, skipping HHMM."""
    setid = _filename_setid(name)
    if setid:
        return setid
    m = _naming.parse_clustered_prefix(name)
    if not m or _HHMM_RE.match(m.group("set")):
        return None
    return m.group("set")


def _filename_id_any(name: str) -> Optional[str]:
    """Return the filename `<id>` slot for closed-facet or research clustered names."""
    m = _naming.parse_clustered(name)
    if m and not _HHMM_RE.match(m.group("set")):
        return m.group("id6")
    m = _naming.parse_clustered_prefix(name)
    if m and not _HHMM_RE.match(m.group("set")):
        return m.group("id6")
    return None


def _extract_target_artifact_id(raw: Any) -> Optional[str]:
    """Extract a canonical artifact ID from a walkthrough ``target_id`` field (bare or markdown link)."""
    if not isinstance(raw, str):
        return None
    val = raw.strip()
    if not val:
        return None
    direct = _core.normalize_artifact_id_lookup(val)
    if direct is not None:
        return direct
    extracted = _core.iter_artifact_ids_in_text(val)
    if extracted:
        return extracted[0]
    return None


def _mnemonic_setid_violation(
    setid: str,
    *,
    own_id: Optional[str],
    issued_ids: set,
) -> Optional[str]:
    """Return a non-mnemonic violation reason for ``setid``, or None if valid (ignoring length)."""
    if _core.is_valid_id10(setid):
        return f"setid {setid!r} matches the id10 artifact id format"
    if not _naming.MNEMONIC_SETID_RE.match(setid):
        return (
            f"setid {setid!r} must start with a lowercase ASCII letter and contain only "
            "lowercase ASCII letters, digits, and single internal hyphens"
        )
    if own_id and setid == own_id:
        return f"setid {setid!r} equals the artifact's own id"
    if setid in issued_ids:
        return f"setid {setid!r} matches an issued repository artifact id"
    return None


def check_setid_mnemonic(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Enforce post-cutover mnemonic ``<setid>`` rules across all types and reviews (spec ``76yeh-wib20`` R2).

    Keyed on ``cutovers.mnemonic_setid`` via ``config.resolve_cutover_date(..., compact=True)``:
    - Fails open (zero findings) when ``cutovers.mnemonic_setid`` is unstamped.
    - Grandfathers pre-cutover artifacts (artifact date ``< cutover_date``) carrying legacy
      six-character ID-shaped or digit-leading kebab ``<setid>`` values.
    - Exempts post-cutover derived companion records (``.review.md`` records and walkthroughs whose
      ``subject`` / ``target_id`` resolves to a grandfathered pre-cutover artifact carrying that
      same ``<setid>``, spec ``76yeh-wib20`` R2.6).
    - Reads both log-backed ``st_obj.set_id`` / ``st_obj.legacy_raw_set`` and filename ``<setid>``.
    - Flags post-cutover non-letter-first, invalid-syntax, ``id10``-shaped, own-ID, and
      issued-artifact-ID ``<setid>`` values without double-reporting pure length findings already
      owned by ``check.setid-length-warn`` / ``check.setid-length-error``.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import config as _config
    from agent_workflows import review_findings as _rf

    repo_root = Path(repo_root)
    cutover_date = _config.resolve_cutover_date(
        repo_root, "mnemonic_setid", compact=True
    )
    if cutover_date is None:
        return []

    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])

    # Collect repository-wide issued artifact IDs and subject (set_id, compact_date) metadata
    # including retired/terminal records so post-cutover companion records targeting pre-cutover
    # executed/implemented artifacts inherit grandfathering accurately.
    issued_ids: set = set()
    subject_info: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    walkthrough_targets: Dict[str, Optional[str]] = {}
    _core._scan_meta_dir_ids(records_root / "meta", issued_ids)

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        try:
            all_rows = _meta.query(project_context=ctx, include_fields=True).rows
        except Exception:
            all_rows = []
        for row in all_rows:
            rid = getattr(row, "id6", None)
            if not (isinstance(rid, str) and _core.is_valid_artifact_id(rid)):
                continue
            if getattr(row, "id_derived", False):
                continue
            issued_ids.add(rid)
            r_fields = getattr(row, "fields", None) or {}
            if getattr(row, "type", None) == "walkthrough":
                walkthrough_targets[rid] = _extract_target_artifact_id(
                    r_fields.get("target_id")
                )
            r_path = getattr(row, "path", None) or ""
            r_name = Path(r_path).name if r_path else ""
            r_set = (
                getattr(row, "set_id", None)
                or getattr(row, "legacy_raw_set", None)
                or (_filename_setid_any(r_name) if r_name else None)
            )
            r_date: Optional[str] = None
            if r_name:
                m_d = _ARTIFACT_DATE_RE.match(r_name)
                if m_d is not None:
                    r_date = m_d.group(1)
            if r_date is None:
                r_date = getattr(row, "created_day", None)
            if r_date is None:
                c_at = getattr(row, "created_at", None)
                if isinstance(c_at, str) and len(c_at) >= 10:
                    r_date = c_at[:10]
            subject_info[rid] = (r_set, _naming._normalize_compact_date(r_date))

        type_state_maps: Dict[str, Dict[Path, Any]] = {}
        for record_type in SUPPORTED:
            meta_type = _meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
            state_map = _meta_state_map(repo_root, meta_type) if meta_type else {}
            type_state_maps[record_type] = state_map
            for p in _iter_type_files(
                repo_root,
                record_type,
                include_untracked=include_untracked,
                include_retired=True,
            ):
                st_obj, text = _meta_state_for_cached_path(
                    p, state_map, record_type=meta_type or "ipd"
                )
                own_id: Optional[str] = None
                if (
                    st_obj is not None
                    and st_obj.id6
                    and not getattr(st_obj, "id_derived", False)
                    and _core.is_valid_artifact_id(st_obj.id6)
                ):
                    own_id = st_obj.id6
                if own_id is None:
                    fn_id = _filename_id_any(p.name)
                    if fn_id and _core.is_valid_artifact_id(fn_id):
                        own_id = fn_id
                if own_id:
                    issued_ids.add(own_id)
                    if own_id not in subject_info:
                        art_set = (
                            (getattr(st_obj, "set_id", None) if st_obj else None)
                            or (
                                getattr(st_obj, "legacy_raw_set", None)
                                if st_obj
                                else None
                            )
                            or _filename_setid_any(p.name)
                        )
                        art_date = _artifact_compact_date(p)
                        if art_date is None:
                            if st_obj is not None and getattr(
                                st_obj, "created_day", None
                            ):
                                art_date = _naming._normalize_compact_date(
                                    st_obj.created_day
                                )
                            else:
                                if text is None:
                                    try:
                                        text = p.read_text(encoding="utf-8")
                                    except OSError:
                                        text = ""
                                art_date = _artifact_compact_date(p, text)
                        subject_info[own_id] = (
                            art_set,
                            _naming._normalize_compact_date(art_date),
                        )

        def _is_grandfathered_companion(
            subject_id: Optional[str], cand_set: str
        ) -> bool:
            if not subject_id or not cand_set:
                return False
            info = subject_info.get(subject_id)
            if info is None:
                return False
            subj_set, subj_date = info
            if not subj_set or subj_set != cand_set:
                return False
            return _naming.is_grandfathered_legacy_setid(
                subj_set, subj_date, cutover_date
            )

        drift: List[_core.Drift] = []
        seen: set = set()

        for record_type in SUPPORTED:
            meta_type = _meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
            state_map = type_state_maps.get(record_type, {})
            for p in _iter_type_files(
                repo_root,
                record_type,
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    key = str(p.resolve())
                except OSError:
                    continue
                if key in seen:
                    continue
                seen.add(key)
                st_obj, text = _meta_state_for_cached_path(
                    p, state_map, record_type=meta_type or "ipd"
                )
                if st_obj is None:
                    continue

                declared = getattr(st_obj, "set_id", None) or getattr(
                    st_obj, "legacy_raw_set", None
                )
                fname_set = _filename_setid_any(p.name)
                candidates: List[Tuple[str, str]] = []
                if declared:
                    candidates.append((str(declared), "declared set metadata"))
                if fname_set and fname_set != declared:
                    candidates.append((fname_set, "filename setid segment"))
                if not candidates:
                    continue

                own_id = (
                    st_obj.id6
                    if st_obj.id6
                    and not getattr(st_obj, "id_derived", False)
                    and _core.is_valid_artifact_id(st_obj.id6)
                    else _filename_id_any(p.name)
                )

                compact_date = _artifact_compact_date(p)
                if compact_date is None and getattr(st_obj, "created_day", None):
                    compact_date = _naming._normalize_compact_date(st_obj.created_day)
                if compact_date is None:
                    c_at = getattr(st_obj, "created_at", None)
                    if isinstance(c_at, str) and len(c_at) >= 10:
                        compact_date = _naming._normalize_compact_date(c_at[:10])
                if compact_date is None:
                    if text is None:
                        try:
                            text = p.read_text(encoding="utf-8")
                        except OSError:
                            text = ""
                    compact_date = _artifact_compact_date(p, text)

                wt_target_id: Optional[str] = None
                if record_type == "walkthroughs":
                    if own_id and own_id in walkthrough_targets:
                        wt_target_id = walkthrough_targets[own_id]
                    if wt_target_id is None:
                        raw_target = (getattr(st_obj, "fields", None) or {}).get(
                            "target_id"
                        )
                        wt_target_id = _extract_target_artifact_id(raw_target)
                    if wt_target_id is None:
                        if text is None:
                            try:
                                text = p.read_text(encoding="utf-8")
                            except OSError:
                                text = ""
                        wt_parsed = _meta.read_text(text, record_type="walkthrough")
                        wt_target_id = _extract_target_artifact_id(
                            (wt_parsed.fields or {}).get("target_id")
                        )

                for cand_set, where in candidates:
                    reason = _mnemonic_setid_violation(
                        cand_set, own_id=own_id, issued_ids=issued_ids
                    )
                    if reason is None:
                        continue
                    if _naming.is_grandfathered_legacy_setid(
                        cand_set, compact_date, cutover_date
                    ):
                        continue
                    if record_type == "walkthroughs" and _is_grandfathered_companion(
                        wt_target_id, cand_set
                    ):
                        continue
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                str(p),
                                _SETID_MNEMONIC_RULE,
                                f"{reason} ({where})",
                            ),
                            observed=f"setid {cand_set!r}",
                            required=(
                                "a letter-first lowercase mnemonic setid not matching "
                                "any artifact id"
                            ),
                            recovery=(
                                f"aw group {record_type} {own_id or cand_set} "
                                "--set <mnemonic-setid> --rename --apply"
                            ),
                        )
                    )
                    break

        ignored_dirs = _core.get_ignored_dirs(repo_root)
        for p in _rf.iter_review_files(repo_root):
            if _core.is_ignored_path(p, repo_root, ignored_dirs):
                continue
            try:
                key = str(p.resolve())
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            fname_set = _filename_setid(p.name)
            if not fname_set:
                continue
            reason = _mnemonic_setid_violation(
                fname_set, own_id=None, issued_ids=issued_ids
            )
            if reason is None:
                continue
            compact_date = _artifact_compact_date(p)
            if _naming.is_grandfathered_legacy_setid(
                fname_set, compact_date, cutover_date
            ):
                continue
            try:
                rev_text = p.read_text(encoding="utf-8")
            except OSError:
                rev_text = ""
            subject_id = _meta.read_review_subject_id(rev_text) or _filename_id_any(
                p.name
            )
            if _is_grandfathered_companion(subject_id, fname_set):
                continue
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(p),
                        _SETID_MNEMONIC_RULE,
                        f"{reason} (filename setid segment)",
                    ),
                    observed=f"setid {fname_set!r}",
                    required=(
                        "a letter-first lowercase mnemonic setid (or the grandfathered "
                        "pre-cutover subject's setid)"
                    ),
                    recovery=(
                        "rename the review record to match a valid mnemonic setid"
                    ),
                )
            )
    return drift


def _fenced_line_numbers(text: str) -> set:
    """1-based numbers of every line inside (or opening/closing) a fenced code block.

    Delegates to ``ipd_lint._fence_step`` so this helper and the IPD structural reader agree
    on CommonMark fence rules: a fence closes only on a line using the same fence character
    (backtick or tilde) with run length greater than or equal to the opening fence length
    and no trailing info string.
    """
    from agent_workflows import ipd_lint as _lint

    out: set = set()
    fence_char = ""
    fence_len = 0
    for i, raw in enumerate(text.splitlines(), start=1):
        is_delim = False
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _lint._fence_step(
                raw, fence_char, fence_len
            )
        if is_delim or fence_char:
            out.add(i)
    return out


def check_id_outside_metadata_region(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Report a metadata-shaped ``- Id: <id6>`` line found OUTSIDE a record's METADATA REGION.

    THE COMPANION TO BOUNDING THE READERS, AND THE REASON BOTH SHIP TOGETHER (IPD ``66vip-yit47`` E-05,
    maintainer ruling 2026-09-05 "fix AND warn"). Bounding identity extraction to the metadata region
    stops a quoted example block from CLAIMING an id6; on its own, though, it also makes such a line
    invisible. That silence is only correct for one of the two things an out-of-region ``- Id:`` can
    be:

    * a QUOTATION - legitimate cited content, which a repository documenting its own metadata format
      produces by design, and which must NOT be mangled (the fix belongs in the reader, never in the
      document); or
    * a MISPLACED DECLARATION - a record whose real identity sits below its first ``##`` heading,
      where no reader will ever look, so the record is effectively identity-less.

    This rule cannot yet tell them apart, which is exactly why it is ``info``-severity: it makes the
    ambiguity VISIBLE and COUNTABLE without failing a tree for correct behavior. See the registry
    entry for the measurement behind that severity (``warning`` fails the gate; only ``info`` does
    not).

    IT FIRES ON THE SHAPE, NEEDING NO COLLIDING COUNTERPART, which is what makes it strictly stronger
    than the collision rules for this defect class. ``check.id6-collision`` can only speak when TWO
    sides are scannable, so a lone document quoting an id6 whose owner is retired, or quoting an id6
    that exists nowhere at all, produces no collision finding; this rule still reports it.
    """

    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    for record_type in SUPPORTED:
        for p in _iter_type_files(
            repo_root,
            record_type,
            include_untracked=include_untracked,
            include_retired=include_retired,
        ):
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            region_len = len(_metadata_region(text))
            fenced = _fenced_line_numbers(text)
            offset = 0
            for line_no, raw_line in enumerate(text.splitlines(keepends=True), start=1):
                line_start = offset
                offset += len(raw_line)
                if line_start < region_len:
                    continue
                # A line inside a fenced code block is a QUOTATION by construction (the fence is the
                # author saying "this is an example"), so it can never be a misplaced declaration.
                # Skipping it leaves this rule reporting only the genuinely ambiguous case.
                if line_no in fenced:
                    continue
                stripped = raw_line.rstrip("\r\n")
                if not stripped.startswith("- Id:"):
                    continue
                cand = stripped[len("- Id:") :].strip()
                if not _ARTIFACT_ID_RE.fullmatch(cand):
                    continue
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            str(p),
                            "check.id6-outside-metadata-region",
                            f"`- Id: {cand}` at line {line_no} is outside the metadata region",
                        ),
                        observed=(
                            f"a metadata-shaped `- Id: {cand}` line appears at line {line_no}, "
                            "after this record's metadata region ends"
                        ),
                        required=(
                            "a record declares its identity ONLY in its metadata region (the bullet "
                            "block before the first `##` heading, or the leading `---` fence), so an "
                            "`- Id:` outside it is read by NO identity reader"
                        ),
                        recovery=(
                            "if this is a QUOTED example, no action is needed (it is correctly "
                            "ignored); if it is this record's real identity, move it into the "
                            "metadata region"
                        ),
                    )
                )
    return drift


def _check_identity_slots(
    records: List[tuple], repo_root: Optional[Path] = None
) -> List[_core.Drift]:
    """Validate the filename identity-slot id6 invariant (D140) over pre-gathered file records.

    ``records`` is a list of ``(path_str, declared_id_or_None, slot_id6_or_None)``. Returns
    ``check.id6-identity-slot`` Drift for each file whose filename identity slot holds an id6 that
    is not that file's own unique identity. See ``check_collisions`` for the precise (a)/(b) rule.

    THE INPUT CORPUS IS TERMINAL-INCLUSIVE BY CONTRACT (backlog 27jaf-mik88, collpop 79zef-men57).
    ``records`` must never be given a liveness-filtered list. An executed artifact's id6 is
    permanently cited across the repository (in Item-Dependencies, From-Backlog, From-Spec,
    review names, and commit history), so an identity slot reusing an executed artifact's id6
    collides with a permanently cited handle and breaks single-handle lookup (for example
    ``aw find <id6>``), the exact reason ``check.id6-collision`` already consumes terminal
    records. The caller (``check_collisions``) enforces this by enumerating all supported types
    with ``include_retired=True`` unconditionally and appending to ``records`` unguarded, while
    only the subsequent setid pass consults ``caller_visible``. This invariant is pinned by the
    two terminal-fixture regression rows in ``tests/test_check_engine.py::CollisionTests``
    (covering a retired owner and a retired violator) and by
    ``tests/test_collision_population_parity.py`` (noting that the latter's own parity assertions
    survive the regression because both surfaces regress together, so the ``CollisionTests``
    rows are the primary defence).

    THIS RULE IS DELIBERATELY BLIND TO THE DECLARED-DUPLICATE SHAPE, AND THAT IS NOT A GAP TO CLOSE
    HERE (IPD ``33tem-rom28`` E-03, OQ-01). Two files of DIFFERENT types that both DECLARE and both SLOT
    the same id6 produce ZERO findings from this function, by construction: rule (a) compares each
    file's slot against its OWN declared Id and both agree, and rule (b) is skipped for any file that
    declares an Id. Verified by direct call on exactly that synthetic pair.

    THE FACT IS NOT UNDETECTED, IT IS DETECTED ELSEWHERE. ``check_collisions``'s ``seen_ids`` pass
    reports that same pair as ONE ``check.id6-collision``, which is the correct and sufficient
    finding. The reason the live instance went unseen was never a missing rule: it was the retired
    filter (fixed by E-05, so the id6 pass now enumerates terminal artifacts) and an unbounded
    identity parser reading a ``- Id:`` out of quoted PROSE (owned by IPD ``66vip-yit47``).

    SO DO NOT "FIX" THIS BY ADDING A DECLARED-DUPLICATE CASE HERE. Doing so would emit
    ``check.id6-collision`` AND ``check.id6-identity-slot`` for one fact, handing an operator two
    findings and two remedies for a single problem. If you are here because a declared duplicate felt
    unreported, check whether you are looking at the DEFAULT sweep's output from before E-05.
    """
    drift: List[_core.Drift] = []
    # The set of all frontmatter-declared ids drives the real-id6 discriminator (a slot token that
    # is some file's declared Id is definitely a real id6; a slug word like "assess" is not).
    declared_ids = {declared_id for _p, declared_id, _s in records if declared_id}

    # Who OWNS each REAL id6? A file owns an id6 if it DECLARES it in frontmatter (declared_id), or -
    # for the sole-holder test - carries it as a REAL id6 in its own identity slot. Build both.
    declared_owner: Dict[str, str] = {}
    slot_holders: Dict[str, List[str]] = {}
    for path_str, declared_id, slot_id6 in records:
        if declared_id:
            # First declarer wins as the canonical owner (the id6-collision check above already
            # flags a second declarer); we only need one owner name for the message.
            declared_owner.setdefault(declared_id, path_str)
        if slot_id6 and _is_real_id6(slot_id6, declared_ids):
            slot_holders.setdefault(slot_id6, []).append(path_str)

    for path_str, declared_id, slot_id6 in records:
        if slot_id6 is None:
            continue  # legacy / no identity slot -> exempt
        if declared_id is not None:
            # Rule (a): the slot must equal the file's own declared identity. A file that DECLARES
            # an Id asserts a clustered identity, so its slot is compared unconditionally (the slot
            # token need not independently "look like" a real id6 - the declared Id proves intent).
            if slot_id6 != declared_id:
                owner = declared_owner.get(slot_id6)
                owner_str = (
                    f"; id6 {slot_id6} is owned by {_finding_rel_path(repo_root, owner)}"
                    if owner and owner != path_str
                    else ""
                )
                drift.append(
                    _core.Drift(
                        path_str,
                        "check.id6-identity-slot",
                        f"filename identity-slot id6 {slot_id6} != this file's declared Id {declared_id}{owner_str}",
                    )
                )
        else:
            # Rule (b): no declared Id -> the slot id6 must be owned by NO ONE else (neither another
            # file's declared Id nor another file's slot). This is the 65seb-xud22 reuse case. Guard with
            # the real-id6 discriminator so a legacy name whose slug's first word happens to match
            # [0-9a-z]{6} (e.g. "assess"/"agents") is NOT mass-flagged.
            if not _is_real_id6(slot_id6, declared_ids):
                continue
            owner = declared_owner.get(slot_id6)
            other_slot_holders = [
                h for h in slot_holders.get(slot_id6, []) if h != path_str
            ]
            if owner is not None and owner != path_str:
                drift.append(
                    _core.Drift(
                        path_str,
                        "check.id6-identity-slot",
                        f"filename identity-slot id6 {slot_id6} is another file's identity (declared by {_finding_rel_path(repo_root, owner)}); this file declares no Id",
                    )
                )
            elif other_slot_holders:
                drift.append(
                    _core.Drift(
                        path_str,
                        "check.id6-identity-slot",
                        f"filename identity-slot id6 {slot_id6} is also in the identity slot of {_finding_rel_path(repo_root, other_slot_holders[0])}; this file declares no Id",
                    )
                )
    return drift


# ======================================================================================
# findtier Order 02 (`35gic-teh45`): the declared-identity-absent-from-filename ADVISORY.
#
# WHY THIS EXISTS. `aw find` cannot trust a filename to carry a record's identity, so it keeps a
# mandatory CONTENT fallback that opens every record. That fallback can only ever be retired on
# EVIDENCE that the set of records whose filename omits their declared identity is small and not
# growing - and nothing counted that set. This report is that count. It is ADVISORY by design and
# renames NOTHING: every rename here is a maintainer call per record (see the RuleSpec comment).
#
# THE EXTEND-VERSUS-ADD DECISION (E-06), recorded here because a second identity comparator is the
# defect `check.id6-identity-slot` was written to avoid. That rule ALREADY enforces this rule's
# modern case - "if the file declares a frontmatter `- Id:`, its slot id6 must equal it" - but only
# for a filename whose slot PARSES as a real id6, so a legacy `YYYYMMDD-HHMM-NN-<slug>` name with no
# slot at all is exempt BY CONSTRUCTION. Measured at authoring on this tree: that rule produced ZERO
# findings and covered ZERO of the ten records this report names. DECISION: ADD A SIBLING rather than
# extend it, for two reasons. (1) SEVERITY: `check.id6-identity-slot` is `error` and must stay so (a
# foreign id6 in an id6-bearing slot is a real defect); this population is grandfathered and must be
# `warning`, and one rule id cannot carry two severities without lying to every consumer keyed on it.
# (2) SUBJECT: that rule compares a filename SLOT against a declaration; this one reports a
# declaration that appears NOWHERE in the filename, including names that have no slot. The
# discriminator is REUSED, not reimplemented: `_classify_identity_record` calls the shared
# `_is_real_id6` for exactly the reason F-13 names - `parse_clustered` reports the legacy name
# `20260817-1357-01-assess-...` as conformant with `id6='assess'` and `_ID6_RE` accepts `assess`, so a
# comparator trusting the parsed slot would mis-bucket a real member as modern drift.
#
# FOUR BUCKETS, because the remedies differ completely and a single count would be actively
# misleading on its first run:
#
#   * LEGACY      - a pre-id6-grammar or grandfathered name. Rename is OPTIONAL, a maintainer call.
#   * ARTIFACT    - the declaration is a QUOTED EXAMPLE in the body, not this file's own metadata.
#                   The FILENAME IS CORRECT and no rename is ever suggested; the fix is in the
#                   reader (`71hig-qib87`/`66vip-yit47`). Detected BY POSITION, never by record type or field:
#                   measured members span research prompts, a research report, AND a spec, and reach
#                   both the `Id` and `Set` fields, so a type- or field-keyed test would miss them
#                   and send a maintainer to rename an `implemented` spec.
#   * NON-ID      - the declared value is not an identifier at all (measured: a spec declaring the
#                   literal `set: <terse-id>` inside an illustrative code block). No rename can
#                   satisfy it, so none is offered.
#   * DRIFT       - a MODERN clustered name whose metadata simply disagrees with it. This is a real
#                   defect rather than a grandfathering question, so it is reported distinctly.
# ======================================================================================

_IDENTITY_RULE = "check.identity-absent-from-name"

#: The report's stated purpose, emitted on every finding so a count with no purpose is not ignored.
_IDENTITY_PURPOSE = "this is the exception set that forces `aw find`'s content fallback; it is expected to shrink"

# BOTH front-matter dialects, because the corpus uses both: the bullet form on plans/specs/backlog
# and the YAML form on research records. Reading only one silently under-counts.
_IDENT_ID_YAML_RE = _re.compile(r"(?m)^id:[ \t]*(\S+)[ \t]*$")
_IDENT_SET_YAML_RE = _re.compile(r"(?m)^set:[ \t]*(.+?)[ \t]*$")

# The metadata region's terminators for a BULLET-dialect record: the first fenced block or the first
# `##` heading, whichever comes first. A YAML-dialect record's region is its `---` envelope.
_IDENT_FENCE_RE = _re.compile(r"(?m)^[ \t]{0,3}(?:```|~~~)")
_IDENT_H2_RE = _re.compile(r"(?m)^##[ \t]")

# A legal identifier token: kebab lowercase alphanumerics. Anything else (a placeholder like
# `<terse-id>`, whitespace, punctuation) is NOT an identifier and can never be satisfied by a rename.
_IDENT_TOKEN_RE = _re.compile(r"\A[a-z0-9][a-z0-9-]*\Z")

#: `aw rename` and `aw group` take a plural TYPE, and the suggested command must name the right one
#: or it is worse than no suggestion at all (the plan's F-10). The derived noun serves both `aw rename`
#: shapes (legacy and modern) as well as the Set-field `aw group ... --set <setid> --rename` shape.
#: A `.roadmap.md` may live in EITHER tree (`.aw/records/roadmaps/` or `.aw/records/research/`): its
#: location varies across the corpus, its addressable type follows its directory, and the noun is
#: therefore derived via containment in `selectors.record_dirs` rather than statically asserted.
#: This makes the hint correct for both filings without resolving the underlying records-taxonomy
#: question (whether a roadmap-kind document should live under `roadmaps/` or `research/`), which
#: remains open and is not decided here.
#: The `comms` and `reviews` types are absent because no `rename` or `group` route exists for them.
_IDENT_RENAME_TYPE = {
    "plans": "plans",
    "specs": "specs",
    "backlog": "backlog",
    "prompts": "prompts",
    "walkthroughs": "walkthroughs",
    "roadmaps": "roadmaps",
    "releases": "releases",
    "research": "research",
}


def _identity_metadata_region(text: str) -> str:
    """Return the leading METADATA REGION of a record's text: the part in which a `- Id:`/`set:`
    line is this file's OWN declaration rather than a quoted example.

    Two dialects, one rule. A record opening with a `---` line is YAML-envelope dialect and its
    region is that envelope (a record whose envelope never closes has NO metadata region, so nothing
    in it is read as a declaration). Otherwise the region runs from the start of the file to the
    first fenced code block or the first `##` heading, whichever comes first.

    THIS IS THE POSITIONAL TEST that makes the ARTIFACT bucket a class rather than a hardcoded list
    of filenames. Verified over the whole corpus at authoring: bounding the read this way preserves
    the declaration of 1171 of 1173 `Id`-declaring records and 1141 of 1146 `Set`-declaring ones,
    and the handful it drops are EXACTLY the quoted-example members - which is the point.

    NOTE the duplication this deliberately accepts: `66vip-yit47` (pending at authoring) owns a bounded
    identity reader for the RESOLVER. When it lands, this helper should DELEGATE to it rather than
    keep its own bound; until then a report that read whole files would carry a known-false finding
    on five records, which is worse than a bound that will be consolidated.
    """

    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        offset = len(lines[0])
        for line in lines[1:]:
            if line.strip() == "---":
                return text[: offset + len(line)]
            offset += len(line)
        return ""  # unterminated envelope: no trustworthy metadata region
    ends = [len(text)]
    for rx in (_IDENT_FENCE_RE, _IDENT_H2_RE):
        m = rx.search(text)
        if m is not None:
            ends.append(m.start())
    return text[: min(ends)]


def _identity_declared_values(text: str, record_type: Optional[str] = None):
    """Return ((id_value, id_in_region), (set_value, set_in_region)) for one record's text.

    Each value is the STRIPPED declared token (or None when the field is absent anywhere), and the
    flag says whether the declaration was found inside the metadata region. A value present in the
    full body but NOT in the region is a QUOTED EXAMPLE, which is what the ARTIFACT bucket reports.

    ``record_type`` accepts either a singular artifact type (for example ``"prompt"``) or a plural
    tree name (for example ``"prompts"``). When provided, this helper normalizes plural names
    through ``artifact_meta._LEGACY_PLURAL_TO_TYPE`` and forwards the result to
    ``artifact_meta.read_text`` so prompt HTML comment headers (``<!-- aw-prompt: ... -->`` and
    ``<!-- aw-managed-prompt: ... -->``) are parsed for prompt records. Omitting ``record_type``
    preserves ``artifact_meta.read_text``'s default ``"ipd"`` parsing.

    QUOTING IS NORMALIZED HERE, and the case is live rather than hypothetical: one tracked record
    declares ``- Set: `awoptimize` `` with backticks, so an un-normalized comparison invents drift on
    a correctly-named file. Values are compared STRIPPED of backticks and quotes.
    """

    from agent_workflows import artifact_meta as _meta

    region = _identity_metadata_region(text)
    reg_id: Optional[str] = None
    reg_set: Optional[str] = None
    if region:
        meta_type = (
            _meta._LEGACY_PLURAL_TO_TYPE.get(record_type, record_type)
            if record_type
            else None
        )
        st_reg = _meta.read_text(region, record_type=meta_type)
        raw_id = _meta_single_token((st_reg.fields or {}).get("id"))
        if raw_id:
            reg_id = raw_id.strip("`\"'") or None
        raw_set = st_reg.legacy_raw_set
        if raw_set:
            reg_set = raw_set.strip("`\"'") or None

    def _body_quote_scan(is_set: bool) -> Optional[str]:
        prefixes = ("- Set:", "set:") if is_set else ("- Id:", "id:")
        lines = text.splitlines()
        for pref in prefixes:
            for raw_line in lines:
                if not raw_line.startswith(pref):
                    continue
                rem = raw_line[len(pref) :].strip()
                if not rem:
                    continue
                if is_set:
                    head = rem.split("(")[0].strip()
                    tok = head.split()[0] if head.split() else ""
                else:
                    if len(rem.split()) != 1:
                        continue
                    tok = rem
                cleaned = tok.strip("`\"'") or None
                if cleaned:
                    return cleaned
        return None

    id_pair = (reg_id, True) if reg_id is not None else (_body_quote_scan(False), False)
    set_pair = (
        (reg_set, True) if reg_set is not None else (_body_quote_scan(True), False)
    )
    return id_pair, set_pair


def _identity_name_is_modern(
    filename: str, declared_ids: set, own_id: str | None
) -> bool:
    """True iff ``filename`` carries a REAL id6 in its clustered identity slot.

    Reuses the shared `_is_real_id6` discriminator rather than trusting the parsed slot, which is
    load-bearing and not tidiness: `artifact_naming.parse_clustered` reports the LEGACY name
    `20260817-1357-01-assess-bugs-leftover-remove-dataloss.ipd.md` as conformant with `id6='assess'`
    (six lowercase alphanumerics), so a comparator trusting the parse would call that legacy record
    MODERN and bucket it as genuine drift. The permissive parse is used so a research record's
    `.<model>.<kind>` facet (a closed-enum miss for `parse_clustered`) is still recognized as modern.

    ``own_id`` IS CONSULTED, and the case that forced it is measured rather than hypothetical. The
    shared discriminator answers "is this token some file's id6?", which is FALSE for a token that is
    nobody's - so a MODERN name carrying a typo'd slot (`...-01-slotaa-a.ipd.md` declaring
    `- Id: fmbbb1`) would be classified LEGACY and reported as a grandfathered name, when it is in
    fact the exact condition `check.id6-identity-slot` already reports as an ERROR. A file that
    DECLARES an id6 asserts a clustered identity, so its slot is trusted as an identity slot
    unconditionally - the same reasoning `_check_identity_slots`' rule (a) states for itself.
    """

    m = _naming.parse_uniform_permissive(filename)
    if m is None:
        return False
    if _HHMM_RE.match(m.group("set")):
        return False  # legacy YYYYMMDD-HHMM-NN-<slug>, whose HHMM mimics a setid
    if own_id is not None:
        return True
    return _is_real_id6(m.group("id6"), declared_ids)


def _identity_rename_hint(
    record_type: str,
    selector: str,
    field: str,
    modern: bool,
    path: Optional[Path] = None,
) -> str:
    """The exact `aw rename` a maintainer would run for one record, or "" when none applies.

    THE SELECTOR IS THE DECLARED id6 WHEREVER ONE EXISTS, not the filename, and that is the whole
    reason this helper exists rather than an f-string at the call site. Verified at authoring: `aw
    rename plans <legacy-filename> --to-id6` REFUSES with "no plan has Id '<filename>'" (the plans
    resolver is id-directed), while `aw rename plans <id6> --to-id6` resolves and prints the exact
    target name. A suggested command that refuses is worse than no suggestion (the plan's F-10), so a
    filename is only ever used when the record declares no id6 at all.

    `--to-id6` is the legacy-grammar conversion (it mints an id6 and injects it, reusing an existing
    `- Id:`); a MODERN name whose Set segment disagrees is re-clustered with `aw group ... --rename`
    instead, since the identity slot is already correct and only the cluster key is wrong.
    """

    rename_type = None
    if path is not None:
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path
        from agent_workflows import project_context

        repo_root = project_context.record_owner_root(resolved)
        if repo_root is None:
            curr = resolved if resolved.is_dir() else resolved.parent
            repo_root = curr
            for parent in [curr, *curr.parents]:
                if (
                    (parent / ".git").exists()
                    or (parent / ".aw").exists()
                    or (parent / ".agents").exists()
                ):
                    repo_root = parent
                    break
        from agent_workflows import selectors as _sel

        candidates = (
            ("roadmaps", "research") if record_type == "roadmaps" else (record_type,)
        )
        for candidate in candidates:
            if candidate not in _IDENT_RENAME_TYPE:
                continue
            for d in _sel.record_dirs(repo_root, candidate):
                try:
                    if resolved.is_relative_to(d.resolve()):
                        rename_type = candidate
                        break
                except (ValueError, OSError):
                    pass
            if rename_type is not None:
                break
    else:
        rename_type = _IDENT_RENAME_TYPE.get(record_type)

    if rename_type is None or not selector:
        return ""
    if not modern:
        return f"aw rename {rename_type} {selector} --to-id6 --apply"
    if field == "Set":
        return f"aw group {rename_type} {selector} --set <setid> --rename --apply"
    return f"aw rename {rename_type} {selector} --slug <slug> --apply"


def check_name_identity(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Report every record whose declared `- Id:` or `- Set:` is ABSENT from its own filename.

    ADVISORY (`warning`) and never a rename: see the block comment above for the four buckets, the
    positional artifact test, and the recorded extend-versus-add decision against
    `check.id6-identity-slot`.

    ``include_retired`` HONORS THE ENGINE'S ONE SCOPE CONTRACT rather than overriding it, and the
    consequence is important enough to state: most of this exception set is RETIRED (`executed/`
    plans and terminal specs), so the DEFAULT scope reports the LIVE members only - measured on this
    repository, 4 of 17 - and the FULL historical count needs `aw check --all` (or this function with
    ``include_retired=True``). Overriding the flag here was tried first and is WRONG: retirement
    filters visibility for the whole engine because AGENTS.md forbids editing a plan already in
    `executed/`, so a rule that ignored the flag would report findings whose remedy is not permitted
    on a scope the caller explicitly narrowed. THE COUNT IS STILL AVAILABLE, on one documented flag,
    which is a better trade than one rule with private scope semantics.
    """

    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    types = list(SUPPORTED.keys())
    if "research" not in types:
        types.append("research")

    # Pass 1: read every record once (log-backed state when cached, else full body AND bounded
    # region), so the discriminator below has the global set of declared ids the shared
    # `_is_real_id6` needs.
    scanned: List[tuple] = []
    seen: set = set()
    with _meta.ephemeral_if_uninitialized():
        for record_type in types:
            meta_type = _meta._LEGACY_PLURAL_TO_TYPE.get(record_type)
            state_map = (
                _meta_state_map(repo_root, meta_type, load_fields=True)
                if meta_type
                else {}
            )
            for p in _iter_type_files(
                repo_root,
                record_type,
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    resolved = p.resolve()
                    key = str(resolved)
                except OSError:
                    continue
                if key in seen:
                    continue
                seen.add(key)
                st_cached = state_map.get(p) or state_map.get(resolved)
                if st_cached is not None:
                    cached_id = (
                        st_cached.id6
                        if (
                            st_cached.id6
                            and not getattr(st_cached, "id_derived", False)
                        )
                        else None
                    )
                    raw_set = str(
                        st_cached.set_id or (st_cached.fields or {}).get("set") or ""
                    ).strip()
                    if raw_set:
                        head = raw_set.split("(")[0].strip()
                        tok = head.split()[0] if head.split() else ""
                        cached_set = tok.strip("`\"'") or None
                    else:
                        cached_set = None
                    id_decl = (cached_id, True)
                    set_decl = (cached_set, True)
                else:
                    try:
                        text = p.read_text(encoding="utf-8")
                    except OSError:
                        continue
                    id_decl, set_decl = _identity_declared_values(
                        text, record_type=meta_type
                    )
                scanned.append((record_type, p, id_decl, set_decl))

    declared_ids = {
        id_decl[0]
        for _t, _p, id_decl, _s in scanned
        if id_decl[0] and id_decl[1] and _ARTIFACT_ID_RE.match(id_decl[0])
    }

    # A name that matches NO grammar at all is already reported by `check.name-nonconformant`, whose
    # remedy (rename it to the grammar) SUBSUMES this advisory's. Reporting it here too would
    # double-report one authoring mistake under a second rule id, which is exactly what
    # `check.review-dangling` documents refusing for the same reason. This rule's population is
    # names that are legitimately SHAPED but pre-id6 (grandfathered), not junk.
    junk_names = {
        Path(d.location).name
        for record_type in types
        for d in check_names(
            repo_root,
            record_type,
            include_untracked=include_untracked,
            include_retired=include_retired,
        )
        if d.rule == "check.name-nonconformant"
    }

    drift: List[_core.Drift] = []
    for record_type, p, id_decl, set_decl in scanned:
        if p.name in junk_names:
            continue
        # The selector `aw rename` actually resolves: the record's OWN declared id6 when it has one
        # (and only when it was declared in the metadata region, so a quoted example never becomes a
        # suggested target), else the filename.
        own_id = (
            id_decl[0]
            if (id_decl[1] and _ARTIFACT_ID_RE.match(id_decl[0] or ""))
            else None
        )
        selector = own_id or p.name
        modern = _identity_name_is_modern(p.name, declared_ids, own_id)
        for field, (value, in_region) in (("Id", id_decl), ("Set", set_decl)):
            if not value or value in p.name:
                continue
            # The `Id` half of a MODERN name is `check.id6-identity-slot`'s subject already, and it
            # reports it at ERROR severity naming both ids AND the file that owns the foreign id6.
            # Re-reporting it here would double-report one mistake under a weaker rule id; this
            # rule's contribution is the population that rule EXEMPTS (a name with no id6 slot) plus
            # the `Set` segment, which no rule checked at all.
            if modern and field == "Id":
                continue
            drift.append(
                _identity_finding(
                    record_type, p, field, value, in_region, modern, selector
                )
            )
    return drift


def _identity_finding(
    record_type: str,
    path: Path,
    field: str,
    value: str,
    in_region: bool,
    modern: bool,
    selector: str,
) -> _core.Drift:
    """Build the one advisory finding for a (record, field) pair, bucketed and with its remedy."""

    # BUCKET PRECEDENCE, which is a decision rather than an accident of ordering. NON-IDENTIFIER is
    # tested FIRST because it is the strongest statement available about the remedy - NO filename
    # could ever satisfy the value - and it holds wherever the declaration sits, so it must not be
    # masked by the positional test. A record can legitimately be BOTH (the measured member is a
    # `<terse-id>` placeholder that also sits inside a fenced schema example), so the positional fact
    # is APPENDED to that finding rather than being allowed to replace it.
    quoted_note = (
        " (the declaration also sits outside the metadata region, in a quoted example)"
        if not in_region
        else ""
    )
    if not _IDENT_TOKEN_RE.match(value):
        bucket = "non-identifier"
        detail = (
            f"declared `{field}: {value}` is not an identifier (a documentation placeholder or "
            f"illustrative value), so no filename can satisfy it{quoted_note}"
        )
        recovery = (
            "no rename is possible: the declared value is not an identifier. If it is a schema "
            "example, move it inside a fenced block so it is not read as a declaration"
        )
    elif not in_region:
        bucket = "artifact"
        detail = (
            f"declared `{field}: {value}` is absent from the filename, but the declaration is a "
            f"QUOTED EXAMPLE in the body rather than this file's own metadata: THE FILENAME IS "
            f"CORRECT and must not be renamed"
        )
        recovery = (
            "no rename: fix the READER that harvests identity from a quoted block (see `71hig-qib87` / "
            "`66vip-yit47`), not this document"
        )
    elif modern:
        bucket = "drift"
        detail = (
            f"declared `{field}: {value}` is absent from an otherwise MODERN id6-clustered filename, "
            f"so the name and the metadata genuinely disagree"
        )
        recovery = _identity_rename_hint(
            record_type, selector, field, True, path=path
        ) or ("reconcile the filename with the declared metadata")
    else:
        bucket = "legacy"
        detail = (
            f"declared `{field}: {value}` is absent from this pre-id6-grammar filename, so the "
            f"record cannot be located by name; the rename is OPTIONAL and a maintainer call "
            f"(grandfathered, not overdue)"
        )
        recovery = _identity_rename_hint(
            record_type, selector, field, False, path=path
        ) or (
            "converting this name to the id6 grammar is optional and a maintainer call"
        )
    return enrich_drift(
        _core.Drift(
            str(path),
            _IDENTITY_RULE,
            f"[{bucket}] {detail} ({_IDENTITY_PURPOSE})",
        ),
        observed=f"{field}: {value} (filename: {path.name})",
        required=f"the declared {field} appears in the filename, so the record is locatable by name",
        recovery=recovery,
    )


_PLANS_PREFIX = ".aw/records/plans/"
_EXECUTED_SEGMENT = "/executed/"


def _git_capture(repo_root: Path, args: List[str]):
    """Run a git command in ``repo_root``; return (returncode, stdout, stderr)."""
    import subprocess

    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _is_plan_ipd_path(path: str, *, plans_prefix: str = _PLANS_PREFIX) -> bool:
    """True for a plan IPD record path under ``plans_prefix`` (default `.aw/records/plans/`)."""
    p = path.strip().replace("\\", "/")
    return p.startswith(plans_prefix) and p.endswith(".ipd.md")


def _has_matching_history_line(text: str | None, status: str) -> bool:
    """Return True if an unfenced ``## Workflow history`` bullet matches ``status``.

    Extracts unfenced ``## Workflow history`` bullet lines through
    ``artifact_meta.history_section_lines`` and delegates matching to
    ``_has_matching_history_row``.

    This catches the careless hand-edit (a ``Status`` flip with no note added). It does not
    catch a hand-edit that also writes a plausible line; that limit is accepted as a safety net.
    ``aw set`` and ``aw ipd set`` always record a history entry on every transition.
    """
    if not text:
        return False
    from agent_workflows import artifact_meta as _meta

    return _has_matching_history_row(
        [
            {"line": line_text}
            for _lineno, line_text in _meta.history_section_lines(text)
        ],
        status,
    )


def _plan_lifecycle_bucket(
    path: str, *, plans_prefix: str = _PLANS_PREFIX
) -> str | None:
    """Extract the first directory under ``plans_prefix`` (e.g. 'pending', 'executed', 'superseded')."""
    p = path.strip().replace("\\", "/")
    if not p.startswith(plans_prefix):
        return None
    rel = p[len(plans_prefix) :]
    parts = rel.split("/")
    return parts[0] if parts else None


def _git_read_at_context(repo_root: Path, *, rel_path: Optional[str] = None) -> Any:
    """Resolve a project_context whose records root sits inside a git repo for ``read_at``."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import project_context as _proj_ctx
    from agent_workflows import storage as _storage

    root = Path(repo_root).resolve()
    if root.is_dir():
        rc_top, top_out, _top_err = _git_capture(root, ["rev-parse", "--show-toplevel"])
        if rc_top == 0 and top_out.strip():
            root = Path(top_out.strip()).resolve()
    norm_rel = (rel_path or "").strip().replace("\\", "/")
    while norm_rel.startswith("./"):
        norm_rel = norm_rel[2:]
    if norm_rel.startswith(".agents/") and (root / ".git").exists():
        return type(
            "_GitReadAtCtx",
            (),
            {
                "logical_roots": {
                    "records": root / ".agents",
                    "state": root / ".aw" / "state",
                },
                "repo_root": root,
                "target_repo": str(root),
            },
        )()

    # Check companion and home-records repository layouts BEFORE calling
    # resolve_project_context(root), which otherwise defaults to <companion>/.aw/records.
    if (root / "records").is_dir() or norm_rel.startswith("records/"):
        owner = _proj_ctx.record_owner_root(root / "records")
        if owner is not None:
            return _proj_ctx.resolve_project_context(target_repo=str(owner))
    if _storage.load_companion_identity(root) is not None or (
        norm_rel.startswith("records/")
        and (root / "records").is_dir()
        and not (root / ".aw" / "records").is_dir()
    ):
        return type(
            "_GitReadAtCtx",
            (),
            {
                "logical_roots": {
                    "records": root / "records",
                    "state": root / ".aw" / "state",
                },
                "repo_root": root,
                "target_repo": str(root),
            },
        )()
    if root.name == "records":
        owner = _proj_ctx.record_owner_root(root)
        if owner is not None:
            return _proj_ctx.resolve_project_context(target_repo=str(owner))
        if (
            (root / ".git").exists()
            and not (root / ".aw" / "records").is_dir()
            and any(
                (root / sub).is_dir()
                for sub in ("plans", "meta", "backlog", "specs", "research")
            )
        ):
            return type(
                "_GitReadAtCtx",
                (),
                {
                    "logical_roots": {
                        "records": root,
                        "state": root.parent / "state",
                    },
                    "repo_root": root,
                    "target_repo": str(root),
                },
            )()
    ctx = _proj_ctx.resolve_project_context(target_repo=str(root))
    records_root = Path(ctx.logical_roots["records"])
    in_tree_records = root / ".aw" / "records"
    use_in_tree = (
        root / ".git"
    ).exists() and not _proj_ctx.has_stored_records_placement(root)
    if not use_in_tree and _proj_ctx.record_git_root(records_root) is not None:
        return ctx
    if (root / ".git").exists():
        if (root / ".agents").is_dir() and not in_tree_records.is_dir():
            rec = root / ".agents"
        else:
            rec = in_tree_records
        return type(
            "_GitReadAtCtx",
            (),
            {
                "logical_roots": {"records": rec, "state": _meta._meta_state_root(ctx)},
                "repo_root": root,
                "target_repo": str(root),
            },
        )()
    return ctx


def _plan_status_from_state(st: Any) -> Optional[str]:
    """Return the plan's canonical status token from an ``artifact_meta.State`` (D-1)."""
    if st is None:
        return None
    if st.status:
        return str(st.status).strip().lower()
    raw = getattr(st, "legacy_raw_status", None)
    if raw and str(raw).strip():
        from agent_workflows import plans as _plans

        tok = str(raw).strip().split()[0].lower()
        norm = _plans.normalize_status(tok)
        return norm if norm and norm != _plans.LEGACY_GROUP else tok
    return None


def _has_matching_history_row(
    history_rows: Sequence[Dict[str, Any]], status: str
) -> bool:
    """True iff ``artifact_meta`` history rows carry a tool-authored transition for ``status``."""
    want = status.strip().lower()
    if not history_rows or not want:
        return False
    from agent_workflows import artifact_meta as _meta

    for row in history_rows:
        line = row.get("line")
        if isinstance(line, str) and _meta.history_record_status_token(line) == want:
            return True
        op = row.get("op")
        if op == "transition" and str(row.get("to") or "").strip().lower() == want:
            return True
        if op == "create":
            c_st = (row.get("fields") or {}).get("status")
            if isinstance(c_st, str) and c_st.strip().lower() == want:
                return True
    return False


def _read_plan_state_at_checked(
    repo_root: Path,
    rev: str,
    rel_path: str,
    *,
    ctx: Any = None,
) -> Tuple[Optional[Any], List[Dict[str, Any]], Optional[str], Optional[str]]:
    """Read ``(State, history_rows, declared_id6, corrupt_error)`` of plan ``rel_path`` at ``rev``.

    Does not fall back to ``read_path_at`` when ``read_at`` reports ``corrupt`` (for example,
    a corrupt staged ``meta/<id6>.jsonl``), so callers can fail closed rather than reading a
    stale mirror.
    """
    from agent_workflows import artifact_meta as _meta

    use_ctx = ctx or _git_read_at_context(repo_root, rel_path=rel_path)
    declared_id = _meta.resolve_id_at(rel_path, rev, project_context=use_ctx)
    if declared_id:
        res = _meta.read_at(
            declared_id, rev, project_context=use_ctx, path_hint=rel_path
        )
        if res.kind == "ok" and res.state is not None:
            return res.state, list(res.history or ()), declared_id, None
        if res.kind == "corrupt":
            return None, [], declared_id, res.error or "corrupt metadata record"
    fallback = _meta.read_path_at(rel_path, rev, project_context=use_ctx)
    if fallback.kind == "ok" and fallback.state is not None:
        return fallback.state, list(fallback.history or ()), declared_id, None
    if fallback.kind == "corrupt":
        return None, [], declared_id, fallback.error or "corrupt metadata record"
    return None, [], declared_id, None


def _read_plan_state_at(
    repo_root: Path,
    rev: str,
    rel_path: str,
    *,
    ctx: Any = None,
) -> Tuple[Optional[Any], List[Dict[str, Any]], Optional[str]]:
    """Read ``(State, history_rows, declared_id6)`` of plan ``rel_path`` at ``rev`` via ``read_at``."""
    st, hist, declared_id, _corrupt = _read_plan_state_at_checked(
        repo_root, rev, rel_path, ctx=ctx
    )
    return st, hist, declared_id


def _check_untooled_plan_transition(
    old_path: Optional[str],
    old_state: Optional[Any],
    new_path: str,
    new_state: Optional[Any],
    new_history: Sequence[Dict[str, Any]] = (),
    commit_subjects: Optional[Sequence[str]] = None,
    scope_label: str = "this commit",
    *,
    old_mirror_status: Optional[str] = None,
    new_mirror_status: Optional[str] = None,
    plans_prefix: str = _PLANS_PREFIX,
) -> Optional[_core.Drift]:
    """Check a single plan transition between old and new ``read_at`` states for untooled changes.

    Shared core between commit-scoped `check_status_untooled` (comparing :0: against HEAD)
    and range-scoped `check_status_untooled_range` (comparing base..head across lane commits).
    """
    if not _is_plan_ipd_path(new_path, plans_prefix=plans_prefix) or new_state is None:
        return None

    new_status = _plan_status_from_state(new_state)
    old_status = _plan_status_from_state(old_state) if old_state is not None else None

    # Check in-file YAML mirror vs replayed log consistency BEFORE any `is_in_executed` early
    # returns so a hand-edited mirror flip (to intermediate, retirement, `executed`, or on an
    # already-`executed/` plan) is flagged whenever it contradicts `new_state.status`.
    if new_mirror_status is not None and new_status is not None:
        raw_mirror = str(new_mirror_status).strip()
        is_log_backed = getattr(new_state, "legacy_raw_status", None) is None
        if is_log_backed:
            got_mirror = raw_mirror.lower()
            mirror_mismatch = got_mirror != new_status
        elif raw_mirror:
            from agent_workflows import plans as _plans

            m_tok = raw_mirror.split()[0].lower()
            norm_m = _plans.normalize_status(m_tok)
            got_mirror = norm_m if (norm_m and norm_m != _plans.LEGACY_GROUP) else m_tok
            mirror_mismatch = got_mirror != new_status
        else:
            got_mirror = ""
            mirror_mismatch = False
        if mirror_mismatch:
            got_label = raw_mirror if raw_mirror else "<missing>"
            return _core.Drift(
                new_path,
                "check.status-untooled",
                (
                    f"in-file mirror 'status: {got_label}' disagrees with metadata log status "
                    f"'{new_status}' in {scope_label}; apply status changes via "
                    f"`aw set <status> <id6>` (or `aw ipd finalize <id6>`) so the log and mirror stay in sync"
                ),
            )

    is_in_executed = _EXECUTED_SEGMENT in ("/" + new_path.replace("\\", "/"))
    was_in_executed = bool(
        old_path and _EXECUTED_SEGMENT in ("/" + old_path.replace("\\", "/"))
    )
    status_is_executed = bool(new_status in ("executed", "done"))
    status_was_executed = bool(old_status in ("executed", "done"))

    if commit_subjects is None:
        # Commit-scoped check (check_status_untooled caller).
        # Exclude records already terminal in executed/ (executed_transition_gate handles staged transitions).
        if is_in_executed:
            return None
    else:
        # Range-scoped check. An arrival in executed/ or gaining executed status requires
        # a matching finalize commit in the range.
        arrived_in_executed = (is_in_executed and not was_in_executed) or (
            status_is_executed and not status_was_executed
        )
        if arrived_in_executed:
            plan_id = _meta_declared_id6(new_state)
            if not plan_id:
                from agent_workflows import artifact_naming as _an

                m = _an.parse_clustered_prefix(Path(new_path).name)
                if m:
                    plan_id = m.group("id6")
            tooled = False
            if plan_id:
                from agent_workflows import artifact_core as _ac

                wanted_prefix = _ac.finalize_commit_subject(plan_id)
                for subj in commit_subjects:
                    if subj.strip().startswith(wanted_prefix):
                        tooled = True
                        break
            if not tooled:
                return _core.Drift(
                    new_path,
                    "check.status-untooled",
                    (
                        f"Plan entered 'executed/' in {scope_label} with no matching finalize commit; "
                        f"leave the plan in 'pending/' and let the runner finalize it"
                    ),
                )
            return None

    if is_in_executed:
        return None

    if new_status is None:
        return None

    old_bucket = (
        _plan_lifecycle_bucket(old_path, plans_prefix=plans_prefix)
        if old_path
        else None
    )
    new_bucket = _plan_lifecycle_bucket(new_path, plans_prefix=plans_prefix)
    bucket_changed = bool(old_bucket and new_bucket and old_bucket != new_bucket)
    status_changed = new_status != old_status

    if not status_changed and not bucket_changed:
        return None

    # Status or lifecycle bucket changed (or newly added plan): require a matching
    # tool-authored history line for the NEW status. Missing -> looks hand-edited.
    # For retirement (superseded or not-executed), the matching history line is required
    # (aw ipd set superseded writes one; hand retirement does not).
    wanted_history_status = new_status
    if not _has_matching_history_row(new_history, wanted_history_status):
        return _core.Drift(
            new_path,
            "check.status-untooled",
            (
                f"'- Status:' changed to '{new_status}' in {scope_label} with no matching "
                f"tool-authored '## Workflow history' line; apply it via "
                f"`aw set {new_status} <id6>` (or `aw ipd set {new_status} <id6>`) so "
                f"the transition is attributed"
            ),
        )
    return None


def check_status_untooled(repo_root: Path) -> List[_core.Drift]:
    """COMMIT-SCOPED detector for the careless UNTOOLED intermediate status change (proclint 14mem-zos95).

    Compares the STAGED index (``:0:``) against HEAD via ``artifact_meta.read_at`` and flags each
    PLAN whose ``- Status:`` changed in THIS commit with NO matching tool-authored
    ``## Workflow history`` transition line for the new status value - the fingerprint of a
    hand-edited (non-``aw set``) status flip.

    Commit-scoping is the key simplification: ONLY files changed in the commit are examined, so
    historical records are never touched (NO grandfathering, NO whole-tree scan). ``executed/`` records
    are EXCLUDED (terminal; a move OUT of ``executed/`` is itself a staged change and IS checked - it
    gains a status delta). History-less types (prompts/releases) are never examined (plan IPDs only).

    Fast no-op when no plan status change is staged (e.g. ordinary ``aw check`` on a clean tree).
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    ctx = _git_read_at_context(repo_root)
    repo_dir, rel_records = _staged_meta_layout(repo_root, ctx)
    plans_prefix = f"{rel_records}/plans/" if rel_records else "plans/"
    rc, out, _err = _git_capture(
        repo_dir, ["diff", "--cached", "--name-status", "-M", "--", plans_prefix]
    )
    if rc != 0 or not out.strip():
        return []  # fast no-op: nothing staged under plans/
    drift: List[_core.Drift] = []
    with _meta.ephemeral_if_uninitialized():
        for line in out.splitlines():
            parts = line.split("\t")
            if not parts:
                continue
            code = parts[0].strip()
            if code.startswith("D"):
                continue  # a pure deletion carries no new status to attribute
            if code.startswith("R") and len(parts) >= 3:
                old_path, new_path = parts[1].strip(), parts[2].strip()
            elif len(parts) >= 2:
                new_path = parts[-1].strip()
                old_path = parts[1].strip() if code in ("C",) else None
                if code in ("M",):
                    old_path = new_path  # same path, compare staged vs HEAD content
            else:
                continue
            if not _is_plan_ipd_path(new_path, plans_prefix=plans_prefix):
                continue
            staged_state, staged_history, _sid, staged_corrupt = (
                _read_plan_state_at_checked(repo_dir, ":0:", new_path, ctx=ctx)
            )
            if staged_corrupt is not None:
                drift.append(
                    _core.Drift(
                        new_path,
                        "check.status-untooled",
                        (
                            f"staged plan record is unparseable/corrupt ({staged_corrupt}); "
                            "cannot verify status transition"
                        ),
                    )
                )
                continue
            _sm_id, staged_mirror_raw, staged_mirror_exists = _meta.resolve_mirror_at(
                new_path, ":0:", project_context=ctx
            )
            new_mirror_status = (
                (staged_mirror_raw or "") if staged_mirror_exists else None
            )
            head_state = None
            old_mirror_status: Optional[str] = None
            if old_path:
                head_state, _hh, _hid = _read_plan_state_at(
                    repo_dir, "HEAD", old_path, ctx=ctx
                )
                _hm_id, head_mirror_raw, head_mirror_exists = _meta.resolve_mirror_at(
                    old_path, "HEAD", project_context=ctx
                )
                if head_mirror_exists:
                    old_mirror_status = head_mirror_raw or ""
            d = _check_untooled_plan_transition(
                old_path,
                head_state,
                new_path,
                staged_state,
                new_history=staged_history,
                commit_subjects=None,
                scope_label="this commit",
                old_mirror_status=old_mirror_status,
                new_mirror_status=new_mirror_status,
                plans_prefix=plans_prefix,
            )
            if d is not None:
                drift.append(d)
    return drift


def check_status_untooled_range(
    repo_root: Path,
    base: str,
    head: str,
) -> List[_core.Drift]:
    """RANGE-SCOPED detector for untooled plan status transitions and moves in base..head.

    Compares the net diff across `base..head` via ``artifact_meta.read_at`` for plans under
    the resolved plans prefix (`.aw/records/plans/`, companion `records/plans/`, or `home`
    local-git `plans/`):
    - An arrival in `executed/` (or gaining `executed` status) requires a commit whose
      subject starts with `lifecycle(<id6>): finalize` within `base..head`.
    - Intermediate status transitions and retirements (`superseded`, `not-executed`)
      require a matching tool-authored `## Workflow history` line for the new status.
    - Clean plans or tooled transitions emit no drift.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    root_top = repo_root.resolve()
    if root_top.is_dir():
        rc_top, top_out, _top_err = _git_capture(
            root_top, ["rev-parse", "--show-toplevel"]
        )
        if rc_top == 0 and top_out.strip():
            root_top = Path(top_out.strip()).resolve()
    base_ctx = _git_read_at_context(repo_root)
    rec_repo_dir, rel_records = _staged_meta_layout(repo_root, base_ctx)

    def _rev_is_commit(git_dir: Path, rev: str) -> bool:
        if not git_dir.is_dir():
            return False
        rc_r, _o, _e = _git_capture(
            git_dir, ["rev-parse", "--verify", f"{rev}^{{commit}}"]
        )
        return rc_r == 0

    try:
        same_repo = rec_repo_dir.resolve() == root_top
    except OSError:
        same_repo = rec_repo_dir == root_top

    if _rev_is_commit(repo_root, base) and _rev_is_commit(repo_root, head):
        git_root = repo_root
        if same_repo:
            ctx = base_ctx
            plans_prefix = f"{rel_records}/plans/" if rel_records else "plans/"
        else:
            # Isolated target-repo lane range (e.g. runner_shared.py checking lane_base..lane_head):
            # bind ctx directly to repo_root's own in-tree `.aw/records` tree.
            ctx = type(
                "_GitReadAtCtx",
                (),
                {
                    "logical_roots": {
                        "records": root_top / ".aw" / "records",
                        "state": root_top / ".aw" / "state",
                    },
                    "repo_root": root_top,
                    "target_repo": str(root_top),
                },
            )()
            plans_prefix = _PLANS_PREFIX
    elif (
        not same_repo
        and _rev_is_commit(rec_repo_dir, base)
        and _rev_is_commit(rec_repo_dir, head)
    ):
        git_root = rec_repo_dir
        ctx = base_ctx
        plans_prefix = f"{rel_records}/plans/" if rel_records else "plans/"
    else:
        return []

    rc, out, _err = _git_capture(git_root, ["log", "--format=%s", f"{base}..{head}"])
    if rc != 0:
        return []
    commit_subjects = [line.strip() for line in out.splitlines() if line.strip()]

    rc, out, _err = _git_capture(
        git_root,
        ["diff", "--name-status", "-M", base, head, "--", plans_prefix],
    )
    if rc != 0 or not out.strip():
        return []

    drift: List[_core.Drift] = []
    with _meta.ephemeral_if_uninitialized():
        for line in out.splitlines():
            parts = line.split("\t")
            if not parts:
                continue
            code = parts[0].strip()
            if code.startswith("D"):
                continue  # a pure deletion carries no new status to attribute
            if code.startswith("R") and len(parts) >= 3:
                old_path, new_path = parts[1].strip(), parts[2].strip()
            elif len(parts) >= 2:
                new_path = parts[-1].strip()
                old_path = parts[1].strip() if code.startswith("C") else None
                if code.startswith("M"):
                    old_path = new_path
            else:
                continue
            if not _is_plan_ipd_path(new_path, plans_prefix=plans_prefix):
                continue
            new_state, new_history, _nid, new_corrupt = _read_plan_state_at_checked(
                git_root, head, new_path, ctx=ctx
            )
            if new_corrupt is not None:
                drift.append(
                    _core.Drift(
                        new_path,
                        "check.status-untooled",
                        (
                            f"plan record at {head} is unparseable/corrupt ({new_corrupt}); "
                            "cannot verify status transition"
                        ),
                    )
                )
                continue
            _nm_id, new_mirror_raw, new_mirror_exists = _meta.resolve_mirror_at(
                new_path, head, project_context=ctx
            )
            new_mirror_status = (new_mirror_raw or "") if new_mirror_exists else None
            old_state = None
            old_mirror_status = None
            if old_path:
                old_state, _oh, _oid = _read_plan_state_at(
                    git_root, base, old_path, ctx=ctx
                )
                _om_id, old_mirror_raw, old_mirror_exists = _meta.resolve_mirror_at(
                    old_path, base, project_context=ctx
                )
                if old_mirror_exists:
                    old_mirror_status = old_mirror_raw or ""
            d = _check_untooled_plan_transition(
                old_path,
                old_state,
                new_path,
                new_state,
                new_history=new_history,
                commit_subjects=commit_subjects,
                scope_label="this range",
                old_mirror_status=old_mirror_status,
                new_mirror_status=new_mirror_status,
                plans_prefix=plans_prefix,
            )
            if d is not None:
                drift.append(d)
    return drift


_META_MIRROR_DRIFT_RULE = "check.meta-mirror-drift"
_META_LOG_APPEND_RULE = "check.meta-log-append"
# Types whose in-file mirror carries no status (spec 45xew-rij49 4.1), so a status comparison is undefined.
_STATUSLESS_MIRROR_TYPES = frozenset(("walkthrough", "roadmap"))


def _staged_meta_layout(repo_root: Path, ctx: Any) -> Tuple[Path, str]:
    """Return ``(repo_dir, rel_records)`` for the records root ``ctx`` resolves inside its git repo."""
    from agent_workflows import project_context as _proj_ctx

    records_root = Path(ctx.logical_roots["records"])
    repo_dir = _proj_ctx.record_git_root(records_root) or Path(repo_root)
    try:
        rel_records = (
            records_root.resolve().relative_to(Path(repo_dir).resolve()).as_posix()
        )
    except ValueError:
        rel_records = ".aw/records"
    return Path(repo_dir), "" if rel_records == "." else rel_records


def _resolve_owner_root_for_records_repo(
    repo_root: Path, repo_dir: Path, rel_records: str
) -> Path:
    """Resolve the owning target repository when ``repo_root`` itself is a companion or home records repo."""
    from agent_workflows import project_context as _proj_ctx

    root = Path(repo_root).resolve()
    if root.is_dir():
        rc_top, top_out, _top_err = _git_capture(root, ["rev-parse", "--show-toplevel"])
        if rc_top == 0 and top_out.strip():
            root = Path(top_out.strip()).resolve()
    try:
        in_records_repo = root == repo_dir.resolve()
    except OSError:
        in_records_repo = root == repo_dir
    if in_records_repo:
        records_path = (repo_dir / rel_records) if rel_records else repo_dir
        owner = _proj_ctx.record_owner_root(records_path)
        if owner is not None:
            return owner
    return Path(repo_root)


def _indexed_meta_logs(repo_dir: Path, rel_records: str) -> Dict[str, str]:
    """``{id6: repo-relative log path}`` for every `meta/<id6>.jsonl` in the INDEX (empty pre-cutover)."""
    meta_dir = f"{rel_records}/meta" if rel_records else "meta"
    rc, out, _err = _git_capture(
        repo_dir, ["-c", "core.quotepath=false", "ls-files", "--cached", "--", meta_dir]
    )
    if rc != 0 or not out.strip():
        return {}
    logs: Dict[str, str] = {}
    prefix = f"{meta_dir}/"
    for line in out.splitlines():
        rel = line.strip()
        if not (rel.startswith(prefix) and rel.endswith(".jsonl")):
            continue
        stem = rel[len(prefix) : -len(".jsonl")]
        if "/" not in stem and _ARTIFACT_ID_RE.fullmatch(stem):
            logs[stem] = rel
    return logs


def check_staged_meta_mirror_drift(repo_root: Path) -> List[_core.Drift]:
    """COMMIT-SCOPED post-cutover rule: a staged record's mirrored status differs from its log.

    Spec ``45xew-rij49`` 4.3 rewords "the status changed with no matching history line" for a log-format
    record as "the mirrored ``status`` differs from the replayed state". This examines only records
    this commit touches - a staged ``meta/<id6>.jsonl`` change, or a staged ``.md`` whose declared id6
    has a log in the index - and compares the staged in-file mirror (``artifact_meta.resolve_mirror_at``)
    with the staged replayed state (``artifact_meta.read_at``).

    DORMANT on a legacy-format repository (IPD ``28wum-fon85`` DORMANCY RULE): when the index holds no
    ``meta/*.jsonl`` log it returns ``[]`` before reading any record, so no pre-cutover verdict moves.
    A corrupt staged log is NOT reported here; ``check_staged_meta_log_append`` owns that finding.
    """
    from agent_workflows import artifact_meta as _meta

    ctx = _git_read_at_context(Path(repo_root))
    repo_dir, rel_records = _staged_meta_layout(Path(repo_root), ctx)
    logs = _indexed_meta_logs(repo_dir, rel_records)
    if not logs:
        return []
    rec_prefix = f"{rel_records}/" if rel_records else ""
    rc, out, _err = _git_capture(
        repo_dir,
        [
            "-c",
            "core.quotepath=false",
            "diff",
            "--cached",
            "--no-renames",
            "--name-only",
            "--diff-filter=ACMR",
            "--",
            rel_records or ".",
        ],
    )
    if rc != 0 or not out.strip():
        return []
    meta_prefix = f"{rec_prefix}meta/"
    log_ids: List[str] = []
    md_paths: List[str] = []
    for line in out.splitlines():
        rel = line.strip()
        if rel.startswith(meta_prefix):
            stem = (
                rel[len(meta_prefix) : -len(".jsonl")] if rel.endswith(".jsonl") else ""
            )
            if stem in logs:
                log_ids.append(stem)
        elif rel.endswith(".md") and rel.startswith(rec_prefix):
            md_paths.append(rel)

    drift: List[_core.Drift] = []
    seen: set = set()
    with _meta.ephemeral_if_uninitialized():
        pairs: List[Tuple[str, Optional[str]]] = [(i, None) for i in log_ids]
        for md in md_paths:
            declared = _meta.resolve_id_at(md, ":0:", project_context=ctx)
            if declared and declared in logs:
                pairs.append((declared, md))
        for id6, md in pairs:
            res = _meta._read_log_state_at(id6, ":0:", project_context=ctx)
            if res.kind != "ok" or res.state is None:
                continue
            st = res.state
            if st.type in _STATUSLESS_MIRROR_TYPES:
                continue
            if md is None and st.path:
                sp = str(st.path)
                md = sp[len("@repo/") :] if sp.startswith("@repo/") else rec_prefix + sp
            if not md or (id6, md) in seen:
                continue
            seen.add((id6, md))
            mirror_id, mirror_status, exists = _meta.resolve_mirror_at(
                md, ":0:", project_context=ctx
            )
            if not exists:
                continue
            want = (st.status or "").strip().lower() or None
            got = (mirror_status or "").strip().lower() or None
            if mirror_id == id6 and got == want:
                continue
            drift.append(
                enrich_drift(
                    _core.Drift(
                        md,
                        _META_MIRROR_DRIFT_RULE,
                        (
                            f"staged in-file mirror (id {mirror_id!r}, status {got!r}) differs "
                            f"from the replayed `meta/{id6}.jsonl` state (id {id6!r}, status "
                            f"{want!r}); the log is the source of truth (spec 45xew-rij49 4.3)"
                        ),
                    ),
                    observed=f"mirror status: {got}",
                    required=f"mirror status equals the replayed log status {want!r}",
                    recovery=(
                        "change metadata only through aw tools (`aw set`, `aw ipd set`, ...), "
                        f"which append to `meta/{id6}.jsonl` and rewrite the mirror; run "
                        "`aw meta repair` to re-render a hand-edited mirror from the log"
                    ),
                )
            )
    return drift


def check_staged_meta_log_append(repo_root: Path) -> List[_core.Drift]:
    """COMMIT-SCOPED post-cutover rule: a staged `meta/*.jsonl` change violates the append rules.

    Spec ``45xew-rij49`` 4.3 rewords the untooled-transition rule for a log-format record as "the staged
    log violates the allowed event-append rules". The predicate is the one the opt-in
    ``meta-log-append-gate`` hook runs (``hooks.meta_log_append_gate.staged_log_messages``: the
    append-only byte rules, the loader, and the OQ-30 terminal-log rules), so the hook and ``aw check``
    cannot disagree. DORMANT pre-cutover: with no staged ``meta/`` path it returns ``[]``.
    """
    from agent_workflows.hooks import meta_log_append_gate as _gate

    root = Path(repo_root)
    if not (root / ".git").exists():
        return []
    drift: List[_core.Drift] = []
    for msg in _gate.staged_log_messages(root):
        loc, _sep, detail = msg.partition(": ")
        if not detail:
            loc, detail = "meta", msg
        drift.append(
            enrich_drift(
                _core.Drift(loc, _META_LOG_APPEND_RULE, detail),
                required="a staged `meta/<id6>.jsonl` change only appends valid events",
                recovery=(
                    f"restore the HEAD log with `git checkout HEAD -- {loc}` and record the change "
                    "through aw tools, which append valid events"
                ),
            )
        )
    return drift


def check_staged_illegal_backlog_transition(repo_root: Path) -> List[_core.Drift]:
    """COMMIT-SCOPED detector for staged hand-edited illegal backlog status transitions (IPD 51xom-fev30, backlog 72hos-gec99).

    Compares the STAGED index (``:0:``) against HEAD by item ID6 via ``artifact_meta.read_at``
    and flags each backlog item whose status transition is not permitted by
    ``attention_contract.backlog_transition_allowed``.

    PAIR BY ID6, NOT BY PATH:
    Backlog items reside in status-named directories (e.g. ``backlog/open/``, ``backlog/done/``), so a
    status transition relocates the file. For a modest edit git reports a rename (``R``); for a heavy
    same-commit rewrite git's similarity drops below the rename threshold and reports an unrelated
    delete-plus-add (``D`` + ``A``). A path-keyed rule would find no HEAD blob for the added path,
    treat it as a newly created item, and silently pass the illegal transition. Joining by ID6 across
    HEAD and the index recovers the transition reliably across renames, rewrites, and same-directory edits.

    FIVE REFUSALS-TO-REFUSE ARE MANDATORY:
    (1) AN ID6 PRESENT ONLY ON THE INDEX SIDE IS NOT A TRANSITION: newly created item authored by
        `aw backlog new`; refusing it would refuse authoring new items.
    (2) AN ID6 PRESENT ONLY ON THE HEAD SIDE IS NOT A TRANSITION: deletion or archive move out of
        the tree, which this rule has no opinion about.
    (3) SKIP WHEN THE TWO STATUSES ARE EQUAL: an ordinary body edit, an `aw backlog note`, or a pure
        relocation pays nothing.
    (4) SKIP WHEN EITHER END IS OUTSIDE backlog.STATUSES: vocabulary is `backlog.status-invalid`'s
        question and answering it here would duplicate refusals. This skip MUST precede the table
        lookup because `backlog_transition_allowed` fails closed on an unknown source status.
    (5) SKIP AN ITEM WHOSE `- Id:` IS ABSENT OR UNREADABLE on either side: `backlog.id-invalid` owns
        that and a gate must not refuse on a field it cannot read.

    Fast no-op when no backlog item is staged.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    base_ctx = _git_read_at_context(repo_root)
    repo_dir, rel_records = _staged_meta_layout(repo_root, base_ctx)
    backlog_dir = f"{rel_records}/backlog" if rel_records else "backlog"
    meta_dir = f"{rel_records}/meta" if rel_records else "meta"
    try:
        same_repo = repo_dir.resolve() == repo_root.resolve()
    except OSError:
        same_repo = repo_dir == repo_root
    pathspecs: List[str] = [backlog_dir]
    if same_repo and ".agents/backlog" not in pathspecs:
        pathspecs.append(".agents/backlog")
    for md in (meta_dir, *_meta.DEFAULT_META_LOG_DIRS):
        if md not in pathspecs:
            pathspecs.append(md)

    rc, out, _err = _git_capture(
        repo_dir,
        [
            "diff",
            "--cached",
            "--name-status",
            "-M",
            "--",
            *pathspecs,
        ],
    )
    if rc != 0 or not out.strip():
        return []

    head_items: Dict[str, Tuple[str, str | None]] = {}
    staged_items: Dict[str, Tuple[str, str | None, Optional[Tuple[str, str]]]] = {}

    illegal_transition_re = _re.compile(
        r"illegal-transition:\s*illegal backlog transition from (?P<frm>.+?) to (?P<to>.+)$"
    )

    def _is_meta_log_path(rel_path: str) -> bool:
        return _meta.is_meta_log_path(rel_path, extra_meta_dirs=(meta_dir,))

    def _ctx_for(rel_path: str) -> Any:
        norm = rel_path.strip().replace("\\", "/").removeprefix("./")
        if norm.startswith(".agents/"):
            return _git_read_at_context(repo_dir, rel_path=rel_path)
        return base_ctx

    def _parse_illegal_backlog_transition(
        error: Optional[str],
    ) -> Optional[Tuple[str, str]]:
        if not error or "illegal-transition:" not in error:
            return None
        m = illegal_transition_re.search(error.strip())
        if not m:
            return None
        import ast

        try:
            frm = ast.literal_eval(m.group("frm").strip())
            to = ast.literal_eval(m.group("to").strip())
        except Exception:
            return None
        if isinstance(frm, str) and isinstance(to, str):
            return (frm, to)
        return None

    def _resolve_staged_item_id(rel_path: str, rev: str, ctx: Any) -> Optional[str]:
        if _is_meta_log_path(rel_path):
            stem = Path(rel_path).stem
            return stem if _ARTIFACT_ID_RE.fullmatch(stem) else None
        return _meta.resolve_id_at(rel_path, rev, project_context=ctx)

    def _prefer_path(existing_path: str, new_path: str) -> str:
        # Prefer a staged backlog markdown path over a companion meta log path when both are staged.
        if _is_meta_log_path(existing_path) and not _is_meta_log_path(new_path):
            return new_path
        return existing_path

    def _record_head(rel_path: str) -> None:
        ctx = _ctx_for(rel_path)
        item_id = _resolve_staged_item_id(rel_path, "HEAD", ctx)
        if not item_id:
            return
        is_meta = _is_meta_log_path(rel_path)
        res = _meta.read_at(
            item_id,
            "HEAD",
            project_context=ctx,
            path_hint=None if is_meta else rel_path,
        )
        if res.kind == "ok" and res.state is not None:
            is_backlog = (
                not is_meta
                or res.state.type == "backlog"
                or str(res.state.path or "").startswith("backlog/")
            )
            if not is_backlog:
                return
            prev = head_items.get(item_id)
            chosen_path = _prefer_path(prev[0], rel_path) if prev else rel_path
            head_items[item_id] = (chosen_path, res.state.status)

    def _record_staged(rel_path: str) -> None:
        ctx = _ctx_for(rel_path)
        item_id = _resolve_staged_item_id(rel_path, ":0:", ctx)
        if not item_id:
            return
        is_meta = _is_meta_log_path(rel_path)
        res = _meta.read_at(
            item_id,
            ":0:",
            project_context=ctx,
            path_hint=None if is_meta else rel_path,
        )
        if res.kind == "ok" and res.state is not None:
            prev = staged_items.get(item_id)
            chosen_path = _prefer_path(prev[0], rel_path) if prev else rel_path
            staged_items[item_id] = (chosen_path, res.state.status, None)
        elif res.kind == "corrupt":
            corrupt_edge = _parse_illegal_backlog_transition(res.error)
            if corrupt_edge is None:
                return
            prev = staged_items.get(item_id)
            chosen_path = _prefer_path(prev[0], rel_path) if prev else rel_path
            staged_items[item_id] = (chosen_path, None, corrupt_edge)

    with _meta.ephemeral_if_uninitialized():
        for line in out.splitlines():
            parts = line.split("\t")
            if not parts:
                continue
            code = parts[0].strip()
            if code.startswith("D"):
                if len(parts) >= 2:
                    _record_head(parts[1].strip())
            elif code.startswith("A"):
                if len(parts) >= 2:
                    _record_staged(parts[-1].strip())
            elif code.startswith("R") or code.startswith("C"):
                if len(parts) >= 3:
                    _record_head(parts[1].strip())
                    _record_staged(parts[2].strip())
            elif code.startswith("M"):
                if len(parts) >= 2:
                    path = parts[-1].strip()
                    _record_head(path)
                    _record_staged(path)

    from agent_workflows import attention_contract as _ac
    from agent_workflows import backlog as _backlog

    drift: List[_core.Drift] = []
    # Join by ID6:
    # (1) Index-only ID6 is skipped (newly created item).
    # (2) HEAD-only ID6 is skipped (deleted/archived item).
    common_ids = sorted(set(head_items.keys()) & set(staged_items.keys()))

    for item_id in common_ids:
        old_path, head_status = head_items[item_id]
        new_path, staged_status, corrupt_edge = staged_items[item_id]

        # (5) Skip when - Status: is unreadable or absent on HEAD.
        if head_status is None:
            continue

        # (4) Skip when HEAD status is outside backlog.STATUSES.
        if head_status not in _backlog.STATUSES:
            continue

        if corrupt_edge is not None:
            err_from, err_to = corrupt_edge
            # (4) Skip when either status is outside backlog.STATUSES so unknown vocabulary
            # stays owned by backlog.status-invalid.
            if err_from not in _backlog.STATUSES or err_to not in _backlog.STATUSES:
                continue
            # (3) Skip when the two statuses are equal.
            if err_from == err_to:
                continue
            if not _ac.backlog_transition_allowed(err_from, err_to):
                recovery_cmd = f"aw backlog set {err_to} {item_id}"
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            new_path,
                            "check.staged-illegal-backlog-transition",
                            (
                                f"staged transition from '{err_from}' to '{err_to}' for backlog item "
                                f"'{item_id}' is not permitted by BACKLOG_TRANSITIONS; apply a legal transition via "
                                f"`{recovery_cmd}` or restore the previous status"
                            ),
                        ),
                        recovery=recovery_cmd,
                    )
                )
            continue

        # (5) Skip when staged status is unreadable or absent.
        if staged_status is None:
            continue

        # (3) Skip when the two statuses are equal (no-op, body edit, note, or pure relocation).
        if head_status == staged_status:
            continue

        # (4) Skip when staged status is outside backlog.STATUSES.
        # Vocabulary is backlog.status-invalid's question; skipping here avoids duplicate refusals.
        # Must precede table lookup because backlog_transition_allowed fails closed on unknown sources.
        if staged_status not in _backlog.STATUSES:
            continue

        # Consult the authoritative transition table; 35fev-jow40 owns the table definition.
        if not _ac.backlog_transition_allowed(head_status, staged_status):
            recovery_cmd = f"aw backlog set {staged_status} {item_id}"
            drift.append(
                enrich_drift(
                    _core.Drift(
                        new_path,
                        "check.staged-illegal-backlog-transition",
                        (
                            f"staged transition from '{head_status}' to '{staged_status}' for backlog item "
                            f"'{item_id}' is not permitted by BACKLOG_TRANSITIONS; apply a legal transition via "
                            f"`{recovery_cmd}` or restore the previous status"
                        ),
                    ),
                    recovery=recovery_cmd,
                )
            )

    return drift


_DRAFT_READY_RULE = "check.ipd-draft-ready-to-review"


def check_ipd_draft_ready(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Detect-and-nudge (agentadhere Phase 1 E-03; catalog invariant I-12, assurance Guidance).

    Flag each plan at ``- Status: draft`` whose scaffold authoring placeholders are ALL resolved
    (via ``ipd_authoring.authoring_placeholders_resolved``) with an info-severity
    ``check.ipd-draft-ready-to-review`` finding whose recovery command is
    ``aw ipd set to-review <id6>``. A draft that still contains a scaffold placeholder is SILENT
    (correctly still a stub). This never changes any status: it is a NUDGE, closing the recurring
    miss where a finished draft is never advanced to ``to-review``. Only pending-dir plans are
    considered (a terminal-dir file is not a draft awaiting advance).
    """
    from agent_workflows import ipd_authoring as _authoring

    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        # Only nudge a plan that is actually in a pending lane (not executed/superseded/etc.).
        if "pending" not in p.parts:
            continue
        st_obj, text = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue
        st = st_obj.status
        if not st or st.strip().lower() != "draft":
            continue
        if text is None:
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
        if not _authoring.authoring_placeholders_resolved(text, state=st_obj):
            continue  # still a stub: stay silent
        id6 = _meta_declared_id6(st_obj) or p.stem
        recovery = f"aw ipd set to-review {id6}"
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _DRAFT_READY_RULE,
                    "draft IPD has no remaining authoring placeholders; advance it to "
                    "to-review so it enters the review pipeline",
                ),
                observed="Status: draft (authoring complete)",
                required="Status: to-review",
                recovery=recovery,
            )
        )
    return drift


_REVIEW_STALE_RULE = "check.ipd-review-may-be-stale"


def check_ipd_review_stale(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Flag a reviewed, approved, or auto-approved plan whose review may be stale (rereview 45hes-hab67).

    Advisory only (info severity). Iterates pending-dir plans, bulk-resolves review staleness via
    ``plan_readiness.review_staleness_index``, and emits one enriched drift diagnostic per stale plan
    naming the reasons, question ids, review commit (short hash), and recovery command.
    """
    from agent_workflows import review_basis as _rb
    from agent_workflows.plan_readiness import review_staleness_index

    pending_plans: List[Path] = []
    path_map: Dict[str, Path] = {}
    id_map: Dict[str, str] = {}
    state_map = _meta_state_map(repo_root, "ipd")
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        st_obj, _ = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue
        rel = _core.repo_relative_posix(p, repo_root)
        path_map[rel] = p
        id_map[rel] = _meta_declared_id6(st_obj) or p.stem
        pending_plans.append(p)

    if not pending_plans:
        return []

    stale_index = review_staleness_index(repo_root, pending_plans)
    drift: List[_core.Drift] = []
    for rel_posix, stale in sorted(stale_index.items()):
        p = path_map.get(rel_posix)
        loc = str(p) if p is not None else rel_posix
        id6 = id_map.get(rel_posix) or "<id6>"
        reasons_text = ", ".join(stale.reasons)
        oq_text = f" ({', '.join(stale.question_ids)})" if stale.question_ids else ""
        short_hash = stale.reviewed_commit[:8]
        hint_host = _rb.rereview_host()
        recovery = f"aw {hint_host} review {id6} --yes"
        drift.append(
            enrich_drift(
                _core.Drift(
                    loc,
                    _REVIEW_STALE_RULE,
                    f"review may be stale: {reasons_text}{oq_text} since {short_hash}",
                ),
                observed=f"{reasons_text}{oq_text} since review {short_hash}",
                required=f"re-review via {recovery} (advisory only)",
                recovery=recovery,
            )
        )
    return drift


_LIFECYCLE_INVALID_RULE = "check.lifecycle-transition-invalid"
_LIFECYCLE_UNVALIDATED_RULE = "check.lifecycle-transition-unvalidated"
_SCOPE_DRIFT_RULE = "check.scope-drift"
_SCOPE_NOT_AUDITED_RULE = "check.scope-not-audited"


class _PlanLifecycleWalk(NamedTuple):
    drifts: List[_core.Drift]
    validated_transitions: int
    distinct_forward_statuses: List[str]
    unorderable_group_dates: List[str]


def _walk_plan_lifecycle_history(
    plan_path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
    project_context: Any = None,
) -> _PlanLifecycleWalk:
    """Walk a single plan's lifecycle history event groups (IPD 15joj-tuk98, IPD 62joq-pay64, IPD 35meb-cuc37).

    Reads ``artifact_meta.history`` for log-backed plans (primary reader per spec 45xew-rij49
    AC-1 and Section 4.2) and falls back to inline ``## Workflow history`` parsing only for
    unmigrated plans without metadata log events.

    Computes both transition-validity drifts (for ``check.lifecycle-transition-invalid``)
    and transition-coverage metadata (for ``check.lifecycle-transition-unvalidated``).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows.migrations.chain import MetadataSchemaError

    drift: List[_core.Drift] = []
    groups: Optional[List[Tuple[str, List[Tuple[str, str]], bool]]] = None

    id6 = _meta.read_mirror_id6(text)
    if not id6:
        st = _meta.read_text(text, record_type="ipd")
        id6 = st.id6 or st.loose_id

    if id6 and (project_context is not None or repo_root is not None):
        ctx = (
            project_context
            if project_context is not None
            else _meta_context_for_repo(repo_root)  # type: ignore[arg-type]
        )
        events: List[Dict[str, Any]] = []
        try:
            events = _meta.history(id6, project_context=ctx)
        except MetadataSchemaError:
            events = []
        except ValueError as exc:
            msg = str(exc)
            if "illegal-transition:" in msg or "transition-from-mismatch:" in msg:
                return _PlanLifecycleWalk(
                    drifts=[
                        enrich_drift(
                            _core.Drift(
                                str(plan_path),
                                _LIFECYCLE_INVALID_RULE,
                                f"recorded lifecycle transition history is invalid: {msg}",
                            ),
                            observed=msg,
                            required="a valid forward transition authored by the correct actor",
                            recovery="correct the plan history via `aw set <status> <id6>` "
                            "(or `aw ipd finalize` for the terminal transition)",
                        )
                    ],
                    validated_transitions=0,
                    distinct_forward_statuses=[],
                    unorderable_group_dates=[],
                )
            events = []
        has_log_events = any(
            isinstance(ev, dict) and ev.get("source") != "review-file" for ev in events
        )
        if has_log_events:
            groups = _life._plan_status_event_groups_from_history(events)
        else:
            groups = _life._plan_status_event_groups(text)
    else:
        groups = _life._plan_status_event_groups(text)

    prev: Optional[str] = None
    unvalidated: bool = False
    validated_count: int = 0
    distinct_forward: List[str] = []
    seen_forward: Set[str] = set()
    unorderable_dates: List[str] = []

    # Collect distinct forward statuses across all groups in order of appearance
    for _d, group_events, _ord in groups:
        for status, _a in group_events:
            if _life._status_rank(status) >= 0 and status not in seen_forward:
                seen_forward.add(status)
                distinct_forward.append(status)

    for _date, group_events, ordered in groups:
        if not ordered:
            if _date not in unorderable_dates:
                unorderable_dates.append(_date)
            forward_statuses = [
                s for s, _a in group_events if _life._status_rank(s) >= 0
            ]
            distinct = set(forward_statuses)
            if len(distinct) == 1:
                prev = forward_statuses[0]
                unvalidated = False
            else:
                prev = None
                unvalidated = True
            continue

        for status, actor in group_events:
            if unvalidated:
                prev = status
                unvalidated = False
                continue
            if prev is None:
                prev = status
                continue
            if status == prev:
                continue  # a same-status re-record (e.g. a duplicate `approved`) is not a transition
            # Only validate a transition whose TARGET is on the forward sequence; an alternate/
            # terminal disposition (superseded/not-executed/parked/reusable) is not a forward step.
            if _life._status_rank(status) < 0:
                prev = status
                continue
            check = _life.validate_transition(prev, status, actor=actor)
            validated_count += 1
            if not check.ok:
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            str(plan_path),
                            _LIFECYCLE_INVALID_RULE,
                            f"recorded lifecycle transition {prev!r} -> {status!r} is invalid: "
                            f"{check.reason}",
                        ),
                        observed=f"{prev} -> {status} (actor {actor})",
                        required="a valid forward transition authored by the correct actor",
                        recovery="correct the plan history via `aw set <status> <id6>` "
                        "(or `aw ipd finalize` for the terminal transition)",
                    )
                )
            prev = status

    return _PlanLifecycleWalk(
        drifts=drift,
        validated_transitions=validated_count,
        distinct_forward_statuses=distinct_forward,
        unorderable_group_dates=unorderable_dates,
    )


@_with_scan_once
def check_lifecycle_transitions(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Event-derived transition-validity (agentadhere Phase 3 E-01; catalog I-03; IPD 35meb-cuc37).

    For each pending plan, read its ordered status-transition event stream from
    ``artifact_meta.history`` (with inline ``## Workflow history`` fallback for unmigrated plans
    that have no metadata log events) and validate each consecutive transition with
    ``ipd_lifecycle.validate_transition``. A missing-predecessor, backwards, replay-rejected, or
    unauthorized-terminal transition in the recorded history is flagged. This runs ALONGSIDE the
    authoritative status read (it validates the recorded events, it does not replace the field).
    HONEST: the events are locally forgeable; this is a validity/consistency check, not a
    tamper-proof authority boundary.
    """
    drift: List[_core.Drift] = []
    ctx = _meta_context_for_repo(repo_root)
    for p in _iter_type_files(
        repo_root, "plans", include_untracked=include_untracked, include_retired=True
    ):
        # Scope to PENDING-lane plans only. Terminal-dir plans (executed/superseded/not-executed/
        # reusable) carry slimmed, annotated, pre-rule histories that legitimately predate this
        # check; retroactively re-litigating them would be a whole-tree false-positive explosion
        # (the same grandfathering principle as the commit-scoped status-untooled/terminal gates).
        # Pass include_retired=True so a pending plan whose mirror status was illegally flipped
        # to a terminal status (e.g. `executed`) is not silently skipped by is_retired().
        if "pending" not in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        walk = _walk_plan_lifecycle_history(
            p, text, repo_root=repo_root, project_context=ctx
        )
        drift.extend(walk.drifts)
    return drift


@_with_scan_once
def check_lifecycle_transition_coverage(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Lifecycle transition coverage companion (IPD 62joq-pay64 E-02; catalog I-03; IPD 35meb-cuc37).

    Reads ``artifact_meta.history`` as the primary history source for log-backed pending plans
    (falling back to inline ``## Workflow history`` for unmigrated plans without log events) and
    reports when the lifecycle-transition gate examined a pending plan carrying two or more
    distinct forward lifecycle statuses, yet validated zero transitions. Structured schema-2
    events carry monotonic per-artifact ``seq`` (spec 45xew-rij49 4.2), so coverage loss now
    applies only when legacy inline or migrated ``legacy`` history entries collapse onto one date.
    Advisory only (`info`), so `artifact_core.drift_exit_code` exempts it and cannot fail a gate.
    """
    drift: List[_core.Drift] = []
    ctx = _meta_context_for_repo(repo_root)
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        # Scope to PENDING-lane plans only. Terminal-dir plans carry slimmed pre-rule histories;
        # the companion inherits this scoping for the same reason.
        if "pending" not in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        walk = _walk_plan_lifecycle_history(
            p, text, repo_root=repo_root, project_context=ctx
        )
        if len(walk.distinct_forward_statuses) >= 2 and walk.validated_transitions == 0:
            distinct_str = ", ".join(walk.distinct_forward_statuses)
            dates_str = (
                ", ".join(walk.unorderable_group_dates)
                if walk.unorderable_group_dates
                else "none"
            )
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(p),
                        _LIFECYCLE_UNVALIDATED_RULE,
                        f"lifecycle gate validated 0 transitions for plan with "
                        f"{len(walk.distinct_forward_statuses)} distinct forward statuses "
                        f"({distinct_str}); unorderable group dates: {dates_str}",
                    ),
                    observed=(
                        f"0 transitions validated across statuses: {distinct_str} "
                        f"(unorderable dates: {dates_str})"
                    ),
                    required="a verifiable lifecycle transition order across distinct statuses",
                    recovery=(
                        "order legacy history entries across distinct dates or record "
                        "transitions via aw set (which assigns monotonic per-artifact seq)"
                    ),
                )
            )
    return drift


def _plan_disposition(repo_root: Path, plan_path: Path) -> Optional[str]:
    """The plan's lifecycle DISPOSITION: the FIRST path component under the plans dir.

    Deliberately the first component, NOT ``plan_path.parent.name``: ``aw archive plans`` shards a
    terminal plan into ``<disposition>/YYYYMM/`` (``plans_archive._shard_target``), so a
    parent-directory test would silently stop recognizing a sharded plan as terminal. This reuses the
    derivation ``plans_index.scan_plans`` already established (``rel.split("/", 1)[0]``) rather than
    inventing a third one. Returns None when the plan cannot be located under any plans dir.
    """
    try:
        resolved = plan_path.resolve()
    except OSError:
        return None
    for plans_dir in _type_dirs(repo_root, "plans"):
        try:
            rel = resolved.relative_to(plans_dir.resolve()).as_posix()
        except (ValueError, OSError):
            continue
        return rel.split("/", 1)[0] if "/" in rel else None
    return None


def _receipt_is_live(repo_root: Path, plan_path: Path, receipt: Dict) -> bool:
    """True when ``receipt`` can still describe an IN-FLIGHT execution (IPD 85rer-biz97 E-01/E-02).

    A begin receipt is execution AUTHORITY for one in-flight plan. Once that authority is spent the
    receipt must no longer drive a SCOPE ADVISORY about the current working tree, because the frozen
    base it carries no longer describes work any live execution owns. Two cases are rejected:

    * TERMINAL PLAN (DEFENSE-IN-DEPTH, NOT THE ACTIVE SUPPRESSOR) - the plan file sits in a terminal
      lifecycle directory (``plans.TERMINAL``: executed/superseded/not-executed). This inner branch is
      defense-in-depth: the active suppressor today is :func:`_iter_type_files`' retired-path filter
      via :func:`is_retired`, whose retired path segments are a strict superset of ``plans.TERMINAL``,
      so a terminal plan is never yielded to :func:`check_scope_drift`'s loop and its receipt is never
      read. The outer filter is load-bearing because yielding retired plans carries a measured cost:
      1183 plans with retired included versus 116 without (10.2x plan count and +55% median wall time,
      measured 2026-10-01), breaking the fast no-op pre-commit invariant. Both the outer suppressor
      and this inner defense-in-depth branch are pinned by ``tests/test_receipt_liveness_suppressors.py``.
      Disposition is read from the plan's PATH, not from its ``Status:`` text, because the directory
      is the authoritative encoding (the lifecycle setters move the file as the authoritative act)
      and status text may legitimately lag the move.
    * UNREACHABLE BASE - ``base_head`` is not an ancestor of HEAD, so the frozen baseline does not
      describe this history and a diff against it is meaningless.

    IMPORTANT, and the reason this is a liveness test for an ADVISORY only: a terminal plan's receipt
    is NOT necessarily garbage. A finalize journal in ``committed-incomplete`` re-runs finalize
    against a plan ALREADY in ``executed/`` (``ipd_lifecycle.finalize`` resume path), and the receipt
    is consumed only on the clean-complete path. So "terminal" licenses IGNORING the receipt here; it
    never licenses deleting it.

    FAIL SAFE, NOT FAIL OPEN (E-02): when liveness cannot be determined (git unavailable, unreadable
    path, ``merge-base`` error) the receipt is treated as NOT live and skipped. The asymmetry is
    deliberate and must not later be "corrected": a false refusal blocks a legitimate commit, while a
    missed advisory is recoverable, and this rule is explicitly documented as best-effort local
    FEEDBACK rather than an authority boundary (``hooks/precommit_scope_gate.py:17-19``: "git hooks
    are LOCAL, not cloned by default, and skippable with ``--no-verify``. This is OPT-IN best-effort
    FEEDBACK, not an authority boundary; the authoritative boundary is phase-5 CI running the same
    engine."). WHAT THIS DIRECTION COSTS, stated plainly: an environment where git cannot run
    silently disables this rule entirely rather than reporting that it could not run. That is
    acceptable ONLY because the authoritative boundary is CI (``.github/workflows/tests.yml`` runs
    ``aw check`` fail-closed) and NOT this local rule.

    WHAT THESE TWO TESTS DO **NOT** COVER, stated because their absence was mistaken for exhaustive
    and cost a graduation to discover (rcptstale ``45feg-toh77``, backlog ``83ken-kor75``). LIVENESS IS NOT
    DISTANCE, and distance is not staleness. A plan sitting in ``pending/`` whose ``base_head`` IS an
    ancestor of HEAD passes BOTH tests here while being arbitrarily far behind: measured 2026-09-22
    across six live receipts, 4 to 344 non-merge commits, five of the six holding a lane worktree that
    was being actively worked. Nothing about such a base is stale in the sense of WRONG - it is
    correctly frozen for an execution still in flight - so no third test was added here. The defect
    those receipts produced was MISATTRIBUTION rather than spent authority: all 350 findings named
    OTHER agents' commits, because the advisory compared the frozen base against whichever tree the
    command happened to run in. That is fixed in :func:`check_scope_drift` by selecting the EXECUTION
    TREE (see :func:`_plan_execution_tree`), not by widening liveness, and deliberately so: this
    predicate answers "is this authority spent", which is a different question from "which tree does
    this authority describe".
    """
    from agent_workflows import plans as _plans

    try:
        disposition = _plan_disposition(repo_root, plan_path)
        if disposition is not None and disposition in _plans.TERMINAL:
            return False
        base_head = str(receipt.get("base_head") or "").strip()
        if not base_head:
            return False
        rc, _out, _err = _git_capture(
            repo_root, ["merge-base", "--is-ancestor", base_head, "HEAD"]
        )
        if rc != 0:
            return (
                False  # unreachable/unknown base, or git could not answer -> not live
            )
    except Exception:
        # Fail safe (see the docstring): an undeterminable liveness is treated as NOT live. This
        # local `except` is deliberate and must NOT be left to the aggregator's blanket
        # `except Exception` in `check_commit_invariants`, which would also swallow a genuine bug in
        # the comparison below.
        return False
    return True


#: How many offending paths a collapsed `check.scope-drift` finding NAMES before it tails off into
#: "and N more". Bounded rather than unlimited so one finding stays readable in a pre-commit hook's
#: stderr, and never zero: a finding that reports only a number is unactionable, which is half the
#: defect the collapse exists to fix (rcptstale `45feg-toh77` E-05).
_SCOPE_DRIFT_PATHS_NAMED = 10


def _summarize_paths(paths: Sequence[str]) -> str:
    """Render offending paths for ONE collapsed finding: every path, or the first N and a count tail.

    The tail says how many were withheld, so the reader always learns the true total rather than
    silently seeing a truncated list. Total is recoverable from the finding either way, because the
    detail states the count separately.
    """
    named = list(paths[:_SCOPE_DRIFT_PATHS_NAMED])
    rendered = ", ".join(repr(p) for p in named)
    remainder = len(paths) - len(named)
    if remainder > 0:
        rendered += f", and {remainder} more"
    return rendered


def _plan_execution_tree(
    repo_root: Path,
    plan_id: str,
    base_head: str,
    *,
    recorded_branch: Optional[str] = None,
) -> Optional[Path]:
    """The TREE whose changes this plan's frozen ``base_head`` can honestly be compared against.

    Returns the plan's ISOLATED LANE WORKTREE when one exists and the frozen base is an ancestor of
    that lane's HEAD, and ``None`` otherwise. ``None`` means "no tree this advisory may speak about",
    and :func:`check_scope_drift` then reports NOTHING for the plan (or emits an advisory via
    ``check.scope-not-audited`` if an irreconcilable work-holding lane exists).

    WHY A TREE AND NOT A BASELINE (rcptstale ``45feg-toh77`` OQ-01, maintainer ruling 2026-09-10). The
    advisory's subject is a lane-isolated execution's OWN tree. Asked which of five candidate
    BASELINES the rule should compare against (the frozen base as-is, the merge-base, the plan's own
    commits, an age-gated skip, or commit-cohesion attribution), the maintainer rejected the axis:
    "This was intended to work on things like IPDs worked on in isolated worktrees not in items worked
    on in main ... I don't see a way to do this in main if more than one entity (human or agent) is
    working on main." That is correct, and it is why cohesion attribution was WITHDRAWN rather than
    deferred: measured 2026-09-22 it cut 350 findings to 164, but none of those 164 is verified to be
    the author's own work, so it would have bought quiet by compressing a misdirected measurement.
    Measuring the lane yields the answer on EVIDENCE: for the same six receipts the lane-measured
    out-of-scope counts were 0, 1, 5, 9 and 0, with one plan having no lane at all.

    ACCEPTED COST, stated because it is a REAL loss of coverage and nobody may later reintroduce a
    main-checkout comparison by calling it an oversight. Work performed by hand DIRECTLY in a shared
    main checkout now gets NO scope advisory at all. The maintainer accepted that explicitly, on the
    ground that no honest attribution exists there when several parties share one tree, and declined
    the offered variant that additionally printed a "scope not checked, not lane-isolated" line in
    favor of the plain silent form.

    THE ANCESTRY CHECK IS NOT REDUNDANT with :func:`_receipt_is_live`, which asks about THIS tree's
    HEAD. The first question is WHICH lane: an execution may have been attempt-scoped into
    ``aw/lane/<id6>_attemptN`` by ``allocate_worktree``, leaving the canonical lane behind. When the
    plan's begin receipt records a ``lane`` block (65cew-woy62 `69sar-dic27` E-04), that recorded identity
    answers the question directly: the function resolves the recorded branch with
    :func:`worktree_lease.lane_id_from_branch`, inspects it via :func:`worktree_lease.inspect_lane`,
    requires its worktree directory to exist, and applies the ancestry check
    ``git merge-base --is-ancestor <base_head> HEAD`` in it. If the recorded branch no longer
    resolves, its worktree directory is gone, or the ancestry check fails, this function returns
    ``None`` (never falling through to candidate enumeration, because selecting a sibling would
    reintroduce the F-13 heuristic misattribution in the exact case the record exists to settle;
    silence is the safe, expected answer). For receipts that record no lane (receipts predating schema
    v3 or lanes allocated without a begin receipt), the candidate-enumerating resolver
    (:func:`worktree_lease.enumerate_lane_candidates`, 92nox-tiz73 `75vic-kot72` E-02) remains the fallback:
    it enumerates all lane branches for ``plan_id`` and selects by receipt base descent. Among
    candidates whose HEAD descends from ``base_head``, preference is given to a candidate holding
    work over an empty one, then to the highest attempt number (because attempt-scoping means a
    later attempt displaced an earlier one). When no candidate descends from ``base_head``, this
    function returns ``None``; only a genuinely irreconcilable execution whose lane holds work now
    reaches the ``check.scope-not-audited`` advisory (E-04).

    Single-tree checkouts and temp-repo fixtures are unaffected in the case that matters: a plan with
    no lane is silent, which is the rule's new contract rather than a fallback.
    """
    from agent_workflows import worktree_lease as _lease

    try:
        if recorded_branch:
            lane_id = _lease.lane_id_from_branch(recorded_branch)
            if not lane_id:
                return None
            state = _lease.inspect_lane(Path(repo_root), lane_id, base_commit=base_head)
            if not state.worktree_path or not state.worktree_path.is_dir():
                return None
            rc, _out, _err = _git_capture(
                state.worktree_path,
                ["merge-base", "--is-ancestor", base_head, "HEAD"],
            )
            if rc != 0:
                return None
            return state.worktree_path

        candidates = _lease.enumerate_lane_candidates(
            Path(repo_root), plan_id, base_head
        )
        consistent = [
            c
            for c in candidates
            if c.receipt_consistent
            and c.state.worktree_path
            and c.state.worktree_path.is_dir()
        ]
        if not consistent:
            return None
        selected = max(
            consistent,
            key=lambda c: (1 if c.state.holds_work else 0, c.attempt),
        )
        return selected.state.worktree_path
    except Exception:
        # Lane resolution is best-effort DISCOVERY, not an authority boundary, and the whole body is
        # guarded for the same reason `_receipt_is_live` fails safe: a rule that cannot establish its
        # SUBJECT must not invent one. Guarding the whole body rather than only the inspection is
        # deliberate - the ancestry probe shells out to git too, so an environment where git cannot
        # run must reach the same silent answer by either route. See `_receipt_is_live` for the cost
        # this direction accepts.
        return None


def check_scope_drift(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Declared-file-scope drift (agentadhere Phase 3 E-02; catalog I-01).

    For each plan that has a LIVE begin receipt, compare the paths this execution changed since the
    frozen base against the plan's declared Scope-Paths, REUSING the finalize scope helpers
    (``_paths_changed_by_this_execution``/``_scope_match``/``_frozen_scope_paths``/
    ``_is_implicitly_allowed``/``scope_reasons_from_receipt``) - no forked comparator. A changed path
    outside the allowlist is flagged unless it has a non-empty exact normalized per-path justification
    recorded in ``receipt["scope_justifications"]``. Justified paths are omitted from
    ``check.scope-drift`` findings while remaining subject to permanent attestation at
    ``aw ipd finalize``. A ``grandfathered``/absent Scope-Paths carries no allowlist (empty frozen
    list), so it is advisory-satisfied (never hard-flagged), honoring the sentinel.

    LIVE is checked by ``_receipt_is_live`` and is narrower than "a receipt exists" (IPD 85rer-biz97): a
    receipt is IGNORED when (1) its plan sits in a TERMINAL lifecycle directory
    (executed/superseded/not-executed, read from the plan's path so a ``<disposition>/YYYYMM/`` shard
    still counts), or (2) its frozen ``base_head`` is NOT an ancestor of HEAD, so the baseline no
    longer describes this history. Both cases are receipts that cannot describe work in progress, and
    comparing the whole working tree against them attributed other agents' uncommitted files to a
    finished plan. Liveness FAILS SAFE (undeterminable -> skip); see ``_receipt_is_live`` for the
    rationale and its cost. Ignoring a terminal plan's receipt here is an ADVISORY decision only and
    is NOT a claim that the receipt is dead - it may still be required by an unfinished finalize
    transaction, and nothing here deletes one.

    WHICH TREE IS MEASURED IS PART OF THE RULE (rcptstale ``45feg-toh77``, backlog ``83ken-kor75``, maintainer
    ruling 2026-09-10). The comparison runs against the plan's ISOLATED LANE WORKTREE, resolved by
    :func:`_plan_execution_tree`, and a plan with no usable lane is reported on NOT AT ALL (or receives
    a ``check.scope-not-audited`` advisory if it holds work in an irreconcilable lane). When the begin
    receipt records a ``lane`` block (65cew-woy62 `69sar-dic27` E-04), that recorded identity is preferred directly;
    for receipts without one, candidate enumeration is the fallback. Before this, the rule diffed the
    frozen base against whichever tree the command happened to run in, which in a shared checkout is
    every co-worker's commits: measured 2026-09-22 at HEAD ``132e8333``, 350 findings across six plans
    (216/94/21/11/6/2), of which 350 of 350 were COMMITTED intervening history and 0 were working-tree
    changes, while the same six measured in their own lanes yielded 9/5/1/0 and two plans with no usable
    lane. The accepted cost is that hand work in a shared main checkout gets no advisory at all; see
    :func:`_plan_execution_tree` for why, and do not reintroduce a main-tree comparison on the argument
    that coverage was lost by accident.

    ONE FINDING PER PLAN, NOT ONE PER PATH. The finding carries the COUNT and the offending paths in
    its detail (bounded, with an explicit "and N more" tail) rather than multiplying into one Drift per
    file. A single frozen base used to emit one finding per intervening file, which is how 350 findings
    came from six causes and how a real signal became volume readers learn to skip. The collapse is
    UNCONDITIONAL (no threshold): a threshold is exactly the kind of unprincipled cutoff ``83ken-kor75``
    rejected for receipt expiry, and the measured distribution shows no long tail of small honest
    drifts a threshold would preserve. The paths are NEVER dropped, because a plan genuinely touching
    three undeclared files must still say WHICH three; only their repetition as separate findings is.
    ``(rule, location)`` is unchanged by construction - the location was already the plan file - which
    is what ``tests/test_check_ci_local_parity.py`` guards as CI-versus-local invocation-shape parity,
    and ``recovery`` stays populated because the opt-in pre-commit gate prints that field verbatim
    as its teaching message.
    """
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows import worktree_lease as _lease

    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        st_obj, text = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue
        plan_id = _meta_declared_id6(st_obj)
        if not plan_id:
            continue
        receipt = _life.read_receipt(repo_root, plan_id)
        if not receipt:
            continue  # no active execution -> nothing to reconcile
        if not _receipt_is_live(repo_root, p, receipt):
            continue  # spent authority (terminal plan / unreachable base) -> not an in-flight scope
        base_head = str(receipt.get("base_head") or "").strip()
        if not base_head or base_head == "unversioned":
            continue
        if text is None:
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
        scope_paths = _life._frozen_scope_paths(text, state=st_obj)
        if not scope_paths:
            continue  # grandfathered/absent allowlist: advisory-satisfied, not hard-flagged
        try:
            plan_rel = str(p.resolve().relative_to(Path(repo_root).resolve())).replace(
                "\\", "/"
            )
        except (ValueError, OSError):
            plan_rel = p.name
        lane_block = receipt.get("lane")
        recorded_branch = (
            lane_block.get("branch")
            if isinstance(lane_block, dict) and lane_block.get("branch")
            else None
        )
        # WHICH TREE: the plan's isolated lane, or nothing at all. See `_plan_execution_tree`.
        if recorded_branch:
            exec_tree = _plan_execution_tree(
                repo_root, plan_id, base_head, recorded_branch=recorded_branch
            )
        else:
            exec_tree = _plan_execution_tree(repo_root, plan_id, base_head)
        if exec_tree is None:
            # Declared-file-scope unauditable advisory (92nox-tiz73, IPD 75vic-kot72 E-04; 65cew-woy62 69sar-dic27 E-04).
            # Fires ONLY when:
            # (1) receipt is live (checked above)
            # (2) Scope-Paths is non-empty (checked above)
            # (3) at least one lane candidate exists and holds work
            # (4) no candidate's HEAD descends from the receipt base
            # For a receipt WITH a recorded lane, evaluated over the RECORDED lane only (so an
            # abandoned sibling cannot raise an advisory about an execution whose lane is known).
            # For a receipt WITHOUT one, evaluated over all candidate branches.
            if recorded_branch:
                rec_lane_id = _lease.lane_id_from_branch(recorded_branch)
                rec_state = (
                    _lease.inspect_lane(
                        Path(repo_root), rec_lane_id, base_commit=base_head
                    )
                    if rec_lane_id
                    else None
                )
                if rec_state and rec_state.exists and rec_state.holds_work:
                    rc = 1
                    if rec_state.worktree_path and rec_state.worktree_path.is_dir():
                        rc, _, _ = _git_capture(
                            rec_state.worktree_path,
                            ["merge-base", "--is-ancestor", base_head, "HEAD"],
                        )
                    elif rec_state.head or rec_state.branch:
                        rc, _, _ = _git_capture(
                            Path(repo_root),
                            [
                                "merge-base",
                                "--is-ancestor",
                                base_head,
                                rec_state.head or rec_state.branch,
                            ],
                        )
                    if rc != 0:
                        drift.append(
                            enrich_drift(
                                _core.Drift(
                                    str(p),
                                    _SCOPE_NOT_AUDITED_RULE,
                                    f"Plan {plan_id} execution scope was not audited: lane branch"
                                    f" found ({recorded_branch} (base: {rec_state.base_sha[:8] if rec_state.base_sha else 'unknown'})) does not descend from frozen receipt base {base_head[:8]}; "
                                    "finalize remains the enforcement point",
                                ),
                                observed=f"lane branches found: {recorded_branch} (base: {rec_state.base_sha[:8] if rec_state.base_sha else 'unknown'})",
                                required=f"a lane branch descending from frozen receipt base {base_head[:8]}",
                                recovery="reconcile changes at `aw ipd finalize` (finalize remains the enforcement point)",
                            )
                        )
            else:
                candidates = _lease.enumerate_lane_candidates(
                    Path(repo_root), plan_id, base_head
                )
                holds_work_candidates = [
                    c for c in candidates if c.state.exists and c.state.holds_work
                ]
                has_descendant = any(c.receipt_consistent for c in candidates)
                if holds_work_candidates and not has_descendant:
                    lane_descs = [
                        f"{c.branch} (base: {c.base_sha[:8] if c.base_sha else 'unknown'})"
                        for c in candidates
                    ]
                    lanes_str = ", ".join(lane_descs)
                    branch_label = (
                        "lane branch" if len(candidates) == 1 else "lane branches"
                    )
                    verb = (
                        "does not descend" if len(candidates) == 1 else "do not descend"
                    )
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                str(p),
                                _SCOPE_NOT_AUDITED_RULE,
                                f"Plan {plan_id} execution scope was not audited: {branch_label}"
                                f" found ({lanes_str}) {verb} from frozen receipt base {base_head[:8]}; "
                                "finalize remains the enforcement point",
                            ),
                            observed=f"lane branches found: {lanes_str}",
                            required=f"a lane branch descending from frozen receipt base {base_head[:8]}",
                            recovery="reconcile changes at `aw ipd finalize` (finalize remains the enforcement point)",
                        )
                    )
            continue  # not lane-isolated (or the lane's base is unusable) -> no honest subject
        changed = _life._paths_changed_by_this_execution(exec_tree, base_head)
        recorded_reasons = _life.scope_reasons_from_receipt(receipt)
        out_of_scope = [
            c
            for c in changed
            # `.aw/state/` and `.aw/worktrees/` are gitignored RUNTIME scratch (receipts, journals,
            # per-lane worktrees) - never part of a declared scope; exclude defensively in case a
            # repo has not gitignored them (git status normally elides them).
            if not c.replace("\\", "/").startswith((".aw/state/", ".aw/worktrees/"))
            and not _life._is_implicitly_allowed(c, plan_rel)
            and not any(_life._scope_match(c, pat) for pat in scope_paths)
            and _life._normalize_reconcile_rel_path(c) not in recorded_reasons
        ]
        offenders = sorted(set(out_of_scope))
        if not offenders:
            continue
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _SCOPE_DRIFT_RULE,
                    f"{len(offenders)} changed path"
                    + ("s are" if len(offenders) != 1 else " is")
                    + " outside the plan's declared Scope-Paths: "
                    + _summarize_paths(offenders),
                ),
                observed=f"changed ({len(offenders)}): " + _summarize_paths(offenders),
                required="a change within the declared Scope-Paths: "
                + ", ".join(scope_paths),
                recovery=(
                    "restrict the change to Scope-Paths, record a justification with "
                    f"`aw commit {plan_id} --scope-reason <path>=<why>`, declare the path in the "
                    "plan's Scope-Paths (then re-`aw ipd begin`), or reconcile it at `aw ipd finalize`"
                ),
            )
        )
    return drift


# ======================================================================================
# wslayout Order 05 (97hag-wup16), spec 69pev-qin86 Section 6.2: workspace layout health.
#
# ONE loader and ONE rule, shared by `aw layout` (which needs to KNOW which document it is
# showing) and by `aw check` / `aw doctor` (which need to REPORT that the document is absent or
# stale). Sharing the loader is the point: if the inspector and the checker parsed the emitted
# file differently, the CLI could display a document the checker calls invalid.
# ======================================================================================


def load_emitted_layout(repo_root: Path) -> Tuple[Optional[Dict], str]:
    """Load the install-emitted `.aw/system/layout.json`.

    Returns ``(document, error)``. Exactly one side is meaningful: on success ``document`` is the
    parsed mapping and ``error`` is ``""``; on failure ``document`` is ``None`` and ``error`` is a
    short human-readable reason.

    ABSENCE IS NOT AN ERROR HERE, and that asymmetry is deliberate. Spec Section 2.3 makes the file
    GITIGNORED, so a fresh clone legitimately has none; this loader therefore reports absence with
    the plain reason ``"absent"`` and lets each caller decide what it means (`aw layout` falls back
    to the in-process model; `aw check` reports it only when the workspace is actually installed).
    A file that exists but is unreadable, unparseable, or not a JSON OBJECT is a genuinely different
    condition and gets its own reason string.
    """

    import json
    from agent_workflows.project_context import project_system_dir

    target = project_system_dir(repo_root) / "layout.json"
    if not target.is_file():
        return None, "absent"
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"unreadable: {exc}"
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(doc, dict):
        return None, f"not a JSON object (got {type(doc).__name__})"
    return doc, ""


def check_system_layout(repo_root: Path) -> List[_core.Drift]:
    """Check workspace layout artifact presence and consistency (spec 69pev-qin86 Section 6.2).

    Emits at most one finding, using one of two rules:

    * ``check.system-layout-missing`` (severity ``info``, advisory; ``drift_exit_code`` returns 0) -
      the workspace carries ``.aw/system/VERSION`` but ``.aw/system/layout.json`` (or its sibling
      schema) is absent. Because ``.aw/system/VERSION`` is tracked in git while the emitted layout
      files are gitignored in ``.aw/.gitignore``, fresh clones and isolated git worktrees land in
      this state by design. Reporting at ``info`` surfaces the ``aw install`` recovery guidance
      without causing ``aw check all`` or ``aw doctor`` to exit 1, following the
      ``check.stale-index-missing`` precedent.
    * ``check.system-layout-drift`` (severity ``warning``, failing; ``drift_exit_code`` returns 1) -
      the emitted ``.aw/system/layout.json`` file exists on disk but is unreadable, invalid JSON,
      missing required schema keys, declares the wrong ``schema_version``, or has a
      ``framework_version`` that disagrees with ``.aw/system/VERSION``. Because the emitted files
      are gitignored, this rule is the failing backstop for stale or invalid emitted documents.

    Gating on ``.aw/system/VERSION`` (the marker read by ``engine.read_installed_version``)
    silences repositories where ``agent-workflows`` was never installed and legacy ``.agents/``
    layouts that ``engine.emit_layout_artifacts`` skips.

    Read-only and deterministic: reads at most three files and writes nothing.
    """

    root = Path(repo_root)
    installed_version = _engine.read_installed_version(root)
    if not installed_version:
        return []  # case (a): not an installed AW workspace; nothing can be missing or stale

    json_rel = _engine.AW_LAYOUT_JSON_PATH
    schema_rel = _engine.AW_LAYOUT_SCHEMA_PATH
    recovery = "run 'aw install' to regenerate the emitted layout document"

    doc, err = load_emitted_layout(root)
    if doc is None and err == "absent":
        return [
            enrich_drift(
                _core.Drift(
                    json_rel,
                    "check.system-layout-missing",
                    f"installed workspace (version {installed_version}) has no emitted layout document; "
                    "non-Python consumers cannot read the hierarchy until an install "
                    "regenerates it",
                ),
                observed="absent",
                required="present (emitted by 'aw install')",
                recovery=recovery,
            )
        ]
    if doc is None:
        return [
            enrich_drift(
                _core.Drift(
                    json_rel,
                    "check.system-layout-drift",
                    f"emitted layout document is unusable ({err})",
                ),
                observed=err,
                required="a readable JSON object",
                recovery=recovery,
            )
        ]

    # Structural validity is checked against the MODEL's own required keys rather than a
    # hand-copied list, so a future schema change cannot leave this rule asserting a stale shape.
    from agent_workflows import layout as _layout

    model = _layout.build_default_layout()
    required = model.to_schema().get("required") or []
    missing_keys = [key for key in required if key not in doc]
    if missing_keys:
        return [
            enrich_drift(
                _core.Drift(
                    json_rel,
                    "check.system-layout-drift",
                    "emitted layout document is missing required key(s): {0}".format(
                        ", ".join(sorted(missing_keys))
                    ),
                ),
                observed="missing {0}".format(", ".join(sorted(missing_keys))),
                required="every key required by the current layout schema",
                recovery=recovery,
            )
        ]

    if doc.get("schema_version") != model.schema_version:
        return [
            enrich_drift(
                _core.Drift(
                    json_rel,
                    "check.system-layout-drift",
                    "emitted layout document declares schema_version {0!r}, but this "
                    "framework emits {1!r}".format(
                        doc.get("schema_version"), model.schema_version
                    ),
                ),
                observed=str(doc.get("schema_version")),
                required=str(model.schema_version),
                recovery=recovery,
            )
        ]

    emitted_version = doc.get("framework_version")
    if emitted_version != installed_version:
        return [
            enrich_drift(
                _core.Drift(
                    json_rel,
                    "check.system-layout-drift",
                    f"emitted layout document is stale: framework_version {emitted_version!r} does not "
                    f"match the installed {_engine.VERSION_FILE} ({installed_version!r})",
                ),
                observed=str(emitted_version),
                required=installed_version,
                recovery=recovery,
            )
        ]

    # The SCHEMA sibling is reported last and as `missing`, not `drift`: the document itself is
    # fine, and the absent artifact is the local validation surface spec Section 6.1 item 3 emits
    # alongside it, so the remedy is the same regeneration.
    from agent_workflows.project_context import project_system_dir

    if not (project_system_dir(root) / "layout.schema.json").is_file():
        return [
            enrich_drift(
                _core.Drift(
                    schema_rel,
                    "check.system-layout-missing",
                    "emitted layout document is present and current, but its JSON Schema "
                    "sibling is absent, so a non-Python consumer cannot validate it locally",
                ),
                observed="absent",
                required="present (emitted by 'aw install')",
                recovery=recovery,
            )
        ]

    return []


def check_commit_invariants(repo_root: Path) -> List[_core.Drift]:
    """Aggregate the SHARED commit-scoped invariant rules for a pre-commit gate (agentadhere Phase 4,
    IPD 26xoc-nix32 E-01; DECISION 17-26xoc-nix32-D1).

    This COMPOSES the already-shared, commit/receipt-scoped rules - it introduces NO new policy
    logic, so the pre-commit hook that delegates here and ``aw check`` can never diverge (each
    finding still originates from its existing shared rule):

    * ``check.status-untooled`` (``check_status_untooled``) - a staged hand-edited intermediate
      plan status change;
    * ``check.staged-illegal-backlog-transition`` (``check_staged_illegal_backlog_transition``) - a
      staged hand-edited illegal backlog status transition;
    * ``check.meta-mirror-drift`` (``check_staged_meta_mirror_drift``) and ``check.meta-log-append``
      (``check_staged_meta_log_append``) - the post-cutover log-format rules (IPD 28wum-fon85), dormant
      until a ``meta/*.jsonl`` log is in the index;
    * ``check.blocking-item-closed-without-gate`` (``check_release_gate_consistency``) - a staged
      release-blocking backlog item closed without a preserved gate;
    * ``check.scope-drift`` (``check_scope_drift``) - for a plan with a LIVE begin receipt, a
      changed path outside its declared ``Scope-Paths`` (findings 5.3: enforce the staged-paths-
      within-declared-scope INVARIANT, not the command syntax). LIVE is verified, not assumed (IPD
      85rer-biz97): a receipt is IGNORED when its plan is in a TERMINAL lifecycle directory or when its
      frozen ``base_head`` is not an ancestor of HEAD, since neither can describe an in-flight
      execution. That liveness test fails SAFE (undeterminable -> skip), consistent with this being
      best-effort local feedback; see ``_receipt_is_live``. The comparison measures the plan's
      ISOLATED LANE WORKTREE and is SILENT for a plan that has none (rcptstale ``45feg-toh77``), so hand
      work in a shared main checkout is NOT gated here; and it emits ONE finding per plan carrying
      the count and the offending paths, not one per path.

    Each rule is commit/receipt-scoped, so on an ordinary clean commit this is a fast no-op. The
    per-drift ``recovery`` field (from the versioned finding shape) is what the hook TEACHES. HONEST
    LIMIT: this is a LOCAL best-effort gate (``--no-verify`` bypasses it, not cloned by default); the
    portable authority is ``aw check`` + CI.
    """
    repo_root = Path(repo_root)
    base_ctx = _git_read_at_context(repo_root)
    repo_dir, rel_records = _staged_meta_layout(repo_root, base_ctx)
    owner_root = _resolve_owner_root_for_records_repo(repo_root, repo_dir, rel_records)
    drift: List[_core.Drift] = []
    for fn, target in (
        (check_status_untooled, repo_root),
        (check_staged_illegal_backlog_transition, repo_root),
        (check_staged_meta_mirror_drift, repo_root),
        (check_staged_meta_log_append, repo_root),
        (check_release_gate_consistency, repo_root),
        (check_scope_drift, owner_root),
    ):
        try:
            drift.extend(fn(target))
        except Exception:
            # A single rule's failure must not take down the whole pre-commit gate.
            continue
    # Enrich each drift with its registry metadata + recovery so the hook can teach the fix.
    return [enrich_drift(d) if not d.recovery else d for d in drift]


_PUSH_UNAUTHORIZED_RULE = "check.push-unauthorized"

# The env var an operator may set to acknowledge they are performing an authorized push. This is a
# LOCAL convenience acknowledgement ONLY - it is visible to and settable by the agent, so it is NOT
# independent authorization (findings 5.5). The pre-push hook uses it purely to distinguish an
# intended push from an accidental one; the AUTHORITATIVE control is a protected remote branch /
# required CI / brokered credential (the deferred external-authority set).
PUSH_ACK_ENV = "AW_PUSH_AUTHORIZED"


def check_push_authorization(repo_root: Path, ack: bool = False) -> List[_core.Drift]:
    """Pre-push authorization FEEDBACK (agentadhere Phase 4, IPD 26xoc-nix32 E-02; catalog I-02).

    Returns a single ``check.push-unauthorized`` drift when ``ack`` is falsey (no local
    acknowledgement of an intended push), so the pre-push hook can PREVENT an accidental push and
    EXPLAIN what real authorization requires. HONEST (findings 5.5): this is LOCAL feedback only - a
    local env acknowledgement is NOT independent authorization (the agent can set it), and the hook
    is bypassable with ``--no-verify`` and not cloned by default. The AUTHORITATIVE boundary is a
    protected remote branch / required CI / brokered credential (the deferred external-authority
    set); this rule NEVER claims to be that boundary.
    """
    if ack:
        return []
    return [
        enrich_drift(
            _core.Drift(
                "<push>",
                _PUSH_UNAUTHORIZED_RULE,
                "a push was attempted with no local authorization acknowledgement; this LOCAL hook "
                "prevents an accidental push. It is NOT an authority boundary (it is bypassable and "
                "not cloned by default); real push authorization is a protected branch / required CI "
                "/ brokered credential",
            ),
            observed="push attempted without acknowledgement",
            required="an intended, externally-authorized push",
            recovery=f"if this push is intended and authorized, set {PUSH_ACK_ENV}=1 to acknowledge "
            "(local convenience only), or push through the authorized path (protected branch / CI)",
        )
    ]


@_with_scan_once
def check_type(
    repo_root: Path,
    record_type: str,
    names_only: bool = False,
    legacy: bool = False,
    _from_all: bool = False,
    include_untracked: bool = False,
    include_retired: bool = False,
    *,
    require_peers: bool = False,
) -> List[_core.Drift]:
    """Compose the supported sub-checks for one type into a single Drift list."""
    kinds = SUPPORTED.get(record_type)
    if kinds is None:
        if _from_all:
            return []
        return [
            _core.Drift(
                record_type, "check.type-unsupported", "no checks for this type"
            )
        ]
    drift: List[_core.Drift] = []
    if names_only:
        if "names" in kinds:
            drift.extend(
                check_names(
                    repo_root,
                    record_type,
                    legacy=legacy,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        return drift
    if "names" in kinds:
        drift.extend(
            check_names(
                repo_root,
                record_type,
                legacy=legacy,
                include_untracked=include_untracked,
                include_retired=include_retired,
            )
        )
    if "content" in kinds:
        drift.extend(
            check_content(
                repo_root,
                record_type,
                legacy=legacy,
                include_untracked=include_untracked,
                include_retired=include_retired,
                require_peers=require_peers,
            )
        )
    if "refs" in kinds:
        drift.extend(check_refs(repo_root, record_type))
    return drift


@_with_scan_once
def check_types(
    repo_root: Path,
    types: List[str],
    names_only: bool = False,
    legacy: bool = False,
    collisions: bool = False,
    include_untracked: bool = False,
    include_retired: bool = False,
    strict_setid_length: bool = False,
    *,
    grandfathered: bool = False,
    require_peers: bool = False,
) -> List[_core.Drift]:
    """Fan out check_type over the given types (or every SUPPORTED type for the ['all'] sentinel),
    concatenating Drift; unsupported types are skipped. The ['all'] sentinel implies
    collisions=True; the cross-tree collision scan is appended exactly ONCE (never per type).

    WHEN THE COLLISION SCAN IS SKIPPED, THE REPORT SAYS SO (IPD ``33tem-rom28`` E-06). A per-type run does
    not perform the cross-tree scan, and before this change it rendered an UNQUALIFIED
    ``CONFORMS / errors 0 warnings 0`` and exited 0 over a tree that genuinely held an id6 collision:
    measured, ``aw check research`` told an author their tree was fine while ``59reh-rip26`` was duplicated
    inside it. A silent clean bill of health is the defect, so a skipped scan now emits ONE
    ``info``-severity ``check.collisions-not-checked`` finding naming the command that does check.

    WHY ``info`` AND NOT AN ERROR, i.e. why OQ-02's cheapest option is the right one. The three
    candidates were: run the repo-wide scan on every per-type check (correct but makes every narrow
    command pay a whole-repository inventory, which is how a check gets removed from a hook later);
    hide it behind a flag (a flag nobody passes removes no silence); or STATE the limit. The third
    costs one line, cannot slow anything down, and fully removes the false clean, which is the actual
    failure mode. ``drift_exit_code`` ignores ``info``, so a conformant per-type run still exits 0 and
    no existing caller's exit contract changes.
    """
    if types == ["all"]:
        target = list(SUPPORTED.keys())
        collisions = True
    else:
        target = types
    drift: List[_core.Drift] = []
    for t in target:
        drift.extend(
            check_type(
                repo_root,
                t,
                names_only=names_only,
                legacy=legacy,
                _from_all=True,
                include_untracked=include_untracked,
                include_retired=include_retired,
                require_peers=require_peers,
            )
        )
    if not collisions:
        # IPD 33tem-rom28 E-06: name the limit rather than rendering an unqualified clean. See this
        # function's docstring for why this is `info` and not an error.
        #
        # GATED ON HAVING ACTUALLY CHECKED SOMETHING. A target list containing no SUPPORTED type
        # (`check_types(['bogus'])`) checks nothing at all, and the fan-out deliberately returns []
        # there so one unknown member cannot poison a multi-type sweep. Announcing "collisions were not
        # examined" on that run would be noise attached to a run that examined NOTHING, and it would
        # also convert that deliberate empty result into a non-empty one. The notice exists to qualify
        # a CLEAN REPORT, so it is emitted only when there was a report to qualify.
        checked = [t for t in target if t in SUPPORTED]
        if checked:
            # The location is the SENTINEL `<collisions>` rather than a type name, following the
            # established `<git>`/`<layout>`/`<attention>` convention in `doctor._categorize_drift`.
            # WHY: this finding is about the SCAN, not about any file. Passing a bare type name made
            # the human renderer's path-resolving fallback guess a directory for it and attach an
            # unrelated per-type "Fix:" line; a sentinel is excluded from that path search by
            # construction, so the report stays truthful without editing `doctor.py` (which is outside
            # this plan's declared Scope-Paths).
            # The DETAIL is kept under 60 characters deliberately. `doctor.build_remediation` has no
            # case for this rule (that module is outside this plan's Scope-Paths), and its generic
            # fallback uses the detail AS THE TITLE when it is short enough, falling back to the bare
            # rule id otherwise. So a short detail is what makes the human report read as a sentence
            # about the scan instead of the rule id alone. The full explanation lives in
            # `observed`/`required`, which the agent-mode finding shape carries.
            drift.append(
                _core.Drift(
                    "<collisions>",
                    "check.collisions-not-checked",
                    "cross-tree collisions NOT checked by a per-type run",
                    observed=(
                        "a per-type check does not run the cross-tree collision scan, so a clean "
                        "result here does NOT mean collision-clean"
                    ),
                    required="run `aw check all` to validate cross-tree id6/setid uniqueness",
                    recovery="aw check all",
                    severity="info",
                )
            )
    if collisions:
        drift.extend(
            check_collisions(
                repo_root,
                include_untracked=include_untracked,
                include_retired=include_retired,
            )
        )

        # lifecycledup 28kuz-vuy67 E-02: report an artifact identity present at more than one
        # lifecycle location. Rides the full-sweep seam beside check_collisions. Its own
        # try/except matching its neighbours so a failure here cannot suppress another rule.
        try:
            drift.extend(
                check_lifecycle_placement(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass

        # setidlen 90noc-joc23 E-04 (catalog I-17): setid LENGTH is a repository-wide policy over every
        # type, so it rides this once-per-full-sweep seam beside its `check.setid-collision` sibling
        # rather than running per type, which would report one artifact once per type it is enumerated
        # under. Its own try/except, matching the scans around it, so a failure here cannot suppress
        # them.
        try:
            drift.extend(
                check_setid_length(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                    strict=strict_setid_length,
                )
            )
        except Exception:
            pass
        # artifact-ids 70xom-bav38 E-02 (spec 76yeh-wib20 R2.1-R2.6, AC-4): post-cutover mnemonic setid
        # enforcement across all record types and reviews, keyed on `cutovers.mnemonic_setid`
        # (fails open when unstamped). Rides this once-per-full-sweep seam beside
        # `check_setid_length` in its own try/except so a failure cannot suppress other scans.
        try:
            drift.extend(
                check_setid_mnemonic(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # lifepol `73gon-zom99` E-04: the repository-wide lifecycle automation policy config is read once
        # per full sweep. Its own try/except, matching its neighbours.
        try:
            drift.extend(check_lifecycle_automation_policy_config(repo_root))
        except Exception:
            pass
        # detrun 22qur-peh16: a dangling From-Spec link is the SPEC-side twin of the From-Backlog scan
        # directly above, so it rides the same once-per-full-sweep seam. Its own try/except (rather
        # than sharing the one above) so a failure in either scan cannot suppress the other.
        try:
            drift.extend(check_from_spec_dangling(repo_root))
        except Exception:
            pass
        # planstale 24pey-dox93 E-03: scope target freshness for pending plans. Rides this full-sweep seam
        # beside check.from-spec-dangling. Its own try/except matching its neighbours.
        try:
            drift.extend(check_scope_path_target_stale(repo_root))
        except Exception:
            pass
        # IPD 29gud-xik14 (backlog 53guh-cic86) E-04: shipped-source comments citing nonexistent test files.
        # Rides this full-sweep seam beside check_scope_path_target_stale. Its OWN try/except matching
        # its neighbours (a failure must not suppress another scan). NOTE the seam runs only in this
        # `collisions` branch (`types == ["all"]`), so this rule fires on `aw check all` and NOT on a
        # type-scoped run, exactly like its siblings on that seam.
        try:
            drift.extend(check_source_test_citations(repo_root))
        except Exception:
            pass
        # setidhard 39rez-moq17 E-03: the FORWARD graduation link (`- Graduated-To:` on a source naming the
        # plan Set it became) is the same class of cross-tree ref check as the two back-link scans
        # above, so it rides the same once-per-full-sweep seam. Its OWN try/except, for the same stated
        # reason as its neighbours: a failure in one scan must not suppress another. NOTE the seam runs
        # only in this `collisions` branch (`types == ["all"]`), so this rule fires on `aw check all`
        # and NOT on a type-scoped `aw check backlog`.
        try:
            from agent_workflows import releases as _releases_fwd

            drift.extend(_releases_fwd.check_graduated_to(repo_root))
        except Exception:
            pass
        # revgate Order 01 (57mir-sis78): a review file pointing at a nonexistent plan is the same class
        # of cross-tree ref check, run once in the full sweep. ADVISORY (`warning`), so it reports
        # without setting an exit code.
        try:
            drift.extend(check_review_dangling(repo_root))
        except Exception:
            pass
        # rulingcarrier 35xes-xeh76 E-03: a Gate-Kind: decision ref that names no heading in DECISIONS.md.
        # ADVISORY (`warning`), matching check_review_dangling's tier and rationale. Suppressed when
        # DECISIONS.md is absent so it never false-positives in managed target repos.
        try:
            drift.extend(check_decision_ref_dangling(repo_root))
        except Exception:
            pass
        # gateresolve 43qoz-poy43 E-04: resolve typed artifact and todo gate refs. Both sweeps ride
        # the full sweep seam, sharing one dependency index to avoid per-sweep inventory rebuilding.
        gate_dep_index: Optional[_DepIndex] = None
        try:
            gate_dep_index = build_dependency_index(repo_root)
        except Exception:
            pass
        try:
            drift.extend(check_gate_ref_dangling(repo_root, index=gate_dep_index))
        except Exception:
            pass
        try:
            drift.extend(check_gate_ref_discharged(repo_root, index=gate_dep_index))
        except Exception:
            pass
        # revsweep 27xuw-yag50 E-04: the OTHER half of the `->reviewed` attestation. The setter refuses the
        # transition; this rule catches a spec that reached `reviewed` some other way (a hand edit, a
        # pre-existing file). Same shared predicate, so the refusal and the finding cannot disagree.
        try:
            drift.extend(check_spec_review_attestation(repo_root))
        except Exception:
            pass
        # proclint 14mem-zos95: the COMMIT-SCOPED untooled-status detector rides `aw check`/`aw check all`
        # (a fast no-op when no plan status change is staged), the intermediate-transition sibling of
        # the 58nug-wut16 pre-commit gate. It examines only commit-changed plan files (no whole-tree scan).
        try:
            drift.extend(check_status_untooled(repo_root))
        except Exception:
            pass
        # IPD 51xom-fev30: the COMMIT-SCOPED illegal backlog transition detector rides `aw check`/`aw check all`
        # (a fast no-op when no backlog change is staged). It joins staged items by ID6.
        try:
            drift.extend(check_staged_illegal_backlog_transition(repo_root))
        except Exception:
            pass
        # IPD 28wum-fon85 E-02: the post-cutover log-format rules (spec 45xew-rij49 4.3), commit-scoped and
        # dormant until a `meta/*.jsonl` log is in the index. Own try/except each, per this block.
        try:
            drift.extend(check_staged_meta_mirror_drift(repo_root))
        except Exception:
            pass
        try:
            drift.extend(check_staged_meta_log_append(repo_root))
        except Exception:
            pass
        # gateci 18xov-wep65: the complete release-gate rule family runs here via the shared
        # `check_release_gates` aggregator, ensuring the full sweep and the distinct
        # `aw check release-gates` target cannot diverge in their composed rule sets.
        #
        # (1) Whole-tree release-gate rules are DELIBERATELY *NOT* added inside
        # `check_commit_invariants`: that function is composed by the opt-in pre-commit
        # aggregator and must remain commit-scoped so a local hook cannot refuse a commit over
        # an unrelated artifact in a shared checkout.
        #
        # (2) The family is reachable as a distinct target (`aw check release-gates` /
        # `check_release_gates`), making the WHOLE family reachable outside the full sweep
        # without wiring individual rules into `check_type('backlog')` (which was rejected
        # because it would surface only one rule while its siblings stayed invisible).
        #
        # Own try/except, per the established pattern in this block, so a failure here cannot suppress
        # any other rule.
        try:
            drift.extend(check_release_gates(repo_root, grandfathered=grandfathered))
        except Exception:
            pass
        # wslayout Order 05 (97hag-wup16), spec 69pev-qin86 Section 6.2: the emitted layout document is absent
        # or stale. A WORKSPACE-level rule, not a per-type one, so it rides this once-per-full-sweep
        # seam exactly like its neighbors above: fanning it out over `check_type` would emit the same
        # finding once per record type and would also fire it on `aw check plans`, where the state of
        # a generated system file is irrelevant. Own try/except, per the established pattern, so a
        # failure here cannot suppress any other rule.
        try:
            drift.extend(check_system_layout(repo_root))
        except Exception:
            pass
        # findtier Order 02 (`35gic-teh45`) E-04: the declared-identity-absent-from-filename advisory.
        # Rides THIS once-per-full-sweep seam, beside its naming-family neighbours, and the placement
        # is the plan's OQ-01 decision on a measured count rather than a default: 18 findings against
        # a tree already reporting 323, so a sweep rule is not a flood, and the sweep is the surface
        # agents and CI already run, which is what lets the count be WATCHED over time (a flag nobody
        # runs would be close to not shipping it). It is CROSS-TREE (every record type at once), so
        # fanning it out over `check_type` would emit each finding once per type. Own try/except, per
        # the established pattern here, so a failure cannot suppress any other rule.
        try:
            drift.extend(
                check_name_identity(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
        # idcapture Order 01 (`66vip-yit47`) E-05: a metadata-shaped `- Id:` outside the metadata region.
        # Rides THIS once-per-full-sweep seam beside its identity-family neighbours above, for the
        # same two reasons they do: it is CROSS-TREE (every record type at once), so fanning it out
        # over `check_type` would emit each finding once per type; and the full sweep is the surface
        # agents and CI already run, which is what lets the count be WATCHED rather than merely
        # available behind a flag nobody passes. `info`-severity, so it cannot turn a green tree red.
        # Own try/except, per the established pattern here, so a failure cannot suppress another rule.
        try:
            drift.extend(
                check_id_outside_metadata_region(
                    repo_root,
                    include_untracked=include_untracked,
                    include_retired=include_retired,
                )
            )
        except Exception:
            pass
    # Set awfed Order 03 (88nir-mam44): validate tracked federation config (D4 and D8(b))
    # once per check_types run whenever plans or the full sweep are checked (never double-reported).
    if not names_only and (collisions or "plans" in target):
        try:
            drift.extend(check_federation_config(repo_root))
        except Exception:
            pass
    return drift


# ======================================================================================
# bklggrad 67tam-vom76: shared close-legitimacy predicate for release-gated backlog items.
#
# ONE predicate consumed by three surfaces so they cannot diverge (the status_untooled_gate
# hook->check_engine pattern): the `aw backlog set done` setter gate (backlog.run_set), the
# `aw check` consistency rules below, and the child-03 opt-in pre-commit hook (which delegates
# here). A release-blocking backlog item (one carrying `- Blocks-Release: <R>`) may only leave the
# active-blocker set via `-> done` when the gate is provably HANDOFF'd, SATISFIED, or DE-GATED.
# ======================================================================================

_ARTIFACT_ID_RE = _re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", _re.ASCII)


def _meta_single_token(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    return s if (s and len(s.split()) == 1) else None


def _meta_blocks_release_preserving_empty(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if s == "":
        return ""
    return s if len(s.split()) == 1 else None


def _meta_declared_id6(st: Any) -> Optional[str]:
    if st is None or getattr(st, "id_derived", False):
        return None
    id6 = getattr(st, "id6", None)
    return id6 if (id6 and _ARTIFACT_ID_RE.fullmatch(str(id6))) else None


def _meta_from_backlog_ids(st: Any) -> Tuple[str, ...]:
    if st is None:
        return ()
    raw = (getattr(st, "fields", None) or {}).get("from_backlog")
    if not raw:
        return ()
    return _S.parse_from_backlog_ids(raw)


def _meta_from_backlog(st: Any) -> Optional[str]:
    ids = _meta_from_backlog_ids(st)
    return ", ".join(ids) if ids else None


def _meta_context_for_repo(repo_root: Path) -> Any:
    """Resolve the canonical records-aligned `artifact_meta` context for `repo_root`."""
    from agent_workflows import artifact_meta as _meta

    return _meta.legacy_context(Path(repo_root))


def _normalize_id6_filter(
    values: Optional[Collection[str]],
) -> Optional[FrozenSet[str]]:
    """Normalize an optional collection of id6 tokens to a frozenset of valid id6 strings."""
    if values is None:
        return None
    raw_iter = (values,) if isinstance(values, str) else values
    out: Set[str] = set()
    for val in raw_iter:
        if isinstance(val, str):
            tok = val.strip()
            if tok and _ARTIFACT_ID_RE.fullmatch(tok):
                out.add(tok)
    return frozenset(out)


def _meta_records_with_fields(
    repo_root: Path,
    meta_type: str,
    *,
    suffix: Optional[str] = None,
    parent_dirs: Optional[FrozenSet[str]] = None,
    status: Optional[str] = None,
    id6s: Optional[Collection[str]] = None,
    has_release_gate: bool = False,
    from_backlog_ids: Optional[Collection[str]] = None,
) -> List[Tuple[Path, Any]]:
    """Query `artifact_meta` for `meta_type` records and load each record's typed fields.

    Optional pushdown filters (``status``, ``id6s``, ``has_release_gate``, ``from_backlog_ids``)
    are forwarded to :func:`artifact_meta.query` (with ``include_fields=True``) and applied
    consistently to companion staged overlays.
    """
    from agent_workflows import artifact_meta as _meta

    norm_id6s: Optional[FrozenSet[str]] = None
    if id6s is not None:
        raw_id6s = (id6s,) if isinstance(id6s, str) else id6s
        norm_id6s = frozenset(str(x) for x in raw_id6s if x)
        if not norm_id6s:
            return []

    norm_from_backlog_ids: Optional[FrozenSet[str]] = None
    if from_backlog_ids is not None:
        raw_fb = (
            (from_backlog_ids,)
            if isinstance(from_backlog_ids, str)
            else from_backlog_ids
        )
        norm_from_backlog_ids = frozenset(str(x) for x in raw_fb if x)
        if not norm_from_backlog_ids:
            return []

    repo_root = Path(repo_root)
    ctx = _meta_context_for_repo(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return []

    records_root_res = records_root.resolve()
    scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    repo_root_res = repo_root.resolve()
    try:
        records_root_res.relative_to(repo_root_res)
        records_in_repo = True
    except ValueError:
        records_in_repo = False
    external_default_ignored = set(_core.DEFAULT_IGNORED_DIR_NAMES)

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    out: List[Tuple[Path, Any]] = []
    seen_paths: Set[Path] = set()
    query_kwargs: Dict[str, Any] = {
        "type": meta_type,
        "project_context": ctx,
        "include_fields": True,
    }
    if status is not None:
        query_kwargs["status"] = status
    if norm_id6s is not None:
        query_kwargs["id6s"] = norm_id6s
    if has_release_gate:
        query_kwargs["has_release_gate"] = True
    if norm_from_backlog_ids is not None:
        query_kwargs["from_backlog_ids"] = norm_from_backlog_ids

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        res = _meta.query(**query_kwargs)
        for st in res.rows:
            if not st.path or not st.id6:
                continue
            if st.valid == 0 or st.defect:
                continue
            if status is not None and st.status != status:
                continue
            if norm_id6s is not None and st.id6 not in norm_id6s:
                continue
            if has_release_gate and not (st.fields or {}).get("blocks_release"):
                continue
            if norm_from_backlog_ids is not None and not (
                set(_meta_from_backlog_ids(st)) & norm_from_backlog_ids
            ):
                continue

            raw_p = st.path
            is_repo_prefixed = raw_p.startswith("@repo/")
            rel_body = raw_p[6:] if is_repo_prefixed else raw_p
            rel_segments = rel_body.split("/") if rel_body else []
            safe_norm = (
                bool(rel_body)
                and "\\" not in rel_body
                and not rel_body.startswith("/")
                and ".." not in rel_segments
                and (
                    not is_repo_prefixed
                    or (scan_repo is not None and scan_repo_res is not None)
                )
            )
            if safe_norm:
                if is_repo_prefixed:
                    assert scan_repo is not None and scan_repo_res is not None
                    abs_p = scan_repo / rel_body
                    resolved_p = scan_repo_res / rel_body
                else:
                    abs_p = records_root / rel_body
                    resolved_p = records_root_res / rel_body
                if resolved_p in seen_paths:
                    continue
                if abs_p.name in _SKIP_NAMES:
                    continue
                if any(
                    part in layout.RECORD_SCAN_EXCLUDED_DIRS
                    for part in rel_segments[:-1]
                ):
                    continue
                if is_repo_prefixed or records_in_repo:
                    ignored = _core.is_ignored_path(
                        resolved_p, repo_root_res, ignored_dirs
                    )
                else:
                    ignored = _core.is_ignored_path(
                        repo_root_res / ".aw" / "records" / rel_body,
                        repo_root_res,
                        external_default_ignored,
                    )
                if ignored:
                    continue
            else:
                try:
                    abs_p = _meta.source_path(raw_p, records_root, scan_repo)
                    resolved_p = abs_p.resolve()
                except Exception:
                    continue
                if resolved_p in seen_paths:
                    continue
                if (
                    abs_p.name in _SKIP_NAMES
                    or _is_record_excluded_dir(abs_p, records_root, scan_repo)
                    or _core.is_ignored_path(abs_p, repo_root, ignored_dirs)
                ):
                    continue
            if suffix and not abs_p.name.endswith(suffix):
                continue
            if parent_dirs is not None and abs_p.parent.name not in parent_dirs:
                continue
            seen_paths.add(resolved_p)
            out.append((abs_p, st))

    from agent_workflows import lane_containment as _lc

    staged_root = _lc.companion_staged_records_root(repo_root)
    if staged_root is not None:
        _meta_type_to_subdir = {
            "ipd": "plans",
            "spec": "specs",
            "backlog": "backlog",
            "prompt": "prompts",
            "release": "releases",
            "research": "research",
            "walkthrough": "walkthroughs",
            "roadmap": "roadmaps",
        }
        subdir = _meta_type_to_subdir.get(meta_type)
        if subdir:
            staged_root_res = staged_root.resolve()
            baseline = _lc.read_companion_staged_baseline(repo_root)
            staged_entries: List[Tuple[Path, Any]] = []
            staged_rels: Set[str] = set()
            staged_ids: Set[str] = set()
            staged_sub = staged_root / subdir
            if staged_sub.is_dir():
                _staged_ctx = type(
                    "_StagedFieldCtx",
                    (),
                    {
                        "logical_roots": {
                            **ctx.logical_roots,
                            "records": str(staged_root_res),
                        },
                        "physical_classes": getattr(ctx, "physical_classes", {}),
                        "repo_root": getattr(ctx, "repo_root", repo_root_res),
                        "target_repo": getattr(ctx, "target_repo", None),
                    },
                )()
                with (
                    _meta.scan_once(),
                    _meta.ephemeral_if_uninitialized(),
                    _meta.force_in_memory_cache(),
                ):
                    for sp in sorted(staged_sub.rglob("*.md")):
                        if sp.name in _SKIP_NAMES or _is_record_excluded_dir(
                            sp, staged_root
                        ):
                            continue
                        if suffix and not sp.name.endswith(suffix):
                            continue
                        try:
                            raw_text = sp.read_text(encoding="utf-8")
                        except OSError:
                            continue
                        try:
                            rel_rec = sp.relative_to(staged_root).as_posix()
                        except ValueError:
                            try:
                                rel_rec = (
                                    sp.resolve().relative_to(staged_root_res).as_posix()
                                )
                            except (OSError, ValueError):
                                continue
                        st = None
                        _cand_id6 = _meta.read_mirror_id6(raw_text)
                        if not _cand_id6:
                            from agent_workflows import artifact_naming as _an_st

                            _sp_parts = _an_st.identity_parts(sp.name)
                            _cand_id6 = (
                                _sp_parts[3] if (_sp_parts and _sp_parts[3]) else None
                            )
                        if (
                            _cand_id6
                            and (
                                staged_root_res / "meta" / f"{_cand_id6}.jsonl"
                            ).is_file()
                        ):
                            try:
                                st = _meta.read(_cand_id6, project_context=_staged_ctx)
                            except Exception:
                                st = None
                        if st is None:
                            st = _meta.read_text(raw_text, record_type=meta_type)
                        staged_rels.add(rel_rec)
                        if st.id6 and not getattr(st, "id_derived", False):
                            staged_ids.add(str(st.id6).lower())
                        if (
                            parent_dirs is not None
                            and sp.parent.name not in parent_dirs
                        ):
                            continue
                        if status is not None and st.status != status:
                            continue
                        if norm_id6s is not None and (
                            not st.id6 or st.id6 not in norm_id6s
                        ):
                            continue
                        if has_release_gate and not (st.fields or {}).get(
                            "blocks_release"
                        ):
                            continue
                        if norm_from_backlog_ids is not None and not (
                            set(_meta_from_backlog_ids(st)) & norm_from_backlog_ids
                        ):
                            continue
                        staged_entries.append((sp, st))
            if staged_entries or staged_rels or staged_ids or baseline:
                filtered_out: List[Tuple[Path, Any]] = []
                for abs_p, full in out:
                    rel_rec = None
                    if ".." not in abs_p.parts:
                        for base in (records_root, records_root_res):
                            try:
                                rel_rec = abs_p.relative_to(base).as_posix()
                                break
                            except ValueError:
                                continue
                    if rel_rec is None:
                        try:
                            rel_rec = (
                                abs_p.resolve().relative_to(records_root_res).as_posix()
                            )
                        except (OSError, ValueError):
                            rel_rec = None
                    st_id = (
                        str(full.id6).lower()
                        if (full.id6 and not getattr(full, "id_derived", False))
                        else ""
                    )
                    if rel_rec and (
                        rel_rec in staged_rels
                        or (
                            rel_rec in baseline and not (staged_root / rel_rec).exists()
                        )
                    ):
                        continue
                    if st_id and st_id in staged_ids:
                        continue
                    filtered_out.append((abs_p, full))
                out = filtered_out + staged_entries
    out.sort(key=lambda item: str(item[0]))
    return out


def _extract_record_id6_from_path(target_res: Path) -> Optional[str]:
    """Extract an artifact identifier from a v2 mirror file or its clustered filename."""
    from agent_workflows import artifact_meta as _meta

    if target_res.is_file():
        try:
            mirror_id6 = _meta.read_mirror_id6(target_res.read_text(encoding="utf-8"))
            if mirror_id6:
                return mirror_id6
        except OSError:
            pass
    parts = _naming.identity_parts(target_res.name)
    if parts and parts[3]:
        return parts[3]
    return None


def _resolve_path_meta_context(
    repo_root: Path, target_res: Path
) -> Tuple[Any, Path, bool, Optional[Any]]:
    """Resolve the effective ``artifact_meta`` context for ``target_res``.

    Returns ``(effective_ctx, effective_records_root, use_in_memory_cache,
    canonical_fallback_ctx)``. Cross-tree rerouting requires verified repository
    membership via ``project_context.checkout_main_root`` (or matching canonical
    external records roots for active external-records staged lanes) so unmarked
    lanes, unrelated repositories, and symlink escapes stay excluded.
    """
    from agent_workflows import lane_containment as _lc
    from agent_workflows import project_context as _pc

    base_ctx = _meta_context_for_repo(repo_root)
    try:
        base_records_res = Path(base_ctx.logical_roots["records"]).resolve()
    except OSError:
        return (base_ctx, Path(base_ctx.logical_roots["records"]), False, None)

    if target_res.is_relative_to(base_records_res):
        return (base_ctx, base_records_res, False, None)

    staged_root = _lc.companion_staged_records_root(repo_root)
    if staged_root is not None:
        try:
            staged_res = staged_root.resolve()
        except OSError:
            staged_res = None
        if (
            staged_res is not None
            and staged_res != base_records_res
            and target_res.is_relative_to(staged_res)
        ):
            staged_ctx = type(
                "_StagedCheckPathCtx",
                (),
                {
                    "logical_roots": {
                        **base_ctx.logical_roots,
                        "records": str(staged_res),
                    },
                    "physical_classes": getattr(base_ctx, "physical_classes", {}),
                    "repo_root": getattr(base_ctx, "repo_root", repo_root.resolve()),
                    "target_repo": getattr(base_ctx, "target_repo", None),
                },
            )()
            return (staged_ctx, staged_res, True, base_ctx)

    try:
        path_repo = _core.repo_root_of(target_res)
        path_repo_res = path_repo.resolve()
        repo_root_res = repo_root.resolve()
    except OSError:
        return (base_ctx, base_records_res, False, None)

    if path_repo.is_dir() and path_repo_res != repo_root_res:
        repo_main = _pc.checkout_main_root(repo_root)
        path_main = _pc.checkout_main_root(path_repo)
        same_git_repo = (
            repo_main is not None and path_main is not None and repo_main == path_main
        )
        lane_base_ctx = _meta_context_for_repo(path_repo)
        try:
            lane_base_records_res = Path(
                lane_base_ctx.logical_roots["records"]
            ).resolve()
        except OSError:
            return (base_ctx, base_records_res, False, None)
        same_canonical_records = lane_base_records_res == base_records_res

        lane_staged = _lc.companion_staged_records_root(path_repo)
        if lane_staged is not None:
            try:
                lane_staged_res = lane_staged.resolve()
            except OSError:
                lane_staged_res = None
            if (
                lane_staged_res is not None
                and target_res.is_relative_to(lane_staged_res)
                and (same_git_repo or same_canonical_records)
            ):
                lane_staged_ctx = type(
                    "_StagedCheckPathCtx",
                    (),
                    {
                        "logical_roots": {
                            **lane_base_ctx.logical_roots,
                            "records": str(lane_staged_res),
                        },
                        "physical_classes": getattr(
                            lane_base_ctx, "physical_classes", {}
                        ),
                        "repo_root": getattr(lane_base_ctx, "repo_root", path_repo_res),
                        "target_repo": getattr(lane_base_ctx, "target_repo", None),
                    },
                )()
                fallback_ctx = (
                    lane_base_ctx if lane_base_records_res != lane_staged_res else None
                )
                return (lane_staged_ctx, lane_staged_res, True, fallback_ctx)
        elif (
            same_git_repo
            and lane_base_records_res != base_records_res
            and target_res.is_relative_to(lane_base_records_res)
        ):
            return (lane_base_ctx, lane_base_records_res, True, None)

    return (base_ctx, base_records_res, False, None)


def _meta_state_for_path(
    repo_root: Path, path: Path, *, meta_type: Optional[str] = None
) -> Optional[Any]:
    """Return `artifact_meta.read` State for an on-disk record path, or None if uncached."""
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    try:
        target_res = Path(path).resolve()
    except OSError:
        return None
    ctx, records_root, is_staged, canonical_fallback_ctx = _resolve_path_meta_context(
        repo_root, target_res
    )
    if is_staged and canonical_fallback_ctx is not None:
        cand_id6 = _extract_record_id6_from_path(target_res)
        if cand_id6 and not (records_root / "meta" / f"{cand_id6}.jsonl").is_file():
            try:
                canon_records_res = Path(
                    canonical_fallback_ctx.logical_roots["records"]
                ).resolve()
                if (canon_records_res / "meta" / f"{cand_id6}.jsonl").is_file():
                    with (
                        _meta.scan_once(),
                        _meta.ephemeral_if_uninitialized(),
                        _meta.force_in_memory_cache(),
                    ):
                        canon_st = _meta.read(
                            cand_id6, project_context=canonical_fallback_ctx
                        )
                    if (
                        canon_st.id6 == cand_id6
                        and (meta_type is None or canon_st.type == meta_type)
                        and bool(canon_st.path)
                    ):
                        path_matches = False
                        try:
                            path_matches = (
                                target_res.relative_to(records_root).as_posix()
                                == canon_st.path
                            )
                        except (ValueError, OSError):
                            path_matches = False
                        if not path_matches:
                            path_matches = target_res.name == Path(canon_st.path).name
                        if path_matches:
                            return canon_st
            except Exception:
                pass
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return None
    filters: Dict[str, Any] = {"project_context": ctx}
    if meta_type is not None:
        filters["type"] = meta_type
    rel_target: Optional[str] = None
    try:
        rel_target = _meta.stored_path(target_res, records_root, scan_repo)
    except ValueError:
        pass
    cache_cm: Any = (
        _meta.force_in_memory_cache() if is_staged else contextlib.nullcontext()
    )
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
        res = _meta.query(**filters)
        if rel_target is not None:
            for st in res.rows:
                if st.path == rel_target and st.id6:
                    try:
                        return _meta.read(st.id6, project_context=ctx)
                    except Exception:
                        return st
        for st in res.rows:
            if not st.path or not st.id6:
                continue
            try:
                abs_res = _meta.source_path(st.path, records_root, scan_repo).resolve()
            except Exception:
                continue
            if abs_res == target_res:
                try:
                    return _meta.read(st.id6, project_context=ctx)
                except Exception:
                    return st
    return None


def _meta_state_map(
    repo_root: Path,
    meta_type: str,
    *,
    load_fields: bool = False,
) -> Dict[Path, Any]:
    """Return resolved-path -> `artifact_meta` State map for `meta_type` in one cache scan."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    repo_root = Path(repo_root)
    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = (
                "check_engine._meta_state_map",
                str(repo_root.resolve()),
                meta_type,
                bool(load_fields),
            )
            if cache_key in scan_cache:
                return scan_cache[cache_key]
        except OSError:
            cache_key = None

    ctx = _meta_context_for_repo(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return {}
    out: Dict[Path, Any] = {}
    records_root_res = records_root.resolve()
    scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        res = _meta.query(
            type=meta_type, project_context=ctx, include_fields=load_fields
        )
        for st in res.rows:
            if not st.path or not st.id6:
                continue
            try:
                if (
                    st.path.startswith("@repo/")
                    and scan_repo_res is not None
                    and "/../" not in st.path
                    and not st.path.endswith("/..")
                ):
                    cand = scan_repo_res / st.path[6:]
                    resolved_p = cand.resolve() if cand.is_symlink() else cand
                elif (
                    not st.path.startswith("@repo/")
                    and not st.path.startswith("..")
                    and not st.path.startswith("/")
                    and "/../" not in st.path
                ):
                    cand = records_root_res / st.path
                    resolved_p = cand.resolve() if cand.is_symlink() else cand
                else:
                    resolved_p = _meta.source_path(
                        st.path, records_root, scan_repo
                    ).resolve()
            except Exception:
                continue
            out[resolved_p] = st
        from agent_workflows import lane_containment as _lc

        staged_root = _lc.companion_staged_records_root(repo_root)
        if staged_root is not None:
            staged_res = staged_root.resolve()
            if staged_res != records_root_res and (staged_res / "meta").is_dir():
                staged_ctx = type(
                    "_StagedCheckMapCtx",
                    (),
                    {
                        "logical_roots": {
                            **ctx.logical_roots,
                            "records": str(staged_res),
                        },
                        "physical_classes": getattr(ctx, "physical_classes", {}),
                        "repo_root": getattr(ctx, "repo_root", repo_root.resolve()),
                        "target_repo": getattr(ctx, "target_repo", None),
                    },
                )()
                with _meta.force_in_memory_cache():
                    staged_res_q = _meta.query(
                        type=meta_type,
                        project_context=staged_ctx,
                        include_fields=load_fields,
                    )
                for st in staged_res_q.rows:
                    if not st.path or not st.id6:
                        continue
                    try:
                        cand = _meta.source_path(
                            st.path, staged_res, repo_root.resolve()
                        ).resolve()
                    except Exception:
                        continue
                    out[cand] = st
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = out
    return out


def _meta_state_for_cached_path(
    p: Path,
    state_map: Dict[Path, Any],
    *,
    record_type: str = "ipd",
    errors: str = "strict",
) -> Tuple[Optional[Any], Optional[str]]:
    """Look up cached State for `p` in `state_map`, falling back to `artifact_meta.read_text`."""
    from agent_workflows import artifact_meta as _meta

    try:
        st_obj = state_map.get(p.resolve())
    except OSError:
        st_obj = None
    if st_obj is not None:
        return st_obj, None
    try:
        text = p.read_text(encoding="utf-8", errors=errors)
    except OSError:
        return None, None
    return _meta.read_text(text, record_type=record_type), text


def _resolve_plan_state_from_text(repo_root: Path, plan_text: str) -> Optional[Any]:
    """Resolve companion ``artifact_meta.State`` for a log-format plan text, or None."""
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(plan_text)
    if not id6:
        return None
    root = Path(repo_root)
    try:
        ctx = _meta.legacy_context(root)
        records_root = Path(ctx.logical_roots["records"])
        if not (records_root / "meta" / f"{id6}.jsonl").is_file():
            return None
        with _meta.ephemeral_if_uninitialized():
            return _meta.read(id6, project_context=ctx)
    except Exception:
        return None


def _from_backlog_values(text: str) -> Tuple[str, ...]:
    """Return the captured `- From-Backlog:` artifact IDs, or () if absent, sentinel, or malformed."""
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text)
    return _meta_from_backlog_ids(st)


def _from_backlog_value(text: str) -> Optional[str]:
    """Return the captured `- From-Backlog:` value, or None if absent, sentinel, or malformed."""
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text)
    return _meta_from_backlog(st)


_PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2}


def _resolve_evidence_candidate(
    repo_root: Path, evidence: str
) -> Optional[Tuple[Path, Tuple[str, ...]]]:
    """Resolve an evidence path with containment enforcement, supporting external records roots.

    When ``evidence`` (normalized POSIX without leading ``./``) targets ``.aw/records`` or
    ``.aw/records/<rest>`` and ``project_context.project_records_dir(repo_root)`` resolves
    outside ``repo_root``, resolves ``<rest>`` inside ``records_root`` with strict containment
    (rejecting ``..`` segments and symlink escapes) and returns logical parts
    ``(".aw", "records", *sub_rel.parts)``. Otherwise resolves inside ``repo_root`` with
    strict containment. Returns ``None`` on any containment or resolution failure.
    """
    if not evidence:
        return None
    norm = evidence.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm:
        return None

    try:
        repo_resolved = Path(repo_root).resolve()
    except OSError:
        return None

    is_records_logical = norm in (".aw/records", ".aw/records/") or norm.startswith(
        ".aw/records/"
    )
    if is_records_logical:
        try:
            from agent_workflows.project_context import project_records_dir

            records_root: Optional[Path] = project_records_dir(repo_root).resolve()
        except Exception:
            records_root = None

        if records_root is not None:
            is_external = False
            try:
                records_root.relative_to(repo_resolved)
            except ValueError:
                is_external = True

            if is_external:
                rest = (
                    norm[len(".aw/records/") :]
                    if norm.startswith(".aw/records/")
                    else ""
                )
                if ".." in PurePosixPath(rest).parts:
                    return None
                try:
                    candidate = (
                        (records_root / rest).resolve() if rest else records_root
                    )
                    sub_rel = candidate.relative_to(records_root)
                except (ValueError, OSError):
                    return None
                return candidate, (".aw", "records") + sub_rel.parts

    try:
        candidate = (repo_resolved / evidence).resolve()
        rel = candidate.relative_to(repo_resolved)
    except (ValueError, OSError):
        return None
    return candidate, rel.parts


def resolve_evidence_artifact(repo_root: Path, evidence: str) -> bool:
    """Shared evidence resolver (bklggrad 67tam-vom76 E-03): checks safety, containment,
    existence, and records-tree location only for an evidence citation.
    `evaluate_blocking_close` and `evaluate_carrier_obligation` enforce the executed-plan
    and implemented-spec rules (and the carrier predicate defers to `- Carrier:` when
    one is present), while specs._evidence_resolvable adds its own stricter executed-IPD rule.
    Path-traversal-safe: the resolved path must stay inside the repo (or external records root
    for logical `.aw/records/...` citations in companion/home backends).

    NOTE: this is intentionally MORE permissive than the specs predicate (any in-tree records
    artifact, not only executed IPDs). specs' `implementing -> implemented` keeps its own stricter
    predicate unchanged.
    """
    from agent_workflows import attention_contract as _A

    if not evidence or not _A.is_safe_descriptive(evidence):
        return False
    resolved = _resolve_evidence_candidate(repo_root, evidence)
    if resolved is None:
        return False
    candidate, logical_parts = resolved
    if not candidate.exists():
        return False
    if (len(logical_parts) >= 3 and logical_parts[:2] == (".aw", "records")) or (
        len(logical_parts) >= 2 and logical_parts[0] == ".agents"
    ):
        return True
    norm = str(candidate).replace("\\", "/")
    # must live under a records/artifact tree (not, e.g., a source file or an arbitrary dotfile).
    # Accept the post-migration `.aw/records/` tree and the legacy `.agents/` records tree (plans,
    # docs, specs, etc.) so an executed IPD under either layout resolves.
    return (".aw/records/" in norm) or ("/.agents/" in norm)


def _evidence_plan_unshipped(repo_root: Path, evidence: str) -> bool:
    """Return True iff candidate evidence resolves inside a plans tree and is NOT an executed plan.

    Computed relative to the resolved repo root (or logical `.aw/records` for external records):
      - .aw/records/plans/<disposition>/... (prefix len 3)
      - .agents/plans/<disposition>/... (prefix len 2)
    A file whose disposition is 'executed' has shipped (including sharded archives);
    any other disposition or a non-file (e.g. plans directory itself) is unshipped.
    """
    resolved = _resolve_evidence_candidate(repo_root, evidence)
    if resolved is None:
        return False
    candidate, rel = resolved

    prefix_len: Optional[int] = None
    if len(rel) >= 3 and rel[:3] == (".aw", "records", "plans"):
        prefix_len = 3
    elif len(rel) >= 2 and rel[:2] == (".agents", "plans"):
        prefix_len = 2

    if prefix_len is None:
        return False

    # A non-file (such as a plans directory itself) is unshipped
    if not candidate.is_file():
        return True

    # If there is no disposition component under the plans root
    if len(rel) <= prefix_len:
        return True

    disposition = rel[prefix_len]
    return disposition != "executed"


def _evidence_spec_unshipped(repo_root: Path, evidence: str) -> bool:
    """Return True iff candidate evidence resolves inside a specs tree and is NOT an implemented spec.

    Computed relative to the resolved repo root (or logical `.aw/records` for external records):
      - .aw/records/specs/<status>/... (prefix len 3)
      - .agents/docs/specs/... (prefix len 3)
      - .agents/specs/... (prefix len 2)
    A spec must carry `- Status: implemented` and (in a status-bucketed tree) live under `implemented/`.
    """
    resolved = _resolve_evidence_candidate(repo_root, evidence)
    if resolved is None:
        return False
    candidate, rel = resolved

    prefix_len: Optional[int] = None
    if len(rel) >= 3 and rel[:3] == (".aw", "records", "specs"):
        prefix_len = 3
    elif len(rel) >= 3 and rel[:3] == (".agents", "docs", "specs"):
        prefix_len = 3
    elif len(rel) >= 2 and rel[:2] == (".agents", "specs"):
        prefix_len = 2

    if prefix_len is None:
        return False

    if not candidate.is_file() or len(rel) <= prefix_len:
        return True

    if len(rel) > prefix_len + 1 and rel[prefix_len] != "implemented":
        return True

    st = _meta_state_for_path(repo_root, candidate, meta_type="spec")
    if st is not None:
        return st.status != "implemented"

    try:
        text = candidate.read_text(encoding="utf-8")
    except OSError:
        return True

    from agent_workflows import artifact_meta as _meta

    return _meta.read_text(text, record_type="spec").status != "implemented"


def _iter_plan_ipds(repo_root: Path):
    """Yield (path, text) for every plan IPD under either layout's plans tree, skipping ignored dirs."""
    from agent_workflows import lane_containment as _lc
    from agent_workflows.project_context import project_records_dir

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    records_root = project_records_dir(repo_root)
    staged_root = _lc.companion_staged_records_root(repo_root)
    staged_rels: Set[str] = set()
    baseline: Dict[str, str] = {}
    if staged_root is not None:
        staged_root_res = staged_root.resolve()
        baseline = _lc.read_companion_staged_baseline(repo_root)
        staged_plans = staged_root / "plans"
        if staged_plans.is_dir():
            for p in sorted(staged_plans.rglob("*.ipd.md")):
                if p.name in _SKIP_NAMES or _is_record_excluded_dir(p, staged_plans):
                    continue
                try:
                    text = p.read_text(encoding="utf-8")
                    rel_rec = p.resolve().relative_to(staged_root_res).as_posix()
                except (OSError, ValueError):
                    continue
                staged_rels.add(rel_rec)
                yield p, text

    records_root_res = records_root.resolve()
    for base in (
        records_root / "plans",
        repo_root / ".agents" / "plans",
    ):
        if not base.is_dir() or _core.is_ignored_path(base, repo_root, ignored_dirs):
            continue
        for p in sorted(base.rglob("*.ipd.md")):
            if (
                p.name in _SKIP_NAMES
                or _is_record_excluded_dir(p, base)
                or _core.is_ignored_path(p, repo_root, ignored_dirs)
            ):
                continue
            if staged_root is not None:
                try:
                    rel_rec = p.resolve().relative_to(records_root_res).as_posix()
                except (OSError, ValueError):
                    rel_rec = None
                if rel_rec and (
                    rel_rec in staged_rels
                    or (rel_rec in baseline and not (staged_root / rel_rec).exists())
                ):
                    continue
            try:
                yield p, p.read_text(encoding="utf-8")
            except OSError:
                continue


def _iter_spec_records(repo_root: Path):
    """Yield (path, text) for every spec under either layout's specs tree, skipping ignored dirs.

    bklgrad Order 01 (34fux-siv85) E-06: mirrors ``_iter_plan_ipds`` so a spec can participate in the
    ``From-Backlog`` handoff scan. Kept as its own iterator (rather than widening the plan one) so the
    plan-only callers keep their exact current behavior.
    """
    from agent_workflows import lane_containment as _lc
    from agent_workflows.project_context import project_records_dir

    repo_root = Path(repo_root)
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    records_root = project_records_dir(repo_root)
    staged_root = _lc.companion_staged_records_root(repo_root)
    staged_rels: Set[str] = set()
    baseline: Dict[str, str] = {}
    if staged_root is not None:
        staged_root_res = staged_root.resolve()
        baseline = _lc.read_companion_staged_baseline(repo_root)
        staged_specs = staged_root / "specs"
        if staged_specs.is_dir():
            for p in sorted(staged_specs.rglob("*.spec.md")):
                if p.name in _SKIP_NAMES or _is_record_excluded_dir(p, staged_specs):
                    continue
                try:
                    text = p.read_text(encoding="utf-8")
                    rel_rec = p.resolve().relative_to(staged_root_res).as_posix()
                except (OSError, ValueError):
                    continue
                staged_rels.add(rel_rec)
                yield p, text

    records_root_res = records_root.resolve()
    for base in (
        records_root / "specs",
        repo_root / ".agents" / "specs",
    ):
        if not base.is_dir() or _core.is_ignored_path(base, repo_root, ignored_dirs):
            continue
        for p in sorted(base.rglob("*.spec.md")):
            if (
                p.name in _SKIP_NAMES
                or _is_record_excluded_dir(p, base)
                or _core.is_ignored_path(p, repo_root, ignored_dirs)
            ):
                continue
            if staged_root is not None:
                try:
                    rel_rec = p.resolve().relative_to(records_root_res).as_posix()
                except (OSError, ValueError):
                    rel_rec = None
                if rel_rec and (
                    rel_rec in staged_rels
                    or (rel_rec in baseline and not (staged_root / rel_rec).exists())
                ):
                    continue
            try:
                yield p, p.read_text(encoding="utf-8")
            except OSError:
                continue


def find_from_backlog_plans(repo_root: Path, item_id6: str) -> List[Tuple[Path, str]]:
    """Every plan whose `- From-Backlog:` names `item_id6`. Returns [(path, blocks_release_or_'')].

    Uses an indexed ``from_backlog_ids`` SQLite lookup through :func:`_meta_records_with_fields`
    and validates each returned plan via :func:`_meta_from_backlog_ids`.
    """
    out: List[Tuple[Path, str]] = []
    if not item_id6 or not _ARTIFACT_ID_RE.fullmatch(item_id6):
        return out
    for p, st in _meta_records_with_fields(
        repo_root, "ipd", suffix=".ipd.md", from_backlog_ids=(item_id6,)
    ):
        if item_id6 in _meta_from_backlog_ids(st):
            out.append((p, _meta_single_token(st.fields.get("blocks_release")) or ""))
    return out


def find_from_backlog_specs(repo_root: Path, item_id6: str) -> List[Tuple[Path, str]]:
    """Every spec whose `- From-Backlog:` names `item_id6`. Returns [(path, blocks_release_or_'')].

    Uses an indexed ``from_backlog_ids`` SQLite lookup through :func:`_meta_records_with_fields`
    and validates each returned spec via :func:`_meta_from_backlog_ids`.
    """
    out: List[Tuple[Path, str]] = []
    if not item_id6 or not _ARTIFACT_ID_RE.fullmatch(item_id6):
        return out
    for p, st in _meta_records_with_fields(
        repo_root, "spec", suffix=".spec.md", from_backlog_ids=(item_id6,)
    ):
        if item_id6 in _meta_from_backlog_ids(st):
            out.append((p, _meta_single_token(st.fields.get("blocks_release")) or ""))
    return out


def find_from_backlog_artifacts(
    repo_root: Path, item_id6: str
) -> List[Tuple[Path, str]]:
    """Every PLAN or SPEC whose `- From-Backlog:` names ``item_id6``.

    SINGLE-ITEM ONLY (IPD 18kun-wov51): This call costs one full walk of the plans tree PLUS the specs
    tree per call, so it is correct for a SINGLE known item and quadratic in a per-item loop.
    Callers needing many items must use `_from_backlog_carrier_index` instead, which builds the
    complete mapping in one shared pass.

    COST SHAPE (O(items x corpus) vs O(corpus)):
    The durable property is the shape, not any single timing number. Because each call re-walks
    both trees, looping over items costs O(items x corpus), which is two to three orders of magnitude
    worse than one shared index walk at this repository's scale. For example, 673 per-item calls
    took 155 s against 259 ms for one shared walk on a corpus of 878 plans and 38 specs (2026-09-28).
    The ratio scales with the item count and corpus size and is not a constant: backlog item 13tax-yik66
    observed 54x at 671 plans and 65 items, and a review re-run on 883 plans and 673 items measured
    roughly 449x (with the shared walk at 1.023 s rather than 259 ms because filesystem page-cache
    state dominates a disk walk). Assert the shape, not a fixed ratio.

    A CACHED INDEX IS NOT THE FIX:
    These functions are read by correctness-critical consumers (such as the runner evaluating backlog
    closes) that mutate the plans tree between reads, so a process-lifetime cache here causes stale
    path lookups and falsely refuses valid closes (F-05); see `_from_backlog_carrier_index`'s docstring
    for details.

    bklgrad Order 01 (34fux-siv85) E-06: the HANDOFF route previously scanned plan IPDs ONLY, so a
    spec-first graduation (a spec carrying `From-Backlog` plus the SAME `Blocks-Release`) was invisible
    and its backlog item could never legitimately close. A spec preserves the gate exactly as well as a
    plan does, so both are accepted here. Plans are yielded first so an existing plan-based handoff
    keeps producing the identical verdict it did before.
    """
    return list(find_from_backlog_plans(repo_root, item_id6)) + list(
        find_from_backlog_specs(repo_root, item_id6)
    )


def find_from_spec_plans(repo_root: Path, spec_id6: str) -> List[Tuple[Path, str]]:
    """Every plan whose `- From-Spec:` names `spec_id6`. Returns [(path, blocks_release_or_'')].

    SINGLE-ITEM ONLY (IPD 18kun-wov51): mirrors `find_from_backlog_plans`.
    """
    out: List[Tuple[Path, str]] = []
    if not spec_id6:
        return out
    for p, st in _meta_records_with_fields(repo_root, "ipd", suffix=".ipd.md"):
        if _meta_single_token((st.fields or {}).get("from_spec")) == spec_id6:
            out.append(
                (p, _meta_single_token((st.fields or {}).get("blocks_release")) or "")
            )
    return out


# --------------------------------------------------------------------------------------
# graduate Order 01 (`99sur-pad41`): the REVERSE direction of the source link.
#
# `check.from-backlog-dangling` and `check.from-spec-dangling` ask the FORWARD question ("does THIS
# artifact's source link resolve?"). Nothing asked the reverse ("what already exists for this
# source?"), so whoever graduates a spec or backlog item had no way to see that the source already
# has plans. Measured at authoring: 33 sources carry MORE THAN ONE artifact, the largest being spec
# `76hik-sih74` with ten, and spec `52put-kuc22` (the motivating case of backlog `14dit-zik18`) already had three
# executed plans when that item was filed, two of whose premises had therefore already shipped.
#
# PLANS **AND** SPECS, NOT PLANS ONLY. A spec is an "equally valid gate carrier" (AGENTS.md), which
# is exactly why `find_from_backlog_artifacts` above exists: the handoff route once scanned plan
# IPDs only, so a spec-first graduation was invisible. Measured, SIX spec records carry a source
# link and they sit on the biggest clusters (`52put-kuc22`->`76hik-sih74`, `95mon-hep29`->`44kix-taj65`,
# `62zek-fof27`->`85pis-guz98`, `50wuq-buw14`->`65zab-cim26`, ...), so a plans-only index would answer "what exists for
# 76hik-sih74" with nine plans and stay silent about the spec that already addresses it.
#
# EVERY SOURCE BULLET, NOT THE FIRST MATCH, and this is a MEASURED requirement. Six plans carry BOTH
# a `From-Backlog:` and a `From-Spec:` bullet (the four `orchretire` plans plus `10rub-kiy41` and
# `21ren-wif52`), so the single-match `.search` the forward readers use - correct for THEIR question -
# would drop one edge per dual-link plan and under-report two real clusters. Hence `finditer`.
#
# ONE PASS OVER THE CORPUS, NOT ONE PASS PER SOURCE. `find_from_backlog_artifacts` is the right
# shared lookup for a SINGLE backlog id6 and is reused by `graduation_cluster` below for a
# cross-check; it cannot build the whole reverse map, because calling it per source re-walks the
# entire tree per source (the cost `plan_gates_by_backlog` already works around further down with a
# single-pass index). This builds the same single-pass shape and reuses the SAME field readers
# (the `artifact_meta` `from_backlog`/`from_spec` fields) and the SAME iterators (`_iter_plan_ipds`,
# `_iter_spec_records`); it adds NO third parser for either field and NO new tree literal.
# --------------------------------------------------------------------------------------

#: The artifact types the reverse index covers, in report order. Plans first, mirroring
#: `find_from_backlog_artifacts`, so a cluster reads plan-then-spec.
GRADUATION_ARTIFACT_TYPES: Tuple[str, ...] = ("plan", "spec")

#: The two source KINDS a `From-*` bullet can name.
GRADUATION_SOURCE_KINDS: Tuple[str, ...] = ("backlog", "spec")


class GraduationArtifact(NamedTuple):
    """One artifact citing a source, as the pre-graduation view reports it.

    artifact_type: 'plan' | 'spec' (a cluster may MIX them, and `to-review` means a different thing
                   on each, so the type is carried rather than inferred from the path).
    id6:           the artifact's declared `- Id:`, or '' when it declares none (legacy specs).
    status:        its `- Status:` value, or '' when unreadable. This is what distinguishes
                   "already built" from "in flight", which is the whole point of the view.
    setid:         its `- Set:` terse id, or ''. One Set with many Orders is legitimate
                   decomposition; several DIFFERENT Sets is the case a human must look at.
    path:          repo-relative path, so the reader can open it.
    """

    artifact_type: str
    id6: str
    status: str
    setid: str
    path: str


def build_graduation_reverse_index(
    repo_root: Path,
) -> Dict[Tuple[str, str], List[GraduationArtifact]]:
    """Map every source `(kind, id6)` to the PLANS AND SPECS whose `From-*` bullet names it.

    ``kind`` is ``'backlog'`` or ``'spec'`` (i.e. which of the two link fields carried it), so a
    backlog item and a spec that happen to share an id6 prefix can never be conflated.

    Reads the cached `lineage` table via `artifact_meta.query_lineage` so every source bullet on
    an artifact is indexed, not only the first. Artifacts are yielded plans-before-specs and
    path-sorted within a type, which makes the output stable for a test that asserts membership
    rather than order.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    ctx = _meta_context_for_repo(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        return {}

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    resolved_root = repo_root.resolve()
    index: Dict[Tuple[str, str], List[GraduationArtifact]] = {}
    per_artifact: Dict[
        Tuple[int, str], Tuple[GraduationArtifact, List[Tuple[str, str]]]
    ] = {}

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        rows = _meta.query_lineage(project_context=ctx)

    # Pre-count null-parent_id6 from_backlog rows per child so a fail-closed multi-row list
    # (where every row carries parent_id6=None) never partially resolves via legacy unsplit fallback.
    null_fb_count_by_child: Dict[str, int] = {}
    for row in rows:
        if row.get("relation") == "from_backlog" and not row.get("parent_id6"):
            cid = str(row.get("child_id6") or "")
            null_fb_count_by_child[cid] = null_fb_count_by_child.get(cid, 0) + 1

    for row in rows:
        rel_name = row.get("relation")
        if rel_name not in ("from_backlog", "from_spec"):
            continue
        meta_type = row.get("type")
        if meta_type == "ipd":
            artifact_type = "plan"
            expected_suffix = ".ipd.md"
            type_order = 0
        elif meta_type == "spec":
            artifact_type = "spec"
            expected_suffix = ".spec.md"
            type_order = 1
        else:
            continue
        rel_stored = row.get("path") or ""
        if not rel_stored:
            continue
        try:
            abs_p = _meta.source_path(rel_stored, records_root, scan_repo)
        except Exception:
            continue
        if not abs_p.name.endswith(expected_suffix):
            continue
        if (
            abs_p.name in _SKIP_NAMES
            or _is_record_excluded_dir(abs_p, records_root, scan_repo)
            or _core.is_ignored_path(abs_p, repo_root, ignored_dirs)
        ):
            continue

        parent_raw = row.get("parent_raw") or ""
        source_keys: List[Tuple[str, str]] = []
        if rel_name == "from_backlog":
            parent_id6 = row.get("parent_id6")
            if isinstance(parent_id6, str) and _core.is_valid_artifact_id(parent_id6):
                source_keys.append(("backlog", parent_id6))
            elif (
                not parent_id6
                and "," in parent_raw
                and null_fb_count_by_child.get(str(row.get("child_id6") or ""), 0) == 1
            ):
                for bid in _S.parse_from_backlog_ids(parent_raw):
                    source_keys.append(("backlog", bid))
        else:
            tok = _meta_single_token(parent_raw)
            if tok and not _S.source_link_is_absent(tok):
                source_keys.append(("spec", tok))
        if not source_keys:
            continue

        try:
            rel = str(abs_p.resolve().relative_to(resolved_root))
        except ValueError:
            rel = str(abs_p)

        sort_key = (type_order, str(abs_p))
        entry = per_artifact.get(sort_key)
        if entry is None:
            raw_id = row.get("child_id6")
            declared_id = (
                str(raw_id)
                if (
                    not row.get("id_derived")
                    and raw_id
                    and _ARTIFACT_ID_RE.fullmatch(str(raw_id))
                )
                else ""
            )
            status = (
                _meta_single_token(row.get("legacy_raw_status"))
                or row.get("status")
                or ""
            )
            setid = row.get("legacy_raw_set") or row.get("set_id") or ""
            record = GraduationArtifact(
                artifact_type=artifact_type,
                id6=declared_id,
                status=status,
                setid=setid,
                path=rel,
            )
            dedup_keys: List[Tuple[str, str]] = []
            for sk in source_keys:
                if sk not in dedup_keys:
                    dedup_keys.append(sk)
            per_artifact[sort_key] = (record, dedup_keys)
        else:
            for sk in source_keys:
                if sk not in entry[1]:
                    entry[1].append(sk)

    for _sort_key, (record, keys) in sorted(per_artifact.items(), key=lambda kv: kv[0]):
        for key in keys:
            bucket = index.setdefault(key, [])
            if record not in bucket:
                bucket.append(record)
    return index


def build_plan_setid_index(
    repo_root: Path,
) -> Dict[str, List[GraduationArtifact]]:
    """Map every plan setid to the list of plan artifacts declaring it.

    This represents the plan-Set UNIVERSE (every setid on any plan in ANY lifecycle
    directory) and is deliberately NOT the reverse index, which indexes only artifacts
    carrying a `From-*` bullet (F-4).
    """
    from agent_workflows.project_context import project_records_dir

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    records_root = project_records_dir(repo_root)
    index: Dict[str, List[GraduationArtifact]] = {}
    state_map = _meta_state_map(repo_root, "ipd")
    for path, st_obj in sorted(state_map.items(), key=lambda kv: str(kv[0])):
        if not path.name.endswith(".ipd.md"):
            continue
        if (
            path.name in _SKIP_NAMES
            or _is_record_excluded_dir(path, records_root, repo_root)
            or _core.is_ignored_path(path, repo_root, ignored_dirs)
        ):
            continue
        setid = st_obj.legacy_raw_set or st_obj.set_id
        if not setid:
            continue
        declared_id = _meta_declared_id6(st_obj) or ""
        status = _meta_single_token(st_obj.legacy_raw_status) or st_obj.status or ""
        try:
            rel = str(Path(path).resolve().relative_to(Path(repo_root).resolve()))
        except ValueError:
            rel = str(path)
        record = GraduationArtifact(
            artifact_type="plan",
            id6=declared_id,
            status=status,
            setid=setid,
            path=rel,
        )
        bucket = index.setdefault(setid, [])
        if record not in bucket:
            bucket.append(record)
    return index


_GRADUATION_KIND_TO_SELECTOR_TYPE: Dict[str, str] = {
    "backlog": "backlog",
    "spec": "specs",
    "specs": "specs",
}


def read_source_graduated_to(
    repo_root: Path,
    source_id6: str,
    *,
    source_kind: Optional[str] = None,
) -> List[str]:
    """Find the source record for ``source_id6`` and return its ``- Graduated-To:`` entries.

    Resolves with ``selectors.resolve`` using plural record type names ('specs' not 'spec')
    and extracts entries in written order via ``releases.parse_graduated_to``.
    """
    from agent_workflows import releases as _releases  # lazy import avoids cycle
    from agent_workflows import selectors as _selectors

    types: Tuple[str, ...]
    if source_kind:
        mapped = _GRADUATION_KIND_TO_SELECTOR_TYPE.get(source_kind, source_kind)
        types = (mapped,)
    else:
        types = ("backlog", "specs")

    for t in types:
        res = _selectors.resolve(repo_root, t, source_id6)
        if res.kind == "id6" and res.paths:
            from agent_workflows import artifact_meta as _meta

            ctx = _meta_context_for_repo(repo_root)
            try:
                with _meta.ephemeral_if_uninitialized():
                    st = _meta.read(source_id6, project_context=ctx)
            except Exception:
                st = None
            if st is not None:
                raw_grad = (st.fields or {}).get("graduated_to")
                if raw_grad:
                    return list(_meta.parse_graduated_to(raw_grad))
            try:
                text = res.paths[0].read_text(encoding="utf-8")
            except OSError:
                return []
            return _releases.parse_graduated_to(text)
    return []


find_source_graduated_to = read_source_graduated_to


class GraduationCluster(NamedTuple):
    """What the pre-graduation view knows about ONE source.

    source_kind/source_id6: the source this answers about.
    artifacts:              every plan and spec citing it (possibly empty, which is the COMMON and
                            reassuring answer, not an error).
    setids:                 the distinct Sets those artifacts belong to, sorted. One Set is
                            decomposition; several is the partly-visible duplication case.
    forward_setids:         the source's own `- Graduated-To:` setids in written order.
    forward_artifacts:      the plan artifacts of those Sets from the plan-setid index, path-sorted.
    """

    source_kind: str
    source_id6: str
    artifacts: Tuple[GraduationArtifact, ...]
    setids: Tuple[str, ...]
    forward_setids: Tuple[str, ...] = ()
    forward_artifacts: Tuple[GraduationArtifact, ...] = ()

    @property
    def artifact_count(self) -> int:
        """How many artifacts cite this source. NAMED `artifact_count` rather than `count` because
        this is a `NamedTuple`, so a `count` member would SHADOW `tuple.count` with an incompatible
        signature."""
        return len(self.artifacts)

    @property
    def terminal_artifacts(self) -> Tuple[GraduationArtifact, ...]:
        """The members that already reached a TERMINAL status, i.e. the costly case: work that has
        LANDED. Deliberately computed from the artifacts rather than from the directory, because a
        status is what a reader acts on."""
        return tuple(
            a for a in self.artifacts if a.status in GRADUATION_TERMINAL_STATUSES
        )

    @property
    def forward_unresolved(self) -> Tuple[str, ...]:
        """Entries in forward_setids that resolve to no plan Set."""
        resolved = {a.setid for a in self.forward_artifacts if a.setid}
        return tuple(sid for sid in self.forward_setids if sid not in resolved)

    @property
    def forward_count(self) -> int:
        """How many forward artifacts belong to this source's Graduated-To Sets."""
        return len(self.forward_artifacts)

    @property
    def has_any_link(self) -> bool:
        """True if the source has any linked artifacts in either direction."""
        return bool(self.artifact_count or self.forward_setids)


#: Statuses that mean the artifact's work is OVER (in either direction). Used only to HIGHLIGHT the
#: already-landed members, never to filter them out: a view that read `pending/` only would miss
#: every executed sibling and would be worst exactly where re-doing work is most expensive.
GRADUATION_TERMINAL_STATUSES: frozenset = frozenset(
    {
        "executed",
        "superseded",
        "not-executed",
        "implemented",
        "deferred",
        "parked",
    }
)


def graduation_cluster(
    repo_root: Path,
    source_id6: str,
    *,
    source_kind: Optional[str] = None,
    index: Optional[Dict[Tuple[str, str], List[GraduationArtifact]]] = None,
    plan_setids: Optional[Dict[str, List[GraduationArtifact]]] = None,
) -> GraduationCluster:
    """Every plan and spec already citing ``source_id6``, for the pre-graduation view.

    ``source_kind`` narrows to one link field; omitted (the usual case, since an operator types an
    id6 and not a field name) it UNIONS both, because an id6 is unique across the inventory so a
    token naming a backlog item cannot also name a spec.

    Pass ``index`` to reuse an already-built reverse index (the whole-corpus shape); otherwise one
    pass is built here. Pass ``plan_setids`` to reuse an already-built plan-setid index. READ-ONLY:
    it reports and decides nothing, and it applies no ``count > 1`` judgement, because multiple
    artifacts per source is legitimate decomposition.
    """
    idx = index if index is not None else build_graduation_reverse_index(repo_root)
    kinds = (source_kind,) if source_kind else GRADUATION_SOURCE_KINDS
    artifacts: List[GraduationArtifact] = []
    for kind in kinds:
        for record in idx.get((kind, source_id6), []):
            if record not in artifacts:
                artifacts.append(record)
    setids = tuple(sorted({a.setid for a in artifacts if a.setid}))

    fwd_setids_list = read_source_graduated_to(
        repo_root, source_id6, source_kind=source_kind
    )
    forward_setids = tuple(fwd_setids_list)

    psi = plan_setids if plan_setids is not None else build_plan_setid_index(repo_root)
    fwd_arts: List[GraduationArtifact] = []
    for sid in forward_setids:
        for plan_art in psi.get(sid, []):
            if plan_art not in fwd_arts:
                fwd_arts.append(plan_art)
    fwd_arts.sort(key=lambda a: a.path)
    forward_artifacts = tuple(fwd_arts)

    return GraduationCluster(
        source_kind=source_kind or "any",
        source_id6=source_id6,
        artifacts=tuple(artifacts),
        setids=setids,
        forward_setids=forward_setids,
        forward_artifacts=forward_artifacts,
    )


#: THE VIEW'S OWN HONESTY, AS DATA, so it can be rendered into the OUTPUT rather than living only in
#: a plan file. Backlog `14dit-zik18` names three cases and requires the work to "say honestly which of
#: the three cases above it can and cannot detect"; a limit recorded only in a plan is invisible to
#: the person reading the view, which is exactly who needs it.
#:
#: Each row is (case, verdict, why). The verdicts are deliberately NOT all positive: over-claiming
#: here would be the same false confidence backlog `14dit-zik18` exists to prevent.
GRADUATION_VIEW_LIMITS: Tuple[Tuple[str, str, str], ...] = (
    (
        "legitimate decomposition",
        "VISIBLE",
        "the Set and Order of each artifact are shown, so one Set with several Orders reads as the "
        "deliberate decomposition it is; a source with many artifacts is NOT a defect",
    ),
    (
        "accidental duplication",
        "PARTLY VISIBLE",
        "the view shows that two artifacts belong to DIFFERENT Sets, but it cannot compare their "
        "scopes, so it cannot tell overlapping work from adjacent work; a human must read them",
    ),
    (
        "already implemented",
        "NOT DETECTABLE",
        "there is no per-requirement tracking: a spec carries ONE whole-artifact status with no "
        "partial-implementation state, and `implemented` requires only a resolvable citation rather "
        "than semantic verification, so 'is requirement G5 built?' cannot be answered mechanically. "
        "Tracked by backlog `12cat-yud56`",
    ),
)

#: WHAT A ZERO-RESULT DOES AND DOES NOT PROVE. The index's input is the `From-Backlog:`/`From-Spec:`
#: BULLET, not the work, so an artifact that addresses a source without carrying such a link is
#: invisible to it. Reported with every answer, because a silence mistaken for "nothing exists" would
#: cause the very duplication the view exists to prevent.
GRADUATION_VIEW_COVERAGE: str = (
    "Searched: PLANS and SPECS (every lifecycle directory, including executed/ and the other "
    "terminal ones), matched by their `- From-Backlog:` / `- From-Spec:` bullet, and this "
    "source's own `- Graduated-To:` field. Work that addresses this source WITHOUT carrying such "
    "a link is invisible here, so 'no artifacts' means 'nothing LINKED to it', never 'nothing exists'."
)


class CloseVerdict(NamedTuple):
    """Structured verdict from `evaluate_blocking_close`.

    legitimate: may this transition proceed?
    severity:   'ok' (unchecked/allowed) | 'warn' (allowed, advisory) | 'error' (fail-closed).
    reason:     machine/human explanation.
    fixes:      the concrete remedies to offer on an error.
    path:       HANDOFF|SATISFIED|DE-GATED|None (which legitimacy path matched).
    rule:       the diagnostic rule ID associated with this verdict (or None).
    """

    legitimate: bool
    severity: str
    reason: str
    fixes: Tuple[str, ...]
    path: Optional[str]
    rule: Optional[str] = None


def _same_release(
    repo_root: Path,
    a: Optional[str],
    b: Optional[str],
    *,
    cache: Optional[Dict[str, Optional[Path]]] = None,
) -> bool:
    """True when two Blocks-Release gate values denote the same release.

    Matches if strings are equal, or if both resolve to the same release record path
    via `releases.resolve_release`. If either does not resolve, falls back to string
    equality. Guards None explicitly: a None gate (meaning no Blocks-Release line)
    never resolves or compares equal to a real gate.
    """
    if a is None or b is None:
        return a == b
    if a == b:
        return True

    from agent_workflows import releases as _releases

    def _resolve(val: str) -> Optional[Path]:
        if cache is not None:
            if val in cache:
                return cache[val]
            target = _releases.resolve_release(repo_root, val)
            cache[val] = target
            return target
        return _releases.resolve_release(repo_root, val)

    ra = _resolve(a)
    rb = _resolve(b)
    if ra is not None and rb is not None:
        return ra == rb
    return a == b


def _carrier_is_executed(path: Path) -> bool:
    """True iff the carrier artifact is in a finished terminal state.

    Maintainer ruling 2026-09-26 (OQ-01, backlog 91teg-mix53, closescope 75vuy-bib72):
    a release-blocking backlog item may close done on the HANDOFF route only
    when the carrier has actually executed/implemented.

    PLANS VS SPECS DIFFER IN WHERE THEIR TRUTH LIVES:
      - For a PLAN (.ipd.md): a plan's - Status: field CANNOT tell you its bucket
        (a plan stays in pending/ through draft/to-review/reviewed/approved, and moves
        to executed/ only when executed; see runner_shared.plan_bucket). Therefore,
        we check for an "executed" directory segment in the path. Matching the segment
        anywhere in the path handles sharded executed archives (e.g. executed/YYYYMM/).
        We do NOT use is_retired because is_retired is also True for superseded,
        not-executed, parked, and done, which are terminal but not finished.
      - For a SPEC (.spec.md): a spec's lifecycle state lives in its - Status:
        metadata field ("implemented"). Re-reading the file is necessary because
        find_from_backlog_artifacts yields only (path, blocks_release) pairs without status.
    """
    p = Path(path)
    if p.name.endswith(".ipd.md"):
        return "executed" in p.parts
    if p.name.endswith(".spec.md"):
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import project_context as _proj_ctx

        owner = _proj_ctx.record_owner_root(p)
        if owner is not None:
            st = _meta_state_for_path(owner, p, meta_type="spec")
            if st is not None:
                return st.status == "implemented"
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            return False
        return _meta.read_text(text, record_type="spec").status == "implemented"
    return False


def _carrier_state_is_executed(path: Path, state: Optional[Any]) -> bool:
    """Return True iff the carrier artifact is in a finished terminal state using its loaded State."""
    p = Path(path)
    if p.name.endswith(".ipd.md"):
        return "executed" in p.parts
    if p.name.endswith(".spec.md") and state is not None:
        return getattr(state, "status", None) == "implemented"
    return _carrier_is_executed(p)


def _lane_carrier_is_executed(
    repo_root: Path,
    carrier_path: Path,
    ref: str,
) -> bool:
    """Verify whether ``carrier_path`` is terminal executed/implemented in git ``ref``.

    Checked via `git ls-tree -r --name-only <ref>` against the repository that holds ``ref``
    (probing ``record_git_root(carrier_path)``, ``record_git_root(project_records_dir(repo_root))``,
    and ``repo_root``) and never trusted. For a plan (.ipd.md), requires a path in the ref whose
    parts contain 'executed' for that carrier's id6/filename. For a spec (.spec.md), reads its
    state at that ref via `artifact_meta.read_at` bound to that same repository and checks for
    status `implemented`.
    """
    from agent_workflows import project_context as _proj_ctx

    p = Path(carrier_path)
    if not (p.name.endswith(".ipd.md") or p.name.endswith(".spec.md")):
        return False

    candidates: List[Path] = []
    seen: Set[Path] = set()

    def _add_candidate(cand: Optional[Path]) -> None:
        if cand is None:
            return
        try:
            key = cand.resolve()
        except OSError:
            key = cand
        if key not in seen:
            seen.add(key)
            candidates.append(cand)

    _add_candidate(_proj_ctx.record_git_root(p))
    try:
        _add_candidate(
            _proj_ctx.record_git_root(_proj_ctx.project_records_dir(repo_root))
        )
    except Exception:
        pass
    _add_candidate(Path(repo_root))

    git_root: Optional[Path] = None
    for cand in candidates:
        if not cand.is_dir():
            continue
        rc_v, _o_v, _e_v = _git_capture(
            cand, ["rev-parse", "--verify", f"{ref}^{{tree}}"]
        )
        if rc_v == 0:
            git_root = cand
            break
    if git_root is None:
        return False

    if p.name.endswith(".ipd.md"):
        rc, out, _err = _git_capture(git_root, ["ls-tree", "-r", "--name-only", ref])
        if rc != 0:
            return False
        from agent_workflows import artifact_naming as _naming

        m = _naming.parse_clustered(p.name)
        cid6 = m.group("id6") if m and "id6" in m.groupdict() else None
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            lp = Path(line)
            if "executed" in lp.parts:
                if lp.name == p.name or (cid6 and cid6 in lp.name):
                    return True
        return False
    if p.name.endswith(".spec.md"):
        rc, out, _err = _git_capture(git_root, ["ls-tree", "-r", "--name-only", ref])
        if rc != 0:
            return False
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import artifact_naming as _naming

        m = _naming.parse_clustered(p.name)
        cid6 = m.group("id6") if m and "id6" in m.groupdict() else None
        target_path = None
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            lp = Path(line)
            if lp.name == p.name or (cid6 and cid6 in lp.name):
                target_path = line
                break
        if not target_path:
            try:
                target_path = str(p.resolve().relative_to(git_root.resolve()))
            except ValueError:
                target_path = str(p)
        with _meta.ephemeral_if_uninitialized():
            ctx = _git_read_at_context(git_root, rel_path=target_path)
            layout_repo, _rel_rec = _staged_meta_layout(git_root, ctx)
            try:
                same_git = layout_repo.resolve() == git_root.resolve()
            except OSError:
                same_git = layout_repo == git_root
            if not same_git:
                norm_tp = target_path.replace("\\", "/").removeprefix("./")
                git_root_res = git_root.resolve()
                if norm_tp.startswith(".agents/"):
                    rec_root = git_root_res / ".agents"
                elif norm_tp.startswith("records/"):
                    rec_root = git_root_res / "records"
                elif norm_tp.startswith("specs/"):
                    rec_root = git_root_res
                else:
                    rec_root = git_root_res / ".aw" / "records"
                ctx = type(
                    "_GitReadAtCtx",
                    (),
                    {
                        "logical_roots": {
                            "records": rec_root,
                            "state": git_root_res / ".aw" / "state",
                        },
                        "repo_root": git_root_res,
                        "target_repo": str(git_root_res),
                    },
                )()
            spec_id = cid6 or _meta.resolve_id_at(target_path, ref, project_context=ctx)
            if not spec_id:
                return False
            res = _meta.read_at(
                spec_id, ref, project_context=ctx, path_hint=target_path
            )
            return (
                res.kind == "ok"
                and res.state is not None
                and res.state.status == "implemented"
            )
    return False


def evaluate_blocking_close(
    repo_root: Path,
    item_path: Path,
    target_status: str,
    evidence: Optional[str] = None,
    *,
    item_text: Optional[str] = None,
    item_state: Optional[Any] = None,
    prior_priority: Optional[str] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
    lane_carrier_override: Optional[tuple[str, str]] = None,
    carrier_index: Optional[Dict[str, List[Tuple[Path, Optional[str]]]]] = None,
    policy_override: Optional[Any] = None,
    actor: Optional[str] = None,
) -> CloseVerdict:
    """The shared close-legitimacy predicate for a release-gated backlog item (bklggrad 67tam-vom76).

    Reads the item's POST-mutation state (pass `item_text` to evaluate an in-memory item, e.g. after
    a same-call `--blocks-release -`/`--evidence`; else the file is read). Only items that carry a
    `- Blocks-Release:` line are gated; everything else returns legitimate/ok (unchecked).

    Transitions:
      -> done   : LEGITIMATE iff one of
                    HANDOFF  - at least one same-gate carrier exists AND every From-Backlog carrier, gated or not, is executed/implemented, matching runner_shared.evaluate_backlog_close (backlog 98bor-qod93)
                    SATISFIED- a resolvable `evidence` artifact citation
                    DE-GATED - the (post-mutation) item no longer carries Blocks-Release
                  else ILLEGITIMATE (severity error, fail-closed).
      -> parked : WARN (allowed): the gate is hidden from the active view; hint to de-gate.
      priority-demote of a blocker (prior_priority outranks the new one): WARN (allowed).
      everything else: ok (unchecked).

    lifepol `73gon-zom99` E-04 (spec `96neb-muh63` 4.1 C-6): the two WARNED branches consult
    `lifecycle_policy.evaluate_transition` with C-6 present, so a repository policy (or a
    `--policy-deny C-6` in `policy_override`) that closes them upgrades the warning to an error. The
    `->done` branch is the C-6 INVARIANT half and is never relaxed by policy. `policy_override` and
    `actor` are optional, so every existing caller keeps its verdict under the default policy.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    st: Any = item_state
    if st is None:
        if item_text is not None:
            st = _meta.read_text(item_text, record_type="backlog")
        else:
            st = _meta_state_for_path(repo_root, Path(item_path), meta_type="backlog")
            if st is None:
                st = _meta.read_text(
                    Path(item_path).read_text(encoding="utf-8"), record_type="backlog"
                )
    item_id6 = _meta_declared_id6(st)
    blocks_release = _meta_single_token((st.fields or {}).get("blocks_release"))
    raw_ce = (st.fields or {}).get("close_evidence")
    item_close_evidence = str(raw_ce).strip() or None if raw_ce else None

    # Resolve lane carrier override pair if provided
    ov_ref = lane_carrier_ref
    ov_path = lane_carrier_path
    if lane_carrier_override is not None:
        if (
            isinstance(lane_carrier_override, (tuple, list))
            and len(lane_carrier_override) == 2
        ):
            a, b = lane_carrier_override
            if ("/" in str(a) or str(a).endswith(".md")) and not (
                "/" in str(b) or str(b).endswith(".md")
            ):
                ov_path, ov_ref = str(a), str(b)
            elif ("/" in str(b) or str(b).endswith(".md")) and not (
                "/" in str(a) or str(a).endswith(".md")
            ):
                ov_ref, ov_path = str(a), str(b)
            else:
                ov_path, ov_ref = str(a), str(b)
        elif (
            isinstance(lane_carrier_override, dict) and len(lane_carrier_override) == 1
        ):
            ov_path, ov_ref = next(iter(lane_carrier_override.items()))

    def _matches_override(carrier: Path, target: str) -> bool:
        try:
            if carrier.resolve() == (repo_root / target).resolve():
                return True
        except Exception:
            pass
        try:
            if carrier.resolve() == Path(target).resolve():
                return True
        except Exception:
            pass
        return carrier.name == Path(target).name

    if target_status == "done":
        # DE-GATED: the post-mutation item carries no Blocks-Release -> nothing to preserve.
        if not blocks_release:
            return CloseVerdict(
                True, "ok", "no release gate to preserve", (), "DE-GATED"
            )
        # HANDOFF: at least one same-gate carrier exists AND every From-Backlog carrier, gated or not,
        # is executed/implemented, matching runner_shared.evaluate_backlog_close (backlog 98bor-qod93).
        # Maintainer ruling 2026-09-26 (OQ-01, backlog 91teg-mix53, closescope 75vuy-bib72), tightened by
        # anycarrier Order 1 (88tuc-bid27, backlog 51now-buq37) and 98bor-qod93 Order 1 (13soc-per61).
        same_gate_carriers: List[Path] = []
        all_carriers: List[Path] = []
        if item_id6:
            release_cache: Dict[str, Optional[Path]] = {}
            carrier_items = (
                carrier_index.get(item_id6, [])
                if carrier_index is not None
                else find_from_backlog_artifacts(repo_root, item_id6)
            )
            all_carriers = [p for p, _br in carrier_items]
            for _p, carrier_br in carrier_items:
                if _same_release(
                    repo_root, carrier_br, blocks_release, cache=release_cache
                ):
                    same_gate_carriers.append(_p)

            def _carrier_eval(c: Path) -> bool:
                if ov_ref and ov_path and _matches_override(c, ov_path):
                    if _lane_carrier_is_executed(repo_root, c, ov_ref):
                        return True
                return _carrier_is_executed(c)

            if same_gate_carriers and all(_carrier_eval(_c) for _c in all_carriers):
                return CloseVerdict(
                    True,
                    "ok",
                    f"gate {blocks_release!r} handed off to a From-Backlog plan or spec",
                    (),
                    "HANDOFF",
                )
        # SATISFIED: a resolvable evidence artifact citation (explicit argument wins, item bullet fallback).
        effective_evidence = evidence if evidence is not None else item_close_evidence
        if effective_evidence and resolve_evidence_artifact(
            repo_root, effective_evidence
        ):
            if _evidence_plan_unshipped(repo_root, effective_evidence):
                return CloseVerdict(
                    False,
                    "error",
                    (
                        f"cited evidence {effective_evidence!r} names a plan that has not shipped "
                        f"(is not in executed/)"
                    ),
                    (
                        "cite the plan once it is executed",
                        "hand the gate to a plan: add `- From-Backlog: <this id6>` (and the same "
                        "`- Blocks-Release`) to a plan via `aw ipd set ... --from-backlog <id6>`",
                        "cite satisfying evidence: `aw backlog set done <item> --evidence <in-tree artifact path; a cited plan must be executed and a cited spec must be implemented>`",
                        "explicitly release the gate first: `aw backlog set done <item> --blocks-release -`",
                    ),
                    None,
                )
            if _evidence_spec_unshipped(repo_root, effective_evidence):
                return CloseVerdict(
                    False,
                    "error",
                    (
                        f"cited evidence {effective_evidence!r} names a spec that has not shipped "
                        f"(status is not implemented)"
                    ),
                    (
                        "cite the spec once it is implemented",
                        "hand the gate to a plan: add `- From-Backlog: <this id6>` (and the same "
                        "`- Blocks-Release`) to a plan via `aw ipd set ... --from-backlog <id6>`",
                        "cite satisfying evidence: `aw backlog set done <item> --evidence <in-tree artifact path; a cited plan must be executed and a cited spec must be implemented>`",
                        "explicitly release the gate first: `aw backlog set done <item> --blocks-release -`",
                    ),
                    None,
                )
            return CloseVerdict(
                True,
                "ok",
                f"gate {blocks_release!r} satisfied by resolvable evidence {effective_evidence!r}",
                (),
                "SATISFIED",
            )
        # If same-gate carriers exist but none is executed, give the graduated-first refusal (E-04).
        if same_gate_carriers:
            non_terminal = [c for c in all_carriers if not _carrier_eval(c)]
            carrier_list = ", ".join(
                p.name for p in (non_terminal or same_gate_carriers)
            )
            return CloseVerdict(
                False,
                "error",
                (
                    f"gate {blocks_release!r} is handed off to From-Backlog carrier(s) "
                    f"({carrier_list}) but the work has not shipped (carrier is not executed/implemented)"
                ),
                (
                    f"aw backlog set {item_id6 or '<item>'} --status graduated (keep the item as a release blocker until the plan executes)",
                    "cite satisfying evidence: `aw backlog set done <item> --evidence <in-tree artifact path; a cited plan must be executed and a cited spec must be implemented>`",
                    "explicitly release the gate first: `aw backlog set done <item> --blocks-release -`",
                ),
                None,
            )
        # else fail-closed with the three fixes.
        return CloseVerdict(
            False,
            "error",
            (
                f"backlog item carries Blocks-Release {blocks_release!r}; closing it `done` would "
                f"silently drop that release gate"
            ),
            (
                "hand the gate to a plan: add `- From-Backlog: <this id6>` (and the same "
                "`- Blocks-Release`) to a plan via `aw ipd set ... --from-backlog <id6>`",
                "cite satisfying evidence: `aw backlog set done <item> --evidence <in-tree artifact path; a cited plan must be executed and a cited spec must be implemented>`",
                "explicitly release the gate first: `aw backlog set done <item> --blocks-release -`",
            ),
            None,
        )

    # bklgrad Order 01 (34fux-siv85) E-03: `graduated` is EXPLICITLY legitimate for a release-gated item and
    # drops nothing: the item keeps its `Blocks-Release` field, and `aw attention` maps `graduated` to
    # `active` (not `done`), so it stays in the outstanding release-blocker set. This is stated as its
    # own branch rather than left to the trailing "unchecked" fall-through so it cannot be mistaken for
    # an oversight. Critically, `graduated` is NOT a substitute for `done`: reaching `done` still
    # requires HANDOFF / SATISFIED / DE-GATED above, so a release can never ship with its blockers
    # merely graduated.
    if target_status == "graduated" and blocks_release:
        return CloseVerdict(
            True,
            "ok",
            (
                f"graduated preserves gate {blocks_release!r} (item stays a release blocker; "
                f"`done` still requires handoff, evidence, or explicit de-gating)"
            ),
            (),
            None,
        )

    if target_status == "parked" and blocks_release:
        warned = CloseVerdict(
            True,
            "warn",
            (
                f"parking a release-blocking item hides gate {blocks_release!r} from the active "
                f"release-blocker view; de-gate (`--blocks-release -`) if it truly no longer blocks"
            ),
            (),
            None,
        )
        return _policy_upgrade_warned_close(
            repo_root, st, target_status, warned, policy_override, actor
        )

    if (
        blocks_release
        and prior_priority is not None
        and target_status not in ("done", "parked")
    ):
        new_priority = _meta_single_token((st.fields or {}).get("priority"))
        pr = _PRIORITY_RANK.get((prior_priority or "").lower())
        nr = _PRIORITY_RANK.get((new_priority or "").lower())
        if pr is not None and nr is not None and nr < pr:
            warned = CloseVerdict(
                True,
                "warn",
                (
                    f"demoting the priority of a release-blocking item ({prior_priority} -> "
                    f"{new_priority}) may contradict its Blocks-Release {blocks_release!r}"
                ),
                (),
                None,
            )
            return _policy_upgrade_warned_close(
                repo_root, st, target_status, warned, policy_override, actor
            )

    return CloseVerdict(True, "ok", "unchecked transition", (), None)


#: lifepol `73gon-zom99` E-04: the rule id a policy-upgraded warned close refuses with.
LIFECYCLE_POLICY_CLOSE_RULE = "check.lifecycle-policy-closed"


def _policy_upgrade_warned_close(
    repo_root: Path,
    state: Any,
    target_status: str,
    warned: CloseVerdict,
    policy_override: Optional[Any],
    actor: Optional[str],
) -> CloseVerdict:
    """Return ``warned``, or an error verdict when the lifecycle policy closes this C-6 transition.

    The automated-vs-human split is the setter's (`status_set.policy_caller_is_automated`), so `aw
    check`, the pre-commit hook and the setter cannot disagree about who the caller is. A caller that
    passes no actor is classified from the environment alone. Never raises: a predicate failure is
    already a REFUSE verdict, and an import failure keeps the shipped warning.
    """
    try:
        from agent_workflows import config as _cfg
        from agent_workflows import lifecycle_policy as _lp
        from agent_workflows import status_set as _ss
    except Exception:  # noqa: BLE001
        return warned
    old_status = str(getattr(state, "status", None) or "open").strip().lower()
    eff_actor = actor or "aw backlog"
    automated = _ss.policy_caller_is_automated(
        eff_actor, by_human=False, target_status=target_status
    )
    verdict = _lp.evaluate_transition(
        "backlog",
        old_status,
        target_status,
        _lp.ConditionState(is_automated=automated, release_blocker_warned=True),
        lambda: _cfg.read_lifecycle_automation_policy(repo_root),
        policy_override,
        actor=eff_actor,
    )
    if verdict.permitted:
        return warned
    fixes: Tuple[str, ...] = (
        (f"pass {verdict.remedy_flag} to open it for this call",)
        if verdict.remedy_flag
        else ()
    )
    return CloseVerdict(
        False,
        "error",
        f"{warned.reason}; the lifecycle policy refuses it ({verdict.closure_kind}): {verdict.reason}",
        fixes,
        None,
        LIFECYCLE_POLICY_CLOSE_RULE,
    )


_BACKLOG_DONE_RE = _re.compile(r"(?:^|/)backlog/done/[^/]+\.md$")


def _staged_backlog_done_items(repo_root: Path) -> List[str]:
    """Repo-relative paths of backlog items UNDER a `backlog/done/` dir that are added/modified/renamed
    in the STAGED index of the current commit (commit-scoped, like check_status_untooled). Empty when
    nothing under backlog/ is staged (fast no-op on an ordinary `aw check`)."""
    repo_root = Path(repo_root)
    ctx = _git_read_at_context(repo_root)
    repo_dir, rel_records = _staged_meta_layout(repo_root, ctx)
    backlog_dir = f"{rel_records}/backlog" if rel_records else "backlog"
    try:
        same_repo = repo_dir.resolve() == repo_root.resolve()
    except OSError:
        same_repo = repo_dir == repo_root
    pathspecs: List[str] = [backlog_dir]
    if same_repo and ".agents/backlog" not in pathspecs:
        pathspecs.append(".agents/backlog")

    rc, out, _err = _git_capture(
        repo_dir,
        [
            "diff",
            "--cached",
            "--name-status",
            "-M",
            "--",
            *pathspecs,
        ],
    )
    if rc != 0 or not out.strip():
        return []
    paths: List[str] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if not parts:
            continue
        code = parts[0].strip()
        if code.startswith("D"):
            continue  # a deletion carries no new done state
        new_path = parts[-1].strip()
        if code.startswith("R") and len(parts) >= 3:
            # A RENAME whose source was ALREADY in a `backlog/done/` dir closes nothing: the item was
            # done before this commit, so this commit is not a close and must not be judged as one.
            # Measured 2026-11-09: renaming 7 historical done items to drop a trailing slug hyphen
            # made this guard re-judge a September close that predates the gate rule.
            old_path = parts[1].strip().replace("\\", "/")
            if _BACKLOG_DONE_RE.search(old_path):
                continue
        if (
            _BACKLOG_DONE_RE.search(new_path.replace("\\", "/"))
            and new_path not in paths
        ):
            paths.append(new_path)
    return paths


def _from_backlog_carrier_records(
    repo_root: Path,
    *,
    backlog_ids: Optional[Collection[str]] = None,
    meta_types: Tuple[Tuple[str, str], ...] = (
        ("ipd", ".ipd.md"),
        ("spec", ".spec.md"),
    ),
) -> Dict[str, List[Tuple[Path, Any]]]:
    """Indexed ``from_backlog`` carrier lookup returning ``{item_id6: [(path, State), ...]}``.

    When ``backlog_ids`` is given, queries only carriers referencing those backlog ``id6`` tokens
    via :func:`_meta_records_with_fields` (short-circuiting to ``{}`` when empty) and validates
    every returned carrier through :func:`_meta_from_backlog_ids`.
    """
    norm_ids = _normalize_id6_filter(backlog_ids)
    if norm_ids is not None and not norm_ids:
        return {}
    index: Dict[str, List[Tuple[Path, Any]]] = {}
    for meta_type, suffix in meta_types:
        for p, st in _meta_records_with_fields(
            repo_root,
            meta_type,
            suffix=suffix,
            from_backlog_ids=norm_ids,
        ):
            for val in _meta_from_backlog_ids(st):
                if norm_ids is not None and val not in norm_ids:
                    continue
                index.setdefault(val, []).append((p, st))
    return index


def _from_backlog_carrier_index(
    repo_root: Path,
    *,
    backlog_ids: Optional[Collection[str]] = None,
) -> Dict[str, List[Tuple[Path, Optional[str]]]]:
    """Query plans and specs indexed by `- From-Backlog:` item id6:
    ``{item_id6: [(carrier_path, carrier_blocks_release_or_None), ...]}``.

    nobugship 11cij-qiv81 E-01. THE SINGLE OWNER of "which artifacts carry a handoff for this item",
    consumed by BOTH `check_release_gate_consistency` (Rule 2) and `check_live_bug_gate`, so the two
    rules cannot disagree about what a carrier is and neither needs its own copy of the
    `Blocks-Release` / `From-Backlog` regexes.

    When ``backlog_ids`` is provided, narrows the underlying SQLite lineage query to carriers
    referencing those backlog items.

    The carrier gate is None when the artifact carries no `- Blocks-Release:` line at all, and is
    kept DISTINCT from the empty string so a caller can tell "no gate field" from a malformed one.
    """
    records = _from_backlog_carrier_records(repo_root, backlog_ids=backlog_ids)
    index: Dict[str, List[Tuple[Path, Optional[str]]]] = {}
    for val, entries in records.items():
        index[val] = [
            (
                p,
                _meta_blocks_release_preserving_empty(
                    (st.fields or {}).get("blocks_release")
                ),
            )
            for p, st in entries
        ]
    return index


def _item_close_date(
    item_text: Optional[str] = None,
    *,
    repo_root: Optional[Path] = None,
    item_id6: Optional[str] = None,
) -> Optional[str]:
    """Derive the close date (compact YYYYMMDD) for a backlog item from its workflow history (69cey-kep21 E-02).

    Reads events via `artifact_meta.history(item_id6)` when repository context is provided,
    extracting the newest record date and formatting compact YYYYMMDD (D-6). Falls back to
    `artifact_meta.read_text` and its `State.last_history_day` when called directly on in-memory text.
    """
    if repo_root is not None and item_id6 is not None:
        from agent_workflows import artifact_meta as _meta

        ctx = _meta_context_for_repo(repo_root)
        try:
            with _meta.ephemeral_if_uninitialized():
                events = _meta.history(item_id6, project_context=ctx)
        except Exception:
            events = []
        dates: List[str] = []
        for ev in events:
            op = ev.get("op")
            if op == "checkpoint":
                # Migration checkpoint events carry the migration timestamp in `at`
                # and the historical record date in `fields.last_history_day`; never
                # treat the migration timestamp itself as the item's close date.
                day = (ev.get("fields") or {}).get("last_history_day")
            elif op == "legacy":
                day = ev.get("observed_day")
            else:
                day = ev.get("observed_day")
                if not day and ev.get("at"):
                    day = str(ev["at"])[:10]
            if day:
                compact = str(day).replace("-", "").strip()
                if len(compact) >= 8 and compact[:8].isdigit():
                    dates.append(compact[:8])
        return max(dates) if dates else None

    if not item_text:
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(item_text, record_type="backlog")
    date_str = st.last_history_day
    if not date_str:
        return None
    compact = date_str.replace("-", "").strip()
    return compact if len(compact) >= 8 else None


class HandoffReadyFinding(NamedTuple):
    """One reason a source's handoff is not ready (61faj-cof29 E-01)."""

    code: str
    plan_id6: str
    detail: str
    remedy: str


class HandoffReadyResult(NamedTuple):
    """The aggregate handoff-readiness evaluation for a source artifact."""

    ready: bool
    findings: Tuple[HandoffReadyFinding, ...] = ()


_READY_PLAN_STATUSES: FrozenSet[str] = frozenset(
    {"to-review", "reviewed", "approved", "auto-approved", "executed"}
)


def evaluate_handoff_ready(
    repo_root: Path,
    source_type: str,
    source_id6: str,
    *,
    carrier_index: Optional[Dict[str, List[Tuple[Path, Optional[str]]]]] = None,
    plan_setid_index: Optional[Dict[str, List[GraduationArtifact]]] = None,
) -> HandoffReadyResult:
    """Evaluate whether all handed-off plans for a source are ready (gradcover 61faj-cof29 E-01).

    source_type: 'backlog' | 'spec'
    source_id6: the source artifact's 6-character identifier.

    A handoff plan is an active (non-terminal-directory) plan whose `- From-Backlog:` (for backlog)
    or `- From-Spec:` (for spec) names the source. A spec carrying `- From-Backlog:` also counts
    as a handoff for a backlog source and is ready when its status is `approved` or later.

    Findings:
      - no handoff at all;
      - a plan below `to-review`;
      - a plan failing `ipd_lint.lint_file(..., checkpoint="author", suppress_s408=True)`;
      - an orchestrator failing `orchestrator_readiness.review_readiness(..., ask=False)`.

    A completed handoff is ready: when every linked plan sits in a terminal directory
    (`executed/`, `superseded/`, `not-executed/`) and at least one is `executed`, there is no
    active plan and that is not a finding.

    A source whose `- Graduated-To:` names a Set that resolves but whose plans carry no
    `- From-Backlog:` is judged by that Set's plans instead.
    """
    repo_root = Path(repo_root)
    source_kind = "backlog" if source_type in ("backlog", "backlog_item") else "spec"
    if not source_id6:
        return HandoffReadyResult(
            ready=False,
            findings=(
                HandoffReadyFinding(
                    "no-handoff",
                    None,
                    f"no handoff plan or spec found for {source_type} {source_id6}",
                    f"author a plan or spec with `- From-{source_type.title()}: {source_id6}`",
                ),
            ),
        )

    from agent_workflows import artifact_meta as _meta

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        plan_paths: List[Path] = []
        spec_paths: List[Path] = []

        if source_kind == "backlog":
            if carrier_index is not None:
                raw_carriers = carrier_index.get(source_id6, [])
            else:
                raw_carriers = find_from_backlog_artifacts(repo_root, source_id6)
            for p, _br in raw_carriers:
                if p.name.endswith(".ipd.md"):
                    if p not in plan_paths:
                        plan_paths.append(p)
                elif p.name.endswith(".spec.md"):
                    if p not in spec_paths:
                        spec_paths.append(p)
        else:
            raw_carriers = find_from_spec_plans(repo_root, source_id6)
            for p, _br in raw_carriers:
                if p not in plan_paths:
                    plan_paths.append(p)

        # If no From-Backlog / From-Spec carriers found, fall back to Graduated-To Set
        if not plan_paths and not spec_paths:
            grad_setids = read_source_graduated_to(
                repo_root, source_id6, source_kind=source_kind
            )
            if grad_setids:
                psi = (
                    plan_setid_index
                    if plan_setid_index is not None
                    else build_plan_setid_index(repo_root)
                )
                for s in grad_setids:
                    for art in psi.get(s, []):
                        p = (repo_root / art.path).resolve()
                        if p.is_file() and p not in plan_paths:
                            plan_paths.append(p)

        if not plan_paths and not spec_paths:
            rem = (
                f"author a plan or spec with `- From-Backlog: {source_id6}`"
                if source_kind == "backlog"
                else f"author a plan with `- From-Spec: {source_id6}`"
            )
            return HandoffReadyResult(
                False,
                (
                    HandoffReadyFinding(
                        "no-handoff",
                        "",
                        f"no handoff plan or spec found for {source_type} {source_id6}",
                        rem,
                    ),
                ),
            )

        # Classify plans: active vs terminal
        terminal_segs = ("executed", "superseded", "not-executed")
        active_plans: List[Path] = []
        terminal_plans: List[Path] = []
        for p in plan_paths:
            if any(seg in p.parts for seg in terminal_segs):
                terminal_plans.append(p)
            else:
                active_plans.append(p)

        # Completed handoff check
        has_executed = any("executed" in p.parts for p in terminal_plans)
        if plan_paths and not active_plans and not spec_paths:
            if has_executed:
                return HandoffReadyResult(True, ())
            rem = (
                f"author an active plan with `- From-Backlog: {source_id6}`"
                if source_kind == "backlog"
                else f"author an active plan with `- From-Spec: {source_id6}`"
            )
            return HandoffReadyResult(
                False,
                (
                    HandoffReadyFinding(
                        "no-handoff",
                        "",
                        f"all handoff plans for {source_type} {source_id6} are terminal with none executed",
                        rem,
                    ),
                ),
            )

        findings: List[HandoffReadyFinding] = []

        # Active plans evaluation
        from agent_workflows import ipd_lint as _ipd_lint

        plan_state_map = (
            _meta_state_map(repo_root, "ipd", load_fields=True) if active_plans else {}
        )
        for p in active_plans:
            if not p.is_file():
                continue
            st_plan, _ = _meta_state_for_cached_path(
                p, plan_state_map, record_type="ipd"
            )
            if st_plan is None:
                continue
            plan_id6 = _meta_declared_id6(st_plan) or p.name
            plan_status = (
                _meta_single_token(st_plan.legacy_raw_status) or st_plan.status or ""
            )
            if plan_status not in _READY_PLAN_STATUSES:
                findings.append(
                    HandoffReadyFinding(
                        "plan-status-not-ready",
                        plan_id6,
                        f"plan {plan_id6} has status {plan_status!r} (must be to-review or later)",
                        f"bring the plan to `to-review` with `aw ipd set to-review {plan_id6}`",
                    )
                )
            else:
                lint_res = _ipd_lint.lint_file(
                    p, checkpoint="author", suppress_s408=True
                )
                if not lint_res.passing:
                    diag_summary = "; ".join(
                        f"{d.code} {d.message}" for d in lint_res.diagnostics
                    )
                    findings.append(
                        HandoffReadyFinding(
                            "plan-lint-failing",
                            plan_id6,
                            f"plan {plan_id6} fails author lint: {diag_summary}",
                            "fix the plan's named lint finding",
                        )
                    )

            raw_kind = (st_plan.fields or {}).get("plan_role")
            kind_tok = (
                str(raw_kind).strip().split()[0].strip("'\"").lower()
                if raw_kind and str(raw_kind).strip()
                else ""
            )
            if kind_tok == "orchestrator":
                from agent_workflows import orchestrator_readiness as _orch

                orch_res = _orch.review_readiness(repo_root, p, ask=False)
                if not orch_res.ready:
                    for f in orch_res.findings:
                        detail_str = (
                            f.detail
                            if not f.subject or f.detail.startswith(f.subject)
                            else f"{f.subject}: {f.detail}"
                        )
                        findings.append(
                            HandoffReadyFinding(
                                f.code,
                                plan_id6,
                                detail_str,
                                f.remedy,
                            )
                        )

        # Spec carriers evaluation
        spec_state_map = _meta_state_map(repo_root, "spec") if spec_paths else {}
        for sp in spec_paths:
            if not sp.is_file():
                continue
            st_sp, _ = _meta_state_for_cached_path(
                sp, spec_state_map, record_type="spec"
            )
            if st_sp is None:
                continue
            spec_id6 = _meta_declared_id6(st_sp) or sp.name
            spec_status = st_sp.status or ""
            if spec_status not in ("approved", "implementing", "implemented"):
                findings.append(
                    HandoffReadyFinding(
                        "spec-status-not-ready",
                        spec_id6,
                        f"spec {spec_id6} has status {spec_status!r} (must be approved, implementing, or implemented)",
                        f"bring the spec to `approved` with `aw specs set approved {spec_id6}`",
                    )
                )

        if findings:
            return HandoffReadyResult(False, tuple(findings))
        return HandoffReadyResult(True, ())


def render_handoff_ready_human(
    result: HandoffReadyResult, source_type: str, source_id6: str
) -> str:
    """Render a human-readable summary of handoff readiness."""
    if result.ready:
        return f"handoff for {source_type} {source_id6} is ready."
    lines = [f"handoff for {source_type} {source_id6} is not ready:"]
    for f in result.findings:
        subj = f" [{f.plan_id6}]" if f.plan_id6 else ""
        lines.append(f"  - [{f.code}]{subj} {f.detail}")
        if f.remedy:
            lines.append(f"    Remedy: {f.remedy}")
    return "\n".join(lines)


_GRADUATED_LINE_RE = _re.compile(
    r"^- (?P<date>\d{4}-\d{2}-\d{2}) (?:graduated\b|set\b.*?\bgraduated\b)",
    _re.IGNORECASE,
)


def _item_graduated_date(
    item_text: Optional[str] = None,
    *,
    repo_root: Optional[Path] = None,
    item_id6: Optional[str] = None,
) -> Optional[str]:
    """Derive the newest graduated date (compact YYYYMMDD) for a backlog item from its history.

    Reads events via `artifact_meta.history(item_id6)` when repository context is provided,
    and falls back to `artifact_meta.read_text` (`State.history_events`) when called directly on in-memory text.
    Returns compact YYYYMMDD, or None if no graduation record is found.
    """
    if repo_root is not None and item_id6 is not None:
        from agent_workflows import artifact_meta as _meta

        ctx = _meta_context_for_repo(repo_root)
        try:
            with _meta.ephemeral_if_uninitialized():
                events = _meta.history(item_id6, project_context=ctx)
        except Exception:
            events = []
        dates: List[str] = []
        create_dates: List[str] = []
        for ev in events:
            line = ev.get("line")
            if line is not None:
                m = _GRADUATED_LINE_RE.match(str(line))
                if m:
                    compact = m.group("date").replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        dates.append(compact[:8])
            elif (
                ev.get("op") == "transition"
                and str(ev.get("to") or "").strip().lower() == "graduated"
            ):
                day = ev.get("observed_day")
                if not day and ev.get("at"):
                    day = str(ev["at"])[:10]
                if day:
                    compact = str(day).replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        dates.append(compact[:8])
            elif (
                ev.get("op") == "create"
                and isinstance(ev.get("fields"), dict)
                and str(ev["fields"].get("status") or "").strip().lower() == "graduated"
            ):
                day = ev.get("observed_day")
                if not day and ev.get("at"):
                    day = str(ev["at"])[:10]
                if day:
                    compact = str(day).replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        create_dates.append(compact[:8])
        if dates:
            return max(dates)
        return max(create_dates) if create_dates else None

    if not item_text:
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(item_text, record_type="backlog")
    for ev in st.history_events:
        line = ev.get("line")
        if not isinstance(line, str):
            continue
        m = _GRADUATED_LINE_RE.match(line)
        if m:
            compact = m.group("date").replace("-", "").strip()
            return compact if len(compact) >= 8 else None
    return None


_IMPLEMENTING_LINE_RE = _re.compile(
    r"^- (?P<date>\d{4}-\d{2}-\d{2}) (?:implementing\b|set\b.*?\bimplementing\b)",
    _re.IGNORECASE,
)


def _spec_implementing_date(
    spec_text: Optional[str] = None,
    *,
    repo_root: Optional[Path] = None,
    spec_id6: Optional[str] = None,
) -> Optional[str]:
    """Derive the newest implementing transition date (compact YYYYMMDD) for a spec from its history.

    Reads events via `artifact_meta.history(spec_id6)` when repository context is provided,
    and falls back to `artifact_meta.read_text` (`State.history_events`) when called directly on in-memory text.
    Returns compact YYYYMMDD, or None if no implementing record is found.
    """
    if repo_root is not None and spec_id6 is not None:
        from agent_workflows import artifact_meta as _meta

        ctx = _meta_context_for_repo(repo_root)
        try:
            with _meta.ephemeral_if_uninitialized():
                events = _meta.history(spec_id6, project_context=ctx)
        except Exception:
            events = []
        dates: List[str] = []
        create_dates: List[str] = []
        for ev in events:
            line = ev.get("line")
            if line is not None:
                m = _IMPLEMENTING_LINE_RE.match(str(line))
                if m:
                    compact = m.group("date").replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        dates.append(compact[:8])
            elif (
                ev.get("op") == "transition"
                and str(ev.get("to") or "").strip().lower() == "implementing"
            ):
                day = ev.get("observed_day")
                if not day and ev.get("at"):
                    day = str(ev["at"])[:10]
                if day:
                    compact = str(day).replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        dates.append(compact[:8])
            elif (
                ev.get("op") == "create"
                and isinstance(ev.get("fields"), dict)
                and str(ev["fields"].get("status") or "").strip().lower()
                == "implementing"
            ):
                day = ev.get("observed_day")
                if not day and ev.get("at"):
                    day = str(ev["at"])[:10]
                if day:
                    compact = str(day).replace("-", "").strip()
                    if len(compact) >= 8 and compact[:8].isdigit():
                        create_dates.append(compact[:8])
        if dates:
            return max(dates)
        return max(create_dates) if create_dates else None

    if not spec_text:
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(spec_text, record_type="spec")
    for ev in st.history_events:
        line = ev.get("line")
        if not isinstance(line, str):
            continue
        m = _IMPLEMENTING_LINE_RE.match(line)
        if m:
            compact = m.group("date").replace("-", "").strip()
            return compact if len(compact) >= 8 else None
    return None


@_with_scan_once
def check_graduation_incomplete(
    repo_root: Path,
    record_type: str = "backlog",
    *,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Flag graduated backlog items or implementing specs whose handoff is not ready (61faj-cof29 E-04).

    Grandfathered by cutover 'graduation_ready': only artifacts whose transition date is on
    or after the cutover are evaluated. Older transitions are grandfathered.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import config as _cfg

    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    cutover = _cfg.resolve_cutover_date(repo_root, "graduation_ready", compact=True)
    if not cutover:
        return drift

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        if record_type == "backlog":
            state_map = _meta_state_map(repo_root, "backlog")
            candidates: List[Tuple[Path, str]] = []
            for p in _iter_type_files(
                repo_root,
                "backlog",
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    cached_st = state_map.get(p.resolve())
                except OSError:
                    cached_st = None
                if cached_st is not None:
                    st_obj: Optional[Any] = cached_st
                    raw_text: Optional[str] = None
                else:
                    st_obj, raw_text = _meta_state_for_cached_path(
                        p, state_map, record_type="backlog"
                    )
                if st_obj is None:
                    continue
                if st_obj.status == "graduated":
                    grad_date = (
                        _item_graduated_date(
                            repo_root=repo_root, item_id6=cached_st.id6
                        )
                        if cached_st is not None and cached_st.id6
                        else _item_graduated_date(raw_text)
                    )
                    if grad_date and grad_date >= cutover:
                        item_id6 = _meta_declared_id6(st_obj) or p.stem
                        candidates.append((p, item_id6))

            if not candidates:
                return drift

            carrier_idx = _from_backlog_carrier_index(repo_root)
            plan_setid_idx = build_plan_setid_index(repo_root)

            for p, item_id6 in candidates:
                res = evaluate_handoff_ready(
                    repo_root,
                    "backlog",
                    item_id6,
                    carrier_index=carrier_idx,
                    plan_setid_index=plan_setid_idx,
                )
                if not res.ready:
                    codes = ", ".join(f.code for f in res.findings)
                    details = "; ".join(f.detail for f in res.findings)
                    try:
                        rel_p = str(p.resolve().relative_to(repo_root.resolve()))
                    except ValueError:
                        rel_p = str(p)
                    drift.append(
                        _core.Drift(
                            rel_p,
                            "check.graduation-incomplete",
                            f"handoff for backlog {item_id6} is not ready: {details}",
                            observed=f"handoff not ready ({codes})",
                            required="all handed-off plans complete, >= to-review, lint at author, and orchestrators ready",
                            recovery=f"aw backlog set open {item_id6} and re-run graduation",
                            severity="error",
                            assurance=ASSURANCE_REPOSITORY,
                            determinism=DET_DETERMINISTIC,
                        )
                    )

        elif record_type == "specs":
            state_map = _meta_state_map(repo_root, "spec")
            candidates_spec: List[Tuple[Path, str]] = []
            for p in _iter_type_files(
                repo_root,
                "specs",
                include_untracked=include_untracked,
                include_retired=include_retired,
            ):
                try:
                    cached_st = state_map.get(p.resolve())
                except OSError:
                    cached_st = None
                if cached_st is not None:
                    st_obj = cached_st
                    raw_text = None
                else:
                    st_obj, raw_text = _meta_state_for_cached_path(
                        p, state_map, record_type="spec"
                    )
                if st_obj is None:
                    continue
                if st_obj.status == "implementing":
                    impl_date = (
                        _spec_implementing_date(
                            repo_root=repo_root, spec_id6=cached_st.id6
                        )
                        if cached_st is not None and cached_st.id6
                        else _spec_implementing_date(raw_text)
                    )
                    if impl_date and impl_date >= cutover:
                        spec_id6 = _meta_declared_id6(st_obj) or p.name
                        candidates_spec.append((p, spec_id6))

            if not candidates_spec:
                return drift

            plan_setid_idx = build_plan_setid_index(repo_root)
            for p, spec_id6 in candidates_spec:
                res = evaluate_handoff_ready(
                    repo_root,
                    "spec",
                    spec_id6,
                    plan_setid_index=plan_setid_idx,
                )
                if not res.ready:
                    codes = ", ".join(f.code for f in res.findings)
                    details = "; ".join(f.detail for f in res.findings)
                    try:
                        rel_p = str(p.resolve().relative_to(repo_root.resolve()))
                    except ValueError:
                        rel_p = str(p)
                    drift.append(
                        _core.Drift(
                            rel_p,
                            "check.graduation-incomplete",
                            f"handoff for spec {spec_id6} is not ready: {details}",
                            observed=f"handoff not ready ({codes})",
                            required="all handed-off plans complete, >= to-review, lint at author, and orchestrators ready",
                            recovery=f"aw specs set approved {rel_p} if legal, else fix plan",
                            severity="error",
                            assurance=ASSURANCE_REPOSITORY,
                            determinism=DET_DETERMINISTIC,
                        )
                    )

    return drift


@_with_scan_once
def check_release_gate_consistency(
    repo_root: Path,
    *,
    at_rest: bool = False,
    grandfathered: bool = False,
    staged_only: bool = False,
) -> List[_core.Drift]:
    """bklggrad 67tam-vom76 E-05: cross-tree consistency rules reusing `evaluate_blocking_close`.

    ERROR-severity (fold into the exit-blocking sweep):
      check.blocking-item-closed-without-gate - an already-`done` blocking item whose gate was not
        preserved/satisfied (the backstop for a hand-edit bypass of the setter gate).
      check.from-backlog-gate-mismatch - a LIVE `From-Backlog` plan or spec whose `Blocks-Release`
        differs from the backlog item's Blocks-Release (a broken handoff).

    INFO-severity advisory (opt-in grandfathered sweep, 90baz-kat76 E-03):
      check.blocking-close-grandfathered - an already-`done` blocking item closed before the cutover date
        (or undatable) whose gate was not preserved/satisfied (the grandfathered historical residue).

    RULE 2 IS NARROWED TO A LIVE CARRIER (nobugship 11cij-qiv81; maintainer ruling on parent `27zav-diy29`
    OQ-03, 2026-09-12). A carrier in a TERMINAL directory (`executed/`, `superseded/`,
    `not-executed/`) is SKIPPED. This is a restatement of the one-way obligation the rule already
    implements, not a new exemption, and the reasoning is the maintainer's: what this rule protects
    is a DROPPED HANDOFF, a plan being NON-blocking when it graduated from a BLOCKING item, so the
    gate silently vanishes between item and plan. A terminal carrier's work is DONE: it cannot drop a
    future obligation and there is no future release for it to gate, so flagging it demanded an edit
    `AGENTS.md` forbids ("Do NOT add commits to a plan already in `.aw/records/plans/executed/`") in
    order to assert a live claim on an artifact with no future. The rule was over-reaching.

    THE ASYMMETRY IS DELIBERATE AND IS THE OTHER HALF OF THE SAME RULING. A gated CARRIER under an
    UNGATED item is NOT a finding, because a plan can discover during execution that it gates a
    release for reasons its originating item never knew, and punishing it for being better informed
    than its own provenance would be wrong. Today that direction is additionally unreachable by
    construction (the `item_gate` map below is populated only for an item that HAS a gate), which is
    why `tests/test_bug_gate_check.py` (deleted in `19313eed`; live guard is
    `tests/test_release_gate_one_way_mismatch.py`) pinned the zero-finding direction explicitly: without
    that test a refactor could silently make the rule symmetric and nothing would notice.

    Terminal classification uses the shipped `is_retired` predicate rather than a fresh path test,
    per the ruling. `is_retired` is chosen over the narrower `_EXECUTED_SEGMENT` literal because the
    ruled rationale ("work is DONE, there is no future release to gate") holds identically for a
    `superseded/` or `not-executed/` carrier; `_EXECUTED_SEGMENT` is used by the neighbouring
    staged-path rule only because that rule reasons about a git path string with no file to read.

    The WARN-severity `check.orphaned-live-blocker` (a still-open blocking item already graduated to
    a blocking plan) is surfaced via `release_gate_warnings`/attention, NOT here (it must not set the
    exit code).
    """
    repo_root = Path(repo_root)
    base_ctx = _git_read_at_context(repo_root)
    repo_dir, rel_records = _staged_meta_layout(repo_root, base_ctx)
    owner_root = _resolve_owner_root_for_records_repo(repo_root, repo_dir, rel_records)
    drift: List[_core.Drift] = []

    # Rule 1: the hand-edit-bypass backstop. COMMIT-SCOPED (the check_status_untooled philosophy):
    # only a backlog item whose close-to-`done` is STAGED in THIS commit is examined, so historical
    # `done/` items closed before this guard existed are grandfathered (never retroactively flagged).
    # A staged done+blocking item with no legitimate gate is the fingerprint of a hand-edit that
    # bypassed the `aw backlog set done` gate. Fast no-op when nothing under backlog/ is staged.
    from agent_workflows import artifact_meta as _meta

    seen_blocking_locations: Set[str] = set()
    with _meta.ephemeral_if_uninitialized():
        for staged_path in _staged_backlog_done_items(repo_root):
            norm_staged = staged_path.strip().replace("\\", "/").removeprefix("./")
            ctx = (
                _git_read_at_context(repo_dir, rel_path=staged_path)
                if norm_staged.startswith(".agents/")
                else base_ctx
            )
            sid = _meta.resolve_id_at(staged_path, ":0:", project_context=ctx)
            if sid:
                sres = _meta.read_at(
                    sid, ":0:", project_context=ctx, path_hint=staged_path
                )
            else:
                sres = _meta.read_path_at(staged_path, ":0:", project_context=ctx)
            if sres.kind == "corrupt":
                seen_blocking_locations.add(staged_path)
                drift.append(
                    _core.Drift(
                        staged_path,
                        "check.blocking-item-closed-without-gate",
                        (
                            "staged backlog record is unparseable/corrupt "
                            f"({sres.error or 'invalid record'}); cannot verify release gate"
                        ),
                    )
                )
                continue
            if sres.kind != "ok" or sres.state is None:
                continue
            st = sres.state
            if not _meta_single_token((st.fields or {}).get("blocks_release")):
                continue
            if st.status != "done":
                continue
            verdict = evaluate_blocking_close(
                owner_root, repo_dir / staged_path, "done", item_state=st
            )
            if not verdict.legitimate and verdict.severity == "error":
                seen_blocking_locations.add(staged_path)
                drift.append(
                    _core.Drift(
                        staged_path,
                        "check.blocking-item-closed-without-gate",
                        (
                            "a done backlog item staged in this commit still carries Blocks-Release with "
                            "no handoff (From-Backlog plan), resolvable evidence, or de-gate; close it "
                            "via `aw backlog set done` (which enforces the gate) rather than by hand"
                        ),
                    )
                )

    if staged_only:
        return drift

    # Rule 1 at-rest arm (gateatrest 69cey-kep21 E-03) and grandfathered advisory arm (90baz-kat76 E-03):
    # judges committed done backlog items on disk against the stamped cutover date, deduplicating
    # against the staged arm and each other by location.
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import backlog as _backlog

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        backlog_states = _meta_records_with_fields(
            owner_root,
            "backlog",
            suffix=".md",
            parent_dirs=frozenset(_backlog.STATUS_DIRS),
        )
        if at_rest or grandfathered:
            from agent_workflows import config as _config

            cutover = _config.resolve_cutover_date(
                owner_root, "release_gate_at_rest", compact=True
            )

            owner_root_resolved = owner_root.resolve()
            repo_dir_resolved = repo_dir.resolve()
            at_rest_candidates: List[Tuple[Path, str, Any]] = []
            grandfathered_candidates: List[Tuple[Path, str, Any, Optional[str]]] = []
            for item_p, st in backlog_states:
                item_p_res = item_p.resolve()
                try:
                    rel_path = str(item_p_res.relative_to(owner_root_resolved)).replace(
                        "\\", "/"
                    )
                except ValueError:
                    try:
                        rel_path = str(
                            item_p_res.relative_to(repo_dir_resolved)
                        ).replace("\\", "/")
                    except ValueError:
                        rel_path = str(item_p).replace("\\", "/")
                if rel_path in seen_blocking_locations:
                    continue
                if st.status != "done":
                    continue
                if not _meta_single_token((st.fields or {}).get("blocks_release")):
                    continue
                cdate = _item_close_date(repo_root=owner_root, item_id6=st.id6)
                if (
                    at_rest
                    and cutover is not None
                    and cdate is not None
                    and cdate >= cutover
                ):
                    at_rest_candidates.append((item_p, rel_path, st))
                elif grandfathered:
                    # The grandfathered arm is the complement:
                    # When cutover is None: every done+gated item is grandfathered/exempt from at_rest
                    # When cutover is not None: items with cdate is None or cdate < cutover
                    if cutover is None or cdate is None or cdate < cutover:
                        grandfathered_candidates.append((item_p, rel_path, st, cdate))

            if at_rest_candidates or grandfathered_candidates:
                shared_carrier_idx = _from_backlog_carrier_index(owner_root)
                release_cache_gf: Dict[str, Optional[Path]] = {}

                if at_rest_candidates:
                    for item_p, rel_path, st in at_rest_candidates:
                        verdict = evaluate_blocking_close(
                            owner_root,
                            item_p,
                            "done",
                            item_state=st,
                            carrier_index=shared_carrier_idx,
                        )
                        if not verdict.legitimate and verdict.severity == "error":
                            seen_blocking_locations.add(rel_path)
                            drift.append(
                                _core.Drift(
                                    rel_path,
                                    "check.blocking-item-closed-without-gate",
                                    (
                                        "a done backlog item still carries Blocks-Release with no handoff "
                                        "(From-Backlog plan), resolvable evidence, or de-gate; close it via "
                                        "`aw backlog set done` (which enforces the gate) rather than by hand"
                                    ),
                                )
                            )

                if grandfathered_candidates:
                    for item_p, rel_path, st, cdate in grandfathered_candidates:
                        if rel_path in seen_blocking_locations:
                            continue
                        verdict = evaluate_blocking_close(
                            owner_root,
                            item_p,
                            "done",
                            item_state=st,
                            carrier_index=shared_carrier_idx,
                        )
                        if not verdict.legitimate and verdict.severity == "error":
                            seen_blocking_locations.add(rel_path)
                            item_id = _meta_declared_id6(st)
                            blocks_rel = (
                                _meta_single_token(
                                    (st.fields or {}).get("blocks_release")
                                )
                                or ""
                            )
                            carrier_items = (
                                shared_carrier_idx.get(item_id, []) if item_id else []
                            )
                            same_gate_carriers = [
                                p
                                for p, c_br in carrier_items
                                if _same_release(
                                    owner_root, c_br, blocks_rel, cache=release_cache_gf
                                )
                            ]
                            if cutover is not None:
                                boundary_desc = (
                                    f"closed on {cdate} before cutover {cutover}"
                                    if cdate
                                    else f"undatable close predating cutover {cutover}"
                                )
                            else:
                                boundary_desc = "no cutover configured"

                            if same_gate_carriers:
                                if all(
                                    _carrier_is_executed(p) for p in same_gate_carriers
                                ):
                                    cohort_desc = "same-gate carrier(s) executed but a sibling carrier is not"
                                else:
                                    cohort_desc = "same-gate carrier(s) present but not all executed"
                            else:
                                cohort_desc = "no same-gate carrier"

                            detail = (
                                f"grandfathered: done backlog item carries Blocks-Release {blocks_rel!r} "
                                f"({boundary_desc}; cohort: {cohort_desc})"
                            )
                            drift.append(
                                _core.Drift(
                                    rel_path,
                                    "check.blocking-close-grandfathered",
                                    detail,
                                    severity="info",
                                )
                            )

        # Rule 2: From-Backlog plan whose Blocks-Release differs from the backlog item's.
        item_gate: Dict[str, Tuple[str, str]] = {}  # id6 -> (blocks_release, item_path)
        for f, st in backlog_states:
            item_id = _meta_declared_id6(st)
            gate = _meta_single_token((st.fields or {}).get("blocks_release"))
            if item_id and gate:
                item_gate[item_id] = (gate, str(f))
        # bklgrad Order 01 (34fux-siv85) E-07: scan PLANS AND SPECS. A spec is now an accepted HANDOFF gate
        # carrier (E-06), so the consistency rule must cover it too or the checker and the setter diverge:
        # a spec could carry a mismatched gate, be accepted as a carrier by nothing, and never be flagged.
        #
        # nobugship 11cij-qiv81 E-01: the walk itself now comes from the shared `_from_backlog_carrier_index`
        # so this rule and `check_live_bug_gate` have ONE definition of a carrier between them.
        release_cache: Dict[str, Optional[Path]] = {}
        for target_id6, carriers in _from_backlog_carrier_index(owner_root).items():
            if target_id6 not in item_gate:
                continue  # dangling From-Backlog is check.from-backlog-dangling's job (70jiq-dep36)
            item_br, _item_path = item_gate[target_id6]
            for p, carrier_br in carriers:
                # nobugship 11cij-qiv81: SKIP A TERMINAL CARRIER (parent 27zav-diy29 OQ-03 ruling). See the
                # docstring: a finished plan's gate is history, not a live claim, and it cannot drop a
                # future obligation.
                if is_retired(p):
                    continue
                if not _same_release(
                    owner_root, carrier_br, item_br, cache=release_cache
                ):
                    kind = "spec" if str(p).endswith(".spec.md") else "plan"
                    drift.append(
                        _core.Drift(
                            str(p),
                            "check.from-backlog-gate-mismatch",
                            (
                                f"From-Backlog {kind}'s Blocks-Release {carrier_br!r} does not match "
                                f"backlog item {target_id6}'s Blocks-Release {item_br!r}"
                            ),
                        )
                    )
    return drift


_LIVE_BUG_GATE_RULE = "check.live-bug-ungated"


@_with_scan_once
def check_live_bug_gate(repo_root: Path) -> List[_core.Drift]:
    """A LIVE backlog item in the gating work-kind set carrying NO `- Blocks-Release:`.

    THE RULE THIS ENFORCES IS WRITTEN DOWN, and this docstring deliberately POINTS AT that text
    rather than restating the policy, so the two cannot drift: `AGENTS.md`, section "Every live bug
    gates the next release" (written by sibling plan `18qov-pac72`). In short: we do not ship known bugs,
    so a `bug` MUST carry a release gate while it is LIVE.

    LIVE means `open`, `blocked` or `graduated`, which is the same live set `aw attention` uses. The
    two exclusions are deliberate rather than convenient:
      * `done` is NEVER flagged. A closed bug shipped or did not, and asserting a gate on it now
        would rewrite history. (Its own sibling rule `check.blocking-item-closed-without-gate`
        already governs the close direction.)
      * `parked` is NEVER flagged. A parked maybe is uncommitted work the attention view hides, so
        gating a release on one asserts an obligation nobody has taken on. This matches
        `backlog._GATE_DEFAULT_SKIP_STATUSES` exactly, so the creation default and this check agree.

    A GRADUATED ITEM WHOSE CARRIER HOLDS THE GATE IS SATISFIED, NOT FLAGGED, and this is the
    substantive design choice. `AGENTS.md` already defines a legitimate HANDOFF as a plan or spec
    carrying `- From-Backlog: <item>` plus the same `- Blocks-Release:`, and uses exactly that to let
    a gated item close without dropping its gate. The OPEN direction of the same invariant must
    recognise the same handoff or a correctly-handed-off bug would be flagged forever and the rule
    would train people to ignore it. The carrier lookup comes from the shared
    `_from_backlog_carrier_index`, so "what counts as a carrier" has one owner (and a SPEC is an
    equally valid carrier, per `find_from_backlog_artifacts`).

    THE EXEMPTION APPLIES TO ANY LIVE STATUS, NOT ONLY `graduated`. The discriminator is whether a
    handoff carrier holds a gate, not the item's own status: measured on this repository, two `open`
    items also have carriers, so keying the exemption on `graduated` would treat identical evidence
    differently depending on a status the handoff does not depend on.

    WHY THIS DOES NOT COMPOSE WITH `evaluate_blocking_close`, which is the obvious-looking reuse and
    is impossible: that predicate answers the CLOSE direction only, and every one of its branches
    keys on `blocks_release` being PRESENT. Driven on an ungated live bug it returns
    `CloseVerdict(legitimate=True, severity='ok', ...)` - for `target_status='done'` with reason
    'no release gate to preserve' and path 'DE-GATED', and for any other target 'unchecked
    transition'. An ABSENT gate is outside its domain by construction, so wrapping it would either
    report nothing or require rewriting a predicate three other surfaces depend on.

    DIVISION OF LABOUR WITH THE REST OF THE I-07 FAMILY, so no reader mistakes this for a duplicate:
    this rule catches an ABSENT gate; `check.blocks-release-dangling` catches an UNRESOLVABLE one;
    `check.from-backlog-gate-mismatch` catches a carrier CONTRADICTING its item; and
    `check.from-backlog-dangling` catches a carrier pointing at nothing. A valid typed exemption
    (`- Release-Exempt-Kind:` and `- Release-Exempt-Ref:`) satisfies this rule, while a malformed
    pair is flagged by `backlog.release-exempt-*`.

    HONEST LIMIT: the rule keys on `- Work-Kind:`, which is an AUTHOR'S CLASSIFICATION. A genuine
    defect filed as `chore` or `followup` is invisible to it, and that leak is real and measured
    (backlog `91vav-nak67` was filed `chore` and reclassified `bug` by the maintainer). This is a strict
    improvement over nothing; it is NOT a completeness claim.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import attention_contract as _A
    from agent_workflows import backlog as _backlog
    from agent_workflows import config as _config

    repo_root = Path(repo_root)
    live = _backlog.STATUSES - _backlog._GATE_DEFAULT_SKIP_STATUSES
    gating_kinds = _config.release_gate_work_kinds(repo_root)
    drift: List[_core.Drift] = []
    carrier_index: Optional[Dict[str, List[Tuple[Path, Optional[str]]]]] = None

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f, st in _meta_records_with_fields(
            repo_root,
            "backlog",
            suffix=".md",
            parent_dirs=frozenset(_backlog.STATUS_DIRS),
        ):
            fields = st.fields or {}
            item_kind = _meta_single_token(fields.get("work_kind"))
            if item_kind not in gating_kinds:
                continue
            item_status = st.status or ""
            if item_status not in live:
                continue
            if _meta_single_token(fields.get("blocks_release")):
                continue
            exempt_kind = _meta_single_token(fields.get("release_exempt_kind"))
            raw_exempt_ref = fields.get("release_exempt_ref")
            exempt_ref = str(raw_exempt_ref).strip() or None if raw_exempt_ref else None
            if (
                exempt_kind
                and exempt_ref
                and exempt_kind in _A.GATE_KINDS
                and _A.validate_gate_ref(exempt_kind, exempt_ref)
            ):
                continue
            # Only now is the carrier index needed, so a clean tree never pays for the walk.
            if carrier_index is None:
                carrier_index = _from_backlog_carrier_index(repo_root)
            item_id = _meta_declared_id6(st)
            if item_id and any(
                carrier_br for _p, carrier_br in carrier_index.get(item_id, ())
            ):
                continue  # HANDOFF: a From-Backlog carrier holds the gate (AGENTS.md)
            selector = item_id or f.name
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(f),
                        _LIVE_BUG_GATE_RULE,
                        (
                            f"a LIVE (status {item_status!r}) Work-Kind: {item_kind} item carries no "
                            f"- Blocks-Release:; we do not ship known bugs, so every live {item_kind} item must "
                            "gate a release (AGENTS.md, 'Every live bug gates the next release')"
                        ),
                    ),
                    observed=f"Work-Kind: {item_kind}, Status: {item_status}, no Blocks-Release",
                    required="- Blocks-Release: <release id6 or 'next'>, or a From-Backlog carrier "
                    "holding the gate",
                    recovery=(
                        f"aw backlog set {item_status} {selector} --blocks-release next"
                        "  (or hand the gate to the plan/spec that graduated it, or file an explicit "
                        "exemption with - Release-Exempt-Kind: and - Release-Exempt-Ref: if this bug genuinely does not gate the release)"
                    ),
                )
            )
    return drift


_LIVE_PLAN_BUG_GATE_RULE = "check.live-plan-bug-ungated"


@_with_scan_once
def check_live_plan_bug_gate(repo_root: Path) -> List[_core.Drift]:
    """A pending plan in the gating work-kind set carrying NO `- Blocks-Release:`.

    Plan-side twin of :func:`check_live_bug_gate` (spec ``96kuv-bif43`` Section 6.2 and ``R-11``).
    Covers every plan under ``.aw/records/plans/pending/``, not only ``pipeline: quick``, because
    ``aw ipd scaffold`` without ``--from-backlog`` opens the same release-gate loophole. Plans in
    ``executed/``, ``superseded/``, ``not-executed/``, ``reusable/``, or any non-``pending/``
    directory are never flagged, matching :func:`check_live_bug_gate`'s exclusion of ``done`` and
    ``parked``.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import attention_contract as _A
    from agent_workflows import config as _config

    repo_root = Path(repo_root)
    gating_kinds = _config.release_gate_work_kinds(repo_root)
    if not gating_kinds:
        return []
    drift: List[_core.Drift] = []

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for f, st in _meta_records_with_fields(
            repo_root,
            "ipd",
            suffix=".md",
            parent_dirs=frozenset(("pending",)),
        ):
            fields = st.fields or {}
            plan_kind = _meta_single_token(fields.get("work_kind"))
            if plan_kind not in gating_kinds:
                continue
            if _meta_single_token(fields.get("blocks_release")):
                continue
            exempt_kind = _meta_single_token(fields.get("release_exempt_kind"))
            raw_exempt_ref = fields.get("release_exempt_ref")
            exempt_ref = str(raw_exempt_ref).strip() or None if raw_exempt_ref else None
            if (
                exempt_kind
                and exempt_ref
                and exempt_kind in _A.GATE_KINDS
                and _A.validate_gate_ref(exempt_kind, exempt_ref)
            ):
                continue
            plan_id = _meta_declared_id6(st)
            selector = plan_id or f.name
            plan_status = (st.status or "").strip() or "draft"
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(f),
                        _LIVE_PLAN_BUG_GATE_RULE,
                        (
                            f"a pending (status {plan_status!r}) Work-Kind: {plan_kind} plan carries no "
                            f"- Blocks-Release:; we do not ship known bugs, so every pending {plan_kind} plan must "
                            "gate a release (spec 96kuv-bif43 R-11; AGENTS.md, 'Every live bug gates the next release')"
                        ),
                    ),
                    observed=f"Work-Kind: {plan_kind}, Status: {plan_status}, no Blocks-Release",
                    required="- Blocks-Release: <release id6 or 'next'>",
                    recovery=f"aw ipd set {plan_status} {selector} --blocks-release next",
                )
            )
    return drift


_SUPERSEDED_PLAN_GATE_DROPPED_RULE = "check.superseded-plan-release-gate-dropped"


def _plan_retirement_date(repo_root: Path, item_id6: str) -> Optional[str]:
    """Derive the newest supersession date (compact YYYYMMDD) for a plan from its metadata log.

    Inspects `artifact_meta.history(item_id6)` for `transition` events with `to == "superseded"`
    (or `create` events with `fields.status == "superseded"` when no transition exists, matching
    `_spec_implementing_date`), falling back to `_item_close_date` for migrated checkpoint-only logs.
    """
    from agent_workflows import artifact_meta as _meta

    ctx = _meta_context_for_repo(repo_root)
    try:
        with _meta.ephemeral_if_uninitialized():
            events = _meta.history(item_id6, project_context=ctx)
    except Exception:
        events = []

    transition_dates: List[str] = []
    create_dates: List[str] = []
    for ev in events:
        op = ev.get("op")
        if (
            op == "transition"
            and str(ev.get("to") or "").strip().lower() == "superseded"
        ):
            day = ev.get("observed_day")
            if not day and ev.get("at"):
                day = str(ev["at"])[:10]
            if day:
                compact = str(day).replace("-", "").strip()
                if len(compact) >= 8 and compact[:8].isdigit():
                    transition_dates.append(compact[:8])
        elif (
            op == "create"
            and isinstance(ev.get("fields"), dict)
            and str(ev["fields"].get("status") or "").strip().lower() == "superseded"
        ):
            day = ev.get("observed_day")
            if not day and ev.get("at"):
                day = str(ev["at"])[:10]
            if day:
                compact = str(day).replace("-", "").strip()
                if len(compact) >= 8 and compact[:8].isdigit():
                    create_dates.append(compact[:8])
    if transition_dates:
        return max(transition_dates)
    if create_dates:
        return max(create_dates)
    return _item_close_date(repo_root=repo_root, item_id6=item_id6)


@_with_scan_once
def check_retired_plan_release_gates(repo_root: Path) -> List[_core.Drift]:
    """Flag post-cutover gate-only superseded plans whose release gate has no live/executed successor.

    retorphan `99xak-miq88` E-03 (backlog `93cak-vah64`): when a plan carrying `blocks_release`
    without `from_backlog` is superseded on or after `cutovers.retired_plan_gate`, verifies via
    BFS over `supersedes` and `split_from` links that at least one reachable live or executed
    successor carries the matching release gate. Fail-open when `retired_plan_gate` is unstamped.
    """
    from collections import deque

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import config as _config

    repo_root = Path(repo_root)
    cutover = _config.resolve_cutover_date(repo_root, "retired_plan_gate", compact=True)
    if cutover is None:
        return []

    def _extract_parent_ids(raw: Any) -> List[str]:
        if raw is None:
            return []
        raw_items: List[str] = []
        if isinstance(raw, str):
            raw_items = raw.split(",")
        elif isinstance(raw, (list, tuple)):
            for elem in raw:
                if isinstance(elem, str):
                    raw_items.extend(elem.split(","))
        out: List[str] = []
        for seg in raw_items:
            cleaned = seg.strip().strip("\"'").strip()
            if not cleaned or cleaned == "-":
                continue
            norm = _core.normalize_artifact_id_lookup(cleaned) or cleaned
            if norm:
                out.append(norm)
        return out

    drift: List[_core.Drift] = []
    release_cache: Dict[str, Optional[Path]] = {}
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        all_ipds = _meta_records_with_fields(repo_root, "ipd")
        # Map parent_id -> [(succ_id6, succ_status, succ_blocks_release), ...]
        successors: Dict[str, List[Tuple[str, str, Optional[str]]]] = {}
        for _p, st in all_ipds:
            succ_id6 = _meta_declared_id6(st)
            if not succ_id6:
                continue
            fields = getattr(st, "fields", None) or {}
            succ_status = (getattr(st, "status", None) or "").strip().lower()
            raw_succ_br = _meta_single_token(fields.get("blocks_release"))
            succ_br = None if (not raw_succ_br or raw_succ_br == "-") else raw_succ_br
            parent_ids: Set[str] = set()
            for field_name in ("supersedes", "split_from"):
                parent_ids.update(_extract_parent_ids(fields.get(field_name)))
            for pid in parent_ids:
                successors.setdefault(pid, []).append((succ_id6, succ_status, succ_br))

        for p, st in sorted(all_ipds, key=lambda pair: str(pair[0])):
            plan_status = (getattr(st, "status", None) or "").strip().lower()
            if plan_status != "superseded":
                continue
            fields = getattr(st, "fields", None) or {}
            orig_br = _meta_single_token(fields.get("blocks_release"))
            if not orig_br or orig_br == "-":
                continue
            if _meta_from_backlog_ids(st):
                continue
            orig_id6 = _meta_declared_id6(st)
            if not orig_id6:
                continue
            ret_date = _plan_retirement_date(repo_root, orig_id6)
            if ret_date is None or ret_date < cutover:
                continue

            visited: Set[str] = {orig_id6}
            queue: deque[str] = deque([orig_id6])
            preserved = False
            while queue and not preserved:
                cur_id = queue.popleft()
                for succ_id6, succ_status, succ_br in successors.get(cur_id, ()):
                    if succ_id6 in visited:
                        continue
                    visited.add(succ_id6)
                    if succ_status not in (
                        "superseded",
                        "not-executed",
                    ) and _same_release(
                        repo_root, succ_br, orig_br, cache=release_cache
                    ):
                        preserved = True
                        break
                    queue.append(succ_id6)

            if not preserved:
                try:
                    rel_path = p.resolve().relative_to(repo_root.resolve()).as_posix()
                except (ValueError, OSError):
                    rel_path = str(p)
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            rel_path,
                            _SUPERSEDED_PLAN_GATE_DROPPED_RULE,
                            (
                                f"superseded plan {orig_id6} ({rel_path}) carried "
                                f"Blocks-Release: {orig_br} without From-Backlog, and no "
                                f"live or executed successor preserves release gate '{orig_br}'"
                            ),
                        ),
                        observed=(
                            f"plan {orig_id6} is superseded with Blocks-Release: {orig_br} "
                            "and no reachable live or executed successor via supersedes or "
                            "split_from carries the matching release gate"
                        ),
                        required=(
                            f"a live or executed successor linked via supersedes or split_from "
                            f"carrying Blocks-Release: {orig_br}, or explicit de-gating of "
                            f"{orig_id6}"
                        ),
                        recovery=(
                            f"aw ipd set <status> <replacement-id6> --supersedes {orig_id6} "
                            f"--blocks-release {orig_br}  (or explicitly de-gate with: "
                            f'aw ipd set superseded {orig_id6} --blocks-release - -m "<reason>")'
                        ),
                    )
                )
    return drift


RELEASE_GATE_RULES = (
    "check.live-bug-ungated",
    "check.live-plan-bug-ungated",
    "check.blocking-item-closed-without-gate",
    "check.blocking-close-grandfathered",
    "check.from-backlog-gate-mismatch",
    "check.blocks-release-dangling",
    "check.release-sentinel-absent",
    "check.release-sentinel-ambiguous",
    "check.from-backlog-dangling",
    "check.from-backlog-malformed",
    "check.superseded-plan-release-gate-dropped",
)


@_with_scan_once
def check_release_gates(
    repo_root: Path,
    *,
    grandfathered: bool = False,
) -> List[_core.Drift]:
    """Validate the release-gate rule family across the repository (IPD 18xov-wep65).

    This exposes the complete release-gate rule family as a distinct named target outside the full
    sweep, calling the shared predicates rather than diverging.

    Composed rules:
      * check.blocks-release-dangling (releases.check_blocks_release)
      * check.release-sentinel-absent (releases.check_blocks_release)
      * check.release-sentinel-ambiguous (releases.check_blocks_release)
      * check.from-backlog-dangling (releases.check_from_backlog)
      * check.from-backlog-malformed (releases.check_from_backlog)
      * check.blocking-item-closed-without-gate (check_release_gate_consistency)
      * check.blocking-close-grandfathered (check_release_gate_consistency)
      * check.from-backlog-gate-mismatch (check_release_gate_consistency)
      * check.live-bug-ungated (check_live_bug_gate)
      * check.live-plan-bug-ungated (check_live_plan_bug_gate)
      * check.superseded-plan-release-gate-dropped (check_retired_plan_release_gates)
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    from agent_workflows import releases as _releases
    from agent_workflows.migrations.chain import MetadataSchemaError

    try:
        drift.extend(_releases.check_blocks_release(repo_root))
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    try:
        drift.extend(_releases.check_from_backlog(repo_root))
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    try:
        drift.extend(
            check_release_gate_consistency(
                repo_root, at_rest=True, grandfathered=grandfathered
            )
        )
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    try:
        drift.extend(check_live_bug_gate(repo_root))
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    try:
        drift.extend(check_live_plan_bug_gate(repo_root))
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    try:
        drift.extend(check_retired_plan_release_gates(repo_root))
    except MetadataSchemaError:
        raise
    except Exception:
        pass
    return drift


def release_gate_warnings(
    repo_root: Path,
    *,
    item_ids: Optional[Collection[str]] = None,
) -> List[_core.Drift]:
    """bklggrad 67tam-vom76 E-06: WARN-severity release-gate findings for the attention human view. These
    NEVER set an exit code (returned separately from the exit-blocking `check_release_gate_consistency`).

      check.orphaned-live-blocker - a still-`open` blocking backlog item that has ALREADY been
        graduated to a blocking plan (a From-Backlog plan with the same Blocks-Release); it should
        probably be closed `done` via the handoff path.

    When ``item_ids`` is given, scopes the indexed SQLite backlog and ``from_backlog`` carrier
    queries to those candidate backlog ``id6`` tokens (short-circuiting to ``[]`` when empty).
    """
    norm_ids = _normalize_id6_filter(item_ids)
    if norm_ids is not None and not norm_ids:
        return []

    repo_root = Path(repo_root)
    from agent_workflows import artifact_meta as _meta

    warnings: List[_core.Drift] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        open_items: List[Tuple[Path, str, str]] = []
        for f, st in _meta_records_with_fields(
            repo_root,
            "backlog",
            suffix=".md",
            parent_dirs=frozenset({"open"}),
            id6s=norm_ids,
            has_release_gate=True,
        ):
            if f.parent.name != "open":
                continue
            item_gate = _meta_single_token((st.fields or {}).get("blocks_release"))
            _id6 = _meta_declared_id6(st)
            if not item_gate or not _id6:
                continue
            if norm_ids is not None and _id6 not in norm_ids:
                continue
            open_items.append((f, _id6, item_gate))

        if not open_items:
            return []

        open_ids = frozenset(item_id for _, item_id, _ in open_items)
        carrier_records = _from_backlog_carrier_records(
            repo_root,
            backlog_ids=open_ids,
            meta_types=(("ipd", ".ipd.md"),),
        )

        plan_gates_by_backlog: Dict[str, Dict[str, bool]] = {}
        all_plans_executed_by_backlog: Dict[str, bool] = {}
        for backlog_id, entries in carrier_records.items():
            gates_map = plan_gates_by_backlog.setdefault(backlog_id, {})
            for _p, st in entries:
                gate = _meta_single_token((st.fields or {}).get("blocks_release")) or ""
                is_exec = _carrier_state_is_executed(_p, st)
                gates_map[gate] = gates_map.get(gate, True) and is_exec
                all_plans_executed_by_backlog[backlog_id] = (
                    all_plans_executed_by_backlog.get(backlog_id, True) and is_exec
                )

        for f, _id6, item_gate in open_items:
            gates_map = plan_gates_by_backlog.get(_id6)
            all_plans_exec = all_plans_executed_by_backlog.get(_id6, False)
            if gates_map is not None and item_gate in gates_map:
                if gates_map[item_gate] and all_plans_exec:
                    # Executed carrier: remedy advises closing done with the corrected --status spelling (F-9)
                    warnings.append(
                        _core.Drift(
                            str(f),
                            "check.orphaned-live-blocker",
                            (
                                "an open release-blocking item is already graduated to a From-Backlog "
                                "plan; close it `done` (the gate is preserved via handoff).\n"
                                f"    Fix: aw backlog set {_id6} --status done"
                            ),
                        )
                    )
                else:
                    # Pending carrier: remedy advises graduating the item until the carrier executes
                    warnings.append(
                        _core.Drift(
                            str(f),
                            "check.orphaned-live-blocker",
                            (
                                "an open release-blocking item is graduated to a pending From-Backlog "
                                "plan; keep it `graduated` until the plan executes.\n"
                                f"    Fix: aw backlog set {_id6} --status graduated"
                            ),
                        )
                    )
    return warnings


def graduated_closable_warnings(
    repo_root: Path,
    *,
    item_ids: Optional[Collection[str]] = None,
) -> List[_core.Drift]:
    """72tew-sox53 E-03: advisory findings for the attention human view.

    Surfaces graduated backlog items whose From-Backlog carriers are ALL terminal
    (plans executed, specs implemented), advising to close the item done with an
    in-tree terminal carrier cited as --evidence.

    When ``item_ids`` is given, scopes the indexed SQLite backlog and ``from_backlog`` carrier
    queries to those candidate backlog ``id6`` tokens (short-circuiting to ``[]`` when empty).
    """
    norm_ids = _normalize_id6_filter(item_ids)
    if norm_ids is not None and not norm_ids:
        return []

    repo_root = Path(repo_root)
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import backlog as _backlog

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        ctx = _meta_context_for_repo(repo_root)
        records_root = Path(ctx.logical_roots["records"])
        graduated_items: List[Tuple[Path, str]] = []

        if (records_root / "meta").is_dir():
            for item_path, st_obj in _meta_records_with_fields(
                repo_root,
                "backlog",
                suffix=".md",
                status="graduated",
                id6s=norm_ids,
            ):
                if st_obj is None or st_obj.status != "graduated":
                    continue
                item_id6 = _meta_declared_id6(st_obj)
                if not item_id6:
                    continue
                if norm_ids is not None and item_id6 not in norm_ids:
                    continue
                graduated_items.append((item_path, item_id6))
        else:
            state_map = _meta_state_map(repo_root, "backlog")
            for item_path in _backlog._iter_items(repo_root):
                try:
                    st_obj, _ = _meta_state_for_cached_path(
                        item_path, state_map, record_type="backlog"
                    )
                    if st_obj is None or st_obj.status != "graduated":
                        continue
                    item_id6 = _meta_declared_id6(st_obj)
                    if not item_id6:
                        continue
                    if norm_ids is not None and item_id6 not in norm_ids:
                        continue
                    graduated_items.append((item_path, item_id6))
                except Exception:
                    continue

        if not graduated_items:
            return []

        graduated_ids = frozenset(item_id for _, item_id in graduated_items)
        carrier_records = _from_backlog_carrier_records(
            repo_root, backlog_ids=graduated_ids
        )
        if not carrier_records:
            return []

        warnings: List[_core.Drift] = []

        for item_path, item_id6 in graduated_items:
            try:
                carrier_entries = carrier_records.get(item_id6)
                if not carrier_entries:
                    continue
                if not all(
                    _carrier_state_is_executed(p, carrier_st)
                    for p, carrier_st in carrier_entries
                ):
                    continue

                carrier_paths = [p for p, _ in carrier_entries]
                plans = [p for p in carrier_paths if p.name.endswith(".ipd.md")]
                specs = [p for p in carrier_paths if p.name.endswith(".spec.md")]
                other = [
                    p
                    for p in carrier_paths
                    if not p.name.endswith(".ipd.md")
                    and not p.name.endswith(".spec.md")
                ]
                first_carrier = (plans + specs + other)[0]

                rel_carrier = _core.repo_relative_posix(first_carrier, repo_root)

                detail = (
                    "a graduated item's carriers are all terminal (plans executed, specs implemented); close it done.\n"
                    f"    Fix: aw backlog set {item_id6} --status done --evidence {rel_carrier}"
                )
                warnings.append(
                    _core.Drift(
                        str(item_path),
                        "check.graduated-item-closable",
                        detail,
                    )
                )
            except Exception:
                continue

        return warnings


# ======================================================================================
# ipddeps Order 75zec-yag10 (spec 76hik-sih74 2.9-2.11): the ONE shared cross-IPD dependency evaluator.
#
# Parses each `Item-Dependencies` statement once (child 01's `parse_item_dependencies`), resolves
# every typed id6 edge once against a repo identity index, builds ONE directed IPD->IPD graph,
# detects cycles, and emits the `check.ipd-dependency-*` rule family with phase/grandfather severity.
# Consumed by `aw check` (the plans-type content path) AND phased `aw ipd lint` AND (child 03) the
# hook - never duplicated. `aw check` uses phase="check" (post-cutover mandatoriness applies by the
# plan's own Date vs the cutover date; pre-cutover plans are grandfathered/advisory, so the current
# corpus is never mass-failed).
# ======================================================================================


# Phases where a missing/unresolved/malformed/dangling/cyclic statement is BLOCKING (error). At the
# always-on `check`/`author` phase, a pre-cutover plan's missing statement is only an advisory
# (grandfathered) and an `unresolved` scaffold sentinel is advisory; later phases block.
_DEP_BLOCKING_PHASES = frozenset(
    ("review-finalize", "review-readiness", "pre-execution", "pre-transition")
)


class _DepIndex(NamedTuple):
    # id6 -> list of (record_type, status, path_str) owners (len>1 => ambiguous).
    owners: Dict[str, List[Tuple[str, Optional[str], str]]]
    # set_id -> list of (id6, status, path_str) plan members (optional default for 1-arg callers).
    sets: Optional[Dict[str, List[Tuple[str, Optional[str], str]]]] = None


# Bound cross-project cycle graph traversal so pathological multi-repo links terminate cleanly.
_MAX_FEDERATED_CYCLE_PEERS = 32


# revgate Order 03 (98det-qay16) E-03. An `executed:` edge whose target resolves but carries recorded
# unresolved gating findings. See the RULE_REGISTRY entry for why reuse of `dangling`/`ambiguous` was
# evaluated and rejected (they are identity verdicts; this is a target-quality verdict).
_REVIEW_DEP_BLOCKED_RULE = "check.ipd-dependency-findings-blocked"


def _findings_blocks_for(repo_root: Path, dep_id6: str, threshold: Optional[str]):
    """The shared predicate's verdict for one dependency target, or `()` when it does not block.

    Delegates ENTIRELY to ``review_findings.subject_gating_blocks``, the SAME function both host runners
    consume, so `aw check` and a live run cannot disagree about what blocks. This function
    re-implements no severity comparison, holds no threshold default, and never raises.
    """
    try:
        from agent_workflows import review_findings as _rf

        return _rf.subject_gating_blocks(repo_root, dep_id6, threshold)
    except Exception:
        return ()


def build_dependency_index(repo_root: Path) -> _DepIndex:
    """Build the repo identity index for dependency resolution: id6 -> [(record_type,status,path)]
    and plan set_id -> [(id6,status,path)].

    Uses the unified artifact inventory (plans/specs/backlog + more) so an edge's typed id6 or
    local Set target can be resolved and a multi-owner id6 (ambiguous) detected. Lazy import avoids
    any import cycle.
    """
    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = ("check_engine.dep_index", str(Path(repo_root).resolve()))
            if cache_key in scan_cache:
                return scan_cache[cache_key]
        except OSError:
            cache_key = None

    owners: Dict[str, List[Tuple[str, Optional[str], str]]] = {}
    sets: Dict[str, List[Tuple[str, Optional[str], str]]] = {}
    try:
        from agent_workflows import status_set as _ss

        records = _ss.inventory_all_artifacts(Path(repo_root))
    except Exception:
        return _DepIndex(owners, sets)
    for rec in records:
        rid = getattr(rec, "id6", None)
        if rec.record_type == "plans":
            sid = getattr(rec, "set_id", None)
            if sid:
                sets.setdefault(sid, []).append((rid or "", rec.status, str(rec.path)))
        if not rid:
            continue
        owners.setdefault(rid, []).append((rec.record_type, rec.status, str(rec.path)))
    dep_index = _DepIndex(owners, sets)
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = dep_index
    return dep_index


def _resolve_edge(
    edge: _S.ItemDependency, index: _DepIndex
) -> Tuple[str, Optional[str]]:
    """Resolve one local edge against the index. Returns (verdict, detail):
    verdict in {"ok","dangling","ambiguous","undeclared-peer"}.

    An `executed:`/state:ipd:.../exists:ipd: artifact edge resolves to a plans record;
    exists:spec:/state:spec: to a specs record; backlog to backlog; local Set targets
    (`executed:set/<setid>`, `exists:set:set/<setid>`) resolve against `index.sets`.
    """
    if edge.project is not None:
        return "undeclared-peer", (
            f"{edge.canonical()}: project qualifier {edge.project!r} is not declared "
            "in tracked federation.peers in .aw/config/project.json"
        )
    if edge.is_set_target:
        set_members = (index.sets or {}).get(edge.id6, [])
        if not set_members:
            return "dangling", (
                f"{edge.canonical()}: no plan Set has set_id {edge.id6}"
            )
        return "ok", None
    want_rt = _S.ITEM_DEP_TYPE_TO_RECORD_TYPE.get(edge.target_type)
    hits = index.owners.get(edge.id6, [])
    typed = [h for h in hits if want_rt is None or h[0] == want_rt]
    if not typed:
        return "dangling", (
            f"{edge.canonical()}: no {edge.target_type} artifact has id6 {edge.id6}"
        )
    if len(typed) > 1:
        return "ambiguous", (
            f"{edge.canonical()}: id6 {edge.id6} matches multiple {edge.target_type} "
            f"artifacts ({', '.join(h[2] for h in typed)})"
        )
    return "ok", None


def _read_json_dict_safe(path: Path) -> Optional[Dict[str, Any]]:
    import json as _json

    try:
        if not path.is_file():
            return None
        data = _json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, _json.JSONDecodeError):
        return None


def _locate_project_json_and_backend(
    repo_root: Path, *, aw_home: Optional[str] = None
) -> Tuple[Optional[Path], Optional[Dict[str, Any]], Optional[str]]:
    """Locate tracked ``project.json`` via ``resolve_project_context`` with in-tree fallback.

    Returns ``(project_json_path, raw_dict, records_backend)``. Never raises.
    """
    from agent_workflows import project_context as _pc
    from agent_workflows import project_schema as _ps

    repo_path = Path(repo_root).resolve()
    in_tree = repo_path / ".aw" / "config" / "project.json"
    records_backend: Optional[str] = None
    ctx_proj: Optional[Path] = None
    try:
        eff_aw_home, _, _ = _pc._resolve_effective_aw_home(aw_home=aw_home)
        ctx = _pc.resolve_project_context(
            target_repo=str(repo_path), aw_home=eff_aw_home
        )
        records_backend = ctx.records_backend
        cfg_str = (ctx.physical_classes or {}).get(_ps.RootClass.CONFIG_PROJECT.value)
        if cfg_str:
            ctx_proj = Path(cfg_str)
    except Exception:
        ctx_proj = None

    candidates: List[Path] = []
    if ctx_proj is not None:
        candidates.append(ctx_proj)
    if all(c != in_tree for c in candidates):
        candidates.append(in_tree)

    chosen_path: Optional[Path] = None
    chosen_raw: Optional[Dict[str, Any]] = None
    for cand in candidates:
        raw = _read_json_dict_safe(cand)
        if raw is None:
            continue
        if chosen_raw is None:
            chosen_path, chosen_raw = cand, raw
        if "federation" in raw and raw["federation"] is not None:
            chosen_path, chosen_raw = cand, raw
            break

    if chosen_raw is not None and records_backend is None:
        raw_rb = chosen_raw.get("records_backend")
        if isinstance(raw_rb, str) and raw_rb.strip():
            records_backend = raw_rb.strip()
        else:
            preset_val = chosen_raw.get("preset")
            if preset_val == _ps.Preset.PRIVATE_TARGET.value:
                records_backend = _ps.RecordsBackend.REPOSITORY.value
            elif preset_val == _ps.Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value:
                records_backend = _ps.RecordsBackend.COMPANION.value
            elif preset_val in (
                _ps.Preset.COMPLETELY_CLEAN_TARGET.value,
                _ps.Preset.LOCAL_ONLY.value,
            ):
                records_backend = _ps.RecordsBackend.HOME.value

    return chosen_path, chosen_raw, records_backend


def _read_local_federation_policy(
    repo_root: Path, *, aw_home: Optional[str] = None
) -> Tuple[Optional[str], FrozenSet[str]]:
    """Read tracked ``(federation.name, frozenset(federation.peers))`` for ``repo_root``.

    Returns ``(None, frozenset())`` when no valid ``federation`` block exists. Never raises.
    """
    from agent_workflows import project_schema as _ps

    _proj_path, raw_proj, _backend = _locate_project_json_and_backend(
        repo_root, aw_home=aw_home
    )
    if raw_proj is None or raw_proj.get("federation") is None:
        return None, frozenset()
    try:
        parsed = _ps.parse_portable_policy(
            {"schema_version": 2, "federation": raw_proj["federation"]}
        )
    except ValueError:
        return None, frozenset()
    fed = parsed.federation
    if not isinstance(fed, dict):
        return None, frozenset()
    local_name = fed.get("name")
    peers = fed.get("peers")
    return (
        local_name if isinstance(local_name, str) and local_name else None,
        frozenset(p for p in peers if isinstance(p, str))
        if isinstance(peers, list)
        else frozenset(),
    )


def _inventory_peer_cached(
    peer_root: Path, ref_name: str, commit_hash: str, records_rel: str
) -> Any:
    """Read a peer's git-ref inventory with per-scan caching by ``(peer_root, commit_hash)``."""
    from agent_workflows import federation as _fed
    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = (
                "check_engine.peer_inventory",
                str(Path(peer_root).resolve()),
                commit_hash,
            )
            if cache_key in scan_cache:
                return scan_cache[cache_key]
        except OSError:
            cache_key = None

    inv = _fed.inventory_peer_at_ref(peer_root, ref_name, records_rel=records_rel)
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = inv
    return inv


class _FederatedDepIndex:
    """Lazy federated dependency index keyed by ``QualifiedId(project, id6)`` (D2, D6, R4.6).

    Indexes only declared peers actually referenced by edges using ``federation.resolve_peer``
    and ``federation.inventory_peer_at_ref`` (strictly read-only), caching peer inventories by
    ``(str(peer_root.resolve()), commit_hash)`` inside ``selectors.current_scan_cache()``.
    """

    def __init__(
        self,
        repo_root: Path,
        local_index: _DepIndex,
        local_project: Optional[str],
        declared_peers: FrozenSet[str],
        *,
        aw_home: Optional[str] = None,
    ) -> None:
        from agent_workflows.federation import QualifiedId

        self.repo_root = Path(repo_root)
        self.local_index = local_index
        self.local_project = local_project
        self.declared_peers = declared_peers
        self.aw_home = aw_home
        self.peer_resolutions: Dict[str, Any] = {}
        self.peer_inventories: Dict[str, Any] = {}
        self.owners: Dict[Any, List[Tuple[str, Optional[str], str]]] = {
            QualifiedId(local_project, rid): list(entries)
            for rid, entries in local_index.owners.items()
        }
        self.peer_artifacts: Dict[Any, List[Any]] = {}
        self.peer_sets: Dict[Tuple[str, str], List[Any]] = {}

    def ensure_peer(self, peer_name: str) -> Any:
        """Lazily resolve and index one declared peer; returns ``federation.PeerResolution``."""
        if peer_name in self.peer_resolutions:
            return self.peer_resolutions[peer_name]

        from agent_workflows import federation as _fed

        res = _fed.resolve_peer(self.repo_root, peer_name, aw_home=self.aw_home)
        if (
            res.status == _fed.PEER_STATUS_RESOLVED
            and res.peer_root is not None
            and res.ref_name
            and res.commit_hash
        ):
            try:
                inv = _inventory_peer_cached(
                    res.peer_root,
                    res.ref_name,
                    res.commit_hash,
                    res.records_rel or ".aw/records",
                )
            except (ValueError, OSError) as exc:
                res = _fed.PeerResolution(
                    name=peer_name,
                    status=_fed.PEER_STATUS_UNAVAILABLE,
                    root_source=res.root_source,
                    peer_root=res.peer_root,
                    records_rel=res.records_rel,
                    reason=f"peer-ref-error: {exc}",
                )
            else:
                self.peer_inventories[peer_name] = inv
                for art in inv.artifacts:
                    qid = _fed.QualifiedId(peer_name, art.id6)
                    self.owners.setdefault(qid, []).append(
                        (art.artifact_type, art.status, art.rel_path)
                    )
                    self.peer_artifacts.setdefault(qid, []).append(art)
                    if art.artifact_type == "plans" and art.set_id:
                        self.peer_sets.setdefault((peer_name, art.set_id), []).append(
                            art
                        )
        self.peer_resolutions[peer_name] = res
        return res


def build_federated_dependency_index(
    repo_root: Path,
    *,
    local_index: Optional[_DepIndex] = None,
    aw_home: Optional[str] = None,
) -> _FederatedDepIndex:
    """Build a lazy federated dependency index for ``repo_root`` (D2, D6, R4.2, R4.6).

    Reads tracked ``federation.name`` and ``federation.peers`` without resolving any peer until
    an edge references that peer, keeping single-project repositories completely zero-cost.
    """
    repo_path = Path(repo_root)
    idx = local_index if local_index is not None else build_dependency_index(repo_path)
    local_project, declared_peers = _read_local_federation_policy(
        repo_path, aw_home=aw_home
    )
    return _FederatedDepIndex(
        repo_path, idx, local_project, declared_peers, aw_home=aw_home
    )


def _resolve_federated_edge(
    edge: _S.ItemDependency, fed_index: _FederatedDepIndex
) -> Tuple[str, Optional[str]]:
    """Resolve one edge (local or qualified, artifact or Set target) against ``fed_index``.

    Returns ``(verdict, detail)`` where ``verdict`` is in:
    ``{"ok", "dangling", "ambiguous", "undeclared-peer", "ambiguous-peer", "unavailable"}``.
    """
    from agent_workflows import federation as _fed
    from agent_workflows import project_schema as _ps

    eff = _S.normalize_self_qualified(edge, fed_index.local_project)
    if eff.project is None:
        return _resolve_edge(eff, fed_index.local_index)

    # D1: declared-peer check runs FIRST from tracked project.json federation.peers only.
    if (
        not _ps.validate_federation_name(eff.project)
        or eff.project not in fed_index.declared_peers
    ):
        return "undeclared-peer", (
            f"{eff.canonical()}: project qualifier {eff.project!r} is not declared "
            "in tracked federation.peers in .aw/config/project.json"
        )

    res = fed_index.ensure_peer(eff.project)
    if res.status == _fed.PEER_STATUS_AMBIGUOUS:
        cands = ", ".join(res.candidates) if res.candidates else "multiple checkouts"
        return "ambiguous-peer", (
            f"{eff.canonical()}: peer {eff.project!r} matches multiple repositories "
            f"({cands}); pin one checkout in .aw/config/local.json under "
            f"federation.paths.{eff.project}"
        )
    if res.status != _fed.PEER_STATUS_RESOLVED:
        reason = res.reason or "peer-not-found"
        return "unavailable", (
            f"{eff.canonical()}: declared peer {eff.project!r} is unavailable ({reason})"
        )

    ref_desc = (
        f"{res.ref_name} ({res.commit_hash[:12]})"
        if res.ref_name and res.commit_hash
        else (res.ref_name or "integration ref")
    )
    if eff.is_set_target:
        set_plans = fed_index.peer_sets.get((eff.project, eff.id6), [])
        if not set_plans:
            return "dangling", (
                f"{eff.canonical()}: peer {eff.project!r} has no plan Set with "
                f"set_id {eff.id6} at {ref_desc}"
            )
        return "ok", None

    want_rt = _S.ITEM_DEP_TYPE_TO_RECORD_TYPE.get(eff.target_type)
    peer_hits = fed_index.peer_artifacts.get(_fed.QualifiedId(eff.project, eff.id6), [])
    typed = [a for a in peer_hits if want_rt is None or a.artifact_type == want_rt]
    if not typed:
        return "dangling", (
            f"{eff.canonical()}: peer {eff.project!r} has no {eff.target_type} "
            f"artifact with id6 {eff.id6} at {ref_desc}"
        )
    if len(typed) > 1:
        paths_str = ", ".join(a.rel_path for a in typed)
        return "ambiguous", (
            f"{eff.canonical()}: peer {eff.project!r} id6 {eff.id6} matches multiple "
            f"{eff.target_type} artifacts ({paths_str})"
        )
    return "ok", None


def check_federation_config(repo_root: Path) -> List[_core.Drift]:
    """Enforce D4 and D8(b) tracked federation config checks in ``aw check`` (Set awfed Order 03).

    Locates ``project.json`` via ``project_context.resolve_project_context`` (with fallback to
    ``<repo>/.aw/config/project.json`` when a malformed policy raises ``ValueError``):
    - Single-project repos with no ``federation`` block yield ``[]``.
    - Any non-``repository`` backend carrying a ``federation`` block emits
      ``RULE_FEDERATION_UNSUPPORTED_BACKEND`` containing the exact token
      ``federation-unsupported-backend:<backend>`` (D8(b)).
    - Any invalid ``federation`` block (missing/invalid ``federation.name``, invalid ``peers``,
      or invalid ``ref``) emits ``RULE_FEDERATION_INVALID_CONFIG`` (D4).
    """
    from agent_workflows import project_schema as _ps

    proj_path, raw_proj, records_backend = _locate_project_json_and_backend(repo_root)
    if proj_path is None or raw_proj is None:
        return []
    if "federation" not in raw_proj or raw_proj["federation"] is None:
        return []

    drift: List[_core.Drift] = []
    loc = str(proj_path)

    backend_err = _ps.check_federation_backend_supported(records_backend)
    if backend_err is not None:
        drift.append(
            enrich_drift(
                _core.Drift(
                    loc,
                    _S.RULE_FEDERATION_UNSUPPORTED_BACKEND,
                    f"federation is not supported for this records backend ({backend_err})",
                ),
                observed=f"records_backend={records_backend!r}",
                required="records_backend='repository'",
                recovery="remove the federation block from project.json or use records_backend='repository'",
            )
        )

    try:
        _ps.parse_portable_policy(
            {"schema_version": 2, "federation": raw_proj["federation"]}
        )
    except ValueError as exc:
        drift.append(
            enrich_drift(
                _core.Drift(
                    loc,
                    _S.RULE_FEDERATION_INVALID_CONFIG,
                    f"invalid federation config in project.json: {exc}",
                ),
                observed=str(raw_proj.get("federation")),
                required="valid federation.name (lowercase kebab-case), optional peers list, optional safe ref",
                recovery="fix the federation block in .aw/config/project.json",
            )
        )

    return drift


def _plan_date(text: str) -> Optional[str]:
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text, record_type="ipd")
    return _meta_single_token((st.fields or {}).get("date"))


def evaluate_ipd_dependencies(
    repo_root: Path,
    *,
    phase: str = "check",
    plans: Optional[List[Tuple[Path, str]]] = None,
    overlay: Optional[Dict[str, str]] = None,
    overlay_states: Optional[Dict[str, Any]] = None,
    include_retired: bool = False,
    actions: Optional[Dict[str, str]] = None,
    require_peers: bool = False,
) -> List[_core.Drift]:
    """The shared cross-IPD dependency evaluator. Returns Drift findings (deterministic order).

    `phase` selects severity: "check"/"author" grandfather a pre-cutover missing statement (advisory)
    and treat `unresolved` as advisory; the blocking phases make missing/unresolved/malformed/
    dangling/ambiguous/cycle errors. When `plans` is given (a single-plan lint), only those plan(s)
    are evaluated for per-statement findings, but the cycle graph is still built from the whole repo
    so an inter-plan cycle involving the target is caught.

    `overlay` (path_str -> text) is the STAGED-OVERLAY entry point (ipddeps 50neb-bam59): the commit-scoped
    pre-commit hook passes the staged blob content of each staged `.ipd.md`, which OVERRIDES the
    on-disk text for BOTH the whole-repo cycle graph and the per-statement checks, so a staged edge
    that introduces/participates in a cycle is caught. Paths in `overlay` not already on disk are
    added to the graph (a newly-staged plan). Pure w.r.t. the overlay; no disk writes.

    `actions` (path_str -> ``"review"``/``"execute"``/``"orchestrate"``) is the CONSUMING ACTION for
    each evaluated plan, and it exists because spec 76hik-sih74 2.9 makes `executed:` satisfaction
    ACTION-DEPENDENT. Its review row states that a review turn is satisfied by a target in
    `executed`, `reviewed`, or `approved` and that "terminal execution evidence is NOT required,
    because a review turn writes no code and therefore cannot be invalidated by an unexecuted
    prerequisite". So the findings-blocked check below (which is a statement about the TARGET's
    execution-readiness) does NOT apply to a review turn, and applying it there contradicts the spec.

    `require_peers` (Set awfed Order 03, D1): when True, stamps ``severity="error"`` onto
    ``RULE_IPD_DEP_PEER_UNAVAILABLE`` findings (default ``severity="warning"``).

    ABSENT/UNKNOWN action is treated as the STRICT (execute) reading, so every existing caller
    (`aw check`, `aw ipd lint`, the pre-commit hook) keeps its current behavior unchanged and this
    parameter can only ever RELAX the gate for a turn that provably writes no code.
    """
    repo_root = Path(repo_root)
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    with _selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        return _evaluate_ipd_dependencies_impl(
            repo_root,
            phase=phase,
            plans=plans,
            overlay=overlay,
            overlay_states=overlay_states,
            include_retired=include_retired,
            actions=actions,
            require_peers=require_peers,
        )


def _meta_raw_item_dependencies(st: Any) -> Optional[str]:
    """Extract the logical Item-Dependencies string from an ``artifact_meta.State``."""
    from agent_workflows import ipd_lint as _lint

    fields = getattr(st, "fields", None) or {}
    val = _lint._format_state_meta_value(
        "item_dependencies", fields.get("item_dependencies"), fields
    )
    if val is None:
        return None
    return str(val).strip()


def _parse_peer_artifact_edges(
    raw_items: Sequence[str],
) -> List[_S.ItemDependency]:
    """Parse ``PeerArtifact.item_dependencies`` tokens into ``ItemDependency`` objects."""
    parsed: List[_S.ItemDependency] = []
    for raw in raw_items:
        for tok in str(raw).split(","):
            cleaned = tok.strip()
            if not cleaned or cleaned in (
                _S.ITEM_DEPENDENCIES_NONE,
                _S.ITEM_DEPENDENCIES_UNRESOLVED,
            ):
                continue
            edge, err = _S._parse_item_dependency_edge(cleaned)
            if err is None and edge is not None:
                parsed.append(edge)
    return parsed


def _evaluate_ipd_dependencies_impl(
    repo_root: Path,
    *,
    phase: str = "check",
    plans: Optional[List[Tuple[Path, str]]] = None,
    overlay: Optional[Dict[str, str]] = None,
    overlay_states: Optional[Dict[str, Any]] = None,
    include_retired: bool = False,
    actions: Optional[Dict[str, str]] = None,
    require_peers: bool = False,
) -> List[_core.Drift]:
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import config as _config
    from agent_workflows import federation as _fed
    from agent_workflows import selectors as _selectors

    cutover_date = _config.dependency_cutover_date(repo_root)
    # revgate Order 03 (98det-qay16) E-03: resolve the findings threshold ONCE per evaluation rather than
    # per edge. `off` short-circuits the new check entirely inside the shared predicate.
    try:
        _findings_thr: Optional[str] = _config.findings_gate_threshold(repo_root)
    except Exception:
        _findings_thr = None
    _findings_cache: Dict[str, tuple] = {}

    # Gather every plan's declared Id + Item-Dependencies value (whole repo, for the graph). The
    # staged overlay (if any) overrides on-disk text and contributes any newly-staged plan path.
    overlay = dict(overlay or {})
    overlay_states = dict(overlay_states or {})
    scan_cache = (
        _selectors.current_scan_cache() if not overlay and not overlay_states else None
    )
    graph_key = None
    cached_graph = None
    if scan_cache is not None:
        try:
            graph_key = ("check_engine.dep_graph", str(repo_root.resolve()))
            cached_graph = scan_cache.get(graph_key)
        except OSError:
            graph_key = None

    if cached_graph is not None:
        (
            index,
            fed_index,
            state_map,
            all_plans,
            own_id,
            dep_value,
            plan_path_set,
            q_cycles,
            q_to_path,
        ) = cached_graph
    else:
        index = build_dependency_index(repo_root)
        fed_index = build_federated_dependency_index(repo_root, local_index=index)
        disk_plans: List[Tuple[Path, str]] = list(_iter_plan_ipds(repo_root))
        merged: Dict[str, str] = {str(p): text for p, text in disk_plans}
        for ov_ps, ov_text in overlay.items():
            merged[ov_ps] = ov_text
        for ov_ps in overlay_states:
            merged.setdefault(ov_ps, "")
        all_plans = [(Path(ps), text) for ps, text in merged.items()]
        state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
        own_id = {}  # path_str -> declared id6
        dep_value = {}  # path_str -> raw Item-Dependencies value (or None)
        plan_path_set = set(merged.keys())
        for p, text in all_plans:
            ps = str(p)
            if ps in overlay_states:
                st_obj = overlay_states[ps]
            elif ps in overlay:
                st_obj = _meta.read_text(text, record_type="ipd")
            else:
                try:
                    st_obj = state_map.get(p) or state_map.get(p.resolve())
                except OSError:
                    st_obj = None
                if st_obj is None:
                    st_obj = _meta.read_text(text, record_type="ipd")
            mid_declared = _meta_declared_id6(st_obj)
            if mid_declared:
                own_id[ps] = mid_declared
            dep_value[ps] = _meta_raw_item_dependencies(st_obj)

        # Build the collision-safe IPD->IPD edge graph keyed by QualifiedId(project, id6) (D2).
        local_proj = fed_index.local_project
        edges_by_qnode: Dict[_fed.QualifiedId, List[_fed.QualifiedId]] = {}
        peer_queue: List[Tuple[str, Path, FrozenSet[str]]] = []
        visited_peers: Set[str] = set()
        if local_proj:
            visited_peers.add(local_proj)

        for ps, oid in own_id.items():
            qnode = _fed.QualifiedId(local_proj, oid)
            edges_by_qnode.setdefault(qnode, [])
            raw = dep_value.get(ps)
            if not raw:
                continue
            edges, _ready, err = _S.parse_item_dependencies(raw)
            if err:
                continue
            for e in edges:
                eff = _S.normalize_self_qualified(e, local_proj)
                if eff.target_type != "ipd":
                    continue
                target_proj = eff.project if eff.project is not None else local_proj
                edges_by_qnode[qnode].append(_fed.QualifiedId(target_proj, eff.id6))
                if (
                    eff.project is not None
                    and eff.project in fed_index.declared_peers
                    and eff.project not in visited_peers
                ):
                    visited_peers.add(eff.project)
                    peer_queue.append(
                        (eff.project, repo_root, fed_index.declared_peers)
                    )

        # Lazily visit referenced resolved peers (bounded) to detect cross-project cycles (D2).
        q_idx = 0
        while q_idx < len(peer_queue) and q_idx < _MAX_FEDERATED_CYCLE_PEERS:
            peer_name, from_root, _from_peers = peer_queue[q_idx]
            q_idx += 1
            if from_root == repo_root and peer_name in fed_index.declared_peers:
                res = fed_index.ensure_peer(peer_name)
                inv = fed_index.peer_inventories.get(peer_name)
            else:
                res = _fed.resolve_peer(from_root, peer_name, aw_home=fed_index.aw_home)
                inv = None
                if (
                    res.status == _fed.PEER_STATUS_RESOLVED
                    and res.peer_root is not None
                    and res.ref_name
                    and res.commit_hash
                ):
                    try:
                        inv = _inventory_peer_cached(
                            res.peer_root,
                            res.ref_name,
                            res.commit_hash,
                            res.records_rel or ".aw/records",
                        )
                    except (ValueError, OSError):
                        inv = None
            if (
                res.status != _fed.PEER_STATUS_RESOLVED
                or inv is None
                or res.peer_root is None
            ):
                continue

            _p_name, peer_declared = _read_local_federation_policy(
                res.peer_root, aw_home=fed_index.aw_home
            )
            for art in inv.plans():
                p_qnode = _fed.QualifiedId(peer_name, art.id6)
                edges_by_qnode.setdefault(p_qnode, [])
                for pe in _parse_peer_artifact_edges(art.item_dependencies):
                    eff_p = _S.normalize_self_qualified(pe, peer_name)
                    if eff_p.target_type != "ipd":
                        continue
                    tgt_proj = eff_p.project if eff_p.project is not None else peer_name
                    edges_by_qnode[p_qnode].append(
                        _fed.QualifiedId(tgt_proj, eff_p.id6)
                    )
                    if (
                        eff_p.project is not None
                        and eff_p.project in peer_declared
                        and eff_p.project not in visited_peers
                        and len(visited_peers) < _MAX_FEDERATED_CYCLE_PEERS + 1
                    ):
                        visited_peers.add(eff_p.project)
                        peer_queue.append((eff_p.project, res.peer_root, peer_declared))

        q_cycles = _S.item_dependency_cycles(edges_by_qnode)
        q_to_path = {
            _fed.QualifiedId(local_proj, oid): ps for ps, oid in own_id.items()
        }
        if scan_cache is not None and graph_key is not None:
            scan_cache[graph_key] = (
                index,
                fed_index,
                state_map,
                all_plans,
                own_id,
                dep_value,
                plan_path_set,
                q_cycles,
                q_to_path,
            )

    local_proj = fed_index.local_project
    drift: List[_core.Drift] = []
    blocking = phase in _DEP_BLOCKING_PHASES

    # Per-statement findings for the target set (default: all active plans or all plans if include_retired).
    target_plans = (
        plans
        if plans is not None
        else (
            all_plans
            if include_retired
            else [pt for pt in all_plans if not is_retired(pt[0])]
        )
    )
    target_ids: Set[str] = set()
    for p, text in sorted(target_plans, key=lambda pt: str(pt[0])):
        ps = str(p)
        try:
            ps_res = str(p.resolve())
        except OSError:
            ps_res = ps
        in_overlay = (
            ps in overlay_states
            or ps_res in overlay_states
            or ps in overlay
            or ps_res in overlay
        )
        st_t: Optional[Any] = None
        if ps in overlay_states:
            st_t = overlay_states[ps]
        elif ps_res in overlay_states:
            st_t = overlay_states[ps_res]
        elif ps in overlay or ps_res in overlay:
            st_t = _meta.read_text(text, record_type="ipd")
        else:
            text_state: Optional[Any] = None
            text_dep: Optional[str] = None
            if plans is not None and text:
                text_state = _meta.read_text(text, record_type="ipd")
                text_dep = _meta_raw_item_dependencies(text_state)
            if text_dep is not None:
                st_t = text_state
            else:
                try:
                    st_t = state_map.get(p) or state_map.get(p.resolve())
                except OSError:
                    st_t = state_map.get(p)
                if st_t is None:
                    st_t = (
                        text_state
                        if text_state is not None
                        else _meta.read_text(text, record_type="ipd")
                    )
        raw = _meta_raw_item_dependencies(st_t)
        if raw is None and not in_overlay:
            raw = dep_value.get(ps) if ps in dep_value else dep_value.get(ps_res)
        oid = own_id.get(ps) or own_id.get(ps_res) or _meta_declared_id6(st_t)
        if oid:
            target_ids.add(oid)
        # (1) missing statement - CUTOVER-GATED: a grandfathered (pre-cutover / no-cutover) plan is
        # NEVER flagged for a missing statement, at ANY phase, so the existing corpus is not
        # mass-failed. Only a POST-cutover plan missing the field is a finding (error).
        if raw is None:
            if not _is_grandfathered_plan(text, cutover_date, state=st_t, path=p):
                drift.append(
                    _core.Drift(
                        ps,
                        _S.RULE_IPD_DEP_MISSING,
                        "IPD has no `- Item-Dependencies:` statement; add one via "
                        "`aw ipd dependencies set <id6> none|<edge...>` "
                        "(scaffold emits `unresolved`)",
                    )
                )
            continue
        # (2) unresolved sentinel
        if raw == _S.ITEM_DEPENDENCIES_UNRESOLVED:
            if blocking:
                drift.append(
                    _core.Drift(
                        ps,
                        _S.RULE_IPD_DEP_UNRESOLVED,
                        "Item-Dependencies is still the `unresolved` scaffold sentinel; "
                        "resolve it with `aw ipd dependencies set <id6> none|<edge...>`",
                    )
                )
            continue
        # (3) malformed
        edges, _ready, err = _S.parse_item_dependencies(raw)
        if err:
            drift.append(
                _core.Drift(
                    ps,
                    _S.RULE_IPD_DEP_MALFORMED,
                    f"malformed Item-Dependencies: {err}",
                )
            )
            continue

        # D9: detect self-qualified edges (warning offering unqualified rewrite) and normalize.
        norm_pairs: List[Tuple[_S.ItemDependency, _S.ItemDependency]] = []
        for e in edges:
            eff = _S.normalize_self_qualified(e, local_proj)
            if eff != e:
                owner_label = oid or "<owner-id6>"
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            ps,
                            _S.RULE_IPD_DEP_SELF_QUALIFIED,
                            (
                                f"self-qualified Item-Dependencies edge `{e.canonical()}` "
                                f"targets local project {local_proj!r}; rewrite as "
                                f"`{eff.canonical()}`"
                            ),
                            severity="warning",
                        ),
                        observed=e.canonical(),
                        required=eff.canonical(),
                        recovery=f"aw ipd dependencies set {owner_label} {eff.canonical()}",
                    )
                )
            norm_pairs.append((e, eff))

        # Local self-dependency check applies ONLY to local artifact edges (D2: never colliding
        # peer IDs, never singleton Set targets).
        if oid and any(
            eff.project is None and not eff.is_set_target and eff.id6 == oid
            for _, eff in norm_pairs
        ):
            drift.append(
                _core.Drift(
                    ps,
                    _S.RULE_IPD_DEP_MALFORMED,
                    f"malformed Item-Dependencies: self-dependency on own id6 {oid}",
                )
            )
            continue

        # (4)/(5) resolve each edge -> undeclared-peer / ambiguous-peer / unavailable / dangling / ambiguous
        owner_is_retired = (
            any(part.lower() in _RETIRED_PATH_SEGMENTS for part in p.parts)
            or (getattr(st_t, "status", None) or "").strip().lower()
            in _RETIRED_STATUSES
        )
        for _orig_e, eff in norm_pairs:
            verdict, detail = _resolve_federated_edge(eff, fed_index)
            if verdict == "undeclared-peer":
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            ps,
                            _S.RULE_IPD_DEP_UNDECLARED_PEER,
                            detail or "",
                            severity="error",
                        ),
                        observed=eff.canonical(),
                        required="declare peer in tracked federation.peers in .aw/config/project.json",
                        recovery="aw config set federation.peers <comma-separated-peers>",
                    )
                )
            elif verdict == "ambiguous-peer":
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            ps,
                            _S.RULE_IPD_DEP_AMBIGUOUS_PEER,
                            detail or "",
                            severity="error",
                        ),
                        observed=eff.canonical(),
                        required=f"unambiguous checkout for peer {eff.project!r}",
                        recovery=(
                            f"aw config set --local federation.paths.{eff.project} <path>"
                        ),
                    )
                )
            elif verdict == "unavailable":
                unav_sev = "error" if require_peers else "warning"
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            ps,
                            _S.RULE_IPD_DEP_PEER_UNAVAILABLE,
                            detail or "",
                            severity=unav_sev,
                        ),
                        observed=eff.canonical(),
                        required=f"available checkout and fetched integration ref for peer {eff.project!r}",
                        recovery="aw project peers",
                    )
                )
            elif verdict == "dangling":
                drift.append(_core.Drift(ps, _S.RULE_IPD_DEP_DANGLING, detail or ""))
            elif verdict == "ambiguous":
                drift.append(_core.Drift(ps, _S.RULE_IPD_DEP_AMBIGUOUS, detail or ""))
            elif verdict == "ok":
                if eff.kind == "executed" and not eff.is_set_target:
                    if eff.project is None:
                        # Local artifact edge: check local retired targets and local findings.
                        if not owner_is_retired:
                            want_rt = _S.ITEM_DEP_TYPE_TO_RECORD_TYPE.get(
                                eff.target_type
                            )
                            matched_owners = [
                                h
                                for h in index.owners.get(eff.id6, [])
                                if want_rt is None or h[0] == want_rt
                            ]
                            for _rec_type, target_status, target_path in matched_owners:
                                t_stat = (target_status or "").strip().lower()
                                t_dir = Path(target_path).parent.name.strip().lower()
                                retired_status: Optional[str] = None
                                if t_stat in ("superseded", "not-executed"):
                                    retired_status = t_stat
                                elif t_dir in ("superseded", "not-executed"):
                                    retired_status = t_dir
                                if retired_status is not None:
                                    owner_label = oid or "<owner-id6>"
                                    drift.append(
                                        enrich_drift(
                                            _core.Drift(
                                                ps,
                                                _S.RULE_IPD_DEP_RETIRED_TARGET,
                                                (
                                                    f"dependency `{eff.canonical()}` targets retired plan "
                                                    f"{eff.id6} (status '{retired_status}'), which will "
                                                    "never reach 'executed'"
                                                ),
                                            ),
                                            observed=f"{eff.canonical()} -> {eff.id6} ({retired_status})",
                                            required=(
                                                "every executed:<id6> edge on a live plan must target a "
                                                "live or executed plan (not superseded or not-executed)"
                                            ),
                                            recovery=(
                                                f"aw ipd dependencies set {owner_label} none|<edge...> "
                                                f"(retarget or remove {eff.canonical()})"
                                            ),
                                        )
                                    )
                                    break
                        if (actions or {}).get(ps) != "review":
                            if eff.id6 not in _findings_cache:
                                _findings_cache[eff.id6] = tuple(
                                    _findings_blocks_for(
                                        repo_root, eff.id6, _findings_thr
                                    )
                                )
                            for blk in _findings_cache[eff.id6]:
                                drift.append(
                                    _core.Drift(
                                        ps,
                                        _REVIEW_DEP_BLOCKED_RULE,
                                        (
                                            f"dependency `{eff.canonical()}` resolves but does not satisfy the edge: "
                                            f"{blk.describe()} (recorded in {Path(blk.review_path).name})"
                                        ),
                                    )
                                )
                    else:
                        # Peer artifact edge: check retired target against peer's PeerArtifact only,
                        # and NEVER bleed local _findings_blocks_for (D2).
                        if not owner_is_retired:
                            peer_hits = fed_index.peer_artifacts.get(
                                _fed.QualifiedId(eff.project, eff.id6), []
                            )
                            for art in peer_hits:
                                if art.artifact_type != "plans":
                                    continue
                                t_stat = (art.status or "").strip().lower()
                                t_bucket = (art.bucket or "").strip().lower()
                                retired_status = None
                                if t_stat in ("superseded", "not-executed"):
                                    retired_status = t_stat
                                elif t_bucket in ("superseded", "not-executed"):
                                    retired_status = t_bucket
                                if retired_status is not None:
                                    owner_label = oid or "<owner-id6>"
                                    drift.append(
                                        enrich_drift(
                                            _core.Drift(
                                                ps,
                                                _S.RULE_IPD_DEP_RETIRED_TARGET,
                                                (
                                                    f"dependency `{eff.canonical()}` targets retired peer plan "
                                                    f"{eff.project}/{eff.id6} (status '{retired_status}'), "
                                                    "which will never reach 'executed'"
                                                ),
                                            ),
                                            observed=f"{eff.canonical()} -> {eff.project}/{eff.id6} ({retired_status})",
                                            required=(
                                                "every executed edge on a live plan must target a "
                                                "live or executed plan (not superseded or not-executed)"
                                            ),
                                            recovery=(
                                                f"aw ipd dependencies set {owner_label} none|<edge...> "
                                                f"(retarget or remove {eff.canonical()})"
                                            ),
                                        )
                                    )
                                    break

    # (6) cycles - report once per cycle involving local plan(s), located at the sorted-first local member.
    target_qids = {_fed.QualifiedId(local_proj, tid) for tid in target_ids}
    for cyc in q_cycles:
        if not any(q.project == local_proj for q in cyc):
            continue
        if plans is not None and not (set(cyc) & target_qids):
            continue
        local_paths = [q_to_path[q] for q in cyc if q in q_to_path]
        loc = sorted(pp for pp in local_paths if pp in plan_path_set) or (
            [sorted(local_paths)[0]] if local_paths else [cyc[0].format()]
        )
        all_local = all(q.project == local_proj for q in cyc)
        chain_str = (
            " -> ".join(q.id6 for q in cyc)
            if all_local
            else " -> ".join(q.format() for q in cyc)
        )
        drift.append(
            _core.Drift(
                loc[0],
                _S.RULE_IPD_DEP_CYCLE,
                "cross-IPD dependency cycle: " + chain_str,
            )
        )

    return drift


def _is_grandfathered_plan(
    text: str,
    cutover_date: Optional[str],
    *,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> bool:
    """A plan is grandfathered (missing-statement is advisory, not error) when there is no cutover
    in effect, or the plan's date predates the cutover date. Fail-open: unparseable -> True."""
    if cutover_date is None:
        return True
    if state is not None:
        pdate = _meta_single_token((getattr(state, "fields", None) or {}).get("date"))
    else:
        pdate = _plan_date(text)
    if not pdate and (state is not None or path is not None):
        from agent_workflows import ipd_lint as _lint

        pdate = _lint._resolve_state_date(state, path=path)
    if not pdate and state is not None and text:
        pdate = _plan_date(text)
    if not pdate:
        return True
    return pdate < cutover_date


def check_ipd_dependencies(
    repo_root: Path,
    include_retired: bool = False,
    *,
    require_peers: bool = False,
) -> List[_core.Drift]:
    """Repo-wide cross-IPD dependency check for `aw check` (phase="check"). Mirrors the
    `check_from_backlog` scan shape; wired into the plans-type content path so BOTH `aw check plans`
    and `aw check all` surface it exactly once (never double-reported)."""
    return evaluate_ipd_dependencies(
        repo_root,
        phase="check",
        include_retired=include_retired,
        require_peers=require_peers,
    )


_PRIORITY_INVALID_RULE = "check.priority-invalid"


def check_plan_priority(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Validate the recognized-but-optional `- Priority:` enum on each plan (xprio 11het-haw85 E-02).

    Priority is OPTIONAL on an IPD (schema RECOGNIZES it; the enum value check lives HERE, in
    `aw check`, per the documented convention). A plan carrying an out-of-vocab `- Priority:` value
    is flagged `check.priority-invalid`; a plan with a valid value (or NO Priority at all, or the
    `grandfathered` sentinel admitted by planprio 17mox-xoc89 E-09) is silent.
    The vocabulary is the SHARED `backlog.PRIORITIES` (imported, never forked). This is a plain
    metadata-enum check on the plan's OWN field (precedent: backlog.validate_item's priority guard),
    NOT a cross-tree dangling/reference check, so it runs in the plans-type content path (reached by
    both `aw check plans` and the `aw check all` fan-out, exactly once).
    """
    from agent_workflows import backlog as _backlog
    from agent_workflows import ipd_schema as _schema

    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(
        repo_root,
        "plans",
        include_untracked=include_untracked,
        include_retired=include_retired,
    ):
        st_obj, _ = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue
        value = _meta_single_token(
            (getattr(st_obj, "fields", None) or {}).get("priority")
        )
        if not value:
            continue  # absent Priority is fine (optional)
        if value in _backlog.PRIORITIES or value in (
            _schema.PLAN_PRIORITY_GRANDFATHERED,
            _schema.PLAN_PRIORITY_UNRESOLVED,
        ):
            continue
        id6 = _meta_declared_id6(st_obj) or p.stem
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _PRIORITY_INVALID_RULE,
                    f"priority not in {sorted(_backlog.PRIORITIES)}: {value!r}",
                ),
                observed=f"Priority: {value}",
                required=f"one of {sorted(_backlog.PRIORITIES)} (or omit Priority)",
                recovery=f"aw ipd set {id6} --priority <low|medium|high>",
            )
        )
    return drift


_WORK_KIND_INVALID_RULE = "check.work-kind-invalid"


def check_plan_work_kind(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Validate the recognized-but-optional `- Work-Kind:` enum on each plan (wkindname 78dur-sej19 E-05).

    Work-Kind is OPTIONAL on an IPD (schema RECOGNIZES it; the enum value check lives HERE, in
    `aw check`, per the documented convention). A plan carrying an out-of-vocab `- Work-Kind:` value
    is flagged `check.work-kind-invalid`; a plan with a valid value (or NO Work-Kind at all, or the
    `grandfathered` sentinel admitted by planprio 17mox-xoc89 E-09) is silent.
    The vocabulary is the SHARED `backlog.KINDS` (imported, never forked). This is a plain
    metadata-enum check on the plan's OWN field, NOT a cross-tree dangling/reference check, so it runs
    in the plans-type content path (reached by both `aw check plans` and the `aw check all` fan-out,
    exactly once). Mirrors `check_plan_priority` line-for-line.
    """
    from agent_workflows import backlog as _backlog
    from agent_workflows import ipd_schema as _schema

    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(
        repo_root,
        "plans",
        include_untracked=include_untracked,
        include_retired=include_retired,
    ):
        st_obj, _ = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue
        value = _meta_single_token(
            (getattr(st_obj, "fields", None) or {}).get("work_kind")
        )
        if not value:
            continue  # absent Work-Kind is fine (optional)
        if value in _backlog.KINDS or value in (
            _schema.PLAN_WORK_KIND_GRANDFATHERED,
            _schema.PLAN_WORK_KIND_UNRESOLVED,
        ):
            continue
        id6 = _meta_declared_id6(st_obj) or p.stem
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _WORK_KIND_INVALID_RULE,
                    f"work kind not in {sorted(_backlog.KINDS)}: {value!r}",
                ),
                observed=f"Work-Kind: {value}",
                required=f"one of {sorted(_backlog.KINDS)} (or omit Work-Kind)",
                recovery=f"aw ipd set {id6} --work-kind <bug|feature|chore|security|followup>",
            )
        )
    return drift


_PLAN_DATE_FILENAME_MISMATCH_RULE = "check.plan-date-filename-mismatch"


def check_plan_date_filename_mismatch(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Validate that each clustered plan's filename date matches its own `- Date:` metadata.

    IPD 97wuv-qoh60 (from backlog 12hor-boh54).
    Fires only when:
    (1) the filename parses via artifact_naming.parse_clustered (clustered plan name);
    (2) AND the body carries an anchored ISO `- Date:` line, read via _plan_date_compact;
    (3) AND the two compact dates differ.
    Skips non-clustered names (owned by check.name-nonconformant) and missing or unparseable
    body dates (owned by IPD-M101 and IPD-M104).
    Self-consistency check on the single plan file: does not consult peer files, Set indexes,
    or cutover dates (no false-positive population exists; the rule is advisory 'info').
    """
    from agent_workflows import artifact_naming as _naming

    drift: List[_core.Drift] = []
    for p in _iter_type_files(
        repo_root,
        "plans",
        include_untracked=include_untracked,
        include_retired=include_retired,
    ):
        m = _naming.parse_clustered(p.name)
        if m is None:
            continue
        filename_date = m.group("date")
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        body_date = _plan_date_compact(text)
        if body_date is None:
            continue
        if filename_date == body_date:
            continue
        iso_body_date = f"{body_date[:4]}-{body_date[4:6]}-{body_date[6:]}"
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _PLAN_DATE_FILENAME_MISMATCH_RULE,
                    f"filename date {filename_date} disagrees with - Date: {iso_body_date}",
                    severity="info",
                ),
                observed=f"filename date {filename_date} != - Date: {iso_body_date}",
                required="clustered plan filename date must match its own - Date:",
                recovery=f"rename {p.name} to match - Date: or edit - Date: to match filename date",
            )
        )
    return drift


_PRIORITY_REQUIRED_RULE = "check.ipd-priority-required"
_WORK_KIND_REQUIRED_RULE = "check.ipd-work-kind-required"


def check_plan_priority_required(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Validate that plans at the ready-to-execute gate have Priority and Work-Kind (planprio 17mox-xoc89 E-04).

    Reads the SAME predicates as the lint gate (ipd_lint.check_plan_priority / check_plan_work_kind),
    so the checkpoint gate and the repo-wide sweep cannot drift apart.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema

    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(
        repo_root,
        "plans",
        include_untracked=include_untracked,
        include_retired=include_retired,
    ):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            st_obj = state_map.get(p.resolve())
        except OSError:
            st_obj = None
        if st_obj is None:
            st_obj = _resolve_plan_state_from_text(repo_root, text)
        from_read_text = False
        if st_obj is None:
            st_obj = _meta.read_text(text, record_type="ipd")
            from_read_text = True
        try:
            doc = _lint.parse(
                text, state=st_obj, _state_from_read_text=from_read_text, path=p
            )
        except Exception:
            continue
        status = doc.meta_fields.get("Status", "")
        if not _lint._scope_paths_gate_applies("author", status):
            continue
        blocking_prio, _ = _lint.check_plan_priority(doc, "author", None)
        id6 = _meta_declared_id6(st_obj) or p.stem
        for b in blocking_prio:
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(p),
                        _PRIORITY_REQUIRED_RULE,
                        b.message,
                    ),
                    observed=doc.meta_fields.get(_schema.META_PRIORITY, "absent"),
                    required="a priority (low|medium|high) or 'grandfathered'",
                    recovery=f"aw ipd set {id6} --priority <low|medium|high>",
                )
            )
        blocking_wk, _ = _lint.check_plan_work_kind(doc, "author", None)
        for b in blocking_wk:
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(p),
                        _WORK_KIND_REQUIRED_RULE,
                        b.message,
                    ),
                    observed=doc.meta_fields.get(_schema.META_WORK_KIND, "absent"),
                    required="a work kind (bug|feature|chore|security|followup) or 'grandfathered'",
                    recovery=f"aw ipd set {id6} --work-kind <bug|feature|chore|security|followup>",
                )
            )
    return drift


_REVIEW_DANGLING_RULE = "check.review-dangling"


def _review_subject_id_sets(repo_root: Path) -> Dict[str, set]:
    """The known-id6 set for each `Subject-Type`, keyed by the CLOSED vocabulary's own values.

    ONE place decides which tree a subject type resolves against (revsweep `63dan-juy45` E-03). Both
    entries query `artifact_meta` over `.ipd.md` / `.spec.md` records, so this helper adds no
    second "which ids exist" mechanism and, in particular, no `.aw/records/reviews` or specs-tree
    path literal of its own.

    A type in `review_findings.SUBJECT_TYPES` with no entry here would silently resolve against
    NOTHING and report every record of that type as dangling, so the mapping is asserted complete by
    a test rather than left to inspection.
    """
    from agent_workflows import artifact_meta as _meta

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        return {
            "ipd": {
                id6
                for _p, st in _meta_records_with_fields(
                    repo_root, "ipd", suffix=".ipd.md"
                )
                for id6 in (_meta_declared_id6(st),)
                if id6
            },
            "spec": {
                id6
                for _p, st in _meta_records_with_fields(
                    repo_root, "spec", suffix=".spec.md"
                )
                for id6 in (_meta_declared_id6(st),)
                if id6
            },
        }


@_with_scan_once
def check_review_dangling(repo_root: Path) -> List[_core.Drift]:
    """Flag a `.review.md` whose `- Subject-Id:` does not resolve to any artifact of its declared type.

    The cross-tree-reference sibling of `check.from-backlog-dangling`, but ADVISORY (`warning`): a
    review whose subject was deleted or superseded is untidy, not dangerous. It therefore rides the
    same full-sweep seam as the other dangling scans. Note `warning` does NOT mean "cannot fail
    anything": `artifact_core.drift_exit_code` exempts only `info`, so this rule can drive exit 1. What
    the severity buys is that NO LIFECYCLE GATE consumes it (no `aw ipd lint` checkpoint, no
    begin/finalize refusal, no dependency block).

    RESOLUTION IS TYPE-DIRECTED (revsweep `63dan-juy45` E-03, spec `52put-kuc22` R-03): the id6 is resolved
    against the tree named by `- Subject-Type:`, not against the plans tree unconditionally, which is
    what makes a spec review filable at all. The per-type id sets come from
    :func:`_review_subject_id_sets`.

    AN ABSENT OR UNKNOWN `Subject-Type` IS NOT THIS RULE'S BUSINESS, exactly as a missing subject id
    already was not: it is a PARSE ERROR the parser reports (`REV-M101`/`REV-M102`), and reporting it
    here as well would double-report one authoring mistake under an advisory rule id. Critically, this
    rule does NOT fall back to the plans tree for such a record, because a defaulted type is precisely
    how a migration bug would hide.

    Discovery goes through `review_findings.iter_review_files`, which resolves the tree via the ONE
    record-path authority (`record_producers.resolve_record_path`, registered by E-09). This function
    deliberately contains NO `.aw/records/reviews` path literal: a second hardcoded path is exactly
    the duplicate mechanism the house rules forbid.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import review_findings as _rf
    except Exception:
        return drift

    known_by_type = _review_subject_id_sets(repo_root)

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    for path in _rf.iter_review_files(repo_root):
        if _core.is_ignored_path(path, repo_root, ignored_dirs):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        raw_sid: Optional[str] = None
        raw_stype: Optional[str] = None
        first_lines = text.lstrip("\ufeff").splitlines()
        if first_lines and first_lines[0].strip() == "---":
            try:
                mirror = _meta.parse_review_mirror(text)
                raw_sid = _meta_single_token(mirror.get("subject"))
                raw_stype = _meta_single_token(mirror.get("subject_type"))
            except ValueError:
                raw_sid = None
                raw_stype = None
        else:
            st = _meta.read_text(text)
            raw_sid = _meta_single_token((st.fields or {}).get("subject_id"))
            raw_stype = _meta_single_token((st.fields or {}).get("subject_type"))
        if not raw_sid or not _ARTIFACT_ID_RE.fullmatch(raw_sid):
            continue  # a missing/malformed Subject-Id is the parser's diagnostic, not this rule's
        subject_type = raw_stype.lower() if raw_stype else ""
        known = known_by_type.get(subject_type)
        if known is None:
            # Absent or out-of-vocabulary type: the parser owns that complaint (see the docstring).
            # Deliberately NOT resolved against the plans tree as a fallback.
            continue
        subject_id = raw_sid
        if subject_id in known:
            continue
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(path),
                    _REVIEW_DANGLING_RULE,
                    f"Subject-Id {subject_id!r} does not resolve to any {subject_type}",
                ),
                observed=f"Subject-Id: {subject_id} (Subject-Type: {subject_type})",
                required=(
                    f"a Subject-Id matching an existing {subject_type}'s `- Id:`"
                ),
                recovery=(
                    "correct the Subject-Id to the reviewed artifact's id6 (or fix Subject-Type if "
                    "the wrong tree is being searched), or retire the review alongside the "
                    "artifact it reviewed"
                ),
            )
        )
    return drift


_DECISION_REF_DANGLING_RULE = "check.decision-ref-dangling"
_DECISION_HEADING_RE = _re.compile(r"(?m)^###[ \t]+(D\d+[a-z]*)\.")


def parse_decision_ids(path_or_root: Path | str) -> Set[str]:
    r"""Parse the set of decision ids defined by headings in DECISIONS.md.

    Parses ONLY headings matching `^### D\d+[a-z]*\.` (anchored multiline).
    Do NOT scan the body for bare tokens: a bare token scan matches other namespaces
    (e.g. `PR-D02`, `IPD-D701`, `D401`, `RR-...-D006`).

    Fails open (returns empty set) on missing or unreadable file.
    """
    target = Path(path_or_root)
    if target.is_dir():
        target = target / "DECISIONS.md"
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return set()
    return set(_DECISION_HEADING_RE.findall(text))


@_with_scan_once
def check_decision_ref_dangling(repo_root: Path) -> List[_core.Drift]:
    """Flag a Gate-Kind: decision ref that does not resolve to any heading in DECISIONS.md.

    Structural twin of `check.review-dangling` (advisory `warning`, whole-tree sweep, referential
    integrity invariant I-07). Consumed by no lifecycle gate, but will drive a nonzero check exit
    if findings occur since `artifact_core.drift_exit_code` exempts only `info`.

    Suppressed entirely when `DECISIONS.md` is absent: in a managed target repo `DECISIONS.md` does
    not exist, so resolving against an empty heading set would report every `decision` gate as dangling.
    An empty set of headings indicates that resolution is unavailable, so this sweep emits nothing.

    A malformed or absent Gate-Ref is skipped: that is `backlog.gate-ref-invalid` / `attention.gate-malformed`,
    and this rule deliberately avoids double-reporting the same defect.
    """
    drift: List[_core.Drift] = []
    repo_root = Path(repo_root)

    known_decision_ids = parse_decision_ids(repo_root)
    if not known_decision_ids:
        return drift

    try:
        from agent_workflows import attention_contract as _A
    except Exception:
        return drift

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import backlog as _backlog

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        # 1. Backlog items
        try:
            backlog_items = _meta_records_with_fields(
                repo_root,
                "backlog",
                suffix=".md",
                parent_dirs=frozenset(_backlog.STATUS_DIRS),
            )
        except Exception:
            backlog_items = []

        for path, st in backlog_items:
            fields = st.fields or {}
            if _meta_single_token(fields.get("gate_kind")) != "decision":
                continue
            raw_ref = fields.get("gate_ref")
            ref = str(raw_ref).strip() or None if raw_ref else None
            if not ref or not _A.validate_gate_ref("decision", ref):
                continue
            if ref not in known_decision_ids:
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            str(path),
                            _DECISION_REF_DANGLING_RULE,
                            f"Gate-Ref {ref!r} does not resolve to any heading in DECISIONS.md",
                        ),
                        observed=f"Gate-Kind: decision, Gate-Ref: {ref}",
                        required="a Gate-Ref matching an existing heading in DECISIONS.md (e.g. '### D...')",
                        recovery=(
                            f"correct Gate-Ref {ref!r} to a valid decision heading in DECISIONS.md, "
                            "or remove/update the gate"
                        ),
                    )
                )

        # 2. Specs
        try:
            spec_files = _meta_records_with_fields(repo_root, "spec", suffix=".md")
        except Exception:
            spec_files = []

        for path, st in spec_files:
            fields = st.fields or {}
            if _meta_single_token(fields.get("gate_kind")) != "decision":
                continue
            raw_ref = fields.get("gate_ref")
            ref = str(raw_ref).strip() or None if raw_ref else None
            if not ref or not _A.validate_gate_ref("decision", ref):
                continue
            if ref not in known_decision_ids:
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            str(path),
                            _DECISION_REF_DANGLING_RULE,
                            f"Gate-Ref {ref!r} does not resolve to any heading in DECISIONS.md",
                        ),
                        observed=f"Gate-Kind: decision, Gate-Ref: {ref}",
                        required="a Gate-Ref matching an existing heading in DECISIONS.md (e.g. '### D...')",
                        recovery=(
                            f"correct Gate-Ref {ref!r} to a valid decision heading in DECISIONS.md, "
                            "or remove/update the gate"
                        ),
                    )
                )

    return drift


_GATE_REF_DANGLING_RULE = "check.gate-ref-dangling"
_GATE_REF_DISCHARGED_RULE = "check.gate-ref-discharged"


class GateRefResolution(NamedTuple):
    """Result of resolving a typed gate reference against in-tree targets."""

    verdict: str  # "resolved" | "unresolved" | "unknown"
    route: Optional[str] = None  # "path" | "id6" | None
    record_type: Optional[str] = None  # e.g. "plans", "backlog", "specs"
    status: Optional[str] = None  # native status, e.g. "executed", "parked"
    path: Optional[str] = None  # target repo-relative path or file path


def resolve_gate_ref(
    repo_root: Path,
    kind: str,
    ref: str,
    index: Optional[_DepIndex] = None,
) -> GateRefResolution:
    """Resolve a typed gate reference against its in-tree target.

    Resolution order (gateresolve 43qoz-poy43 E-01):
    1. FIRST probe the ref as a repo-relative path (with any `#anchor` stripped),
       contained strictly within repo_root.
    2. SECOND resolve the ref as an artifact id6 through the dependency index.

    Guards:
    (a) Path containment: `_TODO_ID_RE` admits `..` so a bare path probe could escape
        repo_root; the path route is accepted only when the resolved candidate is
        contained within repo_root and exists. Otherwise it falls through to the id6 route.
    (b) Empty index: `build_dependency_index` swallows inventory exceptions returning an
        empty index. On an empty index, an id6 ref returns "unknown", never "unresolved".
    (c) Artifact-ID shape vs foreign namespace: a `todo` ref that is neither an in-repo path nor
        artifact-ID-shaped (artifact_core.ARTIFACT_ID_RE) returns "unknown", not "unresolved", preserving
        managed-repo portability. An `artifact` ref is declared a path, so an artifact ref
        that is neither an in-repo path nor an id6 returns "unresolved".
    """
    if kind not in ("artifact", "todo"):
        return GateRefResolution("unknown")

    root_resolved = Path(repo_root).resolve()
    clean_ref = ref.split("#", 1)[0]

    # 1. Path probe (logical `.aw/records/...` contained within records_root, else contained within repo_root)
    if clean_ref.startswith(".aw/records/"):
        try:
            from agent_workflows.project_context import project_records_dir

            records_root = project_records_dir(root_resolved).resolve()
            tail = clean_ref[len(".aw/records/") :]
            candidate = (records_root / tail).resolve()
            if (
                candidate.is_relative_to(records_root)
                and candidate != records_root
                and candidate.exists()
            ):
                return GateRefResolution(
                    "resolved",
                    route="path",
                    path=".aw/records/"
                    + candidate.relative_to(records_root).as_posix(),
                )
        except (ValueError, OSError, RuntimeError):
            pass
    else:
        try:
            candidate = (root_resolved / clean_ref).resolve()
            if (
                candidate.is_relative_to(root_resolved)
                and candidate != root_resolved
                and candidate.exists()
            ):
                rel_path = candidate.relative_to(root_resolved).as_posix()
                return GateRefResolution("resolved", route="path", path=rel_path)
        except (ValueError, OSError, RuntimeError):
            pass

    # 2. Id6 route via dependency index
    if index is None:
        index = build_dependency_index(repo_root)

    is_id6 = bool(_ARTIFACT_ID_RE.match(clean_ref))

    hits = index.owners.get(clean_ref, [])
    if hits:
        rec_type, status, target_path = hits[0]
        return GateRefResolution(
            "resolved",
            route="id6",
            record_type=rec_type,
            status=status,
            path=target_path,
        )

    # Guard (b): If index is empty, an id6 ref is unknown, not unresolved
    if not index.owners and is_id6:
        return GateRefResolution("unknown")

    # Guard (c): For kind == "todo", non-id6 refs that did not resolve as in-repo path are unknown
    if kind == "todo":
        if not is_id6:
            return GateRefResolution("unknown")
        return GateRefResolution("unresolved")

    # For kind == "artifact":
    return GateRefResolution("unresolved")


def _iter_live_gate_carriers(
    repo_root: Path,
) -> Iterable[Tuple[Path, str, str]]:
    """Enumerate (path, gate_kind, gate_ref) for live gate carriers.

    Considers ONLY:
    - Backlog items at status 'blocked'
    - Specs at status 'deferred'

    Filters out:
    - Gate-Kind values other than 'artifact' and 'todo'
    - Absent or invalid Gate-Ref values (per validate_gate_ref)
    """
    try:
        from agent_workflows import attention_contract as _A
    except Exception:
        return

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import backlog as _backlog

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        # 1. Backlog items at status "blocked"
        try:
            backlog_items = _meta_records_with_fields(
                repo_root,
                "backlog",
                suffix=".md",
                parent_dirs=frozenset(_backlog.STATUS_DIRS),
            )
        except Exception:
            backlog_items = []

        for path, st in backlog_items:
            if st.status != "blocked":
                continue
            fields = st.fields or {}
            kind = _meta_single_token(fields.get("gate_kind"))
            if kind not in ("artifact", "todo"):
                continue
            raw_ref = fields.get("gate_ref")
            ref = str(raw_ref).strip() or None if raw_ref else None
            if not ref or not _A.validate_gate_ref(kind, ref):
                continue
            yield path, kind, ref

        # 2. Specs at status "deferred"
        try:
            spec_files = _meta_records_with_fields(repo_root, "spec", suffix=".md")
        except Exception:
            spec_files = []

        for path, st in spec_files:
            if st.status != "deferred":
                continue
            fields = st.fields or {}
            kind = _meta_single_token(fields.get("gate_kind"))
            if kind not in ("artifact", "todo"):
                continue
            raw_ref = fields.get("gate_ref")
            ref = str(raw_ref).strip() or None if raw_ref else None
            if not ref or not _A.validate_gate_ref(kind, ref):
                continue
            yield path, kind, ref


@_with_scan_once
def check_gate_ref_dangling(
    repo_root: Path,
    index: Optional[_DepIndex] = None,
) -> List[_core.Drift]:
    """Flag a Gate-Kind: artifact or todo ref that resolves to neither a path nor an id6.

    Registered `error` with invariant I-07 (matching check.from-backlog-dangling and
    check.from-spec-dangling). Asymmetry with check.decision-ref-dangling (warning): acceptable
    because DECISIONS.md is a repo-local markdown log that may be legitimately incomplete,
    whereas an id6 or path ref resolves against the artifact inventory authority.

    Skips:
    - Kinds other than 'artifact' and 'todo' ('decision' is owned by check.decision-ref-dangling).
    - Absent or malformed Gate-Ref values (avoid double-reporting with parser diagnostics).
    - Non-live carriers (only backlog items at 'blocked' and specs at 'deferred' are considered).
    - Helper verdicts of 'unknown' (e.g. empty index or foreign TODO-id namespace).
    """
    drift: List[_core.Drift] = []
    repo_root = Path(repo_root)

    try:
        pass
    except Exception:
        return drift

    if index is None:
        index = build_dependency_index(repo_root)

    for path, kind, ref in _iter_live_gate_carriers(repo_root):
        resolution = resolve_gate_ref(repo_root, kind, ref, index=index)
        if resolution.verdict == "unresolved":
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(path),
                        _GATE_REF_DANGLING_RULE,
                        f"Gate-Ref {ref!r} does not resolve to any in-tree path or artifact id6",
                    ),
                    observed=f"Gate-Kind: {kind}, Gate-Ref: {ref}",
                    required="a Gate-Ref resolving to a repo-relative path or an inventoried artifact id6",
                    recovery=(
                        f"correct Gate-Ref {ref!r} to an existing repo-relative path or valid artifact id6, "
                        "or remove/update the gate"
                    ),
                )
            )

    return drift


@_with_scan_once
def check_gate_ref_discharged(
    repo_root: Path,
    index: Optional[_DepIndex] = None,
) -> List[_core.Drift]:
    """Flag a Gate-Ref whose target resolves in the artifact inventory but is no longer live.

    Registered `warning` with invariant I-07. Liveness is determined exclusively via
    attention_contract.class_of(record_type, status): target classes 'done' and 'parked'
    are flagged as discharged.

    Skips:
    - Path-route targets (a path has no status and is never judged discharged).
    - Targets whose (record_type, status) raises in class_of (treated as unknown).
    - Unresolved or unknown gate refs (handled or skipped by check.gate-ref-dangling).
    - Non-live carriers (only backlog items at 'blocked' and specs at 'deferred').
    """
    drift: List[_core.Drift] = []
    repo_root = Path(repo_root)

    try:
        from agent_workflows import attention_contract as _A
    except Exception:
        return drift

    if index is None:
        index = build_dependency_index(repo_root)

    for path, kind, ref in _iter_live_gate_carriers(repo_root):
        resolution = resolve_gate_ref(repo_root, kind, ref, index=index)
        if resolution.verdict == "resolved" and resolution.route == "id6":
            if resolution.record_type and resolution.status:
                try:
                    cls = _A.class_of(resolution.record_type, resolution.status)
                except Exception:
                    cls = None
                if cls in ("done", "parked"):
                    drift.append(
                        enrich_drift(
                            _core.Drift(
                                str(path),
                                _GATE_REF_DISCHARGED_RULE,
                                f"Gate-Ref {ref!r} resolves to {resolution.record_type} target with status {resolution.status!r} (class {cls!r})",
                            ),
                            observed=f"Gate-Kind: {kind}, Gate-Ref: {ref} -> {resolution.record_type} {resolution.status} ({cls})",
                            required="a gate whose referent is active or ready, or remove/update the gate if the blocker is resolved",
                            recovery=(
                                f"unblock carrier or repoint Gate-Ref {ref!r} to an active blocker; "
                                f"target is currently {resolution.status} ({cls})"
                            ),
                        )
                    )

    return drift


_SPEC_REVIEW_ATTESTATION_RULE = "check.spec-review-unattested"


@_with_scan_once
def check_spec_review_attestation(repo_root: Path) -> List[_core.Drift]:
    """Flag a spec CURRENTLY at `- Status: reviewed` with no conforming review record.

    revsweep `27xuw-yag50` E-04, spec `52put-kuc22` R-11/R-12. The setter half refuses the TRANSITION; this half
    catches a spec that reached `reviewed` some OTHER way - a hand edit, an import, a pre-toolkit
    file - because a gate that only guards the front door leaves the window open. Both halves consult
    the SAME predicate (`review_findings.review_attestation_missing`), which is what R-12 requires and
    what keeps the refusal a user meets and the finding a check reports from disagreeing about one spec.

    SCOPED TO `reviewed` AND NOTHING ELSE, which is also what makes grandfathering FREE rather than
    configured (`27xuw-yag50` DECISION D2). `reviewed` is a TRANSIENT state on the way to `approved`, and
    measured at implementation NO spec in this repository sat there: the census was 15 `implemented`,
    5 `approved`, 2 `draft`, 2 `deferred`, 1 `to-review`, 1 `superseded`, 1 `implementing`. So the 20
    pre-existing `approved`/`implemented` specs - none of which has a review record and none of which
    ever will - are outside this rule BY CONSTRUCTION, with no cutover date to maintain. A rule keyed on
    "has this spec ever been reviewed" would instead have flagged all 20 and retroactively invalidated
    most of the specs tree, which R-13 forbids.

    `error` rather than the advisory severity its `check.review-dangling` neighbour carries, and the
    difference is deliberate: a stale review is untidy leftover data nothing reads, whereas a spec
    claiming `reviewed` with no review is a FALSE LIFECYCLE CLAIM on the artifact that authorizes plans.
    That is the invariant class I-03 (lifecycle-status authority) covers.

    Never raises: an unreadable specs or reviews tree yields no findings, because a crashing check is a
    disabled check.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import review_findings as _rf
        from agent_workflows import selectors as _selectors
    except Exception:
        return drift

    with _selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        return _check_spec_review_attestation_impl(repo_root, _rf)


def _check_spec_review_attestation_impl(repo_root: Path, _rf: Any) -> List[_core.Drift]:
    drift: List[_core.Drift] = []
    try:
        spec_rows = _meta_records_with_fields(repo_root, "spec", suffix=".spec.md")
    except Exception:
        return drift

    for path, st in spec_rows:
        if (st.status or "").lower() != "reviewed":
            continue
        id6 = _meta_declared_id6(st) or ""
        try:
            missing = _rf.review_attestation_missing(repo_root, id6, "spec")
        except Exception:
            continue
        if missing is None:
            continue
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(path),
                    _SPEC_REVIEW_ATTESTATION_RULE,
                    f"spec is `reviewed` but {missing}",
                ),
                observed="- Status: reviewed with no conforming review record",
                # Deliberately describes the record by its FIELDS, not by a reviews-tree path. A path
                # string here would be a second hardcoded reviews location (the anti-duplication guard
                # `tests/test_review_findings.py::test_no_hardcoded_reviews_path_in_check_engine`
                # was a code pin removed in `80db6750c` under P16; the file was deleted in `19313eed`). The
                # authority for WHERE reviews live stays `review_findings.review_dirs`.
                required=(
                    "a `*.review.md` in the repository's reviews tree that PARSES and carries "
                    "`- Subject-Id: <this spec's id6>` plus `- Subject-Type: spec`"
                ),
                recovery=(
                    "run the spec review (`/aw-spec-review <spec>`) to produce the record, or return the "
                    'spec to `to-review` with `aw specs set to-review <id6> --message "review not '
                    'recorded"` so the attested transition can be performed properly'
                ),
            )
        )
    return drift


_FROM_SPEC_DANGLING_RULE = "check.from-spec-dangling"


def known_plan_ids(repo_root: Path) -> Set[str]:
    """Return the set of known plan id6s across the repository.

    Unions declared plan IDs from `_meta_records_with_fields(repo_root, "ipd")` with
    declared IDs extracted from `(path, text)` pairs yielded by `_iter_plan_ipds(repo_root)`.
    """
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    known: Set[str] = set()
    for _p, st in _meta_records_with_fields(repo_root, "ipd"):
        id6 = _meta_declared_id6(st)
        if id6:
            known.add(id6)
    try:
        for _p, text in _iter_plan_ipds(repo_root):
            id6 = _meta_declared_id6(_meta.read_text(text, record_type="ipd"))
            if id6:
                known.add(id6)
    except Exception:
        pass
    return known


def known_spec_ids(repo_root: Path) -> Set[str]:
    """Return the set of known spec id6s across the repository.

    The known-id set is the UNION of two existing authorities, and the union is load-bearing rather
    than belt-and-braces (measured in `check_from_spec_dangling`): `_iter_spec_records` walks the
    in-tree `.aw/records/specs` / `.agents/specs` trees, while `specs._existing_spec_ids` goes through
    `record_producers.resolve_record_read_paths`, which in an EXTERNALLY-REDIRECTED project resolves
    to a path outside the repo entirely. Verified on a scratch repo: the resolver returned only
    `~/.aw/projects/<slug>/records/specs` and `_existing_spec_ids` was therefore EMPTY while the
    in-tree spec plainly existed, which made a perfectly valid link look dangling. Consulting either
    source alone yields false positives on some real layout; the union yields them on neither.
    """
    repo_root = Path(repo_root)
    known: Set[str] = set()
    for _p, st in _meta_records_with_fields(repo_root, "spec", suffix=".spec.md"):
        id6 = _meta_declared_id6(st)
        if id6:
            known.add(id6)
    try:
        from agent_workflows import specs as _specs

        known |= _specs._existing_spec_ids(repo_root)
    except Exception:
        # Fail SAFE: a resolver failure must not turn every valid link into a finding. The in-tree
        # scan above already stands on its own; this only widens the set.
        pass
    return known


@_with_scan_once
def check_from_spec_dangling(repo_root: Path) -> List[_core.Drift]:
    """Flag a plan (or spec) whose `- From-Spec:` does not resolve to an existing spec id6.

    detrun Order 22qur-peh16 (spec 76hik-sih74): the SPEC-side sibling of `releases.check_from_backlog`, and the
    value-validation half of the `META_FROM_SPEC` schema recognition. The schema layer deliberately
    only stops the IPD-M103 "unknown field" error; whether the id6 actually resolves is a CROSS-TREE
    reference question, so it lives here on the same full-sweep seam as `check.from-backlog-dangling`,
    `check.blocks-release-dangling`, and `check.review-dangling`.

    `error`, matching `check.from-backlog-dangling` rather than the advisory `check.review-dangling`,
    and the difference is deliberate. A stale review is untidy leftover data that nothing downstream
    reads. A `From-Spec` link is LOAD-BEARING provenance: AGENTS.md makes a spec an "equally valid gate
    carrier" for a release gate, so a `From-Spec` pointing at nothing is a broken handoff claim of
    exactly the kind its `From-Backlog` twin already errors on. Severity parity between the two
    carriers of one handoff is the point.

    Discovery reuses the existing `_iter_plan_ipds` / `_iter_spec_records` iterators. This function
    contains NO new spec-id scanner and NO second spec-path literal: a second mechanism for "which
    spec ids exist" is precisely the drift GUIDING_PRINCIPLES P8 forbids.

    The known-id set is the UNION of two existing authorities, and the union is load-bearing rather
    than belt-and-braces (measured, not assumed): `_iter_spec_records` walks the in-tree
    `.aw/records/specs` / `.agents/specs` trees, while `specs._existing_spec_ids` goes through
    `record_producers.resolve_record_read_paths`, which in an EXTERNALLY-REDIRECTED project resolves
    to a path outside the repo entirely. Verified on a scratch repo: the resolver returned only
    `~/.aw/projects/<slug>/records/specs` and `_existing_spec_ids` was therefore EMPTY while the
    in-tree spec plainly existed, which made a perfectly valid link look dangling. Consulting either
    source alone yields false positives on some real layout; the union yields them on neither.

    Unresolvable-either-way is the only reported case, which is the correct bias for an `error` rule:
    over-reporting here would block commits on valid links.

    Scanned on plans AND specs for the same symmetry reason `check_from_backlog` scans both: the link's
    primary home is a plan, but tolerating it anywhere keeps one rule instead of two.
    """
    drift: List[_core.Drift] = []
    known = known_spec_ids(repo_root)
    if not known:
        # No spec identity is discoverable at all (no specs tree, or an unreadable one). We cannot
        # distinguish a dangling link from an invisible spec corpus, so report nothing rather than
        # flag every link in the repo. Same fail-safe posture as the sibling dangling scans.
        return drift

    for meta_type, suffix in (("ipd", ".ipd.md"), ("spec", ".spec.md")):
        for path, st in _meta_records_with_fields(repo_root, meta_type, suffix=suffix):
            target = _meta_single_token((st.fields or {}).get("from_spec"))
            if not target:
                continue
            if _S.source_link_is_absent(target):
                continue
            if target in known:
                continue
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(path),
                        _FROM_SPEC_DANGLING_RULE,
                        f"From-Spec {target!r} does not resolve to a spec",
                    ),
                    observed=f"From-Spec: {target}",
                    required="a From-Spec matching an existing spec's `- Id:`",
                    recovery=(
                        "correct the From-Spec to the source spec's id6 (`aw find specs` to look it "
                        "up), or drop the field if this plan did not graduate from a spec"
                    ),
                )
            )
    return drift


# --------------------------------------------------------------------------------------
# IPD 40qad-ked18 (backlog 11kiv-koz61): flag a pending plan citing a known spec without carrying
# - From-Spec: and provide the --from-spec setter.

_PLAN_SPEC_LINK_MISSING_RULE = "check.plan-spec-link-missing"

# IPD 42tuz-wuf50 E-01: explicit "no spec source" sentinels that silence check.plan-spec-link-missing.
# `unresolved` is deliberately excluded because it is the scaffold's placeholder for "not decided
# yet" (ipd_authoring._AUTHORING_PLACEHOLDERS), so treating it as an answer would turn the nudge's
# main target into a false negative.
PLAN_SPEC_LINK_NO_SOURCE_SENTINELS: FrozenSet[str] = frozenset({"-", "none"})


_FENCE_OPEN_RE = _re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_ATX_HEADING_RE = _re.compile(r"^(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")


def _extract_markdown_sections(text: str, section_names: Tuple[str, ...]) -> List[str]:
    """Return body text lines under matching ``## <Name>`` headings, skipping fenced code blocks."""
    wanted = {name.strip().lower() for name in section_names}
    chunks: List[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    capturing = False
    current: List[str] = []

    for line in text.replace("\r\n", "\n").split("\n"):
        if in_fence:
            stripped = line.lstrip(" \t")
            if stripped.startswith(fence_char * fence_len) and stripped.rstrip(
                " \t"
            ) == fence_char * len(stripped.rstrip(" \t")):
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
        m_fence = _FENCE_OPEN_RE.match(line)
        if m_fence is not None:
            marker = m_fence.group(1)
            in_fence = True
            fence_char = marker[0]
            fence_len = len(marker)
            continue
        m_head = _ATX_HEADING_RE.match(line)
        if m_head is not None:
            level = len(m_head.group(1))
            title = m_head.group(2).strip().lower()
            if level == 2 and title in wanted:
                if current:
                    chunks.append("\n".join(current))
                    current = []
                capturing = True
                continue
            if level <= 2:
                if current:
                    chunks.append("\n".join(current))
                    current = []
                capturing = False
                continue
        if capturing:
            current.append(line)

    if current:
        chunks.append("\n".join(current))
    return chunks


def parse_cited_spec_ids(
    plan_text: str, known_spec_ids: Iterable[str], *, state: Any = None
) -> List[str]:
    """Return ordered, deduplicated spec id6s cited in Concern/Scope/Scope-Paths bullets,
    ``## Concern``/``## Scope`` body sections, and log-stored ``scope_paths``.

    Pure function (IPD 40qad-ked18 E-03 / PR-502; extended in IPD 53fon-jax57 for metadata-v2 plans).
    Consumes legacy bullets via ``artifact_meta.read_multiline_bullets``, scans ``## Concern`` and
    ``## Scope`` Markdown body sections while respecting fenced code blocks, and reads
    ``state.fields.get("scope_paths")`` (list or str) when ``state`` is provided.
    Filters candidate canonical artifact ID tokens (via ``artifact_core.iter_artifact_ids_in_text``)
    against ``known_spec_ids``.
    """
    known = set(known_spec_ids)
    if not known:
        return []

    from agent_workflows import artifact_meta as _meta

    chunks: List[str] = list(
        _meta.read_multiline_bullets(plan_text, ("Concern", "Scope", "Scope-Paths"))
    )
    chunks.extend(_extract_markdown_sections(plan_text, ("Concern", "Scope")))
    if state is not None:
        raw_sp = (getattr(state, "fields", None) or {}).get("scope_paths")
        if isinstance(raw_sp, list):
            chunks.append("\n".join(str(item) for item in raw_sp))
        elif isinstance(raw_sp, str) and raw_sp.strip():
            chunks.append(raw_sp)

    joined = "\n".join(chunks)
    cited: List[str] = []
    for tok in _core.iter_artifact_ids_in_text(joined):
        if tok in known and tok not in cited:
            cited.append(tok)
    return cited


def _scope_entry_targets_spec_file(pattern: str, spec_file: str, spec_id: str) -> bool:
    """Return True when a Scope-Paths entry specifically targets ``spec_file``.

    Uses ``ipd_lifecycle._scope_match`` for glob evaluation while rejecting broad
    directory-bounded entries (``dir/``, ``dir/**``, bare directory prefixes) and
    catch-all filename wildcards (such as ``.aw/records/specs/**/*.spec.md``) that do
    not target the cited specification.
    """
    from agent_workflows import ipd_lifecycle as _life

    pat_norm = pattern.strip().replace("\\", "/")
    spec_norm = spec_file.strip().replace("\\", "/")
    if not pat_norm or not spec_norm:
        return False
    if pat_norm.endswith("/") or pat_norm.endswith("/**"):
        return False
    if not any(ch in pat_norm for ch in "*?["):
        return pat_norm == spec_norm
    if not _life._scope_match(spec_norm, pat_norm):
        return False
    pat_base = pat_norm.rsplit("/", 1)[-1]
    spec_base = spec_norm.rsplit("/", 1)[-1]
    if not any(ch in pat_base for ch in "*?["):
        return pat_base == spec_base
    return spec_id in set(_core.iter_artifact_ids_in_text(pat_base))


@_with_scan_once
def check_plan_spec_link_missing(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Pending-scoped advisory rule flagging a pending plan citing a known spec without From-Spec.

    IPD 40qad-ked18 E-04 / PR-501; amended by IPD 42tuz-wuf50 and IPD 53fon-jax57.
    Flags a plan in a `pending/` lane whose `- Concern:`, `- Scope:`, `- Scope-Paths:`,
    `## Concern`, `## Scope`, or log-stored `scope_paths` cites a resolvable spec id6 while
    carrying neither a valid `- From-Spec:` link, an explicit "no spec source" sentinel (`none`
    or `-`), nor an edit of that spec in its `Scope-Paths`.
    Pending-scoping ensures historical records (executed/superseded) are never examined, while keeping
    the advisory nudge visible on `aw check plans` throughout the plan's authoring/review lifecycle.
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    known = known_spec_ids(repo_root)
    if not known:
        # No spec identity is discoverable at all (fail SAFE).
        return drift

    from agent_workflows import ipd_schema as _ipd_schema

    spec_files_by_id6: Dict[str, Set[str]] = {}
    resolved_root = repo_root.resolve()
    for sp, st in _meta_state_map(repo_root, "spec").items():
        if not sp.name.endswith(".spec.md"):
            continue
        sid = _meta_declared_id6(st)
        if sid:
            try:
                rel = sp.resolve().relative_to(resolved_root).as_posix()
            except (ValueError, OSError):
                rel = sp.as_posix()
            spec_files_by_id6.setdefault(sid, set()).add(rel)

    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        st_obj, text = _meta_state_for_cached_path(p, state_map)
        if st_obj is None:
            continue

        # Check existing From-Spec (E-01: skip explicit "none" or "-")
        raw_fs = (st_obj.fields or {}).get("from_spec")
        if raw_fs is not None:
            raw_target = str(raw_fs)
            cleaned_target = raw_target.strip().strip("\"'").strip().lower()
            if cleaned_target in PLAN_SPEC_LINK_NO_SOURCE_SENTINELS:
                continue
            if not _ipd_schema.source_link_is_absent(raw_target):
                # Valid edge already present
                continue

        if text is None:
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue

        cited = parse_cited_spec_ids(text, known, state=st_obj)
        if not cited:
            continue

        # Drop each cited specification ID whose concrete file is targeted by a Scope-Paths
        # entry (exact path or spec-targeted glob).
        sp_raw = (st_obj.fields or {}).get("scope_paths")
        if sp_raw is None:
            sp_raw = _declared_bullet_fields(text).get("scope_paths")
        if sp_raw is not None:
            if isinstance(sp_raw, list):
                sp_joined = ", ".join(str(x).strip() for x in sp_raw if str(x).strip())
                parsed_paths, _is_gf, _errs = (
                    _ipd_schema.parse_scope_paths(sp_joined)
                    if sp_joined
                    else ([], False, [])
                )
            elif isinstance(sp_raw, str):
                parsed_paths, _is_gf, _errs = _ipd_schema.parse_scope_paths(sp_raw)
            else:
                parsed_paths = []
            if parsed_paths:
                cited = [
                    tok
                    for tok in cited
                    if not any(
                        _scope_entry_targets_spec_file(pat, spec_file, tok)
                        for spec_file in spec_files_by_id6.get(tok, ())
                        for pat in parsed_paths
                    )
                ]
                if not cited:
                    continue

        id6 = _meta_declared_id6(st_obj) or p.stem
        cited_str = ", ".join(cited)
        recovery = (
            f"link it (aw ipd set {id6} --from-spec {cited[0]}), "
            "write '- From-Spec: none' in front matter by hand if not produced from a spec "
            "(aw ipd set --from-spec none is refused as an unresolvable spec id, and --from-spec - removes the line), "
            "or list the spec's file in - Scope-Paths: if editing it"
        )

        drift.append(
            enrich_drift(
                _core.Drift(
                    str(p),
                    _PLAN_SPEC_LINK_MISSING_RULE,
                    f"plan cites spec {cited_str} in front matter without carrying - From-Spec:",
                    severity="info",
                ),
                observed=f"cites {cited_str} in front matter with no - From-Spec: edge",
                required=(
                    f"- From-Spec: {cited[0]}, '- From-Spec: none' if not produced from a spec, "
                    "or the cited spec's file in - Scope-Paths: if editing it"
                ),
                recovery=recovery,
            )
        )
    return drift


# --------------------------------------------------------------------------------------
# IPD 29sik-ruh52 (backlog 13fem-tun57): cross-check a spec's acceptance criteria against the
# coverage of the plan Set implementing it.

_SPEC_CRITERIA_UNCOVERED_RULE = "check.spec-criteria-uncovered"

_SPEC_HEADING_RE = _re.compile(r"^(#{2,})\s+(.*)$")
_CRITERION_SHAPE_BOLD_RE = _re.compile(r"^\s*-\s+\*\*([A-Za-z][0-9A-Za-z_-]*)\*\*")
_CRITERION_SHAPE_ENUM_RE = _re.compile(r"^\s*(?:-\s+)?([A-Za-z][0-9A-Za-z_-]*)\.\s+")
_CRITERION_SHAPE_TABLE_RE = _re.compile(r"^\s*\|\s*([A-Za-z][0-9A-Za-z_-]+?)\s*\|")


def parse_spec_acceptance_criteria(spec_text: str) -> List[str]:
    """Parse prefixed acceptance criteria ids from a spec's acceptance section.

    Match the heading case-insensitively on the substring `acceptance` at any `##`+ depth,
    excluding a heading containing `non-goal`, and close the section on the next heading at
    the same or shallower depth.

    Recognizes four row shapes with letter-prefixed ids containing at least one digit:
    (1) bold bullet: `- **A12b** ...`
    (2) bare enumerated: `A5. ...`
    (3) leading table cell: `| AC-1 | ...`
    (4) dash-plus-enumerated: `- A1. ...`
    Excludes bare-digit ids (e.g. `1.`, `2.`) to prevent incidental prose false-matches (F-02).
    Returns an ordered, deduplicated list of criterion ids.
    """
    lines = spec_text.splitlines()
    in_acc = False
    depth = 0
    ids: List[str] = []

    for line in lines:
        mh = _SPEC_HEADING_RE.match(line)
        if mh:
            d = len(mh.group(1))
            title = mh.group(2)
            if in_acc and d <= depth:
                in_acc = False
            if (
                not in_acc
                and "acceptance" in title.lower()
                and "non-goal" not in title.lower()
            ):
                in_acc = True
                depth = d
                continue
        if in_acc:
            m1 = _CRITERION_SHAPE_BOLD_RE.match(line)
            m24 = _CRITERION_SHAPE_ENUM_RE.match(line)
            m3 = _CRITERION_SHAPE_TABLE_RE.match(line)
            cand = None
            if m1:
                cand = m1.group(1)
            elif m24:
                cand = m24.group(1)
            elif m3:
                c = m3.group(1).strip()
                if not _re.match(r"^-+$", c) and c.lower() not in (
                    "id",
                    "criterion",
                    "item",
                ):
                    cand = c
            if cand and any(ch.isdigit() for ch in cand):
                ids.append(cand)

    return list(dict.fromkeys(ids))


def extract_plan_validation_space(plan_text: str) -> str:
    """Extract the fence-aware coverage search space from a plan document.

    Union of:
    - Every V-* leaf's text and indented subfield values
    - The structural body lines of the `## Required tests / validation` section
    """
    from agent_workflows import ipd_lint, ipd_schema

    parts: List[str] = []
    try:
        doc = ipd_lint.parse(plan_text)
        for leaf in doc.valid_leaves:
            if leaf.text:
                parts.append(leaf.text)
            for val in leaf.fields.values():
                if val:
                    parts.append(val)
    except Exception:
        pass

    try:
        struct = ipd_lint._structural_lines(plan_text)
        in_req = False
        for _lno, raw in struct:
            mh = ipd_lint._H2_RE.match(raw)
            if mh:
                if in_req:
                    in_req = False
                if mh.group(1).strip() == ipd_schema.H_REQUIRED_TESTS:
                    in_req = True
                    continue
            if in_req:
                parts.append(raw)
    except Exception:
        pass

    return "\n".join(parts)


@_with_scan_once
def check_spec_criteria_uncovered(
    repo_root: Path,
    include_untracked: bool = False,
    include_retired: bool = False,
) -> List[_core.Drift]:
    """Cross-check spec acceptance criteria against the validation coverage of the plan Set implementing it.

    IPD 29sik-ruh52 (backlog 13fem-tun57). Emits AT MOST ONE Drift per spec, at severity `info`.
    Applies the namespace-in-use gate (E-03): if 0 criteria are matched, emits nothing.
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []

    specs: Dict[str, Path] = {}
    for path, st in _meta_records_with_fields(repo_root, "spec", suffix=".spec.md"):
        mid = _meta_declared_id6(st)
        if mid:
            specs[mid] = path

    plans_by_spec: Dict[str, List[Path]] = {}
    for path, st in _meta_records_with_fields(repo_root, "ipd", suffix=".ipd.md"):
        target = _meta_single_token((st.fields or {}).get("from_spec"))
        if not target:
            continue
        if _S.source_link_is_absent(target):
            continue
        plans_by_spec.setdefault(target, []).append(path)

    for spec_id6 in sorted(specs):
        linked_plans = plans_by_spec.get(spec_id6)
        if not linked_plans:
            continue

        spec_path = specs[spec_id6]
        try:
            spec_text = spec_path.read_text(encoding="utf-8")
        except OSError:
            continue
        criteria = parse_spec_acceptance_criteria(spec_text)
        if not criteria:
            continue

        search_spaces = []
        for p in linked_plans:
            try:
                p_text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            search_spaces.append(extract_plan_validation_space(p_text))
        combined_space = "\n".join(search_spaces)

        matched: List[str] = []
        uncovered: List[str] = []
        for cid in criteria:
            pat = _re.compile(rf"(?<![0-9A-Za-z-]){_re.escape(cid)}(?![0-9A-Za-z])")
            if pat.search(combined_space):
                matched.append(cid)
            else:
                uncovered.append(cid)

        # NAMESPACE-IN-USE GATE (IPD 29sik-ruh52 E-03, finding F-04):
        # When ZERO criteria of the spec are matched anywhere in the linked plans' search space,
        # emit NOTHING for this spec. A plan Set citing a foreign or alternate id namespace (e.g.
        # citing requirement ids `R-*` instead of criterion ids `A-*`, or constraint ids `C<n>`
        # instead of `AC-*`) is reporting-silent rather than reported as wholly uncovered.
        #
        # ACCEPTED FALSE NEGATIVE: The cost of this gate is that a Set that legitimately names NO
        # criterion at all (e.g. 98pix-dor86 from the motivating review) is also silent. This is accepted
        # permanently because the alternative is a rule whose every live finding is a false positive
        # (spec 52put-kuc22 and the artifact-metadata-storage spec since superseded by 45xew-rij49 are the ONLY reported specs at HEAD without this gate, both namespace
        # mismatches).
        if not matched:
            continue

        if uncovered:
            shown = uncovered[:5]
            more = len(uncovered) - len(shown)
            more_suffix = f" (and {more} more)" if more > 0 else ""
            unit = "criterion" if len(uncovered) == 1 else "criteria"
            detail = (
                f"{len(uncovered)} {unit} uncovered: {', '.join(shown)}{more_suffix}"
            )
            while len(shown) > 1 and len(detail) >= 60:
                shown = shown[:-1]
                more = len(uncovered) - len(shown)
                more_suffix = f" (and {more} more)" if more > 0 else ""
                detail = f"{len(uncovered)} {unit} uncovered: {', '.join(shown)}{more_suffix}"

            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(spec_path),
                        _SPEC_CRITERIA_UNCOVERED_RULE,
                        detail,
                        severity="info",
                    ),
                    observed=(
                        f"{len(uncovered)} acceptance criterion/criteria from {spec_id6} not named across "
                        f"linked plans: {', '.join(uncovered)}"
                    ),
                    required=(
                        f"every acceptance criterion of {spec_id6} must be demanded in a child plan's "
                        f"validation or ## Required tests / validation section"
                    ),
                    recovery=(
                        "add the uncovered criterion/criteria to a child plan's validation or "
                        "## Required tests / validation section, never to the Order-0 parent (a runner "
                        "retires an orchestrator while skipping its pre-transition E/V checkpoint)"
                    ),
                )
            )

    return drift


# --------------------------------------------------------------------------------------
# planstale 24pey-dox93 (backlog 64dug-gaz91): scope target freshness for pending plans.
#
# Motivating case 55zaz-noc66: plan declared a pending path for an artifact that moved to executed/,
# leaving the plan targeting a nonexistent file. Pure predicate stale_record_scope_paths reports
# three classifications (moved-terminal, moved, vanished). check_scope_path_target_stale reports
# all three, while the runner dispatch gate refuses only moved-terminal and vanished (F-8).

_SCOPE_PATH_TARGET_STALE_RULE = "check.scope-path-target-stale"

SCOPE_STALE_MOVED_TERMINAL = "moved-terminal"
SCOPE_STALE_MOVED = "moved"
SCOPE_STALE_VANISHED = "vanished"

SCOPE_STALE_SEVERITY: Dict[str, str] = {
    SCOPE_STALE_MOVED: "info",
    SCOPE_STALE_MOVED_TERMINAL: "error",
    SCOPE_STALE_VANISHED: "error",
}

_RECORDS_ARTIFACT_FACETS = (
    ".ipd.md",
    ".spec.md",
    ".backlog.md",
    ".review.md",
    ".release.md",
    ".walkthrough.md",
    ".prompt.md",
    ".research.md",
    ".roadmap.md",
    ".comms.md",
    ".other.md",
)


def _is_tracked_record_path(tail: str, entry_name: str, id6: Optional[str]) -> bool:
    """Return True if a literal path under .aw/records/ names a tracked record artifact.

    Matches clustered records (via ``id6`` from ``parse_clustered`` or ``identity_parts``),
    tracked artifact facets, legacy timestamp records, and ``.aw/records/meta/*.jsonl`` logs.
    Returns False for non-artifact helper files such as ``README.md`` or ``INDEX.json``.
    """
    if id6:
        return True
    if entry_name.endswith(_RECORDS_ARTIFACT_FACETS):
        return True
    if _naming.parse_legacy_timestamp(entry_name) is not None:
        return True
    if Path(tail).parts[:1] == ("meta",) and entry_name.endswith(".jsonl"):
        return True
    return False


class StaleScopePath(NamedTuple):
    path: str
    classification: str
    resolved: Tuple[str, ...] = ()


def _logical_scope_rel(hit: Path, repo_root: Path, records_dir: Path) -> str:
    """Render a resolved scope-path hit as logical `.aw/records/<rel>`, repo-relative, or leak-free."""
    try:
        hit_res = hit.resolve()
    except OSError:
        hit_res = hit
    try:
        records_res = records_dir.resolve()
    except OSError:
        records_res = records_dir
    try:
        repo_res = repo_root.resolve()
    except OSError:
        repo_res = repo_root

    try:
        rec_rel = hit_res.relative_to(records_res).as_posix()
        return f".aw/records/{rec_rel}"
    except ValueError:
        pass
    try:
        return hit_res.relative_to(repo_res).as_posix()
    except ValueError:
        pass
    return _core.repo_relative_posix(hit_res, repo_res)


def stale_record_scope_paths(
    repo_root: Path, plan_text: str, *, state: Optional[Any] = None
) -> List[StaleScopePath]:
    """Flag missing literal Scope-Paths under .aw/records/ classified moved-terminal/moved/vanished.

    Pure-ish predicate (reads filesystem, no subprocess, no git).
    """
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import selectors as _selectors
    from agent_workflows import status_set as _status_set
    from agent_workflows.project_context import project_records_dir

    repo_root = Path(repo_root)
    st_obj = (
        state
        if state is not None
        else _resolve_plan_state_from_text(repo_root, plan_text)
    )
    try:
        doc = _lint.parse(plan_text, state=st_obj)
    except Exception:
        return []
    sp_value = doc.meta_fields.get("Scope-Paths")
    if not sp_value:
        return []
    paths, is_grandfathered, errors = _S.parse_scope_paths(sp_value)
    if is_grandfathered or errors or not paths:
        return []

    # 57had-quk33: a DECLARED MOVE is not stale. A plan that renames or relocates a record declares both
    # its old and its new path, and before execution one of the two does not exist yet (or no
    # longer exists). Judging that missing side alone refused every such plan at dispatch (measured:
    # 91jax-pad38, 70sez-qaf21). So a missing entry whose resolved location is ALSO a declared Scope-Paths
    # entry is the other half of a declared pair and is skipped. A missing entry with no declared
    # counterpart is still reported exactly as before.
    declared_rel = {Path(p).as_posix() for p in paths}
    records_dir = project_records_dir(repo_root).resolve()

    stale: List[StaleScopePath] = []
    for entry in paths:
        if any(c in entry for c in ("*", "?", "[")):
            continue
        if not entry.startswith(".aw/records/"):
            continue
        tail = entry[len(".aw/records/") :]
        try:
            target = (records_dir / tail).resolve()
        except OSError:
            stale.append(StaleScopePath(entry, SCOPE_STALE_VANISHED, ()))
            continue
        if not target.is_relative_to(records_dir) or target == records_dir:
            stale.append(StaleScopePath(entry, SCOPE_STALE_VANISHED, ()))
            continue
        if target.exists():
            continue

        entry_name = Path(entry).name
        m = _naming.parse_clustered(entry_name)
        if m is not None:
            id6: Optional[str] = m.group("id6")
        else:
            parts = _naming.identity_parts(entry_name)
            id6 = parts[3] if parts is not None else None
        if not _is_tracked_record_path(tail, entry_name, id6):
            continue
        artifact_type = _status_set.detect_artifact_type(target, repo_root)

        hits: List[Path] = []
        if id6 and artifact_type and artifact_type != "other":
            resolution = _selectors.resolve(
                repo_root, artifact_type, id6, allow=frozenset({_selectors.MATCH_ID6})
            )
            if resolution and resolution.paths:
                hits = list(resolution.paths)

        if not hits and (
            id6
            or entry_name.endswith(_RECORDS_ARTIFACT_FACETS)
            or _naming.parse_legacy_timestamp(entry_name) is not None
        ):
            if records_dir.exists():
                hits = sorted(
                    [
                        p
                        for p in records_dir.rglob(entry_name)
                        if p.is_file()
                        and p.name not in _SKIP_NAMES
                        and not _is_record_excluded_dir(p, records_dir)
                    ]
                )

        hit_rels = {_core.repo_relative_posix(h, repo_root) for h in hits}
        if hit_rels & declared_rel:
            continue  # 57had-quk33: the other half of a declared move pair.

        if not hits:
            stale.append(StaleScopePath(entry, SCOPE_STALE_VANISHED, ()))
        elif len(hits) == 1:
            hit = hits[0]
            classification = (
                SCOPE_STALE_MOVED_TERMINAL if is_retired(hit) else SCOPE_STALE_MOVED
            )
            rel = _core.repo_relative_posix(hit, repo_root)
            stale.append(StaleScopePath(entry, classification, (rel,)))
        else:
            resolved_paths = [_core.repo_relative_posix(h, repo_root) for h in hits]
            stale.append(
                StaleScopePath(entry, SCOPE_STALE_MOVED, tuple(resolved_paths))
            )

    return stale


def check_scope_path_target_stale(repo_root: Path) -> List[_core.Drift]:
    """Flag pending plans whose literal Scope-Paths target under .aw/records/ has moved or vanished.

    Motivating case 55zaz-noc66 (backlog 64dug-gaz91): plan declared a pending path for an artifact that
    subsequently moved to executed/, leaving the plan targeting a nonexistent file.

    Restricted to plans whose parent directory is `pending` (terminal plans are history). Emits
    findings for all three classifications (moved-terminal, moved, vanished) so the author or
    maintainer can fix the declared path.
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for path, text in _iter_plan_ipds(repo_root):
        if path.parent.name != "pending":
            continue
        try:
            st_obj = state_map.get(path.resolve())
        except OSError:
            st_obj = None
        for stale in stale_record_scope_paths(repo_root, text, state=st_obj):
            if stale.resolved:
                resolved_str = ", ".join(stale.resolved)
                detail = (
                    f"Scope-Paths entry {stale.path!r} is {stale.classification} "
                    f"(resolved: {resolved_str})"
                )
                observed = f"Scope-Paths: {stale.path} ({stale.classification})"
                recovery = (
                    f"target exists at {resolved_str}; retire the plan (`aw ipd set superseded|not-executed ...`) "
                    f"or correct its Scope-Paths to {resolved_str} and re-review"
                )
            else:
                detail = f"Scope-Paths entry {stale.path!r} is {stale.classification}"
                observed = f"Scope-Paths: {stale.path} ({stale.classification})"
                recovery = (
                    "target no longer exists; retire the plan (`aw ipd set superseded|not-executed ...`) "
                    "or correct its Scope-Paths and re-review"
                )
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(path),
                        _SCOPE_PATH_TARGET_STALE_RULE,
                        detail,
                        severity=SCOPE_STALE_SEVERITY.get(
                            stale.classification, "error"
                        ),
                    ),
                    observed=observed,
                    required="Tracked artifact Scope-Paths entries under .aw/records/ must exist at their declared path",
                    recovery=recovery,
                )
            )
    return drift


# --------------------------------------------------------------------------------------
# IPD 96ves-yur18 (backlog 87sas-tij30): spec test-citation freshness.
#
# Flag any spec citing a `tests/test_*.py` path that does not exist on disk.
# Scoped to SPECS (contract claims a reader relies on) and specifically to the normative
# body: the plans tree and the `## Workflow history` section of a spec are deliberately
# excluded because executed plans and dated history notes are historical records whose
# citations were true when written, and rewriting history is forbidden by AGENTS.md.

_TEST_CITATION_DANGLING_RULE = "check.test-citation-dangling"
_TEST_PATH_RE = _re.compile(r"tests/test_[a-zA-Z0-9_]+\.py")


def _is_spec_candidate_path(path: Path) -> bool:
    """Return True when ``path`` lives under a ``specs/candidates/`` directory."""
    parts = path.parts
    for i in range(len(parts) - 1):
        if parts[i] == "specs" and parts[i + 1] == "candidates":
            return True
    return False


def check_spec_test_citations_for_text(
    repo_root: Path, path: Path, text: str
) -> List[_core.Drift]:
    """Flag missing tests/test_*.py citations in a spec's normative body (IPD 96ves-yur18).

    Exempts ## Workflow history (dated history notes record past measurements rather than
    live contract claims) and ``specs/candidates/`` (exploratory/external candidate drafts).
    """
    if _is_spec_candidate_path(path):
        return []
    from agent_workflows import artifact_meta as _meta

    repo_root = Path(repo_root)
    hist_section = _meta.split_history_section(text)
    normative_body = hist_section.before_heading + "\n" + hist_section.block.body
    drift: List[_core.Drift] = []
    seen_paths: set = set()

    from agent_workflows import specs as _specs

    loc = _specs.drift_location(path)

    for m in _TEST_PATH_RE.finditer(normative_body):
        cited_path = m.group(0)
        if cited_path in seen_paths:
            continue
        seen_paths.add(cited_path)
        target = repo_root / cited_path
        if not target.is_file():
            drift.append(
                enrich_drift(
                    _core.Drift(
                        loc,
                        _TEST_CITATION_DANGLING_RULE,
                        f"Cited test file {cited_path!r} does not exist on disk",
                    ),
                    observed=f"Spec body cites {cited_path}",
                    required=f"{cited_path} must exist on disk, or citation must be removed/corrected",
                    recovery=f"restore the test file or update the citation in {path.name}",
                )
            )
    return drift


def check_spec_test_citations(repo_root: Path) -> List[_core.Drift]:
    """Flag any spec citing a tests/test_*.py path that does not exist on disk (IPD 96ves-yur18).

    Skips ``specs/candidates/`` (external/exploratory candidate drafts often reference
    other repositories' test suites or illustrative fixture paths).
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    for path, text in _iter_spec_records(repo_root):
        if _is_spec_candidate_path(path):
            continue
        drift.extend(check_spec_test_citations_for_text(repo_root, path, text))
    return drift


_SOURCE_TEST_CITATION_DANGLING_RULE = "check.source-test-citation-dangling"
_SOURCE_TEST_CITATION_DETAIL = "comment cites a test file that does not exist"
_SOURCE_TEST_CITATION_PLACEHOLDERS: frozenset[str] = frozenset(
    {
        "tests/test_x.py",
        "tests/test_foo.py",
        "tests/test_extra.py",
        "tests/test_secret.py",
    }
)
_SOURCE_TEST_CITATION_RETIRED_RE = _re.compile(
    r"(?i)\b(?:deleted|retired|removed)\b.{0,80}\b(?=[0-9a-fA-F]*[0-9])[0-9a-fA-F]{7,40}\b"
)


def check_source_test_citations(
    repo_root: Path,
    scan_roots: Tuple[str, ...] = ("agent_workflows", "tools"),
) -> List[_core.Drift]:
    """Flag comments/docstrings in shipped source citing nonexistent test files (IPD 29gud-xik14).

    Walks non-test *.py under scan_roots, skipping ignored directories, and reports
    dangling tests/test_*.py citations. Exempts illustrative placeholders and
    retirement statements naming a deleting commit hash.
    """
    repo_root = Path(repo_root)
    drift: List[_core.Drift] = []
    ignored_dirs = _core.get_ignored_dirs(repo_root)

    for root_rel in scan_roots:
        p = repo_root / root_rel
        if p.is_dir():
            files = sorted(p.rglob("*.py"))
        elif p.is_file() and p.suffix == ".py":
            files = [p]
        else:
            files = []

        for f in files:
            if _core.is_ignored_path(f, repo_root, ignored_dirs):
                continue
            if f.name.startswith("test_") or f.name.endswith("_test.py"):
                continue
            try:
                text = f.read_text(encoding="utf-8")
            except Exception:
                continue
            if "tests/test_" not in text:
                continue

            try:
                rel_path = f.relative_to(repo_root).as_posix()
            except ValueError:
                try:
                    rel_path = f.resolve().relative_to(repo_root.resolve()).as_posix()
                except (ValueError, OSError):
                    rel_path = f.as_posix()

            lines = text.splitlines()
            seen_file_cited: Dict[str, int] = {}

            for idx, line in enumerate(lines):
                for m in _TEST_PATH_RE.finditer(line):
                    cited = m.group(0)
                    if (repo_root / cited).is_file():
                        continue
                    if cited in _SOURCE_TEST_CITATION_PLACEHOLDERS:
                        continue
                    next_line = lines[idx + 1] if idx + 1 < len(lines) else ""
                    window = f"{line} {next_line}"
                    if _SOURCE_TEST_CITATION_RETIRED_RE.search(window):
                        continue
                    line_num = idx + 1
                    if cited not in seen_file_cited:
                        seen_file_cited[cited] = line_num

            for cited, line_num in seen_file_cited.items():
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            f"{rel_path}:{line_num}",
                            _SOURCE_TEST_CITATION_DANGLING_RULE,
                            _SOURCE_TEST_CITATION_DETAIL,
                            severity="info",
                        ),
                        observed=f"Source comment cites nonexistent {cited}",
                        required=f"{cited} must exist on disk, or citation must be repointed or retired",
                        recovery="repoint the citation, or rewrite it as a retirement statement naming the deleting commit",
                    )
                )

    return drift


# --------------------------------------------------------------------------------------
# revgate Order 02 (12qof-dog93): unfixed findings at or above the threshold must be escalated.
#
# WHY THERE IS NO SECOND, DIRECT SEVERITY GATE HERE (E-03; maintainer decision 2026-08-29).
#
# This rule does NOT block on the finding. It blocks on the ABSENCE OF AN ESCALATION, and the
# escalated artifact - a `Blocking: yes` open question - is then caught by the PRE-EXISTING
# pre-execution gate in `ipd_lint.check_checkpoint` (`ipd_lint.py:681-693`, "unresolved blocking
# question at pre-execution"). One gate, reused, instead of two gates to keep in agreement.
#
# THE EVIDENCE FOR THAT REUSE, STATED HONESTLY. Measured over this repo's executed plans: 28 of 28
# `Blocking: yes` open questions are `resolved`, so no executed plan carries an unresolved blocking
# question. That is a CONSISTENCY FACT, NOT A CATCH RATE, and it must not be written up as one, for
# two reasons:
#   (a) part of it is TAUTOLOGICAL. `Blocking: yes` combined with `deferred` is ALREADY a structural
#       error at every phase via a DIFFERENT rule (`ipd_schema.open_question_error`,
#       `ipd_schema.py:1242-1243`), so `resolved` is the only legal terminal state a blocking question
#       can reach. The corpus could hardly show anything else.
#   (b) nothing in the corpus records whether the checkpoint gate EVER ACTUALLY STOPPED A RUN. Its
#       true catch rate is UNMEASURED, not perfect.
# The reuse is still the right design (one mechanism, already wired into `begin`/`finalize`), but its
# justification is "fewer moving parts", not "proven infallible".
#
# DO NOT "SIMPLIFY" THIS BY ADDING THE DIRECT SEVERITY GATE. A second gate that blocks on the finding
# itself was CONSIDERED AND DELIBERATELY REJECTED (maintainer preference for fewer pieces of code,
# 2026-08-29), not merely left undone. The known trade-off is recorded in the plan: this design blocks
# one step removed from the finding, so its weakness is a reviewer who records a finding and omits the
# escalation - which is precisely what THIS rule makes a deterministic error. If you believe the
# direct gate is needed anyway, RAISE IT rather than adding it silently.
# --------------------------------------------------------------------------------------

_REVIEW_UNESCALATED_RULE = "check.review-finding-unescalated"

#: Finding decisions that leave a finding UNFIXED and therefore require escalation.
#:
#: `replan` is deliberately EXCLUDED, matching the approved plan's E-01 wording ("whose decision is
#: `open` or `deferred`"). A `REPLAN` finding says the plan must be rewritten wholesale, which is a
#: different remedy than "execute it but answer this first"; a replanned plan is not heading for
#: execution in its current form. Named here as an explicit set so the choice is visible rather than
#: buried in a conditional.
_UNFIXED_DECISIONS = ("open", "deferred")


def _blocking_escalated_finding_ids(open_questions) -> set:
    """The finding ids escalated by a `Blocking: yes` open question.

    Reads the TYPED `- Finding:` subfield (the E-08 convention), NOT the free-text rationale prose.
    A substring search over prose would be both spoofable (any mention of "F-3" would satisfy the
    rule) and brittle, so the match is against a declared field only.

    One question may name SEVERAL findings (`- Finding: F-3, F-5`), which is why the value is split
    on commas and whitespace: a reviewer raising one blocking question that covers two related
    findings should not have to file it twice.

    The open question's own `Status` is deliberately NOT consulted, matching the approved plan's E-01
    wording ("has NO open question with `Blocking: yes` naming that finding id"). The honest residual:
    a reviewer who escalates, then marks the QUESTION `resolved` while leaving the FINDING `open`,
    satisfies this rule and is not blocked. That combination is self-inconsistent (a resolved
    escalation should have moved the finding to `fixed`) and is left to the semantic reviewer.
    """
    out: set = set()
    for oq in open_questions or []:
        if str(oq.get("Blocking", "")).strip().lower() != "yes":
            continue
        raw = str(oq.get("Finding", "")).strip()
        if not raw:
            continue
        for token in _re.split(r"[,;\s]+", raw):
            tok = token.strip().strip(".`").upper()
            if tok:
                out.add(tok)
    return out


def _review_index(repo_root: Path) -> Dict[str, List[Path]]:
    """Map a reviewed artifact's id6 -> its review file(s), via the ONE discovery helper.

    Discovery is `review_findings.iter_review_files` (the record-path authority plus its documented
    bare-repo fallback), so this function holds NO `.aw/records/reviews` path literal of its own.

    KEYED ON THE NEUTRAL `- Subject-Id:` (revsweep `63dan-juy45` E-05), and this is the load-bearing half of
    that change rather than bookkeeping. Four call sites read this index (the two escalation
    evaluators and their two sweeps), and `check.review-finding-unescalated` is an **`error`** wired
    into two `aw ipd lint` checkpoints. Had the field been renamed without repointing here, the index
    would come back EMPTY, every dependent rule would take its "nothing reviewed: every plan is the (a)
    absent case" early return, and an unfixed HIGH/BLOCKER would gate NOTHING - a SILENT fail-OPEN
    indistinguishable from compliance. That is why the migration carries a POSITIVE test that the
    escalation rule still fires, not merely a green `aw check`.

    ONE SHARED REGEX serves both this index and `check_review_dangling`, deliberately: the subject
    field has exactly one spelling, and a second matcher is the drift GUIDING_PRINCIPLES P8 forbids.

    NO `Subject-Type` FILTER IS APPLIED, and the omission is deliberate rather than overlooked. An id6
    is unique across trees (`check.id6-collision` polices that), so keying on the id alone cannot
    attribute a spec-subject record to a plan: the callers look the index up BY THE PLAN'S OWN id6,
    which no spec shares. Filtering here would add a second place that decides what a subject type
    means, for no additional safety.
    """
    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = ("check_engine._review_index", str(Path(repo_root).resolve()))
            if cache_key in scan_cache:
                return scan_cache[cache_key]
        except OSError:
            cache_key = None

    index: Dict[str, List[Path]] = {}
    try:
        from agent_workflows import review_findings as _rf
    except Exception:
        return index
    from agent_workflows import artifact_meta as _meta

    ignored_dirs = _core.get_ignored_dirs(repo_root)
    for path in _rf.iter_review_files(repo_root):
        if _core.is_ignored_path(path, repo_root, ignored_dirs):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            # Unreadable: recorded against the id6 we cannot learn, so it cannot be attributed to a
            # plan. `check.review-dangling` already owns the untidy-review surface; a file we cannot
            # read at all has no Subject-Id to key on.
            continue
        subject_id = _meta.read_review_subject_id(text)
        if subject_id is None:
            continue
        index.setdefault(subject_id, []).append(path)
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = index
    return index


def evaluate_review_finding_escalation(
    repo_root: Path,
    *,
    plan_path: Path,
    plan_text: str,
    open_questions=None,
    threshold: Optional[str] = None,
    review_index: Optional[Dict[str, List[Path]]] = None,
) -> List[_core.Drift]:
    """The ONE evaluator for `check.review-finding-unescalated`, shared by both host surfaces.

    `aw check` (via :func:`check_review_finding_unescalated`) and `aw ipd lint` (via
    ``ipd_lint.lint_file``) both call THIS function, so the sweep and the checkpoint gate cannot
    drift apart in what they consider escalated.

    Severity comparison is delegated to ``review_findings.is_gating``; this function does NOT
    re-implement it. Current-round semantics come from ``ReviewDocument.current_findings()``, so a
    finding raised in round 1 and fixed in round 2 is not current and never fires.

    THE THREE FAILURE MODES ARE DELIBERATE AND EXPLICIT (E-07), not inherited from an enclosing
    ``except Exception: pass``:

    (a) NO review artifact for this plan -> SILENT. This is the honest consequence of the
        acknowledged under-scope: a reviewer who records nothing is outside deterministic reach. It is
        also required for safety, since zero `.review.md` files exist against 428 plan files, so a
        fail-closed absent case would mass-fail the entire corpus on day one.
    (b) Artifact PRESENT but unparseable/malformed -> FAIL CLOSED, reported. A file that exists but
        cannot be trusted is an ERROR, not an absence, and treating it as an absence is the evasion
        path. Any parser diagnostic counts, INCLUDING an unrecognized severity: a `HGIH` typo would
        otherwise slip past ``is_gating`` silently, which is exactly the hole being closed.
    (c) Threshold ``off`` -> the rule is DISABLED entirely (57mir-sis78 E-05).
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import config as _cfg
        from agent_workflows import review_findings as _rf
    except Exception:
        return drift

    # (c) `off` disables the rule outright. Checked FIRST so a disabled gate does no work at all.
    thr = (
        threshold if threshold is not None else _cfg.findings_gate_threshold(repo_root)
    )
    if str(thr).strip().lower() in ("off", ""):
        return drift

    plan_id6 = _meta.read_mirror_id6(plan_text) or _meta_declared_id6(
        _meta.read_text(plan_text, record_type="ipd")
    )
    if plan_id6 is None:
        return drift  # no `- Id:` to join on; the metadata linter owns that complaint

    index = _review_index(repo_root) if review_index is None else review_index
    reviews = index.get(plan_id6) or []
    if not reviews:
        return drift  # (a) absent -> silent, by design

    if open_questions is None:
        try:
            from agent_workflows import open_questions as _oq

            open_questions = _oq.unified_open_questions(
                repo_root, plan_path, plan_text, artifact_id=plan_id6
            )
        except Exception:
            open_questions = []
    escalated = _blocking_escalated_finding_ids(open_questions)

    for review_path in reviews:
        doc = _rf.parse_review_file(review_path)
        if doc.diagnostics:
            # (b) present but malformed -> FAIL CLOSED. Reported at the REVIEW path, because that is
            # the file to repair.
            codes = ", ".join(sorted({d.code for d in doc.diagnostics}))
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(review_path),
                        _REVIEW_UNESCALATED_RULE,
                        (
                            f"review artifact for plan {plan_id6} is malformed ({codes}), so its findings "
                            "cannot be checked for escalation"
                        ),
                    ),
                    observed=f"unparseable review artifact: {codes}",
                    required=(
                        "a review artifact whose findings table parses, so gating findings are "
                        "machine-checkable"
                    ),
                    recovery=(
                        "repair the review artifact's findings table (see the reviews tree "
                        "README); a malformed artifact is reported rather than skipped so a "
                        "typo cannot hide a gating finding"
                    ),
                )
            )
            continue

        for finding in doc.current_findings():
            if finding.decision not in _UNFIXED_DECISIONS:
                continue
            if not _rf.is_gating(finding.severity, thr):
                continue
            if finding.id.strip().upper() in escalated:
                continue
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(plan_path),
                        _REVIEW_UNESCALATED_RULE,
                        (
                            f"review finding {finding.id} is {finding.severity}/{finding.decision} (at or above the `{thr}` gate threshold) "
                            "but no `Blocking: yes` open question names it"
                        ),
                    ),
                    observed=(
                        f"{finding.id}: severity {finding.severity}, decision {finding.decision}, not escalated"
                    ),
                    required=(
                        f"an open question with `- Blocking: yes` and `- Finding: {finding.id}`"
                    ),
                    recovery=(
                        f"either fix {finding.id} and mark it `FIXED` in {review_path.name}, or add an `### OQ-NN:` entry "
                        "to the plan's `## Open questions` carrying `- Blocking: yes` and "
                        f"`- Finding: {finding.id}`"
                    ),
                )
            )
    return drift


def check_review_finding_unescalated(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Sweep every PENDING-lane plan for unescalated gating review findings (12qof-dog93 E-01).

    Scoped to pending-lane plans, following the identical grandfathering precedent as
    ``check_ipd_draft_ready`` (:func:`check_ipd_draft_ready`) and ``check_lifecycle_transitions``:
    a terminal-dir plan's review predates this rule, and retroactively litigating the terminal corpus
    would be a whole-tree false-positive explosion.

    The review index is built ONCE for the whole sweep rather than per plan.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import config as _cfg

        threshold = _cfg.findings_gate_threshold(repo_root)
    except Exception:
        return drift
    if str(threshold).strip().lower() in ("off", ""):
        return drift

    index = _review_index(repo_root)
    if not index:
        return drift  # nothing reviewed: every plan is the (a) absent case

    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        drift.extend(
            evaluate_review_finding_escalation(
                repo_root,
                plan_path=p,
                plan_text=text,
                threshold=threshold,
                review_index=index,
            )
        )
    return drift


# --------------------------------------------------------------------------------------
# revgate Order 04 (68sif-zek41 E-07): an IRREVERSIBLE self-resolved review decision that was never
# surfaced to the maintainer.
#
# WHY THIS IS ADVISORY AND NOT A GATE. The workflow already carries the PREVENTIVE control: E-03
# requires a reviewer to escalate an irreversible decision at DECISION time. This rule is the
# BACKSTOP for a reviewer who skipped that step. Adding a third BLOCKING path would overlap Order
# 02's escalation gate and Order 03's dependency cascade for no additional safety
# (GUIDING_PRINCIPLES 6: "fix by default invites gold-plating"), and the plan's own OQ-01 resolved
# this as report-only on that evidence.
#
# WHAT "ADVISORY" DOES AND DOES NOT MEAN HERE, stated precisely because it is easy to overclaim.
# The rule is registered `warning`, as the approved plan's E-07 directs. MEASURED: `warning` DOES
# contribute to a nonzero `aw check` findings exit - `artifact_core.drift_exit_code` exempts only
# `info` severity - so this rule CAN turn an otherwise-clean `aw check` into exit 1. What it does
# NOT do is block a LIFECYCLE transition: it adds no gate to `aw ipd lint`, no `begin`/`finalize`
# refusal, and no dependency-edge block, which is the sense in which OQ-01 resolved "nothing
# blocks". If you want a finding that cannot affect an exit code at all, that is `info` severity
# (the `check.ipd-draft-ready-to-review` detect-and-nudge shape), NOT this. If a skipped escalation
# is ever OBSERVED in practice, the fix is to add the gate deliberately, not to re-read this
# severity as stronger than it is.
# --------------------------------------------------------------------------------------

_REVIEW_DECISION_RULE = "check.review-decision-unescalated"


def evaluate_review_decision_escalation(
    repo_root: Path,
    *,
    plan_path: Path,
    plan_text: str,
    open_questions=None,
    review_index: Optional[Dict[str, List[Path]]] = None,
) -> List[_core.Drift]:
    """The ONE evaluator for `check.review-decision-unescalated`.

    A CURRENT-ROUND decision row marked `Reversible: no` must be surfaced, not merely logged: either
    raised in the reviewed plan as a `Blocking: yes` open question, or explicitly noted as told to the
    maintainer. A row that is neither is reported.

    CURRENT-ROUND ONLY, unlike `aw show review-decisions` (which audits every round on purpose). The two
    differ deliberately and the difference is not an inconsistency: an AUDIT asks "what did the agents
    decide" and a round-1 decision was still made, while a CHECK asks "is there an outstanding
    obligation today", and a decision superseded by a later round no longer carries one. This mirrors
    `current_findings()` usage in the Order 02 rule.

    `Reversible` classification is delegated to `reviews.classify_reversible`, so the check and the
    audit verb cannot disagree about what "irreversible" means.

    THE STATE MATRIX IS EXPLICIT, not inherited from an enclosing ``except Exception: pass``:

    (a) NO review artifact for this plan -> SILENT. Mandatory, not a preference: zero `.review.md`
        files exist against a 400+ plan corpus, so a fail-closed absent case would mass-report the
        entire tree on day one. It is also the honest consequence of the acknowledged under-scope, a
        reviewer who records nothing is outside deterministic reach.
    (b) Artifact PRESENT but malformed -> REPORTED, via the parser's own diagnostics. A file that
        exists but cannot be trusted is not an absence.
    (c) `Reversible` EMPTY or unrecognized -> REPORTED as unjudged. A blank is not a judgement, and
        silently reading it as "reversible" would let the whole obligation be skipped by omission.

    Neither (a), (b), nor (c) may raise.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import review_findings as _rf
        from agent_workflows import reviews as _reviews
    except Exception:
        return drift

    plan_id6 = _meta.read_mirror_id6(plan_text) or _meta_declared_id6(
        _meta.read_text(plan_text, record_type="ipd")
    )
    if plan_id6 is None:
        return drift  # no `- Id:` to join on; the metadata linter owns that complaint

    index = _review_index(repo_root) if review_index is None else review_index
    reviews = index.get(plan_id6) or []
    if not reviews:
        return drift  # (a) absent -> silent, by design

    if open_questions is None:
        try:
            from agent_workflows import open_questions as _oq

            open_questions = _oq.unified_open_questions(
                repo_root, plan_path, plan_text, artifact_id=plan_id6
            )
        except Exception:
            open_questions = []
    # Any blocking open question at all counts as escalation here, deliberately UNLIKE the Order 02
    # finding rule, which requires a typed `- Finding: <ID>` naming the specific finding. A decision
    # row has no equivalent typed back-reference field in the artifact schema, so demanding one would
    # be unsatisfiable. The honest residual: a plan with one blocking question and two irreversible
    # decisions satisfies this rule for both. Stated rather than hidden.
    has_blocking_question = any(
        str(oq.get("Blocking", "")).strip().lower() == "yes"
        for oq in (open_questions or [])
    )

    for review_path in reviews:
        doc = _rf.parse_review_file(review_path)
        if doc.diagnostics:
            # (b) present but malformed -> reported at the REVIEW path, the file to repair.
            codes = ", ".join(sorted({d.code for d in doc.diagnostics}))
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(review_path),
                        _REVIEW_DECISION_RULE,
                        (
                            f"review artifact for plan {plan_id6} is malformed ({codes}), so its recorded "
                            "decisions cannot be checked for escalation"
                        ),
                    ),
                    observed=f"unparseable review artifact: {codes}",
                    required=(
                        "a review artifact whose Decisions section parses, so an irreversible "
                        "self-made decision is machine-checkable"
                    ),
                    recovery=(
                        "repair the review artifact's tables (see the reviews tree README); a "
                        "malformed artifact is reported rather than skipped so a typo cannot hide "
                        "an unescalated irreversible decision"
                    ),
                )
            )
            continue

        for dec in doc.current_decisions():
            verdict = _reviews.classify_reversible(dec.reversible)
            if verdict == "yes":
                continue
            if verdict == "no" and has_blocking_question:
                continue
            if verdict == "no" and _decision_notes_maintainer_told(dec):
                continue
            if verdict == "unknown":
                drift.append(
                    enrich_drift(
                        _core.Drift(
                            str(review_path),
                            _REVIEW_DECISION_RULE,
                            (
                                f"recorded decision {dec.id} has no `Reversible` judgement ({dec.reversible!r}), so "
                                "whether it needs escalation cannot be determined"
                            ),
                        ),
                        observed="{0}: Reversible is {1}".format(
                            dec.id,
                            "empty"
                            if not dec.reversible.strip()
                            else repr(dec.reversible),
                        ),
                        required="`Reversible: yes` or `Reversible: no` on every decision row",
                        recovery=(
                            f"judge {dec.id} on the COST OF BEING WRONG (can a later maintainer undo it?) "
                            f"and set `Reversible` accordingly in {review_path.name}"
                        ),
                    )
                )
                continue
            drift.append(
                enrich_drift(
                    _core.Drift(
                        str(plan_path),
                        _REVIEW_DECISION_RULE,
                        (
                            f"decision {dec.id} was self-resolved and marked irreversible, but it was "
                            "never surfaced: no `Blocking: yes` open question and no note that the "
                            "maintainer was told"
                        ),
                    ),
                    observed="{0}: Reversible no, not escalated ({1})".format(
                        dec.id, (dec.question or "").strip()[:80] or "no question text"
                    ),
                    required=(
                        "an irreversible self-made decision is escalated: an open question with "
                        "`- Blocking: yes`, or a note on the row that the maintainer was told"
                    ),
                    recovery=(
                        "either add an `### OQ-NN:` entry carrying `- Blocking: yes` to the plan's "
                        f"`## Open questions`, or tell the maintainer and record that on {dec.id}'s row "
                        f"in {review_path.name} (e.g. `Basis: ...; maintainer told <date>`)"
                    ),
                )
            )
    return drift


#: Phrases on a decision row that assert the maintainer was told directly.
#:
#: A deliberately NARROW allowlist. The alternative, accepting any mention of "maintainer", would let
#: the row "the maintainer will hate this" satisfy the rule, which is the spoofable-prose failure mode
#: the Order 02 rule avoided by matching a typed field instead. There is no typed field available on a
#: decision row, so the match is at least pinned to an explicit told/notified/informed claim.
_MAINTAINER_TOLD_PHRASES = (
    "maintainer told",
    "told maintainer",
    "maintainer notified",
    "notified maintainer",
    "maintainer informed",
    "informed maintainer",
    "maintainer was told",
    "maintainer asked",
    "raised with maintainer",
    "raised with the maintainer",
)


def _decision_notes_maintainer_told(dec) -> bool:
    """True iff a decision row explicitly claims the maintainer was told.

    Checks the `Basis`, `Chosen`, and `Alternatives considered` cells, because a reviewer may
    reasonably note it in any of them, and the workflow's own example puts it in `Basis`.
    """
    blob = " ".join(
        (
            getattr(dec, "basis", "") or "",
            getattr(dec, "chosen", "") or "",
            getattr(dec, "alternatives", "") or "",
        )
    ).lower()
    return any(p in blob for p in _MAINTAINER_TOLD_PHRASES)


def check_review_decision_unescalated(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Sweep every PENDING-lane plan for an unescalated irreversible recorded decision (68sif-zek41 E-07).

    Scoped to pending-lane plans, following the same grandfathering precedents as
    ``check_ipd_draft_ready`` and ``check_lifecycle_transitions``: a terminal plan's review predates
    this rule, and retroactively litigating the terminal corpus would be a whole-tree false-positive
    explosion.

    The review index is built ONCE for the whole sweep rather than per plan.
    """
    drift: List[_core.Drift] = []
    index = _review_index(repo_root)
    if not index:
        return drift  # nothing reviewed: every plan is the (a) absent case

    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        drift.extend(
            evaluate_review_decision_escalation(
                repo_root,
                plan_path=p,
                plan_text=text,
                review_index=index,
            )
        )
    return drift


# ======================================================================================
# durablecapture Order 01 (`77fuj-dij49`): the ONE durable-carrier predicate.
#
# WHAT IT REFUSES, in the maintainer's words (2026-09-05): "A note in an executed IPD is 100%
# guaranteed to be the same as not writing it anywhere." `attention_contract._PLANS_MAP` maps a plan's
# `executed` status to the `done` class, so an obligation recorded only in a terminal plan's prose
# leaves every attention view permanently and silently. The mandatory `## Deferred / out of scope (with
# reason)` section (`ipd_schema.H_DEFERRED`, in BOTH H2 orders) had NO consumer at all before this:
# `rg -c H_DEFERRED agent_workflows/ipd_lint.py` exited 1.
#
# THE MAINTAINER'S RULING (2026-09-10, this plan's OQ-05): "All defects require one or more backlogs or
# plans to address. The report is not needed. A backlog item or IPD is. This is a MUST, not a should."
# Hence the accepted carrier set below is exactly two record types, and a spec is NEVER sufficient
# (OQ-01, same ruling: a spec is supporting material). The run-record read an earlier revision of this
# plan mandated is DROPPED as unnecessary, not deferred: nothing here reads `.aw/records/runs/`.
#
# THE SHAPE IS `evaluate_blocking_close`'s, MIRRORED AND NOT REINVENTED (see `CloseVerdict` at
# :1963 and `evaluate_blocking_close` at :1980). Same verdict type, same three escapes, same
# one-predicate-two-surfaces property `evaluate_review_finding_escalation` states as its design intent:
# `aw check` (via `check_durable_carrier`) and `aw ipd lint --phase pre-transition` (via
# `ipd_lint._merge_durable_carrier`) both call `evaluate_durable_carrier`, so they cannot drift.
#
# IT IS A DECLARATION GATE, NOT A DETECTOR (OQ-04), and that honesty is the point rather than a
# caveat. Nothing here can tell that an author described a defect in prose and wrote no field. The
# predicate decides only mechanical facts: does a typed field exist, does its id6 resolve, is the
# target non-terminal. Prose is never read, which is also WHY a row saying "tracked in the backlog"
# with no typed field is refused: there is nothing there for the rule to see.
# ======================================================================================

_CARRIER_RULE = "check.ipd-uncarried-obligation"
_CARRIER_FINISHED_RULE = "check.ipd-carrier-finished-unverified"

#: HANDOFF targets: the record types a `- Carrier:` id6 may resolve to. TWO entries, per the ruling
#: above. `specs` is deliberately ABSENT: accepting a spec was offered to the maintainer and REJECTED
#: ("I don't know when 'just a spec' would be enough"), because it delegates exactly the judgement this
#: rule exists to remove. Adding it back needs a maintainer decision, not a tweak.
_CARRIER_TARGET_TYPES = ("backlog", "plans")

#: Carrier target statuses that mean the owner FINISHED its lifecycle.
#: When a carrier reaches one of these, an agent in a run must confirm it performed the work and record
#: `- Carrier-Evidence:`, or re-point the row. In aw check this yields an advisory `info` finding.
_CARRIER_FINISHED_STATUSES = frozenset(("executed", "done"))

#: Carrier target statuses that mean the owner was ABANDONED without finishing.
#: Work handed off here has truly lost its owner and fails-closed at `error`.
_CARRIER_ABANDONED_STATUSES = frozenset(("superseded", "not-executed", "parked"))

#: Combined terminal statuses.
_CARRIER_TERMINAL_STATUSES = _CARRIER_FINISHED_STATUSES | _CARRIER_ABANDONED_STATUSES

#: The cutover boundary for the `error` tier (E-05 option (c), DECISION 07-77fuj-dij49-D3). Compared against
#: the PLAN'S OWN `- Date:`, so no configuration is required and the boundary cannot silently be
#: absent. The precedent is `SPEC_ID6_CUTOVER_DATE` at the top of this module, a module constant
#: compared against the artifact's own date, whose value was chosen "strictly AFTER the newest existing
#: legacy-named spec date ... so ALL existing specs remain grandfathered". This value follows the same
#: rule: measured 2026-09-18, the newest plan `- Date:` in the corpus is 2026-09-17, so 20260919
#: grandfathers every plan that exists today (664 offending rows across all 106 pending plans) and
#: applies the error tier to plans authored after this rule ships.
#:
#: WHY NOT `config.dependency_cutover_date` (F-11): measured `None` in this repository, and an absent
#: marker grandfathers EVERYTHING, which would leave the `error` tier unreachable until someone set a
#: date, i.e. the rule would ship advisory-forever and quietly satisfy its own test.
CARRIER_CUTOVER_DATE = "20260919"  # compact YYYYMMDD

#: The severity a PRE-cutover (grandfathered) finding carries. `info`, and the choice is measured
#: rather than stylistic (DECISION 07-77fuj-dij49-D2). `artifact_core.drift_exit_code` exempts ONLY `info`,
#: so a `warning` here would exit 1 on a clean tree with 106 findings and fail CI (which enforces
#: `aw check plans` fail-closed), which is precisely the "turns the working tree red and trains every
#: agent to bypass `aw check`" outcome the plan's approval gate forbids. `info` is the ONLY
#: non-failing severity, which is the same reason every advisory nudge in `RULE_REGISTRY` (for example
#: `check.ipd-draft-ready-to-review`) carries it.
#:
#: THIS IS A ROLLOUT TIER, NOT A SOFTENING (plan OQ-05: the ruling says MUST). The end state is
#: `error`, which is what the RULE_REGISTRY entry declares; this constant only spares a corpus that
#: predates the rule.
_CARRIER_LEGACY_SEVERITY = "info"

#: Only these OQ statuses carry a live obligation. A `resolved` question is answered and owes nothing.
#: `open` and `deferred` both leave something outstanding, which is exactly `_UNFIXED_DECISIONS`'
#: reasoning applied to a question instead of a finding.
_CARRIER_LIVE_OQ_STATUSES = frozenset(("open", "deferred"))


class CarrierObligation(NamedTuple):
    """One row that must name a durable carrier.

    kind:    "deferred" (a `## Deferred / out of scope` bullet) | "question" (an OQ block).
    locator: the human-facing handle (`OQ-05`, or `deferred row 3`).
    line:    1-based source line, or 0 when unknown.
    fields:  the row's parsed typed subfields (never its prose).
    """

    kind: str
    locator: str
    line: int
    fields: Dict[str, str]


class CarriedObligation(NamedTuple):
    """An outstanding obligation in another pending plan that names a given carrier id6.

    carrierwarn Order 01 (`21xoz-nij91`) E-02.
    """

    plan_path: Path
    plan_id6: str
    locator: str
    line_no: int
    row_text: str


def _iso_date_to_compact(raw: Optional[str]) -> Optional[str]:
    if not raw or not raw.isascii():
        return None
    parts = raw.strip().split("-")
    if (
        len(parts) == 3
        and len(parts[0]) == 4
        and len(parts[1]) == 2
        and len(parts[2]) == 2
        and all(p.isdigit() for p in parts)
    ):
        return "".join(parts)
    return None


def _plan_date_compact(
    text: str,
    *,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> Optional[str]:
    """The plan's own date as compact YYYYMMDD, or None when absent/malformed.

    Reads legacy inline ``- Date:`` from ``text`` first; when absent and ``state`` or ``path``
    is supplied, resolves via ``ipd_lint._resolve_state_date(state, path=path)``. Single-arg
    callers compare ``text`` only so filename-vs-body date checks are not masked.
    """
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text, record_type="ipd")
    raw = _meta_single_token((st.fields or {}).get("date"))
    compact = _iso_date_to_compact(raw)
    if compact is not None:
        return compact
    if state is not None or path is not None:
        from agent_workflows import ipd_lint as _lint

        return _iso_date_to_compact(_lint._resolve_state_date(state, path=path))
    return None


def carrier_severity_for_plan(
    plan_text: str,
    repo_root: Optional[Path] = None,
    *,
    plan_path: Optional[Path] = None,
    state: Optional[Any] = None,
) -> str:
    """The severity tier this plan's carrier findings get: `error` post-cutover, else the legacy tier.

    When repo_root is provided, queries resolve_cutover_date(repo_root, "carrier_obligations").
    Falls back to deprecated CARRIER_CUTOVER_DATE constant when unconfigured or repo_root is omitted.
    A plan with NO parseable date is treated as PRE-cutover (grandfathered). That direction is
    deliberate: the metadata linter already owns the missing-Date complaint (`IPD-M101`), and inventing
    a second, harsher consequence for it here would make this rule fire on a defect it does not own.
    """
    resolved_state = state
    if resolved_state is None and repo_root is not None and plan_path is not None:
        resolved_state = _meta_state_for_path(repo_root, plan_path, meta_type="ipd")
    date = _plan_date_compact(plan_text, state=resolved_state, path=plan_path)
    if date is None:
        return _CARRIER_LEGACY_SEVERITY
    cutover = None
    if repo_root is not None:
        from agent_workflows import config as _config

        cutover = _config.resolve_cutover_date(
            repo_root, "carrier_obligations", compact=True
        )
    if cutover is None:
        cutover = CARRIER_CUTOVER_DATE
    return "error" if date >= cutover else _CARRIER_LEGACY_SEVERITY


_MD_LEADING_EMPH_RE = _re.compile(r"^(?:\*\*|__|\*|_)([^*\n_]+)(?:\*\*|__|\*|_)")
_NONE_DEFERRED_SENTINEL_RE = _re.compile(
    r"^(?:none|n/a|nothing\s+deferred)(?:$|[.;:(\[]|\s+[-–—(])",
    _re.IGNORECASE,
)


def _is_none_deferred_sentinel(bullet_line: str) -> bool:
    """Return True for non-obligation sentinel bullets like ``- None.`` or ``- N/A.``."""
    body = (
        bullet_line[2:].strip() if bullet_line.startswith("- ") else bullet_line.strip()
    )
    body = _MD_LEADING_EMPH_RE.sub(r"\1", body).strip()
    return bool(_NONE_DEFERRED_SENTINEL_RE.match(body))


def _deferred_section_obligations(plan_text: str) -> List[CarrierObligation]:
    """Every top-level `## Deferred / out of scope` bullet, with its indented typed subfields.

    Walks the FENCE-AWARE structural view (`ipd_lint._structural_lines`), so a bullet inside a code
    fence or a block quote is not mistaken for a row. Skips explicit non-obligation sentinel bullets
    such as ``- None.`` or ``- N/A.``. Never raises: an unparseable plan yields no obligations, and
    the structural linter owns that complaint.
    """
    out: List[CarrierObligation] = []
    try:
        from agent_workflows import ipd_lint as _lint
    except Exception:
        return out
    try:
        struct = _lint._structural_lines(plan_text)
    except Exception:
        return out
    in_section = False
    index = 0
    current: Optional[CarrierObligation] = None
    fields: Dict[str, str] = {}

    def _flush():
        nonlocal current, fields
        if current is not None:
            out.append(current._replace(fields=dict(fields)))
        current = None
        fields = {}

    for lineno, raw in struct:
        mh = _lint._H2_RE.match(raw)
        if mh:
            _flush()
            in_section = mh.group(1).strip() == _S.H_DEFERRED
            continue
        if not in_section:
            continue
        if raw.startswith("- "):
            _flush()
            if _is_none_deferred_sentinel(raw):
                continue
            index += 1
            current = CarrierObligation("deferred", f"deferred row {index}", lineno, {})
            continue
        msf = _S.DEFERRED_SUBFIELD_RE.match(raw)
        if msf and current is not None:
            fields[msf.group("field").strip()] = msf.group("value").strip()
    _flush()
    return out


def _question_obligations(
    open_questions, *, plan_text: Optional[str] = None
) -> List[CarrierObligation]:
    """Every open question that still owes something (`Status:` open or deferred).

    A `resolved` question is EXCLUDED: it has been answered, and demanding a carrier for an answered
    question would fire on 464 executed-tree and 154 pending-tree questions that owe nothing (measured
    2026-09-18). This mirrors `_UNFIXED_DECISIONS`' reasoning: only an unfixed thing needs a home.

    A question whose heading is still the scaffold's untouched placeholder (`### OQ-01: TODO a question`),
    matched through `ipd_authoring._AUTHORING_PLACEHOLDERS`, is skipped so a fresh scaffold does not fail
    the gate on its own example question (plan 55nuj-zit85 E-01, OQ-03).
    """
    out: List[CarrierObligation] = []
    lines: Optional[List[str]] = None
    if plan_text:
        lines = plan_text.splitlines()

    from agent_workflows import ipd_authoring as _authoring

    authoring_placeholders = getattr(_authoring, "_AUTHORING_PLACEHOLDERS", ())

    for oq in open_questions or []:
        status = (oq.get("Status") or "").strip().lower()
        if status not in _CARRIER_LIVE_OQ_STATUSES:
            continue
        try:
            line = int(oq.get("line", "0") or 0)
        except (TypeError, ValueError):
            line = 0

        heading = (oq.get("heading") or "").strip()
        if not heading and lines and 0 < line <= len(lines):
            heading = lines[line - 1].strip()

        if heading and heading in authoring_placeholders:
            continue

        out.append(
            CarrierObligation("question", oq.get("id", "OQ") or "OQ", line, dict(oq))
        )
    return out


def _carrier_index(repo_root: Path) -> Dict[str, List[Tuple[str, Optional[str], str]]]:
    """id6 -> [(record_type, status, path)] for the ACCEPTED carrier types only.

    Built from the SAME unified inventory `build_dependency_index` uses, so "does this id6 resolve" has
    one answer in this repository rather than two. Filtered to `_CARRIER_TARGET_TYPES` here (not in the
    inventory) so a spec sharing no id6 with a plan cannot accidentally satisfy a handoff.
    """
    index = build_dependency_index(repo_root)
    out: Dict[str, List[Tuple[str, Optional[str], str]]] = {}
    for id6, owners in index.owners.items():
        typed = [o for o in owners if o[0] in _CARRIER_TARGET_TYPES]
        if typed:
            out[id6] = typed
    return out


def _resolve_carrier(
    carrier_index: Dict[str, List[Tuple[str, Optional[str], str]]],
    id6: str,
    repo_root: Optional[Path] = None,
) -> Tuple[str, str, List[str]]:
    """Resolve one carrier id6. Returns (verdict, detail, finished_relpaths) with verdict in
    {"ok", "dangling", "finished", "terminal"}.

    RESOLVES, DOES NOT MERELY PARSE (E-02). A dangling id6 FAILS, exactly as
    `check.from-backlog-dangling` fails a `From-Backlog` pointing at nothing. A target whose status is
    terminal FAILS TOO, and that case is the whole point of the plan: an `executed` plan classes `done`
    in `aw attention`, so handing an obligation to one hides it in the very place this rule exists to
    close.
    """
    owners = carrier_index.get(id6) or []
    if not owners:
        return (
            "dangling",
            f"carrier {id6} resolves to no backlog item or plan",
            [],
        )
    live = [
        o
        for o in owners
        if (o[1] or "").strip().lower() not in _CARRIER_TERMINAL_STATUSES
    ]
    if live:
        return "ok", "", []
    statuses = ", ".join(sorted({(o[1] or "?").strip().lower() for o in owners}))
    finished_relpaths: List[str] = []
    if repo_root is not None:
        rec_root_resolved: Optional[Path] = None
        try:
            from agent_workflows.project_context import project_records_dir

            rec_root_resolved = project_records_dir(repo_root).resolve()
        except Exception:
            rec_root_resolved = None
        for o in owners:
            rec_type = o[0]
            st = (o[1] or "").strip().lower()
            path = o[2]
            if (rec_type == "backlog" and st == "done") or (
                rec_type == "plans" and st == "executed"
            ):
                try:
                    rel = os.path.relpath(path, repo_root).replace("\\", "/")
                    if not (rel == ".." or rel.startswith("../") or os.path.isabs(rel)):
                        finished_relpaths.append(rel)
                    elif rec_root_resolved is not None:
                        sub = Path(path).resolve().relative_to(rec_root_resolved)
                        finished_relpaths.append(
                            (Path(".aw") / "records" / sub).as_posix()
                        )
                except Exception:
                    pass

    all_finished = all(
        (o[1] or "").strip().lower() in _CARRIER_FINISHED_STATUSES for o in owners
    )
    if all_finished:
        detail = f"carrier {id6} finished ({statuses})"
        return "finished", detail, finished_relpaths

    detail = f"carrier {id6} resolves only to an abandoned artifact ({statuses}); nothing revisits it"
    return "terminal", detail, finished_relpaths


def find_obligations_carried_by(
    repo_root: Path, id6: str, *, include_untracked: bool = False
) -> List[CarriedObligation]:
    """Find all outstanding obligations in pending plans that name `id6` as a Carrier.

    Iterates pending plans the way check_durable_carrier does.
    Checks unified (v2 metadata-log and legacy Markdown) open questions even when `id6`
    does not appear in the Markdown body, so v2 carriers stored only in metadata logs are found.
    Obligations are collected from _deferred_section_obligations + _question_obligations.
    Keeps rows whose parse_carrier_ids good tokens include `id6` and that carry no
    Carrier-Evidence or Carrier-Declined.
    Never raises (returns []).
    """
    out: List[CarriedObligation] = []
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import open_questions as _oq

        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            for p in _iter_type_files(
                repo_root, "plans", include_untracked=include_untracked
            ):
                if "pending" not in p.parts:
                    continue
                try:
                    text = p.read_text(encoding="utf-8")
                except OSError:
                    continue

                plan_id6 = (
                    _meta.read_mirror_id6(text)
                    or _meta_declared_id6(_meta.read_text(text, record_type="ipd"))
                    or p.name[:6]
                )
                try:
                    open_questions = _oq.unified_open_questions(
                        repo_root, p, text, artifact_id=plan_id6
                    )
                except Exception:
                    open_questions = []

                deferred_obs = (
                    _deferred_section_obligations(text) if id6 in text else []
                )
                question_obs = _question_obligations(open_questions, plan_text=text)
                obligations = deferred_obs + question_obs
                if not obligations:
                    continue

                lines = text.splitlines()
                for ob in obligations:
                    fields = ob.fields or {}
                    if (fields.get(_S.CARRIER_DECLINED_FIELD) or "").strip():
                        continue
                    if (fields.get(_S.CARRIER_EVIDENCE_FIELD) or "").strip():
                        continue
                    raw_carrier = (fields.get(_S.CARRIER_FIELD) or "").strip()
                    if not raw_carrier:
                        continue
                    good, _bad = _S.parse_carrier_ids(raw_carrier)
                    if id6 in good:
                        line_no = ob.line
                        row_text = ""
                        if 0 < line_no <= len(lines):
                            row_text = lines[line_no - 1].strip()
                        if not row_text and ob.kind == "question":
                            row_text = (fields.get("heading") or ob.locator).strip()
                        out.append(
                            CarriedObligation(
                                plan_path=p,
                                plan_id6=plan_id6,
                                locator=ob.locator,
                                line_no=line_no,
                                row_text=row_text,
                            )
                        )
    except Exception:
        return []
    return out


def evaluate_carrier_obligation(
    repo_root: Path,
    obligation: CarrierObligation,
    *,
    carrier_index: Optional[Dict[str, List[Tuple[str, Optional[str], str]]]] = None,
) -> CloseVerdict:
    """The per-row half of the shared predicate. Returns a `CloseVerdict` (never raises).

    Three escapes, exactly the ones `evaluate_blocking_close` proved:

      HANDOFF   - `- Carrier: <id6>` resolving to a backlog item or a NON-terminal plan.
      SATISFIED - `- Carrier-Evidence: <path>` resolving via the SHARED
                  `resolve_evidence_artifact` (the same resolver `aw backlog set done --evidence` uses),
                  requiring an executed plan or implemented spec (falling through to `- Carrier:`
                  when one is present).
      DECLINED  - `- Carrier-Declined: <reason>` with a non-empty reason. The reason's MERIT is the
                  reviewer's job, exactly as `open_question_error` says of an OQ rationale; requiring a
                  human-judged reason here would be a semantic claim this module cannot make.

    A MALFORMED reference is a FINDING, NOT AN EXCEPTION, following the parse-then-diagnose split the
    sibling evaluators use: `parse_carrier_ids` returns bad tokens instead of raising, so a good token
    beside a bad one still resolves. A gate that crashes on bad input is a gate that gets disabled.
    """
    fields = obligation.fields or {}
    if carrier_index is None:
        try:
            carrier_index = _carrier_index(repo_root)
        except Exception:
            carrier_index = {}

    fixes = (
        "hand it off: add `- Carrier: <id6>` naming an open backlog item or a pending plan "
        "(file one with `aw backlog new`)",
        "cite evidence it is already addressed: add `- Carrier-Evidence: <in-tree artifact path; a cited plan must be executed and a cited spec must be implemented>`",
        "decline it explicitly, with a reason: add `- Carrier-Declined: <why this needs no carrier>`",
    )

    declined = (fields.get(_S.CARRIER_DECLINED_FIELD) or "").strip()
    if declined:
        return CloseVerdict(
            True, "ok", "obligation explicitly declined with a reason", (), "DECLINED"
        )

    evidence = (fields.get(_S.CARRIER_EVIDENCE_FIELD) or "").strip()
    if evidence:
        # Check whether evidence points to a walkthrough (both path generations via attention._classify_tree).
        # Walkthroughs are git-tracked, but carry tracked=False in TREE_POLICY, meaning they carry NO
        # LIFECYCLE STATUS and are filename-only checked; an obligation parked there is never revisited
        # in aw attention (plan 55nuj-zit85 E-03, backlog 31pof-wem18).
        from agent_workflows import attention as _attention

        ev_norm = evidence.replace("\\", "/")
        ev_norm = ev_norm.removeprefix("./")
        policy = _attention._classify_tree(ev_norm)
        if policy is not None and policy.name == "walkthroughs":
            return CloseVerdict(
                False,
                "error",
                f"{obligation.locator}: `Carrier-Evidence: {evidence}` cites a walkthrough; walkthroughs carry no "
                "lifecycle status (`tracked=False`), so an obligation parked there is never revisited",
                fixes,
                None,
                rule=_CARRIER_RULE,
            )
        try:
            resolved = resolve_evidence_artifact(repo_root, evidence)
        except Exception:
            resolved = False
        if resolved:
            plan_unshipped = _evidence_plan_unshipped(repo_root, evidence)
            spec_unshipped = _evidence_spec_unshipped(repo_root, evidence)
            if not plan_unshipped and not spec_unshipped:
                return CloseVerdict(
                    True,
                    "ok",
                    f"satisfied by resolvable evidence {evidence!r}",
                    (),
                    "SATISFIED",
                )
            if not (fields.get(_S.CARRIER_FIELD) or "").strip():
                if plan_unshipped:
                    return CloseVerdict(
                        False,
                        "error",
                        f"{obligation.locator}: `Carrier-Evidence: {evidence}` names a plan that has not shipped (is not in `executed/`)",
                        (
                            "cite the plan once it is executed, or hand off to a live plan with `- Carrier: <id6>`",
                        )
                        + fixes,
                        None,
                        rule=_CARRIER_RULE,
                    )
                else:
                    return CloseVerdict(
                        False,
                        "error",
                        f"{obligation.locator}: `Carrier-Evidence: {evidence}` names a spec that has not shipped (status is not `implemented`)",
                        (
                            "cite the spec once it is implemented, or hand off to an open backlog item or pending plan with `- Carrier: <id6>`",
                        )
                        + fixes,
                        None,
                        rule=_CARRIER_RULE,
                    )
            # An unshipped citation on a row that also names - Carrier: falls through to the
            # HANDOFF arm below instead of being refused (F-08).
        else:
            return CloseVerdict(
                False,
                "error",
                f"{obligation.locator}: `Carrier-Evidence: {evidence}` does not resolve to an in-tree artifact",
                fixes,
                None,
                rule=_CARRIER_RULE,
            )

    raw_carrier = (fields.get(_S.CARRIER_FIELD) or "").strip()
    if raw_carrier:
        good, bad = _S.parse_carrier_ids(raw_carrier)
        if bad:
            return CloseVerdict(
                False,
                "error",
                "{0}: malformed `Carrier` reference(s) {1} (expected a bare 6-char id6)".format(
                    obligation.locator, ", ".join(repr(b) for b in bad)
                ),
                fixes,
                None,
                rule=_CARRIER_RULE,
            )
        problems: List[str] = []
        all_finished: List[str] = []
        finished_verdicts = []
        terminal_verdicts = []
        dangling_verdicts = []
        for id6 in good:
            verdict, detail, finished = _resolve_carrier(
                carrier_index, id6, repo_root=repo_root
            )
            if verdict == "ok":
                return CloseVerdict(
                    True,
                    "ok",
                    f"handed off to carrier {id6}",
                    (),
                    "HANDOFF",
                )
            if verdict == "finished":
                finished_verdicts.append((id6, detail, finished))
            elif verdict == "terminal":
                terminal_verdicts.append((id6, detail, finished))
            else:
                dangling_verdicts.append((id6, detail, finished))
            problems.append(detail)
            for p in finished:
                if p not in all_finished:
                    all_finished.append(p)
        if finished_verdicts and not terminal_verdicts and not dangling_verdicts:
            if all_finished:
                first_path = all_finished[0]
                more_count = len(all_finished) - 1
                evidence_line = "- Carrier-Evidence: {0}{1}".format(
                    first_path,
                    ""
                    if more_count == 0
                    else f" (and {more_count} more finished owner(s))",
                )
                reason = ("{0}: {1}; shipped: add `{2}`, not Carrier-Declined").format(
                    obligation.locator, "; ".join(problems), evidence_line
                )
                remedy_fix = f"cite evidence it was discharged by finished work: add `- Carrier-Evidence: {first_path}`"
                return CloseVerdict(
                    False,
                    "info",
                    reason,
                    (remedy_fix,) + fixes,
                    None,
                    rule=_CARRIER_FINISHED_RULE,
                )
            return CloseVerdict(
                False,
                "info",
                "{0}: {1}".format(obligation.locator, "; ".join(problems)),
                fixes,
                None,
                rule=_CARRIER_FINISHED_RULE,
            )
        if all_finished:
            first_path = all_finished[0]
            more_count = len(all_finished) - 1
            evidence_line = "- Carrier-Evidence: {0}{1}".format(
                first_path,
                ""
                if more_count == 0
                else f" (and {more_count} more finished owner(s))",
            )
            reason = ("{0}: {1}; shipped: add `{2}`, not Carrier-Declined").format(
                obligation.locator, "; ".join(problems), evidence_line
            )
            remedy_fix = f"cite evidence it was discharged by finished work: add `- Carrier-Evidence: {first_path}`"
            return CloseVerdict(
                False,
                "error",
                reason,
                (remedy_fix,) + fixes,
                None,
                rule=_CARRIER_RULE,
            )
        return CloseVerdict(
            False,
            "error",
            "{0}: {1}".format(obligation.locator, "; ".join(problems)),
            fixes,
            None,
            rule=_CARRIER_RULE,
        )

    return CloseVerdict(
        False,
        "error",
        (
            f"{obligation.locator} records an outstanding obligation with NO durable carrier; once this plan reaches "
            "`executed` it classes `done` in `aw attention` and this vanishes with no record"
        ),
        fixes,
        None,
        rule=_CARRIER_RULE,
    )


def evaluate_durable_carrier(
    repo_root: Path,
    *,
    plan_path: Path,
    plan_text: str,
    open_questions=None,
    carrier_index: Optional[Dict[str, List[Tuple[str, Optional[str], str]]]] = None,
) -> List[_core.Drift]:
    """The ONE evaluator for `check.ipd-uncarried-obligation`, shared by both host surfaces.

    `aw check` (via :func:`check_durable_carrier`) and `aw ipd lint --phase pre-transition` (via
    ``ipd_lint._merge_durable_carrier``) both call THIS function, so the sweep and the checkpoint gate
    cannot drift apart in what counts as carried. That single-predicate property is the stated design
    intent of the nearest precedent (:func:`evaluate_review_finding_escalation`) and was asserted
    directly by ``tests/test_durable_capture.py`` (deleted in ``19313eed``; live guard is
    ``tests/test_durable_carrier_shared_predicate.py``).

    Returns AT MOST ONE Drift per plan per rule (at most two: finished unverified at `info`, and
    uncarried/abandoned at `error`), enumerating grouped offending locators selected by descriptive
    budget plus the total count (DECISION 07-77fuj-dij49-D4, plan 21xoz-nij91 E-01).

    Severity is per plan via :func:`carrier_severity_for_plan` for `check.ipd-uncarried-obligation`
    (post-cutover `error`, else the grandfathered advisory tier). `check.ipd-carrier-finished-unverified`
    is always `info` (advisory). Never raises.
    """
    drift: List[_core.Drift] = []
    if open_questions is None:
        try:
            from agent_workflows import open_questions as _oq

            open_questions = _oq.unified_open_questions(repo_root, plan_path, plan_text)
        except Exception:
            open_questions = []
    obligations = _deferred_section_obligations(plan_text) + _question_obligations(
        open_questions, plan_text=plan_text
    )
    if not obligations:
        return drift
    if carrier_index is None:
        try:
            carrier_index = _carrier_index(repo_root)
        except Exception:
            carrier_index = {}

    failures: List[Tuple[CarrierObligation, CloseVerdict]] = []
    for ob in obligations:
        verdict = evaluate_carrier_obligation(
            repo_root, ob, carrier_index=carrier_index
        )
        if not verdict.legitimate:
            failures.append((ob, verdict))
    if not failures:
        return drift

    failures_by_rule: Dict[str, List[Tuple[CarrierObligation, CloseVerdict]]] = {}
    for ob, v in failures:
        r = v.rule or _CARRIER_RULE
        failures_by_rule.setdefault(r, []).append((ob, v))

    for rule in (_CARRIER_FINISHED_RULE, _CARRIER_RULE):
        rule_failures = failures_by_rule.get(rule)
        if not rule_failures:
            continue
        fixes = rule_failures[0][1].fixes

        # Partition rule failures by reason text with leading locator removed (E-04).
        partition_map: Dict[Tuple[str, str], List[str]] = {}
        for ob, v in rule_failures:
            loc = ob.locator
            if v.reason.startswith(loc + ": "):
                sep = ": "
                body = v.reason[len(loc) + 2 :]
            elif v.reason.startswith(loc + " "):
                sep = " "
                body = v.reason[len(loc) + 1 :]
            elif v.reason.startswith(loc):
                sep = ""
                body = v.reason[len(loc) :]
            else:
                sep = ": "
                body = v.reason
            partition_map.setdefault((sep, body), []).append(loc)

        if rule == _CARRIER_FINISHED_RULE:
            header_prefix = f"{len(rule_failures)} obligation(s) name a finished carrier needing verification: "
        else:
            header_prefix = (
                f"{len(rule_failures)} obligation(s) name no durable carrier: "
            )

        from agent_workflows import attention_contract as _ac

        max_len = _ac.MAX_DESCRIPTIVE_LEN

        shown_clauses: List[str] = []
        shown_count = 0
        total_failures = len(rule_failures)

        for (sep, body), locs in partition_map.items():
            # Check if whole partition fits
            clause = f"{', '.join(locs)}{sep}{body}"
            cand_clauses = shown_clauses + [clause]
            cand_shown = shown_count + len(locs)
            cand_hidden = total_failures - cand_shown
            cand_tail = "" if cand_hidden == 0 else f" (and {cand_hidden} more)"
            cand_detail = f"{header_prefix}{'; '.join(cand_clauses)}{cand_tail}"

            if len(cand_detail) <= max_len:
                shown_clauses = cand_clauses
                shown_count = cand_shown
                continue

            # Whole partition does not fit: show as many locators as fit (partial group)
            added_partial = False
            for k in range(len(locs) - 1, 0, -1):
                part_clause = f"{', '.join(locs[:k])}{sep}{body}"
                cand_clauses = shown_clauses + [part_clause]
                cand_shown = shown_count + k
                cand_hidden = total_failures - cand_shown
                cand_tail = f" (and {cand_hidden} more)"
                cand_detail = f"{header_prefix}{'; '.join(cand_clauses)}{cand_tail}"
                if len(cand_detail) <= max_len:
                    shown_clauses = cand_clauses
                    shown_count = cand_shown
                    added_partial = True
                    break

            if not added_partial and shown_count == 0:
                # Floor of one locator (OQ-01)
                part_clause = f"{locs[0]}{sep}{body}"
                shown_clauses = [part_clause]
                shown_count = 1

            break

        hidden_count = total_failures - shown_count
        tail = "" if hidden_count == 0 else f" (and {hidden_count} more)"
        detail = f"{header_prefix}{'; '.join(shown_clauses)}{tail}"

        if rule == _CARRIER_FINISHED_RULE:
            drift.append(
                enrich_drift(
                    _core.Drift(str(plan_path), rule, detail, severity="info"),
                    observed=f"{len(rule_failures)} row(s)/question(s) name a finished carrier whose work has not been verified",
                    required=(
                        "when a carrier finishes, an agent must confirm it did this work and record "
                        "`- Carrier-Evidence:`, or re-point the row"
                    ),
                    recovery=fixes[0] if fixes else "",
                )
            )
        else:
            severity = carrier_severity_for_plan(
                plan_text, repo_root=repo_root, plan_path=plan_path
            )
            drift.append(
                enrich_drift(
                    _core.Drift(str(plan_path), rule, detail, severity=severity),
                    observed=f"{len(rule_failures)} row(s)/question(s) with no `Carrier`, `Carrier-Evidence`, or "
                    "`Carrier-Declined` field",
                    required=(
                        "every outstanding obligation an IPD records must name a durable carrier: an OPEN "
                        "backlog item or a NON-TERMINAL plan (`- Carrier:`), resolvable evidence "
                        "(`- Carrier-Evidence:`; a cited plan must be executed and a cited spec must be implemented), "
                        "or an explicit reason for declining (`- Carrier-Declined:`)"
                    ),
                    recovery=fixes[0] if fixes else "",
                )
            )
    return drift


@_with_scan_once
def check_durable_carrier(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Sweep every PENDING-lane plan for an outstanding obligation with no durable carrier.

    Scoped to pending-lane plans, following the identical grandfathering precedent as
    :func:`check_review_finding_unescalated` and ``check_lifecycle_transitions``: a terminal plan is
    already past the transition this rule gates, and retroactively litigating 527 executed plans would
    be a whole-tree false-positive explosion. The `pre-transition` checkpoint is where a plan HEADING
    for terminal is caught, so nothing is lost by not sweeping the terminal tree.

    The carrier index is built ONCE for the whole sweep rather than per plan.
    """
    drift: List[_core.Drift] = []
    try:
        carrier_index = _carrier_index(repo_root)
    except Exception:
        return drift
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        drift.extend(
            evaluate_durable_carrier(
                repo_root,
                plan_path=p,
                plan_text=text,
                carrier_index=carrier_index,
            )
        )
    return drift


_CARRIER_UNGATED_RULE = "check.ipd-carrier-ungated"
_CARRIER_UNGATED_SHOWN = 5


def evaluate_carrier_ungated(
    repo_root: Path,
    *,
    plan_path: Path,
    plan_text: str,
    open_questions=None,
    state: Optional[Any] = None,
) -> List[_core.Drift]:
    """The pure per-plan evaluator for `check.ipd-carrier-ungated` (carriergate 25tox-bit72 E-02).

    Reports at most ONE `info` Drift per plan enumerating its carried-but-unedged open questions.
    A row is "edged" when ANY declared edge targets the carrier (by edge.id6 alone, accepting any
    status qualifier).
    Excludes deferred questions, rows with Carrier-Evidence or Carrier-Declined and no Carrier,
    and malformed carrier tokens (owned by check.ipd-uncarried-obligation).
    Never raises.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import ipd_lint as _lint
        from agent_workflows import ipd_schema as _ipd_schema

        st_obj = (
            state
            if state is not None
            else _resolve_plan_state_from_text(repo_root, plan_text)
        )
        parsed = None
        if open_questions is None:
            from agent_workflows import open_questions as _oq

            open_questions = _oq.unified_open_questions(
                repo_root,
                plan_path,
                plan_text,
                artifact_id=getattr(st_obj, "id6", None)
                if st_obj is not None
                else None,
            )

        if not open_questions:
            return drift

        if parsed is None:
            parsed = _lint.parse(plan_text, state=st_obj)

        meta_fields = getattr(parsed, "meta_fields", None) or {}
        raw_deps = (meta_fields.get(_ipd_schema.META_ITEM_DEPENDENCIES) or "").strip()
        edges, _valid, _ = _ipd_schema.parse_item_dependencies(raw_deps)
        declared_edge_ids = {
            edge.id6 for edge in (edges or []) if getattr(edge, "id6", None)
        }

        offending: List[Tuple[str, List[str]]] = []
        for oq in open_questions:
            status = (oq.get("Status") or "").strip().lower()
            if status != "open":
                continue
            raw_carrier = (oq.get("Carrier") or "").strip()
            if not raw_carrier:
                continue
            valid_ids, _invalid = _ipd_schema.parse_carrier_ids(raw_carrier)
            if not valid_ids:
                continue
            unedged = [cid for cid in valid_ids if cid not in declared_edge_ids]
            if not unedged:
                continue
            loc = (oq.get("id") or "").strip() or "OQ"
            offending.append((loc, unedged))

        if not offending:
            return drift

        total_count = len(offending)
        shown = offending[:_CARRIER_UNGATED_SHOWN]
        shown_items = [f"{loc} (carrier {', '.join(cids)})" for loc, cids in shown]
        tail = (
            ""
            if total_count <= _CARRIER_UNGATED_SHOWN
            else f" (and {total_count - _CARRIER_UNGATED_SHOWN} more)"
        )
        detail = (
            f"{total_count} open question(s) name a carrier with no declared dependency edge: "
            f"{'; '.join(shown_items)}{tail}"
        )
        drift.append(
            enrich_drift(
                _core.Drift(
                    str(plan_path),
                    _CARRIER_UNGATED_RULE,
                    detail,
                ),
                observed=f"{total_count} open question(s) name a carrier with no declared dependency edge",
                required=(
                    "a plan that must wait for a carried question's answer should declare an "
                    "explicit dependency edge (e.g. `state:backlog:<status>:<carrier>`)"
                ),
                recovery=(
                    f"aw ipd dependencies set {_finding_rel_path(repo_root, plan_path)} "
                    f"state:backlog:<status>:<carrier>"
                ),
            )
        )
    except Exception:
        return []
    return drift


@_with_scan_once
def check_carrier_ungated(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Sweep every PENDING-lane plan for carried open questions with no declared dependency edge.

    Scoped to pending-lane plans, following the identical grandfathering precedent as
    :func:`check_durable_carrier` and :func:`check_review_decision_unescalated`: a terminal plan
    is already past the decision window this rule is about, and litigating the executed corpus would
    be a whole-tree false-positive explosion.
    """
    drift: List[_core.Drift] = []
    try:
        repo_root = Path(repo_root)
        state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
        for p in _iter_type_files(
            repo_root, "plans", include_untracked=include_untracked
        ):
            if "pending" not in p.parts:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            try:
                st_obj = state_map.get(p.resolve())
            except OSError:
                st_obj = None
            drift.extend(
                evaluate_carrier_ungated(
                    repo_root,
                    plan_path=p,
                    plan_text=text,
                    state=st_obj,
                )
            )
    except Exception:
        return drift
    return drift


# ======================================================================================
# lintreach Order 01 (`54vor-paz95`): make the `IPD-*` lint family REACHABLE from the repo-wide sweep.
#
# THE DEFECT THIS CLOSES, measured rather than assumed. Before this, `check_engine` called
# `ipd_lint.parse` in three places but NEVER `ipd_lint.lint_file`, so the entire `IPD-*` diagnostic
# family was invisible to `aw check` and therefore to CI. The reproduction: a scaffolded plan given a
# fabricated `- Readiness: go-pending-approval` with no review verdict in its `## Workflow history`
# yields `IPD-M107` from `aw ipd lint --phase author`, while `aw check plans --agent` returned ZERO
# diagnostics naming that file. So a defect the per-file verb REFUSES could be committed and would sit
# in the tree until someone linted that exact file or tried to execute it.
#
# WHY IT MATTERS BEYOND ONE RULE: `aw check` is what an agent and CI are pointed at for a TREE-WIDE
# verdict, and `aw attention --check` is the fail-closed gate. A rule reachable only from a per-file
# verb fires only when someone ALREADY suspects that file. `IPD-M107` in particular guards a field the
# auto-approve predicate reads FIRST, so the sweep's blindness sat directly upstream of the gate that
# promotes a plan to `approved`.
#
# THE SHAPE IS `check_durable_carrier`'s, MIRRORED AND NOT REINVENTED (see :func:`check_durable_carrier`
# directly above): same pending-lane scope with the same recorded rationale, same one-Drift-per-plan
# enumeration, same fail-isolated call site in `check_content`. The difference is DIRECTION, and it is
# the point of this whole change: `evaluate_durable_carrier` is a check_engine predicate that `ipd_lint`
# calls, whereas this is an `ipd_lint` entry point that check_engine calls. Both give the same property
# `evaluate_review_finding_escalation`'s docstring states as its design intent - the sweep and the
# checkpoint gate cannot drift apart - because there is exactly ONE implementation of the rules.
#
# NOTHING IS RE-IMPLEMENTED HERE, deliberately and as the plan's central constraint. Re-deriving even
# one `IPD-*` rule inside this module would recreate the very drift this change closes. The function
# below contains no rule logic at all: it iterates, calls `lint_file`, and formats.
# ======================================================================================

_IPD_LINT_RULE = "check.ipd-lint-diagnostic"

#: The checkpoint the sweep lints at, and the ONLY defensible one. `author` is the phase valid for an
#: arbitrary pending plan. `pre-transition` was measured CATASTROPHIC for a sweep: 1199 diagnostics
#: across all 76 pending plans at HEAD `cd2e6adb` (1196 of them `IPD-S404`, "not 'performed' at
#: pre-transition"), which is the CORRECT state of any plan that has not executed yet, so sweeping it
#: would mass-fail the tree for being in its normal condition. Review independently measured the same
#: shape (1850 across 104). DO NOT make this configurable and DO NOT default it to the stricter value:
#: a future reader "improving" the sweep that way reintroduces exactly that mass failure, which is why
#: the number is recorded here beside the constant rather than only in the plan.
_IPD_LINT_SWEEP_CHECKPOINT = "author"

#: How many underlying diagnostics one plan's finding enumerates before it summarizes the rest.
#: Mirrors `evaluate_durable_carrier`'s original fixed-five form of DECISION 07-77fuj-dij49-D4 (five, then "(and N more)"), for the same
#: reason: a per-diagnostic Drift would let one badly-formed plan add dozens of lines to every
#: `aw check plans`. The full list always remains one command away via the `recovery` field.
_IPD_LINT_SHOWN = 5


def evaluate_ipd_lint_diagnostics(
    repo_root: Path,
    *,
    plan_path: Path,
    checkpoint: str = _IPD_LINT_SWEEP_CHECKPOINT,
) -> List[_core.Drift]:
    """Run the REAL `ipd_lint.lint_file` on one plan and return at most one umbrella Drift.

    This is the whole of the reachability change: `aw ipd lint` (per file) and `aw check plans` (via
    :func:`check_ipd_lint_reach`) now run the SAME `lint_file`, so the sweep cannot report a different
    verdict from the checkpoint gate. No `IPD-*` rule is re-implemented here; this function iterates
    and formats only.

    `ipd_lint` is imported INSIDE the function body, not at module scope, and that is required rather
    than stylistic: `ipd_lint.lint_file` already imports THIS module lazily (for the dependency
    RESOLUTION checks and the review-escalation/durable-carrier merges), so a module-level import here
    would close an import cycle. The established precedent for this exact pattern in this file is
    `check_scope_drift`, which imports `ipd_lifecycle` in its body for the same reason.

    ADVISORY BY MEASUREMENT: the emitted code is registered `info` in `RULE_REGISTRY`, the only
    severity `artifact_core.drift_exit_code` exempts, so this cannot move any caller's exit code. See
    that registration for why `warning` would NOT have been advisory.

    Never raises: a plan that cannot be read or linted yields no finding rather than breaking the
    sweep, matching every neighbouring plans-type rule.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import ipd_lint as _lint

        result = _lint.lint_file(plan_path, checkpoint=checkpoint)
    except Exception:
        return drift
    diags = list(getattr(result, "diagnostics", None) or [])
    if not diags:
        return drift
    shown = diags[:_IPD_LINT_SHOWN]
    detail = "{0} lint diagnostic(s) at the `{1}` checkpoint: {2}{3}".format(
        len(diags),
        checkpoint,
        "; ".join(f"{d.code} {d.message}" for d in shown),
        "" if len(diags) == len(shown) else f" (and {len(diags) - len(shown)} more)",
    )
    codes = ", ".join(sorted({d.code for d in diags}))
    drift.append(
        enrich_drift(
            _core.Drift(str(plan_path), _IPD_LINT_RULE, detail),
            observed=f"`aw ipd lint --phase {checkpoint}` reports {len(diags)} diagnostic(s) ({codes})",
            required=(
                "a plan must satisfy the `IPD-*` structural/state contract that "
                "`aw ipd lint` enforces, so a defect the per-file verb refuses cannot sit "
                "committed unnoticed"
            ),
            recovery=f"aw ipd lint {_finding_rel_path(repo_root, plan_path)} --phase {checkpoint}",
        )
    )
    return drift


@_with_scan_once
def check_ipd_lint_reach(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Sweep every PENDING-lane plan through the real `ipd_lint.lint_file` at the `author` checkpoint.

    PENDING-LANE SCOPE, AND IT IS WHAT MAKES `aw check` AND `aw doctor` AGREE (plan OQ-02/E-03,
    DECISION 02-54vor-paz95-D3). The hazard OQ-02 names is measured and specific: `_iter_type_files` skips
    retired paths unless `include_retired=True`, `executed/` counts as retired, and `doctor.py` passes
    `include_retired=True` UNCONDITIONALLY while `check_engine.check_types` defaults it to False -
    which already produced a real zero-versus-one disagreement between the two surfaces on the
    `check.id6-collision` rule. The `"pending" not in p.parts` guard below does not consult
    `include_retired` at all, so the two surfaces traverse an IDENTICAL set BY CONSTRUCTION rather than
    by coincidence, and no pending plan is excluded by the retired filter either (measured: 0 of 76
    pending plans are `is_retired`).

    IT ALSO COSTS NOTHING IN COVERAGE, which is why the constraint is free to satisfy.
    `ipd_lint.lint_text` returns `DISPOSITION_LEGACY` with NO diagnostics for any plan in a terminal
    directory unless the checkpoint is `post-transition` (see `_is_terminal_dir`), so linting the
    terminal corpus at `author` is guaranteed empty: measured at HEAD `cd2e6adb`, 626 of 702 plans
    returned `legacy/not evaluated`. Sweeping them would buy 626 file reads and 626 parses for a
    result that cannot contain a finding. The motivating defect (a fabricated `- Readiness:` on a plan
    heading for approval) lives in the pending lane by definition.

    This is the same scope, with the same reasoning, that every other pending-scoped plans rule in this
    module already uses: :func:`check_durable_carrier`, :func:`check_review_finding_unescalated`,
    ``check_lifecycle_transitions``, and the rule behind `check.review-decision-unescalated`.

    NOTE ON CITING THAT LAST ONE BY RULE ID RATHER THAN BY SYMBOL, since it looks inconsistent: its
    former test (`tests/test_review_decisions.py`) asserted wiring-exactly-once by counting that symbol's
    occurrences in this file's source text (a code pin removed in `80db6750c` under P16; the file was
    deleted in `19313eed`). That brittleness was a known pattern in this repository (see
    `tests/test_durable_capture.py`, deleted in `19313eed`, which removed its own two `inspect.getsource`
    pins for the same reason); citing the rule id was chosen to sidestep it. While the constraint no
    longer binds, citing by rule id is kept for historical continuity.
    """
    drift: List[_core.Drift] = []
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import plans as _plans

    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)

    # Widening include_retired=True is deliberate (plan 76cap-nuy42 E-04): include_retired is the exact
    # flag that produced a measured zero-versus-one check.id6-collision disagreement between
    # aw check and doctor.py. Widening it here allows check_ipd_lint_reach to reach the terminal
    # tree for the cheap path/status predicate only, keeping the full lint scoped to pending/ so the
    # two surfaces (aw check and aw ipd lint) report the identical file set by construction.
    all_plans = list(
        _iter_type_files(
            repo_root,
            "plans",
            include_untracked=include_untracked,
            include_retired=True,
        )
    )
    _lint._prewarm_review_staleness([p for p in all_plans if "pending" in p.parts])

    for p in all_plans:
        if "pending" in p.parts:
            drift.extend(evaluate_ipd_lint_diagnostics(repo_root, plan_path=p))
            continue

        anchor = _lint._dir_of(p)
        if not _lint._is_terminal_dir(anchor):
            continue

        # Fast path: consult the cached artifact_meta state before reading/parsing the full file.
        # Only fall back to reading disk when the plan is uncached, missing date/status, or fails
        # the path/status predicate (so diagnostics always reflect the authoritative file check).
        st_cached = state_map.get(p)
        if st_cached is None:
            try:
                st_cached = state_map.get(p.resolve())
            except OSError:
                st_cached = None
        if st_cached is not None:
            cached_date = _lint._resolve_state_date(st_cached, path=p)
            if cached_date is not None:
                if not _lint._m105_terminal_date_applies(cached_date):
                    continue
                cached_status = _plans._status_from_state(st_cached)
                if cached_status is not None and not _schema._check_path_status(
                    cached_status, anchor
                ):
                    continue

        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue

        st_date = _meta.read_text(text, record_type="ipd")
        raw_date = _lint._resolve_state_date(st_cached or st_date, path=p)
        if not _lint._m105_terminal_date_applies(raw_date):
            continue

        status = _plans._status_from_state(st_cached) if st_cached is not None else None
        if status is None:
            status = _plans._status_from_state(st_date)
        if status is None:
            continue

        errs = _schema._check_path_status(status, anchor)
        if not errs:
            continue

        diags = [
            _lint.Diagnostic(0, 0, _lint.C_META_PATH, f"{me.field}: {me.message}")
            for me in errs
        ]
        shown = diags[:_IPD_LINT_SHOWN]
        detail = "{0} lint diagnostic(s) at the `{1}` checkpoint: {2}{3}".format(
            len(diags),
            "author",
            "; ".join(f"{d.code} {d.message}" for d in shown),
            ""
            if len(diags) == len(shown)
            else f" (and {len(diags) - len(shown)} more)",
        )
        codes = ", ".join(sorted({d.code for d in diags}))
        drift.append(
            enrich_drift(
                _core.Drift(str(p), _IPD_LINT_RULE, detail),
                observed="`aw ipd lint --phase {0}` reports {1} diagnostic(s) ({2})".format(
                    "author", len(diags), codes
                ),
                required=(
                    "a plan must satisfy the `IPD-*` structural/state contract that "
                    "`aw ipd lint` enforces, so a defect the per-file verb refuses cannot sit "
                    "committed unnoticed"
                ),
                recovery="aw ipd lint {0} --phase {1}".format(
                    _finding_rel_path(repo_root, p), "author"
                ),
            )
        )
    return drift


_ORCH_NOT_REVIEW_READY_RULE = "check.orchestrator-not-review-ready"


@_with_scan_once
def check_orchestrator_not_review_ready(
    repo_root: Path, include_untracked: bool = False
) -> List[_core.Drift]:
    """Flag pending orchestrators heading for review/approval that are not review-ready (spec 76hik-sih74 2.5d).

    Scoped to pending orchestrators whose status is `to-review`, `reviewed`, `approved` or `auto-approved`.
    Draft orchestrators and terminal plans are skipped.
    """
    drift: List[_core.Drift] = []
    try:
        from agent_workflows import orchestrator_readiness as _orch
        from agent_workflows import ipd_schema as _schema

        memberships = _orch.resolve_all_set_memberships(repo_root)
    except Exception:
        return drift

    state_map = _meta_state_map(repo_root, "ipd", load_fields=True)
    for p in _iter_type_files(repo_root, "plans", include_untracked=include_untracked):
        if "pending" not in p.parts:
            continue
        st_obj, _ = _meta_state_for_cached_path(p, state_map, errors="replace")
        if st_obj is None:
            continue

        raw_kind = _meta_single_token(
            (getattr(st_obj, "fields", None) or {}).get("plan_role")
        )
        if not raw_kind or raw_kind.strip("'\"").lower() != _schema.KIND_ORCHESTRATOR:
            continue

        raw_stat = st_obj.legacy_raw_status or st_obj.status
        stat = (
            raw_stat.split()[0].strip("'\"").lower()
            if raw_stat and raw_stat.strip()
            else "draft"
        )
        if stat not in ("to-review", "reviewed", "approved", "auto-approved"):
            continue

        setid = st_obj.legacy_raw_set or st_obj.set_id or ""
        active_membership = memberships.get(setid) if memberships else None

        ready_res = _orch.review_readiness(
            repo_root, p, ask=False, membership=active_membership
        )
        if not ready_res.ready:
            for f in ready_res.findings:
                detail = f"{f.code} ({f.subject}): {f.detail}; remedy: {f.remedy}"
                drift.append(
                    enrich_drift(
                        _core.Drift(str(p), _ORCH_NOT_REVIEW_READY_RULE, detail),
                        observed=f"{f.code} on {f.subject}",
                        required="orchestrator must be review-ready before review or approval",
                        recovery=f.remedy,
                    )
                )
    return drift

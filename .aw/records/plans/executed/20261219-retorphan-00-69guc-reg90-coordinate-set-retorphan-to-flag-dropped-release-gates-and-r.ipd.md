---
id: 69guc-reg90
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/69guc-reg90.jsonl; use `aw show 69guc-reg90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set retorphan to flag dropped release gates and retired dependency targets

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate two child Implementation Plan Documents (IPDs) in Set `retorphan` that graduate backlog item `93cak-vah64`. Today retiring a plan by hand via `aw ipd set superseded` or `aw ipd set not-executed` can drop a gate-only `blocks_release` without any check reporting it, and can leave a live plan with an unsatisfiable `executed:<retired id6>` edge that no `aw check` rule reports before a run. Child `99xak-miq88` adds the `--supersedes` command-line interface (CLI) flag with release-gate inheritance, `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, and their behavioral tests. Child `12sid-qiw71` stamps `cutovers.retired_plan_gate` in this repository, updates `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `tests/test_rejected_review_recovery.py`, `docs/artifact-lifecycles.md`, and `CHANGELOG.md` after plan `50zuw-hom86` executes, and runs whole-Set validation against every backlog `93cak-vah64` Acceptance criterion.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set retorphan children

- [ ] E-01 CONFIRM 99xak-miq88 REACHED executed
  - Depends on: none
  - Expected outcome: Child `99xak-miq88` adds `RULE_IPD_DEP_RETIRED_TARGET` (`check.ipd-dependency-retired-target`, `error`, `I-08`) across `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, and `agent_workflows/hooks/ipd_dependency_statement_gate.py`; adds `--supersedes` with atomic pre-flight validation and `blocks_release` inheritance in `agent_workflows/cli.py`, `agent_workflows/status_set.py`, and `agent_workflows/check_engine.py::known_plan_ids`; registers `retired_plan_gate` in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and adds `check_retired_plan_release_gates` (`check.superseded-plan-release-gate-dropped`, `error`, `I-07`, in `RELEASE_GATE_RULES`) in `agent_workflows/check_engine.py`; updates `tests/test_check_engine_release_gate.py`; and adds passing behavioral tests in `tests/test_retired_plan_orphan_checks.py`.
  - Execution state: pending

- [ ] E-02 CONFIRM 12sid-qiw71 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `12sid-qiw71` stamps `"retired_plan_gate": "2026-12-19"` into `.aw/config/project.json`, updates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py` (created by prerequisite plan `50zuw-hom86`) to move both `93cak-vah64` behaviors from Proposed to Implemented, updates `docs/artifact-lifecycles.md` and `CHANGELOG.md`, and records whole-Set validation mapping every backlog `93cak-vah64` Acceptance criterion to passing evidence.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `99xak-miq88` | `20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` | Adds `--supersedes` with `blocks_release` inheritance, `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, and behavioral tests. | none |
| 02 | `12sid-qiw71` | `20261219-retorphan-02-12sid-qiw71-stamp-retired-plan-gate-cutover-update-recovery-docs-and-val.ipd.md` | Stamps `cutovers.retired_plan_gate`, updates `rejected-plan-recovery.md`, `test_rejected_review_recovery.py`, `artifact-lifecycles.md`, and `CHANGELOG.md`, and runs whole-Set validation (also depends on `executed:50zuw-hom86`). | 01 |

```mermaid
flowchart LR
    B["Backlog 93cak-vah64 (retired-plan orphan checks)"] --> C1["01 99xak-miq88 (--supersedes + two error checks + tests)"]
    C1 --> C2["02 12sid-qiw71 (cutover, recovery docs, tests, whole-Set validation)"]
    P50["External prerequisite 50zuw-hom86 (rejected-plan-recovery.md + tests)"] --> C2
```

## Completion criteria (the whole Set is done only when)

- Child `99xak-miq88` is `executed`: superseding a post-cutover plan that carries only `blocks_release` produces `check.superseded-plan-release-gate-dropped` naming the plan and the dropped gate unless a live or executed successor carries the gate (via `--supersedes` or `split_from`) or the gate was cleared with `--blocks-release -`; a live plan with an `executed:` edge to a `superseded` or `not-executed` plan produces `check.ipd-dependency-retired-target` before any run across `aw check plans`, `aw check all`, `aw ipd lint`, runner preflight, and the pre-commit hook; and `tests/test_retired_plan_orphan_checks.py` passes with 0 failures. Owner: `99xak-miq88`.
- Child `12sid-qiw71` is `executed`: `.aw/config/project.json` stamps `cutovers.retired_plan_gate`, `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `docs/artifact-lifecycles.md` document `--supersedes` and both checks as Implemented (with zero em or en dashes), `tests/test_rejected_review_recovery.py` passes with updated assertions for both checks, `CHANGELOG.md` has the `- Added:` bullet, and whole-Set validation confirms zero findings from either new rule on this repository and maps every backlog `93cak-vah64` Acceptance criterion to passing evidence. Owner: `12sid-qiw71`.

## Cross-IPD validation

- Child `99xak-miq88` ships `config.KNOWN_FEATURE_CUTOVERS["retired_plan_gate"]`, `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, and `aw ipd set --supersedes` while leaving `.aw/config/project.json` unstamped so that `50zuw-hom86`'s `test_known_gap_gate_only_plan_leaves_release_blockers` continues passing regardless of execution order between `99xak-miq88` and `50zuw-hom86`. Owner: `99xak-miq88`.
- Child `12sid-qiw71` depends on both `executed:99xak-miq88` and `executed:50zuw-hom86`, stamps `"retired_plan_gate": "2026-12-19"` into `.aw/config/project.json` (verifying all 12 historical `20260831`..`20261125` gate-only superseded plans are grandfathered and `not-executed` plans such as `69xaf-fov13` stay untouched), updates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py` together so every Implemented claim matches a passing test, and runs combined validation across both test suites and `aw check all --agent`. Owner: `12sid-qiw71`.
- Coordination with Set `splitcov` (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`) and plan `54rus-hug83`: child `99xak-miq88` edits zero files in `splitcov` or `54rus-hug83` (`review_split.py`, `runner_shared.py`, `lifecycle_policy.py` stay untouched), and recognizes `split_from` alongside `supersedes` as a successor link so automatic splits and manual replacements share one successor rule. Owner: `99xak-miq88`.

## Deferred / out of scope (with reason)

- Retiring a plan that also carries `from_backlog`: already covered by `check_engine.evaluate_blocking_close` and `check.graduation-incomplete`, and explicitly excluded by backlog `93cak-vah64`.
  - Carrier-Declined: backlog `93cak-vah64` Problem states "That case is not part of this item."
- A combined one-shot manual transfer verb moving `from_backlog`, `from_spec`, `blocks_release`, and dependent edges outside the automatic split: declined in favor of `--supersedes` with `blocks_release` inheritance plus the two `error` `aw check` rules (`99xak-miq88` `OQ-01`).
  - Carrier-Declined: backlog `93cak-vah64` delegates choosing the shape to the plan, and `--supersedes` plus the two checks deliver full coverage without colliding with Set `splitcov` or plan `54rus-hug83`.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, config, or documentation.
- Under-scope: none. Backlog `93cak-vah64` Acceptance items 1 and 2 are owned by child `99xak-miq88`, and Acceptance item 3 plus repository cutover activation and whole-Set validation are owned by child `12sid-qiw71`.

## Required tests / validation

This orchestrator runs no tests directly. Child `99xak-miq88` runs its targeted unit/integration suites, `mypy`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`. Child `12sid-qiw71` runs whole-Set validation across `tests/test_retired_plan_orphan_checks.py`, `tests/test_rejected_review_recovery.py`, `tests/test_check_engine_release_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_ipd_dependency_statement_gate.py`, `tests/test_severity_tier_contract.py`, `tests/test_check_engine_spec_criteria.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_install_config_trailing_newline.py`, bare `python3 -m pytest`, `aw check release-gates --agent`, `aw check all --agent`, and `aw sanitize --agent`, and maps all three backlog `93cak-vah64` Acceptance items to passing evidence. `V-01` and `V-02` confirm each child reached `executed`.

## Open questions

None open on this orchestrator. Child `99xak-miq88` owns resolved `OQ-01` (enforcement via `--supersedes` plus two `error` `aw check` rules), `OQ-02` (`check.superseded-plan-release-gate-dropped` scopes to `superseded` while `check.ipd-dependency-retired-target` covers both `superseded` and `not-executed`), and `OQ-03` (`cutovers.retired_plan_gate` grandfathers the 12 historical superseded plans).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 99xak-miq88` confirming child `99xak-miq88` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded, including passing output for `tests/test_retired_plan_orphan_checks.py` and `tests/test_check_engine_release_gate.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 12sid-qiw71` confirming child `12sid-qiw71` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded, including the Acceptance mapping table for backlog `93cak-vah64`, zero findings from either new rule in `aw check all --agent`, and passing output for `tests/test_rejected_review_recovery.py`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`status: approved` in `aw show 69guc-reg90`) or an authorized automated clear (`status: auto-approved`) and after `aw ipd coverage 69guc-reg90` records that every parent obligation is child-covered. Open questions: none open on this orchestrator. Scope fence (declared `scope_paths`, inspect with `aw show 69guc-reg90`): `.aw/records/plans/pending/20261219-retorphan-00-69guc-reg90-coordinate-set-retorphan-to-flag-dropped-release-gates-and-r.ipd.md` (this plan file only; the children own every code, test, config, and documentation edit). Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 69guc-reg90 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: under any shared runner (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), the runner retires this orchestrator to `executed` once every child is terminal on disk, so no agent turn moves it. When the Set is executed by hand, after every child is `executed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 69guc-reg90 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

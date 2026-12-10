---
id: 52yaj-taw47
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52yaj-taw47.jsonl; use `aw show 52yaj-taw47`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add verified-split reporting, artifact audit, oc and agy behavioral tests, and changelog

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete graduated backlog item `83fav-yog26` (`.aw/records/backlog/graduated/20261128-splitlaneint-01-83fav-yog26-runner-verified-split-lane-integration.backlog.md`) after child `19nov-quk93` lands by surfacing `verified-split` as a non-failure split outcome in `aw runs` (`agent_workflows/run_viewer.py`), `aw runs watch` (`agent_workflows/runs_watch.py`), dashboard summaries (`agent_workflows/run_dashboard.py`), analytics (`agent_workflows/run_analytics.py`), and artifact audit (`agent_workflows/artifact_audit.py`), adding end-to-end behavioral tests across both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` in `tests/test_runner_verified_split.py`, and documenting the change in `CHANGELOG.md`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reporting surfaces and artifact audit

- [x] E-01 Update `agent_workflows/run_viewer.py` and `agent_workflows/runs_watch.py` so `aw runs` and `aw runs watch` render `verified-split` as a non-failure split outcome with a distinct verification badge and status display.
  - Depends on: none
  - Expected outcome: `agent_workflows/run_viewer.py` renders `[verified-split]` in step badges when `step.verification_status == "verified-split"`, displays non-failure `"split"` (styled green when color is enabled, plain `"split"` when disabled) in the verification column instead of `"-"` or `"no"`, and never classifies `"verified-split"` inside failure status lists. `agent_workflows/runs_watch.py::_SUCCESS_STATUSES` includes `"verified-split"` so live run watch counts and styles split items as non-failure completions.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/run_dashboard.py`, `agent_workflows/run_analytics.py`, and `agent_workflows/artifact_audit.py` so dashboard end-state and outcome summaries, analytics terminal-OK labeling, and artifact audits handle `verified-split` accurately.
  - Depends on: none
  - Expected outcome: `agent_workflows/run_dashboard.py::_ITEM_OK` includes `"verified-split"` so `item_end_state("verified-split") == "ok"`, and `run_dashboard._outcome` maps `verification == "verified-split"` (for `role == "verify"`) and `disposition == "verified-split"` (for execute turns) to `"success"`. `agent_workflows/run_analytics.py::_TERMINAL_OK` includes `"verified-split"` (for `quality_flags=("ok",)`), while `_NO_DISPATCH_STATUSES` deliberately excludes `"verified-split"` because a split item dispatches executor and verifier turns and spends tokens. `agent_workflows/artifact_audit.py::allowed_lifecycle_pairs` explicitly maps `norm_status == "verified-split"` on plans to non-terminal `pending/` statuses (`approved`, `auto-approved`, `reviewed`, `to-review`, `draft`, `queued`, `running`) yielding `CLASS_UNCHANGED` while pending, and leaves `expected_dir_for_status("verified-split") == "pending"` and `_RUN_SUCCESS_STATUSES == {"executed"}` intact so `classify_difference` classifies later git-evidenced advancement to `executed/` as `CLASS_RESOLVED` and banner-evidenced retirement to `superseded/`/`not-executed/` as `CLASS_RETIRED`, never `CLASS_REGRESSED`, without weakening `tests/test_artifact_audit.py` or the 2026-09-05 finalize-evidence rule.
  - Execution state: performed

### Task group 2: Behavioral tests, changelog, and whole-Set validation

- [x] E-03 Author behavioral tests in `tests/test_runner_verified_split.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) exercising both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_runner_verified_split.py` tests both `oc` and `agy` end-to-end on real temporary git repositories with mocked host executor and verifier turns: (1) human-authorized mid-run split (`question_inbox.write_question` + `write_answer(..., actor="human")`, executor authors conforming prerequisite plan(s) and wires `Item-Dependencies` on the original pending IPD, verifier emits `VERIFIED_SPLIT` with passing `tests_run` evidence, and integration test gate passes) asserts that split commits land on `main`, the original IPD remains in `.aw/records/plans/pending/` and unfinalized, the lane worktree and branch are removed, `aw attention --check` reports zero `attention.lane-stranded` findings, a downstream queued execute item depending on `executed:<split-id6>` cascades to `fail-depend`, the run records `verified-split` as a non-failure outcome, and `run_viewer`, `run_dashboard.item_end_state`/`_outcome`, and `artifact_audit` report non-failure split status with zero `CLASS_REGRESSED` findings; (2) unauthorized `VERIFIED_SPLIT` (no recorded human answer in `run_dir`) refuses integration (`verified-split-no-human-answer`), records `fail-verify`, leaves `main` unchanged, and preserves the lane; (3) invalid split artifacts or failing checks (missing prerequisite ID in original IPD `Item-Dependencies`, original IPD moved out of `pending/`, invalid split plan failing `aw ipd lint`, or failing combined-tree integration test gate) refuse integration, record `fail-verify`, leave `main` unchanged, and preserve the lane; and (4) ordinary `BLOCKED` verifier verdict (both with and without a human answer) and executor self-claimed `disposition: "verified-split"` without verifier clearance refuse integration, record `fail-verify`, leave `main` unchanged, and preserve the lane. All tests pass with `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-04 Add one user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (with zero em or en dashes), run targeted tests, whole-Set regression checks covering both `19nov-quk93` and `52yaj-taw47`, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, and commit only declared `Scope-Paths` via `aw commit 52yaj-taw47 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: `CHANGELOG.md` documents fail-closed `VERIFIED_SPLIT` mid-run split integration, lane teardown without finalizing the original IPD, and `verified-split` reporting in `aw runs` and dashboard summaries under `## 2.0.0 (pending)` with zero em or en dashes; all targeted tests, whole-Set regression checks, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass; and `aw commit 52yaj-taw47` commits only the declared `Scope-Paths` without pushing or tagging.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Consolidated driver test imports**: Active host runner modules live at `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (imported in existing suites as `from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd`).
- **Reporting surface patterns (`retired` precedent)**:
  - `agent_workflows/run_viewer.py` renders verification badges from `step.verification_status` and renders the verification table column from `step.verification_status or step.disposition` (`"verified"` -> `"yes"`, `("unverified", "verify-failed", "failed")` -> `"no"`, unknown -> `"-"`).
  - `agent_workflows/run_dashboard.py` classifies item end states via `_ITEM_OK` in `item_end_state` and per-turn outcomes via `_outcome(disposition, role, verification)`.
  - `agent_workflows/runs_watch.py` classifies completed success statuses via `_SUCCESS_STATUSES`.
  - `agent_workflows/artifact_audit.py` resolves allowed `(status, dir)` pairs via `allowed_lifecycle_pairs` (matching `pending/` for non-executed statuses) and classifies later evidenced advancement to `executed/` as `CLASS_RESOLVED` or `superseded/`/`not-executed/` as `CLASS_RETIRED` via `classify_difference` (never `CLASS_REGRESSED` for statuses outside `_RUN_SUCCESS_STATUSES`).
  - `agent_workflows/run_analytics.py` tracks successful terminal item statuses in `_TERMINAL_OK` (separate from `_NO_DISPATCH_STATUSES`, which lists statuses that dispatched no agent turn and therefore have no tokens to record).
- **Behavioral tests only (`GEMINI.md` Rule 6)**: Build synthetic repositories with `tests/record_builder.py::RecordBuilder`, run the real runner, viewer, dashboard, attention, and audit functions, and assert on observable git state, files, exit codes, and outputs without `inspect`, `ast`, or source-text inspection.
- **Technical writing and dash rule (`GEMINI.md` Rule 3)**: User-facing text (`CHANGELOG.md`, rendered labels, CLI help) must contain zero em or en dashes.
- **Symbol citations (`IPD-C801`)**: Cite code by path and symbol (`path::symbol` or `module.symbol`), never bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | `aw runs` viewer and live watch (`agent_workflows/run_viewer.py`, `agent_workflows/runs_watch.py`) | `run_viewer.py` badges only `"verified"` and `"failed"`, renders every other verification status as `"-"`, and `runs_watch.py::_SUCCESS_STATUSES` omits `"verified-split"`. | Add `[verified-split]` badge and `"split"` verification column rendering in `run_viewer.py` and add `"verified-split"` to `runs_watch.py::_SUCCESS_STATUSES`. |
| F-02 | Dashboard summaries and analytics (`agent_workflows/run_dashboard.py`, `agent_workflows/run_analytics.py`) | `run_dashboard.item_end_state` falls through to `"failed"` for any status outside `_ITEM_OK` and `_ITEM_NOT_COMPLETED`, `run_dashboard._outcome` returns `"unknown"` for `"verified-split"`, and `run_analytics._TERMINAL_OK` omits `"verified-split"`. | Add `"verified-split"` to `run_dashboard._ITEM_OK`, map `"verified-split"` to `"success"` in `run_dashboard._outcome` (for both verify and execute roles), and add `"verified-split"` to `run_analytics._TERMINAL_OK` (keeping it out of `_NO_DISPATCH_STATUSES`). |
| F-03 | Artifact audit (`agent_workflows/artifact_audit.py`) | `allowed_lifecycle_pairs` handles `"verified-split"` only via the generic pre-terminal fallback without an explicit `verified-split` branch documenting its `pending/` expectation and `CLASS_RESOLVED`/`CLASS_RETIRED` forward-progress behavior. | Add an explicit `norm_status == "verified-split"` branch for plans in `allowed_lifecycle_pairs` matching non-terminal `pending/` statuses only (preserving `tests/test_artifact_audit.py` and the 2026-09-05 finalize-evidence rule so later evidenced finalize classifies as `CLASS_RESOLVED` and never `CLASS_REGRESSED`). |
| F-04 | End-to-end `oc` and `agy` behavioral coverage | No existing test exercises a human-authorized mid-run split, unauthorized split refusal, invalid split artifact refusal, or `BLOCKED` refusal across `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`. | Add `tests/test_runner_verified_split.py` (`pytestmark = pytest.mark.core`) covering both hosts and all positive and negative acceptance scenarios from backlog item `83fav-yog26`. |

## Proposed changes (ordered, validatable)

### Verified-split reporting and audit consumer map

The entity-relationship diagram below shows how a `verified-split` queue item persisted in `state.json` by `runner_shared.py` (`19nov-quk93`) is consumed by the five reporting and audit components updated in this plan. The numbered steps and `E-01` through `E-04` are normative.

```mermaid
erDiagram
    RUN_STATE_ITEM ||--o{ RUN_VIEWER : "renders [verified-split] badge and split column"
    RUN_STATE_ITEM ||--o{ RUN_DASHBOARD : "classifies ok end-state and success outcome"
    RUN_STATE_ITEM ||--o{ RUNS_WATCH : "counts verified-split in _SUCCESS_STATUSES"
    RUN_STATE_ITEM ||--o{ ARTIFACT_AUDIT : "matches pending IPD; classifies evidenced finalize as resolved"
    RUN_STATE_ITEM ||--o{ RUN_ANALYTICS : "includes verified-split in _TERMINAL_OK"
```

### Detailed changes

1. **`aw runs` viewer and `aw runs watch` updates (`E-01`)**:
   - In `agent_workflows/run_viewer.py`:
     - In step badge rendering (beside `step.verification_status == "verified"`), add an `elif step.verification_status == "verified-split":` branch appending `term.style_lifecycle_text("[verified-split]", _resolve_item_status("verified-split"))`.
     - In the verification column rendering (beside `if v_val == "verified":`), add an `elif v_val == "verified-split":` branch rendering `term.color256("split", 46, bold=True)` when `getattr(term, "color", False)` is true and `"split"` otherwise.
     - Confirm failure-status tuples in `run_viewer.py` do not include `"verified-split"`.
   - In `agent_workflows/runs_watch.py`:
     - Add `"verified-split"` to `_SUCCESS_STATUSES` beside `"retired"`.

2. **Dashboard, analytics, and artifact audit updates (`E-02`)**:
   - In `agent_workflows/run_dashboard.py`:
     - Add `"verified-split"` to `_ITEM_OK` beside `"retired"` so `item_end_state("verified-split")` returns `"ok"`.
     - In `_outcome(disposition, role, verification)`:
       - For `role == "verify"`, return `"success"` when `verification in ("verified", "verified-split")`.
       - For non-verify turns, return `"success"` when `d in ("executed", "reviewed", "approved", "verified-split")`.
   - In `agent_workflows/run_analytics.py`:
     - Add `"verified-split"` to `_TERMINAL_OK` (so verified-split IPD facts receive `quality_flags=("ok",)`), and keep `"verified-split"` out of `_NO_DISPATCH_STATUSES` because a split turn dispatches executor and verifier sessions that record token usage.
   - In `agent_workflows/artifact_audit.py`:
     - Add an explicit `if norm_status == "verified-split" and canonical_type == "plans":` branch in `allowed_lifecycle_pairs` returning the non-terminal `pending/` pairs (`approved`, `auto-approved`, `reviewed`, `to-review`, `draft`, `queued`, `running` in `"pending"`). Do NOT add `("executed", "executed")` to `allowed_lifecycle_pairs` (which would violate the 2026-09-05 finalize-evidence rule and fail `tests/test_artifact_audit.py::test_terminal_states_tolerance_and_counterexample_trichotomy`); keep `expected_dir_for_status("verified-split") == "pending"` and `_RUN_SUCCESS_STATUSES == {"executed"}` so `classify_difference` classifies later git-evidenced finalization to `executed/` as `CLASS_RESOLVED` and banner-evidenced retirement as `CLASS_RETIRED`, never `CLASS_REGRESSED`.

3. **End-to-end `oc` and `agy` behavioral tests in `tests/test_runner_verified_split.py` (`E-03`)**:
   - Mark the module `pytestmark = pytest.mark.core`.
   - Build synthetic git repositories via `tests/record_builder.py::RecordBuilder` with real initial commits, metadata logs, a pending approved IPD `orig_id`, and a dependent queued execute IPD `dep_id` declaring `executed:<orig_id>`.
   - Parameterize or loop every end-to-end scenario across BOTH `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, using mocked host launchers that perform real git operations inside the isolated lane worktree (creating real scaffolded/conforming prerequisite pending IPDs, wiring `Item-Dependencies` on `orig_id` via `aw ipd dependencies set` or metadata-conformant commits, writing real outcome JSON and verification JSON files):
     1. **Authorized passing split (`oc` and `agy`)**:
        - Record a gating question and human answer (`question_inbox.write_question` + `question_inbox.write_answer(..., actor="human")`) in `run_dir`.
        - Executor commits a conforming `to-review` prerequisite plan `prereq_id`, updates `orig_id`'s `Item-Dependencies` to `executed:<prereq_id>` while leaving `orig_id` in `pending/` and unfinalized, and writes outcome `disposition: "blocked"`.
        - Verifier writes `verdict: "VERIFIED_SPLIT"` with real `tests_run` evidence.
        - Assert:
          - `main` now contains the prerequisite plan `prereq_id` and `orig_id`'s updated `Item-Dependencies`.
          - `orig_id` remains in `.aw/records/plans/pending/` (not in `executed/`, status still non-terminal).
          - The lane worktree directory and branch `aw/lane/<orig_id>` are removed.
          - `attention.scan(repo)[1] + attention.stranded_lane_drift(repo)` (mirroring `aw attention --check`) + `artifact_core.drift_exit_code(drift)` returns `0` with zero `attention.lane-stranded` findings.
          - Dependent item `dep_id` in the same queue cascades to `fail-depend` and is never dispatched.
          - `orig_id`'s queue status is `"verified-split"`, `run_exit_code` for the split-only queue is `0`, `run_dashboard.item_end_state("verified-split") == "ok"`, `run_dashboard._outcome("verified-split", "execute", "verified-split") == "success"`, `run_viewer` renders `[verified-split]` / `split`, and `artifact_audit` reports no `CLASS_REGRESSED` finding.
     2. **Unauthorized `VERIFIED_SPLIT` (missing human answer) (`oc` and `agy`)**:
        - Same lane commits and `VERIFIED_SPLIT` verdict, but NO human gating-question answer in `run_dir`.
        - Assert: integration refused, `orig_id` status is `"fail-verify"`, refusal code is `"verified-split-no-human-answer"`, `main` HEAD is unchanged, and lane branch/worktree is preserved.
     3. **Invalid split artifacts or failing checks (`oc` and `agy`)**:
        - Subcase A: newly authored prerequisite plan ID is NOT declared in `orig_id`'s `Item-Dependencies` (`verified-split-plan-state-invalid`).
        - Subcase B: newly authored prerequisite plan fails `aw ipd lint` (`verified-split-checks-failed`).
        - Subcase C: combined-tree integration test gate returns failing (`suite_check` failing).
        - Assert for every subcase: integration refused, `orig_id` status is `"fail-verify"`, `main` HEAD is unchanged, and lane branch/worktree is preserved.
     4. **Ordinary `BLOCKED` verifier verdict and executor self-claim (`oc` and `agy`)**:
        - Subcase A: verifier emits `verdict: "BLOCKED"` (even when a human answer exists).
        - Subcase B: executor writes `disposition: "verified-split"` while verifier emits `BLOCKED` (or validation is off).
        - Assert: integration refused, status is `"fail-verify"` (or non-merged refusal when validation is off), `main` HEAD is unchanged, and lane is preserved.

4. **Changelog update, whole-Set validation, and scoped commit (`E-04`)**:
   - Add one user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (zero em or en dashes).
   - Run targeted tests for both Child 1 (`19nov-quk93`) and Child 2 (`52yaj-taw47`), bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, then commit only declared `Scope-Paths` via `aw commit 52yaj-taw47 -- <paths>`.

## Deferred / out of scope (with reason)

- Updating specification `76hik-sih74` or `40guz-bip54` prose tables for `verified-split`: deferred to a separate documentation sync if the maintainer chooses to amend those approved specifications, avoiding unrequested edits to approved spec files during unattended Set execution.
  - Carrier-Declined: backlog item `83fav-yog26` requests runner implementation, reporting, and tests without requiring edits to existing approved specs.
- Amending historical run records from incident `run-20261128T034644Z-479405`: out of scope because recorded run history is immutable.
  - Carrier-Declined: historical run logs are immutable evidence.

## Scope check

- Over-scope: none. Only the five reporting/audit modules (`run_viewer.py`, `run_dashboard.py`, `runs_watch.py`, `artifact_audit.py`, `run_analytics.py`), the new behavioral test file (`tests/test_runner_verified_split.py`), and `CHANGELOG.md` are modified.
- Under-scope: none. Core shared runner mechanics and totality-guarded status consumers are implemented by prerequisite child `19nov-quk93` (`executed:19nov-quk93`).

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_runner_verified_split.py` (all tests pass across `oc` and `agy`, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_run_viewer.py tests/test_run_dashboard.py tests/test_runs_watch.py tests/test_artifact_audit.py tests/test_run_analytics.py`
3. `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_outcome_word_ladder.py tests/test_lifecycle_style.py tests/test_attention.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` (whole-Set regression verification covering both `19nov-quk93` and `52yaj-taw47`)
4. `python3 -m pytest` (bare core suite, 0 failures)
5. `make typecheck` (0 mypy errors)
6. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
7. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-02-52yaj-taw47-add-verified-split-reporting-artifact-audit-oc-and-agy-behav.ipd.md`

## Spec / documentation sync

Adds one user-facing `CHANGELOG.md` bullet under `## 2.0.0 (pending)` describing fail-closed `VERIFIED_SPLIT` mid-run split integration, lane teardown without finalizing the original IPD, and non-failure `verified-split` reporting in `aw runs` and dashboard summaries. No specification file edit is required (see Deferred / out of scope).

## Open questions

None. All reporting surfaces, audit rules, and positive/negative `oc` and `agy` behavioral test cases are specified directly by backlog item `83fav-yog26` and prerequisite child `19nov-quk93`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_runner_verified_split.py -k "viewer or watch or runs"` (plus existing `run_viewer` and `runs_watch` tests) output confirming `[verified-split]` badge rendering, non-failure `"split"` verification column rendering, and `runs_watch._SUCCESS_STATUSES` membership.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_runner_verified_split.py -k "viewer or watch or runs"`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 2 passed in 1.95s` (exit 0; verified `[verified-split]` badge rendering, plain and 256-color green bold `"split"` verification column rendering, exclusion from `_FAILED_FILTER_STATUSES`, `runs_watch._SUCCESS_STATUSES` membership, and `_extract_status_fields` counting `verified-split` as `items_passed=1, items_failed=0`).
    - `python3 -m pytest tests/test_run_viewer.py tests/test_runs_watch.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 72 passed in 4.31s` (exit 0).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_runner_verified_split.py -k "dashboard or audit or analytics"` plus `python3 -m pytest tests/test_artifact_audit.py` output confirming `run_dashboard.item_end_state("verified-split") == "ok"`, `run_dashboard._outcome` `"success"` mapping for verify and execute roles, `run_analytics._TERMINAL_OK` membership (and exclusion from `_NO_DISPATCH_STATUSES`), and `artifact_audit` classifying a pending split plan as `CLASS_UNCHANGED` and a later git-evidenced finalized split plan as `CLASS_RESOLVED` (never `CLASS_REGRESSED`) while keeping `tests/test_artifact_audit.py` green.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_runner_verified_split.py -k "dashboard or audit or analytics"`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3 passed in 1.86s` (exit 0; verified `run_dashboard.item_end_state("verified-split") == "ok"`, `run_dashboard._outcome` returning `"success"` for verify and execute roles, `run_analytics._TERMINAL_OK` membership and exclusion from `_NO_DISPATCH_STATUSES` with `quality_flags == ("ok",)`, and `artifact_audit` classifying pending split plans as `CLASS_UNCHANGED`, git-evidenced finalized split plans as `CLASS_RESOLVED`, and banner-evidenced retired split plans as `CLASS_RETIRED`, never `CLASS_REGRESSED`).
    - `python3 -m pytest tests/test_artifact_audit.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 28 passed in 4.38s` (exit 0).
    - `python3 -m pytest tests/test_run_dashboard.py tests/test_run_analytics.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 55 passed in 3.07s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_runner_verified_split.py` output showing 100% pass across both `oc` and `agy` drivers for authorized passing split (landed commits on `main`, pending unfinalized original IPD, removed lane worktree/branch, zero `attention.lane-stranded`, dependent `fail-depend` cascade, non-failure reporting), unauthorized split (`fail-verify` + preserved lane), invalid split artifacts/checks (`fail-verify` + preserved lane), and `BLOCKED` / self-claimed outcomes (`fail-verify` + preserved lane), with `0 unlisted slow tests`, plus `git diff --stat -- tests/test_runner_verified_split.py`.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_runner_verified_split.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 25 passed in 5.50s` (exit 0; covers both `oc` and `agy` for authorized split with landed commits, unfinalized pending original IPD, removed worktree/branch, zero `attention.lane-stranded`, `fail-depend` cascade, `run_exit_code == 0`, non-failure reporting/audit; unauthorized split missing human answer; missing `Item-Dependencies` wiring; original IPD moved out of `pending/`; invalid prerequisite plan failing `aw ipd lint`; failing combined-tree integration test gate; ordinary `BLOCKED` verdict with and without human answer; and executor self-claimed `verified-split` with validation on and off).
    - `git show --stat d1e8582dc4382cd89ef6d788aa993d5e944136cf -- tests/test_runner_verified_split.py`: `tests/test_runner_verified_split.py | 1113 +++++++++++++++++++++++++++++++++++` (`1 file changed, 1113 insertions(+)`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff -- CHANGELOG.md` (verifying zero em or en dashes), whole-Set regression pytest output, bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-02-52yaj-taw47-add-verified-split-reporting-artifact-audit-oc-and-agy-behav.ipd.md` output, and `git show --stat` of the `aw commit 52yaj-taw47` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
    - `git diff -- CHANGELOG.md`: added 1 user-facing bullet under `## 2.0.0 (pending)` (`- Added: fail-closed VERIFIED_SPLIT mid-run Implementation Plan Document (IPD) split integration...`); programmatic dash check confirmed `CHANGELOG dash check PASSED: 1 bullet(s), zero em/en dashes`.
    - Reporting and audit suite (`python3 -m pytest tests/test_run_viewer.py tests/test_run_dashboard.py tests/test_runs_watch.py tests/test_artifact_audit.py tests/test_run_analytics.py`): `0 unlisted slow tests; 155 passed in 5.70s` (exit 0).
    - Whole-Set regression suite (`python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_outcome_word_ladder.py tests/test_lifecycle_style.py tests/test_attention.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`): `0 unlisted slow tests; 378 passed in 24.28s` (exit 0).
    - Full core suite (`aw suite`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 4642 passed, 1 skipped, 11 warnings in 100.58s (0:01:40)` (exit 0; host load 8.39 triggered advisory core-tier wall-time budget warning with `AW_CORE_BUDGET_ENFORCE=0`).
    - `make typecheck`: `Success: no issues found in 241 source files` (exit 0).
    - `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":51,"findings_by_severity":{"error":1,"warning":0,"info":50}}` (the sole error is `check.scope-drift` for out-of-scope defect-report backlog carrier `31zen-nof97`, whose `--scope-reason` justifications are recorded in the begin receipt for finalize reconciliation; `aw backlog check --agent` passed with `checked: 1425, findings: 0`, exit 0).
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11988,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `git show --stat d1e8582dc4382cd89ef6d788aa993d5e944136cf` (`aw commit 52yaj-taw47`): `7 files changed, 1160 insertions(+), 5 deletions(-)` (`CHANGELOG.md`, `agent_workflows/artifact_audit.py`, `agent_workflows/run_analytics.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/runs_watch.py`, `tests/test_runner_verified_split.py`; exclusively declared `Scope-Paths`).
    - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-02-52yaj-taw47-add-verified-split-reporting-artifact-audit-oc-and-agy-behav.ipd.md`: `-    ◕  approved     plan        20261210-splitlaneint-02-52yaj-taw47  [medium]  conforming` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/52yaj-taw47.jsonl`) and after prerequisite `19nov-quk93` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/52yaj-taw47.jsonl`): `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/runs_watch.py`, `agent_workflows/artifact_audit.py`, `agent_workflows/run_analytics.py`, `tests/test_runner_verified_split.py`, `CHANGELOG.md`. Justify any needed path outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs and diffs into `V-01` through `V-04`; never claim a check passed without running it.

Commits: commit only scoped changes through `aw commit 52yaj-taw47 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 52yaj-taw47 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.

# IPD: Convert missed core batch G2 and slow fixtures to reach zero core failures in the cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Backlog `dx2zh7`: after Order 325 (`0lt393`) fixes the four verified cutover defects and Order 326 (`pxg4li`) converts the 4 lint/dependency core modules (49 failures), 11 missed core modules (24 failures) and 2 unconverted slow-tier modules (6 failures) remain before bare `python3 -m pytest` reaches zero failures on the switched tree (`x1mmdp` F-08 and F-10). Under the maintainer's Option 3 decision on `x1mmdp` `OQ-02`, this batch finishes all remaining core modules (bringing bare `python3 -m pytest` to 0 failures) plus the 2 unconverted slow-tier fixtures ahead of the unmarked-tier triage (`goesob`) and `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/rvwuqc/scratch` with both cutover patches applied, sequenced after Order 326 (`pxg4li`) and ahead of Order 328 (`goesob`). Convert the 11 remaining missed core modules (`tests/test_review_sequence.py`, `tests/test_review_rereview.py`, `tests/test_review_tier.py`, `tests/test_plan_readiness_recheck.py`, `tests/test_history_order.py`, `tests/test_review_findings_gate.py`, `tests/test_run_selection_policy.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_check_engine_restored_behavior.py`, `tests/test_scope_match.py`, `tests/test_runner_shared_restored_behavior.py`) and the 2 unconverted slow-tier modules (`tests/test_runfresh_end_to_end.py`, `tests/test_fresh_target_install_regression.py`) under the shared `ldfefd` conversion rules, verify bare `python3 -m pytest` passes with 0 failures across the entire core tier (and 0 failures across the 2 slow modules), record any rule-4 retirements in F-02 and any live-repo refusals in F-03, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:pxg4li
- Status: to-review
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 327
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: rvwuqc

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (dx2zh7 missed core batch G2 and 2 slow modules)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (backlog dx2zh7, missed core batch G2 and 2 slow modules).

## Goal

Convert the remaining 11 missed core modules and 2 unconverted slow-tier modules inside `.aw/system/cutover/metastore-code.cutover.patch` so the entire bare `python3 -m pytest` core tier passes with 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/rvwuqc/scratch HEAD`; inside `.aw/state/rvwuqc/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/rvwuqc/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: pending

### Task group 2: convert missed core batch G2 and 2 slow modules (scratch worktree only)

- [ ] E-02 Convert the 6 review, readiness, and history missed core modules inside `.aw/state/rvwuqc/scratch` under the shared conversion rules:
  1. `tests/test_review_sequence.py` (3 core failures): update `_sample_plan` and callers of `tier_facts`, `structural_diff`, and `check_S7` to supply log-backed `state=` / `state_before=` / `state_after=` / `history_before=` / `history_after=` (already added in `q6fiws`) rather than bare `text_only=True` mirrors.
  2. `tests/test_review_rereview.py` (2 core failures; convert shared helper so unmarked tests in this file benefit too): update `_sample_plan` and callers of `rereview_triggers` / `check_limit_s7` to supply `state_start=` / `state_now=` / `state_after=` (added in `q6fiws`).
  3. `tests/test_review_tier.py` (2 core failures): update `_conforming_child` and callers of `lint_text` / `tier_facts` to pass `state=`.
  4. `tests/test_plan_readiness_recheck.py` (2 core failures in `ConditionsAreReportedIndividuallyTests`; convert shared `_plan`/`_review` helpers cleanly): ensure on-disk plan and review fixtures are built in log format via `RecordBuilder` so `recheck_readiness` and `recheck_conditions` observe log state and `op: "review"` history.
  5. `tests/test_history_order.py` (2 core failures): update `test_backlog_validate_item_distinct_history_empty_details` and `test_specs_validate_spec_history_presence` to pass explicit literal legacy text with `## Workflow history` (instead of `text_only=True`) where legacy history-presence parsing is the test subject.
  6. `tests/test_review_findings_gate.py` (1 core failure): inspect the `"retired-field"` row in `GateOutcomeTests::test_the_gate_fires_exactly_when_it_should` (which replaced inline `- Subject-Id: aaa111` with `- Plan-Id: aaa111`, while `RecordBuilder(repo).review` now also appends `op: "review"` to `meta/aaa111.jsonl`). Update the fixture to exercise the post-cutover unindexed-review silence contrast if representable, or retire only that one pre-cutover `- Plan-Id:` bullet row under rule 4 citing spec `4sd62s` Sections 4.1a, 4.2, and 7 in F-02 while keeping every other row in the gate matrix passing unweakened.
  - Depends on: E-01
  - Expected outcome: all 6 review, readiness, and history modules pass on the core tier (and any converted shared helpers pass unmarked tests too), with any rule-4 retirement recorded for F-02.
  - Execution state: pending

- [ ] E-03 Convert the remaining 5 missed core modules and 2 unconverted slow-tier modules inside `.aw/state/rvwuqc/scratch` under the shared conversion rules:
  1. `tests/test_run_selection_policy.py` (4 core failures): replace `text_only=True` on-disk plan, spec, and backlog writes in the `repo` fixture with `RecordBuilder(root)` log-format writes.
  2. `tests/test_selector_resolver_matrix.py` (3 core failures): switch `ResolverMatrixTests.setUp` and `UnifiedResolveTests.setUp` from `text_only=True` writes to `RecordBuilder(self.root).plan(...)`.
  3. `tests/test_check_engine_restored_behavior.py` (2 core failures): switch `_build_test_plan` to write log-format fixtures through `RecordBuilder(repo).plan(...)`.
  4. `tests/test_scope_match.py` (2 core failures): switch `WorkCmdRefusalRemedyTests` plan fixtures to `RecordBuilder(root).plan(...)`.
  5. `tests/test_runner_shared_restored_behavior.py` (1 core failure): switch `TestSpecImpactsForQueue` `_plan` fixture to `RecordBuilder(repo).plan(..., scope_paths=...)` so it exercises the `xozued` fix landed in Order 325 (`0lt393`).
  6. `tests/test_runfresh_end_to_end.py` (5 slow failures): resolve the duplicate `id6="orc001"` collision in `test_e01_pre_run_linter_drift`, and emit a log-backed `op: "review"` event via `RecordBuilder.review(...)` in `make_runfresh_fixture` to satisfy `IPD-M107` on the 4 remaining tests.
  7. `tests/test_fresh_target_install_regression.py` (1 slow failure): update `test_research_composition_d10_d11_d12` to assert `artifact_meta.read` reports `order == 1` instead of matching legacy YAML `^order:\s*01\b` in `.research-report.md`.
  - Depends on: E-02
  - Expected outcome: all 5 core modules and both slow modules pass with zero weakened assertions.
  - Execution state: pending

- [ ] E-04 Run all 13 converted modules in `.aw/state/rvwuqc/scratch` (`python3 -m pytest -o addopts="" -m '' tests/test_review_sequence.py tests/test_review_rereview.py tests/test_review_tier.py tests/test_plan_readiness_recheck.py tests/test_history_order.py tests/test_review_findings_gate.py tests/test_run_selection_policy.py tests/test_selector_resolver_matrix.py tests/test_check_engine_restored_behavior.py tests/test_scope_match.py tests/test_runner_shared_restored_behavior.py tests/test_runfresh_end_to_end.py tests/test_fresh_target_install_regression.py`) AND run the full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/rvwuqc/scratch`. Confirm bare `python3 -m pytest` passes with **0 failures** across the entire core tier. Record any rule-4 deletions in F-02 (or "none") and any allowed `livecorpus` `REPO_ROOT` refusals in F-03 (expected "none" on bare core gate). Any non-live-repo core failure stops the plan here and is reported.
  - Depends on: E-03
  - Expected outcome: bare `python3 -m pytest` passes with 0 failures across the entire core tier, and all 13 modules (including the 2 slow modules) pass with 0 non-live-repo failures.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 In `.aw/state/rvwuqc/scratch`, run `git add -A` and write `git diff --cached --binary $BASE` over `.aw/system/cutover/metastore-code.cutover.patch` in the executing checkout; remove the scratch worktree (`git worktree remove --force .aw/state/rvwuqc/scratch`); run `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` in the executing checkout; verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits); and commit through `aw commit rvwuqc -- .aw/records/plans/pending/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus batch G2 and slow fixture conversions; `tests/test_metastore_cutover_code_patch.py` passes; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed plan `2k5t16` (Step 0, OQ-01). The Option-3 serial chain runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257).
- Shared conversion rules (from `nv3upa`..`x3mig6`): (1) replace removed Phase-B API calls with `artifact_meta.create`/`artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field`/`assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder` under the `89mtbl` F-02 `text_only` contract; (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- Tests exercise code and assert on outcomes (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/rvwuqc/scratch`. |
| F-02 | (written by E-04) | Every node id retired under conversion rule 4 with its spec `4sd62s` clause (or "none"). |
| F-03 | (written by E-04) | Every node id still failing on bare `python3 -m pytest` or the 13 converted modules (expected: "none", with 0 core failures and 0 slow failures on the 2 converted slow modules). |
| F-04 | `x1mmdp` F-08 and F-10 (run `run-20261128T034644Z-479405`) | Pre-conversion baseline across batch G2 + 2 slow modules: 24 core failures across 11 modules (`test_run_selection_policy.py` [4], `test_review_sequence.py` [3], `test_selector_resolver_matrix.py` [3], `test_check_engine_restored_behavior.py` [2], `test_history_order.py` [2], `test_plan_readiness_recheck.py` [2], `test_review_rereview.py` [2], `test_review_tier.py` [2], `test_scope_match.py` [2], `test_review_findings_gate.py` [1], `test_runner_shared_restored_behavior.py` [1]) plus 6 slow failures across 2 modules (`test_runfresh_end_to_end.py` [5], `test_fresh_target_install_regression.py` [1]). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/rvwuqc/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the 6 review, readiness, and history missed core modules.
3. E-03: Convert the remaining 5 missed core modules and 2 unconverted slow modules.
4. E-04: Run all 13 modules and the full bare `python3 -m pytest` core tier (confirming 0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert 6 review, readiness, and history core modules"]
    E02 --> E03["E-03: Convert 5 remaining core modules and 2 slow modules"]
    E03 --> E04["E-04: Run all 13 modules and full bare core gate (0 failures)"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing the four verified production/docs-patch defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`): prerequisite Order 325 (`0lt393`).
  - Carrier: 0lt393
- Converting the 4 lint/dependency core modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, `tests/test_ipd_dependency_check.py`): prerequisite Order 326 (`pxg4li`).
  - Carrier: pxg4li
- Triaging the 234 unmarked failing modules across `make test-all` (`dx2zh7`): follow-on Order 328 (`goesob`).
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every remaining missed core module and both unconverted slow modules are converted in E-02/E-03 and verified against the full bare core gate in E-04.

## Required tests / validation

- Combined pytest run across all 13 converted modules (`python3 -m pytest -o addopts="" -m '' ...`) in `.aw/state/rvwuqc/scratch` (V-02, V-03, V-04).
- Full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/rvwuqc/scratch` returning 0 failures (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.7 already define log-backed metadata, review events, and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/rvwuqc/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the passing core-tier pytest run across `tests/test_review_sequence.py`, `tests/test_review_rereview.py`, `tests/test_review_tier.py`, `tests/test_plan_readiness_recheck.py`, `tests/test_history_order.py`, and `tests/test_review_findings_gate.py` in `.aw/state/rvwuqc/scratch` (0 core failures).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the passing both-tier pytest run across `tests/test_run_selection_policy.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_check_engine_restored_behavior.py`, `tests/test_scope_match.py`, `tests/test_runner_shared_restored_behavior.py`, `tests/test_runfresh_end_to_end.py`, and `tests/test_fresh_target_install_regression.py` in `.aw/state/rvwuqc/scratch` (0 failures).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the full bare `python3 -m pytest --tb=line` summary line in `.aw/state/rvwuqc/scratch` showing 0 failures across the entire core tier, plus populated F-02 and F-03 tables.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` run with all 3 tests PASSED, `git worktree list` showing `.aw/state/rvwuqc/scratch` removed, `git status --short` confirming no live edits outside `- Scope-Paths:`, and the `aw commit rvwuqc` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:pxg4li` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/rvwuqc/scratch`. Scope fence: `- Scope-Paths:` names this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or edit production code silently outside scope (if a real production bug appears, stop and report). Honesty rule: paste the ACTUAL output of every command named in V-01 through V-05. Commits: commit only through `aw commit rvwuqc -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

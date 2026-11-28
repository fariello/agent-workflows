# IPD: Convert missed core batch G2 and slow fixtures to reach zero core failures in the cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks remaining test-suite conversions for the metadata-store cutover. After defect-fix plan `0lt393` (Order 325) fixes the four verified cutover defects and batch G1 plan `pxg4li` (Order 326) converts the four lint and dependency core modules (49 core failures), 11 missed core modules (24 core failures) and 2 unconverted slow-tier modules (6 slow failures) remain before bare `python3 -m pytest` reaches zero failures on the switched tree (capstone plan `x1mmdp` `F-08` and `F-10`). Under the maintainer's Option 3 decision on `x1mmdp` open question `OQ-02`, this batch finishes all remaining core modules (bringing bare `python3 -m pytest` to 0 failures) plus the two unconverted slow-tier modules ahead of the unmarked-tier triage (`goesob`) and capstone plan `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/rvwuqc/scratch` with both cutover patches applied, sequenced after batch G1 plan `pxg4li` (Order 326) and ahead of unmarked-tier triage plan `goesob` (Order 328). Convert the 11 remaining missed core modules (`tests/test_review_sequence.py`, `tests/test_review_rereview.py`, `tests/test_review_tier.py`, `tests/test_plan_readiness_recheck.py`, `tests/test_history_order.py`, `tests/test_review_findings_gate.py`, `tests/test_run_selection_policy.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_check_engine_restored_behavior.py`, `tests/test_scope_match.py`, `tests/test_runner_shared_restored_behavior.py`) and the 2 unconverted slow-tier modules (`tests/test_runfresh_end_to_end.py`, `tests/test_fresh_target_install_regression.py`) under the shared conversion rules from backlog item `ldfefd`. Verify bare `python3 -m pytest` passes with 0 failures across the entire core tier and that both slow modules plus all 9 pure-core/slow modules pass completely. Record any rule-4 retirements in F-02 and any remaining failures in F-03, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:pxg4li
- Status: approved
- Review-Depth: complex
- Readiness: go-pending-approval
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
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (dx2zh7 missed core batch G2 and 2 slow modules)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (backlog dx2zh7, missed core batch G2 and 2 slow modules).

## Goal

Convert the remaining 11 missed core modules and 2 unconverted slow-tier modules inside `.aw/system/cutover/metastore-code.cutover.patch` so the entire bare `python3 -m pytest` core tier and both converted slow modules pass with 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/rvwuqc/scratch HEAD`. Inside `.aw/state/rvwuqc/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/rvwuqc/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: pending

### Task group 2: convert missed core batch G2 and 2 slow modules (scratch worktree only)

- [ ] E-02 Convert the 6 review, readiness, and history missed core modules inside `.aw/state/rvwuqc/scratch` under the shared conversion rules:
  1. `tests/test_review_sequence.py` (3 core failures at baseline; pure-core module): update `_sample_plan` and callers of `review_tier.tier_facts`, `review_sequence.structural_diff`, and `review_sequence.check_S7` to supply log-backed `state=` / `state_before=` / `state_after=` / `history_before=` / `history_after=` (added in executed plan `q6fiws`) rather than bare `text_only=True` mirrors.
  2. `tests/test_review_rereview.py` (2 core failures at baseline; mixed core + unmarked module): update `_sample_plan` and callers of `review_rereview.rereview_triggers` (supplying `state_start=`, `state_now=`, and `state_after_r=`) and `review_rereview.check_limit_s7` (supplying `state_after=`) so all `@pytest.mark.core` tests pass and shared-helper updates benefit unmarked tests in the file.
  3. `tests/test_review_tier.py` (2 core failures at baseline; pure-core module): update `_conforming_child` and callers of `ipd_lint.lint_text` / `review_tier.tier_facts` to pass `state=`.
  4. `tests/test_plan_readiness_recheck.py` (2 core failures in `ConditionsAreReportedIndividuallyTests` plus 19 unmarked failures at baseline; mixed core + unmarked module): note `_plan` already uses `RecordBuilder(repo).plan(...)`, while `_review` calls `review_findings.write_review(...)` without writing an `op: "review"` event to `meta/<id6>.jsonl`. Update `_review` (and any affected callers) to use `RecordBuilder(repo).review(...)` so `recheck_readiness` and `recheck_conditions` observe both the `.review.md` mirror and log `op: "review"` history.
  5. `tests/test_history_order.py` (2 core failures at baseline; mixed core + unmarked module): update `test_backlog_validate_item_distinct_history_empty_details` and `test_specs_validate_spec_history_presence` to pass explicit literal legacy text with `## Workflow history` (instead of `text_only=True`) where legacy history-presence parsing is the test subject.
  6. `tests/test_review_findings_gate.py` (1 core failure at baseline; mixed core + unmarked module): inspect the `"retired-field"` row in `GateOutcomeTests::test_the_gate_fires_exactly_when_it_should` (where `.replace("- Subject-Id: aaa111", "- Plan-Id: aaa111")` is a no-op on post-cutover YAML `subject: aaa111` review mirrors and `RecordBuilder(repo).review` also appends `op: "review"` to `meta/aaa111.jsonl`). Update the fixture to exercise the post-cutover unindexed-review silence contrast if representable, or retire only that one pre-cutover `- Plan-Id:` bullet row under rule 4 citing spec `4sd62s` Sections 4.1a, 4.2, and 7 in F-02 while keeping every other row in the gate matrix passing unweakened.
  - Depends on: E-01
  - Expected outcome: all `@pytest.mark.core` tests across all 6 review, readiness, and history modules pass with 0 failures (`python3 -m pytest -o addopts="" -m core ...`), and any rule-4 retirement is recorded for F-02.
  - Execution state: pending

- [ ] E-03 Convert the remaining 5 missed core modules and 2 unconverted slow-tier modules inside `.aw/state/rvwuqc/scratch` under the shared conversion rules:
  1. `tests/test_run_selection_policy.py` (4 core failures at baseline; pure-core module): replace all 8 `text_only=True` on-disk plan, spec, and backlog writes (in the `repo` fixture and the 5 inline test sites) with `RecordBuilder(root)` log-format writes.
  2. `tests/test_selector_resolver_matrix.py` (3 core failures at baseline; pure-core module): switch all three test-class `setUp` methods (`ResolverMatrixTests.setUp`, `UnifiedResolveTests.setUp`, and `OtherCatchAllDoesNotClaimTypedTreesTests.setUp`, covering all 7 `text_only=True` sites) to `RecordBuilder(self.root)` log-format writes.
  3. `tests/test_check_engine_restored_behavior.py` (2 core failures at baseline; pure-core module): replace local fixture writes in `tests/test_check_engine_restored_behavior.py` (which currently import `_build_test_plan` from `tests/test_plan_priority_required.py`) with direct `RecordBuilder(repo).plan(...)` calls inside `tests/test_check_engine_restored_behavior.py`, leaving `tests/test_plan_priority_required.py` untouched.
  4. `tests/test_scope_match.py` (2 core failures at baseline; pure-core module): switch `WorkCmdRefusalRemedyTests` plan fixtures from `text_only=True` to `RecordBuilder(root).plan(...)`.
  5. `tests/test_runner_shared_restored_behavior.py` (1 core failure at baseline; pure-core module): switch `TestSpecImpactsForQueue` `_plan` fixture to `RecordBuilder(repo).plan(..., scope_paths=...)` so it exercises the `xozued` fix landed in Order 325 (`0lt393`).
  6. `tests/test_runfresh_end_to_end.py` (5 slow failures at baseline; pure-slow module): resolve the duplicate `id6="orc001"` collision in `test_e01_pre_run_linter_drift`, and emit a log-backed `op: "review"` event via `RecordBuilder.review(...)` in `make_runfresh_fixture` to satisfy `IPD-M107` on the 4 remaining tests.
  7. `tests/test_fresh_target_install_regression.py` (1 slow failure at baseline; pure-slow module): update `test_research_composition_d10_d11_d12` to assert `artifact_meta.read` reports `state.order_nn == 1` (and `state.fields.get("order") == 1`) instead of matching legacy YAML `^order:\s*01\b` in `.research-report.md`, update the D10 order-mismatch tamper step to mutate `order` to `5` in the companion metadata log (via `artifact_meta.append` rather than regex-replacing YAML in `.research-report.md`), and remove the created companion `meta/<id6>.jsonl` logs in `finally:` so `fresh_target` stays clean.
  - Depends on: E-02
  - Expected outcome: all 5 pure-core modules and both pure-slow modules pass completely (`python3 -m pytest -o addopts="" -m '' ...`, 0 failures) with zero weakened assertions.
  - Execution state: pending

- [ ] E-04 Run three targeted verification commands in `.aw/state/rvwuqc/scratch`:
  1. All `@pytest.mark.core` and `@pytest.mark.slow` tests across all 13 converted modules: `python3 -m pytest -o addopts="" -m 'core or slow' tests/test_review_sequence.py tests/test_review_rereview.py tests/test_review_tier.py tests/test_plan_readiness_recheck.py tests/test_history_order.py tests/test_review_findings_gate.py tests/test_run_selection_policy.py tests/test_selector_resolver_matrix.py tests/test_check_engine_restored_behavior.py tests/test_scope_match.py tests/test_runner_shared_restored_behavior.py tests/test_runfresh_end_to_end.py tests/test_fresh_target_install_regression.py` (0 failures).
  2. All tiers on the 9 pure-core and pure-slow modules (confirming no hidden unmarked or livecorpus failures in those 9 files): `python3 -m pytest -o addopts="" -m '' tests/test_review_sequence.py tests/test_review_tier.py tests/test_run_selection_policy.py tests/test_selector_resolver_matrix.py tests/test_check_engine_restored_behavior.py tests/test_scope_match.py tests/test_runner_shared_restored_behavior.py tests/test_runfresh_end_to_end.py tests/test_fresh_target_install_regression.py` (0 failures).
  3. The full bare core gate (`python3 -m pytest --tb=line`) across the entire repository in `.aw/state/rvwuqc/scratch`, confirming **0 failures** across the entire core tier.
  Record any rule-4 deletions with their spec `4sd62s` clause in F-02 (or "none") and any remaining failures in F-03 (expected: "none"). Any core or slow failure stops the plan here and is reported (remaining unmarked tests inside the 4 mixed-tier files `test_review_rereview.py`, `test_plan_readiness_recheck.py`, `test_history_order.py`, and `test_review_findings_gate.py` remain owned by follow-on triage plan `goesob` if not already cleared by E-02's shared helpers).
  - Depends on: E-03
  - Expected outcome: bare `python3 -m pytest --tb=line` passes with 0 failures across the entire core tier, all `@pytest.mark.core` and `@pytest.mark.slow` tests across all 13 modules pass with 0 failures, and all 9 pure-core/slow modules pass completely on `-m ''`.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/rvwuqc/scratch add -A`) and write `git -C .aw/state/rvwuqc/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/rvwuqc/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit rvwuqc -- .aw/records/plans/pending/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus batch G2 and slow fixture conversions; all collected guard tests in `tests/test_metastore_cutover_code_patch.py` pass; the scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed bootstrap plan `2k5t16` (Step 0, OQ-01). The Option-3 serial chain runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`x3mig6`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder` under the `89mtbl` F-02 `text_only` contract; (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/rvwuqc/scratch`. |
| F-02 | (written by E-04) | Every node id retired under conversion rule 4 with its spec `4sd62s` clause (or "none"). |
| F-03 | (written by E-04) | Every node id still failing on bare `python3 -m pytest --tb=line` or the core/slow runs across the 13 converted modules (expected: "none", with 0 core failures and 0 slow failures on the 2 converted slow modules). |
| F-04 | `x1mmdp` F-08 and F-10 (run `run-20261128T034644Z-479405`) | Pre-conversion baseline across batch G2 + 2 slow modules: 24 core failures across 11 modules (`test_run_selection_policy.py` [4], `test_review_sequence.py` [3], `test_selector_resolver_matrix.py` [3], `test_check_engine_restored_behavior.py` [2], `test_history_order.py` [2], `test_plan_readiness_recheck.py` [2], `test_review_rereview.py` [2], `test_review_tier.py` [2], `test_scope_match.py` [2], `test_review_findings_gate.py` [1], `test_runner_shared_restored_behavior.py` [1]) plus 6 slow failures across 2 modules (`test_runfresh_end_to_end.py` [5], `test_fresh_target_install_regression.py` [1]). |
| F-05 | Review static audit of post-patch `agent_workflows/artifact_meta.py::State`, `agent_workflows/review_rereview.py::rereview_triggers`, `tests/test_fresh_target_install_regression.py::test_research_composition_d10_d11_d12`, `tests/test_check_engine_restored_behavior.py`, `tests/test_plan_readiness_recheck.py`, `tests/test_run_selection_policy.py`, `tests/test_selector_resolver_matrix.py`, and `tests/test_review_findings_gate.py` | `artifact_meta.State` stores order on `order_nn` (not `order`) and `fields.get("order")`, and `test_research_composition_d10_d11_d12` also tampers with `^order:\s*01\b` in `.research-report.md` (no-op in log format; must mutate the log and clean up `meta/<id6>.jsonl` in `finally:`); `review_rereview.rereview_triggers` takes `state_after_r=` (while `check_limit_s7` takes `state_after=`); `tests/test_check_engine_restored_behavior.py` imports `_build_test_plan` from `tests/test_plan_priority_required.py` (must be replaced locally without editing the imported module); `test_run_selection_policy.py` has 8 `text_only=True` sites and `test_selector_resolver_matrix.py` has 3 `setUp` classes (including `OtherCatchAllDoesNotClaimTypedTreesTests`); and 4 files in E-02 (`test_review_rereview.py`, `test_plan_readiness_recheck.py`, `test_history_order.py`, `test_review_findings_gate.py`) mix `@pytest.mark.core` with unmarked tests (`-m core` is required on explicit paths to avoid conflating unmarked tests with core failures). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/rvwuqc/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the 6 review, readiness, and history missed core modules.
3. E-03: Convert the remaining 5 missed core modules and 2 unconverted slow modules.
4. E-04: Run core/slow checks across all 13 modules, all-tiers on the 9 pure-core/slow modules, and the full bare `python3 -m pytest --tb=line` core gate (confirming 0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert 6 review, readiness, and history core modules"]
    E02 --> E03["E-03: Convert 5 remaining core modules and 2 slow modules"]
    E03 --> E04["E-04: Run 13-module core/slow checks and full bare core gate (0 failures)"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing the four verified production and documentation-patch defects (backlog items `ysg51c`, `xozued`, `tceuo7`, `do9t8w`): prerequisite Order 325 (`0lt393`).
  - Carrier: 0lt393
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- Converting the 4 lint and dependency core modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, `tests/test_ipd_dependency_check.py`): prerequisite Order 326 (`pxg4li`).
  - Carrier: pxg4li
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md
- Triaging the 234 unmarked failing modules across `make test-all` (backlog item `dx2zh7`, including any unmarked tests in mixed-tier modules not cleared by E-02's shared helpers): follow-on Order 328 (`goesob`).
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29, including `tests/test_plan_priority_required.py`), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every remaining missed core module and both unconverted slow modules are converted in E-02/E-03 and verified against the full bare core gate in E-04.

## Required tests / validation

- Core/slow pytest run across all 13 converted modules (`python3 -m pytest -o addopts="" -m 'core or slow' ...`) and all-tiers run across the 9 pure-core/slow modules (`python3 -m pytest -o addopts="" -m '' ...`) in `.aw/state/rvwuqc/scratch` (V-02, V-03, V-04).
- Full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/rvwuqc/scratch` returning 0 failures (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1, 4.1a, 4.2, 4.3, and 4.4 already define log-backed metadata, review events, `artifact_meta` readers, and consumer behavior.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/rvwuqc/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m core tests/test_review_sequence.py tests/test_review_rereview.py tests/test_review_tier.py tests/test_plan_readiness_recheck.py tests/test_history_order.py tests/test_review_findings_gate.py` summary output in `.aw/state/rvwuqc/scratch` (all collected core tests PASSED, 0 failures).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_run_selection_policy.py tests/test_selector_resolver_matrix.py tests/test_check_engine_restored_behavior.py tests/test_scope_match.py tests/test_runner_shared_restored_behavior.py tests/test_runfresh_end_to_end.py tests/test_fresh_target_install_regression.py` summary output in `.aw/state/rvwuqc/scratch` (all collected tests PASSED, 0 failures).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m 'core or slow'` summary across all 13 modules, the passing `python3 -m pytest -o addopts="" -m ''` summary across the 9 pure-core/slow modules, and the full bare `python3 -m pytest --tb=line` summary line in `.aw/state/rvwuqc/scratch` showing 0 failures across the entire core tier, plus populated F-02 and F-03 tables.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run with all collected guard tests PASSED (0 failed, 0 skipped, exit 0, confirming the cumulative patch applies cleanly over `HEAD` plus the documentation patch, touches files, and rejects a broken patch), `git worktree list` showing `.aw/state/rvwuqc/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit rvwuqc` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:pxg4li` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/rvwuqc/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or edit production code silently outside scope (if a real production bug appears, stop and report), and justify any out-of-scope edit with `--scope-reason` or any declared-but-unmodified path with `--scope-ack` at `aw ipd finalize`. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit rvwuqc -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

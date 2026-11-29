# IPD: Convert unmarked test batch U03 (25 modules, check-engine-plan-date-filename through explicit-dir-non-project) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U03 converts 25 test modules (110 class-(b) failures, `tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/g1hcns/scratch` with both cutover patches applied, sequenced after unmarked batch U02 (`jyadvf`, Order 332) and ahead of unmarked batch U04 (`qh6a6q`, Order 334). Convert the 25 unmarked test modules assigned to Batch U03 in research report `6wh98r` Sections 3 and 4 (`tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. Preserve cross-module test helpers and table contracts imported by downstream test modules (notably `tests/test_executed_transition_gate_e2e.py` driven by `tests/test_subtest_row_verdicts.py` in Batch U10 `8ath4d`). No live-repository `REPO_ROOT` schema-1 refusals exist in this batch (`6wh98r` Section 1), so every test across all 25 modules must pass with 0 failures (exit 0) on the switched tree. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 failures and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-333-g1hcns-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261129-vzlk5x-01-vzlk5x-normalize-paths-via-finding-rel-path-in-check-engi.backlog.md (Filed on aw/lane/g1hcns during attempt 1 for adjacent path-leak defect vzlk5x)
- Item-Dependencies: executed:jyadvf
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 333
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: g1hcns

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-29 executed (antigravity/gemini): Converted all 25 Batch U03 unmarked test modules (319 passed, 0 failures; bare core gate 3005 passed, 1 skipped) and fixed all 4 verified production log-awareness bugs inside .aw/system/cutover/metastore-code.cutover.patch. [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261129-vzlk5x-01-vzlk5x-normalize-paths-via-finding-rel-path-in-check-engi.backlog.md: Filed on aw/lane/g1hcns during attempt 1 for adjacent path-leak defect vzlk5x]
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U03, 25 modules, 110 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U03 (`tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules passes with 0 failures (exit 0) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/g1hcns/scratch HEAD`. Inside `.aw/state/g1hcns/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/g1hcns/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U03 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 13 modules of Batch U03 inside `.aw/state/g1hcns/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve exported test helpers imported by other suites: `tests/test_check_engine_release_gate.py::_create_minimal_repo`, `tests/test_companion_runner_integration.py` helpers `_git_head`, `_patched_env`, and `_provision_companion_repos`, and `tests/test_completion.py::_DropInFixture` alongside its `@pytest.mark.slow` class `CompletionInstallSubprocessTests`):
  1. `tests/test_check_engine_plan_date_filename.py` (4 class-(b) failures at baseline; total 4)
  2. `tests/test_check_engine_release_gate.py` (33 class-(b) failures at baseline; total 33)
  3. `tests/test_check_engine_status_meta.py` (1 class-(b) failure at baseline; total 1)
  4. `tests/test_check_finding_path_relativity.py` (3 class-(b) failures at baseline; total 3)
  5. `tests/test_check_recovery_fidelity.py` (2 class-(b) failures at baseline; total 2)
  6. `tests/test_cli_find.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_cli_show.py` (2 class-(b) failures at baseline; total 2)
  8. `tests/test_commit_scope_reason.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_companion_doctor_and_carriers.py` (1 class-(b) failure at baseline; total 1)
  10. `tests/test_companion_ipd_lifecycle.py` (7 class-(b) failures at baseline; total 7)
  11. `tests/test_companion_runner_integration.py` (7 class-(b) failures at baseline; total 7)
  12. `tests/test_completion.py` (2 class-(b) failures at baseline; total 2)
  13. `tests/test_coverage_not_written.py` (4 class-(b) failures at baseline; total 4)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 12 modules of Batch U03 inside `.aw/state/g1hcns/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; note `tests/test_executed_transition_gate_e2e.py` is imported directly by `tests/test_subtest_row_verdicts.py` in Batch U10 `8ath4d`, so keep `MergeAwareInTreeEvidenceTests` tables `MERGE_DECISIONS` [7 rows], `DETECTOR_STATES` [4 rows], `INSTALLED_HOOK_RUNS` [4 rows], `PreCommitExecutedGateTests::SITUATIONS` [15 rows], and their test method names intact):
  1. `tests/test_coverage_record.py` (6 class-(b) failures at baseline; total 6)
  2. `tests/test_ctrlc_worktree_cleanup_ux.py` (1 class-(b) failure at baseline; total 1)
  3. `tests/test_date_reader_clock_parity.py` (2 class-(b) failures at baseline; total 2)
  4. `tests/test_decision_ref_resolution.py` (3 class-(b) failures at baseline; total 3)
  5. `tests/test_descriptive_length_classes.py` (2 class-(b) failures at baseline; total 2)
  6. `tests/test_doctor.py` (1 class-(b) failure at baseline; total 1)
  7. `tests/test_drift_detail_escaping.py` (13 class-(b) failures at baseline; total 13)
  8. `tests/test_drift_rule_registration.py` (1 class-(b) failure at baseline; total 1)
  9. `tests/test_empty_result_convention_doc.py` (3 class-(b) failures at baseline; total 3)
  10. `tests/test_executed_transition_gate.py` (2 class-(b) failures at baseline; total 2)
  11. `tests/test_executed_transition_gate_e2e.py` (5 class-(b) failures at baseline; total 5)
  12. `tests/test_explicit_dir_non_project.py` (1 class-(b) failure at baseline; total 1)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/g1hcns/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U03: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_check_engine_plan_date_filename.py tests/test_check_engine_release_gate.py tests/test_check_engine_status_meta.py tests/test_check_finding_path_relativity.py tests/test_check_recovery_fidelity.py tests/test_cli_find.py tests/test_cli_show.py tests/test_commit_scope_reason.py tests/test_companion_doctor_and_carriers.py tests/test_companion_ipd_lifecycle.py tests/test_companion_runner_integration.py tests/test_completion.py tests/test_coverage_not_written.py tests/test_coverage_record.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_date_reader_clock_parity.py tests/test_decision_ref_resolution.py tests/test_descriptive_length_classes.py tests/test_doctor.py tests/test_drift_detail_escaping.py tests/test_drift_rule_registration.py tests/test_empty_result_convention_doc.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py tests/test_explicit_dir_non_project.py` (0 failures, exit 0; no live-repository `REPO_ROOT` schema-1 refusals exist in Batch U03).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced across the `@pytest.mark.core` suite).
  Record any rule-4 retirements in F-02 (or `none`) and `none` in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U03 reaches 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/g1hcns/scratch add -A`) and write `git -C .aw/state/g1hcns/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/g1hcns/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit g1hcns -- .aw/records/plans/pending/20261128-metastore-333-g1hcns-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U03; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- No live-repository `REPO_ROOT` refusals exist in this batch (`6wh98r` Section 1); every failing test in these modules must reach 0 failures (exit 0) on the switched tree.
- Cross-module test contracts: `tests/test_executed_transition_gate_e2e.py` is imported by `tests/test_subtest_row_verdicts.py` (Batch U10 `8ath4d`), `tests/test_check_engine_release_gate.py::_create_minimal_repo` is imported by `tests/test_limit_reach_check_search.py` (Batch U05 `5chdxb`), `tests/test_companion_runner_integration.py` helpers (`_git_head`, `_patched_env`, `_provision_companion_repos`) are imported by `tests/test_run_proposal_channel.py` (Batch U08 `q0vo0y`), and `tests/test_completion.py::_DropInFixture` is imported by `tests/test_completion_stale_notice.py` (while `tests/test_completion.py::CompletionInstallSubprocessTests` carries `@pytest.mark.slow`). Preserve these signatures, classes, and table structures during conversion. None of the 25 modules carry `@pytest.mark.core`.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/g1hcns/scratch` | `BASE=374899d3d40c245ca97fd7f614ffff0871afd606` (rebuilt cleanly on preserved lane commit `8d51269c7`; prior attempt-1 base was `3564185814d4a4eb2c23b78c651f2da2de98e95f`). |
| F-02 | Batch U03 conversion pass across all 25 modules | `none` (no tests retired under rule 4; legacy-input tests kept under rule 3). |
| F-03 | Combined 25-module unmarked run (`319 passed in 29.78s`, exit 0) | `none` (0 live-repository schema-1 refusals; 0 failures across all 25 modules). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U03: 25 modules (`tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py`), 110 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 25 U03 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-242`/`V-242`, prerequisite `jyadvf`, successor `qh6a6q`, and cross-test imports) | Verified all 25 module paths exist on disk and match `6wh98r` Section 4 (70 E-02 + 40 E-03 = 110 class-(b) nodes, 0 live-repo refusals, 0 `@pytest.mark.core` markers; `REPO_ROOT` in `tests/test_date_reader_clock_parity.py` and `tests/test_explicit_dir_non_project.py` is used only for `PYTHONPATH`), confirmed all failures are class-(b) fixture or inline-assertion conversions, and identified four cross-module test symbol contracts (`tests/test_executed_transition_gate_e2e.py`, `tests/test_check_engine_release_gate.py`, `tests/test_companion_runner_integration.py`, `tests/test_completion.py`). |
| F-06 | Maintainer-authorized production log-awareness fixes inside `.aw/system/cutover/metastore-code.cutover.patch` (`39 passed in 17.36s`, `ruff check --select F811` clean, `mypy` clean across all 9 modified modules) | Fixed all 4 verified production log-awareness bugs blocking Batch U03 inside the cutover code patch: (1) `agent_workflows/artifact_meta.py::_require_schema` ignores a non-existent worktree-local `config_project` so linked worktrees inherit primary `project.json`, and `agent_workflows/migrations/chain.py::repo_has_legacy_records` skips symlinks escaping `records_root`; (2) `agent_workflows/ipd_authoring.py::run_scaffold` targets `companion_staged_records_root` when writing into an isolated companion lane; (3) `agent_workflows/status_set.py::_meta_context_for_record_path`, `agent_workflows/lane_containment.py::stage_companion_lane_artifact`, `agent_workflows/ipd_lint.py::_plan_repo_root` & `_lookup_tracked_state`, `agent_workflows/production_checks.py::_read_staged_state`, `agent_workflows/check_engine.py::_meta_records_with_fields` / `_meta_state_for_path` / `_meta_state_map`, and `agent_workflows/runner_shared.py::check_review_lane_artifacts` & `_read_state_for_path` stage, resolve, lint, and route companion `meta/<id6>.jsonl` logs across isolated lanes and companion coordinator worktrees; (4) `agent_workflows/runner_shared.py::_short_description_for_lane` reads `short_description` from `artifact_meta` before legacy markdown fallback. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/g1hcns/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U03.
3. E-03: Convert the remaining 12 modules of Batch U03.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U03 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U03 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U03: owned by Orders 334 through 340 (`qh6a6q` through `8ath4d`).
  - Carrier: qh6a6q
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U03 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U03 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/g1hcns/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/g1hcns/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/g1hcns/scratch HEAD` at `8d51269c7`; `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` exited 0; `BASE=$(git write-tree)` recorded `374899d3d40c245ca97fd7f614ffff0871afd606` in F-01; `git apply --index .aw/system/cutover/metastore-code.cutover.patch` exited 0 (`APPLY_CODE_OK`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/g1hcns/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m "not core and not slow and not livecorpus" --tb=line` across all 13 E-02 modules in `.aw/state/g1hcns/scratch`: `176 passed in 27.77s` (exit 0, 1 deselected `@pytest.mark.slow` test in `tests/test_completion.py`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-03 modules in `.aw/state/g1hcns/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m "not core and not slow and not livecorpus" --tb=line` across all 12 E-03 modules in `.aw/state/g1hcns/scratch`: `143 passed in 10.07s` (exit 0, 0 failures); cross-module sanity check `python3 -m pytest -o addopts="" --tb=line tests/test_subtest_row_verdicts.py` passed (`8 passed in 5.13s`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: Combined 25-module unmarked run in `.aw/state/g1hcns/scratch`: `319 passed in 29.78s` (exit 0, 0 failures, 1 deselected slow test). Full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/g1hcns/scratch`: `3005 passed, 1 skipped, 11 warnings in 175.77s (0:02:55)` (0 core test failures; wall-time budget notice under host load 8.21 on 12 CPUs). `ruff check --select F811` (`All checks passed!`) and `mypy` (`Success: no issues found in 9 source files`) clean across all 9 edited production modules. F-02 (`none`), F-03 (`none`), and F-06 populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U03 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/g1hcns/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit g1hcns` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` (`git apply --stat` cumulative total: `247 files changed, 40529 insertions(+), 27171 deletions(-)`); removed `.aw/state/g1hcns/scratch` (`git worktree list` shows only primary checkout `main` and `.aw/worktrees/g1hcns`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` passed (`3 passed in 1.41s`); `git status --short` shows only `- Scope-Paths:` modified (`M .aw/records/plans/pending/20261128-metastore-333-g1hcns-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md` and `M .aw/system/cutover/metastore-code.cutover.patch`); committed path-scoped via `aw commit g1hcns`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:jyadvf` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/g1hcns/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit g1hcns -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

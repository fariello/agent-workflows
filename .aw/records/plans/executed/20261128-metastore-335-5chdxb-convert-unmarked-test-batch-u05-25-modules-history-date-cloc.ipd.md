# IPD: Convert unmarked test batch U05 (25 modules, history-date-clock through limit-reach-check-search) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U05 converts 25 test modules (146 class-(b) failures, `tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/5chdxb/scratch` with both cutover patches applied, sequenced after unmarked batch U04 (`qh6a6q`, Order 334) and ahead of unmarked batch U06 (`73tx2x`, Order 336). Convert the 25 unmarked test modules assigned to Batch U05 in research report `6wh98r` Sections 3 and 4 (`tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject (including `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present`), and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. Preserve `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` (imported by `tests/test_loaded_code.py` in Batch U06 `73tx2x`) and keep existing passing `@pytest.mark.core` tests in mixed-tier module `tests/test_history_order.py` green. No live-repository `REPO_ROOT` schema-1 refusals exist in this batch (`6wh98r` Section 1), so every test across all 25 modules must pass with 0 failures (exit 0) on the switched tree. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 failures and bare `python3 -m pytest --tb=line` passes with 0 core failures (including mixed-tier core module `tests/test_history_order.py`), then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-335-5chdxb-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261130-e3h9ag-01-e3h9ag-map-roadmaps-to-roadmap-in-artifact-meta-legacy-pl.backlog.md (defect-report backlog carrier e3h9ag filed per runner prompt auto-reconciled by aw agy run)
- Item-Dependencies: executed:qh6a6q
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 335
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 5chdxb

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 5chdxb verified (set metastore, attempt 2). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261130-e3h9ag-01-e3h9ag-map-roadmaps-to-roadmap-in-artifact-meta-legacy-pl.backlog.md: defect-report backlog carrier e3h9ag filed per runner prompt (auto-reconciled by aw agy run)] [Scope attribution - 1 changed path(s) OUTSIDE Scope-Paths were DISREGARDED as not attributable to this execution (evidence: run-record-exact), so no --scope-reason was demanded for them: .aw/records/backlog/open/20261129-8bj6b1-01-8bj6b1-runner-startup-omit-pre-executed-noise.backlog.md]
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U05, 25 modules, 146 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U05 (`tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules passes with 0 failures (exit 0) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/5chdxb/scratch HEAD`. Inside `.aw/state/5chdxb/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/5chdxb/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U05 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 13 modules of Batch U05 inside `.aw/state/5chdxb/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; note `tests/test_history_order.py` is a mixed-tier module carrying `@pytest.mark.core` class `ArtifactMetaHistoryMigrationTests` that must stay green, and preserve `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` imported by `tests/test_loaded_code.py` in Batch U06 `73tx2x`):
  1. `tests/test_history_date_clock.py` (5 class-(b) failures at baseline; total 5)
  2. `tests/test_history_date_clock_parity.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_history_date_clock_residual.py` (2 class-(b) failures at baseline; total 2)
  4. `tests/test_history_date_clock_sidecar.py` (1 class-(b) failure at baseline; total 1)
  5. `tests/test_history_label_parity.py` (5 class-(b) failures at baseline; total 5)
  6. `tests/test_history_order.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_history_provenance.py` (3 class-(b) failures at baseline; total 3)
  8. `tests/test_history_write_order.py` (8 class-(b) failures at baseline; total 8)
  9. `tests/test_hook_and_suite_fix_it.py` (6 class-(b) failures at baseline; total 6)
  10. `tests/test_hostcapgate_descriptor_freeze.py` (1 class-(b) failure at baseline; total 1)
  11. `tests/test_hostdedup_third_host.py` (2 class-(b) failures at baseline; total 2)
  12. `tests/test_identity_rename_hint.py` (4 class-(b) failures at baseline; total 4)
  13. `tests/test_implementing_spec_replan.py` (1 class-(b) failure at baseline; total 1)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 12 modules of Batch U05 inside `.aw/state/5chdxb/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; in `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present`, keep literal legacy bullet text per rule 3 because legacy record detection is the test's subject):
  1. `tests/test_index_check_agent_records.py` (13 class-(b) failures at baseline; total 13)
  2. `tests/test_index_write_agent_records.py` (5 class-(b) failures at baseline; total 5)
  3. `tests/test_installer_scaffold_preview_parity.py` (1 class-(b) failure at baseline; total 1)
  4. `tests/test_ipd_authoring.py` (19 class-(b) failures at baseline; total 19)
  5. `tests/test_ipd_lifecycle_backward_edges.py` (3 class-(b) failures at baseline; total 3)
  6. `tests/test_ipd_set_plan.py` (18 class-(b) failures at baseline; total 18)
  7. `tests/test_ipdrunner_runagy_shim.py` (1 class-(b) failure at baseline; total 1)
  8. `tests/test_layout_inventory.py` (1 class-(b) failure at baseline; total 1)
  9. `tests/test_legacy_finalize.py` (15 class-(b) failures at baseline; total 15)
  10. `tests/test_lifecycle_gate_coverage.py` (3 class-(b) failures at baseline; total 3)
  11. `tests/test_lifecycle_holder_gate.py` (12 class-(b) failures at baseline; total 12)
  12. `tests/test_limit_reach_check_search.py` (12 class-(b) failures at baseline; total 12)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/5chdxb/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U05: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_history_date_clock.py tests/test_history_date_clock_parity.py tests/test_history_date_clock_residual.py tests/test_history_date_clock_sidecar.py tests/test_history_label_parity.py tests/test_history_order.py tests/test_history_provenance.py tests/test_history_write_order.py tests/test_hook_and_suite_fix_it.py tests/test_hostcapgate_descriptor_freeze.py tests/test_hostdedup_third_host.py tests/test_identity_rename_hint.py tests/test_implementing_spec_replan.py tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_installer_scaffold_preview_parity.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_backward_edges.py tests/test_ipd_set_plan.py tests/test_ipdrunner_runagy_shim.py tests/test_layout_inventory.py tests/test_legacy_finalize.py tests/test_lifecycle_gate_coverage.py tests/test_lifecycle_holder_gate.py tests/test_limit_reach_check_search.py` (0 failures, exit 0; no live-repository `REPO_ROOT` schema-1 refusals exist in Batch U05).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced into `@pytest.mark.core` tests inside mixed-tier module `tests/test_history_order.py` or elsewhere in the core suite).
  Record any rule-4 retirements in F-02 (or `none`) and `none` in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U05 reaches 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/5chdxb/scratch add -A`) and write `git -C .aw/state/5chdxb/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/5chdxb/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 5chdxb -- .aw/records/plans/pending/20261128-metastore-335-5chdxb-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U05; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- No live-repository `REPO_ROOT` refusals exist in this batch (`6wh98r` Section 1); every failing test in these modules must reach 0 failures (exit 0) on the switched tree.
- Mixed-tier core module and prior patch hunks: `tests/test_history_order.py` carries `@pytest.mark.core` class `ArtifactMetaHistoryMigrationTests` (already partially updated in `.aw/system/cutover/metastore-code.cutover.patch`, alongside `tests/test_history_date_clock_sidecar.py`, `tests/test_history_provenance.py`, and `tests/test_legacy_finalize.py`); preserve all passing core assertions.
- Cross-module test symbol contract: `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` is imported directly by `tests/test_loaded_code.py` (Batch U06 `73tx2x`); preserve its name and value.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git -C .aw/state/5chdxb/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on `1419f8ca2ca71a1800bce67fffa3a149ab1b00d5` (prior Attempt 1 base on `d1c2bda8388b7cca0fb0802b82a3a1cac544881a`: `a6972f70fc3cefa16f98bd93f5ed71e2a4909023`) | `4195638ce652eb9eaed73e3cf3f791db3e0bc43c` |
| F-02 | Spec `4sd62s` Sections 4.1, 4.2, 4.3, 4.4, and 5.2 step 2 | Four Rule-4 retirements across three Batch U05 modules: (1) `tests/test_history_date_clock_residual.py::test_proposal_fallback_record_records_utc_date` (spec `4sd62s` Sections 4.1, 4.2, 5.2 step 2: `runner_shared.py::perform_coordinator_proposal_file::_write_fallback_record` stopped writing retired inline `## Workflow history` sections into untracked run-dir fallback proposal files); (2) `tests/test_history_label_parity.py::HistoryLabelParityTests::test_e_reattach_history_default_label_is_legacy_set` (spec `4sd62s` Sections 4.1-4.3, 5.2 step 2: `backlog.py::_reattach_history` removed with inline workflow history rewriting); (3-4) `tests/test_legacy_finalize.py::AnnotatedLegacyHeaderTests::test_derive_baseline_finds_an_annotated_approval` and `test_finalize_completes_and_keeps_the_annotation` (spec `4sd62s` Sections 4.1, 4.2, 4.4, 5.2 step 2: status is a strict enum in `.aw/records/meta/<id6>.jsonl`, `artifact_meta.read_at` does not fall back to raw bullet parsing when `meta/<id6>.jsonl` is absent, and `status_set` removed inline `- Status:` bullet rewriting / `- Prior-Status:` synthesis). |
| F-03 | Combined 25-module unmarked run in `.aw/state/5chdxb/scratch` | `none` |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U05: 25 modules (`tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py`), 146 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 25 U05 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-244`/`V-244`, prerequisite `qh6a6q`, successor `73tx2x`, and cross-test imports) | Verified all 25 module paths exist on disk and match `6wh98r` Section 4 (43 E-02 + 103 E-03 = 146 class-(b) nodes, 0 live-repo refusals; `REPO_ROOT` in `tests/test_history_date_clock_residual.py`, `tests/test_index_check_agent_records.py`, `tests/test_index_write_agent_records.py`, and `tests/test_ipdrunner_runagy_shim.py` is `PYTHONPATH` or shim script path only), identified mixed-tier `@pytest.mark.core` module `tests/test_history_order.py` and four modules with existing hunks in `.aw/system/cutover/metastore-code.cutover.patch`, verified rule-3 legacy fixture subject in `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present`, and flagged `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` imported by `tests/test_loaded_code.py`. |
| F-06 | Minimal schema-2 reproduction in `.aw/state/5chdxb/scratch`, backlog item `e3h9ag`, and maintainer Option 1 authorization (`248-5chdxb-a1-prod-bug-u05-roadmaps-mapping`, 2026-11-30) | Verified cutover production log-awareness bug in `.aw/system/cutover/metastore-code.cutover.patch`: `agent_workflows/artifact_meta.py::_LEGACY_PLURAL_TO_TYPE` omitted `"roadmaps": "roadmap"` and `agent_workflows/artifact_meta.py::_normalize_legacy_types` omitted `(".roadmap.md", "roadmaps")` from `suffix_map`, causing `check_engine.py` callers (`check_name_identity`, `check_setid_length`, etc.) to skip roadmap metadata logs and blocking `tests/test_identity_rename_hint.py::TestIdentityRenameHint::test_roadmap_tree_conforming_set_group_hint_resolves`. Per maintainer Option 1 authorization in Attempt 2, added `"roadmaps": "roadmap"` to `_LEGACY_PLURAL_TO_TYPE` (updating the stale comment) and `(".roadmap.md", "roadmaps")` to `_normalize_legacy_types` inside `.aw/system/cutover/metastore-code.cutover.patch`; verified `tests/test_identity_rename_hint.py` (`4 passed in 5.84s`), `ruff check --select F811` (`All checks passed!`), `mypy agent_workflows/artifact_meta.py` (`Success: no issues found in 1 source file`), all 25 Batch U05 modules (`298 passed, 1 skipped in 51.63s`), and bare core gate (`3014 passed, 1 skipped, 11 warnings in 255.89s`, exit 0). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/5chdxb/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U05.
3. E-03: Convert the remaining 12 modules of Batch U05.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U05 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U05 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U05: owned by Orders 336 through 340 (`73tx2x` through `8ath4d`).
  - Carrier: 73tx2x
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U05 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U05 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/5chdxb/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/5chdxb/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/5chdxb/scratch HEAD` at `1419f8ca2ca71a1800bce67fffa3a149ab1b00d5` (Attempt 1 started at `d1c2bda8388b7cca0fb0802b82a3a1cac544881a`); `git -C .aw/state/5chdxb/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch` exited 0; `BASE=$(git -C .aw/state/5chdxb/scratch write-tree)` recorded `4195638ce652eb9eaed73e3cf3f791db3e0bc43c` in F-01 (prior Attempt 1 base `a6972f70fc3cefa16f98bd93f5ed71e2a4909023`); `git -C .aw/state/5chdxb/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exited 0.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/5chdxb/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 13 E-02 modules in `.aw/state/5chdxb/scratch`: `76 passed, 1 skipped in 36.28s` (exit 0, 0 failures; `tests/test_identity_rename_hint.py` `4 passed in 5.84s` after maintainer-authorized fix `e3h9ag`; `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` preserved; `tests/test_history_order.py` core tests `8 passed, 7 deselected in 0.33s`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-03 modules in `.aw/state/5chdxb/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 12 E-03 modules in `.aw/state/5chdxb/scratch`: `222 passed in 37.16s` (exit 0, 0 failures). Kept literal legacy bullet text in `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present` per Rule 3.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: Combined 25-module Batch U05 unmarked run in `.aw/state/5chdxb/scratch`: `298 passed, 1 skipped in 51.63s` (exit 0, 0 failures). Full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/5chdxb/scratch`: `3014 passed, 1 skipped, 11 warnings in 255.89s (0:04:15)` (exit 0, 0 core test failures; host oversubscribed 1-minute load average 15.01 on 12 CPUs). `tests/test_m0001_conversion.py`: `11 passed in 1.64s` (exit 0). `ruff check --select F811 agent_workflows/artifact_meta.py` (`All checks passed!`) and `mypy agent_workflows/artifact_meta.py` (`Success: no issues found in 1 source file`) clean. F-02 (4 Rule-4 retirements with spec `4sd62s` citations), F-03 (`none`), and F-06 (`e3h9ag`, resolved per maintainer Option 1 authorization) populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U05 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/5chdxb/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 5chdxb` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` (`git apply --stat` shows all 25 Batch U05 test modules plus `agent_workflows/artifact_meta.py` fix `e3h9ag` and cumulative totals `293 files changed, 44433 insertions(+), 31060 deletions(-)`); removed `.aw/state/5chdxb/scratch` (`git worktree list` shows only primary checkout `main` and `.aw/worktrees/5chdxb_attempt2`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` passed (`3 passed in 0.83s`); `git status --short` shows only `- Scope-Paths:` modified (`M .aw/records/plans/pending/20261128-metastore-335-5chdxb-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md` and `M .aw/system/cutover/metastore-code.cutover.patch`); committed path-scoped via `aw commit 5chdxb`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:qh6a6q` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/5chdxb/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 5chdxb -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

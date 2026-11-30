# IPD: Convert unmarked test batch U08 (25 modules, receipt-lane-record through run-proposal-channel) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U08 converts 25 test modules (154 class-(b) failures, `tests/test_receipt_lane_record.py` through `tests/test_run_proposal_channel.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/q0vo0y/scratch` with both cutover patches applied, sequenced after unmarked batch U07 (`9zkk8s`, Order 337) and ahead of unmarked batch U09 (`0udx0g`, Order 339). Convert the 25 unmarked test modules assigned to Batch U08 in research report `6wh98r` Sections 3 and 4 (`tests/test_receipt_lane_record.py` through `tests/test_run_proposal_channel.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. Preserve exported shared test helpers imported by other suites (`_make_test_repo` in `tests/test_review_sequence_runner.py`, imported by already-passing core module `tests/test_runner_shared.py`, alongside the 6 helpers imported by `tests/test_review_rereview.py`; and `_create_plan_file` and `_create_test_repo` in `tests/test_run_proposal_channel.py`, imported by already-passing `tests/test_attended_session.py`), and preserve passing `@pytest.mark.core` tests in already-patched mixed-tier modules `tests/test_review_findings_gate.py` and `tests/test_review_rereview.py`. In `tests/test_research_unsafe_field.py`, 1 node (`TestResearchUnsafeField::test_non_regression_live_research_tree_clean`) reads live `REPO_ROOT` schema-1 records (`6wh98r` Section 1); keep that 1 live-repo node unmodified and record it in Findings row F-03 while converting the other 8 temp-repo tests (all 13 E-02 modules reach strict 0 failures, exit 0). In `tests/test_review_rereview.py`, `TestReviewRereviewRunner::test_ac14_resume_inside_pass2` uses an invalid 8-character `id6="respass2"` (production recursion fixed by prerequisite Order 329 `3ekfua`, backlog `vmkwi7`); replace it with a valid 6-character id6 alongside the file's other 6 mechanical fixture conversions. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 non-live-repo failures (only that exact 1 allowed `REPO_ROOT` schema-1 refusal node failing) and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture (a narrow, bounded defect where production code still assumes legacy markdown instead of log-backed metadata, without changing any public contract or architecture), you are pre-authorized by the maintainer (2026-11-30) to fix it directly inside the scratch worktree so the fix lands in `.aw/system/cutover/metastore-code.cutover.patch`, record the fix and its reproduction in Findings, add a focused regression test in scratch, and confirm the bare core suite passes with 0 failures; never weaken assertions, and stop and ask only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-338-q0vo0y-convert-unmarked-test-batch-u08-25-modules-receipt-lane-reco.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:9zkk8s
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 338
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: q0vo0y

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: q0vo0y verified (set metastore, attempt 1).
- 2026-11-30 note (maintainer): Pre-authorized fixing narrow, verified cutover production log-awareness bugs directly inside the scratch worktree (packaged into .aw/system/cutover/metastore-code.cutover.patch with a targeted regression test and Findings entry) without parking for human permission.
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U08, 25 modules, 154 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U08 (`tests/test_receipt_lane_record.py` through `tests/test_run_proposal_channel.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every non-live-repo unmarked test in these modules passes with 0 failures (leaving only the 1 allowed `REPO_ROOT` schema-1 refusal node in `tests/test_research_unsafe_field.py`) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/q0vo0y/scratch HEAD`. Inside `.aw/state/q0vo0y/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/q0vo0y/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U08 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 13 modules of Batch U08 inside `.aw/state/q0vo0y/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature):
  1. `tests/test_receipt_lane_record.py` (1 class-(b) failure at baseline; total 1)
  2. `tests/test_records_root_accessor.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_release_gate_one_way_mismatch.py` (1 class-(b) failure at baseline; total 1)
  4. `tests/test_release_sentinel_succession.py` (7 class-(b) failures at baseline; total 7)
  5. `tests/test_releases.py` (7 class-(b) failures at baseline; total 7)
  6. `tests/test_releases_cli.py` (9 class-(b) failures at baseline; total 9)
  7. `tests/test_rename_group_machine_output.py` (6 class-(b) failures at baseline; total 6)
  8. `tests/test_rename_receipt_guard.py` (7 class-(b) failures at baseline; total 7)
  9. `tests/test_research_archive.py` (18 class-(b) failures at baseline; total 18)
  10. `tests/test_research_cmd_create.py` (9 class-(b) failures at baseline; total 9)
  11. `tests/test_research_date_containment.py` (2 class-(b) failures at baseline; total 2)
  12. `tests/test_research_index_name_fm_mismatch.py` (4 class-(b) failures at baseline; total 4)
  13. `tests/test_research_rename_frontmatter.py` (15 class-(b) failures at baseline; total 15)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no live-repo refusals exist in E-02), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 12 modules of Batch U08 inside `.aw/state/q0vo0y/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; in `tests/test_research_unsafe_field.py`, keep the 1 allowed `REPO_ROOT` schema-1 refusal node `TestResearchUnsafeField::test_non_regression_live_research_tree_clean` unmodified for F-03; in `tests/test_review_rereview.py`, replace 8-character `id6="respass2"` in `TestReviewRereviewRunner::test_ac14_resume_inside_pass2` with a valid 6-character id6 alongside its 6 mechanical conversions and preserve the 4 already-patched `@pytest.mark.core` tests; preserve the already-patched `@pytest.mark.core` tests in `tests/test_review_findings_gate.py`; preserve `_make_test_repo` in `tests/test_review_sequence_runner.py` imported by core module `tests/test_runner_shared.py`, plus the 6 helpers imported by `tests/test_review_rereview.py`; and preserve `_create_plan_file` and `_create_test_repo` in `tests/test_run_proposal_channel.py` imported by passing `tests/test_attended_session.py`):
  1. `tests/test_research_set_assign_date_containment.py` (3 class-(b) failures at baseline; total 3)
  2. `tests/test_research_unsafe_field.py` (8 class-(b) failures at baseline; total 9)
  3. `tests/test_resolver_bypass_sites_climb.py` (5 class-(b) failures at baseline; total 5)
  4. `tests/test_review_failure_reason.py` (1 class-(b) failure at baseline; total 1)
  5. `tests/test_review_findings_gate.py` (1 class-(b) failure at baseline; total 1)
  6. `tests/test_review_record_classifier.py` (7 class-(b) failures at baseline; total 7)
  7. `tests/test_review_rereview.py` (6 class-(b) failures at baseline; total 7)
  8. `tests/test_review_sequence_runner.py` (8 class-(b) failures at baseline; total 8)
  9. `tests/test_review_staleness_advisory.py` (3 class-(b) failures at baseline; total 3)
  10. `tests/test_review_sweep_lane_refusal_isolation.py` (2 class-(b) failures at baseline; total 2)
  11. `tests/test_review_unreviewed_deps.py` (6 class-(b) failures at baseline; total 6)
  12. `tests/test_run_proposal_channel.py` (15 class-(b) failures at baseline; total 15)
  - Depends on: E-02
  - Expected outcome: all non-live-repo unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`; the only remaining failure is the 1 allowed `REPO_ROOT` schema-1 refusal node `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean`), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/q0vo0y/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U08: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_receipt_lane_record.py tests/test_records_root_accessor.py tests/test_release_gate_one_way_mismatch.py tests/test_release_sentinel_succession.py tests/test_releases.py tests/test_releases_cli.py tests/test_rename_group_machine_output.py tests/test_rename_receipt_guard.py tests/test_research_archive.py tests/test_research_cmd_create.py tests/test_research_date_containment.py tests/test_research_index_name_fm_mismatch.py tests/test_research_rename_frontmatter.py tests/test_research_set_assign_date_containment.py tests/test_research_unsafe_field.py tests/test_resolver_bypass_sites_climb.py tests/test_review_failure_reason.py tests/test_review_findings_gate.py tests/test_review_record_classifier.py tests/test_review_rereview.py tests/test_review_sequence_runner.py tests/test_review_staleness_advisory.py tests/test_review_sweep_lane_refusal_isolation.py tests/test_review_unreviewed_deps.py tests/test_run_proposal_channel.py` (0 non-live-repo failures; the only remaining `FAILED` node must be the 1 allowed `REPO_ROOT` schema-1 refusal node in `tests/test_research_unsafe_field.py` listed in `6wh98r` Section 1: `TestResearchUnsafeField::test_non_regression_live_research_tree_clean`).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (including the `@pytest.mark.core` tests inside mixed-tier modules `tests/test_review_findings_gate.py`, `tests/test_review_rereview.py`, and cross-importer `tests/test_runner_shared.py`).
  Record any rule-4 retirements in F-02 (or `none`) and the 1 allowed live-repo refusal node in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U08 reaches 0 non-live-repo unmarked failures (only `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` fails) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/q0vo0y/scratch add -A`) and write `git -C .aw/state/q0vo0y/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/q0vo0y/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit q0vo0y -- .aw/records/plans/pending/20261128-metastore-338-q0vo0y-convert-unmarked-test-batch-u08-25-modules-receipt-lane-reco.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U08; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_research_unsafe_field.py`, 1 node (`TestResearchUnsafeField::test_non_regression_live_research_tree_clean`) reads live `REPO_ROOT` schema-1 records (`6wh98r` Section 1); keep that 1 live-repo node unmodified and record it in F-03 while converting the other 8 temp-repo tests. No other Batch U08 module has unmarked live-repo refusals (`tests/test_review_record_classifier.py::TestLiveCorpusNoVerdictRefusal::test_no_pending_plan_has_verdict_class_refusal` is marked `@pytest.mark.livecorpus`, and `REPO_ROOT` in `tests/test_records_root_accessor.py` and `tests/test_review_staleness_advisory.py` is `PYTHONPATH` only). In `tests/test_review_rereview.py`, `TestReviewRereviewRunner::test_ac14_resume_inside_pass2` uses an invalid 8-character `id6="respass2"` (production recursion fixed by prerequisite Order 329 `3ekfua`, backlog `vmkwi7`); replace it with a valid 6-character id6 alongside the file's other 6 mechanical fixture conversions.
- Cross-module shared helper contracts and mixed-tier modules: `tests/test_review_sequence_runner.py` exports `_make_test_repo` (imported by already-passing core module `tests/test_runner_shared.py` in `.aw/system/cutover/metastore-code.cutover.patch`) plus `_DEFAULT_PLAN_HISTORY`, `_HOSTS`, `_rewrite_plan_via_builder`, `_write_plan`, and `_write_review_record` (imported by `tests/test_review_rereview.py`), and `tests/test_run_proposal_channel.py` exports `_create_plan_file` and `_create_test_repo` (imported by already-passing `tests/test_attended_session.py`). Preserve their signatures and behavior during conversion. Mixed-tier modules `tests/test_review_findings_gate.py` and `tests/test_review_rereview.py` (both already partially patched in `.aw/system/cutover/metastore-code.cutover.patch`) must keep all `@pytest.mark.core` tests green.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/q0vo0y/scratch` (E-01) | `47a426b6e18fb745df5ef8db60e909518ff767f3` |
| F-02 | Batch U08 conversion audit across all 25 modules (E-02, E-03, E-04) | `none` (0 rule-4 test retirements; all 25 modules kept full behavioral coverage). |
| F-03 | Combined 25-module unmarked sweep in `.aw/state/q0vo0y/scratch` (E-04) | 1 allowed live-repository schema-1 refusal remaining for `x1mmdp` F-03: `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` (`MetadataSchemaError: Repository metadata schema is 1 (current is 2)`). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U08: 25 modules (`tests/test_receipt_lane_record.py` through `tests/test_run_proposal_channel.py`), 154 class-(b) mechanical failure nodes plus 1 class-(a) live-repo refusal node in `tests/test_research_unsafe_field.py` and 1 class-(c) `vmkwi7` node in `tests/test_review_rereview.py`. |
| F-05 | Static audit during `/plan-review` (all 25 U08 modules verified against `6wh98r` Sections 1, 3, and 4, `3ekfua`, orchestrator `63ib9r` `E-247`/`V-247`, prerequisite `9zkk8s`, successor `0udx0g`, `.aw/system/cutover/metastore-code.cutover.patch`, and cross-test imports) | Verified all 25 module paths exist on disk and match `6wh98r` Section 4 (89 E-02 + 65 E-03 = 154 class-(b) nodes plus 1 class-(a) live-repo refusal node in `tests/test_research_unsafe_field.py` and 1 class-(c) `vmkwi7` node in `tests/test_review_rereview.py` owned by `3ekfua`); verified `REPO_ROOT` in `tests/test_records_root_accessor.py` and `tests/test_review_staleness_advisory.py` is `PYTHONPATH` only and `tests/test_review_record_classifier.py::TestLiveCorpusNoVerdictRefusal::test_no_pending_plan_has_verdict_class_refusal` carries `@pytest.mark.livecorpus`; verified already-patched mixed-tier `@pytest.mark.core` modules `tests/test_review_findings_gate.py` and `tests/test_review_rereview.py` (with `id6="respass2"` in `test_ac14_resume_inside_pass2`); and identified cross-module shared helper contracts in `tests/test_review_sequence_runner.py` (`tests/test_runner_shared.py`, `tests/test_review_rereview.py`) and `tests/test_run_proposal_channel.py` (`tests/test_attended_session.py`). |
| F-06 | Pre-authorized cutover production log-awareness fixes applied inside `.aw/state/q0vo0y/scratch` (2026-11-30 maintainer note) and packaged into `.aw/system/cutover/metastore-code.cutover.patch`; verified by `mypy` (`Success: no issues found in 2 source files`), `ruff check --select F811,F821` (`All checks passed!`), targeted regression tests, and bare core gate (`3014 passed, 1 skipped, 0 failed`) | Fixed three narrow cutover log-awareness defects exposed on log-format fixtures: (1) `agent_workflows/review_basis.py` (`contract_digest`, `_read_plan_meta`, `provisional_targets`, `stale_bases`) still read `status` via `read_loose_status`, `plan_role` via `_is_orchestrator_text`, and `frozen_region_digest` without companion `state`; updated to read `artifact_meta.read(id6, ...)` with text fallback and pass `state=st` into `frozen_region_digest`, pinned by new regression test `tests/test_review_unreviewed_deps.py::test_stale_bases_detects_log_backed_scope_paths_change` plus the existing suite. (2) `agent_workflows/runner_shared.py` (`run_review_sequence` -> `_resolve_plan_meta_log_path`, `_revert_verdict_guard`, P1 structural-diff revert, `_fail_incomplete`) checked companion log state in `_check_verdict_guard` but restored only `plan_file` on pre-S7 revert/failure, leaving premature `readiness` in `meta/<id6>.jsonl`; snapshotted and restored `meta/<id6>.jsonl` alongside `plan_file`, pinned by `tests/test_review_sequence_runner.py::TestReviewSequenceRunner::test_ac07_readiness_written_before_s7_reverted_and_reasked` and `tests/test_review_rereview.py::TestReviewRereviewRunner::test_verdict_guard_revert_in_pass2_prompt`. (3) `agent_workflows/runner_shared.py` (`perform_coordinator_proposal_file`) inherited proposing plan `priority`, `work_kind`, and `blocks_release` only via legacy bullet parsing instead of `artifact_meta.read(item_id6, ...)`, dropping log-backed values to `medium`/`bug`/`next`; updated to read companion log state first with legacy fallback, pinned by `tests/test_run_proposal_channel.py::test_material_proposal_creates_backlog_item_on_main[oc/agy]` and `tests/test_run_proposal_channel.py::test_small_proposal_creates_draft_plan_on_main[oc/agy]`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/q0vo0y/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U08.
3. E-03: Convert the remaining 12 modules of Batch U08.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U08 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U08 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U08: owned by Orders 339 through 340 (`0udx0g` through `8ath4d`).
  - Carrier: 0udx0g
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U08 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U08 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/q0vo0y/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/q0vo0y/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/q0vo0y/scratch HEAD` at `4c184844bdedc817dbdf7fa3d17bfe3a2fae91dd` (exit 0); inside `.aw/state/q0vo0y/scratch`, ran `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` (exit 0), recorded `BASE=$(git write-tree)` = `47a426b6e18fb745df5ef8db60e909518ff767f3` in F-01, and ran `git apply --index .aw/system/cutover/metastore-code.cutover.patch` (exit 0).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/q0vo0y/scratch` showing 0 failures (exit 0).
  - Observed evidence: `(cd .aw/state/q0vo0y/scratch && python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_receipt_lane_record.py tests/test_records_root_accessor.py tests/test_release_gate_one_way_mismatch.py tests/test_release_sentinel_succession.py tests/test_releases.py tests/test_releases_cli.py tests/test_rename_group_machine_output.py tests/test_rename_receipt_guard.py tests/test_research_archive.py tests/test_research_cmd_create.py tests/test_research_date_containment.py tests/test_research_index_name_fm_mismatch.py tests/test_research_rename_frontmatter.py)` -> exit 0: `216 passed in 28.38s` (0 failures; baseline was `89 failed, 127 passed`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output and `FAILED` line covering all 12 E-03 modules in `.aw/state/q0vo0y/scratch` proving 0 non-live-repo failures and that the only remaining `FAILED` node is `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean`.
  - Observed evidence: `(cd .aw/state/q0vo0y/scratch && python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_research_set_assign_date_containment.py tests/test_research_unsafe_field.py tests/test_resolver_bypass_sites_climb.py tests/test_review_failure_reason.py tests/test_review_findings_gate.py tests/test_review_record_classifier.py tests/test_review_rereview.py tests/test_review_sequence_runner.py tests/test_review_staleness_advisory.py tests/test_review_sweep_lane_refusal_isolation.py tests/test_review_unreviewed_deps.py tests/test_run_proposal_channel.py)` -> `FAILED tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` | `1 failed, 194 passed in 29.97s` (0 non-live-repo failures; baseline was `65 failed, 129 passed`; downstream importer `tests/test_attended_session.py` also passed 100%, and mixed-tier core suites `tests/test_review_findings_gate.py` and `tests/test_review_rereview.py` passed 100%).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output and `FAILED` line proving 0 non-live-repo failures (only `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` fails), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: (1) Combined 25-module unmarked sweep in `.aw/state/q0vo0y/scratch` (`--randomly-seed=3100489553`): `FAILED tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` | `1 failed, 410 passed in 58.58s` (0 non-live-repo failures). (2) Full bare core gate in `.aw/state/q0vo0y/scratch` (`python3 -m pytest --tb=line`): `3014 passed, 1 skipped, 11 warnings in 180.20s (0:03:00)` (0 core failures; wall-time budget advisory only due to host 1-minute load average 11.83 on 12 CPUs). (3) `ruff check --select F811,F821` across all 25 test modules and 2 touched production files: `All checks passed!`; `mypy agent_workflows/review_basis.py agent_workflows/runner_shared.py`: `Success: no issues found in 2 source files`. (4) Findings F-02 (`none`), F-03 (exact 1 allowed live-repo refusal node), and F-06 (3 pre-authorized cutover log-awareness fixes) populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U08 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/q0vo0y/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit q0vo0y` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` from base tree `47a426b6e18fb745df5ef8db60e909518ff767f3`; `git apply --stat` cumulative total: `359 files changed, 49084 insertions(+), 35135 deletions(-)` (includes all 24 modified U08 test modules; `tests/test_review_sweep_lane_refusal_isolation.py` already passed 8/8 unchanged; plus `agent_workflows/review_basis.py` and `agent_workflows/runner_shared.py`). Removed `.aw/state/q0vo0y/scratch`; `git worktree list` shows only main checkout and lane worktree `aw/lane/q0vo0y` (scratch removed). Guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py`: `test_check_refuses_a_patch_that_no_longer_applies PASSED`, `test_code_patch_applies_after_docs_patch PASSED`, `test_code_patch_touches_files PASSED` (`3 passed in 0.58s`, exit 0). `git status --short` confirms only `- Scope-Paths:` modified (`.aw/system/cutover/metastore-code.cutover.patch` and this plan). Path-scoped commit created via `aw commit q0vo0y -- .aw/records/plans/pending/20261128-metastore-338-q0vo0y-convert-unmarked-test-batch-u08-25-modules-receipt-lane-reco.ipd.md .aw/system/cutover/metastore-code.cutover.patch` (commit hash recorded in lane outcome JSON and execution report; not pushed).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:9zkk8s` is satisfied; open questions: none open. Edit tests and any pre-authorized cutover production log-awareness fixes ONLY inside `.aw/state/q0vo0y/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions; for a narrow, verified cutover production log-awareness bug that reproduces on a minimal log-format fixture without changing any public contract or architecture, you are pre-authorized by the maintainer (2026-11-30) to fix it inside `.aw/state/q0vo0y/scratch` (packaging the fix into `.aw/system/cutover/metastore-code.cutover.patch`), add a targeted regression test, and record it in Findings rather than stopping to ask; stop and report only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit q0vo0y -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

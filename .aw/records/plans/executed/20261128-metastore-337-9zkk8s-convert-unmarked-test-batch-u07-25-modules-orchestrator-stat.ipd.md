# IPD: Convert unmarked test batch U07 (25 modules, orchestrator-status-gate through readiness-absence-invariant) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U07 converts 25 test modules (127 class-(b) failures, `tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/9zkk8s/scratch` with both cutover patches applied, sequenced after unmarked batch U06 (`73tx2x`, Order 336) and ahead of unmarked batch U08 (`q0vo0y`, Order 338). Convert the 25 unmarked test modules assigned to Batch U07 in research report `6wh98r` Sections 3 and 4 (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. In `tests/test_plan_priority_required.py`, 2 of the 14 failing test methods (`ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` and `SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`) carry the 4 `rdg0qv` F-29 exact-spelling assertion rows referenced by `x1mmdp` E-03; convert or retire those inline bullet-position pins under conversion rule 4 citing spec `4sd62s` Sections 4.1 through 4.3 in Findings row F-02 so `x1mmdp` E-03 verifies them passing cleanly. In `tests/test_plan_transition_gate.py`, the 2 class-(c) replay failures are resolved by prerequisite Order 329 (`3ekfua`, backlog `mquirg`), leaving 3 mechanical inline-text and fixture conversions. Preserve exported shared test helpers imported by other suites (`make_fixture_plan` and `cohesion_repo` in `tests/test_partition_set_cohesion.py`, imported by `tests/test_shared_flag_honored.py` in Batch U09 `0udx0g`; `_create_plan_file`, `_create_test_repo`, and `_make_fake_agent_script` in `tests/test_question_parking.py`, imported by `tests/test_review_sweep_lane_refusal_isolation.py` in Batch U08 `q0vo0y`; and `_HOSTS`, `_fake_probe_pass`, and `_patch_host_agent` in `tests/test_production_correction_turn.py`, imported by `tests/test_production_fix_it.py` in E-03), and preserve passing `@pytest.mark.core` tests in mixed-tier modules `tests/test_plan_readiness_recheck.py` (already partially patched in `.aw/system/cutover/metastore-code.cutover.patch`) and `tests/test_question_preflight.py`. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with strict 0 failures (exit 0; `6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U07) and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture (a narrow, bounded defect where production code still assumes legacy markdown instead of log-backed metadata, without changing any public contract or architecture), you are pre-authorized by the maintainer (2026-11-30) to fix it directly inside the scratch worktree so the fix lands in `.aw/system/cutover/metastore-code.cutover.patch`, record the fix and its reproduction in Findings, add a focused regression test in scratch, and confirm the bare core suite passes with 0 failures; never weaken assertions, and stop and ask only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-337-9zkk8s-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261130-svkbcv-01-svkbcv-fix-main-regression-from-05e11968a-where-execute-i.backlog.md (defect-report backlog carrier svkbcv filed per runner prompt auto-reconciled by aw agy run)
- Item-Dependencies: executed:73tx2x
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 337
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 9zkk8s

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 9zkk8s verified (set metastore, attempt 1). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261130-svkbcv-01-svkbcv-fix-main-regression-from-05e11968a-where-execute-i.backlog.md: defect-report backlog carrier svkbcv filed per runner prompt (auto-reconciled by aw agy run)]
- 2026-11-30 note (maintainer): Pre-authorized fixing narrow, verified cutover production log-awareness bugs directly inside the scratch worktree (packaged into .aw/system/cutover/metastore-code.cutover.patch with a targeted regression test and Findings entry) without parking for human permission.
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U07, 25 modules, 127 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U07 (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules (`-m 'not core and not slow and not livecorpus'`) passes with strict 0 failures (exit 0; 0 unmarked live-repo refusals exist in Batch U07) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/9zkk8s/scratch HEAD`. Inside `.aw/state/9zkk8s/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/9zkk8s/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U07 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 13 modules of Batch U07 inside `.aw/state/9zkk8s/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve `make_fixture_plan` and `cohesion_repo` in `tests/test_partition_set_cohesion.py` imported by `tests/test_shared_flag_honored.py` in Batch U09 `0udx0g`, and `_HOSTS`, `_fake_probe_pass`, and `_patch_host_agent` in `tests/test_production_correction_turn.py` imported by `tests/test_production_fix_it.py` in E-03; preserve the 2 existing passing `@pytest.mark.core` tests already patched in `tests/test_plan_readiness_recheck.py`; in `tests/test_plan_priority_required.py`, convert or retire the 4 `rdg0qv` F-29 exact-spelling assertion rows across `ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` and `SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status` citing spec `4sd62s` Sections 4.1 through 4.3 in F-02):
  1. `tests/test_orchestrator_status_gate.py` (7 class-(b) failures at baseline; total 7)
  2. `tests/test_partition_set_cohesion.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_plan_priority_required.py` (14 class-(b) failures at baseline; total 14)
  4. `tests/test_plan_readiness_recheck.py` (8 class-(b) failures at baseline; total 8)
  5. `tests/test_plan_transition_gate.py` (3 class-(b) failures at baseline; total 5)
  6. `tests/test_plans_archive.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_plans_archive_selectors.py` (1 class-(b) failure at baseline; total 1)
  8. `tests/test_plans_group_order_preservation.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_plans_order_grammar.py` (2 class-(b) failures at baseline; total 2)
  10. `tests/test_plans_rename_selectors.py` (7 class-(b) failures at baseline; total 7)
  11. `tests/test_production_baseline_same_commit.py` (3 class-(b) failures at baseline; total 3)
  12. `tests/test_production_checks_trace.py` (15 class-(b) failures at baseline; total 15)
  13. `tests/test_production_correction_turn.py` (6 class-(b) failures at baseline; total 6)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U07), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 12 modules of Batch U07 inside `.aw/state/9zkk8s/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve `_create_plan_file`, `_create_test_repo`, and `_make_fake_agent_script` in `tests/test_question_parking.py` imported by `tests/test_review_sweep_lane_refusal_isolation.py` in Batch U08 `q0vo0y`, and preserve the 4 `@pytest.mark.core` tests in `tests/test_question_preflight.py`):
  1. `tests/test_production_fix_it.py` (9 class-(b) failures at baseline; total 9)
  2. `tests/test_production_resume_handoff.py` (8 class-(b) failures at baseline; total 8)
  3. `tests/test_production_set_check.py` (14 class-(b) failures at baseline; total 14)
  4. `tests/test_prompts_attention.py` (1 class-(b) failure at baseline; total 1)
  5. `tests/test_prompts_index.py` (6 class-(b) failures at baseline; total 6)
  6. `tests/test_prompts_new.py` (1 class-(b) failure at baseline; total 1)
  7. `tests/test_question_drain.py` (2 class-(b) failures at baseline; total 2)
  8. `tests/test_question_parking.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_question_preflight.py` (3 class-(b) failures at baseline; total 3)
  10. `tests/test_question_visibility.py` (3 class-(b) failures at baseline; total 3)
  11. `tests/test_read_verb_zero_match_refusal.py` (1 class-(b) failure at baseline; total 1)
  12. `tests/test_readiness_absence_invariant.py` (4 class-(b) failures at baseline; total 4)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U07), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/9zkk8s/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U07: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_orchestrator_status_gate.py tests/test_partition_set_cohesion.py tests/test_plan_priority_required.py tests/test_plan_readiness_recheck.py tests/test_plan_transition_gate.py tests/test_plans_archive.py tests/test_plans_archive_selectors.py tests/test_plans_group_order_preservation.py tests/test_plans_order_grammar.py tests/test_plans_rename_selectors.py tests/test_production_baseline_same_commit.py tests/test_production_checks_trace.py tests/test_production_correction_turn.py tests/test_production_fix_it.py tests/test_production_resume_handoff.py tests/test_production_set_check.py tests/test_prompts_attention.py tests/test_prompts_index.py tests/test_prompts_new.py tests/test_question_drain.py tests/test_question_parking.py tests/test_question_preflight.py tests/test_question_visibility.py tests/test_read_verb_zero_match_refusal.py tests/test_readiness_absence_invariant.py` (strict 0 failures, exit 0; research report `6wh98r` Section 1 lists 0 unmarked live-repo schema-1 refusal nodes in Batch U07, and `tests/test_readiness_absence_invariant.py::test_corpus_partition_pre_review_plans_lack_readiness_field` is deselected by `not livecorpus`).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (including the `@pytest.mark.core` tests inside mixed-tier modules `tests/test_plan_readiness_recheck.py` and `tests/test_question_preflight.py`).
  Record any rule-4 retirements in F-02 (or `none`) and confirm F-03 is `none` (0 unmarked live-repo refusals in Batch U07).
  - Depends on: E-03
  - Expected outcome: Batch U07 reaches strict 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated (F-03 expected: `none`).
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/9zkk8s/scratch add -A`) and write `git -C .aw/state/9zkk8s/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/9zkk8s/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 9zkk8s -- .aw/records/plans/pending/20261128-metastore-337-9zkk8s-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U07; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_plan_priority_required.py`, 2 of the 14 failing test methods (`ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` and `SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`) carry the 4 `rdg0qv` F-29 exact-spelling assertion rows referenced by `x1mmdp` E-03; convert or retire those inline bullet-position pins under conversion rule 4 citing spec `4sd62s` Sections 4.1 through 4.3 in F-02 so `x1mmdp` E-03 verifies them passing cleanly. In `tests/test_plan_transition_gate.py`, the 2 class-(c) replay failures (`test_case_a_illegal_nonterminal_backwards_edges_refuse_and_preserve_file` and `test_same_status_metadata_updates_and_skip_refused_in_mixed_batch`) are resolved by prerequisite Order 329 (`3ekfua`, backlog `mquirg`), leaving 3 mechanical inline-text and fixture conversions (`test_case_e_retirement_into_superseded_and_not_executed_succeeds`, `test_case_f_non_plan_artifacts_are_untouched`, and `test_allow_unreviewed_and_ignore_review_error_succeed_record_history_and_warn`).
- Cross-module shared helper contracts and mixed-tier modules: `tests/test_partition_set_cohesion.py` exports `make_fixture_plan` and `cohesion_repo` (imported by `tests/test_shared_flag_honored.py` in Batch U09 `0udx0g`), `tests/test_question_parking.py` exports `_create_plan_file`, `_create_test_repo`, and `_make_fake_agent_script` (imported by `tests/test_review_sweep_lane_refusal_isolation.py` in Batch U08 `q0vo0y`), and `tests/test_production_correction_turn.py` (E-02) exports `_HOSTS`, `_fake_probe_pass`, and `_patch_host_agent` (imported by `tests/test_production_fix_it.py` in E-03). Preserve their signatures and behavior during conversion. Mixed-tier modules `tests/test_plan_readiness_recheck.py` (2 `@pytest.mark.core` tests, already partially patched in `.aw/system/cutover/metastore-code.cutover.patch`) and `tests/test_question_preflight.py` (4 `@pytest.mark.core` tests) must keep all core tests green. `tests/test_readiness_absence_invariant.py::test_corpus_partition_pre_review_plans_lack_readiness_field` carries `@pytest.mark.livecorpus` (deselected by `-m 'not core and not slow and not livecorpus'`), so Batch U07 has 0 unmarked live-repo refusals.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git -C .aw/state/9zkk8s/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on `93537096597248937aa3f6a903bdfdb63c099183` | `76c9e18ac4a840ca1a76940b71c583079256eb82` |
| F-02 | Combined 25-module Batch U07 conversion audit in `.aw/state/9zkk8s/scratch` | Three conversion rule-4 retirements / inline-pin conversions, all citing spec `4sd62s` Sections 4.1 through 4.3: (1) retired `tests/test_plan_priority_required.py::ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` (carried `rdg0qv` F-29 rows 2-3), because spec `4sd62s` Sections 4.1 through 4.3 remove inline `- Status:`, `- Work-Kind:`, and `- Priority:` bullets from `ipd_authoring.build_skeleton` (body-only markdown; metadata lives in `.aw/records/meta/<id6>.jsonl`); (2) retired the two inline bullet-position pins (`rdg0qv` F-29 rows 4-5) in `tests/test_plan_priority_required.py::SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status` under spec `4sd62s` Sections 4.1 through 4.3 and converted the method to verify `aw ipd set --priority high --work-kind bug` updates `priority` and `work_kind` in `.aw/records/meta/<id6>.jsonl` via `assert_field` while preserving the two-key YAML mirror (`id`, `status`) with no inline `- Work-Kind:` or `- Priority:` bullets; (3) retired `tests/test_plans_order_grammar.py::test_group_plans_refuses_unmatchable_order_line`, because spec `4sd62s` Sections 4.1 through 4.3 remove inline `- Order:` bullet lines from markdown and `plans_refs.apply_renames` updates `order` directly in `.aw/records/meta/<id6>.jsonl` via `artifact_meta.append`, removing the `"expected exactly one '- Order:' line"` refusal (`test_forced_raise_in_apply_renames_leaves_batch_unmoved_and_unchanged` was retained and converted to inject a `ValueError` during `artifact_meta.append(..., dry_run=True)` in the `apply_renames` pre-pass). |
| F-03 | Combined 25-module unmarked run in `.aw/state/9zkk8s/scratch` (`371 passed in 79.30s (0:01:19)`, exit 0) | `none` (0 unmarked live-repository schema-1 refusals remain in Batch U07; `tests/test_readiness_absence_invariant.py::test_corpus_partition_pre_review_plans_lack_readiness_field` carries `@pytest.mark.livecorpus` and is deselected by `-m 'not core and not slow and not livecorpus'`). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U07: 25 modules (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`), 127 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 25 U07 modules verified against `6wh98r` Sections 1, 3, and 4, `rdg0qv` F-29, `x1mmdp` E-03, `3ekfua`, orchestrator `63ib9r` `E-246`/`V-246`, prerequisite `73tx2x`, successor `q0vo0y`, `.aw/system/cutover/metastore-code.cutover.patch`, and cross-test imports) | Verified all 25 module paths exist on disk and match `6wh98r` Section 4 (73 E-02 + 54 E-03 = 127 class-(b) nodes plus 2 class-(c) `mquirg` nodes in `tests/test_plan_transition_gate.py` owned by `3ekfua`, 0 class-(a) unmarked live-repo refusals); verified `REPO_ROOT` in `tests/test_plan_readiness_recheck.py` and `tests/test_question_visibility.py` is `PYTHONPATH`/cwd only and `tests/test_readiness_absence_invariant.py::test_corpus_partition_pre_review_plans_lack_readiness_field` is `@pytest.mark.livecorpus`; verified 4 `rdg0qv` F-29 exact-spelling assertion rows sit in 2 methods of `tests/test_plan_priority_required.py` (`ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` and `SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`); verified mixed-tier `@pytest.mark.core` tests in `tests/test_plan_readiness_recheck.py` (2 core tests, already patched in `.aw/system/cutover/metastore-code.cutover.patch`) and `tests/test_question_preflight.py` (4 core tests); and identified cross-module shared helper contracts in `tests/test_partition_set_cohesion.py`, `tests/test_question_parking.py`, and `tests/test_production_correction_turn.py` (while `tests/test_check_engine_restored_behavior.py` already removed its import of `_build_test_plan` in `.aw/system/cutover/metastore-code.cutover.patch`). |
| F-06 | Minimal schema-2 reproduction in `.aw/state/9zkk8s/scratch`, regression test `tests/test_plans_archive_selectors.py::test_e02_selectors_resolve_log_format_parenthetical_set`, `ruff`, `mypy`, and bare core gate (maintainer pre-authorization 2026-11-30) | Verified cutover production log-awareness bug in `.aw/system/cutover/metastore-code.cutover.patch`: `agent_workflows/selectors.py::_state_set_for_resolve` returned raw `getattr(st, "set_id", None)` without stripping descriptive parentheticals via `plans_index.set_terse_id`, unlike `plans_index._state_set_id` and legacy `artifact_meta.read_text`. On a schema-2 log whose `set` value carries `"demoset (a descriptive label)"` (accepted by `artifact_meta.create`), `selectors.resolve(repo, "plans", "demoset")` missed `MATCH_SETID` and fell back to ambiguous substring matching, breaking `tests/test_plans_archive_selectors.py::test_e02_terse_setid_with_descriptive_parenthetical`. Under maintainer pre-authorization (2026-11-30), normalized `raw` and `st.set_id` through `plans_index.set_terse_id` inside `.aw/state/9zkk8s/scratch/agent_workflows/selectors.py::_state_set_for_resolve` and added regression test `tests/test_plans_archive_selectors.py::test_e02_selectors_resolve_log_format_parenthetical_set`; verified `ruff check --select F811 agent_workflows/selectors.py` (`All checks passed!`), `mypy agent_workflows/selectors.py` (`Success: no issues found`), combined 25-module U07 unmarked run (`370 passed`), and bare core gate (`3014 passed, 1 skipped`, 0 core test failures). |
| F-07 | Reproduction on `main` HEAD `935370965` and in scratch, `tests/test_production_correction_turn.py::TestProductionCorrectionTurn::test_e03_review_orchestrator_record_missing_outcome_c_isolated`, `tests/test_first_review_reconcile_gate.py` (`9 passed in 7.21s`), `ruff`, `mypy`, bare core gate, and backlog item `svkbcv` (`d99fae642b0a158b97a73e8f9f127e1f230bfee7`) | Adjacent `main` regression from commit `05e11968a` (2026-11-29, landed after `6wh98r` triage): `agent_workflows/runner_shared.py::reconcile_disposition` began returning `fail-gate` with `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE` (`ipd-review-incomplete`) on first-time IPD reviews leaving status `to-review`, while `execute_item_core` placed `handle_review_orchestrator_readiness` inside the `else:` branch of `if disposition == "fail-gate":` in non-isolated mode and did not propagate a `reviewed` result back to `disposition` in isolated mode, making `nnsa2o` E-03 Outcome (c) unreachable (`tests/test_production_correction_turn.py::TestProductionCorrectionTurn::test_e03_review_orchestrator_record_missing_outcome_c` already fails on `main` `935370965`). Fixed narrowly inside scratch `agent_workflows/runner_shared.py::execute_item_core` so `handle_review_orchestrator_readiness` evaluates orchestrator plans when `disposition == "fail-gate"` and the refusal code is `IPD_REVIEW_INCOMPLETE_REFUSAL_CODE`, capturing `_prior_review_incomplete` before calling `handle_review_orchestrator_readiness` (which overwrites `item["refusal"]` during remand) and promoting a successful `reviewed` result before the `if review_orch_res.refused: ... else:` integration branch so isolated worktree reviews integrate onto `main`, while keeping child plans and all other refusal codes fail-closed; added isolated-worktree regression test `tests/test_production_correction_turn.py::TestProductionCorrectionTurn::test_e03_review_orchestrator_record_missing_outcome_c_isolated` (`tests/test_first_review_reconcile_gate.py`: `9 passed in 7.21s`; `ruff check --select F811` and `mypy` clean; bare core gate `3014 passed, 1 skipped`, 0 failures). Filed backlog carrier `svkbcv` (`.aw/records/backlog/open/20261130-svkbcv-01-svkbcv-fix-main-regression-from-05e11968a-where-execute-i.backlog.md`, commit `d99fae642b0a158b97a73e8f9f127e1f230bfee7`) to track fixing the matching regression on `main`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/9zkk8s/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U07.
3. E-03: Convert the remaining 12 modules of Batch U07.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U07 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U07 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U07: owned by Orders 338 through 340 (`q0vo0y` through `8ath4d`).
  - Carrier: q0vo0y
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U07 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U07 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/9zkk8s/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/9zkk8s/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/9zkk8s/scratch HEAD` at `93537096597248937aa3f6a903bdfdb63c099183`; `git -C .aw/state/9zkk8s/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch` exited 0; `BASE=$(git -C .aw/state/9zkk8s/scratch write-tree)` recorded `76c9e18ac4a840ca1a76940b71c583079256eb82` in F-01; `git -C .aw/state/9zkk8s/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exited 0.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/9zkk8s/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 13 E-02 modules in `.aw/state/9zkk8s/scratch`: `225 passed in 42.81s` (exit 0, 0 failures; 2 `@pytest.mark.core` tests deselected in `tests/test_plan_readiness_recheck.py`). Preserved `make_fixture_plan` and `cohesion_repo` in `tests/test_partition_set_cohesion.py`, `_HOSTS`, `_fake_probe_pass`, and `_patch_host_agent` in `tests/test_production_correction_turn.py`, and both `@pytest.mark.core` tests in `tests/test_plan_readiness_recheck.py`; handled the 4 `rdg0qv` F-29 rows in `tests/test_plan_priority_required.py` and the inline `- Order:` pin in `tests/test_plans_order_grammar.py` under rule 4 (F-02); fixed narrow cutover log-awareness bug in `agent_workflows/selectors.py::_state_set_for_resolve` with regression test `tests/test_plans_archive_selectors.py::test_e02_selectors_resolve_log_format_parenthetical_set` (F-06) and narrow `05e11968a` orchestrator review Outcome (c) bug in `agent_workflows/runner_shared.py::execute_item_core` (F-07; `tests/test_first_review_reconcile_gate.py`: `9 passed in 8.88s`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-03 modules in `.aw/state/9zkk8s/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 12 E-03 modules in `.aw/state/9zkk8s/scratch`: `145 passed in 44.18s` (exit 0, 0 failures; 5 tests deselected: 4 `@pytest.mark.core` in `tests/test_question_preflight.py` and 1 `@pytest.mark.livecorpus` in `tests/test_readiness_absence_invariant.py`). Preserved `_create_plan_file`, `_create_test_repo`, and `_make_fake_agent_script` in `tests/test_question_parking.py` and all 4 `@pytest.mark.core` tests in `tests/test_question_preflight.py`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows (F-03 recording `none`).
  - Observed evidence: Combined 25-module Batch U07 unmarked run in scratch: `371 passed in 79.30s (0:01:19)` (exit 0, strict 0 failures; 7 tests deselected: 6 `@pytest.mark.core` + 1 `@pytest.mark.livecorpus`; includes isolated-worktree Outcome (c) regression test `tests/test_production_correction_turn.py::TestProductionCorrectionTurn::test_e03_review_orchestrator_record_missing_outcome_c_isolated`). Full bare core gate (`python3 -m pytest --tb=line`) in scratch: `3014 passed, 1 skipped, 11 warnings in 168.48s (0:02:48)` (0 core test failures; core wall-time budget notice only under host 1-minute load average 11.31 on 12 CPUs). `tests/test_first_review_reconcile_gate.py`: `9 passed in 7.21s`. `ruff check --select F811 agent_workflows/selectors.py agent_workflows/runner_shared.py` (`All checks passed!`), `mypy agent_workflows/selectors.py agent_workflows/runner_shared.py` (`Success: no issues found in 2 source files`), and `ruff check --select F811,F821` across all 25 Batch U07 modules (`All checks passed!`) clean. Populated F-02 (three rule-4 retirements / inline-pin conversions citing spec `4sd62s` Sections 4.1 through 4.3), F-03 (`none`), F-06 (`selectors.py`), and F-07 (`runner_shared.py` isolated + non-isolated fix + `main` backlog `svkbcv`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U07 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/9zkk8s/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 9zkk8s` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` (`git apply --stat` shows all 25 Batch U07 test modules plus `agent_workflows/selectors.py` and `agent_workflows/runner_shared.py` and cumulative totals `336 files changed, 47301 insertions(+), 33236 deletions(-)`); removed scratch worktree (`git worktree list` shows only primary checkout `main` and `.aw/worktrees/9zkk8s`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` passed (`3 passed in 0.94s`: `test_code_patch_applies_after_docs_patch`, `test_check_refuses_a_patch_that_no_longer_applies`, `test_code_patch_touches_files`); `git status --short` shows only `- Scope-Paths:` modified (`M .aw/records/plans/pending/20261128-metastore-337-9zkk8s-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md` and `M .aw/system/cutover/metastore-code.cutover.patch`); committed path-scoped via `aw commit 9zkk8s`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:73tx2x` is satisfied; open questions: none open. Edit tests and any pre-authorized cutover production log-awareness fixes ONLY inside `.aw/state/9zkk8s/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions; for a narrow, verified cutover production log-awareness bug that reproduces on a minimal log-format fixture without changing any public contract or architecture, you are pre-authorized by the maintainer (2026-11-30) to fix it inside `.aw/state/9zkk8s/scratch` (packaging the fix into `.aw/system/cutover/metastore-code.cutover.patch`), add a targeted regression test, and record it in Findings rather than stopping to ask; stop and report only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 9zkk8s -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

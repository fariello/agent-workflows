---
id: 90qik-bah81
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/90qik-bah81.jsonl; use `aw show 90qik-bah81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Rebalance remaining slow core suites and verify wall-time headroom gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Rebalance `pytest.mark.core` selection across the six remaining slowest core-tier test files (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) without deleting any test, then verify on combined HEAD that every thorough-covered `agent_workflows/` module keeps non-zero core coverage, every declared `aw` command-line interface (CLI) leaf stays driven, and bare `python3 -m pytest` finishes under a 25.0s warm median (leaving at least 5.0s headroom below `conftest.py`'s 30.00s budget). This Implementation Plan Document (IPD) is Order 02 of plan Set `core-tier` (orchestrated by `15tat-kum15`) and executes after Order 01 (`31pup-tad57`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Rebalance the six remaining slowest core test suites

- [ ] E-01 Capture the pre-edit whole-suite baseline collected test count via `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` and the pre-edit per-file collected counts for `tests/test_skill_prune_ownership.py` (8 at authoring) and `tests/test_tmp_inode_cleanup.py` (4 at authoring), then rebalance both suites (measured at 4.52s and 2.91s worker-seconds at authoring). In `tests/test_skill_prune_ownership.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast behavioral invariants (`SkillPruneOwnershipTests.test_case2_user_skill_survives_dry_run` and `SkillPruneOwnershipTests.test_case3_recorded_stale_framework_skill_is_pruned`), keeping the remaining six multi-install git, non-git, and idempotence tests in the thorough tier. In `tests/test_tmp_inode_cleanup.py`, retain `@pytest.mark.core` on `test_run_full_suite_contains_tmpdir_across_confirming_rerun` and `test_process_tempdir_registry_cleans_and_resets_templates`, and remove `@pytest.mark.core` from the two heavy subprocess/nested-pytest tests (`test_repaired_modules_leave_zero_entries_in_isolated_tmpdir` and `test_run_full_suite_contains_tmpdir_across_branches_and_abnormal_exit`) so they run in the thorough tier. Delete zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_skill_prune_ownership.py tests/test_tmp_inode_cleanup.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 12 combined at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_skill_prune_ownership.py tests/test_tmp_inode_cleanup.py` passes the 4 selected core invariants with combined test call durations under 1.8s (deselecting the remaining thorough tests).
  - Execution state: pending

- [ ] E-02 Re-derive the pre-edit collected test counts and rebalance `tests/test_rejected_review_recovery.py` (9 tests, measured at 2.75s worker-seconds at authoring) and `tests/test_retired_plan_orphan_checks.py` (10 tests, measured at 2.06s worker-seconds at authoring). In `tests/test_rejected_review_recovery.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast behavioral invariants (`test_unavailable_record_is_reported_not_guessed` and `test_superseding_the_original_does_not_close_its_source`), keeping the remaining seven multi-step recovery, rollback, and orphan-detection scenarios in the thorough tier. In `tests/test_retired_plan_orphan_checks.py`, replace the raw `git init -q` call inside `_init_repo` when `with_git=True` with `tests/support.py::clone_template_git_repo(repo, with_commit=False, branch="main")`, and replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants (`test_cutover_grandfathering_and_sync_cutovers_on_install`, `test_untyped_aw_set_supersedes_inherits_release_gate`, and `test_shipped_successor_keeps_superseded_origin_clean`), keeping the remaining seven heavier multi-surface and cycle scenarios in the thorough tier. Delete zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_rejected_review_recovery.py tests/test_retired_plan_orphan_checks.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 19 combined at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_rejected_review_recovery.py tests/test_retired_plan_orphan_checks.py` passes the 5 selected core invariants with combined test call durations under 0.6s (deselecting the remaining thorough tests).
  - Execution state: pending

- [ ] E-03 Re-derive the pre-edit collected test counts and rebalance `tests/test_migrated_review_staleness.py` (6 tests, measured at 1.79s worker-seconds at authoring) and `tests/test_migrated_nogo_clearing.py` (6 tests, measured at 1.67s worker-seconds at authoring). In `tests/test_migrated_review_staleness.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast invariants (`test_review_staleness_from_texts_with_and_without_states` and `test_stale_pre_fix_cache_row_ignored_and_not_served`), keeping the four full `m0001_metadata_v2.run` git-migration scenarios in the thorough tier. In `tests/test_migrated_nogo_clearing.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast invariants (`test_migrated_reviewed_only_clears` and `test_post_migration_baseline_clears_with_replayed_state`), keeping the four heavier multi-commit scope-change and runner-clearing scenarios in the thorough tier. Delete zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_migrated_review_staleness.py tests/test_migrated_nogo_clearing.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 12 combined at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_migrated_review_staleness.py tests/test_migrated_nogo_clearing.py` passes the 4 selected core invariants with combined test call durations under 1.0s (deselecting the remaining thorough tests).
  - Execution state: pending

### Task group 2: Verify whole-Set coverage, command-leaf, and wall-time headroom gates

- [ ] E-04 Run the combined-HEAD zero-deletion, module-coverage, and command-leaf gates after `E-01` through `E-03` (with Order 01 `31pup-tad57` already integrated on HEAD): (1) run `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` and compare against the pre-edit baseline captured in `E-01` to verify total collected tests did not decrease (zero tests deleted across Set `core-tier`); (2) run `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after` confirming `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`); and (3) run `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json` confirming 0 missing declared `aw` command leaves. If any thorough-covered module under `agent_workflows/` dropped to 0% in core or any declared `aw` leaf became missing, either restore a fast (`< 0.15s`) `@pytest.mark.core` mark on an existing test or add a compact pure-unit behavioral test (`pytestmark = pytest.mark.core`, zero abstract syntax tree (AST) or source-reading assertions per `GUIDING_PRINCIPLES.md` P16) in `tests/test_core_module_coverage.py`, then re-run both gates until both pass cleanly.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests.tools.core_measure` reports `(0 covered by thorough)` (`zero_core_full_covered == 0`), `tests.tools.leaf_probe` reports 0 missing declared leaves, and total collected tests under `-m ""` equals or exceeds the pre-edit baseline captured in `E-01`.
  - Execution state: pending

- [ ] E-05 Verify whole-Set wall-time headroom, static typing, carrier discharge, and repository checks on combined HEAD: (1) record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), then run three consecutive bare `python3 -m pytest` executions (budget enforcement enabled, without `AW_CORE_BUDGET_ENFORCE=0`), confirming every run exits 0 with 0 failures and achieves a warm median wall time under 25.0s on 6 `pytest-xdist` workers when the host is unloaded (`>= 12` CPUs and 1-minute load average `<=` CPU count; if three runs on an unloaded host with 1-minute load average `<= 4.0` still exceed 25.0s warm median, inspect `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=25`, rebalance a residual heavy blanket-core file such as `tests/test_synth_grammar_and_pipeline.py` or `tests/test_review_kind_classification.py`, re-run `E-04`'s zero-deletion, `core_measure`, and `leaf_probe` gates, and justify the extra test path with `--scope-reason` at finalize); (2) update `- Carrier: 31pup-tad57` in `## Deferred / out of scope (with reason)` to `- Carrier-Evidence: <executed path of 31pup-tad57>` because prerequisite `31pup-tad57` has already reached `executed/` (preventing a discharged-carrier refusal at pre-transition); and (3) run `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta` to confirm all checks pass cleanly.
  - Depends on: E-04
  - Expected outcome: Three consecutive bare `python3 -m pytest` runs exit 0 with 0 failures and `< 25.0s` warm median wall time on an unloaded 12+ CPU host (with host CPU/load recorded), `- Carrier: 31pup-tad57` is updated to `- Carrier-Evidence:` citing `31pup-tad57`'s executed path, `aw suite` exits 0, `python3 -m mypy agent_workflows` reports 0 issues, `aw check plans` conforms with 0 errors, and `aw check meta` reports 0 metadata drift findings.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `CONTRIBUTING.md#Core-tier marker authoring` mandates per-test `@pytest.mark.core` on 1 to 3 fast behavioral invariants for heavy suites that spawn subprocesses, install full workflow trees repeatedly, or run multi-commit git migrations, rather than blanket module-level `pytestmark = pytest.mark.core`.
- Measured at authoring on a 12-CPU host (1-minute load average 5.06): bare `python3 -m pytest` ran 4,019 core tests in 32.05s (`79.40s` total `>= 0.05s` worker-seconds across 152 files). Order 01 (`31pup-tad57`) removes ~16.0 worker-seconds across five Kiro/synth suites, and this plan's six target files account for another 15.70 worker-seconds (19.8% of total `>= 0.05s` worker-seconds), including `tests/test_tmp_inode_cleanup.py::test_repaired_modules_leave_zero_entries_in_isolated_tmpdir` (1.25s worker-seconds, which spawns a nested `pytest` subprocess and is already listed in `tests/slow_allowlist.txt`).
- Combined across Orders 01 and 02, rebalancing these 11 files removes ~29.5 worker-seconds (37% of all `>= 0.05s` core worker-seconds) and eliminates all `> 1.15s` core stragglers while keeping every module and command leaf covered in core.
- `tests/tools/core_measure.py` runs `coverage run -m pytest` without overriding `AW_CORE_BUDGET_ENFORCE`, so invoke it with `AW_CORE_BUDGET_ENFORCE=0` to measure coverage cleanly under instrumentation overhead. `tests/tools/leaf_probe.py` writes `--leaf-probe-out` without creating parent directories, so run `core_measure --out .aw/state/core-tier-after` first (or create `.aw/state/core-tier-after`) before invoking `leaf_probe`.
- `tests/test_core_module_coverage.py` is declared in `scope_paths` strictly as an optional backstop for `E-04`; if `tests.tools.core_measure` and `tests.tools.leaf_probe` already pass with zero gaps, leave `tests/test_core_module_coverage.py` untouched and acknowledge it via `--scope-ack` at finalize.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance / QA | `tests/test_skill_prune_ownership.py` (4.52s worker-seconds across 8 multi-install tests) and `tests/test_tmp_inode_cleanup.py` (2.91s worker-seconds, including a 1.25s nested-`pytest` test already listed in `tests/slow_allowlist.txt`) run full integration scenarios in the bare core tier. |
| F-02 | Medium | Low | Performance / QA | `tests/test_rejected_review_recovery.py` (2.75s worker-seconds across 9 git-backed recovery tests) and `tests/test_retired_plan_orphan_checks.py` (2.06s worker-seconds across 10 multi-surface CLI check tests, with raw `git init -q` in `_init_repo`) carry blanket module-level `pytestmark = pytest.mark.core`. |
| F-03 | Medium | Low | Performance / QA | `tests/test_migrated_review_staleness.py` (1.79s) and `tests/test_migrated_nogo_clearing.py` (1.67s) carry blanket module-level `pytestmark = pytest.mark.core` across 12 tests that run full `m0001_metadata_v2.run` git-repository migrations. |
| F-04 | High | Medium | QA | Rebalancing `core` markers across 11 files in Orders 01 and 02 requires post-edit verification with `tests.tools.core_measure` and `tests.tools.leaf_probe` on combined HEAD so no first-party module drops to 0% core coverage and no declared `aw` CLI leaf loses core execution. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Rebalance test_skill_prune_ownership.py & test_tmp_inode_cleanup.py"] --> E4["E-04: Run zero-deletion, core_measure, & leaf_probe gates"]
    E2["E-02: Rebalance test_rejected_review_recovery.py & test_retired_plan_orphan_checks.py"] --> E4
    E3["E-03: Rebalance test_migrated_review_staleness.py & test_migrated_nogo_clearing.py"] --> E4
    E4 --> G{"Any 0%-core module or missing CLI leaf?"}
    G -->|Yes| Fix["Restore fast @core mark or add fast unit test in test_core_module_coverage.py"]
    Fix --> E4
    G -->|No| E5["E-05: Run 3x bare pytest (<25s median), aw suite, mypy, aw check plans, aw check meta"]
```

1. **Install-prune and tempdir-cleanup rebalancing (Remediation Risk: Low):** In `tests/test_skill_prune_ownership.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on `SkillPruneOwnershipTests.test_case2_user_skill_survives_dry_run` and `SkillPruneOwnershipTests.test_case3_recorded_stale_framework_skill_is_pruned`. In `tests/test_tmp_inode_cleanup.py`, keep `@pytest.mark.core` on `test_run_full_suite_contains_tmpdir_across_confirming_rerun` and `test_process_tempdir_registry_cleans_and_resets_templates`, and move `test_repaired_modules_leave_zero_entries_in_isolated_tmpdir` and `test_run_full_suite_contains_tmpdir_across_branches_and_abnormal_exit` to the thorough tier.
2. **Recovery and orphan-check rebalancing (Remediation Risk: Low):** In `tests/test_rejected_review_recovery.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on `test_unavailable_record_is_reported_not_guessed` and `test_superseding_the_original_does_not_close_its_source`. In `tests/test_retired_plan_orphan_checks.py`, switch `_init_repo`'s `with_git=True` branch to `tests/support.py::clone_template_git_repo(repo, with_commit=False, branch="main")`, remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_cutover_grandfathering_and_sync_cutovers_on_install`, `test_untyped_aw_set_supersedes_inherits_release_gate`, and `test_shipped_successor_keeps_superseded_origin_clean`.
3. **Migrated-baseline rebalancing (Remediation Risk: Low):** In `tests/test_migrated_review_staleness.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on `test_review_staleness_from_texts_with_and_without_states` and `test_stale_pre_fix_cache_row_ignored_and_not_served`. In `tests/test_migrated_nogo_clearing.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on `test_migrated_reviewed_only_clears` and `test_post_migration_baseline_clears_with_replayed_state`.
4. **Coverage and command-leaf gate closure (Remediation Risk: Medium):** Run `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after` and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json`; close any module or leaf gap using a fast `< 0.15s` `@pytest.mark.core` mark or a compact pure-unit behavioral test in `tests/test_core_module_coverage.py`.
5. **Whole-Set headroom, carrier discharge, and hygiene verification (Remediation Risk: Low):** Record host CPU count and 1-minute load average, verify 3 consecutive bare `python3 -m pytest` runs exit 0 under 25.0s warm median on 6 workers on an unloaded 12+ CPU host, update `- Carrier: 31pup-tad57` to `- Carrier-Evidence: <executed path of 31pup-tad57>` before finalize, and verify `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta`. If 3 consecutive runs on an unloaded host (`1-minute load average <= 4.0`) still exceed 25.0s warm median, inspect `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=25`, rebalance any residual heavy blanket-core file (such as `tests/test_synth_grammar_and_pipeline.py` or `tests/test_review_kind_classification.py`), re-run `E-04`'s zero-deletion, `core_measure`, and `leaf_probe` gates, and justify the extra test path via `--scope-reason` at finalize.

## Deferred / out of scope (with reason)

- Optimizing and rebalancing `tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py`: owned by prerequisite Order 01 (`31pup-tad57`).
  - Carrier: 31pup-tad57
  - Carrier-Evidence: .aw/records/plans/executed/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md
- Modifying `tests/test_core_smoke.py` or `tests/test_core_tier_selection.py`: both files are small, deliberate core-tier contracts (`22bek-doq45` E-04 and core budget selection guards) that must remain in the core tier.
  - Carrier-Declined: `tests/test_core_smoke.py` and `tests/test_core_tier_selection.py` are required core-tier smoke and selection-guard contracts from executed plan 22bek-doq45.

## Scope check

- Over-scope: none. Declared `scope_paths` are strictly the six rebalanced test files plus `tests/test_core_module_coverage.py` (optional coverage-gap backstop; acknowledge with `--scope-ack` if untouched). No production files under `agent_workflows/` are modified and zero tests are deleted.
- Under-scope: none. Together with prerequisite Order 01 (`31pup-tad57`), this plan covers the top 11 non-smoke slow core files (~34.24s of 79.40s `>= 0.05s` worker-seconds) and executes every coverage, command-leaf, and wall-time gate required by `CONTRIBUTING.md#Core-tier marker authoring` and backlog `15gez-jaw54`.

## Required tests / validation

- Per-file full (`-o addopts=""`) and core-only (`-o addopts="" -m core --durations=0`) runs across all six modified test files confirming 0 failures, re-derived zero-deletion parity (`post_edit_count >= pre_edit_count`), and targeted combined core test call durations (`< 1.8s`, `< 0.6s`, `< 1.0s`), recording total pytest wall time as context.
- Pre-edit and post-edit `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` confirming total collected test count is unchanged or increased (`post_edit_count >= pre_edit_count`, zero deleted tests across Set `core-tier`).
- `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after` confirming `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`).
- `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json` confirming 0 missing declared `aw` command leaves.
- Host CPU/load plus 3 consecutive bare `python3 -m pytest` runs (budget enforcement enabled) exiting 0 with 0 failures and warm median wall time `< 25.0s` on 6 workers.
- `aw suite`, `python3 -m mypy agent_workflows`, `aw check plans`, and `aw check meta` exiting cleanly.

## Spec / documentation sync

N/A: aligns existing test files with `CONTRIBUTING.md#Core-tier marker authoring` and restores headroom below `conftest.py`'s existing 30.00s budget without changing any documented policy, threshold, or CLI surface.

## Open questions

No open questions. Backlog item `15gez-jaw54`, `CONTRIBUTING.md#Core-tier marker authoring`, `conftest.py::pytest_sessionfinish`, and executed Set `corebudget` (`71dum-mag86`, `69xih-roh83`) establish all coverage, leaf, and wall-time headroom gates.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the re-derived pre-edit collected test counts (8 and 4 at authoring) plus the pre-edit whole-suite `--collect-only` baseline count, and actual outputs of `python3 -m pytest -o addopts="" tests/test_skill_prune_ownership.py tests/test_tmp_inode_cleanup.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_skill_prune_ownership.py tests/test_tmp_inode_cleanup.py` (showing the 4 selected core invariants pass with combined test call durations `< 1.8s` and the remaining thorough tests deselected, with total pytest wall time recorded as context).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste the re-derived pre-edit collected test counts (9 and 10 at authoring), actual outputs of `python3 -m pytest -o addopts="" tests/test_rejected_review_recovery.py tests/test_retired_plan_orphan_checks.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_rejected_review_recovery.py tests/test_retired_plan_orphan_checks.py` (showing the 5 selected core invariants pass with combined test call durations `< 0.6s` and the remaining thorough tests deselected, with total pytest wall time recorded as context), plus `git diff -- tests/test_retired_plan_orphan_checks.py` confirming `tests/test_retired_plan_orphan_checks.py::_init_repo` uses `clone_template_git_repo(repo, with_commit=False, branch="main")`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste the re-derived pre-edit collected test counts (6 and 6 at authoring) and actual outputs of `python3 -m pytest -o addopts="" tests/test_migrated_review_staleness.py tests/test_migrated_nogo_clearing.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_migrated_review_staleness.py tests/test_migrated_nogo_clearing.py` (showing the 4 selected core invariants pass with combined test call durations `< 1.0s` and the remaining thorough tests deselected, with total pytest wall time recorded as context).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs of (1) post-edit `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` compared against the pre-edit baseline captured in `E-01` confirming `post_edit_count >= pre_edit_count` (zero deleted tests), (2) `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/core-tier-after` (`tests/tools/core_measure.py::format_table` summary lines) confirming `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`) with any added unit test in `tests/test_core_module_coverage.py` passing, and (3) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/core-tier-after/leaves-after.json` (`tests/tools/leaf_probe.py::pytest_terminal_summary`) confirming 0 missing declared `aw` command leaves.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of (1) `python3 -c "import os; print(os.cpu_count(), os.getloadavg())"` alongside 3 consecutive bare `python3 -m pytest` runs (without `AW_CORE_BUDGET_ENFORCE=0`, exercising `conftest.py::pytest_sessionfinish`'s 30.00s budget gate) each exiting 0 with 0 failures and warm median `< 25.0s` on 6 workers on an unloaded 12+ CPU host (if any residual heavy blanket-core file was rebalanced under the contingency, also paste the re-run `E-04` gate outputs), (2) confirmation that `- Carrier: 31pup-tad57` in `## Deferred / out of scope (with reason)` was updated to `- Carrier-Evidence: <executed path of 31pup-tad57>`, (3) `aw suite` exit 0 summary (`agent_workflows/suite_cache.py::run_full_suite`), (4) `python3 -m mypy agent_workflows` reporting 0 issues, (5) `aw check plans` conforming with 0 errors (`agent_workflows/check_engine.py`), and (6) `aw check meta` reporting 0 metadata drift findings (`agent_workflows/artifact_meta.py`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 90qik-bah81 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, `tests/test_migrated_nogo_clearing.py`, and `tests/test_core_module_coverage.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path (including `tests/test_core_module_coverage.py` if no coverage gap arises) with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 90qik-bah81 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 90qik-bah81 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

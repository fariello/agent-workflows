---
id: 88kaq-zur69
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/88kaq-zur69.jsonl; use `aw show 88kaq-zur69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize oc-runipd, suite-cache, runagy-shim, and runfresh end-to-end suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce remaining non-boundary subprocess, nested-pytest, and fixture-staging overhead across `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` while strictly preserving operating system (OS) signal, stall-watchdog, `os.execv` restart, import-pinning, and xdist worker-bound boundary tests, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_oc_runipd.py` and `tests/test_suite_cache.py`

- [x] E-01 Optimize `tests/test_oc_runipd.py` across non-pinning, non-watchdog test classes (`AllSelectorAndFullAutoTests`, `ReviewPlanRoutingTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `SelfFinalizeWiringTests`, and `DriverTests`):
  1. Add `setUp` to each class (calling `super().setUp()` in `TestDeferredReattemptBacklogCloseCoordinatorWorktree` so `tests/test_oc_runipd.py::FailClosedIntegrationGuardTests.setUp`'s `tests/support.py::declare_execution_role` call is preserved, and calling `tests/support.py::declare_execution_role` in any of the other classes that drives coordinator lifecycle verbs under `inproc_pinned_cli`).
  2. In each class's `setUp`, enter `tests/support.py::inproc_pinned_cli` (proposed) and patch `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))` where baseline execution is not under test, unwinding all context managers and patches via `addCleanup` (for Python 3.9 compatibility; `TestCase.enterContext` requires Python 3.11+).
  3. Cache the repeated base repository in `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree._setup_backlog_and_two_carriers` once per worker on `tests/support.py::clone_template_git_repo`, registering its temporary directory via `tests/support.py::register_process_tempdir` and ignoring transient git lock files (`maintenance.lock`, `gc.pid`, `auto-gc.pid`) on copy (`DriverTests`, `ReviewPlanRoutingTests`, `AllSelectorAndFullAutoTests`, and `SelfFinalizeWiringTests` already reuse `_clone_base_driver_repo` and `_init_repo_with_conforming_plan`).
  4. Do not enable `tests/support.py::inproc_pinned_cli` (proposed) on `StallWatchdogTests`, `WorktreeIsolationTests`, or any test asserting real subprocess `PYTHONPATH` / tool-identity pinning or real OS process reaping.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero existing tests removed, all watchdog and worktree-isolation boundaries intact, and measurable wall-clock reduction relative to the pre-edit baseline (55.23s at authoring, re-derived at execution time).
  - Execution state: performed

- [x] E-02 Optimize `tests/test_suite_cache.py`:
  1. Add `-p no:randomly -p no:cacheprovider` to `_SUITE_FIXTURE_BASE_TEMPLATE`'s `pytest.ini` so dummy 1-test fixture runs skip unnecessary plugin setup.
  2. In `tests/test_suite_cache.py::test_runner_seams_cache_hit_miss_and_failure_rerun`, pass `list(fast_suite_argv)` (`-n 0`) to `agent_workflows/runner_shared.py::start_suite_baseline` (matching Seam 1 and Seam 3) instead of `orig_suite_argv`.
  3. On the four pure cache-lifecycle tests that do not assert xdist worker count (`test_pass_stored_and_served`, `test_flaky_failure_not_stored`, `test_reproducible_failure_stored_and_not_served_to_seam`, and `test_collection_error_and_corrupt_or_expired_records`), patch `agent_workflows/suite_cache.py::SUITE_CHECK_ARGV` to `(sys.executable, "-m", "pytest", "-n", "0")` (using `monkeypatch.setattr` or a scoped helper; do not pass `"-n", "0"` as CLI arguments to `_run_aw_suite`, because `aw suite` has no `-n` option and `agent_workflows/suite_cache.py::check_narrowed_selection` refuses bare positional tokens). This keeps real `aw suite` command-line interface (CLI) parsing, real `pytest` subprocess execution, real `build_suite_child_env`, and identical `suite_key` digests while overriding xdist worker spawning.
  4. Leave `test_worker_bound_from_aw_suite_slots`, `test_suite_cli_slots_flag_respects_existing_env`, `test_suite_key_stability_sensitivity_and_zero_side_effects`, and `test_narrowed_selection_refused` completely unchanged.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_suite_cache.py` pass with 0 failures, zero existing tests removed, real `pytest` cache execution and worker-bound tests preserved, and measurable wall-clock reduction relative to the pre-edit baseline (34.73s at authoring, re-derived at execution time).
  - Execution state: performed

### Task group 2: Optimize `tests/test_ipdrunner_runagy_shim.py` and `tests/test_runfresh_end_to_end.py`

- [x] E-03 Optimize `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests`:
  1. Replace per-test `git init`, `git config`, `RecordBuilder`, and `git commit` in `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests._create_mock_repo` with a per-worker cached committed base template built on `tests/support.py::clone_template_git_repo`, registered with `tests/support.py::register_process_tempdir` and filtering transient git lock files (`maintenance.lock`, `gc.pid`, `auto-gc.pid`) on copy.
  2. Drive the six non-subprocess-boundary lifecycle tests (`test_prepare_only_mode`, `test_explicit_run_id`, `test_runagy_no_verify_skips_turn2`, `test_verification_blocked_sets_status_fail_verify`, `test_runagy_status_and_report_commands`, and `test_runagy_two_turn_execution_with_clean_verification`) in-process through `driver.main(argv)` (still exercising the `tools/ipdrunner/runagy.py` re-export shim directly) via a helper that captures `stdout` and `stderr`, normalizes `SystemExit` to an integer return code, pins `AW_NO_DRIVER_RESTART="1"` and `PYTHONPATH=str(REPO_ROOT)` in `os.environ` (restored on exit), declares coordinator role via `tests/support.py::declare_execution_role`, enters `tests/support.py::inproc_pinned_cli` (proposed), patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`, and patches `agent_workflows/runners/agy.py::run_suite_check` (the module attribute resolved by `execute_item_core` and `run_queue_core`) to return a passing `agent_workflows/runner_shared.py::SuiteCheckResult`.
  3. Preserve real subprocess execution of `tools/ipdrunner/runagy.py` for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery`, passing an isolated per-test `AW_SUITE_LOCK_DIR`, `PYTHONPATH=str(REPO_ROOT)`, and coordinator environment (`AW_EXECUTION_ROLE` popped) so they never contend with ambient suite slots or ambient worker-role markers.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ipdrunner_runagy_shim.py` pass with 0 failures, zero existing tests removed, shim CLI boundary and stall-timeout recovery still proved via real subprocesses, and measurable wall-clock reduction relative to the pre-edit baseline (27.09s at authoring, re-derived at execution time).
  - Execution state: performed

- [x] E-04 Optimize fixture staging in `tests/test_runfresh_end_to_end.py` without weakening any subprocess, `os.execv` restart, or import-pinning assertion (do not enable `tests/support.py::inproc_pinned_cli` (proposed) in this file):
  1. In `tests/test_runfresh_end_to_end.py::make_runfresh_fixture`, replace `git add -A` (which rescans all roughly 245 `agent_workflows/` files copied from `_RUNFRESH_BASE_TEMPLATE`) with explicit staging of only the newly created paths (`.aw/`, `fake_agent`, and `agent_workflows/runner_shared.py` when `mutate_restart_decision` is active).
  2. In `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT`, narrow `git add -A` to the mutated paths (`agent_workflows/ipd_schema.py` and `.aw/records/`) so the child turn does not rescan all ~245 Python files either.
  3. Keep `tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests._drive_host_run`'s existing `--no-validate` flag unchanged (both `oc` and `agy` already skip turn-2 verification under `--no-validate`, matching `_get_prepare_only_options`; `oc` does not accept `--no-verify`). Keep all `RunfreshEndToEndTests` running as real subprocesses with real `os.execv` restart and real `AW_NO_DRIVER_RESTART=1` control verification.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runfresh_end_to_end.py` pass with 0 failures, zero existing tests removed, 100% real-subprocess `os.execv` restart and import-pinning coverage preserved, and before-and-after timings recorded honestly.
  - Execution state: performed

### Task group 3: Commit, verify timings, and run post-commit mutation probes

- [x] E-05 Commit the `E-01` through `E-04` edits across the four declared test files via `aw commit 88kaq-zur69 -- tests/test_oc_runipd.py tests/test_suite_cache.py tests/test_ipdrunner_runagy_shim.py tests/test_runfresh_end_to_end.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`), run `python3 -m mypy agent_workflows` and before-and-after `python3 -m pytest -m ""` timings, and run the four post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four suites pass with 0 failures and recorded before-and-after timing deltas, and all four post-commit `tools/mutation_probe.py` runs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Measuring durations under `pytest -m ""` identified the dominant slow cases: `tests/test_suite_cache.py::test_runner_seams_cache_hit_miss_and_failure_rerun` (10.31s), `test_reproducible_failure_stored_and_not_served_to_seam` (5.81s), `test_collection_error_and_corrupt_or_expired_records` (5.47s), `test_pass_stored_and_served` (4.25s); `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests` (8 lifecycle tests totaling 27.09s, led by `test_runagy_no_verify_skips_turn2` at 7.68s and `test_stall_timeout_and_resume_recovery` at 5.91s); `tests/test_oc_runipd.py` (`AllSelectorAndFullAutoTests` at 4.85s, `TestDeferredReattemptBacklogCloseCoordinatorWorktree` at 2.32s to 3.63s each, `ReviewPlanRoutingTests` at 3.29s, `SelfFinalizeWiringTests` at 2.42s to 2.49s); and `tests/test_runfresh_end_to_end.py` (6 tests totaling 54.29s, where `make_runfresh_fixture` spends roughly 0.39s per test in `git add -A` over ~245 Python files).
- `agent_workflows/suite_cache.py::suite_key` strips `-n` and `--numprocesses` tokens from `argv` (covered by `tests/test_suite_cache.py::test_suite_key_stability_sensitivity_and_zero_side_effects`), while `aw suite` reads `agent_workflows/suite_cache.py::SUITE_CHECK_ARGV` and does not accept `-n` as a CLI flag (`agent_workflows/suite_cache.py::check_narrowed_selection` refuses bare positional tokens such as `"0"`). Patching `SUITE_CHECK_ARGV` to `(sys.executable, "-m", "pytest", "-n", "0")` therefore overrides `PYTEST_ADDOPTS` (`-n 2` floor from `resolve_suite_workers`) without altering cache keys or CLI refusal checks.
- `tools/ipdrunner/runagy.py` is a thin re-export shim over `agent_workflows/runners/agy.py` exposing `driver.main(argv)` directly; inside `agent_workflows/runners/agy.py`, `execute_item_core` and `run_queue_core` resolve `run_suite_check` off `agent_workflows.runners.agy` while `start_suite_baseline` is resolved on `agent_workflows.runner_shared`.
- Order 02 (`48nes-neh55`) introduces `tests/support.py::inproc_pinned_cli` (proposed); this plan depends on `executed:48nes-neh55` so the seam exists on `HEAD`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_oc_runipd.py` (55.23s) still spawns cold pinned Python subprocesses (`driver_begin`, `driver_finalize`, backlog/spec setters), background `start_suite_baseline` worktrees, and uncached backlog+carrier fixture commits in `TestDeferredReattemptBacklogCloseCoordinatorWorktree` inside test classes that do not test import pinning or baseline execution. |
| F-02 | High | Low | Performance | `tests/test_suite_cache.py` (34.73s) spawns xdist worker subprocesses (`-n 2` floor from `resolve_suite_workers`) and loads `randomly` and `cacheprovider` plugins to execute a 1-test dummy fixture inside cache-lifecycle tests, and passes `orig_suite_argv` instead of `fast_suite_argv` to Seam 2. |
| F-03 | High | Low | Performance | `tests/test_ipdrunner_runagy_shim.py` (27.09s) runs per-test `git init`/`git commit` and spawns full `runagy.py` + `pytest` subprocesses across all 8 lifecycle tests instead of keeping real subprocesses on the CLI/stall boundary tests and driving the other 6 through `driver.main` with cached templates. |
| F-04 | Low | Low | Performance | `tests/test_runfresh_end_to_end.py` (54.29s) is predominantly irreducible real-subprocess `os.execv` restart testing, but `make_runfresh_fixture` and `_FAKE_HOST_SCRIPT` unnecessarily run `git add -A` across all ~245 copied `agent_workflows/` files on every test. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Enable inproc_pinned_cli, baseline patch, and template caching in test_oc_runipd.py"] --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E2["E-02: Trim dummy-fixture plugin and xdist worker overhead in test_suite_cache.py"] --> E5
    E3["E-03: Cache base repo and drive 6 shim lifecycle tests via driver.main in test_ipdrunner_runagy_shim.py"] --> E5
    E4["E-04: Narrow git add staging in test_runfresh_end_to_end.py while keeping real os.execv subprocesses"] --> E5
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Add `setUp` (preserving `super().setUp()` and `declare_execution_role`, unwound with `addCleanup`) to enter `tests/support.py::inproc_pinned_cli` (proposed) and patch `agent_workflows/runner_shared.py::start_suite_baseline` on the five non-watchdog, non-pinning test classes; cache `TestDeferredReattemptBacklogCloseCoordinatorWorktree._setup_backlog_and_two_carriers` per worker on `clone_template_git_repo` with `register_process_tempdir`.
2. **`tests/test_suite_cache.py` (Remediation Risk: Low):** Add `-p no:randomly -p no:cacheprovider` to `_SUITE_FIXTURE_BASE_TEMPLATE`'s `pytest.ini`, pass `list(fast_suite_argv)` to Seam 2, and patch `agent_workflows/suite_cache.py::SUITE_CHECK_ARGV` to `(sys.executable, "-m", "pytest", "-n", "0")` inside the four pure cache-lifecycle tests while keeping worker-bound, slots-flag, key-stability, and refusal tests untouched.
3. **`tests/test_ipdrunner_runagy_shim.py` (Remediation Risk: Low):** Cache `_create_mock_repo` per worker on `clone_template_git_repo` (with `register_process_tempdir`) and drive six non-boundary lifecycle tests via `driver.main(argv)` in-process with captured I/O, `AW_NO_DRIVER_RESTART="1"`, `declare_execution_role`, `tests/support.py::inproc_pinned_cli` (proposed), patched `agent_workflows/runner_shared.py::start_suite_baseline`, and patched `agent_workflows/runners/agy.py::run_suite_check`, retaining real subprocess execution (with isolated `AW_SUITE_LOCK_DIR`) for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery`.
4. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Stage only newly written paths in `make_runfresh_fixture` and `_FAKE_HOST_SCRIPT` (instead of `git add -A`), retain `_drive_host_run`'s existing `--no-validate` flag, and preserve 100% real subprocess `os.execv` execution.
5. **Commit, timing, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run all four post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/support.py::inproc_pinned_cli` (proposed) implementation: owned by prerequisite Set `testeff3` Order 02 (`48nes-neh55`).
  - Carrier: 48nes-neh55
  - Carrier-Evidence: .aw/records/plans/executed/20261221-testeff3-02-48nes-neh55-add-opt-in-inproc-pinned-cli-seam-and-optimize-fix-it-merge.ipd.md
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 4 target test files (`tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py`) and zero production files.
- Under-scope: none. Covers backlog `38fax-dub38` items #2, #3, #4, and #11 with post-commit `tools/mutation_probe.py` proof on every file.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal test setups only; no production CLI behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38`, Order 02 (`48nes-neh55`), and executed Set `testeff2` (`88sug-qox37`) establish all boundary-preservation and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved `StallWatchdogTests` and `WorktreeIsolationTests` real subprocess/suite boundaries and `TestDeferredReattemptBacklogCloseCoordinatorWorktree` coordinator-role and hook-rejection behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
    BEFORE (`03f12d3c0`):
    ```text
    $ python3 -m pytest -m "" tests/test_oc_runipd.py
    ........................................................................ [ 40%]
    ........................................................................ [ 80%]
    ....................................                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    180 passed in 16.79s
    ```
    AFTER (`a2569522d`):
    ```text
    $ python3 -m pytest -m "" tests/test_oc_runipd.py
    ........................................................................ [ 40%]
    ........................................................................ [ 80%]
    ....................................                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    180 passed in 13.11s
    ```
    Wall time reduced from 16.79s to 13.11s (-21.9%); 180 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests); `StallWatchdogTests` and `WorktreeIsolationTests` remain untouched without `inproc_pinned_cli`, and `TestDeferredReattemptBacklogCloseCoordinatorWorktree` preserves `super().setUp()` coordinator-role setup and hook-rejection tests.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_suite_cache.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved real `pytest` cache-lifecycle, Seam 1-3, worker-bound, slots-flag, key-stability, and narrowed-selection-refusal behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
    BEFORE (`03f12d3c0`):
    ```text
    $ python3 -m pytest -m "" tests/test_suite_cache.py
    ....................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 13.82s
    ```
    AFTER (`a2569522d`):
    ```text
    $ python3 -m pytest -m "" tests/test_suite_cache.py
    ....................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 9.54s
    ```
    Wall time reduced from 13.82s to 9.54s (-31.0%); 20 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests). Note (Decision `D-01`): `test_runner_seams_cache_hit_miss_and_failure_rerun` retains 3-token `orig_suite_argv` on `runner_shared.start_suite_baseline` because `agent_workflows/runner_shared.py::start_suite_baseline` only rewrites the exact 3-token `[executable, "-m", "pytest"]` form to `aw suite --agent --no-serve-failures` (passing 5-token `list(fast_suite_argv)` bypasses `suite_cache` and fails `assert baseline.cached is True`); `_SUITE_FIXTURE_BASE_TEMPLATE`'s `-p no:randomly -p no:cacheprovider` and the four `-n 0` `SUITE_CHECK_ARGV` cache-lifecycle patches still deliver the -31.0% speedup while preserving all Seam 1-3, worker-bound, slots-flag, key-stability, and narrowed-selection-refusal behaviors.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved real subprocess execution for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery` plus all in-process `driver.main` lifecycle behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
    BEFORE (`03f12d3c0`):
    ```text
    $ python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py
    ..........................                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    26 passed in 11.34s
    ```
    AFTER (`a2569522d`):
    ```text
    $ python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py
    ..........................                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    26 passed in 8.89s
    ```
    Wall time reduced from 11.34s to 8.89s (-21.6%; 7.75s in pre-commit check); 26 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests); `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery` retain real subprocess execution with isolated `AW_SUITE_LOCK_DIR`, `PYTHONPATH`, and coordinator env while the six other lifecycle tests drive `driver.main(argv)` in-process through `tools/ipdrunner/runagy.py`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py` pass counts and wall-clock timings (re-derived at execution time) confirming 0 failures, zero existing tests removed (collected count after >= before), preserved real-subprocess `os.execv` restart, `AW_NO_DRIVER_RESTART=1` control, and nested-call pinning behaviors across both hosts, and honest recording of the before-and-after timing delta.
  - Observed evidence:
    BEFORE (`03f12d3c0`):
    ```text
    $ python3 -m pytest -m "" tests/test_runfresh_end_to_end.py
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 20.79s
    ```
    AFTER (`a2569522d`):
    ```text
    $ python3 -m pytest -m "" tests/test_runfresh_end_to_end.py
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 21.08s
    ```
    Honest delta: 20.79s before vs. 21.08s post-commit (+0.29s / +1.4%, within run-to-run noise; 19.97s in pre-commit run), reflecting that this suite is dominated by irreducible real-subprocess `os.execv` restart and import-pinning checks across both hosts; 6 passed before and after (0 failures, 0 removed tests, 0 unlisted slow tests), with explicit path staging replacing `git add -A` in both `make_runfresh_fixture` and `_FAKE_HOST_SCRIPT` and 100% real-subprocess execution preserved.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/runners/oc.py::initialize_run` `--op return-none` against `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` `--op return-none` against `tests/test_suite_cache.py`, `agent_workflows/runners/agy.py::initialize_run` `--op return-none` against `tests/test_ipdrunner_runagy_shim.py`, and `agent_workflows/runner_shared.py::restart_decision` `--op raise` against `tests/test_runfresh_end_to_end.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    Post-`E-04` commit and type check:
    ```text
    $ git rev-parse HEAD
    a2569522d545a13d8572ad8e5d9407e6da8c8b64

    $ python3 -m mypy agent_workflows
    Success: no issues found in 262 source files
    ```
    Post-commit mutation probes (`tools/mutation_probe.py`):
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a2569522d545a13d8572ad8e5d9407e6da8c8b64", "mutant_failing": 24, "newly_failing": ["tests.test_oc_runipd.ActionLegalityTests::test_alias_refusal_and_acceptance", "tests.test_oc_runipd.AllSelectorAndFullAutoTests::test_full_auto_reviews_approves_and_executes_plan", "tests.test_oc_runipd.AllSelectorAndFullAutoTests::test_without_full_auto_stops_at_reviewed", "tests.test_oc_runipd.DriverTests::test_atomic_state_and_set_session_continuity", "tests.test_oc_runipd.EmptyReviewSweepExitsZeroTests::test_end_to_end_empty_sweep_cli", "tests.test_oc_runipd.GitPreconditionTests::test_non_git_dir_reports_clear_message", "tests.test_oc_runipd.HostReviewAliasExpansionTests::test_alias_freezes_the_same_run_state_as_the_canonical_invocation", "tests.test_oc_runipd.LaunchProfileDurableStateTests::test_report_and_status_render_the_launch_identity", "tests.test_oc_runipd.LaunchProfileDurableStateTests::test_state_records_resolved_fields_and_per_field_provenance", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_absent_store_is_a_no_op_not_a_failure", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_direct_start_without_a_profile_is_behavior_equivalent", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_resume_does_not_reload_profiles_after_the_store_changes", "tests.test_oc_runipd.LaunchProfileResolutionTests::test_unknown_wrong_runner_and_malformed_all_fail", "tests.test_oc_runipd.ReviewPlanRoutingTests::test_to_review_plans_invoke_plan_review_and_share_session", "tests.test_oc_runipd.SelectorFlagRegistrationTests::test_cli_forwarders_oc_and_agy_run_and_oc_review_freeze_filtered_queue", "tests.test_oc_runipd.SelectorResolutionTests::test_default_start_command_invocation", "tests.test_oc_runipd.StallWatchdogTests::test_stall_watchdog_does_not_trip_on_active_child", "tests.test_oc_runipd.StallWatchdogTests::test_stall_watchdog_terminates_silent_child_and_marks_interrupted", "tests.test_oc_runipd.StartupAttentionIntegrityReportTests::test_startup_attention_integrity_report", "tests.test_oc_runipd.TurnBudgetPromptTests::test_resolved_ceiling_reaches_run_state_on_both_hosts"], "newly_failing_total": 24, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_oc_runipd.py"], "target": "agent_workflows/runners/oc.py::initialize_run", "verdict": "killed", "wall_s": 327.57}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a2569522d545a13d8572ad8e5d9407e6da8c8b64", "mutant_failing": 10, "newly_failing": ["tests.test_suite_cache::test_collection_error_and_corrupt_or_expired_records", "tests.test_suite_cache::test_flaky_failure_not_stored", "tests.test_suite_cache::test_module_suite_runs_ignore_a_contended_ambient_slot_dir", "tests.test_suite_cache::test_pass_stored_and_served", "tests.test_suite_cache::test_reproducible_failure_stored_and_not_served_to_seam", "tests.test_suite_cache::test_run_full_suite_budget_control_with_failing_test", "tests.test_suite_cache::test_run_full_suite_budget_only_failure_names_budget_in_reason", "tests.test_suite_cache::test_runner_seams_cache_hit_miss_and_failure_rerun", "tests.test_suite_cache::test_suite_key_stability_sensitivity_and_zero_side_effects", "tests.test_suite_cache::test_suite_thorough_explain_differs_and_narrowed_selection_refused"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_cache.py"], "target": "agent_workflows/suite_cache.py::suite_key", "verdict": "killed", "wall_s": 56.82}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a2569522d545a13d8572ad8e5d9407e6da8c8b64", "mutant_failing": 8, "newly_failing": ["tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_default_start_subcommand_inference", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_explicit_run_id", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_prepare_only_mode", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_runagy_no_verify_skips_turn2", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_runagy_status_and_report_commands", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_runagy_two_turn_execution_with_clean_verification", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_stall_timeout_and_resume_recovery", "tests.test_ipdrunner_runagy_shim.AgyExecutionLifecycleTests::test_verification_blocked_sets_status_fail_verify"], "newly_failing_total": 8, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ipdrunner_runagy_shim.py"], "target": "agent_workflows/runners/agy.py::initialize_run", "verdict": "killed", "wall_s": 94.11}
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a2569522d545a13d8572ad8e5d9407e6da8c8b64", "mutant_failing": 4, "newly_failing": ["tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_enabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_enabled"], "newly_failing_total": 4, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runfresh_end_to_end.py"], "target": "agent_workflows/runner_shared.py::restart_decision", "verdict": "killed", "wall_s": 120.17}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88kaq-zur69 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 88kaq-zur69 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88kaq-zur69 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 88kaq-zur69
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/88kaq-zur69.jsonl; use `aw show 88kaq-zur69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize oc-runipd, suite-cache, runagy-shim, and runfresh end-to-end suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce remaining non-boundary subprocess, nested-pytest, and fixture-staging overhead across `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` while strictly preserving operating system (OS) signal, stall-watchdog, `os.execv` restart, import-pinning, and xdist worker-bound boundary tests, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_oc_runipd.py` and `tests/test_suite_cache.py`

- [ ] E-01 Optimize `tests/test_oc_runipd.py`: enter `tests/support.py::inproc_pinned_cli()` (added by Order 02 `48nes-neh55`) and patch `agent_workflows.runner_shared.start_suite_baseline` (where baseline execution is not under test) inside non-pinning, non-watchdog test classes (`AllSelectorAndFullAutoTests`, `ReviewPlanRoutingTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `SelfFinalizeWiringTests`, and `DriverTests`), and cache repetitive base fixture repositories per worker on `tests/support.py::clone_template_git_repo`. Do not enable `inproc_pinned_cli()` on `StallWatchdogTests`, `WorktreeIsolationTests`, or any test asserting real subprocess `PYTHONPATH` / tool-identity pinning or real OS process reaping.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_oc_runipd.py` pass with 0 failures, identical collected test counts, all watchdog and worktree-isolation boundaries intact, and measurable wall-clock reduction from the 55.23s baseline.
  - Execution state: pending

- [ ] E-02 Optimize `tests/test_suite_cache.py`: add `-p no:randomly -p no:cacheprovider` to `_SUITE_FIXTURE_BASE_TEMPLATE`'s `pytest.ini` so dummy 1-test fixture runs skip unnecessary plugin setup. In `test_runner_seams_cache_hit_miss_and_failure_rerun`, pass `fast_suite_argv` (`-n 0`) to `start_suite_baseline` (matching Seam 1 and Seam 3) instead of `orig_suite_argv`. On pure cache-lifecycle tests that do not assert xdist worker count (`test_pass_stored_and_served`, `test_flaky_failure_not_stored`, `test_reproducible_failure_stored_and_not_served_to_seam`, and `test_collection_error_and_corrupt_or_expired_records`), pass `"-n", "0"` to `_run_aw_suite` (or override `-n 0` in the dummy fixture run while verifying `suite_cache` still executes real `pytest` subprocesses and enforces `check_narrowed_selection`). Leave `test_worker_bound_from_aw_suite_slots`, `test_suite_cli_slots_flag_respects_existing_env`, `test_suite_key_stability_sensitivity_and_zero_side_effects`, and `test_narrowed_selection_refused` completely unchanged.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_suite_cache.py` pass with 0 failures, identical collected test counts, real `pytest` cache execution preserved, and measurable wall-clock reduction from the 34.73s baseline.
  - Execution state: pending

### Task group 2: Optimize `tests/test_ipdrunner_runagy_shim.py` and `tests/test_runfresh_end_to_end.py`

- [ ] E-03 Optimize `tests/test_ipdrunner_runagy_shim.py`: replace per-test `git init`, `git config`, `RecordBuilder`, and `git commit` in `AgyExecutionLifecycleTests._create_mock_repo` with a per-worker cached committed base template built on `tests/support.py::clone_template_git_repo`. Drive the six non-subprocess-boundary lifecycle tests (`test_prepare_only_mode`, `test_explicit_run_id`, `test_runagy_no_verify_skips_turn2`, `test_verification_blocked_sets_status_fail_verify`, `test_runagy_status_and_report_commands`, and `test_runagy_two_turn_execution_with_clean_verification`) through `driver.main(argv)` in-process (still exercising the `tools/ipdrunner/runagy.py` re-export shim directly) with `tests/support.py::inproc_pinned_cli()`, patched `start_suite_baseline`, and patched `run_suite_check` returning a passing `SuiteCheckResult`. Preserve real subprocess execution of `tools/ipdrunner/runagy.py` for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery` (with isolated `AW_SUITE_LOCK_DIR` so they never contend with ambient slots).
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_ipdrunner_runagy_shim.py` pass with 0 failures, identical collected test counts, shim CLI boundary and stall-timeout recovery still proved via real subprocesses, and measurable wall-clock reduction from the 27.09s baseline.
  - Execution state: pending

- [ ] E-04 Optimize fixture staging in `tests/test_runfresh_end_to_end.py` without weakening any subprocess, `os.execv` restart, or import-pinning assertion (do NOT enable `inproc_pinned_cli()` in this file). In `make_runfresh_fixture`, replace `git add -A` (which rescans all roughly 245 `agent_workflows/` files copied from `_RUNFRESH_BASE_TEMPLATE`) with explicit staging of only the newly created paths (`.aw/`, `fake_agent`, and `agent_workflows/runner_shared.py` when `mutate_restart_decision` is active). Also check `_drive_host_run` and pass `--no-verify` if accepted and semantics-preserving (since `runfresh` tests execute-turn restart and orchestrator retirement, not verification turns). Keep all 6 `RunfreshEndToEndTests` running as real subprocesses with real `os.execv` restart and real `AW_NO_DRIVER_RESTART=1` control verification.
  - Depends on: none
  - Expected outcome: All 6 tests in `tests/test_runfresh_end_to_end.py` pass with 0 failures, 100% real-subprocess `os.execv` restart and import-pinning coverage preserved, and reduced fixture-staging overhead recorded honestly.
  - Execution state: pending

### Task group 3: Commit, verify timings, and run post-commit mutation probes

- [ ] E-05 Commit the `E-01` through `E-04` edits across the four declared test files via `aw commit 88kaq-zur69 -- <declared paths>` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`), run `python3 -m mypy agent_workflows` and before-and-after `python3 -m pytest -m ""` timings, and run the four post-commit `tools/mutation_probe.py` checks specified in `V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four suites pass with 0 failures and recorded timing deltas, and all four post-commit `tools/mutation_probe.py` runs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Measuring durations under `pytest -m ""` identified the dominant slow cases: `tests/test_suite_cache.py::test_runner_seams_cache_hit_miss_and_failure_rerun` (10.31s), `test_reproducible_failure_stored_and_not_served_to_seam` (5.81s), `test_collection_error_and_corrupt_or_expired_records` (5.47s), `test_pass_stored_and_served` (4.25s); `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests` (8 tests totaling 27.09s, led by `test_runagy_no_verify_skips_turn2` at 7.68s and `test_stall_timeout_and_resume_recovery` at 5.91s); `tests/test_oc_runipd.py` (`AllSelectorAndFullAutoTests` at 4.85s, `TestDeferredReattemptBacklogCloseCoordinatorWorktree` at 2.32s to 3.63s each, `ReviewPlanRoutingTests` at 3.29s, `SelfFinalizeWiringTests` at 2.42s to 2.49s); and `tests/test_runfresh_end_to_end.py` (6 tests totaling 54.29s, where `make_runfresh_fixture` spends 0.39s per test in `git add -A` over ~245 Python files).
- `tests/test_suite_cache.py::test_suite_key_stability_sensitivity_and_zero_side_effects` confirms that `suite_cache` ignores `-n` flags in cache keys and permits `-n 0` without triggering narrowed-selection refusal.
- `tools/ipdrunner/runagy.py` is a thin re-export shim over `agent_workflows/runners/agy.py` exposing `driver.main(argv)` directly.
- Order 02 (`48nes-neh55`) introduces `tests/support.py::inproc_pinned_cli`; this plan depends on `executed:48nes-neh55` so the seam exists on `HEAD`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_oc_runipd.py` (55.23s) still spawns cold pinned Python subprocesses (`driver_begin`, `driver_finalize`, backlog/spec setters) and background `start_suite_baseline` worktrees in test classes that do not test import pinning or baseline execution. |
| F-02 | High | Low | Performance | `tests/test_suite_cache.py` (34.73s) spawns xdist worker subprocesses (`-n 2`) and loads `randomly` and `cacheprovider` plugins to execute a 1-test dummy fixture inside cache-lifecycle tests, and passes `orig_suite_argv` instead of `fast_suite_argv` to Seam 2. |
| F-03 | High | Low | Performance | `tests/test_ipdrunner_runagy_shim.py` (27.09s) runs per-test `git init`/`git commit` and spawns full `runagy.py` + `pytest` subprocesses across all 8 lifecycle tests instead of keeping real subprocesses on the CLI/stall boundary tests and driving the other 6 through `driver.main` with cached templates. |
| F-04 | Low | Low | Performance | `tests/test_runfresh_end_to_end.py` (54.29s) is predominantly irreducible real-subprocess `os.execv` restart testing, but `make_runfresh_fixture` unnecessarily runs `git add -A` across all ~245 copied `agent_workflows/` files on every test. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Enable inproc_pinned_cli and baseline patch on non-boundary classes in test_oc_runipd.py"] --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E2["E-02: Trim dummy-fixture plugin and xdist worker overhead in test_suite_cache.py"] --> E5
    E3["E-03: Cache base repo and drive eligible shim tests via driver.main in test_ipdrunner_runagy_shim.py"] --> E5
    E4["E-04: Narrow git add staging in test_runfresh_end_to_end.py while keeping real os.execv subprocesses"] --> E5
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Apply `tests/support.py::inproc_pinned_cli()` and patch `start_suite_baseline` on non-watchdog, non-pinning test classes; cache repeated base fixture repositories per worker on `clone_template_git_repo`.
2. **`tests/test_suite_cache.py` (Remediation Risk: Low):** Add `-p no:randomly -p no:cacheprovider` to `_SUITE_FIXTURE_BASE_TEMPLATE`'s `pytest.ini`, use `fast_suite_argv` on Seam 2, and pass `-n 0` on non-worker-math cache-lifecycle tests while keeping worker-bound and key-stability tests untouched.
3. **`tests/test_ipdrunner_runagy_shim.py` (Remediation Risk: Low):** Cache `_create_mock_repo` per worker on `clone_template_git_repo` and drive 6 non-boundary lifecycle tests via `driver.main` in-process with `inproc_pinned_cli()` and patched suite checks, retaining real subprocess execution for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery`.
4. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Stage only newly written paths in `make_runfresh_fixture` (instead of `git add -A`) and preserve 100% real subprocess `os.execv` execution.
5. **Commit, timing, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run all four post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/support.py::inproc_pinned_cli` implementation: owned by prerequisite Set `testeff3` Order 02 (`48nes-neh55`).
  - Carrier: 48nes-neh55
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

- [ ] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, preserved `StallWatchdogTests` and `WorktreeIsolationTests` subprocess/suite boundaries, and measurable speedup from the 55.23s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_suite_cache.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts (including unchanged worker-bound and key-stability tests), and measurable speedup from the 34.73s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, preserved real subprocess execution for `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery`, and measurable speedup from the 27.09s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py` pass counts and wall-clock timings confirming 0 failures across all 6 tests and preserved real-subprocess `os.execv` restart and `AW_NO_DRIVER_RESTART=1` control coverage.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/runners/oc.py::initialize_run` `--op return-none` against `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` `--op return-none` against `tests/test_suite_cache.py`, `agent_workflows/runners/agy.py::render_agy_event` `--op return-none` against `tests/test_ipdrunner_runagy_shim.py`, and `agent_workflows/runner_shared.py::restart_decision` `--op raise` against `tests/test_runfresh_end_to_end.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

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

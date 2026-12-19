---
id: 88sug-qox37
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/88sug-qox37.jsonl; use `aw show 88sug-qox37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate runner, suite cache, and runfresh slow suites onto shared helpers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate eligible command-line interface (CLI) subprocess startups and repeated git-repository setup spawns across `tests/test_oc_runipd.py` (91.61s), `tests/test_suite_cache.py` (45.89s), and `tests/test_runfresh_end_to_end.py` (52.39s) by migrating them onto `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` while preserving process-boundary tests and proving unchanged defect detection via `tools/mutation_probe.py`. This Implementation Plan Document (IPD) is Order 02 of Set `testeff2` (orchestrated by `91juq-daf71`) implementing work from graduated backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate `tests/test_oc_runipd.py`

- [x] E-01 Migrate the 18 eligible non-process-boundary `_DRIVER_CMD` and `sys.executable -m agent_workflows` subprocess calls in `tests/test_oc_runipd.py` (listed in `## Proposed changes` item 1) onto `tests/support.py::run_cli_inproc`. Because `_DRIVER_CMD` invokes `agent_workflows.runners.oc` directly (`tests/test_oc_runipd.py:49`), route `_DRIVER_CMD + rest` through `run_cli_inproc(["oc", "runipd", *rest], cwd=repo, env=env)` (forwarding verbatim via `agent_workflows/cli.py`'s `argparse.REMAINDER` passthrough), and route `sys.executable -m agent_workflows <rest>` calls through `run_cli_inproc(rest, cwd=repo, env=env)`. Pass each test's explicit `cwd` and `env` (preserving `_DRIVER_ENV`, `_profile_store`, and `AW_CONFIG_DIR`), and set `AW_NO_DRIVER_RESTART="1"` in the in-process `env` of full fake-agent driver runs (`DriverTests`, `ReviewPlanRoutingTests`, `AllSelectorAndFullAutoTests`) so in-process execution can never call `os.execv` inside pytest. Keep `StallWatchdogTests` (2 `_DRIVER_CMD` calls) and `ChildTerminationTests` (2 helper script spawns) as real OS subprocesses because they test process signals and child-process reaping.
  - Depends on: none
  - Expected outcome: Eligible driver and CLI invocations in `tests/test_oc_runipd.py` run in-process via `tests/support.py::run_cli_inproc` with identical assertions and zero `os.execv` risk, while `StallWatchdogTests` and `ChildTerminationTests` remain subprocess-backed.
  - Execution state: performed

- [x] E-02 Reduce redundant git-commit setup spawns in `tests/test_oc_runipd.py` where fixtures call `tests/support.py::clone_template_git_repo(..., with_commit=False)` and immediately perform two separate `git add` plus `git commit` pairs (first `.gitignore` and `README`, then plans, as in `DriverTests`, `ReviewPlanRoutingTests`, and `AllSelectorAndFullAutoTests`). Collapse eligible base setups onto a per-worker cached committed base repository built on `tests/support.py::clone_template_git_repo` or a single combined setup commit, preserving every test's repository state and assertions.
  - Depends on: E-01
  - Expected outcome: `tests/test_oc_runipd.py` passes all collected tests (175 measured at authoring; re-derived at execution) with 0 failures, fewer git subprocesses, untouched host `.git/config`, and a measurable net wall-time reduction.
  - Execution state: performed

### Task group 2: Migrate `tests/test_suite_cache.py` and `tests/test_runfresh_end_to_end.py`

- [x] E-03 In `tests/test_suite_cache.py`, migrate `_run_aw_suite` onto `tests/support.py::run_cli_inproc(["suite", *args], cwd=repo, env=_fixture_env(extra_env))` (preserving `AW_SUITE_LOCK_DIR`, `AW_NO_REEXEC`, and `AW_SUITE_SLOTS`; keeping at most one explicit subprocess smoke check if needed for CLI entry-point parity). Migrate `_init_fixture_repo` from `tests/repo_template.py::copy_template_repo` plus per-test `git add` and `git commit` onto a per-worker cached committed base fixture built on `tests/support.py::clone_template_git_repo` (for the default `test_body is None` case, cloning and committing only the modified `test_sample.py` when a custom `test_body` is supplied). Because `agent_workflows/suite_cache.py::resolve_suite_workers` hard-floors `aw suite` xdist workers at `max(2, cpus // slots)` via `PYTEST_ADDOPTS`, do not expect env vars to disable xdist on `aw suite` misses; for direct `suite_cache.run_full_suite` calls that do not test worker scaling (`test_reproducible_failure_stored_and_not_served_to_seam` and `test_collection_error_and_corrupt_or_expired_records`), pass `argv=[sys.executable, "-m", "pytest", "-n", "0"]` (which `_normalize_argv_after_interpreter` strips so `suite_key` matches `SUITE_CHECK_ARGV` while CLI `-n 0` overrides `PYTEST_ADDOPTS`, matching existing budget tests).
  - Depends on: none
  - Expected outcome: `tests/test_suite_cache.py` passes all collected tests (20 measured at authoring; re-derived at execution) with 0 failures, identical cache-key, cache-hit, cache-miss, and failure-handling assertions, and a measurable net wall-time reduction.
  - Execution state: performed

- [x] E-04 In `tests/test_runfresh_end_to_end.py`, migrate `_get_runfresh_base_template` from raw `subprocess.run(["git", "init", ...])` and three raw `git config` calls onto `tests/support.py::clone_template_git_repo(tpl, with_commit=False, branch="main")` (gaining `clean_git_env()`, `--local`, and `rev-parse --absolute-git-dir` guards). Preserve the real subprocess calls in `RunfreshEndToEndTests` (listed in `## Proposed changes` item 3), because those tests mutate a fixture copy of `agent_workflows/` on `PYTHONPATH` or exercise real `os.execv` process re-execution, which cannot run in-process inside pytest.
  - Depends on: none
  - Expected outcome: `tests/test_runfresh_end_to_end.py` has zero raw `git init` or `git config` calls, passes all collected tests (6 measured at authoring; re-derived at execution) with 0 failures and identical restart and re-pinning assertions, and leaves host `.git/config` untouched.
  - Execution state: performed

### Task group 3: Defect-detection verification

- [x] E-05 Commit the completed `E-01` through `E-04` changes first via `aw commit 88sug-qox37 -- tests/test_oc_runipd.py tests/test_suite_cache.py tests/test_runfresh_end_to_end.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Then run `tools/mutation_probe.py` against one representative production function for each migrated file: `agent_workflows/runners/oc.py::initialize_run` (or `agent_workflows/runner_shared.py::reconcile_disposition`) tested by `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` tested by `tests/test_suite_cache.py`, and `agent_workflows/runner_shared.py::restart_decision` tested by `tests/test_runfresh_end_to_end.py`, plus `python3 -m mypy agent_workflows`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: All three `tools/mutation_probe.py` runs probe the post-migration committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `verdict: "killed"` with `baseline_failing: 0`, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` are already exported and verified in Set `testeff` Order 02 (`49sem-geh94`).
- `tests/test_oc_runipd.py` already migrated its raw `git init` sites to `tests/support.py::clone_template_git_repo` in `49sem-geh94`, but still spawns 20 Python CLI/driver subprocesses (16 `_DRIVER_CMD` invoking `-m agent_workflows.runners.oc`, of which 2 are in `StallWatchdogTests`, plus 4 `sys.executable -m agent_workflows` calls, yielding 18 eligible sites), 2 `ChildTerminationTests` helper subprocesses, and repeated two-stage git-commit setups across 175 tests (25 allowlisted in `tests/slow_allowlist.txt`). `agent_workflows/cli.py` forwards `aw oc runipd <rest>` verbatim via `argparse.REMAINDER` to `agent_workflows/runners/oc.py::main`.
- `tests/test_suite_cache.py` runs `_run_aw_suite` as a Python subprocess on every cache miss, cache hit, `--explain`, and `--no-cache` call (17 call sites across 20 tests, 7 allowlisted in `tests/slow_allowlist.txt`), uses `copy_template_repo` plus `git add`/`git commit` on every `_init_fixture_repo` call, and runs nested xdist pytest (`agent_workflows/suite_cache.py::resolve_suite_workers` hard-floors `aw suite` workers at `max(2, cpus // slots)` via `PYTEST_ADDOPTS`, while `_normalize_argv_after_interpreter` strips `-n` tokens from `suite_key` so direct `run_full_suite(..., argv=[..., "-n", "0"])` preserves exact key parity).
- `tests/test_runfresh_end_to_end.py` still runs raw `git init` plus 3 `git config` commands inside `_get_runfresh_base_template`, while its 6 tests (`_drive_host_run`, `test_e01_pre_run_linter_drift`, `test_e05_nested_call_pin_reestablished_after_exec`; 6 allowlisted in `tests/slow_allowlist.txt`) require real subprocess boundaries for `os.execv` restart and mutated-`PYTHONPATH` import isolation.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so migration edits must be committed before running the mutation probe.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low-Medium | Performance / Software Engineer | `tests/test_oc_runipd.py` is the #2 slowest file in `make test-all` (91.61s across 51 tests >= 0.5s) due to 18 eligible non-process-boundary `_DRIVER_CMD` / `agent_workflows` CLI subprocesses and repeated two-stage base git commits. |
| F-02 | High | Low-Medium | Performance / Software Engineer | `tests/test_suite_cache.py` is the #4 slowest file in `make test-all` (45.89s across 11 tests >= 0.5s) because `_run_aw_suite` spawns a Python CLI subprocess per call, `_init_fixture_repo` commits from scratch per test, and direct `run_full_suite` cache-miss calls pay multi-worker xdist startup overhead on 1-test dummy repos. |
| F-03 | Low | Low | Performance / QA | `tests/test_runfresh_end_to_end.py` is the #3 slowest file (52.39s across 6 tests); its `_get_runfresh_base_template` uses raw `git init` and `git config` instead of `tests/support.py::clone_template_git_repo`, while its driver and linter subprocesses are genuine `os.execv` and mutated-`PYTHONPATH` process-boundary checks that must remain subprocesses. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate eligible CLI subprocesses in tests/test_oc_runipd.py"] --> E2["E-02: Cache base git setup in tests/test_oc_runipd.py"]
    E3["E-03: Migrate _run_aw_suite and _init_fixture_repo in tests/test_suite_cache.py"] --> E5["E-05: Commit changes and run tools/mutation_probe.py across all 3 suites"]
    E4["E-04: Migrate _get_runfresh_base_template in tests/test_runfresh_end_to_end.py"] --> E5
    E2 --> E5
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low-Medium):** Replace the 18 eligible `_DRIVER_CMD` and `sys.executable -m agent_workflows` CLI calls (`SelectorResolutionTests.test_default_start_command_invocation`, `HostReviewAliasExpansionTests.test_alias_freezes_the_same_run_state_as_the_canonical_invocation`, `ActionLegalityTests._refusal_run`, `EmptyReviewSweepExitsZeroTests.test_end_to_end_empty_sweep_cli`, `LaunchProfileResolutionTests.test_unknown_wrong_runner_and_malformed_all_fail`, `LaunchProfileDurableStateTests._start`, `LaunchProfileFrozenTurnArgvTests`, `VerifierLaunchFreezeTests`, `DriverTests.test_atomic_state_and_set_session_continuity`, `ReviewPlanRoutingTests.test_to_review_plans_invoke_plan_review_and_share_session`, and `AllSelectorAndFullAutoTests`) with `tests/support.py::run_cli_inproc` (prepending `["oc", "runipd", ...]` for `_DRIVER_CMD` invocations, forwarding `cwd` and `env`, and setting `AW_NO_DRIVER_RESTART="1"` on full fake-agent runs; retaining `StallWatchdogTests` and `ChildTerminationTests` as subprocesses). Reduce redundant initial `.gitignore` + `README` git commits via a per-worker cached base repository built on `tests/support.py::clone_template_git_repo` or combined single-commit setup.
2. **`tests/test_suite_cache.py` (Remediation Risk: Low-Medium):** Replace `_run_aw_suite` subprocess spawns with `tests/support.py::run_cli_inproc(["suite", *args], cwd=repo, env=_fixture_env(extra_env))`, build `_init_fixture_repo` on a worker-cached committed base fixture cloned from `tests/support.py::clone_template_git_repo`, and pass `argv=[sys.executable, "-m", "pytest", "-n", "0"]` on direct non-scaling `suite_cache.run_full_suite` calls (`test_reproducible_failure_stored_and_not_served_to_seam`, `test_collection_error_and_corrupt_or_expired_records`) while preserving exact `suite_key` parity.
3. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Replace raw `git init` and `git config` in `_get_runfresh_base_template` with `tests/support.py::clone_template_git_repo(tpl, with_commit=False, branch="main")` while preserving the genuine `os.execv` and mutated-`PYTHONPATH` subprocesses in `test_e01_pre_run_linter_drift`, `test_e02_oc_restart_enabled`, `test_e02_oc_restart_disabled`, `test_e02_agy_restart_enabled`, `test_e02_agy_restart_disabled`, and `test_e05_nested_call_pin_reestablished_after_exec`.
4. **Commit and mutation proof (Remediation Risk: Low):** Commit the `E-01` through `E-04` changes via `aw commit 88sug-qox37 -- tests/test_oc_runipd.py tests/test_suite_cache.py tests/test_runfresh_end_to_end.py`, then run `tools/mutation_probe.py` against one production function per file (`agent_workflows/runners/oc.py::initialize_run`, `agent_workflows/suite_cache.py::suite_key`, `agent_workflows/runner_shared.py::restart_decision`) on that committed `HEAD`, confirming `verdict: "killed"`, `baseline_failing: 0`, and `python3 -m mypy agent_workflows` with 0 issues.

## Deferred / out of scope (with reason)

- Migrating the remaining 7 top-10 slow test files from backlog `82tac-foz42`: owned by sibling plans `92naf-nop94` (Order 01, executed), `15but-vix35` (Order 03), and `57nig-ven20` (Order 04).
  - Carrier: 82tac-foz42
- Eliminating `os.execv` subprocesses in `tests/test_runfresh_end_to_end.py`: impossible in-process because `os.execv` replaces the running interpreter process and `test_e01_pre_run_linter_drift` verifies fresh Python import of a mutated fixture package.
  - Carrier-Declined: genuine process-boundary tests that must run as subprocesses to preserve defect detection.
- Pruning `tests/slow_allowlist.txt` and whole-Set `make test-all` timing verification: owned by Order 04 (`57nig-ven20`).
  - Carrier: 57nig-ven20

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 3 test files (`tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_runfresh_end_to_end.py`) with zero overlap against sibling Orders 01 and 03.
- Under-scope: none. Covers every eligible subprocess CLI and git-init migration in all three files plus post-commit per-file mutation-probe verification.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_oc_runipd.py`, `python3 -m pytest -m "" tests/test_suite_cache.py`, and `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py`.
- Three post-commit `tools/mutation_probe.py` JSON runs (one per migrated test file) confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: test-file migrations only; no production behavior, CLI contracts, or user-facing documentation change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`) establish the shared helpers and mutation-probe requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_oc_runipd.py -k "SelectorResolutionTests or HostReviewAliasExpansionTests or ActionLegalityTests or EmptyReviewSweepExitsZeroTests or LaunchProfile or VerifierLaunchFreezeTests or DriverTests or ReviewPlanRoutingTests or AllSelectorAndFullAutoTests or StallWatchdogTests or ChildTerminationTests"` output showing 0 failures, plus re-derived counts confirming the 18 eligible `_DRIVER_CMD` / `agent_workflows` CLI subprocess calls moved to `run_cli_inproc` while `StallWatchdogTests` and `ChildTerminationTests` remain subprocess-backed.
  - Observed evidence:
    Command: `python3 -m pytest -m "" tests/test_oc_runipd.py -k "SelectorResolutionTests or HostReviewAliasExpansionTests or ActionLegalityTests or EmptyReviewSweepExitsZeroTests or LaunchProfile or VerifierLaunchFreezeTests or DriverTests or ReviewPlanRoutingTests or AllSelectorAndFullAutoTests or StallWatchdogTests or ChildTerminationTests"`
    Output:
    ```text
    ...........................................                              [100%]
    NOTE: 137 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    43 passed in 8.00s
    ```
    AST call-site count in `tests/test_oc_runipd.py`:
    ```text
    test_oc_runipd.py run_cli_inproc calls (18):
      L242: DriverTests.test_atomic_state_and_set_session_continuity
      L376: ReviewPlanRoutingTests.test_to_review_plans_invoke_plan_review_and_share_session
      L479: SelectorResolutionTests.test_default_start_command_invocation
      L2139: AllSelectorAndFullAutoTests.test_full_auto_reviews_approves_and_executes_plan
      L2255: AllSelectorAndFullAutoTests.test_without_full_auto_stops_at_reviewed
      L5307: HostReviewAliasExpansionTests.test_alias_freezes_the_same_run_state_as_the_canonical_invocation
      L5786: ActionLegalityTests._refusal_run
      L5876: EmptyReviewSweepExitsZeroTests.test_end_to_end_empty_sweep_cli
      L5891: EmptyReviewSweepExitsZeroTests.test_end_to_end_empty_sweep_cli
      L6189: LaunchProfileResolutionTests.test_unknown_wrong_runner_and_malformed_all_fail
      L6212: LaunchProfileDurableStateTests._start
      L6411: LaunchProfileFrozenTurnArgvTests.test_resume_does_not_reload_profiles_after_the_store_changes
      L6444: LaunchProfileFrozenTurnArgvTests.test_resume_does_not_reload_profiles_after_the_store_changes
      L6475: LaunchProfileFrozenTurnArgvTests.test_direct_start_without_a_profile_is_behavior_equivalent
      L6513: LaunchProfileFrozenTurnArgvTests.test_absent_store_is_a_no_op_not_a_failure
      L6578: VerifierLaunchFreezeTests._prepare
      L6690: VerifierLaunchFreezeTests.test_a_dangling_verify_with_refuses_before_any_durable_side_effect
      L6732: VerifierLaunchFreezeTests.test_verify_with_cli_and_resume
    test_oc_runipd.py remaining non-git subprocess calls (4):
      L799: ChildTerminationTests.test_terminate_process_reaps_running_child (subprocess.Popen)
      L827: ChildTerminationTests.test_terminate_process_is_safe_on_exited_child (subprocess.Popen)
      L1760: StallWatchdogTests.test_stall_watchdog_terminates_silent_child_and_marks_interrupted (subprocess.run)
      L1851: StallWatchdogTests.test_stall_watchdog_does_not_trip_on_active_child (subprocess.run)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (175 at authoring; re-derive at execution), untouched host `.git/config`, and measurable net wall-time reduction.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_oc_runipd.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    180 passed in 19.23s
    ```
    After (`python3 -m pytest -m "" tests/test_oc_runipd.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    180 passed in 14.32s
    ```
    Net wall-time reduction: 19.23s to 14.32s (-4.91s, -25.5%), identical 180/180 pass count, 0 failures.
    Local git config (`git config --local --list`) verified byte-identical before and after runs (`core.repositoryformatversion=0`, `core.filemode=true`, `core.bare=false`, `core.logallrefupdates=true`, `core.autocrlf=false`, `branch.main.*`, `diff.renames=true`, `commit.gpgsign=false`, `remote.origin.*`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_suite_cache.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (20 at authoring; re-derive at execution), and measurable net wall-time reduction, confirming `_run_aw_suite` uses `run_cli_inproc` and `_init_fixture_repo` clones a worker-cached committed template built on `clone_template_git_repo`.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_suite_cache.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 17.42s
    ```
    After (`python3 -m pytest -m "" tests/test_suite_cache.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    20 passed in 14.38s
    ```
    Net wall-time reduction: 17.42s to 14.38s (-3.04s, -17.5%), identical 20/20 pass count, 0 failures.
    Helper check in `tests/test_suite_cache.py`:
    ```text
    test_suite_cache.py run_cli_inproc: True
    test_suite_cache.py clone_template_git_repo: True
    test_suite_cache.py copy_template_repo: False
    ```
    `_run_aw_suite` delegates to `tests/support.py::run_cli_inproc` and `_init_fixture_repo` clones `_get_suite_fixture_base_template()` built on `tests/support.py::clone_template_git_repo`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py` output showing 0 failures with matching re-derived pass count (6 at authoring; re-derive at execution), plus confirmation that zero raw `git init` or `git config` subprocess calls remain in `tests/test_runfresh_end_to_end.py` and host `.git/config` is untouched.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_runfresh_end_to_end.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 18.34s
    ```
    After (`python3 -m pytest -m "" tests/test_runfresh_end_to_end.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 18.26s
    ```
    Identical 6/6 pass count, 0 failures.
    AST check in `tests/test_runfresh_end_to_end.py`:
    ```text
    test_runfresh_end_to_end.py raw git init/config calls (0): []
    ```
    Local git config (`git config --local --list`) verified byte-identical before and after runs.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-migration commit plus actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" <test_file>` JSON outputs for all three targets (`agent_workflows/runners/oc.py::initialize_run` against `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` against `tests/test_suite_cache.py`, and `agent_workflows/runner_shared.py::restart_decision` against `tests/test_runfresh_end_to_end.py`) showing `"head"` equal to that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
    Post-migration commit (`git rev-parse HEAD`):
    ```text
    a7f54a321ac2a506f708a4c4e87237c54e41a335
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/runners/oc.py::initialize_run --op return-none --format json -- -n auto -m "" tests/test_oc_runipd.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [" M .aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md"], "extra_tests_overwrote": [], "flaky": [], "head": "a7f54a321ac2a506f708a4c4e87237c54e41a335", "mutant_failing": 24, "newly_failing": ["tests.test_oc_runipd.ActionLegalityTests::test_alias_refusal_and_acceptance", "tests.test_oc_runipd.AllSelectorAndFullAutoTests::test_full_auto_reviews_approves_and_executes_plan", "tests.test_oc_runipd.AllSelectorAndFullAutoTests::test_without_full_auto_stops_at_reviewed", "tests.test_oc_runipd.DriverTests::test_atomic_state_and_set_session_continuity", "tests.test_oc_runipd.EmptyReviewSweepExitsZeroTests::test_end_to_end_empty_sweep_cli", "tests.test_oc_runipd.GitPreconditionTests::test_non_git_dir_reports_clear_message", "tests.test_oc_runipd.HostReviewAliasExpansionTests::test_alias_freezes_the_same_run_state_as_the_canonical_invocation", "tests.test_oc_runipd.LaunchProfileDurableStateTests::test_report_and_status_render_the_launch_identity", "tests.test_oc_runipd.LaunchProfileDurableStateTests::test_state_records_resolved_fields_and_per_field_provenance", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_absent_store_is_a_no_op_not_a_failure", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_direct_start_without_a_profile_is_behavior_equivalent", "tests.test_oc_runipd.LaunchProfileFrozenTurnArgvTests::test_resume_does_not_reload_profiles_after_the_store_changes", "tests.test_oc_runipd.LaunchProfileResolutionTests::test_unknown_wrong_runner_and_malformed_all_fail", "tests.test_oc_runipd.ReviewPlanRoutingTests::test_to_review_plans_invoke_plan_review_and_share_session", "tests.test_oc_runipd.SelectorFlagRegistrationTests::test_cli_forwarders_oc_and_agy_run_and_oc_review_freeze_filtered_queue", "tests.test_oc_runipd.SelectorResolutionTests::test_default_start_command_invocation", "tests.test_oc_runipd.StallWatchdogTests::test_stall_watchdog_does_not_trip_on_active_child", "tests.test_oc_runipd.StallWatchdogTests::test_stall_watchdog_terminates_silent_child_and_marks_interrupted", "tests.test_oc_runipd.StartupAttentionIntegrityReportTests::test_startup_attention_integrity_report", "tests.test_oc_runipd.TurnBudgetPromptTests::test_resolved_ceiling_reaches_run_state_on_both_hosts"], "newly_failing_total": 24, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_oc_runipd.py"], "target": "agent_workflows/runners/oc.py::initialize_run", "verdict": "killed", "wall_s": 259.25}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/suite_cache.py::suite_key --op return-none --format json -- -n auto -m "" tests/test_suite_cache.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a7f54a321ac2a506f708a4c4e87237c54e41a335", "mutant_failing": 10, "newly_failing": ["tests.test_suite_cache::test_collection_error_and_corrupt_or_expired_records", "tests.test_suite_cache::test_flaky_failure_not_stored", "tests.test_suite_cache::test_module_suite_runs_ignore_a_contended_ambient_slot_dir", "tests.test_suite_cache::test_pass_stored_and_served", "tests.test_suite_cache::test_reproducible_failure_stored_and_not_served_to_seam", "tests.test_suite_cache::test_run_full_suite_budget_control_with_failing_test", "tests.test_suite_cache::test_run_full_suite_budget_only_failure_names_budget_in_reason", "tests.test_suite_cache::test_runner_seams_cache_hit_miss_and_failure_rerun", "tests.test_suite_cache::test_suite_key_stability_sensitivity_and_zero_side_effects", "tests.test_suite_cache::test_suite_thorough_explain_differs_and_narrowed_selection_refused"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_cache.py"], "target": "agent_workflows/suite_cache.py::suite_key", "verdict": "killed", "wall_s": 141.97}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::restart_decision --op raise --format json -- -n auto -m "" tests/test_runfresh_end_to_end.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "a7f54a321ac2a506f708a4c4e87237c54e41a335", "mutant_failing": 4, "newly_failing": ["tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_enabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_enabled"], "newly_failing_total": 4, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runfresh_end_to_end.py"], "target": "agent_workflows/runner_shared.py::restart_decision", "verdict": "killed", "wall_s": 110.9}
    ```
    Command: `python3 -m mypy agent_workflows`
    ```text
    Success: no issues found in 244 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88sug-qox37 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 88sug-qox37 -- <paths>`, and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88sug-qox37 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

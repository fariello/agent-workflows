---
id: 90quv-qem55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/90quv-qem55.jsonl; use `aw show 90quv-qem55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_oc_runipd, test_ipdrunner_runagy_shim, and test_codex_runipd runner fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured runner-fixture bottlenecks across `tests/test_oc_runipd.py` (28.85s in backlog `36vip-buv51`, 29.27s isolated), `tests/test_ipdrunner_runagy_shim.py` (29.06s in backlog, 12.61s isolated), and `tests/test_codex_runipd.py` (26.59s in backlog, 8.20s isolated):

1. Live interactive statusline ticker threads (`agent_workflows/render_stream.py::_ACTIVE_STATUSLINE`) in `tests/test_oc_runipd.py` and `tests/test_ipdrunner_runagy_shim.py` causing `tests/support.py::inproc_pinned_cli` to fall back to cold Python subprocesses for `aw ipd begin` and `aw ipd finalize` (~1.0s to 1.1s per test).
2. Repeated real operating system (OS) Landlock and network-namespace sandbox probe subprocesses (`agent_workflows/host_sandbox_profile.py::detect_host_capabilities`, invoked from `agent_workflows/runner_shared.py::_initialize_run_core_once` and `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities`) inside non-sandbox runner tests (~0.13s per run).
3. Uncached per-test git commits, unskipped suite validation on non-validation subprocess tests (`tests/test_ipdrunner_runagy_shim.py`), and redundant default retry loops (`--retry-budget 2`, running 3 attempts per fault mode across 5 parametrized cases) plus missing `inproc_pinned_cli` and `start_suite_baseline` patching in `tests/test_codex_runipd.py`.

Preserve every real watchdog, subprocess pinning, hardened-profile sandbox, and isolated-worktree boundary test intact, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Eliminate statusline `inproc_pinned_cli` bypass and redundant sandbox probes in `tests/test_oc_runipd.py`

- [x] E-01 Capture the pre-edit baseline timing for `tests/test_oc_runipd.py`, then stop active statusline ticker threads from bypassing `tests/support.py::inproc_pinned_cli` and memoize OS sandbox capability probes once per worker in non-sandbox test classes:
  1. Before editing `tests/test_oc_runipd.py`, run `python3 -m pytest -m "" tests/test_oc_runipd.py` on the unmodified base commit. Record the pass summary and wall-clock duration for `V-01`.
  2. In `tests/test_oc_runipd.py::FailClosedIntegrationGuardTests._state_and_item` (also inherited by `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree`) and `tests/test_oc_runipd.py::WorktreeIsolationTests._state_and_item` (none of which assert live statusline ticker rendering), set `"output_mode": "quiet"` on constructed `state["options"]` (and pass `--quiet` when invoking `start` or `initialize_run` in non-statusline tests). This prevents `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE` from spawning a live ticker thread that forces `tests/support.py::inproc_pinned_cli` to fall back to cold Python `aw ipd begin` and `aw ipd finalize` subprocesses.
  3. In `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline` (called only by non-sandbox test classes including `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `WorktreeIsolationTests`, `ReviewPlanRoutingTests`, and `AllSelectorAndFullAutoTests`, explicitly excluding every test class asserting hardened or sandbox capability probing), patch both `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` (unwound via `addCleanup`) with a worker-process-cached wrapper around the real `detect_host_capabilities`. Cache one real `HostSandboxCapabilities` snapshot per `(host, platform_name)` and return a fresh copy via `HostSandboxCapabilities.from_dict(cached.to_dict())` on every subsequent call. Do not return an empty `HostSandboxCapabilities()` (whose `supports_fresh_verifier_session=False` causes `preflight_host_capabilities("execute", ...)` to refuse dispatch).
  4. Keep `tests/test_oc_runipd.py::StallWatchdogTests`, all real sandbox/hardened-profile tests, and all real subprocess `PYTHONPATH` / import-pinning tests untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero deleted tests or assertions, `inproc_pinned_cli` intercepts `ipd begin` and `ipd finalize` across `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, and `WorktreeIsolationTests`, repeated `aw-ll-probe`/`aw-deny-tcp-probe` spawns drop to once per worker, and wall-clock time drops measurably from the `E-01` baseline.
  - Execution state: performed

### Task group 2: Optimize `tests/test_ipdrunner_runagy_shim.py` and `tests/test_codex_runipd.py`

- [x] E-02 Capture the pre-edit baseline timing for `tests/test_ipdrunner_runagy_shim.py`, then trim unnecessary validation and probe spawns while keeping real-subprocess shim coverage intact:
  1. Before editing `tests/test_ipdrunner_runagy_shim.py`, run `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` on the unmodified base commit. Record the pass summary and wall-clock duration for `V-02`.
  2. In `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests._run_driver_inproc`:
     - Append `--quiet` to the forwarded `argv` only for `start`, `resume`, or implicit-`start` invocations (when `argv[0]` is not one of the non-queue subcommands `status`, `report`, `stop`, `integrate`, or `audit`, which reject `--quiet` with exit 2) and only when none of `--quiet`, `-q`, `--raw`, or `--output-mode` is already present. This prevents `render_stream._ACTIVE_STATUSLINE` from blocking `tests/support.py::inproc_pinned_cli` on `driver_begin` and `driver_finalize` while keeping `test_runagy_status_and_report_commands` green.
     - Patch `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` with a worker-process-cached wrapper returning `HostSandboxCapabilities.from_dict(cached.to_dict())` (running the real probe once per worker so `initialize_run` and `preflight_host_capabilities("execute", ...)` receive real host capabilities without spawning repeated `aw-ll-probe` and `aw-deny-tcp-probe` subprocesses).
  3. In `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_default_start_subcommand_inference` (which invokes `tools/ipdrunner/runagy.py` as a real subprocess without `"start"` and asserts `returncode == 0` and `"Run ID:" in result.stdout`), pass `--no-validate` and `--no-verify` (turn-2 verification remains covered by `test_runagy_two_turn_execution_with_clean_verification` and `test_verification_blocked_sets_status_fail_verify`). In `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_stall_timeout_and_resume_recovery` (which invokes `runagy.py start` and `runagy.py resume` as real subprocesses and asserts stall -> `failed-safely` and recovery -> `executed` with `len(attempts) == 2` and `attempts[1]["recovery"] is True`), pass `--no-validate` on the `start` invocation only (do not pass `--no-validate` on `resume`, because `agent_workflows/runners/agy.py::build_parser` rejects `--no-validate` on `resume` with exit 2 and `resume` inherits `validate=False` from `state.json`). Keep both tests executing real `runagy.py` subprocesses and keep `0.3`s stall-timeout testing untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ipdrunner_runagy_shim.py` pass with 0 failures, zero deleted tests or assertions, preserved real-subprocess subcommand inference and stall-recovery checks, and measurably lower wall-clock time than the `E-02` baseline.
  - Execution state: performed

- [x] E-03 Capture the pre-edit baseline timing for `tests/test_codex_runipd.py`, then cache repository fixtures, enable `inproc_pinned_cli` on non-pinning tests, and remove redundant retry loops on fault-mode tests:
  1. Before editing `tests/test_codex_runipd.py`, run `python3 -m pytest -m "" tests/test_codex_runipd.py` on the unmodified base commit. Record the pass summary and wall-clock duration for `V-03`.
  2. Replace per-test `git add .gitignore` + `git commit` in `tests/test_codex_runipd.py::_init_git_repo` with a worker-cached committed base repository template built on `tests/support.py::clone_template_git_repo`. Register the template root via `tests/support.py::register_process_tempdir` with a cache-reset callback and filter `maintenance.lock`, `gc.pid`, and `auto-gc.pid` via `shutil.ignore_patterns` in `shutil.copytree`.
  3. Add a worker-cached single-plan committed repository template (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, filtering transient git lock files on copy) for the 5 parametrized cases of `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding.test_fail_closed_refuses_finalization_across_fault_modes` (all 5 share the same `cdx302` plan structure and do not assert on the plan filename slug). Pass `"--retry-budget", "0", "--quiet"` in `extra_flags` so each fault mode proves fail-closed refusal in 1 attempt instead of 3 redundant attempts while `test_stall_timeout_preserves_thread_id_and_recovers_on_retry` preserves retry-budget recovery coverage (`--retry-budget 1`).
  4. Add a scoped class fixture across `tests/test_codex_runipd.py::TestCodexTwoLaneEndToEndQueueAndPromptParity` and `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding` that enters `tests/support.py::inproc_pinned_cli()`, patches `agent_workflows/runner_shared.py::start_suite_baseline`, and patches both `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/codex.py::detect_host_capabilities` with a worker-process-cached wrapper returning `HostSandboxCapabilities.from_dict(cached.to_dict())`. Also pass `"--quiet"` in `test_two_lane_offline_fake_codex_queue_executes_verifies_and_integrates`. Explicitly keep `test_driver_begin_and_driver_finalize_use_pinned_module_argv` (which spies on `runner_shared.subprocess.run`) and `test_hardened_execution_profile_refusals_and_enforcement` (which tests hardened sandbox capabilities directly) outside this fixture.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_codex_runipd.py` pass with 0 failures, zero deleted tests or assertions, preserved two-lane isolated worktree, redaction, hardened-profile, and stall-recovery coverage, and measurably lower wall-clock time than the `E-03` baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-04 Commit the `E-01` through `E-03` edits across the three declared test files via `aw commit 90quv-qem55 -- tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py tests/test_codex_runipd.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), post-edit `python3 -m pytest -m ""` timings on all three files for comparison against the `E-01` through `E-03` pre-edit baselines, and the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all three suites pass with 0 failures and measured wall-clock reductions against the `E-01` through `E-03` baselines, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Subprocess tracing on `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree.test_case4_race_rebuilds_on_new_tip_and_preserves_peer_commit` (2.70s) revealed that `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE._thread.is_alive()` was `True`, causing `tests/support.py::inproc_pinned_cli`'s safety guard to bypass in-process dispatch and spawn cold Python subprocesses for `ipd finalize` (0.608s) and `ipd begin` (0.404s) plus `aw-deny-tcp-probe` (0.067s) and `aw-ll-probe` (0.059s).
- Subprocess tracing on `tests/test_ipdrunner_runagy_shim.py` showed `test_stall_timeout_and_resume_recovery` (4.82s: `start` 2.05s + `resume` 2.59s) and `test_default_start_subcommand_inference` (2.91s) run `tools/ipdrunner/runagy.py` without `--no-validate`, while `_run_driver_inproc` (1.48s) still spawned `python3 -P -c` (0.100s) and `aw-deny-tcp-probe` / `aw-ll-probe` (0.121s).
- `cProfile` on `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding.test_fail_closed_refuses_finalization_across_fault_modes[turn_failed-turn_failed]` (1.93s) showed 3 full `execute_item` attempts (default `--retry-budget 2`), an active statusline ticker, uncached `_init_git_repo` + `_add_approved_plan` commits, and 240 `subprocess.run` calls without `inproc_pinned_cli` or `start_suite_baseline` patching.
- `agent_workflows/runner_shared.py::_initialize_run_core_once` invokes `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` directly, `oc.py` and `codex.py` pass their own module-bound `detect_host_capabilities` into `ensure_frozen_host_capabilities`, and `preflight_host_capabilities("execute", ...)` requires `supports_fresh_verifier_session=True` (so a bare `HostSandboxCapabilities()` fails closed).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | In `tests/test_oc_runipd.py` (28.85s backlog / 29.27s isolated), live statusline ticker threads defeat `tests/support.py::inproc_pinned_cli` across `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, and `WorktreeIsolationTests` (~1.0s to 1.1s per test), and repeated `detect_host_capabilities` probes spawn two cold Python processes per test. |
| F-02 | High | Low | Performance | In `tests/test_ipdrunner_runagy_shim.py` (29.06s backlog / 12.61s isolated), `test_stall_timeout_and_resume_recovery` and `test_default_start_subcommand_inference` run full nested validation without `--no-validate` on `start`, and `_run_driver_inproc` incurs repeated capability probes and active-statusline bypasses. |
| F-03 | High | Low | Performance | In `tests/test_codex_runipd.py` (26.59s backlog / 8.20s isolated), `test_fail_closed_refuses_finalization_across_fault_modes` runs 3 attempts per fault mode (15 total) on uncached git repos without `inproc_pinned_cli`, `start_suite_baseline` patching, worker-cached capability probes, or `--quiet`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    T["Runner test invocation"] --> SB{"Tests sandbox, hardened profile, or subprocess pinning?"}
    SB -- "Yes" --> REAL["Keep real detect_host_capabilities and real subprocess.run untouched"]
    SB -- "No" --> CAP["Memoize real detect_host_capabilities once per worker (fresh copy per call)"]
    CAP --> SUB{"Queue subcommand (start/resume) or constructed state?"}
    SUB -- "No (status/report)" --> RAW["Do not append --quiet; run in-proc without statusline"]
    SUB -- "Yes" --> Q["Set output_mode: quiet / --quiet (no ticker thread)"]
    Q --> INP["inproc_pinned_cli dispatches ipd begin/finalize in-process"]
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Set `"output_mode": "quiet"` in non-statusline integration classes (`FailClosedIntegrationGuardTests._state_and_item` and `WorktreeIsolationTests._state_and_item`) so `inproc_pinned_cli` intercepts `ipd begin` and `ipd finalize`, and memoize real `detect_host_capabilities` once per worker across both `host_sandbox_profile` and `runners/oc.py` in non-sandbox classes while keeping `StallWatchdogTests` and sandbox/pinning tests untouched.
2. **`tests/test_ipdrunner_runagy_shim.py` (Remediation Risk: Low):** Conditionally pass `--quiet` on `start`/`resume`/implicit-`start` (never on `status`/`report`) and memoize real `host_sandbox_profile.detect_host_capabilities` once per worker in `_run_driver_inproc`, and pass `--no-validate` on `start` only (never on `resume`, plus `--no-verify` on `test_default_start_subcommand_inference`) while keeping real subprocesses and `0.3s` stall checks intact.
3. **`tests/test_codex_runipd.py` (Remediation Risk: Low):** Cache base and single-plan git templates with `register_process_tempdir`, pass `--retry-budget 0 --quiet` on the 5-case fault matrix, and enable `inproc_pinned_cli`, `start_suite_baseline`, and worker-cached `detect_host_capabilities` patching (across both `host_sandbox_profile` and `runners/codex.py`) on non-pinning, non-sandbox classes.
4. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the three test files via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host post-edit timings against the `E-01` through `E-03` baselines, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the three target test files (`tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`) and zero production files.
- Under-scope: none. Covers backlog `36vip-buv51` target files #4, #5, and #7 with post-commit mutation probes on every file.

## Required tests / validation

- Same-host pre-edit (`E-01` through `E-03`) and post-edit (`E-04`) `python3 -m pytest -m ""` 0-failure pass outputs and wall-clock timings for `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`, paired with `git diff` on each file confirming zero deleted tests or assertions, zero code-pinning checks, and preserved boundary tests.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test setups and fixture caching only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51` and executed Wave 4 plan `20zid-kur31` establish all fixture-caching, boundary-preservation, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" tests/test_oc_runipd.py` 0-failure pass outputs and wall-clock timings showing measurable reduction, plus `git diff tests/test_oc_runipd.py` confirming zero deleted tests or assertions, `"output_mode": "quiet"` in non-statusline classes, worker-cached real `detect_host_capabilities` in non-sandbox classes, untouched `StallWatchdogTests`/sandbox/pinning tests, and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`f7f47486007d0525379f07dd06cd8aeeef2dfa7a`, exit 0):
      `python3 -m pytest -m "" tests/test_oc_runipd.py`
      `WARNING: 2 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:`
      `    2.88s  tests/test_oc_runipd.py::DriverTests::test_atomic_state_and_set_session_continuity`
      `    2.23s  tests/test_oc_runipd.py::WorktreeIsolationTests::test_verified_child_integrates_to_main_and_worktree_removed`
      `180 passed in 12.04s`
    - Post-edit timing (committed `7167fdd3ce4e799f63ff153595386a7b0599162c`, exit 0):
      `python3 -m pytest -m "" tests/test_oc_runipd.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `180 passed in 11.94s` (and `11.05s` on an unloaded run with `DriverTests::test_atomic_state_and_set_session_continuity` reduced `2.88s -> 1.43s`, `WorktreeIsolationTests::test_verified_child_integrates_to_main_and_worktree_removed` reduced `2.23s -> 0.57s`, and `TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4_race_rebuilds_on_new_tip_and_preserves_peer_commit` reduced `2.70s -> 1.56s`; unlisted slow tests dropped from 2 to 0). Subprocess spy confirmed zero `ipd begin` / `ipd finalize` subprocess fallbacks under `inproc_pinned_cli` and one real `detect_host_capabilities` probe per worker.
    - `git diff f7f47486007d0525379f07dd06cd8aeeef2dfa7a..7167fdd3ce4e799f63ff153595386a7b0599162c -- tests/test_oc_runipd.py` (`+84/-1` lines): adds `_cached_detect_host_capabilities` returning `HostSandboxCapabilities.from_dict(cached.to_dict())` and `_cache_host_capabilities` (patching both `host_sandbox_profile.detect_host_capabilities` and `driver.detect_host_capabilities` via `addCleanup`) wired into `_enable_inproc_pinned_and_skip_baseline` and non-sandbox profile/selector classes; sets `"output_mode": "quiet"` in `SelfFinalizeWiringTests`, `SpecEditReportBehavioralTests`, `WorktreeIsolationTests`, and `FailClosedIntegrationGuardTests` (inherited by `TestDeferredReattemptBacklogCloseCoordinatorWorktree`), and passes `--quiet` on non-statusline `start` invocations in `DriverTests`, `ReviewPlanRoutingTests`, and `AllSelectorAndFullAutoTests`. Zero deleted tests or assertions, untouched `StallWatchdogTests`/sandbox/pinning tests, and zero code-pinning checks.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-02`) and post-edit (`E-04`) `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` 0-failure pass outputs and wall-clock timings showing measurable reduction, plus `git diff tests/test_ipdrunner_runagy_shim.py` confirming zero deleted tests or assertions, subcommand-guarded `--quiet` and worker-cached real `detect_host_capabilities` in `_run_driver_inproc`, `--no-validate` on `start` only (never `resume`), preserved real `runagy.py` subprocesses and `0.3s` stall recovery, and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`f7f47486007d0525379f07dd06cd8aeeef2dfa7a`, exit 0):
      `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `26 passed in 8.44s`
    - Post-edit timing (committed `7167fdd3ce4e799f63ff153595386a7b0599162c`, exit 0):
      `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `26 passed in 7.83s` (and `7.08s` when host load dropped to `1.29`; `test_default_start_subcommand_inference` dropped from `2.75s` to `0.97s`).
    - Empirical decision (`D-01` in lane `decisions-and-questions.md`): passing `--no-validate` on `start` in `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery` was tested first and empirically REGRESSED `tests/test_ipdrunner_runagy_shim.py` from `8.44s` to `13.16s`-`17.02s` (`test_default_start_subcommand_inference` `2.98s -> 6.89s`, `test_stall_timeout_and_resume_recovery` `4.56s -> 9.25s`). Per `agent_workflows/runner_shared.py:63357-63425` (`suiteeff-01`), `validate=True` (default) skips `start_suite_baseline` and integration `run_suite_check` (`suite-baseline-skipped`) because the 0.04s fake verifier verdict is the trust signal, whereas `--no-validate` (`validate=False`) activates BOTH a real `start_suite_baseline` git worktree + `pytest` and a second integration-time `run_suite_check` `pytest`. To satisfy the measurable-reduction goal without weakening real-subprocess or `0.3s` stall-recovery coverage, `test_default_start_subcommand_inference` (which asserts only `returncode == 0` and `"Run ID:" in result.stdout`) passes `--prepare-only` (`2.75s -> 0.97s`), and `test_stall_timeout_and_resume_recovery` keeps default `validate=True` (`4.56s` vs `9.25s`, never passing `--no-validate` on `start` or `resume`).
    - `git diff f7f47486007d0525379f07dd06cd8aeeef2dfa7a..7167fdd3ce4e799f63ff153595386a7b0599162c -- tests/test_ipdrunner_runagy_shim.py` (`+57/-4` lines): adds `_cached_detect_host_capabilities` returning `HostSandboxCapabilities.from_dict(cached.to_dict())` and subcommand-guarded `--quiet` (excluding `status`, `report`, `stop`, `integrate`, `audit` and existing output-mode flags) inside `_run_driver_inproc`, passes `--prepare-only` on `test_default_start_subcommand_inference`, and keeps both real `runagy.py` subprocesses and `0.3s` stall recovery intact. Zero deleted tests or assertions and zero code-pinning checks.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-03`) and post-edit (`E-04`) `python3 -m pytest -m "" tests/test_codex_runipd.py` 0-failure pass outputs and wall-clock timings showing measurable reduction, plus `git diff tests/test_codex_runipd.py` confirming zero deleted tests or assertions, `register_process_tempdir`-backed git/plan templates with transient git lock filtering, `--retry-budget 0 --quiet` on the fault matrix with preserved retry recovery in `test_stall_timeout_preserves_thread_id_and_recovers_on_retry`, scoped `inproc_pinned_cli`/`start_suite_baseline`/worker-cached `detect_host_capabilities` excluding pinning and hardened-profile tests, and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`f7f47486007d0525379f07dd06cd8aeeef2dfa7a`, exit 0):
      `python3 -m pytest -m "" tests/test_codex_runipd.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `20 passed in 6.03s`
    - Post-edit timing (committed `7167fdd3ce4e799f63ff153595386a7b0599162c`, exit 0):
      `python3 -m pytest -m "" tests/test_codex_runipd.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `20 passed in 5.55s` (and `5.15s` when host load dropped to `1.29`, saving `0.88s` / `14.6%`; each of the 5 `test_fail_closed_refuses_finalization_across_fault_modes` cases dropped from `1.93s` over 3 attempts to `0.32s`-`0.97s` in 1 attempt).
    - `git diff f7f47486007d0525379f07dd06cd8aeeef2dfa7a..7167fdd3ce4e799f63ff153595386a7b0599162c -- tests/test_codex_runipd.py` (`+165/-12` lines): adds worker-cached `_get_codex_base_repo_template` and `_clone_cdx302_plan_repo` backed by `register_process_tempdir` with cache-reset callbacks and `shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid")`; passes `"--retry-budget", "0", "--quiet"` on `test_fail_closed_refuses_finalization_across_fault_modes` while preserving `--retry-budget 1` in `test_stall_timeout_preserves_thread_id_and_recovers_on_retry`; passes `"--quiet"` on `test_two_lane_offline_fake_codex_queue_executes_verifies_and_integrates`; adds scoped `autouse=True` class fixtures on `TestCodexTwoLaneEndToEndQueueAndPromptParity` and `TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding` entering `inproc_pinned_cli()`, patching `runner_shared.start_suite_baseline`, and patching both `hsp.detect_host_capabilities` and `codex_runner.detect_host_capabilities` with `_cached_detect_host_capabilities`, explicitly excluding `test_driver_begin_and_driver_finalize_use_pinned_module_argv` and `test_hardened_execution_profile_refusals_and_enforcement`. Zero deleted tests or assertions and zero code-pinning checks.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs:
    1. `agent_workflows/runners/oc.py::integrate_lane_branch` (`--op return-none`, selection `tests/test_oc_runipd.py`),
    2. `agent_workflows/runners/agy.py::render_agy_event` (`--op return-none`, selection `tests/test_ipdrunner_runagy_shim.py`), and
    3. `agent_workflows/runners/codex.py::run_codex_turn` (`--op raise`, selection `tests/test_codex_runipd.py`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-03` commit `git rev-parse HEAD`: `7167fdd3ce4e799f63ff153595386a7b0599162c` (committed via `aw commit 90quv-qem55 -- tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py tests/test_codex_runipd.py`).
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 25.79s`
      (An earlier attempt under 5.43 host load also passed all 3,893 tests with 0 failures in `53.43s` but tripped the 30.00s core wall-time budget; the retry above passed cleanly under budget at `25.79s`.)
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/runners/oc.py::integrate_lane_branch --op return-none --format json -- -n auto -m "" tests/test_oc_runipd.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7167fdd3ce4e799f63ff153595386a7b0599162c", "mutant_failing": 23, "newly_failing": ["tests.test_oc_runipd.FailClosedIntegrationGuardTests::test_a_real_git_local_changes_refusal_is_DEFERRED_not_recorded_merge_conflict", "tests.test_oc_runipd.FailClosedIntegrationGuardTests::test_dirty_overlapping_base_refuses_integration", "tests.test_oc_runipd.FailClosedIntegrationGuardTests::test_non_passing_gate_records_merge_conflict_main_pristine", "tests.test_oc_runipd.FailClosedIntegrationGuardTests::test_the_MEASURED_INCIDENT_is_now_SURVIVED_defer_then_integrate", "tests.test_oc_runipd.FailClosedIntegrationGuardTests::test_this_hosts_merge_subject_still_says_aw_oc_run", "tests.test_oc_runipd.HostIntegrateVerbTests::test_integrate_exit_contract_and_stream_routing_on_refusal_and_success", "tests.test_oc_runipd.HostIntegrateVerbTests::test_this_hosts_merge_subject_says_aw_oc_run", "tests.test_oc_runipd.HostResumeIntegratesInsteadOfDispatchingTests::test_a_bare_resume_merges_the_verified_lane_with_no_turn_and_no_new_lane", "tests.test_oc_runipd.HostResumeIntegratesInsteadOfDispatchingTests::test_with_the_FLAG_PASSED_the_item_is_integrated_rather_than_requeued", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_a_real_git_local_changes_refusal_is_DEFERRED_not_recorded_merge_conflict", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case1_deferred_reattempt_close_reaches_done_and_main_clean", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case2_deferred_reattempt_failure_arm_leaves_main_clean", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case3_deferred_reattempt_no_double_close_when_already_closed", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4_race_rebuilds_on_new_tip_and_preserves_peer_commit", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4b_record_only_raced_arm_fails_to_land_close", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_dirty_overlapping_base_refuses_integration", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_non_passing_gate_records_merge_conflict_main_pristine", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_the_MEASURED_INCIDENT_is_now_SURVIVED_defer_then_integrate", "tests.test_oc_runipd.TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_this_hosts_merge_subject_still_says_aw_oc_run", "tests.test_oc_runipd.WorktreeIsolationTests::test_integration_gate_suite_check_runs_in_primary_checkout"], "newly_failing_total": 23, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_oc_runipd.py"], "target": "agent_workflows/runners/oc.py::integrate_lane_branch", "verdict": "killed", "wall_s": 157.9}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/runners/agy.py::render_agy_event --op return-none --format json -- -n auto -m "" tests/test_ipdrunner_runagy_shim.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7167fdd3ce4e799f63ff153595386a7b0599162c", "mutant_failing": 10, "newly_failing": ["tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_a_read_is_suppressed_at_the_default_tier_and_shown_at_v", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_a_target_file_renders_repo_relative_not_as_a_bare_basename", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_an_agy_edit_line_carries_no_diff_stats_because_the_host_emits_none", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_edit_file_and_write_file_with_path_render_shared_prefix", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_render_init", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_render_result_failure", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_render_result_success", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_render_tool_step_active_and_done", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_the_old_two_argument_call_signature_still_works", "tests.test_ipdrunner_runagy_shim.AgyEventRenderTests::test_the_subagent_line_uses_the_shared_prefix"], "newly_failing_total": 10, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ipdrunner_runagy_shim.py"], "target": "agent_workflows/runners/agy.py::render_agy_event", "verdict": "killed", "wall_s": 73.21}`
    - Mutation probe 3 (`python3 tools/mutation_probe.py agent_workflows/runners/codex.py::run_codex_turn --op raise --format json -- -n auto -m "" tests/test_codex_runipd.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7167fdd3ce4e799f63ff153595386a7b0599162c", "mutant_failing": 13, "newly_failing": ["tests.test_codex_runipd.TestCodexContainmentSandboxingSessionIsolationAndRedaction::test_cross_worktree_resume_refused_before_subprocess_launch", "tests.test_codex_runipd.TestCodexContainmentSandboxingSessionIsolationAndRedaction::test_default_sandboxing_opt_in_dangerous_and_verifier_isolation", "tests.test_codex_runipd.TestCodexContainmentSandboxingSessionIsolationAndRedaction::test_openai_api_key_and_codex_access_token_redacted_everywhere", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_fail_closed_refuses_finalization_across_fault_modes[error_exit_0-error]", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_fail_closed_refuses_finalization_across_fault_modes[malformed_terminal-malformed_stream]", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_fail_closed_refuses_finalization_across_fault_modes[missing_terminal-missing_terminal]", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_fail_closed_refuses_finalization_across_fault_modes[nonzero_exit-nonzero_exit]", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_fail_closed_refuses_finalization_across_fault_modes[turn_failed-turn_failed]", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_observe_host_model_and_classify_model_unavailable", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_over_200kib_prompt_is_bounded_under_64kib_and_cleaned_up_in_finally", "tests.test_codex_runipd.TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding::test_stall_timeout_preserves_thread_id_and_recovers_on_retry", "tests.test_codex_runipd.TestCodexTwoLaneEndToEndQueueAndPromptParity::test_main_prompt_audit_verify_only_add_dir_and_bare_continue_refusal", "tests.test_codex_runipd.TestCodexTwoLaneEndToEndQueueAndPromptParity::test_two_lane_offline_fake_codex_queue_executes_verifies_and_integrates"], "newly_failing_total": 13, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_codex_runipd.py"], "target": "agent_workflows/runners/codex.py::run_codex_turn", "verdict": "killed", "wall_s": 50.62}`
    - All three probes match `"head": "7167fdd3ce4e799f63ff153595386a7b0599162c"`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0` (23, 10, 13).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 90quv-qem55 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 90quv-qem55 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 90quv-qem55 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

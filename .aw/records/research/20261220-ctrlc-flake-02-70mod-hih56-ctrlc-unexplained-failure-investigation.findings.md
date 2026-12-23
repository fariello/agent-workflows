---
id: 70mod-hih56
status: todo
---
<!-- aw-managed: metadata lives in .aw/records/meta/70mod-hih56.jsonl; use `aw show 70mod-hih56`; agents read .aw/AGENT_QUICKSTART.md -->
# Findings: Thorough-suite reproduction, cross-test audit, and signal-delivery diagnosis for `80kew-baq48`

## Scope and context

This record documents the E-01 investigation executed under Implementation Plan Document (IPD) `44zim-yac98` (Set `ctrlc-flake`, Order 02) for backlog item `80kew-baq48`. Backlog item `80kew-baq48` tracks the unexplained failure of `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]` recorded once in executed plan `39zuj-qah75`, after prior plan `62qez-yen27` (findings `73bus-wuy35`) added stage diagnostics and widened five test-harness waits to `60.0 s` without reproducing the failure.

Path redaction note: absolute local paths and user-specific temporary directory paths in pasted output below are replaced with repository-relative paths, `<repo>`, or `<tmp>`.

```mermaid
flowchart TD
    A["Part (a): 5-seed thorough-suite -n auto slice"] --> B["Part (b): Pre-62qez-yen27 10.0 s bounds under contention"]
    B --> C["Part (c): Injected non-main-thread first-SIGINT probe"]
    C --> D["Part (d): Cross-test global-state audit across tests/"]
    D --> E{"Uninjected failure in (a) or (b)?"}
    E -->|"No (0 failures in target test)"| F["Outcome: not reproduced (preventive hardening in E-02/E-03)"]
```

## Shared-machine preconditions

Before part (a), `git status --short tests/` confirmed no temporary test copy existed under `tests/` (empty output, `rc=0`). Every load-generating command in parts (a) and (b) ran sequentially, one at a time, and started only when the 1-minute load average from `/proc/loadavg` was below half of `nproc` (`6.0` on this 12-CPU host). Whenever the 1-minute load average was `>= 6.0`, the runner paused 300 seconds and re-checked before proceeding.

## Part (a): Multi-file `-n auto` thorough slice (5 explicit seeds)

### Collection confirmation

Command:

```sh
AW_TEST_TIER=thorough python3 -m pytest --co tests/test_ctrlc_prompt_injection.py
echo rc=$?
```

Result excerpt confirming `test_consecutive_injections_in_one_attempt_both_hosts[oc]` (and `[agy]`) is collected under `AW_TEST_TIER=thorough`:

```text
tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]
tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[agy]
...
24/26 tests collected (2 deselected) in 0.37s
rc=0
```

### Five sequential seeded multi-file `-n auto` runs

Command (run 5 times sequentially with fresh explicit integer seeds `2026122201` through `2026122205`):

```sh
AW_TEST_TIER=thorough python3 -m pytest -p randomly --randomly-seed=<seed> \
  tests/test_ctrlc_prompt_injection.py \
  tests/test_runner_stop_after_set.py \
  tests/test_runner_stop_escalation.py \
  tests/test_runner_stop_interactive.py \
  tests/test_runner_stop_triggers_e2e.py \
  tests/test_interrupt_tty_wedge.py \
  tests/test_interrupt_reconcile.py \
  tests/test_ctrlc_worktree_cleanup_ux.py \
  tests/test_adhoc_prompt_runner.py \
  tests/test_statusline_behavior.py \
  tests/test_pwatch_signal_exit.py \
  tests/test_runners_monitor.py \
  tests/test_oc_runipd.py \
  tests/test_agy_runipd_cli.py \
  tests/test_stall_progress_agy.py \
  tests/test_metadata_single_owner.py \
  tests/test_readers_gate_cache_parity.py \
  tests/test_install_migrate_prompt.py
echo rc=$?
```

Results (0 failures in `tests/test_ctrlc_prompt_injection.py` across all 5 runs and all 5 same-seed reruns; 1 deterministic pre-existing failure in `tests/test_oc_runipd.py` in every run):

| Run | Pre-run `/proc/loadavg` | `nproc` | `pgrep -u "$USER" -fc pytest` | Seed | Summary line | Exit code |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `1.37 1.95 2.13 2/933 4097522` | 12 | 3 | `2026122201` | `1 failed, 508 passed in 33.73s` | `rc=1` |
| 1 (rerun) | `3.33 2.39 2.27 1/933 4110554` | 12 | 3 | `2026122201` | `1 failed, 508 passed in 28.63s` | `rc=1` |
| 2 | `4.33 2.74 2.39 2/951 4123512` | 12 | 3 | `2026122202` | `1 failed, 508 passed in 30.44s` | `rc=1` |
| 2 (rerun) | `5.06 3.08 2.52 1/940 4136363` | 12 | 3 | `2026122202` | `1 failed, 508 passed in 30.23s` | `rc=1` |
| 3 | `5.68 3.50 2.68 1/942 4149182` | 12 | 3 | `2026122203` | `1 failed, 508 passed in 29.75s` | `rc=1` |
| 3 (rerun) | `7.56 4.15 2.92 1/940 4162148` (waited 300s) -> `1.21 2.41 2.49 1/938 4165676` | 12 | 3 | `2026122203` | `1 failed, 508 passed in 30.45s` | `rc=1` |
| 4 | `2.98 2.74 2.61 1/943 4178643` | 12 | 3 | `2026122204` | `1 failed, 508 passed in 34.00s` | `rc=1` |
| 4 (rerun) | `5.87 3.49 2.86 1/935 4191617` | 12 | 3 | `2026122204` | `1 failed, 508 passed in 30.06s` | `rc=1` |
| 5 | `6.01 3.76 2.97 2/936 10942` (waited 300s) -> `1.02 2.12 2.47 1/931 14764` | 12 | 3 | `2026122205` | `1 failed, 508 passed in 30.60s` | `rc=1` |
| 5 (rerun) | `4.06 2.74 2.67 1/936 27589` | 12 | 3 | `2026122205` | `1 failed, 508 passed in 30.56s` | `rc=1` |

Failing node in all 10 runs (unrelated pre-existing regression on `main`, tracked by open backlog item `87bij-cif36`, introduced by commit `3f0187928` in `agent_workflows/runner_shared.py::retry_deferred_integrations`):

```text
FAILED tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4b_record_only_raced_arm_fails_to_land_close
```

Every test in `tests/test_ctrlc_prompt_injection.py` (including `test_consecutive_injections_in_one_attempt_both_hosts[oc]` and `[agy]`) passed in all 10 runs. Note: `-n auto --dist=worksteal` assigns tests to workers dynamically, so passing reruns do not by themselves rule out rare scheduling or concurrency effects.

## Part (b): Pre-`62qez-yen27` 10.0 s-bound contention probe

In a temporary uncommitted copy `tests/test_ctrlc_prompt_injection_pre62_tmp.py`, `test_consecutive_injections_in_one_attempt_both_hosts` was restored to its pre-`62qez-yen27` bounds (`stall_timeout=10.0`, `timeout=10.0` on `wait_ready_1` and `wait_ready_2`, `FAKE_WAIT_FOR_FILE_TIMEOUT="15.0"`, and `sig_thread.join(timeout=5.0)`) while keeping the `62qez-yen27` E-01 stage diagnostics intact.

### Part (b)(i): Three multi-file `-n auto` seeded runs (`AW_TEST_TIER=thorough`)

Command: same 18-file `-n auto` command as part (a), substituting `tests/test_ctrlc_prompt_injection_pre62_tmp.py` for `tests/test_ctrlc_prompt_injection.py`, with seeds `2026122211`, `2026122212`, and `2026122213`.

| Run | Pre-run `/proc/loadavg` | `nproc` | `pgrep -u "$USER" -fc pytest` | Seed | Summary line | Exit code |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `3.82 2.98 2.76 8/933 40793` | 12 | 3 | `2026122211` | `1 failed, 508 passed in 29.05s` | `rc=1` |
| 2 | `5.83 3.49 2.93 2/939 53704` | 12 | 3 | `2026122212` | `1 failed, 508 passed in 29.11s` | `rc=1` |
| 3 | `6.17 3.80 3.06 3/934 66588` (waited 300s) -> `0.66 1.99 2.48 1/927 70374` | 12 | 3 | `2026122213` | `1 failed, 508 passed in 29.89s` | `rc=1` |

In all 3 runs, the sole failure was the same unrelated pre-existing `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree.test_case4b_record_only_raced_arm_fails_to_land_close` (`87bij-cif36`). All 24 tests in `tests/test_ctrlc_prompt_injection_pre62_tmp.py` passed in every run (0 failures in the target test).

### Part (b)(ii): Ten concurrent `nice -n 19` copies alongside 12 CPU busy loops

Pre-run host load check:

```text
loadavg: 3.71 2.66 2.69 1/933 83213
nproc: 12
pgrep -u "$USER" -fc pytest: 3
```

Command (inside one subshell starting with `trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null' EXIT`, alongside 12 `nice -n 19 timeout 120 python3 -c "while True: pass" &` loops):

```sh
nice -n 19 python3 -m pytest -o addopts="" -p no:randomly -q \
  tests/test_ctrlc_prompt_injection_pre62_tmp.py \
  -k "test_consecutive_injections_in_one_attempt_both_hosts and oc"
```

Results (10 of 10 passed, 0 failures, `subshell_rc=0`):

```text
copy 1: 1 passed, 25 deselected in 4.76s | rc=0
copy 2: 1 passed, 25 deselected in 4.40s | rc=0
copy 3: 1 passed, 25 deselected in 4.88s | rc=0
copy 4: 1 passed, 25 deselected in 4.58s | rc=0
copy 5: 1 passed, 25 deselected in 4.52s | rc=0
copy 6: 1 passed, 25 deselected in 4.43s | rc=0
copy 7: 1 passed, 25 deselected in 4.38s | rc=0
copy 8: 1 passed, 25 deselected in 5.14s | rc=0
copy 9: 1 passed, 25 deselected in 4.71s | rc=0
copy 10: 1 passed, 25 deselected in 4.50s | rc=0
subshell_rc=0
```

Post-run cleanup verification:

- `rm -f tests/test_ctrlc_prompt_injection_pre62_tmp.py` followed by `git status --short tests/` returned empty output (`rc=0`), confirming the temporary copy is deleted.
- `exec pgrep -u "$USER" -fc "while True: pass"` output `0` with exit code `1`, confirming zero busy loops remain.

## Part (c): Non-main-thread first-`SIGINT` characterization

In a temporary uncommitted copy `tests/test_ctrlc_prompt_injection_sig1_tmp.py`, `test_consecutive_injections_in_one_attempt_both_hosts` was modified to deliver the first `SIGINT` to `sig_thread` via `signal.pthread_kill(threading.get_ident(), signal.SIGINT)` while keeping `wait_ready_1` at `10.0 s` and shortening `wait_ready_2`, `stall_timeout`, and `FAKE_WAIT_FOR_FILE_TIMEOUT` to `2.0 s` (and `sig_thread.join` to `5.0 s`).

Command:

```sh
python3 -m pytest -o addopts="" -p no:randomly \
  tests/test_ctrlc_prompt_injection_sig1_tmp.py \
  -k "test_consecutive_injections_in_one_attempt_both_hosts and oc"
echo rc=$?
```

Result (`1 failed, 25 deselected in 7.91s`, `rc=1`):

```text
AssertionError: signal stage failed: host=oc sig_thread_alive=False signal_stages=[('wait_ready_1', True, 0.608), ('wait_ready_2', False, 2.01)] READY_1=True READY_2=True events=['ipd-started', 'clean-base-warning', 'tool-identity-verified', 'worktree-allocated', 'receipt-lane-recorded', 'lane-inputs-materialized', 'suite-baseline-unavailable', 'host-permission-posture', 'operator-prompt-injected', 'operator-prompt-inject-started', 'host-permission-posture', 'operator-prompt-inject-finished', 'worktree-preserved', 'ipd-stalled', 'ipd-turn-retry'] operator_prompt_injected_stopped_at_checkpoint=[True]
```

Captured stderr showed invocation 2 stalled after `sig_thread` exited on `wait_ready_2` timeout:

```text
✗ IPD 01/1 42fok-bap13 stalled (no output for 2s); turn terminated
```

Mechanism demonstrated: when `SIGINT` #1 lands on a non-main thread, the main thread remains blocked in `agent_workflows/runner_shutdown.py::iter_process_stdout` until the child process emits a line or its `wait_for_file` timeout expires (`2.0 s`). Because `sig_thread` begins `wait_ready_2` immediately after sending `SIGINT` #1 using the same ceiling (`2.0 s` here, `10.0 s` pre-`62qez-yen27`, `60.0 s` post-`62qez-yen27`), `wait_ready_2` expires (`2.01 s`) before invocation 2 starts and emits `READY_2`. Invocation 2 then stalls waiting for `SIGINT` #2.

Post-run cleanup verification: `rm -f tests/test_ctrlc_prompt_injection_sig1_tmp.py` followed by `git status --short tests/` returned empty output (`rc=0`), confirming the temporary copy is deleted.

Note: this probe uses injected non-main-thread delivery (`signal.pthread_kill`) and characterizes the mechanism; it does not count as a reproduction of `39zuj-qah75`.

## Part (d): Cross-test global-state audit

An Abstract Syntax Tree (AST) and grep audit scanned all files under `tests/` for mutations to `AW_NONINTERACTIVE`, `CI`, `OPENCODE_CONFIG_CONTENT`, `signal.SIGINT`, `agent_workflows/runner_stop.py` module globals, `agent_workflows/runner_shutdown.py::_LIVE_CHILDREN`, and `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE` lacking `try`/`finally` or `mock.patch`/`monkeypatch` restoration.

| Target | Audit result | Details |
| --- | --- | --- |
| `AW_NONINTERACTIVE` | Zero unleaked mutations | Every mutating test (`tests/test_install_migrate_prompt.py::_run_cli_inproc`, `tests/test_metadata_single_owner.py::_run_cli`, `tests/test_readers_gate_cache_parity.py::_run_cli_in_repo`, `tests/test_migrate_cli.py::_run_cli_inproc`, `tests/test_agent_turn_noninteractive_pty.py`, `tests/test_interrupt_tty_wedge.py::_CleanEnv`) restores `os.environ` via `try`/`finally`, `mock.patch.dict`, or `monkeypatch`. Note: `conftest.py` clears `AW_NONINTERACTIVE` only at import time, not per test in `conftest.py::_restore_home_sandbox`. |
| `CI` | Zero unleaked mutations | Every mutating test (`tests/test_install_migrate_prompt.py`, `tests/test_migrate_cli.py`, `tests/test_xdist_auto_workers.py`, `tests/test_interrupt_tty_wedge.py::_CleanEnv`) restores `os.environ` via `try`/`finally`, `mock.patch.dict`, or `monkeypatch`. |
| `OPENCODE_CONFIG_CONTENT` | Zero unleaked mutations | `tests/test_non_isolated_permission_posture.py` wraps its mutation in `mock.patch.dict(os.environ)`. |
| `signal.SIGINT` and `runner_stop` globals | Two unrestored test-helper mutations found | (1) `tests/test_interrupt_tty_wedge.py::HandlerDoesNotBlockTests._sigint_handler` calls `agent_workflows/runner_stop.py::install_stop_signal_handlers` across four test methods without restoring `signal.SIGINT`, `signal.SIGTERM`, `runner_stop._HANDLER_RUN_DIR`, or `runner_stop._SIGINT_PRESSES` in teardown. (2) `tests/test_runner_stop_escalation.py::test_a10_unsupported_signal_triggers_fail_loudly_from_worker_thread_and_oserror` leaves `runner_stop._HANDLER_RUN_DIR` set to `tmp_path` after calling `install_stop_signal_handlers` (though `SIGINT`/`SIGTERM` handlers themselves are not replaced). Neither causes a failure in `tests/test_ctrlc_prompt_injection.py` because `tests/test_ctrlc_prompt_injection.py::_reset_stop_globals` resets `runner_stop` state and each live test installs its own handlers, but `tests/test_interrupt_tty_wedge.py` can leak live signal handlers into other unrelated tests in the same worker. |
| `runner_shutdown._LIVE_CHILDREN` | Zero unleaked mutations | WeakSet accessed through `agent_workflows/runner_shutdown.py::track_child`; no test mutates `_LIVE_CHILDREN` directly without cleanup. |
| `render_stream._ACTIVE_STATUSLINE` | Zero unleaked mutations | `tests/test_statusline_behavior.py` exercises `_ACTIVE_STATUSLINE` exclusively inside `with sl:` context managers that clear it in `__exit__`. |

## Conclusion

Outcome: **`not reproduced`**.

Zero uninjected failures of `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts` occurred across all 10 thorough-slice runs in part (a), all 3 pre-`62qez-yen27` thorough-slice runs in part (b)(i), and all 10 concurrent CPU-contended copies in part (b)(ii). Part (c) uses injected non-main-thread `SIGINT` delivery and characterizes a demonstrated failure mechanism; it does not count as a reproduction.

The historical failure recorded in executed plan `39zuj-qah75` remains unexplained. The changes implemented in E-02 (masking `SIGINT` and `SIGTERM` in the seven runner turn-supervision daemon threads) and E-03 (hardening `tests/test_ctrlc_prompt_injection.py` against test-harness races and ambient `AW_NONINTERACTIVE`/`CI` bleed) are preventive hardening for demonstrated mechanisms, not a proven fix for the historical `39zuj-qah75` failure. Per E-06 and `OQ-02`, a `blocked` release-blocking successor backlog item must preserve the `next` (`2.0.0`, `60zop-sep21`) release gate for maintainer decision.

## Applied branch and edited modules (E-02)

- **Applied branch:** Preventive hardening (`not reproduced`; Branch A runner defect fix not triggered because E-01 recorded zero uninjected failures of `test_consecutive_injections_in_one_attempt_both_hosts`).
- **Pre-edit POSIX subprocess audit:** Verified `_run()` in all seven runner turn-supervision daemon threads (`BudgetBreachWatch`, `ForceStopWatch`, `InjectWindDownWatch`, `EscalationWatch`, `StallWatchdog`, `ProgressPoller`, and `TurnBoundWatch`); none spawns a child subprocess on POSIX, so blocking `SIGINT` and `SIGTERM` in those threads cannot propagate a blocked signal mask to child processes on POSIX.
- **Edited production modules:**
  - `agent_workflows/runner_stop.py`: added `block_stop_signals_in_worker_thread()` (exported in `__all__`, safe no-op returning an empty `frozenset` on the main thread or when `signal.pthread_sigmask` / `signal.SIG_BLOCK` is absent) and called it at the entry of `BudgetBreachWatch._run`, `ForceStopWatch._run`, `InjectWindDownWatch._run`, and `EscalationWatch._run`.
  - `agent_workflows/runner_shared.py`: called `runner_stop.block_stop_signals_in_worker_thread()` at the entry of `StallWatchdog._run`.
  - `agent_workflows/stall_progress.py`: called `runner_stop.block_stop_signals_in_worker_thread()` at the entry of `ProgressPoller._run`.
  - `agent_workflows/lane_containment.py`: called `runner_stop.block_stop_signals_in_worker_thread()` at the entry of `TurnBoundWatch._run`.
- **Unmodified optional Branch A modules (to acknowledge at finalize):** `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runner_shutdown.py`.

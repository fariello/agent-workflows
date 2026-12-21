---
id: 73bus-wuy35
status: todo
---
<!-- aw-managed: metadata lives in .aw/records/meta/73bus-wuy35.jsonl; use `aw show 73bus-wuy35`; agents read .aw/AGENT_QUICKSTART.md -->
# Findings: Reproduction attempts and diagnosis for the intermittent `oc` failure of `test_consecutive_injections_in_one_attempt_both_hosts`

## Scope and context

This record documents the reproduction matrix and diagnosis performed under Implementation Plan Document (IPD) `62qez-yen27` for backlog item `93xif-jut10`. Executed plan `39zuj-qah75` recorded one failure of `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]` during a full test-suite run (`1 failed, 4868 passed, 1 skipped`), followed by a pass in isolation (`24 passed`) and a clean second full-suite run (`4869 passed, 1 skipped`).

All runs below executed on the E-01 revision of `tests/test_ctrlc_prompt_injection.py`, where `test_consecutive_injections_in_one_attempt_both_hosts` records both wait stages (`wait_ready_1` and `wait_ready_2`), their elapsed wait times, the presence of `READY_1` and `READY_2`, the event names from `run_dir / "events.jsonl"`, and `stopped_at_checkpoint` for every `operator-prompt-injected` event.

Path redaction note: absolute local paths and user-specific temporary directory paths in pasted output below are replaced with `<repo>` or `<tmp>`.

## Reproduction matrix (E-02)

Parts (a) through (e) ran sequentially, one part at a time, under the shared-machine load rules (12 CPUs, load threshold below 6.0).

### Part (a): Isolation (20 sequential runs)

Command (run 20 times in a loop):

```sh
python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"
```

Results (20 of 20 passed, 0 failures):

```text
run 1: 2 passed in 3.03s | rc=0
run 2: 2 passed in 2.14s | rc=0
run 3: 2 passed in 2.17s | rc=0
run 4: 2 passed in 2.03s | rc=0
run 5: 2 passed in 2.14s | rc=0
run 6: 2 passed in 2.19s | rc=0
run 7: 2 passed in 2.05s | rc=0
run 8: 2 passed in 3.42s | rc=0
run 9: 2 passed in 2.25s | rc=0
run 10: 2 passed in 2.02s | rc=0
run 11: 2 passed in 2.27s | rc=0
run 12: 2 passed in 1.97s | rc=0
run 13: 2 passed in 3.38s | rc=0
run 14: 2 passed in 3.29s | rc=0
run 15: 2 passed in 2.22s | rc=0
run 16: 2 passed in 2.14s | rc=0
run 17: 2 passed in 2.34s | rc=0
run 18: 2 passed in 2.36s | rc=0
run 19: 2 passed in 2.23s | rc=0
run 20: 2 passed in 2.15s | rc=0
```

### Part (b): CPU load (12 busy loops + 12 concurrent copies)

Pre-run host load check (`cat /proc/loadavg`, `nproc`, `pgrep -u "$USER" -fc pytest`):

```text
loadavg: 1.56 1.77 2.17 6/958 3234932
nproc: 12
pgrep -u "$USER" -fc pytest: 2
```

The 1-minute load average (1.56) was below half of `nproc` (6.0).

Command (run inside a subshell with `trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null' EXIT`, 12 `nice -n 19 timeout 120 python3 -c "while True: pass" &` loops, and 12 concurrent `nice -n 19` pytest copies):

```sh
nice -n 19 python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"
```

Results (12 of 12 passed, 0 failures):

```text
subshell_rc=0
copy 1: 2 passed in 7.37s | rc=0
copy 2: 2 passed in 8.04s | rc=0
copy 3: 2 passed in 7.61s | rc=0
copy 4: 2 passed in 7.84s | rc=0
copy 5: 2 passed in 7.40s | rc=0
copy 6: 2 passed in 6.22s | rc=0
copy 7: 2 passed in 6.28s | rc=0
copy 8: 2 passed in 8.20s | rc=0
copy 9: 2 passed in 7.70s | rc=0
copy 10: 2 passed in 7.57s | rc=0
copy 11: 2 passed in 7.57s | rc=0
copy 12: 2 passed in 6.43s | rc=0
```

Post-run busy-loop check (`exec pgrep -u "$USER" -fc "while True: pass"`, using `exec` so the shell wrapper does not match its own command string):

```text
0
```

### Part (c): Order randomization (seeds 1 to 10)

Command (run for seeds 1 through 10):

```sh
python3 -m pytest -o addopts="" -q -p randomly --randomly-seed=<n> tests/test_ctrlc_prompt_injection.py
```

Results (10 of 10 passed, 0 failures):

```text
seed 1: 24 passed in 6.74s | rc=0
seed 2: 24 passed in 6.48s | rc=0
seed 3: 24 passed in 6.54s | rc=0
seed 4: 24 passed in 7.03s | rc=0
seed 5: 24 passed in 9.53s | rc=0
seed 6: 24 passed in 8.03s | rc=0
seed 7: 24 passed in 7.68s | rc=0
seed 8: 24 passed in 6.85s | rc=0
seed 9: 24 passed in 6.95s | rc=0
seed 10: 24 passed in 7.58s | rc=0
```

### Part (d): Full core suite (5 seeded runs)

Pre-run `git status --short tests/` confirmed no temporary test copy existed:

```text
 M tests/test_ctrlc_prompt_injection.py
```

Repository note: commit `7a595e302` (plan `69xih-roh83`, Set `corebudget`) replaced module-level `pytestmark = pytest.mark.core` in `tests/test_ctrlc_prompt_injection.py` with per-test `@pytest.mark.core` markers on 8 unit tests, moving `test_consecutive_injections_in_one_attempt_both_hosts` out of the core tier. Core-tier runs below therefore execute 8 unit tests from `tests/test_ctrlc_prompt_injection.py` and do not run `test_consecutive_injections_in_one_attempt_both_hosts`.

Command (run 5 times sequentially with an explicit seed per run):

```sh
env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest -p randomly --randomly-seed=<seed>
```

Results (5 of 5 passed, 0 failures, 0 core wall-time budget overruns):

| Run | Pre-run `/proc/loadavg` | `nproc` | `pgrep -u "$USER" -fc pytest` | Chosen seed | Result line | Exit code |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `1.95 2.34 2.36 1/958 3249670` | 12 | 3 | `1797812303` | `3619 passed, 1 skipped, 7 warnings in 21.83s` | `rc=0` |
| 2 | `2.36 2.43 2.39 4/951 3257670` | 12 | 3 | `1797812348` | `3619 passed, 1 skipped, 7 warnings in 21.23s` | `rc=0` |
| 3 | `4.78 3.02 2.59 2/958 3265310` | 12 | 3 | `1797812371` | `3619 passed, 1 skipped, 7 warnings in 20.68s` | `rc=0` |
| 4 | `5.49 3.29 2.69 3/993 3273025` | 12 | 3 | `1797812393` | `3619 passed, 1 skipped, 7 warnings in 20.69s` | `rc=0` |
| 5 | `6.16 3.58 2.80 1/956 3280663` (waited 5m) -> `0.52 1.75 2.21 1/950 3284103` | 12 | 3 | `1797812716` | `3619 passed, 1 skipped, 7 warnings in 23.45s` | `rc=0` |

### Part (e): Slow-host bound characterization (`FAKE_START_DELAY` 3, 6, and 11 s)

In a temporary uncommitted copy `tests/test_ctrlc_prompt_injection_e02e_tmp.py` (deleted immediately after the runs), `time.sleep(float(os.environ.get("FAKE_START_DELAY", "0")))` was inserted directly after `host = os.environ["FAKE_HOST"]` in `_FAKE_HOST_SCRIPT`.

Command:

```sh
FAKE_START_DELAY=<delay> python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection_e02e_tmp.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]"
```

Results:

- `FAKE_START_DELAY=3`: `1 passed in 10.69s`, `rc=0`.
- `FAKE_START_DELAY=6`: `1 passed in 20.15s`, `rc=0`.
- `FAKE_START_DELAY=11`: `1 failed in 11.11s`, `rc=1`.

E-01 failure message for `FAKE_START_DELAY=11` (fixture test ID in stderr redacted from the synthetic test plan string; absolute local paths replaced with `<tmp>`):

```text
AssertionError: signal stage failed: host=oc sig_thread_alive=False signal_stages=[('wait_ready_1', False, 10.009)] READY_1=False READY_2=False events=['ipd-started', 'clean-base-warning', 'tool-identity-verified', 'worktree-allocated', 'receipt-lane-recorded', 'lane-inputs-materialized', 'suite-baseline-unavailable', 'host-permission-posture', 'worktree-preserved', 'ipd-stalled', 'ipd-turn-retry'] operator_prompt_injected_stopped_at_checkpoint=[]
```

Captured stderr showed the runner's 10 s `stall_timeout` also fired:

```text
✗ IPD 01/1 <fixture-id> stalled (no output for 10s); turn terminated
```

Bounds that expired at `FAKE_START_DELAY=11`: the first `_wait_until` (`wait_ready_1`, 10.009 s against the 10.0 s limit) and the runner's `stall_timeout` (10.0 s, emitting `ipd-stalled`). The fake host was terminated before writing `READY_1` or its invocation record.

Post-run `git status --short tests/` confirmed the temporary copy was deleted:

```text
 M tests/test_ctrlc_prompt_injection.py
```

## Conclusion

Outcome: **not reproduced**.

Zero failures occurred across parts (a), (b), (c), and (d) (which inject no artificial delay). The failure in part (e) at `FAKE_START_DELAY=11` is caused by the injected 11 s delay and does not count as a reproduction. The cause of the failure recorded in executed plan `39zuj-qah75` remains unknown. Finding F-04 and part (e) demonstrate only a possible failure mechanism (a slow host start exceeding the 10.0 s test-harness wait and `stall_timeout` bounds).

## Applied change and wall-time analysis (E-03)

- **Applied branch:** Branch B (test-harness liveness ceiling of 60.0 s), selected by the maintainer's resolution of `OQ-02` in plan `62qez-yen27` after the E-02 outcome "not reproduced".
- **Scope and honesty:** This change is a mitigation of a possible mechanism (F-04), not a fix of the recorded failure. The cause of the recorded failure in `39zuj-qah75` remains unknown. Per `OQ-02` and E-06, a new open release-blocking bug retains the `blocks_release: next` gate for the unexplained failure.
- **Worst-case hung-run wall time vs. `conftest.py::_DEFAULT_TEST_WALL_TIMEOUT` (240.0 s):** With `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` applied to all five bounds F-05 lists (`wait_ready_1`, `wait_ready_2`, `sig_thread.join`, `stall_timeout`, and the fake host's `wait_for_file` in mode `two_injections`):
  - Invocation 1 can spend up to 60.0 s starting before emitting `READY_1` (which resets `StallWatchdog`), and then up to 60.0 s silent while waiting for `TRIGGER_CHECKPOINT_1` (`stall_timeout` and `wait_for_file` run concurrently): up to 120.0 s.
  - Invocation 2 can similarly spend up to 60.0 s starting before `READY_2` and up to 60.0 s silent waiting for `TRIGGER_CHECKPOINT_2`: up to 120.0 s.
  - Invocation 3 can spend up to 60.0 s silent before `stall_timeout` fires: up to 60.0 s.
  - After `_run_execute_item_with_real_binding` returns, `sig_thread.join(timeout=60.0)` can block for up to 60.0 s if `sig_thread` is still inside a wait.
  - Total worst-case wall time of a fully hung run: **360.0 s**, which exceeds `conftest.py::_DEFAULT_TEST_WALL_TIMEOUT` (240.0 s).
  - Mitigation for diagnosability: `test_consecutive_injections_in_one_attempt_both_hosts` (and its E-04 slow-start regression test) carry `@pytest.mark.timeout(60, wall=390)` (360.0 s worst case plus 30.0 s margin), keeping the 60 s CPU budget unchanged while raising only the wall ceiling so a hung run terminates with the E-01 diagnostic assertion rather than the hang-guard message.

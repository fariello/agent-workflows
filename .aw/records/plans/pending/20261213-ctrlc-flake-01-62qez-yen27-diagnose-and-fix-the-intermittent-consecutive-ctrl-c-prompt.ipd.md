---
id: 62qez-yen27
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/62qez-yen27.jsonl; use `aw show 62qez-yen27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Diagnose and fix the intermittent consecutive Ctrl-C prompt injection test failure

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Find out why `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]` failed once in a full-suite run, then remove the failure mechanism that the diagnosis identifies, in the test or in the runner, without weakening any assertion. If the failure is not reproduced, the change removes only a demonstrated possible mechanism (F-04). That change is a mitigation, not a proven fix of the recorded failure, and every record this plan writes must say so. The user decided in `OQ-02` that a new bug must retain the release gate for the unexplained failure before this plan is finalized. Executed plan `39zuj-qah75` recorded the failure (`1 failed, 4868 passed, 1 skipped`), a pass in isolation (`24 passed`), and a clean second suite run (`4869 passed, 1 skipped`). The cause is unknown. This plan graduates backlog item `93xif-jut10` (work kind `bug`) and carries its release gate (`blocks_release: next`).

The test drives a real runner turn against a fake host process. It sends two Ctrl-C signals (SIGINT), answers the interactive menu with option `5` ("send prompt to current turn") each time, and checks that the runner resumes the same host session twice in one attempt. A failure can come from the runner (a lost or misrouted injection) or from the test harness (a fixed wall-clock bound that a slow, loaded host exceeds). The recorded evidence does not say which assertion failed, so the first step makes the test name the failing stage.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Make the failure diagnosable

- [x] E-01 In `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts`, make every failure name the stage that went wrong. (1) Change the inner `_signal_twice` helper so it records, for each of its two waits, whether the wait succeeded and how long it took (for example in a list `signal_stages` of `(stage, ok, seconds)` tuples), instead of silently skipping `os.kill` when `_wait_until` returns `False`. (2) After `sig_thread.join(timeout=5.0)`, assert first that `sig_thread` is no longer alive and that both stages succeeded, with an assertion message that names the stage, its wait time, whether `READY_1` or `READY_2` exists under `fake_state`, the `event` names read from `run_dir / "events.jsonl"`, and the `stopped_at_checkpoint` value of each `operator-prompt-injected` event. (3) Add an assertion message to `assert len(invocations) == 3` that lists each invocation's `index` and `session_flag` and the captured menu output (`out_stream.getvalue()`, last 2000 characters). Keep every existing assertion and its expected value unchanged: this step adds information to a failure and must not make any failing condition pass.
  - Depends on: none
  - Expected outcome: The test passes unchanged on a healthy run. When either SIGINT is never sent, or the host is invoked fewer than three times, the failure message names the stage, the invocation list, and the observed events.
  - Execution state: performed

### Task group 2: Reproduce and diagnose

- [x] E-02 Create the findings record with `aw research new --research-kind findings --slug ctrlc-injection-flake-diagnosis --set ctrlc-flake --priority medium --summary "Reproduction attempts and diagnosis for the intermittent oc failure of test_consecutive_injections_in_one_attempt_both_hosts" --apply`. Run the reproduction matrix below on the E-01 revision and paste each command, its summary line, and its exit code (`echo rc=$?` directly after the command) into the record. Paste the full E-01 failure message for every failure observed. Replace any absolute local path in pasted output with a repository-relative path or `<repo>`, and say in the record that you did so.
  Shared-machine rules (other agents and their test suites may run on the same machine at the same time): run parts (a) to (e) one after another, never two parts at once. Before parts (b) and (d), and before each run in (d), record `cat /proc/loadavg`, `nproc`, and `pgrep -u "$USER" -fc pytest`. Start a load-generating part only when the 1-minute load average is below half of `nproc`. If that condition is not met, wait and check again every 5 minutes for at most 30 minutes; if it is still not met, do not run that part, and record it as "not run: host busy" with the observed values. Before part (d), paste `git status --short tests/` and confirm that no temporary test copy exists, because a bare run collects every file under `tests/`.
  (a) Isolation: run `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"` 20 times in a loop.
  (b) CPU load: in one subshell that starts with `trap 'kill $(jobs -p) 2>/dev/null' EXIT`, start 1 busy loop per CPU (`nproc`) with `nice -n 19 timeout 120 python3 -c "while True: pass" &`, run 12 copies of the single pytest command of part (a) concurrently (one run per copy, not the 20-run loop), each prefixed with `nice -n 19`, wait for the 12 copies, and leave the subshell. Then paste `pgrep -u "$USER" -fc "while True: pass"` output showing `0`. `nice -n 19` gives the load the lowest scheduling priority, so it delays this part and not other agents' work, and `timeout 120` stops each busy loop even if the trap does not run.
  (c) Order randomization: run `python3 -m pytest -o addopts="" -q -p randomly --randomly-seed=<n> tests/test_ctrlc_prompt_injection.py` for seeds 1 to 10.
  (d) Full core suite: run `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest -p randomly --randomly-seed=<seed>` 5 times, one run at a time, with `<seed>` a new integer for each run (for example `$(date +%s)`). Record each seed and each result line. A bare run does not print its seed: the routine `-q` in `addopts` suppresses the `Using --randomly-seed=` header (F-07), so the seed must be chosen and recorded before the run. The two options keep the core-tier selection, because the selection depends only on the absence of file or node arguments (`conftest.py::pytest_collection_modifyitems`). For each failure in (d), rerun the same command with the same seed once and record whether it reproduces. A same-seed rerun repeats the collection order only: `-n auto --dist=worksteal` assigns tests to workers at run time, so a rerun that passes does not rule out an order or concurrency effect. In (d), a nonzero exit caused only by the core wall-time budget banner is a diagnostic observation: record it, and do not count it as a reproduction.
  (e) Slow-host bound: in a temporary, uncommitted copy of the test file under `tests/` (delete it afterwards), insert `time.sleep(float(os.environ.get("FAKE_START_DELAY", "0")))` after the `host = os.environ["FAKE_HOST"]` line of `_FAKE_HOST_SCRIPT`, and run the `[oc]` case with `FAKE_START_DELAY` set to 3, 6, and 11. For each failure, record which bound expired, as far as the E-01 message shows it (for example, a failed first wait stage points at the first `_wait_until`). Zero recorded invocations mean that the host was stopped before it wrote its invocation record; F-04 observed this with an 11 s delay, which is longer than both the first 10.0 s wait and the 10.0 s `stall_timeout`. Paste `git status --short tests/` showing that the copy is gone.
  Then state in the record, as a conclusion separate from the measurements, one of three outcomes: (1) "reproduced: runner defect" with the failing stage, (2) "reproduced: test-harness bound" with the bound that expired, or (3) "not reproduced". "Reproduced" means that the recorded failure occurred in part (a), (b), (c), or (d), which inject no artificial delay. A part (e) failure is caused by the injected `FAKE_START_DELAY`, so it characterizes the possible mechanism of F-04 and never counts as a reproduction. Do not state a root cause that the measurements do not show. For outcome (3), state that the recorded failure's cause remains unknown and that F-04 shows only a possible mechanism.
  - Depends on: E-01
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` with set `ctrlc-flake` and its metadata log. The record holds every matrix command with its result and exit code (or a "not run: host busy" entry with the observed load), the load values recorded before each load-generating part, every failure message observed, and a conclusion that states one of the three outcomes with its evidence. No busy loop and no temporary test copy remains after the item.
  - Execution state: performed

### Task group 3: Fix and prevent recurrence

- [x] E-03 Apply the fix that matches the E-02 conclusion, using this rule. (A) The failing stage is a runner behavior defect: the injection is lost or misrouted, a host invocation is missing although both SIGINTs were sent and handled, or a prompt, log, or event is not written. Fix it in the runner module that owns the stage (`agent_workflows/runner_stop.py` for the Ctrl-C menu and `ActiveTurnContext`, `agent_workflows/runners/oc.py::run_opencode` or `agent_workflows/runners/agy.py::run_agy_turn` for the per-line checkpoint and injection raise, `agent_workflows/runner_shared.py::_run_turn_with_prompt_injection` or `continue_session_turn` for the resume loop, `agent_workflows/runner_shutdown.py` for the child pause, resume, and reap). Do not change the test's expected values. (B) The E-02 conclusion is "reproduced: test-harness bound" or "not reproduced". For "not reproduced", the user's answer to `OQ-02` selects this branch as a mitigation, and E-06 then files the replacement bug. Change the test harness only. Add one module-level constant of 60.0 s with a comment that states it is a liveness ceiling, not a behavior check. Use it for each bound that F-05 lists for this test: the two `_wait_until(..., timeout=10.0)` calls in `_signal_twice`, `sig_thread.join(timeout=5.0)`, the `stall_timeout` argument (pass `stall_timeout=<constant>` at this test's `_build_state_and_item` call, and do not change the shared 10.0 s default that other tests use), and the fake host's `wait_for_file` timeout in mode `two_injections` (pass the value to `_FAKE_HOST_SCRIPT` through a new environment variable in this test's `env_patch`, and keep the 15 s default for the other modes). Keep every assertion and every expected value unchanged. A wider ceiling changes only how long a genuinely hung run takes to fail; a passing run does not wait longer, because every wait ends as soon as its condition holds. In the findings record, state the worst-case wall time of a fully hung run with the new ceiling and compare it with the per-test wall ceiling `conftest.py::_DEFAULT_TEST_WALL_TIMEOUT` (240.0 s). If the worst case is not below 240.0 s, mark this test `@pytest.mark.timeout(60, wall=<worst case plus 30 s>)`, which keeps the 60 s CPU budget and raises only the wall ceiling (see the hang-guard comment in `conftest.py`), so that a hung run ends with the E-01 message and not with the hang guard's message. In both branches, record in the findings record which branch was applied and why. If branch B was applied after "not reproduced", the record must call the change a mitigation of a possible mechanism (F-04), not a fix of the recorded failure, and must say that the recorded failure's cause remains unknown.
  - Depends on: E-02
  - Expected outcome: For branch A, a runner change that removes the diagnosed defect. For branch B, a test-only change in which no fixed bound below 60 s remains on the paths F-05 lists for this test. In both branches, all assertions keep their expected values, and the findings record names the applied branch.
  - Execution state: performed
- [x] E-04 Add a regression test to `tests/test_ctrlc_prompt_injection.py` that reproduces the diagnosed condition deterministically and passes only with the E-03 fix. For branch A, drive the failing runner stage directly through `runner_shared.execute_item_core` with the existing fake host (the pattern of `_run_execute_item_with_real_binding`) and assert on the observable result: invocations, prompt files, session logs, and `events.jsonl`. For branch B, add a `FAKE_START_DELAY` read to `_FAKE_HOST_SCRIPT` (default `0`, so existing tests are unchanged). Then add an `[oc]` and `[agy]` parametrized test that runs the consecutive-injection flow with a start delay longer than the old 10.0 s bound, for example 11 s, and asserts the same outcomes as `test_consecutive_injections_in_one_attempt_both_hosts`. If the new test takes longer than 2 s, mark it `pytest.mark.slow`, which removes it from the core tier, and add it to `tests/slow_allowlist.txt` as the file's own rule requires. Demonstrate sensitivity: revert only the E-03 change, confirm that the new test fails, then restore the change. For branch B, the test guards the widened bounds against a slow host start. It does not reproduce the recorded failure unless E-02 reproduced it, and its docstring must say which of the two is true.
  - Depends on: E-03
  - Expected outcome: A regression test that fails without the E-03 fix and passes with it, and whose tier marker is consistent with `tests/slow_allowlist.txt`.
  - Execution state: performed
- [x] E-05 If E-03 applied branch A (a runner change), add one entry under the pending `## 2.0.0` heading of `CHANGELOG.md`, in plain prose with no em or en dashes, that states the user-visible effect of the fix on Ctrl-C prompt injection. If E-03 applied branch B (test-only), change nothing in `CHANGELOG.md`, and acknowledge the unmodified path at finalize with `--scope-ack CHANGELOG.md=test-only fix`.
  - Depends on: E-03
  - Expected outcome: A CHANGELOG entry exists exactly when production behavior changed.
  - Execution state: performed

- [x] E-06 If E-02 concludes "not reproduced" (so E-03 applied branch B as a mitigation), create a new open bug backlog item before finalization. Run `aw backlog new --summary "Investigate the unexplained Ctrl-C prompt injection test failure" --priority medium --work-kind bug --blocks-release next --set ctrlc-flake --slug unexplained-injection-failure --body "The original failure tracked by 93xif-jut10 remains unexplained after the investigation in <findings-id6>. The test timeout change is a mitigation, not a proven fix. Investigate the failure and preserve the next-release gate until it is resolved or explicitly exempted." --apply`, replacing `<findings-id6>` with the identifier minted in E-02. Confirm that the new file name matches the declared scope path `.aw/records/backlog/open/*-ctrlc-flake-*-unexplained-injection-failure.backlog.md`. If E-02 concludes "reproduced" (outcome 1 or 2, as E-02 defines it), do not create this new bug; record in the findings record that E-06 created no replacement bug because the failure was reproduced.
  - Depends on: E-02, E-03
  - Expected outcome: If the original failure remains unreproduced, a new open bug blocks the next release before this plan can finalize. Otherwise, the findings record states that the original failure was reproduced and no replacement bug is required by this decision.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The test under investigation is `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts`, module marker `pytestmark = pytest.mark.core`, skipped on Windows (`_SKIP_WIN32_SIGINT`). It writes the fake host from the `_FAKE_HOST_SCRIPT` string through `tests/support.py::make_fake_executable`, and it runs `runner_shared.execute_item_core` with a real host binding (`oc_runner._build_host_queue_binding` or `agy_runner._build_host_queue_binding`) through `_run_execute_item_with_real_binding`.
- The fake host in mode `two_injections` writes `READY_<n>` for invocations 1 and 2 and then waits up to 15 s (`wait_for_file`) for `TRIGGER_CHECKPOINT_<n>`. The test's scripted stdin writes that trigger file while it answers the menu. Invocation 3 is the final turn: it emits a checkpoint and exits 0.
- The runner raises `runner_stop.InjectPromptInterrupt` from the per-line loop in `runners/oc.py::run_opencode` (and the `agy` twin) when `active_turn.pending_injection` is set and the last observed event is a checkpoint (`checkpoint_observer.last_checkpoint_index == checkpoint_observer.events_seen`). `runner_shared._run_turn_with_prompt_injection` catches it, writes `prompts/<NN>-<id6>-inject-<k>-attempt-<n>.md`, appends `operator-prompt-injected`, and resumes the same session through `continue_session_turn` with `record_attempt=False`.
- The Ctrl-C handler is `runner_stop.install_stop_signal_handlers` (the inner `_sigint`). It shows the menu only when `runner_stop.interrupt_menu_is_safe` returns `True`. The test forces that with `AW_FORCE_INTERACTIVE_INTERRUPT=1`, but `AW_NONINTERACTIVE` or `CI` overrides it. `conftest.py` removes both variables at session start. `runner_stop.handle_interactive_interrupt` pauses tracked children with SIGSTOP (`runner_shutdown.pause_live_children`) while the menu is open.
- Before each OpenCode turn, `runners/oc.py::observe_opencode_policy` runs two extra host subprocesses (`<opencode> --version` and `<opencode> debug config`, timeout `_POLICY_PROBE_TIMEOUT_SECONDS` = 30.0). The `agy` runner has no such probe. This explains why `oc` turns start later than `agy` turns under the same load (F-03).
- Bare `python3 -m pytest` runs the core tier with `-q -n auto --dist=worksteal` (from `addopts` in `pyproject.toml`) and random test order (`pytest-randomly`, declared in `pyproject.toml`). Reproduce an order with `-p randomly --randomly-seed=<n>`; `pyproject.toml` says `-p no:randomly` hides an order bug instead of fixing it. The `-q` in `addopts` suppresses the `Using --randomly-seed=` header, so a bare run does not show its seed (F-07). A run that takes more than 2 s must be listed in `tests/slow_allowlist.txt`, as the "SLOW TESTS REPORT" at the end of every run states.
- The core wall-time budget (`conftest.py::pytest_sessionfinish`) sets exit status 1 when a core-tier run takes longer than 30 s, unless `AW_CORE_BUDGET_ENFORCE=0`, the host has fewer than 12 CPUs, or the 1-minute load average is above the CPU count. In those three cases it prints a warning and leaves the exit status unchanged. `aw suite` sets `AW_CORE_BUDGET_ENFORCE=0` for its child run (`suite_cache.build_suite_child_env`), so an inherited value can disable the budget; run bare suites as `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest`.
- The per-test hang guard in `conftest.py` stops a test after 60 s of CPU time or 240 s of wall time (`_DEFAULT_TEST_CPU_TIMEOUT`, `_DEFAULT_TEST_WALL_TIMEOUT`); `@pytest.mark.timeout(seconds, wall=...)` changes the limits for one test.
- Shared machine: other agents and humans may run test suites on this machine at the same time. A bare run uses `max(4, cpus // 2)` xdist workers (`conftest.py::pytest_xdist_auto_num_workers`), 6 on a 12-CPU host. Load that this plan generates slows those peers and can push their core-tier runs over the 30 s budget, so E-02 limits, prioritizes, and serializes that load.
- `GUIDING_PRINCIPLES.md` section 16 and `AGENTS.md` forbid tests that read production source. Every test this plan adds must drive the runner and assert on outputs, files, and events.
- Concurrent work: pending plan `41cas-tex81` (Set `quickproof`) cites this backlog item as the carrier for the failure (its E-03 cites an existing item and files nothing) and edits only prompt constants in `agent_workflows/runner_shared.py`. This plan does not depend on it and must not edit its plan, review lane, or findings record. Pending plan `70gun-juh43` changes one mock target in a different test of the same file (`test_nogo_answer_clearing_injection_resumes_and_evaluates`). Keep that change if it is already on `main` when this plan executes.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

The authoring agent measured F-02 to F-06 on 2026-12-13 in this lane (12 CPUs, 1-minute load average about 3 before the runs), with temporary probe copies of the test file that were deleted afterwards. F-01 quotes executed plan `39zuj-qah75`. The plan reviewer measured F-07 on 2026-12-13. The findings guide the executor; they are not evidence for any `V-*` item.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Executed plan `39zuj-qah75`, `V-04` observed evidence | The only record of the failure is one line, `FAILED tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]`, in a run that took 255.40 s; the clean second run took 108.07 s. The failing assertion, its message, and the random seed were not recorded, so the failing stage is unknown. |
| F-02 | Authoring runs of the test in isolation, under load, and in the full suite | No failure reproduced. Isolated: `2 passed in 2.83s`. 6 concurrent copies with 14 busy loops: 6 of 6 passed. 12 concurrent copies with 36 busy loops: 12 of 12 passed (10.58 s to 12.49 s). The whole file plus `tests/test_runner_stop_interactive.py` and `tests/test_interrupt_tty_wedge.py` with `-n 6`, seeds 1 to 8: `45 passed` each time. The whole file, seeds 11, 22, 33, 44: `24 passed` each time. Two bare `python3 -m pytest` runs: `4872 passed, 1 skipped` each (rc 0 with the budget not enforced because of host load, and rc 1 for a core-tier budget overrun of 77.32 s, which Set `corebudget` owns). |
| F-03 | Probe that logged wait times in `_signal_twice` | Time from the first SIGINT to `READY_2`: `oc` 0.17 to 0.18 s idle and 0.43 to 0.58 s under load; `agy` 0.09 to 0.10 s idle and 0.24 to 0.28 s under load. Time from test start to `READY_1` under 24 busy loops: `oc` up to 2.43 s, `agy` up to 0.73 s. `oc` is consistently slower, which matches the extra policy-probe subprocesses in `observe_opencode_policy`. All values are far below the 10.0 s waits. |
| F-04 | Probe with a fake-host start delay (`FAKE_START_DELAY`) | `[oc]` with a 3 s delay: passed in 10.51 s. With 6 s: passed in 19.47 s. With 11 s: failed with `assert 0 == 3` on `len(invocations)`, and the runner printed `IPD 42fok-bap13 failed (interrupted)`. A host start slower than the 10.0 s bounds produces a failure of this class, and the current failure message does not name the stage. This shows a possible mechanism; it does not show that it caused the recorded failure. |
| F-05 | `tests/test_ctrlc_prompt_injection.py` | The test's fixed wall-clock bounds are the two `_wait_until(..., timeout=10.0)` calls in `_signal_twice`, `sig_thread.join(timeout=5.0)`, and `stall_timeout=10.0` (the `_build_state_and_item` default, which other tests in the file also use). When a wait times out, `_signal_twice` skips `os.kill` without recording anything, so the later failure appears as a wrong invocation count. The fake host's own 15 s `wait_for_file` (mode `two_injections`, invocations 1 and 2) is a fifth bound. The `stall_timeout` value is the runner's no-output detection limit (`runner_shared.StallWatchdog`); in this test it acts as a liveness bound because the fake host prints nothing while it waits. A sixth limit, `inject_wind_down_seconds=5.0` (also a `_build_state_and_item` default), bounds how long a queued injection waits for a checkpoint. When it expires, `runners/oc.py::run_opencode` stops the host and still raises the injection, with `stopped_at_checkpoint=not inject_timed_out` set to false, so it is not a failure bound by itself; E-01 records that value. |
| F-06 | Probe that sent the second SIGINT with `signal.pthread_kill` to the signalling thread instead of `os.kill` | The run passed but took 24.32 s instead of about 2 s. A signal handled by a thread other than the main thread does not wake the main thread's blocking read, so the handler waits for the next host output line. Whether the kernel delivered a process-directed SIGINT to a non-main thread in the recorded run is not known. The mechanism of this slowdown was not measured further. |
| F-07 | Reviewer runs on 2026-12-13 of one node of `tests/test_ctrlc_prompt_injection.py` | With the routine `addopts`, pytest printed no `Using --randomly-seed=` line, also with `--randomly-seed=4242` given explicitly. With `-o addopts=""` or `-v`, it printed the line. `-p randomly --randomly-seed=777` with `-n 2` was accepted and passed. `python3 -m pytest --co --randomly-seed=4242` with no path argument still applied the core filter (`4873/15113 tests collected (10240 deselected)`). A bare run therefore does not record its seed in its output. The recorded failure (F-01) has no seed, so its order cannot be replayed. |

## Proposed changes (ordered, validatable)

1. `E-01`: Make the test record and report the stage that failed, without changing any expected value.
2. `E-02`: Run the reproduction matrix and record every command and result in a findings record.
3. `E-03`: Apply branch A (runner fix) or branch B (test-harness liveness ceiling), according to the E-02 conclusion. When nothing was reproduced, `OQ-02` selects branch B as a mitigation.
4. `E-04`: Add a regression test that fails without the E-03 fix.
5. `E-05`: Add a CHANGELOG entry only if production behavior changed.
6. `E-06`: Before finalization, retain the release gate in a new bug if the original failure was not reproduced; otherwise record that no new bug is required.

```mermaid
flowchart TD
    A["E-01: test names the failing stage"] --> B["E-02: run reproduction matrix"]
    B --> C{"Failure reproduced?"}
    C -->|Yes| D{"Failing stage"}
    C -->|"No (OQ-02: apply a mitigation)"| G["Branch B: test-harness liveness ceiling of 60 s"]
    D -->|"Runner behavior defect"| F["Branch A: fix the owning runner module"]
    D -->|"Test-harness wall-clock bound"| G
    F --> H["E-04: regression test, red without fix, green with fix"]
    G --> H
    H --> I{"Branch A applied?"}
    I -->|Yes| J["E-05: CHANGELOG entry"]
    I -->|No| K["E-05: no CHANGELOG change; scope-ack"]
    J --> L["E-06: if not reproduced, file a new release-blocking bug"]
    K --> L
```

## Deferred / out of scope (with reason)

- Removing or shortening the `observe_opencode_policy` probes to speed up `oc` turns: out of scope. The probes are a recorded containment diagnostic (spec R4.2 cited in `runners/oc.py`), and F-03 shows they add well under 10 s.
  - Carrier-Declined: The probe cost is not shown to cause the failure; changing containment diagnostics is unrelated to this bug.
- The core-tier wall-time budget overrun seen in F-02: owned by Set `corebudget`.
  - Carrier: 71dum-mag86
- The required-evidence wording in runner prompts that let `39zuj-qah75` mark `V-04` as passed: owned by plan `41cas-tex81`.
  - Carrier: 41cas-tex81
  - Carrier-Evidence: .aw/records/plans/executed/20261212-quickproof-01-41cas-tex81-record-the-missing-v-04-evidence-for-39zuj-qah75-and-make-ru.ipd.md
- Editing executed plan `39zuj-qah75`: forbidden by the execution contract.
  - Carrier-Declined: The executed record stays unchanged; E-02 records new evidence separately.

## Scope check

- Over-scope: none. `agent_workflows/runner_stop.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, and `CHANGELOG.md` are declared because branch A of E-03 may need one of them. Acknowledge each unmodified declared path at finalize with `--scope-ack`. The declared backlog path permits only the new E-06 bug; `.aw/records/meta/*.jsonl` permits the new findings record's metadata log and, when needed, the new bug's metadata log. Their identifiers are minted at execution.
- Under-scope: none. The unknown cause (F-01) is addressed by E-01 and E-02, the possible bound mechanism (F-04, F-05) by E-03 branch B, and a runner defect, if found, by E-03 branch A. E-04 guards the applied branch against recurrence. E-06 keeps the release gated on the unexplained failure when nothing was reproduced. The E-01 diagnostics stay in the test in every branch, so a later recurrence names its stage.

## Required tests / validation

- `python3 -m pytest -o addopts="" -p no:randomly -q tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_adhoc_prompt_runner.py` (`V-01`, `V-03`, `V-04`).
- The reproduction matrix from E-02 (`V-02`), under the E-02 shared-machine rules.
- `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest -p randomly --randomly-seed=<seed>`, 5 runs on the final tree, one at a time and under the E-02 shared-machine rules, and `aw sanitize --agent` (`V-05`). Together with the 5 runs of E-02 part (d) on the E-01 revision, this plan runs the core suite 10 times. The two sets cannot be merged, because they measure different trees. `aw suite` does not satisfy `V-05`, because it disables the core wall-time budget.
- `python3 -m mypy` on each production module changed in branch A (`V-03`).
- The new bug's metadata and body, or the findings record's reproduced outcome (`V-06`).

## Spec / documentation sync

- No spec amendment. The Ctrl-C injection contract comes from executed plan `42fiq-bem43`, and this plan keeps its observable behavior. If branch A changes behavior that a spec under `.aw/records/specs/` describes, stop and record the conflict in the findings record instead of editing the spec, because no spec path is declared in `- Scope-Paths:`.
- `CHANGELOG.md` gains one entry only for branch A (E-05).

## Open questions

### OQ-01: Does widening the test's liveness bounds weaken detection?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence: no. Backlog item `93xif-jut10` authorizes fixing "the test or behavior without weakening detection". A liveness ceiling bounds only how long a hung run takes to fail, and every wait ends as soon as its condition holds, so no assertion is removed or relaxed and a passing run does not take longer. E-01 keeps a future recurrence diagnosable. This answer does not decide whether a widening applied after "not reproduced" may close the bug; `OQ-02` owns that decision.

### OQ-02: If the failure is not reproduced, may a mitigation close bug `93xif-jut10` and its release gate?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-001
- Carrier: 93xif-jut10
- Question: This plan investigates a test that failed once in a full-suite run (executed plan `39zuj-qah75`) and then passed twice. The cause is unknown. Backlog item `93xif-jut10` tracks the failure as a `bug` that blocks the next release. This plan carries that gate, and when this plan is executed, the runner closes the item `done` through the handoff rule, which also releases the gate. The plan first tries to reproduce the failure under isolation, CPU load, shuffled test order, and repeated full-suite runs (E-02). The authoring runs did not reproduce it (F-02). They showed only that a host start slower than 10 s produces a failure of the same kind (F-04). If E-02 also does not reproduce it, the only available change is to widen the test's fixed waits to 60 s (branch B). That change removes a possible mechanism but does not prove that it removes the actual cause. Decide what the plan does in that case. Options: (1) Apply branch B, record it in the findings record and the test docstring as a mitigation with the cause unknown, and let plan execution close the item and its release gate. A recurrence then needs a new bug item; the E-01 diagnostics will name the failing stage. (2) Make no code change and leave the fix items `blocked`, so the plan cannot finalize and the item and release gate stay open until a failure is reproduced or the maintainer decides otherwise. (3) Apply branch B, and before finalize file a new open `bug` backlog item with `--blocks-release next` for the unreproduced failure, so the release stays gated on the open cause. Recommendation (by the round 1 reviewer): option 1, medium strength. Reason: the widened bounds do not weaken any assertion (OQ-01), F-04 shows a real mechanism of this failure class, and the E-01 diagnostics make a recurrence diagnosable. Options 2 and 3 can hold the release indefinitely for a failure that cannot be reproduced. Uncertainty: under option 1, the recorded failure may have had another cause, and the release would ship with it.
- Resolution or deferral rationale: Resolved 2026-12-13 by the user via /askme (option 3). The decision was the maintainer's because it sets the risk accepted for a release-gating bug. The user's answer: If the original failure is not reproduced, apply branch B as a mitigation and, before finalizing, file a new open bug that blocks the next release for the unexplained failure. After validation, the existing bug may close; the new bug keeps the release blocked. No reason was given. The plan applies this answer in E-03 branch B and E-06.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff tests/test_ctrlc_prompt_injection.py` hunks for E-01, showing that no existing `assert` line changed its expected value. Paste `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"` output showing `2 passed`. Then show the diagnostics: in a temporary, uncommitted copy of the test, make `_FAKE_HOST_SCRIPT` skip writing `READY_2`, run the `[oc]` case, and paste the failure message, which must name the second wait stage, its wait time, the missing `READY_2`, and the event names. Delete the copy and paste `git status --short tests/` showing it is gone.
  - Observed evidence:
    1. `git diff tests/test_ctrlc_prompt_injection.py` hunks for E-01 (commit `9fc07531d0b991412bedc725cfc82e8600c9c9b2`; no existing `assert` expected value changed, only diagnostic stage assertions added and a failure message appended to `assert len(invocations) == 3`):
       ```diff
       @@ -1113,21 +1113,32 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
            scripted_stdin = _ScriptedStdin(["5\n", _release_1, "5\n", _release_2])
       +    signal_stages: list[tuple[str, bool, float]] = []
            def _signal_twice() -> None:
       -        if _wait_until(
       +        t0 = time.monotonic()
       +        ok1 = _wait_until(
                    lambda: (fake_state / "READY_1").exists()
                    and runner_stop.current_active_turn() is not None
                    and bool(runner_stop.current_active_turn().session_id),  # type: ignore[union-attr]
                    timeout=10.0,
       -        ):
       -            os.kill(os.getpid(), signal.SIGINT)
       -        if _wait_until(
       +        )
       +        signal_stages.append(("wait_ready_1", ok1, round(time.monotonic() - t0, 3)))
       +        if not ok1:
       +            return
       +        os.kill(os.getpid(), signal.SIGINT)
       +        t1 = time.monotonic()
       +        ok2 = _wait_until(
                    lambda: (fake_state / "READY_2").exists()
                    and runner_stop.current_active_turn() is not None
                    and bool(runner_stop.current_active_turn().session_id),  # type: ignore[union-attr]
                    timeout=10.0,
       -        ):
       -            os.kill(os.getpid(), signal.SIGINT)
       +        )
       +        signal_stages.append(("wait_ready_2", ok2, round(time.monotonic() - t1, 3)))
       +        if not ok2:
       +            return
       +        os.kill(os.getpid(), signal.SIGINT)
       @@ -1151,8 +1162,37 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
       +    events = _read_jsonl(run_dir / "events.jsonl")
       +    event_names = [str(e.get("event")) for e in events]
       +    injected_checkpoints = [
       +        e.get("stopped_at_checkpoint")
       +        for e in events
       +        if e.get("event") == "operator-prompt-injected"
       +    ]
       +    ready_1_exists = (fake_state / "READY_1").exists()
       +    ready_2_exists = (fake_state / "READY_2").exists()
       +    stage_diag = (
       +        f"host={host} sig_thread_alive={sig_thread.is_alive()} "
       +        f"signal_stages={signal_stages} "
       +        f"READY_1={ready_1_exists} READY_2={ready_2_exists} "
       +        f"events={event_names} "
       +        f"operator_prompt_injected_stopped_at_checkpoint={injected_checkpoints}"
       +    )
       +    assert not sig_thread.is_alive(), f"signal thread still alive: {stage_diag}"
       +    assert len(signal_stages) == 2 and all(
       +        ok for _stage, ok, _secs in signal_stages
       +    ), f"signal stage failed: {stage_diag}"
            invocations = _read_jsonl(fake_state / "invocations.jsonl")
       -    assert len(invocations) == 3
       +    inv_summary = [(inv.get("index"), inv.get("session_flag")) for inv in invocations]
       +    menu_tail = out_stream.getvalue()[-2000:]
       +    assert len(invocations) == 3, (
       +        f"expected 3 invocations, got {len(invocations)}: "
       +        f"invocations(index, session_flag)={inv_summary}; "
       +        f"{stage_diag}; menu_output_tail={menu_tail!r}"
       +    )
       ```
    2. Healthy run (`python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"`):
       `.. [100%]` / `0 unlisted slow tests` / `2 passed in 2.26s`, `rc=0`.
    3. Diagnostic demonstration in temporary copy `tests/test_ctrlc_prompt_injection_v01_diag.py` with `READY_2` skipped on `[oc]`:
       `AssertionError: signal stage failed: host=oc sig_thread_alive=False signal_stages=[('wait_ready_1', True, 0.475), ('wait_ready_2', False, 10.002)] READY_1=True READY_2=False events=['ipd-started', 'clean-base-warning', 'tool-identity-verified', 'worktree-allocated', 'receipt-lane-recorded', 'lane-inputs-materialized', 'suite-baseline-unavailable', 'host-permission-posture', 'operator-prompt-injected', 'operator-prompt-inject-started', 'host-permission-posture', 'operator-prompt-inject-finished', 'worktree-preserved', 'ipd-stalled', 'ipd-turn-retry'] operator_prompt_injected_stopped_at_checkpoint=[True]` (`1 failed in 12.18s`, `diag_rc=1`).
    4. Copy deleted; `git status --short tests/`: ` M tests/test_ctrlc_prompt_injection.py` (no temporary copy present).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `ctrlc-flake`. Paste `grep -n` output from the record body that shows each matrix part (a) to (e) with its command, summary line, and `rc=` value (or the "not run: host busy" entry with its observed load values), and the separate conclusion that states one of the three E-02 outcomes. For parts (b) and (d), paste the recorded `cat /proc/loadavg`, `nproc`, and `pgrep` values taken before each load-generating run, and for part (b) the `pgrep` output showing `0` busy loops afterwards. For part (d), paste the 5 chosen seeds with their result lines. Paste `git status --short tests/` output showing no temporary test copy. Paste `aw research check-refs` output showing no dangling citation from the new record. A part recorded as "not run: host busy" makes this item `blocked`, not `pass`.
  - Observed evidence:
    1. `aw show 73bus-wuy35` (repo-relative path): `.aw/records/research/20261220-ctrlc-flake-01-73bus-wuy35-ctrlc-injection-flake-diagnosis.findings.md` (`id: 73bus-wuy35`, `status: todo`, `set=ctrlc-flake`, `research_kind=findings`).
    2. `grep -n` excerpts from `.aw/records/research/20261220-ctrlc-flake-01-73bus-wuy35-ctrlc-injection-flake-diagnosis.findings.md`:
       - `20:### Part (a): Isolation (20 sequential runs)` -> `31:run 1: 2 passed in 3.03s | rc=0` ... `50:run 20: 2 passed in 2.15s | rc=0` (20/20 passed).
       - `53:### Part (b): CPU load (12 busy loops + 12 concurrent copies)` -> pre-run `58:loadavg: 1.56 1.77 2.17 6/958 3234932`, `59:nproc: 12`, `60:pgrep -u "$USER" -fc pytest: 2`; `75:copy 1: 2 passed in 7.37s | rc=0` ... `86:copy 12: 2 passed in 6.43s | rc=0` (12/12 passed); post-run `exec pgrep -u "$USER" -fc "while True: pass"` -> `92:0`.
       - `95:### Part (c): Order randomization (seeds 1 to 10)` -> `106:seed 1: 24 passed in 6.74s | rc=0` ... `115:seed 10: 24 passed in 7.58s | rc=0` (10/10 passed).
       - `118:### Part (d): Full core suite (5 seeded runs)` -> pre-run `git status --short tests/`: ` M tests/test_ctrlc_prompt_injection.py`:
         - `138:| 1 | 1.95 2.34 2.36 1/958 3249670 | 12 | 3 | 1797812303 | 3619 passed, 1 skipped, 7 warnings in 21.83s | rc=0 |`
         - `139:| 2 | 2.36 2.43 2.39 4/951 3257670 | 12 | 3 | 1797812348 | 3619 passed, 1 skipped, 7 warnings in 21.23s | rc=0 |`
         - `140:| 3 | 4.78 3.02 2.59 2/958 3265310 | 12 | 3 | 1797812371 | 3619 passed, 1 skipped, 7 warnings in 20.68s | rc=0 |`
         - `141:| 4 | 5.49 3.29 2.69 3/993 3273025 | 12 | 3 | 1797812393 | 3619 passed, 1 skipped, 7 warnings in 20.69s | rc=0 |`
         - `142:| 5 | 6.16 3.58 2.80 1/956 3280663 (waited 5m) -> 0.52 1.75 2.21 1/950 3284103 | 12 | 3 | 1797812716 | 3619 passed, 1 skipped, 7 warnings in 23.45s | rc=0 |`
       - `144:### Part (e): Slow-host bound characterization (FAKE_START_DELAY 3, 6, and 11 s)` -> `156:- FAKE_START_DELAY=3: 1 passed in 10.69s, rc=0`, `157:- FAKE_START_DELAY=6: 1 passed in 20.15s, rc=0`, `158:- FAKE_START_DELAY=11: 1 failed in 11.11s, rc=1` (`wait_ready_1` 10.009 s + `stall_timeout` 10 s); post-run `git status --short tests/`: ` M tests/test_ctrlc_prompt_injection.py` (copy gone).
       - `180:## Conclusion` -> `182:Outcome: **not reproduced**.` (states recorded failure cause remains unknown and F-04/part (e) show only a possible mechanism).
    3. `aw research check-refs 2>&1 | grep -E "73bus-wuy35|ctrlc-injection-flake-diagnosis|research check-refs:"`: `research check-refs: detected 383 dangling citation(s) across 3946 files` (0 dangling citations from `73bus-wuy35`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the findings-record line that names the applied branch (A or B) and its reason. For branch A, paste the `git diff` of the changed runner module and `python3 -m mypy <changed module>` with exit 0. For branch B, paste the `OQ-02` resolution if the outcome was "not reproduced", the findings-record sentence that calls the change a mitigation with the cause unknown (required after "not reproduced"), the `git diff tests/test_ctrlc_prompt_injection.py` hunk that shows the new ceiling constant and its uses at all five bounds F-05 lists (including this test's `stall_timeout` argument and the fake host's `wait_for_file` in mode `two_injections`), and `grep -n "timeout=10.0\|timeout=5.0\|timeout=15.0" tests/test_ctrlc_prompt_injection.py` output, annotated to show that no remaining match is on this test's paths. Paste the findings-record line that states the worst-case hung-run wall time and its comparison with 240.0 s. For both branches, paste `git diff` evidence that no `assert` expected value in the file changed, and `python3 -m pytest -o addopts="" -p no:randomly -q tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_adhoc_prompt_runner.py` output with 0 failures.
  - Observed evidence:
    1. Findings record `73bus-wuy35` lines 188-189 and 195:
       - `188:- **Applied branch:** Branch B (test-harness liveness ceiling of 60.0 s), selected by the maintainer's resolution of OQ-02 in plan 62qez-yen27 after the E-02 outcome "not reproduced".`
       - `189:- **Scope and honesty:** This change is a mitigation of a possible mechanism (F-04), not a fix of the recorded failure. The cause of the recorded failure in 39zuj-qah75 remains unknown. Per OQ-02 and E-06, a new open release-blocking bug retains the blocks_release: next gate for the unexplained failure.`
       - `195:  - Total worst-case wall time of a fully hung run: **360.0 s**, which exceeds conftest.py::_DEFAULT_TEST_WALL_TIMEOUT (240.0 s).` (Marker `@pytest.mark.timeout(60, wall=390)` applied to keep the 60 s CPU budget and raise the wall ceiling to 360 + 30 = 390 s.)
    2. `OQ-02` resolution: "Resolved 2026-12-13 by the user via /askme (option 3)... If the original failure is not reproduced, apply branch B as a mitigation and, before finalizing, file a new open bug that blocks the next release for the unexplained failure."
    3. `git diff tests/test_ctrlc_prompt_injection.py` for E-03 (commit `7123a64b1827fe6011444c8b137916e7e4afc051`; zero `assert` lines touched):
       ```diff
       @@ -32,6 +32,10 @@ _SKIP_WIN32_SIGINT = pytest.mark.skipif(
            reason="POSIX SIGINT signal delivery required (runner_stop signal triggers are POSIX-only)",
        )

       +# Liveness ceiling (not a behavior check) for consecutive-injection waits and timeouts,
       +# so a slow or loaded host does not trip short harness bounds before the test completes.
       +_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0
       +

        _FAKE_HOST_SCRIPT = r"""#!/usr/bin/env python3
        import json
       @@ -229,7 +233,10 @@ if mode == "two_injections" and inv_index in (1, 2):
            emit_init()
            emit_working(f"turn {inv_index}")
            (state_dir / f"READY_{inv_index}").write_text("1", encoding="utf-8")
       -    wait_for_file(state_dir / f"TRIGGER_CHECKPOINT_{inv_index}")
       +    wait_for_file(
       +        state_dir / f"TRIGGER_CHECKPOINT_{inv_index}",
       +        timeout=float(os.environ.get("FAKE_WAIT_FOR_FILE_TIMEOUT", "15.0")),
       +    )
            emit_checkpoint(f"tool_{inv_index}", inp=100 * inv_index, out=25 * inv_index, cost=0.01 * inv_index)
            time.sleep(5.0)
            sys.exit(0)
       @@ -1081,6 +1088,7 @@ def test_bounded_wind_down_on_silent_child_both_hosts(


        @_SKIP_WIN32_SIGINT
       +@pytest.mark.timeout(60, wall=390)
        @pytest.mark.parametrize("host", ["oc", "agy"])
        def test_consecutive_injections_in_one_attempt_both_hosts(
            tmp_path: Path, host: str
       @@ -1097,6 +1105,7 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
                host=host,
                fake_bin=fake_bin,
                id6=id6,
       +        stall_timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
            )
            expected_sid = ("ses" + "_" + "octwo01") if host == "oc" else "conv_agytwo01"

       @@ -1121,7 +1130,7 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
                    lambda: (fake_state / "READY_1").exists()
                    and runner_stop.current_active_turn() is not None
                    and bool(runner_stop.current_active_turn().session_id),  # type: ignore[union-attr]
       -            timeout=10.0,
       +            timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
                )
                signal_stages.append(("wait_ready_1", ok1, round(time.monotonic() - t0, 3)))
                if not ok1:
       @@ -1133,7 +1142,7 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
                    lambda: (fake_state / "READY_2").exists()
                    and runner_stop.current_active_turn() is not None
                    and bool(runner_stop.current_active_turn().session_id),  # type: ignore[union-attr]
       -            timeout=10.0,
       +            timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS,
                )
                signal_stages.append(("wait_ready_2", ok2, round(time.monotonic() - t1, 3)))
                if not ok2:
       @@ -1150,6 +1159,9 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
                "FAKE_SESSION_ID": expected_sid,
                "FAKE_ID6": id6,
                "FAKE_OUTCOME_PATH": str(outcome_rel),
       +        "FAKE_WAIT_FOR_FILE_TIMEOUT": str(
       +            _CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS
       +        ),
            }

            with (
       @@ -1160,7 +1172,7 @@ def test_consecutive_injections_in_one_attempt_both_hosts(
                _run_execute_item_with_real_binding(
                    host=host, run_dir=run_dir, state=state, item=item, tracker=tracker
                )
       -        sig_thread.join(timeout=5.0)
       +        sig_thread.join(timeout=_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS)
       ```
    4. `grep -n "timeout=10.0\|timeout=5.0\|timeout=15.0" tests/test_ctrlc_prompt_injection.py` (final tree; annotated per line, zero matches on `test_consecutive_injections_in_one_attempt_both_hosts`):
       ```text
       170:def wait_for_file(path, timeout=15.0):  # default for non-two_injections modes; overridden via FAKE_WAIT_FOR_FILE_TIMEOUT in two_injections
       943:            timeout=10.0,               # test_end_to_end_sigint_prompt_injection_both_hosts
       969:        sig_thread.join(timeout=5.0)    # test_end_to_end_sigint_prompt_injection_both_hosts
       1037:        stall_timeout=10.0,            # test_bounded_wind_down_on_silent_child_both_hosts
       1050:            timeout=10.0,              # test_bounded_wind_down_on_silent_child_both_hosts
       1076:        sig_thread.join(timeout=5.0)   # test_bounded_wind_down_on_silent_child_both_hosts
       1282:            timeout=10.0,              # test_pre_session_id_refusal_live_turn_both_hosts
       1315:        sig_thread.join(timeout=5.0)   # test_pre_session_id_refusal_live_turn_both_hosts
       1360:            timeout=10.0,              # test_verifier_turn_refusal_after_session_id_emitted_both_hosts
       1404:        sig_thread.join(timeout=5.0)   # test_verifier_turn_refusal_after_session_id_emitted_both_hosts
       1440:            timeout=10.0,              # test_level3_and_level4_stop_take_precedence_over_pending_injection
       1482:        bg.join(timeout=5.0)           # test_level3_and_level4_stop_take_precedence_over_pending_injection
       ```
    5. 5-file validation run (`python3 -m pytest -o addopts="" -p no:randomly -q tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_adhoc_prompt_runner.py`):
       - On E-03 revision: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `88 passed in 9.83s`, `rc=0`.
       - On final tree (including E-04 slow-start tests): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `90 passed in 77.94s (0:01:17)`, `rc=0`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the new test's name, its docstring sentence that states whether it reproduces the recorded failure or guards a possible mechanism, and `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::<new test>"` output showing it passed. Paste the sensitivity demonstration: the failing output (red) with only the E-03 change reverted, the passing output (green) after restoring it, and `git diff --stat` after the restore showing the E-03 files back in their E-03 state. If the test is marked `slow`, paste the `tests/slow_allowlist.txt` diff line naming it. Otherwise paste the "SLOW TESTS REPORT" line `0 unlisted slow tests` from a core run that includes it.
  - Observed evidence:
    1. New test name: `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` (marked `@pytest.mark.slow`, `@pytest.mark.timeout(60, wall=390)`, parametrized over `["oc", "agy"]`).
    2. Docstring sentence: `"This test guards the possible slow-start mechanism (F-04) with an 11 s start delay longer than the previous 10.0 s bounds; it does not reproduce the recorded failure from executed plan 39zuj-qah75, whose cause remains unknown."`
    3. Passing run (`python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts"`):
       `.. [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `2 passed in 68.58s (0:01:08)`, `rc=0`.
    4. Sensitivity demonstration (reverting only commit `7123a64b1827fe6011444c8b137916e7e4afc051` via `git apply -R`):
       - Red (without E-03): `FF [100%]` / `FAILED tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` / `FAILED tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[agy]` (`wait_ready_1` failed at ~10.0 s and `stall_timeout` 10 s fired) / `2 failed in 21.39s`, `red_rc=1`.
       - Restore (`git checkout -- tests/test_ctrlc_prompt_injection.py`): `git diff --stat` produced empty output (exact E-03+E-04 committed state restored).
       - Green (after restore): `.. [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `2 passed in 68.83s (0:01:08)`, `green_rc=0`.
    5. `tests/slow_allowlist.txt` diff lines (commit `0b58a0eee17a8bc2994cec0dd6022bb397249a7a`):
       - `+tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[agy]	Deliberate 11s fake-host start delay per invocation guarding widened consecutive-injection liveness ceiling (62qez-yen27)`
       - `+tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[oc]	Deliberate 11s fake-host start delay per invocation guarding widened consecutive-injection liveness ceiling (62qez-yen27)`
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: for branch A, paste the `git diff CHANGELOG.md` hunk under `## 2.0.0` and `grep -nP '[\x{2013}\x{2014}]'` output restricted to the new lines showing no em or en dash. For branch B, paste `git diff --stat main -- CHANGELOG.md` showing no change. For both branches, on the final tree, paste `echo "AW_CORE_BUDGET_ENFORCE=${AW_CORE_BUDGET_ENFORCE-unset}"` output, then for each of 5 runs of `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest -p randomly --randomly-seed=<seed>`, run one at a time under the E-02 shared-machine rules, paste the chosen seed, the `cat /proc/loadavg` value taken before the run, the result line, any core wall-time budget banner, and the exit code from `echo rc=$?` (directly after the command, with no pipe in between). This item is `pass` only when all 5 runs exit 0 with 0 failed tests. Any failed test makes this item `failed`. A nonzero exit with 0 failed tests and a core wall-time budget banner makes this item `blocked`, with the reason "core budget overrun; Set `corebudget` (`71dum-mag86`)"; it is never `pass`. Do not set `AW_CORE_BUDGET_ENFORCE`, and do not use `aw suite` for these runs. Paste `aw sanitize --agent` output with `"outcome":"clean"` for the final tree.
  - Observed evidence:
    1. Branch B `git diff --stat main -- CHANGELOG.md`: empty output (no change; acknowledge `--scope-ack CHANGELOG.md=test-only fix` at finalize).
    2. `echo "AW_CORE_BUDGET_ENFORCE=${AW_CORE_BUDGET_ENFORCE-unset}"`: `AW_CORE_BUDGET_ENFORCE=unset`.
    3. 5 sequential seeded runs of `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest -p randomly --randomly-seed=<seed>` on the final tree (0 budget banners, 0 unlisted slow tests):
       - Run 1: pre-run `loadavg=1.00 1.17 1.73 2/949 3303813` (`nproc=12`, `pgrep_pytest=3`), `seed=1797813291` -> `3619 passed, 1 skipped, 7 warnings in 21.89s`, `rc=0`.
       - Run 2: pre-run `loadavg=2.63 1.54 1.84 2/954 3311589` (`nproc=12`, `pgrep_pytest=3`), `seed=1797813324` -> `3619 passed, 1 skipped, 7 warnings in 20.67s`, `rc=0`.
       - Run 3: pre-run `loadavg=3.79 1.87 1.94 1/956 3319221` (`nproc=12`, `pgrep_pytest=3`), `seed=1797813355` -> `3619 passed, 1 skipped, 7 warnings in 20.83s`, `rc=0`.
       - Run 4: pre-run `loadavg=5.93 2.55 2.17 3/962 3327023` (`nproc=12`, `pgrep_pytest=3`), `seed=1797813387` -> `3619 passed, 1 skipped, 7 warnings in 21.65s`, `rc=0`.
       - Run 5: initial `loadavg=6.39 2.87 2.28 1/954 3334751` (waited 5m per E-02 rule) -> `loadavg=0.84 1.72 1.96 1/947 3338201` (`nproc=12`, `pgrep_pytest=3`), `seed=1797813720` -> `3619 passed, 1 skipped, 7 warnings in 20.66s`, `rc=0`.
    4. Final-tree `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12348,"findings":0,"evidence":["leak-scan"],"next":null}` (`sanitize_rc=0`).
  - Result: pass
- [x] V-06 validates E-06
  - Required evidence: If the E-02 conclusion is "not reproduced", paste the `aw backlog new` output, the new file path (which must match the declared backlog scope path), and `aw show <new-bug-id6> --history` output showing the new item is `open`, has `work_kind=bug`, and has `blocks_release=next`. Paste the new backlog body's text showing the unexplained failure and citations to `93xif-jut10` and the E-02 findings record. Capture this evidence before finalization. If the E-02 conclusion is "reproduced" (outcome 1 or 2, with the failure in part (a), (b), (c), or (d)), paste the findings-record conclusion and its statement that E-06 created no replacement bug. Do not mark this item `pass` if the required new release-blocking bug was not created.
  - Observed evidence:
    1. `aw backlog new` output (repo-relative path): `aw backlog new: wrote .aw/records/backlog/open/20261220-ctrlc-flake-01-80kew-baq48-unexplained-injection-failure.backlog.md` (matches declared scope glob `.aw/records/backlog/open/*-ctrlc-flake-*-unexplained-injection-failure.backlog.md`).
    2. `aw show 80kew-baq48 --history`:
       `== backlog/open/20261220-ctrlc-flake-01-80kew-baq48-unexplained-injection-failure.backlog.md (80kew-baq48, status open)`
       `seq 1  2026-12-21T00:33:36.827693+00:00  create  blocks_release=next, id=80kew-baq48, priority=medium, set=ctrlc-flake, short_description=Investigate the unexplained Ctrl-C prompt injection test failure, status=open, summary=Investigate the unexplained Ctrl-C prompt injection test failure, type=backlog, work_kind=bug`
    3. New backlog body text (commit `f0c2c8373d48460555c9a9d2e5cef29e56db2cb8`):
       `"The original failure tracked by 93xif-jut10 remains unexplained after the investigation in 73bus-wuy35. The test timeout change is a mitigation, not a proven fix. Investigate the failure and preserve the next-release gate until it is resolved or explicitly exempted."`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Item-Dependencies: none. This plan does not depend on `41cas-tex81` or `70gun-juh43` (see Project conventions). Open questions: `OQ-01` is resolved from repository evidence. `OQ-02` is resolved by the user: when the original failure is not reproduced, apply branch B as a mitigation and create a new release-blocking bug before finalization. Scope fence (declared `scope_paths` in `.aw/records/meta/62qez-yen27.jsonl`, inspected with `aw show 62qez-yen27`): `tests/test_ctrlc_prompt_injection.py`, `tests/slow_allowlist.txt`, `agent_workflows/runner_stop.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, `CHANGELOG.md`, the new `ctrlc-flake` findings record under `.aw/records/research/`, the new E-06 backlog item under `.aw/records/backlog/open/`, and their metadata logs under `.aw/records/meta/`. Justify any other edit with `--scope-reason` at finalize, and acknowledge each declared path left unmodified with `--scope-ack`. Never edit executed plan `39zuj-qah75`, plan `41cas-tex81`, or their metadata logs. Do not weaken any assertion, and do not add `-p no:randomly` to the routine suite. Shared-machine rule: follow the E-02 load limits for every load-generating command and every full-suite run, including those of `V-05`. Honesty rule: paste actual command output for every verification claimed in the `V-*` items; a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. A core wall-time budget overrun in `V-05`, or a part of E-02 recorded as "not run: host busy", leaves the affected `V-*` items `blocked` and the plan unfinalized; do not weaken a `V-*` item to finalize. No record this plan writes may call a branch B change a fix of the recorded failure unless E-02 reproduced that failure. Commit only scoped changes with `aw commit 62qez-yen27 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` and `aw ipd finalize` (worker-role processes must not invoke them). Outside a runner lane, run `aw ipd begin 62qez-yen27 --actor <agent/model>` before editing, and finalize only through `aw ipd finalize 62qez-yen27 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass`. Backlog item `93xif-jut10` stays `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 93xif-jut10` and `Blocks-Release: next`). The new bug required by `OQ-02` must be created before finalize when the original failure is not reproduced. If the original failure is reproduced, acknowledge the unused backlog path with `--scope-ack`.

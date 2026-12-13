---
id: 62qez-yen27
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/62qez-yen27.jsonl; use `aw show 62qez-yen27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Diagnose and fix the intermittent consecutive Ctrl-C prompt injection test failure

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Find out why `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]` failed once in a full-suite run, then fix the test or the runner so the failure does not recur, without weakening any assertion. Executed plan `39zuj-qah75` recorded the failure (`1 failed, 4868 passed, 1 skipped`), a pass in isolation (`24 passed`), and a clean second suite run (`4869 passed, 1 skipped`). The cause is unknown. This plan graduates backlog item `93xif-jut10` (work kind `bug`) and carries its release gate (`blocks_release: next`).

The test drives a real runner turn against a fake host process. It sends two Ctrl-C signals (SIGINT), answers the interactive menu with option `5` ("send prompt to current turn") each time, and checks that the runner resumes the same host session twice in one attempt. A failure can come from the runner (a lost or misrouted injection) or from the test harness (a fixed wall-clock bound that a slow, loaded host exceeds). The recorded evidence does not say which assertion failed, so the first step makes the test name the failing stage.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Make the failure diagnosable

- [ ] E-01 In `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts`, make every failure name the stage that went wrong. (1) Change the inner `_signal_twice` helper so it records, for each of its two waits, whether the wait succeeded and how long it took (for example in a list `signal_stages` of `(stage, ok, seconds)` tuples), instead of silently skipping `os.kill` when `_wait_until` returns `False`. (2) After `sig_thread.join(timeout=5.0)`, assert first that `sig_thread` is no longer alive and that both stages succeeded, with an assertion message that names the stage, its wait time, whether `READY_1` or `READY_2` exists under `fake_state`, and the `event` names read from `run_dir / "events.jsonl"`. (3) Add an assertion message to `assert len(invocations) == 3` that lists each invocation's `index` and `session_flag` and the captured menu output (`out_stream.getvalue()`, last 2000 characters). Keep every existing assertion and its expected value unchanged: this step adds information to a failure and must not make any failing condition pass.
  - Depends on: none
  - Expected outcome: The test passes unchanged on a healthy run. When either SIGINT is never sent, or the host is invoked fewer than three times, the failure message names the stage, the invocation list, and the observed events.
  - Execution state: pending

### Task group 2: Reproduce and diagnose

- [ ] E-02 Create the findings record with `aw research new --research-kind findings --slug ctrlc-injection-flake-diagnosis --set ctrlc-flake --priority medium --summary "Reproduction attempts and diagnosis for the intermittent oc failure of test_consecutive_injections_in_one_attempt_both_hosts" --apply`. Run the reproduction matrix below on the E-01 revision and paste each command, its summary line, and its exit code (`echo rc=$?` directly after the command) into the record. Paste the full E-01 failure message for every failure observed. (a) Isolation: run `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"` 20 times in a loop. (b) CPU load: start 2 busy loops per CPU (`nproc`) with `timeout 300 python3 -c "while True: pass" &`, run 12 copies of command (a) concurrently, wait for all 12, then stop the busy loops. (c) Order randomization: run `python3 -m pytest -o addopts="" -q -p randomly --randomly-seed=<n> tests/test_ctrlc_prompt_injection.py` for seeds 1 to 10. (d) Full core suite: run bare `python3 -m pytest` 5 times and record each run's `Using --randomly-seed=` value (the run header) and its result line. For each failure in (d), rerun the same seed once with `python3 -m pytest -p randomly --randomly-seed=<seed>` and record whether it reproduces. (e) Slow-host bound: in a temporary, uncommitted copy of the test file under `tests/` (delete it afterwards), insert `time.sleep(float(os.environ.get("FAKE_START_DELAY", "0")))` after the `host = os.environ["FAKE_HOST"]` line of `_FAKE_HOST_SCRIPT`, and run the `[oc]` case with `FAKE_START_DELAY` set to 3, 6, and 11. Then state in the record, as a conclusion separate from the measurements, which stage failed (from the E-01 message), or that no failure was reproduced. Do not state a root cause that the measurements do not show.
  - Depends on: E-01
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` with set `ctrlc-flake` and its metadata log. The record holds every matrix command with its result and exit code, every failure message observed, and a conclusion that either names the failing stage with its evidence or says "not reproduced".
  - Execution state: pending

### Task group 3: Fix and prevent recurrence

- [ ] E-03 Apply the fix that matches the E-02 conclusion, using this rule. (A) The failing stage is a runner behavior defect: the injection is lost or misrouted, a host invocation is missing although both SIGINTs were sent and handled, or a prompt, log, or event is not written. Fix it in the runner module that owns the stage (`agent_workflows/runner_stop.py` for the Ctrl-C menu and `ActiveTurnContext`, `agent_workflows/runners/oc.py::run_opencode` or `agent_workflows/runners/agy.py::run_agy_turn` for the per-line checkpoint and injection raise, `agent_workflows/runner_shared.py::_run_turn_with_prompt_injection` or `continue_session_turn` for the resume loop, `agent_workflows/runner_shutdown.py` for the child pause, resume, and reap). Do not change the test's expected values. (B) The failing stage is a test-harness wall-clock bound, or no failure was reproduced. Change the test harness only. Replace each fixed bound that F-05 lists (the two 10.0 s `_wait_until` waits, `sig_thread.join(timeout=5.0)`, and the 10.0 s `stall_timeout` default passed through `_build_state_and_item`) with a bound of at least 60 s for that test, named by one module-level constant with a comment that states it is a liveness ceiling, not a behavior check. Keep every assertion and every expected value unchanged. A wider ceiling changes only how long a genuinely hung run takes to fail; a passing run does not wait longer, because every wait ends as soon as its condition holds. Record in the findings record which branch was applied and why.
  - Depends on: E-02
  - Expected outcome: For branch A, a runner change that removes the diagnosed defect. For branch B, a test-only change in which no fixed bound below 60 s remains on the paths F-05 lists. In both branches, all assertions keep their expected values.
  - Execution state: pending
- [ ] E-04 Add a regression test to `tests/test_ctrlc_prompt_injection.py` that reproduces the diagnosed condition deterministically and passes only with the E-03 fix. For branch A, drive the failing runner stage directly through `runner_shared.execute_item_core` with the existing fake host (the pattern of `_run_execute_item_with_real_binding`) and assert on the observable result: invocations, prompt files, session logs, and `events.jsonl`. For branch B, add a `FAKE_START_DELAY` read to `_FAKE_HOST_SCRIPT` (default `0`, so existing tests are unchanged). Then add an `[oc]` and `[agy]` parametrized test that runs the consecutive-injection flow with a start delay longer than the old 10.0 s bound, for example 11 s, and asserts the same outcomes as `test_consecutive_injections_in_one_attempt_both_hosts`. If the new test takes longer than 2 s, mark it `pytest.mark.slow`, which removes it from the core tier, and add it to `tests/slow_allowlist.txt` as the file's own rule requires. Demonstrate sensitivity: revert only the E-03 change, confirm that the new test fails, then restore the change.
  - Depends on: E-03
  - Expected outcome: A regression test that fails without the E-03 fix and passes with it. Its tier marker is consistent with `tests/slow_allowlist.txt`.
  - Execution state: pending
- [ ] E-05 If E-03 applied branch A (a runner change), add one entry under the pending `## 2.0.0` heading of `CHANGELOG.md`, in plain prose with no em or en dashes, that states the user-visible effect of the fix on Ctrl-C prompt injection. If E-03 applied branch B (test-only), change nothing in `CHANGELOG.md`, and acknowledge the unmodified path at finalize with `--scope-ack CHANGELOG.md=test-only fix`.
  - Depends on: E-03
  - Expected outcome: A CHANGELOG entry exists exactly when production behavior changed.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The test under investigation is `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts`, module marker `pytestmark = pytest.mark.core`, skipped on Windows (`_SKIP_WIN32_SIGINT`). It writes the fake host from the `_FAKE_HOST_SCRIPT` string through `tests/support.py::make_fake_executable`, and it runs `runner_shared.execute_item_core` with a real host binding (`oc_runner._build_host_queue_binding` or `agy_runner._build_host_queue_binding`) through `_run_execute_item_with_real_binding`.
- The fake host in mode `two_injections` writes `READY_<n>` for invocations 1 and 2 and then waits up to 15 s (`wait_for_file`) for `TRIGGER_CHECKPOINT_<n>`. The test's scripted stdin writes that trigger file while it answers the menu. Invocation 3 is the final turn: it emits a checkpoint and exits 0.
- The runner raises `runner_stop.InjectPromptInterrupt` from the per-line loop in `runners/oc.py::run_opencode` (and the `agy` twin) when `active_turn.pending_injection` is set and the last observed event is a checkpoint (`checkpoint_observer.last_checkpoint_index == checkpoint_observer.events_seen`). `runner_shared._run_turn_with_prompt_injection` catches it, writes `prompts/<NN>-<id6>-inject-<k>-attempt-<n>.md`, appends `operator-prompt-injected`, and resumes the same session through `continue_session_turn` with `record_attempt=False`.
- The Ctrl-C handler is `runner_stop.install_stop_signal_handlers` (the inner `_sigint`). It shows the menu only when `runner_stop.interrupt_menu_is_safe` returns `True`. The test forces that with `AW_FORCE_INTERACTIVE_INTERRUPT=1`, but `AW_NONINTERACTIVE` or `CI` overrides it. `conftest.py` removes both variables at session start. `runner_stop.handle_interactive_interrupt` pauses tracked children with SIGSTOP (`runner_shutdown.pause_live_children`) while the menu is open.
- Before each OpenCode turn, `runners/oc.py::observe_opencode_policy` runs two extra host subprocesses (`<opencode> --version` and `<opencode> debug config`, timeout `_POLICY_PROBE_TIMEOUT_SECONDS` = 30.0). The `agy` runner has no such probe. This explains why `oc` turns start later than `agy` turns under the same load (F-03).
- Bare `python3 -m pytest` runs the core tier with `-n auto --dist=worksteal` and random test order (`pytest-randomly`, declared in `pyproject.toml`). Reproduce an order with `-p randomly --randomly-seed=<n>`; `pyproject.toml` says `-p no:randomly` hides an order bug instead of fixing it. A run that takes more than 2 s must be listed in `tests/slow_allowlist.txt`, as the "SLOW TESTS REPORT" at the end of every run states.
- `GUIDING_PRINCIPLES.md` section 16 and `AGENTS.md` forbid tests that read production source. Every test this plan adds must drive the runner and assert on outputs, files, and events.
- Concurrent work: pending plan `41cas-tex81` (Set `quickproof`) cites this backlog item as the carrier for the failure (its E-03 cites an existing item and files nothing) and edits only prompt constants in `agent_workflows/runner_shared.py`. This plan does not depend on it and must not edit its plan, review lane, or findings record. Pending plan `70gun-juh43` changes one mock target in a different test of the same file (`test_nogo_answer_clearing_injection_resumes_and_evaluates`). Keep that change if it is already on `main` when this plan executes.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

The authoring agent measured F-01 to F-06 on 2026-12-13 in this lane (12 CPUs, 1-minute load average about 3 before the runs), with temporary probe copies of the test file that were deleted afterwards. They guide the executor; they are not evidence for any `V-*` item.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Executed plan `39zuj-qah75`, `V-04` observed evidence | The only record of the failure is one line, `FAILED tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]`, in a run that took 255.40 s; the clean second run took 108.07 s. The failing assertion, its message, and the random seed were not recorded, so the failing stage is unknown. |
| F-02 | Authoring runs of the test in isolation, under load, and in the full suite | No failure reproduced. Isolated: `2 passed in 2.83s`. 6 concurrent copies with 14 busy loops: 6 of 6 passed. 12 concurrent copies with 36 busy loops: 12 of 12 passed (10.58 s to 12.49 s). The whole file plus `tests/test_runner_stop_interactive.py` and `tests/test_interrupt_tty_wedge.py` with `-n 6`, seeds 1 to 8: `45 passed` each time. The whole file, seeds 11, 22, 33, 44: `24 passed` each time. Two bare `python3 -m pytest` runs: `4872 passed, 1 skipped` each (rc 0 with the budget not enforced because of host load, and rc 1 for a core-tier budget overrun of 77.32 s, which Set `corebudget` owns). |
| F-03 | Probe that logged wait times in `_signal_twice` | Time from the first SIGINT to `READY_2`: `oc` 0.17 to 0.18 s idle and 0.43 to 0.58 s under load; `agy` 0.09 to 0.10 s idle and 0.24 to 0.28 s under load. Time from test start to `READY_1` under 24 busy loops: `oc` up to 2.43 s, `agy` up to 0.73 s. `oc` is consistently slower, which matches the extra policy-probe subprocesses in `observe_opencode_policy`. All values are far below the 10.0 s waits. |
| F-04 | Probe with a fake-host start delay (`FAKE_START_DELAY`) | `[oc]` with a 3 s delay: passed in 10.51 s. With 6 s: passed in 19.47 s. With 11 s: failed with `assert 0 == 3` on `len(invocations)`, and the runner printed `IPD 42fok-bap13 failed (interrupted)`. A host start slower than the 10.0 s bounds produces a failure of this class, and the current failure message does not name the stage. This shows a possible mechanism; it does not show that it caused the recorded failure. |
| F-05 | `tests/test_ctrlc_prompt_injection.py` | The test's fixed wall-clock bounds are the two `_wait_until(..., timeout=10.0)` calls in `_signal_twice`, `sig_thread.join(timeout=5.0)`, and `stall_timeout=10.0` (the `_build_state_and_item` default). When a wait times out, `_signal_twice` skips `os.kill` without recording anything, so the later failure appears as a wrong invocation count. The fake host's own 15 s `wait_for_file` is a fifth bound. |
| F-06 | Probe that sent the second SIGINT with `signal.pthread_kill` to the signalling thread instead of `os.kill` | The run passed but took 24.32 s instead of about 2 s. A signal handled by a thread other than the main thread does not wake the main thread's blocking read, so the handler waits for the next host output line. Whether the kernel delivered a process-directed SIGINT to a non-main thread in the recorded run is not known. The mechanism of this slowdown was not measured further. |

## Proposed changes (ordered, validatable)

1. `E-01`: Make the test record and report the stage that failed, without changing any expected value.
2. `E-02`: Run the reproduction matrix and record every command and result in a findings record.
3. `E-03`: Apply branch A (runner fix) or branch B (test-harness liveness ceiling), according to the E-02 conclusion.
4. `E-04`: Add a regression test that fails without the E-03 fix.
5. `E-05`: Add a CHANGELOG entry only if production behavior changed.

```mermaid
flowchart TD
    A["E-01: test names the failing stage"] --> B["E-02: run reproduction matrix"]
    B --> C{"Failure reproduced?"}
    C -->|Yes| D{"Failing stage"}
    C -->|No| G["Branch B: test-harness liveness ceiling of at least 60 s"]
    D -->|"Runner behavior defect"| F["Branch A: fix the owning runner module"]
    D -->|"Test-harness wall-clock bound"| G
    F --> H["E-04: regression test, red without fix, green with fix"]
    G --> H
    H --> I{"Branch A applied?"}
    I -->|Yes| J["E-05: CHANGELOG entry"]
    I -->|No| K["E-05: no CHANGELOG change; scope-ack"]
```

## Deferred / out of scope (with reason)

- Removing or shortening the `observe_opencode_policy` probes to speed up `oc` turns: out of scope. The probes are a recorded containment diagnostic (spec R4.2 cited in `runners/oc.py`), and F-03 shows they add well under 10 s.
  - Carrier-Declined: The probe cost is not shown to cause the failure; changing containment diagnostics is unrelated to this bug.
- The core-tier wall-time budget overrun seen in F-02: owned by Set `corebudget`.
  - Carrier: 71dum-mag86
- The required-evidence wording in runner prompts that let `39zuj-qah75` mark `V-04` as passed: owned by plan `41cas-tex81`.
  - Carrier: 41cas-tex81
- Editing executed plan `39zuj-qah75`: forbidden by the execution contract.
  - Carrier-Declined: The executed record stays unchanged; E-02 records new evidence separately.

## Scope check

- Over-scope: none. `agent_workflows/runner_stop.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, and `CHANGELOG.md` are declared because branch A of E-03 may need one of them. Acknowledge each unmodified declared path at finalize with `--scope-ack`. `.aw/records/meta/*.jsonl` is declared only for the findings record's metadata log, whose id6 is minted at execution.
- Under-scope: none. The unknown cause (F-01) is addressed by E-01 and E-02, the possible bound mechanism (F-04, F-05) by E-03 branch B, and a runner defect, if found, by E-03 branch A. E-04 guards each branch against recurrence.

## Required tests / validation

- `python3 -m pytest -o addopts="" -p no:randomly -q tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_adhoc_prompt_runner.py` (`V-01`, `V-03`, `V-04`).
- The reproduction matrix from E-02 (`V-02`).
- Bare `python3 -m pytest`, 5 runs, and `aw sanitize --agent` (`V-05`).
- `python3 -m mypy` on each production module changed in branch A (`V-03`).

## Spec / documentation sync

- No spec amendment. The Ctrl-C injection contract comes from executed plan `42fiq-bem43`, and this plan keeps its observable behavior. If branch A changes behavior that a spec under `.aw/records/specs/` describes, stop and record the conflict in the findings record instead of editing the spec, because no spec path is declared in `- Scope-Paths:`.
- `CHANGELOG.md` gains one entry only for branch A (E-05).

## Open questions

### OQ-01: May the test's liveness bounds be widened if the failure cannot be reproduced?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Resolved from repository evidence, no human decision needed. Backlog item `93xif-jut10` authorizes fixing "the test or behavior without weakening detection". F-04 shows that a slow host start beyond the 10.0 s bounds produces this failure class. A liveness ceiling bounds only how long a hung run takes to fail, and every wait ends as soon as its condition holds, so no assertion is removed or relaxed. E-01 keeps a future recurrence diagnosable. The findings record must say plainly when the cause was not reproduced, so the fix is not presented as a proven root-cause fix.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git diff tests/test_ctrlc_prompt_injection.py` hunks for E-01, showing that no existing `assert` line changed its expected value. Paste `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts"` output showing `2 passed`. Then show the diagnostics: in a temporary, uncommitted copy of the test, make `_FAKE_HOST_SCRIPT` skip writing `READY_2`, run the `[oc]` case, and paste the failure message, which must name the second wait stage, its wait time, the missing `READY_2`, and the event names. Delete the copy and paste `git status --short tests/` showing it is gone.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `ctrlc-flake`. Paste `grep -n` output from the record body that shows each matrix part (a) to (e) with its command, summary line, and `rc=` value, and the separate conclusion that names the failing stage or says "not reproduced". For part (d), paste the 5 `Using --randomly-seed=` header values and result lines. Paste `aw research check-refs` output showing no dangling citation from the new record.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the findings-record line that names the applied branch (A or B) and its reason. For branch A, paste the `git diff` of the changed runner module and `python3 -m mypy <changed module>` with exit 0. For branch B, paste the `git diff tests/test_ctrlc_prompt_injection.py` hunk that shows the new ceiling constant and its uses at every bound F-05 lists, and paste `grep -n "timeout=10.0\|timeout=5.0" tests/test_ctrlc_prompt_injection.py` output that shows none of those bounds remains in `test_consecutive_injections_in_one_attempt_both_hosts` or its helpers. For either branch, paste `git diff` evidence that no `assert` expected value in the file changed, and `python3 -m pytest -o addopts="" -p no:randomly -q tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_adhoc_prompt_runner.py` output with 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the new test's name and `python3 -m pytest -o addopts="" -p no:randomly -q "tests/test_ctrlc_prompt_injection.py::<new test>"` output showing it passed. Paste the sensitivity demonstration: the failing output (red) with only the E-03 change reverted, the passing output (green) after restoring it, and `git diff --stat` after the restore showing the E-03 files back in their E-03 state. If the test is marked `slow`, paste the `tests/slow_allowlist.txt` diff line naming it. Otherwise paste the "SLOW TESTS REPORT" line `0 unlisted slow tests` from a core run that includes it.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: for branch A, paste the `git diff CHANGELOG.md` hunk under `## 2.0.0` and `grep -nP '[\x{2013}\x{2014}]'` output restricted to the new lines showing no em or en dash. For branch B, paste `git diff --stat main -- CHANGELOG.md` showing no change. For either branch, paste 5 bare `python3 -m pytest` result lines, each with its `Using --randomly-seed=` value and its exit code from `echo rc=$?`, showing 0 failed tests in each run and no failure of any test in `tests/test_ctrlc_prompt_injection.py`. A nonzero exit with 0 failed tests is accepted only when its core wall-time budget banner is pasted and the overrun is attributed to Set `corebudget` (`71dum-mag86`). Any failed test makes this item `failed`. Paste `aw sanitize --agent` output with `"outcome":"clean"` for the final tree.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Item-Dependencies: none. This plan does not depend on `41cas-tex81` or `70gun-juh43` (see Project conventions). Open questions: `OQ-01` is resolved from repository evidence; none is open. Scope fence (declared `scope_paths` in `.aw/records/meta/62qez-yen27.jsonl`, inspected with `aw show 62qez-yen27`): `tests/test_ctrlc_prompt_injection.py`, `tests/slow_allowlist.txt`, `agent_workflows/runner_stop.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, `CHANGELOG.md`, the new `ctrlc-flake` findings record under `.aw/records/research/`, and its metadata log under `.aw/records/meta/`. Justify any other edit with `--scope-reason` at finalize, and acknowledge each declared path left unmodified with `--scope-ack`. Never edit executed plan `39zuj-qah75`, plan `41cas-tex81`, or their metadata logs. Do not weaken any assertion, and do not add `-p no:randomly` to the routine suite. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. Commit only scoped changes with `aw commit 62qez-yen27 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` and `aw ipd finalize` (worker-role processes must not invoke them). Outside a runner lane, run `aw ipd begin 62qez-yen27 --actor <agent/model>` before editing, and finalize only through `aw ipd finalize 62qez-yen27 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass`. Backlog item `93xif-jut10` stays `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 93xif-jut10` and `Blocks-Release: next`).

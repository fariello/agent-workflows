---
id: 95wuy-qup78
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95wuy-qup78.jsonl; use `aw show 95wuy-qup78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_ctrlc_prompt_injection slow-start sleep, test_runner_stop_triggers_e2e, and test_suite_slot_lock

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce test runtime across three signal-handling and lock-coordination test suites while preserving every real Portable Operating System Interface (POSIX) signal, lock, and liveness check:

1. Eliminate redundant slow-start sleep iterations in `tests/test_ctrlc_prompt_injection.py` (72.40s baseline across 8 slow tests in backlog `93tuh-kah85`; 27 collected tests total, of which 67.97s is `time.sleep(11)` across three invocations on two hosts) while keeping slow-start timeout-ceiling sensitivity from executed `62qez-yen27` intact.
2. Replace repeated git initialization and tighten pure polling intervals in `tests/test_runner_stop_triggers_e2e.py` (23.05s baseline across 7 collected tests in `93tuh-kah85`) while keeping real driver subprocesses and specification `62zek-fof27` Phase-0 invariants intact.
3. Overlap independent nested verification subprocesses in `tests/test_suite_slot_lock.py` (23.38s baseline across 5 slow tests in `93tuh-kah85`; 9 collected tests total) while preserving `StallWatchdog`, `SIGKILL`, and heartbeat timing margins from executed `47fes-tid84` and `78vih-vim66`.

Back all three suites with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_ctrlc_prompt_injection.py`

- [ ] E-01 Capture the pre-edit baseline timing and trim redundant slow-start sleeps and per-test git setup in `tests/test_ctrlc_prompt_injection.py` without weakening any signal, injection, or liveness-ceiling assertion:
  1. Before editing `tests/test_ctrlc_prompt_injection.py`, run `python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py` on the unmodified base commit and record the collected count, pass count, wall-clock duration, and `--durations=10` entries for `V-01`.
  2. In `tests/test_ctrlc_prompt_injection.py::_FAKE_HOST_SCRIPT`, read an optional integer `FAKE_START_DELAY_MAX_INV` environment variable (defaulting to unlimited when unset or empty, so callers setting only `FAKE_START_DELAY` behave identically). Create `state_dir` and compute `inv_index` from existing non-empty lines in `invocations.jsonl` before sleeping, apply `time.sleep(_start_delay)` only when `_start_delay > 0` and (`_max_delay_inv is None` or `inv_index <= _max_delay_inv`), and continue appending the invocation record to `invocations.jsonl` after the sleep so turn 1 remains silent until the slow start finishes.
  3. In `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts`, set `FAKE_START_DELAY="11"` and `FAKE_START_DELAY_MAX_INV="1"` (updating its docstring to note that the 11s delay runs on turn 1 rather than all three invocations). Turn 1 still sleeps 11s (above the old 10.0s `stall_timeout` and `_wait_until` bounds and above the old 5.0s `sig_thread.join` bound), preserving 100% of the sensitivity proof from executed `62qez-yen27` F-04 while removing 44s of redundant sleep across turns 2 and 3 on both hosts (`oc` and `agy`).
  4. Replace per-test `git init`, `git config`, `RecordBuilder`, and `git commit` in `tests/test_ctrlc_prompt_injection.py::_init_temp_repo` with a per-worker committed template cache keyed by `id6`: build each key once on top of `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` inside a process-isolated temporary directory registered via `tests/support.py::register_process_tempdir` (with a cache-reset callback), copy the cached repo into `tmp_path / "repo"` filtering transient git lock files (`maintenance.lock`, `gc.pid`, `auto-gc.pid`), and return `(repo, repo / rel_plan_path)` re-anchored onto the cloned repository.
  5. Verify sensitivity during execution: temporarily lower `tests/test_ctrlc_prompt_injection.py::_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` to `10.0`, confirm `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` fails cleanly, and immediately restore `60.0` (verified in `git diff` before commit).
  - Depends on: none
  - Expected outcome: Pre-edit baseline is captured, `tests/test_ctrlc_prompt_injection.py` passes with 0 failures and zero removed tests, sensitivity to lowering `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` to `10.0` is confirmed (with `60.0` restored), and combined `--durations=10` call durations across `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` and `[agy]` drop by about 44s (about 22s per host, from about 67.97s to about 24s).
  - Execution state: pending

### Task group 2: Optimize `tests/test_runner_stop_triggers_e2e.py` and `tests/test_suite_slot_lock.py`

- [ ] E-02 Capture the pre-edit baseline timing and optimize fixture setup and pure polling intervals in `tests/test_runner_stop_triggers_e2e.py` while keeping 100% real spawned `oc`/`agy` driver subprocesses, real POSIX `SIGINT`/`SIGTERM` signal delivery, `ps -eo` orphan verification, `fcntl.flock` lock checks, and Phase-0 invariants (specification `62zek-fof27` R1-R4) untouched:
  1. Before editing `tests/test_runner_stop_triggers_e2e.py`, run `python3 -m pytest -m "" tests/test_runner_stop_triggers_e2e.py` on the unmodified base commit and record the collected count, pass count, and wall-clock duration for `V-02`.
  2. In `tests/test_runner_stop_triggers_e2e.py::_make_repo`, replace `git init -q` and the two `git config` subprocesses with `tests/support.py::clone_template_git_repo(repo, with_commit=False)`, and narrow `git add -A` to `git add .gitignore README .aw/records`.
  3. Tighten pure polling intervals (never timeout ceilings or signal-escalation wait budgets) in `tests/test_runner_stop_triggers_e2e.py::_FAKE_CHILD` (`wait_stop` loop from `0.02` to `0.01`, and the `checkpoints` emission loop from `0.05` to `0.01` strictly when `mode == "checkpoints"`, keeping `0.05` for `mode == "ready"`) and `tests/test_runner_stop_triggers_e2e.py::_SignalledRun` (`wait_for_child_ready` and `wait_for_level` poll intervals from `0.02` to `0.01`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runner_stop_triggers_e2e.py` pass with 0 failures, zero removed tests (re-derived collected count after >= before), identical real-subprocess POSIX signal and Phase-0 invariant assertions, and honest before-and-after timings recorded.
  - Execution state: pending

- [ ] E-03 Capture the pre-edit baseline timing and optimize `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` while strictly preserving all real operating system (OS) file-lock, `SIGKILL`, `AW_SUITE_SLOT_TIMEOUT`, and `_HB_SECS` / `_STALL_SECS` (4.0s / 2.5s) heartbeat margins (per executed `47fes-tid84` and `78vih-vim66`, those margins are load-sensitive and must NOT be tightened):
  1. Before editing `tests/test_suite_slot_lock.py`, run `python3 -m pytest -m "" --durations=5 tests/test_suite_slot_lock.py` on the unmodified base commit and record the collected count, pass count, wall-clock duration, and `--durations=5` entries for `V-03`.
  2. In `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, record `t0 = time.monotonic()` and launch the three independent verification subprocesses (`fallback_proc`, `override_proc`, and `unittest_proc`) concurrently via `subprocess.Popen` while `handles` hold both ambient host slots (`0` and `1`). Collect them in shortest-to-longest timeout order (`unittest_proc` 15s, `override_proc` 45s/120s, `fallback_proc` 60s/180s) using remaining per-process timeouts computed from `t0`, compute `fallback_elapsed = time.monotonic() - t0` immediately when `fallback_proc.communicate` returns, and wrap collection in an inner `try ... finally` block that kills (`proc.kill()`) and reaps (`proc.wait(timeout=5)`) any still-running subprocess before the outer `finally` releases `handles`.
  3. Keep every pytest selector, environment variable (`XDG_RUNTIME_DIR`, `AW_SUITE_LOCK_DIR`, `AW_SUITE_SLOTS`, `AW_SUITE_SLOT_TIMEOUT`), assertion, and per-process timeout budget identical.
  4. Leave `test_stall_watchdog_heartbeat_e2e_oc`, `test_stall_watchdog_heartbeat_e2e_agy`, `test_slot_timeout_runs_anyway_with_warning`, `test_two_subprocesses_serialize_and_print_waiting_line`, `test_two_slots_concurrent_and_third_waits`, and the `SIGKILL` recovery tests untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_suite_slot_lock.py` pass with 0 failures, zero removed tests (re-derived collected count after >= before), zero orphaned subprocesses, zero load-flakiness regressions, and `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` trims about 1s to 1.5s by overlapping `override_proc` and `unittest_proc` with `fallback_proc`.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits, verify types, timings, and the core merge gate, and run all three post-commit mutation probes:
  1. Confirm `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` is `60.0` in `git diff tests/test_ctrlc_prompt_injection.py`, then commit the three declared test files via `aw commit 95wuy-qup78 -- tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_triggers_e2e.py tests/test_suite_slot_lock.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  2. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (the core-tier merge gate), and post-edit `python3 -m pytest -m ""` timings on `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py` (comparing against the pre-edit baselines captured in `E-01` through `E-03`).
  3. Run all three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all three suites pass with 0 failures and recorded before-and-after timing deltas, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Measuring `tests/test_ctrlc_prompt_injection.py` (27 collected tests; 8 slow tests `>= 0.5s` totaling 72.40s in backlog `93tuh-kah85`) under `pytest -m "" --durations=0 --durations-min=0.5` showed 67.97s out of 72.55s (93.7%) comes solely from `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` (34.15s) and `[agy]` (33.82s), because `_FAKE_HOST_SCRIPT` sleeps `FAKE_START_DELAY=11` on all three invocations (`inv_index` 1, 2, and 3) even though invocation 3 runs after both injections are complete and invocation 1 alone exercises the widened `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` constant (`stall_timeout`, `wait_ready_1`, and `sig_thread.join`, matching executed `62qez-yen27` F-04).
- Measuring `tests/test_suite_slot_lock.py` (9 collected tests; 5 slow tests `>= 0.5s` totaling 23.38s in `93tuh-kah85`) showed `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (7.16s) runs `fallback_proc` (5.16s), `override_proc` (0.83s), and `unittest_proc` sequentially while all three test independent isolated lock environments against the same held ambient host slots (`0` and `1`), whereas `test_stall_watchdog_heartbeat_e2e_oc` (6.89s) and `_agy` (6.84s) spend their time in load-sensitive `_HB_SECS` (4.0s) and `_STALL_SECS` (2.5s) OS heartbeat waits that executed `47fes-tid84` and `78vih-vim66` explicitly require preserving.
- Measuring `tests/test_runner_stop_triggers_e2e.py` (7 collected tests; 23.05s in `93tuh-kah85`) showed 7 real-subprocess POSIX signal tests at 1.22s to 1.45s each isolated, each currently spawning `git init` + `git config` (x2) + `git add -A` + `git commit` per test.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_ctrlc_prompt_injection.py` (27 collected tests; 72.40s across 8 slow tests in backlog `93tuh-kah85`, #1 slowest file) sleeps 11s on all three fake-host invocations per host (66s of pure sleep across `[oc]` and `[agy]`), whereas sleeping 11s on turn 1 alone exercises the full widened `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` contract from `62qez-yen27` and saves about 44s of combined call duration. |
| F-02 | Low | Low | Performance | `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (7.16s; 9 collected tests in file) runs three independent verification subprocesses sequentially while holding the same ambient slots instead of overlapping them with `subprocess.Popen`. |
| F-03 | Low | Low | Performance | `tests/test_runner_stop_triggers_e2e.py` (7 collected tests; 23.05s in backlog, 9.59s isolated) runs per-test `git init` / `git config` / `git add -A` and uses 20ms to 50ms polling sleeps around real POSIX signal tests. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Limit FAKE_START_DELAY to turn 1 and cache per-id6 template repo in test_ctrlc_prompt_injection.py"] --> E4["E-04: Commit changes, verify mypy, core pytest, and timings, and run 3 mutation probes"]
    E2["E-02: Use clone_template_git_repo and 10ms poll intervals in test_runner_stop_triggers_e2e.py"] --> E4
    E3["E-03: Run independent slot-lock verification subprocesses concurrently in test_suite_slot_lock.py"] --> E4
```

1. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Capture the pre-edit baseline, add `FAKE_START_DELAY_MAX_INV` support to `_FAKE_HOST_SCRIPT`, set `FAKE_START_DELAY_MAX_INV="1"` on `test_consecutive_injections_survive_slow_host_start_both_hosts`, cache `_init_temp_repo` per `id6` on `clone_template_git_repo` with `register_process_tempdir`, and confirm turn-1 sensitivity against lowering `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`.
2. **`tests/test_runner_stop_triggers_e2e.py` (Remediation Risk: Low):** Capture the pre-edit baseline, switch `_make_repo` to `clone_template_git_repo` with narrow `git add`, and tighten pure polling intervals from 20ms/50ms to 10ms without altering any real POSIX signal or Phase-0 invariant check.
3. **`tests/test_suite_slot_lock.py` (Remediation Risk: Low):** Capture the pre-edit baseline and launch `fallback_proc`, `override_proc`, and `unittest_proc` concurrently via `subprocess.Popen` (with shortest-first timeout collection and inner `finally` straggler cleanup) inside `test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, leaving `_HB_SECS`, `_STALL_SECS`, `AW_SUITE_SLOT_TIMEOUT`, and `SIGKILL` tests untouched.
4. **Commit, verify timings and core gate, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after `pytest -m ""` timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 3 target test files (`tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py`) and zero production files.
- Under-scope: none. Covers backlog `93tuh-kah85` target files #1, #8, and #9 with honest preservation of irreducible OS timer/signal margins and post-commit mutation probes.

## Required tests / validation

- Same-host before (captured in `E-01` through `E-03` prior to edits) and after `python3 -m pytest -m ""` collected counts, pass counts, and wall-clock timings for `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py`.
- Temporary sensitivity verification confirming `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` still fails if `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` is lowered to `10.0` (and confirming `60.0` is restored).
- Bare `python3 -m pytest` (core-tier merge gate, pasting the `N passed` summary line).
- `python3 -m mypy agent_workflows` (0 issues).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test setups and polling cadence only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85`, executed `62qez-yen27`, and executed `78vih-vim66` establish all sensitivity, load-margin, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host before (from `E-01` prior to edits) and after `python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), about 44s reduction in combined `--durations=10` call durations across `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` and `[agy]` (about 22s per host), plus pasted evidence from the temporary sensitivity check proving `[oc]` still fails when `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` is lowered to `10.0` (and confirming `60.0` is restored before commit).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-02` prior to edits) and after `python3 -m pytest -m "" tests/test_runner_stop_triggers_e2e.py` outputs confirming 0 failures, zero removed tests (re-derived collected and pass counts after >= before; 7 collected at authoring), preserved real POSIX signal delivery and `62zek-fof27` Phase-0 invariant assertions, and honest before-and-after timing delta.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host before (from `E-03` prior to edits) and after `python3 -m pytest -m "" --durations=5 tests/test_suite_slot_lock.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), preserved `_HB_SECS` / `_STALL_SECS` / `SIGKILL` / `AW_SUITE_SLOT_TIMEOUT` margins, and lower call duration for `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (noting host load).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (`N passed` summary line, 0 failures), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/runner_stop.py::handle_interactive_interrupt` (`--op return-none`) against `tests/test_ctrlc_prompt_injection.py`, (2) `agent_workflows/runner_stop.py::read_stop_request` (`--op raise`) against `tests/test_runner_stop_triggers_e2e.py`, and (3) `agent_workflows/suite_cache.py::suite_slot` (`--op raise`) against `tests/test_suite_slot_lock.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 95wuy-qup78 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 95wuy-qup78 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 95wuy-qup78 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

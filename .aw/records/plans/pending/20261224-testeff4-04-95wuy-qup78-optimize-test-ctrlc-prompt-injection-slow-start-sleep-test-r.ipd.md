---
id: 95wuy-qup78
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/95wuy-qup78.jsonl; use `aw show 95wuy-qup78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_ctrlc_prompt_injection slow-start sleep, test_runner_stop_triggers_e2e, and test_suite_slot_lock

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant slow-start sleep iterations in `tests/test_ctrlc_prompt_injection.py` (72.40s baseline, of which 67.97s is pure `time.sleep(11)` across three invocations on two hosts), replace repeated git initialization and loosen pure poll delays in `tests/test_runner_stop_triggers_e2e.py` (23.05s baseline), and overlap independent nested verification subprocesses in `tests/test_suite_slot_lock.py` (23.38s baseline) while strictly preserving real Portable Operating System Interface (POSIX) signal delivery, `StallWatchdog` / `SIGKILL` / heartbeat timing margins, and slow-start timeout-ceiling sensitivity from executed `62qez-yen27`, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_ctrlc_prompt_injection.py`

- [ ] E-01 Trim redundant slow-start sleeps and per-test git setup in `tests/test_ctrlc_prompt_injection.py` without weakening any signal, injection, or liveness-ceiling assertion:
  1. In `tests/test_ctrlc_prompt_injection.py::_FAKE_HOST_SCRIPT`, read an optional integer `FAKE_START_DELAY_MAX_INV` environment variable (defaulting to unlimited when unset, so callers setting only `FAKE_START_DELAY` behave identically). Apply `time.sleep(_start_delay)` only when `_start_delay > 0` and `inv_index <= _max_delay_inv` (by computing `inv_index` from `invocations.jsonl` before the sleep, or checking existing lines in `inv_file` before sleeping).
  2. In `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts`, set `FAKE_START_DELAY="11"` and `FAKE_START_DELAY_MAX_INV="1"` (updating its docstring to note that the 11s delay runs on turn 1 rather than all three invocations). Turn 1 still sleeps 11s (> the old 10.0s `stall_timeout` and `_wait_until` bounds and > the old 5.0s `sig_thread.join` bound), preserving 100% of the sensitivity proof from executed `62qez-yen27` F-04 (reverting `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` back to `10.0` still fails immediately on turn 1), while removing 44s of redundant sleep across turns 2 and 3 on both hosts (`oc` and `agy`).
  3. Replace per-test `git init` and `git config` in `tests/test_ctrlc_prompt_injection.py::_init_temp_repo` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registered via `tests/support.py::register_process_tempdir`, filtering transient git lock files on copy).
  4. Verify sensitivity during execution: confirm (via a temporary check, reverted immediately) that reverting `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` to `10.0` still causes `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` to fail cleanly.
  - Depends on: none
  - Expected outcome: `tests/test_ctrlc_prompt_injection.py` passes with 0 failures, zero removed tests, confirmed sensitivity to reverting `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`, and ~44s wall-clock reduction across the two slow-start tests (from 67.97s to ~24s).
  - Execution state: pending

### Task group 2: Optimize `tests/test_runner_stop_triggers_e2e.py` and `tests/test_suite_slot_lock.py`

- [ ] E-02 Optimize fixture setup and pure polling intervals in `tests/test_runner_stop_triggers_e2e.py` while keeping 100% real spawned `oc`/`agy` driver subprocesses, real POSIX `SIGINT`/`SIGTERM` signal delivery, `ps -eo` orphan verification, `fcntl.flock` lock checks, and Phase-0 invariants untouched:
  1. In `tests/test_runner_stop_triggers_e2e.py::_make_repo`, replace `git init -q` and the two `git config` subprocesses with `tests/support.py::clone_template_git_repo(repo, with_commit=False)`, and narrow `git add -A` to `git add .gitignore README .aw/records`.
  2. Tighten pure polling intervals (never timeout ceilings or signal-escalation wait budgets) in `tests/test_runner_stop_triggers_e2e.py::_FAKE_CHILD` (`wait_stop` loop from `0.02` to `0.01`, `checkpoints` / `ready` emission loop from `0.05` to `0.01` when `mode == "checkpoints"`) and `tests/test_runner_stop_triggers_e2e.py::_SignalledRun` (`wait_for_child_ready` and `wait_for_level` poll intervals from `0.02` to `0.01`).
  - Depends on: none
  - Expected outcome: All 7 tests in `tests/test_runner_stop_triggers_e2e.py` pass with 0 failures, zero removed tests, identical real-subprocess POSIX signal and Phase-0 invariant assertions, and honest before-and-after timings recorded.
  - Execution state: pending

- [ ] E-03 Optimize `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` while strictly preserving all real operating system (OS) file-lock, `SIGKILL`, `AW_SUITE_SLOT_TIMEOUT`, and `_HB_SECS` / `_STALL_SECS` (4.0s / 2.5s) heartbeat margins (per executed `47fes-tid84` and `78vih-vim66`, those margins are load-sensitive and must NOT be tightened):
  1. In `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, launch the three independent verification subprocesses (`fallback_proc`, `override_proc`, and `unittest_proc`) concurrently via `subprocess.Popen` while `handles` hold both ambient host slots (`0` and `1`), then collect each process's stdout, stderr, returncode, and elapsed time via `communicate(timeout=...)` inside a `try ... finally` block that terminates any straggler before releasing `handles`.
  2. Keep every single pytest selector, environment variable (`XDG_RUNTIME_DIR`, `AW_SUITE_LOCK_DIR`, `AW_SUITE_SLOTS`, `AW_SUITE_SLOT_TIMEOUT`), assertion, and timeout budget identical.
  3. Leave `test_stall_watchdog_heartbeat_e2e_oc`, `test_stall_watchdog_heartbeat_e2e_agy`, `test_slot_timeout_runs_anyway_with_warning`, `test_two_subprocesses_serialize_and_print_waiting_line`, `test_two_slots_concurrent_and_third_waits`, and the `SIGKILL` recovery tests completely untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_suite_slot_lock.py` pass with 0 failures, zero removed tests, zero load-flakiness regressions, and `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` trims ~1s to 1.5s by overlapping `override_proc` and `unittest_proc` with `fallback_proc`.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits across the three declared test files via `aw commit 95wuy-qup78 -- tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_triggers_e2e.py tests/test_suite_slot_lock.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows` and before-and-after `python3 -m pytest -m ""` timings, and run the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all three suites pass with 0 failures and recorded before-and-after timing deltas, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Measuring `tests/test_ctrlc_prompt_injection.py` under `pytest -m "" --durations=0 --durations-min=0.5` showed 67.97s out of 72.55s (93.7%) comes solely from `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` (34.15s) and `[agy]` (33.82s), because `_FAKE_HOST_SCRIPT` sleeps `FAKE_START_DELAY=11` on all three invocations (`inv_index` 1, 2, and 3) even though invocation 3 runs after both injections are complete and invocation 1 alone exercises the widened `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` constant (`stall_timeout`, `wait_ready_1`, and `sig_thread.join`, matching executed `62qez-yen27` F-04).
- Measuring `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (7.16s) showed `fallback_proc` takes 5.16s and `override_proc` takes 0.83s sequentially while both test independent read-only environments against the same held locks, whereas `test_stall_watchdog_heartbeat_e2e_oc` (6.89s) and `_agy` (6.84s) spend their time in load-sensitive `_HB_SECS` (4.0s) and `_STALL_SECS` (2.5s) OS heartbeat waits that executed `47fes-tid84` and `78vih-vim66` explicitly require preserving.
- Measuring `tests/test_runner_stop_triggers_e2e.py` showed 7 real-subprocess POSIX signal tests at 1.22s to 1.45s each, each currently spawning `git init` + `git config` (x2) + `git add -A` + `git commit` per test.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_ctrlc_prompt_injection.py` (72.40s, #1 slowest file in backlog `93tuh-kah85`) sleeps 11s on all three fake-host invocations per host (66s of pure sleep across `[oc]` and `[agy]`), whereas sleeping 11s on turn 1 alone exercises the full widened `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` contract from `62qez-yen27` and saves ~44s. |
| F-02 | Low | Low | Performance | `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (7.16s) runs three independent verification subprocesses sequentially while holding the same ambient slots instead of overlapping them with `subprocess.Popen`. |
| F-03 | Low | Low | Performance | `tests/test_runner_stop_triggers_e2e.py` (23.05s in backlog, 9.59s isolated) runs per-test `git init` / `git config` / `git add -A` and uses 20ms to 50ms polling sleeps around real POSIX signal tests. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Limit FAKE_START_DELAY to turn 1 and cache template repo in test_ctrlc_prompt_injection.py"] --> E4["E-04: Commit changes, run mypy and timings, and run 3 mutation probes"]
    E2["E-02: Use clone_template_git_repo and 10ms poll intervals in test_runner_stop_triggers_e2e.py"] --> E4
    E3["E-03: Run independent slot-lock verification subprocesses concurrently in test_suite_slot_lock.py"] --> E4
```

1. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Add `FAKE_START_DELAY_MAX_INV` support to `_FAKE_HOST_SCRIPT`, set `FAKE_START_DELAY_MAX_INV="1"` on `test_consecutive_injections_survive_slow_host_start_both_hosts`, cache `_init_temp_repo` on `clone_template_git_repo` with `register_process_tempdir`, and confirm turn-1 sensitivity against reverting `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`.
2. **`tests/test_runner_stop_triggers_e2e.py` (Remediation Risk: Low):** Switch `_make_repo` to `clone_template_git_repo` with narrow `git add` and tighten pure polling intervals from 20ms/50ms to 10ms without altering any real POSIX signal or Phase-0 invariant check.
3. **`tests/test_suite_slot_lock.py` (Remediation Risk: Low):** Launch `fallback_proc`, `override_proc`, and `unittest_proc` concurrently via `subprocess.Popen` inside `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` while leaving `_HB_SECS`, `_STALL_SECS`, `AW_SUITE_SLOT_TIMEOUT`, and `SIGKILL` tests untouched.
4. **Commit, verify timings, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 3 target test files (`tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py`) and zero production files.
- Under-scope: none. Covers backlog `93tuh-kah85` target files #1, #8, and #9 with honest preservation of irreducible OS timer/signal margins and post-commit mutation probes.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, and `tests/test_suite_slot_lock.py`.
- Temporary sensitivity verification confirming `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` still fails if `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` is reverted to `10.0`.
- `python3 -m mypy agent_workflows` (0 issues).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal test setups and polling cadence only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85`, executed `62qez-yen27`, and executed `78vih-vim66` establish all sensitivity, load-margin, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), ~44s reduction across `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` and `[agy]`, plus pasted evidence from the temporary sensitivity check proving `[oc]` still fails when `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS` is lowered to `10.0` (and confirming `60.0` is restored before commit).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runner_stop_triggers_e2e.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (7 passed before and after), preserved real POSIX signal delivery and Phase-0 invariant assertions, and honest before-and-after timing delta.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" --durations=5 tests/test_suite_slot_lock.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), preserved `_HB_SECS` / `_STALL_SECS` / `SIGKILL` / `AW_SUITE_SLOT_TIMEOUT` margins, and measurable reduction in `test_unit_tests_calling_run_suite_check_ignore_held_host_slots`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/runner_stop.py::handle_interactive_interrupt` (`--op return-none`) against `tests/test_ctrlc_prompt_injection.py`, (2) `agent_workflows/runner_stop.py::read_stop_request` (`--op return-none`) against `tests/test_runner_stop_triggers_e2e.py`, and (3) `agent_workflows/suite_cache.py::suite_slot` (`--op raise`) against `tests/test_suite_slot_lock.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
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

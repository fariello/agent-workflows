---
id: 26pew-vop38
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/26pew-vop38.jsonl; use `aw show 26pew-vop38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_ctrlc_prompt_injection probes and overlap heartbeat checks in test_suite_slot_lock

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce remaining non-timer overhead in `tests/test_ctrlc_prompt_injection.py` (28.00s across 8 slow tests in backlog `36vip-buv51`; 27.77s across 7 slow tests isolated) and overlap the independent heartbeat-child (4.0s) and control-child (2.5s) subcases inside `tests/test_suite_slot_lock.py` (21.73s across 5 slow tests in backlog; 21.87s isolated) while strictly preserving every irreducible operating system (OS) timer, Portable Operating System Interface (POSIX) signal, lock, and liveness-ceiling margin (`_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` and 11s turn-1 `FAKE_START_DELAY` from `62qez-yen27`, and `_HB_SECS = 4.0` / `_STALL_SECS = 2.5` from `47fes-tid84` and `78vih-vim66`). Back both suites with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Eliminate redundant probes in `tests/test_ctrlc_prompt_injection.py`

- [x] E-01 Capture the pre-edit baseline timing for `tests/test_ctrlc_prompt_injection.py`, then remove redundant fake-binary policy and OS sandbox probe subprocesses across non-sandbox `oc` and `agy` prompt-injection tests while strictly preserving the 11s turn-1 slow-start sensitivity floor:
  1. Before editing `tests/test_ctrlc_prompt_injection.py`, run `python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py` on the unmodified base commit and record the pass summary, wall-clock duration, and per-test `--durations=10` entries for `V-01`.
  2. In `tests/test_ctrlc_prompt_injection.py::_run_execute_item_with_real_binding` and the three direct `oc_runner.run_opencode` live-turn tests (`tests/test_ctrlc_prompt_injection.py::test_pre_session_id_refusal_live_turn_both_hosts`, `tests/test_ctrlc_prompt_injection.py::test_verifier_turn_refusal_after_session_id_emitted_both_hosts`, and `tests/test_ctrlc_prompt_injection.py::test_level3_and_level4_stop_take_precedence_over_pending_injection`, none of which assert policy observation), patch `agent_workflows/runners/oc.py::observe_opencode_policy` (returning `oc_runner.lane_containment.PolicyObservation(result="observed")`) and `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` (returning `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities()`), eliminating ~0.5s of redundant fake-binary `--version` / `debug config` and `aw-ll-probe` / `aw-deny-tcp-probe` subprocesses on every `[oc]` test.
  3. Confirm `"output_mode": "quiet"` remains set on `state["options"]` in `tests/test_ctrlc_prompt_injection.py::_build_state_and_item` (already present at line 828, keeping interactive `SIGINT` prompt injection driven by `AW_FORCE_INTERACTIVE_INTERRUPT=1` and `_TtyStringIO` unchanged so non-statusline tests do not spawn live ticker threads).
  4. Strictly preserve `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` in `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` on both `oc` and `agy` (never reduce the 11s turn-1 sensitivity floor below 10.0s, and verify zero deleted tests).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ctrlc_prompt_injection.py` pass with 0 failures, zero deleted tests, intact 11s turn-1 sensitivity and POSIX `SIGINT` handling, and measurable reduction across `[oc]` test durations (`test_bounded_wind_down_on_silent_child_both_hosts[oc]`, `test_consecutive_injections_in_one_attempt_both_hosts[oc]`, `test_end_to_end_sigint_prompt_injection_both_hosts[oc]`, and `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]`).
  - Execution state: performed

### Task group 2: Overlap heartbeat and control subcases in `tests/test_suite_slot_lock.py`

- [x] E-02 Capture the pre-edit baseline timing for `tests/test_suite_slot_lock.py`, then overlap the independent control-child (`_STALL_SECS = 2.5s`) subprocess with the in-process heartbeat-child (`_HB_SECS = 4.0s`) check inside both `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy` while preserving all OS timer margins verbatim:
  1. Before editing `tests/test_suite_slot_lock.py`, run `python3 -m pytest -m "" --durations=10 tests/test_suite_slot_lock.py` on the unmodified base commit and record the pass summary, wall-clock duration, and per-test `--durations=10` entries for `V-02`.
  2. Keep `_HB_SECS` (`5.0` on `win32`, `4.0` on POSIX) and `_STALL_SECS` (`3.0` on `win32`, `2.5` on POSIX) completely unchanged (per executed `47fes-tid84` and `78vih-vim66`, those margins are load-sensitive and must not be shortened).
  3. Inside `tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc` and `tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_agy`, initialize an isolated control repo under `tmp_path / "ctl"` via `tests/test_suite_slot_lock.py::_make_fake_agent_repo` with its own `lock_dir`, `run_id`, and `item_id6`, and run subcase 2 (the control child that must raise `agent_workflows/runner_shared.py::StallTimeout` after `_STALL_SECS`) in an isolated child Python process via `subprocess.Popen` (with `PYTHONPATH = str(_REPO_ROOT)`, `AW_SUITE_LOCK_DIR` pointed at the `ctl` lock directory, `AW_SUITE_SLOT_HELD` popped from the child environment, the same `observe_opencode_policy` / `record_host_posture` patches used by the existing subcase 2, and the real `oc_runipd.run_opencode` or `agy_runipd.run_agy_turn` call asserting `StallTimeout` is raised) launched immediately BEFORE subcase 1 (the heartbeat child running `_HB_SECS` in-process on the main thread). Collect the control subprocess in an inner `try ... finally` block (computing remaining timeout and killing/reaping any straggler cleanly) and assert `ctl_proc.returncode == 0` with stdout confirming `StallTimeout` was raised. Running subcase 2 in a separate process guarantees zero shared global state (`active_turn_context`, `os.environ`, or statusline) while overlapping the 2.5s control wait completely underneath the 4.0s heartbeat wait.
  4. Keep `test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, `test_slot_timeout_runs_anyway_with_warning`, `test_two_subprocesses_serialize_and_print_waiting_line`, `test_two_slots_concurrent_and_third_waits`, and `test_dead_holder_frees_slot_despite_leftover_file` completely intact.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_suite_slot_lock.py` pass with 0 failures, zero deleted tests, zero orphaned subprocesses, preserved `_HB_SECS` (4.0s) and `_STALL_SECS` (2.5s) margins, and combined call duration across `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy` drops by about 5.0s (from ~13.9s down to ~8.5s).
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-03 Commit the `E-01` and `E-02` edits across the two declared test files via `aw commit 26pew-vop38 -- tests/test_ctrlc_prompt_injection.py tests/test_suite_slot_lock.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), post-edit `python3 -m pytest -m "" --durations=10` timings on both files, and the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and both suites pass with 0 failures and measured before-and-after timing reductions, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Measuring `tests/test_ctrlc_prompt_injection.py` (28.00s in backlog `36vip-buv51`; 27.77s across 7 slow tests isolated) showed 23.94s (86.2%) is the intentional, irreducible 11s turn-1 slow-start sensitivity floor across `test_consecutive_injections_survive_slow_host_start_both_hosts[agy]` (12.15s) and `[oc]` (11.79s) from executed `62qez-yen27` F-04 and Wave 4 `95wuy-qup78`. On every `[oc]` test, `tests/test_ctrlc_prompt_injection.py::_run_execute_item_with_real_binding` still incurs ~0.5s extra overhead over `[agy]` (`1.13s vs 0.62s`, `0.79s vs 0.58s`) because `agent_workflows/runners/oc.py::observe_opencode_policy` and `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` are not patched.
- Measuring `tests/test_suite_slot_lock.py` (21.73s in backlog `36vip-buv51`; 21.87s across 5 slow tests isolated) showed `test_stall_watchdog_heartbeat_e2e_agy` (7.03s) and `test_stall_watchdog_heartbeat_e2e_oc` (6.89s) run their independent heartbeat-child (`_HB_SECS = 4.0s`) and control-child (`_STALL_SECS = 2.5s`) subcases sequentially (~6.5s+ each), while `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` (6.43s) intentionally exercises real `run_suite_check` via `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts` (5.42s). Because `agent_workflows/runners/agy.py::run_agy_turn` updates process-wide `active_turn_context` and statusline state, overlapping subcase 2 via an isolated child subprocess avoids all thread-safety hazards while preserving `_HB_SECS` and `_STALL_SECS` verbatim.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance | `tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc` (6.89s) and `test_stall_watchdog_heartbeat_e2e_agy` (7.03s) execute independent heartbeat (`4.0s`) and control (`2.5s`) subcases sequentially, adding ~5.0s of avoidable wait time that can be safely overlapped via an isolated control-child subprocess without shortening `_HB_SECS` or `_STALL_SECS`. |
| F-02 | Low | Low | Performance | `tests/test_ctrlc_prompt_injection.py` leaves `observe_opencode_policy` and `ensure_frozen_host_capabilities` unpatched in `_run_execute_item_with_real_binding` (adding ~0.5s per `[oc]` test), while its remaining ~24s across `test_consecutive_injections_survive_slow_host_start_both_hosts` is the intentional 11s turn-1 sensitivity floor that must stay intact. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Patch observe_opencode_policy and sandbox probes in test_ctrlc_prompt_injection.py (keep quiet mode and 11s turn-1 floor)"] --> E3["E-03: Commit changes, verify mypy, timings, core pytest, and 2 mutation probes"]
    E2["E-02: Overlap isolated control-child subprocess (2.5s) with in-process heartbeat check (4.0s) in test_suite_slot_lock.py"] --> E3
```

1. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Patch `observe_opencode_policy` and `ensure_frozen_host_capabilities` (using `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities`) in `_run_execute_item_with_real_binding` and the three direct `oc_runner.run_opencode` live-turn tests, while preserving `"output_mode": "quiet"` in `_build_state_and_item` and the 11s turn-1 `FAKE_START_DELAY` and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` floor.
2. **`tests/test_suite_slot_lock.py` (Remediation Risk: Low):** Run the control-child (`_STALL_SECS`) subcase in an isolated `subprocess.Popen` child overlapped with the in-process heartbeat-child (`_HB_SECS`) subcase in both `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy`, with deterministic straggler cleanup and zero changes to `_HB_SECS` or `_STALL_SECS`.
3. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the two test files via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py` and zero production files.
- Under-scope: none. Covers backlog `36vip-buv51` target files #6 and #10 honestly without weakening any irreducible OS timer or sensitivity floor, backed by post-commit mutation probes.

## Required tests / validation

- Same-host before (captured in `E-01` and `E-02` prior to edits) and after `python3 -m pytest -m "" --durations=10` pass summaries, wall-clock timings, and per-test durations for `tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py`, plus `git diff` confirming zero deleted tests/cases/assertions and preserved sensitivity/timer constants.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test probe patching and subcase overlap only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51`, executed `62qez-yen27`, executed `47fes-tid84`, executed `78vih-vim66`, and executed Wave 4 plan `95wuy-qup78` establish all sensitivity, load-margin, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual same-host before (from `E-01`) and after `python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py` outputs confirming 0 failures and reduced `[oc]` test durations, plus `git diff tests/test_ctrlc_prompt_injection.py` confirming zero deleted test functions, cases, or assertions, preserved `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` slow-start floor, and zero code-pinning checks (`inspect`, `ast`, regex, or line-count checks).
  - Observed evidence:
    - Pre-edit baseline on unmodified base commit `a104fcb0807a47e7a1039076466e7115a20e02d5` (`python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py`, exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= slowest 10 durations =============================
      12.38s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[agy]
      11.93s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[oc]
      1.94s call     tests/test_ctrlc_prompt_injection.py::test_bounded_wind_down_on_silent_child_both_hosts[agy]
      1.67s call     tests/test_ctrlc_prompt_injection.py::test_end_to_end_sigint_prompt_injection_both_hosts[agy]
      1.45s call     tests/test_ctrlc_prompt_injection.py::test_end_to_end_sigint_prompt_injection_both_hosts[oc]
      1.16s call     tests/test_ctrlc_prompt_injection.py::test_bounded_wind_down_on_silent_child_both_hosts[oc]
      0.87s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]
      0.61s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[agy]
      0.44s call     tests/test_ctrlc_prompt_injection.py::test_level3_and_level4_stop_take_precedence_over_pending_injection[3-oc]
      0.37s call     tests/test_ctrlc_prompt_injection.py::test_verifier_turn_refusal_after_session_id_emitted_both_hosts[oc]
      27 passed in 25.99s
      ```
    - Post-edit timing on committed `41541a95832f8cbb620e647da2c6055d1065e884` (`python3 -m pytest -m "" --durations=10 tests/test_ctrlc_prompt_injection.py`, exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= slowest 10 durations =============================
      12.07s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[oc]
      11.72s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts[agy]
      0.98s call     tests/test_ctrlc_prompt_injection.py::test_bounded_wind_down_on_silent_child_both_hosts[agy]
      0.90s call     tests/test_ctrlc_prompt_injection.py::test_bounded_wind_down_on_silent_child_both_hosts[oc]
      0.90s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[agy]
      0.83s call     tests/test_ctrlc_prompt_injection.py::test_end_to_end_sigint_prompt_injection_both_hosts[agy]
      0.80s call     tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]
      0.59s call     tests/test_ctrlc_prompt_injection.py::test_end_to_end_sigint_prompt_injection_both_hosts[oc]
      0.21s call     tests/test_ctrlc_prompt_injection.py::test_level3_and_level4_stop_take_precedence_over_pending_injection[3-oc]
      0.18s call     tests/test_ctrlc_prompt_injection.py::test_verifier_turn_refusal_after_session_id_emitted_both_hosts[oc]
      27 passed in 29.28s
      ```
      (An earlier post-edit run of the exact same code finished in `25.55s` with `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` at `11.75s`, `test_end_to_end_sigint_prompt_injection_both_hosts[oc]` at `0.50s`, and `test_bounded_wind_down_on_silent_child_both_hosts[oc]` at `0.80s`; wall time varies slightly depending on whether pytest-randomly schedules both 12s slow-start tests onto the same xdist worker, while top-10 call duration dropped from `32.82s` to `29.18s`, and non-11s-floor top-8 call duration dropped from `8.51s` to `5.39s` (-36.7%), with every `[oc]` test reduced: `end_to_end_sigint[oc]` `1.45s -> 0.59s`, `bounded_wind_down[oc]` `1.16s -> 0.90s`, `consecutive_injections[oc]` `0.87s -> 0.80s`, `precedence[3-oc]` `0.44s -> 0.21s`, and `verifier_turn_refusal[oc]` `0.37s -> 0.18s`.)
    - `git diff a104fcb0807a47e7a1039076466e7115a20e02d5..41541a95832f8cbb620e647da2c6055d1065e884 -- tests/test_ctrlc_prompt_injection.py` (`+57/-0` lines, additive only; `old=18 new=18 deleted=[]` test functions): imports `host_sandbox_profile`, defines `_fake_non_sandbox_capabilities` returning `host_sandbox_profile.HostSandboxCapabilities(supports_fresh_verifier_session=True)` (decision `D-01`: `execute_item_core` enforces `preflight_host_capabilities("execute", ...)` which requires `supports_fresh_verifier_session=True` and fails closed on all-False `HostSandboxCapabilities()`), and patches `oc_runner.observe_opencode_policy` (returning `oc_runner.lane_containment.PolicyObservation(result="observed")`) and `runner_shared.ensure_frozen_host_capabilities` in `_run_execute_item_with_real_binding` and the three direct live-turn tests (`test_pre_session_id_refusal_live_turn_both_hosts`, `test_verifier_turn_refusal_after_session_id_emitted_both_hosts`, `test_level3_and_level4_stop_take_precedence_over_pending_injection`). Preserves `"output_mode": "quiet"` (line 831), `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` (line 46), `FAKE_START_DELAY = "11"` (line 1315), and `FAKE_START_DELAY_MAX_INV = "1"` (line 1316). Zero deleted test functions, cases, or assertions, and zero code-pinning checks.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-02`) and after `python3 -m pytest -m "" --durations=10 tests/test_suite_slot_lock.py` outputs confirming 0 failures and ~5s combined call-duration reduction across `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy`, plus `git diff tests/test_suite_slot_lock.py` confirming zero deleted test functions, cases, or assertions, unchanged `_HB_SECS` and `_STALL_SECS` margins, deterministic straggler cleanup, and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline on unmodified base commit `a104fcb0807a47e7a1039076466e7115a20e02d5` (`python3 -m pytest -m "" --durations=10 tests/test_suite_slot_lock.py`, exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= slowest 10 durations =============================
      6.90s call     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc
      6.90s call     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_agy
      5.52s call     tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots
      1.06s call     tests/test_suite_slot_lock.py::test_slot_timeout_runs_anyway_with_warning
      0.45s call     tests/test_suite_slot_lock.py::test_dead_holder_frees_slot_despite_leftover_file
      0.43s call     tests/test_suite_slot_lock.py::test_two_subprocesses_serialize_and_print_waiting_line
      0.43s call     tests/test_suite_slot_lock.py::test_two_slots_concurrent_and_third_waits
      0.41s call     tests/test_suite_slot_lock.py::test_nested_guard_with_and_without_marker
      9 passed in 9.06s
      ```
    - Post-edit timing on committed `41541a95832f8cbb620e647da2c6055d1065e884` (`python3 -m pytest -m "" --durations=10 tests/test_suite_slot_lock.py`, exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= slowest 10 durations =============================
      5.45s call     tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots
      4.40s call     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc
      4.39s call     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_agy
      1.07s call     tests/test_suite_slot_lock.py::test_slot_timeout_runs_anyway_with_warning
      0.50s call     tests/test_suite_slot_lock.py::test_dead_holder_frees_slot_despite_leftover_file
      0.44s call     tests/test_suite_slot_lock.py::test_two_slots_concurrent_and_third_waits
      0.43s call     tests/test_suite_slot_lock.py::test_two_subprocesses_serialize_and_print_waiting_line
      0.41s call     tests/test_suite_slot_lock.py::test_nested_guard_with_and_without_marker
      9 passed in 7.46s
      ```
      Combined call duration across `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy` dropped from `13.80s` (`6.90s + 6.90s`) to `8.79s` (`4.40s + 4.39s`), a reduction of `5.01s` (-36.3%), with wall-clock time dropping from `9.06s` to `7.46s` and 0 failures.
    - `git diff a104fcb0807a47e7a1039076466e7115a20e02d5..41541a95832f8cbb620e647da2c6055d1065e884 -- tests/test_suite_slot_lock.py` (`+218/-90` lines; `old=9 new=9 deleted=[]` test functions): adds `_CONTROL_SUBCASE_SCRIPT`, `_launch_control_subcase`, and `_reap_control_subcase`; inside both `test_stall_watchdog_heartbeat_e2e_oc` and `test_stall_watchdog_heartbeat_e2e_agy`, initializes an isolated `tmp_path / "ctl"` repo via `_make_fake_agent_repo` with its own `lock_dir`, `run_id`, and `item_id6`, launches the control child subprocess (`PYTHONPATH = str(_REPO_ROOT)`, `AW_SUITE_LOCK_DIR = str(ctl_lock_dir)`, `AW_SUITE_SLOT_HELD` popped, `start_new_session=True` on POSIX, preserving `observe_opencode_policy` / `record_host_posture` mocks) before the in-process heartbeat subcase, collects with remaining-budget `communicate(timeout=remaining)` and deterministic `finally: _reap_control_subcase(ctl_proc)` (`os.killpg(..., SIGKILL)` on POSIX + `kill()` + `wait(timeout=5)`), and asserts `ctl_proc.returncode == 0` with JSON stdout confirming `{"raised": "StallTimeout"}`. `_HB_SECS` (`5.0` on `win32`, `4.0` on POSIX) and `_STALL_SECS` (`3.0` on `win32`, `2.5` on POSIX) are untouched, all other tests are untouched, zero deleted tests/cases/assertions, and zero code-pinning checks.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs:
    1. `agent_workflows/runner_stop.py::is_agy_safe_checkpoint` (`--op return-false`, selection `tests/test_ctrlc_prompt_injection.py`), and
    2. `agent_workflows/suite_cache.py::touch_heartbeat` (`--op return-none`, selection `tests/test_suite_slot_lock.py`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-02` commit (`aw commit 26pew-vop38 -- tests/test_ctrlc_prompt_injection.py tests/test_suite_slot_lock.py`): `git rev-parse HEAD` = `41541a95832f8cbb620e647da2c6055d1065e884`.
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 25.82s`
      (An earlier attempt while 1-minute host load was `5.12` on 12 CPUs also passed all 3,893 tests with 0 failures in `54.09s` and tripped the 30.00s core wall-time budget; the retry above passed cleanly under budget at `25.82s`.)
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/runner_stop.py::is_agy_safe_checkpoint --op return-false --format json -- -n auto -m "" tests/test_ctrlc_prompt_injection.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "41541a95832f8cbb620e647da2c6055d1065e884", "mutant_failing": 3, "newly_failing": ["tests.test_ctrlc_prompt_injection::test_agy_safe_checkpoint_and_event_label_support_type_and_event_keys", "tests.test_ctrlc_prompt_injection::test_end_to_end_sigint_prompt_injection_both_hosts[agy]", "tests.test_ctrlc_prompt_injection::test_level3_and_level4_stop_take_precedence_over_pending_injection[3-agy]"], "newly_failing_total": 3, "operator": "return-false", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ctrlc_prompt_injection.py"], "target": "agent_workflows/runner_stop.py::is_agy_safe_checkpoint", "verdict": "killed", "wall_s": 87.76}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/suite_cache.py::touch_heartbeat --op return-none --format json -- -n auto -m "" tests/test_suite_slot_lock.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "41541a95832f8cbb620e647da2c6055d1065e884", "mutant_failing": 3, "newly_failing": ["tests.test_suite_slot_lock::test_heartbeat_observer_lifecycle_and_nonexistent_dir", "tests.test_suite_slot_lock::test_stall_watchdog_heartbeat_e2e_agy", "tests.test_suite_slot_lock::test_stall_watchdog_heartbeat_e2e_oc"], "newly_failing_total": 3, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_slot_lock.py"], "target": "agent_workflows/suite_cache.py::touch_heartbeat", "verdict": "killed", "wall_s": 57.51}`
    - Both probes match `"head": "41541a95832f8cbb620e647da2c6055d1065e884"`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0` (`3` and `3`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 26pew-vop38 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 26pew-vop38 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 26pew-vop38 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 70ris-cok76
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/70ris-cok76.jsonl; use `aw show 70ris-cok76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add guaranteed teardown to runner, telemetry, gate, and tier-selection tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate uncleaned temporary directories and `NamedTemporaryFile(delete=False)` files across six test suites so pytest runs leave zero stray entries in `/tmp` or the temporary-directory environment variable (`TMPDIR`). The six suites cover runner, telemetry, run-recovery, fix-it global caps, gate-answer, and core-tier-selection tests. This plan is Order 03 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add guaranteed teardown to runner, telemetry, recovery, gate, and tier-selection tests

- [x] E-01 Add guaranteed temporary-directory teardown in `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, and `tests/test_run_recovery_cli.py`. In `tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests.test_run_opencode_updates_tracker_across_output_modes`, wrap the per-mode `mkdtemp()` parent directory in `with tempfile.TemporaryDirectory() as td:` (`run_dir = Path(td) / f"run-track-{mode}"`), or register `addCleanup` on the parent directory (not on the child `run_dir`, which would leak `run_dir.parent`). In `tests/test_run_analytics_telemetry.py::SamplerTests.test_the_check_interval_is_clamped_against_the_interval`, replace bare `tempfile.mkdtemp()` with `with tempfile.TemporaryDirectory()` and close `collector` in `finally` (matching sibling tests in `SamplerTests`). In `tests/test_run_recovery_cli.py::TestBoundedRetry`, replace both method-local `tmp2 = Path(tempfile.mkdtemp())` calls in `test_retry_of_non_retryable_state_rejected` and `test_evidence_invalidated_after_change` with `with tempfile.TemporaryDirectory()` (the class `tearDown` only cleans `self._tmp` / `self.tmp`, and `tests/test_run_recovery_cli.py` does not import `shutil`).
  - Depends on: none
  - Expected outcome: Running `tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests`, `tests/test_run_analytics_telemetry.py::SamplerTests`, and `tests/test_run_recovery_cli.py::TestBoundedRetry` (and the full files) passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-02 Guarantee removal of temporary JSON files in `tests/test_fix_it_global_caps.py` and `tests/test_gate_answer_record_released.py`. In `tests/test_fix_it_global_caps.py::TestPerformGateAnswerCap.test_perform_gate_answer_cap_reached` and `tests/test_gate_answer_record_released.py::_drive_gate_answer`, replace uncleaned `tempfile.NamedTemporaryFile("w+", delete=False, suffix=".json")` allocations with `with tempfile.TemporaryDirectory() as td:` writing and closing `Path(td) / "outcome.json"` before calling `runner_shared.perform_gate_answer` (or close the temporary file before `perform_gate_answer` and unlink it in `finally` with `missing_ok=True` so Windows does not hit open-handle `PermissionError`).
  - Depends on: none
  - Expected outcome: Running `tests/test_fix_it_global_caps.py` and `tests/test_gate_answer_record_released.py` passes with zero failures and leaves zero stray `.json` files in `TMPDIR`.
  - Execution state: performed

- [x] E-03 Remove the uncleaned `tempfile.mkdtemp(prefix="aw-gate-suite-locks-")` fallback in `tests/test_core_tier_selection.py::_gate_env`. Make `lock_dir: Path` a required parameter of `_gate_env` (all five existing call sites already pass `temp_project / ".suite-locks"`) and remove the now-unused `import tempfile` in `tests/test_core_tier_selection.py`, so `_gate_env` can never allocate an uncleaned `/tmp/aw-gate-suite-locks-*` directory.
  - Depends on: none
  - Expected outcome: `tests/test_core_tier_selection.py::_gate_env` cannot leak `aw-gate-suite-locks-*` directories, and `tests/test_core_tier_selection.py` passes with zero failures.
  - Execution state: performed

- [x] E-04 Run all six modified test modules under pytest in a fresh isolated `TMPDIR` (with `--basetemp` outside `TMPDIR`) and list `TMPDIR` (`ls -A`) to verify zero failures and zero surviving entries, then run bare `python3 -m pytest`, and finally commit all six modified test files path-scoped via `aw commit 70ris-cok76 -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All six modules pass with zero failures, isolated `TMPDIR` contains zero entries after pytest exits, bare `python3 -m pytest` passes, and all edits are committed path-scoped via `aw commit`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests.test_run_opencode_updates_tracker_across_output_modes` allocates `Path(tempfile.mkdtemp()) / f"run-track-{mode}"` inside a loop with no cleanup.
- `tests/test_run_analytics_telemetry.py::SamplerTests.test_the_check_interval_is_clamped_against_the_interval` calls `tempfile.mkdtemp()` without cleanup, while adjacent methods in `SamplerTests` already use `with tempfile.TemporaryDirectory()`.
- `tests/test_run_recovery_cli.py::TestBoundedRetry` has a `tearDown` that cleans `self._tmp` (backing `self.tmp`) only; two methods (`test_retry_of_non_retryable_state_rejected` and `test_evidence_invalidated_after_change`) allocate a second `tmp2 = Path(tempfile.mkdtemp())` that is never cleaned.
- `tests/test_fix_it_global_caps.py::TestPerformGateAnswerCap.test_perform_gate_answer_cap_reached` and `tests/test_gate_answer_record_released.py::_drive_gate_answer` both open `NamedTemporaryFile("w+", delete=False, suffix=".json")`, keep the handle open while calling `runner_shared.perform_gate_answer`, and never unlink the created files.
- `tests/test_core_tier_selection.py::_gate_env` falls back to `Path(tempfile.mkdtemp(prefix="aw-gate-suite-locks-"))` with no teardown if `lock_dir` is omitted; every current caller already passes `temp_project / ".suite-locks"`, and line 308 is the sole use of `tempfile` in that module.
- Restrict cleanup strictly to newly allocated temporary files and directories. Order 03 declares strictly disjoint `scope_paths` from Order 01 (`66jop-cek67`) and Order 02 (`72wes-fib69`), allowing safe parallel execution.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Reliability / QA | Uncleaned `tempfile.mkdtemp()` calls inside `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, and `tests/test_run_recovery_cli.py` leak `tmpXXXXXXXX` directories on every thorough test run. |
| F-02 | Medium | Low | Reliability / QA | Unlinked `NamedTemporaryFile(delete=False)` calls in `tests/test_fix_it_global_caps.py` and `tests/test_gate_answer_record_released.py` leak `.json` files in `/tmp` on every run (four per call in `GateAnswerRecordReleasedTests`). |
| F-03 | Low | Low | Reliability / QA | `tests/test_core_tier_selection.py::_gate_env` contains a latent uncleaned `tempfile.mkdtemp(prefix="aw-gate-suite-locks-")` fallback when `lock_dir` is `None`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    R1["E-01: test_oc_runipd.py + test_run_analytics_telemetry.py + test_run_recovery_cli.py"] --> Check["E-04: Isolated TMPDIR pytest run + ls -A check"]
    R2["E-02: test_fix_it_global_caps.py + test_gate_answer_record_released.py"] --> Check
    R3["E-03: test_core_tier_selection.py::_gate_env"] --> Check
    Check --> C{"Zero failures and zero entries in TMPDIR?"}
    C -->|No| Fix["Identify and fix remaining leak site"]
    Fix --> Check
    C -->|Yes| Suite["E-04: Bare python3 -m pytest + aw commit 70ris-cok76"]
    Suite --> Done["Ready for finalize"]
```

1. **`tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, and `tests/test_run_recovery_cli.py` (Remediation Risk: Low):** Replace four method-local `tempfile.mkdtemp()` calls with `with tempfile.TemporaryDirectory()`, ensuring the parent `mkdtemp()` directory in `tests/test_oc_runipd.py` is wrapped.
2. **`tests/test_fix_it_global_caps.py` and `tests/test_gate_answer_record_released.py` (Remediation Risk: Low):** Write and close the JSON file inside `with tempfile.TemporaryDirectory()` before calling `perform_gate_answer` (or close before calling and unlink in `finally` with `missing_ok=True`).
3. **`tests/test_core_tier_selection.py` (Remediation Risk: Low):** Make `lock_dir` required in `_gate_env` and drop the unused `import tempfile` so no uncleaned `aw-gate-suite-locks-*` fallback directory can be allocated.

## Deferred / out of scope (with reason)

- Uncleaned `tempfile.mkdtemp()` sites in dependency-gate, dependency-check, check-engine, IPD authoring/lint, priority, and backlog suites: handled by sibling Order 01 (`66jop-cek67`).
  - Carrier: 66jop-cek67
  - Carrier-Evidence: .aw/records/plans/executed/20261222-tmpleak-01-66jop-cek67-add-guaranteed-teardown-to-dependency-check-engine-and-ipd-t.ipd.md
- Uncleaned `tempfile.mkdtemp()` sites in IPD-set, plans, and research suites: handled by sibling Order 02 (`72wes-fib69`).
  - Carrier: 72wes-fib69
  - Carrier-Evidence: .aw/records/plans/executed/20261222-tmpleak-02-72wes-fib69-add-guaranteed-teardown-to-set-plan-set-executor-plans-and-r.ipd.md
- Process-cached template directory teardown, `suite_cache.py` `TMPDIR` containment, and whole-Set zero-leak behavioral regression tests: handled by Order 04 (`86cub-hap72`).
  - Carrier: 86cub-hap72

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the six audited test files owned by Order 03.
- Under-scope: none. Every uncleaned `mkdtemp` and `NamedTemporaryFile(delete=False)` site across these six files is explicitly enumerated and verified via an isolated-`TMPDIR` pytest run.

## Required tests / validation

- Isolated-`TMPDIR` pytest execution of all six modified modules (`tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py`) using `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` followed by `ls -A <fresh-dir>`, confirming exit 0, zero failures, and zero leftover entries (including dotfiles) in `TMPDIR`.
- Bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) confirming exit 0 and zero regressions.

## Spec / documentation sync

N/A: modifies test-suite fixture teardown only; no CLI behavior, public API, or documentation changes.

## Open questions

No open questions. Backlog `40puz-wod72` and the per-file audit establish every leaking allocation site and the standard teardown mechanisms (`TemporaryDirectory`, `addCleanup`, `try...finally`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests tests/test_run_analytics_telemetry.py tests/test_run_recovery_cli.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests tests/test_run_analytics_telemetry.py tests/test_run_recovery_cli.py` followed by `ls -A "$fresh"`. Output: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `122 passed in 4.22s`, `V01_EXIT_CODE=0`, `V01_LS_A_START` / `V01_LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_fix_it_global_caps.py tests/test_gate_answer_record_released.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover `.json` files or directories.
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_fix_it_global_caps.py tests/test_gate_answer_record_released.py` followed by `ls -A "$fresh"`. Output: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `36 passed in 17.70s`, `V02_EXIT_CODE=0`, `V02_LS_A_START` / `V02_LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_core_tier_selection.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover `aw-gate-suite-locks-*` entries.
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_core_tier_selection.py` followed by `ls -A "$fresh"`. Output: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `14 passed in 4.09s`, `V03_EXIT_CODE=0`, `V03_LS_A_START` / `V03_LS_A_END` (0 entries remaining). Also verified the external `_gate_env` callers in `tests/test_suite_cache.py` (`7 passed in 2.54s`, `0 unlisted slow tests`, `V03_EXTRA_EXIT_CODE=0`, `V03_EXTRA_LS_A_START` / `V03_EXTRA_LS_A_END`, 0 entries remaining).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs from (1) the combined isolated-`TMPDIR` pytest run (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` over all six modified modules) and post-run `ls -A <fresh-dir>` listing showing 0 remaining entries, (2) bare `python3 -m pytest` exiting 0 with 0 failures, and (3) `git show --stat HEAD` confirming only the six declared paths were committed via `aw commit 70ris-cok76`.
  - Observed evidence: (1) Combined isolated-`TMPDIR` run (`TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_oc_runipd.py tests/test_run_analytics_telemetry.py tests/test_run_recovery_cli.py tests/test_fix_it_global_caps.py tests/test_gate_answer_record_released.py tests/test_core_tier_selection.py` followed by `ls -A "$fresh"`): after patching `driver.run_suite_check` in two mock-only `SelfFinalizeWiringTests` methods in `tests/test_oc_runipd.py` (`test_begin_precedes_run_opencode_on_success` and `test_finalize_refusal_leaves_not_executed_and_not_forced`) so they do not spawn a real nested `pytest` subprocess leaving `pytest-of-<user>` in `TMPDIR`, output was `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `351 passed in 29.20s`, `V04_COMBINED_EXIT_CODE=0`, `V04_COMBINED_LS_A_START` / `V04_COMBINED_LS_A_END` (0 entries remaining). (2) Bare `python3 -m pytest`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3981 passed, 1 skipped, 7 warnings in 29.28s`, `BARE_PYTEST_EXIT_CODE=0` (an initial cold run under 1-minute load 7.06 passed all 3981 tests with 0 failures in 55.78s before the warm run completed inside the 30.00s core wall-time budget). (3) `aw commit 70ris-cok76` committed `4d7ec439083802458e6cbf0ba03856f50f38c973` (`aw commit: committed 6 path(s): 4d7ec439083802458e6cbf0ba03856f50f38c973`); `git show --stat HEAD` confirmed strictly the six declared paths: `tests/test_core_tier_selection.py | 5 +--`, `tests/test_fix_it_global_caps.py | 22 ++++++------`, `tests/test_gate_answer_record_released.py | 20 +++++++----`, `tests/test_oc_runipd.py | 30 +++++++++++++---`, `tests/test_run_analytics_telemetry.py | 21 +++++++----`, `tests/test_run_recovery_cli.py | 58 ++++++++++++++++---------------` (`6 files changed, 97 insertions(+), 59 deletions(-)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 70ris-cok76 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, and `tests/test_core_tier_selection.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 70ris-cok76 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 70ris-cok76 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

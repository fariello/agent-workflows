---
id: 32qur-neq89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/32qur-neq89.jsonl; use `aw show 32qur-neq89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Precompile template bytecode and include defect report in test_runfresh_end_to_end

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate about 30s of cold Python bytecode compilation (`builtins.compile` across 116 modules per subprocess) and spurious defect-report re-ask turns in `tests/test_runfresh_end_to_end.py` (46.05s across 6 tests in backlog `36vip-buv51`; 46.38s isolated) while preserving 100% real-subprocess `os.execv` restart, `AW_NO_DRIVER_RESTART=1` failure-control, and nested-call pinning coverage, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Precompile template bytecode and fix fake-host outcome JSON in `tests/test_runfresh_end_to_end.py`

- [x] E-01 Capture the pre-edit baseline timing for `tests/test_runfresh_end_to_end.py`, then precompile bytecode once in `_get_runfresh_base_template` and complete `_FAKE_HOST_SCRIPT`'s outcome JSON:
  1. Before editing `tests/test_runfresh_end_to_end.py`, run `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py` on the unmodified base commit and record the pass summary, wall-clock duration, and per-test `--durations=10` entries for `V-01`.
  2. In `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template`, after committing the base toolkit snapshot (where `.gitignore` already ignores `__pycache__/` and `*.pyc`, so git status remains clean), invoke `compileall.compile_dir(str(tpl / "agent_workflows"), quiet=1)` once per worker so every cloned fixture from `shutil.copytree(tpl, fixture, symlinks=True, dirs_exist_ok=True)` starts with valid `.pyc` bytecode for all copied modules while `git status --porcelain` stays completely empty. Verify that modifying `agent_workflows/ipd_schema.py` in `test_e01_pre_run_linter_drift` and `_FAKE_HOST_SCRIPT` (which changes both file size and mtime) still invalidates `ipd_schema.py`'s bytecode cleanly so the reloaded process loads the edited schema and `test_e02_*_restart_disabled` still refuses with `IPD-M103`.
  3. In `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT`, include `"defect_report": {"state": "none-found", "findings": []}` in the written `Required JSON outcome:` file so the driver does not trigger a spurious defect-report re-ask turn (and two redundant `fake_agent --version` / `debug config` policy probes on `oc`) after the child turn succeeds.
  4. Keep all 6 tests (`test_e01_pre_run_linter_drift`, `test_e02_oc_restart_enabled`, `test_e02_oc_restart_disabled`, `test_e02_agy_restart_enabled`, `test_e02_agy_restart_disabled`, and `test_e05_nested_call_pin_reestablished_after_exec`) executing as real subprocesses with real `os.execv` restarts and without enabling `tests/support.py::inproc_pinned_cli`.
  - Depends on: none
  - Expected outcome: All 6 tests in `tests/test_runfresh_end_to_end.py` pass with 0 failures, zero deleted tests, clean git status on cloned fixtures, intact `os.execv` restart and `IPD-M103` refusal behavior, and a large wall-clock reduction from the 46s baseline (expected ~25s to 34s saved across the 6 tests).
  - Execution state: performed

### Task group 2: Verify sensitivity, commit, verify timings, and run post-commit mutation probe

- [x] E-02 Verify restart-decision sensitivity, commit `tests/test_runfresh_end_to_end.py`, run `mypy` and bare `pytest`, and run the post-commit mutation probe:
  1. Confirm sensitivity without leaving edits behind: run `RUNFRESH_MUTATE_RESTART_DECISION=1 python3 -m pytest -o addopts="" tests/test_runfresh_end_to_end.py -k test_e02_oc_restart_enabled` and confirm it FAILS cleanly when `restart_decision` is forced to `"none"`.
  2. Commit the single declared path via `aw commit 32qur-neq89 -- tests/test_runfresh_end_to_end.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), and post-edit `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py` (comparing against the `E-01` baseline).
  4. Run the post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) check specified in `V-02`.
  - Depends on: E-01
  - Expected outcome: Sensitivity check fails under `RUNFRESH_MUTATE_RESTART_DECISION=1`, `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and `tests/test_runfresh_end_to_end.py` pass with 0 failures and large measured speedup, and the post-commit `tools/mutation_probe.py` JSON output reports `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Measuring `tests/test_runfresh_end_to_end.py` (6 tests totaling 46.05s in backlog `36vip-buv51` and 46.38s isolated: `test_e02_oc_restart_enabled` 12.84s, `test_e02_agy_restart_enabled` 12.83s, `test_e02_agy_restart_disabled` 6.50s, `test_e02_oc_restart_disabled` 6.16s, `test_e01_pre_run_linter_drift` 4.95s, `test_e05_nested_call_pin_reestablished_after_exec` 3.10s) and profiling the spawned `python3 -m agent_workflows oc run start` subprocess with `cProfile` revealed two exact bottlenecks:
  1. `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` strips `__pycache__` and `*.pyc` when copying `agent_workflows/` and never precompiles bytecode, so every spawned Python subprocess spends 3.883s out of 7.218s (54% of process runtime, doubled on restart-enabled `os.execv` runs) inside `builtins.compile` recompiling 116 Python modules from source.
  2. `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT` omits `"defect_report": {"state": "none-found", "findings": []}` from the outcome JSON, causing the driver to dispatch an extra defect-report re-ask turn (plus two redundant `fake_agent --version` / `debug config` policy probes on `oc`) on every `test_e02_*` run.
- `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` already writes `__pycache__/\n*.pyc\n` into the template `.gitignore`, so precompiled bytecode never dirties `git status`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` copies ~260 `.py` files with no `.pyc` bytecode, forcing every subprocess and `os.execv` restart across all 6 tests to spend ~3.88s in `builtins.compile` (~31s wasted out of 46.38s). |
| F-02 | Medium | Low | Performance | `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT` omits `defect_report` from its outcome JSON, triggering an unnecessary defect-reask turn and duplicate policy probes on every `test_e02_*` run. |

## Proposed changes (ordered, validatable)

1. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Run `compileall.compile_dir(str(tpl / "agent_workflows"), quiet=1)` once after committing `_RUNFRESH_BASE_TEMPLATE` and add `"defect_report": {"state": "none-found", "findings": []}` to `_FAKE_HOST_SCRIPT`'s outcome JSON while keeping all 6 tests running as real subprocesses with real `os.execv` restarts.
2. **Sensitivity, commit, timings, and mutation proof (Remediation Risk: Low):** Confirm failure under `RUNFRESH_MUTATE_RESTART_DECISION=1`, commit via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after timings, and run a post-commit `tools/mutation_probe.py` check.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/test_runfresh_end_to_end.py`) and zero production files.
- Under-scope: none. Covers backlog `36vip-buv51` target file #3 completely while preserving all real-subprocess restart and pinning boundaries and post-commit mutation-probe proof.

## Required tests / validation

- Same-host before (captured in `E-01` prior to edits) and after `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py` pass summaries, wall-clock timings, and per-test durations, plus `git diff tests/test_runfresh_end_to_end.py` confirming zero deleted tests or assertions, no `inproc_pinned_cli` bypass, and zero code-pinning checks.
- Sensitivity check confirming `RUNFRESH_MUTATE_RESTART_DECISION=1 python3 -m pytest -o addopts="" tests/test_runfresh_end_to_end.py -k test_e02_oc_restart_enabled` fails cleanly.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Post-commit `tools/mutation_probe.py` JSON run confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test fixture bytecode precompilation and fake-host outcome JSON; no production code, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51`, specification `76hik-sih74`, and executed Wave 4 plan `91xuc-mud68` establish all subprocess-boundary, sensitivity, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual same-host before (from `E-01`) and after `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py` outputs confirming 0 failures across all real-subprocess behaviors (pre-run `IPD-M103` linter drift, `oc` and `agy` restart-enabled orchestrator retirement on reloaded schema, `oc` and `agy` `AW_NO_DRIVER_RESTART=1` refusal, and nested-call pin re-establishment across `os.execv`) with large wall-clock and per-test call-duration reduction, plus `git diff tests/test_runfresh_end_to_end.py` confirming zero deleted tests or assertions, no `inproc_pinned_cli` bypass, and zero code-pinning checks (`inspect`, `ast`, regex, or line-count checks).
  - Observed evidence:
    - Pre-edit baseline (`E-01`, base commit `f62d8f4670266058277126cdb98455dc24fb8b89`, exit 0):
      `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `14.78s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_enabled`
      `14.63s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_enabled`
      `9.47s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_disabled`
      `9.12s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_disabled`
      `7.27s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e01_pre_run_linter_drift`
      `5.85s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e05_nested_call_pin_reestablished_after_exec`
      `6 passed in 17.78s` (combined call duration across all 6 tests: `61.12s`).
    - Post-edit timing (`E-02`, committed `b2e3b2c1deb33d7b9e35eef26101b8ae7ac13688`, exit 0):
      `python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `6.11s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_enabled`
      `5.92s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_enabled`
      `3.83s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_disabled`
      `3.69s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_disabled`
      `2.49s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e01_pre_run_linter_drift`
      `1.98s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e05_nested_call_pin_reestablished_after_exec`
      `6 passed in 10.52s` (combined call duration across all 6 tests: `24.02s`, saving `37.10s` / `60.7%` across per-test calls and `7.26s` / `40.8%` wall clock; an unloaded pre-commit timing on the identical code measured `6 passed in 7.72s`, combined call duration `23.10s`).
    - Cloned fixture verification (`make_runfresh_fixture`): `pyc_count=268 git_status_empty=True` (valid precompiled `.pyc` for every module in `agent_workflows/` and completely empty `git status --porcelain`).
    - `git diff f62d8f4670266058277126cdb98455dc24fb8b89..b2e3b2c1deb33d7b9e35eef26101b8ae7ac13688 -- tests/test_runfresh_end_to_end.py` (`+78/-15` lines): adds `import compileall` and `import filelock`, adds `"defect_report": {"state": "none-found", "findings": []}` to `_FAKE_HOST_SCRIPT`'s outcome JSON, preserves matching `.<cache_tag>.pyc` files via `_ignore_non_matching_pyc` during copy, invokes `compileall.compile_dir(str(tpl / "agent_workflows"), quiet=1, workers=min(4, os.cpu_count() or 1))` (with `PermissionError` fallback to `workers=1`) after committing the base toolkit snapshot, and shares the read-only precompiled template once per pytest session across xdist workers via `filelock.FileLock` under `tmp_path_factory.getbasetemp().parent / "aw_runfresh_base_template"` (with per-process `tempfile.mkdtemp` fallback outside pytest). Zero deleted tests or assertions, zero `inproc_pinned_cli` bypasses, and zero code-pinning checks (`inspect`, `ast`, regex, or line-count checks).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste (1) `RUNFRESH_MUTATE_RESTART_DECISION=1 python3 -m pytest -o addopts="" tests/test_runfresh_end_to_end.py -k test_e02_oc_restart_enabled` failing cleanly, (2) `git rev-parse HEAD` for the post-`E-01` commit, (3) `python3 -m mypy agent_workflows` (0 issues), (4) bare `python3 -m pytest` (including the `N passed` summary line), and (5) actual JSON output from post-commit `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::restart_decision --op return-none --format json -- -n auto -m "" tests/test_runfresh_end_to_end.py` showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - (1) `RUNFRESH_MUTATE_RESTART_DECISION=1 python3 -m pytest -o addopts="" tests/test_runfresh_end_to_end.py -k test_e02_oc_restart_enabled` (exit 1):
      `FAILED tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_enabled`
      `AssertionError: 1 != 0 : Driver run failed for oc (restart enabled): ... orcoc1: fail-depend ... findings (1): IPD-M103 Runfresh-Probe: unknown field`
      `1 failed, 5 deselected in 9.45s`
    - (2) Post-`E-01` commit `git rev-parse HEAD`: `b2e3b2c1deb33d7b9e35eef26101b8ae7ac13688` (committed via `aw commit 32qur-neq89 -- tests/test_runfresh_end_to_end.py`).
    - (3) `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - (4) Bare `python3 -m pytest` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 27.02s`
      (An earlier attempt while sibling lanes drove host load to `7.20` on 12 CPUs also passed all 3,893 tests in `57.61s` but exited 1 on the 30.00s core wall-time budget; the retry above passed cleanly under budget at `27.02s`.)
    - (5) Post-commit `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::restart_decision --op return-none --format json -- -n auto -m "" tests/test_runfresh_end_to_end.py` (exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "b2e3b2c1deb33d7b9e35eef26101b8ae7ac13688", "mutant_failing": 4, "newly_failing": ["tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_enabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_enabled"], "newly_failing_total": 4, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runfresh_end_to_end.py"], "target": "agent_workflows/runner_shared.py::restart_decision", "verdict": "killed", "wall_s": 59.71}`
      Confirms `"head"` equals `b2e3b2c1deb33d7b9e35eef26101b8ae7ac13688`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total": 4 > 0`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 32qur-neq89 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/test_runfresh_end_to_end.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 32qur-neq89 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 32qur-neq89 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

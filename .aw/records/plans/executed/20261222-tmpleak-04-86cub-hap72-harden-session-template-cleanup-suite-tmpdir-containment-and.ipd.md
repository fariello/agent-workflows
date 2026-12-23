---
id: 86cub-hap72
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/86cub-hap72.jsonl; use `aw show 86cub-hap72`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Harden session template cleanup, suite TMPDIR containment, and zero-leak checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Harden process-cached template directory cleanup across pytest sessions, contain runner-launched pytest temp trees inside a per-invocation temporary-directory environment variable (`TMPDIR`) in `agent_workflows/suite_cache.py::run_full_suite`, add behavioral zero-leak regression tests in `tests/test_tmp_inode_cleanup.py`, and run whole-Set `/tmp` zero-leak and repository conformance verification after Orders 01 through 03 (`66jop-cek67`, `72wes-fib69`, and `70ris-cok76`) merge onto combined HEAD. This plan is Order 04 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Harden process-cached template teardown and runner `TMPDIR` containment

- [x] E-01 Add a lightweight process-temp cleanup registry (`register_process_tempdir` and `cleanup_process_tempdirs`, with optional reset callbacks) in `tests/support.py` and wire `conftest.py`, `tests/support.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, and `tests/record_builder.py` to use it. Register `_conforming_orchestrator_path` (`aw-conforming-orch-*`), `_get_init_repo_template` (`aw-init-repo-tpl-*`), `_get_template_git_repo` (`aw-template-git-repo-*`), `get_template_repo` (`aw_template_repo_*`), `get_installed_template_repo` (`aw_installed_tpl_*`), `_get_installed_world_template` (`aw_world_tpl_*`), `get_seeded_project_template` (`aw_seeded_template_*`), `get_installed_project_template` (`aw_installed_template_*`), and `_get_dry_run_context` (`aw-rb-dryrun-*`) through `tests/support.py::register_process_tempdir` (proposed). In `conftest.py`, clean up `_AW_TEST_SANDBOX` (`aw-test-home-*`) directly in a new `pytest_unconfigure` hook, immediately before `conftest.py::_ensure_xdist_then_reexec` calls `os.execv`, and via `_atexit.register` (do NOT import `tests.support` at top level in `conftest.py`, because `tests/support.py` eagerly materializes `CONFORMING_ORCHESTRATOR` and imports `tests.record_builder` at import time). In `conftest.py::pytest_unconfigure` (proposed) (which runs on both controller and every `pytest-xdist` worker after `pytest_terminal_summary`, unlike `conftest.py::pytest_sessionfinish` which returns early on workers), drain `tests.support.cleanup_process_tempdirs()` whenever `"tests.support"` is present in `sys.modules`, while keeping `atexit` registration as a backstop for `python3 -m unittest`.
  - Depends on: none
  - Expected outcome: All shared process-cached template directories and `aw-test-home-*` sandboxes are removed deterministically at pytest shutdown (`pytest_unconfigure`), before `os.execv` re-exec, and via `atexit` under `unittest`, without forcing `conftest.py` to eagerly import `tests.support`, and with cached module globals reset so subsequent calls rebuild cleanly if invoked again in-process.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/suite_cache.py::run_full_suite` to wrap the entire non-cached suite execution inside `with suite_slot(...)` (covering all three primary execution branches: `run_id is not None`, `stream=True`, and `stream=False`, plus the confirming failure re-run `_confirm_failing_node_ids`) in `with tempfile.TemporaryDirectory(prefix="aw-st-", dir=caller_tmpdir) as suite_tmp:`, where `caller_tmpdir` preserves any caller-supplied `TMPDIR` (`child_env.get("TMPDIR") or None`). Export `TMPDIR` (and `TEMP`/`TMP` on Windows) pointing to `suite_tmp` in `child_env` (and temporarily in `os.environ` with restoration in `finally` for the `run_id is not None` `run_evidence.capture_command` branch) so that both the primary suite run and any confirming re-run share the live `suite_tmp`, and even when a pytest process or `pytest-xdist` worker crashes, times out, or terminates via `SIGTERM`/`SIGKILL` without running `atexit`, the parent `run_full_suite` cleans up the entire temporary tree upon exit.
  - Depends on: none
  - Expected outcome: Every `suite_cache.run_full_suite` invocation confines child temporary allocations (across primary runs and `_confirm_failing_node_ids` re-runs) inside a short-prefixed per-run `TMPDIR` and removes all leftover child temp directories on normal exit, test failure, or simulated abnormal child exit.
  - Execution state: performed

### Task group 2: Add behavioral zero-leak regression tests and run whole-Set verification

- [x] E-03 Create `tests/test_tmp_inode_cleanup.py` with strictly behavioral tests marked `@pytest.mark.core` (zero `inspect`, `ast`, regex, or source-file scanning, each completing under 2.0 seconds so zero unlisted slow tests occur): (1) test `register_process_tempdir` and `cleanup_process_tempdirs` without mutating or deleting the live pytest worker's `_AW_TEST_SANDBOX` or `CONFORMING_ORCHESTRATOR` (which would break sibling tests in the same `pytest-xdist` worker), using a subprocess Python invocation to materialize real template directories (via `tests.repo_template`, `tests.conformance_matrix`, `tests.record_builder`, and `tests.support`), call `cleanup_process_tempdirs()`, verify every directory is deleted and cached globals reset, and verify a subsequent call rebuilds a fresh directory; (2) verify `agent_workflows/suite_cache.py::run_full_suite` cleans up its scoped `TMPDIR` across both passing and failing/abnormal-exit runs (including when `_confirm_failing_node_ids` executes after a failing primary run and when the child creates nested directories and exits non-zero without running `atexit`); and (3) run one targeted repaired test per representative module from Orders 01 through 03 (`tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_plans_archive.py`, `tests/test_gate_answer_record_released.py`) in a single subprocess pytest invocation (`python3 -m pytest -o addopts="" -p no:randomly --basetemp=<outside-dir> <4 targeted node IDs>`) with an isolated `TMPDIR` and assert exit 0 and zero remaining entries in `TMPDIR`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_tmp_inode_cleanup.py` passes cleanly under 2.0 seconds per test (`0 unlisted slow tests`, zero `pinscan` candidates), runs in the core tier, never disrupts sibling tests in the same xdist worker, and fails closed if any tested teardown path leaks a file or directory into `TMPDIR`.
  - Execution state: performed

- [x] E-04 Run whole-Set verification on combined HEAD after Orders 01 through 03 (`66jop-cek67`, `72wes-fib69`, and `70ris-cok76`) have merged: (1) execute ALL 21 repaired test modules from Orders 01 through 03 plus `tests/test_tmp_inode_cleanup.py` and `tests/test_suite_cache.py` under pytest with a fresh isolated `TMPDIR` and outside `--basetemp` (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <23 modules>`, noting `addopts` skips `@pytest.mark.livecorpus` tests in `test_ipd_dependency_check.py` and `test_ipd_lint.py` as expected) and verify exit 0, zero failures, and `ls -A <fresh-dir>` empty (zero leftover files or directories); (2) run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, confirming all pass cleanly.
  - Depends on: E-03
  - Expected outcome: All 21 repaired modules plus the new regression tests leave zero entries in isolated `TMPDIR`; bare `python3 -m pytest`, `mypy`, `aw check`, `aw attention --check`, and `aw sanitize` all pass cleanly on combined HEAD.
  - Execution state: performed

- [x] E-05 Update `- Carrier: 66jop-cek67` in `## Deferred / out of scope (with reason)` to `- Carrier-Evidence: <executed path of 66jop-cek67>` (as required once prerequisite `66jop-cek67` reaches `executed/` before pre-transition), then commit all seven Order 04 paths (`conftest.py`, `tests/support.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, `tests/record_builder.py`, `agent_workflows/suite_cache.py`, and `tests/test_tmp_inode_cleanup.py`) path-scoped via `aw commit 86cub-hap72 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: Discharged sibling carrier is converted to `Carrier-Evidence` for clean `pre-transition` linting, and all Order 04 changes are cleanly committed via `aw commit` with no stray or unrelated staged paths.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog item `40puz-wod72` explicitly flagged leaked template temp directories (`aw_installed_tpl_*`, `aw_seeded_template_*`, `aw-test-home-*`, etc.) alongside per-test `mkdtemp()` leaks during long runner sessions (`run-20261222T023343Z-432420`).
- Those shared template caches live in `conftest.py::_AW_TEST_SANDBOX`, `tests/repo_template.py` (`get_template_repo`, `get_installed_template_repo`, `_get_installed_world_template`), `tests/conformance_matrix.py` (`get_seeded_project_template`, `get_installed_project_template`), `tests/record_builder.py` (`_get_dry_run_context`), and `tests/support.py` (`_conforming_orchestrator_path`, `_get_init_repo_template`, `_get_template_git_repo`). All currently rely solely on `atexit.register(shutil.rmtree, ...)`, which does not execute on `SIGTERM`, `SIGKILL`, `os.execv`, or worker crash.
- `conftest.py::pytest_sessionfinish` returns early when `"PYTEST_XDIST_WORKER" in os.environ`, whereas `pytest_unconfigure` runs at teardown on both controller and every `pytest-xdist` worker after `pytest_terminal_summary`.
- `agent_workflows/suite_cache.py::run_full_suite` launches pytest across three branches (`run_id is not None` via `run_evidence.capture_command`, `stream=True` via `_run_streaming_subprocess`, and `stream=False` via `_run_captured_subprocess`) and does not currently isolate `TMPDIR` per invocation.
- `conftest.py` sets `AW_PROJECT_CEILING` from `_tempfile.gettempdir()`, so nesting `TMPDIR` inside a short-prefixed `aw-st-XXXXXXXX` directory preserves `AW_PROJECT_CEILING`, avoids Unix domain socket path-length limits, and respects caller-provided `TMPDIR` when `dir=caller_tmpdir` is passed.
- Repository rule: tests must assert observable runtime behavior and side effects only (never inspect source files with `inspect`, `ast`, or regex).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability | Process-cached template directories (`aw-test-home-*`, `aw_installed_tpl_*`, `aw_seeded_template_*`, `aw_template_repo_*`, `aw_world_tpl_*`, `aw-rb-dryrun-*`, `aw-conforming-orch-*`, `aw-init-repo-tpl-*`, `aw-template-git-repo-*`) rely exclusively on `atexit`, leaving orphaned directories in `/tmp` on `os.execv`, worker crash, or abnormal termination. |
| F-02 | High | Low | Reliability | `agent_workflows/suite_cache.py::run_full_suite` shares the ambient `/tmp` across all runner-launched pytest invocations, so any timed-out or `SIGTERM`/`SIGKILL`-terminated suite leaves every worker's sandbox and template directories orphaned in `/tmp` until reboot. |
| F-03 | Medium | Low | QA | No behavioral regression test currently asserts that repaired test modules and `suite_cache.run_full_suite` leave zero leftover entries in an isolated `TMPDIR`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S["suite_cache.run_full_suite allocates scoped TMPDIR (aw-st-*)"] --> P["pytest controller + xdist workers run inside scoped TMPDIR"]
    P --> T["Shared template caches register with new register_process_tempdir helper in tests/support.py"]
    T --> Exit{"Clean pytest exit?"}
    Exit -->|Yes| U["New pytest_unconfigure hook in conftest.py drains registered temp dirs (+ atexit backstop)"]
    Exit -->|No / SIGTERM / crash| F["Parent run_full_suite exits TemporaryDirectory context"]
    U --> F
    F --> Clean["Zero entries left in /tmp"]
```

1. **`tests/support.py`, `conftest.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, and `tests/record_builder.py` (Remediation Risk: Low):** Add `register_process_tempdir` / `cleanup_process_tempdirs` in `tests/support.py`, register all nine shared process-cached template directories, clean up `_AW_TEST_SANDBOX` directly in `conftest.py` (`pytest_unconfigure`, before `os.execv`, and `atexit`) without eagerly importing `tests.support` at `conftest.py` load time, drain `tests.support.cleanup_process_tempdirs()` in `pytest_unconfigure` when `"tests.support"` is loaded in `sys.modules`, and retain `atexit` as a backstop.
2. **`agent_workflows/suite_cache.py` (Remediation Risk: Low):** Wrap the full non-cached suite execution inside `with suite_slot(...)` (covering all three primary execution branches AND `_confirm_failing_node_ids`) in `with tempfile.TemporaryDirectory(prefix="aw-st-", dir=caller_tmpdir) as suite_tmp:` and export `TMPDIR` (plus `TEMP`/`TMP` on Windows), restoring `os.environ` in `finally` for the `run_id is not None` branch.
3. **`tests/test_tmp_inode_cleanup.py` (Remediation Risk: Low):** Add fast `@pytest.mark.core` behavioral regression tests (<2.0 s each) covering subprocess `cleanup_process_tempdirs` verification (never deleting the live worker's `_AW_TEST_SANDBOX` or `CONFORMING_ORCHESTRATOR`), `run_full_suite` abnormal-exit and `_confirm_failing_node_ids` `TMPDIR` containment, and isolated-`TMPDIR` zero-leak execution of targeted repaired tests from Orders 01 through 03.
4. **Whole-Set verification (Remediation Risk: Low):** Verify all 21 repaired modules from Orders 01 through 03 plus the new regression tests leave zero entries in isolated `TMPDIR`, and verify bare `python3 -m pytest`, `mypy`, `aw check`, `aw attention --check`, and `aw sanitize`.

## Deferred / out of scope (with reason)

- Per-test `tempfile.mkdtemp()` leaks in Orders 01, 02, and 03 test modules: owned by Orders 01 (`66jop-cek67`), 02 (`72wes-fib69`), and 03 (`70ris-cok76`), which must reach `executed` before Order 04 executes (`Item-Dependencies`).
  - Carrier: 70ris-cok76
  - Carrier-Evidence: .aw/records/plans/executed/20261222-tmpleak-03-70ris-cok76-add-guaranteed-teardown-to-runner-telemetry-gate-and-tier-se.ipd.md
- Adding explicit `pytest_unconfigure` registration to the 11 per-module `_get_*_template` helpers that already register `atexit.register(shutil.rmtree, ...)`: unnecessary because clean pytest runs already clean them via `atexit` and runner-killed sessions are fully contained by `suite_cache.py`'s scoped `TMPDIR`.
  - Carrier-Declined: existing atexit cleanup handles clean runs and suite_cache.py scoped TMPDIR removes the entire child tree on abnormal runner exits.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the seven files needed for shared template teardown, runner `TMPDIR` containment, and behavioral zero-leak regression tests (`conftest.py`, `tests/support.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, `tests/record_builder.py`, `agent_workflows/suite_cache.py`, and `tests/test_tmp_inode_cleanup.py`).
- Under-scope: none. Covers process-cached templates, runner-session `TMPDIR` containment on abnormal exits, behavioral regression testing, and whole-Set verification across all 21 repaired test modules from Orders 01 through 03.

## Required tests / validation

- `tests/test_tmp_inode_cleanup.py` and `tests/test_suite_cache.py` passing cleanly.
- Whole-Set isolated-`TMPDIR` pytest run across all 21 repaired test modules from Orders 01 through 03 (`66jop-cek67`, `72wes-fib69`, `70ris-cok76`) plus `tests/test_tmp_inode_cleanup.py` and `tests/test_suite_cache.py`, confirming exit 0, zero failures, and zero leftover entries in `TMPDIR`.
- Bare `python3 -m pytest` (exit 0), `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

N/A: hardens internal test-harness and runner temp-directory lifecycle without changing CLI arguments, output schemas, or operator-facing documentation.

## Open questions

No open questions. Backlog `40puz-wod72`, `conftest.py`, and `agent_workflows/suite_cache.py` establish the exact temp-directory lifecycles, hook ordering, and containment boundaries.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output showing `tests/test_tmp_inode_cleanup.py` (verifying `register_process_tempdir` / `cleanup_process_tempdirs` and cache reset inside an isolated subprocess without mutating the live worker's `_AW_TEST_SANDBOX` or `CONFORMING_ORCHESTRATOR`) plus a subprocess pytest run touching `tests/repo_template.py` and `tests/conformance_matrix.py` in a fresh `TMPDIR` (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> ...`) exiting 0 with `ls -A <fresh-dir>` empty (zero remaining `aw-test-home-*`, `aw_installed_tpl_*`, `aw_seeded_template_*`, `aw_template_repo_*`, `aw_world_tpl_*`, or `aw-rb-dryrun-*` entries).
  - Observed evidence: (1) Ran `python3 -m pytest -v --durations=0 tests/test_tmp_inode_cleanup.py`: `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` passed in `0.49s` (`4 passed in 2.67s`, `0 unlisted slow tests`), verifying all registered template roots (`aw-conforming-orch-*`, `aw-init-repo-tpl-*`, `aw-template-git-repo-*`, `aw_template_repo_*`, `aw-rb-dryrun-*`, `aw_installed_template_*`, `aw_seeded_template_*`) delete on `cleanup_process_tempdirs()`, reset module globals, rebuild cleanly, drain on subprocess exit, and leave the live worker's `_AW_TEST_SANDBOX` and `CONFORMING_ORCHESTRATOR` intact. (2) Ran `TMPDIR="$V01_FRESH" python3 -m pytest --basetemp="$V01_BASE" tests/test_placement_switch_companion_plan.py tests/test_exit_contract_conformance.py` followed by `ls -A "$V01_FRESH"`. Output: `............................. [100%]`, `NOTE: 21 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `29 passed in 4.42s`, `V01_EXIT_CODE=0`, `V01_LS_A_START` / `V01_LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command output from running `tests/test_suite_cache.py` and `tests/test_tmp_inode_cleanup.py` showing `agent_workflows/suite_cache.py::run_full_suite` isolates child `TMPDIR` across its three execution branches and `_confirm_failing_node_ids`, leaving 0 leftover `aw-st-*` or child temp entries on passing, confirming-rerun, and simulated non-zero/abnormal child exits.
  - Observed evidence: Ran `python3 -m pytest tests/test_suite_cache.py tests/test_tmp_inode_cleanup.py`. Output: `........................ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `24 passed in 15.62s` (exit 0), covering `test_run_full_suite_contains_tmpdir_across_branches_and_abnormal_exit` (`0.68s`, verifying `stream=False`, `stream=True` with `os._exit(2)`, and `run_id` capture with `os.environ["TMPDIR"]` restoration) and `test_run_full_suite_contains_tmpdir_across_confirming_rerun` (`0.28s`, verifying primary failure + `_confirm_failing_node_ids` share one live `aw-st-*` `TMPDIR` and leave 0 entries on return).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual command output from running `python3 -m pytest -v --durations=0 tests/test_tmp_inode_cleanup.py` confirming all new `@pytest.mark.core` behavioral regression tests pass with 0 failures and `0 unlisted slow tests` (each < 2.0 s), plus `python3 -m tests.tools.pinscan --json` filtered to `tests/test_tmp_inode_cleanup.py` showing 0 structure-pinning candidates.
  - Observed evidence: (1) Ran `python3 -m pytest -v --durations=0 tests/test_tmp_inode_cleanup.py`. Output: `.... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, slowest call durations `1.04s call tests/test_tmp_inode_cleanup.py::test_repaired_modules_leave_zero_entries_in_isolated_tmpdir`, `0.68s call tests/test_tmp_inode_cleanup.py::test_run_full_suite_contains_tmpdir_across_branches_and_abnormal_exit`, `0.49s call tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`, `0.28s call tests/test_tmp_inode_cleanup.py::test_run_full_suite_contains_tmpdir_across_confirming_rerun`, `4 passed in 2.67s` (exit 0). (2) Ran `python3 -m tests.tools.pinscan --json` filtered to `tests/test_tmp_inode_cleanup.py`: `pinscan_total_candidates: 268`, `test_tmp_inode_cleanup_candidates: 0 []`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual command outputs on combined HEAD showing (1) the isolated-`TMPDIR` pytest run (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` across all 21 repaired modules from Orders 01 through 03 (`66jop-cek67`, `72wes-fib69`, `70ris-cok76`) plus `tests/test_tmp_inode_cleanup.py` and `tests/test_suite_cache.py`) exiting 0 with `ls -A <fresh-dir>` empty (0 remaining entries in `TMPDIR`), (2) bare `python3 -m pytest` exiting 0 with 0 failures, (3) `python3 -m mypy agent_workflows` reporting 0 issues, (4) `aw check --agent` reporting 0 introduced errors/warnings, (5) `aw attention --check` exiting 0, and (6) `aw sanitize --agent` reporting `outcome: clean` and `findings: 0`.
  - Observed evidence: (1) Isolated-`TMPDIR` run across all 23 modules (`TMPDIR="$V04_FRESH" python3 -m pytest --basetemp="$V04_BASE" <21 repaired modules from Orders 01-03> tests/test_tmp_inode_cleanup.py tests/test_suite_cache.py` followed by `ls -A "$V04_FRESH"`): `NOTE: 12 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `839 passed in 41.37s`, `V04_EXIT_CODE=0`, `V04_LS_A_START` / `V04_LS_A_END` (0 entries remaining). (2) Bare `python3 -m pytest`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3989 passed, 1 skipped, 7 warnings in 29.96s`, exit 0 (an initial cold run under 1-minute load 5.55 passed all 3989 tests with 0 failures in 56.27s before the warm run completed inside the 30.00s core wall-time budget). (3) `python3 -m mypy agent_workflows`: `Success: no issues found in 262 source files` (exit 0). (4) `aw check --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},...}`. (5) `aw attention --check`: `aw attention --check: 4128 items checked, 0 violations.` (exit 0). (6) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12623,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `git show --stat HEAD` and `git status --short` output confirming all seven declared Order 04 paths were committed via `aw commit 86cub-hap72` with no unrelated staged paths, and confirm `- Carrier: 66jop-cek67` was updated to `- Carrier-Evidence:` so `aw ipd lint --phase pre-transition` reports conforming.
  - Observed evidence: (1) `aw commit 86cub-hap72` committed `e78f893f701132b91a15cb076e2c196ad1533b94` (`aw commit: committed 7 path(s): e78f893f701132b91a15cb076e2c196ad1533b94`). `git show --stat HEAD` showed strictly the seven declared paths: `agent_workflows/suite_cache.py | 360 ++++++++++++++++++++++------------------`, `conftest.py | 31 +++-`, `tests/conformance_matrix.py | 22 ++-`, `tests/record_builder.py | 13 +-`, `tests/repo_template.py | 22 ++-`, `tests/support.py | 72 ++++++--`, `tests/test_tmp_inode_cleanup.py | 336 +++++++++++++++++++++++++++++++++++++` (`7 files changed, 665 insertions(+), 191 deletions(-)`); `git status --short` was empty after commit. (2) `- Carrier: 66jop-cek67` in `## Deferred / out of scope (with reason)` was already progressively updated by the runner as Orders 01-03 executed (commits `05dcc8aae`, `e910c7088`, and `2af973104`) to `- Carrier: 70ris-cok76` with `- Carrier-Evidence: .aw/records/plans/executed/20261222-tmpleak-03-70ris-cok76-add-guaranteed-teardown-to-runner-telemetry-gate-and-tier-se.ipd.md`; verified `aw ipd lint --phase pre-transition` reports conforming (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 86cub-hap72 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `conftest.py`, `tests/support.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, `tests/record_builder.py`, `agent_workflows/suite_cache.py`, and `tests/test_tmp_inode_cleanup.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 86cub-hap72 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence (remember to replace `- Carrier: 66jop-cek67` with `- Carrier-Evidence:` once `66jop-cek67` has executed before `pre-transition`). When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 86cub-hap72 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

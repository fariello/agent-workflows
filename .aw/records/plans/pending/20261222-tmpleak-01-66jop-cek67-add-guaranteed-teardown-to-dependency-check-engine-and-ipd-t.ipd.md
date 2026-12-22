---
id: 66jop-cek67
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/66jop-cek67.jsonl; use `aw show 66jop-cek67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add guaranteed teardown to dependency, check-engine, and IPD tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate uncleaned temporary directories created by seven high-volume test suites so pytest runs leave zero stray directories in `/tmp` or the temporary-directory environment variable (`TMPDIR`). The seven suites cover dependency-gate, dependency-check, check-engine, Implementation Plan Document (IPD) authoring, IPD linting, plan-priority, and backlog tests. This plan is Order 01 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add guaranteed teardown to dependency, check-engine, IPD, priority, and backlog tests

- [x] E-01 Add guaranteed temporary-directory teardown in `tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py`. In `tests/test_ipd_dependency_statement_gate.py`, update `_mkrepo` (`aw_depgate_*`) so a failure during `_init_git` or file creation removes the newly created directory before re-raising, and register `self.addCleanup(shutil.rmtree, self.repo, True)` (or use `tempfile.TemporaryDirectory` with `addCleanup`, importing `shutil` if needed) in `HookRefusalTests.setUp`. In `InstallWriterTests.setUp` (`aw_depgate_inst_*`), register `self.addCleanup(shutil.rmtree, self.repo, True)` immediately after `tempfile.mkdtemp(...)` and before `_init_git(self.repo)` so teardown runs even if `setUp` or a test raises. In `tests/test_ipd_dependency_check.py`, convert `_mkrepo` (`aw_depchk_*`) to a context manager backed by `tempfile.TemporaryDirectory` (importing `contextlib`, or wrapping every `_mkrepo()` call in `try...finally`) across all six caller classes (`EvaluatorRuleMatrixTests`, `CheckSurfaceTests`, `PhasedLintTests`, `GrandfatheringTests`, `FromSpecSchemaRecognitionTests`, and `FromSpecDanglingRuleTests`, including table-driven loops) so every directory is removed immediately after each row or test completes.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py` passes with zero failures and leaves zero `aw_depgate_*`, `aw_depgate_inst_*`, or `aw_depchk_*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-02 Add guaranteed temporary-directory teardown for module-level `tests/test_check_engine.py::_tree`. Clean up every directory created by `_tree` deterministically via a context manager backed by `tempfile.TemporaryDirectory`, `try...finally` with `shutil.rmtree(..., ignore_errors=True)`, or `self.addCleanup` (and clean up on exception inside `_tree` if file materialization fails). Cover all 13 currently uncleaned direct call sites across `NameGrammarTests` (`self.NAMES` loop), `CollisionTests` (`self.COLLISIONS` loop), `LifecyclePlacementTests` (all five test methods, including its table loop), `Id6OutsideMetadataRegionTests._drift`, `EntryPointTests` (inside its loop), and `RetiredAndIgnoredScopeTests` (`RetiredAndIgnoredScopeTests._tree` and `test_ignored_directories_are_invisible_to_every_entry_point`). Keep `CollisionTests._identity_slot_normalization_tree` (which already registers `self.addCleanup(shutil.rmtree, root, True)`) compatible if `_tree`'s signature changes, leave `SetidLengthTests._tree` (which already uses `with tempfile.TemporaryDirectory()`) intact, and preserve every test assertion and table row.
  - Depends on: none
  - Expected outcome: Running `tests/test_check_engine.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-03 Add guaranteed temporary-directory teardown in `tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py`. In `tests/test_ipd_authoring.py`, register `self.addCleanup(shutil.rmtree, self.tmp, True)` (importing `shutil`) or use `tempfile.TemporaryDirectory` with `addCleanup` immediately after allocating `self.tmp` and before `_init_project` or `run_scaffold` in `ScaffoldTests.setUp` and `SyncTests.setUp`. Wrap all three method-local `tempfile.mkdtemp()` calls in `AtomicWriteTests` and `AtomicWriteDelegatesToCoreTests` with `with tempfile.TemporaryDirectory()` or `addCleanup`. In `tests/test_ipd_lint.py`, wrap both `tempfile.mkdtemp()` calls in `ExitCodeTests` (`test_all_exits_1_when_errors_present` and `test_all_exits_0_when_no_errors`) with `with tempfile.TemporaryDirectory()` or `addCleanup`.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-04 Add guaranteed temporary-directory teardown in `tests/test_plan_priority_required.py` and `tests/test_backlog.py`. In `tests/test_plan_priority_required.py`, convert module-level `_repo` (called 15 times with `tempfile.mkdtemp()` and zero cleanup, including inside a loop in `ApprovalBackstopTests`) to a context manager backed by `tempfile.TemporaryDirectory` (or register `addCleanup` immediately at every call site with setup-failure cleanup inside `_repo`) so every temporary repository is deleted on both passing and failing exits. In `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity`, replace manual `tmp1 = tempfile.TemporaryDirectory()` and `tmp2 = tempfile.TemporaryDirectory()` plus trailing `.cleanup()` calls with `with tempfile.TemporaryDirectory()` context managers so an assertion failure cannot skip cleanup.
  - Depends on: none
  - Expected outcome: Running `tests/test_plan_priority_required.py` and `tests/test_backlog.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-05 Run all seven modified test modules under pytest in a fresh isolated `TMPDIR` (with `--basetemp` outside `TMPDIR`) and list `TMPDIR` (`ls -A`) to verify zero failures and zero surviving entries, then run bare `python3 -m pytest`, and finally commit all seven modified test files path-scoped via `aw commit 66jop-cek67 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All seven modules pass with zero failures, isolated `TMPDIR` contains zero entries after pytest exits, bare `python3 -m pytest` passes, and all edits are committed path-scoped via `aw commit`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog item `40puz-wod72` recorded `/tmp` tmpfs hitting 100% inode exhaustion (`1,048,450 / 1,048,576` inodes) during `run-20261222T023343Z-432420`, with top named offenders `aw_depgate_*` (3,100 directories, 153,334 inodes) and `aw_depgate_inst_*` (1,790 directories, 50,357 inodes) from `tests/test_ipd_dependency_statement_gate.py`, `aw_depchk_*` (4,745 directories, 73,986 inodes) from `tests/test_ipd_dependency_check.py`, and 36,826 uncleaned `tmpXXXXXXXX` directories containing `.aw` (670,213 inodes).
- `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, and `tests/test_plan_priority_required.py` currently have zero `rmtree`, `addCleanup`, or `tearDown` calls for their `tempfile.mkdtemp()` allocations.
- `tests/test_check_engine.py::_tree` allocates `Path(tempfile.mkdtemp())` and returns it without cleanup; 13 direct call sites across `NameGrammarTests`, `CollisionTests`, `LifecyclePlacementTests`, `Id6OutsideMetadataRegionTests._drift`, `EntryPointTests`, and `RetiredAndIgnoredScopeTests` never remove the directory (only `CollisionTests._identity_slot_normalization_tree` currently registers `self.addCleanup(shutil.rmtree, root, True)`).
- `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` allocates `tmp1` and `tmp2` via `tempfile.TemporaryDirectory()` without `with`, calling `.cleanup()` only at the end of the method.
- `unittest.TestCase.addCleanup(shutil.rmtree, path, True)` runs even when `setUp` raises partway through, unlike `tearDown`, provided `addCleanup` is registered immediately after allocating `path` and before later setup steps. Restrict cleanup strictly to newly allocated temporary directories.
- Keep all test assertions and table rows intact; do not delete or skip tests.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability / QA | `tests/test_ipd_dependency_statement_gate.py` (`HookRefusalTests.setUp` via `_mkrepo`, `InstallWriterTests.setUp`) and `tests/test_ipd_dependency_check.py` (`_mkrepo` inside table loops) leak thousands of `aw_depgate_*`, `aw_depgate_inst_*`, and `aw_depchk_*` directories per runner session (~278k inodes in the incident). |
| F-02 | High | Low | Reliability / QA | `tests/test_check_engine.py::_tree`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, and `tests/test_plan_priority_required.py::_repo` allocate bare `tempfile.mkdtemp()` directories containing `.aw` trees with zero teardown, directly feeding the 36,826 leaked `tmpXXXXXXXX` directories measured in `/tmp`. |
| F-03 | Low | Low | Reliability / QA | `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` relies on trailing `.cleanup()` calls instead of `with tempfile.TemporaryDirectory()`, leaving temporary directories uncleaned if an assertion fails mid-test. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    T1["E-01: test_ipd_dependency_statement_gate.py + test_ipd_dependency_check.py"] --> Check["E-05: Isolated TMPDIR pytest run + ls -A check"]
    T2["E-02: test_check_engine.py::_tree"] --> Check
    T3["E-03: test_ipd_authoring.py + test_ipd_lint.py"] --> Check
    T4["E-04: test_plan_priority_required.py::_repo + test_backlog.py"] --> Check
    Check --> C{"Zero failures and zero entries in TMPDIR?"}
    C -->|No| Fix["Identify and fix remaining leak site"]
    Fix --> Check
    C -->|Yes| Suite["E-05: Bare python3 -m pytest + aw commit 66jop-cek67"]
    Suite --> Done["Ready for finalize"]
```

1. **`tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py` (Remediation Risk: Low):** Ensure `_mkrepo` cleans up on partial setup failure, register `addCleanup` immediately after allocation in `HookRefusalTests.setUp` and `InstallWriterTests.setUp`, and convert `tests/test_ipd_dependency_check.py::_mkrepo` (or every caller loop) to guaranteed context-manager or `try...finally` teardown.
2. **`tests/test_check_engine.py` (Remediation Risk: Low):** Ensure every temporary directory created by module-level `_tree` is cleaned up deterministically via context manager, `try...finally`, or `addCleanup` across all 13 uncleaned call sites while keeping `CollisionTests._identity_slot_normalization_tree` compatible and `SetidLengthTests._tree` intact.
3. **`tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py` (Remediation Risk: Low):** Add guaranteed teardown (`addCleanup` registered immediately after allocation, or `with tempfile.TemporaryDirectory()`) to all seven uncleaned `tempfile.mkdtemp()` sites.
4. **`tests/test_plan_priority_required.py` and `tests/test_backlog.py` (Remediation Risk: Low):** Convert `_repo` in `tests/test_plan_priority_required.py` to guaranteed teardown across all 15 call sites and convert `tmp1` and `tmp2` in `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` to `with tempfile.TemporaryDirectory()`.

## Deferred / out of scope (with reason)

- Uncleaned `tempfile.mkdtemp()` sites in IPD-set, plans, and research test suites: handled by sibling Order 02 (`72wes-fib69`).
  - Carrier: 72wes-fib69
- Uncleaned `tempfile.mkdtemp()` and `NamedTemporaryFile(delete=False)` sites in runner, telemetry, gate, and tier-selection test suites: handled by sibling Order 03 (`70ris-cok76`).
  - Carrier: 70ris-cok76
- Process-cached template directory teardown (`conftest.py`, `tests/repo_template.py`, `tests/conformance_matrix.py`, `tests/record_builder.py`, `tests/support.py`), runner `suite_cache.py` `TMPDIR` scoping, and cross-Set behavioral zero-leak regression tests: handled by Order 04 (`86cub-hap72`).
  - Carrier: 86cub-hap72

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the seven audited test files owned by Order 01.
- Under-scope: none. Every uncleaned `mkdtemp` and non-context-manager `TemporaryDirectory` site inside these seven files is explicitly enumerated and verified via an isolated-`TMPDIR` pytest run.

## Required tests / validation

- Isolated-`TMPDIR` pytest execution of all seven modified modules (`tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`) using `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` followed by `ls -A <fresh-dir>`, confirming exit 0, zero failures, and zero leftover entries (including dotfiles) in `TMPDIR`.
- Bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) confirming exit 0 and zero regressions.

## Spec / documentation sync

N/A: modifies test-suite fixture teardown only; no CLI behavior, public API, or documentation changes.

## Open questions

No open questions. Backlog `40puz-wod72` and the per-file audit establish every leaking allocation site and the standard `unittest`/`pytest` cleanup mechanisms (`addCleanup`, `TemporaryDirectory`, `try...finally`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_ipd_dependency_statement_gate.py tests/test_ipd_dependency_check.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`aw_depgate_*`, `aw_depgate_inst_*`, `aw_depchk_*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_ipd_dependency_statement_gate.py tests/test_ipd_dependency_check.py` followed by `ls -A "$fresh"`. Output: `............................ [100%]`, `NOTE: 2 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `28 passed in 2.95s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_check_engine.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_check_engine.py` followed by `ls -A "$fresh"`. Output: `.............................................................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `62 passed in 3.98s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_ipd_authoring.py tests/test_ipd_lint.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_ipd_authoring.py tests/test_ipd_lint.py` followed by `ls -A "$fresh"`. Output: `116 passed in 3.10s`, `NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_plan_priority_required.py tests/test_backlog.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_plan_priority_required.py tests/test_backlog.py` followed by `ls -A "$fresh"`. Output: `....................................................................... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `71 passed in 2.79s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs from (1) the combined isolated-`TMPDIR` pytest run (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` over all seven modified modules) and post-run `ls -A <fresh-dir>` listing showing 0 remaining entries, (2) bare `python3 -m pytest` exiting 0 with 0 failures, and (3) `git show --stat HEAD` confirming only the seven declared paths were committed via `aw commit 66jop-cek67`.
  - Observed evidence: (1) Combined isolated-`TMPDIR` run across all seven modules (`TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_ipd_dependency_statement_gate.py tests/test_ipd_dependency_check.py tests/test_check_engine.py tests/test_ipd_authoring.py tests/test_ipd_lint.py tests/test_plan_priority_required.py tests/test_backlog.py` followed by `ls -A "$fresh"`): `277 passed in 7.11s`, `0 unlisted slow tests`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining). (2) Bare `python3 -m pytest`: exited 0 (`3975 passed, 1 skipped, 7 warnings in 29.15s`; note two earlier runs under concurrent host load of 5.96 and 5.44 passed all 3975 tests with 0 failures in 56.58s and 30.04s before the third run completed within the 30.00s core wall-time budget). (3) `aw commit 66jop-cek67` committed `131e364b461fe97964530579b2b17e4a56f57a17` (`aw commit: committed 7 path(s): 131e364b461fe97964530579b2b17e4a56f57a17`); `git show --stat HEAD` showed strictly the seven declared paths: `tests/test_backlog.py | 101 +++++----`, `tests/test_check_engine.py | 293 +++++++++++++-------------`, `tests/test_ipd_authoring.py | 118 ++++++-----`, `tests/test_ipd_dependency_check.py | 132 ++++++------`, `tests/test_ipd_dependency_statement_gate.py | 21 +-`, `tests/test_ipd_lint.py | 58 +++---`, `tests/test_plan_priority_required.py | 306 +++++++++++++++-------------` (`7 files changed, 535 insertions(+), 494 deletions(-)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 66jop-cek67 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 66jop-cek67 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 66jop-cek67 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

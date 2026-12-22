---
id: 66jop-cek67
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/66jop-cek67.jsonl; use `aw show 66jop-cek67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add guaranteed teardown to dependency, check-engine, and IPD tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate uncleaned temporary directories created by the seven highest-volume dependency-gate, dependency-check, check-engine, Implementation Plan Document (IPD) authoring and linting, plan-priority, and backlog test suites so pytest runs leave zero stray directories in `/tmp`. This plan is Order 01 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add guaranteed teardown to dependency, check-engine, IPD, priority, and backlog tests

- [ ] E-01 Add guaranteed temporary-directory teardown in `tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py`. In `tests/test_ipd_dependency_statement_gate.py`, register `self.addCleanup(shutil.rmtree, self.repo, True)` (or use `tempfile.TemporaryDirectory` with `addCleanup`) in `HookRefusalTests.setUp` (for `aw_depgate_*` from `_mkrepo`) and `InstallWriterTests.setUp` (for `aw_depgate_inst_*`), ensuring teardown runs even when `setUp` or a test raises. In `tests/test_ipd_dependency_check.py`, convert `_mkrepo` (`aw_depchk_*`) to a context manager (or wrap every `_mkrepo()` call across `EvaluatorRuleMatrixTests`, `CheckSurfaceTests`, `PhasedLintTests`, `GrandfatheringTests`, `FromSpecSchemaRecognitionTests`, and `FromSpecDanglingRuleTests`, including inside table-driven loops) so every directory is removed immediately after each row or test completes.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py` passes with zero failures and leaves zero `aw_depgate_*`, `aw_depgate_inst_*`, or `aw_depchk_*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-02 Add guaranteed temporary-directory teardown for module-level `_tree` in `tests/test_check_engine.py`. Ensure every directory created by `tests/test_check_engine.py::_tree` (including calls inside loops across `self.NAMES`, `self.COLLISIONS`, `_identity_slot_normalization_tree`, and every class helper delegating to `_tree`) is cleaned up deterministically via a context manager, `try...finally` with `shutil.rmtree(..., ignore_errors=True)`, or `self.addCleanup`, while preserving every test assertion and table row.
  - Depends on: none
  - Expected outcome: Running `tests/test_check_engine.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-03 Add guaranteed temporary-directory teardown in `tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py`. In `tests/test_ipd_authoring.py`, register `addCleanup(shutil.rmtree, self.tmp, True)` (or `TemporaryDirectory`) in `ScaffoldTests.setUp` and `SyncTests.setUp`, and wrap all three method-local `tempfile.mkdtemp()` calls in `AtomicWriteTests` and `AtomicWriteDelegatesToCoreTests` with `with tempfile.TemporaryDirectory()` or `addCleanup`. In `tests/test_ipd_lint.py`, wrap both `tempfile.mkdtemp()` calls in `ExitCodeTests` with `with tempfile.TemporaryDirectory()` or `addCleanup`.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-04 Add guaranteed temporary-directory teardown in `tests/test_plan_priority_required.py` and `tests/test_backlog.py`. In `tests/test_plan_priority_required.py`, convert module-level `_repo` (called 15 times with `tempfile.mkdtemp()` and zero cleanup) to a context manager or register `addCleanup` at every call site so every temporary repository is deleted on both passing and failing exits. In `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity`, replace manual `tmp1 = tempfile.TemporaryDirectory()` / `tmp2 = tempfile.TemporaryDirectory()` and trailing `.cleanup()` calls with `with tempfile.TemporaryDirectory()` context managers so an assertion failure cannot skip cleanup.
  - Depends on: none
  - Expected outcome: Running `tests/test_plan_priority_required.py` and `tests/test_backlog.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-05 Run all seven modified test modules under pytest in a fresh isolated `TMPDIR` (with `--basetemp` outside `TMPDIR`) to verify zero failures and zero surviving entries in `TMPDIR`, run bare `python3 -m pytest`, and commit all seven modified test files path-scoped via `aw commit 66jop-cek67 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All seven modules pass with zero failures, isolated `TMPDIR` contains zero entries after pytest exits, bare `python3 -m pytest` passes, and all edits are committed path-scoped via `aw commit`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Backlog item `40puz-wod72` recorded `/tmp` tmpfs hitting 100% inode exhaustion (`1,048,450 / 1,048,576` inodes) during `run-20261222T023343Z-432420`, with top named offenders `aw_depgate_*` (3,100 directories, 153,334 inodes) and `aw_depgate_inst_*` (1,790 directories, 50,357 inodes) from `tests/test_ipd_dependency_statement_gate.py`, `aw_depchk_*` (4,745 directories, 73,986 inodes) from `tests/test_ipd_dependency_check.py`, and 36,826 uncleaned `tmpXXXXXXXX` directories containing `.aw` (670,213 inodes).
- `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, and `tests/test_plan_priority_required.py` currently have zero `rmtree`, `addCleanup`, or `tearDown` calls for their `tempfile.mkdtemp()` allocations.
- `tests/test_check_engine.py::_tree` allocates `Path(tempfile.mkdtemp())` and returns it to table-driven loops (`self.NAMES`, `self.COLLISIONS`, and sibling classes) without removing the directory.
- `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` allocates `tmp1` and `tmp2` via `tempfile.TemporaryDirectory()` without `with`, calling `.cleanup()` only at the end of the method.
- `unittest.TestCase.addCleanup(shutil.rmtree, path, True)` runs even when `setUp` raises partway through, unlike `tearDown`.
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
    T1["E-01: test_ipd_dependency_statement_gate.py + test_ipd_dependency_check.py"] --> V["E-05: Isolated TMPDIR zero-leak check + bare pytest + aw commit"]
    T2["E-02: test_check_engine.py::_tree"] --> V
    T3["E-03: test_ipd_authoring.py + test_ipd_lint.py"] --> V
    T4["E-04: test_plan_priority_required.py::_repo + test_backlog.py"] --> V
    V --> C{"Leftover entries in TMPDIR == 0?"}
    C -->|Yes| Done["Ready for finalize"]
    C -->|No| Fix["Identify and fix remaining leak site"]
    Fix --> V
```

1. **`tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py` (Remediation Risk: Low):** Register `addCleanup` in `HookRefusalTests.setUp` and `InstallWriterTests.setUp`, and convert `tests/test_ipd_dependency_check.py::_mkrepo` (or every caller loop) to guaranteed context-manager / `try...finally` teardown.
2. **`tests/test_check_engine.py` (Remediation Risk: Low):** Ensure every temporary repo created by `_tree` is cleaned up deterministically via context manager, `try...finally`, or `addCleanup` across all call sites and table loops.
3. **`tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py` (Remediation Risk: Low):** Add guaranteed teardown (`addCleanup` or `with tempfile.TemporaryDirectory()`) to all seven uncleaned `tempfile.mkdtemp()` sites.
4. **`tests/test_plan_priority_required.py` and `tests/test_backlog.py` (Remediation Risk: Low):** Convert `_repo` in `tests/test_plan_priority_required.py` to guaranteed teardown across all 15 call sites and convert `tmp1`/`tmp2` in `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` to `with tempfile.TemporaryDirectory()`.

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

- Isolated-`TMPDIR` pytest execution of all seven modified modules (`tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, and `tests/test_backlog.py`) with `--basetemp` outside `TMPDIR`, confirming exit 0, zero failures, and zero leftover entries in `TMPDIR`.
- Bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) confirming exit 0 and zero regressions.

## Spec / documentation sync

N/A: modifies test-suite fixture teardown only; no CLI behavior, public API, or documentation changes.

## Open questions

No open questions. Backlog `40puz-wod72` and the per-file audit establish every leaking allocation site and the standard `unittest`/`pytest` cleanup mechanisms (`addCleanup`, `TemporaryDirectory`, `try...finally`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual command output from running `tests/test_ipd_dependency_statement_gate.py` and `tests/test_ipd_dependency_check.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover entries (`aw_depgate_*`, `aw_depgate_inst_*`, `aw_depchk_*`).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual command output from running `tests/test_check_engine.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual command output from running `tests/test_ipd_authoring.py` and `tests/test_ipd_lint.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual command output from running `tests/test_plan_priority_required.py` and `tests/test_backlog.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs from (1) the combined isolated-`TMPDIR` pytest run of all seven modified modules and post-run `TMPDIR` listing showing 0 remaining entries, (2) bare `python3 -m pytest` exiting 0 with 0 failures, and (3) `git show --stat HEAD` confirming only the seven declared paths were committed via `aw commit 66jop-cek67`.
  - Observed evidence:
  - Result: pending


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

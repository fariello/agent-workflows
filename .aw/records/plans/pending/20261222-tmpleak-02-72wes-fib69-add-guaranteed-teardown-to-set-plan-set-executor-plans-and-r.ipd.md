---
id: 72wes-fib69
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/72wes-fib69.jsonl; use `aw show 72wes-fib69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add guaranteed teardown to set-plan, set-executor, plans, and research tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate all 39 uncleaned `tempfile.mkdtemp()` allocations across eight test suites so pytest runs stop leaking `tmpXXXXXXXX` directories containing `.aw` trees in `/tmp` or the temporary-directory environment variable (`TMPDIR`). The eight suites cover Implementation Plan Document (IPD) Set planning and execution, plans archiving and indexing, and research archiving, creation, and indexing. This plan is Order 02 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add guaranteed teardown to IPD-set, plans, and research test suites

- [x] E-01 Add guaranteed temporary-directory teardown in `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` (importing `shutil` where `shutil.rmtree` is used). In `tests/test_ipd_set_plan.py`, register `self.addCleanup(shutil.rmtree, self.root, True)` (or `tempfile.TemporaryDirectory` with `addCleanup`) immediately after allocating `self.root` and before later setup steps in `ResolveSetV01.setUp`, `CompileManifestV02.setUp`, and `PlanOnlyV03.setUp`, and wrap `root2` in `CompileManifestV02.test_high_confidence_read_only_can_be_parallel`. In `tests/test_ipd_set_executor.py`, wrap `_approved_manifest` in `with tempfile.TemporaryDirectory()` (it resolves and compiles in memory before returning), register `self.addCleanup(shutil.rmtree, self.root, True)` immediately after `mkdtemp()` and before `git init` in `WorktreeLeaseV02.setUp`, and wrap `root` in `LifecycleV03.test_resume_fails_closed_on_unknown_outcome`. In `tests/test_exec_set_workflow.py`, wrap all four `tempfile.mkdtemp()` calls in `ExecSetCliSurfaceV02` with `with tempfile.TemporaryDirectory()` or `addCleanup`.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-02 Add guaranteed temporary-directory teardown in `tests/test_plans_archive.py` and `tests/test_plans_index.py` (importing `shutil` where `shutil.rmtree` is used). Register `self.addCleanup(shutil.rmtree, self.root, True)` (or `tempfile.TemporaryDirectory` with `addCleanup`) immediately after allocating `self.root` and before subsequent setup steps in `tests/test_plans_archive.py` (`ShardMoveTests.setUp` and `ArchiveVerbTests.setUp`) and in `tests/test_plans_index.py` (`ScanTests.setUp`, `FindTests.setUp`, and `CheckDriftTests.setUp`).
  - Depends on: none
  - Expected outcome: Running `tests/test_plans_archive.py` and `tests/test_plans_index.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-03 Add guaranteed temporary-directory teardown in `tests/test_research_archive.py` and `tests/test_research_cmd_create.py` (importing `shutil` in `tests/test_research_cmd_create.py` where `shutil.rmtree` is used). In `tests/test_research_archive.py`, register `self.addCleanup(shutil.rmtree, self.root, True)` (or `TemporaryDirectory` with `addCleanup`) immediately after allocating `self.root` and before later setup steps in all seven uncleaned `setUp` methods (`TransitionTests`, `TargetedArchiveTests`, `SweepTests`, `MiscategorizedTests`, `IndexRefreshTests`, `SuggestTriageTests`, and `BehavioralParityAndRefusalTests`), and wrap the two method-local `tempfile.mkdtemp()` calls in `GuardTests.test_legacy_layout_parity` and `GuardTests.test_confinement_guard`. In `tests/test_research_cmd_create.py`, register `addCleanup` immediately after allocating `self.root` in all four uncleaned `setUp` methods (`NewPlanTests`, `WriteSafetyTests`, `ComparisonTests`, and `SetOutcomeTests`). In `SetOutcomeTests.test_run_set_outcome_tolerates_two_spellings_of_one_dir`, wrap the parent temporary directory of the `alias` symlink (for example `with tempfile.TemporaryDirectory() as td: alias = Path(td) / "alias"`, or register `self.addCleanup(shutil.rmtree, alias_parent, True)` on the `mkdtemp()` parent before `os.symlink`) rather than passing the `alias` symlink itself to `shutil.rmtree`, so the parent directory is always removed even when `os.symlink` triggers `skipTest`.
  - Depends on: none
  - Expected outcome: Running `tests/test_research_archive.py` and `tests/test_research_cmd_create.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-04 Add guaranteed temporary-directory teardown in `tests/test_research_index.py`. Register `self.addCleanup(shutil.rmtree, self.root, True)` (or `tempfile.TemporaryDirectory` with `addCleanup`) immediately after allocating `self.root` and before later setup steps in all nine uncleaned `setUp` methods (`IndexBuildTests`, `FindTests`, `CheckDriftTests`, `UnrunDerivationTests`, `StaleStateDriftTests`, `ConsumedByIndexTests`, `ConsumedByValidationTests`, `PendingQueryTests`, and `StatusTierMismatchTests`), while keeping the existing four `tearDown`-managed classes intact.
  - Depends on: none
  - Expected outcome: Running `tests/test_research_index.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: performed

- [x] E-05 Run all eight modified test modules under pytest in a fresh isolated `TMPDIR` (with `--basetemp` outside `TMPDIR`) and list `TMPDIR` (`ls -A`) to verify zero failures and zero surviving entries, then run bare `python3 -m pytest`, and finally commit all eight modified test files path-scoped via `aw commit 72wes-fib69 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All eight modules pass with zero failures, isolated `TMPDIR` contains zero entries after pytest exits, bare `python3 -m pytest` passes, and all edits are committed path-scoped via `aw commit`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog item `40puz-wod72` measured 36,826 uncleaned `tmpXXXXXXXX` directories containing `.aw` (670,213 inodes) in `/tmp` during `run-20261222T023343Z-432420`.
- Six of these eight modules (`tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_cmd_create.py`, and `tests/test_ipd_set_plan.py` for its four `mkdtemp()` sites) have zero `shutil.rmtree` calls; `tests/test_research_archive.py` cleans only 3 of 12 `mkdtemp()` sites (across 11 classes) and `tests/test_research_index.py` cleans only 4 of 13 classes.
- `tests/test_ipd_set_executor.py::_approved_manifest` resolves the Set (`SP.resolve_set`) and compiles the manifest in memory (`SP.compile_manifest`) before returning, so `with tempfile.TemporaryDirectory()` cleans up immediately inside `_approved_manifest` without altering caller signatures.
- `unittest.TestCase.addCleanup(shutil.rmtree, path, True)` runs even if `setUp` raises partway through, unlike `tearDown`, provided `addCleanup` is registered immediately after allocating `path` and before later setup steps. Restrict cleanup strictly to newly allocated temporary directories.
- Order 02 declares strictly disjoint `scope_paths` from Order 01 (`66jop-cek67`) and Order 03 (`70ris-cok76`), allowing safe parallel execution.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability / QA | `tests/test_ipd_set_plan.py` (4 sites), `tests/test_ipd_set_executor.py` (3 sites including `_approved_manifest`), and `tests/test_exec_set_workflow.py` (4 sites) leak bare `tempfile.mkdtemp()` `.aw` trees on every test run. |
| F-02 | High | Low | Reliability / QA | `tests/test_plans_archive.py` (2 `setUp` methods) and `tests/test_plans_index.py` (3 `setUp` methods) allocate `self.root = Path(tempfile.mkdtemp())` with no `addCleanup` or `tearDown`. |
| F-03 | High | Low | Reliability / QA | `tests/test_research_archive.py` (9 sites), `tests/test_research_cmd_create.py` (5 sites), and `tests/test_research_index.py` (9 `setUp` methods) allocate 23 uncleaned `tempfile.mkdtemp()` directories across dozens of test methods on every suite run. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S1["E-01: test_ipd_set_plan.py + test_ipd_set_executor.py + test_exec_set_workflow.py"] --> Check["E-05: Isolated TMPDIR pytest run + ls -A check"]
    S2["E-02: test_plans_archive.py + test_plans_index.py"] --> Check
    S3["E-03: test_research_archive.py + test_research_cmd_create.py"] --> Check
    S4["E-04: test_research_index.py"] --> Check
    Check --> C{"Zero failures and zero entries in TMPDIR?"}
    C -->|No| Fix["Identify and fix remaining leak site"]
    Fix --> Check
    C -->|Yes| Suite["E-05: Bare python3 -m pytest + aw commit 72wes-fib69"]
    Suite --> Done["Ready for finalize"]
```

1. **`tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` (Remediation Risk: Low):** Add guaranteed teardown across all 11 uncleaned `tempfile.mkdtemp()` sites, registering `addCleanup` immediately after allocation in `setUp` methods and using `with tempfile.TemporaryDirectory()` inside `_approved_manifest`.
2. **`tests/test_plans_archive.py` and `tests/test_plans_index.py` (Remediation Risk: Low):** Register `addCleanup(shutil.rmtree, self.root, True)` immediately after allocation in all five `setUp` methods.
3. **`tests/test_research_archive.py` and `tests/test_research_cmd_create.py` (Remediation Risk: Low):** Add guaranteed teardown to all 14 uncleaned `tempfile.mkdtemp()` sites across `setUp` methods and test methods, wrapping the parent temp directory of the `alias` symlink in `SetOutcomeTests.test_run_set_outcome_tolerates_two_spellings_of_one_dir`.
4. **`tests/test_research_index.py` (Remediation Risk: Low):** Register `addCleanup(shutil.rmtree, self.root, True)` immediately after allocation in all nine uncleaned `setUp` methods.

## Deferred / out of scope (with reason)

- Uncleaned `tempfile.mkdtemp()` sites in dependency-gate, dependency-check, check-engine, IPD authoring/lint, priority, and backlog test suites: handled by sibling Order 01 (`66jop-cek67`).
  - Carrier: 66jop-cek67
  - Carrier-Evidence: .aw/records/plans/executed/20261222-tmpleak-01-66jop-cek67-add-guaranteed-teardown-to-dependency-check-engine-and-ipd-t.ipd.md
- Uncleaned `tempfile.mkdtemp()` and `NamedTemporaryFile(delete=False)` sites in runner, telemetry, gate, and tier-selection test suites: handled by sibling Order 03 (`70ris-cok76`).
  - Carrier: 70ris-cok76
- Process-cached template directory teardown, `suite_cache.py` `TMPDIR` containment, and whole-Set zero-leak behavioral regression tests: handled by Order 04 (`86cub-hap72`).
  - Carrier: 86cub-hap72

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the eight audited test files owned by Order 02.
- Under-scope: none. Every uncleaned `tempfile.mkdtemp()` site across all eight files is explicitly enumerated and verified via an isolated-`TMPDIR` pytest run.

## Required tests / validation

- Isolated-`TMPDIR` pytest execution of all eight modified modules (`tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`) using `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` followed by `ls -A <fresh-dir>`, confirming exit 0, zero failures, and zero leftover entries (including dotfiles) in `TMPDIR`.
- Bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) confirming exit 0 and zero regressions.

## Spec / documentation sync

N/A: modifies test-suite fixture teardown only; no CLI behavior, public API, or documentation changes.

## Open questions

No open questions. Backlog `40puz-wod72` and the per-file audit establish every leaking allocation site and the standard teardown mechanisms (`addCleanup`, `TemporaryDirectory`, `try...finally`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_ipd_set_plan.py tests/test_ipd_set_executor.py tests/test_exec_set_workflow.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries.
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_ipd_set_plan.py tests/test_ipd_set_executor.py tests/test_exec_set_workflow.py` followed by `ls -A "$fresh"`. Output: `.............................................................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `62 passed in 3.13s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_plans_archive.py tests/test_plans_index.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_plans_archive.py tests/test_plans_index.py` followed by `ls -A "$fresh"`. Output: `.......................... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `26 passed in 3.70s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_research_archive.py tests/test_research_cmd_create.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_research_archive.py tests/test_research_cmd_create.py` followed by `ls -A "$fresh"`. Output: `................................................... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `51 passed in 2.86s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual command output from running `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> tests/test_research_index.py` followed by `ls -A <fresh-dir>`, confirming exit 0, 0 failures, and 0 leftover entries (`tmp*`).
  - Observed evidence: Ran `TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_research_index.py` followed by `ls -A "$fresh"`. Output: `................................................ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `48 passed in 2.07s`, `EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs from (1) the combined isolated-`TMPDIR` pytest run (`TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` over all eight modified modules) and post-run `ls -A <fresh-dir>` listing showing 0 remaining entries, (2) bare `python3 -m pytest` exiting 0 with 0 failures, and (3) `git show --stat HEAD` confirming only the eight declared paths were committed via `aw commit 72wes-fib69`.
  - Observed evidence: (1) Combined isolated-`TMPDIR` run across all eight modules (`TMPDIR="$fresh" python3 -m pytest --basetemp="$base" tests/test_ipd_set_plan.py tests/test_ipd_set_executor.py tests/test_exec_set_workflow.py tests/test_plans_archive.py tests/test_plans_index.py tests/test_research_archive.py tests/test_research_cmd_create.py tests/test_research_index.py` followed by `ls -A "$fresh"`): `187 passed in 4.77s`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `COMBINED_EXIT_CODE=0`, `LS_A_START` / `LS_A_END` (0 entries remaining). (2) Bare `python3 -m pytest`: exited 0 (`3975 passed, 1 skipped, 7 warnings in 28.43s`, `BARE_PYTEST_EXIT_CODE=0`; two earlier runs under concurrent host load of 5.30 and 5.27 passed all 3975 tests with 0 failures in 55.59s and 30.29s before the third run completed within the 30.00s core wall-time budget). (3) `aw commit 72wes-fib69` committed `e40a1009fef07778db9b453e662326335724f198` (`aw commit: committed 8 path(s): e40a1009fef07778db9b453e662326335724f198`); `git show --stat HEAD` showed strictly the eight declared paths: `tests/test_exec_set_workflow.py | 140 +++++++++++++++++-----------------`, `tests/test_ipd_set_executor.py | 152 +++++++++++++++++++------------------`, `tests/test_ipd_set_plan.py | 60 ++++++++-------`, `tests/test_plans_archive.py | 3 +`, `tests/test_plans_index.py | 4 +`, `tests/test_research_archive.py | 154 ++++++++++++++++++++------------------`, `tests/test_research_cmd_create.py | 30 +++++---`, `tests/test_research_index.py | 10 +++` (`8 files changed, 304 insertions(+), 249 deletions(-)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 72wes-fib69 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 72wes-fib69 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 72wes-fib69 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

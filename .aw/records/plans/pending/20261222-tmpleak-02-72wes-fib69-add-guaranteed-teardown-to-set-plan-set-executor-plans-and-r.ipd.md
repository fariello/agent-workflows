---
id: 72wes-fib69
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/72wes-fib69.jsonl; use `aw show 72wes-fib69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add guaranteed teardown to set-plan, set-executor, plans, and research tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate all uncleaned `tempfile.mkdtemp()` allocations across the eight Implementation Plan Document (IPD) Set, plans archive/index, and research archive/create/index test suites so pytest runs stop leaking `tmpXXXXXXXX` directories containing `.aw` trees in `/tmp`. This plan is Order 02 of plan Set `tmpleak` (orchestrated by `10fet-voq47`) for backlog item `40puz-wod72`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add guaranteed teardown to IPD-set, plans, and research test suites

- [ ] E-01 Add guaranteed temporary-directory teardown in `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py`. In `tests/test_ipd_set_plan.py`, register `addCleanup(shutil.rmtree, self.root, True)` (or `TemporaryDirectory`) in `ResolveSetV01`, `CompileManifestV02`, and `PlanOnlyV03` `setUp` methods plus `root2` in `CompileManifestV02`. In `tests/test_ipd_set_executor.py`, wrap `_approved_manifest` in `with tempfile.TemporaryDirectory()` (it resolves and compiles in memory before returning), register `addCleanup` in `WorktreeLeaseV02.setUp`, and wrap `root` in `LifecycleV03`. In `tests/test_exec_set_workflow.py`, wrap all four `tempfile.mkdtemp()` calls in `ExecSetCliSurfaceV02` with `with tempfile.TemporaryDirectory()` or `addCleanup`.
  - Depends on: none
  - Expected outcome: Running `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-02 Add guaranteed temporary-directory teardown in `tests/test_plans_archive.py` and `tests/test_plans_index.py`. Register `self.addCleanup(shutil.rmtree, self.root, True)` (or `TemporaryDirectory` with `addCleanup`) in `tests/test_plans_archive.py` (`ShardMoveTests.setUp` and `ArchiveVerbTests.setUp`) and in `tests/test_plans_index.py` (`ScanTests.setUp`, `FindTests.setUp`, and `CheckDriftTests.setUp`).
  - Depends on: none
  - Expected outcome: Running `tests/test_plans_archive.py` and `tests/test_plans_index.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-03 Add guaranteed temporary-directory teardown in `tests/test_research_archive.py` and `tests/test_research_cmd_create.py`. In `tests/test_research_archive.py`, add `addCleanup(shutil.rmtree, self.root, True)` (or `TemporaryDirectory`) to all seven uncleaned `setUp` methods (`TransitionTests`, `TargetedArchiveTests`, `SweepTests`, `MiscategorizedTests`, `IndexRefreshTests`, `SuggestTriageTests`, and `BehavioralParityAndRefusalTests`) and wrap the two method-local `tempfile.mkdtemp()` calls in `GuardTests.test_legacy_layout_parity` and `GuardTests.test_confinement_guard`. In `tests/test_research_cmd_create.py`, add `addCleanup` to all four uncleaned `setUp` methods (`NewPlanTests`, `WriteSafetyTests`, `ComparisonTests`, and `SetOutcomeTests`) and wrap `alias` in `SetOutcomeTests.test_run_set_outcome_tolerates_two_spellings_of_one_dir` with `with tempfile.TemporaryDirectory()` or `addCleanup`.
  - Depends on: none
  - Expected outcome: Running `tests/test_research_archive.py` and `tests/test_research_cmd_create.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-04 Add guaranteed temporary-directory teardown in `tests/test_research_index.py`. Register `self.addCleanup(shutil.rmtree, self.root, True)` (or `TemporaryDirectory` with `addCleanup`) in all nine uncleaned `setUp` methods (`IndexBuildTests`, `FindTests`, `CheckDriftTests`, `UnrunDerivationTests`, `StaleStateDriftTests`, `ConsumedByIndexTests`, `ConsumedByValidationTests`, `PendingQueryTests`, and `StatusTierMismatchTests`), while keeping the existing four `tearDown`-managed classes intact.
  - Depends on: none
  - Expected outcome: Running `tests/test_research_index.py` passes with zero failures and leaves zero `tmp*` directories in `TMPDIR`.
  - Execution state: pending

- [ ] E-05 Run all eight modified test modules under pytest in a fresh isolated `TMPDIR` (with `--basetemp` outside `TMPDIR`) to verify zero failures and zero surviving entries in `TMPDIR`, run bare `python3 -m pytest`, and commit all eight modified test files path-scoped via `aw commit 72wes-fib69 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All eight modules pass with zero failures, isolated `TMPDIR` contains zero entries after pytest exits, bare `python3 -m pytest` passes, and all edits are committed path-scoped via `aw commit`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Backlog item `40puz-wod72` measured 36,826 uncleaned `tmpXXXXXXXX` directories containing `.aw` (670,213 inodes) in `/tmp` during `run-20261222T023343Z-432420`.
- Six of these eight modules (`tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_cmd_create.py`, and `tests/test_ipd_set_plan.py` for its four `mkdtemp()` sites) have zero `shutil.rmtree` calls; `tests/test_research_archive.py` cleans only 3 of 12 classes and `tests/test_research_index.py` cleans only 4 of 13 classes.
- `tests/test_ipd_set_executor.py::_approved_manifest` resolves the Set (`SP.resolve_set`) and compiles the manifest in memory (`SP.compile_manifest`) before returning, so `with tempfile.TemporaryDirectory()` cleans up immediately inside `_approved_manifest` without altering caller signatures.
- `unittest.TestCase.addCleanup(shutil.rmtree, path, True)` runs even if `setUp` raises partway through, unlike `tearDown`.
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
    S1["E-01: test_ipd_set_plan.py + test_ipd_set_executor.py + test_exec_set_workflow.py"] --> V["E-05: Isolated TMPDIR zero-leak check + bare pytest + aw commit"]
    S2["E-02: test_plans_archive.py + test_plans_index.py"] --> V
    S3["E-03: test_research_archive.py + test_research_cmd_create.py"] --> V
    S4["E-04: test_research_index.py"] --> V
    V --> C{"Leftover entries in TMPDIR == 0?"}
    C -->|Yes| Done["Ready for finalize"]
    C -->|No| Fix["Identify and fix remaining leak site"]
    Fix --> V
```

1. **`tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` (Remediation Risk: Low):** Add guaranteed teardown across all 11 uncleaned `tempfile.mkdtemp()` sites, including `with tempfile.TemporaryDirectory()` inside `_approved_manifest`.
2. **`tests/test_plans_archive.py` and `tests/test_plans_index.py` (Remediation Risk: Low):** Register `addCleanup(shutil.rmtree, self.root, True)` in all five `setUp` methods.
3. **`tests/test_research_archive.py` and `tests/test_research_cmd_create.py` (Remediation Risk: Low):** Add guaranteed teardown to all 14 uncleaned `tempfile.mkdtemp()` sites across `setUp` methods and test methods.
4. **`tests/test_research_index.py` (Remediation Risk: Low):** Register `addCleanup(shutil.rmtree, self.root, True)` in all nine uncleaned `setUp` methods.

## Deferred / out of scope (with reason)

- Uncleaned `tempfile.mkdtemp()` sites in dependency-gate, dependency-check, check-engine, IPD authoring/lint, priority, and backlog test suites: handled by sibling Order 01 (`66jop-cek67`).
  - Carrier: 66jop-cek67
- Uncleaned `tempfile.mkdtemp()` and `NamedTemporaryFile(delete=False)` sites in runner, telemetry, gate, and tier-selection test suites: handled by sibling Order 03 (`70ris-cok76`).
  - Carrier: 70ris-cok76
- Process-cached template directory teardown, `suite_cache.py` `TMPDIR` containment, and whole-Set zero-leak behavioral regression tests: handled by Order 04 (`86cub-hap72`).
  - Carrier: 86cub-hap72

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the eight audited test files owned by Order 02.
- Under-scope: none. Every uncleaned `tempfile.mkdtemp()` site across all eight files is explicitly enumerated and verified via an isolated-`TMPDIR` pytest run.

## Required tests / validation

- Isolated-`TMPDIR` pytest execution of all eight modified modules (`tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, and `tests/test_research_index.py`) with `--basetemp` outside `TMPDIR`, confirming exit 0, zero failures, and zero leftover entries in `TMPDIR`.
- Bare `python3 -m pytest` confirming exit 0 and zero regressions.

## Spec / documentation sync

N/A: modifies test-suite fixture teardown only; no CLI behavior, public API, or documentation changes.

## Open questions

No open questions. Backlog `40puz-wod72` and the per-file audit establish every leaking allocation site and the standard teardown mechanisms (`addCleanup`, `TemporaryDirectory`, `try...finally`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual command output from running `tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, and `tests/test_exec_set_workflow.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover entries.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual command output from running `tests/test_plans_archive.py` and `tests/test_plans_index.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual command output from running `tests/test_research_archive.py` and `tests/test_research_cmd_create.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual command output from running `tests/test_research_index.py` under pytest with a fresh `TMPDIR` (and `--basetemp` outside `TMPDIR`) followed by listing `TMPDIR`, confirming 0 failures and 0 leftover `tmp*` entries.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs from (1) the combined isolated-`TMPDIR` pytest run of all eight modified modules and post-run `TMPDIR` listing showing 0 remaining entries, (2) bare `python3 -m pytest` exiting 0 with 0 failures, and (3) `git show --stat HEAD` confirming only the eight declared paths were committed via `aw commit 72wes-fib69`.
  - Observed evidence:
  - Result: pending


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

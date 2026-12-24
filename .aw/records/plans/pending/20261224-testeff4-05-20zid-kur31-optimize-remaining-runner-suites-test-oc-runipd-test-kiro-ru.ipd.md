---
id: 20zid-kur31
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/20zid-kur31.jsonl; use `aw show 20zid-kur31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize remaining runner suites test_oc_runipd, test_kiro_runipd, and test_production_correction_turn

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate remaining non-boundary pinned-CLI subprocess spawns, redundant `start_suite_baseline` worktrees, and per-test git-commit fixture rebuilds across `tests/test_oc_runipd.py` (42.66s baseline), `tests/test_kiro_runipd.py` (24.56s baseline), and `tests/test_production_correction_turn.py` (23.04s baseline) while keeping all real watchdog, import-pinning, Kiro qualification/redaction/sandbox, and isolated-worktree boundary assertions intact, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize remaining classes in `tests/test_oc_runipd.py`

- [ ] E-01 Expand `tests/support.py::inproc_pinned_cli` and `agent_workflows/runner_shared.py::start_suite_baseline` patching across the non-pinning, non-watchdog classes in `tests/test_oc_runipd.py` that Wave 3 (`88kaq-zur69`) left unoptimized:
  1. In `tests/test_oc_runipd.py::FailClosedIntegrationGuardTests.setUp`, `tests/test_oc_runipd.py::WorktreeIsolationTests.setUp`, `tests/test_oc_runipd.py::SelfFinalizeHelperTests.setUp`, and `tests/test_oc_runipd.py::SpecEditReportBehavioralTests.setUp`, preserve `tests/support.py::declare_execution_role(self)` and enter `tests/support.py::inproc_pinned_cli()` plus patch `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))` (unwound via `addCleanup` for Python 3.9 compatibility; remove the now-redundant duplicate entry in subclass `TestDeferredReattemptBacklogCloseCoordinatorWorktree.setUp` if inherited cleanly from `FailClosedIntegrationGuardTests.setUp`).
  2. Audit `tests/test_oc_runipd.py::AllSelectorAndFullAutoTests` (6.00s across 2 tests) and `tests/test_oc_runipd.py::ReviewPlanRoutingTests` (3.14s): where fake `opencode` scripts are used and `observe_opencode_policy` behavior is not under test, patch `agent_workflows/runners/oc.py::observe_opencode_policy` (or verify whether caching/stubbing the fake binary's `--version`/`debug config` probe cuts the 2 redundant policy-probe subprocesses per turn) while preserving every test that explicitly asserts `observe_opencode_policy` or containment posture.
  3. Keep `tests/test_oc_runipd.py::StallWatchdogTests` (real OS watchdog and 4.0s active-child sleep vs 3.0s timeout from backlog `66gug-rod26`) and any test asserting real subprocess `PYTHONPATH` / tool-identity pinning completely untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero removed tests, preserved `StallWatchdogTests` and worktree-isolation/merge-guard coverage, and measurable wall-clock reduction from the pre-edit baseline.
  - Execution state: pending

### Task group 2: Optimize `tests/test_kiro_runipd.py` and `tests/test_production_correction_turn.py`

- [ ] E-02 Optimize fixture setup and non-pinning subprocess overhead in `tests/test_kiro_runipd.py` while keeping all real `tests/fake_kiro_cli.py` chat subprocesses, qualification checks, redaction checks, and sandbox refusals intact:
  1. Replace per-test `git add .gitignore` + `git commit` in `tests/test_kiro_runipd.py::_init_git_repo` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (with `.gitignore` already committed, registered via `tests/support.py::register_process_tempdir` and ignoring transient git lock files on copy).
  2. Add a per-worker cached single-plan repository template for the 7 parametrized cases of `tests/test_kiro_runipd.py::TestKiroTerminalFailuresAndRecovery.test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane` (which all test identical single-plan `kir301` repositories differing only in `stream_mode` / `slug`, or clone one cached `kir301` template per case) so those 7 cases do not repeat `RecordBuilder` + `git add` + `git commit` 7 times.
  3. Add a scoped fixture entering `tests/support.py::inproc_pinned_cli()` and patching `agent_workflows/runner_shared.py::start_suite_baseline` across tests that execute `initialize_run` or `run_queue`, explicitly excluding `tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels.test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv` (which directly spies on `runner_shared.subprocess.run` to assert pinned argv).
  4. Keep `tests/test_kiro_runipd.py::qualified_v3_registry_path` and all real `fake_kiro_cli` subprocess invocations, `KIRO_API_KEY` / GitHub Personal Access Token (PAT) redaction checks, and hardened/sandbox refusal checks completely intact.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_kiro_runipd.py` pass with 0 failures, zero removed tests, full offline Kiro V3 behavioral coverage preserved, and measurable wall-clock reduction from the pre-edit baseline.
  - Execution state: pending

- [ ] E-03 Optimize repeated per-host repository commits in `tests/test_production_correction_turn.py`:
  1. Add per-worker cached committed fixture templates (built on `tests/test_production_correction_turn.py::_get_correction_turn_base_template` and registered with `tests/support.py::register_process_tempdir`) for the repeated starting worlds shared across the `("oc", oc_runipd)` and `("agy", agy_runipd)` subtests in `tests/test_production_correction_turn.py::TestProductionCorrectionTurn` (open backlog item, approved spec, and `to-review` orchestrator + single child plan with and without `.gitignore`), cloning the pre-committed starting world per host subtest instead of re-running `RecordBuilder` + `git add -A` + `git commit` twice per test method (14 redundant commits).
  2. Where a per-test commit remains needed, narrow `git add -A` to explicit paths (`.aw/records` and `.gitignore` when modified).
  3. Preserve all eight correction-turn and review-orchestrator scenarios across both hosts (`oc` and `agy`), including isolated worktree integration (`test_e03_review_orchestrator_record_missing_outcome_c_isolated`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_production_correction_turn.py` pass with 0 failures, zero removed tests, full cross-host (`oc` and `agy`) correction-turn coverage preserved, and measurable wall-clock reduction from the pre-edit baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits across the three declared test files via `aw commit 20zid-kur31 -- tests/test_oc_runipd.py tests/test_kiro_runipd.py tests/test_production_correction_turn.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows` and before-and-after `python3 -m pytest -m ""` timings, and run the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all three suites pass with 0 failures and recorded before-and-after timing deltas, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Measuring `tests/test_oc_runipd.py` after Wave 3 (`88kaq-zur69`) showed that `WorktreeIsolationTests` (4 tests, 6.28s), `FailClosedIntegrationGuardTests` (4 tests, 5.84s), `SelfFinalizeHelperTests` (1.80s), and `SpecEditReportBehavioralTests` (0.62s) were not migrated onto `tests/support.py::inproc_pinned_cli` and `start_suite_baseline` patching (only `FailClosedIntegrationGuardTests`'s subclass `TestDeferredReattemptBacklogCloseCoordinatorWorktree` had it). Profiling `AllSelectorAndFullAutoTests.test_full_auto_reviews_approves_and_executes_plan` (4.10s) showed 4 calls to `oc.run_opencode` -> `_launch_opencode_once` (2.94s) spawning `observe_opencode_policy` probes and git queries.
- Inspecting `tests/test_kiro_runipd.py` showed `_init_git_repo` runs `git add .gitignore` + `git commit` on every test, `test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane` runs 7 parametrized `RecordBuilder` + `git commit` setups (~4.0s total), and `test_kiro_runipd.py` does not yet enter `inproc_pinned_cli` or patch `start_suite_baseline`.
- Inspecting `tests/test_production_correction_turn.py` showed every host-loop test runs `RecordBuilder` + `git add -A` + `git commit` twice per test method (once for `oc`, once for `agy`) for 14 repeated fixture commits.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_oc_runipd.py` (42.66s) still leaves `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests`, `SelfFinalizeHelperTests`, and `SpecEditReportBehavioralTests` spawning cold pinned Python CLI subprocesses (`driver_begin`, `driver_finalize`) and background `start_suite_baseline` worktrees, while `AllSelectorAndFullAutoTests` and `ReviewPlanRoutingTests` spawn repeated policy-probe subprocesses against fake binaries. |
| F-02 | Medium | Low | Performance | `tests/test_kiro_runipd.py` (24.56s) runs uncached `git add` + `git commit` in `_init_git_repo` and across 7 identical parametrized terminal-failure setups, and does not yet use `inproc_pinned_cli` or `start_suite_baseline` patching on non-pinning tests. |
| F-03 | Medium | Low | Performance | `tests/test_production_correction_turn.py` (23.04s in backlog, 9.29s isolated) repeats identical `RecordBuilder` + `git add -A` + `git commit` setups twice per test method (once per host `oc`/`agy`). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Expand inproc_pinned_cli, baseline patching, and policy-probe audit in test_oc_runipd.py"] --> E4["E-04: Commit changes, run mypy and timings, and run 3 mutation probes"]
    E2["E-02: Cache git/plan templates and enable inproc_pinned_cli in test_kiro_runipd.py"] --> E4
    E3["E-03: Cache per-scenario committed starting worlds across oc/agy subtests in test_production_correction_turn.py"] --> E4
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Enter `tests/support.py::inproc_pinned_cli` and patch `runner_shared.start_suite_baseline` in `FailClosedIntegrationGuardTests`, `WorktreeIsolationTests`, `SelfFinalizeHelperTests`, and `SpecEditReportBehavioralTests` (preserving `declare_execution_role`), optimize fake-binary policy probes in `AllSelectorAndFullAutoTests` / `ReviewPlanRoutingTests` where policy probing is not under test, and leave `StallWatchdogTests` untouched.
2. **`tests/test_kiro_runipd.py` (Remediation Risk: Low):** Cache `_init_git_repo` and the 7-case terminal-failure base repo per worker on `clone_template_git_repo` (registered with `register_process_tempdir`), and enable `inproc_pinned_cli` + `start_suite_baseline` patching on non-pinning tests (excluding `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`).
3. **`tests/test_production_correction_turn.py` (Remediation Risk: Low):** Cache per-worker committed starting-world templates shared across `oc` and `agy` subtests and narrow any remaining `git add` calls.
4. **Commit, verify timings, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 3 target test files (`tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`) and zero production files.
- Under-scope: none. Covers backlog `93tuh-kah85` target files #5, #6, and #10 with post-commit mutation probes on every file.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal test setups and fixture caching only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Wave 3 plans (`30tep-pev34`, `88kaq-zur69`) establish all fixture-caching, boundary-preservation, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), preserved `StallWatchdogTests`, `WorktreeIsolationTests`, and `FailClosedIntegrationGuardTests` behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_kiro_runipd.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), preserved pinned-argv, qualification, redaction, sandbox, and two-lane E2E behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_production_correction_turn.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), preserved cross-host (`oc` and `agy`) correction-turn and isolated-worktree behaviors, and measurable speedup relative to the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/runners/oc.py::initialize_run` (`--op return-none`) against `tests/test_oc_runipd.py`, (2) `agent_workflows/runners/kiro.py::initialize_run` (`--op return-none`) against `tests/test_kiro_runipd.py`, and (3) `agent_workflows/runner_shared.py::production_set_retry_decision` (`--op return-none`) against `tests/test_production_correction_turn.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 20zid-kur31 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 20zid-kur31 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 20zid-kur31 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

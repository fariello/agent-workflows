---
id: 20zid-kur31
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/20zid-kur31.jsonl; use `aw show 20zid-kur31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize remaining runner suites test_oc_runipd, test_kiro_runipd, and test_production_correction_turn

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate remaining non-boundary pinned command-line interface (CLI) subprocess spawns, redundant `start_suite_baseline` worktrees, and per-test git-commit fixture rebuilds across three runner test suites:

1. `tests/test_oc_runipd.py` (42.66s baseline across 28 slow tests in backlog `93tuh-kah85`; 180 collected tests total), keeping all real watchdog and import-pinning assertions intact.
2. `tests/test_kiro_runipd.py` (24.56s baseline across 17 slow tests in `93tuh-kah85`; 27 collected tests total), keeping all offline Kiro qualification, redaction, pinned-argv, and sandbox assertions intact.
3. `tests/test_production_correction_turn.py` (23.04s baseline across 8 slow tests in `93tuh-kah85`; 10 collected tests total), keeping all cross-host (`oc` and `agy`) correction-turn and isolated-worktree assertions intact.

Back all three suites with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize remaining classes in `tests/test_oc_runipd.py`

- [ ] E-01 Capture the pre-edit baseline timing and expand `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline` plus fake-binary policy-probe patching across the non-pinning, non-watchdog classes in `tests/test_oc_runipd.py` that Wave 3 (`88kaq-zur69`) left unoptimized:
  1. Before editing `tests/test_oc_runipd.py`, run `python3 -m pytest -m "" tests/test_oc_runipd.py` on the unmodified base commit and record the collected count, pass count, and wall-clock duration for `V-01`.
  2. In `tests/test_oc_runipd.py::FailClosedIntegrationGuardTests.setUp`, `tests/test_oc_runipd.py::WorktreeIsolationTests.setUp`, `tests/test_oc_runipd.py::SelfFinalizeHelperTests.setUp`, and `tests/test_oc_runipd.py::SpecEditReportBehavioralTests.setUp`, preserve `tests/support.py::declare_execution_role(self)` and call the existing `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline(self)` helper (which enters `tests/support.py::inproc_pinned_cli()` and patches `agent_workflows/runner_shared.py::start_suite_baseline`, unwound via `addCleanup`). Remove the now-redundant override in subclass `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree.setUp` once inherited from `FailClosedIntegrationGuardTests.setUp`.
  3. In `tests/test_oc_runipd.py::AllSelectorAndFullAutoTests` (6.00s across 2 tests) and `tests/test_oc_runipd.py::ReviewPlanRoutingTests` (3.14s), patch `agent_workflows/runners/oc.py::observe_opencode_policy` (returning `"observed"`, matching `tests/test_suite_slot_lock.py`) in `setUp` via `addCleanup` so fake `opencode` scripts do not incur two redundant cold Python `--version` / `debug config` probe subprocesses per turn. Preserve every test that explicitly asserts policy observation or containment posture.
  4. Keep `tests/test_oc_runipd.py::StallWatchdogTests` (real operating system (OS) watchdog and 4.0s active-child sleep vs 3.0s timeout from backlog `66gug-rod26`) and any test asserting real subprocess `PYTHONPATH` or tool-identity pinning untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero removed tests (re-derived collected count after >= before), preserved `StallWatchdogTests` and worktree-isolation/merge-guard coverage, and lower wall-clock time than the pre-edit baseline on the same host.
  - Execution state: pending

### Task group 2: Optimize `tests/test_kiro_runipd.py` and `tests/test_production_correction_turn.py`

- [ ] E-02 Capture the pre-edit baseline timing and optimize fixture setup and non-pinning subprocess overhead in `tests/test_kiro_runipd.py` while keeping all real `tests/fake_kiro_cli.py` chat subprocesses, qualification checks, redaction checks, and sandbox refusals intact:
  1. Before editing `tests/test_kiro_runipd.py`, run `python3 -m pytest -m "" tests/test_kiro_runipd.py` on the unmodified base commit and record the collected count, pass count, and wall-clock duration for `V-02`.
  2. Replace per-test `git add .gitignore` + `git commit` in `tests/test_kiro_runipd.py::_init_git_repo` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (with `.gitignore` already committed, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and filtering transient git lock files `maintenance.lock`, `gc.pid`, and `auto-gc.pid` on copy).
  3. Add a per-worker cached single-plan committed repository template (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback and lock-file ignore patterns) for the 7 parametrized cases of `tests/test_kiro_runipd.py::TestKiroTerminalFailuresAndRecovery.test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane` (all 7 share the same single-plan failure fixture differing only in `stream_mode`, and none asserts on the plan filename slug), re-anchoring `plan_path` onto each cloned repository instead of repeating `RecordBuilder` + `git add` + `git commit` 7 times.
  4. Add a scoped fixture entering `tests/support.py::inproc_pinned_cli()` and patching `agent_workflows/runner_shared.py::start_suite_baseline` across tests that execute `initialize_run` or `run_queue`, explicitly excluding `tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels.test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv` (which directly spies on `runner_shared.subprocess.run` to assert pinned argv).
  5. Keep `tests/test_kiro_runipd.py::qualified_v3_registry_path` and all real `fake_kiro_cli` subprocess invocations, `KIRO_API_KEY` and GitHub Personal Access Token (PAT) redaction checks, and hardened/sandbox refusal checks intact.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_kiro_runipd.py` pass with 0 failures, zero removed tests (re-derived collected count after >= before), full offline Kiro V3 behavioral coverage preserved, and lower wall-clock time than the pre-edit baseline on the same host.
  - Execution state: pending

- [ ] E-03 Capture the pre-edit baseline timing and optimize repeated per-host repository commits in `tests/test_production_correction_turn.py`:
  1. Before editing `tests/test_production_correction_turn.py`, run `python3 -m pytest -m "" tests/test_production_correction_turn.py` on the unmodified base commit and record the collected count, pass count, and wall-clock duration for `V-03`.
  2. Add per-worker cached committed starting-world templates (built on `tests/test_production_correction_turn.py::_get_correction_turn_base_template`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and cloned with `shutil.copytree` using `_GIT_TRANSIENT_IGNORE`) keyed by each scenario's exact fixture identifiers, set name, and `.gitignore` state across the 9 two-host starting worlds shared by the `("oc", oc_runipd)` and `("agy", agy_runipd)` subtests in `tests/test_production_correction_turn.py::TestProductionCorrectionTurn` (4 open-backlog cases, 1 approved-spec case, and 4 `to-review` orchestrator + child cases with and without `.gitignore`). Clone the pre-committed starting world per host subtest instead of re-running `RecordBuilder` + `git add` + `git commit` twice per starting world (eliminating 9 of 18 redundant fixture commits).
  3. Where a per-test commit remains needed, narrow `git add -A` to explicit paths (`.aw/records` and `.gitignore` when modified).
  4. Preserve all eight correction-turn and review-orchestrator scenarios across both hosts (`oc` and `agy`), including isolated worktree integration (`tests/test_production_correction_turn.py::TestProductionCorrectionTurn.test_e03_review_orchestrator_record_missing_outcome_c_isolated`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_production_correction_turn.py` pass with 0 failures, zero removed tests (re-derived collected count after >= before), full cross-host (`oc` and `agy`) correction-turn coverage preserved, and lower wall-clock time than the pre-edit baseline on the same host.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits, verify types, timings, and the core merge gate, and run all three post-commit mutation probes:
  1. Commit the three declared test files via `aw commit 20zid-kur31 -- tests/test_oc_runipd.py tests/test_kiro_runipd.py tests/test_production_correction_turn.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  2. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (the core-tier merge gate), and post-edit `python3 -m pytest -m ""` timings on `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py` (comparing against the pre-edit baselines captured in `E-01` through `E-03`).
  3. Run all three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all three suites pass with 0 failures and recorded before-and-after timing deltas, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Measuring `tests/test_oc_runipd.py` (180 collected tests; 28 slow tests `>= 0.5s` totaling 42.66s in backlog `93tuh-kah85`) after Wave 3 (`88kaq-zur69`) showed that `WorktreeIsolationTests` (4 tests, 6.28s), `FailClosedIntegrationGuardTests` (4 tests, 5.84s), `SelfFinalizeHelperTests` (1.80s), and `SpecEditReportBehavioralTests` (0.62s) were not migrated onto the existing `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline` helper (only `FailClosedIntegrationGuardTests`'s subclass `TestDeferredReattemptBacklogCloseCoordinatorWorktree` called it). Profiling `AllSelectorAndFullAutoTests.test_full_auto_reviews_approves_and_executes_plan` (4.10s) showed 4 calls to `oc.run_opencode` -> `_launch_opencode_once` (2.94s) spawning `observe_opencode_policy` probes against fake Python binaries (no test in `tests/test_oc_runipd.py` asserts `observe_opencode_policy`).
- Inspecting `tests/test_kiro_runipd.py` (27 collected tests; 17 slow tests `>= 0.5s` totaling 24.56s in `93tuh-kah85`) showed `_init_git_repo` runs `git add .gitignore` + `git commit` on every test, `test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane` runs 7 parametrized `RecordBuilder` + `git commit` setups (about 4.0s total) without asserting on the plan filename slug, and `test_kiro_runipd.py` does not yet enter `inproc_pinned_cli` or patch `start_suite_baseline`.
- Inspecting `tests/test_production_correction_turn.py` (10 collected tests; 8 slow tests `>= 0.5s` totaling 23.04s in `93tuh-kah85`) showed 9 two-host starting worlds (`oc` and `agy`) each repeating `RecordBuilder` + `git add` + `git commit` twice (18 fixture commits total, 9 redundant).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_oc_runipd.py` (180 collected tests; 42.66s across 28 slow tests in `93tuh-kah85`) still leaves `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests`, `SelfFinalizeHelperTests`, and `SpecEditReportBehavioralTests` spawning cold pinned Python CLI subprocesses (`driver_begin`, `driver_finalize`) and background `start_suite_baseline` worktrees, while `AllSelectorAndFullAutoTests` and `ReviewPlanRoutingTests` spawn repeated `observe_opencode_policy` probe subprocesses against fake binaries. |
| F-02 | Medium | Low | Performance | `tests/test_kiro_runipd.py` (27 collected tests; 24.56s across 17 slow tests in `93tuh-kah85`) runs uncached `git add` + `git commit` in `_init_git_repo` and across 7 identical parametrized terminal-failure setups, and does not yet use `inproc_pinned_cli` or `start_suite_baseline` patching on non-pinning tests. |
| F-03 | Medium | Low | Performance | `tests/test_production_correction_turn.py` (10 collected tests; 23.04s across 8 slow tests in `93tuh-kah85`, 9.29s isolated) repeats identical `RecordBuilder` + `git add` + `git commit` setups twice across 9 two-host starting worlds (18 commits total, 9 redundant). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Reuse _enable_inproc_pinned_and_skip_baseline and patch observe_opencode_policy in test_oc_runipd.py"] --> E4["E-04: Commit changes, verify mypy, core pytest, and timings, and run 3 mutation probes"]
    E2["E-02: Cache git/plan templates and enable inproc_pinned_cli in test_kiro_runipd.py"] --> E4
    E3["E-03: Cache per-scenario committed starting worlds across oc/agy subtests in test_production_correction_turn.py"] --> E4
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Capture the pre-edit baseline, call `_enable_inproc_pinned_and_skip_baseline(self)` in `FailClosedIntegrationGuardTests`, `WorktreeIsolationTests`, `SelfFinalizeHelperTests`, and `SpecEditReportBehavioralTests` (preserving `declare_execution_role`), patch `observe_opencode_policy` in `AllSelectorAndFullAutoTests` and `ReviewPlanRoutingTests`, and leave `StallWatchdogTests` untouched.
2. **`tests/test_kiro_runipd.py` (Remediation Risk: Low):** Capture the pre-edit baseline, cache `_init_git_repo` and the 7-case terminal-failure base repo per worker on `clone_template_git_repo` (registered with `register_process_tempdir`), and enable `inproc_pinned_cli` + `start_suite_baseline` patching on non-pinning tests (excluding `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`).
3. **`tests/test_production_correction_turn.py` (Remediation Risk: Low):** Capture the pre-edit baseline, cache per-worker committed starting-world templates keyed by scenario parameters across the 9 two-host (`oc` and `agy`) loops, and narrow any remaining `git add` calls.
4. **Commit, verify timings and core gate, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after `pytest -m ""` timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 3 target test files (`tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`) and zero production files.
- Under-scope: none. Covers backlog `93tuh-kah85` target files #5, #6, and #10 with post-commit mutation probes on every file.

## Required tests / validation

- Same-host before (captured in `E-01` through `E-03` prior to edits) and after `python3 -m pytest -m ""` collected counts, pass counts, and wall-clock timings for `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`.
- Bare `python3 -m pytest` (core-tier merge gate, pasting the `N passed` summary line).
- `python3 -m mypy agent_workflows` (0 issues).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test setups and fixture caching only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Wave 3 plans (`30tep-pev34`, `88kaq-zur69`) establish all fixture-caching, boundary-preservation, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host before (from `E-01` prior to edits) and after `python3 -m pytest -m "" tests/test_oc_runipd.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), preserved `StallWatchdogTests`, `WorktreeIsolationTests`, and `FailClosedIntegrationGuardTests` behaviors, and lower wall-clock time than the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-02` prior to edits) and after `python3 -m pytest -m "" tests/test_kiro_runipd.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), preserved pinned-argv, qualification, redaction, sandbox, and two-lane E2E behaviors, and lower wall-clock time than the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host before (from `E-03` prior to edits) and after `python3 -m pytest -m "" tests/test_production_correction_turn.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), preserved cross-host (`oc` and `agy`) correction-turn and isolated-worktree behaviors, and lower wall-clock time than the pre-edit run.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (`N passed` summary line, 0 failures), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/runners/oc.py::initialize_run` (`--op return-none`) against `tests/test_oc_runipd.py`, (2) `agent_workflows/runners/kiro.py::initialize_run` (`--op return-none`) against `tests/test_kiro_runipd.py`, and (3) `agent_workflows/runner_shared.py::production_set_retry_decision` (`--op return-none`) against `tests/test_production_correction_turn.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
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

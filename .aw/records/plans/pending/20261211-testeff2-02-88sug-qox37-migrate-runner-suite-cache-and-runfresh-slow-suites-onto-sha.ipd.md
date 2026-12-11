---
id: 88sug-qox37
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/88sug-qox37.jsonl; use `aw show 88sug-qox37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate runner, suite cache, and runfresh slow suites onto shared helpers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate eligible command-line interface (CLI) subprocess startups and repeated git-repository setup spawns across `tests/test_oc_runipd.py` (91.61s), `tests/test_suite_cache.py` (45.89s), and `tests/test_runfresh_end_to_end.py` (52.39s) by migrating them onto `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` while preserving process-boundary tests and proving unchanged defect detection via `tools/mutation_probe.py`. This Implementation Plan Document (IPD) is Order 02 of Set `testeff2` (orchestrated by `91juq-daf71`) graduating open backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate `tests/test_oc_runipd.py`

- [ ] E-01 Migrate non-process-boundary `_DRIVER_CMD` and `sys.executable -m agent_workflows` subprocess calls in `tests/test_oc_runipd.py` onto `tests/support.py::run_cli_inproc`, covering the `--prepare-only`, review-alias, action-legality, launch-profile, verifier-freeze, and fake-agent start test classes detailed in Proposed changes item 1. Keep `StallWatchdogTests` and `ChildTerminationTests` as real OS subprocesses because they test process signals and child-process reaping.
  - Depends on: none
  - Expected outcome: Eligible driver CLI invocations in `tests/test_oc_runipd.py` run in-process via `tests/support.py::run_cli_inproc` with identical assertions, while OS signal and reaping tests remain subprocess-backed.
  - Execution state: pending

- [ ] E-02 Reduce redundant git-commit setup spawns in `tests/test_oc_runipd.py` where fixtures call `tests/support.py::clone_template_git_repo(..., with_commit=False)` and immediately perform two separate `git add` plus `git commit` pairs (first `.gitignore` and `README`, then plans). Collapse eligible base setups onto a per-worker cached committed base repository built on `tests/support.py::clone_template_git_repo` or a single combined setup commit, preserving every test's repository state and assertions.
  - Depends on: E-01
  - Expected outcome: `tests/test_oc_runipd.py` passes all 175 tests with fewer git subprocesses, zero host `.git/config` mutations, and a measurable net wall-time reduction.
  - Execution state: pending

### Task group 2: Migrate `tests/test_suite_cache.py` and `tests/test_runfresh_end_to_end.py`

- [ ] E-03 In `tests/test_suite_cache.py`, migrate `_run_aw_suite` onto `tests/support.py::run_cli_inproc` (keeping at most one explicit subprocess smoke check if needed for CLI entry-point parity), and migrate `_init_fixture_repo` from `tests/repo_template.py::copy_template_repo` plus per-test `git add` and `git commit` onto a per-worker cached committed base fixture built on `tests/support.py::clone_template_git_repo`. For cache-miss fixture runs that do not assert xdist slot-scaling math (where `_fixture_env` already documents that slot-math tests pass explicit `env` dicts), pass single-worker or lightweight pytest execution settings so 1-test dummy fixtures avoid multi-worker xdist startup overhead on every miss while keeping real pytest execution and cache storage intact.
  - Depends on: none
  - Expected outcome: `tests/test_suite_cache.py` passes all 20 tests with identical cache-key, cache-hit, cache-miss, and failure-handling assertions and a measurable net wall-time reduction.
  - Execution state: pending

- [ ] E-04 In `tests/test_runfresh_end_to_end.py`, migrate `_get_runfresh_base_template` from raw `subprocess.run(["git", "init", ...])` and three raw `git config` calls onto `tests/support.py::clone_template_git_repo(tpl, with_commit=False, branch="main")` (gaining `clean_git_env()`, `--local`, and `rev-parse --absolute-git-dir` guards). Preserve the subprocess calls in `test_e01_pre_run_linter_drift`, `test_e02_oc_restart_enabled`, `test_e02_oc_restart_disabled`, `test_e02_agy_restart_enabled`, `test_e02_agy_restart_disabled`, and `test_e05_nested_call_pin_reestablished_after_exec`, because those tests mutate a fixture copy of `agent_workflows/` on `PYTHONPATH` or exercise real `os.execv` process re-execution, which cannot run in-process inside pytest.
  - Depends on: none
  - Expected outcome: `tests/test_runfresh_end_to_end.py` has zero raw `git init` or `git config` calls, passes all 6 tests with identical restart and re-pinning assertions, and leaves host `.git/config` untouched.
  - Execution state: pending

### Task group 3: Defect-detection verification

- [ ] E-05 Run `tools/mutation_probe.py` against one representative production function for each migrated file: `agent_workflows/runners/oc.py::initialize_run` (or `agent_workflows/runner_shared.py::reconcile_disposition`) tested by `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` tested by `tests/test_suite_cache.py`, and `agent_workflows/runner_shared.py::restart_decision` tested by `tests/test_runfresh_end_to_end.py`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: All three `tools/mutation_probe.py` runs report `verdict: "killed"`, proving zero regression in defect detection after migration.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` are already exported and verified in Set `testeff` Order 02 (`49sem-geh94`).
- `tests/test_oc_runipd.py` already migrated its raw `git init` sites to `tests/support.py::clone_template_git_repo` in `49sem-geh94`, but still spawns 22 Python CLI/driver subprocesses (`_DRIVER_CMD` and `sys.executable -m agent_workflows`) and 94 git subprocesses across 175 tests (25 allowlisted in `tests/slow_allowlist.txt`).
- `tests/test_suite_cache.py` runs `_run_aw_suite` as a Python subprocess on every cache miss, cache hit, `--explain`, and `--no-cache` call, uses `copy_template_repo` plus `git add`/`git commit` on every test, and runs nested 2-worker xdist pytest on 1-test dummy repositories (`_fixture_env` sets `AW_SUITE_SLOTS=12`).
- `tests/test_runfresh_end_to_end.py` still runs raw `git init` plus 3 `git config` commands inside `_get_runfresh_base_template`, while its 6 tests (`_drive_host_run`, `test_e01_pre_run_linter_drift`, `test_e05_nested_call_pin_reestablished_after_exec`) require real subprocess boundaries for `os.execv` restart and mutated-`PYTHONPATH` import isolation.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low-Medium | Performance / Software Engineer | `tests/test_oc_runipd.py` is the #2 slowest file in `make test-all` (91.61s across 51 tests >= 0.5s) due to 18+ eligible non-process-boundary `_DRIVER_CMD` / `agent_workflows` CLI subprocesses and repeated two-stage base git commits. |
| F-02 | High | Low-Medium | Performance / Software Engineer | `tests/test_suite_cache.py` is the #4 slowest file in `make test-all` (45.89s across 11 tests >= 0.5s) because `_run_aw_suite` spawns a Python CLI subprocess per call, `_init_fixture_repo` commits from scratch per test, and 1-test dummy cache-miss runs pay multi-worker xdist startup overhead. |
| F-03 | Low | Low | Performance / QA | `tests/test_runfresh_end_to_end.py` is the #3 slowest file (52.39s across 6 tests); its `_get_runfresh_base_template` uses raw `git init` and `git config` instead of `tests/support.py::clone_template_git_repo`, while its driver and linter subprocesses are genuine `os.execv` and mutated-`PYTHONPATH` process-boundary checks that must remain subprocesses. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate eligible CLI subprocesses in tests/test_oc_runipd.py"] --> E2["E-02: Cache base git setup in tests/test_oc_runipd.py"]
    E3["E-03: Migrate _run_aw_suite and _init_fixture_repo in tests/test_suite_cache.py"] --> E5["E-05: Run tools/mutation_probe.py across all 3 suites"]
    E4["E-04: Migrate _get_runfresh_base_template in tests/test_runfresh_end_to_end.py"] --> E5
    E2 --> E5
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low-Medium):** Replace eligible `_DRIVER_CMD` and `sys.executable -m agent_workflows` CLI calls (`SelectorResolutionTests.test_default_start_command_invocation`, `HostReviewAliasExpansionTests.test_alias_freezes_the_same_run_state_as_the_canonical_invocation`, `ActionLegalityTests._refusal_run`, `EmptyReviewSweepExitsZeroTests.test_end_to_end_empty_sweep_cli`, `LaunchProfileResolutionTests.test_unknown_wrong_runner_and_malformed_all_fail`, `LaunchProfileDurableStateTests._start`, `LaunchProfileFrozenTurnArgvTests`, `VerifierLaunchFreezeTests`, `DriverTests.test_atomic_state_and_set_session_continuity`, `ReviewPlanRoutingTests.test_to_review_plans_invoke_plan_review_and_share_session`, and `AllSelectorAndFullAutoTests`) with `tests/support.py::run_cli_inproc` (retaining `StallWatchdogTests` and `ChildTerminationTests` as subprocesses). Reduce redundant initial `.gitignore` + `README` git commits via a per-worker cached base repository built on `tests/support.py::clone_template_git_repo` or combined single-commit setup.
2. **`tests/test_suite_cache.py` (Remediation Risk: Low-Medium):** Replace `_run_aw_suite` subprocess spawns with `tests/support.py::run_cli_inproc`, build `_init_fixture_repo` on a worker-cached committed base fixture cloned from `tests/support.py::clone_template_git_repo`, and avoid unnecessary multi-worker xdist overhead on 1-test dummy cache-miss runs where slot/worker math is not under test.
3. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Replace raw `git init` and `git config` in `_get_runfresh_base_template` with `tests/support.py::clone_template_git_repo(tpl, with_commit=False, branch="main")` while preserving the genuine `os.execv` and mutated-`PYTHONPATH` process-boundary subprocesses.
4. **Mutation proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` against one production function per file (`oc.py::initialize_run`, `suite_cache.py::suite_key`, `runner_shared.py::restart_decision`) and confirm `verdict: "killed"`.

## Deferred / out of scope (with reason)

- Migrating the remaining 7 top-10 slow test files from backlog `82tac-foz42`: owned by sibling plans `92naf-nop94` (Order 01), `15but-vix35` (Order 03), and `57nig-ven20` (Order 04).
  - Carrier: 92naf-nop94
- Eliminating `os.execv` subprocesses in `tests/test_runfresh_end_to_end.py`: impossible in-process because `os.execv` replaces the running interpreter process and `test_e01_pre_run_linter_drift` verifies fresh Python import of a mutated fixture package.
  - Carrier-Declined: genuine process-boundary tests that must run as subprocesses to preserve defect detection.
- Pruning `tests/slow_allowlist.txt` and whole-Set `make test-all` timing verification: owned by Order 04 (`57nig-ven20`).
  - Carrier: 57nig-ven20

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 3 test files (`tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_runfresh_end_to_end.py`) with zero overlap against sibling Orders 01 and 03.
- Under-scope: none. Covers every eligible subprocess CLI and git-init migration in all three files plus per-file mutation-probe verification.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_oc_runipd.py`, `python3 -m pytest -m "" tests/test_suite_cache.py`, and `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py`.
- Three `tools/mutation_probe.py` JSON runs (one per migrated test file) confirming `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: test-file migrations only; no production behavior, CLI contracts, or user-facing documentation change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`) establish the shared helpers and mutation-probe requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_oc_runipd.py -k "SelectorResolutionTests or HostReviewAliasExpansionTests or ActionLegalityTests or EmptyReviewSweepExitsZeroTests or LaunchProfile or VerifierLaunchFreezeTests or StallWatchdogTests or ChildTerminationTests"` output showing 0 failures, plus counts confirming eligible `_DRIVER_CMD` / `agent_workflows` CLI subprocess calls moved to `run_cli_inproc` while `StallWatchdogTests` and `ChildTerminationTests` remain subprocess-backed.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts and wall-clock timings showing all 175 tests pass with 0 failures and net wall-time reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_suite_cache.py` pass counts and wall-clock timings showing all 20 tests pass with 0 failures and net wall-time reduction, confirming `_run_aw_suite` uses `run_cli_inproc` and `_init_fixture_repo` clones a worker-cached template built on `clone_template_git_repo`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py` output showing all 6 tests pass with 0 failures, plus confirmation that zero raw `git init` or `git config` subprocess calls remain in `tests/test_runfresh_end_to_end.py` and host `.git/config` is untouched.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" <test_file>` JSON outputs for all three targets (`agent_workflows/runners/oc.py::initialize_run` against `tests/test_oc_runipd.py`, `agent_workflows/suite_cache.py::suite_key` against `tests/test_suite_cache.py`, and `agent_workflows/runner_shared.py::restart_decision` against `tests/test_runfresh_end_to_end.py`) showing `"verdict": "killed"`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88sug-qox37 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 88sug-qox37 -- <paths>`, and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88sug-qox37 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

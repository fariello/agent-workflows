---
id: 80zub-qub21
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80zub-qub21.jsonl; use `aw show 80zub-qub21`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_oc_runipd policy/inproc/watchdog fixtures, sync reviews help assertion, and share base template in test_ctrlc_prompt_injection

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate remaining non-timer fixture overhead across `tests/test_oc_runipd.py` (27.37s across 25 slow tests in backlog `24hat-yih93`; 28.70s isolated) and `tests/test_ctrlc_prompt_injection.py` (26.62s across 7 slow tests in backlog `24hat-yih93`; 27.29s isolated), while restoring 0 failures on `tests/test_oc_runipd.py` and strictly preserving every watchdog, sandbox, subprocess-pinning, and slow-start sensitivity invariant:

1. In `tests/test_oc_runipd.py`: wire `_skip_opencode_policy_probe(self)` into non-policy test classes that still spawn redundant `fake_opencode --version` and `debug config` subprocesses (`DriverTests`, `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, and `VerifierLaunchFreezeTests`), wire `_enable_inproc_pinned_and_skip_baseline(self)` into `SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, and `VerifierLaunchFreezeTests`, pass `--no-validate` and `--quiet` on the two real-subprocess `StallWatchdogTests` invocations while preserving `--stall-timeout 0.3`, `--stall-timeout 3.0`, and `8 * 0.5s = 4.0s` timers verbatim, and update the stale `"IPDs only"` assertion in `ReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_help` to match commit `c2355928e` (specification `76hik-sih74` 2.4a: `reviews` sweeps both IPDs and specs with `--type ipd` / `--type spec` narrowing).
2. In `tests/test_ctrlc_prompt_injection.py`: pass `copy_function=shutil.copy` when cloning per-`id6` templates in `_init_temp_repo` (continuing to reuse `tests/support.py::clone_template_git_repo` inside `_get_temp_repo_template`) and share one worker-cached fake-host executable script per host name (`fake_oc` / `fake_agy`) across tests instead of rewriting `_FAKE_HOST_SCRIPT` on every test, while strictly preserving the intentional, irreducible 11s turn-1 slow-start sensitivity floor (`FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` across `[oc]` and `[agy]`, ~23.8s combined).

Back both test files with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_oc_runipd.py` fixtures and sync stale reviews help assertion

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_oc_runipd.py`, optimize non-policy and non-sandbox fixtures, and update the stale `reviews` help assertion:
  1. Before editing `tests/test_oc_runipd.py`, run `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` on the unmodified base commit and record the pass/failure summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-01`.
  2. Call `tests/test_oc_runipd.py::_skip_opencode_policy_probe(self)` in `setUp` of `DriverTests`, `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests` (inherited by `TestDeferredReattemptBacklogCloseCoordinatorWorktree`), `SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, and `VerifierLaunchFreezeTests` (none of which assert policy observation), eliminating redundant `fake_opencode --version` and `debug config` spawns on every turn.
  3. Call `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline(self)` (which already invokes `_cache_host_capabilities(self)`) in `setUp` of `SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, and `VerifierLaunchFreezeTests` so their `run_cli_inproc` invocations use `tests/support.py::inproc_pinned_cli` without altering `--prepare-only` `stdout` assertions. Explicitly keep every policy-observation, hardened-sandbox, and subprocess-pinning test class untouched.
  4. In `tests/test_oc_runipd.py::StallWatchdogTests.test_stall_watchdog_terminates_silent_child_and_marks_interrupted` and `tests/test_oc_runipd.py::StallWatchdogTests.test_stall_watchdog_does_not_trip_on_active_child`, add `"--no-validate"` and `"--quiet"` to the `*_DRIVER_CMD` subprocess `start` command (`Run ID:` is still printed unconditionally to `stdout`, and `--no-verify` is an alias for `--no-validate`) while keeping real subprocess execution and all timer constants (`--stall-timeout 0.3`, `--stall-timeout 3.0`, and `8 * 0.5s = 4.0s`) completely unchanged.
  5. In `tests/test_oc_runipd.py::ReviewsSelectorDocumentedTests.test_reviews_selector_documented_in_help`, replace the stale pre-`c2355928e` assertion `self.assertIn("IPDs only", blob)` with assertions matching the shipped `agent_workflows/runners/oc.py` help text from commit `c2355928e` (specification `76hik-sih74` 2.4a): assert `"Every reviewable IPD and spec"` and `"--type ipd"` and `"--type spec"` are present in `blob`, preserving every other assertion in the test.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures (including `ReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_help`), zero deleted tests or assertions, preserved watchdog, sandbox, and pinning boundaries, and measurably lower wall-clock time and `>= 0.5s` call-duration sum than the `E-01` baseline.
  - Execution state: pending

### Task group 2: Share fake-host templates and fast copy in `tests/test_ctrlc_prompt_injection.py`

- [ ] E-02 Capture pre-edit baseline timings for `tests/test_ctrlc_prompt_injection.py`, then optimize template cloning and fake-host script reuse while preserving the 11s slow-start sensitivity floor verbatim:
  1. Before editing `tests/test_ctrlc_prompt_injection.py`, run `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum (separating the irreducible ~23.8s slow-start pair from non-timer tests) for `V-02`.
  2. In `tests/test_ctrlc_prompt_injection.py::_init_temp_repo`, pass `copy_function=shutil.copy` to `shutil.copytree` when cloning per-`id6` committed templates (continuing to reuse `tests/support.py::clone_template_git_repo` and `tests/support.py::register_process_tempdir` inside `tests/test_ctrlc_prompt_injection.py::_get_temp_repo_template` without duplicating the shared base-repo cache). In `tests/test_ctrlc_prompt_injection.py::_write_fake_host`, cache one worker-scoped fake-host executable per host name (`fake_oc` / `fake_agy`) created via `tests/support.py::make_fake_executable` inside a directory registered via `tests/support.py::register_process_tempdir` (with a `reset` callback clearing the cache) instead of rewriting and `chmod`-ing `_FAKE_HOST_SCRIPT` on every test invocation.
  3. Strictly preserve `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0` in `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` on both `[oc]` and `[agy]` (never shorten the 11s turn-1 sensitivity floor below 10.0s), and keep all Portable Operating System Interface (POSIX) `SIGINT` and wind-down assertions intact (zero deleted tests).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ctrlc_prompt_injection.py` pass with 0 failures, zero deleted tests or assertions, intact 11s turn-1 slow-start floor (~23.8s irreducible across `[oc]` and `[agy]`), and reduced setup overhead across the non-timer tests.
  - Execution state: pending

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-03 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, same-host post-edit `python3 -m pytest -m "" --durations=0` timings on both `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green `E-01` and `E-02` edits across the two declared test files via `aw commit 80zub-qub21 -- tests/test_oc_runipd.py tests/test_ctrlc_prompt_injection.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and both target suites pass with 0 failures and measured wall-clock and `>= 0.5s` call-duration reductions, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_oc_runipd.py` at 28.70s across 26 tests `>= 0.5s` (27.37s across 25 tests in backlog `24hat-yih93`), dominated by `StallWatchdogTests` (8.36s across 2 tests), `TestDeferredReattemptBacklogCloseCoordinatorWorktree` (7.03s across 9 tests), `AllSelectorAndFullAutoTests` (2.84s), `FailClosedIntegrationGuardTests` (2.83s), `WorktreeIsolationTests` (2.43s), `ReviewPlanRoutingTests` (1.71s), `SelectorErrorTests` (1.11s), `DriverTests` (1.08s), `LaunchProfileFrozenTurnArgvTests` (0.70s), and `VerifierLaunchFreezeTests` (0.61s).
- Static class inspection of `tests/test_oc_runipd.py` confirmed that `DriverTests`, `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, and `VerifierLaunchFreezeTests` omit `_skip_opencode_policy_probe(self)`, and the last three also omit `_enable_inproc_pinned_and_skip_baseline(self)` (calling only `_cache_host_capabilities(self)`).
- Commit `c2355928e` (`feat(runner): sweep both to-review IPDs and specs on bare aw <host> review (amend 76hik-sih74 2.4a)`) updated `agent_workflows/runners/oc.py` help text from `"Selects IPDs only"` to `"Every reviewable IPD and spec ... Pass --type ipd or --type spec to narrow to one type"`, leaving `ReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_help` failing on current HEAD. Fixing that stale assertion is necessary to achieve 0 failures on `make test-all` and `baseline_failing: 0` on `tools/mutation_probe.py`.
- Profiling on current HEAD measured `tests/test_ctrlc_prompt_injection.py` at 27.29s across 7 tests `>= 0.5s` (26.62s in backlog `24hat-yih93`), of which 23.80s (87.2%) is the intentional, irreducible 11s turn-1 slow-start floor across `test_consecutive_injections_survive_slow_host_start_both_hosts[oc]` (12.19s) and `[agy]` (11.61s) from executed `62qez-yen27` F-04 and `26pew-vop38`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | Seven non-policy classes in `tests/test_oc_runipd.py` (including 9 slow tests in `TestDeferredReattemptBacklogCloseCoordinatorWorktree`) do not call `_skip_opencode_policy_probe(self)`, and three `--prepare-only` classes omit `_enable_inproc_pinned_and_skip_baseline(self)`; `StallWatchdogTests` runs real subprocesses without `--no-validate` and `--quiet`. |
| F-02 | High | Low | QA | `tests/test_oc_runipd.py::ReviewsSelectorDocumentedTests.test_reviews_selector_documented_in_help` fails on current HEAD because commit `c2355928e` updated `oc.py`'s `reviews` help text to cover both IPDs and specs. |
| F-03 | Low | Low | Performance | `tests/test_ctrlc_prompt_injection.py` clones per-`id6` git repo templates with `shutil.copy2` and rewrites `_FAKE_HOST_SCRIPT` on every test, while 87.2% (~23.8s) of its runtime is the irreducible 11s turn-1 slow-start sensitivity floor that must remain unchanged. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    T["tests/test_oc_runipd.py test class"] --> B{"Tests policy, sandbox, or subprocess pinning?"}
    B -- "Yes" --> KEEP["Keep real probes and subprocesses untouched"]
    B -- "No" --> WD{"StallWatchdogTests?"}
    WD -- "Yes" --> WDF["Keep real subprocess and 0.3s/3.0s/4.0s timers; add --no-validate and --quiet"]
    WD -- "No" --> OPT["Apply _skip_opencode_policy_probe and _enable_inproc_pinned_and_skip_baseline"]
    OPT --> SYNC["Sync ReviewsSelectorDocumentedTests help text with c2355928e"]
    WDF --> SYNC
    SYNC --> PROBE["Verify mypy and tests, commit, and run 2 post-commit mutation probes"]
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Wire `_skip_opencode_policy_probe(self)` and `_enable_inproc_pinned_and_skip_baseline(self)` across the identified non-policy/non-sandbox classes (`SelectorResolutionTests`, `LaunchProfileFrozenTurnArgvTests`, `VerifierLaunchFreezeTests`, plus `_skip_opencode_policy_probe` in `DriverTests`, `WorktreeIsolationTests`, and `FailClosedIntegrationGuardTests`), add `--no-validate` and `--quiet` to `StallWatchdogTests` without touching any watchdog timer, and update `ReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_help` to match `c2355928e`.
2. **`tests/test_ctrlc_prompt_injection.py` (Remediation Risk: Low):** Clone per-`id6` templates with `copy_function=shutil.copy` in `_init_temp_repo` (reusing `tests/support.py::clone_template_git_repo`) and cache fake-host executable scripts once per worker via `tests/support.py::make_fake_executable` and `tests/support.py::register_process_tempdir`, preserving the 11s turn-1 sensitivity floor and all POSIX `SIGINT` tests verbatim.
3. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit both test files via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py` and zero production files.
- Under-scope: none. Covers backlog `24hat-yih93` target files #3 (`tests/test_oc_runipd.py`) and #4 (`tests/test_ctrlc_prompt_injection.py`) honestly without weakening any irreducible timer or sensitivity floor, and restores 0 failures on `tests/test_oc_runipd.py`.

## Required tests / validation

- Same-host pre-edit (`E-01` and `E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`, plus `git diff` confirming zero deleted tests or assertions, preserved watchdog and 11s sensitivity constants, and zero code-pinning checks.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes test fixtures and syncs one stale test assertion in `tests/test_oc_runipd.py` to already-shipped specification `76hik-sih74` 2.4a (commit `c2355928e`); no production code, specifications, or user documentation change.

## Open questions

No open questions. Backlog `24hat-yih93`, commit `c2355928e`, executed `62qez-yen27`, and executed Wave 5 plans `90quv-qem55` and `26pew-vop38` establish all boundaries and requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_oc_runipd.py` outputs confirming 0 failures (including `ReviewsSelectorDocumentedTests::test_reviews_selector_documented_in_help`) and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_oc_runipd.py` confirming zero deleted tests or assertions, untouched sandbox/policy/pinning tests, preserved `StallWatchdogTests` timer constants (`0.3`, `3.0`, `8 * 0.5`), and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_ctrlc_prompt_injection.py` outputs confirming 0 failures and reduced non-timer setup durations, plus `git diff tests/test_ctrlc_prompt_injection.py` confirming zero deleted tests or assertions, preserved `FAKE_START_DELAY="11"`, `FAKE_START_DELAY_MAX_INV="1"`, and `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0`, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/runners/oc.py::run_queue --op raise --format json -- -n auto -m "" tests/test_oc_runipd.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_stop.py::handle_interactive_interrupt --op return-none --format json -- -n auto -m "" tests/test_ctrlc_prompt_injection.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 80zub-qub21 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 80zub-qub21 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 80zub-qub21 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

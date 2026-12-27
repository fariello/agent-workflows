---
id: 90quv-qem55
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/90quv-qem55.jsonl; use `aw show 90quv-qem55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_oc_runipd, test_ipdrunner_runagy_shim, and test_codex_runipd runner fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured runner-fixture bottlenecks across `tests/test_oc_runipd.py` (28.85s in backlog `36vip-buv51`, 29.27s isolated), `tests/test_ipdrunner_runagy_shim.py` (29.06s in backlog, 12.61s isolated), and `tests/test_codex_runipd.py` (26.59s in backlog, 8.20s isolated):

1. Live interactive statusline ticker threads (`agent_workflows/render_stream.py::_ACTIVE_STATUSLINE`) in `tests/test_oc_runipd.py` and `tests/test_ipdrunner_runagy_shim.py` causing `tests/support.py::inproc_pinned_cli` to fall back to cold Python subprocesses for `aw ipd begin` and `aw ipd finalize` (~1.0s to 1.1s per test).
2. Repeated real operating system (OS) Landlock and network-namespace sandbox probe subprocesses (`agent_workflows/runner_shared.py::ensure_frozen_host_capabilities`) inside non-sandbox runner tests (~0.13s per run).
3. Uncached per-test git commits, unskipped suite validation on non-validation subprocess tests (`tests/test_ipdrunner_runagy_shim.py`), and redundant default retry loops (`--retry-budget 2`, running 3 attempts per fault mode across 5 parametrized cases) plus missing `inproc_pinned_cli` and `start_suite_baseline` patching in `tests/test_codex_runipd.py`.

Preserve every real watchdog, subprocess pinning, hardened-profile sandbox, and isolated-worktree boundary test intact, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Eliminate statusline `inproc_pinned_cli` bypass and redundant sandbox probes in `tests/test_oc_runipd.py`

- [ ] E-01 Capture the pre-edit baseline timing for `tests/test_oc_runipd.py`, then stop active statusline ticker threads from bypassing `tests/support.py::inproc_pinned_cli` and skip repeated OS sandbox capability probes in non-sandbox test classes:
  1. Before editing `tests/test_oc_runipd.py`, run `python3 -m pytest -m "" tests/test_oc_runipd.py` on the unmodified base commit and record collected count, pass count, and wall-clock duration for `V-01`.
  2. In `tests/test_oc_runipd.py::FailClosedIntegrationGuardTests`, `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree`, and `tests/test_oc_runipd.py::WorktreeIsolationTests` (none of which assert live statusline ticker rendering), set `"output_mode": "quiet"` on constructed `state["options"]` (or pass `--quiet` when invoking `start` / `initialize_run`) so `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE` does not spawn a live ticker thread that forces `tests/support.py::inproc_pinned_cli` to fall back to cold Python `aw ipd begin` and `aw ipd finalize` subprocesses.
  3. In `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline` (or a dedicated sibling helper called from `FailClosedIntegrationGuardTests`, `WorktreeIsolationTests`, `ReviewPlanRoutingTests`, and `AllSelectorAndFullAutoTests`, explicitly excluding any test class asserting hardened/sandbox capability probing), patch `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` to return a lightweight `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities()` snapshot (unwound via `addCleanup`) so fake-binary tests do not spawn `aw-ll-probe` and `aw-deny-tcp-probe` subprocesses on every test.
  4. Keep `tests/test_oc_runipd.py::StallWatchdogTests`, all real sandbox/hardened-profile tests, and all real subprocess `PYTHONPATH` / import-pinning tests untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_oc_runipd.py` pass with 0 failures, zero deleted tests (collected count after >= before), `inproc_pinned_cli` actually intercepts `ipd begin` and `ipd finalize` across `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, and `WorktreeIsolationTests`, and wall-clock time drops measurably from the `E-01` baseline.
  - Execution state: pending

### Task group 2: Optimize `tests/test_ipdrunner_runagy_shim.py` and `tests/test_codex_runipd.py`

- [ ] E-02 Capture the pre-edit baseline timing for `tests/test_ipdrunner_runagy_shim.py`, then trim unnecessary validation and probe spawns while keeping real-subprocess shim coverage intact:
  1. Before editing `tests/test_ipdrunner_runagy_shim.py`, run `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` on the unmodified base commit and record collected count, pass count, and wall-clock duration for `V-02`.
  2. In `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests._run_driver_inproc`, pass `--quiet` when not already specified in `argv` (so `render_stream._ACTIVE_STATUSLINE` does not block `tests/support.py::inproc_pinned_cli` on `driver_begin` / `driver_finalize`) and patch `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` to return `HostSandboxCapabilities()` (avoiding repeated `aw-ll-probe` and `aw-deny-tcp-probe` subprocesses).
  3. In `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_default_start_subcommand_inference` (which invokes `tools/ipdrunner/runagy.py` as a real subprocess without `"start"` and asserts `returncode == 0` and `"Run ID:" in result.stdout`) and `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_stall_timeout_and_resume_recovery` (which invokes `runagy.py start` and `runagy.py resume` as real subprocesses and asserts stall -> `failed-safely` and recovery -> `executed` with `len(attempts) == 2` and `attempts[1]["recovery"] is True`), pass `--no-validate` (and `--no-verify` on `test_default_start_subcommand_inference` where turn-2 verification is not asserted, keeping turn-2 verification covered by `test_runagy_two_turn_execution_with_clean_verification` and `test_verification_blocked_sets_status_fail_verify`) so real subprocess tests do not spawn a full nested `pytest` validation run and background baseline worktree. Keep both tests executing real `runagy.py` subprocesses and keep `0.3`s stall-timeout testing untouched.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_ipdrunner_runagy_shim.py` pass with 0 failures, zero deleted tests, preserved real-subprocess subcommand inference and stall-recovery checks, and lower wall-clock time than the `E-02` baseline.
  - Execution state: pending

- [ ] E-03 Capture the pre-edit baseline timing for `tests/test_codex_runipd.py`, then cache repository fixtures, enable `inproc_pinned_cli` on non-pinning tests, and remove redundant retry loops on fault-mode tests:
  1. Before editing `tests/test_codex_runipd.py`, run `python3 -m pytest -m "" tests/test_codex_runipd.py` on the unmodified base commit and record collected count, pass count, and wall-clock duration for `V-03`.
  2. Replace per-test `git add .gitignore` + `git commit` in `tests/test_codex_runipd.py::_init_git_repo` with a worker-cached committed base repository template built on `tests/support.py::clone_template_git_repo` (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, filtering `maintenance.lock`, `gc.pid`, and `auto-gc.pid` on `shutil.copytree`).
  3. Add a worker-cached single-plan committed repository template (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback) for the 5 parametrized cases of `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding.test_fail_closed_refuses_finalization_across_fault_modes` (all 5 share the same `cdx302` plan structure and do not assert on the plan filename slug), and pass `"--retry-budget", "0", "--quiet"` in `extra_flags` so each fault mode proves fail-closed refusal in 1 attempt instead of 3 redundant attempts while `test_stall_timeout_preserves_thread_id_and_recovers_on_retry` preserves retry-budget recovery coverage (`--retry-budget 1`).
  4. Add a scoped fixture entering `tests/support.py::inproc_pinned_cli()`, patching `agent_workflows/runner_shared.py::start_suite_baseline`, and patching `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` across `TestCodexTwoLaneEndToEndQueueAndPromptParity` and `TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding`, plus `"--quiet"` in `test_two_lane_offline_fake_codex_queue_executes_verifies_and_integrates`. Explicitly exclude `test_driver_begin_and_driver_finalize_use_pinned_module_argv` (which spies on `runner_shared.subprocess.run`) and `test_hardened_execution_profile_refusals_and_enforcement` (which tests hardened sandbox capabilities directly).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_codex_runipd.py` pass with 0 failures, zero deleted tests (collected count after >= before), preserved two-lane isolated worktree, redaction, hardened-profile, and stall-recovery coverage, and measurably lower wall-clock time than the `E-03` baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits across the three declared test files via `aw commit 90quv-qem55 -- tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py tests/test_codex_runipd.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), post-edit `python3 -m pytest -m ""` timings on all three files, and the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all three suites pass with 0 failures and measured before-and-after timing reductions, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Subprocess tracing on `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree.test_case4_race_rebuilds_on_new_tip_and_preserves_peer_commit` (2.70s) revealed that `agent_workflows/render_stream.py::_ACTIVE_STATUSLINE._thread.is_alive()` was `True`, causing `tests/support.py::inproc_pinned_cli`'s safety guard to bypass in-process dispatch and spawn cold Python subprocesses for `ipd finalize` (0.608s) and `ipd begin` (0.404s) plus `aw-deny-tcp-probe` (0.067s) and `aw-ll-probe` (0.059s).
- Subprocess tracing on `tests/test_ipdrunner_runagy_shim.py` showed `test_stall_timeout_and_resume_recovery` (4.82s: `start` 2.05s + `resume` 2.59s) and `test_default_start_subcommand_inference` (2.91s) run `tools/ipdrunner/runagy.py` without `--no-validate`, while `_run_driver_inproc` (1.48s) still spawned `python3 -P -c` (0.100s) and `aw-deny-tcp-probe` / `aw-ll-probe` (0.121s).
- `cProfile` on `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding.test_fail_closed_refuses_finalization_across_fault_modes[turn_failed-turn_failed]` (1.93s) showed 3 full `execute_item` attempts (default `--retry-budget 2`), an active statusline ticker, uncached `_init_git_repo` + `_add_approved_plan` commits, and 240 `subprocess.run` calls without `inproc_pinned_cli` or `start_suite_baseline` patching.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | In `tests/test_oc_runipd.py` (28.85s backlog / 29.27s isolated), live statusline ticker threads defeat `tests/support.py::inproc_pinned_cli` across `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, and `WorktreeIsolationTests` (~1.0s to 1.1s per test), and repeated `ensure_frozen_host_capabilities` probes spawn two cold Python processes per test. |
| F-02 | High | Low | Performance | In `tests/test_ipdrunner_runagy_shim.py` (29.06s backlog / 12.61s isolated), `test_stall_timeout_and_resume_recovery` and `test_default_start_subcommand_inference` run full nested validation without `--no-validate`, and `_run_driver_inproc` incurs sandbox probes and active-statusline bypasses. |
| F-03 | High | Low | Performance | In `tests/test_codex_runipd.py` (26.59s backlog / 8.20s isolated), `test_fail_closed_refuses_finalization_across_fault_modes` runs 3 attempts per fault mode (15 total) on uncached git repos without `inproc_pinned_cli`, `start_suite_baseline` patching, or `--quiet`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Enable quiet output_mode and patch sandbox probes in non-sandbox test_oc_runipd.py classes"] --> E4["E-04: Commit changes, verify mypy, timings, core pytest, and 3 mutation probes"]
    E2["E-02: Pass --no-validate on non-validation subprocess tests and quiet/probe patch in test_ipdrunner_runagy_shim.py"] --> E4
    E3["E-03: Cache git/plan templates, set --retry-budget 0 --quiet on fault matrix, and enable inproc_pinned_cli in test_codex_runipd.py"] --> E4
```

1. **`tests/test_oc_runipd.py` (Remediation Risk: Low):** Set `"output_mode": "quiet"` in non-statusline integration classes so `inproc_pinned_cli` intercepts `ipd begin` and `ipd finalize`, and patch `ensure_frozen_host_capabilities` in non-sandbox classes while keeping `StallWatchdogTests` and sandbox/pinning tests untouched.
2. **`tests/test_ipdrunner_runagy_shim.py` (Remediation Risk: Low):** Pass `--quiet` and patch `ensure_frozen_host_capabilities` in `_run_driver_inproc`, and pass `--no-validate` (and `--no-verify` where not asserted) in `test_default_start_subcommand_inference` and `test_stall_timeout_and_resume_recovery` while keeping real subprocesses and `0.3s` stall checks intact.
3. **`tests/test_codex_runipd.py` (Remediation Risk: Low):** Cache base and single-plan git templates with `register_process_tempdir`, pass `--retry-budget 0 --quiet` on the 5-case fault matrix, and enable `inproc_pinned_cli`, `start_suite_baseline`, and `ensure_frozen_host_capabilities` patching on non-pinning, non-sandbox tests.
4. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the three test files via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the three target test files (`tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`) and zero production files.
- Under-scope: none. Covers backlog `36vip-buv51` target files #4, #5, and #7 with post-commit mutation probes on every file.

## Required tests / validation

- Same-host before (captured in `E-01` through `E-03` prior to edits) and after `python3 -m pytest -m ""` collected counts, pass counts, and wall-clock timings for `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test setups and fixture caching only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51` and executed Wave 4 plan `20zid-kur31` establish all fixture-caching, boundary-preservation, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host before (from `E-01`) and after `python3 -m pytest -m "" tests/test_oc_runipd.py` pass counts, collected counts (after >= before, zero deleted tests), and wall-clock timings showing measurable reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-02`) and after `python3 -m pytest -m "" tests/test_ipdrunner_runagy_shim.py` pass counts, collected counts (after >= before, zero deleted tests), and wall-clock timings showing measurable reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host before (from `E-03`) and after `python3 -m pytest -m "" tests/test_codex_runipd.py` pass counts, collected counts (after >= before, zero deleted tests), and wall-clock timings showing measurable reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs:
    1. `agent_workflows/runners/oc.py::integrate_lane_branch` (`--op return-none`, selection `tests/test_oc_runipd.py`),
    2. `agent_workflows/runners/agy.py::render_agy_event` (`--op return-none`, selection `tests/test_ipdrunner_runagy_shim.py`), and
    3. `agent_workflows/runners/codex.py::run_codex_turn` (`--op raise`, selection `tests/test_codex_runipd.py`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 90quv-qem55 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 90quv-qem55 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 90quv-qem55 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

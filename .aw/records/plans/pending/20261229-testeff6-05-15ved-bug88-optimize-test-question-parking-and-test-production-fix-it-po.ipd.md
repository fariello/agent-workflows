---
id: 15ved-bug88
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/15ved-bug88.jsonl; use `aw show 15ved-bug88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_question_parking and test_production_fix_it policy, sandbox-probe, quiet-mode, and template fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate measured per-test policy-probe, operating system (OS) sandbox-probe, active-statusline, and repository-setup bottlenecks across `tests/test_question_parking.py` (25.17s across 8 slow tests in backlog `24hat-yih93`; 11.97s isolated) and `tests/test_production_fix_it.py` (20.87s across 12 slow tests in backlog `24hat-yih93`; 20.37s isolated):

1. In `tests/test_question_parking.py`: patch `agent_workflows/runners/oc.py::observe_opencode_policy` (which currently spawns 32 `fake_agent debug config` and 32 `fake_agent --version` subprocesses taking 2.72s / 68% of `test_ten_item_queue_continuation_a4_a7_v03[oc]` alone), memoize real `detect_host_capabilities` once per worker across `host_sandbox_profile` and `runners/oc.py` (which covers both `oc` and `agy`), enable `tests/support.py::inproc_pinned_cli()` and `start_suite_baseline` patching, replace per-test `git init` + `git config` + `git commit` in `_create_test_repo` with a worker-cached base template on `tests/support.py::clone_template_git_repo` registered via `tests/support.py::register_process_tempdir`, and cache `_make_fake_agent_script` once per worker.
2. In `tests/test_production_fix_it.py`: add `"--quiet"` to every `start` command-line interface (CLI) invocation across `TestProductionFixIt` (preventing live statusline ticker threads from bypassing `tests/support.py::inproc_pinned_cli`), memoize real `detect_host_capabilities` once per worker across `host_sandbox_profile` and `runners/oc.py` (~0.42s per test across 12 tests), replace bare `atexit.register` on `_PRODUCTION_FIX_IT_BASE_TEMPLATE` with `tests/support.py::register_process_tempdir`, pass `copy_function=shutil.copy` in `_make_test_repo`, and reuse the per-test committed backlog/spec fixture across the `oc` and `agy` subtests instead of re-committing identical fixtures twice per test.

Preserve every parking, queue-continuation, sweep-lane isolation, fix-it retry, lane-preservation, and report assertion intact, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize policy probes, capability probes, and git templates in `tests/test_question_parking.py`

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_question_parking.py`, then cache base repo and fake-agent templates and eliminate redundant policy, capability, and pinned-CLI subprocesses:
  1. Before editing `tests/test_question_parking.py`, run `python3 -m pytest -m "" --durations=0 tests/test_question_parking.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-01`.
  2. Replace per-test `git init`, `git config`, and initial `git commit` inside `tests/test_question_parking.py::_create_test_repo` with a worker-cached committed base repository template built on `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (writing metadata schema 2, `.gitignore`, `README.md`, and `.gitkeep` directories once and committing with `env=support.clean_git_env()`), registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and cloned via `shutil.copytree(..., symlinks=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`. Also cache `tests/test_question_parking.py::_make_fake_agent_script` once per worker (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback).
  3. Add a module-level autouse pytest fixture in `tests/test_question_parking.py` (none of the tests in this module assert OS sandbox capability probing or policy-observation probing) that:
     - (a) enters `tests/support.py::inproc_pinned_cli()`;
     - (b) patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`;
     - (c) patches `agent_workflows/runners/oc.py::observe_opencode_policy` to return `lane_containment.PolicyObservation(result="observed")`; and
     - (d) patches `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` (note: `agent_workflows/runners/agy.py` invokes `host_sandbox_profile.detect_host_capabilities` through `runner_shared` rather than binding a module-level alias) with a worker-process-cached wrapper matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities` (capturing the original unwrapped `detect_host_capabilities` reference, accepting `(host, platform_name=None, *, kiro_registry=None, kiro_version_runner=None, now=None)`, passing through uncached when any keyword override is non-`None`, caching by `(host, platform_name)`, and returning a fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copy per call so `supports_fresh_verifier_session=True` and real platform metadata are preserved).
  4. Keep every real `fake_agent` execution, 10-item queue continuation check, drain exit-code 3 check, review sweep-lane park and refusal check, `agy` parity check, and `aw.question/v2` check 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_question_parking.py` pass with 0 failures, zero deleted tests or assertions, zero redundant `fake_agent --version` / `debug config` spawns, and substantial wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 2: Optimize quiet mode, capability probes, and shared subtest fixtures in `tests/test_production_fix_it.py`

- [ ] E-02 Capture pre-edit baseline timings for `tests/test_production_fix_it.py`, then add quiet mode, worker-cached capability probes, clean tempdir registration, and shared per-test host base clones:
  1. Before editing `tests/test_production_fix_it.py`, run `python3 -m pytest -m "" --durations=0 tests/test_production_fix_it.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02`.
  2. In `tests/test_production_fix_it.py::_get_production_fix_it_base_template`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (passing a cache-reset callback clearing `_PRODUCTION_FIX_IT_BASE_TEMPLATE`; remove the unused `atexit` import if no longer referenced). In `tests/test_production_fix_it.py::_make_test_repo`, pass `copy_function=shutil.copy` to `shutil.copytree`.
  3. In `tests/test_production_fix_it.py::TestProductionFixIt.setUp`, patch `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` (unwound via `addCleanup`; `agy` resolves through `host_sandbox_profile`) with a worker-process-cached wrapper matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities` (capturing the original unwrapped `detect_host_capabilities`, accepting `(host, platform_name=None, *, kiro_registry=None, kiro_version_runner=None, now=None)`, passing through uncached when any keyword override is non-`None`, caching by `(host, platform_name)`, and returning a fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copy per call).
  4. Pass `"--quiet"` in every `"start"` CLI command across `test_e10_01_backlog_production_stall_then_success` through `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` (including both `cmd` and `cmd2` in `test_e11`; none of these tests assert live statusline ticker output), preventing live ticker threads from defeating `tests/support.py::inproc_pinned_cli()`.
  5. Where a test method builds an identical committed initial repository for both `oc` and `agy` subtests (`test_e10_01` through `test_e10_12` and both `bkl013` / `bkl014` fixtures in `test_e11`), build and commit the initial fixture once outside `for host_label, mod in _HOSTS:` into a temporary seed directory and clone it into each host's isolated directory via `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, copy_function=shutil.copy, ignore=_GIT_TRANSIENT_IGNORE)` so each host subtest still runs in its own clean isolated git repo with half the setup commits.
  6. Keep all 12 `test_e10_*` cases and `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` report assertions on both `oc` and `agy` 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_production_fix_it.py` pass with 0 failures, zero deleted tests or assertions, deterministic tempdir cleanup, and measurably lower wall-clock time and `>= 0.5s` call-duration sum than the `E-02` baseline.
  - Execution state: pending

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-03 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, same-host post-edit `python3 -m pytest -m "" --durations=0` timings on both `tests/test_question_parking.py` and `tests/test_production_fix_it.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green `E-01` and `E-02` edits across the two declared test files via `aw commit 15ved-bug88 -- tests/test_question_parking.py tests/test_production_fix_it.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and both target suites pass with 0 failures and measured wall-clock and `>= 0.5s` call-duration reductions against the `E-01` and `E-02` baselines, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Subprocess tracing on `tests/test_question_parking.py::test_ten_item_queue_continuation_a4_a7_v03[oc]` (4.03s profiled) showed 32 spawns of `fake_agent debug config` (1.405s) and 32 spawns of `fake_agent --version` (1.311s) = 2.72s (68% of the test) from unpatched `agent_workflows/runners/oc.py::observe_opencode_policy`, plus repeated `aw-deny-tcp-probe` spawns (0.238s) and per-test `git init` + `git config` + `git commit` inside `_create_test_repo`.
- `cProfile` and subprocess tracing on `tests/test_production_fix_it.py::TestProductionFixIt.test_e10_07_set_finding_refusal_exit_0_turn_retry_skipped` (3.72s profiled; 20.37s across 12 tests isolated) showed 0.418s per test spent in uncached `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` (`aw-ll-probe` + `aw-deny-tcp-probe`), missing `"--quiet"` on every `start` CLI invocation, bare `atexit.register` cleanup on `_PRODUCTION_FIX_IT_BASE_TEMPLATE`, and duplicate per-host `RecordBuilder` + `git commit` setup inside every `for host_label, mod in _HOSTS:` loop.
- `preflight_host_capabilities("execute", ...)` requires real host capabilities (such as `supports_fresh_verifier_session=True`), so the worker-cached capability wrapper must invoke the real `detect_host_capabilities` once per `(host, platform_name)` and return fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copies rather than empty stubs.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_question_parking.py` leaves `observe_opencode_policy`, `detect_host_capabilities`, `inproc_pinned_cli`, and `start_suite_baseline` unpatched and runs `git init` + `git commit` from scratch on every test (2.72s spent on `fake_agent --version`/`debug config` in a single 10-item test). |
| F-02 | High | Low | Performance | `tests/test_production_fix_it.py` leaves `detect_host_capabilities` uncached (~0.42s per test x 12 tests), omits `"--quiet"` on all `start` invocations, uses bare `atexit.register`, and repeats identical backlog/spec fixture commits for both `oc` and `agy` subtests. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Q0["tests/test_question_parking.py"] --> Q1["Worker-cached base repo + fake_agent script (register_process_tempdir)"]
    Q1 --> Q2["Autouse fixture: inproc_pinned_cli + skip baseline + skip policy probe + cached detect_host_capabilities"]
    P0["tests/test_production_fix_it.py"] --> P1["register_process_tempdir + copy_function=shutil.copy + shared seed clone across oc/agy"]
    P1 --> P2["setUp: cached detect_host_capabilities + --quiet on all start invocations"]
    Q2 --> V["E-03: Verify mypy, core pytest, and before/after timings; commit; run 2 mutation probes"]
    P2 --> V
```

1. **`tests/test_question_parking.py` (Remediation Risk: Low):** Cache base git repo template (committed with `env=support.clean_git_env()`) and fake-agent script via `tests/support.py::register_process_tempdir` with cache-reset callbacks, and add an autouse fixture enabling `inproc_pinned_cli`, baseline skip, `observe_opencode_policy` patch, and worker-cached real `detect_host_capabilities` matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities`.
2. **`tests/test_production_fix_it.py` (Remediation Risk: Low):** Register `_PRODUCTION_FIX_IT_BASE_TEMPLATE` via `register_process_tempdir`, clone with `copy_function=shutil.copy`, memoize real `detect_host_capabilities` in `setUp`, pass `"--quiet"` in all `start` invocations (including `cmd` and `cmd2` in `test_e11`), and share per-test committed fixture seeds (including both `bkl013` and `bkl014` in `test_e11`) across the `oc` and `agy` subtests.
3. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit both test files via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_question_parking.py` and `tests/test_production_fix_it.py` and zero production files.
- Under-scope: none. Covers backlog `24hat-yih93` target files #5 (`tests/test_question_parking.py`) and #7 (`tests/test_production_fix_it.py`), backed by post-commit mutation probes on both files.

## Required tests / validation

- Same-host pre-edit (`E-01` and `E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_question_parking.py` and `tests/test_production_fix_it.py`, plus `git diff` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test fixtures and probe caching only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `90quv-qem55` establish all runner-fixture caching, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_question_parking.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_question_parking.py` confirming zero deleted tests or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_production_fix_it.py` outputs confirming 0 failures across all 12 `test_e10_*` cases and `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` on both `oc` and `agy` and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_production_fix_it.py` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::run_queue_core --op raise --format json -- -n auto -m "" tests/test_question_parking.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::execute_item_core --op raise --format json -- -n auto -m "" tests/test_production_fix_it.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 15ved-bug88 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_question_parking.py` and `tests/test_production_fix_it.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 15ved-bug88 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 15ved-bug88 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

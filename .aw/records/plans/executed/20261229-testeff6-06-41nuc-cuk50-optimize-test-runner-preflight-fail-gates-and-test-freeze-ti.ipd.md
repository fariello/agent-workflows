---
id: 41nuc-cuk50
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/41nuc-cuk50.jsonl; use `aw show 41nuc-cuk50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_runner_preflight_fail_gates and test_freeze_time_refusal with inproc CLI, cached templates, and worker capability probes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate measured cold Python pinned-command-line-interface (CLI) subprocesses, uncached repository setup commits, live statusline ticker bypasses, and repeated operating system (OS) sandbox capability probes across `tests/test_runner_preflight_fail_gates.py` (20.48s across 13 slow tests in backlog `24hat-yih93`; 11.29s isolated) and `tests/test_freeze_time_refusal.py` (20.20s across 3 slow tests in backlog `24hat-yih93`; 9.39s isolated):

1. In `tests/test_runner_preflight_fail_gates.py`: add a module-level autouse pytest fixture enabling `tests/support.py::inproc_pinned_cli()` and patching `agent_workflows/runner_shared.py::start_suite_baseline` (eliminating `python3 -P -c` cold subprocesses that take 77% of `test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings` and `test_warning_worktree_relative_execute_item_core_keeps_own_warning` across both hosts), and replace `_make_repo`'s per-test `copy_template_repo` + `_ensure_schema2` + `RecordBuilder.release` + `git add .` + `git commit` with two worker-cached committed base templates (`with_planned_release=True` and `False`) registered via `tests/support.py::register_process_tempdir`.
2. In `tests/test_freeze_time_refusal.py`: replace `_init_repo`'s per-test `git init` + `git config` + `git add -A` + `git commit` with a worker-cached committed base template built on `tests/support.py::clone_template_git_repo` (`with_commit=False`) and registered via `tests/support.py::register_process_tempdir`; enable `tests/support.py::inproc_pinned_cli()`, `start_suite_baseline` patching, and worker-cached real `detect_host_capabilities` across all six `unittest.TestCase` classes via a shared `unittest.TestCase` base class (eliminating 44 cold `python3 -P -c` spawns in `tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases.test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes`, hereafter `test_5_3a`, and 8 cold `python3 -P -c` + `aw-deny-tcp-probe` spawns in `tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases.test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits`, hereafter `test_boundary_b`); and pass `"--quiet"` in `test_5_3a` so live statusline ticker threads do not bypass `inproc_pinned_cli()`.

Preserve every multi-host (`agy`, `oc`, `kiro`) preflight refusal, circuit-breaker, item-local refusal, isolated-worktree warning filter, freeze-time refusal, failure-cascade, and color-styling assertion intact, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_runner_preflight_fail_gates.py`

- [x] E-01 Capture pre-edit baseline timing for `tests/test_runner_preflight_fail_gates.py`, then enable `inproc_pinned_cli`, skip suite baseline, and cache the two committed base repo templates:
  1. Before editing `tests/test_runner_preflight_fail_gates.py`, run `python3 -m pytest -m "" --durations=5 tests/test_runner_preflight_fail_gates.py` on the unmodified base commit and record the pass summary, slowest per-test durations, and wall-clock duration for `V-01`.
  2. In `tests/test_runner_preflight_fail_gates.py::_make_repo`, introduce two worker-cached committed base repository templates keyed by `with_planned_release: bool` (each built once on `tests/repo_template.py::copy_template_repo`, applying `_ensure_schema2`, `README.md`, optional `rel001` planned release, and the initial `git add .` / `git commit -qm "initial commit"` with `tests/support.py::clean_git_env()`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and verifying `(cached / ".git").is_dir()` before reuse). Clone the matching template into `root` with `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`.
  3. Add a module-level autouse pytest fixture in `tests/test_runner_preflight_fail_gates.py` (none of the tests in this module assert cold pinned-CLI subprocess spawning or real suite baseline runs) that enters `tests/support.py::inproc_pinned_cli()` and patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`.
  4. Keep all three hosts (`agy`, `oc`, `kiro`), all `pytest.mark.core` markers, all isolated-worktree warning checks, all Category A/B/C refusal and pass-through checks, and every assertion 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runner_preflight_fail_gates.py` pass with 0 failures, zero deleted tests or assertions, active `tests/support.py::inproc_pinned_cli()` and `start_suite_baseline` patching plus worker-cached `_make_repo` templates, and measurable wall-clock reduction compared to the `E-01` baseline.
  - Execution state: performed

### Task group 2: Optimize `tests/test_freeze_time_refusal.py`

- [x] E-02 Capture pre-edit baseline timing for `tests/test_freeze_time_refusal.py`, then cache the base git repo template, enable `inproc_pinned_cli`, memoize host capabilities, and pass `--quiet` on `test_5_3a`:
  1. Before editing `tests/test_freeze_time_refusal.py`, run `python3 -m pytest -m "" --durations=5 tests/test_freeze_time_refusal.py` on the unmodified base commit and record the pass summary, slowest per-test durations (including `test_5_3a` and `test_boundary_b`), and wall-clock duration for `V-02`.
  2. Replace per-test `git init`, `git config`, directory creation, and initial `git commit` inside `tests/test_freeze_time_refusal.py::_init_repo` with a worker-cached committed base repository template built on `tests/support.py::clone_template_git_repo(..., with_commit=False)`, adding `.gitignore`, the eight `.aw/records/...` directories, `README.md`, and the single `"initial"` commit using `tests/support.py::clean_git_env()`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and verifying `(cached / ".git").is_dir()` before reuse. Clone the template into `root / "repo"` via `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`.
  3. Add a shared `unittest.TestCase` base class (inherited by all six `unittest.TestCase` classes in `tests/test_freeze_time_refusal.py`, registering cleanups via `self.addCleanup(...)` in `setUp`, with no duplicate `@pytest.fixture(autouse=True)` and no new `pytest` import so both `pytest` and `python3 -m unittest` invoke the setup exactly once per test; none of the 30 tests in `tests/test_freeze_time_refusal.py` assert OS sandbox capability probes or pinned-CLI subprocess spawning) that:
     - (a) enters `tests/support.py::inproc_pinned_cli()`;
     - (b) patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`; and
     - (c) patches `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` (`agy` resolves through `host_sandbox_profile`) with a worker-process-cached wrapper that captures `_ORIG_DETECT_HOST_CAPABILITIES = host_sandbox_profile.detect_host_capabilities` once at module import time, bypasses the `(host, platform_name)` cache whenever `kiro_registry`, `kiro_version_runner`, or `now` is non-None (matching `tests/test_oc_runipd.py::_cached_detect_host_capabilities`), and returns a fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copy per call.
  4. In `tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases.test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes`, append `"--quiet"` to the `module.main(["start", ...])` argv so `render_stream._ACTIVE_STATUSLINE` does not spawn a live ticker thread that bypasses `tests/support.py::inproc_pinned_cli()`. Keep `"--unattended"`, `"--validate"`, both `oc` and `agy` hosts, `abc123` failure cascade to `efg456` (`fail-depend`), and `ind789` verification and execution assertions 100% intact.
  5. Keep all refusal-class, preserved-behavior, predicate-boundary, color-styling, grouped-diagnostic, and stale-coverage-deferral tests 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_freeze_time_refusal.py` pass with 0 failures under both `pytest` and `python3 -m unittest`, zero deleted tests or assertions, active `inproc_pinned_cli()` / `start_suite_baseline` / worker-cached `detect_host_capabilities` setup plus `--quiet` on `test_5_3a` and worker-cached `_init_repo`, and measurable wall-clock reduction (including per-test drops on `test_5_3a` and `test_boundary_b`) compared to the `E-02` baseline.
  - Execution state: performed

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-03 Run `python3 -m mypy agent_workflows`, same-host post-edit `python3 -m pytest -m "" --durations=5` timings on both files, a targeted `python3 -m unittest tests.test_freeze_time_refusal.TestRefusalClassCases.test_5_1_undetermined_action_refuses_at_freeze` check, and bare `python3 -m pytest` (core merge gate). Once all pass cleanly, commit the `E-01` and `E-02` edits across the two declared test files via `aw commit 41nuc-cuk50 -- tests/test_runner_preflight_fail_gates.py tests/test_freeze_time_refusal.py` (required before mutation probing because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), and run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest`, both target suites, and the targeted `unittest` check pass with 0 failures and measured timing reductions against the `E-01` and `E-02` baselines, the two modified test files are committed via `aw commit 41nuc-cuk50 -- ...`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Subprocess tracing on `tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings` (parametrized `[oc]`, 2.27s profiled) showed 1.744s (77% of the test) spent in cold `python3 -P -c` pinned-CLI subprocesses because `tests/support.py::inproc_pinned_cli()` is not active, while `_make_repo` repeats `copy_template_repo`, `_ensure_schema2`, `RecordBuilder.release`, and `git add . && git commit` across ~40 parametrized runs.
- Subprocess tracing on `tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases.test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes` (11.23s profiled; 7.97s wall in parallel run) showed 44 cold `python3 -P -c` spawns because `inproc_pinned_cli()`, `start_suite_baseline` patching, worker-cached `detect_host_capabilities`, and `"--quiet"` are all absent; `tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases.test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits` (2.39s profiled) showed 8 cold `python3 -P -c` spawns and repeated `aw-deny-tcp-probe` spawns; and `_init_repo` runs full `git init + git config + git commit` on every test.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_freeze_time_refusal.py` omits `inproc_pinned_cli()`, `start_suite_baseline` patching, worker-cached `detect_host_capabilities`, `--quiet` on `test_5_3a`, and base-repo template caching, spawning 44 cold `python3 -P -c` subprocesses in `test_5_3a` alone (7.97s of the file's 9.39s isolated duration). |
| F-02 | High | Low | Performance | `tests/test_runner_preflight_fail_gates.py` omits `inproc_pinned_cli()` and `start_suite_baseline` patching (77% of worktree-relative warning tests spent in cold `python3 -P -c` subprocesses) and repeats `copy_template_repo` + initial commit ~40 times in `_make_repo`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    R0["tests/test_runner_preflight_fail_gates.py"] --> R1["Cache committed base templates (with_planned_release=True/False) via register_process_tempdir"]
    R1 --> R2["Autouse fixture: inproc_pinned_cli + skip start_suite_baseline"]
    F0["tests/test_freeze_time_refusal.py"] --> F1["Cache committed base repo template in _init_repo via register_process_tempdir"]
    F1 --> F2["Shared unittest.TestCase base: inproc_pinned_cli + skip baseline + cached detect_host_capabilities + --quiet on test_5_3a"]
    R2 --> V["E-03: Verify mypy, timings, unittest, core pytest, commit, and run 2 mutation probes"]
    F2 --> V
```

1. **`tests/test_runner_preflight_fail_gates.py` (Remediation Risk: Low):** Cache the two `_make_repo` base templates (committed with `clean_git_env()`) via `tests/support.py::register_process_tempdir` cloned with `copy_function=shutil.copy`, and add an autouse pytest fixture entering `inproc_pinned_cli()` and skipping `start_suite_baseline`.
2. **`tests/test_freeze_time_refusal.py` (Remediation Risk: Low):** Cache the `_init_repo` base git repository template on `clone_template_git_repo(..., with_commit=False)` (committed with `clean_git_env()`) via `register_process_tempdir`, add a shared `unittest.TestCase` base class entering `inproc_pinned_cli()`, skipping `start_suite_baseline`, and memoizing real `detect_host_capabilities` once per worker across `host_sandbox_profile` and `runners/oc.py` (captured at import time, bypassing the cache for custom probe kwargs), and pass `"--quiet"` in `test_5_3a`.
3. **Verify, commit, and prove mutation kills (Remediation Risk: Low):** Verify `mypy`, same-host before/after `--durations=5` timings, targeted `unittest` execution, and bare `python3 -m pytest`, commit both test files via `aw commit`, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py` and zero production files.
- Under-scope: none. Covers backlog `24hat-yih93` target files #9 (`tests/test_runner_preflight_fail_gates.py`) and #10 (`tests/test_freeze_time_refusal.py`), backed by post-commit mutation probes on both files.

## Required tests / validation

- Same-host pre-edit (`E-01` and `E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=5` pass outputs and wall-clock timings for `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py`, a targeted `python3 -m unittest tests.test_freeze_time_refusal.TestRefusalClassCases.test_5_1_undetermined_action_refuses_at_freeze` run, plus `git diff` confirming zero deleted tests, parametrizations, or assertions and zero code-pinning checks.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test fixtures and in-process pinned CLI dispatch only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `90quv-qem55` establish all runner-fixture caching, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=5 tests/test_runner_preflight_fail_gates.py` outputs confirming 0 failures across `agy`, `oc`, and `kiro` and measurable wall-clock reduction, plus `git diff tests/test_runner_preflight_fail_gates.py` confirming zero deleted tests, parametrizations, or assertions and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`python3 -m pytest -m "" --durations=5 tests/test_runner_preflight_fail_gates.py` at `5bb84f375`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `2.06s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_keeps_own_warning[agy]`
      `1.59s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_keeps_own_warning[oc]`
      `1.56s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[agy]`
      `1.23s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[oc]`
      `1.13s call tests/test_runner_preflight_fail_gates.py::test_item_local_refusal_skips_bad_item_and_runs_clean_item[wedged-journal-oc]`
      `43 passed in 6.77s`
    - Post-edit (`python3 -m pytest -m "" --durations=5 tests/test_runner_preflight_fail_gates.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `0.96s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_keeps_own_warning[agy]`
      `0.93s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[agy]`
      `0.85s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_keeps_own_warning[oc]`
      `0.81s call tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[oc]`
      `0.59s call tests/test_runner_preflight_fail_gates.py::test_item_local_refusal_skips_bad_item_and_runs_clean_item[wedged-journal-kiro]`
      `43 passed in 5.46s`
    - Measured reductions: wall time 6.77s -> 5.46s; slowest worktree-warning calls dropped from 2.06s/1.59s/1.56s/1.23s to 0.96s/0.85s/0.93s/0.81s (0 failures across `agy`, `oc`, and `kiro`).
    - Diff inspection (`git diff 5bb84f375..5a358e336 -- tests/test_runner_preflight_fail_gates.py`, +71/-8 lines): only added `_fast_preflight_fail_gates_runtime` autouse fixture (`support.inproc_pinned_cli()` + `start_suite_baseline` patch), optional `env` parameter on `_git`, and worker-cached `_get_base_repo_template` / `_make_repo`; zero deleted tests, parametrizations, or assertions and zero code-pinning checks.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=5 tests/test_freeze_time_refusal.py` outputs confirming 0 failures and measurable wall-clock reduction (highlighting per-test drops for `test_5_3a` and `test_boundary_b`), a passing `python3 -m unittest tests.test_freeze_time_refusal.TestRefusalClassCases.test_5_1_undetermined_action_refuses_at_freeze` output, plus `git diff tests/test_freeze_time_refusal.py` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`python3 -m pytest -m "" --durations=5 tests/test_freeze_time_refusal.py` at `5bb84f375`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `8.60s call tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases::test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes`
      `1.33s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits`
      `0.75s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_boundary_c_in_batch_to_review_target_under_decision_a`
      `0.72s call tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases::test_5_in_batch_proceeds_with_dependency_ordered_first`
      `0.64s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_review_consumer_relaxation_admitted`
      `30 passed in 15.29s`
    - Post-edit (`python3 -m pytest -m "" --durations=5 tests/test_freeze_time_refusal.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `4.40s call tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases::test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes`
      `0.87s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_boundary_c_in_batch_to_review_target_under_decision_a`
      `0.76s call tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases::test_5_in_batch_proceeds_with_dependency_ordered_first`
      `0.60s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits`
      `0.53s call tests/test_freeze_time_refusal.py::TestPredicateBoundaryCases::test_review_consumer_relaxation_admitted_for_state_spec_edge`
      `30 passed in 6.78s`
    - Measured reductions: wall time 15.29s -> 6.78s (55.7% drop); `test_5_3a` dropped 8.60s -> 4.40s; `test_boundary_b` dropped 1.33s -> 0.60s.
    - Targeted `unittest` check (`python3 -m unittest tests.test_freeze_time_refusal.TestRefusalClassCases.test_5_1_undetermined_action_refuses_at_freeze`, exit 0): `Ran 1 test in 0.355s` / `OK`. Full module `python3 -m unittest tests.test_freeze_time_refusal` (exit 0): `Ran 30 tests in 9.506s` / `OK`.
    - Diff inspection (`git diff 5bb84f375..5a358e336 -- tests/test_freeze_time_refusal.py`, +137/-26 lines): replaced `_init_repo` per-test git init/commit with `_get_freeze_refusal_base_template` (via `clone_template_git_repo(..., with_commit=False)` + `register_process_tempdir`), added `_FreezeRefusalTestCase` base class inherited by all 6 `unittest.TestCase` classes (`inproc_pinned_cli()`, `start_suite_baseline` patch, worker-cached `_cached_detect_host_capabilities` across `host_sandbox_profile` and `oc_runipd`), and appended `"--quiet"` in `test_5_3a`; zero deleted tests, subtests, or assertions and zero code-pinning checks.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/run_preflight.py::evaluate_queue_preflight --op return-none --format json -- -n auto -m "" tests/test_runner_preflight_fail_gates.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::enforce_freeze_time_refusal --op return-none --format json -- -n auto -m "" tests/test_freeze_time_refusal.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-02` commit (`git rev-parse HEAD`): `5a358e3366b01c34631aec798323d0b1958e081b`
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0, core merge gate):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 26.19s`
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/run_preflight.py::evaluate_queue_preflight --op return-none --format json -- -n auto -m "" tests/test_runner_preflight_fail_gates.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5a358e3366b01c34631aec798323d0b1958e081b", "mutant_failing": 28, "newly_failing": ["tests.test_runner_preflight_fail_gates::test_category_c_clean_gated_bug_passes_initialize_run[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_gated_bug_passes_initialize_run[oc]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_open_feature_passes_and_reaches_launcher[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_open_feature_passes_and_reaches_launcher[oc]", "tests.test_runner_preflight_fail_gates::test_category_c_to_review_ipd_with_uncarried_deferred_passes[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_to_review_ipd_with_uncarried_deferred_passes[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_quarantined_ipd_execute[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_quarantined_ipd_execute[kiro]"], "newly_failing_total": 28, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runner_preflight_fail_gates.py"], "target": "agent_workflows/run_preflight.py::evaluate_queue_preflight", "verdict": "killed", "wall_s": 67.87}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/runner_shared.py::enforce_freeze_time_refusal --op return-none --format json -- -n auto -m "" tests/test_freeze_time_refusal.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "5a358e3366b01c34631aec798323d0b1958e081b", "mutant_failing": 25, "newly_failing": ["tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_initialize_run_uses_color_override_not_raw_false_default", "tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_review_action_accepts_external_auto_approved_dependency", "tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy", "tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_structure_preflight_styles_id6_bold_yellow_when_color_active", "tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_undetermined_action_styles_id6_bold_yellow_when_color_active", "tests.test_freeze_time_refusal.TestFreezeRefusalColorStyling::test_unsatisfiable_dependency_refusal_styles_id6_bold_yellow_when_color_active", "tests.test_freeze_time_refusal.TestGroupedPreflightDiagnostics::test_multi_plan_ipd_m113_grouped_including_mixed_case_status", "tests.test_freeze_time_refusal.TestGroupedPreflightDiagnostics::test_orchestrator_s408_child_lint_collapses_after_children_even_when_orch_first", "tests.test_freeze_time_refusal.TestGroupedPreflightDiagnostics::test_other_identical_ipd_diagnostics_group_across_multiple_plans", "tests.test_freeze_time_refusal.TestGroupedPreflightDiagnostics::test_single_plan_ipd_m113_emits_actionable_recovery_commands", "tests.test_freeze_time_refusal.TestGroupedPreflightDiagnostics::test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child", "tests.test_freeze_time_refusal.TestPredicateBoundaryCases::test_boundary_a_in_batch_execute_target_frozen_in_terminal_status_refuses", "tests.test_freeze_time_refusal.TestPredicateBoundaryCases::test_boundary_c_in_batch_to_review_target_under_decision_a", "tests.test_freeze_time_refusal.TestPredicateBoundaryCases::test_execute_consumer_refuses_unsatisfied_state_spec_edge", "tests.test_freeze_time_refusal.TestRefusalClassCases::test_5_1_undetermined_action_refuses_at_freeze", "tests.test_freeze_time_refusal.TestRefusalClassCases::test_5_2_malformed_backlog_item_refuses_at_freeze", "tests.test_freeze_time_refusal.TestRefusalClassCases::test_5_2_malformed_plan_refuses_at_freeze", "tests.test_freeze_time_refusal.TestRefusalClassCases::test_5_2_malformed_spec_refuses_at_freeze", "tests.test_freeze_time_refusal.TestRefusalClassCases::test_5_3_unsatisfiable_dependency_refuses_at_freeze", "tests.test_freeze_time_refusal.TestUnfinishedSetStaleCoverageDeferral::test_direct_stale_orchestrator_alone_still_refuses_with_s408"], "newly_failing_total": 25, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_freeze_time_refusal.py"], "target": "agent_workflows/runner_shared.py::enforce_freeze_time_refusal", "verdict": "killed", "wall_s": 47.09}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 41nuc-cuk50 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 41nuc-cuk50 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 41nuc-cuk50 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

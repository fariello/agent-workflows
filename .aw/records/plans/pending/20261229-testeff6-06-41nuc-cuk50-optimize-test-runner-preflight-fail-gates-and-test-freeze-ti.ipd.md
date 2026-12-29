---
id: 41nuc-cuk50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/41nuc-cuk50.jsonl; use `aw show 41nuc-cuk50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_runner_preflight_fail_gates and test_freeze_time_refusal with inproc CLI, cached templates, and worker capability probes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate measured cold Python pinned-command-line-interface (CLI) subprocesses, uncached repository setup commits, live statusline ticker bypasses, and repeated operating system (OS) sandbox capability probes across `tests/test_runner_preflight_fail_gates.py` (20.48s across 13 slow tests in backlog `24hat-yih93`; 11.29s isolated) and `tests/test_freeze_time_refusal.py` (20.20s across 3 slow tests in backlog `24hat-yih93`; 9.39s isolated):

1. In `tests/test_runner_preflight_fail_gates.py`: add a module-level autouse pytest fixture enabling `tests/support.py::inproc_pinned_cli()` and patching `agent_workflows/runner_shared.py::start_suite_baseline` (eliminating `python3 -P -c` cold subprocesses that take 77% of `test_warning_worktree_relative_execute_item_core_*` across both hosts), and replace `_make_repo`'s per-test `copy_template_repo` + `_ensure_schema2` + `RecordBuilder.release` + `git add .` + `git commit` with two worker-cached committed base templates (`with_planned_release=True` and `False`) registered via `tests/support.py::register_process_tempdir`.
2. In `tests/test_freeze_time_refusal.py`: replace `_init_repo`'s per-test `git init` + `git config` + `git add -A` + `git commit` with a worker-cached committed base template on `tests/support.py::clone_template_git_repo` registered via `tests/support.py::register_process_tempdir`, enable `tests/support.py::inproc_pinned_cli()`, `start_suite_baseline` patching, and worker-cached real `detect_host_capabilities` across all test classes (eliminating 44 cold `python3 -P -c` spawns in `test_5_3a` and 8 cold `python3 -P -c` + `aw-deny-tcp-probe` spawns in `test_boundary_b`), and pass `"--quiet"` in `TestPreservedBehaviorCases::test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes` so live statusline ticker threads do not bypass `inproc_pinned_cli()`.

Preserve every multi-host (`agy`, `oc`, `kiro`) preflight refusal, circuit-breaker, item-local refusal, isolated-worktree warning filter, freeze-time refusal, failure-cascade, and color-styling assertion intact, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `tests/test_runner_preflight_fail_gates.py`

- [ ] E-01 Capture pre-edit baseline timing for `tests/test_runner_preflight_fail_gates.py`, then enable `inproc_pinned_cli`, skip suite baseline, and cache the two committed base repo templates:
  1. Before editing `tests/test_runner_preflight_fail_gates.py`, run `python3 -m pytest -m "" tests/test_runner_preflight_fail_gates.py` on the unmodified base commit and record the pass summary and wall-clock duration for `V-01`.
  2. In `tests/test_runner_preflight_fail_gates.py::_make_repo`, introduce two worker-cached committed base repository templates keyed by `with_planned_release: bool` (each built once on `tests/repo_template.py::copy_template_repo`, applying `_ensure_schema2`, `README.md`, optional `rel001` planned release, and the initial commit, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback). Clone the matching template into `root` with `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`.
  3. Add a module-level autouse pytest fixture in `tests/test_runner_preflight_fail_gates.py` (none of the tests in this module assert cold pinned-CLI subprocess spawning or real suite baseline runs) that enters `tests/support.py::inproc_pinned_cli()` and patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`.
  4. Keep all three hosts (`agy`, `oc`, `kiro`), all `pytest.mark.core` markers, all isolated-worktree warning checks, all Category A/B/C refusal and pass-through checks, and every assertion 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runner_preflight_fail_gates.py` pass with 0 failures, zero deleted tests or assertions, zero cold `python3 -P -c` subprocesses on worktree-relative warning tests, and substantial wall-clock reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 2: Optimize `tests/test_freeze_time_refusal.py`

- [ ] E-02 Capture pre-edit baseline timing for `tests/test_freeze_time_refusal.py`, then cache the base git repo template, enable `inproc_pinned_cli`, memoize host capabilities, and pass `--quiet` on `test_5_3a`:
  1. Before editing `tests/test_freeze_time_refusal.py`, run `python3 -m pytest -m "" tests/test_freeze_time_refusal.py` on the unmodified base commit and record the pass summary and wall-clock duration for `V-02`.
  2. Replace per-test `git init`, `git config`, directory creation, and initial `git commit` inside `tests/test_freeze_time_refusal.py::_init_repo` with a worker-cached committed base repository template built on `tests/support.py::clone_template_git_repo`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback, and cloned into `root / "repo"` via `shutil.copytree(..., symlinks=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`.
  3. Add a shared setup helper (wired via a module-level autouse pytest fixture and/or `unittest.TestCase` `setUp` so both pytest and `python3 -m unittest` runs benefit cleanly; none of the tests in `tests/test_freeze_time_refusal.py` assert OS sandbox capability probes or pinned-CLI subprocess spawning) that:
     - (a) enters `tests/support.py::inproc_pinned_cli()`;
     - (b) patches `agent_workflows/runner_shared.py::start_suite_baseline` to return `(None, runner_shared.suite_baseline_absent("disabled in unit fixture", base_commit=""))`; and
     - (c) patches `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runners/oc.py::detect_host_capabilities` (`agy` resolves through `host_sandbox_profile`) with a worker-process-cached wrapper around the real `detect_host_capabilities` returning a fresh `HostSandboxCapabilities.from_dict(cached.to_dict())` copy per call.
  4. In `tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases.test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes`, append `"--quiet"` to the `module.main(["start", ...])` argv so `render_stream._ACTIVE_STATUSLINE` does not spawn a live ticker thread that bypasses `tests/support.py::inproc_pinned_cli()`. Keep `"--unattended"`, `"--validate"`, both `oc` and `agy` hosts, `abc123` failure cascade to `efg456` (`fail-depend`), and `ind789` verification and execution assertions 100% intact.
  5. Keep all refusal-class, preserved-behavior, predicate-boundary, color-styling, grouped-diagnostic, and stale-coverage-deferral tests 100% intact (zero deleted tests or assertions).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_freeze_time_refusal.py` pass with 0 failures, zero deleted tests or assertions, elimination of the 44 cold `python3 -P -c` spawns in `test_5_3a` and 8 cold `python3 -P -c` spawns in `test_boundary_b`, and dramatic wall-clock reduction compared to the `E-02` baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits across the two declared test files via `aw commit 41nuc-cuk50 -- tests/test_runner_preflight_fail_gates.py tests/test_freeze_time_refusal.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), same-host post-edit `python3 -m pytest -m ""` timings on both files, and the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and both target suites pass with 0 failures and measured timing reductions against the `E-01` and `E-02` baselines, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Subprocess tracing on `tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[oc]` (2.27s profiled) showed 1.744s (77% of the test) spent in cold `python3 -P -c` pinned-CLI subprocesses because `tests/support.py::inproc_pinned_cli()` is not active, while `_make_repo` repeats `copy_template_repo`, `_ensure_schema2`, `RecordBuilder.release`, and `git add . && git commit` across ~40 parametrized runs.
- Subprocess tracing on `tests/test_freeze_time_refusal.py::TestPreservedBehaviorCases.test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes` (11.23s profiled; 7.97s wall in parallel run) showed 44 cold `python3 -P -c` spawns because `inproc_pinned_cli()`, `start_suite_baseline` patching, worker-cached `detect_host_capabilities`, and `"--quiet"` are all absent; `TestPredicateBoundaryCases::test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits` (2.39s profiled) showed 8 cold `python3 -P -c` spawns and repeated `aw-deny-tcp-probe` spawns; and `_init_repo` runs full `git init + git config + git commit` on every test.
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
    F1 --> F2["Shared fixture: inproc_pinned_cli + skip baseline + cached detect_host_capabilities + --quiet on test_5_3a"]
    R2 --> V["E-03: Commit, verify mypy, core pytest, before/after timings, and 2 mutation probes"]
    F2 --> V
```

1. **`tests/test_runner_preflight_fail_gates.py` (Remediation Risk: Low):** Cache the two `_make_repo` base templates via `tests/support.py::register_process_tempdir` cloned with `copy_function=shutil.copy`, and add an autouse pytest fixture entering `inproc_pinned_cli()` and skipping `start_suite_baseline`.
2. **`tests/test_freeze_time_refusal.py` (Remediation Risk: Low):** Cache the `_init_repo` base git repository template via `register_process_tempdir`, add a shared fixture entering `inproc_pinned_cli()`, skipping `start_suite_baseline`, and memoizing real `detect_host_capabilities` once per worker across `host_sandbox_profile` and `runners/oc.py`, and pass `"--quiet"` in `test_5_3a`.
3. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit both test files via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py` and zero production files.
- Under-scope: none. Covers backlog `24hat-yih93` target files #9 (`tests/test_runner_preflight_fail_gates.py`) and #10 (`tests/test_freeze_time_refusal.py`), backed by post-commit mutation probes on both files.

## Required tests / validation

- Same-host pre-edit (`E-01` and `E-02`) and post-edit (`E-03`) `python3 -m pytest -m ""` pass outputs and wall-clock timings for `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py`, plus `git diff` confirming zero deleted tests, parametrizations, or assertions and zero code-pinning checks.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal test fixtures and in-process pinned CLI dispatch only; no production behavior, specifications, or user documentation change.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `90quv-qem55` establish all runner-fixture caching, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_runner_preflight_fail_gates.py` outputs confirming 0 failures across `agy`, `oc`, and `kiro` and measurable wall-clock reduction, plus `git diff tests/test_runner_preflight_fail_gates.py` confirming zero deleted tests, parametrizations, or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-02`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_freeze_time_refusal.py` outputs confirming 0 failures and large wall-clock reduction (highlighting `test_5_3a` and `test_boundary_b`), plus `git diff tests/test_freeze_time_refusal.py` confirming zero deleted tests, subtests, or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/run_preflight.py::evaluate_queue_preflight --op return-none --format json -- -n auto -m "" tests/test_runner_preflight_fail_gates.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::enforce_freeze_time_refusal --op return-none --format json -- -n auto -m "" tests/test_freeze_time_refusal.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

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

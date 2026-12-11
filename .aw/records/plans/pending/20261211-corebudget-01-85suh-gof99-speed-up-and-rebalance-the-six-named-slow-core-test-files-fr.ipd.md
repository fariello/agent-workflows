---
id: 85suh-gof99
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/85suh-gof99.jsonl; use `aw show 85suh-gof99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Speed up and rebalance the six named slow core test files from backlog 90kuc-tit99

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Speed up and rebalance `pytest.mark.core` selection across the six slow core-tier test files named in open backlog item `90kuc-tit99` (`tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`) without deleting any test or weakening defect detection. This Implementation Plan Document (IPD) is Order 01 of plan Set `corebudget` (orchestrated by `71dum-mag86`) and runs in parallel with Order 02 (`59daw-jif56`) before Order 03 (`69xih-roh83`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Speed up and rebalance the six named slow core files

- [ ] E-01 Optimize and rebalance `tests/test_fixture_codemod.py` (26 core tests, measured at 10.14s serial / 12.01s worker-seconds at authoring). Replace `support.init_repo` calls inside `_stage_fixture_in_temp_repo` with `tests/support.py::clone_template_git_repo(..., with_commit=False)`, route non-process-boundary `_run_codemod` invocations in-process through `tools.fixture_codemod.main` (preserving at least one subprocess command-line interface (CLI) invocation test), and replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on fast representative rewrite, dry-run, and refusal invariants while leaving the remaining matrix tests in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All 26 tests in `tests/test_fixture_codemod.py` pass under `python3 -m pytest -m ""` with identical collected count, and `python3 -m pytest -m core tests/test_fixture_codemod.py` completes in under 1.0s serial.
  - Execution state: pending

- [ ] E-02 Optimize `tests/test_check_engine.py` (62 core tests, measured at 5.83s serial / 5.00s worker-seconds at authoring). Migrate both `subprocess.run` invocations of `agent_workflows.cli` inside `CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` onto `tests/support.py::run_cli_inproc` while keeping every `--json` and `--agent --verbose` assertion unchanged. Audit `CollisionTests.test_one_pass_reports_exactly_the_collisions_present` and other > 0.5s methods in `tests/test_check_engine.py`; eliminate redundant fixture setup or move only heavy multi-tree exhaustive sweep tests off `core` (by replacing module-level `pytestmark = pytest.mark.core` with class/method `@pytest.mark.core` on fast rule-engine invariants) while keeping every rule in `agent_workflows/check_engine.py` covered under `core` and deleting zero tests.
  - Depends on: none
  - Expected outcome: All 62 tests in `tests/test_check_engine.py` pass under `python3 -m pytest -m ""` with identical collected count, `CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` runs in under 0.25s serial, and `python3 -m pytest -m core tests/test_check_engine.py` shows a measurable serial wall-time reduction.
  - Execution state: pending

- [ ] E-03 Optimize and rebalance `tests/test_kiro_runipd.py` (27 core tests, measured at 13.48s serial / 12.71s worker-seconds at authoring) and `tests/test_runner_queue_binding.py` (20 core tests, measured at 3.83s serial / 3.37s worker-seconds at authoring). Replace raw `_init_git_repo` subprocess loops (`git init` plus `git config` plus initial commit) in both files with `tests/support.py::clone_template_git_repo` (adding `.gitignore` and committing only where required by assertions). Replace blanket module-level `pytestmark = pytest.mark.core` in both files with targeted per-test `@pytest.mark.core` on fast host-binding, qualification, capability, redaction, and cross-host resume invariants (preserving `agent_workflows/runners/kiro.py` and `agent_workflows/runner_shared.py` core coverage and declared `aw kiro` command leaves), leaving heavy multi-lane fake-CLI subprocess end-to-end tests in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_kiro_runipd.py` and `tests/test_runner_queue_binding.py` pass under `python3 -m pytest -m ""` with identical collected counts, and combined `-m core` serial runtime across both files drops from 17.31s to under 2.5s.
  - Execution state: pending

- [ ] E-04 Optimize and rebalance `tests/test_companion_runner_integration.py` (7 core tests via class-level `@pytest.mark.core` on `TestCompanionRunnerBugFixes`, measured at 4.54s serial / 4.36s worker-seconds at authoring) and `tests/test_attributable_typecheck.py` (5 core tests, measured at 2.71s serial / 2.98s worker-seconds at authoring). In `tests/test_companion_runner_integration.py`, migrate base repository initialization from raw `init_repo` plus initial commit onto `tests/support.py::clone_template_git_repo`, and move `@pytest.mark.core` from the full `TestCompanionRunnerBugFixes` class onto fast behavioral invariants (`test_read_zero_work_evidence_preserves_bool_dirty_without_type_error` and one focused companion-routing invariant), leaving multi-worktree subprocess integration tests in the thorough tier. In `tests/test_attributable_typecheck.py`, migrate `_RepoCase.setUp`'s raw `git init` and `git config` spawns onto `tests/support.py::clone_template_git_repo(..., with_commit=False)` and retain `@pytest.mark.core` on the fast non-mypy tests (`FlagSurfaceTests`, `test_review_only_queue_is_not_gated`, `test_an_unavailable_checker_warns_and_proceeds`) plus at most one minimal mypy smoke test while leaving the multi-commit real-mypy matrix in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_companion_runner_integration.py` and `tests/test_attributable_typecheck.py` pass under `python3 -m pytest -m ""` with identical collected counts, and combined `-m core` serial runtime across both files drops from 7.25s to under 2.0s.
  - Execution state: pending

### Task group 2: Commit edits and prove unchanged defect detection

- [ ] E-05 Commit the completed `E-01` through `E-04` edits across all six declared `scope_paths` via `aw commit 85suh-gof99 -- <paths>` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree). Then run `tools/mutation_probe.py` against two representative production functions exercised by the modified suites: `agent_workflows/check_engine.py::check_collisions` and `agent_workflows/typecheck_gate.py::compare_trees`. Also run `python3 -m mypy agent_workflows` and confirm 0 issues.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Both `tools/mutation_probe.py` runs probe the post-`E-04` committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `baseline_failing: 0` and `verdict: "killed"`, and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Backlog item `90kuc-tit99` names six slow core-tier files outside Set `testeff` Orders 01 through 03: `tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`. Measured serially at authoring (`python3 -m pytest -m core -o addopts="" -p no:xdist`), these six files execute 147 core tests in 40.53s combined pytest time (40.43 worker-seconds across >= 0.05s phases in a 6-worker core run).
- `tests/support.py::clone_template_git_repo` (delivered by executed plan `49sem-geh94`) clones a process-private, `clean_git_env()`-safe template git repository via `shutil.copytree` with zero per-test git spawns, preserving `tests.git_config_guard` isolation.
- `tests/support.py::run_cli_inproc` (delivered by executed plan `49sem-geh94`) executes `agent_workflows.cli` in-process while saving and restoring `os.environ`, `os.getcwd()`, `sys.argv`, and `sys.stdin`.
- `tests/test_attributable_typecheck.py` already documents the repository's per-test `@pytest.mark.core` convention for heavy integration suites: keep fast behavioral invariants in the core tier and leave multi-subprocess or real-mypy matrices in the thorough tier (`make test-all`, `aw suite --thorough`, and explicit-path `python3 -m pytest tests/<file>.py`), deleting zero tests.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so `E-01` through `E-04` edits must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance / QA | `tests/test_fixture_codemod.py` carries module-level `pytestmark = pytest.mark.core` across all 26 tests of a dev-only tool (`tools/fixture_codemod.py`) and spawns a fresh Python subprocess (`_run_codemod`) and `support.init_repo` per test, spending 10.14s serial (12.01 worker-seconds). |
| F-02 | Medium | Low | Performance / QA | `tests/test_check_engine.py::CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` spawns two Python CLI subprocesses (`subprocess.run`) instead of using `tests/support.py::run_cli_inproc`, contributing 1.12s of avoidable subprocess startup inside a 5.83s core module. |
| F-03 | High | Low | Performance / QA | `tests/test_kiro_runipd.py` (13.48s serial) and `tests/test_runner_queue_binding.py` (3.83s serial) carry blanket module-level `pytestmark = pytest.mark.core` across multi-lane fake-CLI subprocess end-to-end tests and run raw `_init_git_repo` subprocess loops (`git init`, `git config`, `git commit`) per test instead of `tests/support.py::clone_template_git_repo`. |
| F-04 | Medium | Low | Performance / QA | `tests/test_companion_runner_integration.py` marks the entire `TestCompanionRunnerBugFixes` class `@pytest.mark.core` (7 multi-subprocess git-worktree tests, 4.54s serial), and `tests/test_attributable_typecheck.py` spawns raw `git init` and `git config` calls in `_RepoCase.setUp` while running two real `mypy` subprocess tests under `@pytest.mark.core` (2.71s serial). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Optimize & rebalance test_fixture_codemod.py"] --> E5["E-05: Commit, run tools/mutation_probe.py & mypy"]
    E2["E-02: Migrate check_engine CLI subprocesses to run_cli_inproc"] --> E5
    E3["E-03: Migrate git setup & rebalance test_kiro_runipd + test_runner_queue_binding"] --> E5
    E4["E-04: Migrate git setup & rebalance test_companion_runner_integration + test_attributable_typecheck"] --> E5
```

1. **`tests/test_fixture_codemod.py` (Remediation Risk: Low):** Switch `_stage_fixture_in_temp_repo` to `tests/support.py::clone_template_git_repo(..., with_commit=False)`, run non-boundary `_run_codemod` calls in-process via `tools.fixture_codemod.main` (preserving at least one subprocess CLI smoke test), and convert module-level `pytestmark = pytest.mark.core` to targeted per-test `@pytest.mark.core` on fast rewrite, dry-run, and refusal invariants.
2. **`tests/test_check_engine.py` (Remediation Risk: Low):** Replace both `subprocess.run` CLI calls in `CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` with `tests/support.py::run_cli_inproc` and trim any remaining > 0.5s core-tier overhead without weakening `agent_workflows/check_engine.py` rule coverage.
3. **`tests/test_kiro_runipd.py` and `tests/test_runner_queue_binding.py` (Remediation Risk: Low):** Replace raw `_init_git_repo` subprocess loops with `tests/support.py::clone_template_git_repo` and convert module-level `pytestmark = pytest.mark.core` to targeted per-test `@pytest.mark.core` on fast host-binding, qualification, capability, redaction, and resume invariants while keeping full multi-lane end-to-end tests in the thorough tier.
4. **`tests/test_companion_runner_integration.py` and `tests/test_attributable_typecheck.py` (Remediation Risk: Low):** Replace raw git-init setup loops with `tests/support.py::clone_template_git_repo`, move `@pytest.mark.core` from the full `TestCompanionRunnerBugFixes` class onto fast behavioral invariants, and narrow `tests/test_attributable_typecheck.py`'s `@pytest.mark.core` marks to fast non-mypy checks plus at most one minimal mypy smoke test.
5. **Commit and detection proof (Remediation Risk: Low):** Commit the six modified test files via `aw commit 85suh-gof99 -- <paths>`, run post-commit `tools/mutation_probe.py` on `agent_workflows/check_engine.py::check_collisions` and `agent_workflows/typecheck_gate.py::compare_trees`, and verify `python3 -m mypy agent_workflows` exits 0.

## Deferred / out of scope (with reason)

- Top subprocess-heavy CLI and runner core suites outside the six files named in `90kuc-tit99` (`tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_generators_writing_standard_pointer.py`): owned by sibling Order 02 (`59daw-jif56`).
  - Carrier: 59daw-jif56
- Whole-core composition rebalancing under `tests.tools.core_measure` and `tests.tools.leaf_probe` gates to reach under 25s warm wall time: owned by sibling Order 03 (`69xih-roh83`).
  - Carrier: 69xih-roh83
- Documentation alignment (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`) and whole-Set bare `python3 -m pytest` verification under the 30.00s budget: owned by sibling Order 04 (`47fes-tid84`).
  - Carrier: 47fes-tid84

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the exact 6 test files named in backlog item `90kuc-tit99` (under the 8-path `IPD-Z603` bound), strictly disjoint from parallel sibling Order 02 (`59daw-jif56`) and pending Set `testeff2`.
- Under-scope: none. Every named file in `90kuc-tit99` is optimized and rebalanced with zero deleted tests and post-commit mutation-probe proof; whole-core coverage verification and documentation alignment are owned by Orders 03 (`69xih-roh83`) and 04 (`47fes-tid84`).

## Required tests / validation

- Before and after `python3 -m pytest -m core -o addopts="" -p no:xdist` timings for each of the six files confirming measurable core-tier wall-time reduction.
- `python3 -m pytest -m ""` across all six files confirming 0 failures and identical total collected test count (zero tests deleted).
- Two post-commit `tools/mutation_probe.py` JSON runs on `agent_workflows/check_engine.py::check_collisions` and `agent_workflows/typecheck_gate.py::compare_trees` confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: test fixture optimization and per-test `pytest.mark.core` rebalancing across six test files only; core-tier authoring and `aw suite` documentation alignment is owned by Order 04 (`47fes-tid84`).

## Open questions

No open questions. Backlog `90kuc-tit99`, executed plan `22bek-doq45` (core-tier 30s contract), executed plan `49sem-geh94` (shared `run_cli_inproc` and `clone_template_git_repo` helpers), and `tests/test_attributable_typecheck.py`'s per-test `core` marker pattern establish the target files, helpers, zero-deletion invariant, and mutation-probe requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" tests/test_fixture_codemod.py` showing all 26 tests (re-derived count unchanged) pass with 0 failures and (2) before and after `python3 -m pytest -m core tests/test_fixture_codemod.py -o addopts="" -p no:xdist --durations=5` showing the rebalanced core subset passes in `< 1.0s` serial (down from `10.14s`).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" tests/test_check_engine.py` showing all 62 tests (re-derived count unchanged) pass with 0 failures, (2) `python3 -m pytest tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist` showing pass in `< 0.25s`, and (3) before and after `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5` confirming reduced serial wall time.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py` showing 0 failures and unchanged total collected test counts and (2) before and after `python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=10` showing combined core runtime `< 2.5s` serial (down from `17.31s`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" tests/test_companion_runner_integration.py tests/test_attributable_typecheck.py` showing 0 failures and unchanged total collected test counts and (2) before and after `python3 -m pytest -m core tests/test_companion_runner_integration.py tests/test_attributable_typecheck.py -o addopts="" -p no:xdist --durations=10` showing combined core runtime `< 2.0s` serial (down from `7.25s`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, actual JSON outputs of `python3 tools/mutation_probe.py agent_workflows/check_engine.py::check_collisions --op return-none --format json -- -m "" tests/test_check_engine.py` and `python3 tools/mutation_probe.py agent_workflows/typecheck_gate.py::compare_trees --op return-none --format json -- -m "" tests/test_attributable_typecheck.py` showing `"head"` matching that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 85suh-gof99 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_fixture_codemod.py`, `tests/test_check_engine.py`, `tests/test_companion_runner_integration.py`, `tests/test_attributable_typecheck.py`, `tests/test_runner_queue_binding.py`, and `tests/test_kiro_runipd.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 85suh-gof99 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 85suh-gof99 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

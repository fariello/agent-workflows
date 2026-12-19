---
id: 59daw-jif56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/59daw-jif56.jsonl; use `aw show 59daw-jif56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Speed up and rebalance top subprocess-heavy CLI and runner core suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Speed up and rebalance `pytest.mark.core` selection across the eight heaviest remaining subprocess-driven command-line interface (CLI) and runner core test files measured in the core-tier profile (`tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_generators_writing_standard_pointer.py`, totaling 89.07 worker-seconds on 6 workers) without deleting any test or weakening defect detection. This Implementation Plan Document (IPD) is Order 02 of plan Set `corebudget` (orchestrated by `71dum-mag86`), implementing `graduated` backlog item `90kuc-tit99` in parallel with Order 01 (`85suh-gof99`) before Order 03 (`69xih-roh83`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Speed up and rebalance top CLI and runner core suites

- [x] E-01 Optimize and rebalance `tests/test_notify_cli.py` (16.37 worker-seconds at authoring, #1 slowest core file) and `tests/test_generators_writing_standard_pointer.py` (4.24 worker-seconds at authoring, 4 tests at authoring). In `tests/test_notify_cli.py`, migrate non-pseudo-terminal (non-PTY) and non-signal `_run_cli_subprocess` calls onto `tests/support.py::run_cli_inproc` (passing `["notify", *argv]`, `cwd`, `env`, and `input=stdin_data`; see `## Proposed changes` item 1), and replace module-level `pytestmark = pytest.mark.core` with targeted per-test `@pytest.mark.core` covering fast behavioral checks for every `aw notify` leaf (including `test_docs_notifications_command_lines_parse` for `aw notify listen` argument parsing and `test_setup_telegram_refuses_non_tty`) while leaving real `pty.fork`, `SIGTERM`, and foreground-listener subprocess tests intact in the thorough tier. In `tests/test_generators_writing_standard_pointer.py`, replace `init_repo` plus initial commit with `tests/support.py::clone_template_git_repo` and replace `run_cli` subprocess calls with `tests/support.py::run_cli_inproc`, keeping every pointer test fast in `core` (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_notify_cli.py` and `tests/test_generators_writing_standard_pointer.py` pass under `python3 -m pytest -m ""` with 0 failures and matching re-derived before-and-after collected test counts, and combined `-m core` serial runtime across both files drops to under 2.0s.
  - Execution state: performed

- [x] E-02 Optimize and rebalance `tests/test_runner_verified_split.py` (15.71 worker-seconds, #2 slowest), `tests/test_runner_preflight_fail_gates.py` (14.45 worker-seconds, #3 slowest, including one unlisted > 2s test), and `tests/test_multi_from_backlog_cli_and_runner.py` (6.95 worker-seconds, #10 slowest). In `tests/test_multi_from_backlog_cli_and_runner.py`, replace `_init_repo`'s raw `git init` and `git config` subprocess calls with `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` before committing `.aw/config/project.json` and `README.md` (`tests/test_runner_verified_split.py` and `tests/test_runner_preflight_fail_gates.py` already reuse `tests/repo_template.py::copy_template_repo`). Replace blanket module-level `pytestmark = pytest.mark.core` in all three files with targeted per-test `@pytest.mark.core` covering fast unit, refusal, parser, and single-host behavioral invariants while leaving heavy multi-host worktree integration matrices in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests across the three files pass under `python3 -m pytest -m ""` with 0 failures and matching re-derived before-and-after collected test counts, and combined `-m core` serial runtime across the three files drops to under 3.0s with 0 unlisted > 2s core tests.
  - Execution state: performed

- [x] E-03 Optimize and rebalance `tests/test_codex_runipd.py` (9.00 worker-seconds, #8 slowest, 20 collected tests across 16 test functions, including one unlisted > 2s stall-timeout test). Replace `_init_git_repo`'s raw `git init` and `git config` subprocess calls with `tests/support.py::clone_template_git_repo(repo_root, with_commit=False, branch="main")` before writing and committing `.gitignore`. Replace blanket module-level `pytestmark = pytest.mark.core` with targeted per-test `@pytest.mark.core` covering fast codex host-labels, capability, qualification refusal, redaction, event-rendering, and parser invariants (preserving `agent_workflows/runners/codex.py` core coverage and declared `aw codex` parser/entry-point paths), leaving multi-lane fake-codex subprocess end-to-end and stall-timeout tests in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_codex_runipd.py` pass under `python3 -m pytest -m ""` with 0 failures and matching re-derived before-and-after collected test count, and `python3 -m pytest -m core tests/test_codex_runipd.py -o addopts="" -p no:xdist` finishes in under 1.5s serial with 0 unlisted > 2s core tests.
  - Execution state: performed

- [x] E-04 Rebalance `tests/test_runner_shared.py` (13.45 worker-seconds, #4 slowest, 150 core tests at authoring) and `tests/test_core_tier_selection.py` (8.90 worker-seconds, #9 slowest, 14 collected tests spawning nested `pytest` subprocesses). In `tests/test_runner_shared.py`, profile per-test durations, replace module-level `pytestmark = pytest.mark.core` with class/method `@pytest.mark.core` on fast in-process contract and policy classes, and leave > 0.5s multi-subprocess git-worktree integration tests (see `## Proposed changes` item 4) in the thorough tier. In `tests/test_core_tier_selection.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on the three core selection and budget-enforcement smoke checks, leaving the remaining nested-`pytest` edge-case and `suite_cache.run_full_suite` slot-contention matrix tests in the thorough tier (zero tests deleted).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_runner_shared.py` and `tests/test_core_tier_selection.py` pass under `python3 -m pytest -m ""` with 0 failures and matching re-derived before-and-after collected test counts, and combined `-m core` serial runtime across both files drops to under 4.5s.
  - Execution state: performed

### Task group 2: Commit edits and prove unchanged defect detection

- [x] E-05 Commit the completed `E-01` through `E-04` edits across all eight declared `scope_paths` via `aw commit 59daw-jif56 -- <paths>` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree). Then run `tools/mutation_probe.py` against two representative production functions exercised by the modified suites: `agent_workflows/notify/cli.py::run_status` and `agent_workflows/run_preflight.py::evaluate_queue_preflight`. Also run `python3 -m mypy agent_workflows` and confirm 0 issues.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Both `tools/mutation_probe.py` runs probe the post-`E-04` committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `baseline_failing: 0` and `verdict: "killed"`, and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- A 6-worker core-tier duration profile (`AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest --durations=0 --durations-min=0.05`) measured 4,717 core tests running in 80.03s wall time (358.60 worker-seconds across >= 0.05s phases in 200 files). The eight files in this plan account for 89.07 worker-seconds (24.8% of all >= 0.05s core time) and are strictly disjoint from Order 01 (`85suh-gof99`) and pending Set `testeff2`.
- `tests/test_runner_preflight_fail_gates.py::test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[agy]` (3.09s) and `tests/test_codex_runipd.py::TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding.test_stall_timeout_preserves_thread_id_and_recovers_on_retry` (2.14s) currently trigger `SLOW TESTS REPORT` unlisted warnings inside bare core runs.
- `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` (delivered by executed plan `49sem-geh94`) eliminate Python subprocess and git-init overhead without mutating host `.git/config` or process globals.
- `tests/tools/leaf_probe.py` tracks declared `aw` command leaves driven by core tests; fast in-process `aw notify`, `aw codex`, and generator invocations keep leaf coverage intact while moving heavy PTY, signal, and multi-host worktree matrices to the thorough tier.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so `E-01` through `E-04` edits must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Blocker | Low | Performance / QA | `tests/test_notify_cli.py` (#1 slowest core file at 16.37 worker-seconds) marks all 17 tests `core` and spawns Python CLI subprocesses and `pty.fork` children even for deterministic `status`, `disable`, non-TTY `setup telegram` refusal, and webhook-config checks; `tests/test_generators_writing_standard_pointer.py` (4.24 worker-seconds) uses `run_cli` subprocesses instead of `run_cli_inproc`. |
| F-02 | Blocker | Low | Performance / QA | Three runner integration suites (`tests/test_runner_verified_split.py` 15.71s with `oc`/`agy` matrices, `tests/test_runner_preflight_fail_gates.py` 14.45s with `agy`/`oc`/`kiro` matrices, `tests/test_multi_from_backlog_cli_and_runner.py` 6.95s with raw `_init_repo` git spawns and `oc`/`agy` matrices) carry blanket module-level `pytestmark = pytest.mark.core`, spending 37.11 worker-seconds in bare core runs. |
| F-03 | High | Low | Performance / QA | `tests/test_codex_runipd.py` (9.00 worker-seconds) runs raw `_init_git_repo` subprocess loops across 14 callers and marks all 20 collected tests (16 test functions, mixing fast unit/parser checks with multi-lane fake-codex subprocess end-to-end and stall-timeout tests) `core` via module-level `pytestmark`. |
| F-04 | High | Low | Performance / QA | `tests/test_runner_shared.py` (13.45 worker-seconds across 150 tests) mixes fast pure-unit classes with heavy multi-subprocess git-worktree tests under one module-level `pytestmark`, and `tests/test_core_tier_selection.py` (8.90 worker-seconds across 14 collected tests) spawns nested `pytest` subprocesses for every test in the module under `core`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate & rebalance test_notify_cli + test_generators_writing_standard_pointer"] --> E5["E-05: Commit, run tools/mutation_probe.py & mypy"]
    E2["E-02: Migrate & rebalance verified_split, preflight_fail_gates, multi_from_backlog"] --> E5
    E3["E-03: Migrate & rebalance test_codex_runipd.py"] --> E5
    E4["E-04: Rebalance test_runner_shared + test_core_tier_selection"] --> E5
```

1. **`tests/test_notify_cli.py` and `tests/test_generators_writing_standard_pointer.py` (Remediation Risk: Low):** In `tests/test_notify_cli.py`, route non-PTY `_run_cli_subprocess` calls (`test_setup_telegram_refuses_non_tty`, `test_setup_webhook_*`, `test_setup_command_lifecycle`, `test_status_*`, `test_disable_and_env_protection`, `test_notify_test_webhook_*`) through `tests/support.py::run_cli_inproc(["notify", *argv], cwd=cwd or REPO_ROOT, env=env, input=stdin_data)` and keep fast behavioral checks for every `aw notify` leaf (`status`, `disable`, `test`, `setup`, plus `test_docs_notifications_command_lines_parse` covering `aw notify listen` argument parsing via `docs/notifications.md`) in `core` while leaving `pty.fork` setup tests and `test_listen_lifecycle_and_answering` intact in the thorough tier. In `tests/test_generators_writing_standard_pointer.py`, switch `repo` fixture setup to `tests/support.py::clone_template_git_repo` and CLI calls to `tests/support.py::run_cli_inproc`.
2. **`tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, and `tests/test_multi_from_backlog_cli_and_runner.py` (Remediation Risk: Low):** Replace raw `git init`/`git config` calls in `tests/test_multi_from_backlog_cli_and_runner.py::_init_repo` with `tests/support.py::clone_template_git_repo(repo, with_commit=False, branch="main")` before committing `.aw/config/project.json` and `README.md` (`test_runner_verified_split.py` and `test_runner_preflight_fail_gates.py` already use `tests/repo_template.py::copy_template_repo`), and switch module-level `pytestmark = pytest.mark.core` in all three files to per-test `@pytest.mark.core` on fast unit, refusal, parser, viewer/dashboard/analytics, and single-host behavioral invariants.
3. **`tests/test_codex_runipd.py` (Remediation Risk: Low):** Replace raw `git init`/`git config` calls in `_init_git_repo` with `tests/support.py::clone_template_git_repo(repo_root, with_commit=False, branch="main")` before writing and committing `.gitignore`, and switch module-level `pytestmark = pytest.mark.core` to per-test `@pytest.mark.core` on fast host-labels, parser, event-rendering, capability, qualification refusal, and redaction invariants while keeping multi-lane fake-codex end-to-end and stall-timeout tests in the thorough tier.
4. **`tests/test_runner_shared.py` and `tests/test_core_tier_selection.py` (Remediation Risk: Low):** In `tests/test_runner_shared.py`, replace module-level `pytestmark = pytest.mark.core` with class/method `@pytest.mark.core` on fast in-process classes, leaving > 0.5s multi-subprocess git-worktree integration tests (including `VerificationPolarityTests.test_verification_polarity_matrix_and_agreement`, `VerificationChainFrozenStateTests`, and `IntegrationDeferralLadderTests.test_retry_incomplete_and_dispatch_reaches_ladder`) in the thorough tier. In `tests/test_core_tier_selection.py`, replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on `test_bare_run_selects_core_only`, `test_budget_exceeded_enforced_fails`, and `test_budget_exceeded_enforce_zero_warns`, leaving the remaining 5 nested-`pytest` edge-case/load-average tests and 6 `suite_cache.run_full_suite` slot-contention tests in the thorough tier.
5. **Commit and detection proof (Remediation Risk: Low):** Commit all eight modified test files via `aw commit 59daw-jif56 -- <paths>`, run post-commit `tools/mutation_probe.py` against `agent_workflows/notify/cli.py::run_status` and `agent_workflows/run_preflight.py::evaluate_queue_preflight`, and confirm `python3 -m mypy agent_workflows` reports 0 issues.

## Deferred / out of scope (with reason)

- The six slow core files explicitly named in `90kuc-tit99`: owned by parallel sibling Order 01 (`85suh-gof99`).
  - Carrier: 85suh-gof99
- Remaining core-tier composition rebalancing and live-repo scan isolation across other `tests/test_*.py` modules under `tests.tools.core_measure` and `tests.tools.leaf_probe` gates: owned by Order 03 (`69xih-roh83`).
  - Carrier: 69xih-roh83
- Documentation alignment (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`), pruning newly fast or thorough-moved entries in `tests/slow_allowlist.txt`, and whole-Set bare `python3 -m pytest` verification under the 30.00s budget: owned by Order 04 (`47fes-tid84`).
  - Carrier: 47fes-tid84

## Scope check

- Over-scope: none. Declared `scope_paths` contain exactly 8 files (at the `IPD-Z603` bound), strictly disjoint from parallel sibling Order 01 (`85suh-gof99`) and pending Set `testeff2`.
- Under-scope: none. Covers 89.07 worker-seconds of the top core-tier bottlenecks with zero deleted tests and post-commit mutation-probe proof; remaining modules and whole-core coverage gates are owned by Order 03 (`69xih-roh83`).

## Required tests / validation

- Before and after `python3 -m pytest -m core -o addopts="" -p no:xdist` timings across all eight files confirming measurable core-tier wall-time reduction.
- `python3 -m pytest -m ""` across all eight files confirming 0 failures and identical total collected test counts (zero tests deleted).
- Two post-commit `tools/mutation_probe.py` JSON runs on `agent_workflows/notify/cli.py::run_status` and `agent_workflows/run_preflight.py::evaluate_queue_preflight` confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: test fixture optimization and per-test `pytest.mark.core` rebalancing across eight test files only; core-tier authoring and `aw suite` documentation alignment is owned by Order 04 (`47fes-tid84`).

## Open questions

No open questions. Backlog `90kuc-tit99`, executed plan `22bek-doq45` (core-tier 30s contract), executed plan `49sem-geh94` (shared `run_cli_inproc` and `clone_template_git_repo` helpers), and `tests/test_attributable_typecheck.py`'s per-test `core` marker pattern establish the optimization helpers, zero-deletion invariant, and mutation-probe requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs of (1) before and after `python3 -m pytest -m "" tests/test_notify_cli.py tests/test_generators_writing_standard_pointer.py` showing 0 failures and matching re-derived collected and passed test counts (zero tests deleted) and (2) before and after `python3 -m pytest -m core tests/test_notify_cli.py tests/test_generators_writing_standard_pointer.py -o addopts="" -p no:xdist --durations=10` showing combined core runtime `< 2.0s` serial while retaining all `aw notify` leaf checks and all writing-standard pointer checks in `core`.
  - Observed evidence:
    - Before `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `21 passed, 5 warnings in 6.76s`.
    - After `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `21 passed, 9 warnings in 5.46s` (21/21 matched; 0 deleted).
    - Before `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 21 items`, slowest `3.23s test_listen_lifecycle_and_answering`, `1.15s test_ipd_scaffold_child_writing_standard_pointer`, `1.11s test_setup_webhook_ntfy_and_stdin`, `21 passed, 5 warnings in 20.10s`.
    - After `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 21 items / 6 deselected / 15 selected`, `0 unlisted slow tests`, slowest `0.13s test_ipd_scaffold_child_writing_standard_pointer`, `0.13s test_ipd_scaffold_orchestrator_writing_standard_pointer`, `0.09s test_specs_new_writing_standard_pointer`, `0.08s test_backlog_new_writing_standard_pointer`, `0.07s test_setup_command_lifecycle`, `0.05s test_docs_notifications_command_lines_parse`, `0.04s test_setup_webhook_aw_and_text`, `0.03s test_setup_webhook_ntfy_and_stdin`, `0.02s test_setup_webhook_500_failure`, `15 passed, 6 deselected, 4 warnings in 1.32s` (`< 2.0s`).
    - Core `leaf_probe` check: `notify missing: []` (all 7 `aw notify` leaves driven: `notify disable`, `notify listen`, `notify setup command`, `notify setup telegram`, `notify setup webhook`, `notify status`, `notify test`) plus all 4 writing-standard pointer tests in `core`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) before and after `python3 -m pytest -m "" tests/test_runner_verified_split.py tests/test_runner_preflight_fail_gates.py tests/test_multi_from_backlog_cli_and_runner.py` showing 0 failures and matching re-derived collected and passed test counts (zero tests deleted) and (2) before and after `python3 -m pytest -m core tests/test_runner_verified_split.py tests/test_runner_preflight_fail_gates.py tests/test_multi_from_backlog_cli_and_runner.py -o addopts="" -p no:xdist --durations=10` showing combined core runtime `< 3.0s` serial and `0 unlisted slow tests`.
  - Observed evidence:
    - Before `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `82 passed in 11.64s`.
    - After `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `82 passed in 9.46s` (82/82 matched; 0 deleted).
    - Before `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 82 items`, `0 unlisted slow tests`, slowest `1.40s test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings[agy]`, `1.29s ...[oc]`, `1.26s test_partial_then_complete_multi_id_close_without_double_close[agy]`, `82 passed in 39.86s`.
    - After `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 82 items / 67 deselected / 15 selected`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, slowest `0.26s test_scaffold_refuses_conflicts_and_invalid_tokens_before_allocation`, `0.22s test_category_c_clean_gated_bug_passes_initialize_run[agy]`, `0.19s test_item_local_refusal_dirty_orchestrator_refused_before_dispatch[oc]`, `15 passed, 67 deselected in 2.65s` (`< 3.0s`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs of (1) before and after `python3 -m pytest -m "" tests/test_codex_runipd.py` showing 0 failures and matching re-derived collected and passed test counts (zero tests deleted) and (2) before and after `python3 -m pytest -m core tests/test_codex_runipd.py -o addopts="" -p no:xdist --durations=10` showing core runtime `< 1.5s` serial and `0 unlisted slow tests`.
  - Observed evidence:
    - Before `-m ""`: `WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt: 2.40s test_stall_timeout_preserves_thread_id_and_recovers_on_retry` / `20 passed in 8.03s`.
    - After `-m ""`: `20 passed in 6.00s` (20/20 matched; 0 deleted).
    - Before `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 20 items`, `WARNING: 1 test(s) exceeded 2s ... 2.42s test_stall_timeout_preserves_thread_id_and_recovers_on_retry`, `20 passed in 11.70s`.
    - After `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 20 items / 12 deselected / 8 selected`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, slowest `0.39s test_bare_cli_launch_resolution_before_registry_registration`, `0.18s test_profile_and_verify_with_resolution_with_temp_registry_registration`, `0.10s test_driver_begin_and_driver_finalize_use_pinned_module_argv`, `0.08s test_openai_api_key_and_codex_access_token_redacted_everywhere`, `0.02s test_hardened_execution_profile_refusals_and_enforcement`, `8 passed, 12 deselected in 1.06s` (`< 1.5s`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs of (1) before and after `python3 -m pytest -m "" tests/test_runner_shared.py tests/test_core_tier_selection.py` showing 0 failures and matching re-derived collected and passed test counts (zero tests deleted) and (2) before and after `python3 -m pytest -m core tests/test_runner_shared.py tests/test_core_tier_selection.py -o addopts="" -p no:xdist --durations=10` showing combined core runtime `< 4.5s` serial.
  - Observed evidence:
    - Before `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `163 passed, 1 skipped in 7.19s` (164 collected).
    - After `-m ""`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `163 passed, 1 skipped in 6.84s` (164/164 collected, 163/163 passed, 1/1 skipped matched; 0 deleted).
    - Before `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 164 items`, `0 unlisted slow tests`, slowest `1.95s test_verification_polarity_matrix_and_agreement`, `1.68s test_verification_tiers_1_through_4_precedence`, `1.28s test_verification_tristate_and_provenance_recording`, `0.91s test_the_FOUR_LANE_incident_is_recovered_by_the_verb_with_no_agent_turn`, `163 passed, 1 skipped in 25.88s`.
    - After `-m core` serial (`-o addopts="" -p no:xdist --durations=10`): `collected 164 items / 86 deselected / 78 selected`, `0 unlisted slow tests`, slowest `0.48s test_budget_exceeded_enforced_fails`, `0.46s test_bare_run_selects_core_only`, `0.46s test_budget_exceeded_enforce_zero_warns`, `0.41s test_end_to_end_contradictory_refusal_leaves_no_run_dir_and_byte_identical_resume_state`, `78 passed, 86 deselected in 3.58s` (`< 4.5s`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, actual JSON outputs of `python3 tools/mutation_probe.py agent_workflows/notify/cli.py::run_status --op return-none --format json -- -m "" tests/test_notify_cli.py` and `python3 tools/mutation_probe.py agent_workflows/run_preflight.py::evaluate_queue_preflight --op return-none --format json -- -m "" tests/test_runner_preflight_fail_gates.py` showing `"head"` matching that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
    - Post-`E-04` `git rev-parse HEAD`: `44e43f76b2d18d1777efa616a99bf35439c98c35` (committed 8 declared `scope_paths` via `aw commit 59daw-jif56`).
    - `python3 tools/mutation_probe.py agent_workflows/notify/cli.py::run_status --op return-none --format json -- -m "" tests/test_notify_cli.py`:
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "44e43f76b2d18d1777efa616a99bf35439c98c35", "mutant_failing": 2, "newly_failing": ["tests.test_notify_cli::test_status_configured", "tests.test_notify_cli::test_status_unconfigured"], "newly_failing_total": 2, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_notify_cli.py"], "target": "agent_workflows/notify/cli.py::run_status", "verdict": "killed", "wall_s": 61.08}`
    - `python3 tools/mutation_probe.py agent_workflows/run_preflight.py::evaluate_queue_preflight --op return-none --format json -- -m "" tests/test_runner_preflight_fail_gates.py`:
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "44e43f76b2d18d1777efa616a99bf35439c98c35", "mutant_failing": 28, "newly_failing": ["tests.test_runner_preflight_fail_gates::test_category_c_clean_gated_bug_passes_initialize_run[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_gated_bug_passes_initialize_run[oc]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_open_feature_passes_and_reaches_launcher[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_clean_open_feature_passes_and_reaches_launcher[oc]", "tests.test_runner_preflight_fail_gates::test_category_c_to_review_ipd_with_uncarried_deferred_passes[agy]", "tests.test_runner_preflight_fail_gates::test_category_c_to_review_ipd_with_uncarried_deferred_passes[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_87hum_dez85_backlog_set[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_execute_ipd_uncarried_obligation[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_foreign_merge_head[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[kiro]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_prepare_only_backlog_set[oc]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_quarantined_ipd_execute[agy]", "tests.test_runner_preflight_fail_gates::test_freeze_time_refusal_quarantined_ipd_execute[kiro]"], "newly_failing_total": 28, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_runner_preflight_fail_gates.py"], "target": "agent_workflows/run_preflight.py::evaluate_queue_preflight", "verdict": "killed", "wall_s": 180.96}`
    - `python3 -m mypy agent_workflows`: `Success: no issues found in 244 source files` (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 59daw-jif56 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_notify_cli.py`, `tests/test_runner_verified_split.py`, `tests/test_runner_preflight_fail_gates.py`, `tests/test_runner_shared.py`, `tests/test_codex_runipd.py`, `tests/test_core_tier_selection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_generators_writing_standard_pointer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 59daw-jif56 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 59daw-jif56 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 31pup-tad57
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/31pup-tad57.jsonl; use `aw show 31pup-tad57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize and rebalance Kiro review-continuity and heavy synth core suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Optimize git fixture setup and rebalance `pytest.mark.core` selection across the three slow core-tier test files named in backlog item `15gez-jaw54` (`tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, and `tests/test_synth_loops_and_synthesis.py`) plus the two adjacent heavy `synth` core suites (`tests/test_synth_dispatch.py` and `tests/test_synth_state.py`) without deleting any test or weakening defect detection. This Implementation Plan Document (IPD) is Order 01 of plan Set `core-tier` (orchestrated by `15tat-kum15`) and precedes Order 02 (`90qik-bah81`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize and rebalance Kiro review-continuity and four heavy synth core files

- [x] E-01 Rebalance `tests/test_kiro_review_session_continuity.py` (6 tests, measured at 6.73s worker-seconds and ~5.9s serial at authoring). Re-derive the file's pre-edit collected test count before editing. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast behavioral invariants that avoid multi-turn worktree sweeps: `test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried` (covering unsafe retry refusals and `_is_kiro_session_unavailable`) and `test_non_isolated_set_session_reuses_run_sessions_scratch` (covering non-worktree session scratch continuity). Move the three multi-turn fake-Kiro queue-and-worktree tests (`test_review_sweep_continuation_reuses_creator_kiro_home`, `test_unavailable_review_session_recovers_in_fresh_session_and_continues`, and `test_unavailable_review_session_retry_failure_stops_loop_and_runs_next_review`) and `test_isolation_intact_execute_lanes_verifiers_containment_and_cross_worktree` to the thorough tier (matching `tests/test_kiro_runipd.py`), deleting zero tests. Add a brief module docstring note explaining the tier split.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_kiro_review_session_continuity.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 6 at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_kiro_review_session_continuity.py` passes the 2 selected core invariants with combined test call durations under 1.2s (deselecting the remaining thorough tests).
  - Execution state: performed

- [x] E-02 Optimize fixture creation and rebalance `tests/test_synth_freeze_and_reuse.py` (7 tests, measured at 2.61s worker-seconds at authoring). Re-derive the file's pre-edit collected test count before editing. Refactor `tests/test_synth_freeze_and_reuse.py::_init_repo` to copy a per-worker process-cached base repository initialized once via `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (with one initial fixture commit), registered via `tests/support.py::register_process_tempdir` with a `reset` callback clearing the module cache, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` instead of spawning raw `git init`, `git config`, `git add`, and `git commit` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_freeze.py`: `test_brief_source_validation_size_utf8_leaks_and_setid`, `test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts`, and `test_obligation_numbering_and_research_brief_rules`. Leave the remaining four heavier multi-commit reuse and packet tests (`test_packet_hashes_external_sources_source_scope_and_dirty_worktree`, `test_request_id_idempotency_conflict_and_set_busy`, `test_verify_resume_digests_and_from_run_reuse_generate`, and `test_from_run_on_capped_running_and_terminal_with_reuse_refine`) in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 7 at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_freeze_and_reuse.py` passes the 3 selected core invariants with combined test call durations under 0.6s (deselecting the remaining thorough tests).
  - Execution state: performed

- [x] E-03 Harden template caching and rebalance `tests/test_synth_loops_and_synthesis.py` (16 tests, measured at 5.78s worker-seconds at authoring). Re-derive the file's pre-edit collected test count before editing. Update `tests/test_synth_loops_and_synthesis.py::_get_template_repo` to initialize its per-worker base repository via `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (inheriting `commit.gpgsign=false`, `gc.auto=0`, and `maintenance.auto=false` before the single fixture commit) and register its temporary directory via `tests/support.py::register_process_tempdir` with a `reset` callback clearing `_TEMPLATE_REPO_CACHE` (removing raw `atexit.register` and unused `import atexit`). Update `tests/test_synth_loops_and_synthesis.py::_init_migrated_repo` to copy `tpl_repo` using `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast behavioral invariants covering both `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py`: `test_v01_failed_review_consumes_retry_not_iteration`, `test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary`, and `test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text`. Leave the remaining 13 multi-iteration refinement, oscillation, blind-synthesis, and thorough-verify tests in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 16 at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_loops_and_synthesis.py` passes the 3 selected core invariants with combined test call durations under 0.7s (deselecting the remaining thorough tests).
  - Execution state: performed

- [x] E-04 Optimize fixture creation and rebalance `tests/test_synth_dispatch.py` (14 tests, measured at 1.83s worker-seconds at authoring). Re-derive the file's pre-edit collected test count before editing. Refactor `tests/test_synth_dispatch.py::_init_git_repo` to copy a per-worker process-cached base git repository initialized once via `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (with one initial fixture commit), registered via `tests/support.py::register_process_tempdir` with a `reset` callback clearing the module cache, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` (returning the cached initial commit Secure Hash Algorithm (SHA)) instead of spawning raw `git init`, `git config`, `git add`, `git commit`, and `git rev-parse` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_dispatch.py`: `test_oc_permission_merge_and_agy_argv_guards_and_independence_labels`, `test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged`, and `test_cancel_request_stops_batch_between_dispatches`. Leave the remaining 11 heavier real-worktree, interrupt signal (SIGINT)-backoff, and retry-classification tests in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_dispatch.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 14 at authoring), and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_dispatch.py` passes the 3 selected core invariants with combined test call durations under 0.4s (deselecting the remaining thorough tests).
  - Execution state: performed

- [x] E-05 Optimize fixture creation and rebalance `tests/test_synth_state.py` (7 tests, measured at 1.76s worker-seconds at authoring), then run lane-wide verification across all five modified files. Re-derive the file's pre-edit collected test count before editing. Refactor `tests/test_synth_state.py::_init_repo` to copy a per-worker process-cached base repository initialized once via `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (with one initial fixture commit), registered via `tests/support.py::register_process_tempdir` with a `reset` callback clearing the module cache, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` instead of spawning raw `git init`, `git config`, `git add`, and `git commit` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_state.py`: `test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer`, `test_hash_chained_event_log_replay_and_fail_closed_tampering`, and `test_run_selector_resolution_and_doc_in_run_scoping`. Leave the remaining four heavier cross-process lock, multi-record publishing, and Set-date tests in the thorough tier, deleting zero tests. After completing `E-01` through `E-05`, run: (1) `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`; (2) an isolated-`TMPDIR` pytest subprocess executing `-m core` across the four modified `synth` test files (`--basetemp` outside `TMPDIR`) asserting zero leaked entries remain in `TMPDIR` on exit; (3) `python3 -m mypy agent_workflows`; and (4) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (recording host CPU count, 1-minute load average, and wall time).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_state.py` passes with 0 failures and at least the re-derived pre-edit collected test count (zero deleted tests; 7 at authoring), `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_state.py` passes the 3 selected core invariants with combined test call durations under 0.4s (deselecting the remaining thorough tests), `test_process_tempdir_registry_cleans_and_resets_templates` passes, the isolated-`TMPDIR` subprocess over all four `synth` test files exits 0 with 0 leaked `TMPDIR` entries, `python3 -m mypy agent_workflows` exits 0 with 0 issues, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` passes with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `CONTRIBUTING.md#Core-tier marker authoring` instructs authors to assign module-level `pytestmark = pytest.mark.core` only to fast, in-process pure-unit modules. Heavy suites that spawn subprocesses, exercise multi-host runners, or create git worktrees must use per-test `@pytest.mark.core` on 1 to 3 fast behavioral invariants (matching `tests/test_kiro_runipd.py`, `tests/test_attributable_typecheck.py`, `tests/test_synth_cli_and_protocol.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_finalize.py`), keeping heavy integration scenarios in the thorough tier (`make test-all` / `aw suite --thorough`).
- `conftest.py::pytest_sessionfinish` enforces a 30.00s core wall-time budget on bare `python3 -m pytest` runs when the host has 12 or more central processing units (CPUs) and 1-minute load average does not exceed the CPU count. Executed Set `corebudget` (`71dum-mag86`, `69xih-roh83`) brought bare `python3 -m pytest` to 20.12s warm median (3,604 core tests) on 2026-12-11.
- Measured at authoring on a 12-CPU host (1-minute load average 5.06): bare `python3 -m pytest` ran 4,019 core tests in 32.05s (`79.40s` total `>= 0.05s` worker-seconds across 152 files). The five files in this plan account for 18.71s of those 79.40s worker-seconds (23.6%), including the top four slowest individual core tests (`tests/test_kiro_review_session_continuity.py` at 1.98s, 1.60s, and 1.14s, and `tests/test_synth_freeze_and_reuse.py` at 1.16s).
- `tests/support.py::clone_template_git_repo` and `tests/support.py::register_process_tempdir` are the canonical helpers for eliminating repeated `git init`/`git commit` subprocess overhead while guaranteeing clean worker teardown under `conftest.py::pytest_unconfigure` and `tests/test_tmp_inode_cleanup.py`.
- Tests must assert observable behavior and outcomes only (`GUIDING_PRINCIPLES.md` P16, `GEMINI.md` Rule 6): zero `inspect`, `ast`, or source-code-reading assertions, and zero deleted or skipped tests.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance / Quality Assurance (QA) | `tests/test_kiro_review_session_continuity.py` carries blanket module-level `pytestmark = pytest.mark.core` across six fake-Kiro command-line interface (CLI) and git-worktree tests totaling 6.73s worker-seconds, placing three tests in the top five slowest core tests (1.98s, 1.60s, 1.14s) even though `tests/test_kiro_runipd.py` already confines multi-turn fake-CLI queue runs to the thorough tier. |
| F-02 | High | Low | Performance / QA | `tests/test_synth_loops_and_synthesis.py` carries blanket module-level `pytestmark = pytest.mark.core` across 16 multi-stage refinement and synthesis loop tests totaling 5.78s worker-seconds, and registers `_TEMPLATE_REPO_CACHE` with raw `atexit.register` instead of `tests/support.py::register_process_tempdir`. |
| F-03 | Medium | Low | Performance / QA | `tests/test_synth_freeze_and_reuse.py` (2.61s), `tests/test_synth_dispatch.py` (1.83s), and `tests/test_synth_state.py` (1.76s) each carry blanket module-level `pytestmark = pytest.mark.core` and spawn 5 to 6 raw `git` subprocesses (`git init`, `git config`, `git add`, `git commit`) inside every test function instead of cloning a process-cached template repository via `tests/support.py::clone_template_git_repo`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Rebalance test_kiro_review_session_continuity.py (2 core invariants)"] --> E5["E-05: Cache git template & rebalance test_synth_state.py (3 core invariants), then run lane-wide checks"]
    E2["E-02: Cache git template & rebalance test_synth_freeze_and_reuse.py (3 core invariants)"] --> E5
    E3["E-03: Harden template cache & rebalance test_synth_loops_and_synthesis.py (3 core invariants)"] --> E5
    E4["E-04: Cache git template & rebalance test_synth_dispatch.py (3 core invariants)"] --> E5
    E5 --> V{"All 5 files pass -o addopts='' with zero deleted tests, fast -m core --durations=0 calls, clean isolated TMPDIR, mypy, and core pytest?"}
    V -->|Yes| Gate["Hand off to Order 02 (90qik-bah81)"]
    V -->|No| Fix["Fix failing test, template cleanup, or fast @pytest.mark.core mark"]
    Fix --> V
```

1. **`tests/test_kiro_review_session_continuity.py` (Remediation Risk: Low):** Remove module-level `pytestmark = pytest.mark.core`, apply `@pytest.mark.core` to `test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried` and `test_non_isolated_set_session_reuses_run_sessions_scratch`, and document the tier split in the module docstring. Keep all tests passing under `-o addopts=""` with zero deletions.
2. **`tests/test_synth_freeze_and_reuse.py` (Remediation Risk: Low):** Add a per-worker cached base repository helper initialized with `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (single fixture commit), registered via `tests/support.py::register_process_tempdir` with a cache-clearing `reset` callback, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` from `_init_repo`; remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_brief_source_validation_size_utf8_leaks_and_setid`, `test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts`, and `test_obligation_numbering_and_research_brief_rules`.
3. **`tests/test_synth_loops_and_synthesis.py` (Remediation Risk: Low):** Update `_get_template_repo` to initialize its base repo via `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` and register `_TEMPLATE_REPO_CACHE` via `tests/support.py::register_process_tempdir` with a cache-clearing `reset` callback (removing raw `atexit.register` and unused `import atexit`), update `_init_migrated_repo`'s `shutil.copytree` call to ignore transient git lock files, remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_v01_failed_review_consumes_retry_not_iteration`, `test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary`, and `test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text`.
4. **`tests/test_synth_dispatch.py` (Remediation Risk: Low):** Add a per-worker cached base git repository helper initialized with `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (single fixture commit), registered via `tests/support.py::register_process_tempdir` with a cache-clearing `reset` callback, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` for `_init_git_repo` (returning the cached commit SHA); remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_oc_permission_merge_and_agy_argv_guards_and_independence_labels`, `test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged`, and `test_cancel_request_stops_batch_between_dispatches`.
5. **`tests/test_synth_state.py` (Remediation Risk: Low):** Add a per-worker cached base git repository helper initialized with `tests/support.py::clone_template_git_repo(..., with_commit=False, branch="main")` (single fixture commit), registered via `tests/support.py::register_process_tempdir` with a cache-clearing `reset` callback, and copied with `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` for `_init_repo`; remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer`, `test_hash_chained_event_log_replay_and_fail_closed_tampering`, and `test_run_selector_resolution_and_doc_in_run_scoping`.

## Deferred / out of scope (with reason)

- Rebalancing the six remaining top slow core suites (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) and executing combined-HEAD `tests.tools.core_measure`, `tests.tools.leaf_probe`, and 3x bare `python3 -m pytest` `< 25.0s` headroom verification: owned by Order 02 (`90qik-bah81`).
  - Carrier: 90qik-bah81
- Modifying `conftest.py`'s 30.00s budget threshold or weakening load-average enforcement: explicitly out of scope; backlog `15gez-jaw54` reclaims wall-time headroom below the existing 30.00s ceiling rather than raising the budget.
  - Carrier-Declined: backlog 15gez-jaw54 explicitly targets trimming and rebalancing slow core tests to stay below the existing 30.00s budget without raising the threshold.

## Scope check

- Over-scope: none. Edits are restricted strictly to the five declared test files under `tests/`; no production code under `agent_workflows/` is modified and zero tests are deleted.
- Under-scope: none. All three files explicitly named in backlog `15gez-jaw54` plus the two adjacent heavy `synth` files with raw per-test `git init` and blanket `core` markers are covered here; remaining heavy suites and whole-Set coverage/leaf/headroom gates are owned by Order 02 (`90qik-bah81`).

## Required tests / validation

- Per-file full (`-o addopts=""`) and core-only (`-o addopts="" -m core --durations=0`) runs on all five modified files confirming 0 failures, re-derived zero-deletion parity (`post_edit_count >= pre_edit_count`), and targeted combined core test call durations (`< 1.2s`, `< 0.6s`, `< 0.7s`, `< 0.4s`, `< 0.4s`), recording total pytest wall time as context.
- `python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` passing cleanly, plus an isolated-`TMPDIR` pytest subprocess executing `-m core` across `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py` (`--basetemp` outside `TMPDIR`) confirming zero leaked entries remain in `TMPDIR` on process exit.
- `python3 -m mypy agent_workflows` exiting 0 with 0 issues.
- `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` passing with 0 failures on this lane (recording host CPU count, 1-minute load average, and wall time; full `< 25.0s` budget-enforced 3x verification, `tests.tools.core_measure`, and `tests.tools.leaf_probe` run on combined HEAD in Order 02 `90qik-bah81`).

## Spec / documentation sync

N/A: aligns five test files with the existing core-tier marker authoring rules already documented in `CONTRIBUTING.md#Core-tier marker authoring`; no user-facing CLI behavior or documentation changes.

## Open questions

No open questions. Backlog item `15gez-jaw54`, `CONTRIBUTING.md#Core-tier marker authoring`, `conftest.py::pytest_sessionfinish`, and executed Set `corebudget` (`71dum-mag86`, `85suh-gof99`) establish the 30.00s budget, per-test `@pytest.mark.core` split rules, zero-deletion invariant, and template git fixture helpers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the re-derived pre-edit collected test count (6 at authoring) and actual outputs of `python3 -m pytest -o addopts="" tests/test_kiro_review_session_continuity.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_kiro_review_session_continuity.py` (showing the 2 selected core behavioral invariants pass with combined test call durations `< 1.2s` and the remaining thorough tests deselected, with total pytest wall time recorded as context).
  - Observed evidence:
    - Pre-edit collected count (`python3 -m pytest -o addopts="" --collect-only -q tests/test_kiro_review_session_continuity.py`): `6 tests collected in 0.53s`.
    - Full run (`python3 -m pytest -o addopts="" tests/test_kiro_review_session_continuity.py`):
      ```text
      collected 6 items
      tests/test_kiro_review_session_continuity.py ......                      [100%]
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 6 passed in 6.68s ===============================
      ```
    - Core run (`python3 -m pytest -o addopts="" -m core --durations=0 tests/test_kiro_review_session_continuity.py`; combined call durations 0.67s + 0.24s = 0.91s < 1.2s; total wall time 1.64s):
      ```text
      collected 6 items / 4 deselected / 2 selected
      tests/test_kiro_review_session_continuity.py ..                          [100%]
      NOTE: 4 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ============================== slowest durations ===============================
      0.67s call     tests/test_kiro_review_session_continuity.py::test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried
      0.30s setup    tests/test_kiro_review_session_continuity.py::test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried
      0.24s call     tests/test_kiro_review_session_continuity.py::test_non_isolated_set_session_reuses_run_sessions_scratch
      (3 durations < 0.005s hidden.  Use -vv to show these durations.)
      ======================= 2 passed, 4 deselected in 1.64s ========================
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the re-derived pre-edit collected test count (7 at authoring), actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_freeze_and_reuse.py` (showing the 3 selected core invariants covering `agent_workflows/synth_freeze.py` pass with combined test call durations `< 0.6s` and the remaining thorough tests deselected, with total wall time recorded as context), plus `git diff -- tests/test_synth_freeze_and_reuse.py` confirming `_init_repo` uses `clone_template_git_repo(..., with_commit=False, branch="main")`, `register_process_tempdir` with a cache-reset callback, and lock-ignoring `shutil.copytree`.
  - Observed evidence:
    - Pre-edit collected count (`python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_freeze_and_reuse.py`): `7 tests collected in 0.73s`.
    - Full run (`python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py`):
      ```text
      collected 7 items
      tests/test_synth_freeze_and_reuse.py .......                             [100%]
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 7 passed in 2.88s ===============================
      ```
    - Core run (`python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_freeze_and_reuse.py`; combined call durations 0.26s + 0.17s + 0.05s = 0.48s < 0.6s; total wall time 3.05s):
      ```text
      collected 7 items / 4 deselected / 3 selected
      tests/test_synth_freeze_and_reuse.py ...                                 [100%]
      NOTE: 4 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ============================== slowest durations ===============================
      0.26s call     tests/test_synth_freeze_and_reuse.py::test_obligation_numbering_and_research_brief_rules
      0.17s call     tests/test_synth_freeze_and_reuse.py::test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts
      0.05s call     tests/test_synth_freeze_and_reuse.py::test_brief_source_validation_size_utf8_leaks_and_setid
      (6 durations < 0.005s hidden.  Use -vv to show these durations.)
      ======================= 3 passed, 4 deselected in 3.05s ========================
      ```
    - `git diff -- tests/test_synth_freeze_and_reuse.py` (key helper and marker hunks):
      ```diff
      +_TEMPLATE_REPO_CACHE: Dict[str, Path] = {}
      +
      +def _get_template_repo() -> Path:
      +    cached = _TEMPLATE_REPO_CACHE.get("default")
      +    if cached is not None and (cached / ".git").is_dir():
      +        return cached
      +    base = Path(tempfile.mkdtemp(prefix="aw-synth-freeze-tpl-"))
      +    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
      +    repo = support.clone_template_git_repo(
      +        base / "repo", with_commit=False, branch="main"
      +    )
      ...
      +    _TEMPLATE_REPO_CACHE["default"] = repo
      +    return repo
      +
      +def _init_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
      +    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
      +    repo = tmp_path / "repo"
      +    shutil.copytree(
      +        _get_template_repo(),
      +        repo,
      +        dirs_exist_ok=True,
      +        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
      +    )
      +    return repo
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the re-derived pre-edit collected test count (16 at authoring), actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_loops_and_synthesis.py` (showing the 3 selected core invariants covering `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py` pass with combined test call durations `< 0.7s` and the remaining thorough tests deselected, with total wall time recorded as context), plus `git diff -- tests/test_synth_loops_and_synthesis.py` confirming `_get_template_repo` uses `clone_template_git_repo(..., with_commit=False, branch="main")` and `register_process_tempdir` with a cache-reset callback (no raw `atexit.register`) and `_init_migrated_repo` uses lock-ignoring `shutil.copytree`.
  - Observed evidence:
    - Pre-edit collected count (`python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_loops_and_synthesis.py`): `16 tests collected in 0.62s`.
    - Full run (`python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py`):
      ```text
      collected 16 items
      tests/test_synth_loops_and_synthesis.py ................                 [100%]
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 16 passed in 5.34s ==============================
      ```
    - Core run (`python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_loops_and_synthesis.py`; combined call durations 0.24s + 0.06s + 0.04s = 0.34s < 0.7s; total wall time 0.87s):
      ```text
      collected 16 items / 13 deselected / 3 selected
      tests/test_synth_loops_and_synthesis.py ...                              [100%]
      NOTE: 13 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ============================== slowest durations ===============================
      0.24s call     tests/test_synth_loops_and_synthesis.py::test_v01_failed_review_consumes_retry_not_iteration
      0.06s call     tests/test_synth_loops_and_synthesis.py::test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary
      0.04s call     tests/test_synth_loops_and_synthesis.py::test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text
      (6 durations < 0.005s hidden.  Use -vv to show these durations.)
      ======================= 3 passed, 13 deselected in 0.87s =======================
      ```
    - `git diff -- tests/test_synth_loops_and_synthesis.py` (removed `import atexit` and raw `atexit.register`, updated `_get_template_repo` and `_init_migrated_repo`):
      ```diff
      -import atexit
      ...
      -    atexit.register(lambda d=base: shutil.rmtree(d, ignore_errors=True))
      -    repo = base / "repo"
      -    repo.mkdir(parents=True, exist_ok=True)
      +    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
      +    repo = support.clone_template_git_repo(
      +        base / "repo", with_commit=False, branch="main"
      +    )
      ...
      -    shutil.copytree(tpl_repo, repo)
      +    shutil.copytree(
      +        tpl_repo,
      +        repo,
      +        dirs_exist_ok=True,
      +        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
      +    )
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste the re-derived pre-edit collected test count (14 at authoring), actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_dispatch.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_dispatch.py` (showing the 3 selected core invariants covering `agent_workflows/synth_dispatch.py` pass with combined test call durations `< 0.4s` and the remaining thorough tests deselected, with total wall time recorded as context), plus `git diff -- tests/test_synth_dispatch.py` confirming `_init_git_repo` uses `clone_template_git_repo(..., with_commit=False, branch="main")`, `register_process_tempdir` with a cache-reset callback, and lock-ignoring `shutil.copytree`.
  - Observed evidence:
    - Pre-edit collected count (`python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_dispatch.py`): `14 tests collected in 0.42s`.
    - Full run (`python3 -m pytest -o addopts="" tests/test_synth_dispatch.py`):
      ```text
      collected 14 items
      tests/test_synth_dispatch.py ..............                              [100%]
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 14 passed in 3.01s ==============================
      ```
    - Core run (`python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_dispatch.py`; combined call durations 0.10s + two `< 0.005s` calls = `~0.10s < 0.4s`; total wall time 0.51s):
      ```text
      collected 14 items / 11 deselected / 3 selected
      tests/test_synth_dispatch.py ...                                         [100%]
      NOTE: 11 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ============================== slowest durations ===============================
      0.10s call     tests/test_synth_dispatch.py::test_cancel_request_stops_batch_between_dispatches
      (8 durations < 0.005s hidden.  Use -vv to show these durations.)
      ======================= 3 passed, 11 deselected in 0.51s =======================
      ```
    - `git diff -- tests/test_synth_dispatch.py` (template cache helper and `_init_git_repo`):
      ```diff
      +_TEMPLATE_REPO_CACHE: Dict[str, Tuple[Path, str]] = {}
      +
      +def _get_template_git_repo() -> Tuple[Path, str]:
      +    cached = _TEMPLATE_REPO_CACHE.get("default")
      +    if cached is not None and (cached[0] / ".git").is_dir():
      +        return cached
      +    base = Path(tempfile.mkdtemp(prefix="aw-synth-dispatch-tpl-"))
      +    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
      +    repo = support.clone_template_git_repo(
      +        base / "repo", with_commit=False, branch="main"
      +    )
      ...
      +def _init_git_repo(repo: Path) -> str:
      +    tpl_repo, commit = _get_template_git_repo()
      +    shutil.copytree(
      +        tpl_repo,
      +        repo,
      +        dirs_exist_ok=True,
      +        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
      +    )
      +    return commit
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the re-derived pre-edit collected test count (7 at authoring) and actual outputs of: (1) `python3 -m pytest -o addopts="" tests/test_synth_state.py` (0 failures, collected/passed count `>=` pre-edit count) and `python3 -m pytest -o addopts="" -m core --durations=0 tests/test_synth_state.py` (showing the 3 selected core invariants covering `agent_workflows/synth_state.py` pass with combined test call durations `< 0.4s` and the remaining thorough tests deselected, with total wall time recorded as context); (2) `git diff -- tests/test_synth_state.py` confirming `_init_repo` uses `clone_template_git_repo(..., with_commit=False, branch="main")`, `register_process_tempdir` with a cache-reset callback, and lock-ignoring `shutil.copytree`; (3) `python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` (passing); (4) an isolated-`TMPDIR` pytest subprocess running `-m core` across `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py` (`--basetemp` outside `TMPDIR`) exiting 0 with 0 leaked entries in `TMPDIR`; (5) `python3 -m mypy agent_workflows` (0 issues); and (6) `python3 -c "import os; print(os.cpu_count(), os.getloadavg())"` alongside `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (0 failures, with wall time recorded).
  - Observed evidence:
    - Pre-edit collected count (`python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_state.py`): `7 tests collected in 0.30s`.
    - (1) Full and core runs of `tests/test_synth_state.py` (combined core call durations 0.12s + 0.04s + 0.02s = 0.18s < 0.4s; total wall time 0.52s):
      ```text
      collected 7 items
      tests/test_synth_state.py .......                                        [100%]
      ============================== 7 passed in 2.03s ===============================

      collected 7 items / 4 deselected / 3 selected
      tests/test_synth_state.py ...                                            [100%]
      NOTE: 4 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ============================== slowest durations ===============================
      0.12s call     tests/test_synth_state.py::test_run_selector_resolution_and_doc_in_run_scoping
      0.04s call     tests/test_synth_state.py::test_hash_chained_event_log_replay_and_fail_closed_tampering
      0.02s call     tests/test_synth_state.py::test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer
      (6 durations < 0.005s hidden.  Use -vv to show these durations.)
      ======================= 3 passed, 4 deselected in 0.52s ========================
      ```
    - (2) `git diff -- tests/test_synth_state.py` (template cache helper and `_init_repo`):
      ```diff
      +_TEMPLATE_REPO_CACHE: Dict[str, Path] = {}
      +
      +def _get_template_repo() -> Path:
      +    cached = _TEMPLATE_REPO_CACHE.get("default")
      +    if cached is not None and (cached / ".git").is_dir():
      +        return cached
      +    base = Path(tempfile.mkdtemp(prefix="aw-synth-state-tpl-"))
      +    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
      +    repo = support.clone_template_git_repo(
      +        base / "repo", with_commit=False, branch="main"
      +    )
      ...
      +def _init_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
      +    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
      +    repo = tmp_path / "repo"
      +    shutil.copytree(
      +        _get_template_repo(),
      +        repo,
      +        dirs_exist_ok=True,
      +        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
      +    )
      +    return repo
      ```
    - (3) Tempdir registry test (`python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`):
      ```text
      collected 1 item
      tests/test_tmp_inode_cleanup.py .                                        [100%]
      ============================== 1 passed in 0.79s ===============================
      ```
    - (4) Isolated-`TMPDIR` `-m core` pytest subprocess across the four `synth` test files (`--basetemp` outside `TMPDIR`):
      ```text
      collected 44 items / 32 deselected / 12 selected
      tests/test_synth_state.py ...                                            [ 25%]
      tests/test_synth_freeze_and_reuse.py ...                                 [ 50%]
      tests/test_synth_dispatch.py ...                                         [ 75%]
      tests/test_synth_loops_and_synthesis.py ...                              [100%]
      NOTE: 32 tests were deselected by -m/-k and did not run (filtered by marker expression: 'core')
      ====================== 12 passed, 32 deselected in 2.74s =======================
      exit_code=0 leaked_tmpdir_entries=0 entries=[]
      ```
    - (5) Static type check (`python3 -m mypy agent_workflows`):
      ```text
      Success: no issues found in 264 source files
      ```
    - (6) Host CPU/load and core pytest suite (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"` + `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`):
      ```text
      12 (1.63916015625, 1.29638671875, 1.1689453125)
      Core tier wall time: 53.47s exceeded budget of 30.00s.
      Host 1-minute load average: 5.08 on 12 CPUs
      Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
      NOTE: 12021 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3983 passed, 1 skipped, 7 warnings in 53.47s
      ```
      None of the five modified files appeared in the top 10 slowest core tests.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 31pup-tad57 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, and `tests/test_synth_state.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 31pup-tad57 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 31pup-tad57 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

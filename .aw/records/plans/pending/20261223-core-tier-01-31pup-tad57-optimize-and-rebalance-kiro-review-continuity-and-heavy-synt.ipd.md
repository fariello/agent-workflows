---
id: 31pup-tad57
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/31pup-tad57.jsonl; use `aw show 31pup-tad57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize and rebalance Kiro review-continuity and heavy synth core suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Optimize git fixture setup and rebalance `pytest.mark.core` selection across the three slow core-tier test files named in backlog item `15gez-jaw54` (`tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, and `tests/test_synth_loops_and_synthesis.py`) plus the two adjacent heavy `synth` core suites (`tests/test_synth_dispatch.py` and `tests/test_synth_state.py`) without deleting any test or weakening defect detection. This Implementation Plan Document (IPD) is Order 01 of plan Set `core-tier` (orchestrated by `15tat-kum15`) and precedes Order 02 (`90qik-bah81`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize and rebalance Kiro review-continuity and four heavy synth core files

- [ ] E-01 Rebalance `tests/test_kiro_review_session_continuity.py` (6 tests, measured at 6.73s worker-seconds and ~5.9s serial at authoring). Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on two fast behavioral invariants that avoid multi-turn worktree sweeps: `test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried` (0.36s serial, covering unsafe retry refusals and `_is_kiro_session_unavailable`) and `test_non_isolated_set_session_reuses_run_sessions_scratch` (0.29s serial, covering non-worktree session scratch continuity). Move the three multi-turn fake-Kiro queue-and-worktree tests (`test_review_sweep_continuation_reuses_creator_kiro_home`, `test_unavailable_review_session_recovers_in_fresh_session_and_continues`, and `test_unavailable_review_session_retry_failure_stops_loop_and_runs_next_review`) and `test_isolation_intact_execute_lanes_verifiers_containment_and_cross_worktree` to the thorough tier (matching `tests/test_kiro_runipd.py`), deleting zero tests. Add a brief module docstring note explaining the tier split.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_kiro_review_session_continuity.py` passes with 0 failures and the exact baseline collected test count (6), and `python3 -m pytest -o addopts="" -m core tests/test_kiro_review_session_continuity.py` runs 2 tests in under 1.2s serial.
  - Execution state: pending

- [ ] E-02 Optimize fixture creation and rebalance `tests/test_synth_freeze_and_reuse.py` (7 tests, measured at 2.61s worker-seconds at authoring). Refactor `tests/test_synth_freeze_and_reuse.py::_init_repo` to clone a per-worker process-cached base repository built once via `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` (with a reset callback clearing the module cache) instead of spawning raw `git init`, `git config`, `git add`, and `git commit` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_freeze.py`: `test_brief_source_validation_size_utf8_leaks_and_setid`, `test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts`, and `test_obligation_numbering_and_research_brief_rules`. Leave the remaining four heavier multi-commit reuse and packet tests (`test_packet_hashes_external_sources_source_scope_and_dirty_worktree`, `test_request_id_idempotency_conflict_and_set_busy`, `test_verify_resume_digests_and_from_run_reuse_generate`, and `test_from_run_on_capped_running_and_terminal_with_reuse_refine`) in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` passes with 0 failures and the exact baseline collected test count (7), and `python3 -m pytest -o addopts="" -m core tests/test_synth_freeze_and_reuse.py` runs 3 tests in under 0.6s serial.
  - Execution state: pending

- [ ] E-03 Register template cleanup and rebalance `tests/test_synth_loops_and_synthesis.py` (16 tests, measured at 5.78s worker-seconds at authoring). Update `tests/test_synth_loops_and_synthesis.py::_get_template_repo` to register its process-cached temporary directory via `tests/support.py::register_process_tempdir` (with a reset callback clearing `_TEMPLATE_REPO_CACHE`) instead of raw `atexit.register`. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast behavioral invariants covering both `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py`: `test_v01_failed_review_consumes_retry_not_iteration`, `test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary`, and `test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text`. Leave the remaining 13 multi-iteration refinement, oscillation, blind-synthesis, and thorough-verify tests in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` passes with 0 failures and the exact baseline collected test count (16), and `python3 -m pytest -o addopts="" -m core tests/test_synth_loops_and_synthesis.py` runs 3 tests in under 0.7s serial.
  - Execution state: pending

- [ ] E-04 Optimize fixture creation and rebalance `tests/test_synth_dispatch.py` (14 tests, measured at 1.83s worker-seconds at authoring). Refactor `tests/test_synth_dispatch.py::_init_git_repo` to copy a per-worker process-cached base git repository built once via `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` (returning the cached initial commit SHA) instead of spawning raw `git init`, `git config`, `git add`, `git commit`, and `git rev-parse` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_dispatch.py`: `test_oc_permission_merge_and_agy_argv_guards_and_independence_labels`, `test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged`, and `test_cancel_request_stops_batch_between_dispatches`. Leave the remaining 11 heavier real-worktree, SIGINT-backoff, and retry-classification tests in the thorough tier, deleting zero tests.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_dispatch.py` passes with 0 failures and the exact baseline collected test count (14), and `python3 -m pytest -o addopts="" -m core tests/test_synth_dispatch.py` runs 3 tests in under 0.4s serial.
  - Execution state: pending

- [ ] E-05 Optimize fixture creation and rebalance `tests/test_synth_state.py` (7 tests, measured at 1.76s worker-seconds at authoring). Refactor `tests/test_synth_state.py::_init_repo` to copy a per-worker process-cached base repository built once via `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` instead of spawning raw `git init`, `git config`, `git add`, and `git commit` subprocesses on every test. Replace module-level `pytestmark = pytest.mark.core` with per-test `@pytest.mark.core` on three fast invariants covering `agent_workflows/synth_state.py`: `test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer`, `test_hash_chained_event_log_replay_and_fail_closed_tampering`, and `test_run_selector_resolution_and_doc_in_run_scoping`. Leave the remaining four heavier cross-process lock, multi-record publishing, and Set-date tests in the thorough tier, deleting zero tests. Run `python3 -m mypy agent_workflows` and `python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` to confirm static type safety and template tempdir hygiene.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m pytest -o addopts="" tests/test_synth_state.py` passes with 0 failures and the exact baseline collected test count (7), `python3 -m pytest -o addopts="" -m core tests/test_synth_state.py` runs 3 tests in under 0.4s serial, `python3 -m mypy agent_workflows` exits 0 with 0 issues, and tempdir registry cleanup passes.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `CONTRIBUTING.md#Core-tier marker authoring` instructs authors to assign module-level `pytestmark = pytest.mark.core` only to fast, in-process pure-unit modules. Heavy suites that spawn subprocesses, exercise multi-host runners, or create git worktrees must use per-test `@pytest.mark.core` on 1 to 3 fast behavioral invariants (matching `tests/test_kiro_runipd.py`, `tests/test_attributable_typecheck.py`, `tests/test_synth_cli_and_protocol.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_finalize.py`), keeping heavy integration scenarios in the thorough tier (`make test-all` / `aw suite --thorough`).
- `conftest.py::pytest_sessionfinish` enforces a 30.00s core wall-time budget on bare `python3 -m pytest` runs when the host has 12 or more central processing units (CPUs) and 1-minute load average does not exceed the CPU count. Executed Set `corebudget` (`71dum-mag86`, `69xih-roh83`) brought bare `python3 -m pytest` to 20.12s warm median (3,604 core tests) on 2026-12-11.
- Measured at authoring on a 12-CPU host (1-minute load average 5.06): bare `python3 -m pytest` ran 4,019 core tests in 32.05s (`79.40s` total `>= 0.05s` worker-seconds across 152 files). The five files in this plan account for 18.71s of those 79.40s worker-seconds (23.6%), including the top four slowest individual core tests (`tests/test_kiro_review_session_continuity.py` at 1.98s, 1.60s, and 1.14s, and `tests/test_synth_freeze_and_reuse.py` at 1.16s).
- `tests/support.py::clone_template_git_repo` and `tests/support.py::register_process_tempdir` are the canonical helpers for eliminating repeated `git init`/`git commit` subprocess overhead while guaranteeing clean worker teardown under `conftest.py::pytest_unconfigure` and `tests/test_tmp_inode_cleanup.py`.
- Tests must assert observable behavior and outcomes only (`GUIDING_PRINCIPLES.md` P16, `GEMINI.md` Rule 6): zero `inspect`, `ast`, or source-code-reading assertions, and zero deleted or skipped tests.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance / QA | `tests/test_kiro_review_session_continuity.py` carries blanket module-level `pytestmark = pytest.mark.core` across six fake-Kiro CLI and git-worktree tests totaling 6.73s worker-seconds, placing three tests in the top five slowest core tests (1.98s, 1.60s, 1.14s) even though `tests/test_kiro_runipd.py` already confines multi-turn fake-CLI queue runs to the thorough tier. |
| F-02 | High | Low | Performance / QA | `tests/test_synth_loops_and_synthesis.py` carries blanket module-level `pytestmark = pytest.mark.core` across 16 multi-stage refinement and synthesis loop tests totaling 5.78s worker-seconds, and registers `_TEMPLATE_REPO_CACHE` with raw `atexit.register` instead of `tests/support.py::register_process_tempdir`. |
| F-03 | Medium | Low | Performance / QA | `tests/test_synth_freeze_and_reuse.py` (2.61s), `tests/test_synth_dispatch.py` (1.83s), and `tests/test_synth_state.py` (1.76s) each carry blanket module-level `pytestmark = pytest.mark.core` and spawn 5 to 6 raw `git` subprocesses (`git init`, `git config`, `git add`, `git commit`) inside every test function instead of cloning a process-cached template repository via `tests/support.py::clone_template_git_repo`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Rebalance test_kiro_review_session_continuity.py (2 core invariants)"] --> V{"All 5 files pass -m '' with zero deleted tests and faster -m core?"}
    E2["E-02: Cache git template & rebalance test_synth_freeze_and_reuse.py (3 core invariants)"] --> V
    E3["E-03: Register template cleanup & rebalance test_synth_loops_and_synthesis.py (3 core invariants)"] --> V
    E4["E-04: Cache git template & rebalance test_synth_dispatch.py (3 core invariants)"] --> V
    E5["E-05: Cache git template & rebalance test_synth_state.py (3 core invariants)"] --> V
    V -->|Yes| Gate["Verify mypy clean & tempdir registry hygiene; hand off to Order 02 (90qik-bah81)"]
    V -->|No| Fix["Fix failing test or restore fast @pytest.mark.core mark"]
    Fix --> V
```

1. **`tests/test_kiro_review_session_continuity.py` (Remediation Risk: Low):** Remove module-level `pytestmark = pytest.mark.core`, apply `@pytest.mark.core` to `test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried` and `test_non_isolated_set_session_reuses_run_sessions_scratch`, and document the tier split in the module docstring. Keep all six tests passing under `-m ""`.
2. **`tests/test_synth_freeze_and_reuse.py` (Remediation Risk: Low):** Add a per-worker cached base repository helper built with `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` (ignoring transient git lock files on `shutil.copytree`), use it from `_init_repo`, remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_brief_source_validation_size_utf8_leaks_and_setid`, `test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts`, and `test_obligation_numbering_and_research_brief_rules`.
3. **`tests/test_synth_loops_and_synthesis.py` (Remediation Risk: Low):** Register `_TEMPLATE_REPO_CACHE` in `_get_template_repo` via `tests/support.py::register_process_tempdir` (removing raw `atexit.register`), remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_v01_failed_review_consumes_retry_not_iteration`, `test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary`, and `test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text`.
4. **`tests/test_synth_dispatch.py` (Remediation Risk: Low):** Add a per-worker cached base git repository helper built with `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` for `_init_git_repo`, remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_oc_permission_merge_and_agy_argv_guards_and_independence_labels`, `test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged`, and `test_cancel_request_stops_batch_between_dispatches`.
5. **`tests/test_synth_state.py` (Remediation Risk: Low):** Add a per-worker cached base git repository helper built with `tests/support.py::clone_template_git_repo` and registered via `tests/support.py::register_process_tempdir` for `_init_repo`, remove module-level `pytestmark = pytest.mark.core`, and apply `@pytest.mark.core` to `test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer`, `test_hash_chained_event_log_replay_and_fail_closed_tampering`, and `test_run_selector_resolution_and_doc_in_run_scoping`.

## Deferred / out of scope (with reason)

- Rebalancing the six remaining top slow core suites (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, and `tests/test_migrated_nogo_clearing.py`) and executing combined-HEAD `tests.tools.core_measure`, `tests.tools.leaf_probe`, and 3x bare `python3 -m pytest` `< 25.0s` headroom verification: owned by Order 02 (`90qik-bah81`).
  - Carrier: 90qik-bah81
- Modifying `conftest.py`'s 30.00s budget threshold or weakening load-average enforcement: explicitly out of scope; backlog `15gez-jaw54` reclaims wall-time headroom below the existing 30.00s ceiling rather than raising the budget.
  - Carrier-Declined: backlog 15gez-jaw54 explicitly targets trimming and rebalancing slow core tests to stay below the existing 30.00s budget without raising the threshold.

## Scope check

- Over-scope: none. Edits are restricted strictly to the five declared test files under `tests/`; no production code under `agent_workflows/` is modified and zero tests are deleted.
- Under-scope: none. All three files explicitly named in backlog `15gez-jaw54` plus the two adjacent heavy `synth` files with raw per-test `git init` and blanket `core` markers are covered here; remaining heavy suites and whole-Set coverage/leaf/headroom gates are owned by Order 02 (`90qik-bah81`).

## Required tests / validation

- Per-file full (`-o addopts=""`) and core-only (`-o addopts="" -m core`) runs on all five modified files confirming 0 failures, unchanged total collected test counts (zero deleted tests), and targeted core serial times (`< 1.2s`, `< 0.6s`, `< 0.7s`, `< 0.4s`, `< 0.4s`).
- `python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` passing cleanly to verify process tempdir cleanup hygiene.
- `python3 -m mypy agent_workflows` exiting 0 with 0 issues.
- `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` passing with 0 failures on this lane (full `< 25.0s` budget-enforced 3x verification, `tests.tools.core_measure`, and `tests.tools.leaf_probe` run on combined HEAD in Order 02 `90qik-bah81`).

## Spec / documentation sync

N/A: aligns five test files with the existing core-tier marker authoring rules already documented in `CONTRIBUTING.md#Core-tier marker authoring`; no user-facing CLI behavior or documentation changes.

## Open questions

No open questions. Backlog item `15gez-jaw54`, `CONTRIBUTING.md#Core-tier marker authoring`, `conftest.py::pytest_sessionfinish`, and executed Set `corebudget` (`71dum-mag86`, `85suh-gof99`) establish the 30.00s budget, per-test `@pytest.mark.core` split rules, zero-deletion invariant, and template git fixture helpers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs of `python3 -m pytest -o addopts="" tests/test_kiro_review_session_continuity.py` (showing 6 passed, 0 failed) and `python3 -m pytest -o addopts="" -m core tests/test_kiro_review_session_continuity.py` (showing 2 passed in `< 1.2s` serial, 4 deselected).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` (showing 7 passed, 0 failed) and `python3 -m pytest -o addopts="" -m core tests/test_synth_freeze_and_reuse.py` (showing 3 passed in `< 0.6s` serial, 4 deselected), confirming `tests/test_synth_freeze_and_reuse.py::_init_repo` uses `clone_template_git_repo` and `register_process_tempdir`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_loops_and_synthesis.py` (showing 16 passed, 0 failed) and `python3 -m pytest -o addopts="" -m core tests/test_synth_loops_and_synthesis.py` (showing 3 passed in `< 0.7s` serial, 13 deselected), confirming `tests/test_synth_loops_and_synthesis.py::_get_template_repo` uses `register_process_tempdir`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_dispatch.py` (showing 14 passed, 0 failed) and `python3 -m pytest -o addopts="" -m core tests/test_synth_dispatch.py` (showing 3 passed in `< 0.4s` serial, 11 deselected), confirming `tests/test_synth_dispatch.py::_init_git_repo` uses `clone_template_git_repo` and `register_process_tempdir`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest -o addopts="" tests/test_synth_state.py` (showing 7 passed, 0 failed), `python3 -m pytest -o addopts="" -m core tests/test_synth_state.py` (showing 3 passed in `< 0.4s` serial, 4 deselected), `python3 -m pytest -o addopts="" tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` (1 passed), `python3 -m mypy agent_workflows` (0 issues), and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (0 failures, with wall time and host load).
  - Observed evidence:
  - Result: pending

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

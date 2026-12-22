---
id: 83boh-yaw73
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/83boh-yaw73.jsonl; use `aw show 83boh-yaw73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add thorough-tier synth finalize and E2E slow tests to tests/slow_allowlist.txt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the thorough-tier `aw synth` finalization, engine, and End-to-End (E2E) Command-Line Interface (CLI) tests that exceed the 2.0s slow-test threshold to `tests/slow_allowlist.txt`. Listing these tests ensures that targeted and thorough `pytest` runs report `0 unlisted slow tests` and lets `conftest.py::pytest_collection_modifyitems` schedule them early under `pytest-xdist`. This plan graduates backlog item `80rex-qom25`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Document slow thorough-tier `aw synth` tests in `tests/slow_allowlist.txt`

- [x] E-01 Insert the 19 empirically measured slow thorough-tier `aw synth` test node IDs into `tests/slow_allowlist.txt` in alphabetical order between `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` and `tests/test_system_root_accessor.py::test_read_side_clean_delta_home_bundle`, using the file's `<node_id><TAB><reason>` format (exact tab separator, no duplicate node IDs).
  1. Insert the 19 tab-delimited `<node_id><TAB><reason>` lines listed in `## Proposed changes (ordered, validatable)` into `tests/slow_allowlist.txt` (4 from `tests/test_synth_e2e.py`, 2 from `tests/test_synth_engine_spec.py`, and 13 from `tests/test_synth_finalize.py`), separating each node ID and reason with one literal ASCII tab (`\t`).
  2. Run `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py` and `python3 -m pytest tests/test_synth_*.py`. If any additional thorough-tier (non-`@pytest.mark.core`) test in `tests/test_synth_*.py` exceeds 2.0s under execution-time host load, insert its exact collected node ID and concise reason in alphabetical order in `tests/slow_allowlist.txt` and re-run until both commands report `0 unlisted slow tests`. Do not allowlist a `@pytest.mark.core` test silently; if a core-marked test exceeds 2.0s under load, re-run or report it instead.
  3. After all edits to `tests/slow_allowlist.txt` are complete, run a Python check invoking `conftest._load_slow_allowlist` to verify that every inserted `tests/test_synth_*.py` node ID parses with a non-empty reason, has no duplicate entry in `tests/slow_allowlist.txt`, and matches a real collected node ID from `python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_*.py`.
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` documents all slow thorough-tier `aw synth` tests with valid tab-delimited `<node_id><TAB><reason>` entries, zero duplicates, and every node ID matching a collected pytest item.
  - Execution state: performed

### Task group 2: Validate pytest reports, repository checks, and commit

- [x] E-02 Validate the updated `tests/slow_allowlist.txt` across the required `pytest` and repository checks, then commit `tests/slow_allowlist.txt` path-scoped through `aw commit 83boh-yaw73 -- tests/slow_allowlist.txt`.
  1. Run `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py` and confirm all tests pass and `SLOW TESTS REPORT` prints `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`.
  2. Run `python3 -m pytest tests/test_synth_*.py` and confirm all tests pass and `SLOW TESTS REPORT` prints `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`.
  3. Run `python3 -m pytest tests/test_slow_report.py` and confirm all slow-report hook tests pass.
  4. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) and confirm exit code 0 and `0 unlisted slow tests`.
  5. Run `aw check --agent` and `aw sanitize --agent` and confirm both exit 0 with zero errors or leak findings.
  6. Inspect `git diff --cached --name-only` to verify zero unrelated paths are staged, then commit `tests/slow_allowlist.txt` through `aw commit 83boh-yaw73 -- tests/slow_allowlist.txt`.
  - Depends on: E-01
  - Expected outcome: All targeted suites, bare `python3 -m pytest`, `aw check --agent`, and `aw sanitize --agent` pass with exit code 0 and `0 unlisted slow tests`, and only `tests/slow_allowlist.txt` is committed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `conftest.py::_load_slow_allowlist` reads `tests/slow_allowlist.txt` line by line, skipping blank lines and `#` comments, splitting each entry on the first tab (`\t`) into `(node_id, reason)`.
- `conftest.py::pytest_terminal_summary` warns on any test whose call duration exceeds `AW_SLOW_REPORT_SECONDS` (default `2.0` seconds) when its `nodeid` is not in `tests/slow_allowlist.txt`, and prints `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` when all slow tests are listed.
- `conftest.py::pytest_collection_modifyitems` also reads `tests/slow_allowlist.txt` to front-load listed slow tests (`long_pole_listed`) ahead of fast tests under `pytest-xdist` work-stealing, improving parallel balance during thorough test runs.
- `tests/slow_allowlist.txt` keeps its primary section sorted alphabetically by pytest node ID (with existing entries from `tests/test_suite_slot_lock.py` immediately preceding `tests/test_system_root_accessor.py`), and uses one concise technical reason after a single tab (`\t`). Recent commits `0b58a0eee` and `ccd1b8b8e` follow this exact alphabetical insertion convention.
- `tests/test_synth_finalize.py` (19 tests), `tests/test_synth_e2e.py` (10 tests), and `tests/test_synth_engine_spec.py` (14 tests) already follow the repository's core-tier marker contract (`AGENTS.md` "CORE-TIER MARKER AUTHORING"): each file applies per-test `@pytest.mark.core` only to 1 or 2 fast behavioral invariants (`test_r63_citation_keys_and_r64_decision_matrix_fast` at 0.40s to 0.42s in `tests/test_synth_finalize.py`, `test_e2e_cli_help_and_cross_noun_epilogs_ac107` at 0.01s to 0.02s in `tests/test_synth_e2e.py`, and `test_preview_thorough_three_participants_zero_side_effects` plus `test_single_participant_creates_working_spec_directly_no_matrix` in `tests/test_synth_engine_spec.py`), leaving the multi-scenario git and CLI integration tests in the thorough tier.
- `tests/test_synth_finalize.py::_get_template_repo`, `tests/test_synth_e2e.py::_get_template_repo`, and `tests/test_synth_engine_spec.py::_get_template_repo` already cache their initialized git template repository via `shutil.copytree`, and `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt` already shards crash indices across 4 parametrized buckets (`[0]` through `[3]`) copied from a single seeded repository.
- No test in the repository flags an allowlisted thorough-tier test for occasionally completing under 2.0s on an unloaded host; `tests/test_slow_report.py::SlowReportBehaviorTests` validates only the warning/omission behavior of the hook in synthetic temporary repositories.
- No Mermaid diagram is included in this plan per `.aw/system/workflows/technical-writing/technical-writing.md` requirement 12(c) because the plan edits a single file (`tests/slow_allowlist.txt`) through a two-step linear checklist.

## Findings

| ID | Evidence | Finding |
|---|---|---|
| F-01 | `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py --durations=0` (parallel `-n auto`, 29 passed in 24.39s) | 14 tests exceeded 2.0s and emitted unlisted-slow-test warnings: 12 in `tests/test_synth_finalize.py` (`2.01s` to `8.23s`) and 2 in `tests/test_synth_e2e.py` (`2.35s` and `2.36s`), with `test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[home]` at `1.97s` and `[companion]` at `1.90s`. |
| F-02 | `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py -o addopts="" -p no:xdist --durations=0` (serial, 29 passed in 77.28s) | Even without `pytest-xdist` CPU contention, 11 tests exceeded 2.0s (10 in `tests/test_synth_finalize.py` from `2.09s` to `7.39s`, and `test_e2e_scenario1_...` at `2.11s`), with `test_e2e_scenario3a_...` at `1.97s` and `test_multi_backend_...[home]` at `1.94s`. |
| F-03 | `python3 -m pytest tests/test_synth_*.py --durations=25` (all 16 synth test files under `-n auto`, 204 passed in 33.69s) | 16 tests exceeded 2.0s: 11 in `tests/test_synth_finalize.py` (including `test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit` at `2.17s`), 3 in `tests/test_synth_e2e.py` (including `test_e2e_scenario5_...[companion]` at `2.68s`), and 2 thorough-tier tests in `tests/test_synth_engine_spec.py` (`test_decide_choose_conflict_and_unknown_outcome_recovery_abandon` at `2.55s` and `test_reject_after_synth_refine_use_from_run_and_reuse_refine` at `2.03s`). The remaining 13 `tests/test_synth_*.py` files had zero slow tests. |
| F-04 | `tests/test_synth_finalize.py::_get_template_repo`, `tests/test_synth_e2e.py::_get_template_repo`, and `tests/test_synth_e2e.py::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize` | Fixture setup is already template-cached and fault-injection tests are already 4-way sharded; remaining wall time comes from genuine multi-scenario finalization, journal crash-resume loops, real `git worktree` verification (`fast_worktrees=False`), and multi-backend git repository initialization (`companion` and `home` placements). |

## Proposed changes (ordered, validatable)

1. **`tests/slow_allowlist.txt` (`E-01`, Remediation Risk: Low):** Insert the 19 empirically measured slow thorough-tier `aw synth` node IDs below in alphabetical order between `tests/test_suite_slot_lock.py` and `tests/test_system_root_accessor.py` with a single tab (`\t`) between each node ID and reason, run the targeted and all-synth `pytest` suites to capture any additional thorough-tier slow test in `tests/test_synth_*.py` under load, and verify all added entries via `conftest._load_slow_allowlist` against collected node IDs in `tests/test_synth_*.py`.

| Node ID | Reason (after `<TAB>`) |
| --- | --- |
| `tests/test_synth_e2e.py::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize` | End-to-end thorough synth spec CLI lifecycle with real git worktrees, stage gates, conflict decision, and finalize |
| `tests/test_synth_e2e.py::test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps` | End-to-end thorough synth research CLI lifecycle with origin deduplication, citation checks, synth-refine, and finalize |
| `tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[companion]` | End-to-end synth spec CLI lifecycle across companion git repository placement and post-delete provenance check |
| `tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[home]` | End-to-end synth spec CLI lifecycle across home records placement and post-delete provenance check |
| `tests/test_synth_engine_spec.py::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon` | Thorough synth spec engine lifecycle covering maintainer conflict decision and unknown-outcome recovery |
| `tests/test_synth_engine_spec.py::test_reject_after_synth_refine_use_from_run_and_reuse_refine` | Thorough synth spec engine lifecycle covering post-synth-refine rejection and --from-run --reuse refine |
| `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0` | Six seeded synth_finalize lifecycle fixtures verifying all five not-multi-model cases plus imported-identified contrast |
| `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]` | Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 0) |
| `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]` | Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 1) |
| `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]` | Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 2) |
| `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]` | Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 3) |
| `tests/test_synth_finalize.py::test_journal_resume_before_write_final_preserves_accept_limitations` | Transactional journal crash-recovery preserving --accept-limitations across synth_finalize resume |
| `tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[companion]` | Full synth_finalize lifecycle across companion git repository placement and leak-sanitizer verification |
| `tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[home]` | Full synth_finalize lifecycle across home records placement and leak-sanitizer verification |
| `tests/test_synth_finalize.py::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks` | Thirteen seeded synth_finalize fixtures exercising preview isolation, run locking, wrong states, and Section 6.4 hard blocks |
| `tests/test_synth_finalize.py::test_research_finalize_flush_caps_structure_completeness_and_refusals` | Four seeded synth research finalization fixtures covering deferred flush, post-check caps, and completeness blocks |
| `tests/test_synth_finalize.py::test_soft_limitations_and_accept_limitations_rules` | Six seeded synth_finalize fixtures verifying soft limitation blocks and --accept-limitations --by-human follow-up |
| `tests/test_synth_finalize.py::test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit` | Full synth_finalize lifecycle with real git commit, matrix flush, attention transition, and worktree cleanup |
| `tests/test_synth_finalize.py::test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances` | Three seeded synth_finalize fixtures verifying TODO/TBD hard blocks and clean three-model auto-advance |

2. **Validation and commit (`E-02`, Remediation Risk: Low):** Run `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py`, `python3 -m pytest tests/test_synth_*.py`, `python3 -m pytest tests/test_slow_report.py`, bare `python3 -m pytest`, `aw check --agent`, and `aw sanitize --agent`, then commit `tests/slow_allowlist.txt` path-scoped through `aw commit 83boh-yaw73 -- tests/slow_allowlist.txt`.

## Deferred / out of scope (with reason)

- Refactoring or splitting multi-scenario thorough-tier tests in `tests/test_synth_finalize.py`, `tests/test_synth_e2e.py`, or `tests/test_synth_engine_spec.py` below 2.0s: declined because fixture caching (`_get_template_repo`) and 4-way fault-injection sharding are already in place, the remaining cost is genuine multi-scenario finalization and real git/CLI integration, and documenting thorough-tier integration tests in `tests/slow_allowlist.txt` is the repository's established mechanism (552 existing entries, plus `conftest.py::pytest_collection_modifyitems` xdist front-loading).
  - Carrier-Declined: Backlog 80rex-qom25 explicitly permits documenting these thorough-tier tests in tests/slow_allowlist.txt, and the suites already cache git templates and isolate fast core invariants under @pytest.mark.core.

## Scope check

- Over-scope: none. Only `tests/slow_allowlist.txt` is modified. Including the 2 slow thorough-tier tests observed in `tests/test_synth_engine_spec.py` (`2.55s` and `2.03s` during `python3 -m pytest tests/test_synth_*.py`) and the 2 borderline multi-backend variants in `tests/test_synth_e2e.py` (`2.68s` and `1.97s`) touches no extra files and prevents `pytest tests/test_synth_*.py` and `make test-all` from emitting unlisted-slow-test warnings on the same synth test corpus.
- Under-scope: none. All 16 `tests/test_synth_*.py` files were measured under both parallel `-n auto` and serial execution; every test exceeding 2.0s (plus the 1.97s `[home]` sibling of the 2.68s `[companion]` multi-backend E2E test) is covered, and `E-01` step 2 handles any additional thorough-tier test in `tests/test_synth_*.py` that tips over 2.0s under execution-time host load.

## Required tests / validation

- Allowlist parse and node-ID check via `conftest._load_slow_allowlist` against `pytest --collect-only` (`V-01`).
- Targeted synth finalize and E2E suite: `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py` (`V-02`).
- All synth suites: `python3 -m pytest tests/test_synth_*.py` (`V-02`).
- Slow-report hook tests: `python3 -m pytest tests/test_slow_report.py` (`V-02`).
- Bare core test suite: `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) (`V-02`).
- Repository checks: `aw check --agent` and `aw sanitize --agent` (`V-02`).

## Spec / documentation sync

- N/A: `tests/slow_allowlist.txt` is a test-harness allowlist file; this plan changes no CLI contract, specification, user guide, or production code.

## Open questions

### OQ-01: Should this plan document the slow thorough-tier `aw synth` tests in `tests/slow_allowlist.txt` or refactor their test fixtures below 2.0s?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence. Backlog item `80rex-qom25` summarizes the task as "Add thorough-tier synth finalize and E2E tests exceeding 2s to tests/slow_allowlist.txt" and offers fixture optimization as an alternative. Inspection of `tests/test_synth_finalize.py::_get_template_repo` and `tests/test_synth_e2e.py::_get_template_repo` confirms both modules already cache their template git repository, already restrict `@pytest.mark.core` to 1 fast behavioral invariant per file, and already shard the fault-injection loop into 4 parametrized buckets; serial measurements still show 11 tests over 2.0s (up to 7.39s) due to genuine multi-scenario finalization, journal crash-resume cycles, and real git worktree and multi-backend repository creation. Adding the entries to `tests/slow_allowlist.txt` eliminates the warnings, enables `conftest.py::pytest_collection_modifyitems` xdist front-loading, and leaves the newly validated `aw synth` test coverage intact without risky test refactoring.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste (a) `git diff -- tests/slow_allowlist.txt` showing the newly added tab-delimited entries inserted alphabetically between `tests/test_suite_slot_lock.py` and `tests/test_system_root_accessor.py`, and (b) output from a Python verification command using `conftest._load_slow_allowlist(Path("."))` confirming every added `tests/test_synth_*.py` entry parses with a non-empty reason, has zero duplicates in `tests/slow_allowlist.txt`, and is present in the output of `python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_*.py`.
  - Observed evidence: (a) `git diff -- tests/slow_allowlist.txt` (commit `19396d3a522f1669dde9b13973b40107799b3bd6`):
    ```diff
    diff --git a/tests/slow_allowlist.txt b/tests/slow_allowlist.txt
    index b9f6f08a6..1ebc04bc7 100644
    --- a/tests/slow_allowlist.txt
    +++ b/tests/slow_allowlist.txt
    @@ -476,6 +476,25 @@ tests/test_suite_cache.py::test_suite_key_stability_sensitivity_and_zero_side_ef
     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_agy	Multi-process concurrency contention and lock coordination
     tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc	Multi-process concurrency contention and lock coordination
     tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots	Multi-process concurrency contention and lock coordination
    +tests/test_synth_e2e.py::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize	End-to-end thorough synth spec CLI lifecycle with real git worktrees, stage gates, conflict decision, and finalize
    +tests/test_synth_e2e.py::test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps	End-to-end thorough synth research CLI lifecycle with origin deduplication, citation checks, synth-refine, and finalize
    +tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[companion]	End-to-end synth spec CLI lifecycle across companion git repository placement and post-delete provenance check
    +tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[home]	End-to-end synth spec CLI lifecycle across home records placement and post-delete provenance check
    +tests/test_synth_engine_spec.py::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon	Thorough synth spec engine lifecycle covering maintainer conflict decision and unknown-outcome recovery
    +tests/test_synth_engine_spec.py::test_reject_after_synth_refine_use_from_run_and_reuse_refine	Thorough synth spec engine lifecycle covering post-synth-refine rejection and --from-run --reuse refine
    +tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0	Six seeded synth_finalize lifecycle fixtures verifying all five not-multi-model cases plus imported-identified contrast
    +tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]	Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 0)
    +tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]	Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 1)
    +tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]	Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 2)
    +tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]	Transactional journal crash-recovery and fault injection resume across synth_finalize journal steps (bucket 3)
    +tests/test_synth_finalize.py::test_journal_resume_before_write_final_preserves_accept_limitations	Transactional journal crash-recovery preserving --accept-limitations across synth_finalize resume
    +tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[companion]	Full synth_finalize lifecycle across companion git repository placement and leak-sanitizer verification
    +tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[home]	Full synth_finalize lifecycle across home records placement and leak-sanitizer verification
    +tests/test_synth_finalize.py::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks	Thirteen seeded synth_finalize fixtures exercising preview isolation, run locking, wrong states, and Section 6.4 hard blocks
    +tests/test_synth_finalize.py::test_research_finalize_flush_caps_structure_completeness_and_refusals	Four seeded synth research finalization fixtures covering deferred flush, post-check caps, and completeness blocks
    +tests/test_synth_finalize.py::test_soft_limitations_and_accept_limitations_rules	Six seeded synth_finalize fixtures verifying soft limitation blocks and --accept-limitations --by-human follow-up
    +tests/test_synth_finalize.py::test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit	Full synth_finalize lifecycle with real git commit, matrix flush, attention transition, and worktree cleanup
    +tests/test_synth_finalize.py::test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances	Three seeded synth_finalize fixtures verifying TODO/TBD hard blocks and clean three-model auto-advance
     tests/test_system_root_accessor.py::test_read_side_clean_delta_home_bundle	Integration boundary validation under multi-process environment
     tests/test_system_root_accessor.py::test_write_side_clean_delta_install	Full repo install/uninstall filesystem fixture tree lifecycle
     tests/test_term.py::CliNeverLeaksTheColorOverrideTests::test_early_exit_paths_and_nested_invocations	Combinatorial terminal UI renderer and ANSI sequence sweep
    ```
    (b) Python verification using `conftest._load_slow_allowlist(Path("."))` against `python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_*.py`: `total_raw_entries=571`, `duplicate_entries=0`, `synth_entries_loaded=19`, `synth_entries_with_empty_reason=0`, `collected_synth_node_ids=204`, `missing_from_collection=0`, `ALL_CHECKS_PASSED` (exit 0).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command outputs from: (a) `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py` showing all tests pass and `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`; (b) `python3 -m pytest tests/test_synth_*.py` showing all tests pass and `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`; (c) `python3 -m pytest tests/test_slow_report.py` showing exit code 0; (d) bare `python3 -m pytest` showing exit code 0 and `0 unlisted slow tests`; (e) `aw check --agent` (0 errors, 0 warnings) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`); and (f) `git diff --cached --name-only` (before commit) and `git show --stat HEAD` confirming only `tests/slow_allowlist.txt` was committed through `aw commit 83boh-yaw73 -- tests/slow_allowlist.txt`.
  - Observed evidence: (a) `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_e2e.py`: exit 0; `============================= SLOW TESTS REPORT ===============================`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `29 passed in 19.87s`. (b) `python3 -m pytest tests/test_synth_*.py`: exit 0; `============================= SLOW TESTS REPORT ===============================`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `204 passed in 30.94s`. (c) `python3 -m pytest tests/test_slow_report.py`: exit 0; `============================= SLOW TESTS REPORT ===============================`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `2 passed in 6.67s`. (d) Bare `python3 -m pytest`: exit 0; `============================= SLOW TESTS REPORT ===============================`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3975 passed, 1 skipped, 7 warnings in 28.98s` (first attempt under concurrent host load 6.18 on 12 CPUs passed all 3975 tests with 0 unlisted slow tests in 57.35s and exited 1 on the 30.00s core wall-time budget; second attempt at host load 3.41 exited 0 in 28.98s). (e) `aw check --agent`: exit 0; `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},...}` (0 errors, 0 warnings); `aw sanitize --agent`: exit 0; `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12612,"findings":0,"evidence":["leak-scan"],"next":null}`. (f) `git diff --cached --name-only` before commit returned empty output (0 unrelated staged paths); `aw commit 83boh-yaw73 -m "Add 19 thorough-tier synth slow tests to tests/slow_allowlist.txt" -- tests/slow_allowlist.txt` printed `aw commit: committed 1 path(s): 19396d3a522f1669dde9b13973b40107799b3bd6`; `git show --stat HEAD` reported `tests/slow_allowlist.txt | 19 +++++++++++++++++++` (`1 file changed, 19 insertions(+)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 83boh-yaw73 --by-human --message "<reason>"`) or an authorized automated clear (`Status: auto-approved`) is required before execution.

Execution contract:
1. Open questions: none blocking (`OQ-01` is resolved from repository evidence).
2. Scope fence: declared `scope_paths` (inspect with `aw show 83boh-yaw73`) is `tests/slow_allowlist.txt`, plus this plan. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, inspect `git diff --cached --name-only` before committing, commit only this plan's changed file through `aw commit 83boh-yaw73 -- tests/slow_allowlist.txt`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once `E-01` and `E-02` are `performed` and `V-01` and `V-02` have pasted passing evidence. When running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), leave finalization to the runner and do not call `aw ipd finalize`. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 83boh-yaw73 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
id: 29dob-xef15
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/29dob-xef15.jsonl; use `aw show 29dob-xef15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize repository_id6s scan caching, synth_finalize read phases, and test_synth_finalize fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce repeated repository-context resolution inside `agent_workflows/artifact_adopt.py::repository_id6s` and the read-only pre-journal phases of `agent_workflows/synth_finalize.py::run_finalize`. Eliminate about 25 redundant full `_seed_spec_run` builds in `tests/test_synth_finalize.py` (69.02s sum across 18 slow tests in backlog `93tuh-kah85`; 19 collected tests total) by introducing worker-cached seeded spec-run templates. Preserve all preview, locking, hard-block, fault-injection, specification `37jip-mej96` `R-63` and `R-64`, research, and multi-backend assertions, and back both code changes with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reuse `artifact_meta.scan_once` in `artifact_adopt.py` and read-only `synth_finalize.py` phases

- [ ] E-01 Capture the pre-edit baseline timing for `tests/test_synth_finalize.py`, then wrap `agent_workflows/artifact_adopt.py::repository_id6s` and the read-only pre-journal phases in `agent_workflows/synth_finalize.py::run_finalize` with `agent_workflows/artifact_meta.py::scan_once`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_synth_finalize.py` on the unmodified base commit and record the collected count, pass count, and wall-clock duration for the same-host before-and-after comparison in `E-03` and `V-02`.
  2. In `agent_workflows/artifact_adopt.py::repository_id6s`, enter `with _am.scan_once():` across the full read-only inventory scan (covering the indexed `artifact_meta.query` branch, the unindexed `os.walk` branch, and the `agent_workflows/check_engine.py::_iter_type_files` fallback). Keep `with _am.ephemeral_if_uninitialized():` on the indexed branch. This allows `agent_workflows/project_context.py::_stored_physical_classes` to hit the active `agent_workflows/artifact_meta.py::_SCAN_ONCE_LEGACY_CTX` cache once per call instead of repeating `_config_stat_stamp` and `realpath` across each record type.
  3. In `agent_workflows/synth_finalize.py::run_finalize`, enter `with _artifact_meta.scan_once():` strictly after the `existing_receipt` check and its mutating `agent_workflows/synth_finalize.py::_apply_followup_accept_limitations` early-return branch (never spanning `_apply_followup_accept_limitations`). Cover only the read-only evaluation and planning phases: `agent_workflows/synth_finalize.py::_validate_eligibility_and_hard_blocks`, `agent_workflows/synth_finalize.py::_predict_post_move_brief_and_companion`, `agent_workflows/synth_finalize.py::_read_current_working_body`, `agent_workflows/synth_finalize.py::render_synthesis_provenance`, `agent_workflows/synth_finalize.py::run_r63_checks` (including `agent_workflows/synth_finalize.py::_collect_all_published_texts_for_leak_scan`), `agent_workflows/synth_finalize.py::evaluate_r64`, `agent_workflows/synth_finalize.py::_classify_run_research_records`, `agent_workflows/synth_finalize.py::_build_journal_steps`, and the `apply=False` preview return. Exit `scan_once()` strictly before journal persistence and step execution begin so post-move brief/companion lookups and metadata writes always observe fresh disk state.
  4. Preserve all `repository`, `companion`, and `home` storage-backend semantics (specification `37jip-mej96` `AC-105`), crash-recovery journal resumption (`37jip-mej96` `AC-92`), follow-up `--accept-limitations --by-human` transitions, and zero-mutation preview guarantees (`apply=False`).
  - Depends on: none
  - Expected outcome: Baseline timing is captured before edits, and both `repository_id6s` and `synth_finalize.run_finalize` share `scan_once()` context across read-only inventory and pre-journal phases without stale-cache regressions in `tests/test_artifact_adopt.py` or `tests/test_synth_finalize.py` (0 failures).
  - Execution state: pending

### Task group 2: Cache seeded spec-run templates in `tests/test_synth_finalize.py`

- [ ] E-02 Introduce worker-cached seeded spec-run templates in `tests/test_synth_finalize.py` and migrate repeated 3-participant fixture setups onto `shutil.copytree` with targeted JavaScript Object Notation (JSON) and file overrides without removing or weakening any scenario:
  1. Register `_TEMPLATE_CACHE` temporary directories via `tests/support.py::register_process_tempdir` (passing a cache-reset callback) instead of bare `atexit.register`.
  2. Add a worker-cached builder `tests/test_synth_finalize.py::_get_seeded_spec_run_template` (proposed), keyed by `include_rejected_candidate: bool = False`, that builds a seeded repository once per key via `_seed_spec_run` on a copy of `_get_template_repo()` inside a process-isolated temporary directory registered with `tests/support.py::register_process_tempdir`. During template creation, temporarily isolate `AW_HOME` (the environment variable configuring the home storage root) to a directory inside that temporary directory, clear `agent_workflows/project_context.py::_RESOLVE_CTX_CACHE` and `agent_workflows/project_context.py::_resolve_stored_physical_classes_cached`, and restore the prior `AW_HOME` and clear both caches again in a `finally` block so template creation never reads or mutates the host home directory or another test's `tmp_path`.
  3. Add a cloning helper `tests/test_synth_finalize.py::_clone_seeded_spec_run` (proposed) that accepts `tmp_path`, `monkeypatch`, `name: str = "repo"`, `include_rejected_candidate: bool = False`, and optional override arguments (`state`, `waiting_reason`, `working_loop_outcome`, `open_material_findings`, `unverified_finding_ids`, `conflicts`, `working_spec_body`, `coverage`). Copy the cached template repository into `tmp_path / name` (filtering transient git lock files on copy), set `AW_HOME` to `tmp_path / "aw_home"`, clear `project_context._RESOLVE_CTX_CACHE` and `project_context._resolve_stored_physical_classes_cached`, and re-anchor returned `run_dir`, `comp`, and `brief_path` paths onto the cloned repository. When overrides are supplied:
     - patch `run.json` (`state`, `waiting_reason`, `loops`, `conflicts`, `working_doc_coverage`) and `findings.json` (`open_material_findings`);
     - when `state` or `waiting_reason` changes, update `events.jsonl` (so `agent_workflows/synth_state.py::replay_run_state` matches `run.json` for terminal states such as `failed`, `cancelled`, and `superseded`) and `state.json` via `agent_workflows/synth_state.py::update_run_state_status`;
     - when `working_spec_body` is supplied, write the spec file through `agent_workflows/artifact_meta.py::apply_in_file_mirror` (preserving `id`, `spec`, and `status="draft"`) with `agent_workflows/synth_state.py::atomic_write_text`, update `<comp>/revisions/<working_doc_id6>-r00.md`, and update `body_sha256` on `run_doc["records"][working_doc_id6]`;
     - re-mirror companion provenance via `agent_workflows/synth_state.py::mirror_companion_provenance`.
  4. Use `_clone_seeded_spec_run` across the tests that currently rebuild identical 3-participant spec runs repeatedly:
     - `test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks` (11 of its 13 runs: the initial clean run, 6 wrong-state runs, and 4 hard-block runs differ only in `state` and `waiting_reason`),
     - `test_fault_injection_after_every_journal_step_and_cancel_after_receipt` (parametrized buckets on the same pytest worker share one worker-cached `include_rejected_candidate=True` seeded repository instead of rebuilding it on every bucket),
     - `test_soft_limitations_and_accept_limitations_rules` (the 4 three-participant cases: `capped-open`, `capped-unverified`, `accepted`, and `conflicts`),
     - `test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances` (all 3 cases),
     - `test_r62_never_touches_reviews_or_advances_past_to_review`, `test_keep_draft_preserves_draft_while_promoting_intermediates`, `test_end_to_end_traceability_link_walker_ac58`, `test_journal_resume_before_write_final_preserves_accept_limitations`, and `test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion`.
  5. Leave structurally distinct setups calling `_seed_spec_run` or `_seed_research_run` directly (each already benefits from `E-01`): `test_all_five_not_multi_model_cases_stay_draft_exit_0`, `test_research_finalize_flush_caps_structure_completeness_and_refusals`, `test_multi_backend_repository_companion_and_home_ac105`, `test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit` (`non_contributing_candidate_idx=2`), the `capnowork` and `zerocand` cases in `test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks`, the `red2of3` (`surviving_indices=[0, 1]`) and `oneacc` (1-participant) cases in `test_soft_limitations_and_accept_limitations_rules`, and the `@pytest.mark.core` fast test `test_r63_citation_keys_and_r64_decision_matrix_fast`. Preserve all assertions and all 4 fault-injection buckets unchanged.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_synth_finalize.py` pass with 0 failures, zero removed tests (re-derived collected count after is greater than or equal to before), preserved coverage across all preview, lock, hard-block, fault-injection, `R-63`/`R-64`, research, and 3-backend scenarios, and a lower measured wall-clock time than the pre-change baseline on the same host.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits, verify types, timings, and the core merge gate, and run both post-commit mutation probes:
  1. Commit the three declared paths via `aw commit 29dob-xef15 -- agent_workflows/artifact_adopt.py agent_workflows/synth_finalize.py tests/test_synth_finalize.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  2. Run `python3 -m mypy agent_workflows`, `python3 -m pytest -m "" tests/test_artifact_adopt.py`, `python3 -m pytest -m "" tests/test_synth_finalize.py` (comparing pass count, collected count, and wall-clock duration against the `E-01` pre-edit baseline), and bare `python3 -m pytest` (the core-tier merge gate).
  3. Run the two post-commit `tools/mutation_probe.py` JSON checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest`, `tests/test_artifact_adopt.py`, and `tests/test_synth_finalize.py` pass with 0 failures and lower wall-clock time in `tests/test_synth_finalize.py` than the `E-01` baseline, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling a single `_seed_spec_run` + `synth_finalize.run_finalize` call (2.09s total) showed 1.10s spent inside `_seed_spec_run` and 0.98s inside `run_finalize`, dominated by 20 calls to `agent_workflows/artifact_adopt.py::repository_id6s` (0.569s, 27% of total), 622 calls to `agent_workflows/project_context.py::_stored_physical_classes` (0.423s), 133 calls to `agent_workflows/artifact_meta.py::check_freshness` (0.309s), and 187 calls to `agent_workflows/artifact_meta.py::legacy_context` (0.231s).
- `agent_workflows/project_context.py::_stored_physical_classes` already consults `agent_workflows/artifact_meta.py::_SCAN_ONCE_LEGACY_CTX` when `agent_workflows/artifact_meta.py::scan_once` is active; `repository_id6s` currently only enters `scan_once()` around `_am.query()` in its indexed branch, leaving the unindexed branch and fallback uncached.
- `tests/test_synth_finalize.py` collects 19 tests across 14 test functions (18 slow tests `>= 0.5s` totaling 69.02s in backlog `93tuh-kah85`, plus 1 fast `@pytest.mark.core` test) and calls `_seed_spec_run` roughly 30 times (including 13 times inside `test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks` at 7.93s, 6 times inside `test_soft_limitations_and_accept_limitations_rules` at 7.27s, 3 times inside `test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances` at 5.09s, and 4 separate builds across the 4 buckets of `test_fault_injection_after_every_journal_step_and_cancel_after_receipt` totaling 23.52s).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_synth_finalize.py` (19 collected tests; 18 slow tests `>= 0.5s` totaling 69.02s in `93tuh-kah85`) rebuilds identical 3-participant seeded spec runs about 25 times via `_seed_spec_run` (~1.1s each) instead of cloning a worker-cached seeded template and applying in-place JSON and file overrides. |
| F-02 | High | Low | Performance | `agent_workflows/artifact_adopt.py::repository_id6s` and read-only pre-journal phases of `agent_workflows/synth_finalize.py::run_finalize` run outside `agent_workflows/artifact_meta.py::scan_once`, causing 622 `_stored_physical_classes` calls and 187 `legacy_context` resolutions for one repository in a single seed+finalize call. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture baseline and wrap read-only repository_id6s and run_finalize phases in scan_once"] --> E2["E-02: Add worker-cached seeded spec-run templates in test_synth_finalize.py"]
    E2 --> E3["E-03: Commit changes, verify mypy, core pytest, and timings, and run 2 mutation probes"]
```

1. **`agent_workflows/artifact_adopt.py` and `agent_workflows/synth_finalize.py` (Remediation Risk: Low):** Capture the pre-edit baseline timing for `tests/test_synth_finalize.py`, then enter `agent_workflows/artifact_meta.py::scan_once` across the read-only inventory in `repository_id6s` and across the strictly read-only pre-journal evaluation and planning phase of `run_finalize` (starting after the `existing_receipt` / `_apply_followup_accept_limitations` early-return branch and exiting before journal persistence and step execution).
2. **`tests/test_synth_finalize.py` (Remediation Risk: Low):** Register `_TEMPLATE_CACHE` via `tests/support.py::register_process_tempdir`, add isolated worker-cached seeded 3-participant spec-run templates (`_get_seeded_spec_run_template` and `_clone_seeded_spec_run`), and migrate repeated 3-participant tests onto them while preserving all assertions and structurally distinct scenarios.
3. **Commit, verify timings and core gate, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy`, bare `python3 -m pytest`, `tests/test_artifact_adopt.py`, and same-host before/after `tests/test_synth_finalize.py` timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/artifact_adopt.py`, `agent_workflows/synth_finalize.py`, and `tests/test_synth_finalize.py`.
- Under-scope: none. Covers backlog `93tuh-kah85` target file #2, its shared `repository_id6s` and `synth_finalize` read-phase bottlenecks, and post-commit mutation probes.

## Required tests / validation

- Same-host before (captured in `E-01` prior to edits) and after `python3 -m pytest -m "" tests/test_synth_finalize.py` collected counts, pass counts, and wall-clock timings.
- Regression verification across `tests/test_artifact_adopt.py`.
- Bare `python3 -m pytest` (core-tier merge gate, pasting the `N passed` summary line).
- `python3 -m mypy agent_workflows` (0 issues).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: adds read-only `scan_once()` scoping in `artifact_adopt.py` and `synth_finalize.py` and caches test fixtures; no command-line interface (CLI) flags, output contracts, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and specification `37jip-mej96` establish all finalization invariants, non-weakening rules, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_artifact_adopt.py` confirming 0 failures, plus confirmation from `python3 -m pytest -m "" tests/test_synth_finalize.py` that all three storage backends (`repository`, `companion`, `home`), all four crash-recovery fault-injection buckets (`0..3`), and the follow-up `--accept-limitations --by-human` transition pass with 0 failures and no stale-cache errors.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-01` prior to edits) and after `python3 -m pytest -m "" tests/test_synth_finalize.py` outputs confirming 0 failures, zero removed tests (re-derived collected count after >= before), preserved preview, locking, hard-block, `R-63`/`R-64`, fault-injection, research, and 3-backend assertions, and a lower measured wall-clock time than the pre-change baseline (historical context: 69.02s sum of `>= 0.5s` calls in `93tuh-kah85`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (`N passed` summary line, 0 failures), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/synth_finalize.py::run_finalize` (`--op return-none`) against `tests/test_synth_finalize.py` and (2) `agent_workflows/artifact_adopt.py::repository_id6s` (`--op return-none`) against `tests/test_artifact_adopt.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 29dob-xef15 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/artifact_adopt.py`, `agent_workflows/synth_finalize.py`, and `tests/test_synth_finalize.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 29dob-xef15 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 29dob-xef15 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 29dob-xef15
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/29dob-xef15.jsonl; use `aw show 29dob-xef15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize repository_id6s scan caching, synth_finalize read phases, and test_synth_finalize fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce repeated repository-context resolution inside `agent_workflows/artifact_adopt.py::repository_id6s` and read-only phases of `agent_workflows/synth_finalize.py::run_finalize`, and eliminate ~25 redundant full `_seed_spec_run` builds in `tests/test_synth_finalize.py` (69.02s baseline) using worker-cached seeded spec-run templates without weakening any preview, locking, hard-block, fault-injection, `R-63`/`R-64`, research, or multi-backend assertion, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reuse `artifact_meta.scan_once` in `artifact_adopt.py` and read-only `synth_finalize.py` phases

- [ ] E-01 Wrap `agent_workflows/artifact_adopt.py::repository_id6s` and read-only evaluation phases in `agent_workflows/synth_finalize.py` with `agent_workflows/artifact_meta.py::scan_once`:
  1. In `agent_workflows/artifact_adopt.py::repository_id6s`, enter `with _am.scan_once():` across the full read-only inventory scan (covering both the indexed `artifact_meta.query` branch, the unindexed `os.walk` branch, and the `check_engine._iter_type_files` fallback) so `agent_workflows/project_context.py::_stored_physical_classes` hits its existing `_SCAN_ONCE_LEGACY_CTX` cache once per call instead of repeating `_config_stat_stamp` and `realpath` 30+ times per `repository_id6s` invocation.
  2. In `agent_workflows/synth_finalize.py::run_finalize`, wrap strictly read-only pre-journal phases (eligibility check, `run_r63_checks`, `_collect_all_published_texts_for_leak_scan`, `evaluate_r64`, and `_classify_run_research_records` up through preview return) in `with _artifact_meta.scan_once():` so the 50+ `resolve_record_path` and 70+ `artifact_meta.read` calls in one finalize share context and freshness checks without spanning any mutating journal step (exit `scan_once()` strictly BEFORE journal execution begins so post-move brief/companion lookups and metadata writes always observe fresh disk state).
  3. Preserve all `repository`, `companion`, and `home` storage-backend semantics (`AC-105`), crash-recovery journal resumption (`AC-92`), and zero-mutation preview guarantees (`apply=False`).
  - Depends on: none
  - Expected outcome: Both `repository_id6s` and `synth_finalize.run_finalize` cut repeated `_stored_physical_classes`, `legacy_context`, and `check_freshness` overhead sharply while keeping all tests in `tests/test_artifact_adopt.py` and `tests/test_synth_finalize.py` passing with 0 failures.
  - Execution state: pending

### Task group 2: Cache seeded spec-run templates in `tests/test_synth_finalize.py`

- [ ] E-02 Introduce worker-cached seeded spec-run templates in `tests/test_synth_finalize.py` and migrate repeated 3-participant fixture setups onto `shutil.copytree` + targeted JSON/file patches without removing or weakening any scenario:
  1. Register `_TEMPLATE_CACHE` temporary directories via `tests/support.py::register_process_tempdir` (with a cache reset callback) instead of bare `atexit.register`.
  2. Add a worker-cached builder `_get_seeded_spec_run_template(*, include_rejected_candidate: bool = False)` (proposed) that runs `_seed_spec_run` once per `(include_rejected_candidate)` key on `_get_template_repo()` inside a process-isolated temporary directory (registered with `tests/support.py::register_process_tempdir`, filtering transient git lock files on copy) and a helper `_clone_seeded_spec_run(tmp_path, monkeypatch, ...)` (proposed) that copies the seeded repo, sets `AW_HOME`, clears `project_context._RESOLVE_CTX_CACHE` / `_resolve_stored_physical_classes_cached`, and applies optional in-place overrides (`state`, `waiting_reason`, `working_loop_outcome`, `open_material_findings`, `unverified_finding_ids`, `conflicts`, `working_spec_body`, `coverage`) directly to `run.json`, `state.json`, `events.jsonl`, `findings.json`, and the working spec file (re-mirroring companion provenance via `synth_state.mirror_companion_provenance`).
  3. Use `_clone_seeded_spec_run` across the tests that currently rebuild identical 3-participant spec runs repeatedly:
     - `test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks` (10 of its 13 runs differ only in `state` and `waiting_reason`),
     - `test_fault_injection_after_every_journal_step_and_cancel_after_receipt` (all 4 parametrized buckets share ONE worker-cached `include_rejected_candidate=True` seeded repo instead of rebuilding it 4 times),
     - `test_soft_limitations_and_accept_limitations_rules` (`capped-open`, `capped-unverified`, `accepted`, and `conflicts` cases),
     - `test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances` (all 3 cases),
     - `test_r62_never_touches_reviews_or_advances_past_to_review`, `test_keep_draft_preserves_draft_while_promoting_intermediates`, `test_end_to_end_traceability_link_walker_ac58`, `test_journal_resume_before_write_final_preserves_accept_limitations`, and `test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion`.
  4. Leave structurally distinct setups (`test_all_five_not_multi_model_cases_stay_draft_exit_0`, `test_research_finalize_flush_caps_structure_completeness_and_refusals`, `test_multi_backend_repository_companion_and_home_ac105`, and the `capnowork`/`zerocand` cases) calling `_seed_spec_run` / `_seed_research_run` directly (which already benefit from `E-01`). Preserve all assertions, all 4 fault-injection buckets, and the `@pytest.mark.core` fast test unchanged.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_synth_finalize.py` pass with 0 failures, zero removed tests, 100% preserved coverage across preview, lock, hard-block, fault-injection, `R-63`/`R-64`, research, and 3-backend scenarios, and a major wall-clock reduction from the 69.02s baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits across the three declared paths via `aw commit 29dob-xef15 -- agent_workflows/artifact_adopt.py agent_workflows/synth_finalize.py tests/test_synth_finalize.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, `tests/test_artifact_adopt.py`, and before-and-after `python3 -m pytest -m "" tests/test_synth_finalize.py` timings, and run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, `tests/test_synth_finalize.py` and `tests/test_artifact_adopt.py` pass with 0 failures and large measured speedup in `tests/test_synth_finalize.py`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling a single `_seed_spec_run` + `synth_finalize.run_finalize` call (2.09s total) showed 1.10s spent inside `_seed_spec_run` and 0.98s inside `run_finalize`, dominated by 20 calls to `agent_workflows/artifact_adopt.py::repository_id6s` (0.569s, 27% of total), 622 calls to `agent_workflows/project_context.py::_stored_physical_classes` (0.423s), 133 calls to `artifact_meta.check_freshness` (0.309s), and 187 calls to `artifact_meta.legacy_context` (0.231s).
- `agent_workflows/project_context.py::_stored_physical_classes` already consults `artifact_meta._SCAN_ONCE_LEGACY_CTX` when `artifact_meta.scan_once()` is active; `repository_id6s` currently only enters `scan_once()` around `_am.query()` in its indexed branch, leaving the unindexed branch and fallback uncached.
- `tests/test_synth_finalize.py` currently calls `_seed_spec_run` roughly 30 times across 18 test cases (including 13 times inside `test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks` at 7.93s, 6 times inside `test_soft_limitations_and_accept_limitations_rules` at 7.27s, 3 times inside `test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances` at 5.09s, and 4 separate builds across the 4 buckets of `test_fault_injection_after_every_journal_step_and_cancel_after_receipt` totaling 23.52s).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_synth_finalize.py` (69.02s across 18 tests) rebuilds identical 3-participant seeded spec runs ~25 times via `_seed_spec_run` (~1.1s each) instead of cloning a worker-cached seeded template and applying in-place JSON/body overrides. |
| F-02 | High | Low | Performance | `agent_workflows/artifact_adopt.py::repository_id6s` and read-only phases of `agent_workflows/synth_finalize.py::run_finalize` run outside `artifact_meta.scan_once()`, causing 622 `_stored_physical_classes` calls and 187 `legacy_context` resolutions for one repository in a single seed+finalize call. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Wrap repository_id6s and read-only synth_finalize phases in scan_once"] --> E2["E-02: Add worker-cached seeded spec-run templates in test_synth_finalize.py"]
    E2 --> E3["E-03: Commit changes, run mypy and timings, and run 2 mutation probes"]
```

1. **`agent_workflows/artifact_adopt.py` and `agent_workflows/synth_finalize.py` (Remediation Risk: Low):** Enter `artifact_meta.scan_once()` across the read-only inventory in `repository_id6s` and across the read-only pre-journal evaluation phase of `run_finalize` (exiting before any mutating journal step).
2. **`tests/test_synth_finalize.py` (Remediation Risk: Low):** Register `_TEMPLATE_CACHE` via `tests/support.py::register_process_tempdir`, add worker-cached seeded 3-participant spec-run templates (`_get_seeded_spec_run_template` and `_clone_seeded_spec_run`), and migrate repeated 3-participant tests onto them while preserving all assertions and structurally distinct scenarios.
3. **Commit, verify timings, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy`, `tests/test_artifact_adopt.py`, and before/after `tests/test_synth_finalize.py` timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/artifact_adopt.py`, `agent_workflows/synth_finalize.py`, and `tests/test_synth_finalize.py`.
- Under-scope: none. Covers backlog `93tuh-kah85` target file #2, its shared `repository_id6s` and `synth_finalize` read-phase bottlenecks, and post-commit mutation probes.

## Required tests / validation

- Before and after `python3 -m pytest -m "" tests/test_synth_finalize.py` pass counts and wall-clock timings.
- Regression verification across `tests/test_artifact_adopt.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: adds read-only `scan_once()` scoping in `artifact_adopt.py` and `synth_finalize.py` and caches test fixtures; no command-line interface (CLI) flags, output contracts, or user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and specification `37jip-mej96` establish all finalization invariants, non-weakening rules, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_artifact_adopt.py` confirming 0 failures, plus confirmation that `tests/test_synth_finalize.py` passes across all three storage backends (`repository`, `companion`, `home`) and all four crash-recovery fault-injection buckets (`0..3`) without stale-cache errors.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_synth_finalize.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before), preserved preview, locking, hard-block, `R-63`/`R-64`, fault-injection, research, and 3-backend assertions, and substantial wall-clock reduction from the 69.02s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/synth_finalize.py::run_finalize` (`--op return-none`) against `tests/test_synth_finalize.py` and (2) `agent_workflows/artifact_adopt.py::repository_id6s` (`--op return-none`) against `tests/test_artifact_adopt.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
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

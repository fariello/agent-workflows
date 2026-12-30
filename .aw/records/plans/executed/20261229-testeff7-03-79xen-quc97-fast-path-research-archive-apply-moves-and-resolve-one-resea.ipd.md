---
id: 79xen-quc97
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/79xen-quc97.jsonl; use `aw show 79xen-quc97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fast-path research_archive apply_moves and _resolve_one_research and deduplicate research_cmd run_set_outcome

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured shared production hot paths that dominate `tests/test_synth_finalize.py` (ranked #4 in backlog `46fuz-mey44` at 26.85s across 17 slow tests; 30.32s across 18 tests `>= 0.5s` isolated on current HEAD) and all synthesis finalization and research-management workflows:

1. Full-tree `agent_workflows/research_index.py::_cached_research_states` scans inside `agent_workflows/research_archive.py::apply_moves` (41 calls taking 0.925s in a single fault-injection bucket, driving 46 `_cached_research_states` SQLite/freshness queries solely to read the current `status` of the moved files).
2. Full-tree `agent_workflows/selectors.py::resolve_for_mutation` scans inside `agent_workflows/research_archive.py::_resolve_one_research` (30 calls taking 0.417s in a single fault-injection bucket) even when the selector is a valid 6-character artifact identifier (`id6`) with a regular log file at `<records_root>/meta/<id6>.jsonl`.
3. Duplicate `agent_workflows/research_cmd.py::_apply_research_meta_events` calls inside `agent_workflows/research_cmd.py::run_set_outcome` and `agent_workflows/research_cmd.py::run_set_priority` (60 calls for 30 invocations, taking 0.385s in a single fault-injection bucket, because apply mode currently runs `plan_set_outcome` / `plan_set_priority` with `dry_run=True` and immediately re-runs `_apply_research_meta_events` with `dry_run=False`).

Add focused behavioral regression tests in `tests/test_synth_finalize.py` and prove unchanged defect detection with two post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add O(1) single-log fast paths in `agent_workflows/research_archive.py`

- [x] E-01 Capture pre-edit baseline timings for `tests/test_synth_finalize.py`, then replace the unconditional `_cached_research_states` scan in `agent_workflows/research_archive.py::apply_moves` and add an O(1) single-log fast path to `agent_workflows/research_archive.py::_resolve_one_research`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` on the unmodified base commit. Record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-03`.
  2. In `agent_workflows/research_archive.py::apply_moves`, remove the unconditional full-tree `RI._cached_research_states(research_root, repo_root=repo_root, include_fields=True)` call and compute `scan_repo = artifact_meta._scan_repo_root(meta_ctx, meta_records)`. For each `Move` `m` in `moves`:
     - Compute `meta_id6 = artifact_meta.file_id6(m.old_path, m.id6 or None)` once and reuse it for both status lookup and `artifact_meta.append`.
     - If `_core.is_valid_artifact_id(meta_id6)` and `log_path = meta_records / "meta" / f"{meta_id6}.jsonl"` is a regular file, attempt an O(1) single-log read inside `try ... except (OSError, ValueError):`: read `lines`, replay `st, _, _, _ = artifact_meta.replay(meta_id6, "research", lines, records_root=meta_records)`, and accept `st` only when `st.type == "research"`, `isinstance(st.path, str) and bool(st.path)`, and `artifact_meta.source_path(st.path, meta_records, scan_repo).resolve() == m.old_path.resolve()`.
     - When accepted, read `raw_status = st.legacy_raw_status if (st.created_at is None and st.legacy_raw_status is not None) else st.status`.
     - Whenever the log file is absent, invalid, non-research, or points to a different path, fall back to `rt = artifact_meta.read_text(m.old_path.read_text(encoding="utf-8"), record_type="research")` and `raw_status = rt.legacy_raw_status if rt.legacy_raw_status is not None else rt.status` identically.
  3. In `agent_workflows/research_archive.py::_resolve_one_research`, before calling `_resolve_research_for_mutation`, attempt an O(1) single-log lookup mirroring `agent_workflows/research_archive.py::plan_transition` when `research_root.is_dir()` and `_core.is_valid_artifact_id(selector)` are true:
     - Resolve `(_meta_ctx, records_root, scan_repo)` via `agent_workflows/research_index.py::_meta_context_for_research_root(research_root, repo_root=repo_root)` and check `log_path = records_root / "meta" / f"{selector}.jsonl"` is a regular file.
     - Inside `try ... except (OSError, ValueError):`, replay `st, _, _, _ = artifact_meta.replay(selector, "research", lines, records_root=records_root)`, verify `st.type == "research"` and `isinstance(st.path, str) and bool(st.path)`, resolve `cand = artifact_meta.source_path(st.path, records_root, scan_repo)`, and confirm `cand.is_file()`.
     - Verify containment (`cand_res = cand.resolve()`, `rroot_res = research_root.resolve()`, `cand_res != rroot_res`, `rel = cand_res.relative_to(rroot_res)`) and construct `cand_path = research_root / rel` preserving caller prefix.
     - Confirm `cand_path.name != "README.md"`, `R.companion_owner_stem(cand_path, research_root) is None`, and `R.parse_name(cand_path.name)` succeeds with `parsed.id6 == selector`. Return `(cand_path, None)` on match.
     - Fall back to `_resolve_research_for_mutation` on any miss, `parsed is None` (including when `allow_name_invalid=True`, so `_log_backed_research_state` remains the sole validator for name-invalid files), non-id6 selector, or error so unlogged legacy files, malformed names, and error messages behave identically.
  - Depends on: none
  - Expected outcome: `apply_moves` and `_resolve_one_research` avoid full-tree SQLite and selector scans for valid log-backed research documents while preserving exact fallback behavior for unlogged legacy files, mismatched paths, `README.md`, malformed names (`allow_name_invalid=True`), and relative or symlinked `research_root` paths.
  - Execution state: performed

### Task group 2: Eliminate duplicate `dry_run=True` + `dry_run=False` work in `agent_workflows/research_cmd.py`

- [x] E-02 Deduplicate metadata writes in `agent_workflows/research_cmd.py::run_set_outcome` and `agent_workflows/research_cmd.py::run_set_priority`:
  1. In `agent_workflows/research_cmd.py`, extract two shared validation and target-resolution helpers without calling `_apply_research_meta_events`:
     - `_resolve_set_outcome_target` validates `outcome in R.OUTCOMES` (when provided), checks every `consumed_by` token with `_refuse_unsafe_descriptive`, resolves `target` via `agent_workflows/research_archive.py::_resolve_one_research(..., verb="set-outcome")`, builds `fields = _outcome_update_fields(outcome, consumed_by, clear_consumed)`, rejects empty `fields` (`"nothing to set (provide --to and/or --consumed-by)"`), and returns `(target, fields, err)`.
     - `_resolve_set_priority_target` validates `to` against `backlog.PRIORITIES` (unless `to in (None, "-")`), resolves `target` via `agent_workflows/research_archive.py::_resolve_one_research(..., verb="set-priority")`, builds `events = _priority_events(to)`, and returns `(target, events, err)`.
  2. Keep `plan_set_outcome` and `plan_set_priority` calling those helpers followed by `_apply_research_meta_events(..., dry_run=True)` so their public signatures and return values remain unchanged for all callers and tests.
  3. Update `run_set_outcome` and `run_set_priority` so preview mode (`not apply`) runs `plan_set_outcome` / `plan_set_priority` once (preserving exact `--- would update ... ---` output, dry-run metadata validation, and error messages) while apply mode (`apply=True`) calls the shared validation/target-resolution helper once and then calls `_apply_research_meta_events(..., dry_run=False)` once (eliminating the redundant `dry_run=True` `artifact_meta.append` pass while keeping exact exit codes, `error:` diagnostics, and `updated <rel>` output).
  - Depends on: E-01
  - Expected outcome: Apply-mode `run_set_outcome` and `run_set_priority` execute `_apply_research_meta_events` once instead of twice per call while preserving identical validation, preview output, and error reporting.
  - Execution state: performed

### Task group 3: Add behavioral regression tests in `tests/test_synth_finalize.py`

- [x] E-03 Add focused behavioral regression tests in `tests/test_synth_finalize.py` without deleting any existing test function, fault-injection bucket, backend, or assertion:
  1. Add behavioral regression tests in `tests/test_synth_finalize.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/research_archive.py::apply_moves` transitions status, outcome, and consumed-by accurately for both log-backed research documents (O(1) replay path) and unlogged legacy research documents (front-matter fallback path), leaving the file at its expected destination with matching metadata state; and
     - (b) `agent_workflows/research_archive.py::_resolve_one_research` resolves both a log-backed research `id6` (including under a relative `research_root`) and an unlogged legacy research `id6` identically, and both `agent_workflows/research_cmd.py::run_set_outcome` and `agent_workflows/research_cmd.py::run_set_priority` return identical validation errors on invalid inputs, leave disk untouched in preview mode, and persist updated fields (`outcome`, `consumed_by`, and `priority`) accurately under `--apply`.
  2. Keep every existing test function, all 4 fault-injection buckets, all 3 backends (`repository`, `companion`, `home`), and all 5 not-multi-model cases in `tests/test_synth_finalize.py` 100% intact (zero deleted tests or assertions).
  - Depends on: E-01, E-02
  - Expected outcome: All tests in `tests/test_synth_finalize.py` pass with 0 failures, zero deleted tests or assertions, and measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: performed

### Task group 4: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, `tests/test_research_descriptive_safety.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, `tests/test_record_placement.py`), same-host post-edit `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared paths via `aw commit 79xen-quc97 -- agent_workflows/research_archive.py agent_workflows/research_cmd.py tests/test_synth_finalize.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured speedup on `tests/test_synth_finalize.py`, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_synth_finalize.py` at 30.32s across 18 tests `>= 0.5s` (26.85s across 17 tests in backlog `46fuz-mey44` at `4a2132d67`).
- `cProfile` on `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]` (5.43s call; 3.528s in `run_finalize`) showed:
  - 41 calls to `agent_workflows/research_archive.py::apply_moves` taking 0.925s, driven by 46 calls to `agent_workflows/research_index.py::_cached_research_states` (0.376s);
  - 30 calls to `agent_workflows/research_cmd.py::run_set_outcome` taking 0.872s, driven by 30 calls to `agent_workflows/research_archive.py::_resolve_one_research` -> `agent_workflows/selectors.py::resolve_for_mutation` (0.417s) and 60 calls (2 per invocation) to `agent_workflows/research_cmd.py::_apply_research_meta_events` (0.385s).
- Executed Wave 6 plan `67cif-cos34` already proved the exact O(1) single-log `artifact_meta.replay` + `research_root / rel` prefix-preservation pattern inside `agent_workflows/research_archive.py::plan_transition`.
- `agent_workflows/research_archive.py::_log_backed_research_state` enforces additional metadata checks (`set`, `research_kind`, integer `order in 0..999`) for name-invalid files under `allow_name_invalid=True`, so `_resolve_one_research` must fall back to `_resolve_research_for_mutation` whenever `R.parse_name(cand_path.name)` fails.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/research_archive.py::apply_moves` runs a full-tree `research_index._cached_research_states` scan on every call (46 calls / 0.376s in one fault-injection bucket) even though each `Move` names its `id6` and `old_path`. |
| F-02 | High | Low | Performance | `agent_workflows/research_archive.py::_resolve_one_research` routes valid single-id6 lookups through full-tree `selectors.resolve_for_mutation` (30 calls / 0.417s in one fault-injection bucket) instead of an O(1) single-log fast path. |
| F-03 | High | Low | Performance | `agent_workflows/research_cmd.py::run_set_outcome` and `run_set_priority` run `_apply_research_meta_events(..., dry_run=True)` via `plan_set_*` and then immediately run `_apply_research_meta_events(..., dry_run=False)` again in apply mode (60 calls for 30 invocations / 0.385s). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    SO["research_cmd.run_set_outcome / run_set_priority"] --> RES["research_archive._resolve_one_research"]
    RES --> LOG{"Valid id6 and meta/<id6>.jsonl exists?"}
    LOG -- "Yes" --> O1["O(1) artifact_meta.replay + valid-name & containment check"]
    LOG -- "No" --> SEL["Fallback: _resolve_research_for_mutation"]
    O1 --> MODE{"apply=True?"}
    SEL --> MODE
    MODE -- "No (preview)" --> DRY["Single _apply_research_meta_events(dry_run=True)"]
    MODE -- "Yes (apply)" --> APP["Single _apply_research_meta_events(dry_run=False)"]
    AM["research_archive.apply_moves"] --> MLOG{"Per-move meta/<id6>.jsonl exists?"}
    MLOG -- "Yes" --> MO1["O(1) artifact_meta.replay + stored-path match"]
    MLOG -- "No" --> MFB["Fallback: artifact_meta.read_text"]
```

1. **`agent_workflows/research_archive.py` (Remediation Risk: Low):** Replace the unconditional `_cached_research_states` query in `apply_moves` with per-move O(1) single-log `artifact_meta.replay` plus stored-path verification (with `read_text` fallback), and add an O(1) single-log fast path to `_resolve_one_research` (mirroring `plan_transition` for valid-named files, with `_resolve_research_for_mutation` fallback for unlogged, non-id6, or name-invalid cases).
2. **`agent_workflows/research_cmd.py` (Remediation Risk: Low):** Extract shared target-resolution helpers so `run_set_outcome` and `run_set_priority` execute `_apply_research_meta_events` once per call (either `dry_run=True` for preview or `dry_run=False` for apply) while keeping `plan_set_outcome` and `plan_set_priority` unchanged.
3. **`tests/test_synth_finalize.py` (Remediation Risk: Low):** Add behavioral regression tests covering `apply_moves` log-backed vs unlogged parity, `_resolve_one_research` O(1) vs fallback parity (including relative `research_root`), and `run_set_outcome` / `run_set_priority` preview vs apply parity.
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites (`tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, `tests/test_research_descriptive_safety.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, `tests/test_record_placement.py`), bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/research_archive.py`, `agent_workflows/research_cmd.py`, and `tests/test_synth_finalize.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target file #4 (`tests/test_synth_finalize.py`) and the three measured shared research-finalization bottlenecks, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums, plus `git diff tests/test_synth_finalize.py` confirming zero deleted tests, buckets, backends, or assertions and zero code-pinning checks.
- Regression suites: `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, `tests/test_research_descriptive_safety.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, and `tests/test_record_placement.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal research transition lookup and command deduplication without changing Command-Line Interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Wave 6 plan `67cif-cos34` establish all research-archive fast-path, fallback, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_research_archive.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py tests/test_readers_record_modules.py tests/test_record_placement.py` and the new `apply_moves` and `_resolve_one_research` behavioral parity tests in `tests/test_synth_finalize.py` confirming 0 failures across log-backed and unlogged research documents.
  - Observed evidence: (1) `python3 -m pytest -m "" tests/test_research_archive.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py tests/test_readers_record_modules.py tests/test_record_placement.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `73 passed in 5.07s`. (2) `python3 -m pytest -m "" tests/test_synth_finalize.py::test_apply_moves_log_backed_and_unlogged_legacy_parity tests/test_synth_finalize.py::test_resolve_one_research_and_set_outcome_priority_preview_apply_parity` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `2 passed in 2.51s`, confirming 0 failures across log-backed O(1) replay and unlogged front-matter/selector fallback research documents (including relative `research_root`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_research_cmd_create.py tests/test_research_priority.py tests/test_research_descriptive_safety.py` and the new `run_set_outcome` and `run_set_priority` preview vs apply behavioral tests in `tests/test_synth_finalize.py` confirming 0 failures, identical validation errors, untouched disk on preview, and persisted `outcome`, `consumed_by`, and `priority` under `--apply`.
  - Observed evidence: (1) `python3 -m pytest -m "" tests/test_research_cmd_create.py tests/test_research_priority.py tests/test_research_descriptive_safety.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `55 passed in 3.29s`. (2) `python3 -m pytest -m "" tests/test_synth_finalize.py::test_apply_moves_log_backed_and_unlogged_legacy_parity tests/test_synth_finalize.py::test_resolve_one_research_and_set_outcome_priority_preview_apply_parity` (exit 0): `2 passed in 2.51s`, verifying identical exit code 2 validation errors across preview and apply (`outcome must be one of`, `nothing to set`, `priority must be one of`, and `has no metadata log` for unlogged legacy docs), byte-for-byte untouched disk in preview mode, and persisted `outcome`, `consumed_by`, and `priority` (including `-` clears) under `--apply`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_synth_finalize.py` confirming zero deleted tests, fault-injection buckets, backends, or assertions and zero code-pinning checks.
  - Observed evidence: Same-host `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` before/after: (1) Pre-edit baseline on `7fc0cca36a38b0f1e1b82f0c60bc8105923f9028`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `25 passed in 10.58s`; `>= 0.5s` call-duration count = `17`, sum = `29.88s` (top 5: `3.31s` `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]`, `2.84s` `test_soft_limitations_and_accept_limitations_rules`, `2.53s` `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]`, `2.50s` `test_all_five_not_multi_model_cases_stay_draft_exit_0`, `2.33s` `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]`). (2) Post-edit (including 2 new regression tests): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `27 passed in 8.56s` (`-2.02s` wall clock / `-19.1%`); `>= 0.5s` call-duration count = `18`, sum = `26.94s` (`-2.94s` / `-9.8%`; top 5: `3.01s` `test_all_five_not_multi_model_cases_stay_draft_exit_0`, `2.88s` `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]`, `2.59s` `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]`, `2.35s` `test_soft_limitations_and_accept_limitations_rules`, `1.92s` `test_multi_backend_repository_companion_and_home_ac105[home]`). (3) `git diff --stat 7fc0cca36a38b0f1e1b82f0c60bc8105923f9028..56280c9eedb7175369ecf2a07732d68efb028df9 -- tests/test_synth_finalize.py`: `1 file changed, 373 insertions(+)` (0 deleted lines). Zero deleted tests, fault-injection buckets, backends, or assertions, and zero `inspect`/`ast`/regex/line-count code-pinning checks.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/research_archive.py::apply_moves --op raise --format json -- -n auto -m "" tests/test_synth_finalize.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/research_cmd.py::run_set_outcome --op raise --format json -- -n auto -m "" tests/test_synth_finalize.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence: (1) Post-`E-03` commit `git rev-parse HEAD`: `56280c9eedb7175369ecf2a07732d68efb028df9` (`aw commit 79xen-quc97`: 3 declared paths `agent_workflows/research_archive.py`, `agent_workflows/research_cmd.py`, `tests/test_synth_finalize.py`). (2) `python3 -m mypy agent_workflows` (exit 0): `Success: no issues found in 272 source files`. (3) Bare `python3 -m pytest` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `4059 passed, 1 skipped, 7 warnings in 27.70s`. (4) Probe 1 (`agent_workflows/research_archive.py::apply_moves --op raise`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "56280c9eedb7175369ecf2a07732d68efb028df9", "mutant_failing": 26, "newly_failing": ["tests.test_synth_finalize::test_all_five_not_multi_model_cases_stay_draft_exit_0", "tests.test_synth_finalize::test_apply_moves_log_backed_and_unlogged_legacy_parity", "tests.test_synth_finalize::test_end_to_end_traceability_link_walker_ac58", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]", "tests.test_synth_finalize::test_finalize_multisyn_r64_distinct_models_not_inflated", "tests.test_synth_finalize::test_finalize_multisyn_research_classification_and_maintainer_provenance", "tests.test_synth_finalize::test_finalize_multisyn_spec_research_leak_scan_provenance_and_r64", "tests.test_synth_finalize::test_journal_resume_before_write_final_preserves_accept_limitations", "tests.test_synth_finalize::test_keep_draft_preserves_draft_while_promoting_intermediates", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[companion]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[home]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[repository]", "tests.test_synth_finalize::test_plan_transition_fast_path_and_unlogged_fallback_parity", "tests.test_synth_finalize::test_post_move_companion_writes_after_research_promote_brief", "tests.test_synth_finalize::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks", "tests.test_synth_finalize::test_r62_never_touches_reviews_or_advances_past_to_review", "tests.test_synth_finalize::test_r63_citation_keys_and_r64_decision_matrix_fast"], "newly_failing_total": 26, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_finalize.py"], "target": "agent_workflows/research_archive.py::apply_moves", "verdict": "killed", "wall_s": 83.2}`. (5) Probe 2 (`agent_workflows/research_cmd.py::run_set_outcome --op raise`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "56280c9eedb7175369ecf2a07732d68efb028df9", "mutant_failing": 21, "newly_failing": ["tests.test_synth_finalize::test_all_five_not_multi_model_cases_stay_draft_exit_0", "tests.test_synth_finalize::test_end_to_end_traceability_link_walker_ac58", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]", "tests.test_synth_finalize::test_finalize_multisyn_r64_distinct_models_not_inflated", "tests.test_synth_finalize::test_finalize_multisyn_research_classification_and_maintainer_provenance", "tests.test_synth_finalize::test_finalize_multisyn_spec_research_leak_scan_provenance_and_r64", "tests.test_synth_finalize::test_journal_resume_before_write_final_preserves_accept_limitations", "tests.test_synth_finalize::test_keep_draft_preserves_draft_while_promoting_intermediates", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[companion]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[home]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[repository]", "tests.test_synth_finalize::test_post_move_companion_writes_after_research_promote_brief", "tests.test_synth_finalize::test_r62_never_touches_reviews_or_advances_past_to_review", "tests.test_synth_finalize::test_research_finalize_flush_caps_structure_completeness_and_refusals", "tests.test_synth_finalize::test_resolve_one_research_and_set_outcome_priority_preview_apply_parity", "tests.test_synth_finalize::test_soft_limitations_and_accept_limitations_rules", "tests.test_synth_finalize::test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit"], "newly_failing_total": 21, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_finalize.py"], "target": "agent_workflows/research_cmd.py::run_set_outcome", "verdict": "killed", "wall_s": 79.93}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 79xen-quc97 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/research_archive.py`, `agent_workflows/research_cmd.py`, and `tests/test_synth_finalize.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 79xen-quc97 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 79xen-quc97 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

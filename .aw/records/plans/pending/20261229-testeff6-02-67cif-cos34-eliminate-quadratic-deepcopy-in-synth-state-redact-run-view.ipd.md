---
id: 67cif-cos34
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/67cif-cos34.jsonl; use `aw show 67cif-cos34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Eliminate quadratic deepcopy in synth_state redact_run_view, fast-path research_archive plan_transition, and optimize test_synth_finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate two measured shared production hot paths that dominate `tests/test_synth_finalize.py` (36.15s across 20 tests in backlog `24hat-yih93`; 32.64s isolated) and all synthesis finalization workflows:

1. Quadratic `copy.deepcopy` overhead inside `agent_workflows/synth_state.py::redact_run_view` and `agent_workflows/synth_state.py::_sanitize_value`, which currently invokes `agent_workflows/project_context.py::redact_public_context` (itself calling `copy.deepcopy`) once at top level and again on every nested dictionary in the JavaScript Object Notation (JSON) tree while re-resolving `Path(repo_root).resolve()` on every path string.
2. Double repository scans inside `agent_workflows/research_archive.py::plan_transition`, which currently calls `agent_workflows/research_archive.py::_all_docs` (running `research_root.rglob("*.md")` into `.data` companion trees and calling `agent_workflows/research_index.py::_cached_research_states`), discards the loaded metadata, and then calls `agent_workflows/research_archive.py::plan_transition_for_path` (which calls `_cached_research_states` and reads the file from disk a second time).

Also cache the remaining two uncached subcases (`case2-one-survivor-of-three` and `case4-one-participant-hidden-incumbent`) in `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0`, use `copy_function=shutil.copy` where file timestamps are not asserted, add focused behavioral regression tests, and prove unchanged defect detection with two post-commit `tools/mutation_probe.py` runs. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Eliminate quadratic deepcopy in `synth_state.py` and double-scan in `research_archive.py`

- [x] E-01 Capture pre-edit baseline timings for `tests/test_synth_finalize.py`, then remove quadratic `copy.deepcopy` and repeated `Path.resolve()` calls in `agent_workflows/synth_state.py::redact_run_view` and `agent_workflows/synth_state.py::_sanitize_value`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-03`.
  2. In `agent_workflows/synth_state.py`, resolve `repo_root_resolved = Path(repo_root).resolve()` once at entry in `redact_run_view` and at top-level entry in `_sanitize_value` (passing the pre-resolved path down via an optional internal parameter so direct callers such as `agent_workflows/synth_state.py::append_event` preserve the existing keyword signature and also avoid per-node `Path.resolve()` calls).
  3. Replace the top-level `project_context.redact_public_context(copy.deepcopy(dict(payload)))` and per-node `project_context.redact_public_context(cleaned)` calls with single-pass redaction inside `_sanitize_value` on freshly constructed dictionaries. Apply all six rules of `agent_workflows/project_context.py::redact_public_context`: `target_repo`, `effective_aw_home`, `logical_roots`, `physical_classes`, truthy `permitted_commit_destinations` entries, and path-like `provenance[*]["detail"]` values. Check truthiness for `permitted_commit_destinations` entries and path-like markers (`/`, `\`, `~`, `home`, `user`) for `provenance[*]["detail"]` on the raw values before path relativization so a direct child of `repo_root` inside `provenance[*]["detail"]` (or a mapping whose private keys are stripped) still redacts to `<REDACTED_LOCAL_PATH>` identically to the prior implementation. Never mutate the caller's `payload` or nested containers, and preserve `agent_workflows/synth_state.py::_PRIVATE_COMPANION_KEYS` stripping and `_HOME_PATH_RE` redaction identically.
  - Depends on: none
  - Expected outcome: `redact_run_view` produces output byte-identical to the prior implementation without mutating inputs, while eliminating `O(N * depth)` `copy.deepcopy` allocations across `mirror_companion_provenance`, `append_event`, and `_persist_journal`.
  - Execution state: performed

- [x] E-02 Add an O(1) log-backed fast path to `agent_workflows/research_archive.py::plan_transition` and prune `.data` companion directories in `agent_workflows/research_archive.py::_all_docs`:
  1. Import `os` in `agent_workflows/research_archive.py`. In `agent_workflows/research_archive.py::_all_docs`, replace `sorted(research_root.rglob("*.md"))` with `os.walk(research_root, followlinks=False)` collecting `.md` files, pruning non-symlinked directories whose name ends with `agent_workflows/research_contract.py::COMPANION_SUFFIX` and whose stem parses with `agent_workflows/research_contract.py::parse_name(stem + ".md")`, sorting collected Markdown paths deterministically, and keeping the `R.companion_owner_stem(p, research_root)` check as a backstop.
  2. In `agent_workflows/research_archive.py::plan_transition_for_path`, accept optional keyword arguments `state: Optional[artifact_meta.State] = None` and `fm: Optional[Dict[str, object]] = None` (both default `None`). When `fm` is provided, use it directly without calling `agent_workflows/research_index.py::_cached_research_states` or re-reading the file from disk. When `fm` is `None` and `state` is provided, read `text` and derive frontmatter via `agent_workflows/research_index.py::_state_to_frontmatter(state, text, parsed=parsed)` without calling `_cached_research_states`. When both are `None`, retain the existing `_cached_research_states` call unchanged.
  3. In `agent_workflows/research_archive.py::plan_transition`, before calling `_all_docs(research_root)`, attempt a direct O(1) single-log lookup when `id6` is a valid artifact identifier (`_core.is_valid_artifact_id(id6)`): resolve `(_meta_ctx, records_root, scan_repo)` via `agent_workflows/research_index.py::_meta_context_for_research_root(research_root)` and check `log_path = records_root / "meta" / f"{id6}.jsonl"` exists as a regular file. Inside `try ... except (OSError, ValueError):`, read `lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)`, replay `st, _, _, _ = artifact_meta.replay(id6, "research", lines, records_root=records_root)` (avoiding SQLite opens and full-tree `check_freshness` scans), verify `st.type == "research"` and `isinstance(st.path, str) and bool(st.path)`, and resolve `cand = artifact_meta.source_path(st.path, records_root, scan_repo)`. Confirm `cand.is_file()`, compute `cand_res = cand.resolve()` and `rroot_res = research_root.resolve()`, confirm `cand_res != rroot_res` and `rel = cand_res.relative_to(rroot_res)`, build `cand_path = research_root / rel` to preserve the caller's `research_root` prefix (relative or symlinked), confirm `R.companion_owner_stem(cand_path, research_root) is None`, and confirm `parsed, _ = R.parse_name(cand_path.name)` succeeds with `parsed.id6 == id6`. When all checks pass, return `plan_transition_for_path(research_root, cand_path, new_status, state=st)` directly. Whenever any check fails or raises `(OSError, ValueError)` (unlogged legacy file, missing or corrupt log, non-research log, moved file, or mismatched path), fall back to `_all_docs(research_root)` and pass the already-loaded `fm` as `plan_transition_for_path(research_root, match, new_status, fm=match_fm)` so `_cached_research_states` is never called twice.
  - Depends on: E-01
  - Expected outcome: `plan_transition` resolves log-backed research documents in true O(1) via single-file `artifact_meta.replay` without opening SQLite, running freshness scans, or scanning `_all_docs`, preserves relative and symlinked `research_root` prefixes on `Move.old_path`, resolves unlogged legacy files identically through the `_all_docs` fallback without calling `_cached_research_states` twice, and skips descending into `.data` companion directories in `_all_docs`.
  - Execution state: performed

### Task group 2: Cache remaining subcase fixtures and add behavioral regression tests in `tests/test_synth_finalize.py`

- [x] E-03 Optimize remaining uncached setups in `tests/test_synth_finalize.py` and add behavioral regression tests without deleting any existing test function, bucket, or assertion:
  1. In `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0`, add worker-cached variant templates (registered via `tests/support.py::register_process_tempdir`) for `case2-one-survivor-of-three` (preserving `surviving_indices=[0]` and `include_matrix=False`) and `case4-one-participant-hidden-incumbent` (preserving the single `opus` participant, `has_hidden_incumbent=True`, and `include_matrix=True`) so all five cases clone from cached templates instead of rebuilding git repositories from scratch.
  2. In `tests/test_synth_finalize.py`, pass `copy_function=shutil.copy` to `shutil.copytree` across all template and clone helpers (`_init_repo`, `_get_seeded_spec_run_template`, `_clone_seeded_spec_run`, `_get_seeded_spec_variant_template`, `_clone_seeded_spec_variant`, `_get_seeded_research_run_template`, and `_clone_seeded_research_run`), where file timestamps and extended attributes are not asserted, preserving all template-isolation guarantees.
  3. Add focused behavioral regression tests in `tests/test_synth_finalize.py` (no `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/synth_state.py::redact_run_view` redacts nested `target_repo`, `effective_aw_home`, `logical_roots`, `physical_classes`, truthy `permitted_commit_destinations` entries, `provenance[*]["detail"]` (including a direct child path under `repo_root`), private companion keys, and home paths with exact parity against `agent_workflows/project_context.py::redact_public_context` while leaving the caller's input dictionary completely unmutated; and
     - (b) `agent_workflows/research_archive.py::plan_transition` resolves a log-backed research document (fast path, including with a relative `research_root` so `Move.old_path.relative_to(research_root)` succeeds) and an unlogged legacy research document (fallback path) to identical `Move` targets.
  - Depends on: E-01, E-02
  - Expected outcome: All tests in `tests/test_synth_finalize.py` pass with 0 failures, zero deleted test functions, buckets, or assertions, preserved coverage across all 4 fault-injection buckets, all 3 backends (`repository`, `companion`, `home`), and all 5 not-multi-model cases, and measurably lower wall-clock time and `>= 0.5s` call-duration sum than the `E-01` baseline.
  - Execution state: performed

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_synth_state.py`, `tests/test_research_archive.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, `tests/test_record_placement.py`), same-host post-edit `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green `E-01` through `E-03` edits across the three declared paths via `aw commit 67cif-cos34 -- agent_workflows/synth_state.py agent_workflows/research_archive.py tests/test_synth_finalize.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JSON checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction against the `E-01` baseline, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_synth_finalize.py` at 32.64s across 18 tests `>= 0.5s` (36.15s across 20 tests in backlog `24hat-yih93`), dominated by `test_all_five_not_multi_model_cases_stay_draft_exit_0` (3.48s), `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0..3]` (3.32s, 2.49s, 2.51s, 3.24s = 11.56s), and `test_soft_limitations_and_accept_limitations_rules` (2.76s).
- `cProfile` on `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]` (5.91s test call) showed:
  - 52 calls to `agent_workflows/research_archive.py::plan_transition` taking 1.047s (calling `_all_docs` 52 times for 0.718s and `research_index._cached_research_states` 150 times for 1.013s); and
  - 215 calls to `agent_workflows/synth_state.py::redact_run_view` taking 0.596s (invoked from `mirror_companion_provenance` and `_write_json_clean`) because `project_context.redact_public_context` performs a `copy.deepcopy` on every call and `_sanitize_value` invokes it at every nested dictionary node.
- `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0` still rebuilds `case2-one-survivor-of-three` and `case4-one-participant-hidden-incumbent` from scratch (`_init_repo` + `_seed_spec_run`).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/research_archive.py::plan_transition` walks all research documents via `_all_docs` (using `rglob("*.md")` without pruning `.data` dirs) and then calls `plan_transition_for_path`, triggering `_cached_research_states` twice per transition (1.047s in a single fault-injection bucket). |
| F-02 | High | Low | Performance | `agent_workflows/synth_state.py::redact_run_view` and `_sanitize_value` call `project_context.redact_public_context` (which calls `copy.deepcopy`) at top level and on every nested dictionary, creating `O(N * depth)` deepcopy overhead (0.596s in a single fault-injection bucket). |
| F-03 | Low | Low | Performance | `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0` leaves 2 of 5 subcases uncached and uses `shutil.copy2` default in template clones. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    PT["plan_transition(research_root, id6, new_status)"] --> VID{"Valid id6 and meta/<id6>.jsonl exists?"}
    VID -- "Yes" --> REPLAY["artifact_meta.replay(id6, research, lines) and verify research_root containment"]
    REPLAY --> MATCH{"Type is research, file exists, non-companion, parsed.id6 matches?"}
    MATCH -- "Yes" --> FAST["Build research_root / rel and call plan_transition_for_path(..., state=st) in O(1)"]
    MATCH -- "No" --> FALL["Fallback: _all_docs(research_root) with os.walk pruning .data dirs"]
    VID -- "No" --> FALL
    FALL --> PASS["Pass resolved fm once into plan_transition_for_path(..., fm=match_fm)"]
```

1. **`agent_workflows/synth_state.py` (Remediation Risk: Low):** Replace redundant top-level and per-node `project_context.redact_public_context` deepcopies in `redact_run_view` / `_sanitize_value` with single-pass redaction on newly constructed dictionaries (checking raw `provenance[*]["detail"]` and truthy `permitted_commit_destinations` entries before path relativization) and single `Path(repo_root).resolve()`.
2. **`agent_workflows/research_archive.py` (Remediation Risk: Low):** Import `os`, prune non-symlinked valid `.data` companion directories via `os.walk` in `_all_docs`, accept optional `state` and `fm` keyword arguments in `plan_transition_for_path`, and add an O(1) single-log `artifact_meta.replay` fast path in `plan_transition` (preserving `research_root`'s lexical prefix via `research_root / rel`) with automatic fallback to `_all_docs` passing `fm=match_fm`.
3. **`tests/test_synth_finalize.py` (Remediation Risk: Low):** Cache the remaining two not-multi-model subcase templates via `tests/support.py::register_process_tempdir`, pass `copy_function=shutil.copy` across all template and clone `shutil.copytree` helpers, and add behavioral regression tests for `redact_run_view` non-mutation/redaction parity (including direct-child `repo_root` `provenance[*]["detail"]`) and `plan_transition` fast-path/fallback parity (including relative `research_root`).
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites (including `tests/test_synth_state.py` and `tests/test_research_companion.py`), bare `python3 -m pytest`, and same-host post-edit `--durations=0` timings against the `E-01` baseline; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/synth_state.py`, `agent_workflows/research_archive.py`, and `tests/test_synth_finalize.py`.
- Under-scope: none. Covers backlog `24hat-yih93` target file #1 (`tests/test_synth_finalize.py`) and the two measured shared production hot paths (`synth_state.redact_run_view` and `research_archive.plan_transition`), backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums, plus `git diff tests/test_synth_finalize.py` confirming zero deleted test functions, buckets, or assertions and zero code-pinning checks.
- Regression suites: `tests/test_synth_state.py`, `tests/test_research_archive.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, and `tests/test_record_placement.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal redaction traversal, research-transition lookup, and test fixture caching without changing CLI flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `25tod-qab19` establish all finalization invariants, non-weakening rules, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_synth_state.py`, the new `redact_run_view` behavioral parity and non-mutation test in `tests/test_synth_finalize.py` (covering direct-child `repo_root` `provenance[*]["detail"]` and truthy `permitted_commit_destinations` parity), plus `tests/test_synth_finalize.py` leak-scan and provenance tests confirming 0 failures and exact parity with `project_context.redact_public_context`.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_synth_state.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `7 passed in 2.49s`
    - `python3 -m pytest -o addopts="" tests/test_synth_finalize.py -k "redact_run_view_single_pass or leak_scan_provenance or r63_deterministic_checks"` (exit 0):
      `collected 25 items / 22 deselected / 3 selected`
      `tests/test_synth_finalize.py ...                                         [100%]`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3 passed, 22 deselected in 1.58s`
    - Confirmed `test_redact_run_view_single_pass_parity_and_non_mutation` verifies exact parity with `project_context.redact_public_context` across nested `target_repo`, `effective_aw_home`, `logical_roots`, `physical_classes`, truthy `permitted_commit_destinations` (including a private-key-only mapping), and `provenance[*]["detail"]` (including a direct child path under `repo_root`), plus private companion key stripping, home-path redaction, and caller input non-mutation.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_research_archive.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py tests/test_readers_record_modules.py tests/test_record_placement.py` and the new `plan_transition` fast-path/fallback behavioral test in `tests/test_synth_finalize.py` confirming 0 failures across log-backed (including relative `research_root`) and unlogged research documents.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_research_archive.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py tests/test_readers_record_modules.py tests/test_record_placement.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `73 passed in 7.21s`
    - `python3 -m pytest -o addopts="" tests/test_synth_finalize.py -k "plan_transition_fast_path"` (exit 0):
      `collected 25 items / 24 deselected / 1 selected`
      `tests/test_synth_finalize.py .                                           [100%]`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `1 passed, 24 deselected in 0.61s`
    - Confirmed `test_plan_transition_fast_path_and_unlogged_fallback_parity` verifies identical `Move` targets across the O(1) log-backed fast path (with relative `research_root` so `Move.old_path.relative_to(research_root)` succeeds) and the `_all_docs` unlogged fallback path, plus `.data` companion Markdown pruning in `_all_docs`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_synth_finalize.py` confirming zero deleted test functions, buckets, or assertions across all 4 fault-injection buckets, all 3 backends, and all 5 not-multi-model cases, and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`1fb6d16d836b8b059dfe395e256346e3e98d88e4`), `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      Top calls: `3.58s` (`test_fault_injection...[0]`), `3.48s` (`test_fault_injection...[1]`), `3.37s` (`test_soft_limitations_and_accept_limitations_rules`), `3.04s` (`test_fault_injection...[3]`), `3.02s` (`test_fault_injection...[2]`), `2.98s` (`test_all_five_not_multi_model_cases_stay_draft_exit_0`), `2.27s` (`test_todo_placeholder...`).
      `>= 0.50s` call-duration total: 20 calls summing to `36.89s`.
      Summary: `23 passed in 10.89s`
    - Post-edit (`adc1eabef679d61d50bdfd2ce45ba83e585be1b5`), `python3 -m pytest -m "" --durations=0 tests/test_synth_finalize.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      Top calls: `2.98s` (`test_all_five_not_multi_model_cases_stay_draft_exit_0`), `2.81s` (`test_fault_injection...[1]`), `2.79s` (`test_fault_injection...[3]`), `2.58s` (`test_fault_injection...[0]`), `2.47s` (`test_fault_injection...[2]`), `2.37s` (`test_soft_limitations_and_accept_limitations_rules`), `1.50s` (`test_research_finalize_flush_caps_structure_completeness_and_refusals`).
      `>= 0.50s` call-duration total: 18 calls summing to `28.25s` (delta `-8.64s` / `-23.4%`).
      Summary: `25 passed in 8.51s` (wall-clock delta `-2.38s` / `-21.9%` even with 2 newly added tests).
    - `git diff --numstat 1fb6d16d836b8b059dfe395e256346e3e98d88e4..adc1eabef679d61d50bdfd2ce45ba83e585be1b5 -- tests/test_synth_finalize.py`:
      `233	44	tests/test_synth_finalize.py`
      Inspected full diff: zero deleted test functions, zero deleted `parametrize` buckets (all 4 fault-injection buckets and all 3 backends preserved), zero deleted assertions, all 5 not-multi-model cases preserved, and zero `inspect`, `ast`, regex, or line-count code-pinning checks. The 44 removed lines are solely the 7 `shutil.copytree` lines adding `copy_function=shutil.copy` and moving the inline `case2` / `case4` definitions into `_SPEC_VARIANT_BUILDERS`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/synth_state.py::redact_run_view --op return-none --format json -- -n auto -m "" tests/test_synth_finalize.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/research_archive.py::plan_transition --op return-none --format json -- -n auto -m "" tests/test_synth_finalize.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-03` commit (`git rev-parse HEAD`): `adc1eabef679d61d50bdfd2ce45ba83e585be1b5`
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0, core merge gate):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 26.26s`
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/synth_state.py::redact_run_view --op return-none --format json -- -n auto -m "" tests/test_synth_finalize.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "adc1eabef679d61d50bdfd2ce45ba83e585be1b5", "mutant_failing": 24, "newly_failing": ["tests.test_synth_finalize::test_all_five_not_multi_model_cases_stay_draft_exit_0", "tests.test_synth_finalize::test_end_to_end_traceability_link_walker_ac58", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]", "tests.test_synth_finalize::test_finalize_multisyn_r64_distinct_models_not_inflated", "tests.test_synth_finalize::test_finalize_multisyn_research_classification_and_maintainer_provenance", "tests.test_synth_finalize::test_finalize_multisyn_spec_research_leak_scan_provenance_and_r64", "tests.test_synth_finalize::test_journal_resume_before_write_final_preserves_accept_limitations", "tests.test_synth_finalize::test_keep_draft_preserves_draft_while_promoting_intermediates", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[companion]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[home]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[repository]", "tests.test_synth_finalize::test_post_move_companion_writes_after_research_promote_brief", "tests.test_synth_finalize::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks", "tests.test_synth_finalize::test_r62_never_touches_reviews_or_advances_past_to_review", "tests.test_synth_finalize::test_r63_citation_keys_and_r64_decision_matrix_fast", "tests.test_synth_finalize::test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion", "tests.test_synth_finalize::test_redact_run_view_single_pass_parity_and_non_mutation"], "newly_failing_total": 24, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_finalize.py"], "target": "agent_workflows/synth_state.py::redact_run_view", "verdict": "killed", "wall_s": 74.12}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/research_archive.py::plan_transition --op return-none --format json -- -n auto -m "" tests/test_synth_finalize.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "adc1eabef679d61d50bdfd2ce45ba83e585be1b5", "mutant_failing": 24, "newly_failing": ["tests.test_synth_finalize::test_all_five_not_multi_model_cases_stay_draft_exit_0", "tests.test_synth_finalize::test_end_to_end_traceability_link_walker_ac58", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]", "tests.test_synth_finalize::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]", "tests.test_synth_finalize::test_finalize_multisyn_r64_distinct_models_not_inflated", "tests.test_synth_finalize::test_finalize_multisyn_research_classification_and_maintainer_provenance", "tests.test_synth_finalize::test_finalize_multisyn_spec_research_leak_scan_provenance_and_r64", "tests.test_synth_finalize::test_journal_resume_before_write_final_preserves_accept_limitations", "tests.test_synth_finalize::test_keep_draft_preserves_draft_while_promoting_intermediates", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[companion]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[home]", "tests.test_synth_finalize::test_multi_backend_repository_companion_and_home_ac105[repository]", "tests.test_synth_finalize::test_plan_transition_fast_path_and_unlogged_fallback_parity", "tests.test_synth_finalize::test_post_move_companion_writes_after_research_promote_brief", "tests.test_synth_finalize::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks", "tests.test_synth_finalize::test_r62_never_touches_reviews_or_advances_past_to_review", "tests.test_synth_finalize::test_r63_citation_keys_and_r64_decision_matrix_fast", "tests.test_synth_finalize::test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion"], "newly_failing_total": 24, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_finalize.py"], "target": "agent_workflows/research_archive.py::plan_transition", "verdict": "killed", "wall_s": 73.65}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 67cif-cos34 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/synth_state.py`, `agent_workflows/research_archive.py`, and `tests/test_synth_finalize.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 67cif-cos34 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 67cif-cos34 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

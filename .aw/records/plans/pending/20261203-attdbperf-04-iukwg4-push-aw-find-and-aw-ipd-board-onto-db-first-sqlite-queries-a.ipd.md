---
id: iukwg4
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/iukwg4.jsonl; use `aw show iukwg4`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Push aw find and aw ipd board onto DB-first SQLite queries and validate < 50 ms performance

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete backlog item `mt4ddz` (Order 04 of Set `attdbperf`, building on `lg94q6`) by moving sibling query commands (`aw find`, `aw find plans`, `aw research find`, and `aw ipd board`) onto DB-first SQLite queries via `agent_workflows/artifact_meta.py` before opening Markdown files or walking directories, and by performing whole-Set `< 50 ms` cross-IPD validation across `0da2wl`, `rldyof`, `lg94q6`, and `iukwg4`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: DB-first aw ipd board and index find commands

- [ ] E-01 Refactor `agent_workflows/plans.py::scan` (adding optional keyword-only pushdown filters `disposition=None`, `status=None`, and `status_not=None`) and `agent_workflows/cli.py::_run_plans` (`aw ipd board`) to select matching plan and prompt records directly from `.aw/state/index.db` via `artifact_meta.query` on metadata-v2 repositories with zero `d.glob("*.md")`, zero per-file `Path.resolve()`, and zero Markdown opens, keeping the existing directory-walk fallback when `.aw/records/meta/` is absent.
  - Depends on: none
  - Expected outcome: Calling `aw ipd board --pending` or `plans.scan(root, disposition="pending")` on a metadata-v2 repository executes one `artifact_meta.query` call (filtering `types=("ipd", "prompt")` or `type="ipd"`, `disposition`, `status`, and `status_not` in SQLite), constructs `PlanRecord` paths lexically from `records_root` with zero `d.glob("*.md")` walks and zero Markdown file reads, and produces byte-identical human, `--json`, and `--agent` board output.
  - Execution state: pending

- [ ] E-02 Refactor `agent_workflows/plans_index.py::run_find` and `agent_workflows/research_index.py::run_find` to query `.aw/state/index.db` directly via `artifact_meta.query` with pushed-down filters (`id6`, `set_id`, `status`, `status_not`, `disposition`) on metadata-v2 repositories instead of running full-tree `scan_plans` or `_scan_docs` disk walks, preserving legacy fallback when `.aw/records/meta/` is absent.
  - Depends on: E-01
  - Expected outcome: `plans_index.run_find` and `research_index.run_find` build `PlanEntry` / `DocEntry` rows from filtered SQLite queries (`artifact_meta.query(..., include_fields=True)` and `scoped_pipeline_state` when `--position` is specified) with zero `rglob("*.md")` walks and zero Markdown opens on metadata-v2 repositories, producing identical sorted tab-separated lines and empty-state UX.
  - Execution state: pending

### Task group 2: DB-first unified aw find in cli.py

- [ ] E-03 Refactor `agent_workflows/cli.py::_find_type_records` to push explicit filters (`--id`, `--set`, `--status`, `--status-not`, `--disposition`) and positional selectors into `artifact_meta.query` and `selectors.resolve_tokens_across_types` on metadata-v2 repositories before touching disk, replace the raw SQLite `SELECT id6, topic, summary FROM research` connection read with `artifact_meta.query(type="research", include_fields=True)`, and eliminate per-row `Path.resolve()` loops while preserving fallback for non-indexed types (`reviews`, `comms`, `other`) and legacy pre-cutover fixtures.
  - Depends on: E-02
  - Expected outcome: `aw find plans --set metastore`, `aw find metastore`, `aw find research --set metastore`, and `aw find specs|backlog|prompts|releases|walkthroughs|roadmaps` on metadata-v2 repositories run indexed SQLite queries with zero `selectors._iter_paths` directory walks, zero full-table `_query_by_path` loads, zero raw SQLite table reads outside `artifact_meta`, zero per-row `Path.resolve()` calls, and zero Markdown opens, while preserving exact highlighting, `_FindMatch` kinds, `--paths`, `--json`, `--agent`, and single-owner metadata monkeypatch behavior (`tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`).
  - Execution state: pending

### Task group 3: End-to-end < 50 ms regression tests and whole-Set validation

- [ ] E-04 Add end-to-end behavioral and performance regression tests in `tests/test_query_commands_perf.py` covering DB-first `aw ipd board`, `aw find` (all indexed types and multi-type `aw find <setid>`), `aw research find`, and `aw att metastore`: assert zero Markdown opens and zero `_iter_paths`/`rglob` disk walks on metadata-v2 fixtures, legacy fallback parity, and warm `< 50 ms` selection+filtering timings on this repository.
  - Depends on: E-03
  - Expected outcome: `tests/test_query_commands_perf.py` passes and proves that `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` each complete warm artifact selection and filtering in `< 50 ms` on this repository (~3,780 records) while scaling with matched result count rather than total tracked file count.
  - Execution state: pending

- [ ] E-05 Execute whole-Set cross-IPD validation across all four children of Set `attdbperf` (`0da2wl`, `rldyof`, `lg94q6`, `iukwg4`): run all four new performance suites, all existing `attention`, `cli_find`, `plans`, `research_index`, `review_staleness`, `artifact_meta`, and `metadata_single_owner` suites, capture live-repository `< 50 ms` warm timing measurements across all query commands, and run bare `python3 -m pytest`.
  - Depends on: E-04
  - Expected outcome: Every existing test suite passes unchanged alongside the four new performance suites, live-repository warm timings confirm `< 50 ms` selection and filtering across `aw att`, `aw find`, and `aw ipd board`, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Single metadata owner (`spec 4sd62s` AC-1 / `tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`): `cli._find_type_records` currently violates the spirit of single-owner reads in the `research` branch by calling `_meta._open_for_read` and executing raw SQL `SELECT id6, topic, summary FROM research`. Routing that lookup through `artifact_meta.query(type="research", include_fields=True)` restores strict single-owner compliance and eliminates the full-table research scan.
- `aw find` match-kind tracking (`agent_workflows/cli.py::_FindMatch`, `_resolve_selectors_with_kinds`): `_find_type_records` returns `_FindTypeResult(lines, paths, matches, items=...)` where `matches` drives continuation hints and selector match facts (`find_selector_match_facts`). When resolving selectors through `selectors.resolve_tokens_across_types` on the DB-first path, preserve exact match-kind classification (`id6`, `setid`, `status`, `stem`, `substring`) and multi-token deduplication.
- Non-indexed `aw find` types: `reviews`, `comms`, and `other` are not stored as `artifacts` rows in `.aw/state/index.db`, so `_find_type_records` must keep its existing `_iter_paths` / `_resolve_selectors_with_kinds` path for those three types while using SQLite for all eight indexed types (`plans`, `specs`, `research`, `backlog`, `prompts`, `walkthroughs`, `roadmaps`, `releases`).
- `aw ipd board` disposition buckets (`agent_workflows/plans.py::DISPOSITION_DIRS`): `plans.scan` only returns top-level files directly under `<area>/<disp>/*.md` (non-recursive; sharded archive files under `executed/YYYYMM/` are excluded from `plans.scan` unless `d.glob("*.md")` sees them). Preserve this exact depth rule (`len(rel_parts) == 2` under `<area>/` and `rel_parts[0] in DISPOSITION_DIRS`) when constructing `PlanRecord` from SQLite rows so `tests/test_plans_board.py` stays byte-identical!
- Prerequisites (`0da2wl`, `rldyof`, `lg94q6`, plus `s61ic0` and `9pjh3j`): `0da2wl` adds `set_ids`, `disposition`, `dispositions`, and `status_not` to `artifact_meta.query`; `s61ic0` adds `types`, `statuses`, `path_contains`, `include_invalid`, and `selectors.resolve_tokens_across_types`; `9pjh3j` optimizes `query(..., include_fields=True)` with primary-key `WHERE id6 IN (...)`; `rldyof` adds `scoped_pipeline_state`; `lg94q6` moves `aw attention` onto DB-first selection.
- Behavioral tests only: spy on `Path.glob`, `Path.rglob`, `Path.read_text`, `Path.resolve`, and `selectors._iter_paths` at runtime; never inspect source code via `ast`, `inspect`, regex, or line counting.

## Findings

Baseline measurements collected in this workspace (`.aw/state/index.db` warm, 2,060 `ipd` rows, 168 `research` rows, 3,728 total `artifacts`):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| `plans.scan(repo)` warm (`aw ipd board`) | 536.64 ms (2,090 records) | Calls `_cached_states_by_path(root)` (loads all 3,728 rows across all types with `include_fields=True` and calls `source_path(...).resolve()` per row) and then walks `d.glob("*.md")` with `f.resolve()` per file before CLI filtering. |
| `plans_index.scan_plans(plans_dir)` warm (`aw find plans` fallback) | 373.17 ms (2,060 entries) | Calls `_cached_plan_states` (all 2,060 `ipd` rows) plus `plans_dir.rglob("*.md")` and `p.resolve()` per plan before filtering. |
| `cli._find_type_records(repo, "plans", ["metastore"], ...)` | 279.23 ms (268 hits) | Loads all 2,060 `ipd` rows via `_query_by_path("ipd")`, walks disk via `selectors._iter_paths`, and calls `p.resolve()` per matched path. |
| `cli._find_type_records(repo, "plans", [], --set metastore)` | 331.52 ms (268 hits) | Calls `selectors._iter_paths(repo, "plans")` (full directory walk) and loads all 2,060 `ipd` rows before filtering `--set metastore` in Python. |
| `research_index._scan_docs(research_root)` warm (`aw research find`) | 251.98 ms (167 entries) | Calls `research_root.rglob("*.md")` and `p.read_text()` on every research doc before filtering. |

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    CLI_RUN_PLANS ||--|| PLANS_SCAN : "pushes disposition and status filters to"
    PLANS_SCAN ||--|| ARTIFACT_META_QUERY : "queries ipd and prompt rows via"
    CLI_FIND_TYPE_RECORDS ||--|| ARTIFACT_META_QUERY : "queries filtered indexed records via"
    CLI_FIND_TYPE_RECORDS ||--o| RESOLVE_TOKENS_ACROSS_TYPES : "resolves positional selectors via"
    PLANS_INDEX_RUN_FIND ||--|| ARTIFACT_META_QUERY : "queries filtered plans via"
    RESEARCH_INDEX_RUN_FIND ||--|| ARTIFACT_META_QUERY : "queries filtered research via"
```

### DB-first sibling query command flow

```mermaid
flowchart TD
    A["Invoke aw find, aw research find, or aw ipd board"] --> B{"Metadata-v2 repo (.aw/records/meta exists) and indexed type?"}
    B -->|"No (legacy fixture or reviews/comms/other)"| C["Use existing directory-walk fallback"]
    B -->|"Yes (SQLite fast path)"| D["Push explicit flags (--id, --set, --status, --status-not, --disposition) and positional selectors into artifact_meta.query"]
    D --> E["Construct output records lexically from SQLite State rows (0 glob/rglob, 0 Path.resolve per row, 0 Markdown opens)"]
    E --> F["Apply deterministic sort order and format human, --paths, --json, or --agent output"]
    C --> F
```

### Ordered changes

1. **`agent_workflows/plans.py` and `agent_workflows/cli.py::_run_plans` (E-01):**
   - Extend `plans.scan(root: Path, include_prompts: bool = True, *, disposition: Optional[str] = None, status: Optional[str] = None, status_not: Optional[Collection[str]] = None) -> List[PlanRecord]`:
     - On metadata-v2 repositories (`(records_root / "meta").is_dir()`):
       - Resolve `records_root` once outside loops.
       - Query `artifact_meta.query(types=("ipd", "prompt") if include_prompts else ("ipd",), disposition=disposition, status=status_pushdown, status_not=status_not_pushdown, project_context=ctx, include_fields=True)` inside `scan_once()` + `ephemeral_if_uninitialized()`.
       - Keep only top-level `<area>/<disp>/<filename>.md` rows (matching `d.glob("*.md")` depth where `disp in DISPOSITION_DIRS` and `filename != "README.md"`), build `Path` lexically from `records_root` (zero `d.glob`, zero per-row `Path.resolve()`, zero Markdown reads), apply canonical status normalization (`normalize_status`), and sort deterministically by `(area_order, disp_order, path.name)` matching `scan()`.
     - On pre-cutover fixtures without `.aw/records/meta/`, keep the existing directory-walk implementation unchanged.
   - Update `cli.py::_run_plans` to pass `disposition="pending" if getattr(args, "pending", False) else None`, normalized `status`, and `status_not` into `plans_mod.scan(...)` while retaining the final defensive filter for legacy fallbacks.

2. **`agent_workflows/plans_index.py::run_find` and `agent_workflows/research_index.py::run_find` (E-02):**
   - In `plans_index.py`: add `_query_plans_db_first(plans_dir, *, plan_id, set_id, status, disposition, status_not) -> Optional[List[PlanEntry]]` (proposed new symbol) that returns `None` when `(records_root / "meta").is_dir()` is False, otherwise queries `artifact_meta.query(type="ipd", id6=..., set_id=..., disposition=..., status_not=..., include_fields=True)` and constructs sorted `PlanEntry` rows lexically with zero `rglob("*.md")` and zero file opens. Call it from `run_find` (keeping `scan_plans` intact for `check_drift` full audits).
   - In `research_index.py`: add `_query_research_db_first(repo_root, research_root, *, id6, set_id, topic, status, position, status_not) -> Optional[List[DocEntry]]` (proposed new symbol) that returns `None` when `(records_root / "meta").is_dir()` is False, otherwise queries `artifact_meta.query(type="research", id6=..., set_id=..., status=..., status_not=..., include_fields=True)` (plus `scoped_pipeline_state` when `position` is requested), applies topic/status normalization in memory over the narrowed SQLite rows, and returns sorted `DocEntry` rows with zero `rglob("*.md")` walks and zero Markdown opens. Call it from `run_find`.

3. **`agent_workflows/cli.py::_find_type_records` (E-03):**
   - On metadata-v2 repositories for all eight indexed types (`plans`, `specs`, `research`, `backlog`, `prompts`, `walkthroughs`, `roadmaps`, `releases`):
     - When `selectors_list` is empty: query `artifact_meta.query(type=meta_type, id6=explicit_id, set_id=explicit_set, disposition=explicit_disp, include_fields=(artifact_type == "research"))` directly instead of calling `sel_mod._iter_paths` + full-table `_query_by_path`.
     - When `selectors_list` is non-empty: resolve via SQLite-backed `selectors.resolve_tokens_across_types` (or SQLite match-kind helper preserving exact `_FindMatch` kinds) and load only the matched `id6s` via `artifact_meta.query(type=meta_type, id6s=..., include_fields=(artifact_type == "research"), include_invalid=True)` instead of loading the entire type table.
     - Remove the raw SQLite `conn.execute("SELECT id6, topic, summary FROM research")` block in the `research` branch; read `st.fields.get("topic")` and `st.fields.get("summary")` directly from `artifact_meta.query(type="research", include_fields=True)`.
     - Construct repo-relative POSIX paths lexically from `records_root_res` computed once outside loops (zero per-row `Path.resolve()` calls and zero Markdown opens for indexed valid rows).
   - Keep the existing path-walk fallback for non-indexed types (`reviews`, `comms`, `other`) and pre-cutover fixtures without `.aw/records/meta/`.

4. **`tests/test_query_commands_perf.py` (proposed new test file, E-04 and E-05):**
   - Spy on `Path.glob`, `Path.rglob`, `Path.read_text`, `Path.resolve`, and `selectors._iter_paths` across `plans.scan`, `cli._run_plans` (`aw ipd board --pending`), `plans_index.run_find`, `research_index.run_find`, and `cli._find_type_records` (`aw find plans --set ...`, `aw find <setid>`, `aw find research --set ...`) on a metadata-v2 fixture: assert 0 disk walks, 0 Markdown opens, and `O(1)` `Path.resolve()` counts.
   - Verify exact output parity for `aw ipd board`, `aw find`, `aw research find`, legacy pre-cutover fixtures, non-indexed `reviews`/`comms`, and `tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`.
   - Live-repository `< 50 ms` gate: when `.aw/state/index.db` exists in this repository, measure warm selection and filtering timings for `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` and assert every command completes warm selection and filtering in `< 50 ms`.

## Deferred / out of scope (with reason)

- Changing `plans_index.check_drift` or `research_index.check_drift` full-repository audit commands (`aw check plans`, `aw check research`).
  - Carrier-Declined: `aw check` performs explicit full-repository contract audits outside the filtered query mandate of backlog `mt4ddz`.
- Indexing non-artifact trees (`reviews`, `comms`, `other`) into the `artifacts` table of `.aw/state/index.db`.
  - Carrier-Declined: `spec 4sd62s` explicitly defines `SUPPORTED_TYPES` as the eight tracked artifact types; `reviews`, `comms`, and `other` remain outside `artifacts`.

## Scope check

- Over-scope: Modifying `artifact_meta.py` (`0da2wl`), `plan_readiness.py` (`rldyof`), `attention.py` (`lg94q6`), or any existing test file.
- Under-scope: Leaving raw SQL `SELECT id6, topic, summary FROM research` in `cli.py::_find_type_records`, leaving `plans_index.run_find` or `research_index.run_find` calling `rglob("*.md")`, or breaking `plans.scan`'s non-recursive disposition-bucket depth rule. All of these are explicitly covered in E-01 through E-05.

## Required tests / validation

Run the new regression suite, all sibling Set `attdbperf` suites, and all affected existing suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_query_commands_perf.py`
2. `python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_staleness_and_research_perf.py tests/test_attention_db_first_perf.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py`
3. `python3 -m pytest tests/test_plans_board.py tests/test_plans_index.py tests/test_cli_find.py tests/test_readers_selectors_find.py tests/test_research_index.py tests/test_attention.py tests/test_readers_attention.py tests/test_metadata_single_owner.py`
4. Run live-repository warm wall-clock `< 50 ms` measurements across `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` and paste actual output into `V-04` and `V-05`.
5. Run the full bare `python3 -m pytest` suite before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan moves internal query execution onto `.aw/state/index.db` while keeping all CLI flags, output formats, exit codes, and empty-state UX unchanged. Update docstrings in `agent_workflows/plans.py`, `agent_workflows/plans_index.py`, `agent_workflows/research_index.py`, and `agent_workflows/cli.py` where pushdown parameters or DB-first helpers are added.

## Open questions

None. Single-owner metadata compliance (`tests/test_metadata_single_owner.py`), non-recursive `plans.scan` disposition depth (`tests/test_plans_board.py`), `_FindMatch` kinds (`tests/test_cli_find.py`), and non-indexed tree fallbacks (`reviews`, `comms`, `other`) are all established by repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/plans.py agent_workflows/cli.py` for `plans.scan` and `_run_plans`, plus actual `python3 -m pytest tests/test_plans_board.py tests/test_query_commands_perf.py` output proving zero `glob` walks, zero Markdown reads, and byte-identical board output.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/plans_index.py agent_workflows/research_index.py` for `run_find`, plus actual `python3 -m pytest tests/test_plans_index.py tests/test_research_index.py tests/test_query_commands_perf.py` output proving zero `rglob` walks and exact output parity.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/cli.py` for `_find_type_records` (showing SQLite pushdown, removal of raw SQL `SELECT id6, topic, summary FROM research`, and elimination of per-row `Path.resolve()`), plus actual `python3 -m pytest tests/test_cli_find.py tests/test_readers_selectors_find.py tests/test_metadata_single_owner.py tests/test_query_commands_perf.py` output.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual `python3 -m pytest tests/test_query_commands_perf.py` output and actual live-repository warm timing measurements for `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` confirming each completes warm artifact selection and filtering in `< 50 ms` with zero unrelated Markdown opens.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner output from all four Set `attdbperf` performance test suites (`test_artifact_meta_body_cache.py`, `test_staleness_and_research_perf.py`, `test_attention_db_first_perf.py`, `test_query_commands_perf.py`), all `tests/test_attention*.py` and `tests/test_readers_attention.py`, and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:lg94q6` (which transitively requires `executed:rldyof`, `executed:0da2wl`, `executed:s61ic0`, and `executed:9pjh3j`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/plans.py`, `agent_workflows/plans_index.py`, `agent_workflows/research_index.py`, `agent_workflows/cli.py`, and `tests/test_query_commands_perf.py`. Justify any necessary out-of-fence edit at finalize (`--scope-reason`).
3. **Validation honesty (HARD MUST):** Paste actual test, spy, and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit iukwg4 -- <paths>`; never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, finalize via `aw ipd finalize iukwg4 --actor <agent/model> --message "<summary>" --apply`.

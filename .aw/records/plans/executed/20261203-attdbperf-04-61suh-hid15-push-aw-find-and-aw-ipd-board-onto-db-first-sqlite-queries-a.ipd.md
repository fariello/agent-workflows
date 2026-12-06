---
id: 61suh-hid15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/61suh-hid15.jsonl; use `aw show 61suh-hid15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Push aw find and aw ipd board onto DB-first SQLite queries and validate < 50 ms performance

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete backlog item `57ket-jop16` (Order 04 of Set `attdbperf`, building on `32ren-yuh36`) by moving sibling query commands (`aw find`, `aw find plans`, `aw research find`, and `aw ipd board`) onto DB-first SQLite queries via `agent_workflows/artifact_meta.py` before opening Markdown files or walking directories, and by performing whole-Set `< 50 ms` cross-IPD validation across `68guy-yox20`, `79gec-naq67`, `32ren-yuh36`, and `61suh-hid15`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: DB-first aw ipd board and index find commands

- [x] E-01 Refactor `agent_workflows/plans.py::scan` (adding optional keyword-only pushdown filters `disposition=None`, `status=None`, and `status_not=None`) and `agent_workflows/cli.py::_run_plans` (`aw ipd board`) to select matching plan and prompt records directly from `.aw/state/index.db` via `artifact_meta.query` on metadata-v2 repositories with zero `d.glob("*.md")`, zero per-file `Path.resolve()`, and zero Markdown opens, keeping the existing directory-walk fallback when `.aw/records/meta/` is absent.
  - Depends on: none
  - Expected outcome: Calling `aw ipd board --pending` or `plans.scan(root, disposition="pending")` on a metadata-v2 repository queries SQLite via `artifact_meta.query(..., include_fields=False)` (pushing disposition via `path_contains=f"{area}/{disposition}/"` because `artifacts.disposition` is `NULL` for `ipd` and `prompt` rows, expanding `LEGACY_MAP` aliases for `status`/`status_not`, and verifying `st.type` and exact non-recursive depth in Python), anchors `PlanRecord.path` under `_resolve_area_dir(root, area)` (preserving `r.path.relative_to(root)` on symlinked roots) with zero `d.glob("*.md")` walks and zero Markdown file reads, and produces byte-identical human, `--json`, and `--agent` board output.
  - Execution state: performed

- [x] E-02 Refactor `agent_workflows/plans_index.py::run_find` and `agent_workflows/research_index.py::run_find` to query `.aw/state/index.db` directly via `artifact_meta.query` inside `scan_once()` and `ephemeral_if_uninitialized()` on metadata-v2 repositories instead of running full-tree `scan_plans` or `_scan_docs` disk walks, preserving legacy fallback when `.aw/records/meta/` is absent.
  - Depends on: E-01
  - Expected outcome: `plans_index.run_find` and `research_index.run_find` build `PlanEntry` / `DocEntry` rows from filtered SQLite queries (pushing `plans_index` `disposition` via `path_contains=f"plans/{disposition}/"` while keeping `--status` disposition-OR-status semantics accurate, and calling `scoped_pipeline_state(repo_root, research_root, set_ids=(set_id,) if set_id else None)` BEFORE status/id/topic filters whenever `--position` is set so sibling answer docs are never pruned before `derive_pipeline_positions`) with zero `rglob("*.md")` walks, zero `.aw/state/` creation on uninitialized repositories, and zero Markdown opens on metadata-v2 repositories, producing identical sorted tab-separated lines and empty-state UX.
  - Execution state: performed

### Task group 2: DB-first unified aw find in cli.py, review_files query, and other-tree pruning

- [x] E-03 Add read-only `agent_workflows/artifact_meta.py::query_review_files` (reading the existing `review_files` table), fix `agent_workflows/selectors.py::_iter_paths` for `"other"` to prune known and excluded directories before descending, and refactor `agent_workflows/cli.py::_find_type_records` and `_run_find_impl` to push explicit filters (`--id`, `--set`, `--status`, `--status-not`, `--disposition`) and positional selectors (via a dedicated SQLite match-kind resolver preserving `MATCH_PATH` and exact `_FindMatch` kinds, batched once across indexed types in `_run_find_impl`) into `artifact_meta.query` and `artifact_meta.query_review_files` on metadata-v2 repositories before touching disk, removing the raw Structured Query Language (`SQL`) `SELECT id6, topic, summary FROM research` connection read and eliminating per-row `Path.resolve()` loops while preserving fallback for `comms`, `other`, and legacy pre-cutover fixtures.
  - Depends on: E-02
  - Expected outcome: `aw find plans --set metastore`, `aw find metastore`, `aw find research --set metastore`, and `aw find specs|backlog|prompts|releases|walkthroughs|roadmaps|reviews` on metadata-v2 repositories run indexed SQLite queries with zero `selectors._iter_paths` directory walks over indexed trees or `reviews`, zero full-tree `.aw/records/` walks for `other`, zero full-table `_query_by_path` loads, zero raw SQL table reads outside `artifact_meta`, zero per-row `Path.resolve()` calls, and zero unrelated Markdown opens, while preserving exact highlighting, `MATCH_PATH` and `_FindMatch` kinds, `--paths`, `--json`, `--agent`, `plans` disposition-OR-status matching, `prompts` lane-derived status and `record_dirs` scoping, and single-owner metadata monkeypatch behavior (`tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`).
  - Execution state: performed

### Task group 3: End-to-end < 50 ms regression tests and whole-Set validation

- [x] E-04 Add end-to-end behavioral and performance regression tests in `tests/test_query_commands_perf.py` covering DB-first `aw ipd board`, `aw find` (all indexed types, `reviews`, `other`, `MATCH_PATH`, and multi-type `aw find <setid>`), `aw research find` (including `--position` combined with status/set filters), and `aw att metastore`: assert zero unrelated Markdown opens and zero `_iter_paths`/`rglob` disk walks on metadata-v2 fixtures, legacy fallback parity, and warm `< 50 ms` selection+filtering timings on this repository.
  - Depends on: E-03
  - Expected outcome: `tests/test_query_commands_perf.py` passes and proves that `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` each complete warm artifact selection and filtering in `< 50 ms` on this repository while scaling with matched result count rather than total tracked file count.
  - Execution state: performed

- [x] E-05 Execute whole-Set cross-IPD validation across all four children of Set `attdbperf` (`68guy-yox20`, `79gec-naq67`, `32ren-yuh36`, `61suh-hid15`): run all four new performance suites, all existing `attention`, `cli_find`, `plans`, `research_index`, `review_staleness`, `artifact_meta`, and `metadata_single_owner` suites, capture live-repository `< 50 ms` warm timing measurements across all query commands, and run bare `python3 -m pytest`.
  - Depends on: E-04
  - Expected outcome: Every existing test suite passes unchanged alongside the four new performance suites, live-repository warm timings confirm `< 50 ms` selection and filtering across `aw att`, `aw find`, and `aw ipd board`, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single metadata owner (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`): `cli._find_type_records` currently violates the spirit of single-owner reads in the `research` branch by calling `_meta._open_for_read` and executing raw SQL `SELECT id6, topic, summary FROM research`. Routing that lookup through `artifact_meta.query(type="research", include_fields=True)` restores strict single-owner compliance and eliminates the full-table research scan.
- `aw find` match-kind tracking (`agent_workflows/cli.py::_FindMatch`, `_resolve_selectors_with_kinds`): `_find_type_records` returns `_FindTypeResult(lines, paths, matches, items=...)` where `matches` drives continuation hints, collision detection (`_detect_id6_collisions`), and selector match facts (`find_selector_match_facts`). Because `selectors.resolve_tokens_across_types` (`20xap-hop99`) denies `MATCH_PATH` and does not expose per-type `Resolution.kind`, `cli.py` uses a dedicated SQLite match-kind helper (`_resolve_find_selectors_db_first`) honoring full `selectors.resolve` precedence (`path -> id6 -> setid -> status -> stem -> substring`) and batched once across indexed types in `_run_find_impl`.
- Non-artifact `aw find` types (`reviews`, `comms`, `other`): `reviews` files are already indexed in the existing `review_files` table of `.aw/state/index.db` (outside `artifacts`), so reading them via `artifact_meta.query_review_files` avoids opening all 1,637 `.review.md` files on `aw find metastore` (~271 ms), while pruning known and excluded directories before descending in `selectors._iter_paths("other")` eliminates the ~1,006 ms full `.aw/records/` walk on `other`. `comms` stays on the existing path-walk fallback (takes ~5.7 ms).
- `artifacts.disposition` is `NULL` for `ipd` and `prompt` rows in `.aw/state/index.db`: live-corpus verification shows all 2,065 `ipd` and 30 `prompt` rows store `disposition = NULL` and encode their disposition directory in `a.path` (`plans/pending/...`, `plans/executed/...`, `prompts/pending/...`). Disposition pushdown for plans and prompts must therefore use `path_contains=f"{area}/{disposition}/"` (from `20xap-hop99` E-01) and verify exact path segments in Python rather than querying `a.disposition = ?`.
- `aw ipd board` disposition buckets (`agent_workflows/plans.py::DISPOSITION_DIRS`): `plans.scan` only returns top-level files directly under `<area>/<disp>/*.md` (non-recursive; sharded archive files under `executed/YYYYMM/` are excluded from `plans.scan` unless `d.glob("*.md")` sees them), with `PlanRecord.path` anchored under `_resolve_area_dir(root, area)` so `r.path.relative_to(root)` succeeds on symlinked roots. Preserve this exact depth rule (`len(rel_parts) == 3` under `records_root`, `rel_parts[0] == area`, `rel_parts[1] in DISPOSITION_DIRS`) when constructing `PlanRecord` from SQLite rows so `tests/test_plans_board.py` stays byte-identical.
- Prerequisites (`68guy-yox20`, `79gec-naq67`, `32ren-yuh36`, plus `20xap-hop99` and `52cib-xid36`): `68guy-yox20` adds `set_ids`, `disposition`, `dispositions`, and `status_not` to `artifact_meta.query`; `20xap-hop99` adds `types`, `statuses`, `match_legacy_raw_set`, `path_contains`, and `include_invalid`; `52cib-xid36` optimizes `query(..., include_fields=True)` with primary-key `WHERE id6 IN (...)`; `79gec-naq67` adds `scoped_pipeline_state`; `32ren-yuh36` moves `aw attention` onto DB-first selection.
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
| `selectors.resolve(repo, "reviews", "metastore")` + `selectors.resolve(repo, "other", "metastore")` (during `aw find metastore`) | 270.66 ms (`reviews`) + 1,005.91 ms (`other`) = 1,276.57 ms | `reviews` opens all 1,637 `.review.md` files on disk instead of reading the existing `review_files` SQLite table; `_iter_paths("other")` walks all 5,300+ `.md` files under `.aw/records/` before skipping `known_dirs` per file. |

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    CLI_RUN_PLANS ||--|| PLANS_SCAN : "pushes disposition and status filters to"
    PLANS_SCAN ||--|| ARTIFACT_META_QUERY : "queries ipd and prompt rows via"
    CLI_RUN_FIND_IMPL ||--|| RESOLVE_FIND_SELECTORS_DB_FIRST : "batches match-kind resolution via"
    CLI_FIND_TYPE_RECORDS ||--|| ARTIFACT_META_QUERY : "queries filtered indexed records via"
    CLI_FIND_TYPE_RECORDS ||--o| QUERY_REVIEW_FILES : "queries indexed review files via"
    PLANS_INDEX_RUN_FIND ||--|| ARTIFACT_META_QUERY : "queries filtered plans via"
    RESEARCH_INDEX_RUN_FIND ||--|| ARTIFACT_META_QUERY : "queries filtered research via"
```

### DB-first sibling query command flow

```mermaid
flowchart TD
    A["Invoke aw find, aw research find, or aw ipd board"] --> B{"Metadata-v2 repo (.aw/records/meta exists)?"}
    B -->|"No (legacy fixture)"| C["Use existing directory-walk fallback"]
    B -->|"Yes (SQLite fast path)"| D{"Record type"}
    D -->|"8 indexed types"| E["Push explicit filters (path_contains for plan/prompt disposition, id6, set_id, status) and batch match-kind selectors into artifact_meta.query"]
    D -->|"reviews (no legacy status/set filter)"| F["Query existing review_files table via artifact_meta.query_review_files"]
    D -->|"other or comms"| G["Prune known/excluded dirs in selectors._iter_paths('other') or walk small comms tree"]
    E --> H["Construct output records lexically (0 glob/rglob, 0 Path.resolve per row, 0 unrelated Markdown opens)"]
    F --> H
    G --> H
    H --> I["Apply deterministic sort order and format human, --paths, --json, or --agent output"]
    C --> I
```

### Ordered changes

1. **`agent_workflows/plans.py` and `agent_workflows/cli.py::_run_plans` (E-01):**
   - Extend `plans.scan(root: Path, include_prompts: bool = True, *, disposition: Optional[str] = None, status: Optional[str] = None, status_not: Optional[Collection[str]] = None) -> List[PlanRecord]`:
     - On metadata-v2 repositories (`(records_root / "meta").is_dir()`):
       - Resolve `records_root_res = records_root.resolve()` and each active area base `area_base[area] = _resolve_area_dir(root, area)` once outside loops (filtering only to areas whose `area_base[area].is_dir()`).
       - Inside `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():`, query `artifact_meta.query(..., include_fields=False)` (all `PlanRecord` fields: `status`, `legacy_raw_status`, `set_id`, `legacy_raw_set`, `order_nn`, and `path` live on `artifacts`, avoiding type-table scans):
         - For `disposition` pushdown (since `artifacts.disposition` is `NULL` for `ipd` and `prompt` rows), query each active area with `type="ipd"` + `path_contains=f"plans/{disposition}/"` (and `type="prompt"` + `path_contains=f"prompts/{disposition}/"` when `include_prompts` is True); when `disposition is None`, query `types=("ipd", "prompt") if include_prompts else ("ipd",)` (passing singular `type="ipd"` when `not include_prompts`).
         - When `status` is supplied, normalize via `normalize_status(status)`; if in `RECOGNIZED` (not `LEGACY_GROUP`), push `statuses=[norm] + [k for k, v in LEGACY_MAP.items() if v == norm]` (only if all matching rows are lowercase-canonical, or filter in Python when `LEGACY_GROUP` or case-insensitive legacy strings may exist; always verify `_status_from_state(st) == norm` in Python). When `status_not` is supplied, expand via reverse `LEGACY_MAP` and push `status_not=expanded`, while still filtering `rec.status not in status_not_set and rec.disposition not in status_not_set` in Python.
         - Verify `st.type` in Python against allowed meta types, keep only top-level `<area>/<disp>/<filename>.md` rows (`len(rel_parts) == 3`, `rel_parts[0] == area`, `rel_parts[1] in DISPOSITION_DIRS`, `rel_parts[2] != "README.md"`, `rel_parts[2].endswith(".md")`, matching `disposition` when given), anchor `PlanRecord.path = area_base[area] / disp / filename` (preserving `r.path.relative_to(root)` on symlinked roots with zero `d.glob`, zero per-row `Path.resolve()`, and zero Markdown reads), apply `_status_from_state` and `_set_order_from_state`, and sort deterministically by `(area_order, disp_order, path.name)` matching `scan()`.
     - On pre-cutover fixtures without `.aw/records/meta/`, keep the existing directory-walk implementation unchanged.
   - Update `cli.py::_run_plans` to pass `disposition="pending" if getattr(args, "pending", False) else None`, normalized `status`, and `status_not` into `plans_mod.scan(...)` while retaining the final defensive filter for legacy fallbacks.

2. **`agent_workflows/plans_index.py::run_find` and `agent_workflows/research_index.py::run_find` (E-02):**
   - In `plans_index.py`: add `_query_plans_db_first(plans_dir, *, plan_id, set_id, status, disposition, status_not) -> Optional[List[PlanEntry]]` (proposed new symbol) that returns `None` when `(records_root / "meta").is_dir()` is False. Otherwise, inside `with _am.scan_once(), _am.ephemeral_if_uninitialized():`, query `artifact_meta.query(type="ipd", id6=..., set_id=..., path_contains=f"plans/{disposition}/" if disposition else None, status_not=..., include_fields=True)` (do NOT push `status` as bare `a.status = ?` because `plans_index.query` matches `e.status == status or e.disposition == status`, e.g., `--status pending`; filter `status` and `status_not` in Python via `plans_index.query` after verifying `abs_p.is_relative_to(pdir_res)`, `_EXCLUDE_NAMES`, and `_core.is_ignored_path`), construct `PlanEntry` rows lexically with zero `rglob("*.md")` and zero file opens, and return sorted results. Call it from `run_find` (keeping `scan_plans` intact for `check_drift` full audits).
   - In `research_index.py`: add `_query_research_db_first(repo_root, research_root, *, id6, set_id, topic, status, position, status_not) -> Optional[List[DocEntry]]` (proposed new symbol) that returns `None` when `(records_root / "meta").is_dir()` is False. Otherwise:
     - When `position` is specified: call `by_id, positions, _run_sets = scoped_pipeline_state(repo_root, research_root, set_ids=(set_id,) if set_id else None)` FIRST (so sibling answer docs in each set are never pruned before `derive_pipeline_positions`), then filter `list(by_id.values())` with `query(..., id6=id6, set_id=set_id, topic=topic, status=status, position=position, status_not=status_not)` (passing precomputed `positions` or delegating cleanly).
     - When `position` is absent: inside `with _am.scan_once(), _am.ephemeral_if_uninitialized():`, query `artifact_meta.query(type="research", id6=..., set_id=..., statuses=normalized_and_alias_statuses, status_not=..., include_fields=True)`, filter strictly to `research_root_res` (skipping `README.md`, companion `.data/`, ignored dirs, non-conforming `R.parse_name`, and `R.validate_frontmatter` failures, matching `_scan_docs` and `79gec-naq67` E-03), construct `DocEntry` rows with `has_body=False` (not needed when `position` is absent; zero Markdown opens), apply `query(...)`, and return sorted results. Call it from `run_find`.

3. **`agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, and `agent_workflows/cli.py` (E-03):**
   - In `agent_workflows/artifact_meta.py`: add read-only `query_review_files(*, subject_id6: Optional[str] = None, path_contains: Optional[str] = None, project_context: Any = None) -> List[Dict[str, Any]]` (proposed new symbol) that queries the already-existing `review_files(path, subject_id6, review_ref, round_count, parse_ok)` table inside `_open_for_read` + `_maybe_check_freshness` using parameterized `?` placeholders (`subject_id6 = ?`, `INSTR(path, ?) > 0`, ordered by `path`) with zero schema changes and zero `.aw/state/` writes under `ephemeral_if_uninitialized()`.
   - In `agent_workflows/selectors.py`: fix `_iter_paths(repo_root, "other")` to prune `known_dirs`, `EXCLUDED_RECORD_DIRS`, `layout.RECORD_SCAN_EXCLUDED_DIRS`, and (under `.agents/`) `_LEGACY_AGENTS_NON_RECORD_DIRS` in directory traversal BEFORE descending into subdirectories, eliminating the ~1,006 ms walk across all 5,300+ tracked `.md` files while yielding the exact same `"other"` paths.
   - In `agent_workflows/cli.py`:
     - Add a dedicated SQLite match-kind resolver `_resolve_find_selectors_db_first(repo_root, record_types, tokens, *, ctx, records_root_res, scan_repo_res)` (proposed new symbol) for metadata-v2 repositories covering all eight indexed types (`plans`, `specs`, `research`, `backlog`, `prompts`, `walkthroughs`, `roadmaps`, `releases`): honors exact `selectors.resolve` precedence INCLUDING `MATCH_PATH` as rung 1 (`path -> id6 -> setid -> status -> stem -> substring`), returns per-type `(ordered_paths, List[_FindMatch], state_by_path)` with exact `selectors.MATCH_*` kinds and `State` rows (using `include_fields=True` only for `"research"`), verifies `st.type` and `record_dirs` boundaries in Python (excluding `prompt-library/` from `"prompts"` and guarding against `_fake_query`), and constructs paths lexically with zero per-row `Path.resolve()`.
     - In `_run_find_impl`: when `selectors` is non-empty on a metadata-v2 repository and multiple indexed types are searched (`norm == "all"`), call `_resolve_find_selectors_db_first` ONCE across all indexed types in `types` and pass the pre-resolved batch into `_find_type_records(..., _pre_resolved=...)` (optional keyword-only default `None` so direct callers stay backward-compatible).
     - In `_find_type_records`:
       - On metadata-v2 repositories for all eight indexed types:
         - When `selectors_list` is empty: query `artifact_meta.query(type=meta_type, id6=explicit_id_if_valid_id6, set_id=explicit_set, match_legacy_raw_set=bool(explicit_set), path_contains=f"plans/{explicit_disp}/" if (artifact_type == "plans" and explicit_disp) else None, include_fields=(artifact_type == "research"))` directly (do NOT push `explicit_status` as bare `a.status = ?` for `"plans"` when it can match `disposition`, or for `"prompts"` whose status is lane-derived; keep all existing Python post-filters so `_fake_query` in `tests/test_metadata_single_owner.py` and every legacy alias stay 100% exact).
         - When `selectors_list` is non-empty: consume `_pre_resolved` (or call `_resolve_find_selectors_db_first` for `[artifact_type]`) and format matched rows directly from the returned `State` rows without `_iter_paths` or `_query_by_path`.
         - Remove the raw SQL `conn.execute("SELECT id6, topic, summary FROM research")` block in the `research` branch; read `st.fields.get("topic")` (handling both `list` decoded by `artifact_meta.query` and `str`) and `st.fields.get("summary")` directly from `artifact_meta.query(type="research", include_fields=True)`.
         - Compute repo-relative Portable Operating System Interface (`POSIX`) paths lexically from `records_root_res` / `repo_root` computed once outside loops (zero per-row `Path.resolve()` calls and zero Markdown opens for indexed valid rows).
       - On metadata-v2 repositories for `"reviews"`: when neither `explicit_status` nor `explicit_set` nor `explicit_id` is set, resolve via `artifact_meta.query_review_files` (honoring `MATCH_PATH -> MATCH_STEM -> MATCH_SUBSTRING` on `review_files.path` with zero `.review.md` file opens on mirror reviews); fall back to `_resolve_selectors_with_kinds` only on legacy pre-cutover fixtures or when legacy `- Status:` / `- Set:` filtering is requested on reviews.
       - Keep the existing path-walk fallback for `comms`, `other` (now `< 1 ms` after directory pruning), and pre-cutover fixtures without `.aw/records/meta/`.

4. **`tests/test_query_commands_perf.py` (proposed new test file, E-04 and E-05):**
   - Spy on `Path.glob`, `Path.rglob`, `Path.read_text`, `Path.resolve`, and `selectors._iter_paths` across `plans.scan`, `cli._run_plans` (`aw ipd board --pending`), `plans_index.run_find`, `research_index.run_find` (including `--position`), `artifact_meta.query_review_files`, `selectors._iter_paths("other")`, and `cli._find_type_records` / `cli._run_find` (`aw find plans --set ...`, `aw find <setid>`, `aw find plans <path>`, `aw find research --set ...`, `aw find reviews <setid>`) on a metadata-v2 fixture: assert 0 disk walks over indexed trees and `reviews`, 0 unrelated Markdown opens, and `O(1)` `Path.resolve()` counts.
   - Verify exact output parity for `aw ipd board` (including symlinked root and `--pending`/`--status`/`--status-not`), `aw find` (including `MATCH_PATH`, `--status pending` on plans, `prompts` lane status, `reviews`, `comms`, `other`), `aw research find` (including `--position` + filters), legacy pre-cutover fixtures, and `tests/test_metadata_single_owner.py::test_read_find_reflects_sentinel_state`.
   - Live-repository `< 50 ms` gate: when `.aw/state/index.db` exists in this repository, measure warm selection and filtering timings (best-of-3 warm iterations inside `scan_once()` to avoid single-tick `pytest-xdist` scheduling noise) for `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` and assert every command completes warm selection and filtering in `< 50 ms`.

## Deferred / out of scope (with reason)

- Changing `plans_index.check_drift` or `research_index.check_drift` full-repository audit commands (`aw check plans`, `aw check research`).
  - Carrier-Declined: `aw check` performs explicit full-repository contract audits outside the filtered query mandate of backlog `57ket-jop16`.
- Indexing non-artifact trees (`reviews`, `comms`, `other`) into the `artifacts` table of `.aw/state/index.db`.
  - Carrier-Declined: `spec 45xew-rij49` explicitly defines `SUPPORTED_TYPES` as the eight tracked artifact types; `reviews`, `comms`, and `other` remain outside `artifacts` (`reviews` reads the already-existing `review_files` table via `artifact_meta.query_review_files`, and `other` prunes known directories during traversal).

## Scope check

- Over-scope: Changing `.aw/state/index.db` table schemas (`68guy-yox20`), modifying `plan_readiness.py` (`79gec-naq67`), modifying `attention.py` (`32ren-yuh36`), modifying `selectors.resolve` single-type mutating-verb contracts, or modifying any existing test file. (`artifact_meta.py` adds only read-only `query_review_files` over the existing `review_files` table; `selectors.py` only prunes `known_dirs` before descending in `_iter_paths("other")`.)
- Under-scope: Passing `disposition=disposition` against `NULL` `artifacts.disposition` rows instead of `path_contains`, leaving `reviews` opening 1,637 files or `other` walking 5,300+ files on `aw find metastore`, dropping `MATCH_PATH` or `_FindMatch.kind`, leaving raw SQL `SELECT id6, topic, summary FROM research` in `cli.py::_find_type_records`, leaving `plans_index.run_find` or `research_index.run_find` calling `rglob("*.md")`, or breaking `plans.scan`'s non-recursive disposition-bucket depth rule. All of these are explicitly covered in E-01 through E-05.

## Required tests / validation

Run the new regression suite, all sibling Set `attdbperf` suites, and all affected existing suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_query_commands_perf.py`
2. `python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_staleness_and_research_perf.py tests/test_attention_db_first_perf.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py`
3. `python3 -m pytest tests/test_plans_board.py tests/test_plans_index.py tests/test_cli_find.py tests/test_readers_selectors_find.py tests/test_research_index.py tests/test_attention.py tests/test_readers_attention.py tests/test_metadata_single_owner.py`
4. Run standalone live-repository warm wall-clock `< 50 ms` measurements across `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` (if `.aw/state/index.db` does not exist yet in a fresh worktree, run `aw index rebuild` once first, and run one priming call so `review_staleness_cache` is warm) and paste actual output into `V-04` and `V-05`.
5. Run the full bare `python3 -m pytest` suite before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan moves internal query execution onto `.aw/state/index.db` while keeping all command-line interface (`CLI`) flags, output formats, exit codes, and empty-state UX unchanged. Update internal docstrings in `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/plans.py`, `agent_workflows/plans_index.py`, `agent_workflows/research_index.py`, and `agent_workflows/cli.py` where pushdown parameters or DB-first helpers are added.

## Open questions

None. Single-owner metadata compliance (`tests/test_metadata_single_owner.py`), non-recursive `plans.scan` disposition depth (`tests/test_plans_board.py`), `NULL` `artifacts.disposition` path encoding, `_FindMatch` kinds and `MATCH_PATH` (`tests/test_cli_find.py`, `tests/test_readers_selectors_find.py`), and `review_files` / `other` traversal boundaries are all established by repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/plans.py agent_workflows/cli.py` for `plans.scan` (showing `path_contains` disposition pushdown, `include_fields=False`, `LEGACY_MAP` expansion, and `_resolve_area_dir`-anchored `PlanRecord.path`) and `_run_plans`, plus actual `python3 -m pytest tests/test_plans_board.py tests/test_query_commands_perf.py` output proving zero `glob` walks, zero Markdown reads, symlinked-root parity, and byte-identical board output.
  - Observed evidence: `git diff --stat agent_workflows/plans.py agent_workflows/cli.py` shows `plans.py | 214 +++++++-` (added `_scan_db_first` using `artifact_meta.query(..., include_fields=False)`, `path_contains=f"{area}/{disposition}/"`, `LEGACY_MAP` status/status_not expansion, exact non-recursive `len(rel_parts) == 3` depth check, `os.path.isfile(abs_p)` guard, and `area_base[row_area] / row_disp / fname` anchoring for symlinked roots, plus keyword-only `disposition`, `status`, `status_not` pushdown in `plans.scan`) and `cli.py::_run_plans` passing `disposition="pending" if pending_only else None`, `status=want_status`, `status_not=status_not_set or None` into `plans_mod.scan(...)`. Verbatim `python3 -m pytest tests/test_plans_board.py tests/test_query_commands_perf.py` output: `21 passed in 2.65s` (`0 unlisted slow tests`). Live differential check across all 2,095 records matched `plans.scan` 100% (`only in old: 0, only in new: 0`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/plans_index.py agent_workflows/research_index.py` for `run_find` (showing `scan_once()` + `ephemeral_if_uninitialized()`, `path_contains` disposition pushdown + disposition-OR-status parity in `plans_index`, and complete-set `scoped_pipeline_state` before filters when `--position` is set in `research_index`), plus actual `python3 -m pytest tests/test_plans_index.py tests/test_research_index.py tests/test_query_commands_perf.py` output proving zero `rglob` walks, zero `.aw/state/` creation on uninitialized repos, and exact output parity.
  - Observed evidence: `git diff --stat agent_workflows/plans_index.py agent_workflows/research_index.py` shows `plans_index.py | 137 ++++-` (added `_query_plans_db_first` inside `with _am.scan_once(), _am.ephemeral_if_uninitialized():` using `path_contains=f"plans/{disposition}/"`, keeping disposition-OR-status matching in `plans_index.query`, checking `os.path.isfile(abs_p)`, and falling back to `scan_plans` when `meta/` is absent) and `research_index.py | 196 ++++++-` (added `_query_research_db_first` calling `scoped_pipeline_state(repo_root, research_root, set_ids=(set_id,) if set_id else None)` BEFORE `query(...)` whenever `position` is set, and querying `artifact_meta.query(type="research", include_fields=True)` inside `scan_once()` + `ephemeral_if_uninitialized()` with `has_body=False` when `position` is absent). Verbatim `python3 -m pytest tests/test_plans_index.py tests/test_research_index.py tests/test_query_commands_perf.py` output: `65 passed in 3.50s` (`0 unlisted slow tests`). Live parity checks matched all 2,065 plans and all 167 research docs across every filter mode.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/cli.py` for `query_review_files`, `_iter_paths("other")` directory pruning, `_resolve_find_selectors_db_first` (including `MATCH_PATH` and exact `_FindMatch` kinds), `_run_find_impl` multi-type batching, and `_find_type_records` (showing SQLite pushdown, removal of raw SQL `SELECT id6, topic, summary FROM research`, `reviews` DB-first query, and elimination of per-row `Path.resolve()`), plus actual `python3 -m pytest tests/test_cli_find.py tests/test_readers_selectors_find.py tests/test_metadata_single_owner.py tests/test_query_commands_perf.py` output.
  - Observed evidence: `git diff --stat` shows `agent_workflows/artifact_meta.py | 57 ++` (added read-only `query_review_files(subject_id6=None, path_contains=None, project_context=None)` over `review_files`), `agent_workflows/selectors.py | 116 ++--` (prunes `known_dir_strs`/`known_dir_prefixes`, `EXCLUDED_RECORD_DIRS`, `layout.RECORD_SCAN_EXCLUDED_DIRS`, and `_LEGACY_AGENTS_NON_RECORD_DIRS` before descending in `_iter_paths("other")`), and `agent_workflows/cli.py | 1049 ++++++++++++++++++++++++++++++++++---` (added `_resolve_find_selectors_db_first` honoring `path -> id6 -> setid -> status -> stem -> substring` and `record_dirs` boundaries, `_db_first_type_candidates`, `_resolve_review_files_db_first`, `_research_topics_and_summary`, removed raw SQL `SELECT id6, topic, summary FROM research`, batched resolution in `_run_find_impl`, and eliminated per-row `Path.resolve()` / `normalize_repo_path` `realpath` loops). Verbatim `python3 -m pytest tests/test_cli_find.py tests/test_readers_selectors_find.py tests/test_metadata_single_owner.py tests/test_query_commands_perf.py` output: `40 passed in 3.29s` (`0 unlisted slow tests`). `python3 -m mypy` on all 6 modified modules: `Success: no issues found in 6 source files`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual `python3 -m pytest tests/test_query_commands_perf.py` output and actual standalone live-repository warm timing measurements for `aw att metastore`, `aw find plans --set metastore`, `aw find metastore`, `aw research find --set metastore`, and `aw ipd board --pending` (warming `.aw/state/index.db` via `aw index rebuild` and priming `review_staleness_cache` once first if absent in a fresh worktree) confirming each completes warm artifact selection and filtering in `< 50 ms` with zero unrelated Markdown opens.
  - Observed evidence: Rebuilt `.aw/state/index.db` (`3701 artifacts, 32 walkthroughs, 1646 review files, 21897 events; valid: 3733, invalid: 0`). Verbatim `python3 -m pytest tests/test_query_commands_perf.py` output: `11 passed in 3.04s` (`0 unlisted slow tests`). Verbatim standalone live-repository warm timing measurement output (`scan_once()`, best-of-5 after priming): `unrelated_indexed_md_opens: 0`; `aw att metastore: best= 16.22 ms runs=[17.5, 16.76, 16.83, 16.22, 16.52] rows=340`; `aw find plans --set metastore: best= 12.61 ms runs=[13.72, 13.57, 12.81, 12.61, 12.69] rows=268`; `aw find metastore: best= 35.85 ms runs=[35.85, 36.14, 36.6, 46.17, 41.18] rows=593`; `aw research find --set metastore: best= 3.12 ms runs=[3.5, 3.21, 3.12, 3.34, 3.36] rows=1`; `aw ipd board --pending: best= 11.42 ms runs=[13.24, 12.23, 12.6, 12.98, 11.42] rows=59`. Every command completed warm selection and filtering in `< 50 ms` with zero unrelated Markdown opens.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual runner output from all four Set `attdbperf` performance test suites (`test_artifact_meta_body_cache.py`, `test_staleness_and_research_perf.py`, `test_attention_db_first_perf.py`, `test_query_commands_perf.py`), all `tests/test_attention*.py` and `tests/test_readers_attention.py`, and the final summary from bare `python3 -m pytest`.
  - Observed evidence: Verbatim Set `attdbperf` + prerequisite performance suites (`python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_staleness_and_research_perf.py tests/test_attention_db_first_perf.py tests/test_query_commands_perf.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py`): `71 passed in 5.81s`. Verbatim `attention` regression suites (`python3 -m pytest tests/test_attention*.py tests/test_readers_attention.py`): `226 passed in 7.64s`. Verbatim combined affected existing suites (`test_plans_board`, `test_plans_index`, `test_cli_find`, `test_readers_selectors_find`, `test_research_index`, `test_attention*`, `test_readers_attention`, `test_metadata_single_owner`, `test_review_staleness_advisory`, `test_artifact_meta*`): `486 passed in 11.50s`. Verbatim `tests/test_readers_check_engine.py tests/test_query_commands_perf.py tests/test_metadata_single_owner.py`: `68 passed in 4.95s`. Verbatim final full repository suite (`aw suite`, running bare `pytest` over core tier): `3110 passed, 1 skipped, 11 warnings in 50.55s` (exit code 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:32ren-yuh36` (which transitively requires `executed:79gec-naq67`, `executed:68guy-yox20`, `executed:20xap-hop99`, and `executed:52cib-xid36`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/plans.py`, `agent_workflows/plans_index.py`, `agent_workflows/research_index.py`, `agent_workflows/cli.py`, and `tests/test_query_commands_perf.py`. Reconcile any necessary out-of-fence edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize; stop only for a genuinely unsafe condition (such as missing prerequisite symbols or an unresolvable concurrent edit conflict).
3. **Validation honesty (HARD MUST):** Paste actual test, spy, and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit 61suh-hid15 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, the lifecycle transition depends on execution mode: inside an automated runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize`; in a direct/interactive execution session, the executor runs `aw ipd finalize 61suh-hid15 --actor <agent/model> --message "<summary>" --apply`. Never hand-roll a `git mv` to `.aw/records/plans/executed/`.

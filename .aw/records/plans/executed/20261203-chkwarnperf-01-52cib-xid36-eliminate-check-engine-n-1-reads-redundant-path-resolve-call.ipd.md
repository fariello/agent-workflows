---
id: 52cib-xid36
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52cib-xid36.jsonl; use `aw show 52cib-xid36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Eliminate check_engine N+1 reads, redundant Path.resolve calls, and unscoped attention advisory warnings

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `59qiv-geg99` by completing the remaining performance fixes across `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, and `agent_workflows/attention.py`. Commit `95fd182fd` already removed `SELECT * FROM "<type>" LIMIT 0` from `artifact_meta.read`, added `_SCAN_ONCE_KEYS` caching for `_open_for_read` and `_maybe_check_freshness`, and moved `check_engine._meta_records_with_fields` onto `artifact_meta.query(..., include_fields=True)`. This plan completes the remaining work: caching `_scan_repo_root` and per-connection type-table column metadata inside `artifact_meta.scan_once()`, adding primary-key-chunked field loading and indexed `id6s` / `has_release_gate` / `from_backlog_ids` filters to `artifact_meta.query()`, eliminating per-row `Path.resolve()` calls in `check_engine._meta_records_with_fields` and `_is_record_excluded_dir`, and scoping `release_gate_warnings`, `graduated_closable_warnings`, and their `attention._run_with_scan_once` call sites to matched candidate backlog items through indexed Structured Query Language (`SQL`) lookups against `.aw/state/index.db`. Together with `95fd182fd`, these changes reduce advisory warning execution on this repository (3,727 cached artifacts) from the pre-`95fd182fd` backlog baseline of ~4,692 ms (5,554 `artifact_meta.read` calls and 46,119 `Path.resolve()` calls) to single-digit milliseconds toward the mandatory `< 50 ms` post-metastore artifact selection and filtering budget while keeping every warning, remedy, and test outcome unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Cache root resolution and table columns, and add indexed/PK-chunked queries in artifact_meta

- [x] E-01 Cache `_scan_repo_root` and per-connection type-table column tuples inside `agent_workflows/artifact_meta.py::scan_once()`, avoid duplicate standalone root-key resolution across `_open_for_read` and `_maybe_check_freshness`, optimize `artifact_meta.py::query(..., include_fields=True)` to fetch small result sets by primary key (`WHERE id6 IN (?, ...)`), and add additive parameterized indexed filters (`id6s`, `has_release_gate`, and `from_backlog_ids`) to `artifact_meta.py::query`.
  - Depends on: none
  - Expected outcome: Inside `artifact_meta.scan_once()`, `_scan_repo_root` caches resolved repo roots alongside the existing `_SCAN_ONCE_KEYS` cache (each distinct `records_root`, `state_root`, and `repo_root` resolves once, `O(1)` per root), and standalone calls outside `scan_once()` compute `_scan_root_key` once per read call instead of twice. `artifact_meta.read()` and `artifact_meta.query(..., include_fields=True)` reuse cached column tuples per `(id(conn), table_name)` inside `scan_once()` (keeping zero `SELECT * FROM "<type>" LIMIT 0` statements, already removed in `95fd182fd`). `artifact_meta.query()` binds all new filters via SQLite `?` placeholders, supports `id6s`, `has_release_gate`, and `from_backlog_ids` using existing SQLite indexes (`artifacts` primary key, `release_gates` primary key, and `idx_lineage_parent_id6`) with `None`-safe `NULLS FIRST` sort and deduplication across 500-item chunks, fetches type-table fields by `WHERE id6 IN (?, ...)` when the matched row count is at or below 500, and preserves all existing defaults, sort order, and single-owner metadata contracts.
  - Execution state: performed

### Task group 2: Eliminate per-row Path.resolve calls and scope advisory warnings in check_engine

- [x] E-02 Extend `agent_workflows/check_engine.py::_meta_records_with_fields` with optional filter pushdowns (`status`, `id6s`, `has_release_gate`, and `from_backlog_ids`) into `artifact_meta.py::query(..., include_fields=True)` and eliminate per-row `Path.resolve()` calls in `check_engine.py::_meta_records_with_fields` and `check_engine.py::_is_record_excluded_dir`.
  - Depends on: E-01
  - Expected outcome: `_meta_records_with_fields` forwards `status`, `id6s`, `has_release_gate`, and `from_backlog_ids` into `artifact_meta.query(..., include_fields=True)` (preserving zero per-row `artifact_meta.read()` calls and defect skipping from `95fd182fd`), resolves `records_root`, `scan_repo`, and `repo_root` at most once outside the row loop, builds `seen_paths` deduplication keys lexically under the resolved roots while continuing to return `abs_p` anchored under the unresolved `records_root` (preserving cross-platform `d.location == str(item_file)` parity on macOS `/var` vs `/private/var` and Windows short paths), checks excluded directories directly against relative segments on safe normalized cache paths (handling `@repo/` prefixes), and applies the new pushdown filters consistently to companion staged overlays without per-row `Path.resolve()`. `_is_record_excluded_dir` checks lexical `Path.relative_to()` across bases before falling back to `Path.resolve()`, cutting per-row `Path.resolve()` calls to zero for normalized paths under a base.
  - Execution state: performed

- [x] E-03 Scope `agent_workflows/check_engine.py::release_gate_warnings`, `graduated_closable_warnings`, `_from_backlog_carrier_index`, `find_from_backlog_plans`, and `find_from_backlog_specs` through indexed SQLite lookups on candidate backlog items and their `from_backlog` carriers, while preserving backward-compatible signatures, legacy pre-cutover fallback, and companion staged overlay parity.
  - Depends on: E-02
  - Expected outcome: `release_gate_warnings(repo_root, *, item_ids=None)` and `graduated_closable_warnings(repo_root, *, item_ids=None)` accept an optional keyword-only `item_ids` collection (defaulting to `None` for all existing callers) and return `[]` immediately with zero queries or disk walks when `item_ids` is empty. `release_gate_warnings` queries only open release-gated backlog items first and then queries only `ipd` carriers linked to those item IDs via `from_backlog_ids`. `graduated_closable_warnings` queries only `graduated` backlog items via SQLite on metadata-v2 repositories (when `(records_root / "meta").is_dir()`, skipping `_backlog._iter_items` full-directory disk walks while retaining fallback when `meta/` is absent), queries only `ipd` and `spec` carriers linked to those IDs via `from_backlog_ids`, evaluates `.spec.md` terminal status from the already-loaded carrier `State.status == "implemented"` without calling `_meta_state_for_path` or `artifact_meta.read`, and formats `rel_carrier` lexically against `repo_root` / once-resolved `repo_root_res`. Every carrier's `from_backlog` field continues to be validated through `_meta_from_backlog` (`ipd_schema.classify_source_link`) so multi-valued, malformed, and sentinel values keep identical rejection behavior.
  - Execution state: performed

### Task group 3: Scope attention advisory warnings to matched backlog items

- [x] E-04 Update `agent_workflows/attention.py::_run_with_scan_once` to pass matched candidate backlog `item_ids` into `check_engine.release_gate_warnings` and `check_engine.graduated_closable_warnings` when `selectors_arg` is set, short-circuiting when no candidate backlog item matches, and eliminate per-item `Path.resolve()` calls in the warning post-filters.
  - Depends on: E-03
  - Expected outcome: During a selector-filtered invocation such as `aw att metastore`, `_run_with_scan_once` derives open-blocker candidate backlog IDs (`it.tree == "backlog"` with `open` status or `/open/` path and `blocks_release`) for `release_gate_warnings` and graduated candidate backlog IDs (`it.tree == "backlog"` and `it.native_status == "graduated"`) for `graduated_closable_warnings`, skipping each call completely when its candidate set is empty. The post-filter canonicalizes `repo_root` at most once outside the loop and compares normalized repo-relative Portable Operating System Interface (`POSIX`) paths instead of calling `(repo_root / it.path).resolve()` and `(repo_root / w.location).resolve()` per item. Unfiltered invocations (`not selectors_arg`) keep identical behavior by calling both functions with `item_ids=None`.
  - Execution state: performed

### Task group 4: Behavioral, call-count, parity, and timing verification

- [x] E-05 Add behavioral and performance regression tests in `tests/test_check_engine_warnings_perf.py` covering zero N+1 `artifact_meta.read` calls, zero `SELECT * FROM "<type>" LIMIT 0` queries, `O(1)` root `Path.resolve()` counts, scoped vs unscoped warning parity, multi-valued/sentinel `from_backlog` rejection, multi-carrier and `.spec.md` terminal checks, legacy pre-cutover fallback, single-owner metadata monkeypatch compatibility, and live-corpus timing measurements; then run all affected suites and the full test suite.
  - Depends on: E-04
  - Expected outcome: `tests/test_check_engine_warnings_perf.py` and all existing `check_engine`, `artifact_meta`, `attention`, and single-owner metadata test suites pass unchanged, and measured combined scoped wall-clock time for `release_gate_warnings` plus `graduated_closable_warnings` on this repository for `metastore` is single-digit milliseconds (well under `< 50 ms`, down from the pre-`95fd182fd` baseline of ~4,692 ms) with zero `artifact_meta.read` calls, zero `LIMIT 0` queries, and `O(1)` `Path.resolve()` calls per root.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single metadata reader (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py`): `tests/test_metadata_single_owner.py` verifies that `agent_workflows/artifact_meta.py::read`, `query`, `history`, `resolve`, and `read_at` are the sole metadata readers by monkeypatching those five functions with `_fake_query` / `_fake_read`. Routing all candidate backlog and carrier lookups through `artifact_meta.query(..., include_fields=True)` preserves single-owner compliance and monkeypatch compatibility; Python-side filtering via `_meta_from_backlog` and `id6` membership keeps `_fake_query`'s injected sentinel from leaking into unrelated lookups.
- Existing SQLite indexes require no schema change: `agent_workflows/artifact_meta.py::generate_schema` already defines `artifacts(id6 TEXT PRIMARY KEY)`, `idx_artifacts_type_status ON artifacts(type, status)`, `release_gates(id6, release_raw)` primary key, and `idx_lineage_parent_id6 ON lineage(parent_id6)`. Every indexed query needed by this plan uses existing indexes without changing `schema_hash` or forcing cache rebuilds.
- Cardinality and sentinel validation (`tests/test_from_backlog_cardinality.py`, `tests/test_check_engine_release_gate.py`): `artifact_meta.replay` projects list-valued `from_backlog` fields into one `lineage` row per element and populates `parent_id6` via anchored `ID6_RE` for bare single-token `id6` values (storing `parent_id6 = NULL` for multi-ID comma strings and sentinels), whereas `check_engine._meta_from_backlog` delegates to `ipd_schema.classify_source_link` and rejects multi-valued strings (`SOURCE_LINK_MALFORMED`) and sentinels (`-`, `none`, `unresolved`). Indexed `lineage` lookups must therefore act as a candidate filter whose returned `State` rows still pass through `_meta_from_backlog(st)`.
- Already-landed changes from commit `95fd182fd`: `artifact_meta.py::read` already removed `SELECT * FROM "<type>" LIMIT 0` (reusing `t_cur.description`), `artifact_meta.py::_scan_root_key` already caches `(records_root, state_root)` via `_SCAN_ONCE_KEYS` inside `scan_once()`, and `check_engine.py::_meta_records_with_fields` already queries `artifact_meta.query(..., include_fields=True)` with zero per-row `artifact_meta.read()` calls. This plan builds on top of `95fd182fd` without re-implementing or duplicating those changes.
- Terminal carrier definitions (`agent_workflows/check_engine.py::_carrier_is_executed`): a plan (`.ipd.md`) is terminal executed when `"executed"` appears in `path.parts` (covering sharded `executed/YYYYMM/` archives), whereas a spec (`.spec.md`) is terminal implemented when its metadata `status == "implemented"`.
- Companion staged overlays (`agent_workflows/check_engine.py::_meta_records_with_fields`): when `lane_containment.companion_staged_records_root(repo_root)` returns a staged root, staged records override base records by relative path or `id6`, and deleted baseline paths are suppressed. Normal repositories return `None` and skip the overlay block.
- Coordination with sibling `metastore` performance items: sibling plan `20xap-hop99` (backlog `52xar-yag22`) touches `artifact_meta.query` (adding `types`, `statuses`, `match_legacy_raw_set`, `path_contains`, `include_invalid`) and earlier selector-matching sections of `attention.py::_run_with_scan_once`. This plan (`59qiv-geg99`) adds orthogonal filters (`id6s`, `has_release_gate`, `from_backlog_ids`) and connection/read caching in `artifact_meta.py`, modifies `check_engine.py`, and updates only the advisory warning blocks at the end of `attention.py::_run_with_scan_once`, so `Item-Dependencies` is `none`.
- Behavioral tests only: tests must assert observable outputs, exit codes, runtime call counts, SQL statement traces, and timings without inspecting source code via `ast`, `inspect`, regex, or line counting.

## Findings

Pre-`95fd182fd` historical baseline measurements collected when backlog `59qiv-geg99` was graduated (`.aw/state/index.db` warm, 3,727 rows in `artifacts`, 2,059 `ipd`, 52 `spec`, 1,384 `backlog`, 1,708 `lineage`, 1,709 `release_gates`; note that commit `95fd182fd` subsequently landed `LIMIT 0` removal in `artifact_meta.read`, `_SCAN_ONCE_KEYS` caching for `_open_for_read`/`_maybe_check_freshness`, and batch `include_fields=True` in `check_engine._meta_records_with_fields`, while per-row `Path.resolve()` in `_meta_records_with_fields`/`_is_record_excluded_dir`, `_scan_repo_root` resolution, full-table type loads in `query(..., include_fields=True)`, unscoped advisory warnings, `_backlog._iter_items` walks, `.spec.md` `_carrier_is_executed` re-reads, and `attention._run_with_scan_once` post-filter `Path.resolve()` loops remain live on `HEAD`):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| `check_engine.release_gate_warnings(repo)` (unscoped) | 3,340.9 ms; 3,443 `artifact_meta.read` calls; 27,684 `Path.resolve` calls | Calls `_meta_records_with_fields` for all 2,059 `ipd` rows and all 1,384 `backlog` rows, issuing one `artifact_meta.read(st.id6)` per row plus per-row `Path.resolve()` in `_meta_records_with_fields`, `_is_record_excluded_dir`, `_open_for_read`, `_maybe_check_freshness`, and `_scan_repo_root`. |
| `check_engine.graduated_closable_warnings(repo)` (unscoped) | 1,351.5 ms; 2,111 `artifact_meta.read` calls; 18,435 `Path.resolve` calls | Calls `_from_backlog_carrier_index` (2,059 `ipd` + 52 `spec` N+1 `read()` calls), `_meta_state_map(repo, "backlog")` (1,384 rows with `is_symlink()`), and `_backlog._iter_items` (full directory walk + per-file `p.resolve()`). |
| Combined advisory warnings during `aw att metastore` | 4,692.4 ms; 5,554 `artifact_meta.read` calls; 46,119 `Path.resolve` calls | `attention._run_with_scan_once` runs both warning functions unscoped over all 3,727 artifacts and filters by `(repo_root / it.path).resolve()` only afterward. |
| `artifact_meta.read` SQLite statements per call | 3 statements per row | Executes `SELECT ... FROM artifacts`, `SELECT * FROM "<type>" WHERE id6 = ?`, and a discarded-cursor second query `SELECT * FROM "<type>" LIMIT 0` solely to read `cursor.description`. |
| `artifact_meta.query(..., include_fields=True)` type-table query | Full-table `SELECT * FROM "<type>"` | Fetches every row in the type table and filters in Python even when `query` matched only 2 or 4 rows. |
| Raw SQLite indexed lookup: 2 `metastore` open blockers (`artifacts` primary key (`PK`) + `release_gates` `PK`) | 0.197 ms (`SEARCH a USING INDEX sqlite_autoindex_artifacts_1`, `SEARCH rg USING COVERING INDEX sqlite_autoindex_release_gates_1`) | Existing indexes answer scoped backlog lookup directly in sub-millisecond time. |
| Raw SQLite indexed lookup: `JOIN lineage` carriers for 4 `metastore` graduated items | 0.211 ms (`SEARCH l USING INDEX idx_lineage_parent_id6`, `SEARCH a USING INDEX sqlite_autoindex_artifacts_1`) | Joining `lineage` on `parent_id6` avoids scanning `ipd` or `spec` tables. |
| Raw SQLite indexed lookup: all 71 open blockers with `release_gates` and all 35 `graduated` backlog items (unscoped) | 1.151 ms (`open` gated) and 0.113 ms (`graduated`) | Even unscoped calls touch 71 open blockers and 35 graduated items instead of 3,727 records. |

Live corpus counts verified in `.aw/state/index.db`:
- `artifacts` rows with `valid = 1` and non-empty `defect`: 0.
- `ipd` rows with non-empty `from_backlog` absent from `lineage`: 0.
- `metastore` open backlog items with `release_gates`: 2; `metastore` graduated backlog items: 4.
- `backlog` rows in `artifacts` store `disposition = NULL` (directory bucket is in `path`, status in `status`), so open-directory filtering must check path segments (`parent_dirs={"open"}`), not `disposition`.

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    ATTENTION_RUN_WITH_SCAN_ONCE ||--o| RELEASE_GATE_WARNINGS : "scopes open-blocker item_ids to"
    ATTENTION_RUN_WITH_SCAN_ONCE ||--o| GRADUATED_CLOSABLE_WARNINGS : "scopes graduated item_ids to"
    RELEASE_GATE_WARNINGS ||--|{ META_RECORDS_WITH_FIELDS : "queries open blockers and ipd carriers via"
    GRADUATED_CLOSABLE_WARNINGS ||--|{ META_RECORDS_WITH_FIELDS : "queries graduated items and carriers via"
    META_RECORDS_WITH_FIELDS ||--|| ARTIFACT_META_QUERY : "batch-loads fields via"
    ARTIFACT_META_QUERY ||--|| INDEX_DB : "reads indexed artifacts, lineage, release_gates, and type tables in"
```

### Scoped advisory warning and batch-field lookup flow

```mermaid
flowchart TD
    A["Enter warning blocks in attention._run_with_scan_once"] --> B{"selectors_arg provided?"}
    B -->|"Yes"| C["Extract matched candidate backlog item_ids from items"]
    B -->|"No"| D["Pass item_ids=None (unscoped repository sweep)"]
    C --> E{"Candidate item_ids empty?"}
    E -->|"Yes"| F["Short-circuit with [] (0 queries, 0 disk walks)"]
    E -->|"No"| G["Call release_gate_warnings and graduated_closable_warnings with item_ids"]
    D --> G
    G --> H{"Metadata-v2 repo (meta/ under records_root exists)?"}
    H -->|"Yes"| I["Query candidate backlog rows via artifact_meta.query (id6s / status / has_release_gate, include_fields=True)"]
    H -->|"No (pre-cutover legacy)"| J["Scan backlog files via _backlog._iter_items filtered by item_ids"]
    I --> K{"Any qualifying open-gated or graduated backlog items?"}
    J --> K
    K -->|"No"| F
    K -->|"Yes"| L["Query only matching ipd/spec carriers via artifact_meta.query (from_backlog_ids, include_fields=True)"]
    L --> M["Validate each carrier via _meta_from_backlog and check terminal state from path or State.status"]
    M --> N["Emit Drift warnings and post-filter via once-canonicalized lexical POSIX paths"]
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py` (E-01):**
   - Extend `scan_once()` alongside existing `_SCAN_ONCE_KEYS` and `_SCAN_ONCE_LEGACY_CTX` with two `scan_once()`-scoped `ContextVar` caches (proposed new symbols) initialized inside `scan_once()` and reset in `scan_once()`'s `finally` block (clearing `_SCAN_ONCE_TABLE_COLS` in `drop_scan_freshness()` if needed):
     - `_SCAN_ONCE_RESOLVED: ContextVar[Optional[Dict[str, Path]]]` mapping raw repo/target root path strings to resolved `Path` objects for `_scan_repo_root`.
     - `_SCAN_ONCE_TABLE_COLS: ContextVar[Optional[Dict[Tuple[int, str], Tuple[str, ...]]]]` mapping `(id(conn), table_name)` to cached column name tuples. Because `_SCAN_ONCE_CONNS` retains strong references to every open connection until `scan_once()` exits, `id(conn)` cannot be reused during the scope.
   - Add helper `_resolve_root_path(path: Path) -> Path` (proposed new symbol) that consults `_SCAN_ONCE_RESOLVED` when inside `scan_once()` and calls `path.resolve()` once per distinct root string; outside `scan_once()`, resolves directly. Use `_resolve_root_path` in `_scan_repo_root` (keeping `_scan_root_key` + `_SCAN_ONCE_KEYS` as the single cache for `(records_root, state_root)`).
   - Accept an optional pre-computed `cache_key: Optional[Tuple[str, str]] = None` in `_open_for_read` and `_maybe_check_freshness`, and compute `_scan_root_key(records_root, state_root)` once per read call in `read`, `history`, `resolve`, `query`, `query_lineage`, and `review_rows` so standalone calls outside `scan_once()` resolve each root at most once instead of twice.
   - In `read(id6, *, project_context=None)`:
     - Keep the post-`95fd182fd` single `SELECT * FROM "{t}" WHERE id6 = ?` query (zero `LIMIT 0` queries) and read column names from `_SCAN_ONCE_TABLE_COLS` when cached for `(id(conn), t)`, else derive `tuple(d[0] for d in t_cur.description)` and store it in `_SCAN_ONCE_TABLE_COLS` when active.
   - In `query(*, project_context=None, include_fields=False, **filters)`:
     - Add additive, backward-compatible indexed filters using parameterized SQLite `?` placeholders exclusively:
       - `id6s`: collection of `id6` strings. Deduplicate into a sorted tuple; if empty, short-circuit and return an empty `QueryResult([], incomplete)` without scanning `artifacts`. Otherwise add `a.id6 IN (?, ...)` (chunked at 500 parameters per SQLite query if `len(id6s) > 500`, deduplicating by `st.id6` and sorting merged rows with `None`-safe `NULLS FIRST` key `(st.set_id is not None, st.set_id or "", st.order_nn is not None, st.order_nn if st.order_nn is not None else 0, st.id6 or "")` to match SQLite `ORDER BY a.set_id, a.order_nn, a.id6`).
       - `has_release_gate`: when `True`, add `EXISTS (SELECT 1 FROM release_gates rg WHERE rg.id6 = a.id6)` (uses covering primary key index `sqlite_autoindex_release_gates_1`).
       - `from_backlog_ids`: collection of parent backlog `id6` strings. Deduplicate into a sorted tuple; if empty, short-circuit to an empty `QueryResult([], incomplete)`. Otherwise drive the query via `JOIN lineage l ON l.child_id6 = a.id6` with `SELECT DISTINCT ...` and `l.relation = 'from_backlog' AND l.parent_id6 IN (?, ...)` (chunked at 500 parameters if needed, deduplicating by `st.id6` and sorting with the same `None`-safe `NULLS FIRST` key), so SQLite uses `idx_lineage_parent_id6` followed by primary key lookup on `artifacts(id6)`.
     - Optimize `include_fields=True` type-table loading: when `len(state_by_id) <= 500`, query `SELECT * FROM "{t}" WHERE id6 IN (?, ...)` by primary key with parameterized `?` placeholders instead of scanning the entire type table; keep the single `SELECT * FROM "{t}"` query only when `len(state_by_id) > 500`. Reuse `_SCAN_ONCE_TABLE_COLS` for column names and `id_idx` when active.

2. **`agent_workflows/check_engine.py`: `_is_record_excluded_dir` and `_meta_records_with_fields` (E-02):**
   - Update `_is_record_excluded_dir(path: Path, *bases: Optional[Path]) -> bool`:
     - Attempt pure lexical `path.relative_to(base).parts[:-1]` across each non-`None` `base` first (zero filesystem syscalls). If any lexical `relative_to` succeeds, return `any(part in layout.RECORD_SCAN_EXCLUDED_DIRS for part in rel_parts)` immediately.
     - Fall back to resolving `path` and `base` only when no lexical `relative_to` matched (for example, when one argument traverses a symlink alias and the other does not).
   - Update `_meta_records_with_fields(repo_root, meta_type, *, suffix=None, parent_dirs=None, status=None, id6s=None, has_release_gate=False, from_backlog_ids=None)`:
     - Forward optional filter pushdowns (`status`, `id6s`, `has_release_gate`, `from_backlog_ids`) directly to `_meta.query(type=meta_type, project_context=ctx, include_fields=True, ...)`, preserving the post-`95fd182fd` zero-`read()` batch query and `st.valid == 0 or st.defect` skip.
     - Resolve `records_root_res = records_root.resolve()`, `scan_repo_res = scan_repo.resolve() if scan_repo is not None else None`, and `repo_root_res = repo_root.resolve()` once outside the loop.
     - For safe normalized cache paths (`st.path` without `..`, without `\\`, and without leading `/`), construct the `seen_paths` deduplication key lexically under `scan_repo_res` (stripping `"@repo/"` when `st.path.startswith("@repo/")`) or `records_root_res` and check excluded directory segments directly on the relative segments (zero per-row `Path.resolve()` calls), while still appending `abs_p` (anchored under the unresolved `records_root` / `scan_repo`) to `out` so cross-platform `d.location == str(item_file)` parity holds on macOS (`/var` vs `/private/var`) and Windows short paths; fall back to `abs_p.resolve()` and `_is_record_excluded_dir` only for non-normalized paths.
     - Pass `repo_root_res` (or check lexical prefix against `repo_root_res` / `records_root_res`) when calling `_core.is_ignored_path` so normalized paths take the zero-syscall lexical fast path.
     - Apply `id6s` (`st.id6 in norm_id6s`), `status` (`st.status == status`), `has_release_gate` (`bool((st.fields or {}).get("blocks_release"))`), and `from_backlog_ids` (`_meta_from_backlog(st) in norm_from_backlog_ids`) filters consistently to any companion staged overlay entries (`staged_root is not None`), and use lexical `relative_to` against `records_root` / `records_root_res` and `staged_root` / `staged_root_res` instead of calling `abs_p.resolve()` inside the staged filter loop.

3. **`agent_workflows/check_engine.py`: scoped advisory warnings and carrier lookups (E-03):**
   - Add an internal helper `_from_backlog_carrier_records(repo_root: Path, *, backlog_ids: Optional[Collection[str]] = None, meta_types: Tuple[Tuple[str, str], ...] = (("ipd", ".ipd.md"), ("spec", ".spec.md"))) -> Dict[str, List[Tuple[Path, Any]]]` (proposed new symbol):
     - When `backlog_ids is not None`: normalize to a set of valid `id6` strings; if empty, return `{}` immediately.
     - Query each `(meta_type, suffix)` via `_meta_records_with_fields(repo_root, meta_type, suffix=suffix, from_backlog_ids=norm_ids)`.
     - Validate every returned carrier through `_meta_from_backlog(st)` (which runs `ipd_schema.classify_source_link`, rejecting multi-ID strings and sentinels) and verify membership in `norm_ids` when scoped (protecting against test monkeypatches such as `_fake_query`).
   - Update `_from_backlog_carrier_index(repo_root: Path, *, backlog_ids: Optional[Collection[str]] = None) -> Dict[str, List[Tuple[Path, Optional[str]]]]` to delegate to `_from_backlog_carrier_records`, keeping its exact return type and behavior for all callers.
   - Update `find_from_backlog_plans(repo_root, item_id6)` and `find_from_backlog_specs(repo_root, item_id6)` to pass `from_backlog_ids=(item_id6,)` into `_meta_records_with_fields` while still verifying `_meta_from_backlog(st) == item_id6`.
   - Add helper `_carrier_state_is_executed(path: Path, state: Optional[Any]) -> bool` (proposed new symbol): returns `"executed" in path.parts` for `.ipd.md`, `state.status == "implemented"` for `.spec.md` when `state is not None`, and falls back to `_carrier_is_executed(path)` otherwise.
   - Update `release_gate_warnings(repo_root: Path, *, item_ids: Optional[Collection[str]] = None) -> List[_core.Drift]`:
     - When `item_ids is not None`: normalize valid `id6` tokens; return `[]` immediately if empty.
     - Inside `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():`:
       1. Query candidate open release-gated backlog items FIRST via `_meta_records_with_fields(repo_root, "backlog", suffix=".md", parent_dirs=frozenset({"open"}), id6s=norm_ids, has_release_gate=True)`.
       2. Collect `(f, _id6, item_gate)` entries where `f.parent.name == "open"`, `item_gate = _meta_single_token((st.fields or {}).get("blocks_release"))`, and `_id6 = _meta_declared_id6(st)` are non-empty (and `_id6 in norm_ids` when scoped). If empty, return `[]` immediately without querying `ipd`.
       3. Query only `ipd` carriers for those qualifying `open_ids` via `_from_backlog_carrier_records(repo_root, backlog_ids=open_ids, meta_types=(("ipd", ".ipd.md"),))`.
       4. Compute `plan_gates_by_backlog` and `all_plans_executed_by_backlog` and emit the exact same `check.orphaned-live-blocker` `Drift` records and `--status done` / `--status graduated` remedies.
   - Update `graduated_closable_warnings(repo_root: Path, *, item_ids: Optional[Collection[str]] = None) -> List[_core.Drift]`:
     - When `item_ids is not None`: normalize valid `id6` tokens; return `[]` immediately if empty.
     - Inside `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():`:
       1. Resolve `ctx = _meta_context_for_repo(repo_root)` and `records_root = Path(ctx.logical_roots["records"])`.
       2. When `(records_root / "meta").is_dir()` (metadata-v2 repository), load candidate graduated backlog items directly via `_meta_records_with_fields(repo_root, "backlog", suffix=".md", status="graduated", id6s=norm_ids)` (zero `_backlog._iter_items` disk walk, zero `_meta_state_map` full-backlog load). When `meta/` under `records_root` is absent (legacy pre-cutover fixture), fall back to `_backlog._iter_items(repo_root)` filtered by `st_obj.status == "graduated"` and `norm_ids`.
       3. Extract qualifying `(item_path, item_id6)` pairs where `st.status == "graduated"` and `item_id6 = _meta_declared_id6(st)` is present (and in `norm_ids` when scoped). If empty, return `[]` immediately.
       4. Query only `ipd` and `spec` carriers for those `graduated_ids` via `_from_backlog_carrier_records(repo_root, backlog_ids=graduated_ids)`.
       5. Check terminal state using `_carrier_state_is_executed(p, carrier_st)` (zero extra `artifact_meta.read` or `Path.resolve()` calls for `.spec.md` carriers).
       6. Compute `rel_carrier` using lexical `relative_to` against `repo_root`, then once-resolved `repo_root_res` (falling back to `first_carrier.resolve().relative_to(repo_root_res)` only if neither lexical check matches; zero per-warning `repo_root.resolve()`). Emit the exact same `check.graduated-item-closable` `Drift` records and `--status done --evidence <rel_carrier>` remedies.

4. **`agent_workflows/attention.py` (E-04):**
   - Add a small helper `_normalize_warning_rel_path(raw_path: str, repo_root: Path, repo_root_res: Optional[Path], records_root_res: Optional[Path] = None) -> str` (proposed new symbol) that converts a repo-relative or absolute path to a normalized repo-relative POSIX string using `posixpath.normpath` and lexical prefix checks against `repo_root`, once-resolved `repo_root_res`, and (for companion/external storage) once-resolved `records_root_res` mapped to `".aw/records/" + rel` (zero per-item `Path.resolve()` calls).
   - Update the `release-gate-warnings` and `graduated-closable` blocks in `_run_with_scan_once`:
     - When `selectors_arg` is set:
       - Derive `open_blocker_ids = frozenset(it.id for it in items if it.tree == "backlog" and (it.native_status == "open" or "open" in it.path.replace("\\", "/").split("/")[:-1]) and it.blocks_release and it.blocks_release != "-" and it.id and core.ID6_RE.fullmatch(it.id))`. Call `_ce.release_gate_warnings(repo_root, item_ids=open_blocker_ids)` only when `open_blocker_ids` is non-empty (otherwise `gate_warnings = []`).
       - Derive `graduated_ids = frozenset(it.id for it in items if it.tree == "backlog" and it.native_status == "graduated" and it.id and core.ID6_RE.fullmatch(it.id))`. Call `_ce.graduated_closable_warnings(repo_root, item_ids=graduated_ids)` only when `graduated_ids` is non-empty (otherwise `closable_warnings = []`).
       - Post-filter any returned warnings against `selected_rel_paths` using `_normalize_warning_rel_path` with `repo_root_res` (and `records_root_res` when needed) computed at most once outside the loop (eliminating `(repo_root / it.path).resolve()` and `(repo_root / w.location).resolve()`).
     - When `selectors_arg` is empty: call `_ce.release_gate_warnings(repo_root)` and `_ce.graduated_closable_warnings(repo_root)` unchanged so unfiltered warning output stays identical.

5. **`tests/test_check_engine_warnings_perf.py` (proposed new test file, E-05):**
   - Add focused unittest/pytest tests verifying all observable behaviors, call counts, SQL traces, and performance budgets:
     - Zero N+1 `artifact_meta.read` calls: spy on `artifact_meta.read` during `_meta_records_with_fields`, `_from_backlog_carrier_index`, `release_gate_warnings`, and `graduated_closable_warnings` (including `.spec.md` carriers) and assert `0` calls.
     - Zero `LIMIT 0` queries and column-cache behavior in `artifact_meta.read`: attach a `sqlite3.Connection.set_trace_callback` spy during repeated `artifact_meta.read()` calls inside `scan_once()` and assert zero `LIMIT 0` statements execute and every typed field matches; also verify `artifact_meta.query` chunking (> 500 `id6s`/`from_backlog_ids`, including `None` `set_id`/`order_nn` rows) and empty-collection short-circuiting.
     - `O(1)` root `Path.resolve()` counts: instrument `Path.resolve` across a 5-record fixture vs a 50-record fixture for `_meta_records_with_fields`, `_is_record_excluded_dir`, `release_gate_warnings`, `graduated_closable_warnings`, and `artifact_meta.read` inside `scan_once()`, asserting call counts stay constant (`O(1)`) and do not scale linearly with record count.
     - Scoped vs unscoped parity and short-circuiting: verify `release_gate_warnings(repo, item_ids=...)` and `graduated_closable_warnings(repo, item_ids=...)` match the filtered subset of unscoped calls across pending-carrier, executed-carrier, multi-carrier (all executed vs pending ungated), `.spec.md` implemented vs approved, multi-valued/malformed `from_backlog`, sentinel `from_backlog` (`-`, `none`, `unresolved`), excluded dirs, symlinked `repo_root`, and companion/external `records_root`; verify empty `item_ids=()` executes zero `artifact_meta.query` calls and zero `_backlog._iter_items` calls.
     - `attention._run_with_scan_once` integration: verify `attention.run` with a selector matching non-backlog items skips both warning functions, with a selector matching backlog items passes only the matched candidate `item_ids`, renders identical warning text, and executes zero per-item `Path.resolve()` calls in the warning post-filters.
     - Legacy pre-cutover fallback and single-owner compatibility: verify `graduated_closable_warnings` still detects closable items when `meta/` under `records_root` is absent, and verify `tests/test_metadata_single_owner.py` passes unchanged.
     - Live-corpus timing benchmark: with a warm `.aw/state/index.db` in this repository (or a multi-hundred-record fixture when absent), measure scoped `release_gate_warnings` plus `graduated_closable_warnings` for `metastore` (and unscoped repository-wide timings) and assert scoped execution completes well under the mandatory `< 50 ms` ceiling.

## Deferred / out of scope (with reason)

- Deduplicating `attention.py::selector_match_facts` and `filter_items_by_selectors` (24 `selectors.resolve_selectors` calls) and removing per-item `Path.resolve()` loops inside selector matching, `prune_drift_to_selection`, and `directly_named_item_paths` (backlog `52xar-yag22`).
  - Carrier: 20xap-hop99
  - Carrier-Evidence: .aw/records/plans/executed/20261203-attselperf-01-20xap-hop99-deduplicate-attention-selector-resolution-and-eliminate-per.ipd.md
- Pushing `agent_workflows/attention.py::scan` itself into SQLite before Markdown body reads, lazy or cached body counters (open questions `OQs`, execution `Exec`, validation `Valid`), and scoping `plan_readiness.review_staleness_index` and `attention._reclassify_stale_research` / `research_index.py`.
  - Carrier: 57ket-jop16
- Rewriting unrelated full-repository `aw check` rules (such as `check_release_gate_consistency` or `check_live_bug_gate`) beyond the automatic speedup they receive from `_meta_records_with_fields` and `_from_backlog_carrier_index`.
  - Carrier-Declined: backlog `59qiv-geg99` scopes warning scoping specifically to `release_gate_warnings`, `graduated_closable_warnings`, their invocations from `attention._run_with_scan_once`, and the underlying `_meta_records_with_fields` / `_is_record_excluded_dir` / `artifact_meta` bottlenecks; changing `aw check` gate logic is outside scope.

## Scope check

- Over-scope: Modifying `attention.scan()` disk walks (`57ket-jop16`), modifying `selectors.py` or `attention.filter_items_by_selectors` (`52xar-yag22` / `20xap-hop99`), altering the SQLite schema or `schema_hash` in `artifact_meta.generate_schema`, or modifying any existing test file (backlog `59qiv-geg99` requires existing test suites to pass unchanged).
- Under-scope: Adding pushdown filters to `_meta_records_with_fields` without also caching `_scan_repo_root` and per-connection type-table column tuples in `artifact_meta`, without eliminating per-row `Path.resolve()` in `_meta_records_with_fields` and `_is_record_excluded_dir`, without eliminating `_backlog._iter_items` full-directory walks and per-spec `_carrier_is_executed` re-reads in `graduated_closable_warnings`, or without removing per-item `(repo_root / it.path).resolve()` in `attention._run_with_scan_once`'s warning post-filters. All of these are covered across E-01 through E-05. If implementation finds another per-row `Path.resolve()` or N+1 `artifact_meta.read` inside `_meta_records_with_fields`, `_is_record_excluded_dir`, `release_gate_warnings`, or `graduated_closable_warnings`, fix it within these files and pin it in `tests/test_check_engine_warnings_perf.py`.

## Required tests / validation

Run the new regression test suite plus all existing `check_engine`, `artifact_meta`, `attention`, and single-owner metadata test suites using the repository's bare `python3 -m pytest` command (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_check_engine_warnings_perf.py`
2. `python3 -m pytest tests/test_check_engine_release_gate.py tests/test_graduated_closable_warning.py tests/test_readers_check_engine.py tests/test_from_backlog_cardinality.py tests/test_cutover_log_cli_creators_and_find.py`
3. `python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_legacy.py tests/test_artifact_meta_loader_parity.py tests/test_artifact_meta_replay.py tests/test_metadata_single_owner.py`
4. `python3 -m pytest tests/test_attention.py tests/test_readers_attention.py`
5. Ensure `.aw/state/index.db` is warm in the executing checkout (rebuilding it once via `aw index rebuild` if absent in a fresh worktree), then run a live-repository timing and call-count measurement for `release_gate_warnings` and `graduated_closable_warnings` (both scoped to `metastore` and unscoped) and paste the actual wall-clock milliseconds, `artifact_meta.read` count, SQLite `LIMIT 0` count, and `Path.resolve()` count into `V-05`.
6. Run the full repository test suite (`python3 -m pytest`) before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: backlog `59qiv-geg99` is an internal performance bug fix that preserves all command-line interface (`CLI`) flags, exit codes, warning rules, and output formats unchanged. Update internal docstrings in `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, and `agent_workflows/attention.py` wherever function signatures (`item_ids`, `backlog_ids`, `id6s`, `has_release_gate`, `from_backlog_ids`) or resolution behavior change.

## Open questions

None. All boundaries with sibling backlog items `52xar-yag22` (plan `20xap-hop99`) and `57ket-jop16`, existing SQLite indexes (`idx_artifacts_type_status`, `idx_lineage_parent_id6`, `release_gates` primary key), cardinality/sentinel parity, legacy fallback behavior, and single-owner metadata constraints (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py`) are resolved from repository evidence above.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` showing `scan_once()` `_scan_repo_root` resolution and table-column caches (`_SCAN_ONCE_RESOLVED`, `_SCAN_ONCE_TABLE_COLS`), single-resolution `cache_key` reuse across `_open_for_read` and `_maybe_check_freshness`, PK-chunked `WHERE id6 IN (?, ...)` field loading in `query(..., include_fields=True)`, and additive parameterized `id6s` / `has_release_gate` / `from_backlog_ids` filters (with `None`-safe `NULLS FIRST` chunk merge), plus actual `python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_meta_cache.py tests/test_metadata_single_owner.py tests/test_check_engine_warnings_perf.py` runner output proving zero `LIMIT 0` statements, `O(1)` root `Path.resolve()` calls, indexed query plans, and intact single-owner metadata behavior.
  - Observed evidence:
    Diff summary (`git diff --stat agent_workflows/artifact_meta.py`): `agent_workflows/artifact_meta.py | 256 ++++++++++++++++----` (adds `_SCAN_ONCE_RESOLVED`, `_SCAN_ONCE_TABLE_COLS`, `_resolve_root_path`, `_table_columns`, `drop_scan_freshness()` clearing `_SCAN_ONCE_TABLE_COLS`, single-resolution `cache_key` reuse across `_open_for_read` / `_maybe_check_freshness` in `read`/`history`/`resolve`/`query`/`query_lineage`/`review_rows`, parameterized `id6s` / `has_release_gate` / `from_backlog_ids` with 500-item chunking and `None`-safe `NULLS FIRST` sort, and `WHERE id6 IN (?, ...)` PK field loading when `len(state_by_id) <= 500`):
    ```diff
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3850,10 +3850,10 @@ def _scan_repo_root(ctx: Any, records_root: Path) -> Optional[Path]:
             raw_repo = getattr(ctx, "repo_root", None)
             if raw_repo:
    -            return Path(raw_repo).resolve()
    +            return _resolve_root_path(Path(raw_repo))
             raw_target = getattr(ctx, "target_repo", None)
             if raw_target:
    -            return Path(raw_target).resolve()
    +            return _resolve_root_path(Path(raw_target))
    @@ -5052,6 +5052,12 @@ _SCAN_ONCE_KEYS: contextvars.ContextVar[
    +_SCAN_ONCE_RESOLVED: contextvars.ContextVar[Optional[Dict[str, Path]]] = (
    +    contextvars.ContextVar("_SCAN_ONCE_RESOLVED", default=None)
    +)
    +_SCAN_ONCE_TABLE_COLS: contextvars.ContextVar[
    +    Optional[Dict[Tuple[int, str], Tuple[str, ...]]]
    +] = contextvars.ContextVar("_SCAN_ONCE_TABLE_COLS", default=None)
    @@ -5903,8 +6053,16 @@ def query(
    -                cur = conn.execute(f'SELECT * FROM "{t}"')
    -                col_names = [d[0] for d in cur.description]
    +                if len(state_by_id) <= _SQLITE_IN_CHUNK_SIZE:
    +                    id_list = tuple(state_by_id.keys())
    +                    placeholders = ", ".join("?" for _ in id_list)
    +                    cur = conn.execute(
    +                        f'SELECT * FROM "{t}" WHERE id6 IN ({placeholders})',
    +                        id_list,
    +                    )
    +                else:
    +                    cur = conn.execute(f'SELECT * FROM "{t}"')
    +                col_names = _table_columns(conn, t, cur)
    ```
    Test run (`python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_legacy.py tests/test_artifact_meta_loader_parity.py tests/test_artifact_meta_replay.py tests/test_metadata_single_owner.py tests/test_check_engine_warnings_perf.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    112 passed in 4.23s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/check_engine.py` for `_meta_records_with_fields` (pushdown filters, lexical deduplication under resolved roots while returning unresolved `abs_p`, `@repo/` segment checks, and companion staged overlay filtering) and `_is_record_excluded_dir` (lexical `relative_to` fast path), plus actual `python3 -m pytest tests/test_cutover_log_cli_creators_and_find.py tests/test_readers_check_engine.py tests/test_check_engine_warnings_perf.py` runner output proving zero `artifact_meta.read` calls inside `_meta_records_with_fields` and constant `O(1)` `Path.resolve()` counts across 5-record vs 50-record fixtures (including excluded dirs, ignored paths, and companion staged overlays).
  - Observed evidence:
    Diff excerpt (`git diff agent_workflows/check_engine.py` for `_is_record_excluded_dir` and `_meta_records_with_fields`):
    ```diff
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -1202,5 +1202,20 @@ def _is_record_excluded_dir(path: Path, *bases: Optional[Path]) -> bool:
    +    if ".." not in path.parts:
    +        for base in bases:
    +            if base is None:
    +                continue
    +            try:
    +                rel_parts = path.relative_to(base).parts[:-1]
    +                return any(
    +                    part in layout.RECORD_SCAN_EXCLUDED_DIRS for part in rel_parts
    +                )
    +            except ValueError:
    +                continue
    @@ -5973,8 +6004,35 @@ def _meta_records_with_fields(
         suffix: Optional[str] = None,
         parent_dirs: Optional[FrozenSet[str]] = None,
    +    status: Optional[str] = None,
    +    id6s: Optional[Collection[str]] = None,
    +    has_release_gate: bool = False,
    +    from_backlog_ids: Optional[Collection[str]] = None,
     ) -> List[Tuple[Path, Any]]:
    ```
    Resolves `records_root_res`, `scan_repo_res`, and `repo_root_res` once outside the row loop; builds `seen_paths` lexically under resolved roots while returning unresolved `abs_p`; checks `@repo/` and excluded/ignored segments lexically (honoring `DEFAULT_IGNORED_DIR_NAMES` for external records roots); applies `status`, `id6s`, `has_release_gate`, and `from_backlog_ids` consistently to companion staged overlays and suppresses overridden base records without per-row `Path.resolve()`.
    Test run (`python3 -m pytest tests/test_cutover_log_cli_creators_and_find.py tests/test_readers_check_engine.py tests/test_check_engine_warnings_perf.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    68 passed in 4.60s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/check_engine.py` for `release_gate_warnings`, `graduated_closable_warnings`, `_from_backlog_carrier_index`, `_from_backlog_carrier_records`, `_carrier_state_is_executed`, `find_from_backlog_plans`, and `find_from_backlog_specs`, plus actual `python3 -m pytest tests/test_check_engine_release_gate.py tests/test_graduated_closable_warning.py tests/test_from_backlog_cardinality.py tests/test_readers_check_engine.py tests/test_check_engine_warnings_perf.py` runner output proving zero N+1 `artifact_meta.read` calls, scoped `item_ids` parity, empty `item_ids` short-circuiting, `.spec.md` terminal evaluation without re-reads, malformed/sentinel `from_backlog` rejection, and legacy pre-cutover fallback parity.
  - Observed evidence:
    Diff summary (`agent_workflows/check_engine.py | 498 +++++++++++++++++++++++++++++++---------`): adds `_normalize_id6_filter`, `_from_backlog_carrier_records`, `_carrier_state_is_executed`; updates `_from_backlog_carrier_index(repo_root, *, backlog_ids=None)`, `find_from_backlog_plans`, and `find_from_backlog_specs` to push down `from_backlog_ids` while validating through `_meta_from_backlog`; updates `release_gate_warnings(repo_root, *, item_ids=None)` to query open release-gated backlog items first and then only linked `ipd` carriers; updates `graduated_closable_warnings(repo_root, *, item_ids=None)` to query `status="graduated"` backlog items via SQLite when `(records_root / "meta").is_dir()` (retaining `_backlog._iter_items` fallback when absent), evaluate `.spec.md` via `State.status == "implemented"` without re-reads, and compute `rel_carrier` lexically against `repo_root` / once-resolved `repo_root_res`.
    Test run (`python3 -m pytest tests/test_check_engine_release_gate.py tests/test_graduated_closable_warning.py tests/test_from_backlog_cardinality.py tests/test_readers_check_engine.py tests/test_check_engine_warnings_perf.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    127 passed in 7.53s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_run_with_scan_once` and `_normalize_warning_rel_path`, plus actual `python3 -m pytest tests/test_attention.py tests/test_readers_attention.py tests/test_graduated_closable_warning.py tests/test_check_engine_warnings_perf.py` runner output proving selector-scoped `aw attention` passes only matched candidate backlog `item_ids` into `release_gate_warnings` and `graduated_closable_warnings`, short-circuits when none match, produces identical warning text, and executes zero per-item `Path.resolve()` calls in the warning post-filters.
  - Observed evidence:
    Diff excerpt (`git diff --stat agent_workflows/attention.py`: `agent_workflows/attention.py | 146 +++++++++++-`):
    ```diff
    --- a/agent_workflows/attention.py
    +++ b/agent_workflows/attention.py
    @@ -3816,6 +3816,58 @@ def _canonical_rel_posix_for_path(
    +def _normalize_warning_rel_path(
    +    raw_path: str,
    +    repo_root: Path,
    +    repo_root_res: Optional[Path],
    +    records_root_res: Optional[Path] = None,
    +    *,
    +    records_root: Optional[Path] = None,
    +) -> str:
    @@ -5814,17 +5866,78 @@ def _run_with_scan_once(args, repo_root, check, ctx, type_filters) -> int:
    -                gate_warnings = _ce.release_gate_warnings(repo_root)
    +                if selectors_arg:
    +                    open_blocker_ids = frozenset(...)
    +                    if open_blocker_ids:
    +                        gate_warnings = _ce.release_gate_warnings(
    +                            repo_root, item_ids=open_blocker_ids
    +                        )
    +                else:
    +                    gate_warnings = _ce.release_gate_warnings(repo_root)
    ```
    Same candidate scoping (`graduated_ids`) and lazy once-resolved `_get_warning_selected_rel_paths()` + `_normalize_warning_rel_path` post-filter applied to `graduated_closable_warnings`.
    Test run (`python3 -m pytest tests/test_attention.py tests/test_readers_attention.py tests/test_graduated_closable_warning.py tests/test_check_engine_warnings_perf.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    120 passed in 8.80s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_check_engine_warnings_perf.py` output (asserting `< 50 ms` ceiling), actual warm-cache live-repository timing and call-count output for `release_gate_warnings` and `graduated_closable_warnings` on `metastore` (confirming combined scoped wall-clock time is single-digit milliseconds well under `< 50 ms`, zero `artifact_meta.read` calls, zero `LIMIT 0` queries, and `O(1)` `Path.resolve()` calls per root) plus unscoped repository-wide timing, and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
    1. Regression suite (`python3 -m pytest tests/test_check_engine_warnings_perf.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    14 passed in 3.37s
    ```
    2. Warm-cache live-repository timing and call counts (`.aw/state/index.db` rebuilt via `python3 -m agent_workflows index rebuild`, 3,733 valid artifacts, 0 invalid):
    ```text
    Live corpus: 3733 cached artifacts; all open gated=69; all graduated=33
    metastore open_ids (0): []; metastore grad_ids (2): ['59qiv-geg99', '57ket-jop16']
    SCOPED metastore: gw=0.007 ms (0 warnings), cw=5.456 ms (0 warnings), total=5.463 ms
      artifact_meta.read=0, LIMIT 0=0, Path.resolve=23, sql_stmts=8
    SCOPED (2 open + 2 grad): gw=2.702 ms (0 warnings), cw=4.366 ms (0 warnings), total=7.068 ms
      artifact_meta.read=0, LIMIT 0=0, Path.resolve=37, sql_stmts=13
    UNSCOPED repo-wide: gw=36.783 ms (0 warnings), cw=10.725 ms (0 warnings), total=47.508 ms
      artifact_meta.read=0, LIMIT 0=0, Path.resolve=37, sql_stmts=13
    ```
    3. Full repository test suite (`python3 -m agent_workflows suite`, running bare `python3 -m pytest`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        3.36s  tests/test_notify_cli.py::test_listen_lifecycle_and_answering
    3088 passed, 1 skipped, 11 warnings in 67.81s (0:01:07)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Open questions gate:** All open questions are resolved (`None`). Execution may begin once a human approves this plan via `aw ipd set approved 52cib-xid36 --by-human --message "<why>"` (or an approved runner dispatch).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/attention.py`, and `tests/test_check_engine_warnings_perf.py`. Do not expand scope casually; if the work genuinely requires editing a file outside this fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` for out-of-scope edits, `--scope-ack` for declared-but-unmodified paths). Stop and report only for a genuinely unsafe condition such as an unresolvable conflict with a concurrent edit or a missing prerequisite symbol.
3. **Validation honesty (HARD MUST):** When reporting that tests, call-count checks, SQL traces, or timing measurements passed, paste the actual runner output verbatim into each `V-*` `Observed evidence:` field; never claim success for a check you did not run.
4. **Path-scoped commits:** Commit only files changed for this plan through `aw commit 52cib-xid36 -- <paths>`. Never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Post-gate lifecycle transition:** After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, the plan must complete the post-gate finalize transition via `aw ipd finalize 52cib-xid36 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `.aw/records/plans/executed/`). When executing inside an automated runner lane (`aw oc run` / `aw agy run`), commit the updated plan and code changes and let the runner own the `aw ipd finalize` step; when executing directly in an interactive session, run `aw ipd finalize` yourself after all `E-*` and `V-*` items are complete.

---
id: 68guy-yox20
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/68guy-yox20.jsonl; use `aw show 68guy-yox20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add SQLite body metrics, batch history, and executed research citation projections to artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Build the SQLite metadata-cache foundation required to implement graduated backlog item `57ket-jop16` (Order 01 of Set `attdbperf`, after sibling performance plans `20xap-hop99` and `52cib-xid36` execute). Extend `.aw/state/index.db` in `agent_workflows/artifact_meta.py` with incrementally maintained projections for Markdown body metrics, executed research citations, and persistent review-staleness entries, plus batch history and query-filter APIs so downstream readers (`attention`, `plan_readiness`, `research_index`, `plans`, `plans_index`, and `cli`) perform artifact selection and enrichment in milliseconds without full-corpus disk walks or N+1 SQLite history queries.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Extend SQLite cache schema and incremental refresh projections

- [x] E-01 Extend `agent_workflows/artifact_meta.py::generate_schema`, `CACHE_TABLES_4_5A`, and `LOADER_VERSION` (bump `"log_v1"` to `"log_v2"`) to add the `body_metrics` (with `idx_body_metrics_id6`), `research_citations` (with `idx_research_citations_target`), and `review_staleness_cache` tables, add `idx_artifacts_path` on `artifacts(path)` (for indexed citation joins), and delete removed-file rows from `body_metrics` and `research_citations` inside `artifact_meta._load_sources`.
  - Depends on: none
  - Expected outcome: Opening an older `.aw/state/index.db` automatically detects the changed `schema_hash` and rebuilds with all 30 tables in `CACHE_TABLES_4_5A` and the new indexes (`idx_body_metrics_id6`, `idx_research_citations_target`, and `idx_artifacts_path`). Removing a tracked Markdown file deletes its rows from `files`, `body_metrics`, and `research_citations` in the same transaction.
  - Execution state: performed

- [x] E-02 Populate `body_metrics` and `research_citations` incrementally inside `agent_workflows/artifact_meta.py::_load_sources` whenever `role in ("artifact", "walkthrough")` is loaded or refreshed (inheriting `files` table `(size, mtime_ns)` invalidation with zero extra file opens, using lazy imports for `attention`, `research_index`, and `_res_contract` to avoid circular imports), and optimize `artifact_meta.check_freshness` to select `(path, size, mtime_ns)` first and fetch `content_digest` lazily at both the `records_root` and `extra_root_dirs` staleness check sites only when needed for racy-mtime or forced digest comparison.
  - Depends on: E-01
  - Expected outcome: Every loaded tracked Markdown file records `(path, id6, mtime_ns, size, oqs, rqs, exec_checked, exec_total, valid_checked, valid_total, has_research_body, detail_kind, detail_text)` in `body_metrics`, and every loaded plan, specification, or backlog Markdown file (including `@repo/`-prefixed paths) records its `research_contract.iter_id6_citations` targets in `research_citations(citer_path, citer_id6, target_id6)`. Modifying a Markdown file updates both tables on the next freshness check; untouched files incur zero re-reads, and `check_freshness` reduces its warm SQLite file-table read cost without breaking `extra_root_dirs` or changing any freshness detection invariant.
  - Execution state: performed

### Task group 2: Add batch read, citation, query-filter, and staleness-cache APIs

- [x] E-03 Extend `agent_workflows/artifact_meta.py::query` with additive indexed filters (`set_ids`, `disposition`, `dispositions`, and `status_not`) and add batch read functions `artifact_meta.last_history_batch`, `artifact_meta.body_metrics_batch`, and `artifact_meta.query_research_citations`.
  - Depends on: E-02
  - Expected outcome: `artifact_meta.query` supports multi-set, disposition, and excluded-status SQLite pushdowns (using parameterized `?` placeholders, chunking `set_ids` at 500 parameters with `st.id6` deduplication and `None`-safe `NULLS FIRST` ordering, and omitting the `status_not` predicate when empty) while keeping all existing defaults and filter contracts unchanged. `last_history_batch(id6s, *, project_context=None, states=None)` resolves post-cutover `(last_history_at, precision)` for any batch of IDs in one SQLite query on `events` and `artifacts` (returning `{}` on empty input, and falling back to `last_history` per ID when a test monkeypatches `artifact_meta.history` or `artifact_meta.read` so `tests/test_metadata_single_owner.py` stays green). `body_metrics_batch(*, paths=None, id6s=None, project_context=None)` returns cached body metrics in one indexed SQLite query (returning `{}` when both inputs are omitted or empty), and `query_research_citations(candidate_ids=None, *, project_context=None)` returns research `id6`s cited by valid executed plans, implemented specs, or done backlog items (handling both repo-relative and `@repo/` paths) via one indexed join on `research_citations` and `artifacts`.
  - Execution state: performed

- [x] E-04 Add `agent_workflows/artifact_meta.py::read_review_staleness_cache`, `write_review_staleness_cache`, and `clear_review_staleness_cache_rows` helpers over the `review_staleness_cache` table that operate only when `.aw/state/index.db` already exists and is writable.
  - Depends on: E-01
  - Expected outcome: Reading or writing persistent review-staleness cache rows short-circuits on empty input, chunks `IN (?, ...)` lookups at 500 parameters with parameterized `?` placeholders, reuses the active file-backed `scan_once()` connection when open (or opens with `_SQLITE_CONNECT_TIMEOUT` and `PRAGMA busy_timeout`), never creates `.aw/state/` or `.aw/state/index.db` on an uninitialized or read-only repository, fails open to empty results or no-op writes on `sqlite3.OperationalError` or read-only filesystems, and stores `(rel_posix, head_sha, plan_mtime_ns, plan_size, log_mtime_ns, log_size, reviewed_commit, reasons_json, question_ids_json)` for reuse across CLI invocations.
  - Execution state: performed

### Task group 3: Behavioral, invalidation, single-owner, and timing verification

- [x] E-05 Add behavioral and performance regression tests in `tests/test_artifact_meta_body_cache.py` covering automatic schema rebuild, `(mtime_ns, size)` invalidation of `body_metrics` and `research_citations` (including `extra_root_dirs`), post-transition visibility in `query_research_citations`, `last_history_batch` parity with `last_history` (including monkeypatched `history` and `read` fallback), `review_staleness_cache` read-only and chunked safety, new `query` filters (including empty `status_not` and >500-item `set_ids`), and live-corpus warm query timings; then run all affected `artifact_meta` and single-owner metadata suites.
  - Depends on: E-03, E-04
  - Expected outcome: `tests/test_artifact_meta_body_cache.py`, all existing `tests/test_artifact_meta*.py` suites, and `tests/test_metadata_single_owner.py` pass unchanged, and warm batch queries for `metastore` (`body_metrics_batch`, `last_history_batch`, `query_research_citations`) complete in low single-digit milliseconds.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single metadata reader (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py`): tests monkeypatch `artifact_meta.read`, `query`, `history`, `resolve`, and `read_at` to verify no CLI surface bypasses `artifact_meta`. Any batch helper (`last_history_batch`) must fall back to `last_history` when `artifact_meta.history` or `artifact_meta.read` is monkeypatched (`history is not _ORIGINAL_HISTORY or read is not _ORIGINAL_READ`), and metadata selection must continue flowing through `artifact_meta.query`.
- Cache schema tests (`tests/test_artifact_meta_cache.py::test_cache_schema_tables`): pins `sqlite_master` table names directly against `artifact_meta.CACHE_TABLES_4_5A`. Adding new cache tables requires updating both `generate_schema` and `CACHE_TABLES_4_5A`, and bumping `LOADER_VERSION` (included in `compute_schema_hash`) triggers an automatic rebuild on existing `.aw/state/index.db` files. Note that `artifact_meta` caches the default schema hash and template connection in `_DEFAULT_SCHEMA_HASH` and `_SCHEMA_TEMPLATE_CONN` (commit `95fd182fd`), so schema-rebuild tests should seed an older DB by updating `meta.schema_hash` on disk rather than mutating `LOADER_VERSION` in memory.
- Existing incremental file-load hook (`agent_workflows/artifact_meta.py::_load_sources`): for `role in ("artifact", "walkthrough")`, `_load_sources` already reads `pre_bytes` and decodes `text_s` whenever `(size, mtime_ns)` or content changes, and cleans up removed paths when `role == "removed"`. Projecting `body_metrics` and `research_citations` inside `_load_sources` reuses `files` invalidation with zero extra filesystem reads.
- Dynamic execution status for citations: a plan may move to `plans/executed/` or a spec may transition to `implemented` in `meta/<id6>.jsonl` without modifying the `.md` body. Storing `research_citations` for all plan, spec, and backlog `.md` files keyed by `citer_path` and joining `artifacts` at query time reflects status transitions immediately without re-reading `.md` files.
- Read-only / uninitialized repo safety (`agent_workflows/artifact_meta.py::ephemeral_if_uninitialized` and `force_in_memory_cache`): read paths must not stamp `.aw/state/` into uninitialized directories.
- Prerequisites (`20xap-hop99`, `52cib-xid36`): sibling plans `20xap-hop99` (backlog `52xar-yag22`, adding `types`, `statuses`, `match_legacy_raw_set`, `path_contains`, `include_invalid` to `artifact_meta.query`) and `52cib-xid36` (backlog `59qiv-geg99`, adding `_SCAN_ONCE_RESOLVED`, `_SCAN_ONCE_TABLE_COLS`, PK-chunked `include_fields=True`, and `id6s`/`has_release_gate`/`from_backlog_ids`) run before `68guy-yox20` via `Item-Dependencies: executed:20xap-hop99, executed:52cib-xid36`.
- Behavioral tests only: tests must verify observable SQLite rows, return values, invalidation behavior, and timings without inspecting source code via `ast`, `inspect`, regex, or line counting.

## Findings

Baseline measurements collected in this workspace (`.aw/state/index.db` warm, 3,728 rows in `artifacts`, 9,093 rows in `files` across 3,696 `artifact`, 3,728 `log`, 1,637 `review`, and 32 `walkthrough` files):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| 200 calls to `artifact_meta.last_history` (extrapolated to 3,728 items) | 46.49 ms (866.55 ms across 3,728 items) | `attention.scan` calls `artifact_meta.history` inside `_last_history_at_for_state` and calls `artifact_meta.last_history` (which calls `history` again) inside `_with_post_cutover_history`, producing ~7,400 N+1 SQLite queries. |
| `artifact_meta.check_freshness` SQLite load (`SELECT path, size, mtime_ns, content_digest FROM files` vs without `content_digest`) | 17.70 ms vs 11.83 ms | Loading 9,093 64-byte SHA-256 digests eagerly on every warm invocation wastes ~6 ms when unchanged files hit the `(size, mtime_ns)` fast path and never read `content_digest`. |
| `research_index.cited_by_executed_ids` (called from `attention._reclassify_stale_research`) | ~540 ms (`57ket-jop16` baseline; full `_reclassify_stale_research` measured at 1,059.05 ms) | Walks all executed plans, implemented specs, and done backlog Markdown files on disk because `.aw/state/index.db` does not index reverse research citations. |
| `plan_readiness.review_staleness_index` cold for 3 reviewed/approved plans | 458.78 ms (vs 4.22 ms in-memory warm) | `_STALENESS_CACHE` is in-memory only; every new CLI process starts cold and spawns `git log --grep=^plan-review:`. |
| `artifacts` rows with missing `short_description` in this repository | 0 of 3,728 | Every current record carries `short_description`, while legacy fixtures without `short_description` still rely on `_extract_detail` fallback (`detail_kind`, `detail_text`). |

## Proposed changes (ordered, validatable)

### Cache table relationships

```mermaid
erDiagram
    FILES ||--o| BODY_METRICS : "invalidates via path, size, mtime_ns"
    FILES ||--o{ RESEARCH_CITATIONS : "invalidates via citer_path"
    ARTIFACTS ||--o{ RESEARCH_CITATIONS : "joins executed status on path"
    ARTIFACTS ||--o{ EVENTS : "supplies post-cutover last_history via id6"
    ARTIFACTS ||--o| REVIEW_STALENESS_CACHE : "caches staleness by rel_posix"
```

### Incremental projection and batch-read flow

```mermaid
flowchart TD
    A["check_freshness inspects known (path, size, mtime_ns)"] --> B{"Any file added, edited, or removed?"}
    B -->|"No"| C["Skip _load_sources and serve warm SQLite queries"]
    B -->|"Yes"| D["Run _load_sources on changed files only"]
    D --> E{"File role"}
    E -->|"removed"| F["Delete rows from files, body_metrics, and research_citations"]
    E -->|"artifact or walkthrough"| G["Compute OQs, Exec/Valid progress, has_research_body, fallback detail, and research citations from already-read text"]
    G --> H["Upsert body_metrics and replace research_citations for path"]
    C --> I["Serve query, last_history_batch, body_metrics_batch, query_research_citations, and staleness cache"]
    F --> I
    H --> I
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py` schema and cleanup (E-01):**
   - Bump `LOADER_VERSION` from `"log_v1"` to `"log_v2"` so `compute_schema_hash` triggers an automatic rebuild of existing `.aw/state/index.db` files.
   - Add three cache tables to `CACHE_TABLES_4_5A` and `generate_schema`, plus `idx_artifacts_path` on `artifacts(path)`:
     - `body_metrics`:
       ```sql
       CREATE TABLE IF NOT EXISTS body_metrics (
           path TEXT PRIMARY KEY,
           id6 TEXT,
           mtime_ns INTEGER,
           size INTEGER,
           oqs INTEGER NOT NULL DEFAULT 0,
           rqs INTEGER NOT NULL DEFAULT 0,
           exec_checked INTEGER,
           exec_total INTEGER,
           valid_checked INTEGER,
           valid_total INTEGER,
           has_research_body INTEGER NOT NULL DEFAULT 0,
           detail_kind TEXT,
           detail_text TEXT
       );
       CREATE INDEX IF NOT EXISTS idx_body_metrics_id6 ON body_metrics(id6);
       ```
     - `research_citations`:
       ```sql
       CREATE TABLE IF NOT EXISTS research_citations (
           citer_path TEXT NOT NULL,
           citer_id6 TEXT,
           target_id6 TEXT NOT NULL,
           PRIMARY KEY (citer_path, target_id6)
       );
       CREATE INDEX IF NOT EXISTS idx_research_citations_target ON research_citations(target_id6);
       ```
     - `artifacts` path index (so `JOIN artifacts a ON a.path = rc.citer_path` in `query_research_citations` is indexed rather than scanning all rows of `artifacts`):
       ```sql
       CREATE INDEX IF NOT EXISTS idx_artifacts_path ON artifacts(path);
       ```
     - `review_staleness_cache`:
       ```sql
       CREATE TABLE IF NOT EXISTS review_staleness_cache (
           rel_posix TEXT PRIMARY KEY,
           head_sha TEXT NOT NULL,
           plan_mtime_ns INTEGER NOT NULL,
           plan_size INTEGER NOT NULL,
           log_mtime_ns INTEGER NOT NULL,
           log_size INTEGER NOT NULL,
           reviewed_commit TEXT,
           reasons_json TEXT NOT NULL,
           question_ids_json TEXT NOT NULL
       );
       ```
   - In `_load_sources`, when `role == "removed" or not abs_p.exists()`, delete rows for `path_str` from `body_metrics` (`WHERE path = ?`) and `research_citations` (`WHERE citer_path = ?`) alongside `DELETE FROM files WHERE path = ?`.

2. **`agent_workflows/artifact_meta.py` incremental projection and `check_freshness` trim (E-02):**
   - Add a helper `_project_artifact_body(conn, path_str, file_id6, st, text_s)` called inside `_load_sources` for `role in ("artifact", "walkthrough")`. Import `attention` and `research_index` lazily (via `_lazy_module` or local import inside `_project_artifact_body`) and use the existing lazy `_res_contract` module; never add top-level imports of `attention` or `research_index` to `artifact_meta.py` (which would introduce circular imports and hurt CLI startup):
     - Compute `(oqs, rqs)` via `attention.count_question_stats(text_s)`.
     - Compute `(exec_prog, valid_prog)` via `attention._extract_checklist_progress(text_s)` only when `path_str.startswith("plans/")` or `"/plans/" in path_str` (otherwise `(None, None)`).
     - Compute `has_research_body` via `research_index.has_research_body(text_s)` only when `path_str.startswith("research/")` or `"/research/" in path_str` (otherwise `False`).
     - Compute `(detail_kind, detail_text)` via `attention._extract_detail(text_s)` (for fallback when `short_description` is empty).
     - Upsert the row into `body_metrics`.
     - Delete prior `research_citations` rows for `citer_path = path_str`. When `path_str` is a plan, spec, or backlog Markdown file (check repo-relative prefixes `plans/`, `specs/`, `backlog/` and `@repo/`-prefixed forms `/plans/`, `/specs/`, `/backlog/`, excluding `research/` and `/research/`), extract distinct `target_id6` tokens using `_res_contract.iter_id6_citations(text_s)` (which already includes a cheap `"RSCH-"` / filename precheck) and insert `(path_str, file_id6, target_id6)` rows into `research_citations`.
   - In `check_freshness`, replace the eager `SELECT path, size, mtime_ns, content_digest FROM files` with `SELECT path, size, mtime_ns FROM files` (storing 2-tuples `(size, mtime_ns)` in `known_files`). Update BOTH `_is_source_stale` call sites (the main `records_root` loop and the `extra_root_dirs` loop) so `content_digest` is fetched on demand (`SELECT content_digest FROM files WHERE path = ?`, or batch-fetched for the small non-fast-path candidate list) only when `known is not None` and digest comparison is actually needed (same `(size, mtime_ns)` inside `_RACY_MTIME_WINDOW_NS`, or `force=True` with matching size). Never pass a 2-tuple into a 3-tuple unpack in `_is_source_stale`.

3. **`agent_workflows/artifact_meta.py` query filters and batch read APIs (E-03):**
   - Extend `query(*, project_context=None, include_fields=False, **filters)` with additive, backward-compatible filters (binding all filter values via parameterized `?` placeholders):
     - `set_ids`: collection of `set_id` strings -> deduplicate, short-circuit to empty `QueryResult([], incomplete)` if empty, else `a.set_id IN (?, ...)` (chunked at 500 parameters; when merging >1 chunk, deduplicate by `st.id6` and sort with a `None`-safe `NULLS FIRST` key `(st.set_id is not None, st.set_id or "", st.order_nn is not None, st.order_nn if st.order_nn is not None else 0, st.id6 or "")` to match SQLite `ORDER BY`).
     - `disposition`: single string -> `a.disposition = ?`.
     - `dispositions`: collection of disposition strings -> `a.disposition IN (?, ...)` (short-circuit to empty `QueryResult([], incomplete)` if empty).
     - `status_not`: collection of status strings -> when empty, omit the `WHERE` predicate (excludes nothing, avoiding invalid SQL `NOT IN ()`); when non-empty, apply `(a.status IS NULL OR a.status NOT IN (?, ...))`.
   - Add `BodyMetrics(NamedTuple)` (proposed new symbol) with fields `(path, id6, mtime_ns, size, oqs, rqs, exec_progress, valid_progress, has_research_body, detail_kind, detail_text)`.
   - Add `last_history_batch(id6s: Collection[str], *, project_context: Any = None, states: Optional[Mapping[str, State]] = None) -> Dict[str, Tuple[Optional[str], Optional[str]]]` (proposed new symbol):
     - Return `{}` immediately when `id6s` is empty.
     - Capture `_ORIGINAL_HISTORY = history` and `_ORIGINAL_READ = read` at module level. If `history is not _ORIGINAL_HISTORY or read is not _ORIGINAL_READ` (monkeypatched by single-owner tests), delegate to `last_history(id6, project_context=project_context, state=...)` for each valid `id6`.
     - Otherwise, open/reuse the cache connection via `_open_for_read` + `_maybe_check_freshness`, query `events` in chunks of 500 IDs (parameterized `?`) for the newest post-cutover event (`append != 0 AND op NOT IN ('legacy', 'checkpoint')`) ordered by `(id6, seq DESC)`, verify `_RFC3339_RE.match(at_val)`, and fall back to `(state.last_history_day, "day")` (reading `last_history_day` from `states` or `artifacts` when `states` is not provided, and returning `(None, None)` for unknown/absent IDs without raising).
   - Add `body_metrics_batch(*, paths: Optional[Collection[str]] = None, id6s: Optional[Collection[str]] = None, project_context: Any = None) -> Dict[str, BodyMetrics]` (proposed new symbol):
     - Query `body_metrics` in 500-parameter chunks (parameterized `?`) by `path IN (?, ...)` (keyed by stored `path`) or by `id6 IN (?, ...)` (using `idx_body_metrics_id6`, keyed by `id6`), returning `{}` immediately when both inputs are `None` or the supplied collection is empty.
   - Add `query_research_citations(candidate_ids: Optional[Collection[str]] = None, *, project_context: Any = None) -> Set[str]` (proposed new symbol):
     - If `candidate_ids is not None` and empty, return `set()` immediately.
     - Query `research_citations rc JOIN artifacts a ON a.path = rc.citer_path` (indexed by `idx_artifacts_path` and `idx_research_citations_target`) where `a.valid = 1` and `((a.type = 'ipd' AND (a.disposition = 'executed' OR a.path LIKE 'plans/executed/%' OR a.path LIKE '%/plans/executed/%')) OR (a.type = 'spec' AND a.status = 'implemented') OR (a.type = 'backlog' AND (a.status = 'done' OR a.path LIKE 'backlog/done/%' OR a.path LIKE '%/backlog/done/%')))`, adding `AND rc.target_id6 IN (?, ...)` (chunked at 500, parameterized `?`) when `candidate_ids is not None`.

4. **`agent_workflows/artifact_meta.py` persistent review-staleness cache helpers (E-04):**
   - Add `read_review_staleness_cache(rel_paths: Sequence[str], *, project_context: Any = None) -> Dict[str, Dict[str, Any]]`, `write_review_staleness_cache(entries: Sequence[Dict[str, Any]], *, project_context: Any = None) -> None`, and `clear_review_staleness_cache_rows(*, project_context: Any = None) -> None` (proposed new symbols).
   - Short-circuit immediately (returning `{}` or `None` without opening SQLite) when `rel_paths` or `entries` is empty. Chunk `WHERE rel_posix IN (?, ...)` reads at 500 parameters and bind all read/write values via parameterized `?` placeholders.
   - Gate every helper on `(state_root / "index.db").is_file()` and `not _FORCE_IN_MEMORY.get()` so uninitialized or read-only repositories never create `.aw/state/` or fail. When an active file-backed `scan_once()` connection for the same database is already open, reuse it for reads (and open connections with `_SQLITE_CONNECT_TIMEOUT` and `PRAGMA busy_timeout`) to prevent lock contention. On `sqlite3.OperationalError` (for example, read-only database or locked cache), return `{}` on reads and silently no-op on writes.

5. **`tests/test_artifact_meta_body_cache.py` (proposed new test file, E-05):**
   - Verify `CACHE_TABLES_4_5A` and automatic schema rebuild when opening a pre-`log_v2` database (seeded by overwriting `meta.schema_hash` on disk so `_DEFAULT_SCHEMA_HASH` / `_SCHEMA_TEMPLATE_CONN` caches are exercised realistically).
   - Verify `body_metrics` extracts `oqs`, `rqs`, `exec_progress`, `valid_progress`, `has_research_body`, and fallback `detail_kind`/`detail_text`, updates on Markdown edit (`(mtime_ns, size)` change), and removes rows on file deletion; also verify `check_freshness` detects stale files in both `records_root` and `extra_root_dirs` with lazy `content_digest` loading.
   - Verify `research_citations` and `query_research_citations` detect `RSCH-<id6>` and filename citations from executed plans, implemented specs, and done backlog items (including `@repo/` paths), ignore pending/draft citers, and reflect a spec transitioning to `implemented` or a backlog item transitioning to `done` without re-editing the `.md` body.
   - Verify `last_history_batch` returns identical `(value, precision)` tuples to `last_history` across post-cutover events, checkpoint-only records, empty/unknown IDs, and monkeypatched `artifact_meta.history` or `artifact_meta.read`.
   - Verify `read_review_staleness_cache` / `write_review_staleness_cache` / `clear_review_staleness_cache_rows` persist across connections, handle empty inputs and >500-path chunks, never create `.aw/state/` when absent, and fail open on read-only databases.
   - Verify additive `query` filters (`set_ids` including >500-item chunked merges with `NULL` `set_id`/`order_nn`, `disposition`, `dispositions`, and `status_not` including empty `status_not=[]`) and measure warm batch timings on this repository (warming `.aw/state/index.db` once via `aw index rebuild` first if absent in a fresh worktree).

## Deferred / out of scope (with reason)

- Wiring `plan_readiness.review_staleness_index` and `research_index.scoped_pipeline_state` / `cited_by_executed_ids` to consume the new SQLite helpers.
  - Carrier: 79gec-naq67
- Refactoring `attention.py` to select and filter in SQLite with lazy body enrichment and scoped side passes.
  - Carrier: 32ren-yuh36
- Refactoring `plans.py`, `plans_index.py`, `research_index.run_find`, and `cli.py` (`aw find`, `aw ipd board`) onto DB-first SQLite queries and running whole-Set `< 50 ms` validation.
  - Carrier: 61suh-hid15
- Changing `check_freshness` to skip per-file `stat()` checks for in-place edits of unchanged directories: POSIX does not update parent directory `mtime_ns` on in-place file writes, so skipping `stat()` would violate the freshness contract pinned by `tests/test_artifact_meta_cache.py`.
  - Carrier-Declined: `spec 45xew-rij49` 4.5 requires detecting in-place edits of tracked files without a manual rebuild.

## Scope check

- Over-scope: Modifying `attention.py`, `plan_readiness.py`, `research_index.py`, `plans.py`, `plans_index.py`, `cli.py`, or existing test files (all existing tests must pass unchanged).
- Under-scope: Adding `body_metrics` without cleaning up deleted paths in `_load_sources`, omitting `LOADER_VERSION` bump (which would fail to rebuild existing `index.db` files), or omitting the monkeypatch fallback in `last_history_batch` (which would break `tests/test_metadata_single_owner.py`). All of these are covered in E-01 through E-05.

## Required tests / validation

Run the new regression test suite plus all existing `artifact_meta` and single-owner metadata test suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_artifact_meta_body_cache.py`
2. `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_legacy.py tests/test_artifact_meta_loader_parity.py tests/test_artifact_meta_replay.py tests/test_metadata_single_owner.py`
3. Capture warm batch query timings on this repository (`body_metrics_batch`, `last_history_batch`, `query_research_citations`, and `check_freshness`; if `.aw/state/index.db` does not exist yet in a fresh worktree, run `aw index rebuild` once first to warm it) and paste actual output into `V-05`.
4. Run bare `python3 -m pytest` before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan extends internal `.aw/state/index.db` cache projections and read helpers in `agent_workflows/artifact_meta.py` without changing CLI flags, on-disk tracked record formats, or exit codes. Update docstrings in `agent_workflows/artifact_meta.py` to document the new tables and batch helpers.

## Open questions

None. Schema versioning (`LOADER_VERSION` in `compute_schema_hash`), `CACHE_TABLES_4_5A` test alignment, single-owner monkeypatch safety, and read-only cache gating are all established by existing repository tests and `spec 45xew-rij49`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` showing `LOADER_VERSION = "log_v2"`, `CACHE_TABLES_4_5A`, the `body_metrics` (with `idx_body_metrics_id6`), `research_citations` (with `idx_research_citations_target`), `idx_artifacts_path`, and `review_staleness_cache` definitions, and removed-path cleanup in `_load_sources`, plus actual `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py` output passing.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/artifact_meta.py`:
    ```diff
    -LOADER_VERSION = "log_v1"
    +LOADER_VERSION = "log_v2"
    +# The cache table set (4.5a core + 68guy-yox20 body/citation/staleness projections): 30 tables
     CACHE_TABLES_4_5A: Tuple[str, ...] = (
         ...
    +    "body_metrics",
         ...
    +    "research_citations",
         ...
    +    "review_staleness_cache",
         ...
     )
    +CREATE TABLE IF NOT EXISTS body_metrics (path TEXT PRIMARY KEY, id6 TEXT, mtime_ns INTEGER, size INTEGER, oqs INTEGER NOT NULL DEFAULT 0, rqs INTEGER NOT NULL DEFAULT 0, exec_checked INTEGER, exec_total INTEGER, valid_checked INTEGER, valid_total INTEGER, has_research_body INTEGER NOT NULL DEFAULT 0, detail_kind TEXT, detail_text TEXT);
    +CREATE TABLE IF NOT EXISTS research_citations (citer_path TEXT NOT NULL, citer_id6 TEXT, target_id6 TEXT NOT NULL, PRIMARY KEY (citer_path, target_id6));
    +CREATE TABLE IF NOT EXISTS review_staleness_cache (rel_posix TEXT PRIMARY KEY, head_sha TEXT NOT NULL, plan_mtime_ns INTEGER NOT NULL, plan_size INTEGER NOT NULL, log_mtime_ns INTEGER NOT NULL, log_size INTEGER NOT NULL, reviewed_commit TEXT, reasons_json TEXT NOT NULL, question_ids_json TEXT NOT NULL);
    +"CREATE INDEX IF NOT EXISTS idx_artifacts_path ON artifacts(path);"
    +"CREATE INDEX IF NOT EXISTS idx_body_metrics_id6 ON body_metrics(id6);"
    +"CREATE INDEX IF NOT EXISTS idx_research_citations_target ON research_citations(target_id6);"
    # Inside _load_sources removed-path cleanup:
     conn.execute("DELETE FROM files WHERE path = ?", (path_str,))
    +conn.execute("DELETE FROM body_metrics WHERE path = ?", (path_str,))
    +conn.execute("DELETE FROM research_citations WHERE citer_path = ?", (path_str,))
    ```
    Actual `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py` output:
    ```text
    ...........................                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    27 passed in 3.08s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` for `_project_artifact_body` (with lazy imports), `_load_sources`, and `check_freshness` (both `records_root` and `extra_root_dirs` sites), plus actual `python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_cache.py` output proving `(mtime_ns, size)` invalidation updates `body_metrics` and `research_citations` on Markdown edits, leaves unchanged files unread, and preserves `extra_root_dirs` staleness detection.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/artifact_meta.py`:
    ```diff
    +    _attention_mod = _lazy_module("agent_workflows.attention")
    +    _res_index = _lazy_module("agent_workflows.research_index")
    +def _project_artifact_body(conn, path_str, file_id6, st, text_s) -> None:
    +    # computes oqs/rqs via _attention_mod.count_question_stats,
    +    # exec/valid progress for plans via _attention_mod._extract_checklist_progress,
    +    # has_research_body for research via _res_index.has_research_body,
    +    # detail_kind/detail_text via _attention_mod._extract_detail,
    +    # upserts body_metrics and replaces research_citations via _res_contract.iter_id6_citations
    # Inside _load_sources (role in ("artifact", "walkthrough")):
    +    _project_artifact_body(conn, path_str, file_id6, st, text_s)
    # Inside _is_source_stale and check_freshness (records_root, extra_root_dirs, and refresh-lock recheck):
    -    known_files: Dict[str, Tuple[int, int, str]] = {row[0]: (row[1], row[2], row[3]) for row in conn.execute("SELECT path, size, mtime_ns, content_digest FROM files").fetchall()}
    +    known_files: Dict[str, Tuple[int, int]] = {row[0]: (row[1], row[2]) for row in conn.execute("SELECT path, size, mtime_ns FROM files").fetchall()}
    +    # _is_source_stale fetches SELECT content_digest FROM files WHERE path = ? lazily only inside _RACY_MTIME_WINDOW_NS when (size, mtime_ns) match;
    +    # both records_root and extra_root_dirs pass conn=conn, stored_rel_path=rel_f.
    ```
    Lazy import verification (`python3 -c 'import sys, agent_workflows.artifact_meta; ...'`): `lazy import check: PASS`.
    Actual `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py` output:
    ```text
    ...........................                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    27 passed in 3.08s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` for `query` (`set_ids`, `disposition`, `dispositions`, `status_not`), `last_history_batch`, `body_metrics_batch`, and `query_research_citations`, plus actual `python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_metadata_single_owner.py` output proving exact parity with `last_history`, monkeypatch safety (`history` and `read`), empty/chunked edge cases, and post-transition citation visibility.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/artifact_meta.py`:
    ```diff
    +_ORIGINAL_READ = read
    +_ORIGINAL_HISTORY = history
    +def last_history_batch(id6s: Collection[str], *, project_context: Any = None, states: Optional[Mapping[str, State]] = None) -> Dict[str, Tuple[Optional[str], Optional[str]]]: ...
    # Inside query():
    +    status_not -> omitted when empty; chunked (a.status IS NULL OR a.status NOT IN (?, ...))
    +    disposition -> a.disposition = ?
    +    dispositions -> empty short-circuit or a.disposition IN (?, ...)
    +    set_ids -> empty short-circuit, chunked at 500 (250 when match_legacy_raw_set=True), dedup by st.id6, NULLS FIRST sort
    +class BodyMetrics(NamedTuple): (path, id6, mtime_ns, size, oqs, rqs, exec_progress, valid_progress, has_research_body, detail_kind, detail_text)
    +def body_metrics_batch(*, paths=None, id6s=None, project_context=None) -> Dict[str, BodyMetrics]: ...
    +def query_research_citations(candidate_ids=None, *, project_context=None) -> Set[str]: ...
    ```
    Live parity checks:
    `last_history_batch parity on 326 metastore rows: mismatches=0`
    `parity query_research_citations vs disk cited_by_executed_ids: equal=True, only_db=[], only_disk=[]`
    Actual `python3 -m pytest tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_metadata_single_owner.py` output:
    ```text
    .......................................                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    39 passed in 2.38s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` for `read_review_staleness_cache`, `write_review_staleness_cache`, and `clear_review_staleness_cache_rows`, plus actual `python3 -m pytest tests/test_artifact_meta_body_cache.py` output proving persistence across connections, empty-input/chunked safety, zero `.aw/state/` creation on uninitialized repositories, and fail-open behavior on read-only databases.
  - Observed evidence:
    Diff excerpts from `git diff agent_workflows/artifact_meta.py`:
    ```diff
    +def _open_existing_staleness_db(project_context: Any) -> Tuple[Optional[sqlite3.Connection], bool]: ...
    +def read_review_staleness_cache(rel_paths: Sequence[str], *, project_context: Any = None) -> Dict[str, Dict[str, Any]]: ...
    +def write_review_staleness_cache(entries: Sequence[Mapping[str, Any]], *, project_context: Any = None) -> None: ...
    +def clear_review_staleness_cache_rows(*, project_context: Any = None) -> None: ...
    ```
    Actual `python3 -m pytest tests/test_artifact_meta_body_cache.py` output:
    ```text
    ...........                                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 1.89s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_artifact_meta_body_cache.py` output, actual live-repository warm timing output for `body_metrics_batch`, `last_history_batch`, `query_research_citations`, and `check_freshness` (warming `.aw/state/index.db` once via `aw index rebuild` first if absent in a fresh worktree), and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
    1. `aw index rebuild`:
       ```text
       ✓ CONFORMS  rebuilt .aw/state/index.db: 3701 artifacts, 32 walkthroughs, 1646 review files, 21888 events; valid: 3733, invalid: 0
       ```
    2. `python3 -m pytest tests/test_artifact_meta_body_cache.py`:
       ```text
       ...........                                                              [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       11 passed in 1.89s
       ```
    3. `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_legacy.py tests/test_artifact_meta_loader_parity.py tests/test_artifact_meta_replay.py tests/test_metadata_single_owner.py`:
       ```text
       ........................................................................ [ 72%]
       ..........................                                               [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       98 passed in 3.41s
       ```
    4. Live-repository warm batch timings (`.aw/state/index.db` warm, 3,733 artifacts, 326 `metastore` rows):
       ```text
       # Uncontended standalone run:
       metastore rows: 326 (paths=326, body_metrics_hits=326)
       all artifacts: 3733
       check_freshness warm (best of 5): 56.77 ms (all: [60.12, 59.76, 58.81, 57.38, 56.77])
       body_metrics_batch(metastore, 326 paths): 1.38 ms
       last_history_batch(metastore, 326 ids): 1.63 ms
       last_history_batch(all, 3733 ids): 19.58 ms
       query_research_citations(unfiltered, 228 hits): 2.41 ms
       parity query_research_citations vs disk cited_by_executed_ids: equal=True, only_db=[], only_disk=[]
       # Post-format verification run (concurrent with aw suite):
       metastore rows=326 body_metrics_hits=326 all_artifacts=3733
       body_metrics_batch(metastore, 326 paths): 1.55 ms
       last_history_batch(metastore, 326 ids): 2.18 ms
       last_history_batch(all, 3733 ids): 25.23 ms
       query_research_citations(unfiltered, 228 hits): 3.48 ms
       check_freshness warm (best of 5): 73.38 ms
       ```
    5. `mypy agent_workflows/artifact_meta.py`: `Success: no issues found in 1 source file`.
    6. Full validation suite (`aw suite`, core tier pytest):
       ```text
       3099 passed, 1 skipped, 11 warnings in 52.24s
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:20xap-hop99` and `executed:52cib-xid36` so `artifact_meta.py` changes land cleanly on top of sibling `query` and `scan_once()` optimizations.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/artifact_meta.py` and `tests/test_artifact_meta_body_cache.py`. Reconcile any necessary out-of-fence edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize; stop only for a genuinely unsafe condition (such as missing prerequisite symbols or an unresolvable concurrent edit conflict).
3. **Validation honesty (HARD MUST):** Paste actual test and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit 68guy-yox20 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, the lifecycle transition depends on execution mode: inside an automated runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize`; in a direct/interactive execution session, the executor runs `aw ipd finalize 68guy-yox20 --actor <agent/model> --message "<summary>" --apply`. Never hand-roll a `git mv` to `.aw/records/plans/executed/`.

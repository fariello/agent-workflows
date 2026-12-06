---
id: 32ren-yuh36
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/32ren-yuh36.jsonl; use `aw show 32ren-yuh36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Push aw attention selection and filtering into SQLite with lazy body enrichment and scoped side passes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Refactor `agent_workflows/attention.py` to satisfy the core `< 50 ms` selection, filtering, lazy body-enrichment, and side-pass scoping requirements of backlog item `57ket-jop16` (Order 03 of Set `attdbperf`, building on `79gec-naq67`). Select and filter artifacts against `.aw/state/index.db` through `artifact_meta.query` before opening Markdown files on disk, enrich body-derived columns (open questions (`OQs`), resolved questions (`RQs`), execution (`Exec`) and validation (`Valid`) checklist progress, and fallback detail text) from cached `body_metrics` or lazily for visible rows only, and scope review-staleness and research-reclassification passes strictly to matched candidates while keeping full-repository `aw attention --check` validation completely intact.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: DB-first item construction and lazy/cached body enrichment

- [x] E-01 Add DB-first item construction (`_item_from_state`, `_scan_db_first`) in `agent_workflows/attention.py` backed by `artifact_meta.query(..., include_fields=True)` and `artifact_meta.last_history_batch`, synthesizing degraded `Item` records and `Drift` for matched status-parse failures and `incomplete` / `valid == 0` rows without opening unrelated Markdown files.
  - Depends on: none
  - Expected outcome: On any metadata-v2 repository (`(records_root / "meta").is_dir()`), `_scan_db_first` constructs `Item` objects directly from SQLite `State` rows for the requested types, selectors, or statuses with zero `iter_scan_files` disk walks, zero per-item `Path.resolve()` calls (using once-computed lexical Portable Operating System Interface (`POSIX`) path mapping), and one batched `last_history_batch` call on post-cutover repositories instead of per-item N+1 `artifact_meta.history` calls (running before `_item_from_state` so `specs_mod.validate_spec_state(..., has_history=bool(lha))` receives the exact history presence flag, and preserving pre-cutover `last_history_precision=None` parity when `metadata_schema < 2`). Selector pushdown unions `resolved_selectors.matched_ids` with prefix-stripped `path_contains` queries (skipping pushdown for standing vocabulary words or records-prefix substrings such as `.aw` and verifying `st.type` in Python for monkeypatched `artifact_meta.query`) so zero path-substring matches are dropped. Both `valid == 1` rows that fail per-tree status validation (`FATAL_STATUS_PARSE_RULES`) and `valid == 0` / `qres.incomplete` rows (mapped to tracked Markdown paths via `body_metrics_batch(id6s=...)` without a full disk walk, or to `meta/<id6>.jsonl` when log-only) synthesize exact degraded `Item(native_status="-", attention_class=BLOCKED)` records and `attention.missing-status` / `attention.unknown-status` `Drift` findings.
  - Execution state: performed

- [x] E-02 Add lazy and cached body-metric enrichment (`_enrich_body_metrics`) in `agent_workflows/attention.py` that skips eager Markdown reads for non-matched and hidden (`done`/`parked` when `--all` is absent) rows and fills `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback `detail_kind`/`detail_text` from `artifact_meta.body_metrics_batch` (falling back to lazy single-file reads via `artifact_meta.source_path` only for individual cache misses or legacy fixtures).
  - Depends on: E-01
  - Expected outcome: Non-matched artifacts and hidden `done`/`parked` artifacts are never opened or parsed during interactive `aw attention` queries when `--all` is absent and no body-dependent filter or machine output is requested. When rendering visible rows, filtering by `--open-questions`, ordering by `-o oqs` or `-o rqs`, or emitting `--format json` / `--agent`, `_enrich_body_metrics` looks up `state.path` keys via one `artifact_meta.body_metrics_batch` call (opening zero Markdown files on a warm cache, or only the missing visible files via `artifact_meta.source_path` on a cache miss) and populates exact `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback `detail_kind`/`detail_text` (preserving `short_description` precedence while populating `_extract_detail` fallback whenever `short_description` was absent).
  - Execution state: performed

### Task group 2: SQLite-first interactive pipeline and intact full-repository --check audit

- [x] E-03 Refactor `agent_workflows/attention.py::_run_with_scan_once` and `_reclassify_stale_research` so interactive queries (`not check` on metadata-v2 repositories) run SQLite selector and filter pushdown before any Markdown reads, run `_reclassify_stale_research` (delegating to `research_index.scoped_pipeline_state` and indexed `cited_by_executed_ids`) strictly on matched candidate `todo`/statusless research items before status/class filtering and visibility partitioning, and invoke `plan_readiness.review_staleness_index` strictly on matched candidate `reviewed`/`approved`/`auto-approved` plans.
  - Depends on: E-02
  - Expected outcome: Running `aw att metastore` resolves the selector once via `selectors.resolve_tokens_across_types` (from `20xap-hop99`), queries matched rows (both `matched_ids` and slug-substring `path_contains`) from SQLite via `_scan_db_first`, passes `resolved=resolved_selectors` to `selector_match_facts` and `filter_items_by_selectors` (computing cross-tree `fact_items`/`fact_drift` when both `--types` and non-vocabulary selectors are supplied, plus a case-insensitive pre-refusal guard for unmatched non-vocabulary tokens), runs `_reclassify_stale_research` before `--status`/`--status-not` filters (and before selector filtering when a selector token is an attention class, skipping completely when matched items contain no `todo` or statusless research docs and passing resolved candidate `set_id`s or `set_ids=None` on unresolved filenames), passes only matched `reviewed`/`approved`/`auto-approved` plans to `review_staleness_index` (skipping both enrichment and staleness in list modes `--id6-only`/`--paths`/`--filenames` when unneeded), enriches body metrics only for visible rows (or all surviving rows when body-dependent filters or JSON/agent output require them), preserves `52cib-xid36`'s scoped advisory warning blocks, and keeps exact unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree explanation, colored `Deps` `id_map` rendering, visibility footer counts, and ordering semantics.
  - Execution state: performed

- [x] E-04 Preserve full-repository fail-closed contract validation in `aw attention --check` and direct `attention.scan(repo_root, type_filters=...)` calls while upgrading `scan()` to use `artifact_meta.last_history_batch`, `artifact_meta.body_metrics_batch`, lexical `records_rel_prefix` path mapping, and scoped `research_index.scoped_pipeline_state` / `cited_by_executed_ids`.
  - Depends on: E-03
  - Expected outcome: `aw attention --check` and unfiltered `attention.scan(repo_root)` retain every existing full-tree contract check (unclassified trees, uninventoried trees, unreadable/invalid-UTF-8 files via `f.read_text(encoding="utf-8")`, duplicate paths/IDs, disposition mismatch, missing/unknown status, invalid/incomplete logs, and stranded lanes) with identical items, drift, exit codes, and JSON payloads. On metadata-v2 repositories, `scan()` eliminates per-item N+1 `artifact_meta.history` queries (using one `last_history_batch` call on post-cutover repos), eliminates per-row `_rel_posix`/`Path.resolve()` calls when indexing `qres` into `state_by_rel`, and reuses `body_metrics_batch` when file `(mtime_ns, size)` matches to skip redundant Markdown body regex parsing, while keeping legacy pre-cutover fixtures without `.aw/records/meta/` on the unchanged full disk-read path.
  - Execution state: performed

### Task group 3: Behavioral, file-open, scoping, parity, and < 50 ms verification

- [x] E-05 Add behavioral and performance regression tests in `tests/test_attention_db_first_perf.py` covering zero unrelated Markdown opens during `aw att metastore`, lazy body enrichment (cached vs cache-miss visible-only reads and `short_description` vs `_extract_detail` fallback parity), scoped `review_staleness_index` and `_reclassify_stale_research` arguments (including `--status ready`/`parked` and attention-class selector parity), exact item/drift/visibility/ordering parity against full `scan()` (including slug-substring matches, `.aw` prefix tokens, `--types` + cross-tree selector, mixed-case selectors, degraded `valid == 1` and `incomplete` items, and excluded trees), intact `aw attention --check` fail-closed drift detection, and warm `< 50 ms` selection+filtering timing on this repository; then run all `attention` and single-owner metadata test suites.
  - Depends on: E-04
  - Expected outcome: `tests/test_attention_db_first_perf.py`, all existing `tests/test_attention*.py`, `tests/test_readers_attention.py`, `tests/test_prompts_attention.py`, and `tests/test_metadata_single_owner.py` suites pass unchanged, and warm selection plus filtering for `aw att metastore` completes in `< 50 ms` while opening zero unrelated Markdown files.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single metadata reader (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py`): `test_read_attention_reflects_sentinel_state` monkeypatches `artifact_meta.read`, `query`, `history`, `resolve`, and `read_at` and runs `aw attention --format json` (on a fixture with `schema_version: 2` and no `metadata_schema: 2`, so `post_cutover` is `False`). Routing DB-first attention selection through `artifact_meta.query`, verifying `st.type` in Python against allowed types (passing singular `type=` when querying one type), and respecting monkeypatched `artifact_meta.history` in `last_history_batch` guarantees the sentinel state overrides on-disk files.
- Selector match facts, path substrings, and `--type` interaction (`agent_workflows/attention.py::_run_with_scan_once`, `selector_match_facts`, `filter_items_by_selectors`): when both `--types` and positional selectors are passed (e.g., `tests/test_attention.py::test_selector_no_match_is_reported` with `selectors=["def456"], types=["plans"]`), `selector_match_facts` must evaluate whether a token matches ANY tracked tree before `--types` narrows it, so a valid `id6` from another tree is not falsely refused as a typo (`EXIT_UNRESOLVED_SELECTOR`). Furthermore, `filter_items_by_selectors` matches `tok_lower in it.path.lower()` even after `selectors.resolve_tokens_across_types` stops at rung 2 (`setid`) (producing 340 matched `metastore` items vs 326 `set_id = 'metastore'` rows), and accepts records-prefix substrings such as `".aw"` (`tests/test_attention.py:3346`).
- Degraded items and drift (`tests/test_attention_degraded_item.py`, `tests/test_readers_attention.py`): a malformed plan or spec with missing or unknown status (`valid == 1` in SQLite when log replay succeeds, or `valid == 0` / `id6 in incomplete` with `type="unknown"` and `path="meta/<id6>.jsonl"` when log replay fails) must appear as `Item(id=<id6>, native_status="-", attention_class=BLOCKED)`, must match selector `<id6>` without exiting 2, and must emit `attention.missing-status` or `attention.unknown-status` drift (causing exit 1 and `valid: false`).
- Excluded trees (`tests/test_attention_excluded_tree_selector.py`): a selector matching a `walkthrough` or `roadmap` must emit the excluded-tree explanation and exit 0 rather than failing as unresolved.
- Visibility and render parity (`agent_workflows/attention.py::_is_item_visible`, `_run_with_scan_once`): `done` and `parked` items are hidden by default unless `--all`, a terminal status filter/selector, or direct path/id6 match applies, while `total_matching` and `hidden_count` must reflect ALL matched items (including hidden `done`/`parked` items) so the footer count line `N artifacts shown (M done or parked hidden; K total matched; use --all)` remains byte-identical.
  - Crucial consequence: DB-first selection must fetch ALL matched items (including `done`/`parked` metadata rows from SQLite, which takes `< 2 ms` for `metastore`) to compute exact counts and visibility, and skip ONLY body reads, staleness checks, and research reclassification for hidden or non-candidate rows.
- Prerequisites (`20xap-hop99`, `52cib-xid36`, `68guy-yox20`, `79gec-naq67`): `20xap-hop99` provides `selectors.resolve_tokens_across_types`, `_SELECTOR_RECORD_TYPES`, `_normalize_rel_posix`, and `_canonical_rel_posix_for_path`; `52cib-xid36` scopes advisory `check_engine` warnings in `_run_with_scan_once`; `68guy-yox20` provides `last_history_batch`, `body_metrics_batch`, and `BodyMetrics`; `79gec-naq67` provides HEAD-cached `review_staleness_index`, `research_index.scoped_pipeline_state`, and indexed `cited_by_executed_ids`.
- Behavioral tests only: spy on `Path.read_text`, `builtins.open`, `plan_readiness.review_staleness_index`, and `research_index.cited_by_executed_ids` at runtime; never inspect source code via `ast`, `inspect`, regex, or line counting.

## Findings

Baseline measurements collected in this workspace (`.aw/state/index.db` warm, 3,695 scanned items, 340 `metastore` items: 5 `active`, 3 `ready`, 327 `done`, 5 `parked` across 268 plans, 63 backlog, 8 research, 1 spec):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| `attention.scan(repo)` warm total wall time | 5,533.56 ms | Combines full-corpus `iter_scan_files` + 3,881 `read_text` calls (~302 ms), ~7,400 N+1 `artifact_meta.history` calls (~1,700 ms), unfiltered `review_staleness_index` over 46 plans (1,729.50 ms), and unfiltered `_reclassify_stale_research` (1,059.05 ms). |
| `iter_scan_files(repo)` + reading all 3,881 tracked files | 129.13 ms + 172.56 ms (301.69 ms) | Reads 3,355 unrelated files and 332 hidden `metastore` `done`/`parked` files before applying selector filters or visibility rules. |
| `review_staleness_index` called from `scan()` | 1,729.50 ms across 46 repository plans | Runs inside `scan()` before `_run_with_scan_once` filters items to `metastore`. |
| `_reclassify_stale_research` called from `scan()` | 1,059.05 ms across 3,695 items (vs 0.02 ms scoped to `metastore` items) | Runs inside `scan()` before `_run_with_scan_once` filters items to `metastore`. |
| Warm raw SQLite `SELECT ... WHERE set_id = 'metastore'` | 1.25 ms (326 rows) | Demonstrates that pushing selection into SQLite before disk reads and side passes brings attention selection well under `< 50 ms`. |

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    RUN_WITH_SCAN_ONCE ||--|| SCAN_DB_FIRST : "selects matched rows in SQLite via"
    SCAN_DB_FIRST ||--|| ARTIFACT_META_QUERY : "reads metadata and fields via"
    SCAN_DB_FIRST ||--|| LAST_HISTORY_BATCH : "loads post-cutover timestamps via"
    RUN_WITH_SCAN_ONCE ||--|| ENRICH_BODY_METRICS : "lazily populates OQs and checklist counts via"
    ENRICH_BODY_METRICS ||--|| BODY_METRICS_BATCH : "reads cached body counters via"
    RUN_WITH_SCAN_ONCE ||--o| REVIEW_STALENESS_INDEX : "checks matched reviewed plans via"
    RUN_WITH_SCAN_ONCE ||--o| RECLASSIFY_STALE_RESEARCH : "checks matched todo research via"
```

### DB-first interactive vs full --check attention pipeline

```mermaid
flowchart TD
    A["Enter attention._run_with_scan_once"] --> B{"--check or legacy repo without meta/?"}
    B -->|"Yes (full audit or legacy)"| C["Run full scan(repo_root, type_filters) with all contract drift checks"]
    B -->|"No (metadata-v2 interactive query)"| D["Resolve selectors once via selectors.resolve_tokens_across_types"]
    D --> E["Query matched rows from index.db via _scan_db_first (matched_ids + path_contains, include_fields=True)"]
    E --> F["Batch-load last_history_at via artifact_meta.last_history_batch (post-cutover)"]
    F --> G["Build Items and Drift via _item_from_state; synthesize degraded Items/Drift for status failures and incomplete rows"]
    G --> H["Apply selector_match_facts, excluded-tree check, refusal guard, and non-status metadata filters"]
    H --> I["Run _reclassify_stale_research on matched todo/statusless research items only (before status/class filters)"]
    I --> J["Apply status and status_not filters and determine output mode"]
    J --> K{"Body-dependent filter or JSON/agent output?"}
    K -->|"Yes"| L["Enrich surviving items via _enrich_body_metrics (body_metrics_batch)"]
    K -->|"No (human board; skip in list modes)"| M["Determine visible rows and enrich visible rows only via _enrich_body_metrics"]
    L --> N["Run review_staleness_index on matched reviewed/approved/auto-approved plans only"]
    M --> N
    N --> O["Sort, run scoped advisory warnings, and render output"]
    C --> O
```

### Ordered changes

1. **`agent_workflows/attention.py` DB-first item construction (E-01):**
   - Add `_is_metadata_v2_repo(repo_root: Path, records_root: Path) -> bool` checking `(records_root / "meta").is_dir()`.
   - Add `_item_from_state(tree: str, rel: str, state: Any, *, repo_root: Path, hist_entry: Tuple[Optional[str], Optional[str]], post_cutover: bool, records_root: Optional[Path] = None, project_context: Any = None) -> Tuple[Optional[Item], List[core.Drift]]` (proposed new symbol):
     - Builds the exact `Item` and per-record `Drift` for all six tracked trees (`plans`, `specs`, `research`, `backlog`, `releases`, `prompts`) purely from `artifact_meta.State` without reading Markdown bodies (`oqs=0`, `rqs=0`, `exec_progress=None`, `valid_progress=None`).
     - Sets `(detail_kind, detail_text) = ("summary", state.short_description.strip())` ONLY when `isinstance(state.short_description, str) and state.short_description.strip()`, leaving `(None, None)` otherwise so `_enrich_body_metrics` can populate the full `_extract_detail` fallback cascade (`Summary -> Scope -> Concern -> Question -> Title -> H1`) without being shadowed by `state.title`.
     - Computes `lha` and `lha_precision`: when `post_cutover` is True and the record is log-backed (`state.id6` with non-derived id), uses `hist_entry = (value, precision)` from `last_history_batch`; when `post_cutover` is False (`metadata_schema < 2`, such as `tests/test_metadata_single_owner.py`), keeps `last_history_precision = None` and uses `state.last_history_day` (falling back to `_last_history_at_for_state` only when `state.last_history_day is None` or `artifact_meta.history` is monkeypatched).
     - Preserves exact per-tree status normalization, disposition-mismatch detection (`plans`), `specs_mod.validate_spec_state(repo_root / rel, state, has_history=bool(lha))` (`specs`, requiring `lha` to be resolved before calling `_item_from_state`), `research_contract.normalize_status` (`research`), prompt bucket derivation via `_prompt_disposition_from_rel(rel)` (`prompts`), `gate`, `priority`, `blocks_release`, `readiness` (via `_normalize_readiness_value(state.fields.get("readiness"))`), and `item_dependencies` (via `_extract_item_dependencies("", state=state)`).
   - Add `_scan_db_first(repo_root: Path, *, type_filters=None, resolved_selectors=None, selectors_arg=None, status_filters=None, status_not_filters=None) -> Tuple[List[Item], List[core.Drift], Dict[str, Any]]` (proposed new symbol):
     - Canonicalizes `repo_root_res = Path(repo_root).resolve()` and `records_root_res = records_root.resolve()` once outside loops, computes `records_rel_prefix` once (`records_root_res.relative_to(repo_root_res).as_posix()` when inside `repo_root_res`, else `".aw/records"` matching `artifact_core.repo_relative_posix` for companion repositories), and maps each `st.path` to repo-relative POSIX `rel` lexically via `posixpath.normpath` (stripping `"@repo/"` directly when present; zero per-item `Path.resolve()` calls).
     - Determines pushed-down `artifact_meta.query` arguments:
       - Narrow `meta_types` from `type_filters` mapped via `_TREE_TO_META_TYPE` (defaulting to the six tracked types `("ipd", "spec", "backlog", "research", "release", "prompt")`). When `len(meta_types) == 1`, pass `type=meta_types[0]`; otherwise pass `types=meta_types`. Always filter returned rows in Python by `st.type in allowed_meta_types` so monkeypatched `artifact_meta.query` (such as `tests/test_metadata_single_owner.py::_fake_query`) cannot leak rows from other types.
       - Selector pushdown with zero false negatives: compute `vocab = selector_vocabulary()` and `prefix_lower = (records_rel_prefix + "/").lower()`. Push down into SQLite only when `selectors_arg` is non-empty, `resolved_selectors` used SQLite, and NO token `tok` in `selectors_arg` is in `vocab` (`tok.lower() in vocab`) or is a substring of `prefix_lower` (such as `".aw"` or `".aw/records"`, which matches every path under `records_root`). When eligible for pushdown:
         1. Query by `id6s=matched_ids` (union of `tok_res.matched_ids` across `selectors_arg`, plus any `tok.lower()` matching `ID6_RE` for case-insensitive ID lookups) with `include_fields=True, include_invalid=True`.
         2. For each token `tok`, derive a records-relative substring token `tok_rel` (stripping leading `records_rel_prefix + "/"` or `".agents/"` after normalizing slashes if present), and union rows from `artifact_meta.query(..., path_contains=tok_rel, include_fields=True, include_invalid=True)` (plus `path_contains=tok_rel.lower()` when `tok_rel != tok_rel.lower()`), deduplicating by `st.id6`. This preserves exact parity with `filter_items_by_selectors`'s `tok_lower in it.path.lower()` rung (including slug-substring matches whose `set_id` differs from the token) while remaining `O(matched)` in SQLite.
       - When not eligible for selector pushdown (no `selectors_arg`, or a standing vocabulary / prefix-substring token), query all rows for `allowed_meta_types` with `include_fields=True, include_invalid=True`.
     - Never open Markdown files for valid rows during `_scan_db_first`.
     - Batch-load `(last_history_at, last_history_precision)` for all matched valid log-backed IDs in one `artifact_meta.last_history_batch` call BEFORE calling `_item_from_state` when `post_cutover` is True.
     - Filter every returned row through `_classify_tree(rel)` (skipping `None` or `not pol.tracked`, such as `prompt-library`), `A.is_nonartifact_name(Path(rel).name)`, and research `.data/` companion exclusion (`research_contract.companion_owner_stem`), and enforce `seen_paths` (`attention.duplicate-path`) and `seen_ids` (`attention.duplicate-id`) parity.
     - Handle degraded items and invalid/incomplete records from BOTH sources:
       1. When a `valid == 1` row fails per-tree status validation in `_item_from_state` (`rec is None` and `any(d.rule in FATAL_STATUS_PARSE_RULES for d in rec_drift)`, such as `ab12cd` and `cd56ef` in `tests/test_attention_degraded_item.py`), synthesize `Item(id=deg_id, path=rel, tree=pol.name, native_status="-", attention_class=A.BLOCKED, gate=None, last_history_at=None)` alongside `rec_drift`.
       2. When `qres.incomplete` is non-empty (failed `meta/<id6>.jsonl` logs, stored in `artifacts` with `valid == 0, type="unknown", path="meta/<id6>.jsonl"`, or orphan `valid == 0` rows), resolve tracked Markdown paths for `incomplete_ids` via one `artifact_meta.body_metrics_batch(id6s=incomplete_ids, project_context=ctx)` call (zero full-corpus disk walk): for any `inc_id` whose mapped `rel` lies in a tracked tree matching `type_filters` (and matching any pushed-down selector token by `inc_id` or `rel` substring), emit `core.Drift(rel, "attention.missing-status", f"incomplete metadata record {inc_id}")` and synthesize degraded `Item(id=inc_id, path=rel, tree=pol.name, native_status="-", attention_class=A.BLOCKED, gate=None, last_history_at=None)`; for log-only `inc_id`s with no Markdown file (when unfiltered or matched by `inc_id`), emit `core.Drift(loc, "attention.missing-status", f"incomplete metadata record {inc_id}")` with `loc = _rel_posix(repo_root, records_root / "meta" / f"{inc_id}.jsonl")` (if exists else `inc_id`).

2. **`agent_workflows/attention.py` lazy/cached body-metric enrichment (E-02):**
   - Add `_enrich_body_metrics(repo_root: Path, items: List[Item], state_by_rel: Mapping[str, Any], ctx: Any, *, only_paths: Optional[Collection[str]] = None) -> List[Item]` (proposed new symbol):
     - Select target items: all `items` when `only_paths is None`, else only items with `it.path in only_paths`. If empty, return `items` unchanged.
     - Collect stored cache paths (`state.path` from `state_by_rel[it.path]`) for target items and run one `artifact_meta.body_metrics_batch(paths=..., project_context=ctx)` query.
     - For each target item hitting `body_metrics` (looked up by its stored `state.path`), populate `oqs`, `rqs`, `exec_progress` and `valid_progress` (for `it.tree == "plans"`), and fallback `detail_kind`/`detail_text` (only when `it.detail_text is None`, i.e., `short_description` was absent) with zero Markdown file reads.
     - Only if a target item misses `body_metrics` (for example, an unindexed file or legacy fixture), resolve its path via `artifact_meta.source_path(state.path, records_root, scan_repo)` when `state` is available (else `repo_root / it.path`, preserving companion-repo safety), read that single file lazily via `read_text(encoding="utf-8")`, and compute `count_question_stats`, `_extract_checklist_progress` (for `it.tree == "plans"`), and `_extract_detail` (when `it.detail_text is None`, falling back to `("title", state.title)` only if both `_extract_detail` and file read yield nothing).

3. **`agent_workflows/attention.py` scoped interactive `_run_with_scan_once` and `_reclassify_stale_research` (E-03):**
   - Update `_reclassify_stale_research(repo_root: Path, items: List[Item]) -> List[Item]`:
     - Keep the early-exit guard when `research_items` has no `todo` (`READY`) or statusless items.
     - Derive candidate research `set_id`s from the matched `todo`/statusless `research_items` via `research_contract.parse_name(Path(it.path).name, repo_root=repo_root)` (falling back to `_name_grammar_fields(it.path)[0]`). If every candidate yields a `set_id`, pass `set_ids=candidate_sets`; if any candidate lacks a parseable `set_id`, pass `set_ids=None` so no research set is missed (still SQLite-backed with zero `rglob` walks). Unpack `by_id, positions, run_sets = _ridx.scoped_pipeline_state(repo_root, research_root, set_ids=...)` instead of calling `_ridx._scan_docs(research_root)`.
     - Call `_ridx.cited_by_executed_ids(repo_root, research_root, candidate_ids=candidate_todo_ids)` (which `79gec-naq67` backs with indexed `research_citations`).
   - Update `_run_with_scan_once`:
     - Choose the DB-first interactive path when `not check` and `_is_metadata_v2_repo(repo_root, records_root)`:
       1. When `selectors_arg` is set, compute `resolved_selectors = _sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, selectors_arg)` once BEFORE querying items.
       2. Run `_scan_db_first(...)` to load matched items, drift, and `state_by_rel` from SQLite with zero full-corpus disk walks. When both `type_filters` and non-vocabulary `selectors_arg` are supplied, query `_scan_db_first` across all six tracked types (`type_filters=None`) first so `fact_items`/`fact_drift` cover cross-tree matches (for example, `aw att -t plans def456`), and then narrow `items` and `drift` to `type_filters`.
       3. If any selector token is an attention class (`ready`, `active`, `blocked`, `done`, `parked`), run `_reclassify_stale_research(repo_root, items)` before `selector_match_facts` / `filter_items_by_selectors` so attention-class selectors observe reclassified research items identically to `scan()`.
       4. Compute `selector_match_facts(fact_items, selectors_arg, repo_root, drift=fact_drift, resolved=resolved_selectors)` (never calling a second full `scan(repo_root)`). If any non-vocabulary token in `selector_facts.refusable` had zero SQLite hits during pushdown, run one lightweight fallback `artifact_meta.query(types=all_tracked_types, include_fields=False, include_invalid=True)` check for case-insensitive `tok_lower in rel.lower()` (handling mixed-case filenames on disk) before refusing with `EXIT_UNRESOLVED_SELECTOR`; if found, load only those matched `id6`s with `include_fields=True` and recompute facts. Apply `filter_items_by_selectors(items, selectors_arg, repo_root, resolved=resolved_selectors)` and `prune_drift_to_selection`.
       5. Apply excluded-tree explanation and unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), then apply non-status metadata filters (`priority`, `blocking`, `readiness`).
       6. Run `_reclassify_stale_research(repo_root, items)` on surviving matched items (if not already run in step 3) BEFORE `status_filters` and `status_not_filters`, because `_reclassify_stale_research` can change `attention_class` (`todo` research `READY -> PARKED`; statusless prompts `READY -> ACTIVE`/`DONE`). Then apply `status_filters`, `status_not_filters`, and `run_status_filters`.
       7. Decide which rows need body metrics:
          - If `open_questions_filter` or `"oqs" in order_keys` or `"rqs" in order_keys` or `ctx.is_agent` or `ctx.is_json` or `fmt == "json"`, enrich all surviving `items` via `_enrich_body_metrics` (zero Markdown opens on warm cache), applying `open_questions_filter` immediately after enrichment.
          - Else if list mode (`id6_only or paths_only or filenames_only`), skip `_enrich_body_metrics` and `review_staleness_index` completely (list modes render only IDs, paths, or filenames).
          - Otherwise (human board), compute visible rows (`_is_item_visible(it, show_all=effective_show_all, directly_named=directly_named)`) and enrich ONLY those visible rows (skipping hidden `done`/`parked` rows completely).
       8. Outside list modes, run `plan_readiness.review_staleness_index` ONLY on surviving matched plans in `("reviewed", "approved", "auto-approved")` (all three statuses are non-terminal and visible).
       9. When colored board rendering needs `id_map` for cross-item dependency display (`all_items_by_id`), resolve only referenced dependency `id6`s from `items` (plus a single tiny `artifact_meta.query(id6s=missing_dep_ids, include_fields=False)` lookup if any visible item references a dependency outside the filtered subset) rather than loading all repository items.
       10. Keep `52cib-xid36`'s scoped `check_engine.release_gate_warnings` and `graduated_closable_warnings` blocks intact at the end of `_run_with_scan_once`.
     - Keep `--check` and pre-cutover legacy repositories on full `scan(repo_root, type_filters=type_filters)` so every fail-closed contract check runs unchanged.

4. **`agent_workflows/attention.py` full `scan()` optimization without behavioral change (E-04):**
   - Keep `scan(repo_root, type_filters=None)` performing the exact same full-tree file discovery (`iter_scan_files`), unclassified-tree check, uninventoried-tree check, unreadable/invalid-UTF-8 file check (`f.read_text(encoding="utf-8")` catching `(OSError, UnicodeDecodeError)`), duplicate-path check, duplicate-id check, and per-tree drift checks.
   - Replace per-row `_rel_posix(repo_root, abs_p)` inside `scan()`'s `qres` indexing loop with once-computed lexical `records_rel_prefix` path mapping (eliminating per-row `Path.resolve()` calls).
   - Replace per-item `artifact_meta.history` / `last_history` calls inside `scan()` with a single `artifact_meta.last_history_batch` call on post-cutover metadata-v2 repositories (`_post_cutover_history_applies(repo_root)`), and reuse `artifact_meta.body_metrics_batch` when a tracked file's `(mtime_ns, size)` matches the cached row so even `aw attention --check` skips redundant Markdown body regex parsing (`count_question_stats`, `_extract_checklist_progress`, `_extract_detail`) and N+1 history queries while still verifying file readability and UTF-8 validity on every scanned file.

5. **`tests/test_attention_db_first_perf.py` (proposed new test file, E-05):**
   - Spy on `Path.read_text`, `Path.resolve`, and `artifact_core.iter_scan_files` during `attention.run` for a filtered set selector on a metadata-v2 fixture with 50+ unrelated artifacts and hidden `done`/`parked` artifacts: assert 0 `iter_scan_files` walks, `O(1)` `Path.resolve()` counts, and 0 unrelated or hidden Markdown reads (and 0 total Markdown reads when `body_metrics` is warm; only visible Markdown reads when `body_metrics` rows are cleared).
   - Spy on `plan_readiness.review_staleness_index` and `research_index.cited_by_executed_ids` / `scoped_pipeline_state`: assert `review_staleness_index` receives only the matched candidate plans (never unrelated plans) and `_reclassify_stale_research` skips or scopes strictly to matched candidate research sets.
   - Parity matrix: assert identical JSON items, board output, count footer (`shown`, `hidden`, `total matched`), `short_description` vs `_extract_detail` fallback detail, slug-substring matches outside `set_id`, records-prefix token (`".aw"`), mixed-case tokens/filenames, degraded items (both `valid == 1` missing/unknown status and `valid == 0` / `incomplete` logs), excluded-tree explanations, unresolved-selector exit 2, `--open-questions`, `--status ready`/`parked` with stale research, attention-class selectors (`parked`), `-o oqs`, `-o depth`, `--types` + cross-tree selector combinations, list modes (`--id6-only`, `--paths`, `--filenames`), and `--check` fail-closed drift findings (unclassified file, uninventoried dir, unreadable/invalid-UTF-8 file, missing status, duplicate ID) compared with full `scan()`.
   - Live-repository benchmark: when `.aw/state/index.db` exists in this repository, measure warm `aw att metastore` selection, filtering, and lazy enrichment (best-of-3 warm iterations inside `scan_once()` to avoid single-tick `pytest-xdist` scheduling noise) and assert wall-clock time is `< 50 ms` with zero unrelated Markdown opens.

## Deferred / out of scope (with reason)

- Pushing sibling query commands (`aw find`, `aw find plans`, `aw research find`, `aw ipd board`) onto DB-first SQLite queries and running whole-Set cross-command `< 50 ms` validation.
  - Carrier: 61suh-hid15
- Changing `check_engine.release_gate_warnings` or `graduated_closable_warnings` (already scoped by prerequisite `52cib-xid36`).
  - Carrier: 52cib-xid36
  - Carrier-Evidence: .aw/records/plans/executed/20261203-chkwarnperf-01-52cib-xid36-eliminate-check-engine-n-1-reads-redundant-path-resolve-call.ipd.md

## Scope check

- Over-scope: Modifying `artifact_meta.py` (`68guy-yox20`), `plan_readiness.py` or `research_index.py` (`79gec-naq67`), `plans.py`/`plans_index.py`/`cli.py` (`61suh-hid15`), or any existing test file.
- Under-scope: Skipping `done`/`parked` metadata rows during SQLite selection (which would break the `M done or parked hidden; K total matched` footer count and `--all`), forgetting to enrich `oqs` before `--open-questions` or `-o oqs` / `--format json`, or forgetting to synthesize degraded items for matched invalid/incomplete SQLite rows. All of these are explicitly handled in E-01 through E-05.

## Required tests / validation

Run the new suite plus all existing `attention` and single-owner metadata suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_attention_db_first_perf.py`
2. `python3 -m pytest tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_contract.py tests/test_attention_degraded_item.py tests/test_attention_excluded_tree_selector.py tests/test_attention_lane_detail_bound.py tests/test_attention_output_safety.py tests/test_attention_priority_blocker.py tests/test_attention_stem.py tests/test_attention_superseded_ux.py`
3. `python3 -m pytest tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py tests/test_metadata_single_owner.py`
4. Capture actual warm timing and file-open counts on this repository for `aw att metastore` (if `.aw/state/index.db` does not exist yet in a fresh worktree, run `aw index rebuild` once first, and run one priming call so `review_staleness_cache` is warm; confirm `< 50 ms` selection+filtering and zero unrelated Markdown opens) and paste into `V-05`.
5. Run bare `python3 -m pytest` before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan changes internal execution paths in `agent_workflows/attention.py` while keeping every command-line interface (`CLI`) option, JSON schema version, visibility rule, exit code, and `--check` contract byte-compatible. Update internal docstrings in `agent_workflows/attention.py` for `_scan_db_first`, `_enrich_body_metrics`, and `_reclassify_stale_research`.

## Open questions

None. All contracts for degraded items, excluded trees, `--check` fail-closed drift, visibility footer counts, and single-owner metadata compliance are pinned by existing tests in `tests/test_attention*.py`, `tests/test_readers_attention.py`, and `tests/test_metadata_single_owner.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_item_from_state` and `_scan_db_first` (showing `last_history_batch` before `_item_from_state`, lexical `records_rel_prefix` path mapping, `matched_ids` + `path_contains` selector pushdown, `st.type` Python guard, and degraded-item synthesis for both `valid == 1` status failures and `qres.incomplete` rows), plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention_degraded_item.py tests/test_readers_attention.py tests/test_metadata_single_owner.py` output proving DB-first item construction with zero `iter_scan_files` walks, zero per-item `Path.resolve()` calls, zero N+1 `artifact_meta.history` calls, and intact degraded-item synthesis.
  - Observed evidence:
    - `git diff agent_workflows/attention.py` excerpts (`_item_from_state` and `_scan_db_first`):
      ```diff
      +def _item_from_state(
      +    tree: str,
      +    rel: str,
      +    state: Any,
      +    *,
      +    repo_root: Path,
      +    hist_entry: Tuple[Optional[str], Optional[str]] = (None, None),
      +    post_cutover: bool = False,
      +    records_root: Optional[Path] = None,
      +    project_context: Any = None,
      +    is_log_backed: Optional[bool] = None,
      +) -> Tuple[Optional[Item], List[core.Drift]]:
      ...
      +def _scan_db_first(
      ...
      +    allowed_meta_types = frozenset(meta_types)
      +    records_rel_prefix = _compute_records_rel_prefix(repo_root_res, records_root_res)
      ...
      +                        _merge_qres(
      +                            _meta.query(
      +                                project_context=ctx,
      +                                include_fields=fetch_fields_eagerly,
      +                                include_invalid=True,
      +                                path_contains=cand_sub,
      +                                **type_kwargs,
      +                            )
      +                        )
      +            remaining_ids = [mid for mid in matched_ids if mid not in rows_by_id]
      ...
      +            if getattr(st, "type", None) not in allowed_meta_types:
      +                continue
      ...
      +                hist_by_id = _meta.last_history_batch(
      +                    tuple(log_states_by_id.keys()),
      +                    project_context=ctx,
      +                    states=log_states_by_id,
      +                )
      +        for (tree_name, rel, st), is_log in zip(valid_candidates, log_flags):
      +            rec, rec_drift = _item_from_state(...)
      +            if rec is None:
      +                if any(d.rule in FATAL_STATUS_PARSE_RULES for d in rec_drift):
      ...
      +        if incomplete_ids:
      +            bm_inc = _meta.body_metrics_batch(id6s=incomplete_ids, project_context=ctx)
      ```
    - `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention_degraded_item.py tests/test_readers_attention.py tests/test_metadata_single_owner.py`:
      ```text
      ..................................................                       [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      50 passed in 5.49s
      ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_enrich_body_metrics` (showing `state.path` lookup key, `short_description` vs `_extract_detail` fallback parity, and `artifact_meta.source_path` single-file fallback), plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_readers_attention.py` output proving hidden and non-matched Markdown bodies are never read and visible/filter-needed rows populate exact `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback detail values from `body_metrics_batch` (or lazy single-file fallback on miss).
  - Observed evidence:
    - `git diff agent_workflows/attention.py` excerpt (`_enrich_body_metrics`):
      ```diff
      +def _enrich_body_metrics(
      +    repo_root: Path,
      +    items: List[Item],
      +    state_by_rel: Mapping[str, Any],
      +    ctx: Any,
      +    *,
      +    only_paths: Optional[Collection[str]] = None,
      +) -> List[Item]:
      ...
      +        with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
      +            metrics_by_path = _meta.body_metrics_batch(
      +                paths=target_paths, project_context=ctx
      +            )
      ...
      +        stored_path = getattr(st, "path", None) if st is not None else None
      +        bm = metrics_by_path.get(stored_path) if stored_path else None
      +        if bm is not None:
      ...
      +            if it.detail_text is None:
      +                d_kind, d_text = bm.detail_kind, bm.detail_text
      ...
      +        if stored_path and records_root is not None:
      +            try:
      +                abs_p = _meta.source_path(stored_path, records_root, scan_repo)
      ...
      +        if it.detail_text is None:
      +            d_kind, d_text = _extract_detail(text)
      ```
    - `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_readers_attention.py`:
      ```text
      ..........................                                               [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      26 passed in 4.28s
      ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_run_with_scan_once` and `_reclassify_stale_research` (showing `_reclassify_stale_research` ordered before `--status`/`--status-not`, `resolved=resolved_selectors` forwarding, cross-tree `fact_items` under `--types`, list-mode skip, and `52cib-xid36` warning preservation), plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py` output proving `review_staleness_index` and `_reclassify_stale_research` receive only matched candidates and all selector/status/visibility/refusal semantics remain unchanged.
  - Observed evidence:
    - `git diff agent_workflows/attention.py` excerpts (`_reclassify_stale_research`, `_resolve_dep_id_map`, and `_run_with_scan_once`):
      ```diff
      @@ -1338,33 +2602,57 @@ def _reclassify_stale_research(repo_root: Path, items: List[Item]) -> List[Item]
      +        by_id, positions, run_sets = _ridx.scoped_pipeline_state(
      +            repo_root, research_root, set_ids=set_ids_arg
      +        )
      ...
      +    use_db_first = (
      +        (not check)
      +        and (not is_unfiltered_full_json_audit)
      +        and (scan is _ORIGINAL_SCAN)
      +        and _is_metadata_v2_repo(repo_root, records_root)
      +    )
      ...
      +                resolved_selectors = _sel.resolve_tokens_across_types(
      +                    repo_root, _SELECTOR_RECORD_TYPES, selectors_arg
      +                )
      ...
      +            if type_filters and has_non_vocab_selector:
      +                fact_items, fact_drift, state_by_rel = _scan_db_first(
      +                    repo_root, type_filters=None, resolved_selectors=resolved_selectors, ...
      +                )
      ...
      +    if use_db_first and not reclassified_research:
      +        items = _reclassify_stale_research(repo_root, items)
      +        reclassified_research = True
      +    status_filters = parse_status_filters(getattr(args, "status", None))
      ...
      +    is_list_mode = bool(id6_only or paths_only or filenames_only)
      +    if use_db_first:
      +        if not needs_all_body_metrics and not is_list_mode:
      +            items = _enrich_body_metrics(..., only_paths=visible_paths)
      +        if not is_list_mode:
      +            stale_map = review_staleness_index(repo_root, plan_abs_paths)
      ...
      +                board_id_map = _resolve_dep_id_map(...)
      ```
    - `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py`:
      ```text
      ........................................................................ [ 56%]
      ........................................................                 [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      128 passed in 7.87s
      ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `scan()`, plus actual `python3 -m pytest tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_degraded_item.py tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_metadata_single_owner.py` output proving full-repository `aw attention --check` and direct `attention.scan()` keep every contract drift rule (including `attention.unreadable` on invalid UTF-8) intact while eliminating N+1 history queries and per-row `Path.resolve()` calls.
  - Observed evidence:
    - `git diff agent_workflows/attention.py` excerpt (`scan()`):
      ```diff
      @@ -701,6 +1827,13 @@ def scan(
      +    records_rel_prefix = _compute_records_rel_prefix(repo_root_res, records_root_res)
      +    is_v2 = _is_metadata_v2_repo(repo_root, records_root)
      +    post_cutover = _post_cutover_history_applies(repo_root)
      ...
      +                    hist_by_id = _meta.last_history_batch(
      +                        tuple(log_states_by_id.keys()), project_context=ctx, states=log_states_by_id
      +                    )
      +                bm_by_path = _meta.body_metrics_batch(paths=stored_paths, project_context=ctx)
      ...
      +                rec, rec_drift = _item_from_state(...)
      +                bm_match = None
      +                if bm is not None and bm.mtime_ns is not None and bm.size is not None:
      +                    fst = f.stat()
      +                    if fst.st_mtime_ns == bm.mtime_ns and fst.st_size == bm.size:
      +                        bm_match = bm
      ...
      +_ORIGINAL_SCAN = scan
      ```
    - `python3 -m pytest tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_degraded_item.py tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_metadata_single_owner.py`:
      ```text
      ........................................................................ [ 51%]
      ...................................................................      [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      139 passed in 7.68s
      ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_attention_db_first_perf.py` output, actual standalone live-repository warm timing and file-open-count measurement for `aw att metastore` (warming `.aw/state/index.db` via `aw index rebuild` and priming `review_staleness_cache` once first if absent in a fresh worktree; confirming `< 50 ms` selection+filtering and zero unrelated Markdown opens), and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
    - `python3 -m pytest tests/test_attention_db_first_perf.py`:
      ```text
      ............                                                             [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      12 passed in 2.80s
      ```
    - Standalone live-repository warm measurement for `aw att metastore` (index warm, staleness cache primed):
      ```text
      Live repo aw att metastore warm selection+filtering+reclass+lazy-enrich:
        matched=340, visible=4, hidden=336
        iter_scan_files_calls=0, md_read_text_calls=0
        5 warm runs (ms): [18.3, 18.13, 17.29, 16.16, 15.48], best=15.48 ms (< 50 ms budget)
      ```
    - Full validation suite (`aw suite`, running bare `python3 -m pytest` with bounded workers):
      ```text
      3110 passed, 1 skipped, 11 warnings in 57.90s
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:79gec-naq67` (which transitively requires `executed:68guy-yox20`, `executed:20xap-hop99`, and `executed:52cib-xid36`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/attention.py` and `tests/test_attention_db_first_perf.py`. Reconcile any necessary out-of-fence edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize; stop only for a genuinely unsafe condition (such as missing prerequisite symbols or an unresolvable concurrent edit conflict).
3. **Validation honesty (HARD MUST):** Paste actual test, file-open spy, and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit 32ren-yuh36 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, the lifecycle transition depends on execution mode: inside an automated runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize`; in a direct/interactive execution session, the executor runs `aw ipd finalize 32ren-yuh36 --actor <agent/model> --message "<summary>" --apply`. Never hand-roll a `git mv` to `.aw/records/plans/executed/`.

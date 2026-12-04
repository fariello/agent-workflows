---
id: lg94q6
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/lg94q6.jsonl; use `aw show lg94q6`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Push aw attention selection and filtering into SQLite with lazy body enrichment and scoped side passes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Refactor `agent_workflows/attention.py` to satisfy the core `< 50 ms` selection, filtering, lazy body-enrichment, and side-pass scoping requirements of backlog item `mt4ddz` (Order 03 of Set `attdbperf`, building on `rldyof`). Select and filter artifacts against `.aw/state/index.db` through `artifact_meta.query` before opening Markdown files on disk, enrich body-derived columns (`OQs`, `Exec`, `Valid`, and fallback detail text) from cached `body_metrics` or lazily for visible rows only, and scope review-staleness and research-reclassification passes strictly to matched candidates while keeping full-repository `aw attention --check` validation completely intact.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: DB-first item construction and lazy/cached body enrichment

- [ ] E-01 Add DB-first item construction (`_item_from_state`, `_scan_db_first`) in `agent_workflows/attention.py` backed by `artifact_meta.query(..., include_fields=True)` and `artifact_meta.last_history_batch`, synthesizing degraded `Item` records and `Drift` for matched invalid/incomplete rows without opening unrelated Markdown files.
  - Depends on: none
  - Expected outcome: On any metadata-v2 repository (`(records_root / "meta").is_dir()`), `_scan_db_first` constructs `Item` objects directly from SQLite `State` rows for the requested types, selector paths/IDs, or statuses with zero `iter_scan_files` disk walks, zero per-item `Path.resolve()` calls, and zero N+1 `artifact_meta.history` calls (one `last_history_batch` call instead of ~7,400 individual `history()` calls). Matched invalid or incomplete records (`valid == 0` or `id6 in incomplete`) still synthesize degraded `Item(native_status="-", attention_class=BLOCKED)` records and their exact `attention.missing-status` / `attention.unknown-status` `Drift` findings (reading only that individual malformed file when needed to distinguish missing vs unknown status).
  - Execution state: pending

- [ ] E-02 Add lazy and cached body-metric enrichment (`_enrich_body_metrics`) in `agent_workflows/attention.py` that skips eager Markdown reads for non-matched and hidden (`done`/`parked` when `--all` is absent) rows and fills `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback `detail_kind`/`detail_text` from `artifact_meta.body_metrics_batch` (falling back to lazy `Path.read_text` only for individual cache misses or legacy fixtures).
  - Depends on: E-01
  - Expected outcome: Non-matched artifacts and hidden `done`/`parked` artifacts are never opened or parsed during interactive `aw attention` queries when `--all` is absent and no body-dependent filter/output is requested. When rendering visible rows, filtering by `--open-questions`, ordering by `-o oqs` or `-o rqs`, or emitting `--format json` / `--agent`, `_enrich_body_metrics` populates exact `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback detail text via one `artifact_meta.body_metrics_batch` call (opening zero Markdown files on a warm cache, or only the missing visible files on a cache miss).
  - Execution state: pending

### Task group 2: SQLite-first interactive pipeline and intact full-repository --check audit

- [ ] E-03 Refactor `agent_workflows/attention.py::_run_with_scan_once` and `_reclassify_stale_research` so interactive queries (`not check` on metadata-v2 repositories) run SQLite selector and filter pushdown before any Markdown reads, invoke `_reclassify_stale_research` (delegating to `research_index.scoped_pipeline_state` and indexed `cited_by_executed_ids`) strictly on matched candidate `todo`/statusless research items, and invoke `plan_readiness.review_staleness_index` strictly on matched candidate `reviewed`/`approved`/`auto-approved` plans.
  - Depends on: E-02
  - Expected outcome: Running `aw att metastore` resolves the selector once via `selectors.resolve_tokens_across_types` (from `s61ic0`), queries only matched rows from SQLite via `_scan_db_first`, skips `_reclassify_stale_research` completely when matched items contain no `todo` or statusless research documents (and passes only matched research `set_id`s when they do), passes only the matched `reviewed`/`approved`/`auto-approved` plans to `review_staleness_index` (instead of all 46+ repository plans), enriches body metrics only for visible rows, and preserves exact unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree explanation, `all_items_by_id` dependency rendering, visibility counts, and ordering semantics.
  - Execution state: pending

- [ ] E-04 Preserve full-repository fail-closed contract validation in `aw attention --check` and direct `attention.scan(repo_root, type_filters=...)` calls while upgrading `scan()` to use `artifact_meta.last_history_batch`, `artifact_meta.body_metrics_batch`, and scoped `research_index.scoped_pipeline_state` / `cited_by_executed_ids`.
  - Depends on: E-03
  - Expected outcome: `aw attention --check` and unfiltered `attention.scan(repo_root)` retain every existing full-tree contract check (unclassified trees, uninventoried trees, unreadable files, duplicate paths/IDs, disposition mismatch, missing/unknown status, invalid/incomplete logs, and stranded lanes) with identical items, drift, exit codes, and JSON payloads. On metadata-v2 repositories, `scan()` eliminates the ~7,400 N+1 `artifact_meta.history` calls and skips re-parsing unchanged Markdown bodies via `body_metrics_batch` when file `(mtime_ns, size)` matches, while keeping legacy pre-cutover fixtures without `.aw/records/meta/` on the unchanged full disk-read path.
  - Execution state: pending

### Task group 3: Behavioral, file-open, scoping, parity, and < 50 ms verification

- [ ] E-05 Add behavioral and performance regression tests in `tests/test_attention_db_first_perf.py` covering zero unrelated Markdown opens during `aw att metastore`, lazy body enrichment (cached vs cache-miss visible-only reads), scoped `review_staleness_index` and `_reclassify_stale_research` arguments, exact item/drift/visibility/ordering parity against full `scan()`, degraded-item and excluded-tree handling, intact `aw attention --check` fail-closed drift detection, and warm `< 50 ms` selection+filtering timing on this repository; then run all `attention` and single-owner metadata test suites.
  - Depends on: E-04
  - Expected outcome: `tests/test_attention_db_first_perf.py`, all existing `tests/test_attention*.py`, `tests/test_readers_attention.py`, `tests/test_prompts_attention.py`, and `tests/test_metadata_single_owner.py` suites pass unchanged, and warm selection plus filtering for `aw att metastore` completes in `< 50 ms` while opening zero unrelated Markdown files.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Single metadata reader (`spec 4sd62s` AC-1 / `tests/test_metadata_single_owner.py`): `test_read_attention_reflects_sentinel_state` monkeypatches `artifact_meta.read`, `query`, `history`, `resolve`, and `read_at` and runs `aw attention --format json`. Routing DB-first attention selection through `artifact_meta.query` and respecting monkeypatched `artifact_meta.history` in `last_history_batch` guarantees the sentinel state overrides on-disk files.
- Selector match facts and `--type` interaction (`agent_workflows/attention.py::_run_with_scan_once`, `selector_match_facts`): when both `--types` and positional selectors are passed, `selector_match_facts` must evaluate whether a token matches ANY tracked tree before `--types` narrows it, so a valid `id6` from another tree is not falsely refused as a typo (`EXIT_UNRESOLVED_SELECTOR`). With `selectors.resolve_tokens_across_types` (`s61ic0`) querying SQLite across all record types in one pass, this no longer requires a second full `scan(repo_root)`.
- Degraded items and drift (`tests/test_attention_degraded_item.py`): a malformed plan with missing or unknown status must appear as `Item(id=<id6>, native_status="-", attention_class=BLOCKED)`, must match selector `<id6>` without exiting 2, and must emit `attention.missing-status` or `attention.unknown-status` drift (causing exit 1 and `valid: false`).
- Excluded trees (`tests/test_attention_excluded_tree_selector.py`): a selector matching a `walkthrough` or `roadmap` must emit the excluded-tree explanation and exit 0 rather than failing as unresolved.
- Visibility and render parity (`agent_workflows/attention.py::_is_item_visible`, `_run_with_scan_once`): `done` and `parked` items are hidden by default unless `--all`, a terminal status filter/selector, or direct path/id6 match applies, while `total_matching` and `hidden_count` must reflect ALL matched items (including hidden `done`/`parked` items) so the footer count line `N artifacts shown (M done or parked hidden; K total matched; use --all)` remains byte-identical!
  - Crucial consequence: DB-first selection must fetch ALL matched items (including `done`/`parked` metadata rows from SQLite, which is `< 2 ms` for 340 `metastore` rows) to compute exact counts and visibility, and skip ONLY body reads, staleness checks, and research reclassification for hidden/non-candidate rows!
- Prerequisites (`s61ic0`, `9pjh3j`, `0da2wl`, `rldyof`): `s61ic0` provides `selectors.resolve_tokens_across_types` and `_normalize_rel_posix`; `9pjh3j` scopes advisory `check_engine` warnings in `_run_with_scan_once`; `0da2wl` provides `last_history_batch` and `body_metrics_batch`; `rldyof` provides HEAD-cached `review_staleness_index`, `research_index.scoped_pipeline_state`, and indexed `cited_by_executed_ids`.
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
    D --> E["Query matched rows from index.db via _scan_db_first (include_fields=True, include_invalid=True)"]
    E --> F["Synthesize degraded Items/Drift for any matched invalid or incomplete rows"]
    F --> G["Batch-load last_history_at via artifact_meta.last_history_batch"]
    G --> H["Apply selector_match_facts, excluded-tree check, refusal guard, and metadata filters"]
    H --> I{"Body-dependent filter or JSON/agent output?"}
    I -->|"Yes"| J["Enrich matched items via _enrich_body_metrics (body_metrics_batch)"]
    I -->|"No (human board / list mode)"| K["Determine visible rows and enrich visible rows only via _enrich_body_metrics"]
    J --> L["Run _reclassify_stale_research on matched todo/statusless research items only"]
    K --> L
    L --> M["Run review_staleness_index on matched reviewed/approved/auto-approved plans only"]
    M --> N["Sort, run scoped advisory warnings, and render output"]
    C --> N
```

### Ordered changes

1. **`agent_workflows/attention.py` DB-first item construction (E-01):**
   - Add `_is_metadata_v2_repo(repo_root: Path, records_root: Path) -> bool` checking `(records_root / "meta").is_dir()`.
   - Add `_item_from_state(tree: str, rel: str, state: Any, *, repo_root: Path, hist_entry: Tuple[Optional[str], Optional[str]], post_cutover: bool) -> Tuple[Optional[Item], List[core.Drift]]` (proposed new symbol):
     - Builds the exact `Item` and per-record `Drift` for all six tracked trees (`plans`, `specs`, `research`, `backlog`, `releases`, `prompts`) purely from `artifact_meta.State` without reading Markdown bodies (`oqs=0`, `rqs=0`, `exec_progress=None`, `valid_progress=None`, `detail_kind="summary"` / `detail_text=state.short_description` when present else `("title", state.title)` if `state.title` else `(None, None)`).
     - Preserves exact per-tree status normalization, disposition-mismatch detection (`plans`), `specs_mod.validate_spec_state` (`specs`), `research_contract.normalize_status` (`research`), prompt bucket derivation (`prompts`), `gate`, `priority`, `blocks_release`, `readiness`, `item_dependencies`, and `last_history_at`/`last_history_precision` from `hist_entry`.
   - Add `_scan_db_first(repo_root: Path, *, type_filters=None, resolved_selectors=None, selectors_arg=None, status_filters=None, status_not_filters=None) -> Tuple[List[Item], List[core.Drift], Dict[str, Any]]` (proposed new symbol):
     - Determines pushed-down `artifact_meta.query` arguments:
       - Narrow `types` from `type_filters` mapped via `_TREE_TO_META_TYPE` (defaulting to the six tracked types `("ipd", "spec", "backlog", "research", "release", "prompt")`).
       - When `selectors_arg` is provided and no token is a standing vocabulary word (tree/class/status/priority/run-status) or raw path substring outside `resolved_selectors.matched_ids` / `resolved_selectors.rel_paths`: query by `id6s=matched_ids` (plus any `path_contains` fallback for substring tokens, using `include_invalid=True`) so SQLite reads ONLY matched rows! When a selector token is a standing vocabulary word (such as `plans`, `ready`, `high`) or a broad substring, push `types` / `statuses` / `path_contains` as applicable while ensuring zero false negatives.
       - Never open Markdown files for valid rows during `_scan_db_first`.
       - For any matched row with `valid == 0` or `id6 in incomplete`, read only that individual file (if present on disk) to emit the exact `attention.missing-status` / `attention.unknown-status` `Drift` and synthesize the degraded `Item(id=..., native_status="-", attention_class=A.BLOCKED)`.
       - Batch-load `(last_history_at, last_history_precision)` for all matched valid log-backed IDs in one `artifact_meta.last_history_batch` call.

2. **`agent_workflows/attention.py` lazy/cached body-metric enrichment (E-02):**
   - Add `_enrich_body_metrics(repo_root: Path, items: List[Item], state_by_rel: Mapping[str, Any], ctx: Any, *, only_paths: Optional[Collection[str]] = None) -> List[Item]` (proposed new symbol):
     - Select target items: all `items` when `only_paths is None`, else only items with `it.path in only_paths`. If empty, return `items` unchanged.
     - Collect stored cache paths (`state.path` when available) for target items and run one `artifact_meta.body_metrics_batch(paths=..., project_context=ctx)` query.
     - For each target item hitting `body_metrics`, populate `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback `detail_kind`/`detail_text` (only when `short_description` was absent) with zero Markdown file reads.
     - Only if a target item misses `body_metrics` (for example, an unindexed file or legacy fixture), read `(repo_root / it.path).read_text(encoding="utf-8")` lazily for that single visible item and compute `count_question_stats`, `_extract_checklist_progress` (for plans), and `_extract_detail` (when `detail_text` is empty).

3. **`agent_workflows/attention.py` scoped interactive `_run_with_scan_once` and `_reclassify_stale_research` (E-03):**
   - Update `_reclassify_stale_research(repo_root: Path, items: List[Item]) -> List[Item]`:
     - Keep the early-exit guard when `research_items` has no `todo` (`READY`) or statusless items.
     - Collect the candidate research `set_id`s from the matched `research_items` (via `_name_grammar_fields(it.path)` / cached `state.set_id`) and call `research_index.scoped_pipeline_state(repo_root, research_root, set_ids=candidate_sets)` instead of `_ridx._scan_docs(research_root)`.
     - Call `_ridx.cited_by_executed_ids(repo_root, research_root, candidate_ids=candidate_todo_ids)` (which `rldyof` backs with indexed `research_citations`).
   - Update `_run_with_scan_once`:
     - Choose DB-first interactive path when `not check` and `_is_metadata_v2_repo(repo_root, records_root)`:
       1. When `selectors_arg` is set, compute `resolved_selectors = _sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, selectors_arg)` once BEFORE scanning items.
       2. Run `_scan_db_first(...)` to load matched items and drift from SQLite with zero full-corpus disk walks.
       3. Compute `selector_match_facts` directly from `resolved_selectors` + matched items/drift (without calling a second full `scan(repo_root)` when `--types` is also supplied: `resolved_selectors` already spans all record types in SQLite!).
       4. Apply excluded-tree explanation, unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), and metadata filters (`status`, `status_not`, `priority`, `blocking`, `readiness`, `run_status`).
       5. Run `_reclassify_stale_research(repo_root, items)` ONLY on the surviving matched items (must run before visibility partitioning and status/class checks because it can reclassify `todo` research from `READY` to `PARKED`, or run immediately before `--status`/`--open-questions` when research items are present).
       6. Decide which rows need body metrics:
          - If `open_questions_filter` or `"oqs" in order_keys` or `"rqs" in order_keys` or `ctx.is_agent` or `ctx.is_json` or `fmt == "json"`, enrich all surviving `items` via `_enrich_body_metrics` (still zero Markdown opens on warm cache!).
          - Otherwise (human board or list modes), compute visible rows (`_is_item_visible(it, show_all=effective_show_all, directly_named=directly_named)`) and enrich ONLY those visible rows (skipping hidden `done`/`parked` rows completely!).
       7. Run `plan_readiness.review_staleness_index` ONLY on surviving matched plans in `("reviewed", "approved", "auto-approved")` (or visible matched plans on human board, since `review_stale` is only rendered for visible non-terminal plans and all three statuses are non-terminal anyway!).
       8. When colored board rendering needs `id_map` for cross-item dependency display (`all_items_by_id`), resolve only referenced dependency `id6`s from `items` (plus a single tiny `artifact_meta.query(id6s=missing_dep_ids)` lookup if any visible item references a dependency outside the filtered subset) rather than loading all 3,728 items.
     - Keep `--check` and pre-cutover legacy repositories on full `scan(repo_root, type_filters=type_filters)` so every fail-closed contract check runs unchanged.

4. **`agent_workflows/attention.py` full `scan()` optimization without behavioral change (E-04):**
   - Keep `scan(repo_root, type_filters=None)` performing the exact same full-tree file discovery (`iter_scan_files`), unclassified-tree check, uninventoried-tree check, unreadable-file check, duplicate-path check, duplicate-id check, and per-tree drift checks.
   - Replace per-item `artifact_meta.history` / `last_history` calls inside `scan()` with a single `artifact_meta.last_history_batch` call on metadata-v2 repositories, and reuse `artifact_meta.body_metrics_batch` when a tracked file's `(mtime_ns, size)` matches the cached row so even `aw attention --check` avoids redundant Markdown body regex parsing and 7,400 N+1 history queries while still verifying file readability (`stat` / `open` or UTF-8 validation on `--check`).

5. **`tests/test_attention_db_first_perf.py` (proposed new test file, E-05):**
   - Spy on `Path.read_text` and `artifact_core.iter_scan_files` during `attention.run` for a filtered set selector on a metadata-v2 fixture with 50+ unrelated artifacts and hidden `done`/`parked` artifacts: assert 0 `iter_scan_files` walks and 0 unrelated or hidden Markdown reads (and 0 total Markdown reads when `body_metrics` is warm; only visible Markdown reads when `body_metrics` rows are cleared).
   - Spy on `plan_readiness.review_staleness_index` and `research_index.cited_by_executed_ids`: assert `review_staleness_index` receives only the matched candidate plans (never unrelated plans) and `_reclassify_stale_research` does not run or scan unrelated research docs.
   - Parity matrix: assert identical JSON items, board output, count footer (`shown`, `hidden`, `total matched`), degraded items (`ab12cd`-style missing/unknown status), excluded-tree explanations, unresolved-selector exit 2, `--open-questions`, `-o oqs`, `-o depth`, `--types` + selector combinations, and `--check` fail-closed drift findings (unclassified file, uninventoried dir, unreadable file, missing status, duplicate ID) compared with full `scan()`.
   - Live-repository benchmark: when `.aw/state/index.db` exists in this repository, measure warm `aw att metastore` selection, filtering, and enrichment (inside warm `scan_once()`) and assert wall-clock time is `< 50 ms` with zero unrelated Markdown opens.

## Deferred / out of scope (with reason)

- Pushing sibling query commands (`aw find`, `aw find plans`, `aw research find`, `aw ipd board`) onto DB-first SQLite queries and running whole-Set cross-command `< 50 ms` validation.
  - Carrier: iukwg4
- Changing `check_engine.release_gate_warnings` or `graduated_closable_warnings` (already scoped by prerequisite `9pjh3j`).
  - Carrier: 9pjh3j

## Scope check

- Over-scope: Modifying `artifact_meta.py` (`0da2wl`), `plan_readiness.py` or `research_index.py` (`rldyof`), `plans.py`/`plans_index.py`/`cli.py` (`iukwg4`), or any existing test file.
- Under-scope: Skipping `done`/`parked` metadata rows during SQLite selection (which would break the `M done or parked hidden; K total matched` footer count and `--all`), forgetting to enrich `oqs` before `--open-questions` or `-o oqs` / `--format json`, or forgetting to synthesize degraded items for matched invalid/incomplete SQLite rows. All of these are explicitly handled in E-01 through E-05.

## Required tests / validation

Run the new suite plus all existing `attention` and single-owner metadata suites using bare `python3 -m pytest` (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_attention_db_first_perf.py`
2. `python3 -m pytest tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_contract.py tests/test_attention_degraded_item.py tests/test_attention_excluded_tree_selector.py tests/test_attention_lane_detail_bound.py tests/test_attention_output_safety.py tests/test_attention_priority_blocker.py tests/test_attention_stem.py tests/test_attention_superseded_ux.py`
3. `python3 -m pytest tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_attention_selector_perf.py tests/test_check_engine_warnings_perf.py tests/test_metadata_single_owner.py`
4. Capture actual warm timing and file-open counts on this repository for `aw att metastore` (confirming `< 50 ms` selection+filtering and zero unrelated Markdown opens) and paste into `V-05`.
5. Run bare `python3 -m pytest` before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: this plan changes internal execution paths in `agent_workflows/attention.py` while keeping every CLI option, JSON schema version, visibility rule, exit code, and `--check` contract byte-compatible. Update internal docstrings in `agent_workflows/attention.py` for `_scan_db_first`, `_enrich_body_metrics`, and `_reclassify_stale_research`.

## Open questions

None. All contracts for degraded items, excluded trees, `--check` fail-closed drift, visibility footer counts, and single-owner metadata compliance are pinned by existing tests in `tests/test_attention*.py`, `tests/test_readers_attention.py`, and `tests/test_metadata_single_owner.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)(as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction)name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_item_from_state` and `_scan_db_first`, plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention_degraded_item.py tests/test_readers_attention.py` output proving DB-first item construction with zero `iter_scan_files` walks, zero N+1 `artifact_meta.history` calls, and intact degraded-item synthesis.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_enrich_body_metrics`, plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_readers_attention.py` output proving hidden and non-matched Markdown bodies are never read and visible/filter-needed rows populate exact `oqs`, `rqs`, `exec_progress`, `valid_progress`, and fallback detail values from `body_metrics_batch` (or lazy single-file fallback on miss).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_run_with_scan_once` and `_reclassify_stale_research`, plus actual `python3 -m pytest tests/test_attention_db_first_perf.py tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_selector_perf.py` output proving `review_staleness_index` and `_reclassify_stale_research` receive only matched candidates and all selector/visibility/refusal semantics remain unchanged.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `scan()`, plus actual `python3 -m pytest tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_degraded_item.py tests/test_readers_attention.py tests/test_metadata_single_owner.py` output proving full-repository `aw attention --check` and direct `attention.scan()` keep every contract drift rule intact while eliminating N+1 history queries.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_attention_db_first_perf.py` output, actual live-repository warm timing and file-open-count measurement for `aw att metastore` (confirming `< 50 ms` selection+filtering and zero unrelated Markdown opens), and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Prerequisites:** Execution is gated on `executed:rldyof` (which transitively requires `executed:0da2wl`, `executed:s61ic0`, and `executed:9pjh3j`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/attention.py` and `tests/test_attention_db_first_perf.py`. Justify any necessary out-of-fence edit at finalize (`--scope-reason`).
3. **Validation honesty (HARD MUST):** Paste actual test, file-open spy, and timing runner outputs verbatim into every `V-*` `Observed evidence:` field; never claim un-run checks passed.
4. **Path-scoped commits:** Commit only changed files through `aw commit lg94q6 -- <paths>`; never push without an explicit human directive.
5. **Post-gate lifecycle transition:** After every `E-*` is `performed` and every `V-*` is `pass`, finalize via `aw ipd finalize lg94q6 --actor <agent/model> --message "<summary>" --apply`.

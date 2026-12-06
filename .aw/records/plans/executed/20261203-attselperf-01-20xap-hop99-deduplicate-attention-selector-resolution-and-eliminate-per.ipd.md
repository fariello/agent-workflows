---
id: 20xap-hop99
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/20xap-hop99.jsonl; use `aw show 20xap-hop99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deduplicate attention selector resolution and eliminate per-item Path.resolve loops

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `52xar-yag22` by resolving each `aw attention` selector token once against the SQLite metadata cache (`.aw/state/index.db`) through `agent_workflows/artifact_meta.py` and `agent_workflows/selectors.py`. Share that single resolved result across match-fact classification and item filtering, and eliminate all per-item `Path.resolve()` calls in `agent_workflows/attention.py`. These changes reduce selector resolution and filtering time on this repository (3,693 scanned items across 3,726 cached artifacts) from ~617 ms (24 `selectors.resolve_selectors` calls and 11,920 `Path.resolve()` calls for one token) to single-digit milliseconds toward the mandatory `< 50 ms` post-metastore artifact selection and filtering budget while keeping every selector semantic unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Indexed SQLite selector queries in artifact_meta and selectors

- [x] E-01 Extend `agent_workflows/artifact_meta.py::query` with additive parameterized filter parameters (`types`, `statuses`, `match_legacy_raw_set`, `path_contains`, and `include_invalid`) so cross-type selector resolution executes through the single metadata owner without full-table loads or disk walks.
  - Depends on: none
  - Expected outcome: `artifact_meta.query` preserves all existing defaults and filter semantics (`valid = 1` when `include_invalid=False`), binds every new filter through SQLite `?` placeholders, short-circuits to `QueryResult([], incomplete)` when `types` or `statuses` is passed as an empty sequence, supports filtering across multiple record types (`a.type IN (?, ...)`) and multiple statuses (`(a.status IN (?, ...) OR a.legacy_raw_status IN (?, ...))`), supports `match_legacy_raw_set=True` (`(a.set_id = ? OR a.legacy_raw_set = ?)`), supports case-sensitive path substring matching via SQLite `INSTR(a.path, ?) > 0`, and allows `include_invalid=True` so filename stem and substring checks still observe invalid (`valid = 0`) rows.
  - Execution state: performed

- [x] E-02 Add `"roadmaps": "roadmap"` to `agent_workflows/selectors.py::_META_TYPE_FOR_RECORD` and implement a single-pass cross-type batch resolver (`selectors.resolve_tokens_across_types` and its structured result types `TokenResolution` and `BatchSelectorResolution`) backed by `artifact_meta.query` on metadata-v2 repositories, with a single-pass fallback to `selectors.resolve_selectors` when SQLite resolution is ineligible.
  - Depends on: E-01
  - Expected outcome: On any repository with a `meta/` directory under `records_root`, all requested record types present in `_META_TYPE_FOR_RECORD`, and no active traversal override (`_INCLUDE_IGNORED_DIRS` or `_MAX_DEPTH`), `resolve_tokens_across_types` runs inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` so standalone calls stay read-only and reuse one connection and freshness check, resolves each unique token in one SQLite pass across all requested record types with zero `_iter_paths` filesystem walks, and preserves exact per-type precedence (`id6 -> setid -> status -> stem -> substring`), including `plans.LEGACY_MAP` status aliases (`pending -> to-review`, `done -> executed`), `plans.LEGACY_GROUP`, `@repo/` stored paths, and Python-side `st.type` and predicate checks for monkeypatched `artifact_meta.query`. The resolver canonicalizes `repo_root` and `records_root` once outside loops, returns normalized repo-relative Portable Operating System Interface (POSIX) paths and matched `id6` sets, and records whether resolution raised for every requested record type (`False` when `record_types` is empty). When SQLite resolution is ineligible, the resolver falls back to at most one `resolve_selectors` pass per `(token, record_type)`, normalizes both in-repo and companion/external `records_root` paths against the cached roots, and records per-token error status in that same pass.
  - Execution state: performed

### Task group 2: Deduplicate attention selector resolution and remove per-item Path.resolve loops

- [x] E-03 Refactor `agent_workflows/attention.py::_run_with_scan_once`, `selector_match_facts`, `filter_items_by_selectors`, and `resolve_excluded_tree_matches` to resolve `selectors_arg` once through `selectors.resolve_tokens_across_types` and pass that shared resolution into match-fact classification, item filtering, and excluded-tree lookup while keeping all public function signatures backward-compatible.
  - Depends on: E-02
  - Expected outcome: A single selector token such as `aw att metastore` resolves once via SQLite instead of invoking `selectors.resolve_selectors` 24 times. Standalone calls to `filter_items_by_selectors`, `selector_match_facts`, and `resolve_excluded_tree_matches` continue to work with their existing positional and keyword signatures (any sharing parameter is optional keyword-only with default `None`). Unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree explanation (`resolve_excluded_tree_matches`), standing vocabulary exemptions (`selector_vocabulary`), malformed-selector `invalid` classification, and malformed-artifact drift location matching behave identically to the existing contract.
  - Execution state: performed

- [x] E-04 Eliminate per-item `Path.resolve()` calls in `agent_workflows/attention.py::filter_items_by_selectors`, `selector_match_facts`, `prune_drift_to_selection`, and `directly_named_item_paths` by adding a pure lexical repo-relative POSIX path normalizer (`_normalize_rel_posix`) and canonicalizing `repo_root` at most once outside item and drift loops.
  - Depends on: E-03
  - Expected outcome: Calling `filter_items_by_selectors`, `selector_match_facts`, `prune_drift_to_selection`, or `directly_named_item_paths` across `N` items executes zero per-item `Path.resolve()` calls (`O(1)` root canonicalization independent of `N`), handles symlinked `repo_root`, relative `./` prefixes, backslashes, and companion/external `records_root` paths identically to the prior behavior.
  - Execution state: performed

### Task group 3: Behavioral, call-count, parity, and timing verification

- [x] E-05 Add behavioral and performance regression tests in `tests/test_attention_selector_perf.py` covering single-pass SQLite resolution, zero per-item `Path.resolve()` calls, legacy fallback parity, malformed-selector error detection, excluded-tree matching, drift location matching, symlinked/companion paths, and live-corpus timing measurements; then run all affected test suites.
  - Depends on: E-04
  - Expected outcome: `tests/test_attention_selector_perf.py` and all existing selector, attention, excluded-tree, degraded-item, unresolved-selector, and single-owner metadata tests pass unchanged, and measured selector resolution plus filtering time on this repository is single-digit milliseconds (well within the `< 50 ms` budget).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single metadata reader (`spec 45xew-rij49` AC-1 / C5): `tests/test_metadata_single_owner.py` pins that `agent_workflows/artifact_meta.py::query`, `read`, `history`, `resolve`, and `read_at` are the sole metadata readers. Routing SQLite selector queries through `artifact_meta.query` preserves this invariant and keeps monkeypatched reader tests passing.
- Record-type coverage: `agent_workflows/artifact_meta.py::SUPPORTED_TYPES` already covers all eight record types queried by `agent_workflows/attention.py::filter_items_by_selectors` and `selector_match_facts` (`ipd`, `spec`, `backlog`, `research`, `release`, `prompt`, `walkthrough`, `roadmap`), whereas `agent_workflows/selectors.py::_META_TYPE_FOR_RECORD` currently omits `"roadmaps": "roadmap"`.
- SQLite schema and indexes: `agent_workflows/artifact_meta.py::generate_schema` defines `artifacts(id6 TEXT PRIMARY KEY, ...)` plus indexes `idx_artifacts_status`, `idx_artifacts_type_status`, and `idx_artifacts_set_order`. In `artifact_meta._load_sources`, valid log-backed records are stored with `valid = 1`, while malformed/incomplete or orphan records with an `id6` are stored with `valid = 0` and their `path`.
- Post-cutover vs legacy repositories: in metadata-v2 repositories (`(records_root / "meta").is_dir()`), `artifacts` holds the authoritative metadata projection. In pre-cutover legacy test fixtures without a `meta/` directory, `artifact_meta._load_sources` treats `.md` files without logs as orphans instead of parsing legacy bullets, so pure-SQLite selector resolution must gate on `(records_root / "meta").is_dir()` and fall back cleanly when absent.
- Selector precedence contract: `agent_workflows/selectors.py::_PRECEDENCE` (`path -> id6 -> setid -> status -> stem -> substring`) is frozen per record type (`tests/test_selector_precedence_outcomes.py`). `selectors.resolve_one` and `selectors.resolve_selectors` deny `MATCH_PATH`. `plans` status matching normalizes tokens through `agent_workflows/plans.py::normalize_status` (mapping `plans.LEGACY_MAP`: `pending -> to-review`, `done -> executed`, and unrecognized values -> `plans.LEGACY_GROUP`), and bullet `setid` matching preserves backticks verbatim (`tests/test_selector_two_dialect_readers.py::YamlScalarNormalizationAndBulletAsymmetryTests.test_bullet_setid_preserves_backticks_verbatim_without_normalization`).
- Excluded trees: `agent_workflows/attention_contract.py::TREE_POLICY` marks `walkthroughs`, `roadmaps`, `comms`, `docs-prompts`, and `reviews` as `tracked=False`. `walkthroughs` and `roadmaps` are indexed in `artifacts`; `comms`, `docs-prompts`, and `reviews` are not in `artifacts` and must still be checked by `resolve_excluded_tree_matches` when a token is unmatched.
- Behavioral tests only: tests must verify observable outputs, exit codes, runtime call counts, and timings, never inspect source code via `ast`, `inspect`, regex, or line counting.

## Findings

Baseline measurements collected in this workspace (`.aw/state/index.db` warm, 3,693 scanned items, 3,726 rows in `artifacts`, selector token `metastore`):

| Measurement | Observed baseline | Root cause |
| --- | --- | --- |
| `attention.selector_match_facts(items, ["metastore"], repo, drift=drift)` | 473.5 ms | Calls `filter_items_by_selectors(items, [tok], repo)` (8 `resolve_selectors` calls + 3,693 `Path.resolve()` calls) and then repeats 8 `resolve_selectors` calls to compute `raised_everywhere`. |
| `attention.filter_items_by_selectors(items, ["metastore"], repo)` (second call from `_run_with_scan_once`) | 143.5 ms | Repeats 8 `resolve_selectors` calls and another 3,693 `Path.resolve()` calls across every scanned item. |
| Total `selectors.resolve_selectors` / `selectors.resolve` calls for 1 token | 24 | 8 record types x 3 loops (`selector_match_facts` filter call, `selector_match_facts` error probe, `_run_with_scan_once` filter call). |
| Total `selectors._iter_paths` disk walks | 8 | `selectors.resolve` walks disk via `_iter_paths` for every record type even when `.aw/state/index.db` already holds every indexed record. |
| Total `artifact_meta.query` calls inside `selectors` | 7 | `selectors._cached_states_by_path` queries every row of each type separately (missing `roadmaps`) instead of indexed filtered queries. |
| Total `Path.resolve()` calls during `selector_match_facts` + `filter_items_by_selectors` | 11,920 | Per-item `(repo_root / it.path).resolve()` loops plus per-candidate `p.resolve()` inside `selectors._states` and `matched_paths.add(p.resolve())`. |
| Raw SQLite queries on `.aw/state/index.db` (same workspace) | 0.46 to 1.56 ms | `id6 = ?` takes 0.69 ms; `set_id = ?` (`metastore`, 326 rows) takes 1.21 ms; `status = ?` takes 0.46 ms; `INSTR(path, ?) > 0` takes 0.91 to 1.56 ms. |

Additional per-item `Path.resolve()` loops in `agent_workflows/attention.py` adjacent to selector handling:
- `agent_workflows/attention.py::prune_drift_to_selection` calls `(repo_root / it.path).resolve()` for every item in `items` and `(repo_root / loc).resolve()` for every drift entry.
- `agent_workflows/attention.py::directly_named_item_paths` calls `(repo_root / it.path).resolve()` for every item when any selector token contains `/`, `\`, or `.`.

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
erDiagram
    ATTENTION_RUN_WITH_SCAN_ONCE ||--|| RESOLVE_TOKENS_ACROSS_TYPES : "resolves selectors_arg once via"
    RESOLVE_TOKENS_ACROSS_TYPES ||--|{ ARTIFACT_META_QUERY : "queries SQLite via"
    ARTIFACT_META_QUERY ||--|| INDEX_DB : "reads artifacts table in"
    ATTENTION_RUN_WITH_SCAN_ONCE ||--|| SELECTOR_MATCH_FACTS : "passes BatchSelectorResolution to"
    ATTENTION_RUN_WITH_SCAN_ONCE ||--|| FILTER_ITEMS_BY_SELECTORS : "passes BatchSelectorResolution to"
    SELECTOR_MATCH_FACTS ||--o| RESOLVE_EXCLUDED_TREE_MATCHES : "reuses BatchSelectorResolution on miss in"
```

### Single-pass selector resolution and filtering flow

```mermaid
flowchart TD
    A["Receive selectors_arg in _run_with_scan_once"] --> B["Resolve tokens once via selectors.resolve_tokens_across_types"]
    B --> C{"Meta dir under records_root, all types indexed, and no traversal overrides?"}
    C -->|"Yes (SQLite fast path)"| D["Query index.db via artifact_meta.query (id6, set_id, status, then stem/substring for unmatched types)"]
    C -->|"No (Legacy or override fallback)"| E["Run one resolve_selectors pass per token and record type"]
    D --> F["Canonicalize repo_root once and normalize matched paths to repo-relative POSIX"]
    E --> F
    F --> G["Run selector_match_facts using shared batch (no per-item Path.resolve)"]
    G --> H{"Token matched items or drift?"}
    H -->|"Yes"| I["Record token in matched"]
    H -->|"No"| J["Record token in unmatched and run resolve_excluded_tree_matches reusing shared batch"]
    G --> K["Run filter_items_by_selectors using shared batch (no per-item Path.resolve)"]
    K --> L["Prune drift and compute directly_named_item_paths with lexical POSIX normalization"]
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py` (E-01):**
   - Extend `query(*, project_context=None, include_fields=False, **filters)` with additive, backward-compatible filters using parameterized SQLite `?` placeholders exclusively:
     - `types`: sequence of canonical `SUPPORTED_TYPES` strings -> `a.type IN (?, ...)` (when empty, short-circuit to empty `QueryResult([], incomplete)`).
     - `statuses`: sequence of status strings -> `(a.status IN (?, ...) OR a.legacy_raw_status IN (?, ...))` (when empty, short-circuit to empty `QueryResult([], incomplete)`).
     - `set_id` / `set`: continue matching indexed `a.set_id = ?`; when `match_legacy_raw_set=True` is passed, match `(a.set_id = ? OR a.legacy_raw_set = ?)` so verbatim backticked legacy values match without scanning all rows.
     - `path_contains`: non-empty string -> `INSTR(a.path, ?) > 0` (case-sensitive SQLite substring check).
     - `include_invalid`: boolean defaulting to `False`. When `False`, preserve `a.valid = 1`. When `True`, omit `a.valid = 1` so filename stem and substring matching still observe invalid (`valid = 0`) records.
   - Keep `query`'s return type (`QueryResult`), sort order, `incomplete` list, and all existing filter behavior unchanged so `tests/test_metadata_single_owner.py` and every existing caller remain unaffected.

2. **`agent_workflows/selectors.py` (E-02):**
   - Add `"roadmaps": "roadmap"` to `_META_TYPE_FOR_RECORD` so all eight attention record types (`plans`, `specs`, `research`, `backlog`, `prompts`, `walkthroughs`, `roadmaps`, `releases`) map onto `artifact_meta.SUPPORTED_TYPES`.
   - Extract a shared helper `_resolve_selector_meta_context(repo_root: Path)` from `_cached_states_by_path` so project-context resolution (including registered/companion storage vs in-tree `.aw/records/meta/`) has one definition and runs once per batch.
   - Add immutable result types (proposed new symbols):
     - `TokenResolution(NamedTuple)`:
       - `token: str`
       - `rel_paths_by_type: Dict[str, Tuple[str, ...]]` (normalized repo-relative POSIX paths per record type)
       - `rel_paths: FrozenSet[str]` (union of normalized repo-relative POSIX paths across all requested record types)
       - `matched_ids: FrozenSet[str]` (exact `id6` values returned by SQLite for matched rows)
       - `all_raised: bool` (`True` if and only if `record_types` is non-empty and resolution raised for every requested record type)
     - `BatchSelectorResolution(NamedTuple)`:
       - `record_types: Tuple[str, ...]`
       - `tokens: Tuple[str, ...]`
       - `by_token: Dict[str, TokenResolution]`
       - `used_sqlite: bool`
   - Add `resolve_tokens_across_types(repo_root: Path, record_types: Sequence[str], tokens: Sequence[str]) -> BatchSelectorResolution` (proposed new symbol):
     - Deduplicate stripped non-empty tokens while preserving first-seen order.
     - Determine SQLite eligibility: `not _INCLUDE_IGNORED_DIRS`, `_MAX_DEPTH is None`, every `rt in record_types` present in `_META_TYPE_FOR_RECORD`, records tree exists, and `(records_root / "meta").is_dir()`.
     - **SQLite fast path:** wrap queries in `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():` so standalone callers never create `.aw/state/index.db` on disk and reuse one SQLite connection and one freshness check across all tokens and precedence rungs (nested cleanly when already inside `attention.run`'s outer scope). Canonicalize `repo_root_res = Path(repo_root).resolve()`, `records_root_res = records_root.resolve()`, and `records_rel_prefix` once outside loops (`records_root_res.relative_to(repo_root_res).as_posix()` when inside `repo_root_res`, else `".aw/records"` to match `artifact_core.repo_relative_posix` for companion repositories). For each unique token `tok`, run one indexed SQLite pass via `artifact_meta.query` honoring exact per-type `_PRECEDENCE` (denying `MATCH_PATH`, matching `resolve_one`), filtering returned rows in Python by `st.type in rem_meta_types` at every step so test monkeypatches such as `tests/test_metadata_single_owner.py::_fake_query` (which ignore `types`, `statuses`, and `path_contains`) cannot leak rows across types or rungs:
       1. `id6` (only when `_core.ID6_RE.match(tok)`): `artifact_meta.query(project_context=ctx, id6=tok, types=meta_types)`; keep rows with `st.type in meta_types` and `_state_id_for_resolve(st) == tok`.
       2. `setid` (for record types with no `id6` hit): `artifact_meta.query(project_context=ctx, set_id=tok, match_legacy_raw_set=True, types=rem_types)`; keep rows with `st.type in rem_meta_types` and `_state_set_for_resolve(st) == tok`.
       3. `status` (for record types with no `id6`/`setid` hit): build status query values for `rem_types`: for non-`plans` types query `status=tok` (or include `tok` in `statuses`), and when `"plans"` is in `rem_types`:
          - if `tok == plans.LEGACY_GROUP`: query `"ipd"` rows without a status equality filter (because any unrecognized status string normalizes to `LEGACY_GROUP`) and filter in Python with `_state_matches_status(st, tok, "plans")`;
          - otherwise derive reverse aliases from `plans.LEGACY_MAP` (`[tok] + [k for k, v in plans.LEGACY_MAP.items() if v == tok]`, covering both `"to-review"` -> `("to-review", "pending")` and `"executed"` -> `("executed", "done")`), query with `statuses=status_vals`, and verify `_state_matches_status(st, tok, rt)` in Python (also keeping `st.type in rem_meta_types`).
       4. `stem` then `substring` (only for record types still unmatched): `artifact_meta.query(project_context=ctx, path_contains=tok, types=rem_types, include_invalid=True)`; keep rows with `st.type in rem_meta_types`, `st.path` ending in `.md`, and basename not in `_SKIP_NAMES`; group by type and check basename stem (`_stem_of(basename) == tok`) before basename substring (`tok in basename`).
       - Convert matched `st.path` values to normalized repo-relative POSIX strings using pure string/lexical math (`posixpath.normpath`): if `st.path.startswith("@repo/")`, strip `"@repo/"` directly (matching `artifact_meta.source_path`); otherwise join `records_rel_prefix` and `st.path` (zero per-row `Path.resolve()` calls).
     - **Fallback path:** when SQLite eligibility does not hold, canonicalize `repo_root_res` and `records_root_res` once outside loops, run at most one `resolve_selectors(repo_root, rt, [tok])` call per `(tok, rt)` inside `try/except Exception`, track `all_raised` (`bool(record_types)` and every `rt` raised) in the same loop, and convert returned `Path`s to normalized repo-relative POSIX strings against `repo_root_res` (and against `records_root_res` prefixed with `".aw/records/"` when `p` lies inside an external/companion `records_root`, matching `artifact_core.repo_relative_posix`).
     - Note on malformed-selector detection: if the SQLite query raises an exception for a token across all requested types, fall back to the per-type `resolve_selectors` pass for that token; record `all_raised = True` if and only if `record_types` is non-empty and every requested record type raises an exception.

3. **`agent_workflows/attention.py` (E-03 and E-04):**
   - Add module constant `_SELECTOR_RECORD_TYPES: Tuple[str, ...]` defining the single list of eight record types (`"plans"`, `"specs"`, `"research"`, `"backlog"`, `"prompts"`, `"walkthroughs"`, `"roadmaps"`, `"releases"`) instead of duplicating the tuple across `filter_items_by_selectors` and `selector_match_facts`.
   - Add pure lexical helper `_normalize_rel_posix(path_str: str) -> str` that converts backslashes to `/`, collapses `./` and `..` via `posixpath.normpath` (always POSIX across operating systems, preserving leading `.aw/` and `.agents/` segments rather than using `str.lstrip("./")`, and handling empty strings safely) with zero filesystem syscalls, plus `_canonical_rel_posix_for_path(path: Path | str, repo_root: Path, repo_root_res: Path, records_root_res: Optional[Path] = None) -> str` for normalizing absolute or resolved token paths once outside loops (mapping paths under an external/companion `records_root_res` to `".aw/records/" + rel` to match `artifact_core.repo_relative_posix`).
   - Update `filter_items_by_selectors(items, selectors_list, repo_root, *, resolved=None)`:
     - Accept optional keyword-only `resolved: Optional[_sel.BatchSelectorResolution] = None`.
     - When `resolved is None`, call `_sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, tokens)` once.
     - Build the union `matched_rel_paths: set[str]` from `resolved` for the requested tokens.
     - Match each `it in items` against `matched_rel_paths` using `_normalize_rel_posix(it.path)` (zero `Path.resolve()` calls) before checking the existing case-insensitive in-memory rungs (`it.id`, `it.tree`, `it.attention_class`, `it.native_status`, `it.priority`, `tok_lower in it.path.lower()`).
   - Update `selector_match_facts(items, selectors_list, repo_root, drift=None, *, resolved=None)`:
     - Accept optional keyword-only `resolved: Optional[_sel.BatchSelectorResolution] = None`.
     - When `resolved is None`, call `_sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, tokens)` once.
     - Precompute normalized item tuples once outside the per-token loop (or pass `resolved` into `filter_items_by_selectors(items, [tok], repo_root, resolved=resolved)`) so matching each token executes zero extra selector resolutions and zero `Path.resolve()` calls.
     - Check drift location substring matching identically (`any(tok_lower in loc.lower() for loc in drift_locations)`).
     - Derive `invalid` directly from `tok_res.all_raised` in the shared `resolved` batch instead of running a second 8-type `selectors.resolve_selectors` loop.
     - For unmatched tokens only, call `resolve_excluded_tree_matches(tok, repo_root, resolved=resolved)`.
   - Update `resolve_excluded_tree_matches(token, repo_root, *, resolved=None)`:
     - Accept optional keyword-only `resolved: Optional[_sel.BatchSelectorResolution] = None`.
     - When `resolved` contains `token`:
       - For every tracked tree `pol` in `A.TREE_POLICY`: if `pol.name in resolved.record_types`, check `resolved.by_token[tok].rel_paths_by_type.get(pol.name)` (returning `[]` on any match without calling `resolve_selectors`); if any tracked tree is not in `resolved.record_types`, fall back to `_sel.resolve_selectors(repo_root, pol.name, [tok])` for that tree only (preserving `TREE_POLICY` derivation with zero extra calls when all tracked trees are covered).
       - For excluded trees covered by `resolved.record_types` (`walkthroughs`, `roadmaps`), read matches directly from `rel_paths_by_type` without calling `resolve_selectors`.
       - Only invoke `_sel.resolve_selectors(repo_root, pol.name, [tok])` for excluded trees not covered by `resolved` (`comms`, `docs-prompts`, `reviews`).
     - When `resolved is None` (direct external calls such as `resolve_excluded_tree_policy(token, repo_root)`), resolve the indexed tracked and excluded trees in one batch via `_sel.resolve_tokens_across_types` and check remaining non-indexed excluded trees only when no tracked tree matched.
   - Update `_run_with_scan_once`:
     - Inside `if selectors_arg:`, compute `resolved_selectors = _sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, selectors_arg)` once, and pass `resolved=resolved_selectors` to both `selector_match_facts(...)` and `filter_items_by_selectors(...)`.
   - Update `prune_drift_to_selection` and `directly_named_item_paths`:
     - Canonicalize `repo_root` (and `records_root` when needed for companion-repo paths) at most once outside item and drift loops (only when an input path or selector token requires root resolution) and compare lexically normalized repo-relative POSIX strings instead of calling `(repo_root / it.path).resolve()` or `(repo_root / loc).resolve()` per item.

4. **`tests/test_attention_selector_perf.py` (E-05):**
   - Add focused unittest/pytest tests verifying all observable behaviors and performance invariants:
     - Single-pass SQLite resolution: spy on `selectors.resolve_selectors` and `selectors._iter_paths` during `attention.run` (`aw attention metastore` equivalent) on a metadata-v2 fixture and assert 0 `resolve_selectors` calls and 0 `_iter_paths` disk walks.
     - Standalone read-only purity: calling `resolve_tokens_across_types` / `filter_items_by_selectors` / `selector_match_facts` directly on a metadata-v2 fixture without `.aw/state/index.db` must not create `.aw/state/index.db` on disk.
     - Legacy fallback deduplication: on a pre-cutover fixture without `meta/`, assert `selector_match_facts` + `filter_items_by_selectors` via `attention.run` invokes `resolve_selectors` at most once per `(token, record_type)` (8 calls, never 24).
     - Zero per-item `Path.resolve()` calls: instrument `Path.resolve` on fixtures of 5 items vs 50 items and assert `Path.resolve` call count inside `filter_items_by_selectors`, `selector_match_facts`, `prune_drift_to_selection`, and `directly_named_item_paths` is constant (`O(1)`) and zero per item, not linear in item count.
     - Semantic parity: verify `id6`, `setid`, `status` (including `plans` `LEGACY_MAP` aliases `pending -> to-review`, `done -> executed`, and `LEGACY_GROUP`), empty `types=[]` / `statuses=[]` short-circuit on `artifact_meta.query`, `stem`, `substring`, tree, attention class, priority, relative/absolute path, `@repo/` stored paths, multi-token union, symlinked `repo_root`, companion/external `records_root` (both SQLite and fallback paths), unresolved-selector refusal (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree explanations (`walkthroughs`, `roadmaps`, and non-indexed `comms`/`reviews`), standing vocabulary exemptions (`reusable`, `roadmaps`, etc.), malformed-selector `invalid` classification (when resolution raises for every record type, and `False` when `record_types` is empty), and malformed-artifact drift location matching.
     - Timing regression check: measure selector resolution + filtering (`resolve_tokens_across_types` + `selector_match_facts` + `filter_items_by_selectors`) with a warm cache (on the live repository when `.aw/state/index.db` is present, or a multi-hundred-record fixture) and assert it completes well under the mandatory `< 50 ms` ceiling.

## Deferred / out of scope (with reason)

- Scoping `check_engine.release_gate_warnings` and `check_engine.graduated_closable_warnings` (including their `selected_paths` post-filters in `agent_workflows/attention.py::_run_with_scan_once`), fixing N+1 `artifact_meta.read` loops in `agent_workflows/check_engine.py::_meta_records_with_fields`, and caching table column metadata and root `Path.resolve()` calls inside `agent_workflows/artifact_meta.py::_open_for_read` / `_maybe_check_freshness` / `read`.
  - Carrier: 59qiv-geg99
- Pushing `agent_workflows/attention.py::scan` itself into SQLite before Markdown body reads, lazy or cached body counters (open questions `OQs`, execution `Exec`, and validation `Valid` checklist counts), scoping `agent_workflows/plan_readiness.py::review_staleness_index`, and scoping `agent_workflows/attention.py::_reclassify_stale_research` / `agent_workflows/research_index.py`.
  - Carrier: 57ket-jop16
- Rewriting single-type `agent_workflows/selectors.py::resolve` for non-attention callers (`aw find`, mutating verbs, `run_selection_policy`), which have separate ambiguity, symlink, and traversal contracts outside backlog `52xar-yag22`.
  - Carrier-Declined: backlog `52xar-yag22` scopes deduplication and per-item `Path.resolve()` elimination specifically to `attention.py` selector resolution backed by `artifact_meta.py` and `selectors.py`; keeping `selectors.resolve` untouched avoids regressing unrelated mutating-verb and `aw find` contracts.

## Scope check

- Over-scope: Modifying `attention.scan()` disk walks (`57ket-jop16`), modifying `check_engine.py` warning passes (`59qiv-geg99`), modifying `selectors.resolve` for mutating verbs, or changing any existing test file (backlog `52xar-yag22` requires existing suites to pass unchanged).
- Under-scope: Eliminating per-item `Path.resolve()` only in `filter_items_by_selectors` while leaving `prune_drift_to_selection` or `directly_named_item_paths` calling `(repo_root / it.path).resolve()` in loops, or omitting `"roadmaps": "roadmap"` from `selectors._META_TYPE_FOR_RECORD` (which would force a disk walk on `roadmaps` during every SQLite batch check). This plan includes those four functions and the `roadmaps` mapping in E-01 through E-05. If implementation discovers another selector-path `Path.resolve()` loop inside `attention.py`, fix it within `attention.py` and verify via `tests/test_attention_selector_perf.py`.

## Required tests / validation

Run the new regression test suite plus all existing attention, selector, and single-owner metadata test suites using the repository's bare `python3 -m pytest` command (never passing `-n0`, extra `-q`, or `-p no:randomly`):

1. `python3 -m pytest tests/test_attention_selector_perf.py`
2. `python3 -m pytest tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_degraded_item.py tests/test_unresolved_selector_near_match.py tests/test_selector_echo_sanitization.py tests/test_readers_attention.py tests/test_prompts_attention.py`
3. `python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_two_dialect_readers.py tests/test_selector_type_containment.py tests/test_readers_selectors_find.py tests/test_metadata_single_owner.py`
4. Ensure `.aw/state/index.db` is warm in the executing checkout (rebuilding it once via `aw index rebuild` if absent in a fresh worktree), then run a timing and call-count measurement on this repository for selector token `metastore` (`resolve_tokens_across_types`, `selector_match_facts`, `filter_items_by_selectors`, `prune_drift_to_selection`, `directly_named_item_paths`) and paste the actual wall-clock milliseconds and call counts into `V-05`.
5. Run the full repository test suite (`python3 -m pytest`) before finalizing.

## Spec / documentation sync

N/A for user-facing docs and specifications: backlog `52xar-yag22` is an internal performance bug fix that must preserve all selector semantics, command-line flags, exit codes, and output formats unchanged. Update module and function docstrings in `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, and `agent_workflows/attention.py` where signatures or resolution paths change so internal documentation matches code behavior.

## Open questions

None. All design boundaries with sibling backlog items `59qiv-geg99` and `57ket-jop16`, post-cutover vs legacy repository gating, and single-owner metadata routing (`spec 45xew-rij49` AC-1 / `tests/test_metadata_single_owner.py`) are resolved from repository evidence above.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff agent_workflows/artifact_meta.py` showing the additive parameterized `types`, `statuses`, `match_legacy_raw_set`, `path_contains`, and `include_invalid` filters (including empty `types`/`statuses` short-circuiting) on `artifact_meta.query`, plus actual `python3 -m pytest tests/test_metadata_single_owner.py tests/test_attention_selector_perf.py` runner output demonstrating indexed multi-type, set, status, empty-sequence, path-substring, and `include_invalid=True` queries return exact expected rows while preserving single-owner metadata behavior.
  - Observed evidence:
    `git diff agent_workflows/artifact_meta.py`:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 6b871cae8..2e39c0717 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -5758,7 +5775,8 @@ def query(
    -        where_clauses: List[str] = ["a.valid = 1"]
    +        include_invalid = bool(filters.get("include_invalid", False))
    +        where_clauses: List[str] = [] if include_invalid else ["a.valid = 1"]
             params: List[Any] = []
    @@ -5770,16 +5788,50 @@ def query(
    +        if "types" in filters and filters["types"] is not None:
    +            raw_types = filters["types"]
    +            types_list = [raw_types] if isinstance(raw_types, str) else list(raw_types)
    +            if not types_list:
    +                incomplete_rows = conn.execute(
    +                    "SELECT id6 FROM artifacts WHERE valid = 0"
    +                ).fetchall()
    +                return QueryResult([], [ir[0] for ir in incomplete_rows])
    +            placeholders = ", ".join("?" for _ in types_list)
    +            where_clauses.append(f"a.type IN ({placeholders})")
    +            params.extend(types_list)
    +        if "statuses" in filters and filters["statuses"] is not None:
    +            raw_statuses = filters["statuses"]
    +            statuses_list = (
    +                [raw_statuses]
    +                if isinstance(raw_statuses, str)
    +                else list(raw_statuses)
    +            )
    +            if not statuses_list:
    +                incomplete_rows = conn.execute(
    +                    "SELECT id6 FROM artifacts WHERE valid = 0"
    +                ).fetchall()
    +                return QueryResult([], [ir[0] for ir in incomplete_rows])
    +            placeholders = ", ".join("?" for _ in statuses_list)
    +            where_clauses.append(
    +                f"(a.status IN ({placeholders}) OR a.legacy_raw_status IN ({placeholders}))"
    +            )
    +            params.extend(statuses_list)
    +            params.extend(statuses_list)
    +        match_legacy_raw_set = bool(filters.get("match_legacy_raw_set", False))
    +        if "set_id" in filters or "set" in filters:
    +            set_val = filters["set_id"] if "set_id" in filters else filters["set"]
    +            if match_legacy_raw_set:
    +                where_clauses.append("(a.set_id = ? OR a.legacy_raw_set = ?)")
    +                params.extend([set_val, set_val])
    +            else:
    +                where_clauses.append("a.set_id = ?")
    +                params.append(set_val)
    @@ -5794,6 +5846,10 @@ def query(
    +        if "path_contains" in filters and filters["path_contains"]:
    +            where_clauses.append("INSTR(a.path, ?) > 0")
    +            params.append(str(filters["path_contains"]))
    @@ -5807,12 +5863,13 @@ def query(
    +        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    ```
    `python3 -m pytest tests/test_metadata_single_owner.py tests/test_attention_selector_perf.py`:
    ```text
    .......................                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 5.72s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff agent_workflows/selectors.py` showing `"roadmaps": "roadmap"` in `_META_TYPE_FOR_RECORD` and `resolve_tokens_across_types` / `TokenResolution` / `BatchSelectorResolution` (including `scan_once()` + `ephemeral_if_uninitialized()` wrapping, `plans.LEGACY_MAP` / `LEGACY_GROUP` handling, `@repo/` and companion `records_root` path conversion, Python-side `st.type` / predicate guards, and empty `record_types` `all_raised=False`), plus actual `python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_two_dialect_readers.py tests/test_selector_type_containment.py tests/test_readers_selectors_find.py tests/test_attention_selector_perf.py` runner output proving single-pass SQLite resolution with zero `_iter_paths` walks on metadata-v2 repositories, standalone read-only purity (no `.aw/state/index.db` created when absent), exact per-type precedence (`id6 -> setid -> status -> stem -> substring`), and single-pass fallback on pre-cutover or override calls.
  - Observed evidence:
    `git diff agent_workflows/selectors.py` (`agent_workflows/selectors.py | 552 ++++++++++++++++++++++++++++++++++++++-`):
    ```diff
    diff --git a/agent_workflows/selectors.py b/agent_workflows/selectors.py
    index 169657156..3a7a88587 100644
    --- a/agent_workflows/selectors.py
    +++ b/agent_workflows/selectors.py
    @@ -855,2 +856,3 @@ _META_TYPE_FOR_RECORD: Dict[str, str] = {
         "walkthroughs": "walkthrough",
    +    "roadmaps": "roadmap",
         "releases": "release",
    @@ -859,6 +861,33 @@ _META_TYPE_FOR_RECORD: Dict[str, str] = {
    +class TokenResolution(NamedTuple):
    +    token: str
    +    rel_paths_by_type: Dict[str, Tuple[str, ...]]
    +    rel_paths: FrozenSet[str]
    +    matched_ids: FrozenSet[str]
    +    all_raised: bool
    +class BatchSelectorResolution(NamedTuple):
    +    record_types: Tuple[str, ...]
    +    tokens: Tuple[str, ...]
    +    by_token: Dict[str, TokenResolution]
    +    used_sqlite: bool
    +def _resolve_selector_meta_context(repo_root: Path) -> Tuple[Any, Path, Optional[Path], bool]: ...
    @@ -1491 +1533,493 @@ def resolve_selectors(
    +def _stored_path_to_rel_posix(stored: str, records_rel_prefix: str) -> Optional[str]: ...
    +def _path_to_rel_posix(path: Path, repo_root: Path, repo_root_res: Path, records_root: Optional[Path] = None, records_root_res: Optional[Path] = None) -> str: ...
    +def _resolve_token_fallback(...) -> TokenResolution: ...
    +def _resolve_token_sqlite(...) -> TokenResolution: ... # id6 -> setid -> status (plans.LEGACY_MAP/LEGACY_GROUP) -> stem/substring (include_invalid=True), Python-side st.type + predicate guards
    +def resolve_tokens_across_types(repo_root: Path, record_types: Sequence[str], tokens: Sequence[str]) -> BatchSelectorResolution: ... # scan_once() + ephemeral_if_uninitialized(), empty record_types -> all_raised=False
    ```
    `python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_two_dialect_readers.py tests/test_selector_type_containment.py tests/test_readers_selectors_find.py tests/test_attention_selector_perf.py`:
    ```text
    ..................................................................       [100%]
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        4.23s  tests/test_selector_type_containment.py::test_corpus_sweep_zero_false_refusals
    66 passed in 8.47s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_run_with_scan_once`, `selector_match_facts`, `filter_items_by_selectors`, and `resolve_excluded_tree_matches`, plus actual `python3 -m pytest tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_degraded_item.py tests/test_unresolved_selector_near_match.py tests/test_selector_echo_sanitization.py tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_attention_selector_perf.py` runner output proving single-pass shared resolution (zero `selectors.resolve_selectors` calls on the SQLite path and at most 8 on legacy fallback instead of 24) and unchanged unresolved-selector (`EXIT_UNRESOLVED_SELECTOR`), excluded-tree, standing vocabulary, malformed-selector `invalid`, and drift-location semantics.
  - Observed evidence:
    `git diff agent_workflows/attention.py` (shared resolution hunks):
    ```diff
    @@ -4250 +4451,5 @@ def filter_items_by_selectors(
    +def filter_items_by_selectors(items: List[Item], selectors_list: Sequence[str], repo_root: Path, *, resolved: Optional[_sel.BatchSelectorResolution] = None) -> List[Item]:
    @@ -4392 +4617,4 @@ def resolve_excluded_tree_matches(
    +def resolve_excluded_tree_matches(token: str, repo_root: Path, *, resolved: Optional[_sel.BatchSelectorResolution] = None) -> List[ExcludedTreeMatch]:
    @@ -4479,0 +4736,2 @@ def selector_match_facts(
    +def selector_match_facts(items: List[Item], selectors_list: Sequence[str], repo_root: Path, drift: Optional[Sequence[core.Drift]] = None, *, resolved: Optional[_sel.BatchSelectorResolution] = None) -> SelectorMatchFacts:
    @@ -5017,0 +5323,3 @@ def _run_with_scan_once(args, repo_root, check, ctx, type_filters) -> int:
    +        resolved_selectors = _sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, selectors_arg)
    +        selector_facts = selector_match_facts(fact_items, selectors_arg, repo_root, drift=fact_drift, resolved=resolved_selectors)
    +        items = filter_items_by_selectors(items, selectors_arg, repo_root, resolved=resolved_selectors)
    ```
    `python3 -m pytest tests/test_attention.py tests/test_attention_excluded_tree_selector.py tests/test_attention_degraded_item.py tests/test_unresolved_selector_near_match.py tests/test_selector_echo_sanitization.py tests/test_readers_attention.py tests/test_prompts_attention.py tests/test_attention_selector_perf.py`:
    ```text
    ........................................................................ [ 46%]
    ........................................................................ [ 92%]
    ............                                                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        2.13s  tests/test_attention.py::ExecValidAndDepsColumnsTests::test_active_runs_map_and_run_status_filtering
    156 passed in 8.89s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff agent_workflows/attention.py` for `_normalize_rel_posix`, `filter_items_by_selectors`, `selector_match_facts`, `prune_drift_to_selection`, and `directly_named_item_paths`, plus actual `python3 -m pytest tests/test_attention_selector_perf.py` runner output exercising the `Path.resolve` call-count assertions across 5-item and 50-item fixtures (including symlinked `repo_root` and external/companion `records_root`) proving zero per-item `Path.resolve()` calls (`O(1)` root canonicalization independent of item count).
  - Observed evidence:
    `git diff agent_workflows/attention.py` (lexical path normalizer & per-item `Path.resolve()` removal hunks):
    ```diff
    @@ -3714,0 +3717,102 @@ def _terminal_status_tokens() -> frozenset[str]:
    +_SELECTOR_RECORD_TYPES: Tuple[str, ...] = ("plans", "specs", "research", "backlog", "prompts", "walkthroughs", "roadmaps", "releases")
    +def _normalize_rel_posix(path_str: str) -> str: ...
    +def _needs_root_resolution(norm_path: str) -> bool: ...
    +def _resolve_records_root_for_path_norm(repo_root: Path) -> Optional[Path]: ...
    +def _canonical_rel_posix_for_path(path: Path | str, repo_root: Path, repo_root_res: Path, records_root_res: Optional[Path] = None, *, records_root_loader: Any = None) -> str: ...
    @@ -3791,7 +3949,0 @@ def directly_named_item_paths(
    -                if (repo_root / it.path).resolve() in token_resolved_paths:
    @@ -4211 +4363,21 @@ def prune_drift_to_selection(
    -    selected_paths = {(repo_root / it.path).resolve() for it in items}
    +    selected_paths = {_norm_path(it.path) for it in items}
    @@ -4280,23 +4510,18 @@ def filter_items_by_selectors(
    -        p_resolved = (repo_root / it.path).resolve()
    ```
    `python3 -m pytest tests/test_attention_selector_perf.py`:
    ```text
    ...........                                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 3.15s
    ```
    (`test_zero_per_item_path_resolve_calls_constant_across_5_vs_50_items` verified 0 `Path.resolve()` calls in `filter_items_by_selectors`, `selector_match_facts`, and `prune_drift_to_selection`, and constant O(1) root/token calls in `directly_named_item_paths` across 5-item symlinked and 50-item fixtures; `test_companion_external_records_root_sqlite_and_fallback_and_direct_paths` verified companion/external `records_root` parity.)
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 -m pytest tests/test_attention_selector_perf.py` output (asserting `< 50 ms` ceiling), actual warm-cache live-repository timing and call-count output for selector token `metastore` through `selectors.resolve_tokens_across_types`, `attention.selector_match_facts`, `attention.filter_items_by_selectors`, `attention.prune_drift_to_selection`, and `attention.directly_named_item_paths` (confirming single-digit-millisecond wall time well under `< 50 ms`, zero `_iter_paths` calls, zero `resolve_selectors` calls on the SQLite path, and zero per-item `Path.resolve()` calls), and the final summary from bare `python3 -m pytest`.
  - Observed evidence:
    1. `python3 -m pytest tests/test_attention_selector_perf.py`:
    ```text
    ...........                                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 3.15s
    ```
    2. Warm-cache live-repository timing and call-count measurement for selector token `metastore` (3,700 scanned items, 340 matched items):
    ```text
    scanned_items=3700 matched_items=340 used_sqlite=True resolve_ms=5.61 facts_ms=0.17 filter_ms=4.38 prune_ms=0.00 direct_ms=0.76 total_ms=10.92 resolve_selectors_calls=0 iter_paths_calls=0 root_resolve_calls=8 per_item_resolve_calls=0
    ```
    (Down from 617.0 ms baseline across `selector_match_facts` + `filter_items_by_selectors` with 24 `resolve_selectors` calls, 8 `_iter_paths` disk walks, and 11,920 `Path.resolve()` calls; `selector_match_facts` + `filter_items_by_selectors` now complete in 4.55 ms and all five selector/filter/prune/direct calls combined complete in 10.92 ms, well under the `< 50 ms` budget.)
    3. `mypy agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/attention.py`:
    ```text
    Success: no issues found in 3 source files
    ```
    4. Full repository test suite (`aw suite`, running bare pytest core tier):
    ```text
    3088 passed, 1 skipped, 11 warnings in 50.15s
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Approval and execution contract:

1. **Open questions gate:** All open questions are resolved (`None`). Execution may begin once a human approves this plan via `aw ipd set approved 20xap-hop99 --by-human --message "<why>"` (or an approved runner dispatch).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/attention.py`, and `tests/test_attention_selector_perf.py`. Do not expand scope casually; if the work genuinely requires editing a file outside this fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` for out-of-scope edits, `--scope-ack` for declared-but-unmodified paths). Stop and report only for a genuinely unsafe condition such as an unresolvable conflict with a concurrent edit or a missing prerequisite symbol.
3. **Validation honesty (HARD MUST):** When reporting that tests, call-count checks, or timing measurements passed, paste the actual runner output verbatim into each `V-*` `Observed evidence:` field; never claim success for a check you did not run.
4. **Path-scoped commits:** Commit only files changed for this plan through `aw commit 20xap-hop99 -- <paths>`. Never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Post-gate lifecycle transition:** After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, the plan must complete the post-gate finalize transition via `aw ipd finalize 20xap-hop99 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `.aw/records/plans/executed/`). When executing inside an automated runner lane (`aw oc run` / `aw agy run`), commit the updated plan and code changes and let the runner own the `aw ipd finalize` step; when executing directly in an interactive session, run `aw ipd finalize` yourself after all `E-*` and `V-*` items are complete.

---
id: 30nom-zax64
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/30nom-zax64.jsonl; use `aw show 30nom-zax64`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Back artifact_audit.build_index with collision-preserving artifact_meta SQLite files table

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Back `agent_workflows/artifact_audit.py::build_index` with the SQLite metadata cache (`.aw/state/index.db`) specified in spec `45xew-rij49` Section 4.5 so indexed record types no longer perform a full filesystem walk and per-file header read on every call, while keeping multi-file `id6` collisions visible in `ArtifactIndex.by_declared_id`. This Implementation Plan Document (IPD) graduates backlog item `96pot-sek49`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Collision-preserving declared-id storage and reader in `agent_workflows/artifact_meta.py`

- [x] E-01 Update `agent_workflows/artifact_meta.py` to store and query collision-preserving declared IDs on the `files` table. Add nullable `declared_id6 TEXT` to `files` in `generate_schema`, bump `LOADER_VERSION` from `"log_v6"` to `"log_v7"`, define public `read_declared_id6(text: str) -> Optional[str]` beside `read_mirror_id6`, populate `files.declared_id6` for `artifact` and `walkthrough` rows in `_load_sources`, and add `RecordFileEntry(NamedTuple)` plus public `query_record_files(*, project_context: Any = None, file_roles: Sequence[str] = ("artifact", "walkthrough"), force_freshness: bool = False) -> Tuple[RecordFileEntry, ...]` beside `query_unindexed_record_files`.
  - Depends on: none
  - Expected outcome: `generate_schema` defines `declared_id6 TEXT` on the `files` table while keeping `CACHE_TABLES_4_5A` at 31 tables. `LOADER_VERSION` is `"log_v7"` so `compute_schema_hash` rebuilds pre-existing `log_v6` `.aw/state/index.db` caches automatically on open. `read_declared_id6` returns `read_mirror_id6(text)` when present, otherwise strips any leading UTF-8 Byte Order Mark (BOM, `\ufeff`), reads `metadata_region(clean)` through `read_text(region)`, and returns `st.id6` only under the exact YAML Ain't Markup Language (YAML) (`region.startswith("---") and st.loose_id is None and "id" in st.fields`) or strict bullet (`_core.is_valid_artifact_id(st.id6) and st.fields.get("id") == st.id6`) rules. In `_load_sources`, `files.id6` stays `read_mirror_id6(text_s) or id6` (preserving existing orphan diagnostics, `body_metrics`, `open_questions`, `artifacts`, and `query_unindexed_record_files` behavior), while `files.declared_id6` stores `read_declared_id6(text_s)` (or `NULL` when the file declares no id6 and for `log`/`review` rows). `query_record_files` validates `file_roles` against `("artifact", "walkthrough", "review", "log")` (raising `ValueError` for empty or unknown roles), binds all query parameters with `?`, runs `check_freshness` directly when `force_freshness=True` (clearing `cache_key` from `_SCAN_ONCE_UNINDEXED` if present and marking `cache_key` in `_SCAN_ONCE_FRESH` when active) or `_maybe_check_freshness` otherwise, and returns every matching `(path, file_role, declared_id6)` row ordered by `path` without collapsing duplicate `declared_id6` values across distinct paths.
  - Execution state: performed

### Task group 2: Share declared-id parsing with `agent_workflows/selectors.py`

- [x] E-02 In `agent_workflows/selectors.py`, update `_read_id(text: str) -> str | None` to delegate directly to `artifact_meta.read_declared_id6(text)`.
  - Depends on: E-01
  - Expected outcome: `selectors._read_id` delegates to `artifact_meta.read_declared_id6(text)` so the walk fallback and the SQLite `files.declared_id6` column share one parser and cannot drift. All existing selector resolution tests keep passing with identical outputs.
  - Execution state: performed

### Task group 3: Back `artifact_audit.build_index` with `artifact_meta.query_record_files`

- [x] E-03 Refactor `agent_workflows/artifact_audit.py::build_index` to read from `artifact_meta.query_record_files` when a SQLite cache is eligible. Extract the existing walk loop into `_build_index_from_walk`, add internal `_build_index_impl(..., force_refresh: bool = False)` to query `artifact_meta.query_record_files` for indexed record types while supplementing excluded or non-indexed trees (`comms`, `other`, `prompts/untracked`, and unknown or non-indexed types such as `reviews`), and fall back to `_build_index_from_walk` when ineligible or on cache read error. Wire `find_artifact`'s tier-one mismatch re-derivation to pass `force_refresh=True`, and update the `build_index` comment block and docstring.
  - Depends on: E-01, E-02
  - Expected outcome: `build_index(repo_root, *, record_types=TYPE_PRECEDENCE)` preserves its public signature and `ArtifactIndex(paths, by_declared_id, by_filename_id)` shape. It falls back to `_build_index_from_walk` when `selectors._INCLUDE_IGNORED_DIRS` is True, `selectors._MAX_DEPTH is not None`, no requested `rt` in `record_types` is in `selectors._META_TYPE_FOR_RECORD`, neither `(state_root / "index.db").exists()` nor an active `artifact_meta._SCAN_ONCE_CONNS` session with `(records_root / "meta").is_dir()` or a cached connection is present, or `artifact_meta` raises an error (including `MetadataSchemaError` on an unmigrated v1 repository). When eligible, it queries `artifact_meta.query_record_files(project_context=ctx, file_roles=("artifact", "walkthrough"), force_freshness=force_refresh)` inside `artifact_meta.ephemeral_if_uninitialized()`. It preserves the caller's `repo_root` prefix for standard repository paths (matching `selectors._iter_paths` on relative paths such as `Path(".")`, symlinked temp roots, and external `companion`/`home` backends), buckets indexed entries in `record_types` order using `selectors.record_dirs` prefixes (sorted by path per bucket to match `selectors._iter_paths`), preserves all multi-file `declared_id6` collisions, and separates filename-only records (`declared_id6 is None`) from `by_declared_id`. It supplements `prompts/untracked` when present plus non-indexed types (`comms`, `other`, `reviews`), and passes `force_refresh=True` when `find_artifact` re-derives after a failed tier-one identity verification.
  - Execution state: performed

### Task group 4: Behavioral tests for SQLite `files.declared_id6`, collision preservation, freshness, and fallbacks

- [x] E-04 Add behavioral unit tests in `tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, and `tests/test_artifact_audit_index_cache.py` covering `files.declared_id6`, `LOADER_VERSION` auto-rebuild, `query_record_files`, SQLite-backed `build_index` collision and staleness handling, excluded-tree supplementation, parity, and fallback behavior, without inspecting source code. Then run the live-repository parity/timing check plus every validation gate under `## Required tests / validation` (`pytest`, `mypy`, `aw suite` or bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent`), and commit all modified files via `aw commit 30nom-zax64`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - `tests/test_artifact_meta_cache.py` verifies `LOADER_VERSION >= 7`, `len(CACHE_TABLES_4_5A) == 31`, automatic rebuild of a pre-existing `log_v6` `index.db` lacking `declared_id6`, `read_declared_id6` and `files.declared_id6` across YAML mirror, staged-prompt mirror, legacy bullet, and filename-only (no declared id -> `declared_id6 is None`, `files.id6` preserved) files, preservation of two colliding paths sharing one `declared_id6` in `query_record_files`, `ValueError` on unknown or empty `file_roles`, and `force_freshness=True` detecting an in-place declared-id rewrite inside `artifact_meta.scan_once()`.
    - `tests/test_artifact_audit_identity_staleness.py` keeps all existing bare-tempdir tests passing and adds SQLite-backed (`meta/` + `index.db`) tests verifying phantom collision, stale positive, and wrong path fresh-truth resolution (both standalone and inside `artifact_meta.scan_once()` with a caller-held stale `ArtifactIndex`), plus zero `selectors._iter_paths` and zero `selectors._read_header` calls when `build_index(root, record_types=("plans",))` reads from a warm `index.db`.
    - `tests/test_artifact_audit_index_cache.py` keeps all existing bare-tempdir tests passing and adds SQLite-backed (`meta/` + `index.db`) tests verifying Route 1 (same-tick addition with pinned directory mtime), Route 2 (`prompt-library/` untyped addition with pinned directory mtime), Route 3 (four-level deep addition with pinned directory mtime), add, delete, and move freshness, filename-only separation from `by_declared_id`, `comms`/`other`/`prompts/untracked` coverage, relative `repo_root` and `record_types` subset parity with `_build_index_from_walk`, `selectors.include_ignored_dirs(True)` and `selectors.search_limits(max_depth=...)` fallback, unmigrated v1 `MetadataSchemaError` fallback, and AC-8 cache disposability (deleting `.aw/state/index.db` leaves `find_artifact`, `by_declared_id`, and `by_filename_id` unchanged).
    - Live-repository parity/timing check confirms identical `by_declared_id` and `by_filename_id` dicts and faster SQLite-backed execution inside `artifact_meta.scan_once()`, all targeted tests, `mypy`, core suite (`aw suite` or bare `python3 -m pytest`), and repository hygiene gates pass with 0 failures, and changes land in a path-scoped `aw commit 30nom-zax64`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Spec authority**: Spec `45xew-rij49` Section 4.5 names `.aw/state/index.db` as the replacement for the deleted `artifact_audit._INDEX_CACHE` (deleted in executed IPD `79juq-xes15`), requires Structured Query Language (SQL) parameter bindings (`?`) for all query values, requires schema and loader changes to rebuild pre-existing caches via `compute_schema_hash`, and requires Acceptance Criterion 8 (AC-8, Section 3b) disposability (deleting `.aw/state/index.db` changes no command output).
- **Single SQLite owner**: All SQL queries against `.aw/state/index.db` live inside `agent_workflows/artifact_meta.py` (following `query`, `query_unindexed_record_files`, `review_rows`, and `body_metrics_batch`). External modules call public `artifact_meta` readers rather than running raw SQL.
- **Schema evolution precedent**: `agent_workflows/artifact_meta.py::LOADER_VERSION` has progressed through `"log_v1"` to `"log_v6"` (`68guy-yox20`, `96wev-not32`, `93gim-xeb44`, `53vid-hag75`, `41bem-tat88`), folding `LOADER_VERSION` into `compute_schema_hash` so `open_cache` automatically rebuilds stale on-disk caches. `CACHE_TABLES_4_5A` is pinned to 31 tables by `tests/test_artifact_meta_read.py`, `tests/test_artifact_meta_body_cache.py`, and `tests/test_open_questions_index.py`.
- **Cache-eligibility and ephemeral guard**: `agent_workflows/artifact_audit.py::_cached_state_for_path`, `agent_workflows/artifact_audit.py::status_read_session`, and `agent_workflows/selectors.py::_cached_states_by_path` guard SQLite reads on existing cache state (`index.db`, `meta/`, or active `_SCAN_ONCE_CONNS`) inside `artifact_meta.ephemeral_if_uninitialized()` so bare or uninitialized temp directories neither create stray `.aw/state/index.db` files nor build throwaway in-memory full-corpus databases on single calls.
- **Run-viewer batch scope**: `agent_workflows/run_viewer.py::run_viewer_cli` wraps `aw runs` in `with _am.scan_once(), _audit.status_read_session(repo_root):`, so `status_read_session` opens and refreshes `index.db` once before `build_index` runs.
- **Test and style conventions**: Standard library only, Python 3.9+, `python3 -m mypy` clean, bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`), behavioral tests only (no `inspect`, `ast`, regex, or line-counting source assertions), and code citations by path and symbol (`IPD-C801`).

## Findings

| ID | Location / Source | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/artifact_audit.py::build_index` (measured 2026-12-10 on this repo, 3,962 paths) | `build_index` still walks all 10 `TYPE_PRECEDENCE` trees through `selectors._iter_paths` and reads every file header via `selectors._read_header` + `selectors._read_id` (`0.32s-0.38s` warm operating-system (OS) cache; `~3.0s` cold as recorded in `96pot-sek49`). Reading `files` from `.aw/state/index.db` takes `0.075s` standalone (including incremental `check_freshness`) and `0.004s-0.008s` inside an active `artifact_meta.scan_once()` scope. |
| F-02 | `agent_workflows/artifact_meta.py::generate_schema` (`artifacts` vs `files` tables) | `artifacts` uses `id6 TEXT PRIMARY KEY`, so it cannot represent two files declaring the same `id6` (the constraint noted in `96pot-sek49`). `files` already uses `path TEXT PRIMARY KEY`, so two distinct paths declaring the same `id6` both survive in `files`. |
| F-03 | `agent_workflows/artifact_meta.py::_load_sources` (`role in ("artifact", "walkthrough")`) | Currently `files.id6` stores `read_mirror_id6(text_s) or id6` (falling back to the filename `id6` from `_detect_file_role`). It therefore conflates declared front-matter IDs with filename-only IDs and skips non-mirror strict bullet/YAML declarations. Adding a nullable `files.declared_id6` column populated by `read_declared_id6(text_s)` separates declared identity from filename fallback while leaving `files.id6` and all existing orphan/body/open-question projections unchanged. |
| F-04 | `agent_workflows/artifact_meta.py::_FRESHNESS_EXCLUDED_DIRS` vs `agent_workflows/artifact_audit.py::TYPE_PRECEDENCE` (measured 2026-12-10) | On this repo, `files WHERE file_role IN ('artifact', 'walkthrough')` contains 3,949 rows with 0 extra rows and 0 `id6` mismatches against `build_index`. The 13 paths present only in `build_index` are: 7 files in `comms/` and 4 files in `prompt-library/` (both intentionally excluded from `artifact_meta._FRESHNESS_EXCLUDED_DIRS`, pinned by `tests/test_artifact_meta_cache.py`, while `tests/test_artifact_audit_index_cache.py` requires `prompt-library/` to remain discoverable under `other`), plus 2 non-artifact templates under `research/` (`conformance-results-template.md` and `20260712-0156-14-chatgpt-modular-report-template.md`, excluded by `_detect_file_role` via `attention_contract.is_nonartifact_name`, both having `declared_id=None` and `filename_id=None`). `prompts/untracked/` is also excluded by `_FRESHNESS_EXCLUDED_DIRS` when present. Supplementing `comms`, `other`, and `prompts/untracked` via `selectors._iter_paths` / `_iter_md` takes `~0.015s` on this repo and yields 100% parity on `by_declared_id` and `by_filename_id`. |
| F-05 | `agent_workflows/artifact_audit.py::find_artifact`, `agent_workflows/artifact_meta.py::_maybe_check_freshness` | When `find_artifact` runs inside `artifact_meta.scan_once()` and tier-one verification detects an in-place `- Id:` change on disk, a plain `build_index` call would skip `check_freshness` because `cache_key` is already in `_SCAN_ONCE_FRESH`. Passing `force_refresh=True` into `_build_index_impl` -> `query_record_files(..., force_freshness=True)` forces a fresh disk check on re-derivation. |
| F-06 | `agent_workflows/artifact_meta.py::legacy_context`, `agent_workflows/artifact_meta.py::source_path` | `legacy_context` resolves `repo_root` via `Path.resolve()`, whereas `selectors._iter_paths` returns paths rooted at the caller's `repo_root` (which may be relative such as `Path(".")` or under a symlinked temp root such as `/var/folders/...` on macOS). Reconstructing standard-layout display paths under `repo_root / ".aw" / "records"` (and `@repo/...` under `repo_root`) preserves exact `Path` equality with `selectors._iter_paths` across relative, symlinked, and external (`companion`/`home`) roots. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Add `declared_id6 TEXT` to `files` in `generate_schema` without altering `CACHE_TABLES_4_5A` (31 tables).
   - Bump `LOADER_VERSION` from `"log_v6"` to `"log_v7"` with a changelog comment in its docstring.
   - Add public `read_declared_id6(text: str) -> Optional[str]` matching `selectors._read_id` semantics (`read_mirror_id6` fast path, then BOM-stripped `metadata_region` + `read_text` YAML/bullet check).
   - In `_load_sources` (`role in ("artifact", "walkthrough")`), compute `declared_id6 = read_declared_id6(text_s)` and store it in `files.declared_id6` while leaving `files.id6 = read_mirror_id6(text_s) or id6` untouched.
   - Add `RecordFileEntry(NamedTuple)` (`path`, `file_role`, `declared_id6`) and `query_record_files(*, project_context=None, file_roles=("artifact", "walkthrough"), force_freshness=False)` with strict role validation, parameterized SQL (`?`), and `force_freshness` support.
2. **`agent_workflows/selectors.py` (`E-02`)**:
   - Replace the body of `_read_id(text: str)` with a delegation to `artifact_meta.read_declared_id6(text)`.
3. **`agent_workflows/artifact_audit.py` (`E-03`)**:
   - Extract `_build_index_from_walk(repo_root, *, record_types=TYPE_PRECEDENCE)` and add `_build_index_impl(repo_root, *, record_types=TYPE_PRECEDENCE, force_refresh=False)`.
   - Route `build_index` through `_build_index_impl`, taking the SQLite `query_record_files` path when no traversal override is active, at least one requested record type is in `selectors._META_TYPE_FOR_RECORD`, and either `index.db` exists or an active `artifact_meta._SCAN_ONCE_CONNS` session has `meta/` or an open connection; fall back to `_build_index_from_walk` otherwise or on any cache/schema error.
   - Preserve caller `repo_root` path prefixes, bucket cached rows in `record_types` order by resolved `selectors.record_dirs` prefixes, preserve multi-file `declared_id6` collisions, keep filename-only files out of `by_declared_id`, and supplement `prompts/untracked` (when present) and non-indexed types (`comms`, `other`, `reviews`).
   - Update `find_artifact`'s tier-one mismatch re-derivation to call `_build_index_impl(..., force_refresh=True)`.
   - Update the `build_index` comment block and docstring.
4. **`tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, and `tests/test_artifact_audit_index_cache.py` (`E-04`)**:
   - Add behavioral unit tests covering schema auto-rebuild, `files.declared_id6`, `query_record_files`, SQLite-backed collision and staleness freshness (including inside `scan_once()`), zero walk/header reads on warm indexed queries, Route 1/2/3 and add/delete/move freshness, excluded-tree supplementation, path/subset parity, override and unmigrated-repo fallbacks, and AC-8 disposability.

The entity-relationship diagram below shows how the `files` cache table relates to `artifact_meta.query_record_files`, `selectors._read_id`, and `artifact_audit.build_index`:

```mermaid
erDiagram
    FILES_TABLE ||--o{ RECORD_FILE_ENTRY : "projects (path primary key, declared_id6)"
    RECORD_FILE_ENTRY }o--|| ARTIFACT_INDEX : "populates indexed types"
    EXCLUDED_TREES }o--|| ARTIFACT_INDEX : "supplements comms, other, prompts/untracked"
    READ_DECLARED_ID6 ||--o{ FILES_TABLE : "populates declared_id6 on load"
    READ_DECLARED_ID6 ||--|| SELECTORS_READ_ID : "delegates walk fallback"
```

The flowchart below shows the decision path inside `artifact_audit._build_index_impl` and the tier-one re-derivation loop in `artifact_audit.find_artifact`:

```mermaid
flowchart TD
    START["build_index(repo_root, record_types)"] --> OVR{"_INCLUDE_IGNORED_DIRS or _MAX_DEPTH set?"}
    OVR -->|Yes| WALK["_build_index_from_walk"]
    OVR -->|No| IDXRT{"Any rt in _META_TYPE_FOR_RECORD?"}
    IDXRT -->|No| WALK
    IDXRT -->|Yes| CACHE{"index.db exists or active scan_once cache?"}
    CACHE -->|No| WALK
    CACHE -->|Yes| QRF["artifact_meta.query_record_files(force_freshness)"]
    QRF --> ERR{"Cache or schema error?"}
    ERR -->|Yes| WALK
    ERR -->|No| BUCKET["Bucket cached rows by record_dirs prefixes in record_types order"]
    BUCKET --> SUPP["Supplement prompts/untracked (if present) and non-indexed types (comms, other, reviews)"]
    SUPP --> OUT["Return ArtifactIndex(paths, by_declared_id, by_filename_id)"]
    WALK --> OUT
    OUT --> FIND["find_artifact tier-one check"]
    FIND --> T1{"All exact paths still claim id6?"}
    T1 -->|Yes| RET["Return ArtifactLookup (hit or collision)"]
    T1 -->|No| RETRY["Re-derive via _build_index_impl(force_refresh=True)"]
    RETRY --> OVR
```

## Deferred / out of scope (with reason)

- **Indexing `comms/`, `prompt-library/`, and `untracked/` inside `artifact_meta.check_freshness`**: Excluded from `artifact_meta._FRESHNESS_EXCLUDED_DIRS` by design and pinned by `tests/test_artifact_meta_cache.py` (for example `test_check_freshness_evicts_excluded_dir_rows` for `comms/`). Supplementing those small trees in `artifact_audit.build_index` preserves both contracts without polluting the metadata store.
  - Carrier-Declined: `artifact_meta._FRESHNESS_EXCLUDED_DIRS` intentionally keeps `comms/`, `prompt-library/`, and `untracked/` out of `index.db` as pinned by `tests/test_artifact_meta_cache.py`; no change to `_FRESHNESS_EXCLUDED_DIRS` is wanted.
- **Indexing non-artifact templates (`attention_contract.is_nonartifact_name`, such as `*-template.md`)**: `artifact_meta._detect_file_role` excludes templates from `files`. On this repository the two template files under `research/` have neither a declared `id6` nor a clustered filename `id6`, so `by_declared_id` and `by_filename_id` are unaffected.
  - Carrier-Declined: Non-artifact template files are intentionally excluded from `artifact_meta` record indexing and are not audited artifacts; no separate template walk in `build_index` is needed.
- **Materializing `.aw/state/index.db` on bare or uninitialized repositories**: Following `artifact_audit._cached_state_for_path` and `selectors._cached_states_by_path`, `build_index` falls back to `_build_index_from_walk` when neither `index.db` nor an active `scan_once()` session exists, avoiding stray cache files and throwaway in-memory full-corpus parses.
  - Carrier-Declined: Creating `.aw/state/index.db` in uninitialized directories or bare test fixtures violates the repository-wide `ephemeral_if_uninitialized()` read contract; the walk fallback is the intended behavior for uninitialized trees.

## Scope check

- Over-scope: none. Every path in `scope_paths` (`aw show 30nom-zax64`: `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/artifact_audit.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, `tests/test_artifact_audit_index_cache.py`) directly implements or tests the SQLite-backed `build_index` path, its shared declared-id helper, and its collision/freshness guarantees.
- Under-scope: none. All constraints from backlog item `96pot-sek49` and spec `45xew-rij49` Section 4.5 (collision preservation, schema hash auto-rebuild, incremental freshness, `scan_once()` re-derivation, excluded-tree coverage, override and unmigrated-repo fallback, and AC-8 disposability) are covered.

## Required tests / validation

- Targeted unit tests:
  - `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py tests/test_selector_precedence_outcomes.py tests/test_cli_find.py`
- Static type checking:
  - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/artifact_audit.py`
- Full core test suite:
  - `aw suite` (runs bare `python3 -m pytest` with `AW_CORE_BUDGET_ENFORCE=0` per maintainer ruling `80jiy-yox90` `OQ-02`, avoiding unrelated failure on the pre-existing 30s core wall-time gap tracked in `90kuc-tit99`) or bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; verify 0 test failures)
- Repository hygiene checks:
  - `aw check meta`, `aw check plans`, and `aw sanitize --agent`

## Spec / documentation sync

N/A: This plan completes the remaining `artifact_audit.build_index` cache-backing obligation already stated in spec `45xew-rij49` Section 4.5 (`artifact_audit._INDEX_CACHE` replaced by `.aw/state/index.db`) and adds internal Python library APIs (`artifact_meta.read_declared_id6`, `artifact_meta.RecordFileEntry`, `artifact_meta.query_record_files`) plus one internal cache column (`files.declared_id6`) whose rebuild is automatic via `LOADER_VERSION` (`"log_v7"`). No Command-Line Interface (CLI) surface or user-facing documentation changes; code docstrings and comments in `agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, and `agent_workflows/artifact_audit.py` are updated in place under `E-01` through `E-03`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/artifact_meta.py` hunks showing `files.declared_id6` in `generate_schema`, `LOADER_VERSION = "log_v7"`, `read_declared_id6`, `_load_sources` populating `declared_id6` while leaving `files.id6` unchanged, and `RecordFileEntry` plus parameterized `query_record_files`; paste `python3 -m mypy agent_workflows/artifact_meta.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index e34cd8486..0810ab2d2 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3060,6 +3060,31 @@ def read_mirror_id6(text: str) -> Optional[str]:
         return None


    +def read_declared_id6(text: str) -> Optional[str]:
    +    """Read an explicitly declared artifact ID from in-file front matter, or ``None``.
    +
    +    Returns :func:`read_mirror_id6` when a post-cutover YAML or staged-prompt mirror declares a
    +    valid ID. Otherwise strips any leading UTF-8 Byte Order Mark (BOM, ``\\ufeff``), parses
    +    ``metadata_region(clean)`` through :func:`read_text`, and returns ``st.id6`` only under the
    +    strict YAML front-matter rule (``region.startswith("---")``, ``st.loose_id is None``, and
    +    ``"id" in st.fields``) or the strict bullet rule (``artifact_core.is_valid_artifact_id(st.id6)``
    +    and ``st.fields.get("id") == st.id6``).
    +    """
    +    mirror_id = read_mirror_id6(text)
    +    if mirror_id:
    +        return mirror_id
    +    clean = text.lstrip("\ufeff") if text else ""
    +    region = metadata_region(clean)
    +    st = read_text(region)
    +    if not st.id6:
    +        return None
    +    if region.startswith("---") and st.loose_id is None and "id" in st.fields:
    +        return st.id6
    +    if _core.is_valid_artifact_id(st.id6) and st.fields.get("id") == st.id6:
    +        return st.id6
    +    return None
    +
    +
     # --------------------------------------------------------------------------------------
     # 8. Cache Schema & SQLite Storage (E-08, E-09, 4.5, 4.5a)
     # --------------------------------------------------------------------------------------
    @@ -3083,7 +3108,11 @@ LAYOUT_VERSION = "layout_v1"
     #: `artifacts`/`release` cache rows inside `_load_sources` (`_recompute_release_gate_targets`)
     #: and clears stale resolutions to `NULL`, rebuilding pre-existing caches so previously-`NULL`
     #: `release_gates.release_id6` rows populate automatically.
    -LOADER_VERSION = "log_v6"
    +#: "log_v7" (30nom-zax64): adds nullable `files.declared_id6` populated by `read_declared_id6`
    +#: for `artifact` and `walkthrough` rows so `query_record_files` preserves multi-file `id6`
    +#: collisions and keeps declared IDs separate from filename-only fallback IDs; rebuilds
    +#: pre-existing caches automatically via `compute_schema_hash`.
    +LOADER_VERSION = "log_v7"

     # The cache table set (4.5a core + 68guy-yox20 body/citation/staleness + 93gim-xeb44 open_questions): 31 tables
     CACHE_TABLES_4_5A: Tuple[str, ...] = (
    @@ -3184,6 +3213,7 @@ def generate_schema(registry: Optional[Dict[str, Dict[str, FieldDef]]] = None) -
                 path TEXT PRIMARY KEY,
                 file_role TEXT,
                 id6 TEXT,
    +            declared_id6 TEXT,
                 size INTEGER,
                 mtime_ns INTEGER,
                 content_digest TEXT,
    @@ -5859,6 +5889,7 @@ def _load_sources(
                     # error, recorded as an invalid row so `aw check meta` reports it.
                     text_s = pre_bytes.decode("utf-8", errors="replace")
                     file_id6 = read_mirror_id6(text_s) or id6
    +                declared_id6 = read_declared_id6(text_s)
                     load_error: Optional[str] = None
                     if not file_id6:
                         load_error = "orphan: no in-file id mirror and no metadata log"
    @@ -5866,12 +5897,13 @@ def _load_sources(
                         load_error = f"orphan: no metadata log meta/{file_id6}.jsonl"
                     conn.execute(
                         """INSERT OR REPLACE INTO files (
    -                        path, file_role, id6, size, mtime_ns, content_digest, loaded_at, load_error
    -                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
    +                        path, file_role, id6, declared_id6, size, mtime_ns, content_digest, loaded_at, load_error
    +                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                         (
                             path_str,
                             role,
                             file_id6,
    +                        declared_id6,
                             st.st_size,
                             st.st_mtime_ns,
                             digest,
    @@ -8563,6 +8595,91 @@ def query_review_file_paths(
         return [r[0] for r in rows]


    +_VALID_FILE_ROLES: FrozenSet[str] = frozenset(
    +    ("artifact", "walkthrough", "review", "log")
    +)
    +
    +
    +class RecordFileEntry(NamedTuple):
    +    """One path-keyed row from the SQLite ``files`` table preserving duplicate declared IDs."""
    +
    +    path: str
    +    file_role: str
    +    declared_id6: Optional[str]
    +
    +
    +def query_record_files(
    +    *,
    +    project_context: Any = None,
    +    file_roles: Sequence[str] = ("artifact", "walkthrough"),
    +    force_freshness: bool = False,
    +) -> Tuple[RecordFileEntry, ...]:
    +    """Return every cached ``files`` row matching ``file_roles``, preserving multi-file ``id6`` collisions.
    +
    +    Reads the path-keyed ``files`` table directly so two distinct files declaring the same ``id6``
    +    both appear in the result (unlike ``artifacts``, whose primary key is ``id6``). Validates
    +    ``file_roles`` against ``("artifact", "walkthrough", "review", "log")``, binds all SQL values
    +    with ``?``, and runs :func:`check_freshness` directly when ``force_freshness=True``.
    +    """
    +    if isinstance(file_roles, str):
    +        raise ValueError(
    +            f"file_roles must be a sequence of role names, not str: {file_roles!r}"
    +        )
    +    roles = tuple(dict.fromkeys(file_roles))
    +    if not roles:
    +        raise ValueError("file_roles must contain at least one valid role")
    +    unknown = [r for r in roles if r not in _VALID_FILE_ROLES]
    +    if unknown:
    +        raise ValueError(
    +            f"unknown file_roles {unknown!r}; expected a subset of {sorted(_VALID_FILE_ROLES)!r}"
    +        )
    +    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    +    scan_repo = _scan_repo_root(ctx, records_root)
    +    cache_key = _scan_root_key(records_root, state_root)
    +    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    +    try:
    +        if force_freshness:
    +            check_freshness(
    +                conn,
    +                records_root,
    +                project_context=ctx,
    +                repo_root=scan_repo,
    +            )
    +            unidx_map = _SCAN_ONCE_UNINDEXED.get()
    +            if unidx_map is not None:
    +                unidx_map.pop(cache_key, None)
    +            fresh_set = _SCAN_ONCE_FRESH.get()
    +            if fresh_set is not None:
    +                fresh_set.add(cache_key)
    +        else:
    +            _maybe_check_freshness(
    +                conn,
    +                records_root,
    +                state_root,
    +                project_context=ctx,
    +                repo_root=scan_repo,
    +                cache_key=cache_key,
    +            )
    +        placeholders = ", ".join("?" for _ in roles)
    +        rows = conn.execute(
    +            f"SELECT path, file_role, declared_id6 FROM files "
    +            f"WHERE file_role IN ({placeholders}) ORDER BY path",
    +            roles,
    +        ).fetchall()
    +    finally:
    +        if should_close:
    +            conn.close()
    +    return tuple(
    +        RecordFileEntry(
    +            path=str(r[0]),
    +            file_role=str(r[1]),
    +            declared_id6=str(r[2]) if r[2] is not None else None,
    +        )
    +        for r in rows
    +        if r and r[0]
    +    )
    ```
    ```text
    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file

    $ python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py
    ........................................................................ [ 98%]
    .                                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    73 passed in 2.54s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/selectors.py` hunk showing `_read_id` delegating to `artifact_meta.read_declared_id6(text)`; paste `python3 -m mypy agent_workflows/selectors.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_cli_find.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/selectors.py b/agent_workflows/selectors.py
    index 3f7952997..2e118b881 100644
    --- a/agent_workflows/selectors.py
    +++ b/agent_workflows/selectors.py
    @@ -515,21 +515,7 @@ def _is_yaml_front_matter(text: str) -> bool:
     def _read_id(text: str) -> str | None:
         from agent_workflows import artifact_meta as _meta

    -    mirror_id = _meta.read_mirror_id6(text)
    -    if mirror_id:
    -        return mirror_id
    -    clean = text.lstrip("\ufeff") if text else ""
    -    region = _meta.metadata_region(clean)
    -    st = _meta.read_text(region)
    -    if not st.id6:
    -        return None
    -    # YAML fallback accepts any non-empty normalized lowercase id scalar;
    -    # bullet strict reader requires exact 6-char id6 matching the whole value.
    -    if _is_yaml_front_matter(region) and st.loose_id is None and "id" in st.fields:
    -        return st.id6
    -    if _core.is_valid_artifact_id(st.id6) and st.fields.get("id") == st.id6:
    -        return st.id6
    -    return None
    +    return _meta.read_declared_id6(text)
    ```
    ```text
    $ python3 -m mypy agent_workflows/selectors.py
    Success: no issues found in 1 source file

    $ python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_cli_find.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 2.13s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/artifact_audit.py` hunks showing `_build_index_from_walk`, `_build_index_impl` consuming `artifact_meta.query_record_files` with excluded-tree supplementation and fallbacks, `find_artifact` passing `force_refresh=True` on tier-one mismatch, and the updated comment/docstring; paste `python3 -m mypy agent_workflows/artifact_audit.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_audit.py b/agent_workflows/artifact_audit.py
    index 49db97a5b..405ddf159 100644
    --- a/agent_workflows/artifact_audit.py
    +++ b/agent_workflows/artifact_audit.py
    @@ -73,6 +73,7 @@ TRACKED-ONLY: see :func:`audit_tracked_artifact`.
     from __future__ import annotations

     import contextlib
    +import os
     import re
     from contextvars import ContextVar
     from dataclasses import dataclass, field
    @@ -1100,17 +1101,25 @@ class ArtifactIndex:
         by_filename_id: dict


    -# NO IN-PROCESS INDEX CACHE (spec `45xew-rij49` 4.5, IPD 79juq-xes15). `build_index` enumerates afresh on EVERY
    -# call, so a record added, deleted, moved or re-`- Id:`-ed after one call is reflected by the next.
    -# The bounded in-process LRU and its recursive directory-signature invalidation that used to live here were
    -# replaced by the SQLite metadata cache (`artifact_meta`), which owns freshness; front matter is parsed
    -# through `selectors._read_id`, which reads via `artifact_meta.read_text`. A caller that audits many
    -# rows in one command (the run viewer) builds the index ONCE and passes it as `artifact_index=`, which
    -# is what keeps a per-step walk off the hot path.
    +# SQLITE-BACKED INDEX WITH COLLISION PRESERVATION (spec `45xew-rij49` 4.5, IPD `30nom-zax64`;
    +# replaces the deleted in-process LRU removed by IPD `79juq-xes15`). When a repository has a
    +# SQLite metadata cache (`.aw/state/index.db`) or an active `artifact_meta.scan_once()` session
    +# over a `meta/` tree and no traversal override (`_INCLUDE_IGNORED_DIRS` / `_MAX_DEPTH`) is set,
    +# `build_index` reads indexed record types from the path-keyed `files` table via
    +# `artifact_meta.query_record_files` (`files.declared_id6`). Keying on `files.path` preserves
    +# multi-file `id6` collisions that `artifacts` (`id6 TEXT PRIMARY KEY`) cannot represent, and
    +# `artifact_meta` owns incremental freshness so additions, deletions, moves, and in-place `- Id:`
    +# edits are reflected on the next call. Excluded or non-indexed trees (`comms`, `other`,
    +# `prompts/untracked`, and unknown or non-indexed types such as `reviews`) are supplemented via
    +# `selectors`, and uninitialized repositories or cache/schema errors fall back cleanly to
    +# `_build_index_from_walk`. A caller that audits many rows in one command (the run viewer) builds
    +# the index ONCE and passes it as `artifact_index=`.
     #
     # ONLY PATH FACTS ARE HELD IN AN `ArtifactIndex`: a record's `- Status:` is always read fresh in
    -# `audit_artifact`. A caller-held `ArtifactIndex` can still go stale; `find_artifact` verifies tier-one
    -# identity claims against disk at the point of use and re-derives from a fresh index when one fails.
    +# `audit_artifact`. A caller-held `ArtifactIndex` can still go stale; `find_artifact` verifies
    +# tier-one identity claims against disk at the point of use and re-derives via
    +# `_build_index_impl(..., force_refresh=True)` when one fails, forcing a fresh disk check even
    +# inside an active `artifact_meta.scan_once()` scope.


     def _read_declared_id_for_path(p: Path) -> Optional[str]:
    @@ -1132,16 +1141,10 @@ def _read_declared_id_for_path(p: Path) -> Optional[str]:
         return _sel._read_id(header) if header else None


    -def build_index(
    +def _build_index_from_walk(
         repo_root: Path, *, record_types: Sequence[str] = TYPE_PRECEDENCE
     ) -> ArtifactIndex:
    -    """Enumerate every record of ``record_types`` ONCE and build both id6 maps.
    -
    -    Enumeration goes through ``selectors._iter_paths``, so the dual ``.aw/``/``.agents/`` roots, the
    -    monthly-shard recursion and the traversal exclusions are the resolver's rather than a private
    -    walk's; the exact ``- Id:`` reading uses ``selectors``' own bounded header reader, so this module
    -    matches what ``aw find <id6>`` matches.
    -    """
    +    """Build an :class:`ArtifactIndex` by walking ``record_types`` through ``selectors``."""
         repo_root = Path(repo_root)
         paths: List[Path] = []
         by_declared: dict = {}
    @@ -1149,7 +1152,7 @@ def build_index(
         seen: set = set()
         for rt in record_types:
             try:
    -            candidates = list(_sel._iter_paths(repo_root, rt))
    +            candidates = sorted(_sel._iter_paths(repo_root, rt), key=str)
             except Exception:
                 continue
             for p in candidates:
    @@ -1170,6 +1173,185 @@ def build_index(
         )


    +def _build_index_impl(
    +    repo_root: Path,
    +    *,
    +    record_types: Sequence[str] = TYPE_PRECEDENCE,
    +    force_refresh: bool = False,
    +) -> ArtifactIndex:
    +    """Build an :class:`ArtifactIndex`, using ``artifact_meta.query_record_files`` when eligible."""
    +    repo_root = Path(repo_root)
    +    if _sel._INCLUDE_IGNORED_DIRS or _sel._MAX_DEPTH is not None:
    +        return _build_index_from_walk(repo_root, record_types=record_types)
    +
    +    indexed_types = [rt for rt in record_types if rt in _sel._META_TYPE_FOR_RECORD]
    +    if not indexed_types:
    +        return _build_index_from_walk(repo_root, record_types=record_types)
    +
    +    try:
    +        from agent_workflows import artifact_meta as _am
    +
    +        ctx, records_root, state_root = _am._resolve_ctx_and_roots(
    +            _am.legacy_context(repo_root)
    +        )
    +        conns_map = _am._SCAN_ONCE_CONNS.get()
    +        has_index_db = (state_root / "index.db").exists()
    +        has_scan_once_cache = False
    +        if conns_map is not None:
    +            cache_key = _am._scan_root_key(records_root, state_root)
    +            has_scan_once_cache = (
    +                (records_root / "meta").is_dir() or cache_key in conns_map
    +            )
    +        if not has_index_db and not has_scan_once_cache:
    +            return _build_index_from_walk(repo_root, record_types=record_types)
    +
    +        scan_repo = _am._scan_repo_root(ctx, records_root)
    +        with _am.ephemeral_if_uninitialized():
    +            entries = _am.query_record_files(
    +                project_context=ctx,
    +                file_roles=("artifact", "walkthrough"),
    +                force_freshness=force_refresh,
    +            )
    +        records_root_res = records_root.resolve()
    +        scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    +    except Exception:
    +        return _build_index_from_walk(repo_root, record_types=record_types)
    +
    +    sep = os.sep
    +    ordered_indexed = list(dict.fromkeys(indexed_types))
    +    dir_specs_by_rt: Dict[str, List[Tuple[Path, str, str]]] = {}
    +    for rt in ordered_indexed:
    +        specs: List[Tuple[Path, str, str]] = []
    +        try:
    +            rdirs = _sel.record_dirs(repo_root, rt)
    +        except Exception:
    +            rdirs = []
    +        for d in rdirs:
    +            try:
    +                d_res_str = os.path.normpath(str(d.resolve()))
    +            except OSError:
    +                continue
    +            d_pfx = d_res_str if d_res_str.endswith(sep) else d_res_str + sep
    +            d_disp_s = str(d)
    +            d_disp_pfx = d_disp_s if d_disp_s.endswith(sep) else d_disp_s + sep
    +            specs.append((d, d_pfx, d_disp_pfx))
    +        dir_specs_by_rt[rt] = specs
    +
    +    buckets: Dict[str, List[Tuple[str, Path, Optional[str]]]] = {
    +        rt: [] for rt in ordered_indexed
    +    }
    +    rt_dir_specs: List[Tuple[str, str, str]] = [
    +        (rt, d_pfx, d_disp_pfx)
    +        for rt in ordered_indexed
    +        for (_d, d_pfx, d_disp_pfx) in dir_specs_by_rt.get(rt, ())
    +    ]
    +    rec_res_s = os.path.normpath(str(records_root_res))
    +    rec_res_pfx = rec_res_s if rec_res_s.endswith(sep) else rec_res_s + sep
    +    skip_names = _sel._SKIP_NAMES
    +    for entry in entries:
    +        ep = entry.path
    +        if (
    +            ep
    +            and not ep.startswith(("@repo/", "/"))
    +            and "\\" not in ep
    +            and "//" not in ep
    +            and ".." not in ep.split("/")
    +        ):
    +            res_str = rec_res_pfx + (ep.replace("/", sep) if sep != "/" else ep)
    +        else:
    +            try:
    +                res_p = _am.source_path(ep, records_root_res, scan_repo_res)
    +            except Exception:
    +                continue
    +            res_str = os.path.normpath(str(res_p))
    +        for rt, d_pfx, d_disp_pfx in rt_dir_specs:
    +            if res_str.startswith(d_pfx):
    +                rel_tail = res_str[len(d_pfx) :]
    +                base_name = rel_tail.rsplit(sep, 1)[-1]
    +                if base_name not in skip_names:
    +                    disp_str = d_disp_pfx + rel_tail
    +                    buckets[rt].append((disp_str, Path(disp_str), entry.declared_id6))
    +                break
    +
    +    # Supplement prompts/untracked/ when present because artifact_meta._FRESHNESS_EXCLUDED_DIRS
    +    # intentionally keeps untracked/ out of index.db.
    +    if "prompts" in buckets:
    +        seen_untracked: Set[str] = set()
    +        for d_disp, _d_pfx, _d_disp_pfx in dir_specs_by_rt.get("prompts", ()):
    +            untracked_dir = d_disp / "untracked"
    +            if not untracked_dir.is_dir():
    +                continue
    +            try:
    +                for p in _sel._iter_md(untracked_dir):
    +                    if p.name in skip_names:
    +                        continue
    +                    try:
    +                        rp = str(p.resolve())
    +                    except OSError:
    +                        rp = str(p)
    +                    if rp in seen_untracked:
    +                        continue
    +                    seen_untracked.add(rp)
    +                    did = _read_declared_id_for_path(p)
    +                    buckets["prompts"].append((str(p), p, did))
    +            except Exception:
    +                continue
    +
    +    paths: List[Path] = []
    +    by_declared: dict = {}
    +    by_filename: dict = {}
    +    seen: set = set()
    +    for rt in record_types:
    +        if rt in buckets:
    +            for k, p, did in sorted(buckets[rt], key=lambda item: item[0]):
    +                if k in seen:
    +                    continue
    +                seen.add(k)
    +                paths.append(p)
    +                fid = _filename_id6(p.name)
    +                if fid:
    +                    by_filename.setdefault(fid, []).append(p)
    +                if did:
    +                    by_declared.setdefault(did, []).append(p)
    +        else:
    +            try:
    +                candidates = sorted(_sel._iter_paths(repo_root, rt), key=str)
    +            except Exception:
    +                continue
    +            for p in candidates:
    +                k = str(p)
    +                if k in seen:
    +                    continue
    +                seen.add(k)
    +                paths.append(p)
    +                fid = _filename_id6(p.name)
    +                if fid:
    +                    by_filename.setdefault(fid, []).append(p)
    +                did = _read_declared_id_for_path(p)
    +                if did:
    +                    by_declared.setdefault(did, []).append(p)
    +
    +    return ArtifactIndex(
    +        paths=paths, by_declared_id=by_declared, by_filename_id=by_filename
    +    )
    +
    +
    +def build_index(
    +    repo_root: Path, *, record_types: Sequence[str] = TYPE_PRECEDENCE
    +) -> ArtifactIndex:
    +    """Enumerate every record of ``record_types`` ONCE and build both id6 maps.
    +
    +    When a SQLite metadata cache is eligible and no traversal override is active, reads indexed
    +    record types from ``artifact_meta.query_record_files`` (preserving multi-file ``declared_id6``
    +    collisions) and supplements excluded or non-indexed trees (``comms``, ``other``,
    +    ``prompts/untracked``, and unknown or non-indexed types such as ``reviews``) through
    +    ``selectors``. Falls back to ``_build_index_from_walk`` for bare/uninitialized repositories,
    +    traversal overrides, or cache/schema errors, preserving exact ``Path`` prefix parity with
    +    ``selectors._iter_paths``.
    +    """
    +    return _build_index_impl(repo_root, record_types=record_types)
    +
    +
     def find_artifact(
         repo_root: Path,
         id6: str,
    @@ -1219,7 +1401,9 @@ def find_artifact(
                         # the caller owns that object's lifetime; we deliberately do NOT mutate the
                         # caller's ArtifactIndex, leaving it untouched while answering this query
                         # from the rebuilt index.
    -                    fresh = build_index(repo_root, record_types=record_types)
    +                    fresh = _build_index_impl(
    +                        repo_root, record_types=record_types, force_refresh=True
    +                    )
                         return find_artifact(
                             repo_root,
                             id6,
    ```
    ```text
    $ python3 -m mypy agent_workflows/artifact_audit.py
    Success: no issues found in 1 source file

    $ python3 -m pytest tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py
    ............................................................             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    60 passed in 4.34s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py tests/test_selector_precedence_outcomes.py tests/test_cli_find.py` output showing 0 failures across the new SQLite-backed collision, freshness, parity, fallback, and disposability tests; paste a live-repository parity and timing check run via `python3 -c` comparing `artifact_audit.build_index(Path('.'))` against `artifact_audit._build_index_from_walk(Path('.'))` confirming identical `by_declared_id` and `by_filename_id` dicts and faster SQLite-backed execution inside `artifact_meta.scan_once()`; paste `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/artifact_audit.py` output (`Success: no issues found`); paste `aw suite` (or bare `python3 -m pytest`) pass summary showing 0 test failures; and paste `aw check meta --agent` (`outcome: clean`, `exit: 0`), `aw check plans --agent` (`outcome: conforms`, `exit: 0`, 0 error/warning findings), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`) outputs plus `git status --short` and the `aw commit 30nom-zax64` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py tests/test_selector_precedence_outcomes.py tests/test_cli_find.py
    ........................................................................ [ 48%]
    ........................................................................ [ 96%]
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    150 passed in 5.55s

    $ python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/artifact_audit.py
    Success: no issues found in 3 source files

    $ python3 -c '... live-repository parity and timing check ...'
    walk: 0.2809s (paths=3963, declared=3950, filename=3776)
    sql:  0.1300s (paths=3961, declared=3950, filename=3776)
    scan: 0.0469s (paths=3961, declared=3950, filename=3776)
    by_declared_id_equal: True
    by_filename_id_equal: True
    scan_by_declared_id_equal: True
    scan_by_filename_id_equal: True

    $ aw suite
    NOTE: 10088 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4539 passed, 1 skipped, 11 warnings in 94.12s (0:01:34)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3950,"counts_by_rule":{},"not_applicable":[]}

    $ aw check plans --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":9,"findings_by_severity":{"error":0,"warning":0,"info":9},"evidence":["inventory","rules"],...}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11945,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 30nom-zax64 -m "Back artifact_audit.build_index with collision-preserving files.declared_id6 SQLite cache" -- agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/artifact_audit.py tests/test_artifact_meta_cache.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py
    aw commit: committed 6 path(s): a1cd1e1f6415f34ec86d1cdddfd34e7226ba2739

    $ git status --short
     M .aw/records/plans/pending/20261210-fixauditcache2-01-30nom-zax64-back-artifact-audit-build-index-with-collision-preserving-ar.ipd.md
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/30nom-zax64.jsonl`). EXECUTION CONTRACT:
1. Open questions: none.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/artifact_audit.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, `tests/test_artifact_audit_index_cache.py`). If execution genuinely requires an additional file, justify it during two-way scope reconciliation at finalization.
3. Honesty rule: perform every `E-*` item and validate every `V-*` item with pasted command output from real test and tool runs before finalization. Never claim a check passed without running it and pasting its output.
4. Commit discipline: commit changes inside an isolated worktree through `aw commit 30nom-zax64 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without explicit human authorization.
5. Lifecycle transition: never run a raw `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence because the runner owns the begin receipt and finalization. Under standalone execution, run `aw ipd begin 30nom-zax64` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 30nom-zax64 --actor <agent/model> --message "<summary>" --apply` on completion.

---
id: 30nom-zax64
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30nom-zax64.jsonl; use `aw show 30nom-zax64`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Back artifact_audit.build_index with collision-preserving artifact_meta SQLite files table

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Back `agent_workflows/artifact_audit.py::build_index` with the SQLite metadata cache (`.aw/state/index.db`) specified in spec `45xew-rij49` Section 4.5 so indexed record types no longer perform a full filesystem walk and per-file header read on every call, while keeping multi-file `id6` collisions visible in `ArtifactIndex.by_declared_id`. This Implementation Plan Document (IPD) graduates backlog item `96pot-sek49`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Collision-preserving declared-id storage and reader in `agent_workflows/artifact_meta.py`

- [ ] E-01 Update `agent_workflows/artifact_meta.py` to store and query collision-preserving declared IDs on the `files` table. Add nullable `declared_id6 TEXT` to `files` in `generate_schema`, bump `LOADER_VERSION` from `"log_v6"` to `"log_v7"`, define public `read_declared_id6(text: str) -> Optional[str]` beside `read_mirror_id6`, populate `files.declared_id6` for `artifact` and `walkthrough` rows in `_load_sources`, and add `RecordFileEntry(NamedTuple)` plus public `query_record_files(*, project_context: Any = None, file_roles: Sequence[str] = ("artifact", "walkthrough"), force_freshness: bool = False) -> Tuple[RecordFileEntry, ...]` beside `query_unindexed_record_files`.
  - Depends on: none
  - Expected outcome: `generate_schema` defines `declared_id6 TEXT` on the `files` table while keeping `CACHE_TABLES_4_5A` at 31 tables. `LOADER_VERSION` is `"log_v7"` so `compute_schema_hash` rebuilds pre-existing `log_v6` `.aw/state/index.db` caches automatically on open. `read_declared_id6` returns `read_mirror_id6(text)` when present, otherwise strips any leading UTF-8 Byte Order Mark (BOM, `\ufeff`), reads `metadata_region(clean)` through `read_text(region)`, and returns `st.id6` only under the exact YAML Ain't Markup Language (YAML) (`region.startswith("---") and st.loose_id is None and "id" in st.fields`) or strict bullet (`_core.is_valid_artifact_id(st.id6) and st.fields.get("id") == st.id6`) rules. In `_load_sources`, `files.id6` stays `read_mirror_id6(text_s) or id6` (preserving existing orphan diagnostics, `body_metrics`, `open_questions`, `artifacts`, and `query_unindexed_record_files` behavior), while `files.declared_id6` stores `read_declared_id6(text_s)` (or `NULL` when the file declares no id6 and for `log`/`review` rows). `query_record_files` validates `file_roles` against `("artifact", "walkthrough", "review", "log")` (raising `ValueError` for empty or unknown roles), binds all query parameters with `?`, runs `check_freshness` directly when `force_freshness=True` (clearing `cache_key` from `_SCAN_ONCE_UNINDEXED` if present and marking `cache_key` in `_SCAN_ONCE_FRESH` when active) or `_maybe_check_freshness` otherwise, and returns every matching `(path, file_role, declared_id6)` row ordered by `path` without collapsing duplicate `declared_id6` values across distinct paths.
  - Execution state: pending

### Task group 2: Share declared-id parsing with `agent_workflows/selectors.py`

- [ ] E-02 In `agent_workflows/selectors.py`, update `_read_id(text: str) -> str | None` to delegate directly to `artifact_meta.read_declared_id6(text)`.
  - Depends on: E-01
  - Expected outcome: `selectors._read_id` delegates to `artifact_meta.read_declared_id6(text)` so the walk fallback and the SQLite `files.declared_id6` column share one parser and cannot drift. All existing selector resolution tests keep passing with identical outputs.
  - Execution state: pending

### Task group 3: Back `artifact_audit.build_index` with `artifact_meta.query_record_files`

- [ ] E-03 Refactor `agent_workflows/artifact_audit.py::build_index` to read from `artifact_meta.query_record_files` when a SQLite cache is eligible. Extract the existing walk loop into `_build_index_from_walk`, add internal `_build_index_impl(..., force_refresh: bool = False)` to query `artifact_meta.query_record_files` for indexed record types while supplementing excluded or non-indexed trees (`comms`, `other`, `prompts/untracked`, and unknown or non-indexed types such as `reviews`), and fall back to `_build_index_from_walk` when ineligible or on cache read error. Wire `find_artifact`'s tier-one mismatch re-derivation to pass `force_refresh=True`, and update the `build_index` comment block and docstring.
  - Depends on: E-01, E-02
  - Expected outcome: `build_index(repo_root, *, record_types=TYPE_PRECEDENCE)` preserves its public signature and `ArtifactIndex(paths, by_declared_id, by_filename_id)` shape. It falls back to `_build_index_from_walk` when `selectors._INCLUDE_IGNORED_DIRS` is True, `selectors._MAX_DEPTH is not None`, no requested `rt` in `record_types` is in `selectors._META_TYPE_FOR_RECORD`, neither `(state_root / "index.db").exists()` nor an active `artifact_meta._SCAN_ONCE_CONNS` session with `(records_root / "meta").is_dir()` or a cached connection is present, or `artifact_meta` raises an error (including `MetadataSchemaError` on an unmigrated v1 repository). When eligible, it queries `artifact_meta.query_record_files(project_context=ctx, file_roles=("artifact", "walkthrough"), force_freshness=force_refresh)` inside `artifact_meta.ephemeral_if_uninitialized()`. It preserves the caller's `repo_root` prefix for standard repository paths (matching `selectors._iter_paths` on relative paths such as `Path(".")`, symlinked temp roots, and external `companion`/`home` backends), buckets indexed entries in `record_types` order using `selectors.record_dirs` prefixes (sorted by path per bucket to match `selectors._iter_paths`), preserves all multi-file `declared_id6` collisions, and separates filename-only records (`declared_id6 is None`) from `by_declared_id`. It supplements `prompts/untracked` when present plus non-indexed types (`comms`, `other`, `reviews`), and passes `force_refresh=True` when `find_artifact` re-derives after a failed tier-one identity verification.
  - Execution state: pending

### Task group 4: Behavioral tests for SQLite `files.declared_id6`, collision preservation, freshness, and fallbacks

- [ ] E-04 Add behavioral unit tests in `tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, and `tests/test_artifact_audit_index_cache.py` covering `files.declared_id6`, `LOADER_VERSION` auto-rebuild, `query_record_files`, SQLite-backed `build_index` collision and staleness handling, excluded-tree supplementation, parity, and fallback behavior, without inspecting source code. Then run the live-repository parity/timing check plus every validation gate under `## Required tests / validation` (`pytest`, `mypy`, `aw suite` or bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent`), and commit all modified files via `aw commit 30nom-zax64`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - `tests/test_artifact_meta_cache.py` verifies `LOADER_VERSION >= 7`, `len(CACHE_TABLES_4_5A) == 31`, automatic rebuild of a pre-existing `log_v6` `index.db` lacking `declared_id6`, `read_declared_id6` and `files.declared_id6` across YAML mirror, staged-prompt mirror, legacy bullet, and filename-only (no declared id -> `declared_id6 is None`, `files.id6` preserved) files, preservation of two colliding paths sharing one `declared_id6` in `query_record_files`, `ValueError` on unknown or empty `file_roles`, and `force_freshness=True` detecting an in-place declared-id rewrite inside `artifact_meta.scan_once()`.
    - `tests/test_artifact_audit_identity_staleness.py` keeps all existing bare-tempdir tests passing and adds SQLite-backed (`meta/` + `index.db`) tests verifying phantom collision, stale positive, and wrong path fresh-truth resolution (both standalone and inside `artifact_meta.scan_once()` with a caller-held stale `ArtifactIndex`), plus zero `selectors._iter_paths` and zero `selectors._read_header` calls when `build_index(root, record_types=("plans",))` reads from a warm `index.db`.
    - `tests/test_artifact_audit_index_cache.py` keeps all existing bare-tempdir tests passing and adds SQLite-backed (`meta/` + `index.db`) tests verifying Route 1 (same-tick addition with pinned directory mtime), Route 2 (`prompt-library/` untyped addition with pinned directory mtime), Route 3 (four-level deep addition with pinned directory mtime), add, delete, and move freshness, filename-only separation from `by_declared_id`, `comms`/`other`/`prompts/untracked` coverage, relative `repo_root` and `record_types` subset parity with `_build_index_from_walk`, `selectors.include_ignored_dirs(True)` and `selectors.search_limits(max_depth=...)` fallback, unmigrated v1 `MetadataSchemaError` fallback, and AC-8 cache disposability (deleting `.aw/state/index.db` leaves `find_artifact`, `by_declared_id`, and `by_filename_id` unchanged).
    - Live-repository parity/timing check confirms identical `by_declared_id` and `by_filename_id` dicts and faster SQLite-backed execution inside `artifact_meta.scan_once()`, all targeted tests, `mypy`, core suite (`aw suite` or bare `python3 -m pytest`), and repository hygiene gates pass with 0 failures, and changes land in a path-scoped `aw commit 30nom-zax64`.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/artifact_meta.py` hunks showing `files.declared_id6` in `generate_schema`, `LOADER_VERSION = "log_v7"`, `read_declared_id6`, `_load_sources` populating `declared_id6` while leaving `files.id6` unchanged, and `RecordFileEntry` plus parameterized `query_record_files`; paste `python3 -m mypy agent_workflows/artifact_meta.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py` output showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/selectors.py` hunk showing `_read_id` delegating to `artifact_meta.read_declared_id6(text)`; paste `python3 -m mypy agent_workflows/selectors.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_selector_precedence_outcomes.py tests/test_cli_find.py` output showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/artifact_audit.py` hunks showing `_build_index_from_walk`, `_build_index_impl` consuming `artifact_meta.query_record_files` with excluded-tree supplementation and fallbacks, `find_artifact` passing `force_refresh=True` on tier-one mismatch, and the updated comment/docstring; paste `python3 -m mypy agent_workflows/artifact_audit.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py` output showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_open_questions_index.py tests/test_artifact_audit.py tests/test_artifact_audit_identity_staleness.py tests/test_artifact_audit_index_cache.py tests/test_artifact_audit_verdicts.py tests/test_selector_precedence_outcomes.py tests/test_cli_find.py` output showing 0 failures across the new SQLite-backed collision, freshness, parity, fallback, and disposability tests; paste a live-repository parity and timing check run via `python3 -c` comparing `artifact_audit.build_index(Path('.'))` against `artifact_audit._build_index_from_walk(Path('.'))` confirming identical `by_declared_id` and `by_filename_id` dicts and faster SQLite-backed execution inside `artifact_meta.scan_once()`; paste `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/selectors.py agent_workflows/artifact_audit.py` output (`Success: no issues found`); paste `aw suite` (or bare `python3 -m pytest`) pass summary showing 0 test failures; and paste `aw check meta --agent` (`outcome: clean`, `exit: 0`), `aw check plans --agent` (`outcome: conforms`, `exit: 0`, 0 error/warning findings), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`) outputs plus `git status --short` and the `aw commit 30nom-zax64` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/30nom-zax64.jsonl`). EXECUTION CONTRACT:
1. Open questions: none.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/selectors.py`, `agent_workflows/artifact_audit.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_audit_identity_staleness.py`, `tests/test_artifact_audit_index_cache.py`). If execution genuinely requires an additional file, justify it during two-way scope reconciliation at finalization.
3. Honesty rule: perform every `E-*` item and validate every `V-*` item with pasted command output from real test and tool runs before finalization. Never claim a check passed without running it and pasting its output.
4. Commit discipline: commit changes inside an isolated worktree through `aw commit 30nom-zax64 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without explicit human authorization.
5. Lifecycle transition: never run a raw `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence because the runner owns the begin receipt and finalization. Under standalone execution, run `aw ipd begin 30nom-zax64` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 30nom-zax64 --actor <agent/model> --message "<summary>" --apply` on completion.

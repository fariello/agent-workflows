---
id: 41bem-tat88
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/41bem-tat88.jsonl; use `aw show 41bem-tat88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix release_gates resolution in artifact_meta cache refresh

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the broken `ReleaseResolution` attribute access in `agent_workflows/artifact_meta.py::check_freshness` that silently leaves `release_gates.release_id6` set to `NULL` in the SQLite metadata cache (`index.db`). This Implementation Plan Document (IPD) implements graduated backlog item `31bed-fub55` by resolving `release_gates.release_id6` directly from the refreshed `artifacts` and `release` cache tables across all loader write and refresh paths, clearing stale resolutions when a target release becomes absent or ambiguous, and bumping `LOADER_VERSION` so existing caches rebuild automatically.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Replace broken release_gates resolution in artifact_meta and bump LOADER_VERSION

- [x] E-01 In `agent_workflows/artifact_meta.py`, add helper `_recompute_release_gate_targets(conn: sqlite3.Connection) -> None` that resolves every distinct `release_raw` in `release_gates` against valid release rows (`type = 'release' AND valid = 1`) in `artifacts` left-joined with `release`, call it at the end of `_load_sources` inside the active `with conn:` transaction, remove the broken `_releases.resolve_release_outcome(records_root.parent, "next")` `try`/`except Exception: pass` block from `check_freshness` (`_apply_refresh_writes`), and bump `LOADER_VERSION` from `"log_v5"` to `"log_v6"` with an explanatory version comment.
  - Depends on: none
  - Expected outcome: `_load_sources` atomically resolves `release_gates.release_id6` for `'next'`, explicit release `id6` values, and unique release `version` values, and clears `release_id6` to `NULL` when a target is absent, invalid, or ambiguous; `check_freshness` no longer accesses `.status` or `.candidates` on `ReleaseResolution` and no longer swallows exceptions with `except Exception: pass`; `LOADER_VERSION` equals `"log_v6"`; `python3 -m ruff check --select F agent_workflows/artifact_meta.py` and `python3 -m mypy agent_workflows/artifact_meta.py` both exit `0`.
  - Execution state: performed

### Task group 2: Update the LOADER_VERSION assertion and add behavioral regression tests

- [x] E-02 In `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5`, replace the exact equality check `assert meta.LOADER_VERSION == "log_v5"` with the monotonicity check `assert meta.LOADER_VERSION.startswith("log_v")` and `assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 5`, matching the existing `log_v2`, `log_v3`, and `log_v4` rebuild tests.
  - Depends on: E-01
  - Expected outcome: `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5` passes under `LOADER_VERSION = "log_v6"` while continuing to verify that a `log_v4`-stamped cache rebuilds cleanly with the three-column `reviews` primary key.
  - Execution state: performed

- [x] E-03 In `tests/test_artifact_meta_cache.py`, add behavioral regression tests covering `release_gates.release_id6` resolution during `check_freshness`, `create`, and `append`: (a) `next` with one `planned` release in both a standard `.aw/records` repository layout and an isolated custom `records_root` layout; (b) `next` with zero `planned` releases (`NULL`) and clearing `release_id6` to `NULL` when the sole `planned` release transitions to `shipped` or is deleted while gated artifact logs remain unchanged; (c) `next` with two `planned` releases (`NULL` for ambiguity) and re-resolving to the remaining release once one transitions to `shipped`; (d) `next` succession from planned release A to planned release B without modifying gated artifact logs; (e) explicit release `id6` and unique `version` (`2.0.0` / `v2.0.0`) targets alongside unknown `id6`, ambiguous version, and orphan `.release.md` (`valid = 0`) cases returning `NULL`; (f) direct write-path consistency through `artifact_meta.create` and `artifact_meta.append`; and (g) automatic cache rebuild from a `log_v5`-stamped `index.db` with stale `NULL` rows to `log_v6` with populated `release_id6`.
  - Depends on: E-01
  - Expected outcome: Every new behavioral test in `tests/test_artifact_meta_cache.py` passes via `python3 -m pytest tests/test_artifact_meta_cache.py`, asserting only on real SQLite table contents, query outputs, and cache rebuild side effects (zero source-inspection or code-pinning assertions).
  - Execution state: performed

### Task group 3: Verify across static checks, live cache rebuild, test suite, and integrity gates

- [x] E-04 Run static checks (`python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` and `python3 -m mypy agent_workflows/artifact_meta.py`), run targeted pytest suites (`python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_release_sentinel_succession.py tests/test_check_engine_release_gate.py`), verify on a fresh temporary cache built against this repository's `.aw/records` via `open_cache` and `check_freshness` that `release_gates` rows with `release_raw = 'next'` resolve to the execution-time single `planned` release `id6` (re-derived from `artifacts`) and that every `release_raw` matching a valid release `id6` resolves to itself with zero `NULL` rows for those targets, run bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load per open backlog `90kuc-tit99`), and run `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, live `.aw/records` cache probe, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `45xew-rij49` (`artifact-metadata-store.spec.md`) defines the normative contract for `release_gates`:
  - Section 4.3 requires that target-record changes invalidate resolved reference values even when the source artifact log is unchanged, explicitly citing "`Blocks-Release: next` resolving to a different release".
  - Section 4.5a Rule 3 requires each reference table to store `<x>_raw` (the text as written) and `<x>_id6` (the resolved `id6`, or `NULL` if it resolves to nothing).
  - Section 4.5a's table entries specify that `artifacts` rows with `valid = 0` are never returned as state, and that `release_gates` has primary key `(id6, release_raw)` with `release_id6` holding the current resolution after target refresh.
- `agent_workflows/releases.py::ReleaseResolution` is `NamedTuple(outcome: str, paths: List[Path])`. All other callers in the repository (`agent_workflows/releases.py::resolve_release`, `agent_workflows/releases.py::validate_release_sentinel`, and both call sites in `agent_workflows/status_set.py`) read `.outcome` and/or `.paths`. Only `agent_workflows/artifact_meta.py::check_freshness` reads `.status` and `.candidates`.
- `agent_workflows/artifact_meta.py` is the metadata authority and sits below `agent_workflows/releases.py`. Calling `releases.resolve_release_outcome` from inside `artifact_meta.check_freshness` inverts module layering and re-enters `artifact_meta.read` while `check_freshness` holds `_cache_refresh_lock(db_file)` and an open `with conn:` transaction.
- `agent_workflows/artifact_meta.py::LOADER_VERSION` is folded into `compute_schema_hash`. Bumping `LOADER_VERSION` causes `open_cache` to rebuild pre-existing `.aw/state/index.db` files automatically when loader projection behavior changes. Currently `LOADER_VERSION` is `"log_v5"`.
- Searching `tests/` for `LOADER_VERSION` and `log_v` shows that `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5` is the only test pinning `assert meta.LOADER_VERSION == "log_v5"` instead of `>= 5`.
- `agent_workflows/artifact_meta.py` still uses `_releases.RELEASE_STATUSES` in status-transition validation, so the `TYPE_CHECKING`-guarded `from agent_workflows import releases as _releases` import and runtime `_releases = _lazy_module("agent_workflows.releases")` binding must remain in place.
- Bare `python3 -m pytest` is the required test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `ReleaseResolution` attribute mismatch silently swallowed by `except Exception: pass`. | `agent_workflows/artifact_meta.py::check_freshness` (`_apply_refresh_writes`) and `agent_workflows/releases.py::ReleaseResolution` | `check_freshness` reads `rel_outcome.status` and `rel_outcome.candidates`, whereas `ReleaseResolution` defines `outcome: str` and `paths: List[Path]`. Live query on `.aw/state/index.db` confirms `release_gates` holds 1,709 `'next'` rows and 60 `'60zop-sep21'` rows, all with `release_id6 = NULL`, even though `artifacts` has one valid planned release (`60zop-sep21`). | `release_gates.release_id6` is never populated for `'next'`, defeating `idx_release_gates_release_id6` and violating specification `45xew-rij49` Sections 4.3 and 4.5a. |
| `records_root.parent` is the wrong root for `resolve_release_outcome`. | `agent_workflows/artifact_meta.py::check_freshness` (`_apply_refresh_writes`) and `agent_workflows/releases.py::_releases_dir` | Verified via read-only Python probe: for `records_root = <repo>/.aw/records`, `records_root.parent` is `<repo>/.aw`, `project_records_dir(records_root.parent)` resolves to `<repo>/.aw/.aw/records`, and `resolve_release_outcome(records_root.parent, "next")` returns `ReleaseResolution(outcome='absent', paths=[])`. Companion, home, and isolated test `records_root` layouts fail for the same reason. | Fixing only `.status`/`.candidates` without fixing resolution root and strategy would still leave `release_gates.release_id6` as `NULL` in every standard, companion, home, and isolated test layout. |
| Calling `releases.resolve_release_outcome` from `check_freshness` creates re-entrancy under `_cache_refresh_lock`. | `agent_workflows/artifact_meta.py::check_freshness` and `agent_workflows/releases.py::_read_release_state` | `resolve_release_outcome` calls `_read_release_fields_for_path` -> `_read_release_state` -> `artifact_meta.read` while `check_freshness` already holds `_cache_refresh_lock(db_file)` and an active `with conn:` transaction. | Re-entering `artifact_meta` risks cache-lock contention, SQLite lock errors, and redundant full-tree scans on every refresh. |
| Guard `if next_release_id:` leaves stale `release_id6` values behind on absent or ambiguous states. | `agent_workflows/artifact_meta.py::check_freshness` (`_apply_refresh_writes`) | `UPDATE release_gates SET release_id6 = ? WHERE release_raw = 'next'` runs only when `next_release_id` is truthy. | When the sole `planned` release transitions to `shipped` or a second `planned` release is added, existing `release_gates.release_id6` rows remain stale instead of clearing to `NULL`. |
| Non-`next` `release_raw` values and direct `_load_sources` write paths never resolve `release_id6`. | `agent_workflows/artifact_meta.py::replay`, `_load_sources`, `append`, `create`, `repair`, and `_flush_batch_writes_map` | `agent_workflows/artifact_meta.py::replay` writes `release_id6: None` for every `blocks_release` value, and `append`/`create`/`repair`/`_flush_batch_writes_map` call `_load_sources` directly and update `files`, causing a subsequent `check_freshness` call to exit early with `changed_sources == []`. | Explicit release `id6` (60 rows in this repository) and version targets stay `NULL`, and mutations applied via `append`/`create` leave `release_gates.release_id6` stale until an unrelated file changes. |
| Existing `log_v4` rebuild test pins exact `LOADER_VERSION == "log_v5"`. | `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5` | `grep -rn "LOADER_VERSION" tests/` confirms only `test_log_v4_cache_rebuilds_cleanly_to_log_v5` uses `== "log_v5"`, whereas the `log_v2`, `log_v3`, and `log_v4` checks use `>= N`. | Bumping `LOADER_VERSION` to `"log_v6"` would break that one test unless updated to `>= 5`. |

## Proposed changes (ordered, validatable)

### 1. Cache-backed release gate resolution in `agent_workflows/artifact_meta.py` (`E-01`)

Add a module-internal helper `_recompute_release_gate_targets(conn: sqlite3.Connection) -> None` in `agent_workflows/artifact_meta.py` that recomputes `release_gates.release_id6` directly from the refreshed SQLite tables inside `conn`, with no filesystem walk, no re-entrant call into `releases.resolve_release_outcome`, and no `except Exception: pass` wrapper:

1. Query `SELECT DISTINCT release_raw FROM release_gates`. If the list is empty, return immediately.
2. Query valid release records from `conn`:
   ```sql
   SELECT a.id6, a.status, r.version
   FROM artifacts a
   LEFT JOIN release r ON r.id6 = a.id6
   WHERE a.type = 'release' AND a.valid = 1
   ```
3. Build lookup structures matching `agent_workflows/releases.py::resolve_release_outcome` semantics:
   - `planned_ids = [rel_id for rel_id, status, _ver in rel_rows if status == "planned"]`; `next_release_id = planned_ids[0] if len(planned_ids) == 1 else None`.
   - `valid_release_ids = {rel_id for rel_id, _status, _ver in rel_rows}`.
   - For each distinct `raw_val` in `release_gates`:
     - If `raw_val == "next"`: `resolved_id = next_release_id`.
     - Else if `_core.is_valid_artifact_id(raw_val)` and `raw_val in valid_release_ids`: `resolved_id = raw_val`.
     - Else (version match, including fallthrough for an id-shaped string that matched no valid release `id6`, matching `resolve_release_outcome`): compute `val_clean = raw_val.lstrip("v")` and collect `[rel_id for rel_id, _status, ver in rel_rows if ver and (ver == raw_val or ver.lstrip("v") == val_clean)]`. Set `resolved_id = matches[0] if len(matches) == 1 else None`.
4. For each `(raw_val, resolved_id)`, run the NULL-safe idempotent update:
   ```sql
   UPDATE release_gates
   SET release_id6 = ?
   WHERE release_raw = ? AND release_id6 IS NOT ?
   ```
   Using `IS NOT` performs zero writes when `release_id6` already equals `resolved_id`, populates `NULL -> id6` when resolved, updates `old_id6 -> new_id6` on release succession, and clears `old_id6 -> NULL` when the target becomes absent, invalid, or ambiguous.

```mermaid
flowchart TD
    A["Call _recompute_release_gate_targets(conn)"] --> B{"Any distinct release_raw in release_gates?"}
    B -->|No| Z["Return (no writes)"]
    B -->|Yes| C["Query valid release rows from artifacts LEFT JOIN release"]
    C --> D["For each distinct release_raw"]
    D --> E{"release_raw == 'next'?"}
    E -->|Yes| F{"Count of status == 'planned' rows == 1?"}
    F -->|Yes| G["resolved_id = sole planned id6"]
    F -->|No| H["resolved_id = NULL"]
    E -->|No| I{"Valid artifact id matching valid release id6?"}
    I -->|Yes| J["resolved_id = matching release id6"]
    I -->|No| K{"Exactly 1 valid release matching version (exact or lstrip 'v')?"}
    K -->|Yes| L["resolved_id = sole version-matched id6"]
    K -->|No| H
    G --> M["UPDATE release_gates SET release_id6 = resolved_id WHERE release_raw = raw_val AND release_id6 IS NOT resolved_id"]
    H --> M
    J --> M
    L --> M
```

Wire `_recompute_release_gate_targets(conn)` into the loader and cache versioning:

- Call `_recompute_release_gate_targets(conn)` at the end of `_load_sources` inside its `with conn:` transaction. Every loader path (`check_freshness`, `append`, `create`, `repair`, and `_flush_batch_writes_map`) then updates `release_gates.release_id6` atomically in the same transaction as the loaded or removed records.
- In `check_freshness` (`_apply_refresh_writes`), remove the broken `# 3. release_gates.release_id6` `try`/`except Exception: pass` block that called `_releases.resolve_release_outcome(records_root.parent, "next")` and read `.status`/`.candidates`. Leave a concise comment referencing `_load_sources`'s call to `_recompute_release_gate_targets(conn)`. Keep the `TYPE_CHECKING`-guarded `from agent_workflows import releases as _releases` import and runtime `_releases = _lazy_module("agent_workflows.releases")` binding because `artifact_meta.py` still references `_releases.RELEASE_STATUSES`.
- Bump `LOADER_VERSION` from `"log_v5"` to `"log_v6"` and document `"log_v6"` in the adjacent comment block so every pre-existing `.aw/state/index.db` rebuilds automatically on next `open_cache` and populates previously-`NULL` `release_gates.release_id6` rows.

### 2. Relax the exact `LOADER_VERSION` pin in `tests/test_artifact_meta_read.py` (`E-02`)

- In `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5`, change `assert meta.LOADER_VERSION == "log_v5"` to:
  ```python
  assert meta.LOADER_VERSION.startswith("log_v")
  assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 5
  ```
- Leave all other assertions in that test unchanged.

### 3. Add behavioral regression tests in `tests/test_artifact_meta_cache.py` (`E-03`)

Add focused tests in `tests/test_artifact_meta_cache.py` using real `meta/<id6>.jsonl` logs, `open_cache`, `check_freshness`, `create`, and `append`:

1. `next` resolves to the unique `planned` release `id6` while preserving `release_raw = 'next'`, verified in both a standard `<repo>/.aw/records` tree (where `records_root.parent` is `.aw`) and an isolated custom `records_root` directory (modeling companion, home, and test layouts).
2. `next` resolves to `NULL` when zero `planned` releases exist, and clears a previously resolved `release_id6` back to `NULL` when the sole `planned` release transitions to `shipped` or its log is removed while the gated artifact log is untouched.
3. `next` resolves to `NULL` when two `planned` releases exist (ambiguous), and resolves to the surviving `planned` release `id6` once one transitions to `shipped`.
4. Release succession: transitioning planned release A to `shipped` and adding planned release B updates `release_gates.release_id6` from A to B even though the gated artifact's log does not change.
5. Non-`next` targets: explicit release `id6` and unique version (`2.0.0` and `v2.0.0`) resolve to the matching valid release `id6`; unknown `id6`, duplicate/ambiguous version, and an orphan `.release.md` with no metadata log (`valid = 0`) resolve to `NULL`.
6. Direct write paths: `artifact_meta.create` with `blocks_release: "next"` populates `release_gates.release_id6` immediately, and transitioning the release to `shipped` via `artifact_meta.append` clears `release_gates.release_id6` to `NULL` immediately without requiring a forced rebuild.
7. Auto-rebuild from `log_v5`: a cache stamped with the `log_v5` `schema_hash` and stale `release_id6 = NULL` rows rebuilds automatically on `open_cache` + `check_freshness` to `log_v6` with `release_gates.release_id6` populated.

### 4. Verification pass (`E-04`)

Run static checks (`ruff`, `mypy`), targeted pytest suites, a live cache probe against this repository's `.aw/records`, bare `python3 -m pytest` (with `aw suite` corroboration if core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path in `Scope-Paths` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`) is strictly required to fix the bug, bump `LOADER_VERSION` cleanly without breaking the existing `log_v4` test, and add behavioral regression coverage. Unrelated modules and tables (`agent_workflows/releases.py::resolve_release_outcome`, `dependencies`, `lineage`, `graduation_targets`, and `artifact_meta.query` filter parameters) remain untouched.
- Under-scope: none. A package-wide search for `resolve_release_outcome` and `ReleaseResolution` confirmed that `agent_workflows/artifact_meta.py::check_freshness` is the only caller accessing `.status` or `.candidates`. Searching `tests/` for `LOADER_VERSION` and `log_v5` confirmed that `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5` is the only test pinning `"log_v5"`. Placing `_recompute_release_gate_targets(conn)` in `_load_sources` covers all four `_load_sources` call sites (`check_freshness`, `append` including `create`, `repair`, and `_flush_batch_writes_map`) across all storage backends (repository, companion, home, and isolated test roots).

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` (expect exit `0`, `All checks passed!`).
- Static type check on the edited module: `python3 -m mypy agent_workflows/artifact_meta.py` (expect exit `0`, `Success: no issues found in 1 source file`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_release_sentinel_succession.py tests/test_check_engine_release_gate.py` (expect exit `0`).
- Live `.aw/records` cache probe: build a temporary cache via `artifact_meta.open_cache` + `artifact_meta.check_freshness` against `.aw/records`, re-derive the execution-time single `planned` release `id6` from `artifacts` (authoring-time context: `60zop-sep21`), and assert that every `release_gates` row with `release_raw = 'next'` resolves to that `planned` release `id6` and every `release_raw` matching a valid release `id6` in `artifacts` resolves to itself, with zero `NULL` rows for those targets.
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load per open backlog `90kuc-tit99`, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Specification `45xew-rij49` (`artifact-metadata-store.spec.md`) Sections 4.3 and 4.5a already specify that `release_gates.release_id6` holds the current resolved release `id6` (or `NULL` when unresolved) refreshed on target changes even when the source log is unchanged, and that rows with `valid = 0` are excluded from valid state. This plan brings the implementation into conformance with that specification; no specification or user-facing documentation updates are required.

## Open questions

### OQ-01: Should `check_freshness` resolve `release_gates.release_id6` from the SQLite `artifacts` and `release` tables instead of fixing the `releases.resolve_release_outcome` call?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Verified directly against the codebase: (1) `check_freshness` passes `records_root.parent` (`.aw` in a repository install), causing `releases.resolve_release_outcome` to scan `.aw/.aw/records/releases` and return `SENTINEL_ABSENT`; (2) `resolve_release_outcome` re-enters `artifact_meta.read` while `check_freshness` holds `_cache_refresh_lock(db_file)` and an active `with conn:` transaction; (3) `check_freshness` already supports companion, home, and isolated test `records_root` layouts where `scan_repo` may be `None` or unrelated to `records_root.parent`; and (4) the refreshed `artifacts` (`type = 'release' AND valid = 1`) and `release` tables inside `conn` already hold every valid release record's `id6`, `status`, and `version` (measured at 0.24 ms on this repository's 7,000+ record cache). Resolving from `conn` inside `_load_sources` eliminates the attribute bug, the wrong-root bug, the re-entrancy hazard, and write-path staleness in one place while matching `resolve_release_outcome` semantics exactly. Recommendation strength: very strong.

### OQ-02: Should `LOADER_VERSION` bump from `"log_v5"` to `"log_v6"` to refresh pre-existing caches automatically?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. On an existing persistent `.aw/state/index.db`, all `release_gates.release_id6` values are currently `NULL` (verified live: 1,709 `'next'` rows and 60 `'60zop-sep21'` rows are `NULL`). Because `check_freshness` returns early when `dirty_dirs` and `changed_sources` are empty, pre-existing caches would stay stale until an unrelated file changed or a manual `aw index rebuild` ran. Bumping `LOADER_VERSION` to `"log_v6"` follows the established convention in `agent_workflows/artifact_meta.py` (used by `log_v2` through `log_v5`) so `open_cache` rebuilds stale caches automatically. Only `tests/test_artifact_meta_read.py::test_log_v4_cache_rebuilds_cleanly_to_log_v5` pins `== "log_v5"` and is updated to `>= 5` in `E-02`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_recompute_release_gate_targets(conn)` added and invoked at the end of `_load_sources`, the broken `_releases.resolve_release_outcome(records_root.parent, "next")` `try`/`except Exception: pass` block removed from `check_freshness`, and `LOADER_VERSION` bumped from `"log_v5"` to `"log_v6"`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/artifact_meta.py` and `python3 -m mypy agent_workflows/artifact_meta.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 3bcaefa03..b3bd7d4af 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3077,7 +3077,11 @@ LAYOUT_VERSION = "layout_v1"
     #: "log_v5" (53vid-hag75): adds `reviews.source_path` and keys `reviews` by
     #: `(subject_id6, source_path, seq)` with `idx_reviews_source_path`, causing
     #: `compute_schema_hash` to rebuild pre-existing `.aw/state/index.db` caches automatically.
    -LOADER_VERSION = "log_v5"
    +#: "log_v6" (41bem-tat88): resolves `release_gates.release_id6` directly from valid
    +#: `artifacts`/`release` cache rows inside `_load_sources` (`_recompute_release_gate_targets`)
    +#: and clears stale resolutions to `NULL`, rebuilding pre-existing caches so previously-`NULL`
    +#: `release_gates.release_id6` rows populate automatically.
    +LOADER_VERSION = "log_v6"

     # The cache table set (4.5a core + 68guy-yox20 body/citation/staleness + 93gim-xeb44 open_questions): 31 tables
     CACHE_TABLES_4_5A: Tuple[str, ...] = (
    @@ -5146,6 +5150,48 @@ def _project_artifact_body(
                 )


    +def _recompute_release_gate_targets(conn: sqlite3.Connection) -> None:
    +    """Resolve every distinct release_gates.release_raw against valid release rows in conn."""
    +    raw_rows = conn.execute("SELECT DISTINCT release_raw FROM release_gates").fetchall()
    +    if not raw_rows:
    +        return
    +
    +    rel_rows: List[Tuple[str, Optional[str], Optional[str]]] = conn.execute(
    +        """SELECT a.id6, a.status, r.version
    +           FROM artifacts a
    +           LEFT JOIN release r ON r.id6 = a.id6
    +           WHERE a.type = 'release' AND a.valid = 1"""
    +    ).fetchall()
    +
    +    planned_ids = [rel_id for rel_id, status, _ver in rel_rows if status == "planned"]
    +    next_release_id: Optional[str] = planned_ids[0] if len(planned_ids) == 1 else None
    +    valid_release_ids = {rel_id for rel_id, _status, _ver in rel_rows}
    +
    +    for (raw_val,) in raw_rows:
    +        resolved_id: Optional[str]
    +        if not raw_val:
    +            resolved_id = None
    +        elif raw_val == "next":
    +            resolved_id = next_release_id
    +        elif _core.is_valid_artifact_id(raw_val) and raw_val in valid_release_ids:
    +            resolved_id = raw_val
    +        else:
    +            val_clean = raw_val.lstrip("v")
    +            matches = [
    +                rel_id
    +                for rel_id, _status, ver in rel_rows
    +                if ver and (ver == raw_val or ver.lstrip("v") == val_clean)
    +            ]
    +            resolved_id = matches[0] if len(matches) == 1 else None
    +
    +        conn.execute(
    +            """UPDATE release_gates
    +               SET release_id6 = ?
    +               WHERE release_raw = ? AND release_id6 IS NOT ?""",
    +            (resolved_id, raw_val, resolved_id),
    +        )
    +
    +
     def _load_sources(
         conn: sqlite3.Connection,
         changed_sources: List[Dict[str, Any]],
    @@ -5778,6 +5824,8 @@ def _load_sources(
                         )
                         _track_put(file_id6, path_str)

    +        _recompute_release_gate_targets(conn)
    +

     def _require_schema(project_context: Any, records_root: Path) -> None:
         """Enforce the repository metadata_schema gate before reading metadata."""
    @@ -6229,27 +6277,8 @@ def check_freshness(
                            )
                            WHERE parent_id6 IS NULL"""
                     )
    -                # 3. release_gates.release_id6
    -                try:
    -                    rel_outcome = _releases.resolve_release_outcome(
    -                        records_root.parent, "next"
    -                    )
    -                    next_release_id: Optional[str] = None
    -                    if (
    -                        rel_outcome.status == _releases.SENTINEL_RESOLVED
    -                        and rel_outcome.candidates
    -                    ):
    -                        cand_p = rel_outcome.candidates[0]
    -                        cand_attr = _naming.parse_attributed(cand_p.name)
    -                        if cand_attr:
    -                            next_release_id = cand_attr.id6
    -                    if next_release_id:
    -                        conn.execute(
    -                            "UPDATE release_gates SET release_id6 = ? WHERE release_raw = 'next'",
    -                            (next_release_id,),
    -                        )
    -                except Exception:
    -                    pass
    +                # 3. release_gates.release_id6 is recomputed atomically inside _load_sources
    +                #    via _recompute_release_gate_targets(conn).
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/artifact_meta.py` -> exit `0`, `All checks passed!`
    - `python3 -m mypy agent_workflows/artifact_meta.py` -> exit `0`, `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_artifact_meta_read.py` showing the `>= 5` monotonicity assertion in `test_log_v4_cache_rebuilds_cleanly_to_log_v5` and the passing output (exit `0`) of `python3 -m pytest tests/test_artifact_meta_read.py -k test_log_v4_cache_rebuilds_cleanly_to_log_v5`.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_artifact_meta_read.py b/tests/test_artifact_meta_read.py
    index fe2646232..fdc91c313 100644
    --- a/tests/test_artifact_meta_read.py
    +++ b/tests/test_artifact_meta_read.py
    @@ -1229,7 +1229,8 @@ def test_log_v4_cache_rebuilds_cleanly_to_log_v5(tmp_path: Path):
         import hashlib
         import json

    -    assert meta.LOADER_VERSION == "log_v5"
    +    assert meta.LOADER_VERSION.startswith("log_v")
    +    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 5
         assert len(meta.CACHE_TABLES_4_5A) == 31

         records_root = tmp_path / "records"
    ```
    `python3 -m pytest tests/test_artifact_meta_read.py -k test_log_v4_cache_rebuilds_cleanly_to_log_v5` -> exit `0`, `1 passed in 1.78s` (`0 unlisted slow tests`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the test function names added to `tests/test_artifact_meta_cache.py` covering all seven required behavioral cases (`next` resolved in standard and custom roots, `next` absent and cleared on ship/delete, `next` ambiguous and re-resolved, `next` succession with unchanged gated log, explicit `id6`/version/unknown/ambiguous/orphan cases, direct `create`/`append` write paths, and `log_v5 -> log_v6` auto-rebuild) together with the passing output (exit `0`, including pass count) of `python3 -m pytest tests/test_artifact_meta_cache.py`.
  - Observed evidence:
    Added seven behavioral regression test functions to `tests/test_artifact_meta_cache.py`:
    1. `test_release_gates_next_resolves_in_standard_and_custom_roots`
    2. `test_release_gates_next_absent_and_cleared_on_ship_or_delete`
    3. `test_release_gates_next_ambiguous_clears_and_reresolves`
    4. `test_release_gates_next_succession_without_modifying_gated_log`
    5. `test_release_gates_explicit_id6_version_unknown_ambiguous_and_orphan`
    6. `test_release_gates_direct_create_and_append_write_paths`
    7. `test_log_v5_cache_rebuilds_automatically_to_log_v6_with_release_gates`
    `python3 -m pytest tests/test_artifact_meta_cache.py` -> exit `0`, `23 passed in 2.96s` (`0 unlisted slow tests`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of all seven verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py`; (2) `python3 -m mypy agent_workflows/artifact_meta.py`; (3) `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_release_sentinel_succession.py tests/test_check_engine_release_gate.py`; (4) the temporary-cache probe against `.aw/records` (executed via `artifact_meta.open_cache` -> `artifact_meta.check_freshness` -> `_load_sources` -> `_recompute_release_gate_targets`, added by `E-01`) showing `SELECT release_raw, release_id6, COUNT(*) FROM release_gates GROUP BY release_raw, release_id6` alongside the re-derived execution-time single `planned` release `id6` from `artifacts` (authoring-time context: `60zop-sep21`), confirming `'next'` resolves to that `planned` release `id6` and every `release_raw` matching a valid release `id6` resolves to itself with zero `NULL` rows for those targets; (5) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (6) `aw check meta` and `aw check release-gates`; and (7) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py`: exit `0`, `All checks passed!`
    2. `python3 -m mypy agent_workflows/artifact_meta.py`: exit `0`, `Success: no issues found in 1 source file`
    3. `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_release_sentinel_succession.py tests/test_check_engine_release_gate.py`: exit `0`, `109 passed in 4.22s` (`0 unlisted slow tests`)
    4. Live temporary-cache probe against `.aw/records` (`open_cache` -> `check_freshness` -> `_load_sources` -> `_recompute_release_gate_targets`): exit `0`:
       ```text
       LOADER_VERSION: log_v6
       planned_releases: [('60zop-sep21', 'planned')]
       release_gates_grouped: [('60zop-sep21', '60zop-sep21', 60), ('next', '60zop-sep21', 1711)]
       PROBE_ASSERTIONS: PASS
       ```
    5. Bare `python3 -m pytest`: exit `1` solely due to core-tier wall-time budget under host load (`Core tier wall time: 94.59s exceeded budget of 30.00s. Host 1-minute load average: 6.88 on 12 CPUs`), `4300 passed, 1 skipped, 11 warnings in 94.59s (0:01:34)` with zero test failures. Corroborated with `aw suite`: exit `0`, `4300 passed, 1 skipped, 11 warnings in 73.91s (0:01:13)`.
    6. `aw check meta`: exit `0`, `0 metadata drift findings across 3900 record(s)`. `aw check release-gates`: exit `0`, `CONFORMS 90 release-gates checked` (`backlog 63, specs 14, plans 12, releases 1, errors 0, warnings 0, info 0`).
    7. `aw sanitize --agent`: exit `0`, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11782,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test, static check, or live probe passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 41bem-tat88 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 41bem-tat88 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 41bem-tat88 --actor <agent/model> --message "<summary>" --apply` on completion.

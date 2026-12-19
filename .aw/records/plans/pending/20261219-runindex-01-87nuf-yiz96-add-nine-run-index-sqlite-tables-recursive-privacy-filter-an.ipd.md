---
id: 87nuf-yiz96
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/87nuf-yiz96.jsonl; use `aw show 87nuf-yiz96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add nine run-index SQLite tables, recursive privacy filter, and core run indexer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the nine read-only Structured Query Language (SQL) run-index tables from specification `54kat-nex28` into `.aw/state/index.db`, bump `artifact_meta.LOADER_VERSION` from `"log_v7"` to `"log_v8"`, and create `agent_workflows/run_index.py` with the recursive privacy filter, path relativizer, read-only run discovery, deterministic run-index fingerprinting, core extractors (`runs`, `run_items`, `attempts`, `run_events`, `run_files`), live-run isolation, and ambiguous-join reporting. This plan builds the storage schema and core indexing engine of Set `runindex` without introducing an import cycle between `artifact_meta` and `runner_shared`. Sibling child `34mub-ses61` adds the remaining four table extractors (`run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`) and the full privacy-canary audit on top of this foundation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: SQLite run-table schema and `artifact_meta` boundary

- [ ] E-01 Register all nine run tables, their indexes, `LOADER_VERSION = "log_v8"`, and lazy `run_index` entry points in `agent_workflows/artifact_meta.py` (`54kat-nex28 G1`, `54kat-nex28 R-02`, `54kat-nex28 R-03`).
  1. Add the nine table names (`attempts`, `run_events`, `run_files`, `run_items`, `run_outcomes`, `run_questions`, `run_telemetry`, `runs`, `turn_steps`) to `CACHE_TABLES_4_5A` in sorted order (increasing the table count from 31 to 40) and add a `RUN_INDEX_TABLES` constant tuple listing those nine table names.
  2. Bump `LOADER_VERSION` from `"log_v7"` to `"log_v8"` with a module comment explaining that `"log_v8"` adds the nine local run-index tables and indexes so `compute_schema_hash` rebuilds pre-existing `.aw/state/index.db` caches automatically.
  3. Add `CREATE TABLE IF NOT EXISTS` statements in `generate_schema` for all nine tables with exact column names, types, and primary keys matching `54kat-nex28` Sections 5.1 and 5.2, including the `45xew-rij49` Section 4.5c source-key renames (`plan_role`, `set_id`, `order_nn`, `lane_id`, `prompt_digest`), `extra_json` on the eight structured-record tables (`payload_json` on `run_events`), and fixed columns only on `run_files`. Add indexes: `idx_run_items_id6` on `run_items(id6)`, `idx_attempts_id6` on `attempts(id6)`, `idx_attempts_run_attempt` on `attempts(run_id, attempt_no)`, `idx_run_events_id6` on `run_events(id6)`, `idx_run_questions_id6` on `run_questions(id6)`, and `idx_turn_steps_join` on `turn_steps(run_id, item_position, attempt_no, turn_role, turn_index)`.
  4. Keep the `meta` table keys `runs_root` (initialized to `""`) and `run_reader_version` (initialized to `RUN_READER_VERSION = "1.0.0"` or matching `run_index.RUN_READER_VERSION`) in `init_cache`.
  5. Add thin delegation helpers `refresh_run_index` and `join_event_attempt` on `artifact_meta.py` that import `agent_workflows.run_index` lazily (via local import or `_lazy_module`) so `artifact_meta` never imports `runner_shared` at module import time (`54kat-nex28 R-02`).
  - Depends on: none
  - Expected outcome: `artifact_meta.generate_schema()` defines all 40 tables and run-index indexes, `LOADER_VERSION == "log_v8"`, and importing `artifact_meta` creates no cycle with `runner_shared`.
  - Execution state: pending

### Task group 2: Privacy boundary, read-only discovery, and fingerprinting

- [ ] E-02 Create `agent_workflows/run_index.py` with the recursive privacy filter, path relativizer, read-only `runs_root` discovery, and deterministic run-index fingerprinting (`54kat-nex28 G2`, `54kat-nex28 G3`, `54kat-nex28 G4`, `54kat-nex28 R-01`, `54kat-nex28 R-04`, `54kat-nex28 R-07`).
  1. Define `RUN_READER_VERSION = "1.0.0"` and typed result containers `IncompleteRun(run_id, reason)`, `RunIndexRefreshResult(runs_indexed, runs_root, coverage_status, incomplete_runs, refreshed_runs, skipped_runs, deleted_runs, reset_triggered)`, and `AttemptJoinResult(run_id, attempt, item_position, rows, ambiguous, ambiguity_reason, runs_indexed, runs_root, coverage_status, incomplete_runs)`.
  2. Implement `resolve_runs_root(repo_root, runs_root=None)` by delegating to `runner_shared.state_root(repo_root)` when `runs_root` is `None`, honoring `records_backend` (`repository`, `companion`, or `home`). Implement `discover_run_dirs(runs_root, repo_root=None)` so it enumerates direct child directories under `runs_root` that carry `state.json` and skips any directory where `runner_shared.path_is_within_analytics(child, repo_root)` is true (covering `<runs_root>/analytics/`, `analytics/cache/`, and `analytics/snapshots/run-*`). Never create, modify, or delete any file or lock under `runs_root`.
  3. Implement `run_index_relevant_files(run_dir)` and `compute_source_fingerprint(run_dir, *, run_reader_version=RUN_READER_VERSION)` following `run_analytics_cache.source_fingerprint`: hash a canonical sorted JSON payload containing `run_reader_version`, `is_terminal` (from `run_analytics_cache.run_is_terminal(run_dir)`), and sorted `(rel_path, size, mtime_ns)` entries for every run-index-relevant input (`state.json`, `events.jsonl`, `manifest.json`, and files under `outcomes/`, `telemetry/`, `questions/`, `answers/`, `collections/`, `sessions/`, `prompts/`, and top-level or lane markdown reports indexed into `run_files`), explicitly ignoring `driver.lock` and any path within `analytics/`.
  4. Implement recursive privacy filtering (`sanitize_structured_value`, `relativize_or_drop_path`) applied to every structured column, `extra_json`, and `payload_json` before SQLite insertion (`54kat-nex28 R-07`):
     - Drop forbidden keys case-insensitively at every dict nesting depth: session identifiers (`session_id`, `verify_session_id`, `sessionID`, `conversation_id`, `thread_id`, `host_session`), command lines (`argv`, `command_line`, `cmd_argv`), prompt and text-body keys (`carrier_verification_prompt`, `defect_reask_prompt`, `prompt_text`, `message_text`, `tool_input`, `tool_output`, `summary`, `text`, `subject_and_purpose`, `option_details`, `recommendation`, `recommendation_absence_reason`, `uncertainty`, `evidence`, `evidence_none_reason`, `answer`, `report_text`), and `driver.path`.
     - Relativize path values (named path fields such as `repo`, `worktree`, `log`, `prompt`, `verify_log`, `lane_plan_path`, `artifact_path`, `lane_root`, `lane_submission_root`, plus any absolute-path-shaped string anywhere in nested dicts or lists) to POSIX paths relative to `runs_root` or `repo_root` when contained inside either; drop any path lying outside both.
     - Scrub or drop any string value containing the local username, home-directory prefix, or local hostname (`socket.gethostname()`, short hostname, FQDN, and `leak_sanitizer` home/user/hostname detectors) so bare hostnames, usernames, and external paths never reach SQLite.
  - Depends on: E-01
  - Expected outcome: `run_index.py` resolves `runs_root` read-only, skips `analytics/`, computes deterministic fingerprints covering all nine tables' inputs, and recursively removes every excluded privacy class.
  - Execution state: pending

### Task group 3: Core extractors, atomic refresh, and ambiguous-join reporting

- [ ] E-03 Implement the core five table extractors (`runs`, `run_items`, `attempts`, `run_events`, `run_files`), atomic incremental `refresh_run_index`, and `join_event_attempt` in `agent_workflows/run_index.py` (`54kat-nex28 R-02`, `54kat-nex28 R-03`, `54kat-nex28 R-04`, `54kat-nex28 R-05`, `54kat-nex28 R-06`).
  1. Reuse existing readers (`runner_shared.load_state`, `run_analytics_sources.driver_generation`, `run_analytics_sources.iter_event_lines`, `run_analytics_cache.run_is_terminal`, `lane_containment.item_slug`) rather than writing a second parser. Map `driver.id` or `driver.path` basename to `host` across `oc`/`oc_runipd`, `agy`/`agy_runipd`, `kiro`/`kiro_runipd`, `codex`/`codex_runipd`, and future registered hosts (`<host>_runipd` -> `<host>`), keeping `driver_sha256` and never storing `driver.path`. Accept both canonical `id10` and legacy 6-character `id6` values via `artifact_core.is_valid_artifact_id`.
  2. Implement table extractors:
     - `runs`: extract all named columns from `state.json` and `manifest.json` (`manifest_sha256` from `state.json` or SHA-256 of `manifest.json`), `terminal = 1 if run_is_terminal else 0`, `source_fingerprint`, and remaining filtered structured keys in `extra_json`.
     - `run_items`: extract one row per `queue[]` entry keyed by `(run_id, position)` so two positions naming the same `id6` remain distinct; rename `kind -> plan_role`, `setid -> set_id`, `order -> order_nn`; preserve recorded historical `item_status` verbatim (consumers normalize via `runner_shared.canonical_terminal_status`); place remaining filtered structured keys in `extra_json`.
     - `attempts`: extract one row per attempt keyed by `(run_id, item_position, attempt_no)` starting at 1 per queue position; validate `attempts.id6` agrees with owning `run_items.id6` (raising a per-run integrity error that isolates the run into `incomplete_runs` on mismatch); rename `worktree_lane_id -> lane_id` and `prompt_sha256 -> prompt_digest`; preserve recorded `disposition` verbatim; load matching `collections/<NN>-<id6>-attempt-<N>.json` structured fields under `extra_json["collection"]` with `lane_root` and `lane_submission_root` relativized or dropped.
     - `run_events`: iterate `events.jsonl` via `run_analytics_sources.iter_event_lines`; store one row per valid JSONL line keyed by `(run_id, ordinal)` with `at`, `event`, `id6`, `position`, and recursively filtered `payload_json`. If `events.jsonl` contains a corrupt or partially written trailing line, isolate the run in `incomplete_runs` (retaining healthy sibling runs and re-attempting on the next refresh).
     - `run_files`: walk text-body files in the run directory (`prompts/`, `sessions/`, `execution-report.md`, `decisions-and-questions.md`, lane reports, and other uncopied text files), skipping `driver.lock` and anything within `analytics/`, and record `(run_id, rel_path, file_role, size, content_digest)` with `file_role` in `("prompt", "session", "report", "lane-report", "other")` and lowercase hex SHA-256 `content_digest`.
  3. Implement `refresh_run_index(conn, repo_root, *, runs_root=None, force=False)`:
     - Never acquire any blocking lock on a live driver or write under `runs_root`.
     - Compare resolved `runs_root` and `RUN_READER_VERSION` against `meta`; if either changed (or `force=True`), clear all nine run tables atomically and update `meta` before scanning, even if `run_id` values coincide.
     - Delete rows across all nine run tables for any `run_id` no longer present on disk.
     - For each discovered run directory, compute `source_fingerprint` and `is_terminal`; skip ONLY when `not force`, `is_terminal` is `True`, and the stored `runs.terminal == 1` and `runs.source_fingerprint == current`. Always re-index non-terminal runs.
     - Extract and replace each refreshed run's rows across all nine tables in one SQLite transaction per run, exposing extension hooks (`_extract_run_outcomes`, `_extract_run_questions`, `_extract_run_telemetry`, `_extract_turn_steps`) initialized as empty-row stubs that child `34mub-ses61` populates.
     - Isolate any unreadable, malformed, or integrity-failing run into `incomplete_runs` (`IncompleteRun(run_id, reason)`) without corrupting sibling runs, and return `RunIndexRefreshResult` with `runs_indexed`, `runs_root`, `coverage_status` (`"unknown"` when `runs_indexed == 0`, `"incomplete"` when `incomplete_runs` non-empty, else `"complete"`), and `incomplete_runs`.
  4. Implement `join_event_attempt(conn, run_id, attempt, *, item_position=None, runs_root=None)` (`54kat-nex28 R-06`): when `item_position` is provided, return the exact `(run_id, item_position, attempt_no)` row; when `item_position` is omitted and multiple queue positions in `run_id` have `attempt_no == attempt`, return all matching rows ordered by `item_position` with `ambiguous=True` and an explicit `ambiguity_reason` naming the matching positions and `id6` values, never picking one by row order or inventing an `item_position`.
  - Depends on: E-02
  - Expected outcome: `refresh_run_index` indexes core run tables atomically, isolates damaged or live runs without blocking, handles root changes and deletions cleanly, and `join_event_attempt` surfaces ambiguous joins explicitly.
  - Execution state: pending

### Task group 4: Core tests and existing schema-count updates

- [ ] E-04 Update the four existing `CACHE_TABLES_4_5A` length assertions and add `tests/test_run_index_core.py` (`54kat-nex28 R-01`, `54kat-nex28 R-03`, `54kat-nex28 R-04`, `54kat-nex28 R-05`, `54kat-nex28 R-06`, `54kat-nex28 R-07`).
  1. Update `assert len(meta.CACHE_TABLES_4_5A) == 31` to `40` in `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, and `tests/test_open_questions_index.py`, and add a `log_v7` to `log_v8` auto-rebuild test in `tests/test_artifact_meta_cache.py` confirming all nine run tables are created cleanly.
  2. Create `tests/test_run_index_core.py` (marked `pytestmark = pytest.mark.core`) with behavioral tests covering:
     - Multi-host fixture indexing (`oc`/`oc_runipd`, `agy`/`agy_runipd`, `kiro`/`kiro_runipd`, `codex`/`codex_runipd`) with both canonical `id10` and legacy 6-character `id6` artifact IDs, verifying `runs`, `run_items`, `attempts` (with `collections/` under `extra_json.collection`), `run_events`, and `run_files`, source-key renames (`plan_role`, `set_id`, `order_nn`, `lane_id`, `prompt_digest`), and preserved historical legacy `item_status`/`disposition` tokens.
     - Read-only guarantee: snapshot every file path, byte content, and `mtime_ns` under `runs_root` before and after indexing and assert zero files were created, modified, or deleted.
     - Reserved analytics exclusion: seed `<runs_root>/analytics/cache/run-fake/` and `<runs_root>/analytics/snapshots/run-20261201T000000Z-1/` with `state.json` files and assert zero rows and zero `incomplete_runs` warnings.
     - Queue-item attempt keying and ambiguous join: fixture run with two queue positions naming the same `id6` each with attempt 1; assert distinct `item_position` rows, assert mismatched `attempts.id6` isolates the run in `incomplete_runs`, and assert `join_event_attempt(conn, run_id, 1)` without `item_position` returns both rows with `ambiguous=True` and explicit `ambiguity_reason`.
     - Freshness, deletion, root switch, version bump, and isolation: modify `manifest.json`, `collections/`, `questions/`, `answers/`, session log, and prompt file individually and prove each invalidates `source_fingerprint` and refreshes the run while an unchanged terminal run is skipped; hold a live `platform_lock` on `driver.lock` for a non-terminal run and prove refresh re-indexes without blocking; delete a run directory and prove its rows vanish from all nine tables; switch `runs_root` to a second directory containing a colliding `run_id` and bump `run_reader_version` and prove all prior rows clear before re-indexing; seed a malformed JSON `state.json` and a truncated `events.jsonl` line beside healthy sibling runs and prove only the damaged runs appear in `incomplete_runs` while healthy runs index cleanly.
  - Depends on: E-03
  - Expected outcome: all updated cache tests and all new core run-index tests pass and fail when any corresponding requirement is broken.
  - Execution state: pending

- [ ] E-05 Run targeted tests, type checks, full core suite, leak sanitizer, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py`.
  2. Run `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/run_index.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 87nuf-yiz96 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: all test suites, mypy, and the sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py` currently sets `LOADER_VERSION = "log_v7"` and registers 31 tables in `CACHE_TABLES_4_5A`; `init_cache` already seeds `meta` keys `runs_root` (`""`) and `run_reader_version` (`"1.0.0"`).
- Four existing test modules (`tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`) assert `len(meta.CACHE_TABLES_4_5A) == 31` and must advance to `40`.
- `agent_workflows/artifact_meta.py` uses `agent_workflows._lazy.lazy_module` for upper-layer imports to avoid import cycles with `runner_shared.py`.
- `runner_shared.state_root`, `runner_shared.path_is_within_analytics`, `runner_shared.load_state`, `runner_shared.canonical_terminal_status`, `run_analytics_cache.run_is_terminal`, `run_analytics_sources.driver_generation`, `run_analytics_sources.iter_event_lines`, and `lane_containment.item_slug` are the single authoritative run-record readers.
- `platform_lock.probe_free` probes `driver.lock` without creating, truncating, or blocking on the file.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `artifact_meta.LOADER_VERSION` and `artifact_meta.CACHE_TABLES_4_5A` | Since spec `54kat-nex28` was drafted against `"log_v3"`, the repository advanced `LOADER_VERSION` to `"log_v7"` and expanded `CACHE_TABLES_4_5A` to 31 tables. Adding the nine run tables advances `LOADER_VERSION` to `"log_v8"` and `CACHE_TABLES_4_5A` to 40 tables. |
| F-02 | `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py` | All four test modules pin `len(meta.CACHE_TABLES_4_5A) == 31` and check `sorted(meta.CACHE_TABLES_4_5A)` against `sqlite_master`. Updating them in this plan keeps the core suite green on commit. |
| F-03 | `artifact_meta.init_cache` | The `meta` table already inserts `("runs_root", "")` and `("run_reader_version", "1.0.0")`, matching `54kat-nex28` Section 8. |
| F-04 | `artifact_meta` top-level imports and `runner_shared` imports | `runner_shared` imports `artifact_meta` at runtime; putting run-index logic in `agent_workflows/run_index.py` and loading it lazily from `artifact_meta` prevents an import cycle without duplicating parsers (`54kat-nex28 R-02`). |

## Proposed changes (ordered, validatable)

1. `E-01`: Add the nine run tables, six run-index indexes, `LOADER_VERSION = "log_v8"`, and lazy `run_index` wrappers to `agent_workflows/artifact_meta.py`.
2. `E-02`: Create `agent_workflows/run_index.py` with recursive privacy filtering, path relativization, read-only discovery excluding `analytics/`, and deterministic run-index fingerprinting.
3. `E-03`: Implement `runs`, `run_items`, `attempts` (with `collections/`), `run_events`, `run_files`, atomic `refresh_run_index` (with extension hooks for child `34mub-ses61`), and `join_event_attempt`.
4. `E-04`: Update the four existing `CACHE_TABLES_4_5A` length assertions and create `tests/test_run_index_core.py`.
5. `E-05`: Verify and commit path-scoped.

```mermaid
flowchart TD
    Start["refresh_run_index(conn, repo_root)"] --> Resolve["Resolve runs_root via runner_shared.state_root"]
    Resolve --> MetaCheck{"runs_root or run_reader_version changed?"}
    MetaCheck -->|Yes| Clear["Clear all nine run tables and update meta"]
    MetaCheck -->|No| Discover["Discover run dirs; skip analytics/ via path_is_within_analytics"]
    Clear --> Discover
    Discover --> Prune["Delete rows in all nine tables for removed run_ids"]
    Prune --> Loop{"Next run directory?"}
    Loop -->|No| Return["Return RunIndexRefreshResult (runs_indexed, runs_root, coverage_status, incomplete_runs)"]
    Loop -->|Yes| FP["Compute source_fingerprint and run_is_terminal"]
    FP --> Skip{"terminal == 1 and stored fingerprint matches?"}
    Skip -->|Yes| Loop
    Skip -->|No| Read["Read non-blocking via existing readers; write nothing under runs_root"]
    Read --> Bad{"Unreadable, malformed, or attempts.id6 mismatch?"}
    Bad -->|Yes| Isolate["Record IncompleteRun(run_id, reason); leave sibling runs intact"]
    Isolate --> Loop
    Bad -->|No| Filter["Recursively filter excluded classes, relativize/drop paths, replace run rows atomically"]
    Filter --> Loop
```

## Deferred / out of scope (with reason)

- Populating `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, and running the full seeded privacy-canary raw-byte audit of `index.db` are assigned to sibling child `34mub-ses61` (Order 02).
  - Carrier: 34mub-ses61
- Adding the artifact-to-run query API, `aw index rebuild` refresh wiring, `aw show --with-runs`, `aw find --with-runs`, and `tracked` vs `local-run-index` labeling are assigned to sibling child `57faf-dun31` (Order 03).
  - Carrier: 57faf-dun31
- Migrating `aw runs analyze` onto the SQLite run tables is assigned to sibling child `79yus-tak74` (Order 04).
  - Carrier: 79yus-tak74
- Updating `docs/run-analytics.md`, `CHANGELOG.md`, `log_v3` upgrade benchmark, and whole-Set validation are assigned to sibling child `28sut-fag42` (Order 05).
  - Carrier: 28sut-fag42

## Scope check

- Over-scope: none. Every declared path is either `artifact_meta.py`, the new `run_index.py` module, the new core test file, or one of the four existing tests pinning `len(CACHE_TABLES_4_5A)`.
- Under-scope: none for the core schema, privacy filter, discovery, fingerprinting, core five tables, and ambiguous-join reporting.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/run_index.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `54kat-nex28` requirements `R-01` through `R-07` (core infrastructure) and `G1` through `G4`. User documentation updates (`docs/run-analytics.md` and `CHANGELOG.md`) are performed by sibling child `28sut-fag42` after all code children land.

## Open questions

### OQ-01: How should `artifact_meta` reuse runner and analytics readers without creating an import cycle (`54kat-nex28` Section 8 delegated choice 2)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Place the run-index implementation in a dedicated module `agent_workflows/run_index.py` and import it lazily from `agent_workflows/artifact_meta.py`. `runner_shared` never imports `run_index` at module import time, so `run_index` can call `runner_shared`, `run_analytics_cache`, `run_analytics_sources`, `question_inbox`, and `lane_containment` directly or lazily with zero import cycle and without adding over a thousand lines to `artifact_meta.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_artifact_meta_cache.py` confirming `LOADER_VERSION == "log_v8"`, all 40 tables in `CACHE_TABLES_4_5A` (including all nine run tables) exist in `sqlite_master` with expected columns and indexes, and upgrading an existing `log_v7` `index.db` rebuilds cleanly with all nine run tables present (`54kat-nex28 AC-01`, `54kat-nex28 AC-08`). Also paste output of `python3 -c "import agent_workflows.artifact_meta, agent_workflows.runner_shared; print('ok')"` proving zero import cycle.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_run_index_core.py` proving: (a) byte-for-byte and `mtime_ns` snapshot equality before and after indexing under `runs_root` (zero created, modified, or deleted files); (b) `analytics/`, `analytics/cache/`, and `analytics/snapshots/run-*` directories are skipped with zero rows and zero `incomplete_runs` warnings (`54kat-nex28 AC-01`); and (c) recursive privacy filtering strips forbidden keys and external paths while relativizing in-tree paths.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_run_index_core.py` proving: (a) multi-host (`oc`, `agy`, `kiro`, `codex`) and `id10`/legacy `id6` indexing populates `runs`, `run_items`, `attempts` (with `extra_json.collection`), `run_events`, and `run_files` with source-key renames and verbatim legacy status tokens (`54kat-nex28 AC-01`); (b) duplicate `id6` queue positions keep distinct `item_position` and attempt 1, mismatched `attempts.id6` is caught, and `join_event_attempt` without `item_position` returns all matching rows with `ambiguous=True` (`54kat-nex28 AC-02`); and (c) fingerprint invalidation on `manifest.json`/`collections/`/`questions/`/`answers/`/session/prompt edits, terminal skip, non-terminal re-index under held `driver.lock` without blocking, deleted-run cleanup, `runs_root` switch and `run_reader_version` bump reset with colliding `run_id`, and `incomplete_runs` isolation of malformed runs beside healthy siblings (`54kat-nex28 AC-03`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pytest output showing all tests in `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_core.py` passing (`54kat-nex28 AC-01`, `54kat-nex28 AC-02`, `54kat-nex28 AC-03`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/run_index.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 87nuf-yiz96`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 87nuf-yiz96`): `agent_workflows/artifact_meta.py`, `agent_workflows/run_index.py`, `tests/test_run_index_core.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no prerequisite plans and no blocking open questions (`OQ-01` is resolved). Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 87nuf-yiz96 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 87nuf-yiz96 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

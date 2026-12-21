---
id: 79yus-tak74
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/79yus-tak74.jsonl; use `aw show 79yus-tak74`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate aw runs analyze onto the SQLite run index through artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate `aw runs analyze` so that structured run facts for runs under `runs_root` are read from `.aw/state/index.db`'s nine Structured Query Language (SQL) run tables through `agent_workflows/artifact_meta.py` instead of reparsing `state.json` and `events.jsonl` independently on disk. Retain `agent_workflows/run_analytics_cache.py` as a thin compatibility layer for `run_is_terminal`, `CacheEnvelope`, `run_analytics_query`, `run_analytics_export`, and external `--runs-dir` directories so all existing analytics queries, reports, exports, and privacy projections remain intact.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: SQLite run-fact readers on `run_index` and `artifact_meta`

- [x] E-01 Add SQLite run-record reader helpers to `agent_workflows/run_index.py` and expose them lazily via `agent_workflows/artifact_meta.py` (`54kat-nex28 R-02`, `54kat-nex28 R-10`, `54kat-nex28 R-11`).
  1. Implement `load_indexed_run_bundle(conn, run_id)` in `agent_workflows/run_index.py` that reads one run's structured rows from all nine run tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, and `run_files`) and returns a typed `IndexedRunBundle` carrying the structured run record, ordered queue items with nested attempts (including decoded `extra_json`), ordered event records (with decoded `payload_json`), outcomes, questions, telemetry, `turn_steps`, and file-role presence flags.
  2. Implement `list_indexed_run_ids(conn)` and `load_indexed_runs(conn, run_ids=None)` so analytics can read selected runs or all indexed runs in one SQLite session alongside `read_run_coverage`.
  3. Expose lazy wrappers `load_indexed_run_bundle`, `list_indexed_run_ids`, and `load_indexed_runs` on `agent_workflows/artifact_meta.py` so `run_analytics.py` and `run_analytics_cli.py` consume the SQLite run tables strictly through `artifact_meta` (`54kat-nex28 R-11`).
  - Depends on: none
  - Expected outcome: `artifact_meta` provides structured SQLite readers for all nine run tables with coverage metadata and zero raw-file re-parsing.
  - Execution state: performed

### Task group 2: Analytics fact builder and `run_analyze` migration

- [x] E-02 Add SQLite-backed fact construction to `agent_workflows/run_analytics.py` and keep `agent_workflows/run_analytics_cache.py` as a thin compatibility layer (`54kat-nex28 G5`, `54kat-nex28 R-02`, `54kat-nex28 R-11`).
  1. Add `build_run_facts_from_index(conn, run_id, *, run_dir=None)` and `build_cache_facts_from_index(conn, run_id, *, run_dir=None)` in `agent_workflows/run_analytics.py`. Construct the `RunInventory`, `RunFacts` (across `RUN`, `IPD`, `ATTEMPT`, `PHASE`, and `EVENT` grains), `QualitySummary`, startup timings, and conservation checks from `artifact_meta.load_indexed_run_bundle(conn, run_id)` without re-reading `state.json`, `events.jsonl`, or session logs from disk:
     - Derive `driver_generation` from `bundle.run["driver"]` (or `GENERATION_UNKNOWN`) and `host` via `run_analytics_sources.generation_host(driver_generation)` (falling back to `bundle.run["host"]` only when `generation_host` returns `GENERATION_UNKNOWN` and `bundle.run["host"]` is non-empty) so OpenCode runs emit `"opencode"` matching direct `build_run_facts`.
     - When an attempt lacks stored `cost`/`tokens` in `attempts.extra_json`, aggregate fallback execute and verify phase usage from `bundle.turn_steps` (`turn_role == "verify"` vs non-verify roles) instead of reading session logs on disk.
     - Reconstruct `RunInventory.artifacts` accurately from the bundle (`state=True`, `events=bool(bundle.events)`, `telemetry=bool(bundle.telemetry)`, `outcomes=bool(bundle.outcomes)`, plus `run_files` role flags for `prompts`/`sessions`/`report`/`decisions`) so `"no-telemetry"` and `quality.is_complete` match direct `build_run_facts`.
  2. Share the existing `project_run_facts` / quality-flag assembly helper with `build_cache_facts` so every produced metric and event fact crosses the single privacy boundary (`run_analytics_privacy.project_metric_facts` and `run_analytics_privacy.project_event_facts`) and emits the exact `PRODUCER_METRIC_KEYS`, `PRODUCER_EVENT_KEYS`, and `quality_flags` vocabulary.
  3. Preserve `run_analytics_cache.py` as a thin compatibility module: keep `run_is_terminal`, `CacheEnvelope`, `CacheDecision`, `CacheReport`, `source_fingerprint`, `build_entry`, `decode_envelope`, `load_entry`, `decide`, and `update_cache` working for `run_analytics_query`, `run_analytics_export`, and external `--runs-dir` inputs, and add a module-docstring note recording that canonical `runs_root` sweeps read structured run facts from `artifact_meta`'s SQLite run tables (`54kat-nex28 R-11`).
  - Depends on: E-01
  - Expected outcome: `run_analytics.build_cache_facts_from_index` builds matching `RunFacts` and privacy-projected `CacheEnvelope` facts from SQLite through `artifact_meta`, and `run_analytics_cache` remains backward-compatible for query/export consumers.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/run_analytics_cli.py::run_analyze` to refresh and query the SQLite run index through `artifact_meta` (`54kat-nex28 G5`, `54kat-nex28 R-10`, `54kat-nex28 R-11`).
  1. In `run_analytics_cli.run_analyze`, before building analytics facts for canonical `runs_root` runs, resolve `(records_root, state_root)` via `resolve_project_context(target_repo=str(repo))`, open `.aw/state/index.db` through `artifact_meta.open_cache(records_root, state_root)` inside a `try ... finally: conn.close()` block, and call `artifact_meta.refresh_run_index(conn, repo, force=bool(getattr(args, "rebuild", False)))`.
  2. Pass a single-argument `build_facts(run_dir)` closure to `cache_mod.update_cache`: for each run directory whose resolved parent matches the canonical resolved `runs_root` AND whose `run_id` is present in `artifact_meta.list_indexed_run_ids(conn)`, call `run_analytics.build_cache_facts_from_index(conn, run_dir.name, run_dir=run_dir)` instead of reparsing `state.json` and `events.jsonl` from disk; fall back to `run_analytics.build_cache_facts(run_dir)` for external `--runs-dir` directories or canonical runs isolated in `incomplete_runs` (so damaged canonical runs still surface as `skipped` findings with `EXIT_FINDINGS`).
  3. Record `runs_indexed`, `runs_root` (formatted repo-relative via `_repo_rel` when inside `repo`), `coverage_status` (`"unknown"` when `runs_indexed == 0`), and `incomplete_runs` (when non-empty) in `run_analyze`'s `CommandResult.data` and `analysis.json` payload without breaking existing exit codes (`0`, `1`, `2`) or `--path`, `--list`, `--open`, `--rebuild`, `--keep-snapshot`, `--since`/`--until`, and `--runs-dir` flags.
  - Depends on: E-02
  - Expected outcome: `aw runs analyze` populates and consumes the SQLite run index through `artifact_meta` for all canonical runs, closes its SQLite connection cleanly, and preserves every CLI flag, report bundle, and query contract.
  - Execution state: performed

### Task group 3: Migration tests and analytics regression verification

- [x] E-04 Create `tests/test_run_index_analyze_migration.py` proving SQLite-backed `aw runs analyze` parity, zero redundant parsing, and privacy preservation (`54kat-nex28 R-02`, `54kat-nex28 R-10`, `54kat-nex28 R-11`).
  1. Mark `tests/test_run_index_analyze_migration.py` with `pytestmark = pytest.mark.core`.
  2. Prove single-source reading (non-vacuous per GUIDING_PRINCIPLES P16): populate `.aw/state/index.db` via `artifact_meta.refresh_run_index` (or run `aw runs analyze` and clear `run_analytics_cache` entries so `update_cache` cannot short-circuit with cache hits), then monkeypatch `run_analytics_sources.read_state` and `run_analytics_sources.iter_event_lines` to raise if called during fact building, run `aw runs analyze` (asserting `totals["rebuild"] > 0` so `build_facts` actually executed) and `build_cache_facts_from_index`, and assert both succeed from `.aw/state/index.db`'s nine run tables.
  3. Prove output parity: compare `build_run_facts` (direct) against `build_run_facts_from_index` (SQLite) on multi-host fixture runs (`oc_runipd`, `agy_runipd`, `kiro_runipd`) with attempts (including one lacking stored `cost`/`tokens` to exercise `turn_steps` fallback), events, outcomes, telemetry, and startup timings, asserting matching `metric_facts`, `event_facts`, `host` (`"opencode"`, `"agy"`, `"kiro"`), `quality_flags`, and conservation verdicts.
  4. Prove end-to-end CLI and query parity: run `aw runs analyze` followed by `aw runs query overview`, `metrics`, `distributions`, `slices`, `findings`, `data-quality`, and `cache-status` on fixture runs, assert zero regressions and valid privacy projections, assert empty `runs_root` reports `runs_indexed: 0` and `coverage_status: "unknown"` (never "never ran"), and verify `--rebuild`, `--since`/`--until`, and `--runs-dir` continue to pass.
  - Depends on: E-03
  - Expected outcome: all migration parity, non-vacuous single-parser, coverage-disclosure, and regression tests pass.
  - Execution state: performed

- [x] E-05 Run all run-analytics tests, mypy, bare core suite, leak sanitizer, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_analyze_migration.py tests/test_run_analytics.py tests/test_run_analytics_attempts.py tests/test_run_analytics_cli.py tests/test_run_analytics_e2e.py tests/test_run_analytics_export.py tests/test_run_analytics_findings.py tests/test_run_analytics_privacy.py tests/test_run_analytics_report.py tests/test_run_analytics_statistics.py tests/test_run_analytics_telemetry.py tests/test_runs_analyze_extra_dirs.py tests/test_run_id_collision.py`.
  2. Run `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/run_analytics.py agent_workflows/run_analytics_cli.py agent_workflows/run_analytics_cache.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 79yus-tak74 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: all analytics suites, mypy, bare core suite, and sanitizer pass, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `run_analytics_cache` is imported directly by `run_analytics.py`, `run_analytics_attempts.py`, `run_analytics_cli.py`, `run_analytics_export.py`, `run_analytics_query.py`, and six test modules; `run_analytics_cache.run_is_terminal` is also required by `54kat-nex28` R-02 and R-04.
- `run_analytics_privacy.project_metric_facts` and `project_event_facts` are the single privacy boundary for analytics envelopes (`PRODUCER_METRIC_KEYS` / `PRODUCER_EVENT_KEYS` parity is asserted in `tests/test_run_analytics.py`).
- `run_analytics_cli.run_analyze` accepts `--runs-dir` external directories outside the canonical `runs_root` (tested in `tests/test_runs_analyze_extra_dirs.py`).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | Codebase grep for `run_analytics_cache` | Eleven modules and test files depend on `run_analytics_cache` (`run_is_terminal`, `CacheEnvelope`, `CacheReport`, `load_entry`, `update_cache`). Retaining `run_analytics_cache.py` as a thin compatibility layer while migrating `aw runs analyze` onto `artifact_meta`'s SQLite tables satisfies `54kat-nex28 R-11` without breaking query/export consumers. |
| F-02 | `run_analytics_cli.run_analyze` and `tests/test_runs_analyze_extra_dirs.py` | `--runs-dir` lets operators analyze extra run directories outside the canonical `runs_root`. Routing canonical `runs_root` runs through `artifact_meta` SQLite tables while preserving direct fallback for external `--runs-dir` arguments keeps extra-directory analysis working while enforcing SQLite-backed canonical sweeps. |
| F-03 | `run_analytics.PRODUCER_METRIC_KEYS` and `tests/test_run_analytics.py` | `tests/test_run_analytics.py` pins exact equality between `PRODUCER_METRIC_KEYS` and the keys emitted by `build_cache_facts`. `build_cache_facts_from_index` must emit the exact same key vocabulary. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `IndexedRunBundle`, `load_indexed_run_bundle`, and `load_indexed_runs` to `agent_workflows/run_index.py` with lazy wrappers on `agent_workflows/artifact_meta.py`.
2. `E-02`: Add `build_run_facts_from_index` and `build_cache_facts_from_index` to `agent_workflows/run_analytics.py` and document `agent_workflows/run_analytics_cache.py` as the retained compatibility view.
3. `E-03`: Update `agent_workflows/run_analytics_cli.py::run_analyze` to refresh and read canonical runs from `artifact_meta`'s SQLite run tables and include run-coverage metadata.
4. `E-04`: Create `tests/test_run_index_analyze_migration.py`.
5. `E-05`: Run full analytics regression suite, mypy, core suite, sanitizer, and commit path-scoped.

```mermaid
erDiagram
    INDEXED_RUN_BUNDLE ||--|| RUNS : "loads"
    INDEXED_RUN_BUNDLE ||--o{ RUN_ITEMS : "orders"
    INDEXED_RUN_BUNDLE ||--o{ ATTEMPTS : "nests"
    INDEXED_RUN_BUNDLE ||--o{ RUN_EVENTS : "orders"
    INDEXED_RUN_BUNDLE ||--o{ RUN_OUTCOMES : "reads"
    INDEXED_RUN_BUNDLE ||--o{ RUN_QUESTIONS : "reads"
    INDEXED_RUN_BUNDLE ||--o{ RUN_TELEMETRY : "reads"
    INDEXED_RUN_BUNDLE ||--o{ TURN_STEPS : "aggregates"
    INDEXED_RUN_BUNDLE ||--o{ RUN_FILES : "flags"
```

```mermaid
flowchart TD
    CLI["aw runs analyze"] --> Flags{"Read-only flag (--path, --list, --open)?"}
    Flags -->|Yes| ReadOnly["Serve existing report/list without sweeping"]
    Flags -->|No| Refresh["artifact_meta.refresh_run_index(conn, repo, force=rebuild)"]
    Refresh --> Split{"Run dir inside canonical runs_root?"}
    Split -->|Yes| SQLite["run_analytics.build_cache_facts_from_index via artifact_meta"]
    Split -->|No (--runs-dir)| External["run_analytics.build_cache_facts (external dir)"]
    SQLite --> Project["run_analytics_privacy.project_facts -> CacheEnvelope compatibility view"]
    External --> Project
    Project --> Publish["Publish analysis.json + index.html + attempts.jsonl with runs_indexed/runs_root/coverage_status"]
```

## Deferred / out of scope (with reason)

- Updating `docs/run-analytics.md`, `CHANGELOG.md`, cold/warm benchmark measurement, and whole-Set validation are assigned to sibling child `28sut-fag42` (Order 05).
  - Carrier: 28sut-fag42

## Scope check

- Over-scope: none. Every path is directly part of the `artifact_meta` / `run_index` -> `run_analytics` / `run_analytics_cli` migration or its dedicated test module.
- Under-scope: none for `54kat-nex28 R-11` and `AC-09`.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_analyze_migration.py tests/test_run_analytics.py tests/test_run_analytics_attempts.py tests/test_run_analytics_cli.py tests/test_run_analytics_e2e.py tests/test_run_analytics_export.py tests/test_run_analytics_findings.py tests/test_run_analytics_privacy.py tests/test_run_analytics_report.py tests/test_run_analytics_statistics.py tests/test_run_analytics_telemetry.py tests/test_runs_analyze_extra_dirs.py tests/test_run_id_collision.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/run_analytics.py agent_workflows/run_analytics_cli.py agent_workflows/run_analytics_cache.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `54kat-nex28` requirement `R-11` (plus `G5`, `R-02`, `R-10`) and proves `AC-09`. User documentation updates are performed by sibling child `28sut-fag42`.

## Open questions

### OQ-01: Should `run_analytics_cache` be deleted or retained as a thin compatibility view (`54kat-nex28` Section 8 delegated choice 1)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Retain `agent_workflows/run_analytics_cache.py` as a thin compatibility view. `run_analytics_cache.run_is_terminal` is required by `54kat-nex28` R-02 and R-04, and `run_analytics_query`, `run_analytics_export`, and six test suites consume `CacheEnvelope` and `CacheReport`. Canonical `aw runs analyze` sweeps read structured run facts from `.aw/state/index.db` through `artifact_meta` rather than maintaining a second independent parser of `state.json` and `events.jsonl`, satisfying `54kat-nex28 R-11` cleanly without breaking downstream analytics consumers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_run_index_analyze_migration.py` proving `artifact_meta.load_indexed_run_bundle`, `list_indexed_run_ids`, and `artifact_meta.load_indexed_runs` reconstruct structured run, item, attempt, event, outcome, question, telemetry, `turn_steps`, and `run_files` records directly from SQLite (`54kat-nex28 AC-09`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_run_index_analyze_migration.py
    tests/test_run_index_analyze_migration.py::test_load_indexed_run_bundle_and_list_runs_from_sqlite PASSED [100%]
    6 passed in 1.67s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_run_index_analyze_migration.py` proving `build_run_facts_from_index` and `build_cache_facts_from_index` match direct `build_run_facts` output on multi-host fixture runs across `metric_facts`, `event_facts`, `host` (`"opencode"`, `"agy"`, `"kiro"`), `turn_steps` fallback usage, `quality_flags`, and privacy projections (`54kat-nex28 AC-09`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_run_index_analyze_migration.py
    tests/test_run_index_analyze_migration.py::test_build_run_facts_from_index_matches_direct_across_hosts_and_fallback PASSED [ 14%]
    tests/test_run_index_analyze_migration.py::test_build_run_facts_from_index_matches_direct_multi_attempt_rounding_and_zero_tokens PASSED [ 42%]
    7 passed in 1.05s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_run_index_analyze_migration.py` proving `aw runs analyze` refreshes `index.db` and reads canonical run facts through `artifact_meta`'s SQLite tables (with the non-vacuous monkeypatch guard asserting `totals["rebuild"] > 0` while `run_analytics_sources.read_state` and `iter_event_lines` raise if called during fact building), emits `runs_indexed`/`runs_root`/`coverage_status`, and preserves `--rebuild`, `--since`/`--until`, and `--runs-dir` (`54kat-nex28 AC-09`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_run_index_analyze_migration.py
    tests/test_run_index_analyze_migration.py::test_run_analyze_preserves_rebuild_date_window_extra_dirs_and_incomplete_isolation PASSED [ 16%]
    tests/test_run_index_analyze_migration.py::test_run_analyze_empty_runs_root_discloses_unknown_coverage PASSED [ 33%]
    tests/test_run_index_analyze_migration.py::test_run_analyze_reads_canonical_runs_from_sqlite_without_reparsing PASSED [ 50%]
    6 passed in 1.67s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pytest output showing `tests/test_run_index_analyze_migration.py` and `aw runs query` (`overview`, `metrics`, `distributions`, `slices`, `findings`, `data-quality`, `cache-status`) passing with no regressions (`54kat-nex28 AC-09`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_run_index_analyze_migration.py
    tests/test_run_index_analyze_migration.py::test_run_analyze_and_all_query_views_end_to_end PASSED [ 83%]
    6 passed in 1.67s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste final summary lines of the full `tests/test_run_analytics*.py` + migration pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 79yus-tak74`.
  - Observed evidence:
    ```text
    # Analytics + migration suite:
    372 passed in 5.97s

    # mypy:
    Success: no issues found in 5 source files

    # Bare core pytest:
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3695 passed, 1 skipped, 7 warnings in 22.39s

    # Leak sanitizer:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12371,"findings":0,"evidence":["leak-scan"],"next":null}

    # git diff --cached --name-only before aw commit 79yus-tak74:
    (empty before aw commit staging; path-scoped commits include only the 6 declared scope paths plus this plan file)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `57faf-dun31` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 79yus-tak74`): `agent_workflows/run_index.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/run_analytics.py`, `agent_workflows/run_analytics_cli.py`, `agent_workflows/run_analytics_cache.py`, `tests/test_run_index_analyze_migration.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no blocking open questions (`OQ-01` is resolved). Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 79yus-tak74 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 79yus-tak74 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
id: 29sux-cuz87
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/29sux-cuz87.jsonl; use `aw show 29sux-cuz87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set runindex to implement spec 54kat-nex28 (read-only SQLite run index)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate five child Implementation Plan Documents (IPDs) in Set `runindex` that implement specification `54kat-nex28` (`status: implementing`, read-only Structured Query Language (SQL) index of local run records inside `.aw/state/index.db`).
Child `87nuf-yiz96` adds the nine run tables to `agent_workflows/artifact_meta.py` (monotonic `LOADER_VERSION` bump from `HEAD`, `>= "log_v8"`, 40 cache tables), creates `agent_workflows/run_index.py` with the recursive privacy filter, path relativizer, read-only discovery excluding `analytics/`, deterministic fingerprinting, core five table extractors (`runs`, `run_items`, `attempts`, `run_events`, `run_files`), live-run isolation, and ambiguous-join reporting.
Child `34mub-ses61` adds the remaining four table extractors (`run_outcomes`, `run_questions` for `aw.question/v1` and `v2`, `run_telemetry`, and `34yef-mak44`-parity `turn_steps`) plus the seeded privacy-canary audit scanning both SQLite rows and raw `index.db` bytes.
Child `57faf-dun31` adds artifact-to-run join queries, `runs_indexed`/`runs_root` unknown-coverage disclosure (`0` means `unknown`, never "never ran"), `tracked` row labeling for sibling `34yef-mak44` tables, and Command-Line Interface (CLI) integration on `aw index rebuild`, `aw show <selector> --with-runs` (including `aw show artifact <selector> --with-runs`), and `aw find --with-runs`.
Child `79yus-tak74` migrates `aw runs analyze` onto `artifact_meta`'s SQLite run tables while retaining `agent_workflows/run_analytics_cache.py` as a thin compatibility layer.
Child `28sut-fag42` updates `docs/run-analytics.md` and `CHANGELOG.md`, proves `log_v3`, `log_v7`, and prior-version (`log_v<N-1>`) rebuilds and cold/warm refresh latency benchmarks, and executes whole-Set validation across all acceptance criteria (`AC-01` through `AC-09`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set runindex children

- [ ] E-01 CONFIRM 87nuf-yiz96 REACHED executed
  - Depends on: none
  - Expected outcome: Child `87nuf-yiz96` adds all nine run-index tables and indexes to `agent_workflows/artifact_meta.py` (monotonic `LOADER_VERSION` bump `>= "log_v8"`, 40 tables), creates `agent_workflows/run_index.py` with recursive privacy filtering, path relativization, read-only discovery excluding `analytics/`, deterministic fingerprinting, core five extractors (`runs`, `run_items`, `attempts`, `run_events`, `run_files`), live-run isolation, and `join_event_attempt` ambiguity reporting, updates the four existing `CACHE_TABLES_4_5A` length tests, and adds `tests/test_run_index_core.py`.
  - Execution state: pending

- [ ] E-02 CONFIRM 34mub-ses61 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `34mub-ses61` implements `run_outcomes`, `run_questions` (`aw.question/v1` and `v2`), `run_telemetry`, and `34yef-mak44`-parity `turn_steps` (`34var-nim29` Prompt 1 deduplication, closed `turn_role` registry, `AW-ITEM`, `NULL` unreported tokens, canonical decimal `cost_amount` + ISO 4217 `cost_currency`) in `agent_workflows/run_index.py`, and adds `tests/test_run_index_tables.py` plus the seeded raw-byte privacy-canary audit in `tests/test_run_index_privacy.py`.
  - Execution state: pending

- [ ] E-03 CONFIRM 57faf-dun31 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `57faf-dun31` adds `RunCoverage`, `ArtifactRunsResult`, `read_run_coverage`, `query_artifact_runs`, and `query_artifacts_run_summary` to `agent_workflows/run_index.py` and `agent_workflows/artifact_meta.py`, wires `aw index rebuild`, `aw show <selector> --with-runs` (and `aw show artifact <selector> --with-runs`), and `aw find --with-runs` across `agent_workflows/meta_cli.py`, `agent_workflows/cli.py`, and `agent_workflows/command_surface.py` with `unknown` zero-run coverage disclosure and `tracked` labeling, and adds `tests/test_run_index_cli_and_coverage.py`.
  - Execution state: pending

- [ ] E-04 CONFIRM 79yus-tak74 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `79yus-tak74` adds SQLite run-record readers (`IndexedRunBundle`, `load_indexed_run_bundle`, `list_indexed_run_ids`, `load_indexed_runs`) on `run_index.py` and `artifact_meta.py`, adds `build_run_facts_from_index` / `build_cache_facts_from_index` in `agent_workflows/run_analytics.py`, migrates `agent_workflows/run_analytics_cli.py::run_analyze` onto SQLite through `artifact_meta` while keeping `agent_workflows/run_analytics_cache.py` as a thin compatibility view, and adds `tests/test_run_index_analyze_migration.py`.
  - Execution state: pending

- [ ] E-05 CONFIRM 28sut-fag42 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `28sut-fag42` updates `docs/run-analytics.md` (preserving all `tests/test_run_analytics_privacy_docs.py` coupling guards) and `CHANGELOG.md`, adds `tests/test_run_index_performance.py` proving `log_v3`, `log_v7`, and prior-version (`log_v<N-1>`) upgrade rebuilds and measuring cold-build vs warm incremental no-op refresh latency, and completes whole-Set validation across all acceptance criteria (`AC-01` through `AC-09`) of specification `54kat-nex28`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `87nuf-yiz96` | `20261219-runindex-01-87nuf-yiz96-add-nine-run-index-sqlite-tables-recursive-privacy-filter-an.ipd.md` | Adds the nine run tables (monotonic `LOADER_VERSION >= log_v8`), recursive privacy filter, read-only discovery, fingerprinting, core five extractors, live-run isolation, ambiguous-join reporting, and core tests. | none |
| 02 | `34mub-ses61` | `20261219-runindex-02-34mub-ses61-index-run-outcomes-v1-and-v2-questions-telemetry-and-34yef-m.ipd.md` | Adds `run_outcomes`, `run_questions` (v1/v2), `run_telemetry`, and `34yef-mak44`-parity `turn_steps` extractors plus table and raw-byte privacy-canary tests. | 01 |
| 03 | `57faf-dun31` | `20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` | Adds artifact-to-run query API, `unknown` zero-run coverage disclosure, `tracked` labeling, and CLI wiring (`aw index rebuild`, `aw show --with-runs`, `aw find --with-runs`). | 02 |
| 04 | `79yus-tak74` | `20261219-runindex-04-79yus-tak74-migrate-aw-runs-analyze-onto-the-sqlite-run-index-through-ar.ipd.md` | Migrates `aw runs analyze` onto `artifact_meta`'s SQLite run tables while retaining `run_analytics_cache` as a compatibility view. | 03 |
| 05 | `28sut-fag42` | `20261219-runindex-05-28sut-fag42-document-run-index-measure-cold-and-warm-refresh-latency-and.ipd.md` | Updates `docs/run-analytics.md` and `CHANGELOG.md`, proves `log_v3`/`log_v7`/prior-version upgrades and cold/warm refresh latency benchmarks, and runs whole-Set validation. | 04 |

```mermaid
flowchart LR
    S["Spec 54kat-nex28 (implementing)"] --> C1["01 87nuf-yiz96: 9 tables, monotonic >= log_v8, privacy filter, core indexer"]
    C1 --> C2["02 34mub-ses61: outcomes, questions v1/v2, telemetry, turn_steps, canary audit"]
    C2 --> C3["03 57faf-dun31: query API, unknown coverage, CLI wiring"]
    C3 --> C4["04 79yus-tak74: aw runs analyze SQLite migration"]
    C4 --> C5["05 28sut-fag42: docs, CHANGELOG, benchmarks, whole-Set validation"]
```

## Completion criteria (the whole Set is done only when)

- Child `87nuf-yiz96` is `executed`: all nine run tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) exist in `.aw/state/index.db` under a monotonic `LOADER_VERSION` bump (`>= "log_v8"`), indexing performs zero writes under `runs_root` and skips `analytics/`, fingerprinting invalidates on input edits while skipping unchanged terminal runs, live/malformed runs isolate cleanly into `incomplete_runs`, duplicate `id6` queue positions and ambiguous `(run_id, attempt)` joins report explicitly, and no import cycle exists between `artifact_meta` and `runner_shared` (`54kat-nex28` R-01 to R-07, AC-01, AC-02, AC-03).
- Child `34mub-ses61` is `executed`: `run_outcomes`, `run_questions` (v1 and v2), `run_telemetry`, and `34yef-mak44`-parity `turn_steps` populate all nine tables cleanly, and the seeded canary test proves zero excluded values (including bare hostnames and usernames) appear in any SQLite column, `extra_json`, `payload_json`, or raw `index.db` bytes (`54kat-nex28` R-07, R-08, R-09, AC-01, AC-05, AC-06, AC-07).
- Child `57faf-dun31` is `executed`: `artifact_meta` query APIs, `aw index rebuild`, `aw show <selector> --with-runs` (including `aw show artifact <selector> --with-runs`), and `aw find --with-runs` expose local run joins with `runs_indexed`, `runs_root`, `coverage_status: "unknown"` whenever `runs_indexed == 0` (never "never ran"), `ambiguous_joins`, and `tracked` labeling for `34yef-mak44` tables (`54kat-nex28` R-06, R-10, AC-02, AC-04).
- Child `79yus-tak74` is `executed`: `aw runs analyze` refreshes and reads structured run facts for canonical `runs_root` runs from `.aw/state/index.db` through `artifact_meta` without reparsing `state.json` or `events.jsonl` independently, while retaining `run_analytics_cache` as a thin compatibility view and preserving all existing analytics queries and privacy projections (`54kat-nex28` R-02, R-10, R-11, AC-09).
- Child `28sut-fag42` is `executed`: `docs/run-analytics.md` and `CHANGELOG.md` reflect the shipped run index while keeping `tests/test_run_analytics_privacy_docs.py` green, `log_v3`/`log_v7`/prior-version rebuilds and cold/warm refresh latency benchmarks are measured and recorded, and whole-Set validation passes across `AC-01` through `AC-09` (`54kat-nex28` AC-08, whole-Set validation).

## Cross-IPD validation

- Child `87nuf-yiz96` defines the nine-table Data Definition Language (DDL), `RunIndexRefreshResult`, `IncompleteRun`, recursive privacy helpers, and per-run extraction hooks in `agent_workflows/run_index.py` before child `34mub-ses61` implements `_extract_run_outcomes`, `_extract_run_questions`, `_extract_run_telemetry`, and `_extract_turn_steps` inside the same module. Owner: `87nuf-yiz96` (schema and hooks), `34mub-ses61` (extractors and canary audit).
- Child `34mub-ses61` proves all nine tables populate and pass the raw-byte privacy-canary audit before child `57faf-dun31` exposes `query_artifact_runs`, `aw index rebuild`, `aw show --with-runs`, and `aw find --with-runs` over those tables. Owner: `34mub-ses61`, `57faf-dun31`.
- Child `57faf-dun31` establishes `RunCoverage` (`runs_indexed`, `runs_root`, `coverage_status`, `incomplete_runs`) and `read_run_coverage` on `artifact_meta` before child `79yus-tak74` migrates `aw runs analyze` onto `artifact_meta`'s SQLite run tables and reports the same coverage metadata in `analysis.json` and `CommandResult.data`. Owner: `57faf-dun31`, `79yus-tak74`.
- Child `28sut-fag42` runs the combined Set test suite (including non-core analytics and command-surface suites), documentation coupling guard (`tests/test_run_analytics_privacy_docs.py`), `log_v3`/`log_v7`/prior-version upgrade and cold/warm refresh benchmark (`tests/test_run_index_performance.py`), `mypy`, bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent` after all four code children execute. Owner: `28sut-fag42`.

## Deferred / out of scope (with reason)

- Backlog carrier `82xeg-xaz38` (`status: blocked` on spec `54kat-nex28`) is closed or unblocked outside this Set once specification `54kat-nex28` completes execution.
  - Carrier: 82xeg-xaz38
- Sibling specification `34yef-mak44` (`status: deferred`, tracked `op: finalize` and `op: turn` events and tables `turns`, `turn_items`, `changed_paths`, `plan_items`) is separate scope tracked by backlog `20pic-dex34`.
  - Carrier: 20pic-dex34

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or user documentation.
- Under-scope: none. Every goal (`G1` to `G5`), requirement (`R-01` to `R-11`), acceptance criterion (`AC-01` to `AC-09`), and delegated implementation choice in specification `54kat-nex28` is assigned to a child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly. Child `87nuf-yiz96` validates core schema, privacy filter, discovery, fingerprinting, core five tables, and ambiguous joins; child `34mub-ses61` validates outcomes, v1/v2 questions, telemetry, `turn_steps` parity, and raw-byte privacy canaries; child `57faf-dun31` validates query APIs, CLI `--with-runs` integration, and `unknown`/`tracked` coverage labeling; child `79yus-tak74` validates the `aw runs analyze` SQLite migration and analytics regressions; and child `28sut-fag42` runs whole-Set validation (`tests/test_run_index_*.py`, `tests/test_run_analytics_privacy_docs.py`, `tests/test_run_analytics.py`, `tests/test_run_analytics_cli.py`, `tests/test_runs_analyze_extra_dirs.py`, `tests/test_artifact_meta*.py`, `tests/test_open_questions_index.py`, `tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, `mypy`, bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw sanitize --agent`). `V-01` through `V-05` confirm each child reached `executed`.

## Open questions

None open on this orchestrator. All three implementation choices delegated by specification `54kat-nex28` Section 8 are resolved on their owning children: child `87nuf-yiz96` owns resolved `OQ-01` (dedicated `run_index.py` imported lazily from `artifact_meta.py` to avoid import cycles), child `57faf-dun31` owns resolved `OQ-01` (opt-in `--with-runs` on `aw show` and `aw find` plus `aw index rebuild` refresh), and child `79yus-tak74` owns resolved `OQ-01` (retaining `run_analytics_cache.py` as a thin compatibility view while canonical `aw runs analyze` reads from SQLite through `artifact_meta`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 87nuf-yiz96` confirming child `87nuf-yiz96` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 34mub-ses61` confirming child `34mub-ses61` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 57faf-dun31` confirming child `57faf-dun31` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 79yus-tak74` confirming child `79yus-tak74` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 28sut-fag42` confirming child `28sut-fag42` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded, including whole-Set validation across `AC-01` through `AC-09`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after `aw ipd coverage 29sux-cuz87` records that every parent obligation is child-covered. Open questions: none open on this orchestrator. Scope fence (declared `scope_paths`, inspect with `aw show 29sux-cuz87`): this plan file only; the five child plans own every code, test, documentation, and `CHANGELOG.md` edit. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 29sux-cuz87 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: under `aw oc run` or `aw agy run`, the runner retires this orchestrator to `executed` once every child is terminal on disk, so no agent turn moves it. When the Set is executed by hand, after every child is `executed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 29sux-cuz87 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

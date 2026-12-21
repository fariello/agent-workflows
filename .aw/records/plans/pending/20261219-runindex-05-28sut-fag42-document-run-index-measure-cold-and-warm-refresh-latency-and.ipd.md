---
id: 28sut-fag42
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/28sut-fag42.jsonl; use `aw show 28sut-fag42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document run index, measure cold and warm refresh latency, and validate Set runindex

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Finish Set `runindex` for specification `54kat-nex28`: update `docs/run-analytics.md` and `CHANGELOG.md` to document the shipped read-only Structured Query Language (SQL) run index and `aw runs analyze` migration, add `tests/test_run_index_performance.py` proving clean cache upgrades from `log_v3`, `log_v7`, and the immediately preceding `LOADER_VERSION` (monotonic `>= log_v8`) and measuring cold-build versus warm incremental no-op refresh latency, and execute whole-Set validation mapping every acceptance criterion (`AC-01` through `AC-09`) of specification `54kat-nex28` to passing tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User documentation and changelog

- [ ] E-01 Update `docs/run-analytics.md` to document the nine read-only SQLite run-index tables, the privacy boundary, coverage disclosure, and the `aw runs analyze` SQLite migration (`54kat-nex28 G2`, `54kat-nex28 G3`, `54kat-nex28 G5`, `54kat-nex28 R-10`, `54kat-nex28 R-11`).
  1. Follow `.aw/system/workflows/technical-writing/technical-writing.md` and write zero em or en dashes in `docs/run-analytics.md`.
  2. Document under the existing storage, cache, commands, agent-surface, and privacy sections (preserving all seven required headings, all four no-anonymity/no-causation phrases, all six provenance tokens, and every coupling anchor asserted by `tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests`):
     - The nine read-only SQLite run tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) inside the local disposable `.aw/state/index.db` cache, refreshed read-only from `<resolved-runs-root>` while skipping `<resolved-runs-root>/analytics/` and writing nothing under `<resolved-runs-root>` outside `analytics/`. Clarify in the storage and agent-surface sections that `aw runs analyze` refreshes `.aw/state/index.db` alongside `analytics/` while `aw runs query` remains allowlisted with no SQL input.
     - The `run_analytics_cache` compatibility layer retained for `aw runs query`, `aw runs export`, and external `--runs-dir` inputs while canonical `aw runs analyze` reads structured run facts through `artifact_meta`.
     - The Command-Line Interface (CLI) join and rebuild surfaces (`aw index rebuild`, which refreshes the nine run tables alongside tracked metadata and keeps exit `0` on empty `runs_root` or warning-only `incomplete_runs`; `aw show <selector> --with-runs` and `aw show artifact <selector> --with-runs`, refused on non-artifact `aw show` views; and `aw find --with-runs` with `--json`, `--agent`, and text output) plus the explicit coverage disclosure rule (`runs_indexed == 0` means `unknown`, never "never ran", and `tracked` labels distinguish `34yef-mak44` tracked tables when present).
     - The recursive privacy boundary of the SQLite run index: minimized and redacted (stripping session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths), NOT anonymous and NOT cleared for public export without `aw runs export`. Do not alter the exact covered/blind-spot bullet lists after `"at fail severity:"` or `"does NOT look for the other"`, and never write any of the four forbidden sanitizer-pass claims (`"passes the sanitizer"`, `"passed the sanitizer"`, `"sanitizer-clean"`, `"verified clean by the sanitizer"`).
  - Depends on: none
  - Expected outcome: `docs/run-analytics.md` documents the shipped SQLite run index accurately while keeping every test in `tests/test_run_analytics_privacy_docs.py` passing.
  - Execution state: pending

- [ ] E-02 Add a `- Added:` changelog entry to `CHANGELOG.md` under `## 2.0.0 (pending)` (`54kat-nex28 R-03`, `54kat-nex28 R-11`).
  1. Write a concise, accurate `- Added:` bullet (no em or en dashes) summarizing the read-only nine-table SQLite run index in `.aw/state/index.db` recording the actual bumped `agent_workflows/artifact_meta.py::LOADER_VERSION` on `HEAD` (`>= "log_v8"`, for example `"log_v8"` or `"log_v9"` if concurrent plan `99dob-kab27` landed first), recursive privacy filtering and path relativization, deterministic fingerprinting and live-run isolation, `runs_indexed`/`runs_root` unknown-coverage disclosure on `aw index rebuild`, `aw show --with-runs`, and `aw find --with-runs`, and migrating `aw runs analyze` onto `artifact_meta`'s SQLite run tables (specification `54kat-nex28`, Set `runindex`: plans `87nuf-yiz96`, `34mub-ses61`, `57faf-dun31`, `79yus-tak74`, and `28sut-fag42`).
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` records the shipped run-index feature and its exact `LOADER_VERSION` accurately under the pending release section.
  - Execution state: pending

### Task group 2: Upgrade and performance verification

- [ ] E-03 Create `tests/test_run_index_performance.py` and record cold-build and warm incremental no-op refresh timings (`54kat-nex28 G4`, `54kat-nex28 R-03`, `54kat-nex28 R-04`).
  1. Create `tests/test_run_index_performance.py` (marked `pytestmark = pytest.mark.core`) proving:
     - Monotonic loader version and automatic cache rebuild: assert `meta.LOADER_VERSION.startswith("log_v")` and `int(meta.LOADER_VERSION.removeprefix("log_v")) >= 8`. Seed valid `meta.records_root` plus historical `schema_hash` (following `tests/test_open_questions_index.py::test_log_v3_cache_rebuilds_cleanly_to_log_v4`, dropping the run tables so rebuild is proven to come from the `LOADER_VERSION` hash mismatch rather than a missing `records_root`) for simulated `log_v3`, simulated `log_v7`, and (when `N > 8`) the immediately preceding `log_v<N-1>` `.aw/state/index.db` files. Assert opening each cache via `artifact_meta.open_cache` triggers automatic rebuild to `meta.compute_schema_hash()` with all 40 `meta.CACHE_TABLES_4_5A` tables (including all nine `meta.RUN_INDEX_TABLES`) present, usable by `refresh_run_index`, and with tracked records preserved.
     - Cold-build versus warm incremental no-op refresh on a lightweight multi-run fixture (25 terminal runs across `oc`, `agy`, and `kiro` hosts, each with queue items, attempts, `events.jsonl`, `outcomes/`, `questions/` v1 and v2, `telemetry/`, `collections/`, prompts, and session logs, sized to finish well within the 30-second core wall-time budget): assert cold `refresh_run_index` indexes every run (`refreshed_runs == 25`, `skipped_runs == 0`, `runs_indexed == 25`); assert warm incremental no-op `refresh_run_index` skips every unchanged terminal run (`refreshed_runs == 0`, `skipped_runs == 25`, `deleted_runs == 0`, `runs_indexed == 25`) with zero calls to `runner_shared.load_state` (verified via spy/monkeypatch); and assert the minimum of 3 `time.perf_counter()` warm no-op trials is strictly lower than the cold build time (matching `tests/test_query_commands_perf.py` best-of-N timing to prevent single-trial parallel scheduling flakes).
  2. Run a one-shot Python benchmark command during execution (in-process, opening its SQLite `index.db` strictly inside a `tempfile.TemporaryDirectory()` so it never mutates the checkout's `.aw/state/index.db` and writes zero files under `runs_root`, reading `runner_shared.state_root(repo)` if populated or a 25-run temporary fixture if the isolated lane has zero local runs). Format `runs_root` in standard output (stdout) as a repo-relative Portable Operating System Interface (POSIX) path when contained inside `repo`, or a sanitized label (`<external-runs-root>` or `<temp-25-run-fixture>`) when outside `repo` so the printed line (`runs_root`, `runs_indexed`, `cold_build_seconds`, `warm_noop_refresh_seconds`) can be pasted verbatim into `V-03` without leaking local absolute paths or failing `aw sanitize --agent`.
  - Depends on: E-02
  - Expected outcome: `tests/test_run_index_performance.py` passes deterministically within the core budget, and sanitized cold vs warm refresh timings are measured and recorded.
  - Execution state: pending

### Task group 3: Whole-Set validation and path-scoped commit

- [ ] E-04 Run whole-Set validation across all Set `runindex` tests, type checks, doc coupling guards, repository checks, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py tests/test_run_index_performance.py tests/test_run_analytics_privacy_docs.py tests/test_run_analytics.py tests/test_run_analytics_cli.py tests/test_runs_analyze_extra_dirs.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py`.
  2. Run `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/run_analytics.py agent_workflows/run_analytics_cli.py agent_workflows/run_analytics_cache.py`.
  3. Run bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 28sut-fag42 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: every test suite, type check, documentation guard, repository check, and leak check passes, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `CHANGELOG.md` records upcoming changes under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- `tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests` enforces strict structural and set-equality coupling on `docs/run-analytics.md` (seven required headings, exact covered/blind-spot bullets after `"at fail severity:"` and `"does NOT look for the other"`, four mandatory no-anonymity/no-causation phrases, six provenance tokens, and zero occurrences of four forbidden sanitizer-pass claims).
- `tests/test_open_questions_index.py::test_log_v3_cache_rebuilds_cleanly_to_log_v4` seeds valid `meta.records_root` before overwriting `meta.schema_hash` so `artifact_meta.open_cache` rebuilds strictly from the `LOADER_VERSION` mismatch, and `tests/test_query_commands_perf.py` uses `min` over repeated `time.perf_counter()` trials inside `@pytest.mark.core` tests (30-second core budget in `pyproject.toml`).
- Isolated runner lanes typically have an empty local `runs_root`, so the `54kat-nex28 AC-08` benchmark explicitly permits measuring against a sized multi-run fixture when no local runs tree exists.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests`, `agent_workflows/run_analytics_export.py::DETECTOR_COVERED_CLASSES`, `DETECTOR_BLIND_SPOTS` | Modifying `docs/run-analytics.md` must preserve all seven required headings, the exact `DETECTOR_COVERED_CLASSES` and `DETECTOR_BLIND_SPOTS` bullet lists, the four no-anonymity/no-causation phrases, the six provenance tokens, and avoid all four forbidden sanitizer-pass claims (`"passes the sanitizer"`, `"passed the sanitizer"`, `"sanitizer-clean"`, `"verified clean by the sanitizer"`). |
| F-02 | `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | The pending release heading is `## 2.0.0 (pending) - ...` rather than `[Unreleased]`. |
| F-03 | `54kat-nex28` AC-08, `agent_workflows/artifact_meta.py::LOADER_VERSION`, sibling `87nuf-yiz96` `F-01`, and pending plan `99dob-kab27` | `54kat-nex28` AC-08 names `log_v3` (the version at spec drafting), current `main` is `log_v7`, and concurrent reviewed plan `99dob-kab27` also bumps `log_v7` to `log_v8`. Because sibling `87nuf-yiz96` bumps `LOADER_VERSION` monotonically by 1 from `HEAD` (`>= "log_v8"`), testing rebuild from `log_v3`, `log_v7`, and (when `N > 8`) `log_v<N-1>` without hardcoding literal `"log_v8"` satisfies both the spec and any merge order. |

## Proposed changes (ordered, validatable)

1. `E-01`: Update `docs/run-analytics.md` preserving all `tests/test_run_analytics_privacy_docs.py` coupling contracts and reconciling storage, cache, commands, agent-surface, and privacy sections with sibling plans `87nuf-yiz96` through `79yus-tak74`.
2. `E-02`: Add the `- Added:` entry for spec `54kat-nex28` and Set `runindex` in `CHANGELOG.md` recording the actual bumped `LOADER_VERSION` (`>= "log_v8"`).
3. `E-03`: Create `tests/test_run_index_performance.py` (`log_v3`/`log_v7`/`log_v<N-1>` rebuilds, deterministic warm no-op skip + spy + best-of-3 timing) and run the isolated, path-sanitized cold/warm refresh benchmark.
4. `E-04`: Run whole-Set validation across all acceptance criteria `AC-01` through `AC-09` (including non-core analytics and command-surface suites) and commit path-scoped.

```mermaid
flowchart LR
    Docs["E-01 docs/run-analytics.md and privacy doc guard"] --> Log["E-02 CHANGELOG.md"]
    Log --> Upgrade["E-03 log_v3, log_v7, and prior-version rebuild tests"]
    Upgrade --> RootCheck{"Local runs_root populated?"}
    RootCheck -->|Yes| LocalBench["Temp index.db benchmark on local runs_root"]
    RootCheck -->|No| FixtureBench["Temp index.db benchmark on 25-run fixture"]
    LocalBench --> Validate["E-04 Whole-Set pytest, mypy, aw check, aw sanitize"]
    FixtureBench --> Validate
```

## Deferred / out of scope (with reason)

- Updating open/blocked backlog item `82xeg-xaz38` (`status: blocked` on spec `54kat-nex28`) is handled by the runner's backlog-closeout workflow once specification `54kat-nex28` and Set `runindex` finish executing.
  - Carrier: 82xeg-xaz38
- Sibling specification `34yef-mak44` (`status: deferred`, tracked `op: finalize` and `op: turn` events and tables `turns`, `turn_items`, `changed_paths`, `plan_items`) is separate scope tracked by backlog `20pic-dex34`.
  - Carrier: 20pic-dex34

## Scope check

- Over-scope: none. Only `docs/run-analytics.md`, `CHANGELOG.md`, `tests/test_run_index_performance.py`, and this plan are modified.
- Under-scope: none. All documentation, upgrade/performance testing, and whole-Set validation for `54kat-nex28` are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py tests/test_run_index_performance.py tests/test_run_analytics_privacy_docs.py tests/test_run_analytics.py tests/test_run_analytics_cli.py tests/test_runs_analyze_extra_dirs.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py` (`V-01` through `V-04`).
- `python3 -m mypy` across all modified modules (`V-04`).
- Bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Synchronizes `docs/run-analytics.md` and `CHANGELOG.md` with the shipped implementation of specification `54kat-nex28` across Set `runindex` and proves `AC-08` plus whole-Set compliance across `AC-01` through `AC-09`.

## Open questions

None open on this plan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output of `python3 -m pytest -o addopts="" -v tests/test_run_analytics_privacy_docs.py` proving all documentation coupling guards pass after updating `docs/run-analytics.md`, plus `git diff -- docs/run-analytics.md` confirming zero em/en dashes, zero occurrences of the four forbidden sanitizer-pass phrases, and accurate coverage of the nine run tables, storage/agent-surface boundaries, CLI surfaces (`aw index rebuild`, `aw show <selector> --with-runs`, `aw show artifact <selector> --with-runs`, `aw find --with-runs`), privacy limits, and `unknown`/`tracked` coverage contract.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- CHANGELOG.md` showing the new `- Added:` bullet under `## 2.0.0 (pending)` with zero em/en dashes and recording the actual bumped `agent_workflows/artifact_meta.py::LOADER_VERSION` (`>= "log_v8"`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output of `python3 -m pytest -o addopts="" -v tests/test_run_index_performance.py` proving simulated `log_v3`, `log_v7`, and (when `N > 8`) `log_v<N-1>` `.aw/state/index.db` files (with valid `meta.records_root` seeded) rebuild cleanly to `meta.compute_schema_hash()` (`LOADER_VERSION >= log_v8`) with all 40 tables (including all nine run tables) present AND proving warm incremental no-op refresh skips unchanged terminal runs (`refreshed_runs == 0`, `skipped_runs == 25`, zero `runner_shared.load_state` calls, and best-of-3 warm wall time strictly lower than cold build), plus paste the recorded benchmark stdout line (`runs_root`, `runs_indexed`, `cold_build_seconds`, `warm_noop_refresh_seconds` with `runs_root` formatted repo-relative or sanitized label, run against a temporary `index.db` directory) measured on the local runs tree or sized multi-run fixture (`54kat-nex28 AC-08`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the final summary lines of the whole-Set pytest command (explicitly mapping passing test modules to `54kat-nex28 AC-01`, `54kat-nex28 AC-02`, `54kat-nex28 AC-03`, `54kat-nex28 AC-04`, `54kat-nex28 AC-05`, `54kat-nex28 AC-06`, `54kat-nex28 AC-07`, `54kat-nex28 AC-08`, and `54kat-nex28 AC-09`), the `python3 -m mypy` summary line, the bare `python3 -m pytest` summary line, `aw check meta` and `aw check plans` summaries, the `aw sanitize --agent` result record, and `git diff --cached --name-only` recorded before `aw commit 28sut-fag42`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `79yus-tak74` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 28sut-fag42`): `docs/run-analytics.md`, `CHANGELOG.md`, `tests/test_run_index_performance.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 28sut-fag42 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 28sut-fag42 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

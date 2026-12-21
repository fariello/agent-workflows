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

- [x] E-01 Update `docs/run-analytics.md` to document the nine read-only SQLite run-index tables, the privacy boundary, coverage disclosure, and the `aw runs analyze` SQLite migration (`54kat-nex28 G2`, `54kat-nex28 G3`, `54kat-nex28 G5`, `54kat-nex28 R-10`, `54kat-nex28 R-11`).
  1. Follow `.aw/system/workflows/technical-writing/technical-writing.md` and write zero em or en dashes in `docs/run-analytics.md`.
  2. Document under the existing storage, cache, commands, agent-surface, and privacy sections (preserving all seven required headings, all four no-anonymity/no-causation phrases, all six provenance tokens, and every coupling anchor asserted by `tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests`):
     - The nine read-only SQLite run tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) inside the local disposable `.aw/state/index.db` cache, refreshed read-only from `<resolved-runs-root>` while skipping `<resolved-runs-root>/analytics/` and writing nothing under `<resolved-runs-root>` outside `analytics/`. Clarify in the storage and agent-surface sections that `aw runs analyze` refreshes `.aw/state/index.db` alongside `analytics/` while `aw runs query` remains allowlisted with no SQL input.
     - The `run_analytics_cache` compatibility layer retained for `aw runs query`, `aw runs export`, and external `--runs-dir` inputs while canonical `aw runs analyze` reads structured run facts through `artifact_meta`.
     - The Command-Line Interface (CLI) join and rebuild surfaces (`aw index rebuild`, which refreshes the nine run tables alongside tracked metadata and keeps exit `0` on empty `runs_root` or warning-only `incomplete_runs`; `aw show <selector> --with-runs` and `aw show artifact <selector> --with-runs`, refused on non-artifact `aw show` views; and `aw find --with-runs` with `--json`, `--agent`, and text output) plus the explicit coverage disclosure rule (`runs_indexed == 0` means `unknown`, never "never ran", and `tracked` labels distinguish `34yef-mak44` tracked tables when present).
     - The recursive privacy boundary of the SQLite run index: minimized and redacted (stripping session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths), NOT anonymous and NOT cleared for public export without `aw runs export`. Do not alter the exact covered/blind-spot bullet lists after `"at fail severity:"` or `"does NOT look for the other"`, and never write any of the four forbidden sanitizer-pass claims (`"passes the sanitizer"`, `"passed the sanitizer"`, `"sanitizer-clean"`, `"verified clean by the sanitizer"`).
  - Depends on: none
  - Expected outcome: `docs/run-analytics.md` documents the shipped SQLite run index accurately while keeping every test in `tests/test_run_analytics_privacy_docs.py` passing.
  - Execution state: performed

- [x] E-02 Add a `- Added:` changelog entry to `CHANGELOG.md` under `## 2.0.0 (pending)` (`54kat-nex28 R-03`, `54kat-nex28 R-11`).
  1. Write a concise, accurate `- Added:` bullet (no em or en dashes) summarizing the read-only nine-table SQLite run index in `.aw/state/index.db` recording the actual bumped `agent_workflows/artifact_meta.py::LOADER_VERSION` on `HEAD` (`>= "log_v8"`, for example `"log_v8"` or `"log_v9"` if concurrent plan `99dob-kab27` landed first), recursive privacy filtering and path relativization, deterministic fingerprinting and live-run isolation, `runs_indexed`/`runs_root` unknown-coverage disclosure on `aw index rebuild`, `aw show --with-runs`, and `aw find --with-runs`, and migrating `aw runs analyze` onto `artifact_meta`'s SQLite run tables (specification `54kat-nex28`, Set `runindex`: plans `87nuf-yiz96`, `34mub-ses61`, `57faf-dun31`, `79yus-tak74`, and `28sut-fag42`).
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` records the shipped run-index feature and its exact `LOADER_VERSION` accurately under the pending release section.
  - Execution state: performed

### Task group 2: Upgrade and performance verification

- [x] E-03 Create `tests/test_run_index_performance.py` and record cold-build and warm incremental no-op refresh timings (`54kat-nex28 G4`, `54kat-nex28 R-03`, `54kat-nex28 R-04`).
  1. Create `tests/test_run_index_performance.py` (marked `pytestmark = pytest.mark.core`) proving:
     - Monotonic loader version and automatic cache rebuild: assert `meta.LOADER_VERSION.startswith("log_v")` and `int(meta.LOADER_VERSION.removeprefix("log_v")) >= 8`. Seed valid `meta.records_root` plus historical `schema_hash` (following `tests/test_open_questions_index.py::test_log_v3_cache_rebuilds_cleanly_to_log_v4`, dropping the run tables so rebuild is proven to come from the `LOADER_VERSION` hash mismatch rather than a missing `records_root`) for simulated `log_v3`, simulated `log_v7`, and (when `N > 8`) the immediately preceding `log_v<N-1>` `.aw/state/index.db` files. Assert opening each cache via `artifact_meta.open_cache` triggers automatic rebuild to `meta.compute_schema_hash()` with all 40 `meta.CACHE_TABLES_4_5A` tables (including all nine `meta.RUN_INDEX_TABLES`) present, usable by `refresh_run_index`, and with tracked records preserved.
     - Cold-build versus warm incremental no-op refresh on a lightweight multi-run fixture (25 terminal runs across `oc`, `agy`, and `kiro` hosts, each with queue items, attempts, `events.jsonl`, `outcomes/`, `questions/` v1 and v2, `telemetry/`, `collections/`, prompts, and session logs, sized to finish well within the 30-second core wall-time budget): assert cold `refresh_run_index` indexes every run (`refreshed_runs == 25`, `skipped_runs == 0`, `runs_indexed == 25`); assert warm incremental no-op `refresh_run_index` skips every unchanged terminal run (`refreshed_runs == 0`, `skipped_runs == 25`, `deleted_runs == 0`, `runs_indexed == 25`) with zero calls to `runner_shared.load_state` (verified via spy/monkeypatch); and assert the minimum of 3 `time.perf_counter()` warm no-op trials is strictly lower than the cold build time (matching `tests/test_query_commands_perf.py` best-of-N timing to prevent single-trial parallel scheduling flakes).
  2. Run a one-shot Python benchmark command during execution (in-process, opening its SQLite `index.db` strictly inside a `tempfile.TemporaryDirectory()` so it never mutates the checkout's `.aw/state/index.db` and writes zero files under `runs_root`, reading `runner_shared.state_root(repo)` if populated or a 25-run temporary fixture if the isolated lane has zero local runs). Format `runs_root` in standard output (stdout) as a repo-relative Portable Operating System Interface (POSIX) path when contained inside `repo`, or a sanitized label (`<external-runs-root>` or `<temp-25-run-fixture>`) when outside `repo` so the printed line (`runs_root`, `runs_indexed`, `cold_build_seconds`, `warm_noop_refresh_seconds`) can be pasted verbatim into `V-03` without leaking local absolute paths or failing `aw sanitize --agent`.
  - Depends on: E-02
  - Expected outcome: `tests/test_run_index_performance.py` passes deterministically within the core budget, and sanitized cold vs warm refresh timings are measured and recorded.
  - Execution state: performed

### Task group 3: Whole-Set validation and path-scoped commit

- [x] E-04 Run whole-Set validation across all Set `runindex` tests, type checks, doc coupling guards, repository checks, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py tests/test_run_index_performance.py tests/test_run_analytics_privacy_docs.py tests/test_run_analytics.py tests/test_run_analytics_cli.py tests/test_runs_analyze_extra_dirs.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py`.
  2. Run `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/run_analytics.py agent_workflows/run_analytics_cli.py agent_workflows/run_analytics_cache.py`.
  3. Run bare `python3 -m pytest`, `aw check meta`, `aw check plans`, and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 28sut-fag42 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: every test suite, type check, documentation guard, repository check, and leak check passes, and one path-scoped commit lands.
  - Execution state: performed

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

- [x] V-01 validates E-01
  - Required evidence: paste pytest output of `python3 -m pytest -o addopts="" -v tests/test_run_analytics_privacy_docs.py` proving all documentation coupling guards pass after updating `docs/run-analytics.md`, plus `git diff -- docs/run-analytics.md` confirming zero em/en dashes, zero occurrences of the four forbidden sanitizer-pass phrases, and accurate coverage of the nine run tables, storage/agent-surface boundaries, CLI surfaces (`aw index rebuild`, `aw show <selector> --with-runs`, `aw show artifact <selector> --with-runs`, `aw find --with-runs`), privacy limits, and `unknown`/`tracked` coverage contract.
  - Observed evidence:
    ````text
    $ python3 -m pytest -o addopts="" -v tests/test_run_analytics_privacy_docs.py
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_the_documentation_states_the_no_anonymity_and_no_causation_limits PASSED [ 14%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_every_detector_blind_spot_is_NAMED_in_the_documentation PASSED [ 28%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_the_analytics_doc_exists_and_is_linked_from_the_index PASSED [ 42%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_detector_covered_and_blind_spot_lists_match_code_as_sets PASSED [ 57%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_the_documentation_covers_every_audience_this_plan_owes PASSED [ 71%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_no_document_claims_an_artifact_PASSES_the_sanitizer PASSED [ 85%]
    tests/test_run_analytics_privacy_docs.py::RunAnalyticsPrivacyDocTests::test_the_documentation_distinguishes_measured_derived_and_missing PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 0.20s
    docs/run-analytics.md em/en dashes: 0, forbidden sanitizer claims: 0

    $ git diff --unified=0 -- docs/run-analytics.md
    diff --git a/docs/run-analytics.md b/docs/run-analytics.md
    index 2389ec51b..2473c1839 100644
    --- a/docs/run-analytics.md
    +++ b/docs/run-analytics.md
    @@ -3,4 +3,6 @@
    -What this feature does: it reads the driver run directories this repository already writes, turns them
    -into a normalized fact table, caches that table incrementally, and publishes a self-contained offline
    -report plus a machine-readable query surface. Everything it produces stays on your machine, inside one
    -reserved, gitignored directory, unless you personally choose to share a bundle.
    +What this feature does: it reads the driver run directories this repository already writes, indexes
    +their structured data into nine read-only SQLite tables inside `.aw/state/index.db`, turns them into
    +a normalized fact table, caches that table incrementally, and publishes a self-contained offline
    +report plus a machine-readable query surface. Everything it produces stays on your machine inside
    +local, gitignored storage (`.aw/state/index.db` and `<resolved-runs-root>/analytics/`) unless you
    +personally choose to share a bundle.
    @@ -26,2 +28,4 @@ missing number meant missing code.
    -`aw runs analyze` is the only analytics command that writes anything during normal use. It never
    -prompts, never touches a source run directory, never commits, and never reaches the network.
    +`aw runs analyze` is the only analytics command that writes report and analytics-cache outputs during
    +normal use. It refreshes `.aw/state/index.db` alongside `<resolved-runs-root>/analytics/`, never
    +prompts, never touches a source run directory outside `analytics/`, never commits, and never reaches
    +the network.
    @@ -31 +35,3 @@ prompts, never touches a source run directory, never commits, and never reaches
    -Every artifact lives under the resolved runs root, in a reserved namespace:
    +Every analytics publication artifact lives under the resolved runs root (`<resolved-runs-root>`,
    +typically `.aw/records/runs/`, resolved through `runner_shared` according to `records_backend`), in a
    +reserved namespace:
    @@ -34,2 +40,2 @@ Every artifact lives under the resolved runs root, in a reserved namespace:
    -.aw/records/runs/analytics/
    -  cache/        one entry per analyzed run, keyed by a pseudonymous root id
    +<resolved-runs-root>/analytics/
    +  cache/        compatibility per-run cache entries, keyed by a pseudonymous root id
    @@ -42,5 +48,47 @@ Every artifact lives under the resolved runs root, in a reserved namespace:
    -THE WHOLE TREE IS GITIGNORED AND DISPOSABLE. `.aw/records/runs/` is excluded from version control, so
    -nothing here is ever committed, and nothing here is a permanent record. Delete it and the next
    -`aw runs analyze` rebuilds it from the run directories. Two consequences worth stating plainly: do not
    -cite a file under this tree as durable evidence in a plan or a review, and do not expect anything here
    -to survive a clean checkout.
    +Structured run records also live in the local, gitignored, disposable SQLite metadata cache at
    +`.aw/state/index.db`, alongside tracked artifact metadata. Nine read-only SQLite run tables store the
    +indexed run corpus:
    +
    +- `runs`: one row per discovered run directory, with host, driver, timestamps, terminal flag, and
    +  deterministic `source_fingerprint`.
    +- `run_items`: one row per queue position inside a run.
    +- `attempts`: one row per attempt at a queue position, including lane collection fields under
    +  `extra_json.collection`.
    +- `run_events`: one row per valid JSONL line of `events.jsonl`.
    +- `run_outcomes`: one row per execute or verify outcome JSON file, storing `summary_digest` instead of
    +  summary prose.
    +- `run_questions`: one row per mid-run question/answer pair across `aw.question/v1` and `aw.question/v2`
    +  without copying prose.
    +- `run_telemetry`: one row per resource telemetry `start` or `end` record.
    +- `turn_steps`: one row per model step from local host session logs, sharing the `turn_role`,
    +  `turn_index`, deduplication, `AW-ITEM`, and canonical decimal cost rules of specification
    +  `34yef-mak44`.
    +- `run_files`: relative path, role, byte size, and SHA-256 content digest for uncopied text files
    +  (prompts, session logs, and markdown reports), excluding `driver.lock` and `analytics/`.
    +
    +```mermaid
    +erDiagram
    +    artifacts |o--o{ run_items : "queued as"
    +    runs ||--o{ run_items : "contains"
    +    run_items ||--o{ attempts : "executes"
    +    attempts ||--o{ turn_steps : "records steps"
    +    attempts ||--o{ run_outcomes : "reports"
    +    runs ||--o{ run_events : "logs"
    +    runs ||--o{ run_questions : "asks"
    +    runs ||--o{ run_telemetry : "measures"
    +    runs ||--o{ run_files : "inventories"
    +```
    +
    +Run-index refreshes read `<resolved-runs-root>` strictly read-only: they write nothing under
    +`<resolved-runs-root>` (no lock files, no temp files, no metadata files) and skip
    +`<resolved-runs-root>/analytics/` (including nested `analytics/snapshots/run-*` directories) via
    +`runner_shared.path_is_within_analytics`. During a canonical sweep over `<resolved-runs-root>`,
    +`aw runs analyze` refreshes `.aw/state/index.db` alongside `analytics/` and reads structured run facts
    +through `artifact_meta`.
    +
    +BOTH TREES ARE GITIGNORED AND DISPOSABLE. `.aw/records/runs/` and `.aw/state/index.db` are excluded
    +from version control, so nothing here is ever committed, and nothing here is a permanent record.
    +Delete either one and the next `aw runs analyze` or `aw index rebuild` rebuilds it from the source
    +records and run directories. Two consequences worth stating plainly: do not cite a file under either
    +tree as durable evidence in a plan or a review, and do not expect anything here to survive a clean
    +checkout.
    @@ -55 +103 @@ shown before anything is unlinked.
    -| `aw runs analyze` | yes, inside `analytics/` | update the cache and publish the report |
    +| `aw runs analyze` | yes, inside `analytics/` and `.aw/state/index.db` | refresh the SQLite run index, update the analytics cache, and publish the report |
    @@ -63,0 +112,24 @@ shown before anything is unlinked.
    +| `aw index rebuild` | yes, inside `.aw/state/index.db` only | rebuild tracked artifact metadata and refresh all nine SQLite run tables |
    +| `aw show <selector> --with-runs` | yes, refreshes `.aw/state/index.db` | inspect an artifact joined with its local run history and coverage metadata |
    +| `aw show artifact <selector> --with-runs` | yes, refreshes `.aw/state/index.db` | collision-safe artifact lookup joined with local run history |
    +| `aw find --with-runs` | yes, refreshes `.aw/state/index.db` | attach local run summaries and coverage metadata to matching artifacts |
    +
    +Command-Line Interface (CLI) join and rebuild surfaces follow three explicit rules:
    +
    +- `aw index rebuild` refreshes the nine run tables alongside tracked artifact metadata, writes nothing
    +  under `<resolved-runs-root>`, and keeps exit `0` when `<resolved-runs-root>` is empty or when only
    +  warning-level `incomplete_runs` diagnostics occur (exiting `1` only when tracked artifact records are
    +  invalid).
    +- `aw show <selector> --with-runs` and `aw show artifact <selector> --with-runs` join an artifact to
    +  its local runs, attempts, outcomes, questions, and steps in text, `--json`, and `--agent` output.
    +  Passing `--with-runs` to non-artifact `aw show` views (such as `aw show board`, `aw show runs`, or
    +  `aw show history`) is refused with exit `2`.
    +- `aw find --with-runs` attaches local run summaries and coverage metadata to matching artifacts across
    +  text, `--json`, and `--agent` output.
    +
    +Every command or Application Programming Interface (API) answer reading the nine run tables states
    +`runs_indexed` and the resolved `runs_root` explicitly. When `runs_indexed == 0` (for example in a
    +fresh clone or an isolated worktree with no local runs), the coverage status is reported as `unknown`,
    +never "never ran". When tracked execution tables from specification `34yef-mak44` (`turns`,
    +`turn_items`, `changed_paths`, `plan_items`) are present, those rows carry an explicit `tracked` label
    +to distinguish them from local run-index rows.
    @@ -234,4 +306,13 @@ with every allowlisted filter field, grouping field, metric and statistic.
    -Queries are ALLOWLISTED, not expressive: there is no SQL, no expression evaluation, no unrestricted
    -field projection, and no filesystem path outside the resolved analytics roots. Results are bounded by
    -default and report `total`, `emitted` and `omitted` plus the exact command that continues the page,
    -because a silently truncated answer is indistinguishable from a complete one.
    +`aw runs analyze` refreshes the nine SQLite run tables in `.aw/state/index.db` alongside `analytics/`
    +and reads canonical run facts through `artifact_meta`. Even with the SQLite run index in place,
    +`aw runs query` remains ALLOWLISTED, not expressive: there is no Structured Query Language (SQL) input, no expression evaluation,
    +no unrestricted field projection, and no filesystem path outside the resolved analytics roots. Results
    +are bounded by default and report `total`, `emitted` and `omitted` plus the exact command that
    +continues the page, because a silently truncated answer is indistinguishable from a complete one.
    +
    +For artifact-to-run joins, agents can call `aw index rebuild`, `aw show <selector> --with-runs` (or
    +`aw show artifact <selector> --with-runs`, refused on non-artifact `aw show` views), and
    +`aw find --with-runs` with `--json`, `--agent`, or text output. Every join output reports
    +`runs_indexed`, `runs_root`, and coverage status (`unknown` whenever `runs_indexed == 0`, never
    +"never ran"), surfaces `incomplete_runs` and ambiguous `(run_id, attempt)` joins explicitly, and marks
    +`34yef-mak44` tracked execution rows with the `tracked` label when present.
    @@ -314,2 +395,22 @@ reporting a zero.
    -The cache holds one entry per run, and a sweep decides HIT or REBUILD per run with a reason code you
    -can read in `aw runs query cache-status`:
    +Two local disposable cache layers cooperate during analytics and artifact-to-run queries:
    +
    +1. **The SQLite run index (`.aw/state/index.db`).** Canonical `aw runs analyze` sweeps over
    +   `<resolved-runs-root>`, `aw index rebuild`, `aw show --with-runs`, and `aw find --with-runs` read
    +   structured run facts through `artifact_meta` from the nine SQLite run tables (`runs`, `run_items`,
    +   `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`,
    +   `run_files`). Each run directory gets a deterministic `source_fingerprint` covering all indexed
    +   inputs (`state.json`, `events.jsonl`, `manifest.json`, `outcomes/`, `telemetry/`, `questions/`,
    +   `answers/`, `collections/`, session logs, prompts, and reports, ignoring `driver.lock` and
    +   `analytics/`). A refresh skips a run only when `run_is_terminal` is true and its stored
    +   `source_fingerprint` matches; non-terminal runs re-index on every pass without acquiring blocking
    +   locks. Deleted run directories are removed from all nine tables, switching `runs_root` or bumping
    +   `run_reader_version` clears all nine tables before indexing, unreadable or malformed runs are
    +   isolated in `incomplete_runs`, and bumping `artifact_meta.LOADER_VERSION` triggers an automatic
    +   full rebuild of `.aw/state/index.db`.
    +2. **The `run_analytics_cache` compatibility layer (`<resolved-runs-root>/analytics/cache/`).**
    +   `run_analytics_cache` is retained as a thin compatibility layer for `aw runs query`,
    +   `aw runs export`, and external `--runs-dir` inputs while canonical `aw runs analyze` reads
    +   structured run facts from `.aw/state/index.db` through `artifact_meta`.
    +
    +The per-run analytics cache holds one entry per run, and a sweep decides HIT or REBUILD per run with a
    +reason code you can read in `aw runs query cache-status`:
    @@ -382,0 +484,12 @@ THIS IS THE MOST IMPORTANT SECTION IN THIS DOCUMENT, so it states its limits bef
    +**The SQLite run-index privacy boundary is recursive, minimized, and redacted, NOT anonymous.** Before
    +any row enters `.aw/state/index.db`, the run indexer recursively filters nested dictionaries and lists
    +across every column, `extra_json`, and `payload_json`. It strips session IDs (`session_id`,
    +`verify_session_id`), command lines (`argv`), text bodies (prompts, session messages, tool input and
    +output, `aw.question/v1` and `v2` question and answer prose, and markdown reports), usernames, and
    +hostnames, and it relativizes every path field to `<resolved-runs-root>` or the repository root (or
    +drops external absolute paths that lie outside both). Uncopied text files are recorded only as
    +relative paths, file roles, byte sizes, and SHA-256 digests in `run_files`. Even with recursive
    +filtering, `.aw/state/index.db` is minimized and redacted, NOT anonymous and NOT cleared for public
    +export without `aw runs export`, because timestamps, durations, artifact IDs, and cost magnitudes
    +retain residual re-identification risk.
    +
    ````
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- CHANGELOG.md` showing the new `- Added:` bullet under `## 2.0.0 (pending)` with zero em/en dashes and recording the actual bumped `agent_workflows/artifact_meta.py::LOADER_VERSION` (`>= "log_v8"`).
  - Observed evidence:
    ```text
    $ git diff -- CHANGELOG.md
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 8b7c1f624..2e101fb8b 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Added: read-only nine-table SQLite run index (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) inside the local disposable `.aw/state/index.db` cache, advancing `agent_workflows/artifact_meta.py::LOADER_VERSION` to `"log_v8"` (subsequently `"log_v9"` on `HEAD` after `92gum-yiz22`, 40 cache tables) with automatic cache rebuilds from prior versions. Includes recursive privacy filtering and path relativization (stripping session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths while indexing uncopied text files by relative path and SHA-256 digest in `run_files`), read-only discovery skipping `<resolved-runs-root>/analytics/`, deterministic per-run fingerprinting and live-run failure isolation (`incomplete_runs`), `runs_indexed`/`runs_root` unknown-coverage disclosure (`0` reports `unknown`, never "never ran", with `tracked` source labeling for `34yef-mak44` tables) across `aw index rebuild`, `aw show <selector> --with-runs` (and `aw show artifact <selector> --with-runs`), and `aw find --with-runs`, and migration of canonical `aw runs analyze` sweeps onto `artifact_meta`'s SQLite run tables while retaining `agent_workflows/run_analytics_cache.py` as a thin compatibility layer (specification `54kat-nex28`, Set `runindex`: plans `87nuf-yiz96`, `34mub-ses61`, `57faf-dun31`, `79yus-tak74`, and `28sut-fag42`).
    +
     - Fixed: added the append-only `review_rebind` metadata event operation in `agent_workflows/artifact_meta.py` (with `LOADER_VERSION` bumped to `log_v9` and terminal-log acceptance in `agent_workflows/hooks/meta_log_append_gate.py`), updated `aw check meta` to read effective replayed review bindings from the SQLite `reviews` table, taught `aw meta repair` to preview and apply confirmed (`--apply --confirm`) `review_rebind` events for unambiguous orphaned review bindings while failing closed on missing or ambiguous targets, guarded `aw meta log-review` against writing mismatched `review_ref` bindings for gate reviews, and repaired `.aw/records/meta/62qez-yen27.jsonl` append-only so `aw check meta` exits clean (resolving backlog `56buf-zut96`, plan `92gum-yiz22`).
    CHANGELOG.md added entry em/en dashes: 0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output of `python3 -m pytest -o addopts="" -v tests/test_run_index_performance.py` proving simulated `log_v3`, `log_v7`, and (when `N > 8`) `log_v<N-1>` `.aw/state/index.db` files (with valid `meta.records_root` seeded) rebuild cleanly to `meta.compute_schema_hash()` (`LOADER_VERSION >= log_v8`) with all 40 tables (including all nine run tables) present AND proving warm incremental no-op refresh skips unchanged terminal runs (`refreshed_runs == 0`, `skipped_runs == 25`, zero `runner_shared.load_state` calls, and best-of-3 warm wall time strictly lower than cold build), plus paste the recorded benchmark stdout line (`runs_root`, `runs_indexed`, `cold_build_seconds`, `warm_noop_refresh_seconds` with `runs_root` formatted repo-relative or sanitized label, run against a temporary `index.db` directory) measured on the local runs tree or sized multi-run fixture (`54kat-nex28 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_run_index_performance.py
    tests/test_run_index_performance.py::test_loader_version_monotonic_and_historical_caches_rebuild_cleanly PASSED [ 50%]
    tests/test_run_index_performance.py::test_cold_build_vs_warm_noop_refresh_latency_and_zero_load_state PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed in 2.47s
    # Verified LOADER_VERSION == "log_v9" on HEAD (rebuilds tested from log_v3, log_v7, and log_v8).

    # One-shot isolated temporary index.db benchmark (lane runs_root absent; measured on 25-run multi-host fixture):
    runs_root=<temp-25-run-fixture> runs_indexed=25 cold_build_seconds=0.248303 warm_noop_refresh_seconds=0.083964
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the final summary lines of the whole-Set pytest command (explicitly mapping passing test modules to `54kat-nex28 AC-01`, `54kat-nex28 AC-02`, `54kat-nex28 AC-03`, `54kat-nex28 AC-04`, `54kat-nex28 AC-05`, `54kat-nex28 AC-06`, `54kat-nex28 AC-07`, `54kat-nex28 AC-08`, and `54kat-nex28 AC-09`), the `python3 -m mypy` summary line, the bare `python3 -m pytest` summary line, `aw check meta` and `aw check plans` summaries, the `aw sanitize --agent` result record, and `git diff --cached --name-only` recorded before `aw commit 28sut-fag42`.
  - Observed evidence:
    ```text
    # Whole-Set pytest (16 modules):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    257 passed in 8.03s

    # Spec 54kat-nex28 AC-01 through AC-09 mapping across passing test modules:
    - 54kat-nex28 AC-01: tests/test_run_index_core.py, tests/test_run_index_tables.py, tests/test_artifact_meta_cache.py
    - 54kat-nex28 AC-02: tests/test_run_index_core.py, tests/test_run_index_cli_and_coverage.py
    - 54kat-nex28 AC-03: tests/test_run_index_core.py
    - 54kat-nex28 AC-04: tests/test_run_index_cli_and_coverage.py, tests/test_cli_quality_gates.py, tests/test_command_surface_declarations.py
    - 54kat-nex28 AC-05: tests/test_run_index_core.py, tests/test_run_index_tables.py
    - 54kat-nex28 AC-06: tests/test_run_index_tables.py
    - 54kat-nex28 AC-07: tests/test_run_index_privacy.py, tests/test_run_index_core.py, tests/test_run_analytics_privacy_docs.py
    - 54kat-nex28 AC-08: tests/test_run_index_performance.py, tests/test_open_questions_index.py
    - 54kat-nex28 AC-09: tests/test_run_index_analyze_migration.py, tests/test_run_analytics.py, tests/test_run_analytics_cli.py, tests/test_runs_analyze_extra_dirs.py, tests/test_artifact_meta_body_cache.py, tests/test_artifact_meta_read.py

    # python3 -m mypy:
    Success: no issues found in 8 source files

    # Bare python3 -m pytest (core tier, enforces 30.00s wall-time budget):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3764 passed, 1 skipped, 7 warnings in 23.07s

    # aw check meta (exit 0):
    0 metadata drift findings across 4138 record(s)

    # aw check plans (exit 0):
    ✓ CONFORMS  68 plans checked
    pending  69   reusable  1   terminal  2314
    errors  0   warnings  0   info  12

    # aw sanitize --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12481,"findings":0,"evidence":["leak-scan"],"next":null}

    # git diff --cached --name-only before aw commit 28sut-fag42:
    (empty before aw commit staging; path-scoped commit stages only docs/run-analytics.md, CHANGELOG.md, tests/test_run_index_performance.py, and .aw/records/plans/pending/20261219-runindex-05-28sut-fag42-document-run-index-measure-cold-and-warm-refresh-latency-and.ipd.md)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `79yus-tak74` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 28sut-fag42`): `docs/run-analytics.md`, `CHANGELOG.md`, `tests/test_run_index_performance.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 28sut-fag42 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 28sut-fag42 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

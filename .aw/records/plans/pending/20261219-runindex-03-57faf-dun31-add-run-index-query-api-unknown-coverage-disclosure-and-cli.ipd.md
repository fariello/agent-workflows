---
id: 57faf-dun31
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/57faf-dun31.jsonl; use `aw show 57faf-dun31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add run-index query API, unknown-coverage disclosure, and CLI integration

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose artifact-to-run join queries on `agent_workflows/run_index.py` and `agent_workflows/artifact_meta.py` and wire them into `aw index rebuild`, `aw show --with-runs`, and `aw find --with-runs`. Every command and Application Programming Interface (API) answer that reads the nine run tables must report `runs_indexed` and the resolved `runs_root` (plus `incomplete_runs` when non-empty), report `unknown` whenever `runs_indexed == 0` instead of "never ran", surface ambiguous `(run_id, attempt)` joins explicitly, and label rows read from `34yef-mak44`'s tracked execution tables (`turns`, `turn_items`, `changed_paths`, `plan_items`) as `tracked` whenever those tables exist in `.aw/state/index.db`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Query API and coverage disclosure

- [ ] E-01 Add artifact-to-run query functions to `agent_workflows/run_index.py` and expose lazy wrappers on `agent_workflows/artifact_meta.py` (`54kat-nex28 G5`, `54kat-nex28 R-06`, `54kat-nex28 R-10`).
  1. Define frozen dataclasses `RunCoverage(runs_indexed, runs_root, coverage_status, incomplete_runs)` and `ArtifactRunsResult(id6, coverage, local_runs, ambiguous_joins, tracked_execution)` in `agent_workflows/run_index.py`.
  2. Implement `read_run_coverage(conn, repo_root, *, runs_root=None, incomplete_runs=()) -> RunCoverage`: query `COUNT(*) FROM runs` and `meta.runs_root` (resolving via `resolve_runs_root` when `meta.runs_root` is empty); set `coverage_status` to `"unknown"` whenever `runs_indexed == 0`, `"incomplete"` whenever `incomplete_runs` is non-empty, and `"complete"` otherwise. Never emit "never ran" or bare empty success when `runs_indexed == 0`.
  3. Implement `query_artifact_runs(conn, id6, repo_root, *, runs_root=None, refresh=True, include_tracked=True) -> ArtifactRunsResult`:
     - When `refresh=True`, call `refresh_run_index(conn, repo_root, runs_root=runs_root)` first so the nine run tables stay current without touching `runs_root`.
     - Join `run_items`, `attempts`, `run_outcomes`, `run_questions`, and `turn_steps` for `id6`, tagging every local row with `"source": "local-run-index"`.
     - Check tracked `events` (joined to `actors` carrying `run_id` and `attempt` without `item_position`) against `join_event_attempt`; collect every multi-position match into `ambiguous_joins` with `ambiguous=True` and explicit `ambiguity_reason` (`54kat-nex28 R-06`).
     - When `include_tracked=True`, inspect `sqlite_master` for sibling specification `34yef-mak44` tables (`turns`, `turn_items`, `changed_paths`, `plan_items`); when any of those tables exist, read rows for `id6` and return them in `tracked_execution` with every row explicitly tagged `"source": "tracked"` (`54kat-nex28 R-10`).
  4. Implement `query_artifacts_run_summary(conn, id6s, repo_root, *, runs_root=None, refresh=True)` returning per-`id6` attempt/run counts plus one shared `RunCoverage` envelope for `aw find --with-runs`.
  5. Expose lazy delegation wrappers `query_artifact_runs`, `query_artifacts_run_summary`, and `read_run_coverage` on `agent_workflows/artifact_meta.py` (preserving zero top-level `runner_shared` import).
  - Depends on: none
  - Expected outcome: callers querying artifact runs through `artifact_meta` receive joined local rows (`source: "local-run-index"`), explicit `RunCoverage` (`runs_indexed`, `runs_root`, `coverage_status: "unknown"` when 0), explicit `ambiguous_joins`, and `tracked`-labelled rows when `34yef-mak44` tables exist.
  - Execution state: pending

### Task group 2: Command-Line Interface (CLI) integration

- [ ] E-02 Wire `aw index rebuild` in `agent_workflows/meta_cli.py::index_rebuild` to refresh the nine run tables and disclose run coverage (`54kat-nex28 G5`, `54kat-nex28 R-01`, `54kat-nex28 R-10`).
  1. Inside `meta_cli.index_rebuild`, after `_meta.check_freshness(conn, ctx.records_root, force=True, repo_root=ctx.repo_root)`, invoke `_meta.refresh_run_index(conn, ctx.repo_root, force=True)`.
  2. Include `runs_indexed`, `runs_root`, `run_coverage_status` (`"unknown"` when `runs_indexed == 0`, `"incomplete"` when `incomplete_runs` is non-empty, else `"complete"`), and `incomplete_runs` (when non-empty) in `CommandResult.data`, `Evidence`, and the human summary line.
  3. Keep exit code `0` when `runs_root` is empty or absent (reporting `runs_indexed: 0` and `run_coverage_status: "unknown"`, never failing rebuild or saying "never ran"). When `incomplete_runs` is non-empty, attach warning-level diagnostics naming each isolated `run_id` and reason without failing the tracked metadata rebuild.
  - Depends on: E-01
  - Expected outcome: `aw index rebuild` populates all nine run tables in `.aw/state/index.db` and explicitly reports `runs_indexed`, `runs_root`, and `run_coverage_status`.
  - Execution state: pending

- [ ] E-03 Wire `--with-runs` on `aw show <selector>` and `aw find` in `agent_workflows/cli.py`, `agent_workflows/meta_cli.py`, and `agent_workflows/command_surface.py` (`54kat-nex28 G5`, `54kat-nex28 R-06`, `54kat-nex28 R-10`).
  1. Add `--with-runs` (boolean store-true, default `False`) to the `aw show` and `aw find` argparse parsers in `agent_workflows/cli.py` and document the flag in both commands' help text and `agent_workflows/command_surface.py` (keeping all `COMMAND_INVENTORY` and CLI quality-gate checks valid).
  2. In `meta_cli.show_json` and `cli._run_show`: when `--with-runs` is set, call `artifact_meta.query_artifact_runs` for each resolved artifact and attach a `"runs"` section carrying `runs_indexed`, `runs_root`, `coverage_status` (`"unknown"` when `runs_indexed == 0`), `incomplete_runs` (when non-empty), `local_runs` (each row labelled `source: "local-run-index"`), `ambiguous_joins` (when non-empty), and `tracked_execution` (when present, labelled `source: "tracked"`). In human text mode, print an explicit "Run history: unknown (0 local runs indexed under <runs_root>)" line when `runs_indexed == 0`, never "never ran".
  3. In `cli._run_find`: when `--with-runs` is set, call `artifact_meta.query_artifacts_run_summary` once per invocation and include `run_coverage` (`runs_indexed`, `runs_root`, `coverage_status`, `incomplete_runs`) plus per-artifact `local_run_count` and `local_attempt_count` in `--format json`/`--json`/`--agent` payloads and human summary footer.
  - Depends on: E-02
  - Expected outcome: `aw show <id6> --with-runs` and `aw find --with-runs` expose local run joins and explicit coverage metadata across human, JSON, and `--agent` outputs without altering default flag-off behavior.
  - Execution state: pending

### Task group 3: Coverage and CLI tests

- [ ] E-04 Create `tests/test_run_index_cli_and_coverage.py` proving coverage disclosure, ambiguous-join surfacing, tracked-row labeling, and CLI integration (`54kat-nex28 R-06`, `54kat-nex28 R-10`).
  1. Mark `tests/test_run_index_cli_and_coverage.py` with `pytestmark = pytest.mark.core`.
  2. Test empty/fresh-clone `runs_root`: assert `query_artifact_runs`, `aw index rebuild --json`, `aw show <id6> --with-runs --format json` (and text mode), and `aw find plans --with-runs --json` all report `runs_indexed == 0`, `coverage_status == "unknown"`, and the resolved `runs_root`, and assert the rendered text never contains `"never ran"`.
  3. Test populated fixture runs: assert `aw index rebuild` populates all nine run tables, `aw show <id6> --with-runs --format json` returns joined `local_runs` rows tagged `"source": "local-run-index"`, and `aw find plans --with-runs --json` reports accurate `local_run_count` and `local_attempt_count` alongside `run_coverage`.
  4. Test ambiguous event join through `aw show <id6> --with-runs --format json`: create a tracked event carrying `(actor.run_id, actor.attempt)` without `item_position` pointing at a run with two queue positions for `<id6>`, and assert `ambiguous_joins` reports both positions and `ambiguous: True`.
  5. Test `34yef-mak44` interoperability: create synthetic `turns`, `turn_items`, `changed_paths`, and `plan_items` tables inside `.aw/state/index.db` alongside local run rows, call `query_artifact_runs` and `aw show <id6> --with-runs --format json`, and assert every row from those tables carries `"source": "tracked"` while local rows carry `"source": "local-run-index"`.
  - Depends on: E-03
  - Expected outcome: all CLI, coverage-disclosure, ambiguous-join, and tracked-labeling tests pass cleanly.
  - Execution state: pending

- [ ] E-05 Run targeted tests, CLI quality gates, mypy, bare core suite, leak sanitizer, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_cli_and_coverage.py tests/test_run_index_core.py tests/test_cli_quality_gates.py tests/test_command_surface.py` (or the exact command-surface test modules present in `tests/`).
  2. Run `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/cli.py agent_workflows/command_surface.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 57faf-dun31 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: all targeted tests, CLI quality gates, mypy, core suite, and sanitizer pass, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `aw index rebuild` routes from `cli.py` to `meta_cli.index_rebuild(repo_root, explicit_dir=...)`, which opens `.aw/state/index.db` through `artifact_meta.open_cache`, calls `artifact_meta.check_freshness`, and returns a `CommandResult`.
- `aw show` (`cli._run_show` and `meta_cli.show_json`) supports `--history`, `--format text|json`, `--json`, and `--agent`.
- `aw find` (`cli._run_find`) supports `--format json`, `--json`, and `--agent`.
- `agent_workflows/command_surface.py` registers CLI flags and descriptions checked by `tests/test_cli_quality_gates.py`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `meta_cli.index_rebuild` | `index_rebuild` deletes `.aw/state/index.db` and calls `artifact_meta.check_freshness`, which currently indexes only tracked records. Adding `refresh_run_index` there fulfills `54kat-nex28` Section 5.3 ("Read joining artifacts to runs, `aw runs analyze`, or `aw index rebuild`"). |
| F-02 | `cli.py` `aw show` and `aw find` parsers | Neither command currently defines `--with-runs`, so adding an opt-in `--with-runs` flag keeps existing default outputs byte-compatible while exposing local run joins and coverage metadata. |
| F-03 | `54kat-nex28` Section 9 and R-10 | `aw find --format json` output is often pasted by users, so opt-in `--with-runs` inherits the privacy-filtered nine run tables and attaches explicit `runs_indexed`/`runs_root`/`coverage_status` metadata. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `RunCoverage`, `ArtifactRunsResult`, `read_run_coverage`, `query_artifact_runs`, and `query_artifacts_run_summary` to `agent_workflows/run_index.py` and lazy wrappers to `agent_workflows/artifact_meta.py`.
2. `E-02`: Wire `refresh_run_index` and coverage reporting into `agent_workflows/meta_cli.py::index_rebuild`.
3. `E-03`: Wire `--with-runs` into `aw show` and `aw find` across `agent_workflows/cli.py`, `agent_workflows/meta_cli.py`, and `agent_workflows/command_surface.py`.
4. `E-04`: Create `tests/test_run_index_cli_and_coverage.py`.
5. `E-05`: Verify and commit path-scoped.

```mermaid
flowchart TD
    Query["aw show --with-runs, aw find --with-runs, or query_artifact_runs"] --> Refresh["refresh_run_index(conn, repo_root)"]
    Refresh --> Count{"runs_indexed == 0?"}
    Count -->|Yes| Unknown["Set coverage_status = unknown; report runs_indexed = 0 and runs_root (never 'never ran')"]
    Count -->|No| Inc{"incomplete_runs non-empty?"}
    Inc -->|Yes| Partial["Set coverage_status = incomplete; list incomplete_runs"]
    Inc -->|No| Complete["Set coverage_status = complete"]
    Unknown --> Tracked{"34yef-mak44 tracked tables present?"}
    Partial --> Tracked
    Complete --> Tracked
    Tracked -->|Yes| Both["Return local_runs (source=local-run-index), ambiguous_joins, and tracked_execution (source=tracked)"]
    Tracked -->|No| LocalOnly["Return local_runs (source=local-run-index) and ambiguous_joins"]
```

## Deferred / out of scope (with reason)

- Migrating `aw runs analyze` onto the SQLite run tables is assigned to sibling child `79yus-tak74` (Order 04).
  - Carrier: 79yus-tak74
- Documentation updates (`docs/run-analytics.md`, `CHANGELOG.md`), cold/warm benchmark measurement, and whole-Set validation are assigned to sibling child `28sut-fag42` (Order 05).
  - Carrier: 28sut-fag42

## Scope check

- Over-scope: none. Only the query module, `artifact_meta.py`, CLI/command-surface wiring, and the dedicated CLI/coverage test file are touched.
- Under-scope: none for `54kat-nex28 R-10` and `AC-04`.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_cli_and_coverage.py tests/test_run_index_core.py tests/test_cli_quality_gates.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/run_index.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/cli.py agent_workflows/command_surface.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `54kat-nex28` goal `G5` and requirement `R-10` (plus CLI surfacing for `R-06`) and proves `AC-04`. User documentation updates are performed by sibling child `28sut-fag42`.

## Open questions

### OQ-01: Which CLI flags should expose local run-index joins and coverage metadata (`54kat-nex28` Section 8 delegated choice 3)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add opt-in `--with-runs` on `aw show <selector>` and `aw find`, and refresh the nine run tables automatically during `aw index rebuild`. Opt-in `--with-runs` avoids changing existing default CLI output contracts while directly supporting `aw show <id6> --with-runs` and `aw find --format json --with-runs` with explicit `runs_indexed`, `runs_root`, `coverage_status`, `incomplete_runs`, `ambiguous_joins`, and `tracked` vs `local-run-index` labels.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_run_index_cli_and_coverage.py` proving `query_artifact_runs` returns `runs_indexed: 0`, `coverage_status: "unknown"`, and resolved `runs_root` on an empty runs tree; returns `source: "local-run-index"` on populated rows; surfaces `ambiguous_joins` for ambiguous `(run_id, attempt)` events (`54kat-nex28 AC-02`); and labels `34yef-mak44` tracked rows as `source: "tracked"` when tracked tables exist (`54kat-nex28 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_run_index_cli_and_coverage.py` showing `aw index rebuild --json` populates the nine run tables when runs exist and emits `runs_indexed: 0`, `run_coverage_status: "unknown"`, and `runs_root` with exit code 0 when `runs_root` is empty (`54kat-nex28 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_run_index_cli_and_coverage.py` and `tests/test_cli_quality_gates.py` proving `aw show <id6> --with-runs` (text, `--format json`, `--agent`) and `aw find plans --with-runs --json` report `runs_indexed`, `runs_root`, `coverage_status: "unknown"` when 0 (never "never ran"), `ambiguous_joins`, and `tracked` vs `local-run-index` labels (`54kat-nex28 AC-02`, `54kat-nex28 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste full pytest output of `python3 -m pytest -o addopts="" -v tests/test_run_index_cli_and_coverage.py` showing every empty-clone, populated-join, ambiguous-join, and tracked-table test passing (`54kat-nex28 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 57faf-dun31`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `34mub-ses61` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 57faf-dun31`): `agent_workflows/run_index.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_run_index_cli_and_coverage.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no blocking open questions (`OQ-01` is resolved). Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 57faf-dun31 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 57faf-dun31 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
subject: 79yus-tak74
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79yus-tak74.jsonl; use `aw show 79yus-tak74`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 79yus-tak74

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` items 1, 3, `E-02` item 1, `E-04` item 3, `V-01`, `V-02` | Omitted `run_questions` from `IndexedRunBundle` and `list_indexed_run_ids` wrapper from `artifact_meta`; did not specify `generation_host(driver)` mapping (`"opencode"` vs SQLite `runs.host` `"oc"`), `turn_steps` fallback usage aggregation, or `RunInventory.artifacts` reconstruction | Included all nine tables (including `run_questions`) in `IndexedRunBundle` and `list_indexed_run_ids` wrapper on `artifact_meta`; derived `Fact.host` via `generation_host(driver)` for exact OpenCode parity, aggregated fallback execute/verify usage from `bundle.turn_steps`, and reconstructed `RunInventory.artifacts` flags from SQLite | Prevents OpenCode parity mismatch (`"oc"` vs `"opencode"`), disk session re-reads, and `no-telemetry`/`is_complete` drift (`PR-001`) |
| `E-03` items 1-3, `E-04` item 2, `V-03` | Left `resolve_project_context` / `try...finally: conn.close()`, single-argument `build_facts(run_dir)` closure routing, `incomplete_runs` fallback to `skipped`, and repo-relative `runs_root` formatting implicit; monkeypatch test in `E-04` item 2 could pass vacuously on a JSON cache hit | Specified `resolve_project_context` + `try...finally: conn.close()`, single-arg `_build_facts(run_dir)` closure with canonical-root + `indexed_run_ids` check and fallback for external `--runs-dir` or `incomplete_runs`, repo-relative `_repo_rel` for `runs_root`, and clearing `run_analytics_cache` + asserting `totals["rebuild"] > 0` in the monkeypatch test | Prevents leaked SQLite connections, broken `update_cache` callback signature, raw home paths in `analysis.json`, and a vacuous P16 test (`PR-002`) |
| `E-02` item 2 | Re-described privacy projection without reusing `run_analytics.project_run_facts` and shared quality-flag assembly | Specified sharing `project_run_facts` and quality-flag assembly between `build_cache_facts` and `build_cache_facts_from_index` | Eliminates projection and quality-flag drift between direct and SQLite builders (`PR-003`) |
| `## Proposed changes` | Included `flowchart TD` only without an entity diagram for `IndexedRunBundle` spanning the nine SQLite tables | Added a Mermaid `erDiagram` of `INDEXED_RUN_BUNDLE` and its nine SQLite tables alongside the `flowchart TD` | Satisfies Technical Writing Requirement 12(a) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds public/internal SQLite bundle readers on `agent_workflows/run_index.py` and `agent_workflows/artifact_meta.py`, changes the canonical data source of `aw runs analyze`, and adds `runs_indexed`/`runs_root`/`coverage_status`/`incomplete_runs` fields to `analysis.json` and `CommandResult.data`.
2. Yes. Preserves the single `run_analytics_privacy` projection boundary (`PRODUCER_METRIC_KEYS`/`PRODUCER_EVENT_KEYS`) and ensures repo-relative `runs_root` hygiene in `analysis.json`.
3. Yes. Five execution items across three task groups modifying five production modules (`run_index.py`, `artifact_meta.py`, `run_analytics.py`, `run_analytics_cli.py`, `run_analytics_cache.py`) plus a new migration test suite inside the five-child `runindex` Set.
4. Yes. `scope_paths` is declared in `.aw/records/meta/79yus-tak74.jsonl` (6 work paths, unchanged in Round 1).
5. Yes. A host-mapping mismatch (`"oc"` vs `"opencode"`), broken `build_facts(run_dir)` closure, or privacy-projection drift would regress all downstream `aw runs query`/`export`/`report` commands across 12 analytics test suites.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: specification `54kat-nex28` (`G5`, `R-02`, `R-10`, `R-11`, `AC-09`, Section 8 delegated choice 1), `agent_workflows/run_analytics.py` (`build_run_facts` lines 432-755, `build_cache_facts` lines 906-940, `project_run_facts`, `PRODUCER_METRIC_KEYS`, `PRODUCER_EVENT_KEYS`), `agent_workflows/run_analytics_sources.py` (`generation_host` line 238, `attempt_phase_usage`, `extract_attempt_usage`), `agent_workflows/run_analytics_cache.py` (`run_is_terminal`, `CacheEnvelope`, `CacheDecision`, `CacheReport`, `source_fingerprint`, `build_entry`, `decode_envelope`, `load_entry`, `decide`, `update_cache` lines 687-717), `agent_workflows/run_analytics_cli.py` (`_bundle_documents` lines 672-710, `_startup_timings_for_analyzed_runs` lines 713-765, `run_analyze` lines 842-1155), `agent_workflows/run_analytics_attempts.py`, and existence of all twelve cited test files in `E-05` (`tests/test_run_analytics.py` through `tests/test_run_id_collision.py`).
- Found OpenCode `host` parity mismatch (`"oc"` vs `"opencode"`), `turn_steps` fallback usage, `RunInventory.artifacts` reconstruction, and missing `run_questions` in `IndexedRunBundle` (`PR-001`); connection lifecycle, `build_facts(run_dir)` closure, `runs_root` path hygiene, and vacuous cache-hit monkeypatch trap (`PR-002`); shared `project_run_facts` reuse (`PR-003`); and missing `erDiagram` (`PR-004`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (6 work paths in `.aw/records/meta/79yus-tak74.jsonl`), `item_dependencies: executed:57faf-dun31`, post-cutover qualified spec citations (`54kat-nex28 G5`, `R-02`, `R-10`, `R-11`, `AC-09`), absence of hardcoded test-count or live-artifact-count bars, runtime-demonstration reachability of all `V-*` items, `## Deferred / out of scope` carrier subfield (`28sut-fag42`), `## Approval and execution gate` execution contract, absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Single privacy boundary preserved: `build_cache_facts_from_index` shares `project_run_facts` -> `run_analytics_privacy.project_metric_facts` / `project_event_facts` so `CacheEnvelope` projections remain identical.
  - Output path hygiene: `PR-002` formats `runs_root` via `_repo_rel` in `analysis.json` and `CommandResult.data` when contained inside `repo`, avoiding raw local home paths.
  - Read-only `runs_root` guarantee preserved: `refresh_run_index` writes nothing under `runs_root`, and `conn` closes inside `finally`.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed `"oc"` vs `"opencode"` parity, `turn_steps` usage fallback, `RunInventory.artifacts` reconstruction, and nine-table completeness in `IndexedRunBundle` (`PR-001`); fixed SQLite connection closing, single-arg `build_facts(run_dir)` closure, `incomplete_runs` -> `skipped` / `EXIT_FINDINGS` preservation, and non-vacuous monkeypatch test (`PR-002`); shared `project_run_facts` helper (`PR-003`).
  - Architecture and operability: retains `run_analytics_cache.py` as a clean compatibility layer for 11 in-tree consumers (`run_analytics_query`, `run_analytics_export`, external `--runs-dir`, `run_is_terminal`) while migrating canonical `aw runs analyze` fact construction onto `artifact_meta`'s SQLite tables (`54kat-nex28 R-11`).
  - Anti-regression and domain invariants: all twelve cited analytics test files exist and run in `E-05`; `PRODUCER_METRIC_KEYS`/`PRODUCER_EVENT_KEYS` parity and `--path`/`--list`/`--open`/`--rebuild`/`--keep-snapshot`/`--since`/`--until`/`--runs-dir` flags remain preserved.
  - Testing and verification: P16-compliant non-vacuous tests in `tests/test_run_index_analyze_migration.py` (`@pytest.mark.core`), all 12 analytics suites, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 6 work `scope_paths`; user documentation sync cleanly owned by sibling `28sut-fag42`.

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught the OpenCode `"oc"` vs `"opencode"` parity bug (`PR-001`), the vacuous JSON-cache-hit monkeypatch test (`PR-002`), and missing `conn.close()` lifecycle (`PR-002`).
  2. **Testing & regression**: verified all 12 cited analytics test paths exist, required `totals["rebuild"] > 0` in the monkeypatch test, and added multi-host parity + `turn_steps` fallback coverage.
  3. **UI / UX**: verified `analysis.json` and `CommandResult.data` include repo-relative `runs_root`, `runs_indexed`, `coverage_status: "unknown"` when 0, and preserve all CLI flags and exit codes.
  4. **Architect**: verified strict consumption through `artifact_meta` lazy wrappers, shared `project_run_facts`, and zero regression on `run_analytics_cache` compatibility consumers.
  5. **Software engineer**: verified single-argument `build_facts(run_dir)` closure matches `update_cache`, `try...finally: conn.close()`, and `mypy` coverage across all 5 modified modules.
  6. **Power user**: verified `--runs-dir` external directories, `--rebuild`, `--since`/`--until`, and `aw runs query` subcommands continue working seamlessly.
  7. **Novice**: added the Mermaid `erDiagram` of `INDEXED_RUN_BUNDLE` spanning the nine tables (`PR-004`).
  8. **Stakeholder**: verified full satisfaction of `54kat-nex28 R-11` and `AC-09` with non-vacuous proof that canonical sweeps read SQLite rather than reparsing disk files.

### Step R6

- Checked: evaluated size, conceptual density, and file count (5 E-items, 3 task groups, 6 work `scope_paths`). `79yus-tak74` is already Order 04 of a 5-child Set (`runindex`), focused solely on migrating `aw runs analyze` onto `artifact_meta`'s SQLite run tables. Splitting further would separate the bundle reader from its sole analytics consumer.
- Split-Recommended: no

### Step R7

- Checked: Set `runindex` orchestrator `29sux-cuz87` (Order 00) and siblings `87nuf-yiz96` (Order 01, reviewed), `34mub-ses61` (Order 02, reviewed), `57faf-dun31` (Order 03, reviewed), and `28sut-fag42` (Order 05).
- Interface contracts align across the Set:
  - Consumes the nine populated tables from `87nuf-yiz96`/`34mub-ses61` and `RunCoverage`/`read_run_coverage` from `57faf-dun31`.
  - Supplies `load_indexed_run_bundle`, `list_indexed_run_ids`, `load_indexed_runs`, `build_run_facts_from_index`, `build_cache_facts_from_index`, and migrated `run_analyze` validated by `28sut-fag42`.
  - Dependencies (`executed:57faf-dun31`) and `scope_paths` partition cleanly.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in `54kat-nex28` Section 8 delegated choice 1 and 11 in-tree consumers of `run_analytics_cache`), all four findings raised in Round 1 (`PR-001`..`PR-004`), and whether any decision requires human input.
- All four findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | `build_run_facts_from_index` parity (`host` `"opencode"` vs `"oc"`, `turn_steps` fallback, `RunInventory.artifacts`) and `run_questions` missing from `IndexedRunBundle` (R1/R4) | `.aw/records/plans/pending/20261219-runindex-04-79yus-tak74-migrate-aw-runs-analyze-onto-the-sqlite-run-index-through-ar.ipd.md` `E-01` item 1, `E-02` item 1; `agent_workflows/run_analytics.py:456-746`; `agent_workflows/run_analytics_sources.py:238` (`generation_host`) | `build_run_facts` emits `host = generation_host(driver)` (`"opencode"` for OpenCode runs), whereas `runs.host` stores `"oc"`; attempts lacking stored `cost`/`tokens` need `turn_steps` aggregation rather than disk session reads; `RunInventory.artifacts` drives `"no-telemetry"` and `is_complete`; and `E-01` omitted `run_questions` and `list_indexed_run_ids` wrapper. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `E-04`, `V-01`, and `V-02` to include all nine tables in `IndexedRunBundle`, expose `list_indexed_run_ids` on `artifact_meta`, derive `Fact.host` via `generation_host(driver)`, aggregate fallback usage from `bundle.turn_steps`, and reconstruct `RunInventory.artifacts`. |
| PR-002 | HIGH | IN-SCOPE | `run_analyze` SQLite connection lifecycle, `build_facts(run_dir)` closure, `runs_root` path hygiene, and vacuous JSON-cache-hit monkeypatch test (R1/R3/R4) | `.aw/records/plans/pending/20261219-runindex-04-79yus-tak74-migrate-aw-runs-analyze-onto-the-sqlite-run-index-through-ar.ipd.md` `E-03`, `E-04` item 2; `agent_workflows/run_analytics_cli.py:933-1148`; `agent_workflows/run_analytics_cache.py:687-717` (`update_cache`); `GUIDING_PRINCIPLES.md` P16 | `update_cache` calls a single-arg `build_facts(run_dir)` callback and short-circuits on JSON cache hits; running `aw runs analyze` twice with `read_state` monkeypatched without clearing `run_analytics_cache` passes vacuously without executing `build_facts`. `E-03` also omitted `try...finally: conn.close()`, `incomplete_runs` fallback to `skipped`, and `_repo_rel` formatting for `runs_root`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04` item 2, and `V-03` to close `conn` in `finally`, wire a single-arg closure routing canonical indexed runs to SQLite and external/incomplete runs to direct fallback, format `runs_root` via `_repo_rel`, and clear `run_analytics_cache` + assert `totals["rebuild"] > 0` in the monkeypatch test. |
| PR-003 | MEDIUM | IN-SCOPE | Share `project_run_facts` and quality-flag assembly between direct and SQLite builders (R4) | `.aw/records/plans/pending/20261219-runindex-04-79yus-tak74-migrate-aw-runs-analyze-onto-the-sqlite-run-index-through-ar.ipd.md` `E-02` item 2; `agent_workflows/run_analytics.py:906-940` (`build_cache_facts`) | Re-implementing privacy projection and quality-flag assembly inside `build_cache_facts_from_index` risks drift from `build_cache_facts`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 2 to share the existing `project_run_facts` / quality-flag assembly helper with `build_cache_facts`. |
| PR-004 | LOW | IN-SCOPE | Missing Mermaid `erDiagram` for `IndexedRunBundle` spanning the nine SQLite tables (P) | `.aw/records/plans/pending/20261219-runindex-04-79yus-tak74-migrate-aw-runs-analyze-onto-the-sqlite-run-index-through-ar.ipd.md` `## Proposed changes`; `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 12(a) | Plan introduces `IndexedRunBundle` joining nine SQLite tables without a Mermaid `erDiagram`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a Mermaid `erDiagram` of `INDEXED_RUN_BUNDLE` and its nine SQLite tables in `## Proposed changes`. |

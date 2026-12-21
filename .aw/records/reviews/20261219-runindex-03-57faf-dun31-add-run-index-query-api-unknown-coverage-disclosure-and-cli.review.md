---
subject: 57faf-dun31
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/57faf-dun31.jsonl; use `aw show 57faf-dun31`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 57faf-dun31

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03` items 1-2, `## Project conventions discovered`, `F-02`, `## Proposed changes`, `E-04` items 2-3, `V-03` | Treated `aw show` as one parser + `_run_show`/`show_json` without naming `_p_show_artifact_fallback`, `p_show_artifact`, `_ShowViewOrArtifactSubParsersAction`, or `cli._run_show_meta` | Specified adding `--with-runs` to all three `aw show` artifact parsers (`p_show`, `_p_show_artifact_fallback`, `p_show_artifact`), propagating `parent_with_runs` and refusing non-artifact views in `_ShowViewOrArtifactSubParsersAction`, and wiring `meta_cli.show_json(..., with_runs=...)`, `cli._run_show_meta`, and `cli._run_show` | Prevents `unrecognized arguments: --with-runs` and broken `--format json` dispatch on `aw show` (`PR-001`) |
| `E-03` items 1, 3, `E-05` item 1, `## Project conventions discovered`, `F-03`, `## Required tests / validation`, `OQ-01`, `V-03` | Claimed `aw find` supports `--format json`, cited nonexistent `tests/test_command_surface.py`, and described `command_surface.py` as registering per-flag lists | Corrected `aw find` output modes to `--json`, `--agent`, and text (`if _verb == "find":` -> `_run_find_impl`, keeping `agent_schema.assert_valid_agent_record` valid), replaced `tests/test_command_surface.py` with `tests/test_command_surface_declarations.py`, and clarified `command_surface.py`'s command-level declaration role | Fixes nonexistent flag and test filename (`PR-002`) |
| `E-02` items 2-3, `## Project conventions discovered`, `F-01`, `E-04` item 2, `V-02` | Attached warning-level `incomplete_runs` diagnostics in `meta_cli.index_rebuild` without updating the `if diags:` exit-1 branch | Specified gating `status="findings"` / `exit_code=1` on `any(d.severity == "error" for d in diags)` so warning-level `incomplete_runs` diagnostics preserve exit code `0` when tracked records are valid | Prevents false-positive exit-1 rebuild failures (`PR-003`) |
| `E-01` items 2-4, `E-02` item 2, `F-03` | Left `events`+`actors` join SQL, `refresh_res.incomplete_runs` forwarding, fixed allowlist for `34yef-mak44` tables, empty `id6s` handling, and repo-relative `runs_root` formatting implicit | Specified exact `events JOIN actors` SQL for ambiguous joins, forwarding `refresh_res.incomplete_runs` into `read_run_coverage`, allowlisted `34yef-mak44` table tuple, empty-`id6s` `RunCoverage` return, and repo-relative POSIX `runs_root` formatting when inside `repo_root` | Clarifies query/SQL safety, edge cases, and pasted-JSON path hygiene (`PR-004`) |
| `## Proposed changes` | Included `flowchart TD` only without a structural diagram of the five-entity query result envelope | Added a Mermaid `erDiagram` of `ARTIFACT_RUNS_RESULT`, `RUN_COVERAGE`, `LOCAL_RUNS`, `AMBIGUOUS_JOINS`, `TRACKED_EXECUTION`, and `INCOMPLETE_RUNS` | Satisfies Technical Writing Requirement 12(a) (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds public query APIs on `agent_workflows/run_index.py` and `agent_workflows/artifact_meta.py`, extends `aw index rebuild`, and introduces `--with-runs` on `aw show` and `aw find` (public CLI contract consumed by users, agents, and sibling plans `79yus-tak74` and `28sut-fag42`).
2. Yes. Exposes local run-index data in user-pasted CLI JSON/agent outputs (`aw show --with-runs`, `aw find --with-runs`), requires repo-relative path hygiene for `runs_root`, and enforces explicit `unknown` coverage disclosure and `tracked` labeling (`54kat-nex28 R-10`).
3. Yes. Five execution items across three task groups spanning five production modules (`run_index.py`, `artifact_meta.py`, `meta_cli.py`, `cli.py`, `command_surface.py`) and a new test suite inside the five-child `runindex` Set.
4. Yes. `scope_paths` is declared in `.aw/records/meta/57faf-dun31.jsonl` (6 work paths, unchanged in Round 1).
5. Yes. Missing a parser in `aw show`'s hybrid router breaks CLI parsing; flipping `aw index rebuild` to exit 1 on `incomplete_runs` warnings breaks clean rebuild workflows; and breaking `agent_schema` or `command_surface` quality gates breaks CLI CI.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: specification `54kat-nex28` (`G5`, `R-06`, `R-10`, `AC-02`, `AC-04`, Section 8 delegated choice 3, Section 9), specification `34yef-mak44` Section 5.1/5.2 (`turns`, `turn_items`, `changed_paths`, `plan_items` all keyed with `id6`), `agent_workflows/artifact_meta.py` (`actors` and `events` DDL lines 3421-3445), `agent_workflows/meta_cli.py` (`show_json` lines 528-531, `index_rebuild` lines 681-815 including `if diags:` at line 796 and `cache_rel` at lines 777-779), `agent_workflows/cli.py` (`_ShowViewOrArtifactSubParsersAction` lines 1560-1665, `p_show` lines 6340-6373, `_p_show_artifact_fallback` lines 6376-6405, `p_show_artifact` lines 6541-6568, top-level `aw find` parser lines 6818-7015 confirming no `--format` flag, `_run_show` lines 18668-18905, `_run_show_meta` lines 19216-19271, `_run_find` / `_run_find_impl` lines 23093-23860), `agent_workflows/command_surface.py` (lines 612-665), and `tests/` (`tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, confirming `tests/test_command_surface.py` does not exist).
- Found missing `aw show` hybrid-parser and `_run_show_meta` wiring (`PR-001`), nonexistent `aw find --format json` and `tests/test_command_surface.py` (`PR-002`), `meta_cli.index_rebuild` `if diags:` exit-1 trap (`PR-003`), query/SQL/path-hygiene details (`PR-004`), and missing `erDiagram` (`PR-005`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (6 work paths in `.aw/records/meta/57faf-dun31.jsonl`), `item_dependencies: executed:34mub-ses61`, post-cutover qualified spec citations (`54kat-nex28 G5`, `R-01`, `R-06`, `R-10`, `AC-02`, `AC-04`), absence of hardcoded test-count or live-artifact-count bars, runtime-demonstration reachability of all `V-*` items, `## Deferred / out of scope` carrier subfields (`79yus-tak74`, `28sut-fag42`), `## Approval and execution gate` execution contract, absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - SQL safety: `PR-004` ensures `34yef-mak44` table probing iterates strictly over the fixed allowlist `("turns", "turn_items", "changed_paths", "plan_items")` after checking `sqlite_master`, with parameterized `WHERE id6 = ?` queries and zero dynamic SQL interpolation.
  - Output privacy hygiene: `PR-004` formats `runs_root` relative to `repo_root` when in-repo (matching `meta_cli.index_rebuild`'s `cache_rel` convention) so pasted `aw find --with-runs --json` and `aw show --with-runs --format json` outputs avoid gratuitous local absolute home paths while staying truthful for external `companion`/`home` backends.
  - Default-off safety: `--with-runs` defaults to `False` across `aw show` and `aw find`, leaving default CLI contracts unchanged and rejecting `--with-runs` on non-artifact `aw show` views (`PR-001`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed `aw show` 3-parser hybrid router and `_run_show_meta` wiring (`PR-001`), fixed `aw find` `--json`/`--agent` output wiring and `tests/test_command_surface_declarations.py` (`PR-002`), fixed `meta_cli.index_rebuild` `if diags:` exit-1 bug (`PR-003`), and verified `events JOIN actors` SQL, empty-`id6s` handling, and `refresh_res.incomplete_runs` propagation (`PR-004`).
  - Architecture and operability: reuses lazy `artifact_meta` delegation wrappers (`query_artifact_runs`, `query_artifacts_run_summary`, `read_run_coverage`) preserving zero top-level `runner_shared` import, and reuses existing `CommandResult`, `JsonRenderer`, and `agent_schema.assert_valid_agent_record` contracts.
  - Anti-regression and domain invariants: default flag-off behavior of `aw show` and `aw find` is untouched; `aw index rebuild` exit codes remain `0` for valid tracked records (including empty `runs_root` or warning-only `incomplete_runs`) and `1` only for invalid tracked records.
  - Testing and verification: comprehensive P16-compliant tests in `tests/test_run_index_cli_and_coverage.py` (`@pytest.mark.core`), `tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 6 work `scope_paths`; user documentation sync cleanly assigned to sibling `28sut-fag42`.

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught the missing `_p_show_artifact_fallback`/`p_show_artifact`/`_ShowViewOrArtifactSubParsersAction`/`_run_show_meta` wiring (`PR-001`), the nonexistent `aw find --format json` flag and `tests/test_command_surface.py` (`PR-002`), and the `if diags:` exit-1 trap in `meta_cli.index_rebuild` (`PR-003`).
  2. **Testing & regression**: added test cases for `aw show --with-runs <id6>`, `aw show artifact <id6> --with-runs`, `aw show stale-reviews --with-runs` (exit 2), `aw index rebuild --json` with warning-only `incomplete_runs` (exit 0), and `aw find plans --with-runs --agent`.
  3. **UI / UX**: verified clear human text output (`"Run history: unknown (0 local runs indexed under <runs_root>)"`, never `"never ran"`), clean usage refusal on non-artifact views, and repo-relative `runs_root` display.
  4. **Architect**: verified zero import cycles, allowlisted `34yef-mak44` SQLite introspection, single-query batching in `query_artifacts_run_summary`, and `agent_schema` compatibility.
  5. **Software engineer**: verified `meta_cli.show_json` optional keyword argument (`with_runs: bool = False`) preserves backward compatibility for existing callers.
  6. **Power user**: verified `--with-runs` works before or after `<selector>`, on `aw show artifact`, and across `--format json`, `--json`, `--agent`, and text modes.
  7. **Novice**: added the Mermaid `erDiagram` of the result envelope (`PR-005`) and plain-language unknown-coverage output.
  8. **Stakeholder**: verified full delivery of `54kat-nex28 R-10` ("zero means unknown" + `tracked` labeling) and `R-06` CLI surfacing.

### Step R6

- Checked: evaluated size, conceptual density, and file count (5 E-items, 3 task groups, 6 work `scope_paths`). `57faf-dun31` is already Order 03 of a 5-child Set (`runindex`), cleanly scoped to the query API, coverage disclosure, and CLI integration. Splitting further would separate the query helpers from the CLI commands that validate them.
- Split-Recommended: no

### Step R7

- Checked: Set `runindex` orchestrator `29sux-cuz87` (Order 00) and siblings `87nuf-yiz96` (Order 01, reviewed), `34mub-ses61` (Order 02, reviewed), `79yus-tak74` (Order 04), and `28sut-fag42` (Order 05).
- Interface contracts align across the Set:
  - Consumes `resolve_runs_root`, `refresh_run_index`, `join_event_attempt`, `IncompleteRun`, and the nine populated tables from `87nuf-yiz96` and `34mub-ses61`.
  - Supplies `RunCoverage` and `read_run_coverage` consumed by `79yus-tak74` (`aw runs analyze` migration) and tested by `28sut-fag42`.
  - Dependencies (`executed:34mub-ses61`) and `scope_paths` partition cleanly.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in `54kat-nex28` Section 8 delegated choice 3), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | `aw show` hybrid subparser (`_p_show_artifact_fallback`, `p_show_artifact`, `_ShowViewOrArtifactSubParsersAction`) and `_run_show_meta` missing from CLI wiring (R1/R2/R4) | `.aw/records/plans/pending/20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` `E-03` items 1-2; `agent_workflows/cli.py:1560-1665`, `6340-6405`, `6541-6568`, `18761-18824`, `19216-19271` | `aw show` parses `<selector>` via `_p_show_artifact_fallback`, `show artifact <selector>` via `p_show_artifact`, and parent flags via `p_show` + `_ShowViewOrArtifactSubParsersAction`, and routes `--format json` through `_run_show_meta` -> `meta_cli.show_json`. Adding `--with-runs` only to `p_show` causes `aw show <id6> --with-runs` to fail with `unrecognized arguments`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` items 1-2, `## Project conventions discovered`, `F-02`, `## Proposed changes`, `E-04`, and `V-03` to wire `--with-runs` on all three `aw show` parsers, propagate/refuse in `_ShowViewOrArtifactSubParsersAction`, and wire `meta_cli.show_json(..., with_runs=...)`, `_run_show_meta`, and `_run_show`. |
| PR-002 | HIGH | IN-SCOPE | Nonexistent `aw find --format json` flag and nonexistent `tests/test_command_surface.py` (R1/R2/R4) | `.aw/records/plans/pending/20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` `E-03` items 1, 3, `E-05` item 1, `OQ-01`; `agent_workflows/cli.py:6818-7015`; `agent_workflows/command_surface.py:635-645`; `tests/test_command_surface_declarations.py` | Top-level `aw find` does not accept `--format json` (structured output is `--json` and `--agent` via `_run_find_impl`); `tests/test_command_surface.py` does not exist (actual file is `tests/test_command_surface_declarations.py`); and `command_surface.py` stores command-level declarations rather than per-flag lists. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-05`, `## Project conventions discovered`, `F-03`, `## Required tests / validation`, `OQ-01`, and `V-03` to use `aw find --with-runs --json`/`--agent`, reference `tests/test_command_surface_declarations.py`, and clarify `command_surface.py`. |
| PR-003 | HIGH | IN-SCOPE | `meta_cli.index_rebuild` `if diags:` branch would exit `1` on warning-level `incomplete_runs` diagnostics (R1/R4) | `.aw/records/plans/pending/20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` `E-02` item 3; `agent_workflows/meta_cli.py:780-814` (`index_rebuild`) | `index_rebuild` returns `status="findings", exit_code=1` whenever `diags` is non-empty (`line 796`), so appending warning-level `incomplete_runs` diagnostics into `diags` would fail clean tracked metadata rebuilds with exit code 1. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 3, `F-01`, `E-04` item 2, and `V-02` to gate `exit_code=1` strictly on error-severity diagnostics (`any(d.severity == "error" for d in diags)`), keeping warning-only `incomplete_runs` at `exit_code=0`. |
| PR-004 | MEDIUM | IN-SCOPE | Query SQL details, `incomplete_runs` propagation, empty-`id6s` handling, and repo-relative `runs_root` path hygiene (R1/R3/R4) | `.aw/records/plans/pending/20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` `E-01` items 2-4; `agent_workflows/artifact_meta.py:3421-3445` (`actors`, `events`); `agent_workflows/meta_cli.py:777-779` (`cache_rel`) | Left exact `events JOIN actors` SQL, `refresh_res.incomplete_runs` forwarding, fixed allowlisted `34yef-mak44` table probing, empty-`id6s` `RunCoverage` return, and repo-relative POSIX `runs_root` formatting implicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made all five contracts explicit in `E-01` items 2-4, `E-02` item 2, and `F-03`. |
| PR-005 | LOW | IN-SCOPE | Missing Mermaid `erDiagram` for query result entities (P) | `.aw/records/plans/pending/20261219-runindex-03-57faf-dun31-add-run-index-query-api-unknown-coverage-disclosure-and-cli.ipd.md` `## Proposed changes`; `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 12(a) | Plan introduces and connects five result entities (`ArtifactRunsResult`, `RunCoverage`, `local_runs`, `ambiguous_joins`, `tracked_execution`, plus `incomplete_runs`) without a Mermaid `erDiagram`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a concise Mermaid `erDiagram` in `## Proposed changes` alongside the existing `flowchart TD`. |

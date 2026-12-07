---
subject: 47vik-tuy16
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/47vik-tuy16.jsonl; use `aw show 47vik-tuy16`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 47vik-tuy16

## Subject-Path

.aw/records/plans/pending/20261207-restriage-01-47vik-tuy16-back-fill-outcome-and-consumed-by-on-research-triage-and-pro.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited production modules (`agent_workflows/artifact_meta.py`, `agent_workflows/research_index.py`, `agent_workflows/research_archive.py`, `agent_workflows/cli.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_contract.py`, `agent_workflows/attention_contract.py`), tests (`tests/test_research_archive.py`, `tests/test_research_index.py`), documentation (`README.md`, `docs/artifact-lifecycles.md`), governing specification `10naf-vim64`, and backlog item `26yij-fig15` were verified directly from repository files and live metadata queries. Four findings (`PR-001`..`PR-004`) were identified—all with `Low` overall remediation risk—and fixed in place across the plan. Post-revision `aw ipd lint --phase review-finalize --agent` passed (exit 0, `outcome: clean`, 0 findings). Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-01` items 2-3 & `## Proposed changes` section 1 | Referenced `_EXEC_SCAN_ROOTS` as shared without hoisting it from `cited_by_executed_ids`; omitted the concrete metadata-v2 executed-artifact predicate for `executed_consumer_ids` and the legacy citer `id6` extraction path | Instructs hoisting `_EXEC_SCAN_ROOTS` to module scope, specifies the exact metadata-v2 predicate for `ipd`/`spec`/`backlog` (explicitly warning that metadata-v2 IPDs store `disposition=None`) with `types` and `id6s` filtering, and specifies legacy `id6` extraction via `artifact_meta.query` / `artifact_meta.read_text` + `_core.is_valid_artifact_id` | Check R4/A & R2/G (`PR-002`); Technical writing standard Req 5 |
| `E-02` items 2-3 & `## Proposed changes` section 2 | Checked only for empty strings in `m.new_consumed_by`; did not reject `new_outcome="adopted"` with `new_consumed_by=()`; omitted `repo_root=repo_root` on `RI._scan_docs`; included a 50-word sentence with unreachable `"informational"` fallback clauses in Branch 1 and left `exec_consumers` implicit when no hot doc has `consumed_by` | Rejects non-string or blank (`not c.strip()`) `new_consumed_by` entries and `new_outcome="adopted"` paired with `new_consumed_by=()`; passes `repo_root=repo_root` to `RI._scan_docs`; splits Branch 1 into two direct sentences removing the unreachable fallback; makes `exec_consumers = set()` explicit when `existing_consumers` is empty | Check R4/A & R3/B (`PR-003`); Technical writing standard Reqs 2, 5, 11 |
| `E-03` item 1 | Used `list(m.new_consumed_by)` without `None` guard and left human list delimiter implicit | Specifies `list(m.new_consumed_by or ())` and comma-space joining matching `research_cmd.py::_render_list` | Technical writing standard Req 5 |
| `## Proposed changes` Mermaid `flowchart TD` | Node `R` used programmer shorthand `"unless non-none-yet"` | Reworded to `"preserve adopted/informational/rejected outcome or set outcome=adopted"` to match E-02 terminology | Technical writing standard Reqs 1, 12(e) |
| `## Required tests / validation` item 2, `V-01`, `V-03` | Pinned mutable live-repository artifact states (`62kuv-wej72`, `32vev-nob11`, and live `reference`+`archive` preview rows) as hard verification bars | Reframed live-repo checks using the re-derivation convention (citing `62kuv-wej72` and `32vev-nob11` as authoring-time context only) and anchored binding class coverage in the isolated test suites | Check R2/G re-derivation convention (`PR-004`) |
| `## Spec / documentation sync` | Checked `README.md` only | Records that `docs/artifact-lifecycles.md` (`# 4. Research`) and `agent_workflows/cli.py`'s `"research promote"` summary were checked and remain accurate | Check R4 spec/doc sync |
| `## Approval and execution gate` items 2 & 5 | Unconditionally instructed the executor to run `aw ipd finalize` and omitted `--scope-reason`/`--scope-ack` justification wording on the scope fence | States unconditional `aw ipd finalize 47vik-tuy16` obligation (no hand-rolled `git mv`) with conditional runner/executor ownership, and adds `--scope-reason`/`--scope-ack` scope-fence justification wording | Check R2/G & S7 execution contract (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/47vik-tuy16.jsonl` (`plan_role: child`, `order: 1`, `set: restriage`, `from_backlog: 26yij-fig15`, `blocks_release: next`, `item_dependencies: none`, 6 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items).

1. Yes — changes the public CLI output of `aw research promote --suggest` across human, `--json`, and `--agent` modes, extends `research_archive.Move`, changes `suggest_triage` classification and `apply_moves` atomic write behavior, and fulfills specification `10naf-vim64` Acceptance Criterion 5.
2. No — touches `agent_workflows/artifact_meta.py`, `agent_workflows/research_index.py`, `agent_workflows/research_archive.py`, `agent_workflows/cli.py`, and two research test files; none guard private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — small, cohesive single-feature change (4 E-items across 4 tightly coupled modules plus 2 test modules).
4. Yes — `scope_paths` lists all 6 modified files (`agent_workflows/artifact_meta.py`, `agent_workflows/research_index.py`, `agent_workflows/research_archive.py`, `agent_workflows/cli.py`, `tests/test_research_archive.py`, `tests/test_research_index.py`).
5. Yes — a bug in `apply_moves` or `suggest_triage` could write invalid `outcome`/`consumed_by` metadata events, trigger provenance drift, or misclassify live research documents for archival.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (`query_research_citations`, `research_citations` schema, `REGISTRY['research']`, `query`, `append`, `read_text`, `_SQLITE_IN_CHUNK_SIZE`), `agent_workflows/research_index.py` (`_scan_docs`, `cited_by_executed_ids`, `_EXEC_SCAN_ROOTS`, `_plan_is_executed`, `_spec_is_implemented`, `_backlog_is_done`, `resolvable_consumer_ids`, `check_drift`, `run_prompt_set_ids`), `agent_workflows/research_archive.py` (`Move`, `plan_transition_for_path`, `_collect_all_citations`, `_age_days`, `sweep_candidates`, `apply_moves`, `suggest_triage`, `run_promote`), `agent_workflows/research_cmd.py` (`plan_set_outcome`, `run_set_outcome`, `_outcome_update_fields`), `agent_workflows/cli.py` (`_build_parser_impl` `p_research_promote` and `"research promote"` summary), `agent_workflows/attention_contract.py` (`refuse_unsafe_descriptive`), `agent_workflows/research_contract.py` (`OUTCOMES`, `HOT_STATUSES`), `tests/test_research_archive.py` (`SuggestTriageTests`), `tests/test_research_index.py`, `README.md`, `docs/artifact-lifecycles.md`, spec `10naf-vim64`, backlog `26yij-fig15`, and live repository metadata/citation counts (168 indexed research docs, 42 hot docs, 30 with executed citers, 1 draft-only `62kuv-wej72`, 11 currently skipped including `32vev-nob11`, `56qac-pep87`, and 9 aged 29-54d uncited docs). All cited symbols and live measurements resolved accurately, except `_EXEC_SCAN_ROOTS` is currently function-local inside `cited_by_executed_ids` (`agent_workflows/research_index.py:908`) and `artifact_meta.query` returns `disposition=None` for all 2,103 IPDs (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (6 files match all plan edits), `item_dependencies` (`none`), `aw ipd lint --phase author --agent` (clean, exit 0) and `aw ipd lint --phase review-finalize --agent` (clean, exit 0), runtime-demonstration reachability (every runtime check in `V-01`..`V-04` maps directly to `E-01`..`E-04`), re-derivation convention (`PR-004` fixed live-repo pins in `V-01`, `V-03`, and `Required tests / validation`), and execution contract (`PR-001` fixed unconditional `aw ipd finalize` and scope-fence wording).

### Step R3

- Checked: `apply_moves` path-containment pre-validation (`_check_contained`), destination uniqueness/non-collision, `R.OUTCOMES` membership check, `attention_contract.refuse_unsafe_descriptive` + non-blank string validation (`PR-003`), parameterized SQLite `IN (...)` chunked queries in `query_research_citers`, preview-by-default H2 human-confirmation gate (`--apply` required to mutate), and no secret handling or privilege bypasses.

### Step R4

- Checked: Atomicity (single `artifact_meta.append` call committing `[transition_event, set_event]` under one artifact lock after full pre-validation), metadata-v2 vs legacy parity (`PR-002`), provenance invariants (`DANGLING_CONSUMED_RULE`, `ADOPTED_NO_CONSUMER_RULE` guarded in `PR-003`, `STALE_STATE_RULE`, `STATUS_TIER_MISMATCH_RULE`), existing caller compatibility (defaulted trailing fields on `Move`; `cited_by_executed_ids` unchanged), right-sizing (4 E-items, 6 Scope-Paths, one concern per E-item, executable in focused passes), and spec/doc sync (`10naf-vim64` AC-5, `cli.py`, `README.md`, `docs/artifact-lifecycles.md`).

### Step S5

- Checked: Pre-existing open questions `OQ-01` and `OQ-02` (both `Blocking: no`, `Status: resolved`, backed by verified live-corpus evidence and existing `sweep_candidates` policy), plus all four review findings (`PR-001`..`PR-004`, all `Low` Remediation Risk and fixed in place). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R2 Executability / S7 Gate | plan `## Approval and execution gate` items 2 and 5 | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize`, omitting conditional runner/executor ownership (runner finalizes under `aw oc run`/`aw agy run`; standalone executor runs `aw ipd finalize`) and explicit prohibition of hand-rolled `git mv`. Item 2 also omitted the `--scope-reason`/`--scope-ack` justification rule for scope-fence deviations. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Approval and execution gate` items 2 and 5 to state the `--scope-reason`/`--scope-ack` scope-fence convention and the unconditional `aw ipd finalize 47vik-tuy16` obligation (no hand-rolled `git mv`) with conditional runner/executor ownership (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `agent_workflows/artifact_meta.py:7038` (`query`), `agent_workflows/research_index.py:908` (`_EXEC_SCAN_ROOTS` inside `cited_by_executed_ids`), plan `E-01` items 2-3 & `## Proposed changes` 1 | On this metadata-v2 repository, `artifact_meta.query(type="ipd")` returns `disposition=None` for all 2,103 IPDs while `status=="executed"` and `path` under `plans/executed/` match all 2,030 executed IPDs. `E-01` item 3 omitted the concrete metadata-v2 executed-artifact predicate for `executed_consumer_ids`, risking a zero-match bug if an executor filtered on `disposition="executed"`. Additionally, `_EXEC_SCAN_ROOTS` is currently local to `cited_by_executed_ids` rather than module-scoped, and legacy citer `id6` extraction was unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified the exact metadata-v2 predicate for `executed_consumer_ids` (`types=("ipd", "spec", "backlog")` with `id6s` filtering, checking `st.disposition == "executed"`, `st.status == "executed"`, or `st.path` under `plans/executed/` for IPDs; `st.status == "implemented"` for specs; `st.status == "done"` or `st.path` under `backlog/done/` for backlog; skipping `id_derived`), required hoisting `_EXEC_SCAN_ROOTS` to module scope, and specified legacy `id6` extraction via `artifact_meta.query` / `artifact_meta.read_text` + `_core.is_valid_artifact_id` across `E-01`, `Proposed changes` 1, and `V-01` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / R3 Input validation | `agent_workflows/attention_contract.py:756` (`refuse_unsafe_descriptive`), `agent_workflows/research_index.py:1039` (`ADOPTED_NO_CONSUMER_RULE`), `agent_workflows/research_archive.py:873` (`suggest_triage`), plan `E-02` items 2-3 | `apply_moves` pre-validation checked only for empty strings and `refuse_unsafe_descriptive`, which passes whitespace-only strings (`"   "`) and permits `new_outcome="adopted"` with `new_consumed_by=()` (immediately triggering `adopted-without-consumer` drift). Also, `suggest_triage` called `RI._scan_docs(research_root)` without `repo_root=repo_root`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02` item 2 and `Proposed changes` 2 to reject non-string/blank (`not c.strip()`) `new_consumed_by` entries and `new_outcome="adopted"` paired with `new_consumed_by=()`, passed `repo_root=repo_root` to `RI._scan_docs`, and added these cases to `E-04` and `V-02` (recommendation strength: strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability (Re-derivation convention) | plan `## Required tests / validation` item 2, `V-01`, and `V-03` | `## Required tests / validation` item 2, `V-01`, and `V-03` pinned mutable live-repository artifact states (`62kuv-wej72` draft-only cited, `32vev-nob11` hot, and the live repo emitting both `reference` and `archive` preview entries) as hard verification bars rather than re-deriving against execution-time live state. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reframed live-repo checks in `## Required tests / validation` item 2, `V-01`, and `V-03` to state required properties re-derived at execution time (citing `62kuv-wej72` and `32vev-nob11` as authoring-time context only) while anchoring binding classification coverage in the isolated test suites (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which metadata-v2 predicate should `executed_consumer_ids` use to identify executed IPDs, specs, and backlog items? | Query `artifact_meta.query(types=("ipd", "spec", "backlog"), id6s=...)` and match IPDs on `disposition == "executed"` or `status == "executed"` or `path` under `plans/executed/`; specs on `status == "implemented"`; backlog on `status == "done"` or `path` under `backlog/done/`, skipping `id_derived`. | Filter IPDs on `disposition="executed"` alone (returns 0 of 2,030 executed IPDs on this metadata-v2 repo because `disposition` is `None`) or scan Markdown files on disk (defeats SQLite cache performance). | `agent_workflows/artifact_meta.py:7769-7785` (`query_research_citations`); live `artifact_meta.query(type="ipd")` inspection showing 0 `disposition=='executed'` vs 2,030 `status=='executed'` and `plans/executed/%`. | yes |
| D-2 | Should `apply_moves` reject `new_outcome="adopted"` paired with `new_consumed_by=()` during pre-validation? | Yes — raise `RuntimeError` before any `artifact_meta.append` call when `m.new_outcome == "adopted"` and `m.new_consumed_by is not None and len(m.new_consumed_by) == 0`. | Allow the write and let `check_drift` fail later (violates fail-closed pre-validation in `apply_moves` and immediately introduces `adopted-without-consumer` drift). | `agent_workflows/research_index.py:1039,1112-1121` (`ADOPTED_NO_CONSUMER_RULE`); spec `10naf-vim64` Section 3.3 & AC-2. | yes |

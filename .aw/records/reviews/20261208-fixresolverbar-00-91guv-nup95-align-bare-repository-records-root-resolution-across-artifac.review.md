---
subject: 91guv-nup95
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91guv-nup95.jsonl; use `aw show 91guv-nup95`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91guv-nup95

## Subject-Path

.aw/records/plans/pending/20261208-fixresolverbar-00-91guv-nup95-align-bare-repository-records-root-resolution-across-artifac.ipd.md

## Round 1

Pre-execution orchestrator review conducted 2026-12-08 at `orchestrator` review depth (Check T skipped per spec `34var-nim29` Section 5.1) against the current repository state and all three reviewed child plans in Set `fixresolverbar` (`76xes-jum50`, `59zes-cix36`, `20sah-nas68`). Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings, including `IPD-S407` typed child-tracking rows) and `aw ipd coverage 91guv-nup95` passed (`Orchestrator 91guv-nup95 is ready for review.`). Every child plan, its metadata log, review record, `scope_paths`, `item_dependencies`, backlog item `34raq-qis62`, specification `22moq-row81` Section 7, and all cited modules and `resolve_project_context` call sites across `agent_workflows/` were verified directly from repository files. Three findings (`PR-001`..`PR-003`), all with `Low` overall Remediation Risk, were fixed in place across the orchestrator. Post-revision `aw ipd coverage --no-commit 91guv-nup95` recorded a fresh passing coverage event (`Orchestrator 91guv-nup95 is ready for review.`), and `aw ipd lint --phase review-finalize --agent` passed (exit 0, `outcome: clean`, 0 findings). Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-02`, `E-03`, `## Child IPDs` row 02, `## Completion criteria` bullets 2-3, `## Cross-IPD validation` bullet 1 | Omitted `59zes-cix36`'s post-review `plans._resolve_area_dir` (`project_context.project_records_dir`), `suite_cache._warm_metadata_index_cache` early-return removal, and `_GitReadAtCtx` `_meta_state_root` alignment; wrote `review_split` without symbol name | Aligns all four orchestrator sections with reviewed children `59zes-cix36` (`PR-001`..`PR-003`) and `20sah-nas68` (`PR-001`, `review_split._meta_context`) | Check R7 Cross-Plan Consistency (`PR-001`) |
| `V-01`..`V-03`, `## Approval and execution gate` | Offered `aw ipd board --set fixresolverbar` as an alternative (`or`) to `aw show <child-id6>` for confirming recorded diffs and test output, and omitted execution-contract clauses in the gate | Requires `aw show <child-id6>` in `V-01`..`V-03` (keeping `aw ipd board --set fixresolverbar` optional for Set summary only) and adds full orchestrator execution contract (`status: approved`, resolved open questions, `scope_paths` with `--scope-reason`/`--scope-ack`, conditional runner retirement vs. standalone `aw ipd finalize`, prohibition on raw `git mv`, hard-MUST pasted output, path-scoped `aw commit`, never-push) | Check R2 Executability / S7 Execution Contract (`PR-002`) |
| `## Goal`, `E-01` | Described graduated backlog `34raq-qis62` as "open", packed all three children into one 63-word sentence, and cited bare `aw find` in `E-01` | Updates backlog status to "graduated", breaks the child-summary sentence into a concise list per technical-writing requirement 2, and cites `aw find all --paths` in `E-01` matching `76xes-jum50` (`PR-001`) | Check P Proofread / Check R1 References (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step R1

- Checked: `.aw/records/meta/91guv-nup95.jsonl`, `.aw/records/meta/76xes-jum50.jsonl`, `.aw/records/meta/59zes-cix36.jsonl`, `.aw/records/meta/20sah-nas68.jsonl`, `.aw/records/meta/34raq-qis62.jsonl`, `.aw/records/backlog/graduated/20261107-fixresolverbar-01-34raq-qis62-records-root-resolver-divergence.backlog.md`, `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` Section 7 (`L117-130`), all three child IPDs and their Round 1 review records in Set `fixresolverbar`, `aw ipd board --set fixresolverbar`, and every cited symbol across `agent_workflows/project_context.py`, `agent_workflows/artifact_meta.py` (24 `project_context or _proj_ctx.resolve_project_context()` entry points), `agent_workflows/plans.py`, `agent_workflows/partition.py`, `agent_workflows/suite_cache.py`, `agent_workflows/check_engine.py`, `agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py`, `agent_workflows/review_split.py`, `agent_workflows/runner_shared.py`, `agent_workflows/doctor.py`, and `tests/test_records_root_accessor.py` plus the three existing regression test modules. Also audited all remaining `resolve_project_context` call sites across `agent_workflows/` (`artifact_adopt.py`, `set_records.py`, `work_cmd.py`, `cli.py`, `artifact_core.py`) confirming no unaddressed metadata readers remain. Caught stale "open" status on graduated backlog `34raq-qis62` (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` map 1:1 to `V-01`..`V-03`, `rows: 3 -> 3`, all typed `CONFIRM <child-id6> REACHED executed`), `scope_paths` (`[".aw/records/plans/pending/20261208-fixresolverbar-00-91guv-nup95-align-bare-repository-records-root-resolution-across-artifac.ipd.md"]`), `item_dependencies` (`none`), `aw ipd lint --phase author --agent` (clean, exit 0, `IPD-S407` conforming), `aw ipd coverage 91guv-nup95` (pre-revision pass, exit 0) and `aw ipd coverage --no-commit 91guv-nup95` (post-revision pass, exit 0, `IPD-S408` conforming), `aw ipd lint --phase review-finalize --agent` (clean, exit 0), evidence reachability in `V-01`..`V-03` (fixed misleading `or aw ipd board --set fixresolverbar` alternative in `PR-002`), and execution contract in `## Approval and execution gate` (`PR-002`).

### Step R7

- Checked: Entire Set `fixresolverbar` across orchestrator `91guv-nup95` (Order 00) and all three reviewed children `76xes-jum50` (Order 01, `item_dependencies: none`, 2 `scope_paths`), `59zes-cix36` (Order 02, `item_dependencies: executed:76xes-jum50`, 5 `scope_paths`), and `20sah-nas68` (Order 03, `item_dependencies: executed:59zes-cix36, executed:76xes-jum50`, 7 `scope_paths`). Verified exact child filenames in `## Child IPDs, sequence, and dependencies`, Mermaid flowchart agreement (requirement 12(d)), exact 10-module production partition (1 + 4 + 5) with serialized `tests/test_records_root_resolver_alignment.py` ownership (`01 -> 02 -> 03`), matching `blocks_release: next` and `from_backlog: 34raq-qis62` across all four plans, matching `Carrier-Declined` exclusions, and zero unowned obligations. Reconciled `91guv-nup95` with the Round 1 review revisions of `59zes-cix36`, `20sah-nas68`, and `76xes-jum50` (`PR-001`, `PR-003`).

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, confirmed by Set-wide audit of all `resolve_project_context` call sites and `Owner:` tags) and all three findings (`PR-001`..`PR-003`, all `Low` overall Remediation Risk and fixed in place). Recorded one reversible review decision (`D-1`) in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R7 Cross-Plan Consistency | `.aw/records/plans/pending/20261208-fixresolverbar-02-59zes-cix36-route-unpatched-metadata-readers-in-plans-partition-suite-ca.ipd.md` (`E-01`..`E-03`), `.aw/records/reviews/20261208-fixresolverbar-02-59zes-cix36-route-unpatched-metadata-readers-in-plans-partition-suite-ca.review.md` (`PR-001`..`PR-003`), `.aw/records/plans/pending/20261208-fixresolverbar-03-20sah-nas68-consolidate-ad-hoc-bare-repo-metadata-fallbacks-in-cli-ipd-l.ipd.md` (`E-02`..`E-03`), plan `E-02` (`L26`), `E-03` (`L33`), `## Child IPDs` (`L41`), `## Completion criteria` (`L54-L55`), `## Cross-IPD validation` (`L59`) | After Round 1 reviews hardened children `59zes-cix36` and `20sah-nas68`, the orchestrator omitted `59zes-cix36`'s `plans._resolve_area_dir` alignment (`project_context.project_records_dir`), `suite_cache._warm_metadata_index_cache` early-return removal, and `_GitReadAtCtx` `_meta_state_root` alignment, and named `review_split` without its exact symbol `review_split._meta_context`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `## Child IPDs` row 02, `## Completion criteria` bullets 2-3, and `## Cross-IPD validation` bullet 1 to match the reviewed contracts of `59zes-cix36` and `20sah-nas68` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36`, `aw ipd board --set fixresolverbar`, plan `V-01`..`V-03` (`L91-L102`), `## Approval and execution gate` (`L104-L109`) | `## Approval and execution gate` lacked required execution-contract clauses (`status: approved`, resolved open-questions note, `scope_paths` with `--scope-reason`/`--scope-ack`, hard-MUST pasted-output honesty rule, path-scoped `aw commit` / never-push, and conditional runner retirement vs. standalone `aw ipd finalize` forbidding raw `git mv`), and `V-01`..`V-03` listed `aw ipd board --set fixresolverbar` as an alternative (`or`) to `aw show <child-id6>` even though `aw ipd board` lists only status-grouped paths and cannot confirm diffs or test output. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Completed `## Approval and execution gate` with all required orchestrator execution-contract clauses and updated `V-01`..`V-03` to require `aw show <child-id6>` while keeping `aw ipd board --set fixresolverbar` optional for the Set summary (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P / R1 References | `.aw/records/meta/34raq-qis62.jsonl` (`status: graduated`), `.aw/records/plans/pending/20261208-fixresolverbar-01-76xes-jum50-align-artifact-meta-records-root-resolution-with-project-rec.ipd.md` (`E-03`), plan `## Goal` (`L12`), `E-01` (`L22`) | `## Goal` called graduated backlog `34raq-qis62` "open" and packed all three child summaries into a 63-word sentence, and `E-01` cited bare `aw find` rather than `aw find all --paths` (fixed in `76xes-jum50` `PR-001`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "graduated backlog item `34raq-qis62`" with a concise per-child list and updated `E-01` to cite `aw find all --paths` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `V-01`..`V-03` accept `aw ipd board --set fixresolverbar` alone as a substitute for `aw show <child-id6>` when confirming recorded diffs and test output? | Require `aw show <child-id6>` as the primary evidence and list `aw ipd board --set fixresolverbar` only as an optional companion Set summary. | Keeping `(or aw ipd board --set fixresolverbar)` (unsatisfiable for verifying recorded diffs and test results because `aw ipd board` prints only status-grouped paths) or removing `aw ipd board` entirely. | Observed output of `aw ipd board --set fixresolverbar` and `.aw/system/workflows/plan-review/steps/r2-executability.md:73`. | yes |

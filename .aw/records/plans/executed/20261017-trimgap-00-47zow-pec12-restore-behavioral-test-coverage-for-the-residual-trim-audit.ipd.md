---
id: 47zow-pec12
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/47zow-pec12.jsonl; use `aw show 47zow-pec12`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Restore behavioral test coverage for the residual trim-audit gaps across 45 modules

## Concern

Backlog item `22xem-raq70` is the residual rollup of the uncited trim-audit (`73zom-mat56` `## Filing plan` groups 16 through 60): 135 production keys across 44 modules that the routine non-slow test selection did not reach at baseline HEAD `86f0d88d`, plus 34 test names missing from the recreated `tests/test_run_summary_table.py` (group 40, `render_stream.py`), all because suite trim `19313eed` deleted the behavioral tests that drove them. This orchestrator sequences the eight child plans that restore that coverage, and is ALSO the Order-0 parent of the Set's thirteen per-item children (Orders 02, 04 to 15), each graduated from its own `trimgap` backlog item (groups 2 to 15 of the same filing plan), because the runner reads Set membership from disk (`runner_shared.read_set_membership`) and gates retirement on every one of them.

## Scope

Orchestration only: confirm each of the twenty-one children below reaches `executed`. No code, test, spec or record work of its own. The eight `22xem-raq70` children partition the 45 residual groups by module family; the thirteen per-item children each own one backlog item. No Scope-Paths file is shared between any two of the 21 children (checked at review).

## Goal

Graduate backlog `22xem-raq70` into executable children whose combined effect is that every one of the 135 residual keys is reached and mutation-guarded by the routine bare core-tier run, and 33 of the 34 missing run-summary tests are back; and confirm that the Set's thirteen per-item children, each governed by its own backlog item and its own Goal, also finished. This plan only confirms the children finished.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: confirm the children

- [ ] E-01 CONFIRM 15bej-faj33 REACHED executed
  - Depends on: none
  - Expected outcome: `15bej-faj33` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 91xuj-yew70 REACHED executed
  - Depends on: none
  - Expected outcome: `91xuj-yew70` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 38yam-saf80 REACHED executed
  - Depends on: none
  - Expected outcome: `38yam-saf80` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 62peg-tib19 REACHED executed
  - Depends on: none
  - Expected outcome: `62peg-tib19` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 59bug-ged30 REACHED executed
  - Depends on: none
  - Expected outcome: `59bug-ged30` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 17rex-jot43 REACHED executed
  - Depends on: none
  - Expected outcome: `17rex-jot43` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 95pen-haf74 REACHED executed
  - Depends on: none
  - Expected outcome: `95pen-haf74` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-08 CONFIRM 37kuc-xez96 REACHED executed
  - Depends on: none
  - Expected outcome: `37kuc-xez96` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

### Task group 2: confirm the per-item children

- [ ] E-09 CONFIRM 16daf-zuz31 REACHED executed
  - Depends on: none
  - Expected outcome: `16daf-zuz31` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-10 CONFIRM 46pip-yub60 REACHED executed
  - Depends on: none
  - Expected outcome: `46pip-yub60` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-11 CONFIRM 13coh-kam58 REACHED executed
  - Depends on: none
  - Expected outcome: `13coh-kam58` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-12 CONFIRM 28yaj-wum41 REACHED executed
  - Depends on: none
  - Expected outcome: `28yaj-wum41` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-13 CONFIRM 87nis-dac67 REACHED executed
  - Depends on: none
  - Expected outcome: `87nis-dac67` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-14 CONFIRM 70siw-vib15 REACHED executed
  - Depends on: none
  - Expected outcome: `70siw-vib15` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-15 CONFIRM 91yah-qer89 REACHED executed
  - Depends on: none
  - Expected outcome: `91yah-qer89` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-16 CONFIRM 21huc-pug58 REACHED executed
  - Depends on: none
  - Expected outcome: `21huc-pug58` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-17 CONFIRM 80cof-yug17 REACHED executed
  - Depends on: none
  - Expected outcome: `80cof-yug17` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-18 CONFIRM 99dan-but91 REACHED executed
  - Depends on: none
  - Expected outcome: `99dan-but91` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-19 CONFIRM 42zat-xeb56 REACHED executed
  - Depends on: none
  - Expected outcome: `42zat-xeb56` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-20 CONFIRM 78ger-kam43 REACHED executed
  - Depends on: none
  - Expected outcome: `78ger-kam43` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-21 CONFIRM 50zax-rak23 REACHED executed
  - Depends on: none
  - Expected outcome: `50zax-rak23` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 2 | `16daf-zuz31` | `20261017-trimgap-02-16daf-zuz31-restore-behavioral-test-coverage-for-run-analytics-cli-analy.ipd.md` | Backlog `54zaw-zus97`: restores behavioral test coverage for run_analytics_cli analyze and query leaves. | none |
| 4 | `46pip-yub60` | `20261017-trimgap-04-46pip-yub60-restore-behavioral-test-coverage-for-run-analytics-taxonomy.ipd.md` | Backlog `95fad-vis76`: restores behavioral test coverage for run_analytics_taxonomy. | none |
| 5 | `13coh-kam58` | `20261017-trimgap-05-13coh-kam58-restore-behavioral-test-coverage-for-run-packet-step-packets.ipd.md` | Backlog `92hib-ter51`: restores behavioral test coverage for run_packet step packets and outcome envelopes. | none |
| 6 | `28yaj-wum41` | `20261017-trimgap-06-28yaj-wum41-restore-behavioral-test-coverage-for-run-analytics-submit-tr.ipd.md` | Backlog `95nuf-mam83`: restores behavioral test coverage for run_analytics_submit transport, consent and validation. | none |
| 7 | `87nis-dac67` | `20261017-trimgap-07-87nis-dac67-restore-behavioral-test-coverage-for-run-analytics-export.ipd.md` | Backlog `64rar-peq71`: restores behavioral test coverage for run_analytics_export. | none |
| 8 | `70siw-vib15` | `20261017-trimgap-08-70siw-vib15-restore-behavioral-test-coverage-for-migration-complex-coord.ipd.md` | Backlog `92gah-gis41`: restores behavioral test coverage for migration_complex coordinators, Fix Bar, consent gates and setup state machine. | none |
| 9 | `91yah-qer89` | `20261017-trimgap-09-91yah-qer89-restore-behavioral-test-coverage-for-engine-py-opt-in-hooks.ipd.md` | Backlog `77was-kot18`: restores behavioral test coverage for engine.py opt-in hooks, shim customization, managed blocks and lane merge. | none |
| 10 | `21huc-pug58` | `20261017-trimgap-10-21huc-pug58-restore-behavioral-test-coverage-for-lifecycle-fixtures-matr.ipd.md` | Backlog `36qec-fuy70`: restores behavioral test coverage for lifecycle_fixtures matrix runners, registry and isolation. | none |
| 11 | `80cof-yug17` | `20261017-trimgap-11-80cof-yug17-restore-behavioral-test-coverage-for-migration-compact-contr.ipd.md` | Backlog `79zeg-fec93`: restores behavioral test coverage for migration_compact contracts, projections, shim resolution and promotion gates. | none |
| 12 | `99dan-but91` | `20261017-trimgap-12-99dan-but91-restore-behavioral-test-coverage-for-migration-inventory-dis.ipd.md` | Backlog `49hig-tiw24`: restores behavioral test coverage for migration_inventory disposition inventory, shared harnesses and plan-review views. | none |
| 13 | `42zat-xeb56` | `20261017-trimgap-13-42zat-xeb56-restore-behavioral-test-coverage-for-clean-delta-adapter-man.ipd.md` | Backlog `30wez-bux55`: restores behavioral test coverage for clean_delta adapter manifest, purity, conversion, drift, repair and uninstall. | none |
| 14 | `78ger-kam43` | `20261017-trimgap-14-78ger-kam43-restore-behavioral-test-coverage-for-run-gates-human-decisio.ipd.md` | Backlog `29kaf-gik69`: restores behavioral test coverage for run_gates human decision gates. | none |
| 15 | `50zax-rak23` | `20261017-trimgap-15-50zax-rak23-restore-behavioral-test-coverage-for-run-analytics-telemetry.ipd.md` | Backlog `50cew-por16`: restores behavioral test coverage for run_analytics_telemetry. | none |
| 16 | `15bej-faj33` | `20261017-trimgap-16-15bej-faj33-restore-behavioral-test-coverage-for-run-analytics-wizard-re.ipd.md` | Groups 16, 19, 21, 34, 39, 50 (22 keys): restores the run-analytics wizard, report, findings, config, e2e and privacy test modules with neutral canaries and core markers. | none |
| 17 | `91xuj-yew70` | `20261017-trimgap-17-91xuj-yew70-restore-behavioral-test-coverage-for-the-set-executor-worktr.ipd.md` | Groups 17, 20, 24, 28, 29, 31, 33, 35, 41, 43 (41 keys): restores the Set executor, exec-set workflow, host runner and host adapter skill tests, plus residual tests for `SkillPackage.to_dict`, `resource_paths` and `advertises_supported`. | none |
| 18 | `38yam-saf80` | `20261017-trimgap-18-38yam-saf80-restore-behavioral-test-coverage-for-check-engine-layout-dep.ipd.md` | Groups 18, 51, 53, 58 (8 keys): restores the layout, dependency-check, dependency-statement-hook, review-decision and doctor version-drift tests, plus residual tests for `_blocking_escalated_finding_ids` and `_on_staged_file`. | none |
| 19 | `62peg-tib19` | `20261017-trimgap-19-62peg-tib19-restore-behavioral-test-coverage-for-benchmark-manifest-corp.ipd.md` | Groups 22, 25, 27, 47 (25 keys): restores the benchmark corpus test module plus residual tests for `is_ground_truth_accessible` and `is_critical_class`. | none |
| 20 | `59bug-ged30` | `20261017-trimgap-20-59bug-ged30-restore-behavioral-test-coverage-for-layout-migration-litter.ipd.md` | Groups 23, 26 (7 keys): restores the layout-migration, grammar-facet rename and storage companion test modules with per-test core markers. | none |
| 21 | `17rex-jot43` | `20261017-trimgap-21-17rex-jot43-restore-behavioral-test-coverage-for-agy-cli-surfaces-term-c.ipd.md` | Groups 30, 32, 36, 38, 42, 48, 54, 56 (19 keys): restores the agy CLI surface, Term component, attention stem, renderer boundary, output contract, SIGINT handler and comms tests, plus residual tests for the comms validators, `has_findings` and `reset_signal_ladder`. | none |
| 22 | `95pen-haf74` | `20261017-trimgap-22-95pen-haf74-restore-behavioral-test-coverage-for-rename-history-selector.ipd.md` | Groups 37, 44, 45, 46, 49, 52, 55, 57, 59, 60 (13 keys): restores the rename, regroup, rename-ledger, research-priority, reference-matcher, selector, readiness-recheck, gate-answer and run-state tests, plus residual tests for `_synthetic_key` and `Resolution.is_unique`. | none |
| 23 | `37kuc-xez96` | `20261017-trimgap-23-37kuc-xez96-restore-the-stranded-run-and-dispatchable-work-tests-of-test.ipd.md` | Group 40 (34 missing names, `render_stream.py`): appends 33 of the missing run-summary tests to `tests/test_run_summary_table.py`, declining one identity-only test. | none |

The children are independent (no child consumes another's output, every child declares `- Item-Dependencies: none`, and no Scope-Paths file is shared), so any order is valid; the table order follows `73zom-mat56` group rank. Orders 01 and 03 are unused: no plan on disk carries them.

## Completion criteria (the whole Set is done only when)

- Every one of the 22 run-analytics keys of groups 16, 19, 21, 34, 39 and 50 is reached by a core-marked test and killed by an early-return mutation. Owner: 15bej-faj33
- Every one of the 41 Set-execution and host-adapter keys of groups 17, 20, 24, 28, 29, 31, 33, 35, 41 and 43 is reached by a core-marked test and killed by an early-return mutation. Owner: 91xuj-yew70
- Every one of the 8 checker keys of groups 18, 51, 53 and 58 is reached by a core-marked test and killed by an early-return mutation. Owner: 38yam-saf80
- Every one of the 25 benchmark keys of groups 22, 25, 27 and 47 is reached by a core-marked test and killed by an early-return mutation. Owner: 62peg-tib19
- Every one of the 7 migration and storage keys of groups 23 and 26 is reached by a core-marked test and killed by an early-return mutation. Owner: 59bug-ged30
- Every one of the 19 output-surface keys of groups 30, 32, 36, 38, 42, 48, 54 and 56 is reached by a core-marked test and killed by an early-return mutation. Owner: 17rex-jot43
- Every one of the 13 keys of groups 37, 44, 45, 46, 49, 52, 55, 57, 59 and 60 is reached by a core-marked test and killed by an early-return mutation. Owner: 95pen-haf74
- 33 of the 34 missing run-summary test names of group 40 pass in `tests/test_run_summary_table.py` under the core tier, with the 34th declined in that plan's deferred section. Owner: 37kuc-xez96
- Each per-item child meets its OWN Goal and validation for its own backlog item (not the `22xem-raq70` key criteria above; for example `16daf-zuz31` deliberately adds no core-marked tests). Owner: 16daf-zuz31, 46pip-yub60, 13coh-kam58, 28yaj-wum41, 87nis-dac67, 70siw-vib15, 91yah-qer89, 21huc-pug58, 80cof-yug17, 99dan-but91, 42zat-xeb56, 78ger-kam43, 50zax-rak23, each for itself.

## Cross-IPD validation

- No two children change the same file: each of the 21 children's `- Scope-Paths:` is disjoint from every other child's, and each child's V-items demand diff evidence for its own declared paths. Owner: 15bej-faj33 (its V-06 final `git diff agent_workflows/` and diff evidence), and likewise 91xuj-yew70 V-05, 38yam-saf80 V-06, 62peg-tib19 V-02, 59bug-ged30 V-03, 17rex-jot43 V-05, 95pen-haf74 V-06 and 37kuc-xez96 V-01 for their own paths; each per-item child likewise for its own paths.
- The bare core tier still passes with each child's additions: each `22xem-raq70` child's final V-item pastes the bare `python3 -m pytest` summary line after its own restore (per-item children carry their own equivalent). Owner: 15bej-faj33 V-06, 91xuj-yew70 V-05, 38yam-saf80 V-06, 62peg-tib19 V-02, 59bug-ged30 V-03, 17rex-jot43 V-05, 95pen-haf74 V-06, 37kuc-xez96 V-02.
- The union of the children's key lists is exactly the 135 keys of `22xem-raq70` (22 + 41 + 8 + 25 + 7 + 19 + 13 = 135) plus group 40's 34 names; this was checked at authoring against `73zom-mat56` `## Rollup mutation results` and is restated in each child's `- Scope:`. Owner: each child for its own list, as above.

## Deferred / out of scope (with reason)

- Core-tier wall time is load-dependent and has been measured both over its 30s budget (36 to 45s, `CORE TIER BUDGET EXCEEDED`, at HEAD `f84c3af26`) and under it (`753 passed in 22.97s` at HEAD `5c427b50c`, during this plan's review). This Set does not fix that; the children keep their own core additions small (about 10s of summed CPU across all eight, mostly per-test markers on expensive files).
  - Carrier: 73jaw-yot35

## Scope check

- Over-scope: none. This plan touches only itself.
- Under-scope: none. Every group 16 through 60 of `22xem-raq70` is owned by exactly one child, and every other `trimgap` plan on disk is a row of the table above.

## Required tests / validation

This plan runs no tests. Each child runs its own reach, mutation, bare-suite and sanitizer checks (each per-item child under its own plan): run-analytics keys 15bej-faj33; Set-execution and host-adapter keys 91xuj-yew70; checker keys 38yam-saf80; benchmark keys 62peg-tib19; migration and storage keys 59bug-ged30; output-surface keys 17rex-jot43; rename, selector, readiness, gate-answer and run-state keys 95pen-haf74; run-summary tests 37kuc-xez96.

## Open questions

### OQ-01: Why eight children rather than one per module (44) or one for everything?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: most modules carry one to three keys reached by the same deleted test file as a neighbor module (for example `worktree_lease`, `set_lifecycle` and `set_state` are all reached only by `tests/test_ipd_set_executor.py`), so splitting by module would put one file in several plans. Grouping by the deleted test files that reach the keys gives eight children, each one focused pass, with disjoint Scope-Paths.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 15bej-faj33` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 91xuj-yew70` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 38yam-saf80` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 62peg-tib19` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 59bug-ged30` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 17rex-jot43` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 95pen-haf74` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 37kuc-xez96` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 16daf-zuz31` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 46pip-yub60` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 13coh-kam58` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 28yaj-wum41` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 87nis-dac67` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-14 validates E-14
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 70siw-vib15` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-15 validates E-15
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 91yah-qer89` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-16 validates E-16
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 21huc-pug58` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-17 validates E-17
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 80cof-yug17` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-18 validates E-18
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 99dan-but91` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-19 validates E-19
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 42zat-xeb56` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-20 validates E-20
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 78ger-kam43` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-21 validates E-21
  - Required evidence: pasted `ls .aw/records/plans/executed/ -R | grep 50zax-rak23` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: the 21 E-items are one uniform orchestration act (confirm a child reached executed), one per child the runner already counts in this Set; each is a single ls/grep check, so the count reflects Set breadth, not conceptual density, and splitting the orchestrator would contradict the one-orchestrator-per-Set rule.

Execute only after explicit human approval (`Status: approved`). This orchestrator performs no work of its own: under `aw oc run` / `aw agy run` it is retired once every child is `executed`. By hand, execute all 21 children (each under its own gate, any order), then confirm each row above, pasting the ACTUAL command output each `V-*` demands. Open questions: OQ-01 is resolved; none block. Scope fence: `- Scope-Paths:` (this plan file only). Commit through `aw commit 47zow-pec12 -- <paths>`; never `git add -A`, never push. Under a runner the runner retires this plan; by hand, `aw ipd finalize 47zow-pec12` once every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms.

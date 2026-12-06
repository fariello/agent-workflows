---
id: 66kox-qer88
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/66kox-qer88.jsonl; use `aw show 66kox-qer88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Carry the uncited trim-audit carrier-needed outcomes to resolution

## Concern

Backlog `84gaf-xuf35` is the rollup carrier for 770 carrier-needed outcomes of the uncited trim-deleted test audit (findings `66sat-soq82`, Set `uncitedaudit`): 1 `unprovable` property (`PROP-02`), 764 `triaged-not-mutated` items (747 production keys and 17 `pass-shared` test files), 1 `replay-env-limited` file and 4 `recreated` files with missing test names. None of them has a guard verdict yet: the keys were never probed because the earlier budget went to two full-selection survivor runs (`66sat-soq82` `## Mutation totals`), and two of the outcomes turn out to be fixable directly (the `PROP-02` module and the env-limited module both pass at HEAD with at most a one-line fixture fix and superseded-contract assertions in three tests). This Set restores what can be restored, measures and probes the rest at one HEAD, and files every remaining gap.

## Scope

Orchestration only: sequence the six children below and confirm each reaches `executed`. No code, test or record of its own.

## Goal

Every one of the 770 outcomes rolled into `84gaf-xuf35` ends either closed by evidence (a restored passing test, a measured `guarded` verdict, a recorded deliberate removal) or carried by a specific live backlog item.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 37goy-yez86 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 37goy-yez86` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 16siv-gan62 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 16siv-gan62` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 31peb-zix81 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: `aw find plans 31peb-zix81` shows it under `executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 38tet-bim59 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 38tet-bim59` shows it under `executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 90hiw-yim46 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 90hiw-yim46` shows it under `executed/`.
  - Execution state: pending

- [ ] E-06 CONFIRM 48wup-sij97 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: `aw find plans 48wup-sij97` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `37goy-yez86` | `20261016-trimcarry-01-37goy-yez86-restore-the-deleted-benchmark-runners-and-reports-tests-and.ipd.md` | Restore `tests/test_benchmark_runners_reports.py` unchanged and settle `PROP-02` with a narrowed mutation probe. | none |
| 02 | `16siv-gan62` | `20261016-trimcarry-02-16siv-gan62-restore-the-env-limited-run-evidence-completion-tests-with-a.ipd.md` | Restore `tests/test_run_evidence_completion.py` with an id6 spec lookup and cited contract updates in three tests. | none |
| 03 | `31peb-zix81` | `20261016-trimcarry-03-31peb-zix81-re-measure-surviving-reach-for-every-rollup-key-and-pass-sha.ipd.md` | Create the Set findings doc; full-suite coverage baseline at HEAD; reach class for all 747 keys; re-diff the 17 pass-shared and 4 recreated files. | `executed:37goy-yez86`, `executed:16siv-gan62` |
| 04 | `38tet-bim59` | `20261016-trimcarry-04-38tet-bim59-classify-each-test-name-the-recreated-files-did-not-restore.ipd.md` | Classify each of the 136 missing recreated test names (removed, moved, pin, intended-change, regression, gap, covered). | `executed:31peb-zix81` |
| 05 | `90hiw-yim46` | `20261016-trimcarry-05-90hiw-yim46-mutation-probe-the-reached-rollup-properties-on-a-bounded-bu.ipd.md` | Final verdict for every key: non-probe classes from reach, then budgeted survivor plus control probes. | `executed:31peb-zix81` |
| 06 | `48wup-sij97` | `20261016-trimcarry-06-48wup-sij97-file-grouped-backlog-items-for-every-rollup-gap-and-reconcil.ipd.md` | Group, dedupe and file every remaining gap; whole-Set reconciliation of the 770 outcomes. | `executed:37goy-yez86`, `executed:16siv-gan62`, `executed:31peb-zix81`, `executed:38tet-bim59`, `executed:90hiw-yim46` |

Orders 01 and 02 are independent. Orders 04 and 05 both append to the same findings doc; the runner isolates each item in its own worktree and merges through the revalidate gate, so that is not a hazard.

## Completion criteria (the whole Set is done only when)

1. `PROP-02` (`compute_aggregate_metrics`) has a measured mutation verdict against a committed surviving test, replacing `unprovable`. Owner: 37goy-yez86 (E-03).
2. `tests/test_run_evidence_completion.py` is restored and passing, closing the `replay-env-limited` outcome. Owner: 16siv-gan62 (E-02, E-03).
3. Every one of the 747 keys has a reach class at one HEAD, and every one of the 17 pass-shared files has a re-diff verdict. Owner: 31peb-zix81 (E-03, E-04).
4. Every missing name of the 4 recreated files has one evidence-backed class. Owner: 38tet-bim59 (E-02).
5. Every one of the 747 keys has a final verdict or `budget-exhausted`. Owner: 90hiw-yim46 (E-01, E-02).
6. Every remaining gap is carried by a filed or `owned-confirmed` backlog item, and the reconciliation totals 770. Owner: 48wup-sij97 (E-02, E-03).
7. The Set changed no production code and no test file other than the two restored modules. Owner: 48wup-sij97 (E-03 (c)).

## Cross-IPD validation

- Order 03's baseline is measured AFTER Orders 01 and 02 land, so their restored modules count as surviving reach. Owner: 31peb-zix81 (V-02).
- Order 05's key set equals Order 03's `keys.txt` (747). Owner: 90hiw-yim46 (V-01).
- Order 04 consumes Order 03's `## Recreated re-diff` for its `gap` versus `covered-by-shared-reach` rule. Owner: 38tet-bim59 (E-02).
- Order 06's reconciliation cites Order 01's `PROP-02` verdict and any suspected regression Order 02 recorded. Owner: 48wup-sij97 (E-01, E-03).

## Deferred / out of scope (with reason)

- Writing replacement tests or fixing regressions for the gaps Order 06 files: each filed item's own work.
  - Carrier: 38fow-qok99, 54zaw-zus97, 53taq-get59, 95fad-vis76, 92hib-ter51, 95nuf-mam83, 64rar-peq71, 92gah-gis41, 77was-kot18, 36qec-fuy70, 79zeg-fec93, 49hig-tiw24, 30wez-bux55, 29kaf-gik69, 50cew-por16, 22xem-raq70
- `PROP-01` (`_run_migrate_layout`): carried by backlog `85pep-waw42` and its pending plan `80kub-nev77`, not by `84gaf-xuf35`.
  - Carrier: 80kub-nev77
  - Carrier-Evidence: .aw/records/plans/executed/20261016-restcovfix-01-80kub-nev77-restore-behavioral-test-coverage-for-run-migrate-layout.ipd.md
- Changing `pyproject.toml` `testpaths` to include the restored modules: routine-gate composition is a maintainer decision.
  - Carrier-Declined: deliberate non-goal; restored modules run in `make test-all` and release-review.

## Scope check

- Over-scope: none. This plan contributes no code, test or record of its own.
- Under-scope: none; the four outcome classes of `84gaf-xuf35` map to Orders 01 (unprovable), 02 (replay-env-limited), 03 and 05 (triaged-not-mutated), and 04 (recreated), with Order 06 carrying the residue.

## Required tests / validation

This plan runs no tests. Orders 01 (`37goy-yez86`) and 02 (`16siv-gan62`) run the restored modules and the bare suite; Order 06 (`48wup-sij97`) performs the whole-Set reconciliation and footprint check.

## Open questions

### OQ-01: Why not one plan?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The work has three distinct deliverable kinds (two test restorations, a measurement record, a filing pass), long-running measurements that must happen in a fixed order on one HEAD, and two independent restorations that can land first. Separate children keep each pass reviewable and let the runner merge the restorations before the baseline is taken, which Order 03 depends on.

### OQ-02: The backlog body's details differ from the findings doc in two places; which governs?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The findings doc `66sat-soq82`, which the backlog item names as the source ("details in 66sat-soq82 ## Triaged not mutated"). The 17 `pass-shared` names in the backlog body include 12 that never existed in git history (`git log --all -- tests/test_cli_commands.py` is empty), and its fourth missing lane-manifest name does not exist at `19313eed^`. Orders 03 and 04 record both discrepancies; the item's requirement (carry these outcomes) is unchanged.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw find plans 37goy-yez86` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw find plans 16siv-gan62` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw find plans 31peb-zix81` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `aw find plans 38tet-bim59` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted `aw find plans 90hiw-yim46` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: pasted `aw find plans 48wup-sij97` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) of this plan and each child. EXECUTION CONTRACT: all open questions are resolved. This plan performs no work of its own; each child carries its own scope fence, test evidence and path-scoped `aw commit`. Scope fence: `- Scope-Paths:` declares only this plan; do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and JUSTIFY it in the two-way scope reconciliation at finalize. Paste ACTUAL output for every confirmation; never claim a child executed that `aw find plans` does not show under `executed/`. Never push. Under `aw oc run` / `aw agy run` the runner retires this orchestrator once every child is `executed`; by hand, finalize it through `aw ipd finalize` after every `V-*` is `pass`.

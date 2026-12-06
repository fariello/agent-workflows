---
id: 96taz-pav58
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/96taz-pav58.jsonl; use `aw show 96taz-pav58`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune, consolidate and speed up the test suite to a full retained run under 2 minutes without losing regression detection

## Concern

Prompt `63foz-gok27` (Set `testprune`). Measured 2026-10-16 (research `19nih-jax88`, `32rik-fom52`): the full suite is 8794 tests taking 565s on 6 workers, 1922 of them parametrize cases from 92 functions (one function has 900 cases), with dozens of structure-pin candidates and two `doctor` conformance tests alone taking 118s and 64s. The maintainer asked to prune tests that do not check FUNCTION, eliminate change-freezing and marginal tests, merge and speed up the rest, and keep regression detection intact; the prompt targets a full retained run under 2 minutes.

## Scope

Orchestrate five children in strict order: (01) measurement tooling and decision table; (02) delete structure/name/architecture pins; (03) consolidate duplicates, marginal and combinatorial tests; (04) speed up to under 120s; (05) prove nothing was lost (coverage parity, mutation spot-check, flakes, final numbers). Runs after `22bek-doq45` (Set `testtier`) so the `core` marker exists and is protected. Orchestration only.

## Goal

The full retained suite runs in under 2 minutes on 6 workers, every remaining test proves behavior, and union line and branch coverage of `agent_workflows/` does not drop (each lost line restored or justified), with a mutation spot-check showing deletions lost no detection.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

THIS IS AN ORCHESTRATOR AND ITS ITEMS ARE ORCHESTRATION ONLY. Each item confirms one child reached `executed` and reads that child's own evidence; none produces an artifact.

### Task group 1: sequence and verify the Set

- [ ] E-01 CONFIRM 21viz-yam91 REACHED executed
  - Depends on: none
  - Expected outcome: `21viz-yam91` is in `executed/`, and its own V-items record: Per-test line+branch coverage tooling (in-process and subprocess contexts) and the keep/consolidate/speed-up/delete decision table.
  - Execution state: pending
- [ ] E-02 CONFIRM 90puh-qax82 REACHED executed
  - Depends on: E-01
  - Expected outcome: `90puh-qax82` is in `executed/`, and its own V-items record: Delete tests that pin code structure, names or architecture; record each deletion.
  - Execution state: pending
- [ ] E-03 CONFIRM 73mux-bor41 REACHED executed
  - Depends on: E-02
  - Expected outcome: `73mux-bor41` is in `executed/`, and its own V-items record: Consolidate duplicate, marginal and combinatorial tests and shared fixtures without losing a line or branch.
  - Execution state: pending
- [ ] E-04 CONFIRM 66dom-few65 REACHED executed
  - Depends on: E-03
  - Expected outcome: `66dom-few65` is in `executed/`, and its own V-items record: Speed up slow tests and fixtures; full retained suite under 120s.
  - Execution state: pending
- [ ] E-05 CONFIRM 85jeb-hey25 REACHED executed
  - Depends on: E-04
  - Expected outcome: `85jeb-hey25` is in `executed/`, and its own V-items record: Prove: coverage parity, mutation spot-check, flake check, final measurements, CHANGELOG.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `21viz-yam91` | `20261016-testprune-01-21viz-yam91-build-the-test-classification-and-per-test-coverage-tooling.ipd.md` | Per-test line+branch coverage tooling (in-process and subprocess contexts) and the keep/consolidate/speed-up/delete decision table | executed:22bek-doq45 |
| 02 | `90puh-qax82` | `20261016-testprune-02-90puh-qax82-delete-tests-that-pin-code-structure-names-or-architecture-r.ipd.md` | Delete tests that pin code structure, names or architecture; record each deletion | executed:21viz-yam91 |
| 03 | `73mux-bor41` | `20261016-testprune-03-73mux-bor41-consolidate-duplicate-marginal-and-combinatorial-tests-into.ipd.md` | Consolidate duplicate, marginal and combinatorial tests and shared fixtures without losing a line or branch | executed:90puh-qax82 |
| 04 | `66dom-few65` | `20261016-testprune-04-66dom-few65-speed-up-the-slowest-tests-and-shared-fixtures-so-the-retain.ipd.md` | Speed up slow tests and fixtures; full retained suite under 120s | executed:73mux-bor41 |
| 05 | `85jeb-hey25` | `20261016-testprune-05-85jeb-hey25-prove-the-pruned-suite-still-catches-regressions-with-covera.ipd.md` | Prove: coverage parity, mutation spot-check, flake check, final measurements, CHANGELOG | executed:66dom-few65 |

## Completion criteria (the whole Set is done only when)

- Full retained suite median wall under 120s on 6 workers (three warm runs), OR the miss recorded with the remaining over-2s tests and their justifications for a maintainer decision (`66dom-few65` OQ-02); assertions are never weakened and tests never deleted to hit the number. Owner: 66dom-few65 (measured), 85jeb-hey25 (final measurement)
- Union line and branch coverage of `agent_workflows/` does not drop below the baseline `21viz-yam91` records at its execution (post-`22bek-doq45` main, so core markers and any tests `22bek-doq45` added are in the baseline); every lost line or branch restored or justified. Owner: 85jeb-hey25
- Mutation spot-check of at least 20 sampled deletions or consolidations plus every defect-citing one, all caught after any restorations (each restoration shown fail-then-pass). Owner: 85jeb-hey25
- No retained test pins code structure, names or architecture except a recorded KEEP with its reason. Owner: 90puh-qax82
- Every deletion recorded with node id, category and reason in the decision-table research. Owner: 21viz-yam91 (creates the table), 90puh-qax82 and 73mux-bor41 (append their rows), 85jeb-hey25 (finalizes counts)
- No flake: three randomized full runs and one serial run pass, or each flake dispositioned. Owner: 85jeb-hey25
- CHANGELOG line and the Set's final report research record. Owner: 85jeb-hey25

## Cross-IPD validation

- The core tier from `22bek-doq45` keeps every module covered after pruning: checked by `85jeb-hey25`. Owner: 85jeb-hey25

## Deferred / out of scope (with reason)

- Changing which tests are `core`: owned by plan `22bek-doq45`.
  - Carrier: 22bek-doq45
  - Carrier-Evidence: .aw/records/plans/executed/20261016-testtier-01-22bek-doq45-split-the-suite-into-a-marker-selected-core-tier-under-30s-a.ipd.md

## Scope check

- Over-scope: none.
- Under-scope: none; every whole-Set criterion names an owning child.

## Required tests / validation

This plan runs no tests; the whole-Set measurement is performed by `85jeb-hey25`.

## Open questions

### OQ-01: Can the baseline per-test numbers drive deletions?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved 2026-10-16: no. Research `32rik-fom52` records that its per-test contexts were a measurement artifact (missed contexts under Python 3.14 and in subprocesses); child `21viz-yam91` re-measures with a per-test-id context plugin and its table supersedes them.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `21viz-yam91`'s path in `executed/` and its V-items' pasted results quoted.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: `90puh-qax82`'s path in `executed/` and its V-items' pasted results quoted.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: `73mux-bor41`'s path in `executed/` and its V-items' pasted results quoted.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: `66dom-few65`'s path in `executed/` and its V-items' pasted results quoted.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: `85jeb-hey25`'s path in `executed/` and its V-items' pasted results quoted.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Orchestration only: run with `aw oc run testprune` after `22bek-doq45` executes and after review and approval of every child; each child runs in its own isolated worktree, and child `21viz-yam91`'s `executed:22bek-doq45` dependency makes the runner hold the Set (`dependency-blocked`) until then. This plan carries no work of its own: every completion criterion above names an owning child. Under the runner, the orchestrator is retired to `executed` automatically once every child is `executed`; executed by hand, perform E-01..E-05 in order (each confirms one child), paste each child's quoted evidence into its V-item (never claim a result you did not read), then run `aw ipd lint --phase pre-transition` and `aw ipd finalize 96taz-pav58`, never a hand `git mv`. Commit only via `aw commit 96taz-pav58 -- <this plan>`. Never push or tag.

---
id: 46zoq-jix14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46zoq-jix14.jsonl; use `aw show 46zoq-jix14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build Stage 1 of the runner-driven tiered plan review and run its pilot (spec 34var-nim29)

## Concern

Spec `34var-nim29` (approved 2026-10-24, `Blocks-Release: next`) replaces the single-turn `/plan-review` with a runner-driven sequence of review checks whose number scales with the plan's review tier. Review is about half of all recorded agent cost (spec Section 1). MD-20 stages the build: Stage 1 builds only what a pilot needs (spec Section 15 Orders 01, 02, 04, a minimal 05) and runs the pilot (Order 09); Stage 2 (Orders 03, 06, 07, 08, the rest of 05) is authored only if the pilot records BUILD THE REST. None of Stage 1 exists.

## Scope

Orchestration only: sequence the five Stage 1 children below and confirm each reaches `executed`. No code, test, or record of its own. Stage 2 plans are not part of this Set's table; Order 09 files the backlog item that carries them.

## Goal

Build Stage 1 of spec `34var-nim29` as five independently executable children and run the pilot whose result decides whether Stage 2 is built.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 17wuj-buc76 REACHED executed
  - Depends on: E-02
  - Expected outcome: `aw find plans 17wuj-buc76` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 34xuv-kep69 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 34xuv-kep69` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 87poz-yew40 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: `aw find plans 87poz-yew40` shows it under `executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 89mir-deq42 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 89mir-deq42` shows it under `executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 53kuj-pem47 REACHED executed
  - Depends on: E-04
  - Expected outcome: `aw find plans 53kuj-pem47` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `17wuj-buc76` | `20261024-revsteps-01-17wuj-buc76-split-plan-review-into-step-files-with-a-section-map-round-l.ipd.md` | Step files for every check, `/plan-review` as a checklist, old-to-new section map, round layout in the reviews README, five-level recommendation strength in `/askme` (spec 4.2, 4.3, 7.1, 17.3, 17.4). | `executed:34xuv-kep69` |
| 02 | `34xuv-kep69` | `20261024-revsteps-02-34xuv-kep69-add-the-review-depth-field-pre-pass-tier-facts-and-run-state.ipd.md` | `- Review-Depth:` field, pre-pass tier facts, `AW-TIER:` and tier-answer parsers, run-state recorder, `review_tier` analytics field (spec 4.1 item 4, 5.2, 7.2). | none |
| 04 | `87poz-yew40` | `20261024-revsteps-04-87poz-yew40-drive-a-plan-review-as-a-tiered-sequence-of-prompts-in-one-s.ipd.md` | Opt-in `--review-mode steps` on both hosts: pre-pass, per-tier prompt lists and `review_variant`, postconditions and re-ask, structural preservation, verdict-output guard, outcomes, sessions, per-step recording, resume, children-before-orchestrator review ordering, `76hik-sih74` amendments (spec 4 to 7, 9, 17.1). | `executed:17wuj-buc76`, `executed:34xuv-kep69` |
| 05 | `89mir-deq42` | `20261024-revsteps-05-89mir-deq42-add-the-aw-review-re-review-marker-runner-triggers-and-the-b.ipd.md` | Stage 1 part of Order 05: `AW-REVIEW` marker, runner triggers, the two-pass loop and its `no-go` limit rule (spec 8). | `executed:87poz-yew40` |
| 09 | `53kuj-pem47` | `20261024-revsteps-09-53kuj-pem47-run-the-review-pilot-against-the-current-plan-review-and-rec.ipd.md` | Attended pilot: 9 fixture plans, 84 reviews, 252 blind judge runs, the MD-20 gate decision, the `complex` default, and a Stage 2 backlog item when the gate says build (spec 13, AC-17). | `executed:87poz-yew40`, `executed:89mir-deq42` |

Order 02 has no prerequisite. Order 01 depends on 02, because its `s7-finalize.md` writes `- Review-Depth:`, a field Order 02 registers (without it a reviewed plan fails `aw ipd lint` with `IPD-M103`). Order 04 depends on both. Order 05 depends on 04. Order 09 depends on 04 and 05 and is `Attended: required`: a run at a terminal opens an interactive session for it when its turn comes, while an `--unattended` run holds it `not-run` for zero tokens (`runner_shared.hold_attended_plan`), so this orchestrator cannot retire in an unattended run until Order 09 has been run attended. Orders 03, 06, 07 and 08 and the Section 9.4 part of Order 05 are Stage 2 (spec MD-20) and are deliberately absent from this table.

## Completion criteria (the whole Set is done only when)

- Every review check of spec Section 4.2 exists as a step file, `/plan-review` runs them as a checklist, and the section map shows nothing was lost. Owner: `17wuj-buc76`.
- A plan may carry `- Review-Depth:`, and the tier, its answers, and the pre-pass facts can be computed and recorded in run state. Owner: `34xuv-kep69`.
- `aw oc run` and `aw agy run` can review a plan as the tier's prompt sequence in one session, with postconditions, the verdict guard, outcomes, per-step recording, and resume (AC-01, AC-02, AC-07 first half, AC-08, AC-14, AC-16). A steps-mode review ending `no-go` leaves the plan `reviewed` with `- Readiness: no-go` (AC-09 first half, `87poz-yew40` E-09/V-09 `completed-negative`); that a later `reviews` run does not re-dispatch it (AC-09 second half) is existing behaviour, `run_selection_policy.runner_action` refinement (ii) mapping IPD `reviewed` to `execute`, which steps mode does not change. Owner: `87poz-yew40`.
- A steps-mode review re-reviews its own material edits at most twice before the verdict (AC-03 to AC-06, AC-07 second half). Owner: `89mir-deq42`.
- The pilot has run and its report records the MD-20 gate decision and the `complex` default (AC-17). Owner: `53kuj-pem47`.

## Cross-IPD validation

- Step-file names used by the runner match the files Order 01 ships: `87poz-yew40` V-02 lists `.aw/system/workflows/plan-review/steps/` beside the rendered prompt.
- The tier recorder and parsers built by `34xuv-kep69` are the ones `87poz-yew40` calls: `87poz-yew40` E-15 asserts AC-08 through the real `review_tier` functions.
- The re-review loop of `89mir-deq42` plugs into the delegation point `87poz-yew40` E-06 defines, and the verdict guard covers every pass: `89mir-deq42` E-06 asserts AC-06 and AC-07 second half.
- The pilot uses the build all four code children produced, from one commit: `53kuj-pem47` E-04 creates every cell from the same commit.
- Each child's `V-*` items require the output of its own test modules and of the routine gate; post-merge revalidation is the runner's merge-and-revalidate gate on each child, not work of this plan.

## Deferred / out of scope (with reason)

- Stage 2 (spec Section 15 Orders 03, 06, 07, 08, and the Section 9.4 part of 05): authored only after `53kuj-pem47` records BUILD THE REST (spec MD-20); `53kuj-pem47` E-09 files the backlog item. The acceptance criteria those Orders own (AC-10 Section 9.4, AC-11 and AC-12 split, AC-13 resolver, AC-15 `/plan-review-long` retirement) are therefore not demonstrated by this Set, so spec `34var-nim29` cannot reach `implemented` from Stage 1 alone.
  - Carrier: 53kuj-pem47
- The sized experiment run (spec Section 13.3 stage 2): only on the maintainer's request after the pilot, in its own plan carrying OQ-10 as `Blocking: yes`. `53kuj-pem47` E-09 offers it to the maintainer through `/askme` when the gate result is OTHERWISE.
  - Carrier: 53kuj-pem47
- Spec `96kuv-bif43` (quick pipeline) Part 2 depends on this Set's Order 09 result; it is tracked under Set `quickpipe`, not here.
  - Carrier-Declined: not an obligation of this Set; a dependency note for the quickpipe Set, whose spec `96kuv-bif43` records the Part 2 dependency on Order 09 itself (its 2026-10-24 workflow-history note).

## Scope check

- Over-scope: none.
- Under-scope: none. Every Stage 1 Order of spec Section 15 has a child.

## Required tests / validation

This plan runs no tests. Each child runs its own suites; `53kuj-pem47` performs the whole-Set measurement (the pilot).

## Open questions

### OQ-01: Should Stage 2 children be pre-declared in this Set's table now?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: No. Spec MD-20 makes Stage 2 conditional on the pilot, and an orchestrator whose table declares an unauthored row is refused retirement by `runner_shared.find_unauthored_child_rows`. Stage 2 is carried by the backlog item `53kuj-pem47` E-09 files. Recommendation strength: strong.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 17wuj-buc76` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 34xuv-kep69` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 87poz-yew40` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 89mir-deq42` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 53kuj-pem47` output showing the plan under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) of this plan and of each child. EXECUTION CONTRACT: every open question of this plan is resolved. This plan performs no work of its own; each child carries its own scope fence, test evidence and path-scoped `aw commit`. Each `V-*` item MUST paste the actual `aw find plans <id6>` output; never claim a child executed without it. Under `aw oc run` / `aw agy run` the runner retires this plan once every child is `executed` on disk. When executing by hand, run the children in table order (Order 09 attended), then confirm each, run `aw ipd lint --phase pre-transition` and `aw ipd finalize` on this plan. Commit only through `aw commit 46zoq-jix14 -- <paths>`; never push.

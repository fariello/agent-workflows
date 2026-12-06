---
id: 36pan-qib80
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/36pan-qib80.jsonl; use `aw show 36pan-qib80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Adopt the technical artifact writing standard (spec 26suj-qic41)

## Concern

Spec `26suj-qic41` (from backlog `79rak-xog13`) requires one shipped writing standard for specs, backlog items, and plans, including rules for entity and flow diagrams; every authoring and review surface must apply it, and every live artifact must be proofread against it once. None of this exists.

## Scope

Orchestration only: sequence the nine children below and confirm each reaches `executed`. No file, test, or record of its own.

## Goal

Deliver spec `26suj-qic41` as nine independently executable children: ship the standard, wire it into every authoring and review surface, add the dash advisory, then sweep live specs, backlog items, and plans.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 66pih-max52 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 66pih-max52` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 70buk-jov71 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 70buk-jov71` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 12ruw-yiv58 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 12ruw-yiv58` shows it under `executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 15xad-qos36 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 15xad-qos36` shows it under `executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 26seb-xor44 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 26seb-xor44` shows it under `executed/`.
  - Execution state: pending

- [ ] E-06 CONFIRM 11baq-ziv89 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 11baq-ziv89` shows it under `executed/`.
  - Execution state: pending

- [ ] E-07 CONFIRM 98juc-mec69 REACHED executed
  - Depends on: E-01, E-02, E-03, E-06
  - Expected outcome: `aw find plans 98juc-mec69` shows it under `executed/`.
  - Execution state: pending

- [ ] E-08 CONFIRM 24kum-quv38 REACHED executed
  - Depends on: E-01, E-02, E-03, E-06
  - Expected outcome: `aw find plans 24kum-quv38` shows it under `executed/`.
  - Execution state: pending

- [ ] E-09 CONFIRM 77fus-woz20 REACHED executed
  - Depends on: E-01, E-02, E-03, E-06, E-07, E-08
  - Expected outcome: `aw find plans 77fus-woz20` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `66pih-max52` | `20261025-writestd-01-66pih-max52-ship-the-writing-standard-file-and-point-prompt-33kuq-hot28-at-it.ipd.md` | Ships `.aw/system/workflows/standards/technical-artifact-writing.md` (requirements 1 to 12 and the proofreading procedure); `33kuq-hot28` becomes a pointer (R-01 to R-04). | none |
| 02 | `70buk-jov71` | `20261025-writestd-02-70buk-jov71-add-the-writing-standard-paragraph-to-the-agents-md-managed.ipd.md` | Managed `AGENTS.md` paragraph; dash rule widened in the execution contract, P13, CONTRIBUTING, GEMINI, prose-style, intent-audit; DECISIONS entry (R-05). | `executed:66pih-max52` |
| 03 | `12ruw-yiv58` | `20261025-writestd-03-12ruw-yiv58-report-em-and-en-dashes-as-info-advisories-in-ipd-lint-specs.ipd.md` | Prose em/en dash `info` advisory: `IPD-C802`, `spec.prose-dash`, `backlog.prose-dash`; amends the IPD linting spec item 17 (R-07). | none |
| 04 | `15xad-qos36` | `20261025-writestd-04-15xad-qos36-point-the-spec-backlog-and-plan-generators-at-the-writing-st.ipd.md` | Pointer line in `aw ipd scaffold`, `aw specs new`, `aw backlog new` output and the `assess` IPD templates (R-06). | `executed:66pih-max52` |
| 05 | `26seb-xor44` | `20261025-writestd-05-26seb-xor44-point-the-runner-authoring-and-review-prompts-at-the-writing.ipd.md` | Requirement line in the runner's spec and backlog plan-production prompts (R-06). | `executed:66pih-max52` |
| 06 | `11baq-ziv89` | `20261025-writestd-06-11baq-ziv89-point-the-authoring-and-review-workflow-bodies-at-the-writin.ipd.md` | Workflow bodies: `spec`, `spec-review`, `plan-review` steps, `plan-review-long`, `ipd-lifecycle`, `spec-editor`; amends `34var-nim29` N5 (R-06). | `executed:66pih-max52, executed:17wuj-buc76` |
| 07 | `98juc-mec69` | `20261025-writestd-07-98juc-mec69-sweep-live-specs-against-the-writing-standard.ipd.md` | One-time sweep of live specs (R-08, R-11). | `executed:66pih-max52, executed:70buk-jov71, executed:12ruw-yiv58, executed:11baq-ziv89` |
| 08 | `24kum-quv38` | `20261025-writestd-08-24kum-quv38-sweep-live-backlog-items-against-the-writing-standard.ipd.md` | One-time sweep of live backlog items, parked included (R-08, R-11). | `executed:66pih-max52, executed:70buk-jov71, executed:12ruw-yiv58, executed:11baq-ziv89` |
| 09 | `77fus-woz20` | `20261025-writestd-09-77fus-woz20-sweep-pending-and-reusable-plans-against-the-writing-standar.ipd.md` | One-time sweep of pending and reusable plans, frozen region untouched for reviewed and approved plans, live-run plans skipped (R-08 to R-11). | `executed:66pih-max52, executed:70buk-jov71, executed:12ruw-yiv58, executed:11baq-ziv89, executed:98juc-mec69, executed:24kum-quv38` |

```mermaid
flowchart LR
    O1[01 standard] --> O2[02 AGENTS.md]
    O1 --> O4[04 generators]
    O1 --> O5[05 runner prompts]
    O1 --> O6[06 workflow bodies]
    X[revsteps 17wuj-buc76] --> O6
    O3[03 dash advisory]
    O2 --> O7[07 spec sweep]
    O3 --> O7
    O6 --> O7
    O2 --> O8[08 backlog sweep]
    O3 --> O8
    O6 --> O8
    O7 --> O9[09 plan sweep]
    O8 --> O9
```

Orders 01 and 03 have no prerequisite. Orders 02, 04, 05, and 06 need the standard from 01. Order 06 also needs `17wuj-buc76` (Set `revsteps`), which creates the `plan-review/steps/` files it edits. The sweeps (07, 08, 09) run after the wiring so the dash advisory can find defects and the amended specs are what gets proofread; 09 runs last so plans are checked against proofread specs.

## Completion criteria (the whole Set is done only when)

- The standard ships and installs, with requirements 1 to 12 and the proofreading procedure (`26suj-qic41` AC-01, AC-02). Owner: `66pih-max52`.
- Every agent's managed `AGENTS.md` names the standard and the widened dash rule (`26suj-qic41` AC-03). Owner: `70buk-jov71`.
- Prose dashes are reported as `info` advisories with unchanged exit status (`26suj-qic41` AC-05). Owner: `12ruw-yiv58`.
- New specs, backlog items, and plans name the standard (`26suj-qic41` AC-04). Owner: `15xad-qos36`.
- Runner plan-production prompts name the standard; review turns reach it through the workflow bodies, because `runner_shared.build_review_prompt` is deliberately prose-free on the command line. Owner: `26seb-xor44` (with `11baq-ziv89`).
- Authoring and review workflows apply the standard and requirement 12. Owner: `11baq-ziv89`.
- Live specs, backlog items, and plans are swept, with metadata, approvals, and review freshness unchanged (`26suj-qic41` AC-06 to AC-08). Owners: `98juc-mec69`, `24kum-quv38`, `77fus-woz20`.

## Cross-IPD validation

- The path every pointer names is the path Order 01 ships: the tests that `70buk-jov71` V-04, `15xad-qos36` V-04, and `11baq-ziv89` V-07 run (created by their E-04, E-04, and E-07) assert the named path; `70buk-jov71` and `11baq-ziv89` also assert it exists in an installed repository.
- The sweeps use the advisory Order 03 builds: `98juc-mec69` V-05 pastes the final `aw specs check --agent` advisory count and `24kum-quv38` V-02 pastes `aw backlog check`. Order 03 deliberately has no authoring-date cutover (`12ruw-yiv58` round 1, D-1), so pre-existing artifacts are reported.
- No sweep stales a review: `77fus-woz20` V-04 compares frozen-region digests.
- Post-merge revalidation is the runner's merge-and-revalidate gate on each child, not work of this plan.

## Deferred / out of scope (with reason)

- Other record types (research, prompts, walkthroughs, reviews): spec `26suj-qic41` N2.
  - Carrier-Declined: deliberate non-goal of the spec.

## Scope check

- Over-scope: none.
- Under-scope: none. Every requirement R-01 to R-11 of spec `26suj-qic41` has an owning child.

## Required tests / validation

This plan runs no tests. Each child runs its own; `77fus-woz20` performs the last whole-Set check (`aw check all` against its baseline).

## Open questions

None.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the actual `aw find plans 66pih-max52` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the actual `aw find plans 70buk-jov71` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the actual `aw find plans 12ruw-yiv58` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the actual `aw find plans 15xad-qos36` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the actual `aw find plans 26seb-xor44` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste the actual `aw find plans 11baq-ziv89` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste the actual `aw find plans 98juc-mec69` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste the actual `aw find plans 24kum-quv38` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste the actual `aw find plans 77fus-woz20` output showing the plan under `executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) of this plan and of each child, and only after spec `26suj-qic41` is approved (it is `to-review` at review time; the children implement its requirements, and the maintainer approves it with `aw specs set <path> --status approved --by-human`). Every open question in each child is resolved before that child runs; at review time `66pih-max52` carries blocking OQ-01 (where the tracked copy of the maintainer's draft lives), which gates Orders 02 and 04 to 09 through their `executed:66pih-max52` edges. This plan performs no work of its own; each child carries its own scope fence, test evidence, and path-scoped `aw commit`. Scope fence: `- Scope-Paths:` is a declaration, not a stop condition. Each `V-*` item MUST paste the ACTUAL `aw find plans <id6>` output; never claim a child executed without it. Lifecycle: under `aw oc run` / `aw agy run` the runner retires this plan once every child is `executed` on disk, spending no agent turn. Only when executing by hand do you run the children in dependency order, then `aw ipd lint --phase pre-transition` and `aw ipd finalize 36pan-qib80` on this plan; never a hand `git mv` to `executed/`. Commit only through `aw commit 36pan-qib80 -- <paths>`, never `git add -A`, never push.

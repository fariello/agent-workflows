---
id: 40nob-xor54
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40nob-xor54.jsonl; use `aw show 40nob-xor54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Decide and build the spec requirement-ID convention that SPEC-PLAN-TRACE needs

## Concern

Approved spec `76hik-sih74` 4.8 declares `SPEC-PLAN-TRACE` with a fixed pass criterion, message template and `RETRY, then FAIL ITEM` Action. Its three siblings in that row shipped; TRACE alone has zero enforcement, because a spec requirement carries no machine-readable id by any agreed convention. Spec `52zoy-zeg35` 4.4 deferred it to backlog `17jug-kox43` and, until it exists, binds the repository to the negative claim that "a produced plan MUST NOT be described as trace-verified". The work splits cleanly at a decision the maintainer owns: the convention must be an approved spec BEFORE a parser reads it, because the convention IS the parser's input grammar, and in-tree research `11juz-gor77` recommended against a parser on grounds that must be reconciled rather than ignored.

## Scope

Coordinate two children: Order 01 authors the convention, retrofit policy and TRACE contract as a spec and hands it to human review; Order 02 builds the parser, the `spec_plan_trace` verifier, its production wiring and its tests, gated on that spec being approved. This orchestrator performs no product change of its own and writes no spec, no parser and no test.

## Goal

Ship both halves backlog `17jug-kox43` asks for (the item closes through the runner's normal backlog close when the last carrier executes, never by hand from this plan), in the only order that works: the
requirement-ID convention as an APPROVED spec first, then the parser and the `SPEC-PLAN-TRACE` check
built against it. The Set's success condition is that TRACE enforces, that `52zoy-zeg35` 4.4's deferral is
discharged, and that the check is described honestly as proving citation rather than implementation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: run the Set in order

- [ ] E-01 CONFIRM 42qoz-sic39 REACHED executed
  - Depends on: none
  - Expected outcome: `42qoz-sic39` (specify the requirement-ID convention, the retrofit/grandfathering policy and the TRACE contract) is in `.aw/records/plans/executed/` with status `executed`, every `V-*` carrying concrete evidence. Its deliverable is ONE new spec that it HANDED OFF at `- Status: to-review` (recorded by a `to-review (aw specs)` line in the spec's own history), carrying no approval or readiness attestation written by an agent. The spec may since have advanced through `/spec-review` (to `reviewed`) or human approval; that later movement is not Order 01's and does not falsify this outcome.
  - Execution state: pending

- [ ] E-02 CONFIRM 49cod-cab33 REACHED executed
  - Depends on: E-01
  - Expected outcome: `49cod-cab33` (build the requirement-ID parser, `production_checks.spec_plan_trace`, its production wiring, the cutover registration and its tests) is in `.aw/records/plans/executed/` with status `executed`, every `V-*` carrying concrete evidence. It declares `- Item-Dependencies: executed:42qoz-sic39` and cannot legitimately start before E-01, because the five decisions that determine its code exist only in Order 01's spec.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | 42qoz-sic39 | `.aw/records/plans/executed/20260930-reqids-01-42qoz-sic39-specify-the-spec-requirement-id-addressing-convention-and-th.ipd.md` | Re-measures the spec corpus and the TRACE code path at execution HEAD, then creates ONE spec (via `aw specs new`) defining the requirement-ID namespace and the distinct acceptance namespace, the declaration-site rule, the retrofit/grandfathering policy on the existing stamped cutover mechanism, and the `SPEC-PLAN-TRACE` contract (scope, severity, grandfathered-spec pass, and the citation-not-implementation limit). Records its three design questions in the spec's own open-questions section for human ratification, then moves the spec to `to-review` with the setter. Writes NO code and edits no existing spec. | none |
| 02 | 49cod-cab33 | `.aw/records/plans/pending/20260930-reqids-02-49cod-cab33-build-the-requirement-id-parser-and-wire-spec-plan-trace-int.ipd.md` | Reads the five ratified decisions off the APPROVED spec, re-measures four landing sites, then implements the pure spec-side id parser, `production_checks.spec_plan_trace` as a fourth sibling verifier rendering `76hik-sih74` 4.8's template, the cutover feature-key registration, one `findings.extend` call at the production site, and two test surfaces (pure parser units over five real corpus shapes; four end-to-end production tests plus the orchestrator case). Edits no `.spec.md`. | `executed:42qoz-sic39` |

## Completion criteria (the whole Set is done only when)

- [Owner: 42qoz-sic39 and 49cod-cab33] Both children are in `.aw/records/plans/executed/` with `- Status: executed` and every `V-*` carrying concrete pasted evidence.
- [Owner: 42qoz-sic39 (its E-09 writes the edge)] Order 02's `- Item-Dependencies:` carried `state:spec:approved:<spec-id6>` beside `executed:42qoz-sic39` before it executed, written by `aw ipd dependencies set` during Order 01's E-09, so the Set's human approval gate was enforced by the runner rather than only by Order 02's own first item (added at review 2026-10-01).
- [Owner: 42qoz-sic39 (creates the spec); the human approval is the maintainer's, enforced by the edge] ONE new spec exists defining the requirement-ID namespace, the distinct acceptance-criterion namespace, the declaration-site rule, the retrofit/grandfathering policy on the stamped cutover mechanism, and the `SPEC-PLAN-TRACE` contract; and it has reached `approved` by human attestation (`aw spec set approved <id6> --by-human`), which no agent may perform.
- [Owner: 49cod-cab33] `grep -rn 'SPEC-PLAN-TRACE' agent_workflows/` finds real enforcement, inverting the empty result executed plan `85niz-xez46` recorded for the same command.
- [Owner: 49cod-cab33] `production_checks.spec_plan_trace` exists as a fourth sibling verifier, is called at the spec-production site beside the three shipped ones, and renders `76hik-sih74` 4.8's message template.
- [Owner: 49cod-cab33 (E-06)] The cutover feature key is registered in `config.KNOWN_FEATURE_CUTOVERS` so grandfathering resolves to a stamped per-repository boundary rather than falling through to `None`.
- [Owner: 49cod-cab33 (E-08)] TRACE PASSES rather than fails for a grandfathered producing spec, a spec declaring no ids, and the acceptance half of a spec with no acceptance section; and a produced Set containing an Order-0 orchestrator does not fail merely because child-tracking rows cite no requirement.
- [Owner: 42qoz-sic39 and 49cod-cab33, each at its own boundary; 49cod-cab33 V-08 is the last] The bare suite (`python3 -m pytest`) shows an EMPTY after-minus-before failing node-ID set.
- [Owner: 49cod-cab33 (E-05)] The check is described in code as proving CITATION, not implementation, so `52zoy-zeg35` 4.4's "MUST NOT be described as trace-verified" is replaced by an honest claim rather than an overclaim.

## Cross-IPD validation

[Owners: the FIRST and SECOND properties are enforced by the runner through `49cod-cab33`'s `state:spec:approved:72wad-nit19` edge and checked by `49cod-cab33` V-01; the THIRD by each child's `- Scope-Paths:` and the finalize scope gate, with the co-editor re-derivation done by `49cod-cab33` at execution; the FOURTH by `49cod-cab33`, which builds the parser and must record the survey reconciliation in its own evidence. This plan performs none of them.] The two children are validated independently, and the only cross-cutting properties are these. FIRST,
ORDER MATTERS AND IS ASYMMETRIC: Order 02's entire content is fixed by five decisions that exist only in
Order 01's APPROVED spec, so running them out of order does not merely reorder work, it would have Order
02 invent the convention in code. The runner sorts by dependency depth first and re-checks the edge at
dispatch, and Order 02's own first item refuses if the spec is not `approved`. SECOND, THE APPROVAL GATE
IS MACHINE-EXPRESSIBLE AND MUST BE EXPRESSED, which CORRECTS this plan's own earlier claim that it is
not. The authored text said the grammar offers edges "over plans" so `executed:42qoz-sic39` "CANNOT express
'and a human approved it'". That is FALSE, measured: spec `76hik-sih74` Section 2.7's grammar admits
`state-edge = "state:" target-type ":" status ":" id6` with `target-type = "ipd" | "spec" | "backlog"`,
`runner_shared.parse_dependency_token("state:spec:approved:<id6>")` parses to
`ItemDependency(kind='state', target_type='spec', status='approved', ...)`, and
`runner_shared.edge_satisfied`'s `state:` branch refuses with
"spec <id6> is <actual>, needs exactly 'approved'" until the spec really carries that status. So the
runner CAN hold Order 02 until a human approves the spec, and it should: a gate the machine can check
must not be left to an executing agent's self-discipline. Order 02 must therefore ADD
`state:spec:approved:<spec-id6>` to its `- Item-Dependencies:` once the id6 exists, which is why Order
01's E-09 now owns writing it through the setter (the id6 is minted at Order 01 execution time, so it
cannot be authored in advance). Order 02's E-01 refusal and its V-01 (which quotes the spec's `--by-human` approval line from the spec's own history) REMAIN as the second layer,
because the edge proves the status field says `approved` while only the spec's own history proves a human
attested it with `--by-human`. THIRD,
NEITHER CHILD MAY EDIT AN EXISTING `.spec.md`: Order 01 creates one and Order 02 declares none, so the
Set cannot silently amend `76hik-sih74` while other pending plans queue edits to it. THE PROPERTY IS THE BAR,
NOT THE COUNT: re-derive the co-editor population at execution with
`rg -l '^- Scope-Paths:.*76hik-sih74' .aw/records/plans/pending/` rather than trusting a number, because this
is a LIVE artifact population that drifts daily. The authored list of five (`10tej-faj89`, `81bad-wuy34`, `47giw-gos49`,
`96ruh-tor56`, `87gek-bag43`, "measured at HEAD `764442f7`") was partly wrong and is now stale, which is itself the
reason for the re-derivation rule: re-measured at review HEAD `b66eb5f9`, `10tej-faj89` has since EXECUTED (it
is `37net-guh71`/`10tej-faj89` in `executed/`), while `47giw-gos49` and `96ruh-tor56` declare no `76hik-sih74` path at all and
never did, including at the cited HEAD; 13 pending plans now declare one. The claim that matters is
unchanged and is what an executor must hold: THIS Set declares no `.spec.md` edit at all, so it cannot
collide with any of them whatever their number. FOURTH, THE SURVEY RECONCILIATION
MUST SURVIVE BOTH CHILDREN: in-tree research `11juz-gor77` recommends "Do NOT build: a requirement parser",
and this Set builds one on the basis that the survey's decisive objection was a MISSING PLAN-TO-SPEC EDGE
which does not reach a check running inside the production dispatcher (which has already computed the
produced plan list), plus the maintainer's 2026-09-26 ruling that postdates the survey. Both children
re-measure that before writing anything, and if Order 01 concludes TRACE is still unbuildable, Order 02
must not proceed as though it had concluded otherwise.

## Deferred / out of scope (with reason)

- EVERY PRODUCT CHANGE. This orchestrator writes no spec, no parser, no check, no wiring and no test.
  - Carrier-Declined: STRUCTURALLY REQUIRED, not deferred work. Each deliverable is owned by a child named in the table above (Order 01 the spec, Order 02 the code), and the repository requires an orchestrator to carry orchestration only: the runner retires it once every child is `executed`, SKIPPING the pre-transition E/V checkpoint, so any work parked here would be marked complete having never been performed. The child table is the durable record.
- RETROFITTING EXISTING SPECS' REQUIREMENT IDS, A CORPUS-WIDE `aw check` RULE, A REQUIREMENTS-OUTSTANDING `aw attention` VIEW, A PARTIAL SPEC STATUS, AND `implemented` COMPUTED FROM COVERAGE.
  - Carrier-Declined: REJECTED OPTIONS (`11juz-gor77` Options B and C), costed in that survey and not disturbed by this Set; each child restates the specific exclusion it is nearest to, with its reason. A costed and rejected option is not an outstanding obligation, and `11juz-gor77` is the durable record if the maintainer revisits it.
- THE OTHER NINE UNBUILT `SPEC-*` CODES.
  - Carrier-Declined: OWNED BY AN APPROVED CONTRACT ELSEWHERE. `52zoy-zeg35` 4.4 lists them as NOT IN SCOPE and leaves them with approved spec `76hik-sih74` 4.8, which is revisited whenever that spec is. They were never in backlog `17jug-kox43`'s scope.
- CLOSING BACKLOG `17jug-kox43` AS `done`.
  - Carrier-Declined: A PROHIBITION on closing it BY HAND, not an obligation of this plan. Two different actors own the two transitions: the graduating run sets the item `graduated` once every plan it wrote is `to-review` or later and passes coverage, and the runner's `process_backlog_close` (via `runner_shared.evaluate_backlog_close`) closes it `done` only when EVERY `From-Backlog: 17jug-kox43` carrier (this plan, `42qoz-sic39`, `49cod-cab33`) is `executed`. Closing `done` earlier would claim code Order 02 has not yet written. The item remains the durable record until then.

## Scope check

- Over-scope: none. `- Scope-Paths:` names only this plan file, which is the correct declaration for a plan whose whole function is coordination.
- Under-scope: this plan changes nothing by itself, and the Set cannot complete without a human act between its two children: Order 02's whole content is fixed by five decisions only an APPROVED spec settles, and an agent may not approve a spec. A reader asking "what can I run unattended?" should know that Order 01 is runnable once approved, while Order 02 additionally waits on the maintainer approving Order 01's spec.
  CORRECTED 2026-10-01 AT REVIEW: the authored clause "which no runner can perform or detect for them" is wrong in its second half and the error mattered, because it argued away a guard the repository already ships. A runner cannot PERFORM the approval, which is right and is the whole point of `--by-human`. It CAN DETECT it: `state:spec:approved:<id6>` is a legal edge and `runner_shared.edge_satisfied` refuses the dependent until the spec holds exactly that status. Order 01's E-09 now writes that edge onto Order 02, so Order 02 is held by the RUNNER and not merely by its own first item's self-discipline. See "Cross-IPD validation" SECOND for the measurement.
  STATE AT 2026-10-07 REVIEW (context, re-derive rather than quote): `42qoz-sic39` is `executed`; its spec `72wad-nit19` sits in `specs/reviewed/` after `/spec-review` with two BLOCKING open questions (OQ-04 mandatory forms, OQ-05 plan-side id attribution) that the maintainer must answer before approving; `49cod-cab33` already carries `executed:42qoz-sic39, state:spec:approved:72wad-nit19`. So the Set's only remaining human act is answering those questions and approving `72wad-nit19` with `--by-human`.

## Required tests / validation

THIS PLAN RUNS NO TESTS AND SHIPS NO CODE; its validation is that both children reached `executed` with
their own evidence, which is what the two `V-*` items below inspect. Each child owns the real test
surface: Order 01's validation is documentary and structural (`aw check` clean on the new spec, plus one
bare suite run as a records-only regression guard), and Order 02's is behavioral (pure parser units over
five real corpus shapes, four end-to-end production tests plus the orchestrator case, and an empty
after-minus-before failing node-ID set against the bare suite).

## Spec / documentation sync

NO SPEC OR DOCUMENT IS EDITED BY THIS PLAN. The Set's spec work is entirely Order 01's, which CREATES one
new spec and edits no existing one, and Order 02 declares no `.spec.md` at all. Two relationships are
therefore discharged by the children and recorded here only so the Set reads coherently: `52zoy-zeg35` 4.4's
deferral of `SPEC-PLAN-TRACE` is ADDRESSED by Order 01's spec but not DISCHARGED until Order 02 executes,
and `76hik-sih74` 4.8's TRACE row is ADOPTED verbatim by Order 02 unless Order 01's spec decided to amend it,
in which case that amendment belongs to the plan the spec names rather than to this Set.

## Open questions

### OQ-01: none

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: this orchestrator has no open design question of its own. The Set's three real questions (the mandatory-requirement marker, adopt-or-amend `76hik-sih74` 4.8, and whether dotted section/paragraph ids count as a requirement namespace) all belong to Order 01, which records them with measured options and recommendations and places them in the spec's own open-questions section for human ratification at spec approval. Duplicating them here would create two places for one answer.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste `ls .aw/records/plans/executed/ | grep 42qoz-sic39` showing the plan in the terminal directory, plus its `- Status:` line reading `executed`. Paste the path and current `- Status:` of the spec it created, plus the spec's own `## Workflow history` line recording the `to-review` handoff by `42qoz-sic39` (the CURRENT status may legitimately be `to-review`, `reviewed` or, after the maintainer acts, `approved`; the bar is that the handoff happened at `to-review` and any `approved` line carries `--by-human`), and paste `grep -nE '^- (Approval|Readiness):' <spec>` returning NO match (proving no forged attestation; confirmed at review that this command exits 1 with no output on a real `to-review` spec, so an empty result is the pass and not a broken command). Confirm every `V-*` in `42qoz-sic39` carries non-empty `Observed evidence`. ALSO paste Order 02's `- Item-Dependencies:` line, which E-09 must have extended to `executed:42qoz-sic39, state:spec:approved:<spec-id6>` naming the id6 of the spec just created, and paste `aw check --agent` (or `aw check plans`) showing no dangling-dependency finding against `49cod-cab33`. If that edge is absent, Order 01 did not finish its last item: say so rather than proceeding, because the Set's human gate is then unenforced by the runner.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `ls .aw/records/plans/executed/ | grep 49cod-cab33` and its `- Status:` line reading `executed`. Paste `grep -rn 'SPEC-PLAN-TRACE' agent_workflows/` showing the code now EXISTS (the inverse of `85niz-xez46`'s recorded empty result), and paste `49cod-cab33`'s V-08 evidence block showing the four end-to-end outcomes and the empty after-minus-before failing node-ID set. Confirm the spec Order 01 produced reached `approved` before `49cod-cab33` executed, by pasting that spec's `## Workflow history` approval line with its `--by-human` attestation.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

WHAT A HUMAN IS APPROVING. A TWO-STEP SET WITH AN APPROVAL GATE IN THE MIDDLE, and approving this parent
does not approve the convention itself. Order 01 writes the requirement-ID convention and the TRACE
contract as a spec and stops at `to-review`. The maintainer then approves (or redirects) that spec, which
is where the design decisions are actually ratified. Only then does Order 02 build the parser and turn
`SPEC-PLAN-TRACE` into an enforcing check.

THE SET CANNOT RUN STRAIGHT THROUGH UNATTENDED, and that is by design rather than an oversight. Order 02
depends on a human approval of Order 01's spec. No runner can PERFORM that approval, but the runner DOES
enforce it: Order 02 carries `state:spec:approved:72wad-nit19`, which `runner_shared.edge_satisfied` refuses
until the spec holds exactly `approved`, so a run that queues both executes Order 01 and marks Order 02
`dependency-blocked` until the maintainer approves. Order 02's own first item refusing if the spec is
not `approved` is the second layer, not the only one (corrected 2026-10-07 at review: this paragraph
still carried the "no dependency edge can express" claim the 2026-10-01 review refuted elsewhere).

THE REVIEWER'S SHARPEST QUESTION, NAMED HERE RATHER THAN BURIED IN A CHILD. In-tree research `11juz-gor77`
explicitly recommends "Do NOT build: a requirement parser", and this Set builds one. The reconciliation
is that the survey's decisive objection was a MISSING PLAN-TO-SPEC EDGE, and that objection does not reach
a check running inside the production dispatcher, which has already computed the produced plan list
itself; and that the maintainer's 2026-09-26 ruling postdates the survey and directs a convention AND a
parser as their own spec. Both children re-measure this before writing anything, and Order 01 may
legitimately conclude TRACE is still unbuildable. If a reviewer rejects the reconciliation, stop the Set
here rather than at Order 02.

AND THE RECONCILIATION IS NOW STRONGER THAN THE AUTHORED TEXT CLAIMS, measured at this Set's 2026-10-01
plan review. The survey's decisive objection was not merely out of reach of the dispatcher: it has since
been FIXED. The survey filed its "single most important structural finding" as backlog `11kiv-koz61`, which is
now `done`, discharged by executed plan `40qad-ked18`, and the survey's own recommendation #2 ("add ONE
`aw check` rule on the JOIN EDGE, not on requirement ids") SHIPPED as
`check.plan-spec-link-missing`, which fires on 34 plans in the live tree right now. The survey's
worked example moved with it: `62zek-fof27` had 0 plans carrying `- From-Spec:` against 37 mentioning it when
the survey measured, and at review 1 of 71 carries the edge with a live checker nagging the rest. So the
survey's #3 ("do NOT build a requirement parser") rested on a blocker that its own #2 was written to
remove, and #2 is done. That does NOT make the survey wrong, and no child may cite this as licence to
skip its own re-measurement: the survey's cost arguments against a corpus-wide retrofit are untouched and
are exactly what this Set still defers. It removes the ONE objection that would have made TRACE
pointless. Re-derive both numbers at execution rather than quoting these.

EXECUTION CONTRACT FOR THIS PARENT. It performs no product change. Do not add a deliverable to it: if
the Set needs work no child covers, ADD A CHILD and add its row to the table above, because the runner
retires an orchestrator without an agent turn and without the pre-transition E/V checkpoint, so work
parked here would be marked complete having never been performed. Do not delete the child checklist
either; it is what makes the Set execute completely when a human runs it by hand.

PASTE ACTUAL OUTPUT; NEVER CLAIM A RESULT YOU DID NOT OBSERVE. Every `V-*` command below must be RUN and
its real output pasted into `Observed evidence`. A claimed pass with no pasted output does not satisfy
this plan, and for a parent whose only job is to verify its children that rule IS the plan's whole value:
an orchestrator that asserts "both children executed" without pasting the directory listing and the
status lines has verified nothing.

COMMIT PATH AND SCOPE. Commit only `- Scope-Paths:` (this plan file alone) through
`aw commit <plan> -- <paths>`; never `git add -A`, never `-a`, and never push. Verify the staged set with
`git diff --cached --name-only` before committing and unstage anything you did not modify with
`git restore --staged <path>`. THE SCOPE LINE IS A DECLARATION, NOT A STOP CONDITION: if an out-of-scope
edit genuinely turns out to be necessary, make it and JUSTIFY it to `aw ipd finalize` with a
`--scope-reason` per path rather than halting, which is what that gate already enforces.

POST-GATE LIFECYCLE MOVE. Reaching `.aw/records/plans/executed/` is UNCONDITIONALLY OWED, but its OWNER
is CONDITIONAL. Under `aw oc run` / `aw agy run` the RUNNER retires this plan once BOTH children are
`executed` on disk, spending no agent turn, so an executing agent must NOT invoke `aw ipd finalize` on it
in a runner-driven execution. If the Set is executed BY HAND instead, tick each `E-*` only after
confirming the named child really reached `executed`, record the pasted evidence in the matching `V-*`,
and then finalize through the sanctioned verb (`aw ipd finalize`, or `aw ipd set executed <plan>`). Either
way NEVER hand-edit `- Status:` and NEVER `git mv` this file into `executed/` yourself.

A RETIREMENT REFUSAL IS NOT A FAILURE AND MUST BE REPORTED RATHER THAN WORKED AROUND. The runner refuses
to retire this plan if any child row names an unauthored plan, if a child cannot finish in this run, or if
its own transition refuses, and it names which. The remedy is to run the remaining child or resolve what
it named; it is never to delete a checklist row or a child row to make the refusal go away, which would
destroy the orchestration record this plan exists to carry.

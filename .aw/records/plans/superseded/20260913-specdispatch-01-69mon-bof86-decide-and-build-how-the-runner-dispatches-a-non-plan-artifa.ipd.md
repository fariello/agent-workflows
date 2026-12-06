---
id: 69mon-bof86
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/69mon-bof86.jsonl; use `aw show 69mon-bof86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Decide and build how the runner dispatches a non-plan artifact

## Concern

A RUNNER CAN SELECT A SPEC BUT CANNOT RUN ONE, and closing that is a DESIGN question the repository has not answered. Sibling plan `88yeq-jaq70` makes `aw oc run reviews --type spec` SELECT the specs awaiting review; this plan is the other half, and it is much larger than a flag. MEASURED at HEAD `9697856e`: `build_dynamic_manifest` compiles ONLY discovered plans, a queue entry is plan-shaped (`oc_runipd.py:2959` writes `"configured_file": plan["file"]`) and its path is resolved through `resolve_plan_path` against the plans tree, and the dispatch table has no runnable shape for two spec statuses (`run_selection_policy._SPEC_ACTIONS` routes `approved` to `plan`, meaning "author IPDs from this spec", and OMITS `implementing` entirely because such a spec dispatches its `From-Spec` children rather than taking one action of its own). So a queued spec would reach code that assumes a plan at several points, and one of the actions it needs is not a turn at all but a fan-out.
THE MAINTAINER'S INSTRUCTION, 2026-09-13, AND IT IS THE POINT OF THIS PLAN: **HOW execution is implemented needs DISCUSSION.** This plan is therefore filed DESIGN-FIRST and is deliberately NOT executable as authored. Its blocking OQ-01 is the design itself. Do NOT treat the checklist below as an approved approach; treat it as the shape of the decision that has to be made, with the measured constraints any answer must satisfy.
HOW THE NOT-EXECUTABLE INTENT IS NOW ENFORCED, corrected at review (PR-801/PR-802, F-7/F-8). As authored this plan relied on two guards that DO NOT EXIST, and both were measured false rather than argued about: the unset `- Scope-Paths:` fence and `- Blocking: no` on the design question. `aw ipd lint --phase pre-execution` reported `conforming` on a copy of this plan flipped to `approved`, prose fence and all, so nothing refused it. The intent is now carried by mechanisms that actually fire: `- Readiness: no-go` (which `plan_readiness.is_plan_review_approved` refuses, and which `approval_refusals` refuses with NO override) and OQ-01 at `- Blocking: yes` (which `IPD-Q501` refuses from the `author` checkpoint onward). Both were verified firing, not assumed.

## Scope

How the runner admits, queues, dispatches and validates a NON-PLAN artifact, decided before it is built. IN: the design decision and its record; manifest admission for a non-plan artifact; a queue entry that is not plan-shaped; the per-status spec actions the dispatch table declares but nothing implements; the validation shape for a spec turn (which is `aw specs check`, never `aw ipd lint`). OUT: registering `--type` and the selection path, which is sibling `88yeq-jaq70` and a dependency of this plan; backlog/prompt dispatch, which the same table declares and which this plan must not silently absorb; any change to the needs-review predicate.

## Goal

Decide, with the maintainer, HOW a runner should dispatch a non-plan artifact, and only then build it, so that a spec awaiting review can actually be reviewed by `aw oc run` rather than merely appearing in its selection.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

READ THIS BEFORE THE CHECKLIST. The items below are DEPENDENT ON OQ-01 and are written as the decision's consequences, not as an approved approach. If OQ-01's answer changes the shape (for example, if the maintainer decides a spec turn should not run under the plan runner at all), this plan is SUPERSEDED and re-authored rather than edited item by item. Executing it in its current state would be building an unreviewed design.

### Task group 1: decide the design (must precede every other item)

- [ ] E-01 HOLD THE DESIGN DISCUSSION AND RECORD ITS OUTCOME, before any code. Put the measured constraints (Findings F-1 to F-5, plus F-10 and F-11 added at review) in front of the maintainer, present the candidate shapes with their costs, and record the ruling with its rejected alternatives and its basis. The output is a DECISION RECORD this plan can be re-authored against, plus a real `- Scope-Paths:` allowlist for the build items.
  TWO CONSTRAINTS ADDED AT REVIEW THAT CHANGE WHAT THE DISCUSSION MUST COVER. FIRST, the three `76hik-sih74` 4.8 spec checks are UNBUILT (F-10: all eleven `SPEC-*` codes grep to zero files under `agent_workflows/`), so the ruling must say explicitly whether binding them is in scope; treating them as existing enforcement is the error E-04 originally made. SECOND, the plan-shaped resolver FAILS OPEN on a spec rather than refusing (F-11: `resolve_plan_path` returns a `.spec.md` path with no diagnostic via its `configured` branch), which is evidence for a typed resolver and against guarding 48 individual call sites.
  THE THREE CANDIDATE SHAPES, stated so the discussion starts from something concrete rather than from a blank page. (a) GENERALIZE THE QUEUE ENTRY: make the manifest and the queue item artifact-neutral, the way the REVIEW RECORD was already made artifact-neutral by `63dan-juy45` (a precedent that worked and is worth studying, since it faced the same "one type hardcoded everywhere" problem). Cost: it touches the runner's central data structure, which every host path reads. (b) A PARALLEL SPEC LANE: keep the plan queue as is and give a spec turn its own thin path. Cost: two dispatch mechanisms, which is the fork this repository has paid for before, and the exact shape `51hac-gij23` deleted when two runners each carried their own `_needs_review`. (c) DO NOT RUN SPEC REVIEW UNDER THE RUNNER AT ALL, and treat `--type spec` as a discovery aid feeding an attended `/spec-review`. Cost: the mandated action stays manual, but nothing in the runner grows a second shape. This third option is genuinely on the table and must not be dismissed: spec `76hik-sih74` 3.3 mandates that spec review HAPPEN, not that a runner perform it.
  - Depends on: none
  - Expected outcome: a recorded decision naming the chosen shape, the rejected ones with reasons, and the paths it will touch.
  - Execution state: pending

### Task group 2: consequences of the decision (shape depends on E-01)

- [ ] E-02 ADMIT A NON-PLAN ARTIFACT INTO THE MANIFEST AND THE QUEUE, as the E-01 decision directs. The measured obstacles are named in F-2 and F-3 and both must be addressed, not worked around: the manifest is compiled from discovered PLANS, and a queue entry carries plan fields whose path is resolved as a plan. Whatever shape is chosen, a spec must not be represented as a degenerate plan, because that is how a plan-shaped assumption downstream becomes a silent wrong action on a real artifact.
  - Depends on: E-01
  - Expected outcome: a spec is queued as a spec, with no plan-shaped field carrying a fabricated value.
  - Execution state: pending

- [ ] E-03 IMPLEMENT THE PER-STATUS SPEC ACTIONS THE DISPATCH TABLE ALREADY DECLARES, and treat the two hard ones as first-class rather than as edge cases. `to-review` -> review is the straightforward one and is what closes the original gap. `approved` -> `plan` means AUTHOR CONFORMANT IPDS FROM THE SPEC, which is a generative action with no precedent in the runner and which produces artifacts a human must then review. `implementing` has NO ROW AT ALL because such a spec dispatches its `From-Spec` children as child queue items, which is a fan-out and not a turn. DECIDE EXPLICITLY which of these this plan delivers; delivering only `to-review` is a legitimate answer, and if so the others must be REFUSED with a message naming what is unimplemented rather than silently skipped.
  - Depends on: E-01, E-02
  - Expected outcome: each spec status either performs its declared action or refuses honestly by name; none is silently treated as a no-op.
  - Execution state: pending

- [ ] E-04 USE THE SPEC'S OWN VALIDATION GATE, NEVER THE PLAN'S, and pin that. A spec turn's structural gate is `aw specs check`; `aw ipd lint` is IPD-only, and the hazard is not that it errors but that it SKIPS: `spec-review`'s own prohibition (c) records that plan-review's preflight is GUARDED, so handed a spec it would pass by not running, and "a skipped gate that looks like a passed one is worse than an absent gate". The turn must also produce the review record the `->reviewed` transition requires as its attestation, which IS shipped and IS enforced: `attention_contract.TRANSITION_AUTHORITY["->reviewed"]` carries `review_record: True`, backed by the one predicate `review_findings.review_attestation_missing`.
  THE THREE NAMED `76hik-sih74` 4.8 CHECKS ARE UNBUILT AND MUST NOT BE CITED AS ENFORCEMENT (PR-804, F-10). This item originally required the turn to "satisfy the three checks spec `76hik-sih74` 4.8 names". Measured at review: ZERO files under `agent_workflows/` contain `SPEC-REVIEW-COMPLETE`, `SPEC-REVIEW-TRANSITION` or `SPEC-REVIEW-STRUCTURE`, nor any of the other eight `SPEC-*` codes that spec defines, and `76hik-sih74`'s own preamble instructs a reader to treat Section 4.2's codes "AS SPECIFICATION, NOT AS SHIPPED BEHAVIOR" and to "cite the shipped enforcer by symbol". So satisfying them means BUILDING them, which is scope this plan never costed and which E-01 must decide explicitly: either they are in (and are three deliverables with their own tests) or they are out (and this plan gates on `aw specs check` plus the attestation predicate, saying so plainly).
  - Depends on: E-03
  - Expected outcome: a runner-driven spec turn is gated by `aw specs check` and by the shipped attestation predicate, produces a conforming review record, and a test proves `aw ipd lint` is never invoked against a spec. Whether the three `76hik-sih74` 4.8 codes are BOUND here is E-01's decision and is stated either way, never implied.
  - Execution state: pending

## Project conventions discovered (Step 0)

- THE ARTIFACT-NEUTRAL PRECEDENT EXISTS AND WORKED. Executed plan `63dan-juy45` made the review record artifact-neutral (`- Subject-Id:` plus `- Subject-Type:` replacing a hardcoded `- Plan-Id:`), migrating every existing record in the same change and refusing a compatibility shim. Its review also found the load-bearing trap: a SECOND consumer keyed on the old field would have returned EMPTY and silently opened a gate. Any generalization here should expect the same class of hidden second consumer.
- A FORK IS THE COSTLIER MISTAKE IN THIS REPOSITORY, and it has been paid for. `51hac-gij23` deleted two verbatim `_needs_review` closures, one per runner, which had diverged from the dispatch table. `59reh-rip26` records `--full-auto` having defaulted opposite ways on the two hosts. A parallel spec lane must be judged against that history.
- THE DISPATCH TABLE IS THE AUTHORITY AND MUST NOT BE DUPLICATED. `run_selection_policy` owns per-type actions, and membership is derived from it BY CONSTRUCTION so the sweep and the table cannot disagree. New dispatch code consults it; it does not restate it.
- A SPEC'S STATUS AND HISTORY ARE TOOL-OWNED (`aw specs set` / `aw specs note`), a hook exists for that bypass, and `- Readiness:` is NEVER written onto a spec. A runner-driven spec turn is bound by all three, exactly as an agent-driven one is.
- `->reviewed` NOW REQUIRES A CONFORMING REVIEW RECORD as its attestation, enforced by one shared predicate consulted by both setter spellings and by `check.spec-review-unattested`. A runner-driven review that fails to file a parseable record cannot legally transition the spec, and a malformed record blocks the spec's later approval with a parse code.

## Findings

| ID | Severity | Evidence | Finding |
|---|---|---|---|
| F-1 | HIGH | maintainer instruction, 2026-09-13 | THE DESIGN IS UNDECIDED AND MUST BE DISCUSSED. This is not a gap in the plan; it is the plan's subject. Any agent that picks a shape and builds it is substituting its own judgement for a decision the maintainer reserved. |
| F-2 | HIGH | `build_dynamic_manifest` compiles only discovered plans; `discover_plans` walks the two plans trees | THE MANIFEST ADMITS ONLY PLANS, so selection and dispatch disagree about what can be in a queue. `88yeq-jaq70` makes a spec selectable; nothing downstream can represent it. |
| F-3 | HIGH | `oc_runipd.py:2959` `"configured_file": plan["file"]`; `resolve_plan_path` at `runner_shared.py:1433`, imported into the oc queue path at `oc_runipd.py:221`; 10 `configured_file` references and 15 `resolve_plan_path` call sites in `oc_runipd.py`, 10 and 13 in `agy_runipd.py` | THE QUEUE ENTRY IS PLAN-SHAPED AND ITS PATH RESOLUTION IS PLAN-SCOPED, and the blast radius is now counted rather than described: 48 call sites across the two hosts read one of the two plan-shaped fields. RESOLUTION BEHAVIOR MEASURED AT REVIEW (PR-805, F-11), because "resolves in the wrong tree" was imprecise and the real behavior is worse in one case and safer in the other. Called as `resolve_plan_path(repo, "<path to 52put-kuc22.spec.md>", "52put-kuc22")` it RETURNS THE SPEC PATH successfully, via the `configured` direct-path branch at `:1444` (the earlier `selectors.resolve_selectors(repo, "plans", ...)` branch finds nothing for a spec id6 and is swallowed by a bare `except`). So a queued spec would resolve CORRECTLY BY ACCIDENT and be handed straight to plan-shaped consumers with no error, which is the silent-wrong-action case. Called with an EMPTY `configured` it raises `DriverError: Cannot locate IPD 52put-kuc22`, because the fallback rglob matches only `*-<id6>-*.ipd.md`. Two different failure modes from one function, neither of them a clean refusal. |
| F-4 | HIGH | `_SPEC_ACTIONS`: `approved` -> `ACTION_PLAN`; `implementing` absent with the comment that such a spec "dispatches its From-Spec children as child queue items rather than taking one action of its own" | TWO OF THE DECLARED SPEC ACTIONS ARE NOT REVIEW TURNS AT ALL. One is generative (author IPDs) and one is a fan-out. Neither has any precedent in the runner, and a plan that says "dispatch a spec" without naming them will meet them at execution time. |
| F-5 | MEDIUM | `spec-review` prohibition (c): plan-review's preflight is guarded, so handed a spec it SKIPS and "a skipped gate that looks like a passed one is worse than an absent gate" | THE WRONG VALIDATION GATE FAILS SILENTLY, so E-04 is a correctness item and not hygiene. A runner-driven spec turn that reuses the plan preflight would report a passed gate that never ran. |
| F-6 | MEDIUM | `88yeq-jaq70` is now `- Status: reviewed` / `- Readiness: go-pending-approval`, not `to-review` as this row claimed; this plan's `- Item-Dependencies: executed:88yeq-jaq70` | THIS PLAN CANNOT RUN FIRST, and unlike the intra-plan `Depends on:` claim (F-8) this one IS enforced: `Item-Dependencies` has a real resolver and DAG checker, and a copy of this plan flipped to `approved` with the edge intact was refused with `check.ipd-dependency-dangling: executed:88yeq-jaq70: no ipd artifact has id6 88yeq-jaq70` (the target is pending, not executed). The sibling's status was corrected at review: it has since been reviewed and carries `go-pending-approval`, so it awaits human approval rather than review. |
| F-7 | BLOCKER | measured at review: `parse_scope_paths` (`ipd_schema.py:543`) split the authored prose value on its commas into 3 entries, all passing `_scope_path_entry_error`; `aw ipd lint --phase pre-execution` returned `conforming` (exit 0) on a copy flipped to `approved`; removing the field entirely instead returns `IPD-M106` | THE PLAN'S PRIMARY GUARD DID NOT EXIST, AND ITS ABSENCE WAS UNDETECTABLE FROM THE PLAN'S OWN TEXT. The plan asserted three times that `aw ipd lint` "will refuse the plan until [Scope-Paths] is filled in" and that the unset fence is what "stops an agent building first". The field was NOT unset: it held a prose sentence, the grammar validator accepted its comma-separated fragments as paths, and the linter reported `conforming`. `ipd_lifecycle._frozen_scope_paths` then froze those three sentence fragments as the execution allowlist, against which `agent_workflows/oc_runipd.py`, `tests/test_x.py` and a spec path ALL match nothing. So the plan was executable, and its scope fence would have failed open at `begin` and misreported at `finalize`. A guard that is asserted but absent is worse than an acknowledged gap, because the assertion stops anyone looking. Note the near miss: had the value been the literal scaffold token `TODO`, `ipd_authoring.authoring_placeholders_resolved` would have returned False and flagged the plan as an unfinished stub; the prose value returns True. |
| F-8 | BLOCKER | `parse_depends_on`/`dependency_errors` at `ipd_schema.py:909`/`:921` validate syntax, self-reference and cycles ONLY; `Depends on` appears once in `ipd_lint.py` (`:559`) and zero times in either runner; `IPD-Q501` fires from `author` onward and `IPD-S404` at `pre-execution` when `Blocking: yes` | THE SECOND GUARD DID NOT EXIST EITHER, AND THE PLAN ARGUED ITSELF OUT OF THE ONE THAT DOES. OQ-01 was authored `Blocking: yes`, then changed to `no` on the reasoning that `Depends on: E-01` already refuses downstream work and that blocking would make E-01 unreachable. NOTHING ENFORCES INTRA-PLAN E-ITEM ORDER: no runner reads `Depends on` at all. And `IPD-Q501`'s own message names asking the human as the remedy, which IS E-01, so blocking never made E-01 unreachable. Measured: with `Blocking: no` a copy flipped to `approved` linted `conforming`; with `Blocking: yes` the same copy is refused at `author`, `review-finalize` AND `pre-execution`. Combined with F-7 this plan had NO working guard of any kind: a `--full-auto` runner that promoted it would have dispatched a design-first plan as though the design were settled, which is precisely what the maintainer's instruction forbids. |
| F-9 | HIGH | `plan_readiness.is_plan_review_approved` returns True for `go` and `go-pending-approval`, False for absent (as authored) and for `no-go`; `approval_refusals` refuses a non-approvable value with NO override; `IPD-M107` refuses an unattested value | ABSENCE OF `- Readiness:` WAS FAIL-CLOSED BUT SILENT, SO IT COULD NOT CARRY THIS PLAN'S INTENT. Verified by calling the predicate: as authored (no field) it returned False, so `--full-auto` could not auto-approve the plan. That is correct but indistinguishable from every un-reviewed plan, and it says nothing to a HUMAN approver. Now that a review has run, the field is written `no-go`, which is the one value that both refuses automated approval AND refuses a human `aw set approved` with no override. This is the mechanism that should have been carrying the plan's "not executable as authored" intent all along, and it is available only after a review, which is why authoring correctly omitted it (`IPD-M107` refuses an unattested value). |
| F-10 | MEDIUM | zero files under `agent_workflows/` contain any of the 11 `SPEC-*` codes (`SPEC-REVIEW-COMPLETE`, `SPEC-REVIEW-TRANSITION`, `SPEC-REVIEW-STRUCTURE`, `SPEC-APPROVAL-AUTHORITY`, `SPEC-PLAN-*`, `SPEC-IMPLEMENTING-TRANSITION`, `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`); spec `76hik-sih74`'s own preamble says to read Section 4.2's codes "AS SPECIFICATION, NOT AS SHIPPED BEHAVIOR" | THE THREE CHECKS E-04 REQUIRES ARE NAMES, NOT CODE, AND E-04 CITED THEM AS THOUGH THEY WERE ENFORCEABLE. `76hik-sih74` 4.8 defines them with exact messages and recovery commands, and `52put-kuc22` A-08 requires each be "satisfiable"; none is bound to a predicate. So "satisfy the three checks" is an instruction to BUILD three checks, which is scope this plan never costed. The shipped structural gate that does exist is `aw specs check`, and the attestation gate that does exist is `TRANSITION_AUTHORITY["->reviewed"]` carrying `review_record: True`. E-04 and V-04 were rewritten to require those two and to state the three codes as work rather than as existing enforcement. |
| F-11 | MEDIUM | `resolve_plan_path(repo, "<52put-kuc22 spec path>", "52put-kuc22")` returns the SPEC path via the `configured` branch (`runner_shared.py:1444`); the same call with an empty `configured` raises `DriverError`; the plans-tree selector attempt at `:1438` is wrapped in a bare `except` | THE PLAN-SHAPED RESOLVER FAILS OPEN ON A SPEC RATHER THAN REFUSING, which inverts the risk the plan described. F-3 said a queued spec would "resolve its path in the wrong tree, or resolve correctly by accident"; measured, the accident is the DEFAULT path, because a queue entry always carries `configured_file` and that branch just checks `is_file()`. There is no type check, so the function returns a `.spec.md` path from a symbol named "resolve_plan_path" with no diagnostic. That is the exact silent-wrong-action shape E-02 was written to prevent, and it argues for a typed resolver rather than a guard at each of the 48 call sites. |

## Proposed changes (ordered, validatable)

1. Hold the design discussion; record the ruling, the rejected shapes, and the paths it will touch (E-01).
2. Re-author or amend this plan against that ruling, replacing `- Scope-Paths:` with the real allowlist the ruling implies (a literal path list, never prose: F-7 measured that a prose value is silently accepted as paths rather than refused).
3. Admit a non-plan artifact into the manifest and the queue in the chosen shape (E-02).
4. Implement or explicitly refuse each declared per-status spec action (E-03).
5. Gate a spec turn with the spec's own checker and require its review record (E-04).

## Deferred / out of scope (with reason)

- REGISTERING `--type` AND THE SELECTION PATH: sibling `88yeq-jaq70`, and a declared dependency of this plan. Excluded so the two halves are separately reviewable and separately provable.
- BACKLOG AND PROMPT DISPATCH. The same dispatch table declares actions for them (`_BACKLOG_ACTIONS` routes `open` to `plan`; a prompt dispatches on its parsed run contract rather than a status). A generalization done here MIGHT make them reachable as a side effect, and that must be stated rather than absorbed silently: whatever E-01 decides, this plan delivers SPEC dispatch and must say explicitly what it leaves unreachable.
- ANY CHANGE TO `needs_review` OR THE DISPATCH TABLE'S CONTENT. Both are already correct; new code consults them.

## Scope check

- Over-scope: none. `- Scope-Paths:` now declares ONLY the spec file E-01's ruling is recorded in, which is the narrowest honest fence for a plan whose sole executable item is a discussion. CORRECTED AT REVIEW (F-7): this bullet previously read "`- Scope-Paths:` is TBD rather than over-broad ... the linter enforces that". The linter does NOT enforce it. The field held a prose sentence that `parse_scope_paths` accepted as three comma-separated paths, so `aw ipd lint --phase pre-execution` returned `conforming` on a copy of this plan flipped to `approved`. An absent field is what `IPD-M106` refuses; a prose field passes. The fence for the BUILD items is deliberately still undeclared, and what holds them back is `- Readiness: no-go` plus OQ-01's `- Blocking: yes`, both verified refusing.
- Under-scope: THIS PLAN INTENTIONALLY DOES NOT CHOOSE THE DESIGN. That is under-scope by instruction, not by oversight, and OQ-01 is the mechanism that keeps it from being executed as though the choice had been made.

## Required tests / validation

Cannot be specified in full until E-01 fixes the shape; specifying them now would pre-commit the design. What is FIXED regardless of the answer, and must appear in any re-authored version:

- A spec turn is gated by `aw specs check` and NEVER by `aw ipd lint`, asserted statically as well as behaviorally, because the failure mode is a silent skip (F-5).
- A runner-driven spec review files a review record that PARSES, since the `->reviewed` transition requires it as attestation and an unparseable record blocks the spec's later approval.
- No spec's `- Status:` or `## Workflow history` is written by anything other than the setters, and no spec acquires `- Readiness:`.
- A declared-but-unimplemented spec action REFUSES by name rather than skipping silently (E-03).
- The suite run BARE with its actual summary line pasted, `aw check` no-worse-than-baseline with both counts, and `aw sanitize --agent` clean.
- ADDED AT REVIEW (F-7): the re-authored `- Scope-Paths:` is a real path allowlist, proven by `ipd_lifecycle._frozen_scope_paths` matching a file the plan actually changes. A value that merely LINTS clean proves nothing, since a prose sentence lints clean and matches nothing.
- ADDED AT REVIEW (F-11): whatever resolves a queued artifact's path REFUSES a type it was not asked for, rather than returning it. The shipped `resolve_plan_path` returns a `.spec.md` path with no diagnostic when handed one in `configured_file`, so a test asserting "a spec resolves" would pass against the UNCHANGED code; the test must assert the refusal or the type-correct routing, not mere success.

## Spec / documentation sync

Spec `52put-kuc22` R-15 is the requirement this plan completes; sibling `88yeq-jaq70` E-05 performs that spec's amendment and clears its `- Blocks-Release:`, and this plan must NOT duplicate that edit. What this plan owes the record is the DECISION from E-01, written where a future reader will find it (the decision belongs in a spec or an amendment to `76hik-sih74`'s dispatch section, not only in this plan's prose, since it will govern backlog and prompt dispatch too). Which of those is correct depends on OQ-01's answer and is part of what E-01 must settle.

## Open questions

### OQ-01: HOW should the runner dispatch a non-plan artifact?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED BY THE MAINTAINER 2026-09-18: Ruled in spec `52zoy-zeg35`
  (universal-artifact-dispatch) Section 1 and OQ-03 that plan `69mon-bof86` is SUPERSEDED by spec `52zoy-zeg35`.
  The release gate `- Blocks-Release: next` has been carried forward to spec `52zoy-zeg35` (and whatever plan
  graduates from it) per the close-legitimacy rule. Plan `69mon-bof86` is transitioned to `superseded`.

  ROUND 1 CONTEXT (KEPT FOR THE RECORD): RULED 2026-09-16, SEE SPEC `52zoy-zeg35` (universal-artifact-dispatch),
  which records the maintainer's architectural statement and chooses candidate shape (a), generalize the
  queue entry. It also ANSWERS a question this plan did not contemplate: executing a spec or backlog item
  is a PRODUCTION action whose output is new plans or backlog items, not completed work. THIS QUESTION
  STAYS `Blocking: yes` AND THIS PLAN STAYS `no-go` until the maintainer rules on whether to supersede it
  (spec `52zoy-zeg35` OQ-03 recommends superseding, since the ruling changes this plan's shape and this plan's
  own instruction says to supersede rather than edit E-02 to E-04 item by item). The `- Blocks-Release:
  next` gate must be handed to whatever replaces this plan rather than dropped.
  ORIGINAL RATIONALE, KEPT FOR THE RECORD: THE MAINTAINER RESERVED THIS DECISION EXPLICITLY on 2026-09-13 ("HOW execution is implemented is something that needs discussion; capture that fact loudly"), so it is not resolvable from repository evidence and MUST NOT be resolved by an agent picking the most convenient shape. THE REPOSITORY SUPPLIES THE CONSTRAINTS, NOT THE ANSWER: the manifest admits only plans (F-2), the queue entry is plan-shaped with plan-scoped path resolution (F-3), two of the three declared spec actions are not review turns at all (F-4), and the wrong validation gate fails silently rather than loudly (F-5). Three candidate shapes with their costs are set out in E-01, including the option of NOT running spec review under the runner at all, which is genuinely open because spec `76hik-sih74` 3.3 mandates that spec review HAPPEN and not that a runner perform it.
  WHY THIS IS `- Blocking: yes`, CORRECTED AT REVIEW (PR-802, F-8), REVERSING THE AUTHOR'S OWN CORRECTION. This question was authored `yes`, then changed to `no` on the argument that a blocking question "would say the plan cannot START, which is false and would make its own first item unreachable". That argument rests on two premises, and BOTH ARE FALSE AS MEASURED.
  FALSE PREMISE 1: THAT `Depends on: E-01` REFUSES ANYTHING. It does not. `parse_depends_on` and `dependency_errors` (`ipd_schema.py:909`, `:921`) validate only SYNTAX, self-reference and cycles among E-ids; `Depends on` appears exactly ONCE in `ipd_lint.py` (`:559`, reading the field) and ZERO times in either runner. No gate anywhere enforces intra-plan E-item ordering, so the "dependency graph already refuses to build anything" was a guard that does not exist. It is an instruction to a reader, which is fine, and it is not a refusal, which is what was claimed.
  FALSE PREMISE 2: THAT A BLOCKING QUESTION STOPS THE DISCUSSION. `IPD-Q501`'s own message is "Ask the human and record the answer (run `/askme`, then set 'Status: resolved' with a rationale)". Asking the human IS E-01. So the blocking question does not make E-01 unreachable; it names E-01 as the remedy and refuses everything downstream of it. The lint gate and this plan's first item want the same thing.
  WHAT WAS MEASURED, since this reverses a documented author decision and should not rest on argument. With `Blocking: no` (as authored), a copy of this plan flipped to `approved` linted `conforming` at `pre-execution`: nothing refused it. With `Blocking: yes`, the same copy is refused twice, by `IPD-Q501` at `author` and `review-finalize` AND by `IPD-S404` ("unresolved blocking question at pre-execution"). The plan's stated intent is that it must not be built before the ruling; only one of these two values delivers that.
  THE DISTINCTION THE ORIGINAL ARGUMENT INVOKED IS REAL AND CUTS THE OTHER WAY. "Undecided" and "blocked" are indeed different states, and this plan is in BOTH: the design is undecided, and the plan's own build items are blocked ON that decision. `Blocking: yes` is the field that says the second thing.
  WHAT WOULD CLOSE IT: a ruling naming the shape, the rejected alternatives, and what it leaves deliberately unreachable (backlog and prompt dispatch in particular). V-01 will not accept a ruling that lacks a human attestation, which is the real guard against an agent deciding this on its own authority.
  IF THE RULING CHANGES THIS PLAN'S SHAPE (for example, deciding a spec turn should not run under the plan runner at all), SUPERSEDE this plan rather than editing E-02 to E-04 item by item.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste the recorded decision, naming the chosen shape, the alternatives rejected WITH their reasons, the basis, and the real `- Scope-Paths:` allowlist it implies. Paste the maintainer's own words authorizing it, not a paraphrase, since this is a reserved decision and an unattributed ruling is indistinguishable from an agent's own choice. A decision recorded without a human attestation does NOT satisfy this item.
  - PASTE THE NEW `- Scope-Paths:` VALUE AND PROVE IT IS A PATH LIST, NOT PROSE (F-7). Show `ipd_schema.parse_scope_paths` returning the entries you intended and `ipd_lifecycle._frozen_scope_paths` matching a file the plan will actually change. The authored value passed the grammar as three sentence fragments and matched nothing, so "the linter accepted it" is NOT evidence; the evidence is a real repository path matching the frozen allowlist.
  - ALSO STATE WHETHER THE RULING PUTS THE THREE `76hik-sih74` 4.8 CHECKS IN OR OUT (F-10), since E-04's shape depends on it and silence there is how an unbuilt check gets cited as a passing gate.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste a queued spec's manifest and queue entries showing it represented AS A SPEC, with no plan-shaped field holding a fabricated value, and paste its path resolving through the specs tree rather than `resolve_plan_path`. Paste a grep proving no second discovery or dispatch mechanism was introduced if the chosen shape was generalization, or, if a parallel lane was chosen, paste the recorded justification against the fork history in the conventions section.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: for EACH spec status the table declares, paste either the action performed or the refusal message naming what is unimplemented. A silent skip satisfies nothing. Explicitly paste the `approved` and `implementing` cases (F-4), because those are the two that have no runner precedent and are the ones most likely to be quietly no-ops.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw specs check` gating the turn; paste a static assertion that `aw ipd lint` is unreachable from the spec path (a behavioral test alone is insufficient, because the failure is a SKIP that looks like a pass); paste the review record produced and its clean parse diagnostics; paste the shipped attestation gate refusing a `->reviewed` transition with no record and allowing it with one; and paste a `git diff` proving the spec's `- Status:` and history were written only by the setters and that no `- Readiness:` appeared.
  - DO NOT PASTE "THE THREE `76hik-sih74` 4.8 CHECKS EXERCISED BY NAME" UNLESS THIS PLAN BUILT THEM (F-10). That was this item's original demand and it is unsatisfiable against the shipped tree: all eleven `SPEC-*` codes grep to ZERO files under `agent_workflows/`. If E-01 ruled them IN, paste each one's predicate and its test. If E-01 ruled them OUT, state that in one line and paste the shipped substitutes instead (`aw specs check` and `review_findings.review_attestation_missing`). What does NOT satisfy this item is a claim that the three checks passed, since nothing can run them.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

ONLY E-01 IS EXECUTABLE AS AUTHORED, AND THAT IS DELIBERATE. E-01 is the DISCUSSION; E-02 to E-04 each declare `Depends on: E-01` and must not start before the ruling exists. So the correct next action is the discussion, after which this plan is re-authored (or superseded, if the ruling changes its shape) with a real `- Scope-Paths:` allowlist and real validation items.

WHAT STOPS AN AGENT BUILDING FIRST, REWRITTEN AT REVIEW BECAUSE THE ORIGINAL LIST WAS TWO-THIRDS FICTION (PR-801/PR-802, F-7/F-8). This paragraph previously named "the E-item dependency graph, the unset `- Scope-Paths:` fence, and V-01's refusal". Measured: the first enforces nothing (no runner reads `Depends on:`, and it appears once in the linter merely being parsed), and the second was not unset but a prose sentence that `parse_scope_paths` accepted as three paths, so `aw ipd lint --phase pre-execution` returned `conforming` on a copy of this plan flipped to `approved`. THE PLAN HAD NO WORKING GUARD AT ALL while asserting three.

THE GUARDS NOW, EACH ONE VERIFIED FIRING RATHER THAN ASSERTED:

1. `- Readiness: no-go`, this review's output. `plan_readiness.is_plan_review_approved` returns False on it, so `--full-auto` cannot auto-approve the plan; `plan_readiness.approval_refusals` refuses a human `aw set approved` on it with NO override. Getting this plan approved requires a re-review that changes the readiness, which is exactly the right cost for a plan whose design is undecided.
2. OQ-01 at `- Blocking: yes`. `IPD-Q501` refuses at `author` and `review-finalize`; `IPD-S404` adds "unresolved blocking question at pre-execution". Verified: with `Blocking: no` the same copy linted clean, with `yes` it is refused at all three checkpoints. The remedy `IPD-Q501` names (ask the human) IS E-01, so this gate and this plan's first item agree.
3. `- Item-Dependencies: executed:88yeq-jaq70`, which unlike the intra-plan graph IS enforced: a copy flipped to `approved` was refused with `check.ipd-dependency-dangling`, since the sibling is pending rather than executed.
4. V-01's refusal to accept a design ruling with no human attestation, which is unchanged and remains the guard against an agent recording its own choice as the maintainer's.

Guards 1 to 3 are machine-enforced and were each observed refusing. Guard 4 is a review obligation. That distinction is stated because conflating the two is what produced F-7 and F-8.

Execution contract, for whenever that happens: commit only files this plan changed, path-scoped, never `git add -A`, never push. Paste ACTUAL runner output for every test claim; run the suite bare. Never hand-write another role's attestation: `- Readiness:` is `/plan-review`'s output and is deliberately absent here, `- Approval:` is the human's, and an amended spec's `- Status:` belongs to `aw specs set`.

RELEASE GATE: this plan carries `- Blocks-Release: next` by the maintainer's ruling, as the execution half of spec `52put-kuc22` R-15. Sibling `88yeq-jaq70` carries the selection half. Clearing this gate requires the work, not the discussion.

Post-gate lifecycle: on completion, run `aw ipd lint --phase pre-transition`, verify every `V-*` with pasted evidence, then move this file to `.aw/records/plans/executed/` with a path-scoped lifecycle commit.

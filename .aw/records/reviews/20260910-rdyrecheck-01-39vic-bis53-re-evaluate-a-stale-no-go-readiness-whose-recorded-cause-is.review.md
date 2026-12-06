---
subject: 39vic-bis53
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39vic-bis53.jsonl; use aw show 39vic-bis53; agents read .aw/AGENT_QUICKSTART.md -->
# Review: re-evaluate a stale no-go readiness whose recorded cause is gone, child 39vic-bis53 (Set rdyrecheck)

## Readiness

no-go

## Round 1

Reviewed at HEAD `ce33d3c1`. `aw ipd lint --phase author --agent` returned `clean` (exit 0) BEFORE
semantic review, so nothing in this round is structural.

DISCLOSURE: the same agent/model authored this plan minutes earlier in the same session, so this is a
SELF-REVIEW and re-reading my own prose would be nearly worthless. The method was therefore to EXECUTE
the plan's central claim rather than inspect it: I ran the repository's own shipped predicate
(`plan_readiness.approval_refusals`) against all nine plans the plan says it will unstick, and counted
what would actually clear. That single measurement produced both blockers, and neither was visible from
the plan's prose. Every citation in the plan was also opened at `path:line` rather than trusted.

SCOPE: only this child was a candidate; the Set has exactly one member (Order 01, no orchestrator).
Read as evidence: `agent_workflows/plan_readiness.py`, `agent_workflows/ipd_schema.py`,
`agent_workflows/review_findings.py`, `agent_workflows/status_set.py`, `agent_workflows/specs.py`,
`.aw/system/workflows/plan-review/plan-review.md`, `.aw/config/project.json`, the nine target plans,
and their typed review records under `.aw/records/reviews/`.

WHAT MEASUREMENT OVERTURNED. The plan's premise is that nine plans are stranded behind a verdict whose
cause is gone, and that a re-check of the three documented conditions will clear them. Running the
shipped predicate says otherwise: EIGHT of the nine still have a REAL, currently-recorded blocking
condition, and only ONE (`91quv-jey52`) clears. The plan would therefore ship a verb that, run over its own
declared target set, correctly refuses 8 of 9, while the plan's Goal, F-1 and E-06 all read as though
it will clear them. That is not a wording problem: it changes what the plan is for, and it hides the
actual defect, which is one layer up.

THE ACTUAL DEFECT THE MEASUREMENT EXPOSED, and the reason PR-002 is a BLOCKER rather than a finding: the
typed review records still carry the very findings whose questions were ANSWERED on 2026-09-10. `60baj-rag88`
PR-002 is `HIGH`/`OPEN`, `99gid-nim11` PR-801 is `BLOCKER`/`OPEN`, `97kar-sop54` PR-002 is `HIGH`/`OPEN`, `52qoz-biz65`
PR-904 is `HIGH`/`OPEN`, `20bon-pen51` PR-401 is `BLOCKER`/`OPEN`. Each of those findings was ESCALATED into
the plan as a `Blocking: yes` open question, each of those questions is now `resolved` with the
maintainer's answer recorded, and NOTHING updated the finding's `Decision` column. So the escalation
mechanism is one-directional: a finding escalates INTO a question, and answering the question does not
flow back. A re-check that reads `subject_gating_blocks` therefore refuses on a finding the maintainer
has already settled, which is the SAME stale-verdict pathology the plan was written to fix, one layer
up and invisible to it.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | BLOCKER | IN-SCOPE | A. Correctness (the plan's own target set disproves its premise) | `agent_workflows/plan_readiness.py:425-530`; the nine plans named in E-06 | **ONLY ONE OF THE NINE TARGET PLANS WOULD ACTUALLY CLEAR, AND THE PLAN CLAIMS OTHERWISE THROUGHOUT.** Running the shipped `approval_refusals` over the plan's own declared set at HEAD `ce33d3c1`: `91quv-jey52` yields ONE refusal (the readiness field itself, which the verb rewrites) and so clears; the other eight each yield a SECOND, independent refusal that the verb must honor. `60baj-rag88`, `97kar-sop54`, `69qiw-huk95`, `99gid-nim11` and `52qoz-biz65` carry an unresolved gating finding in their typed review record; `20bon-pen51`, `70pim-wob95`, `45feg-toh77` and `52qoz-biz65` carry non-blocking open questions that the contract's literal "any open question" wording keeps at `no-go`. So the verb, run over the exact set the plan promises to unstick, refuses 8 of 9. The plan's Goal ("answering the question a review was blocked on actually clears the plan"), F-1 ("their recorded cause is gone") and E-06's expected outcome all misstate this, and a reader would approve the plan expecting nine plans to move. | C:Low; U:Medium; S:Low; F:High; Overall:Medium | FIXED | Goal, F-1, F-6 and E-06 rewritten to state the measured split (1 clears, 8 legitimately refuse) and to make E-06's deliverable the per-plan REASON each plan is held, not a count of plans cleared. New F-7 records the measurement with the command that produced it. The verb's value is restated honestly: it removes the STALE half of the refusal so the REMAINING cause becomes visible, rather than clearing plans. |
| PR-002 | BLOCKER | UNDER-SCOPE | C. Architecture (the escalation path is one-directional, so answering a question cannot clear the finding it came from) | `.aw/records/reviews/20260908-nopush-01-60baj-rag88-*.review.md:37`; `.aw/records/reviews/*99gid-nim11*` PR-801; `*97kar-sop54*` PR-002; `*52qoz-biz65*` PR-904; `*20bon-pen51*` PR-401; `agent_workflows/review_findings.py:826-856` | **THE PLAN FIXES THE READINESS FIELD WHILE THE SAME STALENESS SITS IN THE TYPED REVIEW RECORDS, WHICH IS WHERE FIVE OF THE EIGHT REFUSALS COME FROM.** The plan-review contract requires an unfixed finding at or above the gate threshold to be escalated into the plan as a `Blocking: yes` question naming it (`plan-review.md:335-341`). Five such findings were escalated, their questions were ANSWERED on 2026-09-10 and are now `- Status: resolved` with the maintainer's decision recorded, and every one of those findings is STILL `OPEN` in its review record. `subject_gating_blocks` reads that column and blocks on it (`review_findings.py:851-853`, "Only decisions OTHER than `fixed` block"). So the plan's re-check will refuse on findings the maintainer has settled. This is the plan's own thesis, that a recorded verdict is never re-evaluated when its cause is removed, applied to the artifact the plan does not touch, and without it the plan fixes the visible symptom and leaves the mechanism. | C:Medium; U:Low; S:Low; F:High; Overall:Medium | FIXED | Scope widened by one E-item (new E-07) that closes the loop: when an answered question names a finding via `- Finding: <ID>`, the re-check reports that the finding is stale and offers to mark it `fixed` in the review record with a new round, citing the answered question. `Scope-Paths` gains `agent_workflows/review_findings.py`; a new V-07 demands the before/after `subject_gating_blocks` output for one such plan. E-06 now runs AFTER E-07 so the measurement reflects the closed loop. Deliberately NOT auto-applied: it reports and requires `--apply`, same as the readiness half. |
| PR-003 | HIGH | IN-SCOPE | G. Executability (E-06 names the wrong plans for the case it warns about) | the plan's E-06 and F-6 as authored; measured per-plan open-question state | **F-6 AND E-06 NAME `70pim-wob95` AND `45feg-toh77` AS THE NON-BLOCKING-QUESTION CASES AND MISS `20bon-pen51` AND `52qoz-biz65`.** Measured: open non-blocking questions are `70pim-wob95` OQ-03 and OQ-05, `45feg-toh77` OQ-02, `20bon-pen51` OQ-01, and `52qoz-biz65` OQ-01 and OQ-02, i.e. FOUR plans, not two. E-06 further says `52qoz-biz65` "records no cause for its `no-go` at all", which is wrong twice: it has two open questions AND an unresolved `HIGH` finding (PR-904). An executor following E-06 would expect three refusals and get eight, and would have no reason to trust the rest of the item. | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | F-6 and E-06 corrected to name all four plans with their specific question ids, and the `52qoz-biz65` claim replaced with its measured state (two open questions plus `HIGH` PR-904). E-06 now instructs the executor to re-measure and print the command, rather than trusting any list in the plan, including the corrected one. |
| PR-004 | MEDIUM | IN-SCOPE | D. Anti-regression (a self-review's baseline was asserted, not measured) | the plan's "Required tests / validation" section as authored | **THE SUITE BASELINE WAS COPIED FROM A HANDOFF DOCUMENT RATHER THAN RUN.** The plan cites `5859 passed, 3 skipped, 2 xfailed` and hedges it with "re-measure before relying on it". That figure came from a prior session's notes; nothing in this session ran the suite. A baseline that was never observed is exactly the kind of unverified number this repository's own contract forbids pasting, and the hedge does not repair it because an executor comparing against it would be comparing against fiction. | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | The asserted figure is REMOVED rather than corrected, and replaced with an instruction to establish the baseline by running the bare suite BEFORE any edit and to paste that output as the comparison point. No number is claimed in the plan. |
| PR-005 | MEDIUM | UNDER-SCOPE | B. Security (the verb writes an attestation field, and nothing pins that it cannot be widened) | the plan's E-02 and gate prose | **THE SAFETY PROPERTY IS STATED IN PROSE BUT NOT PINNED BY A TEST.** E-02 and the gate both say the verb may only reach `go-pending-approval` and may never write `go` or mint an absent field, which is the property that makes an agent-runnable readiness writer legitimate at all. But V-02 asks only for four refusals and one permitted case pasted by hand; nothing in the plan requires an assertion that FAILS if a future editor widens the target set. Given the field is read first by the auto-approve predicate, a silent widening is the highest-consequence regression this plan could cause. | C:Low; U:Low; S:High; F:Medium; Overall:Medium | FIXED | E-02's expected outcome now requires a test asserting the write target is exactly `go-pending-approval` for every input, including a case constructed to request `go`, plus an assertion that an absent field is refused rather than minted. V-02 now demands that test's name and its falsification against a deliberately widened copy. |
| PR-006 | MEDIUM | IN-SCOPE | F. KISS (OQ-02 is decided by the plan's own design, not open) | the plan's OQ-02 | **OQ-02 ASKS WHETHER THE RE-CHECK SHOULD RUN AUTOMATICALLY AFTER AN ANSWER, WHICH THE PLAN HAS ALREADY ANSWERED IN ITS OWN GATE.** The gate prose states the verb must not skip the evidence entry and must be explicitly invoked, and E-04 makes dry-run the default precisely so a human sees the computed reasons first. Leaving it as an open question invites an executor to re-litigate a decision the plan's structure depends on, and every open question keeps the plan at `no-go` under the contract's literal wording, which is the pathology this plan exists to reduce. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | OQ-02 resolved in place (recorded as D-1 below) with the basis in the plan's own gate and E-04 default, and the reasoning kept: an automatic write on the answer path would recreate the shape of the original defect, a field written without its conditions checked at the point of writing. |
| PR-007 | LOW | IN-SCOPE | G. Executability (an unused metadata field was written by hand) | the plan's front matter `- From-Backlog: none` | **`- From-Backlog: none` WAS HAND-WRITTEN ON A PLAN THAT GRADUATED FROM NO BACKLOG ITEM.** The field exists to make a backlog-to-plan handoff machine-readable and to carry a release gate; a literal `none` is not a handoff and the repository's setter is the sanctioned way to write it. It is harmless today but it is a hand-written metadata field on a plan whose entire subject is agents hand-writing metadata fields they should compute. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The line is removed. `aw check` reports no `from-backlog-dangling` finding for this plan afterwards, and `aw ipd lint` still conforms. |
| PR-008 | LOW | IN-SCOPE | C. Architecture (a citation pointed at a symbol rather than the line asserted) | the plan's E-01 as authored, citing `plan_readiness.py:425` for three composed predicates | **ONE CITATION NAMED THE FUNCTION'S DEFINITION LINE WHERE THE ASSERTION IS ABOUT ITS BODY.** E-01 cited `:425` (the `def approval_refusals` line) as evidence that all three conditions are "already composed" there; the composition is documented in the docstring at `:433-500` and performed at `:474-530`. Every other citation in the plan verified exact at `path:line`, so this is precision, not a pattern. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Citation narrowed to the docstring's numbered list and the composing body. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should the re-check run automatically after an `/askme` answer records a resolution, or stay an explicitly invoked verb? (plan OQ-02) | STAY EXPLICIT, and OQ-02 is resolved rather than left open. | (a) auto-run on every recorded answer, rejected because writing an attestation as a side effect of answering is the same shape as the defect being fixed: a field written without its conditions checked at the point of writing; (b) auto-run in a dry-run mode that only reports, rejected as strictly weaker than the explicit verb it would duplicate, since the operator must still read and act on the report. | The plan's own gate requires the verb to record computed evidence and E-04 makes dry-run the default so a human sees the reasons before a write; `.aw/system/workflows/askme/askme.md:129-138` scopes that workflow to recording the answer in the owning artifact and explicitly not to moving an artifact through its lifecycle. | yes |
| D-2 | Under the contract's `NO-GO` wording, does a NON-blocking open question keep a plan at `no-go`? (plan OQ-01) | YES, apply the literal wording, and keep OQ-01 open for the maintainer anyway. | (a) read `no-go` as gated on BLOCKING questions only, which would clear three more plans and is the reading that makes the verb look most useful, rejected because it substitutes the reviewer's preference for the contract's words on the exact axis the verb writes; (b) settle it unilaterally as literal and close OQ-01, rejected because the contract also calls `go-pending-approval` the correct state for a plan that "passed review and only awaits approval", and a plan whose sole remainder is a LOW non-blocking question arguably fits that description, so the tension is real and is the maintainer's to resolve. | `.aw/system/workflows/plan-review/plan-review.md:543-545` says "any open question"; `:539-542` describes `go-pending-approval` in terms that a plan with a trivial open question can satisfy. The two readings are both supportable from the same document, which is why this is escalated rather than decided. | yes |
| D-3 | Should closing the stale-finding loop (PR-002) be added to this plan or filed as a successor? | ADD IT HERE, as E-07, with `review_findings.py` added to `Scope-Paths`. | (a) file a successor plan, rejected because five of the eight refusals the plan must explain come from that staleness, so a re-check shipped without it would report a reason the maintainer has already answered and would teach operators to distrust the verb's output on first use; (b) have the re-check silently IGNORE a finding whose escalated question is resolved, rejected outright as fail-open: it would make the verb clear a plan on an inference about someone else's record instead of on that record's own content. | `plan-review.md:335-341` establishes the escalation direction; `review_findings.py:851-853` shows only a `fixed` decision stops blocking; the five affected records still read `OPEN` after their questions were resolved on 2026-09-10. | yes |

### Notes

THE PLAN'S CORE JUDGEMENT SURVIVED REVIEW, and it is worth stating plainly because the two blockers are
loud. Its central design choice, to COMPUTE the readiness from conditions and cap the write at
`go-pending-approval` rather than grant an agent a licence to edit the field, is correct and is the
only shape that does not reintroduce the forgery the repository forbids. Its refusal to re-review the
nine (on measured evidence that the reviews swept complete finding sets) is also correct, and PR-001 does
not disturb it: the finding is that the plan overstated the OUTCOME, not that the remedy is wrong.

WHAT CHANGED IN THE PLAN'S PURPOSE. Before review it read as a verb that unsticks nine plans. After
review it is a verb that removes the STALE component of a refusal so that any REMAINING cause becomes
visible and attributable, which for eight of the nine means the plan stays `no-go` for a reason a human
can now see and act on. That is a smaller claim and a truer one, and it is what E-06's per-plan reason
table now delivers.

FOUR OF THE NINE STRANDED PLANS PREDATE THIS SESSION (`69qiw-huk95`, `91quv-jey52`, `20bon-pen51`, `70pim-wob95`), which is
independent corroboration that the accumulation is structural rather than an artifact of one answering
round.

---
id: 52yut-pap24
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52yut-pap24.jsonl; use `aw show 52yut-pap24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop a completed turn being scored as partial and cascading dependency-blocked across its Set

## Concern

FOUR RUNS IN ONE DAY ENDED `BLOCKED` WITH THEIR WORK FINISHED, COMMITTED, AND THROWN AWAY BY THE SCORING. Measured 2026-09-18 across `run-20260918T045802Z-2547360`, `run-20260918T190723Z-2697256`, `run-20260918T193638Z-2963696` and their repeats: in each case one item was recorded `partial`, every sibling cascaded to `dependency-blocked`, and the orchestrator was deferred. Three INDEPENDENT defects compose to produce it. (1) THE HOST truncates a turn it was asked to run in the foreground, terminating the agent's own command and then reporting `SUCCESS` with exit 0, so the driver accepts a killed turn as a clean one. (2) THE DRIVER, having scored that empty turn `partial`, then spends a defect re-ask that COMPLETES THE ENTIRE JOB and re-collects the finished outcome to the exact path the scorer reads - and never rescores it, so a fully successful turn is recorded `partial` with `last_outcome: null` beside a complete outcome file. (3) A TURN THAT PROVABLY DID NOTHING is treated as a terminal attempt indistinguishable from one that genuinely fell short, so a single such item is allowed to block a whole Set. The dependency cascade itself is CORRECT in every instance and must not be loosened; each defect is a wrong INPUT to a right rule.

## Scope

Orchestrate the FOUR child plans that close these defects, in dependency order, and confirm at the end that the composed behavior actually fixes the measured runs rather than each piece passing in isolation. This plan holds ORCHESTRATION ONLY: every deliverable belongs to a child (`87rot-woq37` the rescoring, `16dat-zez82` the host-truncation signal, `86cun-tej34` the zero-work retry, `57cab-zaq25` the composed proof and the predicate-unweakened pins), and this file contributes no code, no test, and no record of its own. EXCLUDES loosening any dependency, success-bar, or orchestrator-retirement predicate, in every child without exception.

## Goal

Make a run's recorded outcome match what actually happened, so that finished work is never discarded as
`partial` and a single wasted turn never blocks three siblings. The Set is done when the two measured
failure shapes cannot reproduce and the composed behavior is demonstrated end to end, not merely
unit-tested in three parts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: sequence the Set and prove it composed

- [ ] E-01 CONFIRM 87rot-woq37 REACHED executed
  - Depends on: none
  - Expected outcome: 87rot-woq37 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 01 rescores disposition from re-collected outcome after defect re-ask. Independent of 16dat-zez82.

- [ ] E-02 CONFIRM 16dat-zez82 REACHED executed
  - Depends on: none
  - Expected outcome: 16dat-zez82 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 02 records host-truncated agy turn as truncated instead of accepting exit 0. Independent of 87rot-woq37.

- [ ] E-03 CONFIRM 86cun-tej34 REACHED executed
  - Depends on: E-02
  - Expected outcome: 86cun-tej34 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 03 retries turn that provably attempted nothing; consumes 16dat-zez82 signal.

- [ ] E-04 CONFIRM 57cab-zaq25 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: 57cab-zaq25 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 04 proves composed reaskscore fix against both measured shapes and collision case.

- [ ] E-05 CONFIRM 62pih-vor50 REACHED executed
  - Depends on: E-04
  - Expected outcome: 62pih-vor50 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 05 receipt-checks 57cab-zaq25 evidence and transitions both source backlog items honestly.

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
| --- | --- | --- | --- | --- |
| 01 | `87rot-woq37` | `20260919-reaskscore-01-87rot-woq37-rescore-the-disposition-after-a-defect-re-ask-whose-recollec.ipd.md` | Rescores the disposition from the re-collected outcome after a defect re-ask, monotonically (improvements only), before the integration gate reads it. Fixes the measured `partial`-with-`executed`-outcome. | none |
| 02 | `16dat-zez82` | `20260919-reaskscore-02-16dat-zez82-record-a-host-truncated-agy-turn-as-truncated-instead-of-acc.ipd.md` | Observes the agy host's own truncation lines on the stream the driver already reads, and records a truncated turn durably instead of accepting exit 0 as a clean finish. Produces the signal only. | none |
| 03 | `86cun-tej34` | `20260919-reaskscore-03-86cun-tej34-retry-a-turn-that-provably-attempted-nothing-instead-of-bloc.ipd.md` | Adds a narrow, fail-closed "provably attempted nothing" predicate and re-queues such an item once within the existing retry budget instead of recording a terminal `partial`. Consumes `16dat-zez82`'s signal. | `executed:16dat-zez82` |
| 04 | `57cab-zaq25` | `20260919-reaskscore-04-57cab-zaq25-prove-the-composed-reaskscore-fix-against-both-measured-shap.ipd.md` | OWNS THE VERIFICATION E-02 AND E-03 DESCRIBE, so it is performed and verified by an agent turn instead of being retired unperformed. Pins the five shared constants byte-identical and the cross-host/AST pins unweakened on the merged result; reconstructs SHAPE A and SHAPE B end to end; proves the truncated-and-rescued collision is rescored without being retried and that the predicate ordering guarantees it. Adds tests and evidence only, no product change. | `executed:87rot-woq37`, `executed:16dat-zez82`, `executed:86cun-tej34` |
| 05 | `62pih-vor50` | `20260921-reaskscore-05-62pih-vor50-close-the-reaskscore-set-receipt-check-57cab-zaq25-and-transition.ipd.md` | ACCEPT: performs this orchestrator's E-02 and E-03 as a real agent turn. Receipt-checks `57cab-zaq25`'s `V-01`..`V-04` for ACTUAL pasted evidence, then transitions both source backlog items honestly: `61buz-qew94` to `done` via a CITED-EVIDENCE route that preserves its `Blocks-Release: next` rather than clearing it, and `16sar-ref44` to `graduated` (NOT `done`, only item B is implemented) with its gate intact. E-01 is deliberately NOT lifted: dispatch ordering is the runner's act by construction. Added 2026-09-22 after the coverage gate refused a run naming `52yut-pap24` as carrying work no child covers. | `executed:57cab-zaq25` |

## Completion criteria (the whole Set is done only when)

- All FOUR children are `executed`, each having satisfied its own `V-*` items with concrete pasted evidence.
- The two measured failure shapes are reconstructed and shown not to reproduce, and the collision case is proven ordered rather than accidental: OWNED BY `57cab-zaq25` (its E-03/E-04), confirmed here by E-02.
- No shared predicate was weakened: OWNED BY `57cab-zaq25` (its E-01/E-02), confirmed here by E-02.
- The bare `python3 -m pytest` suite passes on the merged result, with the actual summary line pasted.
- The two source backlog items are transitioned honestly (E-03): `61buz-qew94` may close once its defect is fixed and validated; `16sar-ref44` must be `graduated`, NOT `done`, because only its item B is implemented and it carries `Blocks-Release: next`.

## Cross-IPD validation

- NO CHILD LOOSENED A PREDICATE. This is the Set's central safety property: all four measured cascades were correct, so any widening of a success bar would trade a visible defect for an invisible one. OWNED BY `57cab-zaq25` E-01/E-02; this plan's E-02 confirms the evidence exists.
- THE TWO FIXES DO NOT COLLIDE. `87rot-woq37` rescues a turn whose work EXISTS; `86cun-tej34` re-dispatches a turn whose work DOES NOT. Those conditions are mutually exclusive by construction (`86cun-tej34`'s conjunction requires no outcome file, no commit, unchanged head, clean tree, all of which a rescued turn violates), but the Set must DEMONSTRATE the exclusivity rather than assume it, because the cost of getting it wrong is re-dispatching completed committed work. OWNED BY `57cab-zaq25` E-04.
- THE ORDERING WITHIN THE TURN IS CONSISTENT ACROSS CHILDREN. `87rot-woq37` inserts its rescore between the defect record and the integration gate; `86cun-tej34` requeues before the cascade observes a terminal status; `16dat-zez82` records at the stdout seam and changes no disposition. Confirm on the merged result that these three insertions did not reorder each other, and that the AST ordering pins in `tests/test_rununify_execute_item_gates.py` pass unweakened.
- NO CHILD EDITED A SPEC. Each child deliberately declares no `.spec.md` path and each records its candidate amendment as a non-blocking open question (`87rot-woq37` OQ-01 on `50wuq-buw14` R2.1, `16dat-zez82` OQ-02 on `50wuq-buw14` R4, `86cun-tej34` OQ-01 on `76hik-sih74` 5.5). Confirm none was edited anyway, since an undeclared spec edit is reported by the runner's own scope reconciliation.

## Deferred / out of scope (with reason)

- THE ORCHESTRATOR RETIREMENT BAR IS NOT WIDENED. `runner_shared.SET_RETIREMENT_DONE_STATUS` is `executed` alone, and its own comment says in terms that it is "DELIBERATELY NOT `EXECUTION_SUCCESS_STATES`"; it is governed by spec `95mon-hep29`. So a rescued item that reaches `substantially-complete` unblocks its SIBLINGS but leaves the parent stranded rather than retired; retirement follows normally once the item reaches `executed` through the finalize path `87rot-woq37` re-opens. Changing that bar inside a defect-fix Set would be an unreviewed contract change.
  - Carrier-Declined: Nothing to carry: the retirement bar is spec `95mon-hep29`'s reasoned contract and is not defective. A rescued item that reaches `executed` through the re-opened finalize path retires its parent normally, so no future act is pending.
- TELLING THE AGENT ITS REMAINING TURN BUDGET (`16sar-ref44` item A) is left undone, with the consequence stated: `16sar-ref44` is therefore `graduated`, not closed. It is a prompt change with its own regression surface, and per `16dat-zez82`'s finding F-1 the agent was not the one choosing to stop, so it no longer addresses the measured cause.
  - Carrier: 16sar-ref44
- PREVENTING THE HOST FROM BACKGROUNDING A FOREGROUND COMMAND is out of reach and is `16dat-zez82` OQ-03. It is upstream behavior this repository does not control and cannot test; the retry in `86cun-tej34` is the compensating control.
  - Carrier: 86cun-tej34
- NO SPEC IS AMENDED BY THIS SET. Three candidate amendments are recorded as non-blocking open questions on the children for a reviewer to authorize deliberately, rather than being taken silently inside a defect fix.
  - Carrier-Declined: EACH AMENDMENT IS ALREADY CARRIED BY THE CHILD THAT RAISED IT, as that plan's own recorded open question with the wording it would use (`87rot-woq37` OQ-01, `16dat-zez82` OQ-02, `86cun-tej34` OQ-01), so the obligation has a home and a self-carrier here would only duplicate it. A SELF-CARRIER WAS REMOVED HERE DELIBERATELY at review: `- Carrier: 52yut-pap24` on this plan resolves while the plan is pending and goes TERMINAL the moment the plan reaches `executed`, at which point `check.ipd-uncarried-obligation` reports it as resolving "only to a terminal/hidden artifact; nothing revisits it". Since this plan is dated on or after the carrier cutover `20260919`, that finding is `error` severity and it is evaluated at the `pre-transition` checkpoint, so a self-carrier would refuse this plan's own finalize. Measured at review by substituting an `executed` status for `52yut-pap24` in the carrier index: 2 obligations flipped from legitimate to failing.

## Scope check

- Over-scope: none. This plan declares only its own file and contributes no product change; every deliverable is owned by a child.
- Under-scope: the orchestrator retirement bar, `16sar-ref44` item A, the host's own backgrounding behavior, and the three spec amendments, each excluded above with a reason. A reviewer should confirm these exclusions rather than assume them.

## Required tests / validation

Each child carries its own `V-*` items and its own evidence obligations; this plan does not restate them.
At the Set level, the bare `python3 -m pytest` suite must pass on the MERGED result (not merely per lane),
with the actual summary line pasted. The two reconstructions and the collision case are OWNED BY `57cab-zaq25`
(its E-03/E-04) and are confirmed here by E-02 reading `57cab-zaq25`'s pasted evidence, never re-performed.
Reconstructions must be built in `tmp_path`: the measured runs live under `.aw/records/runs/`, which is
gitignored and absent in CI, so a test reading it would pass locally and fail everywhere else.

## Open questions

### OQ-01: Should the three spec amendments the children identified be made in a follow-on plan?

- Blocking: no
- Status: open
- Owner: reviewer
- Resolution or deferral rationale: NON-BLOCKING because all four children are conforming under the specs as they stand, and each raising child records its candidate amendment with the wording it would use (`87rot-woq37` OQ-01: generalize `50wuq-buw14` R2.1 from "collect before scoring" to "score from the latest successful collection"; `16dat-zez82` OQ-02: state in `50wuq-buw14` R4 that the driver must record a host-initiated termination; `86cun-tej34` OQ-01: name the zero-work class explicitly in `76hik-sih74` 5.5's retryable list). Deliberately not bundled into this Set: amending an approved spec changes the contract every other plan is reviewed against, which is the highest-leverage change a run can make and should be authorized on its own merits rather than carried along by a defect fix. If the reviewer wants them, one follow-on plan declaring the two spec files is the cheapest route.
- Carrier-Declined: Each amendment is carried by the child that raised it, as that plan's own open question; this question merely ASKS whether the reviewer wants them bundled, and the answer costs a reviewer sentence rather than a future act. A self-carrier (`- Carrier: 52yut-pap24`) was removed here for the same measured reason recorded on the spec row in Deferred: it resolves today and goes terminal at this plan's own finalize, where the post-cutover `error` tier would refuse the transition.

### OQ-02: Should E-03's two backlog transitions be a fifth child, given a runner retirement performs no parent item?

- Blocking: no
- Status: open
- Owner: reviewer
- Resolution or deferral rationale: NON-BLOCKING because the act is small, the risk is bounded, and BOTH routes are safe once stated. The problem is structural rather than hypothetical: when `aw oc run` / `aw agy run` retires this orchestrator it skips the pre-transition E/V checkpoint by design (`ipd_lifecycle.ROLLUP_OMITTED_GATES['pre-transition-ev-checkpoint']`), so E-03's checkbox is reported complete having been performed by nobody, and the two backlog items would silently keep their pre-Set statuses while the parent claims otherwise. That is the same class of loss the orchestrator coverage gate exists to catch, and the gate does not catch this one, because the work IS declared on the parent rather than merely unowned. Three shapes are available and the reviewer should pick one: (a) LEAVE IT HERE with the gate paragraph's explicit warning that an operator must perform E-03 by hand after a runner retirement, which is what this plan now does and which costs one manual step; (b) AUTHOR A FIFTH CHILD owning the two `aw backlog set` calls, which makes the act agent-performed and gated but spends a whole turn on two commands; (c) MOVE the transitions onto `57cab-zaq25`, which already runs last and already has a turn, at the cost of mixing record-keeping into a plan whose Scope says "tests and evidence only". The recommendation is (c) if the reviewer wants it gated and (a) otherwise; it is recorded rather than chosen because it trades ceremony against safety and that is a maintainer judgement.
- Carrier-Declined: The obligation is DISCHARGED BY THIS PLAN'S OWN GATE, which now states the manual step an operator must take after a runner retirement, so nothing is pending on a future artifact. Should the reviewer prefer shape (b) or (c), that is a new plan or an edit to `57cab-zaq25` made at that point, not an obligation this plan hands off.

### OQ-03: `86cun-tej34` bounds its retry by a budget nothing consumes; does it gain `executed:71kiv-tin73`, or count attempts itself?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-005
- Resolution or deferral rationale: RESOLVED 2026-09-19 FROM THE REPOSITORY, NOT BY ASKING: SHAPE (b) IS ALREADY CHOSEN, IMPLEMENTED IN THE PLAN TEXT, AND CORRECT, so there was nothing left for a maintainer to decide. BOTH PREMISES OF THIS QUESTION EXPIRED BETWEEN THE TWO REVIEWS, and the timestamps are what make that verifiable rather than asserted: this parent was reviewed at HEAD `24a3c262` and its lane merged at `249e6a8d` 12:53, while `86cun-tej34`'s own round 1 landed at `27d399ed` 13:35, FORTY-TWO MINUTES LATER. So this question describes a version of `86cun-tej34` that no longer exists.
  PREMISE 1, THAT `86cun-tej34` E-04 HAS NO EXECUTABLE FORM: FALSE AT HEAD. Measured by reading E-04 at both commits. At `24a3c262` it said "Use the run's already-resolved value ... and introduce NO second retry knob", with `grep -c integration_attempts` = 0, which is exactly the unbuildable instruction this question reports. At HEAD that wording is GONE and `grep -c integration_attempts` = 7: E-04 now says "COUNT IT ON THE ITEM, MIRRORING THE SHIPPED PRECEDENT, and do NOT reach for `plan_retry`", names the per-item key, and explains that this needs no ledger and adds no knob. `86cun-tej34`'s own review recorded the same correction as its item (3). THAT IS SHAPE (b), already taken.
  PREMISE 2, THAT `71kiv-tin73`'s SUBSTRATE QUESTION IS STILL OPEN: FALSE, AND IT WAS ALREADY FALSE WHEN THIS QUESTION WAS WRITTEN. `71kiv-tin73` OQ-03 reads `- Status: resolved` at HEAD AND at `24a3c262`, the parent's own review commit: the maintainer settled it on 2026-09-10 by choosing option (b), spend the budget in the drivers' own `state.json`/`events.jsonl` substrate, reusing the shipped helpers' SEMANTICS without calling the ledger-bound functions. So shape (a)'s stated cost (inheriting an open blocker) never applied, and the maintainer's 2026-09-10 ruling and `86cun-tej34`'s 13:35 correction are THE SAME ANSWER reached independently: count in the drivers' own state, not in a ledger.
  THE UNDERLYING CODE FACT IS CONFIRMED UNCHANGED, because it is the one thing here that was true and must not be silently dropped. Re-measured at HEAD: `grep` for `options.*retry_budget`, `get("retry_budget")` and `["retry_budget"]` across `agent_workflows/` still returns NOTHING, `plan_retry`/`retry_budget_remaining` still have zero callers outside `run_recovery.py`, `run_engine`/`RunEngine` appear 0 times in both drivers, and 0 of 214 run directories contain a `ledger.jsonl`. So the budget genuinely has no spend counter, and `71kiv-tin73` genuinely still owns wiring one generally. What is false is only the INFERENCE that this leaves `86cun-tej34` unexecutable: the precedent it now copies is shipped and verified present (`runner_shared` reads `int(options.get("integration_retry_limit", DEFAULT_INTEGRATION_RETRY_LIMIT))`, computes `attempts_used = int(item.get("integration_attempts", 0)) + 1`, and writes it back onto the item), and a second per-item counter for a different failure class is what `integration_attempts` already is.
  NO EDIT TO `86cun-tej34` IS NEEDED and none was made: it is `Readiness: go-pending-approval` with no gating finding, its OQ-04 already records the `71kiv-tin73` relationship and the non-collision argument, and adding an `executed:71kiv-tin73` edge now would block a ready plan on a PREFERENCE - the same reasoning by which `71kiv-tin73`'s own OQ-01 deliberately declined a hard edge. THE ONE RESIDUAL, recorded so it is not lost: if `71kiv-tin73` later routes all retries through `plan_retry`, the zero-work tally should be migrated or deliberately kept as the zero-work-specific counter; that is `86cun-tej34` OQ-04's non-blocking residual question and needs no action now.
  ORIGINAL FINDING, PRESERVED BECAUSE IT WAS RIGHT WHEN WRITTEN: BLOCKING, because the answer decides whether a child of this Set is executable at all and the repository cannot supply it. RAISED AT REVIEW AS A CROSS-PLAN FINDING the parent must surface. MEASURED: `--retry-budget` is parsed, range-validated through `run_recovery.validate_retry_budget`, and frozen into run options, and the frozen value IS READ BACK BY NOTHING. Searching `agent_workflows/` for `options.*retry_budget`, `get("retry_budget")` and `["retry_budget"]` returns no match, and `run_recovery.plan_retry` / `retry_budget_remaining` have zero callers outside their own module. The contrast that proves the absence is real rather than a search artifact: the sibling knob IS read back, as `int(options.get("integration_retry_limit", ...))` in `runner_shared`. So `86cun-tej34` E-04's instruction to re-queue "bounded by the existing retry budget", to "use the run's already-resolved value" and to "introduce NO second retry knob" has no executable form today: its executor finds nothing to spend and must either BUILD the consumption path or ADD the knob the item forbids. Building it is `71kiv-tin73`'s declared scope (`approved`, `Blocks-Release: next`, sharing three of `86cun-tej34`'s four `Scope-Paths`), and `71kiv-tin73`'s own review escalated an unresolved BLOCKER that its helpers require a `RunEngine` over a `ledger.jsonl` no driver run writes, so the substrate question is open there too. Neither plan cites the other. NON-BLOCKING for THIS plan because the parent contributes no code and the defect is `86cun-tej34`'s; it is recorded here because the parent sequences the Set and an executor reaching `86cun-tej34` would otherwise discover it mid-turn. THE THREE SHAPES: (a) give `86cun-tej34` an `executed:71kiv-tin73` edge, honest but it inherits `71kiv-tin73`'s open BLOCKER and may stall the Set; (b) let `86cun-tej34` count zero-work attempts on the item itself, bounded by a re-read of the frozen value, which contradicts its own no-second-counter instruction and spec `76hik-sih74` 5.5's precedence and so needs the maintainer's authorization; (c) narrow `86cun-tej34` to the PREDICATE plus the event and leave the re-queue to `71kiv-tin73`, which keeps both plans conforming at the cost of not closing the measured cascade until `71kiv-tin73` lands. Not resolved by this review: `86cun-tej34` and `71kiv-tin73` are outside its ledger, and choosing between (a), (b) and (c) is a sequencing and risk decision the maintainer owns. THIS QUESTION HOLDS THE SET: it is `- Blocking: yes`, so `aw ipd lint` refuses this plan at every checkpoint until it is answered, which is the intended effect. Answering it costs one sentence naming (a), (b) or (c); executing `86cun-tej34` without an answer costs a turn that discovers the gap mid-flight.
- Carrier: 86cun-tej34

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste `87rot-woq37`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `16dat-zez82`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `86cun-tej34`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `57cab-zaq25`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `62pih-vor50`'s `- Status:` line read from its file showing `executed`. Quote from `57cab-zaq25`'s executed plan file its `V-01`..`V-04` observed evidence blocks and paste `git diff` showing `61buz-qew94` and `16sar-ref44` transitions.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This Set is release-blocking (`Blocks-Release: next`, inherited from backlog `61buz-qew94` per the
every-live-bug-gates-the-release rule) and must not be executed before explicit human approval, which
`- Status:` records and which no agent may write on the maintainer's behalf.

THIS IS AN ORCHESTRATOR AND HOLDS NO PRODUCT WORK OF ITS OWN. Its three items are sequencing (E-01), a
receipt check over `57cab-zaq25`'s evidence (E-02), and the Set-level backlog transitions (E-03); every
product deliverable belongs to a child. If an executor finds itself needing to make a product change
here, that is a missing child and must be authored as one, not parked on this plan, because a runner
retiring this plan SKIPS the pre-transition E/V checkpoint
(`ipd_lifecycle.ROLLUP_OMITTED_GATES['pre-transition-ev-checkpoint']`) on the premise that a parent's
items are performed by nobody.

READ THAT CONSEQUENCE PRECISELY, because it bears on E-03 and was corrected at review. The coverage gate
refused this Set once already for exactly this reason and `57cab-zaq25` was authored in response. E-02 and
E-03 as they now stand are still items NO AGENT PERFORMS when a runner retires this plan: a rollup
retirement performs every gate in `ROLLUP_SHARED_GATES` and skips the E/V checkpoint, so their checkboxes
would be reported complete unperformed. E-02 is acceptable in that light because it is a pure receipt
check whose underlying work `57cab-zaq25` already performed and evidenced under its own gate, so nothing is
lost if the receipt check itself is skipped. E-03 IS NOT in that category: a backlog transition is a real
act with a real gate. SO AN OPERATOR RETIRING THIS PLAN THROUGH A RUNNER MUST PERFORM E-03 BY HAND (two
`aw backlog set` calls) OR CONFIRM IT WAS ALREADY DONE, and must not read a retired parent as evidence
that the two items were transitioned. That is recorded as OQ-02 for the reviewer to settle rather than
resolved here, because the alternative (a fifth child owning two `aw backlog set` calls) may be more
ceremony than the act deserves and that is the maintainer's call.

EXECUTION CONTRACT (applies to every child). Commit only the files the executing plan changed,
path-scoped (`git commit -m msg -- <path>`), never `git add -A`/`-a`/bare, and never push. Before every
commit run `git diff --cached --name-only` and `git restore --staged` anything not yours: this is a
SHARED CHECKOUT with concurrent workers, and a failed pre-commit hook can leave paths in the index you
never staged, so re-verify after any failed attempt. Prefer `aw commit <plan> -- <paths>`. When reporting
tests passed, paste the ACTUAL bare `python3 -m pytest` output; do not add `-n0`, a second `-q`, or
`-p no:randomly`.

POST-GATE LIFECYCLE MOVE. Do not report the Set complete or move this plan to
`.aw/records/plans/executed/` until every child is `executed`, `aw ipd lint --phase pre-transition`
reports conforming, and every `V-*` above carries concrete pasted evidence. On closing the source items:
`61buz-qew94` may close once its defect is fixed and validated; `16sar-ref44` must be set `graduated`, not `done`,
and its `Blocks-Release` must not be cleared.

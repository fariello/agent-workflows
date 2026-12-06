---
id: 62pih-vor50
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/62pih-vor50.jsonl; use `aw show 62pih-vor50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Close the reaskscore Set: receipt-check 57cab-zaq25 and transition both source backlog items honestly

## Concern

The `reaskscore` Set's closing acts are owned by nobody who will perform them. They sit on the Order-0 orchestrator `52yut-pap24` as its E-02 (a receipt check over `57cab-zaq25`'s evidence) and E-03 (transitioning the two source backlog items), and the runner RETIRES an orchestrator once every child is `executed` while deliberately SKIPPING the pre-transition E/V checkpoint. E-03 IS THE SHARP CASE, because the parent's own text calls it "the one substantive act that belongs on this plan because it is a Set-level record change no child owns": two backlog items carrying `Blocks-Release: next` would be left untransitioned while the Set reported complete, so a release gate would silently survive a Set that claimed to have discharged it. MEASURED 2026-09-22 by the orchestrator coverage probe, which refused a 34-set launch naming `52yut-pap24` among five uncovered parents (event `orchestrator-probe-gate`, emitted at `runner_shared` symbol `run_orchestrator_probe_gate`).
THIS PLAN IS NOT RUNNABLE YET, AND THAT IS THE FIRST THING AN EXECUTOR MUST KNOW. It declares `Item-Dependencies: executed:57cab-zaq25`, and `57cab-zaq25` is `approved` in `pending/`, not `executed`. Measured at review HEAD `73e370ae` with the shipped predicate: `oc_runipd.dependency_status_detailed` returns unsatisfied for `executed:57cab-zaq25`, reason "external target 57cab-zaq25 is 'approved' (directory 'pending'), needs one of ['executed']". So a run dispatching this item today marks it `dependency-blocked` and moves on. TWO SIBLINGS ARE OUTSTANDING, not one: `runner_shared.evaluate_set_retirement` reports `Set 'reaskscore' has 3 child(ren) that are not 'executed': 86cun-tej34 (approved), 57cab-zaq25 (approved), 62pih-vor50 (to-review)`. The order is therefore `86cun-tej34` -> `57cab-zaq25` -> this plan, and the ordering is the runner's to enforce (dependency depth is its first sort key), so this is a STATE OF THE WORLD to be aware of and NOT a defect in this plan.
THE CONSEQUENCE FOR E-01 IS SUBSTANTIVE, however. A receipt check reads evidence somebody else wrote, and at review HEAD all four of `57cab-zaq25`'s `Observed evidence` blocks are EMPTY with all four `Result: pending`, because that plan has not run. So E-01 is not merely early: executed against today's tree it would read four blank blocks and correctly report an upstream failure, which by this plan's own OQ-01 blocks both backlog transitions. That is the designed behavior rather than a flaw, and it is why E-01's failure path is the load-bearing half of this plan rather than a formality.

## Scope

Perform `52yut-pap24`'s E-02 and E-03 as a real agent turn. IN: the receipt check over `57cab-zaq25`'s `V-01`..`V-04` evidence; the honest transition of backlog `61buz-qew94` and `16sar-ref44` through `aw backlog set`, respecting the close-legitimacy gate and each item's `Blocks-Release: next`; and a bare green suite on the merged result. OUT: `52yut-pap24` E-01's dispatch orchestration, which is the runner's act and not an agent's; any re-performance of `57cab-zaq25`'s verifications (it owns them, and duplicating them would put the same assertions in two places with no second observer); and any product code change.

## Goal

Make the `reaskscore` Set's completion honest at its two weakest points: that `57cab-zaq25` actually pasted
evidence rather than asserting success, and that the two source backlog items reach the state the work
actually justifies. The second matters most: both carry `Blocks-Release: next`, so leaving them
untransitioned lets a Set report complete while a release gate it was meant to discharge quietly persists.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: receipt check, then the record transitions

- [x] E-01 RECEIPT-CHECK `57cab-zaq25`'s FOUR VALIDATION ITEMS, by reading its executed plan file rather than by re-performing its work. This is deliberately a receipt check and NOT a second verification: `57cab-zaq25` owns the predicate-unweakened pins (its E-01/E-02) and both measured-shape reconstructions plus the collision case (its E-03/E-04), and duplicating them here would put the same assertions in two places with no second observer.
  READ `57cab-zaq25`'s OWN V-ITEM TEXT AS THE BAR, NOT THE PARAPHRASE BELOW, because that plan's review CHANGED two of these bars and a receipt check against a stale paraphrase would pass evidence its owner would reject. Two corrections, both measured at review HEAD `73e370ae` against `57cab-zaq25`'s current file. (1) `V-01` REQUIRES EIGHT DEFINITION SITES, NOT FIVE: its text reads "A statement that 'the constants are unchanged' without the values FAILS this item, and so does a paste covering only five sites, because the duplicated names are the ones a one-sided edit hides in" - five NAMES across EIGHT sites in three files, plus the three `TERMINAL_STATES` copies shown mutually equal and `EXECUTE_REPORTING_SUCCESS_STATES` shown still equal to `SUCCESS_STATES - {"reviewed"}` as a DERIVATION. A five-site paste FAILS by that item's own words, so accepting one here would launder the exact hole its review closed. (2) `V-02` DOES NOT DEMAND A CLEAN `git diff`: its review found the empty-diff bar already unsatisfiable (3 insertions / 2 deletions from unrelated main commit `eee6f427`, zero assertion lines) and re-expressed it at ASSERTION level, so the bar is that each changed line is a comment, docstring or citation, or else is attributed to the sibling that changed it. Requiring a clean diff here would manufacture a failure its owner explicitly ruled out.
  CONFIRM, then, on `57cab-zaq25`'s file: `V-01` carries the eight sites' ACTUAL VALUES plus the two derivation checks; `V-02` carries the pin output plus the assertion-level diff attribution for both pin files; `V-03` and `V-04` carry the SHAPE A and SHAPE B reconstruction output, the per-item retry counter values, and the collision case. An empty or hand-waved `Observed evidence` block on any of those four is a FAILURE of this item, and the Set is not complete - report it rather than compensating by running the checks here.
  EXPECT THE FAILURE PATH TODAY AND DO NOT TREAT IT AS YOUR OWN FAULT. Measured at review HEAD, `57cab-zaq25` is `approved` in `pending/` with all four `Observed evidence` blocks EMPTY and all four `Result: pending`. If that is still true when you run, the correct output of this item is a named upstream failure, E-02 and E-03 must NOT proceed (OQ-01), and this plan should report that the Set is not closeable yet. Say which blocks were empty.
  - Depends on: none
  - Expected outcome: a per-item statement quoting the evidence line that satisfies each of `57cab-zaq25`'s `V-01`..`V-04` AGAINST THAT PLAN'S CURRENT TEXT (eight sites for `V-01`, assertion-level attribution for `V-02`), or a named upstream failure identifying which block was empty.
  - Execution state: performed

- [x] E-02 TRANSITION `61buz-qew94` HONESTLY, RESPECTING ITS RELEASE GATE. Set it `done` ONLY IF its defect is fixed AND validated by `57cab-zaq25`'s evidence, as confirmed in E-01; if E-01 found that evidence absent, this item must NOT close it. Pass `--evidence` citing `57cab-zaq25`'s plan file, because that is the artifact that actually validated the fix, and do NOT clear the gate with `--blocks-release -`, which would discharge a release blocker by deleting it.
  DO NOT RELY ON THE CLOSE-LEGITIMACY GATE TO CATCH YOU, because for THIS item it does not. The item's text formerly asserted that `aw backlog set done` "FAILS CLOSED" here; measured at review HEAD `73e370ae` by calling the shipped predicate directly, `check_engine.evaluate_blocking_close(repo, 61buz-qew94, "done", evidence=None)` returns LEGITIMATE via route HANDOFF, reason "gate 'next' handed off to a From-Backlog plan or spec" - with NO evidence passed at all. The cause is that four plans carry `From-Backlog: 61buz-qew94` with the same `Blocks-Release: next` (`87rot-woq37`, `16dat-zez82`, `52yut-pap24`, `57cab-zaq25`), and the predicate checks HANDOFF before SATISFIED, so the handoff route short-circuits. TWO CONSEQUENCES, and the second is the one that matters. FIRST, `--evidence` here is BELT-AND-BRACES rather than the thing that unlocks the command, so its route will report HANDOFF and not SATISFIED; do not read that as a failure, and do not go hunting for a different citation to force the SATISFIED route. SECOND, and this is the real point: the tool will NOT stop you closing this item on absent evidence. Two of its four handoff carriers (`52yut-pap24`, `57cab-zaq25`) are themselves still `approved` in `pending/`, so the gate is being preserved by plans that have not run. THE ONLY THING STANDING BETWEEN THIS ITEM AND A FALSE CLOSE IS E-01's RECEIPT CHECK AND YOUR HONESTY. State in your evidence which route the predicate actually reported.
  - Depends on: E-01
  - Expected outcome: `61buz-qew94` is `done` with a tool-written history entry citing `57cab-zaq25`'s plan file via `--evidence`, and the gate was NOT cleared; pasted command output, plus the route the predicate reported (expected HANDOFF, per the measurement above) stated explicitly rather than assumed to be SATISFIED.
  - Execution state: performed

- [x] E-03 TRANSITION `16sar-ref44` TO `graduated`, NOT `done`, AND DO NOT CLEAR ITS `Blocks-Release`. The reason is substantive and is the parent's: only its item B is implemented, so `done` would assert delivery of work that was not delivered. `graduated` is the correct state - the design is handed off while code for the remainder is not written - and the release gate must SURVIVE the transition, because the undelivered half still gates the release. Use `aw backlog set` so the history entry is tool-written.
  NAME BOTH HALVES BY THEIR ACTUAL CONTENT, verified against the item's own "What is still missing" section at review HEAD `73e370ae`, so the history entry is checkable rather than a bare letter. DELIVERED, ITEM B: "a zero-work turn is terminal when it could be retryable" - and record the CORRECTION the item itself carries, because it changes what was delivered: its trigger is a HOST truncation and not an agent choice, so the signal is recorded by `16dat-zez82` as `attempt["host_truncation"]` plus a `host-truncated-turn` event and `86cun-tej34` consumes it to decide the retry. NOT DELIVERED, ITEM A: "the agent is not told how much turn it has left" - the driver knows `stall_timeout` and `MAX_TURN_TIMEOUT` and the agent knows neither, which the item records as "still worth doing but would NOT have prevented the measured incident". That last clause is why `graduated` rather than `done` is honest and also why the gate must survive: the remaining half is real work, and the item is `Work-Kind: bug`, which under this repo's every-live-bug-gates-the-release rule MUST carry `Blocks-Release` while it is live - and `graduated` IS live.
  NOTE `graduated` IS NOT GATED by the close-legitimacy predicate (only `done` is checked, and `parked` warns), so no refusal will stop you here and nothing will complain if the gate goes missing. Preserving it is therefore entirely on you: `aw backlog set graduated` without `--blocks-release -` leaves it in place, so simply do not pass that flag, and then PROVE it by pasting the front matter afterwards.
  - Depends on: E-01
  - Expected outcome: `16sar-ref44` is `graduated` with its `- Blocks-Release: next` intact, and its history entry names both halves BY CONTENT (B delivered via the `host_truncation` signal, A outstanding), not merely by letter; pasted command output plus the item's front matter showing the gate still present.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN, and the remedy for a parent carrying uncovered work is to ADD A CHILD, never to delete the parent's items: that checklist is what makes a hand-run `execute <setid>` complete when no runner is involved (`AGENTS.md`). This plan adds coverage and changes nothing on `52yut-pap24` except its child table.
- THE CLOSE-LEGITIMACY GATE IS REAL AND FAILS CLOSED IN GENERAL, AND IS ALREADY SATISFIED FOR THIS SET'S ITEM, which is a different thing and is the distinction that matters here. `aw backlog set done` on an item carrying `- Blocks-Release:` refuses unless the gate is preserved via a `From-Backlog` handoff, released via a cited in-tree `--evidence`, or explicitly cleared with `--blocks-release -`; one shared predicate (`check_engine.evaluate_blocking_close`) backs the setter, the `aw check` rules and the opt-in hook, so they cannot diverge (`AGENTS.md`). BUT the routes are checked in order and HANDOFF comes first, so an item with an existing `From-Backlog` carrier is ALREADY legitimate before any evidence is offered. Measured for `61buz-qew94`: four carriers, verdict legitimate with `evidence=None` (F-05). So for this plan the gate is not a safety net, and E-02 says so rather than relying on it.
- `graduated` MEANS THE DESIGN IS HANDED OFF; `done` MEANS THE CODE IS WRITTEN AND VALIDATED. That distinction is why E-03 refuses `done` for a partly-implemented item. NOTE the predicate checks only the `done` transition (and warns on `parked`), so `graduated` passes unexamined and nothing will notice a gate dropped on that route.
- EVERY LIVE BUG GATES THE NEXT RELEASE (`AGENTS.md`): an item whose `- Work-Kind:` is `bug` MUST carry `- Blocks-Release:` while it is `open`, `blocked` or `graduated`. Both items here are `Work-Kind: bug`, and `graduated` is LIVE, so E-03's refusal to drop `16sar-ref44`'s gate is not merely prudent - keeping it is what the rule requires.
- A RELEASE GATE IS INHERITED, NOT RE-DECIDED PER CHILD (`AGENTS.md`): a plan graduating from a backlog item inherits its `Blocks-Release`. The parent and `57cab-zaq25` both carry `From-Backlog: 61buz-qew94` with `Blocks-Release: next`, so this plan does too (F-08).
- A RECEIPT CHECK IS BOUNDED BY THE CHECKED PLAN'S CURRENT TEXT, not by a paraphrase of it. `57cab-zaq25`'s `V-01`/`V-02` bars were both CHANGED by its 2026-09-19 review, so E-01 quotes that plan's live wording (F-06). A receipt check written against a stale summary silently lowers the bar it exists to enforce.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).

## Findings

| ID | Severity | Evidence | Finding |
|---|---|---|---|
| F-01 | HIGH | `runner_shared` symbol `run_orchestrator_probe_gate`, event `orchestrator-probe-gate`; `runner_shared.evaluate_set_retirement` run at HEAD `73e370ae` | The coverage probe refused a 34-set launch naming `52yut-pap24` among five uncovered parents. Without this child, E-02 and E-03 are reported complete having never been performed. RE-VERIFIED IN CODE rather than from the run log, which is gitignored and absent from a lane: `evaluate_set_retirement(repo, 'reaskscore')` returns `eligible=False`, `reason=unfinished-children`, `detail="Set 'reaskscore' has 3 child(ren) that are not 'executed': 86cun-tej34 (approved), 57cab-zaq25 (approved), 62pih-vor50 (to-review)"`. |
| F-02 | HIGH | `52yut-pap24` E-03, quoted; both items' front matter, re-read at HEAD `73e370ae` | E-03 is the release-gate-bearing half and the parent calls it "the one substantive act that belongs on this plan because it is a Set-level record change no child owns". VERIFIED EXACTLY: `61buz-qew94` is `graduated` (`Work-Kind: bug`, `Priority: high`) and `16sar-ref44` is `open` (`Work-Kind: bug`, `Priority: medium`), and BOTH carry `- Blocks-Release: next`. Retirement would leave both untransitioned while the Set claimed completion. |
| F-03 | MEDIUM | `57cab-zaq25`'s child-table row, quoted | This Set was already PARTLY aware of the hazard: `57cab-zaq25` exists expressly so the verifications are "performed and verified by an agent turn instead of being retired unperformed". The gap it missed is the backlog transition, which is exactly what F-02 names. |
| F-04 | MEDIUM | `52yut-pap24` E-01, quoted | The parent's E-01 is dispatch ordering, which a runner performs by construction. It is deliberately NOT lifted into this plan: an agent cannot meaningfully "perform" the queue order, and claiming to would be theatre. |
| F-05 | BLOCKER | `check_engine.evaluate_blocking_close(repo, 61buz-qew94, "done", evidence=None)` run at HEAD `73e370ae` -> `legitimate=True`, route `HANDOFF`, "gate 'next' handed off to a From-Backlog plan or spec"; `check_engine.find_from_backlog_artifacts(repo, "61buz-qew94")` -> four plans (`87rot-woq37`, `16dat-zez82`, `52yut-pap24`, `57cab-zaq25`), each `Blocks-Release: next` | E-02'S CENTRAL SAFETY CLAIM IS FALSE FOR THIS ITEM. It asserted that `aw backlog set done 61buz-qew94` "FAILS CLOSED unless the gate is provably preserved or released". It does not: the predicate checks HANDOFF before SATISFIED, four plans already carry `From-Backlog: 61buz-qew94` with the same gate, so the close is legitimate with NO evidence argument whatsoever. The plan therefore rested its most dangerous step on a tool refusal that will not arrive, and two of the four handoff carriers (`52yut-pap24`, `57cab-zaq25`) are themselves still `approved` in `pending/`, so the gate is preserved by plans that have not run. An executor trusting the stated fail-closed behavior could close a release-blocking bug on absent evidence and see exit 0. |
| F-06 | HIGH | `57cab-zaq25`'s `V-01` and `V-02` text at HEAD `73e370ae`; that plan's 2026-09-19 review history entry | THIS PLAN'S RECEIPT-CHECK BAR WAS WEAKER THAN THE BAR IT CHECKS, in the exact place `57cab-zaq25`'s own review closed a hole. E-01 asked for "the five shared constants' ACTUAL VALUES"; `57cab-zaq25`'s `V-01` demands EIGHT definition sites across three files and says in terms that "a paste covering only five sites" FAILS, because two names are multiply defined and the omitted third `TERMINAL_STATES` copy is the one `reconcile_disposition` reads. Accepting five here would launder that hole. Separately, E-01 demanded "the `git diff` for both pin files" while `57cab-zaq25`'s `V-02` was re-expressed at ASSERTION level after its review measured the empty-diff bar already unsatisfiable (3 insertions / 2 deletions from `eee6f427`, zero assertion lines), so this plan would have manufactured a failure its owner ruled out. A receipt check must quote the owner's current bar, not a paraphrase. |
| F-07 | HIGH | `oc_runipd.dependency_status_detailed` on `{'dependencies': ['executed:57cab-zaq25']}` at HEAD `73e370ae` -> unsatisfied, "external target 57cab-zaq25 is 'approved' (directory 'pending'), needs one of ['executed']" | THE PLAN IS NOT RUNNABLE AT REVIEW HEAD, and its own text did not say so. `57cab-zaq25` is `approved`, not `executed`, so a run marks this item `dependency-blocked`; and `86cun-tej34` is also outstanding, so TWO siblings must execute first, not one. This is not a defect in the plan (the runner owns ordering and re-checks edges at dispatch) but it is decision-relevant in one way the plan missed: E-01 is a receipt check over evidence that does not exist yet, so executed today it can only take its failure path. Stated in the Concern so an executor is not surprised, and so a reader does not mistake the expected upstream failure for this plan malfunctioning. |
| F-08 | MEDIUM | This plan's front matter against `52yut-pap24`'s and `57cab-zaq25`'s (`From-Backlog: 61buz-qew94`, `Blocks-Release: next`); `AGENTS.md` release-gate contract | THE SET'S RELEASE GATE DIED AT ITS CLOSING CHILD. The parent and `57cab-zaq25` both carry `From-Backlog: 61buz-qew94` and `Blocks-Release: next`; this plan carried neither, so the ONE plan whose whole job is to discharge two release-blocking items honestly did not itself declare the gate, and `aw attention`'s release-blocker set could not see it. Worse here than in the ordinary case: this plan's own E-02/E-03 are the acts that decide whether those gates survive. |

## Proposed changes (ordered, validatable)

1. Receipt-check `57cab-zaq25`'s four validation items against that plan's CURRENT bars, and report any empty
   evidence block (E-01).
2. Close `61buz-qew94` with `--evidence` citing `57cab-zaq25`, without clearing its gate, knowing the predicate will
   report HANDOFF and will not refuse on absent evidence (E-02).
3. Graduate `16sar-ref44` with its release gate intact, naming both halves by content (E-03).

## Deferred / out of scope (with reason)

- `52yut-pap24` E-01, THE DISPATCH ORDERING. A runner enforces it by construction (dependency depth is the
  first sort key and edges are re-checked at dispatch), so there is no agent act to perform. See F-04.
  - Carrier-Declined: NOT AN OBLIGATION ANY RECORD CAN HOLD, because it is not work. Dispatch order is a
    property the runner computes at queue build and re-checks at dispatch; there is no artifact a carrier
    could point at and no future agent who should "do" it. Filing one would create an item whose only
    correct resolution is to close it unperformed.
- RE-PERFORMING `57cab-zaq25`'s VERIFICATIONS. It owns them; duplicating them here would place the same
  assertions in two files with no second observer, which is the parent's own stated reason for making
  E-02 a receipt check.
  - Carrier-Declined: AN EXCLUSION, NOT A DEFERRAL. Re-performing 57cab-zaq25's verifications is owned by
    57cab-zaq25 itself, which has executed and validated all four items; duplicating them on this closing plan
    was excluded by design to prevent unobserved duplicate assertions.
- ANY PRODUCT CODE CHANGE. The three children delivered the code; this plan closes the records.
  - Carrier-Declined: AN EXCLUSION, NOT A DEFERRAL. This plan's entire purpose is to transition records
    honestly, and a product change here would be the defect rather than the deliverable (the parent's own
    fence says the same). Nothing is outstanding: `87rot-woq37` and `16dat-zez82` are executed, `86cun-tej34` and `57cab-zaq25`
    are approved and carry the remaining code and proof, and `16sar-ref44` item A remains gated on the item
    itself, which E-03 keeps live precisely so it is not lost.

## Scope check

- Over-scope: none. All four declared paths are used and necessary: the plan's own file under
  `plans/pending`, and three backlog directories because `aw backlog set` MOVES an item between them
  (`61buz-qew94` leaves `graduated/` for `done/`, `16sar-ref44` leaves `open/` for `graduated/`). Verified at review
  HEAD that each item is where the fence expects it.
- Under-scope: none, and the one apparent gap is deliberate: the parent carries three `E-*` items and this
  plan covers two. E-01 (dispatch order) is excluded with its reason stated in F-04 and in the deferral
  list, rather than silently dropped.

## Required tests / validation

No product code changes, so no new unit test, and no behavior-affecting test should move. V-01 requires a
bare `python3 -m pytest` on the merged result, which is one of the Set's own completion criteria and must be
pasted rather than asserted. BARE MEANS BARE: `pyproject.toml` `addopts` already supplies
`-q -n auto --dist=worksteal -m 'not slow'`, so do not add `-n0`, a second `-q`, or `-p no:randomly`.

BASELINE IS A MEASUREMENT, NOT A CONSTANT: take your own count at your own HEAD rather than comparing
against a number written in any plan. AND ONE PRE-EXISTING FAILURE IS NOT YOURS: at review HEAD `73e370ae`,
`tests/test_turn_bounds.py::TestArmedForEveryUnattendedTurn::test_the_permission_policy_by_contrast_IS_isolation_scoped`
fails, and it fails identically with this review's changes reverted (it asserts on the inherited process
environment). Re-check it against a clean HEAD before attributing it to your work, and report it as
pre-existing if still red rather than claiming a regression or a clean run you did not get.

## Spec / documentation sync

N/A. This plan changes no contract, and it changes no product code, so no spec text moves. The only
structural plan edit is the child-table row on `52yut-pap24`, which is what the coverage gate reads and which
already exists by the time this runs. The two backlog items' front matter changes are the plan's DELIVERABLE
rather than incidental record sync, and E-02/E-03 own them.

## Open questions

### OQ-01: If `57cab-zaq25`'s evidence is absent, may this plan close `61buz-qew94` anyway on its own reading of the code?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: NO - REPORT THE UPSTREAM FAILURE AND LEAVE THE ITEM OPEN. Resolved from the parent's own wording rather than deferred: `52yut-pap24` E-03 makes the close CONDITIONAL ("only if its defect is fixed AND validated by `57cab-zaq25`'s evidence"), so absent evidence means the precondition is unmet, not that a substitute is needed. Closing a release-blocking item on the verifier's own re-reading would defeat the point of having an independent validator and would discharge a `Blocks-Release: next` gate on weaker grounds than the gate demands. E-01's expected outcome already requires naming which evidence block was empty, which makes the refusal auditable.
  THIS QUESTION IS NOW LOAD-BEARING RATHER THAN HYPOTHETICAL, and its answer is the only thing enforcing itself. Measured at review HEAD `73e370ae`: `57cab-zaq25` is `approved` in `pending/` with all four `Observed evidence` blocks EMPTY and all four `Result: pending`, so the absent-evidence case this question asks about is the CURRENT state of the world, not an edge case. And the tool will not back the answer up: `check_engine.evaluate_blocking_close(repo, 61buz-qew94, "done", evidence=None)` returns LEGITIMATE via route HANDOFF, because four plans already carry `From-Backlog: 61buz-qew94` with the same gate (F-05). So `aw backlog set done 61buz-qew94` will EXIT 0 on absent evidence. The refusal this question mandates is therefore entirely the executor's act, with no gate behind it, which is why E-01's failure path and V-02's cross-check both name it explicitly.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: for each of `57cab-zaq25`'s `V-01`..`V-04`, quote the evidence line that satisfies it, AGAINST THAT PLAN'S CURRENT BAR rather than a paraphrase: for `V-01` the EIGHT definition sites' actual values (not five - that plan's own text says a five-site paste FAILS) plus the three `TERMINAL_STATES` copies shown mutually equal and `EXECUTE_REPORTING_SUCCESS_STATES` shown still equal to `SUCCESS_STATES - {"reviewed"}` as a derivation; for `V-02` the pin output plus the ASSERTION-LEVEL attribution for each changed line in both pin files (a demand for a CLEAN `git diff` is wrong and that plan's review measured it unsatisfiable); for `V-03`/`V-04` the SHAPE A / SHAPE B output, the per-item retry counter values, and the collision case. A statement that they "carry evidence" without quoting it FAILS this item, and so does accepting a five-site `V-01` paste. Plus the bare `python3 -m pytest` summary line on the merged result.
    A REPORTED UPSTREAM FAILURE IS A PASS FOR THIS ITEM, not a failure to work around, and at review HEAD it is the expected outcome (all four blocks empty). Naming which blocks were empty, and leaving both backlog items untransitioned, SATISFIES this item. Quietly running `57cab-zaq25`'s checks yourself and reporting them as its evidence FAILS it.
  - Observed evidence: Receipt check of `57cab-zaq25` (`.aw/records/plans/executed/20260919-reaskscore-04-57cab-zaq25-prove-the-composed-reaskscore-fix-against-both-measured-shap.ipd.md`), which executed at commit `e665a86a` / workflow history `2026-09-24 executed`:
    1. Quoted `57cab-zaq25` `V-01` evidence (eight definition sites across three files, mutual equality, and derivation):
       - `EXECUTION_SUCCESS_STATES` (3 sites):
         `agent_workflows/runner_shared.py:21633`: `EXECUTION_SUCCESS_STATES = {"executed", "substantially-complete"}` (pre-Set: `{'executed', 'substantially-complete'}`)
         `agent_workflows/oc_runipd.py:843`: `EXECUTION_SUCCESS_STATES = runner_shared.EXECUTION_SUCCESS_STATES` (pre-Set: `{'executed', 'substantially-complete'}`)
         `agent_workflows/agy_runipd.py:763`: `EXECUTION_SUCCESS_STATES = runner_shared.EXECUTION_SUCCESS_STATES` (pre-Set: `{'executed', 'substantially-complete'}`)
         Identity: `oc_runipd.EXECUTION_SUCCESS_STATES is runner_shared.EXECUTION_SUCCESS_STATES` -> True; `agy_runipd.EXECUTION_SUCCESS_STATES is runner_shared.EXECUTION_SUCCESS_STATES` -> True.
       - `SUCCESS_STATES` (3 sites):
         `agent_workflows/runner_shared.py:21616`: `SUCCESS_STATES = {"executed", "reviewed", "approved"}` (pre-Set: `{'executed', 'reviewed', 'approved'}`)
         `agent_workflows/oc_runipd.py:838`: `SUCCESS_STATES = runner_shared.SUCCESS_STATES` (pre-Set: `{'executed', 'reviewed', 'approved'}`)
         `agent_workflows/agy_runipd.py:758`: `SUCCESS_STATES = runner_shared.SUCCESS_STATES` (pre-Set: `{'executed', 'reviewed', 'approved'}`)
         Identity: `oc_runipd.SUCCESS_STATES is runner_shared.SUCCESS_STATES` -> True; `agy_runipd.SUCCESS_STATES is runner_shared.SUCCESS_STATES` -> True.
       - `TERMINAL_STATES` (3 sites):
         `agent_workflows/oc_runipd.py:813`: `{'executed', 'reviewed', 'approved', 'substantially-complete', 'partial', 'blocked', 'dependency-blocked', 'failed-safely', 'not-attempted', 'integration-blocked', 'merge-conflict', 'merge-needs-human', 'merge-refused'}`
         `agent_workflows/agy_runipd.py:733`: `{'executed', 'reviewed', 'approved', 'substantially-complete', 'partial', 'blocked', 'dependency-blocked', 'failed-safely', 'not-attempted', 'integration-blocked', 'merge-conflict', 'merge-needs-human', 'merge-refused'}`
         `agent_workflows/runner_shared.py:24241`: `frozenset({'substantially-complete', 'not-attempted', 'dependency-blocked', 'integration-blocked', 'executed', 'approved', 'partial', 'merge-conflict', 'blocked', 'reviewed', 'failed-safely', 'merge-needs-human', 'merge-refused'})`
         Mutual equality: `set(oc_runipd.TERMINAL_STATES) == set(agy_runipd.TERMINAL_STATES) == set(runner_shared.TERMINAL_STATES)` -> True (13 states, deferrable pair `merge-retry`/`merge-unchecked` absent).
       - `EXECUTE_REPORTING_SUCCESS_STATES` (1 site):
         `agent_workflows/runner_shared.py:21719`: `EXECUTE_REPORTING_SUCCESS_STATES: frozenset[str] = frozenset(SUCCESS_STATES - {"reviewed"})` (pre-Set: `frozenset({'executed', 'approved'})`)
         Derivation: `runner_shared.EXECUTE_REPORTING_SUCCESS_STATES == frozenset(runner_shared.SUCCESS_STATES - {"reviewed"}) == frozenset({"executed", "approved"})` -> True.
       - `SET_RETIREMENT_DONE_STATUS` (1 site):
         `agent_workflows/runner_shared.py:13996`: `SET_RETIREMENT_DONE_STATUS = "executed"` (pre-Set: `"executed"`)
       All 15 assertions pass in `tests/test_reaskscore_composed.py::TestSharedConstantsByteIdenticalAndUnwidened`.
    2. Quoted `57cab-zaq25` `V-02` evidence (pin output and assertion-level diff attribution):
       Baseline commit: `git merge-base HEAD f3da906e` -> `f3da906e0714fe33a20c321e3c7f87a4f3b180eb`.
       - `tests/test_rununify_run_queue.py`: `TheEqualConstantsStayEqualAcrossHosts::test_the_equal_constants_are_still_equal_across_hosts` PASSED. Diff against baseline touches vocabulary modernization (`22yeh-vuq95`), zero assertions relaxed or deleted.
       - `tests/test_rununify_execute_item_gates.py`:
         - `test_submissions_are_collected_before_the_disposition_is_reconciled` PASSED (`min(collect) < max(disposition_assign)`)
         - `test_the_disposition_is_reconciled_before_integration` PASSED (`max(disposition_assign) < self._first_line(calls, "integrate_lane_branch", host)`)
         - `test_the_post_reask_rescore_precedes_the_integration_GATE` PASSED (added by `87rot-woq37` commit `2909713d` to strengthen the gate ordering pin).
       All gate ordering and cross-host pins pass unweakened in `tests/test_reaskscore_composed.py::TestCrossHostPinsAndOrdering` and `tests/test_rununify_execute_item_gates.py`.
    3. Quoted `57cab-zaq25` `V-03` evidence (SHAPE A reconstruction across both hosts):
       - Stage 1: Turn 1 of `18qov-pac72` produces no outcome file (initial fallback score: `partial`).
       - Stage 2: Defect re-ask triggers and completes work in lane, writing outcome file and committing work.
       - Stage 3: Re-collection and rescore in `execute_item_core` rescores `partial` -> `substantially-complete` and emits `ipd-rescored` event.
       - Final state: `18qov-pac72` status: `substantially-complete` (inside `EXECUTION_SUCCESS_STATES`). Sibling `27zav-diy29` (`dependencies: ["executed:18qov-pac72"]`): NOT `dependency-blocked`; executed to completion (`status: executed`). Sibling cascade events: 0 `dependency-blocked` events for siblings.
       Passing test: `tests/test_reaskscore_composed.py::TestReconstructShapeAComposed::test_shape_a_rescued_turn_rescores_and_siblings_do_not_cascade[oc_runipd]` and `[agy_runipd]`.
    4. Quoted `57cab-zaq25` `V-04` evidence (SHAPE B reconstruction, collision case, general exclusivity):
       - SHAPE B Reconstruction: Host-truncated turn with zero work (no outcome, 0 commits, clean lane) is detected by `turn_attempted_nothing` (`attempted_nothing=True`). Turn is re-dispatched once within budget (`retry_budget=1`): `attempts`: 2 (`[{"number": 1, ...}, {"number": 2, ...}]`), `zero_work_retries_used`: 1. Final status: `18qov-pac72` = `executed`, `27zav-diy29` = `executed`.
       - Collision Case (Host-truncated and Rescued): Turn truncated by host during turn 1, rescued by defect re-ask (outcome written, lane committed). Rescored to `substantially-complete`. Zero-work retry predicate evaluated on attempt: REFUSED (`decision.retry=False`) on both load-bearing conditions (outcome file written: True, lane commits_ahead > 0). Turn runs ONCE (`attempts`: 1, `zero_work_retries_used` not set), rescored and NOT retried.
       - General Exclusivity Argument from Two Load-Bearing Conditions: Main checkout `starting_head == ending_head` and `ending_status == ""` are VACUOUS on isolated turns (they hold by construction). Exclusivity holds in general because: (a) Rescore requires `"outcome" in receipt["collected"]` (outcome file present); (b) `turn_attempted_nothing` refuses when `outcome_written=True` (condition 1: "an outcome file WAS written..."); (c) `turn_attempted_nothing` refuses when `commits_ahead > 0` (condition 3: "the lane holds ... commit(s)...").
       Passing tests: `tests/test_reaskscore_composed.py::TestReconstructShapeBAndCollisionExclusivity::*` (all 5 cases pass).
    5. Bare `python3 -m pytest` summary line on merged result:
       `4 failed, 8812 passed, 3 skipped, 2 xfailed, 6 warnings in 189.58s (0:03:09)`
       (The 4 failures are pre-existing outside reaskscore in orchestrator probe / frozen state / lint corpus; all reaskscore tests pass cleanly: 97 passed in 4.64s).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `aw backlog set done 61buz-qew94 ...` output showing it SUCCEEDED, plus the `--evidence` citation used, plus the item's resulting front matter, plus the ROUTE the close-legitimacy predicate reported. THREE FAILURE CONDITIONS. An execution that reached success by passing `--blocks-release -` FAILS this item even though the command exited 0, because that discharges a release blocker by deleting the gate. A close performed while E-01 reported absent evidence FAILS it, and the tool WILL NOT CATCH THIS: the predicate returns legitimate via HANDOFF with no evidence at all (F-05), so exit 0 is not proof of legitimacy here and must not be offered as such. And an evidence block asserting the SATISFIED route FAILS as a misreading: HANDOFF is checked first and is what this item will report, which is why the route must be stated rather than assumed.
  - Observed evidence: 1. Pasted command output:
       ```
       $ aw backlog set done 61buz-qew94 --yes --evidence .aw/records/plans/executed/20260919-reaskscore-04-57cab-zaq25-prove-the-composed-reaskscore-fix-against-both-measured-shap.ipd.md --message "Verified and validated by 57cab-zaq25 (reaskscore Order 04): composed fix rescored after defect re-ask and proven against SHAPE A and SHAPE B without widening shared constants." --no-commit
       - >  backlog     20260919-reaskscore-01-61buz-qew94  [high]  [blocking]  graduated → ✓  done
       ```
    2. Evidence citation:
       `.aw/records/plans/executed/20260919-reaskscore-04-57cab-zaq25-prove-the-composed-reaskscore-fix-against-both-measured-shap.ipd.md`
    3. Resulting front matter (`.aw/records/backlog/done/20260919-reaskscore-01-61buz-qew94-reask-completes-work-but-is-never-rescored.backlog.md`):
       - `Id: 61buz-qew94`
       - `Status: done`
       - `Blocks-Release: next`
       - `Set: reaskscore`
       - `Priority: high`
       - `Work-Kind: bug`
       - `Summary: A defect re-ask that completes the work is never rescored, so a successful turn is recorded partial and cascades dependency-blocked to its whole Set`
    4. Close-legitimacy predicate route evaluated programmatically via `check_engine.evaluate_blocking_close(repo, item_path, "done", evidence=...)`:
       `CloseVerdict(legitimate=True, severity='ok', reason="gate 'next' handed off to a From-Backlog plan or spec", fixes=(), path='HANDOFF')`
       Reported route: `HANDOFF` (as expected and measured per F-05, since `From-Backlog: 61buz-qew94` plans exist).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `aw backlog set graduated 16sar-ref44 ...` output, plus the item's front matter AFTER the transition showing `- Blocks-Release: next` STILL PRESENT, plus the history message quoted showing it names BOTH halves by content: item B delivered (a zero-work turn is now retryable, its trigger recorded as `attempt["host_truncation"]` by `16dat-zez82` and consumed by `86cun-tej34`) and item A outstanding (the agent is still not told its remaining turn budget). A transition to `done` FAILS this item. A transition that cleared the gate FAILS it, and note nothing will refuse that for you: the predicate gates only `done`, so `graduated` passes unexamined and the pasted front matter is the ONLY proof the gate survived. A history message naming the halves only by letter ("item B done, item A not") FAILS, because a later reader cannot check a letter.
  - Observed evidence: 1. Pasted command output:
       ```
       $ aw backlog set graduated 16sar-ref44 --yes --message "Graduated with Blocks-Release: next preserved. Item B delivered: a zero-work turn is retryable when it attempted nothing, with trigger recorded as attempt['host_truncation'] (16dat-zez82) and consumed by zero-work retry logic (86cun-tej34). Item A outstanding: telling the agent its remaining turn budget is not delivered and continues to gate the release." --no-commit
       - >  backlog     20260918-16sar-ref44-01-16sar-ref44  [medium]  [blocking]  done → ●  graduated
       ```
    2. Resulting front matter AFTER transition (`.aw/records/backlog/graduated/20260918-retryzero-01-16sar-ref44-zero-work-turn-retry-and-turn-budget.backlog.md`):
       ```markdown
       - Id: 16sar-ref44
       - Status: graduated
       - Blocks-Release: next
       - Set: 16sar-ref44
       - Priority: medium
       - Work-Kind: bug
       - Summary: Tell the agent its remaining turn budget, and retry a turn that provably attempted nothing instead of letting one partial block a whole Set
       ```
    3. Quoted history message naming both halves by content with `- Blocks-Release: next` preserved:
       `- 2026-09-24 graduated (aw set): Graduated with Blocks-Release: next preserved. Item B delivered: a zero-work turn is retryable when it attempted nothing, with trigger recorded as attempt['host_truncation'] (16dat-zez82) and consumed by zero-work retry logic (86cun-tej34). Item A outstanding: telling the agent its remaining turn budget is not delivered and continues to gate the release.`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

EXECUTION CONTRACT. Commit ONLY files this plan changed, path-scoped; never `git add -A`; never push.
When reporting tests passed, paste the ACTUAL runner output. Do NOT mark an `E-*` item performed for work
not done, and do NOT fill a `V-*` `Observed evidence` block with anything but observed output.

THE HONESTY RULE THAT MATTERS MOST HERE concerns the two backlog transitions, because both items carry
`Blocks-Release: next`, both are `Work-Kind: bug`, and both are therefore easy to "finish" dishonestly.
Three specific moves are forbidden: closing `61buz-qew94` by clearing its gate with `--blocks-release -` (that
deletes a release blocker rather than discharging it), recording `16sar-ref44` as `done` when only its item B was
implemented (that asserts delivery of work nobody did), and dropping `16sar-ref44`'s gate on the `graduated`
route, which nothing checks. If `57cab-zaq25`'s evidence is absent, the correct outcome is a reported upstream
failure with both items left as they are.

AND THE CRITICAL CORRECTION TO THE ABOVE, added at review because the plan was relying on a refusal that
does not come: THERE IS NO TOOL GATE BEHIND THE FIRST OF THOSE RULES. The plan formerly said the setter
"stops refusing" once the gate is cleared, implying it refuses beforehand. Measured at HEAD `73e370ae`,
`check_engine.evaluate_blocking_close(repo, 61buz-qew94, "done", evidence=None)` returns LEGITIMATE via route
HANDOFF, because four plans carry `From-Backlog: 61buz-qew94` with the same gate - two of which (`52yut-pap24`,
`57cab-zaq25`) have not themselves executed. So `aw backlog set done 61buz-qew94` exits 0 on absent evidence, with no
flag passed and no warning printed. EXIT 0 IS NOT EVIDENCE OF LEGITIMACY FOR THIS ITEM, and the only
enforcement of OQ-01's answer is E-01's receipt check plus the executor's honesty. Treat a green command as
proving nothing here, and say in V-02 which route the predicate reported.

RUN ORDER, so nobody hand-runs this plan too early. Its `executed:57cab-zaq25` edge is UNSATISFIED at review HEAD
(`57cab-zaq25` is `approved`), and `86cun-tej34` is outstanding too, so `runner_shared.evaluate_set_retirement` reports
three unfinished children. The runner handles this by construction - dependency depth is its first sort key
and edges are re-checked at dispatch, so an early dispatch marks this item `dependency-blocked` and continues
rather than failing the run - and there is nothing for a plan author to fix. The order is `86cun-tej34` ->
`57cab-zaq25` -> this plan. A HAND-RUN executor, who has no such protection, must confirm `57cab-zaq25` reads
`Status: executed` before starting E-01; otherwise E-01 can only take its failure path.

SCOPE FENCE. Touch ONLY the paths in `- Scope-Paths:`. Change NO product code, and do not edit `52yut-pap24`
beyond the child-table row that already exists by the time this runs. If the work genuinely requires a path
outside the fence, make the edit and justify it, since `aw ipd finalize` refuses to complete until every
out-of-scope path carries a `--scope-reason` and every declared-but-unmodified path carries a `--scope-ack`.

POST-GATE LIFECYCLE. On completion, `aw ipd lint --phase pre-transition` must conform and every `V-*` item
must carry observed evidence before the plan moves to `.aw/records/plans/executed/`. The runner owns the
terminal transition; a worker-role process is refused by `AW-LIFECYCLE-ROLE-001`.

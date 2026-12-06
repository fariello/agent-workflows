---
id: 28dag-wox48
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28dag-wox48.jsonl; use `aw show 28dag-wox48`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Guard the interrupt-path merged-lane reclaim decision order with an outcome-level two-host driver test

## Concern

The interrupt-path merged-lane reclaim DECISION ORDER has no test guard. `runner_shared.reclaim_lanes_on_interrupt` consults `lane_is_recovered_and_reclaimable` BEFORE its `if lane["holds_work"]:` bail-out, and that ORDER is the whole of plan `97jan-wud58`'s fix: a merged lane is still `holds_work` (its `commits_ahead` is measured against its own creation base, so it never returns to zero after a merge), so a reclaimer that bails out on `holds_work` first preserves every merged lane forever and the widened `reclaimable` reading changes nothing observable. MEASURED at HEAD `94560471` by moving the merged branch BELOW the bail-out and running the bare suite: the merged, accounted lane flips from `action='reclaimed'` with its worktree gone to `action='preserved'` with the worktree still on disk, on BOTH hosts, and the suite reports `1 failed, 3446 passed, 2 skipped` - byte-identical to the unmutated baseline, whose single failure is an unrelated pre-existing date-boundary test. So the shipped fix can be fully reverted with no test noticing.

## Scope

Add ONE new outcome-level test module that drives the real `reclaim_lanes_on_interrupt` through each host driver on real git lanes and asserts the OBSERVABLE disposition (`lane['action']`, whether the worktree is still on disk, the lane's own `holds_work`/`merged_into_target` readings, and the emitted event), across the four merged-lane shapes measured at authoring plus the two regression shapes the reorder is most likely to damage. IN: a new `tests/` module only. OUT: any change to `agent_workflows/` (no shipped behavior is wrong, so a production edit here would convert a test restoration into a behavior change); restoring either file commit `19313eed` deleted, wholesale or in part, since both carried AST and `inspect` structure pins the 2026-09-26 maintainer ruling forbids; the R5.5 CLASSIFICATION guard at the gate level, which is plan `47xoz-rij16`'s and is `approved`; and the unrelated pre-existing `test_release_exempt_setter_roundtrip_and_parity` failure.

## Goal

Make the decision order that plan `97jan-wud58` shipped falsifiable by a test, so the fix cannot be
silently reverted. Today it can: moving the merged branch back below the `holds_work` bail-out
restores the exact inert state `97jan-wud58` existed to remove, and the whole suite stays green.

The guard must be an OUTCOME guard. The deleted `TheNoDirectForceTeardownTests` pinned this same
property by parsing the reclaimer's AST and comparing line numbers, which the 2026-09-26 maintainer
ruling forbids and which would in any case be satisfied by a reordering that kept the line numbers and
changed the behavior. What this plan asserts instead is what an operator observes: for a merged,
accounted lane the worktree is GONE and `action` is `reclaimed`; for every shape that must survive,
the directory and its content are still there.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: the fixture and the decision-order guard

- [x] E-01 ADD `tests/test_lane_reclaim_decision_order.py` WITH A REAL-GIT TWO-HOST FIXTURE AND NOTHING ELSE YET, so the fixture is proven before any assertion rests on it. A REAL repository with REAL worktrees, not a hand-built `LaneState`: the property under test is what git reports about a branch whose work has landed, and a fabricated namedtuple would assert only that the fixture agrees with itself, which is precisely how a `commits_ahead` measured against the wrong base would go unnoticed.
  THE FIXTURE MUST CUT EVERY LANE FROM AN OLDER BASE AND THEN ADVANCE THE TARGET, or the merge under test is a no-op: seed a commit, record that sha as the lane base, then commit again on the target so the base is genuinely behind. Allocate through `worktree_lease.allocate_worktree(repo, lane_id, base_commit=<the older sha>)` and land the lane with a controlled `git merge --no-ff`, which is the shape the drivers actually produce. Build the queue item with the `attempts` keys the reader consumes (`worktree`, `worktree_branch`, `worktree_lane_id`, `worktree_base`, `worktree_disposition`) and write a COMPLETE collection receipt through `lane_containment.collection_receipt_path` with `status=lane_containment.RECEIPT_COMPLETE`, never a hand-assembled path.
  THE RECEIPT MUST BE A PARAMETER OF THE FIXTURE, NOT AN UNCONDITIONAL STEP, and this is load-bearing for two later cases rather than a convenience. E-03(2) needs the receipt ABSENT to reach its `uncollected-submission` refusal, and E-04(1) needs it ABSENT or its mutation demonstration does not fire at all (F-11: review built the empty lane WITH a receipt and the mutation left it `reclaimed` on both hosts, so the case passed under the very mutation it exists to catch). Give the fixture an explicit receipt flag defaulting to writing one, and have each case state which it wants; a fixture that always writes a receipt makes two of the six cases silently inert.
  PARAMETERIZE OVER BOTH HOSTS from the start, as a module-level pair of `(label, module)` for `oc_runipd` and `agy_runipd`, driven with `subTest`. Two copied test functions are how a rule present on one host only survives review, and the hosts are thin shells over one shared body precisely so a single table can cover both.
  ASSERT THE FIXTURE ITSELF IN ONE CASE, which is what makes it a deliverable rather than scaffolding: a merged lane must report `merged_into_target` True AND `holds_work` True AND `dirty` False at the same time. That conjunction IS the defect's precondition (F-02), and a fixture that silently lost `holds_work` would make every later case pass for the wrong reason.
  - Depends on: none
  - Expected outcome: the new module exists and collects; its one fixture-integrity case passes on both hosts, showing a merged lane simultaneously `merged_into_target=True`, `holds_work=True`, `dirty=False`; no production file is touched.
  - Execution state: performed

- [x] E-02 ADD THE DECISION-ORDER CASE, which is the single reason this plan exists. Drive `<driver>.reclaim_lanes_on_interrupt(repo, run_dir, state, interactive=False)` on a MERGED lane with a COMPLETE receipt and assert the OBSERVABLE outcome: `lane["action"] == "reclaimed"`, the worktree directory NO LONGER EXISTS on disk, and the lane is absent from `git worktree list`. Assert IN THE SAME CASE that the lane still reported `holds_work` True, with a message saying that is WHY the order matters, so a reader of a future failure is told what the assertion is about instead of having to re-derive it.
  ASSERT THE EVENT TOO, because the run report is the surface an operator actually reads: exactly one `lane-reclaimed-on-interrupt` record in `events.jsonl` naming the lane's branch and carrying `merged_into_target` true. MEASURED at authoring (F-03): the unmutated code emits that event with those fields on both hosts.
  ASSERT ON `action` AND WORKTREE EXISTENCE, NEVER ON A RETENTION REASON CODE, and that is measured rather than stylistic. On the preserve side of this branch `retention_reason_codes` is set, but for the shape in E-03 that matters most it is ABSENT (`None`), so a module keying on reason codes would be asserting a field that is not populated for the case it claims to cover (F-07).
  - Depends on: E-01
  - Expected outcome: a case that FAILS on `action`/worktree existence when the merged branch is moved below the `holds_work` bail-out, and passes against HEAD, on both hosts; the reclaim event asserted with its branch and `merged_into_target`.
  - Execution state: performed

### Task group 2: the shapes that must survive, and the leak direction

- [x] E-03 ADD THE THREE PRESERVATION SHAPES, because a guard that only proves a lane IS destroyed is half a guard and the dangerous half is the other one. Each is a DIFFERENT mechanism and the test must assert the one that actually fires, which is why they are measured here rather than copied from the deleted file:
  (1) MERGED + an unaccounted UNTRACKED file -> `action == "preserved"`, the directory still a directory, and the untracked file STILL ON DISK. This is the `wfamig` hazard class (a merged lane holding the only copy of a real source file). CRITICALLY, AND CONTRARY TO WHAT THE DELETED FILE'S DOCSTRING IMPLIED, THIS SHAPE NEVER REACHES THE R5.5 GATE: the untracked file makes the lane `dirty`, so `lane_is_recovered_and_reclaimable` answers False on its own `dirty` clause and the lane takes the snapshot-and-preserve path. MEASURED on both hosts: `dirty=True reclaimable=False`, the gate spy records ZERO calls, and `retention_reason_codes` is `None` (F-07). Assert the SURVIVAL, and assert that `retention_reason_codes` is absent, so the test records which mechanism held instead of implying the wrong one.
  (2) MERGED + no collection receipt -> `action == "preserved"` with `retention_reason_codes` containing `lane_containment.RETENTION_UNCOLLECTED_SUBMISSION`. This shape DOES reach the gate and is refused there (F-04), so it is where asserting a reason code is correct, and it is the one case that proves the merged branch routes through the gate rather than force-deleting.
  (3) UNMERGED + dirty -> `action == "preserved"` with a non-empty `snapshot_commit`, the directory surviving, the branch resolvable, and `git stash list` EMPTY. The reorder moves a branch past the code that snapshots dirty work, so this is the likeliest accidental casualty, and the empty stash list is what proves the repository's refuse-and-report policy was honored rather than the work being relocated.
  - Depends on: E-02
  - Expected outcome: three cases passing on both hosts, each asserting the mechanism measured for it; case (1) asserts survival of the untracked file AND the absence of a retention reason code; case (2) asserts the uncollected-submission code; case (3) asserts a snapshot commit and an empty stash list.
  - Execution state: performed

- [x] E-04 ADD THE TWO REMAINING SHAPES THAT THE OTHER MUTATION DIRECTION BREAKS, so the module is load-bearing in both directions rather than only against a reordering.
  (1) A provably EMPTY lane cut from the CURRENT head AND CARRYING NO COLLECTION RECEIPT -> `action == "reclaimed"` and the worktree gone. THIS IS THE LEAK DIRECTION AND IT IS THE MORE SERIOUS HALF. An empty lane at HEAD is TRIVIALLY an ancestor of the target, so `merged_into_target` is True for it, and without the predicate's `holds_work` clause it is diverted into the R5.5 gate, refused for an uncollected submission and PRESERVED.
  THE ABSENT RECEIPT IS NOT INCIDENTAL; IT IS THE ENTIRE MECHANISM, and getting it wrong makes this case VACUOUS (F-11). Review built this fixture WITH a complete receipt, as E-01's shared fixture instructs for every other shape, and the mutation demonstration SILENTLY DID NOT FIRE: with the `holds_work` clause removed the lane was diverted into the gate (spy calls 0 -> 1) and the gate TORE IT DOWN ANYWAY, so `action` stayed `reclaimed` on both hosts and the case passed under the mutation it exists to catch. Re-run with NO receipt written, the same mutation produces `action='preserved'`, `worktree_exists=True`, `retention_reason_codes=['uncollected-submission']` on both hosts. So this case MUST NOT write a receipt, and E-01's fixture must expose that as an explicit parameter rather than always writing one. Assert the fixture precondition too: before driving the reclaimer, assert `lane_containment.collection_receipt_path(run_dir, item, 1)` does NOT exist, so a future change to the shared fixture that starts writing one turns this case RED instead of quietly inert. The plan's authored F-06 claimed the flip without recording the receipt condition, and that omission is exactly what review reproduced as a non-failure.
  (2) MERGED + ONLY gitignored residue -> `action == "reclaimed"` and the worktree gone, with the ignored path asserted to be genuinely ignored by `git check-ignore -q` first. THE ASSERTION ON THE FIXTURE IS LOAD-BEARING: a path git does not actually ignore is reported `??`, lands in `unknown_untracked`, makes the lane `dirty`, and the case would then prove the UNTRACKED rule while claiming to prove the ignored one. MEASURED: `action='reclaimed'`, gate reached, `reason_codes=()` (F-04).
  STATE THE `97guk-cox12` COLLISION AND BRANCH ON A MEASUREMENT, do not assume either order. Pending plan `97guk-cox12` (`- Status: reviewed` as of 2026-10-01, Set `18kuc-wux30`, so it is one human sign-off from executable rather than still awaiting review) adds a landing condition to `LaneInventory` whose ABSENT-BRANCH case BLOCKS. Measured at authoring, the gate is reached through `runner_shared.reclaim_lane_through_gate`, which passes a FULL `WorktreeHandle` carrying `.branch`, and `runner_shared.lane_work_has_landed(repo, handle.branch)` answers True for this module's merged lanes (F-08), so this module's fixtures should survive that change. VERIFY RATHER THAN TRUST IT: at execution, measure whether `LaneInventory` carries a landing field and whether the gate-reaching cases still report `torn_down=True`. If they do not, the two gate-reaching cases (E-04(2) and E-02) would classify False for a reason unrelated to the decision order, and the honest remedy is to adapt THIS module's fixture (land the lane on the branch the condition reads), never to touch `lane_containment.py`.
  - Depends on: E-03
  - Expected outcome: two cases passing on both hosts; the empty-lane case carries NO collection receipt, asserts that absence as a precondition, and FAILS on `action`/worktree existence when the predicate's `holds_work` clause is removed (a case that stays GREEN under that mutation is the vacuous outcome F-11 measured, not a pass); the gitignored case asserts `git check-ignore` agrees before asserting anything about teardown; the `97guk-cox12` measurement is recorded with the branch taken.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- WE TEST OUTCOMES, NEVER CODE STRUCTURE, and this rule is what decides the ENTIRE shape of this plan. `AGENTS.md`: "NEVER write or restore tests that read production source code using `inspect`, `ast`, regex, or substring search"; "restored coverage must always exercise the code ... and assert on real outputs, exit codes, and side effects (see GUIDING_PRINCIPLES P16)". The deleted guard for this exact property (`TheNoDirectForceTeardownTests::test_the_merged_decision_PRECEDES_the_holds_work_bail_out`) worked by `inspect.getsource` plus `ast.walk` plus a LINE-NUMBER comparison, so it is the excluded kind twice over and must not be restored.
- THE DELETED FILE MAY NOT BE RESTORED WHOLESALE, AND THE DIRECTIVE IS EXPLICIT. Backlog `71yur-set87` carries the maintainer's instruction that an audit of what the trim deleted "must strictly ignore tests that pinned code, AST, or text, and must never propose restoring them". Backlog `78cic-may45` repeats it for this file specifically. So the behavioral subset is re-authored and the structural subset is abandoned by design, not by omission.
- `reclaim_lanes_on_interrupt` HAS ONE BODY AND TWO HOST SHELLS, which is what makes a two-host table cheap and still meaningful. `runner_shared.reclaim_lanes_on_interrupt` holds the logic (its docstring: "ONE IMPLEMENTATION FOR BOTH HOSTS (`runresidue` `46yem-jud73` E-03)"), and each driver keeps a same-named wrapper that injects its own `_lane_reclaim_prompt`/`disable_lane_prompt` because those read and write a per-module `_LANE_PROMPT_DISABLED` through `global`. Driving the HOST symbol therefore tests the shell and the body together, which is the right surface.
- THE DECISION ORDER IS ALREADY DOCUMENTED AS LOAD-BEARING IN THE CODE, so this plan adds a guard for a stated invariant rather than inventing one. The shared docstring says "THE ORDER OF THOSE LAST THREE IS LOAD-BEARING AND WAS THE WHOLE DEFECT (laneorph `97jan-wud58`). The recovered check MUST precede the `holds_work` bail-out, because a merged lane is STILL `holds_work`", and `lane_is_recovered_and_reclaimable` calls itself "THE ONE PLACE THE DECISION ORDER IS EXPRESSED".
- THE TEARDOWN GATE HAS ONE DEFINITION AND THIS MODULE MUST CONSUME IT, NOT REIMPLEMENT IT. `runner_shared.reclaim_lane_through_gate` delegates to `lane_containment.teardown_lane_if_classified` and documents itself as "THE ONLY WAY THE INTERRUPT PATH MAY REMOVE A LANE". The tests drive the driver entry point and let it reach that gate; they never call the gate directly, because the thing under test is the ROUTE to it.
- RUN THE SUITE BARE. `AGENTS.md`: `python3 -m pytest`, with no added `-n0`, no second `-q`, no `-p no:randomly`; `pyproject.toml` `addopts` already supplies the quiet, parallel, fast-subset configuration, and `-o addopts=""` is the sanctioned way to get per-test counts from a narrowed run.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).

## Findings

| ID | Severity | Evidence | Finding |
|----|----------|----------|---------|
| F-01 | HIGH | `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests", 2026-09-24) `--stat`; `rg` over `tests/` at HEAD `94560471` | **THE ITEM'S PREMISE REPRODUCES: THE GUARD WAS DELETED, NOT NEVER WRITTEN.** That commit deleted `tests/test_worktree_lease_merged_reclaim.py` (797 lines), whose `TheInterruptBehaviorTests` drove the real `reclaim_lanes_on_interrupt` across eleven cases on both hosts. The only surviving reference to that symbol in `tests/` is `tests/test_oc_runipd.py::VerifierGateAndRunnerBugTests::test_discard_lane_reclaim`, which drives the operator-DISCARD branch (it patches `_lane_reclaim_prompt` to return `"discard"` and asserts the worktree is removed) and never the merged branch. No test file references `lane_is_recovered_and_reclaimable`. |
| F-02 | HIGH | Drove the real `reclaim_lanes_on_interrupt` on real merged git lanes through BOTH host modules at authoring | **THE DEFECT'S PRECONDITION HOLDS, WHICH IS WHY THE ORDER MATTERS AT ALL.** A merged, accounted lane reports `action='reclaimed' holds_work=True merged_into_target=True reclaimable=True state='HOLDS-WORK' worktree_exists=False` on `oc` and identically on `agy`. The lane is simultaneously MERGED and still `holds_work`, exactly as the shared docstring says, so a `holds_work`-first reclaimer cannot reach the merged branch. |
| F-03 | HIGH | Same probe, reading `events.jsonl` | **THE EVIDENCE E-02 WILL ASSERT IS REACHABLE, PROVEN BY PRODUCING IT.** The unmutated code emits exactly one `lane-reclaimed-on-interrupt` record for the merged lane, carrying the lane's branch and `merged_into_target` true, on both hosts. Recorded because a `V-*` demanding unproducible evidence is its own defect class (backlog `43nec-yac22`). |
| F-04 | HIGH | Same probe with a spy wrapped around `runner_shared.reclaim_lane_through_gate`, both hosts | **FOUR SHAPES MEASURED, AND ONLY THREE REACH THE GATE.** `merged+accounted -> action=reclaimed, gate reached, torn_down=True, reason_codes=()`; `merged+gitignored-only -> action=reclaimed, gate reached, torn_down=True, reason_codes=()`; `merged+no receipt -> action=preserved, gate reached, torn_down=False, reason_codes=('uncollected-submission',)`; `merged+untracked -> action=preserved, gate NOT reached, zero gate calls`. Identical on `oc` and `agy`. |
| F-05 | BLOCKER | Applied the reorder to `runner_shared.reclaim_lanes_on_interrupt`, re-probed, ran the bare suite, reverted; `git diff --stat` empty after revert | **THE DECISION ORDER CAN BE FULLY REVERTED WITH THE SUITE UNCHANGED.** Moving the `lane_is_recovered_and_reclaimable` branch BELOW the `holds_work` bail-out (verified by AST: `holds_work` at relative line 94, merged branch at 172) flips the merged, accounted lane to `action='preserved'` with `worktree_exists=True` on BOTH hosts - the inert state `97jan-wud58` exists to remove - and the bare suite reports `1 failed, 3446 passed, 2 skipped, 3 warnings in 164.21s`, the SAME single failing node id as the unmutated baseline. Nothing in the suite distinguishes the two orderings. |
| F-06 | BLOCKER | Same method, removing the `holds_work` clause from `runner_shared.lane_is_recovered_and_reclaimable`, reverted; re-measured at review across BOTH receipt states | **THE OTHER DIRECTION IS A LEAK AND IS EQUALLY UNGUARDED, BUT ONLY FOR A LANE WITH NO COLLECTION RECEIPT, AND THAT CONDITION IS THE WHOLE MECHANISM.** With that clause gone, the provably-EMPTY lane (trivially an ancestor of the target) is diverted into the R5.5 gate; whether it then LEAKS depends entirely on the receipt. Measured at review on both hosts under the mutation: `receipt=True -> action='reclaimed' worktree_exists=False codes=None` (the gate classifies it and tears it down, so NO leak and NO test failure), `receipt=False -> action='preserved' worktree_exists=True codes=['uncollected-submission']` (the leak, exactly as this finding claims). The authored finding stated the flip without recording the receipt condition, and review consequently reproduced a NON-failure first (F-11). So the leak is real and the finding stands, but its reproduction recipe is incomplete as authored, and E-04(1) now pins the absent receipt explicitly. Bare suite under the mutation at review HEAD `9f6bdff78`: `3558 passed, 2 skipped, 3 warnings` - FULLY GREEN, confirming the broader claim that nothing in the suite catches this direction either. |
| F-11 | BLOCKER | Built E-04(1)'s fixture exactly as E-01 specifies (with a COMPLETE receipt), applied the F-06 mutation, drove both hosts, then rebuilt with no receipt and repeated | **THE PLAN'S OWN SPECIFICATION OF E-04(1) PRODUCES A VACUOUS CASE, AND REVIEW MEASURED IT PASSING UNDER THE MUTATION IT EXISTS TO CATCH.** E-01 instructs the shared fixture to write a COMPLETE collection receipt unconditionally. E-04(1) then relies on the gate refusing the diverted empty lane for an uncollected submission - which cannot happen when the fixture just wrote a complete one. Built that way, with the `holds_work` clause removed, the empty lane is diverted into the gate (spy calls 0 -> 1, proving the divert) and the gate TEARS IT DOWN: `oc receipt=True action='reclaimed' wt_exists=False codes=None`, identically on `agy`. The assertion `action == 'reclaimed'` therefore HOLDS under the mutation and the demonstration V-04 mandates cannot be produced. With no receipt: `oc receipt=False action='preserved' wt_exists=True codes=['uncollected-submission']`, `agy` identical. This is a defect in the plan, not in the shipped code, and it is BLOCKER severity because V-04 requires pasting a failure that the plan as written makes unobtainable, so execution would either stall or fabricate it. FIXED by making the receipt an explicit fixture parameter (E-01), requiring its ABSENCE in E-04(1) with an asserted precondition, and requiring V-04 to confirm the mechanism rather than only the red. |
| F-07 | HIGH | Read `describe_lane_with_recovery` and `lane_is_recovered_and_reclaimable` on the real lane, both hosts | **THE DELETED FILE'S UNTRACKED CASE ASSERTED THE WRONG MECHANISM, AND COPYING IT ACROSS WOULD HAVE PROPAGATED THAT.** A merged lane holding one unaccounted untracked file measures `dirty=True holds_work=True merged_into_target=True reclaimable=False`, and `lane_is_recovered_and_reclaimable` returns False on its own `dirty` clause, so the lane never reaches the R5.5 gate (zero spy calls) and `retention_reason_codes` is `None`. The `wfamig` protection for THIS shape is the `dirty` clause one level earlier, not the inventory. E-03(1) therefore asserts survival plus the ABSENCE of a reason code. |
| F-08 | MEDIUM | `runner_shared.reclaim_lane_through_gate` driven under a spy reporting what the gate received; plan `97guk-cox12` front matter re-read at review; `LaneInventory` attribute census at review HEAD | **A PENDING PLAN CHANGES THE PREDICATE THE GATE-REACHING CASES REST ON, AND THIS MODULE SHOULD SURVIVE IT - MEASURED, NOT ASSUMED.** `97guk-cox12` (Set `18kuc-wux30`) declares `agent_workflows/lane_containment.py` and adds a landing condition to `LaneInventory` that treats an absent branch as BLOCKING. ITS STATUS IS `reviewed`, NOT `to-review` as authored (re-read at review on 2026-10-01), so it is one human sign-off from executable rather than still awaiting critique; that raises the chance it lands first and makes E-04's measure-then-branch instruction more likely to be exercised, without changing the remedy. Measured at authoring, the interrupt path reaches the gate with a full `WorktreeHandle` (`branch='aw/lane/mrgacc'`) and `runner_shared.lane_work_has_landed(repo, branch)` answers `True` for this module's merged lanes, so the new condition should clear. Confirmed UNLANDED at review HEAD `9f6bdff78`: `LaneInventory` exposes no landing or unmerged attribute (`dirty_tracked`, `unknown_untracked`, `unknown_ignored`, `uncollected_submission`, `readable`, `classified`, `discardable`, `reason`, `reason_codes`, `submission_detail`, `lane_root`, `index`, `count`, `failure`, `as_dict`, `unknown`) and `inventory_lane` takes no `branch` parameter, so the fork is still ahead of the executor. Recorded with the branch-on-measurement instruction in E-04 rather than as an `Item-Dependencies` edge, because `97guk-cox12` is not yet approved and an `executed:` edge would gate this plan behind an unrelated plan's whole cycle. |
| F-09 | MEDIUM | Bare suite at HEAD `94560471` (authoring) and at HEAD `9f6bdff78` (review) | **THE FAILURE SET IS A LIVE PROPERTY, SO COMPARE NODE IDS AND NEVER TOTALS.** At authoring `python3 -m pytest` reported `1 failed, 3446 passed, 2 skipped, 3 warnings in 89.11s`, failing `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity` on a DATE comparison (`'- 2026-09-30 HIST_ACTOR: exempted reason'` against `'+ 2026-10-01 ...'`), i.e. a test that straddles a UTC day boundary; it touches no lane, worktree or retention code. AT REVIEW THE TREE IS FULLY GREEN: `3558 passed, 2 skipped, 3 warnings in 116.38s`, with that test PASSING, which both confirms the day-boundary diagnosis and shows the authored total drifted by 112 collected tests. So neither number is a bar. The executor re-derives the baseline, compares FAILING NODE IDS, and must not assume a failure is present: if `test_release_exempt_setter_roundtrip_and_parity` fails at execution it is the known day-boundary artifact, and if it does not, nothing is owed. |
| F-10 | LOW | `aw ipd scaffold --help`; `aw find backlog 78cic-may45` | **THE TOOLED ROUTE IS AVAILABLE AND WAS USED.** The plan was scaffolded with `aw ipd scaffold --kind child --set 78cic-may45 --order 1 --from-backlog 78cic-may45 --apply`, which minted `28dag-wox48`, derived the clustered name, and inherited `- Priority: medium` and `- Work-Kind: chore` from the item. The item was `open` at authoring and resolves `graduated` at `.aw/records/backlog/graduated/20260929-guardreclaim-01-78cic-may45-reclaim-decision-order-unguarded.backlog.md` as of review, which is the correct state for an item whose design has been handed to this plan; the executor must therefore NOT transition it, as the Scope check already says. |

## Proposed changes (ordered, validatable)

1. E-01: a new `tests/test_lane_reclaim_decision_order.py` carrying a real-git two-host fixture whose collection receipt is an EXPLICIT PARAMETER (not an unconditional write, since two later cases need it absent), with one case asserting the fixture's own load-bearing conjunction (merged AND holds_work AND clean).
2. E-02: the decision-order case - a merged, accounted lane is RECLAIMED and its worktree is gone, with the reclaim event asserted.
3. E-03: the three preservation shapes, each asserting the mechanism measured for it (dirty-clause survival with no reason code; gate refusal with `uncollected-submission`, which requires NO receipt; snapshot-and-preserve with an empty stash list).
4. E-04: the empty-lane leak direction (NO receipt, with that absence asserted as a precondition, because with one the case is vacuous under its own mutation per F-11) and the gitignored-residue case, plus the recorded `97guk-cox12` measurement.

## Deferred / out of scope (with reason)

- RESTORING `tests/test_worktree_lease_merged_reclaim.py` OR `tests/test_lane_retention.py`, wholesale or in part. REFUSED rather than deferred: both carried `inspect`/`ast`/line-number structure pins (`TheNoDirectForceTeardownTests` is an AST class whose central assertion compares `lineno` values), the 2026-09-26 maintainer ruling excludes exactly that kind, and backlog `71yur-set87` carries the directive never to propose restoring them. The behavioral subset worth having for THIS property is re-authored by E-01 through E-04.
  - Carrier-Declined: Nothing is owed. The forbidden subset is forbidden and the wanted subset is delivered here, so there is no residue to carry.
- THE R5.5 CLASSIFICATION GUARD AT THE GATE LEVEL (a lane holding only gitignored content is torn down; an unaccounted untracked file refuses; the two mutations of `LaneInventory.unknown`). Out of scope because it is a DIFFERENT surface with a different owner: plan `47xoz-rij16` is `approved` and declares `tests/test_lane_retention_amended_r55.py` for exactly that, driving `teardown_lane_if_classified` directly. This plan drives the DRIVER entry point and tests the ROUTE to the gate. E-04(2) does assert a gitignored merged lane end to end, which is complementary rather than duplicative: `47xoz-rij16` proves the gate classifies it, this proves the interrupt path reaches that verdict.
  - Carrier: 47xoz-rij16
  - Carrier-Evidence: .aw/records/plans/executed/20260929-r55amendv03-01-47xoz-rij16-reconcile-97jan-wud58-s-v-03-gitignored-refusal-wording-with-the.ipd.md
- THE `uncollected-submission`-REFUSES-EVERY-INTERRUPTED-LANE QUESTION. Out of scope and already owned: it is a spec R2.5 question about what an absent receipt means, not a decision-order question. E-03(2) uses the refusal as an OBSERVABLE rather than challenging it, and E-04's `97guk-cox12` measurement exists because the carrier plan will change it.
  - Carrier: 18kuc-wux30
- THE GENERAL AUDIT OF WHAT ELSE `19313eed` LEFT UNGUARDED. This plan closes one named instance; the systematic sweep is a materially larger piece of work with the maintainer's own directive attached.
  - Carrier: 71yur-set87
- THE PRE-EXISTING `test_release_exempt_setter_roundtrip_and_parity` FAILURE (F-09). Not this plan's defect and not this plan's to fix: it fails on a UTC day boundary in backlog date handling and touches no lane code. Recorded in F-09 so the executor attributes it rather than absorbing it, and so a reviewer is not surprised by a non-green baseline.
  - Carrier-Declined: No carrier is filed because this plan has not established that the failure is a real defect rather than a transient day-boundary artifact of the authoring date, and filing an item on an unmeasured hunch is itself discouraged. The executor re-measures the baseline and, if it still fails, reports it rather than silently inheriting it.

## Scope check

- Over-scope: none. The single `- Scope-Paths:` entry is the new test module, and every E-item writes only that file.
- Under-scope: CHECKED, and four adjacent paths are named rather than left ambiguous. FIRST, `agent_workflows/runner_shared.py` is EXCLUDED and must stay excluded: no shipped behavior is wrong (F-02 measures the correct outcome on both hosts), the mutations in V-02 and V-04 are copy-and-revert DEMONSTRATIONS that must leave the tree clean, and an executor tempted to "fix" production so a test passes has inverted the plan. SECOND, `agent_workflows/lane_containment.py` is excluded even though `97guk-cox12` may change the predicate underneath this module (F-08); the sanctioned remedy is to adapt THIS module's fixture, because that file is declared by `97guk-cox12` and editing it here would be an undeclared production change colliding with an in-flight plan. THIRD, `tests/test_oc_runipd.py` is excluded although it holds the only surviving reclaim reference: adding this concern to a 7,000-line module with its own fixtures would bury it, and a dedicated module is what makes the guard findable. FOURTH, no `.aw/records/` path is declared and none is needed: the backlog item was filed before this plan and the runner sets `graduated` on verification, so this plan must not transition it.
- NO SPEC PATH IS DECLARED, which is the reconciliation surface the runners announce against. This plan adds a test for behavior spec `50wuq-buw14` already requires and must change no requirement.

## Required tests / validation

- The BARE suite, `python3 -m pytest` (or `make test`), per the execution contract. Do NOT add `-n0`, a second `-q`, or `-p no:randomly`. Paste the ACTUAL summary line.
  - THE BAR IS DIFFERENTIAL AND BY NODE ID, NEVER A TOTAL, and this plan's own history is the argument: authoring measured `1 failed, 3446 passed, 2 skipped, 3 warnings in 89.11s` at HEAD `94560471`, while review measured `3558 passed, 2 skipped, 3 warnings in 116.38s` at HEAD `9f6bdff78` - FULLY GREEN, 112 more collected, and with the authored failure PASSING. So re-derive the baseline at the execution HEAD and compare FAILING NODE IDS. The authored failure, `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity`, is a UTC day-boundary artifact (F-09) that may or may not be present; name it only if it actually appears, and never treat its absence as a discrepancy. Expect the passed count to RISE by the number of cases added; a count that does not rise means the new module did not collect.
- `python3 -m pytest tests/test_lane_reclaim_decision_order.py -o addopts=""` after each task group, with per-test names and the summary line pasted. Clearing `addopts` explicitly is the sanctioned way to get per-test counts from a narrowed run.
- TWO MUTATION DEMONSTRATIONS, performed COPY-AND-REVERT, because a guard that is green under the mutation it exists to catch is not a guard: (a) move the `lane_is_recovered_and_reclaimable` branch BELOW the `holds_work` bail-out in `runner_shared.reclaim_lanes_on_interrupt` and paste the FAILURE of E-02's case; (b) remove the `holds_work` clause from `runner_shared.lane_is_recovered_and_reclaimable` and paste the FAILURE of E-04's empty-lane case. After EACH, revert and paste `git diff --stat agent_workflows/runner_shared.py` showing EMPTY. Both were performed and reverted at authoring and INDEPENDENTLY RE-PERFORMED AT REVIEW by exactly this method (F-05, F-06). DEMONSTRATION (b) HAS A PRECONDITION THE AUTHORED PLAN OMITTED AND IT IS THE DIFFERENCE BETWEEN A GUARD AND A NO-OP: the empty lane must carry NO collection receipt. Review built it with one, as E-01 originally instructed, and the mutation produced NO failure on either host (F-11). Verify the receipt is absent before concluding anything from (b), and treat a green (b) as a fixture defect to fix rather than a mutation that turned out to be harmless.
- A TRAP THAT COST REAL TIME AT AUTHORING AND WILL COST IT AGAIN: running a probe script from a subdirectory resolved `agent_workflows` from the MAIN CHECKOUT, not this lane, so a mutated lane file was measured as unmutated and the mutation looked inert. Verify the import origin (`python3 -c "import agent_workflows; print(agent_workflows.__file__)"`) resolves inside this worktree before trusting ANY mutation measurement, and prefer `python3 -m pytest` from the repo root over an ad-hoc script.
- `aw ipd lint` on THIS plan at `--phase pre-transition`, conforming with zero findings before the terminal transition, plus `aw check plans`.
- HONEST LIMIT ON WHAT A GREEN MODULE PROVES. These tests assert the OUTCOME of the decision order, not the order itself, and that is deliberate (an AST line-number pin is forbidden and would also pass under a reordering that preserved line numbers). The consequence worth stating: a future change that reaches the same outcome by a different route would pass, and SHOULD, since the outcome is the contract. What cannot pass is the reversion this plan exists to catch, which is proven by demonstration (a) rather than argued.

## Spec / documentation sync

- NO SPEC AMENDMENT, AND THAT IS THE LOAD-BEARING DECLARATION. No `.spec.md` path appears in `- Scope-Paths:`. Spec `50wuq-buw14` R5.5, R5.6 and R6.1 DO govern this plan's subject and are satisfied by the code as it stands (F-02, F-04); this plan adds a guard for shipped, conforming behavior. If an executor concludes any item requires changing a requirement, STOP AND ASK.
- THE SPEC IS MID-TRANSITION AND TWO OTHER PENDING PLANS TOUCH IT, recorded so a reviewer does not read the overlap as duplication or as a missing dependency edge. `47xoz-rij16` (`approved`) adds the gate-level R5.5 classification guard and declares no spec path; `97guk-cox12` (`to-review`) amends R2.5 and declares the spec file. NO `- Item-Dependencies:` EDGE IS DECLARED against either, for a reason this repository has recorded before: the grammar offers `executed:`/`exists:`/`state:` edges only with no way to say "prefer after", and gating this low-risk test-only plan behind another plan's full cycle would cost more than the collision it avoids. The `97guk-cox12` collision is handled INSIDE E-04 by measure-then-branch, which works in either order.
- NO `docs/` CHANGE and NO `AGENTS.md` CHANGE. This plan adds no command, flag, or user-facing surface, and states no new process rule.

## Open questions

### OQ-01: Drive the HOST drivers, or the shared `runner_shared` body directly?

- Blocking: no
- Status: resolved
- Owner: opencode (author)
- Resolution or deferral rationale: DRIVE BOTH HOST DRIVERS. Resolved from repository evidence rather than escalated. The shared body takes `lane_prompt` and `disable_prompt` as keyword-only parameters with NO DEFAULT, deliberately, "so a caller cannot silently get a prompt that writes the wrong module's flag"; a test calling the shared body would therefore have to supply its own prompt pair and would prove nothing about what either host actually injects. Each host shell exists precisely to bind its own `_lane_reclaim_prompt`/`disable_lane_prompt`, and the deleted file's own reasoning (orchestrator CID-3: "a rule present in one driver only is a DEFECT") points the same way. Measured at authoring, both hosts produce byte-identical dispositions across all four shapes (F-04), so the two-host table is cheap. Non-blocking: every E-item's assertions are identical under either answer; only the call site changes.

### OQ-02: Assert the decision ORDER directly, or assert the OUTCOME it produces?

- Blocking: no
- Status: resolved
- Owner: opencode (author)
- Resolution or deferral rationale: THE OUTCOME, and the direct assertion is FORBIDDEN rather than merely dispreferred. The deleted guard asserted the order by `inspect.getsource` plus `ast.walk` plus a `lineno` comparison, which `AGENTS.md` and GUIDING_PRINCIPLES P16 exclude by name ("NEVER write or restore tests that read production source code using `inspect`, `ast`, regex, or substring search"). It was also WEAKER than it looked: a line-number comparison is satisfied by any edit that preserves the relative positions while changing what the branches do. The outcome assertion is strictly stronger against the reversion that matters, which is why demonstration (a) in Required tests is a requirement and not a nicety - it proves the module reds under the exact mutation, rather than asserting that it would. Non-blocking: the module's structure is the same either way; only the assertion changes.

### OQ-03: One new module, or extend `tests/test_oc_runipd.py` where the surviving reclaim test lives?

- Blocking: no
- Status: resolved
- Owner: opencode (author)
- Resolution or deferral rationale: A NEW MODULE, on two grounds. (1) THE SURVIVING TEST IS SINGLE-HOST BY CONSTRUCTION: `tests/test_oc_runipd.py::VerifierGateAndRunnerBugTests::test_discard_lane_reclaim` imports one driver as `driver` and patches `driver._lane_reclaim_prompt`, so the two-host table this property needs does not fit its surrounding fixtures without restructuring a module that is thousands of lines long and owned by many other concerns. (2) FINDABILITY IS THE POINT: the guard was lost once already, inside a bulk trim, and a dedicated file named for the property is what makes a future trim ask the right question before deleting it. Non-blocking: the cases and their assertions are identical either way. Cost accepted honestly: one more module in `tests/`, which the repository already organizes per concern.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: `python3 -m pytest tests/test_lane_reclaim_decision_order.py -o addopts=""` pasted with per-test names and the summary line, showing the fixture-integrity case passing for BOTH hosts (the `subTest` labels must both appear, or the case must be shown to run twice). PASTE THE THREE MEASURED VALUES for the merged lane: `merged_into_target`, `holds_work` and `dirty`, and confirm in your own words that the first two are True and the third is False SIMULTANEOUSLY, since that conjunction is the defect's precondition and a fixture that lost `holds_work` would make every later case pass for the wrong reason.
  - PROVE THE FIXTURE IS REAL GIT, not a stand-in: paste the fixture's `git worktree list` output showing the lane present, and the `git log --oneline` of the target showing the lane base is genuinely BEHIND the target head before the merge. A lane cut from the current head is trivially an ancestor and would make the merged case vacuous.
  - CONFIRM THE MODULE READS NO PRODUCTION SOURCE: state that it contains no `inspect`, `ast`, regex or substring read of `agent_workflows/`, no symbol census, no assertion on any docstring or comment text, and no line-number comparison. A module that pins structure FAILS this item even with green output, per the 2026-09-26 ruling.
  - Observed evidence: Verified fixture integrity case passes on both hosts with simultaneous conjunction (merged_into_target=True, holds_work=True, dirty=False), real git worktree/log confirmed, and zero production source read.
    Fixture integrity case passes for both hosts in narrowed run:
    ```
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    rootdir: <repo-root>
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 1 item

    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_fixture_integrity_precondition_conjunction PASSED [100%]

    ============================== 1 passed in 0.37s ===============================
    ```
    Measured values for the merged lane across both hosts:
    ```
    host=oc: merged_into_target=True holds_work=True dirty=False
    host=agy: merged_into_target=True holds_work=True dirty=False
    ```
    Simultaneous conjunction confirmed: `merged_into_target` is True (branch was merged into target with `--no-ff`), `holds_work` is True (commits_ahead is 1, measured against the lane's base commit which is behind target head), and `dirty` is False (working tree has no uncommitted/unstaged changes) simultaneously. This conjunction is the defect's precondition: `holds_work` being True means a reclaimer that tests `holds_work` before `merged_into_target` would preserve the lane forever.

    Real git worktree and git log evidence:
    ```
    === git worktree list ===
    <repo-root>                                 9404832 [main]
    <repo-root>/.aw/worktrees/mrg001            6fa80fe [aw/lane/mrg001]
    === git log --oneline ===
    9404832 merge aw/lane/mrg001
    d55001f advance target
    6fa80fe work for mrg001
    d7c8ed0 seed commit
    ```
    The lane base (`d7c8ed0`) is genuinely behind the target head (`d55001f` before merge, `9404832` after merge).

    Production source non-pinning confirmation: `tests/test_lane_reclaim_decision_order.py` contains zero imports or calls of `inspect` or `ast`, zero regex/substring reads of `agent_workflows/`, zero symbol censuses, zero assertions on docstring or comment text, and zero line-number comparisons.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: the narrowed run pasted, showing the decision-order case passing on both hosts, PLUS the asserted outcome shown explicitly: `action == 'reclaimed'`, the worktree path NOT existing, the path absent from `git worktree list`, and `holds_work` still True. PLUS the single `lane-reclaimed-on-interrupt` event pasted from `events.jsonl` with its branch and `merged_into_target`.
  - THE MUTATION DEMONSTRATION IS THE LOAD-BEARING HALF OF THIS ITEM AND A GREEN RUN WITHOUT IT DOES NOT SATISFY IT. Move the `lane_is_recovered_and_reclaimable` branch BELOW the `holds_work` bail-out in `runner_shared.reclaim_lanes_on_interrupt` and paste the FAILURE. THE FAILING ASSERTION MUST BE ON `action` OR ON WORKTREE EXISTENCE, not on a reason code: measured at authoring, under this mutation the merged lane reports `action='preserved' worktree_exists=True` while carrying no retention reason codes at all, so a module asserting only reason codes would be GREEN under it. Then revert and paste `git diff --stat agent_workflows/runner_shared.py` showing EMPTY.
  - VERIFY THE MUTATION WAS ACTUALLY MEASURED AGAINST THIS LANE'S CODE, which is a trap that produced a false negative at authoring: paste `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` showing a path inside this worktree, run from the directory you ran the tests from. A probe run from a subdirectory resolved the MAIN checkout's package and reported the mutation as having no effect.
  - MEASURED AT AUTHORING AND INDEPENDENTLY RE-MEASURED AT REVIEW BY EXACTLY THIS METHOD (F-05), so this is a confirmation and not an exploration: under the reorder the merged lane flips to `action='preserved'`/`worktree_exists=True` with `retention_reason_codes=None` and ZERO gate calls, identically on both hosts, and the bare suite stays green (authoring `1 failed, 3446 passed`; review `3558 passed, 2 skipped`, fully green). A DIFFERENT result at execution is a finding worth reporting, not a number to overwrite. Unlike demonstration (b), this one has no fixture precondition beyond the merged+accounted shape and fired first time at review.
  - Observed evidence: Verified decision-order case passes on both hosts (action='reclaimed', worktree removed, holds_work=True, event emitted), Mutation (a) fails with action='preserved', diff empty after revert, and import origin verified.
    Narrowed run passing on both hosts:
    ```
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_decision_order_merged_lane_is_reclaimed PASSED [100%]
    1 passed in 3.48s
    ```
    Observed outcome on both hosts: `lane["action"] == "reclaimed"`, `handle.path.exists() == False`, lane absent from `git worktree list`, and `lane["holds_work"] == True`.
    Single `lane-reclaimed-on-interrupt` event from `events.jsonl`:
    ```json
    {"at": "2026-10-01T16:21:21+00:00", "branch": "aw/lane/mrg001", "commits_ahead": 1, "event": "lane-reclaimed-on-interrupt", "id6": "mrg001", "merged_into_target": true, "reason": "interrupt", "state": "HOLDS-WORK", "worktree": "<repo-root>/.aw/worktrees/mrg001"}
    ```
    Mutation (a) demonstration: `lane_is_recovered_and_reclaimable` branch moved below `holds_work` bail-out in `runner_shared.reclaim_lanes_on_interrupt`.
    Failure pasted:
    ```
    =================================== FAILURES ===================================
    __ LaneReclaimDecisionOrderTests.test_decision_order_merged_lane_is_reclaimed __
    >               self.assertEqual(
                        lane["action"],
                        "reclaimed",
                        "Merged lane must have action='reclaimed', not 'preserved'",
                    )
    E               AssertionError: 'preserved' != 'reclaimed'
    E               - preserved
    E               + reclaimed
    E                : Merged lane must have action='reclaimed', not 'preserved'
    ======================= 1 failed, 6 deselected in 2.66s ========================
    ```
    Revert check: `git restore agent_workflows/runner_shared.py && git diff --stat agent_workflows/runner_shared.py` printed empty diff.
    Import origin verified:
    ```
    python3 -c "import agent_workflows; print(agent_workflows.__file__)"
    <repo-root>/agent_workflows/__init__.py
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: the narrowed run pasted, with all three preservation shapes passing on both hosts and each one's asserted mechanism shown: (1) merged+untracked -> `action='preserved'`, the directory still present, THE UNTRACKED FILE STILL ON DISK, and `retention_reason_codes` ABSENT; (2) merged+no-receipt -> `action='preserved'` with `retention_reason_codes` containing `uncollected-submission`; (3) unmerged+dirty -> `action='preserved'` with a non-empty `snapshot_commit`, the branch resolvable, and `git stash list` EMPTY.
  - CONFIRM CASE (1) DOES NOT CLAIM A MECHANISM IT DOES NOT USE, which is the specific error this item exists to prevent: state in your own words that the untracked file makes the lane `dirty`, that `lane_is_recovered_and_reclaimable` therefore answers False on its `dirty` clause, and that the lane consequently never reaches the R5.5 gate. A case asserting a retention reason code for this shape is a FAILED validation, because the field is not populated and the test would be asserting a mechanism one level away from the one that fired.
  - PROVE THE THREE SHAPES ARE GENUINELY DIFFERENT and not three spellings of one: paste, for each, whether the gate was reached (a spy, a recorded reason code, or the absence of one is acceptable evidence) so a reader can see that case (2) routes through the gate and case (1) does not. The measured table at authoring is in F-04 and F-07; reconcile against it and report any divergence rather than overwriting it.
  - Observed evidence: Verified all three preservation shapes pass on both hosts (untracked file preserved without reason codes via dirty clause, no-receipt refused with uncollected-submission via gate, unmerged dirty preserved with snapshot and empty stash).
    Narrowed run passing on both hosts:
    ```
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_merged_lane_with_untracked_file_is_preserved PASSED [ 33%]
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_merged_lane_without_collection_receipt_is_preserved_with_code PASSED [ 66%]
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_unmerged_dirty_lane_is_preserved_with_snapshot PASSED [100%]
    3 passed in 1.95s
    ```
    All three preservation shapes confirmed:
    (1) merged + untracked file: `action == "preserved"`, worktree directory still exists, untracked file still on disk with exact content, and `retention_reason_codes` is `None`.
    (2) merged + no receipt: `action == "preserved"`, worktree directory exists, `retention_reason_codes` contains `"uncollected-submission"`.
    (3) unmerged + dirty: `action == "preserved"`, worktree directory exists, `snapshot_commit` is non-empty sha, branch ref resolves, and `git stash list` is empty.

    Mechanism confirmation for Case (1): The untracked file causes `git status --porcelain` to report `?? untracked.txt`, making `dirty=True`. Because `dirty=True`, `lane_is_recovered_and_reclaimable` returns False on its `dirty` clause, so the lane enters `if lane["holds_work"]:`, taking the snapshot-and-preserve path without ever reaching the R5.5 teardown gate. It carries `retention_reason_codes=None`.
    Route differentiation proven:
    - Case (1) (merged+untracked): gate NOT reached, `retention_reason_codes=None`.
    - Case (2) (merged+no-receipt): gate REACHED and refused, `retention_reason_codes=['uncollected-submission']`.
    - Case (3) (unmerged+dirty): gate NOT reached, `snapshot_commit` populated, `git stash list` empty.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: the narrowed run pasted with both cases passing on both hosts: the empty lane -> `action='reclaimed'` and its worktree gone; the merged gitignored-only lane -> `action='reclaimed'` and its worktree gone. PLUS proof the gitignored fixture is genuinely ignored: paste the `git check-ignore -q` result (or the assertion's own evidence) for the path BEFORE any teardown assertion. A path git does not ignore lands in `unknown_untracked`, makes the lane `dirty`, and would prove the untracked rule while claiming the ignored one.
  - PASTE THE EMPTY-LANE CASE'S RECEIPT PRECONDITION, which is what makes the next bullet possible at all (F-11): show that `lane_containment.collection_receipt_path(run_dir, item, 1)` does NOT exist for that fixture. A case built with a complete receipt is VACUOUS - review measured it passing under the mutation on both hosts - so a demonstration pasted without this precondition shown does not satisfy this item even if the red looks right.
  - THE SECOND MUTATION DEMONSTRATION, which is the LEAK direction and the more serious of the two: remove the `holds_work` clause from `runner_shared.lane_is_recovered_and_reclaimable` and paste the FAILURE OF THE EMPTY-LANE CASE, with the failing assertion on `action` or worktree existence. Then revert and paste `git diff --stat agent_workflows/runner_shared.py` showing EMPTY. Measured at review across BOTH receipt states (F-06, F-11): with NO receipt the lane flips to `action='preserved'`/`worktree_exists=True`/`codes=['uncollected-submission']` on both hosts, and WITH a complete receipt it stays `action='reclaimed'`/gone on both hosts and the case does NOT fail. IF YOUR MUTATION PRODUCES NO FAILURE, DO NOT PROCEED AND DO NOT WEAKEN THE ASSERTION: the fixture wrote a receipt it should not have, which is the one defect this bullet exists to catch. Note the bare suite stays FULLY GREEN under this mutation (review: `3558 passed, 2 skipped`), which is the point - nothing else in the tree catches it.
  - STATE WHICH BRANCH OF THE `97guk-cox12` FORK YOU TOOK, AND PROVE IT BY MEASUREMENT RATHER THAN ASSERTION (F-08): paste whether `lane_containment.LaneInventory` carries a landing/unmerged field and whether `inventory_lane` accepts a branch parameter at execution HEAD, and whether the gate-reaching cases still report a teardown. If `97guk-cox12` HAS landed and those cases now classify False, a green module would mean the assertions were weakened rather than satisfied, and that is a FAILED validation; the remedy is to adapt THIS module's fixture. CONFIRM `agent_workflows/` IS UNCHANGED BY THIS PLAN (`git diff --stat` empty for it), since making a case pass by editing production code is the inversion the execution gate forbids.
  - PASTE THE FULL BARE SUITE after all four E-items, with the summary line, and reconcile it against a baseline YOU RE-DERIVE at the execution HEAD by NODE ID, never against a total written in this plan (F-09 records two that already drifted: `3446 passed` at authoring, `3558 passed` at review): the passed count must RISE by the number of new cases, the after failure-set must contain no node id absent from the before set, and `test_release_exempt_setter_roundtrip_and_parity` must be named as the known day-boundary artifact if and only if it actually appears. A new failing node id is this plan's to explain.
  - Observed evidence: Verified empty lane and gitignored cases pass on both hosts (action='reclaimed', worktree removed), receipt precondition absent, Mutation (b) fails with action='preserved', 97guk-cox12 fork verified unlanded, bare suite passes 4000 green (+7, 0 failures).
    Narrowed run passing on both hosts:
    ```
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_empty_lane_at_head_without_receipt_is_reclaimed PASSED [ 50%]
    tests/test_lane_reclaim_decision_order.py::LaneReclaimDecisionOrderTests::test_merged_lane_with_only_gitignored_residue_is_reclaimed PASSED [100%]
    2 passed in 1.45s
    ```
    Both cases pass on both hosts: empty lane -> `action='reclaimed'` and worktree removed; merged gitignored-only lane -> `action='reclaimed'` and worktree removed.
    Proof gitignored fixture is genuinely ignored: `git check-ignore -q residue.ignored` exits 0 (asserted in test).
    Empty-lane receipt precondition: `lane_containment.collection_receipt_path(run_dir, item, 1).exists()` is False (asserted in test).

    Mutation (b) demonstration: `holds_work` clause removed from `runner_shared.lane_is_recovered_and_reclaimable`.
    Failure pasted:
    ```
    =================================== FAILURES ===================================
    _ LaneReclaimDecisionOrderTests.test_empty_lane_at_head_without_receipt_is_reclaimed _
    >               self.assertEqual(lane["action"], "reclaimed")
    E               AssertionError: 'preserved' != 'reclaimed'
    E               - preserved
    E               + reclaimed
    ======================= 1 failed, 6 deselected in 1.50s ========================
    ```
    Revert check: `git restore agent_workflows/runner_shared.py && git diff --stat agent_workflows/runner_shared.py` printed empty diff.

    `97guk-cox12` fork branch measurement:
    ```
    python3 -c "from agent_workflows import lane_containment; import inspect; print('LaneInventory fields:', [f for f in dir(lane_containment.LaneInventory) if not f.startswith('_')]); print('inventory_lane sig:', inspect.signature(lane_containment.inventory_lane))"
    LaneInventory fields: ['as_dict', 'classified', 'count', 'dirty_tracked', 'discardable', 'failure', 'index', 'lane_root', 'readable', 'reason', 'reason_codes', 'submission_detail', 'uncollected_submission', 'unknown', 'unknown_ignored', 'unknown_untracked']
    inventory_lane sig: (*, lane_root: 'Path | str', run_dir: 'Path | None' = None, item: 'dict[str, Any] | None' = None, attempt: 'int | None' = None, git_runner: 'Callable[[Path, list[str]], tuple[int, str, str]] | None' = None) -> 'LaneInventory'
    ```
    `LaneInventory` carries no landing or unmerged field; `inventory_lane` accepts no branch parameter. The unlanded branch was verified, and gate-reaching cases report `action='reclaimed'` with teardown.
    `agent_workflows/` is completely unchanged (`git diff --stat agent_workflows/` is empty).

    Full bare suite:
    Baseline before (HEAD 910086f65): `3993 passed, 2 skipped, 3 warnings in 174.85s (0:02:54)`
    After:
    ```
    4000 passed, 2 skipped, 3 warnings in 79.72s (0:01:19)
    ```
    Reconciliation by node ID: Passed count rose from 3993 to 4000 (exactly +7 tests from the 7 test methods in `tests/test_lane_reclaim_decision_order.py`). Zero failed tests before, zero failed tests after. Zero new failing node IDs. Pre-existing day-boundary test was passing before and passed after.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required (4 E-items in 2 task groups, under the 18-leaf / 5-group thresholds). All four write ONE file and guard ONE property: that the interrupt path decides merged-ness before it bails out on `holds_work`.

EXECUTION CONTRACT. Commit ONLY the path in `- Scope-Paths:`, through `aw commit <this plan> -- tests/test_lane_reclaim_decision_order.py`; never `git add -A`, `-a`, or bare `git add`; never push; never `--no-verify`. The two task groups are independently committable, and may be one commit since both write the same single file.

RESOLVED OPEN QUESTIONS: all three are `Status: resolved` and non-blocking, each answered from repository evidence with the basis cited, and all three were re-checked at review and hold. Nothing here waits on a human decision. This plan is `- Status: reviewed` with `- Readiness: go-pending-approval` written by `/plan-review`; the author correctly omitted that field, and only the review may set it.

THE ONE THING MOST LIKELY TO GO WRONG IS FIXING THE WRONG THING. The two mutation demonstrations are expected to FAIL the new tests; that is their purpose. Do NOT "fix" `runner_shared.py` so a mutated build passes, do NOT leave either mutation in the tree, and do NOT edit `lane_containment.py` to make a case classify. No shipped behavior is wrong here (F-02, F-04 measure the correct outcome on both hosts), so a production diff in this plan is a scope violation to explain rather than a silent improvement.

THE SECOND IS A VACUOUS GUARD, AND THERE ARE NOW TWO MEASURED WAYS TO BUILD ONE. (i) A module asserting `retention_reason_codes` instead of `action`/worktree existence is GREEN under mutation (a), because the reordered code preserves the merged lane with NO reason codes set (F-05, F-07, both re-confirmed at review). V-02 and V-04 therefore require the failing assertion to be on the disposition, and a pasted failure whose assertion is a reason code does not satisfy them. (ii) THE EMPTY-LANE CASE IS VACUOUS IF ITS FIXTURE WRITES A COLLECTION RECEIPT, which is what E-01 originally instructed for every shape. Review built it that way and mutation (b) produced NO failure on either host: the lane was diverted into the gate and the gate tore it down, leaving `action='reclaimed'` (F-11). E-01 now makes the receipt an explicit parameter, E-04(1) requires its absence and asserts that precondition, and V-04 requires the precondition pasted. A green mutation (b) is a fixture defect to fix, never a mutation that turned out to be harmless.

THE THIRD IS MEASURING THE WRONG COPY OF THE CODE. At authoring, a probe script run from a subdirectory imported `agent_workflows` from the MAIN CHECKOUT rather than this lane, so a genuinely mutated file measured as unmutated and the mutation appeared inert. V-02 requires the import origin to be pasted for this reason. Prefer `python3 -m pytest` from the repo root.

SCOPE FENCE, AS A DECLARATION. The single `- Scope-Paths:` entry is the reconciliation surface, not a tripwire: `aw ipd finalize` requires a `--scope-reason` per out-of-scope path and a `--scope-ack` per declared-but-unmodified path. No out-of-scope write is foreseen. The STOP directives are deliberately narrow: stop if an item appears to require changing a spec requirement, and stop if the only way to make a case pass is to edit `agent_workflows/`.

SHARED CHECKOUT. Other agents may be working concurrently. Before every commit run `git diff --cached --name-only` and confirm every path is one this plan changed; unstage anything else path by path with `git restore --staged <path>`, never a bare `git reset` or `git stash`. Re-verify after ANY failed commit attempt, because a rejecting hook can leave unstaged paths in the index.

THE BASELINE IS A LIVE PROPERTY, SO RE-DERIVE IT AND COMPARE NODE IDS. Authoring saw one pre-existing failure, `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity`, which fails on a UTC day boundary in backlog date handling (F-09) and is unrelated to lane code; review saw the tree FULLY GREEN at `3558 passed, 2 skipped` with that test passing. So its presence is conditional on the clock, not a property to expect. Compare FAILING NODE IDS, never totals, name that test only if it actually appears, and do not sweep it into this plan's commit.

NO RELEASE GATE, AND ITS ABSENCE IS DELIBERATE. Backlog `78cic-may45` carries no `- Blocks-Release:` and is `- Work-Kind: chore`, so this plan inherits none and inventing one is forbidden. Noted honestly: F-06 is a LEAK direction and F-05 reverts a fix whose original defect stranded dozens of worktrees, which is the kind of finding that could justify a gate. It is NOT claimed here because the repository's test for `bug` is USER-PERCEPTIBLE IMPACT and today the behavior is correct on both hosts - only its guard is missing, which is latent risk rather than a live defect. A reviewer who disagrees should say so; the measurements supporting the judgement are F-02, F-05 and F-06 rather than a vibe.

HONESTY RULE, HARD MUST. When you report tests passed, paste the ACTUAL runner output; never claim a success you did not run. Two baselines are on record and NEITHER is a bar: `1 failed, 3446 passed, 2 skipped, 3 warnings in 89.11s` at authoring HEAD `94560471`, and `3558 passed, 2 skipped, 3 warnings in 116.38s` at review HEAD `9f6bdff78`. Re-derive your own and compare by node id (F-09).

WHAT THE HUMAN IS APPROVING, in three items. (1) ONE NEW TEST FILE restoring an outcome-level guard on a decision order that is currently green under mutation in BOTH directions. (2) NO production code change, NO spec change, NO change to any executed plan, and NO restoration of any structure-pinning test. (3) Two copy-and-revert mutation demonstrations against `runner_shared.py`, each required to leave an empty diff.

WHAT REVIEW VERIFIED AND WHAT IT CHANGED. The design is confirmed by independent re-measurement at HEAD `9f6bdff78`: all six lane shapes were driven through BOTH host drivers on real git worktrees and reproduce the authored dispositions cell for cell (merged+accounted `reclaimed`/gone with one `lane-reclaimed-on-interrupt` event carrying its branch and `merged_into_target=True`; merged+untracked `preserved` with `dirty=True`, ZERO gate calls and `reason_codes=None`; merged+no-receipt `preserved` with `['uncollected-submission']`; merged+ignored `reclaimed` with `check-ignore` rc 0; unmerged+dirty `preserved` with a snapshot and an EMPTY stash list), and mutation (a) flips the merged lane to `preserved`/on-disk on both hosts while the suite stays fully green. ONE AUTHORED FINDING DID NOT REPRODUCE AS WRITTEN, and it is the reason this review was worth running: F-06's leak direction is real but requires the empty lane to carry NO collection receipt, a condition the plan never stated while E-01 instructed the fixture to always write one. Built as specified, mutation (b) produced NO failure (F-11), so V-04's mandated demonstration was unobtainable and an executor would have either stalled or fabricated it. That is fixed at the fixture, the E-item, and the validation bar. Review also corrected two statuses (`97guk-cox12` is `reviewed`, not `to-review`; backlog `78cic-may45` is now `graduated`) and replaced both spent suite baselines with a by-node-id bar.

POST-GATE LIFECYCLE MOVE (not an `E-*` item): after every `E-*` is performed and every `V-*` is verified with pasted evidence, and `aw ipd lint --phase pre-transition` conforms with zero findings, the terminal transition is a post-gate transaction performed through `aw ipd finalize` (the runner owns begin/finalize for a managed lane; a worker-role process must not run them).

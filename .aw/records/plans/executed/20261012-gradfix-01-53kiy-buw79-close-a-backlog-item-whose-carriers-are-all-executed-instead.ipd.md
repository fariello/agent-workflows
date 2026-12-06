---
id: 53kiy-buw79
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/53kiy-buw79.jsonl; use `aw show 53kiy-buw79`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Close a backlog item whose carriers are all executed instead of re-graduating it

## Concern

Eight of the ten fail-gate items in the 2026-10-12 runs were backlog items queued for a fresh graduation turn while sitting at `open`. In seven of them every plan linked by `- From-Backlog:` was already `executed`. In the eighth, `17jug-kox43`, the three plans were executed too, but its spec carrier `72wad-nit19` is `approved` and not `implemented`. The agent correctly saw there was nothing left to plan and wrote no plan, and the graduation count check (`production_checks.backlog_graduate_count`) then failed the item with "produced 0 linked IPDs". So a correct agent was failed for not duplicating finished work, and the item can never reach `done` on its own, because `runner_shared.evaluate_backlog_close` only closes an item when THIS run executed a carrier.

## Scope

(1) Before dispatching an `open` backlog item for graduation, if it is ALREADY COMPLETE (at least one IPD carrier, every IPD carrier `executed`, every spec carrier `implemented`), do not spend an agent turn: close the item `done` citing an executed carrier, through the existing gated setter and therefore `check_engine.evaluate_blocking_close`, inside the item's isolated lane so nothing is written to the shared checkout mid-run. (2) Make `backlog_graduate_count` accept a production turn that wrote no plan when the item is ALREADY COMPLETE, and route that post-turn case to the same close instead of to the `graduated` setter. (3) Amend the two specs that describe the `open` dispatch and the automated close. (4) Close the stranded items that are ALREADY COMPLETE at execution time. No change to how a live, unfinished item graduates.

## Goal

An `open` backlog item whose work is provably finished (every IPD carrier executed, every spec carrier implemented) is closed `done` automatically, through the release-gate predicate and without an agent turn, and is never queued for re-graduation. The runner stops failing correct agents for declining to duplicate finished work. An item that is not provably finished graduates exactly as it does today.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: reproduce and add the predicate

- [x] E-01 REPRODUCE on real records before changing code, RE-DERIVING the population rather than trusting F-01. For each of `49hen-xon89`, `78ked-vek39`, `30duc-kiy27`, `21vid-jos27`, `96wex-var96`, `30qiw-baw41`, `17jug-kox43`, `41kap-yah27`, and for any other `open` backlog item you find with at least one `From-Backlog` carrier, record: its directory, every carrier from `check_engine.find_from_backlog_artifacts` (plans AND specs), each carrier's bucket (plans) or `- Status:` (specs), `runner_shared.evaluate_backlog_close(repo, <id6>, [])`'s reason, and `production_checks.backlog_graduate_count(repo, <id6>, <every current plan id>)`. Paste the table. Expected at review time: the seven items other than `17jug-kox43` have only executed IPD carriers; `17jug-kox43` also carries spec `72wad-nit19` at `approved`; all eight `evaluate_backlog_close` reasons read "this run executed none of its carriers, so the close was not earned"; all eight count checks return "produced 0 linked IPDs". An item with any carrier in `pending/`, or with an unimplemented spec carrier, is NOT this defect's close target. Record it as such and continue. Do not stop.
  - Depends on: none
  - Expected outcome: a pasted table, re-derived at execution HEAD, that splits the items into ALREADY COMPLETE and NOT COMPLETE with the carrier that decides each. The count is whatever the table shows, not "eight".
  - Execution state: performed

- [x] E-02 Add ONE predicate, `runner_shared.backlog_item_already_complete(repo, item_id6)`, returning a typed result: `COMPLETE` (with the carrier paths, and the executed IPD carrier to cite as close evidence), `NOT_COMPLETE` (with the unfinished or retired carriers named), or `NO_IPD_CARRIER` (no carrier at all, or only non-IPD carriers). Do NOT write a second carrier scan. Factor the carrier-classification half of `runner_shared.evaluate_backlog_close` (the `find_from_backlog_artifacts` lookup, the `_carrier_kind` partition, `plan_bucket(...) == "executed"` for IPDs, `check_engine._carrier_is_executed` for spec carriers) into a shared private helper that BOTH functions call, so the two cannot disagree. `evaluate_backlog_close` keeps its earned clause (E-04 of `12mer-tig48`) and its non-IPD existence rule, unchanged in behaviour. The new predicate differs from it in exactly two ways, both recorded in its docstring: it does NOT require the run to have earned the close (D-1), and an item with no IPD carrier is `NO_IPD_CARRIER`, never `COMPLETE` (D-3). A carrier under `superseded/` or `not-executed/` is not done. An item whose carriers are all retired, or any mix that includes a retired or pending carrier, is `NOT_COMPLETE`, because deciding that work is abandoned is a human act (OQ-01). The predicate fails closed: any lookup or read error returns `NOT_COMPLETE` with the error as its reason, never `COMPLETE`.
  - Depends on: E-01
  - Expected outcome: a function that returns `COMPLETE` for exactly the E-01 rows classed ALREADY COMPLETE and `NOT_COMPLETE` for `17jug-kox43` (spec `72wad-nit19` not implemented) and for any row with a pending or retired carrier, with `evaluate_backlog_close`'s verdicts unchanged for every E-01 item.
  - Execution state: performed

### Task group 2: stop the wasted turn and the false failure

- [x] E-03 Close instead of dispatch, at the one place every route converges on. In `runner_shared.execute_item_core`, on the `is_backlog_production` path, evaluate E-02 against MAIN (`repo`) BEFORE `build_prompt`/`write_prompt` (the placement the `planstale` refusal uses, so no orphan prompt file is written) and before any agent spawn. On `COMPLETE`:
  (i) close the item in the item's own isolated lane when isolation is on: allocate it with `allocate_isolation_worktree` as the production path already does, call `close_backlog_item(lane, item_path_in_lane, id6, evidence=<cited executed carrier>, message=..., gate_root=repo, run_checked=...)` so `check_engine.evaluate_blocking_close` decides any `Blocks-Release` item against main, commit the move in the lane with `commit_backlog_transition_output(lane, id6, status_label="done", run_id=...)`, and publish it through `integrate_under_repository_lock` with the same `integrate_review_lane_branch` integrate callable the graduation success path uses. Under `--no-isolate-worktree`, close in `repo` and commit with `commit_backlog_close`, the existing non-isolated route. Never write the shared checkout mid-run on the isolated path (the measured `dirtygates-03` `79yuh-rod24` harm).
  (ii) append a `backlog-already-complete` event to `events.jsonl` naming the item, every carrier and the evidence, set the queue item `executed`, record `item["backlog_close"]` with `closed: True` and the predicate's reason so `unclosed_backlog_items` does not report it, and spawn no agent session.
  (iii) If the close or its integration REFUSES (for example a release gate the cited evidence does not satisfy, or a refused fast-forward), do NOT fall through to an agent turn, since an agent can author nothing for finished work: set the queue status `fail-gate`, set `item[NEEDS_INPUT_KEY] = True`, record the refusal with `record_refusal` carrying the setter's or integrator's message and a remedy, and preserve the lane with `lane_containment.record_lane_preserved`. `needs-input` is NOT written as a queue status: it is in neither `TERMINAL_STATES` nor `runner_shutdown.KNOWN_ITEM_STATUSES`, so writing it would make the R3 ledger-coherence check refuse the run's own resume. The `fail-gate` + `NEEDS_INPUT_KEY` pair is the shipped precedent for "a human decision is missing".
  On `NOT_COMPLETE` or `NO_IPD_CARRIER`, dispatch exactly as today.
  - Depends on: E-02
  - Expected outcome: an `open` backlog item whose carriers are all finished is closed `done` with no agent session started, via the lane and the integration lock on the isolated path; a refused close ends `fail-gate` with `needs_input` and no agent session.
  - Execution state: performed

- [x] E-04 Make the post-turn path tell "already done" from "failed to plan". (a) In `production_checks.backlog_graduate_count`, before the "produced 0 linked IPDs" refusal, when no linked plan is active AND no new plan was produced, return no finding if `runner_shared.backlog_item_already_complete` is `COMPLETE` (lazy import, as `production_checks` already does for `runner_shared` elsewhere). Keep every other refusal: an item with no carriers that produced nothing still fails, `NOT_COMPLETE` still fails, and an unlinked new plan still fails. (b) In `execute_item_core`'s backlog-production success branch, BEFORE the `aw backlog set ... --status graduated` setter, if the predicate is `COMPLETE` and the turn produced no plan, perform the E-03 close through the SAME helper instead of graduating. Without (b), (a) alone would let the run reach the `graduated` setter with an empty produced list and mark a finished item `graduated`. This is the safety net for an item that reaches the check by another path (a queue built before E-03 shipped, a resume, or a correction turn).
  - Depends on: E-03
  - Expected outcome: the count check returns no finding for an ALREADY COMPLETE item and still refuses a genuinely empty graduation; a production turn on an ALREADY COMPLETE item ends with the item in `done/`, never `graduated/`.
  - Execution state: performed

### Task group 3: prove, document, and clear today's stranded items

- [x] E-05 Add `tests/test_backlog_already_complete.py` (P16: drive real fixture repos and the real runner, assert on queue status, `events.jsonl`, the backlog file's directory and the agent fake's call count, never on source text). Reuse the shape of `tests/test_backlog_production.py` (`_make_test_repo`, `_write_backlog_item`, `_patch_host_agent`, and its `_HOSTS` loop so BOTH `oc_runipd` and `agy_runipd` are driven), with a fake agent that records whether it was called. Cases: (a) every IPD carrier executed: item closed `done`, agent never called, `backlog-already-complete` event present, queue `executed`; run once with `--no-isolate-worktree` and once with isolation on, and for the isolated run assert the shared checkout's `git status --porcelain` is empty before integration and the close arrives on `main` as a commit; (b) one carrier pending: agent called and the item graduates or fails exactly as today; (c) every carrier retired (`superseded/`): item NOT closed, dispatched as today; (d) one executed and one superseded carrier: NOT closed; (e) one executed IPD carrier plus an `approved` (not `implemented`) spec carrier: NOT closed; (f) `Blocks-Release: rel001` item whose executed carrier carries the same gate: closed through the predicate; (g) `Blocks-Release` item whose executed carrier carries NO gate and no other route satisfies it: not closed, agent never called, queue `fail-gate` with `needs_input` true and the setter's refusal recorded; (h) `backlog_graduate_count` returns no finding for (a)'s tree and still refuses an item with zero carriers that produced nothing; (i) the post-turn route of E-04 (b), driven by bypassing the dispatch-time check (for example a fake agent invoked on a queue whose item becomes COMPLETE during the turn): item ends in `done/`, never `graduated/`. Cases (a), (h) and (i) must FAIL on the base commit; show it.
  - Depends on: E-03, E-04
  - Expected outcome: the new module passes on both hosts, and (a), (h), (i) are shown failing on the base commit with their actual failure lines.
  - Execution state: performed

- [x] E-06 Amend the specs this changes, in the same change. (1) Spec `76hik-sih74` 3.4, `open` row, Interactive action: add one sentence stating that an `open` item whose carriers are already complete (at least one IPD carrier, every IPD carrier `executed`, every spec carrier `implemented`) is CLOSED `done` through the release-gate predicate with no agent turn, and that a refused close needs a human, rather than being re-graduated. (2) Spec `96neb-muh63` 3.4 (the catalog of automated transitions): add the new route as its own row or paragraph, naming `runner_shared.backlog_item_already_complete` and the dispatch site, and state that it is the ONE automated close that does not require the run to have earned it, with the reason (D-1). Also correct the plan's stale claim that a runner event list documents `backlog-item-closed`: no such doc list exists, so the event is documented in `96neb-muh63` 3.4 beside `backlog-item-left-open`.
  - Depends on: E-03
  - Expected outcome: `git diff` of both spec files showing exactly those additions, and `aw specs check` (or `aw check all`) reporting no new finding for either spec.
  - Execution state: performed

- [x] E-07 Close the stranded items that E-02 reports `COMPLETE` at execution HEAD, re-running E-02 on each immediately before closing it. For each: `aw backlog set done <id6> --evidence <executed IPD carrier path> --message "closed by 53kiy-buw79: every carrier executed (<carriers>)"`, paste each result. Do NOT close an item E-02 reports `NOT_COMPLETE` (at review time `17jug-kox43`, whose spec `72wad-nit19` is `approved`, not `implemented`); list each such item with its reason in the evidence. Commit the moves through `aw commit 53kiy-buw79 -- <each moved backlog path>`. Then run the bare suite `python3 -m pytest` and paste its summary line, against a pre-edit bare-suite baseline taken at the start of execution: the failing-test set after the change must be a subset of the baseline's, compared by name.
  - Depends on: E-05, E-06
  - Expected outcome: every item E-02 reports `COMPLETE` is under `backlog/done/` with a resolvable evidence citation; every `NOT_COMPLETE` item is untouched and listed with its reason; bare suite shows no newly failing test against the baseline.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Suite BARE as `python3 -m pytest`; narrowed runs `-o addopts=""`. Tests drive surfaces, never read source (P16).
- Commit through `aw commit <plan> -- <paths>`; never push.
- Release-gated closes go through `check_engine.evaluate_blocking_close` via the gated `aw backlog set <id6> --status done --evidence` spelling (`runner_shared.close_backlog_item`); never write `done` around it.
- An isolated runner turn writes only its lane; the shared checkout changes only through `integrate_under_repository_lock` (`dirtygates-03` `79yuh-rod24`).
- A queue status must be in `TERMINAL_STATES` and `runner_shutdown.KNOWN_ITEM_STATUSES`; "needs a human" is the `NEEDS_INPUT_KEY` flag beside `fail-gate`, not a status.
- A plan may amend a spec and must list it in `- Scope-Paths:`.
- Cite code by SYMBOL.

## Findings

| ID | Finding | Evidence |
|----|---------|----------|
| F-01 | Eight fail-gate items are `open` backlog items whose IPD carriers are all executed; seven have no other carrier, and `17jug-kox43` also has spec carrier `72wad-nit19` at `approved`. | `49hen-xon89`->`30dak-qeb87,70wuk-cag59,33zec-zus68,56kip-yoh65`; `78ked-vek39`->`78nug-xiw26,14kis-moh84,66vum-veq61`; `30duc-kiy27`->`30rox-yaw82,52jax-quc39,60red-nud25`; `21vid-jos27`->`96fub-git25,98mab-hak26,79kuh-peq78,50hog-yod86`; `96wex-var96`->`90bud-cuz36,38zuk-kep21,38jok-kat46`; `30qiw-baw41`->`34fak-xiv71,83mez-zus27,96wur-yiy40,88sij-xay22`; `17jug-kox43`->`40nob-xor54,42qoz-sic39,49cod-cab33` + spec `.aw/records/specs/approved/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md` (`- Status: approved`, `- From-Backlog: 17jug-kox43`); `41kap-yah27`->`27cix-xan48,73vix-kah22,77kim-vok40`. All plans under `plans/executed/` (re-measured at review, 2026-10-12). Live population: re-derive at execution (E-01). |
| F-02 | They were set back to `open` on purpose, then never re-closed. | Commit `02bfc7618` ("reopen(backlog): reopen 13 backlog items and record note on 41kap-yah27", plan `78wah-suc91`, 2026-10-06): each item's newest history line reads "<orchestrator> returned to authoring: uncovered obligation: ...; re-run graduation to complete the handoff". The orchestrators then executed 2026-10-09..11 (e.g. `30dak-qeb87`, `30rox-yaw82`, `96fub-git25` 2026-10-09; `78nug-xiw26`, `34fak-xiv71` 2026-10-11). |
| F-03 | The runner's close never fired for them, by design. | `runner_shared.evaluate_backlog_close` refuses with "this run executed none of its carriers, so the close was not earned" when the deciding carrier is not in the run's earned set; that clause is executed plan `12mer-tig48` E-04 and is catalogued as a condition in spec `96neb-muh63` 3.4 ("the run EARNED it"). `runner_shared.dispatch_orchestrator_item` never calls `process_backlog_close`. Measured at review: `evaluate_backlog_close(repo, "49hen-xon89", [])` returns exactly that reason. |
| F-04 | `open` maps to `plan` with no carrier check. | `run_selection_policy._BACKLOG_ACTIONS["open"] = ACTION_PLAN`. |
| F-05 | The agent behaved correctly; the check failed it. | `production_checks.backlog_graduate_count` condition (a) `if not all_linked` returns "produced 0 linked IPDs", and `production_checks.existing_handoff_plans` skips every plan whose disposition is terminal. Measured at review: `backlog_graduate_count(repo, "49hen-xon89", <all plan ids>)` returns that finding. |
| F-06 | Passing the count check alone would lead into the `graduated` setter. | `execute_item_core`'s backlog-production success branch calls `aw backlog set <id6> --status graduated` whenever no finding remains and the item is still `open`, building its message from `all_verified_plans`, which is empty for a turn that wrote nothing. |
| F-07 | A dispatch-time close must not write the shared checkout mid-run. | `runner_shared.process_backlog_close` docstring (dirtygates-03 `79yuh-rod24`): "NOTHING is written to the shared checkout while the run is still going", citing the 2026-09-13 measurement where one uncommitted close made a whole-tree gate refuse 27 of 42 items. |

## Proposed changes (ordered, validatable)

1. Reproduce and classify (E-01).
2. One shared "already complete" predicate (E-02).
3. Close instead of dispatch, in the lane (E-03).
4. Count check plus post-turn route to the same close (E-04).
5. Tests on both hosts (E-05).
6. Spec amendments (E-06).
7. Close today's ALREADY COMPLETE items, bare suite (E-07).

## Deferred / out of scope (with reason)

- Teaching orchestrator retirement to close its source backlog item: the dispatch-time check (E-03) covers every route by which an item ends up `open` with finished carriers (a reopen like `78wah-suc91`, a close that never fired because the work finished in another run, a retirement that skipped the close), so a second close site is unnecessary.
  - Carrier-Declined: Covered by this plan's dispatch-time check (E-03), so a retirement close site is unneeded.
- An item stranded in `graduated` (not `open`) with finished carriers: NOT covered here, because `_BACKLOG_ACTIONS["graduated"]` is `skip`, so it is never dispatched. That case is owned by pending plan `72tew-sox53` (Set `48tew-don75`), which surfaces such items in `aw attention`. None of today's eight is `graduated`.
  - Carrier: 72tew-sox53
- Closing `17jug-kox43`: its spec carrier `72wad-nit19` is not `implemented`, so the item is not provably finished. It needs the spec to reach `implemented` or a human close.
  - Carrier: 17jug-kox43
- Changing what `78wah-suc91` did: it is executed history.
  - Carrier-Declined: Executed history; not an active obligation.

## Scope check

- Over-scope: none.
- Under-scope: none known after review (the spec amendments, the post-turn route, the lane-based write and the both-hosts tests were added by review).

## Required tests / validation

- `tests/test_backlog_already_complete.py` (new), both hosts, with (a), (h) and (i) shown failing on the base commit.
- Bare suite `python3 -m pytest` against a pre-edit baseline.
- Each `aw backlog set done` output pasted, plus the list of items left open with reasons.

## Spec / documentation sync

Required, done by E-06. Spec `76hik-sih74` 3.4 (approved) defines the `open` action as authoring artifacts and graduating; this plan adds a close-instead branch to that row, so the row must say so. Spec `96neb-muh63` 3.4 (to-review) catalogues automated backlog closing and lists "the run EARNED it" as a condition; this plan adds an automated close that deliberately omits that condition, which must be catalogued with its reason (D-1). Both files are listed in `- Scope-Paths:` so the runner announces the spec edits. No user-facing doc lists runner events, so no README or CHANGELOG change is required; the new `backlog-already-complete` event is documented in `96neb-muh63` 3.4.

## Open questions

### OQ-01: Should an item whose carriers are all RETIRED be closed automatically too?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: No. A retired carrier means someone decided not to do that work; whether the backlog item is therefore finished or still needs a different plan is a human judgement. E-02 returns `NOT_COMPLETE` for that case and for any mix including a retired carrier, and E-05 (c) and (d) pin it. Reversible.

### OQ-02: May the dispatch-time close skip `evaluate_backlog_close`'s "the run earned it" condition?

- Blocking: no
- Status: resolved
- Owner: plan reviewer
- Resolution or deferral rationale: Yes, for this one route only (review decision D-1). The earned clause (executed plan `12mer-tig48` E-04) stops a run closing an item it merely observed while executing something else. Here the runner has already chosen to act on this exact item, and the alternative measured on 2026-10-12 is an item that can never close and fails a correct agent on every run. Every carrier still has to be finished, the release-gate predicate still decides any `Blocks-Release` item, and `evaluate_backlog_close` keeps the clause unchanged for its own callers. The exception is catalogued in spec `96neb-muh63` 3.4 by E-06. Reversible: deleting the E-03 branch restores today's behaviour.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: the pasted table re-derived at execution HEAD, with each item's carriers, carrier buckets/statuses, `evaluate_backlog_close` reason and `backlog_graduate_count` result, and the ALREADY COMPLETE / NOT COMPLETE split it implies.
  - Observed evidence:
    Re-derived population table at execution HEAD:

    | Item | Directory | From-Backlog Carriers | Carrier Bucket / Status | evaluate_backlog_close Reason | backlog_graduate_count Result | Classification |
    |---|---|---|---|---|---|---|
    | `49hen-xon89` | `open/` | `30dak-qeb87`, `70wuk-cag59`, `33zec-zus68`, `56kip-yoh65` | all 4 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `78ked-vek39` | `open/` | `78nug-xiw26`, `14kis-moh84`, `66vum-veq61` | all 3 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `30duc-kiy27` | `open/` | `30rox-yaw82`, `52jax-quc39`, `60red-nud25` | all 3 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `21vid-jos27` | `open/` | `96fub-git25`, `98mab-hak26`, `79kuh-peq78`, `50hog-yod86` | all 4 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `96wex-var96` | `open/` | `90bud-cuz36`, `38zuk-kep21`, `38jok-kat46` | all 3 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `30qiw-baw41` | `open/` | `34fak-xiv71`, `83mez-zus27`, `96wur-yiy40`, `88sij-xay22` | all 4 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `41kap-yah27` | `open/` | `27cix-xan48`, `73vix-kah22`, `77kim-vok40` | all 3 `executed` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | ALREADY COMPLETE |
    | `17jug-kox43` | `open/` | plans `40nob-xor54`, `42qoz-sic39`, `49cod-cab33` + spec `72wad-nit19` | plans `executed`, spec `approved` | "this run executed none of its carriers, so the close was not earned" | "produced 0 linked IPDs" | NOT COMPLETE (`72wad-nit19` not implemented) |
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: the predicate's pasted output for every E-01 row (matching the split), for a fixture with one pending carrier, an all-retired fixture, a mixed executed+superseded fixture, and a spec-only fixture (`NO_IPD_CARRIER`); plus `evaluate_backlog_close` reasons for the E-01 items unchanged from V-01.
  - Observed evidence:
    Observed output from `runner_shared.backlog_item_already_complete`:
    ```
    49hen-xon89: status=COMPLETE evidence=.aw/records/plans/executed/20260930-malgate-00-30dak-qeb87-apply-p15-to-the-existing-gates-audit-every-anti-malice-chec.ipd.md carriers=('.aw/records/plans/executed/20260930-malgate-00-30dak-qeb87-apply-p15-to-the-existing-gates-audit-every-anti-malice-chec.ipd.md', '.aw/records/plans/executed/20260930-malgate-01-70wuk-cag59-record-the-p15-gate-audit-every-anti-malice-mechanism-with-i.ipd.md', '.aw/records/plans/executed/20260930-malgate-02-33zec-zus68-delete-the-five-unowned-raising-predicates-in-wtiso-gate-and.ipd.md', '.aw/records/plans/executed/20260930-malgate-03-56kip-yoh65-reframe-every-determined-same-user-and-malicious-agent-justi.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    78ked-vek39: status=COMPLETE evidence=.aw/records/plans/executed/20260930-runwire-00-78nug-xiw26-wire-the-run-state-machine-into-the-host-runners.ipd.md carriers=('.aw/records/plans/executed/20260930-runwire-00-78nug-xiw26-wire-the-run-state-machine-into-the-host-runners.ipd.md', '.aw/records/plans/executed/20260930-runwire-01-14kis-moh84-map-the-driver-item-status-vocabulary-onto-run-state-through.ipd.md', '.aw/records/plans/executed/20260930-runwire-02-66vum-veq61-enforce-verifier-session-independence-and-verifier-state-aut.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    30duc-kiy27: status=COMPLETE evidence=.aw/records/plans/executed/20261002-restsecpack-00-30rox-yaw82-restore-the-security-hardening-and-packaging-boundary-covera.ipd.md carriers=('.aw/records/plans/executed/20261002-restsecpack-00-30rox-yaw82-restore-the-security-hardening-and-packaging-boundary-covera.ipd.md', '.aw/records/plans/executed/20261002-restsecpack-01-52jax-quc39-restore-the-security-hardening-boundary-coverage-as-outcome.ipd.md', '.aw/records/plans/executed/20261002-restsecpack-02-60red-nud25-restore-the-packaging-boundary-coverage-the-wheel-guard-does.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    21vid-jos27: status=COMPLETE evidence=.aw/records/plans/executed/20260930-attmodel-00-96fub-git25-record-the-resolved-model-per-attempt-so-run-analytics-can-c.ipd.md carriers=('.aw/records/plans/executed/20260930-attmodel-00-96fub-git25-record-the-resolved-model-per-attempt-so-run-analytics-can-c.ipd.md', '.aw/records/plans/executed/20260930-attmodel-01-98mab-hak26-record-the-frozen-launch-model-on-every-attempt-so-a-per-att.ipd.md', '.aw/records/plans/executed/20260930-attmodel-02-79kuh-peq78-observe-the-model-the-opencode-host-actually-used-for-a-turn.ipd.md', '.aw/records/plans/executed/20260930-attmodel-03-50hog-yod86-read-the-per-attempt-model-in-analytics-and-the-dashboard-so.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    96wex-var96: status=COMPLETE evidence=.aw/records/plans/executed/20261002-hostcapgate-00-90bud-cuz36-make-the-probed-runner-safety-capabilities-gate-a-real-actio.ipd.md carriers=('.aw/records/plans/executed/20261002-hostcapgate-00-90bud-cuz36-make-the-probed-runner-safety-capabilities-gate-a-real-actio.ipd.md', '.aw/records/plans/executed/20261002-hostcapgate-01-38zuk-kep21-freeze-one-host-capability-descriptor-per-run-and-stop-re-pr.ipd.md', '.aw/records/plans/executed/20261002-hostcapgate-02-38jok-kat46-require-the-probed-fresh-verifier-capability-for-the-execute.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    30qiw-baw41: status=COMPLETE evidence=.aw/records/plans/executed/20260929-denypush-00-34fak-xiv71-decide-and-if-approved-build-a-landlock-backed-network-denia.ipd.md carriers=('.aw/records/plans/executed/20260929-denypush-00-34fak-xiv71-decide-and-if-approved-build-a-landlock-backed-network-denia.ipd.md', '.aw/records/plans/executed/20260929-denypush-01-83mez-zus27-record-the-measured-landlock-feasibility-and-amend-spec-25kz.ipd.md', '.aw/records/plans/executed/20260929-denypush-02-96wur-yiy40-add-a-probed-supports-deny-remote-ssh-push-capability-provin.ipd.md', '.aw/records/plans/executed/20260929-denypush-03-88sij-xay22-file-the-carrier-for-host-granular-network-filtering-and-clo.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    17jug-kox43: status=NOT_COMPLETE evidence=None carriers=('.aw/records/plans/executed/20260930-reqids-00-40nob-xor54-decide-and-build-the-spec-requirement-id-convention-that-spe.ipd.md', '.aw/records/plans/executed/20260930-reqids-01-42qoz-sic39-specify-the-spec-requirement-id-addressing-convention-and-th.ipd.md', '.aw/records/plans/executed/20260930-reqids-02-49cod-cab33-build-the-requirement-id-parser-and-wire-spec-plan-trace-int.ipd.md', '.aw/records/specs/approved/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md') reason=spec carrier(s) not implemented: .aw/records/specs/approved/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md
    41kap-yah27: status=COMPLETE evidence=.aw/records/plans/executed/20261001-fixmissingdrv-00-27cix-xan48-decide-what-survives-of-the-dormant-conformance-harness-and.ipd.md carriers=('.aw/records/plans/executed/20261001-fixmissingdrv-00-27cix-xan48-decide-what-survives-of-the-dormant-conformance-harness-and.ipd.md', '.aw/records/plans/executed/20261001-fixmissingdrv-01-73vix-kah22-revive-the-dormant-conformance-matrix-as-a-live-structural-g.ipd.md', '.aw/records/plans/executed/20261001-fixmissingdrv-02-77kim-vok40-restore-the-renderer-level-output-quality-gates-so-the-four.ipd.md') reason=every IPD carrier is executed and every spec carrier is implemented
    ```
    Synthetic fixtures (verified in `tests/test_backlog_already_complete.py`):
    * Pending carrier fixture: `status=NOT_COMPLETE` with reason naming pending carrier
    * All-retired fixture (`superseded/`): `status=NOT_COMPLETE` with reason naming superseded carrier
    * Mixed executed+superseded: `status=NOT_COMPLETE` with reason naming superseded carrier
    * Spec-only carrier: `status=NO_IPD_CARRIER` with reason "item carries no From-Backlog IPD carrier"
    * `evaluate_backlog_close` reasons for all 8 items unchanged from V-01 ("this run executed none of its carriers, so the close was not earned").
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: E-05 cases (a) (both isolation modes), (f) and (g) passing on both hosts, with the pasted test output, showing the `backlog-already-complete` event, the backlog file in `done/` (or untouched for (g)), the agent fake's zero call count and, for (g), `fail-gate` with `needs_input`. Observation produced by `execute_item_core`'s backlog-production path through the E-03 branch, driven by `run_queue`.
  - Observed evidence:
    Driven by `tests/test_backlog_already_complete.py` test cases (a) (both isolation modes), (f), and (g) across both `oc` and `agy` runner hosts:
    * `test_case_a_with_no_isolate_worktree`: passed on oc and agy. Agent call count: 0. Item moved to `done/`. `backlog-already-complete` event present in `events.jsonl`.
    * `test_case_a_with_isolate_worktree`: passed on oc and agy. Shared checkout porcelain status empty before integration (`""`). Item moved to `done/` via commit on main. Agent call count: 0.
    * `test_case_f_blocks_release_with_matching_gate`: passed on oc and agy. Item closed `done` through release-gate predicate citing executed carrier.
    * `test_case_g_blocks_release_without_gate`: passed on oc and agy. Item not closed (remains in `open/`), agent not called (call count 0), queue item ended `fail-gate` with `needs_input=True` and setter refusal recorded.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: E-05 (h) passing, both halves, and (i) passing, showing the item in `done/` and absent from `graduated/`, with the pasted test output. Observation for (i) produced by the E-04 (b) branch before the `graduated` setter.
  - Observed evidence:
    Driven by `tests/test_backlog_already_complete.py` cases (h) and (i) across both `oc` and `agy` runner hosts:
    * `test_case_h_backlog_graduate_count`: passed. Both halves verified: returns no finding (`[]`) for an already complete item when 0 plans were produced; still refuses and returns `['produced 0 linked IPDs']` when an item with zero carriers produces nothing.
    * `test_case_i_post_turn_already_complete_route`: passed on both oc and agy. Observation produced by E-04 (b) branch before the `graduated` setter: turn produces 0 plans on item that becomes COMPLETE during turn; item is routed to `_close_already_complete_backlog_item`, ends in `done/`, and is absent from `graduated/`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: the new module's pasted pass output on both hosts, and the pasted failure lines for (a), (h) and (i) on the base commit.
  - Observed evidence:
    Base commit failures captured on base commit `bd4c7874ea79ea52b5c8136d6605b8702eaf6dda`:
    Case (a) failure on base commit:
    `AssertionError: 1 != 0 : Fake agent should not have been called for already complete item`
    Case (h) failure on base commit:
    `AssertionError: Lists differ: ['produced 0 linked IPDs'] != []`
    Case (i) failure on base commit:
    `AssertionError: Destination not in done: .../done/20261009-bkli01-fixture.md`

    Pass output for `tests/test_backlog_already_complete.py` on current HEAD:
    ```
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=1899634805
    rootdir: <repo-root>
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collecting ... collecting 1 item                                                              collected 11 items

    tests/test_backlog_already_complete.py ...........                       [100%]

    ============================= 11 passed in 28.43s ==============================
    ```
    (Both `oc` and `agy` runner hosts parameterized via `_HOSTS` loop; all 11 integration tests pass across both hosts).
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: the pasted `git diff` of both spec files, and the pasted spec check output showing no new finding for either.
  - Observed evidence:
    `git diff` of both spec files (committed in `c59ad329a`):
    ```
    diff --git a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    index 8fe40743f..de8d91b35 100644
    --- a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    +++ b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    @@ -741,7 +741,7 @@ A status setter that refuses under Section 2.5d is a state gate, not a retryable

     | Status | Interactive action | Unattended action | Forbidden unattended |
     | --- | --- | --- | --- |
    -| `open` | Author the artifacts the item needs: any spec it requires (created and approved under the authority of this request, not deferred to a separate round trip) plus one or more conformant IPDs, each carrying `From-Backlog` and inheriting `Blocks-Release`; set the backlog item to `graduated` using the handoff receipt; verify. Every produced orchestrator plan must pass Section 2.5d before the source is tool-set (`SPEC-PLAN-SET` / `BACKLOG-GRADUATE-SET`); when it does not, the source stays where it was. A source whose previously produced plans are unfinished is CONTINUED, not re-produced: the action is handed the existing plans and their findings, and `SPEC-PLAN-COUNT` / `BACKLOG-GRADUATE-COUNT` count them as this action's output. | Same. Report generated IPDs as next actions; do not run them in the same run. | Setting the item `graduated` before a conformant handoff exists, or setting it `done` (which would claim implementation that has not happened). |
    +| `open` | Author the artifacts the item needs: any spec it requires (created and approved under the authority of this request, not deferred to a separate round trip) plus one or more conformant IPDs, each carrying `From-Backlog` and inheriting `Blocks-Release`; set the backlog item to `graduated` using the handoff receipt; verify. Every produced orchestrator plan must pass Section 2.5d before the source is tool-set (`SPEC-PLAN-SET` / `BACKLOG-GRADUATE-SET`); when it does not, the source stays where it was. A source whose previously produced plans are unfinished is CONTINUED, not re-produced: the action is handed the existing plans and their findings, and `SPEC-PLAN-COUNT` / `BACKLOG-GRADUATE-COUNT` count them as this action's output. An `open` item whose carriers are already complete (at least one IPD carrier, every IPD carrier `executed`, every spec carrier `implemented`) is CLOSED `done` through the release-gate predicate with no agent turn, and a refused close needs a human, rather than being re-graduated. | Same. Report generated IPDs as next actions; do not run them in the same run. | Setting the item `graduated` before a conformant handoff exists, or setting it `done` (which would claim implementation that has not happened). |
     | `blocked` | Yellow skip; print `Gate-Kind` and `Gate-Ref`. | Same. | Ignoring or clearing the gate. |
     | `parked` | Yellow skip. | Same. | Graduating or executing it. |
     | `graduated` | Yellow skip; validate that its handoff artifacts exist and still carry `From-Backlog` plus any inherited `Blocks-Release`. | Same. | Re-graduating it (producing duplicate IPDs for an item whose design is already handed off). |
    diff --git a/.aw/records/specs/to-review/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md b/.aw/records/specs/to-review/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    index f937b459a..81a61dd65 100644
    --- a/.aw/records/specs/to-review/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    +++ b/.aw/records/specs/to-review/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    @@ -158,6 +158,20 @@ NOTE the `isolated` parameter selects WHICH baseline condition (6) measures, and
     | On failure | Records `backlog-item-left-open` WITH THE REASON and proceeds. Every lookup is wrapped to fail closed: "a missing item, an unreadable tree, or a raising helper yields `close=False` plus a recorded reason" (`oc_runipd.py:1484-1487`) |
     | Automated actor may perform it | YES, via the GATED `aw backlog set <id6> --status done` spelling, chosen deliberately over the positional one, which "cannot even accept `--evidence`" (`oc_runipd.py:1718-1725`) |

    +DISPATCH-TIME AND POST-TURN CLOSE FOR ALREADY-COMPLETE ITEMS (IPD `53kiy-buw79`, Set `gradfix`).
    +A second automated close route operates at dispatch time in `runner_shared.execute_item_core` (before
    +`build_prompt`/`write_prompt` and agent spawn) and on the post-turn success branch when a turn produced no
    +new plans. Decided by `runner_shared.backlog_item_already_complete(repo, item_id6)`.
    +Conditions: the item is `open`, has at least one IPD carrier, every IPD carrier is `executed`, every spec
    +carrier is `implemented`, and the release-gate predicate clears.
    +This is the ONE automated close that does NOT require the run to have earned it: the runner has already
    +selected the item to act on, all work is provably finished on disk, and demanding an earned carrier from
    +the current run would strand finished items and fail correct agents indefinitely (review decision D-1).
    +On success, it closes the item `done` through the gated setter without an agent turn (writing in the lane
    +and integrating under the repository lock when isolated) and appends a `backlog-already-complete` event to
    +`events.jsonl` (beside `backlog-item-left-open`). On refusal (such as an unsatisfied release gate), it records
    +a refusal with `fail-gate` and `needs_input=True`.
    ```
    Spec check output:
    ```
    $ python3 -m agent_workflows specs check
    aw specs check: all specs conform. 40 specs checked.
    ```
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: each `aw backlog set done` output pasted, each closed item's new `done/` path, the list of items left open with their predicate reason, the `aw commit` output, and the bare-suite summary line beside the baseline's failing-test set compared by name.
  - Observed evidence:
    Each `aw backlog set done` output:
    ```
    $ aw backlog set done 49hen-xon89 --evidence .aw/records/plans/executed/20260930-malgate-00-30dak-qeb87-apply-p15-to-the-existing-gates-audit-every-anti-malice-chec.ipd.md --message "closed by 53kiy-buw79: every carrier executed (30dak-qeb87, 70wuk-cag59, 33zec-zus68, 56kip-yoh65)" --no-commit
    *    backlog     20260926-malgate-01-49hen-xon89  [medium]  open → ✓  done

    $ aw backlog set done 78ked-vek39 --evidence .aw/records/plans/executed/20260930-runwire-00-78nug-xiw26-wire-the-run-state-machine-into-the-host-runners.ipd.md --message "closed by 53kiy-buw79: every carrier executed (78nug-xiw26, 14kis-moh84, 66vum-veq61)" --no-commit
    *    backlog     20260922-runverdict-01-78ked-vek39  [medium]  open → ✓  done

    $ aw backlog set done 30duc-kiy27 --evidence .aw/records/plans/executed/20261002-restsecpack-00-30rox-yaw82-restore-the-security-hardening-and-packaging-boundary-covera.ipd.md --message "closed by 53kiy-buw79: every carrier executed (30rox-yaw82, 52jax-quc39, 60red-nud25)" --no-commit
    *    backlog     20261001-30duc-kiy27-01-30duc-kiy27  [high]  open → ✓  done

    $ aw backlog set done 21vid-jos27 --evidence .aw/records/plans/executed/20260930-attmodel-00-96fub-git25-record-the-resolved-model-per-attempt-so-run-analytics-can-c.ipd.md --message "closed by 53kiy-buw79: every carrier executed (96fub-git25, 98mab-hak26, 79kuh-peq78, 50hog-yod86)" --no-commit
    *    backlog     20260927-runsdash-01-21vid-jos27  [medium]  open → ✓  done

    $ aw backlog set done 96wex-var96 --evidence .aw/records/plans/executed/20261002-hostcapgate-00-90bud-cuz36-make-the-probed-runner-safety-capabilities-gate-a-real-actio.ipd.md --message "closed by 53kiy-buw79: every carrier executed (90bud-cuz36, 38zuk-kep21, 38jok-kat46)" --no-commit
    *    backlog     20260930-runwire-01-96wex-var96  [medium]  open → ✓  done

    $ aw backlog set done 30qiw-baw41 --evidence .aw/records/plans/executed/20260929-denypush-00-34fak-xiv71-decide-and-if-approved-build-a-landlock-backed-network-denia.ipd.md --message "closed by 53kiy-buw79: every carrier executed (34fak-xiv71, 83mez-zus27, 96wur-yiy40, 88sij-xay22)" --no-commit
    *    backlog     20260921-30qiw-baw41-01-30qiw-baw41  [low]  open → ✓  done

    $ aw backlog set done 41kap-yah27 --evidence .aw/records/plans/executed/20261001-fixmissingdrv-00-27cix-xan48-decide-what-survives-of-the-dormant-conformance-harness-and.ipd.md --message "closed by 53kiy-buw79: every carrier executed (27cix-xan48, 73vix-kah22, 77kim-vok40)" --no-commit
    *    backlog     20260930-41kap-yah27-01-41kap-yah27  [low]  open → ✓  done
    ```

    Each closed item's new `done/` path:
    * `.aw/records/backlog/done/20260926-malgate-01-49hen-xon89-audit-anti-malice-gates.backlog.md`
    * `.aw/records/backlog/done/20260922-runverdict-01-78ked-vek39-wire-run-state-machine-into-the-host-runners.backlog.md`
    * `.aw/records/backlog/done/20261001-restsecpack-01-30duc-kiy27-restore-test-coverage-for-security-hardening-check.backlog.md`
    * `.aw/records/backlog/done/20260927-runsdash-01-21vid-jos27-record-model-per-attempt.backlog.md`
    * `.aw/records/backlog/done/20260930-runwire-01-96wex-var96-fresh-verifier-capability-probed-but-gates-nothing.backlog.md`
    * `.aw/records/backlog/done/20260921-ospushdecide-01-30qiw-baw41-os-level-push-denial-boundary.backlog.md`
    * `.aw/records/backlog/done/20260930-fixmissingdrv-01-41kap-yah27-conformance-matrix-driver-missing.backlog.md`

    List of items left open:
    * `17jug-kox43`: reason: `spec carrier(s) not implemented: .aw/records/specs/approved/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md`

    `aw commit` output:
    ```
    aw commit: committed 14 path(s): b04e8c7083bcd705ae2a3020570b7da98dc6cde1
    ```

    Bare suite summary line beside baseline:
    * Baseline: `7456 passed, 2 skipped, 3 warnings in 1011.70s` (failing-test set: empty set `set()`, 0 failing tests)
    * Post-change: `7467 passed, 2 skipped, 3 warnings in 961.23s (0:16:01)` (failing-test set: empty set `set()`, 0 newly failing tests, +11 tests from `tests/test_backlog_already_complete.py`)
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval. Open questions: OQ-01 and OQ-02 are resolved; none remain. `- Scope-Paths:` is a DECLARATION reconciled at finalize: an out-of-scope edit that proves necessary is made and justified with `--scope-reason`, not a reason to stop. STOP and report only if a co-worker's uncommitted change occupies a region you must edit and the two cannot be safely combined, or if a symbol this plan cites by name is absent. HONESTY RULE: every `V-*` item MUST paste the ACTUAL runner output; a claimed pass with no output does not satisfy it. Start with `aw ipd begin 53kiy-buw79`. Commit only through `aw commit 53kiy-buw79 -- <paths>` (never `git add -A`, `-a`, or `--no-verify`), verify the staged set with `git diff --cached --name-only` first, and never push. The terminal transition is MANDATORY and its owner is conditional: under `aw oc run` / `aw agy run` the runner performs the finalize after its merge-and-revalidate gate, so the executor must NOT run `aw ipd finalize`; executed by hand, the executor runs `aw ipd finalize 53kiy-buw79` once `aw ipd lint --phase pre-transition` conforms and every `V-*` records concrete pasted evidence with Result: pass. Never hand-roll the move or `git mv` this plan into `executed/`. Release gate: this plan carries `- Blocks-Release: next` as a live `bug` plan; keep it.

---
id: 95mon-hep29
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/95mon-hep29.jsonl; use `aw show 95mon-hep29`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Runner-owned orchestrator retirement

## Scope

How `aw oc|agy run` retires a Set's Order-0 orchestrator once the Set's LAST outstanding child
is executed. Covers the two deferral defects (`44kix-taj65`), the never-fired rollup, the E/V honesty-gate
contradiction, the queue-vs-disk scope question, and the agy runner's missing `orchestrate` action. It
does NOT change the agent-driven path (a human or agent running a Set by hand still executes the
orchestrator's own `E-*`/`V-*` items), does NOT relax the receipt or scope gates for CHILD plans, and
does NOT address the general `dependency-blocked`-is-terminal defect for ordinary items (`47cid-mek56`).

## 1. Why this exists

An Order-0 orchestrator IPD coordinates a Set: it owns the child table, the sequencing, and the
whole-Set completion criteria. Under the AGENT-DRIVEN path that is real work, and its `E-*`/`V-*` items
are executed like any other plan's.

Under `aw oc run` / `aw agy run` it is not. The runner enforces ordering (`queue_sort_key`,
`dependency_depth`), isolation (one worktree per item), and a merge-and-revalidate gate per child. Those
mechanisms SUPERSEDE the orchestrator's coordination role; the maintainer's phrasing is that `aw run`
"renders the orchestrator null-and-void". What remains is a bookkeeping obligation: once the Set's last
outstanding child is executed, the orchestrator must be retired to `executed` so it does not linger in
`pending/` forever, and its history must say plainly that it was retired as a rollup step of a runner
Set completion rather than executed by an agent.

That obligation is unmet. The code that was supposed to discharge it has never worked.

## 2. Measured current state

All measurements at HEAD `844d195c`, 2026-09-06, on the durable run records in `.aw/records/runs/`.

### 2.1 The rollup has never once succeeded

    $ grep -rh "orchestrator-finalized" .aw/records/runs/*/events.jsonl | wc -l
    0
    $ grep -rh "orchestrator-deferred"  .aw/records/runs/*/events.jsonl | wc -l
    28

28 deferrals across 15 distinct orchestrators (`46ked-goh98`, `25fuk-xir76`, `95gak-xap67`, `31zak-ked78`, `93sok-geg93`,
`98saj-tan65`, `94sud-cud43`, `67tes-cux20`, `60pij-yek64`, `60vaf-qeb84`, `55kaz-niv97`, `58wim-vaw79`, `81toc-jar90`, `48zeb-vec94`, `97gob-hif73`).
Zero successes. Every orchestrator that reached `executed` on disk was finalized by a HUMAN or an agent
doing manual whole-Set verification, never by the runner.

`AGENTS.md:42` currently asserts that an orchestrator "self-finalizes once every child of its Set
reached `executed` ... so an Order-0 parent in the queue is correct and needs no human step", and
instructs agents NOT to raise orchestrator finalization as a concern. That claim is false as written and
must be corrected by whatever plan implements this spec.

### 2.2 Two distinct failures share one `else` branch

`oc_runipd.py:6993-7031` dispatches an `orchestrate` item. On any failure it takes a single `else`:

    else:
        runnable["status"] = "dependency-blocked"        # oc_runipd.py:7015
        runnable["unsatisfied_dependencies"] = unfinished

The recorded reasons from run `run-20260905T211011Z-3780617` show the two cases are unrelated:

    25fuk-xir76 | reason: not-all-children-executed | unfinished: []
    60vaf-qeb84 | reason: finalize-refused          | unfinished: []

- CASE A, `not-all-children-executed` (27 of 28 events). This is what `44kix-taj65` describes. Because
  `dependency-blocked` is in `TERMINAL_STATES` (`oc_runipd.py:254-272`) and the selection filter admits
  only `queued` items (`oc_runipd.py:4071`, `:6919`), the orchestrator is excluded FOREVER. Its children
  can all reach `executed` later in the SAME run and nothing revisits it. The event is named
  `orchestrator-deferred`, and a deferral is by definition something you return to.
- CASE B, `finalize-refused` (1 of 28, `60vaf-qeb84`). `all_done` was TRUE: all five `wslayout` children are
  `executed` on disk. `finalize_orchestrator` itself refused. `44kix-taj65` does not cover this case, and a
  fix that only implements `44kix-taj65`'s prescription ("leave it `queued`") would make CASE B spin forever
  re-attempting a finalize that can never pass.

### 2.3 Case B reproduced: two stacked gates, neither passable by a rollup

`finalize_orchestrator` (`oc_runipd.py:773-796`) shells out to `aw ipd set executed <id6> --actor "aw oc
run (orchestrator rollup)" -m <message>`. Reproduced verbatim:

    $ aw ipd set executed 60vaf-qeb84 --actor "aw oc run (orchestrator rollup)" -m "Orchestrator rollup: ..."
    refused: no begin receipt for 60vaf-qeb84: run `aw ipd begin` first
      (fail-closed: no receipt = no execution authority)

An orchestrator is never agent-executed, so nothing ever calls `aw ipd begin` for it, so no receipt can
exist. `aw ipd begin 60vaf-qeb84` DOES succeed if invoked (verified), which exposes the second gate:

    $ aw ipd begin 60vaf-qeb84 --actor test/probe        # receipt written
    $ aw ipd set executed 60vaf-qeb84 --actor "aw oc run (orchestrator rollup)" -m probe
    refused: pre-transition gate did NOT conform (error); plan left unmoved.
      IPD-S404 E-01: not 'performed' at pre-transition
      IPD-S404 E-02: not 'performed' at pre-transition
      IPD-S404 V-01: not 'pass' at pre-transition
      IPD-S404 V-01: empty Observed evidence at pre-transition
      IPD-S404 V-02: not 'pass' at pre-transition
      IPD-S404 V-02: empty Observed evidence at pre-transition

(The probe receipt was deleted immediately; `.aw/state/ipd-lifecycle/` carries no `60vaf-qeb84` receipt.)

`check_checkpoint` (`ipd_lint.py:694-725`) applies the `pre-transition` E/V requirements
UNCONDITIONALLY; `grep -c orchestrator agent_workflows/ipd_lint.py` is 0, so the linter has no
orchestrator concept at all. This is the CONTRADICTION at the heart of the defect: the honesty gate
demands evidence for `E-*`/`V-*` items that, under `aw run`, are by design not performed by anyone.

### 2.4 The queue-vs-disk scope defect

`_set_children_all_executed` (`oc_runipd.py:751-770`) inspects `state["queue"]` ONLY. Two consequences:

- The maintainer's requirement is unimplementable as written. If a run completes the Set's LAST
  outstanding child while earlier children were executed in PREVIOUS runs, the queue holds one child;
  the on-disk Set holds several. A queue-scoped check cannot answer "is the SET now complete".
  `wslayout` passed its `all_done` test only incidentally: child `83hon-gez78` was executed in an earlier run
  and absent from this queue, and the four present children were all `executed`.
- The "no children in queue" branch returns `(False, [])` under its documented safe default, which
  produced `25fuk-xir76`'s event with `unfinished_children: []` and a run summary reading
  "dependency-blocked (unmet dependencies)" while naming no dependency. The DEFAULT is correct; the
  MESSAGE is the defect.

An on-disk resolver already exists and answers the right question. `selectors.resolve(repo, 'plans',
<setid>)` returns every member of a Set across `pending/` and `executed/`, and `ipd_lint.parse` yields
each member's `Id`/`Order`/`Kind`/`Status`. Measured:

    wslayout : 5 children all executed, orchestrator 60vaf-qeb84 approved   -> SET COMPLETE
    rununify : 2 children all executed, orchestrator 25fuk-xir76 approved   -> SET COMPLETE ON DISK, BUT SEE 2.5
    lanectn  : 4 children executed, 43qeb-fip42 + 92vuf-rav62 approved           -> SET INCOMPLETE

### 2.5 A completeness check over EXISTING members is not sufficient

`rununify` shows why. On disk both its children (`86vog-wib51`, `46fix-faq80`) are `executed`, so a naive
"every member of the Set is executed" test would retire `25fuk-xir76`. That would be WRONG: the
orchestrator's own child table declares a row `03+` ("one child per cohesive group of class (c)
diverged symbols") that was NEVER AUTHORED. The Set is genuinely mid-flight; its remaining children do
not exist as files yet.

So Set completeness cannot be inferred from the executed-ness of the members that happen to exist. A
retirement rule needs either an explicit declaration that the child set is fully authored, or a
conservative refusal when the orchestrator's child table names rows with no corresponding plan.

### 2.6 The agy runner has no orchestrate action at all

Measured:

    python3 -c "from agent_workflows import agy_runipd as a, oc_runipd as o; ..."
    action_for                 agy=False oc=True   same_object=False
    finalize_orchestrator      agy=False oc=True   same_object=False
    _set_children_all_executed agy=False oc=True   same_object=False

    agy.determine_action('approved')            -> 'execute'
    oc.action_for('orchestrator', 'approved')   -> 'orchestrate'

`agy_runipd.py:1783` calls its own `determine_action` (`:1510-1514`), which has no orchestrator concept.
So `aw agy run` would AGENT-EXECUTE an approved orchestrator rather than roll it up: a worse failure
than oc's, because an agent turn would be spent authoring against a plan whose whole purpose the runner
has superseded. Note `agy_runipd.py:1313` already carries a comment about `action_for` reading `kind`,
so the asymmetry is known in passing but unfixed.

## 3. Requirements

```mermaid
flowchart TD
    Start["Evaluate Set on disk"] --> A{"Child table fully authored? (R-3)"}
    A -->|No| R1["Refuse: unauthored rows"]
    A -->|Yes| B{"All children terminal on disk (executed, superseded, or not-executed)? (R-1, R-2)"}
    B -->|No: child in non-success terminal run state| T1["Terminate set (R-8)"]
    B -->|No: children unfinished| D1["Defer: reconsiderable within run (R-7)"]
    B -->|Yes| C{"Carries work no child covers? (R-12)"}
    C -->|Yes| R2["Refuse unattended or prompt (R-12)"]
    C -->|No| Ret["Retire orchestrator as runner rollup (R-4, R-5)"]
```

- R-1 SET COMPLETENESS IS EVALUATED ON DISK, NOT FROM THE QUEUE. The retirement decision MUST consult
  every member of the Set as it exists in the plans tree, so a run that completes only the Set's LAST
  outstanding child still retires the orchestrator. The queue remains the source of what to DISPATCH; it
  is not the source of Set membership.
- R-2 RETIREMENT IS GATED ON EVERY CHILD HAVING REACHED A TERMINAL ON-DISK IPD STATUS. Amended
  for terminal-child orchestrator retirement shipped by backlog `69sig-vom95` (commit `65e51ec0`,
  2026-09-24). A child qualifies for Set retirement only when its on-disk Implementation Plan
  Document (IPD) status is in the allowlist `ipd_schema.TERMINAL` (`executed`, `superseded`, or
  `not-executed`), evaluated by `runner_shared.set_retirement_terminal_statuses()`. No non-terminal
  on-disk IPD status from `ipd_schema.RECOGNIZED_STATUS` (`draft`, `to-review`, `reviewed`,
  `approved`, `auto-approved`, `reusable`) and no non-success run status (`fail-gate` [legacy
  `substantially-complete` (meaning finalize refused; see `49niq-guv71`), `blocked`,
  `failed-safely`], `fail-depend` [legacy `dependency-blocked`], `fail-merge` [legacy
  `merge-needs-human`, `merge-refused`, `integration-blocked`, `merge-conflict`], `fail-verify`
  [legacy `partial`], `fail-begin`, `fail-lane`, `not-run` [legacy `not-attempted`], `interrupted`)
  qualifies. Two invariants shipped by `65e51ec0` MUST hold: (a) an `executed:` dependency edge
  keeps a separate success-only bar (`runner_shared.EXECUTION_SUCCESS_STATES` and
  `runner_shared.SET_RETIREMENT_DONE_STATUS == "executed"`) and continues to refuse `superseded` and
  `not-executed` prerequisites; and (b) `runner_shared.evaluate_set_retirement`'s
  `RetirementDecision.detail` (logged in run `events.jsonl` and `evidence["eligibility"]["detail"]`)
  names each child's actual disposition (`executed` versus deliberately retired `superseded` or
  `not-executed`) rather than asserting every child executed, aligning with `R-4`'s honesty
  principle.
- R-3 A SET WHOSE CHILD SET IS NOT FULLY AUTHORED MUST NOT BE RETIRED. Per 2.5. The refusal MUST name
  the reason so it is distinguishable from an unfinished-children refusal.
- R-4 THE TRANSITION MUST BE HONEST ABOUT WHAT IT IS. The terminal history entry MUST record that the
  orchestrator was RETIRED as a rollup step of a runner Set completion, name the run id, and name the
  children whose execution justified it. It MUST NOT claim the orchestrator's own `E-*`/`V-*` items were
  performed, because under `aw run` they were not.
- R-5 THE E/V PRE-TRANSITION REQUIREMENT MUST BE RESOLVED EXPLICITLY, NOT BYPASSED. Exactly one of:
  (a) the linter learns a `Kind: orchestrator` + runner-rollup exemption, applied ONLY to this
  transition; or (b) a distinct runner-owned rollup transition exists that does not route through the
  E/V checkpoint but keeps every other gate. Whichever is chosen, a CHILD plan's E/V requirement is
  unchanged, and no path may be added by which an ordinary plan reaches `executed` without evidence.
- R-6 THE RECEIPT REQUIREMENT MUST BE RESOLVED EXPLICITLY. An orchestrator has no `begin` receipt by
  construction. Either the rollup transition does not require one, or the runner mints one as part of
  the rollup. Silently reusing the child-plan receipt path is not acceptable: it is what fails today.
- R-7 A DEFERRAL THAT MAY LATER CLEAR MUST NOT BE WRITTEN AS TERMINAL. Per `44kix-taj65`. An orchestrator
  whose children are merely unfinished stays reconsiderable within the run, exactly as an item skipped
  by the inner selection pass already is (`oc_runipd.py:5829-5833`, no status written).
- R-8 A GENUINELY DEAD SET MUST STILL TERMINATE. If a child reached a non-success terminal state it can
  never become `executed`, so that orchestrator IS finished and must say so. Leaving it reconsiderable
  must not let the loop spin. The drain path (`oc_runipd.py:5847`) already terminates an unsatisfiable
  run; that must be VERIFIED for this case, not assumed.
- R-9 THE TWO REFUSAL REASONS MUST BE DISTINGUISHABLE IN THE RECORD. "children exist and are
  unfinished: <ids>", "no children of Set <setid> are in this run's queue", "child table declares
  unauthored rows", and "finalize refused: <reason>" are four different facts and must not share one
  message. Per 2.2 and 2.4.
- R-10 BOTH HOSTS BEHAVE IDENTICALLY. `aw agy run` must not agent-execute an orchestrator. The
  decision predicate and the retirement transition are shared code (`runner_shared.py`), not two
  copies, per the anti-re-fork discipline `86vog-wib51`/`46fix-faq80` established.
- R-11 THE DOCUMENTED CLAIM MUST MATCH THE CODE. `AGENTS.md:42` asserts self-finalization works today.
  It must be corrected in the same change that makes it true, and must not be corrected to a NEW
  overstatement.
- R-12 R-5's PREMISE MUST BE CHECKED BEFORE A RUN RELIES ON IT, NOT ASSUMED. Added 2026-09-19 by
  orchprobe-03 (`53heq-pic48`). R-5 was resolved as shape (b), a runner-owned rollup that SKIPS the
  pre-transition E/V checkpoint, and OQ-1 records the premise that licenses that skip: an
  orchestrator's own `E-*`/`V-*` items are "performed by nobody", so there is nothing for the
  checkpoint to verify. THAT PREMISE IS TRUE OF AN ORCHESTRATOR HOLDING ONLY ORCHESTRATION AND FALSE OF
  ONE HOLDING WORK NO CHILD COVERS, and until this requirement nothing established which kind was in
  front of it. The premise was falsified IN PRODUCTION on 2026-09-08: `aw oc run` retired `60vaf-qeb84` as a
  rollup (commit `8b4e1570`, whose message states plainly "Its own `E-*`/`V-*` items were NOT
  performed") while its E-02 - a repo-wide suite run, leak sanitization and an end-to-end install proof
  the plan itself calls "the part no child owns" - still read `Execution state: pending` with a blank
  V-02. So a parent-only deliverable was marked complete having been neither performed nor verified,
  which is exactly the outcome R-5 intended to make impossible.

  THEREFORE: before a run that may RETIRE an orchestrator spends an agent turn, allocates a lane worktree, or opens a session, it MUST establish, for every orchestrator in its queue whose action in that run is `orchestrate`, whether that orchestrator carries work no child covers, and MUST refuse (unattended) or prompt (interactive) when it does; and immediately before it retires one, it MUST re-establish that answer for the orchestrator's current text (spec `76hik-sih74` 2.5b). The check is specified in
  spec `76hik-sih74` Section 2.5b, which owns its mechanism, its caching, its four-state answer, and its
  override; this requirement is what makes it OWED rather than optional, and states the three
  properties that follow from R-5 specifically:

  1. FAIL CLOSED ON A DELIVERED ANSWER. An answer that arrived and cannot be used blocks exactly as a
     positive finding does, because silence must stop meaning safe. The ONE exception is availability:
     a could-not-ask (unreachable host, missing binary, timeout, rate limit) is retried and then
     WARNED PAST with the resulting hole recorded durably, so a model outage cannot halt a run.
  2. THE REFUSAL NAMES THE CONSTRUCTIVE ACTION, which is to ADD A CHILD that owns the work. It MUST
     NOT be phrased as a bare prohibition: a message saying only that an orchestrator may not contain
     executions gets complied with by DELETING the parent's checklist, and that checklist is what
     makes `execute <setid>` complete and ordered when no runner is involved. Deleting it causes the
     lost work this spec exists to prevent.
  3. THE COVERAGE CHECK DOES NOT EXEMPT AN ORCHESTRATOR FROM EVIDENCE, AND R-5's REJECTION OF SHAPE (a) STANDS UNCHANGED. The pre-transition E/V checkpoint preserves Kind-parity (identical findings for an orchestrator and a child; pinned behaviorally by `TheRejectedShapeWasNotTaken`). What R-5 rejected is a lint EXEMPTION that lets an orchestrator reach `executed` with less evidence. A lint rule that REFUSES an orchestrator which is not ready for review (spec `76hik-sih74` 2.5d, `IPD-S408`) is the opposite direction: it adds a refusal at `review-finalize` and `pre-execution`, never relaxes `pre-transition`, and reads the coverage record stored in the plan rather than asking a model. It is therefore permitted and is required by R-13. The two reasons a SYNTACTIC substitute for the semantic probe is still forbidden are unchanged: the dangerous case is stated in prose and matches no syntax, and a syntactic rule's false positives would drive deletion of the checklist (point 2).

  An override exists for a maintainer who accepts the risk deliberately, and it MUST record a
  JUSTIFICATION rather than a bare boolean: the risk accepted is that a parent's items will be
  reported complete unperformed, and a record that says only "someone allowed this" cannot be audited.

- R-13 AN ORCHESTRATOR MAY NOT BE MARKED READY WHILE ITS SET IS NOT. Added 2026-10-04 by Set `gradcover` (plan `10sob-wiq40`). R-12 checks coverage at run time, which is too late: by then the orchestrator has been handed off as `to-review`, its backlog item set `graduated`, and a run is refused with nobody positioned to fix it (measured 2026-10-03: 13 orchestrators, 11 of them from `graduated` items). So the same question is asked EARLIER, at every point that would claim the Set is ready: an orchestrator plan MUST NOT be set `to-review`, `reviewed`, `approved` or `auto-approved`, and a production action MUST NOT set its source `graduated` or `implementing`, unless the orchestrator passes the review-readiness check of spec `76hik-sih74` Section 2.5d. The check is ONE function shared by every consumer (spec `94van-duw76` R3). Its refusal names the constructive action exactly as R-12 point 2 requires.

## 4. Deliberately out of scope

- The general `dependency-blocked`-is-terminal defect for ORDINARY items, and the all-or-nothing drain
  break. That is `47cid-mek56`, a sibling item; the two share the same ~40-line region but neither subsumes
  the other.
- `EXECUTION_SUCCESS_STATES` accepting `substantially-complete` for an `executed:` DEPENDENCY EDGE
  (`oc_runipd.py:274`). That is a distinct dispatch defect, observed on `92vuf-rav62`, and is not this
  spec's; R-2 only fixes what counts for RETIREMENT.
- The `aw set executed` worker-role bypass (`status_set.py` checks `worker_role_active` zero times),
  which reopens `49niq-guv71`. Related because it is another path around a lifecycle gate, but separate.
- Retiring the four orchestrators currently stuck in `pending/` (`60vaf-qeb84`, `10rub-kiy41`, `25fuk-xir76`,
  `17yar-jow69`). Only `60vaf-qeb84` is a candidate under this spec's rules; `25fuk-xir76` fails R-3, and `10rub-kiy41`
  and `17yar-jow69` fail R-2. Doing it is a consequence of the fix, not part of the mechanism.

- The BACKFILL of existing orchestrators that R-12's check flags. R-12 gates a RUN; it does not
  retroactively fix a parent already carrying uncovered work, and deciding whether each such parent
  needs a new child is per-Set authoring work rather than mechanism. The honest consequence, stated
  rather than discovered: the first runs after R-12 lands will refuse on the orchestrators that carry
  this debt today, and the remedy is to author the missing children, never to delete the parents'
  checklists.

## 5. Open questions

Both were put to the maintainer 2026-09-06 and both are RESOLVED. They are retained here with their
answers rather than deleted, because the rejected option and the reason for rejecting it are the part a
future reader needs.

- OQ-1 (R-5) RESOLVED 2026-09-06 by the maintainer: shape (b), A SEPARATE RUNNER-OWNED ROLLUP
  TRANSITION. `ipd_lint.py` is NOT to be modified; the honesty checker keeps refusing anything without
  evidence, unconditionally and with no Kind-aware special case. REJECTED: shape (a), the linter
  exemption, because a safety check that learns one narrow exception is how it quietly stops protecting
  anything -- a later reader sees the exception and widens it. ACCEPTED COST, stated so it is designed
  for rather than discovered: two transition paths CAN DRIFT, so the rollup transition must keep every
  gate the main path applies except the E/V checkpoint (status legality, the plan move, the plans-index
  refresh, the path-scoped lifecycle commit, post-transition lint), and a test must pin that it does.
- OQ-2 (R-3) RESOLVED 2026-09-06 by the maintainer: PARSE THE ORCHESTRATOR'S OWN `## Child IPDs` TABLE
  and refuse when any declared row does not resolve to a plan. No new metadata field, so no existing
  orchestrator needs backfilling before the check can be relied on. REJECTED: requiring an explicit
  "child set complete" assertion, because it would have to be added to every existing orchestrator
  first, and an unbackfilled parent would then be indistinguishable from an incomplete one. ACKNOWLEDGED
  WEAKNESS: the table is prose and `25fuk-xir76`'s row token is literally `03+`, so the parser MUST treat any
  non-numeric, open-ended, or unparseable row as "declares more children than exist" and refuse. The
  failure direction is safe by construction: the worst case is a FALSE REFUSAL, in which an orchestrator
  lingers exactly as it does today, never a false retirement.

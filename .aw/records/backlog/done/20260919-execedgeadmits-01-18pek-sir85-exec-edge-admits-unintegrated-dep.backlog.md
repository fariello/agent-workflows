---
id: 18pek-sir85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/18pek-sir85.jsonl; use `aw show 18pek-sir85`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED IN PRODUCTION, run `run-20260919T194413Z-2056285`, 2026-09-19. Queue position 3 (`92viv-kuy19`)
declares `- Item-Dependencies: executed:61qak-miw18` and was DISPATCHED anyway, into a lane whose tree
does NOT contain 61qak-miw18's work. The plan exists solely to re-read a spec against 61qak-miw18's SHIPPED
flag surface, so it was dispatched against precisely the pre-61qak-miw18 surface it was written to avoid.

THE MECHANISM, verified by reading the code rather than inferring it. `EXECUTION_SUCCESS_STATES`
(`agent_workflows/oc_runipd.py:492`) is `{"executed", "substantially-complete"}`, and
`edge_satisfied` (`:3544-3555`) admits an IN-QUEUE `executed:` target when its run status is any
member of that set. 61qak-miw18 finished `substantially-complete`, so the edge was reported satisfied.

WHY THAT IS WRONG, and it is not a naming quibble. `substantially-complete` is the status the runner
records when the agent self-reported `disposition: "executed"` but the plan is NOT in `executed/`
(`:6115-6117`). It therefore means the terminal transition did NOT happen. Critically, in this run it
also meant THE LANE WAS NEVER INTEGRATED: the runner's own event says so in as many words,
`worktree-preserved` with `reason: "the item finished 'substantially-complete' rather than executed,
so its work was never integrated; the lane is kept attributably for a later turn"`. 61qak-miw18's two
commits (`67c15b2f`, `8280c3b8`) exist ONLY on `aw/lane/61qak-miw18`; `git merge-base --is-ancestor
67c15b2f HEAD` is false in the dependent's lane, and the dependent's tree measurably lacks the whole
deliverable (`grep -c -- '--color' agent_workflows/cli.py` -> 0, `tests/test_flag_surface_uniformity.py`
absent, `docs/cli-output-contract.md:159-163` still carrying the promise 61qak-miw18 retracted).

So the state admits an edge whose ENTIRE PURPOSE is to guarantee the dependent sees the dependency's
work, at the one moment the runner has just recorded that the work was not merged anywhere the
dependent can see it. The failure direction is the dangerous one: it does not over-block, it
WRONGLY ADMITS.

COST, which is why this is filed as a bug and not a chore. Each wrongly-admitted dispatch spends a
full agent turn (this Set's turns run ~40-75 minutes each) to produce either nothing or, worse,
work validated against a stale tree that then looks verified. `92viv-kuy19` is one item; positions 4-10 of
this Set chain off it, so a single wrong admit can cascade through seven more dispatches.

ALREADY KNOWN AND DELIBERATELY UNOWNED. Spec `95mon-hep29` Section 4 names this exact defect in its
out-of-scope list: "`EXECUTION_SUCCESS_STATES` accepting `substantially-complete` for an `executed:`
DEPENDENCY EDGE (`oc_runipd.py:274`). That is a distinct dispatch defect, observed on `92vuf-rav62`, and is
not this spec's; R-2 only fixes what counts for RETIREMENT." That spec correctly fixed only the
RETIREMENT predicate and explicitly left the DEPENDENCY-EDGE predicate alone. Searched 335 backlog
items on 2026-09-19 and found no carrier for the deferred half, so the defect has been observed at
least twice (`92vuf-rav62`, now `61qak-miw18`/`92viv-kuy19`) while owned by nobody. This item is that carrier.

NOTE THE TWO PREDICATES ARE NOW INCONSISTENT, which is the cheap argument for the fix. `95mon-hep29`
already ruled that for retirement "`substantially-complete` does NOT" count, "it means finalize
refused" (`95mon-hep29:167`). The same token still counts for a dependency edge. One value, two opposite
readings, in one module.

SUGGESTED DIRECTION, not a design. The honest signal for "may a dependent see this?" is not the
agent's self-report but whether the work REACHED THE DEPENDENT'S BASE: the runner already computes
integration explicitly (`integration_is_earned`, `INTEGRATION_EARNED_BY_*`/`INTEGRATION_REFUSED_*`)
and already records `retention_reasons: ["not-integrated"]`. An `executed:` edge on an in-queue
target plausibly wants that integration verdict, not `EXECUTION_SUCCESS_STATES`. Whether
`substantially-complete` should be dropped from that set wholesale, or the edge check should consult
integration separately, is a design decision with two consumers and belongs in a spec. Flag the
second-order effect before changing it: tightening this makes dependents `dependency-blocked` where
they previously ran, which is the CORRECT direction but will visibly stall Sets whose dependencies
habitually end `substantially-complete`, and `47cid-mek56` records that `dependency-blocked` has its own
is-forever defect. Fixing this one without that one converts wasted turns into stalled queues.

REPORTED BY the `92viv-kuy19` lane, which refused to act on its own plan because the plan's premise was
absent. It is filed as adjacent-code defect discovery, not as that plan's own unmet requirement.

## Summary

Runner dispatches a dependent whose executed: edge target finished substantially-complete, i.e. was never integrated, so the dependent runs against a tree missing the dependency's work

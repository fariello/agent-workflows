---
id: 44kix-taj65
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/44kix-taj65.jsonl; use `aw show 44kix-taj65`; agents read .aw/AGENT_QUICKSTART.md -->
THE DEFECT. The orchestrator dispatch path (`oc_runipd.py:5886-5924`) tests whether every child of
the Set reached `executed`. When they have not, it writes:

    runnable["status"] = "dependency-blocked"     # oc_runipd.py:5908

and then `continue`s. The run correctly keeps going - but the orchestrator is now
`dependency-blocked`, which is in `TERMINAL_STATES` (`oc_runipd.py:249`), so it is no longer
`queued` and the selection filter (`oc_runipd.py:5812`) excludes it FOREVER.

Consequence: its children can all reach `executed` later in the very same run, and the orchestrator
will still never be finalized. The event is even named `orchestrator-deferred`
(`oc_runipd.py:5914`) - a deferral is by definition something you come back to, and nothing ever
does.

WHY IT USUALLY HIDES. `dependency_depth` (`oc_runipd.py:3250`) treats every non-orchestrator
member of the Set as a prerequisite (`oc_runipd.py:3270-3279`), and depth is the FIRST key in
`queue_sort_key` (`oc_runipd.py:3285`). So an orchestrator normally sorts AFTER its children and is
not reached until they are done. The bug only bites when the orchestrator is dispatched while
children are still outstanding - which is exactly what happens when a child is slow, or blocked, or
when the children are not in this run's queue at all.

MEASURED. Run `run-20260905T050043Z-639569`: `25fuk-xir76` (Set `rununify`, an Order-0 orchestrator)
was deferred at 05:00:44, ONE SECOND into a 7h40m run, and stayed `dependency-blocked` for the
entire run. Three other orchestrators in that run (`60vaf-qeb84`, `17yar-jow69`, `10rub-kiy41`) ended `queued`,
i.e. never reached, so the incident shows the failure and the normal case side by side.

THE FIX. Do not write a terminal status for a condition that may clear. Leave the orchestrator
`queued` and let the next loop iteration re-test it - which is precisely what the loop already does
for items merely SKIPPED by the inner selection pass (`oc_runipd.py:5829-5833`), where no status is
written and the item is naturally reconsidered. The orchestrator path should behave the same way.

Reserve a terminal status for the genuinely dead case: a child that reached a non-success TERMINAL
state can never become `executed`, so THAT orchestrator really is finished and should say so. The
distinction "not ready yet" versus "can never be ready" is the same one item `47cid-mek56` covers for
ordinary items; this is its orchestrator-specific half. Fix them together if convenient, but neither
subsumes the other: `47cid-mek56` is about the drain-time mass-labelling path, this is about a single
write on the orchestrate branch.

GUARD AGAINST A NEW HANG. Leaving it `queued` must not let the loop spin forever re-testing an
orchestrator whose children will never finish. The drain-time path
(`oc_runipd.py:5847`, when `runnable is None`) already terminates a run whose remaining items are
unsatisfiable, so an orchestrator left queued with dead children will be labelled there. Verify that
explicitly rather than assuming it, and make sure the reported reason names the actual unfinished or
dead children.

SECOND, SEPARABLE DEFECT ON THIS PATH - "no children in queue" is reported as "unmet
dependencies" naming none. `_set_children_all_executed` (`oc_runipd.py:717-736`) returns
`(saw_child and not unfinished), unfinished`, so when the Set has NO children in this run's queue it
returns `(False, [])` under the documented "No children in-queue means nothing to gate on; treat as
not-all-done (safe)" branch. That produced `25fuk-xir76`'s event with `unfinished_children: []` and a
run summary reading "dependency-blocked (unmet dependencies)" while naming no dependency at all.

The safe default is CORRECT and must not change. The MESSAGE is the defect: distinguish "children
exist and are unfinished: <ids>" from "no children of Set <setid> are in this run's queue", and say
which. Note that for the second case waiting genuinely cannot help, so it IS legitimately terminal -
it should simply say so accurately instead of implying a dependency it cannot name.

Filed as one item because both defects live on the same ~40-line branch and a fix touching one should
correct the other. `25fuk-xir76`'s own children (`86vog-wib51`, `46fix-faq80`) are already `executed` on main,
so that orchestrator is finalizable by hand today, independent of this fix.

---

## Summary

an orchestrator deferred early can never finalize later in the same run: the deferral path writes a terminal status instead of leaving it queued

## ADDENDUM 2026-09-06 (measured at HEAD `844d195c`, during graduation)

Three corrections and additions found while graduating this item. The original analysis above is
accurate; it is INCOMPLETE in a way that would have made a literal implementation of its prescription
introduce a new hang.

FIRST, AND MOST IMPORTANT: THIS HAS NEVER WORKED, EVER.

    $ grep -rh "orchestrator-finalized" .aw/records/runs/*/events.jsonl | wc -l
    0
    $ grep -rh "orchestrator-deferred"  .aw/records/runs/*/events.jsonl | wc -l
    28

28 deferrals across 15 distinct orchestrators (`46ked-goh98`, `25fuk-xir76`, `95gak-xap67`, `31zak-ked78`, `93sok-geg93`,
`98saj-tan65`, `94sud-cud43`, `67tes-cux20`, `60pij-yek64`, `60vaf-qeb84`, `55kaz-niv97`, `58wim-vaw79`, `81toc-jar90`, `48zeb-vec94`, `97gob-hif73`);
ZERO successes in 102 runs. Every orchestrator now in `executed/` was finalized by a human or by an
agent doing manual whole-Set verification. It was born broken: the gated terminal transition landed
`99760832` (2026-08-24) and `finalize_orchestrator` was written `801dd28a` (2026-08-27), three days
later, against a gate that already refused it. So this is not a regression and not an edge case; the
feature has never once run.

SECOND: THE PRESCRIPTION ABOVE ("leave it `queued`") IS RIGHT FOR 27 OF THE 28 AND WOULD HANG THE 28TH.

There are TWO unrelated failures sharing the one `else` (`oc_runipd.py:7014`), proven by the two
reasons recorded on a single run (`run-20260905T211011Z-3780617`):

    25fuk-xir76 | reason: not-all-children-executed | unfinished: []
    60vaf-qeb84 | reason: finalize-refused          | unfinished: []

`60vaf-qeb84`'s `all_done` was TRUE. All five `wslayout` children are `executed`. The FINALIZE ITSELF
refused, for two stacked structural reasons, both reproduced verbatim:

    $ aw ipd set executed 60vaf-qeb84 --actor "aw oc run (orchestrator rollup)" -m "..."
    refused: no begin receipt for 60vaf-qeb84   # an orchestrator is never agent-executed, so none can exist

    # after writing one with `aw ipd begin` (probe receipt deleted immediately):
    refused: pre-transition gate did NOT conform
      IPD-S404 E-01/E-02: not 'performed'   V-01/V-02: empty Observed evidence

`check_checkpoint` (`ipd_lint.py:694-725`) applies the E/V requirement UNCONDITIONALLY and
`grep -c orchestrator agent_workflows/ipd_lint.py` is 0, so the linter has no orchestrator concept.
Leaving THIS case `queued` would retry a structurally impossible finalize every loop iteration. The
fix needs a three-way outcome (retire / reconsider / terminate), not a two-way one, with
`finalize-refused` classified TERMINATE.

THIRD: TWO REQUIREMENTS THE MAINTAINER STATED THAT THIS ITEM DOES NOT CAPTURE.

1. `aw run` RENDERS THE ORCHESTRATOR NULL-AND-VOID. The orchestrator exists for the AGENT-DRIVEN path;
   the runner's own ordering, isolation and per-child merge gate supersede its coordination role. So its
   `E-*`/`V-*` items are by design performed by NOBODY under `aw run`, which is why the honesty gate and
   the rollup are in direct contradiction. Retirement must be honest about being a rollup, not claim
   those items were performed.
2. IT MUST FIRE WHEN A RUN COMPLETES THE SET'S LAST OUTSTANDING CHILD, even if that run did not run the
   others. `_set_children_all_executed` (`oc_runipd.py:751-770`) reads `state["queue"]` ONLY, so this is
   unimplementable as written. `wslayout` passed its check incidentally: child `83hon-gez78` executed in an
   EARLIER run and was absent from this queue. Set completeness must be read from the PLANS TREE.

FOURTH: A COMPLETENESS CHECK OVER EXISTING MEMBERS IS UNSOUND, and this is the guard most likely to be
missed. `rununify`'s two children (`86vog-wib51`, `46fix-faq80`) are both `executed` on disk, so a naive "every
member executed" rule would retire `25fuk-xir76`. That would be WRONG: `25fuk-xir76`'s child table declares a row
`03+` ("one child per cohesive group of diverged symbols") that was NEVER AUTHORED. The Set is genuinely
mid-flight. Note the row token is literally `03+`, so exact numeric parsing is impossible in the one
case that matters, and the check must fail closed.

FIFTH: THE AGY RUNNER HAS NO ORCHESTRATE ACTION AT ALL, verified by object identity rather than grep:
`action_for`, `finalize_orchestrator` and `_set_children_all_executed` are ALL absent from
`agy_runipd`, which calls its own `determine_action` (`:1510-1514`) at `:1783`. So
`agy.determine_action('approved')` is `'execute'` where `oc.action_for('orchestrator','approved')` is
`'orchestrate'`: `aw agy run` would AGENT-EXECUTE an orchestrator, a worse failure than oc's.

SIXTH: `AGENTS.md:42` ASSERTS THIS WORKS and instructs agents not to raise it ("Do NOT raise ...
orchestrator finalization: those are solved"). Given 0 successes in 102 runs, that instruction has been
actively suppressing reports of a live defect. The text is GENERATED from `engine.py`'s managed-block
source, so a direct edit to `AGENTS.md` is reverted on the next install.

GRADUATED 2026-09-06 into spec `95mon-hep29` (approved by maintainer attestation) and plan Set `orchretire`:
orchestrator `37sah-piw87`, children `76tud-dat71` (shared on-disk eligibility predicate), `69sir-fof11` (the
runner-owned transition resolving the E/V and receipt gates), `74son-qip74` (both-host dispatch wiring plus
the AGENTS.md correction). The sibling item `47cid-mek56` remains open and separate: it owns the general
`dependency-blocked`-is-terminal defect for ORDINARY items and the all-or-nothing drain break, which
this Set deliberately excludes.

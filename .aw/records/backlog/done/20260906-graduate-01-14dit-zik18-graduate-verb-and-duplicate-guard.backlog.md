---
id: 14dit-zik18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/14dit-zik18.jsonl; use `aw show 14dit-zik18`; agents read .aw/AGENT_QUICKSTART.md -->
TWO HALVES, AND THE SECOND IS THE ONE THAT MATTERS. The maintainer's framing (2026-09-05): "We
need backlogs for turning backlogs and specs into IPDs/IPD sets - HOWEVER, we need a way to make sure
that the spec / backlog items have not already been addressed. We don't want multiple IPDs for the
same things, especially if already implemented."

=== HALF 1: THE GRADUATION PATH DOES NOT EXIST ===

Spec `76hik-sih74` describes it as shipped behavior. Section 1.3 lists "Author an IPD from an approved
spec" and "Graduate an open backlog item into an IPD" as dispositions of `aw <host> run`, and
Section 2.1 registers `--action plan`, whose legality rules (`:139`, `:270`) say it is legal
"only for an `approved` spec or `open` backlog item".

It cannot work. Measured 2026-09-05:

    $ aw oc run start --action plan 76hik-sih74
    runipd: '76hik-sih74' is a backlog item (...), not an IPD plan.

`runner_shared.discover_plans` walks only the two plans trees, so NO selector reaches a spec or a
backlog item however it is spelled. `--action plan` parses and its entire legal domain is
unreachable. Spec `52put-kuc22` (`to-review`) already recorded this measurement independently.

So today graduation happens by an agent reading an item and hand-authoring a plan. That works (it is
how most of the plans tree was built) but it is unenforced: nothing checks the handoff happened, and
nothing prevents it happening twice.

=== HALF 2: THE DUPLICATE / ALREADY-IMPLEMENTED GUARD ===

There is NO such check today. Verified: `check_engine` has `check.from-backlog-dangling` and
`check.from-spec-dangling`, which validate that a plan's `From-Backlog:`/`From-Spec:` id6
RESOLVES to a real artifact. Neither asks the reverse question - whether that source ALREADY has
plans, or whether its requirements are already implemented.

THE RAW MATERIAL EXISTS, which makes this tractable: 71 plans carry a source link, and grouping them
gives, for example, `From-Spec: 76hik-sih74` x9, `From-Backlog: 85pis-guz98` x8, `From-Spec: 50wuq-buw14` x7.

THE HARD PART, and why this must not be a naive uniqueness rule: MULTIPLE PLANS PER SOURCE ARE
LEGITIMATE AND NORMAL. A spec is deliberately decomposed into an ordered Set of child IPDs, and spec
`76hik-sih74`'s own graduation text says a run "may produce more than one IPD, and a spec when the work
needs one, because a single item's design does not always decompose into exactly one plan". So
`count > 1` is not evidence of duplication. The 9-plan `76hik-sih74` cluster is correct, not a defect.

WHAT THE GUARD ACTUALLY NEEDS TO DISTINGUISH:
  * LEGITIMATE DECOMPOSITION: several children of ONE Set, distinct Orders, non-overlapping scope.
  * ACCIDENTAL DUPLICATION: two plans in DIFFERENT Sets covering the same requirement, or a second
    plan authored for a source whose plans already reached `executed`.
  * ALREADY IMPLEMENTED: the source's work is done but its own status was never advanced, so a fresh
    graduation would re-do landed work. This is the expensive failure the maintainer is guarding
    against.

MINIMUM USEFUL VERSION, if the full classifier is too much: a PRE-GRADUATION WARNING that reports
every existing plan carrying this source id6 with its status and Set, so whoever graduates sees
"76hik-sih74 already has 9 plans, 7 executed" before authoring a tenth. Advisory and read-only; it does
not need to decide, only to show. That alone would prevent the costly case.

BLOCKED ON A KNOWN GAP FOR THE 'ALREADY IMPLEMENTED' HALF: there is no per-requirement tracking, so
'is requirement G5 built?' cannot be answered mechanically. A spec carries ONE whole-artifact status,
no partial-implementation state, and `implemented` requires only a resolvable citation rather than
semantic verification (`attention_contract.py:369-376` says so plainly). That question is tracked
separately in backlog `12cat-yud56`; this item can ship its plan-level guard without waiting for it, and
should say honestly which of the three cases above it can and cannot detect.

SEQUENCING NOTE: build the guard BEFORE or WITH the verb, not after. A working `--action plan` with
no duplicate check is a machine for generating redundant plans faster than a human can.

## Summary

no way to turn a spec or backlog item into an IPD through the runner, and no check that the work was not already done: needs both the verb and a duplicate/already-implemented guard

## PARTIAL OBSOLESCENCE OF HALF 1, measured 2026-09-08 at HEAD a2e0438a during graduation

TWO OF HALF 1's THREE PREMISES ARE OVERTAKEN BY SHIPPED WORK, and one of them shipped the day BEFORE
this item was filed. Half 2 (the guard) is unaffected and is graduated whole.

FIRST, `--action plan` NO LONGER MISROUTES; IT FAILS CLOSED. This item's reproduction shows
`aw oc run start --action plan 76hik-sih74` yielding "'76hik-sih74' is a backlog item (...), not an IPD plan."
That is no longer the failure mode. Measured:

    ACTION_CHOICES     = ('review', 'plan', 'execute')
    ACTION_IMPLEMENTED = frozenset({'review'})
    enforce_requested_action('plan', ...) -> DriverError:
      "--action plan is not implemented yet. Only --action review is available; plan's per-type
       legality table (spec 76hik-sih74 2.6) needs the per-type dispatch this runner does not have.
       No run was started. To review instead, run: aw oc review <selector>"

That landed in `a3bb14bf` ("revsweep 91kat-jer88") on 2026-09-05, and this item was filed 2026-09-06
(`46424252`). So the operator-facing hazard the item leads with was already gone when it was written.
The refusal must NOT be re-implemented.

SECOND, "NO SELECTOR REACHES A SPEC OR A BACKLOG ITEM HOWEVER IT IS SPELLED" IS NOW FALSE FOR SPECS.
`runner_shared.discover_specs` exists, is documented as "the SPEC sibling of `discover_plans`", reads
identity through `check_engine._ITEM_ID_RE`, status through `selectors.read_front_matter_status`, and
enumerates through `check_engine._iter_spec_records` so it adds NO new path literal (guarded by an AST
test rejecting a new `"records/specs"` literal in that module). Measured, it finds 9 specs including
`76hik-sih74` at `status='approved'`. Executed plan `27xuw-yag50` E-05 shipped it: "Let needs-review discovery
reach the SPECS tree".

WHAT SURVIVES OF HALF 1, and it is what was graduated: `discover_specs` has exactly ONE consumer, the
review sweep (`runner_shared.py:1107`). It is not wired into selector expansion or the queue builder,
so a spec still cannot be the SUBJECT of a `plan` action. And there is no backlog equivalent at all:
no `discover_backlog` exists, so that half means BUILDING an enumeration rather than consuming one,
which is a materially larger change. Plan `26jis-der60` OQ-01 escalates whether it belongs there or in a
follow-on; if it is deferred, this item should be set `graduated` rather than `done`.

THIS ITEM IS ITS OWN BEST ARGUMENT FOR HALF 2, and the finding is recorded because it is the clearest
possible demonstration. Spec `52put-kuc22`, which this item cites as having independently recorded the same
measurement, ALREADY has THREE executed plans carrying `From-Spec: 52put-kuc22` (`63dan-juy45`, `27xuw-yag50`,
`22mut-gek28`). Had the pre-graduation view this item asks for existed, whoever filed it would have seen
those three and scoped Half 1 differently from the start, and would not have written two premises that
had already shipped. That is exactly the waste the guard prevents.

HALF 2's NUMBERS UPDATED, since the item's are five days stale: 125 plans carry a source link (the
item recorded 71) across 72 distinct sources, of which 17 have MORE THAN ONE plan. Largest clusters:
`From-Spec: 76hik-sih74` x9 (8 executed, 1 not-executed), `From-Backlog: 85pis-guz98` x8 (all executed),
`From-Spec: 50wuq-buw14` x7 (4 executed, 3 approved), `From-Spec: 69pev-qin86` x6 (all executed),
`From-Backlog: 90sen-voq15` x4 (3 executed, 1 superseded). The item's central design constraint holds: the
nine-plan `76hik-sih74` cluster is CORRECT decomposition, so no `count > 1` rule may be built.

Also re-verified as still true: no reverse-direction, duplicate, or already-implemented check exists
(only the forward `check.from-backlog-dangling` and `check.from-spec-dangling`); and the
already-implemented case remains mechanically unanswerable for the reason this item gives, tracked by
backlog `12cat-yud56` (still open).

GRADUATED to the `graduate` Set: orchestrator `54kig-mav63`, child 01 `99sur-pad41` (the read-only advisory
pre-graduation view, the item's "minimum useful version", which states its own limits in its OUTPUT),
child 02 `26jis-der60` (make a spec selector reachable for the `plan` action by CONSUMING `discover_specs`,
and call the view there so the guard is reached). The guard is Order 01 because this item's sequencing
note requires it: "A working `--action plan` with no duplicate check is a machine for generating
redundant plans faster than a human can." `26jis-der60` closes this item.

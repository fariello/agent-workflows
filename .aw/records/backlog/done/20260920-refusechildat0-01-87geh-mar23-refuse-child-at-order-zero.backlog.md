---
id: 87geh-mar23
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/87geh-mar23.jsonl; use `aw show 87geh-mar23`; agents read .aw/AGENT_QUICKSTART.md -->
E-03 OF PLAN 23tub-baq26 REQUIRED A RECORDED DECISION, NOT A BUILD, and this item is that record.

THE DECISION: do NOT add the refusal in 23tub-baq26. Reasons, in order of weight.
1. 23tub-baq26 CLOSED THE ACCIDENTAL PATH, which was the whole observed problem. Nobody types `--order 0` on a child; they omit the flag, and the verb used to substitute zero. With an absent flag now preserving each plan's own Order, a refusal would only ever catch an EXPLICIT `--order 0` on a `Kind: child`, a far rarer mistake.
2. A REFUSAL CHANGES A VERB'S CONTRACT, and `aw group ... --set <new>` is the RECOMMENDED RECOVERY for a setid collision (spec 77sin-div76 I4). A new failure mode on the repair path can block a repair, which is the same class of harm the original defect had.
3. IT MUST BE CONDITIONAL ON `- Kind: child`, because an ORCHESTRATOR at Order 0 is correct and common. That conditionality is cheap to state and easy to get wrong, and getting it wrong breaks the common case.

THE COUNTER-ARGUMENT IS REAL, which is why this is filed rather than dismissed. `aw ipd lint` ALREADY KNOWS the rule (IPD-M104: "child Order must be an integer >= 1") and the write site does not consult it. That is the same shape 30dud-tov65 documents for setid collisions at creation: a rule that lives in the checker and not at the moment of writing. Measured during 23tub-baq26: with a child at Order 0 on disk, `aw ipd lint` exits 1 on IPD-M104 while `aw check plans` and bare `aw check` both exit 0, so nothing in a repo-wide sweep reports it (the reachability half of that is 54vor-paz95's subject).

IF BUILT, the acceptance criteria are: refuse only when the target plan's front matter says `- Kind: child` AND the resolved Order is 0; permit an orchestrator at 0 unconditionally, with a test pinning that case; and name the plan and the rule in the refusal message so an operator can pass a deliberate override or fix the Order.

## Summary

Decide whether aw group/rename should refuse to place a Kind: child at Order 0 (consult IPD-M104 at the write site)

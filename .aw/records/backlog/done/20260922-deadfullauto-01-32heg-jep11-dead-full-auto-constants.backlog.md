---
id: 32heg-jep11
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/32heg-jep11.jsonl; use `aw show 32heg-jep11`; agents read .aw/AGENT_QUICKSTART.md -->
Found while executing plan 54zay-qid96 (hostdedup Order 01).

`agent_workflows/runner_shared.py` defines `FULL_AUTO_ACTOR = "aw-driver/full-auto"` and
`FULL_AUTO_APPROVAL_MESSAGE = "Auto-approved via --full-auto (review passed all gates)"`. Measured at
HEAD ee20e831: NOTHING reads either name -- not the module itself, not either runner, not the suite.
Each runner defines its OWN pair and reads those, and neither shared value matches either host: the
hosts' actor is `aw oc run --full-auto` / `aw agy run --full-auto` and their message is
"auto-approved by --full-auto: review readiness cleared (not human approval)".

WHY THIS IS WORTH REMOVING RATHER THAN LEAVING. When `set_plan_approved` was lifted into
`runner_shared` by `54zay-qid96`, the obvious-looking implementation was for the shared body to read these
names, since they are already in scope under exactly the right spelling. That would have silently
re-attributed EVERY host's auto-approval to `aw-driver/full-auto` in permanent plan history AND changed
the recorded approval message on both hosts, while every existing test stayed green. The trap is live
for the next author who reaches for the obvious name.

MITIGATION IN PLACE, WHICH IS WHY THIS IS LOW AND A CHORE: both constants now carry a prominent note
at their definition stating that they are dead, that they match no host, and that the shared
`set_plan_approved` deliberately takes both values from its CALLER instead. So the trap is labelled.

WHY `54zay-qid96` DID NOT DELETE THEM: removing a public module attribute is a compatibility change, and
that plan's scope is a pure code MOVE with no behavior change authorized.

## Summary

runner_shared carries two dead FULL_AUTO_* constants whose values match no host

---
id: 31pof-wem18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/31pof-wem18.jsonl; use `aw show 31pof-wem18`; agents read .aw/AGENT_QUICKSTART.md -->
Named as explicitly OUT OF SCOPE by durablecapture 01 (`77fuj-dij49`) F-8, and filed here so the gap has a durable carrier instead of living only in that plan's prose (which is the exact failure mode `77fuj-dij49` exists to close, so leaving it uncarried would have been self-refuting).

THE GAP: the walkthroughs tree is `tracked=False` in the attention contract and gets FILENAME-ONLY checking, so a walkthrough may describe any number of live defects and no tool reads a word of it. `77fuj-dij49` closed the IPD route (a `## Deferred / out of scope` row or an `open`/`deferred` question must now name a typed durable carrier) and deliberately did NOT touch this one.

WHY IT WAS DEFERRED RATHER THAN FIXED, quoting that plan: "they are \`tracked=False\` and filename-only checked by design. Changing that is a records-policy change with its own blast radius; this plan makes the IPD route reliable instead."

NOT NECESSARILY A CODE CHANGE. The cheapest resolution may be a documented rule that a walkthrough is never a carrier and defects belong in a backlog item, which is already what `77fuj-dij49`'s accepted-carrier set enforces. Decide that before building any walkthrough reader.

## Summary

Walkthroughs are tracked=False and filename-only checked, so a defect recorded only in a walkthrough is invisible to every gate

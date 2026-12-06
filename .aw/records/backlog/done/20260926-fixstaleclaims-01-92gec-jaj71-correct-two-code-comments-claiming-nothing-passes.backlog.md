---
id: 92gec-jaj71
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/92gec-jaj71.jsonl; use `aw show 92gec-jaj71`; agents read .aw/AGENT_QUICKSTART.md -->
Two code comments repeat the false claim that nothing passes commit trailers, even though driver-side commit sites pass them:

1. agent_workflows/run_evidence.py (symbol RUN_FINDING_CODES['RUN-COMMIT-CONTENTS'].waiting_on): states that nothing in the tree passes trailers yet.
2. agent_workflows/ipd_lifecycle.py (attribution docstring in _scope_attributed_commits): states essentially no commit in history carries one yet, so nothing can be consumed today (backlog 18hik-vey30).

The pointer to backlog 18hik-vey30 is dead because 18hik-vey30 is done (wired by executed plan 39xok-bew39).
The correct statement for both locations is: driver-side sites pass them; nothing reads them back.

## Summary

Correct two code comments claiming nothing passes AW-Run/AW-Item trailers

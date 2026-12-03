---
id: 232wcg
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/232wcg.jsonl; use `aw show 232wcg`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

runner_shared.assert_child_tool_identity raises runner_shared.ToolIdentityError, a DIFFERENT class from the one both hosts catch, so a run-fatal tool-identity mismatch is silently downgraded to an item-local failure

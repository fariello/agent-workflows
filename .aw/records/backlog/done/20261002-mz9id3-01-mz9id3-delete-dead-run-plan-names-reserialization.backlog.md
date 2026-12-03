---
id: mz9id3
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/mz9id3.jsonl; use `aw show mz9id3`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

cli._run_plan_names is unreachable dead code: it reserializes argv for the normalize_plan_names script, but the plan-names verb was removed in awcmdsurf Order 05 and no dispatch site remains, so its hand-maintained passthrough list can rot unnoticed beside the live one that caused xym8g8

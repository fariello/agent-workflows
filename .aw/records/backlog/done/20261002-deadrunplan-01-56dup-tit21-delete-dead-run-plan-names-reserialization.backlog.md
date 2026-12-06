---
id: 56dup-tit21
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/56dup-tit21.jsonl; use `aw show 56dup-tit21`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

cli._run_plan_names is unreachable dead code: it reserializes argv for the normalize_plan_names script, but the plan-names verb was removed in awcmdsurf Order 05 and no dispatch site remains, so its hand-maintained passthrough list can rot unnoticed beside the live one that caused 80new-joh42

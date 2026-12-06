---
id: 52kag-zaf85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/52kag-zaf85.jsonl; use `aw show 52kag-zaf85`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

SuiteCheckResult.summary was ALWAYS empty in production: run_suite_check read tool_event['stdout_excerpt'], a key build_tool_event has never written, so every gate refusal said 'no summary line parsed' and could not name a failing test

---
id: xym8g8
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/xym8g8.jsonl; use `aw show xym8g8`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw sanitize --json emits nothing on stdout because the cli dispatcher forwards --agent to leak_sanitizer.main but never forwards --json, so the advertised flag silently produces no payload

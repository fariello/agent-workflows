---
id: 80new-joh42
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/80new-joh42.jsonl; use `aw show 80new-joh42`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw sanitize --json emits nothing on stdout because the cli dispatcher forwards --agent to leak_sanitizer.main but never forwards --json, so the advertised flag silently produces no payload

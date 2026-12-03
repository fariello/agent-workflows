---
id: j9v1kn
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/j9v1kn.jsonl; use `aw show j9v1kn`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

selectors._read_header hard-capped its read at 4096 bytes, so a '- Set:'/'- Id:'/'- Status:' bullet past that offset was invisible: 69 plans silently dropped from setid resolution, wedging orchestrator 7ewc74 forever

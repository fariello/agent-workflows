---
id: 49was-zoz87
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/49was-zoz87.jsonl; use `aw show 49was-zoz87`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

selectors._read_header hard-capped its read at 4096 bytes, so a '- Set:'/'- Id:'/'- Status:' bullet past that offset was invisible: 69 plans silently dropped from setid resolution, wedging orchestrator 23ruk-qaz33 forever

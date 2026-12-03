---
id: 4r91r1
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/4r91r1.jsonl; use `aw show 4r91r1`; agents read .aw/AGENT_QUICKSTART.md -->
/tmp/opencode/b2.md

## Summary

aw attention's disposition-mismatch check is silently dead in the .aw layout: its path guard tests a legacy prefix that never matches, and its index would be wrong even if it did

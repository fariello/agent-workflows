---
id: pyk78c
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/pyk78c.jsonl; use `aw show pyk78c`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

check_engine._status_meta reads the first - Status: anywhere in the file instead of within the metadata region, so a plan with no front-matter Status that quotes an executed line reads as executed

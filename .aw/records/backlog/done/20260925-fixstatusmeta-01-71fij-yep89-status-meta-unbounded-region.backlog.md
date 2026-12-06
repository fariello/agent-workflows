---
id: 71fij-yep89
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/71fij-yep89.jsonl; use `aw show 71fij-yep89`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

check_engine._status_meta reads the first - Status: anywhere in the file instead of within the metadata region, so a plan with no front-matter Status that quotes an executed line reads as executed

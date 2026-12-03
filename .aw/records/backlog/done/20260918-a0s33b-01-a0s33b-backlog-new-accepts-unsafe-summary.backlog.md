---
id: a0s33b
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/a0s33b.jsonl; use `aw show a0s33b`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw backlog new does not validate --summary against the contract its own checker enforces, so it writes an item that aw check backlog immediately flags backlog.summary-unsafe (over MAX_DESCRIPTIVE_LEN), instead of refusing at creation

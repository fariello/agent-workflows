---
id: 59foq-dos18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/59foq-dos18.jsonl; use `aw show 59foq-dos18`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw backlog new does not validate --summary against the contract its own checker enforces, so it writes an item that aw check backlog immediately flags backlog.summary-unsafe (over MAX_DESCRIPTIVE_LEN), instead of refusing at creation

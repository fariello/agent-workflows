---
id: no88yi
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/no88yi.jsonl; use `aw show no88yi`; agents read .aw/AGENT_QUICKSTART.md -->
aw find accepts --limit (registered in the shared noun-verb loop), but in human output mode it is silently ignored and prints all matched rows without truncation. Measured at aw find plans --limit 3, which printed all 1329 plans. IPD okiso1 scoped and implemented --limit for the --agent stream only. Handed off from moegsl deferred row 3 / F-04.

## Summary

aw find --limit inert in human mode

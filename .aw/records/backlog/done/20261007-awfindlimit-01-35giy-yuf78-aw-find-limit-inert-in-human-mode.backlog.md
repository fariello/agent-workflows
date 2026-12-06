---
id: 35giy-yuf78
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/35giy-yuf78.jsonl; use `aw show 35giy-yuf78`; agents read .aw/AGENT_QUICKSTART.md -->
aw find accepts --limit (registered in the shared noun-verb loop), but in human output mode it is silently ignored and prints all matched rows without truncation. Measured at aw find plans --limit 3, which printed all 1329 plans. IPD 44juc-vuk51 scoped and implemented --limit for the --agent stream only. Handed off from 30ber-jof41 deferred row 3 / F-04.

## Summary

aw find --limit inert in human mode

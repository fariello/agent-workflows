---
id: 76xox-dax68
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/76xox-dax68.jsonl; use `aw show 76xox-dax68`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

runner_shared.execute_item_core writes spec_edits_reconciliation but the only reader looks for spec_edits, so the end-of-run spec report reports every item as not-finalized

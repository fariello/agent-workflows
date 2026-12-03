---
id: tm5vnx
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/tm5vnx.jsonl; use `aw show tm5vnx`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

runner_shared.execute_item_core writes spec_edits_reconciliation but the only reader looks for spec_edits, so the end-of-run spec report reports every item as not-finalized

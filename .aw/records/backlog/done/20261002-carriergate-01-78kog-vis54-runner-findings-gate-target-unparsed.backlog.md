---
id: 78kog-vis54
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/78kog-vis54.jsonl; use `aw show 78kog-vis54`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

Runner review-findings dependency gate never fires: dependency_status_detailed passes a parsed ItemDependency to dependency_target_id6, which re-parses a string and returns None for every edge, so subject_gating_blocks receives the raw token and matches no Subject-Id

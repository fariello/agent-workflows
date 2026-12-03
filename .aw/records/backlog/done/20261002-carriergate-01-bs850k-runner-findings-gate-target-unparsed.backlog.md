---
id: bs850k
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/bs850k.jsonl; use `aw show bs850k`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

Runner review-findings dependency gate never fires: dependency_status_detailed passes a parsed ItemDependency to dependency_target_id6, which re-parses a string and returns None for every edge, so subject_gating_blocks receives the raw token and matches no Subject-Id

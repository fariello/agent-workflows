---
id: gapf1m
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/gapf1m.jsonl; use `aw show gapf1m`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found by 6bxlzb E-01 at 470e81220. zs7a45 E-01 asks to delete a symbol that no longer exists, and its expected definition counts (releases 8 including _in_metadata_region) are stale. tfvby1 V-items search for _in_metadata_region, which now also matches artifact_meta._legacy_in_metadata_region.

## Summary

Plans zs7a45, tfvby1 and k6jd6l still name releases._in_metadata_region, which 3466h8 (135a585b2) already deleted; retarget them to releases._set_bullet_via_meta and artifact_meta._legacy_in_metadata_region (added by 6bxlzb).

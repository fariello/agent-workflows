---
id: 57suy-jek21
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/57suy-jek21.jsonl; use `aw show 57suy-jek21`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found by 87gaf-tes26 E-01 at 470e81220. 36tez-qaz18 E-01 asks to delete a symbol that no longer exists, and its expected definition counts (releases 8 including _in_metadata_region) are stale. 23pim-nin82 V-items search for _in_metadata_region, which now also matches artifact_meta._legacy_in_metadata_region.

## Summary

Plans 36tez-qaz18, 23pim-nin82 and 65fan-nod14 still name releases._in_metadata_region, which 33jud-pub66 (135a585b2) already deleted; retarget them to releases._set_bullet_via_meta and artifact_meta._legacy_in_metadata_region (added by 87gaf-tes26).

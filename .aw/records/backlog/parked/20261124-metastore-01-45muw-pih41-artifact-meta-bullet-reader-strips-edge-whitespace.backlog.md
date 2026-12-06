---
id: 45muw-pih41
status: parked
---
<!-- aw-managed: metadata lives in .aw/records/meta/45muw-pih41.jsonl; use `aw show 45muw-pih41`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

artifact_meta bullet reader strips edge whitespace-class control chars (FF, VT, FS-US, NEL) from values, hiding them from is_safe_descriptive checks in backlog.validate_item and specs.validate_spec

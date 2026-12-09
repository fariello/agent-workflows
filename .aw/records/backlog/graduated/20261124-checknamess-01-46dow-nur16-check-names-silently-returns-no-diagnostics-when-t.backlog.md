---
id: 46dow-nur16
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/46dow-nur16.jsonl; use `aw show 46dow-nur16`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

check_names silently returns no diagnostics when the plan-name normalizer (.aw/system/setup-repo/tools/normalize_plan_names.py) cannot be located, so check.name-nonconformant vanishes without a warning

---
id: 36hak-qem43
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/36hak-qem43.jsonl; use `aw show 36hak-qem43`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Profile and optimize the top remaining >2s thorough-suite tail tests (test_production_fix_it.py at ~123 CPU-s, test_attributable_typecheck.py at ~30 CPU-s, and test_family_root_agent_conformance[runs] at ~7-11s) so pytest-xdist worksteal does not stall on long tail items at 6 workers.

## Summary

Reduce top thorough-suite tail-straggler test durations (test_production_fix_it, test_attributable_typecheck, conformance roots)

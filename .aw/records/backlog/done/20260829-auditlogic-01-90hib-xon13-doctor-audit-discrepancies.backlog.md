---
id: 90hib-xon13
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/90hib-xon13.jsonl; use `aw show 90hib-xon13`; agents read .aw/AGENT_QUICKSTART.md -->
Surface artifact location and status discrepancies in `aw doctor` (and evaluate `aw check`) by extracting the audit logic in `run_viewer.py` (`audit_step_artifact` / `find_artifact_file`) into a shared reusable module. This ensures `aw runs`, `aw doctor`, and other diagnosis tooling share a single source of truth for artifact location/status drift, preventing inter-tool discrepancy divergence, while also accounting for active/live runner states.

## Summary

Surface artifact and status discrepancies in aw doctor via shared audit engine

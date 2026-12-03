---
id: revnjq
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/revnjq.jsonl; use `aw show revnjq`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw migrate-layout + install-time migration are dead when pip-installed: agent_workflows.layout_migration module-level imports the unshipped tools.awphysical -> ModuleNotFoundError. Ship tools.awphysical in the package or inline the inventory it needs.

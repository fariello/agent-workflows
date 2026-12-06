---
id: 36qex-xak36
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/36qex-xak36.jsonl; use `aw show 36qex-xak36`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw migrate-layout + install-time migration are dead when pip-installed: agent_workflows.layout_migration module-level imports the unshipped tools.awphysical -> ModuleNotFoundError. Ship tools.awphysical in the package or inline the inventory it needs.

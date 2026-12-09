---
id: 80vih-xeh17
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/80vih-xeh17.jsonl; use `aw show 80vih-xeh17`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during Batch U03 (44xiw-noh13) inside metastore-code.cutover.patch: agent_workflows/check_engine.py::_check_identity_slots interpolates raw absolute path strings {owner} and {other_slot_holders[0]} into Drift.detail for check.id6-identity-slot instead of normalizing via _finding_rel_path(repo_root, ...). This leaks machine-local absolute paths into --json and --agent check output.

## Summary

Normalize paths via _finding_rel_path in check_engine._check_identity_slots instead of emitting raw absolute paths

- Id: vzlk5x
- Status: open
- Set: vzlk5x
- Work-Kind: bug
- Priority: medium
- Summary: Normalize paths via _finding_rel_path in check_engine._check_identity_slots instead of emitting raw absolute paths
- Short-Description: Normalize paths via _finding_rel_path in check_engine._check_identity_slots instead of emitting raw absolute paths
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-29 created (aw backlog): Normalize paths via _finding_rel_path in check_engine._check_identity_slots instead of emitting raw absolute paths

Observed during Batch U03 (g1hcns) inside metastore-code.cutover.patch: agent_workflows/check_engine.py::_check_identity_slots interpolates raw absolute path strings {owner} and {other_slot_holders[0]} into Drift.detail for check.id6-identity-slot instead of normalizing via _finding_rel_path(repo_root, ...). This leaks machine-local absolute paths into --json and --agent check output.

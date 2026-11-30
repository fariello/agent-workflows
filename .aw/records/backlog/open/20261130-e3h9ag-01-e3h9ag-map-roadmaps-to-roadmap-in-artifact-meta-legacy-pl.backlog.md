- Id: e3h9ag
- Status: open
- Set: e3h9ag
- Work-Kind: bug
- Priority: high
- Summary: Map roadmaps to roadmap in artifact_meta._LEGACY_PLURAL_TO_TYPE and _normalize_legacy_types
- Short-Description: Map roadmaps to roadmap in artifact_meta._LEGACY_PLURAL_TO_TYPE and _normalize_legacy_types
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Map roadmaps to roadmap in artifact_meta._LEGACY_PLURAL_TO_TYPE and _normalize_legacy_types

Observed during unmarked test Batch U05 (5chdxb) inside .aw/system/cutover/metastore-code.cutover.patch. agent_workflows/artifact_meta.py::SUPPORTED_TYPES and agent_workflows/artifact_meta.py::REGISTRY register the 'roadmap' record type, and artifact_meta.create plus aw group roadmaps both write 'set' updates into .aw/records/meta/<id6>.jsonl. However, agent_workflows/artifact_meta.py::_LEGACY_PLURAL_TO_TYPE omits the 'roadmaps': 'roadmap' mapping and agent_workflows/artifact_meta.py::_normalize_legacy_types omits ('.roadmap.md', 'roadmaps') from suffix_map. Because check_engine.py (check_name_identity, check_setid_length, and sibling scanners) looks up _LEGACY_PLURAL_TO_TYPE.get(record_type), roadmaps receive None, skip _meta_state_map, read only the in-file YAML mirror (which omits set), and report 0 findings when a roadmap's logged set diverges from its filename setid. Reproduced on a minimal schema-2 fixture (artifact_meta.create('bbb222', 'roadmap', {'title': 'R', 'set': 'otherset'}) at .aw/records/roadmaps/20260917-myroadmap-01-bbb222-r.roadmap.md): check_engine.check_name_identity returns [] instead of 1 check.identity-absent-from-name finding. Blocks tests/test_identity_rename_hint.py::TestIdentityRenameHint::test_roadmap_tree_conforming_set_group_hint_resolves.

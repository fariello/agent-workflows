- Id: 7zhf0k
- Status: open
- Set: 7zhf0k
- Work-Kind: bug
- Priority: high
- Summary: Register graduated_to field for spec records in artifact_meta.TYPE_FIELDS
- Short-Description: Register graduated_to field for spec records in artifact_meta.TYPE_FIELDS
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-29 created (aw backlog): Register graduated_to field for spec records in artifact_meta.TYPE_FIELDS

Observed during unmarked test Batch U04 (qh6a6q) inside .aw/system/cutover/metastore-code.cutover.patch. agent_workflows/artifact_meta.py::TYPE_FIELDS registers graduated_to (string list, generic) on backlog records but omits graduated_to on spec records. Specification 4sd62s (graduation_targets table), .aw/records/specs/README.md (updated in metastore-docs.cutover.patch), live repository specs (7ckptx, k3yx72, kw5y2s, 89xjll, z7nbn1), agent_workflows/check_engine.py::read_source_graduated_to, and agent_workflows/releases.py::check_graduated_to all require specs to carry logged graduated_to entries. Creating or reading a schema-2 spec with graduated_to raises ValueError: unknown field 'graduated_to' for record type 'spec' and blocks tests/test_graduation_forward_links.py::GraduationForwardLinksTests::test_case_8_spec_source.

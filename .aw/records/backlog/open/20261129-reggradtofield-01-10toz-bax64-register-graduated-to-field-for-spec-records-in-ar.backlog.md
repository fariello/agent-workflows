---
id: 10toz-bax64
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/10toz-bax64.jsonl; use `aw show 10toz-bax64`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during unmarked test Batch U04 (30dop-wot90) inside .aw/system/cutover/metastore-code.cutover.patch. agent_workflows/artifact_meta.py::TYPE_FIELDS registers graduated_to (string list, generic) on backlog records but omits graduated_to on spec records. Specification 45xew-rij49 (graduation_targets table), .aw/records/specs/README.md (updated in metastore-docs.cutover.patch), live repository specs (50wuq-buw14, 34var-nim29, 69pev-qin86, 72wad-nit19, 52zoy-zeg35), agent_workflows/check_engine.py::read_source_graduated_to, and agent_workflows/releases.py::check_graduated_to all require specs to carry logged graduated_to entries. Creating or reading a schema-2 spec with graduated_to raises ValueError: unknown field 'graduated_to' for record type 'spec' and blocks tests/test_graduation_forward_links.py::GraduationForwardLinksTests::test_case_8_spec_source.

## Summary

Register graduated_to field for spec records in artifact_meta.TYPE_FIELDS

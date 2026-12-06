---
id: 88mag-nag28
status: parked
---
<!-- aw-managed: metadata lives in .aw/records/meta/88mag-nag28.jsonl; use `aw show 88mag-nag28`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In tools/fixture_codemod.py::_parse_bullet_site, any ## section appearing between metadata bullets and ## Workflow history is collected into body_sections and passed to RecordBuilder.backlog(..., body=...), which appends body after ## Workflow history. Measured on tests/test_backlog.py::BacklogPreservationTests::test_header_prose_survives during 39kof-bes18 Step 3: pre-history ## What is wrong prose was relocated after ## Workflow history without failing equivalence. Refuse fixtures with pre-history sections before ## Workflow history as unsupported-shape.

## Summary

fixture_codemod._parse_bullet_site relocates pre-history heading sections after ## Workflow history via body=

---
id: 20tez-wod47
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/20tez-wod47.jsonl; use `aw show 20tez-wod47`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Both agent_workflows/doctor.py::_extract_dangling_references and tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references extract inline code with a single-backtick regex. A standard CommonMark double-backtick span containing inner backticks (such as the quoted-text citation form in spec 34var-nim29 Section 11.1) leaves an unpaired trailing backtick and inverts every subsequent backtick span on the line or in the file. Discovered while executing IPD 26yaj-mek30.

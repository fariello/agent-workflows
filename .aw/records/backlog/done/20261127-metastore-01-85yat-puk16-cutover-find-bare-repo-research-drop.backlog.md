---
id: 85yat-puk16
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/85yat-puk16.jsonl; use `aw show 85yat-puk16`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/cli.py::_find_type_records, resolve_project_context(target_repo=...) places logical_roots['records'] under AW_HOME instead of repo/.aw/records for bare repos without .aw/config/ (see 34raq-qis62). Post-cutover, artifact_meta.query marks in-repo records as orphans and the research branch (if st is None or st.id_derived: continue) drops them from aw find -p, breaking tests/test_record_builder_slow.py::test_visibility_find_attention_check.

## Summary

Post-cutover cli._find_type_records uses resolve_project_context instead of legacy_context, dropping research records in aw find on bare repos (see 34raq-qis62)

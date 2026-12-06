---
id: 64cum-kef90
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/64cum-kef90.jsonl; use `aw show 64cum-kef90`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In the metadata-store cutover code patch (.aw/system/cutover/metastore-code.cutover.patch), agent_workflows/hooks/ipd_dependency_statement_gate.py::_staged_ipd_overlay (around lines 121-162) executes 'if res.kind != "ok" or res.state is None: continue' when artifact_meta.read_at returns ReadAtResult(kind='corrupt') on a staged meta/<id6>.jsonl whose item_dependencies value is malformed (for example, duplicate edges). Dropping the corrupt entry leaves overlay_states empty, so the pre-commit gate returns exit code 0 instead of refusing with check.ipd-dependency-malformed. Discovered during IPD 66fan-tew74; blocks HookRefusalTests.test_refuses_staged_malformed in tests/test_ipd_dependency_statement_gate.py.

## Summary

Dependency pre-commit hook fails open when staged meta log fails replay with corrupt item_dependencies

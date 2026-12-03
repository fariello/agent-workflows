---
id: owalp5
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/owalp5.jsonl; use `aw show owalp5`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during rehearsal plan 5qyba0 (run-20261201T214211Z-960006) on the patched schema-2 clone: tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases fails in make test-all with AssertionError (Expected exactly 1 finding for .aw/nope/README.md, got 2 findings including doctor.dangling-doc-reference for INDEX.md). Plan i1gsan E-02 removed INDEX.md from agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST inside .aw/system/cutover/metastore-code.cutover.patch without updating the test fixture string in tests/test_agents_block_target_neutral.py (Contains allowlisted TODO.md and INDEX.md.). Update that fixture in .aw/system/cutover/metastore-code.cutover.patch (formatted under ruff 0.4.4) to assert on currently allowlisted filenames (for example TODO.md and DECISIONS.md) so the test passes on the switched tree.

## Summary

Replace retired INDEX.md allowlist fixture in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch

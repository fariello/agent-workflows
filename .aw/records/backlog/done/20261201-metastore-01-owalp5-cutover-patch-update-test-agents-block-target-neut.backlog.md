- Id: owalp5
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Replace retired INDEX.md allowlist fixture in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch
- Short-Description: Replace retired INDEX.md allowlist fixture in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-02 done (aw backlog): closed by aw agy run: IPD 4xjdl3 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261201-metastore-348-4xjdl3-replace-retired-index-md-allowlist-fixture-in-test-agents-bl.ipd.md); evidence .aw/records/plans/executed/20261201-metastore-348-4xjdl3-replace-retired-index-md-allowlist-fixture-in-test-agents-bl.ipd.md
- 2026-12-02 graduated (aw set): Graduated to metastore Order 348 (4xjdl3)
- 2026-12-02 created (aw backlog): Replace retired INDEX.md allowlist fixture in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch

Observed during rehearsal plan 5qyba0 (run-20261201T214211Z-960006) on the patched schema-2 clone: tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases fails in make test-all with AssertionError (Expected exactly 1 finding for .aw/nope/README.md, got 2 findings including doctor.dangling-doc-reference for INDEX.md). Plan i1gsan E-02 removed INDEX.md from agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST inside .aw/system/cutover/metastore-code.cutover.patch without updating the test fixture string in tests/test_agents_block_target_neutral.py (Contains allowlisted TODO.md and INDEX.md.). Update that fixture in .aw/system/cutover/metastore-code.cutover.patch (formatted under ruff 0.4.4) to assert on currently allowlisted filenames (for example TODO.md and DECISIONS.md) so the test passes on the switched tree.

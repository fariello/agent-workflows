- Id: j0ld00
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: medium
- Summary: Propagate MetadataSchemaError from agent_workflows/check_engine.py::check_release_gates instead of swallowing it
- Short-Description: Propagate MetadataSchemaError from agent_workflows/check_engine.py::check_release_gates instead of swallowing it
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw backlog): closed by aw agy run: IPD k40g6i executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261202-metastore-351-k40g6i-propagate-metadataschemaerror-from-check-release-gates-per-a.ipd.md); evidence .aw/records/plans/executed/20261202-metastore-351-k40g6i-propagate-metadataschemaerror-from-check-release-gates-per-a.ipd.md
- 2026-12-03 graduated (aw set): Graduated to metastore Order 351 (k40g6i)
- 2026-11-29 created (aw backlog): Propagate MetadataSchemaError from agent_workflows/check_engine.py::check_release_gates instead of swallowing it

Found during IPD m5z8h9 execution (run run-20261129T001843Z-282884) while verifying aw check release-gates --json against an unmigrated schema-1 repository in the metastore cutover code patch.

Observed: All four sub-checks called by agent_workflows/check_engine.py::check_release_gates (releases.check_blocks_release, releases.check_from_backlog, check_release_gate_consistency, and check_live_bug_gate) raise MetadataSchemaError on an unmigrated schema-1 repository, yet check_release_gates returns an empty list and aw check release-gates exits 0 with status conforms.

Cause: agent_workflows/check_engine.py::check_release_gates wraps each of its four sub-check calls in a bare except Exception: pass block, catching and discarding MetadataSchemaError instead of letting it propagate per spec 4sd62s AC-11.

Fix: Re-raise agent_workflows.migrations.chain.MetadataSchemaError before except Exception: pass in all four try blocks inside agent_workflows/check_engine.py::check_release_gates (in .aw/system/cutover/metastore-code.cutover.patch), and add an unmocked behavioral test verifying that aw check release-gates --json on an unmigrated schema-1 repository exits 2 with status cannot-run and next action aw migrate metadata.

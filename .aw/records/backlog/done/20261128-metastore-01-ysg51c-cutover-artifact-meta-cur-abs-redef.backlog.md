- Id: ysg51c
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Fix mypy no-redef error on cur_abs in agent_workflows/artifact_meta.py::append inside the metastore cutover code patch
- Short-Description: Fix mypy no-redef error on cur_abs in agent_workflows/artifact_meta.py::append inside the metastore cutover code patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-28 done (aw backlog): closed by aw agy run: IPD 0lt393 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md); evidence .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- 2026-11-28 graduated (aw set): Graduated to Order 325 child plan 0lt393 per maintainer Option 3 answer to x1mmdp OQ-02.
- 2026-11-28 created (aw backlog): Fix mypy no-redef error on cur_abs in agent_workflows/artifact_meta.py::append inside the metastore cutover code patch


Found during IPD `x1mmdp` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both `.aw/system/cutover/metastore-docs.cutover.patch` (base tree `135a42d3a9c62e399a9c409a69bce5e549ac22ac`) and `.aw/system/cutover/metastore-code.cutover.patch` applied.

Observed: `tests/test_typecheck_gate.py::TypecheckGateTests::test_typecheck_gate_clean_exit` fails with exit code 1: `agent_workflows/artifact_meta.py:6799: error: Name "cur_abs" already defined on line 6770 [no-redef]`.

Cause: Inside `agent_workflows/artifact_meta.py::append`, the `dry_run` branch assigns `cur_abs = source_path(...)`, and the non-dry-run branch re-annotates `cur_abs: Optional[Path] = None` in the same function scope.

Fix: Declare `cur_abs: Optional[Path] = None` once before the `if dry_run:` branch (or use a distinct variable name in the `dry_run` branch) inside `.aw/system/cutover/metastore-code.cutover.patch`, and verify `python3 -m pytest -o addopts="" -m '' tests/test_typecheck_gate.py` passes with exit code 0.

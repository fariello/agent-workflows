- Id: 876ozw
- Status: done
- Graduated-To: m5z8h9
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Fix cli._run_check JSON PosixPath crash and swallowed MetadataSchemaError in cutover patch
- Short-Description: Fix cli._run_check JSON PosixPath crash and swallowed MetadataSchemaError in cutover patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-29 done (aw backlog): closed by aw agy run: IPD m5z8h9 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md); evidence .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- 2026-11-28 graduated (aw set): Graduated to Order 330 (m5z8h9) by goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Fix cli._run_check JSON PosixPath crash and swallowed MetadataSchemaError in cutover patch

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (tests/test_check_severity_tally.py and minimal probe `cli.main(["check", "all", "--json", "--dir", str(repo)])` on an unmigrated schema-1 repo):
Raises `TypeError: Object of type PosixPath is not JSON serializable` in `agent_workflows/renderers.py::render`.

Cause: In `agent_workflows/cli.py::_run_check`, the broad `except Exception:` block around `check_engine.check_types` swallows `MetadataSchemaError` and falls back to `artifact_types.resolve_backend(norm, "check")`; when no backend exists (such as `norm == "all"`), it builds `CommandResult(..., data={"target": norm, "repo_root": repo_root})` with a raw `Path` object instead of `str(repo_root)`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, serialize `str(repo_root)` in `CommandResult.data` inside `agent_workflows/cli.py::_run_check` and handle `MetadataSchemaError` explicitly instead of misreporting it as `"check is not supported for all"`.

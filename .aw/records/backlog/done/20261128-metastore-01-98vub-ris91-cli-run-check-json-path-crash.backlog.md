---
id: 98vub-ris91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/98vub-ris91.jsonl; use `aw show 98vub-ris91`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD 99yem-pej42 unmarked triage in .aw/state/99yem-pej42/scratch (tests/test_check_severity_tally.py and minimal probe `cli.main(["check", "all", "--json", "--dir", str(repo)])` on an unmigrated schema-1 repo):
Raises `TypeError: Object of type PosixPath is not JSON serializable` in `agent_workflows/renderers.py::render`.

Cause: In `agent_workflows/cli.py::_run_check`, the broad `except Exception:` block around `check_engine.check_types` swallows `MetadataSchemaError` and falls back to `artifact_types.resolve_backend(norm, "check")`; when no backend exists (such as `norm == "all"`), it builds `CommandResult(..., data={"target": norm, "repo_root": repo_root})` with a raw `Path` object instead of `str(repo_root)`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, serialize `str(repo_root)` in `CommandResult.data` inside `agent_workflows/cli.py::_run_check` and handle `MetadataSchemaError` explicitly instead of misreporting it as `"check is not supported for all"`.

## Summary

Fix cli._run_check JSON PosixPath crash and swallowed MetadataSchemaError in cutover patch

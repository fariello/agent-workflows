---
id: 40yot-rac28
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/40yot-rac28.jsonl; use `aw show 40yot-rac28`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

`agent_workflows/selectors.py::_resolve_physical_path` checks whether `repo_root / rel` exists before checking `records_dir / rel[len(".aw/records/"):]`.

## Problem

When a repository is configured to store records externally (companion repository or `AW_HOME`), a stale local file under `<repo_root>/.aw/records/` at the same relative path shadows the active record in `records_dir`. Direct callers of `selectors.batched_artifact_timestamps` that pass logical `.aw/records/...` paths then read git or filesystem timestamps from the stale local file instead of the configured external records root. (`agent_workflows/attention.py` works around this by resolving physical paths via `resolve_logical_record_path` before calling `batched_artifact_timestamps`.)

## Expected outcome

For logical `.aw/records/...` inputs when `records_dir` is provided, `_resolve_physical_path` resolves inside `records_dir` with strict containment before falling back to `repo_root / rel`, verified by a behavioral test in `tests/test_companion_doctor_and_carriers.py` or `tests/test_selectors.py`.

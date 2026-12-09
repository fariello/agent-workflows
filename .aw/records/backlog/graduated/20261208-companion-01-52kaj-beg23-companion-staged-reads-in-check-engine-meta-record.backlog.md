---
id: 52kaj-beg23
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/52kaj-beg23.jsonl; use `aw show 52kaj-beg23`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Companion-staged metadata reads in `agent_workflows/check_engine.py::_meta_records_with_fields` and `agent_workflows/coverage_record.py::_resolve_log_state_and_history` overwrite `<lane>/.aw/state/index.db` on disk with `records_root = <lane>/.aw/records` because neither reader enters `artifact_meta.force_in_memory_cache()`.

## Symptom

Observed on 2026-12-09 while executing plan `35gor-cik42`. In a repository that stores records in a companion repository (`records_backend: companion`), an active companion-staged lane worktree holds canonical companion index rows in `<lane>/.aw/state/index.db` (with `meta.records_root = <companion>/records`).

Both `check_engine._meta_records_with_fields` (`_StagedFieldCtx`) and `coverage_record._resolve_log_state_and_history` (`_StagedCoverageRecordCtx`) build a temporary context that swaps `logical_roots["records"]` to `<lane>/.aw/records` while keeping `logical_roots["state"]` at `<lane>/.aw/state`, and then call `artifact_meta.read` or `artifact_meta.history` without `artifact_meta.force_in_memory_cache()`. When `<lane>/.aw/state/index.db` already exists, `artifact_meta.open_cache` detects the `records_root` mismatch and rewrites the on-disk cache to point at `<lane>/.aw/records`.

Measured in a temporary companion-repo lane with `aw index rebuild --dir <lane>` followed by a read-only SQLite check of `SELECT value FROM meta WHERE key = 'records_root'`:

- Initial `records_root`: `<companion>/records`
- After `coverage_record.read(text, plan_path=lane_copy, repo=lane)`: `<lane>/.aw/records`
- After `aw index rebuild --dir <lane>` and `check_engine._meta_records_with_fields(lane, "ipd")`: `<lane>/.aw/records`

## Acceptance criteria

1. Calling `coverage_record.read` or `coverage_record.is_current` on a staged lane plan path inside an active companion-staged lane leaves `<lane>/.aw/state/index.db` unmodified (`meta.records_root` remains `<companion>/records` and `artifacts` retains only canonical companion rows).
2. Calling `check_engine._meta_records_with_fields` on an active companion-staged lane leaves `<lane>/.aw/state/index.db` unmodified (`meta.records_root` remains `<companion>/records` and `artifacts` retains only canonical companion rows).
3. Behavioral regression tests verify both readers against `<lane>/.aw/state/index.db` via read-only `sqlite3` before any subsequent `artifact_meta` call.

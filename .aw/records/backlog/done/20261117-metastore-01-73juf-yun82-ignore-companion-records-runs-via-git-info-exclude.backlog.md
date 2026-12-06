---
id: 73juf-yun82
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/73juf-yun82.jsonl; use `aw show 73juf-yun82`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude, apply=True checks only <repo>/.aw/records/runs for the integration lock directory. On a companion_backend repository whose companion repository lacks a .gitignore entry for records/runs/, acquiring the integration lock leaves an untracked records/runs/ directory in the companion repository after aw migrate metadata --apply. Resolve the git root of lock_path with project_context.record_git_root and exclude its relative path via info/exclude when unignored.

## Summary

Ignore companion records/runs/ via git info/exclude in m0001_metadata_v2._ensure_state_gitignored_via_exclude

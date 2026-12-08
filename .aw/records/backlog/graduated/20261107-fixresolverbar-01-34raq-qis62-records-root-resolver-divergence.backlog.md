---
id: 34raq-qis62
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/34raq-qis62.jsonl; use `aw show 34raq-qis62`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

For a bare repo, resolve_project_context puts the records root under the AW_HOME companion dir while record verbs read project_records_dir, so artifact_meta callers using the full resolver can read a different tree than aw find

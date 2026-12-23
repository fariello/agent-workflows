---
id: 65vaw-nej28
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/65vaw-nej28.jsonl; use `aw show 65vaw-nej28`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During make test-all, tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms fails because warm live-repo queries open indexed Markdown file .aw/records/plans/pending/20261207-askmerequired-00-69nih-xed58-coordinate-mandatory-askme-across-instructions-workflows-and.ipd.md instead of serving solely from SQLite index/body_metrics.

---
id: 29xiq-yak85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/29xiq-yak85.jsonl; use `aw show 29xiq-yak85`; agents read .aw/AGENT_QUICKSTART.md -->
Surfaced 2026-10-11 while authoring plan 36had-bow81 (backlog 60kig-sez74). runners_monitor.run_table_dashboard installs its own stop_cleanly for SIGINT and SIGTERM raising SystemExit(0) and catches (KeyboardInterrupt, SystemExit) returning 0, the same shape pwatch had. 36had-bow81 changes only pwatch; aw runners --tree delegates to pwatch.main and inherits that change, but the default table dashboard does not. Not filed as a bug: no supervisor of the dashboard is known; decide for consistency with 36had-bow81's ruling.

## Summary

Decide whether the aw runners table dashboard should return 143 on SIGTERM like aw pwatch (runners_monitor.run_table_dashboard stop_cleanly raises SystemExit(0) for both signals)

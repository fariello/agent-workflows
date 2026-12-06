---
id: 98bor-qod93
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/98bor-qod93.jsonl; use `aw show 98bor-qod93`; agents read .aw/AGENT_QUICKSTART.md -->
88tuc-bid27 OQ-02: evaluate_blocking_close filters by same gate while runner_shared.evaluate_backlog_close filters by kind (IPD), so an ungated sibling carrier is dropped by evaluate_blocking_close. Deferred in 88tuc-bid27 OQ-02 and 61qis-tig23 deferred row 3.

## Summary

Widen evaluate_blocking_close carrier filter so ungated sibling carriers block close

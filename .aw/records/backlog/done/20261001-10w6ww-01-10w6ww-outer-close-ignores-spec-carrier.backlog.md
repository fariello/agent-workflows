---
id: 10w6ww
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/10w6ww.jsonl; use `aw show 10w6ww`; agents read .aw/AGENT_QUICKSTART.md -->
F-09: runner_shared.evaluate_backlog_close ignores spec carriers entirely when any IPD carrier exists, because 'if ipds:' returns before 'others' is examined. An item with an executed IPD carrier plus an approved spec carrier returns close=True from the outer predicate; the outer evidence citation fires SATISFIED in the inner gate and masks the unexecuted spec carrier.

## Summary

Outer backlog close predicate ignores spec carriers when IPD carrier exists

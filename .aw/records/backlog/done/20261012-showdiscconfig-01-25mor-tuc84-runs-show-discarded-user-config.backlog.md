---
id: 25mor-tuc84
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/25mor-tuc84.jsonl; use `aw show 25mor-tuc84`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw runs does not show discarded agent user-config changes recorded by a run

## Context

Plan `33doc-muj44` (backlog `53kif-yot10`) discards an agent turn's user-config writes and records each as an `agent-user-config-discarded` event in the run's `events.jsonl`, printing them at turn end and in the end-of-run report. `aw runs` (the cross-run view) does not show them, so an operator reviewing an old run later cannot see that an agent tried to change their config.

## Ask

Surface the count and keys of discarded user-config changes per run in `aw runs` (human and `--json`), reading the same durable events.

## Provenance
- From-Plan: 33doc-muj44
- Related: 53kif-yot10

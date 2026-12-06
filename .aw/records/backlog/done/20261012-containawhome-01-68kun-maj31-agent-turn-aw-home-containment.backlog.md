---
id: 68kun-maj31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/68kun-maj31.jsonl; use `aw show 68kun-maj31`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

Agent turns can still write the operator's AW_HOME (registry, caches): decide what to contain now that user config is contained

## Context

Plan `33doc-muj44` (backlog `53kif-yot10`) contains an agent turn's writes to the operator's user CONFIG directory via `AW_CONFIG_DIR`. It deliberately does NOT redirect `AW_HOME` (the home records backend, project registry and run-analytics caches under `~/.aw/projects/`), because redirecting it would break a `records_backend: home` project, whose records live there and which the agent must be able to write. An agent turn can therefore still mutate `AW_HOME` state outside its lane.

## Ask

Decide which `AW_HOME` writes an agent turn legitimately needs (records for the home backend) versus incidental ones (registry, caches), and contain the incidental ones, or record a ruling that `AW_HOME` stays shared. Measure first: list what a normal execute turn writes under `AW_HOME`.

## Provenance
- From-Plan: 33doc-muj44
- Related: 53kif-yot10

---
id: i597pz
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/i597pz.jsonl; use `aw show i597pz`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

record_refusal writes reason/remedy verbatim into the run summary Diagnostics block without path redaction, unlike its sibling readers integration_refusal_detail and review_integration_refusal_detail which both call _redact_absolute_paths

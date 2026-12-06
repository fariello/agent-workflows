---
id: 82pep-xaz60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/82pep-xaz60.jsonl; use `aw show 82pep-xaz60`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

record_refusal writes reason/remedy verbatim into the run summary Diagnostics block without path redaction, unlike its sibling readers integration_refusal_detail and review_integration_refusal_detail which both call _redact_absolute_paths

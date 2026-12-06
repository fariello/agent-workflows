---
id: 96yat-cer72
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/96yat-cer72.jsonl; use `aw show 96yat-cer72`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

JsonRenderer emits an unsanitized machine-local home path because the --json surface never runs the aw.agent/v1 sanitizer the --agent surface enforces

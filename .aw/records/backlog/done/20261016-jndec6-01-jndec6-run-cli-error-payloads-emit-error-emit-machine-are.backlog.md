---
id: jndec6
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/jndec6.jsonl; use `aw show jndec6`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

run_cli error payloads (_emit_error/_emit_machine) are bare ok/error/exit_code dicts, not aw.agent/v1 records, so --agent errors from aw run/aw runs fail validate_agent_record and ignore --fields

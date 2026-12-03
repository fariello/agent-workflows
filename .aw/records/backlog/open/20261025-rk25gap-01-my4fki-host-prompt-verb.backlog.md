---
id: my4fki
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/my4fki.jsonl; use `aw show my4fki`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 25kzda Section 1.3 and 2.1 specify `aw <host> prompt (--text <text> | --file <path>)`: a one-shot host interaction that reports transport success only, never `verified`, performs no lifecycle transition, and does not use the run-and-verify success exit code. Not built: `aw oc prompt` is an invalid choice at HEAD 5db4791c1 (audit 2026-10-25).

## Summary

Build aw <host> prompt (--text/--file) one-shot verb from spec 25kzda 1.3

---
id: 26wog-yab82
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/26wog-yab82.jsonl; use `aw show 26wog-yab82`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 76hik-sih74 Section 1.3 and 2.1 specify `aw <host> prompt (--text <text> | --file <path>)`: a one-shot host interaction that reports transport success only, never `verified`, performs no lifecycle transition, and does not use the run-and-verify success exit code. Not built: `aw oc prompt` is an invalid choice at HEAD 5db4791c1 (audit 2026-10-25).

## Summary

Build aw <host> prompt (--text/--file) one-shot verb from spec 76hik-sih74 1.3

---
id: 46cuh-fok63
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/46cuh-fok63.jsonl; use `aw show 46cuh-fok63`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw check reports every info-severity finding as an error in its Evidence tally: err_cnt counts by rule-name prefix (not d.rule.startswith('warn')) instead of by severity, so a clean per-type run renders 'errors 1' while correctly exiting 0

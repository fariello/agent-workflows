---
id: zosk0a
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/zosk0a.jsonl; use `aw show zosk0a`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw check reports every info-severity finding as an error in its Evidence tally: err_cnt counts by rule-name prefix (not d.rule.startswith('warn')) instead of by severity, so a clean per-type run renders 'errors 1' while correctly exiting 0

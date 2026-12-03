---
id: fcodik
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/fcodik.jsonl; use `aw show fcodik`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

write_report raises TypeError on a malformed queue entry, and it is the FIRST exit-path statement so it loses the closing report outright

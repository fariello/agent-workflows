---
id: 61puv-nib81
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/61puv-nib81.jsonl; use `aw show 61puv-nib81`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

write_report raises TypeError on a malformed queue entry, and it is the FIRST exit-path statement so it loses the closing report outright

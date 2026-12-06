---
id: 24bun-jaj68
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/24bun-jaj68.jsonl; use `aw show 24bun-jaj68`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

The two 'aw backlog set' spellings stamp history dates from different clocks (backlog.py uses local date.today(), status_set.py uses UTC), so in any timezone behind UTC one transition records two dates and test_release_exempt_setter_roundtrip_and_parity fails for part of every day

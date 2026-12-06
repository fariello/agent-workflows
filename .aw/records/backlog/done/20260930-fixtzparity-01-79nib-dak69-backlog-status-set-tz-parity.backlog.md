---
id: 79nib-dak69
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/79nib-dak69.jsonl; use `aw show 79nib-dak69`; agents read .aw/AGENT_QUICKSTART.md -->
backlog.run_set formats history dates using local date (datetime.date.today()) while status_set uses UTC (datetime.datetime.now(timezone.utc)). Across timezone boundaries (e.g. UTC midnight), this produces divergent dates and breaks test_release_exempt_setter_roundtrip_and_parity.

## Summary

Fix timezone discrepancy between backlog.run_set and status_set dates in workflow history

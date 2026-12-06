---
id: 44sib-qeg92
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/44sib-qeg92.jsonl; use `aw show 44sib-qeg92`; agents read .aw/AGENT_QUICKSTART.md -->
Discovered during IPD 76tix-qaq65 plan review (F-10). In doctor.py (around lines 2014-2022), Diagnostic construction hardcodes severity='error' for every drift in report.all_drift, rather than preserving the drift's real severity or enriching via check_engine.enrich_drift(d).severity. Sibling to the defect fixed by 78tem-cud62 in attention.py.

## Summary

Doctor machine diagnostic construction hardcodes severity error for every drift

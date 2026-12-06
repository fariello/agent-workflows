---
id: 45poh-nuk16
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/45poh-nuk16.jsonl; use `aw show 45poh-nuk16`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

conftest.py core-tier wall-time budget (30s, enforced when cpu_count>=12) fails the suite with zero test failures under host load (load avg ~26-31 measured 54-72s; base commit 130s), so runner post-merge revalidation reports RED with no test ids and refuses green lanes

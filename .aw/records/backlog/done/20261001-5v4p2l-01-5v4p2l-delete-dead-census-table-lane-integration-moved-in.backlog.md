---
id: 5v4p2l
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/5v4p2l.jsonl; use `aw show 5v4p2l`; agents read .aw/AGENT_QUICKSTART.md -->
The census table LANE_INTEGRATION_MOVED in tests/test_runner_shared.py is unread and dead code. Plan b02ohu deleted the other dead census tables (E-06), and plan ery0ia left LANE_INTEGRATION_MOVED out of scope because it is a lane-integration extraction census unconnected to docstring exemptions (F-05). Delete the dead table and its associated comment block.

## Summary

Delete dead census table LANE_INTEGRATION_MOVED in tests/test_runner_shared.py

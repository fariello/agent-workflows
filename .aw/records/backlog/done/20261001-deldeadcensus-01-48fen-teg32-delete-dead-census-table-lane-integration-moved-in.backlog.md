---
id: 48fen-teg32
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/48fen-teg32.jsonl; use `aw show 48fen-teg32`; agents read .aw/AGENT_QUICKSTART.md -->
The census table LANE_INTEGRATION_MOVED in tests/test_runner_shared.py is unread and dead code. Plan 48kez-wah69 deleted the other dead census tables (E-06), and plan 86puz-zun72 left LANE_INTEGRATION_MOVED out of scope because it is a lane-integration extraction census unconnected to docstring exemptions (F-05). Delete the dead table and its associated comment block.

## Summary

Delete dead census table LANE_INTEGRATION_MOVED in tests/test_runner_shared.py

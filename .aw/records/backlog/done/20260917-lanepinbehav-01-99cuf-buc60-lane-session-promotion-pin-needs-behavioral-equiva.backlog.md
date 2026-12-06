---
id: 99cuf-buc60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/99cuf-buc60.jsonl; use `aw show 99cuf-buc60`; agents read .aw/AGENT_QUICKSTART.md -->
Plan 27non-yej59 E-03 produced a behavioral equivalent for seven of the eight execute_item ordering pins, all implemented and passing in tests/test_rununify_execute_item_gates.py. The eighth, tests/test_lane_session_isolation.py:125, asserts a STRUCTURAL property (the state['set_sessions'][...] promotion sits under a work_dir guard) and cannot be replaced by a call-graph assertion. The honest behavioral equivalent is a driver-level test that runs two lanes and asserts the second does not inherit the first's session, which needs a real git repo and the driver role and therefore belongs with the host CLI suites rather than with the fast characterization net. Until it exists, a split of execute_item would have to re-base that pin on source text again, which is the weakest of the available options. Not blocking: the existing pin passes today and is untouched.

## Summary

The lane session-promotion ordering pin has no behavioral equivalent yet

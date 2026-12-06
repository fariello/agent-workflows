---
id: 96rag-qus31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/96rag-qus31.jsonl; use `aw show 96rag-qus31`; agents read .aw/AGENT_QUICKSTART.md -->
Scope: restore behavioral coverage for agent_workflows/lane_containment.py's TurnBoundWatch, bound_expiry_reaper, bound_expiry_record and driver_bound_for_host, sufficient to demonstrate spec 50wuq-buw14 criteria A10, A10b, A10c and A10d.

Do NOT simply resurrect the deleted file wholesale: commit 19313eed's sibling 80db6750 deleted 366 tests that 'pinned code structure instead of behaviour' (reading source with ast, __file__, or substring search), so any restored test must exercise the code. Per maintainer ruling (2026-09-28), no tests that try to pin code or AST may exist: we test outcomes and functionality only. Coverage must be demonstrated purely through behavioral execution outcomes, not structural or AST pins.

## Summary

The bound-expiry and turn-bound surface has zero test coverage: spec 50wuq-buw14 A10's permission-deadline demonstration was lost when 19313eed deleted tests/test_turn_bounds.py

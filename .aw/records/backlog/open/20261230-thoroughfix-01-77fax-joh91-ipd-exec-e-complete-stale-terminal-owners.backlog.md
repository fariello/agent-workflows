---
id: 77fax-joh91
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/77fax-joh91.jsonl; use `aw show 77fax-joh91`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during Set testeff7 Order 07 (57vex-wix23) make test-all verification: tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry::test_every_unbound_by_dependency_row_names_live_non_terminal_owner fails at line 283 because IPD-EXEC-E-COMPLETE still lists owner IDs ['20pic-dex34', '34yef-mak44'], which have reached terminal states (20pic-dex34 is done; 34yef-mak44 is implemented) and no longer resolve to a live non-terminal backlog item or spec.

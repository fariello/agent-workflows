---
id: 38rav-kiy17
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/38rav-kiy17.jsonl; use `aw show 38rav-kiy17`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Pre-existing non-core test failures observed identically on unmodified main (starting_head 9a89a54bc) and during 22mik-mep48 make test-all: tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_proposal_continuation_agy and test_proposal_continuation_oc exit 1 instead of 3 (Run exit code must be 3, got 1). Both drivers report item 01 (prp1agy/prp1oc, whose 7-char fixture id causes dependency edge executed:prp1agy to fail as an unparseable dependency token on item 02 prp2agy) as executed despite fake_turn writing a failed-safely outcome carrying a tool-defect proposal.

## Summary

Fix pre-existing test_proposal_continuation_agy and test_proposal_continuation_oc failures in tests/test_fixfirst_end_to_end.py

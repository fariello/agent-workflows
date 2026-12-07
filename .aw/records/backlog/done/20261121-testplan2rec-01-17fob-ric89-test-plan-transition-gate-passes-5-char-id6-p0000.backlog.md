---
id: 17fob-ric89
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/17fob-ric89.jsonl; use `aw show 17fob-ric89`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during aw suite --thorough (54hiv-was43 validation on HEAD 2854f236e): tests/test_plan_transition_gate.py::TestPlanTransitionGate::test_case_a_illegal_nonterminal_backwards_edges_refuse_and_preserve_file calls self.create_plan with 5-char id6 p0000, raising ValueError from RecordBuilder/validate_id6 after tests/test_status_set.py::create_plan moved onto RecordBuilder in commit 96a280911.

## Summary

test_plan_transition_gate passes 5-char id6 p0000 to RecordBuilder-backed create_plan

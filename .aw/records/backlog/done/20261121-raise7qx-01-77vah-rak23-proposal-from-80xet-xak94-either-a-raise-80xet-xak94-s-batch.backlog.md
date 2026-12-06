---
id: 77vah-rak23
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/77vah-rak23.jsonl; use `aw show 77vah-rak23`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 80xet-xak94: Either (a) raise 80xet-xak94's Batch rule step 4 hand-refusal cap

## Agent Proposal from 80xet-xak94

- Run-Id: run-20261122T004102Z-1599448
- Proposing-Item: 80xet-xak94
- Lane-Branch: aw/lane/80xet-xak94
- Blocked-By: 80xet-xak94 Batch rule step 4 stops hand conversion when an item hand count exceeds 25; E-04 (G4c-80xet-xak94-04) has 43 hand refusals (42 static in 71jup-kup65 F-30 [0 in tests/test_orchestrator_shape_composed.py + 12 in tests/test_orchestrator_shape_gate.py + 21 in tests/test_orchestrator_status_gate.py + 9 in tests/test_partition.py] plus 1 apply-time not-equivalent at tests/test_orchestrator_shape_gate.py L70-153).
- Size: material

### Why
80xet-xak94 was approved on 2026-11-16 before 71jup-kup65 measured F-30 and was not included in commit 6edbb2c83's 12-chunk cap update (25 -> 100); overriding the 25 stop gate or re-splitting E-04 exceeds this turn's authorized execution scope and requires plan-level approval.

### Proposed Change
Either (a) raise 80xet-xak94's Batch rule step 4 hand-refusal cap from 25 to 100 matching maintainer decision commit 6edbb2c83 (raw site count over-counts list elements in _make_orchestrator and .replace() pairs in _make_child/test_prepare_only_succeeds_on_conforming_queue) and salvage completed E-07 (3527c71fc) and E-04 Step-3 rewrites (9c1337935) onto main so the remaining 43 E-04 hand conversions and E-06 finish in one turn, or (b) split E-04's remaining 43 hand refusals into two <=25-site items (E-04a: tests/test_orchestrator_shape_gate.py [13] + tests/test_partition.py [9] = 22 hand, noting tests/test_orchestrator_shape_composed.py is already at 0 F-01 matches from Step 3; E-04b: tests/test_orchestrator_status_gate.py = 21 hand) while retaining committed work on aw/lane/80xet-xak94.

### Affected Paths
- .aw/records/plans/pending/20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md
- tests/test_orchestrator_shape_composed.py
- tests/test_orchestrator_shape_gate.py
- tests/test_orchestrator_status_gate.py
- tests/test_partition.py

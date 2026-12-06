---
id: 62qoq-hij60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62qoq-hij60.jsonl; use `aw show 62qoq-hij60`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 29hen-cew77: Split 29hen-cew77 E-01 (35 remaining hand) and E-02 (30 remaining

## Agent Proposal from 29hen-cew77

- Run-Id: run-20261121T014040Z-2638602
- Proposing-Item: 29hen-cew77
- Lane-Branch: aw/lane/29hen-cew77
- Blocked-By: 29hen-cew77 Batch rule step 4 stops hand conversion when an item hand count exceeds 25; E-01 (G4c-29hen-cew77-1) has 35 hand refusals (33 static in 71jup-kup65 F-30 plus 2 apply-time not-equivalent in tests/test_gradcover_end_to_end.py) and E-02 (G4c-29hen-cew77-2) has 30 hand refusals (28 static in 71jup-kup65 F-30 plus 2 apply-time not-equivalent, with tests/test_orchestrator_child_retired.py at 27 alone).
- Size: material

### Why
29hen-cew77 was approved on 2026-11-16 before 71jup-kup65 executed on 2026-11-21 to measure F-30. Re-splitting E-01 and E-02 into <=25-site items (including splitting single module tests/test_orchestrator_child_retired.py at 27 hand refusals across two passes) exceeds this turn authorized execution scope and requires plan-structure approval.

### Proposed Change
Split 29hen-cew77 E-01 (35 remaining hand) and E-02 (30 remaining hand) into four <=25-site items while retaining Step-3 proved codemod rewrites (aba2f0a4b, 4ab679b5a) and recorded plan evidence (e52fa8f10) already committed on aw/lane/29hen-cew77: (1) E-01a (20 hand): tests/test_coverage_not_written.py (20 unsupported-shape in _create_orchestrator_and_child; 1 rewrite already landed); (2) E-01b (15 hand): tests/test_coverage_record.py (1 unsupported-shape indirect setter-byte ordering check at text.find), tests/test_gradcover_end_to_end.py (8 unsupported-shape plus 2 not-equivalent in _orchestrator_template and _child_template, 8 legacy-kept, plus E-09 helper census for _write_backlog_item), and tests/test_implementing_spec_replan.py (4 dynamic-construction in _write_spec and _write_plan, 2 legacy-kept, plus E-09 helper census); (3) E-02a (15 hand): tests/test_orchestrator_child_retired.py pass 1 (_make_orchestrator: 12 unsupported-shape), tests/test_orchestrator_kind_derivation.py (1 not-equivalent in _run_legacy_manifest_queue_build; 2 rewrites already landed), and tests/test_orchestrator_not_approved_reason.py (2 dynamic-construction in _make_repo; 1 rewrite already landed); (4) E-02b (15 hand): tests/test_orchestrator_child_retired.py pass 2 (_make_child: 14 unsupported-shape plus 1 not-equivalent in test_skip_conditions_no_set_dirty_whole_set standalone no-Set plan).

### Affected Paths
- .aw/records/plans/pending/20261109-metastore-190-29hen-cew77-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-9.ipd.md
- tests/test_coverage_not_written.py
- tests/test_coverage_record.py
- tests/test_gradcover_end_to_end.py
- tests/test_implementing_spec_replan.py
- tests/test_orchestrator_child_retired.py
- tests/test_orchestrator_kind_derivation.py
- tests/test_orchestrator_not_approved_reason.py

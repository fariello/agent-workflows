---
id: 19ruj-pat45
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19ruj-pat45.jsonl; use `aw show 19ruj-pat45`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 12tow-bit68: Split 12tow-bit68 E-03's rema

## Agent Proposal from 12tow-bit68

- Run-Id: run-20261121T014040Z-2638602
- Proposing-Item: 12tow-bit68
- Lane-Branch: aw/lane/12tow-bit68
- Blocked-By: 12tow-bit68 Batch rule step 4 stops hand conversion when an item hand count exceeds 25; E-03 (G1b-12tow-bit68-3) has 38 hand refusals (38 static in 71jup-kup65 F-30 plus 0 apply-time not-equivalent, with tests/test_releases_line_writers.py at 28 alone).
- Size: material

### Why
12tow-bit68 was approved on 2026-11-16 before 71jup-kup65 executed on 2026-11-21 to measure F-30. Re-splitting E-03 (including a single module at 28 hand refusals) into smaller items or child plans exceeds this turn's authorized execution scope and requires plan-structure approval.

### Proposed Change
Split 12tow-bit68 E-03's remaining 38 hand conversions while retaining the completed E-01 (bed067fb6), E-02 (5b4f30049), and E-03 Step 3 proved codemod rewrites (428d23787) already committed on aw/lane/12tow-bit68: (1) E-03a (10 hand): tests/test_releases.py (5 hand) and tests/test_releases_sibling_line_writers_bounding.py (5 hand); (2) E-03b: tests/test_releases_line_writers.py (28 hand alone) split into two sequential passes of 14 hand each (TestSetBlocksReleaseLine 14 sites, then TestSetFromBacklogLine 14 sites), or reclassify its 12 expected-string local variables as setter-byte assertion and grant a single-module exception for the remaining 16 direct legacy line-writer inputs.

### Affected Paths
- .aw/records/plans/pending/20261109-metastore-177-12tow-bit68-move-backlog-release-gate-and-check-test-data-chunk-3-of-7-o.ipd.md
- tests/test_releases_line_writers.py
- tests/test_releases.py
- tests/test_releases_sibling_line_writers_bounding.py

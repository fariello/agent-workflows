- Id: 6lz1yw
- Status: done
- Set: 6lz1yw
- Work-Kind: feature
- Priority: high
- Summary: Proposal from 5qyba0: Graduate and execute the 4 newly filed high-priority backlog
- Short-Description: Proposal from 5qyba0: Graduate and execute the 4 newly filed high-priority backlog

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw set): All 4 concrete blocker items (4t4kjv, wi0btu, g2x1a4, lern3a) carry Blocks-Release: next and graduated into metastore Orders 349, 352, 353, 354
- 2026-12-03 created (aw backlog): Proposal from 5qyba0: Graduate and execute the 4 newly filed high-priority backlog

## Agent Proposal from 5qyba0

- Run-Id: run-20261202T185923Z-2748870
- Proposing-Item: 5qyba0
- Lane-Branch: aw/lane/5qyba0
- Blocked-By: Post-migration tests on migrated clone tmp/cxxmyv-rehearsal failed: bare core gate 2 failed (tests/test_m0001_renames.py x2) and make test-all 10 failed (tests/test_m0001_renames.py x2, tests/test_installed_text_current.py x1, tests/test_ipd_lint.py x1, tests/test_orchestrator_shape_composed.py x1, tests/test_fixfirst_end_to_end.py x1, tests/test_history_order.py x1, tests/test_review_record_classifier.py x1, tests/test_m0001_any_repo.py x1, tests/test_check_engine_test_citation.py x1).
- Size: material

### Why
5qyba0 Scope-Paths is strictly this rehearsal plan file; fixing m0001_renames.py exemptions, updating 6 test modules inside .aw/system/cutover/metastore-code.cutover.patch, and resolving 5 dangling citations in 4 approved specs are out of scope for 5qyba0.

### Proposed Change
Graduate and execute the 4 newly filed high-priority backlog items (4t4kjv, wi0btu, g2x1a4, lern3a) as metastore prerequisite children ahead of 5qyba0 (Orders 349-352), add them to 5qyba0 and 63ib9r, and re-run 5qyba0 to achieve 0 failed on both post-migration tiers.

### Affected Paths
- agent_workflows/migrations/m0001_renames.py
- agent_workflows/check_engine.py
- .aw/system/cutover/metastore-code.cutover.patch
- .aw/records/specs/approved/20260904-6m4kow-01-6m4kow-cross-type-review.spec.md
- .aw/records/specs/approved/20260912-w15vzb-01-w15vzb-per-action-model-selection.spec.md
- .aw/records/specs/approved/20260919-r07vma-01-r07vma-orchestrator-conformance-parser-and-repair-loop.spec.md
- .aw/records/specs/approved/20260920-llbr2b-01-llbr2b-lifecycle-automation-policy.spec.md

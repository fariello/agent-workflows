---
id: 49yek-sab74
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/49yek-sab74.jsonl; use `aw show 49yek-sab74`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 66zar-wuj71: Graduate and execute the 4 newly filed high-priority backlog

## Agent Proposal from 66zar-wuj71

- Run-Id: run-20261202T185923Z-2748870
- Proposing-Item: 66zar-wuj71
- Lane-Branch: aw/lane/66zar-wuj71
- Blocked-By: Post-migration tests on migrated clone tmp/45mih-hop53-rehearsal failed: bare core gate 2 failed (tests/test_m0001_renames.py x2) and make test-all 10 failed (tests/test_m0001_renames.py x2, tests/test_installed_text_current.py x1, tests/test_ipd_lint.py x1, tests/test_orchestrator_shape_composed.py x1, tests/test_fixfirst_end_to_end.py x1, tests/test_history_order.py x1, tests/test_review_record_classifier.py x1, tests/test_m0001_any_repo.py x1, tests/test_check_engine_test_citation.py x1).
- Size: material

### Why
66zar-wuj71 Scope-Paths is strictly this rehearsal plan file; fixing m0001_renames.py exemptions, updating 6 test modules inside .aw/system/cutover/metastore-code.cutover.patch, and resolving 5 dangling citations in 4 approved specs are out of scope for 66zar-wuj71.

### Proposed Change
Graduate and execute the 4 newly filed high-priority backlog items (85bab-hij21, 44guz-joq97, 18tib-gac13, 69bux-cem96) as metastore prerequisite children ahead of 66zar-wuj71 (Orders 349-352), add them to 66zar-wuj71 and 49hok-bak49, and re-run 66zar-wuj71 to achieve 0 failed on both post-migration tiers.

### Affected Paths
- agent_workflows/migrations/m0001_renames.py
- agent_workflows/check_engine.py
- .aw/system/cutover/metastore-code.cutover.patch
- .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
- .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md
- .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md
- .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md

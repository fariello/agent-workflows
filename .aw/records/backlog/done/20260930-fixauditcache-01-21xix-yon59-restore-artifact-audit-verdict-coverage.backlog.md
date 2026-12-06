---
id: 21xix-yon59
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/21xix-yon59.jsonl; use `aw show 21xix-yon59`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-30 at review of IPD 77bay-doq40 (F-05), with the deletion re-verified independently by the reviewer in this lane.

WHAT WAS DELETED. Commit `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests") removed the whole `VerdictParityTests` class from `tests/test_artifact_audit.py`, including `test_four_verdict_shapes`, the liveness-carry test, the disposition-mapping test and the multi-word-status test. Verified: `git show 19313eed^:tests/test_artifact_audit.py` contains `class VerdictParityTests` and `test_four_verdict_shapes`; the file at HEAD contains neither.

WHY IT MATTERS. `test_four_verdict_shapes` was the only surviving test that wrote two artifacts into one repo root and audited both, which is the shape that exercises the index cache's staleness path. 77bay-doq40 instrumented a full bare run and recorded `{"total_calls": 224, "total_hits": 187, "STALE_HITS": 0}`, so the suite currently cannot go red from that defect class at all.

WHAT THIS ITEM IS AND IS NOT. 77bay-doq40 adds `tests/test_artifact_audit_index_cache.py` covering the CACHE INVALIDATION routes, which is the coverage its own fix needs. This item is the separate, larger question of the deleted VERDICT coverage: four tests about what an audit CONCLUDES, not about whether a lookup finds a file.

THE TRIAGE THIS NEEDS, which is why it is not a mechanical restore: each deleted test must be classified before restoring, because GUIDING_PRINCIPLES P16 and AGENTS.md forbid code-pinning tests, and some deleted tests in that trim were removed precisely because they pinned structure rather than behavior. Restore only those asserting observable outcomes; re-author the rest as outcome tests or record why they should stay deleted.

## Summary

The suite trim deleted four artifact_audit verdict tests and no surviving test reaches the index cache stale path

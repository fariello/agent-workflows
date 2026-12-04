---
id: 3j5zdy
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/3j5zdy.jsonl; use `aw show 3j5zdy`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during feol8w thorough test validation (aw suite --thorough) on unmodified HEAD b8a228a61: tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration clones HEAD and runs aw check meta --agent, which exits 1 with three meta.review-rounds-drift errors on .aw/records/reviews/20261127-artifact-ids-00-021qqd-coordinate-human-scannable-artifact-ids-and-mnemonic-set-ids.review.md (rounds [1, 2, 3] vs logged [2, 3]), 20261127-artifact-ids-02-cjq541-add-dual-format-artifact-id-support-to-checks-lint-runners-a.review.md (rounds [1, 2] vs logged [2]), and 20261127-artifact-ids-03-k6s16e-add-mncuvcu-cuvcumn-id-allocator-issuance-gate-and-mnemonic.review.md (rounds [1, 2] vs logged [2]). Reconcile those three metadata logs or review files so aw check meta --agent exits 0 and test_ac42_this_repository_clone_migration passes.

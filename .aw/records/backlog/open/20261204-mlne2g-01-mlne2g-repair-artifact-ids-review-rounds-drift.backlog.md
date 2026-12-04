---
id: mlne2g
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/mlne2g.jsonl; use `aw show mlne2g`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Running `aw check meta --agent` and `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` on commit fc8851660 fails with three `meta.review-rounds-drift` errors in the artifact-ids review records:

- `.aw/records/reviews/20261127-artifact-ids-00-021qqd-coordinate-human-scannable-artifact-ids-and-mnemonic-set-ids.review.md`: review rounds [1, 2, 3] disagree with logged review events [2, 3] for `021qqd`.
- `.aw/records/reviews/20261127-artifact-ids-02-cjq541-add-dual-format-artifact-id-support-to-checks-lint-runners-a.review.md`: review rounds [1, 2] disagree with logged review events [2] for `cjq541`.
- `.aw/records/reviews/20261127-artifact-ids-03-k6s16e-add-mncuvcu-cuvcumn-id-allocator-issuance-gate-and-mnemonic.review.md`: review rounds [1, 2] disagree with logged review events [2] for `k6s16e`.

## Acceptance criteria

- Determine why round 1 is missing from the metadata event logs for `021qqd`, `cjq541`, and `k6s16e`, and repair the logs (and any producer bug that dropped round 1).
- `aw check meta --agent` exits 0 with zero `meta.review-rounds-drift` findings.
- `python3 -m pytest -o addopts="" tests/test_m0001_any_repo.py -k test_ac42_this_repository_clone_migration` passes.

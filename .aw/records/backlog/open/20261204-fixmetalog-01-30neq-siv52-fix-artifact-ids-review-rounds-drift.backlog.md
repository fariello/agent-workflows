---
id: 30neq-siv52
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/30neq-siv52.jsonl; use `aw show 30neq-siv52`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during 95bof-wov89 thorough test validation (aw suite --thorough) on unmodified HEAD b8a228a61: tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration clones HEAD and runs aw check meta --agent, which exits 1 with three meta.review-rounds-drift errors on .aw/records/reviews/20261127-artifact-ids-00-12cub-gaj65-coordinate-human-scannable-artifact-ids-and-mnemonic-set-ids.review.md (rounds [1, 2, 3] vs logged [2, 3]), 20261127-artifact-ids-02-25gob-ceh80-add-dual-format-artifact-id-support-to-checks-lint-runners-a.review.md (rounds [1, 2] vs logged [2]), and 20261127-artifact-ids-03-57wuc-fon53-add-mncuvcu-cuvcumn-id-allocator-issuance-gate-and-mnemonic.review.md (rounds [1, 2] vs logged [2]). Reconcile those three metadata logs or review files so aw check meta --agent exits 0 and test_ac42_this_repository_clone_migration passes.

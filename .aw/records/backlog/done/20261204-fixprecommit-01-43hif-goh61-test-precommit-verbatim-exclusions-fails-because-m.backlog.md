---
id: 43hif-goh61
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/43hif-goh61.jsonl; use `aw show 43hif-goh61`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed on unmodified base commit 071f498ea during 89sek-bur83 thorough-suite validation (make test-all): tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees fails with AssertionError because the exclude regex in .pre-commit-config.yaml (^(\.agents/docs/research/|\.aw/records/research/|\.aw/system/)) does not exclude the verbatim-preserved tree probe records/research/x.py. Update .pre-commit-config.yaml (or align the verbatim-preserved segment list and parity test) so the test passes.

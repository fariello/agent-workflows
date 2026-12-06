---
id: 85bab-hij21
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/85bab-hij21.jsonl; use `aw show 85bab-hij21`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During the 66zar-wuj71 full-clone metadata cutover rehearsal (run-20261202T185923Z-2748870), migration m0001 step-3 citation rewriting (agent_workflows/migrations/m0001_renames.py::plan_citation_rewrites) rewrote literal legacy-timestamp test fixtures in two test modules: (1) tests/test_m0001_renames.py (_DEFAULT_GITIGNORE, test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts, and test_apply_step3_protected_bytes_moves_idempotency_and_resume, mutating 20260817-2124-01 and 20260808-0004-01 into renamed id6 stems), causing 2 core-tier failures on the migrated clone (assert 1 == 2 and assert 3 == 4); and (2) tests/test_installed_text_current.py (PRE_PLAN_RESEARCH_README_TEXT, mutating 20260730-2152-01-agents-artifact-organization.spec.md), breaking its historical SHA-256 hash match in test_upgrade_replaces_known_stale_readmes. Fix by exempting those literal test-fixture spans in agent_workflows/migrations/m0001_renames.py::M0001_CITATION_EXEMPTIONS (or using non-colliding synthetic stems in tests/test_m0001_renames.py while exempting the frozen hash fixture PRE_PLAN_RESEARCH_README_TEXT in tests/test_installed_text_current.py). Acceptance: after m0001 runs on a full clone of this repository, both test_m0001_renames.py (core) and test_installed_text_current.py (full suite) pass with 0 failures.

## Summary

Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting

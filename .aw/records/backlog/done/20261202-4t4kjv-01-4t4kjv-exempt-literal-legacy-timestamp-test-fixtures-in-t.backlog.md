- Id: 4t4kjv
- Status: done
- Graduated-To: metastore
- Set: 4t4kjv
- Work-Kind: bug
- Priority: high
- Summary: Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting
- Short-Description: Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw backlog): closed by aw agy run: IPD 7qoo4v executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261202-metastore-349-7qoo4v-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md); evidence .aw/records/plans/executed/20261202-metastore-349-7qoo4v-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md
- 2026-12-03 graduated (aw set): Graduated to metastore Order 349 (7qoo4v)
- 2026-12-02 created (aw backlog): Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting

During the 5qyba0 full-clone metadata cutover rehearsal (run-20261202T185923Z-2748870), migration m0001 step-3 citation rewriting (agent_workflows/migrations/m0001_renames.py::plan_citation_rewrites) rewrote literal legacy-timestamp test fixtures in two test modules: (1) tests/test_m0001_renames.py (_DEFAULT_GITIGNORE, test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts, and test_apply_step3_protected_bytes_moves_idempotency_and_resume, mutating 20260817-2124-01 and 20260808-0004-01 into renamed id6 stems), causing 2 core-tier failures on the migrated clone (assert 1 == 2 and assert 3 == 4); and (2) tests/test_installed_text_current.py (PRE_PLAN_RESEARCH_README_TEXT, mutating 20260730-2152-01-agents-artifact-organization.spec.md), breaking its historical SHA-256 hash match in test_upgrade_replaces_known_stale_readmes. Fix by exempting those literal test-fixture spans in agent_workflows/migrations/m0001_renames.py::M0001_CITATION_EXEMPTIONS (or using non-colliding synthetic stems in tests/test_m0001_renames.py while exempting the frozen hash fixture PRE_PLAN_RESEARCH_README_TEXT in tests/test_installed_text_current.py). Acceptance: after m0001 runs on a full clone of this repository, both test_m0001_renames.py (core) and test_installed_text_current.py (full suite) pass with 0 failures.

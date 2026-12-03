- Id: wi0btu
- Status: done
- Graduated-To: metastore
- Set: wi0btu
- Work-Kind: bug
- Priority: high
- Summary: Convert 5 live-corpus tests in cutover code patch to read schema-2 metadata logs instead of legacy inline bullets
- Short-Description: Convert 5 live-corpus tests in cutover code patch to read schema-2 metadata logs instead of legacy inline bullets
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw backlog): closed by aw agy run: IPD mozn7l executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261202-metastore-353-mozn7l-convert-5-post-migration-live-corpus-tests-in-cutover-code-p.ipd.md); evidence .aw/records/plans/executed/20261202-metastore-353-mozn7l-convert-5-post-migration-live-corpus-tests-in-cutover-code-p.ipd.md
- 2026-12-03 graduated (aw set): Graduated to metastore Order 353 (mozn7l)
- 2026-12-02 created (aw backlog): Convert 5 live-corpus tests in cutover code patch to read schema-2 metadata logs instead of legacy inline bullets

During the 5qyba0 full-clone metadata cutover rehearsal (run-20261202T185923Z-2748870), 5 live-corpus tests failed in post-migration make test-all because they still inspect migrated .aw/records/ Markdown files for removed legacy bullet metadata or inline Workflow history sections instead of reading schema-2 logs through artifact_meta or path-aware helpers: (1) tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness calls ipd_lint.lint_text without path/repo_root (50 false missing-Readiness failures); (2) tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4::test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies calls ipd_lint.orchestrator_row_conformance(text) without log metadata (len(res.rows) == 0 instead of 5); (3) tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_table_owner_ids_resolve reads - Order: from raw plan text in _spec_5_5_owner_problems_scan instead of artifact_meta; (4) tests/test_history_order.py::DerivationIsUnchangedTests::test_whole_tree_derivation_is_unchanged reads loose_id and derive_plan_status from raw migrated terminal plan text instead of log metadata; and (5) tests/test_review_record_classifier.py::TestPerItemRegression::test_ycg597_tooled_line_does_not_shadow_a_reject passes migrated plan ycg597 Markdown text to plan_readiness.approval_refusals(REPO_ROOT, 'fixture.ipd.md', plan_text=text) after m0001 moved its Workflow history to meta/ycg597.jsonl. Update all 5 tests inside .aw/system/cutover/metastore-code.cutover.patch under pre-commit-cache ruff 0.4.4. Acceptance: all 5 tests pass on a migrated schema-2 clone of this repository.

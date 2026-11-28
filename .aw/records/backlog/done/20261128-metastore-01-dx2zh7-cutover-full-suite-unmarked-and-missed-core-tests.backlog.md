- Id: dx2zh7
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: followup
- Priority: high
- Summary: Convert remaining 15 missed core modules (73 failures), 234 unmarked modules (1387 failures), and 2 slow modules (6 failures) in the metastore cutover code patch for make test-all
- Short-Description: Convert remaining 15 missed core modules (73 failures), 234 unmarked modules (1387 failures), and 2 slow modules (6 failures) in the metastore cutover code patch for make test-all
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-28 done (aw backlog): closed by aw agy run: IPD goesob executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md, .aw/records/plans/executed/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md, .aw/records/plans/executed/20261128-metastore-328-goesob-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md); evidence .aw/records/plans/executed/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md
- 2026-11-28 graduated (aw set): Graduated to Orders 326-328 child plans (pxg4li, rvwuqc, goesob) per maintainer Option 3 answer to x1mmdp OQ-02.
- 2026-11-28 created (aw backlog): Convert remaining 15 missed core modules (73 failures), 234 unmarked modules (1387 failures), and 2 slow modules (6 failures) in the metastore cutover code patch for make test-all


Found during IPD `x1mmdp` execution (run `run-20261128T034644Z-479405`) in a scratch worktree holding HEAD `99d5be197` with both `.aw/system/cutover/metastore-docs.cutover.patch` (base tree `135a42d3a9c62e399a9c409a69bce5e549ac22ac`) and `.aw/system/cutover/metastore-code.cutover.patch` applied.

Observed: Across all three test tiers executed by `make test-all` (`python3 -m pytest tests/ -m ''`, ~12,014 total tests), 1,482 real tests fail across 253 distinct modules (`test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` re-verified passing on the clean scratch tree: `1 passed, 5 deselected in 160.66s`):
- Core tier (`python3 -m pytest`): `73 failed, 2913 passed, 1 skipped` across 15 modules (`test_ipd_lint.py` [33], `test_readers_ipd_lint.py` [8], `test_ipd_followability.py` [5], `test_run_selection_policy.py` [4], `test_ipd_dependency_check.py` [3], `test_review_sequence.py` [3], `test_selector_resolver_matrix.py` [3], `test_check_engine_restored_behavior.py` [2], `test_history_order.py` [2], `test_plan_readiness_recheck.py` [2], `test_review_rereview.py` [2], `test_review_tier.py` [2], `test_scope_match.py` [2], `test_review_findings_gate.py` [1], `test_runner_shared_restored_behavior.py` [1]).
- Unmarked tier (`python3 -m pytest tests/ -m 'not core and not slow and not livecorpus'`): `1387 failed, 7201 passed, 5 skipped` across 234 modules (top modules: `test_attention.py` [49], `test_oc_runipd.py` [47], `test_orchestrator_retirement.py` [36], `test_set_dispatch_parity.py` [35], `test_check_engine_release_gate.py` [33], `test_group_verb_policy.py` [29], `test_backlog_close_evidence_plan_disposition.py` [25], `test_backlog_positional_close_gate.py` [23], `test_plan_readiness_recheck.py` [19], `test_scope_path_target_stale.py` [20], `test_find_filters.py` [19], `test_ipd_authoring.py` [19], `test_backlog_gate_follows_status.py` [18], `test_research_archive.py` [18], `test_ipd_set_plan.py` [18], plus 219 more modules).
- Slow + livecorpus tier (`python3 -m pytest tests/ -m 'slow or livecorpus'`): 22 real failures across 10 modules: 11 allowed live-repo schema-1 refusals (`test_broken_pipe_exit.py` [6], `test_ipd_dependency_check.py` [2], `test_orchestrator_probe_payload.py` [3]), 5 production/docs-patch defects (`ysg51c`, `tceuo7`, `do9t8w`), and 6 unconverted slow-tier test fixtures (`test_runfresh_end_to_end.py` [5], `test_fresh_target_install_regression.py` [1]).

Cause: `89mtbl` F-04 ran bare `python3 -m pytest`, which `conftest.py::pytest_collection_modifyitems` filters to `@pytest.mark.core` (~2,986 of ~12,014 tests). Batches A through F (`nv3upa` through `x3mig6`) covered 67 of the 86 core modules in `89mtbl` F-04 (missing 19 core modules, of which 15 still fail), and never censused or converted the ~8,600 unmarked tests or unconverted slow-tier fixtures that `make test-all` runs.

Fix: Fix the four production/docs-patch defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`), then split the remaining 253 failing modules into follow-on conversion batches ordered ahead of `x1mmdp` (or narrow `x1mmdp` to bare core gate only if the maintainer defers unmarked `make test-all` conversions). Full per-module failure counts are recorded in lane submission `evidence/full-suite-census.md`.

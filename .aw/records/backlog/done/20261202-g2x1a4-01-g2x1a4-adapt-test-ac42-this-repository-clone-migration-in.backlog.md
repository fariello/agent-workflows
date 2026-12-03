- Id: g2x1a4
- Status: done
- Graduated-To: metastore
- Set: g2x1a4
- Work-Kind: bug
- Priority: high
- Summary: Adapt test_ac42_this_repository_clone_migration in cutover code patch for post-cutover schema-2 REPO_ROOT
- Short-Description: Adapt test_ac42_this_repository_clone_migration in cutover code patch for post-cutover schema-2 REPO_ROOT
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw backlog): closed by aw agy run: IPD 830ru9 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261202-metastore-354-830ru9-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md); evidence .aw/records/plans/executed/20261202-metastore-354-830ru9-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md
- 2026-12-03 graduated (aw set): Graduated to metastore Order 354 (830ru9)
- 2026-12-02 created (aw backlog): Adapt test_ac42_this_repository_clone_migration in cutover code patch for post-cutover schema-2 REPO_ROOT

During the 5qyba0 full-clone metadata cutover rehearsal (run-20261202T185923Z-2748870), tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration failed in post-migration make test-all (assert rc_dry_noforce == 1 got 0). The test clones REPO_ROOT expecting an unmigrated schema-1 repository and asserts that aw migrate metadata --dry-run refuses on a missing expected sidecar. Once REPO_ROOT itself is migrated to schema 2 at cutover, aw migrate metadata --dry-run on a clone of HEAD is an idempotent no-op exiting 0. Update test_ac42_this_repository_clone_migration inside .aw/system/cutover/metastore-code.cutover.patch (for example by checking out the pre-cutover parent commit in the disposable clone when HEAD is already schema 2, or verifying the schema-2 no-op contract alongside a synthetic schema-1 clone) under pre-commit-cache ruff 0.4.4. Acceptance: test_ac42_this_repository_clone_migration passes on a migrated schema-2 clone of this repository.

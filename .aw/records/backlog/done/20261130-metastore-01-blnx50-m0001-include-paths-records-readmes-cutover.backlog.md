- Id: blnx50
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Allow m0001 preflight and --include-paths to carry the 9 .aw/records/ files from metastore-docs.cutover.patch in one commit without --force
- Short-Description: Allow m0001 preflight and --include-paths to carry the 9 .aw/records/ files from metastore-docs.cutover.patch in one commit without --force
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw backlog): closed by aw agy run: IPD 0p4b6x executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261130-metastore-341-0p4b6x-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md); evidence .aw/records/plans/executed/20261130-metastore-341-0p4b6x-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md
- 2026-12-01 graduated (aw set): Graduated to metastore Order 341 (0p4b6x)
- 2026-12-01 created (aw backlog): Allow m0001 preflight and --include-paths to carry the 9 .aw/records/ files from metastore-docs.cutover.patch in one commit without --force

Observed during 5qyba0 E-02/E-03 rehearsal on tmp/cxxmyv-rehearsal: .aw/system/cutover/metastore-docs.cutover.patch modifies 9 files inside .aw/records/ (7 records READMEs: backlog, plans, prompts, releases, reviews, specs, walkthroughs; plus 2 implemented specs: 20260726-1340-01-ipd-spec.spec.md and 20260802-1904-01-ipd-structure-and-linting.spec.md). (1) agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records unconditionally refuses all 9 with UNCOMMITTED without --force on both --dry-run and --apply. (2) agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths (and spec 4sd62s section 5.2 step 7) explicitly refuses any path inside .aw/records/. (3) Even with --force, the migration journal creates file operations for only 2 of the 7 patched READMEs (backlog and walkthroughs, via legacy citation rewrites); the other 5 READMEs have 0 operations, so _collect_stageable_paths never stages them and --include-paths refuses them, leaving them outside the single cutover commit. Fix: amend spec 4sd62s section 5.2 step 7, m0001_preflight.py, and m0001_metadata_v2.py so explicitly named non-record files under .aw/records/ (or cutover patch paths under .aw/records/) pass preflight without --force and are staged before step 4a writes terminal_commit_marker.json.

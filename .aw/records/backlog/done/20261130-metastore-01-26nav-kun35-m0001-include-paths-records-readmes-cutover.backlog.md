---
id: 26nav-kun35
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/26nav-kun35.jsonl; use `aw show 26nav-kun35`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during 66zar-wuj71 E-02/E-03 rehearsal on tmp/45mih-hop53-rehearsal: .aw/system/cutover/metastore-docs.cutover.patch modifies 9 files inside .aw/records/ (7 records READMEs: backlog, plans, prompts, releases, reviews, specs, walkthroughs; plus 2 implemented specs: 20260726-1340-01-ipd-spec.spec.md and 20260802-1904-01-ipd-structure-and-linting.spec.md). (1) agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records unconditionally refuses all 9 with UNCOMMITTED without --force on both --dry-run and --apply. (2) agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths (and spec 45xew-rij49 section 5.2 step 7) explicitly refuses any path inside .aw/records/. (3) Even with --force, the migration journal creates file operations for only 2 of the 7 patched READMEs (backlog and walkthroughs, via legacy citation rewrites); the other 5 READMEs have 0 operations, so _collect_stageable_paths never stages them and --include-paths refuses them, leaving them outside the single cutover commit. Fix: amend spec 45xew-rij49 section 5.2 step 7, m0001_preflight.py, and m0001_metadata_v2.py so explicitly named non-record files under .aw/records/ (or cutover patch paths under .aw/records/) pass preflight without --force and are staged before step 4a writes terminal_commit_marker.json.

## Summary

Allow m0001 preflight and --include-paths to carry the 9 .aw/records/ files from metastore-docs.cutover.patch in one commit without --force

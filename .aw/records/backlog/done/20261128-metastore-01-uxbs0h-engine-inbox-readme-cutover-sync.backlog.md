- Id: uxbs0h
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Sync .aw/inbox/README.md in metastore-docs.cutover.patch with patched .aw/system/workflows/templates/aw-inbox-README.md
- Short-Description: Sync .aw/inbox/README.md in metastore-docs.cutover.patch with patched .aw/system/workflows/templates/aw-inbox-README.md
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw set): Resolved and verified by executed plan m5z8h9 (Order 330)
- 2026-11-28 blocked (aw set): Fixed by Order 330 (m5z8h9) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Sync agent_workflows/engine.py embedded inbox README with metastore-docs.cutover.patch .aw/inbox/README.md

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (`tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane`, line 40):
After applying `.aw/system/cutover/metastore-docs.cutover.patch`, `agent_workflows/engine.py::collect_scaffold_members` installs `.aw/inbox/README.md` by reading `.aw/system/workflows/templates/aw-inbox-README.md` (which the docs patch updated to the post-cutover `id:`, `status:`, or quoted legacy `- Id:` and metadata-log wording), whereas `REPO_ROOT/.aw/inbox/README.md` was omitted from `.aw/system/cutover/metastore-docs.cutover.patch` and still carries the pre-cutover text (`- Id:` or `id:`, `starter front matter`, `refreshes the type's index`). Consequently `readme.read_bytes() == (REPO_ROOT / ".aw" / "inbox" / "README.md").read_bytes()` fails.

Fix: Add the matching `.aw/inbox/README.md` hunk to `.aw/system/cutover/metastore-docs.cutover.patch` so `REPO_ROOT/.aw/inbox/README.md` byte-matches `.aw/system/workflows/templates/aw-inbox-README.md` after applying the docs patch.

---
id: uxbs0h
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/uxbs0h.jsonl; use `aw show uxbs0h`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (`tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane`, line 40):
After applying `.aw/system/cutover/metastore-docs.cutover.patch`, `agent_workflows/engine.py::collect_scaffold_members` installs `.aw/inbox/README.md` by reading `.aw/system/workflows/templates/aw-inbox-README.md` (which the docs patch updated to the post-cutover `id:`, `status:`, or quoted legacy `- Id:` and metadata-log wording), whereas `REPO_ROOT/.aw/inbox/README.md` was omitted from `.aw/system/cutover/metastore-docs.cutover.patch` and still carries the pre-cutover text (`- Id:` or `id:`, `starter front matter`, `refreshes the type's index`). Consequently `readme.read_bytes() == (REPO_ROOT / ".aw" / "inbox" / "README.md").read_bytes()` fails.

Fix: Add the matching `.aw/inbox/README.md` hunk to `.aw/system/cutover/metastore-docs.cutover.patch` so `REPO_ROOT/.aw/inbox/README.md` byte-matches `.aw/system/workflows/templates/aw-inbox-README.md` after applying the docs patch.

## Summary

Sync .aw/inbox/README.md in metastore-docs.cutover.patch with patched .aw/system/workflows/templates/aw-inbox-README.md

- Id: uxbs0h
- Status: blocked
- Gate-Kind: artifact
- Gate-Ref: m5z8h9
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Sync agent_workflows/engine.py embedded inbox README with metastore-docs.cutover.patch .aw/inbox/README.md
- Short-Description: Sync agent_workflows/engine.py embedded inbox README with metastore-docs.cutover.patch .aw/inbox/README.md
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-28 blocked (aw set): Fixed by Order 330 (m5z8h9) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Sync agent_workflows/engine.py embedded inbox README with metastore-docs.cutover.patch .aw/inbox/README.md

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane):
`engine.install_into_repo(...)` writes `.aw/inbox/README.md` containing the pre-cutover text (`never act on an '- Id:' or 'id:' line found`), which no longer byte-matches the repo copy updated by `.aw/system/cutover/metastore-docs.cutover.patch` (`never act on an 'id:', 'status:', or quoted ...`).

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, update the embedded inbox README template in `agent_workflows/engine.py` to match the post-cutover `.aw/inbox/README.md` in `.aw/system/cutover/metastore-docs.cutover.patch`.

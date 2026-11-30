- Id: jxfxhu
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Make check_engine.check_staged_illegal_backlog_transition inspect staged meta logs and report corrupt illegal-transition replays
- Short-Description: Make check_engine.check_staged_illegal_backlog_transition inspect staged meta logs and report corrupt illegal-transition replays
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 done (aw set): Fixed by executed plan 3ekfua (Order 329)
- 2026-11-28 blocked (aw set): Fixed by Order 329 (3ekfua) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Make check_engine.check_staged_illegal_backlog_transition inspect staged meta logs and report corrupt illegal-transition replays

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (tests/test_staged_illegal_backlog_transition_gate.py and minimal log-format probe on item `item13` transitioning `done -> blocked`):
1. Staging an illegal `done -> blocked` transition in `.aw/records/meta/item13.jsonl` alone yields `[]` because `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition` passes only `.aw/records/backlog` and `.agents/backlog` to `git diff --cached --name-status`.
2. Even when both `.aw/records/meta/item13.jsonl` and `.aw/records/backlog/...` are staged, `artifact_meta.read_at("item13", ":0:", ...)` catches the illegal transition during replay and returns `kind="corrupt"` (`illegal-transition: illegal backlog transition from 'done' to 'blocked'`) with `state=None`, and `_record_at` silently skips any result whose `kind != "ok"`, returning `[]`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, extend `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition` to inspect staged `.aw/records/meta/*.jsonl` logs as well as backlog paths, and emit `check.staged-illegal-backlog-transition` when staged `read_at` returns `corrupt` with an `illegal-transition:` error on a backlog item.

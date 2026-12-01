- Id: lhwdtb
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Make ipd-status-untooled-gate honor m0001 terminal_commit_marker, format metastore-code.cutover.patch so mutating hooks do not invalidate tree_id, and preserve file modes on rollback
- Short-Description: Make ipd-status-untooled-gate honor m0001 terminal_commit_marker, format metastore-code.cutover.patch so mutating hooks do not invalidate tree_id, and preserve file modes on rollback
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw backlog): closed by aw agy run: IPD 3xpxrk executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261130-metastore-345-3xpxrk-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md); evidence .aw/records/plans/executed/20261130-metastore-345-3xpxrk-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md
- 2026-12-01 graduated (aw set): Graduated to metastore Order 345 (3xpxrk)
- 2026-12-01 created (aw backlog): Make ipd-status-untooled-gate honor m0001 terminal_commit_marker, format metastore-code.cutover.patch so mutating hooks do not invalidate tree_id, and preserve file modes on rollback

Observed during 5qyba0 diagnostic apply with installed pre-commit hooks in tmp/cxxmyv-rehearsal: (1) agent_workflows/hooks/status_untooled_gate.py (and check_engine.py::check_status_untooled) never checks m0001's terminal_commit_marker.json, so ipd-status-untooled-gate refuses the single cutover commit with exit 1 on 10 migrated not-executed/superseded legacy plans (852jpc, lud5t5, 7qs57e, 7cqbel, mcubhc, 5elu0u, ozlus1, 01iuql, kk41rr, 39fz2x) whose Workflow history was moved into meta/<id6>.jsonl. (2) metastore-code.cutover.patch introduces an extra EOF blank line in tests/test_cutover_log_readiness_runner_and_review_seq.py plus 169 unformatted Python files (and ruff --fix findings); when mutating pre-commit hooks rewrite staged files after m0001 step 4a records git write-tree in terminal_commit_marker.json, aw commit's retry has a different staged tree_id, causing ipd-executed-transition-gate to fail closed on all migrated executed plans. (3) m0001_metadata_v2.py rollback restores backups with mode 0644 instead of preserving 0755, leaving 10 executable research files dirty after rollback. Fix: honor terminal_commit_marker.json in ipd-status-untooled-gate, format/fix EOF and ruff issues in metastore-code.cutover.patch (and/or run formatting before step 4a), and preserve file mode bits on rollback.

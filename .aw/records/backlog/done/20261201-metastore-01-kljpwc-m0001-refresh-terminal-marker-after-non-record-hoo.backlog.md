- Id: kljpwc
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Refresh m0001 terminal_commit_marker tree_id on commit_isolated retry when mutating hooks rewrite only non-record files
- Short-Description: Refresh m0001 terminal_commit_marker tree_id on commit_isolated retry when mutating hooks rewrite only non-record files
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-02 done (aw backlog): closed by aw agy run: IPD 9ho69g executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261201-metastore-346-9ho69g-refresh-m0001-terminal-commit-marker-on-non-record-hook-retr.ipd.md); evidence .aw/records/plans/executed/20261201-metastore-346-9ho69g-refresh-m0001-terminal-commit-marker-on-non-record-hook-retr.ipd.md
- 2026-12-02 graduated (aw set): Graduated to metastore Order 346 (9ho69g)
- 2026-12-02 created (aw backlog): Refresh m0001 terminal_commit_marker tree_id on commit_isolated retry when mutating hooks rewrite only non-record files

Observed during rehearsal plan 5qyba0 (run-20261201T214211Z-960006) during aw migrate metadata --apply --describe-limit 0 --include-paths ... on the patched clone with all installed pre-commit hooks enabled: step 6 (aw check meta and aw sanitize) passed cleanly, but step 7 (commit_staged) failed after 2 attempts with terminal commit marker tree_id mismatch (expected 652f667527492f7508b158eecbec372cd9f281c5, staged ff62ea36019aed0eedb275a7acd23af3b4935120) on both ipd-executed-transition-gate and ipd-status-untooled-gate. Root cause: m0001 step 3 citation rewriting expanded legacy spec filenames (YYYYMMDD-HHMM-NN-...) by 9 characters (YYYYMMDD-id6-NN-id6-...) inside 4 tracked Python test files (tests/test_ipd_lint.py, tests/test_ipd_templates.py, tests/test_scope_paths_status_agnostic.py, tests/test_v_item_evidence_durability.py). On Attempt 1, ruff-format (v0.4.4) rewrapped or unwrapped those 4 lines after step 4a had already written terminal_commit_marker.json; commit_lock.commit_isolated re-staged the 4 rewritten files and retried Attempt 2, whose git write-tree no longer matched the Attempt-1 marker. Fix: add an optional on_retry_restaged callback to commit_lock.commit_isolated (threaded through git_commit_helper.offer_commit and m0001_metadata_v2.commit_staged) so m0001 refreshes terminal_commit_marker.json tree_id from git -C wt write-tree before Attempt 2 if and only if every hook-rewritten path lies strictly outside the records root (preserving fail-closed rejection if any hook mutates files under .aw/records/). Add behavioral regression tests proving non-record hook reformatting succeeds on Attempt 2 while a hook modifying a records path still fails closed.

---
id: 82tad-xar27
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/82tad-xar27.jsonl; use `aw show 82tad-xar27`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed 2026-12-12 while executing plan 99yeq-guw46: 'python3 -m pytest tests/ -m ""' reports 2 failures, tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end and ::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed, both 'agent-workflows: error: argument <command>: invalid choice: reviews'. Reproduced on an unmodified 'git archive HEAD' export of ab3f83ecb, so it predates 99yeq-guw46. Cause: commit cd6ad1e0a (renamerevie 66kos-fij26) removed top-level 'aw reviews' in favor of 'aw meta log-review'; the stale-reference sweep in 62gaz-ver17 lists only three other test files. The core tier deselects these tests, so the merge gate stays green while the thorough tier (pre-push, CI, release) fails. Fix: switch both call sites to 'aw meta log-review' (and add the file to the 62gaz-ver17 sweep).

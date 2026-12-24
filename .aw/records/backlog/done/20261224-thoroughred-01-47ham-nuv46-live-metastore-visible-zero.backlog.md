---
id: 47ham-nuv46
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/47ham-nuv46.jsonl; use `aw show 47ham-nuv46`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During Set testeff4 Order 06 (22gij-qiv38) combined make test-all verification, tests/test_attention_db_first_perf.py::LiveRepoAttentionBenchmarkTests::test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens failed deterministically on AssertionError: 0 not greater than 0 at self.assertGreater(visible_count, 0). Root cause: commit 28c661567 (2026-12-24 02:43:12 -0500, 99 commits prior to Set testeff4) promoted the last open metastore research record to reference, so aw attention metastore now matches 342 records (337 done, 5 parked) and 0 visible items under show_all=False. The test is also missing @pytest.mark.livecorpus despite reading 53 live-corpus paths under .aw/records/, and only skipped previously in fresh worktrees lacking .aw/state/index.db; whenever .aw/state/index.db exists (including on main or after any aw command), make test-all fails. Fix the test without weakening its <50ms warm-selection, zero-iter_scan_files, and lazy body-enrichment invariants (for example by measuring against a self-contained large synthetic fixture with active and terminal records, or marking livecorpus and selecting an active set or verifying terminal-only sets honestly).

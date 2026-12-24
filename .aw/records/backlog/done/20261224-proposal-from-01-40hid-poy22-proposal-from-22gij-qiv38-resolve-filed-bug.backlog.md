---
id: 40hid-poy22
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/40hid-poy22.jsonl; use `aw show 40hid-poy22`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Agent Proposal from 22gij-qiv38

- Run-Id: run-20261224T141225Z-2222359
- Proposing-Item: 22gij-qiv38
- Lane-Branch: aw/lane/22gij-qiv38
- Blocked-By: FAILED tests/test_attention_db_first_perf.py::LiveRepoAttentionBenchmarkTests::test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens - AssertionError: 0 not greater than 0; 1 failed, 16193 passed, 8 skipped, 1 xpassed, 21 warnings in 513.04s (0:08:33); make: *** [Makefile:32: test-all] Error 1
- Kind: different-approach
- Size: material

### Why
IPD 22gij-qiv38 declares only tests/slow_allowlist.txt in scope_paths and must not modify an out-of-scope test that refused. The failure is pre-existing live-corpus bit-rot caused by commit 28c661567 promoting the last open metastore record to reference, and fixing it cleanly requires choosing a test design (synthetic large-corpus fixture or @pytest.mark.livecorpus plus active-set / terminal-set handling).

### Proposed Change
Resolve filed bug backlog item 47ham-nuv46 in tests/test_attention_db_first_perf.py so test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens does not depend on the live metastore set having non-terminal records (and add @pytest.mark.livecorpus if it remains live-corpus), integrate to main, and re-run 22gij-qiv38 V-02 (make test-all) to confirm 0 failures and finalize Set testeff4.

### Affected Paths
- tests/test_attention_db_first_perf.py

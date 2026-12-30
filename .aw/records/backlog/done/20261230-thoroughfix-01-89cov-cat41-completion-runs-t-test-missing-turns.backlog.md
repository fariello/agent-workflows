---
id: 89cov-cat41
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/89cov-cat41.jsonl; use `aw show 89cov-cat41`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during Set testeff7 Order 07 (57vex-wix23) make test-all verification: tests/test_completion.py::CompleteQueryTests::test_complete_query_positions_and_vocabularies fails at line 1282 because completing tokens=['aw', 'runs', 't'] at cword=2 now returns ['tabcomp', 'turns'] instead of ['tabcomp'] after commit bb95cf238 (66cut-mow28) added the aw runs turns subcommand.

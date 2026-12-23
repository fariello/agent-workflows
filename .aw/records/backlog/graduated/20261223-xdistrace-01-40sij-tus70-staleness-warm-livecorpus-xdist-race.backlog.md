---
id: 40sij-tus70
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/40sij-tus70.jsonl; use `aw show 40sij-tus70`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During parallel make test-all (pytest-xdist 6 workers), tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads can fail with AssertionError (subproc_calls contains git log calls instead of []) if a concurrent xdist worker running another livecorpus test rebuilds .aw/state/index.db and clears review_staleness_cache between priming agent_workflows/plan_review.py::review_staleness_index and asserting zero subprocesses on the warm read. Observed once in 4 thorough runs at commit 675d7b59f; passed in isolation (1.92s) and in the other 3 full thorough runs. Fix by isolating the warm-cache assertion from concurrent index.db rebuilds (for example via a worker-private index copy or lock) without weakening the zero-subprocess invariant.

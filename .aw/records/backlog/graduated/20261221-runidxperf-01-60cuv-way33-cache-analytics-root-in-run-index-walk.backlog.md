---
id: 60cuv-way33
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/60cuv-way33.jsonl; use `aw show 60cuv-way33`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During run-index refresh, agent_workflows/run_index.py::run_index_relevant_files calls runner_shared.path_is_within_analytics on every subdirectory and file in each run directory. Each call resolves project_context.resolve_project_context from disk. Measured during IPD 28sut-fag42 on a 25-run fixture (11 files per run), this added 925 resolve_project_context calls and accounted for roughly 0.26 seconds per warm no-op refresh (and 77 percent of profiled cold build time), which scales to several seconds of wait time on a multi-hundred-run local corpus. Resolve analytics_root once per refresh_run_index or run_index_relevant_files call and compare resolved paths in memory.

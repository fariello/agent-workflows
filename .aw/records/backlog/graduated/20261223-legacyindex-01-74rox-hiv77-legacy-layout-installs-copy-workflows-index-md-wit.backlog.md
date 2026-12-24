---
id: 74rox-hiv77
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/74rox-hiv77.jsonl; use `aw show 74rox-hiv77`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

When installing into a legacy-layout repository (`target_layout="legacy"`), `agent_workflows/engine.py::_member_source_bytes` copies `.aw/system/workflows/index.md` to `.agents/workflows/index.md` while rewriting only the version stamps via `agent_workflows/engine.py::_stamp_index_version`. As a result, all 65 workflow-table rows in the installed `.agents/workflows/index.md` reference `.aw/system/workflows/...` paths that do not exist in a legacy-layout repository, instead of `.agents/workflows/...`. Observed during `44zaw-pav94` when `agent_workflows/walktest_scorer.py::run_offline_checks` inspected a freshly installed legacy repository and reported 63 missing `.aw/system/workflows/...` procedures listed in `.agents/workflows/index.md`. Fix by rewriting workflow path prefixes in installed `index.md` for `target_layout="legacy"` (keeping manifest parsing and install-diff preview in lockstep) and adding behavioral regression coverage.

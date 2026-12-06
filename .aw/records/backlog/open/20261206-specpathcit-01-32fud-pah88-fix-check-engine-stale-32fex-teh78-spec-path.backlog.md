---
id: 32fud-pah88
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/32fud-pah88.jsonl; use `aw show 32fud-pah88`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit 94c1bdc64 moved spec 32fex-teh78 from .aw/records/specs/to-review/ to .aw/records/specs/implemented/, leaving a dangling comment path at agent_workflows/check_engine.py:472. Update that path to .aw/records/specs/implemented/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md so tests/test_spec_path_citations.py::test_package_source_spec_path_citations_resolve and aw suite --thorough pass.

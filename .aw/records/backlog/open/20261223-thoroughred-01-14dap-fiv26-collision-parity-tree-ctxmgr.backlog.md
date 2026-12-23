---
id: 14dap-fiv26
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/14dap-fiv26.jsonl; use `aw show 14dap-fiv26`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit 131e364b4 (66jop-cek67) converted tests/test_check_engine.py::_tree into a context manager without updating its caller in tests/test_collision_population_parity.py::CollisionPopulationParityTests::setUp. As a result, self.root holds a _GeneratorContextManager and test_collision_population_parity raises TypeError in agent_workflows/artifact_core.py::get_ignored_dirs during make test-all.

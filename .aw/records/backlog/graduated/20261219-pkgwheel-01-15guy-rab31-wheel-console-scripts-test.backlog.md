---
id: 15guy-rab31
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/15guy-rab31.jsonl; use `aw show 15guy-rab31`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Under make test-all, tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts fails with AssertionError because commit b0b65d470 added aw-model-compare = agent_workflows.model_compare:main to [project.scripts] in pyproject.toml without updating the expected console_scripts dictionary in tests/test_packaging_distribution.py (which still expects only agent-workflows, agentwf, aw, and aw-profile). Because WheelPackagingDistributionTests carries @pytest.mark.slow, the core merge gate skipped it. Update the test expectation (and test name/docstring if appropriate) to match the shipped console_scripts contract and verify make test-all passes tests/test_packaging_distribution.py with 0 failures.

---
id: 34diq-duc46
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/34diq-duc46.jsonl; use `aw show 34diq-duc46`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit e0970f15c (plan 67gir-mun66, 2026-12-07) added 'prompt' to the --type help text in agent_workflows/runner_shared.py (RUN_POLICY_FLAGS), changing the phrase from "'all' and named selectors accept 'ipd', 'spec', and 'backlog'." to "'all' and named selectors accept 'ipd', 'spec', 'backlog', and 'prompt'.". Because tests/test_agy_runipd_cli.py is outside the default core pytest tier, AgyActionLegalityTests::test_action_and_type_help_reflect_implemented_capabilities was not updated and now fails on main. Update the assertion in tests/test_agy_runipd_cli.py to expect 'ipd', 'spec', 'backlog', and 'prompt' and verify python3 -m pytest tests/test_agy_runipd_cli.py passes.

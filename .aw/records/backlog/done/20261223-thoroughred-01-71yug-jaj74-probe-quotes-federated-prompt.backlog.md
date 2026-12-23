---
id: 71yug-jaj74
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/71yug-jaj74.jsonl; use `aw show 71yug-jaj74`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit 43a52c9f4 (71nib-dif59) inserted project-qualified child identifier wording between 'naming that child by its id6' and 'OR by an Order number' in agent_workflows/runner_shared.py::ask_orchestrator_probe. Update tests/test_orchestrator_probe_quotes.py::TestNamedChildCreditRule::test_rendered_prompt_contains_child_table_and_named_child_rule so it verifies the current named-child credit wording.

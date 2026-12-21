---
id: 32xud-wab29
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/32xud-wab29.jsonl; use `aw show 32xud-wab29`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit e316a3d3d (plan 33neb-cev11) updated three scaffold README templates (.aw/system/workflows/templates/plans-README.md, plans-pending-README.md, and prompts-README.md) without adding their prior hashes to agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES. The only existing check (tests/test_installer.py::AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved) runs only in the thorough tier (make test-all) and checks only plans-README.md, so the regression passed the core merge gate and broke make test-all on main. Plan 47fes-tid84 added the three missing hashes in agent_workflows/engine.py. Add a fast core-tier test that checks every scaffold README template key in RETIRED_SCAFFOLD_README_HASHES against its previous committed template revision so future template updates cannot omit retired hashes.

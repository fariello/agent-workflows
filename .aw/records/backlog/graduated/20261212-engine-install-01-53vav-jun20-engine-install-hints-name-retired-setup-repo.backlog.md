---
id: 53vav-jun20
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/53vav-jun20.jsonl; use `aw show 53vav-jun20`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found 2026-12-12 while executing awnamespace plan 99yeq-guw46. Set awnamespace (DECISIONS.md D178) renamed the generated OpenCode/Claude command shims to aw-<verb>.md, so '/setup-repo' no longer resolves in those hosts. agent_workflows/engine.py still emits it in user-facing text: the post-install 'NEXT STEP' print ('OpenCode or Claude Code: run  /setup-repo'), the '.aw/setup-repo-needed.md' reminder body written into target repos ('Run the /setup-repo workflow ... /setup-repo'), and the 'Setup artifacts created (staged; run /setup-repo ...)' line. engine.py is outside the scope_paths of 99yeq-guw46 (Order 02) and 33neb-cev11 (Order 03). Fix: switch those strings to /aw-setup-repo (via engine.shim_command_name) and update any test asserting them. Also review engine.py comment/docstring mentions (e.g. /list-workflows, /plan-review) for live-behavior wording.

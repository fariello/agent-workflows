---
id: 15suh-cud57
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/15suh-cud57.jsonl; use `aw show 15suh-cud57`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/runner_shared.py (_initialize_run_core_once), options['as_agent'] is computed as bool(getattr(args, 'as_agent', False) or getattr(args, 'agent', False)) instead of calling is_agent_mode(args). Because runners that support both a custom agent name (--agent <name>) and bare --agent machine mode parse --agent with nargs='?', const=True, passing a string agent name causes bool(args.agent) to evaluate True and wrongly enables as_agent mode. Replace the check with is_agent_mode(args).

---
id: oboc47
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/oboc47.jsonl; use `aw show oboc47`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 25kzda Section 2.10 says the user-facing installation command for the opt-in dependency hook is `aw hooks install ipd-dependency-statement-gate`. At HEAD 5db4791c1 `aw hooks` is an invalid choice; hooks are wired via engine helpers. Either build the verb (covering every opt-in hook in agent_workflows/hooks/) or amend 25kzda 2.10 to name the real install path.

## Summary

Build aw hooks install (spec 25kzda 2.10 names it as the user-facing hook install command)

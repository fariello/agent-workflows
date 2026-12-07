---
id: 74wep-wif87
status: blocked
---
<!-- aw-managed: metadata lives in .aw/records/meta/74wep-wif87.jsonl; use `aw show 74wep-wif87`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 76hik-sih74 Section 2.10 says the user-facing installation command for the opt-in dependency hook is `aw hooks install ipd-dependency-statement-gate`. At HEAD 5db4791c1 `aw hooks` is an invalid choice; hooks are wired via engine helpers. Either build the verb (covering every opt-in hook in agent_workflows/hooks/) or amend 76hik-sih74 2.10 to name the real install path.

## Summary

Build aw hooks install (spec 76hik-sih74 2.10 names it as the user-facing hook install command)

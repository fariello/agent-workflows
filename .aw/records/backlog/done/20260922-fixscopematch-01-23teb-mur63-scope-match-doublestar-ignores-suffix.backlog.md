---
id: 23teb-mur63
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/23teb-mur63.jsonl; use `aw show 23teb-mur63`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

_scope_match treats any '**' pattern as a bare directory prefix, so a Scope-Paths entry like 'agent_workflows/**/*.py' silently admits EVERY file under that directory and the implicit '.aw/records/**/index.md' allowance admits the whole records tree

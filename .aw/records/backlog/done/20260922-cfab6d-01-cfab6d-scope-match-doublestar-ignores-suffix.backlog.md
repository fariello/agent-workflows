---
id: cfab6d
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/cfab6d.jsonl; use `aw show cfab6d`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

_scope_match treats any '**' pattern as a bare directory prefix, so a Scope-Paths entry like 'agent_workflows/**/*.py' silently admits EVERY file under that directory and the implicit '.aw/records/**/index.md' allowance admits the whole records tree

---
id: 5m43v9
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/5m43v9.jsonl; use `aw show 5m43v9`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw commit silently commits NOTHING when given a DIRECTORY path: git add stages the files but the staged-intersection compares against the directory string, so the whole commit is refused as 'no staged changes'

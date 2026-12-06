---
id: 62weq-zer25
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62weq-zer25.jsonl; use `aw show 62weq-zer25`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw commit silently commits NOTHING when given a DIRECTORY path: git add stages the files but the staged-intersection compares against the directory string, so the whole commit is refused as 'no staged changes'

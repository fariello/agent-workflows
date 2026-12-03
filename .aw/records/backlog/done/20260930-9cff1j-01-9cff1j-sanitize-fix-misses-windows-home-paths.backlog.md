---
id: 9cff1j
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/9cff1j.jsonl; use `aw show 9cff1j`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw sanitize --fix reports a Windows <drive>:\Users\<user> leak but does not rewrite it, so --fix leaves a fail-severity finding in place

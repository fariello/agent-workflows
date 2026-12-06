---
id: 22tid-mus31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/22tid-mus31.jsonl; use `aw show 22tid-mus31`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw sanitize --fix reports a Windows <drive>:\Users\<user> leak but does not rewrite it, so --fix leaves a fail-severity finding in place

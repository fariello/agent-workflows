---
id: 48wiz-tob83
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/48wiz-tob83.jsonl; use `aw show 48wiz-tob83`; agents read .aw/AGENT_QUICKSTART.md -->
Plan 35mab-bop49 (backlog 84xug-zov18) reverse-maps record files under AW_HOME/projects/<id>/records to their owning repository root. A record under a COMPANION records root (records_backend: companion, records at <companion_dir>/records) has the same shape of problem: climbing from the record does not reach the target repository. Not measured; 84xug-zov18 names AW_HOME only. Measure whether a walker misroutes there (e.g. aw specs note <companion spec>, aw ipd lint --phase pre-execution on a dependent companion plan) and, if so, extend project_context.record_owner_root to companion roots.

## Summary

record-file-to-root walkers for records under a companion records backend

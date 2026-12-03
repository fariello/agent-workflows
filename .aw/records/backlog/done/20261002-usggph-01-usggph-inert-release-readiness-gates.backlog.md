---
id: usggph
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/usggph.jsonl; use `aw show usggph`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

release_readiness has three more inert gate parameters beside doc_findings: drift_files, undispositioned and stale_claims are each computed by nothing, so generated_drift, workflow_disposition and capability_freshness also pass vacuously; and no command, CI step or hook calls build_report at all

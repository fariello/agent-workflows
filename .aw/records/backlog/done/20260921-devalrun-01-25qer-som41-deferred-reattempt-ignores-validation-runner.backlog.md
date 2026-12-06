---
id: 25qer-som41
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/25qer-som41.jsonl; use `aw show 25qer-som41`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

reattempt_deferred_integrations accepts a required validation_runner_for injection it never calls, so a deferred integration re-attempt silently revalidates with the wrong runner

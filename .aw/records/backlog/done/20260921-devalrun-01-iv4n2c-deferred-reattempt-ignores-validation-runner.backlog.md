---
id: iv4n2c
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/iv4n2c.jsonl; use `aw show iv4n2c`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

reattempt_deferred_integrations accepts a required validation_runner_for injection it never calls, so a deferred integration re-attempt silently revalidates with the wrong runner

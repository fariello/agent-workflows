---
id: py43hc
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/py43hc.jsonl; use `aw show py43hc`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

The integration gate's post-merge revalidation never ran a suite: full_validation_runner was a constant return True on both hosts, so 'per-lane green never implies integrated green' was asserted and never enforced

---
id: 35tov-xot73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/35tov-xot73.jsonl; use `aw show 35tov-xot73`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

The integration gate's post-merge revalidation never ran a suite: full_validation_runner was a constant return True on both hosts, so 'per-lane green never implies integrated green' was asserted and never enforced

---
id: 64kan-vox79
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/64kan-vox79.jsonl; use `aw show 64kan-vox79`; agents read .aw/AGENT_QUICKSTART.md -->
The lost_guard_census scanner found 19 to 22 dangling test-path citations across the live tree that are attributable to neither 19313eed nor 80db6750c. These represent separate historical deletion events that left stale citations in live code/documentation. Each citation site should be investigated, repointed to surviving tests, or cleaned up.

## Summary

Triage and resolve the 22 dangling test citations attributable to non-trim deletion commits

---
id: 1h98o3
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/1h98o3.jsonl; use `aw show 1h98o3`; agents read .aw/AGENT_QUICKSTART.md -->
Measured in plan 064awu (Findings F-05): since cyamvi (commit 6b94a4d9d), runner_shared.reconcile_disposition's nonzero-exit fallback and its executed-claim-not-moved branch write fail-gate where they previously wrote failed-safely and substantially-complete. As a result, a crashed or non-landing turn now reads BLOCKED in the run summary outcome word where it previously read FAILED or COMPLETED. Gate refusals awaiting a human also write fail-gate and read naturally as BLOCKED. Discriminating these two producers requires a recorded field (exit code, refusal code) rather than overloading the token.

## Summary

Discriminate a live fail-gate written for a nonzero-exit turn from one written for a gate refusal in the run summary outcome word

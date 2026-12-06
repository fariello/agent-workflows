---
id: 29kux-rod82
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/29kux-rod82.jsonl; use `aw show 29kux-rod82`; agents read .aw/AGENT_QUICKSTART.md -->
Measured 2026-09-27: run-20260927T051110Z-3282017 item 38gop-quz95 (finalized on its lane) was fail-merge on an additive-only CHANGELOG.md conflict, and 81suz-gud11's lane conflicted with 33taf-yim90 in upgrade_rehearsal.py and its test file; both were keep-both resolutions a human did by hand. runner_shared.integrate_lane_branch aborts on any real conflict and returns fail-merge ('Nothing is RETRIED'); TURN_RETRY_CLASSIFICATION marks fail-merge not retryable; no path hands the conflict to the agent. Maintainer ruling 2026-09-27: on a merge conflict it must go back to the agent to fix.

## Summary

A merge-back conflict fails the item (fail-merge, terminal) instead of sending it back to the agent to resolve in its lane

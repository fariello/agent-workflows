---
id: 12kup-kow69
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/12kup-kow69.jsonl; use `aw show 12kup-kow69`; agents read .aw/AGENT_QUICKSTART.md -->
Measured 2026-09-27: 66cad-wek13, 92vum-sec64, 53beh-vow13, 21xoz-nij91 and 73giq-day97 ended fail-gate because the finalize writer lock was held by a peer run; the aw writer lock waits 5s then commits unserialized; a setter that loses the commit race (ISO_RACED) leaves its file change uncommitted (seen twice this session). Maintainer ruling 2026-09-27: all five check every 10s, report every 60s, fail after 30 minutes; the hook re-stage retry stays one immediate redo; the agent retry budget keeps separate counters per failure kind.

## Summary

Five code-only waits (finalize lock, integration lock, deferral ladder, aw writer lock, setter commit race) use five different ad-hoc timings; a busy peer fails items or leaves changes uncommitted

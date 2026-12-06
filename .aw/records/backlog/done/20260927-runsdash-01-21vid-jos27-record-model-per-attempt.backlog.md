---
id: 21vid-jos27
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/21vid-jos27.jsonl; use `aw show 21vid-jos27`; agents read .aw/AGENT_QUICKSTART.md -->
Measured 2026-09-27: only about 100 of 298 run state.json files carry options.model or options.cost_attribution.model, and OpenCode session JSONL carries no model id. The runsdash dashboard (15mod-gof35) labels those rows (unrecorded). The drivers should persist the model the host actually used on each attempt (OpenCode: from the session's assistant message modelID; Antigravity: from settings), so model comparisons cover the whole corpus going forward.

## Summary

Record the resolved model id per attempt in run state so run analytics can compare models (about 2/3 of runs record no model today)

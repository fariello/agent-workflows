---
id: 58xeq-tip94
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/58xeq-tip94.jsonl; use `aw show 58xeq-tip94`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

When credits or quota run out mid-run, operators need to resume an existing run_id using a different model on the same runner (--model / --effort / --variant / --opencode) or hand off the run across runners (aw agy run resume <oc-run-id> and aw oc run resume <agy-run-id>), clearing incompatible host/model session IDs, updating driver identity and cost attribution, and preserving the queue, preserved lanes, retry state, and answered questions.

## Summary

Allow resuming a run with a different model or runner when credits are exhausted

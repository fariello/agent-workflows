---
id: 20pad-zoh35
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/20pad-zoh35.jsonl; use `aw show 20pad-zoh35`; agents read .aw/AGENT_QUICKSTART.md -->
FILED BY PLAN `64zok-fax76` (backlog `76xez-sib31`) as the carrier for a comment that plan deliberately leaves alone.

`run_analytics_cli._emit_query_agent` renders its summary WITHOUT a field-projection context, and a 12-line comment above the call explains why. Its load-bearing sentence is:

> The summary takes no field projection because `next` is not in `agent_schema._PRESERVED_FIELDS`, so projecting this record could drop the paging continuation

Plan `64zok-fax76` adds `next` to `_PRESERVED_FIELDS`, which makes that CAUSAL CLAIM false: after it lands, projecting the record could no longer drop the continuation, so the stated reason no longer holds.

WHAT DOES NOT CHANGE, and why this is a comment refresh rather than a code change: the no-context call stays CORRECT on the OTHER ground the same comment gives two paragraphs down. A query's summary must report the engine's `total`/`emitted`/`omitted` rather than `render_stream`'s own `--limit` truncation counts, because the latter knows nothing about the row bound the query engine already applied and would report `omitted: 0` for a page that left rows unread. So the call shape is right; only its first justification expires.

WHY `64zok-fax76` DID NOT JUST FIX IT: `agent_workflows/run_analytics_cli.py` is not in that plan's `- Scope-Paths:`, adding it would put a fifth file in scope for a prose-only edit, and mixing a comment refresh into a contract fix is what its scope check explicitly refuses.

NOTE THE LINEAGE, because this comment has now been invalidated twice by the same mechanism. Plan `32mat-gad89` left it stale and filed `59tib-vox33`; `59tib-vox33` was executed as plan `47fux-zut32`, which REWROTE the comment into its current form and filed `76xez-sib31` for the behavior it described; `64zok-fax76` now graduates `76xez-sib31` and falsifies the sentence `47fux-zut32` wrote. The fix here should describe the POST-FIX reality (the call passes no context because the counts must be the engine's, full stop) rather than explaining a workaround, so the comment stops tracking a defect that no longer exists.

DO NOT START THIS UNTIL `64zok-fax76` IS EXECUTED: until then the existing comment is accurate and editing it would make it wrong.

## Summary

refresh the run_analytics_cli query-summary comment once a --fields projection preserves next, since its stated reason becomes false

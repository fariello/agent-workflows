---
id: 98xuf-cit85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/98xuf-cit85.jsonl; use `aw show 98xuf-cit85`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found while executing IPD 50hof-pes59 (2026-11-23). Repro: a tmp git repo with metadata_schema 2, meta.create of a research record <rid> at research/20261109-demo-01-<rid>-sample.research.md, then cli.main(['group','research','<rid>','--set','newset','--apply']). It exits 0, renames the file and prints 'set metadata set/order/kind in <file>', but meta/<rid>.jsonl still holds only the create event, so the log path and Set no longer match the file. Research routes to research_refs.run_mv / run_set_assign, outside 50hof-pes59's scope (artifact_rename generic engine and plans_archive). Spec 45xew-rij49 4.2 PATH HISTORY says aw research mv writes verb rename and aw research set-assign writes verb group. Dormant on main today (no record has a log); must be fixed before the cutover (45mih-hop53).

## Summary

aw research mv and aw research set-assign on a log-format research record write no rename event: they move the file and edit in-file metadata on the legacy path

---
id: 43fob-nov91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/43fob-nov91.jsonl; use `aw show 43fob-nov91`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/runner_shared.py inside run_review_sequence._fail_incomplete, an incomplete review sequence restores the plan status to to-review by calling re.sub(r"(?m)^- Status:.*$", "- Status: to-review", cur) and plan_file.write_text(...) directly, bypassing artifact_meta (22mik-mep48 / 91hud-fer47 missed this inner helper). Move this write onto artifact_meta (restore_legacy_snapshot or render_legacy_text / append) with a regression test before the metastore cutover (45mih-hop53).

## Summary

Move runner_shared._fail_incomplete status reset onto artifact_meta

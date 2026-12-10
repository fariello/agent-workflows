---
id: 31zen-nof97
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/31zen-nof97.jsonl; use `aw show 31zen-nof97`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Fix `reclaim_run_lanes` counting already-absent torn-down lanes as kept in `lanes_summary`

## Problem

In `agent_workflows/runner_shared.py::reclaim_run_lanes`, the run-end reclaim loop skips every lane whose `state` equals `worktree_lease.LANE_ABSENT` (lanes already torn down during item integration, such as after a verified mid-run split or normal execution). Because the loop skips those lanes with `lane.get("action")` left unset, the run-end summary calculation (`kept = sum(1 for lane in lanes if lane.get("action") != "reclaimed")`) counts every already-removed lane as kept.

Observed while running end-to-end `oc` and `agy` verified-split tests for IPD `52yaj-taw47`: after `integrate_verified_split_lane` removed the worktree and branch `aw/lane/11bab-cac11` cleanly (`git worktree list` showed only the main checkout and `git branch -a` showed only `main`), `state["lanes_summary"]` and the printed run summary still displayed `lanes: 0 removed, 1 kept (aw lanes list)`.

## Desired behavior

`agent_workflows/runner_shared.py::reclaim_run_lanes` must exclude `worktree_lease.LANE_ABSENT` lanes (already torn down before run-end) from the `kept` count in `state["lanes_summary"]`, or omit `state["lanes_summary"]` when no lanes remain to be reclaimed or kept at run end.

## Acceptance criteria

- When every lane allocated during a run is already torn down (`state == worktree_lease.LANE_ABSENT`) before `reclaim_run_lanes(..., mode="run-end")` runs, `state["lanes_summary"]` must not report any absent lane as `kept`.
- Existing behavior for lanes that are reclaimed at run end (`action == "reclaimed"`) and lanes genuinely preserved on disk (`action in ("preserved", "kept-by-operator", "kept-for-fix-it", "left-alone")`) must remain unchanged.
- Add a behavioral test exercising `reclaim_run_lanes` after an already-removed lane to verify the run-end summary count.

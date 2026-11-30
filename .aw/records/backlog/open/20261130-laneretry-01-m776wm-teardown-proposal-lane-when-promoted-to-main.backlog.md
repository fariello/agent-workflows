- Id: m776wm
- Status: open
- Set: laneretry
- Work-Kind: followup
- Priority: medium
- Summary: Tear down proposal-stopped lane when its only commits were already promoted to main
- Short-Description: Tear down proposal-stopped lane when its only commits were already promoted to main

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Tear down proposal-stopped lane when its only commits were already promoted to main

## Problem

When an isolated worker turn stops with an agent proposal (`awaiting-human-decision`), `agent_workflows/runner_shared.py::perform_coordinator_proposal_file` copies newly filed backlog files from the worker lane onto `main` in a new coordinator commit (for example commit `3a5c4aa78`, which copied `dvuelk` alongside proposal `xrpkdb`). Immediately afterward, `agent_workflows/runner_shared.py::execute_item_core` calls `lane_containment.record_lane_preserved` with `reason_codes=("agent-proposal-needs-human",)` unconditionally.

If the worker lane's only commits added those promoted backlog files (as measured on `run-20261129T225413Z-2465985`, where `aw/lane/5chdxb` held only commit `bde699d5e` adding `dvuelk`, byte-identical to the copy promoted onto `main` in `3a5c4aa78`):

1. Because the coordinator wrote a new commit with a different SHA rather than merging `bde699d5e`, `git merge-base --is-ancestor` reports `aw/lane/5chdxb` as unmerged.
2. While the plan remains in `.aw/records/plans/pending/` (including while a later attempt lane such as `aw/lane/5chdxb_attempt2` is running), `agent_workflows/attention.py` classifies the old lane as `attention.lane-stranded` (severity `error`) instead of `attention.lane-superseded` (`info`).
3. That false-positive `attention.lane-stranded` finding blocks `git push` through the `attention-gate` pre-push hook even though 100% of the lane's content is already on `main`.

Related sibling item: `mt3qxm` (`.aw/records/backlog/open/20261122-laneretry-01-mt3qxm-teardown-and-prune-superseded-lanes.backlog.md`) covers tearing down `LANE_SUPERSEDED` lanes after a plan reaches `executed/`, but does not cover a proposal-stopped lane whose only diff was already promoted to `main` before the plan executes.

```mermaid
flowchart TD
    A["Worker lane stops with agent proposal"] --> B["Coordinator promotes new backlog files to main"]
    B --> C{"Does lane hold any diff beyond promoted files?"}
    C -->|Yes| D["Preserve lane (agent-proposal-needs-human)"]
    C -->|No| E["Tear down worktree and delete branch cleanly"]
```

## Desired Outcome

1. After `perform_coordinator_proposal_file` commits promoted backlog files onto `main`, compare the worker lane's commits and working tree against its base commit minus the exact paths just promoted to `main`.
2. When the lane has no remaining committed changes, no uncommitted edits, and no uncollected submissions beyond the files just promoted to `main`, tear down the lane worktree and delete its branch cleanly (recording a teardown event) instead of preserving an empty-of-unique-work husk.
3. When the lane still holds any code, test, plan, or other changes not promoted to `main`, keep preserving the lane with `agent-proposal-needs-human` exactly as today.

## Acceptance Criteria

1. In an isolated-lane turn that files a backlog item inside the lane and then stops with an agent proposal (`awaiting-human-decision`) without modifying any other tracked files, `perform_coordinator_proposal_file` commits the promoted backlog item and proposal on `main`, and the driver tears down the lane worktree and deletes `aw/lane/<id6>`.
2. After that proposal stop, `aw attention --check` reports zero `attention.lane-stranded` findings for that lane and `aw lanes list` does not list a redundant unmerged husk.
3. In an isolated-lane turn that modifies non-promoted files (such as source code or tests) before stopping with an agent proposal, the driver still preserves the lane with `agent-proposal-needs-human` so no work is lost.
4. Automated tests cover both the promoted-only teardown path and the non-empty preservation path.

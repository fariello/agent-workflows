- Id: o61s2a
- Status: open
- Set: o61s2a
- Work-Kind: feature
- Priority: medium
- Summary: Support verified mid-run IPD split integration instead of fail-verify lane stranding
- Short-Description: Support verified mid-run IPD split integration instead of fail-verify lane stranding

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-28 created (aw backlog): Support verified mid-run IPD split integration instead of fail-verify lane stranding

## Problem

When an Implementation Plan Document (IPD) executes under `aw oc run` or `aw agy run`, the executor can pause on a gating question and receive a human answer instructing it to split the work into prerequisite child plans before finishing the original IPD.

In `run-20261128T034644Z-479405`, IPD `x1mmdp` paused on gating question `06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split`, and the operator answered `Option 3` (author prerequisite child plans ahead of `x1mmdp`). The resumed executor authored and committed four review-ready (`to-review`) prerequisite plans (`0lt393`, `pxg4li`, `rvwuqc`, `goesob`), five backlog items (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`, `dx2zh7`), and dependency updates to `x1mmdp` and orchestrator `63ib9r` on branch `aw/lane/x1mmdp`. The executor reported `disposition: "blocked"` because `x1mmdp` itself was intentionally not executed yet.

The verifier audited all three commits on `aw/lane/x1mmdp` and confirmed that `aw ipd lint`, `aw backlog check`, `aw attention --check`, `tests/test_metastore_cutover_code_patch.py`, and `aw suite` all passed. Because `x1mmdp` could not be finalized, the verifier returned `verdict: "BLOCKED"`. In `agent_workflows/runner_shared.py::reconcile_disposition` and the integration gate (`agent_workflows/runner_shared.py::INTEGRATION_REFUSED_VERIFIER_DECLINED`), both `agent_workflows/agy_runipd.py` and `agent_workflows/oc_runipd.py` treat every non-`VERIFIED` verdict on an `execute` turn as a failure. As a result, the runner:

1. Scored the turn as `fail-verify` even though the executor followed the operator's answer accurately.
2. Refused to integrate the verified split commits onto `main`.
3. Left branch `aw/lane/x1mmdp` and worktree `.aw/worktrees/x1mmdp` stranded on disk, triggering an `attention.lane-stranded` finding until the operator rebased and merged the branch by hand.

## Desired behavior

```mermaid
flowchart TD
    A["Execute turn resumes after human split answer"] --> B["Executor commits prerequisite plans and dependency updates on lane"]
    B --> C["Verifier audits split artifacts and original IPD state"]
    C --> D{"Human split authorized, artifacts valid, and original IPD still pending?"}
    D -->|Yes| E["Verifier emits verified-split verdict"]
    E --> F["Runner integrates lane onto main without finalizing original IPD"]
    F --> G["Runner records non-failure split status and removes lane worktree"]
    D -->|No| H["Runner fails closed as fail-verify and preserves lane"]
```

When an operator explicitly answers a gating question with an instruction to split an executing IPD into prerequisite plans, the runner must support a fail-closed verified-split outcome distinct from generic `BLOCKED` and `fail-verify`.

1. The executor commits the new prerequisite plans, related backlog or orchestrator updates, and updated `Item-Dependencies` on the original IPD on its lane branch, leaving the original IPD in `pending/` and unfinalized.
2. The verifier independently checks that a recorded human answer authorized the split, that all committed split artifacts conform to repository checks, and that the original IPD remains unfinalized in `pending/` with its new prerequisite dependencies wired.
3. On that verified-split verdict, the runner integrates the lane branch onto `main` under the repository integration lock, does not finalize or transition the original IPD to `executed`, removes the lane worktree and branch, and records a non-failure split outcome in run state and `aw runs` output.
4. Any dependent item in the current queue that depends on the split IPD remains dependency-blocked for the rest of the run, because the original IPD is not yet `executed`.
5. Any `BLOCKED` turn that lacks a human split authorization or fails artifact validation must continue to fail closed as `fail-verify` with no merge and a preserved lane.

## Acceptance criteria

- `agent_workflows/runner_shared.py` must define an explicit, fail-closed verifier verdict token and runner disposition for a verified mid-run split (exact token names to be chosen in the governing spec or plan) separate from `VERIFIED`, `BLOCKED`, and `fail-verify`.
- Both `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` must gate verified-split integration on all of the following conditions:
  - A recorded human answer exists for a gating question on the item in the current run.
  - The verifier emits the verified-split verdict after confirming that `aw ipd lint`, `aw backlog check`, `aw attention --check`, and the integration test gate pass on the lane.
  - The original IPD remains in `.aw/records/plans/pending/` (not finalized and not moved to `executed/`) and declares the newly authored prerequisite plan IDs in `Item-Dependencies`.
- When all gate conditions hold, the runner must integrate the lane branch onto `main` under `aw integration-lock`, must not finalize the original IPD, must remove the lane worktree and branch so `aw attention --check` reports zero `attention.lane-stranded` findings, and must report a non-failure split outcome in `aw runs` and dashboard summaries.
- When any gate condition fails (for example missing human answer, invalid split plan, failing check, or an ordinary `BLOCKED` verdict), the runner must refuse integration (`fail-verify`) and preserve the lane branch without merging.
- Behavioral tests must exercise both `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` on:
  - A human-authorized mid-run split that passes verification, asserting that the split commits land on `main`, the original IPD remains pending and unfinalized, the lane worktree is removed, and the run records the non-failure split status.
  - An unauthorized or failing `BLOCKED` turn, asserting that integration is refused, the turn records `fail-verify`, `main` is unchanged, and the lane is preserved.

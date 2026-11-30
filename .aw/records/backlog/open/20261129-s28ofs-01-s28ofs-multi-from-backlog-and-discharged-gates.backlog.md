- Id: s28ofs
- Status: open
- Set: s28ofs
- Work-Kind: feature
- Priority: medium
- Summary: Support multiple From-Backlog carriers on one plan and surface or resolve discharged artifact gates
- Short-Description: Support multiple From-Backlog carriers on one plan and surface or resolve discharged artifact gates

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Support multiple From-Backlog carriers on one plan and surface or resolve discharged artifact gates

## Problem

A single implementation plan (IPD) often resolves multiple backlog items in one pass. Today, the plan metadata field `- From-Backlog:` carries only one six-character identifier (`id6`).

When an author creates one plan that fixes several backlog items (as observed with executed plan `3ekfua`, which fixed `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, and `1aoth6`), only one item can be linked through `- From-Backlog:` and graduated. The remaining items are parked in `.aw/records/backlog/blocked/` with `- Gate-Kind: artifact` and `- Gate-Ref: <plan-id6>`.

When the plan finishes executing:

1. The runner's backlog-close path (`agent_workflows/runner_shared.py::process_backlog_close`) closes only the single item named in `- From-Backlog:`.
2. The remaining sibling items stay in `blocked/` even though their `Gate-Ref` target is already `executed`.
3. `aw attention` (`agent_workflows/attention.py`) renders each item's static on-disk `- Status: blocked` with `[gate artifact: <id6>]` and gives no indication that the referenced artifact has already reached a terminal done state. Only `aw check` (`agent_workflows/check_engine.py::check_gate_ref_discharged`) detects the discharged gate.

```mermaid
flowchart TD
    A[One plan fixes N backlog items] --> B{Linked via From-Backlog?}
    B -->|1 primary item| C[Runner auto-closes item to done when plan executes]
    B -->|N-1 sibling items| D[Parked as blocked with Gate-Ref: plan-id6]
    D --> E[Plan reaches executed]
    E --> F[Items remain blocked on disk and in aw attention]
```

## Desired Outcome

1. **Multi-item `- From-Backlog:` support:** Allow `- From-Backlog:` on a plan (and its companion metadata log) to hold a comma-separated list of backlog `id6` values so every backlog item fixed by that plan can graduate to it and be evaluated by `process_backlog_close` when the plan executes.
2. **Discharged artifact gate visibility in `aw attention`:** When a `blocked` backlog item (or `deferred` specification) carries `- Gate-Kind: artifact` and its `- Gate-Ref:` target is already in a terminal done state (`executed`, `implemented`, or `done`), `aw attention` must surface that the gate is discharged (for example, marking the gate discharged or offering an explicit unblock/close remediation) rather than displaying it identically to an active blocker.
3. **Runner or tooling follow-up (design decision):** Decide during specification or plan design whether the runner should auto-unblock (`blocked -> open`) or only report discharged `Gate-Ref` backlog items when a referenced plan executes, preserving the rule that `blocked` items require explicit evidence before transitioning to `done`.

## Acceptance Criteria

1. A plan carrying two or more `id6` values in `- From-Backlog:` passes `aw ipd lint`, `aw check`, and `aw attention --check`.
2. Executing a plan with multiple `- From-Backlog:` entries closes every graduated backlog carrier whose carriers are all `executed`, and leaves any carrier with unexecuted sibling plans open with the existing `waiting-on-carriers` reason.
3. When a `blocked` backlog item has `- Gate-Kind: artifact` pointing to an `executed` plan, `aw attention` distinguishes it from an active blocker (and names the discharged target) without mutating repository files.
4. Behavioral tests cover multi-ID `- From-Backlog:` parsing, linting, runner close evaluation, and discharged artifact gate rendering in `aw attention`.

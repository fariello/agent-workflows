---
id: 39fak-nib51
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/39fak-nib51.jsonl; use `aw show 39fak-nib51`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Suggest and explain --retry-incomplete when resuming a run with only failed or blocked items left

## Problem

Observed during `run-20261201T041846Z-3200633` after `claude-opus-5-5-high` hit a 429 third-party quota limit (`fail-gate` on `58vom-qon62`, cascading `fail-depend` on `14quz-rur79`, 0 `queued`/`not-run` items remaining):

1. `agent_workflows/runner_shared.py::render_continuation_hint` prints `To resume this run: <cmd> resume --repo <repo> <run_id>` unconditionally whenever `not all_success`, omitting `--retry-incomplete` even when every remaining non-success item is already in a terminal failed or blocked state (`fail-gate`, `fail-depend`, `failed`, `blocked`, etc.).
2. When the maintainer ran that exact suggested command while switching models/hosts (`aw agy run resume <run_id> --model gemini-4-neon-high` and `aw oc run resume <run_id>`), `resume` printed `resume switch: ...`, found 0 queued/not-run items, did no work, exited with the prior FAILED summary, and printed the same non-working `resume` command again with zero explanation that `--retry-incomplete` is required to retry failed or blocked items.

```mermaid
flowchart TD
    A["Run finishes or operator runs resume"] --> B{"Any queued or not-run items?"}
    B -->|Yes| C["Bare resume dispatches remaining queued items"]
    B -->|No| D{"Any failed, blocked, or incomplete items?"}
    D -->|No| E["All succeeded: print aw runs summary hint"]
    D -->|Yes| F["Hint includes --retry-incomplete; bare resume prints explicit notice naming --retry-incomplete"]
```

## Desired Outcome

1. In `agent_workflows/runner_shared.py::render_continuation_hint`, when `not all_success` and zero `queued`/`not-run` items remain while one or more failed, blocked, or incomplete items remain, include `--retry-incomplete` in the printed resume command (and label it clearly, for example `To retry failed or blocked items in this run: <cmd> resume --retry-incomplete --repo <repo> <run_id>`).
2. In both `aw agy run resume` and `aw oc run resume`, when `--retry-incomplete` is NOT passed and the queue contains zero runnable (`queued`/`not-run`) items alongside one or more failed, blocked, or incomplete items, print a clear, visible notice explaining that bare `resume` does not re-queue failed/blocked items and naming the exact `--retry-incomplete` command (including any `--model` override the user just passed).
3. Keep existing behavior unchanged when `queued`/`not-run` items exist (bare `resume` hint and dispatch) or when all items succeeded (`aw runs <run_id>` inspect hint).

## Acceptance Criteria

1. `render_continuation_hint` on a run state with 0 `queued`/`not-run` items and `fail-gate`/`fail-depend` items emits a resume command containing `--retry-incomplete` for both `agy` and `oc` host labels.
2. `render_continuation_hint` on a run state with remaining `queued` or `not-run` items keeps omitting `--retry-incomplete`, and on an all-success run keeps emitting `aw runs <run_id>`.
3. Invoking `resume` without `--retry-incomplete` on a run whose only unfinished items are `fail-gate`/`fail-depend` emits a clear notice stating that 0 queued items remain, naming the count of failed/blocked items skipped, and telling the operator to re-run with `--retry-incomplete`.
4. Behavioral tests in `tests/` cover both `render_continuation_hint` branches and the no-op `resume` notice on both hosts.

## Timing Constraint

Do not implement until `metastore` cutover plan `45mih-hop53` has landed on `main` (avoid churn against `.aw/system/cutover/metastore-code.cutover.patch`).

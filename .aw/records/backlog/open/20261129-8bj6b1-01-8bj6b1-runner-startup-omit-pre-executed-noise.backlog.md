- Id: 8bj6b1
- Status: open
- Set: 8bj6b1
- Work-Kind: bug
- Priority: medium
- Summary: Filter pre-executed skip items from runner startup prompts, announcements, and status table
- Short-Description: Filter pre-executed skip items from runner startup prompts, announcements, and status table
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Filter pre-executed skip items from runner startup prompts, announcements, and status table

## Problem

Running `aw agy run <set>` or `aw oc run <set>` on a large plan set whose earlier plans are already executed prints hundreds of lines of terminal noise for items that cannot run. In run `run-20261130T043438Z-3007337` (`aw agy run metastore`), the set contained 253 plans, of which 242 were already executed and only 11 could run. Startup printed 542 lines across four terminal outputs before dispatching item `01/11` (`5chdxb`):

1. **Spec-edit acknowledgement prompt** (`agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate` calling `agent_workflows/runner_shared.py::spec_impacts_for_queue`): prompted the operator to confirm specification edits for 6 already-executed plans (`7ehv8l`, `clors0`, `6oi2nu`, `9qhtrc`, `jq82as`, `cdglt1`) alongside the 1 runnable plan (`cxxmyv`).
2. **Run-order announcement and reorder warning** (`agent_workflows/runner_shared.py::announce_run_order` calling `agent_workflows/render_stream.py::format_run_order_announcement`): printed `Run order (253 item(s))` and roughly 240 bullet lines explaining dependency order among already-executed items.
3. **Specification-changes announcement** (`agent_workflows/runner_shared.py::announce_run_order` calling `agent_workflows/runner_shared.py::spec_impacts_for_queue` and `agent_workflows/render_stream.py::format_spec_impact_announcement`): repeated the same 6 already-executed plans as `SPEC CHANGES: 7 queued plan(s) declare edits to 9 specification file(s)`.
4. **Startup queue table** (`agent_workflows/runner_shared.py::print_status`, invoked by `agent_workflows/agy_runipd.py` and `agent_workflows/oc_runipd.py`): printed all 253 rows, including 242 `executed` rows that will be skipped.

Commit `64ec9a016` added `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item` to omit pre-executed skip items from end-of-run summaries, but it did not apply the same filter to startup prompts, announcements, or the startup queue table.

## Desired behavior

At run startup on both hosts (`aw agy run` and `aw oc run`), durable run state (`state.json` and `events.jsonl`) must continue to record the full queue and rationale for auditability, while interactive terminal output must display only items that can actually execute in the run (plus a concise summary count of omitted pre-executed items).

```mermaid
flowchart TD
    Q["Frozen run queue"] --> L["Write full queue and rationale to durable run logs"]
    Q --> S{"Pre-executed skip item?"}
    S -->|Yes| C["Count as omitted pre-executed item"]
    S -->|No| T["Include in startup spec gate, order warning, SPEC CHANGES, and queue table"]
    C --> N["Print one-line omitted count on terminal"]
```

## Acceptance criteria

1. `agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate` and `agent_workflows/runner_shared.py::spec_impacts_for_queue` must exclude items matching `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item` from the interactive spec-edit prompt and from the `SPEC CHANGES:` announcement, so the operator is prompted only for runnable plans that declare specification edits.
2. `agent_workflows/render_stream.py::format_run_order_announcement` (via `agent_workflows/runner_shared.py::announce_run_order`) must display only runnable items in the terminal run-order line and reorder rationale, while recording the full rationale in durable run state (`state.json` / `events.jsonl`).
3. `agent_workflows/runner_shared.py::print_status` must omit pre-executed skip rows from the terminal startup queue table by default and print a one-line summary count of omitted already-executed items when any were omitted.
4. Both `aw agy run` and `aw oc run` must share this behavior through `agent_workflows/runner_shared.py` and `agent_workflows/render_stream.py`, verified by behavioral tests asserting terminal output and durable log contents on a mixed queue of pre-executed and runnable items.

## Timing constraint

Do not implement or merge a code fix for this item until the `metastore` cutover (`cxxmyv`) lands on `main`, to avoid introducing further drift against `.aw/system/cutover/metastore-code.cutover.patch`.

- Id: puc0f1
- Status: open
- Set: puc0f1
- Work-Kind: feature
- Priority: low
- Summary: Show skipped item count (↷ N skip) in runner statusline tally badge
- Short-Description: Show skipped item count (↷ N skip) in runner statusline tally badge

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 created (aw backlog): Show skipped item count (↷ N skip) in runner statusline tally badge

## Problem

`agent_workflows/render_stream.py::format_tally_badge` and `compute_queue_tally_detailed` display only finished `ok`, `fail`, and (when nonzero) `dep` counts in the runner statusline bottom border (for example `[✓ 0 ok · ✗ 0 fail]`). When a run skips one or more non-executed items (as observed in `run-20261201T024545Z-3079830` when `aw agy run o97nzp` resolved to already-graduated backlog item `o97nzp` and skipped it), the tally badge still renders `[✓ 0 ok · ✗ 0 fail]`, which looks confusing because no outcome accounts for the skipped item.

## Desired Outcome

1. Extend `agent_workflows/render_stream.py::format_tally_badge` (and its callers / queue tally helper) to accept an optional `skipped: int = 0` count and render `· ↷ {skipped} skip` in Unicode mode (or `, {skipped} skip` in ASCII mode) only when `skipped > 0`, matching the conditional display pattern already used for `⊘ {dep_blocked} dep`.
2. Do NOT add an in-flight / running count (`▶ N run`) to the badge; only add the skipped count.
3. Count items skipped during the run (`action == "skip"` where `initial_status != "executed"`, plus unattempted `reviewed` items held awaiting approval when `action != "review"`), while excluding already-executed historical items (`initial_status == "executed"`) so large sets with pre-executed items do not inflate the skip count.
4. Keep the existing `ok`, `fail`, and `dep` badge output unchanged when `skipped == 0`.

## Acceptance Criteria

1. `format_tally_badge(0, 0, skipped=1, use_unicode=True, color=False)` returns `[✓ 0 ok · ✗ 0 fail · ↷ 1 skip]`, and `use_unicode=False` returns `[0 ok, 0 fail, 1 skip]`.
2. `format_tally_badge(2, 0, skipped=0, use_unicode=True, color=False)` omits the skip segment and returns `[✓ 2 ok · ✗ 0 fail]`.
3. A queue containing a single skipped non-executed item (such as an already-graduated backlog item with `action == "skip"`) produces `skipped == 1`, while pre-executed items (`initial_status == "executed"`) do not increment `skipped`.
4. Behavioral tests in `tests/` exercise both the badge formatting (Unicode, ASCII, colored, and `skipped == 0` vs `skipped > 0`) and queue tally computation.

## Timing Constraint

Do not implement until `metastore` cutover plan `cxxmyv` has landed on `main` (avoid churn against `.aw/system/cutover/metastore-code.cutover.patch`).

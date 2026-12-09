---
id: 72dem-qic85
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/72dem-qic85.jsonl; use `aw show 72dem-qic85`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Filter pre-executed skip items from runner startup output

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Filter pre-executed skip items from runner startup prompts, announcements, and queue tables on all runner hosts (`aw agy run`, `aw oc run`, `aw codex run`, and `aw kiro run`) while keeping durable run state (`state.json` and `events.jsonl`) complete for auditability. This Implementation Plan Document (IPD) graduates backlog item `59rof-sey41` (`.aw/records/backlog/open/20261129-filterpreexec-01-59rof-sey41-runner-startup-omit-pre-executed-noise.backlog.md`) by extending the shared `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item` filter introduced in commit `64ec9a016` from run-end summaries to all four run-startup surfaces.

```mermaid
flowchart TD
    Q["Frozen run queue in state.json"] --> D["Record full queue and full run_order rationale in state.json and events.jsonl"]
    Q --> F{"Matches is_pre_executed_skip_item?"}
    F -->|Yes| O["Omit from terminal startup surfaces and increment omitted count"]
    F -->|No| R["Include in active startup surfaces"]
    R --> G["enforce_spec_edit_ack_gate and spec_impacts_for_queue"]
    R --> A["format_run_order_announcement via announce_run_order"]
    R --> S["format_spec_impact_announcement via announce_run_order"]
    R --> T["format_slated_artifacts_table and print_status"]
    O --> C["Emit concise one-line omitted count on terminal"]
    C --> A
    C --> T
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Filter pre-executed skip items from startup spec gates and announcements

- [ ] E-01 Update `agent_workflows/runner_shared.py::spec_impacts_for_queue`, `agent_workflows/runner_shared.py::queue_with_plan_paths`, and `agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate` to exclude queue entries matching `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item`.
  - Depends on: none
  - Expected outcome:
    1. `agent_workflows/runner_shared.py::spec_impacts_for_queue` skips any queue item for which `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item(item)` returns `True`, while continuing to include minimal item dictionaries that omit `status`/`action`/`initial_status` keys (preserving existing callers such as `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue`).
    2. `agent_workflows/runner_shared.py::queue_with_plan_paths` preserves skip-classification keys (`status`, `initial_status`, `action`, `attempts`) when present on the input queue item so downstream `spec_impacts_for_queue` calls in both `enforce_spec_edit_ack_gate` and `announce_run_order` observe the true skip state.
    3. `agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate` filters out items matching `is_pre_executed_skip_item(item)` before the fail-closed unreadable-plan check, before impact computation, and before exception-refusal recording. When only pre-executed skip items declare `.spec.md` edits, the gate emits `proceed: True` with `declared: []` and neither prompts interactively on a terminal (TTY) nor refuses unattended runs. When both pre-executed skip items and runnable items declare `.spec.md` edits, only the runnable items appear in `decision.impacts`, the prompt text, the `spec-edit-ack-gate` event, and any unattended refusal.
  - Execution state: pending

- [ ] E-02 Extend `agent_workflows/render_stream.py::format_run_order_announcement` with an optional keyword parameter `omitted_ids: Collection[str] | None = None` that omits those artifact IDs from terminal run-order output and reorder rationale while reporting a concise omitted count.
  - Depends on: none
  - Expected outcome:
    1. When `omitted_ids` is `None` or empty, `format_run_order_announcement` preserves its exact existing output for every input.
    2. When `omitted_ids` is non-empty, `format_run_order_announcement` removes IDs in `omitted_ids` from the displayed `executed` and `requested` sequences, computes `omitted_count` as the count of omitted items present in the rationale, and renders `Run order (<N> item(s)): <seq>` (or `Run order (0 item(s)): (none)` when zero visible items remain) followed by one dim summary line stating `  Omitted <omitted_count> already-executed item(s) from display.` when `omitted_count > 0`.
    3. Reorder detection for terminal display compares the filtered `visible_requested` and `visible_executed` lists so reordering strictly among omitted pre-executed items does not print `WARNING: the execution order DIFFERS`.
    4. When `visible_requested != visible_executed`, the warning block prints only visible items in the requested and execution order lines and emits bullet cause lines only for visible items whose visible index changed and that carry a cause in `rationale["causes"]`.
  - Execution state: pending

- [ ] E-03 Wire pre-executed skip filtering into `agent_workflows/runner_shared.py::announce_run_order`, `agent_workflows/runner_shared.py::format_slated_artifacts_table`, and `agent_workflows/runner_shared.py::print_status` while preserving full durable run state.
  - Depends on: E-01, E-02
  - Expected outcome:
    1. `agent_workflows/runner_shared.py::announce_run_order` computes `omitted_ids` for items matching `is_pre_executed_skip_item(item)` in `state.get("queue", [])` and passes `omitted_ids=omitted_ids or None` to `format_run_order_announcement`. `announce_run_order` continues to write the complete, unfiltered `rationale` (`requested`, `executed`, `reordered`, `causes`, `request_kind`) to `events.jsonl` and continues to return the complete, unfiltered `rationale` without mutating `state["run_order"]`.
    2. `announce_run_order`'s `SPEC CHANGES:` announcement uses `queue_with_plan_paths` and `spec_impacts_for_queue` from E-01 so only runnable plans declaring `.spec.md` edits appear on stdout (and no `SPEC CHANGES:` block prints when only pre-executed skip plans declare `.spec.md` edits).
    3. `agent_workflows/runner_shared.py::format_slated_artifacts_table` accepts optional `include_skipped: bool = False`, omits queue items matching `is_pre_executed_skip_item(q_item)` by default, and prints one concise summary line reporting the omitted count when any items were omitted (`Omitted <N> already-executed item(s).` after the table when runnable items exist, or `Omitted <N> already-executed item(s); no runnable items in queue.` when every queued item was omitted). Passing `include_skipped=True` retains all rows.
    4. `agent_workflows/runner_shared.py::print_status` accepts optional `include_skipped: bool = False` and passes it to `render_stream.render_run_summary_table(..., include_skipped=include_skipped)`, preserving default omission of pre-executed skip rows and the omitted-count summary line in `Progress:` across all host `print_status` wrappers (`agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) without changing host wrapper signatures.
  - Execution state: pending

### Task group 2: Behavioral tests and full-suite regression verification

- [ ] E-04 Add behavioral tests in `tests/test_runner_startup_omit_pre_executed.py` covering all four startup surfaces and durable run logs across both `agent_workflows.runners.agy` (`aw agy run`) and `agent_workflows.runners.oc` (`aw oc run`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    1. Tests verify `spec_impacts_for_queue` and `enforce_spec_edit_ack_gate` on queues containing pre-executed skip plans and runnable plans that declare `.spec.md` edits: pre-executed-only spec edits neither prompt interactively nor refuse unattended; mixed queues prompt and refuse only for runnable plans; an unreadable or missing pre-executed plan file does not trigger the fail-closed unreadable-plan refusal while an unreadable runnable plan still refuses.
    2. Tests verify `format_run_order_announcement` and `announce_run_order` on mixed queues (including pre-executed-only reorders, runnable reorders, and all-pre-executed queues): stdout lists only runnable items, runnable reorder causes, and the omitted count line, while `state.json` and `events.jsonl` retain the complete unfiltered `requested`, `executed`, `reordered`, and `causes` records.
    3. Tests verify `announce_run_order` `SPEC CHANGES:` output omits pre-executed plans and prints nothing when only pre-executed plans declare `.spec.md` edits.
    4. Tests verify `format_slated_artifacts_table` and both `agent_workflows.runners.agy::print_status` and `agent_workflows.runners.oc::print_status` omit pre-executed skip rows by default, print the omitted count, and include omitted rows when `include_skipped=True` is passed.
    5. Tests run both `agent_workflows.runners.agy::initialize_run` and `agent_workflows.runners.oc::initialize_run` (with `--prepare-only` on a fixture repository containing already-executed plans and approved runnable plans, including declared `.spec.md` edits) and assert that terminal startup output excludes pre-executed skip rows while `state.json` and `events.jsonl` retain the full queue and rationale.
  - Execution state: pending

- [ ] E-05 Run targeted regression test suites and the full repository test suite and capture passing evidence.
  - Depends on: E-04
  - Expected outcome: All targeted suites (`tests/test_runner_startup_omit_pre_executed.py`, `tests/test_spec_edit_ack_gate.py`, `tests/test_runner_shared_restored_behavior.py`, `tests/test_run_summary_table.py`, `tests/test_runner_shared.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`) and the full bare `python3 -m pytest` suite pass with exit code 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Shared runner architecture**: All four host runner drivers live under `agent_workflows/runners/` (`agy.py`, `oc.py`, `codex.py`, `kiro.py`), replacing the earlier top-level `agy_runipd.py` and `oc_runipd.py` module paths cited when backlog item `59rof-sey41` was created. All four hosts invoke `agent_workflows/runner_shared.py::initialize_run_core`, re-export and call `agent_workflows/runner_shared.py::announce_run_order`, and wrap `agent_workflows/runner_shared.py::print_status` in a one-line host-labeled function (`driver_label="antigravity" | "opencode" | "codex" | "kiro"`). Fixing the shared modules reaches every host automatically and preserves byte-identical delegation pinned by `tests/test_runner_shared.py::PrintStatusRenderingTests`.
- **Authoritative pre-executed skip predicate**: Commit `64ec9a016` established `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item` as the single predicate for a queue entry that arrived already `executed` with zero `attempts` and either `action == "skip"` or `initial_status == "executed"`. Entries frozen as `reviewed` awaiting approval (`status == "reviewed"`) return `False` and remain visible.
- **Pure renderers in `render_stream.py`**: `agent_workflows/render_stream.py::format_run_order_announcement` and `agent_workflows/render_stream.py::render_run_summary_table` build and return strings without printing and without importing `runner_shared` at module import time.
- **Timing constraint already satisfied**: Backlog item `59rof-sey41` required waiting until the `metastore` cutover (`45mih-hop53`) landed on `main`. `aw show 45mih-hop53 --history` confirms `45mih-hop53` transitioned to `executed` on 2026-12-04 (cutover commit `5079765c0`). Declaring `- Item-Dependencies: executed:45mih-hop53` records this prerequisite explicitly as already satisfied.
- **Test execution rules**: Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Tests must assert observable behavior and outputs, never inspect source code via Abstract Syntax Tree (AST), regex, or `inspect`.
- **Commit discipline**: Commit via `aw commit <plan> -- <paths>` inside the isolated worktree.

## Findings

| ID | Surface | Current implementation defect | Impact observed in `run-20261130T043438Z-3007337` (`aw agy run metastore`) |
| --- | --- | --- | --- |
| F-01 | `runner_shared.spec_impacts_for_queue` + `queue_with_plan_paths` + `enforce_spec_edit_ack_gate` | `enforce_spec_edit_ack_gate` scans every IPD in `state["queue"]`, `queue_with_plan_paths` drops `status`/`initial_status`/`action`/`attempts`, and `spec_impacts_for_queue` never checks `is_pre_executed_skip_item`. | Prompted operator to acknowledge `.spec.md` edits for 6 already-executed plans alongside 1 runnable plan; also causes fail-closed unreadable-plan refusals if an already-executed plan was archived. |
| F-02 | `runner_shared.announce_run_order` -> `render_stream.format_run_order_announcement` | `announce_run_order` passes the unfiltered `rationale` to `format_run_order_announcement`, which has no omitted-ID filter. | Printed `Run order (253 item(s))`, a reorder warning across all 253 IDs, and roughly 240 bullet lines of causes for already-executed items. |
| F-03 | `runner_shared.announce_run_order` -> `spec_impacts_for_queue` -> `render_stream.format_spec_impact_announcement` | Same root cause as F-01: `queue_with_plan_paths` strips skip fields and `spec_impacts_for_queue` does not exclude `is_pre_executed_skip_item`. | Printed `SPEC CHANGES: 7 queued plan(s) declare edits to 9 specification file(s)` including 6 already-executed plans. |
| F-04 | `runner_shared.format_slated_artifacts_table` (called inside `announce_run_order`) | Iterates every `q_item` in `state.get("queue", [])` and renders all rows via `attention.render_table(..., show_all=True)` with no skip filter. | Printed all 253 queue rows (including 242 `executed` rows) on stdout before dispatching item `01/11` in every live run. |
| F-05 | `runner_shared.print_status` -> `render_stream.render_run_summary_table` | `render_run_summary_table` already omits `is_pre_executed_skip_item` rows by default (`include_skipped: bool = False`, added in commit `64ec9a016`) and reports `{N} already executed skipped` in its `Progress:` line, but `print_status` does not expose `include_skipped` and lacks dedicated startup behavioral tests across both `agy` and `oc` on mixed pre-executed queues. | Verified as the `--prepare-only` / `status` queue table surface; wiring `include_skipped: bool = False` through `print_status` and testing both `print_status` and `format_slated_artifacts_table` closes both startup table surfaces completely. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/runner_shared.py` (`spec_impacts_for_queue`, `queue_with_plan_paths`, `enforce_spec_edit_ack_gate`)**:
   - In `spec_impacts_for_queue`: import `run_selection_policy as _rsp` and `continue` when `_rsp.is_pre_executed_skip_item(item)` is `True`.
   - In `queue_with_plan_paths`: include `"status"`, `"initial_status"`, `"action"`, and `"attempts"` in the returned dict whenever those keys exist on the source `item`.
   - In `enforce_spec_edit_ack_gate`: compute `active_queue = [item for item in queue if not _rsp.is_pre_executed_skip_item(item)]` once at entry, run the unreadable-plan check, `queue_with_plan_paths`, `spec_impacts_for_queue`, and exception refusal recording over `active_queue` only. Keep `state["queue"]` untouched.
2. **`agent_workflows/render_stream.py` (`format_run_order_announcement`)**:
   - Add keyword-only parameter `omitted_ids: Collection[str] | None = None`.
   - When `omitted_ids` is non-empty, filter `requested` and `executed` to visible IDs not in `omitted_set`, compute `omitted_count` from the rationale's items in `omitted_set`, emit `Run order (<len(visible_executed)> item(s)): <seq>` (or `(none)` when empty) plus `  Omitted <omitted_count> already-executed item(s) from display.` when `omitted_count > 0`, compute `visible_reordered = (visible_requested != visible_executed)`, and emit warning lines and bullet causes only for visible items whose visible index changed.
   - When `omitted_ids` is `None` or empty, keep behavior unchanged.
3. **`agent_workflows/runner_shared.py` (`announce_run_order`, `format_slated_artifacts_table`, `print_status`)**:
   - In `announce_run_order`: compute `omitted_ids = {str(it.get("id6")) for it in state.get("queue", []) if _rsp.is_pre_executed_skip_item(it) and it.get("id6")}` and pass `omitted_ids=omitted_ids or None` to `format_run_order_announcement`. Do not alter `state["run_order"]`, the `run-order` JSON Lines (JSONL) event written to `events.jsonl`, or the returned `rationale` dict.
   - In `format_slated_artifacts_table`: add keyword-only parameter `include_skipped: bool = False`, skip items matching `_rsp.is_pre_executed_skip_item(q_item)` while counting `omitted_executed` when `not include_skipped`, append `Omitted <omitted_executed> already-executed item(s).\n` after the rendered table when `omitted_executed > 0` and runnable items exist, and return `Omitted <omitted_executed> already-executed item(s); no runnable items in queue.\n` when `items` is empty and `omitted_executed > 0`.
   - In `print_status`: add keyword-only parameter `include_skipped: bool = False` and pass `include_skipped=include_skipped` to `render_run_summary_table`.
4. **`tests/test_runner_startup_omit_pre_executed.py`**:
   - Add deterministic, behavioral tests covering every surface above in isolation and end-to-end across both `agent_workflows.runners.agy` and `agent_workflows.runners.oc`, verifying both terminal output and durable `state.json` / `events.jsonl` contents.

## Deferred / out of scope (with reason)

- **Adding a command-line interface (CLI) flag (such as `--show-skipped`) to `aw agy run` / `aw oc run` / `status`**: Out of scope for backlog item `59rof-sey41`, which requests omitting pre-executed skip items by default with a concise omitted count while keeping durable run logs complete. Exposing `include_skipped: bool = False` on `format_slated_artifacts_table` and `print_status` keeps programmatic opt-in available if a future CLI flag is requested.
- **Modifying `agent_workflows/runners/*.py` host modules**: Unnecessary because all four host modules (`agy.py`, `oc.py`, `codex.py`, `kiro.py`) already delegate startup gating, announcements, and `print_status` directly to `agent_workflows/runner_shared.py`.
- **Changing `is_pre_executed_skip_item` semantics for non-executed skipped statuses (such as `reviewed` awaiting human approval)**: Out of scope; `reviewed` items require human action and must stay visible at startup.

## Scope check

- Over-scope: none. Declared scope is strictly limited to `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, and the new behavioral test file `tests/test_runner_startup_omit_pre_executed.py`.
- Under-scope: none. Both startup queue tables (`format_slated_artifacts_table` during live run startup and `print_status` during `--prepare-only`/`status`), both spec-edit surfaces (`enforce_spec_edit_ack_gate` and `format_spec_impact_announcement` via `spec_impacts_for_queue`/`queue_with_plan_paths`), and the run-order announcement (`announce_run_order` -> `format_run_order_announcement`) are covered, and all four host runners inherit the changes through the shared modules.

## Required tests / validation

- Targeted regression suites:
  ```sh
  python3 -m pytest tests/test_runner_startup_omit_pre_executed.py tests/test_spec_edit_ack_gate.py tests/test_runner_shared_restored_behavior.py tests/test_run_summary_table.py tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py
  ```
- Full repository test suite:
  ```sh
  python3 -m pytest
  ```

## Spec / documentation sync

N/A - no specification or user-facing documentation file defines the exact line-by-line format of runner startup announcements or mandates listing already-executed items in terminal startup output; durable auditability requirements for `state.json` and `events.jsonl` remain fully preserved.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the `git diff -- agent_workflows/runner_shared.py` hunks for `spec_impacts_for_queue`, `queue_with_plan_paths`, and `enforce_spec_edit_ack_gate`, plus the pasted `python3 -m pytest tests/test_spec_edit_ack_gate.py tests/test_runner_shared_restored_behavior.py tests/test_runner_startup_omit_pre_executed.py` command and passing summary showing pre-executed skip items are excluded from spec-edit gating and impact collection while existing tests remain green.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste the `git diff -- agent_workflows/render_stream.py` hunk for `format_run_order_announcement`, plus the pasted `python3 -m pytest tests/test_runner_startup_omit_pre_executed.py -k run_order` command and passing summary confirming omitted IDs are absent from terminal lines, pre-executed-only reorders do not emit `WARNING: the execution order DIFFERS`, all-omitted queues render cleanly, and `omitted_ids=None` preserves prior behavior.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste the `git diff -- agent_workflows/runner_shared.py` hunks for `announce_run_order`, `format_slated_artifacts_table`, and `print_status`, plus the pasted `python3 -m pytest tests/test_runner_startup_omit_pre_executed.py tests/test_run_summary_table.py tests/test_runner_shared.py` command and passing summary confirming terminal startup output omits pre-executed skip items with one-line omitted counts while `state.json` and `events.jsonl` preserve the complete queue and full `run_order` rationale.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste the `python3 -m pytest -v tests/test_runner_startup_omit_pre_executed.py` command and full test-case list showing every behavioral test (covering spec-edit gate, `SPEC CHANGES:`, run-order announcement, `format_slated_artifacts_table`, `print_status`, and end-to-end `initialize_run` on both `agent_workflows.runners.agy` and `agent_workflows.runners.oc`) passed with 0 failures and 0 skips.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste the exact command and final pass summary for both the targeted regression suite (`tests/test_runner_startup_omit_pre_executed.py`, `tests/test_spec_edit_ack_gate.py`, `tests/test_runner_shared_restored_behavior.py`, `tests/test_run_summary_table.py`, `tests/test_runner_shared.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`) and the full bare `python3 -m pytest` suite showing exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Do not execute this plan until it has been reviewed (`reviewed`) and approved by a human (`approved`). Before editing code, start execution with `aw ipd begin 72dem-qic85 --actor <actor>`. Commit implementation and test changes via `aw commit 72dem-qic85 -- <paths>`. After all `E-*` items are `performed`, all `V-*` items are `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` reports conforming, complete the terminal lifecycle transition via `aw ipd finalize 72dem-qic85 --actor <actor> -m "<summary>" --apply` (never via hand-editing front matter or manual `git mv`).

---
id: 40fun-cos19
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40fun-cos19.jsonl; use `aw show 40fun-cos19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Show skipped item count in runner statusline tally badge

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Show the count of non-executed skipped queue items in the runner statusline tally badge (`· ↷ N skip` in Unicode mode and `, N skip` in American Standard Code for Information Interchange (ASCII) mode) whenever that count is greater than zero. This Implementation Plan Document (IPD) implements graduated backlog item `12nef-qut86` by extending `agent_workflows/render_stream.py::format_tally_badge`, `agent_workflows/render_stream.py::compute_queue_tally_detailed`, the statusline rendering functions in `agent_workflows/render_stream.py` and `agent_workflows/statusline_layout.py`, and the statusline behavioral test suite.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Extend tally computation, badge formatting, and statusline wiring in render_stream.py

- [x] E-01 In `agent_workflows/render_stream.py`, update `format_tally_badge`, `compute_queue_tally_detailed`, `compute_queue_tally`, `format_statusline_lines`, `format_statusline`, `Statusline`, and `print_final_statusline` to compute and forward the skipped item count (`skipped` / `items_skipped`).
  - Depends on: none
  - Expected outcome: `format_tally_badge` accepts keyword-only `skipped: int = 0`, appends ` · ↷ {skipped} skip` (Unicode) or `, {skipped} skip` (ASCII) after any `dep` segment only when `skipped > 0`, leaves output unchanged when `skipped == 0`, styles the skip segment via `_sgr256(110, bold=True, depth=tier)` when styled, and does not add any in-flight or running count segment. `compute_queue_tally_detailed` returns a 4-tuple `(passed, failed, dep_blocked, skipped)` that excludes entries with `initial_status == "executed"`, counts `action == "skip"` entries (with `initial_status != "executed"`) and unattempted `reviewed` entries awaiting approval (`status == "reviewed"` and `action != "review"` and no `attempts`) as `skipped`, and keeps `compute_queue_tally` returning the 2-tuple `(passed, failed + dep_blocked)`. `format_statusline_lines`, `format_statusline`, `Statusline` (`__init__`, `update_tally`, and `_render_lines_unlocked`), and `print_final_statusline` thread `items_skipped` (default `0`) cleanly without breaking existing callers. `python3 -m ruff check --select F agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/render_stream.py` both exit `0`.
  - Execution state: performed

### Task group 2: Thread items_skipped into statusline_layout.py bottom-border rendering

- [x] E-02 In `agent_workflows/statusline_layout.py::render_option2_statusline_lines`, add keyword parameter `items_skipped: int = 0`, include `items_skipped > 0` in the bottom-border tally-badge presence condition, and pass `skipped=items_skipped` to `format_tally_badge`.
  - Depends on: E-01
  - Expected outcome: `render_option2_statusline_lines` renders the tally badge whenever `items_passed is not None or items_failed is not None or items_dep_blocked > 0 or items_skipped > 0`, forwards `skipped=items_skipped` to `format_tally_badge`, keeps bottom-border rendering unchanged when `items_skipped == 0`, and preserves strict rectangularity across terminal widths. `python3 -m ruff check --select F agent_workflows/statusline_layout.py` and `python3 -m mypy agent_workflows/statusline_layout.py` both exit `0`.
  - Execution state: performed

### Task group 3: Add behavioral tests across badge formatting, tally counting, color depth, and statusline rendering

- [x] E-03 Update the existing 3-tuple unpack of `compute_queue_tally_detailed` in `tests/test_statusline_v2.py::test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5` to unpack 4 values `(passed, failed, dep_blocked, skipped)` (asserting `skipped == 0`), and add behavioral tests in `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, and `tests/test_generic_color_depth.py` covering badge formatting, queue tally computation, live and final statusline rendering, color depths, and box rectangularity.
  - Depends on: E-02
  - Expected outcome: Behavioral tests verify (a) `format_tally_badge(0, 0, skipped=1, use_unicode=True, color=False)` returns plain `[✓ 0 ok · ✗ 0 fail · ↷ 1 skip]` and `use_unicode=False` returns `[0 ok, 0 fail, 1 skip]` (pure ASCII); (b) `format_tally_badge(2, 0, skipped=0, use_unicode=True, color=False)` returns `[✓ 2 ok · ✗ 0 fail]`; (c) combined `dep_blocked > 0` and `skipped > 0` renders `dep` before `skip` in both Unicode and ASCII modes; (d) `format_tally_badge` with `skipped > 0` honors `none`, `16`, `vt100`, and `256` color depths and strips American National Standards Institute (ANSI) escapes to the exact plain badge; (e) `compute_queue_tally_detailed` counts `action == "skip"` with `initial_status != "executed"` (such as an already-graduated backlog item with `status == "not-run"`) and unattempted `reviewed` items awaiting approval (`action != "review"` and empty `attempts`) in `skipped`, excludes `initial_status == "executed"` items (whether `action == "skip"` or `action == "execute"`), does not double-count `action == "skip"` entries whose status is `reviewed`, and leaves `compute_queue_tally` returning `(passed, failed + dep_blocked)`; (f) `Statusline` and `print_final_statusline` render `↷ 1 skip` for a single skipped graduated backlog item while omitting `skip` when only pre-executed items are skipped; and (g) statusline box rectangularity holds with `items_skipped > 0` across Unicode/ASCII and styled/plain modes. All assertions test observable behavior only (zero source inspection or code-pinning checks). `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py` exits `0`.
  - Execution state: performed

### Task group 4: Run full validation and integrity checks

- [x] E-04 Run static checks (`ruff`, `mypy`), targeted statusline test suites, bare `python3 -m pytest` (with `aw suite` corroboration if host load triggers the core-tier wall-time budget), `aw check meta`, and `aw sanitize --agent`.
  - Depends on: E-03
  - Expected outcome: Static checks, targeted tests, full test suite, metadata check, and leak-sanitization check all pass with exit `0` and zero new failures or warnings.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/render_stream.py::format_tally_badge` returns `(colored_badge, plain_badge)` and resolves color depth through `agent_workflows/render_stream.py::_effective_color_depth` and `agent_workflows/render_stream.py::_sgr256`. All color segments must route through `_sgr256(..., depth=tier)` so `DEPTH_NONE`, `DEPTH_16`, `DEPTH_VT100`, and `DEPTH_256` behave consistently with `tests/test_generic_color_depth.py`.
- `agent_workflows/render_stream.py::compute_queue_tally_detailed` is called in only four repository locations: `agent_workflows/render_stream.py::compute_queue_tally`, `agent_workflows/render_stream.py::Statusline._render_lines_unlocked`, `agent_workflows/render_stream.py::print_final_statusline`, and `tests/test_statusline_v2.py::test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5`.
- `agent_workflows/runner_shared.py::initial_queue_status` initializes queue entries with `action == "skip"` to status `"not-run"` (for `NON_TERMINAL_QUEUE_STATUSES` such as `"draft"` or `"to-review"`), `"executed"` (for already-executed items), or `"reviewed"` (for other non-dispatchable statuses such as `"open"`, `"graduated"`, `"superseded"`, or `"not-executed"`). Therefore, `compute_queue_tally_detailed` must check `initial_status == "executed"` first and `action == "skip"` second, before filtering out `status in ("queued", "not-run", "not-started")`.
- `agent_workflows/term.py::visible_width` measures `"↷"` (U+21B7, Unicode category `So`, East Asian Width `N`) as width `1`, and `agent_workflows/statusline_layout.py::_render_border_pair` trims left and right border segments against `inner_w`, preserving uniform box width across terminal widths.
- Backlog item `12nef-qut86` specified a timing constraint waiting for `metastore` cutover plan `45mih-hop53` to land on `main`. `45mih-hop53` reached status `executed` on `2026-12-04` (commit `5079765c0`), and `.aw/system/cutover/` has been removed; this plan records `Item-Dependencies: executed:45mih-hop53`, which is already satisfied on `main`.
- Tests must follow the repository's behavioral-testing rule: assert only on observable return values, rendered text, exit codes, and side effects, with zero source-code inspection (`inspect`, `ast`, regex over source files, or line counting).

## Findings

| ID | Location | Observation | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/render_stream.py::compute_queue_tally_detailed` | Currently skips every entry where `action == "skip"` or where `status == "reviewed"` with `action != "review"` and no `attempts` without counting it, returning only `(passed, failed, dep_blocked)`. | When a run skips one or more non-executed items (for example an already-graduated backlog item in `run-20261201T024545Z-3079830`), the tally badge shows `[✓ 0 ok · ✗ 0 fail]` with no visible explanation of the skipped item. |
| F-02 | `agent_workflows/render_stream.py::format_tally_badge` | Accepts `passed`, `failed`, and optional `dep_blocked: int = 0`, with no `skipped` parameter or skip segment. | Callers have no way to render `· ↷ N skip` (Unicode) or `, N skip` (ASCII) conditionally when `skipped > 0`. |
| F-03 | `agent_workflows/render_stream.py::Statusline`, `format_statusline_lines`, `format_statusline`, `print_final_statusline`, and `agent_workflows/statusline_layout.py::render_option2_statusline_lines` | Thread `items_passed`, `items_failed`, and `items_dep_blocked`, but do not accept or forward `items_skipped`. | Live and final statuslines cannot surface the skipped count in the bottom border. |
| F-04 | `tests/test_statusline_v2.py::test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5` | Unpacks `compute_queue_tally_detailed(...)` into 3 variables (`passed, failed, dep_blocked`). | Extending `compute_queue_tally_detailed` to return a 4-tuple requires updating this test unpack alongside adding new skip-count tests. |

## Proposed changes (ordered, validatable)

### 1. Extend tally computation, badge formatting, and statusline helpers in `agent_workflows/render_stream.py` (`E-01`)

1. **`format_tally_badge`**:
   - Add keyword-only parameter `skipped: int = 0` immediately after `dep_blocked: int = 0`.
   - When `styled` is `True`, compute `c_skip = _sgr256(110, bold=True, depth=tier) if skipped > 0 else _sgr256(244, depth=tier)`; when `styled` is `False`, set `c_skip = ""`.
   - In Unicode mode (`use_unicode=True`):
     - Build `skip_p = f" · ↷ {skipped} skip" if skipped > 0 else ""` and `plain = f"[✓ {passed} ok · ✗ {failed} fail{dep_p}{skip_p}]"`.
     - When `styled` is `True`, build `skip_c = f"{bdr_color} · {c_skip}↷ {skipped} skip" if skipped > 0 else ""` and insert `{skip_c}` immediately after `{dep_c}` before `{bdr_color}]{reset}`.
   - In ASCII mode (`use_unicode=False`):
     - Build `skip_p = f", {skipped} skip" if skipped > 0 else ""` and `plain = f"[{passed} ok, {failed} fail{dep_p}{skip_p}]"`.
     - When `styled` is `True`, build `skip_c = f"{bdr_color}, {c_skip}{skipped} skip" if skipped > 0 else ""` and insert `{skip_c}` immediately after `{dep_c}` before `{bdr_color}]{reset}`.
   - Do not add any in-flight or running count segment (such as `▶ N run`).

2. **`compute_queue_tally_detailed` and `compute_queue_tally`**:
   - Change `compute_queue_tally_detailed` to return `tuple[int, int, int, int]` representing `(passed, failed, dep_blocked, skipped)` and return `(0, 0, 0, 0)` when `queue` is empty or `None`.
   - Classify each entry `it` in `queue` in the exact order below (matching the normative flowchart):
     1. If `not isinstance(it, Mapping)`, skip the entry without incrementing any counter.
     2. Read `initial_status = str(it.get("initial_status") or "").strip()`. If `initial_status == "executed"`, exclude the entry without incrementing any counter (pre-executed historical items must never inflate `passed`, `failed`, `dep_blocked`, or `skipped`).
     3. Read `action = str(it.get("action") or "").strip()`. If `action == "skip"`, increment `skipped += 1` and continue (this runs before the `not-run` status filter so skipped non-executed items initialized to `"not-run"` or `"reviewed"` are counted once).
     4. Read `st = it.get("status")`. If `not st or st in ("queued", "not-run", "not-started")`, continue without incrementing any counter.
     5. If `st == "reviewed" and action != "review" and not it.get("attempts")`, increment `skipped += 1` and continue (unattempted `reviewed` items held awaiting approval).
     6. Otherwise classify into `passed` (`item_reached_success(it)`), ignore in-flight (`in_flight_id6 and it.get("id6") == in_flight_id6`), `dep_blocked` (`str(st) in _DEP_BLOCKED_TALLY_STATUSES`), or `failed` (`st in TERMINAL_STATES or str(st).startswith("fail") or "error" in str(st)`), preserving existing precedence.
   - Update `compute_queue_tally` to unpack `passed, failed, dep_blocked, _skipped = compute_queue_tally_detailed(queue, in_flight_id6=in_flight_id6)` and continue returning `(passed, failed + dep_blocked)`.

```mermaid
flowchart TD
    A["Inspect queue entry it"] --> B{"isinstance(it, Mapping)?"}
    B -->|No| Z["Ignore entry (no counter changed)"]
    B -->|Yes| C{"initial_status == 'executed'?"}
    C -->|Yes| Z
    C -->|No| D{"action == 'skip'?"}
    D -->|Yes| S["Increment skipped"]
    D -->|No| E{"status empty or in queued / not-run / not-started?"}
    E -->|Yes| Z
    E -->|No| F{"status == 'reviewed' and action != 'review' and not attempts?"}
    F -->|Yes| S
    F -->|No| G{"item_reached_success(it)?"}
    G -->|Yes| P["Increment passed"]
    G -->|No| H{"in_flight_id6 matches it.id6?"}
    H -->|Yes| Z
    H -->|No| I{"status in _DEP_BLOCKED_TALLY_STATUSES?"}
    I -->|Yes| DB["Increment dep_blocked"]
    I -->|No| J{"status terminal or contains fail / error?"}
    J -->|Yes| FL["Increment failed"]
    J -->|No| Z
```

3. **Statusline wiring in `agent_workflows/render_stream.py`**:
   - Add keyword-only `items_skipped: int = 0` (placed after `*` so positional slots for `cwd`, `run_id`, `parked_questions`, and `stall_timeout` remain unchanged) on `format_statusline_lines` and `format_statusline`, forwarding `items_skipped=items_skipped` to `_statusline_layout.render_option2_statusline_lines` and `format_statusline_lines` respectively.
   - On `Statusline.__init__`, add keyword-only `items_dep_blocked: int = 0` and `items_skipped: int = 0` (placed after `*` at the end of the signature to preserve positional compatibility), storing `self.items_dep_blocked` and `self.items_skipped`.
   - On `Statusline.update_tally`, accept optional keyword-only `dep_blocked: int = 0` and `skipped: int = 0`, storing them on `self.items_dep_blocked` and `self.items_skipped` while preserving 2-argument callers (`update_tally(passed, failed)`).
   - In `Statusline._render_lines_unlocked`, use `self.items_dep_blocked` and `self.items_skipped` when any explicit tally override is set (`self.items_passed is not None or self.items_failed is not None or self.items_dep_blocked > 0 or self.items_skipped > 0`), unpack `passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(self.state.get("queue"), in_flight_id6=self.id6 or None)` when deriving from `self.state`, default to `(None, None, 0, 0)` otherwise, and pass `items_skipped=skipped` to `format_statusline_lines`.
   - In `print_final_statusline`, unpack `passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(queue)` and pass `items_skipped=skipped if queue else 0` to `format_statusline_lines`.

### 2. Render `items_skipped` in `agent_workflows/statusline_layout.py` (`E-02`)

- Add keyword-only parameter `items_skipped: int = 0` immediately after `items_dep_blocked: int = 0` in `render_option2_statusline_lines`.
- Update the bottom-border tally-badge guard from `if items_passed is not None or items_failed is not None or items_dep_blocked > 0:` to `if items_passed is not None or items_failed is not None or items_dep_blocked > 0 or items_skipped > 0:`.
- Pass `skipped=items_skipped` in the call to `format_tally_badge(...)`.

### 3. Update existing test unpack and add behavioral tests (`E-03`)

1. **`tests/test_statusline_v2.py`**:
   - Update `test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5` to unpack `passed, failed, dep_blocked, skipped = rs.compute_queue_tally_detailed(state["queue"], in_flight_id6="cur001")` and assert `(passed, failed, dep_blocked, skipped) == (2, 1, 10, 0)`.
   - Add a behavioral test exercising a live `Statusline` whose `state["queue"]` contains `ok`, `fail`, `dep_blocked`, and skipped non-executed items (plus a pre-executed historical item that must not increment `skipped`), verifying the rendered bottom border contains `[✓ 1 ok · ✗ 1 fail · ⊘ 1 dep · ↷ 2 skip]` (and never counts the pre-executed item or the in-flight running item).
2. **`tests/test_statusline_stop_tally.py`**:
   - Extend `TestBadgeFormatters` with tests for:
     - `format_tally_badge(0, 0, skipped=1, use_unicode=True, color=False)` returning `[✓ 0 ok · ✗ 0 fail · ↷ 1 skip]`;
     - `format_tally_badge(0, 0, skipped=1, use_unicode=False, color=False)` returning `[0 ok, 0 fail, 1 skip]` (pure ASCII);
     - `format_tally_badge(2, 0, skipped=0, use_unicode=True, color=False)` omitting the skip segment and returning `[✓ 2 ok · ✗ 0 fail]`;
     - `format_tally_badge(2, 1, dep_blocked=3, skipped=4, ...)` in both Unicode (`[✓ 2 ok · ✗ 1 fail · ⊘ 3 dep · ↷ 4 skip]`) and ASCII (`[2 ok, 1 fail, 3 dep, 4 skip]`);
     - `format_tally_badge(0, 0, skipped=2, use_unicode=True, color=True)` containing ANSI Select Graphic Rendition (SGR) escapes and stripping via `rs._strip_ansi` to `[✓ 0 ok · ✗ 0 fail · ↷ 2 skip]`.
   - Extend `TestComputeQueueTally` with tests for `compute_queue_tally_detailed`:
     - single skipped already-graduated backlog item (`action="skip"`, `initial_status="graduated"`, `status="not-run"`) returning `(0, 0, 0, 1)`;
     - pre-executed items (`initial_status="executed"`, both `action="skip"` and `action="execute"`) returning `(0, 0, 0, 0)`;
     - mixed queue containing pre-executed items, non-executed `action="skip"` items (both `not-run` and `reviewed`), frozen unattempted `reviewed` items (`action="execute"`, `attempts=[]`), an active `review` item (`action="review"`, `status="reviewed"`), `executed`, `failed`, `fail-depend`, and `queued` items, asserting exact `(passed, failed, dep_blocked, skipped)` and unchanged 2-tuple `compute_queue_tally` output.
   - Extend `TestStatuslineStopTallyRendering` to verify rectangularity and ASCII purity when `items_skipped > 0` (including combined `items_dep_blocked > 0` and `items_skipped > 0`).
   - Extend `TestPrintFinalStatusline` with a test modeling `run-20261201T024545Z-3079830` (a single skipped graduated backlog item) asserting `[✓ 0 ok · ✗ 0 fail · ↷ 1 skip]` in Unicode mode and `[0 ok, 0 fail, 1 skip]` in ASCII mode, and in the existing pre-executed skip test (`test_print_final_statusline_excludes_pre_executed_skips_from_progress`, whose `run_id` is `"run-skip-test"`), assert `"[✓ 1 ok · ✗ 1 fail · ⊘ 1 dep]" in rendered` and `"↷" not in rendered` and `" skip]" not in rendered`.
3. **`tests/test_generic_color_depth.py`**:
   - Extend the `format_tally_badge` color-depth loop to also cover `skipped=1` across `none`, `16`, `vt100`, and `256` depths in both Unicode and ASCII modes, verifying `DEPTH_NONE` has no `\033`, `DEPTH_16`/`DEPTH_VT100` have no `38;5;` or `48;5;`, `DEPTH_256` includes `38;5;`, and stripped output matches `tp`.

### 4. Verification pass (`E-04`)

Run static checks, targeted tests, the full test suite, and repository integrity checks as listed in `## Required tests / validation`.

## Deferred / out of scope (with reason)

- None. Both deliberate exclusions are permanent non-goals rather than deferred obligations: in-flight or running counts (`▶ N run`) are explicitly prohibited by backlog item `12nef-qut86` Desired Outcome 2, and `agent_workflows/runs_watch.py` keeps its independent passed/failed tally and `--agent` JSON `progress` schema (documented in `OQ-02`, with default-0 compatibility preserved on `Statusline.__init__` and `Statusline.update_tally`).

## Scope check

- Over-scope: none. Every path in `Scope-Paths` (`agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`, `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, `tests/test_generic_color_depth.py`) directly implements or tests the skipped-item tally count and badge rendering.
- Under-scope: none. Repository-wide search confirmed that `agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`, and `tests/test_statusline_v2.py` contain every call site of `compute_queue_tally_detailed`, `format_tally_badge`, and `render_option2_statusline_lines`.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/render_stream.py agent_workflows/statusline_layout.py tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source modules: `python3 -m mypy agent_workflows/render_stream.py agent_workflows/statusline_layout.py` (expect exit `0`, `Success: no issues found in 2 source files`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py tests/test_statusline_behavior.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository metadata and leak-sanitization gates: `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Repository-wide search across `docs/` and `.aw/records/specs/` confirmed that no specification or user-facing documentation enumerates `format_tally_badge` or `compute_queue_tally_detailed` segments.

## Open questions

### OQ-01: Should `compute_queue_tally_detailed` expand from a 3-tuple to a 4-tuple `(passed, failed, dep_blocked, skipped)` while keeping `compute_queue_tally` as a 2-tuple `(passed, failed + dep_blocked)`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Repository-wide search confirmed only four call sites of `compute_queue_tally_detailed`: three inside `agent_workflows/render_stream.py` (`compute_queue_tally`, `Statusline._render_lines_unlocked`, and `print_final_statusline`) and one test (`tests/test_statusline_v2.py::test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5`). Returning `(passed, failed, dep_blocked, skipped)` keeps one tally-computation authority in `render_stream.py`, matches the backlog item's Problem and Desired Outcome statements, and keeps the 2-tuple `compute_queue_tally` public signature unchanged for callers such as `tests/test_run_progress_count.py`. Recommendation strength: very strong.

### OQ-02: Which SGR color should style the `↷ N skip` segment, and should `agent_workflows/runs_watch.py` remain unchanged?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Style `c_skip` with `_sgr256(110, bold=True, depth=tier)` when `skipped > 0` (matching the statusline's cool slate accent `dim_hdr = sgr256(110, ...)`, distinct from green `78` for `ok`, red for `fail`, and amber `214` for `dep`, and automatically honoring `DEPTH_256`, `DEPTH_16`, `DEPTH_VT100`, and `DEPTH_NONE` via `_sgr256`). Keep `agent_workflows/runs_watch.py` out of scope because it computes its own simple `passed`/`failed` counts (it also does not thread `dep_blocked`) and exposes a stable `--agent` JSON `progress` schema; adding default-0 `items_dep_blocked` and `items_skipped` parameters to `Statusline.__init__` and `Statusline.update_tally` preserves full compatibility with `runs_watch.py`. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/render_stream.py` showing `skipped: int = 0` and the conditional `· ↷ {skipped} skip` / `, {skipped} skip` segment in `format_tally_badge`, the 4-tuple `(passed, failed, dep_blocked, skipped)` classification in `compute_queue_tally_detailed`, the unchanged 2-tuple return in `compute_queue_tally`, and `items_skipped` forwarding in `format_statusline_lines`, `format_statusline`, `Statusline`, and `print_final_statusline`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/render_stream.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/render_stream.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/render_stream.py` -> exit `0`: `Success: no issues found in 1 source file`
    - `git diff agent_workflows/render_stream.py`:

```diff
diff --git a/agent_workflows/render_stream.py b/agent_workflows/render_stream.py
index d36ed7db5..47cef3b5a 100644
--- a/agent_workflows/render_stream.py
+++ b/agent_workflows/render_stream.py
@@ -1963,6 +1963,7 @@ def format_tally_badge(
     failed: int,
     *,
     dep_blocked: int = 0,
+    skipped: int = 0,
     use_unicode: bool = True,
     color: bool = True,
     depth: str | None = None,
@@ -1979,28 +1980,38 @@ def format_tally_badge(
             if dep_blocked > 0
             else _sgr256(244, depth=tier)
         )
+        c_skip = (
+            _sgr256(110, bold=True, depth=tier)
+            if skipped > 0
+            else _sgr256(244, depth=tier)
+        )
     else:
         c_fail = ""
         c_dep = ""
+        c_skip = ""
     bdr_color = _sgr256(67, depth=tier) if styled else ""
     reset = _ANSI_RESET if styled else ""

     if use_unicode:
         dep_p = f" · ⊘ {dep_blocked} dep" if dep_blocked > 0 else ""
-        plain = f"[✓ {passed} ok · ✗ {failed} fail{dep_p}]"
+        skip_p = f" · ↷ {skipped} skip" if skipped > 0 else ""
+        plain = f"[✓ {passed} ok · ✗ {failed} fail{dep_p}{skip_p}]"
         if styled:
             dep_c = (
                 f"{bdr_color} · {c_dep}⊘ {dep_blocked} dep" if dep_blocked > 0 else ""
             )
-            colored = f"{bdr_color}[{c_ok}✓ {passed} ok{bdr_color} · {c_fail}✗ {failed} fail{dep_c}{bdr_color}]{reset}"
+            skip_c = f"{bdr_color} · {c_skip}↷ {skipped} skip" if skipped > 0 else ""
+            colored = f"{bdr_color}[{c_ok}✓ {passed} ok{bdr_color} · {c_fail}✗ {failed} fail{dep_c}{skip_c}{bdr_color}]{reset}"
         else:
             colored = plain
     else:
         dep_p = f", {dep_blocked} dep" if dep_blocked > 0 else ""
-        plain = f"[{passed} ok, {failed} fail{dep_p}]"
+        skip_p = f", {skipped} skip" if skipped > 0 else ""
+        plain = f"[{passed} ok, {failed} fail{dep_p}{skip_p}]"
         if styled:
             dep_c = f"{bdr_color}, {c_dep}{dep_blocked} dep" if dep_blocked > 0 else ""
-            colored = f"{bdr_color}[{c_ok}{passed} ok{bdr_color}, {c_fail}{failed} fail{dep_c}{bdr_color}]{reset}"
+            skip_c = f"{bdr_color}, {c_skip}{skipped} skip" if skipped > 0 else ""
+            colored = f"{bdr_color}[{c_ok}{passed} ok{bdr_color}, {c_fail}{failed} fail{dep_c}{skip_c}{bdr_color}]{reset}"
         else:
             colored = plain

@@ -2017,31 +2028,38 @@ def compute_queue_tally_detailed(
     queue: Sequence[Mapping[str, Any]] | None,
     *,
     in_flight_id6: str | None = None,
-) -> tuple[int, int, int]:
-    """Compute (passed_count, failed_count, dep_blocked_count) for dispatchable items settled in this run.
-
-    Separates ``fail-depend`` and ``dependency-blocked`` items into ``dep_blocked_count`` so direct
-    failures are not inflated by cascading upstream dependency blocks.
+) -> tuple[int, int, int, int]:
+    """Compute (passed_count, failed_count, dep_blocked_count, skipped_count) for queue items in this run.
+
+    Excludes pre-executed historical items (``initial_status == "executed"``). Counts non-executed
+    ``action == "skip"`` items and unattempted ``reviewed`` items held awaiting approval
+    (``action != "review"`` and no ``attempts``) in ``skipped_count``. Separates ``fail-depend``
+    and ``dependency-blocked`` items into ``dep_blocked_count`` so direct failures are not inflated
+    by cascading upstream dependency blocks.
     """
     if not queue:
-        return 0, 0, 0
+        return 0, 0, 0, 0
     passed = 0
     failed = 0
     dep_blocked = 0
+    skipped = 0
     from agent_workflows.runner_shared import item_reached_success, TERMINAL_STATES

     for it in queue:
         if not isinstance(it, Mapping):
             continue
+        initial_status = str(it.get("initial_status") or "").strip()
+        if initial_status == "executed":
+            continue
         action = str(it.get("action") or "").strip()
         if action == "skip":
-            continue
-        if str(it.get("initial_status") or "").strip() == "executed":
+            skipped += 1
             continue
         st = it.get("status")
         if not st or st in ("queued", "not-run", "not-started"):
             continue
         if st == "reviewed" and action != "review" and not it.get("attempts"):
+            skipped += 1
             continue
         if item_reached_success(it):
             passed += 1
@@ -2051,7 +2069,7 @@ def compute_queue_tally_detailed(
             dep_blocked += 1
         elif st in TERMINAL_STATES or str(st).startswith("fail") or "error" in str(st):
             failed += 1
-    return passed, failed, dep_blocked
+    return passed, failed, dep_blocked, skipped


 def compute_queue_tally(
@@ -2067,7 +2085,7 @@ def compute_queue_tally(
     progress counter (`completed_work_count` / `dispatchable_work_total`) so prior completed work
     never inflates `ok` or `fail`.
     """
-    passed, failed, dep_blocked = compute_queue_tally_detailed(
+    passed, failed, dep_blocked, _skipped = compute_queue_tally_detailed(
         queue, in_flight_id6=in_flight_id6
     )
     return passed, failed + dep_blocked
@@ -2132,6 +2150,7 @@ def format_statusline_lines(
     parked_questions: int | None = None,
     stall_timeout: float | None = None,
     *,
+    items_skipped: int = 0,
     width: int | None = None,
     artifact_title: str | None = None,
     eta_seconds: float | None = None,
@@ -2179,6 +2198,7 @@ def format_statusline_lines(
         items_passed=items_passed,
         items_failed=items_failed,
         items_dep_blocked=items_dep_blocked,
+        items_skipped=items_skipped,
         cwd=cwd,
         run_id=run_id,
         parked_questions=parked_questions,
@@ -2245,6 +2265,7 @@ def format_statusline(
     parked_questions: int | None = None,
     stall_timeout: float | None = None,
     *,
+    items_skipped: int = 0,
     width: int | None = None,
     artifact_title: str | None = None,
     eta_seconds: float | None = None,
@@ -2286,6 +2307,7 @@ def format_statusline(
         items_passed=items_passed,
         items_failed=items_failed,
         items_dep_blocked=items_dep_blocked,
+        items_skipped=items_skipped,
         cwd=cwd,
         run_id=run_id,
         parked_questions=parked_questions,
@@ -2446,6 +2468,9 @@ class Statusline:
         item: Mapping[str, Any] | None = None,
         artifact_title: str | None = None,
         width: int | None = None,
+        *,
+        items_dep_blocked: int = 0,
+        items_skipped: int = 0,
     ) -> None:
         self.pal = pal
         self.use_unicode = use_unicode if use_unicode is not None else pal.use_unicode
@@ -2477,6 +2502,8 @@ class Statusline:
         self.stop_level = stop_level
         self.items_passed = items_passed
         self.items_failed = items_failed
+        self.items_dep_blocked = items_dep_blocked
+        self.items_skipped = items_skipped
         self.cwd = cwd
         self.run_id = run_id
         self._stall_timeout = stall_timeout
@@ -2571,11 +2598,20 @@ class Statusline:
             pass
         return None

-    def update_tally(self, passed: int | None, failed: int | None) -> None:
-        """Update explicit queue passed / failed count for the statusline bottom border."""
+    def update_tally(
+        self,
+        passed: int | None,
+        failed: int | None,
+        *,
+        dep_blocked: int = 0,
+        skipped: int = 0,
+    ) -> None:
+        """Update explicit queue tally counts for the statusline bottom border."""
         with self._lock:
             self.items_passed = passed
             self.items_failed = failed
+            self.items_dep_blocked = dep_blocked
+            self.items_skipped = skipped

     def update_stop(self, level: int | str | None) -> None:
         """Update explicit stop level indicator for the statusline bottom border."""
@@ -2682,16 +2718,22 @@ class Statusline:
             except Exception:
                 stop_level = None

-        if self.items_passed is not None or self.items_failed is not None:
-            passed = self.items_passed or 0
-            failed = self.items_failed or 0
-            dep_blocked = 0
+        if (
+            self.items_passed is not None
+            or self.items_failed is not None
+            or self.items_dep_blocked > 0
+            or self.items_skipped > 0
+        ):
+            passed: int | None = self.items_passed or 0
+            failed: int | None = self.items_failed or 0
+            dep_blocked = self.items_dep_blocked
+            skipped = self.items_skipped
         elif self.state is not None and self.state.get("queue"):
-            passed, failed, dep_blocked = compute_queue_tally_detailed(
+            passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(
                 self.state.get("queue"), in_flight_id6=self.id6 or None
             )
         else:
-            passed, failed, dep_blocked = None, None, 0
+            passed, failed, dep_blocked, skipped = None, None, 0, 0

         # Resolve CWD
         cwd = self.cwd
@@ -2774,6 +2816,7 @@ class Statusline:
             items_passed=passed,
             items_failed=failed,
             items_dep_blocked=dep_blocked,
+            items_skipped=skipped,
             cwd=cwd,
             run_id=run_id,
             parked_questions=parked_questions,
@@ -2966,7 +3009,7 @@ def print_final_statusline(
                 pass

     queue = state.get("queue") if state else None
-    passed, failed, dep_blocked = compute_queue_tally_detailed(queue)
+    passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(queue)
     total_items = progress_display_total(queue) if queue else 0
     finished_count = (
         sum(
@@ -3103,6 +3146,7 @@ def print_final_statusline(
         items_passed=passed if queue else None,
         items_failed=failed if queue else None,
         items_dep_blocked=dep_blocked if queue else 0,
+        items_skipped=skipped if queue else 0,
         cwd=cwd,
         run_id=run_id,
         parked_questions=parked_questions,
```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/statusline_layout.py` showing `items_skipped: int = 0` on `render_option2_statusline_lines`, `items_skipped > 0` added to the bottom-border tally-badge condition, and `skipped=items_skipped` passed to `format_tally_badge`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/statusline_layout.py` and `python3 -m mypy agent_workflows/statusline_layout.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/statusline_layout.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/statusline_layout.py` -> exit `0`: `Success: no issues found in 1 source file`
    - `git diff agent_workflows/statusline_layout.py`:

```diff
diff --git a/agent_workflows/statusline_layout.py b/agent_workflows/statusline_layout.py
index e4bdffcd5..ace2effed 100644
--- a/agent_workflows/statusline_layout.py
+++ b/agent_workflows/statusline_layout.py
@@ -899,6 +899,7 @@ def render_option2_statusline_lines(
     items_passed: int | None = None,
     items_failed: int | None = None,
     items_dep_blocked: int = 0,
+    items_skipped: int = 0,
     cwd: str | Path | None = None,
     run_id: str | None = None,
     parked_questions: int | None = None,
@@ -1142,11 +1143,17 @@ def render_option2_statusline_lines(
     # -------------------------------------------------------------------------
     # BOTTOM BORDER: tally left, rounded questions pill + stop badge right
     # -------------------------------------------------------------------------
-    if items_passed is not None or items_failed is not None or items_dep_blocked > 0:
+    if (
+        items_passed is not None
+        or items_failed is not None
+        or items_dep_blocked > 0
+        or items_skipped > 0
+    ):
         tc, tp = format_tally_badge(
             items_passed or 0,
             items_failed or 0,
             dep_blocked=items_dep_blocked,
+            skipped=items_skipped,
             use_unicode=use_unicode,
             color=color_enabled,
             depth=tier,
```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the names of all updated and newly added test functions across `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, and `tests/test_generic_color_depth.py` (covering Unicode, ASCII, color depths, `skipped == 0` vs `skipped > 0`, combined `dep_blocked` + `skipped`, graduated skipped backlog item, frozen unattempted `reviewed` item, exclusion of `initial_status == "executed"`, live `Statusline`, `print_final_statusline`, and box rectangularity), together with the passing output (exit `0`, including pass count) of `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py`.
  - Observed evidence:
    - Updated and added tests in `tests/test_statusline_stop_tally.py`:
      - `TestBadgeFormatters::test_format_tally_badge_skipped_unicode_and_ascii` (added)
      - `TestBadgeFormatters::test_format_tally_badge_dep_blocked_before_skipped_and_styled` (added)
      - `TestComputeQueueTally::test_compute_queue_tally_detailed_single_skipped_graduated_backlog` (added)
      - `TestComputeQueueTally::test_compute_queue_tally_detailed_excludes_pre_executed_items` (added)
      - `TestComputeQueueTally::test_compute_queue_tally_detailed_mixed_queue_classification` (added)
      - `TestStatuslineStopTallyRendering::test_statusline_rectangular_and_ascii_with_skipped_badge` (added)
      - `TestPrintFinalStatusline::test_print_final_statusline_excludes_pre_executed_skips_from_progress` (updated)
      - `TestPrintFinalStatusline::test_print_final_statusline_shows_skipped_graduated_backlog_item` (added)
    - Updated and added tests in `tests/test_statusline_v2.py`:
      - `test_tg3v86_seed_from_state_dep_blocked_tally_full_labels_and_unified_oc_col5` (updated 4-tuple unpack)
      - `test_live_statusline_renders_skipped_count_and_excludes_pre_executed_and_in_flight` (added)
    - Updated test in `tests/test_generic_color_depth.py`:
      - `RawLiteralColorDepthTests::test_render_stream_headers_statusline_and_palette_color_depth_ladder` (updated `format_tally_badge` loop to include `(0, 0, 1)` and assert `_strip_ansi(tc) == tp`)
    - `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py` -> exit `0`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 60 passed in 4.77s`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of every command in `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/render_stream.py agent_workflows/statusline_layout.py tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py`; (2) `python3 -m mypy agent_workflows/render_stream.py agent_workflows/statusline_layout.py`; (3) `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py tests/test_statusline_behavior.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/render_stream.py agent_workflows/statusline_layout.py tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/render_stream.py agent_workflows/statusline_layout.py` -> exit `0`: `Success: no issues found in 2 source files`
    3. `python3 -m pytest tests/test_statusline_stop_tally.py tests/test_statusline_v2.py tests/test_generic_color_depth.py tests/test_run_progress_count.py tests/test_statusline_behavior.py` -> exit `0`: `122 passed in 7.49s` (0 unlisted slow tests)
    4. Bare `python3 -m pytest` -> exit `1` solely due to core-tier wall-time budget under host load (`Core tier wall time: 87.56s exceeded budget of 30.00s. Host 1-minute load average: 6.19 on 12 CPUs`; `4304 passed, 1 skipped, 11 warnings in 87.56s (0:01:27)`). Corroborated with `aw suite` -> exit `0`: `4304 passed, 1 skipped, 11 warnings in 73.18s (0:01:13)`.
    5. `aw check meta` -> exit `0`: `0 metadata drift findings across 3900 record(s)`
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11782,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`, `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, `tests/test_generic_color_depth.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 40fun-cos19 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 40fun-cos19 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 40fun-cos19 --actor <agent/model> --message "<summary>" --apply` on completion.

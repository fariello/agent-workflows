---
id: 83rev-fig13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/83rev-fig13.jsonl; use `aw show 83rev-fig13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex stream normalization, verifier corroboration, profiling, and parity suites

## Goal

Add Codex JSON Lines (JSONL) session-log support to `agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, and `agent_workflows/aw_profile.py`. Extend the cross-host parity test suites (`tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py`) so Codex achieves verified behavioral parity with `oc` and `agy` on stream rendering, verifier evidence corroboration, de-identified trace profiling, `--add-dir`, Turn-2 prompt audit, and action-table derivation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Add Codex runner-label normalization and stream error extraction to `agent_workflows/render_stream.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/render_stream.py::format_runner_name` normalizes `"codex"` and `"openai-codex"` to `"codex"` alongside `"opencode"` and `"agy"`. `agent_workflows/render_stream.py::host_error_of_event` (and `scan_last_host_error` via it) extracts Codex `turn.failed` events (`("turn.failed", message)` from `event["error"]["message"]` or `str(event["error"])`) and falls back to top-level `event.get("message")` on Codex `type == "error"` events (bounded to 80/300 single-line chars), without altering OpenCode nested `error.data.message` or Antigravity `event == "result"` handling.
  - Execution state: performed
- [x] E-02 Add Codex session-log parsing and delegation detection to `agent_workflows/verifier_corroboration.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/verifier_corroboration.py` preserves its pure-stdlib, zero-first-party-import invariant (no imports of `agent_workflows.*`) and strict observational fail-open policy. `session_event_host` preserves `"agy"` (`"event" in obj`) and `"oc"` (`"type" in obj and "part" in obj`) precedence before identifying Codex `exec --json` `ThreadEvent` records (`thread.started`, `turn.started`, `turn.completed`, `turn.failed`, `item.started`, `item.updated`, `item.completed`) as `"codex"`. `SUBAGENT_TOOLS` adds `"collab_tool_call"`. `tool_call_from_event` extracts `ToolCall` records strictly on terminal `item.completed` events (never double-counting `item.started` or `item.updated`): `command_execution` (command text, `command_missing=True` when absent or whitespace-only, `error=True` on failed/error status or nonzero `exit_code`), `file_change` (first affected path), `mcp_tool_call`, and `collab_tool_call` (with `delegation=True` so `extract_session_commands` and `corroborate_verifier_turn` resolve to `indeterminate` / `delegation-present`, matching `task` on OpenCode and `browser_subagent`/`subagent` on Antigravity).
  - Execution state: performed
- [x] E-03 Add Codex driver recognition, de-identified JSONL trace extraction, and host-summary aggregation to `agent_workflows/aw_profile.py`.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/aw_profile.py::_infer_host` and `_infer_driver_name` recognize `"codex"`, `"codex_runipd"`, `("runners", "codex.py")`, and session format `"codex"` as host `"codex"` / driver `"codex_runipd"` while keeping unrelated paths (such as `/tmp/other/codex.py`) as `"unknown"`. `_parse_session_deep` parses Codex JSONL logs into attempt summaries, steps, pseudonymized `tool_calls` (never storing raw file paths, prompts, or secrets), `error_messages` (counting `turn.failed` and top-level `error`), and token usage from `turn.completed.usage` (`input_tokens`, `cached_input_tokens`, `output_tokens`). Multi-host counters (`_accumulate_entry_counters`, `_compute_corpus_metrics`, `collect` JSON payload `hosts`, progress reporters, and summary formatting) track `"codex"` alongside `"agy"`, `"oc"`, and `"other"`.
  - Execution state: performed
- [x] E-04 Add `tests/test_codex_corroboration_profile.py`, extend `tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py` for Codex, and update `tests/test_aw_profile.py` for the `"codex"` host counter.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_codex_corroboration_profile.py` verifies `render_stream.format_runner_name`, `render_stream.host_error_of_event` / `scan_last_host_error`, `verifier_corroboration` (`session_event_host`, `tool_call_from_event`, `extract_session_commands`, `corroborate_verifier_turn` across `command_execution`, `file_change`, `mcp_tool_call`, error/missing-command cases, and `collab_tool_call` `delegation-present`), and `aw_profile` deep trace extraction (steps, pseudonymized tool calls, token usage, host counters, and negative path controls) on realistic Codex JSONL logs. `tests/test_runner_parity_capabilities.py` verifies repeatable `--add-dir` and Turn-2 `--audit`/`--verify-only` on `agent_workflows/runners/codex.py` alongside `oc` and `agy`. `tests/test_action_table_runner_parity.py` adds `("codex", codex_runipd)` to `_HOSTS` and passes every action-table parity assertion. `tests/test_aw_profile.py::test_human_progress_narration_color_and_json_silence` updates its `payload["hosts"]` assertion to `{"agy": 1, "oc": 2, "codex": 0, "other": 0}` and stays green alongside `tests/test_verifier_corroboration.py` and `tests/test_review_failure_reason.py`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/render_stream.py::format_runner_name` normalizes runner labels, and `agent_workflows/render_stream.py::host_error_of_event` / `scan_last_host_error` currently parse OpenCode nested `error` dicts and Antigravity `result` events, dropping top-level `event["message"]` on Codex `error` events and ignoring `turn.failed`.
- `agent_workflows/verifier_corroboration.py` is pure stdlib with a behavioral import-purity test (`tests/test_verifier_corroboration.py::TestSharedToolCallExtraction.test_behavioral_import_purity`) forbidding any first-party `agent_workflows.*` imports. It inspects verifier JSONL session logs to extract terminal shell tool calls and flag subagent delegation (`task` on OpenCode, `browser_subagent` / `step_type == "subagent"` on Antigravity).
- `agent_workflows/aw_profile.py` extracts strictly de-identified per-run behavioral traces (steps, pseudonymized tool calls, token usage) and reports `hosts` counts (`{"agy", "oc", "other"}`, asserted in `tests/test_aw_profile.py::test_human_progress_narration_color_and_json_silence`); adding `"codex"` keeps `aw profile` uniform across all three primary hosts.
- `tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py` are the repository's behavioral parity test suites comparing `oc` and `agy` directly.

## Findings

Notice that `kirorunner` (`12vif-had28`) did not wire `agent_workflows/verifier_corroboration.py`, `agent_workflows/aw_profile.py`, `tests/test_runner_parity_capabilities.py`, or `tests/test_action_table_runner_parity.py`. Including all of them here delivers full parity with `oc` and `agy`, while keeping `verifier_corroboration.py` pure stdlib, updating `tests/test_aw_profile.py::test_human_progress_narration_color_and_json_silence` for the new `"codex"` host counter, and sharing zero files with parallel children `14yif-qoj11`, `42kuw-rib95`, and `27viy-qeb81`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CODEX["runners/codex.py JSONL logs"] --> RS["render_stream.py (format_runner_name + host_error_of_event)"]
    CODEX --> VC["verifier_corroboration.py (command_execution, file_change, collab_tool_call)"]
    CODEX --> AP["aw_profile.py (steps, pseudonymized tool_calls, usage, hosts)"]
    RS --> TESTS["test_codex_corroboration_profile + test_aw_profile + parity suites"]
    VC --> TESTS
    AP --> TESTS
```

1. **In `agent_workflows/render_stream.py` (E-01):**
   - Normalize `"codex"` and `"openai-codex"` in `format_runner_name`, and extract Codex `turn.failed` and top-level `error` messages in `host_error_of_event`.
2. **In `agent_workflows/verifier_corroboration.py` (E-02):**
   - Add `"codex"` detection to `session_event_host`, add `"collab_tool_call"` to `SUBAGENT_TOOLS`, and extract terminal `item.completed` `ToolCall` records for `command_execution`, `file_change`, `mcp_tool_call`, and `collab_tool_call` while keeping zero first-party imports.
3. **In `agent_workflows/aw_profile.py` (E-03):**
   - Add `"codex"` / `"codex_runipd"` host attribution, de-identified Codex JSONL trace extraction (steps, pseudonymized tool calls, `turn.completed.usage`, errors), and `"codex"` host summary counters.
4. **In `tests/test_codex_corroboration_profile.py`, `tests/test_aw_profile.py`, `tests/test_runner_parity_capabilities.py`, and `tests/test_action_table_runner_parity.py` (E-04):**
   - Verify stream normalization, error extraction, verifier corroboration, trace profiling, `"codex"` host counter parity, `--add-dir`, Turn-2 prompt audit, and action-table derivation across `oc`, `agy`, and `codex`.

## Deferred / out of scope (with reason)

- Promoting `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` and wiring `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py` belongs to child `44zay-yeh26`.
  - Carrier: 44zay-yeh26

## Scope check

- Over-scope: no edits to `agent_workflows/runners/codex.py`, `agent_workflows/runner_shared.py`, `agent_workflows/cli.py`, or `agent_workflows/runner_profiles.py`.
- Under-scope: none. Declared `scope_paths` covers all 7 work files (`agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, `agent_workflows/aw_profile.py`, `tests/test_codex_corroboration_profile.py`, `tests/test_aw_profile.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_action_table_runner_parity.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_aw_profile.py tests/test_verifier_corroboration.py tests/test_review_failure_reason.py tests/test_statusline_behavior.py tests/test_runner_parity_capabilities.py tests/test_action_table_runner_parity.py`
- `python3 -m mypy agent_workflows/render_stream.py agent_workflows/verifier_corroboration.py agent_workflows/aw_profile.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. Documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Which Codex JSONL item types count as subagent delegation in `agent_workflows/verifier_corroboration.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Codex CLI represents multi-agent/subagent collaboration tool calls as `collab_tool_call` items (`item.completed` with `item.type == "collab_tool_call"`). Adding `"collab_tool_call"` to `SUBAGENT_TOOLS` and marking `collab_tool_call` with `delegation=True` matches `task` on OpenCode and `browser_subagent` / `step_type == "subagent"` on Antigravity.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_review_failure_reason.py tests/test_statusline_behavior.py` output confirming `format_runner_name` normalizes `"codex"` / `"openai-codex"` and `host_error_of_event` / `scan_last_host_error` extract Codex `turn.failed` and top-level `error` messages without regressing OpenCode or Antigravity.
  - Observed evidence: `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_review_failure_reason.py tests/test_statusline_behavior.py` exited 0: `103 passed in 2.73s` (`NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`; `0 unlisted slow tests`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_verifier_corroboration.py` output confirming `verifier_corroboration` preserves zero-first-party import purity, identifies Codex JSONL logs as `"codex"`, extracts terminal `item.completed` `command_execution`, `file_change`, and `mcp_tool_call` records without double-counting `item.started`/`item.updated`, and resolves `collab_tool_call` to `indeterminate` (`delegation-present`).
  - Observed evidence: `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_verifier_corroboration.py` exited 0: `80 passed in 4.03s` (`0 unlisted slow tests`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_aw_profile.py` output confirming `aw_profile` identifies `codex_runipd` / `runners/codex.py` as `"codex"` (keeping unrelated paths `"unknown"`), extracts steps, pseudonymized tool calls, error counts, and token usage from `turn.completed.usage`, and counts `"codex"` runs alongside `"agy"`, `"oc"`, and `"other"`.
  - Observed evidence: `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_aw_profile.py` exited 0: `29 passed in 3.41s` (`0 unlisted slow tests`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_aw_profile.py tests/test_verifier_corroboration.py tests/test_review_failure_reason.py tests/test_statusline_behavior.py tests/test_runner_parity_capabilities.py tests/test_action_table_runner_parity.py` passing with 0 failures across `oc`, `agy`, and `codex`, and (2) `python3 -m mypy agent_workflows/render_stream.py agent_workflows/verifier_corroboration.py agent_workflows/aw_profile.py` exiting `0`.
  - Observed evidence: (1) `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_aw_profile.py tests/test_verifier_corroboration.py tests/test_review_failure_reason.py tests/test_statusline_behavior.py tests/test_runner_parity_capabilities.py tests/test_action_table_runner_parity.py` exited 0: `224 passed in 9.61s` (`NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`; `0 unlisted slow tests`). (2) `python3 -m mypy agent_workflows/render_stream.py agent_workflows/verifier_corroboration.py agent_workflows/aw_profile.py` exited 0: `Success: no issues found in 3 source files`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Stream normalization, verifier corroboration, de-identified trace profiling, and the cross-host parity suites all consume the Codex JSONL event contract and driver interface directly.

Execute only after human approval and after child `17tux-bos32` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/83rev-fig13.jsonl`): `agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, `agent_workflows/aw_profile.py`, `tests/test_codex_corroboration_profile.py`, `tests/test_aw_profile.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_action_table_runner_parity.py`, and `.aw/records/plans/pending/20261208-codexrunner-06-83rev-fig13-integrate-codex-stream-normalization-verifier-corroboration.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 83rev-fig13 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 83rev-fig13 --actor <agent/model> --message <summary> --apply` after every validation item passes.

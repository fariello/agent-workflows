---
id: 83rev-fig13
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/83rev-fig13.jsonl; use `aw show 83rev-fig13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex stream normalization, verifier corroboration, profiling, and parity suites

## Goal

Add full Codex JSON Lines (JSONL) session-log support to `agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, and `agent_workflows/aw_profile.py`, and extend the cross-host runner parity test suites (`tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py`) so Codex achieves verified behavioral parity with `oc` and `agy` on stream rendering, verifier evidence corroboration, deep trace profiling, `--add-dir`, Turn-2 prompt audit, and action-table derivation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Add Codex runner-label normalization and stream error extraction to `agent_workflows/render_stream.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/render_stream.py` normalizes `"codex"` and `"openai-codex"` to `"codex"` alongside `"opencode"` and `"agy"`, and recognizes Codex `turn.failed` and top-level `error` JSONL events in shared host-error extraction helpers without altering OpenCode or Antigravity event handling.
  - Execution state: pending
- [ ] E-02 Add Codex session-log parsing and delegation detection to `agent_workflows/verifier_corroboration.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/verifier_corroboration.py::session_event_host` identifies Codex `exec --json` events (`thread.started`, `turn.started`, `item.completed`, `turn.completed`, `turn.failed`) as `"codex"`; `tool_call_from_event` and `extract_session_commands` extract `ToolCall` records for `command_execution` (command string, exit/error status), `file_change` (affected paths), `mcp_tool_call`, and `collab_tool_call` (marking `delegation=True` so verifier delegation detection matches `task` on OpenCode and `browser_subagent`/`subagent` on Antigravity).
  - Execution state: pending
- [ ] E-03 Add Codex driver recognition and JSONL behavioral trace extraction to `agent_workflows/aw_profile.py`.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/aw_profile.py` recognizes `"codex_runipd"` and `runners/codex.py` as host `"codex"`, parses Codex session JSONL logs into attempt summaries, steps, tool calls, and token usage (from `turn.completed.usage`) at parity with `oc` and `agy`, and counts `"codex"` runs accurately in multi-host summary aggregations.
  - Execution state: pending
- [ ] E-04 Add `tests/test_codex_corroboration_profile.py` and extend `tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py` to cover Codex alongside `oc` and `agy`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_codex_corroboration_profile.py` verifies `render_stream`, `verifier_corroboration` (command extraction, file-change tracking, error status, and `collab_tool_call` delegation detection), and `aw_profile` deep trace extraction on realistic Codex JSONL logs. `tests/test_runner_parity_capabilities.py` verifies repeatable `--add-dir` and Turn-2 `--audit`/`--verify-only` on `agent_workflows.runners.codex` alongside `oc` and `agy`. `tests/test_action_table_runner_parity.py` adds `("codex", codex_runipd)` to `_HOSTS` and passes every action-table parity assertion.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/verifier_corroboration.py` inspects verifier JSONL session logs to prove commands actually executed and to flag subagent delegation (`task` on OpenCode, `browser_subagent`/`step_type == "subagent"` on Antigravity); without Codex parsing, Codex verifier corroboration would report missing evidence or unknown format.
- `agent_workflows/aw_profile.py` extracts lossless per-run behavioral traces (steps, tool calls, token usage) for `oc` and `agy`; adding Codex keeps `aw profile` analytics uniform across all three primary hosts.
- `tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py` are the repository's behavioral parity test suites comparing `oc` and `agy` directly.

## Findings

Notice that `kirorunner` (`12vif-had28`) did not wire `verifier_corroboration.py`, `aw_profile.py`, `tests/test_runner_parity_capabilities.py`, or `tests/test_action_table_runner_parity.py`. Including all of them here is essential to deliver genuine 100% parity with `oc` and `agy`, and this child shares zero files with children `14yif-qoj11`, `42kuw-rib95`, and `27viy-qeb81`, so it can run in parallel after `17tux-bos32`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CODEX["runners/codex.py JSONL logs"] --> RS["render_stream.py (label & error helpers)"]
    CODEX --> VC["verifier_corroboration.py (command, file_change, delegation)"]
    CODEX --> AP["aw_profile.py (steps, tool_calls, usage traces)"]
    RS --> TESTS["test_codex_corroboration_profile + test_runner_parity_capabilities + test_action_table_runner_parity"]
    VC --> TESTS
    AP --> TESTS
```

1. **In `agent_workflows/render_stream.py` (E-01):**
   - Normalize `codex` / `openai-codex` labels and recognize Codex error events in shared error extraction.
2. **In `agent_workflows/verifier_corroboration.py` (E-02):**
   - Add `"codex"` format detection and `ToolCall` extraction for `command_execution`, `file_change`, `mcp_tool_call`, and `collab_tool_call` delegation.
3. **In `agent_workflows/aw_profile.py` (E-03):**
   - Add `codex` / `codex_runipd` host attribution and Codex JSONL trace extraction.
4. **In `tests/test_codex_corroboration_profile.py`, `tests/test_runner_parity_capabilities.py`, and `tests/test_action_table_runner_parity.py` (E-04):**
   - Verify stream normalization, verifier corroboration, trace profiling, `--add-dir`, Turn-2 prompt audit, and action-table derivation across `oc`, `agy`, and `codex`.

## Deferred / out of scope (with reason)

- Promoting `CODEX_HOST_LABELS` into `runner_shared.py` and wiring `run_analytics_sources`, `run_viewer`, and `run_dashboard` belongs to child `44zay-yeh26`.
  - Carrier: 44zay-yeh26

## Scope check

- Over-scope: no edits to `runners/codex.py`, `runner_shared.py`, `cli.py`, or `runner_profiles.py`.
- Under-scope: none. Declared `scope_paths` covers all 6 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_runner_parity_capabilities.py tests/test_action_table_runner_parity.py`
- `python3 -m mypy agent_workflows/render_stream.py agent_workflows/verifier_corroboration.py agent_workflows/aw_profile.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Which Codex JSONL item types count as subagent delegation in `verifier_corroboration.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Codex CLI represents multi-agent/subagent collaboration tool calls as `collab_tool_call` items (`item.started` / `item.completed` with `item.type == "collab_tool_call"`). Marking `collab_tool_call` with `delegation=True` matches `task` on OpenCode and `browser_subagent` / `step_type == "subagent"` on Antigravity.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py` output confirming `render_stream` normalizes `"codex"` / `"openai-codex"` and extracts Codex `turn.failed` and top-level `error` messages accurately.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py` output confirming `verifier_corroboration` identifies Codex JSONL logs as `"codex"`, extracts `command_execution`, `file_change`, and `mcp_tool_call` records, and flags `collab_tool_call` as `delegation-present`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_corroboration_profile.py` output confirming `aw_profile` identifies `codex_runipd` / `runners/codex.py` as `"codex"` and extracts steps, tool calls, and token usage from Codex JSONL logs at parity with `oc` and `agy`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_corroboration_profile.py tests/test_runner_parity_capabilities.py tests/test_action_table_runner_parity.py` passing with 0 failures across `oc`, `agy`, and `codex`, and (2) `python3 -m mypy agent_workflows/render_stream.py agent_workflows/verifier_corroboration.py agent_workflows/aw_profile.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Stream normalization, verifier corroboration, deep trace profiling, and the cross-host parity suites all consume the Codex JSONL event contract and driver interface directly.

Execute only after human approval and after child `17tux-bos32` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/83rev-fig13.jsonl`): `agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, `agent_workflows/aw_profile.py`, `tests/test_codex_corroboration_profile.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_action_table_runner_parity.py`, and `.aw/records/plans/pending/20261208-codexrunner-06-83rev-fig13-integrate-codex-stream-normalization-verifier-corroboration.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 83rev-fig13 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 83rev-fig13 --actor <agent/model> --message <summary> --apply` after every validation item passes.

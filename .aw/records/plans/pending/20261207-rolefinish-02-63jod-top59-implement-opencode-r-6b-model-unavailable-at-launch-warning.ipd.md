---
id: 63jod-top59
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/63jod-top59.jsonl; use `aw show 63jod-top59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement OpenCode R-6b model-unavailable-at-launch warning, fallback, and run-state record

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement spec `43hub-hab25` R-6 case B and acceptance criterion A-8 in the OpenCode runner (`agent_workflows/runners/oc.py`): when the host cannot provide a resolved profile's requested model at launch, emit a loud operator warning, durably record the fallback in run state, retry once with the fallback launch without mutating frozen launch options, and let the turn complete without failing the run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Launch-time model-unavailability classifier

- [x] E-01 Add a pure helper `classify_model_unavailable(log_path: Path, requested_model: str) -> tuple[bool, str]` in `agent_workflows/runners/oc.py` that inspects a failed turn log using `render_stream.scan_last_host_error` and plain-text Command-Line Interface (CLI) error lines, returning `(True, reason)` only when the host rejected the requested model at launch before substantive tool or step work completed, and `(False, "")` for ordinary nonzero exits, mid-turn errors, or missing/unreadable logs.
  - Depends on: none
  - Expected outcome: `classify_model_unavailable` accurately identifies structured OpenCode JSON errors (`ProviderModelNotFoundError`, `ModelNotFoundError`, `ModelUnavailableError`, or messages stating the model or provider is not found or unavailable) and plain-text startup errors before any completed tool/step event, while returning `(False, "")` for unrelated nonzero failures and mid-turn failures.
  - Execution state: performed

### Task group 2: Fallback resolution and bounded single-retry launch

- [x] E-02 Refactor `run_opencode` in `agent_workflows/runners/oc.py` to delegate a single spawn pass to `_launch_opencode_once` with an optional launch-override argument `(effective_model, effective_variant, effective_agent)` (leaving frozen `state["options"]` untouched, and overriding `argv` including bypassing `review_effort`, `export_agent_child_env` without falling through to `options.get("model")`, telemetry `extra_context["model"]`, and `open_or_reuse_statusline` `model` and `variant`) and add `_resolve_model_fallback`: when an initial launch with a non-empty `requested_model` exits nonzero without `item.get("turn_bound_expiry")` having fired and `classify_model_unavailable` returns `True`, preserve the failed launch log as `<stem>-model-unavailable<suffix>`, choose the fallback launch (for a verifier turn with a distinct executor `options["model"]`, fall back to the executor's `model`, `variant`, and `agent` with `fallback_source="executor-launch"`; otherwise fall back to the host default by omitting `--model` and `--variant` with `fallback_source="host-default"`), and execute at most one fallback launch.
  - Depends on: E-01
  - Expected outcome: A turn whose requested model is rejected at launch retries exactly once on the fallback launch and returns the fallback turn's `(returncode, session_id, log_path, argv)`; frozen `state["options"]` is never mutated; host-default fallback omits both `--model` and `--variant` (even on review turns with `review_effort`) and does not export the unavailable model to `AW_AGENT_MODEL`, telemetry, or statusline; an ordinary nonzero exit or max-turn expiry does not retry; and a failing fallback stops after the single retry and returns its nonzero exit code.
  - Execution state: performed

### Task group 3: Warning output and durable run-state recording

- [x] E-03 Add `_record_model_fallback` in `agent_workflows/runners/oc.py` and call it before the fallback retry: print a clear warning to `sys.stderr` (honoring `should_color(sys.stderr)`) naming the item `id6`, turn role (`verify` or `execute`), unavailable `requested_model`, fallback target (`fallback_model` or `host-default`), and `reason`; append a `model-unavailable-fallback` record (`at`, `event`, `id6`, `attempt`, `role`, `requested_model`, `fallback_model`, `fallback_source`, `reason`, `initial_log`) to `run_dir / "events.jsonl"` via `append_jsonl`; append the record to `state.setdefault("model_fallbacks", [])` and to `item["attempts"][-1].setdefault("model_fallbacks", [])` when an active attempt exists; and persist via `save_state(run_dir, state)`.
  - Depends on: E-02
  - Expected outcome: Every launch-time model fallback produces a visible stderr warning, a durable `events.jsonl` entry, a durable `state.json` entry on both `state["model_fallbacks"]` and the active attempt record, and a preserved diagnostic log of the failed initial launch.
  - Execution state: performed

### Task group 4: Behavioral tests and core-suite validation

- [x] E-04 Create `tests/test_model_unavailable_fallback.py` with behavioral tests executing `run_opencode` against fake OpenCode scripts to prove: (a) a verifier turn configured via `verify_launch_profile` (such as from `roles["verify"]`) whose model is unavailable at launch warns on stderr, records `model-unavailable-fallback` in `events.jsonl` and `state.json`, preserves the initial log, retries with the executor's launch, leaves frozen `state["options"]` unchanged, and exits 0; (b) an executor turn (and a review turn with `review_effort`) whose model is unavailable falls back to the host default (omitting both `--model` and `--variant` and not exporting the unavailable model into `AW_AGENT_MODEL`), warns, records, and exits 0; (c) an ordinary nonzero exit or mid-turn failure triggers no fallback and writes no fallback record; and (d) when the fallback launch also fails, `run_opencode` performs at most two spawns total and returns the fallback's nonzero exit code. Run `python3 -m pytest tests/test_model_unavailable_fallback.py tests/test_oc_runipd.py` (confirming `0 deselected` and `0 failed`) and bare `python3 -m pytest` (the core behavioral regression tier).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All tests in `tests/test_model_unavailable_fallback.py` and `tests/test_oc_runipd.py` pass with `0 deselected` and `0 failed`, and bare `python3 -m pytest` (the core behavioral regression tier) passes cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runners/oc.py` (`run_opencode`) is the single OpenCode agent-turn subprocess launcher reached by executor turns (`_spawn_executor`), verifier turns (`_spawn_verifier`, `use_verifier_launch=True`), follow-up turns (`_spawn_followup`), and audit turns (`handle_audit_command`, `use_verifier_launch=True`).
- `agent_workflows/render_stream.py` already defines `host_error_of_event` and `scan_last_host_error(log_path)` to extract `(name, message)` from OpenCode JSON `{"type": "error", "error": {"name": ..., "data": {"message": ...}}}` stream events without raising on unreadable or missing logs.
- `agent_workflows/runners/oc.py` builds the initial `argv` using `model_key, variant_key, agent_key = ("verify_model", "verify_variant", "verify_agent") if verify_launch else ("model", "variant", "agent")` and adapts v2 CLI flags via `opencode_cli.adapt_embedded_run_argv`. Frozen `state["options"]` is immutable after `initialize_run` so `resume` replays the exact launch identity.
- `run_dir / "events.jsonl"` records structured events via `append_jsonl(run_dir / "events.jsonl", {"at": utc_now(), "event": ..., "id6": ..., ...})`, and `state.json` is persisted via `save_state(run_dir, state)`.
- `agent_workflows/runners/oc.py` is tested without network or real models by pointing `options["opencode"]` at a temporary executable fake script (pattern used in `tests/test_oc_runipd.py`).
- Tests must assert observable behavior only (no AST, `inspect`, or source-code-pinning tests).

## Findings

| Id | Observation | Impact |
|---|---|---|
| F-01 | Spec `43hub-hab25` R-6 case B and A-8 require that an unprovidable-at-launch model warns, falls back, records the fallback in run state, and does not fail the run; no code implements this in `agent_workflows/runners/oc.py` (executed Set `96fub-git25` explicitly declined A-8). | A valid profile naming a model temporarily unavailable on the host currently causes `run_opencode` to exit nonzero and fail the turn. |
| F-02 | `run_opencode` already handles both executor turns (`use_verifier_launch=False`) and verifier/audit turns (`use_verifier_launch=True`), and `render_stream.scan_last_host_error` already parses OpenCode JSON error events. | Implementing R-6b at the `run_opencode` boundary covers executor, verifier (including `roles["verify"]`), and audit turns with zero extra subprocess overhead on happy-path turns. |
| F-03 | Retrying on a mid-turn error or retrying more than once would mask real failures or risk duplicate side effects. | Detection must require launch-time model unavailability (no completed tool or step work in the failed log) and cap fallback at one retry per turn. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    L1["run_opencode -> _launch_opencode_once (requested_model)"] --> C1{"returncode == 0 or no requested_model?"}
    C1 -->|Yes| OK["Return (rc, session_id, log_path, argv)"]
    C1 -->|No| C2{"classify_model_unavailable(log_path, requested_model)?"}
    C2 -->|No| FAIL["Return original nonzero result"]
    C2 -->|Yes| LOG["Preserve log as <stem>-model-unavailable<suffix>"]
    LOG --> FB{"verify_launch and distinct executor model?"}
    FB -->|Yes| FB1["Fallback: executor launch (executor-launch)"]
    FB -->|No| FB2["Fallback: host default, no --model/--variant (host-default)"]
    FB1 --> REC["_record_model_fallback: stderr warn + events.jsonl + state.json"]
    FB2 --> REC
    REC --> L2["_launch_opencode_once (fallback launch, no second retry)"]
    L2 --> RET["Return fallback (rc, session_id, log_path, argv)"]
```

1. **`agent_workflows/runners/oc.py`**:
   - Add `classify_model_unavailable(log_path: Path, requested_model: str) -> tuple[bool, str]`:
     - Returns `(False, "")` if `not requested_model` or `log_path` does not exist or cannot be read.
     - Scans JSON lines in `log_path`; if any completed tool call (`"type": "tool_use"` with completed state) or finished assistant step (`"type": "step_finish"`) occurred, returns `(False, "")` because the model launched and ran work rather than failing at launch.
     - Checks `render_stream.scan_last_host_error(log_path)` for structured model-unavailable error names (`ProviderModelNotFoundError`, `ModelNotFoundError`, `ModelUnavailableError`) or model/provider-not-found/unavailable messages.
     - Also checks bounded non-JSON stderr/stdout lines in `log_path` for CLI-level startup model errors (e.g., `ProviderModelNotFoundError`, `model not found`, `unknown model`, `model .* is not available`, `provider .* not found`) when the CLI exits before emitting JSON stream events.
     - Returns `(True, bounded_reason)` on match, else `(False, "")`.
   - Add `_resolve_model_fallback(options: Mapping[str, Any], *, verify_launch: bool, requested_model: str, requested_agent: str | None) -> tuple[str | None, str | None, str | None, str]`:
     - When `verify_launch` is `True` and `options.get("model")` is non-empty and differs from `requested_model`, returns `(options["model"], options.get("variant"), options.get("agent"), "executor-launch")`.
     - Otherwise returns `(None, None, requested_agent, "host-default")` (omitting `--model` and `--variant` so OpenCode selects its host default model).
   - Add `_record_model_fallback(...)` to print the warning to `sys.stderr`, append the structured `model-unavailable-fallback` record to `run_dir / "events.jsonl"`, append it to `state.setdefault("model_fallbacks", [])` and to `item["attempts"][-1].setdefault("model_fallbacks", [])` (when `item.get("attempts")` is non-empty), and call `save_state(run_dir, state)`.
   - Extract `_launch_opencode_once` inside `agent_workflows/runners/oc.py` so `run_opencode` passes the requested launch first and, on a launch-time model-unavailable match (only when `not item.get("turn_bound_expiry")`), preserves the initial log file, calls `_record_model_fallback`, and invokes `_launch_opencode_once` once with the fallback `launch_override` without mutating `state["options"]`. When `launch_override` is supplied, `_launch_opencode_once` uses `(effective_model, effective_variant, effective_agent)` directly for `argv` (bypassing `review_effort` on review turns so `"host-default"` truly omits `--variant`), `export_agent_child_env` (never falling through `or options.get("model")` onto the unavailable model), telemetry `extra_context["model"]`, and `open_or_reuse_statusline` `model` and `variant` (bypassing `runner_shared.launch_model_for_role(options, ...)` and `options.get(variant_key)`).
2. **`tests/test_model_unavailable_fallback.py`**:
   - New dedicated behavioral test module using temporary fake `opencode` scripts (recording invoked argv per call, returning structured JSON `ProviderModelNotFoundError` or plain-text CLI error on the unavailable model and succeeding on the fallback launch) to test all four scenarios listed in E-04, plus unit-level behavioral tests of `classify_model_unavailable` over structured JSON errors, plain-text errors, mid-turn failures, and unrelated errors.

## Deferred / out of scope (with reason)

- Antigravity (`agent_workflows/runners/agy.py`) and Kiro (`agent_workflows/runners/kiro.py`) launch-time model fallback: spec `43hub-hab25` and backlog `98kes-mej24` scope the live `roles["verify"]` / R-6b launch fallback consumer to OpenCode; extending fallback to other hosts is separate host-adapter work.
  - Carrier-Declined: deliberate OC-only scope boundary stated in backlog `98kes-mej24`; extending launch fallback to other hosts is separate work if later requested.
- Pre-launch `opencode models` probing before every turn: deliberately avoided because probing adds subprocess latency to every happy-path turn and can falsely reject private or custom models absent from a stale local catalog.
  - Carrier-Declined: rejected design alternative (see OQ-01), not deferred work.
- CLI `set-role`/`clear-role` commands: owned by sibling child `77daj-nez85`.
  - Carrier: 77daj-nez85
  - Carrier-Evidence: .aw/records/plans/executed/20261207-rolefinish-01-77daj-nez85-add-aw-profile-set-role-and-clear-role-cli-commands-and-sche.ipd.md
- R-7 test, `docs/runner-profiles.md` roles documentation, and spec `43hub-hab25` amendments: owned by sibling child `96yih-ruc33`.
  - Carrier: 96yih-ruc33

## Scope check

- Over-scope: none. Only `agent_workflows/runners/oc.py` and the new test module `tests/test_model_unavailable_fallback.py` are modified.
- Under-scope: none within R-6b / A-8; `run_opencode` is the single launch seam for executor, verifier, follow-up, and audit turns on OpenCode.

## Required tests / validation

- Targeted suites (confirming `0 deselected` and `0 failed` under default `addopts`):
  - `python3 -m pytest tests/test_model_unavailable_fallback.py tests/test_oc_runipd.py`
- Core behavioral regression tier (bare `python3 -m pytest`, the runner merge gate per `CONTRIBUTING.md` and `GEMINI.md` Rule 5):
  - `python3 -m pytest`
- Leak check: `aw sanitize --agent`.

## Spec / documentation sync

- Updating `docs/runner-profiles.md` to document the OpenCode R-6b fallback behavior and amending spec `43hub-hab25` Section 4.4, R-6, A-8, and Section 10 are owned by sibling child `96yih-ruc33`, which depends on `executed:63jod-top59`.

## Open questions

### OQ-01: Should R-6b detect model unavailability reactively from the failed launch or proactively via `opencode models` before every launch?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Reactively from the failed launch (nonzero exit with launch-time model-unavailable error in the turn log before substantive tool/step work). Proactive `opencode models` polling adds subprocess overhead to every healthy turn, fails when the catalog cache is unavailable, and can falsely reject custom or private provider models. Reactive detection adds zero overhead to healthy turns, catches real host refusals, and preserves the initial failed log as diagnostic evidence.

### OQ-02: What is the fallback target when a verifier profile's model is unavailable at launch?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: When `use_verifier_launch=True` with a separate `verify_launch_profile` and the executor has a distinct `options["model"]`, fall back to the executor's launch (`fallback_source="executor-launch"`), matching the shipped behavior when `verify_with` is absent ("the verifier uses the executor's own launch"). When the executor has no model or names the same unavailable model (and for any executor turn), fall back to the host default by omitting `--model` and `--variant` (`fallback_source="host-default"`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted test output from `tests/test_model_unavailable_fallback.py` (created in E-04) verifying `classify_model_unavailable` matches structured JSON model-unavailable errors and plain-text startup errors and rejects mid-turn and unrelated errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_model_unavailable_fallback.py
    [gw4] [ 10%] PASSED tests/test_model_unavailable_fallback.py::ClassifyModelUnavailableTests::test_allows_step_start_without_completed_work
    [gw1] [ 20%] PASSED tests/test_model_unavailable_fallback.py::ClassifyModelUnavailableTests::test_rejects_mid_turn_failure_after_step_finish_or_completed_tool
    [gw5] [ 30%] PASSED tests/test_model_unavailable_fallback.py::ClassifyModelUnavailableTests::test_matches_structured_json_error_names_and_messages
    [gw0] [ 40%] PASSED tests/test_model_unavailable_fallback.py::ClassifyModelUnavailableTests::test_matches_plain_text_cli_startup_errors_including_ansi
    [gw4] [ 50%] PASSED tests/test_model_unavailable_fallback.py::ClassifyModelUnavailableTests::test_rejects_unrelated_errors_empty_model_and_missing_logs
    ============================== 10 passed in 3.30s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted test output from `tests/test_model_unavailable_fallback.py` (created in E-04) executing `run_opencode` showing single-retry fallback to executor launch for verifier turns, host-default fallback for executor turns, preserved `<stem>-model-unavailable<suffix>` log, unchanged frozen `state["options"]`, no retry on unrelated nonzero exit, and cap at two spawns when fallback fails.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_model_unavailable_fallback.py
    [gw5] [ 60%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_verifier_without_distinct_executor_model_falls_back_to_host_default
    [gw2] [ 70%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_verifier_unavailable_model_falls_back_to_executor_launch
    [gw3] [ 80%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_executor_and_review_turns_fall_back_to_host_default_omitting_model_and_variant
    [gw2] [ 90%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_ordinary_nonzero_and_mid_turn_failure_do_not_fallback
    [gw3] [100%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_failing_fallback_caps_at_two_spawns_and_returns_fallback_exit_code
    ============================== 10 passed in 3.30s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted test output from `tests/test_model_unavailable_fallback.py` (created in E-04) asserting the emitted stderr warning text, the `model-unavailable-fallback` record in `run_dir / "events.jsonl"`, and the persisted `model_fallbacks` list in `state.json` on both `state` and the active attempt.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_model_unavailable_fallback.py
    [gw2] [ 70%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_verifier_unavailable_model_falls_back_to_executor_launch
    [gw3] [ 80%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_executor_and_review_turns_fall_back_to_host_default_omitting_model_and_variant
    [gw5] [ 60%] PASSED tests/test_model_unavailable_fallback.py::RunOpencodeModelUnavailableFallbackTests::test_verifier_without_distinct_executor_model_falls_back_to_host_default
    ============================== 10 passed in 3.30s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest tests/test_model_unavailable_fallback.py tests/test_oc_runipd.py` (confirming `0 deselected` and `0 failed`), bare `python3 -m pytest` (confirming the core behavioral regression tier passes cleanly), and `aw sanitize --agent` reporting `clean`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_model_unavailable_fallback.py tests/test_oc_runipd.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    189 passed in 19.12s

    $ aw suite
    NOTE: 9521 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    3922 passed, 1 skipped, 11 warnings in 86.27s (0:01:26)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11520,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is `to-review` and requires `/plan-review` followed by explicit human approval before execution. An executing agent must not self-approve and must not hand-write a `Readiness` field.

Execution contract:
- Open questions: all open questions are resolved (`OQ-01` and `OQ-02` resolved); no blocking decision remains before execution.
- Lifecycle ownership (conditional): in a standalone or hand-run session outside a managed worker lane, run `aw ipd begin 63jod-top59 --actor <actor>` before editing code and finalize with `aw ipd finalize 63jod-top59 --actor <actor> -m "<summary>" --apply` only after every `E-*` is `performed`, every `V-*` carries pasted evidence and `Result: pass`, and `aw ipd lint --phase pre-transition` conforms. In a runner-managed worker lane (`AW_EXECUTION_ROLE=worker`), do not invoke `aw ipd begin` or `aw ipd finalize` (both refuse with `AW-LIFECYCLE-ROLE-001`); write the required lane-relative outcome JSON and let the driver perform lifecycle transitions from the coordinator role. Never hand-run `git mv` to `executed/`.
- Commit only files changed for this plan (declared `scope_paths`, inspected with `aw show 63jod-top59`) through `aw commit 63jod-top59 -- <paths>`; never use `git add -A`, `-a`, or `git push`. Any authorized out-of-scope edit or unmodified declared path requires explicit `--scope-reason` or `--scope-ack` at finalize.
- Verify the staged set with `git diff --cached --name-only` before any raw commit fallback and re-verify after any failed hook.
- Paste actual command output for every `V-*` item above; never claim a test passed without running it.

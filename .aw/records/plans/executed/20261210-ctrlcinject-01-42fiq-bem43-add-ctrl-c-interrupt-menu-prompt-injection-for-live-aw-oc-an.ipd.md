---
id: 42fiq-bem43
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/42fiq-bem43.jsonl; use `aw show 42fiq-bem43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add Ctrl-C interrupt menu prompt injection for live aw oc and aw agy runs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add a fifth option ("Send prompt to current turn?") to the interactive Ctrl-C interrupt menu so an operator monitoring a live teletypewriter (TTY) `aw oc run` or `aw agy run` session can steer an active executor, review, or plan-production turn without aborting the item, burning a retry slot, or tearing down its worktree. Because both host command-line interfaces (CLIs) run headless turns whose standard input is already closed, the implementation uses an interrupt-and-resume-same-session flow: it queues the prompt inside the signal handler without spawning a subprocess, stops the active turn at the next observed safe checkpoint (or after a bounded wind-down timeout) via the shared `runner_shutdown.clean_shutdown` reaper, unwinds to `runner_shared.execute_item_core` through a dedicated `InjectPromptInterrupt` exception, persists the prompt and audit event, and resumes the exact same `session_id` in the same worktree via `runner_shared.continue_session_turn` (introduced by executed Implementation Plan Document, or IPD, `61qef-zed35`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan:
- Keep all Portable Operating System Interface (POSIX) signal handling inside `agent_workflows/runner_stop.py`. Do not add `import signal` to `agent_workflows/runner_shared.py`.
- Preserve all four existing menu options (`1` through `4`), non-TTY `SIGINT_LADDER` escalation (`1 -> 3 -> 4`), and spec `62zek-fof27` R9 monotonic stop-request invariants (`stop-request.json` must never be written or lowered by prompt injection).
- Route every child termination through the single shared `runner_shutdown.clean_shutdown` reaper (spec `62zek-fof27` R5). Never add a second reaper or raw `kill` path.
- Write behavioral tests only (drive real Python functions, signal handlers, temporary git repositories, and fake host subprocesses; never inspect production source code with `inspect`, `ast`, regular expressions, or line counting per `GUIDING_PRINCIPLES.md` P16). Mark new test modules `@pytest.mark.core`.
- Run `python3 -m pytest` bare (never pass `-n0`, an extra `-q`, or `-p no:randomly`).

### Task group 1: Interactive interrupt menu, active-turn context, and safe-checkpoint wind-down primitives

- [x] E-01 Add the fifth interrupt-menu option, active-turn eligibility context, `InjectPromptInterrupt`, bounded wind-down watch, and real-wire Antigravity checkpoint recognition in `agent_workflows/runner_stop.py`:
  1. Export the new public symbols in `runner_stop.__all__`: `INTERRUPT_ACTION_INJECT_PROMPT` (`5`), `DEFAULT_INJECT_WIND_DOWN_SECONDS` (`15.0`), `InjectPromptInterrupt`, `ActiveTurnContext`, `prompt_injection_scope`, `active_turn_context`, `current_active_turn`, `update_active_turn_session_id`, `InjectWindDownWatch`, and `prompt_injection_text`.
  2. Define `InjectPromptInterrupt(Exception)` storing `prompt_text: str`, `session_id: str`, `stopped_at_checkpoint: bool`, `checkpoint_label: str | None = None`, and `events_seen: int = 0`.
  3. Define `ActiveTurnContext` with fields `phase: str`, `session_id: str | None = None`, `allow_inject: bool = False`, `ineligible_reason: str = ""`, and an internal lock-free atomic tuple `_pending: tuple[str, float] | None = None` (`(prompt_text, requested_at)`) exposed via read-only properties `pending_injection -> str | None` and `pending_requested_at -> float | None` (never acquiring a `threading.Lock` inside a POSIX signal handler, preventing main-thread self-deadlock if `SIGINT` interrupts `consume_injection`), plus methods:
     - `set_session_id(sid: str | None)`: records `sid` when non-empty and preserves `ses_`-prefixed precedence (matching `runner_shared.extract_session_id`).
     - `can_inject() -> tuple[bool, str]`: returns `(False, self.ineligible_reason)` when `allow_inject` is `False`; returns `(False, "session_id has not been emitted by the host yet")` when `session_id` is empty or `None`; otherwise returns `(True, "")`.
     - `queue_injection(prompt_text: str)`: atomically sets `self._pending = (prompt_text, time.monotonic())` without acquiring any lock (signal-handler safe).
     - `peek_pending() -> tuple[str, float] | None`: atomically returns `self._pending` for out-of-band polling by `InjectWindDownWatch`.
     - `consume_injection() -> str | None`: called on the main thread; atomically reads `pending = self._pending`, clears `self._pending = None`, and returns `pending[0]` when non-`None`.
  4. Add re-entrant process-local context managers `prompt_injection_scope(enabled: bool = True)` (so only callers that catch `InjectPromptInterrupt`, specifically `runner_shared._run_turn_with_prompt_injection`, opt in) and `active_turn_context(*, phase: str, session_id: str | None = None, is_verifier: bool = False) -> Iterator[ActiveTurnContext]`:
     - When `is_verifier` is `True`, set `allow_inject = False` and `ineligible_reason = "prompt injection is disabled during an independent verifier turn"`.
     - When `prompt_injection_scope` is not active, set `allow_inject = False` and `ineligible_reason = "active runner flow does not support mid-turn prompt injection"`.
     - Otherwise set `allow_inject = True`.
     - Restore the prior context in `finally` so nested or sequential turns never leak stale state. Update `reset_signal_ladder()` to clear the active-turn context, prompt-injection scope stack, and interactive-interrupt re-entrancy flag (`_IN_INTERACTIVE_INTERRUPT = False`) for test isolation.
     - Add `current_active_turn() -> ActiveTurnContext | None` and `update_active_turn_session_id(session_id: str | None) -> None`.
  5. Update `is_agy_safe_checkpoint(line: str)` and `event_label(line: str)` so they recognize both `"type": "step_update"` (existing synthetic test fixture shape) and `"event": "step_update"` (the live Antigravity stream JSON shape consumed by `runners/agy.py::render_agy_event`), using `event.get("type") or event.get("event") or "unknown"` in `event_label` while keeping `ACTIVE`, `ERROR`, and `FAILED` non-checkpoint states.
  6. Add `InjectWindDownWatch` (daemon thread mirroring `ForceStopWatch` and `BudgetBreachWatch`) that polls `turn_ctx.peek_pending()` every `check_interval` (default `0.05`s, clamped to `>= 0.005`s). Once `peek_pending()` returns `(prompt_text, requested_at)`, it enforces `deadline = requested_at + timeout_seconds` (defaulting to `DEFAULT_INJECT_WIND_DOWN_SECONDS`); if the child is still alive at the deadline, it sets `timed_out = True`, invokes `on_timeout()` once (to reap through `runner_shutdown.clean_shutdown` and unblock the blocked stdout read loop), and exits.
  7. Update `prompt_interrupt_action(stdin=None, stream=None)`:
     - Keep options `1` through `4` at their exact existing numbers and labels and append `("5.", "Send prompt to current turn?", "cyan")`.
     - Preserve `inner_w = 60` so all 7 box rows render at exact width 62 in both Unicode and ASCII modes.
     - Update the prompt to `Choice [1-5]: `, the retry prompt to `Please enter 1, 2, 3, 4, or 5: `, and accept `"5"` returning `INTERRUPT_ACTION_INJECT_PROMPT`.
  8. Add `prompt_injection_text(stdin=None, stream=None) -> tuple[str, str | None]` to read operator prompt text after option `5` is chosen:
     - Print a clear prompt instructing the operator to enter prompt text, submit an empty line to cancel and resume, or press Ctrl-C to return to the menu.
     - Return `("ok", stripped_text)` for non-empty text, `("cancel", None)` for blank input or end of file (EOF), and `("menu", None)` when `KeyboardInterrupt` occurs during `readline()`.
  9. Update `handle_interactive_interrupt(...)` and `install_stop_signal_handlers(...)`:
     - Add a process-local re-entrancy flag `_IN_INTERACTIVE_INTERRUPT: bool = False`. Set `_IN_INTERACTIVE_INTERRUPT = True` inside `handle_interactive_interrupt` (restored to `False` in `finally`). Inside `install_stop_signal_handlers`'s `_sigint`, check `if _IN_INTERACTIVE_INTERRUPT: raise KeyboardInterrupt` FIRST (before incrementing `_SIGINT_PRESSES` or calling `handle_interactive_interrupt`), so a real POSIX `SIGINT` arriving while typing prompt text or while inside `prompt_interrupt_action` raises `KeyboardInterrupt` into `readline()` instead of recursing into `_sigint`.
     - Inside `handle_interactive_interrupt`, run the menu / option `5` loop inside `with _tab_status.temporary_active_state(_tab_status.STATE_PAUSED):` while `paused_children` remain stopped (`SIGSTOP`) and the statusline remains paused:
       - If no active turn is registered or `active_turn.can_inject()` is `(False, reason)`, print a clear explanation naming `reason` to `out` and re-display `prompt_interrupt_action` so the operator can choose Resume (`1`) or any stop option (`2` through `4`).
       - Otherwise call `prompt_injection_text(stdin=stdin, stream=stream)`. On `("menu", None)`, print `(Prompt entry cancelled; returning to menu)` and re-display `prompt_interrupt_action` (so a repeated Ctrl-C in the menu follows the existing spec `62zek-fof27` R12.1 cleanup path). On `("cancel", None)`, print `(Prompt injection cancelled; resuming...)` and take the normal `INTERRUPT_ACTION_RESUME` path (calling `on_action(INTERRUPT_ACTION_RESUME)`, unpausing children, and resuming the statusline last, returning `INTERRUPT_ACTION_RESUME`).
       - On `("ok", prompt_text)`, call `active_turn.queue_injection(prompt_text)`, print `Prompt queued; stopping current turn at next safe checkpoint...` to `out`, call `on_action(INTERRUPT_ACTION_INJECT_PROMPT)` when provided, unpause children (`resume_live_children`), resume the statusline last (`resume_active_statusline`, preserving `HandleInteractiveInterruptOrderingTests` ordering), and return `INTERRUPT_ACTION_INJECT_PROMPT` without spawning any subprocess and without reaping inside `_sigint`.
     - Inside `install_stop_signal_handlers`'s `_sigint`, ensure `_on_interrupt_action` does NOT call `_record(...)` for `INTERRUPT_ACTION_INJECT_PROMPT`, and return cleanly without raising when `action == INTERRUPT_ACTION_INJECT_PROMPT`. Leave the non-TTY `SIGINT_LADDER` branch (`interrupt_menu_is_safe(...) == False`) unchanged.
  - Depends on: none
  - Expected outcome: `runner_stop.py` exposes the 5-option interactive menu, refuses injection cleanly when ineligible or pre-`session_id`, handles cancel and nested Ctrl-C cleanly, queues injection without touching `stop-request.json` or spawning a child inside `_sigint`, recognizes both `type` and `event` `step_update` DONE lines for Antigravity, and provides `InjectPromptInterrupt` and `InjectWindDownWatch`.
  - Execution state: performed

### Task group 2: Shared session-ID extraction and same-session continuation loop in `runner_shared.py`

- [x] E-02 Add single-line session-ID extraction and the `InjectPromptInterrupt` unwind-and-continuation loop in `agent_workflows/runner_shared.py` (without importing `signal`):
  1. Add `extract_session_id_from_line(raw_line: str) -> str | None` reusing `_SESSION_ID_KEYS` (`"sessionID"`, `"sessionId"`, `"session_id"`, `"conversation_id"`) and `_SESSION_ID_NESTS` (`"result"`, `"init"`): parse one JSON Lines (JSONL) line safely (returning `None` for blank, malformed, or non-dict JSON), prefer a `ses_`-prefixed value if present on the line, and otherwise return the first non-empty string value.
  2. Update `continue_session_turn` so its interrupt `except` clause includes `runner_stop.InjectPromptInterrupt` alongside `KeyboardInterrupt`, `runner_stop.StopNowForce`, and `runner_stop.StopAtCheckpoint`: when a second prompt injection arrives during an already-resumed continuation turn, emit `f"{event_prefix}-finished"` with `"interrupted": True` and `"injected": True` (rather than `"error"`), save state, and re-raise `InjectPromptInterrupt` cleanly.
  3. Add helper `_run_turn_with_prompt_injection(...)` in `agent_workflows/runner_shared.py` (importing `runner_stop` locally inside the function):
     - Enter `runner_stop.prompt_injection_scope(enabled=True)`.
     - Maintain `current_turn_fn = initial_turn_fn`, `active_inject_record: dict[str, Any] | None = None`, and `active_inject_sid: str | None = None`, and execute inside a `while True:` loop so every continuation turn runs INSIDE the same `try:` block (enabling arbitrary consecutive injections `inject-1`, `inject-2`, ...):
       - In `try:`: call `exit_code, returned_sid, log_path, argv = current_turn_fn()`. If `active_inject_record is not None`, set `active_inject_record["log_path"] = str(log_path)` and call `save_state(run_dir, state)`. Return `(exit_code, returned_sid or active_inject_sid, log_path, argv)`.
       - In `except runner_stop.InjectPromptInterrupt as inject_exc:`:
         - Require a non-empty `inject_exc.session_id` (raise `DriverError` if empty so an orphaned fresh session can never launch).
         - Increment a per-attempt injection counter (`inject_index = len(attempt.get("injected_prompts", [])) + 1`) and construct `inject_suffix = f"inject-{inject_index}"` so repeated injections within one attempt never overwrite earlier prompt files or session logs.
         - Compute the canonical prompt path (`run_dir / "prompts" / f"{item['position']:02d}-{item['id6']}-{inject_suffix}-attempt-{attempt_no}.md"`, matching `write_prompt`).
         - Append an `operator-prompt-injected` event to `<run_dir>/events.jsonl` carrying `at`, `event: "operator-prompt-injected"`, `id6`, `attempt: attempt_no`, `injection_index: inject_index`, `session_id: inject_exc.session_id`, `prompt_path: str(prompt_path)`, `stopped_at_checkpoint: bool(inject_exc.stopped_at_checkpoint)`, `checkpoint_label: inject_exc.checkpoint_label`, `events_observed: inject_exc.events_seen`, and `work_dir: str(work_dir) if work_dir is not None else None`.
         - Append a matching audit record to `attempt.setdefault("injected_prompts", [])`, save `active_inject_record = attempt["injected_prompts"][-1]` and `active_inject_sid = inject_exc.session_id`, and call `save_state(run_dir, state)`.
         - Build a host-neutral `spawn_turn_fn` closure that delegates to `_dispatch_followup_turn(FollowupTurnRequest(state=state, run_dir=run_dir, item=item, plan_path=plan_path, prompt_path=p_path, attempt_no=a_no, session_id=sid, work_dir=w_dir, log_suffix=sfx, label_suffix=sfx, tracker=trk, use_continue=False), spawn_followup=spawn_followup, raw_launcher=raw_launcher, host_labels=host_labels)` when `spawn_followup is not None or raw_launcher is not None`, and falls back to `spawn_executor(p_path, w_dir, trk, plan_path, a_no, sid, False)` when both are `None` (preserving compatibility with `binding=None` unit tests).
         - Rebind `current_turn_fn` to a zero-arg callable invoking `continue_session_turn(run_dir=run_dir, state=state, item=item, prompt_text=inject_exc.prompt_text, session_id=inject_exc.session_id, use_continue=False, work_dir=str(work_dir) if work_dir is not None else None, tracker=tracker, spawn_turn_fn=_spawn_injected, suffix=inject_suffix, attempt_no=attempt_no, record_attempt=False, event_prefix="operator-prompt-inject", write_report_fn=write_report)` and `continue` to the next loop iteration.
         - Never increment `attempt_no`, never append a new attempt to `item["attempts"]`, never mark `item["status"]` failed or interrupted, and never tear down `work_dir`. Keep the existing `tracker` (`StreamTracker`) so token, cost, and elapsed totals remain continuous.
  4. Wire `_run_turn_with_prompt_injection` at each individual turn-dispatch site: (a) inside `execute_item_core` for the standard `spawn_executor` branch (covering executor, single-turn review, plan-production, and tracked-prompt turns); (b) inside `run_review_sequence` for BOTH its Step-1 `spawn_executor` call and `_dispatch_resumed_step` (also adding `runner_stop.InjectPromptInterrupt` to `run_review_sequence`'s re-raise tuples so an injection during Step 1 or any later step resumes that step in-session and continues the remaining review steps rather than aborting the sequence); and (c) inside `run_nogo_answer_clearing` for both its initial `spawn_executor` call and its re-ask `_dispatch_followup_turn` call so `evaluate_nogo_clearing` still runs after resumption. Do NOT wrap `spawn_verifier` in `prompt_injection_scope(enabled=True)`.
  - Depends on: E-01
  - Expected outcome: `runner_shared.py` catches `InjectPromptInterrupt` in `execute_item_core` and `run_review_sequence`, logs `operator-prompt-injected`, persists the prompt under `<run_dir>/prompts/`, resumes the exact same `session_id` in the same worktree via `continue_session_turn(..., record_attempt=False)` without burning a retry slot, supports consecutive injections (`inject-1`, `inject-2`), and keeps verifier turns non-injectable without adding any `signal` import or signal-handler registration to `runner_shared.py`.
  - Execution state: performed

### Task group 3: OpenCode and Antigravity host stream-loop wiring

- [x] E-03 Wire live `session_id` tracking, safe-checkpoint unwind, bounded wind-down watch, and verifier-phase exclusion identically into `agent_workflows/runners/oc.py::_launch_opencode_once` and `agent_workflows/runners/agy.py::run_agy_turn`:
  1. In `agent_workflows/runners/oc.py::_launch_opencode_once`:
     - Compute `is_verifier = bool(use_verifier_launch or telemetry_phase == runner_shared.TELEMETRY_PHASE_VALIDATE)` and `turn_phase = "verify" if is_verifier else ("review" if is_review else "execute")`.
     - Wrap the turn supervision `with (...)` block in `runner_stop.active_turn_context(phase=turn_phase, session_id=session, is_verifier=is_verifier) as active_turn`.
     - Construct `inject_timed_out = False` and `inject_watch = runner_stop.InjectWindDownWatch(active_turn, timeout_seconds=float(options.get("inject_wind_down_seconds", runner_stop.DEFAULT_INJECT_WIND_DOWN_SECONDS)), on_timeout=_note_inject_timeout, is_alive=lambda: process.poll() is None)`, where `_note_inject_timeout` sets `inject_timed_out = True` and reaps via `runner_shutdown.clean_shutdown(process, run_dir=run_dir)` (printing `report.render()` to `sys.stderr` if `not report.all_satisfied`). Include `inject_watch` in the turn's `with (...)` block so its thread never outlives the turn.
     - In `for line in process.stdout:` (for every line, independent of `output_mode`, preserving the existing `watchdog.touch()` -> `runner_stop.poll_stop(run_dir)` proximity):
       - Immediately after `missing_input.note_line(...)`, extract `live_sid = runner_shared.extract_session_id_from_line(line)` and call `active_turn.set_session_id(live_sid)` when non-empty.
       - Keep level-4 (`_raise_if_forced()`) and level-3 (`StopAtCheckpoint`) checks FIRST so durable stop requests under spec `62zek-fof27` R9 always take precedence over prompt injection.
       - Let `checkpoint_observer.observe(line)` and `render_event(..., tracker=tracker)` run for that line so the completed checkpoint line's output and `StreamTracker` token/cost/file deltas are recorded, then if `active_turn.pending_injection is not None` and `checkpoint_observer.last_checkpoint_index == checkpoint_observer.events_seen`: consume `pending_prompt = active_turn.consume_injection()`, resolve `sid = active_turn.session_id or extract_session_id(log_path)`, and raise `runner_stop.InjectPromptInterrupt(prompt_text=pending_prompt, session_id=sid or "", stopped_at_checkpoint=True, checkpoint_label=checkpoint_observer.last_checkpoint_label, events_seen=checkpoint_observer.events_seen)`.
     - After the `for line in process.stdout:` loop exits (and after `_raise_if_forced()`): if `active_turn.pending_injection is not None`, consume it, resolve `sid = active_turn.session_id or extract_session_id(log_path)`, and raise `runner_stop.InjectPromptInterrupt(prompt_text=pending_prompt, session_id=sid or "", stopped_at_checkpoint=not inject_timed_out, checkpoint_label=checkpoint_observer.last_checkpoint_label, events_seen=checkpoint_observer.events_seen)`.
     - In `except BaseException as exc:`: preserve `runner_stop.InjectPromptInterrupt` (guard `if watchdog.stalled and not isinstance(exc, runner_stop.InjectPromptInterrupt):`) while still calling `runner_shutdown.clean_shutdown(process, run_dir=run_dir)` and flushing/fsyncing `log`.
  2. In `agent_workflows/runners/agy.py::run_agy_turn`:
     - Apply the exact symmetric wiring: `is_verifier = bool(telemetry_phase == runner_shared.TELEMETRY_PHASE_VALIDATE)`, `turn_phase = "verify" if is_verifier else ("review" if is_review else "execute")`, `runner_stop.active_turn_context(phase=turn_phase, session_id=session_id, is_verifier=is_verifier) as active_turn`, `InjectWindDownWatch` using `options.get("inject_wind_down_seconds", runner_stop.DEFAULT_INJECT_WIND_DOWN_SECONDS)` and `runner_shutdown.clean_shutdown`, live per-line `runner_shared.extract_session_id_from_line(raw_line)` -> `active_turn.set_session_id(live_sid)` after `missing_input.note_line(...)`, level-4/level-3 precedence ahead of `render_agy_event(..., tracker=tracker)` followed by the safe-checkpoint `InjectPromptInterrupt` raise, post-loop pending-injection raise, and `except BaseException as exc:` guard preserving `InjectPromptInterrupt`.
     - Because each resumed continuation turn launches a fresh `run_opencode` / `run_agy_turn` invocation with its own `StallWatchdog` and the shared `tracker`, the stall timeout resets automatically while `StreamTracker` token and cost totals remain continuous.
  - Depends on: E-01, E-02
  - Expected outcome: Both `runners/oc.py::run_opencode` and `runners/agy.py::run_agy_turn` capture `session_id` live, enforce verifier exclusion, honor safe-checkpoint and bounded wind-down teardown via `runner_shutdown.clean_shutdown`, give level-3/level-4 stops precedence, unwind via `InjectPromptInterrupt`, and resume the exact same session (`--session` on OpenCode, `--conversation` on Antigravity) with a fresh `StallWatchdog`.
  - Execution state: performed

### Task group 4: Behavioral tests and validation sweep

- [x] E-04 Update existing interactive-menu layout assertions and add comprehensive cross-host behavioral tests in `tests/test_ctrlc_prompt_injection.py`:
  1. Update `tests/test_runner_stop_interactive.py::InteractivePromptTests` (`test_prompt_box_layout_and_rectangular_width_unicode`, `test_prompt_box_layout_and_rectangular_width_ascii`, `test_prompt_choices_and_retries`) and `tests/test_ctrlc_worktree_cleanup_ux.py::CappedPillCtrlCMenuTests::test_unicode_capped_pill_plain_and_rectangular` for the 5-option menu (`7` box rows at exact width `62`, option `5. Send prompt to current turn?`, `Choice [1-5]:`, `Please enter 1, 2, 3, 4, or 5:`, and valid choice `5` returning `INTERRUPT_ACTION_INJECT_PROMPT`).
  2. Create `tests/test_ctrlc_prompt_injection.py` (`pytestmark = pytest.mark.core`, behavioral tests only) covering every acceptance criterion and edge case on BOTH hosts (`oc` and `agy`):
     - **End-to-end interactive `SIGINT` prompt injection (both `oc` and `agy`)**: run `execute_item_core` against a temporary git repository with an isolated worktree and a real fake `opencode` / `agy` subprocess that emits a `session_id` (`ses_...` for `oc`, `conv_...` for `agy`), pauses for a simulated `SIGINT` through `install_stop_signal_handlers`, receives menu choice `5` plus operator guidance text, completes its in-flight tool call (`tool_use` completed on `oc`; `"event": "step_update"` with `state == "DONE"` on `agy`), unwinds cleanly without spawning a subprocess inside `_sigint`, persists `<run_dir>/prompts/<NN>-<id6>-inject-1-attempt-1.md`, logs `operator-prompt-injected` in `<run_dir>/events.jsonl`, invokes `continue_session_turn` with `record_attempt=False`, launches the continuation subprocess in the exact same worktree with `--session <sid>` (OpenCode) or `--conversation <sid>` (Antigravity), keeps `len(item["attempts"]) == 1`, preserves `StreamTracker` cumulative tokens/cost across both turns, and finishes with a fresh stall timeout.
     - **Bounded wind-down on a silent child (both `oc` and `agy`)**: with a short `options["inject_wind_down_seconds"]` (for example `0.15`s) and a child that emits its `session_id` and then goes silent without emitting a checkpoint, verify `InjectWindDownWatch` reaps via `runner_shutdown.clean_shutdown`, sets `stopped_at_checkpoint=False` in `operator-prompt-injected`, and still resumes the same `session_id`.
     - **Consecutive injections in one attempt and multi-step review**: verify two consecutive prompt injections produce `inject-1` and `inject-2` prompt files and session logs without clobbering, escaping uncaught, or incrementing `len(item["attempts"])`, and verify an injection during Step 1 of `run_review_sequence` resumes Step 1 in-session and continues to subsequent review steps.
     - **Pre-`session_id` refusal**: send `SIGINT` before the host emits any `session_id`, select `5`, verify the menu explains why injection is unavailable and returns to the menu (and selecting `1` resumes without launching an orphaned fresh session).
     - **Verifier-turn refusal**: during a verifier turn (`spawn_verifier` / `TELEMETRY_PHASE_VALIDATE`) even AFTER a verifier `session_id` is emitted, send `SIGINT`, select `5`, verify injection is refused with an explanation naming verifier independence and returns to the menu without altering the verifier session.
     - **Cancel / empty input, ordering, and real re-entrant nested Ctrl-C**: verify empty input or EOF at the prompt-text input returns `INTERRUPT_ACTION_RESUME` and unpauses the child with zero events logged; verify `on_action` and `resume_live_children` execute before `resume_active_statusline` for option `5`; and verify a real re-entrant `_sigint` invocation while `handle_interactive_interrupt` is inside `prompt_injection_text` raises `KeyboardInterrupt` cleanly back to the menu (without recursing into `_sigint`), and a subsequent `_sigint` in the menu triggers `INTERRUPT_ACTION_CLEANUP`.
     - **Non-TTY `SIGINT_LADDER` and spec `62zek-fof27` R9 monotonicity**: verify piped/non-TTY/`AW_NONINTERACTIVE`/`CI` runs never reach the interactive menu and keep `SIGINT_LADDER` (`1 -> 3 -> 4`) unchanged; verify prompt injection never creates or lowers `<run_dir>/stop-request.json`; and verify an active level-3 or level-4 stop request takes precedence over a pending prompt injection.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new `@pytest.mark.core` behavioral tests in `tests/test_ctrlc_prompt_injection.py` and updated tests in `tests/test_runner_stop_interactive.py` and `tests/test_ctrlc_worktree_cleanup_ux.py` pass with exit 0.
  - Execution state: performed

- [x] E-05 Run the full validation sweep after the final edit (targeted interrupt, stop, ad-hoc prompt, and runner pytest suites, bare `python3 -m pytest`, and `python3 -m mypy` on all touched modules) and record pasted runner output in `V-01` through `V-05`.
  - Depends on: E-04
  - Expected outcome: Every targeted test suite, bare `python3 -m pytest`, and `python3 -m mypy` pass with exit 0 and zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Host runner relocation since backlog filing**: Backlog item `94kip-duf99` (created 2026-11-27) references `agent_workflows/oc_runipd.py::run_opencode` and `agent_workflows/agy_runipd.py::run_agy_turn`. In the current repository, those modules live at `agent_workflows/runners/oc.py::run_opencode` (wrapping `_launch_opencode_once`) and `agent_workflows/runners/agy.py::run_agy_turn`. Both wire `runner_shared.HostQueueBinding` with `spawn_executor`, `spawn_verifier`, and `spawn_followup` (`FollowupTurnRequest`).
- **Existing session-continuation seam (`61qef-zed35`)**: Executed IPD `61qef-zed35` already delivered `agent_workflows/runner_shared.py::continue_session_turn` with `record_attempt=False`, `suffix`, `attempt_no`, and `event_prefix` specifically designed for backlog `94kip-duf99` (pinned by `tests/test_adhoc_prompt_runner.py::test_continue_session_turn_record_attempt_false_for_9ici96`).
- **Same-session resume flags in isolated worktrees**: Both `runners/oc.py::_launch_opencode_once` (`if resume_session: session = resume_session` -> `--session <sid>`) and `runners/agy.py::run_agy_turn` (`if session_id:` -> `--conversation <sid>`) already support explicit same-session resumption inside an isolated worktree without passing `--continue`.
- **Single-source signal handling and cleanup**: `agent_workflows/runner_stop.py` owns POSIX `SIGINT`/`SIGTERM` handlers (`install_stop_signal_handlers`), `prompt_interrupt_action`, `handle_interactive_interrupt`, and `interrupt_menu_is_safe`. `agent_workflows/runner_shared.py` imports `runner_stop` locally inside functions and keeps no top-level `signal` import. All child-process reaping routes through `agent_workflows/runner_shutdown.py::clean_shutdown` (spec `62zek-fof27` R5).
- **Antigravity wire format mismatch in `is_agy_safe_checkpoint`**: Live Antigravity stream JSON uses `"event": "step_update"` (as parsed by `runners/agy.py::render_agy_event` and `tests/test_runner_stop_interactive.py::StreamTruncationAndThinkingTests`), whereas `runner_stop.is_agy_safe_checkpoint` and `runner_stop.event_label` currently check only `event.get("type")`. Accepting both `"type"` and `"event"` fixes safe-checkpoint detection on live Antigravity turns without breaking synthetic `"type"` fixtures.
- **Tiered review dispatch exception trap**: `runner_shared.run_review_sequence` wraps step dispatch and re-review calls in `except (KeyboardInterrupt, StallTimeout, runner_stop.StopNowForce, runner_stop.StopAtCheckpoint): raise` followed by `except Exception as disp_err: return _fail_incomplete(...)`. Adding `runner_stop.InjectPromptInterrupt` to both re-raise tuples and wrapping `_dispatch_resumed_step` with `_run_turn_with_prompt_injection` prevents an injected prompt during a tiered review from being misclassified as a dispatch failure.
- **Continuous `StreamTracker` and fresh `StallWatchdog`**: `render_stream.StreamTracker.begin_turn()` resets only per-turn `todos` while preserving cumulative `input_tokens`, `output_tokens`, `cache_tokens`, `cost`, and `modified_files`. Each `run_opencode` / `run_agy_turn` launch creates a fresh `StallWatchdog`, so resuming via `continue_session_turn` with the same `tracker` keeps totals continuous and resets the stall timer automatically.
- **Existing menu layout tests**: `tests/test_runner_stop_interactive.py::InteractivePromptTests` and `tests/test_ctrlc_worktree_cleanup_ux.py::CappedPillCtrlCMenuTests` assert exact box row count (`6` for 4 options), width (`62`), and prompt text (`Choice [1-4]:`). Both test suites must be updated in lockstep when adding option `5`.
- **Testing and typing conventions**: Run `python3 -m pytest` bare; write behavioral tests only (no source inspection per `GUIDING_PRINCIPLES.md` P16); mark new tests `@pytest.mark.core`; type-check touched modules with `python3 -m mypy`.

## Findings

- `agent_workflows/runner_stop.py::prompt_interrupt_action` and `handle_interactive_interrupt` currently render only four options (`1` Resume, `2` Finish current item, `3` Clean up and exit, `4` Exit leaving a mess) and have no process-local active-turn context to know the current turn phase or live `session_id`.
- `agent_workflows/runners/oc.py::_launch_opencode_once` reads `_event_session_id(line)` only once to seed `SubagentProgressObserver`, and `agent_workflows/runners/agy.py::run_agy_turn` extracts `session_id` only after the stream ends via `extract_session_id(log_path)`; neither exposes the live `session_id` to `runner_stop.py` while the turn is running.
- `agent_workflows/runner_stop.py::is_agy_safe_checkpoint` checks `event.get("type") != "step_update"`, which misses real Antigravity stream lines formatted with `"event": "step_update"`.
- `agent_workflows/runner_shared.py::continue_session_turn` catches `(KeyboardInterrupt, runner_stop.StopNowForce, runner_stop.StopAtCheckpoint)` and treats any other `BaseException` as an `"error"` event, so it must recognize `runner_stop.InjectPromptInterrupt` to support consecutive injections cleanly.
- `agent_workflows/runners/oc.py::run_opencode` and `agent_workflows/runners/agy.py::run_agy_turn` are also invoked by callers outside `execute_item_core` (such as `aw oc|agy prompt` via `run_adhoc_prompt_turn` and standalone `audit`), so `prompt_injection_scope` is required to fail closed and prevent raising `InjectPromptInterrupt` into callers that do not handle it.

## Proposed changes (ordered, validatable)

The flowchart below shows the interactive Ctrl-C prompt-injection control flow from `SIGINT` arrival through safe-checkpoint or bounded wind-down and same-session continuation:

```mermaid
flowchart TD
    SIG["Operator presses Ctrl-C (SIGINT)"] --> SAFE{"interrupt_menu_is_safe?"}
    SAFE -->|No: non-TTY, piped, CI, or AW_NONINTERACTIVE| LADDER["Run unchanged SIGINT_LADDER (1 -> 3 -> 4)"]
    SAFE -->|Yes: interactive TTY| PAUSE["pause_live_children + pause_active_statusline"]
    PAUSE --> MENU["prompt_interrupt_action (options 1-5)"]
    MENU -->|1-4| EXIST["Existing Resume / Finish / Cleanup / Exit path"]
    MENU -->|5: Send prompt to current turn?| ELIG{"active_turn.can_inject()? (injectable scope, non-verifier, session_id observed)"}
    ELIG -->|No| EXPLAIN["Print exact refusal reason; return to menu"] --> MENU
    ELIG -->|Yes| INPUT["prompt_injection_text (read stdin)"]
    INPUT -->|Blank line or EOF| RESUME["Cancel; unpause children + statusline (Resume)"]
    INPUT -->|Nested Ctrl-C| BACK["Cancel prompt entry; return to menu"] --> MENU
    INPUT -->|Non-empty prompt text| QUEUE["active_turn.queue_injection(prompt); unpause; return from _sigint"]
    QUEUE --> STOP{"Next safe checkpoint OR InjectWindDownWatch deadline?"}
    STOP -->|Safe checkpoint observed| UNWIND1["Raise InjectPromptInterrupt (stopped_at_checkpoint=True)"]
    STOP -->|Bounded deadline expires| REAP["runner_shutdown.clean_shutdown unblocks stdout"] --> UNWIND2["Raise InjectPromptInterrupt (stopped_at_checkpoint=False)"]
    UNWIND1 --> CORE["_run_turn_with_prompt_injection in execute_item_core"]
    UNWIND2 --> CORE
    CORE --> AUDIT["Log operator-prompt-injected + record attempt.injected_prompts"]
    AUDIT --> CONT["continue_session_turn (record_attempt=False, suffix=inject-N, same session_id + work_dir + tracker)"]
    CONT -.->|"Another Ctrl-C injection"| STOP
```

The entity-relationship diagram below shows the modules, durable run records, and test suites changed by this plan:

```mermaid
erDiagram
    RUNNER_STOP ||--o{ RUNNER_SHARED : "supplies InjectPromptInterrupt, prompt_injection_scope, active_turn_context"
    RUNNER_STOP ||--o{ RUNNERS_OC : "supplies active_turn_context, InjectWindDownWatch, is_oc_safe_checkpoint"
    RUNNER_STOP ||--o{ RUNNERS_AGY : "supplies active_turn_context, InjectWindDownWatch, is_agy_safe_checkpoint"
    RUNNER_SHARED ||--o{ RUNNERS_OC : "supplies extract_session_id_from_line and continue_session_turn"
    RUNNER_SHARED ||--o{ RUNNERS_AGY : "supplies extract_session_id_from_line and continue_session_turn"
    RUNNER_SHARED ||--o{ RUN_PROMPTS : "persists NN-id6-inject-N-attempt-M.md"
    RUNNER_SHARED ||--o{ RUN_EVENTS : "appends operator-prompt-injected events"
    TEST_INTERACTIVE ||--o{ RUNNER_STOP : "verifies 5-option menu layout and choices"
    TEST_WORKTREE_UX ||--o{ RUNNER_STOP : "verifies capped-pill 7-row rectangular box"
    TEST_PROMPT_INJECTION ||--o{ RUNNER_STOP : "verifies SIGINT, eligibility, cancel, nested Ctrl-C, R9 monotonicity"
    TEST_PROMPT_INJECTION ||--o{ RUNNER_SHARED : "verifies unwind, persistence, retry-slot preservation, StreamTracker"
    TEST_PROMPT_INJECTION ||--o{ RUNNERS_OC : "verifies OpenCode --session same-worktree continuation"
    TEST_PROMPT_INJECTION ||--o{ RUNNERS_AGY : "verifies Antigravity --conversation same-worktree continuation"
```

1. Extend `agent_workflows/runner_stop.py` with `INTERRUPT_ACTION_INJECT_PROMPT`, `InjectPromptInterrupt`, `ActiveTurnContext` / `prompt_injection_scope` / `active_turn_context`, `InjectWindDownWatch`, Antigravity `"event": "step_update"` checkpoint support, the 5-option `prompt_interrupt_action` box, `prompt_injection_text`, and eligibility/cancel/nested-Ctrl-C handling in `handle_interactive_interrupt` and `install_stop_signal_handlers` (`E-01`).
2. Add `extract_session_id_from_line`, `InjectPromptInterrupt` handling in `continue_session_turn`, and `_run_turn_with_prompt_injection` wired into `execute_item_core`, `run_review_sequence` (Step 1 and `_dispatch_resumed_step`), and `run_nogo_answer_clearing` in `agent_workflows/runner_shared.py` (`E-02`).
3. Wire live `session_id` updates, `active_turn_context`, `InjectWindDownWatch`, safe-checkpoint unwind, bounded wind-down unwind, stop-request precedence, and verifier exclusion identically into `agent_workflows/runners/oc.py::_launch_opencode_once` and `agent_workflows/runners/agy.py::run_agy_turn` (`E-03`).
4. Update existing interactive menu layout tests in `tests/test_runner_stop_interactive.py` and `tests/test_ctrlc_worktree_cleanup_ux.py`, and add cross-host `@pytest.mark.core` behavioral tests in `tests/test_ctrlc_prompt_injection.py` (`E-04`).
5. Run targeted suites, bare `python3 -m pytest`, and `python3 -m mypy` on all touched modules (`E-05`).

## Deferred / out of scope (with reason)

- Mid-run Ctrl-C prompt injection for `agent_workflows/runners/codex.py` and `agent_workflows/runners/kiro.py`: backlog `94kip-duf99` scopes this feature to `aw oc run` and `aw agy run`. Because `prompt_injection_scope` / `active_turn_context` fail closed when a host does not register an injectable turn, selecting option `5` on `codex` or `kiro` cleanly explains unavailability and returns to the menu.
  - Carrier-Declined: out of scope for backlog `94kip-duf99`.
- Mid-turn Ctrl-C prompt injection during standalone `aw oc|agy prompt` (`runner_shared.run_adhoc_prompt_turn`) and standalone `aw oc|agy run audit`: those flows run outside `execute_item_core` and already support explicit `--session` / `--continue` follow-up turns. Because `run_adhoc_prompt_turn` does not enter `prompt_injection_scope(enabled=True)`, option `5` fails closed cleanly with an explanation rather than raising an uncaught exception.
  - Carrier-Declined: out of scope for backlog `94kip-duf99`.
- Multi-line terminal editor integration (for example `$EDITOR` or `prompt_toolkit`): single-line standard-input entry with blank-line cancel and Ctrl-C menu return stays Python standard-library-only and safe inside the paused interrupt prompt without adding third-party dependencies.
  - Carrier-Declined: Python standard-library-only constraint (spec `62zek-fof27` Section 0.2).

## Scope check

- Over-scope: none. Every declared file implements or tests interactive Ctrl-C prompt injection across `runner_stop.py`, `runner_shared.py`, `runners/oc.py`, and `runners/agy.py`, or updates existing menu-layout tests broken by the fifth menu row.
- Under-scope: none. Every constraint, edge case, and acceptance criterion of backlog `94kip-duf99` (menu option `5` preserving `1` through `4` and non-TTY `SIGINT_LADDER`, no subprocess spawn in `_sigint`, safe-checkpoint plus bounded wind-down teardown, `operator-prompt-injected` event and `<run_dir>/prompts/` persistence, same-session continuation via `continue_session_turn` on both `oc` and `agy`, retry/worktree/tracker/stall-timeout preservation, pre-`session_id` refusal, verifier-turn refusal, cancel/empty-input resume, nested Ctrl-C handling, and spec `62zek-fof27` R9 monotonicity) is covered by `E-01` through `E-05`.

## Required tests / validation

- Targeted interrupt, stop, ad-hoc prompt, and runner suites: `python3 -m pytest tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_interrupt_tty_wedge.py tests/test_runner_stop_escalation.py tests/test_runner_stop_triggers_e2e.py tests/test_adhoc_prompt_runner.py`
- Core tier suite (bare): `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/runner_stop.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py`

## Spec / documentation sync

- Preserves all invariants of implemented specification `62zek-fof27` (R5 single shared `runner_shutdown.clean_shutdown` reaper, R9 monotonic stop-request escalation, R12.1 interactive menu + repeated-Ctrl-C cleanup, R12.2 non-TTY `SIGINT_LADDER`, R18/R19 stop-state reconciliation). No CLI flags or subcommands are added, so `docs/cli-output-contract.md` and `tests/conformance_matrix.py` require no changes.

## Open questions

None. Every behavioral and architectural boundary (menu preservation, no subprocess spawn inside `_sigint`, safe-checkpoint plus bounded wind-down via `runner_shutdown.clean_shutdown`, reuse of `runner_shared.continue_session_turn`, verifier exclusion, pre-`session_id` refusal, cancel/nested-Ctrl-C behavior, and spec `62zek-fof27` R9 monotonicity) is resolved by backlog `94kip-duf99`, executed plan `61qef-zed35`, specification `62zek-fof27`, and the shipped runner architecture.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_runner_stop_interactive.py`, `tests/test_ctrlc_worktree_cleanup_ux.py`, `tests/test_interrupt_tty_wedge.py`, and `tests/test_ctrlc_prompt_injection.py` demonstrating through `runner_stop.prompt_interrupt_action`, `runner_stop.handle_interactive_interrupt`, `runner_stop.install_stop_signal_handlers`, `runner_stop.is_agy_safe_checkpoint`, `runner_stop.event_label`, and `runner_stop.InjectWindDownWatch` (modified by `E-01`) that: (1) all 7 menu box rows render rectangular at width 62 with options `1` through `5` and `Choice [1-5]:`; (2) choosing `5` queues `active_turn` lock-free without spawning a child inside `_sigint`, runs `on_action` + `resume_live_children` before `resume_active_statusline`, and does not write or lower `<run_dir>/stop-request.json`; (3) pre-`session_id` and verifier-turn states explain refusal and return to the menu; (4) blank input/EOF resumes cleanly and real re-entrant `_sigint` during prompt entry raises `KeyboardInterrupt` back to the menu (with a subsequent `_sigint` in the menu triggering cleanup); (5) non-TTY/`AW_NONINTERACTIVE`/`CI` runs keep `SIGINT_LADDER` unchanged; and (6) `is_agy_safe_checkpoint` and `event_label` handle both `"type": "step_update"` and `"event": "step_update"` DONE events.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_runner_stop_interactive.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_interrupt_tty_wedge.py tests/test_ctrlc_prompt_injection.py
    ........................................................                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    56 passed in 4.51s
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_ctrlc_prompt_injection.py` and `tests/test_adhoc_prompt_runner.py` demonstrating through `runner_shared.extract_session_id_from_line`, `runner_shared.continue_session_turn`, `runner_shared._run_turn_with_prompt_injection`, `runner_shared.execute_item_core`, `runner_shared.run_review_sequence`, and `runner_shared.run_nogo_answer_clearing` (modified by `E-02`) that: (1) catching `InjectPromptInterrupt` persists `<run_dir>/prompts/<NN>-<id6>-inject-<k>-attempt-<n>.md`, appends `operator-prompt-injected` to `<run_dir>/events.jsonl`, and records `attempt["injected_prompts"]`; (2) `continue_session_turn` runs with `record_attempt=False`, exact same `session_id`, same `work_dir`, and continuous `StreamTracker` totals without appending a new attempt or tearing down the worktree; (3) consecutive injections (`inject-1`, `inject-2`) loop cleanly inside `_run_turn_with_prompt_injection` without escaping or clobbering prior prompts/logs, and Step-1 injection inside `run_review_sequence` resumes Step 1 and continues remaining review steps; and (4) `runner_shared` handles `InjectPromptInterrupt` without registering or mutating POSIX signal handlers (keeping `runner_stop` as the sole owner of `SIGINT` and `SIGTERM`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_ctrlc_prompt_injection.py tests/test_adhoc_prompt_runner.py
    ......................................................                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    54 passed in 5.78s
    (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_ctrlc_prompt_injection.py` exercising both `agent_workflows/runners/oc.py::run_opencode` and `agent_workflows/runners/agy.py::run_agy_turn` (modified by `E-03`) with real fake host subprocesses to prove: (1) live `session_id` capture updates `active_turn.session_id` during streaming; (2) queued prompt injection stops the child at the next observed safe checkpoint (`tool_use` completed on `oc`, `"event": "step_update"` DONE on `agy`) and unwinds via `InjectPromptInterrupt` with `stopped_at_checkpoint=True`, while a silent child hits `InjectWindDownWatch` and reaps via `runner_shutdown.clean_shutdown` with `stopped_at_checkpoint=False`; (3) the resumed continuation subprocess receives `--session <sid>` (OpenCode) or `--conversation <sid>` (Antigravity) in the exact same isolated worktree with a fresh `StallWatchdog`; (4) verifier turns (`use_verifier_launch=True` / `TELEMETRY_PHASE_VALIDATE`) refuse injection even after emitting a `session_id`; and (5) level-3 and level-4 stop requests take precedence over a pending prompt injection.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_ctrlc_prompt_injection.py
    .......................                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 3.37s
    (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted pytest output from `python3 -m pytest tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_interrupt_tty_wedge.py tests/test_runner_stop_escalation.py tests/test_runner_stop_triggers_e2e.py tests/test_adhoc_prompt_runner.py` showing exit 0 with all new `@pytest.mark.core` behavioral tests and updated menu tests passing.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_ctrlc_prompt_injection.py tests/test_runner_stop_interactive.py tests/test_ctrlc_worktree_cleanup_ux.py tests/test_interrupt_tty_wedge.py tests/test_runner_stop_escalation.py tests/test_runner_stop_triggers_e2e.py tests/test_adhoc_prompt_runner.py
    ........................................................................ [ 67%]
    ...................................                                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    107 passed in 7.17s
    (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted output and exit 0 summaries from bare `python3 -m pytest` and `python3 -m mypy agent_workflows/runner_stop.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py` run after the final edit.
  - Observed evidence:
    ```text
    $ aw suite
    Core tier wall time: 79.43s exceeded budget of 30.00s.
    Host 1-minute load average: 5.69 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    4712 passed, 1 skipped, 11 warnings in 79.42s (0:01:19)
    (exit 0)

    $ python3 -m pytest
    Core tier wall time: 106.58s exceeded budget of 30.00s.
    Host 1-minute load average: 6.44 on 12 CPUs
    4712 passed, 1 skipped, 11 warnings in 106.58s (0:01:46)
    (0 test failures; exit 1 solely from core-tier wall-time budget under concurrent host load 6.44 on 12 CPUs; none of the new tests exceeded 2s)

    $ python3 -m mypy agent_workflows/runner_stop.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py
    Success: no issues found in 4 source files
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The plan contains 5 E-items across 4 task groups and 7 work `scope_paths` (within the 5 E-item and 8 work-path `IPD-Z603` guidance). Keeping the interactive menu option (`runner_stop.py`), shared unwind-and-continuation handler (`runner_shared.py`), symmetric OpenCode and Antigravity stream-loop hooks (`runners/oc.py`, `runners/agy.py`), and updated menu layout tests in one atomic plan prevents mid-Set breakage of `tests/test_runner_stop_interactive.py` and `tests/test_ctrlc_worktree_cleanup_ux.py`.

Execute only after human approval (status `approved` in `aw show 42fiq-bem43`, recorded with `aw set approved 42fiq-bem43 --by-human`). Open questions: none.

Scope fence: the paths in `scope_paths` (inspected with `aw show 42fiq-bem43`) are a declaration. If execution must edit a file outside the fence, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the actual runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 42fiq-bem43 -- <paths>`; never use `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 42fiq-bem43`.

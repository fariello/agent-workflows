---
subject: 42fiq-bem43
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/42fiq-bem43.jsonl; use `aw show 42fiq-bem43`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 42fiq-bem43

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `V-01` | Used a `threading.Lock` in `ActiveTurnContext`, omitted a `_sigint` re-entrancy guard, omitted `event.get("event")` in `event_label`, and did not specify `STATE_PAUSED` scope or `on_action`/`resume_live_children` ordering before `resume_active_statusline` | Switched `ActiveTurnContext` to a lock-free atomic tuple `_pending: tuple[str, float] | None` + `peek_pending()`, added `_IN_INTERACTIVE_INTERRUPT` re-entrancy guard in `_sigint` (raising `KeyboardInterrupt` on real nested `SIGINT`), required `event.get("type") or event.get("event") or "unknown"` in `event_label`, and kept the option-5 loop inside `STATE_PAUSED` with `on_action` + `resume_live_children` before `resume_active_statusline` | Prevent POSIX signal-handler lock self-deadlock, fix real nested Ctrl-C recursion, fix live Antigravity `event_label`, and preserve statusline ordering (`PR-001`, `PR-004`) |
| `E-02`, `## Proposed changes`, `V-02` | Called `continue_session_turn` and returned inside the `except InjectPromptInterrupt:` block, wrapped only `_dispatch_resumed_step` in `run_review_sequence` and outer `run_nogo_answer_clearing`, and skipped `_dispatch_followup_turn` when `raw_launcher` is provided | Rebound `current_turn_fn` inside `except InjectPromptInterrupt:` and looped back into the `while True: try:` block (supporting arbitrary consecutive injections), routed continuation spawns through `_dispatch_followup_turn` (falling back to `spawn_executor`), and wired `_run_turn_with_prompt_injection` around Step-1 `spawn_executor` + `_dispatch_resumed_step` inside `run_review_sequence` and around both dispatches inside `run_nogo_answer_clearing` | Prevent second consecutive injection from escaping uncaught and prevent Step-1 review or no-go clearing injections from aborting downstream steps (`PR-002`, `PR-003`) |
| `E-03` | Extracted `live_sid` before `poll_stop` and raised `InjectPromptInterrupt` immediately after `checkpoint_observer.observe` (before `render_event`/`render_agy_event`) | Placed `live_sid` extraction after `missing_input.note_line(...)` (preserving `watchdog.touch()` -> `poll_stop` proximity) and raised `InjectPromptInterrupt` right after `render_event` / `render_agy_event` for the checkpoint line while keeping level-4/level-3 stops first | Preserve completed-checkpoint `StreamTracker` token/cost/file deltas and stdout rendering without weakening stop precedence (`PR-004`) |
| `E-04`, `V-01`, `V-02` | Tested nested Ctrl-C only via synthetic `KeyboardInterrupt` from `readline()` and omitted Step-1 `run_review_sequence` and option-5 statusline ordering assertions | Added tests for real re-entrant `_sigint` delivery during `prompt_injection_text` and `prompt_interrupt_action`, option-5 `on_action`/`resume_live_children` before `resume_active_statusline` ordering, and Step-1 `run_review_sequence` injection continuing remaining steps | Exercise the real POSIX signal re-entrancy guard and multi-step review continuation (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - extends the interactive Ctrl-C menu (`prompt_interrupt_action` and `handle_interactive_interrupt`) with option `5` ("Send prompt to current turn?"), exports 10 new public symbols in `runner_stop.__all__`, and adds `operator-prompt-injected` events and `<NN>-<id6>-inject-<k>-attempt-<n>.md` prompts.
2. Sensitive/private data, git commits, worktree isolation, merges to `main`, or sandbox boundaries: **Yes** - modifies POSIX `SIGINT` handling (`runner_stop.py`), live child-process pause/resume and reaping (`runner_shutdown.clean_shutdown`), and same-worktree session continuation in `runner_shared.py`, `runners/oc.py`, and `runners/agy.py`.
3. Large or cross-cutting across modules or Set coordination: **Yes** - spans 4 core runner modules (`runner_stop.py`, `runner_shared.py`, `runners/oc.py`, `runners/agy.py`) and 3 test suites across 4 task groups and 7 declared `scope_paths`.
4. All modified files listed in `scope_paths`: **Yes** - all 7 paths are declared in `.aw/records/meta/42fiq-bem43.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - a defect in signal handling, locking, re-entrancy, or stop-request precedence could deadlock the driver, corrupt spec `62zek-fof27` R9 monotonic stop requests, orphan child processes, or allow operator steering during independent verifier turns.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md`, `.aw/records/meta/42fiq-bem43.jsonl`, `.aw/records/backlog/graduated/20261127-ctrlcinject-01-94kip-duf99-ctrl-c-interrupt-menu-send-prompt-injection.backlog.md`, `.aw/records/plans/executed/20261127-adhocprompt-01-61qef-zed35-add-aw-agy-oc-prompt-for-ad-hoc-streaming-turns-and-shared-s.ipd.md`, `agent_workflows/runner_stop.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `tests/test_runner_stop_interactive.py`, `tests/test_ctrlc_worktree_cleanup_ux.py`, `tests/test_interrupt_tty_wedge.py`, `tests/test_adhoc_prompt_runner.py`, `tests/test_tab_status.py`, and `GUIDING_PRINCIPLES.md`.
- Verified prerequisite `61qef-zed35` is already `executed` and shipped `runner_shared.continue_session_turn` (`runner_shared.py:74708-74835`), `oc.py::_launch_opencode_once` (`session`, `is_review`, `use_verifier_launch`, `telemetry_phase`), `agy.py::run_agy_turn` (`session_id`, `is_review`, `telemetry_phase`), `oc.py::_spawn_followup` (`resume_session`), and `agy.py::_spawn_followup` (`session_id`, `use_continue`).
- Found and fixed `PR-001` (re-entrant `_sigint` recursion on real nested Ctrl-C and `threading.Lock` self-deadlock risk in POSIX signal handler), `PR-002` (second consecutive injection escaping `except InjectPromptInterrupt:` uncaught and `_dispatch_followup_turn` reuse), `PR-003` (Step-1 `run_review_sequence` and internal `run_nogo_answer_clearing` dispatches unwrapped), `PR-004` (`render_event`/`render_agy_event` skipped on checkpoint line before raising `InjectPromptInterrupt`, `live_sid` proximity to `watchdog.touch()` -> `poll_stop`, and `event_label` `"event"` key fallback), and `PR-005` (test coverage for real re-entrant `_sigint`, option-5 statusline ordering, and Step-1 review injection).

### Step R2

- Checked: `E-01` through `E-05`, `V-01` through `V-05`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), declared `scope_paths` (all 7 paths match `## Scope check` and gate fence), `item_dependencies: executed:61qef-zed35` (verified `executed` on disk), and zero disguised human preconditions (`IPD-Q502`).
- Verified runtime-demonstration reachability for `V-01` through `V-05`: every `V-*` cites concrete code paths modified or added by its paired `E-*` (`runner_stop.prompt_interrupt_action`, `handle_interactive_interrupt`, `install_stop_signal_handlers`, `is_agy_safe_checkpoint`, `event_label`, `InjectWindDownWatch`, `runner_shared.extract_session_id_from_line`, `continue_session_turn`, `_run_turn_with_prompt_injection`, `execute_item_core`, `run_review_sequence`, `run_nogo_answer_clearing`, `runners/oc.py::run_opencode`, and `runners/agy.py::run_agy_turn`).
- Verified `## Approval and execution gate` conforms to the 2026-09-01 scope-fence ruling, includes `Open questions: none.`, honesty rule, path-scoped `aw commit`, and conditional managed-runner vs. standalone `aw ipd finalize` ownership.
- Verified `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both return `outcome: "clean"`, exit 0, with 0 findings.

### Step R3

- Checked (full form, `complex` tier):
  - **POSIX signal safety & deadlock prevention (`PR-001`, `D-1`)**: Removed `threading.Lock` from `ActiveTurnContext` in favor of a lock-free atomic tuple `_pending: tuple[str, float] | None` so `_sigint` never acquires a lock that the main thread could hold; added `_IN_INTERACTIVE_INTERRUPT` re-entrancy guard in `_sigint` so a second `SIGINT` raises `KeyboardInterrupt` into `readline()` instead of recursing into `handle_interactive_interrupt`; kept `import signal` strictly inside `runner_stop.py` and never spawns subprocesses or reaps inside `_sigint`.
  - **Verifier independence & fail-closed scoping**: Independent verifier turns are double-guarded (`is_verifier=True` via `use_verifier_launch`/`TELEMETRY_PHASE_VALIDATE` AND outside `prompt_injection_scope(enabled=True)`), so operator steering cannot silently invalidate verification independence. Callers outside `execute_item_core` (`run_adhoc_prompt_turn`, `handle_audit_command`, `codex`, `kiro`, `run_attended_turn`) also fail closed cleanly.
  - **Monotonic stop-request & single-reaper invariants (spec `62zek-fof27` R5/R9/R12.2)**: Prompt injection never writes or lowers `<run_dir>/stop-request.json`; level-4 `_raise_if_forced()` and level-3 `StopAtCheckpoint` are always checked ahead of prompt injection; non-TTY/`CI`/`AW_NONINTERACTIVE` runs keep `SIGINT_LADDER` unchanged; and `InjectWindDownWatch` reaps exclusively through `runner_shutdown.clean_shutdown`.

### Step R4

- Checked: correctness, concurrency/signal safety, anti-regression invariants, testing/verification, KISS, right-sizing, and `## Spec / documentation sync`.
- Verified consecutive injections (`inject-1`, `inject-2`, ...) loop cleanly inside `_run_turn_with_prompt_injection`'s single `while True: try:` block (`PR-002`), preserve `len(item["attempts"])`, persist distinct prompt/log filenames, and keep `StreamTracker` token/cost/file totals continuous (including the completed checkpoint line via `PR-004` / `D-3`).
- Verified multi-step review (`run_review_sequence` Step 1 and `_dispatch_resumed_step`) and `run_nogo_answer_clearing` resume in-step without aborting downstream steps (`PR-003`, `D-2`).
- Verified `IPD-Z603` right-sizing (5 `E-*` items, 4 task groups, 7 `scope_paths`, 0 lint findings) and truthful `## Spec / documentation sync` (no CLI flags/subcommands added; spec `62zek-fof27` invariants preserved).

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: Caught `PR-001` (re-entrant `_sigint` recursion and lock self-deadlock), `PR-002` (second injection escaping uncaught), and `PR-003` (Step-1 `run_review_sequence` and `run_nogo_answer_clearing` aborting after injection).
  - **Testing and regression**: Caught `PR-005` (real re-entrant `_sigint` coverage, option-5 statusline ordering, and Step-1 review injection) and verified all existing menu layout tests (`tests/test_runner_stop_interactive.py`, `tests/test_ctrlc_worktree_cleanup_ux.py`) are listed in `scope_paths`.
  - **UI / UX**: Verified 7-row rectangular 62-column box in Unicode and ASCII modes, `STATE_PAUSED` preserved across option-5 refusal/input loops, `on_action` + `resume_live_children` before `resume_active_statusline`, and completed checkpoint line rendered before wind-down (`PR-004`).
  - **Architect**: Verified single-source signal ownership in `runner_stop.py`, reuse of `runner_shared.continue_session_turn` (`61qef-zed35`) and `_dispatch_followup_turn`, and symmetric OpenCode/Antigravity stream-loop hooks.
  - **Software engineer**: Verified exact local variable names (`session`, `is_review`, `use_verifier_launch`, `telemetry_phase` in `oc.py`; `session_id`, `is_review`, `telemetry_phase` in `agy.py`) and clean `except BaseException` preservation of `InjectPromptInterrupt`.
  - **Power user**: Verified consecutive injections (`inject-1`, `inject-2`), blank-line cancel to resume, nested Ctrl-C back to menu, and level-3/level-4 stop precedence.
  - **Novice**: Verified clear refusal explanations (pre-`session_id`, verifier turn, unsupported flow) and Mermaid flowchart synced with consecutive-injection loop.
  - **Stakeholder**: Verified all constraints, edge cases, and acceptance criteria of graduated backlog `94kip-duf99` are met.

### Step R6

- Checked: `E-01`..`E-05` conceptual density across 4 task groups and 7 `scope_paths` (within `IPD-Z603` guidance, 0 lint findings). Adding option `5` in `runner_stop.py` must land atomically with `tests/test_runner_stop_interactive.py` and `tests/test_ctrlc_worktree_cleanup_ux.py` and with the shared/host handlers (`runner_shared.py`, `runners/oc.py`, `runners/agy.py`) so the visible option works end-to-end on both hosts.
- Split-Recommended: no

### Step R7

- Checked: Set `ctrlcinject` contains only `42fiq-bem43` (single-child Set; no orchestrator or sibling plans). Verified dependency `executed:61qef-zed35` is satisfied on disk in `.aw/records/plans/executed/` and its shipped `runner_shared.continue_session_turn` matches all call-site parameters used by `42fiq-bem43`.

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (all three deferred items carry `- Carrier-Declined:`), and all five findings (`PR-001` through `PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded three reversible engineering decisions (`D-1`..`D-3`) below. No blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T002309Z-1013283/04-42fiq-bem43/attempt-1/outcomes/04-42fiq-bem43.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md` after edits and swept for all superseded wording (`under a small \`threading.Lock\``, `Immediately after \`checkpoint_observer.observe(line)\` runs`, `polls \`turn_ctx.pending_injection\``) with zero matches remaining.
- Verified all five fixes (`PR-001`..`PR-005`) are reconciled across `E-01`..`E-04`, `## Proposed changes` (including Mermaid flowchart), and `V-01`..`V-02`, with zero structural preservation violations (`E-*`/`V-*` IDs, H2 headings, front matter, and `scope_paths` unchanged), and `aw ipd lint --phase review-finalize --agent` passing clean with 0 findings.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R1 / R3 / R4 / Re-entrant `_sigint` recursion on real nested Ctrl-C and `threading.Lock` self-deadlock inside signal handler | `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md:33-34,47-55`; `agent_workflows/runner_stop.py::prompt_interrupt_action:2090-2118`; `agent_workflows/runner_stop.py::handle_interactive_interrupt:2121-2228`; `agent_workflows/runner_stop.py::install_stop_signal_handlers:2286-2315` | (1) Because Python unmasks POSIX `SIGINT` before running `_sigint`, a real second `SIGINT` while `handle_interactive_interrupt` is inside `prompt_injection_text` or `prompt_interrupt_action` re-enters `_sigint` recursively instead of raising `KeyboardInterrupt` into `readline()`; (2) using a non-reentrant `threading.Lock` on `ActiveTurnContext` can self-deadlock the main thread if `_sigint` interrupts `consume_injection()`; (3) `handle_interactive_interrupt` did not keep the option-5 loop inside `STATE_PAUSED` or specify `on_action` + `resume_live_children` before `resume_active_statusline`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` and `V-01` to add `_IN_INTERACTIVE_INTERRUPT` re-entrancy guard in `_sigint` (immediately raising `KeyboardInterrupt`), replace `threading.Lock` with a lock-free atomic tuple `_pending: tuple[str, float] | None` + `peek_pending()` (`D-1`), keep the option-5 loop inside `STATE_PAUSED`, and preserve `on_action` + `resume_live_children` before `resume_active_statusline`. Recommendation strength: very strong. |
| PR-002 | BLOCKER | IN-SCOPE | R1 / R4 / Second consecutive injection escapes `_run_turn_with_prompt_injection` uncaught | `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md:67-76`; `agent_workflows/runner_shared.py::continue_session_turn:74781-74812`; `agent_workflows/runner_shared.py::_dispatch_followup_turn:47472-47510` | `E-02` step 3 invoked `continue_session_turn(...)` and returned directly inside `except runner_stop.InjectPromptInterrupt:`, so a second consecutive `InjectPromptInterrupt` raised during `inject-1` escapes `_run_turn_with_prompt_injection` uncaught instead of looping to `inject-2`; also bypassed `_dispatch_followup_turn` when `raw_launcher` is supplied without `spawn_followup`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` step 3, `## Proposed changes` (and flowchart), and `V-02` so `except InjectPromptInterrupt:` rebinds `current_turn_fn` to invoke `continue_session_turn(...)` and `continue`s back into the `while True: try:` loop (updating `active_inject_record["log_path"]` on return), and delegates through `_dispatch_followup_turn` when `spawn_followup` or `raw_launcher` is present. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R1 / R4 / Unwrapped Step-1 `run_review_sequence` and internal `run_nogo_answer_clearing` dispatches | `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md:78`; `agent_workflows/runner_shared.py::run_review_sequence:41403-41443,41686-41695`; `agent_workflows/runner_shared.py::run_nogo_answer_clearing:43238-43326` | Step 1 of `run_review_sequence` calls `spawn_executor` directly (not `_dispatch_resumed_step`), and wrapping the outer `run_nogo_answer_clearing` call in `execute_item_core` instead of its two internal turn dispatches would abort `evaluate_nogo_clearing` / remaining review steps if an injection fires during Step 1 or no-go clearing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` step 4, `## Proposed changes`, and `V-02` to wrap Step-1 `spawn_executor` and `_dispatch_resumed_step` inside `run_review_sequence` and both turn dispatches inside `run_nogo_answer_clearing` with `_run_turn_with_prompt_injection` (`D-2`). Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R1 / R4 / Dropped checkpoint line rendering/telemetry before `InjectPromptInterrupt`, `live_sid` placement, and `event_label` `"event"` key | `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md:41,90-97`; `agent_workflows/runner_stop.py::event_label:1015-1038`; `agent_workflows/runners/oc.py::_launch_opencode_once:3638-3773`; `agent_workflows/runners/agy.py::run_agy_turn:3010-3133` | Raising `InjectPromptInterrupt` immediately after `checkpoint_observer.observe(...)` skipped `render_event`/`render_agy_event` for the completed checkpoint line, dropping its `StreamTracker` token/cost/file delta and stdout output; `live_sid` was placed ahead of `poll_stop` rather than after `missing_input.note_line(...)`; and `event_label` only read `event.get("type")` (yielding `"unknown:<tool>"` on live Antigravity `"event": "step_update"` lines). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` to extract `live_sid` after `missing_input.note_line(...)` and raise `InjectPromptInterrupt` on a safe checkpoint immediately after `render_event`/`render_agy_event` (preserving level-4/level-3 stop precedence first, `D-3`), and clarified `event.get("type") or event.get("event") or "unknown"` in `E-01` step 5. Recommendation strength: very strong. |
| PR-005 | MEDIUM | IN-SCOPE | R1 / R4 / Behavioral test gaps for real re-entrant `_sigint`, option-5 statusline ordering, and Step-1 `run_review_sequence` injection | `.aw/records/plans/pending/20261210-ctrlcinject-01-42fiq-bem43-add-ctrl-c-interrupt-menu-prompt-injection-for-live-aw-oc-an.ipd.md:107-115,228-235`; `tests/test_runner_stop_interactive.py:96-156` | `E-04` and `V-01`/`V-02` verified nested Ctrl-C only via synthetic `KeyboardInterrupt` from `readline()`, missing real re-entrant `_sigint` coverage, option-5 `on_action`/`resume_live_children` ordering before `resume_active_statusline`, and Step-1 `run_review_sequence` continuation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `V-01`, and `V-02` to require behavioral tests for real re-entrant `_sigint` during prompt entry and menu selection, option-5 callback/statusline ordering, and Step-1 `run_review_sequence` injection continuing remaining steps. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `ActiveTurnContext` synchronize `queue_injection` (called inside `_sigint` on the main thread), `consume_injection` (main thread), and `InjectWindDownWatch` (daemon thread)? | Store a lock-free atomic immutable tuple `_pending: tuple[str, float] | None` (`(prompt_text, requested_at)`) with read-only properties and `peek_pending()` for the watch thread. | Guard `queue_injection` and `consume_injection` with a `threading.Lock` (rejected: if `_sigint` interrupts the main thread while it holds the lock inside `consume_injection`, re-acquiring the non-reentrant lock inside `_sigint` self-deadlocks permanently). | `agent_workflows/runner_stop.py::install_stop_signal_handlers:2286-2315`; POSIX signal-handler re-entrancy rules. | yes |
| D-2 | Should `_run_turn_with_prompt_injection` wrap the outer `run_review_sequence` and `run_nogo_answer_clearing` calls in `execute_item_core`, or wrap each individual turn dispatch inside them? | Wrap Step-1 `spawn_executor` and `_dispatch_resumed_step` inside `run_review_sequence`, and wrap both turn dispatches inside `run_nogo_answer_clearing`, while wrapping the standard `spawn_executor` branch in `execute_item_core`. | Wrap outer `run_review_sequence` / `run_nogo_answer_clearing` in `execute_item_core` (rejected: catching `InjectPromptInterrupt` outside skips remaining review steps `S5`/`S6`/`S7` or `evaluate_nogo_clearing`). | `agent_workflows/runner_shared.py::run_review_sequence:41403-41443,41686-41695`; `agent_workflows/runner_shared.py::run_nogo_answer_clearing:43238-43326`. | yes |
| D-3 | Should `oc.py` and `agy.py` raise `InjectPromptInterrupt` on a safe checkpoint before or after `render_event` / `render_agy_event`? | Keep level-4 `_raise_if_forced()` and level-3 `StopAtCheckpoint` ahead of rendering (unchanged stop precedence), let `render_event` / `render_agy_event` run on the completed checkpoint line, and then raise `InjectPromptInterrupt`. | Raise `InjectPromptInterrupt` immediately after `checkpoint_observer.observe(...)` (rejected: drops the completed checkpoint line's `StreamTracker` token/cost/file deltas and stdout rendering right before continuation). | `agent_workflows/runners/oc.py::_launch_opencode_once:3725-3767`; `agent_workflows/runners/agy.py::run_agy_turn:3093-3128`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`

---
id: 41ziz-tup75
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/41ziz-tup75.jsonl; use `aw show 41ziz-tup75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire runner_shared and host drivers for AW-ITEM prompts, turn routing, and resume import

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `agent_workflows/turn_recording.py` (proposed, from Order 03 `49puh-cin85`) and `agent_workflows/turn_telemetry.py` (proposed, from Order 01 `89mij-zex34`) into `agent_workflows/runner_shared.py` and all four host drivers (`oc`, `agy`, `kiro`, `codex`) so every live agent turn emits one tracked `op: turn` event via single-copy routing, execute/verify/correction prompts instruct agents to emit `AW-ITEM: <id>` markers, durable `turn_dispatches` preserve dispatch-order `turn_index` across 0-step turns, and `aw <host> run resume` runs the idempotent crash importer before launching new turns. This delivers specification `11dih-koc76` goals `11dih-koc76 G1`, `11dih-koc76 G2`, and `11dih-koc76 G3` and requirements `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, and `11dih-koc76 R-07` (prompt templates) across all four registered hosts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner AW-ITEM prompts, dispatch-order turn emission, and resume crash import

- [ ] E-01 Add the `AW-ITEM: <id>` self-reported attribution instruction to execute, verify, and correction prompts in `agent_workflows/runner_shared.py` (`11dih-koc76 G2`, `11dih-koc76 R-03`, `11dih-koc76 R-07`).
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines one shared constant `AW_ITEM_MARKER_INSTRUCTION` instructing the agent to emit `AW-ITEM: <id>` on its own standalone line (outside fenced code blocks, where `<id>` is the `E-*` or `V-*` checklist item ID) whenever it starts work on a checklist item, without replacing or colliding with final-line markers (`AW-REVIEW: AGAIN|DONE`, `AW-TIER:`). `AW_ITEM_MARKER_INSTRUCTION` is rendered once per prompt:
    1. **`build_correction_notice`:** includes `AW_ITEM_MARKER_INSTRUCTION` on bounded correction turns (including packets carrying `"rendered_notice"` unless already present), while skipping non-checklist spec/backlog production items (`item.get("action") in ("plan", "graduate")` or via `include_aw_item=False` from `apply_production_correction_notice`).
    2. **`build_prompt`:** renders `AW_ITEM_MARKER_INSTRUCTION` on execute turns, omitting the duplicate body copy when `correction_notice` already carries `AW_ITEM_MARKER_INSTRUCTION` (following the existing `FIX_IT_RULE_TEXT` / `gate_rule_body` single-render pattern so recovery/correction turns emit the instruction once, not twice).
    3. **`build_verifier_prompt`:** renders `AW_ITEM_MARKER_INSTRUCTION` on independent verifier turns (`audit=False`), keeping `_build_audit_prompt` and existing required-outcome JavaScript Object Notation (JSON) blocks intact.
  - Execution state: pending

- [ ] E-02 Record durable `turn_dispatches` on turn launch and emit `op: turn` events onto the lane branch (including adoptable and parked review-sweep lanes) in `agent_workflows/runner_shared.py` (`11dih-koc76 G1`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`).
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/runner_shared.py`:
    1. **Strict pre-launch dispatch tracking:** before every host turn launch in `runner_shared.py` (main execute/review/produce turns in `execute_item_core`, verifier turns via `spawn_verifier` with `vpre="verify"` and `log_suffix="verify"`, follow-up turns via `_dispatch_followup_turn` covering `questions-reask`, `defect-reask`, `gate-answer`, `set-correction-N`, `merge-conflict`, `hook-refusal`, `combined-red`, `spec-anchor`, `carrier-verification`, `conformance-correction-N`, and `review-orchestrator-correction-N`, mid-turn prompt injections `inject-<N>` via `_run_turn_with_prompt_injection`, `34var-nim29` multi-step review turns in `run_review_sequence`, and answer-clearing / `nogo-answer-reask` turns in `run_nogo_answer_clearing`), the driver validates `log_suffix` through `turn_telemetry.map_turn_role(vpre, log_suffix, item.get("action"), is_turn_correction_retry=turn_telemetry.attempt_is_turn_correction_retry(state, item["position"], attempt_no), strict_suffix=True)` and persists a `turn_dispatches` entry on the attempt in `state.json` (mirrored as a `turn-dispatched` event in `events.jsonl`) carrying `{dispatch_ordinal, log_suffix, turn_role, turn_index, log_path, started_at, item_position, attempt}`. In `run_review_sequence`, Prompt 1 records `log_suffix = f"review-step-01-{p1_lbl}"` (mapping to `turn_role = "review-step"`, `turn_index = 1`) rather than `log_suffix = ""` so `turns` and `run_index._extract_turn_steps` stay aligned across Prompt 1 deduplication and subsequent `review-step-NN-<lbl>` turns.
    2. **Single-copy lane and parked-review emission:** when a turn finishes on a normal lane or an adoptable unmerged lane (`try_adopt_fix_it_lane` or `resolve_prior_lane` answer-resume), `execute_item_core` builds the `op: turn` event via `turn_recording.build_turn_event` with `actor.tool = host_binding.host_labels.id` (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`; `actor.model` absent) and commits it to the lane's `.aw/records/meta/<id6>.jsonl` via `turn_recording.record_turn_on_lane` (targeting `item["id6"]`, which is already the spec or backlog `id6` on production turns, deduplicating Prompt 1 `review-step` pairs to one turn, and skipping untracked `adhoc-prompt` runs in `initialize_adhoc_prompt_run` / `run_adhoc_prompt_turn`). For a review parked on the shared review-sweep lane, `op: turn` events are committed on the lane BEFORE creating `aw/parked/<run_id>/<id6>` and resetting the sweep lane across all three parking sites (`park_refused_review_off_sweep_lane`, awaiting-human gating-question parking, and `questions-malformed` parking).
  - Execution state: pending

- [ ] E-03 Route `op: turn` events to `main` via `turn_recording` for terminal unmerged, displaced, abandoned, `validate`, and non-merging `audit` turns in `agent_workflows/runner_shared.py` (`11dih-koc76 G1`, `11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: In `agent_workflows/runner_shared.py` (calling `turn_recording.flush_unmerged_lane_turns_to_main` and `turn_recording.record_turn_on_main`, which acquire `runner_shared.integration_lock` internally and commit path-scoped in-process via `git_commit_helper.offer_commit`; `runner_shared.py` must NOT wrap these calls in a second outer `integration_lock`, because `integration_lock` is non-reentrant and would deadlock):
    1. **Terminal unmerged and abandoned attempts:** when an attempt ends without merging and its lane is neither kept adoptable nor parked (terminal failure/refusal/abandonment), `execute_item_core` calls `turn_recording.flush_unmerged_lane_turns_to_main(..., actor_tool=host_binding.host_labels.id)` without modifying or deleting committed turn events on the discarded lane.
    2. **Displaced lanes before cutting a fresh lane:** before calling `allocate_isolation_worktree` to cut a fresh lane from `main` (when `try_adopt_fix_it_lane` does not adopt a prior lane), inspect any existing non-adoptable prior lane via `resolve_prior_lane(item)`, flush its missing attempt turns to `main` via `turn_recording.flush_unmerged_lane_turns_to_main(..., actor_tool=host_binding.host_labels.id)` BEFORE `allocate_isolation_worktree` creates the new branch, and mark the displaced lane non-adoptable so the fresh lane inherits those turns without `seq` merge conflicts.
    3. **Validate turns (`_execute_validate_item`):** record `turn_dispatches` before `spawn_executor` (`item["action"] == "validate"` mapping to `turn_role = "audit"`). Do NOT commit `.aw/records/meta/<executed_id6>.jsonl` onto the validate lane (because `_inspect_validate_lane_changes` rejects modified files and any `meta/<executed_id6>.jsonl`, and `MATCHES / GO` rejects non-empty `committed_paths` and tears down the lane without merging); instead, append the `audit` `op: turn` event to `main` via `turn_recording.record_turn_on_main` with `actor.tool = host_binding.host_labels.id` after any corrective-IPD lane integration (or before teardown/preservation on `MATCHES / GO` and failure), passing `meta_log_append_gate`.
    4. **Non-merging audit turns (`handle_audit_command`):** persist pre-launch `turn_dispatches` (`log_suffix = "audit"`, `turn_role = "audit"`, `turn_index = 1`) and `started_at` on the attempt in `state.json` (and `turn-dispatched` in `events.jsonl`) before calling `launch_audit_turn`, record `ended_at` after launch, build the `audit` `op: turn` event with `actor.tool = labels.id` (which is already `oc_runipd`, `agy_runipd`, `kiro_runipd`, or `codex_runipd`; never `f"{labels.id}_runipd"`), and append it to `main` via `turn_recording.record_turn_on_main` BEFORE the `if not verdict: return 1` early return so both verdict and no-verdict audit turns are recorded and pass `meta_log_append_gate`.
  - Execution state: pending

- [ ] E-04 Wire the crash-import hook into `aw <host> run resume` across all four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py`) and wire Kiro's internal `fresh-session` retry (`11dih-koc76 R-01`, `11dih-koc76 R-02`).
  - Depends on: E-03
  - Expected outcome:
    1. **Resume crash-import hook:** in all four host drivers (`oc.py`, `agy.py`, `kiro.py`, `codex.py`), inside `with locked_run(run_dir):` in the `args.command == "resume"` branch (after `clear_stale_stop_request_on_manual_resume` and immediately before calling `run_queue(...)`), invoke `turn_recording.import_turns_for_run(Path(resume_state["repo"]), run_dir, actor_tool=<HOST_LABELS>.id, skip_live_check=True)` so any ended or cut-off turns from a prior crashed driver session are recorded once (idempotently, skipping `adhoc-prompt` runs and turns already present on the active lane, parked branch, or `main`) before new turns launch.
    2. **Preserve `HostQueueBinding.driver_label`:** keep each host's existing `HostQueueBinding.driver_label` (`"opencode"`, `"antigravity"`, `"kiro"`, `"codex"`) unchanged (preserving `tests/test_runner_queue_binding.py` and status output); `runner_shared.py` reads `actor.tool` from `host_binding.host_labels.id` (`"oc_runipd"`, `"agy_runipd"`, `"kiro_runipd"`, `"codex_runipd"`).
    3. **Kiro internal `fresh-session` retry (`agent_workflows/runners/kiro.py`):** when `_spawn_executor` encounters a stale resumed session and invokes `run_kiro_turn(..., log_suffix="fresh-session")`, record `turn_dispatches` (validated through `turn_telemetry.map_turn_role(..., strict_suffix=True)`) and emit `op: turn` for BOTH the initial failed turn (`log_suffix=""`) and the `fresh-session` retry turn so neither turn is lost and `turn_index` stays aligned with `run_index._extract_turn_steps`.
  - Execution state: pending

- [ ] E-05 Add behavioral tests in `tests/test_runner_turn_events_wiring.py` (proposed) and `tests/test_runner_aw_item_prompts.py` (proposed) covering prompts, host turn routing, resume crash import, Kiro `fresh-session`, and the runner `log_suffix` registry test (`11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`).
  - Depends on: E-04
  - Expected outcome: `tests/test_runner_aw_item_prompts.py` (proposed) verifies `build_prompt` (once on first attempt and once — not twice — on recovery/correction turns), `build_verifier_prompt(audit=False)`, and `build_correction_notice` standalone (including `"rendered_notice"` packets) include the `AW-ITEM: <id>` instruction, `apply_production_correction_notice` omits checklist instructions on non-checklist production prompts, `_build_audit_prompt` stays intact, and `AW-ITEM:` markers do not collide with `AW-REVIEW: AGAIN|DONE` or `AW-TIER:` final-line markers. `tests/test_runner_turn_events_wiring.py` (proposed) exercises stubbed host bindings across `oc`, `agy`, `kiro`, and `codex` to prove: (a) every runner `log_suffix` (including `fresh-session`, `nogo-answer-reask`, and `review-step-01-<p1_lbl>`) passes `turn_telemetry` registration and dispatching an unregistered `log_suffix` raises `ValueError` (behavioral suffix-registry test without AST inspection); (b) `turn_dispatches` preserves dispatch-order `turn_index` across 0-step turns, unsuffixed `turn_correction_packet` retries (`is_turn_correction_retry`), and Prompt 1 `review-step-01-<p1_lbl>` pairs matching `run_index._extract_turn_steps`; (c) lane, adoptable (`try_adopt_fix_it_lane` and `resolve_prior_lane`), all three parked review-sweep (`aw/parked/<run_id>/<id6>`) sites, `run_nogo_answer_clearing`, terminal unmerged, displaced (flushed BEFORE `allocate_isolation_worktree` cuts a fresh lane, with no `integration_lock` deadlock), `_execute_validate_item` (both `MATCHES / GO` and corrective-IPD / failure without tripping `_inspect_validate_lane_changes`), and `handle_audit_command` (both verdict and no-verdict paths, pre-launch `turn_dispatches`) paths each deliver `op: turn` once with `actor.tool` set to `<host>_runipd` (`host_labels.id`, never `<host>_runipd_runipd`) and `actor.model` absent; (d) `adhoc-prompt` runs emit zero `op: turn` events and production turns write to `item["id6"]` (the spec or backlog `id6`); and (e) `aw <host> run resume` imports missing cut-off turns idempotently once inside `locked_run(run_dir)` before resuming execution, and Kiro's internal `fresh-session` retry records and emits both turns.
  - Execution state: pending

## Project conventions discovered (Step 0)

- All four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`) delegate queue execution to `agent_workflows/runner_shared.py::run_queue_core` / `execute_item_core` and audit execution to `agent_workflows/runner_shared.py::handle_audit_command`, and each handles `args.command == "resume"` in its `main()` function inside `locked_run(run_dir)` (loading `resume_state = load_state(run_dir)` with `resume_state["repo"]`).
- `agent_workflows/runner_shared.py::HostLabels.id` already carries the exact machine-readable driver identifiers `"oc_runipd"`, `"agy_runipd"`, `"kiro_runipd"`, and `"codex_runipd"` (`OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS`). By contrast, `HostQueueBinding.driver_label` carries `"opencode"`, `"antigravity"`, `"kiro"`, and `"codex"` (asserted by `tests/test_runner_queue_binding.py`) and must remain unchanged.
- `agent_workflows/runner_shared.py::integration_lock` is a non-reentrant file lock (`platform_lock.acquire`). Order 03 (`49puh-cin85`) acquires `runner_shared.integration_lock` inside `turn_recording.record_turn_on_main` (and commits path-scoped in-process via `git_commit_helper.offer_commit`), so callers in `runner_shared.py` must call `record_turn_on_main` / `flush_unmerged_lane_turns_to_main` without holding an outer `integration_lock`.
- `agent_workflows/runner_shared.py::_inspect_validate_lane_changes` allows only Added (`A`) corrective Implementation Plan Document (IPD) files (and their new metadata logs) on a validate lane and rejects any modified file or `.aw/records/meta/<executed_id6>.jsonl`; `MATCHES / GO` fails if `committed_paths` is non-empty and tears down the lane without merging. Validate turns therefore route their `audit` `op: turn` event to `main` via `turn_recording.record_turn_on_main`.
- All three target prompt builders live in `agent_workflows/runner_shared.py`: `build_prompt` (execute turns, which embeds `build_correction_notice` on recovery/correction turns, following the `FIX_IT_RULE_TEXT` / `gate_rule_body` single-render pattern), `build_correction_notice` (also called by `apply_production_correction_notice` for non-checklist spec/backlog production retries, with an early return when `"rendered_notice"` is present), and `build_verifier_prompt` (verify turns when `audit=False`).
- `agent_workflows/runner_shared.py::_run_turn_with_prompt_injection` records `injected_prompts` on `attempt` and dispatches follow-up turns with `log_suffix = f"inject-{inject_index}"`; `run_review_sequence` copies Prompt 1's `attempt-N.jsonl` to `attempt-N-review-step-01-<p1_lbl>.jsonl`; `run_nogo_answer_clearing` dispatches answer-clearing and `nogo-answer-reask` turns; `agent_workflows/runners/kiro.py::_build_host_queue_binding._spawn_executor` dispatches a second `log_suffix="fresh-session"` turn internally on stale-session retry; `try_adopt_fix_it_lane` and `resolve_prior_lane` govern adoptable unmerged lanes; parked reviews commit onto `aw/parked/<run_id>/<id6>` at three sites (`park_refused_review_off_sweep_lane`, awaiting-human parking, and `questions-malformed` parking) before resetting the shared review-sweep lane; and `initialize_adhoc_prompt_run` / `run_adhoc_prompt_turn` set `artifact_type: "adhoc-prompt"` and `id6: "adhoc0"`.
- `agent_workflows/runner_shared.py` must never import a host runner module directly (dependency inversion via `HostQueueBinding` and callbacks).
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Centralizing `turn_dispatches` recording and `turn_recording` invocation inside `agent_workflows/runner_shared.py` gives all four hosts (`oc`, `agy`, `kiro`, `codex`) identical single-copy turn routing automatically, leaving only the `args.command == "resume"` pre-queue crash-import hook (4 small call sites) plus Kiro's internal `fresh-session` stale-session retry hook in `agent_workflows/runners/kiro.py`.
- Reading `actor.tool` from `host_binding.host_labels.id` (and `labels.id` in `handle_audit_command`) supplies the exact `<host>_runipd` identifier required by `11dih-koc76 R-01` without altering `HostQueueBinding.driver_label` or doubling `_runipd`.
- Flushing a non-adoptable displaced lane via `resolve_prior_lane(item)` BEFORE calling `allocate_isolation_worktree` ensures the fresh lane cut from `main` inherits the displaced turns and avoids `seq` merge conflicts, while delegating locking to `turn_recording.record_turn_on_main` avoids non-reentrant `integration_lock` self-deadlock.
- Validating `log_suffix` via `turn_telemetry.map_turn_role(..., strict_suffix=True)` on turn dispatch turns an unregistered `log_suffix` into an immediate behavioral failure rather than a silent fallback to `"execute"`.
- This child's `scope_paths` (`runner_shared.py`, `runners/*.py`, and its two test files) are strictly disjoint from Order 05 (`66cut-mow28`: `turn_cli.py`, `cli.py`, `command_surface.py`, `meta_cli.py`), allowing parallel execution in isolated worktrees.

## Proposed changes (ordered, validatable)

### Runner turn emission and resume crash-import flow

```mermaid
flowchart TD
    Launch["Turn launch in runner_shared (+ kiro.py fresh-session)"] --> Reg["Validate log_suffix via turn_telemetry.map_turn_role(is_turn_correction_retry=..., strict_suffix=True)"]
    Reg --> Disp["Record turn_dispatches in state.json + turn-dispatched in events.jsonl (Prompt 1 as review-step-01)"]
    Disp --> Run["Host runs session log under sessions/*.jsonl"]
    Run --> End["Turn completes -> turn_recording.build_turn_event (actor.tool=host_labels.id)"]
    End --> Route{"Routing target?"}
    Route -->|"Normal / adoptable / parked sweep"| Lane["record_turn_on_lane (commit before all 3 aw/parked/<run_id>/<id6> resets)"]
    Route -->|"Unmerged / displaced (before allocate) / validate / audit"| Main["record_turn_on_main / flush_unmerged_lane_turns_to_main (internal runner_shared.integration_lock)"]
    Resume["aw <host> run resume (oc / agy / kiro / codex)"] --> Lock["Acquire locked_run(run_dir)"]
    Lock --> Import["turn_recording.import_turns_for_run(Path(resume_state['repo']), run_dir, actor_tool=HOST_LABELS.id, skip_live_check=True)"]
    Import --> Queue["run_queue_core continues queue"]
```

### Ordered changes

1. **Prompt instructions (`agent_workflows/runner_shared.py`):**
   - Add `AW_ITEM_MARKER_INSTRUCTION` and include it once per prompt in `build_correction_notice` (covering `"rendered_notice"` packets and skipping non-checklist production prompts via `apply_production_correction_notice`), `build_prompt` (suppressing duplication when `correction_notice` already contains it), and `build_verifier_prompt` (`audit=False`), leaving `_build_audit_prompt` intact.
2. **Dispatch tracking and lane/parked turn emission (`agent_workflows/runner_shared.py`):**
   - Record `turn_dispatches` (and `turn-dispatched` in `events.jsonl`) with strict `log_suffix` validation and `is_turn_correction_retry` before every turn launch (including `run_nogo_answer_clearing` and recording `run_review_sequence` Prompt 1 as `review-step-01-<p1_lbl>`).
   - Emit and commit `op: turn` (`actor.tool = host_binding.host_labels.id`, `actor.model` absent) on the lane branch via `turn_recording.record_turn_on_lane` for normal, adoptable, and parked review-sweep turns (before creating `aw/parked/<run_id>/<id6>` and resetting the sweep lane at all three parking sites), skipping `adhoc-prompt` runs and targeting `item["id6"]` on production turns.
3. **Unmerged, displaced, abandoned, `validate`, and `audit` turn emission (`agent_workflows/runner_shared.py`):**
   - Flush missing attempt turns to `main` via `turn_recording.flush_unmerged_lane_turns_to_main` (which acquires `runner_shared.integration_lock` internally; no outer lock) on terminal unmerged/abandoned attempts and BEFORE calling `allocate_isolation_worktree` on displaced lanes.
   - Route `_execute_validate_item` `audit` turns to `main` via `turn_recording.record_turn_on_main` (never committing `meta/<executed_id6>.jsonl` onto the validate lane) after any corrective-IPD integration or before teardown/preservation.
   - In `handle_audit_command`, persist pre-launch `turn_dispatches` and `started_at`, record `ended_at`, and emit the `audit` `op: turn` event (`actor.tool = labels.id`) via `turn_recording.record_turn_on_main` before the `if not verdict: return 1` early return.
4. **Resume crash-import hook and Kiro `fresh-session` (`agent_workflows/runners/oc.py`, `agy.py`, `kiro.py`, `codex.py`):**
   - Call `turn_recording.import_turns_for_run(Path(resume_state["repo"]), run_dir, actor_tool=<HOST_LABELS>.id, skip_live_check=True)` inside `locked_run(run_dir)` after `clear_stale_stop_request_on_manual_resume` and before `run_queue(...)` on `args.command == "resume"`, keeping existing `HostQueueBinding.driver_label` values unchanged.
   - Record `turn_dispatches` and emit `op: turn` for both turns when `agent_workflows/runners/kiro.py::_build_host_queue_binding._spawn_executor` performs its internal `fresh-session` retry.
5. **Tests (`tests/test_runner_turn_events_wiring.py` (proposed), `tests/test_runner_aw_item_prompts.py` (proposed)):**
   - Verify single-render prompt instructions, non-collision with `AW-REVIEW:` / `AW-TIER:`, all routing paths (including `_execute_validate_item`, `run_nogo_answer_clearing`, all 3 parked sites, pre-allocate displaced flush, and no-verdict audit), `log_suffix` registry enforcement, 0-step / `turn_correction_packet` / Prompt 1 `turn_index` parity, `adhoc-prompt` skip, `aw <host> run resume` crash import, and Kiro `fresh-session`.

## Deferred / out of scope (with reason)

- Standalone `aw runs import-turns` CLI, clone-safe `aw runs turns` query CLI, and `aw show --with-runs` tracked turn rendering: owned by parallel child `66cut-mow28`.
  - Carrier: 66cut-mow28
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, CLI guides, shallow-clone end-to-end tests, and pilot `unattributed` / log-growth measurements: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/runner_shared.py`, the four host drivers (`oc.py`, `agy.py`, `kiro.py`, `codex.py`), and two new test modules (7 total `scope_paths`).
- Under-scope: none. Covers every live runner turn-routing, prompt, dispatch-order, validate, audit, Kiro `fresh-session`, and resume-import requirement of specification `11dih-koc76` across all four hosts (`11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-07` prompts).

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py tests/test_runner_aw_item_prompts.py tests/test_turn_recording_and_routing.py tests/test_runner_queue_binding.py tests/test_runner_fallback_bindings.py tests/test_runner_finalize_verdicts.py` (where `tests/test_turn_recording_and_routing.py` is created by prerequisite Order 03 `49puh-cin85`)
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and governs this plan; no spec amendment is needed.
- Updates runner execute/verify/correction prompt templates (`11dih-koc76 R-07`, `11dih-koc76 AC-07`); `AGENTS.md` and `docs/` updates are owned by child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` defines all turn-routing paths (`OQ-23`), prompt targets (`R-03`, `R-07`), and host actors (`R-01`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_aw_item_prompts.py` output confirming (`11dih-koc76 AC-07`) execute (`build_prompt`, rendered once on first attempts and once without duplication on recovery/correction turns), verify (`build_verifier_prompt(audit=False)`), and standalone correction (`build_correction_notice`, including `"rendered_notice"` packets) prompts carry the `AW-ITEM: <id>` instruction, `apply_production_correction_notice` skips non-checklist production prompts, `_build_audit_prompt` stays intact, and `AW-ITEM:` markers do not collide with `AW-REVIEW: AGAIN|DONE` or `AW-TIER:` final-line markers.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) `turn_dispatches` preserves dispatch-order `turn_index` across 0-step turns, unsuffixed `turn_correction_packet` retries (`is_turn_correction_retry`), and Prompt 1 `review-step-01-<p1_lbl>` (`turn_role="review-step"`, `turn_index=1`), lane and adoptable-lane (`try_adopt_fix_it_lane` and `resolve_prior_lane`) turns reach `main` once via integration, all three parked-review sites (`park_refused_review_off_sweep_lane`, awaiting-human, `questions-malformed`) survive sweep-lane reset on `aw/parked/<run_id>/<id6>`, `run_nogo_answer_clearing` emits turns with `nogo-answer-reask`, production turns target `item["id6"]` (the spec/backlog `id6`), and `adhoc-prompt` runs emit zero `op: turn` events.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py` output confirming (`11dih-koc76 AC-02`) terminal unmerged, displaced (flushed to `main` BEFORE `allocate_isolation_worktree` cuts a fresh lane, without double-acquiring `integration_lock`), abandoned, `_execute_validate_item` (both `MATCHES / GO` and corrective-IPD / failure paths without tripping `_inspect_validate_lane_changes`), and non-merging `aw <host> run audit` (both verdict and no-verdict paths, with pre-launch `turn_dispatches`) turns commit to `main` via `turn_recording` with `actor.tool = host_labels.id` (`<host>_runipd`, never `<host>_runipd_runipd`) and `actor.model` absent, and pass `meta_log_append_gate`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py tests/test_runner_queue_binding.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex` invokes `turn_recording.import_turns_for_run(Path(resume_state["repo"]), run_dir, actor_tool=<HOST_LABELS>.id, skip_live_check=True)` idempotently inside `locked_run(run_dir)` before dispatching new turns and appends missing cut-off turns once (`outcome: "interrupted"`), Kiro's internal `fresh-session` stale-session retry records and emits both turns, and existing `HostQueueBinding.driver_label` values remain unchanged.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py tests/test_runner_aw_item_prompts.py tests/test_runner_queue_binding.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) the live runner `log_suffix` registry test passes (including `fresh-session`, `nogo-answer-reask`, and `review-step-01-<p1_lbl>`, and rejects an unregistered `log_suffix`), plus pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`, and `aw check --agent` outputs all passing with zero errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 41ziz-tup75 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `tests/test_runner_turn_events_wiring.py`, and `tests/test_runner_aw_item_prompts.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 41ziz-tup75 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 41ziz-tup75 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

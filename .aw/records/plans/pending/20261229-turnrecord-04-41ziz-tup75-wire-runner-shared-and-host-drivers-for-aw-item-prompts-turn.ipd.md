---
id: 41ziz-tup75
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/41ziz-tup75.jsonl; use `aw show 41ziz-tup75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire runner_shared and host drivers for AW-ITEM prompts, turn routing, and resume import

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `agent_workflows/turn_recording.py` and `agent_workflows/turn_telemetry.py` into `agent_workflows/runner_shared.py` and all four host drivers (`oc`, `agy`, `kiro`, `codex`) so every live agent turn emits one tracked `op: turn` event via single-copy routing, execute/verify/correction prompts instruct agents to emit `AW-ITEM: <id>` markers, durable `turn_dispatches` preserve dispatch-order `turn_index` across 0-step turns, and `aw <host> run resume` runs the idempotent crash importer before launching new turns. This delivers specification `11dih-koc76` goals `11dih-koc76 G1`, `11dih-koc76 G2`, and `11dih-koc76 G3` and requirements `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, and `11dih-koc76 R-07` (prompt templates) across all four registered hosts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner AW-ITEM prompts, dispatch-order turn emission, and resume crash import

- [ ] E-01 Add the `AW-ITEM: <id>` self-reported attribution instruction to execute, verify, and correction prompts in `agent_workflows/runner_shared.py` (`11dih-koc76 G2`, `11dih-koc76 R-03`, `11dih-koc76 R-07`).
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines one shared constant `AW_ITEM_MARKER_INSTRUCTION` instructing the agent to emit `AW-ITEM: <id>` on its own standalone line (outside fenced code blocks, where `<id>` is the `E-*` or `V-*` checklist item ID) whenever it starts work on a checklist item, without replacing or colliding with final-line markers (`AW-REVIEW: AGAIN|DONE`, `AW-TIER:`). `AW_ITEM_MARKER_INSTRUCTION` is rendered in `build_prompt` (execute turns), `build_verifier_prompt` (independent verifier turns, when `audit=False`), and `build_correction_notice` (bounded correction turns on retries), keeping `_build_audit_prompt` and existing required-outcome JSON blocks intact.
  - Execution state: pending

- [ ] E-02 Record durable `turn_dispatches` on turn launch and emit `op: turn` events onto the lane branch (including adoptable and parked review-sweep lanes) in `agent_workflows/runner_shared.py` (`11dih-koc76 G1`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`).
  - Depends on: E-01
  - Expected outcome: Before every host turn launch in `agent_workflows/runner_shared.py` (main execute/review/produce/validate turns, verifier turns, follow-up turns via `_dispatch_followup_turn`, mid-turn prompt injections `inject-<N>` via `_run_turn_with_prompt_injection`, and `34var-nim29` multi-step review turns), the driver validates `log_suffix` through `turn_telemetry.map_turn_role(..., strict_suffix=True)` and persists a `turn_dispatches` entry on the attempt in `state.json` (mirrored as a `turn-dispatched` event in `events.jsonl`) carrying `{dispatch_ordinal, log_suffix, turn_role, turn_index, log_path, started_at, item_position, attempt}`. When a turn finishes on a normal lane or an adoptable unmerged lane (`try_adopt_fix_it_lane` or `resolve_prior_lane` answer-resume), `execute_item_core` builds the `op: turn` event via `turn_recording.build_turn_event` with `actor.tool = host_binding.driver_label` (no `actor.model`) and commits it to the lane's `.aw/records/meta/<id6>.jsonl` via `turn_recording.record_turn_on_lane` (targeting the spec or backlog `id6` on production turns, deduplicating Prompt 1 `review-step` pairs, and skipping untracked `adhoc-prompt` runs). For a review parked on the shared review-sweep lane, `op: turn` events are committed on the lane BEFORE creating `aw/parked/<run_id>/<id6>` and resetting the sweep lane.
  - Execution state: pending

- [ ] E-03 Route `op: turn` events to `main` under the integration lock for terminal unmerged, displaced, abandoned, and non-merging `audit` turns in `agent_workflows/runner_shared.py` (`11dih-koc76 G1`, `11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: In `agent_workflows/runner_shared.py`: (a) when an attempt ends without merging and its lane is neither kept adoptable nor parked (terminal failure/refusal/abandonment), `execute_item_core` calls `turn_recording.flush_unmerged_lane_turns_to_main` under the integration lock and commits via `aw commit --no-plan` without removing committed turn events from the discarded lane; (b) when a displaced lane is replaced by a fresh lane cut from `main`, the driver flushes the displaced attempt's turns to `main` under the integration lock BEFORE cutting the fresh lane and marks the displaced lane non-adoptable; and (c) in `handle_audit_command` (non-merging `aw <host> run audit`), after the audit turn finishes, the driver builds the `audit` `op: turn` event with `actor.tool = f"{labels.id}_runipd"` and appends it to `main`'s `.aw/records/meta/<id6>.jsonl` under the integration lock via `turn_recording.record_turn_on_main` (passing `meta_log_append_gate` on the executed plan).
  - Execution state: pending

- [ ] E-04 Wire the crash-import hook into `aw <host> run resume` across all four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py`) (`11dih-koc76 R-02`).
  - Depends on: E-03
  - Expected outcome: In all four host drivers (`oc.py`, `agy.py`, `kiro.py`, `codex.py`), the `args.command == "resume"` branch invokes `turn_recording.import_turns_for_run(repo, run_dir, actor_tool="<host>_runipd", skip_live_check=True)` inside `locked_run(run_dir)` immediately before calling `run_queue(...)` so any ended or cut-off turns from a prior crashed driver session are recorded once (idempotently, skipping `adhoc-prompt` runs and turns already present on the active lane, parked branch, or `main`) before new turns launch. All four host `HostQueueBinding` instances pass their exact `driver_label` (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`) through to `runner_shared.py`.
  - Execution state: pending

- [ ] E-05 Add behavioral tests in `tests/test_runner_turn_events_wiring.py` and `tests/test_runner_aw_item_prompts.py` covering prompts, host turn routing, resume crash import, and the runner `log_suffix` registry test (`11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`).
  - Depends on: E-04
  - Expected outcome: `tests/test_runner_aw_item_prompts.py` verifies `build_prompt`, `build_verifier_prompt(audit=False)`, and `build_correction_notice` include the `AW-ITEM: <id>` instruction, `_build_audit_prompt` stays intact, and `AW-ITEM:` markers do not collide with `AW-REVIEW: AGAIN|DONE` or `AW-TIER:` final-line markers. `tests/test_runner_turn_events_wiring.py` exercises stubbed host bindings across `oc`, `agy`, `kiro`, and `codex` to prove: (a) every runner `log_suffix` passes `turn_telemetry` registration and dispatching an unregistered `log_suffix` raises `ValueError` (behavioral suffix-registry test without AST inspection); (b) `turn_dispatches` preserves dispatch-order `turn_index` across 0-step turns and unsuffixed `turn_correction_packet` retries matching `run_index._extract_turn_steps`; (c) lane, adoptable (`try_adopt_fix_it_lane` and `resolve_prior_lane`), parked review-sweep (`aw/parked/<run_id>/<id6>`), terminal unmerged, displaced-before-fresh-lane, and `handle_audit_command` paths each deliver `op: turn` once with `actor.tool` set to `<host>_runipd` and `actor.model` absent; (d) `adhoc-prompt` runs emit zero `op: turn` events and production turns write to the spec or backlog `id6`; and (e) `aw <host> run resume` imports missing cut-off turns idempotently once before resuming execution.
  - Execution state: pending

## Project conventions discovered (Step 0)

- All four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`) delegate queue execution to `agent_workflows/runner_shared.py::run_queue_core` / `execute_item_core` and audit execution to `agent_workflows/runner_shared.py::handle_audit_command`, and each handles `args.command == "resume"` in its `main()` function inside `locked_run(run_dir)`.
- All three target prompt builders live in `agent_workflows/runner_shared.py`: `build_prompt` (execute turns, which embeds `build_correction_notice` on recovery/correction turns) and `build_verifier_prompt` (verify turns when `audit=False`).
- `agent_workflows/runner_shared.py::_run_turn_with_prompt_injection` records `injected_prompts` on `attempt` and dispatches follow-up turns with `log_suffix = f"inject-{inject_index}"`; `try_adopt_fix_it_lane` and `resolve_prior_lane` govern adoptable unmerged lanes; parked reviews commit onto `aw/parked/<run_id>/<id6>` before resetting the shared review-sweep lane; and `initialize_adhoc_prompt_run` sets `artifact_type: "adhoc-prompt"` and `id6: "adhoc0"`.
- `agent_workflows/runner_shared.py` must never import a host runner module directly (dependency inversion via `HostQueueBinding` and callbacks).
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Centralizing `turn_dispatches` recording and `turn_recording` invocation inside `agent_workflows/runner_shared.py` means all four hosts (`oc`, `agy`, `kiro`, `codex`) gain identical single-copy turn routing automatically, leaving only the `args.command == "resume"` pre-queue crash-import hook (4 small call sites) in the four host runner files.
- Validating `log_suffix` via `turn_telemetry.map_turn_role(..., strict_suffix=True)` on turn dispatch turns an unregistered `log_suffix` into an immediate behavioral failure rather than a silent fallback to `"execute"`.
- This child's `scope_paths` (`runner_shared.py`, `runners/*.py`, and its two test files) are strictly disjoint from Order 05 (`66cut-mow28`: `turn_cli.py`, `cli.py`, `command_surface.py`, `meta_cli.py`), allowing parallel execution in isolated worktrees.

## Proposed changes (ordered, validatable)

### Runner turn emission and resume crash-import flow

```mermaid
flowchart TD
    Launch["Turn launch in runner_shared (execute / verify / followup / inject / review-step / audit)"] --> Reg["Validate log_suffix via turn_telemetry.map_turn_role(strict_suffix=True)"]
    Reg --> Disp["Record turn_dispatches in state.json + turn-dispatched in events.jsonl"]
    Disp --> Run["Host runs session log under sessions/*.jsonl"]
    Run --> End["Turn completes -> turn_recording.build_turn_event (actor.tool=<host>_runipd)"]
    End --> Route{"Routing target?"}
    Route -->|"Normal / adoptable / parked sweep"| Lane["record_turn_on_lane (+ commit before aw/parked/<run_id>/<id6> reset)"]
    Route -->|"Unmerged / displaced / audit"| Main["record_turn_on_main / flush_unmerged_lane_turns_to_main (under integration lock)"]
    Resume["aw <host> run resume (oc / agy / kiro / codex)"] --> Lock["Acquire locked_run(run_dir)"]
    Lock --> Import["turn_recording.import_turns_for_run(skip_live_check=True)"]
    Import --> Queue["run_queue_core continues queue"]
```

### Ordered changes

1. **Prompt instructions (`agent_workflows/runner_shared.py`):**
   - Add `AW_ITEM_MARKER_INSTRUCTION` and include it in `build_prompt`, `build_verifier_prompt` (`audit=False`), and `build_correction_notice`.
2. **Dispatch tracking and lane/parked turn emission (`agent_workflows/runner_shared.py`):**
   - Record `turn_dispatches` (and `turn-dispatched` in `events.jsonl`) with strict `log_suffix` validation before every turn launch.
   - Emit and commit `op: turn` on the lane branch via `turn_recording.record_turn_on_lane` for normal, adoptable, and parked review-sweep turns (before creating `aw/parked/<run_id>/<id6>` and resetting the sweep lane), skipping `adhoc-prompt` runs and targeting the spec/backlog `id6` on production turns.
3. **Unmerged, displaced, abandoned, and audit turn emission (`agent_workflows/runner_shared.py`):**
   - Flush missing attempt turns to `main` under the integration lock on terminal unmerged/abandoned attempts and before cutting a fresh lane on displaced lanes.
   - Record `audit` `op: turn` events to `main` under the integration lock at the end of `handle_audit_command`.
4. **Resume crash-import hook (`agent_workflows/runners/oc.py`, `agy.py`, `kiro.py`, `codex.py`):**
   - Call `turn_recording.import_turns_for_run(..., actor_tool="<host>_runipd", skip_live_check=True)` inside `locked_run(run_dir)` before `run_queue(...)` on `args.command == "resume"`.
5. **Tests (`tests/test_runner_turn_events_wiring.py`, `tests/test_runner_aw_item_prompts.py`):**
   - Verify prompt instructions, non-collision with `AW-REVIEW:` / `AW-TIER:`, all routing paths, `log_suffix` registry enforcement, 0-step and `turn_correction_packet` `turn_index` parity, `adhoc-prompt` skip, and `aw <host> run resume` crash import.

## Deferred / out of scope (with reason)

- Standalone `aw runs import-turns` CLI, clone-safe `aw runs turns` query CLI, and `aw show --with-runs` tracked turn rendering: owned by parallel child `66cut-mow28`.
  - Carrier: 66cut-mow28
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, CLI guides, shallow-clone end-to-end tests, and pilot `unattributed` / log-growth measurements: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/runner_shared.py`, the four host drivers (`oc.py`, `agy.py`, `kiro.py`, `codex.py`), and two new test modules (7 total `scope_paths`).
- Under-scope: none. Covers every live runner turn-routing, prompt, dispatch-order, audit, and resume-import requirement of specification `11dih-koc76` across all four hosts (`R-01`, `R-02`, `R-03`, `R-07` prompts).

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py tests/test_runner_aw_item_prompts.py tests/test_turn_recording_and_routing.py tests/test_runner_fallback_bindings.py tests/test_runner_finalize_verdicts.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `approved` and governs this plan; no spec amendment is needed.
- Updates runner execute/verify/correction prompt templates (`11dih-koc76 R-07`, `11dih-koc76 AC-07`); `AGENTS.md` and `docs/` updates are owned by child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` defines all turn-routing paths (`OQ-23`), prompt targets (`R-03`, `R-07`), and host actors (`R-01`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_aw_item_prompts.py` output confirming (`11dih-koc76 AC-07`) execute (`build_prompt`), verify (`build_verifier_prompt(audit=False)`), and correction (`build_correction_notice`) prompts carry the `AW-ITEM: <id>` instruction without breaking `_build_audit_prompt` or colliding with `AW-REVIEW: AGAIN|DONE` and `AW-TIER:` final-line markers.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) `turn_dispatches` preserves dispatch-order `turn_index` across 0-step turns and `turn_correction_packet` retries, lane and adoptable-lane (`try_adopt_fix_it_lane` and `resolve_prior_lane`) turns reach `main` once via integration, parked review turns survive sweep-lane reset on `aw/parked/<run_id>/<id6>`, Prompt 1 pairs deduplicate to one `review-step` turn, production turns target the spec/backlog `id6`, and `adhoc-prompt` runs emit zero `op: turn` events.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py` output confirming (`11dih-koc76 AC-02`) terminal unmerged, displaced (before cutting a fresh lane), abandoned, and non-merging `aw <host> run audit` turns commit to `main` under the integration lock with `actor.tool = <host>_runipd` and `actor.model` absent, and pass `meta_log_append_gate`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py` output confirming (`11dih-koc76 AC-02`) `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex` invokes crash import idempotently inside `locked_run(run_dir)` before dispatching new turns and appends missing cut-off turns once (`outcome: "interrupted"`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_turn_events_wiring.py tests/test_runner_aw_item_prompts.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) the live runner `log_suffix` registry test passes (and rejects an unregistered `log_suffix`), plus pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`, and `aw check --agent` outputs all passing with zero errors.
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

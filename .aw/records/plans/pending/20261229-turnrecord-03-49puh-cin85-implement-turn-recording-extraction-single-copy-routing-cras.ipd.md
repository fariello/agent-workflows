---
id: 49puh-cin85
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/49puh-cin85.jsonl; use `aw show 49puh-cin85`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement turn_recording extraction, single-copy routing, crash importer, and terminal hook

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the shared turn-recording, single-copy routing, and idempotent crash-import engine in `agent_workflows/turn_recording.py`, and verify and update `agent_workflows/hooks/meta_log_append_gate.py` for post-finalize `op: turn` appends on terminal plan logs and terminal non-IPD logs. This delivers the core execution-recording machinery for specification `11dih-koc76` goals `11dih-koc76 G1` and `11dih-koc76 G2` and requirements `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, and `11dih-koc76 R-06` so Order 04 (`41ziz-tup75`) and Order 05 (`66cut-mow28`) can wire host drivers and CLI commands cleanly in parallel.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Turn extraction, single-copy routing, crash importer, and meta_log_append_gate

- [ ] E-01 Build per-host `op: turn` event extraction from session logs and run state in `agent_workflows/turn_recording.py` (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`).
  - Depends on: none
  - Expected outcome: `build_turn_event` in `agent_workflows/turn_recording.py` parses a host session log (reusing `agent_workflows/run_index.py::_parse_session_steps` and `agent_workflows/turn_telemetry.py`) together with attempt metadata from `state.json` and plan checklist IDs (when the queue item is an IPD, via `agent_workflows/artifact_meta.py::extract_plan_items_from_text`) into a validated `op: turn` event dict and `actor = {"tool": driver_tool}` (with `actor.model` strictly absent). Handles all four registered hosts (`oc`, `agy`, `kiro`, `codex`): OpenCode `cache.read`/`cache.write`; Antigravity `output_tokens` unchanged, `thinking_tokens -> reasoning`, and fallback `total = input + output` without double-counting thinking tokens; Codex `cached_input_tokens -> cache_read`, uncached `input = max(0, input_tokens - cached_input_tokens)`, and `reasoning_tokens -> reasoning`; and Kiro/generic usage keys. Formats bare host numbers as exact canonical decimal strings with `currency: "USD"`, `cost_source: "host-recorded"`, and no `price_rate_set`; supports optional `run_analytics_pricing` pricing (`cost_source: "priced"` + `price_rate_set`); omits `cost`/`cost_source`/`price_rate_set` when no cost exists; omits absent `model`/`requested_model`/`variant`, cut-off `ended_at`/`wall_seconds` (using the last observed event/step timestamp if `>= started_at` for cut-off `outcome: "interrupted"` turns, else omitting both), and unreported token components; deduplicates `34var-nim29` Prompt 1 pairs (`attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl`); computes `items` and `attribution_errors` via `turn_telemetry.build_turn_items_split` with `attribution: "self-reported"`; and skips untracked `adhoc-prompt` runs (`artifact_type == "adhoc-prompt"` or `id6 == "adhoc0"`).
  - Execution state: pending

- [ ] E-02 Implement single-copy turn routing helpers (lane worktree, parked review-sweep branch, and `main` under integration lock) in `agent_workflows/turn_recording.py` (`11dih-koc76 G1`, `11dih-koc76 R-02`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/turn_recording.py` exports `turn_identity_key(ev)`, `log_has_turn_identity(repo_or_wt, id6, identity, *, git_ref=None)`, `record_turn_on_lane(lane_root, id6, event, actor, *, commit_message=None)`, `record_turn_on_main(repo_root, id6, event, actor, *, commit_message=None)`, and `flush_unmerged_lane_turns_to_main(repo_root, lane_root, item, state, *, actor_tool)`. Rules enforced: (a) `record_turn_on_lane` appends `op: turn` via `artifact_meta.append` into the lane worktree's `.aw/records/meta/<id6>.jsonl` and makes a path-scoped commit on the lane branch, checking both the lane copy and `main` so a turn identity is never written twice; (b) `record_turn_on_main` acquires the repository integration lock (`agent_workflows/commit_lock.py` / `runner_shared` integration lock), checks `main`'s `.aw/records/meta/<id6>.jsonl` for duplicates, appends `op: turn`, and commits path-scoped via `aw commit --no-plan` (never modifying or deleting committed turns on a discarded lane); (c) `flush_unmerged_lane_turns_to_main` handles displaced, abandoned, or terminal unmerged attempts by transferring any missing attempt turns to `main` under the integration lock (before any fresh lane is cut) while marking the discarded lane non-adoptable; (d) production turns always target the producing spec or backlog item's `id6`, never a newly produced plan; and (e) post-finalize turns (`merge-conflict`, `audit`) append cleanly after `op: finalize` or terminal `transition`.
  - Execution state: pending

- [ ] E-03 Implement the idempotent crash importer `import_turns_for_run` in `agent_workflows/turn_recording.py` (`11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: `import_turns_for_run(repo_root, run_dir, *, dry_run=False, actor_tool="aw_runs_import_turns", skip_live_check=False)` in `agent_workflows/turn_recording.py` refuses with a typed `LiveRunImportRefusedError` if the run's `driver.lock` is held or unprobeable (using `agent_workflows/platform_lock.py::probe_free`, unless `skip_live_check=True` is passed explicitly by `aw <host> run resume` while holding that run's own lock). Skips untracked `adhoc-prompt` runs cleanly with zero writes and `skipped_reason = "adhoc-prompt"`. Inspects durable run records (`state.json`, `events.jsonl`, `sessions/*.jsonl`) for every ended or cut-off turn (setting `outcome = "interrupted"` when cut off and deriving `ended_at` from the last observed step/event timestamp if `>= started_at`, else omitting `ended_at` and `wall_seconds`), resolves dispatch-order `turn_index` via `turn_telemetry.resolve_dispatch_turn_indices`, checks `(run_id, item_position, attempt, turn_role, turn_index)` across the active lane worktree or parked branch (`aw/parked/<run_id>/<id6>`) AND `main`, skips turns already present anywhere (guaranteeing idempotency on repeat runs), and appends missing turns once to the active mergeable/adoptable lane or parked branch if present, else to `main` under the integration lock via `aw commit --no-plan`. Returns a structured `TurnImportReport` (`imported`, `skipped_existing`, `skipped_adhoc`, `targets`, `dry_run`).
  - Execution state: pending

- [ ] E-04 Verify and update `agent_workflows/hooks/meta_log_append_gate.py` for post-finalize `op: turn` appends on terminal plan logs and terminal non-IPD logs (`11dih-koc76 R-06`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/hooks/meta_log_append_gate.py` keeps `"turn"` in `_TERMINAL_FREE_OPS`, accepts staged post-finalize `op: turn` appends on terminal `ipd` logs (`executed`, `superseded`, `not-executed`) and terminal non-`ipd` logs (`spec` `implemented`, `backlog` `done`, `prompt` `executed`, `research` `reference`), still refuses invalid or non-append `op: turn` mutations (delegated through `artifact_meta.check_staged_log_append`), and updates stale comments referencing `34yef-mak44` for `turn` to `11dih-koc76`.
  - Execution state: pending

- [ ] E-05 Add behavioral tests in `tests/test_turn_recording_and_routing.py` and `tests/test_meta_log_append_gate.py` covering per-host extraction, single-copy routing, crash import, and terminal-log hook acceptance (`11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-06`).
  - Depends on: E-03, E-04
  - Expected outcome: `tests/test_turn_recording_and_routing.py` exercises real git repositories and worktrees to prove: (a) per-host token mapping for OpenCode, Antigravity, Codex, and Kiro fixtures, `AW-ITEM` plan-checklist lookup and `attribution_errors`, `priced` vs `host-recorded` cost, cut-off `interrupted` `ended_at` handling, Prompt 1 deduplication, and `adhoc-prompt` skipping; (b) lane turn reaching `main` once via fast-forward integration; (c) adoptable lane retaining its turns and reaching `main` once after adoption and integration; (d) parked review turns surviving sweep-lane reset on `aw/parked/<run_id>/<id6>`; (e) terminal unmerged, displaced-before-fresh-lane, and audit turns committing in `main` under the integration lock with zero duplicates; and (f) crash importer appending missing turns once (`outcome: "interrupted"` if cut off), remaining idempotent on repeat runs, refusing a live `driver.lock`, and skipping `adhoc-prompt` runs cleanly. `tests/test_meta_log_append_gate.py` proves staged post-finalize `op: turn` appends pass `meta_log_append_gate` on executed plan logs and terminal non-`ipd` logs while invalid `op: turn` payloads are refused.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` already lists `"turn"` alongside `"note"`, `"review"`, and `"review_rebind"`, and `_terminal_append_refusal` allows non-`oq_*` appends on non-`ipd` terminal logs; its module docstring and `_TERMINAL_FREE_OPS` comment currently cite `34yef-mak44` and must be updated to `11dih-koc76` per `11dih-koc76 R-06`.
- `agent_workflows/platform_lock.py::probe_free` probes `driver.lock` without modifying it, matching `agent_workflows/runner_shared.py::peer_drivers` liveness semantics.
- `agent_workflows/commit_lock.py` and `agent_workflows/git_commit_helper.py` provide the repository integration lock and `aw commit --no-plan` path-scoped commit machinery used by `runner_shared.py` when mutating `main`.
- `agent_workflows/artifact_meta.py::read_at` reads committed metadata logs at an arbitrary git ref (`main`, `aw/parked/<run_id>/<id6>`, or a lane branch) without switching worktrees, making cross-branch duplicate turn-identity checks safe and fast.
- `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs` already populates `op: finalize`'s `turns` sequence list from prior `op: turn` events in the lane's `.aw/records/meta/<id>.jsonl`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Checking duplicate turn identities across both the active lane/parked ref (via `git show` / `artifact_meta.read_at`) and `main` prevents double-recording if a driver crashes right after committing a turn on a lane or right after flushing an unmerged attempt to `main`.
- Reading `aw/parked/<run_id>/<id6>` via git plumbing when no live worktree exists for a parked review lets `import_turns_for_run` detect turns already committed onto the parked branch and append any missing cut-off turn onto a temporary worktree for that parked branch (or onto `main` under lock if the branch has already been merged/removed) without touching the shared review-sweep lane.

## Proposed changes (ordered, validatable)

### Single-copy routing and crash-import decision flow

```mermaid
flowchart TD
    S["Host session log + state.json + events.jsonl"] --> Adhoc{"adhoc-prompt (id6 == adhoc0)?"}
    Adhoc -->|"yes"| Skip["Skip cleanly (zero op: turn events)"]
    Adhoc -->|"no"| Build["turn_recording.build_turn_event (per-host tokens, AW-ITEM split, canonical money)"]
    Build --> Mode{"Normal turn end or crash import?"}
    Mode -->|"Normal: mergeable / adoptable / parked lane"| Lane["record_turn_on_lane -> append meta/<id6>.jsonl + commit on lane branch"]
    Mode -->|"Normal: unmerged / displaced / audit"| Main["record_turn_on_main -> integration lock + append + aw commit --no-plan"]
    Mode -->|"Crash import: import_turns_for_run"| Live{"driver.lock live?"}
    Live -->|"yes"| Refuse["Raise LiveRunImportRefusedError"]
    Live -->|"no"| Dup{"Turn identity already in active lane, aw/parked/<run_id>/<id6>, or main?"}
    Dup -->|"yes"| Noop["Skip (idempotent)"]
    Dup -->|"no"| Target{"Active mergeable/adoptable lane or parked branch exists?"}
    Target -->|"yes"| Lane
    Target -->|"no"| Main
```

### Ordered changes

1. **Turn event builder (`agent_workflows/turn_recording.py`):**
   - Implement `build_turn_event` consuming session steps (`run_index._parse_session_steps`), `turn_telemetry.map_turn_role` / `build_turn_items_split` / `format_canonical_decimal`, plan checklist IDs (`artifact_meta.extract_plan_items_from_text`), and optional `run_analytics_pricing` pricing.
   - Enforce `actor = {"tool": driver_tool}` (no `actor.model`), Prompt 1 deduplication, per-host token mapping across OpenCode/Antigravity/Codex/Kiro, and cut-off `interrupted` `ended_at`/`wall_seconds` rules.
2. **Single-copy routing (`agent_workflows/turn_recording.py`):**
   - Implement `log_has_turn_identity` (inspecting worktree file or git ref via `artifact_meta.read_at`), `record_turn_on_lane`, `record_turn_on_main`, and `flush_unmerged_lane_turns_to_main`.
3. **Crash importer (`agent_workflows/turn_recording.py`):**
   - Implement `import_turns_for_run` with live-run `driver.lock` refusal, `adhoc-prompt` skip, dispatch-order `turn_index` resolution, active lane / parked branch / `main` deduplication, `dry_run` preview, and structured `TurnImportReport`.
4. **Terminal-log hook (`agent_workflows/hooks/meta_log_append_gate.py`):**
   - Update stale `34yef-mak44` references for `turn` to `11dih-koc76` and verify post-finalize `op: turn` passes on terminal `ipd` and non-`ipd` logs.
5. **Tests (`tests/test_turn_recording_and_routing.py`, `tests/test_meta_log_append_gate.py`):**
   - Exercise all four hosts, lane/adoptable/parked/main/audit routing, crash import idempotency and live-run refusal, and `meta_log_append_gate` terminal-log acceptance.

## Deferred / out of scope (with reason)

- Wiring `turn_recording.py` calls into `runner_shared.py` (`execute_item_core`, `handle_audit_command`, parked sweep-lane reset, `turn_dispatches`) and `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex`, plus `AW-ITEM` prompt edits: owned by child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
- Exposing `aw runs import-turns` and clone-safe `aw runs turns` CLI commands and `aw show --with-runs` rendering: owned by child `66cut-mow28`.
  - Carrier: 66cut-mow28
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, CLI guides, and running shallow-clone end-to-end and pilot measurements: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/turn_recording.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `tests/test_turn_recording_and_routing.py`, and `tests/test_meta_log_append_gate.py` (4 total `scope_paths`).
- Under-scope: none. Implements the complete turn-extraction, single-copy routing, crash-import, and terminal-hook engine required by `11dih-koc76 R-01`, `R-02`, `R-03`, `R-04`, and `R-06`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py tests/test_meta_log_append_gate.py tests/test_artifact_meta_turn.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `approved` and governs this plan; no spec amendment is needed.
- Documentation updates are owned by child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` resolved single-copy routing and crash import (`OQ-23`) and per-host token and currency semantics (`OQ-20`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`) `build_turn_event` accurately maps OpenCode, Antigravity (output unchanged, no thinking double-count), Codex (`cached_input_tokens` subtracted from `input_tokens`), and Kiro tokens, sets `actor.tool` without `actor.model`, omits absent metadata and unreported tokens, computes `AW-ITEM` splits and `attribution_errors` against plan checklist IDs, handles `host-recorded` USD and `priced` costs, deduplicates Prompt 1 pairs, and skips `adhoc-prompt` runs (`id6: "adhoc0"`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-02`) lane turns reach `main` once via integration, adoptable lane turns stay on the lane and reach `main` once after adoption and integration, parked review turns survive sweep-lane reset on `aw/parked/<run_id>/<id6>`, terminal unmerged / displaced / audit turns commit to `main` under the integration lock (before cutting a fresh lane when displaced) with zero duplicates, and production turns target the spec or backlog `id6`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-02`) `import_turns_for_run` imports missing turns once after a simulated crash (`outcome: "interrupted"` with last-observed or omitted `ended_at`), stays idempotent on repeat runs, checks active lane/parked branch and `main`, skips `adhoc-prompt` runs cleanly, and refuses when `driver.lock` is live.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py` output confirming (`11dih-koc76 AC-02`) staged post-finalize `op: turn` appends pass `meta_log_append_gate` on executed plan logs and terminal non-`ipd` logs while invalid `op: turn` payloads are refused, and stale `34yef-mak44` turn comments are updated to `11dih-koc76`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py`, `aw check --agent`, and `aw check meta --agent` outputs confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) all pass with zero errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 49puh-cin85 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/turn_recording.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `tests/test_turn_recording_and_routing.py`, and `tests/test_meta_log_append_gate.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 49puh-cin85 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 49puh-cin85 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

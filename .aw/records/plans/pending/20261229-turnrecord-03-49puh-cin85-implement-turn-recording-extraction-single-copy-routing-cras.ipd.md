---
id: 49puh-cin85
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/49puh-cin85.jsonl; use `aw show 49puh-cin85`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement turn_recording extraction, single-copy routing, crash importer, and terminal hook

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the shared turn-recording, single-copy routing, and idempotent crash-import engine in `agent_workflows/turn_recording.py` (proposed), and verify and update `agent_workflows/hooks/meta_log_append_gate.py` for post-finalize `op: turn` appends on terminal plan logs and terminal non-IPD logs. This delivers the core execution-recording machinery for specification `11dih-koc76` goals `11dih-koc76 G1` and `11dih-koc76 G2` and requirements `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, and `11dih-koc76 R-06` so Order 04 (`41ziz-tup75`) and Order 05 (`66cut-mow28`) can wire host drivers and Command-Line Interface (CLI) commands cleanly in parallel.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Turn extraction, single-copy routing, crash importer, and meta_log_append_gate

- [x] E-01 Build per-host `op: turn` event extraction from session logs and run state in `agent_workflows/turn_recording.py` (proposed) (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`).
  - Depends on: none
  - Expected outcome: `build_turn_event` in `agent_workflows/turn_recording.py` (proposed) parses a host session log and attempt metadata from `state.json` into a validated `op: turn` event dict and `actor = {"tool": driver_tool}` (with `actor.model` strictly absent):
    1. **Shared step and `AW-ITEM` parsing:** calls `agent_workflows/run_index.py::_parse_session_steps_with_attribution(session_path, ctx, known_item_ids=known_item_ids)` (from Order 01 `89mij-zex34`), passing `known_item_ids = {row["item_id"] for row in artifact_meta.extract_plan_items_from_text(plan_text)}` when the target artifact is a plan (`ipd`) and `known_item_ids = None` for non-checklist artifacts (`spec`, `backlog`, `prompt`, `research`, charging steps to `"unattributed"` with `attribution_errors = 0`). Passes the returned marker-level `attribution_errors` directly into `turn_telemetry.build_turn_items_split` with `attribution: "self-reported"`.
    2. **Per-host token mapping:** handles all four registered hosts (`oc`, `agy`, `kiro`, `codex`): OpenCode `cache.read`/`cache.write`; Antigravity `output_tokens` unchanged, `thinking_tokens -> reasoning`, and fallback `total = input + output` without double-counting thinking tokens; Codex `cached_input_tokens -> cache_read`, uncached `input = max(0, input_tokens - cached_input_tokens)`, and `reasoning_tokens -> reasoning`; and Kiro/generic usage keys. Omits unreported token components rather than writing `0`.
    3. **Canonical money and optional pricing:** formats bare host numbers as exact canonical base-10 decimal strings (`turn_telemetry.format_canonical_decimal`) with `currency: "USD"` (United States Dollars), `cost_source: "host-recorded"`, and no `price_rate_set`; supports optional `agent_workflows/run_analytics_pricing.py` pricing (`cost_source: "priced"` + `price_rate_set`, passing `cost_source="priced"` and `price_schedule` into `build_turn_items_split` and catching `PricingRefusal` cleanly by omitting `cost`/`cost_source`/`price_rate_set`); and omits `cost`/`cost_source`/`price_rate_set` when no cost exists.
    4. **Optional metadata, cut-off timestamps, deduplication, privacy, and ad-hoc skip:** omits absent `model`/`requested_model`/`variant` (never writing empty strings) and never includes forbidden keys (`session_id`, `verify_session_id`, `argv`, prompt bodies, tool I/O, or absolute host paths per `11dih-koc76 R-08`). For cut-off `outcome: "interrupted"` turns, derives `ended_at` from the maximum parsed Coordinated Universal Time (UTC) timestamp across parsed steps, raw session JSONL event timestamps (covering crashes after non-step events such as `step_start` or `text`), and matching `events.jsonl` records if `>= started_at`, else omits both `ended_at` and `wall_seconds`. Deduplicates `34var-nim29` Prompt 1 pairs (`attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl`), and skips untracked `adhoc-prompt` runs (`artifact_type == "adhoc-prompt"` or `id6 == "adhoc0"`).
  - Execution state: performed

- [x] E-02 Implement single-copy turn routing helpers (lane worktree, parked review-sweep branch, and `main` under integration lock) in `agent_workflows/turn_recording.py` (proposed) (`11dih-koc76 G1`, `11dih-koc76 R-02`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/turn_recording.py` exports `turn_identity_key(ev)`, `log_has_turn_identity(repo_or_wt, id6, identity, *, git_ref=None)`, `record_turn_on_lane(lane_root, id6, event, actor, *, commit_message=None)`, `record_turn_on_main(repo_root, id6, event, actor, *, commit_message=None)`, and `flush_unmerged_lane_turns_to_main(repo_root, lane_root, item, state, *, actor_tool)`. Rules enforced:
    1. **Artifact-log access (`45xew-rij49` 4.3):** validate `id6` via `agent_workflows/artifact_core.py::is_valid_artifact_id` and never open `.aw/records/meta/<id>.jsonl` directly outside `artifact_meta`. In `log_has_turn_identity`, read working-tree history via `agent_workflows/artifact_meta.py::history(id6, project_context=...)` when `git_ref is None` and read committed ref history via `agent_workflows/artifact_meta.py::read_at(id6, git_ref, project_context=...)` (falling back to `_read_log_state_at` if a mirror is absent on an intermediate ref) when `git_ref` is supplied; skip cleanly without creating orphan logs if the target metadata log does not exist.
    2. **Lane recording (`record_turn_on_lane`):** checks both the lane working tree and `main` so a turn identity is never written twice, appends `op: turn` via `artifact_meta.append` into the lane worktree's `.aw/records/meta/<id6>.jsonl`, and makes a path-scoped commit on the lane branch via `agent_workflows/git_commit_helper.py::offer_commit` (same path-scoped commit helper as `aw commit --no-plan`).
    3. **Main recording (`record_turn_on_main`):** acquires the repository integration lock via `agent_workflows/runner_shared.py::integration_lock(repo_root, holder_label=...)` (failing closed if `not outcome.acquired`), re-checks `main`'s `.aw/records/meta/<id6>.jsonl` inside the lock for duplicates, appends `op: turn` via `artifact_meta.append`, and commits path-scoped in-process via `agent_workflows/git_commit_helper.py::offer_commit` (which holds `commit_lock.writer_lock` in-process without subprocess deadlock and never modifies or deletes committed turns on a discarded lane).
    4. **Unmerged flush, production target, and post-finalize turns:** `flush_unmerged_lane_turns_to_main` transfers any missing attempt turns from a displaced, abandoned, or terminal unmerged lane to `main` via `record_turn_on_main` (before any fresh lane is cut) while marking the discarded lane non-adoptable; production turns always target the producing spec or backlog item's `id6` (never a newly produced plan); and post-finalize turns (`merge-conflict`, `audit`) append cleanly after `op: finalize` or terminal `transition`.
  - Execution state: performed

- [x] E-03 Implement the idempotent crash importer `import_turns_for_run` in `agent_workflows/turn_recording.py` (proposed) (`11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: `import_turns_for_run(repo_root, run_dir, *, dry_run=False, actor_tool="aw_runs_import_turns", skip_live_check=False)` in `agent_workflows/turn_recording.py`:
    1. **Fail-closed live-run guard:** checks `agent_workflows/platform_lock.py::probe_free(run_dir / "driver.lock")` unless `skip_live_check=True` (passed explicitly by `aw <host> run resume` while holding that run's own lock); refuses with `LiveRunImportRefusedError` whenever `probe_free(...) is not True` (both `False` held and `None` unprobeable).
    2. **Ad-hoc skip and durable run scan:** skips untracked `adhoc-prompt` runs cleanly with zero writes and `skipped_reason = "adhoc-prompt"`. Inspects durable run records (`state.json`, `events.jsonl`, `sessions/*.jsonl`) for every ended or cut-off turn (setting `outcome = "interrupted"` when cut off and deriving `ended_at` from the last observed step, raw session event, or `events.jsonl` UTC timestamp if `>= started_at`, else omitting `ended_at` and `wall_seconds`), and resolves dispatch-order `turn_index` via `turn_telemetry.resolve_dispatch_turn_indices`.
    3. **Cross-branch deduplication and single-copy write:** checks `(run_id, item_position, attempt, turn_role, turn_index)` across the active lane worktree or parked branch (`aw/parked/<run_id>/<id6>`) AND `main`, skipping turns already present anywhere (guaranteeing idempotency on repeat runs). Appends each missing turn once: to the active mergeable/adoptable lane worktree if present; onto `aw/parked/<run_id>/<id6>` via an isolated temporary worktree (`git worktree add`, `record_turn_on_lane`, and guaranteed `git worktree remove --force` in `finally:` without touching the shared review-sweep checkout) when a parked branch exists; else to `main` via `record_turn_on_main` under `runner_shared.integration_lock`. Under `dry_run=True`, performs zero writes and returns the planned `TurnImportReport` (`imported`, `skipped_existing`, `skipped_adhoc`, `targets`, `dry_run`).
  - Execution state: performed

- [x] E-04 Verify and update `agent_workflows/hooks/meta_log_append_gate.py` for post-finalize `op: turn` appends on terminal plan logs and terminal non-IPD logs (`11dih-koc76 R-06`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/hooks/meta_log_append_gate.py` keeps `"turn"` in `_TERMINAL_FREE_OPS`, accepts staged post-finalize `op: turn` appends on terminal `ipd` logs (`executed`, `superseded`, `not-executed`), on terminal non-`ipd` logs (`spec` `implemented` / `superseded`, `backlog` `done`, `research` `archive`, matching `agent_workflows/artifact_meta.py::terminal_statuses_for`), and on `prompt` `executed` logs (`terminal_statuses_for("prompt")` is empty so `terminal_log_refusals` accepts them cleanly), still refuses invalid or non-append `op: turn` mutations (delegated through `artifact_meta.check_staged_log_append`), and updates stale comments referencing `34yef-mak44` for `turn` to `11dih-koc76`.
  - Execution state: performed

- [x] E-05 Add behavioral tests in `tests/test_turn_recording_and_routing.py` (proposed) and `tests/test_meta_log_append_gate.py` covering per-host extraction, single-copy routing, crash import, and terminal-log hook acceptance (`11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-06`).
  - Depends on: E-03, E-04
  - Expected outcome: `tests/test_turn_recording_and_routing.py` (proposed) exercises real git repositories and worktrees to prove: (a) per-host token mapping for OpenCode, Antigravity, Codex, and Kiro fixtures, `AW-ITEM` plan-checklist lookup vs non-IPD `known_item_ids=None` and `attribution_errors`, `priced` (including `PricingRefusal` omission) vs `host-recorded` cost, cut-off `interrupted` `ended_at` handling (including crash after a non-step event and omission when no timestamp `>= started_at`), Prompt 1 deduplication, `11dih-koc76 R-08` omission of forbidden keys/paths, and `adhoc-prompt` skipping; (b) lane turn reaching `main` once via fast-forward integration; (c) adoptable lane retaining its turns and reaching `main` once after adoption and integration; (d) parked review turns surviving sweep-lane reset on `aw/parked/<run_id>/<id6>` and crash-importing onto a parked branch via temporary worktree without dirtying the sweep lane; (e) terminal unmerged, displaced-before-fresh-lane, and audit turns committing in `main` under `runner_shared.integration_lock` with zero duplicates; and (f) crash importer appending missing turns once (`outcome: "interrupted"` if cut off), remaining idempotent on repeat runs, previewing cleanly under `dry_run=True`, refusing held (`False`) and unprobeable (`None`) `driver.lock` states, and skipping `adhoc-prompt` runs cleanly. `tests/test_meta_log_append_gate.py` proves staged post-finalize `op: turn` appends pass `meta_log_append_gate` on executed plan logs and terminal non-`ipd` logs (`spec` `implemented`, `backlog` `done`, `research` `archive`, plus `prompt` `executed`) while invalid `op: turn` payloads are refused.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` already lists `"turn"` alongside `"note"`, `"review"`, and `"review_rebind"`, and `_terminal_append_refusal` allows non-`oq_*` appends on non-`ipd` terminal logs (`spec`: `implemented`/`superseded`; `backlog`: `done`; `research`: `archive`; `prompt` has `terminal_statuses_for("prompt") == frozenset()`); its module docstring and `_TERMINAL_FREE_OPS` comment currently cite `34yef-mak44` and must be updated to `11dih-koc76` per `11dih-koc76 R-06`.
- `agent_workflows/platform_lock.py::probe_free` returns `True` (free/absent), `False` (held), or `None` (unprobeable) without modifying `driver.lock`, matching `agent_workflows/runner_shared.py::peer_drivers` liveness semantics; callers must fail closed whenever `probe_free(...) is not True`.
- `agent_workflows/runner_shared.py::integration_lock` is the repository integration lock shared with `aw oc run`, `aw agy run`, and `aw integration-lock` (distinct from `agent_workflows/commit_lock.py::writer_lock`, which backs `git_commit_helper.offer_commit` and is re-entrant only within the same PID). Holding `runner_shared.integration_lock` and committing path-scoped in-process via `agent_workflows/git_commit_helper.py::offer_commit` serializes cleanly against concurrent runner merges with zero subprocess deadlock.
- `agent_workflows/artifact_meta.py::history` reads working-tree log events without opening `.aw/records/meta/<id>.jsonl` directly (`45xew-rij49` 4.3), while `agent_workflows/artifact_meta.py::read_at` reads committed metadata logs at an arbitrary git ref (`main`, `aw/parked/<run_id>/<id6>`, or a lane branch) without switching worktrees, making cross-branch duplicate turn-identity checks safe and fast.
- `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs` already populates `op: finalize`'s `turns` sequence list from prior `op: turn` events in the lane's `.aw/records/meta/<id>.jsonl`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Checking duplicate turn identities across both the active lane/parked ref (via `artifact_meta.history` on working trees and `artifact_meta.read_at` on git refs) and `main` prevents double-recording if a driver crashes right after committing a turn on a lane or right after flushing an unmerged attempt to `main`.
- Reading `aw/parked/<run_id>/<id6>` via git plumbing when no live worktree exists for a parked review lets `import_turns_for_run` detect turns already committed onto the parked branch and append any missing cut-off turn onto an isolated temporary worktree for that parked branch (cleaned up in `finally:`, or onto `main` under `runner_shared.integration_lock` if the branch has already been merged/removed) without touching the shared review-sweep lane.

## Proposed changes (ordered, validatable)

### Single-copy routing and crash-import decision flow

```mermaid
flowchart TD
    S["Host session log + state.json + events.jsonl"] --> Adhoc{"adhoc-prompt (id6 == adhoc0)?"}
    Adhoc -->|"yes"| Skip["Skip cleanly (zero op: turn events)"]
    Adhoc -->|"no"| Build["turn_recording.build_turn_event (per-host tokens, AW-ITEM split, canonical money)"]
    Build --> Mode{"Normal turn end or crash import?"}
    Mode -->|"Normal: mergeable / adoptable / parked lane"| Lane["record_turn_on_lane -> append meta/<id6>.jsonl + commit on lane branch"]
    Mode -->|"Normal: unmerged / displaced / audit"| Main["record_turn_on_main -> runner_shared.integration_lock + append + git_commit_helper.offer_commit"]
    Mode -->|"Crash import: import_turns_for_run"| Live{"probe_free(driver.lock) is True?"}
    Live -->|"no (held or unprobeable)"| Refuse["Raise LiveRunImportRefusedError"]
    Live -->|"yes"| Dup{"Turn identity already in active lane, aw/parked/<run_id>/<id6>, or main?"}
    Dup -->|"yes"| Noop["Skip (idempotent)"]
    Dup -->|"no"| Target{"Active mergeable/adoptable lane or parked branch exists?"}
    Target -->|"yes"| Lane
    Target -->|"no"| Main
```

### Ordered changes

1. **Turn event builder (`agent_workflows/turn_recording.py` (proposed)):**
   - Implement `build_turn_event` consuming `run_index._parse_session_steps_with_attribution`, `turn_telemetry.map_turn_role` / `build_turn_items_split` / `format_canonical_decimal`, plan checklist IDs (`artifact_meta.extract_plan_items_from_text` for `ipd`, `None` for non-IPD), and optional `run_analytics_pricing` pricing (omitting cost cleanly on `PricingRefusal`).
   - Enforce `actor = {"tool": driver_tool}` (no `actor.model`), `11dih-koc76 R-08` privacy hygiene, Prompt 1 deduplication, per-host token mapping across OpenCode/Antigravity/Codex/Kiro, and cut-off `interrupted` `ended_at`/`wall_seconds` derivation across steps, raw session events, and `events.jsonl`.
2. **Single-copy routing (`agent_workflows/turn_recording.py` (proposed)):**
   - Implement `log_has_turn_identity` (inspecting working-tree logs via `artifact_meta.history` or git refs via `artifact_meta.read_at`), `record_turn_on_lane`, `record_turn_on_main` (holding `runner_shared.integration_lock` and committing in-process via `git_commit_helper.offer_commit`), and `flush_unmerged_lane_turns_to_main`.
3. **Crash importer (`agent_workflows/turn_recording.py` (proposed)):**
   - Implement `import_turns_for_run` with fail-closed `probe_free(...) is not True` live-run refusal, `adhoc-prompt` skip, dispatch-order `turn_index` resolution, active lane / parked branch (via isolated temporary worktree cleaned up in `finally:`) / `main` deduplication and writes, `dry_run` preview, and structured `TurnImportReport`.
4. **Terminal-log hook (`agent_workflows/hooks/meta_log_append_gate.py`):**
   - Update stale `34yef-mak44` references for `turn` to `11dih-koc76` and verify post-finalize `op: turn` passes on terminal `ipd` (`executed`, `superseded`, `not-executed`), terminal non-`ipd` (`spec` `implemented`/`superseded`, `backlog` `done`, `research` `archive`), and `prompt` `executed` logs.
5. **Tests (`tests/test_turn_recording_and_routing.py` (proposed), `tests/test_meta_log_append_gate.py`):**
   - Exercise all four hosts, lane/adoptable/parked/main/audit routing, crash import idempotency and live/unprobeable lock refusal, and `meta_log_append_gate` terminal-log acceptance.

## Deferred / out of scope (with reason)

- Wiring `turn_recording.py` calls into `runner_shared.py` (`execute_item_core`, `handle_audit_command`, parked sweep-lane reset, `turn_dispatches`) and `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex`, plus `AW-ITEM` prompt edits: owned by child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
- Exposing `aw runs import-turns` and clone-safe `aw runs turns` CLI commands and `aw show --with-runs` rendering: owned by child `66cut-mow28`.
  - Carrier: 66cut-mow28
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, CLI guides, and running shallow-clone end-to-end and pilot measurements: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/turn_recording.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `tests/test_turn_recording_and_routing.py`, and `tests/test_meta_log_append_gate.py` (4 total `scope_paths`).
- Under-scope: none. Implements the complete turn-extraction, single-copy routing, crash-import, and terminal-hook engine required by `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, and `11dih-koc76 R-06`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py tests/test_meta_log_append_gate.py tests/test_artifact_meta_turn.py` (where `tests/test_artifact_meta_turn.py` is created by prerequisite Order 02 `20yuw-hud44`)
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and governs this plan; no spec amendment is needed.
- Documentation updates are owned by child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` resolved single-copy routing and crash import (`OQ-23`) and per-host token and currency semantics (`OQ-20`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`) `build_turn_event` accurately maps OpenCode, Antigravity (output unchanged, no thinking double-count), Codex (`cached_input_tokens` subtracted from `input_tokens`), and Kiro tokens, sets `actor.tool` without `actor.model`, omits absent metadata, forbidden keys/paths (`11dih-koc76 R-08`), and unreported tokens, computes `AW-ITEM` splits and marker-level `attribution_errors` against plan checklist IDs (and `known_item_ids=None` on non-IPD artifacts), handles `host-recorded` USD and `priced` costs (omitting cleanly on `PricingRefusal`), derives cut-off `interrupted` `ended_at` from steps/session events/`events.jsonl` or omits both, deduplicates Prompt 1 pairs, and skips `adhoc-prompt` runs (`id6: "adhoc0"`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py
    Using --randomly-seed=888954884
    collected 12 items
    tests/test_turn_recording_and_routing.py ............ [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    12 passed in 3.96s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-02`) lane turns reach `main` once via integration, adoptable lane turns stay on the lane and reach `main` once after adoption and integration, parked review turns survive sweep-lane reset on `aw/parked/<run_id>/<id6>`, terminal unmerged / displaced / audit turns commit to `main` under `runner_shared.integration_lock` via `git_commit_helper.offer_commit` (before cutting a fresh lane when displaced) with zero duplicates, and production turns target the spec or backlog `id6`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py
    Using --randomly-seed=888954884
    collected 12 items
    tests/test_turn_recording_and_routing.py ............ [100%]
    12 passed in 3.96s
    ```
    Covers `test_lane_turn_and_adoptable_lane_reach_main_once_via_integration`, `test_parked_review_turns_survive_sweep_lane_reset`, and `test_flush_displaced_terminal_unmerged_audit_and_production_target`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py` output confirming (`11dih-koc76 AC-02`) `import_turns_for_run` imports missing turns once after a simulated crash (`outcome: "interrupted"` with last-observed or omitted `ended_at`), appends to parked branches via isolated temporary worktrees without touching the sweep lane, previews cleanly under `dry_run=True`, stays idempotent on repeat runs, checks active lane/parked branch and `main`, skips `adhoc-prompt` runs cleanly, and refuses when `probe_free(driver.lock)` is `False` (held) or `None` (unprobeable).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_recording_and_routing.py
    Using --randomly-seed=888954884
    collected 12 items
    tests/test_turn_recording_and_routing.py ............ [100%]
    12 passed in 3.96s
    ```
    Covers `test_import_turns_for_run_crash_idempotency_dry_run_and_main_routing`, `test_import_turns_for_run_active_lane_and_parked_branch_temp_worktree`, `test_import_turns_for_run_live_lock_unprobeable_and_adhoc_skip`, and `test_import_turns_for_run_preserves_dispatch_order_across_zero_step_turns`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py` output confirming (`11dih-koc76 AC-02`) staged post-finalize `op: turn` appends pass `meta_log_append_gate` on executed plan logs, terminal non-`ipd` logs (`spec` `implemented`, `backlog` `done`, `research` `archive`), and `prompt` `executed` logs while invalid `op: turn` payloads are refused, and stale `34yef-mak44` turn comments are updated to `11dih-koc76`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py
    Using --randomly-seed=1173193161
    collected 35 items
    tests/test_meta_log_append_gate.py ................................... [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    35 passed in 6.38s
    ```
    Stale `34yef-mak44` turn comments in `agent_workflows/hooks/meta_log_append_gate.py` updated to `11dih-koc76`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py`, `aw check --agent`, and `aw check meta --agent` outputs confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`) all pass with zero errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12529 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4037 passed, 1 skipped, 7 warnings in 29.19s (exit 0)

    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_turn.py
    collected 40 items
    40 passed in 0.71s

    $ python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py
    Success: no issues found in 2 source files

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}
    ```
  - Result: pass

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

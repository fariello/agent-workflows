---
id: 44tuz-sef46
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44tuz-sef46.jsonl; use `aw show 44tuz-sef46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set turnrecord: implement spec 11dih-koc76 tracked turn events

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in plan Set `turnrecord` to implement specification `11dih-koc76` (`implementing`, graduated from `approved`: tracked `op: turn` events, `AW-ITEM` self-reported per-item cost attribution, exact canonical base-10 decimal money amounts with ISO 4217 currencies and offline `.aw/config/` conversion, `turns` and `turn_items` SQLite cache tables, single-copy lane/parked/main turn routing with idempotent crash import, and single-source parity with `agent_workflows/run_index.py`; no release gate, per specification `11dih-koc76` Section 0):

- Child `89mij-zex34` (Order 01) creates canonical stdlib-only `agent_workflows/turn_telemetry.py` (proposed: `TURN_ROLES` 16-role registry, strict `log_suffix` and item-action mapper, dispatch-order `turn_index` resolution across 0-step turns and `turn_correction_packet` retries, `AwItemTracker` with plan-checklist lookup and `attribution_errors`, `build_turn_items_split`, canonical base-10 decimal formatting, and offline `.aw/config/project.json` `currency_exchange_rates` conversion) and rewires `agent_workflows/run_index.py` onto it.
- Child `20yuw-hud44` (Order 02, depends on `89mij-zex34`) moves `"turn"` from `RESERVED_OPS` to `COVERED_OPS` in `agent_workflows/artifact_meta.py`, enforces `11dih-koc76 R-01`, `R-03`, `R-04`, and `R-08` validation across writer and deterministic replay, adds `turns` and `turn_items` SQLite cache tables (`LOADER_VERSION = "log_v12"`, `idx_turns_identity`, cross-log collision defect reporting, `query_turns`, `query_turn_items`), updates the seven existing registry/table-count test modules, and adds `tests/test_artifact_meta_turn.py` (proposed).
- Child `49puh-cin85` (Order 03, depends on `20yuw-hud44`) builds `agent_workflows/turn_recording.py` (proposed) for per-host `op: turn` extraction (OpenCode, Antigravity, Codex, Kiro), single-copy routing (lane, adoptable lane, parked review-sweep branch, `main` under `runner_shared.integration_lock` with in-process `git_commit_helper.offer_commit`, `adhoc-prompt` skip), and the idempotent crash importer `import_turns_for_run` (with fail-closed live-run `driver.lock` refusal), and verifies and updates `agent_workflows/hooks/meta_log_append_gate.py`.
- Child `41ziz-tup75` (Order 04, depends on `49puh-cin85`, parallel with `66cut-mow28`) adds the `AW-ITEM: <id>` instruction to execute, verify, and correction prompts in `agent_workflows/runner_shared.py`, records durable `turn_dispatches` (including Prompt 1 `review-step-01-<p1_lbl>` and `run_nogo_answer_clearing`) and wires single-copy `op: turn` emission (`actor.tool = host_labels.id`) across lane, adoptable, parked, unmerged, displaced, `validate`, and `audit` paths, hooks `import_turns_for_run` into `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex` (plus Kiro's internal `fresh-session` retry), and adds the live runner `log_suffix` registry test.
- Child `66cut-mow28` (Order 05, depends on `49puh-cin85`, parallel with `41ziz-tup75`) implements `agent_workflows/turn_cli.py` (proposed), registers `aw runs import-turns` and clone-safe `aw runs turns` (with `self-reported` V-item medians/totals and offline `--currency` conversion) in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (updating `runs` help text and its two synchronized tests `tests/test_run_analytics_cli.py` and `tests/test_runs_answer.py`), and enhances `agent_workflows/meta_cli.py::render_artifact_runs_human` for tracked `turns` and `turn_items`.
- Child `87xec-raz90` (Order 06, depends on `41ziz-tup75` and `66cut-mow28`) updates the managed `AGENTS.md` block within the 8,192-byte budget via `agent_workflows/engine.py` and `tools.regen_agents_block`, updates `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md`, runs `git clone --depth 1` end-to-end and deterministic pilot measurements (deterministic-fixture `unattributed` step share plus executed-Set JSON Lines (JSONL) byte growth and write cost), and runs whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set turnrecord children

- [ ] E-01 CONFIRM 89mij-zex34 REACHED executed
  - Depends on: none
  - Expected outcome: Child `89mij-zex34` creates `agent_workflows/turn_telemetry.py` (`TURN_ROLES`, `map_turn_role`, `resolve_dispatch_turn_indices`, `AwItemTracker`, `build_turn_items_split`, `format_canonical_decimal`, offline `.aw/config/project.json` `currency_exchange_rates` conversion), rewires `agent_workflows/run_index.py` for 0-step and `turn_correction_packet` parity (`11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`), passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 20yuw-hud44 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `20yuw-hud44` registers `op: turn` in `agent_workflows/artifact_meta.py`, enforces `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, and `11dih-koc76 R-08` validation across writer and deterministic replay (`11dih-koc76 G1`, `11dih-koc76 G2`), adds `turns` and `turn_items` SQLite tables (`LOADER_VERSION = "log_v12"`, `idx_turns_identity`, cross-log collision defect reporting, `11dih-koc76 R-05`), updates all seven registry/table-count test modules, adds `tests/test_artifact_meta_turn.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 49puh-cin85 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `49puh-cin85` implements `agent_workflows/turn_recording.py` (per-host extraction across OpenCode/Antigravity/Codex/Kiro, single-copy lane/adoptable/parked/main routing, and idempotent `import_turns_for_run` with live-run refusal), updates and verifies `agent_workflows/hooks/meta_log_append_gate.py` (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-06`), passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 41ziz-tup75 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `41ziz-tup75` adds `AW-ITEM: <id>` instructions to execute/verify/correction prompts in `agent_workflows/runner_shared.py`, records `turn_dispatches` and wires single-copy `op: turn` emission across lane, adoptable, parked, unmerged, displaced, and `audit` paths, hooks crash import into `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex` (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-07`), passes the live runner `log_suffix` registry test and validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 66cut-mow28 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `66cut-mow28` implements `agent_workflows/turn_cli.py`, registers `aw runs import-turns` and clone-safe `aw runs turns` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`, enhances `agent_workflows/meta_cli.py::render_artifact_runs_human` for tracked `turns` and `turn_items` labelled `self-reported` (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`), passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 87xec-raz90 REACHED executed
  - Depends on: E-04, E-05
  - Expected outcome: Child `87xec-raz90` updates `AGENTS.md` managed block (within the 8,192-byte budget via `agent_workflows/engine.py` and `tools.regen_agents_block`), updates `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md`, runs real `git clone --depth 1` end-to-end and deterministic pilot measurements (`unattributed` step share plus executed-Set JSONL byte growth and write cost), completes whole-Set verification on combined `HEAD` (`11dih-koc76 G1`..`G3`, `11dih-koc76 R-01`..`R-08`), and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `89mij-zex34` | `20261229-turnrecord-01-89mij-zex34-extract-shared-turn-telemetry-primitives-and-align-run-index.ipd.md` | Create canonical `turn_telemetry.py` (`TURN_ROLES`, suffix/action mapper, dispatch-order `turn_index`, `AwItemTracker`, `build_turn_items_split`, exact decimal formatting, offline `.aw/config/` currency conversion) and rewire `run_index.py` parity. | none |
| 02 | `20yuw-hud44` | `20261229-turnrecord-02-20yuw-hud44-register-op-turn-schema-privacy-validation-replay-and-sqlite.ipd.md` | Move `turn` to `artifact_meta.COVERED_OPS`, enforce `R-08` writer/replay security and privacy checks, add `turns`/`turn_items` SQLite tables (`LOADER_VERSION = "log_v12"`, cross-log collision defect reporting), and update tests. | `executed:89mij-zex34` |
| 03 | `49puh-cin85` | `20261229-turnrecord-03-49puh-cin85-implement-turn-recording-extraction-single-copy-routing-cras.ipd.md` | Implement `turn_recording.py` (per-host extraction across OpenCode/Antigravity/Codex/Kiro, single-copy lane/adoptable/parked/main routing, idempotent `import_turns_for_run` crash importer) and update/verify `meta_log_append_gate.py`. | `executed:20yuw-hud44` |
| 04 | `41ziz-tup75` | `20261229-turnrecord-04-41ziz-tup75-wire-runner-shared-and-host-drivers-for-aw-item-prompts-turn.ipd.md` | Add `AW-ITEM` prompt instructions, record `turn_dispatches`, wire single-copy `op: turn` emission across lane/adoptable/parked/unmerged/displaced/validate/audit paths in `runner_shared.py`, hook crash import into `aw <host> run resume` across `oc`, `agy`, `kiro`, and `codex`, and wire Kiro `fresh-session`. | `executed:49puh-cin85` |
| 05 | `66cut-mow28` | `20261229-turnrecord-05-66cut-mow28-add-aw-runs-import-turns-clone-safe-aw-runs-turns-queries-an.ipd.md` | Implement `turn_cli.py`, register `aw runs import-turns` and clone-safe `aw runs turns` (with `self-reported` V-item medians and offline `--currency` conversion) in `cli.py` and `command_surface.py` (syncing `runs` help tests), and enhance `aw show --with-runs` rendering in `meta_cli.py`. | `executed:49puh-cin85` |
| 06 | `87xec-raz90` | `20261229-turnrecord-06-87xec-raz90-sync-agents-md-and-docs-run-shallow-clone-and-pilot-measurem.ipd.md` | Sync `AGENTS.md` managed block (within 8,192 B cap), update `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md`, run `git clone --depth 1` end-to-end and deterministic pilot `unattributed`/log-growth measurements, and verify Set `turnrecord` on combined `HEAD`. | `executed:41ziz-tup75, executed:66cut-mow28` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 89mij-zex34 (turn_telemetry canonical primitives & run_index parity)"] --> O2["Order 02: 20yuw-hud44 (artifact_meta op: turn, R-08 privacy, turns & turn_items cache log_v12)"]
    O2 --> O3["Order 03: 49puh-cin85 (turn_recording extraction, single-copy routing, crash importer, meta_log_append_gate)"]
    O3 --> O4["Order 04: 41ziz-tup75 (runner_shared & 4 host drivers AW-ITEM prompts, turn emission, resume import)"]
    O3 --> O5["Order 05: 66cut-mow28 (aw runs import-turns, clone-safe aw runs turns, aw show --with-runs rendering)"]
    O4 --> O6["Order 06: 87xec-raz90 (AGENTS.md & docs sync, shallow-clone end-to-end, pilot measurements, whole-Set verify)"]
    O5 --> O6
    O6 --> Done{"All 6 children executed on disk?"}
    Done -->|"Yes"| Retire["Runner retires orchestrator 44tuz-sef46 to executed"]
    Done -->|"No"| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- One canonical implementation (`agent_workflows/turn_telemetry.py`) is shared with `agent_workflows/run_index.py` for the 16-role `TURN_ROLES` enum, strict `log_suffix` and item-action mapping (including `conformance-correction-N`, unsuffixed `turn_correction_packet` retries, `questions-reask`, `nogo-answer-reask`, Kiro `fresh-session`, `inject-<N>`, `validate -> audit`, and Prompt 1 deduplication), `AwItemTracker` with plan-checklist lookup and `attribution_errors`, `build_turn_items_split`, exact base-10 `format_canonical_decimal`, offline `.aw/config/project.json` `currency_exchange_rates` conversion, and dispatch-order `turn_index` assignment across 0-step turns (`11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`). Owner: `89mij-zex34`.
- `op: turn` moves from `RESERVED_OPS` to `COVERED_OPS` in `agent_workflows/artifact_meta.py` with registered schema, five queueable artifact types, `actor.tool` required / `actor.model` absent, per-log duplicate turn-identity refusal, writer and deterministic replay `11dih-koc76 R-08` security and privacy enforcement (strict nested key allowlists, control-char and absolute-path refusal, writer leak-sanitizer without machine-local leak ruleset in replay), `turns` and `turn_items` SQLite tables with `LOADER_VERSION = "log_v12"`, `idx_turns_identity`, cross-log collision metadata defect reporting, and all seven existing registry/table-count test modules updated (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-05`, `11dih-koc76 R-08`, `11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-05`, `11dih-koc76 AC-06`). Owner: `20yuw-hud44`.
- `agent_workflows/turn_recording.py` extracts `op: turn` events accurately across OpenCode, Antigravity, Codex, and Kiro, routes turns single-copy to lane, adoptable lane, parked review-sweep branch, or `main` under integration lock (skipping `adhoc-prompt` runs), provides the idempotent crash importer `import_turns_for_run` refusing live runs, and `agent_workflows/hooks/meta_log_append_gate.py` accepts post-finalize `op: turn` appends on terminal `ipd` and non-`ipd` logs with updated `11dih-koc76` comments (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-06`, `11dih-koc76 AC-01`, `11dih-koc76 AC-02`). Owner: `49puh-cin85`.
- Execute, verify, and correction runner prompts in `agent_workflows/runner_shared.py` include the `AW-ITEM: <id>` instruction without colliding with final-line review markers, `runner_shared.py` records durable `turn_dispatches` and emits single-copy `op: turn` events across lane, adoptable, parked, terminal unmerged, displaced, and `audit` paths (passing the live runner `log_suffix` registry test), and `aw <host> run resume` runs crash import idempotently across `oc`, `agy`, `kiro`, and `codex` (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-07`, `11dih-koc76 AC-01`, `11dih-koc76 AC-02`, `11dih-koc76 AC-07`). Owner: `41ziz-tup75`.
- `aw runs import-turns <run-id>` and clone-safe `aw runs turns` (answering "median tokens and cost per V-item" labelled `self-reported`, with offline `--currency` conversion labelled `converted` and mixed-currency / missing-rate refusals) are registered in `cli.py` and `command_surface.py` with full `--help`, `aw show <id6> --with-runs` renders tracked `turns` and `turn_items` labelled `[source: tracked]` and `[self-reported]`, and `aw runs analyze` does not regress (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`, `11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-07`). Owner: `66cut-mow28`.
- The managed `AGENTS.md` block (regenerated via `tools.regen_agents_block` within 8,192 bytes), `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md` are synced with zero em/en dashes, real `git clone --depth 1` end-to-end queries and `op: finalize` interoperability pass, pilot measurements report both `unattributed` step share and executed-Set JSONL byte growth / append latency, and whole-Set verification passes on combined `HEAD` (`11dih-koc76 R-07`, `11dih-koc76 AC-01` through `11dih-koc76 AC-07`). Owner: `87xec-raz90`.

## Cross-IPD validation

- Child `89mij-zex34` (Order 01) establishes `agent_workflows/turn_telemetry.py` and `agent_workflows/run_index.py` parity consumed by `20yuw-hud44` (Order 02), `49puh-cin85` (Order 03), `41ziz-tup75` (Order 04), and `66cut-mow28` (Order 05). Owner: `89mij-zex34`.
- Child `20yuw-hud44` (Order 02) establishes the `op: turn` log schema, `R-08` validation, and `turns`/`turn_items` SQLite cache tables (`LOADER_VERSION = "log_v12"`) consumed by `49puh-cin85` (Order 03) and `66cut-mow28` (Order 05). Owner: `20yuw-hud44`.
- Child `49puh-cin85` (Order 03) establishes `agent_workflows/turn_recording.py` and `meta_log_append_gate.py` consumed by parallel children `41ziz-tup75` (Order 04) and `66cut-mow28` (Order 05). Owner: `49puh-cin85`.
- Children `41ziz-tup75` (Order 04) and `66cut-mow28` (Order 05) declare strictly disjoint `scope_paths` (`runner_shared.py`, `runners/*.py`, and its two test modules versus `turn_cli.py`, `cli.py`, `command_surface.py`, `meta_cli.py`, its two new CLI test modules, and synchronized `test_run_analytics_cli.py` / `test_runs_answer.py`) so both execute safely in parallel. Owners: `41ziz-tup75`, `66cut-mow28`.
- Child `87xec-raz90` (Order 06) depends on `executed:41ziz-tup75` and `executed:66cut-mow28` and validates the entire combined Set on merged `HEAD`: shallow-clone `git clone --depth 1` queries, `op: finalize` `turns[]` interop with stubbed `handle_audit_command`, deterministic-fixture pilot `unattributed` step share and JSONL byte-growth measurements, `aw runs analyze` non-regression, `AGENTS.md` 8,192-byte budget, companion containment, and `tools.regen_agents_block --check`, docs and `--help` verification, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`, `aw attention --check`, and `aw sanitize --agent`. Owner: `87xec-raz90`.

## Deferred / out of scope (with reason)

- Recording `op: finalize`, `changed_paths`, `plan_items`, post-finalize evidence integrity (`aw check meta`), and `executed_transition_gate`: explicitly non-goal `N1` of specification `11dih-koc76`, owned by sibling specification `34yef-mak44` (Set `execrecord`).
  - Carrier-Declined: explicitly non-goal N1 of approved specification 11dih-koc76; owned independently by sibling specification 34yef-mak44.
- Indexing per-model-step rows (`turn_steps`) and the nine local run-tree tables or migrating `aw runs analyze` onto SQLite: explicitly non-goal `N2` of specification `11dih-koc76`, owned by implemented sibling specification `54kat-nex28`.
  - Carrier-Declined: explicitly non-goal N2 of approved specification 11dih-koc76; already delivered by implemented specification 54kat-nex28.
- Converting money amounts at storage time or fetching exchange rates over the network: explicitly non-goal `N3` of specification `11dih-koc76` (`45xew-rij49` constraint `C8`).
  - Carrier-Declined: explicitly non-goal N3 of approved specification 11dih-koc76; storage keeps original currencies and display conversion reads strictly from `.aw/config/`.
- Retroactively backfilling `op: turn` events into already-committed terminal `.aw/records/meta/<id>.jsonl` logs from before this spec lands: explicitly non-goal `N4` of specification `11dih-koc76` (`45xew-rij49` `OQ-30`).
  - Carrier-Declined: explicitly non-goal N4 of approved specification 11dih-koc76; pre-existing terminal logs remain unchanged.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `turnrecord` children `89mij-zex34`, `20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`, and `87xec-raz90` and performs no direct code or documentation edits.
- Under-scope: none in Set ownership. Every goal (`11dih-koc76 G1` through `G3`), mandatory requirement (`11dih-koc76 R-01` through `R-08`), acceptance criterion (`11dih-koc76 AC-01` through `AC-07`), delegated choice (Section 8 items 1 through 5), and Section 9 log-growth measurement of specification `11dih-koc76` (`implementing`, graduated from `approved`) is assigned to a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `89mij-zex34`: `tests/test_turn_telemetry_and_currencies.py`, `tests/test_run_index_turn_steps_parity.py`, `tests/test_run_index_tables.py`, `tests/test_run_index_core.py`, `tests/test_run_index_cli_and_coverage.py`, `tests/test_run_index_analyze_migration.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_telemetry.py agent_workflows/run_index.py`, and `aw check --agent`.
- Child `20yuw-hud44`: `tests/test_artifact_meta_turn.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_finalize.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_run_index_performance.py`, `tests/test_artifact_meta_replay.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `49puh-cin85`: `tests/test_turn_recording_and_routing.py`, `tests/test_meta_log_append_gate.py`, `tests/test_artifact_meta_turn.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_recording.py agent_workflows/hooks/meta_log_append_gate.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `41ziz-tup75`: `tests/test_runner_turn_events_wiring.py`, `tests/test_runner_aw_item_prompts.py`, `tests/test_turn_recording_and_routing.py`, `tests/test_runner_queue_binding.py`, `tests/test_runner_fallback_bindings.py`, `tests/test_runner_finalize_verdicts.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`, and `aw check --agent`.
- Child `66cut-mow28`: `tests/test_runs_import_turns_cli.py`, `tests/test_runs_turns_query_cli.py`, `tests/test_command_surface_declarations.py`, `tests/test_runs_flag_position_parity.py`, `tests/test_run_analytics_cli.py`, `tests/test_runs_answer.py`, `tests/test_run_index_cli_and_coverage.py`, `tests/test_run_index_analyze_migration.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`, and `aw check --agent`.
- Child `87xec-raz90`: `tests/test_turn_events_e2e_and_pilot.py`, `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_instrdiscovery_packaging_layouts.py`, `tests/test_walktest_offline.py`, `tests/test_companion_containment_and_storage.py`, `tests/test_records_readme_pointers.py`, `tests/test_docs_check.py`, `python3 -m tools.regen_agents_block --check`, plus whole-Set combined `HEAD` checks: all 10 new Set `turnrecord` test modules, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Specification `11dih-koc76` is `implementing` (graduated from `approved`) with maintainer questions `OQ-20`, `OQ-23`, and `OQ-31` resolved, and all five delegated implementation-plan choices in specification `11dih-koc76` Section 8 are resolved across this Set: (1) standalone crash importer `aw runs import-turns <run-id>` (`66cut-mow28`); (2) offline exchange rates under `.aw/config/project.json` key `currency_exchange_rates` with optional `.aw/config/local.json` override (`89mij-zex34`); (3) dispatch-order `turn_index` from `state.json` `turn_dispatches` mirrored in `events.jsonl` with deterministic legacy fallback (`89mij-zex34`, `41ziz-tup75`); (4) clone-safe query command `aw runs turns` alongside `aw show <id6> --with-runs` (`66cut-mow28`); and (5) `AW-ITEM` prompt edits in `runner_shared.py` (`41ziz-tup75`) plus deterministic pilot measurement of `unattributed` step share and Set byte growth (`87xec-raz90`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 89mij-zex34 --history` output confirming `89mij-zex34` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 20yuw-hud44 --history` output confirming `20yuw-hud44` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-06`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 49puh-cin85 --history` output confirming `49puh-cin85` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 41ziz-tup75 --history` output confirming `41ziz-tup75` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`, `11dih-koc76 AC-07`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 66cut-mow28 --history` output confirming `66cut-mow28` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-07`).
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 87xec-raz90 --history` output confirming `87xec-raz90` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-06`, `11dih-koc76 AC-07`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 44tuz-sef46 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This orchestrator plan coordinates Set `turnrecord` and performs no direct code edits; all implementation and verification work is assigned to children `89mij-zex34`, `20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`, and `87xec-raz90`.
2. Scope fence: this orchestrator plan declares `scope_paths` covering `.aw/records/plans/**/20261229-turnrecord-*.ipd.md` solely for Set plan coordination. Do not expand scope casually; if coordination genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. Honesty rule: paste the ACTUAL runner output (`aw show <child-id6> --history` plus `aw ipd lint --phase post-transition --agent` or `Result:` lines from `.aw/records/plans/executed/`) for every `V-*` item if retiring manually; never claim a child executed without checking disk state.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 44tuz-sef46 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization or rollup retirement is required once all six children reach `executed` on disk. In runner execution (`AW_EXECUTION_ROLE=worker` must not call `aw ipd finalize`), the runner coordinator retires this orchestrator via `ipd_lifecycle.retire_orchestrator` (`transition` to `executed` with `path` and no `op: finalize`); in a manual standalone session, run `aw ipd finalize 44tuz-sef46 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 54muw-kan51
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/54muw-kan51.jsonl; use `aw show 54muw-kan51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set execrecord: implement spec 34yef-mak44 tracked finalize execution record

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in plan Set `execrecord` to deliver graduated backlog item `20pic-dex34` and implement approved specification `34yef-mak44` (`Blocks-Release: next`). Together, the six children deliver tracked `op: finalize` metadata log events, git-computed `changed_paths` and per-item `plan_items` SQLite cache tables (`LOADER_VERSION` bump to `"log_v11"`), and attempt-level verifier verdict plumbing across all four runner hosts. They also enforce writer and replay refusal of non-orchestrator bare `transition -> executed` appends and writer refusal of new scope-field `op: set`/`unset` writes, harden `executed_transition_gate`, add post-finalize `evidence-changed-after-finalize` integrity checking in `aw check meta`, add clone-safe Command-Line Interface (CLI) queries on `aw find`, and complete documentation plus whole-Set verification on combined `HEAD`:

- Child `42buh-dik66` (Order 01) registers `op: finalize` in `agent_workflows/artifact_meta.py` (leaving `turn` in `RESERVED_OPS`), adds shared item and evidence-digest helpers, enforces `34yef-mak44 R-01` and `34yef-mak44 R-12` validation in writer and replay while preserving `34yef-mak44 R-10` historical replay compatibility, adds `changed_paths` and `plan_items` tables (`idx_changed_paths_path`, `scope_exceptions` projection, `LOADER_VERSION = "log_v11"`), and exposes `query_changed_paths` and `query_plan_items`.
- Child `40tan-yut50` (Order 02, depends on `42buh-dik66`) switches `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py`) to compute git `changed_paths` with rename detection (failing closed on missing receipt or base commit) and emit `op: finalize` for every finalized plan (child and hand-finalized orchestrator alike), adds `--verifier-verdict`, `--decided-by`, and `--decision` CLI flags, and adds `op: finalize` acceptance to `executed_transition_gate.py`.
- Child `78han-nah62` (Order 03, depends on `40tan-yut50`) maps attempt-level verifier verdicts in `agent_workflows/runner_shared.py` and forwards them through the fallback `driver_finalize` lambda and all four host `driver_finalize` wrappers (`oc`, `agy`, `codex`, `kiro`) into `aw ipd finalize`.
- Child `34piy-cog36` (Order 04, depends on `40tan-yut50`, parallel with `78han-nah62`) enables `34yef-mak44 R-10` writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths`, enables `34yef-mak44 R-01` writer and `replay()` refusal of non-orchestrator bare `transition -> executed` appends (deferred from `42buh-dik66` Round 1 `PR-002`/`D-1` alongside the affected bare-transition test fixture migrations), removes the legacy `op: set` branch and enforces orchestrator-only rollup in `executed_transition_gate.py` (`34yef-mak44 R-09`), and migrates the affected writer and gate tests.
- Child `40nex-vig96` (Order 05, depends on `42buh-dik66`, parallel with `40tan-yut50`, `78han-nah62`, and `34piy-cog36`) adds the post-finalize `evidence-changed-after-finalize` check in `agent_workflows/meta_cli.py::check_meta` (`34yef-mak44 R-08`, `34yef-mak44 AC-03`).
- Child `87fux-now67` (Order 06, depends on `78han-nah62`, `34piy-cog36`, and `40nex-vig96`) adds clone-safe `--changed-path`, `--item-decision`, and `--verifier-verdict` query flags on `aw find`, refines `aw show --with-runs` tracked-execution rendering, updates all four documentation files (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`, per `34yef-mak44 R-11` and `34yef-mak44 AC-10`), adds `git clone --depth 1` end-to-end and `aw runs analyze` non-regression tests, and runs whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set execrecord children

- [ ] E-01 CONFIRM 42buh-dik66 REACHED executed
  - Depends on: none
  - Expected outcome: Child `42buh-dik66` registers `op: finalize` in `agent_workflows/artifact_meta.py`, enforces `34yef-mak44 R-01`, `34yef-mak44 R-02`, and `34yef-mak44 R-12` validation plus `34yef-mak44 R-10` historical replay compatibility (`34yef-mak44 G1`, `34yef-mak44 G3`, `34yef-mak44 G4`), adds `changed_paths` and `plan_items` SQLite tables with `idx_changed_paths_path`, `scope_exceptions` projection, and `LOADER_VERSION = "log_v11"` (`34yef-mak44 R-07`), updates all six registry and cache-table-count test modules, adds `tests/test_artifact_meta_finalize.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 40tan-yut50 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `40tan-yut50` switches `aw ipd finalize` to compute git `changed_paths` (with `-M` renames and fail-closed base checks) and append `op: finalize` for child and hand-finalized orchestrator plans (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-12`, `34yef-mak44 G1`), adds `--verifier-verdict`, `--decided-by`, and `--decision` flags (`34yef-mak44 R-11`), accepts `op: finalize` in `executed_transition_gate.py` (`34yef-mak44 R-09`, `34yef-mak44 G3`), updates `tests/test_writers_obligations.py`, adds `tests/test_ipd_finalize_record.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 78han-nah62 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `78han-nah62` maps attempt verifier verdicts in `agent_workflows/runner_shared.py`, forwards verification flags through `execute_item_core`'s fallback `driver_finalize` lambda and `oc.py`, `agy.py`, `codex.py`, and `kiro.py` (`34yef-mak44 R-02`, `34yef-mak44 G1`), adds `tests/test_runner_finalize_verdicts.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 40nex-vig96 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `40nex-vig96` adds `evidence-changed-after-finalize` post-finalize integrity verification in `agent_workflows/meta_cli.py::check_meta` (`34yef-mak44 R-08`, `34yef-mak44 G2`), adds behavioral tests in `tests/test_check_meta.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 87fux-now67 REACHED executed
  - Depends on: E-03, E-05
  - Expected outcome: Child `87fux-now67` adds `--changed-path`, `--item-decision`, and `--verifier-verdict` flags to `aw find`, updates `meta_cli.py`, updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md` (`34yef-mak44 R-11`, `34yef-mak44 G1`), adds `tests/test_exec_record_queries_and_e2e.py` (including real `git clone --depth 1` and `aw runs analyze` non-regression tests), passes whole-Set verification on combined `HEAD`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `42buh-dik66` | `20261229-execrecord-01-42buh-dik66-register-op-finalize-schema-validation-replay-and-sqlite-cac.ipd.md` | Register `op: finalize` in `artifact_meta.py` (leaving `turn` reserved), add `34yef-mak44 R-12` validation, `34yef-mak44 R-10` replay compatibility, `changed_paths`/`plan_items` SQLite tables, `scope_exceptions` projection, `LOADER_VERSION = "log_v11"`, and tests. | none |
| 02 | `40tan-yut50` | `20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` | Switch `aw ipd finalize` to emit `op: finalize` with git `changed_paths`, item digests, and verification CLI flags; accept `op: finalize` in `executed_transition_gate.py`; add finalize tests. | `executed:42buh-dik66` |
| 03 | `78han-nah62` | `20261229-execrecord-03-78han-nah62-pass-attempt-verifier-verdicts-from-runner-drivers-to-aw-ipd.ipd.md` | Map attempt verifier verdicts in `runner_shared.py` and forward them through the fallback `driver_finalize` lambda and `oc`, `agy`, `codex`, and `kiro` `driver_finalize` wrappers into `aw ipd finalize`. | `executed:40tan-yut50` |
| 05 | `40nex-vig96` | `20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` | Implement `evidence-changed-after-finalize` check in `agent_workflows/meta_cli.py::check_meta` (`34yef-mak44 R-08`, `34yef-mak44 AC-03`) and add behavioral tests in `tests/test_check_meta.py`. | `executed:42buh-dik66` |
| 06 | `87fux-now67` | `20261229-execrecord-06-87fux-now67-add-clone-safe-changed-paths-and-plan-items-cli-queries-upda.ipd.md` | Add clone-safe `aw find` `--changed-path`/`--item-decision`/`--verifier-verdict` queries, update docs (`34yef-mak44 AC-10`), add `git clone --depth 1` and `aw runs analyze` tests, and run whole-Set verification. | `executed:78han-nah62, executed:40nex-vig96, state:backlog:done:43qug-wox10` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 42buh-dik66 (artifact_meta schema, R-12 validation, changed_paths & plan_items cache)"] --> O2["Order 02: 40tan-yut50 (aw ipd finalize emits op: finalize + CLI verification flags)"]
    O1 --> O5["Order 05: 40nex-vig96 (aw check meta evidence-changed-after-finalize)"]
    O2 --> O3["Order 03: 78han-nah62 (runner_shared & 4 host wrappers verdict plumbing)"]
    O2 --> O4["Order 04: 34piy-cog36 (R-10 writer refusal, R-01 writer+replay bare-transition refusal, R-09 gate hardening)"]
    O3 --> O6["Order 06: 87fux-now67 (aw find clone-safe queries, docs, shallow-clone end-to-end, whole-Set verify)"]
    O4 --> O6
    O5 --> O6
    O6 --> Done{"All 6 children executed on disk?"}
    Done -->|"Yes"| Retire["Runner retires orchestrator 54muw-kan51 to executed"]
    Done -->|"No"| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `op: finalize` is registered in `artifact_meta.COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` (leaving `turn` in `RESERVED_OPS`), and `changed_paths` (indexed on `path`), `plan_items`, and `scope_exceptions` projections exist in `CACHE_TABLES_4_5A` with `LOADER_VERSION = "log_v11"` rebuilding older `log_v10` caches cleanly. `34yef-mak44 R-12` security, privacy, and no-prose checks enforce on both writer and replay, while `34yef-mak44 R-10` historical `checkpoint` and `45xew-rij49`-era `op: set` logs replay cleanly (`34yef-mak44 R-01`, `34yef-mak44 R-07`, `34yef-mak44 R-10`, `34yef-mak44 R-12`, `34yef-mak44 AC-08`, `34yef-mak44 AC-09`). Owner: `42buh-dik66`.
- `aw ipd finalize` appends one `op: finalize` event in the same `append` as `transition` to `executed` for every finalized plan (child and hand-finalized orchestrator alike). The event records git-computed `changed_paths` (with rename `from_path`, excluding the plan `.md` and metadata log, and refusing missing receipt or base commit), `scope_result`/`out_of_scope_paths`/`widened_paths`, body-ordered `items[]` with Line Feed (LF)-normalized `Observed evidence` SHA-256 digests and verification fields, and `turns[]`. `retire_orchestrator` keeps writing `transition -> executed` with `path` and no `op: finalize` (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 AC-01`, `34yef-mak44 AC-02`). Owner: `40tan-yut50`.
- Runner drivers (`runner_shared.py`, `execute_item_core`'s fallback `driver_finalize` lambda, `runners/oc.py`, `runners/agy.py`, `runners/codex.py`, and `runners/kiro.py`) map attempt verifier verdicts (`VERIFIED` and `VERIFIED_SPLIT` -> `agrees`, driver-refused `VERIFIED` via `VERIFICATION_REFUSED_KEY` -> `agrees`/`driver`/`refused`, `BLOCKED`/`CORRECTION_REQUIRED`/`NOT CONFORMING` -> `disagrees`, unrecognized or absent verdict when `verify_ran=True` -> `unrecognized`, and `verify_ran=False` -> `not-checked`/`driver`) into `aw ipd finalize` without rewriting `op: finalize` during lane integration (`34yef-mak44 R-02`, `34yef-mak44 AC-02`). Owner: `78han-nah62`.
- Writer `artifact_meta.append` refuses NEW `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths`, and both writer (`artifact_meta.append`) and `replay()` refuse NEW non-orchestrator bare `transition -> executed` appends (preserving `34yef-mak44 R-10` historical replay compatibility). `executed_transition_gate` accepts only `op: finalize` or orchestrator rollup retirement, and `meta_log_append_gate` refuses `op: finalize` on already-terminal logs without `--allow-terminal-reopen` while keeping `turn` in `_TERMINAL_FREE_OPS` (`34yef-mak44 R-01`, `34yef-mak44 R-09`, `34yef-mak44 R-10`, `34yef-mak44 AC-01`, `34yef-mak44 AC-08`). Owner: `34piy-cog36`.
- `aw check meta` detects post-finalize `Observed evidence` edits and `E-*`/`V-*` additions, deletions, or duplicates on finalized `executed` plans, reports `evidence-changed-after-finalize` without rewriting plan bodies or emitting `aw meta repair` next-actions when no repairable drift exists, and produces zero false positives on pre-`34yef-mak44`, rollup-retired, or legitimately reopened non-`executed` plans (`34yef-mak44 R-08`, `34yef-mak44 AC-03`). Owner: `40nex-vig96`.
- Clone-safe CLI queries (`aw find plans --changed-path` and `aw find plans --item-decision refused` / `--verifier-verdict`) work on a `git clone --depth 1` with zero local runs, and `aw show <id6> --with-runs` surfaces tracked `changed_paths` and `plan_items`. Reopen plus re-finalize retains multi-finalize `changed_paths`, `aw runs analyze` does not regress, CLI `--help` and all four documentation files (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`) are updated, and full whole-Set verification passes on combined `HEAD` (`34yef-mak44 R-11`, `34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-10`). Owner: `87fux-now67`.

## Cross-IPD validation

- Child `42buh-dik66` (Order 01) establishes the shared `artifact_meta` schema, `extract_plan_items_from_text`, `observed_evidence_digest`, `is_orchestrator_fields`, `changed_paths`/`plan_items` cache tables, and SQLite query helpers consumed by all downstream children (`40tan-yut50`, `34piy-cog36`, `40nex-vig96`, `87fux-now67`). Owner: `42buh-dik66`.
- Child `40nex-vig96` (Order 05) declares `scope_paths` (`meta_cli.py`, `tests/test_check_meta.py`) strictly disjoint from `40tan-yut50` (Order 02), `78han-nah62` (Order 03), and `34piy-cog36` (Order 04). Children `78han-nah62` (Order 03) and `34piy-cog36` (Order 04) also declare strictly disjoint `scope_paths` from each other, enabling safe parallel execution in isolated worktrees. Owners: `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`.
- Reviewed child `42buh-dik66` (Round 1 `PR-002`, `D-1`) deferred `34yef-mak44 R-01` strict `replay()` refusal of bare non-orchestrator `transition -> executed` appends to child `34piy-cog36` because 33 existing test modules (24 in the `core` tier) synthesize bare non-orchestrator `transition -> executed` logs. During `34piy-cog36`'s review, `34piy-cog36` must reconcile its `E-01` and `scope_paths` (or split out the bare-transition test-fixture migration) so writer, `replay()`, and `executed_transition_gate` all satisfy `34yef-mak44 R-01` and `34yef-mak44 AC-01` before Set `execrecord` executes. Owners: `42buh-dik66`, `34piy-cog36`.
- Child `87fux-now67` (Order 06) depends on `executed:78han-nah62`, `executed:34piy-cog36`, and `executed:40nex-vig96` and validates the combined Set on merged `HEAD`: shallow-clone `git clone --depth 1` query end-to-end tests, reopen plus re-finalize retention, `aw check meta` tamper detection, `aw runs analyze` non-regression, `--help` and documentation checks, full `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`. Owner: `87fux-now67`.

## Deferred / out of scope (with reason)

- Strict `34yef-mak44 R-01`/`R-09`/`R-10` enforcement and 29-test-file bare-transition migration (split out of superseded child `34piy-cog36` per maintainer `OQ-01` resolution on 2026-12-29): owned by replacement 7-child Set `execenforce`.
  - Carrier: 43qug-wox10
- Tracked `op: turn` events, `AW-ITEM` per-item cost attribution, exact decimal money amounts and offline currency conversion, `turns` and `turn_items` cache tables, and crash-import turn routing: split out of specification `34yef-mak44` on 2026-12-28 (`OQ-31`, non-goal `N2`) into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.
- Changing the verifier from attempt-level verdicts to per-V-item verdicts: explicitly non-goal `N5` of specification `34yef-mak44` and resolved for this Set by copying attempt-level verdicts onto each V-item (`78han-nah62`).
  - Carrier-Declined: explicitly non-goal N5 of approved specification 34yef-mak44; attempt-level copying satisfies R-02(c) and AC-02.
- Retroactively rewriting already-committed pre-`34yef-mak44` terminal metadata logs (369 post-cutover `op: set` plans and pre-cutover checkpoints): explicitly non-goal `N4` of specification `34yef-mak44` (`45xew-rij49` `OQ-30`).
  - Carrier-Declined: explicitly non-goal N4 of approved specification 34yef-mak44; historical logs remain grandfathered in replay per R-10.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `execrecord` children `42buh-dik66`, `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`, and `87fux-now67` and performs no direct code or documentation edits.
- Under-scope: none in Set ownership. Every goal (`34yef-mak44 G1` through `G4`), requirement (`34yef-mak44 R-01`, `R-02`, `R-07` through `R-12`), and acceptance criterion (`34yef-mak44 AC-01`, `AC-02`, `AC-03`, `AC-08`, `AC-09`, `AC-10`) of approved specification `34yef-mak44` is assigned to a concrete child plan in this Set. Child `34piy-cog36` (`to-review`) carries the `34yef-mak44 R-01` `replay()` bare-transition refusal deferred from `42buh-dik66` (`PR-002`/`D-1`) and must align its test-fixture scope (or split) during its review before approval.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `42buh-dik66`: `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_run_index_performance.py`, `tests/test_artifact_meta_replay.py`, `tests/test_artifact_meta_finalize.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `40tan-yut50`: `tests/test_ipd_finalize_record.py`, `tests/test_writers_obligations.py`, `tests/test_writers_scope_fields.py`, `tests/test_scope_exceeded.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_command_surface_declarations.py`, `tests/test_cutover_log_lifecycle_and_hooks.py`, `tests/test_executed_transition_gate_e2e.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py agent_workflows/cli.py agent_workflows/command_surface.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `78han-nah62`: `tests/test_runner_finalize_verdicts.py`, `tests/test_runner_finalize_message.py`, `tests/test_runner_fallback_bindings.py`, `tests/test_contention_wait.py`, `tests/test_ipd_finalize_record.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`, and `aw check --agent`.
- Child `34piy-cog36`: `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, `tests/test_meta_log_append_gate.py`, `tests/test_executed_transition_gate.py`, `tests/test_executed_transition_gate_e2e.py`, `tests/test_m0001_conversion.py`, `tests/test_review_rebind_repair.py` (plus any bare-transition test fixtures migrated during `34piy-cog36` review), bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `40nex-vig96`: `tests/test_check_meta.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/meta_cli.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `87fux-now67`: `tests/test_exec_record_queries_and_e2e.py`, `tests/test_cli_find.py`, `tests/test_find_filters.py`, `tests/test_run_index_cli_and_coverage.py`, `tests/test_run_index_analyze_migration.py`, plus whole-Set combined `HEAD` checks: bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` with maintainer questions `OQ-18`, `OQ-29`, and `OQ-31` resolved, and both delegated implementation choices in specification `34yef-mak44` Section 8 are resolved in this Set (attempt-level verifier copying in `40tan-yut50`/`78han-nah62` and clone-safe `aw find --changed-path` / `--item-decision` / `--verifier-verdict` query flags in `87fux-now67`).

## Coverage findings

- "Child `34piy-cog36` (Order 04, depends on `40tan-yut50`, parallel with `78han-nah62`) enables `34yef-mak44 R-10` writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths`, enables `34yef-mak44 R-01` writer and `replay()` refusal of non-orchestrator bare `transition -> executed` appends (deferred from `42buh-dik66` Round 1 `PR-002`/`D-1` alongside the affected bare-transition test fixture migrations), removes the legacy `op: set` branch and enforces orchestrator-only rollup in `executed_transition_gate.py` (`34yef-mak44 R-09`), and migrates the affected writer and gate tests."
- "Child `34piy-cog36`: `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, `tests/test_meta_log_append_gate.py`, `tests/test_executed_transition_gate.py`, `tests/test_executed_transition_gate_e2e.py`, `tests/test_m0001_conversion.py`, `tests/test_review_rebind_repair.py` (plus any bare-transition test fixtures migrated during `34piy-cog36` review), bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, `aw check --agent`, and `aw check meta --agent`."
- "During `34piy-cog36`'s review, `34piy-cog36` must reconcile its `E-01` and `scope_paths` (or split out the bare-transition test-fixture migration) so writer, `replay()`, and `executed_transition_gate` all satisfy `34yef-mak44 R-01` and `34yef-mak44 AC-01` before Set `execrecord` executes."
- "Writer `artifact_meta.append` refuses NEW `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths`, and both writer (`artifact_meta.append`) and `replay()` refuse NEW non-orchestrator bare `transition -> executed` appends (preserving `34yef-mak44 R-10` historical replay compatibility). `executed_transition_gate` accepts only `op: finalize` or orchestrator rollup retirement, and `meta_log_append_gate` refuses `op: finalize` on already-terminal logs without `--allow-terminal-reopen` while keeping `turn` in `_TERMINAL_FREE_OPS` (`34yef-mak44 R-01`, `34yef-mak44 R-09`, `34yef-mak44 R-10`, `34yef-mak44 AC-01`, `34yef-mak44 AC-08`). Owner: `34piy-cog36`."
- "Child `34piy-cog36` (`to-review`) carries the `34yef-mak44 R-01` `replay()` bare-transition refusal deferred from `42buh-dik66` (`PR-002`/`D-1`) and must align its test-fixture scope (or split) during its review before approval."

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 42buh-dik66 --history` output confirming `42buh-dik66` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-09`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 40tan-yut50 --history` output confirming `40tan-yut50` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-09`, `34yef-mak44 AC-10`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 78han-nah62 --history` output confirming `78han-nah62` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`34yef-mak44 AC-02`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 40nex-vig96 --history` output confirming `40nex-vig96` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`34yef-mak44 AC-03`).
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 87fux-now67 --history` output confirming `87fux-now67` transitioned to `executed`, plus pasted `aw ipd lint --phase post-transition --agent` output or `Result:` lines from the executed plan file under `.aw/records/plans/executed/` confirming every `V-*` item recorded `Result: pass` (`34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-10`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 54muw-kan51 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This orchestrator plan coordinates Set `execrecord` and performs no direct code edits; all implementation and verification work is assigned to children `42buh-dik66`, `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`, and `87fux-now67`.
2. Scope fence: this orchestrator plan declares `scope_paths` covering `.aw/records/plans/**/20261229-execrecord-*.ipd.md` solely for Set plan coordination. Do not expand scope casually; if coordination genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. Honesty rule: paste the ACTUAL runner output (`aw show <child-id6> --history` plus `aw ipd lint --phase post-transition --agent` or `Result:` lines from `.aw/records/plans/executed/`) for every `V-*` item if retiring manually; never claim a child executed without checking disk state.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 54muw-kan51 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization or rollup retirement is required once all six children reach `executed` on disk. In runner execution (`AW_EXECUTION_ROLE=worker` must not call `aw ipd finalize`), the runner coordinator retires this orchestrator via `ipd_lifecycle.retire_orchestrator` (`transition` to `executed` with `path` and no `op: finalize`); in a manual standalone session, run `aw ipd finalize 54muw-kan51 --actor <agent/model> --message "<summary>" --apply` (which emits `op: finalize` per specification `34yef-mak44` `OQ-29`; never hand-run `git mv` to `executed/`).

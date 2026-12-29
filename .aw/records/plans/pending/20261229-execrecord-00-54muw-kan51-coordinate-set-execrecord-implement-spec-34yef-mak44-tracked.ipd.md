---
id: 54muw-kan51
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/54muw-kan51.jsonl; use `aw show 54muw-kan51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set execrecord: implement spec 34yef-mak44 tracked finalize execution record

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in plan Set `execrecord` to graduate open backlog item `20pic-dex34` and implement approved specification `34yef-mak44` (`Blocks-Release: next`). Together, the six children deliver tracked `op: finalize` metadata log events, git-computed `changed_paths` and per-item `plan_items` SQLite cache tables (`LOADER_VERSION` bump to `"log_v11"`), attempt-level verifier verdict plumbing across all four runner hosts, writer refusal of new scope-field `op: set`/`unset` writes alongside `executed_transition_gate` hardening, post-finalize `evidence-changed-after-finalize` integrity checking in `aw check meta`, clone-safe CLI queries on `aw find`, and documentation plus whole-Set verification on combined `HEAD`:

- Child `42buh-dik66` (Order 01) registers `op: finalize` in `agent_workflows/artifact_meta.py` (leaving `turn` in `RESERVED_OPS`), adds shared item/evidence-digest helpers, enforces `R-01` and `R-12` validation in writer and replay while preserving `R-10` historical replay compatibility, adds `changed_paths` and `plan_items` tables (`idx_changed_paths_path`, `LOADER_VERSION = "log_v11"`), and exposes `query_changed_paths` / `query_plan_items`.
- Child `40tan-yut50` (Order 02, depends on `42buh-dik66`) switches `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py`) to compute git `changed_paths` with rename detection (failing closed on missing receipt or base commit) and emit `op: finalize` for every finalized plan (child and hand-finalized orchestrator alike), adds `--verifier-verdict`, `--decided-by`, and `--decision` CLI flags, and adds `op: finalize` acceptance to `executed_transition_gate.py`.
- Child `78han-nah62` (Order 03, depends on `40tan-yut50`) maps attempt-level verifier verdicts in `agent_workflows/runner_shared.py` and forwards them through all four host `driver_finalize` wrappers (`oc`, `agy`, `codex`, `kiro`) into `aw ipd finalize`.
- Child `34piy-cog36` (Order 04, depends on `40tan-yut50`, parallel with `78han-nah62`) enables `R-10` writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and non-orchestrator bare `transition -> executed` in `agent_workflows/artifact_meta.py`, removes the legacy `op: set` branch and enforces orchestrator-only rollup in `executed_transition_gate.py` (`R-09`), and migrates the affected writer and gate tests.
- Child `40nex-vig96` (Order 05, depends on `42buh-dik66`, parallel with `40tan-yut50`, `78han-nah62`, and `34piy-cog36`) adds the post-finalize `evidence-changed-after-finalize` check in `agent_workflows/meta_cli.py::check_meta` (`R-08`, `AC-03(b)`).
- Child `87fux-now67` (Order 06, depends on `78han-nah62`, `34piy-cog36`, and `40nex-vig96`) adds clone-safe `--changed-path`, `--item-decision`, and `--verifier-verdict` query flags on `aw find`, refines `aw show --with-runs` tracked-execution rendering, updates documentation (`R-11`, `AC-10`), adds `git clone --depth 1` E2E and `aw runs analyze` non-regression tests, and runs whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set execrecord children

- [ ] E-01 CONFIRM 42buh-dik66 REACHED executed
  - Depends on: none
  - Expected outcome: Child `42buh-dik66` registers `op: finalize` in `agent_workflows/artifact_meta.py`, enforces `R-01`/`R-12` validation and `R-10` historical replay compatibility, adds `changed_paths` and `plan_items` SQLite tables with `idx_changed_paths_path` and `LOADER_VERSION = "log_v11"`, updates registry/cache tests, adds `tests/test_artifact_meta_finalize.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 40tan-yut50 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `40tan-yut50` switches `aw ipd finalize` to compute git `changed_paths` (with `-M` renames and fail-closed base checks) and append `op: finalize` for child and hand-finalized orchestrator plans, adds `--verifier-verdict`/`--decided-by`/`--decision` flags, accepts `op: finalize` in `executed_transition_gate.py`, updates `tests/test_writers_obligations.py`, adds `tests/test_ipd_finalize_record.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 78han-nah62 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `78han-nah62` maps attempt verifier verdicts in `agent_workflows/runner_shared.py`, forwards verification flags through `oc.py`, `agy.py`, `codex.py`, and `kiro.py`, adds `tests/test_runner_finalize_verdicts.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 34piy-cog36 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `34piy-cog36` refuses new `op: set`/`unset` of `scope_result`/`out_of_scope_paths`/`widened_paths` and non-orchestrator bare `transition -> executed` in `agent_workflows/artifact_meta.py`, hardens `executed_transition_gate.py` to accept only `op: finalize` or orchestrator rollup retirement, updates the six writer/gate test modules, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 40nex-vig96 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `40nex-vig96` adds `evidence-changed-after-finalize` post-finalize integrity verification in `agent_workflows/meta_cli.py::check_meta`, adds behavioral tests in `tests/test_check_meta.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 87fux-now67 REACHED executed
  - Depends on: E-03, E-04, E-05
  - Expected outcome: Child `87fux-now67` adds `--changed-path`, `--item-decision`, and `--verifier-verdict` flags to `aw find`, updates `meta_cli.py`, updates all four documentation files, adds `tests/test_exec_record_queries_and_e2e.py` (including real `git clone --depth 1` and `aw runs analyze` non-regression tests), passes whole-Set verification on combined `HEAD`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `42buh-dik66` | `20261229-execrecord-01-42buh-dik66-register-op-finalize-schema-validation-replay-and-sqlite-cac.ipd.md` | Register `op: finalize` in `artifact_meta.py` (leaving `turn` reserved), add `R-12` validation, `R-10` replay compat, `changed_paths`/`plan_items` SQLite tables, `LOADER_VERSION = "log_v11"`, and tests. | none |
| 02 | `40tan-yut50` | `20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` | Switch `aw ipd finalize` to emit `op: finalize` with git `changed_paths`, item digests, and verification CLI flags; accept `op: finalize` in `executed_transition_gate.py`; add finalize tests. | `executed:42buh-dik66` |
| 03 | `78han-nah62` | `20261229-execrecord-03-78han-nah62-pass-attempt-verifier-verdicts-from-runner-drivers-to-aw-ipd.ipd.md` | Map attempt verifier verdicts in `runner_shared.py` and forward them through `oc`, `agy`, `codex`, and `kiro` `driver_finalize` wrappers into `aw ipd finalize`. | `executed:40tan-yut50` |
| 04 | `34piy-cog36` | `20261229-execrecord-04-34piy-cog36-refuse-new-scope-field-op-set-writes-and-harden-executed-tra.ipd.md` | Enforce `R-10` writer refusal of new scope `op: set`/`unset`, enforce `R-01`/`R-09` non-orchestrator refusal in writer and `executed_transition_gate.py`, and migrate writer/gate tests. | `executed:40tan-yut50` |
| 05 | `40nex-vig96` | `20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` | Implement `evidence-changed-after-finalize` check in `agent_workflows/meta_cli.py::check_meta` (`R-08`, `AC-03(b)`) and add behavioral tests in `tests/test_check_meta.py`. | `executed:42buh-dik66` |
| 06 | `87fux-now67` | `20261229-execrecord-06-87fux-now67-add-clone-safe-changed-paths-and-plan-items-cli-queries-upda.ipd.md` | Add clone-safe `aw find` `--changed-path`/`--item-decision`/`--verifier-verdict` queries, update docs (`AC-10`), add `git clone --depth 1` and `aw runs analyze` tests, and run whole-Set verification. | `executed:78han-nah62, executed:34piy-cog36, executed:40nex-vig96` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 42buh-dik66 (artifact_meta schema, R-12 validation, changed_paths & plan_items cache)"] --> O2["Order 02: 40tan-yut50 (aw ipd finalize emits op: finalize + CLI verification flags)"]
    O1 --> O5["Order 05: 40nex-vig96 (aw check meta evidence-changed-after-finalize)"]
    O2 --> O3["Order 03: 78han-nah62 (runner_shared & 4 host wrappers verdict plumbing)"]
    O2 --> O4["Order 04: 34piy-cog36 (R-10 writer refusal + R-09 executed_transition_gate hardening)"]
    O3 --> O6["Order 06: 87fux-now67 (aw find clone-safe queries, docs, shallow-clone E2E, whole-Set verify)"]
    O4 --> O6
    O5 --> O6
    O6 --> Done{"All 6 children executed on disk?"}
    Done -->|"Yes"| Retire["Runner retires orchestrator 54muw-kan51 to executed"]
    Done -->|"No"| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `op: finalize` is registered in `artifact_meta.COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` (leaving `turn` in `RESERVED_OPS`), `changed_paths` (indexed on `path`) and `plan_items` tables exist in `CACHE_TABLES_4_5A` with `LOADER_VERSION = "log_v11"` rebuilding older `log_v10` caches cleanly, `R-12` security/privacy/no-prose checks enforce on both writer and replay, and `R-10` historical `checkpoint` and `45xew-rij49`-era `op: set` logs replay cleanly (`R-01`, `R-07`, `R-10`, `R-12`, `AC-08`, `AC-09`). Owner: `42buh-dik66`.
- `aw ipd finalize` appends one `op: finalize` event in the same `append` as `transition` to `executed` for every finalized plan (child and hand-finalized orchestrator alike) with git-computed `changed_paths` (rename `from_path`, excluding plan `.md` and meta log, refusing missing receipt or base commit), `scope_result`/`out_of_scope_paths`/`widened_paths`, body-ordered `items[]` with LF-normalized `Observed evidence` SHA-256 digests and verification fields, and `turns[]`, while `retire_orchestrator` keeps writing `transition -> executed` with `path` and no `op: finalize` (`R-01`, `R-02`, `AC-01`, `AC-02`). Owner: `40tan-yut50`.
- Runner drivers (`runner_shared.py`, `runners/oc.py`, `runners/agy.py`, `runners/codex.py`, `runners/kiro.py`) map attempt verifier verdicts (`VERIFIED -> agrees`, `BLOCKED`/`CORRECTION_REQUIRED -> disagrees`, unrecognized -> `unrecognized`, no verifier turn -> `not-checked` / `driver`) into `aw ipd finalize` without rewriting `op: finalize` during integration (`R-02`, `AC-02`). Owner: `78han-nah62`.
- Writer `artifact_meta.append` refuses NEW `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and NEW non-orchestrator bare `transition -> executed`, `executed_transition_gate` accepts only `op: finalize` or orchestrator rollup retirement, and `meta_log_append_gate` refuses `op: finalize` on already-terminal logs without `--allow-terminal-reopen` while keeping `turn` in `_TERMINAL_FREE_OPS` (`R-01`, `R-09`, `R-10`, `AC-01`, `AC-08`). Owner: `34piy-cog36`.
- `aw check meta` detects post-finalize `Observed evidence` edits and `E-*`/`V-*` additions or deletions on finalized plans, reports `evidence-changed-after-finalize` without rewriting plan bodies, and produces zero false positives on pre-`34yef-mak44` or rollup-retired plans (`R-08`, `AC-03(b)`). Owner: `40nex-vig96`.
- Clone-safe CLI queries (`aw find plans --changed-path` and `aw find plans --item-decision refused` / `--verifier-verdict`) work on a `git clone --depth 1` with zero local runs, `aw show <id6> --with-runs` surfaces tracked `changed_paths` and `plan_items`, reopen + re-finalize retains multi-finalize `changed_paths`, `aw runs analyze` does not regress, CLI `--help` and all four documentation files are updated, and full whole-Set verification passes on combined `HEAD` (`R-11`, `AC-03`, `AC-08`, `AC-10`). Owner: `87fux-now67`.

## Cross-IPD validation

- Child `42buh-dik66` (Order 01) establishes the shared `artifact_meta` schema, `extract_plan_items_from_text`, `observed_evidence_digest`, `is_orchestrator_fields`, `changed_paths`/`plan_items` cache tables, and SQLite query helpers consumed by all downstream children (`40tan-yut50`, `34piy-cog36`, `40nex-vig96`, `87fux-now67`). Owner: `42buh-dik66`.
- Child `40nex-vig96` (Order 05) declares `scope_paths` (`meta_cli.py`, `tests/test_check_meta.py`) strictly disjoint from `40tan-yut50` (Order 02), `78han-nah62` (Order 03), and `34piy-cog36` (Order 04), and children `78han-nah62` (Order 03) and `34piy-cog36` (Order 04) declare strictly disjoint `scope_paths` from each other, enabling safe parallel execution in isolated worktrees. Owners: `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`.
- Child `87fux-now67` (Order 06) depends on `executed:78han-nah62`, `executed:34piy-cog36`, and `executed:40nex-vig96` and validates the combined Set on merged `HEAD`: shallow-clone `git clone --depth 1` query E2E, reopen + re-finalize retention, `aw check meta` tamper detection, `aw runs analyze` non-regression, `--help` and doc checks, full `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`. Owner: `87fux-now67`.

## Deferred / out of scope (with reason)

- Tracked `op: turn` events, `AW-ITEM` per-item cost attribution, exact decimal money amounts and offline currency conversion, `turns` and `turn_items` cache tables, and crash-import turn routing: split out of specification `34yef-mak44` on 2026-12-28 (`OQ-31`, non-goal `N2`) into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.
- Changing the verifier from attempt-level verdicts to per-V-item verdicts: explicitly non-goal `N5` of specification `34yef-mak44` and resolved for this Set by copying attempt-level verdicts onto each V-item (`78han-nah62`).
  - Carrier-Declined: explicitly non-goal N5 of approved specification 34yef-mak44; attempt-level copying satisfies R-02(c) and AC-02.
- Retroactively rewriting already-committed pre-`34yef-mak44` terminal metadata logs (369 post-cutover `op: set` plans and pre-cutover checkpoints): explicitly non-goal `N4` of specification `34yef-mak44` (`45xew-rij49` `OQ-30`).
  - Carrier-Declined: explicitly non-goal N4 of approved specification 34yef-mak44; historical logs remain grandfathered in replay per R-10.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `execrecord` children `42buh-dik66`, `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`, and `87fux-now67` and performs no direct code or documentation edits.
- Under-scope: none. Every requirement (`R-01`, `R-02`, `R-07` through `R-12`) and acceptance criterion (`AC-01`, `AC-02`, `AC-03`, `AC-08`, `AC-09`, `AC-10`) of approved specification `34yef-mak44` is assigned to a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `42buh-dik66`: `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_replay.py`, `tests/test_artifact_meta_finalize.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `40tan-yut50`: `tests/test_ipd_finalize_record.py`, `tests/test_writers_obligations.py`, `tests/test_scope_exceeded.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_cutover_log_lifecycle_and_hooks.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `78han-nah62`: `tests/test_runner_finalize_verdicts.py`, `tests/test_runner_finalize_message.py`, `tests/test_ipd_finalize_record.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`, and `aw check --agent`.
- Child `34piy-cog36`: `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, `tests/test_meta_log_append_gate.py`, `tests/test_executed_transition_gate.py`, `tests/test_executed_transition_gate_e2e.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `40nex-vig96`: `tests/test_check_meta.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/meta_cli.py`, `aw check --agent`, and `aw check meta --agent`.
- Child `87fux-now67`: `tests/test_exec_record_queries_and_e2e.py`, `tests/test_cli_find.py`, `tests/test_find_filters.py`, `tests/test_run_index_cli_and_coverage.py`, `tests/test_run_index_analyze_migration.py`, plus whole-Set combined `HEAD` checks: bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` with `OQ-18`, `OQ-29`, and `OQ-31` resolved by the maintainer, and both Section 8 delegated implementation choices are resolved in this Set (attempt-level verifier copying in `40tan-yut50`/`78han-nah62` and clone-safe `aw find --changed-path` / `--item-decision` / `--verifier-verdict` query flags in `87fux-now67`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 42buh-dik66 --history` output confirming `42buh-dik66` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 40tan-yut50 --history` output confirming `40tan-yut50` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 78han-nah62 --history` output confirming `78han-nah62` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 34piy-cog36 --history` output confirming `34piy-cog36` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 40nex-vig96 --history` output confirming `40nex-vig96` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 87fux-now67 --history` output confirming `87fux-now67` transitioned to `executed` and every `V-*` item in the executed plan recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none. This orchestrator plan coordinates Set `execrecord` and performs no direct code edits; all implementation and verification work is assigned to children `42buh-dik66`, `40tan-yut50`, `78han-nah62`, `34piy-cog36`, `40nex-vig96`, and `87fux-now67`.
2. Scope fence: this orchestrator plan declares `scope_paths` covering `.aw/records/plans/**/20261229-execrecord-*.ipd.md` solely for Set plan coordination. Do not expand scope casually; if coordination genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`). Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. Honesty rule: paste the ACTUAL runner output (`aw show <child-id6> --history` and child verification confirmation) for every `V-*` item if retiring manually; never claim a child executed without checking disk state.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 54muw-kan51 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: in runner execution, once all six children reach `executed` on disk, the runner coordinator retires this orchestrator via `ipd_lifecycle.retire_orchestrator`; for a manual terminal transition, run `aw ipd finalize 54muw-kan51 --actor <agent/model> --message "<summary>" --apply`.

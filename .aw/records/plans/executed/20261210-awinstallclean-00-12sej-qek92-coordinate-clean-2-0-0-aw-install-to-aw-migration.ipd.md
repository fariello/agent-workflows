---
id: 12sej-qek92
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12sej-qek92.jsonl; use `aw show 12sej-qek92`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate clean 2.0.0 aw install --to-aw migration

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `28tug-tir65` (`Make aw install --to-aw leave a clean, valid 2.0.0 repository`) across two sequential child Implementation Plan Documents (IPDs) scoped to the remaining gaps on current `main`. First, child `74vot-mar10` fixes `.aw/.gitignore` commit staging, layout-migration commit path merging, `.aw/config/config.json` reconciliation, completed transaction closure in `aw migrate-layout status`, and migrated framework README refresh. Second, child `38keg-rij36` implements the pre-cutover terminal-plan attention rule, aligns `aw migrate metadata` with `agent_workflows/migrations/chain.py::pending_migrations`, adds actionable collision guidance to `tools/migrations/m0001_renames.py`, adds the post-migration attention health gate, and lands the end-to-end regression test.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awinstallclean children

- [ ] E-01 CONFIRM 74vot-mar10 REACHED executed
  - Depends on: none
  - Expected outcome: Child `74vot-mar10` stages `.aw/.gitignore` during layout migration and install (and unstages it cleanly on rollback), merges `tools/migrations/layout_migration.py::MigrationManager.commit_paths` with rename-endpoint preservation into `agent_workflows/engine.py::prompt_and_run_commit`, removes untracked migration-synthesized `.aw/config/config.json` once `.aw/config/project.json` is written, closes completed transactions (`active=False`) in `tools/migrations/layout_migration.py::MigrationManager.status_migration`, refreshes migrated framework-shipped READMEs (including `agents-legacy-README.md`), and validates Acceptance Criteria 1 through 4.
  - Execution state: pending
- [ ] E-02 CONFIRM 38keg-rij36 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `38keg-rij36` applies the documented pre-cutover terminal-disposition rule in `agent_workflows/attention.py` across both legacy Markdown and metadata-v2 scans, aligns `aw migrate metadata` with `agent_workflows/migrations/chain.py::pending_migrations`, adds copy-pasteable repo-relative collision-resolution commands to `tools/migrations/m0001_renames.py`, adds the post-migration attention health gate to `aw install --to-aw`, adds the Acceptance Criterion 8 end-to-end regression test, and performs whole-Set validation.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `74vot-mar10` | `20261210-awinstallclean-01-74vot-mar10-fix-aw-install-to-aw-commit-staging-config-reconciliation-tr.ipd.md` | Fixes `--to-aw` `.aw/.gitignore` staging and commit path merging, reconciles `.aw/config/config.json`, closes completed transactions in `status_migration`, and refreshes migrated framework READMEs. | none |
| 02 | `38keg-rij36` | `20261210-awinstallclean-02-38keg-rij36-add-pre-cutover-terminal-plan-attention-rules-actionable-m00.ipd.md` | Implements pre-cutover terminal-plan attention rules, aligns `aw migrate metadata` and adds actionable `(Set, Order)` collision guidance, adds the post-migration attention health gate, adds the end-to-end regression test, and runs whole-Set validation. | 01 |

```mermaid
flowchart LR
    B["Backlog 28tug-tir65"] --> C1["01 74vot-mar10 (commit staging, config reconciliation, transaction closure, README refresh)"]
    C1 --> C2["02 38keg-rij36 (attention pre-cutover rules, m0001 guidance, health gate, end-to-end test)"]
```

## Completion criteria (the whole Set is done only when)

- Accepting the commit prompt at the end of `aw install --to-aw` on a legacy `.agents/` repository stages `.aw/.gitignore`, reconciles `.aw/config/config.json` with `.aw/config/project.json`, commits all migration and sync paths with exit code 0, and leaves zero untracked framework or migration files behind (Acceptance Criterion 1). Owner: `74vot-mar10`.
- `aw install --to-aw` leaves no uninventoried `.aw/records/docs/` residue and refreshes migrated framework-owned READMEs (including `agents-legacy-README.md`) so `agent_workflows/doctor.py::probe_installed_doc_references` emits zero warnings for framework-managed READMEs while preserving user-customized READMEs (Acceptance Criteria 2 and 3). Owner: `74vot-mar10`.
- After `aw install --to-aw` completes, `aw migrate-layout status` reports `Active Transaction: False` with `Status: completed` and `Authority: switched`, rollback remains intact, and `aw migrate --dry-run` reports no pending layout migration even when `.agents/skills/` or `--leftovers defer` residue is present (Acceptance Criterion 4). Owner: `74vot-mar10`.
- Pre-cutover terminal plans in `executed/` (missing `- Status:`, YAML `Status: executed`, or `- Status: implemented (...)`) and `superseded/` (stale `- Status: draft`) pass `aw attention --check` with `valid: true` and classify under `done` rather than `ready` across both legacy Markdown and post-`m0001` metadata-v2 scans (Acceptance Criterion 5). Owner: `38keg-rij36`.
- `aw install --to-aw` and `aw migrate metadata` agree on pending metadata migrations, and every `tools/migrations/m0001_renames.py` duplicate `(Set, Order)` refusal prints exact repo-relative file-edit, `aw commit --no-plan`, and `aw migrate metadata` commands (Acceptance Criterion 6). Owner: `38keg-rij36`.
- `aw install --to-aw` runs a post-migration attention health gate confirming a clean board or listing exact remediation commands per remaining violation (or `aw migrate metadata` when schema-1 records remain pending), and the end-to-end regression test plus whole-Set validation pass (Acceptance Criteria 7 and 8). Owner: `38keg-rij36`.

## Cross-IPD validation

- Child `74vot-mar10` proves clean `--to-aw` commit staging, `.aw/config/config.json` reconciliation, transaction closure, idempotent `aw migrate --dry-run`, and zero framework README dangling references before child `38keg-rij36` builds the post-migration health gate and end-to-end regression test on top of it. Owner: `74vot-mar10`.
- Child `38keg-rij36` builds on `74vot-mar10` and proves across the combined Set that a realistic legacy `.agents/` fixture completes `aw install --to-aw --yes`, leaves clean `git status`, closed layout status, idempotent `aw migrate --dry-run`, actionable `m0001` collision refusals, and valid `aw attention --check` (exit 0, `valid: true`, superseded plans in `done`), and runs whole-Set `mypy`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`. Owner: `38keg-rij36`.

## Deferred / out of scope (with reason)

- Re-implementing `.agents/docs/README.md` `regenerate` classification (`agent_workflows/layout_inventory.py::classify_item`, commit `c5400fb52`), `_compute_layout_stage_needed` `.agents/skills/` exclusion (`tools/migrations/m0001_discover.py::_compute_layout_stage_needed`, commit `0ab6dbc3b`), or the prior retired README hash census (`agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`, commit `817057d4c`): already shipped on `main`; children `74vot-mar10` and `38keg-rij36` preserve and regression-test those behaviors.
  - Carrier-Declined: already shipped on `main`; preserved and tested by children `74vot-mar10` and `38keg-rij36`.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, docs, specs, or tests.
- Under-scope: none. Every acceptance criterion (1 through 8) of backlog item `28tug-tir65` is assigned to a child row in `## Child IPDs, sequence, and dependencies` (`74vot-mar10` or `38keg-rij36`).

## Required tests / validation

This orchestrator runs no tests directly. Child `74vot-mar10` validates Acceptance Criteria 1 through 4 (`tests/test_install_commit.py`, `tests/test_layout_migration.py`, `tests/test_migrate_layout_cli.py`, `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_install_more.py`, plus `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`), and child `38keg-rij36` performs Acceptance Criteria 5 through 8 validation (`tests/test_attention.py`, `tests/test_drift_detail_escaping.py`, `tests/test_m0001_renames.py`, `tests/test_migrate_cli.py`, `tests/test_cli.py`, `tests/test_install_more.py`, `tests/test_install_to_aw_clean_repo.py`) plus whole-Set validation (`mypy` across all Set-modified modules, targeted suites from both children, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`).

## Open questions

None open.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 74vot-mar10` (or `aw ipd board --set awinstallclean`) confirming child `74vot-mar10` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 38keg-rij36` (or `aw ipd board --set awinstallclean`) confirming child `38keg-rij36` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage 12sej-qek92` records that every parent obligation is child-covered. Open questions: none open. Scope fence (declared in `.aw/records/meta/12sej-qek92.jsonl`): `.aw/records/plans/pending/20261210-awinstallclean-00-12sej-qek92-coordinate-clean-2-0-0-aw-install-to-aw-migration.ipd.md`; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for any verification claimed in `V-01`..`V-02`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 12sej-qek92 -- <paths>`; never push. Under a managed runner, the runner retires this orchestrator automatically once both children in `## Child IPDs, sequence, and dependencies` (`74vot-mar10` and `38keg-rij36`) are `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 12sej-qek92 --actor <agent/model> --message <summary> --apply` after both children are `executed` and every validation item passes (never use a raw `git mv` to `executed/`).

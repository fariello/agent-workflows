---
id: 52juy-foz63
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52juy-foz63.jsonl; use `aw show 52juy-foz63`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set install-id10 to default fresh aw install repos to id10 while preserving existing id6 repos

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate two child Implementation Plan Documents (IPDs) in Set `install-id10` to deliver backlog item `81cav-zok56` so newly installed repositories default to ten-character human-scannable artifact identifiers (`id10`, shape `MNCuVCu-CuVCuMN`) across every supported install preset while existing repositories preserve their current six-character (`id6`) or configured issuance mode without silent upgrades.

Child `93puz-kup32` (Order 01) declares `artifact_ids` on `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy`, and updates `agent_workflows/install_wizard.py::persist_project_policy` and `agent_workflows/engine.py` (`_install_into_repo_impl` and `plan_project_json_update`) to stamp `id10` only on fresh installs without legacy records while preserving existing repositories. It also forwards `metadata_schema` and `artifact_ids` in `agent_workflows/placement_switch.py::_run_transaction` (used by `execute_placement_switch` and `resume_placement_switch`) and adds behavioral tests for all presets, `agent_workflows/engine.py::run` (`--diff`) byte parity, first-artifact minting, existing-repo preservation, placement switches, and `aw migrate artifact-ids --pause`.

Child `18roc-cif11` (Order 02, depending on `executed:93puz-kup32`) adds a non-failing `aw doctor` advisory for existing metadata-v2 repositories omitting `artifact_ids.issuance_mode` (plus malformed fallback reporting), documents the check in `.aw/system/workflows/setup-repo/setup-repo.md`, updates generated guide text in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md`, reconciles implemented specification `76yeh-wib20`, and runs whole-Set verification on combined HEAD.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set install-id10 children

- [ ] E-01 CONFIRM 93puz-kup32 REACHED executed
  - Depends on: none
  - Expected outcome: Child `93puz-kup32` declares `artifact_ids` on `agent_workflows/project_schema.py::ProjectPolicySchema`, stamps `id10` only on fresh installs across all presets in `agent_workflows/install_wizard.py::persist_project_policy` and `agent_workflows/engine.py` with `agent_workflows/engine.py::plan_project_json_update` (`agent_workflows/engine.py::run` `--diff`) byte parity, preserves existing `id6`, empty, absent, and legacy repositories, and forwards `metadata_schema` and `artifact_ids` in `agent_workflows/placement_switch.py::_run_transaction`. All targeted and bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` checks pass, and `93puz-kup32` reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 18roc-cif11 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `18roc-cif11` adds the non-failing `aw doctor` advisory for existing metadata-v2 repositories omitting `artifact_ids.issuance_mode` (distinguishing explicitly paused `"id6"`, explicit `"id10"`, malformed `artifact_ids`, and pre-v2 repos across human, compact `--agent`, `--agent --verbose`, and `--json`), documents the check in `.aw/system/workflows/setup-repo/setup-repo.md`, updates generated guide text in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md`, and reconciles implemented spec `76yeh-wib20` (`Non-goals`, `R1` summary table, `R6` flowchart, `R6.2`, `D-6`, `Open questions`, and `AC-6`). Combined-HEAD verification passes `tests/test_doctor_artifact_ids.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`, and `18roc-cif11` reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `93puz-kup32` | `20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md` | Declare `artifact_ids` on `ProjectPolicySchema`, stamp `id10` only on fresh installs across all presets with `agent_workflows/engine.py::plan_project_json_update` (`--diff`) parity, preserve existing `id6`/absent/legacy repos, forward `metadata_schema` and `artifact_ids` in `agent_workflows/placement_switch.py::_run_transaction`, and test first-artifact minting and `--pause`. | none |
| 02 | `18roc-cif11` | `20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md` | Surface non-failing `aw doctor` advisory for v2 repos omitting `artifact_ids.issuance_mode`, document the check in `setup-repo.md`, update generated `.aw/QUICKSTART.md` guide text, reconcile spec `76yeh-wib20`, and verify combined HEAD. | `executed:93puz-kup32` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 93puz-kup32 (Schema, fresh-install default, preservation, placement switch, pause tests)"] --> O2["Order 02: 18roc-cif11 (Doctor advisory, setup-repo doc, QUICKSTART guide, spec 76yeh-wib20, combined-HEAD gates)"]
    O2 --> Done{"Both children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 52juy-foz63 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy` declare `artifact_ids` as a first-class field. `agent_workflows/install_wizard.py::persist_project_policy` and `agent_workflows/engine.py` (`_install_into_repo_impl` and `plan_project_json_update`) stamp `"artifact_ids": {"issuance_mode": "id10"}` only on fresh installs without existing `project.json` or legacy records across every supported preset, with byte-for-byte parity against `agent_workflows/engine.py::run` (`--diff`). Existing repositories (absent `artifact_ids` with or without `metadata_schema`, empty `{}`, explicit `"id6"`, `replace_config=True`, or legacy records) preserve their issuance mode while `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` remains `"id6"`. Immediately after fresh `aw install`, the first `aw specs new`, `aw research new`, `aw backlog new`, and `aw ipd scaffold` calls mint canonical `id10`; `aw migrate artifact-ids --pause` reverts future mints to `id6` while keeping existing `id10` records readable and passing `aw check`; and `agent_workflows/placement_switch.py::_run_transaction` (invoked by `execute_placement_switch` and `resume_placement_switch`) preserves both `artifact_ids` and `metadata_schema`. Owner: `93puz-kup32`.
- `aw doctor` surfaces a non-failing advisory (exit code `0`, `status: "clean"`, compact `--agent` `outcome: "clean"` / `findings: 0`, `agent_workflows/doctor.py::run_doctor` drift unchanged, full `env` `Evidence` fields on `--agent --verbose` and `--json`) when an existing metadata-v2 repository omits `artifact_ids.issuance_mode` or has malformed `artifact_ids`, while suppressing the advisory for explicitly paused `"id6"`, explicit `"id10"`, and pre-v2 repositories. `.aw/system/workflows/setup-repo/setup-repo.md` documents the advisory check under `### 1b. Plan / IPD lifecycle`, `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md` reflect fresh-install `id10` defaulting, implemented spec `76yeh-wib20` (`Non-goals`, `R1` summary table, `R6` flowchart, `R6.2`, `D-6`, `Open questions`, and `AC-6`) is reconciled, and combined HEAD passes bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations` with zero failures. Owner: `18roc-cif11`.

## Cross-IPD validation

- Because both children touch `agent_workflows/engine.py` (`93puz-kup32` updates `_install_into_repo_impl` and `plan_project_json_update`; `18roc-cif11` updates `_QUICKSTART_TEMPLATE`), `18roc-cif11` declares `Item-Dependencies: executed:93puz-kup32` so edits serialize cleanly without merge conflict. Child `93puz-kup32` validates schema, install presets, `agent_workflows/engine.py::plan_project_json_update` (`--diff`) parity, existing-repo preservation, placement switch, and `--pause` before `18roc-cif11` runs. Owner: `93puz-kup32`.
- After `93puz-kup32` merges, child `18roc-cif11` validates `aw doctor` advisory behavior, generated `.aw/QUICKSTART.md` parity, spec `76yeh-wib20` reconciliation, carrier discharge (`- Carrier: 93puz-kup32` to `- Carrier-Evidence:`), and full combined-HEAD gates (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`). Owner: `18roc-cif11`.

## Deferred / out of scope (with reason)

- Changing `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` from `"id6"` to `"id10"`: backlog item `81cav-zok56` Requirement 3 requires keeping `"id6"` as the safe fallback default for absent or malformed `artifact_ids.issuance_mode`.
  - Carrier-Declined: backlog 81cav-zok56 Requirement 3 explicitly mandates preserving ARTIFACT_ID_ISSUANCE_MODE_DEFAULT as "id6".
- Modifying `agent_workflows/checkup.py` or creating `agent_workflows/setup_wizard.py`: `setup_wizard.py` does not exist in this repository, and backlog item `81cav-zok56` Requirement 5 scopes advisory reporting to `aw doctor` and `.aw/system/workflows/setup-repo/setup-repo.md`.
  - Carrier-Declined: backlog 81cav-zok56 Requirement 5 specifies aw doctor and setup-repo.md; checkup.py reports CI and slow-check health and setup_wizard.py does not exist.

## Scope check

- Over-scope: none. This orchestrator owns no source, documentation, spec, or test edits; its sole declared path is its own plan file, and all implementation and validation work is performed by children `93puz-kup32` and `18roc-cif11`.
- Under-scope: none. Every requirement (1 through 6) and every acceptance criterion (1 through 7) of backlog item `81cav-zok56` is owned by a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `93puz-kup32`: `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_reinstall_preserves_config.py tests/test_installer_scaffold_preview_parity.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check --agent`.
- Child `18roc-cif11`: `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_install_id10_default.py`, plus combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`.

## Open questions

No open questions. Backlog item `81cav-zok56` defines all schema, installer, preservation, pause, advisory, guide, and specification reconciliation requirements without unresolved decisions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 93puz-kup32 --history` output confirming `93puz-kup32` transitioned to `executed`, plus confirmation from `aw show 93puz-kup32` (or the runner's automated retirement check) that all five validation items of `93puz-kup32` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 18roc-cif11 --history` output confirming `18roc-cif11` transitioned to `executed`, plus confirmation from `aw show 18roc-cif11` (or the runner's automated retirement check) that all five validation items of `18roc-cif11` recorded `Result: pass`, including combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 52juy-foz63 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source, documentation, spec, or test files; its sole declared path is `.aw/records/plans/pending/20261223-install-id10-00-52juy-foz63-coordinate-set-install-id10-to-default-fresh-aw-install-repo.ipd.md`, and all implementation work is performed by children `93puz-kup32` and `18roc-cif11`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 52juy-foz63 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once both children (`93puz-kup32` and `18roc-cif11`) reach a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `52juy-foz63` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 52juy-foz63 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 81cav-zok56
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/81cav-zok56.jsonl; use `aw show 81cav-zok56`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

# Default fresh `aw install` repositories to `id10` artifact ID issuance while preserving existing `id6` repos

## Problem

A fresh `aw install` (observed on `public-target-private-companion` and common to all presets) writes `.aw/config/project.json` with current `cutovers` and `"metadata_schema": 2`, but omits `"artifact_ids": {"issuance_mode": "id10"}`.

Because `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` is `"id6"` and `agent_workflows/config.py::get_artifact_id_issuance_mode` returns `"id6"` when `artifact_ids.issuance_mode` is absent, every newly installed repository mints legacy six-character `id6` identifiers on its first `aw specs new`, `aw research new`, `aw backlog new`, `aw prompts new`, or `aw ipd` call unless the operator runs `aw migrate artifact-ids` and `aw migrate artifact-ids --apply --preview-token <token>` immediately after installation.

## Code paths identified

1. `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy` do not declare `artifact_ids` as a first-class schema field; it currently survives round-trips only via `unknown_fields`.
2. `agent_workflows/install_wizard.py::persist_project_policy` creates `.aw/config/project.json` during `aw install` (called from `agent_workflows/cli.py` before `engine.install_into_repo`) without stamping `artifact_ids: {"issuance_mode": "id10"}` on fresh creation.
3. `agent_workflows/engine.py::install_into_repo` (stamping `CURRENT_METADATA_SCHEMA` when `metadata_schema` is absent and `repo_has_legacy_records` is false) and `agent_workflows/engine.py::plan_project_json_update` (used by `aw install --diff`) do not stamp `artifact_ids: {"issuance_mode": "id10"}` for fresh non-wizard installs.
4. `agent_workflows/placement_switch.py` rebuilds `ProjectPolicySchema` on placement switches without explicitly forwarding `artifact_ids` or `metadata_schema`; adding `artifact_ids` to `ProjectPolicySchema` requires forwarding both fields in `agent_workflows/placement_switch.py` so switching presets never strips them.
5. `agent_workflows/doctor.py`, `agent_workflows/checkup.py`, `agent_workflows/setup_wizard.py`, and `.aw/system/workflows/setup-repo/setup-repo.md` do not check or report legacy `id6` issuance mode on existing repositories.

## Install and upgrade flow

```mermaid
flowchart TD
    A["Run aw install"] --> B{"project.json exists or legacy records exist?"}
    B -->|No (fresh install)| C["Stamp artifact_ids.issuance_mode = id10 in project.json"]
    B -->|Yes (existing repo)| D["Preserve existing artifact_ids setting unchanged"]
    C --> E["First artifact mints id10"]
    E --> F{"Operator runs aw migrate artifact-ids --pause?"}
    F -->|Yes| G["Set artifact_ids.issuance_mode = id6; keep existing id10 readable"]
    F -->|No| E
    D --> H["Absent or id6 stays id6; explicit id10 stays id10"]
```

## Requirements

1. **First-class policy field and preservation**: Add `artifact_ids: Optional[Dict[str, Any]] = None` to `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy`, and forward `artifact_ids` (plus `metadata_schema`) in both `agent_workflows/install_wizard.py::persist_project_policy` and `agent_workflows/placement_switch.py`.
2. **Fresh install default (`id10`)**: When `aw install` creates a new `.aw/config/project.json` in a repository with no existing `project.json` and no legacy records (`agent_workflows/migrations/chain.py::repo_has_legacy_records` is false), stamp `"artifact_ids": {"issuance_mode": "id10"}` across every supported preset (`private-target`, `public-target-private-companion`, `public-target-home`, `private-target-untracked`, and direct non-wizard `engine.install_into_repo`). Keep `agent_workflows/engine.py::plan_project_json_update` (`aw install --diff`) identical to what `install_into_repo` writes.
3. **Backward compatibility on existing repositories**: Re-running `aw install` against an existing repository that already has `project.json` without `artifact_ids`, has `artifact_ids.issuance_mode` set to `"id6"`, or has legacy records must preserve the existing issuance mode without flipping it to `"id10"`. Keep `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` as `"id6"` so absent or malformed `artifact_ids.issuance_mode` continues to fall back safely to `"id6"`.
4. **Pause compatibility**: Verify that `aw migrate artifact-ids --pause` (`tools/migrations/artifact_ids.py::pause_issuance`) works cleanly on a freshly installed `id10` repository, reverting future mints to `id6` while keeping already-minted `id10` records readable and mnemonic `<setid>` rules active.
5. **Advisory diagnostics for existing `id6` repos**: Surface a non-failing advisory note in `aw doctor` (and document the check in `.aw/system/workflows/setup-repo/setup-repo.md`) when an existing metadata-v2 repository still has `artifact_ids.issuance_mode` absent (defaulting to legacy `id6`), pointing operators to `aw migrate artifact-ids`. Do not emit an error or warning that breaks CI, and distinguish explicitly paused `"id6"` from absent configuration.
6. **Spec and documentation reconciliation**: Amend implemented spec `76yeh-wib20` (`Non-goals`, `R6.2`, `D-6`, `Open questions`, and `AC-6`, which explicitly deferred fresh-install `id10` defaulting as a post-soak decision) and update the generated repository guide text in `agent_workflows/engine.py` (`Enable human-scannable artifact IDs`) to reflect that fresh `aw install` defaults to `id10` while existing repositories opt in via `aw migrate artifact-ids`.

## Acceptance criteria

1. Fresh `aw install` across repository-backed (`private-target`) and companion-backed (`public-target-private-companion`) presets writes `"artifact_ids": {"issuance_mode": "id10"}` into `.aw/config/project.json`, and `aw install --diff` matches the written bytes.
2. Immediately after fresh `aw install`, the first `aw specs new`, `aw research new`, `aw backlog new`, and `aw ipd scaffold` calls each mint a canonical `id10` identifier (`MNCuVCu-CuVCuMN`).
3. Re-running `aw install` on an existing repository whose `project.json` omits `artifact_ids`, sets `artifact_ids.issuance_mode` to `"id6"`, or contains legacy records leaves its issuance mode unchanged.
4. Running `aw migrate artifact-ids --pause` on a freshly installed `id10` repository sets `artifact_ids.issuance_mode` to `"id6"`, subsequent creations mint `id6`, and previously minted `id10` records remain readable and pass `aw check`.
5. Switching placement via `agent_workflows/placement_switch.py` preserves both `artifact_ids` and `metadata_schema` in `project.json`.
6. Spec `76yeh-wib20` and `agent_workflows/engine.py` repository guide text are reconciled, and `aw doctor` reports a non-failing advisory note when an existing v2 repository omits `artifact_ids.issuance_mode`.
7. Bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations` pass with zero failures.

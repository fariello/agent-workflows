---
id: 93puz-kup32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/93puz-kup32.jsonl; use `aw show 93puz-kup32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Harden project_schema, fresh-install id10 default, existing-repo preservation, and placement-switch forwarding

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Requirements 1 through 4 and Acceptance Criteria 1 through 5 of backlog item `81cav-zok56` so newly installed repositories default to ten-character human-scannable artifact identifiers (`id10`, shape `MNCuVCu-CuVCuMN`) across every supported install preset while existing repositories preserve their current six-character (`id6`) or configured issuance mode without silent upgrades.

Commit `e0b00564a` already added `agent_workflows/config.py::plan_artifact_ids_install_default` and `agent_workflows/config.py::stamp_artifact_ids_mode_on_install` and wired both into `agent_workflows/engine.py`. Four concrete defects remain on HEAD:
1. `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy` omit `artifact_ids`, so the field survives round-trips only via `unknown_fields`.
2. `agent_workflows/install_wizard.py::persist_project_policy` does not explicitly forward `artifact_ids` on reinstall and does not stamp `artifact_ids: {"issuance_mode": "id10"}` when creating a fresh `project.json`.
3. `agent_workflows/engine.py::_install_into_repo_impl` and `agent_workflows/engine.py::plan_project_json_update` (used by `agent_workflows/engine.py::run` `--diff`) stamp `artifact_ids` whenever `metadata_schema` is absent and `repo_has_legacy_records` is false, even when `project.json` already exists on disk without `artifact_ids`. That behavior silently flips an existing repository from `id6` to `id10`.
4. `agent_workflows/placement_switch.py::_run_transaction` (invoked by `agent_workflows/placement_switch.py::execute_placement_switch` and `agent_workflows/placement_switch.py::resume_placement_switch`) rebuilds `ProjectPolicySchema` without forwarding `metadata_schema` or `artifact_ids`, stripping `metadata_schema` today and stripping `artifact_ids` once it becomes a declared schema field.

### Install and preservation flow

```mermaid
flowchart TD
    A["Start aw install or engine.install_into_repo"] --> B{"project.json exists before write?"}
    B -->|Yes| C["Preserve existing artifact_ids unchanged (absent stays absent; id6 stays id6; id10 stays id10)"]
    B -->|No| D{"repo_has_legacy_records is true?"}
    D -->|Yes| E["Do not stamp artifact_ids; stay on id6 fallback"]
    D -->|No| F["Stamp artifact_ids.issuance_mode = id10"]
    F --> G["First artifact mints canonical id10"]
    G --> H{"Operator runs aw migrate artifact-ids --pause?"}
    H -->|Yes| I["Set artifact_ids.issuance_mode = id6; keep existing id10 readable"]
    H -->|No| G
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Policy schema, installer stamping, and placement-switch preservation

- [x] E-01 Declare `artifact_ids: Optional[Dict[str, Any]] = None` on `agent_workflows/project_schema.py::ProjectPolicySchema` (`agent_workflows/project_schema.py::ProjectPolicySchema.to_dict`) and parse `"artifact_ids"` in `agent_workflows/project_schema.py::parse_portable_policy`.
  - Depends on: none
  - Expected outcome: `agent_workflows/project_schema.py::ProjectPolicySchema` exposes `artifact_ids`. In `agent_workflows/project_schema.py::ProjectPolicySchema.to_dict`, it emits `res["artifact_ids"] = dict(self.artifact_ids)` whenever `self.artifact_ids is not None` (preserving empty `{}` and extra keys such as `custom`, and omitting the key when `None`). In `agent_workflows/project_schema.py::parse_portable_policy`, `"artifact_ids"` is added to `known_keys` and parsed as `dict(artifact_ids_val)` when `isinstance(artifact_ids_val, dict)` else `None`, matching `cutovers` and `setids` so malformed values do not crash parsing.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/install_wizard.py::persist_project_policy` to preserve `artifact_ids` on existing `project.json` files and stamp `artifact_ids={"issuance_mode": "id10"}` on fresh creation when no legacy records exist.
  - Depends on: E-01
  - Expected outcome: Before reading or writing `proj_json`, `agent_workflows/install_wizard.py::persist_project_policy` records `proj_existed = proj_json.is_file()` and keeps the local lazy `from agent_workflows import config as _config` import inside the function body above `ProjectPolicySchema(...)` to avoid circular imports. On existing files (`not replace_config and proj_existed`), it extracts `existing_artifact_ids` in both the `parse_portable_policy` path and the `except ValueError` fallback path (adding `"artifact_ids"` to `known_proj_keys` and copying `dict(raw_proj["artifact_ids"])` when it is a `dict`), preserving absent (`None`), empty `{}`, `"id6"`, and `"id10"` without flipping absent, empty, malformed, or `"id6"` values to `"id10"`. When `replace_config` is true on an existing file (`proj_existed`), `artifact_ids` stays `None` (resetting to the safe `"id6"` fallback consistent with `cutovers` and `setids`). When `not proj_existed` and `agent_workflows/migrations/chain.py::repo_has_legacy_records(repo_path, records_root=Path(ctx.physical_classes["records"]))` is false, it passes `artifact_ids={"issuance_mode": _config.ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT}` to `ProjectPolicySchema`.
  - Execution state: performed

- [x] E-03 Gate `artifact_ids` install stamping in `agent_workflows/engine.py::_install_into_repo_impl` and `agent_workflows/engine.py::plan_project_json_update` so `artifact_ids` is stamped only when `project.json` did not already exist.
  - Depends on: E-02
  - Expected outcome: In `agent_workflows/engine.py::_install_into_repo_impl`, record `proj_json_existed = _mig_chain._resolve_project_json(plan.repo_root).is_file()` before writing `metadata_schema`, and call `_config.stamp_artifact_ids_mode_on_install(plan.repo_root)` only when `not proj_json_existed` (while still writing `CURRENT_METADATA_SCHEMA` when `metadata_schema` is absent and no legacy records exist). In `agent_workflows/engine.py::plan_project_json_update`, call `_config.plan_artifact_ids_install_default(data)` only when `not file_exists` inside the fresh-metadata-schema branch. That guarantees `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::run` (`--diff`) match `agent_workflows/engine.py::install_into_repo` byte-for-byte for both fresh non-wizard installs and existing `project.json` repositories. Keep `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` equal to `"id6"`.
  - Execution state: performed

- [x] E-04 Forward `metadata_schema` and `artifact_ids` in `agent_workflows/placement_switch.py::_run_transaction` (used by `agent_workflows/placement_switch.py::execute_placement_switch` and `agent_workflows/placement_switch.py::resume_placement_switch`) when rewriting `project.json`.
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/placement_switch.py::_run_transaction`, extract `existing_metadata_schema` and `existing_artifact_ids` from `parsed_proj` in the `parse_portable_policy` branch and from `raw_proj` in the `except ValueError` fallback branch (adding `"metadata_schema"` and `"artifact_ids"` to `known_proj_keys`, validating `metadata_schema` as an integer `>= 1` and not `bool`, and copying `dict(raw_proj["artifact_ids"])` when it is a `dict`). Pass both `metadata_schema=existing_metadata_schema` and `artifact_ids=existing_artifact_ids` to `ProjectPolicySchema(...)`. Switching or resuming a preset relocation preserves both fields identically.
  - Execution state: performed

### Task group 2: Behavioral test coverage and verification

- [x] E-05 Expand behavioral tests in `tests/test_install_id10_default.py` and `tests/test_reinstall_preserves_config.py` covering all presets, first-artifact minting, existing-repo backward compatibility, pause compatibility, schema round-trips, and placement-switch preservation.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Behavioral tests pass for all six coverage areas:
    (a) `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy` round-trip `artifact_ids` for populated dicts with custom keys, empty `{}`, `None`, and malformed non-dict values.
    (b) Fresh `aw install` stamps `artifact_ids.issuance_mode == "id10"` across `private-target`, `public-target-private-companion`, home-backed clean presets (`completely-clean-target` / `local-only`), and `private-target` with `--records-backend repository-untracked`. Direct non-wizard `agent_workflows/engine.py::install_into_repo` also stamps `"id10"` and matches `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::run` (`--diff`) byte-for-byte.
    (c) Immediately after fresh `aw install`, the first `aw specs new`, `aw research new`, `aw backlog new`, and `aw ipd scaffold` calls each mint a canonical `id10` verified by `agent_workflows/artifact_core.py::is_valid_id10`.
    (d) Re-running `aw install` (or `persist_project_policy` and `install_into_repo`) on existing repositories whose `project.json` omits `artifact_ids` (with `metadata_schema: 2` or without `metadata_schema`), sets empty `"artifact_ids": {}`, explicitly sets `artifact_ids.issuance_mode` to `"id6"`, uses `replace_config=True`, or contains legacy records leaves issuance mode unchanged and never silently flips to `"id10"`.
    (e) Running `aw migrate artifact-ids --pause` (`tools/migrations/artifact_ids.py::pause_issuance`) on a freshly installed `id10` repository sets `artifact_ids.issuance_mode` to `"id6"`. Subsequent artifact creations mint `id6`, mnemonic `<setid>` rules stay active, and existing `id10` records remain readable and pass `aw check`.
    (f) `agent_workflows/placement_switch.py::execute_placement_switch` (through `agent_workflows/placement_switch.py::_run_transaction`) preserves both `artifact_ids` and `metadata_schema` across preset relocation.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Commit `e0b00564a` introduced `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT = "id10"`, `agent_workflows/config.py::plan_artifact_ids_install_default`, and `agent_workflows/config.py::stamp_artifact_ids_mode_on_install`, and added initial tests in `tests/test_install_id10_default.py`.
- Supported presets in `agent_workflows/project_schema.py::Preset` are `private-target`, `public-target-private-companion`, `completely-clean-target` (alias `clean-target`), and `local-only`, and records backends in `agent_workflows/project_schema.py::RecordsBackend` include `repository`, `companion`, `home`, and `repository-untracked`. The backlog item's shorthand labels `public-target-home` and `private-target-untracked` map to `completely-clean-target` (or `local-only`, home backend) and `private-target` with `--records-backend repository-untracked`.
- `agent_workflows/cli.py` calls `agent_workflows/install_wizard.py::persist_project_policy` before `agent_workflows/engine.py::install_into_repo`. Because `persist_project_policy` creates `project.json` on a fresh CLI install, `persist_project_policy` must stamp `artifact_ids` on fresh creation while `agent_workflows/engine.py::_install_into_repo_impl` and `agent_workflows/engine.py::plan_project_json_update` must stamp `artifact_ids` only when `project.json` did not exist beforehand. `persist_project_policy` imports `agent_workflows.config` lazily inside the function body (`from agent_workflows import config as _config`) to avoid circular imports.
- `aw install` accepts `--dry-run`, not `--diff`. The `--diff` preview option lives on the standalone engine entry point `agent_workflows/engine.py::run` (`python3 -m agent_workflows.engine --repo <repo> --diff`), which calls `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::show_install_diffs`. Backlog item `81cav-zok56` used `aw install --diff` as informal shorthand for `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::run` (`--diff`).
- `agent_workflows/placement_switch.py::execute_records_root_switch` (via `agent_workflows/placement_switch.py::_run_records_transaction`) copies `dict(raw_proj)` directly and therefore already preserves `metadata_schema` and `artifact_ids`; `agent_workflows/placement_switch.py::_run_transaction` (shared by `execute_placement_switch` and `resume_placement_switch`) rebuilds `ProjectPolicySchema` and currently drops `metadata_schema` (and would drop `artifact_ids`).
- Tests must exercise real behavior, exit codes, and disk side effects (never `inspect`, `ast`, regex, or source-text pinning). Run bare `python3 -m pytest` (no extra `-q`, no `-n0`, no `-p no:randomly`).

## Findings

| ID | Location | Defect | Fix |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/project_schema.py::ProjectPolicySchema`, `parse_portable_policy` | `artifact_ids` is not a first-class schema field and survives only via `unknown_fields`. | Add `artifact_ids: Optional[Dict[str, Any]] = None` to `ProjectPolicySchema`, serialize in `to_dict`, and parse in `parse_portable_policy` (`E-01`). |
| F-02 | `agent_workflows/install_wizard.py::persist_project_policy` | Does not forward `artifact_ids` explicitly or stamp `id10` on fresh `project.json` creation. | Forward `existing_artifact_ids` on existing files (respecting `replace_config`) and stamp `{"issuance_mode": "id10"}` when `not proj_json.is_file()` and `repo_has_legacy_records` is false (`E-02`). |
| F-03 | `agent_workflows/engine.py::_install_into_repo_impl`, `plan_project_json_update` | Stamps `artifact_ids.issuance_mode = "id10"` on any repository missing `metadata_schema` without legacy records, even if `project.json` already exists without `artifact_ids`. | Stamp `artifact_ids` only when `project.json` did not already exist before install or `engine.py::run --diff` preview (`E-03`). |
| F-04 | `agent_workflows/placement_switch.py::_run_transaction` | Rebuilds `ProjectPolicySchema` during `execute_placement_switch` and `resume_placement_switch` without forwarding `metadata_schema` or `artifact_ids`. | Parse and pass `metadata_schema` and `artifact_ids` in both primary and fallback paths (`E-04`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/project_schema.py` (`E-01`)**: Add `artifact_ids: Optional[Dict[str, Any]] = None` to `ProjectPolicySchema`, emit `res["artifact_ids"] = dict(self.artifact_ids)` in `to_dict()` when not `None`, and parse `"artifact_ids"` in `parse_portable_policy` using `dict(artifact_ids_val) if isinstance(artifact_ids_val, dict) else None`.
2. **`agent_workflows/install_wizard.py` (`E-02`)**: In `persist_project_policy`, record `proj_existed = proj_json.is_file()` prior to reading or writing, and move the lazy `from agent_workflows import config as _config` import above `ProjectPolicySchema(...)`. Preserve `existing_artifact_ids` when `not replace_config and proj_existed` in both the `parse_portable_policy` and `ValueError` fallback paths, keep `None` when `replace_config and proj_existed`, and set `artifact_ids = {"issuance_mode": _config.ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT}` only when `not proj_existed` and `not repo_has_legacy_records(repo_path, records_root=Path(ctx.physical_classes["records"]))`.
3. **`agent_workflows/engine.py` (`E-03`)**: In `_install_into_repo_impl`, check `proj_json_existed = _mig_chain._resolve_project_json(plan.repo_root).is_file()` before `write_metadata_schema`, and call `_config.stamp_artifact_ids_mode_on_install(plan.repo_root)` only when `not proj_json_existed`. In `plan_project_json_update`, call `_config.plan_artifact_ids_install_default(data)` only when `not file_exists`.
4. **`agent_workflows/placement_switch.py` (`E-04`)**: In `_run_transaction`, extract `existing_metadata_schema` and `existing_artifact_ids` in both `parse_portable_policy` and `except ValueError` paths and pass both to `ProjectPolicySchema(...)`.
5. **`tests/test_install_id10_default.py` and `tests/test_reinstall_preserves_config.py` (`E-05`)**: Add behavioral tests covering all six verification groups listed in `E-05`.

## Deferred / out of scope (with reason)

- Advisory diagnostics in `aw doctor`, documentation in `.aw/system/workflows/setup-repo/setup-repo.md`, generated repository guide text in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` / `.aw/QUICKSTART.md`, and specification amendment of `76yeh-wib20`: owned by sibling child plan `18roc-cif11` in this Set.
  - Carrier: 18roc-cif11
- Changing `agent_workflows/config.py::ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` from `"id6"` to `"id10"`: backlog item `81cav-zok56` Requirement 3 explicitly prohibits changing the fallback default so absent or malformed `artifact_ids.issuance_mode` continues to fall back safely to `"id6"`.
  - Carrier-Declined: backlog 81cav-zok56 Requirement 3 explicitly mandates keeping ARTIFACT_ID_ISSUANCE_MODE_DEFAULT as "id6".

## Scope check

- Over-scope: none. Every declared path directly implements or tests Requirements 1 through 4 of backlog item `81cav-zok56`.
- Under-scope: none. Requirements 5 and 6 (doctor advisory, setup-repo workflow docs, generated QUICKSTART text, and spec `76yeh-wib20` reconciliation) are explicitly carried by sibling child plan `18roc-cif11`.

## Required tests / validation

Run and paste actual command output for:
1. `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_reinstall_preserves_config.py tests/test_installer_scaffold_preview_parity.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py`
2. `python3 -m mypy agent_workflows`
3. Bare `python3 -m pytest`
4. `aw check --agent`

## Spec / documentation sync

Specification `76yeh-wib20` and generated repository guide text (`.aw/QUICKSTART.md` / `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`) are reconciled by sibling child plan `18roc-cif11` (Order 02), which depends on `executed:93puz-kup32`.

## Open questions

No open questions. Backlog item `81cav-zok56` specifies the schema field, fresh-install default, backward-compatibility rules, pause behavior, and placement-switch preservation requirements in full.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_reinstall_preserves_config.py` output showing passing `agent_workflows/project_schema.py::ProjectPolicySchema` and `agent_workflows/project_schema.py::parse_portable_policy` round-trip tests for `artifact_ids` (populated dict with custom keys, empty `{}`, `None`, and malformed non-dict), plus `python3 -m mypy agent_workflows` clean output.
  - Observed evidence: On commit `6f6248185`: `python3 -m pytest -o addopts="" tests/test_reinstall_preserves_config.py` exited 0 (`collected 19 items`, `tests/test_reinstall_preserves_config.py ................... [100%]`, `0 unlisted slow tests`, `19 passed in 7.14s`), covering `TestProjectPolicySchemaSerialization::test_artifact_ids_round_trip_populated_empty_none_and_malformed`. Also updated `tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_project_schema_round_trips_artifact_ids_and_absent_from_xdg_schema` (`1 passed, 46 deselected in 0.28s`) from `unknown_fields["artifact_ids"]` to first-class `parsed.artifact_ids`. `python3 -m mypy agent_workflows` exited 0 (`Success: no issues found in 266 source files`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_reinstall_preserves_config.py` output confirming fresh `aw install` stamps `artifact_ids.issuance_mode == "id10"` across `private-target`, `public-target-private-companion`, home-backed clean presets (`completely-clean-target`/`local-only`), and `private-target` with `--records-backend repository-untracked`, while reinstall over existing `project.json` (absent `artifact_ids`, empty `{}`, explicit `"id6"`, `replace_config=True`, or legacy records) preserves existing issuance mode without flipping to `"id10"`.
  - Observed evidence: On commit `6f6248185`: `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_reinstall_preserves_config.py` exited 0 (`collected 36 items`, `tests/test_reinstall_preserves_config.py ................... [ 52%]`, `tests/test_install_id10_default.py ................. [100%]`, `0 unlisted slow tests`, `36 passed in 17.42s`), covering all 5 preset configurations (`test_aw_install_fresh_repo_stamps_id10_across_all_presets`), reinstall preservation (`explicit_id6`, `absent_with_meta2`, `absent_without_meta`, `empty_artifact_ids`, malformed fallback, `replace_config=True`), byte-identical reinstall idempotence, and legacy-record preservation.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_installer_scaffold_preview_parity.py` output confirming fresh direct `agent_workflows/engine.py::install_into_repo` stamps `id10` and matches `agent_workflows/engine.py::plan_project_json_update` (and `agent_workflows/engine.py::run` `--diff`) byte-for-byte, while an existing `project.json` omitting both `metadata_schema` and `artifact_ids` receives `metadata_schema: 2` and `cutovers` without flipping `artifact_ids` to `id10` in both `plan_project_json_update` and `install_into_repo`.
  - Observed evidence: On commit `6f6248185`: `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_installer_scaffold_preview_parity.py` exited 0 (`collected 28 items`, `tests/test_install_id10_default.py ................. [ 60%]`, `tests/test_installer_scaffold_preview_parity.py ........... [100%]`, `0 unlisted slow tests`, `28 passed in 14.67s`), confirming `ARTIFACT_ID_ISSUANCE_MODE_DEFAULT == "id6"`, byte-for-byte parity between `plan_project_json_update`, `engine.run --diff`, and `install_into_repo` on fresh installs, and preservation of absent `artifact_ids` (`id6` fallback) when existing `project.json` lacks both `metadata_schema` and `artifact_ids`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py` output confirming `agent_workflows/placement_switch.py::execute_placement_switch` (through `agent_workflows/placement_switch.py::_run_transaction`) preserves both `artifact_ids` and `metadata_schema` in `project.json` across preset relocation.
  - Observed evidence: On commit `6f6248185`: `python3 -m pytest -o addopts="" tests/test_install_id10_default.py tests/test_placement_switch_execute.py tests/test_placement_switch_companion_execute.py` exited 0 (`collected 43 items`, `tests/test_placement_switch_execute.py ......... [ 20%]`, `tests/test_placement_switch_companion_execute.py ................. [ 60%]`, `tests/test_install_id10_default.py ................. [100%]`, `0 unlisted slow tests`, `43 passed in 40.44s`), confirming `test_placement_switch_preserves_artifact_ids_and_metadata_schema` preserves both `metadata_schema: 2` and `artifact_ids: {"issuance_mode": "id10", "custom": "keep"}` across `private-target` -> `local-only` relocation.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted outputs from (a) `python3 -m pytest -o addopts="" tests/test_install_id10_default.py` verifying first `aw specs new`, `aw research new`, `aw backlog new`, and `aw ipd scaffold` calls mint canonical `id10` and `aw migrate artifact-ids --pause` reverts subsequent mints to `id6` while keeping existing `id10` records readable and passing `aw check`, (b) `python3 -m mypy agent_workflows`, (c) bare `python3 -m pytest`, and (d) `aw check --agent`.
  - Observed evidence: On commit `6f6248185`: (a) `python3 -m pytest -o addopts="" tests/test_install_id10_default.py` exited 0 (`collected 17 items`, `tests/test_install_id10_default.py ................. [100%]`, `0 unlisted slow tests`, `17 passed in 10.17s`) and the 5-file combined targeted suite exited 0 (`collected 73 items`, `73 passed in 49.52s`); (b) `python3 -m mypy agent_workflows` exited 0 (`Success: no issues found in 266 source files`); (c) bare `python3 -m pytest` exited 0 (`0 unlisted slow tests`, `3854 passed, 1 skipped, 7 warnings in 25.76s`); (d) `aw check --agent` exited 0 (`{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"]}`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 93puz-kup32 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this plan covers `agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/engine.py`, `agent_workflows/placement_switch.py`, `tests/test_install_id10_default.py`, and `tests/test_reinstall_preserves_config.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual runner output when reporting tests or validation passed; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes through `aw commit 93puz-kup32 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize`), the runner owns finalization and the worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 93puz-kup32 --actor <agent/model> --message "<summary>" --apply` to pass pre/post-transition gates, reconcile scope, update metadata logs, move this plan to `executed/`, and make the path-scoped lifecycle commit (never hand-run `git mv` to `executed/`).

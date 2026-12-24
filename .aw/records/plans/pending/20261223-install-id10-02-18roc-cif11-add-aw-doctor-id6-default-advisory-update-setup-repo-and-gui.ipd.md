---
id: 18roc-cif11
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/18roc-cif11.jsonl; use `aw show 18roc-cif11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw doctor id6 default advisory, update setup-repo and guide text, and reconcile spec 76yeh-wib20

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Requirements 5 and 6 and Acceptance Criteria 6 and 7 of backlog item `81cav-zok56` after child plan `93puz-kup32` merges. This plan adds a non-failing advisory diagnostic to `aw doctor` for existing metadata-v2 repositories that omit `artifact_ids.issuance_mode`, documents the check in `.aw/system/workflows/setup-repo/setup-repo.md`, updates the generated repository guide text in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md`, reconciles implemented specification `76yeh-wib20`, and runs whole-Set verification on combined HEAD.

### Doctor advisory decision flow

```mermaid
flowchart TD
    A["Run aw doctor probe_environment"] --> B{"metadata_schema >= 2?"}
    B -->|No| C["No artifact_ids advisory"]
    B -->|Yes| D{"Inspect project.json artifact_ids.issuance_mode"}
    D -->|Explicit id10| E["Report id10; no advisory"]
    D -->|Explicit id6| F["Report id6 (explicit/paused); no advisory"]
    D -->|Absent or null| G["Report id6 (default) and emit non-failing advisory pointing to aw migrate artifact-ids"]
    D -->|Malformed| H["Report malformed fallback to id6; point to aw migrate artifact-ids without breaking CI"]
    G --> I["Exit code stays 0 and run_doctor drift list stays unchanged"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Doctor advisory, setup-repo workflow, guide text, and spec reconciliation

- [x] E-01 Add non-failing `artifact_ids.issuance_mode` inspection and advisory reporting to `agent_workflows/doctor.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/doctor.py::EnvironmentProbeResult` carries three structured fields (`artifact_id_issuance_mode`, `artifact_id_issuance_source`, and `artifact_id_advisory`) serialized in `agent_workflows/doctor.py::EnvironmentProbeResult.to_dict` and mirrored into `agent_workflows/doctor.py::inspect_repo`'s `env` `Evidence` payload (visible in `aw doctor --agent --verbose` and `aw doctor --json`, while compact `aw doctor --agent` stays clean with `outcome: "clean"`, `exit: 0`, and `findings: 0`). In `agent_workflows/doctor.py::probe_environment`, wrap the inspection in its own `try/except Exception:` guard so unreadable or invalid `project.json` never aborts other environment probes. When `metadata_schema >= 2`, inspect `project.json` and distinguish four states: explicit `"id10"` (`source: "explicit"`, no advisory); explicit `"id6"` (`source: "explicit"`, paused, no advisory); absent or `null` (`source: "absent"`, mode `"id6"`, emits a non-failing advisory pointing to `aw migrate artifact-ids`); and malformed non-dict `artifact_ids` or invalid `issuance_mode` (`source: "malformed"`, mode `"id6"`, emits a non-failing advisory reporting malformed fallback to `id6` and pointing to `aw migrate artifact-ids`). When `metadata_schema` is absent or `< 2`, set `source: "unapplicable"`, mode `None`, and advisory `None`. Keep `artifact_id_advisory` free of absolute filesystem paths and free of em or en dashes. In `agent_workflows/doctor.py::render_human_report`, render `Artifact IDs:` and (when set) `Advisory:` under `Environment & Framework` only when `artifact_id_issuance_source != "unapplicable"`. Because the advisory lives on `EnvironmentProbeResult` rather than `all_drift`, `agent_workflows/doctor.py::run_doctor` returns `[]` on healthy repositories, `aw doctor` exits `0` with `status: "clean"`, CI never fails, and `tests/test_doctor.py::DoctorTests` (`test_untracked_dir_excluded_by_default`) stays green.
  - Execution state: performed

- [x] E-02 Document the `artifact_ids.issuance_mode` advisory check in `.aw/system/workflows/setup-repo/setup-repo.md`.
  - Depends on: E-01
  - Expected outcome: Under `### 1b. Plan / IPD lifecycle` in `.aw/system/workflows/setup-repo/setup-repo.md`, add a concise advisory subsection explaining that fresh `aw install` defaults to `"id10"` while existing metadata-v2 repositories omitting `artifact_ids.issuance_mode` continue on legacy `"id6"`. Instruct agents to report this as a non-failing optional advisory (never as a non-conformant defect and never auto-editing `project.json`), skip repositories explicitly set to `"id10"` or paused `"id6"`, and direct interested operators to `aw migrate artifact-ids` (preview first, then `--apply --preview-token <token>`). Use no em or en dashes.
  - Execution state: performed

- [x] E-03 Update the generated repository guide text in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and synchronize `.aw/QUICKSTART.md`.
  - Depends on: none
  - Expected outcome: The `Enable human-scannable artifact IDs` bullet in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and the matching bullet in tracked `.aw/QUICKSTART.md` state clearly that fresh `aw install` repositories default to `id10` (`artifact_ids.issuance_mode = "id10"`), while existing repositories remain on `id6` unless operators explicitly opt in via `aw migrate artifact-ids`. Retain the existing rules: `aw migrate artifact-ids` previews by default, `--apply --preview-token <token>` enables `id10`, bare `aw migrate` never enables `id10`, and `aw migrate artifact-ids --pause` reverts future mints to `id6` while keeping existing `id10` records readable and mnemonic set ID rules active. Use no em or en dashes in either file.
  - Execution state: performed

- [x] E-04 Amend implemented specification `76yeh-wib20` (`.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md`) sections `Non-goals`, `R1` table, `R6.2` (and `R6` flowchart), `D-6`, `Open questions`, and `AC-6`.
  - Depends on: none
  - Expected outcome: Spec `76yeh-wib20` removes the deferred fresh-install bullet from `Non-goals` while retaining that bare `aw migrate` and `CURRENT_METADATA_SCHEMA` never enable `id10`. It updates the `R1` summary table, `R6` flowchart, `R6.2`, and `D-6` so they agree that fresh `aw install` repositories without existing `project.json` or legacy records default to `artifact_ids.issuance_mode = "id10"`, existing repositories remain opt-in via `aw migrate artifact-ids`, and absent or malformed configuration continues to fall back safely to `"id6"`. It updates `Open questions` to record that the post-soak fresh-install default decision was resolved by backlog item `81cav-zok56`, and updates `AC-6` to cover fresh-install defaulting alongside opt-in enablement, existing-repo preservation, stale-preview refusal, and pause safety. The spec stays at status `implemented` and passes `aw check citations`.
  - Execution state: performed

### Task group 2: Behavioral tests and combined-HEAD whole-Set verification

- [x] E-05 Add behavioral tests in `tests/test_doctor_artifact_ids.py` and run full combined-HEAD verification for Set `install-id10`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_doctor_artifact_ids.py` verifies `aw doctor` across human, compact `--agent`, `--agent --verbose`, and `--json` surfaces for all six cases:
    (a) an existing metadata-v2 repository omitting `artifact_ids.issuance_mode` emits the advisory pointing to `aw migrate artifact-ids` in human output, `--agent --verbose` `env` `Evidence`, and `--json` output, while returning exit code `0`, `status: "clean"`, compact `--agent` `outcome: "clean"` / `findings: 0`, and `agent_workflows/doctor.py::run_doctor` returning `[]`;
    (b) a repository with explicit `artifact_ids.issuance_mode == "id6"` (paused) emits no upgrade advisory and reports `artifact_id_issuance_source == "explicit"` and `artifact_id_issuance_mode == "id6"`;
    (c) a repository with explicit `artifact_ids.issuance_mode == "id10"` emits no advisory and reports `artifact_id_issuance_source == "explicit"` and `artifact_id_issuance_mode == "id10"`;
    (d) a metadata-v2 repository with malformed `artifact_ids` (non-dict or invalid `issuance_mode`) reports `artifact_id_issuance_source == "malformed"`, mode `"id6"`, and a non-failing advisory pointing to `aw migrate artifact-ids` while keeping exit code `0`, `status: "clean"`, and `run_doctor(repo) == []`;
    (e) a pre-v2 or unconfigured repository without `metadata_schema: 2` reports `artifact_id_issuance_source == "unapplicable"` and emits no `Artifact IDs:` line or advisory;
    (f) fresh `agent_workflows/engine.py::install_into_repo` generates `.aw/QUICKSTART.md` containing the updated fresh-install `id10` default wording matching tracked `.aw/QUICKSTART.md`.
    Combined-HEAD verification passes bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_doctor.py::DoctorTests` (`test_untracked_dir_excluded_by_default`) writes `{"metadata_schema": 2}` (omitting `artifact_ids`) and asserts `doctor.run_doctor(self.root) == []`. Recording the `artifact_ids` advisory on `EnvironmentProbeResult` (rendered in `render_human_report` and exported in `inspect_repo`'s `env` `Evidence` payload, parallel to `pypi_checked`/`pypi_latest` and `completion_checks`) satisfies Requirement 5 cleanly without polluting `all_drift`, inflating finding counts, or breaking existing tests or CI.
- In `agent_workflows/result_types.py::CommandResult.to_agent_record` and `agent_workflows/agent_schema.py::sanitize_evidence_item`, compact `--agent` (without `--verbose`) collapses dict-valued `Evidence` entries to their bare key name (`"env"`), whereas `--agent --verbose` and `--json` include the full `env` `Evidence` value dict (matching `tests/test_doctor_diagnostic_severity.py`).
- `agent_workflows/setup_wizard.py` (listed in backlog item `81cav-zok56`'s exploratory "Code paths identified") does not exist in this repository; `agent_workflows/checkup.py` owns periodic CI and slow-check health reporting rather than `artifact_ids` configuration advice. Requirement 5 specifically requires `aw doctor` and `.aw/system/workflows/setup-repo/setup-repo.md`.
- `.aw/QUICKSTART.md` is tracked in this repository and generated from `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`; updating both keeps tracked repository docs and freshly installed target repos aligned.
- User-facing prose (`.aw/QUICKSTART.md`, `.aw/system/workflows/setup-repo/setup-repo.md`, `agent_workflows/doctor.py` advisory/human text, and `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`) must contain zero em or en dashes (`AGENTS.md` execution contract).
- Before executing `E-01`..`E-05`, child plan `93puz-kup32` must already be `executed` (enforced via `Item-Dependencies: executed:93puz-kup32`).

## Findings

| ID | Location | Defect | Fix |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/doctor.py::probe_environment`, `EnvironmentProbeResult`, `render_human_report`, `inspect_repo` | Does not report or advise when an existing metadata-v2 repository omits `artifact_ids.issuance_mode`. | Inspect `project.json` inside an isolated `try/except`, distinguish explicit `"id6"` / `"id10"` / absent / malformed / unapplicable, and surface a non-failing, path-safe advisory across human, `--agent --verbose`, and `--json` outputs (`E-01`). |
| F-02 | `.aw/system/workflows/setup-repo/setup-repo.md` | Does not mention checking legacy `id6` issuance mode on existing metadata-v2 repositories. | Document the non-failing advisory check and opt-in `aw migrate artifact-ids` guidance under `### 1b. Plan / IPD lifecycle` (`E-02`). |
| F-03 | `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`, `.aw/QUICKSTART.md` | Still describes `id10` exclusively as opt-in without stating that fresh `aw install` defaults to `id10`. | Update both texts to state fresh `aw install` defaults to `id10` while existing repos opt in via `aw migrate artifact-ids` (`E-03`). |
| F-04 | `.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md` | `Non-goals`, `R1` table, `R6` flowchart, `R6.2`, `D-6`, `Open questions`, and `AC-6` still defer fresh-install `id10` defaulting as a future non-goal. | Reconcile all affected sections so text and diagram agree on the fresh-install default while keeping existing repos opt-in and fallback default `"id6"` (`E-04`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/doctor.py` (`E-01`)**: Add `artifact_id_issuance_mode: Optional[str] = None`, `artifact_id_issuance_source: str = "unapplicable"` (`"explicit"`, `"absent"`, `"malformed"`, or `"unapplicable"`), and `artifact_id_advisory: Optional[str] = None` to `EnvironmentProbeResult` and its `to_dict()`. Populate them in `probe_environment` inside a `try/except Exception:` guard using `agent_workflows/migrations/chain.py::read_metadata_schema` and `agent_workflows/migrations/chain.py::_resolve_project_json` (without mutating `res.drift` and without embedding absolute filesystem paths or em/en dashes in `artifact_id_advisory`). Render `Artifact IDs:` and `Advisory:` in `render_human_report` under `Environment & Framework` when `artifact_id_issuance_source != "unapplicable"`, and include the three fields in `inspect_repo`'s `env` `Evidence` payload (exposed by `--agent --verbose` and `--json`).
2. **`.aw/system/workflows/setup-repo/setup-repo.md` (`E-02`)**: Add a concise advisory subsection under `### 1b. Plan / IPD lifecycle` instructing agents to note (as an optional, non-failing advisory without auto-editing `project.json`) when an existing metadata-v2 repository omits `artifact_ids.issuance_mode`, skip explicitly paused `"id6"` or `"id10"` repositories, note that fresh `aw install` defaults to `"id10"`, and point operators to `aw migrate artifact-ids`.
3. **`agent_workflows/engine.py` and `.aw/QUICKSTART.md` (`E-03`)**: Update the `Enable human-scannable artifact IDs` bullet in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md` using plain hyphens only (no em or en dashes).
4. **`.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md` (`E-04`)**: Reconcile `Non-goals`, `R1` summary table, `R6` flowchart, `R6.2`, `D-6`, `Open questions`, and `AC-6` per Requirement 6 of backlog item `81cav-zok56`, preserving requirement and acceptance-criterion IDs and keeping the technical writing standard intact.
5. **`tests/test_doctor_artifact_ids.py` (`E-05`)**: Add behavioral tests covering all six verification cases in `E-05`, then execute full combined-HEAD verification.

## Deferred / out of scope (with reason)

- Policy schema (`ProjectPolicySchema`), `persist_project_policy`, `engine.py` fresh-install stamping and `--diff` parity, `placement_switch.py` forwarding, and pause compatibility tests: performed by prerequisite sibling child plan `93puz-kup32`.
  - Carrier-Evidence: .aw/records/plans/executed/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md
- Modifying `agent_workflows/checkup.py` or creating a nonexistent `agent_workflows/setup_wizard.py`: backlog item `81cav-zok56` Requirement 5 scopes advisory reporting to `aw doctor` and `.aw/system/workflows/setup-repo/setup-repo.md`.
  - Carrier-Declined: backlog 81cav-zok56 Requirement 5 specifies aw doctor and setup-repo.md; checkup.py tracks CI/slow checks and setup_wizard.py does not exist in this repository.

## Scope check

- Over-scope: none. Every declared file maps directly to Requirement 5, Requirement 6, or Acceptance Criteria 6 and 7 of backlog item `81cav-zok56`.
- Under-scope: none. Together with prerequisite sibling `93puz-kup32`, all six requirements and all seven acceptance criteria of `81cav-zok56` are covered.

## Required tests / validation

Run and paste actual command output on combined HEAD for:
1. `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_install_id10_default.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`
5. `aw check citations`

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md` (`E-04`, declared in `Scope-Paths`).
- Updates `.aw/system/workflows/setup-repo/setup-repo.md` (`E-02`).
- Updates `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and tracked `.aw/QUICKSTART.md` (`E-03`).
- `docs/migrate.md` ("Opt-in subcommands (`aw migrate artifact-ids` and `aw migrate questions`)") remains accurate without modification because `aw migrate artifact-ids` stays an opt-in migration command for existing repositories and never runs under bare `aw migrate`.

## Open questions

No open questions. Backlog item `81cav-zok56` authorizes the `aw doctor` advisory behavior, `setup-repo.md` update, generated guide text update, and reconciliation of implemented spec `76yeh-wib20`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py` output confirming `aw doctor` (human, compact `--agent`, `--agent --verbose`, and `--json`) emits the advisory pointing to `aw migrate artifact-ids` for metadata-v2 repos omitting `artifact_ids.issuance_mode` and reports malformed fallback for malformed `artifact_ids`, with exit code `0`, `status: "clean"`, and `agent_workflows/doctor.py::run_doctor` returning `[]`, while omitting the advisory for explicit `"id6"` (paused), `"id10"`, and pre-v2 repos.
  - Observed evidence: On commit `5541e9f5b`: `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py` exited 0 (`collected 71 items`, `tests/test_doctor_diagnostic_severity.py ... [ 4%]`, `tests/test_doctor_artifact_ids.py .............. [ 23%]`, `tests/test_doctor.py ...................................................... [100%]`, `0 unlisted slow tests`, `71 passed in 13.33s`), confirming `aw doctor` across human, compact `--agent`, `--agent --verbose`, and `--json` emits the path-safe, dash-free advisory pointing to `aw migrate artifact-ids` for metadata-v2 absent/null/empty and malformed `artifact_ids` with exit code `0`, `status: "clean"` / `outcome: "clean"`, and `run_doctor == []`, while omitting the advisory for explicit `"id6"` (paused), explicit `"id10"`, and pre-v2 / unconfigured / corrupt `project.json` repos.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted diff of `.aw/system/workflows/setup-repo/setup-repo.md` confirming the `artifact_ids.issuance_mode` non-failing advisory check under `### 1b. Plan / IPD lifecycle`, paused-`"id6"` distinction, no-auto-edit rule, and `aw migrate artifact-ids` guidance are documented with zero em or en dashes.
  - Observed evidence: On commit `5541e9f5b`: `git show --unified=1 5541e9f5b -- .aw/system/workflows/setup-repo/setup-repo.md` added `+ - **Artifact ID issuance mode (optional advisory):** check artifact_ids.issuance_mode in .aw/config/project.json on repositories at metadata_schema >= 2 (or read the Artifact IDs output from aw doctor). Fresh aw install defaults to "id10", while existing metadata-v2 repositories that omit artifact_ids.issuance_mode continue minting legacy "id6" identifiers.` with sub-bullets to skip when `metadata_schema` is absent/`< 2` or explicitly `"id10"`/paused `"id6"`, report an optional non-failing advisory without classifying as non-conformant or auto-editing `project.json`, and direct operators to `aw migrate artifact-ids` (`--apply --preview-token <token>`) or `--pause`. Dash audit confirmed `.aw/system/workflows/setup-repo/setup-repo.md: em=0 en=0`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted diff of `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md` plus passing test output from `tests/test_doctor_artifact_ids.py` confirming fresh `agent_workflows/engine.py::install_into_repo` generates `.aw/QUICKSTART.md` stating that fresh `aw install` defaults to `id10` while existing repos opt in via `aw migrate artifact-ids`, matching tracked `.aw/QUICKSTART.md` with zero em or en dashes.
  - Observed evidence: On commit `5541e9f5b`: `git show --unified=1 5541e9f5b -- agent_workflows/engine.py .aw/QUICKSTART.md` replaced the `Enable human-scannable artifact IDs` bullet identically in both `_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md` with `+ - **Enable human-scannable artifact IDs (`id10`, `MNCuVCu-CuVCuMN`)**: fresh aw install repositories default to id10 (artifact_ids.issuance_mode = "id10"), while existing repositories remain on six-character id6 identifiers unless operators explicitly opt in with aw migrate artifact-ids.` while retaining preview-by-default, `--apply --preview-token <token>`, bare `aw migrate` never enabling `id10`, and `--pause`. `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py` passed (`14 passed in 7.89s`), including `test_fresh_install_quickstart_guide_matches_tracked_quickstart_and_describes_id10_default`, and dash audit confirmed `agent_workflows/engine.py: em=0 en=0` and `.aw/QUICKSTART.md: em=0 en=0`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted diff of `.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md` confirming `Non-goals`, `R1` summary table, `R6` flowchart, `R6.2`, `D-6`, `Open questions`, and `AC-6` are reconciled consistently, plus pasted `aw check citations` output passing with zero errors.
  - Observed evidence: On commit `5541e9f5b`: `git show --unified=0 5541e9f5b -- .aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md` (`33 insertions/deletions`) confirmed reconciliation across `Non-goals` (retained bare `aw migrate` / `CURRENT_METADATA_SCHEMA` exclusion, removed deferred fresh-install bullet), `R1` summary table, `R6` Mermaid flowchart (added fresh `aw install` branch matching text), `R6.2`, `D-6`, `Open questions` (recorded resolution by `81cav-zok56`), and `AC-6` (added fresh-install defaulting and existing-repo preservation), while keeping front-matter `status: implemented`. `aw check citations` exited 0 (`4 unresolved citation(s) across 8 file(s) (878 checked; advisory only)`; all 4 are in unrelated pre-existing pending plan `41jud-vog96`, with zero errors and zero unresolved citations on `76yeh-wib20`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted outputs with zero failures from: (a) `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py` confirming each unit check (metadata-v2 absent `artifact_ids.issuance_mode` advisory with exit 0 / `status: "clean"` / empty `run_doctor` drift across human, compact `--agent`, `--agent --verbose`, and `--json`; explicit `"id6"` paused suppression; explicit `"id10"` suppression; malformed `artifact_ids` non-failing advisory; pre-v2 suppression; and generated `.aw/QUICKSTART.md` guide-text parity with tracked `.aw/QUICKSTART.md`), (b) combined-HEAD bare `python3 -m pytest`, (c) `python3 -m mypy agent_workflows`, (d) `aw check --agent`, and (e) `aw check citations`, plus confirmation that `- Carrier: 93puz-kup32` was discharged to `- Carrier-Evidence:` before finalization.
  - Observed evidence: On commit `5541e9f5b`: (a) `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py` exited 0 (`collected 14 items`, `0 unlisted slow tests`, `14 passed in 7.89s`), and the 4-file Set suite `python3 -m pytest -o addopts="" tests/test_doctor_artifact_ids.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_install_id10_default.py` exited 0 (`collected 88 items`, `0 unlisted slow tests`, `88 passed in 23.93s`); (b) combined-HEAD bare `python3 -m pytest` exited 0 (`0 unlisted slow tests`, `3854 passed, 1 skipped, 7 warnings in 23.67s`, within the 30.00s core budget); (c) `python3 -m mypy agent_workflows` exited 0 (`Success: no issues found in 266 source files`); (d) `aw check --agent` exited 0 (`{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"]}`); (e) `aw check citations` exited 0 (`4 unresolved citation(s) across 8 file(s) (878 checked; advisory only)`, all 4 pre-existing in unrelated plan `41jud-vog96`, zero errors); `- Carrier: 93puz-kup32` discharged to `- Carrier-Evidence: .aw/records/plans/executed/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md` above.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 18roc-cif11 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this plan covers `agent_workflows/doctor.py`, `agent_workflows/engine.py`, `.aw/QUICKSTART.md`, `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/records/specs/**/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md`, and `tests/test_doctor_artifact_ids.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual runner output when reporting tests or validation passed; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes through `aw commit 18roc-cif11 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: discharge `- Carrier: 93puz-kup32` to `- Carrier-Evidence:` once `93puz-kup32` is in `executed/`, then finalize once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize`), the runner owns finalization and the worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 18roc-cif11 --actor <agent/model> --message "<summary>" --apply` to pass pre/post-transition gates, reconcile scope, update metadata logs, move this plan to `executed/`, and make the path-scoped lifecycle commit (never hand-run `git mv` to `executed/`).

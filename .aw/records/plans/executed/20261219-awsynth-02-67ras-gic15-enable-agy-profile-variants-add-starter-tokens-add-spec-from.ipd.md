---
id: 67ras-gic15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/67ras-gic15.jsonl; use `aw show 67ras-gic15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enable agy profile variants, add starter tokens, add spec from-spec and order flags, and render synth dispatches in aw runs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the remaining prerequisite host-profile, vocabulary, spec-lineage, and run-viewer gaps required by specification `37jip-mej96`: allow `variant` on Antigravity (`agy`) runner profiles without bumping the schema version (including Command-Line Interface (CLI) authoring via `aw agy profile add --variant`), ship the starter model tokens (`opus55high` and `gpt61solmedium`) in package data, add `--from-spec` to `aw specs set` and `aw set` plus `--order` to `aw specs new`, and teach `aw runs` to display synth `action: dispatch` queue items without flagging them as missing artifacts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner profiles (`agy` variant) and starter model tokens

- [x] E-01 Enable `variant` on Antigravity (`agy`) profiles in `agent_workflows/runner_profiles.py` and `agent_workflows/cli.py`, and add starter tokens to `agent_workflows/data/research-models.toml` (`37jip-mej96 R-11`).
  1. Set `supports_variant=True` on the `"agy"` row in `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` without changing `SCHEMA_VERSION` (`3`, still reading schema versions `1` and `2` unchanged).
  2. Export `AGY_VARIANTS = ("low", "medium", "high", "xhigh", "max")` in `agent_workflows/runner_profiles.py` and enforce it via one shared helper called by BOTH `parse_profile` and `resolve` when the canonical runner is `"agy"`, refusing unlisted values with `ProfileSchemaError` so stored profiles and explicit flags enforce the same rule. Keep `oc` variant validation unchanged and keep `validate_model(..., runner="agy")` accepting single-segment IDs via `FLAT_MODEL_RE` (preserving coverage for `^[a-z0-9][a-z0-9.-]*$`).
  3. Add `--variant` to `p_agyp_add` (`aw agy profile add`) in `agent_workflows/cli.py` (documenting `low|medium|high|xhigh|max`; the shared profile-add handler already reads `args.variant` and passes it into `LaunchProfile`).
  4. Add `"opus55high"` and `"gpt61solmedium"` to the shipped package vocabulary in `agent_workflows/data/research-models.toml` (recommendation of non-blocking `OQ-8` in specification `37jip-mej96`) so clean target repositories recognize the starter roster tokens alongside `"gemini38flashhigh"`.
  5. Update BOTH the `"store"` and `"resolve"` `agy` `variant` rows in `tests/test_runner_profiles.py` (`SUPPORT` table) to expect acceptance of valid `AGY_VARIANTS` values while adding negative coverage for unlisted `agy` variants and preserving `supports_agent=False`, `supports_effort=False`, and `validate_default=True`.
  - Depends on: none
  - Expected outcome: An `agy` profile with `variant: "high"` and single-segment model `gemini-3.8-flash-high` can be created via `aw agy profile add --variant high`, validates and resolves cleanly without changing `SCHEMA_VERSION`, invalid `agy` variants fail with `ProfileSchemaError` on both `parse_profile` and `resolve`, existing schema-2 and schema-3 profile stores load unchanged, and `opus55high` and `gpt61solmedium` resolve from package data.
  - Execution state: performed

### Task group 2: Spec owner-verb lineage and order extensions

- [x] E-02 Add `--from-spec <id6|->` to `aw specs set` and `aw set`, and add `--order <NN>` to `aw specs new` across `agent_workflows/specs.py`, `agent_workflows/status_set.py`, and `agent_workflows/cli.py` (`37jip-mej96 R-91`).
  1. Add `--from-spec` (default `None`, accepting a resolvable spec `id6` or `-` to clear, matching `p_ipd_set`) to BOTH `p_specs_set` and `p_set` in `agent_workflows/cli.py`.
  2. Verify `agent_workflows/specs.py::run_set` (which delegates both `--status` and positional `<status> <selector>` spellings to `status_set.run_set_command(..., scoped_type="specs")`) and `agent_workflows/status_set.py` (which already parses, validates against `check_engine.known_spec_ids`, and persists/clears `from_spec`) persist and clear `from_spec` cleanly on `specs` records; update the unresolvable `--from-spec` refusal in `agent_workflows/status_set.py` to use `_emit_exit2` so `--agent` and `--json` invocations receive a structured exit-2 error envelope matching `--from-backlog` and `--supersedes`.
  3. Add optional `--order` (`type=int`, default `None`, defaulting to `1` when omitted) to `p_specs_new` in `agent_workflows/cli.py` and `agent_workflows/specs.py::run_new` alongside `--set` (enforcing `config.validate_setid_for_authoring`). Validate `0 <= order <= 999` (refusing out-of-range values with exit 2 via `_refuse` before allocating an ID) and pass the resolved integer to BOTH `artifact_naming.build_clustered_name(..., order=order_int, ...)` AND `spec_fields["order"] = order_int` so the filename and metadata log never drift.
  - Depends on: E-01
  - Expected outcome: `aw specs set --from-spec <id6>` and `--from-spec -` work on both parser spellings and `aw set`, persist/clear `from_spec` through `artifact_meta`, refuse unresolvable spec IDs with exit 2 (including under `--agent`/`--json`), and `aw specs new --set <setid> --order <NN> --apply` creates a spec whose filename and metadata log both record the requested order while refusing out-of-range `--order` values with exit 2.
  - Execution state: performed

### Task group 3: `aw runs` viewer tolerance for synth dispatch queue items

- [x] E-03 Teach `agent_workflows/artifact_audit.py` and `agent_workflows/run_viewer.py` to display synth `action: dispatch` queue items without reporting missing artifacts (`37jip-mej96 R-81b`).
  1. Update `agent_workflows/artifact_audit.py::audit_artifact` to short-circuit `act == "dispatch"` before `find_artifact`, returning a non-discrepancy `ArtifactAudit` (`missing_entirely=False`, `location_mismatch=False`, `status_mismatch=False`, `action=action`) whether `id6` is empty or names a published record, so `audit.has_discrepancy` and `run_viewer.audit_row_is_issue(audit)` (which remains unchanged as `return audit.has_discrepancy` to preserve existing parity tests) both evaluate to `False`.
  2. Update `agent_workflows/run_viewer.py` (`StepSummary`, `load_run_summary`, `render_steps_table`, and `format_run_human`):
     - Normalize `id6 = str(item.get("id6") or "").strip()` in `load_run_summary` so JSON `"id6": null` (`37jip-mej96 R-81a`) never passes `None` into string helpers, `_find_stem_for_id6`, `discarded_by_id6`, or `audit_step_artifact`.
     - Add defaulted optional fields `stage: str | None = None` and `participant: str | None = None` on `StepSummary`, populated from `item.get("stage")` and `item.get("participant")`, with a readable non-empty `stem` fallback (such as `f"{stage}:{participant}"`) when `id6` is empty.
     - Handle `driver_id == "synth"` directly in `load_run_summary` (setting `driver_name = "Synth"` when `host_labels_for_driver_id("synth")` returns `None`, without modifying `agent_workflows/runner_shared.py`).
     - In `render_steps_table` (and `format_run_human` / `--agent` output), render `Landed` as `"n/a"` for `step.action == "dispatch"`, display `step.id6 or "-"` in the `ID` column, and display `stage` and `participant` (for example `dispatch (stage/participant)` in the `Action` column) with zero missing-artifact findings.
  - Depends on: none
  - Expected outcome: `aw runs` and `aw runs <run-id>` (human and `--agent`) list synth `run-*` directories (`driver: {"id": "synth"}`) with all `action: dispatch` rows (including `id6: null`), show `stage`, `participant`, `status`, and `id6` or `-`, show `Landed: n/a`, and report zero missing-artifact defects.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_profiles_specs_viewer.py`, run full verification, and commit path-scoped (`37jip-mej96 R-11`, `37jip-mej96 R-81b`, `37jip-mej96 R-91`).
  1. Create `tests/test_synth_profiles_specs_viewer.py` (marked `pytestmark = pytest.mark.core`) with behavioral tests proving:
     - an `agy` profile with `model: "gemini-3.8-flash-high"` and `variant: "high"` can be added via `aw agy profile add ... --variant high` and loads and resolves cleanly, invalid `agy` variant values fail with `ProfileSchemaError` on BOTH `parse_profile` and `resolve`, and an existing schema-2 `runner-profiles.json` loads unchanged;
     - `model_vocab.load()` includes `opus55high`, `gpt61solmedium`, and `gemini38flashhigh` without a repo override file;
     - `aw specs set draft <spec-id6> --from-spec <incumbent-id6>`, `aw specs set <spec-path> --status draft --from-spec <incumbent-id6>`, and `aw set draft <spec-id6> --from-spec <incumbent-id6>` record `from_spec` lineage readable via `aw show <spec-id6>`, `--from-spec -` clears it, and an unresolvable `--from-spec` exits 2 (including under `--agent`);
     - `aw specs new --title ... --set <setid> --order 9 --apply` writes order `09` in both filename and metadata log with the setid length guard, and `--order -1` / `--order 1000` exit 2 without writing;
     - a fixture `run-*` directory with `driver: {"id": "synth"}` and `queue` items carrying `action: "dispatch"`, `stage`, `participant`, `status`, and `id6: null` (plus one with a published `id6`) loads through `runner_shared.load_state` and lists cleanly in `aw runs --agent` and `aw runs <run-id>` with `Landed: n/a` and zero missing-artifact defects.
  2. Run targeted pytest (`tests/test_synth_profiles_specs_viewer.py`, `tests/test_runner_profiles.py`, `tests/test_artifact_audit.py`, `tests/test_run_viewer.py`, `tests/test_specs_verbs.py`, `tests/test_specs_set_adapter.py`, `tests/test_specs_from_backlog.py`), `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 67ras-gic15 -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py::validate_model` already uses `FLAT_MODEL_RE` for `"agy"`, `"kiro"`, and `"codex"`, so single-segment `agy` model IDs already load. `RUNNER_REGISTRY["agy"].supports_variant` is `False` today, and both `parse_profile` and `resolve` check `supports_variant` (paired by `tests/test_runner_profiles.py` `SUPPORT` rows). `agent_workflows/cli.py::p_agyp_add` does not yet expose `--variant` even though the shared profile-add handler reads `args.variant`.
- `agent_workflows/runner_profiles.py` is pure standard library with zero subprocess or network calls.
- `agent_workflows/specs.py::run_set` delegates both parser spellings to `agent_workflows/status_set.py::run_set_command(..., scoped_type="specs")`, and `status_set.py` already parses, validates against `check_engine.known_spec_ids`, and persists/clears `from_spec`; only `p_specs_set` and `p_set` in `agent_workflows/cli.py` lack `--from-spec`, and `status_set.py`'s pre-write unresolvable-spec refusal prints via `term.status` instead of `_emit_exit2`.
- `agent_workflows/cli.py::p_specs_new` already accepts `--set` and `--date`; `agent_workflows/specs.py::run_new` hardcodes `order=1` in both `build_clustered_name` and `spec_fields["order"]`.
- `agent_workflows/data/research-models.toml` ships `"gemini38flashhigh"` today, while `"opus55high"` and `"gpt61solmedium"` exist only in `.aw/config/research-models.toml`.
- `agent_workflows/run_viewer.py::audit_row_is_issue` must stay `return audit.has_discrepancy` (pinned by parity tests); `host_labels_for_driver_id` lives in `agent_workflows/runner_shared.py`, while `run_viewer.py::load_run_summary` falls back to `driver_id` when no `HostLabels` matches and currently reads `id6 = item.get("id6", "")` (yielding `None` for JSON `null`).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runner_profiles.py::RUNNER_REGISTRY`, `parse_profile`, `resolve`; `agent_workflows/cli.py::p_agyp_add`; `tests/test_runner_profiles.py` | `FLAT_MODEL_RE` already permits single-segment `agy` model IDs, while `RUNNER_REGISTRY["agy"].supports_variant` is `False` (pinned on both `"store"` and `"resolve"` routes in `tests/test_runner_profiles.py`), neither `parse_profile` nor `resolve` enforces `AGY_VARIANTS`, and `p_agyp_add` omits `--variant`. |
| F-02 | `agent_workflows/cli.py::p_specs_set`, `p_set`, `p_specs_new`; `agent_workflows/specs.py::run_set`, `run_new`; `agent_workflows/status_set.py::run_set_command` | `status_set.py` already supports `from_spec` (using `term.status` rather than `_emit_exit2` on pre-write refusal), while `p_specs_set` and `p_set` omit `--from-spec`, and `specs.run_new` hardcodes `order=1` in both filename construction and `spec_fields`. |
| F-03 | `agent_workflows/artifact_audit.py::audit_artifact`; `agent_workflows/run_viewer.py::StepSummary`, `load_run_summary`, `render_steps_table`, `audit_row_is_issue` | Queue items with `action: "dispatch"` and `id6: null` fall through `audit_artifact` as `missing_entirely=True`, `item.get("id6", "")` returns `None` for JSON `null`, `StepSummary` lacks `stage`/`participant`, and `audit_row_is_issue` must remain `return audit.has_discrepancy`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Set `supports_variant=True` with closed `AGY_VARIANTS` validation in both `parse_profile` and `resolve` (`agent_workflows/runner_profiles.py`), expose `--variant` on `aw agy profile add` (`agent_workflows/cli.py`), add starter tokens in `agent_workflows/data/research-models.toml`, and update `tests/test_runner_profiles.py`.
2. `E-02`: Add `--from-spec` to `p_specs_set` and `p_set` (`agent_workflows/cli.py`), align `_emit_exit2` refusal in `agent_workflows/status_set.py`, and add validated `--order` to `p_specs_new` and `agent_workflows/specs.py::run_new`.
3. `E-03`: Short-circuit `action == "dispatch"` as non-discrepancy in `agent_workflows/artifact_audit.py::audit_artifact` and update `agent_workflows/run_viewer.py` (`StepSummary`, `load_run_summary`, `render_steps_table`, `format_run_human`) for `driver.id == "synth"`, `id6: null`, `stage`/`participant`, and `Landed: n/a`.
4. `E-04`: Add `tests/test_synth_profiles_specs_viewer.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    E1["E-01: runner_profiles.py + cli.py (agy variant) + research-models.toml"] --> Test["E-04: test_synth_profiles_specs_viewer.py"]
    E2["E-02: cli.py + status_set.py + specs.py (--from-spec, --order)"] --> Test
    E3a["E-03a: artifact_audit.py (action==dispatch -> non-discrepancy)"] --> E3b["E-03b: run_viewer.py (synth driver, id6:null, stage/participant)"]
    E3b --> Test
```

## Deferred / out of scope (with reason)

- Updating `docs/runner-profiles.md` for `agy` variant support is assigned to sibling child `43fuv-pec81` (Order 13) alongside `docs/synth.md` and `CHANGELOG.md`.
  - Carrier: 43fuv-pec81
- Building the `agy` dispatch argv (`--model ... --effort ...`) is assigned to sibling child `99bog-fut54` (Order 07).
  - Carrier: 99bog-fut54
- Creating synth `run-*` directories and writing `state.json` `queue` entries is assigned to sibling child `38cay-zon70` (Order 05).
  - Carrier: 38cay-zon70

## Scope check

- Over-scope: none. Every declared path belongs directly to `R-11`, `R-81b`, `R-91`, or their tests.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_runner_profiles.py tests/test_artifact_audit.py tests/test_run_viewer.py tests/test_specs_verbs.py tests/test_specs_set_adapter.py tests/test_specs_from_backlog.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/artifact_audit.py agent_workflows/run_viewer.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-11`, `R-81b`, and `R-91` (spec flags) plus non-blocking recommendation `OQ-8`. Sibling child `43fuv-pec81` (Order 13) updates `docs/runner-profiles.md`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py` and `tests/test_runner_profiles.py` confirming an `agy` profile with `variant: "high"` and model `gemini-3.8-flash-high` can be created via `aw agy profile add --variant high` and loads and resolves cleanly, invalid `agy` variants are refused by both `parse_profile` and `resolve`, an existing schema-2 `runner-profiles.json` loads unchanged, and `opus55high` and `gpt61solmedium` resolve from package data (`37jip-mej96 AC-10`). Note: dispatch argv verification (`--model ... --effort high`) is proven end-to-end in sibling child `99bog-fut54`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_profiles_specs_viewer.py tests/test_runner_profiles.py -k "agy or starter_model or both_routes_honor"
    tests/test_runner_profiles.py::ModelAndFieldValidationTests::test_agy_accepts_flat_model_names_and_still_rejects_unsafe_tokens PASSED [ 16%]
    tests/test_runner_profiles.py::RegisteredRowFieldSupportTests::test_both_routes_honor_every_rows_supported_fields PASSED [ 33%]
    tests/test_runner_profiles.py::RegisteredRowFieldSupportTests::test_agy_variant_enforces_closed_vocabulary_on_both_routes PASSED [ 50%]
    tests/test_synth_profiles_specs_viewer.py::test_starter_model_tokens_in_package_data_without_repo_override PASSED [ 66%]
    tests/test_synth_profiles_specs_viewer.py::test_agy_profile_add_with_variant_and_resolve PASSED [ 83%]
    tests/test_synth_profiles_specs_viewer.py::test_agy_variant_validation_and_schema2_compat PASSED [100%]
    ======================= 6 passed, 65 deselected in 0.40s =======================

    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_runner_profiles.py
    71 passed in 2.41s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py`, `tests/test_specs_verbs.py`, and `tests/test_specs_set_adapter.py` confirming `aw specs set` (both `--status` and positional spellings) and `aw set` with `--from-spec <id6>` record `from_spec` lineage in the metadata log, `--from-spec -` clears it, an unresolvable id exits 2 (including under `--agent`), `aw specs new --set <setid> --order 9 --apply` writes order `09` in both filename and metadata log, and out-of-range `--order` exits 2 (`37jip-mej96 AC-75`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_specs_verbs.py tests/test_specs_set_adapter.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    49 passed in 4.28s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py`, `tests/test_artifact_audit.py`, and `tests/test_run_viewer.py` confirming `runner_shared.load_state` loads a synth `run-*` directory and `aw runs` and `aw runs <run-id>` (human and `--agent`) list its `action: dispatch` items (including `id6: null`) with `stage`, `participant`, `Landed: n/a`, and zero missing-artifact findings while preserving `audit_row_is_issue == audit.has_discrepancy` (`37jip-mej96 AC-100`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_artifact_audit.py tests/test_run_viewer.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    99 passed in 5.69s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 67ras-gic15`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_runner_profiles.py tests/test_artifact_audit.py tests/test_run_viewer.py tests/test_specs_verbs.py tests/test_specs_set_adapter.py tests/test_specs_from_backlog.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    215 passed in 8.26s

    $ python3 -m pytest -o addopts="" -q -n auto tests/test_model_vocab.py tests/test_agy_profile_cli.py tests/test_runner_profiles_verbs.py tests/test_specs_from_backlog.py tests/test_specs_evidence_gate_parity.py tests/test_cli_quality_gates.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    75 passed in 6.48s

    $ python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/artifact_audit.py agent_workflows/run_viewer.py
    Success: no issues found in 5 source files

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3892 passed, 1 skipped, 7 warnings in 25.83s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12520,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only
    (empty before aw commit 67ras-gic15)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `58xac-woj13` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 67ras-gic15`): `agent_workflows/runner_profiles.py`, `agent_workflows/data/research-models.toml`, `agent_workflows/specs.py`, `agent_workflows/status_set.py`, `agent_workflows/artifact_audit.py`, `agent_workflows/run_viewer.py`, `agent_workflows/cli.py`, `tests/test_runner_profiles.py`, `tests/test_synth_profiles_specs_viewer.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 67ras-gic15 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 67ras-gic15 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

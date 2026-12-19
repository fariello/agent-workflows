---
id: 67ras-gic15
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/67ras-gic15.jsonl; use `aw show 67ras-gic15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enable agy profile variants, add starter tokens, add spec from-spec and order flags, and render synth dispatches in aw runs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the remaining prerequisite host-profile, vocabulary, spec-lineage, and run-viewer gaps required by specification `37jip-mej96`: allow `variant` on Antigravity (`agy`) runner profiles without bumping the schema version, ship the starter model tokens (`opus55high` and `gpt61solmedium`) in package data, add `--from-spec` to `aw specs set` and `--order` to `aw specs new`, and teach `aw runs` to display synth dispatch queue items without flagging them as missing artifacts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner profiles (`agy` variant) and starter model tokens

- [ ] E-01 Enable `variant` on Antigravity (`agy`) profiles in `agent_workflows/runner_profiles.py` and add starter tokens to `agent_workflows/data/research-models.toml` (`37jip-mej96 R-11`).
  1. Set `supports_variant=True` on the `"agy"` row in `runner_profiles.RUNNER_REGISTRY` without changing `SCHEMA_VERSION`.
  2. Enforce the closed `agy` variant vocabulary `AGY_VARIANTS = ("low", "medium", "high", "xhigh", "max")` when validating `variant` on a profile whose canonical runner is `"agy"`, refusing unlisted values with `ProfileSchemaError`. Keep `oc` variant validation unchanged and keep `validate_model(..., runner="agy")` accepting single-segment IDs via `FLAT_MODEL_RE` (already present at HEAD; preserve and assert strict coverage for `^[a-z0-9][a-z0-9.-]*$`).
  3. Add `"opus55high"` and `"gpt61solmedium"` to the shipped package vocabulary in `agent_workflows/data/research-models.toml` (recommendation of non-blocking `OQ-8` in the merged synth specification) so clean target repositories recognize the starter roster tokens alongside `"gemini38flashhigh"`.
  4. Update the existing `agy` `supports_variant=False` assertions in `tests/test_runner_profiles.py` to reflect `supports_variant=True` while preserving `supports_agent=False` and `validate_default=True`.
  - Depends on: none
  - Expected outcome: An `agy` profile with `variant: "high"` and single-segment model `gemini-3.8-flash-high` validates and resolves cleanly without changing `SCHEMA_VERSION`, existing schema-2 and schema-3 profile stores load unchanged, and `opus55high` and `gpt61solmedium` resolve in the package model vocabulary.
  - Execution state: pending

### Task group 2: Spec owner-verb lineage and order extensions

- [ ] E-02 Add `--from-spec <id6|->` to `aw specs set` and `--order <NN>` to `aw specs new` across `agent_workflows/specs.py`, `agent_workflows/status_set.py`, and `agent_workflows/cli.py` (`37jip-mej96 R-91`).
  1. Add `--from-spec` to `p_specs_set` in `agent_workflows/cli.py` (accepting a resolvable spec id6 or `-` to clear, matching `p_ipd_set`).
  2. Wire `from_spec` persistence in both `agent_workflows/specs.py::run_set` (the `--status` spelling) and `agent_workflows/status_set.py` (the positional `<status> <selector>` spelling) so `aw specs set <status> <spec> --from-spec <incumbent-id6>` records `from_spec` lineage in the spec's metadata log and `--from-spec -` clears it, refusing an unresolvable spec id6 with exit 2.
  3. Add optional `--order` (two- or three-digit integer, default `1`) to `p_specs_new` in `agent_workflows/cli.py` and `specs.run_new` alongside the existing `--set` flag (enforcing `config.validate_setid_length_for_authoring`), so `aw synth` can create a spec directly in its Set and order when desired while retaining full compatibility with `aw group specs --rename`.
  - Depends on: E-01
  - Expected outcome: `aw specs set --from-spec <id6>` and `--from-spec -` work on both parser spellings and persist through `artifact_meta`, and `aw specs new --set <setid> --order <NN> --apply` creates a spec at the requested order with setid length validation.
  - Execution state: pending

### Task group 3: `aw runs` viewer tolerance for synth dispatch queue items

- [ ] E-03 Teach `agent_workflows/artifact_audit.py` and `agent_workflows/run_viewer.py` to display synth `action: dispatch` queue items without reporting missing artifacts (`37jip-mej96 R-81b`).
  1. Update `artifact_audit.audit_artifact` and `run_viewer.audit_step_artifact` so a queue entry with `action == "dispatch"` (and `id6 is None` or a published record id6) is classified as a non-artifact dispatch step (never `"missing"` with `"no artifact found for this step"`), and `audit_row_is_issue` does not count a finished or running dispatch step as an artifact-audit defect.
  2. Update `run_viewer.load_run_summary`, `format_run_human`, and `host_labels_for_driver_id` so a `run-*` directory whose `state.json` carries `driver: {"id": "synth"}` lists cleanly under `aw runs` and `aw runs <run-id>` (both human and `--agent` output), showing one step row per dispatch (`stage`, `participant`, `status`, and published `id6` or `-`) with zero missing-artifact findings.
  - Depends on: none
  - Expected outcome: `aw runs` and `aw runs <run-id>` list synth `run-*` directories with all dispatch items and report zero missing artifacts for `action: dispatch` rows.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_profiles_specs_viewer.py`, run full verification, and commit path-scoped (`37jip-mej96 R-11`, `37jip-mej96 R-81b`, `37jip-mej96 R-91`).
  1. Create `tests/test_synth_profiles_specs_viewer.py` (marked `pytestmark = pytest.mark.core`) with behavioral tests proving:
     - an `agy` profile with `model: "gemini-3.8-flash-high"` and `variant: "high"` loads and resolves cleanly, invalid `agy` variant values fail with `ProfileSchemaError`, and an existing schema-2 `runner-profiles.json` loads unchanged;
     - `model_vocab.load()` includes `opus55high`, `gpt61solmedium`, and `gemini38flashhigh` without a repo override file;
     - `aw specs set draft <spec-id6> --from-spec <incumbent-id6>` records `from_spec` lineage readable via `aw show <spec-id6>`, `--from-spec -` clears it, and an unresolvable `--from-spec` exits 2;
     - `aw specs new --title ... --set <setid> --order 9 --apply` writes order `09` with the setid length guard;
     - a fixture `run-*` directory with `driver: {"id": "synth"}` and `queue` items carrying `action: "dispatch"` and `id6: null` lists cleanly in `aw runs --agent` and `aw runs <run-id>` with zero missing-artifact defects.
  2. Run targeted pytest (`tests/test_synth_profiles_specs_viewer.py`, `tests/test_runner_profiles.py`, `tests/test_run_viewer*.py`, `tests/test_specs*.py`), `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 67ras-gic15 -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py` already uses `FLAT_MODEL_RE` in `validate_model` for `"agy"`, `"kiro"`, and `"codex"`, so single-segment `agy` model IDs already load; only `supports_variant=False` on `RUNNER_REGISTRY["agy"]` and the closed `agy` variant enum remain for `R-11`.
- `agent_workflows/runner_profiles.py` is pure standard library with zero subprocess or network calls.
- `agent_workflows/status_set.py` already parses `args.from_spec` for plans; extending `p_specs_set` in `cli.py`, `specs.run_set`, and `status_set.py`'s spec branch adds `--from-spec` cleanly on both spellings.
- `agent_workflows/cli.py::p_specs_new` already accepts `--set` and `--date`; only optional `--order` is missing.
- `agent_workflows/data/research-models.toml` ships `"gemini38flashhigh"` today, while `"opus55high"` and `"gpt61solmedium"` exist only in `.aw/config/research-models.toml`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `runner_profiles.py` (`RUNNER_REGISTRY`, `validate_model`) and `tests/test_runner_profiles.py` | `FLAT_MODEL_RE` already permits single-segment `agy` model IDs, while `RUNNER_REGISTRY["agy"].supports_variant` is `False` and pinned by `tests/test_runner_profiles.py`. Flipping `supports_variant=True` and updating that test fulfills `R-11`. |
| F-02 | `cli.py::p_specs_set` and `specs.py::run_set` | `aw specs set` exposes `--from-backlog` and `--graduated-to`, but not `--from-spec`, even though `artifact_meta.REGISTRY["spec"]` already defines the `from_spec` lineage field. |
| F-03 | `run_viewer.audit_step_artifact` and `artifact_audit.audit_artifact` | Queue items with `action: "dispatch"` and `id6: null` fall into the artifact-lookup path and report `missing: no artifact found for this step`, confirming `37jip-mej96` validation V-05. |

## Proposed changes (ordered, validatable)

1. `E-01`: Set `supports_variant=True` with closed `agy` variant values in `runner_profiles.py`, add starter tokens in `data/research-models.toml`, and update `tests/test_runner_profiles.py`.
2. `E-02`: Add `--from-spec` to `aw specs set` (`cli.py`, `specs.py`, `status_set.py`) and optional `--order` to `aw specs new`.
3. `E-03`: Exempt `action == "dispatch"` queue items from missing-artifact errors in `artifact_audit.py` and `run_viewer.py`, and render `driver.id == "synth"` runs cleanly.
4. `E-04`: Add `tests/test_synth_profiles_specs_viewer.py`, run full verification, and commit path-scoped.

```mermaid
flowchart LR
    RP["runner_profiles.py: agy supports_variant=True"] --> Test["test_synth_profiles_specs_viewer.py"]
    MV["data/research-models.toml: opus55high and gpt61solmedium"] --> Test
    SP["specs.py, status_set.py, cli.py: --from-spec and --order"] --> Test
    RV["artifact_audit.py and run_viewer.py: action=dispatch support"] --> Test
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

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_profiles_specs_viewer.py tests/test_runner_profiles.py` (`V-01`, `V-04`).
- `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/artifact_audit.py agent_workflows/run_viewer.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-11`, `R-81b`, and `R-91` (spec flags) plus non-blocking recommendation `OQ-8`. Sibling child `43fuv-pec81` (Order 13) updates `docs/runner-profiles.md`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py` and `tests/test_runner_profiles.py` confirming an `agy` profile with `variant: "high"` and model `gemini-3.8-flash-high` loads and resolves cleanly, invalid `agy` variants are refused, an existing schema-2 `runner-profiles.json` loads unchanged, and `opus55high` and `gpt61solmedium` resolve from package data (`37jip-mej96 AC-10`). Note: dispatch argv verification (`--model ... --effort high`) is additionally proven end-to-end in sibling child `99bog-fut54`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py` confirming `aw specs set ... --from-spec <id6>` records `from_spec` lineage in the metadata log, `--from-spec -` clears it, an unresolvable id exits 2, and `aw specs new --set <setid> --order 9 --apply` writes order `09` (`37jip-mej96 AC-75`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_profiles_specs_viewer.py` confirming `runner_shared.load_state` loads a synth `run-*` directory and `aw runs` and `aw runs <run-id>` list its `action: dispatch` items with zero missing-artifact findings (`37jip-mej96 AC-100`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 67ras-gic15`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `58xac-woj13` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 67ras-gic15`): `agent_workflows/runner_profiles.py`, `agent_workflows/data/research-models.toml`, `agent_workflows/specs.py`, `agent_workflows/status_set.py`, `agent_workflows/artifact_audit.py`, `agent_workflows/run_viewer.py`, `agent_workflows/cli.py`, `tests/test_runner_profiles.py`, `tests/test_synth_profiles_specs_viewer.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 67ras-gic15 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 67ras-gic15 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

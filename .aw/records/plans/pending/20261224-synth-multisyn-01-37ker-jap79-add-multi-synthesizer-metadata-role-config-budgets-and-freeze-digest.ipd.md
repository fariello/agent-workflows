---
id: 37ker-jap79
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/37ker-jap79.jsonl; use `aw show 37ker-jap79`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add multi-synthesizer metadata role, config, budgets, and freeze digest

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the foundational metadata, configuration, budget planning, and freeze-digest contracts required for multi-synthesizer selection (`--synthesizers a,b`) in `aw synth`, graduating the first slice of backlog item `12sej-sef30`.
This plan registers the `alternative-synthesis` research `run_role` in `agent_workflows/artifact_meta.py`, replaces the release-1 `deferred-feature` refusal in `agent_workflows/synth_config.py` with validated `--synthesizers`, `--selection-mode`, and `select` stage-role resolution, updates dispatch (`Q`/`W`/`M`) and two-digit Set order (`NN`) planning in `agent_workflows/synth_budget.py`, and binds multi-synthesizer fields into canonical freeze digests in `agent_workflows/synth_freeze.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata role, config resolution, budget planning, and freeze digest

- [x] E-01 Register `alternative-synthesis` in `agent_workflows/artifact_meta.py::_SYNTH_RUN_ROLE_VALUES` so tracked research records produced by alternative synthesizers validate cleanly under `agent_workflows/artifact_meta.py::validate_event` and remain distinct from `candidate` and `imported-candidate` records (preventing `--from-run --reuse generate|refine` from ever reusing a synthesis as a candidate under `37jip-mej96` `R-44`).
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::validate_event` accepts `run_role: "alternative-synthesis"` on `research` records while still rejecting unknown `run_role` strings, leaving `candidate` and `imported-candidate` filtering intact (verified for reuse in `E-04` / `V-04`).
  - Execution state: performed

- [x] E-02 Replace the `deferred-feature` refusal in `agent_workflows/synth_config.py::resolve_synth_config` with multi-synthesizer configuration and role resolution:
  1. Add `"select"` to `agent_workflows/synth_config.py::STAGE_ROLES` so `--role select=<label>` and roster `roles.select` validate through `agent_workflows/synth_config.py::validate_stage_role_name` and `agent_workflows/synth_config.py::parse_role_overrides`; define `ALLOWED_SELECTION_MODES: Tuple[str, ...] = ("auto", "human")`; and add `"synthesizers"` and `"selection_mode"` to `agent_workflows/synth_config.py::ALLOWED_FROZEN_CONFIG_KEYS`.
  2. Add `parse_synthesizers(synthesizers)` (returning `()` when `synthesizers is None`; accepting a comma-separated string or sequence of strings; exiting 2 `invalid-synthesizers` on empty non-`None` input, invalid participant labels against `PARTICIPANT_LABEL_RE`, duplicates, or fewer than 2 labels, pointing single-label callers to `--role synthesize=<label>`). In `resolve_synth_config`, enforce multi-synthesizer validation in this exact fail-closed order so every refusal code is reachable:
     (a) `parse_synthesizers` syntax, count `>= 2`, and uniqueness (`invalid-synthesizers`);
     (b) mutual exclusion between active `synthesizers` and explicit `--role synthesize=<label>` (`conflicting-synthesizer-flags`; a saved preferences roster's `roles.synthesize` is superseded and becomes `None`, whereas a frozen config containing both `synthesizers` and `roles.synthesize` is refused with `conflicting-synthesizer-flags`);
     (c) mutual exclusion between resolved `selection_mode == "human"` and explicit `--role select=<label>` (`conflicting-selection-flags`; a roster or frozen-config `roles.select` is ignored with `select=None` when CLI overrides `--selection-mode human` or `--gates each`);
     (d) at least 2 synthesis sources (`N >= 2` or `N == 1` with hidden incumbent; else exit 2 `synthesizers-requires-multiple-sources`);
     (e) every label present in the active post-`--only` roster (else exit 2 `invalid-synthesizers`).
  3. Add `selection_mode: Optional[str] = None` to `agent_workflows/synth_config.py::resolve_synth_config` (refusing invalid values with exit 2 `invalid-selection-mode`), resolve `synthesizers` (`flag > config > ()`) and `selection_mode` (`flag > config > "auto"`) with `value_sources` entries, extend `agent_workflows/synth_config.py::ResolvedStageRoles` with `select: Optional[str] = None` (including `"select"` in `ResolvedStageRoles.to_dict`), and extend `agent_workflows/synth_config.py::ResolvedSynthConfig` with `synthesizers: Tuple[str, ...] = ()` and `selection_mode: str = "auto"` (including `"synthesizers"` and `"selection_mode"` in `ResolvedSynthConfig.to_dict`).
  4. Extend `agent_workflows/synth_config.py::resolve_stage_roles` with backward-compatible keyword defaults (`synthesizers: Sequence[str] = ()`, `selection_mode: str = "auto"`, `gates: str = "exceptions"`). When `len(synthesizers) >= 2`: set `synthesize` to `None` (multi-synthesizer mode), resolve `select` when `selection_mode == "auto"` and `gates != "each"` (priority: explicit `--role select=<label>`, then roster/config `roles.select`, then first active participant not in `synthesizers`; if every active participant is in `synthesizers` and no explicit/roster `select` role is given, leave `select=None` so execution pauses for maintainer `aw synth decide`), record `sources["roles.select"]`, and leave `select=None` when `selection_mode == "human"` or `gates == "each"`. Default `synth-refine` to the first active participant not in `synthesizers` (or `labels[0]` if all are synthesizers).
  5. Round-trip `synthesizers`, `selection_mode`, and `roles.select` cleanly in `agent_workflows/synth_config.py::export_frozen_config` (omitting `synthesizers`, `selection_mode`, and `roles.select` when `resolved.synthesizers` is empty so single-synthesizer exports remain backward-compatible) and `agent_workflows/synth_config.py::load_frozen_config` (validating `synthesizers`, `selection_mode`, and rejecting frozen configs that set both `synthesizers` and `roles.synthesize`).
  - Depends on: none
  - Expected outcome: `resolve_synth_config` resolves multi-synthesizer runs and selector roles deterministically across CLI flags, saved rosters, and `--config` exports, enforces all five reachable fail-closed error codes (`invalid-synthesizers`, `conflicting-synthesizer-flags`, `synthesizers-requires-multiple-sources`, `invalid-selection-mode`, `conflicting-selection-flags`), preserves single-synthesizer resolution unchanged, and round-trips frozen configs through `export_frozen_config` and `load_frozen_config`.
  - Execution state: performed

- [x] E-03 Update multi-synthesizer dispatch arithmetic, two-digit Set order (`NN`) capacity, unsplit selector packet handling, and plan preview formatting in `agent_workflows/synth_budget.py`:
  1. Extend `agent_workflows/synth_budget.py::_compute_q_w_m`, `compute_dispatch_plan`, and `DispatchPlan` (including `DispatchPlan.to_dict`) with `synthesizer_count: int = 1` and `selector_dispatch: bool = False`. Validate `synthesizer_count` fail-closed (`invalid-cap` for bool, `< 1`, `> MAX_PARTICIPANTS`, or `> participant_count` when `synthesizer_count >= 2`). When `synthesis` is true and `synthesizer_count >= 2`, count `synth_q = synthesizer_count + (1 if selector_dispatch else 0)` and `synth_m = synth_q`; when `synthesizer_count <= 1`, preserve existing `Q`, `W`, and `M` formulas unchanged. Propagate `synthesizer_count` and `selector_dispatch` into the `quick-as-costly` thorough baseline `_compute_q_w_m` call inside `compute_dispatch_plan`.
  2. Extend `agent_workflows/synth_budget.py::max_records_for_run` and `check_nn_capacity` with `synthesizer_count: int = 1` (validating `synthesizer_count` fail-closed with `invalid-cap`). When `participant_count >= 2` and `synthesizer_count >= 2`, compute `6 * participant_count + 7 + 3 * synthesizer_count + 3` (accounting for `K` alternative syntheses, selector assessment, and up to two synthesis redos under `R-44`); when `synthesizer_count <= 1`, preserve `6 * participant_count + 7` (or `10` / `3` for `N == 1`). Also add `"select-synthesis"` alongside `"synthesize"` and `"verify"` in `agent_workflows/synth_budget.py::plan_participant_packet` so blind selector packets are never split (`37jip-mej96` `R-54`).
  3. Pass `synthesizer_count` (and `selector_dispatch` for `compute_dispatch_plan`) from `agent_workflows/synth_budget.py::build_synth_plan` into both `compute_dispatch_plan` and `check_nn_capacity` (reading `resolved_config.synthesizers` and `resolved_config.roles.select`), and render the resolved synthesizer labels and selector mode (`<label> (blind selector)` or `human (aw synth decide)`) in `agent_workflows/synth_budget.py::format_plan_preview` when `len(cfg.synthesizers) >= 2`.
  - Depends on: E-02
  - Expected outcome: `compute_dispatch_plan`, `check_nn_capacity`, `plan_participant_packet`, `build_synth_plan`, and `format_plan_preview` compute accurate `Q`/`W`/`M` (including `quick-as-costly` comparison) and `NN` bounds for `K >= 2` synthesizers, keep `select-synthesis` unsplit, refuse invalid `synthesizer_count` (`invalid-cap`), ceilings below `M` (`ceiling-below-minimum`), and Set capacities above `NN 99` (`nn-exhausted`), and leave single-synthesizer numbers unchanged.
  - Execution state: performed

- [x] E-04 Update `agent_workflows/synth_freeze.py::_canonicalize_config_for_digest` so multi-synthesizer runs bind `synthesizers` (ordered list), `selection_mode`, and `roles.select` into the canonical config and request digests whenever `synthesizers` is non-empty (leaving single-synthesizer digests byte-identical to prior runs and preserving `export_frozen_config` -> `--config` digest identity under `37jip-mej96` `AC-59`), and verify `agent_workflows/synth_freeze.py::_copy_reused_candidates` excludes `run_role == "alternative-synthesis"` records during `--from-run --reuse generate|refine`.
  - Depends on: E-01, E-02
  - Expected outcome: Changing `--synthesizers` (including order), `--selection-mode`, or `--role select` produces a distinct `compute_config_digest` / `request_digest` (enforcing `request-id-conflict` and `config-changed`), replaying a frozen multi-synthesizer export via `--config` produces the exact same digest, single-synthesizer digests remain byte-identical, and `--from-run --reuse generate|refine` never copies `alternative-synthesis` records as candidates.
  - Execution state: performed

- [x] E-05 Add and update behavioral unit tests in `tests/test_synth_metastore_amendment.py`, `tests/test_synth_config.py`, `tests/test_synth_budget_and_planning.py`, `tests/test_synth_freeze_and_reuse.py`, and update the superseded release-1 `deferred-feature` assertion in `tests/test_synth_cli_and_protocol.py` (where `aw synth spec --with opus=... --synthesizers opus,sol` has only one participant and no hidden incumbent, so it now fails closed with `synthesizers-requires-multiple-sources`) so the repository merge gate stays green.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted test files and bare `python3 -m pytest` pass with zero failures and zero mypy errors across the modified modules.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::_SYNTH_RUN_ROLE_VALUES` defines the closed `run_role` enum validated by `agent_workflows/artifact_meta.py::validate_event` and mirrored into `REGISTRY["research"]["run_role"]`.
- `agent_workflows/synth_config.py::STAGE_ROLES` currently allows `("synthesize", "verify", "refine", "synth-refine")`; `resolve_synth_config` currently raises `SynthConfigError("deferred-feature", ...)` whenever `synthesizers` is non-empty.
- `agent_workflows/synth_budget.py::_compute_q_w_m` and `max_records_for_run` define the exact arithmetic verified by `37jip-mej96` `AC-2` and `AC-51`; additive defaults (`synthesizer_count=1`, `selector_dispatch=False`) keep all single-synthesizer results unchanged.
- `agent_workflows/synth_freeze.py::_canonicalize_config_for_digest` drives both `request_digest` (`--request-id` idempotency) and `config_digest` (`resume` drift detection).
- `tests/test_synth_cli_and_protocol.py` invokes `aw synth spec brief.md --with opus=opus-high:opus55high --synthesizers opus,sol --agent` which calls `synth_engine.run_start` -> `synth_config.resolve_synth_config`; removing the `deferred-feature` refusal in `synth_config.py` turns that single-participant call (`N == 1`, no hidden incumbent) into `synthesizers-requires-multiple-sources`, so that single assertion must be updated in this child to keep the merge gate green before Child `20pox-cox59` expands CLI coverage.

```mermaid
flowchart TD
    In["Inputs: --synthesizers, --selection-mode, --role select, roster, gates"] --> Parse{"Valid >= 2 unique labels and no flag conflict?"}
    Parse -->|No| Err["Refuse exit 2 (invalid-synthesizers, conflicting-synthesizer-flags, or conflicting-selection-flags)"]
    Parse -->|Yes| Src{"Sources >= 2?"}
    Src -->|No| Err2["Refuse exit 2 (synthesizers-requires-multiple-sources)"]
    Src -->|Yes| Roster{"All synthesizer labels in active roster?"}
    Roster -->|No| Err3["Refuse exit 2 (invalid-synthesizers)"]
    Roster -->|Yes| Mode{"selection_mode == human or gates == each?"}
    Mode -->|Yes| Hum["roles.select = None (maintainer aw synth decide)"]
    Mode -->|No| Role{"Explicit or roster roles.select set?"}
    Role -->|Yes| AutoExp["roles.select = configured participant"]
    Role -->|No| NonSyn{"Any active participant outside synthesizers?"}
    NonSyn -->|Yes| AutoDef["roles.select = first non-synthesizer participant"]
    NonSyn -->|No| Hum
    AutoExp --> Plan["Compute Q/W/M (+K+1), NN bound (+3K+3), canonical digest"]
    AutoDef --> Plan
    Hum --> Plan2["Compute Q/W/M (+K), NN bound (+3K+3), canonical digest"]
```

## Findings

- Existing `agent_workflows/synth_freeze.py::_copy_reused_candidates` filters strictly on `rec.get("run_role") in ("candidate", "imported-candidate")`, so introducing a dedicated `alternative-synthesis` `run_role` guarantees structural separation from candidates without ad-hoc filename heuristics.
- Existing `agent_workflows/synth_freeze.py::_canonicalize_config_for_digest` omits `synthesizers`, `selection_mode`, and `roles.select`; binding them conditionally when `synthesizers` is non-empty prevents `request-id` collisions and silent config drift while preserving single-synthesizer digest stability.

## Proposed changes (ordered, validatable)

1. Extend `agent_workflows/artifact_meta.py::_SYNTH_RUN_ROLE_VALUES` with `"alternative-synthesis"` (`E-01`).
2. Add multi-synthesizer and selector role resolution plus frozen-config round-trip in `agent_workflows/synth_config.py` (`E-02`).
3. Extend `Q`/`W`/`M`, `NN` capacity, `build_synth_plan`, and `format_plan_preview` in `agent_workflows/synth_budget.py` (`E-03`).
4. Bind multi-synthesizer fields into canonical digests and verify reuse exclusion in `agent_workflows/synth_freeze.py` (`E-04`).
5. Add and update unit tests across the five test files and run pytest and mypy (`E-05`).

## Deferred / out of scope (with reason)

- Selector prompt template (`select-synthesis.v1.md`), `outcome.json`/`run.json` schema extensions, and `synth_templates.py`/`synth_outcome.py` validation belong to sibling child `38sey-cez63`.
  - Carrier: 38sey-cez63
- Parallel alternative synthesis execution, blind selector dispatch, candidate-level matrix attachment, engine state-machine integration, `aw synth decide <run> selection`, and finalization provenance belong to child `71cer-pic18`.
  - Carrier: 71cer-pic18
- CLI parser option `--selection-mode`, `--synthesizers` help text updates, `synth_cli.py` import forwarding, documentation updates, and E2E tests belong to child `20pox-cox59`.
  - Carrier: 20pox-cox59

## Scope check

- Over-scope: none. Scoped to 4 production modules (`artifact_meta.py`, `synth_config.py`, `synth_budget.py`, `synth_freeze.py`) and 5 test files directly verifying those modules and keeping the merge gate green.
- Under-scope: none for this slice. All runtime execution, template/schema, and CLI/doc work is carried by `38sey-cez63`, `71cer-pic18`, and `20pox-cox59`.

## Required tests / validation

- `python3 -m pytest -o addopts="" tests/test_synth_metastore_amendment.py tests/test_synth_config.py tests/test_synth_budget_and_planning.py tests/test_synth_freeze_and_reuse.py tests/test_synth_cli_and_protocol.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/synth_config.py agent_workflows/synth_budget.py agent_workflows/synth_freeze.py`
- Bare `python3 -m pytest` (core merge gate)

## Spec / documentation sync

Documentation updates for `docs/synth.md` and `.aw/records/research/README.md` are deferred to child `20pox-cox59` after the full feature lands end-to-end.

## Open questions

No open questions. Every error code, role resolution precedence rule, dispatch formula, `NN` bound, and digest binding rule is specified in `E-01` through `E-04`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_metastore_amendment.py` output confirming `artifact_meta.validate_event` accepts `run_role: "alternative-synthesis"` on `research` records while still rejecting invalid `run_role` values.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_metastore_amendment.py` output (exit 0, `--randomly-seed=382209074`): `collected 33 items`, `tests/test_synth_metastore_amendment.py ................................ [ 96%] . [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `33 passed in 1.00s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_config.py` output confirming `resolve_synth_config` accepts `--synthesizers a,b`, resolves `roles.select` across `auto` (explicit `--role select`, roster `roles.select`, non-synthesizer default, all-synthesizer human fallback) and `human` / `--gates each`, supersedes saved roster `roles.synthesize` cleanly while refusing `invalid-synthesizers` (empty, single label, duplicate, invalid label, unknown/post-`--only` label), `conflicting-synthesizer-flags`, `synthesizers-requires-multiple-sources`, `invalid-selection-mode`, and `conflicting-selection-flags` with exit 2, and round-trips `synthesizers`, `selection_mode`, and `roles.select` through `export_frozen_config`, `load_frozen_config`, and `resolve_synth_config(..., config_file=...)` with CLI override precedence.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_config.py` output (exit 0, `--randomly-seed=1340462045`): `collected 23 items`, `tests/test_synth_config.py ....................... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `23 passed in 0.50s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_budget_and_planning.py` output confirming `compute_dispatch_plan` computes `Q`, `W`, `M`, and `quick-as-costly` baseline with `K` syntheses plus optional selector dispatch (and unchanged single-synthesizer arithmetic), refuses invalid `synthesizer_count` with `invalid-cap`, `check_nn_capacity` and `build_synth_plan` enforce `6*N + 7 + 3*K + 3` for `K >= 2`, `plan_participant_packet` keeps `select-synthesis` unsplit, and `format_plan_preview` renders the synthesizer list and selector assignment.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_budget_and_planning.py` output (exit 0, `--randomly-seed=3943880205`): `collected 8 items`, `tests/test_synth_budget_and_planning.py ........ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `8 passed in 0.35s`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` output confirming `compute_config_digest` changes when `synthesizers` (including order), `selection_mode`, or `roles.select` changes, matches identically across `export_frozen_config` -> `load_frozen_config` -> `resolve_synth_config` (`AC-59`), stays byte-identical for single-synthesizer configs, and `_copy_reused_candidates` excludes `run_role == "alternative-synthesis"` records under `--from-run --reuse generate|refine`.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_freeze_and_reuse.py` output (exit 0, `--randomly-seed=1394559021`): `collected 8 items`, `tests/test_synth_freeze_and_reuse.py ........ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `8 passed in 3.87s`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output from `python3 -m pytest -o addopts="" tests/test_synth_cli_and_protocol.py`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/synth_config.py agent_workflows/synth_budget.py agent_workflows/synth_freeze.py`, and bare `python3 -m pytest` (including the `N passed` summary line).
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_cli_and_protocol.py` output (exit 0, `--randomly-seed=3635614881`): `collected 8 items`, `tests/test_synth_cli_and_protocol.py ........ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `8 passed in 3.12s`. Actual `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/synth_config.py agent_workflows/synth_budget.py agent_workflows/synth_freeze.py` output (exit 0): `Success: no issues found in 4 source files`. Actual bare `python3 -m pytest` output (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3881 passed, 1 skipped, 7 warnings in 26.44s`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none open.
2. Scope fence: restrict edits to the declared `Scope-Paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/synth_config.py`, `agent_workflows/synth_budget.py`, `agent_workflows/synth_freeze.py`, and the five listed test files). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: run every command listed in `V-01` through `V-05` and paste actual runner output; never claim un-run tests passed.
4. Commits: commit only this plan's changed files path-scoped through `aw commit 37ker-jap79 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Lifecycle transition: every completed plan must transition to `executed` through `aw ipd finalize 37ker-jap79 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `executed/`). When invoked by a runner that handles finalization (for example with `--no-self-finalize`), leave finalization to the runner as instructed by the run prompt; otherwise run `aw ipd finalize` on completion.

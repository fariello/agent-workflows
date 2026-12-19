---
id: 28quq-num96
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/28quq-num96.jsonl; use `aw show 28quq-num96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth configuration, rosters, capabilities, policy ceilings, and token and dispatch planner

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_config.py` and `agent_workflows/synth_budget.py` to own user-local synth preferences, project policy ceilings, runner-profile resolution, capability and catalog verdicts, frozen-config export and import, dispatch worst-case arithmetic, token-budget discovery and heuristic estimation, NN capacity planning, filename-length checks, and `--gates each` preview calculations for `aw synth`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-local synth preferences, project policy, and precedence resolution

- [ ] E-01 Create `agent_workflows/synth_config.py` with schema-1 synth preferences storage, project policy parsing, and value-source precedence resolution (`37jip-mej96 R-14`, `37jip-mej96 R-15`, `37jip-mej96 R-17`, `37jip-mej96 R-18`, `37jip-mej96 R-19`, `37jip-mej96 R-19a`, `37jip-mej96 R-99`, `37jip-mej96 R-121`).
  1. Resolve the user-local preferences path as `config.config_dir() / "synth-preferences.json"`, reading and writing it atomically (temp file plus `os.replace`) and never reading preferences from the repository tree. Enforce `schema_version == 1`, refuse any unknown newer `schema_version` with exit 2 without modifying the file, and refuse unknown keys and credential/launch-override keys matching `runner_profiles.FORBIDDEN_PROFILE_KEYS`.
  2. Keep stage roles (`synthesize`, `verify`, `refine`, `synth-refine`) strictly inside the synth preferences file (never mutating `runner-profiles.json`'s `roles` map), and refuse `--role generate=<label>` with exit 2.
  3. Validate rosters (1 to 12 participants, unique labels matching `[a-z][a-z0-9]{0,11}`, `model` token validated via `research_contract.normalize_model`, stage roles referencing roster labels, optional per-participant `budget` object). Compute `model-diversity: <distinct model ids> of <participants>` when two participants share a profile.
  4. Parse tracked project policy from `.aw/config/project.json` under the `synth` key (`max_participants`, `max_dispatches_ceiling`, `allowed_providers`, `template_dir`, and profile-name-only `roster_templates`). Refuse inline model IDs or credentials in project policy, refuse resolved values exceeding a ceiling (`policy-ceiling`) naming the policy key, and enforce `allowed_providers` (prefix before `/` for `provider/model`, or `"google"` for single-segment `agy` IDs, refusing with `provider-not-allowed`).
  5. Implement exact resolution precedence (`flag` > `roster:<name>` / `--with` > `user-defaults` > `modes.<mode>` > `project` > `builtin`), refusing `--roster` and `--with` together, refusing missing default roster when neither `--with` nor `--config` is passed (`no-roster-configured`, naming `aw synth config init --apply` and `--with`), supporting `defaults.gates` (`exceptions|each`), and implementing `--config <file>` frozen-config loading (ignoring the synth preferences file while letting explicit flags override exported values with source `flag`).
  6. Implement `config init`, `config show`, `config set <key> <value>` (dotted paths and shorthand `defaults.` keys with schema type coercion), `config unset <key>`, `config roster set`, and `config roster rm`. In `config init`, propose an OpenCode profile for `openai/gpt-6.1-sol` (variant `medium`) when present in the OpenCode catalog (explicitly labelled as a proposal, never a silent substitute for Codex), and set editable starting hints `task_size: small` and `max_input_tokens: 60000` for any `agy` participant whose token starts with `gemini38flash`.
  - Depends on: none
  - Expected outcome: `synth_config.py` validates, resolves, exports, and persists user preferences and project policy with full value-source provenance and fail-closed refusals.
  - Execution state: pending

### Task group 2: Runner profile resolution, capabilities, catalog checks, and deferred-feature refusals

- [ ] E-02 Add runner-profile resolution, ACE capability verdicts, catalog discovery, and release-1 refusals to `agent_workflows/synth_config.py` (`37jip-mej96 R-10`, `37jip-mej96 R-12`, `37jip-mej96 R-13`, `37jip-mej96 R-16`, `37jip-mej96 R-45`, `37jip-mej96 R-73`).
  1. Resolve each participant's profile exclusively via `runner_profiles.resolve`, recording `ResolvedLaunch` with provenance and refusing missing profiles with `profile-unresolved`.
  2. Refuse any participant whose resolved runner is not `"oc"` or `"agy"` with `ace-unsupported` and a message naming the release-1 deferral and the `--prepare-only` plus `aw synth import --returns` route.
  3. Refuse `--synthesizers` in release 1 with exit 2 `deferred-feature` naming `R-45`.
  4. Validate every participant's declared model token with `research_contract.normalize_model`, refusing unrecognized tokens at preview with `token-unknown` and the hint `aw research add-model <token> --apply`, and never deriving a token from a model ID.
  5. Probe the discoverable model catalog (`opencode models` for `oc`, `agy models` for `agy`) and `host_capability_registry` verdicts for `read_only`: mark absent models `catalog-missing` (refusing `--apply` unless `--allow-uncataloged <label>` names that participant), mark `agy` effort `requested-unconfirmable`, warn `effort-ambiguous` when an `agy` model ID embeds an effort suffix that disagrees with `variant`, and record isolation labels (`enforced` for `oc`, `instruction-only` for `agy`).
  - Depends on: E-01
  - Expected outcome: Preview builds a deterministic capability and isolation table for every participant, refuses unsupported ACEs, unknown tokens, uncataloged models (unless allowed), and `--synthesizers`, and never substitutes models or ACEs.
  - Execution state: pending

### Task group 3: Token budgets, context discovery, dispatch arithmetic, NN bounds, and gate preview

- [ ] E-03 Create `agent_workflows/synth_budget.py` with participant budgets, OpenCode limit discovery, heuristic packet estimation, dispatch arithmetic, NN bounds, filename-length guard, and `--gates each` preview (`37jip-mej96 R-38`, `37jip-mej96 R-38a`, `37jip-mej96 R-50`, `37jip-mej96 R-51`, `37jip-mej96 R-55`, `37jip-mej96 R-56`, `37jip-mej96 R-93`, `37jip-mej96 R-96a`, `37jip-mej96 R-122`).
  1. Resolve each participant budget (`max_input_tokens`, `max_output_tokens`, `reserve_fraction` default `0.5` in `[0.1, 0.9]`, `task_size` in `small|normal|large`) with precedence `--budget` flag > roster entry > discovery > fallback (`32000`/`8000` labelled `fallback`), recording the source of every field.
  2. Discover OpenCode limits by parsing `opencode models --verbose` (`limit.input`, else `limit.context - limit.output`, and `limit.output`), refusing any configured value exceeding a discovered limit. Use fallback `32000`/`8000` for `agy`.
  3. Estimate packet tokens as `ceil(bytes / 4)` labelled `heuristic`, where `bytes = prompt_bytes + inline_bytes + read_factor * repo_files_bytes` (default `read_factor = 0.25`). Report `fits = estimate <= max_input_tokens * (1 - reserve_fraction)` and decide unit splitting per `R-52`/`R-56` (keep unsplit whenever the packet fits and either `task_size != "small"` or obligation count is at most 12; never split synthesis or verify).
  4. Compute exact dispatch arithmetic `Q`, `W = Q * (1 + b)`, `effective_ceiling = min(W, max_dispatches)`, and minimum `M` for both spec and research runs across `quick` and `thorough` modes. Refuse with exit 2 `ceiling-below-minimum` (printing `M` and the ceiling) when `M > effective_ceiling`. Emit warning `quick-as-costly` when explicit `quick` caps yield `W >= W_thorough` for the same roster.
  5. Compute the NN upper bound (`6*N + 7` for `N >= 2`, `3` for `N == 1` without incumbent, `6` or `10` with incumbent, minus reused candidates), check `highest_existing_nn + max_records <= 99`, and refuse with exit 2 `nn-exhausted` when exceeded.
  6. Compute maximum derived filenames across brief, candidate, assessment, matrix, and working document slugs and refuse any filename exceeding 240 bytes with exit 2 `filename-too-long` naming a shorter `--slug` as remedy, never truncating silently.
  7. When `--gates each` is selected, compute and return the planned `stage-gate` checkpoints and the document roles/slots each gate waits on so preview prints the exact number of pauses before `--apply`.
  - Depends on: E-02
  - Expected outcome: `synth_budget.py` computes exact dispatch bounds, heuristic token fits, discovered vs fallback limits, NN capacity, 240-byte filename guards, and `--gates each` pause previews deterministically.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py`, run full verification, and commit path-scoped (`37jip-mej96 R-10`, `37jip-mej96 R-12`, `37jip-mej96 R-13`, `37jip-mej96 R-14`, `37jip-mej96 R-15`, `37jip-mej96 R-16`, `37jip-mej96 R-17`, `37jip-mej96 R-18`, `37jip-mej96 R-19`, `37jip-mej96 R-19a`, `37jip-mej96 R-38`, `37jip-mej96 R-38a`, `37jip-mej96 R-45`, `37jip-mej96 R-50`, `37jip-mej96 R-51`, `37jip-mej96 R-55`, `37jip-mej96 R-56`, `37jip-mej96 R-73`, `37jip-mej96 R-93`, `37jip-mej96 R-96a`, `37jip-mej96 R-99`, `37jip-mej96 R-121`, `37jip-mej96 R-122`).
  1. Create `tests/test_synth_config.py` (marked `pytestmark = pytest.mark.core`) proving:
     - missing preferences file without `--with` exits 2 `no-roster-configured` with the `aw synth config init --apply` hint, while `--with` succeeds without the file;
     - nonexistent profile exits 2 `profile-unresolved`, uncataloged model is refused unless `--allow-uncataloged <label>`, `codex` runner is refused with `ace-unsupported` naming `import --returns`, unknown model token is refused with `aw research add-model` hint, and `--synthesizers a,b` exits 2 `deferred-feature` naming `R-45`;
     - `agy` effort reports `requested-unconfirmable`, mismatched effort suffix + variant warns `effort-ambiguous`, `runner-profiles.json` `roles` map is never modified, and `--role generate=x` exits 2;
     - `config set` writes only the user file, `schema_version: 2` is refused without modification, project policy `max_participants: 2` refuses 3 participants naming the key, `allowed_providers` enforces both `provider/model` and single-segment `agy -> google`, and `--config <file>` reproduces every resolved setting including budgets while letting flags override with source `flag`.
  2. Create `tests/test_synth_budget_and_planning.py` (marked `pytestmark = pytest.mark.core`) proving:
     - 3-participant thorough spec preview calculates `Q=29, W=87, ceiling=40, M=6` and prints providers and isolation labels without writing any files;
     - `M > ceiling` (`N=3`, `--max-dispatches 5`) refuses with `ceiling-below-minimum` naming `6` and `5`;
     - fallback `32000/8000 (fallback)` when limits are undiscoverable, OpenCode `--verbose` discovery parsing, `--budget gem:task_size=small` source `flag`, heuristic packet estimate, and unsplit behavior for <=12 obligations fitting budget;
     - NN bound check (`highest=70`: refuses `N=4` with `nn-exhausted` since `70+31=101>99`, accepts `N=3` since `70+25=95`);
     - filename >240 bytes exits 2 `filename-too-long` naming a shorter `--slug`;
     - `--gates each` preview lists the two stage-gate checkpoints and documents waited on.
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 28quq-num96 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::config_dir()` resolves the shared XDG user configuration directory used by `runner_profiles.store_path()`.
- `agent_workflows/runner_profiles.py` exports `RUNNER_REGISTRY`, `FORBIDDEN_PROFILE_KEYS`, `resolve`, and `ResolvedLaunch`.
- `agent_workflows/config.py::validate_setid_length_for_authoring` enforces the 14-character warning and 24-character hard refusal for setids.
- `agent_workflows/host_capability_registry.py` supplies per-host capability verdicts for action classes including `read_only`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `runner_profiles.RUNNER_REGISTRY` | `RUNNER_REGISTRY` now contains `oc`, `agy`, `kiro`, and `codex`. A `codex` profile loads cleanly from `runner-profiles.json`, so `synth_config.py` refuses it directly with `ace-unsupported` per `R-12` and `AC-11`. |
| F-02 | `config.config_dir()` and `runner_profiles.store_path()` | Placing `synth-preferences.json` next to `runner-profiles.json` reuses the single XDG convention and keeps model IDs out of tracked repository files (`R-17`). |
| F-03 | `37jip-mej96` Section 3.4 | Separating `synth_config.py` (schema, policy, resolution, capabilities) from `synth_budget.py` (discovery, heuristic tokens, `Q/W/M`, NN bounds, 240-byte guard) keeps each module concise and independently testable. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_config.py` for user preferences, project policy, precedence resolution, and `config` subcommands.
2. `E-02`: Add profile resolution, catalog and capability probing, and release-1 refusals (`ace-unsupported`, `token-unknown`, `deferred-feature`).
3. `E-03`: Create `agent_workflows/synth_budget.py` for OpenCode limit discovery, fallback budgets, heuristic token estimation, `Q/W/M` arithmetic, NN bounds, 240-byte filename checks, and `--gates each` preview.
4. `E-04`: Add `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    In["Flags + --config + --roster/--with"] --> Load["Load user synth-preferences.json and project.json synth policy"]
    Load --> Prec["Resolve precedence: flag > roster > defaults > mode > project > builtin"]
    Prec --> Policy{"Within policy ceilings and allowed_providers?"}
    Policy -->|No| RefuseP["Exit 2: policy-ceiling or provider-not-allowed"]
    Policy -->|Yes| Prof["Resolve profiles via runner_profiles.resolve"]
    Prof --> Cap{"Runner in oc/agy, token known, model cataloged?"}
    Cap -->|No| RefuseC["Exit 2: ace-unsupported / token-unknown / catalog-missing"]
    Cap -->|Yes| Plan["Compute budgets, Q/W/M, NN bound, 240B guard, gate preview"]
    Plan --> CheckM{"M <= ceiling and NN <= 99?"}
    CheckM -->|No| RefuseM["Exit 2: ceiling-below-minimum or nn-exhausted"]
    CheckM -->|Yes| Out["ResolvedSynthPlan (preview or freeze input)"]
```

## Deferred / out of scope (with reason)

- Writing frozen runs, event logs, and `--request-id` idempotency is assigned to sibling child `38cay-zon70` (Order 05).
  - Carrier: 38cay-zon70
- Wiring `aw synth config ...` and preview formatting onto the CLI parser is assigned to sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only two new modules and their two dedicated test files are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_config.py tests/test_synth_budget_and_planning.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_config.py agent_workflows/synth_budget.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` configuration, capability, and planning requirements (`R-10`, `R-12` to `R-19a`, `R-38`, `R-38a`, `R-45`, `R-50`, `R-51`, `R-55`, `R-56`, `R-73`, `R-93`, `R-96a`, `R-99`, `R-121`, `R-122`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_config.py` proving: (a) missing preferences file without `--with` exits 2 `no-roster-configured` with the init hint while `--with` succeeds (`37jip-mej96 AC-9b`); (b) `config set` writes only the user file and `schema_version: 2` is refused byte-identically (`37jip-mej96 AC-14`); (c) project policy `max_participants: 2` refuses 3 participants naming the key (`37jip-mej96 AC-15`); and (d) `runner-profiles.json` `roles` map is untouched and `--role generate=x` exits 2 (`37jip-mej96 AC-60`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_config.py` proving: (a) nonexistent profile fails at preview and uncataloged model is refused unless `--allow-uncataloged <label>` (`37jip-mej96 AC-9`); (b) a `codex` participant is refused with `ace-unsupported` naming the deferral and `import --returns` (`37jip-mej96 AC-11`); (c) `agy` effort is `requested-unconfirmable` and mismatched effort suffix plus variant warns `effort-ambiguous` (`37jip-mej96 AC-13`); (d) unknown model token is refused with `aw research add-model` hint (`37jip-mej96 AC-42`); and (e) `--synthesizers a,b` exits 2 `deferred-feature` naming `R-45` (`37jip-mej96 AC-64`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_budget_and_planning.py` proving: (a) 3-participant thorough preview computes `Q=29, W=87, ceiling=40, M=6`, prints providers and isolation labels, and writes nothing (`37jip-mej96 AC-2`); (b) `M=6 > ceiling=5` exits 2 `ceiling-below-minimum` showing `6` and `5` (`37jip-mej96 AC-95`); (c) fallback `32000/8000 (fallback)` when undiscoverable (`37jip-mej96 AC-35`), `--budget` source `flag` and heuristic estimate (`37jip-mej96 AC-66`), and <=12 fitting obligations stay unsplit (`37jip-mej96 AC-67`); (d) Set at NN 70 refuses `N=4` with `nn-exhausted` and accepts `N=3` (`37jip-mej96 AC-51`); and (e) filename >240 bytes exits 2 `filename-too-long` naming a shorter slug (`37jip-mej96 AC-98`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_config.py tests/test_synth_budget_and_planning.py`, `python3 -m mypy agent_workflows/synth_config.py agent_workflows/synth_budget.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 28quq-num96`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `58xac-woj13` and `67ras-gic15` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 28quq-num96`): `agent_workflows/synth_config.py`, `agent_workflows/synth_budget.py`, `tests/test_synth_config.py`, `tests/test_synth_budget_and_planning.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 28quq-num96 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 28quq-num96 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

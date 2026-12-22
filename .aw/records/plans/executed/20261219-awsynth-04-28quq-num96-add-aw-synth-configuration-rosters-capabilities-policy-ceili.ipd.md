---
id: 28quq-num96
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28quq-num96.jsonl; use `aw show 28quq-num96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth configuration, rosters, capabilities, policy ceilings, and token and dispatch planner

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_config.py` and `agent_workflows/synth_budget.py` to own user-local synth preferences, project policy ceilings, runner-profile resolution, Agent Coding Environment (ACE) capability and catalog verdicts, frozen-config export and import, dispatch worst-case arithmetic, token-budget discovery and heuristic estimation, two-digit Set order (`NN`) capacity planning, filename-length checks, and `--gates each` preview calculations for `aw synth`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-local synth preferences, project policy, and precedence resolution

- [x] E-01 Create `agent_workflows/synth_config.py` with schema-1 synth preferences storage, project policy parsing, and value-source precedence resolution (`37jip-mej96 R-14`, `37jip-mej96 R-15`, `37jip-mej96 R-17`, `37jip-mej96 R-18`, `37jip-mej96 R-19`, `37jip-mej96 R-19a`, `37jip-mej96 R-99`, `37jip-mej96 R-121`).
  1. Resolve the user-local preferences path as `config.config_dir() / "synth-preferences.json"`, reading and writing it atomically (`tempfile.mkstemp` beside the target, `flush`, `os.fsync`, `os.replace`, matching `agent_workflows/runner_profiles.py::save`) and never reading preferences from the repository tree. Enforce `schema_version == 1`, refuse any unknown newer `schema_version` on both load and save with exit 2 without modifying the file, and refuse unknown keys and credential/launch-override keys matching `agent_workflows/runner_profiles.py::FORBIDDEN_PROFILE_KEYS`.
  2. Keep stage roles (`synthesize`, `verify`, `refine`, `synth-refine`) strictly inside the synth preferences file (never mutating `runner-profiles.json`'s `roles` map), refuse `--role generate=<label>` with exit 2, and resolve default stage roles per `37jip-mej96` Section 5.3 (`synthesize`: configured `roles.synthesize` else first participant when `sources >= 2`; `synth-refine`: configured `roles.synth-refine` else first participant that is not the synthesizer, or the sole participant when `N == 1`; `verify`: configured `roles.verify` else the `synth-refine` participant in `thorough` mode; `refine`: cross-review rotation `(i + 1) mod N` in `thorough` with `N >= 2` unless `--review self` or `--role refine=<label>`).
  3. Validate rosters (1 to 12 participants, unique labels matching `[a-z][a-z0-9]{0,11}`, `model` token validated via `agent_workflows/research_contract.py::normalize_model(token, repo_root=repo_root)` requiring BOTH `res.ok` and `res.recognized`, refusing `res.value == "reconciliation"` and any ACE in `agent_workflows/artifact_naming.py::ACES`, stage roles referencing roster labels, optional per-participant `budget` object). Validate `--only <label>[,<label>...]` against the resolved roster (refusing unknown labels or empty subsets with exit 2 and recomputing default stage roles over the subset while refusing an explicit `--role` naming a dropped label). Compute `model-diversity: <distinct model ids> of <participants>` when two participants share a profile.
  4. Parse tracked project policy from `agent_workflows/project_context.py::project_config_dir(repo_root) / "project.json"` under the `synth` key (closed allowlist: `max_participants`, `max_dispatches_ceiling`, `allowed_providers`, `template_dir`, and profile-name-only `roster_templates`). Refuse unknown keys, `FORBIDDEN_PROFILE_KEYS`, inline model IDs (any `provider/model` string or `model_id`/`runner`/`variant`/`agent` key in `roster_templates`), and any `template_dir` that is absolute or resolves outside `repo_root`. Apply ceilings post-resolution: refuse resolved `len(participants) > max_participants` or `max_dispatches > max_dispatches_ceiling` with exit 2 `policy-ceiling` naming the policy key, and enforce `allowed_providers` (prefix before `/` for `provider/model`, or `"google"` for single-segment `agy` IDs, refusing with `provider-not-allowed` naming the policy key).
  5. Implement exact resolution precedence (`flag` > `roster:<name>` / `--with` > `user-defaults` > `modes.<mode>` > `project` > `builtin`), refusing `--roster` and `--with` together, refusing missing default roster when neither `--with` nor `--config` is passed (`no-roster-configured`, naming `aw synth config init --apply` and `--with`), supporting `defaults.gates` (`exceptions|each`), `defaults.mode`, `defaults.commit`, `defaults.concurrency`, `defaults.allow_reduced`, and `modes.<mode>` overrides (`refine_cap`, `synth_refine_cap`, `max_dispatches`, `retry_budget`, `review`). Implement frozen-config export (`export_frozen_config`) and `--config <file>` loading (never reading `synth-preferences.json`, reproducing every resolved value including participant budgets and `allow_reduced` with source `config`, letting explicit flags override with source `flag`, and still enforcing project policy ceilings and profile resolution).
  6. Implement preview-by-default (`apply: bool = False`) operations for `config init`, `config show`, `config set <key> <value>` (dotted paths and shorthand `defaults.` keys with schema type coercion and referential-integrity refusal on dangling roster names), `config unset <key>`, `config roster set` (`--participant`, `--role`, `--default`), and `config roster rm` (clearing `defaults.roster` if the removed roster was the default so the file stays valid). In `config init`, propose an OpenCode profile for `openai/gpt-6.1-sol` (variant `medium`) when present in the OpenCode catalog (explicitly labelled as a proposal, never a silent substitute for Codex and never mutating `runner-profiles.json`), and set editable starting hints `task_size: small` and `max_input_tokens: 60000` for any `agy` participant whose token starts with `gemini38flash`.
  - Depends on: none
  - Expected outcome: `synth_config.py` validates, resolves, exports, and persists user preferences and project policy with full value-source provenance and fail-closed refusals.
  - Execution state: performed

### Task group 2: Runner profile resolution, capabilities, catalog checks, and deferred-feature refusals

- [x] E-02 Add runner-profile resolution, ACE capability verdicts, catalog discovery, and release-1 refusals to `agent_workflows/synth_config.py` (`37jip-mej96 R-10`, `37jip-mej96 R-12`, `37jip-mej96 R-13`, `37jip-mej96 R-16`, `37jip-mej96 R-45`, `37jip-mej96 R-73`, `37jip-mej96 R-80`).
  1. Resolve each participant's profile exclusively via `agent_workflows/runner_profiles.py::resolve`, recording `ResolvedLaunch` with provenance and refusing missing, invalid, or model-less (`model is None`) profiles with exit 2 `profile-unresolved`.
  2. Refuse any participant whose resolved runner is not `"oc"` or `"agy"` (including `"codex"` and `"kiro"`) with exit 2 `ace-unsupported` and a message naming the release-1 deferral and the `--prepare-only` plus `aw synth import --returns` route.
  3. Refuse `--synthesizers` in release 1 with exit 2 `deferred-feature` naming `R-45`.
  4. Validate every participant's declared model token with `agent_workflows/research_contract.py::normalize_model(token, repo_root=repo_root)`, requiring both `res.ok` and `res.recognized` (because `normalize_model` returns `ok=True, recognized=False` for well-formed unknown tokens), refusing unrecognized or malformed tokens at preview with exit 2 `token-unknown` and the hint `aw research add-model <token> --apply`, refusing `"reconciliation"` and members of `artifact_naming.ACES`, and refusing missing `:<token>` in `--with` rather than deriving a token from a model ID.
  5. Probe the discoverable model catalog through an injectable seam (reusing `agent_workflows/oc_models.py::discover_models` for `oc` and `agy models` parsed with `oc_models.strip_ansi` for `agy`, always `shell=False` and read-only without `--refresh`) and check host `read_only` verdicts through an injectable seam defaulting to `agent_workflows/host_sandbox_profile.py::detect_host_capabilities(host)` + `check_action_capabilities(ACTION_READ_ONLY, caps, host=host)` mapped via `{"oc": "opencode", "agy": "antigravity"}`. Record per-participant capability rows (`ok`/`confirmable`, `requested-unconfirmable` for `agy` effort, `catalog-missing` refusing `--apply` unless `--allow-uncataloged <label>` names that participant, `refused` when `read_only` is unsatisfied or runner unsupported), emit warning `effort-ambiguous` when an `agy` model ID ends with `-{low|medium|high|xhigh|max}` that disagrees with `variant` (recording both values as requested), and record all `R-80` preview fields (`worktree_isolation: "enforced"`, `out_of_worktree_access: "denied"` for `oc` vs `"not-controlled"` for `agy`, `isolation: "enforced"` for `oc` vs `"instruction-only"` for `agy`, `write_confinement: "detected (tracked paths and inputs only)"`, `network: "not-controlled"`, and `provider`).
  - Depends on: E-01
  - Expected outcome: Preview builds a deterministic capability and isolation table for every participant, refuses unsupported ACEs, unknown tokens, uncataloged models (unless allowed), and `--synthesizers`, and never substitutes models or ACEs.
  - Execution state: performed

### Task group 3: Token budgets, context discovery, dispatch arithmetic, NN bounds, and gate preview

- [x] E-03 Create `agent_workflows/synth_budget.py` with participant budgets, OpenCode limit discovery, heuristic packet estimation, dispatch arithmetic, `NN` bounds, filename-length guard, and `--gates each` preview (`37jip-mej96 R-38`, `37jip-mej96 R-38a`, `37jip-mej96 R-50`, `37jip-mej96 R-51`, `37jip-mej96 R-55`, `37jip-mej96 R-56`, `37jip-mej96 R-93`, `37jip-mej96 R-96a`, `37jip-mej96 R-122`).
  1. Resolve each participant budget (`max_input_tokens`, `max_output_tokens`, `reserve_fraction` default `0.5` in `[0.1, 0.9]`, `task_size` in `small|normal|large`) with precedence `--budget` flag (`flag`) > roster entry (`roster`) > discovery (`discovered`) > fallback (`32000`/`8000` labelled `fallback`), recording the source of every field and refusing out-of-range or non-positive values with exit 2.
  2. Discover OpenCode limits through an injectable subprocess seam running `["opencode", "models", "--verbose"]` (`shell=False`, bounded timeout, ANSI stripped via `oc_models.strip_ansi`, never passing `--refresh`), parsing the `provider/model` header-plus-JSON-block output format (`14tek-feh52` V-14, as well as JSON list/dict fixtures) to extract `limit.input` (else `limit.context - limit.output` when positive) and `limit.output`. Refuse with exit 2 any configured `max_input_tokens` or `max_output_tokens` exceeding a discovered limit. Fall back to `32000`/`8000` labelled `fallback` when OpenCode limits are undiscoverable or malformed and for every `agy` participant.
  3. Estimate packet tokens as `ceil(bytes / 4)` labelled `heuristic`, where `bytes = prompt_bytes + inline_bytes + read_factor * repo_files_bytes` (default `read_factor = 0.25`). Report `fits = estimate <= max_input_tokens * (1 - reserve_fraction)` and decide unit splitting per `37jip-mej96 R-52`/`R-56` (keep unsplit whenever the packet fits and either `task_size != "small"` or obligation count is at most 12; never split synthesis or verify).
  4. Validate cap bounds (`refine_cap` in `0..10`, `synth_refine_cap` in `0..10`, `max_dispatches` in `1..200`, `retry_budget` in `0..10`, `concurrency` in `1..8`) and compute exact dispatch arithmetic from `37jip-mej96` Section 3.4:
     - `synthesis = (N >= 2) or (N == 1 and has_hidden_incumbent)`
     - `Q = sum(u_i) + sum(2 if split_i else 0) + (N * r * 2 if N >= 2 else 0) + (1 if synthesis else 0) + 2 * s + (1 if verify else 0) + ((2 if N >= 2 else 1) if research else 0)`
     - `W = Q * (1 + b)` and `effective_ceiling = min(W, max_dispatches)`
     - `M = sum(u_i) + sum(1 if split_i else 0) + (1 if synthesis else 0) + (1 if s > 0 else 0) + (1 if verify else 0) + ((2 if N >= 2 else 1) if research else 0)`
     Refuse with exit 2 `ceiling-below-minimum` (printing `M` and `effective_ceiling`) when `M > effective_ceiling`. Emit warning `quick-as-costly` when explicit `quick` caps yield `W >= W_thorough` for the same roster.
  5. Compute the `NN` upper bound (`6*N + 7` for `N >= 2`; `3` for `N == 1` without incumbent; `10` worst-case for `N == 1` with incumbent; never subtracting `reused_candidates` because reused candidates receive new `id6`s and NNs under `R-25b` and replace generated candidates 1-for-1). Accept an empty Set (`highest_existing_nn is None`, starting at `00`) when `max_records <= 100`; for an existing Set (scanning highest `NN` across both research and specs trees), check `highest_existing_nn + max_records <= 99` and refuse with exit 2 `nn-exhausted` when exceeded.
  6. Compute maximum UTF-8 byte length across all derived filenames (`brief` `.research-prompt.md` and `.research-prompt.data` companion, `candidate` `.<ace>.<model>.source-draft.md`, `candidate assessment` `-review.<ace>.<model>.assessment.md`, `synthesis assessment` `-synth-review.<ace>.<model>.assessment.md`, `matrix` `-matrix.reconciliation.reconciliation-report.md`, and working document `.spec.md` or `.reconciliation.findings.md` / `.<ace>.<model>.findings.md`, using the worst-case 11-byte mnemonic artifact ID width) and refuse any filename exceeding 240 bytes with exit 2 `filename-too-long` naming a shorter `--slug` as remedy, never truncating silently.
  7. Compute planned `stage-gate` checkpoints: under `--gates exceptions`, return 0 gates; under `--gates each`, return 2 gates when synthesis runs (`before-synthesize` waiting on the `N` candidate participant slots, and `before-finalize` waiting on the working document slot) or 1 gate (`before-finalize`) when synthesis is skipped (`N == 1` without incumbent), so preview prints the exact number of pauses and awaited document slots before `--apply`.
  - Depends on: E-02
  - Expected outcome: `synth_budget.py` computes exact dispatch bounds, heuristic token fits, discovered vs fallback limits, `NN` capacity, 240-byte filename guards, and `--gates each` pause previews deterministically.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py`, run full verification, and commit path-scoped (`37jip-mej96 R-10`, `37jip-mej96 R-12`, `37jip-mej96 R-13`, `37jip-mej96 R-14`, `37jip-mej96 R-15`, `37jip-mej96 R-16`, `37jip-mej96 R-17`, `37jip-mej96 R-18`, `37jip-mej96 R-19`, `37jip-mej96 R-19a`, `37jip-mej96 R-38`, `37jip-mej96 R-38a`, `37jip-mej96 R-45`, `37jip-mej96 R-50`, `37jip-mej96 R-51`, `37jip-mej96 R-55`, `37jip-mej96 R-56`, `37jip-mej96 R-73`, `37jip-mej96 R-80`, `37jip-mej96 R-93`, `37jip-mej96 R-96a`, `37jip-mej96 R-99`, `37jip-mej96 R-121`, `37jip-mej96 R-122`).
  1. Create `tests/test_synth_config.py` (marked `pytestmark = pytest.mark.core`) proving:
     - missing preferences file without `--with` exits 2 `no-roster-configured` with the `aw synth config init --apply` hint, while `--with` succeeds without the file;
     - nonexistent or model-less profile exits 2 `profile-unresolved`, uncataloged model is refused unless `--allow-uncataloged <label>`, `codex` runner is refused with `ace-unsupported` naming `import --returns`, unknown well-formed model token (and `"reconciliation"` / ACE token) is refused with `token-unknown` and `aw research add-model <token> --apply` hint, and `--synthesizers a,b` exits 2 `deferred-feature` naming `R-45`;
     - `agy` effort reports `requested-unconfirmable`, mismatched effort suffix + variant warns `effort-ambiguous` while matching suffix + variant does not, `R-80` preview fields report `isolation` (`enforced` vs `instruction-only`), `write_confinement`, `network: not-controlled`, and `provider`, an unsatisfied `host_sandbox_profile` `read_only` verdict produces `refused`, `runner-profiles.json` `roles` map is never modified, and `--role generate=x` exits 2;
     - `config set` previews by default and with `apply=True` writes only the user file, `schema_version: 2` is refused without modification, `config roster rm` clears `defaults.roster` if default, project policy loaded via `project_context.project_config_dir` enforces `max_participants: 2`, `max_dispatches_ceiling`, `template_dir` repo containment, and `allowed_providers` (both `provider/model` and single-segment `agy -> google`), `model-diversity: 1 of 2` is computed for shared profiles, and `--config <file>` ignores `synth-preferences.json` and reproduces every resolved setting including budgets while letting flags override with source `flag`.
  2. Create `tests/test_synth_budget_and_planning.py` (marked `pytestmark = pytest.mark.core`) proving:
     - 3-participant thorough spec preview calculates `Q=29, W=87, ceiling=40, M=6` (and quick spec `N=3` gives `Q=6, W=18, ceiling=12, M=5`; quick spec `N=1` gives `Q=3, W=9, ceiling=9, M=2`; thorough research `N=3` gives `Q=31, W=93, ceiling=40, M=8`) and emits `quick-as-costly` when explicit quick caps reach `W >= W_thorough`, without writing any files;
     - `M > ceiling` (`N=3`, `--max-dispatches 5`) refuses with `ceiling-below-minimum` naming `6` and `5`;
     - fallback `32000/8000 (fallback)` when limits are undiscoverable, OpenCode `--verbose` header+JSON discovery parsing (including `limit.input` and `limit.context - limit.output` fallback) and over-limit configured budget refusal, `--budget gem:task_size=small` source `flag`, heuristic packet estimate, and unsplit behavior for <=12 obligations fitting budget;
     - `NN` bound check (`highest=70`: refuses `N=4` with `nn-exhausted` since `70+31=101>99`, accepts `N=3` since `70+25=95`, does NOT subtract `reused_candidates`, and accepts empty Set `highest=None`);
     - derived filename >240 UTF-8 bytes (accounting for 11-byte mnemonic IDs and longest `-matrix.reconciliation.reconciliation-report.md` / `-synth-review` / `.data` names) exits 2 `filename-too-long` naming a shorter `--slug`;
     - `--gates each` preview lists 2 stage-gate checkpoints (`before-synthesize` waiting on the 3 candidates and `before-finalize` waiting on the working document) for `N=3`, 1 gate for `N=1` without incumbent, and 0 gates for `--gates exceptions`.
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 28quq-num96 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::config_dir` resolves the shared XDG Base Directory (XDG) user configuration directory used by `agent_workflows/runner_profiles.py::store_path` (honoring `AW_CONFIG_DIR`, `XDG_CONFIG_HOME`, then `~/.config/agent-workflows`).
- `agent_workflows/project_context.py::project_config_dir` resolves the active `project.json` directory across repository, linked worktree, companion, and home storage backends, and `agent_workflows/project_schema.py::parse_portable_policy` preserves unknown top-level keys (such as `"synth"`) in `unknown_fields` during round-trips.
- `agent_workflows/runner_profiles.py` exports `RUNNER_REGISTRY`, `FORBIDDEN_PROFILE_KEYS`, `resolve`, `ResolvedLaunch`, `save` (atomic temp-file + `fsync` + `os.replace` with `schema_version` guard), and (after prerequisite `67ras-gic15`) `AGY_VARIANTS` with `agy` `supports_variant=True`.
- `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `check_action_capabilities(ACTION_READ_ONLY, caps, host=host)` supply the `aw host capabilities` per-host verdicts for action class `read_only`, expecting host names `"opencode"` and `"antigravity"` (not `host_capability_registry.py`).
- `agent_workflows/oc_models.py::discover_models` and `strip_ansi` provide the read-only `opencode models` catalog probe (injectable `runner`, `shell=False`, `FORBIDDEN_CATALOG_FLAGS` guard against `--refresh`).
- `agent_workflows/research_contract.py::normalize_model(token, repo_root=repo_root)` returns `ok=True, recognized=False` for well-formed unknown tokens and `ok=True, recognized=True` for `"reconciliation"`, so synth token validation must require both `res.ok` and `res.recognized` and exclude `"reconciliation"` and `agent_workflows/artifact_naming.py::ACES`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` | `RUNNER_REGISTRY` now contains `oc`, `agy`, `kiro`, and `codex`. A `codex` or `kiro` profile loads cleanly from `runner-profiles.json`, so `synth_config.py` refuses it directly with `ace-unsupported` per `37jip-mej96 R-12` and `AC-11`. |
| F-02 | `agent_workflows/config.py::config_dir`, `agent_workflows/runner_profiles.py::store_path`, and `agent_workflows/project_context.py::project_config_dir` | Placing `synth-preferences.json` next to `runner-profiles.json` reuses the single XDG convention (`R-17`), while reading project policy via `project_config_dir(repo_root) / "project.json"` works across repository, companion, and home backends (`AC-105`). |
| F-03 | `agent_workflows/host_sandbox_profile.py::check_action_capabilities` and `agent_workflows/research_contract.py::normalize_model` | `read_only` action verdicts live in `host_sandbox_profile.py` (expecting `"opencode"`/`"antigravity"`), and `normalize_model` returns `ok=True, recognized=False` for well-formed unrecognized tokens; handling both directly prevents silent validation gaps. |
| F-04 | `37jip-mej96` Sections 3.4 and 6.9 | Separating `synth_config.py` (schema, policy, resolution, capabilities) from `synth_budget.py` (discovery, heuristic tokens, `Q`/`W`/`M`, `NN` bounds without subtracting reused candidates, 240-byte guard, gate previews) keeps each module concise and independently testable. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_config.py` for user preferences, project policy, precedence resolution, frozen-config export/import, and preview-by-default `config` subcommands.
2. `E-02`: Add profile resolution, catalog and `host_sandbox_profile` capability probing, `R-80` isolation metadata, and release-1 refusals (`ace-unsupported`, `token-unknown`, `deferred-feature`).
3. `E-03`: Create `agent_workflows/synth_budget.py` for OpenCode `--verbose` limit discovery, fallback budgets, heuristic token estimation, `Q`/`W`/`M` arithmetic, `NN` bounds, 240-byte filename checks, and `--gates each` preview.
4. `E-04`: Add `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    In["Flags + --config + --roster/--with"] --> CfgMode{"--config given?"}
    CfgMode -->|Yes| LoadFrozen["Load frozen config file (skip synth-preferences.json) + project.json policy"]
    CfgMode -->|No| LoadUser["Load user synth-preferences.json + project.json synth policy"]
    LoadFrozen --> Prec["Resolve precedence: flag > config/roster > defaults > mode > project > builtin"]
    LoadUser --> Prec
    Prec --> Policy{"Within policy ceilings and allowed_providers?"}
    Policy -->|No| RefuseP["Exit 2: policy-ceiling or provider-not-allowed"]
    Policy -->|Yes| Prof["Resolve profiles via runner_profiles.resolve"]
    Prof --> Cap{"Runner in oc/agy, token recognized, model cataloged, read_only ok?"}
    Cap -->|No| RefuseC["Exit 2: ace-unsupported / token-unknown / catalog-missing / refused"]
    Cap -->|Yes| Plan["Compute budgets, Q/W/M, NN bound, 240B guard, gate preview"]
    Plan --> CheckM{"M <= ceiling, NN <= 99, filename <= 240B?"}
    CheckM -->|No| RefuseM["Exit 2: ceiling-below-minimum / nn-exhausted / filename-too-long"]
    CheckM -->|Yes| Out["ResolvedSynthPlan (preview or freeze input)"]
```

## Deferred / out of scope (with reason)

- Writing frozen runs, event logs, and `--request-id` idempotency is assigned to sibling child `38cay-zon70` (Order 05).
  - Carrier: 38cay-zon70
- Wiring `aw synth config ...` and preview formatting onto the Command-Line Interface (CLI) parser is assigned to sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only two new modules and their two dedicated test files are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_config.py tests/test_synth_budget_and_planning.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_config.py agent_workflows/synth_budget.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` configuration, capability, isolation-preview, and planning requirements (`R-10`, `R-12` to `R-19a`, `R-38`, `R-38a`, `R-45`, `R-50`, `R-51`, `R-55`, `R-56`, `R-73`, `R-80` preview table, `R-93`, `R-96a`, `R-99`, `R-121`, `R-122`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_config.py` proving: (a) missing preferences file without `--with` exits 2 `no-roster-configured` with the init hint while `--with` succeeds (`37jip-mej96 AC-9b`); (b) `config set` previews by default, writes only the user file under `apply=True`, and refuses `schema_version: 2` byte-identically (`37jip-mej96 AC-14`); (c) project policy loaded via `project_context.project_config_dir` refuses `max_participants: 2` with 3 participants naming the key, enforces `allowed_providers` (including `agy -> google`), and rejects `template_dir` escaping `repo_root` (`37jip-mej96 AC-15`); (d) `runner-profiles.json` `roles` map is untouched and `--role generate=x` exits 2 (`37jip-mej96 AC-60`); and (e) `--config <file>` ignores `synth-preferences.json`, preserves budgets, and lets explicit flags override with source `flag` (`37jip-mej96 R-19a`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_config.py
    PASSED tests/test_synth_config.py::test_missing_prefs_without_with_refuses_no_roster_configured_and_with_succeeds
    PASSED tests/test_synth_config.py::test_config_set_previews_writes_user_file_and_refuses_newer_schema
    PASSED tests/test_synth_config.py::test_config_roster_rm_clears_default_and_forbids_forbidden_keys
    PASSED tests/test_synth_config.py::test_config_init_proposes_sol_and_sets_gemini38flash_hints_without_mutating_profiles
    PASSED tests/test_synth_config.py::test_project_policy_enforces_ceilings_allowed_providers_and_template_dir
    PASSED tests/test_synth_config.py::test_runner_profiles_roles_untouched_and_role_generate_refused
    PASSED tests/test_synth_config.py::test_frozen_config_ignores_prefs_preserves_budgets_and_allows_flag_override
    PASSED tests/test_synth_config.py::test_model_diversity_computed_for_shared_profile
    PASSED tests/test_synth_config.py::test_precedence_rotation_roster_bounds_config_show_and_kiro_refusal
    ============================== 22 passed in 2.44s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_config.py` proving: (a) nonexistent or model-less profile fails at preview with `profile-unresolved` and uncataloged model is refused unless `--allow-uncataloged <label>` (`37jip-mej96 AC-9`); (b) a `codex` participant is refused with `ace-unsupported` naming the deferral and `import --returns` (`37jip-mej96 AC-11`); (c) `agy` effort is `requested-unconfirmable`, mismatched effort suffix plus variant warns `effort-ambiguous` while matching suffix plus variant does not (`37jip-mej96 AC-13`), and `R-80` preview fields report `isolation` (`enforced` vs `instruction-only`), `write_confinement`, `network: not-controlled`, `provider`, and `host_sandbox_profile` `read_only` refusal handling (`37jip-mej96 AC-72`); (d) unknown well-formed model token (and `"reconciliation"` / ACE tokens) is refused with `token-unknown` and `aw research add-model <token> --apply` hint (`37jip-mej96 AC-42`); and (e) `--synthesizers a,b` exits 2 `deferred-feature` naming `R-45` (`37jip-mej96 AC-64`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_config.py
    PASSED tests/test_synth_config.py::test_profile_unresolved_and_catalog_missing_behavior
    PASSED tests/test_synth_config.py::test_codex_participant_refused_with_ace_unsupported
    PASSED tests/test_synth_config.py::test_agy_effort_warnings_r80_fields_and_read_only_refusal
    PASSED tests/test_synth_config.py::test_agy_catalog_probe_uses_shell_false_and_strips_ansi
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[brandnewmodel99]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[reconciliation]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[opencode]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[agy]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[codex]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[claude]
    PASSED tests/test_synth_config.py::test_unknown_reconciliation_or_ace_model_token_refused[BAD_TOKEN!]
    PASSED tests/test_synth_config.py::test_with_missing_token_refused_without_deriving
    PASSED tests/test_synth_config.py::test_synthesizers_flag_refused_as_deferred_feature_r45
    ============================== 22 passed in 2.44s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_budget_and_planning.py` proving: (a) 3-participant thorough preview computes `Q=29, W=87, ceiling=40, M=6` (plus quick/research examples and `quick-as-costly` warning), prints providers and isolation labels, and writes nothing (`37jip-mej96 AC-2`); (b) `M=6 > ceiling=5` exits 2 `ceiling-below-minimum` showing `6` and `5` (`37jip-mej96 AC-95`); (c) fallback `32000/8000 (fallback)` when undiscoverable (`37jip-mej96 AC-35`), OpenCode `--verbose` limit discovery and over-limit configured budget refusal, `--budget` source `flag` and heuristic estimate (`37jip-mej96 AC-66`), and <=12 fitting obligations stay unsplit (`37jip-mej96 AC-67`); (d) Set at `NN` 70 refuses `N=4` with `nn-exhausted` and accepts `N=3` without subtracting reused candidates (`37jip-mej96 AC-51`); (e) derived filename >240 UTF-8 bytes exits 2 `filename-too-long` naming a shorter slug (`37jip-mej96 AC-98`); and (f) `--gates each` preview lists 2 gates for `N=3`, 1 gate for solo without incumbent, and 0 gates for `--gates exceptions` (`37jip-mej96 AC-102`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_budget_and_planning.py
    PASSED tests/test_synth_budget_and_planning.py::test_dispatch_arithmetic_worked_examples_and_preview_writes_nothing
    PASSED tests/test_synth_budget_and_planning.py::test_ceiling_below_minimum_refuses_showing_m_and_ceiling
    PASSED tests/test_synth_budget_and_planning.py::test_opencode_verbose_discovery_fallback_over_limit_and_heuristic_splitting
    PASSED tests/test_synth_budget_and_planning.py::test_nn_capacity_check_refuses_n4_accepts_n3_and_never_subtracts_reused
    PASSED tests/test_synth_budget_and_planning.py::test_derived_filename_over_240_bytes_refused_naming_shorter_slug
    PASSED tests/test_synth_budget_and_planning.py::test_stage_gate_preview_counts_and_awaited_slots
    PASSED tests/test_synth_budget_and_planning.py::test_cap_bounds_budget_bounds_and_companion_excluded_from_nn_scan
    ============================== 7 passed in 2.13s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_config.py tests/test_synth_budget_and_planning.py`, `python3 -m mypy agent_workflows/synth_config.py agent_workflows/synth_budget.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 28quq-num96`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_config.py tests/test_synth_budget_and_planning.py
    29 passed in 1.81s

    $ python3 -m mypy agent_workflows/synth_config.py agent_workflows/synth_budget.py
    Success: no issues found in 2 source files

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3921 passed, 1 skipped, 7 warnings in 26.14s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12521,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only
    (empty index before path-scoped `aw commit 28quq-num96 -- agent_workflows/synth_config.py agent_workflows/synth_budget.py tests/test_synth_config.py tests/test_synth_budget_and_planning.py .aw/records/plans/pending/20261219-awsynth-04-28quq-num96-add-aw-synth-configuration-rosters-capabilities-policy-ceili.ipd.md`)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `58xac-woj13` and `67ras-gic15` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 28quq-num96`): `agent_workflows/synth_config.py`, `agent_workflows/synth_budget.py`, `tests/test_synth_config.py`, `tests/test_synth_budget_and_planning.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 28quq-num96 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 28quq-num96 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
subject: 28quq-num96
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/28quq-num96.jsonl; use `aw show 28quq-num96`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 28quq-num96

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `Step 0`, `F-03`, `E-04`, `V-02` | Pointed `read_only` capability checks at `host_capability_registry`, omitted runner-to-host mapping and injectable test seams, omitted model-less profile refusal, and omitted `R-80` preview fields | Directed `read_only` checks to `host_sandbox_profile.detect_host_capabilities` + `check_action_capabilities(ACTION_READ_ONLY, ...)` via `{"oc": "opencode", "agy": "antigravity"}`, reused `oc_models.discover_models`/`strip_ansi` behind injectable seams, refused model-less profiles with `profile-unresolved`, defined `AGY_VARIANTS` suffix matching for `effort-ambiguous`, and listed all `R-80` preview fields | `host_capability_registry.py` has no `read_only` verdict; `aw host capabilities` uses `host_sandbox_profile.py` with `"opencode"`/`"antigravity"` (`PR-001`) |
| `E-01` item 3, `E-02` item 4, `E-03` item 5, `E-04`, `V-02`, `V-03` | Left `normalize_model` `ok=True, recognized=False` caveat unstated, allowed `"reconciliation"`/ACE tokens, and subtracted `reused_candidates` from `6*N + 7` in `NN` bounds | Required both `res.ok` and `res.recognized` with `repo_root`, excluded `"reconciliation"` and `artifact_naming.ACES`, refused missing `:<token>` in `--with`, removed `minus reused candidates` from `NN` bounds, fixed `N == 1` with incumbent worst-case bound to `10`, and scanned `highest_existing_nn` across both research and specs trees | `normalize_model` returns `ok=True, recognized=False` for well-formed unknown tokens, and reused candidates consume new `NN`s under `R-25b` replacing generated candidates 1-for-1 rather than reducing `6*N + 7` (`PR-002`) |
| `E-01` items 1-6, `Step 0`, `F-02`, Mermaid flowchart, `E-04`, `V-01` | Hardcoded `.aw/config/project.json`, omitted `template_dir` containment, omitted preview-by-default `apply: bool = False` on `config` mutators, omitted `--only` and Section 5.3 stage-role defaults, and merged `--config` with `synth-preferences.json` in Mermaid | Loaded project policy via `project_context.project_config_dir(repo_root) / "project.json"`, confined `template_dir` inside `repo_root`, added `apply: bool = False` and `defaults.roster` cleanup on `roster rm`, specified `--only` and Section 5.3 default roles, and branched `--config` away from `synth-preferences.json` in Mermaid | Supports repository, companion, and home backends (`AC-105`), prevents `template_dir` traversal, preserves `R-19a` isolation from `synth-preferences.json`, and keeps preview-by-default structural (`PR-003`) |
| `E-03` items 1-7, `E-04` item 2, `V-03` | Summarized `Q`/`W`/`M` without exact terms or cap ranges, omitted `opencode models --verbose` text+JSON format and fallback for undiscoverable `oc` limits, omitted 11-byte mnemonic ID width and longest derived names in 240-byte check, and omitted solo vs multi `--gates each` counts | Added exact Section 3.4 `Q`/`W`/`M` formulas (including `N == 1` hidden incumbent and research terms) and cap ranges, specified `opencode models --verbose` header+JSON parsing (`14tek-feh52` V-14) with `32000/8000` fallback, enumerated all derived names with 11-byte mnemonic ID width and UTF-8 byte checks, and specified 2/1/0 gate counts | Prevents arithmetic, parsing, filename-length, and solo-gate defects at implementation time (`PR-004`) |
| `Goal`, `Step 0`, `## Findings`, `## Deferred`, `V-02`, `V-03`, `## Approval and execution gate` | Left `ACE`, `NN`, `CLI`, and `XDG` unexpanded on first use, used informal citations, cited unused `validate_setid_length_for_authoring`, omitted `R-80`/`quick-as-costly`/`AC-102` evidence checks, and omitted `--scope-reason`/`--scope-ack` | Expanded abbreviations on first use, normalized citations to `path::Symbol`, aligned Step 0 with actual dependencies, aligned `V-02`/`V-03` evidence, and aligned Scope fence with `aw ipd finalize` `--scope-reason`/`--scope-ack` rules | Satisfies Technical Writing Requirements 1, 4, 6, 12(d)-(e), `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Establishes user-local `synth-preferences.json` schema version 1, tracked `.aw/config/project.json` `synth` policy ceilings, ACE capability/isolation preview contracts (`R-80`), and token/dispatch/`NN`/filename planning consumed by downstream Set `awsynth` plans `38cay-zon70`, `80kev-sec91`, `32fir-xak20`, `18piz-mus56`, and `12boz-zix68`.
2. Partial / Yes. Enforces credential/launch-override key bans (`FORBIDDEN_PROFILE_KEYS`), `allowed_providers` egress policy, `template_dir` repository containment, and read-only catalog/limit discovery without `--refresh` or `shell=True`.
3. Standard. Four execution items across four task groups creating two new modules (`agent_workflows/synth_config.py`, `agent_workflows/synth_budget.py`) and two test modules.
4. Yes. All four work `scope_paths` are declared in `.aw/records/meta/28quq-num96.jsonl` and unchanged in Round 1.
5. Yes. Mispointing `read_only` checks at `host_capability_registry`, missing `normalize_model`'s `recognized=False` return shape, or subtracting `reused_candidates` from `6*N + 7` would introduce silent validation and capacity bugs across every downstream synth stage.
- Selected tier: `complex` (foundational config, policy, capability, and planning contracts for Set `awsynth`; full `R1` through `R7` applied).

AW-TIER: complex

### Step R1

- Checked: specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, Sections 3.2-3.6, 4.2, 4.5, 4.7, 4.9-4.11, 4.14, 5.1-5.4, 6.7, 6.9, 8.1-8.5, 9, and 10.4), `agent_workflows/config.py` (`config_dir` lines 862-895, `validate_setid_length_for_authoring` lines 2970-3030), `agent_workflows/project_context.py` (`project_config_dir` lines 1232-1260), `agent_workflows/project_schema.py` (`parse_portable_policy` lines 600-660), `agent_workflows/runner_profiles.py` (`FORBIDDEN_PROFILE_KEYS`, `RUNNER_REGISTRY`, `ResolvedLaunch`, `save`, `resolve`), `agent_workflows/host_capability_registry.py` (lines 1-800), `agent_workflows/host_sandbox_profile.py` (`_canonical_capability_host`, `detect_host_capabilities`, `ACTION_READ_ONLY`, `check_action_capabilities`), `agent_workflows/host_cmd.py` (`_action_rows`, `_describe_host`), `agent_workflows/oc_models.py` (`_probe_agy`, `discover_models`, `strip_ansi`, `FORBIDDEN_CATALOG_FLAGS`), `agent_workflows/research_contract.py` (`normalize_model`), `agent_workflows/data/research-models.toml`, `agent_workflows/artifact_naming.py` (`validate_mnemonic_set_id`), and `.aw/records/research/20261024-specflow-19-14tek-feh52-spec-synthesis-section-comparison.assessment.md` (`V-14` lines 959-970).
- Found five actionable defects (`PR-001` through `PR-005`); all fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (4 work paths in `.aw/records/meta/28quq-num96.jsonl`, unchanged), `item_dependencies: executed:58xac-woj13, executed:67ras-gic15`, post-cutover qualified spec citations (`37jip-mej96 R-*` and `AC-*`), absence of hardcoded mutable corpus or test counts, runtime-demonstration reachability of all `V-*` items (via `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py` exercising `synth_config` and `synth_budget` directly while CLI wiring is deferred to `12boz-zix68`), `## Deferred / out of scope` carrier subfields (`38cay-zon70`, `12boz-zix68`), `## Approval and execution gate` execution contract (prerequisites `58xac-woj13` and `67ras-gic15`, conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`, `--scope-reason`/`--scope-ack`, `aw commit 28quq-num96`, never-push), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Secret and credential isolation: `synth-preferences.json` stays user-local under `config.config_dir()`, written atomically (`mkstemp` `0o600` + `fsync` + `os.replace`) and never read from the repository tree; both user preferences and tracked `project.json` `synth` policy reject `FORBIDDEN_PROFILE_KEYS`; tracked `project.json` rejects inline model IDs; `--config` never reads `synth-preferences.json`.
  - Subprocess and path safety: catalog and `opencode models --verbose` probes run read-only (`shell=False`, bounded timeout, never `--refresh`) behind injectable test seams; `template_dir` in project policy must be repo-relative and resolve strictly within `repo_root` (`PR-003`).
  - Honest security posture: `R-80` preview fields explicitly report `isolation: instruction-only`, `out_of_worktree_access: not-controlled` for `agy`, `write_confinement: detected (tracked paths and inputs only)`, `network: not-controlled`, and the receiving `provider` (`PR-001`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed `host_sandbox_profile` `read_only` lookup and runner-to-host mapping (`PR-001`), fixed `normalize_model` `ok and recognized` check plus `"reconciliation"`/`ACES` exclusion and removed the erroneous `minus reused candidates` term from `NN` capacity math (`PR-002`), fixed `opencode models --verbose` header+JSON parsing and `Q`/`W`/`M` exact formulas (`PR-004`).
  - Architecture and operability: loaded `project.json` through `project_context.project_config_dir` (matching repository, companion, and home backends while confirming `project_schema.parse_portable_policy` round-trips `"synth"` cleanly in `unknown_fields`), added `apply: bool = False` preview-by-default on `config` mutations, and handled `config roster rm` clearing `defaults.roster` (`PR-003`).
  - Anti-regression and domain invariants: kept `runner-profiles.json` read-only and its `roles` map untouched, refused model-less profiles and unsupported runners (`codex`, `kiro`) fail-closed, refused unknown newer `schema_version` without modifying the file, and accounted for 11-byte mnemonic IDs and `.research-prompt.data` / `-matrix.reconciliation.reconciliation-report.md` in the 240-byte filename guard.
  - Testing and verification: aligned `E-04` and `V-01`..`V-04` with exact behavioral assertions covering every edge case (`PR-001`..`PR-005`).
  - KISS and right-sizing: 4 E-items across 4 work `scope_paths`, cleanly partitioned into `synth_config.py` and `synth_budget.py`.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught `normalize_model` returning `ok=True, recognized=False` for well-formed unknown tokens, caught `"reconciliation"` being a recognized vocabulary token that must not be used as a single-participant model token, and caught `minus reused candidates` undercounting `NN` slots under `R-25b`.
  2. Testing and regression: Ensured catalog, `--verbose` limit discovery, and `host_sandbox_profile` capability checks expose injectable seams so unit tests never spawn real `opencode`/`agy` binaries or Landlock probes; expanded `E-04`/`V-01`..`V-03` to cover `R-80`/`AC-72`, `quick-as-costly`, solo vs multi `--gates each`, and `template_dir` traversal.
  3. UI / UX: Made preview-by-default (`apply: bool = False`) structural on all mutating `config` helpers and ensured `token-unknown` includes the exact `aw research add-model <token> --apply` hint.
  4. Architect: Corrected `host_capability_registry` -> `host_sandbox_profile`, routed `project.json` through `project_context.project_config_dir` for all three storage backends (`AC-105`), and verified `project_schema.parse_portable_policy` round-trips `"synth"` without edits outside `scope_paths`.
  5. Software engineer: Pinned exact Section 3.4 `Q`/`W`/`M` formulas, `opencode models --verbose` header+JSON parsing (`14tek-feh52` V-14), Section 5.3 default stage roles, `--only` subsetting, and worst-case 11-byte mnemonic ID width in the 240-byte filename guard.
  6. Power user: Ensured `--config <file>` truly skips `synth-preferences.json`, preserves budgets and `allow_reduced`, and honors flag overrides with source `flag`, while `config init` proposes `openai/gpt-6.1-sol` explicitly without mutating `runner-profiles.json`.
  7. Novice: Expanded `ACE`, `NN`, `CLI`, and `XDG` on first use and clarified the `--config` branch in the Mermaid flowchart.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96 R-10`, `R-12` to `R-19a`, `R-38`, `R-38a`, `R-45`, `R-50`, `R-51`, `R-55`, `R-56`, `R-73`, `R-80` preview fields, `R-93`, `R-96a`, `R-99`, `R-121`, and `R-122`.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 4 work `scope_paths` (`synth_config.py`, `synth_budget.py`, and their two test files). Well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `58xac-woj13` (Order 01), `67ras-gic15` (Order 02), `38cay-zon70` (Order 05), `32fir-xak20` (Order 08), and `12boz-zix68` (Order 12).
- Interface and file-partition alignment:
  - `item_dependencies: executed:58xac-woj13, executed:67ras-gic15` ensures `artifact_naming.ACES`, `agy` `supports_variant=True`/`AGY_VARIANTS`, and starter tokens `opus55high`/`gpt61solmedium` are in place before `28quq-num96` executes.
  - Zero file overlap with every other child in Set `awsynth`.
  - Delivers `ResolvedSynthPlan`, `export_frozen_config`, preview-by-default `config` operations, capability/isolation rows, and budget/dispatch/`NN`/filename/gate-preview helpers consumed by `38cay-zon70`, `80kev-sec91`, `32fir-xak20`, `18piz-mus56`, and `12boz-zix68`.

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository code/tests. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | `E-02` points `read_only` checks at `host_capability_registry` instead of `host_sandbox_profile`, omits host mapping and seams, and omits `R-80` preview fields (R1/R4) | `agent_workflows/host_capability_registry.py`; `agent_workflows/host_sandbox_profile.py:1285-1292`, `1824-1865`, `2358-2465`; `agent_workflows/host_cmd.py:71-80`; `agent_workflows/oc_models.py:194-255`, `1132-1195`; `37jip-mej96` Section 5.4, `R-80` | `host_capability_registry.py` does not define `read_only` action verdicts; `aw host capabilities` uses `host_sandbox_profile.detect_host_capabilities` + `check_action_capabilities(ACTION_READ_ONLY, ...)` with host names `"opencode"`/`"antigravity"` (not `"oc"`/`"agy"`). `E-02` also omitted injectable test seams, `oc_models` reuse, model-less profile refusal, `AGY_VARIANTS` suffix matching for `effort-ambiguous`, and `R-80` preview fields. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `Step 0`, `F-03`, `E-04`, and `V-02` to use `host_sandbox_profile` (`{"oc": "opencode", "agy": "antigravity"}`) and `oc_models` behind injectable seams, refuse model-less profiles with `profile-unresolved`, define `effort-ambiguous` suffix matching, and record all `R-80` preview fields. |
| PR-002 | BLOCKER | IN-SCOPE | `normalize_model` returns `ok=True, recognized=False` for well-formed unknown tokens, and `E-03` NN bound wrongly subtracts `reused_candidates` (R1/R4) | `agent_workflows/research_contract.py:193-224`; `agent_workflows/data/research-models.toml:40`; `37jip-mej96 R-25b`, `R-73`, `R-74`, `R-93`, Section 6.9 | Checking only `normalize_model(...).ok` lets well-formed unknown tokens pass and permits `"reconciliation"` as a single-participant token. Separately, under `R-25b` reused candidates receive new `id6`s and NNs (replacing generated candidates 1-for-1), so subtracting `reused_candidates` from `6*N + 7` undercounts NNs and risks NN overflow; `N == 1` with incumbent also has worst-case bound `10` and `highest_existing_nn` spans both research and specs trees. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 3, `E-02` item 4, `E-03` item 5, `E-04`, `V-02`, and `V-03` to require `res.ok and res.recognized` with `repo_root`, exclude `"reconciliation"` and `ACES`, refuse missing `:<token>` in `--with`, remove `minus reused candidates`, set `N == 1` with incumbent bound to `10`, and scan both research and specs trees. |
| PR-003 | HIGH | IN-SCOPE | `E-01` hardcodes `.aw/config/project.json`, omits `template_dir` containment, omits preview-by-default config mutators and Section 5.3 stage-role defaults, and conflates `--config` in Mermaid (R1/R3/R4) | `agent_workflows/project_context.py:1232-1260`; `agent_workflows/project_schema.py:610-660`; `agent_workflows/runner_profiles.py:1480-1520`; `37jip-mej96` Sections 3.2, 3.3, 3.5, 5.2, 5.3, `R-17`, `R-18`, `R-19a`, `AC-105` | Hardcoding `.aw/config/project.json` breaks linked worktrees and companion/home backends; `template_dir` lacked repo-root containment against path traversal; mutating `config` helpers lacked structural `apply: bool = False` preview-by-default and `defaults.roster` cleanup on `roster rm`; `--only` and Section 5.3 stage-role defaults were omitted; and the Mermaid flowchart merged `--config` with `synth-preferences.json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `Step 0`, `F-02`, Mermaid flowchart, `E-04`, and `V-01` to use `project_context.project_config_dir`, enforce `template_dir` containment inside `repo_root`, add `apply: bool = False` and `defaults.roster` cleanup, specify `--only` and Section 5.3 default roles, and branch `--config` away from `synth-preferences.json`. |
| PR-004 | HIGH | IN-SCOPE | `E-03` omits exact `Q`/`W`/`M` formulas and cap ranges, `opencode models --verbose` parsing and `oc` fallback, 11-byte ID width in 240-byte guard, and solo vs multi `--gates each` counts (R1/R4) | `37jip-mej96` Sections 3.2, 3.4, 6.7.4, `R-38`, `R-38a`, `R-40`, `R-55`, `R-96a`, `R-120`, `R-122`; `.aw/records/research/20261024-specflow-19-14tek-feh52-spec-synthesis-section-comparison.assessment.md:959-970` | `E-03` left `Q`/`M` split, hidden-incumbent, and research terms implicit; omitted the actual `opencode models --verbose` header+JSON output format (`14tek-feh52` V-14) and `32000/8000` fallback for undiscoverable `oc` limits; omitted worst-case 11-byte mnemonic ID width and longest derived names in the UTF-8 240-byte check; and omitted solo (1 gate) vs multi-source (2 gates) vs `exceptions` (0 gates) rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `E-03` items 1-7, `E-04` item 2, and `V-03` with exact Section 3.4 `Q`/`W`/`M` formulas and cap bounds, `opencode models --verbose` parsing + fallback, all derived filenames with 11-byte mnemonic ID width and UTF-8 byte checks, and exact 2/1/0 `--gates each` checkpoint counts. |
| PR-005 | LOW | IN-SCOPE | Proofreading, Section 11.1 symbol anchors, unused Step-0 convention, `V-02`/`V-03` coverage, and Scope-fence polish (P/R1/R2) | `.aw/records/plans/pending/20261219-awsynth-04-28quq-num96-add-aw-synth-configuration-rosters-capabilities-policy-ceili.ipd.md` | First-use abbreviations (`ACE`, `NN`, `CLI`, `XDG`) were unexpanded, `## Findings` used informal symbol references, Step 0 cited unused `validate_setid_length_for_authoring`, `V-02`/`V-03` omitted `R-80`/`quick-as-costly`/`AC-102` assertions, and the Scope fence omitted `--scope-reason`/`--scope-ack`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized Section 11.1 `path::Symbol` anchors, aligned Step 0 and `V-02`/`V-03` evidence, and updated the Scope fence for `aw ipd finalize` `--scope-reason`/`--scope-ack` rules. |

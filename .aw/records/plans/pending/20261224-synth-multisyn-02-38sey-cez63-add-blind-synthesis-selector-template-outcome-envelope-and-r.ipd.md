---
id: 38sey-cez63
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/38sey-cez63.jsonl; use `aw show 38sey-cez63`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add blind synthesis selector template, outcome envelope, and run schema

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Ship the packaged blind selector prompt template (`select-synthesis.v1.md`), extend the companion `outcome.json`, `run.json`, and `dispatch-summary.json` JSON schemas, and update `agent_workflows/synth_templates.py` and `agent_workflows/synth_outcome.py` so `aw synth` can render safe, `SYNTH-DATA`-isolated `select-synthesis` prompts and validate strict `selection` outcome envelopes and companion dispatch summaries for backlog item `12sej-sef30`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Selector template, schemas, template renderer, and outcome validator

- [x] E-01 Create `agent_workflows/data/synth/templates/select-synthesis.v1.md` following the packaged v1 template conventions (`37jip-mej96` `R-23`, `R-82`, `R-83`) and the fixed Section 7.1 heading order (`## Role` -> `## Stage rules` -> `## Inputs` -> `## Outcome file schema` -> `## Output check`):
  1. Role statement naming `{{run_id}}`, `{{dispatch_id}}`, `stage: select-synthesis`, and `{{source_commit}}`, instructing the selector to evaluate blind-labeled alternative syntheses (`S-A`, `S-B`, ...) against the frozen brief and obligations and choose exactly one (or set `"selected": null` with `"needs": "maintainer"` when the brief reserves the choice or evidence does not decide).
  2. Stage rules preserving all safety invariants required by `agent_workflows/synth_templates.py::validate_rendered_prompt`: allowed reads strictly under `.aw/state/synth-inputs/{{dispatch_id}}/`, single outbox path `{{outbox_path}}` (writing only `{{outbox_path}}outcome.json`, no new document file), the `SYNTH-DATA` data-block rule, the repository non-modification rule, no recursive merging of unselected syntheses into the selected synthesis, no majority voting, and verbatim quotes of at most 200 whitespace-normalized characters when summarizing unselected alternatives in `unselected_notes`.
  3. Data-block inputs `{{brief}}`, `{{obligations}}`, and `{{alternatives}}`, plus `{{budget_summary}}` and the exact `outcome.json` schema example with `"stage": "select-synthesis"`, `"input_digest": "{{input_digest}}"`, `"documents": []`, and `"selection": {...}`.
  - Depends on: none
  - Expected outcome: `agent_workflows/data/synth/templates/select-synthesis.v1.md` exists, follows the fixed Section 7.1 heading order, contains zero em or en dashes in user-facing instructions, and satisfies every `validate_rendered_prompt` safety check.
  - Execution state: performed

- [x] E-02 Extend `agent_workflows/data/synth/schemas/outcome.json`, `agent_workflows/data/synth/schemas/run.json`, and `agent_workflows/data/synth/schemas/dispatch-summary.json` additively:
  1. In `agent_workflows/data/synth/schemas/outcome.json`: add `"select-synthesis"` to `properties.stage.enum` and add an optional `"selection"` property (`["object", "null"]`) with `required: ["selected", "rationale"]` and properties: `selected` (`["string", "null"]`, blind label such as `"S-A"` or `null` when deferring to maintainer), `rationale` (`string`, `minLength: 1`), `needs` (`["string", "null"]`, enum `["maintainer", "none", null]`), `recommendation` (`["string", "null"]`), and `unselected_notes` (`["array", "null"]` of objects with `required: ["label", "rationale"]` and properties `label` (`string`, `minLength: 1`), `rationale` (`string`, `minLength: 1`), `topic` (`["string", "null"]`), `quote` (`["string", "null"]`), and `anchor` (`["string", "null"]`)).
  2. In `agent_workflows/data/synth/schemas/run.json`: add optional `"alternative_syntheses"` (`["object", "array", "null"]`) and `"synthesis_selection"` (`["object", "null"]`) properties so multi-synthesizer run manifests validate cleanly under companion schema checks (`37jip-mej96` Section 6.6).
  3. In `agent_workflows/data/synth/schemas/dispatch-summary.json`: add `"select-synthesis"` to `properties.stage.enum` so `<C>/dispatches/d<NNN>.json` summaries recorded for blind selector dispatches pass `agent_workflows/synth_outcome.py::validate_companion_files` during `aw synth status --verbose` and `aw synth finalize`.
  - Depends on: none
  - Expected outcome: All three schema files parse as valid JSON Schema draft 2020-12 documents, accept all existing single-synthesizer payloads unchanged, and accept valid `select-synthesis` outcome envelopes, multi-synthesizer `run.json` manifests, and `select-synthesis` `dispatches/d<NNN>.json` companion summaries.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/synth_templates.py` to support `select-synthesis`:
  1. Add `"select-synthesis"` to `agent_workflows/synth_templates.py::ALLOWED_STAGES` (leaving `DOCUMENT_PRODUCING_STAGES` unchanged because `select-synthesis` writes `outcome.json` with empty `documents: []` and produces no merged document).
  2. Add `"alternatives"` to `agent_workflows/synth_templates.py::DATA_BLOCK_PLACEHOLDERS` so alternative synthesis payloads are always wrapped in run-scoped `SYNTH-DATA` delimiters (or staged as relative paths for `agy` under `R-83`) and checked for delimiter collisions (`R-82`).
  3. Confirm `load_all_templates`, `load_template` (including policy `template_dir` overrides), `validate_rendered_prompt`, and `render_prompt` handle `select-synthesis` cleanly for both `oc` and `agy` runners.
  - Depends on: E-01, E-02
  - Expected outcome: `agent_workflows/synth_templates.py::load_all_templates` loads all 9 packaged templates including `select-synthesis`, and `render_prompt` renders and validates `select-synthesis` prompts with `SYNTH-DATA` block isolation and `agy` 96 KiB path-only enforcement.
  - Execution state: performed

- [x] E-04 Update `agent_workflows/synth_outcome.py` and `tests/test_synth_templates_and_outcome.py`:
  1. Add `"selection"` to `agent_workflows/synth_outcome.py::ENVELOPE_KEYS`, add `selection: Optional[Dict[str, Any]] = None` to `agent_workflows/synth_outcome.py::ValidatedOutcome`, and include `"selection": copy.deepcopy(self.selection)` in `agent_workflows/synth_outcome.py::ValidatedOutcome.to_dict`.
  2. Add `validate_selection_payload(raw)` and invoke it in `agent_workflows/synth_outcome.py::validate_outcome_payload` (and `validate_outcome_file`) whenever `stage == "select-synthesis"` (required non-null mapping) or whenever `payload.get("selection")` is non-null on any stage: `documents` must be empty (`[]`) for `select-synthesis`; `rationale` must be a trimmed non-empty string; `needs` when non-null must be `"maintainer"` or `"none"`; either `selected` is a trimmed non-empty string with `needs in (None, "none")` OR `selected is None` with `needs == "maintainer"` (rejecting empty/whitespace `selected`, `selected is None` without `needs == "maintainer"`, and contradictory non-null `selected` with `needs == "maintainer"` as `SynthOutcomeError("malformed", ...)`); `recommendation` when non-null must be a trimmed non-empty string; `unselected_notes` when non-null must be a list of mappings each with trimmed non-empty `label` and `rationale`, optional string/null `topic` and `anchor`, and optional string/null `quote` whose whitespace-normalized form (`" ".join(quote.strip().split())`, matching `synth_synthesis.normalize_quote`) is at most 200 characters. Undefined keys (such as `"score"`) continue to produce `ignored-field` warnings (`R-39`).
  3. Update `tests/test_synth_templates_and_outcome.py` (including updating the template count assertion from `8` to `9` and adding `"select-synthesis"` to `stage_inputs` in the all-templates render check) and add targeted behavioral tests for `select-synthesis` template rendering, override safety refusals (`template-unfilled`, `template-unsafe`), `SYNTH-DATA` delimiter collision on `alternatives`, valid and malformed `selection` envelopes (selected label, `selected: null` with `needs: maintainer`, `selected: null` without `needs: maintainer`, blank `selected`, non-null `selected` with `needs: maintainer`, over-200-char normalized quote, non-empty `documents`, `ValidatedOutcome.selection` and `to_dict()` preservation), and companion validation of multi-synthesizer `run.json` and `select-synthesis` `dispatches/d<NNN>.json`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_synth_templates_and_outcome.py`, mypy on `synth_templates.py` and `synth_outcome.py`, and bare `python3 -m pytest` pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/synth_templates.py::ALLOWED_STAGES` drives `ALLOWED_TEMPLATE_FILENAMES`, `load_all_templates`, `validate_stage_name`, `agent_workflows/synth_outcome.py::ALLOWED_STAGES`, and `agent_workflows/synth_dispatch.py` worktree stage parsing automatically.
- `agent_workflows/synth_templates.py::DOCUMENT_PRODUCING_STAGES` controls whether end-marker validation applies; `select-synthesis` is not document-producing (like `review` and `verify`), so `documents` is `[]` and all output is structured in `outcome.json`.
- `tests/test_synth_templates_and_outcome.py` asserts `len(templates) == 8` against `ALLOWED_STAGES`; adding `select-synthesis.v1.md` brings packaged templates to `9`.

```mermaid
flowchart TD
    T["select-synthesis.v1.md"] --> R["synth_templates.render_prompt"]
    A["alternatives data block"] --> D["SYNTH-DATA delimiter isolation (R-82)"]
    D --> R
    R --> V["validate_rendered_prompt (R-23, R-83)"]
    V --> O["outcome.json (stage: select-synthesis)"]
    O --> S{"selection.selected present?"}
    S -->|Yes| Valid["Valid selection envelope (documents == [])"]
    S -->|No| Maint{"selection.needs == maintainer?"}
    Maint -->|Yes| Escalate["Valid maintainer-escalation envelope"]
    Maint -->|No| Fail["Fail closed: malformed (SynthOutcomeError)"]
```

## Findings

- `agent_workflows/synth_outcome.py::ENVELOPE_KEYS` is a closed frozenset; any new envelope key not listed there triggers `ignored-field` (`R-39`). Adding `"selection"` to `ENVELOPE_KEYS` and `outcome.json` keeps unknown-key detection strict while supporting selector outcomes.
- `agent_workflows/synth_dispatch.py` reads `_synth_templates.ALLOWED_STAGES` dynamically and defaults non-generate/non-synthesize stages to `45m`, so `select-synthesis` works with `synth_dispatch.py` without modifying `synth_dispatch.py`.

## Proposed changes (ordered, validatable)

1. Author `agent_workflows/data/synth/templates/select-synthesis.v1.md` (`E-01`).
2. Add `select-synthesis` and `selection` to `agent_workflows/data/synth/schemas/outcome.json`, `alternative_syntheses`/`synthesis_selection` to `agent_workflows/data/synth/schemas/run.json`, and `select-synthesis` to `agent_workflows/data/synth/schemas/dispatch-summary.json` (`E-02`).
3. Extend `agent_workflows/synth_templates.py` (`ALLOWED_STAGES`, `DATA_BLOCK_PLACEHOLDERS`) (`E-03`).
4. Extend `agent_workflows/synth_outcome.py` (`ENVELOPE_KEYS`, `ValidatedOutcome.selection`, `select-synthesis` validation) and add unit tests in `tests/test_synth_templates_and_outcome.py` (`E-04`).

## Deferred / out of scope (with reason)

- Metadata role, config resolution, budget planning, and freeze digests belong to sibling child `37ker-jap79`.
  - Carrier: 37ker-jap79
  - Carrier-Evidence: .aw/records/plans/executed/20261224-synth-multisyn-01-37ker-jap79-add-multi-synthesizer-metadata-role-config-budgets-and-freeze-digest.ipd.md
- Calling `render_prompt(..., stage="select-synthesis")` and `validate_outcome_file` from the blind selector dispatch and engine belongs to child `71cer-pic18`.
  - Carrier: 71cer-pic18
- CLI flags, documentation, and E2E tests belong to child `20pox-cox59`.
  - Carrier: 20pox-cox59

## Scope check

- Over-scope: none. Scoped strictly to 1 new template, 3 JSON schema files (`outcome.json`, `run.json`, `dispatch-summary.json`), 2 production modules (`synth_templates.py`, `synth_outcome.py`), and 1 test file (`tests/test_synth_templates_and_outcome.py`).
- Under-scope: none for this slice.

## Required tests / validation

- `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py`
- `python3 -m mypy agent_workflows/synth_templates.py agent_workflows/synth_outcome.py`
- Bare `python3 -m pytest` (core merge gate)

## Spec / documentation sync

No user-facing documentation changes in this child; `docs/synth.md` and `.aw/records/research/README.md` are updated in child `20pox-cox59`.

## Open questions

No open questions. The `select-synthesis` template contract and `selection` outcome envelope schema are fully specified in `E-01` through `E-04`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output confirming `agent_workflows/data/synth/templates/select-synthesis.v1.md` loads cleanly in Section 7.1 heading order with zero em/en dashes, enforces `SYNTH-DATA` isolation, `{{input_digest}}`, outbox path, and repository non-modification rules, and rejects unsafe overrides with `template-unfilled` or `template-unsafe`.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output (exit 0, `--randomly-seed=4208982502`): `collected 17 items`, `tests/test_synth_templates_and_outcome.py ................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `17 passed in 0.93s` (including `test_v01_packaged_templates_and_schemas_load_with_zero_em_en_dashes` and `test_select_synthesis_template_rendering_isolation_overrides_and_agy`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output confirming `outcome.json` validates `select-synthesis` envelopes with `selection`, `run.json` validates `alternative_syntheses` and `synthesis_selection`, and `dispatch-summary.json` validates `select-synthesis` `dispatches/d<NNN>.json` companion summaries through `validate_companion_files` while preserving compatibility with single-synthesizer files.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output (exit 0, `--randomly-seed=4208982502`): `collected 17 items`, `tests/test_synth_templates_and_outcome.py ................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `17 passed in 0.93s` (including `test_select_synthesis_outcome_validation_and_malformed_refusals`, `test_multi_synthesizer_run_and_select_dispatch_companion_validation`, and `test_v03_validate_companion_files_valid_and_invalid`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output confirming `load_all_templates` returns all 9 templates, every stage in `ALLOWED_STAGES` renders cleanly, `alternatives` is wrapped in `SYNTH-DATA` delimiters (and detects delimiter collisions), and `agy` rendering stages `alternatives` via worktree-relative paths within the 96 KiB limit.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output (exit 0, `--randomly-seed=4208982502`): `collected 17 items`, `tests/test_synth_templates_and_outcome.py ................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `17 passed in 0.93s` (including `test_v01_packaged_templates_and_schemas_load_with_zero_em_en_dashes`, `test_v01_all_nine_templates_render_and_pass_pre_dispatch_validation`, and `test_select_synthesis_template_rendering_isolation_overrides_and_agy`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted output from `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py`, `python3 -m mypy agent_workflows/synth_templates.py agent_workflows/synth_outcome.py`, and bare `python3 -m pytest` (including the `N passed` summary line), confirming `validate_outcome_payload` populates `ValidatedOutcome.selection` (and `to_dict()["selection"]`), accepts valid selected and maintainer-escalation envelopes, and refuses malformed `selection` payloads (`selected: null` without `needs: maintainer`, blank `selected`, non-null `selected` with `needs: maintainer`, non-empty `documents`, or quote over 200 whitespace-normalized characters).
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_templates_and_outcome.py` output (exit 0, `--randomly-seed=4208982502`): `collected 17 items`, `tests/test_synth_templates_and_outcome.py ................. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `17 passed in 0.93s`. Actual `python3 -m mypy agent_workflows/synth_templates.py agent_workflows/synth_outcome.py` output (exit 0): `Success: no issues found in 2 source files`. Actual bare `python3 -m pytest` output (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3884 passed, 1 skipped, 7 warnings in 25.75s`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none open.
2. Scope fence: restrict edits to the declared `Scope-Paths` (`agent_workflows/data/synth/templates/select-synthesis.v1.md`, `agent_workflows/data/synth/schemas/outcome.json`, `agent_workflows/data/synth/schemas/run.json`, `agent_workflows/data/synth/schemas/dispatch-summary.json`, `agent_workflows/synth_templates.py`, `agent_workflows/synth_outcome.py`, and `tests/test_synth_templates_and_outcome.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: run every command listed in `V-01` through `V-04` and paste actual runner output; never claim un-run tests passed.
4. Commits: commit only this plan's changed files path-scoped through `aw commit 38sey-cez63 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Lifecycle transition: every completed plan must transition to `executed` through `aw ipd finalize 38sey-cez63 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `executed/`). When invoked by a runner that handles finalization (for example with `--no-self-finalize`), leave finalization to the runner as instructed by the run prompt; otherwise run `aw ipd finalize` on completion.

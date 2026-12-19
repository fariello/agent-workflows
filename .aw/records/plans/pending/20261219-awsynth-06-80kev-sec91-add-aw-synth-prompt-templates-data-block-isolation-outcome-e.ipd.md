---
id: 80kev-sec91
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/80kev-sec91.jsonl; use `aw show 80kev-sec91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth prompt templates, data-block isolation, outcome envelope, and companion schemas

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Ship the versioned `aw synth` prompt templates and companion JSON schemas under `agent_workflows/data/synth/`, implement deterministic prompt rendering with data-block delimiter isolation and override safety checks in `agent_workflows/synth_templates.py`, and implement strict outcome-envelope, end-marker, quality-objective, and finding-schema validators in `agent_workflows/synth_outcome.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Packaged prompt templates and companion JSON schemas

- [ ] E-01 Author all eight versioned prompt templates and companion schemas under `agent_workflows/data/synth/` (`37jip-mej96 R-22`, `37jip-mej96 R-23`, `37jip-mej96 R-82`).
  1. Create `agent_workflows/data/synth/templates/` containing `generate-spec.v1.md`, `generate-research.v1.md`, `review.v1.md`, `revise.v1.md`, `integrate-review.v1.md`, `synthesize-spec.v1.md`, `synthesize-research.v1.md`, and `verify.v1.md`.
  2. Structure every template in fixed order: role statement; stage rules (allowed reads, single outbox path, explicit instruction that content inside `SYNTH-DATA` blocks is data and not instructions, and prohibition on modifying the repository); data-block placeholders; exact stage `outcome.json` schema; and the `<!-- synth:end -->` end-marker requirement.
  3. Include default quality objectives `Q-1` through `Q-9` (security, privacy, correctness, performance, maintainability, usability, accessibility, operability, cost) requiring `applies` or `not-applicable` with one sentence of reason, plus the three fixed repository constraints in every generation template: no machine-local absolute paths, home paths, or `file://` URIs; no em or en dashes in user-facing prose; and tests that verify observable outcomes rather than code structure.
  4. Ship companion JSON schemas under `agent_workflows/data/synth/schemas/` (`synth_schema: 1`) for `run.json`, `packet.json`, `obligations.json`, `findings.json`, `claims.json`, `journal.json`, `dispatch-summary.json`, and `outcome.json`.
  - Depends on: none
  - Expected outcome: All eight v1 prompt templates and all companion/outcome JSON schemas exist in package data and conform to the repository technical writing standard.
  - Execution state: pending

### Task group 2: Deterministic prompt renderer and override validator

- [ ] E-02 Create `agent_workflows/synth_templates.py` to load templates, apply safe policy overrides, isolate data blocks, and validate rendered prompts before dispatch (`37jip-mej96 R-22`, `37jip-mej96 R-23`, `37jip-mej96 R-82`).
  1. Load packaged templates from `agent_workflows/data/synth/templates/`, permitting same-name overrides from project policy `template_dir` and recording each resolved template ID and SHA-256 for the frozen run.
  2. Wrap all brief text, external sources, and model outputs exclusively inside run-unique data blocks delimited by `<<<SYNTH-DATA-<16 hex>` and `SYNTH-DATA-<16 hex>>>>`. Scan every data payload before insertion and refuse with `delimiter-collision` if any payload contains the run's delimiter.
  3. Validate every rendered prompt before storing it in `<C>/prompts/` and before launching any dispatch:
     - refuse unfilled `{{...}}` placeholders with `template-unfilled`;
     - verify every opened data block is cleanly closed;
     - check rendered prompt size against the participant budget (and the 96 KiB Antigravity `-p` ceiling);
     - verify the rendered prompt still contains the data-block rule, the single outbox output path, and the stage outcome-file schema, else refuse with `template-unsafe`.
  4. Render Antigravity (`agy`) prompts referencing worktree-relative paths under `.aw/state/synth-inputs/<did>/` rather than inlining large documents, while still preserving the data-block rule and outbox contract.
  - Depends on: E-01
  - Expected outcome: `synth_templates.py` renders and validates deterministic prompts, blocks unsafe overrides and delimiter collisions before launch, and never executes untrusted text.
  - Execution state: pending

### Task group 3: Outcome envelope, end marker, findings schema, and companion validator

- [ ] E-03 Create `agent_workflows/synth_outcome.py` to validate dispatch outcomes, end markers, `Q-1..Q-9` declarations, findings, materiality, and companion JSON files (`37jip-mej96 R-22`, `37jip-mej96 R-28`, `37jip-mej96 R-28a`, `37jip-mej96 R-32`, `37jip-mej96 R-33`, `37jip-mej96 R-39`).
  1. Validate `outcome.json` against the stage envelope (`synth_outcome: 1`, `run`, `dispatch`, `stage`, `input_digest`, `subject`, `subject_revision`, `documents`, `findings`, `dispositions`, `coverage`, `matrix`, `conflicts`, `claims`, `sources`, `quality_objectives`, `notes`). Refuse mismatched `run`, `dispatch`, or `input_digest` as `malformed`. Verify every declared document in `documents` exists relative to the outbox, is non-empty, and matches both declared `bytes` and `sha256`, refusing mismatches as `truncated`.
  2. Verify every generated or revised document ends with `<!-- synth:end -->`, failing missing end markers as `truncated`, and strip `<!-- synth:end -->` cleanly before publishing.
  3. For generation outcomes, require an `applies` or `not-applicable` declaration with a one-sentence reason for every `Q-1..Q-9`, failing omissions as `malformed`.
  4. Ignore any undefined outcome key (such as `"score"` or self-ratings), emit warning `ignored-field`, and guarantee no gate reads self-scores or completeness claims.
  5. Implement per-document finding allocation (`<doc-id6>.F<nn>`, monotonically allocated, never reused) with required fields (`id`, `severity` in `review_findings.SEVERITIES`, `class` in `correctness|completeness|consistency|contract|security|feasibility|clarity|style`, `affects`, `evidence`, `remedy`, `disposition` in `open|fixed|rejected|deferred|duplicate|superseded`, and `history`). Determine materiality exclusively via `review_findings.is_gating(severity, config.findings_gate_threshold(repo)) and finding_class != "style"`. Validate revise dispositions (`fixed` with section, `rejected` with rationale, `deferred` with open-question id).
  6. Implement `validate_companion_files(companion_dir)` validating every companion JSON file (`synth_schema: 1`) against the shipped schemas and returning structured `companion-invalid` diagnostics with paths for `status --verbose` and `finalize`.
  - Depends on: E-01
  - Expected outcome: `synth_outcome.py` enforces strict envelope, digest, end-marker, objective, finding, materiality, and companion schema contracts while ignoring self-scores.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_templates_and_outcome.py`, run full verification, and commit path-scoped (`37jip-mej96 R-22`, `37jip-mej96 R-23`, `37jip-mej96 R-28`, `37jip-mej96 R-28a`, `37jip-mej96 R-32`, `37jip-mej96 R-33`, `37jip-mej96 R-39`, `37jip-mej96 R-82`).
  1. Create `tests/test_synth_templates_and_outcome.py` (marked `pytestmark = pytest.mark.core`) proving:
     - missing `<!-- synth:end -->` fails as `truncated` and published text never retains the end marker;
     - outcome with mismatched `input_digest` fails as `malformed` and mismatched document `sha256` fails as `truncated`;
     - outcome omitting any `Q-1..Q-9` fails as `malformed`, and every rendered generation prompt includes the three repository constraints;
     - template override leaving `{{brief}}` unfilled fails before launch with `template-unfilled`, and override stripping the data-block rule fails with `template-unsafe`;
     - brief containing the run's `SYNTH-DATA` delimiter fails with `delimiter-collision`, and prompt-injection text inside data blocks produces no command execution;
     - `"score": 10` in an outcome emits warning `ignored-field` with identical gating to the same outcome without `"score"`;
     - findings allocation enforces all required fields, unique non-reused `<doc-id6>.F<nn>` IDs, and materiality driven by `config.findings_gate_threshold(repo)` (default `high` vs `medium`, excluding `style`);
     - companion JSON validator flags missing/corrupt companion fields with `companion-invalid`.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 80kev-sec91 -- <paths>`.
  - Depends on: E-02, E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/data/` holds package-bundled markdown and TOML assets loaded via `importlib.resources` / `Path(__file__).parent / "data"`.
- `review_findings.SEVERITIES` is `('low', 'medium', 'high', 'blocker')`, `config.findings_gate_threshold(repo)` defaults to `'high'`, and `review_findings.is_gating` applies it.
- Pure-stdlib validation (no external JSON Schema dependency) matches `D138`/`D139` and existing schema validators in `question_schema.py` and `runner_profiles.py`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `review_findings.SEVERITIES`, `review_findings.is_gating`, `config.findings_gate_threshold` | Reusing the repository's single severity enum and gate threshold keeps synth materiality aligned with repo policy (`37jip-mej96` FND-18, `R-33`). |
| F-02 | `agent_workflows/data/` | Placing templates under `agent_workflows/data/synth/templates/` and schemas under `agent_workflows/data/synth/schemas/` ensures wheel packaging picks up all assets via package data. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create the eight v1 prompt templates and companion/outcome JSON schemas under `agent_workflows/data/synth/`.
2. `E-02`: Create `agent_workflows/synth_templates.py` with override resolution, `SYNTH-DATA` delimiter isolation, and pre-dispatch validation.
3. `E-03`: Create `agent_workflows/synth_outcome.py` with envelope/digest/end-marker validation, `Q-1..Q-9` checks, finding allocation, materiality, and companion validation.
4. `E-04`: Add `tests/test_synth_templates_and_outcome.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Tpl["Packaged template or policy override"] --> Render["Insert data inside SYNTH-DATA blocks"]
    Render --> Collide{"Delimiter collision?"}
    Collide -->|Yes| ErrCol["Refuse: delimiter-collision"]
    Collide -->|No| PreCheck{"Filled, closed, safe, in budget?"}
    PreCheck -->|No| ErrTpl["Refuse: template-unfilled or template-unsafe"]
    PreCheck -->|Yes| Store["Write rendered prompt to companion"]
    Store --> Out["Validate outbox outcome.json + end marker"]
    Out --> Digest{"run, dispatch, input_digest, sha256 match?"}
    Digest -->|No| FailOut["Fail: malformed or truncated"]
    Digest -->|Yes| Findings["Allocate F<nn>, check Q-1..Q-9, strip end marker"]
```

## Deferred / out of scope (with reason)

- External `import --returns` manifest adoption (which consumes `synth_outcome.py` envelope validation) is owned by sibling child `18piz-mus56` (Order 10).
  - Carrier: 18piz-mus56
- Matrix provenance checks, oscillation detection, and research claims/origins validation are owned by sibling children `32fir-xak20` (Order 08) and `46cap-zar80` (Order 09).
  - Carrier: 32fir-xak20

## Scope check

- Over-scope: none. Only package data under `agent_workflows/data/synth/**`, two new modules, and one test file are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_templates_and_outcome.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_templates.py agent_workflows/synth_outcome.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` prompt, isolation, envelope, and finding requirements (`R-22`, `R-23`, `R-28`, `R-28a`, `R-32`, `R-33`, `R-39`, `R-82`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_templates_and_outcome.py` confirming all eight v1 templates load cleanly and every rendered generation prompt includes `Q-1..Q-9` and the three repository constraints (`37jip-mej96 AC-61`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_templates_and_outcome.py` confirming: (a) template override with unfilled `{{brief}}` refuses with `template-unfilled` and override stripping the data-block rule refuses with `template-unsafe` before any launch (`37jip-mej96 AC-62`); and (b) brief containing the run's delimiter refuses with `delimiter-collision` and injection text inside data blocks triggers zero command execution (`37jip-mej96 AC-45`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_templates_and_outcome.py` confirming: (a) missing `<!-- synth:end -->` fails as `truncated` and published text omits the end marker (`37jip-mej96 AC-18`); (b) mismatched `input_digest` fails as `malformed` and mismatched document `sha256` fails as `truncated` (`37jip-mej96 AC-93`); (c) missing `Q-1..Q-9` declaration fails as `malformed` (`37jip-mej96 AC-61`); (d) `"score": 10` emits `ignored-field` with identical gating (`37jip-mej96 AC-25`); and (e) findings carry all required fields, unique non-reused IDs, and materiality tracking `config.findings_gate_threshold` (`37jip-mej96 AC-21`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_templates_and_outcome.py`, `python3 -m mypy agent_workflows/synth_templates.py agent_workflows/synth_outcome.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 80kev-sec91`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `28quq-num96` and `38cay-zon70` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 80kev-sec91`): `agent_workflows/data/synth/**`, `agent_workflows/synth_templates.py`, `agent_workflows/synth_outcome.py`, `tests/test_synth_templates_and_outcome.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 80kev-sec91 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 80kev-sec91 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

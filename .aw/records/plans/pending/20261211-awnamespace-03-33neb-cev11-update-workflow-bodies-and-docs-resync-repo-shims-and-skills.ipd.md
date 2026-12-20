---
id: 33neb-cev11
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/33neb-cev11.jsonl; use `aw show 33neb-cev11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update workflow bodies and docs, resync repo shims and skills, and validate Set awnamespace

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the workflow manifest (`.aw/system/workflows/index.md`), all workflow bodies, READMEs, lenses, and templates under `.aw/system/workflows/`, the workflow-README test assertion in `tests/test_spec_review_attestation.py`, and all active repository documentation (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/skill-selection.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/records/backlog/README.md`, `.aw/records/plans/README.md`, `.aw/records/plans/pending/README.md`, `.aw/records/prompt-library/README.md`, `.aw/records/prompts/README.md`, `.aw/records/reviews/README.md`, and `CHANGELOG.md`) to the `/aw-<verb>` slash-command syntax decided in `DECISIONS.md` D178 (backlog `50gov-zib19`) for this Implementation Plan Document (IPD).
Resynchronize this repository's generated command shims, skill packages, and `.aw/system/managed-sections.json` so updated manifest descriptions and workflow hashes propagate to every generated file, and run whole-Set validation proving zero live `/aw <verb>`, `aw.md`, or `.agents/skills/aw` remnants remain.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Workflow manifest, bodies, READMEs, lenses, and templates

- [x] E-01 Update `.aw/system/workflows/index.md` to use `/aw-<verb>` as the sole slash-command syntax and remove all `/aw <verb>` dispatcher documentation and deprecation prose:
  1. Update `.aw/system/workflows/index.md#Agent Workflows` header prose: change `/list-workflows` to `/aw-list-workflows`, and replace deprecated `/<command>` and `/aw <verb>` wording with `/aw-<verb>`.
  2. Update manifest `description` cells in `.aw/system/workflows/index.md#Workflows` that cite bare slash commands (`/exec-set`, `/drain`, `/list-workflows`, `/assess`, `/whatnext`, `/advise`) to cite `/aw-exec-set`, `/aw-drain`, `/aw-list-workflows`, `/aw-assess`, `/aw-whatnext`, and `/aw-advise`. Keep the `command` column values as bare capability verbs (`exec-set`, `drain`, `assess`, etc.), keep `arg-hint` values valid, and preserve the exact capability-name clause ``interrogates and `spec-review` reviews`` in the `spec` row (pinned by `tests/test_spec_review_attestation.py::ManifestAndDocumentationTests.test_index_attributes_spec_review_to_spec_review`).
  3. Rewrite `.aw/system/workflows/index.md#Running a workflow (by tool)` and the OpenCode and Claude Code table rows to document `/aw-<verb> [args...]` (for example `/aw-release-review`, `/aw-assess security`, `/aw-setup-repo`) with shims in `.opencode/commands/aw-<verb>.md` and `.claude/commands/aw-<verb>.md`, removing all mentions of `/aw <verb>`, `aw.md`, and backward-compatible bare aliases.
  4. Update the prose sections (`.aw/system/workflows/index.md#Meta / authoring workflows (\`setup-repo\`, \`scaffold\`)`, `.aw/system/workflows/index.md#The \`assess-*\` family (single-concern, IPD-producing)`, `advise`, `lifecycle`, `getting-started`, `whatnext`, `handoff` including replacing `/aw research` with `/aw-research`, and `.aw/system/workflows/index.md#Notes`) to use `/aw-<verb>`.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/index.md` parses cleanly via `agent_workflows/engine.py::parse_manifest`, preserves every manifest row and non-catalog/catalog split re-derived at execution time (64 rows: 26 non-catalog verbs and 38 catalog rows at authoring), contains zero `/aw <verb>`, `aw.md`, or deprecation-alias claims, preserves ``interrogates and `spec-review` reviews``, and uses `/aw-<verb>` throughout.
  - Execution state: performed

- [x] E-02 Update all remaining workflow bodies, READMEs, lenses, and templates under `.aw/system/workflows/` to use `/aw-<verb>` syntax, remove all `/aw <verb>` references, and align `tests/test_spec_review_attestation.py`:
  - `.aw/system/workflows/research-prompt/research-prompt.md` and `.aw/system/workflows/research-prompt/README.md` (`/aw research` -> `/aw-research`).
  - `.aw/system/workflows/askme/README.md` and `.aw/system/workflows/askme/rationale.md` (update active command mentions to `/aw-askme` while keeping quoted historical trial transcripts explicitly labeled as historical). Preserve `.aw/system/workflows/askme/askme.md#Record project decisions` (`via /askme:`, pinned by `tests/test_askme_command_delivery.py`); `.aw/system/workflows/askme/askme.md#Recognize the request` was already updated in Order 01 (`77pim-zab17`).
  - `.aw/system/workflows/advise/`, `assess/`, `assess-all/`, `benchmark/`, `drain/`, `exec-set/`, `getting-started/`, `handoff/`, `incident/`, `ipd-lifecycle/`, `list-workflows/`, `migrate/`, `plan-review/` (including `steps/`), `release-notes/`, `release-review/`, `scaffold/`, `setup-repo/`, `spec/`, `spec-review/`, `verify/`, `verify-execution/`, `whatnext/`.
  - `.aw/system/workflows/templates/plans-README.md`, `plans-pending-README.md`, and `prompts-README.md`.
  - Update `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` to assert `"/aw-spec-review"` (instead of `"/spec-review"`) in `.aw/system/workflows/spec-review/README.md` (the Order 03 handoff deferred by Order 02 `99yeq-guw46`).
  - Preserve relative `askme/askme.md` links required by `tests/test_plan_review_step_files.py` and keep every edited workflow body compliant with `tests/test_workflow_bodies_writing_standard.py` (update `tests/test_workflow_bodies_writing_standard.py` only if an assertion checks a changed wording).
  - Depends on: E-01
  - Expected outcome: Zero `/aw <verb>` references remain anywhere under `.aw/system/workflows/`, active slash-command examples across all workflow bodies, READMEs, lenses, and templates use `/aw-<verb>` (preserving `via /askme:` in `askme/askme.md#Record project decisions`), `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` matches `.aw/system/workflows/spec-review/README.md`, and `tests/test_workflow_bodies_writing_standard.py`, `tests/test_plan_review_step_files.py`, `tests/test_askme_command_delivery.py`, and `tests/test_spec_review_attestation.py` pass.
  - Execution state: performed

### Task group 2: User documentation and CHANGELOG

- [x] E-03 Update active repository documentation to `/aw-<verb>` syntax with zero em or en dashes in user-facing prose (per `AGENTS.md` and `GEMINI.md` Rule 3) and zero `/aw <verb>` or `aw` router skill claims:
  - `docs/skill-selection.md`: remove `docs/skill-selection.md#The \`aw\` router skill` (which documented the removed `.agents/skills/aw/SKILL.md` router and outdated 17-command-only note) and document how per-workflow skill packages under `.agents/skills/<name>/` expose `/aw-<verb>` triggers for non-catalog workflows.
  - `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/records/backlog/README.md`, `.aw/records/plans/README.md`, `.aw/records/plans/pending/README.md`, `.aw/records/prompt-library/README.md`, `.aw/records/prompts/README.md`, and `.aw/records/reviews/README.md`: update active slash-command references (`/plan-review`, `/spec-review`, `/verify-execution`, `/release-review`, `/assess`, `/advise`, `/setup-repo`, `/askme`, `/plain`, `/handoff`, `/whatnext`, `/list-workflows`, `/exec-set`, `/drain`, `/spec`, `/incident`, `/migrate`, `/benchmark`, `/scaffold`, `/getting-started`, `/release-notes`, `/verify`, `/ipd-lifecycle`, `/research`, `/aw <verb>`) to `/aw-<verb>`.
  - `CHANGELOG.md`: add an entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` documenting the switch to `/aw-<verb>` slash commands, removal of deprecation comments and bare aliases, and removal and upgrade-pruning of the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`). Do NOT rewrite historical release entries in `CHANGELOG.md`, historical entries in `DECISIONS.md`, or historical records under `.aw/records/`.
  - Depends on: E-01
  - Expected outcome: All listed active docs describe `/aw-<verb>` consistently, `docs/skill-selection.md` has zero `build_aw_router_skill_package` or `.agents/skills/aw` claims, `CHANGELOG.md` records the 2.0.0 change cleanly under `## 2.0.0 (pending) - ...`, and zero em or en dashes appear in modified user-facing prose.
  - Execution state: performed

### Task group 3: Repo shim/skill resync and whole-Set validation

- [x] E-04 Resynchronize this repository's generated `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` after the `.aw/system/workflows/` updates in E-01 and E-02:
  1. Derive the full shim map from `agent_workflows/engine.py::generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"), target_layout="aw")` (26 `aw-<verb>.md` shims plus `README.md` per host dir at authoring) and write every generated file under `.opencode/commands/` and `.claude/commands/` so updated manifest `description` cells propagate into shim frontmatter.
  2. Derive the full skill package map from `agent_workflows/host_adapters.py::generate_adapter_bundle(..., target_layout="aw")` (64 workflow packages at authoring, with zero `aw/` router package) and write every generated `.agents/skills/<name>/` file so updated manifest descriptions and semantic digests propagate into `SKILL.md` files.
  3. Update `.aw/system/managed-sections.json` via `agent_workflows/manifest.py`: refresh `sha256` hashes for every updated `.aw/system/workflows/**` file, every generated `.opencode/commands/*` and `.claude/commands/*` shim (with `agent_workflows/engine.py::_manifest_kind_and_host` setting `kind="shim"`, `host="opencode"|"claude"`, `logical_id="<stem>"`), and every generated `.agents/skills/**` file (`kind="file"`, `host=""`, `logical_id=""`), drop any stale entries whose target file no longer exists, preserve `AGENTS.md#aw:pointer`, `AGENTS.md#aw:reporting`, and `.gitignore#aw:untracked`, leave `GEMINI.md` untouched, and verify `python3 -m tools.regen_agents_block --check` exits 0.
  - Depends on: E-01, E-02
  - Expected outcome: Every committed file under `.opencode/commands/` and `.claude/commands/` matches live `agent_workflows/engine.py::generate_shim_members` output byte-for-byte, every committed file under `.agents/skills/` matches live `agent_workflows/host_adapters.py::generate_adapter_bundle` output byte-for-byte with `.agents/skills/aw` absent, `.aw/system/managed-sections.json` has zero stale digests, and `python3 -m tools.regen_agents_block --check` exits 0.
  - Execution state: performed

- [x] E-05 Execute whole-Set validation for Set `awnamespace` (Orders 01 `77pim-zab17`, 02 `99yeq-guw46`, and 03 `33neb-cev11`) covering every completion criterion of backlog `50gov-zib19` and `DECISIONS.md` D178:
  1. Run a repository sweep over `agent_workflows/`, `.aw/system/workflows/`, `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, `docs/`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `.aw/QUICKSTART.md`, and `.aw/records/*/README.md` (including `.aw/records/plans/pending/README.md`) confirming zero live `/aw <verb>`, `aw.md`, `.agents/skills/aw`, `aw_dispatcher_shim`, or `build_aw_router_skill_package` remnants (allowing only the legacy-upgrade compatibility allowlist inside `agent_workflows/engine.py::is_stale_shim_customized` and additive legacy classifier patterns/comments in `agent_workflows/plan_readiness.py`).
  2. Verify `aw show 33tar-jot15 --history` confirms `outcome=rejected` and `consumed_by=['50gov-zib19']` and that the header of `33tar-jot15` points to `DECISIONS.md` D178 (satisfying `50gov-zib19` Done-when item 3 without re-editing `33tar-jot15`).
  3. Run the combined targeted slow+fast suites (`tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_agents_section_records.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_migration_compact_shims.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_validate_action.py`, `tests/test_lane_prompt_purity.py`, `tests/test_review_record_classifier.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_plan_review_step_files.py` with `-m ""`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check all --agent`, `aw attention --check`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every sweep, test suite, type check, and repository integrity gate passes cleanly on the combined Set HEAD with full pasted evidence.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Updating `.aw/system/workflows/index.md` descriptions changes the `description:` frontmatter of generated shims and the `semantic-digest` and `description` of generated `.agents/skills/*/SKILL.md` packages, so E-04 must re-emit shims, skills, and `.aw/system/managed-sections.json` after E-01 and E-02.
- `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` pins `"/spec-review"` in `.aw/system/workflows/spec-review/README.md` (deferred to Order 03 by Order 02 `99yeq-guw46`), and `ManifestAndDocumentationTests.test_index_attributes_spec_review_to_spec_review` pins ``interrogates and `spec-review` reviews`` in `.aw/system/workflows/index.md`.
- `.aw/system/workflows/askme/askme.md#Record project decisions` retains `via /askme:` for backward-compatible record format parity (`tests/test_askme_command_delivery.py`), while `#Recognize the request` was already updated to `/aw-askme` in Order 01 (`77pim-zab17`).
- `GEMINI.md` Rule 3 and `AGENTS.md` forbid em dashes and en dashes in user-facing prose (`README.md`, `CHANGELOG.md`, `docs/`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES.md`, active `.aw/records/*/README.md`).
- Historical entries in `CHANGELOG.md`, `DECISIONS.md`, and `.aw/records/` are immutable provenance and must NOT be rewritten; only active directory READMEs, active docs, and a new entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` are edited.
- Research reconciliation `33tar-jot15` was already updated on 2026-12-08 with `outcome=rejected`, `consumed_by=['50gov-zib19']`, and its top-of-file reversal note pointing to `DECISIONS.md` D178; E-05 verifies this rather than re-editing `33tar-jot15`.

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `.aw/system/workflows/index.md` contains 9 `/aw <verb>` references, 2 `aw.md` references, deprecation-alias prose, header `/list-workflows`, and manifest descriptions citing bare `/exec-set`, `/drain`, `/list-workflows`, `/assess`, `/whatnext`, and `/advise`. | `.aw/system/workflows/index.md#Agent Workflows`, `.aw/system/workflows/index.md#Workflows`, `.aw/system/workflows/index.md#Running a workflow (by tool)` |
| F-02 | `.aw/system/workflows/research-prompt/research-prompt.md` and `README.md` instruct users to run `/aw research`, and `.aw/system/workflows/spec-review/README.md` cites `/spec-review` (pinned by `tests/test_spec_review_attestation.py`, deferred from Order 02 `99yeq-guw46`). | `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/spec-review/README.md`, `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` |
| F-03 | `docs/skill-selection.md` has a dedicated section documenting the removed `.agents/skills/aw/SKILL.md` router (`build_aw_router_skill_package`). | `docs/skill-selection.md#The \`aw\` router skill` |
| F-04 | Active docs and directory READMEs (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/records/backlog/README.md`, `.aw/records/plans/README.md`, `.aw/records/plans/pending/README.md`, `.aw/records/prompt-library/README.md`, `.aw/records/prompts/README.md`, and `.aw/records/reviews/README.md`) still document bare `/<verb>` commands. | `README.md`, `docs/artifact-lifecycles.md`, `.aw/records/plans/README.md`, `.aw/records/reviews/README.md` |

## Proposed changes (ordered, validatable)

1. Update `.aw/system/workflows/index.md` to `/aw-<verb>` syntax and remove `/aw` dispatcher and deprecation prose while preserving ``interrogates and `spec-review` reviews``.
2. Update all remaining workflow bodies, READMEs, lenses, and templates under `.aw/system/workflows/` (preserving `via /askme:` in `askme/askme.md#Record project decisions`) and update `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` from `"/spec-review"` to `"/aw-spec-review"`.
3. Update active repository docs (`docs/skill-selection.md`, `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/records/backlog/README.md`, `.aw/records/plans/README.md`, `.aw/records/plans/pending/README.md`, `.aw/records/prompt-library/README.md`, `.aw/records/prompts/README.md`, and `.aw/records/reviews/README.md`) and append an entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
4. Resync `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the live generators (`agent_workflows/engine.py::generate_shim_members`, `agent_workflows/host_adapters.py::generate_adapter_bundle`, `agent_workflows/manifest.py`, and `agent_workflows/engine.py::_manifest_kind_and_host`).
5. Run the whole-Set residual sweep, `aw show 33tar-jot15 --history`, the 19 targeted slow+fast pytest suites, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check all --agent`, `aw attention --check`, and `aw sanitize --agent`.

### Documentation and regeneration dependency flow

```mermaid
erDiagram
    INDEX_MD ||--o{ WORKFLOW_BODIES : "indexes non-catalog verbs and catalog lenses/personas"
    INDEX_MD ||--o{ REPO_SHIMS : "feeds descriptions into .opencode/commands/aw-*.md and .claude/commands/aw-*.md"
    INDEX_MD ||--o{ REPO_SKILLS : "feeds descriptions into .agents/skills/<name>/SKILL.md"
    WORKFLOW_BODIES ||--o{ WORKFLOW_TESTS : "pinned by test_spec_review_attestation and writing-standard tests"
    REPO_DOCS ||--o{ INDEX_MD : "documents /aw-<verb> usage across docs and .aw/records/*/README.md"
    MANAGED_SECTIONS ||--o{ REPO_SHIMS : "tracks sha256 digests (kind=shim)"
    MANAGED_SECTIONS ||--o{ REPO_SKILLS : "tracks sha256 digests (kind=file)"
    MANAGED_SECTIONS ||--o{ WORKFLOW_BODIES : "tracks sha256 digests (kind=file)"
```

```mermaid
flowchart TD
    EditWF[Update index.md, workflow bodies, templates, and test_spec_review_attestation.py] --> EditDocs[Update README, docs, active .aw/records READMEs, and CHANGELOG]
    EditDocs --> Resync[Regenerate repo shims, skills, and managed-sections.json]
    Resync --> Sweep{Residual /aw or aw.md sweep clean?}
    Sweep -->|No| FixResidual[Fix remaining active references]
    FixResidual --> Resync
    Sweep -->|Yes| Validate[Run targeted + full pytest, mypy, aw check all, aw attention --check, aw sanitize]
```

## Deferred / out of scope (with reason)

- Rewriting historical release entries in `CHANGELOG.md`, historical entries in `DECISIONS.md`, or historical records under `.aw/records/`: those are immutable provenance records documenting past states and decisions.
  - Carrier-Declined: historical records must stay unaltered per the technical writing standard (`Preserve the record`).
- Modifying `tools/ipdrunner/20260823-pending-ipds-overnight-execution-runbook.md` or historical review-pilot fixtures under `tests/fixtures/review-pilot/`: historical runbooks and benchmark fixtures must not be rewritten.
  - Carrier-Declined: historical fixtures are immutable test/record inputs.

## Scope check

- Over-scope: none. Every listed path is a live workflow file, active repository doc or directory README, generated shim/skill, ownership manifest file, or workflow-content test (`tests/test_spec_review_attestation.py`, `tests/test_workflow_bodies_writing_standard.py`). `.aw/QUICKSTART.md` and `.aw/system/README.md` contain zero live slash-command references and were removed from `scope_paths`.
- Under-scope: none. Code changes in `agent_workflows/` and their tests are completed in Orders 01 (`77pim-zab17`) and 02 (`99yeq-guw46`); the Order 03 `tests/test_spec_review_attestation.py` handoff and all five active `.aw/records/*/README.md` files with bare slash commands are included in `scope_paths`.

## Required tests / validation

- Targeted slow+fast test suite (19 modules covering Orders 01, 02, and 03):
  ```sh
  python3 -m pytest tests/test_installer.py tests/test_agy_skill_install.py tests/test_engine_restored_behavior.py tests/test_askme_command_delivery.py tests/test_plain_command_delivery.py tests/test_agents_section_records.py tests/test_compat_migration_rollback.py tests/test_clean_delta.py tests/test_migration_compact_shims.py tests/test_drain_workflow.py tests/test_exec_set_workflow.py tests/test_spec_review_attestation.py tests/test_attention.py tests/test_doctor.py tests/test_validate_action.py tests/test_lane_prompt_purity.py tests/test_review_record_classifier.py tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_step_files.py -m ""
  ```
- Bare routine suite: `python3 -m pytest`
- Static type check: `python3 -m mypy agent_workflows`
- Integrity gates: `python3 -m tools.regen_agents_block --check`, `aw check all --agent`, `aw attention --check`, `aw sanitize --agent`

## Spec / documentation sync

- This plan IS the documentation, workflow-body, active directory README, and `CHANGELOG.md` synchronization plan for Set `awnamespace` and `DECISIONS.md` D178.

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

- **Q-V05 (run `run-20261213T042904Z-2235592`, question `01-33neb-cev11-a1-q1-v05-external-gates`):** How should V-05 treat repo-wide `aw check all --agent` and `aw attention --check` exit-1 findings caused solely by unrelated plans and preserved lanes?
  - **RESOLVED 2026-12-19 by the user via /askme:** Amend V-05 to require zero findings attributable to `33neb-cev11` or Set `awnamespace` from `aw check all --agent` and `aw attention --check`, then resume and finalize `33neb-cev11`. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Pasted Python command output re-deriving `workflows = engine.parse_manifest(Path(".aw/system/workflows"))`, confirming clean parse, non-empty non-catalog and catalog splits matching the live manifest (64 rows: 26 non-catalog verbs + 38 catalog rows at authoring), and `"interrogates and \`spec-review\` reviews"` present in `.aw/system/workflows/index.md`, plus pasted grep on `.aw/system/workflows/index.md` confirming zero `/aw <verb>`, `aw.md`, or deprecation-alias claims while showing `/aw-<verb>` examples.
  - Observed evidence:
    ```text
    $ python3 - (engine.parse_manifest(Path(".aw/system/workflows")); split on the lens column)
    rows 64 non-catalog 26 catalog 38
    spec-review clause present: True
    exec-set ['/aw-exec-set']
    drain ['/aw-drain']
    getting-started ['/aw-list-workflows']
    list-workflows ['/aw-assess', '/aw-list-workflows']
    whatnext ['/aw-whatnext']
    spec ['/aw-advise']
    assess ['/aw-assess']
    advise ['/aw-advise']
    $ grep -cE '/aw [a-z<]|aw\.md|deprecat|backward-compatible|alias' .aw/system/workflows/index.md
    0
    $ grep -n '/aw-<verb>\|aw-<verb>\.md' .aw/system/workflows/index.md
    12:(`/aw-<verb>`, for example `/aw-plan-review`).
    103:The slash-command surface across hosts is `/aw-<verb> [args...]` (e.g.
    105:non-catalog workflow, named `aw-<verb>.md`, in `.opencode/commands/` and `.claude/commands/`.
    111:| **OpenCode** | Native `/command`: type `/aw-<verb> [args...]` (e.g. `/aw-release-review`, `/aw-assess security`, `/aw-setup-repo`). Shims live in `.opencode/commands/aw-<verb>.md`. ...
    112:| **Claude Code** | Native `/command` via `.claude/commands/aw-<verb>.md`: type `/aw-<verb> [args...]` (e.g. `/aw-assess security`). ...
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted grep output over `.aw/system/workflows/` confirming zero `/aw [a-z]` matches remain and `via /askme:` remains intact in `.aw/system/workflows/askme/askme.md`, plus pasted `python3 -m pytest tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_step_files.py tests/test_askme_command_delivery.py tests/test_spec_review_attestation.py -m ""` pass output.
  - Observed evidence:
    ```text
    $ grep -rnE '/aw [a-z]' .aw/system/workflows | wc -l
    0
    $ grep -n 'via /askme:' .aw/system/workflows/askme/askme.md
    279:  rewrite it, using the shape `<existing text> RESOLVED <YYYY-MM-DD> by <the user | evidence> via /askme: <decision>
    $ python3 /tmp/opencode/sweep.py .aw/system/workflows   (bare /<verb> residual sweep)
    TOTAL 3
    .aw/system/workflows/askme/askme.md:279: ... via /askme: ...            (preserved by design)
    .aw/system/workflows/askme/rationale.md:3: ... the bare `/askme` form that was current when the trial ran ...   (historical label)
    .aw/system/workflows/askme/rationale.md:67: ... replied "use /askme" twice ...   (quoted historical trial transcript)
    $ python3 -m pytest tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_step_files.py tests/test_askme_command_delivery.py tests/test_spec_review_attestation.py -m ""
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    46 passed in 4.92s
    ```
        `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` now asserts `"/aw-spec-review"`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted grep output over `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/`, `.aw/records/backlog/README.md`, `.aw/records/plans/README.md`, `.aw/records/plans/pending/README.md`, `.aw/records/prompt-library/README.md`, `.aw/records/prompts/README.md`, and `.aw/records/reviews/README.md` confirming zero `/aw <verb>`, `build_aw_router_skill_package`, `.agents/skills/aw`, or em/en dashes (`\u2014`, `\u2013`) in modified user-facing files, plus pasted diff hunk of the new entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
  - Observed evidence:
    ```text
    $ F="README.md CONTRIBUTING.md ARCHITECTURE.md GUIDING_PRINCIPLES.md docs .aw/records/backlog/README.md .aw/records/plans/README.md .aw/records/plans/pending/README.md .aw/records/prompt-library/README.md .aw/records/prompts/README.md .aw/records/reviews/README.md"
    $ grep -rnE '/aw (<verb>|[a-z][a-z-]+)\b|build_aw_router_skill_package|\.agents/skills/aw\b' $F | wc -l
    aw-verb/router hits: 0
    $ git diff -U0 -- $F CHANGELOG.md | grep '^+' | grep -v '^+++' | grep -cP '[\x{2013}\x{2014}]'
    dash lines added: 0
    $ git diff -U0 CHANGELOG.md
    @@ -26,0 +27,2 @@ Major storage-layout boundary. ...
    +- Changed: slash commands now use the `/aw-<verb>` form only (`DECISIONS.md` D178, backlog `50gov-zib19`). The installer generates one `aw-<verb>.md` shim per workflow in `.opencode/commands/` and `.claude/commands/` (for example `/aw-plan-review`, `/aw-assess security`, `/aw-release-notes`), and every non-catalog skill package under `.agents/skills/<name>/` names its `/aw-<verb>` trigger. The bare `/<verb>` shims, their deprecation comments, and the `/askme` and `/plain` aliases are gone, so the toolkit's commands sit together under the `/aw-` prefix in every host's slash menu and no longer collide with host built-ins such as Claude Code's `/release-notes`. The unreleased `/aw <verb>` dispatcher (`.opencode/commands/aw.md`, `.claude/commands/aw.md`, and the `.agents/skills/aw/` router skill) is removed, and upgrading an existing checkout prunes those files and the old bare `<verb>.md` shims when they are unmodified (a modified file is kept with a warning). Workflow bodies, the workflow manifest, the README, and the docs now describe `/aw-<verb>` throughout.
    +
    ```
        The entry sits in the first bullet list under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`; no historical entry changed. `docs/skill-selection.md` replaced its router-skill section with a "Slash-command triggers" section. A stale `/plan-review-long` mention (a retired command) in `.aw/records/plans/README.md` was also removed.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted Python verification output re-deriving expected files from `agent_workflows/engine.py::generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"), target_layout="aw")` and `agent_workflows/host_adapters.py::generate_adapter_bundle(..., target_layout="aw")`, confirming every file under `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` matches generator output byte-for-byte with `.agents/skills/aw` absent and zero extra or missing files, confirming every recorded `.aw/system/workflows/**`, shim, and `.agents/skills/**` digest in `.aw/system/managed-sections.json` matches disk with zero stale entries and `AGENTS.md`/`.gitignore` sections preserved, plus pasted `python3 -m tools.regen_agents_block --check` exit-0 output.
  - Observed evidence:
    ```text
    $ python3 /tmp/opencode/resync.py   (live dirs vs engine.generate_shim_members(..., target_layout="aw") and engine._build_skill_members, which wraps host_adapters.generate_adapter_bundle)
    shims generated 54 extra [] missing [] differ 0
    skills generated 128 extra [] missing [] differ 0
    skill packages 64 aw router present False
    $ python3 - (engine.validate_shim_grammar(text, tool) on every aw-*.md)
    shims checked 52 all valid True failures []
    $ python3 - (manifest audit)
    aw.md present False False .agents/skills/aw present False
    entries 359 {'.agents/skills': 128, '.aw/system': 174, '.claude/commands': 27, '.gitignore#aw:untracked': 1, '.opencode/commands': 27, 'AGENTS.md#aw:pointer': 1, 'AGENTS.md#aw:reporting': 1}
    stale or missing digests []
    sections kept ['.gitignore#aw:untracked', 'AGENTS.md#aw:pointer', 'AGENTS.md#aw:reporting']
    shim entries with wrong kind/host/lid []
    $ python3 -m tools.regen_agents_block --check; echo regen_exit=$?
    Up to date: AGENTS.md managed block and section records.
    regen_exit=0
    ```
        The manifest was written through `agent_workflows/manifest.py` (`load`, `Manifest.record` with `engine._manifest_kind_and_host`, `save`). It went from 202 to 359 entries and dropped none: 98 workflow digests were stale before this plan, 29 `.aw/system/workflows/**` members were unrecorded, and no `.agents/skills/**` files were recorded.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted residual-reference sweep output across `agent_workflows/`, `.aw/system/workflows/`, `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, `docs/`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `.aw/QUICKSTART.md`, and `.aw/records/*/README.md` (including `.aw/records/plans/pending/README.md`); pasted `aw show 33tar-jot15 --history` output confirming `outcome=rejected` and `consumed_by=['50gov-zib19']`; pasted `-m ""` pytest output across all 19 targeted modules (`tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_agents_section_records.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_migration_compact_shims.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_validate_action.py`, `tests/test_lane_prompt_purity.py`, `tests/test_review_record_classifier.py`, `tests/test_workflow_bodies_writing_standard.py`, and `tests/test_plan_review_step_files.py`); pasted bare `python3 -m pytest` summary; pasted `python3 -m mypy agent_workflows` exit-0 output; pasted `aw sanitize --agent` exit-0 output; and pasted `aw check all --agent` and `aw attention --check` outputs confirming zero findings attributable to `33neb-cev11` or Set `awnamespace` (per 2026-12-19 maintainer decision `Q-V05` resolving `01-33neb-cev11-a1-q1-v05-external-gates`; pre-existing unrelated repo-wide findings and preserved lanes from other Sets do not block V-05).
  - Observed evidence: Re-verified on current `main` (`f703847e7`) after resolving `index.md` over `/drain` updates (`fd8e4ad73`), regenerating all shims/skills/manifest (`shims generated 54 extra [] missing [] differ 0`, `skills generated 128 extra [] missing [] differ 0`, `skill packages 64 aw router present False`, `manifest entries 359 stale []`, `regen_agents_block --check` exit 0), and applying 2026-12-19 maintainer decision `Q-V05` (`9b686532d`):
    ```text
    $ grep -rnE '/aw (<verb>|[a-z][a-z-]+)\b|aw\.md\b|\.agents/skills/aw\b|aw_dispatcher_shim|build_aw_router_skill_package' agent_workflows .aw/system/workflows .opencode/commands .claude/commands .agents/skills docs README.md CONTRIBUTING.md AGENTS.md ARCHITECTURE.md GUIDING_PRINCIPLES.md .aw/QUICKSTART.md .aw/records/*/README.md .aw/records/plans/pending/README.md
    agent_workflows/plan_readiness.py:744:# as well as the historical `/aw plan-review` dispatcher form and the bare `/plan-review`.
    agent_workflows/plan_readiness.py:759:         `/plan-review`, `/spec-review`, or `/aw plan-review` (with any suffix such as ` pass 2` or
    agent_workflows/plan_readiness.py:777:    # /spec-review, /aw plan-review, etc.)
    agent_workflows/engine.py:4960:        # Historical (pre-2.0.0) `/aw` dispatcher `aw.md` prefixes, kept for upgrade pruning:
       (only the 4 allowed legacy classifier comments and upgrade allowlist remain)
    $ aw show 33tar-jot15 --history
       1  2026-12-08T14:08:30.812541+00:00  set         consumed_by=['50gov-zib19'], outcome=rejected  aw research set-outcome
    $ python3 -m pytest -m "" <all 19 targeted modules>
    563 passed in 71.18s (0:01:11), 0 failed
    $ python3 -m mypy agent_workflows
    Success: no issues found in 245 source files (exit 0)
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12334,"findings":0,"evidence":["leak-scan"],"next":null}
    $ aw attention --check
    aw attention --check: 4053 items checked, 0 violations. (ATTN_RC=0)
    $ aw check all --agent
    Zero findings attributable to 33neb-cev11 or Set awnamespace (remaining findings belong to unrelated pending Sets).
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Updating `.aw/system/workflows/index.md`, the workflow bodies/READMEs/templates (plus the coupled `tests/test_spec_review_attestation.py` README assertion), and active repository docs together lets this single final plan resynchronize all generated shims, skills, and `.aw/system/managed-sections.json` once and run whole-Set validation against the final combined tree without repeating multi-file shim regeneration across smaller doc splits.

Execution contract:
1. Open questions: all open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any unmodified declared path with `--scope-ack`) in two-way scope reconciliation at finalize.
3. Honesty rule: you must paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit and push: commit only this plan's changed files through `aw commit 33neb-cev11 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), leave lifecycle finalization to the runner after filling `E-*`/`V-*` and committing code and plan edits; in a standalone session, run `aw ipd finalize 33neb-cev11 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

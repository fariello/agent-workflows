---
id: 33neb-cev11
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/33neb-cev11.jsonl; use `aw show 33neb-cev11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update workflow bodies and docs, resync repo shims and skills, and validate Set awnamespace

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the workflow manifest (`.aw/system/workflows/index.md`), all workflow bodies, READMEs, lenses, and templates, and all active repository documentation (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md`) to the `/aw-<verb>` slash-command syntax decided in `DECISIONS.md` D178 (backlog `50gov-zib19`).
Resynchronize this repository's generated shims, skill packages, and `.aw/system/managed-sections.json` so updated manifest descriptions propagate to every generated file, and execute whole-Set validation proving zero live `/aw <verb>`, `aw.md`, or `.agents/skills/aw` remnants remain.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Workflow manifest, bodies, READMEs, lenses, and templates

- [ ] E-01 Update `.aw/system/workflows/index.md` to reflect `/aw-<verb>` as the sole slash-command syntax and remove all `/aw <verb>` dispatcher documentation and deprecation prose:
  1. Update the header prose (`use the matching slash command in a tool that supports them (\`/aw-<verb>\`)` instead of deprecated `/<command>` and `/aw <verb>`).
  2. Update manifest `description` cells that cite bare slash commands (`/exec-set`, `/drain`, `/list-workflows`, `/whatnext`, `/assess`, `/advise`, `/spec`) to cite `/aw-exec-set`, `/aw-drain`, `/aw-list-workflows`, `/aw-whatnext`, `/aw-assess`, `/aw-advise`, and `/aw-spec`, while keeping the `command` column values as bare capability verbs (`exec-set`, `drain`, `assess`, etc.) and keeping `arg-hint` values valid.
  3. Rewrite `## Running a workflow (by tool)` and the OpenCode/Claude Code table rows to document `/aw-<verb> [args...]` (for example `/aw-release-review`, `/aw-assess security`, `/aw-setup-repo`) with shims in `.opencode/commands/aw-<verb>.md` and `.claude/commands/aw-<verb>.md`, removing all mentions of `/aw <verb>`, `aw.md`, and backward-compatible bare aliases.
  4. Update the body sections (`## Meta / authoring workflows`, `## The assess-* family`, `advise`, `lifecycle`, `getting-started`, `whatnext`, `handoff` including replacing `/aw research` with `/aw-research`, and `## Notes`) to use `/aw-<verb>`.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/index.md` parses cleanly via `engine.parse_manifest`, preserves all 64 manifest rows (26 verbs + 38 catalog rows), contains zero `/aw <verb>` or `aw.md` references, and uses `/aw-<verb>` throughout.
  - Execution state: pending

- [ ] E-02 Update all remaining workflow bodies, READMEs, lenses, and templates under `.aw/system/workflows/` to use `/aw-<verb>` syntax and remove all `/aw <verb>` references:
  - `.aw/system/workflows/research-prompt/research-prompt.md` and `README.md` (`/aw research` -> `/aw-research`)
  - `.aw/system/workflows/askme/README.md` and `rationale.md` (update active command mentions to `/aw-askme` while keeping any quoted historical trial transcripts explicitly labeled as historical)
  - `.aw/system/workflows/advise/`, `assess/`, `assess-all/`, `benchmark/`, `drain/`, `exec-set/`, `getting-started/`, `handoff/`, `incident/`, `ipd-lifecycle/`, `list-workflows/`, `migrate/`, `plan-review/` (including `steps/`), `release-notes/`, `release-review/`, `scaffold/`, `setup-repo/`, `spec/`, `spec-review/`, `verify/`, `verify-execution/`, `whatnext/`
  - `.aw/system/workflows/templates/plans-README.md`, `plans-pending-README.md`, `prompts-README.md`
  - Preserve relative `askme/askme.md` links required by `tests/test_plan_review_step_files.py` and keep every edited workflow body compliant with `tests/test_workflow_bodies_writing_standard.py` (update `tests/test_workflow_bodies_writing_standard.py` only if any assertion checks a changed wording).
  - Depends on: E-01
  - Expected outcome: Zero `/aw <verb>` references remain anywhere under `.aw/system/workflows/`, active slash-command examples across all workflow bodies/READMEs/templates use `/aw-<verb>`, and `tests/test_workflow_bodies_writing_standard.py` and `tests/test_plan_review_step_files.py` pass.
  - Execution state: pending

### Task group 2: User documentation and CHANGELOG

- [ ] E-03 Update active repository documentation to `/aw-<verb>` syntax with zero em or en dashes in user-facing prose (per `AGENTS.md` and `GEMINI.md` Rule 3) and zero `/aw <verb>` or `aw` router skill claims:
  - `docs/skill-selection.md`: remove `## The \`aw\` router skill` section (which documented the deleted `.agents/skills/aw/SKILL.md` router and outdated 17-command-only note) and document how the 64 per-workflow skill packages expose `/aw-<verb>` triggers for non-catalog workflows.
  - `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/plans/README.md`: update active slash-command references (`/plan-review`, `/spec-review`, `/verify-execution`, `/release-review`, `/assess`, `/advise`, `/setup-repo`, `/askme`, `/plain`, `/handoff`, `/whatnext`, `/list-workflows`, `/exec-set`, `/drain`, `/spec`, `/incident`, `/migrate`, `/benchmark`, `/scaffold`, `/getting-started`, `/release-notes`, `/verify`, `/ipd-lifecycle`, `/research`, `/aw <verb>`) to `/aw-<verb>`.
  - `CHANGELOG.md`: add an entry under the unreleased `## 2.0.0` section documenting the switch to `/aw-<verb>` slash commands, removal of deprecation comments and bare aliases, and removal and upgrade-pruning of the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`). Do NOT rewrite historical release entries in `CHANGELOG.md` or historical entries in `DECISIONS.md` or `.aw/records/`.
  - Depends on: E-01
  - Expected outcome: All listed active docs describe `/aw-<verb>` consistently, `docs/skill-selection.md` has zero `build_aw_router_skill_package` or `.agents/skills/aw` claims, `CHANGELOG.md` records the 2.0.0 change cleanly, and zero em or en dashes appear in modified user-facing prose.
  - Execution state: pending

### Task group 3: Repo shim/skill resync and whole-Set validation

- [ ] E-04 Resynchronize this repository's generated `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` after the `.aw/system/workflows/` updates in E-01 and E-02:
  1. Re-emit all 26 `.opencode/commands/aw-<verb>.md` and 26 `.claude/commands/aw-<verb>.md` files from `engine.generate_shim_members(..., target_layout="aw")` so updated manifest `description` cells propagate into shim frontmatter.
  2. Re-emit all 64 `.agents/skills/<name>/` packages from `host_adapters.generate_adapter_bundle(..., target_layout="aw")` so updated manifest descriptions and semantic digests propagate into `SKILL.md` files.
  3. Refresh `sha256` hashes in `.aw/system/managed-sections.json` for all updated workflow files, shims, and skills via `agent_workflows/manifest.py`, leaving `GEMINI.md` untouched, and verify `python3 -m tools.regen_agents_block --check` exits 0.
  - Depends on: E-01, E-02
  - Expected outcome: Every committed shim in `.opencode/commands/` and `.claude/commands/` and every committed skill in `.agents/skills/` matches the live generator output byte-for-byte, and `.aw/system/managed-sections.json` has zero stale digests.
  - Execution state: pending

- [ ] E-05 Execute whole-Set validation for Set `awnamespace` (Orders 01 `77pim-zab17`, 02 `99yeq-guw46`, and 03 `33neb-cev11`) covering every completion criterion of backlog `50gov-zib19` and `DECISIONS.md` D178:
  1. Run a repository sweep over `agent_workflows/`, `.aw/system/workflows/`, `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, `docs/`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `ARCHITECTURE.md`, and `.aw/QUICKSTART.md` confirming zero live `/aw <verb>`, `aw.md`, `.agents/skills/aw`, `aw_dispatcher_shim`, or `build_aw_router_skill_package` remnants (allowing only the legacy-upgrade compatibility allowlist inside `engine.is_stale_shim_customized` and additive legacy regex in `plan_readiness.py`).
  2. Verify `aw show 33tar-jot15 --history` confirms `outcome=rejected` and `consumed_by=['50gov-zib19']` and that the header of `33tar-jot15` points to `DECISIONS.md` D178 (satisfying `50gov-zib19` Done-when item 3 without re-editing `33tar-jot15`).
  3. Run the combined targeted slow+fast suites (`tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_agents_section_records.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_validate_action.py`, `tests/test_review_record_classifier.py`, `tests/test_workflow_bodies_writing_standard.py` with `-m ""`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check all --agent`, `aw attention --check`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every sweep, test suite, type check, and repository integrity gate passes cleanly on the combined Set HEAD with full pasted evidence.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Updating `.aw/system/workflows/index.md` descriptions changes the `description:` frontmatter of generated shims and the `semantic-digest` and `description` of generated `.agents/skills/*/SKILL.md` packages, so E-04 must re-emit shims and skills after E-01 and E-02.
- `GEMINI.md` Rule 3 and `AGENTS.md` forbid em dashes and en dashes in user-facing prose (`README.md`, `CHANGELOG.md`, `docs/`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES.md`, `.aw/QUICKSTART.md`).
- Historical entries in `CHANGELOG.md`, `DECISIONS.md`, and `.aw/records/` are immutable provenance and must NOT be rewritten; only active docs and a new unreleased `2.0.0` `CHANGELOG.md` entry are edited.
- Research reconciliation `33tar-jot15` was already updated on 2026-12-08 with `outcome=rejected`, `consumed_by=['50gov-zib19']`, and its top-of-file reversal note pointing to `DECISIONS.md` D178; E-05 verifies this rather than re-editing `33tar-jot15`.

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `.aw/system/workflows/index.md` contains 9 `/aw <verb>` references, 3 `aw.md`/`/aw` references, deprecation prose, and manifest descriptions citing bare `/exec-set`, `/drain`, `/list-workflows`, `/whatnext`, `/assess`, `/advise`, and `/spec`. | `.aw/system/workflows/index.md` |
| F-02 | `.aw/system/workflows/research-prompt/research-prompt.md` and `README.md` still instruct users to run `/aw research`. | `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/research-prompt/README.md` |
| F-03 | `docs/skill-selection.md` has a dedicated section documenting the removed `.agents/skills/aw/SKILL.md` router (`build_aw_router_skill_package`). | `docs/skill-selection.md` |
| F-04 | `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/reporting-contract.md`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, and `.aw/records/plans/README.md` still document bare `/<verb>` commands. | `README.md`, `docs/artifact-lifecycles.md`, `.aw/records/plans/README.md` |

## Proposed changes (ordered, validatable)

1. Update `.aw/system/workflows/index.md` to `/aw-<verb>` syntax and remove `/aw` dispatcher prose.
2. Update all remaining workflow bodies, READMEs, lenses, and templates under `.aw/system/workflows/`.
3. Update active repository docs (`docs/skill-selection.md`, `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/*.md`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/plans/README.md`) and append an unreleased `2.0.0` entry to `CHANGELOG.md`.
4. Resync `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the live generators.
5. Run the whole-Set sweep, targeted slow+fast pytest suites, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check all --agent`, `aw attention --check`, and `aw sanitize --agent`.

### Documentation and regeneration dependency flow

```mermaid
erDiagram
    INDEX_MD ||--o{ WORKFLOW_BODIES : "indexes 26 verbs and 38 catalog lenses/personas"
    INDEX_MD ||--o{ REPO_SHIMS : "feeds descriptions into .opencode/commands/aw-*.md and .claude/commands/aw-*.md"
    INDEX_MD ||--o{ REPO_SKILLS : "feeds descriptions into .agents/skills/<name>/SKILL.md"
    REPO_DOCS ||--o{ INDEX_MD : "documents /aw-<verb> usage from index.md"
    MANAGED_SECTIONS ||--o{ REPO_SHIMS : "tracks sha256 digests"
    MANAGED_SECTIONS ||--o{ REPO_SKILLS : "tracks sha256 digests"
    MANAGED_SECTIONS ||--o{ WORKFLOW_BODIES : "tracks sha256 digests"
```

```mermaid
flowchart TD
    EditWF[Update index.md, workflow bodies, READMEs, and templates] --> EditDocs[Update README, docs, QUICKSTART, plans README, and CHANGELOG]
    EditDocs --> Resync[Regenerate repo shims, skills, and managed-sections.json]
    Resync --> Sweep{Residual /aw or aw.md sweep clean?}
    Sweep -->|No| FixResidual[Fix remaining active references]
    FixResidual --> Resync
    Sweep -->|Yes| Validate[Run pytest, mypy, aw check all, aw attention --check, aw sanitize]
```

## Deferred / out of scope (with reason)

- Rewriting historical release entries in `CHANGELOG.md`, historical entries in `DECISIONS.md`, or historical records under `.aw/records/`: those are immutable provenance records documenting past states and decisions.
  - Carrier-Declined: historical records must stay unaltered per the technical writing standard (`Preserve the record`).
- Modifying `tools/ipdrunner/20260823-pending-ipds-overnight-execution-runbook.md` or historical review-pilot fixtures under `tests/fixtures/review-pilot/`: historical runbooks and benchmark fixtures must not be rewritten.
  - Carrier-Declined: historical fixtures are immutable test/record inputs.

## Scope check

- Over-scope: none. Every listed path is a live workflow file, active repository doc, generated shim/skill, manifest file, or workflow-prose test.
- Under-scope: none. Code changes in `agent_workflows/` and their tests are completed in Orders 01 (`77pim-zab17`) and 02 (`99yeq-guw46`).

## Required tests / validation

- Targeted slow+fast test suite:
  ```sh
  python3 -m pytest tests/test_installer.py tests/test_agy_skill_install.py tests/test_engine_restored_behavior.py tests/test_askme_command_delivery.py tests/test_plain_command_delivery.py tests/test_agents_section_records.py tests/test_compat_migration_rollback.py tests/test_clean_delta.py tests/test_drain_workflow.py tests/test_exec_set_workflow.py tests/test_spec_review_attestation.py tests/test_attention.py tests/test_doctor.py tests/test_validate_action.py tests/test_review_record_classifier.py tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_step_files.py -m ""
  ```
- Bare routine suite: `python3 -m pytest`
- Static type check: `python3 -m mypy agent_workflows`
- Integrity gates: `python3 -m tools.regen_agents_block --check`, `aw check all --agent`, `aw attention --check`, `aw sanitize --agent`

## Spec / documentation sync

- This plan IS the documentation, workflow-body, and `CHANGELOG.md` synchronization plan for Set `awnamespace` and `DECISIONS.md` D178.

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted Python command output verifying `engine.parse_manifest(Path(".aw/system/workflows"))` returns all 64 rows (26 non-catalog verbs + 38 catalog rows) and grep on `.aw/system/workflows/index.md` shows zero `/aw <verb>`, `aw.md`, or `deprecated` alias claims while showing `/aw-<verb>` examples.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted grep output over `.aw/system/workflows/` confirming zero `/aw [a-z]` matches remain, plus pasted `python3 -m pytest tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_step_files.py -m ""` pass output.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted grep output over `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, and `.aw/records/plans/README.md` confirming zero `/aw <verb>`, `build_aw_router_skill_package`, `.agents/skills/aw`, or em/en dashes (`\u2014`, `\u2013`) in modified user-facing files, plus pasted diff hunk of the new unreleased `CHANGELOG.md` entry.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted Python verification output confirming every file under `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` matches live `engine.generate_shim_members` and `host_adapters.generate_adapter_bundle` output byte-for-byte with zero extra/missing files and zero stale hashes in `.aw/system/managed-sections.json`, plus pasted `python3 -m tools.regen_agents_block --check` exit-0 output.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted residual-reference sweep output across `agent_workflows/`, `.aw/system/workflows/`, `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, `docs/`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `ARCHITECTURE.md`, and `.aw/QUICKSTART.md`; pasted `aw show 33tar-jot15 --history` output confirming `outcome=rejected` and `consumed_by=['50gov-zib19']`; pasted `-m ""` pytest output across `tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_agents_section_records.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_validate_action.py`, `tests/test_review_record_classifier.py`, `tests/test_workflow_bodies_writing_standard.py`, and `tests/test_plan_review_step_files.py`; pasted bare `python3 -m pytest` summary; pasted `python3 -m mypy agent_workflows` exit-0 output; and pasted `aw check all --agent`, `aw attention --check`, and `aw sanitize --agent` exit-0 outputs.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Updating `.aw/system/workflows/index.md`, the workflow bodies/READMEs, and active repository docs together lets this single final plan resynchronize all generated shims, skills, and `.aw/system/managed-sections.json` once and run whole-Set validation against the final combined tree without repeating multi-file shim regeneration across smaller doc splits.

Execution contract:
1. All open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize.
3. Honesty rule: paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit only this plan's changed files through `aw commit 33neb-cev11 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: run `aw ipd finalize 33neb-cev11 --actor <agent/model> --message "<summary>" --apply`.

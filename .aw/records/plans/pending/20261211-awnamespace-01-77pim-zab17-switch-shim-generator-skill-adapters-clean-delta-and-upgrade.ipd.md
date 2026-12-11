---
id: 77pim-zab17
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/77pim-zab17.jsonl; use `aw show 77pim-zab17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Switch shim generator, skill adapters, clean-delta, and upgrade pruning to /aw-<verb>

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the core generator, skill adapter, clean-delta manifest, compact-migration shim lookup, managed `AGENTS.md` pointer, and upgrade-pruning changes required by `DECISIONS.md` D178 (backlog `50gov-zib19`) for this Implementation Plan Document (IPD).
The installer must generate prefixed `/aw-<verb>` command shims with zero deprecation or alias comments and must stop generating the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`).
On upgrade, the installer must prune legacy `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/` artifacts (including empty skill subdirectories and stale ownership-manifest entries) without harming user-modified files.
All generator, installer, skill, clean-delta, compact-migration, and `AGENTS.md` self-consistency tests must pass on `main`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core shim generator, pruning, and skill adapter changes

- [ ] E-01 Update `agent_workflows/engine.py` command shim generation and upgrade pruning for `DECISIONS.md` D178:
  1. Define `SHIM_COMMAND_PREFIX = "aw-"` and helper `shim_command_name(command: str) -> str` returning `command if command.startswith(SHIM_COMMAND_PREFIX) else f"{SHIM_COMMAND_PREFIX}{command}"` so prefixing is idempotent on both raw manifest verb names and already-prefixed command names.
  2. Remove `aw_dispatcher_shim` completely and remove the `shims[f"{shim_dir}/aw.md"] = ...` emission from `generate_shim_members`.
  3. Update `generate_shim_members` to emit `f"{shim_dir}/{shim_command_name(workflow.command)}.md"` for every non-catalog workflow in `workflows`, keeping `is_concern_catalog_row` filtering (`assess-*` and `advise-*` remain catalog-only; `assess-all` emits `aw-assess-all.md`).
  4. Update `shim_body` to emit neither `<!-- Deprecation notice: ... -->` nor `<!-- Supported alias: ... -->` for any command. Normalize the `command` argument with `command.removeprefix(SHIM_COMMAND_PREFIX)` before matching `"release-review-plan"`, `"assess"`, and `"advise"` so both bare and prefixed inputs preserve `planning_note`, `lens_note`, `workflow.lens`, host frontmatter (`agent: build` for OpenCode, `argument-hint` for Claude), `$ARGUMENTS` handling, and `reporting_contract.shim_pointer_line()`.
  5. Preserve the historical dispatcher and deprecation/alias patterns inside `is_stale_shim_customized` so pre-2.0.0 checkouts without a matching ownership-manifest hash (`.aw/system/managed-sections.json`) still classify unmodified legacy `aw.md` and bare `<verb>.md` shims as framework-owned and prune them without false customization warnings.
  6. Extend `prune_stale` in non-dry-run mode so that: (a) after removing an orphaned file (via either `git rm` or `destination.unlink()`), when `rel` is under `resolve_skills_dir(target_layout)` it removes now-empty parent subdirectories upward strictly below `skills_dir` (`repo_root / resolve_skills_dir(target_layout)`), verifying resolved path containment so symlinks or traversal cannot escape `skills_dir` and never removing `skills_dir` itself; and (b) when `plan.manifest` is present and the removed key is not declined (`not plan.manifest.is_declined(rel)`), it removes `rel` from `plan.manifest.files` so stale `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/*` records do not accumulate in the ownership manifest after upgrade.
  7. Update the `agent_workflows/engine.py` module docstring to describe `aw-<command>.md` shims.
  - Depends on: none
  - Expected outcome: For the live workflow manifest re-derived from `engine.parse_manifest` (26 non-catalog verbs at authoring), `engine.generate_shim_members` emits `len(non_catalog)` `aw-<verb>.md` shims plus `README.md` per shim directory (`2 * (len(non_catalog) + 1)` entries total across `.opencode/commands` and `.claude/commands`; 54 at authoring), emits zero `aw.md` or bare `<verb>.md` entries, emits zero deprecation or alias comments, passes `validate_shim_grammar` and `is_shim_customized == False` for every shim, and `prune_stale` removes legacy `aw.md`, bare `<verb>.md`, `.agents/skills/aw/` (including empty subdirectories in both git and non-git repos), and their non-declined ownership-manifest entries while preserving user-modified shims.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/host_adapters.py`, `agent_workflows/clean_delta.py`, `agent_workflows/migration_compact.py`, and `agent_workflows/reporting_contract.py`:
  1. In `agent_workflows/host_adapters.py`, remove `build_aw_router_skill_package` from `generate_adapter_bundle`, remove the `build_aw_router_skill_package` function definition and its `__all__` export so `.agents/skills/aw/` is no longer generated. Update `_render_trigger_description` so non-catalog workflows include `/aw-{workflow.command}` in their affirmative `"Use when"` clause (`Use when the user invokes /aw-{workflow.command} or asks to {workflow.command} (...)`), while preserving `"Use when"` / `"Do not use"` clauses, `DEFAULT_SKILL_MAIN_BUDGET_BYTES`, and catalog-row wording.
  2. In `agent_workflows/clean_delta.py::build_default_adapter_manifest`, update `opencode_paths` from bare `scaffold.md`, `setup-repo.md`, `verify.md`, and `whatnext.md` to `.opencode/commands/aw-scaffold.md`, `.opencode/commands/aw-setup-repo.md`, `.opencode/commands/aw-verify.md`, and `.opencode/commands/aw-whatnext.md`, and update `claude_paths` from bare `scaffold.md`, `setup-repo.md`, and `verify.md` to `.claude/commands/aw-scaffold.md`, `.claude/commands/aw-setup-repo.md`, and `.claude/commands/aw-verify.md` (preserving the exact 4 OpenCode + 3 Claude + 1 `AGENTS.md` = 8-entry default manifest). Derive each workflow verb with `Path(p).stem.removeprefix("aw-")` so `canonical_system_identity` stays `.aw/system/workflows/<verb>/<verb>.md`.
  3. In `agent_workflows/migration_compact.py::CompactProjection.shim_for`, match `suffix = "/{0}.md".format(engine.shim_command_name(command))` instead of `"/{0}.md".format(command)` so `shim_for` and `old_invocation_still_works` resolve the generated `aw-<verb>.md` shims from `engine.generate_shim_members`.
  4. In `agent_workflows/reporting_contract.py`, remove the stale `engine.aw_dispatcher_shim` docstring reference and update `/plan-review` in the module docstring to `/aw-plan-review`.
  - Depends on: E-01
  - Expected outcome: For the live workflow manifest re-derived from `engine.parse_manifest` (64 rows at authoring), `host_adapters.generate_adapter_bundle` emits `len(workflows)` per-workflow skill packages (with no `aw` router package), every skill passes `validate_skill_package` and `within_budget()`, non-catalog skills carry `/aw-<verb>` triggers, `clean_delta.build_default_adapter_manifest` tracks the 7 `aw-<verb>.md` shim paths plus `AGENTS.md` pointing to canonical workflow bodies, `migration_compact.CompactProjection.shim_for` and `old_invocation_still_works` resolve every compact command to its `aw-<verb>.md` shims, and `reporting_contract.py` has no stale dispatcher reference.
  - Execution state: pending

### Task group 2: Managed AGENTS.md pointer, askme workflow trigger lines, and test updates

- [ ] E-03 Update `agent_workflows/engine.py::agents_pointer_prose` and `.aw/system/workflows/askme/askme.md` to use `/aw-<verb>` slash-command syntax, then regenerate this repository's `AGENTS.md` managed block and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`:
  1. In `agent_workflows/engine.py::agents_pointer_prose`, replace all live bare and `/aw <verb>` slash-command references with `/aw-<verb>`:
     - Replace `native /commands` with `native /aw-<verb> commands`.
     - Replace `/askme` and `/aw askme` in `### Guidelines for Antigravity & Other Agents` and `### Ask self-contained questions` with `/aw-askme`, removing `/aw askme` completely while preserving the mandatory proactive rule and the `"commands, never answers"` rewrite rule for `"use /aw-askme"`, `"/aw-askme that question again"`, `"ask that again using /aw-askme"`, and `/aw-askme`.
     - Replace `/whatnext` with `/aw-whatnext` in `### What needs attention (cross-tree view)`.
     - Replace `/plan-review`, `/spec-review`, and `/setup-repo` with `/aw-plan-review`, `/aw-spec-review`, and `/aw-setup-repo` in `### Agent execution contract` and `### Authoring and executing IPDs`.
  2. In `.aw/system/workflows/askme/askme.md`, update `## Recognize the request` to reference `/aw-askme` instead of `/askme` and `/aw askme`, preserving the mandatory proactive rule, concrete-example rule, explanation-request rule, and no-repo-scan limits. Preserve the legacy Markdown open-question resolution line (`via /askme:`) in `## Record project decisions` because `tests/test_askme_command_delivery.py` pins that backward-compatible record format.
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and the `AGENTS.md#aw:pointer` hash in `.aw/system/managed-sections.json` without editing `GEMINI.md` or regenerating repo shims yet (repo shim sync runs atomically with runner prompt updates in Order 02 `99yeq-guw46`).
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose` for both `aw` and `legacy` layouts contains zero `/aw askme` or bare `/askme`, `/whatnext`, `/plan-review`, `/spec-review`, or `/setup-repo` slash-command references, names `/aw-askme`, `/aw-whatnext`, `/aw-plan-review`, `/aw-spec-review`, and `/aw-setup-repo`, `.aw/system/workflows/askme/askme.md#Recognize the request` contains zero `/aw askme` strings and uses `/aw-askme`, and `tests/test_agents_section_records.py` passes cleanly.
  - Execution state: pending

- [ ] E-04 Update the 19 existing generator, installer, skill, clean-delta, compact-migration, and compatibility test modules for `/aw-<verb>` shim names, removal of `aw.md` and `.agents/skills/aw/`, removal of deprecation/alias notices, and updated `AGENTS.md`/`askme.md` wording:
  - `tests/test_installer.py` (update shim path assertions from bare `<verb>.md` to `aw-<verb>.md`, verify zero `aw.md` or bare `<verb>.md` shims)
  - `tests/test_agy_skill_install.py` (replace `aw` router skill tests with assertions that `aw` router is absent, every manifest workflow has `.agents/skills/<verb>/SKILL.md` with valid `/aw-<verb>` triggers for non-catalog rows, and `antigravity` host mapping remains intact)
  - `tests/test_engine_restored_behavior.py` (replace `aw_dispatcher_shim` fixtures with `shim_body` fixtures and `.claude/commands/aw-verify.md`, verify `validate_shim_grammar` and `is_shim_customized` over all generated `aw-<verb>.md` shims plus legacy `aw.md`/deprecated bare-shim strings)
  - `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_plan_review_step_files.py`, `tests/test_first_review_reconcile_gate.py` (update shim paths to `aw-askme.md` / `aw-plain.md`, assert absence of both `Deprecation notice` and `Supported alias`, and match `/aw-askme`, `/aw-plan-review`, and `/aw-spec-review` pointer/body wording while keeping legacy `via /askme:` record-format assertions intact)
  - `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_cli.py`, `tests/test_layout_migration.py`, `tests/test_awphysical_tools.py`, `tests/test_placement_switch_retire.py`, `tests/test_manifest.py`, `tests/test_host_adapters_skills.py`, `tests/test_migration_compact_shims.py` (update shim path fixtures from `<verb>.md` / `aw.md` to `aw-<verb>.md`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All 19 listed test modules assert the `/aw-<verb>` contract and pass under pytest with zero regressions and zero P16 code-pinning checks.
  - Execution state: pending

- [ ] E-05 Add behavioral upgrade-pruning tests in `tests/test_installer.py` and `tests/test_agy_skill_install.py` proving clean migration from a pre-2.0.0 checkout:
  1. Seed a temporary git target repo (and a non-git target repo) with legacy `.opencode/commands/aw.md`, `.claude/commands/aw.md`, bare deprecated `.opencode/commands/plan-review.md`, bare exempt `.claude/commands/askme.md` and `.opencode/commands/plain.md`, `.agents/skills/aw/SKILL.md`, and `.agents/skills/aw/reference/canonical-body.md` (covering both recorded-manifest and no-manifest upgrade paths), plus two user-owned preservation cases: an unrelated custom command `.opencode/commands/custom-user.md` and a genuinely user-modified legacy bare shim (for example `.opencode/commands/verify.md` carrying an appended custom instruction line so `is_stale_shim_customized` returns `True`).
  2. Run `engine.install_into_repo(..., yes=False, no_color=True)` (non-interactive default) and assert:
     - Every non-catalog workflow re-derived from `engine.parse_manifest` has its `aw-<verb>.md` shim installed in both `.opencode/commands/` and `.claude/commands/` with zero `Deprecation notice` or `Supported alias` comments.
     - Legacy `aw.md` and unmodified bare `<verb>.md` shims are pruned without warning, and their keys are removed from `.aw/system/managed-sections.json`.
     - `.agents/skills/aw/SKILL.md`, `.agents/skills/aw/reference/canonical-body.md`, the `.agents/skills/aw/` directory itself, and their ownership-manifest entries are completely removed in both git and non-git repos while `.agents/skills/` itself remains intact.
     - Both `.opencode/commands/custom-user.md` and the user-modified legacy bare shim survive untouched with a warning emitted for the modified bare shim.
     - A second `install_into_repo` run is byte-identical and reports zero customizations or overwrites.
  - Depends on: E-01, E-02, E-04
  - Expected outcome: Both tracked-git and untracked/non-git upgrade scenarios pass, proving non-destructive pruning of `/aw`, unmodified bare shims, empty skill subdirectories, and stale manifest entries, plus preservation of user-modified shims and idempotent re-runs.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `DECISIONS.md` D178 (2026-12-08) is the authoritative maintainer ruling for backlog `50gov-zib19`: public slash-command syntax is `/aw-<verb>` only, deprecation notices are removed, and the unreleased `/aw` dispatcher (`.opencode/commands/aw.md`, `.claude/commands/aw.md`, `.agents/skills/aw/`) is removed and pruned on upgrade.
- Live workflow manifest census at authoring (`.aw/system/workflows/index.md`): 26 non-catalog workflow verbs (`drain` was added after the 2026-12-08 count of 25), 31 `assess-*` catalog rows, and 7 `advise-*` catalog rows (64 total manifest rows). Validation re-derives these counts from `engine.parse_manifest` at execution time.
- `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` fails the routine test gate if `engine.agents_pointer_prose` diverges from `AGENTS.md` or `.aw/system/managed-sections.json`, so `python3 -m tools.regen_agents_block` must run in this same plan.
- `agent_workflows/migration_compact.py::CompactProjection.shim_for` resolves generated shims from `engine.generate_shim_members` by filename suffix, so it must use `engine.shim_command_name(command)` in this same plan to keep `tests/test_migration_compact_shims.py` green.
- This repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` are intentionally NOT switched in Order 01; Order 02 (`99yeq-guw46`, runner dispatch and live repo shim sync) switches them atomically alongside `runner_shared.py::build_review_prompt` and `build_validate_prompt` so `main` never has a window where live runners send a command name absent from `.opencode/commands/`.
- Cite code by symbol (`module.function`) rather than bare line numbers (`IPD-C801`). Test observable outputs and filesystem state only; never inspect source code via `ast`, `inspect`, or regex (`P16`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `engine.py::generate_shim_members` emits `aw.md` and 26 bare `<verb>.md` shims per host dir; `shim_body` embeds deprecation comments on 24 commands and `Supported alias` comments on `askme` and `plain`. | `agent_workflows/engine.py::generate_shim_members`, `agent_workflows/engine.py::shim_body`, `agent_workflows/engine.py::aw_dispatcher_shim` |
| F-02 | `host_adapters.py::generate_adapter_bundle` appends `build_aw_router_skill_package`, emitting `.agents/skills/aw/SKILL.md` and `.agents/skills/aw/reference/canonical-body.md`. | `agent_workflows/host_adapters.py::generate_adapter_bundle`, `agent_workflows/host_adapters.py::build_aw_router_skill_package` |
| F-03 | `engine.py::prune_stale` removes orphaned skill files without removing now-empty parent directories under `.agents/skills/` and without removing pruned non-declined keys from `plan.manifest.files`, leaving empty `.agents/skills/aw/` trees on non-git upgrade and stale manifest entries on all upgrades. | `agent_workflows/engine.py::prune_stale` |
| F-04 | `clean_delta.py::build_default_adapter_manifest` hardcodes bare `.opencode/commands/{scaffold,setup-repo,verify,whatnext}.md` and `.claude/commands/{scaffold,setup-repo,verify}.md`. | `agent_workflows/clean_delta.py::build_default_adapter_manifest` |
| F-05 | `engine.py::agents_pointer_prose` and `.aw/system/workflows/askme/askme.md` still mention `/aw askme` and bare `/askme`, `/whatnext`, `/plan-review`, `/spec-review`, and `/setup-repo`, pinned by `tests/test_askme_command_delivery.py`, `tests/test_plan_review_step_files.py`, and `tests/test_first_review_reconcile_gate.py`. | `agent_workflows/engine.py::agents_pointer_prose`, `.aw/system/workflows/askme/askme.md`, `tests/test_first_review_reconcile_gate.py::test_agents_template_carves_out_structured_review_workflows` |
| F-06 | `migration_compact.py::CompactProjection.shim_for` hardcodes `"/{0}.md".format(command)`, so switching `generate_shim_members` to `aw-<verb>.md` breaks `shim_for`, `old_invocation_still_works`, and `tests/test_migration_compact_shims.py`. | `agent_workflows/migration_compact.py::CompactProjection.shim_for`, `agent_workflows/migration_compact.py::old_invocation_still_works` |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/engine.py` (`SHIM_COMMAND_PREFIX`, `shim_command_name`, `generate_shim_members`, `shim_body`, remove `aw_dispatcher_shim`, retain legacy recognition in `is_stale_shim_customized`, add containment-guarded empty skill subdir cleanup and manifest key pruning in `prune_stale`, update `agents_pointer_prose` and module docstring).
2. Update `agent_workflows/host_adapters.py` (remove `build_aw_router_skill_package`, update `_render_trigger_description` for non-catalog `/aw-<verb>` triggers), `agent_workflows/clean_delta.py` (`build_default_adapter_manifest`), `agent_workflows/migration_compact.py` (`CompactProjection.shim_for`), and `agent_workflows/reporting_contract.py` (docstring).
3. Update `.aw/system/workflows/askme/askme.md` (`## Recognize the request` only) and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`.
4. Update the 19 existing shim/skill/installer/clean-delta/compact-migration/compat test modules and add tracked + non-git pre-2.0.0 upgrade-pruning tests (including modified bare-shim preservation and manifest cleanup).

### Component relationships and upgrade-pruning flow

```mermaid
erDiagram
    WORKFLOW_MANIFEST ||--o{ COMMAND_SHIM : "engine.generate_shim_members emits aw-<verb>.md"
    WORKFLOW_MANIFEST ||--o{ SKILL_PACKAGE : "host_adapters.build_skill_package emits <verb>/SKILL.md"
    ENGINE_POINTER ||--|| AGENTS_MD : "engine.agents_pointer_prose updates aw:pointer"
    CLEAN_DELTA ||--o{ COMMAND_SHIM : "clean_delta.build_default_adapter_manifest tracks aw-<verb>.md"
    COMPACT_MIGRATION ||--o{ COMMAND_SHIM : "migration_compact.CompactProjection.shim_for matches aw-<verb>.md"
    OWNERSHIP_MANIFEST ||--o{ COMMAND_SHIM : "records and prunes sha256 per generated file"
    OWNERSHIP_MANIFEST ||--o{ SKILL_PACKAGE : "records and prunes sha256 per generated file"
    OWNERSHIP_MANIFEST ||--|| AGENTS_MD : "records AGENTS.md#aw:pointer sha256"
```

```mermaid
flowchart TD
    Start[Collect present framework files] --> Diff[Compute orphans = present - desired]
    Diff --> IsShim{"Orphan is a command shim?"}
    IsShim -->|Yes| CheckHash{"Matches ownership manifest hash or is_stale_shim_customized is False?"}
    CheckHash -->|Yes| RemoveFile[Back up if enabled and git rm or unlink]
    CheckHash -->|No| PreserveShim[Warn and preserve unless confirmed]
    IsShim -->|No| RemoveFile
    RemoveFile --> DropManifest[Remove non-declined key from ownership manifest]
    DropManifest --> InSkills{"Path is under resolve_skills_dir?"}
    InSkills -->|Yes| CleanDirs[Remove empty parent dirs strictly below skills_dir]
    InSkills -->|No| Next[Continue to next orphan]
    CleanDirs --> Next
    PreserveShim --> Next
```

## Deferred / out of scope (with reason)

- Updating runner review/validate prompts (`agent_workflows/runner_shared.py`), review classifiers, CLI/doctor/attention hints, and syncing this repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` directories: owned by Order 02 (`99yeq-guw46`) so runner dispatch and live repo shims switch atomically.
  - Carrier: 99yeq-guw46
- Updating `.aw/system/workflows/index.md`, remaining workflow bodies/READMEs/templates, user documentation (`README.md`, `docs/`, `CHANGELOG.md`), and running whole-Set validation: owned by Order 03 (`33neb-cev11`).
  - Carrier: 33neb-cev11
- Renaming the per-workflow `.agents/skills/<name>/` directories themselves to `aw-<name>`: explicitly not part of `DECISIONS.md` D178 (D178 scoped `.agents/skills/` changes to removing `.agents/skills/aw/`; non-catalog skill trigger descriptions recognize `/aw-<verb>` without breaking skill package identity or `migration_compact` digest parity).
  - Carrier-Declined: out of scope per `DECISIONS.md` D178.

## Scope check

- Over-scope: none. Every listed file is either a direct generator/adapter/compact-lookup/pointer module or one of the 19 test modules whose assertions directly verify generated shim paths, skill packages, or `AGENTS.md` pointer prose.
- Under-scope: none. Runner dispatch, repo shim sync, remaining workflow bodies, and user docs are explicitly carried by Orders 02 (`99yeq-guw46`) and 03 (`33neb-cev11`).

## Required tests / validation

- Run targeted unit and slow integration tests covering every modified area:
  ```sh
  python3 -m pytest tests/test_installer.py tests/test_agy_skill_install.py tests/test_engine_restored_behavior.py tests/test_askme_command_delivery.py tests/test_plain_command_delivery.py tests/test_agents_section_records.py tests/test_compat_migration_rollback.py tests/test_clean_delta.py tests/test_drain_workflow.py tests/test_exec_set_workflow.py tests/test_spec_review_attestation.py tests/test_cli.py tests/test_layout_migration.py tests/test_awphysical_tools.py tests/test_placement_switch_retire.py tests/test_manifest.py tests/test_plan_review_step_files.py tests/test_first_review_reconcile_gate.py tests/test_host_adapters_skills.py tests/test_migration_compact_shims.py -m ""
  ```
- Run the routine core test suite: `python3 -m pytest`
- Run the static type gate: `python3 -m mypy agent_workflows`
- Run `python3 -m tools.regen_agents_block --check` and confirm clean exit 0.

## Spec / documentation sync

- Updates `AGENTS.md` managed block via `python3 -m tools.regen_agents_block` and `.aw/system/workflows/askme/askme.md#Recognize the request` trigger lines to keep `tests/test_agents_section_records.py`, `tests/test_askme_command_delivery.py`, `tests/test_plan_review_step_files.py`, and `tests/test_first_review_reconcile_gate.py` green.
- Remaining workflow bodies, `.aw/system/workflows/index.md`, `README.md`, `docs/`, and `CHANGELOG.md` are synced in Order 03 (`33neb-cev11`).

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted Python command output re-deriving `workflows = engine.parse_manifest(Path(".aw/system/workflows"))` and `non_catalog = [w for w in workflows if not engine.is_concern_catalog_row(w)]` and calling `engine.generate_shim_members(workflows, Path(".aw/system/workflows"))` confirming exact re-derived shim count (`2 * (len(non_catalog) + 1)` total: `len(non_catalog)` `aw-<verb>.md` + `README.md` per host dir), zero `aw.md` or bare `<verb>.md` keys, zero `Deprecation notice` / `Supported alias` substrings across all values, `validate_shim_grammar == True` and `is_shim_customized == False` for every non-README shim, `engine.shim_command_name("plan-review") == engine.shim_command_name("aw-plan-review") == "aw-plan-review"`, `hasattr(engine, "aw_dispatcher_shim") is False`, and `is_stale_shim_customized` returning `False` on historical `aw.md` and deprecated bare shim strings.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted Python command output confirming `hasattr(host_adapters, "build_aw_router_skill_package") is False`, `host_adapters.generate_adapter_bundle(...)` emits `len(workflows)` skill packages re-derived from `engine.parse_manifest` with `"aw"` absent from package names and every non-catalog package carrying `"/aw-" + w.command` in `trigger_description` with zero `validate_skill_package` findings and `within_budget() == True`, `clean_delta.build_default_adapter_manifest(...)` contains 8 entries (4 OpenCode `aw-<verb>.md`, 3 Claude `aw-<verb>.md`, 1 `AGENTS.md`) with `.aw/system/workflows/<verb>/<verb>.md` identities, `migration_compact.generate_compact_projection(Path(".aw/system/workflows")).shim_for(cmd)` returns >=2 `aw-<verb>.md` shims and `old_invocation_still_works(cmd, Path(".aw/system/workflows"))` is `True` for every command in `migration_compact.COMPACT_COMMANDS`, and `grep` on `agent_workflows/reporting_contract.py` shows zero `aw_dispatcher_shim` hits.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted output from `python3 -m tools.regen_agents_block --check` (exit 0), pasted `python3 -c` check confirming `engine.agents_pointer_prose("aw")` and `engine.agents_pointer_prose("legacy")` contain `/aw-askme`, `/aw-whatnext`, `/aw-plan-review`, `/aw-spec-review`, and `/aw-setup-repo` and zero occurrences of `/aw askme` or bare `/askme`, `/whatnext`, `/plan-review`, `/spec-review`, or `/setup-repo`, pasted check confirming `.aw/system/workflows/askme/askme.md#Recognize the request` contains `/aw-askme` and zero `/aw askme`, and pasted `python3 -m pytest tests/test_agents_section_records.py` pass output.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted pytest output with `-m ""` confirming passing checks across all 19 updated test modules (`tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_plan_review_step_files.py`, `tests/test_first_review_reconcile_gate.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_cli.py`, `tests/test_layout_migration.py`, `tests/test_awphysical_tools.py`, `tests/test_placement_switch_retire.py`, `tests/test_manifest.py`, `tests/test_host_adapters_skills.py`, and `tests/test_migration_compact_shims.py`), plus pasted bare `python3 -m pytest` summary and `python3 -m mypy agent_workflows` exit-0 output.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted pytest output running the new pre-2.0.0 upgrade-pruning test cases in `tests/test_installer.py` and `tests/test_agy_skill_install.py` proving tracked-git and non-git pruning of `aw.md`, unmodified bare `<verb>.md`, `.agents/skills/aw/` (including empty parent directories while keeping `.agents/skills/` intact), and their non-declined ownership-manifest entries, preservation with warning of both `.opencode/commands/custom-user.md` and a user-modified legacy bare shim, and idempotent second-install output.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Changing generated shim filenames from `<verb>.md` and `aw.md` to `aw-<verb>.md` and removing `.agents/skills/aw/` in `engine.py`, `host_adapters.py`, `clean_delta.py`, and `migration_compact.py` immediately breaks the 19 existing test modules that assert on generated shim paths, skill package lists, and `AGENTS.md` pointer hashes. Splitting the generator change from those test updates or from `AGENTS.md` regeneration would leave `main` red between plans.

Execution contract:
1. Open questions: all open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any unmodified declared path with `--scope-ack`) in two-way scope reconciliation at finalize.
3. Honesty rule: you must paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit and push: commit only this plan's changed files through `aw commit 77pim-zab17 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 77pim-zab17 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

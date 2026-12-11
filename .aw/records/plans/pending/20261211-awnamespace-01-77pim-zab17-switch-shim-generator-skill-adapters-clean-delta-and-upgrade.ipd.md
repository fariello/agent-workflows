---
id: 77pim-zab17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/77pim-zab17.jsonl; use `aw show 77pim-zab17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Switch shim generator, skill adapters, clean-delta, and upgrade pruning to /aw-<verb>

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the core generator, skill adapter, clean-delta manifest, managed `AGENTS.md` pointer, and upgrade-pruning changes required by `DECISIONS.md` D178 (backlog `50gov-zib19`).
The installer must generate prefixed `/aw-<verb>` command shims with no deprecation or alias comments, stop generating the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`), prune legacy `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/` artifacts cleanly on upgrade without harming user-modified files, and keep all generator, installer, skill, clean-delta, and `AGENTS.md` self-consistency tests passing on `main`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core shim generator, pruning, and skill adapter changes

- [ ] E-01 Update `agent_workflows/engine.py` command shim generation and upgrade pruning for `DECISIONS.md` D178:
  1. Define `SHIM_COMMAND_PREFIX = "aw-"` and helper `shim_command_name(command: str) -> str` returning `f"{SHIM_COMMAND_PREFIX}{command}"` (stripping a redundant leading `aw-` only if already present, or prefixing raw manifest verb names).
  2. Remove `aw_dispatcher_shim` completely and remove the `shims[f"{shim_dir}/aw.md"] = ...` emission from `generate_shim_members`.
  3. Update `generate_shim_members` to emit `f"{shim_dir}/{shim_command_name(workflow.command)}.md"` for every non-catalog workflow in `workflows`, keeping `is_concern_catalog_row` filtering (`assess-*` and `advise-*` remain catalog-only; `assess-all` emits `aw-assess-all.md`).
  4. Update `shim_body` to emit neither `<!-- Deprecation notice: ... -->` nor `<!-- Supported alias: ... -->` for any command while keeping `command == "release-review-plan"`, `command == "assess"`, `command == "advise"`, `workflow.lens`, host frontmatter (`agent: build` for OpenCode, `argument-hint` for Claude), `$ARGUMENTS` handling, and `reporting_contract.shim_pointer_line()` intact.
  5. Preserve the historical dispatcher and deprecation/alias patterns inside `is_stale_shim_customized` so pre-2.0.0 checkouts without a matching manifest hash still classify unmodified legacy `aw.md` and bare `<verb>.md` shims as framework-owned and prune them without false customization warnings.
  6. Extend `prune_stale` so that after unlinking an orphaned file under `resolve_skills_dir(target_layout)` in non-dry-run mode, it removes now-empty parent subdirectories up to (but never including) `skills_dir`, ensuring untracked `.agents/skills/aw/` directories disappear completely on upgrade.
  7. Update the `engine.py` module docstring to describe `aw-<command>.md` shims.
  - Depends on: none
  - Expected outcome: `engine.generate_shim_members` emits 26 `aw-<verb>.md` shims plus `README.md` per shim directory (54 entries total across `.opencode/commands` and `.claude/commands`), emits zero `aw.md` or bare `<verb>.md` entries, emits zero deprecation or alias comments, passes `validate_shim_grammar` and `is_shim_customized == False` for every shim, and `prune_stale` removes legacy `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/` (including empty directories) while preserving user-modified shims.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/host_adapters.py`, `agent_workflows/clean_delta.py`, and `agent_workflows/reporting_contract.py`:
  1. In `agent_workflows/host_adapters.py`, remove `build_aw_router_skill_package` from `generate_adapter_bundle`, remove the `build_aw_router_skill_package` function definition and its `__all__` export so `.agents/skills/aw/` is no longer generated. Update `_render_trigger_description` so non-catalog workflows include `/aw-{workflow.command}` in their affirmative `"Use when"` clause (`Use when the user invokes /aw-{workflow.command} or asks to {workflow.command} (...)`), while preserving `"Use when"` / `"Do not use"` clauses, `DEFAULT_SKILL_MAIN_BUDGET_BYTES`, and catalog-row wording.
  2. In `agent_workflows/clean_delta.py::build_default_adapter_manifest`, update the default OpenCode and Claude shim paths from bare `scaffold.md`, `setup-repo.md`, `verify.md`, and `whatnext.md` to `aw-scaffold.md`, `aw-setup-repo.md`, `aw-verify.md`, and `aw-whatnext.md`, deriving the workflow verb with `Path(p).stem.removeprefix("aw-")` so `canonical_system_identity` stays `.aw/system/workflows/<verb>/<verb>.md`.
  3. In `agent_workflows/reporting_contract.py`, remove the stale `engine.aw_dispatcher_shim` docstring reference and update `/plan-review` in the module docstring to `/aw-plan-review`.
  - Depends on: E-01
  - Expected outcome: `host_adapters.generate_adapter_bundle` emits 64 per-workflow skill packages (no `aw` router package), every skill passes `validate_skill_package` and `within_budget()`, non-catalog skills carry `/aw-<verb>` triggers, `clean_delta.build_default_adapter_manifest` tracks `aw-<verb>.md` shim paths pointing to canonical workflow bodies, and `reporting_contract.py` has no stale dispatcher reference.
  - Execution state: pending

### Task group 2: Managed AGENTS.md pointer, askme workflow trigger lines, and test updates

- [ ] E-03 Update `agent_workflows/engine.py::agents_pointer_prose` and `.aw/system/workflows/askme/askme.md` to replace `/askme`, `/aw askme`, `/whatnext`, and bare `/commands` references with `/aw-askme`, `/aw-whatnext`, and `/aw-<verb>` syntax, then regenerate this repository's `AGENTS.md` managed block and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`:
  1. In `engine.py::agents_pointer_prose`, replace `native /commands` with `native /aw-<verb> commands`, replace `/askme` and `/aw askme` with `/aw-askme` (removing `/aw askme` completely while preserving the proactive rule and the `"commands, never answers"` rewrite rule for `"use /aw-askme"`, `"/aw-askme that question again"`, `"ask that again using /aw-askme"`, and `/aw-askme`), and replace `/whatnext` with `/aw-whatnext`.
  2. In `.aw/system/workflows/askme/askme.md`, update `## Recognize the request` to reference `/aw-askme` instead of `/askme` and `/aw askme`, preserving the mandatory proactive rule, concrete-example rule, explanation-request rule, and no-repo-scan limits.
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` without editing `GEMINI.md` or regenerating repo shims yet (repo shim sync runs atomically with runner prompt updates in Order 02 `99yeq-guw46`). Refresh the `.aw/system/workflows/askme/askme.md` hash entry in `.aw/system/managed-sections.json` if present.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose` for both `aw` and `legacy` layouts contains zero `/aw askme` strings, names `/aw-askme` and `/aw-whatnext`, `.aw/system/workflows/askme/askme.md` contains zero `/aw askme` strings, and `tests/test_agents_section_records.py` passes cleanly.
  - Execution state: pending

- [ ] E-04 Update existing generator, installer, skill, clean-delta, and compatibility tests for `/aw-<verb>` shim names, removal of `aw.md` and `.agents/skills/aw/`, removal of deprecation/alias notices, and updated `AGENTS.md`/`askme.md` wording:
  - `tests/test_installer.py` (update shim path assertions from bare `<verb>.md` to `aw-<verb>.md`, verify zero `aw.md` or bare `<verb>.md` shims)
  - `tests/test_agy_skill_install.py` (replace `aw` router skill tests with assertions that `aw` router is absent, every manifest workflow has `.agents/skills/<verb>/SKILL.md` with valid `/aw-<verb>` triggers for non-catalog rows, and `antigravity` host mapping remains intact)
  - `tests/test_engine_restored_behavior.py` (replace `aw_dispatcher_shim` fixtures with `shim_body` fixtures and `.claude/commands/aw-verify.md`, verify `validate_shim_grammar` and `is_shim_customized` over all generated `aw-<verb>.md` shims plus legacy `aw.md`/deprecated bare-shim strings)
  - `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_plan_review_step_files.py` (update shim paths to `aw-askme.md` / `aw-plain.md`, assert absence of both `Deprecation notice` and `Supported alias`, and match `/aw-askme` pointer/body wording)
  - `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_cli.py`, `tests/test_layout_migration.py`, `tests/test_awphysical_tools.py`, `tests/test_placement_switch_retire.py`, `tests/test_manifest.py`, `tests/test_host_adapters_skills.py`, `tests/test_migration_compact_shims.py` (update shim path fixtures from `<verb>.md` / `aw.md` to `aw-<verb>.md`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every listed test module asserts the `/aw-<verb>` contract and passes under pytest with zero regressions and zero P16 code-pinning checks.
  - Execution state: pending

- [ ] E-05 Add behavioral upgrade-pruning tests in `tests/test_installer.py` and `tests/test_agy_skill_install.py` proving clean migration from a pre-2.0.0 checkout:
  1. Seed a temporary git target repo (and a non-git target repo) with legacy `.opencode/commands/aw.md`, `.claude/commands/aw.md`, bare deprecated `.opencode/commands/plan-review.md`, bare exempt `.claude/commands/askme.md` and `.opencode/commands/plain.md`, `.agents/skills/aw/SKILL.md`, and `.agents/skills/aw/reference/canonical-body.md` (covering both recorded-manifest and no-manifest upgrade paths), plus one genuinely user-modified bare shim `.opencode/commands/custom-user.md`.
  2. Run `engine.install_into_repo(..., yes=False, no_color=True)` (and non-interactive default) and assert:
     - All 26 `aw-<verb>.md` shims are installed in both `.opencode/commands/` and `.claude/commands/` with zero `Deprecation notice` or `Supported alias` comments.
     - Legacy `aw.md` and unmodified bare `<verb>.md` shims are pruned without warning.
     - `.agents/skills/aw/SKILL.md`, `.agents/skills/aw/reference/canonical-body.md`, and the `.agents/skills/aw/` directory itself are completely removed in both git and non-git repos.
     - The user-modified `.opencode/commands/custom-user.md` survives untouched.
     - A second `install_into_repo` run is byte-identical and reports zero customizations or overwrites.
  - Depends on: E-01, E-02, E-04
  - Expected outcome: Both tracked-git and untracked/non-git upgrade scenarios pass, proving non-destructive pruning of `/aw` and bare shims plus idempotent re-runs.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `DECISIONS.md` D178 (2026-12-08) is the authoritative maintainer ruling for backlog `50gov-zib19`: public slash-command syntax is `/aw-<verb>` only, deprecation notices are removed, and the unreleased `/aw` dispatcher (`.opencode/commands/aw.md`, `.claude/commands/aw.md`, `.agents/skills/aw/`) is removed and pruned on upgrade.
- Live manifest census on HEAD (`.aw/system/workflows/index.md`): 26 non-catalog workflow verbs (`drain` was added after the 2026-12-08 count of 25), 31 `assess-*` catalog rows, and 7 `advise-*` catalog rows (64 total manifest rows).
- `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` fails the routine test gate if `engine.agents_pointer_prose` diverges from `AGENTS.md` or `.aw/system/managed-sections.json`, so `python3 -m tools.regen_agents_block` must run in this same plan.
- This repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` are intentionally NOT switched in Order 01; Order 02 (`99yeq-guw46`) switches them atomically alongside `runner_shared.py::build_review_prompt` and `build_validate_prompt` so `main` never has a window where live runners send a command name absent from `.opencode/commands/`.
- Cite code by symbol (`module.function`) rather than bare line numbers (`IPD-C801`). Test observable outputs and filesystem state only; never inspect source code via `ast`, `inspect`, or regex (`P16`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `engine.py::generate_shim_members` emits `aw.md` and 26 bare `<verb>.md` shims per host dir; `shim_body` embeds deprecation comments on 24 commands and `Supported alias` comments on `askme` and `plain`. | `agent_workflows/engine.py::generate_shim_members`, `agent_workflows/engine.py::shim_body`, `agent_workflows/engine.py::aw_dispatcher_shim` |
| F-02 | `host_adapters.py::generate_adapter_bundle` appends `build_aw_router_skill_package`, emitting `.agents/skills/aw/SKILL.md` and `.agents/skills/aw/reference/canonical-body.md`. | `agent_workflows/host_adapters.py::generate_adapter_bundle`, `agent_workflows/host_adapters.py::build_aw_router_skill_package` |
| F-03 | `engine.py::prune_stale` unlinks orphaned skill files in non-git mode without removing now-empty parent directories under `.agents/skills/`, which would leave an empty `.agents/skills/aw/reference/` tree behind on non-git upgrade. | `agent_workflows/engine.py::prune_stale` |
| F-04 | `clean_delta.py::build_default_adapter_manifest` hardcodes bare `.opencode/commands/{scaffold,setup-repo,verify,whatnext}.md` and `.claude/commands/{scaffold,setup-repo,verify}.md`. | `agent_workflows/clean_delta.py::build_default_adapter_manifest` |
| F-05 | `engine.py::agents_pointer_prose` and `.aw/system/workflows/askme/askme.md` still mention `/aw askme` and bare `/askme`, pinned by `tests/test_askme_command_delivery.py` and `tests/test_plan_review_step_files.py`. | `agent_workflows/engine.py::agents_pointer_prose`, `.aw/system/workflows/askme/askme.md` |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/engine.py` (`SHIM_COMMAND_PREFIX`, `shim_command_name`, `generate_shim_members`, `shim_body`, remove `aw_dispatcher_shim`, retain legacy recognition in `is_stale_shim_customized`, add empty skill subdir cleanup in `prune_stale`, update `agents_pointer_prose` and docstring).
2. Update `agent_workflows/host_adapters.py` (remove `build_aw_router_skill_package`, update `_render_trigger_description` for non-catalog `/aw-<verb>` triggers), `agent_workflows/clean_delta.py` (`build_default_adapter_manifest`), and `agent_workflows/reporting_contract.py` (docstring).
3. Update `.aw/system/workflows/askme/askme.md` and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`.
4. Update the existing shim/skill/installer/clean-delta/compat tests and add tracked + untracked pre-2.0.0 upgrade-pruning tests.

### Component relationships and upgrade-pruning flow

```mermaid
erDiagram
    WORKFLOW_MANIFEST ||--o{ COMMAND_SHIM : "engine.generate_shim_members emits aw-<verb>.md"
    WORKFLOW_MANIFEST ||--o{ SKILL_PACKAGE : "host_adapters.build_skill_package emits <verb>/SKILL.md"
    ENGINE_POINTER ||--|| AGENTS_MD : "engine.agents_pointer_prose updates aw:pointer"
    CLEAN_DELTA ||--o{ COMMAND_SHIM : "clean_delta.build_default_adapter_manifest tracks aw-<verb>.md"
    OWNERSHIP_MANIFEST ||--o{ COMMAND_SHIM : "records sha256 per generated file"
    OWNERSHIP_MANIFEST ||--o{ SKILL_PACKAGE : "records sha256 per generated file"
    OWNERSHIP_MANIFEST ||--|| AGENTS_MD : "records AGENTS.md#aw:pointer sha256"
```

```mermaid
flowchart TD
    Start[Collect present framework files] --> Diff[Compute orphans = present - desired]
    Diff --> IsShim{Orphan is a command shim?}
    IsShim -->|Yes| CheckHash{Matches manifest hash or is_stale_shim_customized is False?}
    CheckHash -->|Yes| RemoveShim[Back up if enabled and git rm or unlink]
    CheckHash -->|No| PreserveShim[Warn and preserve unless confirmed]
    IsShim -->|No| RemoveFile[Back up if enabled and git rm or unlink]
    RemoveFile --> InSkills{Path is under resolve_skills_dir?}
    InSkills -->|Yes| CleanDirs[Remove empty parent dirs up to skills_dir]
    InSkills -->|No| Next[Continue to next orphan]
    CleanDirs --> Next
    RemoveShim --> Next
    PreserveShim --> Next
```

## Deferred / out of scope (with reason)

- Updating runner review/validate prompts (`agent_workflows/runner_shared.py`), review classifiers, CLI/doctor/attention hints, and syncing this repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` directories: owned by Order 02 so runner dispatch and live repo shims switch atomically.
  - Carrier: 99yeq-guw46
- Updating `.aw/system/workflows/index.md`, remaining workflow bodies/READMEs/templates, user documentation (`README.md`, `docs/`, `CHANGELOG.md`), and running whole-Set validation: owned by Order 03.
  - Carrier: 33neb-cev11
- Renaming the 64 per-workflow `.agents/skills/<name>/` directories themselves to `aw-<name>`: explicitly not part of `DECISIONS.md` D178 (D178 scoped `.agents/skills/` changes to removing `.agents/skills/aw/`; non-catalog skill trigger descriptions recognize `/aw-<verb>` without breaking skill package identity or `migration_compact` digest parity).
  - Carrier-Declined: out of scope per `DECISIONS.md` D178.

## Scope check

- Over-scope: none. Every listed file is either a direct generator/adapter/pointer module or a test module whose assertions directly verify generated shim paths, skill packages, or `AGENTS.md` pointer prose.
- Under-scope: none. Runner dispatch, repo shim sync, remaining workflow bodies, and user docs are explicitly carried by Orders 02 (`99yeq-guw46`) and 03 (`33neb-cev11`).

## Required tests / validation

- Run targeted unit and slow integration tests covering every modified area:
  ```sh
  python3 -m pytest tests/test_installer.py tests/test_agy_skill_install.py tests/test_engine_restored_behavior.py tests/test_askme_command_delivery.py tests/test_plain_command_delivery.py tests/test_agents_section_records.py tests/test_compat_migration_rollback.py tests/test_clean_delta.py tests/test_drain_workflow.py tests/test_exec_set_workflow.py tests/test_spec_review_attestation.py tests/test_cli.py tests/test_layout_migration.py tests/test_awphysical_tools.py tests/test_placement_switch_retire.py tests/test_manifest.py tests/test_plan_review_step_files.py tests/test_host_adapters_skills.py tests/test_migration_compact_shims.py -m ""
  ```
- Run the routine core test suite: `python3 -m pytest`
- Run the static type gate: `python3 -m mypy agent_workflows`
- Run `python3 -m tools.regen_agents_block --check` and confirm clean exit 0.

## Spec / documentation sync

- Updates `AGENTS.md` managed block via `python3 -m tools.regen_agents_block` and `.aw/system/workflows/askme/askme.md` trigger lines to keep `tests/test_agents_section_records.py` and `tests/test_askme_command_delivery.py` green.
- Remaining workflow bodies, `.aw/system/workflows/index.md`, `README.md`, `docs/`, and `CHANGELOG.md` are synced in Order 03 (`33neb-cev11`).

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted Python command output from `engine.generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"))` confirming exact shim count (54 total: 26 `aw-<verb>.md` + `README.md` per host dir), zero `aw.md` or bare `<verb>.md` keys, zero `Deprecation notice` / `Supported alias` substrings across all values, `validate_shim_grammar == True` and `is_shim_customized == False` for every non-README shim, `hasattr(engine, "aw_dispatcher_shim") is False`, and `is_stale_shim_customized` returning `False` on historical `aw.md` and deprecated bare shim strings.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted Python command output confirming `hasattr(host_adapters, "build_aw_router_skill_package") is False`, `host_adapters.generate_adapter_bundle(...)` emits 64 skill packages with `"aw"` absent from package names and every non-catalog package carrying `"/aw-" + w.command` in `trigger_description` with zero `validate_skill_package` findings, `clean_delta.build_default_adapter_manifest(...)` keys all use `aw-<verb>.md` with `.aw/system/workflows/<verb>/<verb>.md` identities, and `grep` on `agent_workflows/reporting_contract.py` shows zero `aw_dispatcher_shim` hits.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted output from `python3 -m tools.regen_agents_block --check` (exit 0), pasted `python3 -c` check confirming `engine.agents_pointer_prose("aw")` and `engine.agents_pointer_prose("legacy")` contain `/aw-askme` and `/aw-whatnext` and zero `/aw askme` occurrences, pasted grep confirming `.aw/system/workflows/askme/askme.md` contains `/aw-askme` and zero `/aw askme`, and pasted `python3 -m pytest tests/test_agents_section_records.py` pass output.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted pytest output with `-m ""` confirming passing checks across each updated unit: `tests/test_installer.py`, `tests/test_agy_skill_install.py`, `tests/test_engine_restored_behavior.py`, `tests/test_askme_command_delivery.py`, `tests/test_plain_command_delivery.py`, `tests/test_plan_review_step_files.py`, `tests/test_compat_migration_rollback.py`, `tests/test_clean_delta.py`, `tests/test_drain_workflow.py`, `tests/test_exec_set_workflow.py`, `tests/test_spec_review_attestation.py`, `tests/test_cli.py`, `tests/test_layout_migration.py`, `tests/test_awphysical_tools.py`, `tests/test_placement_switch_retire.py`, `tests/test_manifest.py`, `tests/test_host_adapters_skills.py`, and `tests/test_migration_compact_shims.py`, plus pasted bare `python3 -m pytest` summary and `python3 -m mypy agent_workflows` exit-0 output.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted pytest output specifically naming the new pre-2.0.0 upgrade-pruning test cases in `tests/test_installer.py` and `tests/test_agy_skill_install.py`, proving tracked-git and non-git pruning of `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/` (including empty parent directories), preservation of user-modified shims, and idempotent second-install output.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Changing generated shim filenames from `<verb>.md` and `aw.md` to `aw-<verb>.md` and removing `.agents/skills/aw/` in `engine.py`, `host_adapters.py`, and `clean_delta.py` immediately breaks the 19 existing test modules that assert on exact generated shim paths, skill package lists, and `AGENTS.md` pointer hashes; splitting the generator change from those test updates or from `AGENTS.md` regeneration would leave `main` red between plans.

Execution contract:
1. All open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize.
3. Honesty rule: paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit only this plan's changed files through `aw commit 77pim-zab17 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: run `aw ipd finalize 77pim-zab17 --actor <agent/model> --message "<summary>" --apply`.

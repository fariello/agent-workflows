---
id: 63gij-nek86
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/63gij-nek86.jsonl; use `aw show 63gij-nek86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire /plan-review-long workflow, shims, index, installer entries, docs, and tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 07 of specification `34var-nim29` (`34var-nim29 MD-4` and Section 15): retire `/plan-review-long` completely from the installed workflow tree, host command shims and skills, workflow index, managed-sections manifest, migration inventory, current documentation, and workflow tests, verified by installing into a fresh scratch repository (`34var-nim29 AC-15`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove workflow body, shims, index, and manifest entries

- [x] E-01 Delete `.aw/system/workflows/plan-review-long/` (all seven files: `plan-review-long.md`, `01-discover-and-snapshot.md`, `02-review-and-revise.md`, `03-resolve-and-finalize.md`, `review-rubric.md`, `report-template.md`, `README.md`) and remove its host command shims and skill directory (`.claude/commands/plan-review-long.md`, `.opencode/commands/plan-review-long.md`, `.agents/skills/plan-review-long/`). Remove the `plan-review-long` entry from `.aw/system/workflows/index.md` and `.agents/skills/aw/SKILL.md`, remove all nine `plan-review-long` entries from `.aw/system/managed-sections.json`, and refresh the `sha256` digest of `.aw/system/workflows/index.md` in `.aw/system/managed-sections.json` for `34var-nim29 G1` (`34var-nim29 MD-4`).
  - Depends on: none
  - Expected outcome: No `plan-review-long` workflow file, command shim, skill directory, index row, or managed-section entry exists in the repository, and `.aw/system/managed-sections.json` matches `.aw/system/workflows/index.md`.
  - Execution state: performed

- [x] E-02 Reconcile code references in `agent_workflows/migration_inventory.py` and comments in `agent_workflows/ipd_lint.py` so live inventory checks over `.aw/system/workflows/index.md` succeed without expecting a `plan-review-long` row: remove `"plan-review-long"` from `_COMMAND_FAMILY` and update `_command_disposition` so `cmd == "plan-review"` emits `aliases = ()` (avoiding dangling-alias failure in `check_completeness`), while keeping generic alias-deprecation helpers functional where compiler unit tests rely on synthetic alias fixtures.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/migration_inventory.py::build_inventory` and `check_completeness` succeed cleanly against the updated `.aw/system/workflows/index.md` with no missing-command or dangling-alias error for `plan-review-long`.
  - Execution state: performed

### Task group 2: Current documentation and tests

- [x] E-03 Update current workflow and repository documentation to remove active `/plan-review-long` recommendations and parity notes (using plain hyphens, zero em or en dashes in user-facing docs): `.aw/system/workflows/plan-review/plan-review.md`, `.aw/system/workflows/spec-review/README.md`, `.aw/system/workflows/templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, and `docs/reporting-contract.md`. Refresh the `sha256` digests in `.aw/system/managed-sections.json` for `.aw/system/workflows/plan-review/plan-review.md` and `.aw/system/workflows/templates/plans-README.md` after editing. Preserve historical entries in `CHANGELOG.md`, `DECISIONS.md`, and `.aw/records/` untouched.
  - Depends on: E-01
  - Expected outcome: Active docs describe `/plan-review` (with its step files under `.aw/system/workflows/plan-review/steps/`) as the sole plan-review workflow, contain no live references recommending `/plan-review-long`, and `.aw/system/managed-sections.json` hashes match all edited managed files.
  - Execution state: performed

- [x] E-04 Update existing workflow and live-manifest tests that read deleted `.aw/system/workflows/plan-review-long/` files or assert `plan-review-long` in the live `index.md` manifest: redirect `REVIEW_RUBRIC_FILE` in `tests/test_plan_review_feasibility_rule.py`, `tests/test_v_item_evidence_durability.py`, and `tests/test_v_item_demonstration_reachability.py` to `.aw/system/workflows/plan-review/steps/r2-executability.md`; drop deleted `plan-review-long/` paths from `tests/test_plan_review_step_files.py` and `tests/test_workflow_bodies_writing_standard.py`; retarget alias-invariant tests in `tests/test_migration_inventory_shared.py` from retired `plan-review-long` to the surviving alias `release-review-plan` and assert `plan-review` is independent; and update `tests/test_compat_migration_rollback.py::test_surface_manifest_commands_preserved` (live manifest check) to assert `plan-review` is present and `plan-review-long` is absent while leaving synthetic `AliasDiagnostics` tests untouched.
  - Depends on: E-01, E-02
  - Expected outcome: Every updated test suite passes without weakening any coverage of `plan-review`, `spec-review`, or alias-invariant rules.
  - Execution state: performed

- [x] E-05 Add a behavioral scratch-repository installation test in `tests/test_installer.py` verifying that running `aw install` (via `agent_workflows/engine.py::install_into_repo`) into a fresh temporary git repository installs zero `plan-review-long` workflow files, zero `plan-review-long` command shims or skills (`.claude/commands/`, `.opencode/commands/`, `.agents/skills/`), and zero `plan-review-long` rows in installed `.aw/system/workflows/index.md` (`34var-nim29 AC-15`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: The new scratch-repo installation test, `tests/test_manifest.py`, and the full repository test suite pass with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` metadata format and does not mutate any historical records under `.aw/records/`, `CHANGELOG.md`, or `DECISIONS.md`.
- **Installer source of truth and managed hashes**: `agent_workflows/engine.py::build_install_plan` reads the `<!-- WORKFLOWS-MANIFEST:BEGIN -->` table in `.aw/system/workflows/index.md` to decide which workflows and host shims (`claude`, `opencode`, `agents/skills`) to install, and `.aw/system/managed-sections.json` stores `sha256` digests for tracked managed files (including `index.md`, `plan-review/plan-review.md`, and `templates/plans-README.md`) as well as the nine deleted `plan-review-long` entries.
- **Fail-closed migration inventory and live manifest test**: `agent_workflows/migration_inventory.py::_COMMAND_FAMILY`, `_command_disposition`, and `check_completeness` inspect live `.aw/system/workflows/index.md` rows; removing `plan-review-long` from `index.md` requires setting `aliases = ()` on `plan-review`, retargeting alias-invariant tests in `tests/test_migration_inventory_shared.py` onto surviving `release-review-plan`, and updating the live-manifest assertion in `tests/test_compat_migration_rollback.py::test_surface_manifest_commands_preserved` (while keeping synthetic `AliasDiagnostics` and `tests/test_workflow_schema_compiler.py` fixtures intact).
- **Rubric G home after Stage 1 Order 01**: Evidence durability, feasibility, and demonstration-reachability rules live in `.aw/system/workflows/plan-review/steps/r2-executability.md`, so the three rubric-reading test files redirect there when `plan-review-long/review-rubric.md` is deleted.
- **Historical immutability**: `CHANGELOG.md`, `DECISIONS.md`, and executed/superseded artifacts under `.aw/records/` are historical records and must not be rewritten.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Workflow directory | `.aw/system/workflows/plan-review-long/` contains 7 markdown files. | Delete directory completely. |
| Shims & skills | `.claude/commands/plan-review-long.md`, `.opencode/commands/plan-review-long.md`, `.agents/skills/plan-review-long/`, and a catalog row in `.agents/skills/aw/SKILL.md` exist. | Delete shim/skill files and remove row from `aw/SKILL.md`. |
| Index & manifest | `.aw/system/workflows/index.md` row for `plan-review-long` and 9 entries in `.aw/system/managed-sections.json` exist; `managed-sections.json` also tracks `sha256` digests of `index.md`, `plan-review/plan-review.md`, and `templates/plans-README.md`. | Remove index row and all 9 managed-section entries, and refresh `sha256` digests for edited managed files. |
| Migration inventory | `agent_workflows/migration_inventory.py` registers `plan-review-long` in `_COMMAND_FAMILY` and emits `aliases = ("plan-review-long",)` on `plan-review` in `_command_disposition`. | Remove `plan-review-long` from `_COMMAND_FAMILY`, set `aliases = ()` for `plan-review`, and retarget live alias tests in `tests/test_migration_inventory_shared.py` to `release-review-plan`. |
| Current docs | `.aw/system/workflows/plan-review/plan-review.md`, `spec-review/README.md`, `templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, `docs/reporting-contract.md` still mention `/plan-review-long`. | Remove live `/plan-review-long` references from current docs only (no em/en dashes). |
| Workflow & live-manifest tests | Six workflow test files open deleted `plan-review-long/*.md` or expect `plan-review-long` in live inventory, AND `tests/test_compat_migration_rollback.py::test_surface_manifest_commands_preserved` asserts `"plan-review-long"` in the live `index.md` manifest. | Redirect rubric tests to `steps/r2-executability.md`, update all 7 test files (including `test_compat_migration_rollback.py`), and add scratch-repo install verification in `tests/test_installer.py`. |

## Proposed changes (ordered, validatable)

### Coupled surfaces cleaned during `/plan-review-long` retirement

```mermaid
erDiagram
    INDEX_MANIFEST ||--o{ HOST_SHIMS : generates
    INDEX_MANIFEST ||--o{ WORKFLOW_BODY : indexes
    INDEX_MANIFEST ||--o{ MIGRATION_INVENTORY : feeds
    MANAGED_SECTIONS ||--o{ WORKFLOW_BODY : tracks
    MANAGED_SECTIONS ||--o{ HOST_SHIMS : tracks
    CURRENT_DOCS }o--|| INDEX_MANIFEST : documents
```

### Detailed changes

1. **Remove workflow, shims, skills, index row, and manifest entries (`E-01`)**:
   - Delete `.aw/system/workflows/plan-review-long/`, `.claude/commands/plan-review-long.md`, `.opencode/commands/plan-review-long.md`, and `.agents/skills/plan-review-long/`.
   - Remove the `plan-review-long` row from `.aw/system/workflows/index.md` and `.agents/skills/aw/SKILL.md`.
   - Remove the 9 `.aw/system/workflows/plan-review-long/*`, `.claude/commands/plan-review-long.md`, and `.opencode/commands/plan-review-long.md` records from `.aw/system/managed-sections.json`, and refresh the `sha256` digest of `.aw/system/workflows/index.md`.
2. **Reconcile inventory and linter comments (`E-02`)**:
   - Update `agent_workflows/migration_inventory.py` (`_COMMAND_FAMILY` and `_command_disposition`) so `plan-review` is an independent canonical workflow with `aliases = ()` and does not expect `plan-review-long` in the live `index.md` manifest, while retaining any helper symbols needed by synthetic alias-deprecation unit tests (`tests/test_workflow_schema_compiler.py` and the synthetic `AliasDiagnostics` cases in `tests/test_compat_migration_rollback.py`).
   - Update active explanatory comments in `agent_workflows/ipd_lint.py` where they refer to `plan-review-long` as a live workflow.
3. **Clean current docs and refresh managed hashes (`E-03`)**:
   - Edit `.aw/system/workflows/plan-review/plan-review.md`, `.aw/system/workflows/spec-review/README.md`, `.aw/system/workflows/templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, and `docs/reporting-contract.md` to remove active references to `/plan-review-long` and point solely to `/plan-review` (using plain hyphens, no em or en dashes).
   - Refresh the `sha256` digests of `.aw/system/workflows/plan-review/plan-review.md` and `.aw/system/workflows/templates/plans-README.md` in `.aw/system/managed-sections.json`.
4. **Update workflow and live-manifest tests and add AC-15 install check (`E-04`, `E-05`)**:
   - Redirect `REVIEW_RUBRIC_FILE` in `tests/test_plan_review_feasibility_rule.py`, `tests/test_v_item_evidence_durability.py`, and `tests/test_v_item_demonstration_reachability.py` to `.aw/system/workflows/plan-review/steps/r2-executability.md`.
   - Drop deleted `plan-review-long/` paths from `tests/test_plan_review_step_files.py` and `tests/test_workflow_bodies_writing_standard.py`.
   - Reconcile `tests/test_migration_inventory_shared.py` (retargeting alias-invariant mutation tests to surviving `release-review-plan` and asserting `plan-review` has no retired alias) and update `tests/test_compat_migration_rollback.py::test_surface_manifest_commands_preserved` to assert `"plan-review"` is present and `"plan-review-long"` is absent from the live manifest (keeping synthetic `AliasDiagnostics` tests untouched).
   - Add a scratch-repository install test in `tests/test_installer.py` performing a full `aw install` via `agent_workflows/engine.py::install_into_repo` into a temporary git repository and asserting zero `plan-review-long` files, shims, skills, or index rows (`34var-nim29 AC-15`).

## Deferred / out of scope (with reason)

- Rewriting historical entries in `CHANGELOG.md`, `DECISIONS.md`, or `.aw/records/`: historical records preserve past state and must not be altered.
  - Carrier-Declined: historical preservation policy (`technical-writing.md` rule 3).
- Switching the default CLI value of `--review-mode` in `agent_workflows/runner_shared.py` from `single` to `steps`: not part of spec `34var-nim29` Section 15 Order 07 (retiring `/plan-review-long`), and changing the default affects existing single-mode runner test harnesses separately.
  - Carrier-Declined: outside the scope of spec `34var-nim29` Section 15 Order 07.
- Deleting the generic alias-deprecation compiler fixture in `tests/fixtures/workflow-src/plan-review/workflow.yaml`, `tests/test_workflow_schema_compiler.py`, and the synthetic `AliasDiagnostics` tests in `tests/test_compat_migration_rollback.py` (L556-613): those test generic workflow-compiler alias mechanics on synthetic fixtures, not the live installed workflow tree.
  - Carrier-Declined: synthetic compiler test fixture independent of live installation.

## Scope check

- Over-scope: none. Every file in `scope_paths` (inspected via `aw show 63gij-nek86`) is a direct `/plan-review-long` file, shim, index, manifest, inventory entry, current doc, or affected test.
- Under-scope: none. Every non-record occurrence of `plan-review-long` discovered by repository-wide `git grep -l plan-review-long` is accounted for (including `tests/test_compat_migration_rollback.py` added to `scope_paths`).

## Required tests / validation

1. Run `python3 -m pytest tests/test_installer.py tests/test_manifest.py tests/test_migration_inventory_shared.py tests/test_plan_review_feasibility_rule.py tests/test_plan_review_step_files.py tests/test_v_item_demonstration_reachability.py tests/test_v_item_evidence_durability.py tests/test_workflow_bodies_writing_standard.py tests/test_workflow_schema_compiler.py tests/test_compat_migration_rollback.py`.
2. Run a live `aw install` into a scratch temporary directory and verify `plan-review-long` is absent from installed workflows, command shims, skills, and `index.md`.
3. Run the full repository test suite with bare `python3 -m pytest` and `aw check all`.

## Spec / documentation sync

- Updates current docs (`README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, `docs/reporting-contract.md`) and workflow docs (`plan-review.md`, `spec-review/README.md`, `templates/plans-README.md`) in `E-03`.
- No spec amendments are required; `34var-nim29 MD-4` and Section 15 Order 07 already authorize retirement.

## Open questions

### OQ-01: Should existing upgraded target repos have stale `plan-review-long` shims pruned on `aw update`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Existing `agent_workflows/engine.py` managed-file pruning already reconciles removed manifest entries on update for tracked managed paths, and `34var-nim29 AC-15` specifically requires verifying a fresh install into a scratch repository has no `plan-review-long` in workflows, shims, or index. No custom migration hook is needed. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `rg --hidden -l "plan-review-long" .aw/system/ .claude/ .opencode/ .agents/` output showing zero matches, confirming deletion of the workflow directory, shims, skills, index row, and managed-sections entries, plus a check that `.aw/system/managed-sections.json` `sha256` for `.aw/system/workflows/index.md` matches the file on disk.
  - Observed evidence: `rg --hidden -l "plan-review-long" .aw/system/ .claude/ .opencode/ .agents/` returned zero matches (`exit=1`, no stdout); `.aw/system/managed-sections.json` hash verification: `.aw/system/workflows/index.md: recorded=b092218687bb0994d8f6270bf6c687a09a2ccb40f6c175c3e20c2a71ab2a24db disk=b092218687bb0994d8f6270bf6c687a09a2ccb40f6c175c3e20c2a71ab2a24db match=True` (commit `7dfdc4ff8`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_migration_inventory_shared.py tests/test_workflow_schema_compiler.py tests/test_compat_migration_rollback.py` output showing all live inventory and synthetic compiler/alias tests pass against the updated live `index.md`.
  - Observed evidence: `python3 -m pytest tests/test_migration_inventory_shared.py tests/test_workflow_schema_compiler.py tests/test_compat_migration_rollback.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 95 passed in 2.67s` (exit 0, commit `7dfdc4ff8`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `rg -n "plan-review-long" README.md ARCHITECTURE.md docs/ .aw/system/workflows/` output returning zero matches, confirming all active documentation no longer references `/plan-review-long` (with zero em or en dashes introduced), `git diff --name-only CHANGELOG.md DECISIONS.md` is empty, and `.aw/system/managed-sections.json` `sha256` hashes match edited `plan-review/plan-review.md` and `templates/plans-README.md`.
  - Observed evidence: `rg -n "plan-review-long" README.md ARCHITECTURE.md docs/ .aw/system/workflows/` returned zero matches (`exit=1`, no stdout); `git diff 5f14f41d7..HEAD --name-only CHANGELOG.md DECISIONS.md` returned empty output (`diff_empty=0`); dash check reported `zero em/en dashes in all 7 edited docs`; managed-sections hash check: `.aw/system/workflows/plan-review/plan-review.md: recorded=831d855eb845edcfa156dc573ea8844f5500527f547d819c2d423ac176aa5cd8 disk=831d855eb845edcfa156dc573ea8844f5500527f547d819c2d423ac176aa5cd8 match=True` and `.aw/system/workflows/templates/plans-README.md: recorded=c058d413909b73ad76acfd56e44c97f5673245139c0150404d686f4712724a90 disk=c058d413909b73ad76acfd56e44c97f5673245139c0150404d686f4712724a90 match=True` (commit `7dfdc4ff8`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_plan_review_step_files.py tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_feasibility_rule.py tests/test_v_item_evidence_durability.py tests/test_v_item_demonstration_reachability.py tests/test_migration_inventory_shared.py tests/test_compat_migration_rollback.py` output showing all updated workflow and live-manifest tests pass.
  - Observed evidence: `python3 -m pytest tests/test_plan_review_step_files.py tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_feasibility_rule.py tests/test_v_item_evidence_durability.py tests/test_v_item_demonstration_reachability.py tests/test_migration_inventory_shared.py tests/test_compat_migration_rollback.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 80 passed in 4.44s` (exit 0, commit `7dfdc4ff8`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_installer.py tests/test_manifest.py` output confirming the scratch-repository install test (`34var-nim29 AC-15`) verifies zero `plan-review-long` files in installed workflows, command shims, skills, and `index.md`, plus the pass summary of bare `python3 -m pytest` and `aw check all`. Code path: `agent_workflows/engine.py::install_into_repo` invoked by the scratch-repo test in `tests/test_installer.py` (added by E-05).
  - Observed evidence: `python3 -m pytest -m "" tests/test_installer.py tests/test_manifest.py` (including `AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long` and post-commit `test_retired_plans_readme_repaired_while_user_readme_preserved`; note `tests/test_installer.py` carries module-level `pytest.mark.slow`, so `-m ""` executes all 165 tests) -> `165 passed in 19.49s` (exit 0); live scratch-repo `python3 -m agent_workflows install -y <scratch>` verified `plan-review present: True`, `prl_paths: []`, `index_hits: []`, `aw_skill_hits: []`, `mf_hits: []`, `SCRATCH INSTALL VERIFIED CLEAN`; full core suite via `aw suite` -> `3944 passed, 1 skipped, 11 warnings in 78.84s (0:01:18)` (exit 0); `aw check all` reported 4043 artifacts checked with 0 new regressions (only the pre-existing `check.system-layout-missing` warning, 49 pre-existing info items, and `check.scope-drift` on `agent_workflows/engine.py` justified via `--scope-reason` for `RETIRED_SCAFFOLD_README_HASHES['plans']`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT: stay within declared `scope_paths` (inspected via `aw show 63gij-nek86`), justifying any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`; every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 63gij-nek86 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 63gij-nek86 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

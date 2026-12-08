---
id: 63gij-nek86
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/63gij-nek86.jsonl; use `aw show 63gij-nek86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire /plan-review-long workflow, shims, index, installer entries, docs, and tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 07 of specification `34var-nim29` (MD-4 and Section 15): retire `/plan-review-long` completely from the installed workflow tree, host command shims and skills, workflow index, managed-sections manifest, migration inventory, current documentation, and workflow tests, verified by installing into a fresh scratch repository (`34var-nim29 AC-15`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove workflow body, shims, index, and manifest entries

- [ ] E-01 Delete `.aw/system/workflows/plan-review-long/` (all seven files: `plan-review-long.md`, `01-discover-and-snapshot.md`, `02-review-and-revise.md`, `03-resolve-and-finalize.md`, `review-rubric.md`, `report-template.md`, `README.md`) and remove its host command shims and skill directory (`.claude/commands/plan-review-long.md`, `.opencode/commands/plan-review-long.md`, `.agents/skills/plan-review-long/`). Remove the `plan-review-long` entry from `.aw/system/workflows/index.md`, `.agents/skills/aw/SKILL.md`, and `.aw/system/managed-sections.json` for `34var-nim29 G1` (MD-4).
  - Depends on: none
  - Expected outcome: No `plan-review-long` workflow file, command shim, skill directory, index row, or managed-section entry exists in the repository.
  - Execution state: pending

- [ ] E-02 Reconcile code references in `agent_workflows/migration_inventory.py` and comments in `agent_workflows/ipd_lint.py` so live inventory checks over `.aw/system/workflows/index.md` succeed without expecting a `plan-review-long` row, while keeping generic alias-deprecation helpers functional where compiler unit tests rely on synthetic alias fixtures.
  - Depends on: E-01
  - Expected outcome: `migration_inventory.build_inventory(repo_root)` succeeds cleanly against the updated `.aw/system/workflows/index.md` with no missing-command error for `plan-review-long`.
  - Execution state: pending

### Task group 2: Current documentation and tests

- [ ] E-03 Update current workflow and repository documentation to remove active `/plan-review-long` recommendations and parity notes: `.aw/system/workflows/plan-review/plan-review.md`, `.aw/system/workflows/spec-review/README.md`, `.aw/system/workflows/templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, and `docs/reporting-contract.md`. Preserve historical entries in `CHANGELOG.md`, `DECISIONS.md`, and `.aw/records/` untouched.
  - Depends on: E-01
  - Expected outcome: Active docs describe `/plan-review` (with its step files under `.aw/system/workflows/plan-review/steps/`) as the sole plan-review workflow and contain no live references recommending `/plan-review-long`.
  - Execution state: pending

- [ ] E-04 Update existing workflow tests that directly read `.aw/system/workflows/plan-review-long/` files so they test `.aw/system/workflows/plan-review/steps/` and `.aw/system/workflows/spec-review/` cleanly without expecting deleted `plan-review-long` files: `tests/test_plan_review_step_files.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_v_item_evidence_durability.py`, `tests/test_v_item_demonstration_reachability.py`, and `tests/test_migration_inventory_shared.py`.
  - Depends on: E-01, E-02
  - Expected outcome: Every updated test suite passes without weakening any coverage of `plan-review` or `spec-review` rules.
  - Execution state: pending

- [ ] E-05 Add a behavioral scratch-repository installation test in `tests/test_installer.py` verifying that running `aw install` into a fresh temporary git repository installs zero `plan-review-long` workflow files, zero `plan-review-long` command shims or skills (`.claude/commands/`, `.opencode/commands/`, `.agents/skills/`), and zero `plan-review-long` rows in installed `.aw/system/workflows/index.md` (`34var-nim29 AC-15`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: The new scratch-repo installation test and the full repository test suite pass with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` metadata format and does not mutate any historical records under `.aw/records/`, `CHANGELOG.md`, or `DECISIONS.md`.
- **Installer source of truth**: `agent_workflows/engine.py::build_install_plan` reads the `<!-- WORKFLOWS-MANIFEST:BEGIN -->` table in `.aw/system/workflows/index.md` to decide which workflows and host shims (`claude`, `opencode`, `agents/skills`) to install, and tracks managed files in `.aw/system/managed-sections.json`.
- **Fail-closed migration inventory**: `agent_workflows/migration_inventory.py::_COMMAND_FAMILY` and `check_completeness` inspect live `.aw/system/workflows/index.md` rows; removing `plan-review-long` from `index.md` requires reconciling its active command-family entry in `migration_inventory.py` and `tests/test_migration_inventory_shared.py`, while preserving synthetic alias-migration tests (`tests/test_compat_migration_rollback.py`, `tests/test_workflow_schema_compiler.py`, `tests/fixtures/workflow-src/plan-review/workflow.yaml`).
- **Historical immutability**: `CHANGELOG.md`, `DECISIONS.md`, and executed/superseded artifacts under `.aw/records/` are historical records and must not be rewritten.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Workflow directory | `.aw/system/workflows/plan-review-long/` contains 7 markdown files. | Delete directory completely. |
| Shims & skills | `.claude/commands/plan-review-long.md`, `.opencode/commands/plan-review-long.md`, `.agents/skills/plan-review-long/`, and a catalog row in `.agents/skills/aw/SKILL.md` exist. | Delete shim/skill files and remove row from `aw/SKILL.md`. |
| Index & manifest | `.aw/system/workflows/index.md` line for `plan-review-long` and 9 entries in `.aw/system/managed-sections.json` exist. | Remove index row and all 9 managed-section entries. |
| Migration inventory | `agent_workflows/migration_inventory.py` registers `plan-review-long` in `_COMMAND_FAMILY` and aliases `plan-review` to it. | Reconcile live inventory table and `tests/test_migration_inventory_shared.py`. |
| Current docs | `.aw/system/workflows/plan-review/plan-review.md`, `spec-review/README.md`, `templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, `docs/reporting-contract.md` still mention `/plan-review-long`. | Remove live `/plan-review-long` references from current docs only. |
| Workflow tests | Six test files directly open `.aw/system/workflows/plan-review-long/*.md` or expect `plan-review-long` in live inventory. | Update those test files and add scratch-repo install verification in `tests/test_installer.py`. |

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
   - Remove the `.aw/system/workflows/plan-review-long/*`, `.claude/commands/plan-review-long.md`, and `.opencode/commands/plan-review-long.md` records from `.aw/system/managed-sections.json`.
2. **Reconcile inventory and linter comments (`E-02`)**:
   - Update `agent_workflows/migration_inventory.py` so `plan-review` is an independent canonical workflow without expecting `plan-review-long` in the live `index.md` manifest, while retaining any helper symbols needed by synthetic alias-deprecation unit tests (`tests/test_workflow_schema_compiler.py`, `tests/test_compat_migration_rollback.py`).
   - Update active explanatory comments in `agent_workflows/ipd_lint.py` where they refer to `plan-review-long` as a live workflow.
3. **Clean current docs (`E-03`)**:
   - Edit `.aw/system/workflows/plan-review/plan-review.md`, `.aw/system/workflows/spec-review/README.md`, `.aw/system/workflows/templates/plans-README.md`, `README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, and `docs/reporting-contract.md` to remove active references to `/plan-review-long` and point solely to `/plan-review`.
4. **Update workflow tests and add AC-15 install check (`E-04`, `E-05`)**:
   - Remove deleted `plan-review-long/` paths from `tests/test_plan_review_step_files.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_v_item_evidence_durability.py`, `tests/test_v_item_demonstration_reachability.py`, and reconcile `tests/test_migration_inventory_shared.py`.
   - Add `test_install_omits_retired_plan_review_long` to `tests/test_installer.py` performing a full `aw install` into a scratch git repository and asserting zero `plan-review-long` files, shims, skills, or index rows.

## Deferred / out of scope (with reason)

- Rewriting historical entries in `CHANGELOG.md`, `DECISIONS.md`, or `.aw/records/`: historical records preserve past state and must not be altered.
  - Carrier-Declined: historical preservation policy (`technical-writing.md` rule 3).
- Switching the default CLI value of `--review-mode` in `agent_workflows/runner_shared.py` from `single` to `steps`: not part of spec `34var-nim29` Section 15 Order 07 (retiring `/plan-review-long`), and changing the default affects existing single-mode runner test harnesses separately.
  - Carrier-Declined: outside the scope of spec `34var-nim29` Section 15 Order 07.
- Deleting the generic alias-deprecation compiler fixture in `tests/fixtures/workflow-src/plan-review/workflow.yaml`, `tests/test_workflow_schema_compiler.py`, and `tests/test_compat_migration_rollback.py`: those test generic workflow-compiler alias mechanics on synthetic fixtures, not the live installed workflow tree.
  - Carrier-Declined: synthetic compiler test fixture independent of live installation.

## Scope check

- Over-scope: none. Every listed path is a direct `/plan-review-long` file, shim, index, manifest, inventory entry, current doc, or affected test.
- Under-scope: none. Every non-record occurrence of `plan-review-long` discovered by repository-wide `rg --hidden` is accounted for.

## Required tests / validation

1. Run `python3 -m pytest tests/test_installer.py tests/test_migration_inventory_shared.py tests/test_plan_review_feasibility_rule.py tests/test_plan_review_step_files.py tests/test_v_item_demonstration_reachability.py tests/test_v_item_evidence_durability.py tests/test_workflow_bodies_writing_standard.py tests/test_workflow_schema_compiler.py tests/test_compat_migration_rollback.py`.
2. Run a live `aw install` into a scratch temporary directory and verify `plan-review-long` is absent from installed workflows, command shims, skills, and `index.md`.
3. Run the full repository test suite with bare `python3 -m pytest` and `aw check all`.

## Spec / documentation sync

- Updates current docs (`README.md`, `ARCHITECTURE.md`, `docs/artifact-lifecycles.md`, `docs/reporting-contract.md`) and workflow docs (`plan-review.md`, `spec-review/README.md`, `templates/plans-README.md`) in `E-03`.
- No spec amendments are required; `34var-nim29` MD-4 and Section 15 Order 07 already authorize retirement.

## Open questions

### OQ-01: Should existing upgraded target repos have stale `plan-review-long` shims pruned on `aw update`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Existing `agent_workflows/engine.py` managed-file pruning already reconciles removed manifest entries on update for tracked managed paths, and `34var-nim29` AC-15 specifically requires verifying a fresh install into a scratch repository has no `plan-review-long` in workflows, shims, or index. No custom migration hook is needed. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `rg --hidden -l "plan-review-long" .aw/system/ .claude/ .opencode/ .agents/` output showing zero matches, confirming deletion of the workflow directory, shims, skills, index row, and managed-sections entries.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_migration_inventory_shared.py tests/test_workflow_schema_compiler.py tests/test_compat_migration_rollback.py` output showing all tests pass against the updated live `index.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `rg -n "plan-review-long" README.md ARCHITECTURE.md docs/ .aw/system/workflows/` output returning zero matches, confirming all active documentation no longer references `/plan-review-long` while `git diff --name-only CHANGELOG.md DECISIONS.md` is empty.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_plan_review_step_files.py tests/test_workflow_bodies_writing_standard.py tests/test_plan_review_feasibility_rule.py tests/test_v_item_evidence_durability.py tests/test_v_item_demonstration_reachability.py` output showing all updated workflow tests pass.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_installer.py -k plan_review_long` output AND the pass summary of bare `python3 -m pytest` plus `aw check all`, proving `34var-nim29 AC-15` that a scratch-repository install contains no `plan-review-long` in installed workflows, command shims, skills, or `index.md`. Code path: `agent_workflows/engine.py::install_into_repo` invoked by the scratch-repo test in `tests/test_installer.py` (added by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 63gij-nek86 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 63gij-nek86 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

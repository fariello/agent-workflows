---
id: 74vot-mar10
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/74vot-mar10.jsonl; use `aw show 74vot-mar10`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix aw install --to-aw commit staging, config reconciliation, transaction closure, and migrated README refresh

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the post-migration repository hygiene defects from backlog item `28tug-tir65` (Acceptance Criteria 1 through 4) so `aw install --to-aw` stages and commits `.aw/.gitignore` and all layout-migration moves cleanly, reconciles legacy `.aw/config/config.json` with `.aw/config/project.json`, closes completed layout transactions in `aw migrate-layout status`, refreshes migrated framework-managed READMEs without dangling `.agents/` warnings, and leaves `aw migrate --dry-run` reporting no pending layout migration.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Layout migration staging and transaction closure

- [ ] E-01 Update `tools/migrations/layout_migration.py` to stage `.aw/.gitignore`, close completed transactions in status reporting, and keep `commit_paths()` consistent with reconciled config files.
  1. In `MigrationManager._ensure_gitignore`, after `engine._ensure_aw_gitignore(Path(self.target_repo))` writes or confirms `.aw/.gitignore`, stage `.aw/.gitignore` with `_run_git(Path(self.target_repo), ["add", "--", str(gi)])` when the target is a git working tree and `.aw/.gitignore` is not git-ignored. Keep rollback behavior intact: `rollback_migration` still removes `.aw/.gitignore` (and unstages it from the index if staged) when `gitignore_written.created` is true.
  2. In `MigrationManager.status_migration`, return `"active": tx.get("status") not in ("completed", "rolled_back")` instead of hardcoding `"active": True` whenever `migration_transaction.json` exists. Keep `"transaction_id"`, `"status"`, `"last_verified_checkpoint"`, `"authority"`, `"target_backend"`, `"switch_receipt"`, and `"retention_manifest"` unchanged so `aw migrate-layout rollback` continues to work after completion.
  3. In `MigrationManager.commit_paths`, return `.aw/.gitignore` whenever `gi.get("written")` is true or `.aw/.gitignore` is present and modified/untracked, and include `.aw/config/config.json` only when that file still exists on disk (already guarded by `if cfg.is_file():`).
  - Depends on: none
  - Expected outcome: Layout migration stages `.aw/.gitignore` when writing it, `aw migrate-layout status` reports `Active Transaction: False` with `Status: completed` and `Authority: switched` after migration completes, and `aw migrate-layout rollback` still reverses a completed migration cleanly.
  - Execution state: pending

### Task group 2: Installer staging, commit path merging, and migrated README refresh

- [ ] E-02 Update `agent_workflows/engine.py` so `install_into_repo` and `prompt_and_run_commit` stage untracked installer/migration files before `git commit --only`, accept extra migration commit paths, and refresh all framework-shipped legacy READMEs.
  1. In `install_into_repo`, after the `_ensure_aw_gitignore(repo_root)` check, also stage `AW_GITIGNORE_PATH` via `git_add_optional(repo_root, AW_GITIGNORE_PATH)` when `not clean and not dry_run and use_git and (repo_root / AW_GITIGNORE_PATH).is_file() and not git_is_tracked(repo_root, AW_GITIGNORE_PATH)`. This covers the case where `layout_migration._ensure_gitignore` wrote `.aw/.gitignore` before `install_into_repo` ran and `_ensure_aw_gitignore` returned `False`.
  2. In `prompt_and_run_commit`, add an optional keyword parameter `extra_commit_paths: Sequence[str] | None = None` (default `None` so existing callers remain backward-compatible). When `extra_commit_paths` is provided, merge each non-empty repo-relative path into `files_to_commit` (deriving its display label from git status: `"removed"` for deletions, `"added"` for additions/untracked, `"modified"` for modifications/renames) before the `git status --porcelain` filter runs.
  3. In `prompt_and_run_commit`, before building `paths_list` and invoking `git commit --only -m <msg> -- <paths_list>`, check whether any path in `files_to_commit` is untracked (`??` in `git status --porcelain`) and stage those untracked paths with `git add -- <untracked_paths>` so `git commit --only` never aborts with `error: pathspec '<path>' did not match any file(s) known to git`.
  4. In `RETIRED_RECORDS_ROOT_README_HASHES` (or a layout-aware retired set in `ensure_plans_readmes`), include the normalized hash of `.aw/system/workflows/templates/agents-legacy-README.md` (and any historical versions of `agents-legacy-README.md` or record-tree templates in git history whose `.agents/` references were not yet in the retired census) ONLY when `layout == "aw"`. Do not treat `agents-legacy-README.md` as retired when `layout == "legacy"`, and preserve genuinely user-customized READMEs verbatim.
  - Depends on: none
  - Expected outcome: `prompt_and_run_commit` never fails on untracked `.aw/.gitignore`, includes layout-migration paths without flagging them as unrelated staged files, and `ensure_plans_readmes` / `ensure_docs_readmes` / `ensure_prompts_readmes` refresh every migrated framework-shipped legacy README (including `agents-legacy-README.md`) so `doctor.probe_installed_doc_references` emits zero warnings for framework-managed READMEs.
  - Execution state: pending

### Task group 3: CLI wiring for `--to-aw` commit paths, config reconciliation, and pre-flight ordering

- [ ] E-03 Wire migration commit paths and `.aw/config/config.json` reconciliation through `agent_workflows/cli.py`.
  1. Update `_handle_legacy_migration` (or add a companion return helper while preserving `_handle_legacy_migration`'s existing boolean contract for direct unit-test callers) so `_run_install`, `_install_all`, and `_run_setup` know: (a) whether a legacy layout migration ran in this invocation, (b) whether `.aw/config/config.json` was freshly synthesized by that migration (not previously tracked in git), and (c) the migration's `mgr.commit_paths()`.
  2. In `_run_install`, after `persist_project_policy` writes `.aw/config/project.json` (and in `_install_all` / `_run_setup` after layout migration creates `.aw/config/project.json`), if `.aw/config/config.json` was freshly synthesized by the migration, is not tracked in git, and `.aw/config/project.json` exists on disk, remove the redundant untracked `.aw/config/config.json` (and drop it from `migration_commit_paths`). Preserve `.aw/config/config.json` when it was already tracked in git or when `aw migrate-layout` runs standalone without `aw install`.
  3. Thread `extra_commit_paths=migration_commit_paths` into `_install_one` and `_install_one_impl`, and pass it to `engine.prompt_and_run_commit(...)` so accepting the commit prompt commits all layout-migration moves, leftover deletions, `.aw/.gitignore`, `.aw/config/project.json`, and framework sync files in one clean commit with exit code 0.
  4. In `_run_install`, run `_diagnostics_ok(repo_root, args)` before `_handle_legacy_migration(repo_root, args, term)` (matching `_install_all` and `_run_setup`) so migration-staged `git mv` changes do not trigger a false dirty-repository warning during the same `aw install --to-aw` invocation.
  - Depends on: E-01, E-02
  - Expected outcome: Running `aw install --to-aw --yes` on a clean legacy `.agents/` repository produces no false dirty-repo warning, commits all migration and sync changes in one clean commit (exit 0), leaves zero untracked files (`git status --porcelain` is empty), and keeps standalone `aw migrate-layout` behavior unchanged.
  - Execution state: pending

### Task group 4: Behavioral tests and validation

- [ ] E-04 Add behavioral tests in `tests/test_layout_migration.py`, `tests/test_install_commit.py`, and `tests/test_installer.py` verifying all changes in `E-01` through `E-03`.
  1. In `tests/test_install_commit.py`, add a behavioral test where `.aw/.gitignore` exists on disk as an untracked file (`??`) and `extra_commit_paths` includes staged `git mv` paths; verify `prompt_and_run_commit` stages `.aw/.gitignore`, does not report `extra_commit_paths` as unrelated staged files, commits with exit code 0, and leaves `git status --porcelain` empty.
  2. In `tests/test_layout_migration.py`, add tests verifying: (a) after `execute_migration` completes, `mgr.status_migration()` returns `active=False`, `status="completed"`, and `authority="switched"`, while `mgr.rollback_migration()` still reverses the migration cleanly; (b) `aw install --to-aw --yes` on a legacy `.agents/` repository with `.agents/docs/README.md` and `.agents/skills/` commits with exit code 0, leaves zero untracked files (no untracked `.aw/.gitignore` or `.aw/config/config.json`), leaves no `.aw/records/docs/` directory, and makes `aw migrate --dry-run` report no pending layout migration under both `--leftovers remove` and `--leftovers defer`.
  3. In `tests/test_installer.py`, add a test migrating a legacy `.agents/` repository populated with shipped legacy framework READMEs (including `agents-legacy-README.md`, legacy `plans-README.md`, `prompts-README.md`, and `agents-docs-prompts-README.md`) plus one user-customized README; verify `aw install --to-aw --yes` refreshes every framework-shipped README so `doctor.probe_installed_doc_references` emits zero warnings for framework-managed READMEs while preserving the user-customized README verbatim.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new and existing tests in `tests/test_layout_migration.py`, `tests/test_install_commit.py`, `tests/test_installer.py`, and `tests/test_migrate_layout_cli.py` pass with zero failures.
  - Execution state: pending

- [ ] E-05 Run static type checking, targeted pytest suites, bare core `python3 -m pytest`, and leak scanning, then commit path-scoped with `aw commit 74vot-mar10 -- <changed paths>`.
  - Depends on: E-04
  - Expected outcome: `mypy`, targeted suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tools/migrations/layout_migration.py` is loaded dynamically through `agent_workflows/migrations/chain.py::load_tools_migration("layout_migration")`. It owns `MigrationManager._ensure_gitignore`, `MigrationManager._stamp_cutovers`, `MigrationManager.status_migration`, `MigrationManager.commit_paths`, `MigrationManager.execute_migration`, and `MigrationManager.rollback_migration`.
- Empirical reproduction on a legacy `.agents/` fixture on current `main` confirmed four active defects:
  1. `MigrationManager._ensure_gitignore` writes `.aw/.gitignore` without staging it; `engine.py::install_into_repo` calls `git_add_optional` only when `_ensure_aw_gitignore` returns `True` (it returns `False` because the file already carries every rule); `engine.py::prompt_and_run_commit` detects `?? .aw/.gitignore` via `git status --porcelain`, adds it to `files_to_commit`, and executes `git commit --only -- <paths>`, which aborts with `error: pathspec '.aw/.gitignore' did not match any file(s) known to git`.
  2. `cli.py::_handle_legacy_migration` returns only a boolean (`kept_legacy`) and drops `mgr.commit_paths()`, so `prompt_and_run_commit` warns about all migration `git mv` paths as unrelated staged files and leaves `.aw/config/config.json` untracked beside `.aw/config/project.json`.
  3. `MigrationManager.status_migration` hardcodes `"active": True` whenever `migration_transaction.json` exists, even when `tx.get("status") == "completed"`.
  4. `engine.py::RETIRED_RECORDS_ROOT_README_HASHES` omits the hash of `.aw/system/workflows/templates/agents-legacy-README.md`, so migrating a legacy repository that carries `agents-legacy-README.md` at `.agents/README.md` leaves `.aw/records/README.md` pointing at missing `workflows/index.md` and `docs/*` paths and emits dangling-reference warnings from `doctor.probe_installed_doc_references`.
- Two related fixes from backlog item `28tug-tir65` already landed on `main` and must be preserved without regression:
  - Commit `c5400fb52` (`agent_workflows/layout_inventory.py::classify_item`) classifies `.agents/docs/README.md` and `.agents/records/docs/README.md` as `disposition: "regenerate"` (`destination_relpath_override: "records/README.md"`), preventing `.aw/records/docs/` creation.
  - Commit `0ab6dbc3b` (`agent_workflows/cli.py::_run_migrate_bare` and `tools/migrations/m0001_discover.py::_compute_layout_stage_needed`) ignores `.agents/skills/` and switched-authority deferred leftovers when deciding whether Step 1 (`layout`) is pending.
  - Commit `817057d4c` (`agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`) repairs retired framework-shipped templates for `plans`, `prompts`, `prompt_library`, `walkthroughs`, `research`, `specs`, and `comms`.
- Standalone `aw migrate-layout` tests in `tests/test_layout_migration.py` and `tests/test_migrate_layout_cli.py` explicitly assert that `.aw/config/config.json` exists after standalone `aw migrate-layout`; therefore `.aw/config/config.json` reconciliation must occur only when `aw install --to-aw` persists `.aw/config/project.json` and `config.json` was freshly synthesized (untracked).
- Tests must assert observable behavior and outcomes only (no source-code inspection tests using `inspect`, `ast`, or regex).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `tools/migrations/layout_migration.py::MigrationManager._ensure_gitignore`, `agent_workflows/engine.py::install_into_repo`, `agent_workflows/engine.py::prompt_and_run_commit` | `.aw/.gitignore` is written untracked during `--to-aw`, skipped by `git_add_optional` when already populated, added to `files_to_commit`, and passed to `git commit --only -- <paths>`, causing git to fail with `error: pathspec '.aw/.gitignore' did not match any file(s) known to git`. |
| F-02 | `agent_workflows/cli.py::_handle_legacy_migration`, `agent_workflows/cli.py::_run_install`, `agent_workflows/engine.py::prompt_and_run_commit` | Layout-migration `mgr.commit_paths()` are never passed to `prompt_and_run_commit`, so migration moves are flagged as unrelated staged files and omitted from `--only`, while migration-synthesized `.aw/config/config.json` stays untracked beside `.aw/config/project.json`. |
| F-03 | `tools/migrations/layout_migration.py::MigrationManager.status_migration` | Hardcodes `"active": True` whenever `migration_transaction.json` exists, reporting `Active Transaction: True` even after `Status: completed` and `Authority: switched`. |
| F-04 | `agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES`, `.aw/system/workflows/templates/agents-legacy-README.md` | `agents-legacy-README.md` is missing from the `aw`-layout retired records-root README hash set, leaving dangling `workflows/index.md` and `docs/*` references after `--to-aw`. |
| F-05 | `agent_workflows/cli.py::_run_install` | Runs `_diagnostics_ok` after `_handle_legacy_migration`, printing a spurious dirty-repository warning for the migration's own staged `git mv` operations. |

## Proposed changes (ordered, validatable)

1. `E-01`: Stage `.aw/.gitignore` in `tools/migrations/layout_migration.py::MigrationManager._ensure_gitignore` and return `"active": False` for terminal statuses (`completed`, `rolled_back`) in `MigrationManager.status_migration`.
2. `E-02`: Stage untracked `.aw/.gitignore` in `agent_workflows/engine.py::install_into_repo`, support `extra_commit_paths` and pre-commit staging of untracked `files_to_commit` entries in `prompt_and_run_commit`, and add `agents-legacy-README.md` (for `layout == "aw"`) plus any missing historical template hashes to the retired README hash sets.
3. `E-03`: Thread migration commit paths from `agent_workflows/cli.py::_handle_legacy_migration` into `_install_one` -> `prompt_and_run_commit`, remove untracked migration-synthesized `.aw/config/config.json` once `.aw/config/project.json` is written, and run `_diagnostics_ok` before `_handle_legacy_migration` in `_run_install`.
4. `E-04`: Add behavioral tests across `tests/test_install_commit.py`, `tests/test_layout_migration.py`, and `tests/test_installer.py`.
5. `E-05`: Run `mypy`, targeted suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    A["User runs aw install --to-aw"] --> B["Run _diagnostics_ok before layout migration"]
    B --> C["Execute MigrationManager.execute_migration (stage .aw/.gitignore, close transaction status active=False)"]
    C --> D["Persist .aw/config/project.json and remove untracked migration-synthesized .aw/config/config.json"]
    D --> E["Run install_into_repo (stage untracked .aw/.gitignore, refresh retired framework READMEs including agents-legacy-README.md)"]
    E --> F{"Any untracked or extra_commit_paths in prompt_and_run_commit?"}
    F -->|Yes| G["Stage untracked target paths and merge migration commit_paths into files_to_commit"]
    F -->|No| H["Use installer files_to_commit"]
    G --> I["Run git commit --only cleanly (exit 0, clean git status)"]
    H --> I
```

## Deferred / out of scope (with reason)

- Pre-cutover terminal-plan attention rules (`executed/` missing status, YAML `Status: executed`, `- Status: implemented (...)`, and `superseded/` stale `- Status: draft`), `m0001` pending-check alignment, actionable `(Set, Order)` collision guidance, post-migration attention health gate, and the full end-to-end regression test (Acceptance Criteria 5 through 8 of backlog item `28tug-tir65`): owned by sibling child `38keg-rij36` (Set `awinstallclean`, Order 02).
  - Carrier: 38keg-rij36
- Re-implementing `.agents/docs/README.md` `regenerate` classification or `_compute_layout_stage_needed` `.agents/skills/` exclusion: already shipped on `main` in commits `c5400fb52` and `0ab6dbc3b`; this child preserves and regression-tests both behaviors.
  - Carrier-Declined: already shipped on `main` in commits `c5400fb52` and `0ab6dbc3b`; covered by regression tests in `E-04` and sibling child `38keg-rij36`.

## Scope check

- Over-scope: none. Only the layout migration manager, installer commit and README-refresh engine, CLI install wiring, and their three corresponding test suites are touched.
- Under-scope: none for Acceptance Criteria 1 through 4 of backlog item `28tug-tir65`. Acceptance Criteria 5 through 8 are assigned to dependent sibling child `38keg-rij36`.

## Required tests / validation

- `python3 -m pytest tests/test_install_commit.py tests/test_layout_migration.py tests/test_migrate_layout_cli.py tests/test_installer.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy tools/migrations/layout_migration.py agent_workflows/engine.py agent_workflows/cli.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

No specification changes are required. `aw migrate-layout status` and `aw install --to-aw` already document clean migration and commit behavior; this child restores conformance to those existing contracts.

## Open questions

None open. All design choices within Acceptance Criteria 1 through 4 are fixed by backlog item `28tug-tir65` and existing repository contracts: Acceptance Criterion 1 explicitly permits removing or tracking `.aw/config/config.json` consistently with `.aw/config/project.json`, and removing an untracked migration-synthesized `config.json` once `project.json` is written keeps standalone `aw migrate-layout` tests passing while eliminating the untracked orphan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_layout_migration.py` and `tests/test_migrate_layout_cli.py` exercising `MigrationManager._ensure_gitignore`, `status_migration`, and `rollback_migration` (`E-01`), proving `.aw/.gitignore` is staged on creation, `status_migration()` returns `active=False` with `status="completed"` and `authority="switched"`, and rollback reverses the migration cleanly.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_install_commit.py` and `tests/test_installer.py` exercising `engine.install_into_repo`, `engine.prompt_and_run_commit`, and `engine.ensure_plans_readmes` (`E-02`), proving untracked `.aw/.gitignore` is staged before `git commit --only`, `extra_commit_paths` are committed without unrelated-staged warnings, and migrated framework-shipped READMEs (including `agents-legacy-README.md`) refresh with zero `doctor.probe_installed_doc_references` warnings while user-owned READMEs stay intact.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_layout_migration.py` and `tests/test_installer.py` exercising `cli.main(["install", ..., "--to-aw", "--yes"])` (`E-03`), proving clean commit exit code 0, empty `git status --porcelain` (zero untracked `.aw/.gitignore` or `.aw/config/config.json`), no false dirty-repo preflight warning, no `.aw/records/docs/` directory, and `aw migrate --dry-run` reporting no pending layout migration under both `--leftovers remove` and `--leftovers defer`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_install_commit.py tests/test_layout_migration.py tests/test_migrate_layout_cli.py tests/test_installer.py` summary showing all new and existing tests pass with 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy tools/migrations/layout_migration.py agent_workflows/engine.py agent_workflows/cli.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 74vot-mar10` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval. Open questions: none open. Scope fence (declared in `.aw/records/meta/74vot-mar10.jsonl`): `tools/migrations/layout_migration.py`, `agent_workflows/engine.py`, `agent_workflows/cli.py`, `tests/test_layout_migration.py`, `tests/test_install_commit.py`, `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual runner and command output for every verification claimed in `V-01` through `V-05`; never claim tests or checks passed without running them. Commit only this plan's changed files path-scoped via `aw commit 74vot-mar10 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human authorization. On completion, finalize through `aw ipd finalize 74vot-mar10 --actor <agent/model> --message <summary> --apply` (never move the plan to `executed/` with raw `git mv`).

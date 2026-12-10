---
subject: 74vot-mar10
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/74vot-mar10.jsonl; use `aw show 74vot-mar10`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 74vot-mar10

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (L12) | Single 74-word run-on sentence without expanding IPD | Split into three direct sentences and expanded Implementation Plan Document (IPD) | Technical writing standard requirements 1 and 2 (`PR-007`) |
| `E-01` items 1-4 (L20-L26) | Implied `rollback_migration` already unstages `.aw/.gitignore` and described `commit_paths()` as checking "modified/untracked" | Made unstaging via `git rm --cached --ignore-unmatch` an explicit edit in `rollback_migration`, required `commit_paths()` to check non-empty `git status --porcelain -- .aw/.gitignore`, and used full `path::Symbol` citations | `rollback_migration` currently only unlinks `.aw/.gitignore`; staged pre-existing files appear as `A ` (`PR-004`, `PR-007`) |
| `E-02` items 1-4 (L31-L37) | Allowed mutating `RETIRED_RECORDS_ROOT_README_HASHES`, omitted rename-source preservation in porcelain filter, and used raw `git add --` for untracked paths | Required retaining both rename endpoints (`old` and `new`) in `prompt_and_run_commit`, staging untracked paths via `git_add_optional` (dropping gitignored ones), and keeping `RETIRED_RECORDS_ROOT_README_HASHES` untouched with a separate `aw`-layout-only constant | Prevents `git commit --only` / `unrelated_staged` failure on `git mv`, prevents `git add` crash on ignored paths, and preserves closed-census unit test (`PR-001`, `PR-002`, `PR-006`) |
| `E-03` items 1-4 (L42-L48) | Left helper contract and `dry_run` handling unspecified and passed `extra_commit_paths` unconditionally to `_install_one` | Specified companion helper `_handle_legacy_migration_result` with `dry_run=True` / refusal guards and passing `extra_commit_paths` in `_install_all`/`_run_setup` only when non-empty | Preserves existing 4-arg `_install_one` monkeypatches and avoids stale `commit_paths()` on dry-run (`PR-003`) |
| `E-04`, `## Required tests / validation`, `V-01`..`V-04` | Omitted rename-endpoint, rollback-index, gitignored-untracked, legacy-layout README, and `test_cli.py`/`test_install_more.py` checks | Added all five verification assertions and included `tests/test_cli.py` and `tests/test_install_more.py` in targeted validation | Keeps verification aligned with `E-01`..`E-03` revisions (`PR-001`..`PR-006`) |
| `## Project conventions discovered`, `## Findings`, `## Proposed changes`, Mermaid diagram | Listed four active defects and "Two related fixes" above three commits; shorthand citations | Updated to five defects, "Three related fixes", full `path::Symbol` citations, and synchronized Mermaid node `G` | Internal consistency and spec Section 11.1 citation rules (`PR-007`) |
| `## Approval and execution gate` (L169) | Unconditionally instructed executor to run `aw ipd finalize 74vot-mar10 ... --apply` | Specified conditional managed-runner vs. standalone executor ownership for `aw ipd finalize` | Execution-contract compliance (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Does the plan change a spec, a public interface (CLI option, output format, file format, configuration key), or another contract that other code or other plans rely on? **Yes** - changes `tools/migrations/layout_migration.py::MigrationManager.status_migration` (`"active": False` for `completed` and `rolled_back`), extends `agent_workflows/engine.py::prompt_and_run_commit` with optional `extra_commit_paths`, reconciles `.aw/config/config.json` with `.aw/config/project.json` during `aw install --to-aw`, and is the prerequisite for sibling child `38keg-rij36` in Set `awinstallclean`.
2. Does the plan touch code that guards private data, commits, worktree isolation, merges to main, or the sandbox? **Yes** - modifies git staging and `git commit --only` in `agent_workflows/engine.py::prompt_and_run_commit`, `.aw/.gitignore` staging and rollback unstaging in `tools/migrations/layout_migration.py`, and install-commit wiring in `agent_workflows/cli.py`.
3. Is the plan large or cross-cutting? **No** - focused 5-item plan across 6 `scope_paths` (3 implementation modules and 3 test files) within one cohesive Set (`awinstallclean`).
4. Does the plan list the files it changes (`scope_paths`, inspected with `aw show 74vot-mar10`)? **Yes** - `.aw/records/meta/74vot-mar10.jsonl` lists all 6 files (`tools/migrations/layout_migration.py`, `agent_workflows/engine.py`, `agent_workflows/cli.py`, `tests/test_layout_migration.py`, `tests/test_install_commit.py`, `tests/test_installer.py`).
5. Could a mistake in this change lose data, break existing behavior that other code depends on, or be hard to undo? **Yes** - defects in `git commit --only` rename filtering, untracked staging, `.aw/config/config.json` removal, rollback unstaging, or retired README hash matching could leave commits incomplete, delete user files, or break existing installer and migration tests.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-awinstallclean-01-74vot-mar10-fix-aw-install-to-aw-commit-staging-config-reconciliation-tr.ipd.md`, `.aw/records/meta/74vot-mar10.jsonl`, `.aw/records/backlog/graduated/20261124-awinstallclean-01-28tug-tir65-aw-install-to-aw-clean-valid-2-0-0-repo.backlog.md`, `.aw/records/plans/pending/20261210-awinstallclean-00-12sej-qek92-coordinate-clean-2-0-0-aw-install-to-aw-migration.ipd.md`, `.aw/records/plans/pending/20261210-awinstallclean-02-38keg-rij36-add-pre-cutover-terminal-plan-attention-rules-actionable-m00.ipd.md`, `tools/migrations/layout_migration.py`, `tools/migrations/compat_migration.py`, `agent_workflows/engine.py`, `agent_workflows/install_commit.py`, `agent_workflows/cli.py`, `agent_workflows/doctor.py`, `agent_workflows/layout_inventory.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/install_wizard.py`, `agent_workflows/lifecycle_fixtures.py`, `.aw/system/workflows/templates/agents-legacy-README.md` (plus git history of all record-tree templates), `tests/test_layout_migration.py`, `tests/test_migrate_layout_cli.py`, `tests/test_install_commit.py`, `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_install_more.py`, `tests/test_awphysical_tools.py`, and `tests/test_compat_migration_rollback.py`.
- Verified all three cited commits on `main`: `c5400fb52` (`agent_workflows/layout_inventory.py::classify_item`), `0ab6dbc3b` (`agent_workflows/cli.py::_run_migrate_bare` and `tools/migrations/m0001_discover.py::_compute_layout_stage_needed`), and `817057d4c` (`agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`).
- Verified all code symbols and line locations; computed the normalized hash of `.aw/system/workflows/templates/agents-legacy-README.md` (`cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047`, sole historical version from commit `8c73db5dc`).
- Found `PR-007` (shorthand symbol citations and "Two related fixes" count mismatch for three sub-bullets); fixed in place.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths` (6 files), `item_dependencies: none`, `## Required tests / validation`, `## Deferred / out of scope` (both items carry valid `Carrier` / `Carrier-Declined`), and `## Approval and execution gate`.
- Verified 1:1 `E-*`/`V-*` bijection (`5/5`), concrete non-tautological pasted evidence in every `V-*`, no hardcoded live-artifact counts, and runtime reachability for every `V-*` item.
- Found `PR-005`: `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 74vot-mar10 ... --apply` instead of specifying conditional managed-runner vs. standalone executor ownership. Fixed in place.

### Step R3

- Checked (full form, `complex` tier):
  - Commit and staging safety: `prompt_and_run_commit` stages only paths already in `files_to_commit` (never unrelated untracked user files) and preserves `git commit --only` isolation so unrelated staged user work stays untouched.
  - Found `PR-006`: `E-02` item 3 proposed raw `git add -- <untracked_paths>`, which would abort or leave an unstageable path in `paths_list` if any path is gitignored. Fixed in place to use `git_add_optional` per untracked path and drop gitignored paths from `files_to_commit`.
  - User-data protection: `.aw/config/config.json` is removed only when freshly synthesized (absent and untracked before migration) and `.aw/config/project.json` exists on disk; tracked or pre-existing `config.json` and standalone `aw migrate-layout` are preserved. User-owned READMEs remain classified as `user-owned` and preserved verbatim; retired README repair stays bounded to known framework-shipped hashes and takes backups unless `--no-backup`.
  - Leak hygiene: `.aw/.gitignore` staging protects `/state/`, `/config/local.json`, `/workflow-artifacts/`, `/worktrees/`, and `records/*/untracked/`; `E-05`/`V-05` runs `aw sanitize --agent`.

### Step R4

- Checked: correctness and data integrity, rollback safety, anti-regression against existing test suites, `GUIDING_PRINCIPLES.md` P16 behavioral testing (no `inspect`/`ast`/regex tests), right-sizing (`5` E-items, `6` `scope_paths`, 1 module per implementation E-item), and `## Spec / documentation sync`.
- Found `PR-001` (BLOCKER): `agent_workflows/engine.py::prompt_and_run_commit` (L5466-L5476) discards the old path on `old -> new` rename lines during its `git status --porcelain` filter, which drops every `git mv` source path from `files_to_commit`, causes `install_commit.py::check_commit_preflight` to flag every migrated source path as `unrelated_staged`, and leaves staged deletions uncommitted under `git commit --only`. Fixed in place (`D-1`).
- Found `PR-002` (HIGH): `tests/test_installer.py:5809-5817` pins `RETIRED_RECORDS_ROOT_README_HASHES` to exact equality with the closed v1/v2 census, so `E-02` item 4's allowance to add `agents-legacy-README.md` directly into `RETIRED_RECORDS_ROOT_README_HASHES` would break that test. Fixed in place to keep `RETIRED_RECORDS_ROOT_README_HASHES` unchanged and add a separate `aw`-layout-only constant unioned in `ensure_plans_readmes` (`D-2`).
- Found `PR-003` (HIGH): `tests/test_install_more.py:613-614` and `tests/test_cli.py:1327` patch `cli._install_one` with 4-positional-argument callables, so unconditionally passing `extra_commit_paths` in `_install_all`/`_run_setup` would fail with `TypeError`; `E-03` item 1 also lacked explicit `dry_run=True` / refusal guards preventing stale `mgr.commit_paths()` reads. Fixed in place (`D-3`).
- Found `PR-004` (HIGH): `tools/migrations/layout_migration.py::MigrationManager.rollback_migration` (L1868-L1873) only unlinks `.aw/.gitignore` without unstaging it, so staging `.aw/.gitignore` in `_ensure_gitignore` would leave `AD .aw/.gitignore` in the git index after rollback; also `commit_paths()` needed to check non-empty `git status --porcelain -- .aw/.gitignore` (covering staged additions, not just modified/untracked). Fixed in place (`D-4`).
- Verified `tools/migrations/compat_migration.py::CompatRollback.recover_interrupted` (L968-L974) remains compatible with `status_migration()["active"] == False` on `completed`: all callers invoke `recover_interrupted` only on interrupted (`status != "completed"`, `active=True`) or absent transactions, and returning `"none"` on an already-completed transaction is semantically accurate.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing and regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC & Power user: verified non-git repo handling, `--dry-run` no-op behavior, fail-soft `PreflightGateError`/`StaleInputError` fallback, pre-existing tracked `.aw/config/config.json` preservation, standalone `aw migrate-layout`, both `--leftovers remove` and `--leftovers defer`, and rollback index cleanliness (`PR-004`).
- Testing & regression: caught and fixed regressions against `tests/test_installer.py:5809-5817` (`PR-002`), `tests/test_install_more.py:614` and `tests/test_cli.py:1327` (`PR-003`), and added both test files to targeted validation.
- UI/UX & Novice: moving `_diagnostics_ok` before legacy migration eliminates the false dirty-repo warning; preserving both rename endpoints removes the false `unrelated_staged` warning; closing completed transactions makes `aw migrate-layout status` unambiguous.
- Architect & Software engineer: clean module boundaries across `layout_migration.py`, `engine.py`, and `cli.py`; zero duplicated mechanisms; clear, directly executable steps.
- Stakeholder: delivers Acceptance Criteria 1 through 4 of backlog `28tug-tir65` with zero over-scope.

### Step R6

- Checked: item count (`5` E-items), scope size (`6` `scope_paths`: 3 production modules + 3 test files), conceptual density per E-item (each implementation E-item owns 1 cohesive module), and existing Set structure (`awinstallclean` already splits `28tug-tir65` into Order 01 `74vot-mar10` for AC 1-4 and Order 02 `38keg-rij36` for AC 5-8).
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `awinstallclean` (`12sej-qek92` Order 00 orchestrator, `74vot-mar10` Order 01, `38keg-rij36` Order 02).
- Verified dependency ordering (`74vot-mar10` has `item_dependencies: none`; `38keg-rij36` depends on `74vot-mar10`), clean serialization on shared file `agent_workflows/cli.py`, and complete AC 1-4 vs. AC 5-8 partition with zero overlap or gap.
- Aligned `74vot-mar10` `E-03` item 1's companion helper dataclass field name (`migrated_to_aw: bool`) with `38keg-rij36` `E-03` item 1 so Order 02 can thread `migrated_to_aw` into `_install_one` / `_install_one_impl` directly without refactoring Order 01's helper.
- Verified `12sej-qek92`'s child table, `E-01`, `## Completion criteria`, and `## Cross-IPD validation` remain fully consistent with `74vot-mar10` after revisions.

### Step S5

- Checked: `## Open questions` (`None open.`), `## Deferred / out of scope` (valid `Carrier: 38keg-rij36` and `Carrier-Declined`), disguised prose preconditions (`IPD-Q502`, none found), and all seven findings (`PR-001`..`PR-007`).
- Every finding had `Overall:Low` remediation risk and was fixed in place. All four reviewer decisions (`D-1`..`D-4`) are `Reversible: yes` and backed by verified repository evidence. No blocking or open human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T212413Z-64832/02-74vot-mar10/attempt-1/outcomes/02-74vot-mar10.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-awinstallclean-01-74vot-mar10-fix-aw-install-to-aw-commit-staging-config-reconciliation-tr.ipd.md` in full after all edits.
- Verified `PR-001`..`PR-007` are applied consistently across `## Goal`, `E-01`..`E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Required tests / validation`, `V-01`..`V-04`, and `## Approval and execution gate`; fixed one residual prose count mismatch ("Two related fixes" -> "Three related fixes" on L76); verified no structural metadata, H2 order, or `E-*`/`V-*` IDs changed; and verified `aw ipd lint --phase review-finalize --agent` passes clean (`exit: 0`, `findings: 0`).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R4 / Correctness (`prompt_and_run_commit` rename-source filtering) | `agent_workflows/engine.py:5466-5476` (`prompt_and_run_commit`); `agent_workflows/install_commit.py:179-186` (`_read_staged_paths`); `tools/migrations/layout_migration.py:958-963` (`MigrationManager.commit_paths`); `74vot-mar10` `E-02` item 2 | `prompt_and_run_commit`'s `git status --porcelain` filter discards the source path on `old -> new` rename lines, which drops every `git mv` `.agents/...` source path from `files_to_commit`, causes `check_commit_preflight` to report them as `unrelated_staged`, and leaves staged deletions uncommitted under `git commit --only`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 2, `F-02`, `## Proposed changes`, Mermaid node `G`, `E-04` item 1, and `V-02` to preserve both rename endpoints (`old` and `new`, handling quoted paths cleanly) in `_changed` and avoid overwriting existing `files_to_commit` labels (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 / Anti-regression (`RETIRED_RECORDS_ROOT_README_HASHES` closed census test) | `tests/test_installer.py:5809-5817` (`test_retired_hash_literals_match_historical_texts`); `agent_workflows/engine.py:4677-4684,8361-8362`; `.aw/system/workflows/templates/agents-legacy-README.md`; `74vot-mar10` `E-02` item 4 | `E-02` item 4 allowed adding `agents-legacy-README.md` directly to `RETIRED_RECORDS_ROOT_README_HASHES`, which would break `test_retired_hash_literals_match_historical_texts` (exact v1/v2 set equality) and risk treating `agents-legacy-README.md` as retired outside `aw` layout. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02` item 4, `F-04`, `## Proposed changes`, `E-04` item 3, and `V-02` to leave `RETIRED_RECORDS_ROOT_README_HASHES` unchanged and union a separate `aw`-layout-only constant containing `agents-legacy-README.md`'s normalized hash (`cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047`) in `ensure_plans_readmes` only when `layout == "aw"` (`D-2`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4 / Anti-regression (`_install_one` monkeypatches and `dry_run` safety) | `tests/test_install_more.py:613-614` (`test_install_more_tip_once_for_install_all`); `tests/test_cli.py:1327-1343` (`SetupRunnerProfileIntegrationTests`); `agent_workflows/cli.py:13594,15765`; `74vot-mar10` `E-03` items 1 and 3 | Existing tests monkeypatch `cli._install_one` with 4-positional-argument callables that reject keyword arguments, so unconditionally passing `extra_commit_paths` in `_install_all`/`_run_setup` would raise `TypeError`; `E-03` item 1 also omitted `dry_run=True`/refusal guards against reading stale `mgr.commit_paths()`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` items 1 and 3, `## Project conventions discovered`, `## Required tests / validation`, `E-04`, and `V-03`/`V-04` to specify `_handle_legacy_migration_result` (with `migrated_to_aw`, `dry_run=True`/refusal guards, and `git_is_tracked` check), pass `extra_commit_paths` in `_install_all`/`_run_setup` only when non-empty, and run `tests/test_cli.py` and `tests/test_install_more.py` (`D-3`). Recommendation strength: very strong. |
| PR-004 | HIGH | IN-SCOPE | R4 / Rollback & `commit_paths` accuracy (`.aw/.gitignore` index cleanup) | `tools/migrations/layout_migration.py:968-970,1868-1873` (`MigrationManager.commit_paths`, `rollback_migration`); `74vot-mar10` `E-01` items 1 and 3 | `rollback_migration` currently unlinks `.aw/.gitignore` without unstaging it from the git index, so staging it in `_ensure_gitignore` would leave `AD .aw/.gitignore` after rollback; `commit_paths()` also needs to detect staged (`A `) `.aw/.gitignore`, not only modified/untracked states. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `rollback_migration` unstaging (`git rm --cached --ignore-unmatch -- <gi>`, safe on born and unborn `HEAD`) in `E-01` item 2, updated `commit_paths()` check in `E-01` item 4 to non-empty `git status --porcelain -- .aw/.gitignore`, and added rollback index assertions in `E-04` item 2 / `V-01` (`D-4`). Recommendation strength: very strong. |
| PR-005 | MEDIUM | IN-SCOPE | R2 / Execution contract (conditional `aw ipd finalize` ownership) | `74vot-mar10` `## Approval and execution gate` (L166 original); `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-35`; `.aw/system/workflows/plan-review/steps/r2-executability.md:61-62` | The gate unconditionally instructed the executor to run `aw ipd finalize 74vot-mar10 ... --apply` rather than stating conditional managed-runner vs. standalone executor ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote the lifecycle-transition sentence in `## Approval and execution gate` to state that a managed runner lane owns `aw ipd finalize` after integration while standalone execution finalizes via `aw ipd finalize 74vot-mar10 ... --apply` (never raw `git mv`). Recommendation strength: very strong. |
| PR-006 | MEDIUM | IN-SCOPE | R3 / Safe untracked staging in `prompt_and_run_commit` | `agent_workflows/engine.py:2503-2524` (`git_add_optional`), `5457-5492` (`prompt_and_run_commit`); `74vot-mar10` `E-02` item 3 | Raw `git add -- <untracked_paths>` fails if any untracked path in `files_to_commit` is gitignored by the target repo's `.gitignore`, causing install/commit failure. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 3, `E-04` item 1, and `V-02` to stage untracked paths from `files_to_commit` via `git_add_optional` and drop any path skipped as gitignored before building `paths_list`. Recommendation strength: strong. |
| PR-007 | LOW | IN-SCOPE | Check P / R1 / Technical writing and citation conventions | `74vot-mar10` `## Goal`, `E-01`..`E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, Mermaid diagram | `## Goal` was a 74-word single sentence without expanding IPD; multiple shorthand citations lacked full `path::Symbol` anchors; "Two related fixes" preceded three commit bullets; and diagram/prose needed synchronization with `PR-001`..`PR-006`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into three direct sentences, expanded full `path::Symbol` anchors, corrected the count to "Three related fixes", and synchronized prose and Mermaid diagram with all technical revisions. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `agent_workflows/engine.py::prompt_and_run_commit` filter renamed paths (`old -> new`) in `files_to_commit`? | Add both rename endpoints (`old` and `new`, unquoted or parsed via `git status --porcelain -z`) to `_changed` so `git mv` source paths stay in `files_to_commit` and `paths_list`. | Keep only `new` in `_changed` (rejected: `install_commit.py::_read_staged_paths` collects both sides of `R`/`C` entries, so dropping `old` triggers false `unrelated_staged` warnings and leaves `D <old>` uncommitted under `git commit --only`). | `agent_workflows/engine.py:5466-5476`; `agent_workflows/install_commit.py:179-186`; `tools/migrations/layout_migration.py:958-963`. | yes |
| D-2 | Should `agents-legacy-README.md`'s normalized hash be added to `RETIRED_RECORDS_ROOT_README_HASHES` or to a separate `aw`-layout-only constant? | Keep `RETIRED_RECORDS_ROOT_README_HASHES` unchanged and union a separate `aw`-layout-only constant (`RETIRED_AW_RECORDS_ROOT_README_HASHES`) in `ensure_plans_readmes` only when `layout == "aw"`. | Mutate `RETIRED_RECORDS_ROOT_README_HASHES` directly (rejected: breaks `tests/test_installer.py:5809-5817` exact-set assertion and risks treating `agents-legacy-README.md` as retired in `legacy` layout). | `tests/test_installer.py:5809-5817`; `agent_workflows/engine.py:4677-4684,8361-8362`; `.aw/system/workflows/templates/agents-legacy-README.md`. | yes |
| D-3 | How should `agent_workflows/cli.py` thread migration commit paths without breaking existing `_handle_legacy_migration` and `_install_one` tests? | Add `_handle_legacy_migration_result` returning a dataclass (including `migrated_to_aw` for sibling `38keg-rij36`), keep `_handle_legacy_migration` as a boolean wrapper, guard `dry_run`/refusals, and pass `extra_commit_paths` to `_install_one` in `_install_all`/`_run_setup` only when non-empty. | Change `_handle_legacy_migration`'s return type or pass `extra_commit_paths` unconditionally (rejected: breaks `tests/test_installer.py:4643-4768`, `tests/test_install_more.py:613-614`, and `tests/test_cli.py:1327`). | `tests/test_installer.py:4643-4768`; `tests/test_install_more.py:613-614`; `tests/test_cli.py:1327-1343`; sibling plan `38keg-rij36` `E-03`. | yes |
| D-4 | How should `MigrationManager.rollback_migration` unstage a created `.aw/.gitignore`? | Run `_run_git(target_top, ["rm", "--cached", "--ignore-unmatch", "--", str(gi["path"])])` alongside unlinking `Path(gi["path"])` when `gi.get("created")` is true. | Leave `rollback_migration` with `unlink()` only (rejected: leaves `AD .aw/.gitignore` staged in the index) or use `git reset HEAD` (rejected: fails on unborn `HEAD`). | `tools/migrations/layout_migration.py:1868-1873`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`

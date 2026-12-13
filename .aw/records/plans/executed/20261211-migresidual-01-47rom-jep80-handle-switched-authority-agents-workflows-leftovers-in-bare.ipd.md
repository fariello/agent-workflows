---
id: 47rom-jep80
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/47rom-jep80.jsonl; use `aw show 47rom-jep80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Handle switched-authority .agents/workflows leftovers in bare aw migrate and reconcile m0001 dry-run journal persistence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement this Implementation Plan Document (IPD) for graduated backlog item `23qut-kox42` (`.aw/records/backlog/graduated/20261210-migresidual-01-23qut-kox42-bare-migrate-split-brain-and-dry-run-journal.backlog.md`) to close the two migration residuals left after executed plans `57bad-cow21` and `74vot-mar10` and completed backlog item `m4apfh` (commit `1f7716141`):

1. Teach bare `aw migrate` (`agent_workflows/cli.py::_run_migrate_bare`) to agree with `tools/migrations/m0001_discover.py::_compute_layout_stage_needed` after layout authority has switched (`Authority: switched`). When zero legacy record trees remain under `.agents/` and non-empty leftover files remain under `.agents/workflows/`, bare `aw migrate` must skip `Step 1: layout`, emit an explicit warning pointing to `aw migrate layout cleanup`, and proceed to pending metadata migrations (or `nothing to migrate`). `agent_workflows/engine.py::detect_split_brain_layout` must remain unchanged for genuine pre-switch split-brain detection.
2. Reconcile the `m0001` metadata-v2 dry-run notices in `agent_workflows/cli.py` and the documentation in `docs/migrate.md` with implemented specification `45xew-rij49` (Section 5.2 steps 0 and 3). Both the command-line interface (CLI) notices and `docs/migrate.md` must state that `m0001` dry runs modify zero tracked repository files, delete temporary `scratch/` on exit, and intentionally retain the gitignored migration journal `<state_durable>/migrations/m0001/journal.json` alongside `descriptions.jsonl` for identifier and description reuse.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work `scope_paths`, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bare `aw migrate` switched-authority leftover handling

- [x] E-01 Update `agent_workflows/cli.py::_run_migrate_bare` so repositories with switched layout authority, zero remaining legacy record trees in `.agents/`, and non-empty leftover files in `.agents/workflows/` skip `Step 1: layout`, emit an explicit cleanup warning pointing to `aw migrate layout cleanup`, and continue to pending metadata migrations (or `nothing to migrate`), while genuine pre-switch split-brain repositories and switched repositories with remaining legacy record trees still trigger `Step 1: layout`.
  - Depends on: none
  - Expected outcome: In `agent_workflows/cli.py::_run_migrate_bare`, compute `split_brain = engine.detect_split_brain_layout(repo_path)` and `authority_switched = _m0001_discover._layout_authority_switched(repo_path)`, set `switched_workflow_leftovers = (not has_legacy_agents) and split_brain and authority_switched`, and set `layout_pending = has_legacy_agents or (split_brain and not authority_switched)`. Do not modify `agent_workflows/engine.py::detect_split_brain_layout`. When `switched_workflow_leftovers` is `True`, define one concise warning string (free of em or en dashes and without the text `Step 1: layout (pending)`) stating that layout authority has switched to `.aw/`, no legacy record trees remain, `Step 1: layout` is skipped, non-empty leftover files remain under `.agents/workflows/`, and the operator should run `aw migrate layout cleanup` (or remove stale files under `.agents/workflows/` manually once no longer needed). Build the reusable agent diagnostic `Diagnostic(location=".agents/workflows", rule="migrate.layout-leftovers", detail=warning_msg, severity="warning", fix="aw migrate layout cleanup")`. Surface that warning across all three output modes, accounting for `CommandResult.to_agent_record` emitting only `next_actions[0].command` in compact `"next"` and stripping diagnostic `detail`/`fix` unless `--verbose` is set:
    1. When `not layout_pending and not pending_meta`: human mode prints `term.status("warn", warning_msg)` before `term.status("ok", "nothing to migrate")` and exits `0`; JavaScript Object Notation (`--json`) mode includes `"warnings": [warning_msg]` and `"next": ["aw migrate layout cleanup"]` on the `nothing_to_migrate` object and exits `0`; `--agent` JSON Lines (JSONL) mode attaches the warning `Diagnostic` and `next_actions=[NextAction(command="aw migrate layout cleanup")]` on the `CommandResult` (so compact `"next"` is `"aw migrate layout cleanup"` and `findings_by_severity["warning"] == 1`) and exits `0`.
    2. When `not layout_pending` and `pending_meta` is non-empty: human mode prints `term.status("warn", warning_msg)` after the `DRY RUN` banner (when `human_dry_run` is `True`) and before the metadata step; `--json` mode omits any `"step": "layout"` record and attaches `"warnings": [warning_msg]` and `"next": ["aw migrate layout cleanup"]` on emitted metadata step JSON records (both on success and on metadata refusal); `--agent` mode omits any `"step": "layout"` item, attaches the warning `Diagnostic` on the final `CommandResult` (both on success and on metadata refusal), and orders `next_actions` as `[NextAction(command="aw migrate layout cleanup"), NextAction(command="aw status")]` on `--apply` success (so compact `"next"` is `"aw migrate layout cleanup"`) and `[NextAction(command="aw migrate"), NextAction(command="aw migrate layout cleanup")]` on `--dry-run` and metadata refusal (preserving `"aw migrate"` as primary compact `"next"` while surfacing `rule="migrate.layout-leftovers"` and `findings_by_severity["warning"] == 1` in compact mode and full `detail`/`fix` under `--verbose`).
    3. When `authority_switched` is `False` (including corrupt, non-dict, or `authority: "legacy"` switch receipts, because `_layout_authority_switched` fails closed to `False`) and `split_brain` is `True`, or when `has_legacy_agents` is `True`, `layout_pending` remains `True` and `Step 1: layout` executes as before.
  - Execution state: performed

### Task group 2: `m0001` dry-run journal persistence notices

- [x] E-02 Update the human dry-run notices in `agent_workflows/cli.py::_print_metadata_migration_report` and `agent_workflows/cli.py::_run_migrate_bare` (and pass `repo_path=repo_path` from `_run_migrate_metadata` and `_run_migrate_bare`) so CLI output accurately distinguishes zero modified tracked files from the intentionally persisted gitignored `m0001` dry-run journal and removed temporary `scratch/` directory.
  - Depends on: E-01
  - Expected outcome: Keep `tools/migrations/m0001_metadata_v2.py::run` retaining `<state_durable>/migrations/m0001/journal.json` and deleting `scratch/` on dry run (per implemented specification `45xew-rij49` Section 5.2 steps 0 and 3). Apply three focused changes in `agent_workflows/cli.py`:
    1. Update `_print_metadata_migration_report` to accept an optional keyword argument `repo_path: Optional[Path] = None` (defaulting to `None` for caller compatibility). Compute `journal_display` by resolving both `Path(raw_journal).resolve()` and `repo_path.resolve()` when both are present and taking `.relative_to(...).as_posix()` (typically `.aw/state/durable/migrations/m0001/journal.json`); on `OSError`, `ValueError`, missing `journal_path`, or `repo_path is None`, fall back to the literal `"<state_durable>/migrations/m0001/journal.json"` so an absolute user home path is never emitted.
    2. When `apply_mode` is `False` in `_print_metadata_migration_report`, emit `"Dry run only; zero tracked files were modified (gitignored dry-run journal persisted at <journal_display> for ID and description reuse; temporary scratch/ removed). Re-run without --dry-run to execute."` (preserving the `"Dry run only"` prefix required by existing tests). Pass `repo_path=repo_path` at both `_print_metadata_migration_report` call sites (`_run_migrate_metadata` and `_run_migrate_bare`).
    3. In `_run_migrate_bare`, update the opening human dry-run banner to `"DRY RUN: previewing pending migration steps; zero tracked files will be modified."` (keeping `"DRY RUN"` and omitting the word `"metadata"` so step-ordering assertions hold). Update the closing human dry-run notice to `"DRY RUN complete: zero tracked files were modified (gitignored m0001 dry-run journal persisted for ID and description reuse; temporary scratch/ removed). Re-run without --dry-run to apply."` when `any(m.number == 1 for m in pending_meta)`, or `"DRY RUN complete: zero tracked files were modified. Re-run without --dry-run to apply."` otherwise.
  - Execution state: performed

### Task group 3: Migration reference documentation sync

- [x] E-03 Update `docs/migrate.md` (following `.aw/system/workflows/technical-writing/technical-writing.md` with no em or en dashes) to document bare `aw migrate` handling of switched-authority `.agents/workflows/` leftovers and `m0001` dry-run `journal.json` persistence and `scratch/` cleanup.
  - Depends on: E-01, E-02
  - Expected outcome: In `docs/migrate.md`:
    1. Under `` ## Bare `aw migrate` ``: clarify that `--dry-run` modifies zero tracked repository files (while a pending `m0001` metadata step persists its gitignored journal under `<state_durable>/migrations/m0001/` and deletes temporary `scratch/` on exit); under Execution order and stopping rules step 1, state that genuine pre-switch split-brain layouts or remaining legacy `.agents/` record trees run `Step 1: layout`, whereas a switched-authority repository with zero remaining legacy record trees and leftover `.agents/workflows/` files skips `Step 1: layout`, emits a warning pointing to `aw migrate layout cleanup`, and proceeds to pending metadata migrations.
    2. Under `` ## Metadata migration (`aw migrate metadata`) ``: add a clear subsection or paragraph under `### Default execution mode and integrated layout stage` documenting that `--dry-run` modifies zero tracked files (ensuring `.aw/state/` is ignored through `.aw/.gitignore` or `.git/info/exclude`), deletes the temporary `<state_durable>/migrations/m0001/scratch/` directory on exit, and intentionally retains the gitignored `<state_durable>/migrations/m0001/journal.json` alongside `descriptions.jsonl` so minted artifact identifiers and cached descriptions stay stable across repeated dry runs and the subsequent apply run.
    3. Proofread the edited sections against `.aw/system/workflows/technical-writing/technical-writing.md` and confirm zero em dashes or en dashes appear in the updated prose.
  - Execution state: performed

### Task group 4: Behavioral regression tests

- [x] E-04 Add and update behavioral regression tests in `tests/test_migrate_cli.py` and `tests/test_m0001_layout_stage.py` using real temporary Git repositories (no source-code inspection or code-pinning) covering switched-authority `.agents/workflows/` leftovers, genuine pre-switch split-brain preservation, and the `m0001` dry-run `journal.json` persistence and notice contract.
  - Depends on: E-01, E-02
  - Expected outcome:
    1. In `tests/test_migrate_cli.py`, add behavioral tests covering:
       - Switched-authority repository (`switch_receipt.json` with `authority: "switched"`, `.aw/system/`, zero legacy record trees in `.agents/`, and non-empty `.agents/workflows/index.md`) with pending `m0001` metadata migration under `aw migrate --dry-run` (human, `--json`, `--agent`, and `--agent --verbose`) and `aw migrate` (apply, including `--agent`): `Step 1: layout` is skipped, no `"step": "layout"` JSON record or agent item is emitted, human and `--json` output carry the `aw migrate layout cleanup` warning, compact `--agent` emits `Diagnostic` rule `migrate.layout-leftovers` with `findings_by_severity["warning"] == 1` (`next == "aw migrate"` on dry-run and `next == "aw migrate layout cleanup"` on apply), `--agent --verbose` includes `detail` and `fix == "aw migrate layout cleanup"`, `engine.detect_split_brain_layout(repo)` remains `True`, and the metadata step runs cleanly.
       - Same switched-authority leftover repository when already at `metadata_schema: 2` (no pending metadata migrations): `aw migrate --dry-run` and `aw migrate` exit `0`, report `nothing to migrate`, emit the `aw migrate layout cleanup` warning in human, `--json` (`warnings` and `next`), and `--agent` (`rule == "migrate.layout-leftovers"`, `next == "aw migrate layout cleanup"`, plus `detail`/`fix` under `--verbose`), and plan no layout migration.
       - Genuine pre-switch split-brain repository (`.aw/system/` and non-empty `.agents/workflows/index.md` without a valid switched receipt or completed transaction) and switched-authority repository with a remaining legacy record under `.agents/plans/pending/`: both still trigger `Step 1: layout` under `aw migrate --dry-run` (human and `--json`) and `engine.detect_split_brain_layout(repo)` remains `True`.
       - Dry-run `journal.json` contract under `aw migrate metadata --dry-run` and `aw migrate --dry-run`: zero tracked files change (`git status --porcelain == ""` and `_tree_sha256` unchanged; note `_tree_sha256` ignores `.aw/state/`, so assert directly on disk that `scratch/` is absent and gitignored `.aw/state/durable/migrations/m0001/journal.json` exists with `status == "dry_run"`), and human CLI output reports `"zero tracked files were modified"` and notes the persisted gitignored dry-run journal (with no absolute home path) and removed `scratch/` (updating the two `57bad-cow21` assertions currently in `test_bare_migrate_dry_run_interactive_never_prompts_and_prints_notices` and `test_bare_migrate_dry_run_aw_only_human_mode_prints_banner_and_notice` from `"zero files were modified"` to `"zero tracked files were modified"` plus the journal notice check).
    2. In `tests/test_m0001_layout_stage.py`, extend or add a behavioral test confirming that `aw migrate metadata --dry-run` deletes `scratch/` on exit while persisting gitignored `journal.json` so a subsequent `m0001_metadata_v2.run(..., apply=True)` reuses identical `minted_ids` and leaves zero untracked files in `git status --porcelain`.
  - Execution state: performed

### Task group 5: Full validation and path-scoped commit

- [x] E-05 Run targeted migration and split-brain tests, the full repository test suite, repository conformance checks (`aw check`, `aw check meta`, `aw attention --check`), and leak check (`aw sanitize --agent`), verify `git diff --stat` against declared `scope_paths`, and commit path-scoped via `aw commit 47rom-jep80`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Targeted migration suites (`tests/test_migrate_cli.py`, `tests/test_m0001_layout_stage.py`, `tests/test_layout_migration.py`, `tests/test_m0001_any_repo.py`, `tests/test_m0001_review_conversion.py`, `tests/test_doctor.py`, `tests/test_installer.py`), bare `python3 -m pytest`, `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent` all exit `0` with zero failures or findings. `git diff --stat` matches the four declared `scope_paths`, and all changes are committed via `aw commit 47rom-jep80 -- <paths>`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Design choice 1 settled from repository evidence (Option A: skip `Step 1: layout` with warning and proceed):**
  - `tools/migrations/m0001_discover.py::_compute_layout_stage_needed` (implemented in executed plan `57bad-cow21`) already checks `_layout_authority_switched(repo_path)` and `_legacy_record_trees_remaining(agents_dir)` and returns `(False, "layout authority switched and no legacy record trees remain in .agents/")` even when `.agents/workflows/index.md` is non-empty (verified in `tests/test_m0001_layout_stage.py::test_discover_switched_authority_non_record_agents_assets_vs_remaining_records`).
  - `tests/test_layout_migration.py::test_install_to_aw_clean_commit_closed_status_and_idempotent_migrate_dry_run` (executed plan `74vot-mar10`) confirms that after `aw install --to-aw --leftovers defer --yes`, bare `aw migrate --dry-run --json` must exit `0` and emit no `"step": "layout"` record.
  - `tools/migrations/layout_migration.py::MigrationManager.cleanup_migration` only deletes paths listed in `retention_manifest.json['mappings']` with unchanged hashes, preserving post-migration or custom files (`refused_paths`). Refusing bare `aw migrate` until `.agents/workflows/` disappears would block operators who used `--leftovers defer` or `--leftovers keep` even though `aw migrate metadata` itself proceeds cleanly.
  - Preserving `agent_workflows/engine.py::detect_split_brain_layout` unchanged keeps `aw doctor`, `aw status`, and `aw install` (`_split_brain_guard`) intact for pre-switch split-brain detection.
- **Design choice 2 settled from implemented specification `45xew-rij49` (retain gitignored `journal.json`, reconcile notices and docs):**
  - Implemented specification `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) Section 5.2 step 0 explicitly defines dry-run writes: `"It writes nothing to tracked files; its only writes are gitignored (the migration journal and the description journal, 4.2 SHORT DESCRIPTION)"`.
  - Section 5.2 step 3 explicitly requires persisting minted identifiers in the migration journal during dry run: `"recording each minted value in the migration journal so that every dry run and the apply use the same one."`
  - Existing tests (`tests/test_m0001_layout_stage.py::test_legacy_agents_two_stage_dry_run_id_stability_apply_and_skills_preserved` and `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration`) depend on `journal.json` surviving dry run for `minted_ids` stability and description seeding. Removing `journal.json` after dry run would violate spec `45xew-rij49` and break those tests.
  - `tools/migrations/m0001_metadata_v2.py::_ensure_state_gitignored_via_exclude` already guarantees `.aw/state/` is ignored via `.aw/.gitignore` or `.git/info/exclude` before writing `journal.json`, and `tools/migrations/m0001_metadata_v2.py::run` already deletes `journal_dir / "scratch"` in its `finally` block when `apply` is `False` (completed backlog item `m4apfh`, commit `1f7716141`, verified in `tests/test_m0001_review_conversion.py::test_m4apfh_review_headers_dates_historical_ipds_and_dry_run_scratch_cleanup`).
- **Existing notice assertions in `tests/test_migrate_cli.py`:**
  - `test_migrate_metadata_explicit_leaf_runs_before_cutover`, `test_bare_migrate_case1_legacy_layout_and_records_dry_run`, and `test_bare_migrate_dry_run_interactive_never_prompts_and_prints_notices` assert `"Dry run only" in out`; keeping the `"Dry run only"` prefix preserves those checks.
  - Only two tests (`test_bare_migrate_dry_run_interactive_never_prompts_and_prints_notices` and `test_bare_migrate_dry_run_aw_only_human_mode_prints_banner_and_notice`) assert `"zero files were modified"`; both are updated in `E-04` to match the reconciled `"zero tracked files were modified"` wording.
- **No-leak path formatting:** CLI human and `--agent` messages must never emit absolute user home paths; resolve both paths before computing a repository-relative path and fall back to `<state_durable>/migrations/m0001/journal.json` otherwise.
- **Prose and test rules:** User-facing documentation (`docs/migrate.md`) and CLI notices must contain zero em or en dashes (`GEMINI.md` Rule 3). All tests must assert observable behavior on temporary Git repositories (no abstract syntax tree (AST), `inspect`, or source-code inspection) and run bare `python3 -m pytest` (no `-n0`, extra `-q`, or `-p no:randomly`).

## Findings

| ID | Location | Finding | Plan item |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/cli.py::_run_migrate_bare` | Computes `layout_pending = has_legacy_agents or engine.detect_split_brain_layout(repo_path)` without checking `_m0001_discover._layout_authority_switched(repo_path)`. After layout authority switches with `--leftovers defer` or `--leftovers keep`, non-empty `.agents/workflows/` leftovers cause bare `aw migrate` to flag `Step 1: layout (pending)` and plan a full layout re-migration even though `m0001_discover._compute_layout_stage_needed` returns `(False, ...)`. | E-01, E-04 |
| F-02 | `agent_workflows/cli.py::_print_metadata_migration_report`, `agent_workflows/cli.py::_run_migrate_bare` | Human dry-run notices claim `"no files changed"` and `"zero files were modified"`, contradicting `tools/migrations/m0001_metadata_v2.py::run` persisting the gitignored `<state_durable>/migrations/m0001/journal.json` (and `descriptions.jsonl`) required by spec `45xew-rij49` Section 5.2 steps 0 and 3. | E-02, E-04 |
| F-03 | `docs/migrate.md` | Does not document switched-authority `.agents/workflows/` leftover handling in bare `aw migrate`, states that bare `aw migrate --dry-run` previews `"without modifying any files"`, and omits that `m0001` dry runs persist gitignored `journal.json` while deleting temporary `scratch/` on exit. | E-03 |

## Proposed changes (ordered, validatable)

### Target flow

```mermaid
flowchart TD
    Start["Run bare aw migrate or aw migrate metadata --dry-run"] --> Cmd{"Which command?"}
    Cmd -->|"bare aw migrate"| CheckLegacy["Call _compute_layout_stage_needed, detect_split_brain_layout, and _layout_authority_switched"]
    CheckLegacy --> NeedsLayout{"has_legacy_agents or (split_brain and not authority_switched)?"}
    NeedsLayout -->|Yes| RunStep1["Run Step 1: layout (pending)"]
    NeedsLayout -->|No| Leftovers{"split_brain and authority_switched?"}
    Leftovers -->|Yes| WarnLeftovers["Skip Step 1: layout and emit cleanup warning pointing to aw migrate layout cleanup"]
    Leftovers -->|No| CheckMetaNoLayout{"Any pending metadata migrations?"}
    WarnLeftovers --> CheckMetaNoLayout
    CheckMetaNoLayout -->|No| Nothing["Report nothing to migrate (preserving leftover warning if emitted) and exit 0"]
    CheckMetaNoLayout -->|Yes| RunMeta["Run pending metadata migrations (m0001)"]
    RunStep1 --> CheckMetaAfterLayout{"Any pending metadata migrations?"}
    CheckMetaAfterLayout -->|Yes| RunMeta
    CheckMetaAfterLayout -->|No| LayoutOnlyMode{"apply_mode is False?"}
    LayoutOnlyMode -->|Yes| LayoutDryNotice["Print dry-run notice: zero tracked files modified and exit 0"]
    LayoutOnlyMode -->|No| ApplyDone["Print apply summary and exit 0"]
    Cmd -->|"aw migrate metadata --dry-run"| RunMetaDry["Run m0001 with apply=False: delete scratch/ on exit and retain gitignored journal.json"]
    RunMeta --> Mode{"apply_mode is False?"}
    Mode -->|Yes| DryNotice["Print dry-run notice: zero tracked files modified, gitignored journal persisted, scratch/ removed"]
    Mode -->|No| ApplyDone
    RunMetaDry --> DryNotice
```

1. **`agent_workflows/cli.py` (E-01):**
   - In `_run_migrate_bare`, evaluate `split_brain = engine.detect_split_brain_layout(repo_path)` and `authority_switched = _m0001_discover._layout_authority_switched(repo_path)`.
   - Set `switched_workflow_leftovers = (not has_legacy_agents) and split_brain and authority_switched` and `layout_pending = has_legacy_agents or (split_brain and not authority_switched)`.
   - When `switched_workflow_leftovers` is `True`, construct one warning message explaining that layout authority has switched to `.aw/`, no legacy record trees remain, `Step 1: layout` is skipped, and leftover files remain under `.agents/workflows/`, directing the operator to `aw migrate layout cleanup` (or manual removal for files outside the retention manifest).
   - Emit that warning in human (`term.status("warn", warning_msg)`), `--json` (`"warnings"` and `"next"` fields on the `nothing_to_migrate` or metadata JSON records, including refusal records, without adding a `"step": "layout"` record), and `--agent` (warning `Diagnostic` with rule `migrate.layout-leftovers` and `fix="aw migrate layout cleanup"`, plus branch-ordered `next_actions` on `CommandResult`).
2. **`agent_workflows/cli.py` (E-02):**
   - Add an optional `repo_path: Optional[Path] = None` parameter to `_print_metadata_migration_report` and pass `repo_path=repo_path` from both `_run_migrate_metadata` and `_run_migrate_bare`.
   - Format the dry-run journal display path safely (resolving both sides before `.relative_to(...)` when inside `repo_path`, otherwise `<state_durable>/migrations/m0001/journal.json`) and update the dry-run footer in `_print_metadata_migration_report` to report zero tracked files modified, gitignored dry-run journal persistence, and temporary `scratch/` removal while keeping the `"Dry run only"` prefix.
   - Update the opening and closing human dry-run notices in `_run_migrate_bare` to state `"zero tracked files"` and, when `any(m.number == 1 for m in pending_meta)`, note the persisted gitignored `m0001` dry-run journal and removed `scratch/` directory.
3. **`docs/migrate.md` (E-03):**
   - Update `` ## Bare `aw migrate` `` (overview, execution order step 1, and `--dry-run` flag row) and `` ## Metadata migration (`aw migrate metadata`) `` to document switched-authority `.agents/workflows/` leftover guidance, zero tracked files modified on dry run, temporary `scratch/` cleanup on exit, and intentional gitignored `journal.json` retention alongside `descriptions.jsonl`.
4. **`tests/test_migrate_cli.py` and `tests/test_m0001_layout_stage.py` (E-04):**
   - Add behavioral regression tests for switched-authority `.agents/workflows/` leftovers (with and without pending metadata migrations across human, `--json`, `--agent`, and `--agent --verbose` modes), genuine pre-switch split-brain preservation, remaining legacy record tree detection after switch, and `m0001` dry-run `journal.json` retention + `scratch/` deletion + reconciled CLI notices.
   - Update the two existing `57bad-cow21` assertions in `tests/test_migrate_cli.py` from `"zero files were modified"` to `"zero tracked files were modified"` plus journal notice verification.
5. **Validation and commit (E-05):**
   - Run targeted tests, full `python3 -m pytest`, `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent`; confirm `git diff --stat` matches `scope_paths`; commit via `aw commit 47rom-jep80`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared file (`agent_workflows/cli.py`, `docs/migrate.md`, `tests/test_migrate_cli.py`, `tests/test_m0001_layout_stage.py`) directly implements, documents, or tests the two migration residuals in backlog item `23qut-kox42`. `agent_workflows/engine.py::detect_split_brain_layout` (and its `aw doctor`, `aw status`, and `aw install` callers) is intentionally preserved unchanged per `23qut-kox42`, and `tools/migrations/m0001_metadata_v2.py::run` requires no edits because spec `45xew-rij49` Section 5.2 steps 0 and 3 already specify retaining gitignored `journal.json` while `m4apfh` (commit `1f7716141`) already removes `scratch/` on dry run.
- Under-scope: none. All five acceptance criteria of backlog item `23qut-kox42` map directly to `E-01` through `E-05` and `V-01` through `V-05`.

## Required tests / validation

1. Run targeted migration and split-brain suites with `aw test 47rom-jep80 -- python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_layout_migration.py tests/test_m0001_any_repo.py tests/test_m0001_review_conversion.py tests/test_doctor.py tests/test_installer.py`.
2. Run the full repository test suite with `aw test 47rom-jep80 -- python3 -m pytest` (bare invocation; no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Run `aw check`, `aw check meta`, `aw attention --check`, and `aw sanitize --agent`.
4. Verify `git diff --stat` matches the declared `scope_paths`.

## Spec / documentation sync

- `docs/migrate.md` is updated in `E-03` to document switched-authority `.agents/workflows/` leftover guidance in bare `aw migrate` and `m0001` dry-run `journal.json` persistence and `scratch/` cleanup.
- No specification edits are required: implemented specification `45xew-rij49` (Section 5.2 steps 0 and 3) already specifies gitignored migration-journal persistence during `m0001` dry runs, and `agent_workflows/engine.py::detect_split_brain_layout` keeps its existing contract.

## Open questions

No open questions. Both design choices noted in backlog item `23qut-kox42` are resolved from repository evidence (spec `45xew-rij49` Section 5.2 steps 0 and 3, executed plan `57bad-cow21`, executed plan `74vot-mar10`, and `tools/migrations/layout_migration.py::MigrationManager.cleanup_migration`), documented in `## Project conventions discovered (Step 0)`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_migrate_cli.py tests/test_doctor.py tests/test_installer.py` showing the new switched-authority `.agents/workflows/` leftover tests (both with pending `m0001` and with `metadata_schema: 2`, across human, `--json`, `--agent`, and `--agent --verbose` modes), genuine pre-switch split-brain preservation tests, and switched-authority remaining-record tests all pass, plus a captured CLI output snippet from the test demonstrating that bare `aw migrate --dry-run` skips `Step 1: layout`, emits the `aw migrate layout cleanup` warning (and `migrate.layout-leftovers` diagnostic under `--agent`), and preserves `engine.detect_split_brain_layout(repo) is True` (via `agent_workflows/cli.py::_run_migrate_bare`, created by `E-01` and exercised by `E-04`).
  - Observed evidence:
    python3 -m pytest tests/test_migrate_cli.py tests/test_doctor.py tests/test_installer.py
    71 passed in 4.43s
    python3 -m pytest -o addopts="" -v tests/test_migrate_cli.py -k "switched or pre_switch or journal"
    tests/test_migrate_cli.py::test_bare_migrate_switched_leftovers_human_apply_skips_layout PASSED
    tests/test_migrate_cli.py::test_bare_migrate_pre_switch_split_brain_and_remaining_records_still_run_layout PASSED
    tests/test_migrate_cli.py::test_bare_migrate_switched_leftovers_at_schema_2_reports_nothing_with_warning PASSED
    tests/test_migrate_cli.py::test_bare_migrate_switched_leftovers_with_pending_m0001_skips_layout_all_modes PASSED
    Captured CLI output (switched receipt, .aw/system/, .agents/workflows/index.md, pending m0001), `aw migrate --dry-run`:
    INFO     DRY RUN: previewing pending migration steps; zero tracked files will be modified.
    WARN     Layout authority has switched to .aw/ and no legacy record trees remain, so the layout step is skipped. Leftover files remain under .agents/workflows/; run 'aw migrate layout cleanup' (or remove stale files under .agents/workflows/ manually once they are no longer needed).
    Step: metadata (0001 metadata-v2, pending)
    `aw migrate --dry-run --agent` final record:
    {"schema":"aw.agent/v1","kind":"result","cmd":"migrate","outcome":"preview","exit":0,"verified":true,"complete":true,"applied":false,"findings":1,"findings_by_severity":{"error":0,"warning":1,"info":0},"diagnostics":[{"location":".agents/workflows","rule":"migrate.layout-leftovers"}],"next":"aw migrate"}
    `--agent --verbose` diagnostic carries "severity":"warning","fix":"aw migrate layout cleanup". The tests assert engine.detect_split_brain_layout(repo) is True before and after; no "step": "layout" record is emitted.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_review_conversion.py` showing all dry-run notice and journal-persistence tests pass, plus captured human stdout snippets from `aw migrate metadata --dry-run` and `aw migrate --dry-run` demonstrating the `"zero tracked files were modified"` notice, the persisted gitignored dry-run journal mention (with no absolute home path), the `"temporary scratch/ removed"` mention, clean `git status --porcelain`, absent `scratch/`, and persisted `journal.json` with stable `minted_ids` on apply (via `agent_workflows/cli.py::_print_metadata_migration_report` and `_run_migrate_bare`, created by `E-02` and exercised by `E-04`).
  - Observed evidence:
    python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_m0001_any_repo.py tests/test_m0001_review_conversion.py
    50 passed in 6.71s
    tests/test_migrate_cli.py::test_m0001_dry_run_keeps_tracked_tree_persists_journal_and_reports_it PASSED
    tests/test_migrate_cli.py::test_print_metadata_report_falls_back_when_journal_outside_repo PASSED
    tests/test_m0001_layout_stage.py::test_m0001_cli_dry_run_removes_scratch_keeps_journal_and_apply_reuses_ids PASSED
    Captured human stdout (`aw migrate --dry-run`, includes the metadata report footer that `aw migrate metadata --dry-run` also prints):
    INFO     Dry run only; zero tracked files were modified (gitignored dry-run journal persisted at .aw/state/durable/migrations/m0001/journal.json for ID and description reuse; temporary scratch/ removed). Re-run without --dry-run to execute.
    INFO     DRY RUN complete: zero tracked files were modified (gitignored m0001 dry-run journal persisted for ID and description reuse; temporary scratch/ removed). Re-run without --dry-run to apply.
    The tests assert git status --porcelain == "", scratch/ absent, journal.json status == "dry_run", no tmp_path or home path in output, and applied["minted_ids"] == dry-run minted_ids.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git diff docs/migrate.md` confirming that switched-authority `.agents/workflows/` leftover handling, zero modified tracked files on dry run, temporary `scratch/` removal, and gitignored `journal.json` retention alongside `descriptions.jsonl` are documented clearly, and paste the output of a check confirming zero em dashes (U+2014) or en dashes (U+2013) in `docs/migrate.md`.
  - Observed evidence:
    git diff docs/migrate.md (commit 14ad69ad6): bare `aw migrate` overview now says --dry-run modifies no tracked files and that m0001 keeps its gitignored journal and deletes scratch/; execution-order step 1 documents that a switched-authority repo with zero legacy record trees and leftover .agents/workflows/ files skips `Step 1: layout`, warns with `aw migrate layout cleanup` (`warnings`/`next` in --json, rule migrate.layout-leftovers in --agent); --dry-run flag row updated; new `#### Dry-run state` subsection under `### Default execution mode and integrated layout stage` documents .aw/state/ ignore via .aw/.gitignore or .git/info/exclude, scratch/ deletion, and journal.json retention next to descriptions.jsonl for stable IDs and descriptions.
    Dash check: python3 -c "t=open('docs/migrate.md',encoding='utf-8').read();print('em', t.count('\u2014'), 'en', t.count('\u2013'))"
    em 0 en 0
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste the full pytest pass summary from `python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_layout_migration.py` showing every new and updated behavioral test passes with zero failures and zero source-inspection assertions.
  - Observed evidence:
    python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_layout_migration.py
    94 passed in 5.96s
    New tests drive cli.main in real tmp git repos and assert on stdout, exit codes, JSON records, git status and on-disk state; none read source code.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual command outputs and exit codes for `aw test 47rom-jep80 -- python3 -m pytest` (bare full suite pass summary), `aw check`, `aw check meta`, `aw attention --check`, `aw sanitize --agent`, `git diff --stat` matching all four declared `scope_paths`, and the `aw commit 47rom-jep80` commit hash.
  - Observed evidence:
    aw test 47rom-jep80 -- python3 -m pytest
    aw test: recorded evidence for 47rom-jep80 (exit 0, PASS) bound to tree dab74fb94515
    aw suite: 4724 passed, 1 skipped, 11 warnings in 118.95s (0:01:58)
    aw check: errors 0 warnings 0 info 51 (rc=0)
    aw check meta: 0 metadata drift findings across 4030 record(s) (rc=0)
    aw attention --check: rc=0
    aw sanitize --agent: {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12169,"findings":0,...} (rc=0)
    git diff --stat:
     agent_workflows/cli.py           | 164 +++++++++++++++-----
     docs/migrate.md                  |  10 +-
     tests/test_m0001_layout_stage.py |  48 ++++++
     tests/test_migrate_cli.py        | 312 ++++++++++++++++++++++++++++++++++++++-
     4 files changed, 490 insertions(+), 44 deletions(-)
    aw commit: committed 4 path(s): 14ad69ad6e8067a5d621533667d11ccdd4065de7
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval:** Execute this plan only after human approval (status `approved` or `auto-approved`).
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/cli.py`, `docs/migrate.md`, `tests/test_migrate_cli.py`, and `tests/test_m0001_layout_stage.py`. Do not expand scope casually; if execution genuinely requires an out-of-scope edit or leaves a declared path unmodified, justify each path via `--scope-reason` or `--scope-ack` at finalization.
3. **Verification honesty:** Every `Observed evidence:` field must contain verbatim pasted command output from real execution in this lane (never paraphrased claims or unrun test results), recorded through `aw test 47rom-jep80 -- <cmd>` where applicable. Every test must verify observable behavior on temporary Git repositories (never `inspect`, `ast`, or source-code scanning).
4. **Commits and push:** Commit only this plan's changed paths through `aw commit 47rom-jep80 -- <paths>`. Never revert, stage, or commit another party's uncommitted changes, and never push without explicit human authorization.
5. **Lifecycle transition:** Every `E-*` item must reach `performed` and every `V-*` item must reach `pass` before finalization. Never move the plan to `executed/` with raw `git mv`. Under a managed runner lane (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), leave `aw ipd begin` and `aw ipd finalize 47rom-jep80` to the driver; outside a managed runner lane, run `aw ipd begin 47rom-jep80 --actor <actor>` before editing and `aw ipd finalize 47rom-jep80 --actor <actor> -m "<message>" --apply` after all validation passes.

---
id: 57bad-cow21
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/57bad-cow21.jsonl; use `aw show 57bad-cow21`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix aw migrate --dry-run notice, m0001_discover layout-stage detection, and preflight finalized-lane checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `10qak-xax46` (`.aw/records/backlog/graduated/20261125-fixm0001dryrun-01-10qak-xax46-migrate-dry-run-discover-and-lane-preflight.backlog.md`) by fixing three migration entry, discovery, and preflight defects in `aw migrate` and the `m0001` metadata-v2 migration:

1. Emit an explicit non-interactive dry-run banner and zero-files-modified notice in human output mode for `aw migrate --dry-run`, while ensuring the command never invokes the interactive layout wizard or any terminal prompt.
2. Prevent `tools/migrations/m0001_discover.py::discover` from falsely requiring Stage 1 layout migration after layout authority has switched when `.agents/` holds only non-record host assets, and ensure Stage 1 planning and layout mapping never plan copying `.agent-workflows-installer-backups/` into `.aw/state/`.
3. Teach `tools/migrations/m0001_preflight.py::_check_linked_lanes` to clear clean linked lanes whose commits were rebased or re-committed onto the target branch when every touched plan is already committed in `plans/executed/` on the target branch (or every commit matches by patch ID), while continuing to refuse genuinely unmerged, dirty, unresolvable, or detached lanes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Non-interactive `aw migrate --dry-run` preview and notice

- [x] E-01 Update `agent_workflows/cli.py::_run_migrate_bare` and `agent_workflows/cli.py::_run_migrate_layout` so `aw migrate --dry-run` in human output mode never passes `action=None` into the wizard path, never invokes an interactive prompt, and prints an explicit top-level `DRY RUN` banner plus closing notice stating that zero files were modified.
  - Depends on: none
  - Expected outcome: In `agent_workflows/cli.py::_run_migrate_bare`, when `apply_mode` is `False` and output is human-formatted (`not ctx.is_json and not ctx.is_agent`) with at least one pending step (`layout_pending or pending_meta`), the command prints a top-level `DRY RUN` banner before Step 1 (without containing the word `metadata` before Step 1, preserving existing ordering assertions) and a closing dry-run notice stating that zero files were modified after all steps complete. When `layout_pending` is `True` and `apply_mode` is `False`, `_run_migrate_bare` passes `action="preview"` (instead of `action=None`) alongside `dry_run=True` for human mode while preserving `action="plan"` with `json=True` for JSON and agent modes. In `agent_workflows/cli.py::_run_migrate_layout`, `action == "preview"` routes into the human-formatted preview branch (without printing raw JSON when `json_out` is `False` and without reaching the rename prompt or Section 6 wizard), while keeping `aw migrate-layout plan` JSON output and `aw migrate-layout --dry-run` non-interactive behavior intact.
  - Execution state: performed

### Task group 2: `m0001_discover` layout-stage detection and installer-backup exclusion

- [x] E-02 Update `tools/migrations/m0001_discover.py::_compute_layout_stage_needed` (and add helpers `_layout_authority_switched` and `_legacy_record_trees_remaining`, proposed) so `tools/migrations/m0001_discover.py::discover` sets `layout_stage_needed = False` when layout authority has already switched and `.agents/` holds only non-record host assets.
  - Depends on: none
  - Expected outcome: `_layout_authority_switched(repo_path)` returns `True` when `.aw/state/durable/migrations/switch_receipt.json` exists as a valid JSON object that does not declare `"authority": "legacy"`, or when `.aw/state/runtime/transactions/migration_transaction.json` exists as a valid JSON object with `"status"` in `("switched", "retained", "completed")`, failing closed to `False` (never crashing) on unreadable, corrupt, or non-dict JSON. `_legacy_record_trees_remaining(agents_dir)` walks legacy record trees under `.agents/` (`plans`, `backlog`, `releases`, `specs`, `prompts`, `research`, `walkthroughs`, `roadmaps`, `reviews`, `records`, and `docs/<sub>` for `sub` in `TREE_DIR_TO_TYPE` or `"reviews"`) with `os.walk(..., followlinks=False)` and returns sorted remaining tree labels containing any non-manifest record file (ignoring hidden files such as `.gitkeep`, non-record manifests matched by `tools/migrations/m0001_discover.py::is_non_record_filename`, and excluded runtime/local directories `untracked`, `local`, `comms`, `runs`, `meta`, `prompt-library`, and `*.data`). When `_layout_authority_switched(repo_path)` is `True` and no legacy record trees remain, `_compute_layout_stage_needed` returns `(False, "layout authority switched and no legacy record trees remain in .agents/")`. When legacy record trees still remain under `.agents/`, or when layout authority has not switched and non-skill `.agents/` entries exist, `_compute_layout_stage_needed` returns `(True, <reason>)`.
  - Execution state: performed

- [x] E-03 Exclude `.agent-workflows-installer-backups/` from layout migration mapping and `m0001` Stage 1 planning, scratch projection, and apply in `agent_workflows/layout_inventory.py::classify_item`, `agent_workflows/layout_inventory.py::build_migration_map`, and `tools/migrations/layout_migration.py` (`MigrationManager.plan_embedded_stage_one`, `MigrationManager._summarize_planned_groups`, `MigrationManager.project_stage_one_to_scratch`, and `MigrationManager.apply_embedded_stage_one`).
  - Depends on: none
  - Expected outcome: `agent_workflows/layout_inventory.py::classify_item` keeps `"installer-backups"` recognized in `DEFAULT_ROOTS` (so `inventory()` stays `valid = True` without `unknown-owner` errors) and assigns `"disposition": "skip"` for both root-level and child `"installer-backups"` items, so `build_migration_map()` never maps `.agent-workflows-installer-backups/` into `.aw/state/durable/`. `tools/migrations/layout_migration.py::MigrationManager.plan_embedded_stage_one` excludes the `"installer-backups"` root from Stage 1 inventory planning, and `MigrationManager._summarize_planned_groups`, `MigrationManager.project_stage_one_to_scratch`, and both item loops (preflight source-hash check and moving loop) in `MigrationManager.apply_embedded_stage_one` defensively skip any item with `source_root == "installer-backups"`. Existing `.agents/state/` preservation mapping remains unaffected.
  - Execution state: performed

### Task group 3: `m0001` preflight finalized-lane check

- [x] E-04 Update `tools/migrations/m0001_preflight.py::_check_linked_lanes` and `tools/migrations/m0001_preflight.py::check_preflight` to clear clean linked lanes whose commits landed by patch ID or whose touched plans are already committed in `plans/executed/` on the target branch, while continuing to refuse dirty, unmerged, mixed, unidentifiable, and detached `unknown` lanes.
  - Depends on: none
  - Expected outcome: In `_check_linked_lanes`, when `status_touches` is `True` (dirty uncommitted edits under `plans/`) or `agent_workflows/runner_shared.py::lane_work_has_landed(repo_path, branch_short)` returns `None` (such as a detached worktree), preflight continues to fail closed with `LANES` (`uncommitted` or `landed=unknown`). When `not status_touches` and `diff_touches` and `landed is False`: (1) if `agent_workflows/runner_shared.py::lane_work_landed_by_content(repo_path, branch_short)` is `True`, the lane is cleared as landed; (2) otherwise, `_check_linked_lanes` reads paths from `git diff --name-only -z <common_head>...<wt_ref> -- <pathspecs>` (splitting on NUL so quoted/spaced filenames parse cleanly) and extracts a valid artifact ID (`id6` or `id10`, validated with `agent_workflows/artifact_core.py::is_valid_artifact_id`) from every path via filename parsing (`agent_workflows/artifact_naming.py::parse_attributed`, `parse_clustered`, `parse_clustered_prefix`) with fallback to in-file `Id:`/`id:` parsed via `agent_workflows/artifact_meta.py::read_mirror_id6` / `agent_workflows/artifact_meta.py::read_text(..., record_type="ipd")` from `git show <wt_ref>:<rel>` (falling back to `git show <common_head>:<rel>` when `<rel>` was deleted or moved on `wt_ref`), and clears the lane only if every touched path resolves to a valid artifact ID and `agent_workflows/runner_shared.py::lane_plan_is_executed_on_target(repo_path, {"id6": art_id})` returns `True` for every distinct resolved ID; (3) cleared finalized lanes are recorded in an optional `finalized_lanes` list exposed on `check_preflight`'s return dictionary without polluting `warnings` (which remains reserved for `--force` overrides); and (4) any unresolvable path or any plan returning `False` or `None` from `lane_plan_is_executed_on_target` keeps the lane blocked with `LANES` and `landed=false`.
  - Execution state: performed

### Task group 4: Behavioral regression tests and full validation

- [x] E-05 Add behavioral regression tests in `tests/test_migrate_cli.py`, `tests/test_m0001_layout_stage.py`, and `tests/test_m0001_preflight.py` using real temporary Git repositories (no source-code inspection) covering all three defects and their fail-closed boundaries, and run targeted suites plus the full `python3 -m pytest` suite.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_migrate_cli.py` verifies human-mode `aw migrate --dry-run` with `is_interactive=True` and a failing `builtins.input` stub exits `0`, prints the `DRY RUN` banner and zero-files-modified notice, invokes zero prompts, and leaves every repository file byte-identical. `tests/test_m0001_layout_stage.py` verifies `m0001_discover.discover` with switched layout authority plus `.agents/{skills,README.md,AGENTS.md,workflows,docs/README.md}` returns `layout_stage_needed = False`, verifies switched layout authority plus remaining `.agents/plans/pending/` returns `layout_stage_needed = True`, and verifies `.agent-workflows-installer-backups/` stays valid in inventory while never appearing in `build_migration_map`, `plan_embedded_stage_one`, or scratch `.aw/state/`. `tests/test_m0001_preflight.py` verifies `check_preflight` clears a clean rebased/re-committed lane whose plan is committed in `plans/executed/` on `main` (recording it in `finalized_lanes`), clears a clean patch-ID-equivalent cherry-picked lane, and continues to refuse genuinely unmerged lanes, mixed executed-plus-pending lanes, finalized lanes with uncommitted `plans/` edits, and detached `landed=unknown` lanes. Targeted migration suites and full `python3 -m pytest` pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Relocated migration modules**: One-time migration modules were extracted from `agent_workflows/migrations/` into `tools/migrations/` (commit `9676e8140`), loaded dynamically via `agent_workflows/migrations/chain.py::load_tools_migration`. Backlog item `10qak-xax46` predates that move and names `agent_workflows/migrations/m0001_discover.py` and `agent_workflows/migrations/m0001_preflight.py`; the live modules are `tools/migrations/m0001_discover.py` and `tools/migrations/m0001_preflight.py`.
- **Existing dry-run partial fix (commit `823d3742d`)**: `agent_workflows/cli.py::_run_migrate_layout` already guards its rename prompt with `not getattr(args, "dry_run", False)` and prints `"Dry run only; no files changed. Re-run without --dry-run to execute."` in the human preview branch, while `_run_migrate_bare` still passes `action=None` for human dry-run and emits no top-level `DRY RUN` banner or closing summary notice. Preserving `"Dry run only"` keeps existing assertions in `tests/test_migrate_cli.py::test_bare_migrate_case1_legacy_layout_and_records_dry_run` green.
- **Shared checkout-anchored lane predicates**: `agent_workflows/runner_shared.py` already provides three-valued (`True`/`False`/`None`), checkout-anchored `lane_work_has_landed`, `lane_work_landed_by_content`, and `lane_plan_is_executed_on_target` (which supports `id6`, `id10`, weekly-sharded `executed/` paths, and companion repositories via `resolve_plan_path` and `plan_bucket`). No edits to `agent_workflows/runner_shared.py` are needed.
- **Dual artifact ID format**: Validate artifact IDs with `agent_workflows/artifact_core.py::is_valid_artifact_id` (not `is_valid_id6`) so both legacy 6-character IDs and 10-character IDs (such as `10qak-xax46`) resolve uniformly.
- **Installer backups ownership**: `agent_workflows/engine.py::BACKUPS_DIR` (`.agent-workflows-installer-backups`) remains at repository root for `aw install --undo` and is listed in `agent_workflows/layout_inventory.py::DEFAULT_ROOTS`. Excluding it via `"disposition": "skip"` matches the established pattern used for `partial-aw` `state/` in `agent_workflows/layout_inventory.py::classify_item` (backlog `45yux-dif57`) and keeps `inventory()` valid (`valid = True`).
- **Behavioral tests only**: Per `GEMINI.md` and `GUIDING_PRINCIPLES` P16, all tests must execute real code on isolated temporary Git repositories and assert on observable outputs, exit codes, and filesystem state; never write AST, regex, or source-inspection tests.
- **Test runner invocation**: Run bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`).

## Findings

| ID | Location | Finding | Plan item |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/cli.py::_run_migrate_bare`, `agent_workflows/cli.py::_run_migrate_layout` | Human-mode `aw migrate --dry-run` passes `action=None` into `_run_migrate_layout` and prints no top-level `DRY RUN` banner or closing zero-files-modified summary notice; existing tests did not guard against `builtins.input` being invoked under interactive mode. | E-01, E-05 |
| F-02 | `tools/migrations/m0001_discover.py::_compute_layout_stage_needed` | Checks only whether any non-dot, non-`skills` entry exists in `.agents/`, ignoring switched layout authority (`switch_receipt.json` / switched transaction status) and causing `layout_stage_needed = True` when `.agents/` holds only `README.md`, `AGENTS.md`, `workflows/`, or `docs/README.md`. | E-02, E-05 |
| F-03 | `agent_workflows/layout_inventory.py::classify_item`, `tools/migrations/layout_migration.py::MigrationManager.plan_embedded_stage_one` | Classifies `.agent-workflows-installer-backups/` as `"disposition": "preserve"` with `"expected_destination_class": "durable_state"`, causing `build_migration_map` and `m0001` Stage 1 planning, scratch projection, and apply to copy installer backups into `.aw/state/durable/`. | E-03, E-05 |
| F-04 | `tools/migrations/m0001_preflight.py::_check_linked_lanes` | Consults only `agent_workflows/runner_shared.py::lane_work_has_landed` (Git ancestry), refusing clean rebased or re-committed lanes with `landed=false` even when commits match by patch ID or every touched plan is already committed in `plans/executed/` on the target branch. | E-04, E-05 |

## Proposed changes (ordered, validatable)

### Target flow

```mermaid
flowchart TD
    Start["Run aw migrate --dry-run or aw migrate metadata"] --> Discover["Run m0001_discover._compute_layout_stage_needed"]
    Discover --> AuthCheck{"Layout authority switched and zero legacy record trees remain in .agents/?"}
    AuthCheck -->|Yes| SkipLayout["Set layout_stage_needed = False; exclude .agent-workflows-installer-backups/"]
    AuthCheck -->|No| PlanLayout["Set layout_stage_needed = True; plan Stage 1 excluding .agent-workflows-installer-backups/"]
    SkipLayout --> DryCheck{"Dry run in human output mode?"}
    PlanLayout --> DryCheck
    DryCheck -->|Yes| Banner["Print DRY RUN banner; run layout preview with action=preview and dry_run=True (never prompt)"]
    DryCheck -->|No| Lanes["Run m0001_preflight._check_linked_lanes"]
    Banner --> Lanes
    Lanes --> DirtyOrUnknown{"Uncommitted plans/ edits or landed is None?"}
    DirtyOrUnknown -->|Yes| BlockLane["Block preflight with LANES diagnostic (uncommitted or landed=unknown)"]
    DirtyOrUnknown -->|No| AncestorOrContent{"Branch ancestor of target or patch-ID equivalent on target?"}
    AncestorOrContent -->|Yes| ClearLane["Classify lane as landed; do not block preflight"]
    AncestorOrContent -->|No| FinalizedCheck{"Every touched plan path resolves to a valid artifact ID committed in plans/executed/ on target?"}
    FinalizedCheck -->|Yes| ClearFinalized["Classify lane as already finalized; record in finalized_lanes; do not block preflight"]
    FinalizedCheck -->|No| BlockUnmerged["Block preflight with LANES diagnostic (landed=false)"]
    ClearLane --> Closing{"Dry run in human output mode?"}
    ClearFinalized --> Closing
    Closing -->|Yes| ZeroNotice["Print closing notice stating zero files were modified; exit 0"]
    Closing -->|No| ApplySteps["Complete apply or structured JSON/agent output"]
```

1. **`agent_workflows/cli.py` (E-01):**
   - In `_run_migrate_bare`: when `not apply_mode` and human output mode (`not ctx.is_json and not ctx.is_agent`) and `(layout_pending or pending_meta)`, print a top-level `DRY RUN` banner before running steps (avoiding the substring `"metadata"` in the opening banner so `out.index("layout") < out.index("metadata")` holds) and a closing notice stating that zero files were modified before returning `0`.
   - In `_run_migrate_bare`: pass `action="preview"` (instead of `action=None`) when `not apply_mode` and human output mode, with `dry_run=True`.
   - In `_run_migrate_layout`: include `action == "preview"` alongside `action == "plan" or dry_run_requested` in the Section 4 preview gate, ensuring human output renders when `not json_out and action != "plan"` and no interactive prompt or wizard code runs.
2. **`tools/migrations/m0001_discover.py` (E-02):**
   - Add `_layout_authority_switched(repo_path: Path) -> bool` checking `.aw/state/durable/migrations/switch_receipt.json` and `.aw/state/runtime/transactions/migration_transaction.json`, failing closed to `False` on unreadable, corrupt, or non-dict JSON.
   - Add `_legacy_record_trees_remaining(agents_dir: Path) -> List[str]` walking legacy record trees under `.agents/` with `os.walk(..., followlinks=False)` for remaining non-manifest record files.
   - Update `_compute_layout_stage_needed(repo_path, records_root)` so switched layout authority with zero remaining legacy record trees returns `(False, "layout authority switched and no legacy record trees remain in .agents/")`, while preserving `True` when legacy record trees remain or when layout authority is unswitched with non-skill `.agents/` entries.
3. **`agent_workflows/layout_inventory.py` and `tools/migrations/layout_migration.py` (E-03):**
   - In `agent_workflows/layout_inventory.py::classify_item`, set `"disposition": "skip"` for `"installer-backups"` (both root and child entries) and update the `build_migration_map` comment that referenced `installer-backups` as relocated `durable_state`.
   - In `tools/migrations/layout_migration.py::MigrationManager.plan_embedded_stage_one`, filter out the `"installer-backups"` root before calling `inv_mod.inventory`, and skip `source_root == "installer-backups"` defensively in `MigrationManager._summarize_planned_groups`, `MigrationManager.project_stage_one_to_scratch`, and both item loops (preflight source-hash check and moving loop) in `MigrationManager.apply_embedded_stage_one`.
4. **`tools/migrations/m0001_preflight.py` (E-04):**
   - Add helper `_extract_plan_id_from_diff_path(repo_path: Path, wt_ref: str, rel_path: str, *, fallback_ref: Optional[str] = None) -> Optional[str]` (proposed) that parses filename artifact IDs (`agent_workflows/artifact_naming.py::parse_attributed`, `parse_clustered`, `parse_clustered_prefix`) and falls back to reading in-file `Id:`/`id:` via `agent_workflows/artifact_meta.py::read_mirror_id6` / `agent_workflows/artifact_meta.py::read_text(..., record_type="ipd")` from `git show <wt_ref>:<rel_path>` (falling back to `git show <fallback_ref>:<rel_path>` when `<rel_path>` was deleted/moved on `wt_ref`), validating with `agent_workflows/artifact_core.py::is_valid_artifact_id`.
   - Update `_check_linked_lanes` (using `git diff --name-only -z` for NUL-delimited path parsing and adding optional `finalized_lanes: Optional[List[Dict[str, Any]]] = None`) to check `agent_workflows/runner_shared.py::lane_work_landed_by_content` and all-touched-plans `agent_workflows/runner_shared.py::lane_plan_is_executed_on_target` when `not status_touches`, `diff_touches`, and `landed is False`, while keeping `status_touches` and `landed is None` strictly fail-closed.
   - Expose `"finalized_lanes"` in `check_preflight`'s returned dictionary.
5. **`tests/test_migrate_cli.py`, `tests/test_m0001_layout_stage.py`, and `tests/test_m0001_preflight.py` (E-05):**
   - Add behavioral regression tests covering every acceptance criterion and fail-closed boundary.

## Deferred / out of scope (with reason)

- `_run_migrate_bare` broader layout-pending detection and completed layout transaction closure (Make `aw install --to-aw` leave a clean, valid 2.0.0 repository).
  - Carrier: 28tug-tir65
- Automatic teardown and pruning of superseded sibling lanes (`LANE_SUPERSEDED`).
  - Carrier: 54qih-gus74
  - Carrier-Evidence: .aw/records/backlog/done/20261122-laneretry-01-54qih-gus74-teardown-and-prune-superseded-lanes.backlog.md

## Scope check

- Over-scope: none. Every listed file directly implements or tests one of the three defects in backlog item `10qak-xax46`. Bumping `CURRENT_METADATA_SCHEMA` from `1` to `2` is already complete on `main` (executed `metastore` cutover plan `45mih-hop53`), and `agent_workflows/runner_shared.py` requires no edits because `lane_work_has_landed`, `lane_work_landed_by_content`, and `lane_plan_is_executed_on_target` already provide the required checkout-anchored three-valued contract.
- Under-scope: none. All five acceptance criteria of backlog item `10qak-xax46` are mapped to E-01 through E-05 and V-01 through V-05. Note that `tools/migrations/m0001_discover.py`, `tools/migrations/m0001_preflight.py`, `tools/migrations/layout_migration.py`, and `agent_workflows/layout_inventory.py` reflect the live module locations after commit `9676e8140`.

## Required tests / validation

1. Run targeted migration test modules with `aw test 57bad-cow21 -- python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_m0001_preflight.py tests/test_awphysical_tools.py tests/test_layout_migration.py tests/test_migrate_layout_cli.py tests/test_m0001_any_repo.py`.
2. Run the full repository test suite with `aw test 57bad-cow21 -- python3 -m pytest` (bare invocation; no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Verify `git diff --stat` against the declared `Scope-Paths` (justifying any required out-of-scope or unmodified path via `--scope-reason` / `--scope-ack` at finalization).

## Spec / documentation sync

N/A: this plan fixes three implementation defects against existing migration contracts (`45xew-rij49` and `awphysical` layout migration) and adds no new CLI flags, config keys, or public schemas.

## Open questions

No open questions. Every behavioral requirement, scope boundary, and fail-closed rule is fully specified by backlog item `10qak-xax46` and existing repository contracts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output showing the new interactive human-mode `aw migrate --dry-run` test in `tests/test_migrate_cli.py` (with `is_interactive=True` and a failing `builtins.input` stub) and all existing tests in `tests/test_migrate_cli.py` and `tests/test_migrate_layout_cli.py` pass, plus the captured `aw migrate --dry-run` stdout snippet from the test or a temp repo demonstrating the `DRY RUN` banner, the zero-files-modified notice, exit code `0`, and unchanged working tree.
  - Observed evidence:
    - `python3 -m pytest -v tests/test_migrate_cli.py tests/test_migrate_layout_cli.py` (exit 0): `37 passed in 2.65s` (0 unlisted slow tests).
    - `python3 -m pytest -v tests/test_migrate_cli.py -k "dry_run_interactive or aw_only_human_mode or preview_renders_human or case1"` (exit 0): `4 passed in 1.74s` (covering `test_bare_migrate_dry_run_interactive_never_prompts_and_prints_notices` with `is_interactive=True` and failing `builtins.input` stub, `test_bare_migrate_dry_run_aw_only_human_mode_prints_banner_and_notice`, `test_migrate_layout_plan_keeps_json_while_preview_renders_human`, and `test_bare_migrate_case1_legacy_layout_and_records_dry_run`).
    - Captured `aw migrate --dry-run` run on temporary legacy `.agents/` repository:
      `EXIT=0 TREE_IDENTICAL=True GIT_CLEAN=True`
      `INFO     DRY RUN: previewing pending migration steps; zero files will be modified.`
      `Step 1: layout (pending)`
      `AW Layout Migration Plan`
      `INFO     Target Backend: repository`
      `INFO     Total Items:    6`
      `INFO     Total Bytes:    457`
      `OK       Plan Valid:     True`
      `INFO     Dry run only; no files changed. Re-run without --dry-run to execute.`
      `Step: metadata (0001 metadata-v2, pending)`
      `...`
      `INFO     Dry run only; no files changed. Re-run without --dry-run to execute.`
      `INFO     DRY RUN complete: zero files were modified. Re-run without --dry-run to apply.`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output showing the new `m0001_discover.discover` tests in `tests/test_m0001_layout_stage.py` pass for both (a) switched layout authority with `.agents/{skills,README.md,AGENTS.md,workflows,docs/README.md}` yielding `layout_stage_needed is False` and (b) switched layout authority with a remaining `.agents/plans/pending/` record yielding `layout_stage_needed is True`, alongside existing corpus discovery assertions in `tests/test_m0001_preflight.py` and `tests/test_m0001_any_repo.py`.
  - Observed evidence:
    - `python3 -m pytest tests/test_m0001_layout_stage.py tests/test_m0001_preflight.py tests/test_m0001_any_repo.py` (exit 0): `26 passed in 3.94s` (0 unlisted slow tests).
    - `python3 -m pytest -v tests/test_m0001_layout_stage.py -k "switched_authority or installer_backups"` (exit 0): `2 passed in 2.33s`, verifying `test_discover_switched_authority_non_record_agents_assets_vs_remaining_records` (`layout_stage_needed is False` for switched receipt/completed transaction with `.agents/{skills,README.md,AGENTS.md,workflows,docs/README.md}` and fail-closed `True` for corrupt/non-dict/`legacy` receipt or remaining `.agents/plans/pending/` record).
    - `python3 -m pytest -v tests/test_m0001_preflight.py -k "rebased_finalized or discover_across_five"` (exit 0): `2 passed in 2.29s` (existing `test_discover_across_five_corpus_shapes` passes).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output showing the new `.agent-workflows-installer-backups/` tests in `tests/test_m0001_layout_stage.py` and all tests in `tests/test_awphysical_tools.py` and `tests/test_layout_migration.py` pass, proving `agent_workflows/layout_inventory.py::inventory` returns `valid is True` while `agent_workflows/layout_inventory.py::build_migration_map`, `tools/migrations/layout_migration.py::MigrationManager.plan_embedded_stage_one`, and `tools/migrations/layout_migration.py::MigrationManager.project_stage_one_to_scratch` plan and copy zero installer-backup files into `.aw/state/`.
  - Observed evidence:
    - `python3 -m pytest tests/test_m0001_layout_stage.py tests/test_awphysical_tools.py tests/test_layout_migration.py` (exit 0): `104 passed in 3.66s` (2 deselected by default `slow`/`livecorpus` marker filter; 0 unlisted slow tests).
    - `test_installer_backups_excluded_from_map_stage_one_and_scratch_while_agents_state_preserved` in `tests/test_m0001_layout_stage.py` passes, verifying `inventory(...)["valid"] is True` with `disposition == "skip"`, zero `installer-backups` entries in `build_migration_map`, `plan_embedded_stage_one`, and `project_stage_one_to_scratch` (including defensive skip on synthetic injected mapping), and preserved `.agents/state/` -> `state/durable/` mapping.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output showing all new and existing tests in `tests/test_m0001_preflight.py` pass, covering: (a) clean rebased/re-committed lane whose plan is committed in `plans/executed/` on `main` clearing preflight and appearing in `finalized_lanes`, (b) clean patch-ID-equivalent cherry-picked lane clearing preflight, (c) mixed executed-plus-pending lane refusing with `LANES` and `landed=false`, (d) executed lane with dirty uncommitted `plans/` edits refusing with `LANES` and `uncommitted`, (e) genuinely unmerged non-finalized lane refusing with `LANES`, and (f) detached lane refusing with `LANES` and `landed=unknown`.
  - Observed evidence:
    - `python3 -m pytest tests/test_m0001_preflight.py` (exit 0): `12 passed in 2.38s` (0 unlisted slow tests).
    - `test_preflight_linked_lane_clears_rebased_finalized_and_patch_id_and_refuses_unsafe` verifies all six cases (a)-(f): clean rebased finalized lane (`pl0001`, `57bad-cow21`, legacy in-file `lg0001`) clears preflight with `warnings == []` and records `finalized_lanes`; clean patch-ID-equivalent cherry-picked lane clears preflight with `warnings == []`; mixed executed-plus-pending lane refuses with `LANES` and `landed=false`; executed lane with dirty `plans/` edits refuses with `LANES` and `uncommitted`; genuinely unmerged lane refuses with `LANES` and `landed=false`; detached lane refuses with `LANES` and `landed=unknown`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the full `python3 -m pytest` pass summary (exit code `0`, pass/skip counts) and `git diff --stat` confirming modified files against the declared `Scope-Paths`.
  - Observed evidence:
    - `aw test 57bad-cow21 -- python3 -m pytest tests/test_migrate_cli.py tests/test_m0001_layout_stage.py tests/test_m0001_preflight.py tests/test_awphysical_tools.py tests/test_layout_migration.py tests/test_migrate_layout_cli.py tests/test_m0001_any_repo.py`: `aw test: recorded evidence for 57bad-cow21 (exit 0, PASS) bound to tree 593a6ef7b901`.
    - `aw suite` (full core repository pytest suite, exit 0) and `aw test 57bad-cow21 -- aw suite` (exit 0, PASS bound to tree `593a6ef7b901`): `4452 passed, 1 skipped, 11 warnings in 88.60s (0:01:28)` (0 unlisted slow tests).
    - `git diff --stat` (exact 8/8 match with declared `Scope-Paths`):
      `agent_workflows/cli.py | 19 ++-`
      `agent_workflows/layout_inventory.py | 10 +-`
      `tests/test_m0001_layout_stage.py | 228 +++++++++++++++++++++++++++++++++++`
      `tests/test_m0001_preflight.py | 197 ++++++++++++++++++++++++++++++`
      `tests/test_migrate_cli.py | 123 +++++++++++++++++++`
      `tools/migrations/layout_migration.py | 14 ++-`
      `tools/migrations/m0001_discover.py | 102 +++++++++++++++-`
      `tools/migrations/m0001_preflight.py | 129 +++++++++++++++++++-`
      `8 files changed, 809 insertions(+), 13 deletions(-)`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval and open questions:** Do not execute this plan until it is `reviewed` and `approved` (or `auto-approved`). All blocking open questions must be resolved before execution starts (none remain open).
2. **Scope fence:** `Scope-Paths` declares the expected file set (`agent_workflows/cli.py`, `agent_workflows/layout_inventory.py`, `tools/migrations/layout_migration.py`, `tools/migrations/m0001_discover.py`, `tools/migrations/m0001_preflight.py`, `tests/test_migrate_cli.py`, `tests/test_m0001_layout_stage.py`, `tests/test_m0001_preflight.py`). Do not stop over a scope question: if execution genuinely requires an out-of-scope edit or leaves a declared path unmodified, justify each path via `--scope-reason` or `--scope-ack` at finalization.
3. **Verification honesty:** Every `Observed evidence:` field MUST contain verbatim pasted command output from real execution in this lane (never paraphrased claims or unrun test results), recorded through `aw test 57bad-cow21 -- <cmd>` where applicable. Every test must assert observable behavior and outcomes (never `inspect`, `ast`, or source-code scanning).
4. **Commits and push:** Commit only your own modified paths through `aw commit 57bad-cow21 -- <paths>`. Never revert, stage, or commit another party's uncommitted changes, and never push without explicit human instruction.
5. **Lifecycle transition:** All `E-*` items must be `performed` and all `V-*` items must be `pass` before finalization. Never hand-run `git mv` into `executed/`. Under an autonomous runner (`aw oc run`, `aw agy run`, `aw codex run`, `aw kiro run` with `self_finalize`), leave `aw ipd begin` and the final `aw ipd finalize 57bad-cow21` transition to the driver; only a standalone/manual executor runs `aw ipd begin 57bad-cow21 --actor <actor>` before editing and `aw ipd finalize 57bad-cow21 --actor <actor> -m "<message>" --apply` after all validation passes.

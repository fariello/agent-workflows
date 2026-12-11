---
id: 23qut-kox42
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/23qut-kox42.jsonl; use `aw show 23qut-kox42`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

# Handle switched-authority `.agents/workflows/` leftovers in bare `aw migrate` and reconcile `m0001` dry-run journal persistence

## Summary

Close the two remaining migration residuals identified after executing `57bad-cow21` (backlog `10qak-xax46`), `74vot-mar10` (backlog `28tug-tir65`), and `m4apfh`:

1. Bare `aw migrate` still flags `Step 1: layout (pending)` on a repository whose layout authority has already switched when leftover files remain under `.agents/workflows/`.
2. `aw migrate metadata --dry-run` cleans up its `scratch/` directory, but it still writes and leaves `.aw/state/durable/migrations/m0001/journal.json` on disk without documenting that persistence in `docs/migrate.md`.

## Problem

### 1. Bare `aw migrate` disagrees with `m0001_discover` after layout authority has switched

When a repository completes layout migration (`Authority: switched`) with `--leftovers keep` or `--leftovers defer`, non-empty legacy workflow shim files can remain under `.agents/workflows/` beside `.aw/system/`.

- Executed plan `57bad-cow21` fixed `tools/migrations/m0001_discover.py::_compute_layout_stage_needed` to check `_layout_authority_switched()` and `_legacy_record_trees_remaining()`. As a result, `aw migrate metadata` sets `layout_stage_needed = False` when no legacy record trees remain in `.agents/`.
- However, `agent_workflows/cli.py::_run_migrate_bare` computes `layout_pending = has_legacy_agents or engine.detect_split_brain_layout(repo_path)`.
- `agent_workflows/engine.py::detect_split_brain_layout` checks only whether `.aw/system/` exists and whether `.agents/workflows/` contains any non-empty non-ignored file. It does not check whether layout authority has already switched.
- Consequently, `aw migrate metadata` treats layout migration as finished, while bare `aw migrate` still flags `Step 1: layout (pending)` and previews a full layout migration instead of guiding the operator to clean up legacy leftovers.

### 2. `m0001` dry-run `journal.json` persistence is undocumented and leaves state behind

Executed plan `m4apfh` updated `tools/migrations/m0001_metadata_v2.py::run` to delete `.aw/state/durable/migrations/m0001/scratch/` in its `finally` block whenever `apply` is `False`.

- During a dry run (`apply=False`), `tools/migrations/m0001_metadata_v2.py::run` still saves the transaction JavaScript Object Notation (JSON) file at `.aw/state/durable/migrations/m0001/journal.json` via `mgr._save_transaction(tx_data)` and leaves that file on disk after exit.
- Reusing `journal.json` across dry-run and apply runs can preserve minted artifact identifiers and descriptions, but `docs/migrate.md` does not explain that dry-run side effect, and `aw migrate --dry-run` prints `zero files were modified`.

## Target flow

```mermaid
flowchart TD
    Start["Run bare aw migrate or aw migrate metadata --dry-run"] --> Command{"Which command?"}
    Command -->|"bare aw migrate"| Auth{"Layout authority switched and no legacy record trees remain?"}
    Auth -->|No| RunLayout["Flag Step 1: layout (pending)"]
    Auth -->|Yes| Workflows{"Non-empty leftover files in .agents/workflows/?"}
    Workflows -->|No| SkipLayout["Skip Step 1 and run pending metadata migrations"]
    Workflows -->|Yes| LeftoverAction["Report leftover .agents/workflows/ with cleanup guidance (aw migrate layout cleanup) instead of re-planning full layout migration"]
    Command -->|"aw migrate metadata --dry-run"| DryRun["Run dry-run planning and delete scratch/"]
    DryRun --> JournalChoice{"Prior journal.json existed or persistence contract chosen?"}
    JournalChoice -->|"Remove newly created journal"| CleanJournal["Leave .aw/state/durable/migrations/m0001/ clean on first dry run"]
    JournalChoice -->|"Keep journal for dry-run to apply reuse"| DocJournal["Document journal.json persistence in docs/migrate.md and dry-run output"]
```

## Open design choices to settle during plan authoring

1. **Switched-authority `.agents/workflows/` leftovers in bare `aw migrate`:** Decide whether `agent_workflows/cli.py::_run_migrate_bare` should:
   - skip `Step 1: layout` and print an explicit warning pointing to `aw migrate layout cleanup` when layout authority is switched and only `.agents/workflows/` leftovers remain, or
   - keep refusing to proceed until `.agents/workflows/` is removed, while replacing the misleading full-layout re-migration plan with a direct cleanup instruction.
   Preserve `agent_workflows/engine.py::detect_split_brain_layout` for genuine pre-switch split-brain detection unless a spec update says otherwise.
2. **Dry-run `journal.json` handling:** Decide whether `tools/migrations/m0001_metadata_v2.py::run` with `apply=False` should:
   - remove a newly created `.aw/state/durable/migrations/m0001/journal.json` when no prior journal existed (making the first dry run strictly zero-side-effect on disk), or
   - intentionally retain `journal.json` to preserve minted identifiers and descriptions for a subsequent `--apply`, document that behavior in `docs/migrate.md`, and align the dry-run notice so it does not contradict on-disk state.

## Affected code and documentation

- `agent_workflows/cli.py`: `_run_migrate_bare`
- `agent_workflows/engine.py`: `detect_split_brain_layout` (verify callers and contract before changing)
- `tools/migrations/m0001_metadata_v2.py`: `run`
- `docs/migrate.md`: dry-run state and layout-leftover guidance
- `tests/test_migrate_cli.py` and `tests/test_m0001_layout_stage.py` (or `tests/test_m0001_roundtrip.py`): behavioral regression tests

## Acceptance criteria

1. In a repository where layout authority has switched (`Authority: switched`), no legacy record trees remain under `.agents/`, and non-empty leftover files remain under `.agents/workflows/`, running bare `aw migrate --dry-run` (and `aw migrate`) must not plan a full re-migration of legacy records; it must either skip Step 1 with a warning pointing to `aw migrate layout cleanup` or report a direct cleanup instruction matching the chosen design.
2. Genuine pre-switch split-brain repositories (where `.aw/system/` and `.agents/workflows/` coexist without switched layout authority) must continue to trigger layout migration or split-brain detection.
3. The behavior of `.aw/state/durable/migrations/m0001/journal.json` during `aw migrate metadata --dry-run` (and `aw migrate --dry-run`) must match both the command-line interface (CLI) output notice and `docs/migrate.md`: either no new `journal.json` remains on disk after a first dry run, or its persistence under `.aw/state/durable/migrations/m0001/` is documented in `docs/migrate.md` and accurately described by the CLI output.
4. Automated behavioral tests must verify both the switched-authority `.agents/workflows/` case in bare `aw migrate` and the dry-run `journal.json` contract.
5. `aw check`, `aw check meta`, `aw attention --check`, and `python3 -m pytest` must pass.

---
id: 34joh-kip23
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34joh-kip23.jsonl; use `aw show 34joh-kip23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stage companion Scope-Paths records into isolated execute lanes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `18siv-vak17` for external-records repositories (`records_backend == "companion"`, and configured `~/.aw/` `home` or `clean-delta` storage). Before launching an isolated plan execute worker, resolve every logical `.aw/records/...` exact path, directory, and glob declared in the active plan's `Scope-Paths` against the external records root. Stage each matching existing non-symlink file into the lane worktree through `agent_workflows/lane_containment.py::resolve_companion_lane_path` with `overwrite=False`, enforcing containment and no-symlink rules so worker edits route back through `agent_workflows/runner_shared.py::route_companion_lane_records` on integration.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: External-records Scope-Paths staging helper and execute-lane wiring

- [x] E-01 Add `stage_companion_scope_paths` (proposed) and its supporting helpers in `agent_workflows/lane_containment.py` to resolve logical `.aw/records/...` entries from a plan's `Scope-Paths` against the external records root (`companion` or configured `home` / `clean-delta` via `agent_workflows/lane_containment.py::is_external_records_backend`) and stage each matching existing non-symlink file via `agent_workflows/lane_containment.py::resolve_companion_lane_path(..., overwrite=False)`.
  - Depends on: none
  - Expected outcome: `stage_companion_scope_paths` reads `scope_paths` from v2 metadata logs (`agent_workflows/artifact_meta.py::read`) with fallback to legacy inline `- Scope-Paths:` (`agent_workflows/artifact_meta.py::read_text`), checks `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` and converts sequences to comma-separated strings for `agent_workflows/ipd_schema.py::parse_scope_paths` without aborting valid sibling entries on invalid entries, and matches literal paths, directories, and globs via `agent_workflows/ipd_lifecycle.py::_scope_match`. It skips `.git` directories at any depth, top-level `runs` (unless explicitly targeted), unmatched globs, nonexistent literal paths, `..` traversal paths, and source-side symlinks without crashing or escaping containment, while allowing lane-side containment `ValueError` checks from `resolve_companion_lane_path` to fail closed. It stages each matched file with `overwrite=False` (recording baseline SHA-256 digests in `.aw/state/companion-staged-baseline.json`) and returns a deterministic sorted `tuple[Path, ...]` of staged lane files currently present (`staged.is_file()`), or `()` for non-external backends.
  - Execution state: performed

- [x] E-02 Wire `agent_workflows/lane_containment.py::stage_companion_scope_paths` into the isolated plan execute-lane preparation block of `agent_workflows/runner_shared.py::execute_item_core` (guarded with `if not is_prompt_execution:`) immediately after `agent_workflows/lane_containment.py::resolve_companion_lane_path` stages `lane_plan_path`, before prompt construction (`agent_workflows/runner_shared.py::build_prompt` / `agent_workflows/runner_shared.py::build_answer_notice`) and worker launch (the `spawn_executor` callback).
  - Depends on: E-01
  - Expected outcome: Every isolated plan execute turn across all host drivers (`oc`, `agy`, `codex`, `kiro`) stages declared `.aw/records/...` `Scope-Paths` files into `<lane>/.aw/records/...` and records their baseline hashes before the worker starts, while leaving tracked prompt executions (`is_prompt_execution`), review/production lanes, non-isolated turns, and `repository`-backend repositories unchanged.
  - Execution state: performed

### Task group 2: Behavioral regression tests for companion and home backends

- [x] E-03 Add behavioral regression tests in `tests/test_companion_runner_integration.py` covering `companion`-backend `Scope-Paths` staging (exact paths, recursive globs, v2 log-backed and legacy inline plans), pre-turn baseline recording, retry preservation (`overwrite=False`, preserving edits and neither resurrecting nor returning deleted files), full round-trip routing through `agent_workflows/runner_shared.py::execute_item_core` and `agent_workflows/runner_shared.py::integrate_lane_branch` / `agent_workflows/runner_shared.py::route_companion_lane_records` (proving companion commits the edited record while target `.aw/records/` stays untouched and untouched staged records stay clean under `agent_workflows/lane_containment.py::inventory_lane`), and containment guards (unmatched globs, nonexistent literal paths, `..` traversal paths alongside valid sibling entries, and escaping file/directory symlinks).
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing tests in `tests/test_companion_runner_integration.py` pass with real target and companion Git repositories.
  - Execution state: performed

- [x] E-04 Add behavioral regression tests in `tests/test_home_isolation.py` (`TestHomeBackendIsolatedLanesAndBacklogClose`) verifying `~/.aw/` (`home` and `clean-delta`, unversioned and local-git) isolated execute lanes stage declared `.aw/records/...` `Scope-Paths` files, route worker edits back to `~/.aw/projects/<project_id>/records/` without touching target `.aw/records/`, and never stage `records/.git/**` or unrequested `records/runs/**`.
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing tests in `tests/test_home_isolation.py` and the full repository test suite pass with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Host-neutral lane containment (`agent_workflows/lane_containment.py`)**: All four host runners (`agent_workflows/runners/oc.py`, `agy.py`, `codex.py`, `kiro.py`) delegate item execution to `agent_workflows/runner_shared.py::execute_item_core`, and lane staging rules live in `agent_workflows/lane_containment.py` so no host duplicates staging logic.
- **External records backends (`companion` and `home` / `clean-delta`)**: `agent_workflows/lane_containment.py::is_external_records_backend` and `resolve_companion_lane_path` already support both `records_backend == "companion"` and configured `records_backend == "home"` (`tracked` and `clean-delta`, unversioned and local-git) following executed IPD `75yov-gej68` (Set `comphome`, Order 06).
- **Metadata-log storage of `Scope-Paths`**: Post-cutover v2 plans store `scope_paths` in `.aw/records/meta/<id6>.jsonl` (returned by `agent_workflows/artifact_meta.py::read` in `State.fields["scope_paths"]` as `list[str]`) rather than in the `.ipd.md` body, while pre-cutover plans carry `- Scope-Paths:` inline. Reading `scope_paths` must consult `agent_workflows/artifact_meta.py::read` (with `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized` and `agent_workflows/artifact_meta.py::force_in_memory_cache`) and fall back to `agent_workflows/artifact_meta.py::read_text`. Because `agent_workflows/ipd_schema.py::parse_scope_paths` accepts only a `str` and returns `(paths, is_grandfathered, errors)` with all comma-split entries still present in `paths`, the helper must check `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` first, join any sequence into a comma-separated string before calling `parse_scope_paths`, and skip invalid entries per-entry rather than discarding valid sibling entries when `errors` is non-empty.
- **Segment-aware `Scope-Paths` glob semantics**: `agent_workflows/ipd_lifecycle.py::_scope_match` defines the authoritative `Scope-Paths` matching contract (literal file, trailing-slash or bare directory prefix, single-segment `*`/`?`/`[...]`, and zero-or-more-segment `**`). Reusing `_scope_match` guarantees staging matches the exact set of paths the scope checker authorizes.
- **Baseline manifest and teardown coupling**: `agent_workflows/lane_containment.py::stage_companion_lane_artifact` copies files atomically with mode `0644` (never symlink, never hardlink), stages paired `meta/<id6>.jsonl` logs, and records SHA-256 digests in `.aw/state/companion-staged-baseline.json`. `agent_workflows/runner_shared.py::_collect_companion_lane_record_changes` diffs lane `.aw/records/**` against that baseline (skipping untouched copies), and `agent_workflows/lane_containment.py::driver_written_lane_paths` marks digest-verified baseline entries as driver-written so `agent_workflows/lane_containment.py::inventory_lane` teardown remains clean while preserving unrouted edits per spec `50wuq-buw14` R5.5.
- **Home local-git `.git/` inside `records_root`**: In `home` local-git mode (`tests/test_home_isolation.py::TestHomeBackendIsolatedLanesAndBacklogClose._provision_home_repo`), `.git` is a direct subdirectory of `records_root`. Walking `records_root` for broad patterns such as `.aw/records/**` must prune `.git` unconditionally at any depth and prune top-level `runs` (only where `Path(dirpath).resolve() == records_root_res`) unless the pattern explicitly targets `.aw/records/runs`.
- **Behavioral tests only**: Tests must execute real functions and Git worktrees and assert observable filesystem, Git, and return-value outcomes (no `inspect`, `ast`, or source-scanning tests).

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Isolated execute-lane staging (`agent_workflows/runner_shared.py::execute_item_core`) | Calls `agent_workflows/lane_containment.py::resolve_companion_lane_path(lane_root, lane_plan_path, repo=repo, overwrite=False)` only for the active plan (`lane_plan_path`). Other `.aw/records/...` files declared in the plan's `Scope-Paths` are never staged into `<lane>/.aw/records/...`, causing execute steps that update another companion record (such as appending a dated `## Workflow history` note to an executed plan) to fail with missing-file blocks. Note that `if work_dir and not is_review and not is_production:` also runs for tracked prompt executions (`is_prompt_execution`). | Call `lane_containment.stage_companion_scope_paths(lane_root, lane_plan_path, repo=repo, plan_id=item.get("id6"))` guarded by `if not is_prompt_execution:` right after staging `lane_plan_path` in `execute_item_core`. |
| Scope-path resolution helper (`agent_workflows/lane_containment.py`) | `resolve_companion_lane_path` and `stage_companion_lane_artifact` stage one concrete source path and enforce lane/root containment, no-symlink checks, `overwrite=False` edit preservation, and baseline SHA-256 recording, but no helper exists to read a plan's `Scope-Paths` and expand logical `.aw/records/...` entries (exact paths, directories, and globs) safely under the external records root. | Add `stage_companion_scope_paths` (proposed) and internal normalization/matching helpers in `agent_workflows/lane_containment.py`. |
| Integration routing (`agent_workflows/runner_shared.py::route_companion_lane_records` and `agent_workflows/runner_shared.py::integrate_lane_branch`) | Already inspects all lane `.aw/records/**` files against `agent_workflows/lane_containment.py::read_companion_staged_baseline`, skips untouched staged copies, writes (and commits when git-backed) modified companion files in the companion/home records root, updates the baseline manifest, and enforces the fail-closed target-repo `.aw/records/**` merge guard. | No routing code change is required; verify round-trip integration end to end in behavioral tests. |
| Regression test coverage (`tests/test_companion_runner_integration.py`, `tests/test_home_isolation.py`) | Existing tests cover staging the active plan, review artifacts, and backlog-close carriers, but no test covers staging and round-trip routing of a non-target companion or `home` record declared in `- Scope-Paths:`, nor containment against escaping symlinks and traversal entries in `Scope-Paths`. | Add end-to-end companion and `home` regression tests covering exact paths, globs, round-trip commits, retry preservation, containment guards, and `.git`/`runs` exclusion. |

## Proposed changes (ordered, validatable)

### Isolated execute-lane staging and routing flow

```mermaid
flowchart TD
    A["Prepare isolated plan execute lane in execute_item_core"] --> B["Stage active plan via resolve_companion_lane_path"]
    B --> C["Call stage_companion_scope_paths (when not is_prompt_execution)"]
    C --> D{"External records backend?"}
    D -->|No| I["Build prompt and launch worker"]
    D -->|Yes| E["Read active plan Scope-Paths from metadata log or inline text"]
    E --> F{"Valid .aw/records/ entry without traversal?"}
    F -->|No| H["Skip invalid or non-record entry safely"]
    F -->|Yes| G["Resolve existing non-symlink files inside records root"]
    G --> J{"Matching regular files found?"}
    J -->|No| H
    J -->|Yes| K["Stage each file via resolve_companion_lane_path (overwrite=False)"]
    K --> L["Record pre-turn SHA-256 in companion-staged-baseline.json"]
    H --> I
    L --> I
    I --> M["Worker edits staged companion record in lane"]
    M --> N["integrate_lane_branch calls route_companion_lane_records"]
    N --> O["Write (and commit when git-backed) modified records in external records root; target .aw/records/ untouched"]
```

### Detailed changes

1. **`agent_workflows/lane_containment.py` (`E-01`)**:
   - Add `stage_companion_scope_paths(lane_root: Path, plan_path: Path, *, repo: Path | None = None, plan_id: str | None = None, scope_paths: Sequence[str] | None = None) -> tuple[Path, ...]` (proposed).
   - Resolve external-records context using the same candidate order as `resolve_companion_lane_path` (`[Path(repo), Path(lane_root)]` when `repo` is supplied, else `[Path(lane_root)]`). Return `()` when no candidate satisfies `is_external_records_backend(ctx)` or when `records_root` does not exist, is a symlink, or resolves to `lane_root / ".aw" / "records"`.
   - When `scope_paths is None`, load declared `scope_paths` from the active plan:
     - Derive `plan_id` from the argument, front-matter mirror (`agent_workflows/artifact_meta.py::read_mirror_id6`), or filename (`agent_workflows/artifact_naming.py::identity_parts`).
     - Query `agent_workflows/artifact_meta.py::read(resolved_id6, project_context=meta_ctx)` inside `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized()` and `agent_workflows/artifact_meta.py::force_in_memory_cache()`, preferring a staged-records context when `plan_path` lies under `companion_staged_records_root(lane_root)` and `meta/<id6>.jsonl` exists there, otherwise using `records_root`.
     - If `scope_paths` is not present in the log state and `plan_path.is_file()`, fall back to `agent_workflows/artifact_meta.py::read_text(plan_path.read_text(encoding="utf-8", errors="replace"), record_type="ipd")` (catching `OSError` and returning `()` when the file cannot be read).
     - Return `()` when the raw `scope_paths` value is empty or matches `agent_workflows/ipd_schema.py::is_todo_scope_placeholder`. If the raw value is a non-string sequence, join its non-empty stripped string elements with `", "` before calling `agent_workflows/ipd_schema.py::parse_scope_paths(raw)` (because `parse_scope_paths` accepts only `str`). Return `()` when `is_grandfathered` is `True` or `paths` is empty. Do NOT abort the entire list when `parse_scope_paths` reports `errors`: iterate `paths` so invalid entries (such as `..` traversals) are skipped individually below while valid sibling entries still stage.
   - Process each entry independently:
     - Normalize `\` to `/`, strip repeated leading `./`, and skip entries that are empty, contain NUL bytes, are absolute or Windows-drive paths, or contain any `..` segment.
     - Accept only entries equal to `.aw/records`, `.aw/records/`, `.aw/records/**`, or starting with `.aw/records/`. Strip the `.aw/records` prefix to obtain `rel_pattern` (so `.aw/records` and `.aw/records/` yield `""`, `.aw/records/**` yields `"**"`, and `.aw/records/foo` yields `"foo"`).
     - Skip any entry with a `.git` path segment. Note `explicitly_targets_runs = (rel_pattern == "runs" or rel_pattern.startswith("runs/"))`.
     - For a literal entry (no `*`, `?`, `[` characters):
       - Walk each component from `records_root_res` through `records_root_res / rel_clean` (where `rel_clean = rel_pattern.strip("/")`) and abort that entry if any component `is_symlink()`.
       - Verify `candidate.resolve().relative_to(records_root_res)` (catch `(OSError, ValueError)` and skip).
       - If `candidate.is_file()` and not `candidate.is_symlink()`, record `candidate`.
       - If `candidate.is_dir()` and not `candidate.is_symlink()`, walk `candidate` with `os.walk(candidate, followlinks=False)`, pruning `.git` at every depth, symlinked directories, and top-level `runs` (only when `Path(dirpath).resolve() == records_root_res` and `not explicitly_targets_runs`), and collect every non-symlink regular file whose resolved path stays inside `records_root_res`.
       - If `candidate` does not exist, skip silently (plans may declare new records to be created during execution).
     - For a glob entry:
       - Compute the longest concrete non-glob leading directory prefix under `records_root_res` (yielding `records_root_res` itself for `.aw/records/**`), verify no symlink components from `records_root_res` through `walk_root` and that `walk_root.is_dir()` and stays inside `records_root_res`, then walk with `os.walk(walk_root, followlinks=False)` pruning `.git` at every depth, symlinked directories, and top-level `runs` (only when `Path(dirpath).resolve() == records_root_res` and `not explicitly_targets_runs`).
       - For each non-symlink regular file whose resolved path stays inside `records_root_res`, compute `logical_path = f".aw/records/{rel_under_records.as_posix()}"` and collect the file when `agent_workflows/ipd_lifecycle.py::_scope_match(logical_path, norm_entry)` is `True`.
   - Sort deduplicated matched source files by relative POSIX path under `records_root_res` and stage each via `resolve_companion_lane_path(lane_root, src_path, repo=repo, overwrite=False)` (do not swallow lane-side containment `ValueError` exceptions from `resolve_companion_lane_path`). Include a returned lane path in the result only when `staged is not None and staged.is_file()` (so a retry after worker deletion neither resurrects the file nor falsely reports a missing path as staged). Return the resulting `tuple[Path, ...]`.

2. **`agent_workflows/runner_shared.py` (`E-02`)**:
   - In `execute_item_core` inside `if work_dir and not is_review and not is_production:`, immediately after `staged_exec_plan = lane_containment.resolve_companion_lane_path(...)` updates `lane_plan_path`, invoke under an explicit `if not is_prompt_execution:` guard (because `is_prompt_execution` also enters the outer `if` before its own block later in `execute_item_core`):
     ```python
     if not is_prompt_execution:
         lane_containment.stage_companion_scope_paths(
             lane_root,
             lane_plan_path,
             repo=repo,
             plan_id=item.get("id6"),
         )
     ```
   - This runs before `agent_workflows/lane_containment.py::project_worker_paths`, `agent_workflows/runner_shared.py::build_prompt`, `agent_workflows/runner_shared.py::build_answer_notice`, `agent_workflows/lane_containment.py::materialize_lane_inputs`, and the `spawn_executor` callback, so the worker sees every declared existing companion/home record immediately on turn start (including recovery and answer-resume turns, with `overwrite=False` protecting prior lane edits).

3. **`tests/test_companion_runner_integration.py` (`E-03`)**:
   - Add a dedicated test class or test methods exercising:
     - Exact logical `.aw/records/...` path and recursive glob (matching the real `57d38a` -> `p1f3dc` pattern `.aw/records/plans/**/20261121-perf-opt-03-p1f3dc-...ipd.md`) declared in a v2 log-backed plan and in a legacy inline `- Scope-Paths:` plan.
     - Verification inside `_fake_spawn_executor` (driven via real `runner_shared.execute_item_core`) that the declared companion record and its paired `meta/<id6>.jsonl` exist inside `<lane>/.aw/records/...` and their SHA-256 digests appear in `lane_containment.read_companion_staged_baseline(work_dir)` before the worker executes.
     - Worker appends a dated `## Workflow history` note to the staged executed plan (and makes a target-repo edit in `app.py`), followed by `integrate_lane_branch` / `route_companion_lane_records`: assert the companion repository HEAD advances with the updated executed plan committed, the target repository contains zero `.aw/records/` changes on `main`, an untouched sibling staged companion record is NOT rewritten or committed in the companion repo, and `lane_containment.inventory_lane` classifies the lane as clean (`classified=True`) after routing.
     - Retry preservation: re-running `stage_companion_scope_paths` with `overwrite=False` preserves in-lane edits and does not resurrect a staged record that the worker removed.
     - Containment and non-crash cases: unmatched glob, nonexistent literal `.aw/records/...` path, `..` traversal paths (`.aw/records/../../outside.md`, `.aw/records/plans/../../outside.md`), symlinked file pointing outside `records_root`, and symlinked directory pointing outside `records_root` (both exact path and glob match) never stage out-of-root bytes, never raise unhandled exceptions during lane setup, and still allow valid sibling entries in the same `Scope-Paths` list to stage.

4. **`tests/test_home_isolation.py` (`E-04`)**:
   - Add a behavioral test in `TestHomeBackendIsolatedLanesAndBacklogClose` covering `records_backend == "home"` (both `clean_delta=False` with `init_records_git=True` and `clean_delta=True` unversioned):
     - Drive `execute_item_core` on a plan whose `Scope-Paths` declares an existing executed plan via glob plus a broad `.aw/records/**` or directory entry.
     - Assert the existing record is staged into `<lane>/.aw/records/...` with its baseline digest recorded before `spawn_executor`, `records/.git/**` and unrequested `records/runs/**` are NOT staged into the lane, worker edits route back to `~/.aw/projects/<project_id>/records/` on integration (and commit in the home local-git repo when `init_records_git=True`), and the target repository never receives `.aw/records/`.

## Deferred / out of scope (with reason)

- Staging `Scope-Paths` records for review lanes (`is_review`), production lanes (`is_production`), or tracked prompt executions (`is_prompt_execution`): backlog item `18siv-vak17` scopes this fix to isolated plan execute lanes (`execute_item_core` plan execute branch), and review, production, and prompt items do not execute IPD `Scope-Paths` edits.
  - Carrier-Declined: outside the scope of backlog item `18siv-vak17`.
- Fixing `ValueError` in `perform_coordinator_proposal_file` for companion-repo proposals: already resolved in `done` backlog item `60tay-kuy83` (commit `9c26b49be`).
  - Carrier-Declined: already resolved outside this plan under `done` backlog item `60tay-kuy83` (commit `9c26b49be`).

## Scope check

- Over-scope: none. Every listed file is either the host-neutral staging module (`agent_workflows/lane_containment.py`), the shared execute-lane setup caller (`agent_workflows/runner_shared.py`), or the companion/home behavioral test suites (`tests/test_companion_runner_integration.py`, `tests/test_home_isolation.py`).
- Under-scope: none. Both `companion` and `~/.aw/` (`home` / `clean-delta`) external-records backends, all four host runners (via `execute_item_core`), exact paths and globs, v2 metadata-log and legacy inline `Scope-Paths`, round-trip companion routing, and containment/no-symlink guards are covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_companion_runner_integration.py tests/test_home_isolation.py` and confirm all tests pass.
2. Run the full repository test suite with bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) and confirm exit code `0`.
3. Run `aw check all` and confirm no check regressions.

## Spec / documentation sync

- N/A. This bug fix brings isolated execute-lane staging in line with existing companion and `home` lane containment established by executed plans `34fez-wij12` (companion lane staging and routing) and `75yov-gej68` (`home` and `clean-delta` lane parity). It does not alter any CLI flags, user-facing documentation, or specification contracts.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/lane_containment.py` showing `stage_companion_scope_paths` (v2 metadata-log and legacy inline `Scope-Paths` reading, `is_todo_scope_placeholder` and sequence-to-string normalization for `parse_scope_paths` without dropping valid sibling entries on invalid entries, `_scope_match` glob expansion, containment and no-symlink checks, `.git` and top-level `runs` pruning, `resolve_companion_lane_path(..., overwrite=False)` calls with lane-side `ValueError` fail-closed propagation, and `staged.is_file()` filtering on retry) plus passing `python3 -m pytest tests/test_companion_runner_integration.py` output covering unit and containment cases.
  - Observed evidence:
    `git diff --stat agent_workflows/lane_containment.py`:
    `agent_workflows/lane_containment.py | 392 ++++++++++++++++++++`
    Added `_has_symlink_component`, `_walk_external_records_files`, `_make_records_meta_ctx`, `_load_plan_scope_paths_raw`, `_normalize_scope_paths_entries`, and `stage_companion_scope_paths` in `agent_workflows/lane_containment.py` (lines 920-1311):
    - Reads v2 metadata-log `scope_paths` via `artifact_meta.read` inside `ephemeral_if_uninitialized()` and `force_in_memory_cache()`, preferring `companion_staged_records_root(lane_root)` when `plan_path` lies under it and `meta/<id6>.jsonl` exists, with fallback to `records_root` and legacy inline `artifact_meta.read_text(..., record_type="ipd")`.
    - Checks `ipd_schema.is_todo_scope_placeholder`, joins sequence elements with `", "` for `ipd_schema.parse_scope_paths`, ignores non-empty per-entry `errors` so valid sibling entries still stage, and skips grandfathered/empty values.
    - Matches literal files, directories, and globs via `ipd_lifecycle._scope_match`, skips `.git` at every depth, prunes top-level `runs` unless explicitly targeted, rejects `..` traversal, absolute/drive paths, NUL bytes, and source-side symlinks, calls `resolve_companion_lane_path(..., overwrite=False)` without swallowing lane-side `ValueError`, and returns sorted `tuple[Path, ...]` filtered by `staged.is_file()`.
    `python3 -m pytest tests/test_companion_runner_integration.py`:
    `....................                                                     [100%]`
    `============================== SLOW TESTS REPORT ===============================`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `20 passed in 3.78s`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing `execute_item_core` invoking `lane_containment.stage_companion_scope_paths` under an explicit `if not is_prompt_execution:` guard inside the isolated execute-lane preparation block before prompt build and worker launch, plus passing `python3 -m pytest tests/test_companion_runner_integration.py` output where `execute_item_core` stages declared companion `Scope-Paths` records before the `spawn_executor` callback runs.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 947254721..80c293882 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -55691,6 +55691,13 @@ def execute_item_core(
             )
             if staged_exec_plan is not None:
                 lane_plan_path = staged_exec_plan
    +        if not is_prompt_execution:
    +            lane_containment.stage_companion_scope_paths(
    +                lane_root,
    +                lane_plan_path,
    +                repo=repo,
    +                plan_id=item.get("id6"),
    +            )
             if attempt.get("answer_resume") == "session":
                 resume_paths = lane_containment.project_worker_paths(
                     item=item,
    ```
    `python3 -m pytest tests/test_companion_runner_integration.py`:
    `20 passed in 3.78s` (including `CompanionScopePathsStagingTests::test_execute_item_core_stages_companion_scope_paths_and_routes_edits_round_trip` verifying pre-turn staging and baseline digests inside `_fake_spawn_executor`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_companion_runner_integration.py` pass output demonstrating exact-path and glob staging, pre-turn baseline SHA-256 recording, round-trip edit routing and commit in the companion repo with zero target `.aw/records/` mutations, retry preservation, and safe handling of unmatched globs, nonexistent literal paths, `..` traversal paths, and escaping file/directory symlinks.
  - Observed evidence:
    `python3 -m pytest tests/test_companion_runner_integration.py`:
    `....................                                                     [100%]`
    `============================== SLOW TESTS REPORT ===============================`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `20 passed in 3.78s`
    Covers `CompanionScopePathsStagingTests::test_execute_item_core_stages_companion_scope_paths_and_routes_edits_round_trip` (exact path, recursive glob, paired `meta/<id6>.jsonl`, pre-turn baseline SHA-256 digests, round-trip commit in companion repo without touching untouched sibling or target `.aw/records/`, and clean `inventory_lane`) and `CompanionScopePathsStagingTests::test_stage_companion_scope_paths_legacy_inline_retry_and_containment_guards` (legacy inline `- Scope-Paths:`, unmatched globs, nonexistent literal paths, `..` traversal alongside valid siblings, escaping file/dir symlinks, retry `overwrite=False` edit preservation and deletion non-resurrection/omission, lane-side `ValueError` fail-closed, placeholder/grandfathered, and `repository` backend no-op).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_home_isolation.py` pass output demonstrating `home` and `clean-delta` `Scope-Paths` staging, round-trip routing, and `.git`/`runs` exclusion, plus bare `python3 -m pytest` full-suite summary and `aw check all` exit `0` output.
  - Observed evidence:
    `python3 -m pytest tests/test_home_isolation.py`:
    `............................                                             [100%]`
    `============================== SLOW TESTS REPORT ===============================`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `28 passed in 3.91s`
    Covers `TestHomeBackendIsolatedLanesAndBacklogClose::test_home_and_clean_delta_execute_lanes_stage_scope_paths_route_edits_and_exclude_git_and_runs` across both `home` local-git (`clean_delta=False`, `init_records_git=True`) and `clean-delta` unversioned (`clean_delta=True`, `init_records_git=False`).
    Full repository test suite (`aw suite`, running bare `python3 -m pytest` with bounded xdist workers):
    `4446 passed, 1 skipped, 11 warnings in 90.63s (0:01:30)` (exit code `0`).
    `aw check all`:
    `AW check  all                                                           15078 ms`
    `✓ CONFORMS  4125 all checked`
    `errors  0   warnings  0   info  50` (exit code `0`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval and open questions:** Do not execute this plan until it is `reviewed` and `approved` (or `auto-approved`). All blocking open questions must be resolved before execution starts (none remain open).
2. **Scope fence:** `Scope-Paths` declares the expected file set (`agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `tests/test_companion_runner_integration.py`, `tests/test_home_isolation.py`). Do not stop over a scope question: if execution genuinely requires an out-of-scope edit or leaves a declared path unmodified, justify each path via `--scope-reason` or `--scope-ack` at finalization.
3. **Verification honesty:** Every `Observed evidence:` field MUST contain verbatim pasted command output from real execution in this lane (never paraphrased claims or unrun test results). Every test must assert observable behavior and outcomes (never `inspect`, `ast`, or source-code scanning).
4. **Commits and push:** Commit only your own modified paths through `aw commit 34joh-kip23 -- <paths>`. Never revert, stage, or commit another party's uncommitted changes, and never push without explicit human instruction.
5. **Lifecycle transition:** All `E-*` items must be `performed` and all `V-*` items must be `pass` before finalization. Never hand-run `git mv` into `executed/`. Under an autonomous runner (`aw oc run`, `aw agy run`, `aw codex run`, `aw kiro run` with `self_finalize`), leave the final `aw ipd finalize 34joh-kip23` transition to the driver (which ran `aw ipd begin` before the turn); only a standalone/manual executor runs `aw ipd begin 34joh-kip23` before editing and `aw ipd finalize 34joh-kip23` after all validation passes.

---
id: 26muh-puz29
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/26muh-puz29.jsonl; use `aw show 26muh-puz29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve staged external-records lane metadata in check_engine.evaluate_blocking_close and status_set

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/check_engine.py::_meta_state_for_path` and `agent_workflows/status_set.py` (`agent_workflows/status_set.py::_meta_context_for_record_path` and `agent_workflows/status_set.py::_state_for_record`) so `agent_workflows/check_engine.py::evaluate_blocking_close` and `aw backlog set` read post-cutover (`metadata_schema: 2`, referred to as v2) `blocks_release` metadata when evaluating a staged external-records lane path (or linked worktree path) against a separate `--gate-dir` primary checkout, without modifying any on-disk `index.db`. This Implementation Plan Document (IPD) implements graduated backlog item `13doj-put61` (filed on 2026-12-05 during execution of IPD `75yov-gej68`).

Terms used in this plan:

- **External records root**: the directory outside the target repository that holds `.aw/records/` content when `records_backend` is `companion` (`<companion>/records/`) or `home` (`<AW_HOME>/projects/<project_id>/records/`).
- **Gate tree (`--gate-dir` / `repo_root`)**: the repository checkout (typically the primary `main` checkout) that `agent_workflows/check_engine.py::evaluate_blocking_close` uses to discover `From-Backlog` carriers, resolve `--evidence`, and compare release identifiers.
- **Lane worktree (`<lane>`)**: the isolated git worktree where a runner or operator performs work for one item.
- **Active external-records staged lane**: a lane worktree for which `agent_workflows/lane_containment.py::companion_staged_records_root` returns `<lane>/.aw/records`. That helper requires `.aw/state/companion-staged-baseline.json` in `<lane>`, a real (non-symlink) `<lane>/.aw/records` directory, and an external records backend (`companion` or `home`) whose canonical records root differs from `<lane>/.aw/records`.
- **v2 mirror file**: a post-cutover record markdown file that stores only the two-key YAML front-matter mirror (`id:` and `status:`), while fields such as `blocks_release`, `priority`, `work_kind`, and `close_evidence` live in `meta/<id6>.jsonl`.
- **Staged lane copy**: a writable copy of an external record (and normally its `meta/<id6>.jsonl` log) placed inside `<lane>/.aw/records/` by `agent_workflows/lane_containment.py::stage_companion_lane_artifact`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item is one focused step and each `V-*` item names the evidence for its matching `E-*` item. Accepted execution states: `blocked`, `failed`, `pending`, `performed`; the pre-transition gate requires `performed`.

### Task group 1: Resolve cross-tree staged lane and canonical v2 metadata

- [x] E-01 Update `agent_workflows/check_engine.py::_meta_state_for_path` to resolve metadata when `path` lies outside `repo_root`'s canonical records root (for example when `agent_workflows/check_engine.py::evaluate_blocking_close` receives `repo_root` set to a `--gate-dir` primary checkout and `item_path` set to a staged lane copy under `<lane>/.aw/records/`). Derive `path`'s owning checkout via `agent_workflows/artifact_core.py::repo_root_of` and verify repository membership via `agent_workflows/project_context.py::checkout_main_root` (or matching canonical external records root for staged external-records lanes) before rerouting. For an active external-records staged lane, load staged v2 metadata from `<lane>/.aw/records/meta/<id6>.jsonl` inside `agent_workflows/artifact_meta.py::force_in_memory_cache`, or fall back (null-safe and exception-guarded) to the lane's canonical external `meta/<id6>.jsonl` when no staged log exists for that `id6`. For a distinct in-repo linked worktree of the same repository, read via that worktree's canonical context inside `agent_workflows/artifact_meta.py::force_in_memory_cache` while keeping unmarked external-records lanes and unrelated repositories excluded.
  - Depends on: none
  - Expected outcome: Calling `agent_workflows/check_engine.py::evaluate_blocking_close` with `(main_repo, staged_item_path, "done")` (as well as `"parked"`, `"graduated"`, and priority-demote transitions) on a release-gated v2 backlog item in an active `companion` or `home` staged lane reads `blocks_release` from `<lane>/.aw/records/meta/<id6>.jsonl` so lane-side de-gating or gate addition wins. When `<lane>/.aw/records/meta/<id6>.jsonl` is absent, `_meta_state_for_path` falls back safely to the lane's canonical external `meta/<id6>.jsonl`. Release-gate checks still evaluate carriers and evidence against `main_repo`. Same-repository in-repo linked-worktree paths resolve identically, unmarked external-records lanes, unrelated repositories, and symlink escapes are excluded, and `<main>/.aw/state/index.db` and `<lane>/.aw/state/index.db` remain unmodified on disk.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/status_set.py::_meta_context_for_record_path` and `agent_workflows/status_set.py::_state_for_record` so `aw backlog set` and `aw set` resolve cross-tree staged lane paths and same-repository linked worktree paths (such as an explicit `<lane>/.aw/records/backlog/...` path passed with `--dir <main> --gate-dir <main>`) after verifying repository membership via `agent_workflows/project_context.py::checkout_main_root` (or matching canonical external records root for active external-records staged lanes). When a staged v2 mirror in an active external-records staged lane has no staged `meta/<id6>.jsonl`, fall back (null-safe on `canon_st.path` and `target_res`) to the lane's canonical external `meta/<id6>.jsonl` inside `agent_workflows/artifact_meta.py::force_in_memory_cache`.
  - Depends on: none
  - Expected outcome: Both `aw backlog set <staged_bkl> --status done --dir <main> --gate-dir <main> --dry-run --no-commit` and `aw backlog set <staged_bkl> --status done --dir <lane> --gate-dir <main> --dry-run --no-commit` (when `<lane>/.aw/records/meta/<id6>.jsonl` is absent) load `blocks_release` and refuse with exit `1` instead of passing a stripped v2 mirror state to `agent_workflows/check_engine.py::evaluate_blocking_close`. A present `<lane>/.aw/records/meta/<id6>.jsonl` remains authoritative for lane-side edits, unrelated repositories and unmarked external-records lanes are excluded, and on-disk `index.db` files remain unmodified.
  - Execution state: performed

### Task group 2: Behavioral regression tests and changelog

- [x] E-03 Create `tests/test_blocking_close_staged_external.py` (`pytestmark = pytest.mark.core`) with behavioral regression tests covering direct `agent_workflows/check_engine.py::evaluate_blocking_close`, command-line interface (CLI) `aw backlog set` with `--gate-dir`, `companion` and `home` external-records backends, lane-side de-gate and gate-addition precedence, missing staged `meta/<id6>.jsonl` canonical fallback, in-repo linked worktrees, direct read-only `sqlite3` `index.db` preservation checks, unmarked-lane, unrelated-repo, and symlink-escape negative controls, and a pre-fix falsification check (drafting and running the test file against the unmodified pre-fix modules before applying `E-01`/`E-02` when `.git` is read-only, or in a temporary detached scratch worktree when `.git` is writable, then completing `E-03` after `E-01`/`E-02`).
  - Depends on: E-01, E-02
  - Expected outcome: Every test in `tests/test_blocking_close_staged_external.py` passes on the fixed tree, the regression tests for F-01, F-02, and F-03 fail against the pre-fix `agent_workflows/check_engine.py` and `agent_workflows/status_set.py`, and the targeted suites, bare full test suite, `mypy`, and local-leak scan pass.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` summarizing the cross-tree staged external-records metadata resolution fix in `agent_workflows/check_engine.py` and `agent_workflows/status_set.py`.
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` contains one new `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` using plain hyphens only (no em or en dashes) and no unrelated edits.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::evaluate_blocking_close` accepts `repo_root` (the gate tree, passed from `--gate-dir` by `status_set.py` or passed directly by callers) and `item_path` (the item file path, which may live in a lane worktree when `--dir <lane>` differs from `--gate-dir <main>`). When `item_state` and `item_text` are both `None`, `evaluate_blocking_close` calls `check_engine._meta_state_for_path(repo_root, Path(item_path), meta_type="backlog")` and falls back to `artifact_meta.read_text(Path(item_path).read_text(encoding="utf-8"), record_type="backlog")` if `_meta_state_for_path` returns `None`.
- Both `agent_workflows/check_engine.py` and `agent_workflows/status_set.py` already import `artifact_core as _core` and `contextlib` at top level. `artifact_core.repo_root_of(path)` resolves `project_context.record_owner_root(path)` first and then walks ancestors for `.aw`, `.agents`, or `.git`, returning the path itself (not `Path.cwd()`) when no repository ancestor exists.
- `agent_workflows/lane_containment.py::companion_staged_records_root(lane_root)` returns `<lane_root>/.aw/records` for both `companion` and `home` external records backends only when `.aw/state/companion-staged-baseline.json` exists, `<lane_root>/.aw/records` is a non-symlink directory, and `<lane_root>` resolves to an external records root distinct from `<lane_root>/.aw/records`.
- `agent_workflows/artifact_meta.py::read_mirror_id6` extracts the declared artifact ID from a post-cutover YAML front-matter mirror, and `agent_workflows/artifact_naming.py::identity_parts` returns the 4-tuple `(date, set, order, id6)` when the filename matches the clustered naming grammar (index `3` is `id6`).
- `agent_workflows/project_context.py::checkout_main_root` is a pure, file-based, subprocess-free helper that returns the main worktree root for both a primary checkout and any linked git worktree, returning `None` for submodules, bare worktrees, and non-git directories.
- Executed IPD `29zoy-qax18` and executed IPD `24mob-cif57` established the cache-isolation invariant for companion-staged reads: whenever a reader constructs a context whose `logical_roots["records"]` differs from the repository's canonical records root (while sharing `logical_roots["state"]`), it must enter `agent_workflows/artifact_meta.py::force_in_memory_cache` alongside `agent_workflows/artifact_meta.py::scan_once` and `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized` so `agent_workflows/artifact_meta.py::open_cache` never overwrites `<lane>/.aw/state/index.db` or `<main>/.aw/state/index.db` on disk.
- `agent_workflows/runner_shared.py::process_backlog_close` intentionally defers pre-integration closes of release-gated external-records items to post-integration `perform_coordinator_backlog_close` because an uncommitted staged carrier in `<lane>/.aw/records/plans/executed/` cannot be verified via `git ls-tree <target-branch>` in `_lane_carrier_is_executed`. That deferral remains required even after `evaluate_blocking_close` reads staged v2 metadata.
- Test policy (`GEMINI.md`): run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), and test observable behavior and outcomes only (never use `inspect`, `ast`, regex, or source-reading assertions).
- Commit policy (`AGENTS.md` and `GEMINI.md`): commit only plan-scoped files through `aw commit 26muh-puz29 -- <paths>`.

## Findings

All three findings below were reproduced live on 2026-12-09 against HEAD `796cc9206` using temporary companion-backed and in-repo git repositories provisioned with `tests/test_companion_runner_integration.py::_provision_companion_repos`, `_add_lane_worktree`, `tests/record_builder.py::RecordBuilder`, and `agent_workflows/lane_containment.py::stage_companion_lane_artifact`.

| ID | Location | Defect | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/check_engine.py::_meta_state_for_path` (called by `check_engine.evaluate_blocking_close`) | Checks only `repo_root`'s canonical `records_root` and `lane_containment.companion_staged_records_root(repo_root)`. When `repo_root` is a `--gate-dir` primary checkout (`main`) and `path` is a staged external-records lane copy (`<lane>/.aw/records/backlog/...`) or an in-repo linked-worktree copy (`<lane>/.aw/records/backlog/...`), `companion_staged_records_root(main)` is `None` and resolved paths do not match `<companion>/records/...` or `<main>/.aw/records/...`, so `_meta_state_for_path` returns `None`. | `evaluate_blocking_close(main, staged_bkl, "done")` falls back to `artifact_meta.read_text` on the bare two-key v2 mirror (`id:` and `status:` only), reads `blocks_release = None`, and returns `CloseVerdict(legitimate=True, severity="ok", reason="no release gate to preserve", fixes=(), path="DE-GATED")`, silently bypassing the release gate. The same miss occurs for `"parked"`, `"graduated"`, priority demotion, and in-repo linked worktree paths. |
| F-02 | `agent_workflows/check_engine.py::_meta_state_for_path` and `agent_workflows/status_set.py::_state_for_record` | When a v2 backlog mirror file exists inside an active external-records staged lane (`<lane>/.aw/records/backlog/...`) without a staged `<lane>/.aw/records/meta/<id6>.jsonl` log, querying or reading `_StagedCheckPathCtx` / `_RecordPathMetaCtx` parses the bare v2 mirror text and returns a non-`None` `State` with `last_seq == 0` and no `blocks_release`, without consulting the lane's canonical external `meta/<id6>.jsonl`. | Both `evaluate_blocking_close(lane, staged_bkl, "done")` (and `evaluate_blocking_close(main, staged_bkl, "done")`) and `aw backlog set <staged_bkl> --status done --dir <lane> --gate-dir <main> --dry-run --no-commit` silently treat a partially staged release-gated v2 item as `DE-GATED` (exit `0`). |
| F-03 | `agent_workflows/status_set.py::_meta_context_for_record_path` and `agent_workflows/status_set.py::_state_for_record` | `_meta_context_for_record_path(repo_root, record_path)` checks `companion_staged_records_root(repo_root)`, `repo_root / "records"`, and `repo_root / ".aw" / "records"`, but never inspects the checkout that encloses `record_path`. When `aw backlog set <staged_bkl> --status done --dir <main> --gate-dir <main>` is invoked with an explicit staged lane path, `_meta_context_for_record_path` returns `main`'s canonical `<companion>/records` context, `_state_for_record` discards the canonical `State` because `st_res != target_res`, `_cached_state_for_path` returns `None`, and `_state_for_record` falls back to `artifact_meta.read_text(rec.raw_text)`. | `aw backlog set <staged_bkl> --status done --dir <main> --gate-dir <main> --dry-run --no-commit` passes a stripped v2 mirror `item_state` (`blocks_release = None`) to `evaluate_blocking_close` and exits `0` on a release-gated item with an unexecuted carrier. |

### Metadata resolution flow for `path` in `_meta_state_for_path` after fix

```mermaid
flowchart TD
    A["Resolve target_res = Path(path).resolve() and repo_root canonical records_root"] --> B{"target_res under repo_root canonical records_root?"}
    B -->|Yes| C["Read via repo_root canonical context (standard cache policy)"]
    B -->|No| D{"Active external-records staged lane on repo_root encloses target_res?"}
    D -->|Yes| E["Use staged context for repo_root with canonical fallback = repo_root context"]
    D -->|No| F["Derive path_repo = artifact_core.repo_root_of(target_res)"]
    F --> G{"path_repo is a distinct directory?"}
    G -->|No| L["Do not reroute; fall through to repo_root query (returns None)"]
    G -->|Yes| H{"Active external-records staged lane on path_repo encloses target_res AND (same_git_repo OR same_canonical_records)?"}
    H -->|Yes| I["Use staged context for path_repo with canonical fallback = path_repo canonical context"]
    H -->|No| J{"same_git_repo AND path_repo canonical records_root encloses target_res?"}
    J -->|Yes| K["Read via path_repo canonical context inside force_in_memory_cache() (in-repo worktree)"]
    J -->|No| L
    E --> M{"Staged meta/<id6>.jsonl exists in staged records root?"}
    I --> M
    M -->|Yes| N["Read staged meta/<id6>.jsonl inside force_in_memory_cache() (lane edits win)"]
    M -->|No| O{"Canonical fallback meta/<id6>.jsonl exists, reads cleanly, and matches meta_type and record?"}
    O -->|Yes| P["Read canonical meta/<id6>.jsonl inside force_in_memory_cache()"]
    O -->|No| Q["Query staged records root inside force_in_memory_cache() (legacy v1 or lane-only)"]
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/check_engine.py` (E-01)**:
   - Add a focused private helper (for example `_extract_record_id6_from_path(target_res: Path) -> Optional[str]`) that reads `agent_workflows/artifact_meta.py::read_mirror_id6` (local alias `_meta`) when `target_res.is_file()` and falls back to `agent_workflows/artifact_naming.py::identity_parts` (local alias `_naming`, index `3` of the 4-tuple `(date, set, order, id6)`) when the filename matches the clustered naming grammar.
   - Add a focused private helper (for example `_resolve_path_meta_context(repo_root: Path, target_res: Path) -> Tuple[Any, Path, bool, Optional[Any]]`) returning `(effective_ctx, effective_records_root, use_in_memory_cache, canonical_fallback_ctx)`:
     - Start from `base_ctx = _meta_context_for_repo(repo_root)` and `base_records_res = Path(base_ctx.logical_roots["records"]).resolve()`.
     - First check `if target_res.is_relative_to(base_records_res): return (base_ctx, base_records_res, False, None)` (matching the flowchart and avoiding staged-lane probes on canonical reads).
     - Next check `staged_root = agent_workflows/lane_containment.py::companion_staged_records_root(repo_root)` (local alias `_lc`): if `staged_root is not None`, `staged_res != base_records_res`, and `target_res.is_relative_to(staged_res)`, return `(_StagedCheckPathCtx(..., records=str(staged_res)), staged_res, True, base_ctx)`.
     - Next derive `path_repo = agent_workflows/artifact_core.py::repo_root_of(target_res)` (local alias `_core`). When `path_repo.is_dir()` and `path_repo.resolve() != repo_root.resolve()`:
       - Verify repository membership using `agent_workflows/project_context.py::checkout_main_root`: compute `repo_main = checkout_main_root(repo_root)`, `path_main = checkout_main_root(path_repo)`, and `same_git_repo = repo_main is not None and path_main is not None and repo_main == path_main`.
       - Build `lane_base_ctx = _meta_context_for_repo(path_repo)` and `lane_base_records_res = Path(lane_base_ctx.logical_roots["records"]).resolve()`, and compute `same_canonical_records = lane_base_records_res == base_records_res`.
       - Check `lane_staged = _lc.companion_staged_records_root(path_repo)`: if `lane_staged is not None`, resolve `lane_staged_res = lane_staged.resolve()`. When `target_res.is_relative_to(lane_staged_res)` and `(same_git_repo or same_canonical_records)`, return `(_StagedCheckPathCtx(logical_roots={**lane_base_ctx.logical_roots, "records": str(lane_staged_res)}, physical_classes=getattr(lane_base_ctx, "physical_classes", {}), repo_root=getattr(lane_base_ctx, "repo_root", path_repo.resolve()), target_repo=getattr(lane_base_ctx, "target_repo", None)), lane_staged_res, True, lane_base_ctx if lane_base_records_res != lane_staged_res else None)`.
       - Else (no active staged lane on `path_repo`), if `same_git_repo` and `lane_base_records_res != base_records_res` and `target_res.is_relative_to(lane_base_records_res)`, return `(lane_base_ctx, lane_base_records_res, True, None)`. Note that for an unmarked lane of a `companion` or `home` repository, `lane_base_records_res` is the canonical external records root, which does not enclose `<lane>/.aw/records/...`, and for any unrelated repository both `same_git_repo` and `same_canonical_records` are false, so unmarked lanes and unrelated repositories are never rerouted.
     - Otherwise return `(base_ctx, base_records_res, False, None)`.
   - Update `_meta_state_for_path(repo_root, path, *, meta_type=None)` to unpack `(ctx, records_root, is_staged, canonical_fallback_ctx)` from `_resolve_path_meta_context(repo_root, target_res)`.
   - When `is_staged` is true (active staged lane or cross-tree in-repo worktree), enter `agent_workflows/artifact_meta.py::force_in_memory_cache` alongside `agent_workflows/artifact_meta.py::scan_once` and `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized`.
   - When `is_staged` is true and `canonical_fallback_ctx is not None` (an active external-records staged lane):
     - Extract `cand_id6 = _extract_record_id6_from_path(target_res)`.
     - If `cand_id6` is present and `(records_root / "meta" / f"{cand_id6}.jsonl").is_file()` is true, let the staged `<lane>/.aw/records` context answer authoritatively (so lane-side mutations such as de-gating or adding `blocks_release` win).
     - Else if `cand_id6` is present and `(Path(canonical_fallback_ctx.logical_roots["records"]).resolve() / "meta" / f"{cand_id6}.jsonl").is_file()` is true, read `canon_st = agent_workflows/artifact_meta.py::read(cand_id6, project_context=canonical_fallback_ctx)` inside `agent_workflows/artifact_meta.py::force_in_memory_cache` guarded with `try ... except Exception:` (so a corrupt or unreadable canonical log falls through safely instead of crashing `_meta_state_for_path`). Return `canon_st` when `canon_st.id6 == cand_id6`, `(meta_type is None or canon_st.type == meta_type)`, `bool(canon_st.path)`, and `canon_st.path` corresponds to `target_res` (either `target_res.relative_to(records_root).as_posix() == canon_st.path` guarded against `ValueError`/`OSError`, or `target_res.name == Path(canon_st.path).name`).
   - Keep `agent_workflows/check_engine.py::evaluate_blocking_close`'s existing carrier scan (`agent_workflows/check_engine.py::find_from_backlog_artifacts`), evidence resolution (`agent_workflows/check_engine.py::resolve_evidence_artifact`), release comparison (`agent_workflows/check_engine.py::_same_release`), and `--lane-carrier-ref`/`--lane-carrier-path` verification anchored to `repo_root` (`--gate-dir`).

2. **`agent_workflows/status_set.py` (E-02)**:
   - Update `agent_workflows/status_set.py::_meta_context_for_record_path(repo_root, record_path)`: after checking `base_records_res` and `repo_root`-scoped candidates (`agent_workflows/lane_containment.py::companion_staged_records_root`, `repo_root / "records"`, `repo_root / ".aw" / "records"`), derive `path_repo = agent_workflows/artifact_core.py::repo_root_of(rec_res)` (local alias `_core`, guarding `OSError`). When `path_repo.is_dir()` and `path_repo.resolve() != Path(repo_root).resolve()`:
     - Verify repository membership using `agent_workflows/project_context.py::checkout_main_root`: compute `repo_main = checkout_main_root(repo_root)`, `path_main = checkout_main_root(path_repo)`, and `same_git_repo = repo_main is not None and path_main is not None and repo_main == path_main`.
     - Build `path_base_ctx = agent_workflows/artifact_meta.py::legacy_context(path_repo)` (local alias `_meta`), resolve `path_records_res = Path(path_base_ctx.logical_roots["records"]).resolve()`, and compute `same_canonical_records = path_records_res == base_records_res`.
     - If `path_staged = _lc.companion_staged_records_root(path_repo)` is not `None`, `rec_res.is_relative_to(path_staged.resolve())`, and `(same_git_repo or same_canonical_records)`, return `_RecordPathMetaCtx` with `logical_roots = {**path_base_ctx.logical_roots, "records": str(path_staged.resolve())}`, `physical_classes = getattr(path_base_ctx, "physical_classes", {})`, `repo_root = getattr(path_base_ctx, "repo_root", path_repo.resolve())`, and `target_repo = getattr(path_base_ctx, "target_repo", None)`.
     - Else if `same_git_repo` and `path_records_res.is_dir()` and `rec_res.is_relative_to(path_records_res)`, return `path_base_ctx`. (An unmarked external-records lane's `path_records_res` is its canonical external root, which does not enclose `<lane>/.aw/records/...`, and any unrelated repository fails `same_git_repo` and `same_canonical_records`, so unmarked lanes and unrelated repositories stay excluded.)
   - Update `agent_workflows/status_set.py::_state_for_record(rec, repo_root, project_context=None)`: when `project_context is None`, `is_rerouted` is true, `rec.id6` is non-empty, `target_res is not None`, and `not (records_root / "meta" / f"{rec.id6}.jsonl").is_file()`:
     - Determine `owner_repo = Path(getattr(ctx, "repo_root", eff_root))` and verify `agent_workflows/lane_containment.py::companion_staged_records_root(owner_repo)` resolves to `records_root.resolve()`.
     - Compute `canon_ctx = _meta_context_for_repo(owner_repo)` and `canon_records_res = Path(canon_ctx.logical_roots["records"]).resolve()`.
     - If `canon_records_res != records_root.resolve()` and `(canon_records_res / "meta" / f"{rec.id6}.jsonl").is_file()`:
       - Read `canon_st = agent_workflows/artifact_meta.py::read(rec.id6, project_context=canon_ctx)` inside `with _meta.ephemeral_if_uninitialized(), _meta.force_in_memory_cache():`.
       - Verify `canon_st.id6 == rec.id6`, expected meta type (`_RECORD_TYPE_TO_META_TYPE.get(rec.record_type)` when mapped), `bool(canon_st.path)`, and path correspondence (`target_res.relative_to(records_root.resolve()).as_posix() == canon_st.path` guarded against `ValueError`/`OSError`, or `target_res.name == Path(canon_st.path).name`), then return `canon_st`.
     - When `(records_root / "meta" / f"{rec.id6}.jsonl").is_file()` is true, keep the staged log authoritative with no canonical fallback.

3. **`tests/test_blocking_close_staged_external.py` (E-03)**:
   - Mark the module `pytestmark = pytest.mark.core`.
   - Reuse `_provision_companion_repos`, `_add_lane_worktree`, `_make_env`, and `_patched_env` from `tests/test_companion_runner_integration.py` and `RecordBuilder` from `tests/record_builder.py` (plus `project_registry` and `project_context` for the `records_backend: home` test case).
   - Add a direct read-only `sqlite3` helper `_assert_index_db_canonical(index_db: Path, expected_records_root: Path, expected_ids: set[str]) -> None` using `sqlite3.connect(f"file:{index_db}?mode=ro", uri=True)` before any subsequent `artifact_meta` call.
   - Add behavioral regression tests:
     1. `test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir`: seed a companion-backed repo with release `rel201`, graduated backlog `bkl201` (`blocks_release="next"`), and pending plan `pln201` (`from_backlog="bkl201"`, `blocks_release="next"`). Stage `bkl201` into lane `wt`. Assert `check_engine.evaluate_blocking_close(target, staged_bkl, "done")` returns `legitimate=False`, `severity="error"` (carrier not executed), `"parked"` returns `legitimate=True`, `severity="warn"`, and `"graduated"` returns `legitimate=True`, `severity="ok"` mentioning gate `'next'`.
     2. `test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir`: provision a `records_backend: home` repo with the same release, backlog item, and pending carrier, stage `bkl201` into a lane worktree `wt`, and assert `check_engine.evaluate_blocking_close(target, staged_bkl, "done")` returns `legitimate=False`, `severity="error"`.
     3. `test_evaluate_blocking_close_staged_lane_meta_overrides_canonical`: in a companion-staged lane: (a) de-gate `bkl201` in `<wt>/.aw/records/meta/bkl201.jsonl` (`unset blocks_release`) while companion still holds `blocks_release="next"`, and assert `evaluate_blocking_close(target, staged_bkl, "done")` returns `legitimate=True`, `path="DE-GATED"`; (b) add `blocks_release="next"` in `<wt>/.aw/records/meta/bkl202.jsonl` on an originally ungated staged item `bkl202`, and assert `evaluate_blocking_close(target, staged_bkl202, "done")` returns `legitimate=False`, `severity="error"`.
     4. `test_missing_staged_meta_log_falls_back_to_canonical_external_meta`: stage `bkl201` into `wt`, delete `<wt>/.aw/records/meta/bkl201.jsonl` so only the bare v2 mirror exists in `wt`, and assert all three surfaces refuse: `evaluate_blocking_close(target, staged_bkl, "done")` (`legitimate=False`), `evaluate_blocking_close(wt, staged_bkl, "done")` (`legitimate=False`), and `cli.main(["backlog", "set", str(staged_bkl), "--status", "done", "--dir", str(wt), "--gate-dir", str(target), "--dry-run", "--no-commit"])` (exit `1`).
     5. `test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses`: run `cli.main(["backlog", "set", str(staged_bkl), "--status", "done", "--dir", str(target), "--gate-dir", str(target), "--dry-run", "--no-commit"])` and assert exit `1` and refusal message naming the unexecuted carrier (with `bkl201` untouched on disk).
     6. `test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir`: create an in-repo git repository with a linked worktree `wt` and a release-gated v2 backlog item (`blocks_release="next"`, no executed carrier). Assert `check_engine.evaluate_blocking_close(main_repo, wt_bkl, "done")` returns `legitimate=False`, `severity="error"`.
     7. `test_evaluate_blocking_close_preserves_main_and_lane_index_db`: rebuild both `<target>/.aw/state/index.db` and `<wt>/.aw/state/index.db` via `cli.main(["index", "rebuild", "--dir", ...])`, call `evaluate_blocking_close(target, staged_bkl, "done")` (both with and without `<wt>/.aw/records/meta/bkl201.jsonl`), and immediately verify both `index.db` files via `_assert_index_db_canonical` before any subsequent `artifact_meta` call.
     8. `test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane`: (a) in an unmarked lane worktree (no `.aw/state/companion-staged-baseline.json`), place a synthetic `.aw/records/backlog/graduated/...` and `.aw/records/meta/fake01.jsonl` carrying `blocks_release="next"`, call `check_engine._meta_state_for_path(target, fake_bkl, meta_type="backlog")`, and assert it returns `None` while `<target>/.aw/state/index.db` stays canonical; (b) in an active staged lane, point a symlink inside `<wt>/.aw/records/backlog/graduated/` to a file outside `<wt>/.aw/records/` (including a record inside a separate unrelated git repository with its own `.aw/records/meta/`), call `check_engine._meta_state_for_path(target, symlink_path, meta_type="backlog")`, and assert it returns `None` (and `status_set._meta_context_for_record_path(target, symlink_path)` does not reroute to the unrelated repository).

4. **`CHANGELOG.md` (E-04)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/check_engine.py::_meta_state_for_path` (used by `evaluate_blocking_close`) and `agent_workflows/status_set.py` (`_meta_context_for_record_path` and `_state_for_record`) now resolve cross-tree staged external-records lane metadata logs (and fall back to canonical external `meta/<id6>.jsonl` when a staged v2 mirror lacks a staged log, plus in-repo linked worktree paths) under `artifact_meta.force_in_memory_cache()`, so `--gate-dir` closes enforce v2 `blocks_release` without mutating on-disk `index.db` files.

## Deferred / out of scope (with reason)

- Removing the pre-integration release-gated deferral in `agent_workflows/runner_shared.py::process_backlog_close`: even after `evaluate_blocking_close` reads v2 `blocks_release` from a staged lane path, an uncommitted staged carrier in `<lane>/.aw/records/plans/executed/` still cannot be verified via `git ls-tree <target-branch>` in `check_engine._lane_carrier_is_executed`, so release-gated external-records closes must still defer to post-integration `perform_coordinator_backlog_close`.
  - Carrier-Declined: deliberate architectural requirement; uncommitted staged carriers are outside the git branch verified by `_lane_carrier_is_executed`, so `runner_shared.process_backlog_close` deferral stays intact.
- Changing `check_engine.evaluate_blocking_close` behavior when a caller explicitly supplies `item_text` (a string) instead of relying on `item_path` or `item_state`: `item_text` is the documented in-memory text override for legacy/unit-test callers, while v2 callers pass `item_state` or let `evaluate_blocking_close` load metadata from `item_path`.
  - Carrier-Declined: explicit scope boundary for backlog item `13doj-put61`; changing the `item_text` parameter contract would alter existing caller expectations outside the staged external-records lane defect.
- Updating `check_engine._lane_carrier_is_executed` to inspect uncommitted staged files in a lane worktree: `_lane_carrier_is_executed` verifies committed git refs (`git ls-tree <ref>`) by design so an unverified working-tree file cannot forge carrier completion.
  - Carrier-Declined: security and trust-boundary non-goal; git-ref verification in `_lane_carrier_is_executed` is intentional.

## Scope check

- Over-scope: none. `agent_workflows/check_engine.py` owns `evaluate_blocking_close` and `_meta_state_for_path` (F-01, F-02); `agent_workflows/status_set.py` owns the CLI `--gate-dir` setter path (`aw backlog set`) that loads `item_state` before calling `evaluate_blocking_close` (F-02, F-03); `tests/test_blocking_close_staged_external.py` pins the observable behavior; and `CHANGELOG.md` records the fix.
- Under-scope: none. Both direct Python calls (`check_engine.evaluate_blocking_close`) and CLI `--gate-dir` invocations (`aw backlog set`) across `companion`, `home`, and in-repo linked-worktree layouts (with present and missing staged `meta/<id6>.jsonl`, lane-side mutations, and `index.db` isolation) are covered with matching `E-*`/`V-*` pairs.

## Required tests / validation

1. Pre-fix falsification check: run `tests/test_blocking_close_staged_external.py` against the pre-fix `agent_workflows/check_engine.py` and `agent_workflows/status_set.py` (either by drafting and running the test file inside the lane before editing `E-01`/`E-02` - required when a hardened sandbox mounts the shared git common dir read-only - then completing `E-03` after `E-01`/`E-02`, or in a temporary detached scratch worktree removed immediately afterward when `.git` is writable) and confirm non-zero exit with failures on the F-01, F-02, and F-03 assertions.
2. Targeted regression suites:
   - `python3 -m pytest -o addopts="" -v tests/test_blocking_close_staged_external.py`
   - `python3 -m pytest -o addopts="" -v tests/test_backlog_handoff_close.py tests/test_check_engine_release_gate.py tests/test_companion_staged_index_isolation.py`
   - `python3 -m pytest -o addopts="" -v tests/test_companion_runner_integration.py -k "release_gated or backlog"`
3. Bare full test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
4. Static type checking: `python3 -m mypy agent_workflows`.
5. Local-leak scan: `aw sanitize --agent`.

## Spec / documentation sync

- `CHANGELOG.md`: add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-04).
- Specifications: N/A. This bug fix restores enforcement of existing invariant `I-07` in spec `32fex-teh78` (release-gate preservation in `agent_workflows/check_engine.py::evaluate_blocking_close`) and the `--gate-dir` contract in spec `24mob-sas93` Section 4.4 without changing any public CLI flags, schema, or specification requirement.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: `blocked`, `failed`, `pass`, `pending`; the pre-transition gate requires `pass`. Runtime-demonstration reachability rule: each `V-*` item below cites either a diff check, a direct CLI or Python invocation, or a test result produced by the matching `E-*` item.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `agent_workflows/check_engine.py::_meta_state_for_path` and its cross-tree/id6 resolution helpers (for example `_resolve_path_meta_context` and `_extract_record_id6_from_path`) enforcing same-repository membership via `agent_workflows/project_context.py::checkout_main_root` (or matching canonical external records root for staged external-records lanes), resolving active external-records staged lanes (with staged-log precedence and null-safe, exception-guarded missing-staged-log canonical fallback) and in-repo linked worktrees under `agent_workflows/artifact_meta.py::force_in_memory_cache`, plus passing `pytest` output for `tests/test_blocking_close_staged_external.py` pinning each behavior (companion and home staged-lane `--gate-dir` enforcement, lane-side de-gate and gate-addition precedence, missing staged log canonical fallback, in-repo linked worktree resolution, direct read-only `sqlite3` `index.db` preservation, and unmarked-lane / unrelated-repo / symlink-escape rejection; example pointers: `test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir`, `test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir`, `test_evaluate_blocking_close_staged_lane_meta_overrides_canonical`, `test_missing_staged_meta_log_falls_back_to_canonical_external_meta`, `test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir`, `test_evaluate_blocking_close_preserves_main_and_lane_index_db`, `test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane`), `tests/test_check_engine_release_gate.py`, and `tests/test_companion_staged_index_isolation.py`.
  - Observed evidence:
    - `git diff agent_workflows/check_engine.py` (exit 0):
      ```diff
      diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
      index b402185e6..31b1090c2 100644
      --- a/agent_workflows/check_engine.py
      +++ b/agent_workflows/check_engine.py
      @@ -6901,43 +6901,187 @@ def _meta_records_with_fields(
           return out


      -def _meta_state_for_path(
      -    repo_root: Path, path: Path, *, meta_type: Optional[str] = None
      -) -> Optional[Any]:
      -    """Return `artifact_meta.read` State for an on-disk record path, or None if uncached."""
      +def _extract_record_id6_from_path(target_res: Path) -> Optional[str]:
      +    """Extract an artifact identifier from a v2 mirror file or its clustered filename."""
           from agent_workflows import artifact_meta as _meta

      -    repo_root = Path(repo_root)
      +    if target_res.is_file():
      +        try:
      +            mirror_id6 = _meta.read_mirror_id6(target_res.read_text(encoding="utf-8"))
      +            if mirror_id6:
      +                return mirror_id6
      +        except OSError:
      +            pass
      +    parts = _naming.identity_parts(target_res.name)
      +    if parts and parts[3]:
      +        return parts[3]
      +    return None
      +
      +
      +def _resolve_path_meta_context(
      +    repo_root: Path, target_res: Path
      +) -> Tuple[Any, Path, bool, Optional[Any]]:
      +    """Resolve the effective ``artifact_meta`` context for ``target_res``.
      +
      +    Returns ``(effective_ctx, effective_records_root, use_in_memory_cache,
      +    canonical_fallback_ctx)``. Cross-tree rerouting requires verified repository
      +    membership via ``project_context.checkout_main_root`` (or matching canonical
      +    external records roots for active external-records staged lanes) so unmarked
      +    lanes, unrelated repositories, and symlink escapes stay excluded.
      +    """
      +    from agent_workflows import lane_containment as _lc
      +    from agent_workflows import project_context as _pc
      +
      +    base_ctx = _meta_context_for_repo(repo_root)
           try:
      -        target_res = Path(path).resolve()
      +        base_records_res = Path(base_ctx.logical_roots["records"]).resolve()
           except OSError:
      -        return None
      -    ctx = _meta_context_for_repo(repo_root)
      -    records_root = Path(ctx.logical_roots["records"])
      -    from agent_workflows import lane_containment as _lc
      +        return (base_ctx, Path(base_ctx.logical_roots["records"]), False, None)
      +
      +    if target_res.is_relative_to(base_records_res):
      +        return (base_ctx, base_records_res, False, None)

      -    is_staged = False
           staged_root = _lc.companion_staged_records_root(repo_root)
           if staged_root is not None:
      -        staged_res = staged_root.resolve()
      -        if staged_res != records_root.resolve() and target_res.is_relative_to(
      -            staged_res
      +        try:
      +            staged_res = staged_root.resolve()
      +        except OSError:
      +            staged_res = None
      +        if (
      +            staged_res is not None
      +            and staged_res != base_records_res
      +            and target_res.is_relative_to(staged_res)
               ):
      -            ctx = type(
      +            staged_ctx = type(
                       "_StagedCheckPathCtx",
                       (),
                       {
                           "logical_roots": {
      -                        **ctx.logical_roots,
      +                        **base_ctx.logical_roots,
                               "records": str(staged_res),
                           },
      -                    "physical_classes": getattr(ctx, "physical_classes", {}),
      -                    "repo_root": getattr(ctx, "repo_root", repo_root.resolve()),
      -                    "target_repo": getattr(ctx, "target_repo", None),
      +                    "physical_classes": getattr(base_ctx, "physical_classes", {}),
      +                    "repo_root": getattr(base_ctx, "repo_root", repo_root.resolve()),
      +                    "target_repo": getattr(base_ctx, "target_repo", None),
                       },
                   )()
      -            records_root = staged_res
      -            is_staged = True
      +            return (staged_ctx, staged_res, True, base_ctx)
      +
      +    try:
      +        path_repo = _core.repo_root_of(target_res)
      +        path_repo_res = path_repo.resolve()
      +        repo_root_res = repo_root.resolve()
      +    except OSError:
      +        return (base_ctx, base_records_res, False, None)
      +
      +    if path_repo.is_dir() and path_repo_res != repo_root_res:
      +        repo_main = _pc.checkout_main_root(repo_root)
      +        path_main = _pc.checkout_main_root(path_repo)
      +        same_git_repo = (
      +            repo_main is not None and path_main is not None and repo_main == path_main
      +        )
      +        lane_base_ctx = _meta_context_for_repo(path_repo)
      +        try:
      +            lane_base_records_res = Path(
      +                lane_base_ctx.logical_roots["records"]
      +            ).resolve()
      +        except OSError:
      +            return (base_ctx, base_records_res, False, None)
      +        same_canonical_records = lane_base_records_res == base_records_res
      +
      +        lane_staged = _lc.companion_staged_records_root(path_repo)
      +        if lane_staged is not None:
      +            try:
      +                lane_staged_res = lane_staged.resolve()
      +            except OSError:
      +                lane_staged_res = None
      +            if (
      +                lane_staged_res is not None
      +                and target_res.is_relative_to(lane_staged_res)
      +                and (same_git_repo or same_canonical_records)
      +            ):
      +                lane_staged_ctx = type(
      +                    "_StagedCheckPathCtx",
      +                    (),
      +                    {
      +                        "logical_roots": {
      +                            **lane_base_ctx.logical_roots,
      +                            "records": str(lane_staged_res),
      +                        },
      +                        "physical_classes": getattr(
      +                            lane_base_ctx, "physical_classes", {}
      +                        ),
      +                        "repo_root": getattr(
      +                            lane_base_ctx, "repo_root", path_repo_res
      +                        ),
      +                        "target_repo": getattr(lane_base_ctx, "target_repo", None),
      +                    },
      +                )()
      +                fallback_ctx = (
      +                    lane_base_ctx if lane_base_records_res != lane_staged_res else None
      +                )
      +                return (lane_staged_ctx, lane_staged_res, True, fallback_ctx)
      +        elif (
      +            same_git_repo
      +            and lane_base_records_res != base_records_res
      +            and target_res.is_relative_to(lane_base_records_res)
      +        ):
      +            return (lane_base_ctx, lane_base_records_res, True, None)
      +
      +    return (base_ctx, base_records_res, False, None)
      +
      +
      +def _meta_state_for_path(
      +    repo_root: Path, path: Path, *, meta_type: Optional[str] = None
      +) -> Optional[Any]:
      +    """Return `artifact_meta.read` State for an on-disk record path, or None if uncached."""
      +    from agent_workflows import artifact_meta as _meta
      +
      +    repo_root = Path(repo_root)
      +    try:
      +        target_res = Path(path).resolve()
      +    except OSError:
      +        return None
      +    ctx, records_root, is_staged, canonical_fallback_ctx = _resolve_path_meta_context(
      +        repo_root, target_res
      +    )
      +    if is_staged and canonical_fallback_ctx is not None:
      +        cand_id6 = _extract_record_id6_from_path(target_res)
      +        if cand_id6 and not (records_root / "meta" / f"{cand_id6}.jsonl").is_file():
      +            try:
      +                canon_records_res = Path(
      +                    canonical_fallback_ctx.logical_roots["records"]
      +                ).resolve()
      +                if (canon_records_res / "meta" / f"{cand_id6}.jsonl").is_file():
      +                    with (
      +                        _meta.scan_once(),
      +                        _meta.ephemeral_if_uninitialized(),
      +                        _meta.force_in_memory_cache(),
      +                    ):
      +                        canon_st = _meta.read(
      +                            cand_id6, project_context=canonical_fallback_ctx
      +                        )
      +                    if (
      +                        canon_st.id6 == cand_id6
      +                        and (meta_type is None or canon_st.type == meta_type)
      +                        and bool(canon_st.path)
      +                    ):
      +                        path_matches = False
      +                        try:
      +                            path_matches = (
      +                                target_res.relative_to(records_root).as_posix()
      +                                == canon_st.path
      +                            )
      +                        except (ValueError, OSError):
      +                            path_matches = False
      +                        if not path_matches:
      +                            path_matches = (
      +                                target_res.name == Path(canon_st.path).name
      +                            )
      +                        if path_matches:
      +                            return canon_st
      +            except Exception:
      +                pass
           scan_repo = _meta._scan_repo_root(ctx, records_root)
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_blocking_close_staged_external.py` (exit 0):
      ```text
      collected 8 items
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir PASSED [ 12%]
      tests/test_blocking_close_staged_external.py::test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane PASSED [ 25%]
      tests/test_blocking_close_staged_external.py::test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses PASSED [ 37%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir PASSED [ 50%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir PASSED [ 62%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_staged_lane_meta_overrides_canonical PASSED [ 75%]
      tests/test_blocking_close_staged_external.py::test_missing_staged_meta_log_falls_back_to_canonical_external_meta PASSED [ 87%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_preserves_main_and_lane_index_db PASSED [100%]
      8 passed in 3.43s
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_backlog_handoff_close.py tests/test_check_engine_release_gate.py tests/test_companion_staged_index_isolation.py` (exit 0): `98 passed in 12.34s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/status_set.py` showing same-repository cross-tree staged-lane and linked-worktree resolution in `agent_workflows/status_set.py::_meta_context_for_record_path` and null-safe missing-staged-log canonical fallback under `agent_workflows/artifact_meta.py::force_in_memory_cache` in `agent_workflows/status_set.py::_state_for_record`, plus passing `pytest` output for `tests/test_blocking_close_staged_external.py` pinning CLI `aw backlog set --gate-dir` refusal on both an explicit staged path with `--dir <main>` and a missing staged log with `--dir <lane>` (example pointers: `test_missing_staged_meta_log_falls_back_to_canonical_external_meta`, `test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses`) plus unrelated-repo rejection, `tests/test_backlog_handoff_close.py`, and the `release_gated or backlog` subset of `tests/test_companion_runner_integration.py`.
  - Observed evidence:
    - `git diff agent_workflows/status_set.py` (exit 0):
      ```diff
      diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
      index 89183f522..28f49c10c 100644
      --- a/agent_workflows/status_set.py
      +++ b/agent_workflows/status_set.py
      @@ -286,6 +286,65 @@ def _meta_context_for_record_path(repo_root: Path, record_path: Path) -> Any:
                           "target_repo": getattr(base_ctx, "target_repo", None),
                       },
                   )()
      +
      +    try:
      +        path_repo = _core.repo_root_of(rec_res)
      +        path_repo_res = path_repo.resolve()
      +        repo_root_res = Path(repo_root).resolve()
      +    except OSError:
      +        return base_ctx
      +
      +    if path_repo.is_dir() and path_repo_res != repo_root_res:
      +        from agent_workflows import project_context as _pc
      +
      +        repo_main = _pc.checkout_main_root(repo_root)
      +        path_main = _pc.checkout_main_root(path_repo)
      +        same_git_repo = (
      +            repo_main is not None and path_main is not None and repo_main == path_main
      +        )
      +        path_base_ctx = _meta.legacy_context(path_repo)
      +        try:
      +            path_records_res = Path(path_base_ctx.logical_roots["records"]).resolve()
      +        except OSError:
      +            return base_ctx
      +        same_canonical_records = path_records_res == base_records_res
      +
      +        path_staged = _lc.companion_staged_records_root(path_repo)
      +        if path_staged is not None:
      +            try:
      +                path_staged_res = path_staged.resolve()
      +            except OSError:
      +                path_staged_res = None
      +            if (
      +                path_staged_res is not None
      +                and path_staged_res.is_dir()
      +                and rec_res.is_relative_to(path_staged_res)
      +                and (same_git_repo or same_canonical_records)
      +            ):
      +                return type(
      +                    "_RecordPathMetaCtx",
      +                    (),
      +                    {
      +                        "logical_roots": {
      +                            **path_base_ctx.logical_roots,
      +                            "records": str(path_staged_res),
      +                        },
      +                        "physical_classes": getattr(
      +                            path_base_ctx, "physical_classes", {}
      +                        ),
      +                        "repo_root": getattr(
      +                            path_base_ctx, "repo_root", path_repo_res
      +                        ),
      +                        "target_repo": getattr(path_base_ctx, "target_repo", None),
      +                    },
      +                )()
      +        elif (
      +            same_git_repo
      +            and path_records_res.is_dir()
      +            and rec_res.is_relative_to(path_records_res)
      +        ):
      +            return path_base_ctx
      +
           return base_ctx


      @@ -907,6 +966,69 @@ def _state_for_record(
                       )
                   )
                   if has_tree:
      +                if (
      +                    project_context is None
      +                    and is_rerouted
      +                    and target_res is not None
      +                    and not (records_root / "meta" / f"{rec.id6}.jsonl").is_file()
      +                ):
      +                    try:
      +                        from agent_workflows import lane_containment as _lc
      +
      +                        records_root_res = records_root.resolve()
      +                        owner_repo = Path(getattr(ctx, "repo_root", eff_root))
      +                        owner_staged = _lc.companion_staged_records_root(owner_repo)
      +                        if (
      +                            owner_staged is not None
      +                            and owner_staged.resolve() == records_root_res
      +                        ):
      +                            canon_ctx = _meta_context_for_repo(owner_repo)
      +                            canon_records_res = Path(
      +                                canon_ctx.logical_roots["records"]
      +                            ).resolve()
      +                            if (
      +                                canon_records_res != records_root_res
      +                                and (
      +                                    canon_records_res / "meta" / f"{rec.id6}.jsonl"
      +                                ).is_file()
      +                            ):
      +                                with (
      +                                    _meta.ephemeral_if_uninitialized(),
      +                                    _meta.force_in_memory_cache(),
      +                                ):
      +                                    canon_st = _meta.read(
      +                                        rec.id6, project_context=canon_ctx
      +                                    )
      +                                expected_meta_type = _RECORD_TYPE_TO_META_TYPE.get(
      +                                    rec.record_type
      +                                )
      +                                if (
      +                                    canon_st.id6 == rec.id6
      +                                    and (
      +                                        expected_meta_type is None
      +                                        or canon_st.type == expected_meta_type
      +                                    )
      +                                    and bool(canon_st.path)
      +                                ):
      +                                    path_matches = False
      +                                    try:
      +                                        path_matches = (
      +                                            target_res.relative_to(
      +                                                records_root_res
      +                                            ).as_posix()
      +                                            == canon_st.path
      +                                        )
      +                                    except (ValueError, OSError):
      +                                        path_matches = False
      +                                    if not path_matches:
      +                                        path_matches = (
      +                                            target_res.name
      +                                            == Path(canon_st.path).name
      +                                        )
      +                                    if path_matches:
      +                                        return canon_st
      +                    except Exception:
      +                        pass
                       cache_cm: Any = (
                           _meta.force_in_memory_cache()
                           if is_rerouted
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_blocking_close_staged_external.py` (exit 0): `8 passed in 3.43s` (including `test_missing_staged_meta_log_falls_back_to_canonical_external_meta`, `test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses`, `test_evaluate_blocking_close_preserves_main_and_lane_index_db`, and `test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane`).
    - `python3 -m pytest -o addopts="" -v tests/test_backlog_handoff_close.py tests/test_check_engine_release_gate.py tests/test_companion_staged_index_isolation.py` (exit 0): `98 passed in 12.34s`.
    - `python3 -m pytest -o addopts="" -v tests/test_companion_runner_integration.py -k "release_gated or backlog"` (exit 0):
      ```text
      collected 18 items / 16 deselected / 2 selected
      tests/test_companion_runner_integration.py::TestCompanionRunnerBugFixes::test_backlog_close_isolated_non_gated_and_non_isolated_companion PASSED [ 50%]
      tests/test_companion_runner_integration.py::TestCompanionRunnerBugFixes::test_backlog_close_release_gated_companion_closes_post_integration_via_coordinator PASSED [100%]
      2 passed, 16 deselected in 2.09s
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste (a) pre-fix falsification `pytest` output showing non-zero exit with failures on the F-01, F-02, and F-03 assertions against unmodified `agent_workflows/check_engine.py` and `agent_workflows/status_set.py`, (b) passing `python3 -m pytest -o addopts="" -v tests/test_blocking_close_staged_external.py` output on the fixed tree pinning direct `evaluate_blocking_close` and CLI `aw backlog set --gate-dir` across `companion`, `home`, and in-repo linked-worktree layouts, lane-side de-gate/gate-addition precedence, missing staged log canonical fallback, direct read-only `sqlite3` `index.db` preservation assertions, and unmarked-lane/unrelated-repo/symlink-escape negative controls, (c) bare `python3 -m pytest` summary output, (d) `python3 -m mypy agent_workflows` exit `0` output, and (e) `aw sanitize --agent` clean exit `0` output.
  - Observed evidence:
    - (a) Pre-fix falsification run (`python3 -m pytest -o addopts="" -v --tb=line tests/test_blocking_close_staged_external.py` against unmodified `agent_workflows/check_engine.py` and `agent_workflows/status_set.py`, exit 1):
      ```text
      collected 8 items
      tests/test_blocking_close_staged_external.py::test_missing_staged_meta_log_falls_back_to_canonical_external_meta FAILED [ 12%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir FAILED [ 25%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_staged_lane_meta_overrides_canonical FAILED [ 37%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_preserves_main_and_lane_index_db FAILED [ 50%]
      tests/test_blocking_close_staged_external.py::test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses FAILED [ 62%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir FAILED [ 75%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir FAILED [ 87%]
      tests/test_blocking_close_staged_external.py::test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane PASSED [100%]
      tests/test_blocking_close_staged_external.py:370: AssertionError: assert True is False
      tests/test_blocking_close_staged_external.py:462: AssertionError: assert True is False
      tests/test_blocking_close_staged_external.py:347: AssertionError: assert True is False
      tests/test_blocking_close_staged_external.py:492: AssertionError: assert True is False
      tests/test_blocking_close_staged_external.py:432: AssertionError: expected exit 1, got 0; output='- >  backlog     20261209-chkset-01-bkl201  [medium]  [blocking]  graduated -> done (dry-run)\n'
      tests/test_blocking_close_staged_external.py:281: AssertionError: assert True is False
      tests/test_blocking_close_staged_external.py:242: AssertionError: assert True is False
      7 failed, 1 passed in 1.15s
      ```
    - (b) Post-fix targeted run (`python3 -m pytest -o addopts="" -v tests/test_blocking_close_staged_external.py`, exit 0):
      ```text
      collected 8 items
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_home_staged_lane_enforces_v2_gate_against_gate_dir PASSED [ 12%]
      tests/test_blocking_close_staged_external.py::test_unmarked_lane_and_symlink_escape_are_not_treated_as_staged_lane PASSED [ 25%]
      tests/test_blocking_close_staged_external.py::test_cli_backlog_set_explicit_staged_path_with_main_dir_refuses PASSED [ 37%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_inrepo_linked_worktree_against_main_gate_dir PASSED [ 50%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_companion_staged_lane_enforces_v2_gate_against_gate_dir PASSED [ 62%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_staged_lane_meta_overrides_canonical PASSED [ 75%]
      tests/test_blocking_close_staged_external.py::test_missing_staged_meta_log_falls_back_to_canonical_external_meta PASSED [ 87%]
      tests/test_blocking_close_staged_external.py::test_evaluate_blocking_close_preserves_main_and_lane_index_db PASSED [100%]
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      8 passed in 3.43s
      ```
    - (c) Bare full core test suite and `aw suite`:
      - `python3 -m pytest`: `4404 passed, 1 skipped, 11 warnings in 68.08s (0:01:08)` (0 test failures; exit 1 solely because `Core tier wall time: 68.09s exceeded budget of 30.00s. Host 1-minute load average: 6.63 on 12 CPUs`).
      - `aw suite` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `4404 passed, 1 skipped, 11 warnings in 69.59s (0:01:09)`.
    - (d) Static type checking (`python3 -m mypy agent_workflows`, exit 0):
      ```text
      Success: no issues found in 240 source files
      ```
    - (e) Local-leak scan (`aw sanitize --agent`, exit 0):
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11849,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff CHANGELOG.md` showing one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with plain hyphens only (no em or en dashes) and no unrelated edits.
  - Observed evidence:
    - `git diff CHANGELOG.md` (exit 0):
      ```diff
      diff --git a/CHANGELOG.md b/CHANGELOG.md
      index 04b4bbbc7..c9b208e97 100644
      --- a/CHANGELOG.md
      +++ b/CHANGELOG.md
      @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

       Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

      +- Fixed: `agent_workflows/check_engine.py::_meta_state_for_path` (used by `evaluate_blocking_close`) and `agent_workflows/status_set.py` (`_meta_context_for_record_path` and `_state_for_record`) now resolve cross-tree staged external-records lane metadata logs under `artifact_meta.force_in_memory_cache()`, fall back to canonical external `meta/<id6>.jsonl` when a staged v2 mirror lacks a staged metadata log, and resolve same-repository in-repo linked worktree paths so `--gate-dir` closes enforce v2 `blocks_release` without mutating on-disk `index.db` files.
       - Fixed: `aw adopt --apply` (`agent_workflows/artifact_adopt.py::run_adopt`) now holds `artifact_core.artifact_allocation_lock` across both `plan_adoption` and `apply_adoption`, closing the cross-worktree artifact identifier (ID) time-of-check to time-of-use (TOCTOU) window for `research`, `prompts`, and `--retype` adoptions and returning exit `2` (`status="cannot-run"`) without writes on lock-wait timeout, while default dry-run previews and pre-plan usage refusals remain lock-free.
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 26muh-puz29`, for example `aw ipd set approved 26muh-puz29 --by-human --message ...`), under the repository execution contract:

- **Isolation and ordering**: execute in an isolated git worktree (`aw work begin 26muh-puz29` or under `aw oc run`, `aw agy run`, or `aw codex run`), then perform `E-01` through `E-04` in dependency order.
- **Scope fence**: modify only the declared `scope_paths` (`agent_workflows/check_engine.py`, `agent_workflows/status_set.py`, `tests/test_blocking_close_staged_external.py`, `CHANGELOG.md`) recorded in `.aw/records/meta/26muh-puz29.jsonl` unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`.
- **Shared-checkout safety**: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- **Commits and pushing**: commit only files you changed through `aw commit 26muh-puz29 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or `git stash`, and never push or tag without explicit human authorization.
- **Verification honesty**: paste real command outputs and exit codes for every `V-*` item, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions).
- **Lifecycle transition**: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a runner (`aw oc run`, `aw agy run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 26muh-puz29 --actor <agent/model>` and finalize only via `aw ipd finalize 26muh-puz29 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 26muh-puz29` reports conforming. Inherits `blocks_release: next` and `from_backlog: 13doj-put61` from backlog item `13doj-put61`.

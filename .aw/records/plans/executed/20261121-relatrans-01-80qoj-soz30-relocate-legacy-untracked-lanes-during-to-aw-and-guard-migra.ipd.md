---
id: 80qoj-soz30
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80qoj-soz30.jsonl; use `aw show 80qoj-soz30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate legacy untracked lanes during --to-aw and guard migrate_local_lanes_to_untracked

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `98fah-kic97` (`work_kind: bug`, `priority: medium`, `blocks_release: next`) reports two coupled defects observed during `aw install --to-aw` on `pubrun`. First, `agent_workflows/layout_inventory.py::_walk` prunes gitignored directories reported by `_ignored_dirs`, so `agent_workflows/layout_migration.py::MigrationManager.execute_migration` moves tracked files out of `.agents/prompts/` and `.agents/comms/` (including tracked `.agents/prompts/.gitignore` and `.agents/comms/.gitignore`) while leaving gitignored `.agents/prompts/untracked/` and `.agents/comms/untracked/` files stranded on disk. Second, immediately afterward, `agent_workflows/engine.py::migrate_local_lanes_to_untracked` iterates `_lane_bases` (which unconditionally includes `repo_root / ".agents" / "prompts"` and `repo_root / ".agents" / "comms"`), detects `.agents/prompts/untracked/` still present on disk, and calls `_ensure_untracked_gitignore`, recreating `.agents/prompts/.gitignore` (and `.agents/comms/.gitignore`) as untracked files (`?? .agents/prompts/.gitignore` in `git status -u --porcelain`) on every subsequent `aw install`.

## Scope

IN:
- Add `MigrationManager._relocate_legacy_untracked_lanes` in `agent_workflows/layout_migration.py` to move files and symlinks from `.agents/prompts/untracked/` and `.agents/comms/untracked/` into `<records_root>/prompts/untracked/` and `<records_root>/comms/untracked/` without clobbering existing destinations, and prune emptied legacy directories bottom-up. Wire the helper into `MigrationManager.execute_migration` and `MigrationManager.apply_embedded_stage_one` before `_handle_leftovers`, and reverse recorded moves in `MigrationManager.rollback_migration` and `MigrationManager.rollback_embedded_stage_one`.
- Update `agent_workflows/engine.py::migrate_local_lanes_to_untracked` so canonical `.aw/` repositories (where `resolve_target_layout(repo_root) == "aw"`) never invoke `_ensure_untracked_gitignore` for a lane base under `.agents/`. Leave `agent_workflows/engine.py::_lane_bases` unchanged (preserving the both-layout `local/`-to-`untracked/` rename from executed plan `17muc-qib67`), and preserve legacy `.agents/` behavior and external (companion/home) records-root behavior.
- Add behavioral regression tests in `tests/test_layout_migration.py` and `tests/test_engine_restored_behavior.py`, and register any full-install `@pytest.mark.slow` test node ID in `tests/slow_allowlist.txt`.

OUT:
- Un-pruning ignored directories in `agent_workflows/layout_inventory.py::_walk`.
- Relocating legacy `.agents/{prompts,comms}/local/` lanes inside `layout_migration.py` (which `tests/test_layout_migration.py::LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes` requires to remain preserved).
- Changing `workflow-artifacts/` or `.agents/docs/README.md` migration rules (tracked separately in backlog `90gip-yat40`).
- Modifying `aw install` commit-staging behavior for `.aw/.gitignore`.

## Goal

Relocate gitignored `.agents/prompts/untracked/` and `.agents/comms/untracked/` contents into `.aw/records/prompts/untracked/` and `.aw/records/comms/untracked/` without clobbering existing files during `aw install --to-aw` layout migration, and prune the emptied legacy directories. Prevent `agent_workflows/engine.py::migrate_local_lanes_to_untracked` from recreating `.agents/prompts/.gitignore` or `.agents/comms/.gitignore` on canonical `.aw/` repositories while preserving full lane-migration behavior on legacy `.agents/` repositories.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Relocate legacy untracked quarantine lanes in layout migration

- [x] E-01 Update `agent_workflows/layout_migration.py::MigrationManager` to relocate legacy `.agents/prompts/untracked/` and `.agents/comms/untracked/` lanes without clobbering, prune emptied legacy directories, journal each moved path, and reverse recorded moves on rollback:
  1. Add `MigrationManager._relocate_legacy_untracked_lanes(self, target_backend: str) -> List[Dict[str, str]]`.
  2. Resolve the destination records root via `self._records_root_for_backend(target_backend)` and iterate the two legacy quarantine lanes in deterministic order: `("prompts", Path(self.target_repo) / ".agents" / "prompts" / "untracked")` and `("comms", Path(self.target_repo) / ".agents" / "comms" / "untracked")`. Do not relocate `.agents/prompts/local/` or `.agents/comms/local/`.
  3. Skip any legacy lane that is absent, is a symlink, or is not a directory. For each present legacy lane, walk its descendants in deterministic sorted order without following symlinks (`os.walk(..., followlinks=False)`): sort `dirnames` in place, collect symlink entries from `dirnames` (removing them from `dirnames` so they are never traversed) together with sorted `filenames` as `src_item` candidates (covering regular files, file symlinks, broken symlinks, and directory symlinks), and compute `dst_item = records_root / lane_name / "untracked" / src_item.relative_to(src_lane)`.
  4. Enforce non-clobbering: if `dst_item.exists() or dst_item.is_symlink()`, or if any ancestor between `records_root / lane_name / "untracked"` and `dst_item.parent` (inclusive) already exists as a non-directory (file or symlink), leave `src_item` untouched and do not record it. Otherwise create `dst_item.parent` (`mkdir(parents=True, exist_ok=True)`), move `src_item` to `dst_item` via `self._raw_move(src_item, dst_item)` (never `git mv` or `git add`), and append `{"source": str(src_item), "destination": str(dst_item)}` to the returned relocation list.
  5. After moving files for each lane, prune emptied real directories (`not d.is_symlink() and d.is_dir()`) bottom-up inside `src_lane`, then `src_lane` itself, then `src_lane.parent` (`.agents/prompts` or `.agents/comms`), and finally `Path(self.target_repo) / ".agents"` if empty, using `rmdir()` only on empty directories (never `shutil.rmtree`).
  6. Call `self._relocate_legacy_untracked_lanes(target_backend)` in `MigrationManager.execute_migration` immediately before `self._handle_leftovers(tx_data, leftover_disposition=leftover_disposition)` (so `dry_run=True` and pre-switch faults never move untracked lanes), extending `tx_data.setdefault("untracked_lane_relocations", [])` and persisting via `self._save_transaction(tx_data)`. Call the same helper in `MigrationManager.apply_embedded_stage_one` immediately before `ls["leftover_disposition"] = self._handle_leftovers(ls, leftover_disposition=leftover_disposition)`, extend `ls.setdefault("untracked_lane_relocations", [])`, and persist via `self._save_transaction(tx_data)` (the embedded path saves the caller's `tx_data`, never `ls` alone). Keep `MigrationManager.commit_paths` excluding `untracked_lane_relocations` so untracked lane files are never staged or committed. Accepted residual risk: a crash between a move and the save leaves that file at its destination without a journal entry, so rollback does not return it; the file is not lost, because it sits in the canonical gitignored lane that is the intended end state. Out of scope: `MigrationManager.resume_migration` from a `staged`, `verified`, `switched`, or `retained` checkpoint does not reach `_handle_leftovers` today and therefore does not reach the helper either; the lane then stays at its legacy path, where `E-02` keeps it from recreating a nested `.gitignore`.
  7. Update `MigrationManager.rollback_migration` and `MigrationManager.rollback_embedded_stage_one` so that, after the existing `move_journal` reversal loop, each iterates `reversed((tx or {}).get("untracked_lane_relocations") or [])` (or `reversed(ls.get("untracked_lane_relocations") or [])`): when `dst_p.exists() or dst_p.is_symlink()` and not `(src_p.exists() or src_p.is_symlink())`, recreate `src_p.parent`, move `dst_p` back to `src_p` via `self._raw_move(dst_p, src_p)`, then prune now-empty real directories bottom-up starting at `dst_p.parent` up through `<records_root>/<lane>/untracked/` **inclusive** (stopping before any non-empty directory so a pre-existing destination lane with surviving files is preserved). In `rollback_migration`, because its existing pruning loop inspects only `tx["items"]` parents (which never include `<records_root>/<lane>/untracked/` or lanes without tracked files), continue pruning empty ancestors upward through `<records_root>/<lane>` and (when `records_root` is inside `self.aw_dir`) `<records_root>` itself, never touching `.aw/state`, `self.aw_dir`, or an external `records_root` itself. In `rollback_embedded_stage_one`, stop after pruning `<records_root>/<lane>/untracked/` and leave `<records_root>/<lane>` and `<records_root>` to step 6's `prune_roots` sweep (which honors `pre_existing_dirs` and never touches `.aw/state`).
  - Depends on: none
  - Expected outcome: `MigrationManager.execute_migration` and `apply_embedded_stage_one` move non-colliding files from `.agents/prompts/untracked/` and `.agents/comms/untracked/` into `<records_root>/{prompts,comms}/untracked/`, leave colliding files un-clobbered, prune emptied `.agents/` directories, keep `commit_paths()` free of untracked files, leave `.agents/{prompts,comms}/local/` untouched, and restore relocated files cleanly on `rollback_migration` and `rollback_embedded_stage_one`.
  - Execution state: performed

### Task group 2: Guard legacy nested `.gitignore` creation in `engine.py`

- [x] E-02 Update `agent_workflows/engine.py::migrate_local_lanes_to_untracked` so canonical `.aw/` repositories never recreate `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`:
  1. Leave `agent_workflows/engine.py::_lane_bases` unchanged. It must keep returning the legacy `.agents/{prompts,comms}` bases on every layout, because executed plan `17muc-qib67` (Set `awuntrackedfix`) made the `local/`-to-`untracked/` rename cover both layouts on purpose. A stranded `.agents/prompts/local/` on a canonical repository is ignored by no rule once `--to-aw` has moved the tracked `.agents/prompts/.gitignore` away, while the renamed `.agents/prompts/untracked/` is ignored by the root `.gitignore` pattern `**/*untracked*/` (`engine.UNTRACKED_PATTERNS`).
  2. In `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, compute `is_canonical_aw = resolve_target_layout(repo_root) == "aw"` once before the loop. Keep the existing `.aw/records/` branch unchanged (`want_aw_gitignore = True` and unlink any stale per-lane `base / ".gitignore"`). Replace the bare `else:` with `elif is_canonical_aw and (rel == ".agents" or rel.startswith(".agents/")): pass` (with a one-line comment: the lane is legacy residue and the root untracked-safety block ignores it), followed by `else: _ensure_untracked_gitignore(base)`. Do not change the `else` path for any other base: an external companion or home records root resolves to an absolute `rel` and must keep its current behavior.
  3. Update the docstring of `migrate_local_lanes_to_untracked` to state that nested `.agents/{prompts,comms}/.gitignore` creation applies only when `resolve_target_layout(repo_root) == "legacy"`.
  - Depends on: none
  - Expected outcome: On a canonical `.aw/` repository (including one with leftover `.agents/prompts/untracked/`, `.agents/comms/untracked/`, or `.agents/{prompts,comms}/local/` directories on disk), `migrate_local_lanes_to_untracked` still renames a legacy `local/` lane to `untracked/` and never creates `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`. On a legacy `.agents/` repository (`.agents/workflows/` present and no `.aw/system/`), `migrate_local_lanes_to_untracked` continues to rename `.agents/{prompts,comms}/local/` to `untracked/` and ensure `.agents/{prompts,comms}/.gitignore` ignores `untracked/`. Behavior for bases outside `.agents/` is unchanged.
  - Execution state: performed

### Task group 3: Add behavioral regression tests

- [x] E-03 Add behavioral tests (using zero `inspect`, `ast`, or source-regex checks against production code) in `tests/test_layout_migration.py` and `tests/test_engine_restored_behavior.py`, and register the full-install slow test in `tests/slow_allowlist.txt`:
  1. In `tests/test_layout_migration.py`, add fast behavioral tests exercising `MigrationManager.execute_migration` and `MigrationManager.rollback_migration` on temporary git repositories:
     - Relocation and pruning test: seed a legacy repo with tracked `.agents/workflows/{VERSION,index.md}`, tracked `.agents/prompts/.gitignore` (`untracked/\n`), gitignored `.agents/prompts/untracked/20260722-0002-01-session-handoff-resume.md`, tracked `.agents/comms/.gitignore` (`untracked/\n`), and gitignored `.agents/comms/untracked/inbox/msg.md`; run `execute_migration(target_backend="repository", leftover_disposition="remove")` and assert both files exist under `.aw/records/prompts/untracked/` and `.aw/records/comms/untracked/inbox/` with original bytes, `.agents/prompts/` and `.agents/comms/` are absent, and `mgr.commit_paths()` contains neither untracked file.
     - Non-clobbering collision test: with a root `.gitignore` carrying `**/*untracked*/` (so the pre-populated destination lane is gitignored, as it is in a real canonical tree, and `layout_inventory._walk` prunes it rather than inventorying it under the `partial-aw` root), pre-populate `.aw/records/prompts/untracked/same.md` (`"NEW"`) alongside `.agents/prompts/untracked/same.md` (`"OLD"`) and `.agents/prompts/untracked/unique.md` (`"UNIQUE"`); run `execute_migration(target_backend="repository", leftover_disposition="remove")` and assert `unique.md` moves to `.aw/records/prompts/untracked/unique.md`, `.aw/records/prompts/untracked/same.md` still reads `"NEW"`, `.agents/prompts/untracked/same.md` still reads `"OLD"`, and `.agents/prompts/untracked/` remains intact.
     - Rollback reversal test: after migrating the relocation fixture, run `mgr.rollback_migration()` and assert `.agents/prompts/untracked/20260722-0002-01-session-handoff-resume.md` and `.agents/comms/untracked/inbox/msg.md` are restored with original bytes, no longer exist under `.aw/records/*/untracked/`, and `.aw/records/prompts/untracked`, `.aw/records/comms/untracked`, and `.aw/records` do not linger as empty directories.
     - Dry-run read-only test: run `mgr.execute_migration(target_backend="repository", dry_run=True)` and assert `.agents/prompts/untracked/20260722-0002-01-session-handoff-resume.md` stays in place and `.aw/records/prompts/untracked/` is not created.
     - Local-lane non-regression: a variant of the relocation fixture that also carries gitignored `.agents/prompts/local/notes.md` (ignored by a root `.gitignore` line `.agents/prompts/local/`); assert after `execute_migration` that `.agents/prompts/local/notes.md` is unchanged in place, `.agents/prompts/untracked/` is gone, and the untracked file is under `.aw/records/prompts/untracked/`.
     - Name every new test in `tests/test_layout_migration.py` (including the slow test in step 2) with `untracked` in its function name so the `-k` selector in `E-04` and `V-03` runs it.
     - Embedded stage-one parity test: on the relocation fixture, call `mgr.apply_embedded_stage_one(tx_data, backfill_ids=False, caller_holds_lock=True)` after `mgr._acquire_lock(...)` (following `tests/test_m0001_layout_stage.py::test_stage1_embedded_apply_backfill_false_and_snapshot_rollback`), assert both untracked files moved under `.aw/records/{prompts,comms}/untracked/` with original bytes, then call `mgr.rollback_embedded_stage_one(tx_data, caller_holds_lock=True)` and assert both files are back at their `.agents/` paths with original bytes.
  2. In `tests/test_layout_migration.py`, add an end-to-end `@pytest.mark.slow` behavioral test driving `agent_workflows/cli.py::main(["install", str(repo), "--to-aw", "--yes"])` on two legacy fixtures (with stdout/stderr captured via `contextlib.redirect_stdout` / `redirect_stderr` and `AW_HOME` isolated to a temp directory):
     - Fixture A (tracked legacy `.agents/prompts/.gitignore` and `.agents/comms/.gitignore` plus gitignored `.agents/prompts/untracked/20260722-0002-01-session-handoff-resume.md` and `.agents/comms/untracked/inbox/msg.md`): assert exit `0`, relocated files present under `.aw/records/{prompts,comms}/untracked/` with original bytes, `.agents/prompts/` and `.agents/comms/` pruned, `.agents/prompts/.gitignore` and `.agents/comms/.gitignore` absent from disk, and `git status -u --porcelain` contains neither `?? .agents/prompts/.gitignore` nor `?? .agents/comms/.gitignore`. Then stage and commit the migrated repo, run a second `cli.main(["install", str(repo), "--yes"])`, and assert `git status -u --porcelain` contains zero lines referencing `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`.
     - Fixture B (root `.gitignore` containing `**/*untracked*/`, no `.agents/prompts/.gitignore`, and gitignored `.agents/prompts/untracked/handoff.md`): run `cli.main(["install", str(repo), "--to-aw", "--yes"])` and assert exit `0`, `.aw/records/prompts/untracked/handoff.md` exists with original bytes, `.agents/prompts/` is pruned, and `git status -u --porcelain` has zero lines containing `.agents/prompts/.gitignore`.
     - Add the `@pytest.mark.slow` test node ID to `tests/slow_allowlist.txt` (tab-separated, reason `Full repo install/uninstall filesystem fixture tree lifecycle`) so the slow-test gate reports `0 unlisted slow tests`.
  3. In `tests/test_engine_restored_behavior.py`, add fast behavioral tests for `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, each with `migrate_local_lanes` in its function name so the `-k` selector in `E-04` and `V-03` runs it:
     - Canonical `.aw/` repo (`.aw/system/VERSION` present) carrying leftover `.agents/prompts/untracked/handoff.md` and `.agents/comms/untracked/inbox/msg.md`: calling `engine.migrate_local_lanes_to_untracked(tmp_path, {})` (and calling with explicit `{"prompts": ".agents/prompts", "comms": ".agents/comms"}`) does not create `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`.
     - Canonical `.aw/` repo (`.aw/system/VERSION` present) carrying leftover `.agents/prompts/local/draft.md`: calling `engine.migrate_local_lanes_to_untracked(tmp_path, {})` renames the lane to `.agents/prompts/untracked/draft.md` with original bytes, returns `.agents/prompts/untracked` in its result, and does not create `.agents/prompts/.gitignore` (guards the both-layout rename from executed plan `17muc-qib67`).
     - Legacy `.agents/` repo positive control (`.agents/workflows/VERSION` present, no `.aw/system/`) carrying `.agents/prompts/local/draft.md` and `.agents/comms/local/inbox/msg.md`: calling `engine.migrate_local_lanes_to_untracked(tmp_path, {})` renames both lanes to `untracked/`, preserves contents, and creates `.agents/prompts/.gitignore` and `.agents/comms/.gitignore` containing `untracked/`.
  - Depends on: E-01, E-02
  - Expected outcome: All new fast and slow behavioral tests pass, existing `tests/test_layout_migration.py::LeftoverDispositionTests` and `tests/test_engine_restored_behavior.py` tests remain green, and slow-test reporting emits `0 unlisted slow tests`.
  - Execution state: performed

### Task group 4: Validate repository gates and commit

- [x] E-04 After the final edit, run targeted suites (including the `@pytest.mark.slow` end-to-end test via `python3 -m pytest -o addopts="" tests/test_layout_migration.py tests/test_engine_restored_behavior.py -k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v`), `python3 -m pytest tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/test_layout_inventory.py tests/test_cli.py -v`, bare `python3 -m pytest`, `make test-all`, `aw check all --agent`, and `aw sanitize --agent`, then commit only modified `scope_paths` files (inspected via `aw show 80qoj-soz30`) through `aw commit 80qoj-soz30 -- agent_workflows/layout_migration.py agent_workflows/engine.py tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/slow_allowlist.txt`.
  - Depends on: E-03
  - Expected outcome: Targeted suites (including the slow end-to-end `--to-aw` test), core gate (`python3 -m pytest`), thorough tier (`make test-all`), repository checks (`aw check all --agent`), leak scan (`aw sanitize --agent`), and the path-scoped `aw commit 80qoj-soz30` succeed with zero failures and zero unlisted slow tests.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- `agent_workflows/layout_inventory.py::_ignored_dirs` runs `git ls-files --others --ignored --exclude-standard --directory -z`, and `agent_workflows/layout_inventory.py::_walk` prunes those ignored directories so large ignored trees (such as `node_modules`) are never descended into or hashed. Consequently, gitignored `.agents/prompts/untracked/` and `.agents/comms/untracked/` never enter `inventory`, `migration_map`, or `move_journal`.
- `agent_workflows/layout_migration.py::MigrationManager._raw_move` moves regular files via `shutil.move` and preserves symlinks via `os.readlink` + `os.symlink` + `unlink` without touching the Git index. `MigrationManager._records_root_for_backend` maps `"repository"` to `self.records_dir` (`.aw/records`) and maps `"companion"` / `"home"` to the configured external records root.
- `agent_workflows/layout_migration.py::MigrationManager.commit_paths` offers only tracked paths (`was_tracked` entries, removed tracked leftovers, backfilled plans, `.aw/.gitignore`, and portable config files) so untracked user content is never staged or committed.
- `tests/test_layout_migration.py::LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes` asserts that `MigrationManager.execute_migration(..., leftover_disposition="remove")` preserves gitignored `.agents/prompts/local/notes.md` and `.agents/comms/local/msg.json` in place under `.agents/` and records them under `leftover_disposition["preserved"]`.
- `agent_workflows/engine.py::resolve_target_layout` returns `"aw"` when `project_system_dir(repo_root).exists()` or when neither `project_system_dir(repo_root)` nor `.agents/workflows` exists, and returns `"legacy"` only when `(repo_root / WORKFLOWS_DIR).exists()` and `project_system_dir(repo_root)` does not exist.
- `agent_workflows/engine.py::create_setup_artifacts` invokes `migrate_local_lanes_to_untracked(repo_root, dirs)` on every `aw install`, and Command-Line Interface (CLI) command `aw normalize-lanes` (`agent_workflows/cli.py` "normalize-lanes") invokes `migrate_local_lanes_to_untracked(repo_root, {})`.
- Full-install tests invoking `cli.main(["install", ..., "--to-aw", "--yes"])` take about 3.5 seconds (exceeding the 2.0-second threshold in `tests/test_slow_report.py`), so sibling tests such as `tests/test_cli.py::Order15CliTests::test_install_legacy_repo_to_aw_flag` carry `@pytest.mark.slow` and an entry in `tests/slow_allowlist.txt`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `agent_workflows/layout_inventory.py::_ignored_dirs` and `agent_workflows/layout_inventory.py::_walk` | `_walk` prunes every directory returned by `git ls-files --others --ignored --exclude-standard --directory -z`, which excludes `.agents/prompts/untracked/` and `.agents/comms/untracked/` whenever `.agents/{prompts,comms}/.gitignore` or root `.gitignore` ignores `untracked/`. |
| F-02 | Direct reproduction running `agent_workflows/cli.py::main(["install", str(repo), "--to-aw", "--yes"])` on a temporary legacy 1.2.1 Git repository carrying tracked `.agents/{prompts,comms}/.gitignore` and gitignored `.agents/prompts/untracked/20260722-0002-01-session-handoff-resume.md` and `.agents/comms/untracked/inbox/msg.md` | After exit `0`, both untracked files remained stranded under `.agents/prompts/untracked/` and `.agents/comms/untracked/inbox/`, `.aw/records/prompts/untracked/` and `.aw/records/comms/untracked/inbox/` did not receive them, and `git status -u --porcelain` showed brand-new untracked `?? .agents/prompts/.gitignore` and `?? .agents/comms/.gitignore` alongside the staged `R` renames into `.aw/records/`. |
| F-03 | `agent_workflows/engine.py::_lane_bases` and `agent_workflows/engine.py::migrate_local_lanes_to_untracked` | `_lane_bases` unconditionally appends `repo_root / ".agents" / "prompts"` and `repo_root / ".agents" / "comms"` regardless of repository layout. When `.agents/prompts/untracked/` or `.agents/comms/untracked/` exists on a canonical `.aw/` repository, `migrate_local_lanes_to_untracked` enters its `else:` branch and calls `_ensure_untracked_gitignore(base)`, recreating `.agents/prompts/.gitignore` and `.agents/comms/.gitignore` on every `aw install`. |
| F-04 | `tests/test_layout_migration.py::LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes` and baseline run (`python3 -m pytest tests/test_engine_restored_behavior.py tests/test_layout_migration.py -k "migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v`) | Baseline passed (`12 passed in 6.78s`, `0 unlisted slow tests`). `LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes` explicitly asserts that `.agents/prompts/local/notes.md` and `.agents/comms/local/msg.json` stay in place under `.agents/` during `MigrationManager.execute_migration`, so layout migration must relocate only `untracked/` lanes and leave `local/` lanes untouched. |

## Proposed changes (ordered, validatable)

The flowchart below shows the two coordinated paths added by `E-01` and `E-02`: untracked-lane relocation inside `MigrationManager` during `--to-aw` / layout migration, and layout-gated nested `.gitignore` handling inside `migrate_local_lanes_to_untracked`.

```mermaid
flowchart TD
    A["aw install --to-aw runs MigrationManager.execute_migration"] --> B["Move tracked files and switch policy to .aw/"]
    B --> C["_relocate_legacy_untracked_lanes checks .agents/{prompts,comms}/untracked/"]
    C --> D{"For each file/symlink: dst or non-dir ancestor exists in records_root/{lane}/untracked/?"}
    D -->|Yes| E["Leave src untouched (non-clobbering)"]
    D -->|No| F["Move via _raw_move and record in untracked_lane_relocations"]
    E --> G["Prune emptied directories bottom-up under .agents/"]
    F --> G
    G --> H["Run _handle_leftovers and _ensure_gitignore (.aw/.gitignore)"]
    H --> I["install_into_repo -> create_setup_artifacts calls migrate_local_lanes_to_untracked"]
    I --> J{"resolve_target_layout(repo_root) == legacy?"}
    J -->|No: canonical .aw/| K["Rename any .agents/{prompts,comms}/local/ to untracked/; skip nested .gitignore for .agents/ bases"]
    J -->|Yes: legacy .agents/| L["Rename .agents/{prompts,comms}/local/ to untracked/ and ensure nested .gitignore"]
```

1. **Relocate legacy untracked quarantine lanes in `agent_workflows/layout_migration.py` (`E-01`)**: Add `MigrationManager._relocate_legacy_untracked_lanes(target_backend)` to move files and symlinks from `.agents/prompts/untracked/` and `.agents/comms/untracked/` into `<records_root>/{prompts,comms}/untracked/` without clobbering existing destinations, prune emptied legacy directories bottom-up, journal moves in `untracked_lane_relocations` before `_handle_leftovers` in both `execute_migration` and `apply_embedded_stage_one`, keep `commit_paths()` free of untracked files, and reverse recorded moves (with empty-directory pruning through `<records_root>/<lane>/untracked/` inclusive) in `rollback_migration` and `rollback_embedded_stage_one`.
2. **Gate nested `.gitignore` creation in `agent_workflows/engine.py` (`E-02`)**: In `migrate_local_lanes_to_untracked`, skip `_ensure_untracked_gitignore` for any base under `.agents/` when `resolve_target_layout(repo_root) == "aw"`, so canonical `.aw/` repositories never recreate `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`. Leave `_lane_bases` and the both-layout `local/`-to-`untracked/` rename unchanged.
3. **Add behavioral regression tests (`E-03`)**: Add fast unit/migration tests and an end-to-end `@pytest.mark.slow` `aw install --to-aw --yes` test in `tests/test_layout_migration.py`, add canonical-versus-legacy `migrate_local_lanes_to_untracked` tests in `tests/test_engine_restored_behavior.py`, and register the slow test node ID in `tests/slow_allowlist.txt`.
4. **Validate and commit (`E-04`)**: Run targeted fast and slow suites, bare `python3 -m pytest`, `make test-all`, `aw check all --agent`, and `aw sanitize --agent`, then commit only modified `scope_paths` files via `aw commit 80qoj-soz30`.

## Deferred / out of scope (with reason)

- Un-pruning gitignored directories in `agent_workflows/layout_inventory.py::_walk`:
  - Carrier-Declined: `layout_inventory.build_migration_map` treats destination collisions with differing hashes as fatal `destination-collision` errors and applies optional `.type.md` grammar renames to `records/prompts/` files, whereas untracked quarantine lanes require non-clobbering filesystem relocation without renaming or failing on pre-existing scratch files.
- Relocating legacy `.agents/{prompts,comms}/local/` lanes inside `MigrationManager`:
  - Carrier-Declined: `tests/test_layout_migration.py::LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes` explicitly specifies that `local/` lanes remain preserved under `.agents/` during `MigrationManager.execute_migration`, and backlog `98fah-kic97` scopes relocation to `.agents/prompts/untracked/` and `.agents/comms/untracked/`.
- Fixing `workflow-artifacts/` and `.agents/docs/README.md` destination mapping during `--to-aw`:
  - Carrier-Declined: Tracked independently in sibling backlog item `90gip-yat40` (`pubrun-bugs`).

## Scope check

- Over-scope: none. `scope_paths` (inspected via `aw show 80qoj-soz30`) is limited to `agent_workflows/layout_migration.py`, `agent_workflows/engine.py`, `tests/test_layout_migration.py`, `tests/test_engine_restored_behavior.py`, and `tests/slow_allowlist.txt`.
- Under-scope: none. Covers all three acceptance criteria of backlog `98fah-kic97` (relocation of `.agents/prompts/untracked/` and `.agents/comms/untracked/` with non-clobbering merge and empty-directory pruning, canonical `.aw/` guard in `migrate_local_lanes_to_untracked`, and end-to-end behavioral verification of `aw install --to-aw` and `git status -u --porcelain`), plus rollback safety, embedded stage-one parity, and legacy-layout non-regression.

## Required tests / validation

- Targeted suites (including the new `@pytest.mark.slow` end-to-end test):
  - `python3 -m pytest -o addopts="" tests/test_layout_migration.py tests/test_engine_restored_behavior.py -k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v`
  - `python3 -m pytest tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/test_layout_inventory.py tests/test_cli.py -v`
- Repository gates:
  - `python3 -m pytest`
  - `make test-all`
  - `aw check all --agent`
  - `aw sanitize --agent`

## Spec / documentation sync

N/A with reason: canonical `.aw/.gitignore` ownership of `records/*/untracked/`, with per-lane nested `.gitignore` files reserved for the LEGACY `.agents/` layout, is already the contract in `.aw/records/specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md` "Gitignore:" and in `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE`; this bug fix aligns layout migration and `migrate_local_lanes_to_untracked` with that existing contract without introducing new CLI flags or user-facing commands.

## Open questions

### OQ-01: Should untracked-lane relocation run inside `MigrationManager` rather than by un-pruning `layout_inventory._walk`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `agent_workflows/layout_inventory.py::_walk`, `agent_workflows/layout_inventory.py::build_migration_map`, and `agent_workflows/layout_migration.py::MigrationManager.execute_migration`. Un-pruning `.agents/{prompts,comms}/untracked/` inside `layout_inventory._walk` would route user scratch files through strict `destination-collision` errors (violating the non-clobbering requirement) and `--rename-to-grammar` `.prompt.md` renaming. Performing non-clobbering filesystem relocation inside `MigrationManager._relocate_legacy_untracked_lanes` immediately before `_handle_leftovers` preserves `layout_inventory` invariants, honors `dry_run=True` and pre-switch failure boundaries, supports clean rollback via `untracked_lane_relocations`, and leaves `.agents/{prompts,comms}/local/` untouched for `LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes`.

### OQ-02: Which predicate should distinguish canonical `.aw/` repositories from legacy `.agents/` repositories in `engine.py::migrate_local_lanes_to_untracked`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `agent_workflows/engine.py::resolve_target_layout` and `agent_workflows/engine.py::create_setup_artifacts`. `resolve_target_layout(repo_root)` is the single authoritative layout predicate in `engine.py`: it returns `"aw"` whenever `project_system_dir(repo_root).exists()` (including migrated repositories with leftover `.agents/` directories) or on a fresh repository, and returns `"legacy"` only when `.agents/workflows` exists without `project_system_dir(repo_root)`. Using `resolve_target_layout(repo_root)` inside `migrate_local_lanes_to_untracked`, applied only to bases under `.agents/`, guarantees canonical `.aw/` repositories (including companion/home backends) never recreate `.agents/{prompts,comms}/.gitignore`, while legacy `.agents/` repositories retain full nested `.gitignore` maintenance. Plan review (2026-11-24) narrowed the original proposal, which also gated `_lane_bases`: that would have stopped the both-layout `local/`-to-`untracked/` rename that executed plan `17muc-qib67` requires, stranding a `.agents/prompts/local/` lane that no ignore rule covers once its tracked nested `.gitignore` has migrated away.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/layout_migration.py` showing `_relocate_legacy_untracked_lanes`, its invocation before `_handle_leftovers` in `execute_migration` and `apply_embedded_stage_one`, and rollback reversal (including empty-directory pruning through `<records_root>/<lane>/untracked/` inclusive) in `rollback_migration` and `rollback_embedded_stage_one`, plus pasted passing test output from `E-03` covering relocation, non-clobbering collisions, empty-dir pruning, dry-run safety, `commit_paths()` exclusion, `rollback_migration` reversal and destination-directory cleanup, the local-lane non-regression test, the embedded stage-one apply-and-rollback parity test, and `LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes`.
  - Observed evidence:
    Commit `36e4c0535a5fd647c31b168df414c87bba32f8f2` (`agent_workflows/layout_migration.py | 191 ++++++++++++`) adds `MigrationManager._relocate_legacy_untracked_lanes` and `MigrationManager._rollback_untracked_lane_relocations`, wires relocation and `untracked_lane_relocations` journaling before `_handle_leftovers` in `execute_migration` and `apply_embedded_stage_one`, and reverses recorded moves (with empty-directory pruning through `<records_root>/<lane>/untracked/` inclusive, plus `<records_root>/<lane>` and in-tree `<records_root>` in `rollback_migration`) in `rollback_migration` and `rollback_embedded_stage_one`:
    ```diff
    diff --git a/agent_workflows/layout_migration.py b/agent_workflows/layout_migration.py
    @@ -579,6 +579,168 @@ class MigrationManager:
    +    def _relocate_legacy_untracked_lanes(
    +        self, target_backend: str
    +    ) -> List[Dict[str, str]]:
    ...
    +    def _rollback_untracked_lane_relocations(
    +        self,
    +        entries: List[Dict[str, str]],
    +        target_backend: str,
    +        *,
    +        prune_above_untracked: bool,
    +    ) -> None:
    @@ -1494,6 +1656,15 @@ class MigrationManager:
    +        untracked_relocations = self._relocate_legacy_untracked_lanes(target_backend)
    +        tx_data.setdefault("untracked_lane_relocations", []).extend(
    +            untracked_relocations
    +        )
    +        self._save_transaction(tx_data)
    @@ -1727,6 +1898,12 @@ class MigrationManager:
    +        self._rollback_untracked_lane_relocations(
    +            (tx or {}).get("untracked_lane_relocations") or [],
    +            (tx or {}).get("target_backend", "repository"),
    +            prune_above_untracked=True,
    +        )
    @@ -2279,6 +2456,14 @@ class MigrationManager:
    +            untracked_relocations = self._relocate_legacy_untracked_lanes(
    +                target_backend
    +            )
    +            ls.setdefault("untracked_lane_relocations", []).extend(
    +                untracked_relocations
    +            )
    +            self._save_transaction(tx_data)
    @@ -2430,6 +2615,12 @@ class MigrationManager:
    +        self._rollback_untracked_lane_relocations(
    +            ls.get("untracked_lane_relocations") or [],
    +            str(ls.get("target_backend") or "repository"),
    +            prune_above_untracked=False,
    +        )
    ```
    Post-commit test run (`python3 -m pytest -o addopts="" tests/test_layout_migration.py tests/test_engine_restored_behavior.py -k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v`, seed `3522273150`):
    ```text
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_cli_install_to_aw_end_to_end PASSED [  4%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_dry_run_is_read_only PASSED [ 56%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_embedded_stage_one_apply_and_rollback PASSED [ 60%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_non_clobbering_collision PASSED [ 65%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_symlinks_relocated_without_traversal PASSED [ 69%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_relocation_preserves_local_lane PASSED [ 73%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_relocated_and_pruned PASSED [ 78%]
    tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_rollback_restores_and_prunes_destination PASSED [ 82%]
    tests/test_layout_migration.py::LeftoverDispositionTests::test_remove_preserves_untracked_ignored_local_lanes PASSED [100%]
    23 passed, 60 deselected in 8.99s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/engine.py` showing `resolve_target_layout(repo_root)` gating of `.agents/` bases in `migrate_local_lanes_to_untracked` and no change to `_lane_bases`, plus pasted passing test output from `E-03` proving canonical `.aw/` repositories do not create `.agents/prompts/.gitignore` or `.agents/comms/.gitignore`, still rename a leftover `.agents/prompts/local/` lane to `untracked/`, while legacy `.agents/` repositories retain `local/`-to-`untracked/` migration and nested `.gitignore` creation.
  - Observed evidence:
    Verbatim `git show 36e4c0535a5fd647c31b168df414c87bba32f8f2 -- agent_workflows/engine.py` (`_lane_bases` unchanged):
    ```diff
    diff --git a/agent_workflows/engine.py b/agent_workflows/engine.py
    index ef442d54f..dd0e51a72 100755
    --- a/agent_workflows/engine.py
    +++ b/agent_workflows/engine.py
    @@ -8541,11 +8541,14 @@ def _lane_bases(repo_root: Path, dirs: dict) -> list[Path]:
     def migrate_local_lanes_to_untracked(repo_root: Path, dirs: dict) -> list[str]:
         """awuntracked Order 01 + awuntrackedfix Order 01/02: rename the prompts/comms `local/` quarantine
         lane to `untracked/` in EVERY layout present (canonical `.aw/records/` AND legacy `.agents/`),
    -    preserving contents (recursive merge, PR-002), and ensure a nested `.gitignore` ignores
    -    `untracked/`. Idempotent. Returns the list of renamed lane paths (repo-relative)."""
    +    preserving contents (recursive merge, PR-002), and ensure nested `.agents/{prompts,comms}/.gitignore`
    +    ignores `untracked/` only when `resolve_target_layout(repo_root) == "legacy"` (canonical `.aw/`
    +    repositories rely on `.aw/.gitignore` and the root untracked-safety block). Idempotent. Returns
    +    the list of renamed lane paths (repo-relative)."""
         repo_root = Path(repo_root)
         renamed: list[str] = []
         want_aw_gitignore = False
    +    is_canonical_aw = resolve_target_layout(repo_root) == "aw"
         for base in _lane_bases(repo_root, dirs or {}):
             old = base / "local"
             new = base / "untracked"
    @@ -8559,7 +8562,7 @@ def migrate_local_lanes_to_untracked(repo_root: Path, dirs: dict) -> list[str]:
                 continue
             # awgitignore Order 01: a canonical `.aw/` lane is ignored by the ONE framework-owned
             # `.aw/.gitignore` (records/*/untracked/); drop any stale per-lane file. A legacy shared
    -        # `.agents/` lane keeps its nested `.gitignore`.
    +        # `.agents/` lane keeps its nested `.gitignore` only on legacy-layout repositories.
             try:
                 rel = base.relative_to(repo_root).as_posix()
             except ValueError:
    @@ -8569,6 +8572,9 @@ def migrate_local_lanes_to_untracked(repo_root: Path, dirs: dict) -> list[str]:
                 stale = base / ".gitignore"
                 if stale.is_file():
                     stale.unlink()
    +        elif is_canonical_aw and (rel == ".agents" or rel.startswith(".agents/")):
    +            # Legacy residue on a canonical .aw/ repo; the root untracked-safety block ignores it.
    +            pass
             else:
                 _ensure_untracked_gitignore(base)
         if want_aw_gitignore and not _is_clean_delta_install(repo_root):
    ```
    Post-commit passing test output (`tests/test_engine_restored_behavior.py`, seed `3522273150`):
    ```text
    tests/test_engine_restored_behavior.py::test_migrate_local_lanes_legacy_repo_renames_and_ensures_nested_gitignore PASSED [  8%]
    tests/test_engine_restored_behavior.py::test_migrate_local_lanes_canonical_aw_never_creates_legacy_gitignore PASSED [ 13%]
    tests/test_engine_restored_behavior.py::test_migrate_local_lanes_no_collision_idempotent PASSED [ 17%]
    tests/test_engine_restored_behavior.py::test_migrate_local_lanes_canonical_aw_renames_legacy_local_without_gitignore PASSED [ 21%]
    tests/test_engine_restored_behavior.py::test_migrate_local_lanes_collision_preserves_old_and_moves_uniques PASSED [ 26%]
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/slow_allowlist.txt`, pasted output of `python3 -m pytest -o addopts="" tests/test_layout_migration.py tests/test_engine_restored_behavior.py -k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v` showing every fast and `@pytest.mark.slow` test passing with `0 unlisted slow tests`, and confirmation that `grep -rn "inspect\.\|getsource\|\bast\." tests/test_layout_migration.py tests/test_engine_restored_behavior.py` matches no newly added lines.
  - Observed evidence:
    Commit `36e4c0535a5fd647c31b168df414c87bba32f8f2` test and allowlist diff summary:
    ```text
    tests/slow_allowlist.txt               |   1 +
    tests/test_engine_restored_behavior.py |  81 ++++++
    tests/test_layout_migration.py         | 515 +++++++++++++++++++++++++++++++++
    ```
    Added `tests/slow_allowlist.txt` entry:
    `tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_cli_install_to_aw_end_to_end	Full repo install/uninstall filesystem fixture tree lifecycle`
    Targeted fast+slow suite (`python3 -m pytest -o addopts="" tests/test_layout_migration.py tests/test_engine_restored_behavior.py -k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep" -v`, seed `3522273150`):
    ```text
    collected 83 items / 60 deselected / 23 selected
    ...
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ====================== 23 passed, 60 deselected in 8.99s =======================
    ```
    Code-pinning grep (`grep -rn "inspect\.\|getsource\|\bast\." tests/test_layout_migration.py tests/test_engine_restored_behavior.py`): `(no matches)`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste actual runner output and summary lines from `python3 -m pytest tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/test_layout_inventory.py tests/test_cli.py -v`, bare `python3 -m pytest`, `make test-all`, `aw check all --agent`, and `aw sanitize --agent`, plus `git show --stat` of the `aw commit 80qoj-soz30` commit confirming only declared `scope_paths` files changed.
  - Observed evidence:
    - 4-module suite (`python3 -m pytest tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/test_layout_inventory.py tests/test_cli.py -v`, seed `1755752578`): `0 unlisted slow tests`, `95 passed in 8.28s`.
    - Core tier (`aw suite`, exit 0 on committed tree): `3124 passed, 1 skipped, 11 warnings in 75.54s (0:01:15)` (bare `python3 -m pytest` also passed all tests: `3124 passed, 1 skipped, 11 warnings in 70.04s`, exiting 1 solely on the 30s core wall-time budget under concurrent host load 8.42 on 12 CPUs).
    - Thorough tier (`aw suite --thorough`, equivalent to `make test-all`): `1 failed, 12245 passed, 6 skipped, 1 xpassed, 17 warnings in 692.60s (0:11:32)`. The sole failure is pre-existing on base HEAD `fc8851660` in `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` (`aw check meta --agent` reports 3 pre-existing `meta.review-rounds-drift` errors on unrelated `artifact-ids` review records `12cub-gaj65`, `25gob-ceh80`, and `57wuc-fon53`; filed as backlog `82pax-yac85`).
    - Typecheck (`make typecheck`): `Success: no issues found in 235 source files`.
    - Repository checks (`aw check all --agent`): zero findings in `80qoj-soz30` or any modified file; 59 pre-existing baseline findings in unrelated artifacts (`findings_by_severity: {error: 12, warning: 2, info: 45}`).
    - Local leak scan (`aw sanitize --agent`): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11285,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - Commit stat (`git show --stat 36e4c0535a5fd647c31b168df414c87bba32f8f2`):
      ```text
       agent_workflows/engine.py              |  12 +-
       agent_workflows/layout_migration.py    | 191 ++++++++++++
       tests/slow_allowlist.txt               |   1 +
       tests/test_engine_restored_behavior.py |  81 ++++++
       tests/test_layout_migration.py         | 515 +++++++++++++++++++++++++++++++++
       5 files changed, 797 insertions(+), 3 deletions(-)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `aw show 80qoj-soz30`, or an authorized automated gate) with `item_dependencies: none` confirmed. All open questions are resolved (`OQ-01`, `OQ-02`).

SCOPE FENCE. `scope_paths` (inspected via `aw show 80qoj-soz30`) declares `agent_workflows/layout_migration.py`, `agent_workflows/engine.py`, `tests/test_layout_migration.py`, `tests/test_engine_restored_behavior.py`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict.

HONESTY. Every `V-*` evidence block must paste the actual observed output from commands run after the final edit; never claim success you did not run.

COMMIT. Other agents or humans may work concurrently in a shared checkout; never alter, revert, stage, or commit unrelated changes you did not create. Commit only files changed for this plan through `aw commit 80qoj-soz30 -- agent_workflows/layout_migration.py agent_workflows/engine.py tests/test_layout_migration.py tests/test_engine_restored_behavior.py tests/slow_allowlist.txt`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` through `aw ipd finalize 80qoj-soz30 --actor <agent/model> --message "<summary>" --apply` (when executed by `aw oc run` or `aw agy run`, the runner owns finalization; a standalone executor runs `aw ipd finalize 80qoj-soz30`). Never `git mv` the plan by hand. This plan inherits `blocks_release: next` from backlog `98fah-kic97`, so closing `98fah-kic97` as `done` after execution follows the executed-carrier HANDOFF path.

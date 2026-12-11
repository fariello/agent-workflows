---
id: 86xok-kab66
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/86xok-kab66.jsonl; use `aw show 86xok-kab66`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

`aw install` deletes tracked per-lane `.gitignore` files but does not stage the deletions or include them in the installer sync commit. The working tree is left dirty after the installer reports success. This violates the installer rule that an install must not leave unreported changes behind.

## Observed behavior

- Version: agent-workflows `1.1.1.dev17087+g3a07a5035`.
- Repository: a consumer repository, updated with `aw install`.
- The installer created sync commit `c9d3dc13` ("agent-workflows: sync via installer") at 2026-12-10 23:28:36 -0500.
- After that commit, `git status` reported two deleted tracked files: the legacy per-lane `.gitignore` files under `.aw/records/prompts/` and `.aw/records/comms/`. Each file contained `local/`.
- The modification times of `.aw/records/prompts` (23:28:34.157), `.aw/records/comms` (23:28:34.158), and `.aw/setup-repo-needed.md` (23:28:34.474) match the installer run. The deletions came from the installer.

The deletion itself is correct. `.aw/.gitignore` already ignores `records/*/untracked/`, which replaces the per-lane files. The defect is that the installer deletes the files without telling git or the commit step.

## Root cause

The call chain is in `agent_workflows/engine.py`:

1. `_install_into_repo_impl` calls `create_setup_artifacts`.
2. `create_setup_artifacts` calls `migrate_local_lanes_to_untracked(repo_root, dirs)` and discards the return value.
3. In `migrate_local_lanes_to_untracked`, the branch for a lane under `.aw/records/` calls `stale.unlink()` on `base / ".gitignore"`. It does not stage the removal, and it does not add the removed path to its return value. The return value lists only the renamed `local/` to `untracked/` lanes.
4. `prompt_and_run_commit` builds its path-scoped commit list from the artifacts, installed files, pruned files, agent instruction status, the root `.gitignore`, and `.aw/.gitignore`. The unlinked per-lane files are in none of these lists. The installer sync commit therefore omits the deletions, and `print_summary` does not report them.

## Required change

1. `migrate_local_lanes_to_untracked` must report every per-lane `.gitignore` file it removes, as a repository-relative path.
2. The installer must pass those paths to the commit step (for example through the pruned list or the extra commit paths) so that `prompt_and_run_commit` stages and commits the deletions in the installer sync commit.
3. `print_summary` must list the removed files.
4. When the installer runs without committing (for example with commits declined or disabled), it must still report the removed files so the operator can see the pending deletions.

## Acceptance criteria

1. A behavioral test creates a temporary git repository with tracked `.aw/records/prompts/.gitignore` and `.aw/records/comms/.gitignore` files containing `local/`, runs the installer with commit enabled, and asserts:
   - both files are absent from the working tree;
   - the installer sync commit contains both deletions;
   - `git status --porcelain` is empty afterwards.
2. The same test with commit disabled asserts that the installer output names both removed files.
3. A rerun of the installer on the already-migrated repository changes nothing and leaves `git status --porcelain` empty.
4. The full test suite passes (`python3 -m pytest`).

## Local workaround

In an affected repository, commit the two deletions by hand. The deletions are safe because `.aw/.gitignore` already ignores `records/*/untracked/`.

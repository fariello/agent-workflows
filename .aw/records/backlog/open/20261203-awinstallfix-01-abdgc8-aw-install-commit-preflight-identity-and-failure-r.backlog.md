- Id: abdgc8
- Status: open
- Set: awinstallfix
- Work-Kind: bug
- Priority: high
- Summary: aw install: add git commit pre-flight checks, missing identity recovery, dirty-index isolation, and classified failure handling
- Short-Description: aw install: add git commit pre-flight checks, missing identity recovery, dirty-index isolation, and classified failure handling
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 created (aw backlog): aw install: add git commit pre-flight checks, missing identity recovery, dirty-index isolation, and classified failure handling

## Problem

The `aw install` post-install git commit step in `agent_workflows/engine.py::prompt_and_run_commit` has failed across all 7 recent real-world runs on different machines and repositories (0% success rate). On a fresh machine with no `~/.gitconfig`, `aw install .` staged 414 installed files, prompted to commit, and failed:

```text
Would you like the installer to commit these changes? [Y/n]
Committing changes...
Author identity unknown
fatal: unable to auto-detect email address (got '<user>@<host>.(none)')
Error: git commit failed.
Changes are STAGED but NOT committed.
```

`agent_workflows/engine.py::prompt_and_run_commit` currently asks the user whether to commit after the installer has already mutated the git index (`_stage_installed_file` / `_stage_installed_files_batch`) and executes `subprocess.run(["git", "commit", "-m", ident.message, "--"] + paths_list)` without capturing stderr, without running commit pre-flight checks, and without offering recovery on failure. Meanwhile, `agent_workflows/git_commit_helper.py::agent_commit_identity` never sets author identity, so git aborts when `user.name` or `user.email` is unset.

Real-world failure modes not handled today:

1. **Missing git author identity:** `user.name` and/or `user.email` are unset globally and locally, causing `git var GIT_AUTHOR_IDENT` / `git var GIT_COMMITTER_IDENT` and `git commit` to fail.
2. **Pre-existing dirty index or unrelated staged changes:** staging installer files into an already-dirty index mixes newly installed files with unrelated staged work, and failing or declining leaves hundreds of installer files mixed into the index.
3. **Repository, hook, and signing blockers:** failing `pre-commit` or `commit-msg` hooks, `commit.gpgsign=true` failing in non-interactive or headless shells, unresolved merge, rebase, or cherry-pick state (`MERGE_HEAD`, `REBASE_HEAD`, `CHERRY_PICK_HEAD`), or a target directory that is not a git repository or has no initial commit (unborn `HEAD`).
4. **Messy failure state:** `prompt_and_run_commit` leaves hundreds of newly installed files staged in the index with only a generic `"Error: git commit failed."` and `"Changes are STAGED but NOT committed."` message and no guided recovery, unstage option, or retry.

## Relationship to existing records

- Open backlog item `zvyo35` (Set `awinstallfix`, `Blocks-Release: next`) covers only the no-op upgrade case where `.aw/system/managed-sections.json` is written unchanged and offered for commit (`nothing to commit`). It does not cover missing git identity, dirty-index isolation, mid-merge/rebase/cherry-pick guards, hook/GPG/lockfile failure classification, or failed-commit recovery.
- Closed backlog item `ttr3b9` and executed plan `gzsfqn` narrowed `files_to_commit` via `git status --porcelain` and aligned post-install summary wording, but left `prompt_and_run_commit` without pre-flight commit checks, stderr classification, or recovery.
- Executed plan `ysuonq` routed `aw install` through `agent_workflows/engine.py::run_git_diagnostics` for pre-install dirty/behind branch sync warnings, not commit readiness or post-install commit recovery.

## Required workflow

```mermaid
flowchart TD
    S["Post-install commit step begins"] --> P{"Git pre-flight: valid repo, not mid-merge/rebase/cherry-pick?"}
    P -->|"No"| SK["Skip commit cleanly with actionable status"]
    P -->|"Yes"| D{"Unrelated staged changes in index?"}
    D -->|"Yes"| W["Warn user and restrict commit to installed paths via --only"]
    D -->|"No"| I{"Author and committer identity resolvable?"}
    W --> I
    I -->|"No (interactive TTY)"| R{"Prompt for name/email (local, global, or this commit) or skip?"}
    I -->|"No (non-interactive / --yes)"| F["Skip commit or fail fast with exact missing git config"]
    R -->|"Provide identity"| C["Run git commit --only -- <installed-paths> capturing stderr"]
    R -->|"Skip"| M["Print copy-pasteable git config and git commit commands"]
    I -->|"Yes"| C
    C --> O{"Commit succeeded?"}
    O -->|"Yes"| OK["Report committed short SHA"]
    O -->|"No"| CL["Classify stderr (identity, hook, GPG, nothing-to-commit, lockfile) and offer unstage or exact retry command"]
```

## Required outcome

1. **Pre-flight checks before prompting or staging for commit:**
   - Verify the target is a valid git working tree and is not mid-merge, mid-rebase, or mid-cherry-pick (`MERGE_HEAD`, `REBASE_HEAD`, `rebase-merge`, `rebase-apply`, `CHERRY_PICK_HEAD`). Handle unborn `HEAD` (no initial commit) cleanly.
   - Verify git author and committer identity is resolvable (for example via `git var GIT_AUTHOR_IDENT` and `git var GIT_COMMITTER_IDENT`, or `git config user.name` and `git config user.email`) before prompting to commit.
   - Detect pre-existing unrelated staged changes in the index. When unrelated staged changes exist, warn the user clearly and restrict the commit to the exact paths written or modified by `aw install` using `git commit --only -- <installed-paths>` so unrelated staged work is never swept into the installer commit.
2. **Interactive and non-interactive recovery when git identity is missing:**
   - In an interactive TTY when `user.name` or `user.email` is missing, detect it before running `git commit` and offer either:
     - prompting for name and email (with options to save `--local`, save `--global`, or apply for this commit only via `git -c user.name=... -c user.email=...`), or
     - skipping the commit cleanly while printing exact, copy-pasteable `git config` and `git commit` commands (without leaving a generic failed-commit error).
   - In non-interactive mode (`--yes` or non-TTY), fail fast or skip the commit cleanly with a structured warning naming the exact missing config key (`user.name` and/or `user.email`).
3. **Graceful handling and classification of commit failures:**
   - Capture stderr (and stdout where git writes hook output) from `git commit` and classify failure causes: missing identity, hook rejection (`pre-commit` / `commit-msg`), GPG signing failure (`commit.gpgsign`), nothing to commit, and index lockfile conflict (`.git/index.lock`). Print a specific, actionable recovery message for each class instead of a generic error.
   - Commit only the files written or modified by `aw install` (never `git add -A` and never sweeping unrelated tracked changes).
   - When `git commit` fails, offer to unstage only the files staged by `aw install` (preserving any pre-existing unrelated staged entries) or print the exact command to complete the commit once the blocker is resolved.
4. **Automated tests:**
   - Add behavioral tests covering `aw install` commit handling under:
     - (a) missing `user.name` and/or `user.email` (isolated `HOME` and `GIT_CONFIG_GLOBAL=/dev/null`, both interactive and non-interactive);
     - (b) pre-existing unrelated staged files in the target repository (verifying unrelated files remain staged and excluded from the installer commit);
     - (c) a failing `pre-commit` hook (verifying classified recovery output and safe unstage/retry handling);
     - (d) happy-path commit verifying only `aw`-managed paths are included in the resulting commit.

## Acceptance criteria

- Running `aw install` on a repository with no git identity configured never stages files only to crash with raw `"Author identity unknown"` and `"Error: git commit failed."`; interactive runs offer guided identity setup or clean skip, and non-interactive runs emit a clear warning naming the missing config.
- Running `aw install` on a repository with pre-existing unrelated staged files warns clearly and commits only the exact `aw`-installed paths via `--only`, leaving unrelated staged files untouched.
- Mid-merge, mid-rebase, mid-cherry-pick, non-git targets, unborn `HEAD`, hook failures, GPG signing failures, and lockfile conflicts are detected or classified with actionable recovery instructions and safe unstage support for `aw`-staged paths.
- All four automated test scenarios (a)-(d) pass alongside existing installer test suites (`tests/test_engine.py`, `tests/test_cli_install.py` and siblings).

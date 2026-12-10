---
id: 76zep-wah71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/76zep-wah71.jsonl; use `aw show 76zep-wah71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add git commit pre-flight checks, identity recovery, dirty-index isolation, and classified failure handling to aw install

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) graduates backlog item `90key-jon69` (`.aw/records/backlog/graduated/20261203-awinstallfix-01-90key-jon69-aw-install-commit-preflight-identity-and-failure-r.backlog.md`). It hardens the post-install git commit step in `agent_workflows/engine.py::prompt_and_run_commit` by introducing a dedicated helper module `agent_workflows/install_commit.py`. The new helpers perform git commit pre-flight checks, isolate installer commits from unrelated staged changes via `git commit --only`, guide interactive recovery or skip cleanly when git identity is missing, classify captured commit failures with safe path-scoped unstaging, and are verified by behavioral tests in `tests/test_install_commit.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement git commit pre-flight, identity, classification, and unstage helpers

- [x] E-01 Create `agent_workflows/install_commit.py` implementing the post-install git commit pre-flight probe, identity resolution and configuration helper, commit failure classifier, command formatter, and safe path-scoped unstage helper.
  1. Define immutable data structures and failure-class constants:
     - `CommitPreflight` dataclass with fields `is_git_worktree: bool`, `in_progress_op: Optional[str]` (`"merge"`, `"rebase"`, `"cherry-pick"`, or `None`), `in_progress_marker: Optional[str]`, `unborn_head: bool`, `unrelated_staged: tuple[str, ...]`, `identity_ok: bool`, `missing_identity_keys: tuple[str, ...]` (subset of `("user.name", "user.email")`), `author_name: Optional[str]`, `author_email: Optional[str]`, and `identity_detail: str`.
     - Failure-class constants: `FAIL_NOTHING_TO_COMMIT = "nothing_to_commit"`, `FAIL_IDENTITY = "identity"`, `FAIL_HOOK = "hook"`, `FAIL_GPG = "gpg"`, `FAIL_LOCKFILE = "lockfile"`, and `FAIL_OTHER = "other"`.
     - `CommitFailureClassification` dataclass with fields `kind: str`, `summary: str`, `recovery_steps: tuple[str, ...]`, and `raw_output: str`.
  2. Implement `check_commit_preflight(repo_root: Path, target_paths: Sequence[str], *, env: Optional[Mapping[str, str]] = None) -> CommitPreflight`:
     - Verify `repo_root` is a valid git working tree via `git -C <repo_root> rev-parse --is-inside-work-tree` returning exit code `0` and stdout `"true"`. If not, return immediately with `is_git_worktree=False`.
     - Detect in-progress repository operations in one worktree-safe subprocess call: `git -C <repo_root> rev-parse --git-path MERGE_HEAD --git-path REBASE_HEAD --git-path rebase-merge --git-path rebase-apply --git-path CHERRY_PICK_HEAD`. Resolve each relative path against `repo_root` and check existence in order: `MERGE_HEAD` maps to `"merge"`, `REBASE_HEAD` / `rebase-merge` / `rebase-apply` map to `"rebase"`, and `CHERRY_PICK_HEAD` maps to `"cherry-pick"`.
     - Detect unborn `HEAD` via `git -C <repo_root> rev-parse --verify --quiet HEAD` (`unborn_head = (returncode != 0)`). Treat unborn `HEAD` as valid and non-blocking.
     - Read currently staged paths via rename-aware `git -C <repo_root> --no-optional-locks diff --name-status --cached -z` (which works on both born and unborn `HEAD`, parsing `R<score>\0<old>\0<new>` and `C<score>\0<old>\0<new>` records into both paths, matching `agent_workflows/git_commit_helper.py::_staged_paths_with_status`). Normalize `target_paths` to POSIX forward slashes (`p.replace("\\", "/")`, stripping any leading `./` prefix without stripping `.aw/...`) and compute `unrelated_staged = tuple(sorted(set(staged_paths) - normalized_targets))`.
     - Probe author and committer identity using `effective_env = dict(os.environ if env is None else env)`:
       - Resolve explicit author name from non-empty `effective_env.get("GIT_AUTHOR_NAME")` or `git -C <repo_root> config --get user.name` (run with `effective_env`), and explicit committer name from non-empty `effective_env.get("GIT_COMMITTER_NAME")` or `user.name`.
       - Resolve explicit author email from non-empty `effective_env.get("GIT_AUTHOR_EMAIL")` or `git -C <repo_root> config --get user.email` (run with `effective_env`), and explicit committer email from non-empty `effective_env.get("GIT_COMMITTER_EMAIL")` or `user.email`.
       - Run `git -C <repo_root> var GIT_AUTHOR_IDENT` and `git -C <repo_root> var GIT_COMMITTER_IDENT` with `effective_env`.
       - Record `"user.name"` in `missing_identity_keys` when either explicit author name or explicit committer name is absent (or when `git var` fails on empty/missing name), and record `"user.email"` when either explicit author email or explicit committer email is absent (or when `git var` fails on email). Set `identity_ok = (not missing_identity_keys) and (author_var_rc == 0) and (committer_var_rc == 0)`. If `not identity_ok` and `missing_identity_keys` would otherwise be empty, populate it with whichever of `("user.name", "user.email")` are absent from `git config --get` (or both if neither is absent) so `not identity_ok` always yields a non-empty `missing_identity_keys`.
       - Note: checking explicit `user.name` and `user.email` alongside `git var` prevents false positives on hosts whose Fully Qualified Domain Name (FQDN) and operating-system user-account (GECOS) fields allow `git var` to synthesize an unconfigured identity even when `HOME` and `GIT_CONFIG_GLOBAL=/dev/null` leave git config empty.
  3. Implement identity helpers:
     - `validate_identity_value(value: str) -> Optional[str]`: strip surrounding whitespace; return `None` if empty or if the string contains `\r`, `\n`, `\x00`, `<`, or `>`.
     - `configure_git_identity(repo_root: Path, *, scope: str, name: Optional[str], email: Optional[str], env: Optional[Mapping[str, str]] = None) -> tuple[bool, str]`: validate `scope in ("local", "global")` and execute `git -C <repo_root> config --local -- <key> <value>` or `git config --global -- <key> <value>` (passing `env` so test-isolated `HOME` and `GIT_CONFIG_GLOBAL` are honored, and using `--` before `<key>` so values beginning with `-` cannot be parsed as git flags) for each non-empty field; return `(True, "")` on success or `(False, stderr)` on failure.
     - `build_one_shot_identity_args(name: Optional[str], email: Optional[str]) -> list[str]`: return `["-c", f"user.name={name}", ...]` and `["-c", f"user.email={email}"]` for each non-empty field so the caller can pass them between `"git"` and `"commit"` without mutating any git config file.
  4. Implement `classify_commit_failure(returncode: int, stdout: str, stderr: str, repo_root: Path, *, env: Optional[Mapping[str, str]] = None) -> CommitFailureClassification`:
     - Combine `stderr` and `stdout` into `raw_output` and inspect lowercase text in deterministic priority order:
       1. `FAIL_NOTHING_TO_COMMIT`: matches `"nothing to commit"`, `"nothing added to commit"`, or `"no changes added to commit"`.
       2. `FAIL_LOCKFILE`: matches `"index.lock"` (for example `"unable to create ... index.lock"`). Resolve the actual lockfile path via `git -C <repo_root> rev-parse --git-path index.lock` and include it in recovery steps with a warning to verify no other git process is running before removing a stale lockfile.
       3. `FAIL_IDENTITY`: matches `"author identity unknown"`, `"committer identity unknown"`, `"please tell me who you are"`, `"unable to auto-detect email"`, `"unable to auto-detect name"`, or `"empty ident name"`.
       4. `FAIL_GPG`: matches `"gpg failed to sign"`, `"failed to write commit object"`, `"gpg: signing failed"`, `"no secret key"`, or `"pinentry"`. Include recovery steps covering `gpg-agent`/pinentry/signing key checks and the `git -c commit.gpgsign=false commit --only ...` option when an unsigned commit is acceptable.
       5. `FAIL_HOOK`: matches explicit hook markers (`"pre-commit"`, `"commit-msg"`, `"hook id:"`, `"files were modified by this hook"`, `"hooks/pre-commit"`, `"hooks/commit-msg"`) OR `returncode == 1` with no conflicting git `fatal:` line when an executable `pre-commit` or `commit-msg` hook exists in the repository's resolved hooks directory (`git config --get core.hooksPath` resolved relative to `repo_root` if set, else `git rev-parse --git-path hooks`).
       6. `FAIL_OTHER`: fallback that preserves `raw_output` verbatim and instructs the user to resolve the reported error and retry.
  5. Implement command-formatting and safe unstage helpers:
     - `quote_paths(paths: Sequence[str]) -> str`: format `paths` with `shlex.quote` when a path contains whitespace or shell metacharacters (matching existing quoting style for clean paths).
     - `format_manual_commit_command(paths: Sequence[str], *, message: str = "agent-workflows: sync via installer", only: bool = True) -> str`: return the exact copy-pasteable `git commit [--only] -m "<message>" -- <quoted-paths>` command.
     - `format_unstage_command(paths: Sequence[str]) -> str`: return `git reset -- <quoted-paths>`.
     - `format_identity_config_commands(missing_keys: Sequence[str], *, scope: str = "--local") -> list[str]`: return exact `git config <scope> user.name "Your Name"` and/or `git config <scope> user.email "you@example.com"` commands for only the missing keys.
     - `unstage_paths(repo_root: Path, paths: Sequence[str], *, env: Optional[Mapping[str, str]] = None) -> tuple[bool, str]`: unstage ONLY `paths` in chunks of 500 via `git -C <repo_root> reset --quiet -- <chunk>` (which works on both born and unborn `HEAD` and leaves all unrelated staged paths untouched). Never invoke `git reset` without explicit pathspecs.
  - Depends on: none
  - Expected outcome: `agent_workflows/install_commit.py` exists with clean stdlib-only imports (plus sibling package helpers if needed, never importing `cli`), exports all pre-flight, identity, failure-classification, formatting, and safe-unstage helpers, and handles normal repositories, linked worktrees, and unborn `HEAD` repositories without unhandled exceptions.
  - Execution state: performed

### Task group 2: Integrate pre-flight checks, identity recovery, `--only` isolation, and classified failure recovery into `engine.py`

- [x] E-02 Update `agent_workflows/engine.py::prompt_and_run_commit` to run commit pre-flight checks, warn and isolate commits with `--only` when unrelated staged changes exist, guide missing-identity recovery or clean skip, capture and classify `git commit` failures, and offer safe path-scoped unstaging.
  1. Preserve the exact public signature and `None` return type of `agent_workflows/engine.py::prompt_and_run_commit` so all callers (`agent_workflows/engine.py::run`, `agent_workflows/cli.py::_install_one_impl`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`) remain compatible.
  2. Keep the existing `files_to_commit` collection and `git status --porcelain` filtering intact; return immediately when `not use_git or plan.dry_run or not files_to_commit`.
  3. Run pre-flight checks via `install_commit.check_commit_preflight(Path(plan.repo_root), paths_list, env=probe_env)` where `probe_env` merges `os.environ` with `ident.env` from `git_commit_helper.agent_commit_identity(Path(plan.repo_root), message="agent-workflows: sync via installer")`:
     - **Invalid git worktree (`not preflight.is_git_worktree`)**: print an actionable skip notice explaining that the target is not a valid git working tree and return without calling `git commit`.
     - **In-progress git operation (`preflight.in_progress_op is not None`)**: print an actionable warning to `stderr` naming the active operation (`merge`, `rebase`, or `cherry-pick`) and marker (`MERGE_HEAD`, `REBASE_HEAD`, `rebase-merge`, `rebase-apply`, or `CHERRY_PICK_HEAD`), advise finishing or aborting that operation before committing installer files, print the copy-pasteable `git reset -- <paths>` and `git commit --only` commands, offer interactive `[y/N]` safe unstaging of ONLY `paths_list` when `is_interactive_session(plan)` is `True`, and return without calling `git commit`.
     - **Pre-existing unrelated staged changes (`preflight.unrelated_staged`)**: print a clear warning before prompting or committing that names the count and up to 5 sample paths (plus `(+N more)` if more than 5 exist) and states that the installer will restrict its commit to `aw`-installed paths via `git commit --only` so unrelated staged work stays untouched.
  4. Handle missing git identity (`not preflight.identity_ok`) BEFORE printing `"Would you like the installer to commit these changes? [Y/n]"` and BEFORE calling `git commit`:
     - Print the exact missing config key(s) (`user.name` and/or `user.email`).
     - **Interactive terminal (TTY) (`is_interactive_session(plan)` is `True`)**:
       - Display the recovery menu:
         - `[1]` Enter name/email and save for this repository (`git config --local`)
         - `[2]` Enter name/email and save globally (`git config --global`)
         - `[3]` Enter name/email for this commit only (`git -c user.name=... -c user.email=...`)
         - `[4]` Skip commit (default on empty input or `EOFError`)
       - If the user picks `[1]`, `[2]`, or `[3]`:
         - Prompt only for the missing key(s) (using `preflight.author_name` / `preflight.author_email` for any key already set). Validate each entered value with `install_commit.validate_identity_value`; if `validate_identity_value` returns `None` (blank input or rejected characters such as `<`, `>`, or control characters) or if `EOFError` occurs on a required field, print why any non-blank value was rejected and treat as clean skip (never passing `None` into `configure_git_identity` or `build_one_shot_identity_args`).
         - For `[1]` or `[2]`, call `install_commit.configure_git_identity(..., scope="local"|"global")` with only the newly entered missing key(s) (so an already-configured global key is not copied unnecessarily into `--local`); if config write fails, print the error to `stderr` and fall back to clean skip. On success, recompute `ident = git_commit_helper.agent_commit_identity(Path(plan.repo_root), message="agent-workflows: sync via installer")` so the saved identity populates committer tagging.
         - For `[3]`, build `one_shot_args = install_commit.build_one_shot_identity_args(chosen_name, chosen_email)` without writing any git config file.
         - Proceed directly to committing (no redundant second yes/no commit prompt).
       - If the user picks `[4]` (or skips on blank/EOF):
         - Print exact copy-pasteable `git config` commands (`install_commit.format_identity_config_commands`) and exact `git commit --only` command (`install_commit.format_manual_commit_command`), plus the safe unstage command (`install_commit.format_unstage_command`). Do NOT call `git commit` and do NOT print `"Error: git commit failed."` or `"Author identity unknown"`. Return cleanly.
     - **Non-interactive mode (`plan.yes` is `True` OR `not term.is_interactive()`)**:
       - Never prompt on `input()` and never call `git commit`.
       - Emit a structured warning to `stderr` naming the exact missing config key(s) (`user.name` and/or `user.email`), print exact copy-pasteable `git config` and `git commit --only` commands, and return cleanly without printing `"Error: git commit failed."`.
  5. Handle the normal prompt, commit execution, and classified failure recovery when `preflight.identity_ok` is `True` (or after interactive identity setup):
     - If identity was already valid, print the existing `Ready to commit framework sync changes:` list and run the existing interactive `[Y/n]` prompt when `is_interactive_session(plan)` is `True`.
     - If committing (`plan.yes`, user answered yes, or user just provided identity interactively):
       - Build `cmd = ["git", *one_shot_args, "commit", "--only", "-m", ident.message, "--", *paths_list]`.
       - Merge `os.environ` with `ident.env` and execute `subprocess.run(cmd, cwd=str(plan.repo_root), shell=False, env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")`.
       - On `res.returncode == 0`: read short SHA via `git -C <repo_root> rev-parse --short HEAD` and print `term.colorize(f"Changes committed: {short_sha}", "green")`.
       - On `res.returncode != 0`:
         - Call `failure = install_commit.classify_commit_failure(res.returncode, res.stdout, res.stderr, Path(plan.repo_root), env=run_env)`.
         - If `failure.kind == install_commit.FAIL_NOTHING_TO_COMMIT`: print a clean informational notice (no red error, no unstage prompt) and return.
         - Otherwise, print the classified failure heading (`failure.summary`) to `stderr`, print the captured hook/git output (`failure.raw_output`) when non-empty, print each actionable recovery step in `failure.recovery_steps`, and print the exact copy-pasteable retry command (`install_commit.format_manual_commit_command(paths_list)`).
         - When `is_interactive_session(plan)` is `True`: prompt `"Unstage only the installer-staged files (leaving any unrelated staged changes intact)? [y/N] "` (default `N` on empty/`EOFError`). If the user answers `y`/`yes`, call `ok, err = install_commit.unstage_paths(Path(plan.repo_root), paths_list, env=run_env)`. When `ok` is `True`, report the unstaged file count (noting that unrelated staged changes were preserved when `preflight.unrelated_staged` is non-empty) and print the exact re-stage + commit command (`git add -- <quoted-paths> && git commit --only ...`). When `ok` is `False` (for example when `.git/index.lock` also blocks `git reset`), print `err` to `stderr` and print `install_commit.format_unstage_command(paths_list)` instead of claiming files were unstaged. If declined, report that installer files remain staged for retry.
         - When non-interactive (`plan.yes` or non-TTY): do not prompt; print the exact copy-pasteable safe unstage command (`install_commit.format_unstage_command(paths_list)`) alongside the retry command.
     - If declined (valid identity, `not plan.yes`, and user answered no or session is non-interactive):
       - Preserve exact backward-compatible output when `preflight.unrelated_staged` is empty (`"Changes are STAGED but NOT committed."` and `'  git commit -m "sync agent-workflows" -- <quoted-paths>'`, required by `tests/test_install_report_truth.py::test_decline_path_in_prompt_and_run_commit`).
       - When `preflight.unrelated_staged` is non-empty, emit `--only` in the manual command (`'  git commit --only -m "sync agent-workflows" -- <quoted-paths>'`) so manual execution also protects unrelated staged work.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/engine.py::prompt_and_run_commit` delegates pre-flight, identity recovery, failure classification, and safe path-scoped unstaging to `agent_workflows/install_commit.py`, always commits with `--only`, never crashes with raw `"Author identity unknown"` / `"Error: git commit failed."`, and keeps all existing callers and regression tests green.
  - Execution state: performed

### Task group 3: Add behavioral tests covering all required commit scenarios and edge cases

- [x] E-03 Create `tests/test_install_commit.py` with behavioral tests exercising real temporary git repositories and subprocesses for all required scenarios (a) through (d), pre-flight blockers, and failure classes.
  1. Write all tests as behavioral assertions on real git repository state, command outputs, and exit codes (no source-code inspection via `inspect`, `ast`, regex, or line counting).
  2. Build an isolated test-environment helper that strips `GIT_AUTHOR_*`, `GIT_COMMITTER_*`, `CI`, and `AW_NONINTERACTIVE` as needed, sets `HOME` to a clean temporary directory, sets `GIT_CONFIG_GLOBAL=/dev/null` (or a writable temp file when testing `--global` save), and sets `GIT_CONFIG_SYSTEM=/dev/null`.
  3. Cover **Scenario (a) - Missing `user.name` and/or `user.email`**:
     - Non-interactive (`--yes` and non-TTY) via `prompt_and_run_commit` and via end-to-end `aw install . --preset private-target -y --no-interactive` with both keys missing and with only `user.email` missing: verify exit code `0`, structured warning naming the exact missing config key(s) (`user.name` and/or `user.email`), copy-pasteable `git config` and `git commit --only` commands, and absence of `"Author identity unknown"` and `"Error: git commit failed."`.
     - Interactive TTY recovery menu:
       - Option `[1]` (`--local`): commits cleanly, `git log -1 --format=%an <%ae>` matches entered values, and `git config --local --get user.name` / `user.email` persist in the target repository.
       - Option `[2]` (`--global`): commits cleanly and writes the entered values to the isolated temp global config file without touching the real user's `~/.gitconfig`.
       - Option `[3]` (one-shot `-c`): commits cleanly with the entered author identity while both `git config --local` and isolated global config remain unset.
       - Option `[4]` (skip) and `EOFError`: skips cleanly with copy-pasteable `git config` and `git commit --only` commands, no commit created, and no `"Error: git commit failed."`.
  4. Cover **Scenario (b) - Pre-existing unrelated staged files**:
     - Test both a normal repository (with an initial commit) and an unborn-`HEAD` repository where an unrelated file (for example `unrelated_feature.txt`) is already staged in the index before `aw install` / `prompt_and_run_commit` runs.
     - Assert that output warns about unrelated staged changes, the resulting commit (`git diff-tree --root --no-commit-id --name-only -r HEAD` or `git show --name-only --format= HEAD`, using `--root` so unborn-`HEAD` root commits are not reported empty) contains ONLY the `aw`-installed paths and does NOT contain `unrelated_feature.txt`, and `git diff --cached --name-only` STILL contains `unrelated_feature.txt` after the commit.
  5. Cover **Scenario (c) - Failing `pre-commit` (and `commit-msg`) hook**:
     - Install an executable `.git/hooks/pre-commit` script (guarded with `@pytest.mark.skipif(os.name == "nt", ...)` for POSIX shell hook execution, plus direct cross-platform unit tests of `classify_commit_failure` for hook output) in a repo that also has a pre-existing unrelated staged file (`unrelated.txt`).
     - Assert classified hook failure output (including the hook's custom output), copy-pasteable retry command, and no generic bare `"Error: git commit failed."`.
     - Assert interactive unstage (`y`) unstages ONLY the `aw`-installed paths (leaving `unrelated.txt` staged in `git diff --cached --name-only`) and prints the re-stage + commit recovery command; assert interactive decline (`n`) leaves installer paths staged; assert non-interactive mode never calls `input()` and prints both retry and `git reset --` commands.
  6. Cover **Scenario (d) - Happy-path end-to-end `aw install` commit**:
     - Run end-to-end `aw install . --preset private-target -y --no-interactive` on a clean git repository with valid git identity plus an unrelated modified tracked file (`app.py`) and an unrelated untracked file (`scratch.txt`).
     - Assert exit code `0`, `"Changes committed: <short sha>"` in output, `git diff-tree --no-commit-id --name-only -r HEAD` contains ONLY `aw`-managed paths (never `app.py` or `scratch.txt`), and `app.py` and `scratch.txt` retain their exact pre-install status and content.
  7. Cover **Pre-flight blockers and remaining failure classes**:
     - Mid-merge (`MERGE_HEAD`), mid-rebase (`REBASE_HEAD`, `rebase-merge`, `rebase-apply`), mid-cherry-pick (`CHERRY_PICK_HEAD`), including inside a linked git worktree: verify commit is skipped cleanly with actionable status naming the operation and no `git commit` attempt.
     - Non-git directory passed with `use_git=True`: verify clean skip without crash.
     - Unborn `HEAD` happy-path commit and decline path.
     - GPG signing failure (`commit.gpgsign=true` with `gpg.program` set to a failing command): verify classified GPG recovery guidance mentioning `commit.gpgsign=false`.
     - Index lockfile conflict (`.git/index.lock` created before commit attempt): verify classified lockfile recovery guidance naming the lockfile path.
     - Nothing-to-commit classification: verify clean informational output without red failure wording.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_install_commit.py` passes completely under `python3 -m pytest tests/test_install_commit.py -vv` with zero skips on POSIX (and clean cross-platform behavior on Windows).
  - Execution state: performed

### Task group 4: Full regression verification, leak scan, and path-scoped commit

- [x] E-04 Run targeted installer test suites, the full bare repository test suite, and leak scanning, then commit the three declared `Scope-Paths` through `aw commit 76zep-wah71`.
  1. Run targeted regression tests across the new suite and all real existing installer and commit-identity suites:
     `python3 -m pytest tests/test_install_commit.py tests/test_installer.py tests/test_cli.py tests/test_engine_restored_behavior.py tests/test_install_report_truth.py tests/test_install_consent_truth.py tests/test_install_dry_run_noninteractive.py tests/test_install_no_interactive_tty.py tests/test_agent_commit_identity.py -vv`
  2. Run the full repository test suite bare: `python3 -m pytest` (never pass `-n0`, never pass an extra `-q`, and never pass `-p no:randomly`).
  3. Run `aw sanitize --agent` and confirm zero findings (`"outcome": "clean"`, `"findings": 0`).
  4. Commit only the three declared `scope_paths` via `aw commit 76zep-wah71 -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py`, verify `git show --stat --oneline -1` lists only those three files, and confirm `git status --short -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py` is empty (without touching the in-progress plan file or any un-owned edits in a shared checkout).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted installer suites and bare `python3 -m pytest` pass with zero failures, `aw sanitize --agent` reports clean, and only the three declared `Scope-Paths` are committed via `aw commit 76zep-wah71`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- All installer entry points converge on `agent_workflows/engine.py::prompt_and_run_commit`: `agent_workflows/engine.py::run` calls it directly, and `agent_workflows/cli.py::_run_install`, `agent_workflows/cli.py::_install_all`, and `agent_workflows/cli.py::_run_setup` all route through `agent_workflows/cli.py::_install_one` -> `agent_workflows/cli.py::_install_one_impl` -> `agent_workflows/engine.py::prompt_and_run_commit`. Fixing `prompt_and_run_commit` covers every CLI and engine install path from one shared point.
- Existing tests in `tests/test_installer.py` (`test_minimal_project_json_without_git_policies_staged_and_idempotent`, `test_ignored_and_companion_preset_project_json_not_staged`, `test_gitignored_opencode_does_not_abort`) explicitly assert that `agent_workflows/engine.py::install_into_repo` stages installed files in the git index. Keeping `install_into_repo` staging intact while isolating commits with `git commit --only` and offering safe path-scoped unstaging (`git reset --quiet -- <paths>`) in `prompt_and_run_commit` preserves that contract.
- Existing test `tests/test_install_report_truth.py::TestInstallReportTruth.test_decline_path_in_prompt_and_run_commit` invokes `engine.prompt_and_run_commit` directly on an unborn-`HEAD` repository with valid identity, `yes=False`, and `term.is_interactive` patched to `False`, and asserts `"Changes are STAGED but NOT committed."` and `'git commit -m "sync agent-workflows" -- sample.txt'`. Preserving that exact wording when identity is valid and no unrelated staged changes exist avoids a regression.
- Existing test `tests/test_agent_commit_identity.py` invokes `engine.prompt_and_run_commit` with a `MagicMock` plan stub (`dry_run=False, no_color=True, repo_root=eng_repo, yes=True`) and asserts that `agent_workflows/git_commit_helper.py::agent_commit_identity` tags the committer as `AW Agent (<model>) <email+aw@domain>`.
- Worktree-safe git metadata probing is an established repository rule (see `agent_workflows/runner_shared.py::merge_head_commits` and `agent_workflows/hooks/executed_transition_gate.py`): never probe `(repo_root / ".git" / "MERGE_HEAD")` directly because `.git` is a file in linked worktrees; always use `git rev-parse --git-path <name>`.
- Empirical verification against local `git` confirmed:
  1. `git commit --only -m <msg> -- <installed-paths>` works on both born and unborn `HEAD`, committing added, modified, and removed installed paths while leaving pre-existing unrelated staged files staged in the index.
  2. `git diff --name-status --cached -z` works on both born and unborn `HEAD`.
  3. `git reset --quiet -- <installed-paths>` works on both born and unborn `HEAD`, unstaging added, modified, and removed installer paths while leaving pre-existing unrelated staged files intact.
  4. `git commit` writes hook stdout and stderr to `stderr`, while `"nothing to commit, working tree clean"` is written to `stdout`.
- Backlog item `90key-jon69` mentions `tests/test_engine.py` and `tests/test_cli_install.py` as examples of existing installer test suites, neither of which exists in this repository. The actual existing suites are `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_engine_restored_behavior.py`, `tests/test_install_report_truth.py`, `tests/test_install_consent_truth.py`, `tests/test_install_dry_run_noninteractive.py`, `tests/test_install_no_interactive_tty.py`, and `tests/test_agent_commit_identity.py`.
- Test and commit discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`), write behavioral tests only (no source-code inspection), and commit only declared `Scope-Paths` through `aw commit`.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `agent_workflows/engine.py::prompt_and_run_commit` executes `subprocess.run(["git", "commit", "-m", ident.message, "--"] + paths_list)` without `capture_output=True`, without `--only`, without checking repo operation markers (`MERGE_HEAD`, `REBASE_HEAD`, `rebase-merge`, `rebase-apply`, `CHERRY_PICK_HEAD`), without probing git identity, and without detecting pre-existing unrelated staged paths. | Direct inspection of `agent_workflows/engine.py::prompt_and_run_commit`. |
| F-02 | `agent_workflows/git_commit_helper.py::agent_commit_identity` deliberately leaves author identity unset and skips committer overrides when `user.email` and `GIT_AUTHOR_EMAIL` are absent, so `prompt_and_run_commit` crashes with raw `"Author identity unknown"` and `"Error: git commit failed."` on fresh machines without git identity config. | Direct inspection of `agent_workflows/git_commit_helper.py::agent_commit_identity` and failure transcript in backlog `90key-jon69`. |
| F-03 | `agent_workflows/engine.py::prompt_and_run_commit` prints only `"Error: git commit failed."` and `"Changes are STAGED but NOT committed."` on any non-zero commit exit code, offering no failure classification (`identity`, `hook`, `gpg`, `nothing_to_commit`, `lockfile`) and no safe path-scoped unstage option. | Direct inspection of `agent_workflows/engine.py::prompt_and_run_commit`. |
| F-04 | All four install entry points (`engine.run`, `cli._run_install`, `cli._install_all`, and `cli._run_setup`) route through `agent_workflows/engine.py::prompt_and_run_commit`, while `install_into_repo` staging is pinned by existing tests in `tests/test_installer.py`. | Direct inspection of `agent_workflows/engine.py::run`, `agent_workflows/cli.py::_install_one_impl`, and `tests/test_installer.py`. |
| F-05 | Backlog item `29zed-job59` (no-op manifest commit skipping) is already `done`; executed IPD `32kod-hes46` narrowed `files_to_commit` via `git status --porcelain`; executed IPD `28cam-wud25` routed `run_git_diagnostics` for dirty/behind warnings. None of them implemented commit pre-flight checks, identity recovery, `--only` dirty-index isolation, or classified commit failure handling. | Inspection of `aw show 29zed-job59`, `agent_workflows/engine.py::run_git_diagnostics`, and `agent_workflows/engine.py::prompt_and_run_commit`. |

## Proposed changes (ordered, validatable)

### Component relationships

```mermaid
classDiagram
    class engine_prompt_and_run_commit {
        <<agent_workflows/engine.py>>
        +prompt_and_run_commit(plan, installed, pruned, agents_status, backups_ignore_status, use_git, artifacts, untracked_ignore_status)
    }
    class install_commit {
        <<agent_workflows/install_commit.py>>
        +CommitPreflight
        +CommitFailureClassification
        +check_commit_preflight(repo_root, target_paths, env)
        +validate_identity_value(value)
        +configure_git_identity(repo_root, scope, name, email, env)
        +build_one_shot_identity_args(name, email)
        +classify_commit_failure(returncode, stdout, stderr, repo_root, env)
        +quote_paths(paths)
        +format_manual_commit_command(paths, message, only)
        +format_unstage_command(paths)
        +format_identity_config_commands(missing_keys, scope)
        +unstage_paths(repo_root, paths, env)
    }
    class git_commit_helper {
        <<agent_workflows/git_commit_helper.py>>
        +agent_commit_identity(repo_root, message)
    }
    class test_install_commit {
        <<tests/test_install_commit.py>>
        +test missing identity interactive and non-interactive
        +test unrelated staged isolation via --only
        +test failing hook classification and safe unstage
        +test happy-path end-to-end aw install commit
        +test merge/rebase/cherry-pick/unborn/gpg/lockfile cases
    }

    engine_prompt_and_run_commit --> install_commit : delegates pre-flight, identity, classification, unstage
    engine_prompt_and_run_commit --> git_commit_helper : resolves agent committer identity
    test_install_commit --> engine_prompt_and_run_commit : exercises end-to-end and direct commit flows
    test_install_commit --> install_commit : tests pre-flight, classifier, and unstage helpers
```

### Post-install commit workflow

```mermaid
flowchart TD
    S["prompt_and_run_commit begins with non-empty files_to_commit"] --> P{"check_commit_preflight: valid git worktree and no in-progress merge, rebase, or cherry-pick?"}
    P -->|"No"| SK["Print actionable skip status (and offer safe unstage when interactive during an in-progress git operation); skip git commit"]
    P -->|"Yes"| D{"unrelated_staged non-empty?"}
    D -->|"Yes"| W["Warn user with sample paths; commit will use git commit --only"]
    D -->|"No"| I{"identity_ok?"}
    W --> I
    I -->|"No (interactive TTY)"| R{"Recovery menu: save --local, save --global, one-shot -c, or skip?"}
    I -->|"No (non-interactive or --yes)"| NF["Warn on stderr naming missing user.name/user.email; print git config and git commit --only commands; skip cleanly"]
    R -->|"Save --local / --global / one-shot -c"| C["Run git [-c ...] commit --only -m ... -- paths_list capturing stdout and stderr"]
    R -->|"Skip / blank / EOF"| M["Print copy-pasteable git config, git commit --only, and git reset commands; skip cleanly"]
    I -->|"Yes"| Q{"plan.yes or user confirms [Y/n]?"}
    Q -->|"No"| DEC["Print staged-not-committed notice and manual git commit command (--only if unrelated_staged)"]
    Q -->|"Yes"| C
    C --> O{"Commit exit code == 0?"}
    O -->|"Yes"| OK["Print Changes committed: short SHA"]
    O -->|"No"| CL["classify_commit_failure: nothing_to_commit, lockfile, identity, gpg, hook, or other"]
    CL -->|"nothing_to_commit"| NTC["Print clean informational notice; no error"]
    CL -->|"Other failure class"| REC["Print classified guidance, captured output, retry command, and interactive [y/N] unstage_paths (or non-interactive git reset command)"]
```

### Ordered changes

1. `E-01` (`agent_workflows/install_commit.py`): Create the focused helper module encapsulating `CommitPreflight`, `CommitFailureClassification`, `check_commit_preflight`, `validate_identity_value`, `configure_git_identity`, `build_one_shot_identity_args`, `classify_commit_failure`, command formatters, and chunked `unstage_paths`.
2. `E-02` (`agent_workflows/engine.py`): Wire `install_commit` into `prompt_and_run_commit` while keeping `agent_commit_identity`, `install_into_repo` staging, existing caller signatures, and backward-compatible decline/success messages intact.
3. `E-03` (`tests/test_install_commit.py`): Add comprehensive behavioral tests covering scenarios (a)-(d) plus mid-merge/rebase/cherry-pick (including linked worktrees), non-git target, unborn `HEAD`, GPG signing failure, nothing-to-commit, and `.git/index.lock` conflicts.
4. `E-04` (validation and commit): Run targeted installer suites, bare `python3 -m pytest`, `aw sanitize --agent`, and commit only the three declared `Scope-Paths` via `aw commit 76zep-wah71`.

## Deferred / out of scope (with reason)

- Changing `agent_workflows/engine.py::install_into_repo` staging semantics or `agent_workflows/engine.py::run_git_diagnostics`: existing tests in `tests/test_installer.py` assert that `install_into_repo` stages framework files, and `run_git_diagnostics` owns pre-install branch-sync and dirty-tree advisories (executed IPD `28cam-wud25`).
  - Carrier-Declined: backlog item `90key-jon69` scopes this change to the post-install commit step (`prompt_and_run_commit`) and its pre-flight, identity recovery, `--only` isolation, and failure-classification behavior.
- Changing `agent_workflows/git_commit_helper.py::agent_commit_identity` or `offer_commit`: `agent_commit_identity` intentionally leaves author identity to git so user attribution is preserved, and `offer_commit` serves internal `aw` record-mutating verbs rather than `aw install`.
  - Carrier-Declined: out of scope for backlog item `90key-jon69`.
- Updating `CHANGELOG.md` or cutting a release: release notes and tagging are separate release-time steps, not part of this bug-fix plan.
  - Carrier-Declined: out of scope for backlog item `90key-jon69`.

## Scope check

- Over-scope: none. Only `agent_workflows/install_commit.py`, `agent_workflows/engine.py`, and `tests/test_install_commit.py` are created or modified.
- Under-scope: none. Every requirement and acceptance criterion in backlog item `90key-jon69` (pre-flight worktree/merge/rebase/cherry-pick/unborn-HEAD checks, identity probing, `--only` dirty-index isolation, interactive `--local`/`--global`/`-c`/skip recovery, non-interactive structured missing-key warning, captured stderr/stdout classification across all five named failure classes plus fallback, safe path-scoped unstage preserving unrelated staged entries, and behavioral tests (a)-(d)) is directly implemented and verified by `E-01` through `E-04` and `V-01` through `V-04`.

## Required tests / validation

- New commit-hardening suite: `python3 -m pytest tests/test_install_commit.py -vv` (`V-01`, `V-02`, `V-03`).
- Targeted existing installer and commit-identity suites: `python3 -m pytest tests/test_install_commit.py tests/test_installer.py tests/test_cli.py tests/test_engine_restored_behavior.py tests/test_install_report_truth.py tests/test_install_consent_truth.py tests/test_install_dry_run_noninteractive.py tests/test_install_no_interactive_tty.py tests/test_agent_commit_identity.py -vv` (`V-04`).
- Full repository test suite run bare: `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) (`V-04`).
- Leak scan: `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

Not applicable. No specification governs `aw install` commit-prompt internals, and `prompt_and_run_commit` does not change any CLI flag or public command syntax documented in `README.md` or `AGENTS.md`.

## Open questions

None. All implementation choices are settled by backlog item `90key-jon69` and existing repository contracts:

1. **Non-interactive behavior when git identity is missing**: skip the commit cleanly (returning from `prompt_and_run_commit` without raising, preserving exit code `0` for the completed file install) while emitting a structured warning on `stderr` naming the exact missing key(s) (`user.name` and/or `user.email`) and copy-pasteable `git config` + `git commit --only` commands. Settled by backlog item `90key-jon69` Acceptance Criteria ("non-interactive runs emit a clear warning naming the missing config") and existing `agent_workflows/engine.py::prompt_and_run_commit` (`-> None`) and `agent_workflows/engine.py::run_git_diagnostics` non-interactive warning conventions.
2. **Existing `install_into_repo` staging contract**: keep `install_into_repo` staging unchanged (pinned by `tests/test_installer.py`) and achieve dirty-index isolation via `git commit --only -- <paths>` plus safe path-scoped `git reset --quiet -- <paths>` unstage recovery in `prompt_and_run_commit`. Settled by `tests/test_installer.py` and the Required Workflow diagram in backlog item `90key-jon69`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted summary of `agent_workflows/install_commit.py` exports (`CommitPreflight`, `CommitFailureClassification`, `check_commit_preflight`, `validate_identity_value`, `configure_git_identity`, `build_one_shot_identity_args`, `classify_commit_failure`, `quote_paths`, `format_manual_commit_command`, `format_unstage_command`, `format_identity_config_commands`, `unstage_paths`) confirmed by `git status --short -- agent_workflows/install_commit.py`, plus pasted `python3 -m pytest tests/test_install_commit.py -vv` (or a narrower unit-level subset such as `-k "preflight or classify or unstage or identity_helper"`, non-binding example filter) showing every collected unit test passes (re-derived at execution time, `0` failures, `0` errors), pinning worktree `--git-path` detection, unborn-`HEAD` handling, rename-aware and POSIX-normalized staged-path detection, author+committer identity probing with guaranteed non-empty `missing_identity_keys` when `not identity_ok`, `--`-terminated `git config` writes, all six failure classes, and chunked path-scoped unstaging.
  - Observed evidence:
    - Verified all 18 exports in `agent_workflows/install_commit.py`: `['CommitPreflight', 'CommitFailureClassification', 'FAIL_NOTHING_TO_COMMIT', 'FAIL_IDENTITY', 'FAIL_HOOK', 'FAIL_GPG', 'FAIL_LOCKFILE', 'FAIL_OTHER', 'check_commit_preflight', 'validate_identity_value', 'configure_git_identity', 'build_one_shot_identity_args', 'classify_commit_failure', 'quote_paths', 'format_manual_commit_command', 'format_unstage_command', 'format_identity_config_commands', 'unstage_paths']`. `git status --short -- agent_workflows/install_commit.py` reported `?? agent_workflows/install_commit.py` prior to commit `4f9a86892` and is clean after commit.
    - `python3 -m pytest tests/test_install_commit.py -k "preflight or classify or unstage or identity_helper" -vv` output: `12 passed in 2.77s` (`0` failures, `0` errors, `0` unlisted slow tests), including `test_preflight_worktree_unborn_rename_and_identity_probes`, `test_identity_helper_validation_config_and_formatting`, `test_classify_commit_failure_all_six_classes`, `test_unstage_paths_born_unborn_and_chunked`, `test_scenario_c_failing_hook_classification_and_safe_unstage[pre-commit|commit-msg]`, and all 6 `test_preflight_in_progress_ops_skip_commit_and_offer_unstage[...]` cases.
    - `python3 -m mypy agent_workflows/install_commit.py agent_workflows/engine.py` output: `Success: no issues found in 2 source files`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff agent_workflows/engine.py` confirming `prompt_and_run_commit` preserves its signature, invokes `install_commit.check_commit_preflight`, warns on unrelated staged paths and commits with `git commit --only` capturing `stdout` and `stderr`, handles interactive (`--local`, `--global`, `-c`, skip, invalid non-blank input) and non-interactive missing-identity flows without raw `"Author identity unknown"` / `"Error: git commit failed."`, classifies failures via `install_commit.classify_commit_failure`, handles both success and failure returns of `install_commit.unstage_paths`, and preserves `agent_commit_identity` and backward-compatible decline output; plus pasted `python3 -m pytest tests/test_install_report_truth.py tests/test_agent_commit_identity.py -vv` output showing every collected test passes (re-derived at execution time, `0` failures, `0` errors).
  - Observed evidence:
    - `git diff --stat agent_workflows/engine.py`: `agent_workflows/engine.py | 327 ++++++++++++++++++++++++++++++++++++++++------ (289 insertions(+), 38 deletions(-))` (committed in `4f9a86892` as `334 +++++++++--` after formatting); diff verified `prompt_and_run_commit` keeps its exact signature and `None` return type, invokes `_ic.check_commit_preflight`, skips cleanly on invalid worktree or in-progress merge/rebase/cherry-pick with interactive safe unstage, warns on `preflight.unrelated_staged` (count, up to 5 samples + `(+N more)`), runs interactive `[1]`..`[4]` identity recovery (validating with `validate_identity_value`, writing only missing keys on `--local`/`--global`, using `build_one_shot_identity_args` for `[3]`, clean skip on `[4]`/blank/EOF/invalid) and structured non-interactive stderr warning without raw `"Author identity unknown"` or `"Error: git commit failed."`, commits via `git [*one_shot_args] commit --only -m <ident.message> -- <paths_list>` with `capture_output=True`, classifies non-zero exit via `_ic.classify_commit_failure`, handles both `ok=True` and `ok=False` from `_ic.unstage_paths`, and preserves backward-compatible decline output when `unrelated_staged` is empty (adding `--only` when non-empty).
    - `python3 -m pytest tests/test_install_report_truth.py tests/test_agent_commit_identity.py -vv`: `9 passed in 3.06s` (3 slow tests deselected by default marker filter).
    - `python3 -m pytest -m "" tests/test_install_report_truth.py tests/test_agent_commit_identity.py -vv`: `11 passed, 1 xpassed in 4.13s` (`0` failures, `0` errors, including `test_fresh_install_staging_advisories_and_closing_report`, `test_decline_path_in_prompt_and_run_commit`, and all 9 `test_agent_commit_identity.py` tests).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest tests/test_install_commit.py -vv` output showing every collected test in `tests/test_install_commit.py` passes (re-derived at execution time, `0` failures, `0` errors) across all four required scenarios: (a) missing `user.name`/`user.email` interactive (`--local`, `--global`, `-c`, skip/EOF) and non-interactive (`--yes`, non-TTY, end-to-end `aw install`), (b) pre-existing unrelated staged files on born and unborn `HEAD` proving `--only` isolation (verified with `--root` on unborn `HEAD`), (c) failing `pre-commit` / `commit-msg` hooks proving classified recovery output and safe path-scoped unstage preserving unrelated staged entries, (d) happy-path end-to-end `aw install` commit containing only `aw`-managed paths, plus mid-merge/rebase/cherry-pick (including linked worktree), non-git target, GPG failure, nothing-to-commit, and `.git/index.lock` tests.
  - Observed evidence:
    - `python3 -m pytest tests/test_install_commit.py -vv` output:
      `26 passed in 3.68s` (`0` failures, `0` errors, `0` skips, `0` unlisted slow tests).
      Passed tests include: `test_preflight_worktree_unborn_rename_and_identity_probes`, `test_identity_helper_validation_config_and_formatting`, `test_classify_commit_failure_all_six_classes`, `test_unstage_paths_born_unborn_and_chunked`, `test_scenario_a_missing_identity_noninteractive_prompt_and_run_commit[True|False-both|email_only]`, `test_scenario_a_missing_identity_end_to_end_aw_install[both|email_only]`, `test_scenario_a_interactive_local_global_oneshot_and_skip`, `test_scenario_b_unrelated_staged_isolated_via_only[born_head|unborn_head]`, `test_scenario_b_decline_with_unrelated_staged_emits_only_flag`, `test_scenario_c_failing_hook_classification_and_safe_unstage[pre-commit|commit-msg]`, `test_scenario_d_happy_path_end_to_end_aw_install_commit`, `test_preflight_in_progress_ops_skip_commit_and_offer_unstage[MERGE_HEAD/REBASE_HEAD/rebase-merge/rebase-apply/CHERRY_PICK_HEAD + linked worktree]`, `test_non_git_target_skips_cleanly`, `test_unborn_head_happy_path_commit_and_decline`, and `test_gpg_failure_lockfile_conflict_and_nothing_to_commit_in_engine`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted outputs of: (1) targeted suite run `python3 -m pytest tests/test_install_commit.py tests/test_installer.py tests/test_cli.py tests/test_engine_restored_behavior.py tests/test_install_report_truth.py tests/test_install_consent_truth.py tests/test_install_dry_run_noninteractive.py tests/test_install_no_interactive_tty.py tests/test_agent_commit_identity.py -vv` showing every collected test passes (re-derived at execution time, `0` failures, `0` errors); (2) final summary line of bare `python3 -m pytest` (`0` failures, `0` errors); (3) `aw sanitize --agent` showing `"outcome": "clean"` and `"findings": 0`; and (4) `aw commit 76zep-wah71 -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py` commit hash, `git show --stat --oneline -1` confirming only the three declared `scope_paths` were committed, and empty `git status --short -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py`.
  - Observed evidence:
    - (1) Targeted installer suites: `python3 -m pytest tests/test_install_commit.py tests/test_installer.py tests/test_cli.py tests/test_engine_restored_behavior.py tests/test_install_report_truth.py tests/test_install_consent_truth.py tests/test_install_dry_run_noninteractive.py tests/test_install_no_interactive_tty.py tests/test_agent_commit_identity.py -vv` -> `82 passed in 5.82s` (`0` failures, `0` errors, `0` unlisted slow tests); slow installer verification `python3 -m pytest -m "" tests/test_installer.py tests/test_install_report_truth.py` -> `156 passed, 1 xpassed in 21.48s`.
    - (2) Full suite: bare `python3 -m pytest` -> `4466 passed, 1 skipped, 11 warnings in 106.36s (0:01:46)` (`0` failures, `0` errors; wall-time budget advisory triggered under host load 5.43/12 CPUs); `aw suite` (exit 0) -> `0 unlisted slow tests`, `4466 passed, 1 skipped, 11 warnings in 70.59s (0:01:10)`.
    - (3) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11930,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - (4) `aw commit 76zep-wah71 -m "feat(install): add commit pre-flight checks, identity recovery, --only isolation, and failure classification" -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py` -> `aw commit: committed 3 path(s): 4f9a868929a0e28efca02b6abe12024302505e6d`. `git show --stat --oneline -1` showed `4f9a86892 (HEAD -> aw/lane/76zep-wah71) feat(install): add commit pre-flight checks, identity recovery, --only isolation, and failure classification` touching only `agent_workflows/engine.py`, `agent_workflows/install_commit.py`, and `tests/test_install_commit.py` (`3 files changed, 2056 insertions(+), 39 deletions(-)`). `git status --short -- agent_workflows/install_commit.py agent_workflows/engine.py tests/test_install_commit.py` returned empty.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/76zep-wah71.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/76zep-wah71.jsonl`): `agent_workflows/install_commit.py`, `agent_workflows/engine.py`, and `tests/test_install_commit.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying every diff, pytest run, leak scan, and commit into `V-01` through `V-04`; never claim passing tests or clean checks from memory.

Commits: commit only scoped changes through `aw commit 76zep-wah71 -- <paths>`; never push, never tag.

Lifecycle: run `aw ipd begin 76zep-wah71 --actor <actor>` before editing any scoped file when executing outside a managed runner. Under a managed runner, the runner owns the terminal `aw ipd finalize` transaction; outside a managed runner, complete the terminal transition as a post-gate step via `aw ipd finalize 76zep-wah71 --actor <actor> --message <summary> --apply` after `E-01` through `E-04` are `performed`, `V-01` through `V-04` are `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `.aw/records/plans/executed/`).

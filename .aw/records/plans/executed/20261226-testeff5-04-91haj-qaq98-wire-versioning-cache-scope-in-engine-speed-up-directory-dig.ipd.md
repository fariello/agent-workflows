---
id: 91haj-qaq98
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91haj-qaq98.jsonl; use `aw show 91haj-qaq98`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire versioning cache scope in engine, speed up directory digest, and optimize test_installer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant `git --no-optional-locks describe` and `git --no-optional-locks status` subprocess spawns inside `agent_workflows/engine.py::run` by entering the existing `agent_workflows/versioning.py::cache_scope` context manager across the `run` entry point (extending the scope already present in `agent_workflows/engine.py::install_into_repo` to cover `print_summary`, `--diff` mode, and multi-repository batches), replace slow `Path.rglob("*")` plus `Path.relative_to()` traversal in `tests/repo_template.py::directory_content_digest` with `os.walk` sorted by path-parts tuples for exact parity, and optimize remaining uncached setup loops in `tests/test_installer.py` (48.50s across 53 slow tests in backlog `36vip-buv51`; 46.35s across 50 slow tests isolated). Keep this work strictly complementary to pending bug plan `63kez-min57` (which owns `_system_member_destination` existing-file fast path and `plan_uninstall`/`uninstall_repo` destination pre-resolution), and back changes with post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 04 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire `versioning.cache_scope()` in `agent_workflows/engine.py::run`

- [x] E-01 Capture the pre-edit baseline timing for `tests/test_installer.py`, then wire `agent_workflows/versioning.py::cache_scope` around `agent_workflows/engine.py::run`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_installer.py` on the unmodified base commit. Record the pass summary and wall-clock duration for `V-02`.
  2. In `agent_workflows/engine.py::run`, enter `_VERSIONING.cache_scope()` (when `_VERSIONING is not None`, matching `agent_workflows/engine.py::install_into_repo` which already wraps `_install_into_repo_impl`) across the `repo_roots` install and `--diff` execution path. Because `install_into_repo` exits its own inner scope before `agent_workflows/engine.py::print_summary` calls `agent_workflows/engine.py::read_version`, entering `_VERSIONING.cache_scope()` at `run` shares one cached `agent_workflows/versioning.py::resolve_version` result across `install_into_repo`, `print_summary`, `--diff` (`collect_source_members`), and multi-repository batches so `_git_describe` runs once per source checkout per `engine.run` invocation instead of 2 to 3 times. Keep consecutive calls outside the scope uncached, and leave `agent_workflows/engine.py::_install_into_repo_impl`, `agent_workflows/engine.py::_system_member_destination`, `agent_workflows/engine.py::plan_uninstall`, and `agent_workflows/engine.py::uninstall_repo` untouched (the latter three are owned by pending plan `63kez-min57`, and `uninstall_repo` never calls `read_version`).
  3. Add a behavioral test in `tests/test_installer.py` confirming that `engine.run` resolves the framework version once per invocation across install and summary (and in `--diff` mode) under `versioning.cache_scope()` while consecutive invocations outside the scope observe updated git or `VERSION` state.
  - Depends on: none
  - Expected outcome: Each `engine.run` call (including `install_into_repo` plus `print_summary`, `--diff`, and multi-repository batches) spawns at most one `_git_describe` pair per source checkout, all version-resolution tests in `tests/test_installer.py`, `tests/test_cli.py`, and `tests/test_versioning.py` pass with 0 failures, and zero edits touch functions owned by `63kez-min57`.
  - Execution state: performed

### Task group 2: Optimize `tests/repo_template.py::directory_content_digest` and remaining setups in `tests/test_installer.py`

- [x] E-02 Optimize `tests/repo_template.py::directory_content_digest` and remaining uncached setup loops in `tests/test_installer.py` without deleting any test function, row, or assertion:
  1. In `tests/repo_template.py::directory_content_digest`, traverse `root_path = Path(root).resolve()` with `os.walk(root_path, followlinks=False)` (skipping symlinked files via `os.path.islink`, computing relative path segments and POSIX relative strings from `root_path` without `Path.relative_to()`). Preserve exact byte-for-byte SHA-256 parity with `sorted(root_path.rglob("*"))` by sorting collected entries by their relative path-parts tuple (`rel_parts = (*dir_parts, fname)`) rather than by flat `rel_posix` string (because `Path.__lt__` compares path-component tuples, where `('a', 'b.md') < ('a.md',)` and `('a', 'z.md') < ('a-b', 'c.md')`, whereas flat strings order `'-'` and `'.'` before `'/'`), then hashing `rel_posix.encode("utf-8")` followed by file bytes.
  2. Audit the slowest non-uninstall setup loops in `tests/test_installer.py` (`InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering`, `UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered`, `InstallerEndToEndTests::test_native_agent_files_mirroring`, `OverwritePromptTests::test_every_prompt_answer_has_the_right_effect_and_exit_code`, and `TargetLayoutResolutionTests::test_every_repo_shape_resolves_and_installs_to_the_right_layout`). Eliminate duplicate template-to-template copies (for example, copying directly from the cached template instead of double-copying when unmodified, and using `copy_function=shutil.copy` where preserving file timestamps or extended attributes via `shutil.copy2` is not asserted) while keeping every template immutability digest check, preservation row, overwrite-prompt row, and layout-resolution row 100% intact.
  3. Add a behavioral parity test in `tests/test_installer.py` confirming `directory_content_digest` matches a reference `sorted(root_path.rglob("*"))` digest across nested directories, sibling shared-prefix file-and-directory names (`a.md`, `a/b.md`, and `a-b/c.md`), file additions, content edits, and ignored symlinks.
  - Depends on: E-01
  - Expected outcome: `tests/test_installer.py` and `tests/test_repo_template.py` pass with 0 failures, zero deleted tests, rows, or assertions, exact SHA-256 parity on shared-prefix and nested trees, and measurably lower wall-clock time than the `E-01` baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-03 Commit the `E-01` and `E-02` edits across the three declared paths via `aw commit 91haj-qaq98 -- agent_workflows/engine.py tests/repo_template.py tests/test_installer.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), regression suites (`tests/test_cli.py`, `tests/test_repo_template.py`, `tests/test_versioning.py`), same-host post-edit `python3 -m pytest -m "" tests/test_installer.py` for comparison against the `E-01` baseline, and the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and lower wall-clock time in `tests/test_installer.py` than the `E-01` baseline, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Baseline profiling on current HEAD measured `tests/test_installer.py` at 46.35s across 50 slow tests (48.50s across 53 tests in backlog `36vip-buv51`), led by `UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered` (4.10s), `InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering` (4.04s), `UninstallApplyTests::test_every_consent_mode_disposes_of_a_drifted_file_correctly` (2.61s), `InstallerEndToEndTests::test_native_agent_files_mirroring` (2.27s), and `OverwritePromptTests::test_every_prompt_answer_has_the_right_effect_and_exit_code` (1.59s).
- Subprocess tracing and `cProfile` on `InstallPreservationTests` (4.91s) showed 21 calls to `agent_workflows/engine.py::read_version` -> `agent_workflows/versioning.py::resolve_version` spawning 15 `git --no-optional-locks describe` (0.312s) and 15 matching `git --no-optional-locks status` (0.310s) subprocesses (0.62s in a single test). Although `agent_workflows/engine.py::install_into_repo` already enters `_VERSIONING.cache_scope()`, `agent_workflows/engine.py::run` does not, so `print_summary` (calling `read_version` right after `install_into_repo` exits its scope), `--diff` mode, and multi-repository batches each trigger fresh `_git_describe` subprocess pairs.
- `cProfile` on `UntrackedGitignoreInstallTests` (5.76s) showed 6 calls to `tests/repo_template.py::directory_content_digest` spending 0.770s (with 8,951 calls to `Path.relative_to` taking 0.703s) plus `agent_workflows/engine.py::_system_member_destination` (2.00s, already owned by pending bug plan `63kez-min57`).
- Pending plan `63kez-min57` (`to-review`, backlog `42gaw-xak57`, release gate `next`) already owns `_system_member_destination` existing-file fast path and `plan_uninstall`/`uninstall_repo` destination pre-resolution in `agent_workflows/engine.py`; this plan deliberately avoids touching those functions so both plans compose cleanly in any merge order.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/engine.py::install_into_repo` enters `_VERSIONING.cache_scope()`, but `agent_workflows/engine.py::run` does not, so `print_summary` (immediately after `install_into_repo`), `--diff` mode, and multi-repository batches run redundant `git describe` + `git status` pairs (~0.62s in `InstallPreservationTests` alone). |
| F-02 | Medium | Low | Performance | `tests/repo_template.py::directory_content_digest` uses `Path.rglob("*")` and `Path.relative_to()` (~8,951 calls, 0.77s across 6 calls in `UntrackedGitignoreInstallTests`) instead of `os.walk` sorted by relative path-parts tuples. |
| F-03 | Low | Low | Performance | Remaining non-uninstall setup loops in `tests/test_installer.py` repeat template copies with unnecessary `copy2` metadata overhead. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    R["engine.run invoked"] --> V{"_VERSIONING available?"}
    V -- "Yes" --> CS["Enter _VERSIONING.cache_scope() once for run"]
    V -- "No" --> NO["Run without cache scope (VERSION file fallback)"]
    CS --> MODE{"--diff or install?"}
    MODE -- "--diff" --> DIFF["collect_source_members reuses single resolve_version"]
    MODE -- "install" --> INST["install_into_repo reuses outer cache_scope (reentrant)"]
    INST --> SUM["print_summary reuses cached version (0 extra git spawns)"]
    DIFF --> EXIT["Exit cache_scope; consecutive calls observe fresh git/VERSION state"]
    SUM --> EXIT
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Wrap `agent_workflows/engine.py::run` in `_VERSIONING.cache_scope()` (when `_VERSIONING is not None`) so `install_into_repo`, `print_summary`, `--diff`, and multi-repository runs share one cached version resolution without touching `63kez-min57`'s `uninstall_repo`, `plan_uninstall`, or `_system_member_destination` code.
2. **`tests/repo_template.py` and `tests/test_installer.py` (Remediation Risk: Low):** Rewrite `directory_content_digest` using `os.walk` sorted by relative path-parts tuples for exact `sorted(rglob("*"))` SHA-256 parity, optimize remaining non-uninstall template copies in `tests/test_installer.py`, and add behavioral regression tests for `versioning.cache_scope()` in `engine.run` and shared-prefix `directory_content_digest` parity.
3. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the three declared paths via `aw commit`, verify `mypy`, `tests/test_cli.py`, `tests/test_repo_template.py`, `tests/test_versioning.py`, bare `python3 -m pytest`, and same-host post-edit `tests/test_installer.py` timings against the `E-01` baseline, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- Pre-resolving destination context in `agent_workflows/engine.py::plan_uninstall`, `agent_workflows/engine.py::uninstall_repo`, and `agent_workflows/engine.py::_system_member_destination`: owned by pending bug plan `63kez-min57` (graduating `42gaw-xak57`).
  - Carrier: 63kez-min57
  - Carrier-Evidence: .aw/records/plans/executed/20261226-uninstperf-01-63kez-min57-pre-resolve-system-destination-context-in-uninstall-and-enab.ipd.md
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/engine.py`, `tests/repo_template.py`, and `tests/test_installer.py`.
- Under-scope: none. Covers backlog `36vip-buv51` target file #2 (`tests/test_installer.py`) for all non-`63kez-min57` bottlenecks (`versioning.cache_scope()` in `engine.run`, `directory_content_digest`, and setup copies) with post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_installer.py` 0-failure pass outputs and wall-clock timings, paired with `git diff tests/test_installer.py tests/repo_template.py` confirming zero deleted tests, rows, or assertions, preserved template-immutability checks, and zero code-pinning checks.
- Regression verification across `tests/test_cli.py`, `tests/test_repo_template.py`, and `tests/test_versioning.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: wires existing `versioning.cache_scope()` into internal `engine.run` entry points and optimizes test helper traversal; no command-line interface (CLI) flags, output contracts, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51`, pending plan `63kez-min57`, and executed Wave 4 plan `11dav-sew67` establish all isolation, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_cli.py tests/test_repo_template.py tests/test_versioning.py` and the new `versioning.cache_scope()` behavioral test in `tests/test_installer.py` confirming 0 failures, single-resolve behavior across `engine.run` (`install_into_repo` + `print_summary` and `--diff`), uncached consecutive calls outside the scope, and `git diff agent_workflows/engine.py` confirming zero changes to `uninstall_repo`, `plan_uninstall`, or `_system_member_destination`.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_cli.py tests/test_repo_template.py tests/test_versioning.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `86 passed, 1 skipped in 9.34s` (the 1 skip is `BakedVersionGuardTests::test_baked_version_matches_tag_when_head_is_a_release_tag`, which skips when `HEAD` is not a release tag).
    - `python3 -m pytest -o addopts="" -v tests/test_installer.py -k "test_engine_run_caches_version_per_invocation_and_refreshes_across_calls or DirectoryContentDigestParityTests"` (exit 0):
      `tests/test_installer.py::DirectoryContentDigestParityTests::test_directory_content_digest_matches_rglob_across_shared_prefix_edits_and_symlinks PASSED [ 50%]`
      `tests/test_installer.py::VersionResolutionTests::test_engine_run_caches_version_per_invocation_and_refreshes_across_calls PASSED [100%]`
      `2 passed, 178 deselected in 0.93s`
      Confirms single `_git_describe` resolution across multi-repo `engine.run` (`install_into_repo` + `print_summary`) and multi-repo `--diff`, plus uncached consecutive invocations observing updated git and `VERSION`-file state.
    - `git diff 2c4e71925f93e393b5feb06139ce034489927b04..062c9fa8c87e3ca34597627165c660a1a902afb4 -- agent_workflows/engine.py` (`+7/-0` lines in `run` -> `_run_repo_roots`; zero edits to `_install_into_repo_impl`, `uninstall_repo`, `plan_uninstall`, or `_system_member_destination`):
      ```diff
      @@ -10241,6 +10241,13 @@ def run(args: argparse.Namespace) -> int:
                       returncode = res
               return returncode

      +    if _VERSIONING is not None:
      +        with _VERSIONING.cache_scope():
      +            return _run_repo_roots(args, repo_roots)
      +    return _run_repo_roots(args, repo_roots)
      +
      +
      +def _run_repo_roots(args: argparse.Namespace, repo_roots: Sequence[Path]) -> int:
           returncode = 0
           import copy
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_installer.py` 0-failure pass outputs and wall-clock timings showing measurable reduction, passing output from the `directory_content_digest` parity test (covering nested and shared-prefix `a.md` / `a/b.md` / `a-b/c.md` trees plus symlink ignoring), and `git diff tests/test_installer.py tests/repo_template.py` confirming zero deleted tests, rows, or assertions, preserved template-immutability digests, and zero code-pinning checks.
  - Observed evidence:
    - Same-host pre-edit baseline on unmodified `2c4e71925f93e393b5feb06139ce034489927b04` (`python3 -m pytest -m "" tests/test_installer.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `178 passed in 14.36s`
      (Warmed `--durations=25` baseline on the same base commit: `178 passed in 12.36s`; top calls: `InstallPreservationTests` `3.79s`, `UntrackedGitignoreInstallTests` `3.18s`, `InstallerEndToEndTests::test_native_agent_files_mirroring` `1.76s`, `OverwritePromptTests` `1.55s`, `UninstallApplyTests` `1.12s`; `directory_content_digest` on the 798-file template measured `65.86ms`.)
    - Same-host post-edit on committed `062c9fa8c87e3ca34597627165c660a1a902afb4` (`python3 -m pytest -m "" tests/test_installer.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `180 passed in 12.59s`
      (Warmed `--durations=15` run: `180 passed in 11.10s`, with `InstallPreservationTests` `2.96s` vs `3.79s`, `UntrackedGitignoreInstallTests` `2.45s` vs `3.18s`, `InstallerEndToEndTests::test_native_agent_files_mirroring` `1.60s` vs `1.76s`, `OverwritePromptTests` `1.03s` vs `1.55s`, `UninstallApplyTests` `0.96s` vs `1.12s`; `directory_content_digest` on the 798-file template measured `25.69ms` vs `65.86ms`.)
    - Parity test output (`python3 -m pytest -o addopts="" -v tests/test_installer.py -k "DirectoryContentDigestParityTests"`, exit 0):
      `tests/test_installer.py::DirectoryContentDigestParityTests::test_directory_content_digest_matches_rglob_across_shared_prefix_edits_and_symlinks PASSED [ 50%]`
      Verifies byte-for-byte SHA-256 parity with `sorted(root_path.rglob("*"))` across nested paths, shared-prefix `a.md` / `a/b.md` / `a/z.md` / `a-b/c.md`, file additions, content edits, and ignored file/broken/directory symlinks.
    - `git diff 2c4e71925f93e393b5feb06139ce034489927b04..062c9fa8c87e3ca34597627165c660a1a902afb4 -- tests/repo_template.py tests/test_installer.py`:
      - `tests/repo_template.py` (`+23/-8` lines): replaces `Path.rglob("*")` + `Path.relative_to()` in `directory_content_digest` with `os.walk(root_str, followlinks=False)` skipping symlinks via `os.path.islink`, sorting collected `(rel_parts, full_path)` entries by path-parts tuple, and hashing `"/".join(rel_parts).encode("utf-8")` plus file bytes.
      - `tests/test_installer.py` (`+431/-160` lines; AST census `Old test count: 174, New test count: 176, Deleted tests: []`, `Added tests: ['test_directory_content_digest_matches_rglob_across_shared_prefix_edits_and_symlinks', 'test_engine_run_caches_version_per_invocation_and_refreshes_across_calls']`): uses `copy_function=shutil.copy` in the four `_copy_*` helpers and per-row copies, reads worker-cached templates directly instead of intermediate `*-template` copies in `InstallPreservationTests`, `OverwritePromptTests`, `UntrackedGitignoreInstallTests`, and `UninstallApplyTests` while preserving all `directory_content_digest` immutability checks (and adding one to `OverwritePromptTests`), skips copying on read-only `operation == "install"` rows in `UntrackedGitignoreInstallTests`, wraps static-source multi-row loops in `versioning.cache_scope()`, and adds the two behavioral tests. Zero deleted tests, rows, or assertions and zero code-pinning checks.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" tests/test_installer.py` runs:
    1. `agent_workflows/engine.py::install_into_repo` (`--op return-none`), and
    2. `agent_workflows/versioning.py::resolve_version` (`--op return-none`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-02` commit (`aw commit 91haj-qaq98 -- agent_workflows/engine.py tests/repo_template.py tests/test_installer.py`): `git rev-parse HEAD` = `062c9fa8c87e3ca34597627165c660a1a902afb4`.
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 26.84s`
      (An earlier attempt while concurrent Set lanes drove 1-minute host load to `6.45` on 12 CPUs also passed all 3,893 tests in `56.49s` and tripped the 30.00s core budget; the retry at load `1.82` passed cleanly under budget at `26.84s`.)
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/engine.py::install_into_repo --op return-none --format json -- -n auto -m "" tests/test_installer.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "062c9fa8c87e3ca34597627165c660a1a902afb4", "mutant_failing": 89, "newly_failing": ["tests.test_installer.AwBlockMigrationTests::test_legacy_block_conversion_and_sibling_preservation", "tests.test_installer.AwBlockMigrationTests::test_reinstall_idempotence_and_declined_section", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.DeepCleanupTests::test_deep_cleanup_containment_and_at_risk_detection", "tests.test_installer.DeepCleanupTests::test_plan_counts_and_all_recoverable_when_committed", "tests.test_installer.DeepCleanupTests::test_workflows_litter_deep_vs_standard_uninstall", "tests.test_installer.InstallCorrectnessTests::test_rollback_removes_create_setup_artifacts_files", "tests.test_installer.InstallCorrectnessTests::test_rollback_survives_corrupt_created_files_record", "tests.test_installer.InstallCorrectnessTests::test_run_multi_repo_isolates_systemexit", "tests.test_installer.InstallCorrectnessTests::test_run_returns_nonzero_when_a_repo_is_not_a_directory", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_f_unattended_install_with_nothing_saved_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_g_saved_defer_keeps_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_h_explicit_flag_overrides_saved_remove", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_p_attended_empty_answer_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_q_attended_n_keeps_leftover_and_reports_defer", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_r_yes_flag_never_prompts_and_removes", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_s_saved_defer_never_prompts_and_keeps", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_t_remember_offer_writes_defaults_leftovers_config"], "newly_failing_total": 89, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::install_into_repo", "verdict": "killed", "wall_s": 94.83}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/versioning.py::resolve_version --op return-none --format json -- -n auto -m "" tests/test_installer.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "062c9fa8c87e3ca34597627165c660a1a902afb4", "mutant_failing": 95, "newly_failing": ["tests.test_installer.AwBlockMigrationTests::test_legacy_block_conversion_and_sibling_preservation", "tests.test_installer.AwBlockMigrationTests::test_reinstall_idempotence_and_declined_section", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.DeepCleanupTests::test_deep_cleanup_containment_and_at_risk_detection", "tests.test_installer.DeepCleanupTests::test_plan_counts_and_all_recoverable_when_committed", "tests.test_installer.DeepCleanupTests::test_workflows_litter_deep_vs_standard_uninstall", "tests.test_installer.InstallCorrectnessTests::test_rollback_removes_create_setup_artifacts_files", "tests.test_installer.InstallCorrectnessTests::test_rollback_survives_corrupt_created_files_record", "tests.test_installer.InstallCorrectnessTests::test_run_multi_repo_isolates_systemexit", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_f_unattended_install_with_nothing_saved_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_g_saved_defer_keeps_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_h_explicit_flag_overrides_saved_remove", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_p_attended_empty_answer_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_q_attended_n_keeps_leftover_and_reports_defer", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_r_yes_flag_never_prompts_and_removes", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_s_saved_defer_never_prompts_and_keeps", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_t_remember_offer_writes_defaults_leftovers_config", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_u_zero_removable_leftovers_prompts_nothing"], "newly_failing_total": 95, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/versioning.py::resolve_version", "verdict": "killed", "wall_s": 172.71}`
    - Both JSON outputs confirm `"head"` equals `062c9fa8c87e3ca34597627165c660a1a902afb4`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0` (`89` and `95`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 91haj-qaq98 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `tests/repo_template.py`, and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 91haj-qaq98 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 91haj-qaq98 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

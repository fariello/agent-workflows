---
id: 16noj-qer52
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/16noj-qer52.jsonl; use `aw show 16noj-qer52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Memoize manifest hash_content, walk-optimize engine collect_target_framework_files, and batch optional install git adds

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured installer hot paths that dominate `tests/test_installer.py` (ranked #1 in backlog item `46fuz-mey44` at 35.81s across 42 slow tests; 39.37s across 42 tests `>= 0.5s` isolated on current HEAD):

1. Repeated pure-function normalization and Secure Hash Algorithm 256 (SHA-256) hashing inside `agent_workflows/manifest.py::hash_content` (3,181 calls taking 0.278s across two tests alone because identical shipped framework files are re-hashed on every install).
2. `Path.rglob("*")` traversal and repeated `project_system_dir` lookups inside `agent_workflows/engine.py::collect_target_framework_files` (9 calls taking 0.459s across two tests alone), plus sequential `_git_add_optional_batch` and `git_add_optional` subprocess spawns per install inside `agent_workflows/engine.py::_install_into_repo_impl` (10+ `git add` subprocesses per install).
3. Eager per-test `init_repo` calls inside `tests/test_installer.py::InstallerEndToEndTests.setUp` that are immediately discarded by the seven test methods calling `self._installed_repo(...)` and by `test_ignored_and_companion_preset_project_json_not_staged`.

Add focused behavioral regression tests and prove unchanged defect detection with two post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Memoize `manifest.hash_content` and optimize `engine.py` target scanning and optional git staging

- [x] E-01 Capture pre-edit baseline timings for `tests/test_installer.py`, then memoize `agent_workflows/manifest.py::hash_content`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_installer.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-03`.
  2. In `agent_workflows/manifest.py`, memoize `hash_content(text: str) -> str` with `@functools.lru_cache(maxsize=2048)` (or a bounded internal cached helper `_hash_content_cached` invoked by `hash_content`) so identical file contents compute `agent_workflows/manifest.py::normalize_for_hash` and SHA-256 once per process. Keep `normalize_for_hash` and `hash_content` return values, normalization rules (line endings, whitespace stripping, blank-line dropping, `description:` stripping), and type signatures identical.
  - Depends on: none
  - Expected outcome: `agent_workflows/manifest.py::hash_content` returns byte-identical digests while eliminating repeated normalization and SHA-256 hashing for identical framework file contents.
  - Execution state: performed

- [x] E-02 Optimize `agent_workflows/engine.py::collect_target_framework_files` with `os.walk` and coalesce optional `git add` subprocesses inside `agent_workflows/engine.py::_install_into_repo_impl`:
  1. In `agent_workflows/engine.py::collect_target_framework_files` and `agent_workflows/engine.py::prune_stale`, accept an optional keyword argument `sys_dir_override: Optional[Path] = None` (defaulting to `agent_workflows/project_context.py::project_system_dir(repo_root)` when `None`, preserving full backward compatibility for direct callers). Replace `workflows_dir.rglob("*")` and `skills_dir.rglob("*")` with `os.walk(..., followlinks=False)` that prunes ignored directory names in-place (`dirnames[:] = [...]` skipping `__pycache__`, `SOURCE_EXCLUDED_NAMES`, and `:Zone.Identifier` entries matching `agent_workflows/engine.py::is_ignored_source_path`, and when walking top-level `skills_dir` pruning `dirnames[:]` not in `generated_skill_packages | RETIRED_SKILL_PACKAGES | manifest_skill_dirs` where `manifest_skill_dirs` extracts the first path segment under `skills_prefix` from `manifest.files`, while still checking top-level `filenames` against `_is_framework_owned_skill_path`). Preserve exact symlink and `os.path.isfile(...)` parity (excluding broken symlinks and directories) and return the exact same `set[str]`. Compute `sys_dir` once in `agent_workflows/engine.py::_install_into_repo_impl` when `target_layout == "aw"` and thread `sys_dir_override` into `prune_stale`.
  2. Inside `agent_workflows/engine.py::_install_into_repo_impl`, coalesce the sequential return-value-discarding optional git-staging batches invoked by `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `ensure_quickstarts`, `create_setup_artifacts`, and `AW_GITIGNORE_PATH` staging into one deduplicated `agent_workflows/engine.py::_git_add_optional_batch` flush inside the existing `_batch_git_adds(plan.repo_root)` scope (flushing before any non-`add` `git_run` call and immediately before `_flush_deferred_git_adds`). Keep `ensure_inbox_readme`'s `if not git_add_optional(...)` ignored-path classification branch intact, preserve the exact `git_add_optional is not _DEFAULT_GIT_ADD_OPTIONAL` fallback for unit tests that monkeypatch `engine.git_add_optional`, preserve ignored-path tolerance and error reporting verbatim, and keep every helper's existing public signature backward-compatible.
  - Depends on: E-01
  - Expected outcome: `collect_target_framework_files` avoids `rglob("*")` stat overhead and ignored-directory descent, `_install_into_repo_impl` collapses sequential optional `git add` subprocesses into one batched invocation, and all installer, uninstall, commit, and record-placement suites pass with 0 failures.
  - Execution state: performed

### Task group 2: Eliminate eager `init_repo` waste in `tests/test_installer.py` and add behavioral regression tests

- [x] E-03 Make `tests/test_installer.py::InstallerEndToEndTests` fresh-repo creation lazy and add behavioral regression tests without deleting any test or assertion:
  1. In `tests/test_installer.py::InstallerEndToEndTests`, avoid calling `init_repo(...)` eagerly in `setUp()` for the eight methods that immediately replace `self.repo` via `self._installed_repo(...)` (`test_idempotent_rerun`, `test_prune_removes_legacy_assess_shims`, `test_no_prune_keeps_stale`, `test_shim_readme_is_not_pruned`, `test_tool_scripts_are_executable_and_staged`, `test_rollback_undo`, and `test_backup_auto_pruning`) or construct their own `sub_repo`s (`test_ignored_and_companion_preset_project_json_not_staged`) by providing `self.repo` lazily on first access (or via a cached property initialized only when read before assignment). Keep `test_fresh_install` (real subprocess `run_installer`), `test_dry_run_makes_no_changes`, `test_diff_mode` (which tests `--diff` on an uninstalled repo), `test_legacy_layout_migration`, `test_gitignored_opencode_does_not_abort`, `test_readme_templates_are_created_on_a_fresh_install`, `test_fresh_install_creates_no_repo_root_workflow_artifacts_dir`, `test_installer_summary_names_no_repo_root_run_scratch_path`, and `test_native_agent_files_mirroring` untouched on fresh uninstalled repos.
  2. Add focused behavioral regression tests in `tests/test_installer.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/manifest.py::hash_content` returns identical digests across repeated calls, line-ending variants, and `description:` wording differences while changing on substantive content edits;
     - (b) `agent_workflows/engine.py::collect_target_framework_files` (with and without `sys_dir_override`) collects nested workflow files, skips ignored directories (`__pycache__`) and broken symlinks, includes generated, retired, and manifest-tracked skill packages (plus manifest-tracked top-level skill files), and excludes unrelated user skill directories; and
     - (c) coalesced optional `git add` staging inside `agent_workflows/engine.py::_install_into_repo_impl` stages non-ignored paths, tolerates `.gitignore`-ignored paths without aborting, and honors monkeypatched `agent_workflows/engine.py::git_add_optional`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_installer.py` passes with 0 failures, zero deleted tests or assertions, untouched fresh-install, diff-mode, and version-resolution coverage, and measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: performed

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`), same-host post-edit `python3 -m pytest -m "" --durations=0 tests/test_installer.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared paths via `aw commit 16noj-qer52 -- agent_workflows/manifest.py agent_workflows/engine.py tests/test_installer.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured speedup on `tests/test_installer.py`, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_installer.py` at 39.37s across 42 tests `>= 0.5s` (35.81s across 42 tests in backlog `46fuz-mey44` at `4a2132d67`), with `InstallerEndToEndTests` at 10.46s (19 tests) and `InstallLeftoverDefaultRemoveTests` at 8.14s (25 tests).
- `cProfile` and subprocess tracing across `tests/test_installer.py::InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering`, `AwGitignoreSystemUnignoreTests.test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme`, and `InstallerEndToEndTests.test_native_agent_files_mirroring` showed:
  - 3,181 calls to `agent_workflows/manifest.py::hash_content` / `normalize_for_hash` taking 0.278s in two tests alone;
  - 9 calls to `agent_workflows/engine.py::collect_target_framework_files` taking 0.459s (~51ms per call) using `rglob("*")`; and
  - 10+ separate `git add` subprocesses per install (`_git_add_optional_batch` invoked separately by each README ensurer and setup helper).
- `agent_workflows/engine.py::_git_add_optional_batch` already checks `git_add_optional is not _DEFAULT_GIT_ADD_OPTIONAL` so monkeypatched unit tests keep working; coalescing optional adds must preserve that guard.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/manifest.py::hash_content` re-normalizes and re-hashes identical framework file contents thousands of times per test run (3,181 calls / 0.278s in two installer tests alone). |
| F-02 | High | Low | Performance | `agent_workflows/engine.py::collect_target_framework_files` uses `rglob("*")` without pruning ignored or unowned directories (0.459s across 9 calls), and `_install_into_repo_impl` spawns sequential optional `git add` subprocesses across `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `ensure_quickstarts`, `create_setup_artifacts`, and `AW_GITIGNORE_PATH` staging. |
| F-03 | Medium | Low | Performance | `tests/test_installer.py::InstallerEndToEndTests.setUp` eagerly calls `init_repo(...)` for every test even though seven methods immediately overwrite `self.repo = self._installed_repo(...)` and `test_ignored_and_companion_preset_project_json_not_staged` creates its own `sub_repo`s. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    I0["engine._install_into_repo_impl"] --> H["manifest.hash_content (LRU-memoized SHA-256)"]
    I0 --> W["engine.collect_target_framework_files (os.walk + sys_dir_override)"]
    I0 --> B["Coalesce optional git add batches inside _batch_git_adds"]
    B --> M{"git_add_optional monkeypatched?"}
    M -- "Yes" --> FB["Fallback to per-path git_add_optional"]
    M -- "No" --> FL["Single deduplicated _git_add_optional_batch flush before _flush_deferred_git_adds"]
    H --> T["tests/test_installer.py: lazy InstallerEndToEndTests.repo + behavioral regression tests"]
    W --> T
    FL --> T
    FB --> T
    T --> P["Verify mypy and suites, commit, and run 2 post-commit mutation probes"]
```

1. **`agent_workflows/manifest.py` (Remediation Risk: Low):** Memoize `hash_content` with a bounded `functools.lru_cache` while keeping `normalize_for_hash` and `hash_content` behavior identical.
2. **`agent_workflows/engine.py` (Remediation Risk: Low):** Replace `rglob("*")` in `collect_target_framework_files` with `os.walk(..., followlinks=False)` and optional `sys_dir_override` (threaded through `prune_stale`), and coalesce sequential return-value-discarding optional `git add` calls inside `_install_into_repo_impl` into one deduplicated flush while preserving `ensure_inbox_readme`'s return-value branch and the `_DEFAULT_GIT_ADD_OPTIONAL` monkeypatch fallback.
3. **`tests/test_installer.py` (Remediation Risk: Low):** Make `InstallerEndToEndTests` fresh-repo setup lazy so tests calling `_installed_repo(...)` or creating `sub_repo`s skip eager `init_repo(...)`, and add behavioral regression tests for `hash_content`, `collect_target_framework_files`, and coalesced optional `git add` staging.
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit the three declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/manifest.py`, `agent_workflows/engine.py`, and `tests/test_installer.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target file #1 (`tests/test_installer.py`) and the three measured installer hot paths (`manifest.hash_content`, `engine.collect_target_framework_files`, and optional `git add` batching), backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_installer.py` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums, plus `git diff tests/test_installer.py` confirming zero deleted tests or assertions and zero code-pinning checks.
- Regression suites: `tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: memoizes an internal pure hashing helper, optimizes internal filesystem traversal and git-add batching, and reuses an existing test template helper without changing Command-Line Interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Wave 6 plan `79gan-fok54` establish all installer isolation, non-weakening, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual output from the new `manifest.hash_content` determinism and normalization-equivalence behavioral test in `tests/test_installer.py` plus `tests/test_installer.py::ManifestInstallFlowTests` confirming 0 failures.
  - Observed evidence: `python3 -m pytest -m "" -v tests/test_installer.py::InstallerHotPathRegressionTests::test_hash_content_memoized_determinism_and_normalization_equivalence tests/test_installer.py::ManifestInstallFlowTests` (exit 0, `--randomly-seed=2309399357`): `6 workers [5 items]`, `..... [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `5 passed in 2.85s`. Also verified alongside `tests/test_manifest.py` (`18 passed in 2.81s`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_cli.py tests/test_versioning.py tests/test_record_placement.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_agent_commit_identity.py` and the new `collect_target_framework_files` behavioral parity test in `tests/test_installer.py` confirming 0 failures across `os.walk` traversal, ignored directories, owned vs user skills, and batched optional git adds.
  - Observed evidence: (1) `python3 -m pytest -m "" tests/test_cli.py tests/test_versioning.py tests/test_record_placement.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_agent_commit_identity.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `129 passed, 1 skipped, 1 xpassed in 7.99s`. (2) `python3 -m pytest -m "" -v tests/test_installer.py::InstallerHotPathRegressionTests::test_collect_target_framework_files_os_walk_parity_and_sys_dir_override tests/test_installer.py::InstallerHotPathRegressionTests::test_coalesced_optional_git_adds_stages_non_ignored_tolerates_ignored_and_honors_monkeypatch` (exit 0, `--randomly-seed=4061270132`): `6 workers [2 items]`, `.. [100%]`, `0 unlisted slow tests`, `2 passed in 2.50s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_installer.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_installer.py` confirming zero deleted tests or assertions, untouched fresh-install and version-resolution tests, and zero code-pinning checks.
  - Observed evidence: Same-host `python3 -m pytest -m "" --durations=0 tests/test_installer.py` before/after: (1) Pre-edit baseline on `6139d3fe368d22b5f7082287afeba725feb16b79`: `0 unlisted slow tests`, `182 passed in 10.85s`; `>= 0.5s` call-duration count = `34`, sum = `30.74s` (top 5: `3.11s` `test_every_existing_file_state_is_handled_without_clobbering`, `2.20s` `test_the_users_gitignore_is_managed_without_being_clobbered`, `1.51s` `test_rollback_removes_create_setup_artifacts_files`, `1.47s` `test_default_case_h_explicit_flag_overrides_saved_remove`, `1.40s` `test_native_agent_files_mirroring`). (2) Post-edit (including 3 new regression tests): `0 unlisted slow tests`, `185 passed in 9.88s` (`-0.97s` wall clock); `>= 0.5s` call-duration count = `34`, sum = `26.73s` (`-4.01s` / `-13.0%`; top 5: `2.80s` `test_every_existing_file_state_is_handled_without_clobbering`, `1.66s` `test_the_users_gitignore_is_managed_without_being_clobbered`, `1.28s` `test_native_agent_files_mirroring`, `1.13s` `test_rollback_removes_create_setup_artifacts_files`, `1.10s` `test_every_repo_shape_resolves_and_installs_to_the_right_layout`). (3) `git diff 6139d3fe368d22b5f7082287afeba725feb16b79..56db3dc7b2d7661ddd144c8ee766dd1d1ca85d13 -- tests/test_installer.py`: `278 insertions(+), 2 deletions(-)`; the only two removed lines are `self.repo = init_repo(Path(self._tmp.name) / "repo")` (replaced by lazy `@property`/`@repo.setter`) and `self.repo.parent / f"policy_staging_{label}"` (replaced by `Path(self._tmp.name) / f"policy_staging_{label}"`). Zero deleted tests or assertions, untouched fresh-install/diff-mode/version-resolution tests, and zero `inspect`/`ast`/regex/line-count code-pinning checks.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/manifest.py::hash_content --op raise --format json -- -n auto -m "" tests/test_installer.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/engine.py::collect_target_framework_files --op raise --format json -- -n auto -m "" tests/test_installer.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence: (1) Post-`E-03` commit `git rev-parse HEAD`: `56db3dc7b2d7661ddd144c8ee766dd1d1ca85d13` (`aw commit 16noj-qer52`: 3 declared paths `agent_workflows/manifest.py`, `agent_workflows/engine.py`, `tests/test_installer.py`). (2) `python3 -m mypy agent_workflows` (exit 0): `Success: no issues found in 272 source files`. (3) Bare `python3 -m pytest` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `4059 passed, 1 skipped, 7 warnings in 27.94s`. (4) Probe 1 (`agent_workflows/manifest.py::hash_content --op raise`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "56db3dc7b2d7661ddd144c8ee766dd1d1ca85d13", "mutant_failing": 112, "newly_failing": ["tests.test_installer.AwBlockMigrationTests::test_legacy_block_conversion_and_sibling_preservation", "tests.test_installer.AwBlockMigrationTests::test_reinstall_idempotence_and_declined_section", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_current_template_classifies_current", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_current_template_with_appended_line_classifies_user_owned", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_empty_content_classifies_user_owned", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_hand_written_content_classifies_user_owned", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_hash_literals_match_historical_texts", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v1_blank_lines_inserted_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v1_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v1_crlf_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v1_line_removed_classifies_user_owned", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v1_trailing_whitespace_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v2_blank_lines_inserted_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v2_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v2_crlf_classifies_known_stale", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v2_line_removed_classifies_user_owned", "tests.test_installer.ClassifyRecordsRootReadmeUnitTests::test_retired_v2_trailing_whitespace_classifies_known_stale"], "newly_failing_total": 112, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/manifest.py::hash_content", "verdict": "killed", "wall_s": 91.06}`. (5) Probe 2 (`agent_workflows/engine.py::collect_target_framework_files --op raise`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "56db3dc7b2d7661ddd144c8ee766dd1d1ca85d13", "mutant_failing": 92, "newly_failing": ["tests.test_installer.AwBlockMigrationTests::test_legacy_block_conversion_and_sibling_preservation", "tests.test_installer.AwBlockMigrationTests::test_reinstall_idempotence_and_declined_section", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.DeepCleanupTests::test_deep_cleanup_containment_and_at_risk_detection", "tests.test_installer.DeepCleanupTests::test_plan_counts_and_all_recoverable_when_committed", "tests.test_installer.DeepCleanupTests::test_workflows_litter_deep_vs_standard_uninstall", "tests.test_installer.InstallCorrectnessTests::test_rollback_removes_create_setup_artifacts_files", "tests.test_installer.InstallCorrectnessTests::test_rollback_survives_corrupt_created_files_record", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_f_unattended_install_with_nothing_saved_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_g_saved_defer_keeps_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_h_explicit_flag_overrides_saved_remove", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_p_attended_empty_answer_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_q_attended_n_keeps_leftover_and_reports_defer", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_r_yes_flag_never_prompts_and_removes", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_s_saved_defer_never_prompts_and_keeps", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_t_remember_offer_writes_defaults_leftovers_config", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_u_zero_removable_leftovers_prompts_nothing", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_report_case_j_unattended_install_reports_removal_and_recovery"], "newly_failing_total": 92, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::collect_target_framework_files", "verdict": "killed", "wall_s": 92.83}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 16noj-qer52 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/manifest.py`, `agent_workflows/engine.py`, and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 16noj-qer52 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 16noj-qer52 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

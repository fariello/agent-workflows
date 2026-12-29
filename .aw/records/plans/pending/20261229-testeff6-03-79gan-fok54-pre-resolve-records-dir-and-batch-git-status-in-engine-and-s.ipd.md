---
id: 79gan-fok54
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/79gan-fok54.jsonl; use `aw show 79gan-fok54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pre-resolve records_dir and batch git status in engine, and scope REPO_ROOT version cache in test_installer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured installer hot paths that dominate `tests/test_installer.py` (33.55s across 39 slow tests in backlog `24hat-yih93`; 61.15s across 65 tests `>= 0.5s` isolated):

1. Repeated `agent_workflows/project_context.py::project_records_dir` and `agent_workflows/project_context.py::_stored_physical_classes` lookups inside `agent_workflows/engine.py::_records_member_destination` (~50+ calls per install) by pre-resolving `records_dir` once inside `agent_workflows/engine.py::_install_into_repo_impl` after layout migration and threading an optional `records_dir_override` parameter through the README ensurers and setup-artifact helpers.
2. Duplicate `git --no-optional-locks status` subprocess spawns inside `agent_workflows/engine.py::prompt_and_run_commit`, which currently runs one `git status --porcelain -- .aw/.gitignore` subprocess followed immediately by a batched `git status --porcelain -z -uall -- <candidates>` subprocess on every install.
3. Repeated `agent_workflows/versioning.py::resolve_version` (`git --no-optional-locks describe` + `git --no-optional-locks status`, ~0.20s each) across 65+ static-source tests in `tests/test_installer.py` (invoked via `agent_workflows/engine.py::read_version(SOURCE_WORKFLOWS)` with `version_file` pointing at the static repository `VERSION` file, as well as direct `REPO_ROOT` lookups), by caching static-repository version lookups once per worker process for static-source test classes while keeping `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests` (and all temporary-source-repo tests) completely uncached.

Add focused behavioral regression coverage and back all edits with two post-commit `tools/mutation_probe.py` runs. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pre-resolve `records_dir` and batch `git status` in `agent_workflows/engine.py`

- [x] E-01 Capture pre-edit baseline timings for `tests/test_installer.py`, then pre-resolve `records_dir` across `_install_into_repo_impl` and fold `.aw/.gitignore` into the single batched `git status` probe in `prompt_and_run_commit`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_installer.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02`.
  2. In `agent_workflows/engine.py::_records_member_destination`, accept an optional keyword argument `records_dir_override: Optional[Path] = None` (defaulting to `agent_workflows/project_context.py::project_records_dir(repo_root)` when `None`, preserving full backward compatibility for direct callers).
  3. In `agent_workflows/engine.py::_install_into_repo_impl`, resolve `records_dir = project_records_dir(plan.repo_root)` once after `migrate_legacy_layout` and `migrate_root_state_records` (before `ensure_plans_readmes`; none of the README or setup helpers mutate placement configuration), and thread `records_dir_override=records_dir` through `agent_workflows/engine.py::ensure_plans_readmes`, `agent_workflows/engine.py::ensure_docs_readmes`, `agent_workflows/engine.py::ensure_prompts_readmes`, `agent_workflows/engine.py::create_setup_artifacts`, `agent_workflows/engine.py::_create_if_absent`, `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, and `agent_workflows/engine.py::_lane_bases` (each accepting optional `records_dir_override: Optional[Path] = None`). Leave companion and home placement resolution semantics byte-for-byte identical.
  4. In `agent_workflows/engine.py::prompt_and_run_commit`, remove the standalone `git --no-optional-locks status --porcelain -- .aw/.gitignore` subprocess call. Compute `_check_aw_gi = use_git and (Path(plan.repo_root) / AW_GITIGNORE_PATH).is_file()`, widen the outer batched-probe guard from `if use_git and (files_to_commit or extra_normalized):` to `if use_git and (files_to_commit or extra_normalized or _check_aw_gi):`, and include `AW_GITIGNORE_PATH` in `_all_candidates` whenever `_check_aw_gi` is true. When `_probe.returncode == 0` and `_check_aw_gi` is true and `AW_GITIGNORE_PATH` appears in `_changed` and is not already in `files_to_commit`, add `files_to_commit[AW_GITIGNORE_PATH] = _labels.get(AW_GITIGNORE_PATH, "modified")` (so a run whose sole change is a backfilled `.aw/.gitignore` still runs the probe, stages `.aw/.gitignore` if untracked, and offers and commits it identically). When `_probe.returncode != 0`, do not add `AW_GITIGNORE_PATH` to `files_to_commit` (preserving the prior `_dirty.returncode == 0` fail-safe guard).
  - Depends on: none
  - Expected outcome: `_install_into_repo_impl` eliminates ~50+ redundant `project_records_dir` / `_stored_physical_classes` lookups per install, `prompt_and_run_commit` saves one `git status` subprocess per install while preserving `.aw/.gitignore` backfill commit detection (including when `.aw/.gitignore` is the only changed path), and all installer, commit, CLI, and record-placement tests pass with 0 failures.
  - Execution state: performed

### Task group 2: Scope static-`REPO_ROOT` version caching and add behavioral regression tests in `tests/test_installer.py`

- [x] E-02 Memoize static-repository `versioning.resolve_version` lookups once per worker process for static-source test classes in `tests/test_installer.py` and add behavioral regression tests without deleting any existing test function, row, or assertion:
  1. In `tests/test_installer.py`, add a module-level autouse pytest fixture (leaving `python3 -m unittest` runs cleanly unaffected) that imports `agent_workflows.versioning`, skips wrapping when `request.cls` is one of `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, or `ResolvedIndexStampTests`, and otherwise patches `versioning.resolve_version` via `monkeypatch.setattr`. Cache results per worker process in a module dictionary keyed by `(Path(repo_root).resolve(), Path(version_file).resolve() if version_file is not None else None)` strictly when `Path(repo_root).resolve()` belongs to `{REPO_ROOT.resolve(), (REPO_ROOT / ".aw" / "system").resolve(), SOURCE_WORKFLOWS.resolve()}` and `version_file` is either `None` or resolves to `(REPO_ROOT / ".aw" / "system" / "VERSION").resolve()` or `(REPO_ROOT / ".agents" / "workflows" / "VERSION").resolve()` (matching both `agent_workflows/engine.py::read_version(SOURCE_WORKFLOWS)` calls, which pass `version_file=_nested_bundle_version_path(source_root)`, and direct `resolve_version(REPO_ROOT)` calls). Pass all other `repo_root` or `version_file` arguments straight through to the original unwrapped `resolve_version`.
  2. Add focused behavioral regression tests in `tests/test_installer.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/engine.py::prompt_and_run_commit` still detects, offers, and commits a modified `.aw/.gitignore` when `.aw/.gitignore` is the only changed path on disk (empty `installed`, `pruned`, `extra_commit_paths`, the D85 backfill case); and
     - (b) `agent_workflows/engine.py::_records_member_destination` with `records_dir_override` matches `project_records_dir` for `.aw/records/...` paths and returns `repo_root / rel` for non-records paths.
  3. Keep every existing test function, preservation row, overwrite-prompt row, layout row, and template-immutability check in `tests/test_installer.py` 100% intact (zero deleted `def test_` functions).
  - Depends on: E-01
  - Expected outcome: `tests/test_installer.py` passes with 0 failures, zero deleted tests or assertions, untouched version-resolution tests, and a substantial wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: performed

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-03 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, targeted regression suites (`tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`), same-host post-edit `python3 -m pytest -m "" --durations=0 tests/test_installer.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green `E-01` and `E-02` edits across the two declared paths via `aw commit 79gan-fok54 -- agent_workflows/engine.py tests/test_installer.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction against the `E-01` baseline in `tests/test_installer.py`, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Baseline profiling on current HEAD measured `tests/test_installer.py` at 61.15s across 65 tests `>= 0.5s` (33.55s across 39 tests in backlog `24hat-yih93`), spread across `InstallerEndToEndTests` (13.61s across 16 tests), `InstallLeftoverDefaultRemoveTests` (9.98s across 12 tests), `AwBlockMigrationTests` (3.23s), `RecordsRootReadmeRepairBehavioralTests` (3.17s), `AwGitignoreSystemUnignoreTests` (3.10s), and `InstallPreservationTests` (3.04s).
- `cProfile` and subprocess tracing on `tests/test_installer.py::InstallPreservationTests.test_every_existing_file_state_is_handled_without_clobbering` showed:
  - 427 calls to `agent_workflows/engine.py::_records_member_destination` (0.256s) driving 405 calls to `agent_workflows/project_context.py::project_records_dir` (0.253s) and 627 calls to `agent_workflows/project_context.py::_stored_physical_classes` (0.446s);
  - 2 separate `git --no-optional-locks status` calls inside `agent_workflows/engine.py::prompt_and_run_commit` (one solely for `AW_GITIGNORE_PATH` and one immediately following for `_all_candidates`); and
  - 0.195s per `versioning.resolve_version(REPO_ROOT)` (`git describe` + `_worktree_is_dirty`) repeated on every separate `run_installer_inproc` / `CLI.main(["install", ...])` test because `engine.run`'s `cache_scope()` exits at the end of each call.
- `tests/test_installer.py::VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests` are the test classes that exercise live git/VERSION resolution or custom source checkouts and must stay uncached.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | Over 65 static-`REPO_ROOT` tests in `tests/test_installer.py` re-run `versioning.resolve_version(REPO_ROOT)` (`git describe` + `git status`, ~0.20s each) on every test because `engine.run`'s `cache_scope()` exits per call. |
| F-02 | Medium | Low | Performance | `agent_workflows/engine.py::_records_member_destination` re-resolves `project_context.project_records_dir` and `_stored_physical_classes` ~50+ times per `install_into_repo` instead of accepting a pre-resolved `records_dir_override`. |
| F-03 | Medium | Low | Performance | `agent_workflows/engine.py::prompt_and_run_commit` spawns a dedicated `git status --porcelain -- .aw/.gitignore` subprocess immediately before its batched `git status --porcelain -z -uall` probe. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    I0["engine._install_into_repo_impl"] --> M["Run migrate_legacy_layout and migrate_root_state_records"]
    M --> R["Pre-resolve records_dir once via project_records_dir"]
    R --> E["Pass records_dir_override to README ensurers, create_setup_artifacts, _create_if_absent, and lane helpers"]
    E --> C["prompt_and_run_commit"]
    C --> G{"use_git and (files_to_commit or extra_normalized or _check_aw_gi)?"}
    G -- "No" --> SKIP["Skip git status probe"]
    G -- "Yes" --> BAT["Build _all_candidates (including AW_GITIGNORE_PATH if _check_aw_gi) and run single batched git status"]
    BAT --> INC["If returncode == 0 and AW_GITIGNORE_PATH in _changed, add to files_to_commit"]
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Add optional `records_dir_override` to `_records_member_destination`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts`, `_create_if_absent`, `migrate_local_lanes_to_untracked`, and `_lane_bases` inside `_install_into_repo_impl`, and merge the `.aw/.gitignore` check into `prompt_and_run_commit`'s single batched `git status` call (widening the outer probe guard so `.aw/.gitignore`-only runs still execute the probe).
2. **`tests/test_installer.py` (Remediation Risk: Low):** Add a scoped autouse pytest fixture caching static-repository `versioning.resolve_version` calls (`REPO_ROOT`, `.aw/system`, `SOURCE_WORKFLOWS` with default `None` or static `VERSION` file) once per worker process for static-source classes (excluding `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests`), and add behavioral regression tests for `.aw/.gitignore`-only commits and `_records_member_destination` override parity.
3. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, regression suites (including `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`), bare `python3 -m pytest`, and same-host post-edit `--durations=0` timings against the `E-01` baseline; commit the two declared paths via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/engine.py` and `tests/test_installer.py`.
- Under-scope: none. Covers backlog `24hat-yih93` target file #2 (`tests/test_installer.py`) and the measured `engine.py` bottlenecks (`_records_member_destination` and `prompt_and_run_commit`), backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_installer.py` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums, plus `git diff tests/test_installer.py` confirming zero deleted tests, rows, or assertions and zero code-pinning checks.
- Regression suites: `tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: pre-resolves internal destination directory lookups and batches an internal `git status` call without changing command-line interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `91haj-qaq98` establish all installer isolation, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_cli.py tests/test_versioning.py tests/test_record_placement.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_agent_commit_identity.py` and the new `.aw/.gitignore`-only `prompt_and_run_commit` and `_records_member_destination` override behavioral tests in `tests/test_installer.py` confirming 0 failures.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_cli.py tests/test_versioning.py tests/test_record_placement.py tests/test_install_commit.py tests/test_install_report_truth.py tests/test_agent_commit_identity.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `129 passed, 1 skipped, 1 xpassed in 8.69s`
    - New behavioral regression tests in `tests/test_installer.py` (`python3 -m pytest -o addopts="" -v tests/test_installer.py -k "RecordsDirOverrideAndAwGitignoreBatchCommitTests or ..."`, exit 0):
      `tests/test_installer.py::RecordsDirOverrideAndAwGitignoreBatchCommitTests::test_records_member_destination_override_matches_project_records_dir PASSED`
      `tests/test_installer.py::RecordsDirOverrideAndAwGitignoreBatchCommitTests::test_prompt_and_run_commit_commits_modified_aw_gitignore_when_sole_change PASSED`
    - Unittest compatibility check (`python3 -m unittest tests.test_installer.RecordsDirOverrideAndAwGitignoreBatchCommitTests`, exit 0):
      `Ran 2 tests in 0.076s` / `OK`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_installer.py` outputs confirming 0 failures and measurable wall-clock and `>= 0.5s` call-duration reduction, passing output from `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests`, and `git diff tests/test_installer.py` confirming zero deleted tests, rows, or assertions and zero code-pinning checks.
  - Observed evidence:
    - Same-host pre-edit baseline at `c1c92c9aacf8ab0288aba7137bb538d918e3d03f` (`python3 -m pytest -m "" --durations=0 tests/test_installer.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `180 passed in 11.44s`
      Call durations: 130 entries (`>= 0.005s`), total call sum `55.33s`; `>= 0.5s` count `43`, `>= 0.5s` call-duration sum `38.46s` (top 3: `2.95s` `InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering`, `2.60s` `UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered`, `1.63s` `InstallerEndToEndTests::test_native_agent_files_mirroring`).
    - Same-host post-edit run (`python3 -m pytest -m "" --durations=0 tests/test_installer.py`, exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `182 passed in 10.47s`
      Call durations: 132 entries (`>= 0.005s`), total call sum `48.81s` (`-6.52s`); `>= 0.5s` count `36`, `>= 0.5s` call-duration sum `30.60s` (`-7.86s`, `-20.4%`; top 3: `2.70s` `InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering`, `1.85s` `UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered`, `1.39s` `TargetLayoutResolutionTests::test_every_repo_shape_resolves_and_installs_to_the_right_layout`).
    - Uncached version-resolution test classes (`python3 -m pytest -o addopts="" -v tests/test_installer.py -k "RecordsDirOverrideAndAwGitignoreBatchCommitTests or VersionResolutionTests or NestedSourceSiblingVersionTests or ResolvedVersionStampTests or ResolvedIndexStampTests"`, exit 0):
      All 16 tests across `VersionResolutionTests` (3), `NestedSourceSiblingVersionTests` (5), `ResolvedVersionStampTests` (3), and `ResolvedIndexStampTests` (5) plus 2 new behavioral tests passed (`18 passed, 164 deselected in 2.50s`).
    - Diff verification (`git diff --numstat c1c92c9aacf8ab0288aba7137bb538d918e3d03f..ac9206a4ebd96fe21afc4944290ea12f7da1cc50 -- tests/test_installer.py`):
      `205	0	tests/test_installer.py`
      Zero lines removed: zero deleted `def test_` functions, zero deleted rows or assertions, and zero `inspect`, `ast`, regex, or line-count code-pinning checks.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/engine.py::install_into_repo --op return-none --format json -- -n auto -m "" tests/test_installer.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/engine.py::prompt_and_run_commit --op raise --format json -- -n auto -m "" tests/test_installer.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-02` commit (`git rev-parse HEAD`): `ac9206a4ebd96fe21afc4944290ea12f7da1cc50`
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0, core merge gate):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 27.25s`
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/engine.py::install_into_repo --op return-none --format json -- -n auto -m "" tests/test_installer.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "ac9206a4ebd96fe21afc4944290ea12f7da1cc50", "mutant_failing": 89, "newly_failing": ["tests.test_installer.AwBlockMigrationTests::test_legacy_block_conversion_and_sibling_preservation", "tests.test_installer.AwBlockMigrationTests::test_reinstall_idempotence_and_declined_section", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_fresh_scratch_repo_install_has_no_plan_review_long", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.DeepCleanupTests::test_deep_cleanup_containment_and_at_risk_detection", "tests.test_installer.DeepCleanupTests::test_plan_counts_and_all_recoverable_when_committed", "tests.test_installer.DeepCleanupTests::test_workflows_litter_deep_vs_standard_uninstall", "tests.test_installer.InstallCorrectnessTests::test_rollback_removes_create_setup_artifacts_files", "tests.test_installer.InstallCorrectnessTests::test_rollback_survives_corrupt_created_files_record", "tests.test_installer.InstallCorrectnessTests::test_run_multi_repo_isolates_systemexit", "tests.test_installer.InstallCorrectnessTests::test_run_returns_nonzero_when_a_repo_is_not_a_directory", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_f_unattended_install_with_nothing_saved_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_g_saved_defer_keeps_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_h_explicit_flag_overrides_saved_remove", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_p_attended_empty_answer_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_q_attended_n_keeps_leftover_and_reports_defer", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_r_yes_flag_never_prompts_and_removes", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_s_saved_defer_never_prompts_and_keeps", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_t_remember_offer_writes_defaults_leftovers_config"], "newly_failing_total": 89, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::install_into_repo", "verdict": "killed", "wall_s": 93.54}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/engine.py::prompt_and_run_commit --op raise --format json -- -n auto -m "" tests/test_installer.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "ac9206a4ebd96fe21afc4944290ea12f7da1cc50", "mutant_failing": 45, "newly_failing": ["tests.test_installer.AwGitignoreSystemUnignoreTests::test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme", "tests.test_installer.AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved", "tests.test_installer.InstallCorrectnessTests::test_run_multi_repo_isolates_systemexit", "tests.test_installer.InstallCorrectnessTests::test_run_returns_nonzero_when_a_repo_is_not_a_directory", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_f_unattended_install_with_nothing_saved_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_g_saved_defer_keeps_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_default_case_h_explicit_flag_overrides_saved_remove", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_p_attended_empty_answer_removes_leftover", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_q_attended_n_keeps_leftover_and_reports_defer", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_r_yes_flag_never_prompts_and_removes", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_s_saved_defer_never_prompts_and_keeps", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_t_remember_offer_writes_defaults_leftovers_config", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_prompt_case_u_zero_removable_leftovers_prompts_nothing", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_report_case_j_unattended_install_reports_removal_and_recovery", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_report_case_k_saved_defer_install_emits_no_removal_report", "tests.test_installer.InstallLeftoverDefaultRemoveTests::test_report_case_l_no_leftovers_emits_no_removal_report", "tests.test_installer.InstallPreservationTests::test_every_existing_file_state_is_handled_without_clobbering", "tests.test_installer.InstallerEndToEndTests::test_backup_auto_pruning", "tests.test_installer.InstallerEndToEndTests::test_dry_run_makes_no_changes", "tests.test_installer.InstallerEndToEndTests::test_fresh_install"], "newly_failing_total": 45, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::prompt_and_run_commit", "verdict": "killed", "wall_s": 81.51}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 79gan-fok54 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py` and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 79gan-fok54 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 79gan-fok54 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

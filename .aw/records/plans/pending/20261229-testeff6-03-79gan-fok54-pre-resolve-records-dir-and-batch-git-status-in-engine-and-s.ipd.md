---
id: 79gan-fok54
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/79gan-fok54.jsonl; use `aw show 79gan-fok54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pre-resolve records_dir and batch git status in engine, and scope REPO_ROOT version cache in test_installer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured installer hot paths that dominate `tests/test_installer.py` (33.55s across 39 slow tests in backlog `24hat-yih93`; 61.15s across 65 tests `>= 0.5s` isolated):

1. Repeated `agent_workflows/project_context.py::project_records_dir` and `agent_workflows/project_context.py::_stored_physical_classes` lookups inside `agent_workflows/engine.py::_records_member_destination` (~50+ calls per install) by pre-resolving `records_dir` once inside `agent_workflows/engine.py::_install_into_repo_impl` after layout migration and threading an optional `records_dir_override` parameter through the README ensurers and setup-artifact helpers.
2. Duplicate `git --no-optional-locks status` subprocess spawns inside `agent_workflows/engine.py::prompt_and_run_commit`, which currently runs one `git status --porcelain -- .aw/.gitignore` subprocess followed immediately by a batched `git status --porcelain -z -uall -- <candidates>` subprocess on every install.
3. Repeated `agent_workflows/versioning.py::resolve_version` (`git --no-optional-locks describe` + `git --no-optional-locks status`, ~0.20s each) across 65+ static-`REPO_ROOT` tests in `tests/test_installer.py`, by caching the static `REPO_ROOT` version once per worker process for static-source test classes while keeping `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests` (and all temporary-source-repo tests) completely uncached.

Add focused behavioral regression coverage and back all edits with two post-commit `tools/mutation_probe.py` runs. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pre-resolve `records_dir` and batch `git status` in `agent_workflows/engine.py`

- [ ] E-01 Capture pre-edit baseline timing for `tests/test_installer.py`, then pre-resolve `records_dir` across `_install_into_repo_impl` and fold `.aw/.gitignore` into the single batched `git status` probe in `prompt_and_run_commit`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_installer.py` on the unmodified base commit and record the pass summary and wall-clock duration for `V-02`.
  2. In `agent_workflows/engine.py::_records_member_destination`, accept an optional keyword argument `records_dir_override: Optional[Path] = None` (defaulting to `agent_workflows/project_context.py::project_records_dir(repo_root)` when `None`, preserving full backward compatibility for direct callers).
  3. In `agent_workflows/engine.py::_install_into_repo_impl`, resolve `records_dir = project_records_dir(plan.repo_root)` once after `migrate_legacy_layout` (and refresh it if a step mutates placement configuration) and thread `records_dir_override=records_dir` into `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `_write_readme_if_missing`, and `create_setup_artifacts` (each accepting optional `records_dir_override: Optional[Path] = None`). Leave companion/home placement resolution semantics byte-for-byte identical.
  4. In `agent_workflows/engine.py::prompt_and_run_commit`, remove the standalone `git --no-optional-locks status --porcelain -- .aw/.gitignore` subprocess call and fold `AW_GITIGNORE_PATH` (when `(Path(plan.repo_root) / AW_GITIGNORE_PATH).is_file()`) directly into `_all_candidates` for the existing single batched `git --no-optional-locks status --porcelain -z -uall --` probe. When `AW_GITIGNORE_PATH` appears in `_changed` and is not already in `files_to_commit`, add `files_to_commit[AW_GITIGNORE_PATH] = _labels.get(AW_GITIGNORE_PATH, "modified")` (so a run whose sole change is a backfilled `.aw/.gitignore` still offers and commits `.aw/.gitignore` identically).
  - Depends on: none
  - Expected outcome: `_install_into_repo_impl` eliminates ~50+ redundant `project_records_dir` / `_stored_physical_classes` lookups per install, `prompt_and_run_commit` saves one `git status` subprocess per install while preserving `.aw/.gitignore` backfill commit detection, and all installer, CLI, and record-placement tests pass with 0 failures.
  - Execution state: pending

### Task group 2: Scope static-`REPO_ROOT` version caching and add behavioral regression tests in `tests/test_installer.py`

- [ ] E-02 Memoize static-`REPO_ROOT` `versioning.resolve_version` once per worker process for static-source test classes in `tests/test_installer.py` and add behavioral regression tests without deleting any existing test function, row, or assertion:
  1. In `tests/test_installer.py`, add a module-level autouse pytest fixture (leaving `python3 -m unittest` runs cleanly unaffected) that computes `_STATIC_REPO_ROOT_VERSION = VER.resolve_version(REPO_ROOT)` once per worker process and wraps `VER.resolve_version` so calls whose `Path(repo_root).resolve() == REPO_ROOT.resolve()` and `version_file is None` return the cached string without re-spawning `git --no-optional-locks describe` and `git --no-optional-locks status` across 65+ static-source tests. Explicitly bypass the wrapper for `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests` (via `request.cls` check), and always pass through uncached for any non-`REPO_ROOT` `repo_root` or explicit `version_file`.
  2. Add focused behavioral regression tests in `tests/test_installer.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/engine.py::prompt_and_run_commit` still detects, offers, and commits a modified `.aw/.gitignore` when `.aw/.gitignore` is the only changed path on disk (the D85 backfill case); and
     - (b) `agent_workflows/engine.py::_records_member_destination` with `records_dir_override` matches `project_records_dir` for `.aw/records/...` paths and returns `repo_root / rel` for non-records paths.
  3. Keep every existing test function, preservation row, overwrite-prompt row, layout row, and template-immutability check in `tests/test_installer.py` 100% intact (zero deleted `def test_` functions).
  - Depends on: E-01
  - Expected outcome: `tests/test_installer.py` passes with 0 failures, zero deleted tests or assertions, untouched version-resolution tests, and a substantial wall-clock reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits across the two declared paths via `aw commit 79gan-fok54 -- agent_workflows/engine.py tests/test_installer.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), regression suites (`tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`), same-host post-edit `python3 -m pytest -m "" tests/test_installer.py`, and the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measurable wall-clock reduction against the `E-01` baseline in `tests/test_installer.py`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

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
    I0["engine._install_into_repo_impl"] --> M["Run migrate_legacy_layout"]
    M --> R["Pre-resolve records_dir once via project_records_dir"]
    R --> E["Pass records_dir_override to README ensurers and create_setup_artifacts"]
    E --> C["prompt_and_run_commit"]
    C --> G{"AW_GITIGNORE_PATH exists on disk?"}
    G -- "Yes" --> ADD["Include AW_GITIGNORE_PATH in _all_candidates"]
    G -- "No" --> BAT["Run single batched git status --porcelain -z -uall"]
    ADD --> BAT
    BAT --> INC["Add AW_GITIGNORE_PATH to files_to_commit if present in _changed"]
```

1. **`agent_workflows/engine.py` (Remediation Risk: Low):** Add optional `records_dir_override` to `_records_member_destination` and its README/setup callers inside `_install_into_repo_impl`, and merge the `.aw/.gitignore` check into `prompt_and_run_commit`'s single batched `git status` call.
2. **`tests/test_installer.py` (Remediation Risk: Low):** Add a scoped autouse pytest fixture caching `resolve_version(REPO_ROOT)` once per worker process for static-source classes (excluding `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests`), and add behavioral regression tests for `.aw/.gitignore`-only commits and `_records_member_destination` override parity.
3. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the two declared paths via `aw commit`, verify `mypy`, regression suites, bare `python3 -m pytest`, and same-host post-edit timings against the `E-01` baseline, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/engine.py` and `tests/test_installer.py`.
- Under-scope: none. Covers backlog `24hat-yih93` target file #2 (`tests/test_installer.py`) and the measured `engine.py` bottlenecks (`_records_member_destination` and `prompt_and_run_commit`), backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_installer.py` pass outputs and wall-clock timings, plus `git diff tests/test_installer.py` confirming zero deleted tests, rows, or assertions and zero code-pinning checks.
- Regression suites: `tests/test_cli.py`, `tests/test_versioning.py`, and `tests/test_record_placement.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: pre-resolves internal destination directory lookups and batches an internal `git status` call without changing command-line interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Wave 5 plan `91haj-qaq98` establish all installer isolation, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_cli.py tests/test_versioning.py tests/test_record_placement.py` and the new `.aw/.gitignore`-only `prompt_and_run_commit` and `_records_member_destination` override behavioral tests in `tests/test_installer.py` confirming 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" tests/test_installer.py` outputs confirming 0 failures and measurable wall-clock reduction, passing output from `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests`, and `git diff tests/test_installer.py` confirming zero deleted tests, rows, or assertions and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/engine.py::install_into_repo --op return-none --format json -- -n auto -m "" tests/test_installer.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/engine.py::prompt_and_run_commit --op raise --format json -- -n auto -m "" tests/test_installer.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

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

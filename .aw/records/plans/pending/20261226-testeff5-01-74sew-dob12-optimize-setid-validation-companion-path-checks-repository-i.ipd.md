---
id: 74sew-dob12
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/74sew-dob12.jsonl; use `aw show 74sew-dob12`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize setid validation, companion path checks, repository_id6s, and synth E2E/engine fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate four measured shared production bottlenecks that dominate the end-to-end (E2E) and engine test suites `tests/test_synth_e2e.py` (23.14s in backlog `36vip-buv51`, 21.58s isolated), `tests/test_synth_engine_spec.py` (23.05s in backlog, 21.90s isolated), and `tests/test_synth_finalize.py` (49.19s in backlog, 46.84s isolated), as well as real `aw synth` runs:

1. Unnecessary repository-wide artifact-identifier scans inside `agent_workflows/config.py::validate_setid_for_authoring` when the candidate Set identifier cannot match any artifact-identifier shape.
2. Unconditional `Path.resolve()` syscalls inside `agent_workflows/research_contract.py::companion_owner_stem` on paths that do not contain a `.data` companion segment.
3. Eager `Path.resolve()` calls on nonexistent directories inside `agent_workflows/check_engine.py::_type_dirs`.
4. Duplicate directory walks inside `agent_workflows/artifact_adopt.py::repository_id6s` when Step 1's unindexed walk already traversed the repository records root, plus missing `agent_workflows/selectors.py::scan_once` scoping.

Also migrate `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` from bare `atexit.register` cleanup to `tests/support.py::register_process_tempdir` and add behavioral regression coverage backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize shared Set-identifier, companion-path, and repository-ID hot paths

- [x] E-01 Capture pre-edit baseline timings for `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, then optimize `agent_workflows/config.py::validate_setid_for_authoring` and `agent_workflows/research_contract.py::companion_owner_stem`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py` on the unmodified base commit. Record the pass summary and wall-clock duration for the `V-03` before-and-after comparison.
  2. In `agent_workflows/config.py::validate_setid_for_authoring`, inspect `setid` before calling `agent_workflows/artifact_core.py::global_artifact_ids`. Call `global_artifact_ids(repo_root)` only when `agent_workflows/artifact_core.py::is_valid_artifact_id(setid)` returns `True` (every value returned by `global_artifact_ids` matches `is_valid_artifact_id`, so a candidate Set identifier such as `cachelyr` or `testeff5` that fails `is_valid_artifact_id` cannot collide with an existing repository artifact identifier). Always collect explicit `forbidden_ids`, always pass `own_id`, and always delegate to `agent_workflows/artifact_naming.py::validate_mnemonic_set_id` with `agent_workflows/config.py::get_setid_policy` so all syntax, length, 10-character artifact-identifier (`id10`), `own_id`, `forbidden_ids`, and 6-character artifact-identifier (`id6`) collision checks remain identical.
  3. In `agent_workflows/research_contract.py::companion_owner_stem`, avoid redundant `Path.resolve()` calls when the path is not inside a companion directory:
     - When `research_root is None`, inspect `Path(path).parts` directly (unchanged behavior).
     - When `research_root is not None`, attempt lexical `rel = p.relative_to(rr)` first when `p` and `rr` share the same prefix. Return `None` without calling `p.resolve()` or `rr.resolve()` only when all four conditions hold: lexical `p.relative_to(rr)` succeeded, `".."` is not in `rel.parts`, no component in `rel.parts` ends with `agent_workflows/research_contract.py::COMPANION_SUFFIX`, and neither `p` nor any intermediate segment between `rr` and `p` is a symlink (`os.path.islink`).
     - Fall back to `p.resolve().relative_to(rr.resolve())` whenever lexical containment fails, `".."` appears in `rel.parts`, any component ends with `COMPANION_SUFFIX`, or a symlink is present. This preserves exact parity for symlinked companion directories, parent-traversal paths, and external paths.
  - Depends on: none
  - Expected outcome: `validate_setid_for_authoring` skips `global_artifact_ids` for non-artifact-ID Set identifiers while catching every artifact-ID collision, `companion_owner_stem` preserves exact symlink, parent-traversal, and boundary semantics with fewer `realpath` syscalls, and existing unit tests pass with 0 failures.
  - Execution state: performed

- [x] E-02 Optimize `agent_workflows/check_engine.py::_type_dirs` and `agent_workflows/artifact_adopt.py::repository_id6s`:
  1. In `agent_workflows/check_engine.py::_type_dirs`, guard `_add(p)` with `if not p.is_dir(): return` inside the `try ... except OSError: return` block before calling `p.resolve()`. Nonexistent candidate directories (such as legacy `.agents/<type>` trees in version-2 `.aw/records/` repositories) then skip `realpath` while preserving `OSError` handling. When `agent_workflows/selectors.py::current_scan_cache()` is active, cache `tuple(out)` under the namespaced key `("check_engine._type_dirs", str(repo_root), record_type)` and return `list(cached)` so callers cannot mutate the cached entry.
  2. In `agent_workflows/artifact_adopt.py::repository_id6s`, enter `with _selectors.scan_once():` alongside `with _am.scan_once():` so repeated `_type_dirs`, `_iter_type_files`, and ignored-dir lookups share one scan cache within a single `repository_id6s` call.
  3. In `agent_workflows/artifact_adopt.py::repository_id6s`, initialize `walked_records_res: Optional[Path] = None` before Step 1 and assign `walked_records_res = records_res` only after Step 1's unindexed `os.walk(records_res)` loop completes cleanly without raising. In Step 2, before calling `agent_workflows/check_engine.py::_iter_type_files(repo_root, record_type, include_retired=True)`, inspect `agent_workflows/check_engine.py::_type_dirs(repo_root, record_type)`:
     - Skip calling `_iter_type_files` for that `record_type` only when `walked_records_res is not None` and every directory `d` returned by `_type_dirs` satisfies all four conditions: `d.resolve()` lies strictly inside `walked_records_res` (`rel = d.resolve().relative_to(walked_records_res)` with non-empty `rel.parts`), `rel.parts[0]` is not in `agent_workflows/artifact_adopt.py::_UNINDEXED_SKIP_DIRS`, no segment in `rel.parts` is in `(".data", "runs", "untracked")`, and neither `d` nor any segment between `walked_records_res` and `d` is a symlink (`os.path.islink`, because `os.walk(..., followlinks=False)` does not descend into symlinked directories).
     - Otherwise call `_iter_type_files(repo_root, record_type, include_retired=True)` unchanged (do not filter inside `_iter_type_files`, which would risk poisoning the shared `selectors.scan_once()` cache). This keeps Step 2 active for the indexed `index.db` branch, legacy `.agents/` directories, staged companion directories, symlinked type directories, partial Step 1 failures, and any directory outside `walked_records_res`, preserving exact union semantics across all three identity sources (metadata logs, filename identity slots, and research/roadmap body-quoted declarations).
  - Depends on: E-01
  - Expected outcome: `repository_id6s` and `_type_dirs` return identical identifier sets across `tests/test_artifact_adopt.py`, `tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`, `tests/test_check_engine.py`, `tests/test_synth_e2e.py`, and `tests/test_synth_engine_spec.py` while sharply cutting `realpath` and duplicate `os.walk` calls without scan-cache pollution.
  - Execution state: performed

### Task group 2: Register process tempdirs and add behavioral regression coverage in synth suites

- [x] E-03 Update `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` to register process-cached template directories cleanly and add behavioral regression checks:
  1. In `tests/test_synth_e2e.py::_get_template_repo`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (importing `support` from `tests` and passing a cache-reset callback that clears `_TEMPLATE_REPO`; remove the unused `atexit` import if no longer referenced). In `tests/test_synth_e2e.py::_setup_e2e_env`, pass `ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid")` to `shutil.copytree`.
  2. In `tests/test_synth_engine_spec.py::_get_template_repo`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (passing `reset=_TEMPLATE_REPO_CACHE.clear`; remove the unused `atexit` import if no longer referenced). In `tests/test_synth_engine_spec.py::_init_repo`, pass `ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid")` to `shutil.copytree`.
  3. Add focused behavioral regression tests in `tests/test_synth_engine_spec.py` (following the behavioral-testing contract with no `inspect`, `ast`, regex, or line-count code-pinning checks) verifying that:
     - (a) `validate_setid_for_authoring` rejects a 6-character candidate matching an existing repository `id6` while accepting a non-ID Set identifier such as `cachelyr`;
     - (b) `companion_owner_stem` returns the owner stem for a file inside a `.data` companion directory (including through a symlinked directory and parent-traversal `".."` path) and returns `None` for a regular research file outside `.data`; and
     - (c) `repository_id6s` still discovers an artifact placed under a legacy `.agents/plans/` directory alongside `.aw/records/` when `index.db` is absent.
     Keep all existing tests and assertions in both files intact (zero deleted test functions).
  - Depends on: E-01, E-02
  - Expected outcome: Both `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` pass with 0 failures, zero deleted tests or assertions, deterministic tempdir teardown, and lower measured wall-clock time than the `E-01` baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-04 Commit the `E-01` through `E-03` edits across the six declared paths via `aw commit 74sew-dob12 -- agent_workflows/config.py agent_workflows/research_contract.py agent_workflows/check_engine.py agent_workflows/artifact_adopt.py tests/test_synth_e2e.py tests/test_synth_engine_spec.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), all regression suites named in `V-01` and `V-02`, the post-edit timing run on `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` for comparison against the `E-01` pre-edit baseline, and the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured wall-clock reduction against the `E-01` baseline in `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Baseline profiling on current HEAD measured `tests/test_synth_e2e.py` at 21.58s across 12 slow tests (23.14s in backlog `36vip-buv51`) and `tests/test_synth_engine_spec.py` at 21.90s across 19 slow tests (23.05s across 20 tests in backlog `36vip-buv51`).
- `cProfile` on `tests/test_synth_e2e.py::test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine` (6.10s) showed 53 calls to `agent_workflows/artifact_adopt.py::repository_id6s` (1.28s, 21% of total), 829 calls to `agent_workflows/check_engine.py::_iter_type_files` (0.86s), 3,437 calls to `agent_workflows/research_contract.py::companion_owner_stem` (0.74s), and 25,435 `realpath` calls (0.95s).
- `cProfile` on `tests/test_synth_engine_spec.py::test_reject_after_synth_refine_use_from_run_and_reuse_refine` (2.55s) showed 35 calls to `repository_id6s` (0.69s, 27% of total), 443 calls to `_iter_type_files` (0.47s), and 15 calls to `agent_workflows/config.py::validate_setid_for_authoring` (0.31s), which unconditionally calls `agent_workflows/artifact_core.py::global_artifact_ids` even for non-ID Set identifiers.
- `agent_workflows/artifact_adopt.py::repository_id6s` already wraps its body in `agent_workflows/artifact_meta.py::scan_once` (from Wave 4 `29dob-xef15`), but does not enter `agent_workflows/selectors.py::scan_once` and still runs Step 2's 8-type `_iter_type_files` sweep over `records_root` even after Step 1's unindexed branch already walked `records_root`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/config.py::validate_setid_for_authoring` invokes `agent_workflows/artifact_core.py::global_artifact_ids` (triggering full `repository_id6s` scans) even when the candidate Set identifier does not match `is_valid_artifact_id` and therefore cannot collide with any artifact identifier. |
| F-02 | High | Low | Performance | `agent_workflows/artifact_adopt.py::repository_id6s` repeats an 8-type `check_engine._iter_type_files` walk across `records_root` after Step 1 already walked `records_root`, while `agent_workflows/check_engine.py::_type_dirs` calls `Path.resolve()` before checking `p.is_dir()`. |
| F-03 | High | Low | Performance | `agent_workflows/research_contract.py::companion_owner_stem` calls `p.resolve()` and `rr.resolve()` unconditionally on every scanned research path (3,437 calls in one E2E test) even when no `.data` component, parent-traversal segment, or symlink is present. |
| F-04 | Low | Low | Reliability | `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` clean up worker template directories via bare `atexit.register` instead of `tests/support.py::register_process_tempdir`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S0["repository_id6s enters artifact_meta.scan_once and selectors.scan_once"] --> IDX{"Step 1: index.db exists?"}
    IDX -- "Yes" --> QRY["Query index.db; walked_records_res stays None"]
    IDX -- "No" --> WALK["Scan meta/*.jsonl and os.walk(records_res)"]
    WALK --> WOK{"os.walk completed without error?"}
    WOK -- "Yes" --> MARK["Set walked_records_res = records_res"]
    WOK -- "No" --> KEEP["Keep walked_records_res = None"]
    QRY --> S2["Step 2: for each record_type in SUPPORTED, call _type_dirs"]
    MARK --> S2
    KEEP --> S2
    S2 --> COV{"walked_records_res set and every _type_dirs entry non-symlinked inside it outside skipped dirs?"}
    COV -- "Yes" --> SKIP["Skip _iter_type_files for this record_type"]
    COV -- "No" --> FULL["Run _iter_type_files unchanged (cache-safe)"]
```

1. **`agent_workflows/config.py` and `agent_workflows/research_contract.py` (Remediation Risk: Low):** Guard `global_artifact_ids` in `validate_setid_for_authoring` with `is_valid_artifact_id(setid)` and add a symlink- and parent-traversal-safe lexical fast path in `companion_owner_stem`.
2. **`agent_workflows/check_engine.py` and `agent_workflows/artifact_adopt.py` (Remediation Risk: Low):** Guard `p.is_dir()` inside `try ... except OSError` before `p.resolve()` in `_type_dirs`, cache `tuple(out)` under `("check_engine._type_dirs", str(repo_root), record_type)` inside `selectors.current_scan_cache()` returning `list(cached)`, enter `selectors.scan_once()` inside `repository_id6s`, record `walked_records_res` only after Step 1's unindexed walk finishes cleanly, and skip `_iter_type_files` per `record_type` in Step 2 only when every `_type_dirs` entry is non-symlinked and covered by `walked_records_res`.
3. **`tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` (Remediation Risk: Low):** Register cached template tempdirs through `tests/support.py::register_process_tempdir`, filter transient git lock files with `shutil.ignore_patterns`, and add behavioral regression tests for Set-ID collision detection, companion-path detection (including symlink and `".."` cases), and unindexed legacy `.agents/` discovery in `repository_id6s`.
4. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the six declared paths via `aw commit`, verify `mypy`, all regression suites, bare `python3 -m pytest`, and same-host post-edit timings against the `E-01` baseline, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the four shared production modules (`agent_workflows/config.py`, `agent_workflows/research_contract.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_adopt.py`) and two target test files (`tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`).
- Under-scope: none. Covers backlog `36vip-buv51` target files #8 and #9 plus the shared production hot paths affecting #1, #8, and #9, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py` 0-failure pass outputs and wall-clock timings, paired with `git diff tests/test_synth_e2e.py tests/test_synth_engine_spec.py` confirming zero deleted tests or assertions and zero code-pinning checks.
- Regression verification across `tests/test_mnemonic_setids.py`, `tests/test_artifact_id_allocator.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_artifact_adopt.py`, `tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`, and `tests/test_check_engine.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal validation, path-resolution, and repository-inventory hot paths and test teardown without changing any command-line interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `36vip-buv51`, specification `37jip-mej96`, and executed Set `testeff4` (`29dob-xef15`) establish all non-weakening, compatibility, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing `python3 -m pytest -m "" tests/test_mnemonic_setids.py tests/test_artifact_id_allocator.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py` and the new behavioral regression tests in `tests/test_synth_engine_spec.py` passing with 0 failures, confirming exact artifact-ID collision rejection and symlink- and parent-traversal-safe companion-path detection.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_mnemonic_setids.py tests/test_artifact_id_allocator.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py` on committed `1bbad5f8d0c4200189eb618dc42c141acf9d3e41` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `95 passed in 4.75s`
    - `python3 -m pytest -m "" tests/test_synth_engine_spec.py::test_validate_setid_for_authoring_rejects_repo_id6_and_accepts_non_id_setid tests/test_synth_engine_spec.py::test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files` on committed `1bbad5f8d0c4200189eb618dc42c141acf9d3e41` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `2 passed in 1.80s`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs showing `python3 -m pytest -m "" tests/test_artifact_adopt.py tests/test_artifact_id_readers.py tests/test_readers_review_modules.py tests/test_check_engine.py` and the new unindexed legacy `.agents/` regression test in `tests/test_synth_engine_spec.py` passing with 0 failures, confirming exact `repository_id6s` and `_type_dirs` parity without scan-cache pollution.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_artifact_adopt.py tests/test_artifact_id_readers.py tests/test_readers_review_modules.py tests/test_check_engine.py` on committed `1bbad5f8d0c4200189eb618dc42c141acf9d3e41` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `211 passed in 5.44s`
    - `python3 -m pytest -m "" tests/test_synth_engine_spec.py::test_repository_id6s_discovers_legacy_agents_plans_when_unindexed` on committed `1bbad5f8d0c4200189eb618dc42c141acf9d3e41` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `1 passed in 1.92s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py` 0-failure pass outputs and wall-clock timings showing measurable reduction, plus `git diff tests/test_synth_e2e.py tests/test_synth_engine_spec.py` confirming zero deleted test functions or assertions, `tests/support.py::register_process_tempdir` adoption, transient git lock filtering on `shutil.copytree`, and behavioral-only regression tests.
  - Observed evidence:
    - Pre-edit baseline (`E-01`, base commit `9559d3f06631e2c5ce0ba4f4a6bfd98ccd013de8`, exit 0):
      `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `36 passed in 14.16s`
    - Post-edit timing (`E-04`, commit `1bbad5f8d0c4200189eb618dc42c141acf9d3e41`, exit 0):
      `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `39 passed in 10.36s` (-3.80s / -26.8% wall-clock reduction with +3 added behavioral regression tests)
    - `git diff 9559d3f06631e2c5ce0ba4f4a6bfd98ccd013de8..1bbad5f8d0c4200189eb618dc42c141acf9d3e41 --stat tests/test_synth_e2e.py tests/test_synth_engine_spec.py`:
      `tests/test_synth_e2e.py         |  15 ++++--`
      `tests/test_synth_engine_spec.py | 105 ++++++++++++++++++++++++++++++++++++++--`
      `2 files changed, 114 insertions(+), 6 deletions(-)`
      Verified diff removes only the two `import atexit` lines, the two bare `atexit.register(...)` lines (replaced with `support.register_process_tempdir(base, reset=_reset_template_repo)` and `support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)`), and the two bare `shutil.copytree(...)` calls (replaced with `ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid")`), deletes 0 test functions or assertions, and adds 3 behavioral-only regression tests (`test_validate_setid_for_authoring_rejects_repo_id6_and_accepts_non_id_setid`, `test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files`, `test_repository_id6s_discovers_legacy_agents_plans_when_unindexed`) with no `inspect`/`ast`/regex/line-count checks.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <tests>` runs:
    1. `agent_workflows/config.py::validate_setid_for_authoring` (`--op raise`, selection `tests/test_synth_engine_spec.py`),
    2. `agent_workflows/research_contract.py::companion_owner_stem` (`--op return-true`, selection `tests/test_synth_e2e.py tests/test_synth_engine_spec.py`), and
    3. `agent_workflows/artifact_adopt.py::repository_id6s` (`--op return-none`, selection `tests/test_synth_e2e.py tests/test_synth_engine_spec.py`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-03` commit `git rev-parse HEAD`: `1bbad5f8d0c4200189eb618dc42c141acf9d3e41`
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0):
      `NOTE: 12330 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 25.66s`
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/config.py::validate_setid_for_authoring --op raise --format json -- -n auto -m "" tests/test_synth_engine_spec.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "1bbad5f8d0c4200189eb618dc42c141acf9d3e41", "mutant_failing": 23, "newly_failing": ["tests.test_synth_engine_spec::test_attention_active_at_decision_needed_and_done_after_finalize_seam", "tests.test_synth_engine_spec::test_candidate_import_preview_leaks_facets_and_roster_match", "tests.test_synth_engine_spec::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon", "tests.test_synth_engine_spec::test_from_spec_hidden_and_visible_incumbent_and_research_from", "tests.test_synth_engine_spec::test_multisyn_all_synthesizers_default_and_gates_each_selection_pauses", "tests.test_synth_engine_spec::test_multisyn_auto_selector_spec_and_research_import_and_export_config", "tests.test_synth_engine_spec::test_multisyn_decide_selection_refuses_non_pending_and_terminal", "tests.test_synth_engine_spec::test_multisyn_gates_each_pauses_in_selection_needed", "tests.test_synth_engine_spec::test_multisyn_human_selection_pauses_decide_and_cross_process_resume", "tests.test_synth_engine_spec::test_multisyn_import_candidates_synthesizers_and_selection_mode", "tests.test_synth_engine_spec::test_multisyn_research_auto_selector_and_import_candidates", "tests.test_synth_engine_spec::test_multisyn_selector_escalation_recommendation_and_decide_refusals", "tests.test_synth_engine_spec::test_prepare_only_resume_and_import_returns_full_and_partial", "tests.test_synth_engine_spec::test_preview_thorough_three_participants_zero_side_effects", "tests.test_synth_engine_spec::test_reduced_participation_1_of_3_single_survivor_and_0_of_3", "tests.test_synth_engine_spec::test_reduced_participation_2_of_3_1_of_3_and_0_of_3", "tests.test_synth_engine_spec::test_reject_after_synth_refine_use_from_run_and_reuse_refine", "tests.test_synth_engine_spec::test_reject_candidate_caps_and_supersedes", "tests.test_synth_engine_spec::test_reject_synthesis_caps_and_from_run_reuse", "tests.test_synth_engine_spec::test_research_stage_graph_end_to_end"], "newly_failing_total": 23, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_engine_spec.py"], "target": "agent_workflows/config.py::validate_setid_for_authoring", "verdict": "killed", "wall_s": 54.46}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/research_contract.py::companion_owner_stem --op return-true --format json -- -n auto -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "1bbad5f8d0c4200189eb618dc42c141acf9d3e41", "mutant_failing": 34, "newly_failing": ["tests.test_synth_e2e::test_e2e_multisyn_research_human_selection_and_citation_checks", "tests.test_synth_e2e::test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine", "tests.test_synth_e2e::test_e2e_multisyn_spec_two_participant_human_decide_and_resume", "tests.test_synth_e2e::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize", "tests.test_synth_e2e::test_e2e_scenario2_single_participant_quick_spec_and_reproducible_export", "tests.test_synth_e2e::test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps", "tests.test_synth_e2e::test_e2e_scenario3b_research_uninvestigated_question_limitations", "tests.test_synth_e2e::test_e2e_scenario4a_sigint_interrupted_recovery", "tests.test_synth_e2e::test_e2e_scenario4b_prepare_only_import_returns_and_resume", "tests.test_synth_e2e::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[companion]", "tests.test_synth_e2e::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[home]", "tests.test_synth_e2e::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[repository]", "tests.test_synth_engine_spec::test_attention_active_at_decision_needed_and_done_after_finalize_seam", "tests.test_synth_engine_spec::test_candidate_import_preview_leaks_facets_and_roster_match", "tests.test_synth_engine_spec::test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files", "tests.test_synth_engine_spec::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon", "tests.test_synth_engine_spec::test_from_spec_hidden_and_visible_incumbent_and_research_from", "tests.test_synth_engine_spec::test_multisyn_all_synthesizers_default_and_gates_each_selection_pauses", "tests.test_synth_engine_spec::test_multisyn_auto_selector_spec_and_research_import_and_export_config", "tests.test_synth_engine_spec::test_multisyn_decide_selection_refuses_non_pending_and_terminal"], "newly_failing_total": 34, "operator": "return-true", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_e2e.py", "tests/test_synth_engine_spec.py"], "target": "agent_workflows/research_contract.py::companion_owner_stem", "verdict": "killed", "wall_s": 78.72}`
    - Mutation probe 3 (`python3 tools/mutation_probe.py agent_workflows/artifact_adopt.py::repository_id6s --op return-none --format json -- -n auto -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "1bbad5f8d0c4200189eb618dc42c141acf9d3e41", "mutant_failing": 2, "newly_failing": ["tests.test_synth_engine_spec::test_repository_id6s_discovers_legacy_agents_plans_when_unindexed", "tests.test_synth_engine_spec::test_validate_setid_for_authoring_rejects_repo_id6_and_accepts_non_id_setid"], "newly_failing_total": 2, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_e2e.py", "tests/test_synth_engine_spec.py"], "target": "agent_workflows/artifact_adopt.py::repository_id6s", "verdict": "killed", "wall_s": 44.57}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 74sew-dob12 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/config.py`, `agent_workflows/research_contract.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_adopt.py`, `tests/test_synth_e2e.py`, and `tests/test_synth_engine_spec.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 74sew-dob12 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 74sew-dob12 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

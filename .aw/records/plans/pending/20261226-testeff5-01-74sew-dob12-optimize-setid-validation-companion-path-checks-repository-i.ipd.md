---
id: 74sew-dob12
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/74sew-dob12.jsonl; use `aw show 74sew-dob12`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize setid validation, companion path checks, repository_id6s, and synth E2E/engine fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate four measured shared production bottlenecks that dominate `tests/test_synth_e2e.py` (23.14s in backlog `36vip-buv51`, 21.58s isolated), `tests/test_synth_engine_spec.py` (23.05s in backlog, 21.90s isolated), and `tests/test_synth_finalize.py` (49.19s in backlog, 46.84s isolated) as well as real `aw synth` runs:

1. Unnecessary repository-wide artifact-ID scans inside `agent_workflows/config.py::validate_setid_for_authoring` when the candidate Set identifier cannot match any artifact identifier shape.
2. Unconditional `Path.resolve()` syscalls inside `agent_workflows/research_contract.py::companion_owner_stem` on paths that do not contain a `.data` companion segment.
3. Eager `Path.resolve()` calls on nonexistent directories inside `agent_workflows/check_engine.py::_type_dirs`.
4. Duplicate directory walks inside `agent_workflows/artifact_adopt.py::repository_id6s` when Step 1's unindexed walk already traversed the repository records root, plus missing `agent_workflows/selectors.py::scan_once` scoping.

Also migrate `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` from bare `atexit.register` cleanup to `tests/support.py::register_process_tempdir` and add behavioral regression coverage, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize shared set-identifier, companion-path, and repository-ID hot paths

- [ ] E-01 Capture pre-edit baseline timings for `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, then optimize `agent_workflows/config.py::validate_setid_for_authoring` and `agent_workflows/research_contract.py::companion_owner_stem`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py` on the unmodified base commit and record collected counts, pass counts, and wall-clock durations for `V-03`.
  2. In `agent_workflows/config.py::validate_setid_for_authoring`, inspect `setid` before calling `agent_workflows/artifact_core.py::global_artifact_ids`: call `global_artifact_ids(repo_root)` only when `agent_workflows/artifact_core.py::is_valid_artifact_id(setid)` is `True` (every value returned by `global_artifact_ids` matches `is_valid_artifact_id`, so a candidate Set identifier such as `cachelyr` or `testeff5` that fails `is_valid_artifact_id` can never collide with an existing repository artifact identifier). Always collect explicit `forbidden_ids`, always pass `own_id`, and always delegate to `agent_workflows/artifact_naming.py::validate_mnemonic_set_id` with `get_setid_policy(repo_root)` so all syntax, length, `id10`, `own_id`, `forbidden_ids`, and artifact-ID collision checks remain identical.
  3. In `agent_workflows/research_contract.py::companion_owner_stem`, avoid redundant `Path.resolve()` calls when the path is not inside a companion directory:
     - When `research_root is None`, inspect `Path(path).parts` directly (behavior already unchanged).
     - When `research_root is not None`, attempt lexical `p.relative_to(rr)` first when `p` and `rr` share the same prefix; if no component in `rel.parts` ends with `COMPANION_SUFFIX` and neither `p` nor any intermediate segment between `rr` and `p` is a symlink (`os.path.islink`), return `None` without calling `p.resolve()` or `rr.resolve()`. Fall back to `p.resolve().relative_to(rr.resolve())` whenever lexical containment fails, any component ends with `COMPANION_SUFFIX`, or a symlink is present so symlinked companion directories and external paths produce identical results.
  - Depends on: none
  - Expected outcome: `validate_setid_for_authoring` skips `global_artifact_ids` for non-artifact-ID mnemonic set names while catching every artifact-ID collision, `companion_owner_stem` preserves exact symlink and boundary semantics with far fewer `realpath` syscalls, and existing unit tests pass with 0 failures.
  - Execution state: pending

- [ ] E-02 Optimize `agent_workflows/check_engine.py::_type_dirs` and `agent_workflows/artifact_adopt.py::repository_id6s`:
  1. In `agent_workflows/check_engine.py::_type_dirs`, guard `_add(p)` with `if not p.is_dir(): return` before calling `p.resolve()` so nonexistent candidate directories (such as legacy `.agents/<type>` trees in v2 repositories) do not invoke `realpath`. When `agent_workflows/selectors.py::current_scan_cache()` is active, cache the resolved `_type_dirs(repo_root, record_type)` list per `(str(repo_root), record_type)` inside the scan cache.
  2. In `agent_workflows/artifact_adopt.py::repository_id6s`, enter `with _selectors.scan_once():` alongside `with _am.scan_once():` so repeated `_type_dirs`, `_iter_type_files`, and ignored-dir lookups share one scan cache within a single `repository_id6s` call.
  3. In `agent_workflows/artifact_adopt.py::repository_id6s`, record the resolved `records_res` root walked by Step 1's unindexed `os.walk(records_res)` branch; in Step 2, when scanning `_check._iter_type_files(repo_root, record_type, include_retired=True)`, skip walking a directory that lies inside `records_res` if Step 1 already walked `records_res` completely (keeping Step 2 fully active for the indexed `index.db` branch, for any legacy `.agents/` directory, for any staged companion directory, and for any directory outside `records_res`). Preserve exact union semantics across all three identity sources (metadata logs, filename identity slots, and research/roadmap body-quoted declarations).
  - Depends on: E-01
  - Expected outcome: `repository_id6s` and `_type_dirs` return identical identifier sets across `tests/test_artifact_adopt.py`, `tests/test_check_engine.py`, `tests/test_synth_e2e.py`, and `tests/test_synth_engine_spec.py` while sharply cutting `realpath` and duplicate `os.walk` calls.
  - Execution state: pending

### Task group 2: Register process tempdirs and add behavioral regression coverage in synth suites

- [ ] E-03 Update `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` to register process-cached template directories cleanly and add behavioral regression checks:
  1. In `tests/test_synth_e2e.py::_get_template_repo`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (passing a cache-reset callback clearing `_TEMPLATE_REPO`) and filter transient git lock files (`maintenance.lock`, `gc.pid`, `auto-gc.pid`) in `_setup_e2e_env`'s `shutil.copytree` call.
  2. In `tests/test_synth_engine_spec.py::_get_template_repo`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (passing `_TEMPLATE_REPO_CACHE.clear`) and filter transient git lock files in `_init_repo`'s `shutil.copytree` call.
  3. Add focused behavioral regression tests in `tests/test_synth_engine_spec.py` (following the behavioral-testing contract with no `inspect`, `ast`, regex, or line-count code-pinning checks) verifying that (a) `validate_setid_for_authoring` still rejects a 6-character candidate matching an existing repository `id6` while accepting a non-ID mnemonic such as `cachelyr`, and (b) `companion_owner_stem` returns the owner stem for a file inside a `.data` companion directory (including through a symlinked directory) and `None` for a regular research file outside `.data`. Keep all existing tests in both files intact (zero deleted test functions).
  - Depends on: E-01, E-02
  - Expected outcome: Both `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` pass with 0 failures, zero deleted tests, deterministic tempdir teardown, and lower measured wall-clock time than the `E-01` baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-04 Commit the `E-01` through `E-03` edits across the six declared paths via `aw commit 74sew-dob12 -- agent_workflows/config.py agent_workflows/research_contract.py agent_workflows/check_engine.py agent_workflows/artifact_adopt.py tests/test_synth_e2e.py tests/test_synth_engine_spec.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), regression suites, before-and-after timings on `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, and the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measured speedup in `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Baseline profiling on current HEAD measured `tests/test_synth_e2e.py` at 21.58s across 12 slow tests (23.14s in backlog `36vip-buv51`) and `tests/test_synth_engine_spec.py` at 21.90s across 19 slow tests (23.05s across 20 tests in backlog `36vip-buv51`).
- `cProfile` on `tests/test_synth_e2e.py::test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine` (6.10s) showed 53 calls to `agent_workflows/artifact_adopt.py::repository_id6s` (1.28s, 21% of total), 829 calls to `agent_workflows/check_engine.py::_iter_type_files` (0.86s), 3,437 calls to `agent_workflows/research_contract.py::companion_owner_stem` (0.74s), and 25,435 `realpath` calls (0.95s).
- `cProfile` on `tests/test_synth_engine_spec.py::test_reject_after_synth_refine_use_from_run_and_reuse_refine` (2.55s) showed 35 calls to `repository_id6s` (0.69s, 27% of total), 443 calls to `_iter_type_files` (0.47s), and 15 calls to `agent_workflows/config.py::validate_setid_for_authoring` (0.31s), which unconditionally calls `agent_workflows/artifact_core.py::global_artifact_ids` even for non-ID mnemonic set names.
- `agent_workflows/artifact_adopt.py::repository_id6s` already wraps its body in `agent_workflows/artifact_meta.py::scan_once` (from Wave 4 `29dob-xef15`), but does not enter `agent_workflows/selectors.py::scan_once` and still runs Step 2's 8-type `_iter_type_files` sweep over `records_root` even after Step 1's unindexed branch already walked `records_root`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/config.py::validate_setid_for_authoring` invokes `agent_workflows/artifact_core.py::global_artifact_ids` (triggering full `repository_id6s` scans) even when the candidate Set identifier does not match `is_valid_artifact_id` and therefore cannot collide with any artifact identifier. |
| F-02 | High | Low | Performance | `agent_workflows/artifact_adopt.py::repository_id6s` repeats an 8-type `check_engine._iter_type_files` walk across `records_root` after Step 1 already walked `records_root`, while `agent_workflows/check_engine.py::_type_dirs` calls `Path.resolve()` before checking `p.is_dir()`. |
| F-03 | High | Low | Performance | `agent_workflows/research_contract.py::companion_owner_stem` calls `p.resolve()` and `rr.resolve()` unconditionally on every scanned research path (3,437 calls in one E2E test) even when no `.data` component or symlink is present. |
| F-04 | Low | Low | Reliability | `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` clean up worker template directories via bare `atexit.register` instead of `tests/support.py::register_process_tempdir`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture baseline and fast-path validate_setid_for_authoring and companion_owner_stem"] --> E2["E-02: Guard _type_dirs and deduplicate repository_id6s walk inside scan_once"]
    E2 --> E3["E-03: Register template tempdirs and add regression tests in synth E2E and engine suites"]
    E3 --> E4["E-04: Commit changes, verify mypy, timings, core pytest, and 3 mutation probes"]
```

1. **`agent_workflows/config.py` and `agent_workflows/research_contract.py` (Remediation Risk: Low):** Guard `global_artifact_ids` in `validate_setid_for_authoring` with `is_valid_artifact_id(setid)` and add a symlink-safe lexical fast path in `companion_owner_stem`.
2. **`agent_workflows/check_engine.py` and `agent_workflows/artifact_adopt.py` (Remediation Risk: Low):** Check `p.is_dir()` before `p.resolve()` in `_type_dirs`, cache `_type_dirs` under `selectors.scan_once()`, enter `selectors.scan_once()` inside `repository_id6s`, and skip re-walking `records_res` directories in Step 2 when Step 1's unindexed walk already covered `records_res`.
3. **`tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` (Remediation Risk: Low):** Register cached template tempdirs through `tests/support.py::register_process_tempdir`, filter transient git lock files on copy, and add behavioral regression tests for set-ID collision detection and companion-path detection.
4. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the six declared paths via `aw commit`, verify `mypy`, regression suites, bare `python3 -m pytest`, and same-host before/after timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the four shared production modules (`agent_workflows/config.py`, `agent_workflows/research_contract.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_adopt.py`) and two target test files (`tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`).
- Under-scope: none. Covers backlog `36vip-buv51` target files #8 and #9 plus the shared production hot paths affecting #1, #8, and #9, backed by post-commit mutation probes.

## Required tests / validation

- Same-host before (captured in `E-01` prior to edits) and after `python3 -m pytest -m ""` collected counts, pass counts, and wall-clock timings for `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`.
- Regression verification across `tests/test_artifact_adopt.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_check_engine.py`, and `tests/test_mnemonic_setids.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal validation, path-resolution, and repository-inventory hot paths and test teardown without changing any command-line interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `36vip-buv51`, specification `37jip-mej96`, and executed Set `testeff4` (`29dob-xef15`) establish all non-weakening, compatibility, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs showing `python3 -m pytest -m "" tests/test_mnemonic_setids.py tests/test_research_companion.py tests/test_cutover_log_research_writers.py` and the new behavioral regression tests in `tests/test_synth_engine_spec.py` passing with 0 failures, confirming exact artifact-ID collision rejection and symlink-safe companion-path detection.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs showing `python3 -m pytest -m "" tests/test_artifact_adopt.py tests/test_check_engine.py` passing with 0 failures, confirming exact `repository_id6s` and `_type_dirs` parity.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host before (from `E-01`) and after `python3 -m pytest -m "" tests/test_synth_e2e.py tests/test_synth_engine_spec.py` pass counts, collected counts (after >= before, zero deleted tests), and wall-clock timings showing measurable reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <tests>` runs:
    1. `agent_workflows/config.py::validate_setid_for_authoring` (`--op raise`, selection `tests/test_synth_engine_spec.py`),
    2. `agent_workflows/research_contract.py::companion_owner_stem` (`--op return-true`, selection `tests/test_synth_e2e.py tests/test_synth_engine_spec.py`), and
    3. `agent_workflows/artifact_adopt.py::repository_id6s` (`--op return-none`, selection `tests/test_synth_e2e.py tests/test_synth_engine_spec.py`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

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

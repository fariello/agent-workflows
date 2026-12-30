---
id: 88nek-naj78
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/88nek-naj78.jsonl; use `aw show 88nek-naj78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Cache suite_cache distributions digest, batch _working_tree_id rev-parse, and optimize test_suite_cache

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the single largest measured production bottleneck in `agent_workflows/suite_cache.py` and optimize fixture overhead in `tests/test_suite_cache.py` (ranked #7 in backlog `46fuz-mey44` at 19.14s across 9 slow tests; 18.81s across 9 tests `>= 0.5s` isolated on current HEAD):

1. In `agent_workflows/suite_cache.py::_distributions_digest`: eliminate the 0.494s per-call `importlib.metadata.distributions()` site-packages scan (measured at 3.455s across 7 calls in `test_runner_seams_cache_hit_miss_and_failure_rerun` alone, and paid on every `aw suite`, `run_suite_check`, and `start_suite_baseline` invocation). Add a bounded, coherent process-level cache keyed by `(sys.executable, sys.version, meta_path_ids, resolved_path_stamp)` and bypassed whenever `importlib.metadata.distributions` is monkeypatched.
2. In `agent_workflows/suite_cache.py::_working_tree_id`: collapse the three sequential `git rev-parse` subprocesses (`--git-path index`, `--git-path objects`, `--verify HEAD`) into one `git rev-parse --git-path index --git-path objects --verify HEAD` call (falling back to `--git-path index --git-path objects` only on unborn `HEAD`), saving two git subprocess spawns on every `suite_key()` call.
3. In `tests/test_suite_cache.py`: replace bare `atexit.register` on `_SUITE_FIXTURE_BASE_TEMPLATE` with `tests/support.py::register_process_tempdir`, pass `copy_function=shutil.copy` in `_init_fixture_repo`, disable unneeded coverage/anyio plugins (`-p no:cov -p no:anyio`) in the dummy 1-test fixture `pytest.ini`, and add behavioral regression tests for cache coherence and unborn-HEAD handling.

Prove unchanged defect detection with two post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 05 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Cache `_distributions_digest` and batch `git rev-parse` in `agent_workflows/suite_cache.py`

- [x] E-01 Capture pre-edit baseline timings for `tests/test_suite_cache.py`, then add a coherent process-level cache to `agent_workflows/suite_cache.py::_distributions_digest` and batch `git rev-parse` in `agent_workflows/suite_cache.py::_working_tree_id`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py` on the unmodified base commit. Record the pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-02`.
  2. In `agent_workflows/suite_cache.py`, record `_ORIG_METADATA_DISTRIBUTIONS = importlib.metadata.distributions` and add a bounded process-level cache `_DISTRIBUTIONS_DIGEST_CACHE: Dict[Tuple[Any, ...], str] = {}` (clearing when `len > 8` so varying working directories never grow memory unboundedly). Inside `_distributions_digest()`:
     - when `importlib.metadata.distributions is not _ORIG_METADATA_DISTRIBUTIONS`, bypass the cache and compute directly so tests that monkeypatch `importlib.metadata.distributions` always see live results;
     - otherwise build a lightweight coherence key `(sys.executable, sys.version, tuple(id(f) for f in sys.meta_path), path_stamp)` where `path_stamp` resolves each `entry` in `sys.path` via `resolved = os.path.abspath(entry or os.getcwd())` (so `""` and relative entries invalidate cleanly across `os.chdir`) and records `(resolved, st.st_mtime_ns, st.st_ino, st.st_size)` via `os.stat(resolved)` (covering both directories and `.zip`/`.whl` archives, or `(resolved, None, None, None)` on `OSError`). Any in-process package installation, removal, `os.chdir`, `sys.meta_path` change, or `sys.path` mutation invalidates the cache immediately while steady-state calls return the identical Secure Hash Algorithm 256 (SHA-256) hex digest in `< 1ms`.
  3. In `agent_workflows/suite_cache.py::_working_tree_id`, replace the three sequential `git rev-parse` calls (`--git-path index`, `--git-path objects`, `--verify HEAD`) with one call `["git", "-C", str(resolved_checkout), "rev-parse", "--git-path", "index", "--git-path", "objects", "--verify", "HEAD"]` (`timeout=10.0`). When `returncode == 0` and `lines = [ln.strip() for ln in proc.stdout.splitlines()]` yields exactly 3 non-empty lines (`len(lines) == 3 and all(lines)`), unpack `(index_rel, objects_rel, head_oid)` directly. Otherwise fall back once to `["git", "-C", str(resolved_checkout), "rev-parse", "--git-path", "index", "--git-path", "objects"]` (`timeout=10.0`): if `returncode == 0` and `lines` yields exactly 2 non-empty lines, unpack `(index_rel, objects_rel)` with `head_oid = ""` (unborn `HEAD`); otherwise return `(None, "", detail or "not a git repository")` identically to the prior implementation. Preserve the temporary index copy, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `git add -A`, and `git write-tree` logic unchanged.
  - Depends on: none
  - Expected outcome: `suite_key()` produces byte-identical digests across normal repos, unborn-HEAD repos, and non-git directories while cutting per-call `_distributions_digest()` latency from ~0.494s to `< 1ms` and saving two `git rev-parse` subprocesses per call.
  - Execution state: performed

### Task group 2: Optimize fixture hygiene and add behavioral regression tests in `tests/test_suite_cache.py`

- [x] E-02 Optimize fixture cloning and dummy `pytest.ini` plugin overhead in `tests/test_suite_cache.py` and add behavioral regression tests without deleting any test or assertion:
  1. In `tests/test_suite_cache.py::_get_suite_fixture_base_template`, replace bare `atexit.register` with `tests/support.py::register_process_tempdir` (with a cache-reset callback clearing `_SUITE_FIXTURE_BASE_TEMPLATE`, removing the unused `atexit` import). In `tests/test_suite_cache.py::_init_fixture_repo`, pass `copy_function=shutil.copy` to `shutil.copytree`.
  2. In `tests/test_suite_cache.py::_get_suite_fixture_base_template`, extend the dummy 1-test fixture `pytest.ini` `addopts` from `-q -p no:randomly -p no:cacheprovider` to `-q -p no:randomly -p no:cacheprovider -p no:cov -p no:anyio`, keeping real pytest and xdist execution intact while skipping coverage and async-plugin initialization on every tiny fixture spawn.
  3. Add focused behavioral regression tests in `tests/test_suite_cache.py` (zero `inspect`, `ast`, regex, or line-count code-pinning checks) verifying:
     - (a) `agent_workflows/suite_cache.py::_distributions_digest` returns the exact digest produced by a monkeypatched `importlib.metadata.distributions` (bypassing the cache) and invalidates when a directory on `sys.path` changes; and
     - (b) `agent_workflows/suite_cache.py::suite_key` computes a valid cacheable tree key with `head == ""` on an unborn-HEAD repository (a freshly `git init`-ed repository with staged or untracked files and zero commits) and returns `cacheable is False` on a non-git directory.
  4. Keep every existing test function and assertion in `tests/test_suite_cache.py` 100% intact (zero deleted tests or assertions).
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_suite_cache.py` pass with 0 failures, zero deleted tests or assertions, deterministic tempdir cleanup, and substantial wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: performed

### Task group 3: Verify timings and types, commit, and run post-commit mutation probes

- [x] E-03 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, the targeted regression suites (`tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, and `tests/test_suite_exit_code_authority.py`), same-host post-edit `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py`, and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the two declared paths via `aw commit 88nek-naj78 -- agent_workflows/suite_cache.py tests/test_suite_cache.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and substantial measured speedup on `tests/test_suite_cache.py`, the green edits are committed cleanly via `aw commit`, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_suite_cache.py` at 18.81s across 9 tests `>= 0.5s` (19.14s in backlog `46fuz-mey44` at `4a2132d67`), dominated by `test_runner_seams_cache_hit_miss_and_failure_rerun` (7.26s), `test_collection_error_and_corrupt_or_expired_records` (2.41s), `test_pass_stored_and_served` (2.15s), `test_reproducible_failure_stored_and_not_served_to_seam` (2.11s), and `test_suite_key_stability_sensitivity_and_zero_side_effects` (1.76s).
- `cProfile` on `tests/test_suite_cache.py::test_runner_seams_cache_hit_miss_and_failure_rerun` (8.539s test call) showed 7 calls to `agent_workflows/suite_cache.py::_distributions_digest` taking **3.455s** (0.494s per call, 40.5% of the entire test!) scanning installed `.dist-info` metadata on every `suite_key()` call, plus 27 `git rev-parse` subprocesses from unbatched `--git-path index`, `--git-path objects`, and `--verify HEAD` lookups.
- Repository grep confirmed zero existing tests monkeypatch `importlib.metadata.distributions`, and bypassing the cache whenever `importlib.metadata.distributions is not _ORIG_METADATA_DISTRIBUTIONS` guarantees future tests that do monkeypatch it see live results.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/suite_cache.py::_distributions_digest` rescans every installed package via `importlib.metadata.distributions()` on every `suite_key()` call (0.494s per call; 3.455s across 7 calls in one test). |
| F-02 | Medium | Low | Performance | `agent_workflows/suite_cache.py::_working_tree_id` spawns three separate `git rev-parse` subprocesses (`--git-path index`, `--git-path objects`, `--verify HEAD`) before `git add -A` and `git write-tree`. |
| F-03 | Low | Low | Performance | `tests/test_suite_cache.py` uses bare `atexit.register`, omits `copy_function=shutil.copy`, and lets dummy 1-test fixture pytest runs load `pytest-cov` and `anyio` plugins. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    SK["suite_cache.suite_key"] --> WT["_working_tree_id: single git rev-parse --git-path index --git-path objects --verify HEAD"]
    WT --> UH{"Exit 0 with 3 non-empty lines?"}
    UH -- "Yes" --> TREE["Run temp-index git add -A + write-tree"]
    UH -- "No" --> FB["Fallback: git rev-parse --git-path index --git-path objects"]
    FB --> FBOK{"Exit 0 with 2 non-empty lines?"}
    FBOK -- "Yes (unborn HEAD)" --> TREE
    FBOK -- "No (non-git)" --> ERR["Return (None, '', error_reason)"]
    SK --> DD["_distributions_digest"]
    DD --> MP{"importlib.metadata.distributions unchanged?"}
    MP -- "No" --> LIVE["Compute live digest uncached"]
    MP -- "Yes" --> CACHE["Lookup bounded (executable, version, meta_path, resolved path stat) cache"]
    CACHE --> T["tests/test_suite_cache.py: register_process_tempdir, shutil.copy, -p no:cov -p no:anyio, regression tests"]
    LIVE --> T
    TREE --> T
```

1. **`agent_workflows/suite_cache.py` (Remediation Risk: Low):** Memoize `_distributions_digest()` in a bounded per-process cache with `(sys.executable, sys.version, meta_path_ids, resolved_path_stat)` coherence and monkeypatch bypass, and batch the three `git rev-parse` calls in `_working_tree_id` into one call with clean unborn-HEAD and non-git fallback.
2. **`tests/test_suite_cache.py` (Remediation Risk: Low):** Register `_SUITE_FIXTURE_BASE_TEMPLATE` via `register_process_tempdir`, clone with `copy_function=shutil.copy`, add `-p no:cov -p no:anyio` to the dummy fixture `pytest.ini`, and add behavioral regression tests for `_distributions_digest` coherence and unborn-HEAD `suite_key` handling.
3. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, targeted suite tests (`tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, `tests/test_suite_exit_code_authority.py`), bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit both files via `aw commit`; and run two post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/suite_cache.py` and `tests/test_suite_cache.py`.
- Under-scope: none. Covers backlog `46fuz-mey44` target file #7 (`tests/test_suite_cache.py`) and the shared `suite_cache` distribution-digest and `git rev-parse` hot paths, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums, plus `git diff tests/test_suite_cache.py` confirming zero deleted tests or assertions and zero code-pinning checks.
- Regression suites: `tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, and `tests/test_suite_exit_code_authority.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: caches an internal package-metadata digest with resolved `sys.path` stat and `sys.meta_path` invalidation, batches internal `git rev-parse` invocations, and optimizes test fixture setup without changing Command-Line Interface (CLI) flags, cache-key values, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and `tests/test_suite_cache.py` establish all cache-key stability, sensitivity, unborn-HEAD, non-weakening, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from the new `_distributions_digest` coherence and unborn-HEAD `suite_key` behavioral tests in `tests/test_suite_cache.py` plus `python3 -m pytest -m "" tests/test_core_tier_selection.py tests/test_suite_slot_lock.py tests/test_suite_baseline_direction.py tests/test_suite_baseline_mode_gate.py tests/test_suite_exit_code_authority.py` confirming 0 failures.
  - Observed evidence: (1) `python3 -m pytest -v tests/test_suite_cache.py::test_distributions_digest_monkeypatch_bypass_and_sys_path_invalidation tests/test_suite_cache.py::test_suite_key_unborn_head_and_non_git_directory` (exit 0): `6 workers [2 items]`, `.. [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `2 passed in 1.85s`. (2) `python3 -m pytest -m "" tests/test_core_tier_selection.py tests/test_suite_slot_lock.py tests/test_suite_baseline_direction.py tests/test_suite_baseline_mode_gate.py tests/test_suite_exit_code_authority.py` (exit 0): `34 passed in 13.75s` (0 failures).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py` outputs confirming 0 failures and substantial wall-clock and `>= 0.5s` call-duration reduction, plus `git diff tests/test_suite_cache.py` confirming zero deleted tests or assertions, `register_process_tempdir` cleanup, and zero code-pinning checks.
  - Observed evidence: (1) Pre-edit (`E-01` at base `ea621ae335eb088b83037fc6ff322ec5301e2d5f`) `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `20 passed in 10.16s`; slowest call durations (`>= 0.5s`, 10 tests, sum = `18.53s`): `6.65s` (`test_runner_seams_cache_hit_miss_and_failure_rerun`), `2.41s` (`test_reproducible_failure_stored_and_not_served_to_seam`), `1.99s` (`test_pass_stored_and_served`), `1.85s` (`test_collection_error_and_corrupt_or_expired_records`), `1.72s` (`test_suite_key_stability_sensitivity_and_zero_side_effects`), `1.20s` (`test_flaky_failure_not_stored`), `0.80s` (`test_run_full_suite_budget_only_failure_names_budget_in_reason`), `0.77s` (`test_module_suite_runs_ignore_a_contended_ambient_slot_dir`), `0.64s` (`test_run_full_suite_budget_control_with_failing_test`), `0.50s` (`test_suite_thorough_explain_differs_and_narrowed_selection_refused`). (2) Post-edit (`E-03`) `python3 -m pytest -m "" --durations=0 tests/test_suite_cache.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `22 passed in 6.54s` (-35.6% wall-clock despite adding 2 tests); slowest call durations (`>= 0.5s`, 8 tests, sum = `11.01s`, down 7.52s / -40.6% from `18.53s`): `4.46s` (`test_runner_seams_cache_hit_miss_and_failure_rerun`), `1.55s` (`test_reproducible_failure_stored_and_not_served_to_seam`), `1.29s` (`test_collection_error_and_corrupt_or_expired_records`), `0.96s` (`test_flaky_failure_not_stored`), `0.80s` (`test_module_suite_runs_ignore_a_contended_ambient_slot_dir`), `0.72s` (`test_pass_stored_and_served`), `0.64s` (`test_run_full_suite_budget_control_with_failing_test`), `0.59s` (`test_run_full_suite_budget_only_failure_names_budget_in_reason`); `test_suite_key_stability_sensitivity_and_zero_side_effects` dropped from `1.72s` to `0.39s` and `test_suite_thorough_explain_differs_and_narrowed_selection_refused` from `0.50s` to `0.07s`; new tests ran in `0.01s` and `0.03s`. (3) `git diff ea621ae33 e2d5eea66 -- tests/test_suite_cache.py` (`+119/-3` lines): zero deleted tests or assertions, bare `atexit.register` replaced by `register_process_tempdir(tmp_root, reset=_reset_suite_fixture_base_template)` with `atexit` import removed, `copy_function=shutil.copy` passed in `_init_fixture_repo`, dummy fixture `pytest.ini` updated with `-p no:cov -p no:anyio`, and zero code-pinning checks (`inspect`/`ast`/`re`/line-count).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/suite_cache.py::suite_key --op return-none --format json -- -n auto -m "" tests/test_suite_cache.py`, and
    2. `python3 tools/mutation_probe.py agent_workflows/suite_cache.py::_working_tree_id --op raise --format json -- -n auto -m "" tests/test_suite_cache.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence: (1) Post-`E-02` commit `git rev-parse HEAD`: `e2d5eea660b1ddc9b3ef0b1157a50bad18f1e35a` (`aw commit 88nek-naj78 -- agent_workflows/suite_cache.py tests/test_suite_cache.py`, 2 paths). (2) `python3 -m mypy agent_workflows` (exit 0): `Success: no issues found in 272 source files`. (3) Bare `python3 -m pytest` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `4059 passed, 1 skipped, 7 warnings in 28.63s`. (4) Probe 1 (`agent_workflows/suite_cache.py::suite_key --op return-none`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "e2d5eea660b1ddc9b3ef0b1157a50bad18f1e35a", "mutant_failing": 11, "newly_failing": ["tests.test_suite_cache::test_collection_error_and_corrupt_or_expired_records", "tests.test_suite_cache::test_flaky_failure_not_stored", "tests.test_suite_cache::test_module_suite_runs_ignore_a_contended_ambient_slot_dir", "tests.test_suite_cache::test_pass_stored_and_served", "tests.test_suite_cache::test_reproducible_failure_stored_and_not_served_to_seam", "tests.test_suite_cache::test_run_full_suite_budget_control_with_failing_test", "tests.test_suite_cache::test_run_full_suite_budget_only_failure_names_budget_in_reason", "tests.test_suite_cache::test_runner_seams_cache_hit_miss_and_failure_rerun", "tests.test_suite_cache::test_suite_key_stability_sensitivity_and_zero_side_effects", "tests.test_suite_cache::test_suite_key_unborn_head_and_non_git_directory", "tests.test_suite_cache::test_suite_thorough_explain_differs_and_narrowed_selection_refused"], "newly_failing_total": 11, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_cache.py"], "target": "agent_workflows/suite_cache.py::suite_key", "verdict": "killed", "wall_s": 48.59}`. (5) Probe 2 (`agent_workflows/suite_cache.py::_working_tree_id --op raise`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "e2d5eea660b1ddc9b3ef0b1157a50bad18f1e35a", "mutant_failing": 7, "newly_failing": ["tests.test_suite_cache::test_collection_error_and_corrupt_or_expired_records", "tests.test_suite_cache::test_pass_stored_and_served", "tests.test_suite_cache::test_reproducible_failure_stored_and_not_served_to_seam", "tests.test_suite_cache::test_runner_seams_cache_hit_miss_and_failure_rerun", "tests.test_suite_cache::test_suite_key_stability_sensitivity_and_zero_side_effects", "tests.test_suite_cache::test_suite_key_unborn_head_and_non_git_directory", "tests.test_suite_cache::test_suite_thorough_explain_differs_and_narrowed_selection_refused"], "newly_failing_total": 7, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_suite_cache.py"], "target": "agent_workflows/suite_cache.py::_working_tree_id", "verdict": "killed", "wall_s": 45.27}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88nek-naj78 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/suite_cache.py` and `tests/test_suite_cache.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 88nek-naj78 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88nek-naj78 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

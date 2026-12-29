---
id: 68saj-yaw69
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/68saj-yaw69.jsonl; use `aw show 68saj-yaw69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Skip Linux ps fallback in worktree_lease, prune companion dirs in check_engine, and optimize synth E2E/engine suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate three measured shared production hot paths that dominate the end-to-end (E2E) and engine synthesis suites `tests/test_synth_engine_spec.py` (20.96s across 19 tests in backlog `24hat-yih93`; 20.16s isolated) and `tests/test_synth_e2e.py` (20.54s across 12 tests in backlog `24hat-yih93`; 18.47s isolated), while also accelerating every lease-checking and record-scanning path across the thorough suite:

1. Redundant `ps -p <pid> -o lstart=` subprocess spawns in `agent_workflows/worktree_lease.py::_process_start_token` on Linux when `/proc/self/stat` exists and `/proc/<pid>/stat` raises `FileNotFoundError` for a dead process identifier (PID).
2. Unpruned traversal into `.data` companion directories inside `agent_workflows/check_engine.py::_iter_type_files` during `os.walk` over research trees, which collects companion Markdown files only to discard them later through per-file `companion_owner_stem` checks.
3. Unnecessary `Path.resolve()` syscalls in `agent_workflows/research_contract.py::companion_owner_stem` when a non-symlinked lexical relative path inside `research_root` already contains a valid `.data` companion segment without parent traversal (`..`).

Add focused behavioral regression coverage in `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` and prove unchanged defect detection with three post-commit `tools/mutation_probe.py` runs. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff6` (orchestrated by `61juv-poc94`), graduating backlog item `24hat-yih93`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize dead-PID token lookup, companion-directory pruning, and lexical companion detection

- [x] E-01 Capture pre-edit baseline timings for `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py`, then eliminate the redundant Linux `ps` fallback in `agent_workflows/worktree_lease.py::_process_start_token`:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` on the unmodified base commit and record the pass summary, wall-clock duration, and `>= 0.5s` call-duration total for `V-03`.
  2. In `agent_workflows/worktree_lease.py::_process_start_token`, inspect the `except FileNotFoundError:` handler after attempting `open(f"/proc/{pid}/stat", ...)`. When `os.path.exists("/proc/self/stat")` is `True`, `/proc` is mounted and a missing `/proc/<pid>/stat` proves `pid` does not exist; return `None` directly instead of falling through to `subprocess.run(["ps", "-p", str(pid), "-o", "lstart="], ...)`. Preserve the `ps` fallback whenever `/proc/self/stat` is absent (macOS and Berkeley Software Distribution (BSD) systems) and preserve the Windows `GetProcessTimes` branch unchanged without adding any first-party module-level imports.
  - Depends on: none
  - Expected outcome: Dead-PID calls to `_process_start_token` return `None` in microseconds without spawning `ps` on Linux while live-PID lookups return the exact `/proc/<pid>/stat` start token, non-`/proc` platforms keep the `ps` fallback intact, and `worktree_lease.py` stays stdlib-only.
  - Execution state: performed

- [x] E-02 Prune non-symlinked `.data` companion directories during `os.walk` in `agent_workflows/check_engine.py::_iter_type_files` and extend the lexical fast path in `agent_workflows/research_contract.py::companion_owner_stem`:
  1. In `agent_workflows/check_engine.py::_iter_type_files`, inside the `for dn in dirnames:` pruning loop when `_rc is not None` (`record_type == "research"`), check whether `dn.endswith(_rc.COMPANION_SUFFIX)` and `not sub.is_symlink()`. When both hold and `_rc.parse_name(dn[: -len(_rc.COMPANION_SUFFIX)] + ".md")[0] is not None`, omit `dn` from `kept_dirs` so `os.walk` does not descend into the companion directory at all (while leaving non-research `.data` directories whose stem fails `parse_name` unpruned). Retain the existing per-file `if _rc is not None and _rc.companion_owner_stem(p, d) is not None: continue` guard as a backstop for symlinks and edge cases.
  2. In `agent_workflows/research_contract.py::companion_owner_stem`, keep the existing non-symlinked lexical containment check for `research_root is not None`. When lexical `lex_rel = p.relative_to(rr)` succeeds with `".."` absent from `lex_rel.parts` and every component of `lex_rel.parts` under `rr` up to and including `p` itself (`cur = rr / part`, matching the existing loop) returns `False` for `os.path.islink`, evaluate `lex_rel.parts` directly: if any component ends with `agent_workflows/research_contract.py::COMPANION_SUFFIX` whose stem parses with `agent_workflows/research_contract.py::parse_name(candidate_stem + ".md")`, return `candidate_stem` without calling `p.resolve()` or `rr.resolve()`; otherwise return `None`. Fall back to `p.resolve().relative_to(rr.resolve())` whenever lexical containment fails, `".."` is present, or any component in `lex_rel.parts` (including `p`) is a symlink.
  - Depends on: E-01
  - Expected outcome: `_iter_type_files` avoids walking valid `.data` companion subtrees on research scans while leaving non-research `.data` directories intact, `companion_owner_stem` avoids `realpath` syscalls on both companion and non-companion non-symlinked paths while preserving exact symlink-escape and parent-traversal semantics, and all research, check-engine, and adopt tests pass with 0 failures.
  - Execution state: performed

### Task group 2: Add behavioral regression coverage and verify synth E2E and engine suites

- [x] E-03 Add focused behavioral regression tests in `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` without deleting any existing test function or assertion:
  1. In `tests/test_synth_engine_spec.py`, add and extend behavioral coverage verifying that:
     - (a) `agent_workflows/worktree_lease.py::_process_start_token` returns a non-empty token for `os.getpid()` on all platforms; on POSIX (`os.name != "nt"`), with a race-free dead PID (a reaped short-lived child process when `/proc/self/stat` exists on the host, or a mocked missing `/proc/<pid>/stat` with `os.path.exists("/proc/self/stat")` returning `True`), returns `None` without invoking `subprocess.run`, while when `os.path.exists("/proc/self/stat")` returns `False` still falls back to `ps` (guarded so `ubuntu-latest`, `macos-latest`, and `windows-latest` CI legs all pass deterministically); and
     - (b) alongside or extending existing `tests/test_synth_engine_spec.py::test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files` (keeping all existing assertions intact), `agent_workflows/research_contract.py::companion_owner_stem` returns `None` for a non-research `.data` directory (such as `notes.data/evidence.txt` where `parse_name` fails) and still falls back to `resolve()` and returns `None` for a symlinked file inside a valid `.data` companion directory whose target escapes `research_root` (or points to a regular research document outside `.data`).
  2. In `tests/test_synth_e2e.py`, add a behavioral test confirming that `agent_workflows/check_engine.py::_iter_type_files` excludes Markdown files inside a valid `.data` companion directory (including nested subdirectories) while returning both regular research documents in the same directory and valid research documents inside a non-research `.data` directory whose stem fails `parse_name`.
  3. Keep every existing test function and assertion across both files intact (zero deleted `def test_` functions and zero `inspect`, `ast`, regex, or line-count code-pinning checks).
  - Depends on: E-01, E-02
  - Expected outcome: Both `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` pass with 0 failures across Linux, macOS, and Windows CI semantics, zero deleted tests or assertions, new behavioral coverage for all three optimizations and their boundary cases, and measurably lower `>= 0.5s` call-duration total and wall-clock time than the `E-01` baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-04 Commit the `E-01` through `E-03` edits across the five declared paths via `aw commit 68saj-yaw69 -- agent_workflows/worktree_lease.py agent_workflows/check_engine.py agent_workflows/research_contract.py tests/test_synth_engine_spec.py tests/test_synth_e2e.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree). Then run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), the regression suites named in `V-01` and `V-02`, the post-edit `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` timing run for comparison against the `E-01` baseline, and the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted suites pass with 0 failures and measurable reduction in `>= 0.5s` call-duration total and wall-clock duration against the `E-01` baseline, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured `tests/test_synth_engine_spec.py` at 20.16s across 19 tests `>= 0.5s` (20.96s in backlog `24hat-yih93`) and `tests/test_synth_e2e.py` at 18.47s across 12 tests `>= 0.5s` (20.54s in backlog `24hat-yih93`).
- Subprocess tracing on `tests/test_synth_e2e.py::test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine` (6.38s profiled) showed 36 spawns of `ps -p 424242 -o lstart=` (0.570s) and `tests/test_synth_engine_spec.py::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon` (4.11s profiled) showed 24 spawns of `ps -p 424242 -o lstart=` (0.368s) from `agent_workflows/worktree_lease.py::_process_start_token` falling through `FileNotFoundError` on `/proc/<pid>/stat` to `subprocess.run(["ps", ...])` on Linux.
- `cProfile` on the same two tests showed 2,985 calls to `agent_workflows/research_contract.py::companion_owner_stem` (0.825s) in `test_synth_e2e.py` and 402 calls to `agent_workflows/check_engine.py::_iter_type_files` (0.423s) plus 1,134 calls to `companion_owner_stem` (0.280s) in `test_synth_engine_spec.py`, because `_iter_type_files` descends into `.data` companion directories during `os.walk` and `companion_owner_stem` falls back to `Path.resolve()` whenever any path segment ends with `.data`.
- `tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator.test_linked_git_worktrees_with_stale_index_db_share_lock_and_avoid_duplicate` relies on `agent_workflows/artifact_adopt.py::repository_id6s` continuing to scan disk in Step 2 even when `index.db` exists; speeding up `_iter_type_files` directly accelerates `repository_id6s` without weakening stale-index safety.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/worktree_lease.py::_process_start_token` catches `FileNotFoundError` on `/proc/<pid>/stat` and falls through to spawning `ps -p <pid> -o lstart=` on Linux even when `/proc/self/stat` proves `/proc` is mounted and the PID is dead (0.57s in one E2E test, 0.37s in one engine test). |
| F-02 | High | Low | Performance | `agent_workflows/check_engine.py::_iter_type_files` does not prune `.data` companion directories in `dirnames[:]` during `os.walk` on research trees, causing full traversal and per-file `companion_owner_stem` filtering of every companion Markdown file. |
| F-03 | Medium | Low | Performance | `agent_workflows/research_contract.py::companion_owner_stem` calls `p.resolve()` and `rr.resolve()` whenever any segment ends with `.data`, even on non-symlinked paths without `".."` inside `research_root`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    P0["_process_start_token(pid) opens /proc/pid/stat"] --> P1{"FileNotFoundError?"}
    P1 -- "No" --> PTOK["Return starttime field from /proc/pid/stat"]
    P1 -- "Yes" --> P2{"/proc/self/stat exists?"}
    P2 -- "Yes (Linux dead PID)" --> PNONE["Return None without spawning ps"]
    P2 -- "No (macOS/BSD)" --> PPS["Fall back to ps -p pid -o lstart="]
    W0["_iter_type_files os.walk on research tree"] --> W1{"Non-symlinked dir ends with .data and parses as owner stem?"}
    W1 -- "Yes" --> WPRUNE["Prune from dirnames[:] without descending"]
    W1 -- "No" --> WKEEP["Keep directory; companion_owner_stem lexical fast path guards files"]
```

1. **`agent_workflows/worktree_lease.py` (Remediation Risk: Low):** In `_process_start_token`, return `None` on `FileNotFoundError` when `os.path.exists("/proc/self/stat")` is `True`, keeping the `ps` fallback for non-`/proc` platforms and Windows `GetProcessTimes` unchanged.
2. **`agent_workflows/check_engine.py` and `agent_workflows/research_contract.py` (Remediation Risk: Low):** Prune non-symlinked valid `.data` companion directories in `_iter_type_files` during `os.walk`, and evaluate non-symlinked lexical paths containing `.data` segments directly in `companion_owner_stem` without calling `Path.resolve()`.
3. **`tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` (Remediation Risk: Low):** Add cross-platform-guarded behavioral regression tests for `_process_start_token` (live PID, POSIX dead PID without `ps` when `/proc/self/stat` exists, and non-`/proc` fallback), extend `companion_owner_stem` coverage alongside `test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files` (non-research `.data` dir and symlinked file inside `.data` escaping `research_root`), and add `_iter_type_files` companion exclusion and non-research `.data` preservation coverage.
4. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the five declared paths via `aw commit`, verify `mypy`, regression suites (including `tests/test_worktree_lease_stdlib_only.py`), bare `python3 -m pytest`, and same-host post-edit `--durations=0` timings against the `E-01` baseline, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff6` Order 07 (`50kiw-pah77`).
  - Carrier: 50kiw-pah77

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/worktree_lease.py`, `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_e2e.py`.
- Under-scope: none. Covers backlog `24hat-yih93` target files #6 (`tests/test_synth_engine_spec.py`) and #8 (`tests/test_synth_e2e.py`) plus the three measured shared production bottlenecks affecting them, backed by post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` pass outputs, `>= 0.5s` call-duration totals, and wall-clock timings, plus `git diff tests/test_synth_engine_spec.py tests/test_synth_e2e.py` confirming zero deleted test functions or assertions and zero code-pinning checks.
- Regression suites: `tests/test_lane_owner_record_anchoring.py`, `tests/test_worktree_lease_stdlib_only.py`, `tests/test_research_companion.py`, `tests/test_check_engine.py`, and `tests/test_artifact_id_allocator.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal dead-PID detection, directory-walk pruning, and lexical companion-stem checks without changing command-line interface (CLI) flags, output contracts, specifications, or user documentation.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Set `testeff5` (`74sew-dob12`) establish all non-weakening, behavioral-testing, and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_lane_owner_record_anchoring.py tests/test_worktree_lease_stdlib_only.py` and the new `_process_start_token` behavioral test in `tests/test_synth_engine_spec.py` confirming 0 failures, stdlib-only `worktree_lease` import invariant, live-PID token return, zero `ps` spawns for dead PIDs on POSIX when `/proc/self/stat` exists, preserved fallback when `/proc/self/stat` is absent, and cross-platform guards for macOS and Windows CI legs.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_lane_owner_record_anchoring.py tests/test_worktree_lease_stdlib_only.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `6 passed in 1.91s`
    - `python3 -m pytest -o addopts="" -v tests/test_synth_engine_spec.py -k "test_process_start_token_live_pid_and_posix_proc_short_circuit"` (exit 0):
      `tests/test_synth_engine_spec.py::test_process_start_token_live_pid_and_posix_proc_short_circuit PASSED [100%]`
      `1 passed, 26 deselected in 0.39s`
    - Verified live-PID token on all platforms (`os.getpid()`), Windows early return guard (`if os.name == "nt": return`), POSIX dead-PID short-circuit with zero `subprocess.run` calls when `/proc/self/stat` exists (using a reaped child process on Linux hosts and mocked `/proc` when absent on macOS), and preserved `ps -p <pid> -o lstart=` fallback when `/proc/self/stat` is absent.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs from `python3 -m pytest -m "" tests/test_research_companion.py tests/test_check_engine.py tests/test_artifact_id_allocator.py` and the companion-exclusion and `companion_owner_stem` behavioral tests in `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` confirming 0 failures, `.data` companion exclusion (and non-research `.data` preservation) in `_iter_type_files`, and symlink-escape, non-research `.data`, plus `".."` parity in `companion_owner_stem`.
  - Observed evidence:
    - `python3 -m pytest -m "" tests/test_research_companion.py tests/test_check_engine.py tests/test_artifact_id_allocator.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `121 passed in 7.01s`
    - `python3 -m pytest -o addopts="" -v tests/test_synth_engine_spec.py -k "test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files"` (exit 0):
      `tests/test_synth_engine_spec.py::test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files PASSED [100%]`
      `1 passed, 26 deselected in 0.39s`
    - `python3 -m pytest -o addopts="" -v tests/test_synth_e2e.py -k "test_iter_type_files_prunes_valid_companion_dirs_and_preserves_non_research_data_dirs"` (exit 0):
      `tests/test_synth_e2e.py::test_iter_type_files_prunes_valid_companion_dirs_and_preserves_non_research_data_dirs PASSED [100%]`
      `1 passed, 13 deselected in 0.58s`
    - Confirmed `_iter_type_files` excludes valid `.data` companion directories (including nested subdirectories and symlinked companion files) while preserving regular research docs and valid research docs inside non-research `.data` directories (`notes.data`), and `companion_owner_stem` returns `None` for non-research `.data` directories, symlinks inside `.data` pointing to regular docs outside `.data`, and symlinks inside `.data` escaping `research_root` (while preserving parent-traversal and symlinked-companion parity).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` outputs confirming 0 failures and measurable reduction in `>= 0.5s` call-duration total and wall-clock time, plus `git diff tests/test_synth_engine_spec.py tests/test_synth_e2e.py` confirming zero deleted test functions or assertions and zero code-pinning checks.
  - Observed evidence:
    - Pre-edit baseline (`2783b346606c444b7f83524053e969d7732cfe16`), `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      Top calls: `3.81s` (`test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine`), `2.01s` (`test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize`), `1.85s` (`test_e2e_multisyn_research_human_selection_and_citation_checks`), `1.65s` (`test_reject_after_synth_refine_use_from_run_and_reuse_refine`), `1.60s` (`test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps`).
      `>= 0.50s` call-duration total: 32 calls summing to `39.03s`.
      Summary: `39 passed in 10.99s`
    - Post-edit (`0993c33f0b89f8bbb3682fb41566e2bee7077ae5`), `python3 -m pytest -m "" --durations=0 tests/test_synth_engine_spec.py tests/test_synth_e2e.py` (exit 0):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      Top calls: `3.50s` (`test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine`), `1.78s` (`test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize`), `1.59s` (`test_e2e_multisyn_research_human_selection_and_citation_checks`), `1.53s` (`test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps`), `1.49s` (`test_multisyn_auto_selector_spec_and_research_import_and_export_config`).
      `>= 0.50s` call-duration total: 30 calls summing to `34.24s` (delta `-4.79s` / `-12.3%`).
      Summary: `41 passed in 9.11s` (wall-clock delta `-1.88s` / `-17.1%` even with 2 newly added tests).
    - `git diff --numstat 2783b346606c444b7f83524053e969d7732cfe16..0993c33f0b89f8bbb3682fb41566e2bee7077ae5 -- tests/test_synth_engine_spec.py tests/test_synth_e2e.py`:
      `54	0	tests/test_synth_e2e.py`
      `101	0	tests/test_synth_engine_spec.py`
      Zero deleted lines, zero deleted test functions or assertions, and zero `inspect`, `ast`, regex, or line-count code-pinning checks.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/worktree_lease.py::_process_start_token --op raise --format json -- -n auto -m "" tests/test_synth_engine_spec.py`,
    2. `python3 tools/mutation_probe.py agent_workflows/check_engine.py::_iter_type_files --op return-none --format json -- -n auto -m "" tests/test_synth_engine_spec.py`, and
    3. `python3 tools/mutation_probe.py agent_workflows/research_contract.py::companion_owner_stem --op return-none --format json -- -n auto -m "" tests/test_synth_e2e.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-03` commit (`git rev-parse HEAD`): `0993c33f0b89f8bbb3682fb41566e2bee7077ae5`
    - `python3 -m mypy agent_workflows` (exit 0):
      `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0, core merge gate):
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `3893 passed, 1 skipped, 7 warnings in 26.74s`
    - Mutation probe 1 (`python3 tools/mutation_probe.py agent_workflows/worktree_lease.py::_process_start_token --op raise --format json -- -n auto -m "" tests/test_synth_engine_spec.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "0993c33f0b89f8bbb3682fb41566e2bee7077ae5", "mutant_failing": 22, "newly_failing": ["tests.test_synth_engine_spec::test_attention_active_at_decision_needed_and_done_after_finalize_seam", "tests.test_synth_engine_spec::test_candidate_import_preview_leaks_facets_and_roster_match", "tests.test_synth_engine_spec::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon", "tests.test_synth_engine_spec::test_from_spec_hidden_and_visible_incumbent_and_research_from", "tests.test_synth_engine_spec::test_multisyn_all_synthesizers_default_and_gates_each_selection_pauses", "tests.test_synth_engine_spec::test_multisyn_auto_selector_spec_and_research_import_and_export_config", "tests.test_synth_engine_spec::test_multisyn_decide_selection_refuses_non_pending_and_terminal", "tests.test_synth_engine_spec::test_multisyn_gates_each_pauses_in_selection_needed", "tests.test_synth_engine_spec::test_multisyn_human_selection_pauses_decide_and_cross_process_resume", "tests.test_synth_engine_spec::test_multisyn_import_candidates_synthesizers_and_selection_mode", "tests.test_synth_engine_spec::test_multisyn_research_auto_selector_and_import_candidates", "tests.test_synth_engine_spec::test_multisyn_selector_escalation_recommendation_and_decide_refusals", "tests.test_synth_engine_spec::test_prepare_only_resume_and_import_returns_full_and_partial", "tests.test_synth_engine_spec::test_process_start_token_live_pid_and_posix_proc_short_circuit", "tests.test_synth_engine_spec::test_reduced_participation_1_of_3_single_survivor_and_0_of_3", "tests.test_synth_engine_spec::test_reduced_participation_2_of_3_1_of_3_and_0_of_3", "tests.test_synth_engine_spec::test_reject_after_synth_refine_use_from_run_and_reuse_refine", "tests.test_synth_engine_spec::test_reject_candidate_caps_and_supersedes", "tests.test_synth_engine_spec::test_reject_synthesis_caps_and_from_run_reuse", "tests.test_synth_engine_spec::test_research_stage_graph_end_to_end"], "newly_failing_total": 22, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_engine_spec.py"], "target": "agent_workflows/worktree_lease.py::_process_start_token", "verdict": "killed", "wall_s": 51.65}`
    - Mutation probe 2 (`python3 tools/mutation_probe.py agent_workflows/check_engine.py::_iter_type_files --op return-none --format json -- -n auto -m "" tests/test_synth_engine_spec.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "0993c33f0b89f8bbb3682fb41566e2bee7077ae5", "mutant_failing": 1, "newly_failing": ["tests.test_synth_engine_spec::test_repository_id6s_discovers_legacy_agents_plans_when_unindexed"], "newly_failing_total": 1, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_engine_spec.py"], "target": "agent_workflows/check_engine.py::_iter_type_files", "verdict": "killed", "wall_s": 36.9}`
    - Mutation probe 3 (`python3 tools/mutation_probe.py agent_workflows/research_contract.py::companion_owner_stem --op return-none --format json -- -n auto -m "" tests/test_synth_e2e.py`, exit 0):
      `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "0993c33f0b89f8bbb3682fb41566e2bee7077ae5", "mutant_failing": 2, "newly_failing": ["tests.test_synth_e2e::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize", "tests.test_synth_e2e::test_iter_type_files_prunes_valid_companion_dirs_and_preserves_non_research_data_dirs"], "newly_failing_total": 2, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_synth_e2e.py"], "target": "agent_workflows/research_contract.py::companion_owner_stem", "verdict": "killed", "wall_s": 41.96}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 68saj-yaw69 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/worktree_lease.py`, `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_e2e.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 68saj-yaw69 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 68saj-yaw69 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

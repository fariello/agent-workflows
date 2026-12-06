---
id: 49sem-geh94
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/49sem-geh94.jsonl; use `aw show 49sem-geh94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add shared in-process CLI and template git repo helpers and migrate hottest suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant Python subprocess CLI startups and repeated per-test `git init` / `git commit` spawns by exposing shared `run_cli_inproc` and `clone_template_git_repo` helpers in `tests/support.py` and migrating the highest-volume CLI and git test files onto them, with mutation-probe proof that bug detection is unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared fast test helpers in `tests/support.py`

- [ ] E-01 Promote `run_cli_inproc` into `tests/support.py` (sharing the implementation with `tests/conformance_matrix.py::run_cli_inproc`) so any test file can invoke `agent_workflows.cli.main` in-process with isolated `cwd`, `env`, `stdin`, and captured `stdout`/`stderr`/`returncode` matching `subprocess.CompletedProcess` ergonomics.
  - Depends on: none
  - Expected outcome: `tests/support.py::run_cli_inproc` is exported, re-used by `tests/conformance_matrix.py`, and verified against subprocess parity (`tests/test_conformance_inproc.py`).
  - Execution state: pending

- [ ] E-02 Add a worker-cached `clone_template_git_repo(dest: Path, *, with_commit: bool = True)` helper in `tests/support.py` that initializes a single template git repo once per pytest worker (via `git init` + `git config` + optional initial commit) in a process-private temp dir and clones it to `dest` via `shutil.copytree` with zero git subprocesses per test.
  - Depends on: none
  - Expected outcome: Each test calling `clone_template_git_repo(dest)` gets an isolated, valid git repo with commit history and clean `git status` in milliseconds without spawning `git init`/`git config`/`git commit`.
  - Execution state: pending

### Task group 2: Migrate hottest subprocess CLI and git-init test suites

- [ ] E-03 Migrate the top four `run_cli()` subprocess-heavy CLI test files (`tests/test_run_init.py` 40 calls, `tests/test_shared_flag_honored.py` 24 calls, `tests/test_status_set.py` 24 calls, `tests/test_index_check_agent_records.py` 23 calls - 111 subprocess spawns combined) to `support.run_cli_inproc`, retaining subprocess invocations only where a test explicitly asserts process-boundary behavior (signals, real argv/env startup, or external lock contention).
  - Depends on: E-01
  - Expected outcome: All four test files pass with identical assertions and cut at least 50% of their combined wall time.
  - Execution state: pending

- [ ] E-04 Migrate the top two bespoke git-init test files (`tests/test_oc_runipd.py` 73 git ops / 118 subprocess calls and `tests/test_merge_conflict_sendback.py` 49 git ops / 66 subprocess calls) onto `support.clone_template_git_repo` for base repository creation.
  - Depends on: E-02
  - Expected outcome: Both files pass with identical behavioral assertions and measurably lower wall-clock time.
  - Execution state: pending

- [ ] E-05 Run `tools/mutation_probe.py` on at least two representative production functions exercised by the migrated suites (one CLI handler covered by E-03 and one runner/merge helper covered by E-04) to verify the faster in-process and template-repo tests still kill injected mutants.
  - Depends on: E-03, E-04
  - Expected outcome: Both mutation probes report `verdict: "killed"` (zero regression in defect detection).
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/support.py` is the shared stdlib-only helper module (`run_cli`, `pinned_env`, `execution_role`, `RecordBuilder`).
- `tests/conformance_matrix.py::run_cli_inproc` already implements safe in-process CLI invocation (saving/restoring `cwd`, `os.environ`, `sys.argv`, `sys.stdin`, redirecting stdout/stderr, and mapping `SystemExit`).
- `conftest.py` enforces `tests.git_config_guard` (tests must never mutate the host repo's `.git/config`); template git repos must live in a process-private temp dir cleaned up via `atexit` (matching `tests/support.py::_conforming_orchestrator_path`).
- `tools/mutation_probe.py` provides worktree-isolated mutation testing (`return-none`, `return-true`, `return-false`, `negate-return`, `raise`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-02 | High | Low-Medium | Performance / Software Engineer | Across `tests/`, 4,461 `subprocess.*` calls (468 files) and 300 `run_cli()` calls (37 files) exist vs. only 60 `run_cli_inproc()` calls (25 files), because `run_cli_inproc` lives only inside `tests/conformance_matrix.py`. |
| F-03 | High | Low-Medium | Performance / Software Engineer | 101 test files define bespoke `_init_git`/`_make_repo` helpers totaling 2,276 `git init/commit/add/clone/worktree` subprocess literals across 310 files; `test_oc_runipd.py` (73 git ops) and `test_merge_conflict_sendback.py` (49 git ops) alone account for 122 git-setup sites. |

## Proposed changes (ordered, validatable)

1. **`tests/support.py` & `tests/conformance_matrix.py` (Remediation Risk: Low):** Extract and export `run_cli_inproc` in `tests/support.py` (re-exported by `tests/conformance_matrix.py` so existing callers remain unchanged) and add process-cached `clone_template_git_repo(dest, *, with_commit=True)`.
2. **`tests/test_run_init.py`, `tests/test_shared_flag_honored.py`, `tests/test_status_set.py`, `tests/test_index_check_agent_records.py` (Remediation Risk: Low-Medium):** Replace non-process-boundary `run_cli` calls with `support.run_cli_inproc`, measuring before/after duration for each file.
3. **`tests/test_oc_runipd.py`, `tests/test_merge_conflict_sendback.py` (Remediation Risk: Low-Medium):** Replace per-test `git init` + `git config` + initial commit boilerplate with `support.clone_template_git_repo`, measuring before/after duration for each file.
4. **Detection proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` against representative production targets covered by E-03 and E-04.

## Deferred / out of scope (with reason)

- Migrating the remaining 99 bespoke git-init files and 33 `run_cli()` files: deferred to a follow-up wave so this plan stays within `IPD-Z603` scope bounds (8 Scope-Paths) and validates the helper pattern cleanly first.

## Scope check

- Over-scope: none. Exactly 8 Scope-Paths (2 shared helper modules + 6 highest-impact test files).
- Under-scope: none; remaining files can adopt the helpers incrementally once Order 02 proves the speedup.

## Required tests / validation

- Before/after timing comparison on the 6 migrated test files (`python3 -m pytest -m "" <files>`).
- Full parity check via `python3 -m pytest tests/test_conformance_inproc.py`.
- `tools/mutation_probe.py` runs on 2 targets confirming `killed` verdicts.
- `python3 -m pytest` (core tier) passes cleanly.

## Spec / documentation sync

N/A: internal test-support helpers and test migrations; no production CLI behavior changes.

## Open questions

### OQ-01: Should `run_cli_inproc` reset module-level caches between calls?

- Blocking: no
- Status: resolved
- Owner: `49sem-geh94`
- Resolution or deferral rationale: Yes, if any migrated test mutates environment variables (`AW_HOME`, `NO_COLOR`, `FORCE_COLOR`) or repo config across consecutive calls in the same worker, `run_cli_inproc` must restore `os.environ`, `os.getcwd()`, `sys.argv`, and `sys.stdin` in a `finally` block (matching `tests/conformance_matrix.py::run_cli_inproc`) and tests must pass explicit `--dir` or `cwd` cleanly.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_conformance_inproc.py` output showing 0 failures and confirm `tests/support.py` exports `run_cli_inproc`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste output of a targeted pytest check verifying `clone_template_git_repo` creates an isolated, valid git repo with clean `git status` and leaves the host `.git/config` untouched.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_run_init.py tests/test_shared_flag_honored.py tests/test_status_set.py tests/test_index_check_agent_records.py` wall-clock timings showing 0 failures and >=50% wall-time reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_oc_runipd.py tests/test_merge_conflict_sendback.py` wall-clock timings showing 0 failures and measurable wall-time reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual `python3 tools/mutation_probe.py ...` JSON/summary outputs for both representative targets showing `verdict: "killed"`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 49sem-geh94 --by-human --message ...`) are required before execution. Execute in an isolated git worktree, commit through `aw commit`, and finalize via `aw ipd finalize` after all `V-*` evidence is pasted.

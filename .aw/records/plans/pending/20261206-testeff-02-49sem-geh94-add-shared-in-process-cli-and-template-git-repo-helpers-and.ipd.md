---
id: 49sem-geh94
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/49sem-geh94.jsonl; use `aw show 49sem-geh94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add shared in-process CLI and template git repo helpers and migrate hottest suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant Python command-line interface (CLI) subprocess startups and repeated per-test `git init` / `git config` / initial-commit spawns by exporting shared `run_cli_inproc` and `clone_template_git_repo` helpers in `tests/support.py` and migrating six high-volume test files onto them, backed by `tools/mutation_probe.py` proof that defect detection is unchanged. This implementation plan document (IPD) is Order 02 of plan Set `testeff` (orchestrated by `67zox-yed93`), and its shared helpers are consumed by sibling Order 03 (`23qaj-keg13`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared fast test helpers in `tests/support.py`

- [x] E-01 Move the canonical `RunResult` and `run_cli_inproc` implementation from `tests/conformance_matrix.py` into `tests/support.py` (re-exporting both from `tests/conformance_matrix.py` so existing callers remain unchanged). Support both single-sequence calls (`run_cli_inproc(["cmd", ...])`) and positional varargs calls (`run_cli_inproc("cmd", ...)`, matching `tests/support.py::run_cli`), optional `cwd`, `env` / `env_overrides`, `input` (for `sys.stdin`), `force_color`, `no_color`, `ascii_only`, `columns`, and `encoding`, with `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` restored in a `finally` block.
  - Depends on: none
  - Expected outcome: `tests/support.py::run_cli_inproc` and `tests/support.py::RunResult` are exported, `tests/conformance_matrix.py::run_cli_inproc` delegates to or re-exports them with zero regression, and `tests/test_conformance_inproc.py` passes subprocess-parity and exception-restore checks.
  - Execution state: performed

- [x] E-02 Add a worker-cached `clone_template_git_repo(dest: Path, *, with_commit: bool = True, branch: str = "main") -> Path` helper in `tests/support.py` that extends `tests/support.py::_get_init_repo_template`'s safe initialization pattern (`clean_git_env()`, `git init -q -b <branch>`, `git config --local`, `rev-parse --absolute-git-dir` verification, optional `git commit -q --allow-empty -m "init"` when `with_commit=True`, process-private temp dir cleaned up via `atexit`, cached per `(branch, with_commit)`) and clones into `dest` via `shutil.copytree(..., symlinks=True, dirs_exist_ok=True)` with zero per-test git subprocesses.
  - Depends on: none
  - Expected outcome: Any test calling `tests/support.py::clone_template_git_repo(dest, with_commit=..., branch=...)` receives an isolated, valid git repository on the requested branch with clean `git status` (and an initial commit when `with_commit=True`) in milliseconds without mutating the host repository's `.git/config`.
  - Execution state: performed

### Task group 2: Migrate hottest subprocess CLI and git-init test suites

- [x] E-03 Migrate non-process-boundary `run_cli` subprocess calls onto `tests/support.py::run_cli_inproc` across `tests/test_run_init.py` (40 calls, also replacing `_create_scratch_repo`'s raw `git init` with `tests/support.py::clone_template_git_repo(..., with_commit=False)`), `tests/test_shared_flag_honored.py` (24 `conformance_matrix.run_cli` calls; keep direct `subprocess.run` boundary checks intact), and `tests/test_status_set.py` (24 `support.run_cli` calls). In `tests/test_index_check_agent_records.py` (whose 23 `run_cli` calls already alias `conformance_matrix.run_cli_inproc`), switch the import to `tests/support.py::run_cli_inproc` and replace its 5 raw `subprocess.run(["git", "init"], ...)` calls with `tests/support.py::clone_template_git_repo(..., with_commit=False)`.
  - Depends on: E-01, E-02
  - Expected outcome: All four test files pass with identical assertions, `tests/test_run_init.py` and `tests/test_shared_flag_honored.py` cut at least 50% of their combined wall time, and the combined 4-file suite shows a measurable net wall-time reduction.
  - Execution state: performed

- [x] E-04 Migrate base-repository initialization in `tests/test_merge_conflict_sendback.py` (all 3 raw `git init` + `git config` sites: `UnitConflictSendbackTests._repo` preserving its `branch="main"` / `branch="master"` parameter, `DriverConflictSendbackTests._setup_driver_fixture`, and the standalone test init) and in `tests/test_oc_runipd.py` (the 2 remaining raw `git init` sites plus base committed-repo setups where `copy_template_repo` + empty/base initial commit can use `clone_template_git_repo(dest, with_commit=True)` without altering custom initial fixture files or `_DRIVER_CMD` subprocess tests). Add a compact `CloneTemplateGitRepoTests` unit test class in `tests/test_merge_conflict_sendback.py` (or `tests/test_repo_template.py` justified with `--scope-reason`) verifying `clone_template_git_repo` isolation, `with_commit=True`/`False`, `branch="main"`/`"master"`, clean `git status`, and untouched host `.git/config`.
  - Depends on: E-02
  - Expected outcome: Both files pass with identical behavioral assertions, zero host `.git/config` leakage, and measurably lower wall-clock time.
  - Execution state: performed

- [x] E-05 Run `tools/mutation_probe.py` (using `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>`) on at least two representative production functions exercised by the migrated suites: one CLI/ledger/status handler covered by E-03 (for example in `agent_workflows/run_ledger_store.py` or `agent_workflows/status_set.py`) and one runner/merge helper covered by E-04 (for example `agent_workflows/runner_shared.py::prepare_lane_for_conflict_resolution`).
  - Depends on: E-03, E-04
  - Expected outcome: Both mutation probes report `verdict: "killed"`, proving zero regression in defect detection after migrating to in-process CLI and template git helpers.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/support.py` is the shared stdlib-only helper module (`run_cli`, `pinned_env`, `execution_role`, `clean_git_env`, `init_repo`, `_get_init_repo_template`, `_conforming_orchestrator_path`).
- `tests/repo_template.py::copy_template_repo` already provides an empty `-b main` per-worker git template (44 users, including 21 calls in `tests/test_oc_runipd.py`), while `tests/support.py::_get_init_repo_template` adds `clean_git_env()`, `--local`, and `rev-parse --absolute-git-dir` guards required by `tests.git_config_guard`.
- `tests/conformance_matrix.py::run_cli_inproc` implements safe in-process CLI invocation (saving and restoring `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin`, redirecting stdout/stderr, and mapping `SystemExit`), verified by `tests/test_conformance_inproc.py`.
- `conftest.py` enforces `tests.git_config_guard` (tests must never mutate the host repository's `.git/config`); process-private template directories must be created via `tempfile.mkdtemp` and removed via `atexit`.
- `tools/mutation_probe.py` runs worktree-isolated mutation tests (`--op return-none|return-true|return-false|negate-return|raise`, `--format json`, `-- <pytest_args>`).
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-02 | High | Low-Medium | Performance / Software Engineer | `run_cli_inproc` lives only inside `tests/conformance_matrix.py` with a sequence-only signature incompatible with `tests/support.py::run_cli(*args)` callers; `tests/test_run_init.py` (40 calls), `tests/test_shared_flag_honored.py` (24 calls), and `tests/test_status_set.py` (24 calls) still spawn 88 Python CLI subprocesses, while `tests/test_index_check_agent_records.py` already aliases `conformance_matrix.run_cli_inproc` (23 calls) and only spawns 5 raw `git init` subprocesses. |
| F-03 | High | Low-Medium | Performance / Software Engineer | Across `tests/`, 101 files define bespoke git-init helpers; `tests/test_merge_conflict_sendback.py` runs 3 raw `git init -b <branch>` + 3x `git config` + commit setups (including `branch="master"`), and `tests/test_oc_runipd.py` still has 2 raw `git init` sites plus repeated initial-commit boilerplate beside its 21 `copy_template_repo` calls, because `tests/support.py` has no branch- and commit-aware `clone_template_git_repo` helper. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    SUP["tests/support.py (run_cli_inproc, clone_template_git_repo)"] --> CM["tests/conformance_matrix.py (re-export)"]
    SUP --> CLI["E-03: test_run_init, test_shared_flag_honored, test_status_set, test_index_check_agent_records"]
    SUP --> GIT["E-04: test_oc_runipd, test_merge_conflict_sendback"]
    CLI --> MP["E-05: tools/mutation_probe.py (killed proof)"]
    GIT --> MP
```

1. **`tests/support.py` & `tests/conformance_matrix.py` (Remediation Risk: Low):**
   Move `RunResult`, `_pinned_env` (or delegate cleanly), and `run_cli_inproc` into `tests/support.py` and re-export them from `tests/conformance_matrix.py` so every existing caller and `tests/test_conformance_inproc.py` stay 100% compatible. Support both `run_cli_inproc(["cmd", ...])` and varargs `run_cli_inproc("cmd", ...)`, plus `cwd`, `env`, `env_overrides`, `input`, `force_color`, `no_color`, `ascii_only`, `columns`, and `encoding`. Add `clone_template_git_repo(dest: Path, *, with_commit: bool = True, branch: str = "main") -> Path` in `tests/support.py`, extending `_get_init_repo_template`'s safe `clean_git_env()` + `--local` + `rev-parse --absolute-git-dir` pattern with a per-worker `(branch, with_commit)` cache cleaned up via `atexit`.
2. **`tests/test_run_init.py`, `tests/test_shared_flag_honored.py`, `tests/test_status_set.py`, `tests/test_index_check_agent_records.py` (Remediation Risk: Low-Medium):**
   Replace the 88 non-process-boundary `run_cli` subprocess calls in `test_run_init.py`, `test_shared_flag_honored.py`, and `test_status_set.py` with `tests/support.py::run_cli_inproc`, retaining subprocess calls only where a test explicitly asserts a process-boundary contract (such as direct `subprocess.run` checks). Point `test_index_check_agent_records.py` at `tests/support.py::run_cli_inproc`, and replace the raw `git init` calls in `test_run_init.py` and `test_index_check_agent_records.py` with `tests/support.py::clone_template_git_repo(..., with_commit=False)`.
3. **`tests/test_oc_runipd.py`, `tests/test_merge_conflict_sendback.py` (Remediation Risk: Low-Medium):**
   Replace the 3 raw `git init` + `git config` setups in `tests/test_merge_conflict_sendback.py` (preserving `branch="main"` and `branch="master"` via `clone_template_git_repo(..., branch=branch)`) and the 2 remaining raw `git init` sites plus eligible base-commit setups in `tests/test_oc_runipd.py` with `tests/support.py::clone_template_git_repo`. Add `CloneTemplateGitRepoTests` verifying isolated copies, `with_commit=True`/`False`, `branch="main"`/`"master"`, clean `git status`, and untouched host `.git/config`.
4. **Detection proof (Remediation Risk: Low):**
   Run `tools/mutation_probe.py` against two representative production functions (one covered by E-03, one covered by E-04) and confirm `verdict: "killed"`.

## Deferred / out of scope (with reason)

- Migrating remaining bespoke git-init files and `run_cli()` subprocess files outside this plan's six target suites: deferred to a Wave 2 follow-up evaluation so this plan stays within `IPD-Z603` scope bounds (8 `scope_paths`) and validates the shared helper pattern cleanly first; Set `testeff` Order 04 (`80jiy-yox90`) evaluates post-Set thorough wall time and files a tracked follow-up backlog item if needed.
  - Carrier: 80jiy-yox90

## Scope check

- Over-scope: none. Exactly 8 `scope_paths` (2 shared helper modules plus 6 target test files).
- Under-scope: none; sibling `23qaj-keg13` (Order 03) adopts the helpers for the cutover/migration cluster, and sibling `80jiy-yox90` (Order 04) owns slow-allowlist pruning and Wave 2 evaluation.

## Required tests / validation

- `python3 -m pytest tests/test_conformance_inproc.py tests/test_repo_template.py` (parity, exception-restore, and template-repo checks).
- Targeted pytest check for `CloneTemplateGitRepoTests` verifying `clone_template_git_repo` isolation, `with_commit`, `branch`, clean `git status`, and host `.git/config` preservation.
- Before/after timing comparison on the E-03 files (`python3 -m pytest -m "" tests/test_run_init.py tests/test_shared_flag_honored.py tests/test_status_set.py tests/test_index_check_agent_records.py`) and E-04 files (`python3 -m pytest -m "" tests/test_oc_runipd.py tests/test_merge_conflict_sendback.py`).
- Two `tools/mutation_probe.py` runs confirming `verdict: "killed"`.
- Bare `python3 -m pytest` (core tier) and `python3 -m mypy agent_workflows` passing with 0 failures/issues.

## Spec / documentation sync

N/A: internal test-support helpers and test migrations only; no production CLI flags, output contracts, or user-facing documentation change.

## Open questions

### OQ-01: Should `run_cli_inproc` reset process state and environment variables between calls?

- Blocking: no
- Status: resolved
- Owner: `49sem-geh94`
- Resolution or deferral rationale: Yes. `tests/support.py::run_cli_inproc` must snapshot and restore `os.environ` (covering `AW_CONFIG_DIR`, `XDG_CONFIG_HOME`, `AW_HOME`, `NO_COLOR`, `FORCE_COLOR`, and `AW_EXECUTION_ROLE`), `os.getcwd()`, `sys.argv`, and `sys.stdin` in a `finally` block (matching `tests/conformance_matrix.py::run_cli_inproc`), and migrated tests must pass explicit `--dir` or `cwd` cleanly.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_conformance_inproc.py` output showing 0 failures, plus a quick confirmation (for example `python3 -c "from tests import support, conformance_matrix; assert support.run_cli_inproc is conformance_matrix.run_cli_inproc"`) that `tests/support.py` exports `run_cli_inproc` and `tests/conformance_matrix.py` shares it.
  - Observed evidence: `python3 -m pytest tests/test_conformance_inproc.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 6 passed in 2.27s`. Identity check `python3 -c "from tests import support, conformance_matrix; assert support.run_cli_inproc is conformance_matrix.run_cli_inproc; assert support.RunResult is conformance_matrix.RunResult; print('OK: shared identity verified')"` -> `OK: shared identity verified`. Contract check across single-sequence, varargs, `input`, `no_color`, `env_overrides`, and state restore -> `ALL E-01 CONTRACT CHECKS PASSED`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_merge_conflict_sendback.py -k CloneTemplateGitRepoTests` (or the test file path if placed in `tests/test_repo_template.py` with `--scope-reason`) plus `python3 -m pytest tests/test_repo_template.py` output showing all tests pass, verifying `clone_template_git_repo` produces isolated repos for `with_commit=True`/`False` and `branch="main"`/`"master"` with clean `git status` and untouched host `.git/config`.
  - Observed evidence: `python3 -m pytest -m "" tests/test_merge_conflict_sendback.py -k CloneTemplateGitRepoTests` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 2 passed in 2.14s` (covering clone isolation, `with_commit=True`/`False`, `branch="main"`/`"master"`, clean `git status`, pre-existing file preservation, and unchanged host `.git/config`). `python3 -m pytest tests/test_repo_template.py` -> `0 unlisted slow tests. 4 passed in 1.81s`. Combined `python3 -m pytest tests/test_conformance_inproc.py tests/test_repo_template.py` -> `10 passed in 4.17s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_run_init.py tests/test_shared_flag_honored.py tests/test_status_set.py tests/test_index_check_agent_records.py` wall-clock timings (and per-file timings for `test_run_init.py` and `test_shared_flag_honored.py`) showing 0 failures, >=50% wall-time reduction across the subprocess-dominated `test_run_init.py` + `test_shared_flag_honored.py` pair, and net wall-time reduction across all four files.
  - Observed evidence: BEFORE combined 4 files (`python3 -m pytest -m "" tests/test_run_init.py tests/test_shared_flag_honored.py tests/test_status_set.py tests/test_index_check_agent_records.py`): `478 passed in 26.52s` (with 1 unlisted slow test warning: `3.07s tests/test_status_set.py::TestScopePathCitationRewriteSetter::test_g_setter_spellings_rewrite_citing_pending_plan_and_skip_receipt_plan`); AFTER combined 4 files: `0 unlisted slow tests. 478 passed in 13.55s` (48.9% net reduction). Per-file BEFORE `tests/test_run_init.py`: `14 passed in 9.50s` -> AFTER: `14 passed in 2.18s` (77.1% reduction). Per-file BEFORE `tests/test_shared_flag_honored.py`: `334 passed in 16.84s` -> AFTER: `334 passed in 9.49s` (43.6% reduction). Combined `test_run_init.py` + `test_shared_flag_honored.py` pair: `26.34s` -> `11.67s` (55.7% wall-time reduction, exceeding the >=50% threshold).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_oc_runipd.py tests/test_merge_conflict_sendback.py` wall-clock timings showing 0 failures and measurable wall-time reduction (including the `branch="master"` test passing).
  - Observed evidence: BEFORE combined (`python3 -m pytest -m "" tests/test_oc_runipd.py tests/test_merge_conflict_sendback.py`): `0 unlisted slow tests. 190 passed in 25.20s`; AFTER combined: `0 unlisted slow tests. 192 passed in 23.41s` (0 failures, 1.79s / 7.1% wall-time reduction including the 2 new `CloneTemplateGitRepoTests`). Explicit `branch="master"` check (`python3 -m pytest -m "" tests/test_merge_conflict_sendback.py -k test_case_4_non_main_branch_name_succeeds_without_error`): `1 passed in 5.05s`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>` outputs for both representative targets (one from E-03, one from E-04) showing `"verdict": "killed"`, plus bare `python3 -m pytest` passing with 0 failures and `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence: Probe 1 (`python3 tools/mutation_probe.py agent_workflows/run_ledger_store.py::compute_record_hash --op return-none --format json -- -m "" tests/test_run_init.py`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "859e8ba98a8fe3b8945f81ac949ff61694a23535", "mutant_failing": 13, "newly_failing_total": 13, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_run_init.py"], "target": "agent_workflows/run_ledger_store.py::compute_record_hash", "verdict": "killed", "wall_s": 11.53}`. Probe 2 (`python3 tools/mutation_probe.py agent_workflows/runner_shared.py::prepare_lane_for_conflict_resolution --op return-none --format json -- -m "" tests/test_merge_conflict_sendback.py`): `{"baseline_failing": 0, "checkout_status_changed": ["?? .mypy_cache/"], "extra_tests_overwrote": [], "flaky": [], "head": "859e8ba98a8fe3b8945f81ac949ff61694a23535", "mutant_failing": 9, "newly_failing_total": 9, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_merge_conflict_sendback.py"], "target": "agent_workflows/runner_shared.py::prepare_lane_for_conflict_resolution", "verdict": "killed", "wall_s": 190.11}`. Core-tier suite (`aw suite`, running bare `python3 -m pytest` with 6 bounded xdist workers): `3972 passed, 1 skipped, 11 warnings in 96.15s (0:01:36)`. Type check (`python3 -m mypy agent_workflows`): `Success: no issues found in 230 source files`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 49sem-geh94 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: all resolved (`OQ-01`).
- Scope fence: declared `scope_paths` are `tests/support.py`, `tests/conformance_matrix.py`, `tests/test_run_init.py`, `tests/test_shared_flag_honored.py`, `tests/test_status_set.py`, `tests/test_index_check_agent_records.py`, `tests/test_oc_runipd.py`, and `tests/test_merge_conflict_sendback.py`. Any out-of-scope edit must be justified at finalize with `--scope-reason`; any declared path left unmodified must be acknowledged with `--scope-ack`.
- Honesty rule: you MUST paste the actual runner output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 49sem-geh94 -- <paths>` (verify `git diff --cached --name-only` when troubleshooting), and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker MUST NOT call it; in a standalone session, run `aw ipd finalize 49sem-geh94 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).

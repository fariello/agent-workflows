---
id: 79xez-nug49
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/79xez-nug49.jsonl; use `aw show 79xez-nug49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize test_research_index_name_fm_mismatch, test_orchestrator_status_gate, and test_runfresh_end_to_end fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate high-leverage test-fixture subprocess bottlenecks across three previously unoptimized Wave 7 target files without weakening any assertion or real-subprocess contract:

1. `tests/test_research_index_name_fm_mismatch.py` (ranked #8 in backlog `46fuz-mey44` at 19.06s across 7 tests; 17.92s isolated on current HEAD): replace per-test `init_repo`, subprocess `aw install`, two subprocess `aw research new` calls, and subprocess `aw research index` in `setUp` with one worker-cached installed-and-seeded repository template built in an isolated environment (`tests/support.py::register_process_tempdir`, cloned via `copy_function=shutil.copy`). Route `_check()` and the in-test `research index` call through `tests/support.py::run_cli_inproc`, while keeping one real `tests/support.py::run_cli` subprocess smoke check in `test_clean_untouched_files`.
2. `tests/test_orchestrator_status_gate.py` (ranked #10 in backlog `46fuz-mey44` at 18.78s across 11 `>= 0.5s` tests out of 13 `def test_*` methods; 16.85s across 10 `>= 0.5s` tests isolated on current HEAD, including 7.75s in `test_e05_backward_pairs_message_requirement_and_approval_withdrawn`): replace ~25 per-case `git init` and `git config` spawns in `_init_repo` with a worker-cached base template built on `tests/support.py::clone_template_git_repo`. Route `_run_cli` (~45 cold `python3 -m agent_workflows` spawns) through `tests/support.py::run_cli_inproc`, while keeping `test_scaffold_orchestrator_dry_run_emits_draft` as a real `subprocess.run` smoke test.
3. `tests/test_runfresh_end_to_end.py` (ranked #9 in backlog `46fuz-mey44` at 18.78s across 6 tests; 19.23s isolated on current HEAD): add the missing policy/version early-exit guard at the top of `_FAKE_HOST_SCRIPT` so `agent_workflows/runners/oc.py::observe_opencode_policy`'s `--version` and `debug config` probes no longer execute bogus `ipd_schema.py` edits and `git commit`s. Compute `_get_prepare_only_options` via `tests/support.py::run_cli_inproc` on a lightweight seeded repository instead of a full second `make_runfresh_fixture` and cold subprocess (saving ~2.5s across `oc` and `agy`), cache per-`(setid, orch_id6, child_id6, mutate_active)` committed fixtures on top of `_get_runfresh_base_template`, and compile missing or stale `.pyc` files in-process (`workers=1`) without multiprocessing pool startup. Keep all real `os.execv` restart and linter-drift subprocess runs 100% intact.

Back all three test files with three post-commit `tools/mutation_probe.py` checks. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff7` (orchestrated by `42tus-fij77`), graduating backlog item `46fuz-mey44`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Cache seeded repo template and use in-process CLI in `tests/test_research_index_name_fm_mismatch.py`

- [ ] E-01 Capture pre-edit baseline timings for all three target files, then optimize `tests/test_research_index_name_fm_mismatch.py` without deleting any test or assertion:
  1. Before editing any file, run `python3 -m pytest -m "" --durations=0` individually on `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py` on the unmodified base commit and record each pass summary, wall-clock duration, and `>= 0.5s` call-duration sum for `V-01`, `V-02`, and `V-03`.
  2. In `tests/test_research_index_name_fm_mismatch.py`, build one worker-cached installed-and-seeded repository template (`_get_research_mismatch_template()`, registered via `tests/support.py::register_process_tempdir` with a cache-reset callback) inside a template temporary root `tpl_root`: initialize `tpl_repo` via `support.init_repo`, construct an isolated template `env` (`HOME=str(tpl_root)`, `XDG_CONFIG_HOME=str(tpl_root / ".config")`, `AW_NO_REEXEC="1"`, with `AW_HOME` popped so `aw install` never writes to the host `<AW_HOME>/config/registry.json`), run `support.run_cli_inproc(["install", ".", "-y", "--preset", "private-target"], cwd=tpl_repo, env=tpl_env)`, create the two research docs (`plaindoc` and `modeldoc` with `--model gpt56`) via `support.run_cli_inproc(["research", "new", ...], cwd=tpl_repo, env=tpl_env)`, and run `support.run_cli_inproc(["research", "index"], cwd=tpl_repo, env=tpl_env)`. Check `returncode == 0` on every template-build call (raising `RuntimeError` with stdout/stderr on failure before storing the cache entry).
  3. In `ResearchIndexNameFmMismatchTests.setUp`, clone that cached template into `self.repo_dir` via `shutil.copytree(..., symlinks=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`, isolate `HOME` and `XDG_CONFIG_HOME` to `self.tmp_dir` (and pop `AW_HOME` from `self.env`), and locate `self.plain_file` and `self.model_file`.
  4. Route `_check()` and the `research index` call in `test_clean_model_on_name_without_model_facet` through `support.run_cli_inproc` with `self.env`, while retaining one real `support.run_cli("research", "index", "--check", cwd=self.repo_dir, env=self.env)` subprocess smoke check inside `test_clean_untouched_files` so end-to-end subprocess Command-Line Interface (CLI) wiring remains verified. Preserve every existing test method (7 at authoring) and every assertion intact.
  - Depends on: none
  - Expected outcome: Every collected test in `tests/test_research_index_name_fm_mismatch.py` (re-derived against the `E-01` baseline; 7 at authoring) passes with 0 failures, zero deleted tests or assertions, one real subprocess smoke check preserved, host `<AW_HOME>` untouched, and a measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 2: Cache base repo template and use in-process CLI in `tests/test_orchestrator_status_gate.py`

- [ ] E-02 Optimize `_init_repo` and `_run_cli` in `tests/test_orchestrator_status_gate.py` without deleting any test or assertion:
  1. In `tests/test_orchestrator_status_gate.py`, replace per-case `git init` and `git config` subprocess calls inside `_init_repo` with a worker-cached base repository template built on `tests/support.py::clone_template_git_repo(..., with_commit=False)` plus `.aw/records/plans/{pending,executed}` directories and `_chain.write_metadata_schema(tpl, 2)` (registered via `tests/support.py::register_process_tempdir` with a cache-reset callback and cloned via `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, copy_function=shutil.copy, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`).
  2. Route `_run_cli(repo, args)` through `tests/support.py::run_cli_inproc([*args, "--dir", str(repo)], cwd=repo)` (updating the return type annotation from `subprocess.CompletedProcess[str]` to `tests/support.py::RunResult` and preserving `.returncode`, `.stdout`, and `.stderr` identically), while keeping `TestOrchestratorStatusGate::test_scaffold_orchestrator_dry_run_emits_draft` invoking a real `subprocess.run(["python3", "-m", "agent_workflows", ...])` smoke test so subprocess CLI wiring remains verified.
  3. Preserve every existing test method (13 `def test_*` methods at authoring; 11 were `>= 0.5s` in backlog `46fuz-mey44`), all 4 forward targets, all 9 backward pairs, terminal-reopen refusal, `--agent` schema/leak validation, and every assertion 100% intact.
  - Depends on: E-01
  - Expected outcome: Every collected test in `tests/test_orchestrator_status_gate.py` (re-derived against the `E-01` baseline; 13 at authoring) passes with 0 failures, zero deleted tests or assertions, real subprocess smoke coverage preserved, and a measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 3: Fix `_FAKE_HOST_SCRIPT` probe bug and optimize template/prepare-only setup in `tests/test_runfresh_end_to_end.py`

- [ ] E-03 Eliminate bogus policy-probe mutations, cold `--prepare-only` subprocesses, and redundant template compilation/commits in `tests/test_runfresh_end_to_end.py` while keeping all real `os.execv` restart and linter-drift subprocesses intact:
  1. In `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT`, add the standard early exit before any repository mutation when invoked without `"--"` or `"-p"` (`if not any(flag in args for flag in ("--", "-p")): sys.stdout.write("{}\n"); sys.stdout.flush(); sys.exit(0)`), preventing `agent_workflows/runners/oc.py::observe_opencode_policy`'s `--version` and `debug config` calls from executing bogus `ipd_schema.py` edits and extra `git commit`s.
  2. In `tests/test_runfresh_end_to_end.py::_build_runfresh_base_template`, replace the 4-worker `compileall.compile_dir(..., workers=workers)` multiprocessing pool with a single in-process `compileall.compile_dir(str(tpl / "agent_workflows"), quiet=1, workers=1)` call so forkserver startup overhead and Python 3.14 `<stdin>`/multiprocessing issues are eliminated while both missing and stale `.pyc` files (such as a source file mutated in place by `tools/mutation_probe.py`) are reliably refreshed and up-to-date `.pyc` files are skipped. Keep `shutil.copy2` (default) when copying `agent_workflows/` so `.pyc` mtimes stay valid.
  3. In `tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests._get_prepare_only_options`, compute `state['options']` via `tests/support.py::run_cli_inproc` on a lightweight temporary repository built on `tests/support.py::clone_template_git_repo(..., with_commit=True, branch="main")` seeded with the approved orchestrator and child plans, review records, and passing coverage record (matching `make_runfresh_fixture` so `agent_workflows/runner_shared.py::_initialize_run_core_once`'s `inferred_actions` resolves `"execute"` and freezes identical `state["options"]`, without copying the 268-file `agent_workflows/` tree or spawning a cold Python subprocess). Strip driver environment variables (`AW_NO_REEXEC`, `AW_REEXEC_FROM`, `AW_EXECUTION_ROLE`, `AW_PINNED_CHILD`, `AW_PIN_KEEP_ROOT`, `AW_NO_DRIVER_RESTART`) from the `env` passed to `run_cli_inproc` without adding `light_repo` to `PYTHONPATH`, patch `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` for the in-process call with a worker-cached fresh-copy wrapper (matching `tests/test_production_fix_it.py::_cached_detect_host_capabilities`), and return a deep copy with the host executable path updated to `str(fake_host)` identically to the prior cache.
  4. In `tests/test_runfresh_end_to_end.py::make_runfresh_fixture`, cache per-`(setid, orch_id6, child_id6, mutate_active)` committed fixture templates on top of `_get_runfresh_base_template()` (passing `env=tests/support.py::clean_git_env()` to the template's `git add` and `git commit` calls, and registering each template root via `register_process_tempdir` with a cache-reset callback in `_reset_runfresh_caches`) so repeated calls for the same host (`restart_enabled` and `restart_disabled` share `(rfoc, orcoc1, chdoc1, False)` and `(rfagy, oragy1, chagy1, False)`) clone an isolated fixture via `shutil.copytree(..., symlinks=True, dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` and return `(fixture, fake_host, orch_path, child_path)` re-rooted inside `fixture` (never pointing into the cached template). Keep every existing test method (6 at authoring, including `test_e01_pre_run_linter_drift`, `test_e02_oc_restart_enabled`, `test_e02_oc_restart_disabled`, `test_e02_agy_restart_enabled`, `test_e02_agy_restart_disabled`, and `test_e05_nested_call_pin_reestablished_after_exec`) executing real driver / `os.execv` / `ipd lint` subprocesses with every assertion intact.
  - Depends on: E-01
  - Expected outcome: Every collected test in `tests/test_runfresh_end_to_end.py` (re-derived against the `E-01` baseline; 6 at authoring) passes with 0 failures, zero deleted tests or assertions, real `os.execv` restart and linter-drift subprocess verification intact, and measurable wall-clock and `>= 0.5s` call-duration reduction compared to the `E-01` baseline.
  - Execution state: pending

### Task group 4: Verify timings and types, commit, and run post-commit mutation probes

- [ ] E-04 Verify all checks before committing, commit the green edits, and run post-commit mutation probes:
  1. Run `python3 -m mypy agent_workflows`, same-host post-edit `python3 -m pytest -m "" --durations=0` timings on all three target files (`tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py`), and bare `python3 -m pytest` (core merge gate).
  2. Commit the green edits across the three declared test files via `aw commit 79xez-nug49 -- tests/test_research_index_name_fm_mismatch.py tests/test_orchestrator_status_gate.py tests/test_runfresh_end_to_end.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree).
  3. Run the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04` against that committed `HEAD` and verify `"head"` matches `git rev-parse HEAD`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all three target files pass with 0 failures and measured reductions against the `E-01` baselines, the green edits are committed cleanly via `aw commit`, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Profiling on current HEAD measured:
  - `tests/test_research_index_name_fm_mismatch.py`: 17.92s across 7 tests (19.06s in backlog `46fuz-mey44` at `4a2132d67`), ~2.56s per test because `setUp` runs 4 cold subprocesses (`aw install`, 2x `aw research new`, `aw research index`) plus `_check()` spawns a 5th subprocess on every test;
  - `tests/test_orchestrator_status_gate.py`: 16.85s across 10 tests `>= 0.5s` out of 13 `def test_*` methods (18.78s across 11 `>= 0.5s` tests in backlog `46fuz-mey44`), dominated by `test_e05_backward_pairs_message_requirement_and_approval_withdrawn` (7.75s) running 10 `git init`s and 19 cold `python3 -m agent_workflows` subprocesses; and
  - `tests/test_runfresh_end_to_end.py`: 19.23s across 6 tests (18.78s in backlog `46fuz-mey44`), where `_FAKE_HOST_SCRIPT` lacked a policy/version early-exit (causing `fake_agent --version` to edit `ipd_schema.py` and run `git commit -qm "child turn executed"`), `_get_prepare_only_options` built a full duplicate 268-file repo + cold subprocess (1.28s per host), `_build_runfresh_base_template` spawned a 4-worker `compileall` pool, and `make_runfresh_fixture` rebuilt identical per-host commits for `restart_enabled` and `restart_disabled`.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_research_index_name_fm_mismatch.py::ResearchIndexNameFmMismatchTests.setUp` runs `init_repo` and four cold `aw` CLI subprocesses on every test (17.92s across 7 identical-fixture tests). |
| F-02 | High | Low | Performance | `tests/test_orchestrator_status_gate.py` runs ~25 fresh `git init`s and ~45 cold `python3 -m agent_workflows` subprocesses (16.85s; 7.75s in `test_e05_backward_pairs...` alone). |
| F-03 | High | Low | Performance / QA | `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT` mutates `ipd_schema.py` and commits during `--version` / `debug config` policy probes; `_get_prepare_only_options` copies `agent_workflows/` and spawns cold subprocesses (~2.5s); and `make_runfresh_fixture` re-commits identical per-host fixtures. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    B["E-01 step 1: Capture pre-edit --durations=0 baselines for all 3 target files"] --> R1["E-01: tests/test_research_index_name_fm_mismatch.py (isolated cached template + run_cli_inproc + 1 subprocess smoke check)"]
    B --> R2["E-02: tests/test_orchestrator_status_gate.py (cached base template + run_cli_inproc + scaffold subprocess smoke test)"]
    B --> R3["E-03: tests/test_runfresh_end_to_end.py (early-exit policy probes + workers=1 compile + inproc --prepare-only + cached fixture templates)"]
    R1 --> V["E-04: Verify mypy, bare pytest, and before/after timings; commit; run 3 mutation probes"]
    R2 --> V
    R3 --> V
```

1. **`tests/test_research_index_name_fm_mismatch.py` (Remediation Risk: Low):** Cache one installed-and-seeded repository template per worker in an isolated `HOME`/`XDG_CONFIG_HOME` environment (with `AW_HOME` popped and setup returncodes verified) via `register_process_tempdir`, clone with `copy_function=shutil.copy`, and use `run_cli_inproc` for `_check()` and the in-test `research index` call while retaining one real `support.run_cli` subprocess smoke check in `test_clean_untouched_files`.
2. **`tests/test_orchestrator_status_gate.py` (Remediation Risk: Low):** Cache one base repository template via `clone_template_git_repo` + `register_process_tempdir`, clone with `copy_function=shutil.copy`, and route `_run_cli` through `run_cli_inproc` (returning `support.RunResult`) while keeping `test_scaffold_orchestrator_dry_run_emits_draft` as a real subprocess test.
3. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Add the policy/version early-exit guard to `_FAKE_HOST_SCRIPT`, replace `compileall.compile_dir(..., workers=workers)` with in-process `compileall.compile_dir(..., quiet=1, workers=1)`, compute `_get_prepare_only_options` via `run_cli_inproc` on a lightweight seeded repo with stripped driver `AW_*` env vars and worker-cached `detect_host_capabilities`, and cache per-`(setid, orch_id6, child_id6, mutate_active)` committed fixture templates (re-rooting returned paths inside `fixture`) while keeping all real `os.execv` and linter-drift subprocess tests intact.
4. **Verify, commit, and run mutation probes (Remediation Risk: Low):** Verify `mypy`, bare `python3 -m pytest`, and same-host before/after `--durations=0` timings; commit all three test files via `aw commit`; and run three post-commit `tools/mutation_probe.py` checks against committed `HEAD`.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff7` Order 07 (`57vex-wix23`).
  - Carrier: 57vex-wix23

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py` and zero production files.
- Under-scope: none. Covers backlog `46fuz-mey44` target files #8, #9, and #10 completely, backed by three post-commit mutation probes.

## Required tests / validation

- Same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0` pass outputs, wall-clock timings, and `>= 0.5s` call-duration sums for `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py`, plus `git diff` confirming zero deleted tests or assertions and zero code-pinning checks.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes test fixtures and fixes a fake-host test-script early-exit bug without changing production code, specifications, or user documentation.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Set `testeff6` establish all fixture-caching, subprocess smoke-test retention, non-weakening, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_research_index_name_fm_mismatch.py` outputs confirming 0 failures, matching re-derived pre-edit and post-edit collected/passed test counts (7 at authoring as context only), and a measurable wall-clock and `>= 0.5s` call-duration reduction; plus `git diff tests/test_research_index_name_fm_mismatch.py` confirming zero deleted tests or assertions, isolated `HOME`/`XDG_CONFIG_HOME` (and popped `AW_HOME`) with checked setup returncodes in `_get_research_mismatch_template()`, preserved real `support.run_cli` subprocess smoke verification of `research index --check` (pointer: `test_clean_untouched_files`), and zero code-pinning checks.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_orchestrator_status_gate.py` outputs confirming 0 failures, matching re-derived pre-edit and post-edit collected/passed test counts (13 `def test_*` methods at authoring as context only), and a measurable wall-clock and `>= 0.5s` call-duration reduction; plus `git diff tests/test_orchestrator_status_gate.py` confirming zero deleted tests or assertions, preserved forward/backward/terminal/agent-schema gate coverage and real `subprocess.run` smoke verification of `ipd scaffold --kind orchestrator` (pointer: `test_scaffold_orchestrator_dry_run_emits_draft`), and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual same-host pre-edit (`E-01`) and post-edit (`E-04`) `python3 -m pytest -m "" --durations=0 tests/test_runfresh_end_to_end.py` outputs confirming 0 failures, matching re-derived pre-edit and post-edit collected/passed test counts (6 at authoring as context only), and a measurable wall-clock and `>= 0.5s` call-duration reduction; plus `git diff tests/test_runfresh_end_to_end.py` confirming zero deleted tests or assertions, preserved real `os.execv` restart and linter-drift subprocess execution, policy-probe early exit in `_FAKE_HOST_SCRIPT`, in-process `compileall.compile_dir(..., quiet=1, workers=1)`, lightweight in-process `--prepare-only` with stripped driver `AW_*` env vars and cached `detect_host_capabilities`, re-rooted cached fixture paths, and zero code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `tools/mutation_probe.py` runs:
    1. `python3 tools/mutation_probe.py agent_workflows/research_index.py::check_drift --op raise --format json -- -n auto -m "" tests/test_research_index_name_fm_mismatch.py`,
    2. `python3 tools/mutation_probe.py agent_workflows/status_set.py::run_set_command --op raise --format json -- -n auto -m "" tests/test_orchestrator_status_gate.py`, and
    3. `python3 tools/mutation_probe.py agent_workflows/runner_shared.py::restart_decision --op return-none --format json -- -n auto -m "" tests/test_runfresh_end_to_end.py`,
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 79xez-nug49 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 79xez-nug49 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 79xez-nug49 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

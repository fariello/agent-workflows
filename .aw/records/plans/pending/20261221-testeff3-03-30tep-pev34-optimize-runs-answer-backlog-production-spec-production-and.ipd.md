---
id: 30tep-pev34
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/30tep-pev34.jsonl; use `aw show 30tep-pev34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize runs-answer, backlog-production, spec-production, and production-correction-turn suites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce subprocess and per-test git-setup overhead across four slow runner and command-line interface (CLI) suites outside Wave 2 (`tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`) using `tests/support.py::run_cli_inproc`, `tests/support.py::clone_template_git_repo`, and `tests/support.py::inproc_pinned_cli` (added by Order 02 `48nes-neh55`) without weakening defect detection. This Implementation Plan Document (IPD) is Order 03 of plan Set `testeff3` (orchestrated by `77meg-kiq16`), implementing Wave 3 thorough-suite speedup work for backlog item `38fax-dub38`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate `tests/test_runs_answer.py` onto cached templates and `run_cli_inproc`

- [ ] E-01 Optimize `tests/test_runs_answer.py`: replace per-test `git init`, `git config`, and initial `git commit` inside `_create_test_repo` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo`. Migrate eligible `_run_cli` invocations (60 subprocess calls in the baseline) onto `tests/support.py::run_cli_inproc` (passing `cwd=repo`, `input=input_str`, and scrubbed `CI`/`AW_NONINTERACTIVE` environment overrides, returning a compatible result object). Preserve at least one real subprocess CLI boundary test (such as the live-run barrier integration test) to verify real process invocation and argument parsing end to end.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_runs_answer.py` pass with 0 failures, identical assertions (including ANSI color/plain output, interactive stdin handling, `--agent` schema validation, and live-run barrier), and a substantial wall-clock reduction from the 22.04s baseline.
  - Execution state: pending

### Task group 2: Optimize backlog-production, spec-production, and production-correction-turn suites

- [ ] E-02 Optimize `tests/test_backlog_production.py`: replace `_make_test_repo`'s per-test `copy_template_repo` + `RecordBuilder.release` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo` (with `metadata_schema: 2`, `README.md`, and planned release `rel001` already committed). Migrate eligible direct `python -m agent_workflows backlog set` calls in unit tests (such as `TestBacklogProductionUnitE10`) onto `tests/support.py::run_cli_inproc`. Enter `tests/support.py::inproc_pinned_cli()` (added by `48nes-neh55`) in the end-to-end production test classes (`TestBacklogProductionE07`, `TestBacklogProductionE08`, and `TestBacklogProductionE09`, unwound via `addCleanup`) and patch `agent_workflows.runner_shared.start_suite_baseline` where suite-baseline execution is not under test. Preserve all host-pair (`oc` and `agy`), rollback, and verifier assertions.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_backlog_production.py` pass with 0 failures, identical coverage of E-07 through E-10 across both hosts, and measurable wall-clock reduction from the 21.06s baseline.
  - Execution state: pending

- [ ] E-03 Optimize `tests/test_spec_production.py`: replace `_make_test_repo`'s per-test `copy_template_repo` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo`. Migrate eligible direct `python -m agent_workflows` helper calls onto `tests/support.py::run_cli_inproc`. Enter `tests/support.py::inproc_pinned_cli()` in the end-to-end spec-production test classes (unwound via `addCleanup`) while preserving all host-pair (`oc` and `agy`), `run_suite_check` non-invocation checks, and verifier assertions.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_spec_production.py` pass with 0 failures, identical coverage across both hosts, and measurable wall-clock reduction from the 17.68s baseline.
  - Execution state: pending

- [ ] E-04 Optimize `tests/test_production_correction_turn.py`: replace `_make_test_repo`'s per-test `copy_template_repo` + `git add` + `git commit` with a per-worker cached committed base repository template built on `tests/support.py::clone_template_git_repo`. Enter `tests/support.py::inproc_pinned_cli()` in `TestProductionCorrectionTurn.setUp` (unwound via `addCleanup`) and patch `agent_workflows.runner_shared.start_suite_baseline` where not under test. Preserve all eight correction-turn and review-orchestrator scenarios (`E-01` through `E-05`) across both hosts (`oc` and `agy`).
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_production_correction_turn.py` pass with 0 failures, identical coverage of `test_e03_review_orchestrator_fixed_and_exhausted` and sibling cases across both hosts, and measurable wall-clock reduction from the 18.90s baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings, and run post-commit mutation probes

- [ ] E-05 Commit the `E-01` through `E-04` edits via `aw commit 30tep-pev34 -- tests/test_runs_answer.py tests/test_backlog_production.py tests/test_spec_production.py tests/test_production_correction_turn.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Run `python3 -m mypy agent_workflows`, measure before-and-after `python3 -m pytest -m ""` timings across all four files, and run post-commit `tools/mutation_probe.py` against four representative production targets: (1) `agent_workflows/question_inbox.py::write_answer` (`--op return-none`) against `tests/test_runs_answer.py`, (2) `agent_workflows/production_checks.py::backlog_graduate_count` (`--op return-none`) against `tests/test_backlog_production.py`, (3) `agent_workflows/production_checks.py::spec_plan_count` (`--op return-none`) against `tests/test_spec_production.py`, and (4) `agent_workflows/runner_shared.py::production_set_retry_decision` (`--op return-none`) against `tests/test_production_correction_turn.py`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, all four suites show measurable wall-time reductions with 0 failures, and all four post-commit `tools/mutation_probe.py` runs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Static analysis and profiling of the four target files showed: `tests/test_runs_answer.py` spawns 60 `subprocess.run([sys.executable, "-m", "agent_workflows", ...])` calls plus per-test `git init` and `git commit` (`_create_test_repo`); `tests/test_backlog_production.py` spawns 41 `subprocess.run` calls (including `_run_backlog_setter` pinned Python subprocesses taking 0.81s per test) and 19 commits; `tests/test_spec_production.py` spawns 54 `subprocess.run` calls and 23 commits; `tests/test_production_correction_turn.py` spawns 23 `subprocess.run` calls and 10 commits (`test_e03_review_orchestrator_fixed_and_exhausted` at 6.92s).
- Order 02 (`48nes-neh55`) introduces the opt-in `tests/support.py::inproc_pinned_cli` seam; this plan depends on `executed:48nes-neh55` so the seam is guaranteed on `HEAD` before execution begins.
- `tests/support.py::run_cli_inproc` accepts `input=str`, `cwd`, `env`, and `env_overrides`, and restores `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` in a `finally` block.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so `E-01` through `E-04` must be committed before running `E-05`.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `tests/test_runs_answer.py` (22.04s) invokes `python3 -m agent_workflows` as a subprocess 60 times and runs `git init` plus `git commit` on every test instead of using `tests/support.py::run_cli_inproc` and a worker-cached committed template repository. |
| F-02 | Medium | Low | Performance | `tests/test_backlog_production.py` (21.06s), `tests/test_spec_production.py` (17.68s), and `tests/test_production_correction_turn.py` (18.90s) repeat base-repository setup commits per test and spawn cold pinned Python subprocesses (`_run_backlog_setter`, `_run_spec_setter`, `demote_outcome`, `rereview_outcome`) on every production and correction turn. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Migrate test_runs_answer.py onto cached template and run_cli_inproc"] --> E5["E-05: Commit changes, measure timings, run mypy, and run 4 mutation probes"]
    E2["E-02: Migrate test_backlog_production.py onto cached template and inproc_pinned_cli"] --> E5
    E3["E-03: Migrate test_spec_production.py onto cached template and inproc_pinned_cli"] --> E5
    E4["E-04: Migrate test_production_correction_turn.py onto cached template and inproc_pinned_cli"] --> E5
```

1. **`tests/test_runs_answer.py` (Remediation Risk: Low):** Cache the base committed repository per worker on `clone_template_git_repo` and switch eligible `_run_cli` calls to `tests/support.py::run_cli_inproc`, retaining at least one real subprocess boundary test.
2. **`tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` (Remediation Risk: Low):** Cache each module's committed base fixture repository per worker on `clone_template_git_repo`, migrate eligible direct CLI calls to `run_cli_inproc`, and enable `tests/support.py::inproc_pinned_cli()` in end-to-end production and correction-turn test classes.
3. **Commit, timing, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify before/after `pytest -m ""` timings and `mypy`, and run all four post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/support.py::inproc_pinned_cli` implementation: owned by prerequisite Set `testeff3` Order 02 (`48nes-neh55`).
  - Carrier: 48nes-neh55
- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff3` Order 06 (`17fej-puq13`).
  - Carrier: 17fej-puq13

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 4 target test files (`tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`) and zero production files.
- Under-scope: none. Covers backlog `38fax-dub38` items #15, #16, #18, and #20 with post-commit `tools/mutation_probe.py` proof on every file.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`.
- `python3 -m mypy agent_workflows` (0 issues).
- Four post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal test fixtures and CLI invocations only; no production behavior, specs, or user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38`, Order 02 (`48nes-neh55`), and executed Set `testeff2` establish all migration patterns and verification requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runs_answer.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, retention of at least one real subprocess boundary test, and measurable speedup from the 22.04s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_backlog_production.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, and measurable speedup from the 21.06s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_spec_production.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, and measurable speedup from the 17.68s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_production_correction_turn.py` pass counts and wall-clock timings confirming 0 failures, identical collected test counts, and measurable speedup from the 18.90s baseline.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-04` commit, `python3 -m mypy agent_workflows` (0 issues), and actual JSON outputs from all four post-commit `python3 tools/mutation_probe.py <target> --op return-none --format json -- -n auto -m "" <test_file>` runs (`agent_workflows/question_inbox.py::write_answer` against `tests/test_runs_answer.py`, `agent_workflows/production_checks.py::backlog_graduate_count` against `tests/test_backlog_production.py`, `agent_workflows/production_checks.py::spec_plan_count` against `tests/test_spec_production.py`, and `agent_workflows/runner_shared.py::production_set_retry_decision` against `tests/test_production_correction_turn.py`) showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 30tep-pev34 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 30tep-pev34 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 30tep-pev34 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

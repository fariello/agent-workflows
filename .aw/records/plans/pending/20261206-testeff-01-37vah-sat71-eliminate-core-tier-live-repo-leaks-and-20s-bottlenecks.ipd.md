---
id: 37vah-sat71
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/37vah-sat71.jsonl; use `aw show 37vah-sat71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Eliminate core-tier live-repo leaks and 20s bottlenecks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Bring the routine core test tier (`python3 -m pytest`, budgeted at 30s) down from `119.36s` to under `20s` by eliminating live-repository scans leaking into core-tier tests and optimizing the 20.25s `test_runner_shared.py` core test, without weakening bug detection.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove live-repo scans from core-tier tests

- [ ] E-01 Stop `attention.render_table` unit-test live-repo fallback and pass an explicit synthetic `repo_root` (or `runs_mode=False`) in `tests/test_attention_priority_blocker.py::PlanReleaseBlockerSurfacingTests::test_plan_release_blocker_renders_blocking_markers` (currently 17.73s isolated / 28.30s under xdist).
  - Depends on: none
  - Expected outcome: `test_plan_release_blocker_renders_blocking_markers` runs in under 0.5s without reading `.aw/records/runs/` or live releases from `REPO_ROOT`, and `attention.render_table` skips expensive live-repo run discovery when `run_map` is explicitly supplied or `runs_mode=False`.
  - Execution state: pending

- [ ] E-02 Isolate `tests/test_json_and_exitcodes.py` (`test_check_exit_codes` 11.55s, `test_status_human_unchanged` 9.15s, `test_status_json_is_valid` 8.64s) onto a minimal temporary fixture repository instead of running `cli.main` against the live repository.
  - Depends on: none
  - Expected outcome: All tests in `tests/test_json_and_exitcodes.py` verify the same JSON envelope, human output, and 0/1/2 exit codes against a tiny tmp repo in under 1.0s total (down from 29.34s).
  - Execution state: pending

- [ ] E-03 Decouple or mark `@pytest.mark.livecorpus` on live-corpus scans inside core-tier files: `tests/test_ipd_lint.py` (`PostTransitionExecutedHistoryTests.test_real_executed_plan_at_post_transition` 7.10s, `ExitCodeTests.test_every_invocation_exits_with_its_documented_code` 7.99s, `ReadinessAttestationTests.test_every_readiness_carrying_plan_in_the_tree_is_attested` 1.86s), `tests/test_ipd_schema.py` (`DensityHeuristicTests.test_executed_conforming_corpus_low_overfire_rate` 2.99s), and `tests/test_local_leaks.py` (`ThisRepoTests.test_this_repo_working_tree_is_clean` 4.89s).
  - Depends on: none
  - Expected outcome: Pure synthetic unit checks remain in the routine core tier (<0.5s each) while whole-repo / live-record corpus checks are marked `@pytest.mark.livecorpus` so they run in `make test-all`, pre-push, and CI rather than bloating the 30s core merge gate.
  - Execution state: pending

### Task group 2: Optimize the 20s core runner test

- [ ] E-04 Profile and optimize `tests/test_runner_shared.py::IntegrationDeferralLadderTests::test_deferred_item_dependency_cascade_and_reconcile` (currently 20.25s in the core tier) by eliminating redundant subprocess/git setup or sleeps while keeping every cascade and reconcile assertion intact.
  - Depends on: none
  - Expected outcome: `test_deferred_item_dependency_cascade_and_reconcile` runs in under 2.0s and passes with identical behavioral assertions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Routine core tier (`python3 -m pytest`) is budgeted at 30s on >=12 CPUs / 6 workers (`pyproject.toml` `[tool.pytest.ini_options]`) and filters with `-m "not slow and not livecorpus"`.
- `@pytest.mark.livecorpus` is the repository's documented marker for tests that walk `.aw/records/` or the live checkout; thorough runs (`make test-all`, pre-push) clear the filter with `-m ''`.
- Behavioral tests only (`GEMINI.md` Rule 6): no `inspect`, `ast`, or source-reading assertions.
- Work in an isolated git worktree under `.aw/worktrees/` and commit through `aw commit`.
- Cite code by SYMBOL (`module.function`) or quoted content rather than bare line numbers (`IPD-C801`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01a | Blocker | Low | Performance / QA | `tests/test_attention_priority_blocker.py::PlanReleaseBlockerSurfacingTests::test_plan_release_blocker_renders_blocking_markers` takes 17.73s isolated (28.30s under xdist) because `agent_workflows/attention.py::render_table` falls back to `resolve_verb_repo_root(None)` when `repo_root is None` and scans the live repo's `.aw/records/runs/` and releases. |
| F-01b | Blocker | Low | Performance / QA | `tests/test_json_and_exitcodes.py` spends 29.34s in the core tier (`test_check_exit_codes` 11.55s, `test_status_human_unchanged` 9.15s, `test_status_json_is_valid` 8.64s) calling `cli.main` against the live repository instead of a synthetic tmp repo. |
| F-01c | High | Low | Performance / QA | Live-repo corpus scans in `tests/test_ipd_lint.py` (16.95s across 3 tests), `tests/test_ipd_schema.py` (2.99s), and `tests/test_local_leaks.py` (4.89s) run un-marked in the routine core tier instead of `@pytest.mark.livecorpus`. |
| F-01d | High | Low | Performance / QA | `tests/test_runner_shared.py::IntegrationDeferralLadderTests::test_deferred_item_dependency_cascade_and_reconcile` consumes 20.25s inside the 30s core tier. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/attention.py` & `tests/test_attention_priority_blocker.py` (Remediation Risk: Low):** In `attention.render_table`, do not invoke `resolve_verb_repo_root(None)` when `runs_mode` is `False` and `run_map` is provided (or when callers pass an explicit synthetic `repo_root`). Update `test_plan_release_blocker_renders_blocking_markers` to pass a tmp `repo_root` (or explicit `run_map={}` / `runs_mode=False`) so it tests marker rendering deterministically without reading live repo releases or runs.
2. **`tests/test_json_and_exitcodes.py` (Remediation Risk: Low):** Build a class-level temporary repository fixture (minimal `.aw/config/project.json` + 1 spec) and pass `--dir <tmp>` (or chdir + isolated `AW_HOME`) in `_run` so `status`, `list-repos`, and `check specs` exercise the real CLI code paths in milliseconds.
3. **`tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_local_leaks.py` (Remediation Risk: Low):** Tag whole-repo/live-record scans (`test_real_executed_plan_at_post_transition`, `test_every_readiness_carrying_plan_in_the_tree_is_attested`, `test_executed_conforming_corpus_low_overfire_rate`, `test_this_repo_working_tree_is_clean`) with `@pytest.mark.livecorpus`, and update `ExitCodeTests.test_every_invocation_exits_with_its_documented_code` to lint synthetic fixture files instead of scanning `SOURCE_PLANS`.
4. **`tests/test_runner_shared.py` (Remediation Risk: Low):** Profile `test_deferred_item_dependency_cascade_and_reconcile`, replace unnecessary heavy setup or repeated subprocess work with lighter deterministic fixtures while preserving every cascade, dependency, and reconciliation assertion.

## Deferred / out of scope (with reason)

- Shared `run_cli_inproc` and `clone_template_git_repo` test infrastructure: owned by Order 02 (`49sem-geh94`).
- Cutover/migration test retirement and consolidation: owned by Order 03 (`23qaj-keg13`).

## Scope check

- Over-scope: none. Only touches the exact 7 files identified in the core-tier `--durations=25` profile.
- Under-scope: none for core-tier budget recovery.

## Required tests / validation

- Run targeted tests on all modified files with `-m ""` (so `@pytest.mark.livecorpus` tests also execute and pass).
- Run `python3 -m pytest` (bare core tier) and confirm 0 failures and wall time under 30s (target <20s).
- Run `python3 -m mypy agent_workflows` and confirm 0 issues.

## Spec / documentation sync

N/A: test isolation and an internal fast-path guard in `attention.render_table` do not change user-facing CLI contracts or documented behavior.

## Open questions

### OQ-01: Should `attention.render_table` preserve `repo_root=None` auto-discovery for CLI callers?

- Blocking: no
- Status: resolved
- Owner: `37vah-sat71`
- Resolution or deferral rationale: Yes. Keep `repo_root=None` auto-discovery for interactive CLI callers where `repo_root` is omitted and live run/release lookup is needed, while ensuring explicit `repo_root` or `run_map={}` with `runs_mode=False` skips live-repo probing, and passing a synthetic `repo_root` in unit tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_attention_priority_blocker.py --durations=5 -o addopts="" -p no:xdist` output showing `test_plan_release_blocker_renders_blocking_markers` passes in `< 0.5s` (down from `17.73s`) plus `tests/test_attention.py` passing cleanly.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_json_and_exitcodes.py --durations=10 -o addopts="" -p no:xdist` output showing all tests pass in `< 1.5s` total (down from `29.34s`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` output showing all livecorpus and unit tests still pass, AND paste `python3 -m pytest --durations=15` output confirming none of those live-repo scans appear in the routine core run.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest tests/test_runner_shared.py -k test_deferred_item_dependency_cascade_and_reconcile --durations=5 -o addopts="" -p no:xdist` output showing pass in `< 2.0s` (down from `20.25s`), plus bare `python3 -m pytest` passing under 30s and `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 37vah-sat71 --by-human --message ...`) are required before execution. Execute in an isolated git worktree, commit through `aw commit`, and finalize via `aw ipd finalize` after all `V-*` evidence is pasted.

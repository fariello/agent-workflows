---
id: 37vah-sat71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/37vah-sat71.jsonl; use `aw show 37vah-sat71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Eliminate core-tier live-repo leaks and 20s bottlenecks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce the routine core test tier (`python3 -m pytest`, budgeted at 30s on 12 or more CPUs with 6 `pytest-xdist` workers) from `119.36s` to under `20s` without weakening defect detection. This implementation plan document (IPD) is Order 01 of plan Set `testeff` (orchestrated by `67zox-yed93`). It eliminates live-repository scans leaking into core-tier tests across six test files and tightens the `repo_root=None` fallback in `agent_workflows/attention.py::render_table`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove live-repo scans from core-tier tests

- [x] E-01 Tighten `agent_workflows/attention.py::render_table` so it skips `resolve_verb_repo_root(None)` when neither active-run lookup (`include_run and run_map is None`) nor release-version lookup (any item with a non-empty `blocks_release` other than `"-"`) needs a repository root, and pass an explicit empty temporary `repo_root` plus `run_map={}` to all colored `render_board` and `render_table` calls across all four test classes in `tests/test_attention_priority_blocker.py` (preserving the 14-column table layout by keeping `runs_mode=True`). Add a unit test in `tests/test_attention_priority_blocker.py` covering both the fast-path skip and the preserved `repo_root=None` auto-discovery path.
  - Depends on: none
  - Expected outcome: Every test in `tests/test_attention_priority_blocker.py` runs deterministically without probing the live repository's `.aw/state/runs/` or `.aw/records/releases/` (measured at 17.73s isolated / 28.30s under `pytest-xdist` for `test_plan_release_blocker_renders_blocking_markers` before isolation; target under 0.5s for the full file), while `agent_workflows/attention.py::render_table` preserves `repo_root=None` auto-discovery for interactive command-line interface (CLI) callers that need live run or release lookup.
  - Execution state: performed

- [x] E-02 Isolate `tests/test_json_and_exitcodes.py` onto a class-level temporary fixture repository (minimal `.aw/config/project.json` plus one conforming specification under `.aw/records/specs/`) and a separate empty temporary `AW_CONFIG_DIR` directory, running `agent_workflows/cli.py::main` with `AW_CONFIG_DIR` patched in `os.environ` and the working directory changed to the temporary repository (restoring both in `tearDownClass` / `finally`).
  - Depends on: none
  - Expected outcome: All tests in `tests/test_json_and_exitcodes.py` (`test_status_json_is_valid`, `test_list_repos_json_is_valid`, `test_status_human_unchanged`, `test_check_exit_codes`, `test_check_help_states_exit_codes`) verify the exact same JSON envelope, human output, and 0/1/2 exit codes against the isolated temporary repository and empty config without reading developer config or scanning the live repository (down from 29.34s to under 1.5s total).
  - Execution state: performed

- [x] E-03 Mark the four live-repository corpus scans inside core-tier files with `@pytest.mark.livecorpus` (`tests/test_ipd_lint.py::PostTransitionExecutedHistoryTests.test_real_executed_plan_at_post_transition`, `tests/test_ipd_lint.py::ReadinessAttestationTests.test_every_readiness_carrying_plan_in_the_tree_is_attested`, `tests/test_ipd_schema.py::DensityHeuristicTests.test_executed_conforming_corpus_low_overfire_rate`, and `tests/test_local_leaks.py::ThisRepoTests.test_this_repo_working_tree_is_clean`), and update `tests/test_ipd_lint.py::ExitCodeTests.EXITS` Row 2 to pass a nonexistent path inside the synthetic temporary directory (`CONFORMING_ORCHESTRATOR.parent / "does-not-exist.md"`) instead of `REPO_ROOT / "does-not-exist.md"`. Keep `tests/test_local_leaks.py::ThisRepoTests.test_module_source_is_self_clean`, all synthetic planted-leak tests, and `tests/test_ipd_lint.py::ExitCodeTests.test_every_invocation_exits_with_its_documented_code` in the routine core tier.
  - Depends on: none
  - Expected outcome: All four whole-repository corpus scans are deselected from bare `python3 -m pytest` while continuing to run and pass in `make test-all`, pre-push, and continuous integration (CI); `ExitCodeTests.test_every_invocation_exits_with_its_documented_code` stays in the core tier without triggering `agent_workflows/ipd_lint.py::run_lint` to call `orchestrator_readiness.resolve_all_set_memberships(REPO_ROOT)` on the live repository (down from 7.99s to under 0.5s).
  - Execution state: performed

### Task group 2: Remove the live-repo scan from the 20s core runner test

- [x] E-04 Isolate `tests/test_runner_shared.py::IntegrationDeferralLadderTests.test_deferred_item_dependency_cascade_and_reconcile` by replacing the hardcoded `"repo": "."` in its in-memory `state` dictionary with an isolated empty `tempfile.TemporaryDirectory()` path while keeping every `dependency_status`, `cascade_dependency_blocked`, `reconcile_disposition`, and `KNOWN_ITEM_STATUSES` assertion intact.
  - Depends on: none
  - Expected outcome: `test_deferred_item_dependency_cascade_and_reconcile` no longer directs `agent_workflows/runner_shared.py::edge_satisfied` and `resolve_plan_path` at the live repository (down from 20.25s under cold/contended `pytest-xdist` to under 0.5s isolated) and passes with identical behavioral assertions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Routine core tier (`python3 -m pytest`) is budgeted at 30s on 12 or more CPUs / 6 workers (`pyproject.toml` `[tool.pytest.ini_options]`, enforced by `conftest.py::pytest_sessionfinish` unless `cpu_count < 12`, load average exceeds CPU count, or `AW_CORE_BUDGET_ENFORCE=0`) and filters with `-m "not slow and not livecorpus"`.
- `@pytest.mark.livecorpus` is the repository's documented marker for tests that walk `.aw/records/` or the live tracked tree (`pyproject.toml` `[tool.pytest.ini_options]`); thorough runs (`make test-all`, pre-push, CI) clear the filter with `-m ''`.
- `agent_workflows/config.py::config_dir` resolves configuration directories in precedence order `AW_CONFIG_DIR` -> `XDG_CONFIG_HOME` -> `HOME/.config` (not `AW_HOME`). Neither `aw status` nor `aw list-repos` accepts `--dir` (`agent_workflows/cli.py`); both read `config.load()`, and `aw status` falls back to `Path.cwd().resolve()` when no repositories are configured.
- Local-leak scanning of the tracked tree is independently enforced on every commit by the `.pre-commit-config.yaml` `local-leaks` hook (`python3 -m agent_workflows check-local-leaks`) and on every push and pull request by `.github/workflows/local-leaks.yml` (`python -m agent_workflows check-local-leaks .`).
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.
- Work in an isolated git worktree under `.aw/worktrees/` and commit through `aw commit`.
- Cite code by symbol (`path::Symbol` or `path::Class.method`) or quoted content rather than bare line numbers (`IPD-C801`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01a | Blocker | Low | Performance / QA | All four test classes in `tests/test_attention_priority_blocker.py` (`AttentionPriorityBlockerTests`, `PlanReleaseBlockerSurfacingTests`, `GateRefRenderingTests`, `SharedGateRefTests`) call `agent_workflows/attention.py::render_board` or `render_table` with `color=True` and `repo_root=None`. Because `render_table` invokes `resolve_verb_repo_root(None)` unconditionally before checking `include_run`, `run_map`, or `blocks_release`, whichever colored test runs first under `pytest-randomly` scans the live repository's `.aw/state/runs/` (via `_resolve_runs_repo_root`) and `.aw/records/releases/` (measured at 17.73s isolated / 28.30s under `pytest-xdist` on `test_plan_release_blocker_renders_blocking_markers`). |
| F-01b | Blocker | Low | Performance / QA | `tests/test_json_and_exitcodes.py` spends 29.34s in the core tier (`test_check_exit_codes` 11.55s, `test_status_human_unchanged` 9.15s, `test_status_json_is_valid` 8.64s) calling `agent_workflows/cli.py::main` with live developer config (`config.load()`) and `Path.cwd()` pointed at the live repository instead of an isolated temporary repository and `AW_CONFIG_DIR`. |
| F-01c | High | Low | Performance / QA | Four whole-repository corpus scans in `tests/test_ipd_lint.py` (`test_real_executed_plan_at_post_transition` 7.10s, `test_every_readiness_carrying_plan_in_the_tree_is_attested` 1.86s), `tests/test_ipd_schema.py` (`test_executed_conforming_corpus_low_overfire_rate` 2.99s), and `tests/test_local_leaks.py` (`test_this_repo_working_tree_is_clean` 4.89s) run unmarked in the core tier instead of `@pytest.mark.livecorpus`. Separately, `tests/test_ipd_lint.py::ExitCodeTests.EXITS` Row 2 passes `REPO_ROOT / "does-not-exist.md"`, causing `agent_workflows/ipd_lint.py::run_lint` to call `orchestrator_readiness.resolve_all_set_memberships(REPO_ROOT)` on the live repository before checking `path.is_file()` (7.99s). |
| F-01d | High | Low | Performance / QA | `tests/test_runner_shared.py::IntegrationDeferralLadderTests.test_deferred_item_dependency_cascade_and_reconcile` hardcodes `"repo": "."` in `state`, causing `oc_runipd.dependency_status` and `agy_runipd.dependency_status` -> `agent_workflows/runner_shared.py::edge_satisfied` -> `resolve_plan_path` to scan the live repository twice (20.25s under cold/contended `pytest-xdist`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/attention.py` & `tests/test_attention_priority_blocker.py` (Remediation Risk: Low):**
   In `agent_workflows/attention.py::render_table`, compute `active_cols` and `include_run` before the `if repo_root is None:` block. Resolve `resolve_verb_repo_root(None)` only when `(include_run and run_map is None)` or `any(it.blocks_release and it.blocks_release != "-" for it in items)`.

   ```mermaid
   flowchart TD
       A["render_table called"] --> B["Compute active_cols and include_run"]
       B --> C{"repo_root is None?"}
       C -->|No| F["Use caller repo_root"]
       C -->|Yes| D{"Needs runs lookup or blocks_release?"}
       D -->|Yes| E["Call resolve_verb_repo_root(None)"]
       D -->|No| G["Skip live-repo probe (repo_root stays None)"]
       E --> H["Fetch run_map if include_run and run_map is None"]
       F --> H
       G --> H
   ```

   In `tests/test_attention_priority_blocker.py`, create a shared empty temporary directory (`tempfile.TemporaryDirectory`, with no `.git`, `.aw/state/runs`, or `.aw/records/releases`) and pass `repo_root=<tmp_dir>` and `run_map={}` to all colored `render_board` and `render_table` calls in `AttentionPriorityBlockerTests`, `PlanReleaseBlockerSurfacingTests`, `GateRefRenderingTests`, and `SharedGateRefTests`. Do NOT pass `runs_mode=False` to tests whose regex asserts the 14-column layout containing the `Run` column. Add one unit test verifying that `render_table` skips `resolve_verb_repo_root` when `repo_root=None`, `run_map={}` (or `runs_mode=False`), and no item sets `blocks_release`, while still calling `resolve_verb_repo_root` when `repo_root=None`, `runs_mode=True`, and `run_map=None`.

2. **`tests/test_json_and_exitcodes.py` (Remediation Risk: Low):**
   Build a class-level fixture in `JsonAndExitCodesTests.setUpClass` (cleaned up in `tearDownClass`) creating: (a) a minimal temporary repository containing `.aw/config/project.json` (`{"records_backend": "repository"}`) and one conforming spec under `.aw/records/specs/`, and (b) a separate empty temporary directory assigned to `AW_CONFIG_DIR`. In `_run`, patch `os.environ` with `AW_CONFIG_DIR=<tmp_config>` and `chdir` to `<tmp_repo>` (restoring both in a `finally` block). Do NOT pass `--dir` to `status` or `list-repos` (neither subcommand accepts `--dir`); running with isolated `AW_CONFIG_DIR` and `cwd=<tmp_repo>` exercises the real `status`, `list-repos`, and `check specs` CLI paths in milliseconds without reading developer config or the live repository.

3. **`tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_local_leaks.py` (Remediation Risk: Low):**
   Add `@pytest.mark.livecorpus` to the four whole-repository corpus scans:
   - `tests/test_ipd_lint.py::PostTransitionExecutedHistoryTests.test_real_executed_plan_at_post_transition`
   - `tests/test_ipd_lint.py::ReadinessAttestationTests.test_every_readiness_carrying_plan_in_the_tree_is_attested`
   - `tests/test_ipd_schema.py::DensityHeuristicTests.test_executed_conforming_corpus_low_overfire_rate`
   - `tests/test_local_leaks.py::ThisRepoTests.test_this_repo_working_tree_is_clean` (compensating guards remain active on every commit via `.pre-commit-config.yaml` `local-leaks`, on every push/PR via `.github/workflows/local-leaks.yml`, and in `make test-all`; `ThisRepoTests.test_module_source_is_self_clean` and all synthetic planted-leak tests remain in the core tier)

   In `tests/test_ipd_lint.py::ExitCodeTests.EXITS`, keep Row 1 (`CONFORMING_ORCHESTRATOR`, which `tests/support.py::_conforming_orchestrator_path` already materializes in a temporary directory) unchanged, and change Row 2 from `str(REPO_ROOT / "does-not-exist.md")` to `str(CONFORMING_ORCHESTRATOR.parent / "does-not-exist.md")` so `agent_workflows/ipd_lint.py::run_lint` resolves `_plan_repo_root` inside the temporary directory instead of scanning the live repository before checking `path.is_file()`.

4. **`tests/test_runner_shared.py` (Remediation Risk: Low):**
   In `tests/test_runner_shared.py::IntegrationDeferralLadderTests.test_deferred_item_dependency_cascade_and_reconcile`, wrap the test body in `with tempfile.TemporaryDirectory() as repo_td:` and set `"repo": repo_td` instead of `"repo": "."`. Keep every `dependency_status`, `cascade_dependency_blocked`, `reconcile_disposition`, and `KNOWN_ITEM_STATUSES` assertion unchanged.

## Deferred / out of scope (with reason)

- Shared `run_cli_inproc` and `clone_template_git_repo` test helpers in `tests/support.py`: owned by Set `testeff` Order 02 (`49sem-geh94`).
  - Carrier: 49sem-geh94
  - Carrier-Evidence: .aw/records/plans/executed/20261206-testeff-02-49sem-geh94-add-shared-in-process-cli-and-template-git-repo-helpers-and.ipd.md
- Cutover/migration test retirement and consolidation: owned by Set `testeff` Order 03 (`23qaj-keg13`).
  - Carrier: 23qaj-keg13
  - Carrier-Evidence: .aw/records/plans/executed/20261206-testeff-03-23qaj-keg13-retire-and-consolidate-redundant-cutover-migration-tests-and.ipd.md
- Pruning `tests/slow_allowlist.txt` and whole-Set runtime verification: owned by Set `testeff` Order 04 (`80jiy-yox90`), coordinated by orchestrator `67zox-yed93`.
  - Carrier: 80jiy-yox90

## Scope check

- Over-scope: none. Only touches the exact 7 `scope_paths` files identified in the core-tier profile and verified against repository code.
- Under-scope: none for core-tier live-repo leak elimination. Follow-up slow-allowlist pruning is owned by sibling `80jiy-yox90` (Order 04).

## Required tests / validation

- Run isolated timing checks on each modified core test target using `python3 -m pytest ... -o addopts="" -p no:xdist --durations=...` (per `conftest.py` serial timing convention; never pass `-p no:randomly`).
- Run `python3 -m pytest tests/test_attention.py` to confirm no regressions in attention table rendering or CLI auto-discovery.
- Run `python3 -m pytest -m "" tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` so every `@pytest.mark.livecorpus` and synthetic test executes and passes.
- Run `python3 -m pytest --collect-only -q tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` (with default `addopts` marker filter) to verify the 4 `@pytest.mark.livecorpus` tests are deselected from core runs while `ExitCodeTests.test_every_invocation_exits_with_its_documented_code` and `ThisRepoTests.test_module_source_is_self_clean` remain collected.
- Run `aw suite` (core tier) and confirm 0 failures and measurable wall-time reduction from the `119.36s` baseline (per `OQ-02`, whole-Set `< 30s` / `< 20s` enforcement stays with Order 04 `80jiy-yox90` and follow-up backlog item `90kuc-tit99`).
- Run `python3 -m mypy agent_workflows` and confirm 0 issues.

## Spec / documentation sync

N/A: test isolation, `@pytest.mark.livecorpus` tagging of four existing whole-repo corpus scans (whose leak/lint invariants remain enforced by `.pre-commit-config.yaml`, `.github/workflows/local-leaks.yml`, and `make test-all`), and skipping unnecessary `resolve_verb_repo_root(None)` probes in `agent_workflows/attention.py::render_table` do not change user-facing CLI flags, output schemas, or documented behavior.

## Open questions

### OQ-01: Should `attention.render_table` preserve `repo_root=None` auto-discovery for CLI callers?

- Blocking: no
- Status: resolved
- Owner: `37vah-sat71`
- Resolution or deferral rationale: Yes. Keep `repo_root=None` auto-discovery in `agent_workflows/attention.py::render_table` whenever live run lookup (`include_run and run_map is None`) or release-version lookup (any item with a non-empty `blocks_release` other than `"-"`) needs a repository root. Skip `resolve_verb_repo_root(None)` when neither lookup is needed, and pass an explicit empty temporary `repo_root` plus `run_map={}` in `tests/test_attention_priority_blocker.py`.

### OQ-02: How should `V-04(2)` handle the `30s` routine core-tier wall-time ceiling at Order 01?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-06 by the user via /askme: Narrow V-04(2) to aw suite 0 failures + wall-time reduction, accept Order 01. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_attention_priority_blocker.py --durations=10 -o addopts="" -p no:xdist` output showing every test in the file (including the new fast-path/auto-discovery test and `test_plan_release_blocker_renders_blocking_markers`) passes in `< 0.5s` total (down from `17.73s` isolated), AND paste `python3 -m pytest tests/test_attention.py` output showing 0 failures.
  - Observed evidence:
    `python3 -m pytest tests/test_attention_priority_blocker.py --durations=10 -o addopts="" -p no:xdist` -> exit 0:
    `collected 29 items` / `0 unlisted slow tests` / slowest durations: `0.03s call test_superseded_plan_is_not_an_outstanding_release_blocker`, `0.02s call test_pending_plan_is_still_an_outstanding_release_blocker`, `0.02s call test_plans_reader_populates_blocks_release_and_surfaces`, `0.01s call test_render_table_repo_root_auto_discovery_fast_path`, `0.01s call test_release_blocker_marker`, `0.01s call test_table_level_shared_gate_fold` (`test_plan_release_blocker_renders_blocking_markers` < 0.005s) / `29 passed in 0.42s`.
    `python3 -m pytest tests/test_attention.py` -> exit 0: `0 unlisted slow tests` / `93 passed in 5.51s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_json_and_exitcodes.py --durations=10 -o addopts="" -p no:xdist` output showing all tests pass in `< 1.5s` total (down from `29.34s`).
  - Observed evidence:
    `python3 -m pytest tests/test_json_and_exitcodes.py --durations=10 -o addopts="" -p no:xdist` -> exit 0:
    `collected 5 items` / `0 unlisted slow tests` / slowest durations: `0.06s call test_status_json_is_valid`, `0.04s call test_check_exit_codes`, `0.02s setup test_status_json_is_valid`, `0.01s call test_status_human_unchanged` / `5 passed in 0.32s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste (1) `python3 -m pytest -m "" tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` output showing all livecorpus and synthetic tests pass; (2) `python3 -m pytest --collect-only -q tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` output (or grep summary) confirming the four marked livecorpus tests are deselected while `ExitCodeTests::test_every_invocation_exits_with_its_documented_code` and `ThisRepoTests::test_module_source_is_self_clean` remain collected; and (3) `python3 -m pytest tests/test_ipd_lint.py -k test_every_invocation_exits_with_its_documented_code --durations=5 -o addopts="" -p no:xdist` showing pass in `< 0.5s` (down from `7.99s`).
  - Observed evidence:
    (1) `python3 -m pytest -m "" tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` -> exit 0: `0 unlisted slow tests` / `113 passed in 11.98s`.
    (2) `python3 -m pytest --collect-only -q tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_local_leaks.py` -> exit 0: `tests/test_ipd_lint.py: 67`, `tests/test_ipd_schema.py: 25`, `tests/test_local_leaks.py: 9`, `NOTE: 12 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus')`. Full `--collect-only` grep confirms `tests/test_ipd_lint.py::ExitCodeTests::test_every_invocation_exits_with_its_documented_code` and `tests/test_local_leaks.py::ThisRepoTests::test_module_source_is_self_clean` remain collected (`101/113 tests collected (12 deselected) in 0.58s`), while `-m livecorpus --collect-only` lists all four newly marked tests (`test_this_repo_working_tree_is_clean`, `test_executed_conforming_corpus_low_overfire_rate`, `test_every_readiness_carrying_plan_in_the_tree_is_attested`, `test_real_executed_plan_at_post_transition`) among the 12 deselected `livecorpus` tests.
    (3) `python3 -m pytest tests/test_ipd_lint.py -k test_every_invocation_exits_with_its_documented_code --durations=5 -o addopts="" -p no:xdist` -> exit 0: `0.07s call tests/test_ipd_lint.py::ExitCodeTests::test_every_invocation_exits_with_its_documented_code` / `1 passed, 76 deselected in 0.34s`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_runner_shared.py -k test_deferred_item_dependency_cascade_and_reconcile --durations=5 -o addopts="" -p no:xdist` output showing pass in `< 0.5s` (down from `20.25s`); (2) `aw suite` output showing 0 test failures and measurable core-tier wall-time reduction from the `119.36s` baseline (narrowed per `OQ-02`, with whole-Set `< 30s` / `< 20s` enforcement remaining on Order 04 `80jiy-yox90` and backlog item `90kuc-tit99`); and (3) `python3 -m mypy agent_workflows` output reporting 0 issues.
  - Observed evidence:
    (1) PASS: `python3 -m pytest tests/test_runner_shared.py -k test_deferred_item_dependency_cascade_and_reconcile --durations=5 -o addopts="" -p no:xdist` -> exit 0: `0.01s call tests/test_runner_shared.py::IntegrationDeferralLadderTests::test_deferred_item_dependency_cascade_and_reconcile` / `1 passed, 149 deselected in 0.43s`.
    (2) PASS (per `OQ-02`): `aw suite` (6/6 workers, `AW_CORE_BUDGET_ENFORCE=0`) -> exit 0: `3969 passed, 1 skipped, 11 warnings in 64.94s (0:01:04)`, `Host 1-minute load average: 5.76 on 12 CPUs` (down `54.42s` / `45.6%` from the `119.36s` baseline). All six modified test files combined run in `6.90s` (`284 passed in 6.90s`), and none of the seven `scope_paths` appear in the top 10 slowest core tests. (For reference, bare `python3 -m pytest` also had 0 test failures, `3969 passed, 1 skipped in 85.69s` at load `7.95` on 12 CPUs, exiting 1 only on `conftest.py`'s `30.00s` ceiling across 241 out-of-scope core files tracked in `90kuc-tit99`.)
    (3) PASS: `python3 -m mypy agent_workflows` -> exit 0: `Success: no issues found in 230 source files`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 37vah-sat71 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: all resolved (`OQ-01`, `OQ-02`).
- Scope fence: declared `scope_paths` are `agent_workflows/attention.py`, `tests/test_attention_priority_blocker.py`, `tests/test_json_and_exitcodes.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_local_leaks.py`, and `tests/test_runner_shared.py`. Any out-of-scope edit must be justified at finalize with `--scope-reason`; any declared path left unmodified must be acknowledged with `--scope-ack`.
- Honesty rule: you MUST paste the actual runner output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 37vah-sat71 -- <paths>` (verify `git diff --cached --name-only` when troubleshooting), and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker MUST NOT call it; in a standalone session, run `aw ipd finalize 37vah-sat71 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).

---
id: 89sek-bur83
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89sek-bur83.jsonl; use `aw show 89sek-bur83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Scrub driver restart env vars and ignore stale AW_INVOCATION_START_WALL on manual resume

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `19nim-guc50` (`work_kind: bug`, `blocks_release: next`) reports three failures in `tests/test_runner_resume_clears_stop.py` during `aw suite --thorough` on `main` (`b61073951`): `ResumeReconciliationAndStopLevelsTests.test_reconcile_one_item_does_not_bypass_second_indeterminate_item`, `ResumeReconciliationAndStopLevelsTests.test_resume_clears_stale_stop_for_all_four_levels_and_dispatches`, and `ResumeCLIClearsStaleStopTests.test_manual_resume_clears_stale_stop_while_self_restart_preserves`. Commit `a166b272c` switched `agy_runipd.main` and `oc_runipd.main` from `time.time()` to `runner_shared.resolve_invocation_start()`. When a driver self-restarts via `runner_shared.restart_on_new_code_if_needed`, it exports both `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL`. Agent turns and pytest sessions inherit `AW_INVOCATION_START_WALL` because neither boundary scrubs driver-restart environment variables, and `agy_runipd.main` and `oc_runipd.main` honor `AW_INVOCATION_START_WALL` even when `AW_DRIVER_RESTART` is absent. When `AW_INVOCATION_START_WALL` predates the backdated `stop-request.json` file (`time.time() - 60.0`), `runner_stop.clear_stop_request_on_manual_resume` treats the stale stop file as newer than `invocation_started_at` and keeps it on disk.

## Scope

IN: (1) add `runner_shared.DRIVER_RESTART_ENV_VARS` and `runner_shared.scrub_driver_restart_env` in `agent_workflows/runner_shared.py`, apply it in `runner_shared.run_attended_turn`, and gate `AW_INVOCATION_START_WALL` in `runner_shared.resolve_invocation_start` behind `require_restart_env: bool = False` (passed as `True` by `runner_shared.track_startup_timings` and both drivers); (2) scrub driver-restart env vars via `runner_shared.scrub_driver_restart_env` in `agent_workflows/agy_runipd.py` (`run_agy_turn`) and `agent_workflows/oc_runipd.py` (`run_opencode`), and call `runner_shared.resolve_invocation_start(require_restart_env=True)` in both `main` entry points; (3) scrub `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` in `conftest.py` at session import and around each test in `_restore_home_sandbox`; and (4) harden `tests/test_runner_resume_clears_stop.py` with a shared `_manual_resume_env` helper and regression tests covering stale `AW_INVOCATION_START_WALL` on manual resume and the gated `resolve_invocation_start` (E-04), plus agent child-env scrubbing and pytest session scrubbing (E-06). OUT: changing `runner_shared.resolve_invocation_start_mono` default behavior when passed an explicit dict without `AW_DRIVER_RESTART` (preserves `tests/test_statusline_behavior.py` `TestCwdBadgeAndOptionARunId.test_resolve_invocation_start_mono_preserves_script_start`), changing `agent_workflows/suite_cache.py` cache-key env vars, or changing `runner_stop.clear_stop_request_on_manual_resume` mtime comparison semantics.

## Goal

Eliminate driver-restart environment variable leakage across agent-turn and test-session boundaries, and prevent non-restart runner invocations from reading a stale `AW_INVOCATION_START_WALL`, so manual `resume` clears pre-existing `stop-request.json` files reliably and all three failing tests in `tests/test_runner_resume_clears_stop.py` pass under `aw suite --thorough`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared helper, host driver wiring, and pytest boundary scrub

- [x] E-01 In `agent_workflows/runner_shared.py`, define `DRIVER_RESTART_ENV_VARS` (`("AW_DRIVER_RESTART", "AW_INVOCATION_START_WALL")`) and `scrub_driver_restart_env(env)`, call `scrub_driver_restart_env` inside `run_attended_turn` on the child environment from `attended_session.child_env`, add a keyword-only `require_restart_env: bool = False` parameter to `resolve_invocation_start` so that, when it is `True`, `AW_INVOCATION_START_WALL` is read only if `AW_DRIVER_RESTART` is also set to a non-empty value, and pass `require_restart_env=True` inside `track_startup_timings`.
  - Depends on: none
  - Expected outcome: `runner_shared.scrub_driver_restart_env` removes both driver-restart variables in place; `runner_shared.run_attended_turn` scrubs the child env before `run_interactive_session`; `runner_shared.resolve_invocation_start(require_restart_env=True)` ignores `AW_INVOCATION_START_WALL` unless `AW_DRIVER_RESTART` is set, while `resolve_invocation_start_mono({"AW_INVOCATION_START_WALL": ...})` keeps its existing behavior.
  - Execution state: performed

- [x] E-02 In `agent_workflows/agy_runipd.py` and `agent_workflows/oc_runipd.py`, call `runner_shared.scrub_driver_restart_env(child_env)` right after `pinned_child_env()` in `agy_runipd.run_agy_turn` and `oc_runipd.run_opencode`, and pass `require_restart_env=True` to `runner_shared.resolve_invocation_start` in `agy_runipd.main` and `oc_runipd.main`.
  - Depends on: E-01
  - Expected outcome: Neither Antigravity (`agy`) nor OpenCode (`oc`) headless agent turns inherit `AW_DRIVER_RESTART` or `AW_INVOCATION_START_WALL` from a restarted driver, and non-restart `main` invocations ignore any inherited `AW_INVOCATION_START_WALL` for both `clear_stale_stop_request_on_manual_resume` and `track_startup_timings`.
  - Execution state: performed

- [x] E-03 In `conftest.py`, pop `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` from `os.environ` at session import time beside the existing `AW_EXECUTION_ROLE`, `AW_RUN_ID`, and `AW_CONFIG_DIR` scrubs, and also pop both variables before and after each test inside `_restore_home_sandbox`.
  - Depends on: none
  - Expected outcome: Pytest sessions started from a restarted driver or dirty shell never expose `AW_DRIVER_RESTART` or `AW_INVOCATION_START_WALL` to collected tests, and no test that mutates either variable can leak it to subsequent tests in the same worker.
  - Execution state: performed

### Task group 2: Test fixture hardening, regression coverage, and thorough-suite verification

- [x] E-04 In `tests/test_runner_resume_clears_stop.py`, extract `_manual_resume_env()` stripping both `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` and use it to replace every existing `os.environ` comprehension across all three test classes (the single-key `env` comprehensions in `ClearStopRequestHelperTests` that still strip only `AW_DRIVER_RESTART`, and the duplicated two-key `env_manual` comprehensions in `ResumeReconciliationAndStopLevelsTests` and `ResumeCLIClearsStaleStopTests`), add `runner_stop.reset_deferred_request()` to `ResumeCLIClearsStaleStopTests.setUp` and `tearDown`, and add two behavioral regression tests: (a) for both `agy_runipd.main` and `oc_runipd.main`, manual `resume` clears a backdated `stop-request.json` when `os.environ` carries a stale `AW_INVOCATION_START_WALL` (300 seconds in the past) without `AW_DRIVER_RESTART`, while `AW_DRIVER_RESTART=1` plus the same `AW_INVOCATION_START_WALL` preserves it; and (b) direct calls showing `runner_shared.scrub_driver_restart_env` removes both keys from a dict, `runner_shared.resolve_invocation_start(env={"AW_INVOCATION_START_WALL": <300s ago>}, require_restart_env=True)` returns a wall start within a few seconds of now, and the same call with `AW_DRIVER_RESTART="1"` added returns the backdated wall start.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All existing tests in `tests/test_runner_resume_clears_stop.py` pass under both pytest and `python3 -m unittest` even when `AW_INVOCATION_START_WALL` and `AW_DRIVER_RESTART` are set in the launching shell, and regressions (a) and (b) fail on the unpatched base code and pass after E-01 through E-03.
  - Execution state: performed

- [x] E-06 In `tests/test_runner_resume_clears_stop.py`, add the boundary-scrub regression tests: (c) with `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` patched into `os.environ`, call `agy_runipd.run_agy_turn` and `oc_runipd.run_opencode` with the process launcher mocked (reuse the mocking pattern already used for these two functions in `tests/test_commit_run_trailers_env.py`) and call `runner_shared.run_attended_turn` with the interactive-session launcher mocked, then assert neither key is in the environment each mock received; and (d) a pytest-session probe: a probe test that skips unless a marker variable (for example `AW_TEST_DRIVER_RESTART_SCRUB_PROBE=1`) is set and otherwise asserts both keys are absent from `os.environ`, plus a launcher test that runs `[sys.executable, "-m", "pytest", "<this file>::<probe node id>", "-o", "addopts=", "-p", "no:cacheprovider", "-q"]` with `cwd` at the repository root and an `env` carrying the marker, `AW_DRIVER_RESTART=1`, and a backdated `AW_INVOCATION_START_WALL`, and asserts exit code 0 and `1 passed`. The launcher MUST target only the probe node id, never the whole file, because a subprocess that collects the launcher test again recurses without bound.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Regression (c) proves all three agent-launch paths hand the child an environment without either driver-restart variable, and regression (d) proves the repository `conftest.py` removes both variables before any collected test runs; both fail on the unpatched base code and pass after E-01 through E-03, and the launcher test finishes under the 2-second slow-test threshold (measured at review: one test node of this file runs in about 1 second); if it exceeds the threshold, list it in `tests/slow_allowlist.txt` and justify that out-of-fence path with `--scope-reason` at finalize.
  - Execution state: performed

- [x] E-05 Run targeted tests under clean and simulated-leak environments, bare `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-04, E-06
  - Expected outcome: All targeted suites (including `tests/test_runner_resume_clears_stop.py`, `tests/test_driver_restart.py`, `tests/test_runner_startup_timings.py`, `tests/test_statusline_behavior.py`, `tests/test_commit_run_trailers_env.py`, and `tests/test_agent_user_config_containment.py`), the bare core gate, the thorough tier (`make test-all`), and `make typecheck` pass with zero failures, and `aw check all --agent` and `aw sanitize --agent` report no failure or finding introduced by this change; any pre-existing failure or finding is shown to reproduce on the base commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Both `agy_runipd.run_agy_turn` and `oc_runipd.run_opencode` build `child_env` via `runner_shared.pinned_child_env()` (which copies `os.environ`) and already follow an overwrite-or-pop rule for `AW_EXECUTION_ROLE`, `AW_RUN_ID`, `AW_ITEM_ID6`, `AW_CONFIG_DIR`, and `AW_HOME` so inner turns never inherit an outer driver's state (`tests/test_commit_run_trailers_env.py`, `tests/test_agent_user_config_containment.py`).
- `conftest.py` pops runner-exported session variables (`AW_EXECUTION_ROLE`, `AW_RUN_ID`, `AW_ITEM_ID6`, `AW_RUNNER`, `AW_AGENT_MODEL`, `GIT_COMMITTER_NAME`, `GIT_COMMITTER_EMAIL`, `AW_CONFIG_DIR`, `CI`, `AW_NONINTERACTIVE`) at import time and restores sandbox environment state around each test in `_restore_home_sandbox`.
- `make test-serial` (`python3 -m unittest discover -s tests -t .`) does not load `conftest.py`, so `unittest` modules (`tests/test_runner_resume_clears_stop.py`, `tests/test_driver_restart.py`) construct clean manual-resume environments locally.
- Existing test `TestCwdBadgeAndOptionARunId.test_resolve_invocation_start_mono_preserves_script_start` in `tests/test_statusline_behavior.py` calls `runner_shared.resolve_invocation_start_mono({"AW_INVOCATION_START_WALL": repr(t0)})` without `AW_DRIVER_RESTART`, so `resolve_invocation_start(env=...)` must keep honoring explicit `env` calls when `require_restart_env` defaults to `False`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git show a166b272c` on `agent_workflows/agy_runipd.py` (`main`) and `agent_workflows/oc_runipd.py` (`main`) | Commit `a166b272c` replaced `invocation_start_wall = time.time()` with `runner_shared.resolve_invocation_start()`, which reads `AW_INVOCATION_START_WALL` before `cli.get_invocation_start()` and `time.time()`. |
| F-02 | `agent_workflows/runner_shared.py` (`restart_on_new_code_if_needed`) | Self-restart exports both `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` into `env`. |
| F-03 | `agent_workflows/agy_runipd.py` (`run_agy_turn`), `agent_workflows/oc_runipd.py` (`run_opencode`), `agent_workflows/runner_shared.py` (`run_attended_turn`), `conftest.py`, and `tests/test_runner_resume_clears_stop.py` | Neither the agent child-env builders nor `conftest.py` pop `AW_DRIVER_RESTART` or `AW_INVOCATION_START_WALL`. Commit `5079765c0` updated `env_manual` in `ResumeReconciliationAndStopLevelsTests` and `ResumeCLIClearsStaleStopTests` to strip both keys, while `ClearStopRequestHelperTests` (`env`) still strips only `AW_DRIVER_RESTART` and all production leaks remain live. |
| F-04 | Direct reproduction at authoring (`b61073951`) vs Round 2 review HEAD (`AW_DRIVER_RESTART=1 AW_INVOCATION_START_WALL=<now-300> python3 -m pytest tests/test_runner_resume_clears_stop.py`) | At authoring (`b61073951`), setting `AW_INVOCATION_START_WALL` 300s in the past failed the exact 3 reported tests (`3 failed, 10 passed`). After commit `5079765c0` updated `env_manual` in the two resume classes, the 13 existing tests currently pass under leaked env (`13 passed`), masking the still-live production bug in `runner_shared.resolve_invocation_start`, `agy_runipd`, `oc_runipd`, and `conftest.py`; regressions (a) through (d) in E-04 and E-06 reproduce and fail RED on current HEAD. |
| F-05 | Running `tests/test_runner_startup_timings.py`, `tests/test_driver_restart.py`, `tests/test_statusline_behavior.py`, and `tests/test_run_summary_table.py` together under `-n 1` and with `AW_INVOCATION_START_WALL` set 300s in the past | All 132 non-slow tests pass in both runs; `agent_workflows/cli.py` (`_INVOCATION_START`) resets its `ContextVar` in `finally`, confirming no `cli.main` timestamp leak. |

## Proposed changes (ordered, validatable)

The relationship diagram below maps the five files changed by `E-01` through `E-04` and `E-06`:

```mermaid
erDiagram
    RUNNER_SHARED ||--o{ AGY_RUNIPD : "scrub_driver_restart_env & resolve_invocation_start"
    RUNNER_SHARED ||--o{ OC_RUNIPD : "scrub_driver_restart_env & resolve_invocation_start"
    CONFTEST ||--o{ RESUME_STOP_TESTS : "session & per-test env scrub"
    AGY_RUNIPD ||--o{ RESUME_STOP_TESTS : "tested by resume & child_env cases"
    OC_RUNIPD ||--o{ RESUME_STOP_TESTS : "tested by resume & child_env cases"
```

The flowchart below shows the ordered changes (`E-01` to `E-06`) and the runtime decision branch when `agy_runipd.main` or `oc_runipd.main` resolves `invocation_started_at` and runs `runner_stop.clear_stop_request_on_manual_resume`:

```mermaid
flowchart TD
    S0["E-01: runner_shared adds scrub_driver_restart_env and require_restart_env"] --> S1["E-02: agy_runipd & oc_runipd scrub child_env and pass require_restart_env=True"]
    S0 --> S2["E-03: conftest pops AW_DRIVER_RESTART & AW_INVOCATION_START_WALL"]
    S1 --> S3["E-04: test_runner_resume_clears_stop adds _manual_resume_env and resume/resolver regressions"]
    S2 --> S3
    S1 --> S5["E-06: test_runner_resume_clears_stop adds child-env and pytest-session scrub regressions"]
    S2 --> S5
    S3 --> S4["E-05: Run targeted, core, thorough, typecheck, check, and sanitize gates"]
    S5 --> S4

    M["agy_runipd.main / oc_runipd.main calls resolve_invocation_start(require_restart_env=True)"] --> D{"AW_DRIVER_RESTART set?"}
    D -->|Yes| R["Self-restart: honor AW_INVOCATION_START_WALL and preserve stop-request.json"]
    D -->|No| I["Manual resume: ignore AW_INVOCATION_START_WALL; use cli.get_invocation_start() or now"]
    I --> C{"stop-request.json older than invocation_started_at?"}
    C -->|Yes| U["Unlink stop-request.json and dispatch queue"]
    C -->|No| K["Preserve newer stop-request.json"]
```

1. **Shared restart-env scrub and gated wall-start resolution (`E-01`)**: In `agent_workflows/runner_shared.py`, define `DRIVER_RESTART_ENV_VARS = ("AW_DRIVER_RESTART", "AW_INVOCATION_START_WALL")` and `scrub_driver_restart_env(env)` to pop both keys. Call `scrub_driver_restart_env` inside `run_attended_turn` on the environment returned by `attended_session.child_env`. Add `require_restart_env: bool = False` to `resolve_invocation_start`; when `True`, consult `AW_INVOCATION_START_WALL` only if `source.get("AW_DRIVER_RESTART")` is truthy, otherwise fall back to `cli.get_invocation_start()` or `(time.monotonic(), time.time())`. Pass `require_restart_env=True` inside `track_startup_timings` when resolving defaults.
2. **Host-driver parity (`E-02`)**: In both `agent_workflows/agy_runipd.py` (`run_agy_turn`) and `agent_workflows/oc_runipd.py` (`run_opencode`), call `runner_shared.scrub_driver_restart_env(child_env)` immediately after `child_env = pinned_child_env()` so no spawned agent turn inherits outer driver self-restart state. In both `agy_runipd.main` and `oc_runipd.main`, call `runner_shared.resolve_invocation_start(require_restart_env=True)`.
3. **Pytest session boundary scrub (`E-03`)**: In `conftest.py`, pop `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` at session import time alongside `AW_EXECUTION_ROLE`, `AW_RUN_ID`, and `AW_CONFIG_DIR`, and also pop both variables before `yield` and after `yield` inside `_restore_home_sandbox`.
4. **Test fixture hardening and behavioral regressions (`E-04`)**: In `tests/test_runner_resume_clears_stop.py`, add `_manual_resume_env()` excluding both `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL`, call `runner_stop.reset_deferred_request()` in `ResumeCLIClearsStaleStopTests.setUp` and `tearDown`, and add tests proving (a) manual `resume` clears stale `stop-request.json` even when `AW_INVOCATION_START_WALL` is set without `AW_DRIVER_RESTART` while both together preserve `stop-request.json`, and (b) `scrub_driver_restart_env` and `resolve_invocation_start(require_restart_env=True)` behave as E-01 specifies.
5. **Boundary-scrub regressions (`E-06`)**: In the same test file, add tests proving (c) `run_agy_turn`, `run_opencode`, and `run_attended_turn` hand their mocked launchers an environment without either variable, and (d) a real pytest subprocess launched with both variables set runs a single probe test node that observes neither variable in `os.environ`. The subprocess targets only the probe node so it cannot re-collect the launcher test and recurse.
6. **End-to-end verification (`E-05`)**: Execute targeted, core, thorough (`make test-all`), `make typecheck`, `aw check all --agent`, and `aw sanitize --agent` checks and paste observed outputs.

## Deferred / out of scope (with reason)

- Changing `runner_shared.resolve_invocation_start` default (`require_restart_env=False`) when given an explicit `env` mapping without `AW_DRIVER_RESTART`: out of scope because `TestCwdBadgeAndOptionARunId.test_resolve_invocation_start_mono_preserves_script_start` in `tests/test_statusline_behavior.py` exercises `resolve_invocation_start_mono({"AW_INVOCATION_START_WALL": repr(t0)})` directly.
  - Carrier-Declined: Intentional compatibility constraint preserving the existing statusline unit-test contract; only invocations passing `require_restart_env=True` (`agy_runipd.main`, `oc_runipd.main`, `runner_shared.track_startup_timings`) gate `AW_INVOCATION_START_WALL` on `AW_DRIVER_RESTART`.
- Adding `AW_DRIVER_RESTART` or `AW_INVOCATION_START_WALL` to `SUITE_KEY_ENV_VARS` in `agent_workflows/suite_cache.py`: out of scope because driver-restart metadata must not bust the repository test-suite cache key (`conftest.py` owns pytest environment scrubbing).
  - Carrier-Declined: Deliberate architectural boundary; `conftest.py` already scrubs runner environment variables (`AW_EXECUTION_ROLE`, `AW_RUN_ID`, `AW_CONFIG_DIR`) so `aw suite` cache keys stay invariant across driver restarts.

## Scope check

- Over-scope: none.
- Under-scope: verified none; all three agent-launch paths (`agy_runipd.run_agy_turn`, `oc_runipd.run_opencode`, `runner_shared.run_attended_turn`), both driver CLI entry points (`agy_runipd.main`, `oc_runipd.main`), the pytest session boundary (`conftest.py`), and `tests/test_runner_resume_clears_stop.py` are included. Deliberately not scrubbed: `work_cmd` (its `att.run_interactive_session(argv, cwd=worktree, env=att.child_env())` call runs from a human shell, not from a restarted driver) and the driver's short-lived `aw` helper subprocesses built with `runner_shared.pinned_child_env()` (for example the scaffold call in `runner_shared`), which never call `resolve_invocation_start`; the suite-baseline pytest child built from `dict(os.environ)` in `runner_shared` is covered by the `conftest.py` scrub in E-03.

## Required tests / validation

1. Run `python3 -m pytest tests/test_runner_resume_clears_stop.py -v` both clean and with `AW_INVOCATION_START_WALL` set 300s in the past (and `AW_DRIVER_RESTART=1`), plus `python3 -m unittest tests/test_runner_resume_clears_stop.py -v` to exercise the `unittest` path without `conftest.py`.
2. Run `python3 -m pytest tests/test_driver_restart.py tests/test_runner_startup_timings.py tests/test_statusline_behavior.py tests/test_commit_run_trailers_env.py tests/test_agent_user_config_containment.py -o addopts="" -m "" -v` to verify no regressions across restart, startup timing, statusline, and child-env scrub suites.
3. Run bare `python3 -m pytest` (core tier), `make test-all` (thorough tier), `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

N/A: this bug fix restores the intended behavior of `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` across process boundaries and introduces no new user-facing CLI flags, commands, or specification rules. The only spec text on this behavior, spec `76hik-sih74` (`aw run` deterministic run and verify) in its driver-restart rule "An operator `resume` (when `AW_DRIVER_RESTART` is not set) clears any recorded `driver_restart_refusal`", already states that a run without `AW_DRIVER_RESTART` is an operator resume; this plan makes the code match that rule, so the spec needs no edit.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks showing `DRIVER_RESTART_ENV_VARS`, `scrub_driver_restart_env`, `run_attended_turn` scrubbing `child_env`, `resolve_invocation_start(..., require_restart_env=...)`, and `track_startup_timings`, plus output of running `tests/test_statusline_behavior.py` (`TestCwdBadgeAndOptionARunId.test_resolve_invocation_start_mono_preserves_script_start`) and the new `runner_shared` regression (b) from `E-04` passing.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 236e28f7e..2fe308b21 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -28739,8 +28739,10 @@ def run_attended_turn(

         _rs.pause_active_statusline()
         started_mono = time.monotonic()
    +    child_env = att.child_env(extra_env)
    +    scrub_driver_restart_env(child_env)
         try:
    -        rc = att.run_interactive_session(argv, cwd=cwd, env=att.child_env(extra_env))
    +        rc = att.run_interactive_session(argv, cwd=cwd, env=child_env)
         finally:
             _rs.resume_active_statusline()
         duration_s = round(max(0.0, time.monotonic() - started_mono), 3)
    @@ -45383,20 +45385,40 @@ def _utc_iso_from_epoch(epoch_seconds: float) -> str:
         )


    +DRIVER_RESTART_ENV_VARS: tuple[str, ...] = (
    +    "AW_DRIVER_RESTART",
    +    "AW_INVOCATION_START_WALL",
    +)
    +
    +
    +def scrub_driver_restart_env(env: MutableMapping[str, str]) -> None:
    +    """Remove driver self-restart environment variables from ``env`` in place."""
    +    for key in DRIVER_RESTART_ENV_VARS:
    +        env.pop(key, None)
    +
    +
     def resolve_invocation_start(
         env: Mapping[str, str] | None = None,
    +    *,
    +    require_restart_env: bool = False,
     ) -> tuple[float, float]:
         """Return ``(monotonic, wall_epoch)`` representing when this runner command started.

         Resolution order:
         1. ``AW_INVOCATION_START_WALL`` from ``env`` (preserves elapsed time across
    -       ``restart_on_new_code_if_needed`` reloads).
    +       ``restart_on_new_code_if_needed`` reloads). When ``require_restart_env`` is
    +       ``True``, ``AW_INVOCATION_START_WALL`` is read only if ``AW_DRIVER_RESTART``
    +       is also set to a non-empty value.
         2. Entry timestamp captured by ``agent_workflows.cli.main`` when invoked through
            the CLI (only when ``env`` is ``None`` and ``cli`` is already imported).
         3. Current ``(time.monotonic(), time.time())``.
         """
         source = os.environ if env is None else env
    -    raw = source.get("AW_INVOCATION_START_WALL")
    +    raw = (
    +        source.get("AW_INVOCATION_START_WALL")
    +        if (not require_restart_env or source.get("AW_DRIVER_RESTART"))
    +        else None
    +    )
         now_mono = time.monotonic()
         now_wall = time.time()
         if raw:
    @@ -45633,7 +45655,7 @@ def track_startup_timings(
         start_wall: float | None = None,
     ) -> Iterator[StartupLatencyTracker]:
         """Install a scoped :class:`StartupLatencyTracker` and self-unwrapping stdio proxies."""
    -    resolved_mono, resolved_wall = resolve_invocation_start()
    +    resolved_mono, resolved_wall = resolve_invocation_start(require_restart_env=True)
         tracker = StartupLatencyTracker(
             invocation_kind=invocation_kind,
             start_mono=resolved_mono if start_mono is None else start_mono,
    ```
    Pytest output (`python3 -m pytest tests/test_runner_resume_clears_stop.py::ResumeCLIClearsStaleStopTests::test_manual_resume_ignores_stale_invocation_start_wall_without_restart_env tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests tests/test_statusline_behavior.py::TestCwdBadgeAndOptionARunId::test_resolve_invocation_start_mono_preserves_script_start -o addopts="" -v`):
    ```text
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_scrub_driver_restart_env_and_gated_resolve_invocation_start PASSED [ 87%]
    tests/test_statusline_behavior.py::TestCwdBadgeAndOptionARunId::test_resolve_invocation_start_mono_preserves_script_start PASSED [100%]
    ========================= 7 passed, 1 skipped in 3.51s =========================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/agy_runipd.py agent_workflows/oc_runipd.py` hunks showing identical `runner_shared.scrub_driver_restart_env(child_env)` calls in `run_agy_turn` and `run_opencode` and `require_restart_env=True` in both `main` functions, plus pytest output for regression (a) from `E-04` showing manual `resume` through both `agy_runipd.main` and `oc_runipd.main` clearing `stop-request.json` with a stale `AW_INVOCATION_START_WALL`, and regression (c) from `E-06` showing `run_agy_turn` and `run_opencode` stripping `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` from `child_env`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/agy_runipd.py b/agent_workflows/agy_runipd.py
    index e8dd6cd43..2c2c690d9 100755
    --- a/agent_workflows/agy_runipd.py
    +++ b/agent_workflows/agy_runipd.py
    @@ -2603,6 +2603,7 @@ def run_agy_turn(
         from agent_workflows import ipd_lifecycle

         child_env = pinned_child_env()
    +    runner_shared.scrub_driver_restart_env(child_env)
         # 41cik-yiq94: mirror of the oc twin. Strip inherited PWD/OLDPWD so the child agent and its shells
         # resolve their working directory from the OS cwd (`agent_dir`) rather than the driver's main
         # checkout.
    @@ -4649,7 +4650,9 @@ def install_stop_triggers(run_dir: Path) -> dict[str, str]:


     def main(argv: list[str] | None = None) -> int:
    -    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start()
    +    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start(
    +        require_restart_env=True
    +    )
         if argv is None:
             argv = sys.argv[1:]
         from agent_workflows import term as _term_stdio
    diff --git a/agent_workflows/oc_runipd.py b/agent_workflows/oc_runipd.py
    index 29aca41f8..4366390c3 100755
    --- a/agent_workflows/oc_runipd.py
    +++ b/agent_workflows/oc_runipd.py
    @@ -3003,6 +3003,7 @@ def run_opencode(
         from agent_workflows import ipd_lifecycle

         child_env = pinned_child_env()
    +    runner_shared.scrub_driver_restart_env(child_env)
         # 41cik-yiq94: OpenCode v2 dropped `run --dir` and resolves its workspace from `$PWD` before
         # `getcwd()`. `pinned_child_env()` copies the driver's environment (whose `$PWD` points at the
         # main checkout), so a lane turn spawned with `cwd=agent_dir` would bind its session and shell
    @@ -5612,7 +5613,9 @@ def extract_profile_clause(argv: list[str]) -> tuple[list[str], str | None]:


     def main(argv: list[str] | None = None) -> int:
    -    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start()
    +    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start(
    +        require_restart_env=True
    +    )
         if argv is None:
             argv = sys.argv[1:]
         from agent_workflows import term as _term_stdio
    ```
    Pytest output for regression (a) and regression (c):
    ```text
    tests/test_runner_resume_clears_stop.py::ResumeCLIClearsStaleStopTests::test_manual_resume_ignores_stale_invocation_start_wall_without_restart_env PASSED [ 12%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_opencode_scrubs_driver_restart_env PASSED [ 37%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_agy_turn_scrubs_driver_restart_env PASSED [ 62%]
    ========================= 7 passed, 1 skipped in 3.51s =========================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- conftest.py` hunk showing both `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` popped at import time and inside `_restore_home_sandbox`, plus the passing output of regression (d) from `E-06` (the launcher test, whose subprocess runs with `AW_DRIVER_RESTART=1` and `AW_INVOCATION_START_WALL` backdated 300 seconds in its environment), and the output of `python3 -m pytest tests/test_runner_resume_clears_stop.py -v` launched from a shell that exports both variables, showing every test passing.
  - Observed evidence:
    ```diff
    diff --git a/conftest.py b/conftest.py
    index a7a24dbef..956528923 100644
    --- a/conftest.py
    +++ b/conftest.py
    @@ -404,6 +404,12 @@ os.environ.pop("GIT_COMMITTER_EMAIL", None)
     # sandbox would be bypassed by the outer turn's value.
     os.environ.pop("AW_CONFIG_DIR", None)

    +# 19nim-guc50 (89sek-bur83) E-03: scrub driver self-restart variables at the pytest session boundary
    +# so tests never inherit AW_DRIVER_RESTART or a stale AW_INVOCATION_START_WALL from an
    +# outer restarted driver or shell.
    +os.environ.pop("AW_DRIVER_RESTART", None)
    +os.environ.pop("AW_INVOCATION_START_WALL", None)
    +
     # Scrub CI / AW_NONINTERACTIVE at the session boundary so tests that exercise interactive
     # prompt machinery (e.g. `--interactive`, completion installation offers, confirmation prompts)
     # are not forced into unattended non-interactive mode by the ambient CI runner environment.
    @@ -471,11 +477,15 @@ def _restore_home_sandbox():
         """Re-point AW_HOME/XDG_CONFIG_HOME/XDG_DATA_HOME at the session sandbox around every test."""
         os.environ.update(_SANDBOX_ENV)
         os.environ.pop("AW_CONFIG_DIR", None)
    +    os.environ.pop("AW_DRIVER_RESTART", None)
    +    os.environ.pop("AW_INVOCATION_START_WALL", None)
         for _zellij_key in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
             os.environ.pop(_zellij_key, None)
         yield
         os.environ.update(_SANDBOX_ENV)
         os.environ.pop("AW_CONFIG_DIR", None)
    +    os.environ.pop("AW_DRIVER_RESTART", None)
    +    os.environ.pop("AW_INVOCATION_START_WALL", None)
         for _zellij_key in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
             os.environ.pop(_zellij_key, None)
         for _xdg_key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME"):
    ```
    Regression (d) launcher test output:
    ```text
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_in_pytest_session PASSED [100%]
    ============================== 1 passed in 1.38s ===============================
    ```
    Leaked-shell pytest run (`AW_DRIVER_RESTART=1 AW_INVOCATION_START_WALL="$(python3 -c 'import time; print(repr(time.time() - 300.0))')" python3 -m pytest tests/test_runner_resume_clears_stop.py -v`):
    ```text
    6 workers [20 items]
    s...................                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================== 19 passed, 1 skipped in 5.09s =========================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the `git diff -- tests/test_runner_resume_clears_stop.py` summary; the `python3 -m pytest tests/test_runner_resume_clears_stop.py -v` output; the `python3 -m unittest tests/test_runner_resume_clears_stop.py -v` output run from a shell exporting `AW_DRIVER_RESTART=1` and `AW_INVOCATION_START_WALL` set 300 seconds in the past, showing every test passing without `conftest.py`; and the RED evidence: the failing output of regressions (a) and (b) against unpatched production code, obtained EITHER by running them after writing them but before applying the E-01 through E-03 production edits, OR in a temporary `git worktree` of the plan's base commit with only the new test file copied in (remove that worktree afterwards). Never `git stash`, `git checkout --`, or revert files in the working checkout to obtain it. (b) failing with `AttributeError` or `TypeError` because `scrub_driver_restart_env` or `require_restart_env` does not exist yet counts as RED.
  - Observed evidence:
    Diff summary (`git diff --stat -- tests/test_runner_resume_clears_stop.py`):
    ```text
     tests/test_runner_resume_clears_stop.py | 422 ++++++++++++++++++++++++++++----
     1 file changed, 376 insertions(+), 46 deletions(-)
    ```
    Clean pytest run (`python3 -m pytest tests/test_runner_resume_clears_stop.py -v`):
    ```text
    6 workers [20 items]
    ...........s........                                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================== 19 passed, 1 skipped in 5.94s =========================
    ```
    Leaked-shell unittest run without `conftest.py` (`AW_DRIVER_RESTART=1 AW_INVOCATION_START_WALL="$(python3 -c 'import time; print(repr(time.time() - 300.0))')" python3 -m unittest tests/test_runner_resume_clears_stop.py -v`):
    ```text
    test_absent_stop_request_creates_no_sidecar_lock ... ok
    test_clears_deferred_request_on_manual_resume ... ok
    test_clears_stop_request_older_than_invocation_start ... ok
    test_preserves_stop_request_created_after_invocation_start ... ok
    test_preserves_stop_request_during_driver_self_restart ... ok
    test_preserves_stop_request_whose_mtime_is_newer_than_invocation_start ... ok
    test_conftest_scrubs_driver_restart_env_in_pytest_session ... ok
    test_conftest_scrubs_driver_restart_env_probe ... skipped 'set AW_TEST_DRIVER_RESTART_SCRUB_PROBE=1 to run conftest scrub probe'
    test_run_agy_turn_scrubs_driver_restart_env ... ok
    test_run_attended_turn_scrubs_driver_restart_env ... ok
    test_run_opencode_scrubs_driver_restart_env ... ok
    test_scrub_driver_restart_env_and_gated_resolve_invocation_start ... ok
    (all 8 ResumeCLIClearsStaleStopTests and ResumeReconciliationAndStopLevelsTests methods ... ok)
    ----------------------------------------------------------------------
    Ran 20 tests in 1.557s

    OK (skipped=1)
    ```
    RED evidence (run after writing E-04/E-06 tests and before applying E-01..E-03 edits):
    ```text
    tests/test_runner_resume_clears_stop.py::ResumeCLIClearsStaleStopTests::test_manual_resume_ignores_stale_invocation_start_wall_without_restart_env FAILED [ 14%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_scrub_driver_restart_env_and_gated_resolve_invocation_start FAILED [100%]
    _ ResumeCLIClearsStaleStopTests.test_manual_resume_ignores_stale_invocation_start_wall_without_restart_env _
    tests/test_runner_resume_clears_stop.py:879: in test_manual_resume_ignores_stale_invocation_start_wall_without_restart_env
        self.assertIsNone(seen_levels[-1])
    E   AssertionError: 1 is not None
    _ DriverRestartBoundaryScrubTests.test_scrub_driver_restart_env_and_gated_resolve_invocation_start _
    tests/test_runner_resume_clears_stop.py:899: in test_scrub_driver_restart_env_and_gated_resolve_invocation_start
        runner_shared.scrub_driver_restart_env(env)
    agent_workflows/runner_shared.py:11132: in __getattr__
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    E   AttributeError: module 'agent_workflows.runner_shared' has no attribute 'scrub_driver_restart_env'
    ========================= 6 failed, 1 skipped in 3.36s =========================
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the passing `N passed` summary lines from: (1) `python3 -m pytest tests/test_driver_restart.py tests/test_runner_startup_timings.py tests/test_statusline_behavior.py tests/test_commit_run_trailers_env.py tests/test_agent_user_config_containment.py -o addopts="" -m ""`, (2) bare `python3 -m pytest`, and (3) `make test-all`, with the `make test-all` output showing no `tests/test_runner_resume_clears_stop.py` failure; paste the `make typecheck` summary line; plus the `aw.agent/v1` result records of (4) `aw check all --agent` and (5) `aw sanitize --agent`. For any failure or finding in (2) through (5), paste evidence that the same failure or finding reproduces on the plan's base commit without this change (re-derived at execution time, not assumed from this review).
  - Observed evidence:
    1. Targeted related suites (`python3 -m pytest tests/test_driver_restart.py tests/test_runner_startup_timings.py tests/test_statusline_behavior.py tests/test_commit_run_trailers_env.py tests/test_agent_user_config_containment.py -o addopts="" -m ""`):
       ```text
       ============================= 105 passed in 21.71s =============================
       ```
    2. Bare core tier (`python3 -m pytest`):
       ```text
       3260 passed, 1 skipped, 11 warnings in 118.50s (0:01:58)
       ```
    3. Thorough tier (`make test-all`, zero failures in `tests/test_runner_resume_clears_stop.py`):
       ```text
       =========================== short test summary info ============================
       FAILED tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration
       FAILED tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees
       FAILED tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms
       FAILED tests/test_completion.py::RunIdCandidateTests::test_run_id_candidates_filtering_and_backends
       FAILED tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records
       5 failed, 12480 passed, 7 skipped, 1 xpassed, 17 warnings in 826.44s (0:13:46)
       ```
       Isolated re-run on working tree (`test_live_repo_warm_queries_under_50ms` passes without `-n auto` CPU contention; the other 4 fail identically on base commit `071f498ea6e2abe782470a274fd820c8b6a107db`):
       ```text
       # Working tree:
       tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration FAILED [ 20%]
       tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records FAILED [ 40%]
       tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms PASSED [ 60%]
       tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees FAILED [ 80%]
       tests/test_completion.py::RunIdCandidateTests::test_run_id_candidates_filtering_and_backends FAILED [100%]
       ========================= 4 failed, 1 passed in 25.86s =========================

       # Detached temporary worktree at base commit 071f498ea6e2abe782470a274fd820c8b6a107db:
       tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration FAILED [ 20%]
       tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees FAILED [ 40%]
       tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms SKIPPED [ 60%]
       tests/test_completion.py::RunIdCandidateTests::test_run_id_candidates_filtering_and_backends FAILED [ 80%]
       tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records FAILED [100%]
       ======================== 4 failed, 1 skipped in 25.50s =========================
       ```
       Untracked pre-existing failures filed as open backlog items `43hif-goh61`, `62seh-vid72`, and `74pag-wib91` (`test_ac42_this_repository_clone_migration` is already tracked in `30neq-siv52` and `82pax-yac85`).
    4. Typecheck (`make typecheck`):
       ```text
       python3 -m mypy agent_workflows
       agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       Success: no issues found in 236 source files
       ```
    5. `aw check all --agent` (59 pre-existing findings, identical count/severity/rules to base commit `071f498ea6e2abe782470a274fd820c8b6a107db`, zero findings on `89sek-bur83`):
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":59,"findings_by_severity":{"error":12,"warning":2,"info":45},"evidence":["inventory","rules"]}
       ```
       Base commit `071f498ea6e2abe782470a274fd820c8b6a107db` (`aw check all --agent` in detached temporary worktree):
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":59,"findings_by_severity":{"error":12,"warning":2,"info":45},"evidence":["inventory","rules"]}
       ```
    6. `aw sanitize --agent`:
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11307,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
  - Result: pass
- [x] V-06 validates E-06
  - Required evidence: paste the `git diff -- tests/test_runner_resume_clears_stop.py` hunks adding regressions (c) and (d); the passing pytest output naming the (c) tests for `run_agy_turn`, `run_opencode`, and `run_attended_turn` and the (d) launcher test; the launcher subprocess's captured `1 passed` line; the duration of the launcher test from `python3 -m pytest <launcher node id> -o addopts="" --durations=0`; and the RED evidence: the failing output of (c) and (d) against unpatched production code, obtained by either method V-04 allows.
  - Observed evidence:
    Diff hunks adding regressions (c) and (d) in `tests/test_runner_resume_clears_stop.py`:
    ```diff
    +    def test_run_agy_turn_scrubs_driver_restart_env(self) -> None:
    +        """agy_runipd.run_agy_turn removes AW_DRIVER_RESTART and AW_INVOCATION_START_WALL from child_env."""
    +        ...
    +        with (
    +            mock.patch.dict(os.environ, leaked),
    +            mock.patch("agent_workflows.lane_containment.record_host_posture"),
    +            mock.patch("subprocess.Popen") as mock_popen,
    +        ):
    +            ...
    +            agy_runipd.run_agy_turn(...)
    +            self.assertTrue(mock_popen.called)
    +            child_env = mock_popen.call_args[1].get("env", {})
    +            self.assertFalse("AW_DRIVER_RESTART" in child_env, "AW_DRIVER_RESTART leaked into agy child_env")
    +            self.assertFalse("AW_INVOCATION_START_WALL" in child_env, "AW_INVOCATION_START_WALL leaked into agy child_env")
    +
    +    def test_run_opencode_scrubs_driver_restart_env(self) -> None:
    +        """oc_runipd.run_opencode removes AW_DRIVER_RESTART and AW_INVOCATION_START_WALL from child_env."""
    +        ...
    +            oc_runipd.run_opencode(...)
    +            self.assertTrue(mock_popen.called)
    +            child_env = mock_popen.call_args[1].get("env", {})
    +            self.assertFalse("AW_DRIVER_RESTART" in child_env, "AW_DRIVER_RESTART leaked into opencode child_env")
    +            self.assertFalse("AW_INVOCATION_START_WALL" in child_env, "AW_INVOCATION_START_WALL leaked into opencode child_env")
    +
    +    def test_run_attended_turn_scrubs_driver_restart_env(self) -> None:
    +        """runner_shared.run_attended_turn removes AW_DRIVER_RESTART and AW_INVOCATION_START_WALL from child_env."""
    +        ...
    +            rc, _, _, _ = runner_shared.run_attended_turn(...)
    +        self.assertEqual(rc, 0)
    +        self.assertTrue(mock_interactive.called)
    +        child_env = mock_interactive.call_args[1].get("env", {})
    +        self.assertFalse("AW_DRIVER_RESTART" in child_env, "AW_DRIVER_RESTART leaked into attended child_env")
    +        self.assertFalse("AW_INVOCATION_START_WALL" in child_env, "AW_INVOCATION_START_WALL leaked into attended child_env")
    +
    +    def test_conftest_scrubs_driver_restart_env_probe(self) -> None:
    +        """Subprocess probe verifying conftest.py strips driver-restart env vars before test execution."""
    +        if os.environ.get(_SCRUB_PROBE_MARKER_ENV) != "1":
    +            self.skipTest(f"set {_SCRUB_PROBE_MARKER_ENV}=1 to run conftest scrub probe")
    +        self.assertFalse("AW_DRIVER_RESTART" in os.environ, "AW_DRIVER_RESTART was not scrubbed by conftest.py")
    +        self.assertFalse("AW_INVOCATION_START_WALL" in os.environ, "AW_INVOCATION_START_WALL was not scrubbed by conftest.py")
    +
    +    def test_conftest_scrubs_driver_restart_env_in_pytest_session(self) -> None:
    +        """Launching pytest with driver-restart env vars exported scrubs both before any collected test runs."""
    +        probe_node = (
    +            "tests/test_runner_resume_clears_stop.py"
    +            "::DriverRestartBoundaryScrubTests"
    +            "::test_conftest_scrubs_driver_restart_env_probe"
    +        )
    +        env = dict(os.environ)
    +        env[_SCRUB_PROBE_MARKER_ENV] = "1"
    +        env["AW_DRIVER_RESTART"] = "1"
    +        env["AW_INVOCATION_START_WALL"] = repr(time.time() - 300.0)
    +        proc = subprocess.run([sys.executable, "-m", "pytest", probe_node, "-o", "addopts=", "-p", "no:cacheprovider", "-q"], cwd=str(_REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    +        self.assertEqual(proc.returncode, 0, ...)
    +        self.assertIn("1 passed", proc.stdout)
    ```
    Passing pytest output naming (c) and (d):
    ```text
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_in_pytest_session PASSED [ 25%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_opencode_scrubs_driver_restart_env PASSED [ 37%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_attended_turn_scrubs_driver_restart_env PASSED [ 50%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_agy_turn_scrubs_driver_restart_env PASSED [ 62%]
    ========================= 7 passed, 1 skipped in 3.51s =========================
    ```
    Launcher subprocess captured output (`AW_TEST_DRIVER_RESTART_SCRUB_PROBE=1 AW_DRIVER_RESTART=1 AW_INVOCATION_START_WALL=... python3 -m pytest tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_probe -o addopts="" -p no:cacheprovider -q`):
    ```text
    .                                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1 passed in 0.16s
    ```
    Launcher test duration (`python3 -m pytest tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_in_pytest_session -o addopts="" --durations=0 -v`):
    ```text
    ============================== slowest durations ===============================
    0.84s call     tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_in_pytest_session
    ============================== 1 passed in 1.38s ===============================
    ```
    RED evidence (run after writing E-04/E-06 tests and before applying E-01..E-03 edits):
    ```text
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_attended_turn_scrubs_driver_restart_env FAILED [ 28%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_conftest_scrubs_driver_restart_env_in_pytest_session FAILED [ 42%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_agy_turn_scrubs_driver_restart_env FAILED [ 71%]
    tests/test_runner_resume_clears_stop.py::DriverRestartBoundaryScrubTests::test_run_opencode_scrubs_driver_restart_env FAILED [ 85%]
    E   AssertionError: True is not false : AW_DRIVER_RESTART leaked into attended child_env
    E   AssertionError: 1 != 0 : probe failed (rc=1) -> AssertionError: True is not false : AW_DRIVER_RESTART was not scrubbed by conftest.py -> 1 failed in 0.19s
    E   AssertionError: True is not false : AW_DRIVER_RESTART leaked into agy child_env
    E   AssertionError: True is not false : AW_DRIVER_RESTART leaked into opencode child_env
    ========================= 6 failed, 1 skipped in 3.36s =========================
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: six E-items exceed the five-item guidance (advisory `IPD-Z603`) because review split the original test item into E-04 (resume and resolver regressions) and E-06 (child-env and pytest-session regressions) so each verifies one test surface. All six items serve one root cause (driver-restart variables crossing process boundaries) inside five files, and moving E-06 to a separate plan would leave E-01 through E-03 without the regressions that prove them.

Execute only after explicit human approval (`status: approved` in `aw show 89sek-bur83`, or an authorized automated gate) with `item_dependencies: []` (`dependency_declaration: none`) confirmed. All open questions are resolved (`No open questions.`).

SCOPE FENCE. Declared `scope_paths` (inspected via `aw show 89sek-bur83`) lists `agent_workflows/runner_shared.py`, `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `conftest.py`, and `tests/test_runner_resume_clears_stop.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`.

HONESTY. Every `V-*` evidence block must paste the actual runner or command output observed during execution; never claim success you did not run.

COMMIT. Commit only this plan's changed files through `aw commit 89sek-bur83 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`. When `aw oc run` or `aw agy run` executes this plan, the runner owns the begin receipt and the finalize. When this plan is executed standalone outside a managed lane, start with `aw ipd begin 89sek-bur83 --actor <agent/model>` and end, after the work commit, with `aw ipd finalize 89sek-bur83 --actor <agent/model> --message "<summary>" --apply`. This plan inherits `blocks_release: next` from backlog `19nim-guc50`, so closing `19nim-guc50` as `done` after execution uses the executed-carrier HANDOFF path.

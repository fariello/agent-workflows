---
id: 55got-wup99
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/55got-wup99.jsonl; use `aw show 55got-wup99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fail closed on unexpected decision in restart_on_new_code_if_needed

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add an explicit `if decision != "restart":` guard in `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` so any unrecognized return value from `agent_workflows/runner_shared.py::restart_decision` raises `ValueError`. Without this guard, unrecognized values fall through to the process-replacement callback `replace` (defaulting to `agent_workflows/runner_shared.py::_default_replace`, which calls `os.execve` on POSIX or `subprocess.call` and `sys.exit` on Windows). Add behavioral unit tests in `tests/test_driver_restart.py` confirming that unexpected decision values never enter the restart path, never record restart events, never release the held run lock early, never invoke `replace`, and fail closed deterministically. This delivers graduated release-blocking backlog bug `89sav-fox84`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Guard restart dispatch in runner_shared.py

- [x] E-01 In `agent_workflows/runner_shared.py::restart_on_new_code_if_needed`, insert an explicit `if decision != "restart": raise ValueError(f"Unexpected restart decision: {decision!r}")` guard immediately after the `if decision == "limit-reached":` return and before `# decision == "restart"` (`lock = held_run_lock(run_dir)`).
  1. Preserve existing behavior for all four documented return values of `agent_workflows/runner_shared.py::restart_decision` (`"none"`, `"unavailable"`, `"limit-reached"`, `"restart"`).
  2. Add one sentence to the docstring of `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` stating that any decision outside `("none", "unavailable", "limit-reached", "restart")` raises `ValueError` before entering the restart path (no `driver_restarts` increment, no restart-path update to `driver_restarts_without_progress` or `driver.loaded_code`, no `driver-restarted` or `driver-restart-unavailable` event, no early run-lock release, and no `replace` call).
  3. Do not add any new module-level first-party import to `agent_workflows/runner_shared.py`.
  - Depends on: none
  - Expected outcome: Passing any unrecognized return value from `restart_decision` into `restart_on_new_code_if_needed` raises `ValueError` naming the unexpected value via `repr(decision)` before entering the restart path (before inspecting or releasing the held run lock, incrementing `driver_restarts` or `driver_restarts_without_progress`, appending to `driver.loaded_code`, appending a `driver-restarted` or `driver-restart-unavailable` event, or invoking `replace`).
  - Execution state: performed

### Task group 2: Add behavioral unit tests in test_driver_restart.py

- [x] E-02 In `tests/test_driver_restart.py::DriverRestartBoundaryTests`, add behavioral tests verifying that unexpected `restart_decision` return values fail closed without triggering a restart.
  1. Add a direct unit test that initializes a run with non-zero `"driver_restarts"` and `"driver_restarts_without_progress"` counters and a modified fixture package, holds `with runner_shared.locked_run(run_dir):`, passes a `fake_replace` spy, and patches `runner_shared.restart_decision` across representative unexpected return values (`None`, `False`, `True`, `""`, `"unknown"`). For every value, call `runner_shared.restart_on_new_code_if_needed` with `previous_id6=None` and `made_progress=False`, and assert that:
     - `restart_on_new_code_if_needed` raises `ValueError` whose message contains `repr(value)`;
     - `fake_replace` is called zero times;
     - `runner_shared.load_state(run_dir)` keeps `driver_restarts` and `driver_restarts_without_progress` unchanged, leaves `driver.loaded_code` unchanged, and does not add `driver_restart_refusal`;
     - `events.jsonl` does not exist or contains zero `driver-restarted` events;
     - while still inside `with runner_shared.locked_run(run_dir):`, `lock = runner_shared.held_run_lock(run_dir)` is non-None, `lock.released` is `False`, `lock.holds_current_path()` is `True`, and `platform_lock.acquire(run_dir / "driver.lock")` raises `platform_lock.LockBusy` (confirming the helper did not release the lock early); after exiting the `with` block, `runner_shared.held_run_lock(run_dir)` is `None` and `platform_lock.acquire(run_dir / "driver.lock")` succeeds (and releases cleanly).
  2. Add a queue-level behavioral test that calls both `agent_workflows/runners/oc.py::run_queue` (`oc_runipd.run_queue`) and `agent_workflows/runners/agy.py::run_queue` (`agy_runipd.run_queue`) inside `with runner_shared.locked_run(run_dir):` with `mock.patch.dict(os.environ, {"AW_NO_DRIVER_RESTART": "1"})`, `runner_shared.restart_decision` patched to return `None`, and a `fake_replace` spy. Assert for both hosts that `run_queue` raises `ValueError`, `fake_replace` is called zero times, the queued item stays `"queued"`, and no `driver-restarted` event is recorded.
  3. Test observable runtime behavior only (`GUIDING_PRINCIPLES.md` P16): do not read production source code using `inspect`, `ast`, regex, or substring checks.
  - Depends on: E-01
  - Expected outcome: Both new tests in `tests/test_driver_restart.py::DriverRestartBoundaryTests` pass, all existing tests in `tests/test_driver_restart.py` pass, and unexpected `restart_decision` return values fail closed deterministically at both the helper level and the host `run_queue` level.
  - Execution state: performed

### Task group 3: Validate and commit

- [x] E-03 Run every validation command listed in `V-03`, then commit only `agent_workflows/runner_shared.py`, `tests/test_driver_restart.py`, and this plan file through `aw commit 55got-wup99 -- agent_workflows/runner_shared.py tests/test_driver_restart.py .aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_driver_restart.py` passes with zero failures, errors, or skips; bare `python3 -m pytest` passes with zero failures or errors; and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` restricts module-level first-party imports by convention (`agent_workflows.artifact_core`, `agent_workflows.question_schema`, `agent_workflows.runner_profiles`, and `agent_workflows.render_stream`); this change uses only the built-in `ValueError` and adds no imports.
- `agent_workflows/runner_shared.py` raises `ValueError` on unrecognized closed-vocabulary internal codes rather than falling through to a default action (for example `agent_workflows/runner_shared.py::verifier_session_collision_refusal_text`, which raises `ValueError(f"Unknown session collision refusal code: {code!r}")`).
- Bare `python3 -m pytest` executes only tests carrying `@pytest.mark.core` (enforced by `conftest.py::pytest_collection_modifyitems`). `tests/test_driver_restart.py` carries no `@pytest.mark.core` marker, so bare `python3 -m pytest` deselects it. Run `tests/test_driver_restart.py` by explicit path (`python3 -m pytest -v tests/test_driver_restart.py -m ""`) in addition to the bare core suite.
- `tests/test_runfresh_end_to_end.py` is marked `@pytest.mark.slow` (`pytestmark = pytest.mark.slow`).
- Tests must exercise real runtime behavior and assert on observable outcomes (`GUIDING_PRINCIPLES` P16, `AGENTS.md`). Never inspect production source text with `inspect`, `ast`, regex, or line counting.
- Commit strictly through `aw commit <plan> -- <paths>` inside an isolated worktree under `.aw/worktrees/`, never directly on `main`, and never push (`AGENTS.md`, agent execution contract).

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` handles `decision in ("none", "unavailable")` and `decision == "limit-reached"`, then falls straight into `# decision == "restart"` without checking `if decision != "restart":`. | Inspected `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` at authoring base `00abdec4c` (ancestor of reviewed `HEAD` `1d5257cef`, unchanged on both scope files). |
| F-02 | Any unexpected return value from `agent_workflows/runner_shared.py::restart_decision` (such as `None`, `False`, `True`, `""`, or an unknown string) acquires the held run lock, increments `driver_restarts`, writes a `driver-restarted` event, releases the lock, and invokes `replacer(argv, env)` (`_default_replace`, which calls `os.execve` on POSIX or `subprocess.call` and `sys.exit` on Windows). That produces an unbounded restart loop even when `AW_NO_DRIVER_RESTART=1` is set or the consecutive no-progress limit of 20 is reached. | Recorded in backlog `89sav-fox84` during a worktree-isolated mutation test (`tools/mutation_probe.py --op return-none`, which replaces a function body with `return None`) against `tests/test_runfresh_end_to_end.py` while executing IPD `88sug-qox37`, and confirmed in `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` and `agent_workflows/runner_shared.py::_default_replace`. |
| F-03 | `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` is the only production caller of `agent_workflows/runner_shared.py::restart_decision`, and `agent_workflows/runner_shared.py::run_queue_core` is the only production caller of `restart_on_new_code_if_needed`. | `rg -n "restart_on_new_code_if_needed|restart_decision" agent_workflows/ tests/` at `00abdec4c` and `1d5257cef`. |
| F-04 | `agent_workflows/runner_shared.py::run_queue_core` breaks out of its main loop only when `restart_on_new_code_if_needed(...) in ("restart", "limit-reached")`. Returning `"unavailable"` on an unrecognized decision would let `run_queue_core` continue dispatching queued items on a broken `restart_decision` (failing open). Raising `ValueError` stops `run_queue_core` immediately, propagates to `agent_workflows/runner_shared.py::handle_unexpected_runner_failure` in all four host runner entry points (`agent_workflows/runners/oc.py::main`, `agent_workflows/runners/agy.py::main`, `agent_workflows/runners/codex.py::main`, and `agent_workflows/runners/kiro.py::main`), and exits nonzero without invoking `replace`. | Inspected `agent_workflows/runner_shared.py::run_queue_core` and `main` in `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` at `1d5257cef`. |
| F-05 | `tests/test_driver_restart.py` currently has 19 passing tests (runtime ~2.4s) covering `restart_decision`, `build_resume_argv`, fake replacement, limit-reached, no-lock, pending stop, forward-progress resets, manual resume clearing, and real subprocess exec, but zero tests for an unrecognized `restart_decision` return value. | Ran `python3 -m pytest -v tests/test_driver_restart.py -m ""` at `00abdec4c` (`19 passed in 2.39s`) and inspected `tests/test_driver_restart.py`. |

### Restart decision dispatch flow

The flowchart below shows the post-change branch structure of `agent_workflows/runner_shared.py::restart_on_new_code_if_needed`. The prose in `E-01` and `Proposed changes` is normative.

```mermaid
flowchart TD
    Call["Call restart_decision(change, no_progress_count, ...)"] --> CheckNone{"decision in ('none', 'unavailable')?"}
    CheckNone -->|Yes| ReturnPass["Return decision unchanged"]
    CheckNone -->|No| CheckLimit{"decision == 'limit-reached'?"}
    CheckLimit -->|Yes| RecordLimit["Record driver-restart-limit event and refusal, save state, return 'limit-reached'"]
    CheckLimit -->|No| CheckRestart{"decision == 'restart'?"}
    CheckRestart -->|No| FailClosed["Raise ValueError(f'Unexpected restart decision: {decision!r}') without calling replace"]
    CheckRestart -->|Yes| CheckLock{"held_run_lock(run_dir) is present?"}
    CheckLock -->|No| ReturnUnavail["Record driver-restart-unavailable (no-run-lock) and return 'unavailable'"]
    CheckLock -->|Yes| DoRestart["Update counters and loaded_code, log driver-restarted, save state, release lock, call replace(argv, env), return 'restart'"]
```

## Proposed changes (ordered, validatable)

1. `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` (E-01, validated by V-01): add `if decision != "restart": raise ValueError(f"Unexpected restart decision: {decision!r}")` immediately before the `# decision == "restart"` lock lookup, and add one sentence to the function docstring stating that unrecognized decisions raise `ValueError` before entering the restart path (no restart-path state mutation, event write, early run-lock release, or process replacement). Remediation risk: Low (internal invariant guard on a closed four-value return vocabulary).
2. `tests/test_driver_restart.py::DriverRestartBoundaryTests` (E-02, validated by V-02): add a direct unit test across unexpected decision values (`None`, `False`, `True`, `""`, `"unknown"`) and a host `run_queue` test covering both `oc_runipd` and `agy_runipd` with `AW_NO_DRIVER_RESTART="1"` and `restart_decision` returning `None`. Remediation risk: Low (additive test coverage).
3. Validation and path-scoped commit (E-03, validated by V-03): run `tests/test_driver_restart.py` and bare `python3 -m pytest`, then commit via `aw commit 55got-wup99 -- ...`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py` and `tests/test_driver_restart.py` are edited as work files (plus this plan file and implicitly `.aw/records/meta/55got-wup99.jsonl`).
- Under-scope: none. `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` is the sole production caller of `restart_decision` (F-03), and all four host drivers (`agent_workflows/runners/oc.py::run_queue`, `agent_workflows/runners/agy.py::run_queue`, `agent_workflows/runners/codex.py::run_queue`, and `agent_workflows/runners/kiro.py::run_queue`) delegate queue execution to `agent_workflows/runner_shared.py::run_queue_core`.
- Non-goal: altering the four valid return values of `restart_decision`, changing `AW_NO_DRIVER_RESTART` semantics, or modifying `tools/mutation_probe.py`.

## Required tests / validation

- `python3 -m pytest -v tests/test_driver_restart.py -m ""` must pass with 0 failures, 0 errors, and 0 skips, showing all existing tests plus the two new fail-closed tests as `PASSED`.
- Bare `python3 -m pytest` must pass with 0 failures and 0 errors.

## Spec / documentation sync

N/A. Specification `76hik-sih74` (`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md#5.3b A run is judged by the toolkit code its own items have landed`) already requires that a restart cannot loop (point 5) and that `AW_NO_DRIVER_RESTART=1` disables restarts (point 2). Guarding `restart_on_new_code_if_needed` against unrecognized internal return values enforces that existing invariant without changing any user-facing flag, CLI contract, event schema, or documented restart decision.

## Open questions

### OQ-01: Raise `ValueError` versus return `"unavailable"` on an unrecognized decision

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Backlog item `89sav-fox84` permits either raising `ValueError` or refusing the restart without calling `replace`. Repository evidence decides in favor of raising `ValueError(f"Unexpected restart decision: {decision!r}")`: (1) `agent_workflows/runner_shared.py::verifier_session_collision_refusal_text` already uses `raise ValueError(...)` for unrecognized closed-vocabulary internal codes rather than falling through; (2) `agent_workflows/runner_shared.py::run_queue_core` breaks only on `("restart", "limit-reached")`, so returning `"unavailable"` would silently continue executing the queue on a broken `restart_decision` (failing open), whereas raising `ValueError` stops `run_queue_core` immediately and is caught by `agent_workflows/runner_shared.py::handle_unexpected_runner_failure` in all four host runner entry points (`agent_workflows/runners/oc.py::main`, `agent_workflows/runners/agy.py::main`, `agent_workflows/runners/codex.py::main`, and `agent_workflows/runners/kiro.py::main`); and (3) raising `ValueError` fails closed deterministically even when `AW_NO_DRIVER_RESTART=1` is set, including under `tools/mutation_probe.py --op return-none`. Valid callers never observe this exception because `restart_decision` returns only `"none"`, `"unavailable"`, `"limit-reached"`, or `"restart"`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff -- agent_workflows/runner_shared.py` output showing: (1) `if decision != "restart": raise ValueError(f"Unexpected restart decision: {decision!r}")` immediately after the `if decision == "limit-reached":` return and before `lock = held_run_lock(run_dir)` inside `restart_on_new_code_if_needed`; (2) the one-sentence docstring update on `restart_on_new_code_if_needed` accurately scoping the guarantee to raising `ValueError` before entering the restart path (no `driver_restarts` increment, no restart-path update to `driver_restarts_without_progress` or `driver.loaded_code`, no `driver-restarted` or `driver-restart-unavailable` event, no early run-lock release, and no `replace` call); and (3) no edits to any other function or module-level import in `agent_workflows/runner_shared.py`.
  - Observed evidence:
    `git diff -- agent_workflows/runner_shared.py`:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 947f30640..5e5c25697 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -54273,6 +54273,11 @@ def restart_on_new_code_if_needed(
         Forward-progress restarts (when an item executed or a deferred integration landed in
         this process) reset the consecutive no-progress streak so large queues can reload new
         toolkit code across items without hitting the consecutive loop ceiling of 20.
    +    Any decision outside ('none', 'unavailable', 'limit-reached', 'restart') raises
    +    ValueError before entering the restart path (no driver_restarts increment, no
    +    restart-path update to driver_restarts_without_progress or driver.loaded_code,
    +    no driver-restarted or driver-restart-unavailable event, no early run-lock
    +    release, and no replace call).
         When 'restart' is decided:
           - verifies a held run lock exists (otherwise records driver-restart-unavailable and returns 'unavailable')
           - increments cumulative state['driver_restarts'] and updates state['driver_restarts_without_progress']
    @@ -54346,6 +54351,9 @@ def restart_on_new_code_if_needed(
             save_state(run_dir, state)
             return decision

    +    if decision != "restart":
    +        raise ValueError(f"Unexpected restart decision: {decision!r}")
    +
         # decision == "restart"
         lock = held_run_lock(run_dir)
         if lock is None:
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff -- tests/test_driver_restart.py` output showing two new behavioral test methods on `DriverRestartBoundaryTests`: (1) a direct `restart_on_new_code_if_needed` test iterating over unexpected values `None`, `False`, `True`, `""`, and `"unknown"` and asserting `ValueError` with `repr(value)`, zero `fake_replace` calls, unchanged `driver_restarts` / `driver_restarts_without_progress` / `driver.loaded_code`, no `driver_restart_refusal`, zero `driver-restarted` events, and while still inside `with runner_shared.locked_run(run_dir):` that `lock = runner_shared.held_run_lock(run_dir)` is non-None, `lock.released` is `False`, `lock.holds_current_path()` is `True`, and `platform_lock.acquire(run_dir / "driver.lock")` raises `platform_lock.LockBusy`, followed after exiting the block by `held_run_lock(run_dir)` being `None` and `platform_lock.acquire(run_dir / "driver.lock")` succeeding and releasing cleanly; (2) a queue-level test exercising both `agent_workflows/runners/oc.py::run_queue` (`oc_runipd.run_queue`) and `agent_workflows/runners/agy.py::run_queue` (`agy_runipd.run_queue`) with `mock.patch.dict(os.environ, {"AW_NO_DRIVER_RESTART": "1"})` and `restart_decision` patched to return `None`, asserting `ValueError`, zero `fake_replace` calls, queued item status unchanged, and zero `driver-restarted` events; and (3) zero source-code inspection (`inspect`, `ast`, regex, or reading production source files).
  - Observed evidence:
    `git diff -- tests/test_driver_restart.py`:
    ```diff
    diff --git a/tests/test_driver_restart.py b/tests/test_driver_restart.py
    index df0ec5ecd..d0fb5e8c1 100644
    --- a/tests/test_driver_restart.py
    +++ b/tests/test_driver_restart.py
    @@ -790,6 +790,187 @@ class DriverRestartBoundaryTests(unittest.TestCase):
                 self.assertEqual(manual_state["driver_restarts_without_progress"], 0)
                 self.assertEqual(manual_state["driver_restarts"], 20)

    +    def test_unexpected_restart_decision_fails_closed_without_restarting(self) -> None:
    +        """Unexpected restart_decision values raise ValueError without mutating state or releasing lock."""
    +        from agent_workflows import platform_lock
    +
    +        run_id = "run-20261219T120000Z-unexpected"
    +        run_dir = self.root / ".aw" / "runs" / run_id
    +        run_dir.mkdir(parents=True, exist_ok=True)
    +        initial_fp = loaded_code.fingerprint(self.root)
    +        initial_loaded_code = [
    +            {
    +                "package_root": str(self.root),
    +                "fingerprint": initial_fp,
    +                "recorded_at": "2026-12-19T12:00:00+00:00",
    +                "is_target_checkout": True,
    +            }
    +        ]
    +        state = {
    +            "schema_version": 1,
    +            "run_id": run_id,
    +            "repo": str(self.root),
    +            "driver_restarts": 3,
    +            "driver_restarts_without_progress": 2,
    +            "queue": [
    +                {
    +                    "id6": "it0001",
    +                    "position": 1,
    +                    "status": "queued",
    +                    "setid": "testset",
    +                }
    +            ],
    +            "options": {"output_mode": "clean", "verbosity": 0},
    +            "driver": {
    +                "id": "oc_runipd",
    +                "loaded_code": list(initial_loaded_code),
    +            },
    +        }
    +        runner_shared.save_state(run_dir, state)
    +        loaded_code.loaded_code_record(self.root, package_root=self.root)
    +        (self.pkg_dir / "mod.py").write_text("x = 404\n", encoding="utf-8")
    +
    +        replaces: list[tuple[list[str], dict[str, str]]] = []
    +
    +        def fake_replace(argv: list[str], env: dict[str, str]) -> None:
    +            replaces.append((argv, env))
    +
    +        with runner_shared.locked_run(run_dir):
    +            for unexpected in (None, False, True, "", "unknown"):
    +                with (
    +                    self.subTest(decision=unexpected),
    +                    mock.patch.object(
    +                        runner_shared, "restart_decision", return_value=unexpected
    +                    ),
    +                ):
    +                    with self.assertRaises(ValueError) as ctx:
    +                        runner_shared.restart_on_new_code_if_needed(
    +                            run_dir,
    +                            state,
    +                            host_labels=runner_shared.OC_HOST_LABELS,
    +                            previous_id6=None,
    +                            made_progress=False,
    +                            stop_level=None,
    +                            replace=fake_replace,
    +                            package_root=self.root,
    +                        )
    +                    self.assertIn(repr(unexpected), str(ctx.exception))
    +                    self.assertEqual(len(replaces), 0)
    +
    +                    updated_state = runner_shared.load_state(run_dir)
    +                    self.assertEqual(updated_state["driver_restarts"], 3)
    +                    self.assertEqual(
    +                        updated_state["driver_restarts_without_progress"], 2
    +                    )
    +                    self.assertEqual(
    +                        updated_state["driver"]["loaded_code"], initial_loaded_code
    +                    )
    +                    self.assertNotIn("driver_restart_refusal", updated_state)
    +
    +                    events_path = run_dir / "events.jsonl"
    +                    if events_path.exists():
    +                        events = [
    +                            json.loads(line)
    +                            for line in events_path.read_text(
    +                                encoding="utf-8"
    +                            ).splitlines()
    +                            if line.strip()
    +                        ]
    +                        restarted_events = [
    +                            e for e in events if e.get("event") == "driver-restarted"
    +                        ]
    +                        self.assertEqual(restarted_events, [])
    +
    +                    lock = runner_shared.held_run_lock(run_dir)
    +                    self.assertIsNotNone(lock)
    +                    self.assertFalse(lock.released)
    +                    self.assertTrue(lock.holds_current_path())
    +                    with self.assertRaises(platform_lock.LockBusy):
    +                        platform_lock.acquire(run_dir / "driver.lock")
    +
    +        self.assertIsNone(runner_shared.held_run_lock(run_dir))
    +        acquired = platform_lock.acquire(run_dir / "driver.lock")
    +        acquired.release()
    +
    +    def test_run_queue_fails_closed_on_unexpected_restart_decision(self) -> None:
    +        """Both oc and agy run_queue fail closed with ValueError when restart_decision returns None."""
    +        for host_mod, driver_id in (
    +            (oc_runipd, "oc_runipd"),
    +            (agy_runipd, "agy_runipd"),
    +        ):
    +            with self.subTest(host=driver_id):
    +                loaded_code._reset_for_tests()
    +                run_id = f"run-20261219T120001Z-{driver_id}"
    +                run_dir = self.root / ".aw" / "runs" / run_id
    +                run_dir.mkdir(parents=True, exist_ok=True)
    +                initial_fp = loaded_code.fingerprint(self.root)
    +                state = {
    +                    "schema_version": 1,
    +                    "run_id": run_id,
    +                    "repo": str(self.root),
    +                    "queue": [
    +                        {
    +                            "id6": "it0001",
    +                            "position": 1,
    +                            "status": "queued",
    +                            "setid": "testset",
    +                        }
    +                    ],
    +                    "options": {"output_mode": "clean", "verbosity": 0},
    +                    "driver": {
    +                        "id": driver_id,
    +                        "loaded_code": [
    +                            {
    +                                "package_root": str(self.root),
    +                                "fingerprint": initial_fp,
    +                                "recorded_at": "2026-12-19T12:00:00+00:00",
    +                                "is_target_checkout": True,
    +                            }
    +                        ],
    +                    },
    +                }
    +                runner_shared.save_state(run_dir, state)
    +                loaded_code.loaded_code_record(self.root, package_root=self.root)
    +                (self.pkg_dir / "mod.py").write_text(
    +                    f"x = {driver_id!r}\n", encoding="utf-8"
    +                )
    +
    +                replaces: list[tuple[list[str], dict[str, str]]] = []
    +
    +                def fake_replace(argv: list[str], env: dict[str, str]) -> None:
    +                    replaces.append((argv, env))
    +
    +                with (
    +                    mock.patch.dict(os.environ, {"AW_NO_DRIVER_RESTART": "1"}),
    +                    mock.patch.object(
    +                        runner_shared, "restart_decision", return_value=None
    +                    ),
    +                    runner_shared.locked_run(run_dir),
    +                ):
    +                    with self.assertRaises(ValueError):
    +                        host_mod.run_queue(
    +                            run_dir,
    +                            retry_incomplete=False,
    +                            replace=fake_replace,
    +                            package_root=self.root,
    +                        )
    +
    +                self.assertEqual(len(replaces), 0)
    +                updated_state = runner_shared.load_state(run_dir)
    +                self.assertEqual(updated_state["queue"][0]["status"], "queued")
    +
    +                events_path = run_dir / "events.jsonl"
    +                if events_path.exists():
    +                    events = [
    +                        json.loads(line)
    +                        for line in events_path.read_text(encoding="utf-8").splitlines()
    +                        if line.strip()
    +                    ]
    +                    restarted_events = [
    +                        e for e in events if e.get("event") == "driver-restarted"
    +                    ]
    +                    self.assertEqual(restarted_events, [])
    +

     class RealSubprocessExecTests(unittest.TestCase):
         """Behavioral test for real process replacement via default replace on an all-terminal run."""
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Pasted actual outputs of each of the following:
    1. `python3 -m pytest -v tests/test_driver_restart.py -m ""` re-deriving the collected test set at execution time and reporting 0 failures, 0 errors, and 0 skips, with both new fail-closed behavioral tests (direct helper unexpected-decision test and host `run_queue` test) shown as `PASSED`.
    2. The pass summary of bare `python3 -m pytest` reporting 0 failures and 0 errors.
    3. The `aw commit 55got-wup99 -- agent_workflows/runner_shared.py tests/test_driver_restart.py .aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` output and `git show --stat HEAD` showing only `agent_workflows/runner_shared.py`, `tests/test_driver_restart.py`, this plan file, and at most `.aw/records/meta/55got-wup99.jsonl`.
  - Observed evidence:
    1. `python3 -m pytest -v tests/test_driver_restart.py -m ""` (exit 0; `-v` paired with `addopts` `-q` prints compact dots, so `python3 -m pytest -vv tests/test_driver_restart.py -m ""` was also run immediately afterward to print every `PASSED` test name):
    ```text
    Using --randomly-seed=1848533239
    6 workers [21 items]
    .....................                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 21 passed in 3.61s ==============================
    ```
    `python3 -m pytest -vv tests/test_driver_restart.py -m ""` (exit 0):
    ```text
    Using --randomly-seed=2306565081
    6 workers [21 items]
    [gw2] [  4%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_pending_stop_level_returns_none
    [gw1] [  9%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_code_not_changed_returns_none
    [gw0] [ 14%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_normal_change_returns_restart
    [gw0] [ 19%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_changed_but_non_target_returns_unavailable
    [gw1] [ 23%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_limit_reached_returns_limit_reached
    [gw3] [ 28%] PASSED tests/test_driver_restart.py::BuildResumeArgvTests::test_oc_host_quiet_and_verbose
    [gw1] [ 33%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_disabled_via_flag
    [gw0] [ 38%] PASSED tests/test_driver_restart.py::RestartDecisionTests::test_no_work_returns_none
    [gw5] [ 42%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_unexpected_restart_decision_fails_closed_without_restarting
    [gw3] [ 47%] PASSED tests/test_driver_restart.py::BuildResumeArgvTests::test_raw_output_mode
    [gw0] [ 52%] PASSED tests/test_driver_restart.py::BuildResumeArgvTests::test_agy_host_clean_and_zero_verbosity
    [gw0] [ 57%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_pending_stop_skips_restart
    [gw5] [ 61%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_no_progress_restart_increments_streak_and_hits_limit_at_20
    [gw3] [ 66%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_run_queue_fails_closed_on_unexpected_restart_decision
    [gw2] [ 71%] PASSED tests/test_driver_restart.py::FakeReplacementTests::test_oc_run_queue_fake_replacement
    [gw4] [ 76%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_limit_reached_records_refusal_and_breaks_loop
    [gw3] [ 80%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_manual_resume_clears_refusal_while_self_restart_preserves
    [gw4] [ 85%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_forward_progress_restarts_past_20_do_not_hit_limit
    [gw2] [ 90%] PASSED tests/test_driver_restart.py::FakeReplacementTests::test_agy_run_queue_fake_replacement
    [gw1] [ 95%] PASSED tests/test_driver_restart.py::RealSubprocessExecTests::test_real_subprocess_exec_restarts_and_resumes
    [gw1] [100%] PASSED tests/test_driver_restart.py::DriverRestartBoundaryTests::test_no_lock_registered_records_unavailable
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 21 passed in 3.11s ==============================
    ```
    2. Bare `python3 -m pytest` (exit 0, within 30.00s core wall-time budget):
    ```text
    NOTE: 11645 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3627 passed, 1 skipped, 7 warnings in 25.50s
    ```
    3. `aw commit 55got-wup99 -- agent_workflows/runner_shared.py tests/test_driver_restart.py .aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` output and `git show --stat HEAD`:
    ```text
    aw commit: committed 3 path(s): e0da2dfe21e05e056f6c1a57b9603eac428e6b55
    ```
    ```text
    commit e0da2dfe21e05e056f6c1a57b9603eac428e6b55 (HEAD -> aw/lane/55got-wup99)
        fix(restartguard): fail closed on unexpected decision in restart_on_new_code_if_needed (55got-wup99)

        AW-Run: run-20261220T232021Z-2962121
        AW-Item: 55got-wup99
        AW-Runner: aw agy run

     ...ected-decision-in-restart-on-new-code-if.ipd.md | 294 ++++++++++++++++++++-
     agent_workflows/runner_shared.py                   |   8 +
     tests/test_driver_restart.py                       | 181 +++++++++++++
     3 files changed, 471 insertions(+), 12 deletions(-)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 55got-wup99`). This plan has no prerequisite plans (`item_dependencies: none`) and no blocking open questions. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence: declared `scope_paths` (`agent_workflows/runner_shared.py` and `tests/test_driver_restart.py`), this plan file, and implicitly `.aw/records/meta/55got-wup99.jsonl`; do not expand scope casually, and if execution genuinely requires editing a file outside the fence, make the edit and justify it via `--scope-reason` during two-way scope reconciliation at finalize rather than stopping over a scope question. Honesty rule: you must paste the actual runner output of every command named in `V-01`, `V-02`, and `V-03`; never claim a test passed without running it. Commit only the plan's changed files, path-scoped through `aw commit 55got-wup99 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push without an explicit human directive. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` item records `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`. In a hand-run session, run `aw ipd finalize 55got-wup99 --actor <agent/model> --message "<summary>" --apply`; never use raw `git mv` to `executed/`.

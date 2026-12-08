---
id: 26viw-yeb87
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/26viw-yeb87.jsonl; use `aw show 26viw-yeb87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Isolate suite_cache.suite_slot at the test harness boundary

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix graduated backlog item `74dod-vaz90` by isolating `AW_SUITE_LOCK_DIR` at the test harness boundary (`conftest.py` for `pytest` runs and `tests/__init__.py` for `python3 -m unittest` runs) so unit tests calling `agent_workflows/runner_shared.py::run_suite_check` never acquire slots from the host-global suite lock directory. With this isolation, external test runs holding all host-global suite slots cannot block `tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid`, `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts`, or other unit tests in the suite until `conftest.TestHangTimeout` fires after 240 seconds. Production slot locking in `agent_workflows/suite_cache.py` remains unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Isolate `AW_SUITE_LOCK_DIR` in the pytest and unittest test harnesses

- [ ] E-01 Sandbox `AW_SUITE_LOCK_DIR` unconditionally in `conftest.py`.
  1. In `conftest.py`, next to `_AW_TEST_SANDBOX` and `_SANDBOX_ENV`, define `_AW_TEST_SUITE_LOCK_DIR = os.path.join(_AW_TEST_SANDBOX, "suite-locks")`.
  2. Create `_AW_TEST_SUITE_LOCK_DIR` at import time with `os.makedirs(_AW_TEST_SUITE_LOCK_DIR, mode=0o700, exist_ok=True)`. On POSIX (`os.name != "nt"`), call `os.chmod(_AW_TEST_SUITE_LOCK_DIR, 0o700)` so process `umask` cannot leave group or other write bits set (`agent_workflows/suite_cache.py::resolve_suite_lock_dir` refuses lock directories where `st_mode & 0o022 != 0`).
  3. Add `"AW_SUITE_LOCK_DIR": _AW_TEST_SUITE_LOCK_DIR` to `_SANDBOX_ENV` so `os.environ.update(_SANDBOX_ENV)` installs the test-session suite lock directory unconditionally before test collection and `conftest.py::_restore_home_sandbox` restores it before and after every test (including `unittest.TestCase` methods).
  4. Inside `conftest.py::_restore_home_sandbox`, if `not os.path.exists(_AW_TEST_SUITE_LOCK_DIR)`, recreate `_AW_TEST_SUITE_LOCK_DIR` with `mode=0o700` (and `os.chmod(..., 0o700)` on POSIX) before yielding and on teardown so a test that deletes the directory cannot leave later tests without a valid lock directory.
  5. Update the comment block above `_SANDBOX_ENV` and the docstring of `conftest.py::_restore_home_sandbox` to document `AW_SUITE_LOCK_DIR` isolation (referencing backlog `74dod-vaz90` and prior per-file fixes `27yid-wig47` and `34tak-toc33`).
  6. Do not set or force `AW_SUITE_SLOT_HELD` in `conftest.py`, and do not modify `agent_workflows/suite_cache.py`.
  - Depends on: none
  - Expected outcome: Every `pytest` process and every `pytest-xdist` worker owns a unique, private, `0o700`-permissioned `AW_SUITE_LOCK_DIR` under its own `_AW_TEST_SANDBOX`, restored around every test.
  - Execution state: pending

- [ ] E-02 Add a matching `AW_SUITE_LOCK_DIR` backstop in `tests/__init__.py` for `python3 -m unittest` runs.
  1. In `tests/__init__.py`, immediately after the `if not os.environ.get("AW_HOME"):` sandbox block, add an `if not os.environ.get("AW_SUITE_LOCK_DIR"):` block.
  2. Inside that block, allocate a private directory with `tempfile.mkdtemp(prefix="aw-test-suite-locks-")`, enforce `os.chmod(..., 0o700)` when `os.name != "nt"`, assign `os.environ["AW_SUITE_LOCK_DIR"]`, and register `atexit.register(shutil.rmtree, ..., True)`.
  3. Under `pytest`, `conftest.py` populates `AW_SUITE_LOCK_DIR` before `tests/__init__.py` is imported, so this block is a no-op under `pytest` and activates under `python3 -m unittest discover` (matching the existing `AW_HOME` backstop contract in `tests/__init__.py`).
  - Depends on: E-01
  - Expected outcome: Direct `python3 -m unittest` runs that do not load `conftest.py` also isolate `AW_SUITE_LOCK_DIR` from the host-global suite lock directory when the caller did not set `AW_SUITE_LOCK_DIR`.
  - Execution state: pending

### Task group 2: Add behavioral regression coverage and verify the repository suite

- [ ] E-03 Add a behavioral test in `tests/test_suite_slot_lock.py` proving both named unit tests complete promptly when all host-global suite slots are held, and update `tests/slow_allowlist.txt` if needed.
  1. Add `test_unit_tests_calling_run_suite_check_ignore_held_host_slots(tmp_path: Path)` to `tests/test_suite_slot_lock.py`.
  2. Create `xdg_dir = tmp_path / "xdg"` and `ambient_dir = xdg_dir / "agent-workflows"` (both `mode=0o700`, with explicit `os.chmod(..., 0o700)` when `os.name != "nt"`). Acquire and hold both `ambient_dir / "suite-slot-0.lock"` and `ambient_dir / "suite-slot-1.lock"` via `platform_lock.acquire(..., blocking=False)` inside a `try`/`finally` block that releases both handles.
  3. Positive control: call `suite_cache.suite_slot` with an explicit `env` containing `XDG_RUNTIME_DIR=str(xdg_dir)`, `AW_SUITE_SLOTS="2"`, `AW_SUITE_SLOT_TIMEOUT="0.15"`, and `AW_SUITE_SLOT_POLL_INTERVAL="0.02"` (with `AW_SUITE_LOCK_DIR` and `AW_SUITE_SLOT_HELD` absent). Assert `outcome.slot_acquired is False` to prove the ambient host-global slots are genuinely saturated and block unisolated callers.
  4. Pytest host-global fallback check: launch a real `pytest` subprocess (`[sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "no:xdist", "tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid", "tests/test_receipt_lane_record.py::TestReceiptLaneRecord::test_case_e_one_site_both_hosts"]`) with `cwd=_REPO_ROOT` and `timeout=60.0`. In its child environment, set `XDG_RUNTIME_DIR=str(xdg_dir)`, `AW_SUITE_SLOTS="2"`, `AW_SUITE_SLOT_TIMEOUT="120"`, `AW_SUITE_SLOT_POLL_INTERVAL="0.05"`, and `PYTHONPATH=str(_REPO_ROOT)`, and remove `AW_SUITE_LOCK_DIR`, `AW_SUITE_SLOT_HELD`, `PYTEST_ADDOPTS`, and `PYTEST_PLUGINS`. Assert `proc.returncode == 0`, `"2 passed"` in `proc.stdout`, elapsed wall time `< 60.0` seconds (strictly below the `120s` slot timeout), and neither `"waiting for a test-suite slot"` nor `"timed out waiting for test-suite slot"` in `proc.stdout + proc.stderr`.
  5. Inherited `AW_SUITE_LOCK_DIR` override check: launch a second real `pytest` subprocess using the same scrubbed invocation (`[sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "no:xdist", "tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid"]`, `cwd=_REPO_ROOT`, `timeout=45.0`) with `AW_SUITE_LOCK_DIR=str(ambient_dir)`, `AW_SUITE_SLOTS="2"`, `AW_SUITE_SLOT_TIMEOUT="120"`, `AW_SUITE_SLOT_POLL_INTERVAL="0.05"`, and `PYTHONPATH=str(_REPO_ROOT)` exported in the child environment (`AW_SUITE_SLOT_HELD`, `PYTEST_ADDOPTS`, and `PYTEST_PLUGINS` removed). Assert `proc.returncode == 0`, `"1 passed"` in `proc.stdout`, and `"waiting for a test-suite slot"` absent from combined output, proving `conftest.py` overrides an inherited `AW_SUITE_LOCK_DIR`.
  6. Unittest backstop check: launch a short Python subprocess (`[sys.executable, "-c", ...]`, `cwd=_REPO_ROOT`, `timeout=15.0`) that imports `tests` without loading `conftest.py` and enters `suite_cache.suite_slot()` under the same `XDG_RUNTIME_DIR=str(xdg_dir)` and `PYTHONPATH=str(_REPO_ROOT)` environment (`AW_SUITE_LOCK_DIR` and `AW_SUITE_SLOT_HELD` removed, `AW_SUITE_SLOTS="2"`, `AW_SUITE_SLOT_TIMEOUT="5"`). Assert exit code 0, `slot_acquired is True`, `waited_seconds < 1.0`, and `os.environ["AW_SUITE_LOCK_DIR"] != str(ambient_dir)`.
  7. Run `python3 -m pytest tests/test_suite_slot_lock.py -k test_unit_tests_calling_run_suite_check_ignore_held_host_slots` and inspect the `SLOW TESTS REPORT` section. Because `test_case_e_one_site_both_hosts` runs two real subprocesses (~6 seconds), the new test is expected to exceed the `2.0s` slow-test threshold: add `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` to `tests/slow_allowlist.txt` in alphabetical order with tab-separated reason `Multi-process concurrency contention and lock coordination`. If its measured duration is `<= 2.0s`, leave `tests/slow_allowlist.txt` unmodified and pass `--scope-ack tests/slow_allowlist.txt="new test completed under 2.0s threshold"` at finalize.
  - Depends on: E-01, E-02
  - Expected outcome: Behavioral tests pass deterministically under saturated host-global slots across both `pytest` and `unittest` entry paths, with zero unlisted slow tests.
  - Execution state: pending

- [ ] E-04 Run targeted test modules, the bare repository suite, and repository checks, then commit via `aw commit`.
  1. Run `python3 -m pytest tests/test_suite_slot_lock.py tests/test_capture_command_contract.py tests/test_receipt_lane_record.py tests/test_suite_cache.py tests/test_core_tier_selection.py tests/test_runner_seams_core_budget.py tests/test_budget_only_revalidation.py tests/test_gate_answer_wiring.py tests/test_xdist_auto_workers.py` and confirm 0 failures and 0 unlisted slow tests.
  2. Run the bare repository suite `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) and confirm 0 failures and 0 unlisted slow tests.
  3. Run `aw check plans` and `aw sanitize --agent` and confirm zero errors and clean findings.
  4. Commit only the modified in-scope files through `aw commit 26viw-yeb87 -- conftest.py tests/__init__.py tests/test_suite_slot_lock.py tests/slow_allowlist.txt` (omitting `tests/slow_allowlist.txt` if unmodified).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted suites, the bare repository suite, and hygiene checks pass cleanly and changes are committed path-scoped via `aw commit`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/suite_cache.py::resolve_suite_lock_dir` resolves the suite lock directory in strict precedence order: (1) `AW_SUITE_LOCK_DIR`, (2) the XDG (X Desktop Group) runtime directory `$XDG_RUNTIME_DIR/agent-workflows`, (3) `<tempdir>/agent-workflows-<uid>`. On POSIX (`os.name != "nt"`), it refuses any directory not owned by `os.getuid()` or writable by group or other (`st_mode & 0o022 != 0`).
- `agent_workflows/suite_cache.py::suite_slot` skips slot acquisition only when `AW_SUITE_SLOT_HELD == "1"`. When `pytest` runs directly (outside `aw suite`), `AW_SUITE_SLOT_HELD` is unset, so every call into `agent_workflows/suite_cache.py::run_full_suite` (including via `agent_workflows/runner_shared.py::run_suite_check`) acquires a slot from `resolve_suite_lock_dir`.
- `AW_SUITE_LOCK_DIR` is not listed in `agent_workflows/suite_cache.py::SUITE_KEY_ENV_VARS`, so setting it in the test harness does not change `suite_key` cache digests.
- `conftest.py` installs an unconditional process-private sandbox via `_AW_TEST_SANDBOX` and `_SANDBOX_ENV` (`AW_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `AW_PROJECT_CEILING`) at import time and restores `_SANDBOX_ENV` before and after every test in `conftest.py::_restore_home_sandbox`. Each `pytest-xdist` worker runs `conftest.py` in its own process and receives a distinct `_AW_TEST_SANDBOX`.
- `tests/__init__.py` provides the matching sandbox backstop (`AW_HOME`, `XDG_CONFIG_HOME`) for `python3 -m unittest discover`, which does not load `conftest.py`.
- `conftest.py::pytest_terminal_summary` warns on any test whose call duration exceeds `2.0` seconds unless its node ID is listed in `tests/slow_allowlist.txt` (`node_id<TAB>reason`, sorted alphabetically).
- Four existing test modules (`tests/test_core_tier_selection.py`, `tests/test_suite_cache.py`, `tests/test_runner_seams_core_budget.py`, `tests/test_budget_only_revalidation.py`) already isolate `AW_SUITE_LOCK_DIR` locally via per-module fixtures or helpers, and every test in `tests/test_suite_slot_lock.py` explicitly sets `AW_SUITE_LOCK_DIR` on its own `env` dict. None of them depend on `AW_SUITE_LOCK_DIR` being unset in `os.environ`.

## Findings

| ID | Location | Observation | Impact |
| --- | --- | --- | --- |
| F-01 | `tests/test_capture_command_contract.py` (`test_run_suite_check_records_are_schema_valid`, `test_run_suite_check_consumer_contract`, `test_mock_shape_hazard_per_consumer`) | All three tests call `runner_shared.run_suite_check` (4 total `suite_cache.suite_slot` entries measured via spy) without isolating `AW_SUITE_LOCK_DIR`. Even when `bypass_cache` is `True` (mocked `capture_command` or non-pytest `argv`), `suite_cache.run_full_suite` still enters `suite_slot(checkout=checkout_path, env=env)`. | Any external host suite runs holding all host-global slots for > 240 seconds cause all three tests to hit `conftest.TestHangTimeout`. |
| F-02 | `tests/test_receipt_lane_record.py::TestReceiptLaneRecord` (`test_case_e_one_site_both_hosts`, `test_case_f_non_fatal_when_no_receipt`) | Both tests pass `run_suite_check=lambda p, s: None` alongside real `driver_module` (`oc_runipd` or `agy_runipd`). `agent_workflows/runner_shared.py::execute_item_core` resolves `getattr(driver_module, "run_suite_check", ...)`, which picks the module's real `run_suite_check` and enters `suite_cache.suite_slot` (3 total calls measured via spy: 2 in `test_case_e_one_site_both_hosts`, 1 in `test_case_f_non_fatal_when_no_receipt`). | External host suite runs holding all host-global slots block both tests until `conftest.TestHangTimeout` fires. |
| F-03 | `tests/test_gate_answer_wiring.py` (`test_a_real_run_populates_the_field_and_the_summary_stays_a_count`) and future tests | Calls `oc_runipd.run_suite_check` with no `AW_SUITE_LOCK_DIR` override. This is the third recurrence of the same unisolated-slot defect after backlogs `27yid-wig47` (commit `548fa71da`) and `34tak-toc33`. | Per-file fixtures miss newly added or indirect callers of `run_suite_check`. Sandboxing `AW_SUITE_LOCK_DIR` in `conftest.py` and `tests/__init__.py` eliminates the entire failure class at once. |
| F-04 | `agent_workflows/suite_cache.py::run_full_suite` | Existing tests (`tests/test_core_tier_selection.py::test_gate_suite_ignores_saturated_ambient_slots`, `tests/test_suite_cache.py::test_module_suite_runs_ignore_a_contended_ambient_slot_dir`) assert `slot_acquired is True` and `slot_index == 0`. Also, `test_case_e_one_site_both_hosts` runs real `pytest` argv against a temp repo (not mocked `capture_command`), so bypassing `suite_slot` only on `bypass_cache` would not fix `test_case_e_one_site_both_hosts`. | Redirecting `AW_SUITE_LOCK_DIR` at the test harness boundary fixes all callers while keeping `agent_workflows/suite_cache.py` production locking behavior intact. |

## Proposed changes (ordered, validatable)

1. **`conftest.py` (E-01):** Add `_AW_TEST_SUITE_LOCK_DIR = os.path.join(_AW_TEST_SANDBOX, "suite-locks")` (created with `0o700` permissions on POSIX), include `"AW_SUITE_LOCK_DIR": _AW_TEST_SUITE_LOCK_DIR` in `_SANDBOX_ENV`, and recreate the directory in `_restore_home_sandbox` if a test deletes it.
2. **`tests/__init__.py` (E-02):** Add a matching `if not os.environ.get("AW_SUITE_LOCK_DIR"):` backstop creating a `0o700` temporary directory cleaned up via `atexit` for `python3 -m unittest` runs.
3. **`tests/test_suite_slot_lock.py` and `tests/slow_allowlist.txt` (E-03):** Add `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` with a positive saturation control, real `pytest` subprocess coverage of both `test_run_suite_check_records_are_schema_valid` and `test_case_e_one_site_both_hosts` under held host-global slots, an inherited `AW_SUITE_LOCK_DIR` override check, and a `tests/__init__.py` unittest backstop check; register the test in `tests/slow_allowlist.txt` if its duration exceeds `2.0s`.
4. **Verification and commit (E-04):** Run the targeted test files, the bare `python3 -m pytest` suite, `aw check plans`, and `aw sanitize --agent`, then commit via `aw commit 26viw-yeb87`.

```mermaid
flowchart TD
    A["Caller enters suite_cache.suite_slot"] --> B{"AW_SUITE_SLOT_HELD == 1?"}
    B -->|Yes| C["No-op nested slot"]
    B -->|No| D{"Caller passed explicit env with AW_SUITE_LOCK_DIR?"}
    D -->|Yes| E["Use explicit test lock dir"]
    D -->|No| F{"Running under pytest or unittest?"}
    F -->|"pytest (conftest.py)"| G["Use _AW_TEST_SANDBOX/suite-locks via _SANDBOX_ENV"]
    F -->|"unittest (tests/__init__.py)"| H["Use private aw-test-suite-locks-* dir if AW_SUITE_LOCK_DIR unset"]
    F -->|"Production host run"| I["Use host-global XDG_RUNTIME_DIR/agent-workflows or tempdir fallback"]
```

## Deferred / out of scope (with reason)

- Removing the redundant per-module `_private_suite_lock_dir` fixtures in `tests/test_suite_cache.py`, `tests/test_runner_seams_core_budget.py`, `tests/test_budget_only_revalidation.py`, and `tests/test_core_tier_selection.py`.
  - Carrier-Declined: Existing per-module fixtures remain harmless and preserve per-test directory isolation for modules that intentionally exercise `suite_slot` contention across tests; deleting them is unnecessary churn outside backlog `74dod-vaz90`.
- Changing how `agent_workflows/runner_shared.py::execute_item_core` prioritizes `driver_module.run_suite_check` over the `run_suite_check` keyword argument.
  - Carrier-Declined: That resolution order is load-bearing for `tests/test_oc_runipd.py` and host-driver patching seams (documented in `runner_shared.py` for `integearn-03`); altering it risks regressions unrelated to `suite_slot` isolation.

## Scope check

- Over-scope: none. No production modules under `agent_workflows/` are modified; all edits stay in test harness and test files.
- Under-scope: none. Both named unit tests (`tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid` and `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts`), all other unit tests calling `run_suite_check` or `run_full_suite`, both `pytest` and `unittest` runners, and the required behavioral regression test under held host-global slots are covered.

## Required tests / validation

- Targeted suite: `python3 -m pytest tests/test_suite_slot_lock.py tests/test_capture_command_contract.py tests/test_receipt_lane_record.py tests/test_suite_cache.py tests/test_core_tier_selection.py tests/test_runner_seams_core_budget.py tests/test_budget_only_revalidation.py tests/test_gate_answer_wiring.py tests/test_xdist_auto_workers.py` (0 failures, 0 unlisted slow tests).
- Bare full suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`; 0 failures, 0 unlisted slow tests).
- Hygiene and plan gates: `aw check plans` (0 errors) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

N/A - no specification defines test-harness environment isolation in `conftest.py` or `tests/__init__.py`. The rationale and backlog reference (`74dod-vaz90`) are documented inline in `conftest.py` and `tests/__init__.py` alongside existing sandbox comments.

## Open questions

None. All design choices are resolved from repository evidence (see Findings F-01 through F-04).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff conftest.py` confirming `_AW_TEST_SUITE_LOCK_DIR` is created with `0o700` permissions (with POSIX `chmod`), added to `_SANDBOX_ENV` under `"AW_SUITE_LOCK_DIR"`, restored and recreated if missing in `_restore_home_sandbox`, and `AW_SUITE_SLOT_HELD` is untouched, together with `python3 -m pytest tests/test_suite_slot_lock.py -k test_unit_tests_calling_run_suite_check_ignore_held_host_slots` output (`E-01`, exercised by `E-03`) showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff tests/__init__.py` confirming the `if not os.environ.get("AW_SUITE_LOCK_DIR"):` backstop creates a `0o700` temporary directory (with POSIX `chmod`) and registers `atexit` cleanup, together with the passing `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` output (`E-02`, exercised by `E-03`'s `tests`-import subprocess without `conftest.py`) showing 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff tests/test_suite_slot_lock.py` (and `git diff tests/slow_allowlist.txt` if modified) confirming `test_unit_tests_calling_run_suite_check_ignore_held_host_slots` holds both ambient slots (`suite-slot-0.lock` and `suite-slot-1.lock`), runs the positive saturation control, drives real `pytest` subprocesses on `tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid` and `tests/test_receipt_lane_record.py::TestReceiptLaneRecord::test_case_e_one_site_both_hosts` under both `XDG_RUNTIME_DIR` fallback and inherited `AW_SUITE_LOCK_DIR`, and checks the `tests/__init__.py` backstop; plus paste the full output of `python3 -m pytest tests/test_suite_slot_lock.py` showing 0 failures and 0 unlisted slow tests (`E-03`, exercising `conftest.py`, `tests/__init__.py`, `runner_shared.run_suite_check`, and `suite_cache.suite_slot`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste actual outputs of the targeted pytest command across all nine listed test modules (0 failures, 0 unlisted slow tests), bare `python3 -m pytest` (pass summary and 0 unlisted slow tests), `aw check plans` (0 errors), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 26viw-yeb87` commit hash (`E-04`).
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/26viw-yeb87.jsonl`): `conftest.py`, `tests/__init__.py`, `tests/test_suite_slot_lock.py`, and `tests/slow_allowlist.txt`, plus this plan file. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you must paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Run the full suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Commit only through `aw commit 26viw-yeb87 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner executes `aw ipd finalize`; in a hand-run session run `aw ipd finalize 26viw-yeb87 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).

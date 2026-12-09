---
id: 95waj-jic67
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95waj-jic67.jsonl; use `aw show 95waj-jic67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add behavioral regression tests for kiro.driver_begin pinned argv and child env

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `24vek-ved63` by adding behavioral regression tests that directly call `agent_workflows/runners/kiro.py::driver_begin` (alongside `driver_finalize` and `set_plan_approved`) without mocking the Kiro lifecycle wrappers. Commit `0044bef31` (Implementation Plan Document (IPD) `67gaq-zij25`) already applied the one-line production fix changing `argv_builder=runner_shared.aw_argv` to `argv_builder=runner_shared.pinned_module_argv` in `agent_workflows/runners/kiro.py::driver_begin`. However, no dedicated behavioral test currently guards `agent_workflows/runners/kiro.py::driver_begin` against passing a nonexistent `runner_shared` attribute or losing its pinned argument vector (`argv`), child environment, `AW_ISOLATED_BASELINE` overlay, or `--run-id` propagation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Extend shared driver_begin behavioral tests to all four host drivers

- [x] E-01 Update `tests/test_driver_begin_child_env.py` to add `pytestmark = pytest.mark.core` and import `kiro as kiro_runipd` and `codex as codex_runipd` from `agent_workflows.runners`. Expand `@pytest.mark.parametrize("host_module", ...)` in `test_driver_begin_child_env_pin`, `test_driver_begin_baseline_overlay`, and `test_driver_begin_run_id_propagation` from `[oc_runipd, agy_runipd]` to `[oc_runipd, agy_runipd, kiro_runipd, codex_runipd]` (`ids=["oc", "agy", "kiro", "codex"]`), and update the module docstring and `test_driver_begin_run_id_propagation` docstring to refer to all four host drivers (`oc`, `agy`, `kiro`, `codex`) instead of both host drivers.
  - Depends on: none
  - Expected outcome: `python3 -m pytest tests/test_driver_begin_child_env.py -v` passes all collected tests (re-derived at execution time) with zero failures, exercising `oc`, `agy`, `kiro`, and `codex` across child-environment pinning, `AW_ISOLATED_BASELINE` overlay, and `--run-id` propagation through `agent_workflows/runner_shared.py::driver_begin` without mocking the host wrappers, plus the unpinned-builder negative guard. `python3 -m ruff check --select F tests/test_driver_begin_child_env.py` exits `0`.
  - Execution state: performed

### Task group 2: Add Kiro lifecycle wrapper pinned-argv behavioral test in test_kiro_runipd.py

- [x] E-02 Add `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv` to `tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels` so `tests/test_kiro_runipd.py` directly invokes `kiro_runner.driver_begin`, `kiro_runner.driver_finalize`, and `kiro_runner.set_plan_approved` against a temporary git repository created with `_init_git_repo` and `_add_approved_plan` while patching only `runner_shared.subprocess.run`. Assert on the captured argv lists and keyword arguments as specified in `## Proposed changes` Section 2, using observable behavior only and zero source-inspection assertions.
  - Depends on: none
  - Expected outcome: `python3 -m pytest tests/test_kiro_runipd.py -k TestKiroQualificationAdmissionAndLabels -v` passes all collected tests (re-derived at execution time) with zero failures, proving that unmocked `agent_workflows/runners/kiro.py::driver_begin`, `driver_finalize`, and `set_plan_approved` resolve `agent_workflows/runner_shared.py::pinned_module_argv` and pass the pinned prefix, expected subcommands (`ipd begin`, `ipd finalize`, `set auto-approved`), `stdin=subprocess.DEVNULL`, `cwd=str(repo)`, `AW_PIN_KEEP_ROOT`, `AW_ISOLATED_BASELINE`, and `--run-id`. `python3 -m ruff check --select F tests/test_kiro_runipd.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run the static checks (`ruff`, `mypy`), targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), and repository integrity gates (`aw check meta`, `aw check release-gates`, and `aw sanitize --agent`) listed in `## Required tests / validation`.
  - Depends on: E-01, E-02
  - Expected outcome: Every command listed in `## Required tests / validation` exits `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runners/kiro.py::driver_begin`, `agent_workflows/runners/kiro.py::driver_finalize`, and `agent_workflows/runners/kiro.py::set_plan_approved` all pass `argv_builder=runner_shared.pinned_module_argv`. Both `driver_begin` and `driver_finalize` also pass `env_builder=pinned_child_env`, and `set_plan_approved` routes through `agent_workflows/runners/kiro.py::run_checked`, which binds `env_builder=pinned_child_env`.
- `agent_workflows/runner_shared.py::driver_begin` invokes `runner_shared.subprocess.run` with `cmd = argv_builder(["ipd", "begin", id6, "--actor", actor, "--dir", str(repo)])` plus `["--run-id", run_id]` when `run_id` is truthy, `cwd=str(repo)`, `env={**env_builder(), **begin_baseline_env(isolated)}`, and `stdin=subprocess.DEVNULL`.
- `agent_workflows/runner_shared.py::driver_finalize` invokes `runner_shared.subprocess.run` with `argv_builder(["ipd", "finalize", id6, "--actor", actor, "--message", message, "--apply", "--dir", str(repo), "--json"])` plus reconciliation and `--run-id` flags, `cwd=str(repo)`, `env` built from `env_builder()`, and `stdin=subprocess.DEVNULL`.
- `agent_workflows/runner_shared.py::set_plan_approved` acquires `integration_lock(repo)` when `(Path(repo) / ".git").exists()` (resolving the lock path via `attention._resolve_runs_repo_root`, not `runner_shared.subprocess.run`) and calls `run_checked(cmd, cwd=repo)` -> `runner_shared.subprocess.run`, where `cmd = argv_builder(["set", "auto-approved", id6, "--actor", labels.full_auto_actor, "--yes", commit_flag, "--dir", str(repo), "-m", message])`.
- `tests/test_codex_runipd.py::TestCodexQualificationAdmissionAndLabels.test_driver_begin_and_driver_finalize_use_pinned_module_argv` provides the sibling pattern for directly testing host driver lifecycle wrappers against `runner_shared.subprocess.run` and filtering captured commands by `expected_prefix = runner_shared.pinned_module_argv([])`.
- `tests/test_driver_begin_child_env.py` currently tests `oc` and `agy` only (`[oc_runipd, agy_runipd]`) and lacks `pytestmark = pytest.mark.core`, whereas `tests/test_kiro_runipd.py` carries `pytestmark = pytest.mark.core`. Bare `python3 -m pytest` selects tests marked `pytest.mark.core` (`conftest.py`) and runs with `-n auto --dist=worksteal -m 'not slow and not livecorpus'`. Do not pass `-n0`, an extra `-q`, or `-p no:randomly`.
- Tests must verify observable behavior and outcomes, not source code structure (no `inspect`, `ast`, regex, or source-text assertions).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| The one-line `argv_builder` defect in `kiro.driver_begin` already landed on `main` in commit `0044bef31` (IPD `67gaq-zij25`). | `agent_workflows/runners/kiro.py::driver_begin` | Verified via `git show 0044bef31 -- agent_workflows/runners/kiro.py` and direct inspection of `agent_workflows/runners/kiro.py`: `driver_begin` now passes `argv_builder=runner_shared.pinned_module_argv`. Scanning all `agent_workflows/runners/*.py` modules (`oc.py`, `agy.py`, `kiro.py`, `codex.py`) confirms every `set_plan_approved`, `driver_begin`, and `driver_finalize` wrapper passes `pinned_module_argv` and zero nonexistent `runner_shared.<attr>` references remain. | No edit to `agent_workflows/runners/kiro.py` is required. Including `agent_workflows/runners/kiro.py` in `Scope-Paths` would create an unnecessary `in_scope_unmodified` finding at `aw ipd finalize`. |
| `tests/test_driver_begin_child_env.py` covers only `oc` and `agy`, omitting `kiro` and `codex`, and is not marked `pytest.mark.core`. | `tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin`, `test_driver_begin_baseline_overlay`, `test_driver_begin_run_id_propagation` | Verified by reading `tests/test_driver_begin_child_env.py`: `@pytest.mark.parametrize("host_module", [oc_runipd, agy_runipd], ids=["oc", "agy"])` omits `kiro` and `codex`, and the module has no `pytestmark = pytest.mark.core`. | A regression in `kiro.driver_begin` or `codex.driver_begin` argv or child-environment wiring would not fail the shared `driver_begin` test module or bare `python3 -m pytest`. |
| Every existing test in `tests/test_kiro_runipd.py` mocks `kiro_runner.driver_begin` and `kiro_runner.driver_finalize`. | `tests/test_kiro_runipd.py` | `git grep -n "driver_begin\|driver_finalize" tests/test_kiro_runipd.py` shows only `mock.patch.object(kiro_runner, "driver_begin", ...)` and `mock.patch.object(kiro_runner, "driver_finalize", ...)` sites; no test calls `kiro_runner.driver_begin`, `kiro_runner.driver_finalize`, or `kiro_runner.set_plan_approved` directly. | Unlike Codex (`tests/test_codex_runipd.py::TestCodexQualificationAdmissionAndLabels.test_driver_begin_and_driver_finalize_use_pinned_module_argv`), Kiro's own driver suite has no direct behavioral guard on its lifecycle wrappers, which allowed `runner_shared.aw_argv` to ship unnoticed despite `runner_shared.__getattr__` and disabled `attr-defined` in mypy. |

## Proposed changes (ordered, validatable)

### 1. Expand `tests/test_driver_begin_child_env.py` to all four host drivers and mark it `core` (`E-01`)

1. Update the module docstring in `tests/test_driver_begin_child_env.py` to state that it guards `runner_shared.driver_begin` across all four host drivers (`oc`, `agy`, `kiro`, `codex`) and note backlog item `24vek-ved63` alongside the existing provenance.
2. Add `pytestmark = pytest.mark.core` after the imports so bare `python3 -m pytest` always executes this fast mocked behavioral suite (under 2 seconds total, zero real subprocess launches).
3. Update the runner import from:
   ```python
   from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
   ```
   to:
   ```python
   from agent_workflows.runners import (
       agy as agy_runipd,
       codex as codex_runipd,
       kiro as kiro_runipd,
       oc as oc_runipd,
   )
   ```
4. Update the `host_module` parametrization on `test_driver_begin_child_env_pin`, `test_driver_begin_baseline_overlay`, and `test_driver_begin_run_id_propagation` to:
   ```python
   @pytest.mark.parametrize(
       "host_module",
       [oc_runipd, agy_runipd, kiro_runipd, codex_runipd],
       ids=["oc", "agy", "kiro", "codex"],
   )
   ```
   (keeping `@pytest.mark.parametrize("isolated", [False, True])` on the first two tests).
5. Update `test_driver_begin_run_id_propagation`'s docstring from `"Assert run_id is propagated via --run-id flag on both hosts."` to `"Assert run_id is propagated via --run-id flag across all host drivers."`.

### 2. Add a direct Kiro lifecycle wrapper test in `tests/test_kiro_runipd.py` (`E-02`)

In `tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels`, add `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv(self, tmp_path: Path) -> None`:

1. Initialize a temporary git repository `repo = tmp_path / "repo"` using `_init_git_repo(repo)` and write an approved plan `plan_path = _add_approved_plan(repo, id6="kir103", order=1, slug="lifecycle-argv")`.
2. Capture `(list(argv), dict(kw))` in a list `seen_calls` by patching `runner_shared.subprocess.run` with a fake returning `subprocess.CompletedProcess(list(argv), 0, stdout="ok\n", stderr="")`.
3. Inside the patch context, directly call all three unmocked Kiro lifecycle wrappers:
   - `rc_b, out_b = kiro_runner.driver_begin(repo, "kir103", "aw kiro run", isolated=True, run_id="run-kiro-argv")`
   - `rc_f, out_f = kiro_runner.driver_finalize(repo, plan_path, "kir103", "aw kiro run", "done", run_id="run-kiro-argv")`
   - `kiro_runner.set_plan_approved(repo, "kir103", "approved")`
4. Assert:
   - `rc_b == 0` and `out_b == "ok"`.
   - `rc_f == 0` and `out_f == "ok"`.
   - Filter `aw_calls = [(argv, kw) for argv, kw in seen_calls if argv[: len(expected_prefix)] == expected_prefix]` using `expected_prefix = runner_shared.pinned_module_argv([])` and `expected_root = runner_shared.runner_package_root()`, and assert `len(aw_calls) == 3`.
   - For call 0 (`driver_begin`):
     - `argv[len(expected_prefix) :] == ["ipd", "begin", "kir103", "--actor", "aw kiro run", "--dir", str(repo), "--run-id", "run-kiro-argv"]`.
     - `kw["stdin"] is subprocess.DEVNULL` and `kw["cwd"] == str(repo)`.
     - `kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root` and `kw["env"]["AW_ISOLATED_BASELINE"] == "1"`.
   - For call 1 (`driver_finalize`):
     - `argv[len(expected_prefix) : len(expected_prefix) + 3] == ["ipd", "finalize", "kir103"]`.
     - `"--run-id"` and `"run-kiro-argv"` appear consecutively in `argv`.
     - `kw["stdin"] is subprocess.DEVNULL` and `kw["cwd"] == str(repo)`.
     - `kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root`.
   - For call 2 (`set_plan_approved`):
     - `argv[len(expected_prefix) : len(expected_prefix) + 5] == ["set", "auto-approved", "kir103", "--actor", kiro_runner.KIRO_HOST_LABELS.full_auto_actor]`.
     - `kw["stdin"] is subprocess.DEVNULL` and `kw["cwd"] == str(repo)`.
     - `kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `tests/test_driver_begin_child_env.py` and `tests/test_kiro_runipd.py` are declared in `Scope-Paths`. Including `codex` alongside `kiro` in `tests/test_driver_begin_child_env.py` closes the host-matrix gap in that one shared parametrization line without adding any extra file or production edit.
- Under-scope: none for backlog item `24vek-ved63`. Both requirements of `24vek-ved63` are satisfied: (1) `agent_workflows/runners/kiro.py::driver_begin` already passes `argv_builder=runner_shared.pinned_module_argv` (commit `0044bef31`), verified across all four host runners with zero remaining nonexistent `runner_shared` attributes; and (2) `E-01` and `E-02` add direct behavioral tests calling `kiro.driver_begin` (plus `driver_finalize` and `set_plan_approved`) in both the shared cross-host guard (`tests/test_driver_begin_child_env.py`) and the Kiro driver suite (`tests/test_kiro_runipd.py`).

## Required tests / validation

- Lint check on modified test files: `python3 -m ruff check --select F tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py` (expect exit `0`, `All checks passed!`).
- Static type check on Kiro driver module: `python3 -m mypy agent_workflows/runners/kiro.py` (expect exit `0`, `Success: no issues found in 1 source file`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py tests/test_codex_runipd.py` (expect exit `0`, zero failures).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. No specification under `.aw/records/specs/`, `README.md`, or `CHANGELOG.md` requires updates: the one-line internal fix to `agent_workflows/runners/kiro.py::driver_begin` already landed in commit `0044bef31` (IPD `67gaq-zij25`), and this plan adds regression tests only without changing any documented user-facing interface.

## Open questions

### OQ-01: Should `agent_workflows/runners/kiro.py` be listed in `Scope-Paths`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Commit `0044bef31` (IPD `67gaq-zij25`) already changed `argv_builder=runner_shared.aw_argv` to `argv_builder=runner_shared.pinned_module_argv` in `agent_workflows/runners/kiro.py::driver_begin`, and all three lifecycle wrappers in `agent_workflows/runners/kiro.py` (`set_plan_approved`, `driver_begin`, `driver_finalize`) already pass `runner_shared.pinned_module_argv`. Leaving `agent_workflows/runners/kiro.py` out of `Scope-Paths` avoids a guaranteed `in_scope_unmodified` finding during `aw ipd finalize` while `E-01` and `E-02` directly execute and verify `kiro.driver_begin` at runtime. Recommendation strength: strong.

### OQ-02: Should `tests/test_driver_begin_child_env.py` include `codex` alongside `kiro` and add `pytestmark = pytest.mark.core`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `agent_workflows/runners/codex.py::driver_begin` implements the identical signature and contract (`env_builder=pinned_child_env`, `argv_builder=runner_shared.pinned_module_argv`, `isolated`, `run_id`) as `oc`, `agy`, and `kiro`. Including both `kiro` and `codex` covers all four shipped host drivers in one parametrization edit, and marking the fast mocked file `pytest.mark.core` guarantees bare `python3 -m pytest` executes it on every merge gate. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff tests/test_driver_begin_child_env.py` showing `pytestmark = pytest.mark.core` and the four-host parametrization (`oc`, `agy`, `kiro`, `codex`) pinning child environment, `AW_ISOLATED_BASELINE` overlay, and `--run-id` propagation across all four host drivers, together with the passing outputs (exit `0`, zero failures on the re-derived collected test set) of `python3 -m pytest tests/test_driver_begin_child_env.py -v` (confirming `oc`, `agy`, `kiro`, and `codex` cases ran and passed) and `python3 -m ruff check --select F tests/test_driver_begin_child_env.py`.
  - Observed evidence:
    - `git diff tests/test_driver_begin_child_env.py`:
      ```diff
      diff --git a/tests/test_driver_begin_child_env.py b/tests/test_driver_begin_child_env.py
      index 93d50205e..8e018ce96 100644
      --- a/tests/test_driver_begin_child_env.py
      +++ b/tests/test_driver_begin_child_env.py
      @@ -1,8 +1,10 @@
       """Behavioral tests for driver_begin child environment pin and baseline overlay.

      -Restored by backlog 35dax-vak38 / plan 71buv-ker13 (site S-26 in 13gin-wec89).
      +Restored by backlog 35dax-vak38 / plan 71buv-ker13 (site S-26 in 13gin-wec89) and
      +extended to all four host drivers by backlog 24vek-ved63 / plan 95waj-jic67.
       Guards the tool-identity pin and baseline overlay handed to the `aw ipd begin` child
      -process by `runner_shared.driver_begin` across both host drivers (oc_runipd, agy_runipd).
      +process by `runner_shared.driver_begin` across all four host drivers
      +(`oc`, `agy`, `kiro`, `codex`).
       """

       from __future__ import annotations
      @@ -17,7 +19,14 @@ import unittest.mock
       import pytest

       from agent_workflows import runner_shared
      -from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
      +from agent_workflows.runners import (
      +    agy as agy_runipd,
      +    codex as codex_runipd,
      +    kiro as kiro_runipd,
      +    oc as oc_runipd,
      +)
      +
      +pytestmark = pytest.mark.core


       class _LaunchSpy:
      @@ -51,7 +60,11 @@ def _clean_environ() -> dict[str, str]:


       @pytest.mark.parametrize("isolated", [False, True])
      -@pytest.mark.parametrize("host_module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
      +@pytest.mark.parametrize(
      +    "host_module",
      +    [oc_runipd, agy_runipd, kiro_runipd, codex_runipd],
      +    ids=["oc", "agy", "kiro", "codex"],
      +)
       def test_driver_begin_child_env_pin(host_module: Any, isolated: bool) -> None:
           """Assert child process receives runner tool-identity pin and DEVNULL stdin."""
           spy = _LaunchSpy()
      @@ -86,7 +99,11 @@ def test_driver_begin_child_env_pin(host_module: Any, isolated: bool) -> None:


       @pytest.mark.parametrize("isolated", [False, True])
      -@pytest.mark.parametrize("host_module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
      +@pytest.mark.parametrize(
      +    "host_module",
      +    [oc_runipd, agy_runipd, kiro_runipd, codex_runipd],
      +    ids=["oc", "agy", "kiro", "codex"],
      +)
       def test_driver_begin_baseline_overlay(host_module: Any, isolated: bool) -> None:
           """Assert AW_ISOLATED_BASELINE is overlayed exactly when isolated=True."""
           spy = _LaunchSpy()
      @@ -106,9 +123,13 @@ def test_driver_begin_baseline_overlay(host_module: Any, isolated: bool) -> None
               assert "AW_ISOLATED_BASELINE" not in spy.env


      -@pytest.mark.parametrize("host_module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
      +@pytest.mark.parametrize(
      +    "host_module",
      +    [oc_runipd, agy_runipd, kiro_runipd, codex_runipd],
      +    ids=["oc", "agy", "kiro", "codex"],
      +)
       def test_driver_begin_run_id_propagation(host_module: Any) -> None:
      -    """Assert run_id is propagated via --run-id flag on both hosts."""
      +    """Assert run_id is propagated via --run-id flag across all host drivers."""
           spy_with = _LaunchSpy()
           with (
               unittest.mock.patch.dict(os.environ, _clean_environ(), clear=True),
      ```
    - `python3 -m pytest tests/test_driver_begin_child_env.py -v` (exit `0`): `21 passed in 2.41s`, `0 unlisted slow tests`.
    - `python3 -m pytest tests/test_driver_begin_child_env.py -vv` (exit `0`, confirming all 21 `oc`, `agy`, `kiro`, and `codex` cases plus negative guard):
      ```text
      [gw4] [  4%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[kiro-False]
      [gw1] [  9%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[codex-True]
      [gw0] [ 14%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[kiro-False]
      [gw5] [ 19%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[agy-True]
      [gw3] [ 23%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_run_id_propagation[oc]
      [gw4] [ 28%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[oc-True]
      [gw2] [ 33%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[codex-False]
      [gw5] [ 38%] PASSED tests/test_driver_begin_child_env.py::test_unpinned_builder_fails_pin_assertions
      [gw3] [ 42%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[oc-False]
      [gw1] [ 47%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_run_id_propagation[agy]
      [gw4] [ 52%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[agy-True]
      [gw5] [ 57%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[oc-False]
      [gw0] [ 61%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[codex-False]
      [gw2] [ 66%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[kiro-True]
      [gw3] [ 71%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_run_id_propagation[kiro]
      [gw4] [ 76%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[agy-False]
      [gw5] [ 80%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[kiro-True]
      [gw1] [ 85%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_run_id_propagation[codex]
      [gw2] [ 90%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[oc-True]
      [gw0] [ 95%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_baseline_overlay[agy-False]
      [gw3] [100%] PASSED tests/test_driver_begin_child_env.py::test_driver_begin_child_env_pin[codex-True]
      ============================== 21 passed in 2.45s ==============================
      ```
    - `python3 -m ruff check --select F tests/test_driver_begin_child_env.py` (exit `0`): `All checks passed!`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_kiro_runipd.py` showing the new behavioral test in `tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels` (for example `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`) directly invoking `agent_workflows/runners/kiro.py::driver_begin`, `driver_finalize`, and `set_plan_approved` and asserting the pinned argv prefix, subcommands, `stdin is subprocess.DEVNULL`, `cwd`, `AW_PIN_KEEP_ROOT`, `AW_ISOLATED_BASELINE`, and `--run-id`, together with the passing outputs (exit `0`, zero failures on the re-derived collected test set) of `python3 -m pytest tests/test_kiro_runipd.py -k TestKiroQualificationAdmissionAndLabels -v` and `python3 -m ruff check --select F tests/test_kiro_runipd.py`.
  - Observed evidence:
    - `git diff tests/test_kiro_runipd.py`:
      ```diff
      diff --git a/tests/test_kiro_runipd.py b/tests/test_kiro_runipd.py
      index fd0c5fbc6..51d385bb8 100644
      --- a/tests/test_kiro_runipd.py
      +++ b/tests/test_kiro_runipd.py
      @@ -330,6 +330,102 @@ class TestKiroQualificationAdmissionAndLabels:
               assert rc == 2
               assert not runs_root.exists() or not list(runs_root.iterdir())

      +    def test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv(
      +        self, tmp_path: Path
      +    ) -> None:
      +        repo = tmp_path / "repo"
      +        _init_git_repo(repo)
      +        plan_path = _add_approved_plan(
      +            repo, id6="kir103", order=1, slug="lifecycle-argv"
      +        )
      +
      +        seen_calls: list[tuple[list[str], dict[str, Any]]] = []
      +
      +        def _fake_subproc_run(
      +            argv: list[str], *a: Any, **kw: Any
      +        ) -> subprocess.CompletedProcess[str]:
      +            del a
      +            seen_calls.append((list(argv), dict(kw)))
      +            return subprocess.CompletedProcess(list(argv), 0, stdout="ok\n", stderr="")
      +
      +        with mock.patch.object(
      +            runner_shared.subprocess, "run", side_effect=_fake_subproc_run
      +        ):
      +            rc_b, out_b = kiro_runner.driver_begin(
      +                repo,
      +                "kir103",
      +                "aw kiro run",
      +                isolated=True,
      +                run_id="run-kiro-argv",
      +            )
      +            rc_f, out_f = kiro_runner.driver_finalize(
      +                repo,
      +                plan_path,
      +                "kir103",
      +                "aw kiro run",
      +                "done",
      +                run_id="run-kiro-argv",
      +            )
      +            kiro_runner.set_plan_approved(repo, "kir103", "approved")
      +
      +        assert rc_b == 0
      +        assert out_b == "ok"
      +        assert rc_f == 0
      +        assert out_f == "ok"
      +
      +        expected_prefix = runner_shared.pinned_module_argv([])
      +        expected_root = runner_shared.runner_package_root()
      +        aw_calls = [
      +            (argv, kw)
      +            for argv, kw in seen_calls
      +            if argv[: len(expected_prefix)] == expected_prefix
      +        ]
      +        assert len(aw_calls) == 3
      +
      +        begin_argv, begin_kw = aw_calls[0]
      +        assert begin_argv[len(expected_prefix) :] == [
      +            "ipd",
      +            "begin",
      +            "kir103",
      +            "--actor",
      +            "aw kiro run",
      +            "--dir",
      +            str(repo),
      +            "--run-id",
      +            "run-kiro-argv",
      +        ]
      +        assert begin_kw["stdin"] is subprocess.DEVNULL
      +        assert begin_kw["cwd"] == str(repo)
      +        assert begin_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root
      +        assert begin_kw["env"]["AW_ISOLATED_BASELINE"] == "1"
      +
      +        finalize_argv, finalize_kw = aw_calls[1]
      +        assert finalize_argv[len(expected_prefix) : len(expected_prefix) + 3] == [
      +            "ipd",
      +            "finalize",
      +            "kir103",
      +        ]
      +        run_id_idx = finalize_argv.index("--run-id")
      +        assert finalize_argv[run_id_idx : run_id_idx + 2] == [
      +            "--run-id",
      +            "run-kiro-argv",
      +        ]
      +        assert finalize_kw["stdin"] is subprocess.DEVNULL
      +        assert finalize_kw["cwd"] == str(repo)
      +        assert finalize_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root
      +
      +        approve_argv, approve_kw = aw_calls[2]
      +        assert approve_argv[len(expected_prefix) : len(expected_prefix) + 5] == [
      +            "set",
      +            "auto-approved",
      +            "kir103",
      +            "--actor",
      +            kiro_runner.KIRO_HOST_LABELS.full_auto_actor,
      +        ]
      +        assert approve_kw["stdin"] is subprocess.DEVNULL
      +        assert approve_kw["cwd"] == str(repo)
      +        assert approve_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root
      +

       class TestKiroTwoLaneEndToEndQueueAndPromptParity:
           """(2) Two-lane isolated queue execution, fresh-session verification, integration, and prompt audit."""
      ```
    - `python3 -m pytest tests/test_kiro_runipd.py -k TestKiroQualificationAdmissionAndLabels -v` (exit `0`): `3 passed in 4.79s`, `0 unlisted slow tests`.
    - `python3 -m pytest tests/test_kiro_runipd.py -k TestKiroQualificationAdmissionAndLabels -vv` (exit `0`):
      ```text
      [gw5] [ 33%] PASSED tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels::test_kiro_host_labels_local_and_runner_shared_stays_two_host
      [gw4] [ 66%] PASSED tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels::test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv
      [gw3] [100%] PASSED tests/test_kiro_runipd.py::TestKiroQualificationAdmissionAndLabels::test_v2_and_unqualified_and_expired_kiro_refused_before_run_creation
      ============================== 3 passed in 3.48s ===============================
      ```
    - `python3 -m ruff check --select F tests/test_kiro_runipd.py` (exit `0`): `All checks passed!`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py`; (2) `python3 -m mypy agent_workflows/runners/kiro.py`; (3) `python3 -m pytest tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py tests/test_codex_runipd.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/runners/kiro.py` -> exit `0`: `Success: no issues found in 1 source file`
    3. `python3 -m pytest tests/test_driver_begin_child_env.py tests/test_kiro_runipd.py tests/test_codex_runipd.py` -> exit `0`: `68 passed in 11.87s`
    4. `python3 -m pytest` -> exit `0`: `4381 passed, 1 skipped, 11 warnings in 145.05s (0:02:25)` (core-tier wall-time budget did not trigger).
    5. `aw check meta` -> exit `0`: `0 metadata drift findings across 3913 record(s)`.
       `aw check release-gates` -> exit `0`: `CONFORMS  74 release-gates checked` (`backlog 49`, `specs 14`, `plans 10`, `releases 1`, `errors 0`, `warnings 0`, `info 0`).
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11824,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` and `OQ-02` are resolved and non-blocking; no unresolved open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`tests/test_driver_begin_child_env.py`, `tests/test_kiro_runipd.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 95waj-jic67 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run`, `aw agy run`, `aw kiro run`, or `aw codex run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 95waj-jic67 --actor <agent/model>` before editing, then run `aw ipd lint 95waj-jic67 --phase pre-transition` followed by `aw ipd finalize 95waj-jic67 --actor <agent/model> --message "<summary>" --apply` on completion.

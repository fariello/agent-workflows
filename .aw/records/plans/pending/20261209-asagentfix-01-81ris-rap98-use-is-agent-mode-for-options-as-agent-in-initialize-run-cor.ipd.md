---
id: 81ris-rap98
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/81ris-rap98.jsonl; use `aw show 81ris-rap98`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Use is_agent_mode for options.as_agent in _initialize_run_core_once

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/runner_shared.py::_initialize_run_core_once` so it computes `state["options"]["as_agent"]` by calling `is_agent_mode(args)` instead of `bool(getattr(args, "as_agent", False) or getattr(args, "agent", False))`. This Implementation Plan Document (IPD) implements graduated backlog item `15suh-cud57` so runners that accept both a custom agent name (`--agent <name>`) and bare `--agent` machine-output mode via `nargs="?", const=True` do not coerce a string agent name into `options["as_agent"] = True`. It also adds behavioral regression tests in `tests/test_initialize_as_agent_coercion.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Compute options["as_agent"] via is_agent_mode(args)

- [x] E-01 In `agent_workflows/runner_shared.py::_initialize_run_core_once`, replace `"as_agent": bool(getattr(args, "as_agent", False) or getattr(args, "agent", False))` in the `state["options"]` dictionary with `"as_agent": is_agent_mode(args)`. Leave `is_agent_mode` and all other keys in `state["options"]` unchanged.
  - Depends on: none
  - Expected outcome: `_initialize_run_core_once` delegates `state["options"]["as_agent"]` to `is_agent_mode(args)`, so a string `args.agent` value with `args.as_agent=False` records `state["options"]["as_agent"] == False`, while `args.as_agent=True` or `args.agent is True` records `True`. Both `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests in tests/test_initialize_as_agent_coercion.py

- [x] E-02 Create `tests/test_initialize_as_agent_coercion.py` marked with `pytestmark = pytest.mark.core` containing behavioral regression tests that exercise both `agent_workflows/runner_shared.py::initialize_run_core` directly and `agent_workflows/runners/oc.py::initialize_run` end-to-end with real parser output from `agent_workflows/runners/oc.py::build_parser`. Assert only on persisted `state.json` fields and return values, without inspecting source code. Cover six scenarios: (a) direct `initialize_run_core` with `agent="build", as_agent=False` records `state["options"]["as_agent"] is False`; (b) direct `initialize_run_core` with `agent=True, as_agent=False` (bare `--agent`) records `state["options"]["as_agent"] is True`; (c) direct `initialize_run_core` with `agent="custom-agent", as_agent=True` records `state["options"]["as_agent"] is True`; (d) direct `initialize_run_core` with `agent=None, as_agent=True` and with `as_agent=True` and no `agent` attribute (`agy`/`codex` parser shape) both record `state["options"]["as_agent"] is True`; (e) direct `initialize_run_core` with `agent=None, as_agent=False`, with `agent="", as_agent=False`, and with neither attribute present records `state["options"]["as_agent"] is False`; and (f) `oc.build_parser().parse_args(...)` passed into `oc.initialize_run` (with `XDG_CONFIG_HOME` and `AW_CONFIG_DIR` isolated to an empty temporary directory) confirms that `["start", "--repo", str(repo), "--prepare-only", "--agent", "build", "all"]` persists `options["as_agent"] is False` and `options["agent"] == "build"`, `["start", "--repo", str(repo), "--prepare-only", "all", "--agent"]` persists `options["as_agent"] is True` and `options["agent"] is None`, `["start", "--repo", str(repo), "--prepare-only", "--agent", "build", "--as-agent", "all"]` persists `options["as_agent"] is True` and `options["agent"] == "build"`, and `["start", "--repo", str(repo), "--prepare-only", "--as-agent", "all"]` persists `options["as_agent"] is True` and `options["agent"] is None`.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_initialize_as_agent_coercion.py` passes via `python3 -m pytest tests/test_initialize_as_agent_coercion.py`, verifies observable `state.json` output only (zero source-inspection or code-pinning assertions), and `python3 -m ruff check --select F tests/test_initialize_as_agent_coercion.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run static checks (`python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_initialize_as_agent_coercion.py` and `python3 -m mypy agent_workflows/runner_shared.py`), targeted pytest suites (`python3 -m pytest tests/test_initialize_as_agent_coercion.py tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_kiro_runipd.py`), bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::is_agent_mode` already defines the canonical boolean check for runner machine-output mode (`aw.agent/v1` JSON Lines (JSONL)): it returns `False` when `args is None`, returns `True` when `bool(getattr(args, "as_agent", False))` is true, and otherwise returns `getattr(args, "agent", None) is True` (strict identity against `True`, so any string agent name returns `False`).
- Command-line interface (CLI) parsers on the four shipped runners fall into two shapes for `--agent`:
  - `agent_workflows/runners/oc.py::build_parser` and `agent_workflows/runners/kiro.py::build_parser` register `--agent` with `nargs="?", const=True, default=None` (accepting either a custom agent name string or bare `--agent`) alongside `--as-agent` (`dest="as_agent", action="store_true", default=False`).
  - `agent_workflows/runners/agy.py::build_parser` and `agent_workflows/runners/codex.py::build_parser` register `--agent` and `--as-agent` together with `dest="as_agent", action="store_true", default=False`.
- `agent_workflows/runners/oc.py::initialize_run` passes its parsed `args` namespace directly to `runner_shared.initialize_run_core(args, ...)` without clearing a string `args.agent`, so `aw oc run --agent <name>` currently persists `state["options"]["as_agent"] = True`.
- `agent_workflows/runners/kiro.py::initialize_run` calls `_extract_kiro_agent_and_sanitize_args(args)`, which extracts `kiro_agent` and sets `sanitized.agent = False` on a shallow copy specifically as a temporary workaround for this defect while `15suh-cud57` was filed from executed plan `92tab-hes52`.
- All other `args`-based machine-mode checks in `agent_workflows/runner_shared.py` (`enforce_red_ci_gate`, `handle_unexpected_runner_failure`) and all four runner modules already call `runner_shared.is_agent_mode(args)`.
- Bare `python3 -m pytest` selects tests marked `pytest.mark.core` and enforces the repository core-tier wall-time budget; do not pass `-n0`, an extra `-q`, or `-p no:randomly`. Tests must verify observable behavior and outcomes and must not inspect source code with `inspect`, `ast`, regex, or line counts.
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_initialize_run_core_once` coerces any non-empty string `args.agent` to `True` when computing `state["options"]["as_agent"]`. | `agent_workflows/runner_shared.py::_initialize_run_core_once` | Reproduced directly at HEAD: `oc.build_parser().parse_args(["start", "--agent", "build", "all"])` yields `args.agent == "build"` and `args.as_agent == False`; `bool(getattr(args, "as_agent", False) or getattr(args, "agent", False))` evaluates to `True`, whereas `runner_shared.is_agent_mode(args)` evaluates to `False`. | Every `aw oc run --agent <name>` invocation (and any caller passing a string `args.agent` directly to `initialize_run_core`) wrongly persists `options["as_agent"] = True` in `state.json`. |
| `is_agent_mode(args)` already handles all four runner parser combinations accurately. | `agent_workflows/runner_shared.py::is_agent_mode` | Reproduced directly at HEAD across all five cases: string `--agent` (`False`), bare `--agent` with `agent=True` (`True`), string `--agent` plus `--as-agent` (`True`), `--as-agent` only (`True`), and neither flag (`False`). | Replacing the inline boolean expression in `_initialize_run_core_once` with `is_agent_mode(args)` removes the divergence without altering `is_agent_mode` or any runner parser. |
| `agent_workflows/runners/oc.py::build_parser` parses bare `--agent` with `nargs="?"`, which consumes a following non-flag token if placed before the positional selector. | `agent_workflows/runners/oc.py::build_parser` | Verified directly at HEAD: `["start", "--repo", "/tmp/r", "--prepare-only", "all", "--agent"]` parses `agent=True, as_agent=False, selectors=["all"]`, whereas `["start", "--repo", "/tmp/r", "--prepare-only", "--agent", "build", "all"]` parses `agent="build", as_agent=False, selectors=["all"]`. | End-to-end tests driving `oc.build_parser().parse_args` must place bare `--agent` after the positional selector so `argparse` sets `agent=True` rather than consuming `"all"` as the custom agent name. |

## Proposed changes (ordered, validatable)

### 1. Delegate `options["as_agent"]` to `is_agent_mode(args)` in `agent_workflows/runner_shared.py` (`E-01`)

1. In `agent_workflows/runner_shared.py::_initialize_run_core_once`, locate the `"as_agent"` entry inside the `state["options"]` dictionary literal:
   ```python
   "as_agent": bool(
       getattr(args, "as_agent", False) or getattr(args, "agent", False)
   ),
   ```
2. Replace it with:
   ```python
   "as_agent": is_agent_mode(args),
   ```
3. Leave `is_agent_mode`, all other `state["options"]` keys, and all runner modules unchanged.

```mermaid
flowchart TD
    A["Caller invokes runner start"] --> B{"Runner parser for --agent"}
    B -->|oc or kiro with --agent name| C["args.agent = name string; args.as_agent = False"]
    B -->|oc or kiro with bare --agent| D["args.agent = True; args.as_agent = False"]
    B -->|oc or kiro with --agent name and --as-agent| E["args.agent = name string; args.as_agent = True"]
    B -->|agy or codex with --agent or --as-agent| F["args.as_agent = True; no args.agent"]
    B -->|No agent or as-agent flag| G["args.agent = None or absent; args.as_agent = False"]
    C --> H["_initialize_run_core_once calls is_agent_mode(args)"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"bool(args.as_agent) or args.agent is True?"}
    I -->|Yes| J["state.options.as_agent = True"]
    I -->|No| K["state.options.as_agent = False"]
```

### 2. Add behavioral regression tests in `tests/test_initialize_as_agent_coercion.py` (`E-02`)

Create `tests/test_initialize_as_agent_coercion.py` with `pytestmark = pytest.mark.core`. Build isolated temporary git repositories using `tests/repo_template.py::copy_template_repo` and `tests/record_builder.py::RecordBuilder` with one approved plan, and assert on the persisted JSON loaded from `run_dir / "state.json"`:

1. **Direct `agent_workflows/runner_shared.py::initialize_run_core` matrix**:
   - Call `runner_shared.initialize_run_core` with `prepare_only=True` and lightweight stub callbacks (matching the pattern in `tests/test_fix_it_global_caps.py::TestFrozenFixItCaps.test_initialize_run_core_freezes_fix_it_caps`) across each combination of `agent` and `as_agent`:
     - `agent="build", as_agent=False` -> assert `state["options"]["as_agent"] is False`;
     - `agent=True, as_agent=False` -> assert `state["options"]["as_agent"] is True`;
     - `agent="custom-agent", as_agent=True` -> assert `state["options"]["as_agent"] is True`;
     - `agent=None, as_agent=True` -> assert `state["options"]["as_agent"] is True`;
     - `argparse.Namespace` with `as_agent=True` and no `agent` attribute (`agy`/`codex` parser shape) -> assert `state["options"]["as_agent"] is True`;
     - `agent=None, as_agent=False` -> assert `state["options"]["as_agent"] is False`;
     - `agent="", as_agent=False` -> assert `state["options"]["as_agent"] is False`;
     - `argparse.Namespace` without `agent` or `as_agent` attributes -> assert `state["options"]["as_agent"] is False`.
2. **Real `oc` CLI parser and `agent_workflows/runners/oc.py::initialize_run` integration**:
   - Isolate `XDG_CONFIG_HOME` and `AW_CONFIG_DIR` to an empty temporary directory via `unittest.mock.patch.dict(os.environ, ..., clear=False)` so host user profile configuration cannot affect the test.
   - Parse each argv vector with `agent_workflows/runners/oc.py::build_parser` (`oc.build_parser().parse_args(...)`), pass the resulting namespace to `agent_workflows/runners/oc.py::initialize_run`, and inspect `state.json`:
     - `["start", "--repo", str(repo), "--prepare-only", "--agent", "build", "all"]` -> assert `state["options"]["as_agent"] is False` and `state["options"]["agent"] == "build"`;
     - `["start", "--repo", str(repo), "--prepare-only", "all", "--agent"]` -> assert `state["options"]["as_agent"] is True` and `state["options"]["agent"] is None`;
     - `["start", "--repo", str(repo), "--prepare-only", "--agent", "build", "--as-agent", "all"]` -> assert `state["options"]["as_agent"] is True` and `state["options"]["agent"] == "build"`;
     - `["start", "--repo", str(repo), "--prepare-only", "--as-agent", "all"]` -> assert `state["options"]["as_agent"] is True` and `state["options"]["agent"] is None`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Removing the `setattr(sanitized, "agent", False)` workaround in `agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args`: out of scope for backlog item `15suh-cud57`. That helper still extracts `kiro_agent` from `--kiro-agent` or `--agent` before `resolve_launch_profile`, and setting `sanitized.agent = False` on a shallow copy remains compatible with `is_agent_mode(args)` (see `OQ-01`).
  - Carrier-Declined: `_extract_kiro_agent_and_sanitize_args` still performs `kiro_agent` extraction and remains safe alongside `is_agent_mode(args)`, so no follow-up removal is needed.
- Changing downstream persisted-state readers `agent_workflows/runner_shared.py::report_red_ci_warning` and `agent_workflows/runner_shared.py::ring_bell_on_first_park`, which check `bool(options.get("agent"))` on persisted `state.json` dictionaries rather than CLI `args` during run initialization: separate from `15suh-cud57` and outside this plan's scope.
  - Carrier-Declined: separate from backlog item `15suh-cud57` (which scopes the fix to CLI `args` handling in `_initialize_run_core_once`); persisted-state `options.get("agent")` readers are intentionally excluded from this plan.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py` and `tests/test_initialize_as_agent_coercion.py` are declared in `Scope-Paths`. `agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args` is intentionally left unchanged because it still extracts `kiro_agent` from `--kiro-agent` and `--agent` before `resolve_launch_profile` and does not conflict with `is_agent_mode(args)`.
- Under-scope: none for backlog item `15suh-cud57`. Searching `agent_workflows/runner_shared.py` for `getattr(args, "agent"` confirmed three sites: `is_agent_mode` (canonical strict check `is True`), `_initialize_run_core_once`'s single-action state-profile block (already guards with `isinstance(_raw_agent, str)`), and `_initialize_run_core_once`'s `options["as_agent"]` assignment (fixed in `E-01`). Downstream state-dictionary readers (`agent_workflows/runner_shared.py::report_red_ci_warning` and `agent_workflows/runner_shared.py::ring_bell_on_first_park`, which read `options.get("agent")` from persisted `state.json` rather than `args` during run initialization) are separate from `15suh-cud57` and outside this plan's scope.

## Required tests / validation

- Lint check on modified and added files: `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_initialize_as_agent_coercion.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/runner_shared.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_initialize_as_agent_coercion.py tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_kiro_runipd.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. No specification under `.aw/records/specs/` or user-facing document prescribes the inline boolean expression in `_initialize_run_core_once`. Replacing it with `is_agent_mode(args)` aligns persisted `state["options"]["as_agent"]` with the existing CLI help contract for `--agent` and `--as-agent` without changing any documented interface.

## Open questions

### OQ-01: Should this plan also remove the `setattr(sanitized, "agent", False)` workaround in `agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Backlog item `15suh-cud57` explicitly scopes the fix to replacing the `options["as_agent"]` expression in `agent_workflows/runner_shared.py::_initialize_run_core_once` with `is_agent_mode(args)`. `agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args` continues to perform the separate task of extracting `kiro_agent` from `--kiro-agent` or `--agent` before `resolve_launch_profile`, and setting `sanitized.agent = False` on a shallow copy remains safe and compatible with `is_agent_mode(args)` because `sanitized.as_agent` is preserved and bare `--agent` (`raw_agent is True`) is not a string. Leaving `agent_workflows/runners/kiro.py` untouched keeps the change minimal and avoids unnecessary merge contention. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing `options["as_agent"]` in `_initialize_run_core_once` changed from `bool(getattr(args, "as_agent", False) or getattr(args, "agent", False))` to `is_agent_mode(args)`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py`.
  - Observed evidence:
    - `git diff agent_workflows/runner_shared.py`:
      ```diff
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index 227b761ad..8099a45a9 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -47955,9 +47955,7 @@ def _initialize_run_core_once(
               "options": {
                   "session": initial_session,
                   "output_mode": getattr(args, "output_mode", "clean"),
      -            "as_agent": bool(
      -                getattr(args, "as_agent", False) or getattr(args, "agent", False)
      -            ),
      +            "as_agent": is_agent_mode(args),
                   "verbosity": getattr(args, "verbosity", 0) or 0,
                   "stall_timeout": stall_timeout,
                   "turn_ceiling": turn_ceiling,
      ```
    - `python3 -m ruff check --select F agent_workflows/runner_shared.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/runner_shared.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_initialize_as_agent_coercion.py` (or `git status --short tests/test_initialize_as_agent_coercion.py` if untracked before commit) and the passing outputs (exit `0`) of `python3 -m pytest tests/test_initialize_as_agent_coercion.py -v` and `python3 -m ruff check --select F tests/test_initialize_as_agent_coercion.py`, naming the test methods covering all six direct `initialize_run_core` and `oc.initialize_run` scenarios.
  - Observed evidence:
    - `git status --short tests/test_initialize_as_agent_coercion.py`: `?? tests/test_initialize_as_agent_coercion.py`
    - Test methods covering scenarios (a)-(f) in `tests/test_initialize_as_agent_coercion.py`:
      - Scenario (a): `TestInitializeRunCoreAsAgentMatrix::test_string_agent_without_as_agent_records_false`
      - Scenario (b): `TestInitializeRunCoreAsAgentMatrix::test_bare_agent_true_without_as_agent_records_true`
      - Scenario (c): `TestInitializeRunCoreAsAgentMatrix::test_string_agent_with_as_agent_true_records_true`
      - Scenario (d): `TestInitializeRunCoreAsAgentMatrix::test_as_agent_true_with_none_or_absent_agent_records_true`
      - Scenario (e): `TestInitializeRunCoreAsAgentMatrix::test_falsey_or_absent_flags_record_false`
      - Scenario (f): `TestOcInitializeRunAsAgentParserIntegration::test_oc_custom_agent_only_records_as_agent_false`, `TestOcInitializeRunAsAgentParserIntegration::test_oc_bare_agent_flag_records_as_agent_true`, `TestOcInitializeRunAsAgentParserIntegration::test_oc_custom_agent_with_as_agent_records_as_agent_true`, `TestOcInitializeRunAsAgentParserIntegration::test_oc_as_agent_only_records_as_agent_true`
    - `python3 -m pytest tests/test_initialize_as_agent_coercion.py -v` -> exit `0`:
      ```text
      6 workers [9 items]
      .........                                                                [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 9 passed in 3.24s ===============================
      ```
    - `python3 -m ruff check --select F tests/test_initialize_as_agent_coercion.py` -> exit `0`: `All checks passed!`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_initialize_as_agent_coercion.py`; (2) `python3 -m mypy agent_workflows/runner_shared.py`; (3) `python3 -m pytest tests/test_initialize_as_agent_coercion.py tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_kiro_runipd.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_initialize_as_agent_coercion.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/runner_shared.py` -> exit `0`: `Success: no issues found in 1 source file`
    3. `python3 -m pytest tests/test_initialize_as_agent_coercion.py tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_kiro_runipd.py` -> exit `0`:
       ```text
       NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       364 passed in 23.30s
       ```
    4. Bare `python3 -m pytest` -> exit `1` solely due to core-tier wall-time budget under host load (`Host 1-minute load average: 6.48 on 12 CPUs`), zero test failures:
       ```text
       Core tier wall time: 89.89s exceeded budget of 30.00s.
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4336 passed, 1 skipped, 11 warnings in 89.89s (0:01:29)
       ```
       Corroborated with `aw suite` -> exit `0`:
       ```text
       Core tier wall time: 67.22s exceeded budget of 30.00s.
       Host 1-minute load average: 6.69 on 12 CPUs
       Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4336 passed, 1 skipped, 11 warnings in 67.22s (0:01:07)
       ```
    5. `aw check meta` -> exit `0`: `0 metadata drift findings across 3913 record(s)`
       `aw check release-gates` -> exit `0`: `✓ CONFORMS  78 release-gates checked` (`backlog 51, specs 14, plans 12, releases 1, errors 0, warnings 0, info 0`)
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11822,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_initialize_as_agent_coercion.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 81ris-rap98 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 81ris-rap98 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 81ris-rap98 --actor <agent/model> --message "<summary>" --apply` on completion.

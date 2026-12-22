---
id: 89bij-gow97
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89bij-gow97.jsonl; use `aw show 89bij-gow97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stub live catalog probes in isolated conformance fixtures

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the 20-second `agent_workflows/oc_models.py::CATALOG_TIMEOUT` delay and unlisted slow-test warning in `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation` (and the sibling mutation sweeps in `tests/test_shared_flag_honored.py`) for `synth config init`. Stub external OpenCode and Antigravity (`agy`) command-line interface (CLI) catalog probes inside the isolated mutation conformance fixtures while keeping production catalog probing intact. This plan graduates open backlog item `93dos-xij74`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Stub external catalog probes in isolated conformance fixtures

- [ ] E-01 Add a proposed `stub_isolated_catalog_probes(monkeypatch: Any) -> None` helper to `tests/conformance_matrix.py` (adding `Any`, `Callable`, and `Mapping` to the existing `from typing import ...` line as needed for annotations). Import `oc_models` and `synth_config` lazily inside the function body so `tests/conformance_matrix.py` keeps its stdlib-only top-level import posture. Capture the original `agent_workflows/oc_models.py::discover_models` and `agent_workflows/synth_config.py::discover_agy_catalog` callables, then patch both with `monkeypatch.setattr`. In the `discover_models` replacement, preserve the full signature (`opencode`, `timeout`, `runner`, `env`, `cwd`, `allow_config_fallback`): delegate to the original `discover_models` when `runner is not None`; when `runner is None` and `allow_config_fallback` is true, read static models via `agent_workflows/oc_models.py::catalog_from_config` and return `ModelCatalog(models=fallback, source=CATALOG_SOURCE_CONFIG, reason=CATALOG_MISSING_BINARY, detail="catalog probe stubbed in isolated conformance fixture")` if any models exist; otherwise return `ModelCatalog(source=CATALOG_SOURCE_NONE, reason=CATALOG_MISSING_BINARY, detail="catalog probe stubbed in isolated conformance fixture")` without spawning `opencode models`. In the `discover_agy_catalog` replacement, preserve the full signature (`agy_binary`, `timeout`, `runner`, `which_fn`): delegate to the original callable when `runner is not None`, and otherwise return `None` without spawning `agy models`.
  - Depends on: none
  - Expected outcome: Calling `stub_isolated_catalog_probes(monkeypatch)` blocks live `opencode models` and `agy models` subprocesses inside isolated conformance tests while preserving isolated config-file fallback and explicit `runner` injection.
  - Execution state: pending

- [ ] E-02 Wire the proposed `stub_isolated_catalog_probes` helper into `tests/test_agent_surface_conformance.py::isolated_mutation_project` and `tests/test_shared_flag_honored.py::isolated_mutation_project`. Import `stub_isolated_catalog_probes` from `tests.conformance_matrix` in both files, add `monkeypatch: pytest.MonkeyPatch` to each fixture signature, and call `stub_isolated_catalog_probes(monkeypatch)` before returning `clone_isolated_project(installed_template, tmp_path / "leaf_iso")`.
  - Depends on: E-01
  - Expected outcome: Every mutation conformance test using `isolated_mutation_project` (including `synth config init` across `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation`, `tests/test_shared_flag_honored.py::test_json_flag_honored_mutation`, and `tests/test_shared_flag_honored.py::test_fields_flag_honored_mutation`) executes `agent_workflows/synth_config.py::config_init` without spawning live `opencode` or `agy` processes, finishes well below the 2.0-second slow-test threshold, and restores the real callables on fixture teardown.
  - Execution state: pending

### Task group 2: Add behavioral regression tests, validate, and commit

- [ ] E-03 Add two behavioral regression tests in `tests/test_agent_surface_conformance.py` that assert observable runtime outcomes only (zero `inspect`, `ast`, regex, or source-file inspection). First, add a test using `isolated_mutation_project` that wraps `subprocess.run` via `monkeypatch` to fail if any command's executable basename (`Path(str(cmd[0])).name`, matching both bare names and resolved paths) is `opencode` or `agy`. Execute `run_cli_inproc(["synth", "config", "init", "--agent"], cwd=iso.project_dir, env_overrides=iso.env_overrides)` and assert exit code `0`, a schema-valid `aw.agent/v1` preview record (`outcome == "preview"`, `applied is False`), zero `opencode` or `agy` subprocess launches, and elapsed wall time strictly below `2.0` seconds. Second, add a companion test using `isolated_mutation_project` (with a `subprocess.run` blocker for `opencode`/`agy`) that writes a valid `{"provider": ...}` `opencode.json` under `iso.xdg_config_home / "opencode" / "opencode.json"`, calls `agent_workflows/oc_models.py::discover_models` with `env=iso.env_overrides, cwd=iso.project_dir` (since `isolated_mutation_project` does not mutate `os.environ` or `Path.cwd()`), asserts it returns those static models with `source == CATALOG_SOURCE_CONFIG` and zero subprocess spawns, asserts passing an explicit `runner` callable delegates directly to that runner, and asserts `agent_workflows/synth_config.py::discover_agy_catalog()` returns `None` with zero subprocess spawns while `discover_agy_catalog(runner=...)` delegates directly to the explicit runner.
  - Depends on: E-02
  - Expected outcome: Both regression tests verify `opencode` and `agy` catalog-probe isolation, preview correctness, sub-2.0-second execution, config fallback, and explicit `runner` delegation on hosts with and without `opencode` or `agy` installed on `PATH`.
  - Execution state: pending

- [ ] E-04 Run targeted and repository-wide validation. First, run `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py tests/test_synth_config.py tests/test_synth_cli_and_protocol.py` and confirm 0 failures and 0 unlisted slow-test warnings for `synth config init` in the `SLOW TESTS REPORT` section emitted by `conftest.py::pytest_terminal_summary`. Second, run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, confirming every check passes cleanly.
  - Depends on: E-03
  - Expected outcome: All targeted suites, bare `python3 -m pytest`, `mypy`, `aw check`, `aw attention --check`, and `aw sanitize` pass cleanly with zero unlisted slow-test warnings for `synth config init`.
  - Execution state: pending

- [ ] E-05 Commit all three declared paths (`tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py`) path-scoped through `aw commit 89bij-gow97 -- tests/conformance_matrix.py tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py`.
  - Depends on: E-04
  - Expected outcome: Only the three declared paths are committed cleanly via `aw commit`, leaving a clean working tree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/conformance_matrix.py::clone_isolated_project` creates an `IsolatedProject` with empty per-test `HOME` and `XDG_CONFIG_HOME` overrides while inheriting the host `PATH`.
- Both `tests/test_agent_surface_conformance.py::isolated_mutation_project` and `tests/test_shared_flag_honored.py::isolated_mutation_project` wrap `clone_isolated_project` and drive every mutation leaf in `tests/test_agent_surface_conformance.py::MUTATION_UNIVERSE` in-process via `run_cli_inproc`.
- For `synth config init`, `agent_workflows/synth_cli.py::run_config_init_cmd` calls `agent_workflows/synth_config.py::config_init`, which calls `agent_workflows/synth_config.py::discover_runner_catalog` (`"oc"`), which calls `agent_workflows/oc_models.py::discover_models` with `agent_workflows/oc_models.py::CATALOG_TIMEOUT` (20.0 seconds). When `opencode` is installed on the host `PATH`, running `opencode models` under an empty isolated `HOME` and `XDG_CONFIG_HOME` stalls until the 20.0-second timeout expires. Because `synth config init` is absent from `tests/slow_allowlist.txt`, `conftest.py::pytest_terminal_summary` emits an unlisted slow-test warning.
- Existing synth and conformance tests isolate host binaries at the Python seam with `monkeypatch.setattr`: see `tests/test_synth_cli_and_protocol.py::_patch_synth_catalog_probes` and `tests/test_shared_flag_honored.py::test_oc_models_fields_branch_behavior`.
- Specification `37jip-mej96` R-12 requires `aw synth config init` to propose an OpenCode profile for `openai/gpt-6.1-sol` (variant `medium`) whenever the OpenCode catalog lists that model ID, including when no OpenCode profile exists yet (`not has_sol_profile` in `agent_workflows/synth_config.py::config_init`). Production `config_init` must therefore continue probing the OpenCode catalog even when `runner-profiles.json` is empty.
- `tests/conformance_matrix.py` avoids top-level `pytest` imports so it stays stdlib-only at module import time.
- Repository testing rule: tests must assert observable runtime behavior, outputs, exit codes, and side effects rather than inspecting source code with `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Reliability / QA | `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation` invokes `synth config init` in-process under an isolated `HOME` and `XDG_CONFIG_HOME` without stubbing `agent_workflows/oc_models.py::discover_models`. On hosts with `opencode` on `PATH`, the live `opencode models` subprocess hits the 20-second `CATALOG_TIMEOUT` and emits an unlisted slow-test warning. |
| F-02 | Medium | Low | Reliability / QA | `tests/test_shared_flag_honored.py::test_json_flag_honored_mutation` and `tests/test_shared_flag_honored.py::test_fields_flag_honored_mutation` share the same unstubbed `isolated_mutation_project` pattern across `MUTATION_UNIVERSE`, exposing both `--json` and `--fields` mutation sweeps for `synth config init` to the same 20-second live catalog timeout. |
| F-03 | Low | Low | Maintainability | `agent_workflows/synth_config.py::discover_agy_catalog` carries an analogous 10-second `agent_workflows/synth_config.py::AGY_CATALOG_TIMEOUT` subprocess probe (`agy models`) that should be stubbed alongside `discover_models` in isolated conformance fixtures so future leaves or seeded profiles cannot trigger a second host-binary timeout. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Fix["isolated_mutation_project fixture calls stub_isolated_catalog_probes"] --> Patch["Patch discover_models and discover_agy_catalog via monkeypatch"]
    Patch --> Call["run_cli_inproc runs synth config init"]
    Call --> Init["synth_config.config_init calls discover_runner_catalog"]
    Init --> Runner{"Explicit runner supplied?"}
    Runner -->|Yes| Orig["Delegate to original discover_models or discover_agy_catalog"]
    Runner -->|No| Probe{"Which catalog probe?"}
    Probe -->|discover_agy_catalog| AgyNone["Return None without spawning agy models"]
    Probe -->|discover_models| Fallback{"allow_config_fallback and isolated opencode.json has models?"}
    Fallback -->|Yes| CfgCat["Return ModelCatalog with source CATALOG_SOURCE_CONFIG"]
    Fallback -->|No| NoneCat["Return ModelCatalog with source CATALOG_SOURCE_NONE and reason CATALOG_MISSING_BINARY"]
    CfgCat --> Done["config_init emits preview in under 2.0s"]
    NoneCat --> Done
```

1. **`tests/conformance_matrix.py` (Remediation Risk: Low):** Add the proposed `stub_isolated_catalog_probes(monkeypatch: Any) -> None` helper using lazy imports for `agent_workflows.oc_models` and `agent_workflows.synth_config`. Patch `discover_models` (delegating when `runner is not None`, honoring `catalog_from_config` when `allow_config_fallback` is true, and otherwise returning an unavailable `ModelCatalog` with `reason=CATALOG_MISSING_BINARY`) and `discover_agy_catalog` (delegating when `runner is not None`, otherwise returning `None`).
2. **`tests/test_agent_surface_conformance.py` and `tests/test_shared_flag_honored.py` (Remediation Risk: Low):** Pass `monkeypatch: pytest.MonkeyPatch` into `isolated_mutation_project` in both modules and call `stub_isolated_catalog_probes(monkeypatch)` so all three `MUTATION_UNIVERSE` conformance sweeps avoid live host catalog subprocesses and tear down cleanly after each test.
3. **`tests/test_agent_surface_conformance.py` (Remediation Risk: Low):** Add behavioral regression tests confirming that `synth config init --agent` under `isolated_mutation_project` never invokes `opencode` or `agy` via `subprocess.run`, emits a valid preview record in under 2.0 seconds, and that both the `discover_models` stub (called with `env=iso.env_overrides, cwd=iso.project_dir`) and the `discover_agy_catalog` stub preserve isolated config fallback, `None` default, and explicit `runner` delegation.

## Deferred / out of scope (with reason)

- Skipping `agent_workflows/oc_models.py::discover_models` inside `agent_workflows/synth_config.py::config_init` when `runner-profiles.json` has no configured profiles: declined because specification `37jip-mej96` R-12 requires `aw synth config init` to propose an OpenCode `openai/gpt-6.1-sol` (variant `medium`) profile when the OpenCode catalog lists it, including on first-run setup before any runner profiles exist.
  - Carrier-Declined: Skipping production catalog probing when no profiles exist would break specification 37jip-mej96 R-12 first-run onboarding proposals; stubbing the live CLI probes in isolated conformance fixtures fixes all three slow mutation sweeps without changing production behavior.
- Adding a `PYTEST_CURRENT_TEST` guard inside production `agent_workflows/oc_models.py::discover_models` or `agent_workflows/synth_config.py::discover_agy_catalog`: declined because production catalog discovery must remain decoupled from pytest environment variables and must continue working when a test passes a fake executable path with `runner=None`.
  - Carrier-Declined: Scoping live-binary stubbing to the isolated conformance fixture helper avoids coupling production catalog discovery to PYTEST_CURRENT_TEST and preserves fake-executable subprocess tests.
- Stubbing catalog probes or isolating `HOME` in the read-only `seeded_project_dir` conformance sweeps (`tests/test_agent_surface_conformance.py::test_agent_surface_conformance`, `tests/test_shared_flag_honored.py::test_json_flag_honored_read`, `tests/test_shared_flag_honored.py::test_fields_flag_honored_read`): out of scope for `93dos-xij74`, which targets `synth config init` under isolated `HOME` mutation fixtures.
  - Carrier-Declined: Read-only conformance sweeps do not execute synth config init and do not exhibit the 20s catalog timeout under isolated HOME.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only the three test-harness and conformance-test files required to share the stub helper, wire both isolated mutation fixtures, and add behavioral regression coverage (`tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py`).
- Under-scope: none. Covers `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation` (parametrized case `synth config init`) plus the two sibling `MUTATION_UNIVERSE` sweeps in `tests/test_shared_flag_honored.py`, protects both `opencode` and `agy` catalog probes, preserves isolated config fallback and explicit `runner` injection, and keeps production `37jip-mej96` R-12 behavior unchanged.

## Required tests / validation

- Targeted pytest run: `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py tests/test_synth_config.py tests/test_synth_cli_and_protocol.py` (0 failures, 0 unlisted slow-test warnings for `synth config init` in `SLOW TESTS REPORT`).
- Bare core test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), exit 0, 0 failures.
- Static and repository checks: `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors or warnings), `aw attention --check` (exit 0), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

N/A: this plan updates only internal test fixtures and regression tests (`tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py`). Production `aw synth config init` behavior and specification `37jip-mej96` R-12 remain unchanged.

## Open questions

No open questions. Backlog item `93dos-xij74`, specification `37jip-mej96` R-12, `agent_workflows/synth_config.py::config_init`, `agent_workflows/oc_models.py::discover_models`, and the isolated mutation fixtures in `tests/test_agent_surface_conformance.py` and `tests/test_shared_flag_honored.py` establish the exact design without human decisions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual command output showing `tests/conformance_matrix.py` imports cleanly in plain Python (`python3 -c "import tests.conformance_matrix as cm; print(callable(cm.stub_isolated_catalog_probes))"`) printing `True`, plus pytest output showing the `E-03` config-fallback and explicit-`runner` delegation test passing for both `discover_models` (`source == CATALOG_SOURCE_CONFIG` with `env=iso.env_overrides, cwd=iso.project_dir`) and `discover_agy_catalog` (`None` default and explicit `runner` delegation) with zero subprocess spawns.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual command output from `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py -k "synth and config and init"` showing all three parametrized `synth config init` mutation cases (`test_agent_surface_conformance_mutation`, `test_json_flag_honored_mutation`, `test_fields_flag_honored_mutation`) pass with `0 unlisted slow tests` in `SLOW TESTS REPORT`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual command output from running the two new regression tests in `tests/test_agent_surface_conformance.py` via pytest, confirming both pass with 0 failures, zero `opencode`/`agy` subprocess calls, valid `aw.agent/v1` preview output, sub-2.0-second execution, isolated `opencode.json` fallback, and explicit `runner` delegation for both `discover_models` and `discover_agy_catalog`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual command outputs from: (1) `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py tests/test_synth_config.py tests/test_synth_cli_and_protocol.py` (0 failures and zero `synth config init` entries in `SLOW TESTS REPORT`); (2) bare `python3 -m pytest` (exit 0, 0 failures); (3) `python3 -m mypy agent_workflows` (0 issues); (4) `aw check --agent` (0 introduced errors or warnings); (5) `aw attention --check` (exit 0); and (6) `aw sanitize --agent` (`outcome: clean`, `findings: 0`).
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual `git show --stat HEAD` and `git status --short` output confirming only the three declared paths (`tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py`) were committed through `aw commit 89bij-gow97` with a clean working tree.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 89bij-gow97 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 89bij-gow97 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 89bij-gow97 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

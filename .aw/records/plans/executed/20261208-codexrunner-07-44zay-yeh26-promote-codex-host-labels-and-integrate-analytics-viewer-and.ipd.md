---
id: 44zay-yeh26
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44zay-yeh26.jsonl; use `aw show 44zay-yeh26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Promote CODEX_HOST_LABELS and integrate analytics, viewer, and dashboard

## Goal

Promote `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` as the single canonical host-labels definition and add Codex state-profile wiring in `initialize_run_core`. Register `codex_runipd` and Codex JSON Lines (JSONL) log metrics across `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, and the host-closure guard tests (`tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, and `tests/test_set_review_implicit_orchestrator.py`) so every run-history, viewer, and analytics surface identifies Codex runs accurately instead of `"unknown"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Promote `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py`, add Codex state-profile handling in `initialize_run_core`, and re-import `CODEX_HOST_LABELS` in `agent_workflows/runners/codex.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::CODEX_HOST_LABELS` is the single canonical `HostLabels` definition (preserving `runner_shared.py` driver independence with zero import of `agent_workflows/runners/codex.py`). `agent_workflows/runner_shared.py::host_labels_for_driver_id` resolves `"codex_runipd"` and `"codex"` to `CODEX_HOST_LABELS`. `agent_workflows/runner_shared.py::initialize_run_core` handles `_canon_host == "codex"` during single-action state-profile resolution (passing `effort` for `("kiro", "codex")` and `validate` for `("oc", "agy", "kiro", "codex")`, populating `effective_host_options["effort"]`, updating `launch_profile`, respecting `no_verify`, and setting `cost_attribution_record(host="codex", ..., resolve_card=False)`). `agent_workflows/runners/codex.py` imports `CODEX_HOST_LABELS` from `agent_workflows/runner_shared.py` instead of keeping a duplicate definition.
  - Execution state: performed
- [x] E-02 Register `codex_runipd` in `agent_workflows/run_analytics_sources.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS` maps `"codex.py": "codex_runipd"` and `"codex_runipd.py": "codex_runipd"`. `agent_workflows/run_analytics_sources.py::_GENERATION_HOSTS` maps `"codex_runipd": "codex"`. `agent_workflows/run_analytics_sources.py::FIXTURE_ONLY_SOURCES["codex"]` records an honest note explaining that Codex analytics are validated against `agent_workflows/runners/codex.py` and offline fake-CLI fixtures until live Codex runs exist in the corpus.
  - Execution state: performed
- [x] E-03 Register `codex_runipd` and Codex JSONL log stats in `agent_workflows/run_viewer.py` and `agent_workflows/run_dashboard.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_viewer.py::load_run_summary` identifies `"codex_runipd"` and `lower_driver_parts[-2:] == ("runners", "codex.py")` as `"Codex"` in driver-path fallback while leaving unrelated paths (such as `/tmp/other/codex.py`) as `"codex"`. `agent_workflows/run_viewer.py::extract_log_metrics` reads Codex `turn.completed.usage` (`input_tokens`, `cached_input_tokens`, `output_tokens`) without double-counting `cached_input_tokens` inside `input` or `total`. `agent_workflows/run_dashboard.py::TOOL_CATEGORIES` maps Codex tools (`"command_execution": "shell"`, `"file_change": "edit"`, `"collab_tool_call": "subagent"`, `"web_search": "web"`, `"todo_list": "todo"`, `"mcp_tool_call": "other"`), while `DASHBOARD_SCHEMA_VERSION` remains `9`. `agent_workflows/run_dashboard.py::session_stats` detects Codex JSONL records via `agent_workflows/verifier_corroboration.py::session_event_host` (preserving `"agy"` and `"oc"` precedence), sets `stats["format"] = "codex"`, and delegates to `_codex_line` to extract `host_session` (`thread.started.thread_id`), steps and token usage (`turn.completed.usage`, recording uncached `input`, `cache_read`, `output`, and context window without double-counting `cached_input_tokens`), tool calls and output bytes (`item.completed` via `tool_call_from_event`), and error counts (`turn.failed` and top-level `error`). `agent_workflows/run_dashboard.py::_run_host` resolves `"codex"` via `host_labels_for_driver_id`, `options.codex` / `options.codex_executable`, `cost_attribution.host`, and session `format == "codex"`.
  - Execution state: performed
- [x] E-04 Extend `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, and `tests/test_set_review_implicit_orchestrator.py`, and add `tests/test_codex_observability.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_hostdedup_third_host.py` registers `runner_shared.CODEX_HOST_LABELS.id: (codex_runipd, "codex")` in `host_runner_map`, adds `"codex_runipd"` and `"codex"` to `test_host_labels_for_driver_id_resolves_all_historical_viewer_spellings`, moves `"codex"` out of the `"unknown"` negative-control block in `test_run_dashboard_run_host_resolves_registered_and_avoids_prefix_misrouting` (asserting `"codex_runipd"` and `"codex"` -> `"codex"` and `"codexx"` -> `"unknown"`), and updates `len(discovered_after) == 4`. `tests/test_runner_queue_binding.py::_registered_third_host` updates its teardown assertion from `len(discovered) == 3` to `4`. `tests/test_set_review_implicit_orchestrator.py` verifies implicit orchestrator review behavior on `"codex"` alongside `"oc"`, `"agy"`, and `"kiro"`. `tests/test_codex_observability.py` verifies `CODEX_HOST_LABELS` identity, `runner_shared` fresh-subprocess import independence, `initialize_run_core` Codex state-profile resolution, `run_analytics_sources`, `run_viewer` driver attribution (including `/tmp/other/codex.py` negative control) and `extract_log_metrics` `cached_input_tokens` accounting, and `run_dashboard` `_run_host`, `TOOL_CATEGORIES`, and `session_stats` Codex JSONL parsing.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_hostdedup_third_host.py::ThirdHostInitializationAndLimitTests` discovers every `HostLabels` attribute on `agent_workflows/runner_shared.py` and asserts that `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py` route every discovered driver id without returning `GENERATION_UNKNOWN`; `tests/test_hostdedup_third_host.py` currently treats `"codex"` as an unregistered `"unknown"` control and pins `len(discovered_after) == 3`.
- `tests/test_runner_queue_binding.py::_registered_third_host` pins `len(discovered) == 3` after teardown and must move to `4` in the same commit that promotes `CODEX_HOST_LABELS`.
- `agent_workflows/runner_shared.py` must never import any module under `agent_workflows/runners/`, verified in a fresh subprocess by `tests/test_kiro_integration.py` and `tests/test_hostdedup_third_host.py`.
- `tests/test_set_review_implicit_orchestrator.py` tests implicit orchestrator inclusion across `OC_HOST_LABELS`, `AGY_HOST_LABELS`, and `KIRO_HOST_LABELS`.
- `tests/test_run_dashboard.py` pins `DASHBOARD_SCHEMA_VERSION == 9`; adding Codex parsing does not alter cached stats for existing OpenCode or Antigravity sessions.

## Findings

Because `tests/test_hostdedup_third_host.py` and `tests/test_runner_queue_binding.py` enforce atomic closure on `agent_workflows/runner_shared.py` `HostLabels` exports alongside `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py`, promoting `CODEX_HOST_LABELS` together with `initialize_run_core` state-profile wiring, Codex JSONL metrics/stats parsing (`extract_log_metrics`, `TOOL_CATEGORIES`, `session_stats`/`_codex_line`), and both guard tests keeps the repository green on every commit in the Set.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    RS["runner_shared.py (CODEX_HOST_LABELS + initialize_run_core)"] --> CODEX["runners/codex.py (re-import)"]
    RS --> AN["run_analytics_sources.py"]
    RS --> RV["run_viewer.py (driver fallback + extract_log_metrics)"]
    RS --> RD["run_dashboard.py (TOOL_CATEGORIES + _codex_line + _run_host)"]
    AN --> GUARD["test_hostdedup_third_host + test_runner_queue_binding + test_set_review_implicit_orchestrator + test_codex_observability"]
    RV --> GUARD
    RD --> GUARD
```

1. **In `agent_workflows/runner_shared.py` and `agent_workflows/runners/codex.py` (E-01):**
   - Move `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py`, resolve `"codex_runipd"` and `"codex"` via `host_labels_for_driver_id`, wire `_canon_host == "codex"` in `initialize_run_core` state-profile resolution, and import `CODEX_HOST_LABELS` from `runner_shared` inside `agent_workflows/runners/codex.py`.
2. **In `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py` (E-02, E-03):**
   - Register `codex_runipd` / `"codex"` driver attribution and honest `FIXTURE_ONLY_SOURCES["codex"]` note.
   - Add `runners/codex.py` path-fallback attribution and non-double-counting `cached_input_tokens` support to `run_viewer.py`, and add Codex `TOOL_CATEGORIES`, `_codex_line` session parsing, and `_run_host` support to `run_dashboard.py` while keeping `DASHBOARD_SCHEMA_VERSION == 9`.
3. **In `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, `tests/test_set_review_implicit_orchestrator.py`, and `tests/test_codex_observability.py` (E-04):**
   - Update all four-host closure, teardown, and implicit-orchestrator guard tests and add behavioral observability tests.

## Deferred / out of scope (with reason)

- Wiring `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, user documentation, and whole-Set validation belongs to child `24sit-mit41`.
  - Carrier: 24sit-mit41

## Scope check

- Over-scope: no edits to `agent_workflows/cli.py`, `agent_workflows/runner_profiles.py`, `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, or user documentation.
- Under-scope: none. Declared `scope_paths` covers all 9 work files (`agent_workflows/runner_shared.py`, `agent_workflows/runners/codex.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, `tests/test_codex_observability.py`, `tests/test_set_review_implicit_orchestrator.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_runner_queue_binding.py tests/test_set_review_implicit_orchestrator.py tests/test_codex_observability.py tests/test_codex_runipd.py tests/test_run_dashboard.py tests/test_run_viewer.py`
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/codex.py agent_workflows/run_analytics_sources.py agent_workflows/run_viewer.py agent_workflows/run_dashboard.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. Documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Does `agent_workflows/run_analytics_sources.py` require a `FIXTURE_ONLY_SOURCES["codex"]` entry?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Following the established analytics-honesty convention used for `agy` and `kiro`, adding `FIXTURE_ONLY_SOURCES["codex"]` accurately records that no historical live Codex runs exist in the repository corpus yet.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py` output confirming `runner_shared.CODEX_HOST_LABELS is codex_runner.CODEX_HOST_LABELS`, `host_labels_for_driver_id("codex_runipd")` and `host_labels_for_driver_id("codex")` return `CODEX_HOST_LABELS`, `initialize_run_core` populates Codex state-profile `effort`/`launch_profile`/`cost_attribution`, and importing `agent_workflows.runner_shared` in a fresh Python subprocess does not import `agent_workflows.runners.codex`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py
    ...............................                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    31 passed in 6.61s
    ```
    Covers `TestCodexHostLabelsAndStateProfile` (`test_codex_host_labels_identity_and_resolver`, `test_runner_shared_import_is_independent_of_codex_driver`, `test_initialize_run_core_resolves_codex_state_profile_and_respects_no_verify`) and `HostLabelsDriverIdResolverAndConsumerTests` (`test_host_labels_for_driver_id_resolves_all_historical_viewer_spellings`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py` output confirming `run_analytics_sources.DRIVER_GENERATIONS["codex.py"] == "codex_runipd"`, `run_analytics_sources.DRIVER_GENERATIONS["codex_runipd.py"] == "codex_runipd"`, `generation_host("codex_runipd") == "codex"`, and `FIXTURE_ONLY_SOURCES["codex"]` is present.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py
    ...............................                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    31 passed in 6.61s
    ```
    Covers `TestCodexAnalyticsSources::test_codex_driver_generations_host_and_fixture_only_note` and `ThirdHostInitializationAndLimitTests::test_registry_closure_every_host_labels_routable_by_analytics`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py tests/test_run_dashboard.py tests/test_run_viewer.py` output confirming `run_viewer` identifies `codex_runipd` and `runners/codex.py` as `"Codex"` (leaving `/tmp/other/codex.py` as `"codex"`) and accounts for `cached_input_tokens` without double-counting, and confirming `run_dashboard` keeps `DASHBOARD_SCHEMA_VERSION == 9`, maps Codex `TOOL_CATEGORIES`, parses Codex JSONL stats (`format == "codex"`, `host_session`, `steps`, `input`/`cache_read`/`output`, tool calls, and errors), and routes `_run_host` to `"codex"` without returning `"unknown"`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py tests/test_run_dashboard.py tests/test_run_viewer.py
    ........................................................................ [ 60%]
    ...............................................                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    119 passed in 4.08s
    ```
    Covers `TestCodexRunViewer`, `TestCodexRunDashboard`, `ThirdHostAttributionTests::test_dual_era_driver_path_attribution_analytics_viewer_and_profile`, `tests/test_run_dashboard.py`, and `tests/test_run_viewer.py`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_runner_queue_binding.py tests/test_set_review_implicit_orchestrator.py tests/test_codex_observability.py tests/test_codex_runipd.py` passing with 0 failures (`len(discovered_after) == 4` and `len(discovered) == 4`), and (2) `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/codex.py agent_workflows/run_analytics_sources.py agent_workflows/run_viewer.py agent_workflows/run_dashboard.py` exiting `0`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_hostdedup_third_host.py tests/test_runner_queue_binding.py tests/test_set_review_implicit_orchestrator.py tests/test_codex_observability.py tests/test_codex_runipd.py
    ........................................................................ [ 51%]
    ...................................................................      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    139 passed in 6.88s

    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/codex.py agent_workflows/run_analytics_sources.py agent_workflows/run_viewer.py agent_workflows/run_dashboard.py
    Success: no issues found in 5 source files
    ```
    Exit code `0` for both commands.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Promoting `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` must land atomically with `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, and `tests/test_runner_queue_binding.py`.

Execute only after human approval and after children `17tux-bos32` and `83rev-fig13` reach `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/44zay-yeh26.jsonl`): `agent_workflows/runner_shared.py`, `agent_workflows/runners/codex.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, `tests/test_codex_observability.py`, `tests/test_set_review_implicit_orchestrator.py`, and `.aw/records/plans/pending/20261208-codexrunner-07-44zay-yeh26-promote-codex-host-labels-and-integrate-analytics-viewer-and.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 44zay-yeh26 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 44zay-yeh26 --actor <agent/model> --message <summary> --apply` after every validation item passes.

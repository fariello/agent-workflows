---
id: 44zay-yeh26
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/44zay-yeh26.jsonl; use `aw show 44zay-yeh26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Promote CODEX_HOST_LABELS and integrate analytics, viewer, and dashboard

## Goal

Promote `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` as the single canonical host-labels definition and register `codex_runipd` across `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, and `tests/test_set_review_implicit_orchestrator.py` so every run-history, viewer, and analytics surface identifies Codex runs rather than `"unknown"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Promote `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` and re-import it in `agent_workflows/runners/codex.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::CODEX_HOST_LABELS` is the single canonical `HostLabels` definition (preserving `runner_shared.py` driver independence with zero import of `agent_workflows/runners/codex.py`), `runner_shared.py::host_labels_for_driver_id` resolves `"codex_runipd"` and `"codex"` to `CODEX_HOST_LABELS`, and `agent_workflows/runners/codex.py` imports `CODEX_HOST_LABELS` from `runner_shared` rather than keeping a duplicate definition.
  - Execution state: pending
- [ ] E-02 Register `codex_runipd` in `agent_workflows/run_analytics_sources.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_analytics_sources.py` maps `"codex.py": "codex_runipd"` and `"codex_runipd.py": "codex_runipd"` in `DRIVER_GENERATIONS`, maps `"codex_runipd": "codex"` in `_GENERATION_HOSTS`, and records an honest `FIXTURE_ONLY_SOURCES["codex"]` note until live corpus runs exist.
  - Execution state: pending
- [ ] E-03 Register `codex_runipd` and Codex JSONL log stats in `agent_workflows/run_viewer.py` and `agent_workflows/run_dashboard.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_viewer.py` identifies `codex_runipd` and `runners/codex.py` as `"Codex"` in driver-path fallback and renders Codex JSONL session logs cleanly; `agent_workflows/run_dashboard.py` identifies `"codex"` via `host_labels_for_driver_id`, `options.codex` / `options.codex_executable`, `cost_attribution.host`, and JSONL format detection, and aggregates Codex turn stats and token usage accurately.
  - Execution state: pending
- [ ] E-04 Extend `tests/test_hostdedup_third_host.py` and `tests/test_set_review_implicit_orchestrator.py` and add `tests/test_codex_observability.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_hostdedup_third_host.py` registers `runner_shared.CODEX_HOST_LABELS.id: (codex_runipd, "codex")` in `host_runner_map` and updates `len(discovered_after) == 4` so the cross-host analytics-closure guard covers `oc_runipd`, `agy_runipd`, `kiro_runipd`, and `codex_runipd`. `tests/test_set_review_implicit_orchestrator.py` verifies implicit orchestrator review behavior on `codex_runipd`. `tests/test_codex_observability.py` verifies `CODEX_HOST_LABELS` identity, `runner_shared` import independence, `run_analytics_sources`, `run_viewer`, and `run_dashboard` attribution and JSONL parsing.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_hostdedup_third_host.py::ThirdHostInitializationAndLimitTests` discovers every `HostLabels` attribute on `agent_workflows/runner_shared.py` and asserts that `run_analytics_sources.py`, `run_viewer.py`, and `run_dashboard.py` route every discovered driver id without returning `GENERATION_UNKNOWN`.
- `agent_workflows/runner_shared.py` must never import any module under `agent_workflows/runners/`, verified in a fresh subprocess by `tests/test_kiro_integration.py` and `tests/test_hostdedup_third_host.py`.
- `tests/test_set_review_implicit_orchestrator.py` tests implicit orchestrator inclusion across `OC_HOST_LABELS`, `AGY_HOST_LABELS`, and `KIRO_HOST_LABELS`.

## Findings

Because `tests/test_hostdedup_third_host.py` enforces atomic closure between `runner_shared.py` `HostLabels` exports and `run_analytics_sources.py` / `run_viewer.py` / `run_dashboard.py`, promoting `CODEX_HOST_LABELS` together with all three consumers and the guard test keeps the repository green on every single commit in the Set.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    RS["runner_shared.py::CODEX_HOST_LABELS"] --> CODEX["runners/codex.py (re-import)"]
    RS --> AN["run_analytics_sources.py"]
    RS --> RV["run_viewer.py"]
    RS --> RD["run_dashboard.py"]
    AN --> GUARD["test_hostdedup_third_host + test_set_review_implicit_orchestrator + test_codex_observability"]
    RV --> GUARD
    RD --> GUARD
```

1. **In `agent_workflows/runner_shared.py` and `agent_workflows/runners/codex.py` (E-01):**
   - Move `CODEX_HOST_LABELS` to `runner_shared.py`, register `"codex_runipd"` and `"codex"` in `host_labels_for_driver_id`, and import it from `runners/codex.py`.
2. **In `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py` (E-02, E-03):**
   - Register `codex_runipd` / `"codex"` driver attribution, honest `FIXTURE_ONLY_SOURCES["codex"]` note, and Codex JSONL log/stats support.
3. **In `tests/test_hostdedup_third_host.py`, `tests/test_set_review_implicit_orchestrator.py`, and `tests/test_codex_observability.py` (E-04):**
   - Update closure and implicit-orchestrator guard tests and add behavioral observability tests.

## Deferred / out of scope (with reason)

- Wiring `runs_watch.py`, `runners_monitor.py`, `git_commit_helper.py`, `host_cmd.py`, documentation, and whole-Set validation belongs to child `24sit-mit41`.
  - Carrier: 24sit-mit41

## Scope check

- Over-scope: no edits to `cli.py`, `runner_profiles.py`, `runs_watch.py`, `runners_monitor.py`, or docs.
- Under-scope: none. Declared `scope_paths` covers all 8 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_set_review_implicit_orchestrator.py tests/test_codex_observability.py tests/test_codex_runipd.py`
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/codex.py agent_workflows/run_analytics_sources.py agent_workflows/run_viewer.py agent_workflows/run_dashboard.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Does `run_analytics_sources.py` require a `FIXTURE_ONLY_SOURCES["codex"]` entry?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Following the established analytics-honesty convention used for `agy` and `kiro`, adding `FIXTURE_ONLY_SOURCES["codex"]` accurately records that no historical live Codex runs exist in the repository corpus yet.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py` output confirming `runner_shared.CODEX_HOST_LABELS is codex_runner.CODEX_HOST_LABELS`, `host_labels_for_driver_id("codex_runipd")` and `host_labels_for_driver_id("codex")` return `CODEX_HOST_LABELS`, and importing `runner_shared` in a fresh Python subprocess does not import `agent_workflows.runners.codex`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py` output confirming `run_analytics_sources.DRIVER_GENERATIONS["codex.py"] == "codex_runipd"`, `generation_host("codex_runipd") == "codex"`, and `FIXTURE_ONLY_SOURCES["codex"]` is present.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_observability.py tests/test_hostdedup_third_host.py` output confirming `run_viewer` identifies `codex_runipd` as `"Codex"` and `run_dashboard._run_host` identifies Codex runs and parses Codex JSONL stats without returning `"unknown"`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_set_review_implicit_orchestrator.py tests/test_codex_observability.py tests/test_codex_runipd.py` passing with 0 failures (`len(discovered_after) == 4`), and (2) `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/codex.py agent_workflows/run_analytics_sources.py agent_workflows/run_viewer.py agent_workflows/run_dashboard.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Promoting `CODEX_HOST_LABELS` into `runner_shared.py` must land atomically with `run_analytics_sources`, `run_viewer`, `run_dashboard`, and `tests/test_hostdedup_third_host.py`.

Execute only after human approval and after children `17tux-bos32` and `83rev-fig13` reach `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/44zay-yeh26.jsonl`): `agent_workflows/runner_shared.py`, `agent_workflows/runners/codex.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, `tests/test_codex_observability.py`, `tests/test_set_review_implicit_orchestrator.py`, and `.aw/records/plans/pending/20261208-codexrunner-07-44zay-yeh26-promote-codex-host-labels-and-integrate-analytics-viewer-and.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 44zay-yeh26 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 44zay-yeh26 --actor <agent/model> --message <summary> --apply` after every validation item passes.

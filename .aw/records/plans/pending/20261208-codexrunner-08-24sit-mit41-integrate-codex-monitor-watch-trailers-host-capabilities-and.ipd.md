---
id: 24sit-mit41
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/24sit-mit41.jsonl; use `aw show 24sit-mit41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex monitor, watch, trailers, host capabilities, and documentation

## Goal

Complete the remaining operator-facing Codex integration surfaces (`agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`), update user-facing documentation (`docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`), and execute the whole-Set verification gates for Set `codexrunner` (`43mek-mit29`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Register Codex in `agent_workflows/runs_watch.py` and `agent_workflows/runners_monitor.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runs_watch.py` identifies `"codex"` from host strings, `options.codex` / `options.codex_executable`, and Codex JSONL log lines (`"thread.started"`, `"item.completed"`, `"command_execution"`) and renders live Codex tool/turn activity cleanly. `agent_workflows/runners_monitor.py` detects running `codex` worker processes alongside `opencode`, `agy`, and `kiro-cli` and labels them `"agent turn (codex LLM)"`.
  - Execution state: pending
- [ ] E-02 Register `aw codex run` commit trailers in `agent_workflows/git_commit_helper.py` and add `"codex"` to `agent_workflows/host_cmd.py::DEFAULT_HOSTS`.
  - Depends on: none
  - Expected outcome: `agent_workflows/git_commit_helper.py` adds `RUNNER_CODEX_RUN = "aw codex run"` to the closed `KNOWN_RUNNERS` allowlist and recognizes `"codex"` in actor-host parsing so `AW-Runner: aw codex run` trailers validate cleanly. `agent_workflows/host_cmd.py::DEFAULT_HOSTS` includes `"codex"` so `aw host capabilities` reports Codex's real probed capability snapshot (`supports_session_resume`, `emits_structured_tool_events`, sandbox posture) by default.
  - Execution state: pending
- [ ] E-03 Add behavioral tests for monitor, watch, commit trailers, and `aw host capabilities` in `tests/test_codex_monitor_and_docs.py`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_codex_monitor_and_docs.py` verifies `runs_watch` Codex host detection and event rendering, `runners_monitor` `codex` process detection and phase labeling, `git_commit_helper` acceptance of `AW-Runner: aw codex run` trailers and actor attribution, and `aw host capabilities --agent` reporting `"codex"` accurately with probed capabilities.
  - Execution state: pending
- [ ] E-04 Update `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` for the Codex runner using zero em or en dashes.
  - Depends on: E-02
  - Expected outcome: `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` document `aw codex` (`runipd`, `run`, `prompt`, `review`, `integrate`, `profile`), Codex profile fields (`model`, `effort`, `validate_default=True`, Tier-5 `HOST_BINARIES`), `aw research run --with codex:...`, `aw prompt --host codex`, and sandbox defaults accurately, leaving `docs/host-adapters.md` governed by `HostCapabilityRegistry` and using zero em or en dashes in user-facing prose (per `GUIDING_PRINCIPLES.md` P13).
  - Execution state: pending
- [ ] E-05 Execute the whole-Set verification gates for Set `codexrunner` (`43mek-mit29`).
  - Depends on: E-03, E-04
  - Expected outcome: The full core test suite (`python3 -m pytest`), full type check (`python3 -m mypy agent_workflows`), ruff F811 lint check, `aw host capabilities --agent`, `aw attention --check --agent`, and `aw sanitize --agent` all execute and pass after every child of Set `codexrunner` has landed.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runs_watch.py` and `agent_workflows/runners_monitor.py` detect host processes and log formats explicitly (`agy`, `opencode`, `kiro`); adding `codex` completes live monitoring parity.
- `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` is a closed allowlist (`aw oc run`, `aw agy run`, `aw kiro run`, `aw commit`) that validates `AW-Runner` commit trailers.
- `agent_workflows/host_cmd.py::DEFAULT_HOSTS` currently lists `("opencode", "antigravity", "kiro", "scripted")`.
- User-facing prose in `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` must contain zero em dashes or en dashes (`GUIDING_PRINCIPLES.md` P13).

## Findings

Wiring process monitoring, live watch, commit-trailer validation, default `aw host capabilities` reporting, and accurate documentation in this final child discharges all remaining cross-Set obligations of orchestrator `43mek-mit29` and verifies the integrated repository end to end.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    MW["runs_watch.py + runners_monitor.py"] --> T["tests/test_codex_monitor_and_docs.py"]
    CH["git_commit_helper.py + host_cmd.py"] --> T
    CH --> DOCS["docs/runner-profiles.md + README.md + CHANGELOG.md"]
    T --> GATE["Whole-Set Gate (pytest + mypy + ruff + host capabilities + attention + sanitize)"]
    DOCS --> GATE
```

1. **In `agent_workflows/runs_watch.py` and `agent_workflows/runners_monitor.py` (E-01):**
   - Detect Codex runs, JSONL log streams, and `codex` worker processes.
2. **In `agent_workflows/git_commit_helper.py` and `agent_workflows/host_cmd.py` (E-02):**
   - Add `RUNNER_CODEX_RUN = "aw codex run"` to `KNOWN_RUNNERS` and `"codex"` to `DEFAULT_HOSTS`.
3. **In `tests/test_codex_monitor_and_docs.py` (E-03):**
   - Add behavioral tests for `runs_watch`, `runners_monitor`, `git_commit_helper`, and `aw host capabilities`.
4. **In `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` (E-04, E-05):**
   - Document the complete `aw codex` runner surface (zero em/en dashes) and run whole-Set verification gates.

## Deferred / out of scope (with reason)

- Editing `docs/host-adapters.md` to hardcode static support claims is excluded.
  - Carrier-Declined: `docs/host-adapters.md` stays governed by `HostCapabilityRegistry` runtime probe truth.

## Scope check

- Over-scope: no changes to `runners/codex.py`, `runner_shared.py`, `cli.py`, or `docs/host-adapters.md`.
- Under-scope: none. Declared `scope_paths` covers all 8 work files plus this plan file.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_runners_monitor.py tests/test_host_capability_extension.py tests/test_codex_*.py`
- Whole-Set gates: `python3 -m pytest`, `python3 -m mypy agent_workflows`, `ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/`, `aw host capabilities --agent`, `aw attention --check --agent`, `aw sanitize --agent`.

## Spec / documentation sync

Update `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` with zero em or en dashes; leave `docs/host-adapters.md` unchanged.

## Open questions

### OQ-01: Does any pre-existing test fail when `"codex"` is added to `host_cmd.DEFAULT_HOSTS`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `tests/test_host_capability_extension.py` and `aw host capabilities --agent` evaluate each host in `DEFAULT_HOSTS` via `host_sandbox_profile.detect_host_capabilities`; because child `17tux-bos32` wires Codex probes before this child executes, `aw host capabilities --agent` reports `"codex"` cleanly with probed `supports_session_resume=True` and `emits_structured_tool_events=True`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_runners_monitor.py` output confirming `runs_watch` recognizes Codex runs and JSONL streams and `runners_monitor` identifies `codex` worker processes as `"agent turn (codex LLM)"`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_host_capability_extension.py` output confirming `AW-Runner: aw codex run` trailer acceptance and `DEFAULT_HOSTS` inclusion, and (2) `aw host capabilities --agent` output showing `"codex"` reported with probed capabilities.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_monitor_and_docs.py` output showing every monitor, watch, commit-trailer, and host-capabilities test passing with 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `git diff --stat docs/runner-profiles.md README.md CHANGELOG.md docs/host-adapters.md` confirming `docs/host-adapters.md` is untouched and the three documentation files are updated, and (2) a dash-audit command output confirming zero em dashes (`U+2014`) or en dashes (`U+2013`) in the updated documentation files.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual command output from (1) `python3 -m pytest tests/test_codex_capability_probes.py tests/test_codex_runipd.py tests/test_codex_profiles_dispatch.py tests/test_codex_cli_surface.py tests/test_codex_workflows_parity.py tests/test_codex_corroboration_profile.py tests/test_codex_observability.py tests/test_codex_monitor_and_docs.py` confirming every `codexrunner` unit test module passes, (2) full-suite `python3 -m pytest`, (3) `python3 -m mypy agent_workflows`, (4) `ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/`, (5) `aw host capabilities --agent` reporting `"codex"` cleanly, (6) `aw attention --check --agent`, and (7) `aw sanitize --agent`, all returning exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Final operator observability, commit trailers, `DEFAULT_HOSTS`, honest documentation, and whole-Set verification complete the `codexrunner` Set end to end.

Execute only after human approval and after children `42kuw-rib95`, `27viy-qeb81`, and `44zay-yeh26` reach `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/24sit-mit41.jsonl`): `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, `tests/test_codex_monitor_and_docs.py`, `docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`, and `.aw/records/plans/pending/20261208-codexrunner-08-24sit-mit41-integrate-codex-monitor-watch-trailers-host-capabilities-and.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-05`. Commit only scoped changes with `aw commit 24sit-mit41 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 24sit-mit41 --actor <agent/model> --message <summary> --apply` after every validation item passes.

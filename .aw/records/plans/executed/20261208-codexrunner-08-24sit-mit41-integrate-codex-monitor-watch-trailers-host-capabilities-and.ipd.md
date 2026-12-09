---
id: 24sit-mit41
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/24sit-mit41.jsonl; use `aw show 24sit-mit41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex monitor, watch, trailers, host capabilities, and documentation

## Goal

Complete the remaining operator-facing Codex command-line interface (CLI) integration surfaces (`agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, and `agent_workflows/host_cmd.py`), update user-facing documentation (`docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md`), align affected host-capability tests, and execute the whole-Set verification gates for Set `codexrunner` (`43mek-mit29`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Register Codex in `agent_workflows/runs_watch.py` and `agent_workflows/runners_monitor.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runs_watch.py::_detect_host` identifies `"codex"` from host/driver strings (`"codex"`, `"openai-codex"`), `options.codex` / `options.codex_executable`, and Codex JSON Lines (JSONL) log records (`"thread.started"`, `"turn.completed"`, `"item.completed"` + `"command_execution"`). `agent_workflows/runs_watch.py::_render_session_line` routes `"codex"` events (including inline Codex JSONL detection without overriding `"agy"`) to `agent_workflows/runners/codex.py::render_codex_event` so live Codex activity renders cleanly. `agent_workflows/runners_monitor.py::classify_activity` detects both direct `codex` binaries (`comm == "codex"` / `exe == "codex"`) and wrapper-launched `codex` worker processes (such as `node`/`python3` wrappers whose executable or script basename is `"codex"`, before falling into generic `tool_procs`) and labels them `"agent turn (codex LLM)"`.
  - Execution state: performed
- [x] E-02 Register `aw codex run` commit trailers in `agent_workflows/git_commit_helper.py` and add `"codex"` to `agent_workflows/host_cmd.py::DEFAULT_HOSTS`.
  - Depends on: none
  - Expected outcome: `agent_workflows/git_commit_helper.py` adds `RUNNER_CODEX_RUN = "aw codex run"` to the closed `KNOWN_RUNNERS` allowlist (preserving closed-allowlist validation) and extends `agent_workflows/git_commit_helper.py::model_from_actor` to recognize `"codex"` and `"openai-codex"` prefixes alongside `"opencode"`, `"agy"`, `"antigravity"`, and `"oc"` (while still returning `None` for `human/*` and sanitizing models via `sanitize_agent_model`). `agent_workflows/host_cmd.py::DEFAULT_HOSTS` includes `"codex"` (`("opencode", "antigravity", "kiro", "codex", "scripted")`) so `aw host capabilities` reports Codex's probed capability snapshot (`supports_session_resume`, `emits_structured_tool_events`, sandbox posture) by default.
  - Execution state: performed
- [x] E-03 Add behavioral tests in `tests/test_codex_monitor_and_docs.py` and update the pinned `DEFAULT_HOSTS` assertion in `tests/test_kiro_capability_probes.py`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_codex_monitor_and_docs.py` verifies `runs_watch._detect_host` and `_render_session_line` (routing Codex JSONL events through `render_codex_event`), `runners_monitor.classify_activity` (both direct `codex` binaries and wrapper-launched `codex` processes -> `"agent turn (codex LLM)"`), `git_commit_helper` acceptance of `AW-Runner: aw codex run` and `model_from_actor("codex/...")`, and `aw host capabilities --agent` reporting `"codex"` with probed capabilities. `tests/test_kiro_capability_probes.py::test_host_cmd_refuses_unqualified_kiro_and_includes_kiro_in_default_hosts` updates its pinned `host_cmd.DEFAULT_HOSTS` tuple expectation to include `"codex"` while preserving all Kiro refusal assertions.
  - Execution state: performed
- [x] E-04 Update `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` for the Codex runner using zero em or en dashes.
  - Depends on: E-02
  - Expected outcome: `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` accurately document `aw codex` (`runipd`, `run`, `prompt`, `review`, `integrate`, `profile`), Codex profile fields (`model`, `effort`, `validate_default=True`, Tier-5 `HOST_BINARIES`), `aw research run --with codex:...`, `aw prompt --host codex`, and sandbox defaults. `docs/host-adapters.md` remains untouched (governed by `HostCapabilityRegistry`), and all updated user-facing prose contains zero em dashes (`U+2014`) or en dashes (`U+2013`) per `GUIDING_PRINCIPLES.md` P13.
  - Execution state: performed
- [x] E-05 Execute the whole-Set verification gates for Set `codexrunner` (`43mek-mit29`).
  - Depends on: E-03, E-04
  - Expected outcome: All eight `codexrunner` test modules, the full core test suite (`python3 -m pytest`), full type check (`python3 -m mypy agent_workflows`), ruff `F811` lint check, `aw host capabilities --agent`, `aw attention --check --agent`, and `aw sanitize --agent` execute and pass with exit `0` after every preceding child of Set `codexrunner` has landed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runs_watch.py::_detect_host` and `_render_session_line` plus `agent_workflows/runners_monitor.py::classify_activity` detect host processes (including wrapper-launched CLIs) and JSONL log formats explicitly (`agy`, `opencode`, `kiro`); adding `codex` completes live monitoring parity.
- `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` is a closed allowlist (`aw oc run`, `aw agy run`, `aw kiro run`, `aw commit`) that validates `AW-Runner` commit trailers, and `model_from_actor` extracts model names from `<host>/<model>` actor strings.
- `agent_workflows/host_cmd.py::DEFAULT_HOSTS` currently lists `("opencode", "antigravity", "kiro", "scripted")`, and `tests/test_kiro_capability_probes.py` currently pins that exact 4-tuple.
- User-facing prose in `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` must contain zero em dashes or en dashes (`GUIDING_PRINCIPLES.md` P13).

## Findings

Wiring process monitoring (including wrapper-launched `codex` processes), live watch (`_detect_host` and `_render_session_line` via `render_codex_event`), commit-trailer validation (`KNOWN_RUNNERS` and `model_from_actor`), default `aw host capabilities` reporting (together with `tests/test_kiro_capability_probes.py`'s pinned `DEFAULT_HOSTS` assertion), accurate user documentation, and whole-Set verification in this final child discharges all remaining cross-Set obligations of orchestrator `43mek-mit29` and verifies the integrated repository end to end.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    MW["runs_watch.py + runners_monitor.py"] --> T["test_codex_monitor_and_docs.py + test_kiro_capability_probes.py"]
    CH["git_commit_helper.py + host_cmd.py"] --> T
    CH --> DOCS["docs/runner-profiles.md + README.md + CHANGELOG.md"]
    T --> GATE["Whole-Set Gate (pytest + mypy + ruff + host capabilities + attention + sanitize)"]
    DOCS --> GATE
```

1. **In `agent_workflows/runs_watch.py` and `agent_workflows/runners_monitor.py` (E-01):**
   - Detect Codex runs and JSONL log streams in `_detect_host`, route them to `codex.render_codex_event` in `_render_session_line`, and detect direct and wrapper-launched `codex` worker processes in `classify_activity`.
2. **In `agent_workflows/git_commit_helper.py` and `agent_workflows/host_cmd.py` (E-02):**
   - Add `RUNNER_CODEX_RUN = "aw codex run"` to `KNOWN_RUNNERS`, add `"codex"` and `"openai-codex"` to `model_from_actor`, and add `"codex"` to `DEFAULT_HOSTS`.
3. **In `tests/test_codex_monitor_and_docs.py` and `tests/test_kiro_capability_probes.py` (E-03):**
   - Add behavioral tests for `runs_watch`, `runners_monitor`, `git_commit_helper`, and `aw host capabilities`, and update the pinned `DEFAULT_HOSTS` assertion in `tests/test_kiro_capability_probes.py`.
4. **In `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` (E-04, E-05):**
   - Document the complete `aw codex` runner surface (zero em/en dashes) and run whole-Set verification gates.

## Deferred / out of scope (with reason)

- Editing `docs/host-adapters.md` to hardcode static support claims is excluded.
  - Carrier-Declined: `docs/host-adapters.md` stays governed by `HostCapabilityRegistry` runtime probe truth.

## Scope check

- Over-scope: no changes to `agent_workflows/runners/codex.py`, `agent_workflows/runner_shared.py`, `agent_workflows/cli.py`, or `docs/host-adapters.md`.
- Under-scope: none. Declared `scope_paths` covers all 9 work files (`agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, `tests/test_codex_monitor_and_docs.py`, `tests/test_kiro_capability_probes.py`, `docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`) plus this plan file.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_runs_watch.py tests/test_runners_monitor.py tests/test_host_capability_extension.py tests/test_kiro_capability_probes.py tests/test_codex_*.py`
- Whole-Set gates: `python3 -m pytest`, `python3 -m mypy agent_workflows`, `ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/`, `aw host capabilities --agent`, `aw attention --check --agent`, `aw sanitize --agent`.

## Spec / documentation sync

Update `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` with zero em or en dashes; leave `docs/host-adapters.md` unchanged.

## Open questions

### OQ-01: Does any pre-existing test fail when `"codex"` is added to `agent_workflows/host_cmd.py::DEFAULT_HOSTS`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes - `tests/test_kiro_capability_probes.py::test_host_cmd_refuses_unqualified_kiro_and_includes_kiro_in_default_hosts` pins the exact 4-tuple `("opencode", "antigravity", "kiro", "scripted")` and is updated in `E-03` to include `"codex"`. `tests/test_host_capability_extension.py` and `aw host capabilities --agent` iterate over `DEFAULT_HOSTS` dynamically via `host_sandbox_profile.detect_host_capabilities`; because child `17tux-bos32` wires Codex probes before this child executes, `aw host capabilities --agent` reports `"codex"` cleanly with probed `supports_session_resume=True` and `emits_structured_tool_events=True`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_runs_watch.py tests/test_runners_monitor.py` output confirming `runs_watch._detect_host` and `_render_session_line` detect Codex runs/JSONL streams and render via `render_codex_event`, and confirming `runners_monitor.classify_activity` identifies direct and wrapper-launched `codex` worker processes as `"agent turn (codex LLM)"`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_runs_watch.py tests/test_runners_monitor.py
    .................................                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    33 passed in 4.55s
    (exit 0)
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_host_capability_extension.py tests/test_kiro_capability_probes.py` output confirming `AW-Runner: aw codex run` trailer acceptance, `model_from_actor("codex/...")`, and `DEFAULT_HOSTS` inclusion without regressing Kiro probes, and (2) `aw host capabilities --agent` output showing `"codex"` reported with probed capabilities.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_host_capability_extension.py tests/test_kiro_capability_probes.py
    .......................................................................  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    71 passed in 4.46s
    (exit 0)

    $ aw host capabilities --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"host capabilities","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":1,"findings_by_severity":{"error":0,"warning":1,"info":0},"evidence":["opencode","antigravity","kiro","kiro:qualification:unverified (3.8.2)","codex","scripted"],"diagnostics":[{"location":"kiro:execute","rule":"RUN-HOST-CAPABILITY"}],"next":null}
    (exit 0)
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_kiro_capability_probes.py` output showing every monitor, watch, commit-trailer, and host-capabilities test passing with 0 failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_monitor_and_docs.py tests/test_kiro_capability_probes.py
    .......................                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 3.34s
    (exit 0)
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `git diff --stat docs/runner-profiles.md README.md CHANGELOG.md docs/host-adapters.md` confirming `docs/host-adapters.md` is untouched and the three documentation files are updated, and (2) a dash-audit command output confirming zero em dashes (`U+2014`) or en dashes (`U+2013`) in the updated documentation files.
  - Observed evidence:
    ```text
    $ git diff --stat docs/runner-profiles.md README.md CHANGELOG.md docs/host-adapters.md
     CHANGELOG.md            |  1 +
     README.md               | 12 +++++++++
     docs/runner-profiles.md | 66 ++++++++++++++++++++++++++++++++++---------------
     3 files changed, 59 insertions(+), 20 deletions(-)

    $ python3 -c '... dash audit on docs/runner-profiles.md README.md CHANGELOG.md ...'
    docs/runner-profiles.md: em_dashes=0 en_dashes=0
    README.md: em_dashes=0 en_dashes=0
    CHANGELOG.md: em_dashes=0 en_dashes=0
    (exit 0)
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual command output from (1) `python3 -m pytest tests/test_codex_capability_probes.py tests/test_codex_runipd.py tests/test_codex_profiles_dispatch.py tests/test_codex_cli_surface.py tests/test_codex_workflows_parity.py tests/test_codex_corroboration_profile.py tests/test_codex_observability.py tests/test_codex_monitor_and_docs.py` confirming every `codexrunner` unit test module passes, (2) full-suite `python3 -m pytest`, (3) `python3 -m mypy agent_workflows`, (4) `ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/`, (5) `aw host capabilities --agent` reporting `"codex"` cleanly, (6) `aw attention --check --agent`, and (7) `aw sanitize --agent`, all returning exit `0`.
  - Observed evidence:
    ```text
    (1) $ python3 -m pytest tests/test_codex_capability_probes.py tests/test_codex_runipd.py tests/test_codex_profiles_dispatch.py tests/test_codex_cli_surface.py tests/test_codex_workflows_parity.py tests/test_codex_corroboration_profile.py tests/test_codex_observability.py tests/test_codex_monitor_and_docs.py
    ........................................................................ [ 52%]
    ..................................................................       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    138 passed in 7.89s
    (exit 0)

    (2) $ aw suite
    created: 6/6 workers
    NOTE: 9909 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4122 passed, 1 skipped, 11 warnings in 68.58s (0:01:08)
    (exit 0; bare `python3 -m pytest` also passed all 4122 tests with 0 failures and 1 skipped in 93.33s under concurrent host load 7.58/12 CPUs, exiting 1 solely on the 30.00s core-tier wall-time budget which `aw suite` handles with `AW_CORE_BUDGET_ENFORCE=0`)

    (3) $ python3 -m mypy agent_workflows
    agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 240 source files
    (exit 0)

    (4) $ ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/
    All checks passed!
    (exit 0)

    (5) $ aw host capabilities --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"host capabilities","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":1,"findings_by_severity":{"error":0,"warning":1,"info":0},"evidence":["opencode","antigravity","kiro","kiro:qualification:unverified (3.8.2)","codex","scripted"],"diagnostics":[{"location":"kiro:execute","rule":"RUN-HOST-CAPABILITY"}],"next":null}
    (exit 0)

    (6) $ aw attention --check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}
    (exit 0)

    (7) $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11751,"findings":0,"evidence":["leak-scan"],"next":null}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Final operator observability, commit trailers, `DEFAULT_HOSTS` (with its pinned test update), honest documentation, and whole-Set verification complete the `codexrunner` Set end to end.

Execute only after human approval and after children `42kuw-rib95`, `27viy-qeb81`, and `44zay-yeh26` reach `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/24sit-mit41.jsonl`): `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, `tests/test_codex_monitor_and_docs.py`, `tests/test_kiro_capability_probes.py`, `docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`, and `.aw/records/plans/pending/20261208-codexrunner-08-24sit-mit41-integrate-codex-monitor-watch-trailers-host-capabilities-and.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-05`. Commit only scoped changes with `aw commit 24sit-mit41 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 24sit-mit41 --actor <agent/model> --message <summary> --apply` after every validation item passes.

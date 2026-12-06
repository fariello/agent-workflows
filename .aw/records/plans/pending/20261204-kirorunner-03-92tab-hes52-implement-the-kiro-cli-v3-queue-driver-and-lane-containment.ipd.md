---
id: 92tab-hes52
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/92tab-hes52.jsonl; use `aw show 92tab-hes52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement the Kiro CLI V3 queue driver and lane containment

## Goal

Implement the Kiro command-line interface (CLI) V3 queue and prompt driver (`agent_workflows/runners/kiro.py`, implementing `72zaw-gop28` R-01 through R-06) using the qualified V3 host contract from child `34qek-kuy17`, the `agent_workflows/runners/` subpackage and shared `--add-dir` / Turn-2 prompt-audit helpers from Set `runnerspkg` (`12cip-got28`, `15ceh-vom86`), and the host-neutral `HostQueueBinding` / `run_queue_core` seam from child `91nus-hir44`, so isolated implementation plan (IPD) lanes execute, review, verify, recover, and integrate safely with fail-closed containment and full runner parity.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 Add `KIRO_HOST_LABELS` and `agent_workflows/runners/kiro.py` consuming `agent_workflows/runner_shared.py::HostQueueBinding`, `FollowupTurnRequest`, `execute_item_core`, `run_queue_core`, and `run_adhoc_prompt_turn`, enforce fail-closed V3 qualification admission before run creation, and wire `kiro` driver probes into `agent_workflows/host_sandbox_profile.py` (`72zaw-gop28` R-01, `72zaw-gop28` R-06).
  - Depends on: none
  - Expected outcome:
    - `agent_workflows/runners/kiro.py` defines `KIRO_HOST_LABELS` (`id="kiro_runipd"`, `command="aw kiro run"`, `review_command="aw kiro review"`, `argv_tokens=("kiro",)`, `argv_subcommands=("run", "runipd")`, `product="Kiro"`, explicit `report_title`, `shell_tool`, `full_auto_actor`, and `dependency_block_recovery`) locally so `tests/test_hostdedup_third_host.py`'s two-host `runner_shared` registry closure remains green until child `36gad-muc32` re-exports `KIRO_HOST_LABELS` on `runner_shared.py` alongside analytics/viewer registration.
    - `agent_workflows/runners/kiro.py` exposes `build_parser`, `build_prompt_parser`, `initialize_run`, `execute_item`, `run_queue`, `handle_integrate_command`, `handle_audit_command`, `handle_stop_command`, `install_stop_triggers`, `reconcile_interrupted`, `requeue_interrupted`, `main`, and `main_prompt` (`aw kiro prompt`), delegating queue, item, and ad-hoc prompt (including Turn-2 `--audit` / `--verify-only`) orchestration to `runner_shared.py::run_queue_core`, `execute_item_core`, and `run_adhoc_prompt_turn` via `HostQueueBinding` without copying host-neutral orchestration.
    - `initialize_run` and dispatch preflight call `host_sandbox_profile.py::preflight_host_capabilities` (and `host_capability_registry.py`'s V3 qualification check from `34qek-kuy17`) and refuse fail-closed before creating a run when Kiro lacks current V3 qualification evidence (`72zaw-gop28` R-01).
    - `agent_workflows/host_sandbox_profile.py::_capture_turn_argv`, `_probe_session_resume` (`--resume-id`), `_probe_host_event_renderer` (canonical Kiro tool event vs non-tool discriminator via `agent_workflows.runners.kiro`'s renderer), and `_probe_host_stream_argv` (`--output-format stream-json`) are wired to `agent_workflows.runners.kiro` (discharging the handoff carried from `34qek-kuy17`), while `execute` remains refused for unqualified/V2 Kiro.
  - Execution state: pending
- [ ] E-03 Implement `agent_workflows/runners/kiro.py::run_kiro_turn` and its JSON Lines event renderer with list argument-vector (argv) construction, V3 headless streaming, subprocess `cwd`, `StallWatchdog` progress, `lane_containment.py` observers, session extraction, and fail-closed terminal classification (`72zaw-gop28` R-01, `72zaw-gop28` R-02).
  - Depends on: E-02
  - Expected outcome:
    - `run_kiro_turn` constructs a list argv beginning with `["kiro-cli", "chat", "--v3", "--no-interactive", "--output-format", "stream-json"]` (reusing `34qek-kuy17`'s canonical V3 probe argv builder where shared), passes the prompt as one argv element, executes with `shell=False` and subprocess `cwd=work_dir`, never passes undocumented `--dir` or `--workdir` flags, and never adds `--trust-all-tools` by default (`72zaw-gop28` R-01, `72zaw-gop28` R-04).
    - Incremental JSON Lines parsing (reusing `34qek-kuy17`'s terminal-event classifier in `host_capability_registry.py`) records the Kiro session identifier, agent text, tool progress (feeding `StallWatchdog`, `lane_containment.py::MissingInputObserver`, and `HostTruncationObserver`), and terminal result, returning the unified 4-tuple `(returncode, session_id, log_path, argv)`.
    - Exit code `3` (required Model Context Protocol (MCP) startup failure), exit code `4` (unavailable agent or mode), any terminal `runError` JSON record (even when process exit code is `0`), timeout/interruption, malformed terminal JSONL, or missing terminal completion record is classified distinctly as non-success so a worker or verifier can never finalize an item as `executed`, and the lane remains preserved/recoverable (`72zaw-gop28` R-02).
  - Execution state: pending
- [ ] E-04 Add lane-specific least-privilege Kiro permissions and custom-agent configuration, fail-closed per-lane `KIRO_HOME` authentication checks, OS/Kiro sandbox checks, credential redaction, and cross-worktree plus fresh-verifier session enforcement (`72zaw-gop28` R-03, `72zaw-gop28` R-04, `72zaw-gop28` R-05).
  - Depends on: E-03
  - Expected outcome:
    - Restrictive executor and verifier custom-agent configurations and explicit least-privilege permission policies (no default `--trust-all-tools`) are materialized inside lane-local scratch; repeatable `--add-dir <DIR>` paths (from `options["add_dirs"]`, matching `15ceh-vom86` runner parity) are translated into explicit per-directory allowlist entries inside the lane-local custom-agent policy without enabling `--trust-all-tools` (refusing fail-closed for invalid paths or incompatible `--sandbox`/hardened OS `execution_profile`); credentials (`KIRO_API_KEY`) are read only from process environment variables and are never written to argv, prompts, custom-agent config files, logs, `state.json`, or run evidence (`72zaw-gop28` R-04, R-06).
    - Captured stream logs, error snippets, and durable run evidence pass through `agent_workflows/run_ledger_store.py::RedactionPolicy` and `agent_workflows/host_runner.py::redact_worker_output` so injected secrets never survive in durable artifacts (`72zaw-gop28` R-04).
    - Per-lane `KIRO_HOME` isolation is used only when `KIRO_API_KEY` is present in the environment and current qualification evidence establishes V3 authentication for isolated `KIRO_HOME`; otherwise dispatch refuses fail-closed before launch and never silently inherits shared `HOME`/`KIRO_HOME` session state (`OQ-01`, `72zaw-gop28` R-05).
    - When either Kiro `--sandbox` or the hardened OS `execution_profile` (reusing `agent_workflows/host_sandbox_profile.py::select_execution_profile`, `build_sandbox_plan`, and `enter_sandbox` as in `agent_workflows/runners/oc.py::_apply_execution_profile`) is requested and cannot activate, the driver refuses fail-closed rather than weakening containment (`72zaw-gop28` R-05).
    - Every isolated lane turn starts with a fresh Kiro session; captured session IDs record their owning worktree path, cross-worktree `--resume-id` reuse is explicitly refused before launch, and `spawn_verifier` always launches a fresh session with explicit `cwd=work_dir` (`72zaw-gop28` R-03).
  - Execution state: pending
- [ ] E-05 Add offline behavioral end-to-end fake-Kiro queue tests in `tests/test_kiro_runipd.py` (driving `tests/fake_kiro_cli.py` from `34qek-kuy17`) and probe tests in `tests/test_host_sandbox_profile.py` covering multi-lane isolated execution, fresh-session verification, terminal failures, session/containment/sandbox refusals, secret redaction, retries, recovery, and integration (`72zaw-gop28` R-01 through R-06).
  - Depends on: E-04
  - Expected outcome:
    - Behavioral outcome tests (conforming to `GUIDING_PRINCIPLES.md` P16, with zero AST/source-text pins and zero live paid host calls per `12vif-had28` `OQ-03`) exercise: (1) unqualified/V2 Kiro refusal before run creation; (2) two-lane end-to-end fake-Kiro queue execution with fresh per-lane sessions, JSON Lines logs, fresh-session verification, and lane integration; (3) fail-closed handling of terminal `runError` (including exit 0 + `runError`), exit 3, exit 4, timeout/stall, and missing/malformed terminal records; (4) executor/verifier session separation, cross-worktree `--resume-id` refusal, no `--dir`/`--workdir`, no default `--trust-all-tools`, per-lane `KIRO_HOME` refusal when `KIRO_API_KEY` or auth qualification is missing, hardened/Kiro sandbox refusal when unavailable, and redaction of injected test secrets across logs/state/agent-config files; and (5) `host_sandbox_profile` probe verification for Kiro's argv, `--resume-id`, and renderer probes.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::execute_item_core` clears inherited sessions on newly allocated isolation worktrees (`lanesess` `87yak-hif96`), and `91nus-hir44` provides `HostQueueBinding`, `FollowupTurnRequest`, and `run_queue_core` so a third host shares the entire queue/item/follow-up/integration engine without copying `run_queue`.
- `agent_workflows/host_runner.py::run_worker_process` and `redact_worker_output` enforce list argv, `shell=False`, bounded timeouts, and output redaction; `agent_workflows/run_ledger_store.py::RedactionPolicy` redacts durable records.
- `agent_workflows/lane_containment.py` owns `MissingInputObserver`, `HostTruncationObserver`, `isolation_notice`, and lane-teardown retention; `agent_workflows/host_sandbox_profile.py` owns hardened OS sandbox planning (`select_execution_profile`, `build_sandbox_plan`, `enter_sandbox`) and executed driver probes (`_capture_turn_argv`, `_probe_session_resume`, `_probe_host_event_renderer`, `_probe_host_stream_argv`).
- `tests/test_hostdedup_third_host.py::ThirdHostInitializationAndLimitTests` discovers every `HostLabels` attribute on `runner_shared` and asserts analytics routing via `run_analytics_sources.py::_GENERATION_HOSTS` (and asserts `len == 2` on `runner_shared` at line 672). Keeping `KIRO_HOST_LABELS` defined in `agent_workflows/runners/kiro.py` during `92tab-hes52` avoids breaking `tests/test_hostdedup_third_host.py` before child `36gad-muc32` registers Kiro in `runner_shared.py`, `run_analytics_sources.py`, and `tests/test_hostdedup_third_host.py`.

## Findings

Research `52vef-hed48` (R-05..R-08) establishes that Kiro V3 sessions are directory-scoped and locked to one active process, headless mode denies actions requiring approval unless configured by restrictive agent rules, exits 3 and 4 distinguish required-MCP startup failures from unavailable agents/modes, and a terminal `runError` JSON Lines record must fail the turn independently of process exit code. Because `34qek-kuy17` deferred driver-level `host_sandbox_profile.py` probe wiring to `92tab-hes52`, and `91nus-hir44` supplies `HostQueueBinding` and `run_queue_core`, `92tab-hes52` delivers the complete, secured Kiro queue driver and probe hookups offline against `tests/fake_kiro_cli.py`, while live Kiro dispatch stays refused until an operator runs the live V3 qualification probe (per maintainer ruling in `12vif-had28` `OQ-03`).

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    PRE["Preflight: V3 qualification + KIRO_HOME/KIRO_API_KEY + sandbox checks"] --> PASS{Qualified and contained?}
    PASS -->|No| REFUSE["Fail closed before dispatch (no run or weakened containment)"]
    PASS -->|Yes| BIND["runners/kiro.py (KIRO_HOST_LABELS + HostQueueBinding)"]
    BIND --> RQ["runner_shared.py::run_queue_core -> execute_item_core"]
    RQ --> TURN["runners/kiro.py::run_kiro_turn (shell=False, cwd=work_dir, stream-json)"]
    TURN --> CHECK{Terminal JSONL ok, no runError, exit 0?}
    CHECK -->|No: runError / exit 3 / exit 4 / stall / malformed| FAIL["Preserve recoverable lane; refuse finalize"]
    CHECK -->|Yes| VERIFY["spawn_verifier (fresh session, cwd=work_dir) -> redact & integrate"]
```

1. **In `agent_workflows/runners/kiro.py` (E-02, E-03, E-04):**
   - Define `KIRO_HOST_LABELS` locally (re-exported on `runner_shared.py` later by `36gad-muc32`) and build a per-call `runner_shared.HostQueueBinding` delegating `run_queue` and `execute_item` to `runner_shared.run_queue_core` and `runner_shared.execute_item_core`.
   - Implement `build_parser`, `build_prompt_parser`, `initialize_run` (with fail-closed V3 qualification preflight), `handle_integrate_command`, `handle_audit_command`, `handle_stop_command`, `install_stop_triggers`, `reconcile_interrupted`, `requeue_interrupted`, `main`, and `main_prompt` (delegating to `runner_shared.run_adhoc_prompt_turn` with Turn-2 `--audit` / `--verify-only` parity from `15ceh-vom86`).
   - Implement `run_kiro_turn` and `render_kiro_event` with list argv (`kiro-cli chat --v3 --no-interactive --output-format stream-json`, no `--dir`/`--workdir`, no default `--trust-all-tools`), `shell=False`, `cwd=work_dir`, `StallWatchdog`, `MissingInputObserver`, `HostTruncationObserver`, and fail-closed classification of `runError`, exit 3, exit 4, timeout, and malformed/missing terminal records.
   - Implement lane-local restrictive executor/verifier custom-agent configs (translating repeatable `--add-dir` paths into explicit per-directory allowlist entries without `--trust-all-tools`), env-only `KIRO_API_KEY` handling with `RedactionPolicy` + `redact_worker_output` redaction, fail-closed per-lane `KIRO_HOME` checks (`OQ-01`), Kiro `--sandbox` and hardened OS `execution_profile` fail-closed activation, cross-worktree `--resume-id` refusal, and mandatory fresh-session verification.
2. **In `agent_workflows/host_sandbox_profile.py` (E-02):**
   - Wire `"kiro"` into `_capture_turn_argv`, `_probe_session_resume` (`--resume-id`), `_probe_host_event_renderer` (using `agent_workflows.runners.kiro.render_kiro_event`), and `_probe_host_stream_argv` (`--output-format stream-json`) while keeping `execute` refused for unqualified/V2 Kiro.
3. **In `tests/test_kiro_runipd.py` and `tests/test_host_sandbox_profile.py` (E-05):**
   - Add offline behavioral end-to-end tests driving `tests/fake_kiro_cli.py` from `34qek-kuy17` for all `72zaw-gop28` R-01..R-06 and AC-02..AC-04 behaviors plus `host_sandbox_profile` probe assertions.

## Deferred / out of scope (with reason)

- Re-exporting `KIRO_HOST_LABELS` on `agent_workflows/runner_shared.py`, registering Kiro in `runner_profiles.py`, `run_dispatch.py`, `cli.py`, `host_cmd.py::DEFAULT_HOSTS`, `run_analytics_sources.py`, `run_viewer.py`, `run_dashboard.py`, completion, `tests/test_hostdedup_third_host.py`, and user documentation is owned by child `36gad-muc32`.
  - Carrier: 36gad-muc32
- Kiro cloud sessions, Kiro CLI 2.x support, and Kiro subagent orchestration as a replacement for lane isolation are excluded.
  - Carrier-Declined: this driver executes local Kiro CLI V3 isolated worktree lanes only.

## Scope check

- Over-scope: no runner-profile schema, no `cli.py` dispatch routing, no `run_analytics_sources.py` or `runner_shared.py` `KIRO_HOST_LABELS` export (fenced to `36gad-muc32` so `tests/test_hostdedup_third_host.py` stays green).
- Under-scope: none. Concrete `scope_paths` (5 paths, recorded in `.aw/records/meta/92tab-hes52.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`), `host_sandbox_profile.py` probe wiring carried from `34qek-kuy17`, the Kiro driver, lane containment, redaction, and offline end-to-end behavioral tests are all included.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_kiro_runipd.py tests/test_host_sandbox_profile.py tests/test_kiro_capability_probes.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py tests/test_lane_containment.py`.
- Type check on changed modules: `python3 -m mypy agent_workflows/runners/kiro.py agent_workflows/host_sandbox_profile.py`.
- Whole-suite and repository gates: `python3 -m pytest`, `make test-all`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Spec `72zaw-gop28` (`Spec: Kiro CLI V3 runner host`, R-01..R-06, AC-02..AC-04) governs this driver; amend `72zaw-gop28` only if implementation uncovers a Kiro V3 event-shape or containment detail that differs from the approved contract (using `--scope-reason` at finalize if amended). User-facing product documentation belongs to child `36gad-muc32`.

## Open questions

### OQ-01: Does the first release isolate `KIRO_HOME`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The driver uses a per-lane `KIRO_HOME` only when `KIRO_API_KEY` is present and the qualification proves the V3 launch authenticates through that environment. Otherwise it refuses before dispatch. It never silently inherits shared session state as a fallback.

## Validation and cross-check (verify before reporting done)
- [ ] V-02 validates E-02
  - Required evidence: Covers `72zaw-gop28` R-01 and `72zaw-gop28` R-06. Paste actual runner output from (1) `python3 -m pytest tests/test_kiro_runipd.py tests/test_host_sandbox_profile.py tests/test_hostdedup_third_host.py` proving `agent_workflows.runners.kiro` initializes and dispatches through `runner_shared.HostQueueBinding`/`run_queue_core` and `run_adhoc_prompt_turn` (including `--audit`/`--verify-only`), refuses unqualified/V2 Kiro before creating a run, passes `host_sandbox_profile` Kiro argv/`--resume-id`/renderer probes while keeping unqualified `execute` refused, and leaves `tests/test_hostdedup_third_host.py` green, and (2) `python3 -m mypy agent_workflows/runners/kiro.py agent_workflows/host_sandbox_profile.py` exiting 0.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `72zaw-gop28` AC-03 (`72zaw-gop28` R-01, `72zaw-gop28` R-02). Paste actual `python3 -m pytest tests/test_kiro_runipd.py` output proving `run_kiro_turn` emits list argv `kiro-cli chat --v3 --no-interactive --output-format stream-json` with `shell=False` and subprocess `cwd=work_dir` (no `--dir`/`--workdir`, no default `--trust-all-tools`), parses JSON Lines into session/progress/terminal records, and prevents item finalization (leaving recoverable lane state) on terminal `runError` (including exit 0 + `runError`), exit 3, exit 4, timeout/stall, and missing or malformed terminal records.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `72zaw-gop28` AC-04 (`72zaw-gop28` R-03, `72zaw-gop28` R-04, `72zaw-gop28` R-05). Paste actual `python3 -m pytest tests/test_kiro_runipd.py` output proving: (1) executor and verifier never share a session and cross-worktree `--resume-id` reuse is refused before launch; (2) restrictive lane-local custom-agent configs contain no secrets and `--trust-all-tools` is absent; (3) injected test `KIRO_API_KEY` values are redacted across logs, state, and durable evidence (`RedactionPolicy`/`redact_worker_output`); (4) missing `KIRO_API_KEY` or missing `KIRO_HOME` qualification refuses fail-closed before dispatch without falling back to shared state; and (5) unavailable Kiro `--sandbox` or hardened OS `execution_profile` refuses fail-closed.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `72zaw-gop28` AC-02, `72zaw-gop28` AC-03, and `72zaw-gop28` AC-04 (`72zaw-gop28` R-01 through R-06). Paste actual runner output from (1) `python3 -m pytest tests/test_kiro_runipd.py` showing the two-lane offline fake-Kiro end-to-end queue test (driving `tests/fake_kiro_cli.py`, fresh per-lane sessions, JSON Lines logs, fresh verification, retries, recovery, and integration) passing, (2) full-suite `python3 -m pytest` and `make test-all` passing, and (3) `aw check all --agent` and `aw sanitize --agent` returning clean (exit 0).
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The Kiro driver, `host_sandbox_profile` probe wiring, security containment boundary, and offline fake-Kiro end-to-end tests must land together so an executable unsecured host never exists.

Execute only after human approval and after children `34qek-kuy17` and `91nus-hir44` reach `executed` (`item_dependencies: executed:34qek-kuy17, executed:91nus-hir44`, which transitively gate on `state:spec:approved:72zaw-gop28` per maintainer ruling `12vif-had28` `OQ-03` and on Set `runnerspkg` `executed:12cip-got28, executed:15ceh-vom86`; all tests run offline against `tests/fake_kiro_cli.py` while live Kiro dispatch stays gated on a separate operator-run live V3 probe). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/92tab-hes52.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`): `agent_workflows/runners/kiro.py`, `agent_workflows/host_sandbox_profile.py`, `tests/test_kiro_runipd.py`, `tests/test_host_sandbox_profile.py`, and `.aw/records/plans/pending/20261204-kirorunner-03-92tab-hes52-implement-the-kiro-cli-v3-queue-driver-and-lane-containment.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test, type-check, repository check, and sanitize command claimed in `V-02`..`V-05`; never claim success you did not run. Commit only scoped changes with `aw commit 92tab-hes52 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 92tab-hes52 --actor <agent/model> --message <summary> --apply` after every validation item passes.

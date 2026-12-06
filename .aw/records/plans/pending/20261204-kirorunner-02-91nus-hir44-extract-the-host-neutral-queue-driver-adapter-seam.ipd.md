---
id: 91nus-hir44
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/91nus-hir44.jsonl; use `aw show 91nus-hir44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extract the host-neutral queue-driver adapter seam

## Goal

Create the smallest host-neutral queue-driver adapter seam in `agent_workflows/runner_shared.py` so a third queue host (such as the planned Kiro command-line interface (CLI) V3 driver in child `92tab-hes52`, implementing `72zaw-gop28` R-06) can reuse the existing queue-dispatch, lifecycle, worktree, retry, stop, review, audit, and integration engine without copying host-neutral runner logic or hitting binary OpenCode/Antigravity branches.

## Detailed Implementation Checklist (TODO)

- [x] E-02 Define a typed `HostQueueBinding` and shared `run_queue_core` entry point in `agent_workflows/runner_shared.py`, and remove binary OpenCode/Antigravity host branches from shared execution, follow-up, and reporting paths (`72zaw-gop28` R-06).
  - Depends on: none
  - Expected outcome:
    - `agent_workflows/runner_shared.py::HostQueueBinding` (frozen dataclass or `NamedTuple` with no silent defaults on `host_labels` or turn callbacks, matching `HostLabels`'s fail-closed construction invariant) declares `host_labels`, `host_key`, `driver_label`, `runner_label`, `spawn_executor`, `spawn_verifier` (enforcing a fresh session with no inherited `session_id` or `use_continue` and explicit `work_dir`), `spawn_followup` (taking a typed `FollowupTurnRequest` carrying prompt, attempt, worktree, session, and suffix metadata), optional `observe_host_model`, and late-bound `driver_module` access.
    - `agent_workflows/runner_shared.py::run_queue_core` owns the shared queue loop currently duplicated across `agent_workflows/runners/oc.py::run_queue` and `agent_workflows/runners/agy.py::run_queue`, dispatching items through the injected binding (or late-bound `driver_module.execute_item` so existing monkeypatch tests continue to intercept execution).
    - `agent_workflows/runner_shared.py::execute_item_core` accepts `binding: HostQueueBinding | None = None` while keeping its existing keyword-only signature backward-compatible for direct callers (such as `tests/test_runner_fallback_bindings.py`).
    - All 13 hardcoded `if host_labels == OC_HOST_LABELS:` `resume_via_launcher` branches in `agent_workflows/runner_shared.py` (`_integrate_production_lane_with_conformance_retry`, `handle_review_orchestrator_readiness`, `run_review_sequence`, `perform_carrier_verification`, and nine sites in `execute_item_core`) route through `binding.spawn_followup` (falling back to the legacy `raw_launcher` adapter only when `binding` is omitted).
    - All binary `"agy" if ... else "oc"` / `AGY_HOST_LABELS if ... else OC_HOST_LABELS` switches on the queue, execution, session-isolation, escalation, proposal, and unclosed-report paths (`_host_key_for_labels`, `_detect_state_host`, `enforce_orchestrator_probe_gate`, `check_runaway_escalation`, five `host_name` sites in `execute_item_core`, `perform_coordinator_proposal_file`, and `render_unclosed_report`) resolve from the supplied `HostLabels` or `host_labels_for_driver_id` so a third host is never misclassified as OpenCode or Antigravity and cross-host resume clears incompatible sessions.
    - `agent_workflows/runner_shared.py` never imports `agent_workflows/runners/oc.py` or `agent_workflows/runners/agy.py`, and does not add `KIRO_HOST_LABELS` (fenced to `92tab-hes52` so the two-host registry guard in `tests/test_hostdedup_third_host.py` stays green).
  - Execution state: performed
- [x] E-03 Refactor `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` to build their `HostQueueBinding` per call and delegate `execute_item` and `run_queue` to `agent_workflows/runner_shared.py::execute_item_core` and `agent_workflows/runner_shared.py::run_queue_core` (`72zaw-gop28` R-06).
  - Depends on: E-02
  - Expected outcome:
    - `agent_workflows/runners/oc.py::execute_item` and `agent_workflows/runners/oc.py::run_queue`, and `agent_workflows/runners/agy.py::execute_item` and `agent_workflows/runners/agy.py::run_queue`, route through `HostQueueBinding`, `execute_item_core`, and `run_queue_core` while preserving their public function signatures (including `agent_workflows/runners/agy.py::run_queue(..., retry_incomplete: bool = False)`), parser APIs, argument-vector (argv) construction, stream parsing, attended-turn launch, `item_statusline` labels, retry, stop, review, audit, integration, and `driver.id`/`driver.path`/`driver.sha256` attribution.
    - Both drivers construct their binding at call time and resolve `run_opencode` / `run_agy_turn`, `execute_item`, `save_state`, `write_report`, `driver_begin`, `driver_finalize`, `run_suite_check`, `process_backlog_close`, and `run_checked` late through their own module namespace, and preserve the positional calling shape of `run_opencode` and `run_agy_turn` inside `spawn_followup` via `runner_shared.resume_via_launcher`, so existing monkeypatch test doubles and `agent_workflows/host_sandbox_profile.py::_capture_turn_argv` keep working without modification.
  - Execution state: performed
- [x] E-04 Add behavioral tests in `tests/test_runner_queue_binding.py` covering binding construction, third-host queue/item/follow-up/verifier dispatch, host-label attribution, cross-host session clearing, and fresh-subprocess driver independence (`72zaw-gop28` R-06).
  - Depends on: E-03
  - Expected outcome:
    - Behavioral outcome tests (conforming to `GUIDING_PRINCIPLES.md` P16: exercising real callables and subprocesses, never inspecting source code via `ast`, `inspect`, `read_text`, or regex) prove: (1) missing required `HostQueueBinding` fields fail closed with `TypeError`; (2) a synthetic third host (`HostLabels` + `HostQueueBinding`, registered only inside the test with teardown) executes a multi-item queue through `runner_shared.run_queue_core` and `runner_shared.execute_item_core`—including normal turn, follow-up/re-ask turn via `spawn_followup`, fresh-session verifier turn via `spawn_verifier` (asserting no executor `session_id` leaks and `work_dir` is forwarded), and host-specific attribution without falling back to `"oc"` or `"agy"`; (3) cross-host resume clears sessions when switching between a third host and OpenCode/Antigravity; (4) `agent_workflows.runners.oc.run_queue` and `agent_workflows.runners.agy.run_queue` delegate to `runner_shared.run_queue_core` with their own late-bound collaborators and host labels; and (5) in a fresh Python subprocess with a `sys.meta_path` blocker forbidding `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, `agent_workflows.runner_shared` imports cleanly and executes `run_queue_core` for a third-host binding without loading either driver.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` must not import `agent_workflows/runners/oc.py` or `agent_workflows/runners/agy.py` (guarded behaviorally via fresh-subprocess `sys.meta_path` import blocking in `tests/test_runner_delegation_and_host_independence.py::TestRunnerHostIndependence`).
- `agent_workflows/runners/oc.py::execute_item` and `agent_workflows/runners/agy.py::execute_item` already delegate to `agent_workflows/runner_shared.py::execute_item_core`, whereas `runners/oc.py::run_queue` and `runners/agy.py::run_queue` still duplicate 516 functional lines differing only in 14 host-label/token substitutions and the `retry_incomplete` default.
- `agent_workflows/runner_shared.py::HostLabels` enforces no-defaults `NamedTuple` construction so missing host metadata raises `TypeError` instead of misattributing durable finalize records.
- `agent_workflows/runner_shared.py::resume_via_launcher` preserves each existing host launcher's positional parameter prefix because existing test doubles replace `runners.oc.run_opencode` and `runners.agy.run_agy_turn` with positional fakes; `agent_workflows/host_sandbox_profile.py::_capture_turn_argv` also invokes those launchers directly.
- `tests/test_hostdedup_third_host.py::ThirdHostInitializationAndLimitTests` proves a `HostLabels` descriptor alone can initialize a run via `runner_shared.initialize_run_core` but cannot execute queue turns, and asserts that only real shipped `HostLabels` instances exist on `runner_shared` (`len == 2` until `92tab-hes52` adds `KIRO_HOST_LABELS`).
- `tests/test_runner_fallback_bindings.py` calls `runner_shared.execute_item_core` directly with its existing keyword-only arguments and empty/real `driver_module` objects; `GUIDING_PRINCIPLES.md` P16 prohibits AST/source-inspection pins in tests.

## Findings

Inspecting `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` (relocated by prerequisite Set `runnerspkg`, `12cip-got28`) shows two remaining structural obstacles to a third queue driver (`agent_workflows/runners/kiro.py` in child `92tab-hes52`):
1. `runners/oc.py::run_queue` and `runners/agy.py::run_queue` still duplicate the entire 516-line queue-dispatch loop (signal-report registration, interruption reconciliation, stranded-lane integration, stop checkpoints, dependency cascading, deferred-integration retries, orchestrator retirement, item dispatch, and end-of-run reporting). Copying `run_queue` into Kiro would create a third divergent orchestration fork.
2. Even though `execute_item` already delegates to `runner_shared.py::execute_item_core`, `runner_shared.py` still hardcodes binary OpenCode/Antigravity assumptions at 13 `if host_labels == OC_HOST_LABELS:` `resume_via_launcher` call sites (`_integrate_production_lane_with_conformance_retry`, `handle_review_orchestrator_readiness`, `run_review_sequence`, `perform_carrier_verification`, and nine sites in `execute_item_core`), five `host_name = "agy" if "agy" in host_labels.id else "oc"` sites in `execute_item_core`, and six binary host-resolution helpers (`_host_key_for_labels`, `_detect_state_host`, `enforce_orchestrator_probe_gate`, `check_runaway_escalation`, `perform_coordinator_proposal_file`, `render_unclosed_report`). A third host would silently receive Antigravity's follow-up launcher signature and OpenCode's host key on those paths.

A broad rewrite of host launchers is unnecessary: each host driver keeps its own subprocess launch, stream parsing, and session extraction (`run_opencode`, `run_agy_turn`, and later `run_kiro_turn`), while `runner_shared.py` accepts a narrow typed `HostQueueBinding` for queue dispatch and turn callbacks.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    OC["runners/oc.py<br/>(OC HostQueueBinding)"] --> RQ["runner_shared.py::run_queue_core"]
    AGY["runners/agy.py<br/>(AGY HostQueueBinding)"] --> RQ
    THIRD["Future runners/kiro.py (92tab-hes52)<br/>or test third-host binding"] --> RQ
    RQ --> EIC["runner_shared.py::execute_item_core"]
    EIC -->|Normal / attended turn| SE["binding.spawn_executor"]
    EIC -->|Follow-up / re-ask / correction| SF["binding.spawn_followup"]
    EIC -->|Fresh-session verification| SV["binding.spawn_verifier"]
```

1. **In `agent_workflows/runner_shared.py` (E-02):**
   - Define frozen/no-defaults `FollowupTurnRequest` and `HostQueueBinding` types carrying `host_labels`, `host_key`, `driver_label`, `runner_label`, `spawn_executor`, `spawn_verifier`, `spawn_followup`, optional `observe_host_model`, and `driver_module`.
   - Extract `run_queue_core(run_dir, *, binding, retry_incomplete=False, output_mode=None, verbosity=None)` containing the shared queue loop with late-bound lookup of `execute_item`, `save_state`, `write_report`, `reconcile_interrupted`, `requeue_interrupted`, `retry_deferred_integrations`, `_integrate_stranded_lanes`, `_observe_between_turn_stop`, `_record_deliberate_stop`, `process_backlog_close`, `render_continuation_hint`, and `driver_actor` from `binding.driver_module` (falling back to shared implementations wired with `binding.host_labels` when a third-host module omits optional wrappers).
   - Extend `execute_item_core` with optional `binding: HostQueueBinding | None = None` while preserving backward compatibility for direct callers that pass `host_labels` / `spawn_executor` / `spawn_verifier` / `raw_launcher`.
   - Route all 13 `resume_via_launcher` follow-up call sites (`_integrate_production_lane_with_conformance_retry`, `handle_review_orchestrator_readiness`, `run_review_sequence`, `perform_carrier_verification`, and nine sites in `execute_item_core`) through `binding.spawn_followup` when `binding` is provided (keeping a legacy `raw_launcher` fallback only when `binding is None`).
   - Replace binary `OC`/`AGY` host-key and label fallbacks in `_host_key_for_labels`, `_detect_state_host`, `enforce_orchestrator_probe_gate`, `check_runaway_escalation`, the five `host_name` sites in `execute_item_core`, `perform_coordinator_proposal_file`, and `render_unclosed_report` with `HostLabels` / `host_labels_for_driver_id` lookup.
2. **In `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (E-03):**
   - Add per-call binding builders (`_build_host_queue_binding` or equivalent) that late-bind `run_opencode` / `run_agy_turn` and preserve their positional call shape inside `spawn_followup` via `runner_shared.resume_via_launcher`.
   - Replace both duplicated `run_queue` bodies with thin delegations to `runner_shared.run_queue_core` (preserving `runners.oc.run_queue(run_dir, retry_incomplete, ...)` and `runners.agy.run_queue(run_dir, retry_incomplete=False, ...)`).
   - Route `execute_item` in both drivers through the binding into `runner_shared.execute_item_core`, keeping `item_statusline`, attended-turn routing, parser APIs, and `run_opencode` / `run_agy_turn` signatures unchanged.
3. **In `tests/test_runner_queue_binding.py` (E-04):**
   - Add behavioral tests proving fail-closed `HostQueueBinding` construction, third-host queue/item/follow-up/verifier execution and attribution, cross-host session clearing, `runners.oc`/`runners.agy` `run_queue` delegation with late-bound collaborators, and fresh-subprocess `runner_shared` import independence with both drivers blocked.

## Deferred / out of scope (with reason)

- Adding `KIRO_HOST_LABELS`, `agent_workflows/runners/kiro.py`, and Kiro-specific argv, JSON Lines parsing, or permission containment is owned by child `92tab-hes52`.
  - Carrier: 92tab-hes52
- Registering Kiro in runner profiles, CLI commands, dashboards, viewers, analytics, and user documentation is owned by child `36gad-muc32`.
  - Carrier: 36gad-muc32
- Rewriting unrelated one-shot host runners (`agent_workflows/host_runner.py`) is excluded.
  - Carrier-Declined: Set `kirorunner` only needs the queue-driver seam.

## Scope check

- Over-scope: no new user-facing command, no `KIRO_HOST_LABELS` registration on `runner_shared`, no changes to `host_runner.py` or `runner_profiles.py`.
- Under-scope: none. Concrete `scope_paths` (5 paths, recorded in `.aw/records/meta/91nus-hir44.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`), removal of binary `OC`/`AGY` traps in `runner_shared.py`, existing-host parity coverage, and behavioral third-host tests are all included.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_runner_queue_binding.py tests/test_runner_fallback_bindings.py tests/test_runner_delegation_and_host_independence.py tests/test_hostdedup_third_host.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_stop_triggers_e2e.py tests/test_runner_resume_clears_stop.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_backlog_close_behavior.py tests/test_runner_shared.py`.
- Full test suite: `python3 -m pytest`.
- Type checking on changed runner modules: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py`.
- Leak/hygiene check: `aw sanitize --agent`.

## Spec / documentation sync

Spec `72zaw-gop28` (`Spec: Kiro CLI V3 runner host`, R-06) already specifies host parity and shared queue/lifecycle reuse; amend `72zaw-gop28` only if the delivered `HostQueueBinding` / `run_queue_core` seam differs from that contract (using `--scope-reason` at finalize if amended). No user documentation changes are required for an internal refactor; Kiro user docs belong to child `36gad-muc32`.

## Open questions

### OQ-01: Must existing drivers adopt the seam before Kiro ships?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The seam is not accepted until both existing drivers exercise it, because otherwise the new abstraction has no behavioral parity evidence and Kiro would create a third implementation path.

## Validation and cross-check (verify before reporting done)
- [x] V-02 validates E-02
  - Required evidence: Covers `72zaw-gop28` R-06. Paste actual runner output from (1) `python3 -m pytest tests/test_runner_queue_binding.py tests/test_runner_fallback_bindings.py tests/test_runner_shared.py` demonstrating fail-closed `HostQueueBinding` construction, third-host dispatch through `run_queue_core` and `execute_item_core` (including follow-up turns via `spawn_followup`, fresh-session verifier turns with `work_dir`, and non-OC/AGY host-key attribution across cross-host resume and escalation/reporting paths) with zero regression for legacy `execute_item_core` callers, and (2) `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py` exiting 0.
  - Observed evidence:
    1. `python3 -m pytest tests/test_runner_queue_binding.py tests/test_runner_fallback_bindings.py tests/test_runner_shared.py` (exit 0):
       ```text
       NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       175 passed in 6.33s
       ```
    2. `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py` (exit 0):
       ```text
       Success: no issues found in 3 source files
       ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `72zaw-gop28` R-06. Paste actual runner output from `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_hostdedup_third_host.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_stop_triggers_e2e.py tests/test_runner_resume_clears_stop.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_backlog_close_behavior.py tests/test_host_sandbox_profile.py` proving OpenCode and Antigravity preserve argv, parser, late-bound monkeypatch, lifecycle, retry, stop, review, audit, integration, sandbox-probe, and host-identity behavior after adopting `HostQueueBinding` and `run_queue_core`.
  - Observed evidence:
    `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_hostdedup_third_host.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_stop_triggers_e2e.py tests/test_runner_resume_clears_stop.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_backlog_close_behavior.py tests/test_host_sandbox_profile.py` (exit 0):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    402 passed, 1 skipped in 26.22s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `72zaw-gop28` R-06. Paste actual runner output from (1) `python3 -m pytest tests/test_runner_queue_binding.py` showing the fresh-subprocess `sys.meta_path` import-independence test (importing and driving `runner_shared.run_queue_core` with both `agent_workflows.runners.oc` and `agent_workflows.runners.agy` blocked) and all third-host binding/delegation/attribution tests passing, (2) full-suite `python3 -m pytest` passing, and (3) `aw sanitize --agent` returning clean (exit 0).
  - Observed evidence:
    1. `python3 -m pytest tests/test_runner_queue_binding.py` (exit 0):
       ```text
       ....................                                                     [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       20 passed in 3.97s
       ```
    2. Full test suite via `aw suite` (running `python3 -m pytest`, exit 0):
       ```text
       NOTE: 9268 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
           3.40s  tests/test_notify_cli.py::test_listen_lifecycle_and_answering
       3927 passed, 1 skipped, 11 warnings in 79.72s (0:01:19)
       ```
    3. `aw sanitize --agent` (exit 0):
       ```text
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11364,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The shared queue seam (`HostQueueBinding`, `run_queue_core`, removal of binary `OC`/`AGY` traps in `runner_shared.py`), OpenCode/Antigravity adoption, and behavioral third-host coverage form one bounded refactor required to land together per `OQ-01`.

Execute only after human approval and after `34qek-kuy17`, `12cip-got28`, and `15ceh-vom86` reach `executed` (`item_dependencies: executed:34qek-kuy17, executed:12cip-got28, executed:15ceh-vom86`, which transitively gates on `state:spec:approved:72zaw-gop28` per `12vif-had28` `OQ-03` and ensures `agent_workflows/runners/{oc,agy}.py` and shared parity helpers exist before refactoring; all tests run offline with no live Kiro calls). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/91nus-hir44.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`): `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `tests/test_runner_queue_binding.py`, and `.aw/records/plans/pending/20261204-kirorunner-02-91nus-hir44-extract-the-host-neutral-queue-driver-adapter-seam.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test, type-check, and sanitize check claimed in `V-02`..`V-04`; never claim success you did not run. Commit only scoped changes with `aw commit 91nus-hir44 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 91nus-hir44 --actor <agent/model> --message <summary> --apply` after every validation item passes.

---
id: 17tux-bos32
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/17tux-bos32.jsonl; use `aw show 17tux-bos32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement the Codex queue driver, prompt driver, and lane containment

## Goal

Implement `agent_workflows/runners/codex.py` on the shared `runner_shared.HostQueueBinding` seam with full queue, ad-hoc prompt, containment, session-isolation, and 64 KiB prompt-bounding parity with `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`, and wire Codex capability probes into `agent_workflows/host_sandbox_profile.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Create `agent_workflows/runners/codex.py` with local `CODEX_HOST_LABELS`, full subcommand/flag parity (`start`, `resume`, `status`, `report`, `stop`, `integrate`, `audit`), profile launch-pair resolution, and `runner_shared.HostQueueBinding` delegation.
  - Depends on: none
  - Expected outcome: `agent_workflows/runners/codex.py` defines `CODEX_HOST_LABELS` locally (`id="codex_runipd"`, `command="aw codex run"`, `review_command="aw codex review"`, `argv_tokens=("codex",)`, `argv_subcommands=("run", "runipd")`, `product="Codex"`, `report_title="# Codex IPD Driver Execution Report:"`, `shell_tool="command_execution"`, `emits_launch_identity=True`, `full_auto_actor="aw codex run --full-auto"`) so `tests/test_hostdedup_third_host.py` stays green until child `44zay-yeh26` promotes it to `runner_shared.py`. It exposes `build_parser`, `build_prompt_parser`, `initialize_run`, `execute_item`, `run_queue`, `extract_profile_clause`, `resolve_launch_profile`, `resolve_launch_pair`, `launch_profile_record`, `render_launch_identity`, `print_launch_identity`, `driver_begin`, `driver_finalize` (both using `runner_shared.pinned_module_argv`, avoiding the `24vek-ved63` `aw_argv` bug), `handle_integrate_command`, `handle_audit_command`, `handle_stop_command`, `install_stop_triggers`, `reconcile_interrupted`, `requeue_interrupted`, `retry_deferred_integrations`, `route_recovery_turn`, `main`, and `main_prompt`.
  - Execution state: pending
- [ ] E-02 Implement `run_codex_turn` and `render_codex_event` in `agent_workflows/runners/codex.py` with 64 KiB argv prompt bounding, live streaming, model observation, and fail-closed terminal classification.
  - Depends on: E-01
  - Expected outcome: `run_codex_turn` routes prompts through `runner_shared.bound_prompt_for_argv` and cleans up materialized files in `finally:` via `runner_shared.cleanup_materialized_prompt`, builds argv via `host_capability_registry.build_codex_exec_argv` with `shell=False` and `cwd=work_dir`, streams JSONL through `render_codex_event` feeding `StallWatchdog`, `lane_containment.MissingInputObserver`, and `lane_containment.HostTruncationObserver`, records `thread_id` and token usage, implements `observe_host_model` and `classify_model_unavailable` parity with `oc.py`, classifies turn completion via `host_capability_registry.classify_codex_jsonl_stream`, and returns the canonical 4-tuple `(returncode, session_id, log_path, argv)`.
  - Execution state: pending
- [ ] E-03 Implement Codex lane containment, verifier session isolation, secret redaction, and `aw codex prompt` Turn-2 audit parity in `agent_workflows/runners/codex.py`.
  - Depends on: E-02
  - Expected outcome: Executor turns default to `-s workspace-write` with `-c approval_policy="never"`, verifier and read-only turns default to `-s read-only`, and `--dangerously-bypass-approvals-and-sandbox` (`--dangerous`) is opt-in only and never default. Repeatable `--add-dir` paths are validated and forwarded (refused when incompatible with hardened OS `execution_profile`). Hardened OS `execution_profile` (`select_execution_profile`, `build_sandbox_plan`, `enter_sandbox`) fails closed when unavailable. `codex_session_worktrees[thread_id]` refuses cross-worktree resume before launch, and `spawn_verifier` always launches a fresh session with explicit `cwd=work_dir`. `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN` are redacted across logs, stderr, state, and durable evidence via `RedactionPolicy` and `redact_worker_output`. `main_prompt` delegates to `runner_shared.run_adhoc_prompt_turn` with full `--audit`/`--verify` and `--audit-only`/`--verify-only` parity.
  - Execution state: pending
- [ ] E-04 Wire `codex` and `codex_runipd` into `agent_workflows/host_sandbox_profile.py` capability probes.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/host_sandbox_profile.py` normalizes `"codex_runipd"` to `"codex"` in `_canonical_capability_host`, invokes `agent_workflows.runners.codex.run_codex_turn` in `_capture_turn_argv`, updates `_probe_session_resume` to accept Codex's `exec resume ... <sentinel>` argv shape, updates `_probe_host_stream_argv` to accept Codex's single-flag `--json` stream contract, and wires `_probe_host_event_renderer` to probe `agent_workflows.runners.codex.render_codex_event` on canonical Codex `item.completed` `command_execution` vs non-tool events without regressing `opencode`, `antigravity`, or `kiro`.
  - Execution state: pending
- [ ] E-05 Add offline behavioral end-to-end tests in `tests/test_codex_runipd.py` and probe tests in `tests/test_host_sandbox_profile.py`.
  - Depends on: E-03, E-04
  - Expected outcome: Behavioral tests (driving `tests/fake_codex_cli.py`, zero AST/source-text pins, zero live API calls) verify: (1) two-lane isolated queue execution with fresh per-lane sessions, fresh-session verification, retries, recovery, `driver_begin` and `driver_finalize`, and lane integration; (2) fail-closed handling of `turn.failed`, exit-0 top-level `error`, nonzero exit, stall timeout, malformed JSONL, and missing `turn.completed`; (3) >200 KiB prompt bounding (`<= 64 KiB` per argv element and cleanup in `finally:`); (4) cross-worktree resume refusal, no default `--dangerously-bypass-approvals-and-sandbox`, `--add-dir` validation and hardened-sandbox refusal, secret redaction, and `aw codex prompt --audit`/`--verify-only`; and (5) `host_sandbox_profile.detect_host_capabilities("codex")` returning `supports_session_resume=True` and `emits_structured_tool_events=True`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` provides `HostLabels`, `HostQueueBinding`, `FollowupTurnRequest`, `execute_item_core`, `run_queue_core`, `run_adhoc_prompt_turn`, `pinned_module_argv`, `bound_prompt_for_argv`, and `cleanup_materialized_prompt`.
- Backlog item `24vek-ved63` recorded that `agent_workflows/runners/kiro.py::driver_begin` passed nonexistent `runner_shared.aw_argv` instead of `runner_shared.pinned_module_argv`; `codex.py` must use `runner_shared.pinned_module_argv` and cover both `driver_begin` and `driver_finalize` with behavioral tests.
- `agent_workflows/runners/oc.py` supports `as <profile>` (`extract_profile_clause`, `resolve_launch_pair`, `render_launch_identity`) and `classify_model_unavailable`; `agent_workflows/runners/agy.py` uses `validate_default=True` and `--effort`. `codex.py` combines both sets of capabilities for 100% parity.
- `tests/test_hostdedup_third_host.py` asserts exact host count on `runner_shared.py`, so `CODEX_HOST_LABELS` stays local in `agent_workflows/runners/codex.py` until child `44zay-yeh26` promotes it alongside analytics, viewer, and dashboard registration.

## Findings

`agent_workflows/host_sandbox_profile.py::_probe_session_resume` currently expects a two-token flag-plus-value pattern (`--session <id>`, `--conversation <id>`, `--resume-id <id>`), and `_probe_host_stream_argv` expects a two-token flag-plus-value pair (`--format json`, `--output-format stream-json`). Codex CLI instead uses the subcommand `exec resume ... <id>` and the single boolean flag `--json`. Updating both probe functions cleanly in `host_sandbox_profile.py` lets `detect_host_capabilities("codex")` prove both capabilities by executed observation without altering `opencode`, `antigravity`, or `kiro`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    BIND["runners/codex.py (CODEX_HOST_LABELS + HostQueueBinding)"] --> RQ["runner_shared.py (run_queue_core / execute_item_core / run_adhoc_prompt_turn)"]
    RQ --> TURN["run_codex_turn (bound_prompt_for_argv + build_codex_exec_argv + cwd=work_dir)"]
    TURN --> STREAM["render_codex_event + classify_codex_jsonl_stream"]
    STREAM -->|ok=False / stall / error| FAIL["Preserve recoverable lane; refuse finalize"]
    STREAM -->|ok=True| VER["spawn_verifier (fresh session, -s read-only, cwd=work_dir) -> redact & integrate"]
    TURN --> HSP["host_sandbox_profile.py (_capture_turn_argv + resume/stream/renderer probes)"]
```

1. **In `agent_workflows/runners/codex.py` (E-01, E-02, E-03):**
   - Implement the complete queue and prompt driver on `HostQueueBinding` with local `CODEX_HOST_LABELS`, `as <profile>` launch-pair resolution, `driver_begin`/`driver_finalize` using `pinned_module_argv`, 64 KiB argv prompt bounding, fail-closed JSONL streaming and terminal classification, model observation and unavailable classification, default workspace/read-only sandboxing, hardened `execution_profile` enforcement, cross-worktree resume refusal, secret redaction, and Turn-2 prompt audit.
2. **In `agent_workflows/host_sandbox_profile.py` (E-04):**
   - Wire `"codex"` / `"codex_runipd"` into `_canonical_capability_host`, `_capture_turn_argv`, `_probe_session_resume`, `_probe_host_stream_argv`, and `_probe_host_event_renderer`.
3. **In `tests/test_codex_runipd.py` and `tests/test_host_sandbox_profile.py` (E-05):**
   - Add offline end-to-end behavioral queue, prompt, containment, prompt-bounding, and capability-probe tests driving `tests/fake_codex_cli.py`.

## Deferred / out of scope (with reason)

- Registering `codex` in `runner_profiles.py`, `run_dispatch.py`, `cli.py`, and `completion.py` belongs to children `14yif-qoj11` and `42kuw-rib95`.
  - Carrier: 14yif-qoj11
- Promoting `CODEX_HOST_LABELS` into `runner_shared.py` and updating `tests/test_hostdedup_third_host.py` belongs to child `44zay-yeh26`.
  - Carrier: 44zay-yeh26

## Scope check

- Over-scope: no changes to `runner_shared.py`, `runner_profiles.py`, `cli.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 4 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_runipd.py tests/test_host_sandbox_profile.py tests/test_codex_capability_probes.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py`
- `python3 -m mypy agent_workflows/runners/codex.py agent_workflows/host_sandbox_profile.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: What default verification and sandbox posture should `runners/codex.py` use?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Use `validate_default=True` (matching `agy` and `kiro` fail-closed verification, overridable via `--no-verify` / `--no-validate` or profile `validate`), default executor turns to `-s workspace-write` with `-c approval_policy="never"`, default verifier and read-only turns to `-s read-only`, and keep `--dangerously-bypass-approvals-and-sandbox` strictly opt-in.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py tests/test_hostdedup_third_host.py` output confirming `agent_workflows.runners.codex` exposes all parity subcommands and callables on `HostQueueBinding`, calls `driver_begin` and `driver_finalize` successfully with `runner_shared.pinned_module_argv`, resolves `as <profile>` launch pairs, and leaves `tests/test_hostdedup_third_host.py` green.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py` output confirming `run_codex_turn` keeps every argv element `<= 64 KiB` on a >200 KiB prompt and removes the materialized prompt file in `finally:`, streams tool/text/usage events through `render_codex_event`, observes host models, classifies unavailable-model errors, and refuses item finalization across `turn.failed`, exit-0 `error`, nonzero exit, stall timeout, malformed JSONL, and missing `turn.completed`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py` output confirming default `-s workspace-write` / `-s read-only` sandboxing (no default `--dangerously-bypass-approvals-and-sandbox`), repeatable `--add-dir` validation and hardened-sandbox refusal, cross-worktree resume refusal, fresh-session verifier enforcement, `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN` redaction across logs/state/events, and `aw codex prompt --audit` / `--verify-only` Turn-2 execution.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest tests/test_host_sandbox_profile.py` output confirming `detect_host_capabilities("codex")` and `detect_host_capabilities("codex_runipd")` report `supports_session_resume=True` and `emits_structured_tool_events=True` via executed probes without regressing `opencode`, `antigravity`, or `kiro`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_runipd.py tests/test_host_sandbox_profile.py tests/test_codex_capability_probes.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/runners/codex.py agent_workflows/host_sandbox_profile.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The Codex queue driver, prompt driver, lane containment boundary, and `host_sandbox_profile` probes form one cohesive execution layer.

Execute only after human approval and after child `74pig-kuh18` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/17tux-bos32.jsonl`): `agent_workflows/runners/codex.py`, `agent_workflows/host_sandbox_profile.py`, `tests/test_codex_runipd.py`, `tests/test_host_sandbox_profile.py`, and `.aw/records/plans/pending/20261208-codexrunner-02-17tux-bos32-implement-the-codex-queue-driver-prompt-driver-and-lane-cont.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-05`. Commit only scoped changes with `aw commit 17tux-bos32 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 17tux-bos32 --actor <agent/model> --message <summary> --apply` after every validation item passes.

---
id: 17tux-bos32
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/17tux-bos32.jsonl; use `aw show 17tux-bos32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement the Codex queue driver, prompt driver, and lane containment

## Goal

Implement the OpenAI Codex command-line interface (CLI) queue and prompt driver in `agent_workflows/runners/codex.py` on the shared `agent_workflows/runner_shared.py::HostQueueBinding` seam. Deliver queue, ad-hoc prompt, containment, session-isolation, and 64 KiB argument-vector (`argv`) prompt-bounding parity with `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`, and wire Codex capability probes into `agent_workflows/host_sandbox_profile.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Create `agent_workflows/runners/codex.py` with local `CODEX_HOST_LABELS`, full subcommand and flag parity (`start`, `resume`, `status`, `report`, `stop`, `integrate`, `audit`), profile launch-pair resolution, and `agent_workflows/runner_shared.py::HostQueueBinding` delegation.
  - Depends on: none
  - Expected outcome: `agent_workflows/runners/codex.py` defines `CODEX_HOST_LABELS` locally with all 11 required `agent_workflows/runner_shared.py::HostLabels` fields (`id="codex_runipd"`, `command="aw codex run"`, `review_command="aw codex review"`, `argv_tokens=("codex",)`, `argv_subcommands=("run", "runipd")`, `product="Codex"`, `report_title="# Codex IPD Driver Execution Report:"`, `shell_tool="command_execution"`, `emits_launch_identity=True`, `full_auto_actor="aw codex run --full-auto"`, and `dependency_block_recovery` pointing to `aw codex runipd resume --repo <repo> --retry-incomplete <run-id>`) so `tests/test_hostdedup_third_host.py` and `tests/test_runner_queue_binding.py` stay green until child `44zay-yeh26` promotes it to `agent_workflows/runner_shared.py`. It exposes `build_parser` (including `runner_shared.add_add_dir_flag`), `build_prompt_parser`, `initialize_run`, `execute_item`, `run_queue`, `extract_profile_clause`, `resolve_launch_profile`, `resolve_launch_pair`, `launch_profile_record`, `render_launch_identity`, `print_launch_identity`, `driver_begin`, `driver_finalize` (both passing `runner_shared.pinned_module_argv`, avoiding the `24vek-ved63` `aw_argv` bug), `handle_integrate_command`, `handle_audit_command`, `handle_stop_command`, `install_stop_triggers`, `reconcile_interrupted`, `requeue_interrupted`, `retry_deferred_integrations`, `route_recovery_turn`, `main`, and `main_prompt`. When `"codex"` is present in `agent_workflows/runner_profiles.py::RUNNER_REGISTRY`, `resolve_launch_profile` and `resolve_launch_pair` delegate to a single `runner_profiles.load()` + `runner_profiles.resolve(cfg, runner="codex", ...)` pass (matching `agent_workflows/runners/oc.py::resolve_launch_pair`); before child `14yif-qoj11` registers `"codex"`, bare CLI runs resolve explicit flags (`--model`, `--effort`, `--validate`/`--no-validate`/`--no-verify`) into `runner_profiles.ResolvedLaunch` with `validate_default=True` while named `--profile` or `--verify-with` requests fail closed with `DriverError`.
  - Execution state: pending
- [ ] E-02 Implement `run_codex_turn`, `render_codex_event`, `observe_host_model`, and `classify_model_unavailable` in `agent_workflows/runners/codex.py` with 64 KiB `argv` prompt bounding, live JSON Lines (JSONL) streaming, and fail-closed terminal classification.
  - Depends on: E-01
  - Expected outcome: `run_codex_turn` resolves the executable from `options.get("codex_executable") or options.get("codex") or "codex"`, bounds prompts through `agent_workflows/runner_shared.py::bound_prompt_for_argv`, and removes materialized prompt files in `finally:` via `agent_workflows/runner_shared.py::cleanup_materialized_prompt`. It builds `argv` via `agent_workflows/host_capability_registry.py::build_codex_exec_argv` with `shell=False` and `cwd=work_dir` (preserving user `HOME`/`CODEX_HOME` for Codex auth while isolating `AW_CONFIG_DIR` and `AW_HOME` via `runner_shared.prepare_agent_user_config` and `runner_shared.prepare_agent_aw_home`, scrubbing driver restart variables via `runner_shared.scrub_driver_restart_env`, and exporting commit-trailer environment variables via `agent_workflows/git_commit_helper.py::export_agent_child_env`). It streams JSONL lines through `render_codex_event` (accepting `(line, pal, ...)`), feeding `runner_shared.StallWatchdog`, `agent_workflows/lane_containment.py::MissingInputObserver`, and `agent_workflows/lane_containment.py::HostTruncationObserver`, and extracts Codex `thread_id` directly from `thread.started` records (both live for `StallTimeout` recovery and via `classify_codex_jsonl_stream`, without relying on `runner_shared.extract_session_id` which omits `"thread_id"`). `observe_host_model` provides bounded, never-raising observation from captured turn stream metadata without spawning live host subprocesses in tests (matching `agent_workflows/runners/agy.py::observe_host_model`). `classify_model_unavailable` inspects Codex `turn.failed`, top-level `error`, and bounded plain-text error lines directly (without depending on `83rev-fig13`'s future `render_stream.py` edits) and returns `(False, "")` once substantive work (`command_execution`/`file_change` or `turn.completed`) occurred. `run_codex_turn` classifies completion fail-closed via `agent_workflows/host_capability_registry.py::classify_codex_jsonl_stream` and returns the canonical 4-tuple `(returncode, session_id, log_path, argv)`.
  - Execution state: pending
- [ ] E-03 Implement Codex lane containment, verifier session isolation, secret redaction, and `aw codex prompt` Turn-2 audit parity in `agent_workflows/runners/codex.py`.
  - Depends on: E-02
  - Expected outcome: Executor turns default to `-s workspace-write` with `-c approval_policy="never"`, verifier and read-only turns default to `-s read-only` with `-c approval_policy="never"`, and `--dangerously-bypass-approvals-and-sandbox` (`--dangerous`) is opt-in only and never default. Repeatable `--add-dir` paths are validated via `agent_workflows/runner_shared.py::normalize_add_dirs` and forwarded (refused with `SandboxProfileError` when combined with hardened OS `execution_profile`). Hardened OS `execution_profile` (`select_execution_profile`, `build_sandbox_plan`, `enter_sandbox`) fails closed when unavailable, when `work_dir` is unset, on clean-delta control roots, or when combined with `--add-dir` or `--dangerous`. `codex_session_worktrees[thread_id]` refuses cross-worktree resume before launch, and the `HostQueueBinding.spawn_verifier` callback (`_spawn_verifier`) always launches a fresh session with explicit `cwd=work_dir` and `-s read-only`. `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN` are redacted across logs, stderr, state, and durable evidence via `agent_workflows/run_ledger_store.py::RedactionPolicy` and `agent_workflows/host_runner.py::redact_worker_output`. `main_prompt` validates inputs with `runner_shared.validate_adhoc_prompt_options`, refuses bare `--continue` fail-closed (requiring explicit `--session <thread_id>`), and delegates to `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` with full `--audit`/`--verify` and `--audit-only`/`--verify-only` parity.
  - Execution state: pending
- [ ] E-04 Wire `codex` and `codex_runipd` into `agent_workflows/host_sandbox_profile.py` capability probes.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/host_sandbox_profile.py::_canonical_capability_host` normalizes `"codex_runipd"` to `"codex"`. `_capture_turn_argv` invokes `agent_workflows/runners/codex.py::run_codex_turn` inside a temporary probe repo whose `state` includes `"codex_session_worktrees": {sentinel: str(repo.resolve())}` and `"options": {..., "codex_executable": str(dummy_exe)}` (using a function-local import). `_probe_session_resume` verifies consecutive `"exec"` and `"resume"` tokens followed by the positional `sentinel` in Codex's captured `argv`. `_probe_host_stream_argv` verifies `"exec"` and `"--json"` in Codex's captured `argv`. `_probe_host_event_renderer` probes `agent_workflows/runners/codex.py::render_codex_event` on a canonical Codex `item.completed` `command_execution` JSON event (requiring rendered output containing `"command_execution"`) versus a well-formed non-tool event (such as `thread.started`, requiring `None`). All existing `opencode`, `antigravity`, and `kiro` probe behavior stays unchanged.
  - Execution state: pending
- [ ] E-05 Add offline behavioral end-to-end tests in `tests/test_codex_runipd.py` and probe tests in `tests/test_host_sandbox_profile.py`.
  - Depends on: E-03, E-04
  - Expected outcome: Offline behavioral tests (driving `tests/fake_codex_cli.py`, zero AST/source-text pins, zero live API calls) verify: (1) two-lane isolated queue execution with fresh per-lane sessions, fresh-session verification, retries, recovery, `driver_begin` and `driver_finalize`, lane integration, bare CLI `initialize_run`, and `as <profile>` / `--verify-with` launch-pair resolution (using a test-scoped temporary `"codex"` registration in `runner_profiles.RUNNER_REGISTRY` restored in `finally:`); (2) fail-closed handling of `turn.failed`, exit-0 top-level `error`, nonzero exit, stall timeout (preserving `thread_id`), malformed JSONL, missing `turn.completed`, `observe_host_model`, and `classify_model_unavailable`; (3) >200 KiB prompt bounding (`<= 64 KiB` per `argv` element and cleanup in `finally:`); (4) cross-worktree resume refusal, no default `--dangerously-bypass-approvals-and-sandbox`, `--add-dir` validation and hardened-sandbox refusal (including `--dangerous` refusal under hardened profile), secret redaction of runtime-constructed `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN`, bare `--continue` refusal on `main_prompt`, and `aw codex prompt --audit`/`--verify-only`; and (5) `agent_workflows/host_sandbox_profile.py::detect_host_capabilities("codex")` and `detect_host_capabilities("codex_runipd")` returning `supports_session_resume=True` and `emits_structured_tool_events=True`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` provides `HostLabels` (11 required fields with no defaults, including `dependency_block_recovery`), `HostQueueBinding`, `FollowupTurnRequest`, `execute_item_core`, `run_queue_core`, `run_adhoc_prompt_turn`, `pinned_module_argv`, `bound_prompt_for_argv`, `cleanup_materialized_prompt`, `add_add_dir_flag`, `normalize_add_dirs`, `prepare_agent_user_config`, `prepare_agent_aw_home`, and `scrub_driver_restart_env`. `runner_shared.extract_session_id` reads only `("sessionID", "sessionId", "session_id", "conversation_id")` and omits `"thread_id"`, so Codex extracts `thread_id` directly from Codex JSONL streams.
- Backlog item `24vek-ved63` recorded that `agent_workflows/runners/kiro.py::driver_begin` previously passed nonexistent `runner_shared.aw_argv` instead of `runner_shared.pinned_module_argv`; `agent_workflows/runners/codex.py` must pass `runner_shared.pinned_module_argv` and cover both `driver_begin` and `driver_finalize` with behavioral tests.
- `agent_workflows/runners/oc.py` supports `as <profile>` (`extract_profile_clause`, `resolve_launch_pair`, `render_launch_identity`) and `classify_model_unavailable`; `agent_workflows/runners/agy.py` uses `validate_default=True`, `--effort`, and stream-backed `observe_host_model`. Because `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` registers `"codex"` only in child `14yif-qoj11` (Order 03), `resolve_launch_profile` and `resolve_launch_pair` delegate to `runner_profiles.resolve` whenever `"codex"` is registered and support bare CLI launches with `validate_default=True` beforehand.
- `tests/test_hostdedup_third_host.py` requires every `HostLabels` instance in `agent_workflows/runner_shared.py` to be wired into `host_runner_map`, `run_analytics_sources`, `run_viewer`, and `run_dashboard` (and pins `"codex"` as unregistered until child `44zay-yeh26`), and `tests/test_runner_queue_binding.py::_registered_third_host` asserts `len(discovered) == 3`. Keeping `CODEX_HOST_LABELS` local in `agent_workflows/runners/codex.py` keeps both test suites green until child `44zay-yeh26` promotes it.

## Findings

`agent_workflows/host_sandbox_profile.py::_probe_session_resume` currently expects a two-token flag-plus-value pattern (`--session <id>`, `--conversation <id>`, `--resume-id <id>`), and `_probe_host_stream_argv` expects a two-token flag-plus-value pair (`--format json`, `--output-format stream-json`). Codex CLI instead uses the subcommand `exec resume ... <id>` and the single boolean flag `--json`, and `_capture_turn_argv` must seed `codex_session_worktrees` and `codex_executable` in the probe state so `run_codex_turn` reaches the `Popen` interception seam without touching `PATH`. Updating those probe functions in `agent_workflows/host_sandbox_profile.py` lets `detect_host_capabilities("codex")` prove both capabilities by executed observation without altering `opencode`, `antigravity`, or `kiro`. In addition, gating `runner_profiles.resolve(..., runner="codex")` on `"codex" in runner_profiles.RUNNER_REGISTRY` keeps bare CLI launches working before child `14yif-qoj11` lands while delegating directly to `runner_profiles` once registered.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    BIND["runners/codex.py (CODEX_HOST_LABELS + HostQueueBinding)"] --> RQ["runner_shared.py (run_queue_core / execute_item_core / run_adhoc_prompt_turn)"]
    RQ --> TURN["run_codex_turn (bound_prompt_for_argv + build_codex_exec_argv + cwd=work_dir)"]
    TURN --> STREAM["render_codex_event + classify_codex_jsonl_stream"]
    STREAM -->|ok=False / stall / error| FAIL["Preserve recoverable lane; refuse finalize"]
    STREAM -->|ok=True| VER["_spawn_verifier (fresh session, -s read-only, cwd=work_dir) -> redact & integrate"]
    TURN --> HSP["host_sandbox_profile.py (_capture_turn_argv + resume/stream/renderer probes)"]
```

1. **In `agent_workflows/runners/codex.py` (E-01, E-02, E-03):**
   - Implement the queue and prompt driver on `HostQueueBinding` with local 11-field `CODEX_HOST_LABELS`, `as <profile>` launch-pair resolution (delegating to `runner_profiles` when `"codex"` is registered and supporting bare CLI defaults beforehand), `driver_begin`/`driver_finalize` using `runner_shared.pinned_module_argv`, 64 KiB `argv` prompt bounding, fail-closed JSONL streaming and terminal classification, direct `thread_id` extraction, stream-backed `observe_host_model`, Codex-aware `classify_model_unavailable`, default workspace/read-only sandboxing, hardened `execution_profile` enforcement (refusing `--add-dir` and `--dangerous`), cross-worktree resume refusal, secret redaction via `RedactionPolicy` and `host_runner.redact_worker_output`, and Turn-2 prompt audit.
2. **In `agent_workflows/host_sandbox_profile.py` (E-04):**
   - Wire `"codex"` and `"codex_runipd"` into `_canonical_capability_host`, `_capture_turn_argv` (with `codex_session_worktrees` and `codex_executable` probe fixtures), `_probe_session_resume`, `_probe_host_stream_argv`, and `_probe_host_event_renderer`.
3. **In `tests/test_codex_runipd.py` and `tests/test_host_sandbox_profile.py` (E-05):**
   - Add offline end-to-end behavioral queue, prompt, containment, prompt-bounding, and capability-probe tests driving `tests/fake_codex_cli.py`.

## Deferred / out of scope (with reason)

- Registering `codex` in `agent_workflows/runner_profiles.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/cli.py`, and `agent_workflows/completion.py` belongs to children `14yif-qoj11` and `42kuw-rib95`.
  - Carrier: 14yif-qoj11
- Promoting `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` and updating `tests/test_hostdedup_third_host.py` belongs to child `44zay-yeh26`.
  - Carrier: 44zay-yeh26

## Scope check

- Over-scope: no changes to `agent_workflows/runner_shared.py`, `agent_workflows/runner_profiles.py`, `agent_workflows/cli.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 4 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_runipd.py tests/test_host_sandbox_profile.py tests/test_codex_capability_probes.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py`
- `python3 -m mypy agent_workflows/runners/codex.py agent_workflows/host_sandbox_profile.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. Documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: What default verification and sandbox posture should `agent_workflows/runners/codex.py` use?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Use `validate_default=True` (matching `agy` and `kiro` fail-closed verification, overridable via `--no-verify` / `--no-validate` or profile `validate`), default executor turns to `-s workspace-write` with `-c approval_policy="never"`, default verifier and read-only turns to `-s read-only` with `-c approval_policy="never"`, and keep `--dangerously-bypass-approvals-and-sandbox` strictly opt-in.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py` output confirming `agent_workflows/runners/codex.py` defines all 11 required `CODEX_HOST_LABELS` fields, exposes all parity subcommands and callables on `HostQueueBinding`, executes `driver_begin` and `driver_finalize` with `runner_shared.pinned_module_argv`, handles bare CLI launches before `14yif-qoj11` and resolves `as <profile>` / `--verify-with` launch pairs under a test-scoped `RUNNER_REGISTRY` entry, and leaves `tests/test_runner_queue_binding.py` and `tests/test_hostdedup_third_host.py` green.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py` output confirming `run_codex_turn` keeps every `argv` element `<= 64 KiB` on a >200 KiB prompt and removes the materialized prompt file in `finally:`, streams tool/text/usage events through `render_codex_event`, extracts `thread_id` (including on `StallTimeout`), observes host models via `observe_host_model`, classifies unavailable-model errors via `classify_model_unavailable` (returning `(False, "")` after substantive work), and refuses item finalization across `turn.failed`, exit-0 `error`, nonzero exit, stall timeout, malformed JSONL, and missing `turn.completed`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_runipd.py` output confirming default `-s workspace-write` / `-s read-only` sandboxing with `-c approval_policy="never"` (no default `--dangerously-bypass-approvals-and-sandbox`), repeatable `--add-dir` validation and hardened-sandbox refusal (including refusal of `--dangerous` under hardened profile), cross-worktree resume refusal, fresh-session verifier enforcement via `_spawn_verifier`, `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN` redaction across logs/stderr/state/events, bare `--continue` refusal on `main_prompt`, and `aw codex prompt --audit` / `--verify-only` Turn-2 execution.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `python3 -m pytest tests/test_host_sandbox_profile.py` output confirming `detect_host_capabilities("codex")` and `detect_host_capabilities("codex_runipd")` report `supports_session_resume=True` and `emits_structured_tool_events=True` via executed `_capture_turn_argv`, `_probe_session_resume`, `_probe_host_stream_argv`, and `_probe_host_event_renderer` probes without regressing `opencode`, `antigravity`, or `kiro`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_runipd.py tests/test_host_sandbox_profile.py tests/test_codex_capability_probes.py tests/test_runner_queue_binding.py tests/test_hostdedup_third_host.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/runners/codex.py agent_workflows/host_sandbox_profile.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The Codex queue driver, prompt driver, lane containment boundary, and `agent_workflows/host_sandbox_profile.py` probes form one cohesive execution layer.

Execute only after human approval and after child `74pig-kuh18` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/17tux-bos32.jsonl`): `agent_workflows/runners/codex.py`, `agent_workflows/host_sandbox_profile.py`, `tests/test_codex_runipd.py`, `tests/test_host_sandbox_profile.py`, and `.aw/records/plans/pending/20261208-codexrunner-02-17tux-bos32-implement-the-codex-queue-driver-prompt-driver-and-lane-cont.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-05`. Commit only scoped changes with `aw commit 17tux-bos32 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 17tux-bos32 --actor <agent/model> --message <summary> --apply` after every validation item passes.

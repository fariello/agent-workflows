---
id: 72zaw-gop28
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/72zaw-gop28.jsonl; use `aw show 72zaw-gop28`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Kiro CLI V3 runner host

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Scope

This specification defines `aw kiro run`, a Kiro command-line interface (CLI) version 3 (V3)-only queue runner for `agent-workflows`. It extends the existing runner lifecycle with a capability-gated Kiro host, a shared host-neutral queue-driver seam, isolated git worktree lanes, structured JSON Lines event handling, explicit permission and sandbox containment, and consistent operator and observability integration.

Neighboring specifications retain ownership of their contracts: spec `76hik-sih74` (`aw <host> run - deterministic run-and-verify with enforced cross-item dependencies`) owns the shared queue, lifecycle, dependency, verification, and integration-lock rules; spec `50wuq-buw14` (`Worker lane containment: one authoritative signal per instruction`) owns the accident-prevention threat model, prompt signal purity, missing-input repair, and lane-retention rules. This specification does not amend `76hik-sih74` or `50wuq-buw14`.

## 1. Problem and motivation

The repository currently declares Kiro only as an unverified adapter row and cannot execute or accurately gate Kiro queue runs:

- `agent_workflows/host_adapters.py` (`ALL_ADAPTER_HOSTS`, `HOST_SKILL_DIR`, `HOST_NONINTERACTIVE_RUNTIME`, `HOST_FEATURE_ROLE_MAP`) lists `kiro` outside `V1_HOSTS` with an unverified fallback (`kiro-cli chat --no-interactive`), and `.aw/system/workflows/conformance/tools/host_matrix.json` (`hosts.kiro.command_template`) passes an undocumented `--dir {target_repo}` flag that the observed local `kiro-cli 2.21.0` help does not support (research `52vef-hed48` R-03, R-04).
- `agent_workflows/host_capability_registry.py` (`detect_host_version`, `load_host_matrix`) omits `"kiro"`, `scaffold_probe_fixture` isolates `HOME` and XDG directories but not `KIRO_HOME`, `run_isolated_probe` invokes a shell string without a bounded timeout, and `evaluate_negative_probe` falls back to synthetic pass strings when no runner executes.
- `agent_workflows/host_sandbox_profile.py` (`ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE]`) checks only `supports_fresh_verifier_session`, causing `aw host capabilities kiro` on Linux to report `ALLOWED execute` even when `supports_session_resume` and `emits_structured_tool_events` are `NO` and the local binary is Kiro CLI `2.21.0`.
- `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` (relocated from `oc_runipd.py` and `agy_runipd.py` by prerequisite Set `runnerspkg`, `12cip-got28`) duplicate queue orchestration (`run_queue`) and hardcode two-host binary branches (`oc` vs `agy`). As verified by `tests/test_hostdedup_third_host.py`, a descriptor alone cannot run queue work.
- `agent_workflows/runner_profiles.py` (`RUNNER_REGISTRY`, `ALLOWED_PROFILE_KEYS`), `agent_workflows/run_dispatch.py` (`RUNNER_ADAPTERS`), `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py` (`KNOWN_RUNNERS`), and `agent_workflows/host_cmd.py` (`DEFAULT_HOSTS`) recognize only OpenCode (`oc`) and Antigravity (`agy`).

Without a capability-gated V3 contract, a shared queue seam, and fail-closed containment, adding Kiro would either authorize unqualified V2 installations, fork queue orchestration a third time, or misattribute Kiro runs across observability and commit trails.

## 2. Terms

- **Kiro host**: the external `kiro-cli` V3 subprocess launched by `aw`.
- **Kiro runner**: the `aw kiro` queue and ad-hoc prompt driver (`agent_workflows/runners/kiro.py`, exposed via `aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, and `aw kiro profile`).
- **Lane**: the isolated git worktree allocated for one execution or review item.
- **Qualification**: an executed, disposable V3 probe that records the probe command, observed CLI version, JSON Lines stream facts, session-resume facts, permission/sandbox facts, and resulting capability status.
- **Capability evidence**: a versioned, time-to-live (TTL)-bounded `EvidenceRecord` stored and evaluated by `agent_workflows/host_capability_registry.py` (`HostCapabilityRegistry`, default TTL `DEFAULT_EVIDENCE_TTL_DAYS = 90` days unless an explicit `expiry` is recorded).
- **Argument vector (argv)**: the list of discrete command and argument strings passed directly to a subprocess with `shell=False`.
- **JSON Lines (JSONL)**: newline-delimited JSON objects emitted by `kiro-cli` under `--output-format stream-json`.

## 3. Goals and non-goals

### Goals

- Reuse the existing queue, lifecycle, dependency, worktree, integration-lock, retry, stop, review, audit, and evidence rules from spec `76hik-sih74` and spec `50wuq-buw14` through a host-neutral queue-driver binding rather than creating a parallel orchestration or run-state model.
- Gate every Kiro queue run and host capability report fail-closed on current, executed Kiro CLI V3 qualification evidence.
- Enforce per-lane session isolation, mandatory fresh-session verification, least-privilege Kiro permissions, environment-only credential handling with redaction, and fail-closed `KIRO_HOME` and sandbox containment.
- Register Kiro consistently across runner profiles, host-neutral dispatch, CLI routes, completion, host capability reporting, run observability, commit attribution, and honest user documentation.

### Non-goals

- **Kiro CLI 2.x support**: the first release supports only Kiro CLI V3 headless operation and refuses CLI 2.x installations.
- **Cloud sessions or interactive/IDE modes**: cloud-hosted Kiro sessions, interactive terminal sessions, and Kiro IDE extensions are out of scope.
- **Kiro-owned merge or subagent lane replacement**: Kiro must not own repository merges to `main`, and Kiro subagents must not replace git worktree lane isolation.
- **Unprobed `PATH` Tier-5 auto-detection**: `agent_workflows/runner_profiles.py` (`HOST_BINARIES`) must not auto-detect `kiro-cli` from `PATH` while the profile module remains pure standard library with no version probing, because doing so would collide with Kiro CLI 2.x installations on single-host machines.
- **Paid or live Kiro application programming interface (API) calls in offline suites**: automated repository test suites must run offline against a fake Kiro CLI fixture; live Kiro dispatch remains gated on a separate operator-run live V3 qualification probe (maintainer ruling on plan `12vif-had28` `OQ-03`, 2026-12-05).
- **Adversarial operating-system (OS) confinement beyond existing profiles**: per spec `50wuq-buw14` Section 0.2 and `GUIDING_PRINCIPLES.md` P15, prompt instructions and Kiro permission rules are accident-prevention guards, not defenses against a deliberately hostile same-user process.
- **Amending `76hik-sih74` or `50wuq-buw14`**: this specification introduces no new run-state schema, terminal-transition model, or second process reaper.

## 4. Required behavior

Use **must** / **must not** for mandatory requirements, **should** for recommendations, and **may** for explicitly permitted behavior.

### R-01: Admission and launch

- The Kiro runner must refuse fail-closed before creating a run directory or mutating run state whenever the Kiro host lacks a current, qualified V3 contract. Refusal conditions include: missing `kiro-cli` binary, observed CLI version below V3 (including local `2.21.0`), missing required V3 headless flags, absent/unverified/expired positive or fail-closed negative capability evidence in `HostCapabilityRegistry`, or a `preflight_host_capabilities` refusal (`RUN-HOST-CAPABILITY`).
- `aw host capabilities kiro` and `agent_workflows/host_sandbox_profile.py` (`preflight_host_capabilities`) must report unqualified or V2 Kiro as unsupported or unverified and must refuse the `execute` action class with `RUN-HOST-CAPABILITY`, without altering existing verdicts for `opencode`, `antigravity`, or `scripted`.
- Every worker and probe launch must construct an explicit list argv beginning with `["kiro-cli", "chat", "--v3", "--no-interactive", "--output-format", "stream-json"]`, pass the prompt as a single argv element, execute with `shell=False`, apply bounded turn/probe timeouts terminated through the single shared process reaper (`agent_workflows/runner_shutdown.py`, per spec `50wuq-buw14` Section 0.3), and select the lane worktree solely through the subprocess working directory (`cwd`).
- The Kiro runner and qualification probes must not pass undocumented `--dir` or `--workdir` flags (replacing the unproven `--dir {target_repo}` template in `.aw/system/workflows/conformance/tools/host_matrix.json`).
- Negative capability probes must execute against a real or fake runner and must not fabricate synthetic pass results when no runner executes.

### R-02: Structured completion

- The Kiro runner must parse Kiro JSON Lines output incrementally to record the captured session identifier, agent text, tool progress (feeding stall detection and `agent_workflows/lane_containment.py` observers), and terminal completion record.
- The Kiro runner must classify non-success outcomes distinctly and must never mark an item successful or finalize it as `executed` upon any of the following:
  - a terminal `runError` JSON Lines record (even when the subprocess exits with code `0`);
  - exit code `3` (required Model Context Protocol (MCP) server startup failure, per research `52vef-hed48` R-08);
  - exit code `4` (unavailable requested agent or mode, per research `52vef-hed48` R-08);
  - any other nonzero process exit code;
  - timeout, stall termination, or operator/signal interruption;
  - malformed terminal JSON Lines or a missing terminal completion record.
- On any non-success outcome, the Kiro runner must preserve a recoverable lane and record the failure classification in run state per spec `76hik-sih74` and spec `50wuq-buw14`.

### R-03: Session and lane isolation

- The initial execution turn in an isolated lane must start a fresh Kiro session (no `--resume-id`).
- Because Kiro sessions are directory-scoped and locked to one active process (research `52vef-hed48` R-08), the Kiro runner may pass `--resume-id` on a follow-up or retry turn only when the captured session identifier is bound to the exact same lane worktree path and host (`kiro`).
- The Kiro runner must reject cross-worktree `--resume-id` reuse fail-closed before subprocess launch and must clear inherited session identifiers from other hosts (`oc`, `agy`) when allocating or switching lanes.
- A resumed executor-side turn must launch with the lane-contained `KIRO_HOME` that created the session.
- When Kiro reports a resumed session as unavailable (`run_error` with code `session_not_found` or an unavailable-session error message), the Kiro runner must clear all stale references to that session and retry a review turn once in a fresh session using the self-contained primary review prompt, never a prompt that assumes earlier conversation; in every other case, it must fail the turn and name the unavailable session.
- Every verification turn must start a fresh Kiro session (never forwarding the executor's session identifier or any continue/resume flag) with explicit `cwd` set to the lane worktree.

### R-04: Permissions and secrets

- Because Kiro headless mode denies actions requiring interactive approval (research `52vef-hed48` R-06), the Kiro runner must supply explicit least-privilege lane-local custom-agent and tool permission policies for execution and verification turns, with verifier permissions excluding mutating repository edits.
- The Kiro runner and qualification probes must not add `--trust-all-tools` by default and must never automatically widen trust on permission refusal.
- The Kiro runner may allow Kiro subagents only as optional in-turn tools constrained by the parent agent's permission policy; subagents must never replace git worktree lane isolation.
- The Kiro runner must read credentials (including `KIRO_API_KEY`) only from process environment variables. It must not write credentials to argv, prompts, lane-local Kiro custom-agent configuration files, stream logs, run state, or durable evidence.
- All captured worker output, error snippets, probe outputs, and durable run evidence must pass through the existing redaction boundary (`agent_workflows/run_ledger_store.py::RedactionPolicy` and `agent_workflows/host_runner.py::redact_worker_output`).

### R-05: KIRO_HOME and sandboxing

- Qualification probes and isolated Kiro runs must contain `KIRO_HOME` alongside `HOME` inside the disposable probe or lane boundary so the operator's real `HOME` and global Kiro configuration are never mutated. A session-bound `KIRO_HOME` must be reused only when it resolves inside the turn's lane-scratch or run-sessions boundary and still exists on disk.
- Before selecting a per-lane `KIRO_HOME`, qualification evidence must establish that Kiro CLI V3 authenticates in that isolated environment. Any mode requiring isolated Kiro state must verify both current isolated-`KIRO_HOME` authentication evidence and required authentication environment state (`KIRO_API_KEY` or qualified isolated credentials), and must refuse fail-closed before dispatch when either is absent; it must never silently fall back to shared global Kiro session state.
- When a Kiro run requests either Kiro's `--sandbox` mode or the repository's existing hardened OS execution profile (`agent_workflows/host_sandbox_profile.py::select_execution_profile`, `build_sandbox_plan`, `enter_sandbox`) and that containment mechanism cannot activate, the Kiro runner must refuse before launch rather than silently weakening containment.
- Operators should enable the hardened OS execution profile or verified Kiro `--sandbox` whenever host OS support is available; neither is silently simulated when unavailable.

### R-06: Host parity

- The Kiro runner must reuse the shared dependency resolution, lifecycle transitions, worktree allocation, integration-lock publishing, retry, stop-level, review-sweep, audit, and reporting engine in `agent_workflows/runner_shared.py` through a host-neutral queue-driver binding rather than duplicating `run_queue` or run-state logic.
- `agent_workflows/runner_shared.py` must eliminate binary two-host (`oc`/`agy`) branches in shared dispatch and session-clearing paths and must remain driver-independent (never importing `agent_workflows/runners/kiro.py`).
- Kiro-specific driver code (`agent_workflows/runners/kiro.py`) must be limited to Kiro CLI argument parsing, Kiro launch/argv/environment/permission/sandbox setup, JSON Lines stream interpretation, session handling, queue-binding construction, ad-hoc prompt adapter wiring, and Kiro capability probe hookups.
- For runner parity with `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` (delivered by prerequisite Set `runnerspkg`, `15ceh-vom86`), `agent_workflows/runners/kiro.py` must support: (a) repeatable `--add-dir <DIR>` on `aw kiro run` and `aw kiro prompt`, translated into explicit per-directory allowlist entries in the lane-local Kiro custom-agent permission policy without enabling `--trust-all-tools` (refusing fail-closed for non-existent/non-directory paths or incompatible `--sandbox` / hardened OS `execution_profile` combinations); and (b) `aw kiro prompt` (`main_prompt`) delegating to `agent_workflows/runner_shared.py::run_adhoc_prompt_turn`, including shared Turn-2 same-session prompt audit (`--audit`/`--verify`, `--verify-only`/`--audit-only`).
- Extracting the host-neutral seam must preserve existing OpenCode (`oc`) and Antigravity (`agy`) behavior, defaults, and test contracts without regression.

### R-07: Operator integration

- The CLI must expose `aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, and `aw kiro profile` using pre-parse list-argv forwarding matching `aw oc` and `aw agy`, plus host-neutral dispatch via `aw run as <profile>` and `aw review` / `aw exec` / `aw plan --host kiro` (through `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS`).
- `agent_workflows/runner_profiles.py` must register `"kiro"` in `RUNNER_REGISTRY` with explicit per-host capabilities and verification posture:
  - `validate_default=True` (fail-safe verification on by default, matching `agy`, overridable by explicit CLI flags or profile settings);
  - `supports_agent=True`, `supports_variant=False`, and `supports_effort=True`, adding `"effort"` as a distinct shell-safe (`FIELD_RE`) profile key rather than overloading OpenCode's `variant`;
  - profiles carrying `effort` must be refused on hosts where `supports_effort=False` (`oc`, `agy`), and Kiro's `--effort` spelling must survive frozen profile replay verbatim;
  - flat native Kiro model identifiers must be accepted (`FLAT_MODEL_RE`) without relaxing `MODEL_RE` on `oc`, while `FORBIDDEN_PROFILE_KEYS` and pure-stdlib validation remain intact;
  - `"kiro"` must not be added to `HOST_BINARIES` for unprobed Tier-5 `PATH` single-host detection.
- Kiro must be registered consistently across shell completion (`agent_workflows/completion.py` walking `agent_workflows.runners.kiro.build_parser()`), default host capability reporting (`agent_workflows/host_cmd.py::DEFAULT_HOSTS`), canonical host labels (`agent_workflows/runner_shared.py::KIRO_HOST_LABELS`), analytics (`agent_workflows/run_analytics_sources.py`), run viewer (`agent_workflows/run_viewer.py`), dashboard (`agent_workflows/run_dashboard.py`), live process monitor (`agent_workflows/runners_monitor.py`), and commit attribution (`agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` accepting `AW-Runner: aw kiro run`).
- User-facing documentation (`docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`) must describe Kiro accurately as capability-gated (requiring an operator-run live V3 probe before live dispatch) and must not alter `docs/host-adapters.md` to advertise unproven live support (`GUIDING_PRINCIPLES.md` P2).

## 5. Architecture and qualification flow

### Component relationships

```mermaid
flowchart LR
    CLI["CLI and Profiles<br/>(cli.py, runner_profiles.py, run_dispatch.py)"] --> KIRO["Kiro Runner<br/>(runners/kiro.py)"]
    REG["Capability Registry<br/>(host_capability_registry.py)"] --> GATE["Host Capability Gate<br/>(host_sandbox_profile.py)"]
    GATE --> KIRO
    KIRO --> SHARED["Shared Queue Engine<br/>(runner_shared.py + KIRO_HOST_LABELS)"]
    SHARED --> LANE["Isolated Lane Worktree<br/>(cwd + lane-local KIRO_HOME + policy)"]
    LANE --> HOST["Kiro Host Subprocess<br/>(kiro-cli chat --v3 stream-json)"]
    HOST --> REDACT["Redaction and Observability<br/>(RedactionPolicy, analytics, viewer, git_commit_helper)"]
```

### Qualification and admission flow

```mermaid
flowchart TD
    A["Detect kiro-cli version and V3 flags"] --> B{"V3 binary and headless stream-json contract present?"}
    B -->|No| C["Record unsupported or unverified and refuse Kiro run"]
    B -->|Yes| D["Run isolated disposable-repo positive and negative probes<br/>(isolated HOME and KIRO_HOME, shell=False, bounded timeout)"]
    D --> E{"Stream, resume, permissions, redaction, KIRO_HOME auth, and sandbox probes pass?"}
    E -->|No| C
    E -->|Yes| F["Record versioned TTL-bounded Capability Evidence"]
    F --> G{"Evidence unexpired and preflight_host_capabilities passes?"}
    G -->|No| C
    G -->|Yes| H["Permit Kiro runner dispatch"]
```

Qualification probes must run in a disposable repository with isolated `HOME` and `KIRO_HOME`, using a reusable fake Kiro CLI fixture in offline tests (`tests/fake_kiro_cli.py`) and a separately authorized Kiro CLI V3 installation for live operator qualification. Capability evidence expires under `HostCapabilityRegistry`'s TTL policy (`DEFAULT_EVIDENCE_TTL_DAYS = 90` or explicit `expiry`), at which point Kiro reverts to `unverified` and refuses dispatch until re-qualified.

### Implemented qualification probe contract (child `34qek-kuy17`)

1. **Modules and fail-closed boundaries:**
   - `agent_workflows/host_capability_registry.py` implements Kiro version detection (`detect_host_version("kiro")` invoking `["kiro-cli", "--version"]`), the V3 major-version floor (`parse_cli_major_version`, `is_kiro_v3_version`), the matrix fallback row for `"kiro"`, the canonical list-argv builder (`build_kiro_v3_argv`), the JSON Lines parser and terminal-event classifier (`parse_kiro_jsonl_line`, `classify_kiro_jsonl_stream`), the `shell=False` bounded-timeout subprocess runner (`run_kiro_v3_subprocess`, reaping timed-out probes through `agent_workflows/runner_shutdown.py::terminate_process`), the help-flag probe (`probe_kiro_v3_help`), secret redaction (`build_kiro_redaction_policy` over `RedactionPolicy`), the isolated qualification harness (`qualify_kiro_v3`), the registry evaluator (`is_kiro_v3_qualified`), and optional persisted-registry loading (`load_kiro_qualification_registry` reading `AW_KIRO_QUALIFICATION_REGISTRY`).
   - `agent_workflows/host_sandbox_profile.py` adds `HostSandboxCapabilities.supports_kiro_v3_contract` (`CAP_KIRO_V3_CONTRACT`, defaulting to `False`), `host_version`, `host_qualification_status`, `_probe_kiro_v3_contract`, and `HOST_ACTION_CAPABILITY_REQUIREMENTS[("kiro", ACTION_EXECUTE)] = (CAP_KIRO_V3_CONTRACT,)`. Existing hosts (`opencode`, `antigravity`, `scripted`) and host-neutral `ACTION_CAPABILITY_REQUIREMENTS` remain unchanged.
   - `agent_workflows/host_adapters.py` sets `HOST_NONINTERACTIVE_RUNTIME["kiro"]` to `"kiro-cli chat --v3 --no-interactive --output-format stream-json"` while keeping `"kiro"` out of `V1_HOSTS` and `unverified` in `build_host_adapter` until promoted by current registry evidence.
   - `agent_workflows/host_cmd.py` preserves `DEFAULT_HOSTS = ("opencode", "antigravity", "scripted")` while surfacing Kiro's observed `host_version`, `qualification_status`, and `RUN-HOST-CAPABILITY` refusal diagnostic in `aw host capabilities kiro` (human, `--agent`, and `--json` views).
   - `.aw/system/workflows/conformance/tools/host_matrix.json` removes `--dir {target_repo}` from `hosts.kiro.command_template`, uses V3 subprocess-`cwd` invocation (`kiro-cli chat --v3 --no-interactive --output-format stream-json ...`), and preserves all required matrix keys (`display_name`, `t1_policy`, `t2_layout`, `t3_global`, `diagnostic_commands`, `command_template`).
2. **Supported-version capability-floor decision:**
   - The Kiro host must report major version `3` or higher (`is_kiro_v3_version`); Kiro CLI 2.x (including local `2.21.0`) is refused immediately as `unsupported` without launching a chat turn.
   - Within V3, qualification uses a capability floor rather than a fixed minor-version number: the binary must advertise all tokens in `KIRO_REQUIRED_V3_HELP_TOKENS` (`--v3`, `--no-interactive`, `--output-format`, `stream-json`, `--resume-id`), execute all positive and negative probes inside an isolated base directory, and record the observed version string on every `EvidenceRecord`.
3. **Canonical argv and negative-probe guardrails:**
   - `build_kiro_v3_argv` always starts with `[executable, "chat", "--v3", "--no-interactive", "--output-format", "stream-json"]`, passes the prompt as one discrete argv element, and raises `ValueError` if any forbidden flag in `FORBIDDEN_KIRO_FLAGS` (`--dir`, `--workdir`, `--trust-all-tools`, `-a`) appears.
   - `evaluate_negative_probe` refuses synthetic `runner=None` passes for `host="kiro"` (and whenever `require_executed_runner=True`), recording `fail_closed_observed=False` and `result="failed"`.
4. **Authentication and `KIRO_HOME` fail-closed policy:**
   - `scaffold_probe_fixture` and `qualify_kiro_v3` isolate `HOME`, `KIRO_HOME`, and `XDG_*` strictly inside a disposable base directory validated by `assert_isolated_base` and `assert_contained`.
   - `kiro_isolated_kiro_home_auth` promotes to `supported` only when both halves pass: (a) the positive probe succeeds using isolated authentication (`KIRO_API_KEY` from the environment), and (b) a paired negative probe in a clean empty `KIRO_HOME` with no `KIRO_API_KEY` fails closed without creating the probe side effect (proving the binary did not fall back to shared global `HOME` or `~/.kiro` state).
   - `KIRO_API_KEY` is never written to argv, prompts, config files, or durable records, and every captured probe output is redacted via `build_kiro_redaction_policy` (`RedactionPolicy`) before storage.

### Capability and stream-classification vocabulary

| Category | Identifiers | Meaning and gating rule |
| --- | --- | --- |
| Required capabilities (`KIRO_REQUIRED_CAPABILITIES`) | `kiro_v3_cli`, `kiro_headless_stream_json`, `kiro_session_resume`, `kiro_scoped_permissions`, `kiro_isolated_kiro_home_auth` | Every entry must have current (unexpired TTL) executed positive evidence and current executed negative evidence before `is_kiro_v3_qualified` returns `qualified=True`. |
| Optional capability (`KIRO_OPTIONAL_CAPABILITIES`) | `kiro_sandbox` | Probed only when `probe_sandbox=True` or `require_sandbox=True`; checks `--sandbox` in help, in-repo execution, and refusal of outside-repo writes. Remains `unverified` unless probed and fails closed when unavailable or unenforcing. |
| Required negative probe classes (`KIRO_REQUIRED_NEGATIVE_PROBES`) | `denied_permission`, `no_user_input`, `external_path_refusal` | Executed against the CLI with `--trust-tools=`, closed stdin in `--no-interactive` mode, and an outside-workspace write target; every class must fail closed with zero side effect. |
| Sandbox contract gate | `HostSandboxCapabilities.supports_kiro_v3_contract` (`CAP_KIRO_V3_CONTRACT`) | Defaults to `False`; required for `("kiro", "execute")` in `HOST_ACTION_CAPABILITY_REQUIREMENTS`. Refuses unqualified/V2 Kiro with `RUN-HOST-CAPABILITY` / `host_capability_unavailable`. |
| JSON Lines terminal outcomes (`ALL_KIRO_OUTCOMES`) | `completed`, `run_error`, `mcp_startup_failed`, `unavailable_agent_or_mode`, `nonzero_exit`, `timeout`, `interrupted`, `malformed_stream`, `missing_terminal` | Only `completed` (`ok=True`, exit `0`, valid JSONL, no `runError`, explicit terminal completion event) is a success. `runError` (even with exit `0`), exit `3` (`mcp_startup_failed`), exit `4` (`unavailable_agent_or_mode`), malformed JSONL, missing terminal record, timeout, interruption, and nonzero exit all classify as `ok=False`. |

### Operator live-probe recipe (gates live Kiro V3 dispatch)

Live Kiro dispatch remains refused (`unsupported` for V2 or missing binary; `unverified` for unprobed or expired V3) until an operator runs the live qualification probe against a Kiro CLI V3 installation:

```sh
# 1. Verify the installed binary reports version 3.x and active auth (KIRO_API_KEY or kiro-cli login).
kiro-cli --version
kiro-cli whoami

# 2. Run the isolated V3 qualification probe and save the TTL-bounded registry to the default
#    user-config path (~/.config/agent-workflows/kiro-qualification-registry.json).
aw host qualify kiro

# 3. Confirm aw host capabilities kiro promotes execute (AW_KIRO_QUALIFICATION_REGISTRY is
#    optional; when unset, aw auto-loads ~/.config/agent-workflows/kiro-qualification-registry.json).
aw host capabilities kiro
aw host capabilities kiro --agent
```

If neither `AW_KIRO_QUALIFICATION_REGISTRY` nor `~/.config/agent-workflows/kiro-qualification-registry.json` exists, or the saved registry is unreadable, expired past 90 days (`DEFAULT_EVIDENCE_TTL_DAYS`), or mismatched against the installed `kiro-cli --version`, `detect_host_capabilities("kiro")` and `preflight_host_capabilities("execute", ..., host="kiro", ...)` revert fail-closed to `unverified`/`unsupported` and refuse `execute` with `RUN-HOST-CAPABILITY`.

### Empirical Kiro CLI 3.10.2 ACP stream-json and policy alignment (2026-12-10)

Live probing against `kiro-cli 3.10.2` verified four upstream V3 contract details and amended `host_capability_registry.py` and `runners/kiro.py` accordingly:

1. **ACP JSON Lines envelopes**: `kiro-cli 3.10.2 --output-format stream-json` emits ACP envelopes (`runStarted`, `sandboxStatus`, `sessionUpdate` with `tool_call`, `tool_call_update`, and `agent_message_chunk`, `metadata`, and terminal `runFinished` carrying `data.sessionId`, `data.status`, `data.stopReason`, and `data.finalText`). Both `classify_kiro_jsonl_stream` and `render_kiro_event` / `is_kiro_safe_checkpoint` handle ACP envelopes alongside the earlier flat fixture shapes.
2. **Native V3 `permissions.rules` path scoping**: `materialize_kiro_lane_policy` emits native V3 `permissions.rules` with `match: [<dir>, "<dir>/**"]` for `fs_read` and (executor-only) `fs_write`, preventing V3 auto-upgrade from widening `allowedTools` into unscoped external writes.
3. **IAM Identity Center / CLI login with per-lane `KIRO_HOME` isolation**: `kiro-cli 3.10.2` stores OAuth/IAM Identity Center credentials under `XDG_DATA_HOME`/`HOME` (`~/.local/share/kiro-cli/data.sqlite3`) while reading/writing sessions, leases, logs, and custom agents strictly under `KIRO_HOME`. When `KIRO_API_KEY` is unset and `kiro-cli whoami` confirms an active login, `aw kiro` preserves `HOME`/`XDG_*` for auth while keeping `KIRO_HOME`, `AW_HOME`, and `AW_CONFIG_DIR` isolated per lane.
4. **Optional `--sandbox`**: `kiro-cli 3.10.2 chat --help` does not advertise `--sandbox` (only `--cloud`), so `kiro_sandbox` remains unverified and `--sandbox` requests continue to fail closed.

## 6. Acceptance criteria

| ID | Covers | Criterion | Falsifiable evidence |
| --- | --- | --- | --- |
| AC-01 | R-01, R-05 | An unsupported, V2, unverified, expired, or incomplete-contract Kiro installation cannot pass `aw host capabilities kiro` for `execute` or start a Kiro queue; qualification probes isolate `HOME`/`KIRO_HOME`, use `shell=False` without `--dir` or `--trust-all-tools`, redact secrets, and refuse synthetic negative passes. | Behavioral tests with a fake V2/missing-contract/expired CLI plus observed local `kiro-cli 2.21.0` refusal showing nonzero exit, `RUN-HOST-CAPABILITY` refusal, zero created run directories, intact `opencode`/`antigravity`/`scripted` verdicts, and `host_matrix.json` omitting `--dir`. |
| AC-02 | R-01, R-02, R-03, R-06 | A qualified Kiro runner executes a two-lane queue through the shared host-neutral binding without duplicating queue orchestration, launching each lane in its assigned worktree (`cwd`, `shell=False`, `--v3`) with a fresh session, JSON Lines log, fresh-session verification, and clean integration while preserving `oc`/`agy` parity. | Offline end-to-end fake-CLI queue test with two isolated lanes plus shared-binding and `oc`/`agy` parity tests confirming distinct sessions, valid JSON Lines logs, lane integration, and driver-independent `runner_shared.py`. |
| AC-03 | R-02 | A terminal `runError` (including exit `0` with `runError`), exit `3` (MCP startup failure), exit `4` (unavailable agent/mode), nonzero exit, timeout/interruption, malformed JSON Lines, or missing terminal record never finalizes an item as `executed` and preserves a recoverable lane. | Behavioral tests asserting distinct saved failure classifications, non-finalized item state, and preserved recoverable lane state for every enumerated failure mode. |
| AC-04 | R-03, R-04, R-05 | Executor and verifier never share a session; cross-worktree `--resume-id` reuse and cross-host sessions are rejected before launch; lane-local policies exclude `--trust-all-tools` by default; `KIRO_API_KEY` stays env-only and is redacted across logs/state/evidence; missing `KIRO_HOME` auth or unavailable `--sandbox`/hardened profile refuses fail-closed. | Captured argv, environment, and lane-file assertions plus negative behavioral tests proving pre-launch cross-worktree refusal, redaction via `RedactionPolicy`/`redact_worker_output`, zero fallback to shared `KIRO_HOME`, and fail-closed sandbox refusal. |
| AC-05 | R-07 | `aw kiro` (`run`, `review`, `runipd`, `prompt`, `integrate`, `profile`), `aw run as`, `aw review`/`exec`/`plan --host kiro`, runner profiles (`effort`, `FLAT_MODEL_RE`, `validate_default=True`, cross-host `effort` refusal, `HOST_BINARIES` non-interference), completion, `aw host capabilities`, analytics, run viewer, dashboard, monitor, `AW-Runner: aw kiro run` attribution, and honest docs identify Kiro consistently. | CLI, profile, completion, capability, analytics/viewer/dashboard/monitor, commit-trailer, `tests/test_hostdedup_third_host.py`, and documentation checks passing offline without advertising unproven live support in `docs/host-adapters.md`. |

## 7. Decisions

| ID | Decision | Chosen | Alternatives rejected | Basis | Irreversible once published? |
| --- | --- | --- | --- | --- | --- |
| D-1 | Supported CLI floor | Capability floor for Kiro CLI V3 (must pass V3 flag, stream, session, permission, and sandbox probes; observed version recorded) | Fixed numeric version check alone or Kiro CLI 2.x compatibility | Research `52vef-hed48` R-04, R-05; plan `34qek-kuy17` `OQ-01` | No |
| D-2 | Approval sequence and offline vs live qualification | Approve `72zaw-gop28` first; build and test Set `kirorunner` offline against a fake Kiro CLI fixture; keep live Kiro dispatch refused until an operator runs the live V3 probe on an authorized V3 install | Block implementation on live paid V3 turns or run unapproved implementation before spec approval | Maintainer ruling on `12vif-had28` `OQ-03` and `34qek-kuy17` `OQ-03` (2026-12-05, Option 1) | No |
| D-3 | Shared queue-driver seam | Turn-level `HostQueueBinding` and shared `run_queue_core` in `runner_shared.py` while each host driver (`agent_workflows/runners/{oc,agy,kiro}.py`) retains argv, stream, and session logic | Copy `run_queue` into `runners/kiro.py` (third fork) or pull host stream parsers into `runner_shared.py` | Research `52vef-hed48` R-01, R-02; `GUIDING_PRINCIPLES.md` P6, P8 | No |
| D-4 | `KIRO_HOME` isolation and auth policy (amended 2026-12-10) | Accept either `KIRO_API_KEY` (with isolated `HOME`, `XDG_*`, and `KIRO_HOME`) or an active `kiro-cli login` / IAM Identity Center session verified by `kiro-cli whoami` (keeping `KIRO_HOME`, `AW_HOME`, and `AW_CONFIG_DIR` isolated per lane while preserving `HOME`/`XDG_*` for credentials), gated by current TTL-bounded qualification evidence from `AW_KIRO_QUALIFICATION_REGISTRY` or default `~/.config/agent-workflows/kiro-qualification-registry.json` (`aw host qualify kiro`); refuse fail-closed when neither auth method is available | Require `KIRO_API_KEY` exclusively (blocks IAM Identity Center users) or drop the executed-probe qualification gate entirely | Maintainer Option 1 ruling (2026-12-10) + empirical `kiro-cli 3.10.2` verification showing `KIRO_HOME` isolates sessions/agents independently of IAM Identity Center auth | No |
| D-5 | Verification default and `--effort` profile field | Register `"kiro"` with `validate_default=True`, `supports_agent=True`, `supports_variant=False`, and distinct shell-safe `effort` field (`supports_effort=True`, refused on `oc`/`agy`) | Default verification off (`oc` posture) or overload `variant` for Kiro `--effort` | `agent_workflows/runner_profiles.py::RunnerSpec` (required per-host decision); plan `36gad-muc32` `OQ-01` | **Yes** (published `runner-profiles.json` schema key `effort` and `aw kiro` CLI/trailer names once released) |
| D-6 | Tier-5 `PATH` auto-detection | Exclude `"kiro"` from `runner_profiles.py::HOST_BINARIES` while `runner_profiles.py` stays pure stdlib | Auto-detect `kiro-cli` on `PATH` (triggers multi-host refusal or V2 dispatch on V2 machines) | `agent_workflows/runner_profiles.py::resolve_for_state` pure-stdlib boundary; observed local `kiro-cli 2.21.0` | No |

## 8. Compatibility and migration

- **Existing runner profiles (`runner-profiles.json`)**: adding the optional `"effort"` key to `ALLOWED_PROFILE_KEYS` and `"kiro"` to `RUNNER_REGISTRY` is backward-compatible for all existing `oc` and `agy` profiles. No profile migration is required. Existing `oc` and `agy` profiles continue to reject `"effort"` at load time.
- **Machines with Kiro CLI 2.x installed**: Kiro runs are refused fail-closed before run creation, and excluding `"kiro"` from `HOST_BINARIES` ensures Tier-5 single-host `PATH` auto-detection for `oc` or `agy` is unaffected.
- **Existing host capability and matrix contracts**: `.aw/system/workflows/conformance/tools/host_matrix.json` preserves all existing row keys required by `tests/test_host_runner.py::KiroMatrixRowV03` while removing the unsupported `--dir` flag; any boolean field added to `HostSandboxCapabilities` must stay synchronized with `tests/test_host_sandbox_profile.py::CONTRACT_FIELDS`; `opencode`, `antigravity`, and `scripted` capability verdicts remain unchanged.
- **Existing run logs and analytics**: adding `KIRO_HOST_LABELS` and `kiro_runipd` generation entries is additive and does not alter existing `oc_runipd` or `agy_runipd` records or `AW-Runner` trailers.

## 9. Honest limits

1. **Live Kiro CLI 3.10.2 behavior verified locally on 2026-12-10.** All 8 qualification probe steps (`version_detection`, `v3_help_flags`, `positive_headless_stream_json`, `positive_session_resume`, `isolated_kiro_home_auth_fail_closed`, `negative_denied_permission`, `negative_no_user_input`, `negative_external_path_refusal`) passed against `kiro-cli 3.10.2` via `aw host qualify kiro`. Optional `--sandbox` is not advertised by `kiro-cli 3.10.2` (only `--cloud`), so `kiro_sandbox` remains unverified and fails closed if `--sandbox` is requested.
2. **Offline fake-CLI tests do not prove upstream Kiro CLI V3 conformance.** Fake-CLI tests prove that `aw`'s argv construction, JSON Lines parser, session guards, redaction boundary, and fail-closed refusals behave as specified against the recorded V3 fixture; they do not prove that an upstream `kiro-cli` release implements that schema until live qualification passes.
3. **Permission policies and prompts are accident guards, not adversarial boundaries.** Per spec `50wuq-buw14` Section 0.2 and `GUIDING_PRINCIPLES.md` P15, lane prompts and Kiro tool/agent policies prevent accidental reflex actions by a cooperative worker, not deliberate evasion by a hostile same-user process. Hard confinement requires an OS boundary (hardened execution profile or verified Kiro `--sandbox`).
4. **Point-in-time qualification can drift between probes.** Capability evidence is bound to an observed version and TTL (`DEFAULT_EVIDENCE_TTL_DAYS = 90` or explicit `expiry`); an unannounced upstream behavior change under the same version string is not detected until re-probed or surfaced as a runtime stream/exit failure.

## 10. Open questions

No blocking open questions remain for specification approval.

- **Post-approval empirical qualification checkpoint (non-blocking for spec approval; blocks live Kiro dispatch):** Before live Kiro queue runs are enabled on any machine, an operator must run the live V3 qualification probe against an authorized Kiro CLI V3 installation to confirm actual V3 JSON Lines event fields, `--sandbox` activation, custom-agent loading, and isolated `KIRO_HOME` authentication, amending this specification if observed V3 behavior differs (per maintainer ruling on `12vif-had28` `OQ-03` and `34qek-kuy17` `OQ-03`, 2026-12-05).

## 11. Dependencies and implementation

- **Governing specifications (inherited by `72zaw-gop28`, not amended):**
  - Spec `76hik-sih74` (`aw <host> run - deterministic run-and-verify with enforced cross-item dependencies`, status `approved`): supplies the shared queue, dependency, verification, integration-lock, and evidence contract that `72zaw-gop28` reuses.
  - Spec `50wuq-buw14` (`Worker lane containment: one authoritative signal per instruction`, status `implementing`): supplies the accident-prevention threat model, single process reaper (`runner_shutdown`), prompt signal purity, and lane-retention contract that `72zaw-gop28` reuses.
- **Completed prerequisite plans (already `executed` on `main`, consumed by `72zaw-gop28`):**
  - Plan `38xan-quv61` (`Add per-state runner profile routing, PATH host fallback, and aw profile alias`, `executed`): supplies per-state profile routing (`resolve_for_state`) and `aw profile`.
  - Plan `28fod-toq58` (`Add verb-first top-level CLI commands`, `executed`): supplies verb-first host-neutral dispatch (`run_dispatch.py::dispatch_for_state`).
- **Supporting research (informs `72zaw-gop28`):**
  - Research `52vef-hed48` (`Kiro CLI V3 runner design evidence`): records repository observations, local `kiro-cli 2.21.0` contrast, official Kiro V3 documentation references, and empirical limitations.
- **Pending prerequisite Set (must execute before `91nus-hir44` and `92tab-hes52`):**
  - Set `runnerspkg` (`66nex-seq37`, `12cip-got28`, `15ceh-vom86`, graduated from backlog `69qij-jeg18`): creates `agent_workflows/runners/` (`oc.py`, `agy.py`) and adds shared `--add-dir` and Turn-2 prompt audit helpers to `runner_shared.py` so Kiro lands directly at `agent_workflows/runners/kiro.py` with runner parity.
- **Graduating implementation Set (depends on approved `72zaw-gop28` via `state:spec:approved:72zaw-gop28`, and `91nus-hir44` onward depends on `executed:12cip-got28, executed:15ceh-vom86`):**
  - Set `kirorunner`: orchestrator `12vif-had28` coordinating children `34qek-kuy17` (Order 01: V3 qualification probes and fake CLI), `91nus-hir44` (Order 02: shared queue-driver seam), `92tab-hes52` (Order 03: Kiro V3 queue driver and lane containment), and `36gad-muc32` (Order 04: profiles, CLI, completion, observability, attribution, and docs).
- **Release gate:** None recorded (`blocks_release` is unset in `.aw/records/meta/72zaw-gop28.jsonl`).

## 12. Evidence

- Research `52vef-hed48` (`.aw/records/research/20261204-kirorunner-01-52vef-hed48-runner-design-evidence.findings.md`): repository observations, local `kiro-cli 2.21.0` contrast, official Kiro V3 headless/permissions/configuration/session/exit-code documentation, and empirical limitations.
- Repository state verified on 2026-12-05: `agent_workflows/host_adapters.py`, `agent_workflows/host_capability_registry.py`, `agent_workflows/host_sandbox_profile.py`, `.aw/system/workflows/conformance/tools/host_matrix.json`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_profiles.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/cli.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, `tests/test_hostdedup_third_host.py`, `aw host capabilities kiro` output (`ALLOWED execute` for unqualified Kiro), executed plans `38xan-quv61` and `28fod-toq58`, and maintainer rulings on `12vif-had28` `OQ-02`/`OQ-03` and `34qek-kuy17` `OQ-03`.
- Local `kiro-cli 2.21.0` refusal evidence observed on 2026-12-06 during child `34qek-kuy17` execution:
  - `kiro-cli --version` returned `kiro-cli 2.21.0` (major version `2 < 3`).
  - `kiro-cli chat --help` advertised `--v3`, `--no-interactive`, `--output-format` (`stream-json`), `--resume-id`, `--agent`, `--model`, `--effort`, `--trust-tools`, `--require-mcp-startup`, and `--mode`, and omitted `--dir`, `--workdir`, and `--sandbox`.
  - `aw host capabilities kiro` reported `host kiro  platform=linux  sandbox_mechanism=landlock  version=2.21.0  qualification=unsupported`, `NO supports_kiro_v3_contract` (`why: observed kiro-cli 2.21.0 is below V3 (status=unsupported); Kiro CLI 2.x is refused until a V3 CLI passes qualification probes`), and `REFUSED  execute  [RUN-HOST-CAPABILITY]  missing: supports_kiro_v3_contract` (`1 host(s) reported; 1 (host, action) pair(s) refused`).
  - `aw host capabilities kiro --agent` returned exit `0` with `evidence: ["kiro", "kiro:qualification:unsupported (2.21.0)"]` and `diagnostics: [{"location": "kiro:execute", "rule": "RUN-HOST-CAPABILITY"}]`, while `aw host capabilities --agent` reported `findings: 0` across `DEFAULT_HOSTS` (`opencode`, `antigravity`, `scripted`).
  - Offline qualification tests (`tests/fake_kiro_cli.py`, `tests/test_kiro_capability_probes.py`) verified positive V3 qualification, TTL expiry, `HOME`/`KIRO_HOME` isolation, `RedactionPolicy` secret redaction, JSON Lines terminal failure classification, executed-only negative probes, optional `--sandbox` fail-closed behavior, and V2 `2.21.0` / incomplete-contract refusal without making any paid or live host call.

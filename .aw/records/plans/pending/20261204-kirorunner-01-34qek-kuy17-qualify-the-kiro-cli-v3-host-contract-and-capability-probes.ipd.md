---
id: 34qek-kuy17
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/34qek-kuy17.jsonl; use `aw show 34qek-kuy17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Qualify the Kiro CLI V3 host contract and capability probes

## Goal

Establish the Kiro CLI (command-line interface) V3 host contract that the queue driver may trust (`72zaw-gop28` R-01, `72zaw-gop28` R-04, `72zaw-gop28` R-05). The qualification probes and host capability reports must refuse an unqualified, version 2 (V2), or unprobed Kiro installation rather than infer support from installed files or a static adapter row.

## Detailed Implementation Checklist (TODO)

- [x] E-02 Define Kiro V3 version, headless, JSON Lines (`stream-json`), session (`--resume-id`), permission, and optional sandbox capability probes and fail-closed reporting across `agent_workflows/host_capability_registry.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/host_adapters.py`, `agent_workflows/host_cmd.py`, and `.aw/system/workflows/conformance/tools/host_matrix.json` per the per-module changes in `## Proposed changes (ordered, validatable)` (`72zaw-gop28` R-01, `72zaw-gop28` R-04, `72zaw-gop28` R-05): add Kiro version detection and matrix fallback, build one canonical list-argv V3 probe (`shell=False`, subprocess `cwd`, bounded timeout, no `--dir`, no default `--trust-all-tools`) with a JSON Lines terminal-event classifier reusable by `92tab-hes52`, isolate `KIRO_HOME` alongside `HOME` with `RedactionPolicy` redaction and executed-only negative probes, keep Kiro `unverified` in `host_adapters.py` until promoted by current registry evidence, and refuse `execute` for unqualified Kiro with `RUN-HOST-CAPABILITY` while keeping existing hosts and `DEFAULT_HOSTS` unchanged.
  - Depends on: none
  - Expected outcome: Kiro is reported as unsupported or unverified, and `execute` is refused for unqualified Kiro, until its V3 contract has current positive and fail-closed negative executed probe evidence, with zero regressions on existing hosts.
  - Execution state: performed
- [x] E-03 Add a reusable fake `kiro-cli` test fixture module (`tests/fake_kiro_cli.py`, shared with child `92tab-hes52` per orchestrator `12vif-had28` Cross-IPD validation) and behavioral tests (`tests/test_kiro_capability_probes.py`, plus updates to `tests/test_host_sandbox_profile.py` if `CONTRACT_FIELDS` changes) that exercise V3 version detection, canonical probe argv construction (`--v3`, `--no-interactive`, `--output-format stream-json`, `--resume-id`, subprocess `cwd`, `shell=False`, no `--dir`, no `--trust-all-tools`), isolated `HOME`/`KIRO_HOME` and secret redaction, JSON Lines terminal error classification (`runError`, exit 3, exit 4, malformed/missing terminal record), optional `--sandbox` fail-closed checks, and refusal of V2 (including observed local 2.21.0 behavior) or incomplete contracts without making a paid host call (`72zaw-gop28` R-01, `72zaw-gop28` R-04, `72zaw-gop28` R-05).
  - Depends on: E-02
  - Expected outcome: Behavioral tests (conforming to `GUIDING_PRINCIPLES.md` P16, with no source-text or AST pins) prove the Kiro qualification probe observes canonical probe argv, records versioned TTL-bounded evidence, redacts secrets, and refuses V2, missing, or incomplete contracts offline.
  - Execution state: performed
- [x] E-04 Amend approved spec `72zaw-gop28` (`Spec: Kiro CLI V3 runner host`, `.aw/records/specs/*/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md`) with the implemented qualification probe contract, supported-version capability-floor decision, authentication and `KIRO_HOME` fail-closed policy, capability vocabulary, observed local `kiro-cli 2.21.0` refusal evidence, and exact operator live-probe recipe (`72zaw-gop28` R-01, `72zaw-gop28` R-04, `72zaw-gop28` R-05). Keep live Kiro dispatch gated as `unverified`/refused until a separately authorized operator runs the live probe against a real Kiro CLI V3 installation.
  - Depends on: E-03
  - Expected outcome: Approved spec `72zaw-gop28` accurately records the V3-only boundary, capability vocabulary, authentication/sandbox fail-closed rules, observed local V2.21.0 refusal, and operator live-probe recipe (without overclaiming unexecuted live V3 results) before Kiro execution code (`92tab-hes52`) is approved.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/host_capability_registry.py::HostCapabilityRegistry` treats unproven, static-migration, and TTL-expired (default 90-day) evidence as `unverified`. Its `detect_host_version` currently omits `"kiro"` (falling back to `["kiro", "--version"]` instead of `["kiro-cli", "--version"]`), `run_isolated_probe` uses `shell=True` without a timeout, `scaffold_probe_fixture` isolates `HOME`/`XDG_*` but not `KIRO_HOME`, and `evaluate_negative_probe` fabricates synthetic strings when `runner=None`.
- `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` decides runtime capabilities by executed probes, not host-name assertions; its boolean fields are guarded by `tests/test_host_sandbox_profile.py::CONTRACT_FIELDS`. Currently `detect_host_capabilities("kiro")` leaves `supports_session_resume` and `emits_structured_tool_events` `False` (no Kiro driver exists until `92tab-hes52`), yet `check_action_capabilities("execute", ...)` reports `ALLOWED execute` for `kiro` because `ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE]` checks only host-agnostic `supports_fresh_verifier_session`.
- `agent_workflows/host_cmd.py::DEFAULT_HOSTS` deliberately lists only runner hosts this repository drives (`opencode`, `antigravity`, `scripted`); `aw host capabilities kiro` already accepts an explicit host argument.
- `.aw/system/workflows/conformance/tools/host_matrix.json` currently supplies `"kiro"` with `command_template` containing `--dir {target_repo}`, which observed local `kiro-cli 2.21.0` help does not support, and `tests/test_host_capability_registry.py` plus `tests/test_host_runner.py::KiroMatrixRowV03` assert the matrix row keys (`display_name`, `t1_policy`, `t2_layout`, `t3_global`, `diagnostic_commands`, `command_template`).

## Findings

Research `52vef-hed48` (and local verification) records that the available local `kiro-cli` is version `2.21.0`, while the requested contract requires Kiro CLI V3. Official Kiro documentation cited in `52vef-hed48` R-05..R-08 describes `kiro-cli chat --v3 --no-interactive --output-format stream-json`, `--resume-id`, terminal `runError` JSON Lines records, exits 3 and 4, `KIRO_HOME` state scoping, and optional `--sandbox`. Because `agent_workflows/runners/kiro.py` is not created until child `92tab-hes52` (Order 03), this plan qualifies the Kiro CLI V3 binary/contract via a canonical probe argv builder and JSON Lines classifier reusable by `92tab-hes52`, and keeps driver-level argv/renderer probes in `host_sandbox_profile.py` fail-closed until `92tab-hes52` wires them.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A[Detect kiro-cli version and V3 flags] --> B{V3 flags and headless stream-json pass?}
    B -->|No| C[Record unsupported or unverified and refuse execute]
    B -->|Yes| D[Run isolated HOME and KIRO_HOME positive and negative probes]
    D --> E{Stream, resume, permissions, redaction, and sandbox pass?}
    E -->|No| C
    E -->|Yes| F[Record versioned TTL-bounded EvidenceRecord]
    F --> G[Report Kiro capability status truthfully]
```

1. In `agent_workflows/host_capability_registry.py`, add `"kiro": ["kiro-cli", "--version"]` to `detect_host_version`, add `"kiro"` to `load_host_matrix`'s fallback dict, define the Kiro V3 capability vocabulary, canonical list-argv builder (`shell=False`, subprocess `cwd`, bounded timeout, no `--dir`, no `--trust-all-tools`), JSON Lines terminal-event classifier, `KIRO_HOME` fixture containment, `RedactionPolicy` redaction, and executed positive/negative Kiro probe helpers (with no synthetic `runner=None` pass fallback).
2. In `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_adapters.py`, replace Kiro's unproven `--dir {target_repo}` template with the V3 subprocess-`cwd` command while preserving required matrix keys and keeping Kiro `unverified` in `build_host_adapter` until promoted by current evidence.
3. In `agent_workflows/host_sandbox_profile.py` and `agent_workflows/host_cmd.py`, surface Kiro's V3 qualification status fail-closed so `aw host capabilities kiro` reports unqualified/V2 Kiro as unsupported/unverified and refuses `execute` for unqualified `kiro` with `RUN-HOST-CAPABILITY` while preserving `DEFAULT_HOSTS` and all existing `opencode`/`antigravity`/`scripted` verdicts.
4. Add reusable fake-CLI fixture `tests/fake_kiro_cli.py` and behavioral tests `tests/test_kiro_capability_probes.py` (plus `tests/test_host_sandbox_profile.py::CONTRACT_FIELDS` sync if needed) covering positive V3 qualification, V2 refusal, incomplete contract refusal, terminal error classification, `KIRO_HOME` isolation, and secret redaction offline.
5. Amend approved spec `72zaw-gop28` with the implemented capability vocabulary, fail-closed authentication and sandbox policy, observed local `kiro-cli 2.21.0` refusal evidence, and the exact operator live-probe recipe, keeping live Kiro dispatch refused until a separately authorized operator runs the live V3 probe.

## Deferred / out of scope (with reason)

- Implementing `agent_workflows/runners/kiro.py` (`aw kiro run`) and wiring `agent_workflows.runners.kiro` into `host_sandbox_profile.py::_capture_turn_argv` and `_probe_host_event_renderer` is owned by child `92tab-hes52`.
  - Carrier: 92tab-hes52
- Adding `"kiro"` to `agent_workflows/host_cmd.py::DEFAULT_HOSTS` and registering public Kiro commands/profiles/analytics is owned by child `36gad-muc32`.
  - Carrier: 36gad-muc32
- Supporting Kiro CLI 2.x is excluded because its V3 stream and containment contract is not qualified.
  - Carrier-Declined: the maintainer selected a V3-only runner.

## Scope check

- Over-scope: no production queue-driver (`agent_workflows/runners/kiro.py`), no runner-profile registration, no `host_cmd.DEFAULT_HOSTS` change.
- Under-scope: none after adding `KIRO_HOME`/redaction/`shell=False` guardrails, reusable `tests/fake_kiro_cli.py`, `CONTRACT_FIELDS` sync, unqualified-Kiro `execute` refusal, concrete `scope_paths`, and `state:spec:approved:72zaw-gop28`.

## Required tests / validation

- Focused behavioral test suites: `python3 -m pytest tests/test_kiro_capability_probes.py tests/test_host_capability_registry.py tests/test_host_sandbox_profile.py tests/test_host_capability_extension.py tests/test_hostcapgate_execute_requirement.py tests/test_host_adapters_skills.py tests/test_host_runner.py`.
- Full repository suite: `python3 -m pytest`.
- Capability and repository checks: `aw host capabilities kiro --agent`, `aw host capabilities kiro`, `aw specs check`, and `aw check all --agent`.

## Spec / documentation sync

Amend approved spec `72zaw-gop28` (`Spec: Kiro CLI V3 runner host`) in the same change because this child defines the qualification probe contract, capability vocabulary, observed local `kiro-cli 2.21.0` refusal, and operator live-probe recipe. Do NOT update `docs/host-adapters.md` to advertise Kiro support until a current, separately authorized live V3 probe promotes Kiro in the registry (`docs/host-adapters.md` renders support dynamically from `HostCapabilityRegistry`).

## Open questions

### OQ-01: What is the supported Kiro CLI V3 version floor?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The first release uses a capability floor, not a numeric version floor. It requires a CLI that passes the recorded V3 flag, stream, session, permission, and sandbox probes. The capability report names the observed version, and an unsupported version remains refused.

### OQ-02: How should concrete `scope_paths` be recorded in `34qek-kuy17`'s metadata log before approval?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-01
- Resolution or deferral rationale: `.aw/records/meta/34qek-kuy17.jsonl` (seq 1) still carries `scope_paths: "TODO (comma-separated repo-relative paths or pathspecs)"`, which triggers blocking error `IPD-M106` at `aw ipd lint --phase pre-execution` and on `approved` status (all five plans in Set `kirorunner` carry this placeholder). No `aw` CLI verb currently updates `scope_paths` on an existing metadata-v2 plan and reviewers must not hand-edit metadata logs. Intended repo-relative paths for `34qek-kuy17`: `agent_workflows/host_capability_registry.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/host_adapters.py`, `agent_workflows/host_cmd.py`, `.aw/system/workflows/conformance/tools/host_matrix.json`, `tests/fake_kiro_cli.py`, `tests/test_kiro_capability_probes.py`, `tests/test_host_sandbox_profile.py`, `.aw/records/specs/to-review/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md` (or its current status path once transitioned). Recommended answer: populate concrete `scope_paths` via a sanctioned `artifact_meta.append` migration or add a CLI setter before approving `kirorunner` (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Populate concrete scope_paths via a sanctioned artifact_meta update before approval). No reason was given.

### OQ-03: Does `34qek-kuy17` execute before or after spec `72zaw-gop28` is approved, and does it require a live Kiro CLI V3 binary or offline fake-CLI qualification only?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-02
- Resolution or deferral rationale: E-04 instructs the executor to "Complete and review spec `72zaw-gop28` with the qualification evidence, supported-version decision, authentication policy, and capability definitions", while the Approval and execution gate requires "Execute only after `72zaw-gop28` is approved" (and `item_dependencies` is currently `none`, while `72zaw-gop28` is `to-review`). Additionally, local `kiro-cli` is version `2.21.0` and E-03 forbids paid host calls, whereas `52vef-hed48` Limitations and `92tab-hes52` OQ-01 expect `34qek-kuy17` to prove live V3 stream, sandbox, and `KIRO_HOME`/`KIRO_API_KEY` authentication behavior. Recommended answer: review and approve `72zaw-gop28` first (adding `state:spec:approved:72zaw-gop28` to `34qek-kuy17` `item_dependencies`), scope `34qek-kuy17` to offline probe-harness implementation, fake-CLI qualification tests, observed local V2.21.0 refusal, and amending `72zaw-gop28` with the probe contract and operator live-probe recipe, keeping live Kiro dispatch gated on a separate operator-run V3 probe (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Approve spec 72zaw-gop28 first; keep plan 34qek-kuy17 offline and gate live V3 on an operator probe). No reason was given.

## Validation and cross-check (verify before reporting done)
- [x] V-02 validates E-02
  - Required evidence: Covers `72zaw-gop28` AC-01. Paste: (1) `aw host capabilities kiro` and `aw host capabilities kiro --agent` output showing unqualified/local V2.21.0 Kiro reported as unsupported/unverified and `execute` refused with `RUN-HOST-CAPABILITY` (while `opencode`, `antigravity`, and `scripted` verdicts remain unchanged); (2) focused pytest output for `tests/test_host_capability_registry.py`, `tests/test_host_sandbox_profile.py`, `tests/test_host_capability_extension.py`, `tests/test_hostcapgate_execute_requirement.py`, `tests/test_host_adapters_skills.py`, and `tests/test_host_runner.py` showing exit 0 and passed counts; and (3) verification that `.aw/system/workflows/conformance/tools/host_matrix.json` `"kiro"` `command_template` omits `--dir` and `host_adapters.build_host_adapter("kiro", ...)` remains `unverified` without current evidence.
  - Observed evidence: (1) `aw host capabilities kiro` exited 0 and printed `host kiro  platform=linux  sandbox_mechanism=landlock  version=2.21.0  qualification=unsupported`, `NO   supports_kiro_v3_contract` (`why: observed kiro-cli 2.21.0 is below V3 (status=unsupported); Kiro CLI 2.x is refused until a V3 CLI passes qualification probes`), `ALLOWED  read_only`, and `REFUSED  execute  [RUN-HOST-CAPABILITY]  missing: supports_kiro_v3_contract` (`1 host(s) reported; 1 (host, action) pair(s) refused`). `aw host capabilities kiro --agent` exited 0 with `{"schema":"aw.agent/v1","kind":"result","cmd":"host capabilities","outcome":"clean","exit":0,"verified":true,"complete":true,"target":"kiro","findings":1,"findings_by_severity":{"error":0,"warning":1,"info":0},"evidence":["kiro","kiro:qualification:unsupported (2.21.0)"],"diagnostics":[{"location":"kiro:execute","rule":"RUN-HOST-CAPABILITY"}],"next":null}`. `aw host capabilities --agent` exited 0 with `{"schema":"aw.agent/v1","kind":"result","cmd":"host capabilities","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["opencode","antigravity","scripted"],"next":null}`. (2) `python3 -m pytest tests/test_kiro_capability_probes.py tests/test_host_capability_registry.py tests/test_host_sandbox_profile.py tests/test_host_capability_extension.py tests/test_hostcapgate_execute_requirement.py tests/test_host_adapters_skills.py tests/test_host_runner.py` exited 0: `188 passed, 1 skipped in 5.07s` (`0 unlisted slow tests`); `python3 -m mypy agent_workflows/host_capability_registry.py agent_workflows/host_sandbox_profile.py agent_workflows/host_adapters.py agent_workflows/host_cmd.py` exited 0: `Success: no issues found in 4 source files`. (3) Verified `.aw/system/workflows/conformance/tools/host_matrix.json` `hosts.kiro.command_template` = `kiro-cli chat --v3 --no-interactive --output-format stream-json "Execute probe instruction in {tier_fixture}"` (omits `--dir`), and `host_adapters.build_host_adapter("kiro", HostCapabilityRegistry(), "3.0.0")` returned `supported_features: []`, `unverified_features: ['skill_uri', 'custom_subagent']`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `72zaw-gop28` AC-01. Paste the actual `python3 -m pytest tests/test_kiro_capability_probes.py` and full `python3 -m pytest` runner output (exit code and pass summary) demonstrating that `tests/fake_kiro_cli.py` exercises V3 version detection, canonical list-argv with `shell=False` and subprocess `cwd`, `--resume-id`, JSON Lines `runError`/exit 3/exit 4/malformed-stream classification, `KIRO_HOME` containment, `RedactionPolicy` redaction of injected test secrets, optional `--sandbox` failure refusal, V2 refusal, and zero paid/live host calls.
  - Observed evidence: `python3 -m pytest tests/test_kiro_capability_probes.py` exited 0: `15 passed in 3.30s` (`0 unlisted slow tests`). Full suite via `aw suite` exited 0: `3907 passed, 1 skipped, 11 warnings in 79.00s (0:01:18)` (`aw sanitize --agent`: `checked=11361`, `findings=0`, `exit=0`). Tests in `tests/test_kiro_capability_probes.py` driving `tests/fake_kiro_cli.py` verified offline (zero live/paid host calls): `kiro-cli --version` detection, canonical `build_kiro_v3_argv` (`--v3`, `--no-interactive`, `--output-format stream-json`, `--resume-id`, `shell=False`, subprocess `cwd`, no `--dir`/`--workdir`/`--trust-all-tools`), `HOME`/`KIRO_HOME` containment, `RedactionPolicy` scrubbing of injected `KIRO_API_KEY`, JSON Lines classification (`completed`, `run_error` with exit 0 and nonzero, exit 3 `mcp_startup_failed`, exit 4 `unavailable_agent_or_mode`, `malformed_stream`, `missing_terminal`, bounded-timeout reaping), executed-only negative probes, 90-day TTL expiry, optional `--sandbox` positive/negative fail-closed checks, and refusal of local V2 `2.21.0` and incomplete V3 contracts.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the actual `git diff` summary for approved spec `72zaw-gop28`, `aw show 72zaw-gop28`, `aw specs check` output, and `aw check all --agent` output confirming spec `72zaw-gop28` records the V3-only boundary, capability vocabulary, authentication/`KIRO_HOME` fail-closed policy, observed local `kiro-cli 2.21.0` refusal evidence, and exact operator live-probe recipe (with live Kiro dispatch gated on a separate operator-run V3 probe) with zero check errors.
  - Observed evidence: `git diff --stat .aw/records/specs/approved/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md` showed `1 file changed, 80 insertions(+), 1 deletion(-)`. `aw show 72zaw-gop28` confirmed `id: 72zaw-gop28`, `status: approved`, with the amended qualification probe contract, supported-version capability-floor decision, `KIRO_HOME`/auth fail-closed policy, capability and JSONL outcome vocabulary table, exact operator live-probe recipe, and observed local `kiro-cli 2.21.0` refusal evidence. `aw specs check --agent` exited 0 (`checked=54`, `findings=4`, `findings_by_severity={"error": 0, "warning": 0, "info": 4}`, zero findings on `72zaw-gop28`). `aw check all --agent` reported zero diagnostics touching `72zaw-gop28`, `34qek-kuy17`, or any modified Kiro/host file (`diagnostics on 34qek-kuy17/72zaw-gop28/kiro files: []`; repository-wide exit 1 reflects pre-existing unrelated baseline findings only).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: This child owns Kiro V3 qualification probes, reusable fake-CLI fixture tests, and spec synchronization only.

Execute only after human approval and after spec `72zaw-gop28` reaches `approved` (`item_dependencies: state:spec:approved:72zaw-gop28`, per resolved `OQ-03`). All open questions (`OQ-01`..`OQ-03`) are resolved. Scope fence (declared in `.aw/records/meta/34qek-kuy17.jsonl`): `agent_workflows/host_capability_registry.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/host_adapters.py`, `agent_workflows/host_cmd.py`, `.aw/system/workflows/conformance/tools/host_matrix.json`, `tests/fake_kiro_cli.py`, `tests/test_kiro_capability_probes.py`, `tests/test_host_sandbox_profile.py`, `.aw/records/specs/*/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md`, and `.aw/records/plans/pending/20261204-kirorunner-01-34qek-kuy17-qualify-the-kiro-cli-v3-host-contract-and-capability-probes.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual runner output for every test and validation command in `V-02`..`V-04`; never claim test or check success you did not run. Commit only this plan's scoped changes with `aw commit 34qek-kuy17 -- <paths>`. Do not push. Outside a managed runner lane, finalize only through `aw ipd finalize 34qek-kuy17 --actor <agent/model> --message <summary> --apply` after every validation item passes.

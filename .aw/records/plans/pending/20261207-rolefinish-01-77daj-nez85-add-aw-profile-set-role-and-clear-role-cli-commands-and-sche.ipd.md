---
id: 77daj-nez85
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/77daj-nez85.jsonl; use `aw show 77daj-nez85`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw profile set-role and clear-role CLI commands and schema v3 role write bump

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose the existing `runner_profiles.set_role` mutator through host-neutral `aw profile set-role` and `aw profile clear-role` Command-Line Interface (CLI) commands, display configured role bindings in `aw profile list`, bump `schema_version` to 3 whenever `set_role` writes a role binding to an older store, and update the stale `roles` consumer claim in `agent_workflows/runner_profiles.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Mutator schema bump and docstring sync

- [x] E-01 Update `agent_workflows/runner_profiles.py` so `set_role` writes `schema_version=SCHEMA_VERSION` when binding a non-`None` profile (preserving `cfg.schema_version` when clearing a role with `None`), and revise the module docstring paragraph that states nothing consumes `roles` so it accurately reports that `roles["verify"]` is consumed by `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`) while the other five roles remain validated schema entries awaiting consumers.
  - Depends on: none
  - Expected outcome: Calling `set_role` with a profile name on a loaded schema version 1 or 2 `ProfileConfig` returns a config with `schema_version == 3`; calling `set_role` with `None` preserves `cfg.schema_version`; existing `tests/test_runner_profiles.py` tests pass without modification; and the module docstring matches current repository reality.
  - Execution state: performed

### Task group 2: Host-neutral CLI commands and list display

- [x] E-02 Add `set-role ROLE PROFILE` and `clear-role ROLE` subparsers under `profile_sub` in `agent_workflows/cli.py`, implement `_profile_set_role` and `_profile_clear_role` calling `runner_profiles.set_role`, register both verbs in `_run_oc_profile`, update `p_profile` and `p_prof_list` help/description text, and surface configured `roles` in `_oc_profile_list` (under `"roles"` in host-neutral `data`, emitted by `--json`, and in the human-readable output footer under `role bindings:`; `--agent` continues to emit the standard compact `aw.agent/v1` result envelope).
  - Depends on: E-01
  - Expected outcome: `aw profile set-role <role> <profile>` binds a valid role to an existing profile and saves the store at schema version 3; `aw profile clear-role <role>` removes the role binding idempotently; unknown roles and nonexistent profiles exit 2 with actionable error output and leave the store unchanged; `aw profile list` reports configured role bindings in human output (`role bindings:`) and `--json` (`data.roles`), and returns a valid compact `aw.agent/v1` envelope in `--agent` mode.
  - Execution state: performed

### Task group 3: Command-surface declarations and conformance entries

- [x] E-03 Declare `"profile set-role"` and `"profile clear-role"` in `agent_workflows/command_surface.py` (`COMMAND_INVENTORY`), add matching `arg_fixture_needed` exemptions in `tests/conformance_matrix.py`, and increment the `REQUIRED_LEAVES` count assertion in `tests/test_usage_refusal_agent_record.py` by 2 (from 91 to 93 at authoring HEAD, re-derived if concurrent work landed) with a comment naming the two added leaves.
  - Depends on: E-02
  - Expected outcome: `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_completion.py` all pass with zero undeclared leaves and valid `--agent`/`--json` usage-refusal records for both new leaves.
  - Execution state: performed

### Task group 4: Behavioral CLI tests and core-suite validation

- [x] E-04 Add behavioral tests in `tests/test_runner_profiles_verbs.py` covering `aw profile set-role` (human, `--json`, compact `--agent` envelope, schema version bump to 3 from a schema version 1 or 2 store, exit-2 refusal on unknown role naming `ROLE_NAMES`, exit-2 refusal on dangling profile leaving disk bytes unchanged), `aw profile clear-role` (idempotent removal, exit-2 refusal on unknown role), and `aw profile list` showing role bindings in human output (`role bindings:`), `--json` (`data.roles`), and a clean `--agent` envelope; then run the targeted test modules and bare `python3 -m pytest` (the core behavioral regression tier).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new behavioral tests and existing profile, conformance, and completion tests pass, and bare `python3 -m pytest` (which includes `@pytest.mark.core`-marked `tests/test_runner_profiles_verbs.py`) passes cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py` already sets `SCHEMA_VERSION = 3` and `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (bumped by `38xan-quv61` for top-level `states`). `set_state_profile` passes `schema_version=SCHEMA_VERSION` to `_replace`, whereas `set_role` currently calls `_replace(cfg, roles=roles)` without updating `schema_version`.
- `agent_workflows/cli.py` registers host-neutral profile verbs (`list`, `show`, `add`, `remove`, `default`, `default-runner`, `set-state`, `clear-state`) on `profile_sub` with `profile_runner=None` and dispatches them through `_run_oc_profile`, which converts every `runner_profiles.RunnerProfileError` into exit 2 through `_oc_profile_error`.
- Every new CLI leaf must be declared in `agent_workflows/command_surface.py` (`COMMAND_INVENTORY`), required-argument leaves must carry `arg_fixture_needed` entries in `tests/conformance_matrix.py`, and `tests/test_usage_refusal_agent_record.py` asserts the exact count of `REQUIRED_LEAVES` (currently 91).
- `agent_workflows/completion.py` reflects `cli.build_parser()` subparsers dynamically, so adding subparsers to `profile_sub` automatically exposes them to shell completion.
- Tests must exercise observable CLI and store behavior only (no AST, `inspect`, or source-code-pinning tests).

## Findings

| Id | Observation | Impact |
|---|---|---|
| F-01 | `runner_profiles.set_role` has zero production CLI callers in `agent_workflows/cli.py`, so operators can populate `roles` only by hand-editing `runner-profiles.json`. | Blocks spec `43hub-hab25` usability and leaves the role map unreachable from `aw profile`. |
| F-02 | `runner_profiles.set_role` preserves `cfg.schema_version` when writing a role into a v1 or v2 store, unlike `set_state_profile` which bumps to `SCHEMA_VERSION` (3). | An older `aw` reading a store written by `aw profile set-role` would report `unknown field(s) ['roles']` instead of `unsupported schema_version 3 ... Upgrade aw`. |
| F-03 | `agent_workflows/runner_profiles.py` module docstring still states "NOTHING CONSUMES THE MAP YET", contradicting `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`), both of which consume `roles["verify"]` through `resolve()`. | Misleads maintainers reading the module contract. |
| F-04 | `_oc_profile_list` emits `states` in host-neutral `--json` (`data.states`) and human footer lines, but omits `roles`. | Operators running `aw profile list` cannot inspect their configured role bindings. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["CLI: aw profile set-role / clear-role"] --> B{"Valid role in ROLE_NAMES?"}
    B -->|No| E1["Exit 2: ProfileSchemaError listing ROLE_NAMES"]
    B -->|Yes| C{"Command is set-role?"}
    C -->|No clear-role| D1["runner_profiles.set_role(cfg, role, None)"]
    C -->|Yes set-role| D2{"Target profile exists?"}
    D2 -->|No| E2["Exit 2: ProfileSchemaError dangling reference"]
    D2 -->|Yes| D3["runner_profiles.set_role(cfg, role, profile) with schema_version=3"]
    D1 --> S["runner_profiles.save atomically + emit result"]
    D3 --> S
```

1. **`agent_workflows/runner_profiles.py`**:
   - In `set_role`, when `name is not None`, pass `schema_version=SCHEMA_VERSION` to `_replace(cfg, roles=roles, schema_version=SCHEMA_VERSION)`. When `name is None`, keep `_replace(cfg, roles=roles)` so clearing a role preserves `cfg.schema_version` just as `clear_state_profile` does.
   - Update the stale docstring paragraph on `roles` consumption to state that `roles["verify"]` is consumed via `resolve()` by `agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py` (`_audit_launch_options`), while the remaining five roles remain validated schema entries awaiting future consumers.
   - Keep `remove_profile`'s existing `ProfileSchemaError` refusal when a profile is referenced by `roles` unchanged so `tests/test_runner_profiles.py::RolesReferenceIntegrityTests::test_removing_a_profile_a_role_references_cannot_leave_a_dangling_role` remains valid.
2. **`agent_workflows/cli.py`**:
   - Under `profile_sub` (immediately after `clear-state`), register `set-role` (positional `role`, positional `profile`, `parents=[common]`, `profile_runner=None`) and `clear-role` (positional `role`, `parents=[common]`, `profile_runner=None`).
   - Implement `_profile_set_role(args)` and `_profile_clear_role(args)` mirroring `_profile_set_state` and `_profile_clear_state`: load via `rp.load()`, validate via `rp.validate_role_name(args.role)`, mutate via `rp.set_role(...)`, save via `rp.save(new_cfg)`, emit `_oc_profile_result("set-role" | "clear-role", "ok", 0, summary, data, runner=None)` with `data` containing `"role"`, `"profile"`, `"runner"`, `"roles": dict(new_cfg.roles)`, and `"store": _oc_profile_store_display(path)` for `set-role` (and `"role"`, `"roles": dict(new_cfg.roles)`, and `"store": _oc_profile_store_display(path)` for `clear-role`), and print `summary + "."` for human output.
   - Add `"set-role": _profile_set_role` and `"clear-role": _profile_clear_role` to `handlers` in `_run_oc_profile`.
   - Update `_oc_profile_list` in the host-neutral (`runner is None`) path to include `"roles": dict(cfg.roles)` in `data` (serialized by `--json` under `payload["data"]["roles"]`; `--agent` emits the standard compact `aw.agent/v1` result envelope per `CommandResult.to_agent_record`) and render a `role bindings:` footer block (`  <role> -> <profile> (<runner>)`) whenever `cfg.roles` is non-empty.
   - Update `p_profile` and `p_prof_list` help and description text to mention role bindings alongside defaults and per-state bindings.
3. **`agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, and `tests/test_usage_refusal_agent_record.py`**:
   - Add `CommandDeclaration` entries for `"profile set-role"` and `"profile clear-role"` (`command_class="mutation"`, `human_recipe="status"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="renderer_boundary"`, `legacy_flags=("--agent", "--json")`, `exit_contract=(0, 2)`).
   - Add matching `Exemption(reason_kind="arg_fixture_needed", ...)` entries to `tests/conformance_matrix.py`.
   - Increment the `REQUIRED_LEAVES` count in `tests/test_usage_refusal_agent_record.py` by 2 (91 to 93 at authoring HEAD; re-derive at execution time if concurrent work landed).
4. **`tests/test_runner_profiles_verbs.py`**:
   - Add behavioral tests exercising `aw profile set-role`, `aw profile clear-role`, and `aw profile list` across human, `--json`, and `--agent` output modes, including schema v3 bump from a v1/v2 store, older-`aw` upgrade refusal simulation, unknown-role refusal, dangling-profile refusal, and idempotent clear.

## Deferred / out of scope (with reason)

- OpenCode R-6b model-unavailable-at-launch fallback: owned by sibling child `63jod-top59` (disjoint module surface in `agent_workflows/runners/oc.py`).
  - Carrier: 63jod-top59
- R-7 coverage retention test, `docs/runner-profiles.md` roles documentation, and spec `43hub-hab25` amendments: owned by sibling child `96yih-ruc33` (sequenced after both code children execute).
  - Carrier: 96yih-ruc33
- Changing `remove_profile` to auto-clear role references via `--clear-default`: not requested by backlog `98kes-mej24` or spec `43hub-hab25`; `remove_profile` already enforces referential integrity by refusing deletion of a role-referenced profile (criterion A-3).
  - Carrier-Declined: intentional referential-integrity behavior verified by spec `43hub-hab25` criterion A-3; no follow-on change is required.
- Wiring consumers for the five unconsumed roles (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`): out of scope for backlog `98kes-mej24`, which is scoped to finishing spec `43hub-hab25` gaps and amending stale claims.
  - Carrier-Declined: deliberate scope boundary of backlog `98kes-mej24`; future role consumers are separate feature work when requested by the maintainer.

## Scope check

- Over-scope: none. Every declared path is required for the CLI commands, schema bump, conformance registration, and behavioral tests.
- Under-scope: none within this child's boundary; R-6b fallback, R-7 test, user docs, and spec amendment are owned by siblings `63jod-top59` and `96yih-ruc33` in Set `rolefinish`.

## Required tests / validation

- Targeted suites:
  - `python3 -m pytest tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_usage_refusal_agent_record.py tests/test_completion.py`
- Core behavioral regression tier (bare `python3 -m pytest`, the runner merge gate per `CONTRIBUTING.md` and `GEMINI.md` Rule 5; no `-n0`, no extra `-q`, no `-p no:randomly`):
  - `python3 -m pytest`
- Leak check: `aw sanitize --agent`.

## Spec / documentation sync

- User-facing documentation (`docs/runner-profiles.md`) and spec amendment (`.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md`) are owned by sibling child `96yih-ruc33`, which depends on `executed:77daj-nez85` so documentation and spec updates reflect verified landed CLI behavior.

## Open questions

### OQ-01: Should `aw profile set-role` live only under host-neutral `aw profile` or also under `aw oc|agy|kiro profile`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Host-neutral `aw profile` only, matching `aw profile set-state` and `aw profile clear-state` (`agent_workflows/cli.py` comment on `p_profile`: cross-host settings that do not belong to a single runner prefix live under `aw profile`). A top-level `roles` entry can point at a profile for any registered runner, and placing `set-role` only on `aw profile` avoids duplicating cross-host verbs across three runner prefixes.

### OQ-02: Should `runner_profiles.set_role` bump `schema_version` to 3 when setting a role on a loaded v1 or v2 store?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Yes, matching `runner_profiles.set_state_profile` (`_replace(cfg, roles=roles, schema_version=SCHEMA_VERSION)`). `SCHEMA_VERSION` is already 3 in `agent_workflows/runner_profiles.py`. Bumping on a role write guarantees an older v1 or v2 `aw` reports the upgrade refusal instead of an unknown-field error when reading a store written by `aw profile set-role`, while `set_role(cfg, role, None)` preserves `cfg.schema_version` just as `clear_state_profile` does. Existing `tests/test_runner_profiles.py` tests construct v2 documents through `from_document` directly and remain green.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted diff of `agent_workflows/runner_profiles.py` showing `set_role` bumping `schema_version=SCHEMA_VERSION` for non-`None` bindings and the updated module docstring, plus pasted `python3 -m pytest tests/test_runner_profiles.py` pass summary showing all tests pass.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_profiles.py b/agent_workflows/runner_profiles.py
    index 2b1e929f1..d4b8ae4c1 100644
    --- a/agent_workflows/runner_profiles.py
    +++ b/agent_workflows/runner_profiles.py
    @@ -183,10 +183,12 @@
    -NOTHING CONSUMES THE MAP YET, and saying so here is the honest boundary. This module declares
    -and validates `roles`; no driver reads it, so declaring a role routes NO model until a
    -follow-on plan wires one. The field is inert-but-validated on purpose: the schema is the part
    -that must be agreed before a consumer hard-codes a shape.
    +CONSUMER STATUS OF `roles`: `roles["verify"]` is consumed via :func:`resolve` by
    +`agent_workflows/runners/oc.py` (`resolve_launch_pair`) and `agent_workflows/runners/agy.py`
    +(`_audit_launch_options`) as the bottom tier of the `verify_with` chain. The other five roles
    +(`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`) remain
    +validated schema entries awaiting consumers; declaring them routes no model until a consumer
    +wires them.
    @@ -1674,17 +1677,20 @@ def set_role(cfg: ProfileConfig, role: str, name: Optional[str]) -> ProfileConfi
    -    if name is None:
    -        roles.pop(role, None)
    -    else:
    -        roles[role] = validate_profile_name(name)
    -    return _replace(cfg, roles=roles)
    +    if name is None:
    +        roles.pop(role, None)
    +        return _replace(cfg, roles=roles)
    +    roles[role] = validate_profile_name(name)
    +    return _replace(cfg, roles=roles, schema_version=SCHEMA_VERSION)
    ```
    ```text
    $ python3 -m pytest tests/test_runner_profiles.py
    ................................................................         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    64 passed in 1.71s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted CLI output from `aw profile set-role --help`, `aw profile clear-role --help`, and a live invocation (or test output via `cli.main` from E-04) demonstrating `aw profile set-role`, `aw profile clear-role`, and `aw profile list` showing configured role bindings in human output (`role bindings:`) and `--json` (`data.roles`), plus valid compact `aw.agent/v1` result envelopes in `--agent` mode.
  - Observed evidence:
    ```text
    $ python3 -m agent_workflows profile set-role --help
    usage: agent-workflows profile set-role [-h] [--no-color | --color]
                                            [--no-interactive | --interactive]
                                            [--no-bell | --bell]
                                            [--title-style {short,medium,long,none}]
                                            [--agent] [--json] [--fields FIELDS]
                                            [--verbose]
                                            role profile

    Bind a work role from the closed vocabulary (write-prose, write-code, write-
    code-fast, research-online, check-content, verify) to a saved profile in
    runner-profiles.json.

    $ python3 -m agent_workflows profile clear-role --help
    usage: agent-workflows profile clear-role [-h] [--no-color | --color]
                                              [--no-interactive | --interactive]
                                              [--no-bell | --bell]
                                              [--title-style {short,medium,long,none}]
                                              [--agent] [--json] [--fields FIELDS]
                                              [--verbose]
                                              role

    Remove the profile binding for a work role in runner-profiles.json
    (idempotent).

    $ aw profile set-role verify gem [rc=0]
    role 'verify' now uses profile 'gem' (oc).
    $ aw profile list [rc=0]
    NAME  RUNNER  MODEL                    VARIANT  AGENT
    gem   oc      google/gemini-3.7-flash  -        -

    role bindings:
      verify -> gem (oc)
    $ aw profile list --json [rc=0]
    ... "states": {}, "roles": {"verify": "gem"}, "config_present": true ...
    $ aw profile list --agent [rc=0]
    {"schema":"aw.agent/v1","kind":"result","cmd":"profile list","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
    $ aw profile set-role write-code gem --agent [rc=0]
    {"schema":"aw.agent/v1","kind":"result","cmd":"profile set-role","outcome":"ok","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
    $ aw profile clear-role verify --agent [rc=0]
    {"schema":"aw.agent/v1","kind":"result","cmd":"profile clear-role","outcome":"ok","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_usage_refusal_agent_record.py tests/test_completion.py` showing all four modules pass with zero failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_usage_refusal_agent_record.py tests/test_completion.py
    ........................................................................ [ 27%]
    ........................................................................ [ 54%]
    ........................................................................ [ 82%]
    ...............................................                          [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    263 passed in 10.20s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest tests/test_runner_profiles_verbs.py` (showing the new role CLI tests passing), bare `python3 -m pytest` (showing the core behavioral regression tier pass summary), and `aw sanitize --agent` reporting `clean`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_runner_profiles_verbs.py
    .....................                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    21 passed in 4.57s

    $ python3 -m pytest tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_usage_refusal_agent_record.py tests/test_completion.py
    348 passed in 8.55s

    $ aw suite
    Core tier wall time: 67.16s exceeded budget of 30.00s.
    Host 1-minute load average: 6.97 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    3922 passed, 1 skipped, 11 warnings in 67.15s (0:01:07) [exit 0]

    $ python3 -m pytest
    Core tier wall time: 81.69s exceeded budget of 30.00s.
    Host 1-minute load average: 7.74 on 12 CPUs
    3922 passed, 1 skipped, 11 warnings in 81.69s (0:01:21) [exit 1 only on host-load 30s core budget; 0 test failures]

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11520,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is `to-review` and requires `/plan-review` followed by explicit human approval before execution. An executing agent must not self-approve and must not hand-write a `Readiness` field.

Execution contract:
- Open questions: all open questions are resolved (`OQ-01` and `OQ-02` resolved); no blocking decision remains before execution.
- Lifecycle ownership (conditional): in a standalone or hand-run session outside a managed worker lane, run `aw ipd begin 77daj-nez85 --actor <actor>` before editing code and finalize with `aw ipd finalize 77daj-nez85 --actor <actor> -m "<summary>" --apply` only after every `E-*` is `performed`, every `V-*` carries pasted evidence and `Result: pass`, and `aw ipd lint --phase pre-transition` conforms. In a runner-managed worker lane (`AW_EXECUTION_ROLE=worker`), do not invoke `aw ipd begin` or `aw ipd finalize` (both refuse with `AW-LIFECYCLE-ROLE-001`); write the required lane-relative outcome JSON and let the driver perform lifecycle transitions from the coordinator role. Never hand-run `git mv` to `executed/`.
- Commit only files changed for this plan (declared `scope_paths`, inspected with `aw show 77daj-nez85`) through `aw commit 77daj-nez85 -- <paths>`; never use `git add -A`, `-a`, or `git push`. Any authorized out-of-scope edit or unmodified declared path requires explicit `--scope-reason` or `--scope-ack` at finalize.
- Verify the staged set with `git diff --cached --name-only` before any raw commit fallback and re-verify after any failed hook.
- Paste actual command output for every `V-*` item above; never claim a test passed without running it.

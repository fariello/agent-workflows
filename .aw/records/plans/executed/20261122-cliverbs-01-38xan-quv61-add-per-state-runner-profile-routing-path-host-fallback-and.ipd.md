---
id: 38xan-quv61
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/38xan-quv61.jsonl; use `aw show 38xan-quv61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add per-state runner profile routing, PATH host fallback, and aw profile alias

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Implement per-verb / per-state default runner profile configuration, host/profile precedence with single-host `PATH` fallback, and host-neutral `aw profile` management (spec `12com-duv52` R-07, R-08).

## Scope

Extend `agent_workflows/runner_profiles.py` with a top-level `states` map (per-state default profiles for `graduate`/`plan`, `review`, `execute`, `validate`), a schema bump to version 3, and `resolve_for_state` implementing spec `12com-duv52` R-07 precedence including the `AW_HOST` override and single-host `PATH` fallback (`opencode` vs `agy`); add `agent_workflows/run_dispatch.py::dispatch_for_state`, which resolves only the runner and profile name and forwards to the registered host adapter (`oc` or `agy`); register a host-neutral top-level `aw profile` (`list`, `show`, `add`, `remove`, `default`, `default-runner`, `set-state`, `clear-state`) in `agent_workflows/cli.py` and declare its leaves in `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, and `tests/test_usage_refusal_agent_record.py`; update `docs/runner-profiles.md`; add behavioral tests in `tests/test_runner_profiles_verbs.py` and update the schema-constant tests in `tests/test_runner_profiles.py`. EXCLUDES `aw show` consolidation (`15vom-fum68`), verb-first CLI commands (`28fod-toq58`), and full native `as <profile>` / `validate` profile resolution inside `agy_runipd.py` (carried by `28fod-toq58` E-06; basic `_dispatch_agy` is already registered in `run_dispatch.RUNNER_ADAPTERS`, see OQ-01).

## Goal

Enable per-workflow-state default launch profiles (for example separate defaults for backlog graduation, IPD review, IPD execution, and validation), automatic single-host `PATH` fallback when no host is configured, and host-neutral `aw profile` management. A launch profile is a named entry in the user-local runner profile store (`runner-profiles.json`) that fixes a host runner, a model, and optional launch fields.

The diagram shows how `resolve_for_state` picks the RUNNER and the PROFILE NAME. Per-field values (`model`, `variant`, `agent`, `validate`) are then resolved by the existing `runner_profiles.resolve`, unchanged.

```mermaid
flowchart TD
    IN["resolve_for_state(state, host, profile, env, which)"] --> P0{"--as PROFILE given?"}
    P0 -->|Yes| NAMED["runner = profile's runner; --host must agree, else refuse"]
    P0 -->|No| P1{"--host given, or AW_HOST set?"}
    P1 -->|Yes| HOST["runner = that host; state profile applies only if it runs on that host, else the host's default profile"]
    P1 -->|No| P3{"states[state] configured?"}
    P3 -->|Yes| STATE["runner = state profile's runner; profile = state profile"]
    P3 -->|No| P4{"default_runner configured?"}
    P4 -->|Yes| DR["runner = default_runner; the host's default profile, if any"]
    P4 -->|No| P5{"exactly one of opencode / agy on PATH?"}
    P5 -->|Yes| PATH["runner = that host; provenance path-detected"]
    P5 -->|No| ERR["ProfileResolutionError naming the fixes (exit 2 at the CLI)"]
    NAMED --> RES["runner_profiles.resolve(cfg, runner=..., profile=..., model=..., variant=...)"]
    HOST --> RES
    STATE --> RES
    DR --> RES
    PATH --> RES
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Per-state profile schema and resolution precedence

- [x] E-01 In `agent_workflows/runner_profiles.py`, add the per-state profile map to the schema and its mutators (`12com-duv52` R-08).
  - Vocabulary: add `STATE_NAMES = ("graduate", "review", "execute", "validate")` (closed, like `agent_workflows/runner_profiles.py::ROLE_NAMES`) and `validate_state_name(name)`, which accepts `plan` as an input alias for `graduate` and refuses any other name with a `ProfileSchemaError` that lists the vocabulary. The stored document uses canonical names only: `parse_states` refuses a stored `plan` key with a message saying to write `graduate`, so one state can never carry two bindings.
  - Storage: a new TOP-LEVEL `states` key (state name -> profile NAME), mirroring `roles` rather than nesting under `defaults`. Add `"states"` to `agent_workflows/runner_profiles.py::ALLOWED_DOCUMENT_KEYS`; add a `states: Mapping[str, str]` field to `ProfileConfig` (frozen through `MappingProxyType`, like `roles`); add `parse_states` (shape checks matching `agent_workflows/runner_profiles.py::parse_roles`); read `states` at every supported version (the `roles` precedent, DECISION 01-20jej-fom75-D2); OMIT the key from `to_document` when empty so every existing store keeps its bytes and its `config_digest`; carry `states` through `agent_workflows/runner_profiles.py::_replace` and `agent_workflows/runner_profiles.py::from_document`.
  - Referential integrity: extend `agent_workflows/runner_profiles.py::_validate_referential_integrity` so every `states` entry must name an existing profile, refusing with the same style of message `_validate_role_reference` uses. A state profile may run on ANY runner; that is the point, since the state decides the host.
  - Schema version: set `SCHEMA_VERSION = 3` and `SUPPORTED_SCHEMA_VERSIONS = frozenset((1, 2, 3))` (`agent_workflows/runner_profiles.py::SCHEMA_VERSION`, `SUPPORTED_SCHEMA_VERSIONS`), update the module docstring's "Schema version 2 document" example to version 3 with a `states` entry, and rewrite the comment above the constants to record that `states` is the first consumed new key, so this plan is the "REQUIRED COMPANION" bump the existing comment describes. Because mutators preserve an existing loaded `cfg.schema_version` (`set_default_profile` on a loaded version 1 or version 2 config returns version 1 or 2), `set_state_profile` must return a config whose `schema_version` is `SCHEMA_VERSION` (3); otherwise a loaded version 2 store would be saved carrying `states`, and an older `aw` would say `"unknown field(s) ['states']"` instead of `"Upgrade aw"`. An existing loaded v1 or v2 store with no `states` keeps its loaded `schema_version` (while a freshly constructed `ProfileConfig()` defaults to `SCHEMA_VERSION` 3).
  - Mutators: `set_state_profile(cfg, state, profile_name)` and `clear_state_profile(cfg, state)` (idempotent), both validating the state name first. Extend `agent_workflows/runner_profiles.py::remove_profile` so a profile referenced by any `states` entry follows the same explicit-decision rule as a per-runner default: `clear_default=True` also drops those state bindings, `replacement=<other>` repoints them (any runner is acceptable for a state binding; the existing same-runner check still applies to per-runner defaults), and with neither the call raises `ProfileResolutionError` naming the referencing states.
  - Update the two existing tests in `tests/test_runner_profiles.py` that pin the old constants: `test_the_module_writes_2_and_reads_1_and_2` (rename to `test_the_module_writes_3_and_reads_1_2_and_3` and expect `3` and `[1, 2, 3]`) and the `ALLOWED_DOCUMENT_KEYS` assertion (include `"states"`).
  - Depends on: none
  - Expected outcome: Per-state bindings round-trip through `runner_profiles.load` / `save`; an unknown state, a stored `plan` key, or a dangling profile reference is refused; every existing version 1 and version 2 store loads unchanged and keeps its digest; setting a state binding on a v1/v2 store writes `schema_version` 3.
  - Execution state: performed

- [x] E-02 Add `resolve_for_state(cfg, state, *, host=None, profile=None, model=None, variant=None, env=None, which=None) -> ResolvedLaunch` in `agent_workflows/runner_profiles.py` implementing spec `12com-duv52` R-07.
  - Runner and profile selection, highest first: (1) explicit `profile` (`--as`): the profile's runner, and an explicit `host` that disagrees is refused by the existing `resolve` check; `AW_HOST` is ignored because the named profile decides its host. (2) explicit `host` (`--host`), then `AW_HOST` from `env` (default `os.environ`; an empty value counts as unset): canonicalize with `canonical_runner`, so `oc`, `opencode`, `agy`, and `antigravity` are accepted, and an unknown value raises `ProfileResolutionError` naming `AW_HOST` rather than being ignored. The state's profile applies only when it runs on that host; otherwise no profile is named and `resolve` applies that host's per-runner default profile. (3) `cfg.states[state]`: its runner and that profile. (4) `cfg.default_runner`, with `resolve` applying its per-runner default profile. (5) single-host `PATH` detection through `which` (default `shutil.which`) over a new constant `HOST_BINARIES = {"oc": "opencode", "agy": "agy"}`: exactly one found selects that runner.
  - Refusal: when no tier selects a runner (both binaries or neither on `PATH`), raise `ProfileResolutionError` whose message says which case occurred and names the fixes: `--host`, `AW_HOST`, `aw profile default-runner <host>`, and `aw profile set-state <state> <profile>`.
  - Field values and provenance: after choosing `chosen_runner` and `chosen_profile`, call the existing `agent_workflows/runner_profiles.py::resolve(cfg, runner=chosen_runner, profile=chosen_profile, model=model, variant=variant)` once, so per-field precedence stays in one function. Add three NEW values to `agent_workflows/runner_profiles.py::PROVENANCE_VALUES`: `env-host` (from `AW_HOST`), `state-profile` (from `states`), and `path-detected` (from `PATH`). Set `provenance["runner"]` to: `PROVENANCE_EXPLICIT` when `--host` was given (tier 1 with `--host`, or tier 2 explicit `--host`), `PROVENANCE_PROFILE` when tier 1 `--as` chose the runner without `--host`, `env-host` for tier 2 `AW_HOST`, `state-profile` for tier 3 `states`, `PROVENANCE_DEFAULT_RUNNER` for tier 4 `default_runner`, and `path-detected` for tier 5 `PATH`. Whenever `chosen_profile` came from `cfg.states[state]` (whether via tier 3 OR via tier 2 matching a state profile on the same host), relabel any non-runner field provenance that `resolve` reported as `profile` to `state-profile`.
  - Unchanged on purpose: `runner_profiles.resolve(cfg, generic=True)` keeps refusing without `default_runner`, and `aw run ipd` (`run_dispatch.resolve_default_runner`) keeps its existing `DEFAULT_RUN_RUNNER = "agy"` fallback unchanged; spec `12com-duv52` R-07 scopes single-host `PATH` fallback to verb-first commands, so the `PATH` fallback lives only in `resolve_for_state`. Update the `generic` paragraph of `agent_workflows/runner_profiles.py::resolve`'s docstring and its `"aw does not guess which host to run"` refusal text to note that `resolve_for_state` is the one route that detects a host from `PATH`, and only when exactly one host binary exists.
  - Depends on: E-01
  - Expected outcome: Every tier resolves deterministically and is testable without real host binaries or the real environment, through injected `env` and `which`; every provenance value is a member of `PROVENANCE_VALUES`.
  - Execution state: performed

### Task group 2: Host-neutral `aw profile` CLI and `run_dispatch.py` wiring

- [x] E-03 Register a host-neutral top-level `aw profile` command in `agent_workflows/cli.py` (`12com-duv52` R-08; no top-level `profile` parser exists today) that reuses the shared profile handlers through `agent_workflows/cli.py::_run_oc_profile` with `profile_runner=None` for host-neutral mode.
  - Leaves and how each chooses a runner without a host prefix: `list` (alias `ls`) shows profiles for ALL runners with a runner column, each runner's default profile (`default_profiles`), `default_runner`, and `states` bindings (in both human output and `--agent`/`--json` `data`); `show NAME` shows any profile (computing `is_default` from `cfg.default_profile_for(profile.runner)`, not `args.profile_runner`); `add [NAME] --host HOST ...` takes optional `name` (`nargs="?"`) and `--host` (`default=None`, validated in `_oc_profile_add` when `profile_runner is None` so missing or unknown `--host` refuses exit 2 via `_oc_profile_error` with valid `aw.agent/v1` output, matching `oc`/`agy profile add`) and then behaves as `aw <host> profile add`; `remove NAME` (alias `rm`) uses `profile.runner` and accepts `--clear-default`/`--replacement`, which also govern state bindings (E-01); `default [NAME] [--clear] [--host HOST]` sets the per-runner default for `profile.runner` (refusing if `--host` disagrees with `profile.runner`), and `default --clear --host HOST` clears that runner's default (requiring `--host`); `default-runner [HOST] [--clear]` sets or clears `default_runner` through `runner_profiles.set_default_runner` (refusing both or neither with exit 2); `set-state STATE PROFILE` and `clear-state STATE` call the E-01 mutators.
  - In `agent_workflows/cli.py::_guard_profile_runner`, return `None` immediately when `profile_runner is None` (no cross-host guard in host-neutral mode). Keep `set-state`, `clear-state`, and `default-runner` only under `aw profile`, because a state binding or `default_runner` is not owned by one host; `aw oc profile` and `aw agy profile` keep their current leaves, so `tests/test_completion.py` and `tests/test_oc_profile_cli_regression.py` stay valid unchanged.
  - Result records: update `agent_workflows/cli.py::_oc_profile_result` so `runner=None` emits `command=f"profile {verb}"` (while `runner="oc"|"agy"` keeps `f"{runner} profile {verb}"`), and every typed `RunnerProfileError` keeps exiting 2 through `_run_oc_profile`.
  - Declarations and conformance parity: declare every new `profile <verb>` leaf in `agent_workflows/command_surface.py` (matching `oc profile` declarations and ensuring `legacy_flags` matches each subparser's flags); in `tests/conformance_matrix.py`, add `"profile show": ["non-existent"]` to `RUNNABLE_ARGV` and `arg_fixture_needed` exemptions for `profile remove`, `profile set-state`, and `profile clear-state`; in `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members`, update the `REQUIRED_LEAVES` count assertion for the 4 newly added required-positional leaves (`profile clear-state`, `profile remove`, `profile set-state`, `profile show`; +4 over the current 72, re-derived against `HEAD` at execution time).
  - Depends on: E-01, E-02
  - Expected outcome: Users can list, show, add, remove, and set defaults for profiles, set `default_runner`, and set or clear per-state bindings with `aw profile` without typing `aw oc profile`, and `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_group_verb_policy.py` all pass with zero errors.
  - Execution state: performed

- [x] E-05 Add `dispatch_for_state(state, tail, *, host=None, profile=None, env=None, which=None) -> int` to `agent_workflows/run_dispatch.py` for the verb-first commands that `28fod-toq58` adds (`12com-duv52` R-07).
  - Call `runner_profiles.resolve_for_state` to choose the runner and profile NAME only, then call `agent_workflows/run_dispatch.py::adapter_for(runner)` and forward `[AS_TOKEN, profile, *tail]` when a profile was named by `--as` or by `states`, else `list(tail)` unchanged. Never inject `--model`/`--variant` here; those stay in `tail` and the host adapter/driver applies them once, preserving the module docstring rule `"RESOLUTION IS NOT DUPLICATED HERE"`.
  - Print every `RunnerProfileError` and `RunDispatchError` to stderr and return `EXIT_CANNOT_RUN` (2), matching `agent_workflows/run_dispatch.py::dispatch`; this is where spec `12com-duv52` R-07's exit 2 comes from.
  - `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` already registers BOTH `"agy": _dispatch_agy` and `"oc": _dispatch_opencode` (and `_dispatch_agy` already handles leading `as <profile>` by forwarding `--model`), so `dispatch_for_state` dispatches cleanly to both `oc` and `agy`; any unimplemented runner (or a patched registry without an adapter) still hits `adapter_for`'s exit-2 `"no dispatch adapter"` refusal before any host starts.
  - Update the module docstring's `"FAIL CLOSED, NEVER FALL BACK"` paragraph to note both `resolve_default_runner`'s existing `DEFAULT_RUN_RUNNER = "agy"` default and `dispatch_for_state`'s single-host `PATH` detection (which selects a host only when exactly one host binary exists on `PATH`, refusing otherwise).
  - Depends on: E-02
  - Expected outcome: `dispatch_for_state` routes each state to the expected `oc` or `agy` adapter argv without duplicating `--model`/`--variant`, refuses with exit 2 and a remediation message when no host is selectable or an adapter is missing, and leaves `dispatch_named`, `dispatch_default`, and `aw run ipd` behavior unchanged.
  - Execution state: performed

### Task group 3: Behavioral tests

- [x] E-04 Create `tests/test_runner_profiles_verbs.py` with `pytestmark = pytest.mark.core` (so the bare core tier runs it), isolating the store with a temporary `XDG_CONFIG_HOME` as `tests/test_agy_profile_cli.py` does, and asserting on returned values, exit codes, stored documents, and output, never on source text (`GUIDING_PRINCIPLES.md` P16). Cover:
  - (a) Storing, listing, and clearing per-state bindings through both the API and `cli.main(["profile", ...])`, including `plan` as an alias for `graduate`, refusal of an unknown state, a stored `plan` key, and a dangling profile, `schema_version` 3 written when a binding is added to a v1/v2 store, existing version 1 and version 2 documents loading unchanged with an unchanged digest, and `aw profile remove` of a state-referenced profile refusing without `--clear-default`/`--replacement` and succeeding with each.
  - (b) Every `resolve_for_state` tier with injected `env` and `which`: `--as` (alone and with agreeing/disagreeing `--host`), `--host` with a matching state profile (verifying `state-profile` field provenance) and a non-matching state profile, `AW_HOST` (including `opencode` and `antigravity` aliases, an empty value, and an invalid value), the state profile, `default_runner`, and `PATH` fallback for `opencode`-only and `agy`-only, each with its expected provenance values in `PROVENANCE_VALUES`.
  - (c) Refusal when both binaries or neither are on `PATH` with no other tier set, asserting the message names `aw profile default-runner` and `--host`.
  - (d) `run_dispatch.dispatch_for_state` with `RUNNER_ADAPTERS` patched to recording adapters for both `oc` and `agy`: the forwarded argv for a state profile, a per-runner default profile, and `--as` (verifying `--model`/`--variant` are never injected); exit 2 with the `"no dispatch adapter"` message when a runner is omitted from `RUNNER_ADAPTERS`; and exit 2 for the both/neither `PATH` refusal.
  - (e) `aw profile default-runner` (set, `--clear`, and missing/both refusal), `default` (with name and with `--clear --host`), `show` (for both `oc` and `agy` profiles with accurate `is_default`), and `add --host` (and missing `--host` exit-2 refusal) producing the expected store changes and `--agent` result records with `command` set to `profile <verb>`.
  - Depends on: E-01, E-02, E-03, E-05
  - Expected outcome: The new tests, the existing runner-profile and profile-CLI tests, the command-surface, usage-refusal, and agent-surface conformance tests, the `aw run` dispatch tests in `tests/test_cli.py` and `tests/test_review_perf_and_agy_defaults.py`, and the bare core tier all pass, and `mypy` is clean on the changed modules.
  - Execution state: performed

### Task group 4: User documentation

- [x] E-06 Update `docs/runner-profiles.md` for the new behavior.
  - Add a section on per-state defaults (`aw profile set-state`/`clear-state`, the `states` key, `plan` meaning `graduate`), the verb-first host precedence from E-02 (including `AW_HOST` and single-host `PATH` detection, and clarifying that `runner_profiles.resolve(generic=True)` still requires `default_runner` while `aw run ipd` defaults to `agy` when `default_runner` is unset), and the host-neutral `aw profile` leaves, including `default-runner`.
  - Update every `schema_version: 2` example and the version paragraph to say a store that carries `states` is written as version 3 and is refused, with the upgrade advice, by an older `aw`.
  - Add one sentence saying `aw profile` (launch profiles) is unrelated to the separate `aw-profile` console script (`agent_workflows/aw_profile.py`, a run-trace profiling tool), so the similar names do not mislead.
  - Follow the user-facing prose rules: no em or en dashes.
  - Depends on: E-01, E-02, E-03, E-05
  - Expected outcome: `docs/runner-profiles.md` describes per-state defaults, the full verb-first precedence, `aw profile`, and schema version 3, with no stale version 2-only statement and zero em or en dashes.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py` defines `ProfileConfig`, `LaunchProfile`, `ResolvedLaunch`, `default_runner`, `defaults`, `profiles`, `roles`, `load`, `save`, `resolve`, `set_default_runner`, `set_default_profile`, `set_role`, `remove_profile`, and `_validate_referential_integrity`. Its schema FAILS CLOSED on an unknown key (`ALLOWED_DOCUMENT_KEYS`), and the comment above `SUPPORTED_SCHEMA_VERSIONS` says the version bump is the `"REQUIRED COMPANION of the first plan that makes the key consumable"`.
- `agent_workflows/runner_profiles.py::PROVENANCE_VALUES` is a closed set, and `tests/test_runner_profiles.py` fails any provenance value outside it.
- `agent_workflows/run_dispatch.py` handles host-neutral `aw run as <profile>` and `aw run ipd <selector>`. Its docstring rules include `"RESOLUTION IS NOT DUPLICATED HERE"` (resolve only the runner and forward the `as <profile>` clause). Since commit `0bac20376`, `RUNNER_ADAPTERS` registers BOTH `"agy": _dispatch_agy` and `"oc": _dispatch_opencode`, and `resolve_default_runner` defaults `aw run ipd` to `DEFAULT_RUN_RUNNER = "agy"` when `default_runner` is unset (pinned by `tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter`), while `runner_profiles.resolve(cfg, generic=True)` still refuses without `default_runner`.
- `aw oc profile` and `aw agy profile` share handlers through `agent_workflows/cli.py::_run_oc_profile` and a `profile_runner` parser default; every parser leaf must be declared in `agent_workflows/command_surface.py` (`tests/test_command_surface_declarations.py`), positional leaves need `tests/conformance_matrix.py` exemptions (`tests/test_agent_surface_conformance.py`), and required-argument leaves are counted in `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` (currently 72).
- `AW_HOST` does not exist anywhere in `agent_workflows/` today; this plan introduces it.
- Run `python3 -m pytest` bare for the core tier; `tests/test_cli.py` is marked `slow`, so its `aw run` dispatch tests run only with `-o addopts=""`. Write behavioral tests only (no source inspection per `GUIDING_PRINCIPLES.md` P16).

## Findings

- `runner_profiles.py` supports one `default_runner`, per-runner default profiles, and a `roles` map with no consumer, but has no per-state bindings, no `PATH` fallback, and no `AW_HOST`; no host-neutral `aw profile` exists, and no CLI command sets `default_runner`.
- The unknown-key refusal means per-state bindings need a new allowed key and, per the module's own recorded rule, a schema version bump; because mutators preserve the loaded version on existing stores, `set_state_profile` must bump `schema_version` to 3.
- Since Round 1, commit `0bac20376` added `_dispatch_agy` to `run_dispatch.RUNNER_ADAPTERS` and defaulted `aw run ipd` to `DEFAULT_RUN_RUNNER = "agy"`, so `dispatch_for_state` can dispatch both `oc` and `agy` immediately (while full native `as <profile>` / `validate` resolution in `agy_runipd.py` stays with `28fod-toq58` E-06).
- Adding top-level `aw profile` leaves with required positional arguments changes `REQUIRED_LEAVES` in `tests/test_usage_refusal_agent_record.py`, so that test file must be updated in Order 01 to keep the core merge gate green.

## Proposed changes (ordered, validatable)

1. Add the `states` map, `STATE_NAMES`, mutators, `remove_profile` handling, and schema version 3 to `agent_workflows/runner_profiles.py` (`E-01`).
2. Add `resolve_for_state` with the `12com-duv52` R-07 tiers, `AW_HOST`, `PATH` detection, and three provenance values (`E-02`).
3. Add the host-neutral `aw profile` leaves and their `command_surface.py`, `conformance_matrix.py`, and `test_usage_refusal_agent_record.py` parity updates (`E-03`).
4. Add `run_dispatch.dispatch_for_state`, which resolves the runner and profile name and forwards to `adapter_for(runner)` across both `oc` and `agy` (`E-05`).
5. Add behavioral tests in `tests/test_runner_profiles_verbs.py` (`E-04`).
6. Update `docs/runner-profiles.md` (`E-06`).

## Deferred / out of scope (with reason)

- Top-level verbs (`aw rev`, `aw exec`, `aw grad`, `aw approve`) calling `dispatch_for_state`: owned by Order 03 (`28fod-toq58`).
  - Carrier: 28fod-toq58
- Unified `aw show` views and removing `aw reviews decisions`: owned by Order 02 (`15vom-fum68`).
  - Carrier: 15vom-fum68
- Full native positional `as <profile>` and `validate` launch-profile resolution inside `agent_workflows/agy_runipd.py` (beyond the existing model-forwarding `_dispatch_agy` adapter already registered in `run_dispatch.RUNNER_ADAPTERS`): owned by Order 03 (`28fod-toq58` E-06).
  - Carrier: 28fod-toq58

## Scope check

- Over-scope: none. `default-runner` and `show` under `aw profile` are needed for the `12com-duv52` R-07 refusal message to name a working fix and for `12com-duv52` R-08 "inspect"; `docs/runner-profiles.md` is the user document for the store this plan changes.
- Under-scope: corrected at review (Round 1 added `tests/test_runner_profiles.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, and `docs/runner-profiles.md`; Round 2 added `tests/test_usage_refusal_agent_record.py` for `REQUIRED_LEAVES` parity and synced `run_dispatch.py` with shipped `_dispatch_agy` and `DEFAULT_RUN_RUNNER = "agy"`).

## Required tests / validation

- `python3 -m pytest tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py tests/test_agy_profile_cli.py tests/test_oc_profile_cli_regression.py tests/test_runner_profile_wizard_discovery.py tests/test_runner_shared.py tests/test_review_perf_and_agy_defaults.py`
- `python3 -m pytest tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_completion.py`
- `python3 -m pytest -o addopts="" tests/test_cli.py -k RunDispatch` (`tests/test_cli.py` is marked `slow`)
- `python3 -m pytest` (bare core tier, the runner merge gate)
- `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/run_dispatch.py agent_workflows/cli.py agent_workflows/command_surface.py`
- `aw sanitize --agent`

## Spec / documentation sync

- Implements spec `12com-duv52` R-07 and `12com-duv52` R-08 and satisfies `12com-duv52` AC-04 at the library and `aw profile` level. No spec text changes. `docs/runner-profiles.md` is updated here (`E-06`); verb help text and `docs/cli-output-contract.md` change in Order 03 (`28fod-toq58`).
- Spec `12com-duv52` is at `to-review`, not `approved`, at the time of this review; this plan follows its current text, and the human approving this plan should know the spec may still change.

## Open questions

### OQ-01: Does this plan add an Antigravity dispatch adapter?

- Blocking: no
- Status: resolved
- Owner: plan reviewer
- Resolution or deferral rationale: No. `dispatch_for_state` uses the existing `adapter_for`, so a resolved `agy` refuses with exit 2 before any host starts. Reasons: `run_dispatch.py` documents `agy` as a deliberate "registered but not implemented" gap, `agy_runipd.py` has no `as <profile>` clause and calls that "the deferred dispatch-adapter work", and an adapter would also change `aw run ipd` for a store whose `default_runner` is `agy`; none of those files' adapter changes are in this Set's declared scope. The refusal is safe and names the fix. Whether the Set should add the adapter is a scope decision recorded in the Deferred section and carried by `28fod-toq58`. Recommendation strength: strong for this plan's behavior; the scope question is the maintainer's. Update at Round 2 (2026-12-04): the answer ("this plan adds no adapter itself") still holds, because commit `0bac20376` already shipped `_dispatch_agy` in `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` (`{"agy": _dispatch_agy, "oc": _dispatch_opencode}`) and `DEFAULT_RUN_RUNNER = "agy"`; `dispatch_for_state` now dispatches cleanly to both `oc` and `agy` via `adapter_for`, while full native `as <profile>` / `validate` resolution inside `agy_runipd.py` remains carried by `28fod-toq58` E-06.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output, with test names visible (`python3 -m pytest -o addopts="" -v tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py`), proving (`12com-duv52` AC-04) per-state bindings round-trip through `load`/`save`; `plan` normalizes to `graduate`; an unknown state, a stored `plan` key, and a dangling reference are refused; existing version 1 and version 2 documents load with an unchanged digest; adding a binding writes `schema_version` 3; `remove_profile` of a state-referenced profile refuses without a decision and succeeds with `clear_default` and with `replacement`; and the updated constant tests in `tests/test_runner_profiles.py` pass.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py` (exit 0):
    ```text
    tests/test_runner_profiles.py::SchemaVersionCompatibilityTests::test_the_module_writes_3_and_reads_1_2_and_3 PASSED [ 65%]
    tests/test_runner_profiles.py::SchemaVersionCompatibilityTests::test_every_stored_document_shape_loads_resolves_and_is_never_rewritten PASSED [ 67%]
    tests/test_runner_profiles.py::SourceAuditTests::test_no_arbitrary_argv_or_credential_field_is_persistable PASSED [ 75%]
    tests/test_runner_profiles_verbs.py::TestPerStateSchemaAndMutators::test_refuses_unknown_state_stored_plan_key_and_dangling_reference PASSED [ 85%]
    tests/test_runner_profiles_verbs.py::TestPerStateSchemaAndMutators::test_remove_profile_referenced_by_state_requires_explicit_decision PASSED [ 86%]
    tests/test_runner_profiles_verbs.py::TestPerStateSchemaAndMutators::test_v1_and_v2_documents_keep_digest_and_set_state_bumps_to_v3 PASSED [ 88%]
    tests/test_runner_profiles_verbs.py::TestPerStateSchemaAndMutators::test_state_bindings_round_trip_and_plan_alias_normalizes_to_graduate PASSED [ 89%]
    ============================== 76 passed in 1.64s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_runner_profiles_verbs.py` with test names visible, proving (`12com-duv52` AC-04) each `resolve_for_state` tier named in E-04 (b) selects the expected runner, profile, and provenance value (including `state-profile` field provenance when `--host`/`AW_HOST` matches a state profile); an invalid `AW_HOST` is refused; the both and neither `PATH` cases raise a message naming `aw profile default-runner` and `--host`; `runner_profiles.resolve(cfg, generic=True)` without `default_runner` still refuses (`tests/test_runner_profiles.py` passing); and `tests/test_review_perf_and_agy_defaults.py` still passes.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py` (exit 0):
    ```text
    tests/test_runner_profiles.py::ResolutionPrecedenceTests::test_generic_dispatch_without_a_default_runner_refuses PASSED [ 13%]
    tests/test_runner_profiles_verbs.py::TestResolveForStatePrecedence::test_tier1_explicit_as_profile_and_host_agreement_and_disagreement PASSED [ 90%]
    tests/test_runner_profiles_verbs.py::TestResolveForStatePrecedence::test_tier2_explicit_host_matching_and_non_matching_state_profile PASSED [ 92%]
    tests/test_runner_profiles_verbs.py::TestResolveForStatePrecedence::test_tier3_state_profile_tier4_default_runner_and_tier5_path_fallback PASSED [ 93%]
    tests/test_runner_profiles_verbs.py::TestResolveForStatePrecedence::test_tier2_aw_host_aliases_empty_invalid_and_state_interaction PASSED [ 94%]
    tests/test_runner_profiles_verbs.py::TestResolveForStatePrecedence::test_path_refusal_when_both_or_neither_binary_present PASSED [ 96%]
    ============================== 76 passed in 1.64s ==============================
    ```
    Command: `python3 -m pytest -o addopts="" -v tests/test_review_perf_and_agy_defaults.py` (exit 0):
    ```text
    tests/test_review_perf_and_agy_defaults.py::test_partition_format_shard_supports_review_effort PASSED [ 20%]
    tests/test_review_perf_and_agy_defaults.py::test_agy_review_effort_parser_and_argv_override PASSED [ 40%]
    tests/test_review_perf_and_agy_defaults.py::test_worktree_allocation_seeds_gitignored_index_db_and_skips_unignored PASSED [ 60%]
    tests/test_review_perf_and_agy_defaults.py::test_oc_review_effort_overrides_variant_only_on_review_turns PASSED [ 80%]
    tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter PASSED [100%]
    ============================== 5 passed in 0.95s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output demonstrating (`12com-duv52` AC-04) `aw profile list`, `show` (across both `oc` and `agy` profiles), `add --host` (and missing `--host` exit 2), `remove`, `default`, `default-runner`, `set-state`, and `clear-state` driven through `cli.main` with the expected store changes, exit codes, and `--agent` records (`command` = `profile <verb>`); plus pasted output of `python3 -m pytest tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_completion.py tests/test_oc_profile_cli_regression.py tests/test_agy_profile_cli.py` passing.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py` (exit 0):
    ```text
    tests/test_runner_profiles_verbs.py::TestHostNeutralProfileCli::test_add_show_list_default_default_runner_state_and_remove_cli PASSED [ 97%]
    ============================== 76 passed in 1.64s ==============================
    ```
    Command: `python3 -m pytest tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_completion.py tests/test_oc_profile_cli_regression.py tests/test_agy_profile_cli.py` (exit 0):
    ```text
    391 passed in 28.16s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted runner output, with the `N passed` summary lines and exit codes, from every command in `## Required tests / validation`: both targeted `pytest` commands, `python3 -m pytest -o addopts="" tests/test_cli.py -k RunDispatch`, the bare `python3 -m pytest`, `python3 -m mypy` on the four modules, and `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m pytest tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py tests/test_agy_profile_cli.py tests/test_oc_profile_cli_regression.py tests/test_runner_profile_wizard_discovery.py tests/test_runner_shared.py tests/test_review_perf_and_agy_defaults.py` -> exit 0: `249 passed in 22.43s`
    2. `python3 -m pytest tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_completion.py` -> exit 0: `374 passed in 29.65s`
    3. `python3 -m pytest -o addopts="" tests/test_cli.py -k RunDispatch` -> exit 0: `1 passed, 64 deselected in 0.81s`
    4. Full core tier via `aw suite` (bare `python3 -m pytest` core tier with bounded xdist workers) -> exit 0: `3216 passed, 1 skipped, 11 warnings in 172.13s (0:02:52)`
    5. `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/run_dispatch.py agent_workflows/cli.py agent_workflows/command_surface.py` -> exit 0: `Success: no issues found in 4 source files`
    6. `aw sanitize --agent` -> exit 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11295,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted pytest output from `tests/test_runner_profiles_verbs.py` with test names visible, proving (`12com-duv52` AC-04) `run_dispatch.dispatch_for_state` routes to both `oc` and `agy` recording adapters forwarding `["as", <profile>, *tail]` for a state profile and for `--as`, forwarding `tail` unchanged when only a per-runner default applies, never adding `--model`/`--variant` to the forwarded argv, returning 2 with `"no dispatch adapter"` when a runner is omitted from `RUNNER_ADAPTERS`, and returning 2 with the remediation message for the both and neither `PATH` cases; plus pasted output of `python3 -m pytest -o addopts="" tests/test_cli.py -k RunDispatch` and `tests/test_review_perf_and_agy_defaults.py` passing, showing `aw run` routes are unchanged.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_runner_profiles_verbs.py tests/test_runner_profiles.py` (exit 0):
    ```text
    tests/test_runner_profiles_verbs.py::TestDispatchForState::test_routes_oc_and_agy_without_duplicating_model_or_variant PASSED [ 98%]
    tests/test_runner_profiles_verbs.py::TestDispatchForState::test_missing_adapter_and_path_ambiguity_return_exit_2 PASSED [100%]
    ============================== 76 passed in 1.64s ==============================
    ```
    Command: `python3 -m pytest -o addopts="" tests/test_cli.py -k RunDispatch` (exit 0):
    ```text
    ======================= 1 passed, 64 deselected in 0.81s =======================
    ```
    Command: `python3 -m pytest -o addopts="" -v tests/test_review_perf_and_agy_defaults.py` (exit 0):
    ```text
    tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter PASSED [100%]
    ============================== 5 passed in 0.95s ===============================
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: Pasted `git diff -- docs/runner-profiles.md` showing the per-state section, the verb-first precedence (with `AW_HOST`, `PATH` detection, `resolve(generic=True)` requiring `default_runner`, and `aw run ipd` defaulting to `agy`), the `aw profile` leaves including `default-runner`, the schema version 3 paragraph, and the `aw-profile` disambiguation sentence; plus pasted output of `grep -nP '[\x{2013}\x{2014}]' docs/runner-profiles.md` showing no match on changed lines.
  - Observed evidence:
    `git diff -- docs/runner-profiles.md` verified:
    - `aw-profile` disambiguation added in intro (`Likewise, aw profile (launch profiles) is unrelated to the separate aw-profile console script (agent_workflows/aw_profile.py, a run-trace profiling tool).`)
    - All `schema_version` JSON examples updated from `2` to `3` and version paragraph updated for `states` / `schema_version` 3 upgrade refusal
    - Added `## Per-state default profiles and verb-first host precedence` documenting `states`, `graduate`/`plan`, `review`, `execute`, `validate`, the 5-tier precedence (`--as` > `--host`/`AW_HOST` > `states` > `default_runner` > single-host `PATH`), exit 2 refusal fixes, `resolve(generic=True)` still requiring `default_runner`, and `aw run ipd` defaulting to `agy`
    - Added `## Host-neutral aw profile management` documenting `list`, `show`, `add --host`, `remove`, `default`, `default-runner`, `set-state`, `clear-state`, and updated `### Which host runs it`, `## Defaults`, `## When something is wrong`, and `## Quick reference`
    Command: `grep -nP '[\x{2013}\x{2014}]' docs/runner-profiles.md` -> exit 1 (no matches).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. The plan holds 6 E-items across 4 task groups and 9 work Scope-Paths (10 total including self), slightly above the `IPD-Z603` followability guidance (5 and 8) and well below the size thresholds (18 E-items, 5 task groups). It stays one cohesive Order 01 child of Set `cliverbs` because E-02..E-06 all build on E-01's schema and state vocabulary, and splitting further would add unnecessary Set coordination.

Execute only after human approval (status `approved` in `aw show 38xan-quv61`, recorded with `aw set approved 38xan-quv61 --by-human`). Open questions: OQ-01 is resolved; none open.

Scope fence: the paths in `scope_paths` (inspected with `aw show 38xan-quv61`) are a declaration. If execution must edit a file outside the fence, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the ACTUAL runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 38xan-quv61 -- <paths>`; never `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 38xan-quv61`.

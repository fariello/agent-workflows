---
id: 14yif-qoj11
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/14yif-qoj11.jsonl; use `aw show 14yif-qoj11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register Codex runner profiles, wizard discovery, and host dispatch

## Goal

Register `codex` as a first-class runner in `agent_workflows/runner_profiles.py`, `agent_workflows/runner_profile_wizard.py`, and `agent_workflows/run_dispatch.py`. Operators will be able to create Codex launch profiles with flat model slugs and reasoning `effort`, discover local Codex models interactively, and dispatch `aw run as`, `aw run ipd`, `aw review`, `aw exec`, and `aw plan` to `agent_workflows/runners/codex.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Register `codex` in `agent_workflows/runner_profiles.py` (`RUNNER_REGISTRY`, `validate_model` flat-model eligibility, and `HOST_BINARIES`).
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` includes `"codex": RunnerSpec(name="codex", aliases=("openai-codex",), supports_variant=False, supports_agent=False, supports_effort=True, validate_default=True)`. `agent_workflows/runner_profiles.py::validate_model` accepts `FLAT_MODEL_RE` for `codex` native model slugs (such as `gpt-6.1-sol`, `gpt-5.3-codex`, and `o3`) without weakening `MODEL_RE` on `oc` or when `runner` is omitted. `agent_workflows/runner_profiles.py::HOST_BINARIES` adds `"codex": "codex"` so Tier-5 single-host `PATH` detection in `resolve_for_state` selects `codex` on Codex-only machines, refuses ambiguously when multiple host binaries are present without configuration, and reports `"no host binary"` when none of the three binaries (`agy`, `codex`, `opencode`) are found. `FORBIDDEN_PROFILE_KEYS`, `FIELD_RE`, `resolve`, and the pure-stdlib/no-subprocess boundary remain intact.
  - Execution state: performed
- [x] E-02 Add Codex model discovery, reasoning-effort selection, and preview rendering to `agent_workflows/runner_profile_wizard.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_profile_wizard.py` generalizes `run_wizard`, `run_session`, `ask_model_manual`, `select_model`, and `validate_optional_field` to accept `runner: str = RUNNER` (passing `runner=runner` to `runner_profiles.validate_model` and validating `"effort"` through `runner_profiles.parse_profile`). It adds an injectable `discover_codex_models` helper (wired through `WizardIO.discover`, reading `~/.codex/models_cache.json` via `agent_workflows/oc_models.py::_probe_codex` with `codex debug models --bundled` fallback via an injectable runner, while keeping `run_wizard` free of direct `subprocess` or disk-config calls and falling through to manual flat-slug entry when discovery is unavailable). For `runner="codex"`, `run_wizard` offers reasoning-effort selection (`low`, `medium`, `high`, `xhigh`, `max`, `ultra` from discovered metadata or custom entry validated by `FIELD_RE`), skips OpenCode-only `variant` and `agent` prompts, uses Codex-accurate default prompts and save guidance (`aw codex run as <name>`), and adds `codex_argv_fields` plus Codex branches in `preview_lines`, `emit_preview`, and `profile_dict` (`effort` and `codex_args`).
  - Execution state: performed
- [x] E-03 Add lazy `_dispatch_codex` routing to `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` and update route help text.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` maps `"codex": _dispatch_codex`, lazily importing `agent_workflows/runners/codex.py::main` inside `_dispatch_codex` so non-Codex runs do not import `agent_workflows.runners.codex`. `agent_workflows/run_dispatch.py::verb_route_help` lists `codex` (`<oc|agy|kiro|codex>` and `aw codex run --help`) across `review`, `exec`, and `plan`. `dispatch_named`, `dispatch_default`, and `dispatch_for_state` forward profile clauses verbatim without duplicating `--model` or `--effort`.
  - Execution state: performed
- [x] E-04 Add behavioral profile, wizard, and dispatch tests in `tests/test_codex_profiles_dispatch.py`, and update `tests/test_runner_profiles.py` and `tests/test_runner_profiles_verbs.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_codex_profiles_dispatch.py` verifies Codex profile creation, reading, updating, and deletion, `FLAT_MODEL_RE` validation, `effort` validation and replay, refusal of `variant` and `agent` on `codex`, `FORBIDDEN_PROFILE_KEYS` enforcement, Tier-5 `HOST_BINARIES` single-host selection (`codex`-only) and multi-host refusal (`codex` + `oc` or `agy`), scripted offline wizard transcripts for Codex (injected `WizardIO`, no terminal TTY, no live API calls, including discovery-unavailable manual fallback, cancel-writes-nothing, and exact preview/save), and `run_dispatch` lazy routing for `aw run as <codex-profile>`, `aw run ipd` (`default_runner="codex"`), and `aw review`/`exec`/`plan --host codex` (proving `agent_workflows.runners.codex` is not imported on non-Codex dispatch). `tests/test_runner_profiles.py` updates its three unregistered-host stand-in cases (`L447`, `L1759`, `L2261`) from `"codex"` to a still-unregistered host (such as `"claude"` or `"hermes"`) while keeping closed-registry refusal intact. `tests/test_runner_profiles_verbs.py` updates its zero-binary Tier-5 assertion (`L547`) to match `"no host binary"` and stays green with `"codex": "codex"` in `HOST_BINARIES`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py` is pure stdlib with no subprocesses and no network access. `ALLOWED_PROFILE_KEYS` already contains `"effort"` (added by `36gad-muc32`), `RunnerSpec` requires explicit `validate_default` with no default, and `validate_model` currently allows `FLAT_MODEL_RE` for `("agy", "kiro")`.
- `tests/test_runner_profiles.py` currently uses `"codex"` as an unregistered-runner stand-in in three tests (`L447`, `L1759`, `L2261`), and `agent_workflows/runner_profiles.py::resolve_for_state` (`L2158`) plus `tests/test_runner_profiles_verbs.py` (`L547`) say `"neither host binary"` for the previous two-binary `HOST_BINARIES` map.
- `agent_workflows/oc_models.py::_probe_codex` already discovers installed Codex models from `~/.codex/models_cache.json` and `~/.codex/config.toml`; `codex debug models --bundled` exposes bundled model slugs and `supported_reasoning_levels`. `agent_workflows/runner_profile_wizard.py` keeps all I/O, discovery, and store access dependency-injected via `WizardIO`.
- `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` imports each driver module lazily inside its `_dispatch_<host>` wrapper.

## Findings

Adding `codex` to `agent_workflows/runner_profiles.py::RUNNER_REGISTRY`, `validate_model` (`FLAT_MODEL_RE`), `HOST_BINARIES`, `agent_workflows/runner_profile_wizard.py`, and `agent_workflows/run_dispatch.py` brings profile and host-neutral verb resolution to parity with `oc` and `agy`. Unlike `kiro` (excluded from `HOST_BINARIES` because unqualified V2 `kiro-cli` binaries exist on `PATH`), `codex` belongs in `HOST_BINARIES` so Codex-only users get Tier-5 zero-config detection matching `oc` and `agy`. Generalizing `runner_profile_wizard.py` with an explicit `runner` parameter and an injectable `discover_codex_models` helper preserves its zero-subprocess, scripted-transcript testability while adding full Codex effort and preview support. Updating the three `"codex"` stand-in assertions in `tests/test_runner_profiles.py` and the zero-binary wording in `resolve_for_state` / `tests/test_runner_profiles_verbs.py` keeps all existing regression suites green.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    RP["runner_profiles.py (RUNNER_REGISTRY + FLAT_MODEL_RE + HOST_BINARIES)"] --> WIZ["runner_profile_wizard.py (Codex discovery, effort, preview)"]
    RP --> DISP["run_dispatch.py (_dispatch_codex -> runners/codex.main)"]
    WIZ --> TESTS["test_codex_profiles_dispatch.py + test_runner_profiles.py + test_runner_profiles_verbs.py"]
    DISP --> TESTS
```

1. **In `agent_workflows/runner_profiles.py` (E-01):**
   - Add `"codex"` to `RUNNER_REGISTRY`, enable `FLAT_MODEL_RE` for `codex` in `validate_model`, add `"codex": "codex"` to `HOST_BINARIES`, and update the zero-binary `resolve_for_state` refusal from `"neither host binary"` to `"no host binary"`.
2. **In `agent_workflows/runner_profile_wizard.py` (E-02):**
   - Parameterize wizard helpers by `runner`, add injectable `discover_codex_models`, support `"effort"` validation and Codex reasoning-effort selection, and add `codex_argv_fields` plus Codex preview and `profile_dict` rendering while keeping `run_wizard` fully unit-testable with scripted `WizardIO`.
3. **In `agent_workflows/run_dispatch.py` (E-03):**
   - Add lazy `_dispatch_codex` to `RUNNER_ADAPTERS` and update `verb_route_help` to include `codex`.
4. **In `tests/test_codex_profiles_dispatch.py`, `tests/test_runner_profiles.py`, and `tests/test_runner_profiles_verbs.py` (E-04):**
   - Add behavioral tests for Codex profiles, wizard interviews, Tier-5 `HOST_BINARIES`, and lazy dispatch, update the three unregistered-host stand-ins in `tests/test_runner_profiles.py`, and align the zero-binary assertion in `tests/test_runner_profiles_verbs.py`.

## Deferred / out of scope (with reason)

- Registering `aw codex` command-line interface (CLI) subcommands and `aw codex profile` parser wiring belongs to child `42kuw-rib95`.
  - Carrier: 42kuw-rib95
- Routing `aw prompt` and `aw research run` through Codex profiles belongs to child `27viy-qeb81`.
  - Carrier: 27viy-qeb81

## Scope check

- Over-scope: no edits to `agent_workflows/cli.py`, `agent_workflows/runners/codex.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 6 work files (`agent_workflows/runner_profiles.py`, `agent_workflows/runner_profile_wizard.py`, `agent_workflows/run_dispatch.py`, `tests/test_codex_profiles_dispatch.py`, `tests/test_runner_profiles.py`, `tests/test_runner_profiles_verbs.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_runner_profile_wizard_discovery.py`
- `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/runner_profile_wizard.py agent_workflows/run_dispatch.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. `docs/runner-profiles.md` is updated by child `24sit-mit41` after all CLI surfaces land.

## Open questions

### OQ-01: Should `"codex": "codex"` be included in `agent_workflows/runner_profiles.py::HOST_BINARIES`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Full parity with `oc` and `agy` requires Tier-5 single-host `PATH` detection for Codex-only environments. `tests/test_runner_profiles_verbs.py` injects a mocked `which` callable per test, so adding `"codex": "codex"` and updating the zero-binary wording to `"no host binary"` preserves deterministic tests and gives clear multi-host ambiguity refusal when multiple CLIs are installed with no configured default.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py` output confirming `"codex"` is in `RUNNER_REGISTRY` (`aliases=("openai-codex",)`, `supports_effort=True`, `supports_variant=False`, `supports_agent=False`, `validate_default=True`) and `HOST_BINARIES`, `FLAT_MODEL_RE` accepts Codex slugs while `oc` still enforces `MODEL_RE`, `FORBIDDEN_PROFILE_KEYS` remains enforced, and Tier-5 `resolve_for_state` handles single-host `codex`, multi-host ambiguity, and zero-binary `"no host binary"` refusal cleanly.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py
    ........................................................................ [ 70%]
    ..............................                                           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    102 passed in 4.38s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profile_wizard_discovery.py` output confirming scripted Codex wizard runs discover models offline via injected `WizardIO`, fall back to manual flat-slug entry when discovery fails, prompt for reasoning effort, reject unsupported OpenCode fields, render exact Codex preview and `profile_dict` output, write nothing on cancel/decline, and save a valid Codex profile atomically.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profile_wizard_discovery.py
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 1.67s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py` output confirming `run_dispatch.RUNNER_ADAPTERS["codex"]` dispatches lazily to `agent_workflows/runners/codex.py::main` (without importing `agent_workflows.runners.codex` on non-Codex routes) for `aw run as <codex-profile>`, `aw run ipd` (`default_runner="codex"`), and `aw review`/`exec`/`plan --host codex` without duplicating flags, and confirming `verb_route_help` lists `codex`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_profiles_dispatch.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 2.01s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_runner_profile_wizard_discovery.py` passing with 0 failures (including updated unregistered-host stand-ins in `tests/test_runner_profiles.py` and zero-binary check in `tests/test_runner_profiles_verbs.py`), and (2) `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/runner_profile_wizard.py agent_workflows/run_dispatch.py` exiting `0`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_runner_profile_wizard_discovery.py
    ........................................................................ [ 65%]
    .....................................                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    109 passed in 3.65s

    $ python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/runner_profile_wizard.py agent_workflows/run_dispatch.py
    Success: no issues found in 3 source files

    $ aw suite
    4104 passed, 1 skipped, 11 warnings in 72.15s (0:01:12)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Profile schema, wizard discovery, and host-neutral dispatch form the shared profile layer required before wiring the `aw codex` CLI namespace.

Execute only after human approval and after child `17tux-bos32` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/14yif-qoj11.jsonl`): `agent_workflows/runner_profiles.py`, `agent_workflows/runner_profile_wizard.py`, `agent_workflows/run_dispatch.py`, `tests/test_codex_profiles_dispatch.py`, `tests/test_runner_profiles.py`, `tests/test_runner_profiles_verbs.py`, and `.aw/records/plans/pending/20261208-codexrunner-03-14yif-qoj11-register-codex-runner-profiles-wizard-discovery-and-host-dis.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 14yif-qoj11 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 14yif-qoj11 --actor <agent/model> --message <summary> --apply` after every validation item passes.

---
id: 14yif-qoj11
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/14yif-qoj11.jsonl; use `aw show 14yif-qoj11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register Codex runner profiles, wizard discovery, and host dispatch

## Goal

Register `codex` as a first-class runner in `agent_workflows/runner_profiles.py`, `agent_workflows/runner_profile_wizard.py`, and `agent_workflows/run_dispatch.py` so operators can create Codex launch profiles with flat model slugs and reasoning `effort`, discover local Codex models interactively, and dispatch `aw run as`, `aw review`, `aw exec`, and `aw plan` to `agent_workflows/runners/codex.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Register `codex` in `agent_workflows/runner_profiles.py` (`RUNNER_REGISTRY`, `FLAT_MODEL_RE` eligibility, and `HOST_BINARIES`).
  - Depends on: none
  - Expected outcome: `RUNNER_REGISTRY` includes `"codex": RunnerSpec(name="codex", aliases=("openai-codex",), supports_variant=False, supports_agent=False, supports_effort=True, validate_default=True)`. `validate_model` accepts `FLAT_MODEL_RE` for `codex` native model slugs (such as `gpt-6.1-sol`, `gpt-5.3-codex`, `o3`) without weakening `MODEL_RE` on `oc`. `HOST_BINARIES` adds `"codex": "codex"` so Tier-5 single-host `PATH` detection selects `codex` on Codex-only machines and refuses ambiguously when multiple hosts exist without configuration. `FORBIDDEN_PROFILE_KEYS`, `FIELD_RE`, and the pure-stdlib/no-subprocess boundary remain intact.
  - Execution state: pending
- [ ] E-02 Add Codex model discovery and reasoning-effort guidance to `agent_workflows/runner_profile_wizard.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_profile_wizard.py` supports `runner="codex"` by discovering local Codex models (via `oc_models._probe_codex` / `~/.codex/models_cache.json` and `codex debug models --bundled` fallback), offering model reasoning effort selection (`low`, `medium`, `high`, `xhigh`, `max`, `ultra` from discovered metadata or free entry validated by `FIELD_RE`), skipping OpenCode-only `variant` and `agent` prompts, and rendering an accurate `aw codex run` preview argv.
  - Execution state: pending
- [ ] E-03 Add lazy `_dispatch_codex` routing to `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` and update help text.
  - Depends on: E-01
  - Expected outcome: `RUNNER_ADAPTERS` maps `"codex": _dispatch_codex` (lazily importing `agent_workflows.runners.codex.main` so non-Codex runs pay no import cost), `verb_route_help` lists `codex` alongside `oc`, `agy`, and `kiro`, and `dispatch_for_state` forwards profile clauses verbatim without duplicating `--model` or `--effort`.
  - Execution state: pending
- [ ] E-04 Add behavioral profile, wizard, and dispatch tests in `tests/test_codex_profiles_dispatch.py` and update `tests/test_runner_profiles_verbs.py` for three-binary `HOST_BINARIES`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_codex_profiles_dispatch.py` verifies Codex profile CRUD, `FLAT_MODEL_RE` validation, `effort` validation and replay, refusal of `variant`/`agent` on `codex`, `FORBIDDEN_PROFILE_KEYS` enforcement, Tier-5 `HOST_BINARIES` single-host selection and multi-host refusal, scripted wizard transcripts for Codex (offline, no TTY, no live API calls), and `run_dispatch` lazy routing for `aw run as <codex-profile>` and `aw review`/`exec`/`plan --host codex`. `tests/test_runner_profiles_verbs.py` stays green with `"codex": "codex"` in `HOST_BINARIES`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py` is pure stdlib with no subprocesses and no network access; `ALLOWED_PROFILE_KEYS` already contains `"effort"` (added by `36gad-muc32`), and `RunnerSpec` requires explicit `validate_default` with no default.
- `agent_workflows/oc_models.py::_probe_codex` already discovers installed Codex models from `~/.codex/models_cache.json` and `~/.codex/config.toml`; `codex debug models --bundled` exposes bundled model slugs and `supported_reasoning_levels`.
- `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` imports each driver module lazily inside its `_dispatch_<host>` wrapper.

## Findings

Adding `codex` to `RUNNER_REGISTRY`, `FLAT_MODEL_RE` eligibility, `HOST_BINARIES`, `runner_profile_wizard.py`, and `run_dispatch.py` brings profile and host-neutral verb resolution to complete parity with `oc` and `agy`. Unlike `kiro` (excluded from `HOST_BINARIES` because unqualified V2 `kiro-cli` binaries exist on `PATH`), `codex` belongs in `HOST_BINARIES` so Codex-only users get Tier-5 zero-config detection matching `oc` and `agy`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    RP["runner_profiles.py (RUNNER_REGISTRY + FLAT_MODEL_RE + HOST_BINARIES)"] --> WIZ["runner_profile_wizard.py (Codex discovery & effort prompts)"]
    RP --> DISP["run_dispatch.py (_dispatch_codex -> runners/codex.main)"]
    WIZ --> TESTS["tests/test_codex_profiles_dispatch.py + tests/test_runner_profiles_verbs.py"]
    DISP --> TESTS
```

1. **In `agent_workflows/runner_profiles.py` (E-01):**
   - Add `"codex"` to `RUNNER_REGISTRY`, enable `FLAT_MODEL_RE` for `codex`, and add `"codex": "codex"` to `HOST_BINARIES`.
2. **In `agent_workflows/runner_profile_wizard.py` (E-02):**
   - Add Codex model discovery and effort interview steps, keeping the wizard fully unit-testable with scripted I/O.
3. **In `agent_workflows/run_dispatch.py` (E-03):**
   - Add `_dispatch_codex` to `RUNNER_ADAPTERS` and update host help text.
4. **In `tests/test_codex_profiles_dispatch.py` and `tests/test_runner_profiles_verbs.py` (E-04):**
   - Add full behavioral tests for profiles, wizard, Tier-5 `HOST_BINARIES`, and lazy dispatch.

## Deferred / out of scope (with reason)

- Registering `aw codex` CLI subcommands and `aw codex profile` parser wiring belongs to child `42kuw-rib95`.
  - Carrier: 42kuw-rib95
- Routing `aw prompt` and `aw research run` through Codex profiles belongs to child `27viy-qeb81`.
  - Carrier: 27viy-qeb81

## Scope check

- Over-scope: no edits to `cli.py`, `runners/codex.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 5 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_runner_profile_wizard_discovery.py`
- `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/runner_profile_wizard.py agent_workflows/run_dispatch.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; `docs/runner-profiles.md` is updated by child `24sit-mit41` after all CLI surfaces land.

## Open questions

### OQ-01: Should `"codex": "codex"` be included in `runner_profiles.HOST_BINARIES`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Full parity with `oc` and `agy` requires Tier-5 single-host `PATH` detection for Codex-only environments. `tests/test_runner_profiles_verbs.py` mocks `which` per test, so adding `"codex": "codex"` preserves deterministic tests and gives clear multi-host ambiguity refusal when multiple CLIs are installed with no configured default.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py` output confirming `"codex"` is in `RUNNER_REGISTRY` (`supports_effort=True`, `supports_variant=False`, `supports_agent=False`, `validate_default=True`) and `HOST_BINARIES`, `FLAT_MODEL_RE` accepts Codex slugs while `oc` still enforces `MODEL_RE`, and `FORBIDDEN_PROFILE_KEYS` remains enforced.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profile_wizard_discovery.py` output confirming scripted Codex wizard runs discover models offline, prompt for reasoning effort, reject unsupported OpenCode fields, and emit a valid profile.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_profiles_dispatch.py` output confirming `run_dispatch.RUNNER_ADAPTERS["codex"]` dispatches lazily to `agent_workflows.runners.codex.main` for `aw run as <codex-profile>` and `aw review`/`exec`/`plan --host codex` without duplicating flags.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_profiles_dispatch.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_runner_profile_wizard_discovery.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/runner_profile_wizard.py agent_workflows/run_dispatch.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Profile schema, wizard discovery, and host-neutral dispatch form the shared profile layer required before wiring the `aw codex` CLI namespace.

Execute only after human approval and after child `17tux-bos32` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/14yif-qoj11.jsonl`): `agent_workflows/runner_profiles.py`, `agent_workflows/runner_profile_wizard.py`, `agent_workflows/run_dispatch.py`, `tests/test_codex_profiles_dispatch.py`, `tests/test_runner_profiles_verbs.py`, and `.aw/records/plans/pending/20261208-codexrunner-03-14yif-qoj11-register-codex-runner-profiles-wizard-discovery-and-host-dis.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 14yif-qoj11 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 14yif-qoj11 --actor <agent/model> --message <summary> --apply` after every validation item passes.

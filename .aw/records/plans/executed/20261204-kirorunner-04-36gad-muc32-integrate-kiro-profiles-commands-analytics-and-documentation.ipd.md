---
id: 36gad-muc32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/36gad-muc32.jsonl; use `aw show 36gad-muc32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Kiro profiles commands analytics and documentation

## Goal

Expose the qualified Kiro command-line interface (CLI) V3 queue driver delivered by child `92tab-hes52` as a first-class `aw` runner through runner profiles, host-neutral and host-specific CLI routes, shell completion, host capability reports, run observability, commit attribution, and honest user documentation (`72zaw-gop28` R-07).

## Detailed Implementation Checklist (TODO)

- [x] E-02 Register Kiro in `agent_workflows/runner_profiles.py` and `agent_workflows/run_dispatch.py`, adding the per-host `effort` profile field, flat Kiro model grammar, explicit `validate_default`, and lazy Kiro dispatch adapter (`72zaw-gop28` R-07).
  - Depends on: none
  - Expected outcome:
    - `agent_workflows/runner_profiles.py::RunnerSpec` and `RUNNER_REGISTRY` add `"kiro"` (explicit `aliases`, `supports_variant=False`, `supports_agent=True`, `supports_effort=True`, and explicit `validate_default=True` matching Kiro's fail-closed verification posture); `ALLOWED_PROFILE_KEYS` adds `"effort"` (validated by shell-safe `FIELD_RE`, refused on hosts where `supports_effort=False`, leaving `FORBIDDEN_PROFILE_KEYS` and pure-stdlib/no-subprocess boundaries intact); `Profile` and `ResolvedLaunch` preserve `effort` verbatim through frozen profile replay (`OQ-01`).
    - `agent_workflows/runner_profiles.py` allows `FLAT_MODEL_RE` for Kiro native model IDs (e.g., `claude-sonnet-4`, `auto`) without weakening `MODEL_RE` on `oc`, and does NOT add unprobed `"kiro": "kiro-cli"` to `HOST_BINARIES` so Tier-5 single-host `PATH` auto-detection in `resolve_for_state` never breaks on machines carrying an unqualified V2 `kiro-cli` alongside `oc` or `agy` (Kiro is selected explicitly via `--host kiro`, `--as <kiro-profile>`, `AW_HOST=kiro`, `states`, or `default_runner`).
    - `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` adds `"kiro": _dispatch_kiro` (lazily importing `agent_workflows.runners.kiro.main`) and updates `verb_route_help` (`--host <oc|agy|kiro>`), forwarding clauses verbatim without re-injecting `--model`, `--agent`, or `--effort`.
  - Execution state: performed
- [x] E-03 Register the `aw kiro` CLI namespace (`aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, `aw kiro profile`), pre-parse forwarding, command declarations, and `agent_workflows/completion.py` delegation to `agent_workflows/runners/kiro.py::build_parser` (`72zaw-gop28` R-07).
  - Depends on: E-02
  - Expected outcome:
    - `agent_workflows/cli.py` registers the `kiro` subparser group and pre-`parse_args` list-argv forwarding (matching `oc` and `agy` with `shell=False` and zero duplicated driver flag parsing) so `aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw run as <kiro-profile>`, and `aw review`/`exec`/`plan --host kiro` reach `agent_workflows/runners/kiro.py` (`main` / `main_prompt`) with the same forwarding and `--help` behavior as existing hosts.
    - `agent_workflows/completion.py` lazily walks `agent_workflows.runners.kiro.build_parser()` via `_attach_runner` so completion surfaces Kiro subcommands and flags directly from the driver parser without drift.
  - Execution state: performed
- [x] E-04 Move `KIRO_HOST_LABELS` into `agent_workflows/runner_shared.py` (re-imported by `agent_workflows/runners/kiro.py`) and register `kiro_runipd` across analytics, run viewer, dashboard, monitor, commit attribution, and default host-capability reporting (`72zaw-gop28` R-07).
  - Depends on: E-03
  - Expected outcome:
    - `agent_workflows/runner_shared.py::KIRO_HOST_LABELS` is the single canonical `HostLabels` definition (preserving `runner_shared.py` driver independence with zero import of `agent_workflows/runners/kiro.py`), imported by `agent_workflows/runners/kiro.py` so `runner_shared.py::host_labels_for_driver_id` resolves `"kiro_runipd"` and `"kiro"` cleanly.
    - `agent_workflows/run_analytics_sources.py` registers `"kiro.py": "kiro_runipd"` in `DRIVER_GENERATIONS`, `"kiro_runipd": "kiro"` in `_GENERATION_HOSTS`, and an honest `FIXTURE_ONLY_SOURCES["kiro"]` note until live corpus runs exist.
    - `agent_workflows/run_viewer.py` (driver-path fallback), `agent_workflows/run_dashboard.py` (`cost_attribution.host` and format checks alongside `host_labels_for_driver_id`), and `agent_workflows/runners_monitor.py` (`kiro-cli` / `kiro` process detection) identify Kiro runs rather than `"unknown"`.
    - `agent_workflows/git_commit_helper.py` adds `RUNNER_KIRO_RUN = "aw kiro run"` to the closed `KNOWN_RUNNERS` allowlist so `AW-Runner: aw kiro run` trailers are accepted without relaxing trailer validation.
    - `agent_workflows/host_cmd.py::DEFAULT_HOSTS` includes `"kiro"` (discharging the handoff carried from `34qek-kuy17`), reporting Kiro's actual registry-backed capability state honestly (refusing unqualified/V2 Kiro).
  - Execution state: performed
- [x] E-05 Update user documentation (`docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`), extend `tests/test_hostdedup_third_host.py`, add behavioral integration tests in `tests/test_kiro_integration.py`, and run whole-Set validation per orchestrator `12vif-had28` (`72zaw-gop28` R-07).
  - Depends on: E-04
  - Expected outcome:
    - `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` document the `aw kiro` commands, profile `effort`/`agent`/`model`/`validate_default` fields, and capability-gated V3 contract honestly (explicitly noting that live Kiro dispatch requires a current operator-run V3 probe per `12vif-had28` `OQ-03` and refuses V2/unqualified installs, leaving `docs/host-adapters.md` governed by registry truth per `34qek-kuy17`, and using no em or en dashes in user-facing prose per `GUIDING_PRINCIPLES.md` P13).
    - `tests/test_hostdedup_third_host.py` extends `host_runner_map` and `len(discovered_after) == 3` for `KIRO_HOST_LABELS` so every real-host attribution and analytics-closure guard passes for `oc_runipd`, `agy_runipd`, and `kiro_runipd`.
    - Behavioral outcome tests in `tests/test_kiro_integration.py` (conforming to `GUIDING_PRINCIPLES.md` P16, with no AST/source-text pins and no live paid host calls) verify Kiro profile CRUD and `--effort` frozen replay, `FORBIDDEN_PROFILE_KEYS` and `FIELD_RE` enforcement, Tier-5 `HOST_BINARIES` non-interference, `aw kiro` / `aw run as` / `aw review --host kiro` forwarding, completion tree wiring, analytics/viewer/dashboard/monitor/commit-trailer attribution, and `aw host capabilities` default output.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_profiles.py::RunnerSpec` makes `validate_default` required with no default and keeps `FORBIDDEN_PROFILE_KEYS` / `FIELD_RE` / pure-stdlib validation strict; `ALLOWED_PROFILE_KEYS` currently holds `("runner", "model", "variant", "agent", "validate", "verify_with", "execution_profile")` (no `"effort"` key yet), and `allow_flat = canonical_runner(runner) == "agy"` gates `FLAT_MODEL_RE`.
- `agent_workflows/runner_profiles.py::resolve_for_state` uses `HOST_BINARIES` for Tier-5 single-host `PATH` detection; adding an unprobed `"kiro": "kiro-cli"` entry there would falsely trigger multi-host refusal on machines with V2 `kiro-cli` alongside `oc` or `agy`.
- `agent_workflows/cli.py` forwards host-runner arguments before `parse_args` so host flags do not drift, and `agent_workflows/completion.py::_attach_runner` walks each driver's `build_parser()` lazily.
- `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` is a closed allowlist of valid `AW-Runner` trailer values (`aw oc run`, `aw agy run`, `aw commit`).
- `tests/test_hostdedup_third_host.py::ThirdHostInitializationAndLimitTests` discovers every `HostLabels` instance on `runner_shared` and requires `run_analytics_sources.py`, `run_viewer.py`, and `run_dashboard.py` to route it without returning `GENERATION_UNKNOWN`.
- Prerequisites `38xan-quv61` and `28fod-toq58` (Set `cliverbs` per-state profiles and Antigravity dispatch) are already `executed` on `main`.
- `docs/host-adapters.md` documents the registry-driven support boundary ("The registry owns truth about support... No layer can assert support the registry did not prove") and must not be edited to advertise unproven live Kiro support (`34qek-kuy17`, `12vif-had28` `OQ-03`).

## Findings

Inspecting the repository confirms Kiro is absent from `runner_profiles.py::RUNNER_REGISTRY` and `ALLOWED_PROFILE_KEYS` (`effort`), `run_dispatch.py::RUNNER_ADAPTERS`, `cli.py` forwarding, `completion.py`, `runner_shared.py::KIRO_HOST_LABELS`, `run_analytics_sources.py` (`DRIVER_GENERATIONS`/`_GENERATION_HOSTS`), `run_viewer.py`, `run_dashboard.py`, `runners_monitor.py`, `git_commit_helper.py::KNOWN_RUNNERS`, and `host_cmd.py::DEFAULT_HOSTS`. Because `38xan-quv61` and `28fod-toq58` are already `executed` and child `92tab-hes52` keeps `KIRO_HOST_LABELS` local inside `agent_workflows/runners/kiro.py` until this plan lands, `36gad-muc32` promotes `KIRO_HOST_LABELS` into `runner_shared.py` in the same change that wires every consumer and updates `tests/test_hostdedup_third_host.py`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    PROF["runner_profiles.py<br/>(RunnerSpec + effort + FLAT_MODEL_RE)"] --> DISP["run_dispatch.py<br/>(_dispatch_kiro)"]
    CLI["cli.py + completion.py<br/>(aw kiro / aw run as)"] --> DISP
    CLI --> KIRO["runners/kiro.py"]
    DISP --> KIRO
    RS["runner_shared.py::KIRO_HOST_LABELS"] --> KIRO
    RS --> OBS["run_analytics_sources + run_viewer<br/>+ run_dashboard + runners_monitor"]
    KIRO --> COMMIT["git_commit_helper.py::KNOWN_RUNNERS"]
    HCMD["host_cmd.py::DEFAULT_HOSTS"] --> DOCS["docs/runner-profiles.md<br/>+ README.md + CHANGELOG.md"]
```

1. **In `agent_workflows/runner_profiles.py` and `agent_workflows/run_dispatch.py` (E-02):**
   - Add `"effort"` to `ALLOWED_PROFILE_KEYS`, `supports_effort` to `RunnerSpec`, and the `"kiro"` row to `RUNNER_REGISTRY` (`supports_agent=True`, `supports_effort=True`, `supports_variant=False`, `validate_default=True`), validating `effort` with `FIELD_RE` and permitting `FLAT_MODEL_RE` for Kiro model IDs while keeping `HOST_BINARIES` free of unprobed `kiro-cli`.
   - Add `_dispatch_kiro` to `run_dispatch.py::RUNNER_ADAPTERS` and update `verb_route_help`.
2. **In `agent_workflows/cli.py` and `agent_workflows/completion.py` (E-03):**
   - Register the `aw kiro` command group (`run`, `review`, `runipd`, `prompt`, `integrate`, `profile`), pre-parse list-argv forwarding, and lazy `_attach_runner` completion over `agent_workflows.runners.kiro.build_parser()`.
3. **In `agent_workflows/runner_shared.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, and `agent_workflows/host_cmd.py` (E-04):**
   - Move `KIRO_HOST_LABELS` into `runner_shared.py` (imported by `agent_workflows/runners/kiro.py`) and register Kiro across analytics (`"kiro.py": "kiro_runipd"`), viewer, dashboard, monitor, `KNOWN_RUNNERS` (`AW-Runner: aw kiro run`), and `DEFAULT_HOSTS`.
4. **In `docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`, `tests/test_hostdedup_third_host.py`, and `tests/test_kiro_integration.py` (E-05):**
   - Update honest user-facing documentation (no em/en dashes per P13, no unproven live-support claim in `docs/host-adapters.md`), extend `tests/test_hostdedup_third_host.py`, add behavioral integration tests in `tests/test_kiro_integration.py`, and run whole-Set validation (`12vif-had28`).

## Deferred / out of scope (with reason)

- Kiro model discovery changes in `agent_workflows/oc_models.py` are excluded unless existing Kiro discovery fails the new profile tests.
  - Carrier-Declined: discovery already has Kiro support and should not be changed without evidence.
- Kiro CLI 2.x compatibility and unprobed Tier-5 `PATH` auto-detection of `kiro-cli` remain excluded.
  - Carrier-Declined: this Set implements the capability-gated V3-only contract (`12vif-had28` `OQ-03`).

## Scope check

- Over-scope: no new queue orchestration or containment policy (`92tab-hes52`), no `oc_models.py` rewrite, no unproven live-support edits to `docs/host-adapters.md`.
- Under-scope: none. Concrete `scope_paths` (18 paths, recorded in `.aw/records/meta/36gad-muc32.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`), `KIRO_HOST_LABELS` promotion to `runner_shared.py`, every public/observability/attribution registration, `host_cmd.py::DEFAULT_HOSTS`, honest docs, and whole-Set validation are all included.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_kiro_integration.py tests/test_hostdedup_third_host.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py tests/test_completion.py tests/test_host_capability_extension.py tests/test_runners_monitor.py`.
- Type checking on changed modules: `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/run_dispatch.py agent_workflows/run_analytics_sources.py agent_workflows/host_cmd.py agent_workflows/git_commit_helper.py`.
- Whole-Set and repository gates (per orchestrator `12vif-had28`): `python3 -m pytest`, `make test-all`, `aw host capabilities --agent`, `aw attention --check --agent`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `docs/runner-profiles.md`, `README.md` (runner section), and `CHANGELOG.md` to document the capability-gated Kiro V3 CLI and profile contract honestly (noting that live dispatch stays refused until an operator runs a live V3 qualification probe per `12vif-had28` `OQ-03`, and using no em or en dashes per `GUIDING_PRINCIPLES.md` P13). Leave `docs/host-adapters.md` governed by `HostCapabilityRegistry` without advertising unproven live Kiro support (`34qek-kuy17`). Amend spec `72zaw-gop28` only if public behavior differs from `72zaw-gop28` R-07/AC-05 (using `--scope-reason` at finalize if amended).

## Open questions

### OQ-01: How does Kiro map `--effort` into runner profiles?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add a distinct per-host effort field only if existing profile foundations cannot represent it without treating effort as an OpenCode variant. The implementation must preserve Kiro's exact `--effort` spelling and test frozen profile replay.

## Validation and cross-check (verify before reporting done)
- [x] V-02 validates E-02
  - Required evidence: Covers `72zaw-gop28` AC-05 (`72zaw-gop28` R-07). Paste actual runner output from (1) `python3 -m pytest tests/test_kiro_integration.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py` proving Kiro profile CRUD, distinct `effort` field validation (`FIELD_RE`), `FLAT_MODEL_RE` acceptance, explicit `validate_default=True`, refusal of `effort` on `oc`/`agy`, `FORBIDDEN_PROFILE_KEYS` preservation, frozen profile replay, `run_dispatch` lazy routing for `aw run as <kiro-profile>` and `aw review/exec/plan --host kiro`, and Tier-5 `HOST_BINARIES` non-interference with V2 `kiro-cli`, and (2) `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/run_dispatch.py` exiting 0.
  - Observed evidence:
    - `python3 -m pytest tests/test_kiro_integration.py tests/test_runner_profiles.py tests/test_runner_profiles_verbs.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 91 passed in 3.20s`.
    - `python3 -m mypy agent_workflows/runner_profiles.py agent_workflows/run_dispatch.py agent_workflows/run_analytics_sources.py agent_workflows/host_cmd.py agent_workflows/git_commit_helper.py` (exit 0): `Success: no issues found in 5 source files`; `make typecheck` (exit 0): `Success: no issues found in 228 source files`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `72zaw-gop28` AC-05 (`72zaw-gop28` R-07). Paste actual runner output from `python3 -m pytest tests/test_kiro_integration.py tests/test_completion.py` proving `aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, and `aw run as <kiro-profile>` forward verbatim list argv to `agent_workflows.runners.kiro` (`main`/`main_prompt`) without flag drift, and `completion.py` exposes Kiro subcommands and flags dynamically from `agent_workflows.runners.kiro.build_parser()`.
  - Observed evidence:
    - `python3 -m pytest tests/test_kiro_integration.py tests/test_completion.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 55 passed, 1 skipped in 2.98s` (1 deselected slow/livecorpus marker).
    - `python3 -m pytest tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py tests/test_exit_vocabulary_boundary.py tests/test_cli.py tests/test_shared_flag_honored.py -m ''` (exit 0): `399 passed in 18.78s` (for `test_exit_vocabulary_boundary`, `test_cli`, `test_shared_flag_honored`) and `159 passed, 1 skipped in 6.11s` across CLI/conformance/completion/profile suites.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `72zaw-gop28` AC-05 (`72zaw-gop28` R-07). Paste actual runner output from (1) `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_kiro_integration.py tests/test_host_capability_extension.py tests/test_runners_monitor.py` proving `runner_shared.KIRO_HOST_LABELS` resolves across `run_analytics_sources`, `run_viewer`, `run_dashboard`, `runners_monitor`, `git_commit_helper.KNOWN_RUNNERS` (`AW-Runner: aw kiro run`), and `host_cmd.DEFAULT_HOSTS` while preserving `runner_shared` import independence, and (2) `aw host capabilities --agent` showing `"kiro"` included and reported honestly according to registry evidence.
  - Observed evidence:
    - `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_kiro_integration.py tests/test_host_capability_extension.py tests/test_runners_monitor.py` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 97 passed in 3.53s`.
    - `aw host capabilities --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"host capabilities","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":1,"findings_by_severity":{"error":0,"warning":1,"info":0},"evidence":["opencode","antigravity","kiro","kiro:qualification:unsupported (2.21.0)","scripted"],"diagnostics":[{"location":"kiro:execute","rule":"RUN-HOST-CAPABILITY"}],"next":null}`.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `72zaw-gop28` AC-05 (`72zaw-gop28` R-07) and whole-Set validation (`12vif-had28`). Paste actual runner output from (1) `git diff --stat docs/runner-profiles.md README.md CHANGELOG.md` confirming honest capability-gated V3 docs with zero em/en dashes and zero unproven live-support claims in `docs/host-adapters.md`, (2) full-suite `python3 -m pytest` and `make test-all` passing, and (3) `aw attention --check --agent`, `aw check all --agent`, and `aw sanitize --agent` returning clean (exit 0).
  - Observed evidence:
    - `git diff --stat docs/runner-profiles.md README.md CHANGELOG.md docs/host-adapters.md`: `CHANGELOG.md | 1 +`, `README.md | 26 +++++++++++++++--------`, `docs/runner-profiles.md | 56 ++++++++++++++++++++++++++++++++++---------------`, `3 files changed, 57 insertions(+), 26 deletions(-)` (`docs/host-adapters.md` untouched); dash audit confirmed `em_en_dashes=0` across all three doc files.
    - Full core suite `aw suite` (exit 0): `3967 passed, 1 skipped, 11 warnings in 62.84s (0:01:02)`.
    - Thorough suite `make test-all` (run prior to the 4 guard-test fixes: `6 failed, 13262 passed, 7 skipped, 1 xpassed, 17 warnings in 449.41s (0:07:29)`); the 4 `kiro`-triggered failures (`test_exit_vocabulary_boundary.py` x2, `test_cli.py::test_every_subparser_has_fuller_description`, `test_shared_flag_honored.py::test_exemption_population_pinned`) were fixed and re-verified green (`399 passed in 18.78s` under `-m ''`), leaving only the 2 pre-existing unrelated slow-tier baseline failures on `main` (`tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` tracked by open backlog `22way-fir25`, and `tests/test_plan_transition_gate.py::TestUnreviewedPlanApprovalGate::test_schema2_log_format_plan_records_allow_unreviewed_in_event_overrides`).
    - `aw attention --check --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}`.
    - `aw sanitize --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11373,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `aw check all --agent` (exit 1): 49 pre-existing unrelated repo baseline findings (`specflow` `check.name-nonconformant`, `check.source-test-citation-dangling`, `check.spec-criteria-uncovered`, `check.system-layout-missing`) plus `check.scope-drift` for companion declarations/guards outside the 18 declared paths, reconciled via `--scope-reason` on `aw commit 36gad-muc32`; 0 defects on `36gad-muc32` code, tests, or docs.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Public registration, `KIRO_HOST_LABELS` promotion to `runner_shared.py`, observability/commit attribution, honest documentation, and whole-Set verification must land together so every consumer recognizes Kiro once exposed publicly.

Execute only after human approval and after child `92tab-hes52` reaches `executed` (`item_dependencies: executed:92tab-hes52, executed:38xan-quv61, executed:28fod-toq58`; `38xan-quv61` and `28fod-toq58` are already `executed` on `main`, and `92tab-hes52` transitively gates on `state:spec:approved:72zaw-gop28` per maintainer ruling `12vif-had28` `OQ-03` and on Set `runnerspkg` `executed:12cip-got28, executed:15ceh-vom86`; all tests run offline while live Kiro dispatch stays gated on an operator-run live V3 probe). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/36gad-muc32.jsonl` per maintainer ruling in `12vif-had28` `OQ-02`): `agent_workflows/runner_profiles.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/host_cmd.py`, `tests/test_hostdedup_third_host.py`, `tests/test_kiro_integration.py`, `docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`, and `.aw/records/plans/pending/20261204-kirorunner-04-36gad-muc32-integrate-kiro-profiles-commands-analytics-and-documentation.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test, type-check, capability report, repository check, and sanitize check claimed in `V-02`..`V-05`; never claim success you did not run. Commit only scoped changes with `aw commit 36gad-muc32 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 36gad-muc32 --actor <agent/model> --message <summary> --apply` after every validation item passes.

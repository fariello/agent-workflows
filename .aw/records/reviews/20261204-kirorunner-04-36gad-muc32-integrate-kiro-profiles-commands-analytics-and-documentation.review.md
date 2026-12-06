---
subject: 36gad-muc32
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/36gad-muc32.jsonl; use `aw show 36gad-muc32`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 36gad-muc32

## Subject-Path

.aw/records/plans/pending/20261204-kirorunner-04-36gad-muc32-integrate-kiro-profiles-commands-analytics-and-documentation.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, E-02..E-05, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope` | bare filenames (`runner_profiles.py`, `run_dispatch.py`, `cli.py`, `oc_models.py`, `kiro_runipd`), unexplained acronyms (`CLI`, `argv`), and bare IDs (`92tab-hes52`, `38xan-quv61`, `28fod-toq58`, `72zaw-gop28`) | expands acronyms and grounds artifact IDs on first use; qualifies every module and symbol with repo-relative `path::Symbol` anchors | Check P Section 11.1 and technical-writing Requirements 1 and 4 |
| `## Proposed changes (ordered, validatable)` | four short bullets with no integration diagram | adds a matching Mermaid flowchart and concrete per-module steps across all 12 production modules, tests, and user docs | technical-writing Requirement 12(a)-(b) (10+ components across profiles, CLI, observability, and docs) |
| `## Validation and cross-check` V-02..V-05 | four identical copy-pasted evidence strings | distinct, item-specific, P16-compliant pasted-evidence demands with qualified `72zaw-gop28 R-07` and `72zaw-gop28 AC-05` citations plus whole-Set validation per `12vif-had28` | Check R2 E/V specificity, P16 behavioral discipline, and `SPEC-PLAN-TRACE` |
| `## Approval and execution gate`, `## Spec / documentation sync` | called executed `38xan-quv61`/`28fod-toq58` "pending", asked to edit `docs/host-adapters.md` without the registry-truth fence, and omitted the hard-MUST honesty rule, managed-runner finalize ownership, and concrete `scope_paths` | corrects `38xan-quv61`/`28fod-toq58` to `executed`, fences `docs/host-adapters.md` to registry truth per `34qek-kuy17`/`12vif-had28` `OQ-03`, enforces P13 no-em/en-dash rule, and adds full execution gate contract | Check R2 execution gate contract, P2/P13 documentation honesty, and Check R7 Set consistency |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 36gad-muc32 --history` (`plan_role: child`, `order: 4`, `set: kirorunner`, `from_spec: 72zaw-gop28`, `item_dependencies: executed:92tab-hes52, executed:38xan-quv61, executed:28fod-toq58`, `scope_paths: "TODO (comma-separated repo-relative paths or pathspecs)"`), 4 E-items (`E-02`..`E-05`) in 1 task group, orchestrator `12vif-had28` row 04.
1. Yes: modifies public CLI commands (`aw kiro run/review/runipd`, `aw run as`, `aw review/exec/plan --host kiro`), the versioned runner-profile schema (`agent_workflows/runner_profiles.py` adding `effort` and `"kiro"`), `git_commit_helper.py::KNOWN_RUNNERS`, `host_cmd.py::DEFAULT_HOSTS`, `completion.py`, observability readers, and user documentation (`docs/runner-profiles.md`, `README.md`, `CHANGELOG.md`), implementing `72zaw-gop28` R-07 and AC-05.
2. Yes: modifies `agent_workflows/git_commit_helper.py` (explicitly guarded commit module in Check T Q2) and `agent_workflows/runner_profiles.py` (security boundary guarding `FORBIDDEN_PROFILE_KEYS`, `FIELD_RE`, and pure-stdlib contract).
3. Cross-cutting: 4 E-items touching 12 production modules, 2 test suites, and 3 user-facing docs inside the 4-child `kirorunner` Set.
4. No (prior to fix): `scope_paths` in `.aw/records/meta/36gad-muc32.jsonl` was still the literal scaffold placeholder `"TODO (comma-separated repo-relative paths or pathspecs)"`, failing `IPD-M106` at `pre-execution`; populated with 18 concrete repo-relative paths per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1).
5. Yes: a defect in `runner_profiles.py` schema/validation, `HOST_BINARIES` Tier-5 auto-detection, `git_commit_helper.py::KNOWN_RUNNERS`, `cli.py` pass-through forwarding, or user-facing documentation could regress existing `oc`/`agy` profiles, break single-host `PATH` dispatch on V2 `kiro-cli` machines, drop valid commit trailers, or misrepresent Kiro support.
- AW-TIER: complex

### Step R1

- Checked: `agent_workflows/runner_profiles.py` (`ALLOWED_PROFILE_KEYS` 349-359, `FORBIDDEN_PROFILE_KEYS` 381-408, `FLAT_MODEL_RE` 436-438/895, `FIELD_RE` 441, `RunnerSpec` 444-468, `RUNNER_REGISTRY` 484-499, `resolve_for_state` / `HOST_BINARIES` 1950-2050); `agent_workflows/run_dispatch.py` (`RUNNER_ADAPTERS` 116-119, `dispatch_for_state` 333-376, `verb_route_help` 448-460); `agent_workflows/cli.py` (7377-7665, 25778-25935, 26639); `agent_workflows/completion.py` (285-325); `agent_workflows/run_analytics_sources.py` (`DRIVER_GENERATIONS` 140-145, `_GENERATION_HOSTS` 153-159, `FIXTURE_ONLY_SOURCES` 163-173); `agent_workflows/run_viewer.py` (1150-1167); `agent_workflows/run_dashboard.py` (875-899); `agent_workflows/runners_monitor.py` (249, 327-329); `agent_workflows/git_commit_helper.py` (`KNOWN_RUNNERS` 82-86); `agent_workflows/host_cmd.py` (`DEFAULT_HOSTS` 37); `docs/host-adapters.md` (1-53); `tests/test_hostdedup_third_host.py`; `tests/test_runner_profiles.py`; `tests/test_host_capability_extension.py`; spec `72zaw-gop28`; sibling plans `12vif-had28`, `34qek-kuy17`, `91nus-hir44`, `92tab-hes52`.
- Verified `38xan-quv61` and `28fod-toq58` are already `executed` on `main`, `ALLOWED_PROFILE_KEYS` currently lacks `"effort"`, `allow_flat` hardcodes `"agy"`, `HOST_BINARIES` drives Tier-5 unprobed `PATH` detection, and `docs/host-adapters.md` is registry-truth documentation.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `aw ipd lint --phase pre-execution` (exit 1 prior to fix: `IPD-S404` and `IPD-M106`), `production_checks.spec_plan_trace` on `72zaw-gop28` + `36gad-muc32`, E/V bijection (`E-02`..`E-05` to `V-02`..`V-05`), runtime-demonstration reachability, and execution gate contract.
- `F-01` (BLOCKER, FIXED): Populated 18 concrete repo-relative `scope_paths` in `.aw/records/meta/36gad-muc32.jsonl` via `agent_workflows.artifact_meta.append` per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1), clearing `IPD-M106`.
- `F-06` (HIGH, FIXED): Added qualified `72zaw-gop28 R-07` and `72zaw-gop28 AC-05` citations for `SPEC-PLAN-TRACE` and replaced four copy-pasted V-item strings with distinct, falsifiable, P16-compliant pasted-evidence demands covering each item plus `12vif-had28`'s whole-Set validation suite.
- `F-07` (MEDIUM, FIXED): Corrected stale `38xan-quv61`/`28fod-toq58` "pending" wording, added hard-MUST honesty rule, managed-runner vs outside-runner finalize ownership, concrete scope fence, and P16 behavioral test discipline.

### Step R3

- Checked: profile schema security boundary (`FIELD_RE` shell-safe validation for `effort`, `FORBIDDEN_PROFILE_KEYS` intact, pure-stdlib/no-subprocess boundary), CLI list-argv pass-through (`shell=False`, no flag re-injection, lazy driver import), and closed `KNOWN_RUNNERS` allowlist in `git_commit_helper.py`.
- `F-05` (HIGH, FIXED): Added explicit security guardrails across `E-02`, `E-03`, `E-04`, and `V-02`..`V-05`.

### Step R4

- Checked: exact `runner_profiles.py` / `run_dispatch.py` schema and `HOST_BINARIES` interaction (`F-02`), exact observability/attribution sites and `KIRO_HOST_LABELS` single-source-of-truth placement in `runner_shared.py` without importing `kiro_runipd.py` (`F-03`), honest documentation boundary (`F-04`), right-sizing/conceptual density, and `## Spec / documentation sync`.
- `F-02` (HIGH, FIXED): Specified `effort` key + `RunnerSpec.supports_effort`, `FLAT_MODEL_RE` for Kiro, explicit `validate_default=True`, keeping `HOST_BINARIES` free of unprobed `kiro-cli`, `run_dispatch.py::_dispatch_kiro`, and updated `38xan-quv61`/`28fod-toq58` to `executed`.
- `F-03` (HIGH, FIXED): Enumerated `runner_shared.py::KIRO_HOST_LABELS` promotion (with `kiro_runipd.py` importing it so `runner_shared.py` stays driver-independent), `run_analytics_sources.py`, `run_viewer.py`, `run_dashboard.py`, `runners_monitor.py`, `git_commit_helper.py::KNOWN_RUNNERS`, `host_cmd.py::DEFAULT_HOSTS`, and `tests/test_hostdedup_third_host.py`.
- `F-04` (HIGH, FIXED): Aligned `E-05` and `## Spec / documentation sync` with `34qek-kuy17`, `12vif-had28` `OQ-03`, and `GUIDING_PRINCIPLES.md` P2/P13 (honest capability-gated docs, no unproven live-support edits to `docs/host-adapters.md`, no em/en dashes in user-facing prose).
- Right-sizing: 4 cohesive E-items in Order 04 of the 4-child `kirorunner` Set; public registration, attribution, and honest docs must land together.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against the plan and repository code.
- Key persona catches consolidated into `F-01`..`F-08`: QA/QC (`F-01`, `F-06`, `F-07`), Testing/regression (`F-02` `HOST_BINARIES` trap, `F-03` `test_hostdedup_third_host.py` update, `F-06` distinct V-items, `F-07` P16 behavioral discipline), UI/UX (`F-04` honest capability-gated docs + P13 dash rule, `F-02` `verb_route_help`), Architect (`F-02` `effort` + `FLAT_MODEL_RE` + pure-stdlib boundary, `F-03` `KIRO_HOST_LABELS` single source of truth on `runner_shared.py` without driver import), Software engineer (`F-03` exact sites in `git_commit_helper.py`, `runners_monitor.py`, `run_dashboard.py`, `run_viewer.py`, `host_cmd.py`), Power user (`F-02` explicit Kiro selection without breaking Tier-5 V2 machines), Novice (`F-08` paths, acronyms, Mermaid diagram), Stakeholder (`F-04` honest V3 live-probe caveat per `12vif-had28` `OQ-03`).

### Step R6

- Checked: decomposition and splitting boundaries for `36gad-muc32` within Set `kirorunner`.
- No split recommended: `36gad-muc32` is Order 04 of the 4-child `kirorunner` Set and bundles public registration, attribution, honest docs, and whole-Set verification so no public surface attributes Kiro to `"unknown"`.

### Step R7

- Checked: cross-plan alignment across Set `kirorunner` (`12vif-had28`, `34qek-kuy17`, `91nus-hir44`, `92tab-hes52`, `36gad-muc32`) and spec `72zaw-gop28`.
- Verified handoffs across the entire Set: discharges `34qek-kuy17`'s `host_cmd.py::DEFAULT_HOSTS` carrier, respects `34qek-kuy17`'s `docs/host-adapters.md` registry-truth fence, preserves `91nus-hir44`'s `runner_shared.py` driver-independence invariant when promoting `KIRO_HOST_LABELS`, discharges `92tab-hes52`'s carrier for `runner_shared.py`/`run_analytics_sources.py`/`tests/test_hostdedup_third_host.py`, satisfies `12vif-had28`'s Cross-IPD checks and whole-Set validation suite, and aligns with `12vif-had28` `OQ-02` and `OQ-03`.

### Step S5

- Checked: `OQ-01` (already resolved, non-blocking), all findings `F-01`..`F-08`, and `askme.md` three-way sort.
- No blocking open questions require human input: `F-01` (`scope_paths` placeholder) is governed by maintainer ruling `12vif-had28` `OQ-02` (2026-12-05, Option 1), offline fake-CLI scope and live V3 gating are governed by maintainer ruling `12vif-had28` `OQ-03` (2026-12-05, Option 1), `effort` mapping is settled by `OQ-01` plus `runner_profiles.py` evidence, and reversible design details are recorded in `### Decisions` (`D-1`..`D-3`).

### Pass 2

- Triggered per Check S6 because `scope_paths` was updated in `.aw/records/meta/36gad-muc32.jsonl` and `E-02`..`E-05`/`V-02`..`V-05` were substantially hardened.
- Re-read revised `36gad-muc32` in full and verified Check P structural preservation (front matter, H2 headings/order, `E-02`..`E-05` / `V-02`..`V-05` IDs, checkbox/execution states, and `OQ-01` preserved). Verified `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` exit 0 (`clean`, 0 errors, 0 warnings, 1 `info` advisory `IPD-Z603` for 17 work `scope_paths`, justified in `Step R6` and Cohesion rationale because `KIRO_HOST_LABELS` promotion, public CLI/profile registration, observability/attribution consumers, and `tests/test_hostdedup_third_host.py` must land atomically), `aw ipd lint --phase pre-execution` clears `IPD-M106` (reporting only `IPD-S404` for pre-approval status), `check_engine.stale_record_scope_paths` reports `[]`, `check_engine.evaluate_review_finding_escalation` reports `[]`, `production_checks.spec_plan_trace` confirms `72zaw-gop28` `R-07` and `AC-05` are covered by `36gad-muc32` (completing 100% of `72zaw-gop28` `R-01`..`R-07` and `AC-01`..`AC-05` across Set `kirorunner`'s four children), and `aw check meta` is clean for `36gad-muc32`. No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | BLOCKER | IN-SCOPE | Executability (`IPD-M106`) | `.aw/records/meta/36gad-muc32.jsonl:1` (`scope_paths: "TODO ..."`); `aw ipd lint --phase pre-execution` (`IPD-M106`); `12vif-had28` `OQ-02` (resolved 2026-12-05 Option 1) | Metadata `scope_paths` was still the scaffold placeholder, failing `IPD-M106` at approval and `pre-execution` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Populated 18 concrete repo-relative `scope_paths` in `.aw/records/meta/36gad-muc32.jsonl` via `agent_workflows.artifact_meta.append` per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1); `IPD-M106` cleared and paths declared in the gate. |
| F-02 | HIGH | IN-SCOPE | Architecture / Correctness (`runner_profiles`) | `agent_workflows/runner_profiles.py` (`ALLOWED_PROFILE_KEYS` 349-359, `RunnerSpec` 444-468, `FLAT_MODEL_RE` 895, `resolve_for_state`/`HOST_BINARIES` 2042-2049); `agent_workflows/run_dispatch.py` (`RUNNER_ADAPTERS` 116-119, `verb_route_help` 448-460); `36gad-muc32` lines 43, 102 (`38xan-quv61`/`28fod-toq58` already `executed`) | `E-02` omitted concrete `effort` field/`RunnerSpec.supports_effort`, `FLAT_MODEL_RE` for Kiro model IDs, explicit `validate_default`, keeping unprobed `kiro-cli` out of Tier-5 `HOST_BINARIES` (preventing breakage on V2 machines), `run_dispatch.py::_dispatch_kiro`, and called executed `38xan-quv61`/`28fod-toq58` "pending" | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified exact `runner_profiles.py` and `run_dispatch.py` additions, guarded `HOST_BINARIES`, and corrected `38xan-quv61`/`28fod-toq58` status to `executed`. |
| F-03 | HIGH | UNDER-SCOPE | Cross-Plan / Observability & Attribution (R7) | `92tab-hes52` `## Deferred / out of scope` (81); `34qek-kuy17` `## Deferred / out of scope` (61); `agent_workflows/run_analytics_sources.py` (140-173); `agent_workflows/run_viewer.py` (1157-1166); `agent_workflows/run_dashboard.py` (875-899); `agent_workflows/runners_monitor.py` (249, 327-329); `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` (83-86); `agent_workflows/host_cmd.py::DEFAULT_HOSTS` (37); `tests/test_hostdedup_third_host.py` | `E-04` omitted concrete registration sites across `runner_shared.py::KIRO_HOST_LABELS` (defining canonically in `runner_shared.py` without importing `kiro_runipd.py`), `run_analytics_sources.py`, `run_viewer.py`, `run_dashboard.py`, `runners_monitor.py`, `git_commit_helper.py::KNOWN_RUNNERS`, `host_cmd.py::DEFAULT_HOSTS`, and `tests/test_hostdedup_third_host.py` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Enumerated every concrete file, symbol, and handoff in `E-04`, `E-05`, `## Proposed changes`, and `scope_paths`. |
| F-04 | HIGH | IN-SCOPE | Honest Documentation (P2 / P13) | `36gad-muc32` `## Spec / documentation sync` (67: `docs/host-adapters.md`); `docs/host-adapters.md` (45-48); `34qek-kuy17` `## Spec / documentation sync` (79); `12vif-had28` `OQ-03` (2026-12-05 Option 1); `GUIDING_PRINCIPLES.md` P2, P13 | Instructing edits to `docs/host-adapters.md` conflicted with `34qek-kuy17` and registry-truth rules, risked advertising unproven live Kiro support before an operator live V3 probe, and omitted P13's no-em/en-dash rule for user-facing docs | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Scoped user docs to `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md` with explicit capability-gated V3 caveats and P13 no-em/en-dash rule, leaving `docs/host-adapters.md` governed by registry truth. |
| F-05 | HIGH | UNDER-SCOPE | Security (Check R3) | `agent_workflows/runner_profiles.py` (`FORBIDDEN_PROFILE_KEYS` 381-408, `FIELD_RE` 441); `agent_workflows/cli.py` (25778-25935); `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS` (83-86) | Plan omitted `FIELD_RE` shell-safe validation for `effort`, `FORBIDDEN_PROFILE_KEYS`/pure-stdlib preservation, list-argv `shell=False` pass-through in `cli.py`, and closed allowlist preservation in `git_commit_helper.py::KNOWN_RUNNERS` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit security guardrails across `E-02`, `E-03`, `E-04`, and `V-02`..`V-05`. |
| F-06 | HIGH | UNDER-SCOPE | Executability (`SPEC-PLAN-TRACE` & V-items) | `.aw/records/meta/36gad-muc32.jsonl:5` (`from_spec: 72zaw-gop28`, post-cutover `20261204`); `36gad-muc32` E-02..E-05, V-02..V-05; `12vif-had28` `## Required tests / validation` (78); `agent_workflows/production_checks.py::spec_plan_trace` | Missing qualified `72zaw-gop28 R-07` and `72zaw-gop28 AC-05` citations required by `SPEC-PLAN-TRACE`, and `V-02`..`V-05` carried four identical copy-pasted `Required evidence` strings | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `72zaw-gop28 R-07` and `72zaw-gop28 AC-05` citations and wrote distinct, falsifiable, P16-compliant pasted-evidence demands covering each item plus `12vif-had28`'s whole-Set validation suite. |
| F-07 | MEDIUM | IN-SCOPE | Executability (Gate & P16) | `36gad-muc32` `## Approval and execution gate` (97-102), E-05 (26-29); `GUIDING_PRINCIPLES.md` P16 | Execution gate was stale on `38xan-quv61`/`28fod-toq58` and omitted the hard-MUST honesty rule, managed-runner finalize ownership, and concrete scope fence; `E-05` omitted P16 behavioral-test discipline | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Completed the execution gate contract and added P16 behavioral testing discipline to `E-05` and `V-05`. |
| F-08 | MEDIUM | IN-SCOPE | Technical Writing (Check P) | `36gad-muc32` lines 10, 14, 18, 22, 33-35, 39, 44, 50, 67; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(a)-(b) | Bare filenames without repo-relative paths or symbol anchors, unexplained acronyms (`CLI`, `argv`) and bare IDs, and missing Mermaid integration diagram | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified all repo-relative paths and `path::Symbol` anchors, grounded acronyms and artifact IDs on first use, and added a matching Mermaid flowchart in `## Proposed changes (ordered, validatable)`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `36gad-muc32`'s `scope_paths` placeholder (`IPD-M106`) be resolved? | Populate 18 concrete repo-relative `scope_paths` via `agent_workflows.artifact_meta.append` | Park a duplicate human question already answered at Set level in `12vif-had28` `OQ-02` | Maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1); `askme.md` approved decision rule (c) | yes |
| D-2 | Should `36gad-muc32` add `"kiro": "kiro-cli"` to `runner_profiles.py::HOST_BINARIES` for Tier-5 `PATH` auto-detection? | No; keep `HOST_BINARIES` free of unprobed `kiro-cli` because `runner_profiles.py` is pure stdlib (no subprocesses) and cannot distinguish V2 from V3, so adding it would break Tier-5 single-host detection on machines with V2 `kiro-cli` | Add `"kiro": "kiro-cli"` to `HOST_BINARIES` (triggers multi-host refusal whenever V2 `kiro-cli` coexists with `oc` or `agy`) | `agent_workflows/runner_profiles.py::resolve_for_state` (2042-2049), pure-stdlib invariant (365-368); observed local `kiro-cli 2.21.0`; `12vif-had28` `OQ-03` | yes |
| D-3 | How should `36gad-muc32` promote `KIRO_HOST_LABELS` without violating `runner_shared.py`'s driver-independence invariant? | Move the `KIRO_HOST_LABELS = HostLabels(...)` definition into `agent_workflows/runner_shared.py` and import it from `agent_workflows/kiro_runipd.py`, matching `OC_HOST_LABELS` and `AGY_HOST_LABELS` | Import `KIRO_HOST_LABELS` from `kiro_runipd.py` inside `runner_shared.py` (violates `91nus-hir44`'s driver-independence invariant) | `agent_workflows/runner_shared.py::OC_HOST_LABELS` / `AGY_HOST_LABELS` (40730-40765); `91nus-hir44` E-02/E-04; `GUIDING_PRINCIPLES.md` P8 | yes |

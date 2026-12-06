---
subject: 91nus-hir44
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91nus-hir44.jsonl; use `aw show 91nus-hir44`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91nus-hir44

## Subject-Path

.aw/records/plans/pending/20261204-kirorunner-02-91nus-hir44-extract-the-host-neutral-queue-driver-adapter-seam.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, E-02..E-04, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope` | bare filenames (`runner_shared.py`, `oc_runipd.py`, `agy_runipd.py`), unexplained `argv`, and bare IDs (`92tab-hes52`, `72zaw-gop28`, `34qek-kuy17`) | expands acronyms and grounds artifact IDs on first use; qualifies every module and symbol with repo-relative `path::Symbol` anchors | Check P Section 11.1 and technical-writing Requirements 1 and 4 |
| `## Proposed changes (ordered, validatable)` | four short bullets with no architecture diagram | adds a matching Mermaid flowchart and concrete per-module steps for `runner_shared.py`, `oc_runipd.py`, `agy_runipd.py`, and `tests/test_runner_queue_binding.py` | technical-writing Requirement 12(a)-(b) (4+ components and branching dispatch flow) |
| `## Validation and cross-check` V-02..V-04 | three identical copy-pasted evidence strings | distinct, item-specific, P16-compliant pasted-evidence demands with qualified `72zaw-gop28 R-06` citations | Check R2 E/V specificity, P16 behavioral discipline, and `SPEC-PLAN-TRACE` |
| `## Approval and execution gate` | omitted hard-MUST honesty rule, managed-runner finalize ownership, declared `scope_paths`, and `12vif-had28` `OQ-02`/`OQ-03` alignment | adds full execution contract with hard-MUST honesty rule, conditional managed-runner vs outside-runner finalize wording, concrete 5-path scope fence, and `12vif-had28` `OQ-02`/`OQ-03` alignment | Check R2 execution gate contract and Check R7 Set consistency |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 91nus-hir44 --history` (`plan_role: child`, `order: 2`, `set: kirorunner`, `from_spec: 72zaw-gop28`, `item_dependencies: executed:34qek-kuy17`, `scope_paths: "TODO (comma-separated repo-relative paths or pathspecs)"`), 3 E-items (`E-02`..`E-04`) in 1 task group, orchestrator `12vif-had28` row 02.
1. Yes: defines the shared queue-driver adapter seam (`HostQueueBinding`, `run_queue_core`) in `agent_workflows/runner_shared.py` relied on by `oc_runipd.py`, `agy_runipd.py`, and downstream child `92tab-hes52` (`kiro_runipd.py`), implementing `72zaw-gop28` R-06.
2. Yes: refactors queue dispatch and item execution in `agent_workflows/runner_shared.py`, `agent_workflows/oc_runipd.py`, and `agent_workflows/agy_runipd.py` that orchestrate isolated git worktrees, lane containment, integration merges to main, stop triggers, and review sweeps.
3. Moderately cross-cutting: 3 E-items refactoring three core runner modules (`runner_shared.py` 64,551 lines, `oc_runipd.py` 6,348 lines, `agy_runipd.py` 5,340 lines) plus parity and third-host behavioral tests inside the 4-child `kirorunner` Set.
4. No (prior to fix): `scope_paths` in `.aw/records/meta/91nus-hir44.jsonl` was still the literal scaffold placeholder `"TODO (comma-separated repo-relative paths or pathspecs)"`, failing `IPD-M106` at `pre-execution`; populated with 5 concrete repo-relative paths per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1).
5. Yes: a mistake in late-bound collaborator resolution, follow-up launcher argument marshalling, cross-host session isolation, or host attribution could silently regress OpenCode/Antigravity runs, misattribute durable finalize records, or strand lanes.
- AW-TIER: complex

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`HostLabels` 40605-40765, `execute_item_core` 49675-58003, `resume_via_launcher` 33042-33105, `_integrate_production_lane_with_conformance_retry` 35067/35142, `handle_review_orchestrator_readiness` 35328/35581, `run_review_sequence` 35701/35893, `perform_carrier_verification` 40972/41006, `_detect_state_host` 23955, `_host_key_for_labels` 23973, `enforce_orchestrator_probe_gate` 25922/25965, `check_runaway_escalation` 30755/30859, `build_resume_argv` 45682-45726, `perform_coordinator_proposal_file` 59292/59777/60147, `render_unclosed_report` 62014/62062); `agent_workflows/oc_runipd.py` (`execute_item` 3593-3688, `run_queue` 4056-4869); `agent_workflows/agy_runipd.py` (`execute_item` 3233-3332, `run_queue` 3383-4116); `agent_workflows/host_sandbox_profile.py` (`_capture_turn_argv` 1299-1325); `tests/test_hostdedup_third_host.py`; `tests/test_runner_fallback_bindings.py`; `tests/test_runner_delegation_and_host_independence.py`; `tests/test_oc_runipd.py` and `tests/test_agy_runipd_cli.py` patch targets; spec `72zaw-gop28`; research `52vef-hed48`; sibling plans `12vif-had28`, `34qek-kuy17`, `92tab-hes52`, `36gad-muc32`.
- Verified that `oc_runipd.py::execute_item` and `agy_runipd.py::execute_item` already delegate to `runner_shared.py::execute_item_core`, whereas `run_queue` is duplicated (516 identical functional lines each, differing only in 14 host-label/token substitutions and `retry_incomplete` default). Uncovered 13 hardcoded `if host_labels == OC_HOST_LABELS:` `resume_via_launcher` branches, 5 binary `host_name = "agy" if "agy" in host_labels.id else "oc"` sites in `execute_item_core`, and 6 binary host-resolution switches across `runner_shared.py` (`F-02`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `aw ipd lint --phase pre-execution` (exit 1 prior to fix: `IPD-S404` and `IPD-M106`), `production_checks.spec_plan_trace` on `72zaw-gop28` + `91nus-hir44`, E/V bijection (`E-02`..`E-04` to `V-02`..`V-04`), runtime-demonstration reachability, and execution gate contract.
- `F-01` (BLOCKER, FIXED): Populated 5 concrete repo-relative `scope_paths` in `.aw/records/meta/91nus-hir44.jsonl` via `agent_workflows.artifact_meta.append` per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1), clearing `IPD-M106`.
- `F-03` (HIGH, FIXED): Specified concrete `HostQueueBinding` / `FollowupTurnRequest` / `run_queue_core` contract, backward compatibility for direct `execute_item_core` callers, late-bound host-module resolution, and positional launcher preservation via `resume_via_launcher`.
- `F-04` (HIGH, FIXED): Added qualified `72zaw-gop28 R-06` citations across `E-02`..`E-04` and `V-02`..`V-04` and replaced copy-pasted V-item strings with distinct, falsifiable, P16-compliant pasted-evidence demands.
- `F-06` (MEDIUM, FIXED): Added hard-MUST honesty rule, managed-runner vs outside-runner finalize ownership, concrete scope fence, and P16 behavioral test constraint.

### Step R3

- Checked: fail-closed construction of `HostQueueBinding` (no silent defaults that could misattribute durable finalize/audit records), verifier fresh-session enforcement (never forwarding executor `session_id` or `use_continue=True`), explicit `work_dir` propagation into isolated lanes, cross-host session clearing (`_host_key_for_labels` / `_detect_state_host`) so third-host sessions never collide with OpenCode or Antigravity, and zero `shell=True` or secret logging introduced.
- `F-05` (HIGH, FIXED): Added explicit fail-closed binding, fresh-session verifier, `work_dir` propagation, and cross-host session-isolation requirements to `E-02`, `E-03`, and `E-04`/`V-02`/`V-04`.

### Step R4

- Checked: architectural truth (`execute_item_core` already exists vs duplicated 516-line `run_queue` and 24 binary OC/AGY sites inside `runner_shared.py`), anti-regression on monkeypatch targets (`tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_runner_fallback_bindings.py`, `tests/test_host_sandbox_profile.py`, `tests/test_hostdedup_third_host.py`), `mypy` validation scope, right-sizing/conceptual density, and `## Spec / documentation sync`.
- `F-02` (HIGH, FIXED): Updated `## Project conventions discovered`, `## Findings`, `E-02`, `E-03`, and `## Proposed changes` to name `run_queue_core` extraction and eliminate all 13 `OC_HOST_LABELS` `resume_via_launcher` branches, 5 binary `host_name` sites, and 6 binary host-resolution fallbacks in `runner_shared.py`.
- Right-sizing: 3 cohesive E-items in one bounded refactor child (E-02 shared seam + binary-branch removal in `runner_shared.py`, E-03 existing-driver adoption in `oc_runipd.py` + `agy_runipd.py`, E-04 behavioral tests in `tests/test_runner_queue_binding.py`).

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against the plan and repository code.
- Key persona catches consolidated into `F-01`..`F-08`: QA/QC (`F-01`, `F-04`, `F-06`), Testing/regression (`F-03` monkeypatch & positional-fake traps, `F-04` distinct V-items, `F-06` P16 behavioral tests, `F-07` `test_hostdedup_third_host.py` 2-host guard), Architect (`F-02` 24 hidden binary OC/AGY traps in `runner_shared.py`, `F-03` clean binding vs raw event parsing, `F-07` `92tab-hes52` seam contract), Software engineer (`F-02` `check_runaway_escalation` bug and `resume_via_launcher` signature preservation, `F-03` `agy_runipd.run_queue` default `retry_incomplete=False`), Security/Power user (`F-05` cross-host session clearing & fresh verifier session), Novice (`F-08` path/symbol anchors, acronyms, Mermaid diagram), Stakeholder (`F-07` `12vif-had28` `OQ-02`/`OQ-03` alignment).

### Step R6

- Checked: decomposition and splitting boundaries for `91nus-hir44` within Set `kirorunner`.
- No split recommended: `91nus-hir44` is already Order 02 of the 4-child `kirorunner` Set and forms one cohesive internal refactor whose two halves (seam definition and existing-driver adoption) are required to land together by resolved `OQ-01`.

### Step R7

- Checked: cross-plan alignment across Set `kirorunner` (`12vif-had28`, `34qek-kuy17`, `91nus-hir44`, `92tab-hes52`, `36gad-muc32`) and spec `72zaw-gop28`.
- `F-07` (MEDIUM, FIXED): Named `HostQueueBinding`, `FollowupTurnRequest`, and `run_queue_core` explicitly for `92tab-hes52` to consume (per `12vif-had28` `## Cross-IPD validation`), fenced `KIRO_HOST_LABELS` and `kiro_runipd.py` to `92tab-hes52` so `tests/test_hostdedup_third_host.py` stays green, and aligned `91nus-hir44` with maintainer rulings `12vif-had28` `OQ-02` and `OQ-03` (`item_dependencies: executed:34qek-kuy17` transitively gates on `state:spec:approved:72zaw-gop28`).

### Step S5

- Checked: `OQ-01` (already resolved, non-blocking), all findings `F-01`..`F-08`, and `askme.md` three-way sort.
- No blocking open questions require human input: `F-01` (`scope_paths` placeholder) is governed by the maintainer's recorded Set-wide ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1), `72zaw-gop28` sequencing/offline scope is governed by `12vif-had28` `OQ-03` (2026-12-05, Option 1), and all internal seam design details are reversible (`D-1`..`D-4` recorded in `### Decisions`).

### Pass 2

- Triggered per Check S6 because `scope_paths` was updated in `.aw/records/meta/91nus-hir44.jsonl` and `E-02`..`E-04`/`V-02`..`V-04` were substantially hardened.
- Re-read revised `91nus-hir44` in full and verified Check P structural preservation (front matter, H2 headings/order, `E-02`..`E-04` / `V-02`..`V-04` IDs, checkbox/execution states, and `OQ-01` preserved). Verified `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` exit 0 (`clean`, 0 findings), `aw ipd lint --phase pre-execution` clears `IPD-M106` (reporting only `IPD-S404` for pre-approval status), `check_engine.stale_record_scope_paths` reports `[]`, `check_engine.evaluate_review_finding_escalation` reports `[]`, `production_checks.spec_plan_trace` recognizes `72zaw-gop28 R-06` on `91nus-hir44`, and `aw check meta` is clean. No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | BLOCKER | IN-SCOPE | Executability (`IPD-M106`) | `.aw/records/meta/91nus-hir44.jsonl:1` (`scope_paths: "TODO ..."`); `aw ipd lint --phase pre-execution` (`IPD-M106`); `12vif-had28` `OQ-02` (resolved 2026-12-05 Option 1) | Metadata `scope_paths` was still the scaffold placeholder, causing blocking error `IPD-M106` at approval and `pre-execution` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Populated 5 concrete repo-relative `scope_paths` in `.aw/records/meta/91nus-hir44.jsonl` via `agent_workflows.artifact_meta.append` per maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1); `IPD-M106` cleared and paths listed in gate. |
| F-02 | HIGH | IN-SCOPE | Architecture / Correctness | `agent_workflows/oc_runipd.py::execute_item` (3593-3688), `run_queue` (4056-4869); `agent_workflows/agy_runipd.py::execute_item` (3233-3332), `run_queue` (3383-4116); `agent_workflows/runner_shared.py` (13 `if host_labels == OC_HOST_LABELS:` `resume_via_launcher` sites at 35142, 35581, 35893, 41006, 52194, 53310, 53791, 55016, 55706, 56678, 56852, 57006, 57194; 5 binary `host_name` sites at 54925, 55154, 55627, 55844, 55971; binary switches at 23955, 23973, 25965, 30859, 59777, 60147, 62062) | Plan misstated that `execute_item` was not yet shared and omitted 24 hardcoded binary `OC`/`AGY` branches inside `runner_shared.py` that would silently pass Antigravity's follow-up signature and OpenCode's host key to any third host | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `## Project conventions discovered` and `## Findings`; updated `E-02` and `## Proposed changes` to extract `run_queue_core` and eliminate all 13 `OC_HOST_LABELS` `resume_via_launcher` branches and 11 binary host-key/label switches via `HostQueueBinding` and `HostLabels` lookup. |
| F-03 | HIGH | UNDER-SCOPE | Executability / Anti-Regression | `91nus-hir44` E-02/E-03; `agent_workflows/runner_shared.py::resume_via_launcher` (33042-33105), `execute_item_core` (49675-49850); `agent_workflows/host_sandbox_profile.py::_capture_turn_argv` (1299-1325); `tests/test_runner_fallback_bindings.py` (100-112); `tests/test_agy_runipd_cli.py` | Plan placed stream parsing/session extraction in the queue binding instead of host launchers, omitted the concrete binding shape, and did not mandate backward compatibility for direct `execute_item_core` callers, late-bound monkeypatch resolution, `agy_runipd.run_queue`'s `retry_incomplete=False` default, or positional launcher shape | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Defined `HostQueueBinding` and `FollowupTurnRequest` concretely in `E-02`, preserved `execute_item_core` legacy kwargs, and required per-call late-bound module resolution plus positional `resume_via_launcher` forwarding in `E-03`. |
| F-04 | HIGH | UNDER-SCOPE | Executability (`SPEC-PLAN-TRACE` & V-items) | `.aw/records/meta/91nus-hir44.jsonl:5` (`from_spec: 72zaw-gop28`, post-cutover `20261204`); `91nus-hir44` E-02..E-04, V-02..V-04; `agent_workflows/production_checks.py::spec_plan_trace` | Missing qualified `72zaw-gop28 R-06` citations required by `SPEC-PLAN-TRACE`, and `V-02`..`V-04` carried three identical copy-pasted `Required evidence` strings | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `72zaw-gop28 R-06` citations to `E-02`..`E-04` and `V-02`..`V-04` and wrote distinct, falsifiable, P16-compliant pasted-evidence requirements for `V-02`, `V-03`, and `V-04`. |
| F-05 | HIGH | UNDER-SCOPE | Security (Check R3) | `agent_workflows/runner_shared.py::HostLabels` (40605-40615), `_host_key_for_labels` (23973-23975), `_detect_state_host` (23955-23970), `execute_item_core` (50159, 51722); spec `72zaw-gop28` R-03, R-04, R-06 | Plan omitted fail-closed no-defaults binding construction, verifier fresh-session and `work_dir` propagation invariants, and cross-host session clearing for third hosts | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added fail-closed no-defaults `HostQueueBinding` construction, fresh-session + `work_dir` verifier contract, and cross-host session-clearing requirements to `E-02`, `E-03`, and `E-04`/`V-02`/`V-04`. |
| F-06 | MEDIUM | IN-SCOPE | Executability (Gate & P16) | `91nus-hir44` `## Approval and execution gate` (90-95), E-04 (22-25); `GUIDING_PRINCIPLES.md` P16 | Execution gate omitted the hard-MUST paste-actual-output honesty rule, managed-runner finalize ownership clause, and concrete scope fence; `E-04` omitted the P16 behavioral-test requirement for driver independence | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the hard-MUST honesty rule, conditional managed-runner vs outside-runner finalize wording, concrete scope fence, and P16 fresh-subprocess `sys.meta_path` testing requirement to `E-04`, `V-04`, and the gate. |
| F-07 | MEDIUM | IN-SCOPE | Cross-Plan Consistency (R7) | `12vif-had28` `## Cross-IPD validation` (62), `OQ-02`, `OQ-03`; `92tab-hes52` E-02/E-03; `tests/test_hostdedup_third_host.py` (436-441, 672) | Plan did not name the exported binding/queue symbols for `92tab-hes52` to consume, did not fence `KIRO_HOST_LABELS` to `92tab-hes52` (avoiding breaking `test_hostdedup_third_host.py`'s 2-host guard), and omitted `12vif-had28` `OQ-03` offline-test alignment | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `HostQueueBinding`, `FollowupTurnRequest`, and `run_queue_core` for `92tab-hes52`, fenced `KIRO_HOST_LABELS` to `92tab-hes52`, specified exact `mypy`/`pytest` commands, and aligned with `12vif-had28` `OQ-02`/`OQ-03`. |
| F-08 | MEDIUM | IN-SCOPE | Technical Writing (Check P) | `91nus-hir44` lines 14, 18, 29-31, 37-42, 46, 64; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(a)-(b) | Bare filenames without repo-relative paths or symbol anchors, unexplained `argv` acronym and bare artifact IDs, and missing Mermaid architecture/dispatch diagram | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified all repo-relative paths and `path::Symbol` anchors, grounded acronyms and artifact IDs on first use, and added a matching Mermaid flowchart in `## Proposed changes (ordered, validatable)`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `91nus-hir44`'s `scope_paths` placeholder (`IPD-M106`) be resolved? | Populate 5 concrete repo-relative `scope_paths` (`agent_workflows/runner_shared.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, `tests/test_runner_queue_binding.py`, and `91nus-hir44`'s own plan path) via `agent_workflows.artifact_meta.append` | Park a duplicate human question already answered at Set level in `12vif-had28` `OQ-02` | Maintainer ruling in `12vif-had28` `OQ-02` (2026-12-05, Option 1: populate concrete `scope_paths` for `12vif-had28` and its children via `artifact_meta.append`); `askme.md` approved decision rule (c) | yes |
| D-2 | Should the queue-driver binding own raw stream parsing/session extraction or turn-level launch callbacks (`spawn_executor`, `spawn_verifier`, `spawn_followup`)? | Turn-level callbacks (`HostQueueBinding` with `spawn_executor`, `spawn_verifier`, `spawn_followup`, optional `observe_host_model`) while each host launcher (`run_opencode`, `run_agy_turn`, future `run_kiro_turn`) retains its own subprocess/stream/session logic | Move stream parsers and session extractors into `runner_shared.py` (forces unnecessary rewrite of `oc_runipd.py` and `agy_runipd.py` and breaks `host_sandbox_profile.py::_capture_turn_argv`) | `agent_workflows/oc_runipd.py::execute_item` (3593-3688); `agent_workflows/agy_runipd.py::execute_item` (3233-3332); `agent_workflows/runner_shared.py::execute_item_core` (49675-49690); `GUIDING_PRINCIPLES.md` P6 | yes |
| D-3 | Should `91nus-hir44` break `execute_item_core`'s existing keyword-only signature or add `binding: HostQueueBinding | None = None` alongside it? | Add `binding: HostQueueBinding | None = None` while preserving backward-compatible keyword parameters for direct callers | Replace all existing keyword parameters immediately (breaks direct callers in `tests/test_runner_fallback_bindings.py`, `tests/test_companion_runner_integration.py`, `tests/test_action_table_runner_parity.py`) | `tests/test_runner_fallback_bindings.py` (100-112); `agent_workflows/runner_shared.py::execute_item_core` (49675-49690) | yes |
| D-4 | Should `91nus-hir44` also add `state:spec:approved:72zaw-gop28` directly to `item_dependencies`? | Keep `item_dependencies: executed:34qek-kuy17` unchanged because `34qek-kuy17` already declares `state:spec:approved:72zaw-gop28` and `12vif-had28` row 02 sequences `91nus-hir44` strictly after `34qek-kuy17` | Duplicate `state:spec:approved:72zaw-gop28` on every downstream child | `.aw/records/meta/34qek-kuy17.jsonl:8`; `.aw/records/meta/91nus-hir44.jsonl:3`; `12vif-had28` `## Child IPDs, sequence, and dependencies` row 02 | yes |

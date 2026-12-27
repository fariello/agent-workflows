---
subject: 90quv-qem55
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90quv-qem55.jsonl; use `aw show 90quv-qem55`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 90quv-qem55

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01` item 3, `E-02` item 2, `E-03` item 4, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Instructed patching `ensure_frozen_host_capabilities` to return a bare `HostSandboxCapabilities()` | Replaced with a worker-process-cached wrapper around real `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` returning `HostSandboxCapabilities.from_dict(cached.to_dict())`, patched on both `host_sandbox_profile` and the runner module (`runners/oc.py`, `runners/codex.py`) in non-sandbox scopes | Prevents `preflight_host_capabilities("execute", ...)` fail-closed refusal (`supports_fresh_verifier_session=False`) and covers `agent_workflows/runner_shared.py::_initialize_run_core_once`'s direct `detect_host_capabilities` call (`PR-001`) |
| `E-02` items 2-3, `## Findings`, `## Proposed changes` | Instructed unconditionally passing `--quiet` in `_run_driver_inproc` and ambiguously passing `--no-validate` across `start` and `resume` | Restricted `--quiet` injection to `start`/`resume`/implicit-`start` (excluding `status`/`report`/`stop`/`integrate`/`audit`) and specified `--no-validate` on `start` only (never `resume`, which inherits `validate=False` from `state.json`) | Prevents `exit 2: unrecognized arguments` failures verified against `agent_workflows/runners/agy.py::build_parser` (`PR-002`) |
| `E-01`..`E-04`, `## Required tests / validation`, `V-01`..`V-03` | Used collected test counts (`after >= before`) as a validation bar | Replaced collected-count bars with same-host pre-edit vs post-edit 0-failure pass outputs and measurable wall-clock reduction plus `git diff` confirming zero deleted tests/assertions, preserved boundary tests, and zero code-pinning checks | Conforms to `.aw/system/workflows/plan-review/steps/r2-executability.md` re-derivation convention (`PR-003`) |
| `E-01` item 2, `## Proposed changes (ordered, validatable)` | Listed `TestDeferredReattemptBacklogCloseCoordinatorWorktree` as if it defined its own `_state_and_item` and showed a task-funnel Mermaid diagram (`E1/E2/E3 -> E4`) | Noted inheritance from `FailClosedIntegrationGuardTests._state_and_item`, split long instructions into crisp active-voice sentences, and replaced the diagram with a branching runtime fixture-guard flowchart | Conforms to `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 2, 4, and 12(b)/(e) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 90quv-qem55`, `.aw/records/meta/90quv-qem55.jsonl`, `.aw/records/plans/pending/20261226-testeff5-05-90quv-qem55-optimize-test-oc-runipd-test-ipdrunner-runagy-shim-and-test.ipd.md`, and Set `testeff5` orchestrator `56mew-few55` (4 `E-*` items across 3 task groups, 3 `scope_paths`: `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_codex_runipd.py`; child plan Order 05 of Set `testeff5`, `from_backlog: 36vip-buv51`, `item_dependencies: none`, no `.spec.md` edits).

1. No: modifies three test files only with zero changes to specifications, CLI options, output formats, or public interfaces.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four cohesive execution items across three runner test suites sharing the same fixture-bottleneck patterns.
4. Yes: `scope_paths` explicitly declares all three modified test files.
5. Yes (bounded): over-broad patching of `detect_host_capabilities`, `inproc_pinned_cli`, or `--quiet` could weaken sandbox/pinning test coverage or break `preflight_host_capabilities` / subcommand CLI parsing (addressed by `PR-001` and `PR-002`, and gated by post-commit `tools/mutation_probe.py` checks).

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-testeff5-05-90quv-qem55-optimize-test-oc-runipd-test-ipdrunner-runagy-shim-and-test.ipd.md` (0 unresolved across 66 checked pre-edit; re-verified post-edit), `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_codex_runipd.py`, `tests/support.py::inproc_pinned_cli`, `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities`, `agent_workflows/host_sandbox_profile.py::detect_host_capabilities`, `agent_workflows/host_sandbox_profile.py::preflight_host_capabilities`, `agent_workflows/runner_shared.py::_initialize_run_core_once`, `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities`, `agent_workflows/runner_shared.py::execute_item_core`, `agent_workflows/runners/oc.py::integrate_lane_branch`, `agent_workflows/runners/agy.py::render_agy_event`, `agent_workflows/runners/agy.py::build_parser`, `agent_workflows/runners/codex.py::run_codex_turn`, backlog `36vip-buv51`, orchestrator `56mew-few55`, and carrier `38wat-yib42`.
- Empirically verified against the codebase that `preflight_host_capabilities("execute", HostSandboxCapabilities(), ...)` returns `ok=False, missing=('supports_fresh_verifier_session',)` (`PR-001`), that `agent_workflows/runner_shared.py::_initialize_run_core_once` calls `host_sandbox_profile.detect_host_capabilities` directly (`PR-001`), that `agy.build_parser()` rejects `--quiet` on `status`/`report` and `--no-validate` on `resume` with exit 2 (`PR-002`), and that all three `V-04` mutation targets exist and are exercised by their respective test files.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, clean) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths` (3 test files, disjoint from all sibling Set `testeff5` plans Orders 01-04 and 06-07), `item_dependencies: none`, execution contract in `## Approval and execution gate` (resolved open questions, non-stopping scope fence, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), `## Deferred / out of scope` carrier (`- Carrier: 38wat-yib42`), and absence of disguised human preconditions (`IPD-Q502`).
- Replaced collected-count validation bars in `V-01`..`V-03` with behavioral diff and same-host wall-clock evidence (`PR-003`).

### Step R3

- Checked: Security and privacy across all three declared test files. No secrets, production files, or guarded modules are modified. Verified that `test_hardened_execution_profile_refusals_and_enforcement`, `test_driver_begin_and_driver_finalize_use_pinned_module_argv`, `StallWatchdogTests`, real sandbox/hardened-profile tests, and redaction tests remain explicitly excluded from capability memoization and `inproc_pinned_cli`.

### Step R4

- Checked: Correctness and data integrity, architecture and operability, anti-regression and domain invariants, testing and verification, KISS and right-sizing (4 focused E-items across 3 test files; no split needed), and `## Spec / documentation sync` (confirmed `N/A` truthful: test fixtures only).
- Fixed two execution-breaking factual defects (`PR-001`, `PR-002`) so the plan executes cleanly on the first pass without failing `preflight_host_capabilities` or `runagy` argument parsing.

### Step S5

- Checked: `## Open questions`, `## Goal`, `E-01`..`E-04`, and `## Approval and execution gate` for open questions, disguised prose preconditions (`IPD-Q502`), unfixed `HIGH`/`BLOCKER` findings, or irreversible reviewer decisions. Confirmed zero open questions, zero disguised preconditions, and all four findings (`PR-001`..`PR-004`) resolved and `FIXED` in place with Low Remediation Risk.

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all four findings were swept across every section (`## Goal`, `E-01`..`E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, `## Required tests / validation`, `V-01`..`V-03`), and post-edit `aw ipd lint --phase review-finalize --agent` and `aw check citations` confirm zero structural or citation issues.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R1 References / R4 Correctness | `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities:110-163`; `agent_workflows/host_sandbox_profile.py::preflight_host_capabilities:2606-2645`; `agent_workflows/runner_shared.py::_initialize_run_core_once:53719`; `agent_workflows/runners/oc.py:2460-2466`; `agent_workflows/runners/codex.py:945-951` | `E-01` item 3, `E-02` item 2, and `E-03` item 4 instructed patching `ensure_frozen_host_capabilities` to return a bare `HostSandboxCapabilities()`. Bare `HostSandboxCapabilities()` has `supports_fresh_verifier_session=False`, causing `preflight_host_capabilities("execute", ...)` to fail closed and refuse every `execute` item; additionally, `agent_workflows/runner_shared.py::_initialize_run_core_once` calls `host_sandbox_profile.detect_host_capabilities` directly and `oc.py`/`codex.py` pass their own module-bound `detect_host_capabilities`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the bare-snapshot patch across `E-01` item 3, `E-02` item 2, `E-03` item 4, `## Goal`, `## Project conventions discovered`, `## Findings`, and `## Proposed changes` with a worker-process-cached wrapper around real `host_sandbox_profile.detect_host_capabilities` returning `HostSandboxCapabilities.from_dict(cached.to_dict())`, patched on both `host_sandbox_profile` and the runner module (`oc.py`/`codex.py`) in non-sandbox scopes. |
| PR-002 | HIGH | IN-SCOPE | R1 References / R4 Correctness | `agent_workflows/runners/agy.py::build_parser:3740-4040`; `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests._run_driver_inproc:604-666`; `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_runagy_status_and_report_commands:1040-1102`; `tests/test_ipdrunner_runagy_shim.py::AgyExecutionLifecycleTests.test_stall_timeout_and_resume_recovery:972-1038` | `agent_workflows/runners/agy.py::build_parser` rejects `--quiet` on `status` and `report` subcommands (exit 2) and rejects `--no-validate` on `resume` (exit 2). Unconditionally appending `--quiet` in `_run_driver_inproc` would break `test_runagy_status_and_report_commands`, and passing `--no-validate` to `resume` would break `test_stall_timeout_and_resume_recovery`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 2 to append `--quiet` only for `start`, `resume`, or implicit-`start` invocations when no output-mode flag is already present, and updated `E-02` item 3 and `## Proposed changes` item 2 to pass `--no-validate` only on the `start` invocation (never `resume`, which inherits `validate=False` from `state.json`). |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md:60`; plan `E-01`..`E-04`, `## Required tests / validation`, `V-01`..`V-03` | `V-01`, `V-02`, and `V-03` used collected test counts (`after >= before`) as a validation bar instead of demanding preserved behaviors via `git diff` plus same-host 0-failure pass outputs and wall-clock reduction. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01`, `V-02`, and `V-03` (and aligned `E-01`..`E-04` and `## Required tests / validation`) to require same-host pre-edit vs post-edit 0-failure pass outputs and measurable wall-clock reduction paired with `git diff` confirming zero deleted tests/assertions, preserved boundary tests, and zero code-pinning checks. |
| PR-004 | LOW | IN-SCOPE | P Proofreading (Technical Writing Reqs 2, 4, 12) | `.aw/system/workflows/technical-writing/technical-writing.md:29-54`; plan `E-01` item 2, `## Proposed changes (ordered, validatable)` | `E-01` item 2 did not note that `TestDeferredReattemptBacklogCloseCoordinatorWorktree` inherits `_state_and_item` from `FailClosedIntegrationGuardTests`, several steps packed nested parentheticals into long sentences, and the Mermaid diagram only showed a 3-to-1 task funnel rather than the runtime branching fixture guard flow. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `_state_and_item` inheritance, tightened prose into active-voice sentences, and replaced the Mermaid flowchart with a branching runtime fixture-guard flow matching `E-01`..`E-03`. |

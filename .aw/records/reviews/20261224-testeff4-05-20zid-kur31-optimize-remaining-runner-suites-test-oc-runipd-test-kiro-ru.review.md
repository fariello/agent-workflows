---
subject: 20zid-kur31
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/20zid-kur31.jsonl; use `aw show 20zid-kur31`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 20zid-kur31

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal`, `E-01`..`E-04`, `Step 0`, `Findings` | Single long `Goal` sentence using bare `CLI`, bare `OS` in `E-01(3)`, informal `~4.0s`, single-sentence `E-04`, and omitted total collected test counts (180, 27, 10) | Split `Goal` into a 3-item list and `E-04` into 3 numbered steps, expanded `command-line interface (CLI)` and `operating system (OS)` on first use, replaced `~4.0s` with `about 4.0s`, and recorded total collected counts alongside `93tuh-kah85` slow-test counts | Satisfies `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1, 2, 6, and 8 (`PR-003`, `PR-004`) |
| `E-01` | Re-implemented `inproc_pinned_cli` + `start_suite_baseline` inline across 4 `setUp` methods and left policy-probe patching in `AllSelectorAndFullAutoTests` / `ReviewPlanRoutingTests` open-ended; omitted pre-edit baseline capture | Added pre-edit baseline capture (`E-01(1)`), reused existing `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline(self)` (removing redundant subclass override), and made patching `agent_workflows/runners/oc.py::observe_opencode_policy` concrete | Reuses canonical helper and removes ambiguity around policy-probe patching (`PR-001`, `PR-003`) |
| `E-02` | Cited synthetic fixture plan ID with backticks (causing an unresolved citation in `aw check citations`), left `plan_path` re-anchoring and cache-reset callbacks implicit, and omitted pre-edit baseline capture | Replaced synthetic ID backticks with plain prose ("single-plan failure fixture"), specified `plan_path` re-anchoring, lock-file ignore patterns, and `register_process_tempdir` reset callbacks, and added pre-edit baseline capture (`E-02(1)`) | Resolves `aw check citations` finding and prevents template-path leaks (`PR-002`, `PR-003`) |
| `E-03`, `E-04`, `Required tests / validation`, `V-01`..`V-04` | Miscounted 14 redundant commits instead of 9 across 9 two-host starting worlds, omitted scenario-parameter cache keying in `E-03`, omitted pre-edit baseline capture in `E-03`, and omitted bare `python3 -m pytest` core merge gate in `E-04`/`V-04` | Corrected to 9 two-host starting worlds (18 commits, 9 redundant) with explicit scenario-parameter cache keying (`E-03(2)`), added pre-edit baseline capture (`E-03(1)`), and added bare `python3 -m pytest` (`N passed`) to `E-04`, `Required tests / validation`, and `V-04` | Prevents fixture ID collisions across tests, fixes timing sequencing, and adds required core merge gate (`PR-002`, `PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 20zid-kur31`, `.aw/records/meta/20zid-kur31.jsonl`, `.aw/records/plans/pending/20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md`, backlog `93tuh-kah85`, Set `testeff4` orchestrator `98dur-rev21`, and `.aw/config/project.json` (4 `E-*` items, 3 task groups, 3 `scope_paths`: `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, `tests/test_production_correction_turn.py`; `from_backlog: 93tuh-kah85`, no `.spec.md` edits).

1. No: modifies three test files only and zero production modules, specifications, CLI options, output formats, file formats, or configuration keys.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four focused execution items across three task groups and three runner test suites.
4. Yes: all three target test files are explicitly declared in `scope_paths`.
5. Yes (bounded): entering `inproc_pinned_cli()` on a pinned-argv test, caching wrong-ID starting worlds in `tests/test_production_correction_turn.py`, or patching `observe_opencode_policy` on a test asserting policy observation could silently weaken runner integration or containment coverage.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md` (caught 1 unresolved synthetic fixture ID citation at line 32, fixed in `PR-002`), backlog `93tuh-kah85`, orchestrator `98dur-rev21`, `tests/support.py::inproc_pinned_cli` (confirmed it wraps `subprocess.run` directly and is unaffected by `os.environ` clearing), `tests/test_oc_runipd.py` (180 collected tests via `pytest --collect-only`; `_enable_inproc_pinned_and_skip_baseline`, `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `WorktreeIsolationTests`, `SelfFinalizeHelperTests`, `SpecEditReportBehavioralTests`, `AllSelectorAndFullAutoTests`, `ReviewPlanRoutingTests`, `StallWatchdogTests`, and 0 `observe_opencode_policy` assertions across the file), `tests/test_kiro_runipd.py` (27 collected tests; `_init_git_repo`, `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`, `test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane`), `tests/test_production_correction_turn.py` (10 collected tests; 9 two-host starting worlds = 18 commits, 9 redundant), and `tools/mutation_probe.py::apply_operator` (confirmed all three mutation targets splice cleanly).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-04`/`V-04`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carrier (`- Carrier: 22gij-qiv38`, live pending sibling), `## Approval and execution gate` (all five execution-contract clauses present), and runtime-demonstration reachability.
- Found and fixed `PR-003` (added pre-edit baseline capture to `E-01`..`E-03`, added bare `python3 -m pytest` core merge gate to `E-04`/`V-04`, and recorded collected test counts 180, 27, 10).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- All edits stay inside three test modules; pinned-argv assertion (`test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`), `KIRO_API_KEY` and PAT redaction checks, sandbox/hardened refusals, worktree-isolation guards, and `StallWatchdogTests` remain fully preserved. Zero security or privacy regressions.

### Step R4

- Checked: Helper reuse and policy-probe patching in `tests/test_oc_runipd.py` (`PR-001`), fixture template caching and scenario-key isolation in `tests/test_kiro_runipd.py` and `tests/test_production_correction_turn.py` (`PR-002`), timing sequencing and core merge gate (`PR-003`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (4 focused E-items across 3 test scope paths), and `## Spec / documentation sync` (`N/A`, verified accurate).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all four findings (`PR-001` through `PR-004`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R4-C / Helper Reuse and Deterministic Policy-Probe Patching (`E-01`) | `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline`; `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree.setUp` (line 8435); `tests/test_oc_runipd.py::AllSelectorAndFullAutoTests` (line 1916); `tests/test_oc_runipd.py::ReviewPlanRoutingTests` (line 312); `tests/test_suite_slot_lock.py:678` (`observe_opencode_policy`); `.aw/records/plans/pending/20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md:20-23` (`E-01`) | `E-01(1)` instructed duplicating `inproc_pinned_cli()` + `start_suite_baseline` patching inline in four `setUp` methods instead of reusing the existing `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline(self)` helper, and `E-01(2)` left policy-probe optimization open-ended even though zero tests in `tests/test_oc_runipd.py` assert `observe_opencode_policy`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01(2)` to call `tests/test_oc_runipd.py::_enable_inproc_pinned_and_skip_baseline(self)` in all four `setUp` methods (removing the redundant subclass `setUp`) and made `E-01(3)` concretely patch `agent_workflows/runners/oc.py::observe_opencode_policy` returning `"observed"` in `AllSelectorAndFullAutoTests` and `ReviewPlanRoutingTests` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 & R4-A / Unresolved Citation and Per-Scenario Cache Keying (`E-02`, `E-03`) | `aw check citations` (`[not-found]` synthetic fixture ID at line 32); `tests/test_kiro_runipd.py:816-888` (`test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane`); `tests/test_production_correction_turn.py:445-1565` (9 two-host starting worlds = 18 commits, 9 redundant) | `E-02(2)` backticked a synthetic 6-char fixture ID causing an unresolved citation and left `plan_path` re-anchoring and cache-reset callbacks implicit; `E-03(1)` miscounted 14 redundant commits (actual: 9 redundant out of 18 across 9 two-host starting worlds) and did not require keying templates by each scenario's exact fixture IDs, `set_name`, and `.gitignore` state. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the synthetic ID citation with plain text and specified `plan_path` re-anchoring, lock-file ignore patterns, and `register_process_tempdir` reset callbacks in `E-02(2)`/`E-02(3)`; updated `E-03(2)` and `Step 0` to record 9 two-host starting worlds (9 redundant commits) and key templates by scenario parameters (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 / Sequencing, Core Merge Gate, and Collected Test Counts | `.aw/records/plans/pending/20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md:48,105-128` (`E-04`, `V-01`..`V-04`); `AGENTS.md` (core-tier merge gate); `pytest --collect-only` (180, 27, 10 collected tests) | `E-04` requested before-and-after timings only after `E-01`..`E-03` had edited and committed all files, omitted bare `python3 -m pytest` (core merge gate) from `E-04`/`V-04`, and omitted total collected test counts (180, 27, 10) alongside `93tuh-kah85` slow-test counts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added pre-edit baseline capture as step 1 of `E-01`..`E-03`, added bare `python3 -m pytest` (`N passed`) to `E-04`, `Required tests / validation`, and `V-04`, aligned `V-01`..`V-03` with re-derived same-host baselines, and recorded collected counts (180, 27, 10) in `Goal`, `Step 0`, and `Findings` (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check P / Technical Writing Standard | `.aw/records/plans/pending/20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md:10,20-58` (`Goal`, `E-01`..`E-04`); `.aw/system/workflows/technical-writing/technical-writing.md` (requirements 1, 2, 6, 8) | `Goal` and `E-04` packed multiple actions into single long sentences, `CLI` and `OS` were not expanded on first use, and `Step 0` used informal `~4.0s` shorthand. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `Goal` into a 3-item list and `E-04` into 3 numbered sub-steps, expanded `command-line interface (CLI)` and `operating system (OS)` on first use, and replaced `~4.0s` with `about 4.0s` (recommendation strength: strong). |

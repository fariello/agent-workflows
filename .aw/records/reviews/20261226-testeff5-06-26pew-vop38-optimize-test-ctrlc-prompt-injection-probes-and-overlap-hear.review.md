---
subject: 26pew-vop38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/26pew-vop38.jsonl; use `aw show 26pew-vop38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 26pew-vop38

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` steps 2-3, `## Proposed changes (ordered, validatable)` diagram and item 1 | Instructed setting `"output_mode": "quiet"` in `_build_state_and_item` as a new edit, cited unqualified `HostSandboxCapabilities()`, and left the three direct `oc_runner.run_opencode` tests unnamed | Noted `"output_mode": "quiet"` is already set at `tests/test_ctrlc_prompt_injection.py:828` (confirming preservation), qualified `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities()`, named all three direct `oc_runner.run_opencode` live-turn tests, and updated the Mermaid diagram label | Eliminates a false "new edit" instruction, resolves the missing import module for `HostSandboxCapabilities`, and aligns diagram and prose per `technical-writing.md` Requirement 12(d)-(e) (`PR-001`) |
| `E-02` step 3 | Omitted initializing the isolated `tmp_path / "ctl"` repo via `_make_fake_agent_repo`, stripping `AW_SUITE_SLOT_HELD` / setting `AW_SUITE_LOCK_DIR`, and applying the `observe_opencode_policy` / `record_host_posture` patches inside the control subprocess | Specified `_make_fake_agent_repo(tmp_path / "ctl")`, `AW_SUITE_LOCK_DIR` isolation, `AW_SUITE_SLOT_HELD` removal, and the matching `observe_opencode_policy` / `record_host_posture` patches inside the control subprocess | Prevents the isolated control subprocess from failing on an uninitialized `ctl` directory, inherited slot marker, or unpatched policy hook (`PR-003`) |
| `E-01` step 1, `E-02` step 1, `## Required tests / validation`, `V-01`, `V-02` | Used collected test counts (`collected count after >= before`) as a bar in `V-01` and `V-02` | Replaced collected-count bars with same-host before/after 0-failure wall-clock and `--durations=10` outputs plus `git diff` confirmation of zero deleted tests/cases/assertions, preserved sensitivity/timer constants, deterministic straggler cleanup, and zero code-pinning checks | Conforms to the re-derivation convention in `.aw/system/workflows/plan-review/steps/r2-executability.md` (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 26pew-vop38`, `.aw/records/meta/26pew-vop38.jsonl`, `.aw/records/plans/pending/20261226-testeff5-06-26pew-vop38-optimize-test-ctrlc-prompt-injection-probes-and-overlap-hear.ipd.md`, and Set `testeff5` orchestrator `56mew-few55` (3 `E-*` items across 3 task groups, 2 `scope_paths`: `tests/test_ctrlc_prompt_injection.py`, `tests/test_suite_slot_lock.py`; child plan Order 06 of Set `testeff5`, `from_backlog: 36vip-buv51`, `item_dependencies: none`, no `.spec.md` edits).

1. No: modifies two test files only (`tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py`) with zero changes to specifications, CLI options, output formats, or public interfaces.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three execution items across two test files.
4. Yes: `scope_paths` explicitly declares `tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py`.
5. Yes (bounded): an unsound probe patch or control-subprocess overlap could weaken POSIX `SIGINT` prompt-injection, 11s slow-start liveness, or stall-watchdog heartbeat defect detection or leave orphaned subprocesses across runs (mitigated by preserving all OS timer/floor constants verbatim and running two post-commit `tools/mutation_probe.py` checks).

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-testeff5-06-26pew-vop38-optimize-test-ctrlc-prompt-injection-probes-and-overlap-hear.ipd.md` (0 unresolved across 57 checked pre-edit, and re-verified post-edit), `tests/test_ctrlc_prompt_injection.py` (`_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`, `_build_state_and_item`, `_run_execute_item_with_real_binding`, `test_end_to_end_sigint_prompt_injection_both_hosts`, `test_bounded_wind_down_on_silent_child_both_hosts`, `test_consecutive_injections_in_one_attempt_both_hosts`, `test_consecutive_injections_survive_slow_host_start_both_hosts`, `test_pre_session_id_refusal_live_turn_both_hosts`, `test_verifier_turn_refusal_after_session_id_emitted_both_hosts`, `test_level3_and_level4_stop_take_precedence_over_pending_injection`), `tests/test_suite_slot_lock.py` (`_HB_SECS`, `_STALL_SECS`, `_make_fake_agent_repo`, `test_stall_watchdog_heartbeat_e2e_oc`, `test_stall_watchdog_heartbeat_e2e_agy`, `test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, and all other tests), `agent_workflows/runners/oc.py::observe_opencode_policy`, `agent_workflows/lane_containment.py::PolicyObservation`, `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities`, `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities`, `agent_workflows/runner_stop.py::is_agy_safe_checkpoint`, `agent_workflows/suite_cache.py::touch_heartbeat`, Set `testeff5` orchestrator `56mew-few55`, and carrier `38wat-yib42`.
- Verified `PolicyObservation(result="observed")` and `host_sandbox_profile.HostSandboxCapabilities()` constructors and verified both mutation targets (`is_agy_safe_checkpoint` with `--op return-false` and `touch_heartbeat` with `--op return-none`) are directly asserted by the selected suites.
- Identified and fixed `PR-001` (`"output_mode": "quiet"` already present at line 828, unqualified `HostSandboxCapabilities`, and explicit naming of the three direct `oc_runner.run_opencode` tests).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` (`tests/test_ctrlc_prompt_injection.py`, `tests/test_suite_slot_lock.py`, disjoint from sibling Set `testeff5` Orders 01-05 and 07), `item_dependencies: none`, execution contract in `## Approval and execution gate` (resolved open questions, non-stopping scope fence wording, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), and `## Deferred / out of scope` carrier (`- Carrier: 38wat-yib42`).
- Identified and fixed `PR-002` (removed collected test count bars from `V-01` and `V-02` per `steps/r2-executability.md`).

### Step R3

- Checked: full security and privacy rubric against `tests/test_ctrlc_prompt_injection.py` and `tests/test_suite_slot_lock.py` (test-only scope; confirms non-policy live-turn tests do not weaken policy-observation tests in other modules, keeps `AW_SUITE_LOCK_DIR` isolated to `tmp_path`, pops `AW_SUITE_SLOT_HELD` in the control subprocess, and enforces deterministic straggler termination in `try ... finally`).
- Zero security or privacy regressions introduced.

### Step R4

- Checked: engineering rubric sections A (correctness/data integrity), C (architecture/operability), D (anti-regression/domain invariants: 11s turn-1 `FAKE_START_DELAY`, `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS = 60.0`, `_HB_SECS`, `_STALL_SECS`), E (testing/verification), F (KISS/principles/UX), right-sizing and conceptual density (3 cohesive E-items across 2 test files; no split warranted), and `## Spec / documentation sync` truthfulness (N/A verified: test-only optimization).
- Identified and fixed `PR-003` (isolated `ctl` repo initialization, `AW_SUITE_LOCK_DIR`/`AW_SUITE_SLOT_HELD` env handling, and `observe_opencode_policy`/`record_host_posture` patching inside the control subprocess).

### Step S5

- Checked: `## Open questions` (none), `## Approval and execution gate` (no disguised prose preconditions under `IPD-Q502`), `## Deferred / out of scope (with reason)` (`- Carrier: 38wat-yib42` resolves to live pending Set `testeff5` Order 07), and all findings `PR-001`..`PR-003` (all fixed in place; zero unfixed findings; zero human decisions needed).

### Step S6

- Checked: post-edit sweep across the full revised plan confirming zero `E-*`/`V-*` additions or removals, unchanged `scope_paths` and `item_dependencies`, full consistency across `E-01`..`E-03`, `## Proposed changes`, `## Required tests / validation`, `V-01`..`V-03`, and the Mermaid flowchart, and zero remaining ambiguities.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 References / R4 Correctness | `tests/test_ctrlc_prompt_injection.py::_build_state_and_item:828`; `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities`; `tests/test_ctrlc_prompt_injection.py:1387,1466,1564`; plan `E-01` steps 2-3, `## Proposed changes` | `E-01` step 3 instructed setting `"output_mode": "quiet"` in `_build_state_and_item`, which is already set at line 828; `E-01` step 2 referenced unqualified `HostSandboxCapabilities()` without naming `agent_workflows/host_sandbox_profile.py` (not imported in the test file) and left the three direct `oc_runner.run_opencode` tests unnamed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` steps 2-3 and `## Proposed changes` (diagram + item 1) to confirm `"output_mode": "quiet"` stays preserved, qualify `agent_workflows/host_sandbox_profile.py::HostSandboxCapabilities()`, and explicitly name all three direct `oc_runner.run_opencode` live-turn tests. |
| PR-002 | HIGH | IN-SCOPE | R2 Executability (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md`; plan `E-01` step 1, `E-02` step 1, `V-01`, `V-02` | `V-01` and `V-02` used collected test counts (`collected count after >= before`) as a validation bar, violating `steps/r2-executability.md`'s re-derivation convention. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced collected-count bars in `V-01`, `V-02`, `E-01` step 1, `E-02` step 1, and `## Required tests / validation` with same-host before/after 0-failure wall-clock and `--durations=10` outputs plus `git diff` verification of zero deleted tests/cases/assertions, preserved sensitivity/timer constants, deterministic straggler cleanup, and zero code-pinning checks. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / Isolation | `tests/test_suite_slot_lock.py::_make_fake_agent_repo:132`; `tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_oc:560-615`; `tests/test_suite_slot_lock.py::test_stall_watchdog_heartbeat_e2e_agy:622-678`; plan `E-02` step 3 | `E-02` step 3 omitted initializing the isolated `tmp_path / "ctl"` repo via `_make_fake_agent_repo`, stripping `AW_SUITE_SLOT_HELD` while setting `AW_SUITE_LOCK_DIR`, and applying the `observe_opencode_policy` / `record_host_posture` patches inside the control subprocess. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` step 3 to specify `_make_fake_agent_repo(tmp_path / "ctl")`, `AW_SUITE_LOCK_DIR` isolation, `AW_SUITE_SLOT_HELD` removal, and the matching `observe_opencode_policy` / `record_host_posture` patches inside the control subprocess. |

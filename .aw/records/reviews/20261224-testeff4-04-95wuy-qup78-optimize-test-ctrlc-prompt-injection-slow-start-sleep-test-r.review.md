---
subject: 95wuy-qup78
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95wuy-qup78.jsonl; use `aw show 95wuy-qup78`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95wuy-qup78

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal`, `E-01`..`E-04`, `Findings`, `V-01`..`V-03` | Single 108-word run-on `Goal` sentence, informal `~44s`/`~24s`/`~1s` shorthand, unexplained "Phase-0 invariants", and single-sentence `E-04` | Split `Goal` into a 3-item list and `E-04` into 3 numbered sub-steps, replaced `~` shorthand with `about`, qualified `62zek-fof27` R1-R4 on first mention of Phase-0 invariants, and noted total collected test counts alongside `93tuh-kah85` slow-test counts | Satisfies `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1, 2, 6, and 8 (`PR-004`, `PR-005`) |
| `E-01` | Left `_init_temp_repo` per-`id6` cache keying, `plan_path` re-anchoring, and pre-sleep `inv_index` vs. post-sleep `invocations.jsonl` append ordering implicit; omitted pre-edit baseline capture | Added pre-edit baseline capture (`E-01(1)`), specified computing `inv_index` before sleeping while appending to `invocations.jsonl` after sleeping (`E-01(2)`), and specified per-`id6` committed caching on `clone_template_git_repo(..., with_commit=False, branch="main")` with `plan_path` re-anchoring (`E-01(4)`) | Prevents wrong-`id6` / template-path leaks and preserves slow-start silence before `invocations.jsonl` (`PR-001`, `PR-004`) |
| `E-03` | Launched three `subprocess.Popen` processes concurrently without specifying shortest-first collection order, remaining per-process deadlines, `fallback_elapsed` timing point, or inner `finally` straggler kill/reap before releasing `handles` | Specified shortest-to-longest collection (`unittest_proc`, `override_proc`, `fallback_proc`) with remaining timeouts from `t0`, exact `fallback_elapsed` measurement, and inner `finally` `kill()` + `wait(timeout=5)` cleanup before releasing `handles` | Prevents 60s hang on a stuck short subprocess and prevents orphaned pytest children (`PR-002`) |
| `E-02`, `E-04`, `Required tests / validation`, `V-01`..`V-04` | Omitted pre-edit baseline captures in `E-02`/`E-03`, omitted bare `python3 -m pytest` core merge gate, hardcoded `(7 passed before and after)` in `V-02`, and used `--op return-none` on `read_stop_request` in `V-04` (which triggers 210s timeout hangs per test) | Added pre-edit baselines in `E-02(1)`/`E-03(1)`, added bare `python3 -m pytest` (`N passed`) to `E-04`/`V-04`, switched `V-02` to re-derived counts (`after >= before`), clarified `V-01` combined `--durations=10` delta (~44s total, ~22s per host), and switched `V-04` probe (2) to `--op raise` | Fixes timing sequencing, adds required core merge gate, satisfies R2 re-derivation, and avoids 210s mutant timeout hangs (`PR-003`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 95wuy-qup78`, `.aw/records/meta/95wuy-qup78.jsonl`, `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md`, backlog `93tuh-kah85`, Set `testeff4` orchestrator `98dur-rev21`, and `.aw/config/project.json` (4 `E-*` items, 3 task groups, 3 `scope_paths`: `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, `tests/test_suite_slot_lock.py`; `from_backlog: 93tuh-kah85`, no `.spec.md` edits).

1. No: modifies three test files only and zero production modules, specifications, CLI options, output formats, file formats, or configuration keys.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four focused execution items across three task groups and three related signal/lock test modules.
4. Yes: all three target test files are explicitly declared in `scope_paths`.
5. Yes (bounded): weakening `62qez-yen27` slow-start ceiling sensitivity, leaking orphaned subprocesses in concurrent `subprocess.Popen` slot-lock checks, or sharing wrong-`id6` cached git templates in `tests/test_ctrlc_prompt_injection.py` could mask real signal-handling or lock regressions.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md` (0 unresolved across 49 pre-edit citations), backlog `93tuh-kah85`, orchestrator `98dur-rev21`, executed plans `62qez-yen27`, `47fes-tid84`, and `78vih-vim66`, `tests/test_ctrlc_prompt_injection.py` (27 collected tests via `pytest --collect-only`, `_FAKE_HOST_SCRIPT`, `_init_temp_repo`, `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`, `test_consecutive_injections_survive_slow_host_start_both_hosts`), `tests/test_runner_stop_triggers_e2e.py` (7 collected tests, `_FAKE_CHILD`, `_make_repo`, `_SignalledRun`), `tests/test_suite_slot_lock.py` (9 collected tests, `test_unit_tests_calling_run_suite_check_ignore_held_host_slots`, `_HB_SECS`, `_STALL_SECS`), `tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid` and `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts` (verified zero shared mutable paths when run concurrently), `tests/support.py::_get_template_git_repo` and `tests/support.py::clone_template_git_repo`, `agent_workflows/runner_stop.py::handle_interactive_interrupt` and `agent_workflows/runner_stop.py::read_stop_request`, and `tools/mutation_probe.py::apply_operator` (confirmed all three mutation targets splice cleanly).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-04`/`V-04`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carrier (`- Carrier: 22gij-qiv38`, live pending sibling), `## Approval and execution gate` (all five execution-contract clauses present), and runtime-demonstration reachability.
- Found and fixed `PR-003` (switched `read_stop_request` mutation probe from `--op return-none` to `--op raise` to prevent 210s per-test timeout hangs) and `PR-004` (added pre-edit baseline capture to `E-01`..`E-03`, added bare `python3 -m pytest` core merge gate to `E-04`/`V-04`, replaced hardcoded `7 passed` bar in `V-02` with re-derived counts, and clarified `V-01` combined `--durations=10` reduction).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- All changes stay inside three test modules; real POSIX `SIGINT`/`SIGTERM`/`SIGKILL` delivery, `fcntl.flock` slot isolation, `ps -eo` orphan verification, and `AW_SUITE_LOCK_DIR` host-slot isolation assertions remain intact. Requiring inner `finally` subprocess termination (`PR-002`) prevents orphaned test subprocesses from lingering after test failure or timeout. Zero security or privacy regressions.

### Step R4

- Checked: `tests/test_ctrlc_prompt_injection.py::_FAKE_HOST_SCRIPT` and `_init_temp_repo` caching design (`PR-001`), concurrent `subprocess.Popen` isolation and cleanup in `tests/test_suite_slot_lock.py` (`PR-002`), mutation probe responsiveness on `agent_workflows/runner_stop.py::read_stop_request` (`PR-003`), timing sequencing and core merge gate (`PR-004`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (4 focused E-items across 3 test scope paths), and `## Spec / documentation sync` (`N/A`, verified accurate).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all five findings (`PR-001` through `PR-005`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4-A / Correctness and Cache Isolation (`_FAKE_HOST_SCRIPT` and `_init_temp_repo`) | `tests/test_ctrlc_prompt_injection.py:48-77,254-273` (`_FAKE_HOST_SCRIPT`, `_init_temp_repo`); `tests/support.py::clone_template_git_repo`; `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md:21-24` (`E-01`) | `E-01(3)` asked for a cached committed base repo template on `clone_template_git_repo` without noting that callers pass 8 distinct synthetic fixture `id6` values committed inside the repo (risking either a redundant empty cache or wrong `id6` / unanchored `plan_path`), and `E-01(1)` did not specify keeping the `invocations.jsonl` append after the sleep while computing `inv_index` before it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01(2)` to compute `inv_index` before sleeping while appending to `invocations.jsonl` after sleeping, and updated `E-01(4)` to key the worker-cached committed template by `id6` on top of `clone_template_git_repo(..., with_commit=False, branch="main")` with `register_process_tempdir` reset callback, lock-file filtering, and re-anchored `plan_path` return (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R4-A / Concurrent Subprocess Ordering and Cleanup (`E-03`) | `tests/test_suite_slot_lock.py:745-874` (`test_unit_tests_calling_run_suite_check_ignore_held_host_slots`); `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md:39-40` (`E-03`) | `E-03(1)` overlapped `fallback_proc` (60s/180s), `override_proc` (45s/120s), and `unittest_proc` (15s) via `subprocess.Popen` without specifying shortest-to-longest collection with remaining deadlines from shared `t0`, exact `fallback_elapsed` measurement timing, or `kill()` + `wait(timeout=5)` straggler cleanup inside an inner `finally` block before releasing `handles`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03(2)` to collect shortest-first (`unittest_proc`, `override_proc`, `fallback_proc`) using remaining per-process timeouts from `t0`, compute `fallback_elapsed` on `fallback_proc` completion, and kill + reap any straggler inside an inner `try ... finally` block before releasing `handles` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 / Mutation Probe Feasibility (`read_stop_request`) | `tests/test_runner_stop_triggers_e2e.py:143-147,249-310` (`_FAKE_CHILD`, `_SignalledRun.wait_for_level`, `_SignalledRun.wait`); `agent_workflows/runner_stop.py:452` (`read_stop_request`); `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md:127` (`V-04`) | Mutating `agent_workflows/runner_stop.py::read_stop_request` with `--op return-none` against `tests/test_runner_stop_triggers_e2e.py` causes each test to hit `wait_for_level(timeout=30.0)` (or `escalate_to_terminal(timeout=60.0)`) followed by `finally: run.wait(timeout=180.0)` because the spawned driver ignores the stop signal and loops in `_FAKE_CHILD` (`mode="ready"`, 200s), stalling the mutation probe for ~210s per test. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Changed `V-04` probe (2) from `--op return-none` to `--op raise` on `agent_workflows/runner_stop.py::read_stop_request` (verified via `tools/mutation_probe.py::apply_operator`), killing all tests immediately without a 210s wait (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 / Sequencing, Core Merge Gate, and Re-Derivation | `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md:48,108-131` (`E-04`, `V-01`..`V-04`); `AGENTS.md` (core-tier merge gate); `tests/test_ctrlc_prompt_injection.py` (27 collected tests), `tests/test_suite_slot_lock.py` (9 collected tests) | `E-04` asked for before-and-after timings only after `E-01`..`E-03` had edited and committed all files, omitted bare `python3 -m pytest` (core merge gate), hardcoded `(7 passed before and after)` in `V-02`, left `~44s` in `V-01` ambiguous between parallel wall time and combined `--durations=10` call duration, and omitted total collected test counts (27, 7, 9). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added pre-edit baseline capture as step 1 of `E-01`..`E-03`, added bare `python3 -m pytest` (`N passed`) to `E-04`/`V-04`, switched `V-02` to re-derived counts (`after >= before`), clarified `V-01` combined `--durations=10` call duration delta (~44s total, ~22s per host), and recorded collected counts (27, 7, 9) in `Step 0`/`Findings` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Check P / Technical Writing Standard | `.aw/records/plans/pending/20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md:10,20-58` (`Goal`, `E-01`..`E-04`); `.aw/system/workflows/technical-writing/technical-writing.md` (requirements 1, 2, 6, 8) | `Goal` was a 108-word run-on sentence, `E-04` bundled four distinct actions into one sentence, `E-01`/`E-03`/`V-01` used informal `~` shorthand, and `E-02` referenced Phase-0 invariants without naming specification `62zek-fof27` R1-R4. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `Goal` into a concise 3-item list and `E-04` into 3 numbered sub-steps, replaced `~` with `about`, and qualified `62zek-fof27` R1-R4 on first mention of Phase-0 invariants (recommendation strength: strong). |

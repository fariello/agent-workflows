---
id: 23qaj-keg13
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/23qaj-keg13.jsonl; use `aw show 23qaj-keg13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire and consolidate redundant cutover migration tests and remove non-contract sleeps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce both routine core-tier and thorough-tier test bloat and wall time by running dual-tree (`agent_workflows` plus `tools/migrations`) coverage-differential and mutation verification on the 30-file (`25,876`-line; 28 of 30 marked `core`) `test_cutover_*` / `test_m0001_*` / `test_legacy_finalize.py` migration cluster, retiring zero-exclusive-reach duplicates, consolidating overlapping scenarios onto `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` (delivered by Order 02, `49sem-geh94`), and replacing genuinely non-contract fixed `time.sleep()` delays across five sleep-heavy test files while keeping real timeout, signal, and watchdog physics intact. This implementation plan document (IPD) is Order 03 of plan Set `testeff` (orchestrated by `67zox-yed93`), depends on `executed:49sem-geh94`, and feeds Order 04 (`80jiy-yox90`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coverage-verified retirement and consolidation of cutover/migration tests

- [x] E-01 Measure per-file exclusive vs. shared production-line coverage across the 30 candidate files (`15` `tests/test_cutover_*.py`, `14` `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py`) using `coverage` with `dynamic_context = test_function`, `parallel = true`, `patch = subprocess`, and `source = agent_workflows, tools/migrations` (both trees; do NOT rely solely on `tools/replay_coverage_diff.py` unmodified because `tools/replay_coverage_diff.py::_make_rc_content` hardcodes `source = agent_workflows` and excludes `tools/migrations/`, which all 14 `test_m0001_*.py` files exercise, and `replay_coverage_diff.py diff` only replays already-deleted files from `<commit>^`). Record both whole-suite exclusive reach and core-tier-only exclusive reach for the 28 `core`-marked files, classifying each file or test into (a) zero exclusive reach in both trees and tiers (safe retirement candidate), (b) overlapping setup/scenarios (consolidation candidate), or (c) unique migration/cutover invariant (keep or fold into a consolidated scenario).
  - Depends on: none
  - Expected outcome: A deterministic classification table recorded in execution notes listing exclusive lines reached in `agent_workflows/` and `tools/migrations/` (whole-suite and core-tier) for every candidate file.
  - Execution state: performed

- [x] E-02 Based strictly on E-01's classification table, retire zero-exclusive-reach duplicate tests from `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py` and consolidate overlapping multi-file migration/cutover tests onto shared scenario fixtures using `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` (from `49sem-geh94`). Name any newly created consolidated file to match the declared `scope_paths` globs (`tests/test_cutover_*.py` or `tests/test_m0001_*.py`), preserve `pytestmark = pytest.mark.core` on surviving core invariants, and preserve every unique production-line invariant in both `agent_workflows/` and `tools/migrations/`.
  - Depends on: E-01
  - Expected outcome: Material reduction in test count, line count, and wall time across the 30-file cluster with zero loss of exclusive production-code reach in either `agent_workflows/` or `tools/migrations/` and zero loss of core-tier invariant coverage.
  - Execution state: performed

- [x] E-03 Verify defect-detection preservation after E-02 by running `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>` on at least two representative production functions whose tests were retired or consolidated: one post-cutover function under `agent_workflows/` and one migration `0001` function under `tools/migrations/`.
  - Depends on: E-02
  - Expected outcome: All mutation probes report `"verdict": "killed"` on the surviving/consolidated test selection.
  - Execution state: performed

### Task group 2: Replace genuinely non-contract `time.sleep()` waits

- [x] E-04 Audit every `time.sleep()` call in the five target files (`tests/test_suite_slot_lock.py` 12 calls, `tests/test_stall_progress_agy.py` 6 calls, `tests/test_turn_bounds.py` 6 calls, `tests/test_ipd_lifecycle_cli.py` 13 sleep references, `tests/test_notify_cli.py` 4 calls) and classify each into (a) killed child-process dummy sleepers (`Popen(... time.sleep(10|60))`), (b) already-injected `fake_sleep`/`_handshake_sleep` test doubles, (c) real-timeout or lock-physics waits, or (d) replaceable fixed sleeps or oversized polling intervals (such as `tests/test_notify_cli.py` post-`SIGTERM` `0.1s` sleeps, `tests/test_stall_progress_agy.py` `0.05s` poller sleeps replaceable via `threading.Event` callback + shorter interval, `tests/test_suite_slot_lock.py` fixed `0.15s`/`hold_duration` waits, and `tests/test_turn_bounds.py` oversized `0.2s` timer waits). Replace or tighten ONLY category (d) waits while keeping categories (a), (b), and real watchdog/lock/signal physics tests intact.
  - Depends on: none
  - Expected outcome: All five files pass deterministically with reduced wall-clock time, fewer fixed non-contract waits, and zero weakened signal, lock-holder, or timeout-physics tests.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tools/replay_coverage_diff.py` traces `source = agent_workflows` only (`_make_rc_content`) and its `diff` subcommand replays already-deleted tests from `<commit>^`; pre-retirement classification of `tests/test_m0001_*.py` (14 files exercising `tools/migrations/`) MUST trace BOTH `agent_workflows` and `tools/migrations` with `dynamic_context = test_function`.
- 28 of the 30 cutover/migration files (`15/15` `test_cutover_*.py` and `13/14` `test_m0001_*.py`, 23,937 lines) carry `pytestmark = pytest.mark.core`; retiring a `core` test requires checking core-tier coverage as well as whole-suite coverage.
- `tools/mutation_probe.py` runs worktree-isolated mutation probes against any `.py` production target (`agent_workflows/*.py` and `tools/migrations/*.py`) via `<path.py>::<qualname> --op <op> --format json -- <pytest_args>` and reports `"verdict": "killed"` vs. `"survived"`.
- Detection-first principle (`.aw/system/workflows/assess/lenses/testing.md`): one stronger consolidated test that detects the same regressions as five narrower tests is preferred over five separate test setups.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.
- Depends on `executed:49sem-geh94` (Order 02) so consolidated migration tests can reuse `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-04 | High | Medium | QA / Software Engineer | 30 files (`15` `test_cutover_*.py`, `14` `test_m0001_*.py`, `1` `test_legacy_finalize.py`) totaling 25,876 lines (28 of 30 marked `core`) test metadata-v2 cutover and migration `0001` behaviors across `agent_workflows/` and `tools/migrations/` with heavy duplication and repeated git-repository bootstrapping. |
| F-05 | Medium | Low | Performance / QA | Five sleep-heavy test files (`tests/test_suite_slot_lock.py` 12, `tests/test_stall_progress_agy.py` 6, `tests/test_turn_bounds.py` 6, `tests/test_ipd_lifecycle_cli.py` 13, `tests/test_notify_cli.py` 4) mix genuine killed child-process dummies and injected `fake_sleep` doubles with replaceable fixed `time.sleep()` waits and oversized polling/timer delays. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["E-01: Dual-tree coverage (agent_workflows + tools/migrations, whole-suite & core)"] --> B{"Exclusive lines?"}
    B -->|"0 in both trees & tiers"| C["E-02(a): Retire duplicate test"]
    B -->|"Overlapping setup"| D["E-02(b): Consolidate onto support.clone_template_git_repo + run_cli_inproc"]
    B -->|"Unique invariant"| E["E-02(c): Keep or fold into consolidated scenario"]
    C --> F["E-03: tools/mutation_probe.py on agent_workflows + tools/migrations (verdict: killed)"]
    D --> F
    E --> F
```

1. **Dual-tree coverage-differential classification (Remediation Risk: Low):** Measure exclusive vs. shared production-line reach across BOTH `agent_workflows` and `tools/migrations` (whole-suite and `core`-tier) for all 30 candidate files before deleting or merging any test.
2. **Evidence-backed retirement and consolidation (Remediation Risk: Medium):** Delete only tests with zero exclusive reach in both trees and tiers (or fold isolated assertions into surviving consolidated scenarios), and collapse repetitive cutover/migration files into compact multi-step scenario tests named `tests/test_cutover_*.py` / `tests/test_m0001_*.py` backed by `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc`.
3. **Dual-tree mutation proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` on at least two representative production targets (one under `agent_workflows/`, one under `tools/migrations/`) to prove the reduced suite still detects injected faults (`"verdict": "killed"`).
4. **Surgical sleep replacement (Remediation Risk: Low):** Audit all sleep sites across the 5 target files, replace/tighten only genuinely non-contract fixed sleeps and oversized polling delays (using `threading.Event`, `waitpid`/readiness polling, or tighter timer bounds), and preserve killed child-process dummies, injected `fake_sleep` mocks, and real timeout/lock physics tests.

## Deferred / out of scope (with reason)

- Deleting `tools/migrations/` or `agent_workflows/migrations/` production code itself: out of scope for `/assess testing`; external repositories may still migrate to metadata-v2, so production migration code and genuine migration invariants must remain intact.
  - Carrier-Declined: external repositories may still migrate to metadata-v2; production migration code under tools/migrations/ and agent_workflows/migrations/ is intentionally retained
- Pruning `tests/slow_allowlist.txt` and whole-Set timing measurement: owned by Set `testeff` Order 04 (`80jiy-yox90`), coordinated by orchestrator `67zox-yed93`.
  - Carrier: 80jiy-yox90

## Scope check

- Over-scope: none. Strictly scoped to the 8 declared `scope_paths` (2 globs covering the 29 `test_cutover_*.py` and `test_m0001_*.py` files plus `tests/test_legacy_finalize.py` and the 5 sleep-heavy files = 35 files total).
- Under-scope: none; dual-tree coverage classification (`agent_workflows` + `tools/migrations`) and dual-tree mutation verification (`tools/mutation_probe.py`) are built into `E-01`..`E-03`.

## Required tests / validation

- Before/after test counts, line counts, and `python3 -m pytest -m ""` timings for the cutover/migration cluster and the 5 sleep-heavy files.
- Two `tools/mutation_probe.py` outputs (one `agent_workflows/` target, one `tools/migrations/` target) showing `"verdict": "killed"`.
- Bare `python3 -m pytest` (core tier) and `python3 -m mypy agent_workflows` passing with 0 failures/issues.

## Spec / documentation sync

N/A: test retirement, consolidation, and synchronization improvements only; no production CLI, schema, or user-facing documentation changes.

## Open questions

### OQ-01: Must one-time migration `0001` tests keep end-to-end coverage for external repos still upgrading?

- Blocking: no
- Status: resolved
- Owner: `23qaj-keg13`
- Resolution or deferral rationale: Yes. Keep end-to-end migration `0001` regression detection across both `agent_workflows/migrations/` and `tools/migrations/` via compact consolidated scenario tests covering every exclusive branch, and retire only tests whose assertions are duplicated by surviving post-cutover or consolidated migration tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the dual-tree coverage-differential summary table for all 30 cutover/migration files showing exclusive vs. shared line reach in BOTH `agent_workflows/` and `tools/migrations/` (whole-suite and `core`-tier) and the resulting keep/consolidate/retire classification for each file.
  - Observed evidence: Dual-tree coverage run (`coverage` with `dynamic_context = test_function`, `parallel = true`, `patch = subprocess`, `source = agent_workflows, tools/migrations`) against non-cluster baselines (`core_non_cluster`: `aw=135089, mig=6493`; `noncore_non_cluster`: `aw=175364, mig=8600`). Per-file summary (`AW_tot/wEx/cEx/cO` = `agent_workflows/` total, whole-suite exclusive, core-tier exclusive, cluster-only; `MG_tot/wEx/cEx/cO` = `tools/migrations/` same; `keep/tot` = per-test set-cover): `test_cutover_log_readers.py` (core=yes, AW 23720/0/0/0, MG 1058/0/0/0, 0/7 -> (a) retire file); `test_cutover_log_check_engine_and_dep_hook.py` (yes, AW 19689/41/41/41, MG 1058/0/0/0, 2/6 -> (b) consolidate into `test_cutover_log_checkers.py`); `test_cutover_log_checkers.py` (yes, AW 23016/74/252/77, MG 1058/0/0/0, 7/8 -> (b/c) prune+consolidate); `test_cutover_log_cli_creators_and_find.py` (yes, AW 28049/10/24/10, MG 1058/0/0/0, 5/7 -> (b/c) prune+migrate); `test_cutover_log_defects_four.py` (yes, AW 17140/4/102/6, MG 1058/0/0/0, 2/6 -> (b) consolidate into `test_cutover_log_defects_unmarked_h1.py`); `test_cutover_log_defects_unmarked_h1.py` (yes, AW 30205/58/215/62, MG 1058/0/0/0, 6/11 -> (b/c) prune+consolidate); `test_cutover_log_gates.py` (yes, AW 17346/38/53/40, MG 1058/0/0/0, 10/27 -> (b/c) prune+consolidate); `test_cutover_log_gradcover_gates.py` (yes, AW 27779/20/20/23, MG 1058/0/0/0, 1/3 -> (b) consolidate into `test_cutover_log_gates.py`); `test_cutover_log_lifecycle_and_hooks.py` (yes, AW 26007/67/366/75, MG 1058/0/0/0, 7/8 -> (b/c) prune+migrate); `test_cutover_log_readiness_runner_and_review_seq.py` (yes, AW 22336/18/235/30, MG 1058/0/0/0, 5/7 -> (b/c) prune+migrate); `test_cutover_log_readiness_status_refs_adopt.py` (yes, AW 31976/19/219/19, MG 1058/0/0/0, 4/4 -> (c) keep+migrate); `test_cutover_log_research_writers.py` (yes, AW 26092/44/121/44, MG 1058/0/0/0, 3/4 -> (b/c) prune+migrate); `test_cutover_log_reviews_prompts_and_checks.py` (yes, AW 17602/1/101/1, MG 1058/0/0/0, 5/8 -> (b/c) prune); `test_cutover_log_selectors_and_rename.py` (yes, AW 26484/37/63/37, MG 1058/0/0/0, 5/6 -> (b/c) prune+migrate); `test_cutover_log_setter_selectors_runner_commits.py` (yes, AW 27047/4/307/4, MG 1058/0/0/0, 5/7 -> (b/c) prune+migrate); `test_legacy_finalize.py` (no, AW 34682/123/0/123, MG 1603/0/0/0, 14/38 -> (b/c) prune+migrate); `test_m0001_any_repo.py` (yes, AW 32198/25/32/41, MG 5608/0/0/250, 66s clone test had only 19 exclusive AW lines and 0 MG lines -> (b/c) replace clone with fast synthetic core test); `test_m0001_conversion.py` (yes, AW 16550/0/0/0, MG 5006/34/35/447, 7/17 -> (b/c) prune+consolidate); `test_m0001_describe.py` (yes, AW 24447/9/79/33, MG 6393/570/570/986, 17/44 -> (b/c) prune+migrate); `test_m0001_discover.py` (yes, AW 16121/0/0/0, MG 4373/3/3/126, 2/4 -> (b) consolidate into `test_m0001_preflight.py`); `test_m0001_extra_paths.py` (yes, AW 24415/2/2/14, MG 4555/25/25/109, 3/4 incl. subprocess hooks -> (b) consolidate into `test_m0001_gate_marker.py`); `test_m0001_gate_marker.py` (yes, AW 18148/3/8/14, MG 4170/80/83/206, 4/19 -> (b/c) prune+consolidate); `test_m0001_layout_stage.py` (yes, AW 28126/38/147/53, MG 5864/47/127/416, 6/16 -> (b/c) prune+migrate); `test_m0001_marker_retry.py` (yes, AW 24341/15/66/35, MG 4581/80/80/327, 8/8 -> (c) keep+optimize hooks/helpers); `test_m0001_preflight.py` (yes, AW 15788/1/36/1, MG 4461/144/154/353, 7/13 -> (b/c) prune+consolidate); `test_m0001_renames.py` (yes, AW 16418/0/3/0, MG 5340/283/283/925, 14/17 -> (b/c) prune+migrate); `test_m0001_review_conversion.py` (yes, AW 26976/11/22/12, MG 4531/53/54/381, 9/19 -> (b/c) prune+migrate); `test_m0001_roundtrip.py` (yes, AW 25004/3/6/17, MG 6158/108/110/1172, 13/18 incl. hook test -> (b/c) prune+optimize); `test_m0001_sidecar.py` (yes, AW 16236/0/0/0, MG 4903/9/19/234, 2/4 -> (b) consolidate into `test_m0001_preflight.py`); `test_m0001_status_note.py` (yes, AW 13214/0/0/0, MG 2246/3/3/52, 2/5 -> (b) consolidate into `test_m0001_conversion.py`). Across all 30 files: 347 test functions analyzed, 172 zero-exclusive-reach duplicates identified.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste before and after file counts, test counts, line counts, and `python3 -m pytest -m ""` timings across the cutover/migration cluster confirming 0 failures, net reduction in test count/lines/wall time, and zero lost exclusive production-line reach in `agent_workflows/` or `tools/migrations/`, plus bare `python3 -m pytest` passing with 0 failures and `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence: Cluster BEFORE: 30 files, 25,876 lines, `python3 -m pytest -m "" tests/test_cutover_*.py tests/test_m0001_*.py tests/test_legacy_finalize.py` -> `363 passed in 75.82s (0:01:15)` (12 unlisted slow tests >2s). Cluster AFTER (commit `69f0d9b2052253f24ecb795477f02f7b84e0c55f`): 22 files (-8 files: retired `test_cutover_log_readers.py`, consolidated `test_cutover_log_gradcover_gates.py`, `test_cutover_log_defects_four.py`, `test_cutover_log_check_engine_and_dep_hook.py`, `test_m0001_discover.py`, `test_m0001_sidecar.py`, `test_m0001_status_note.py`, `test_m0001_extra_paths.py`), 17,927 lines (-7,949 lines / -30.7%), `python3 -m pytest -m "" tests/test_cutover_*.py tests/test_m0001_*.py tests/test_legacy_finalize.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 186 passed in 12.10s` (-177 test cases / -48.8%, -63.72s / -84.0% wall time). Post-edit dual-tree coverage verification: `Surviving cluster files: 22 (was 30); Whole-suite lost agent_workflows lines: 0; Whole-suite lost tools/migrations lines: 0; Core-tier lost agent_workflows lines: 0; Core-tier lost tools/migrations lines: 0`. Core-tier suite (`aw suite`, running bare `python3 -m pytest` on 6 workers): `3820 passed, 1 skipped, 11 warnings in 61.64s (0:01:01)` (down from `96.15s` after `49sem-geh94`). Static type gate (`python3 -m mypy agent_workflows`): `Success: no issues found in 231 source files`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual `python3 tools/mutation_probe.py <path.py>::<qualname> --op <op> --format json -- <pytest_args>` outputs for at least two representative production targets (one under `agent_workflows/` and one under `tools/migrations/`) confirming `"verdict": "killed"` on the surviving/consolidated test selection.
  - Observed evidence: Probe 1 (`python3 tools/mutation_probe.py agent_workflows/hooks/executed_transition_gate.py::check --op return-none --format json -- -m "" tests/test_cutover_log_gates.py tests/test_m0001_gate_marker.py`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "69f0d9b2052253f24ecb795477f02f7b84e0c55f", "mutant_failing": 5, "newly_failing": ["tests.test_cutover_log_gates::test_executed_log_transition_with_drifted_or_invalid_mirror_is_refused", "tests.test_cutover_log_gates::test_executed_rollup_retirement_append_on_log_format_is_accepted", "tests.test_m0001_gate_marker.TestMarkerErrorHandling::test_unmerged_index_falls_back_to_refusal", "tests.test_m0001_gate_marker::test_apply_with_include_paths_makes_one_commit_that_passes_every_installed_hook", "tests.test_m0001_gate_marker::test_extra_path_staged_after_the_marker_is_refused_by_the_installed_hooks"], "newly_failing_total": 5, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_cutover_log_gates.py", "tests/test_m0001_gate_marker.py"], "target": "agent_workflows/hooks/executed_transition_gate.py::check", "verdict": "killed", "wall_s": 22.56}`. Probe 2 (`python3 tools/mutation_probe.py tools/migrations/m0001_convert.py::convert_records --op return-none --format json -- -m "" tests/test_m0001_conversion.py`): `{"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "69f0d9b2052253f24ecb795477f02f7b84e0c55f", "mutant_failing": 5, "newly_failing": ["tests.test_m0001_conversion::test_excluded_comms_data_readmes_non_5_trees_and_six_templates_byte_identical", "tests.test_m0001_conversion::test_fields_plans_ipd", "tests.test_m0001_conversion::test_fields_prompts", "tests.test_m0001_conversion::test_nested_spec_candidate_falls_back_to_draft_and_coverage_fingerprint_refreshes", "tests.test_m0001_conversion::test_verify_round_trip_detects_missing_status_note_after_tampering"], "newly_failing_total": 5, "operator": "return-none", "reason": null, "selection": ["-m", "", "tests/test_m0001_conversion.py"], "target": "tools/migrations/m0001_convert.py::convert_records", "verdict": "killed", "wall_s": 11.12}`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste (1) the per-file sleep classification summary (killed child-process dummies vs. injected mocks vs. real-timeout physics vs. replaced fixed waits) and (2) before and after `python3 -m pytest -m "" tests/test_suite_slot_lock.py tests/test_stall_progress_agy.py tests/test_turn_bounds.py tests/test_ipd_lifecycle_cli.py tests/test_notify_cli.py` timings and fixed non-contract wait counts showing 0 failures and reduced wall time without weakening real signal, lock-holder, or timeout-physics tests.
  - Observed evidence: (1) Per-file sleep audit & classification across all 5 files: `tests/test_suite_slot_lock.py` (12 calls -> 11 calls): kept (a) 1 SIGKILL holder (`60.0s`) and (c) 2 E2E heartbeat/stall child physics loops (`_HB_SECS`/`_STALL_SECS`, `AW_SUITE_SLOT_TIMEOUT`); replaced/tightened (d) fixed `time.sleep(0.05)` in `test_heartbeat_observer_lifecycle_and_nonexistent_dir` via deterministic `os.utime` backdating (0 fixed sleeps), 4 non-contended `w2`/`w3` `hold_duration` waits (`0.2s` -> `0.01s`), 8 readiness/lock polling sleeps (`0.02s` -> `0.005s`), and `AW_SUITE_SLOT_POLL_INTERVAL` (`0.05s` -> `0.01s`), plus `_make_fake_agent_repo` onto `support.clone_template_git_repo`; `tests/test_stall_progress_agy.py` (6 calls -> 2 calls): kept (a) 2 killed child-process dummies (`10s`, `1s`); replaced (d) all 4 polling/fixed sleeps (`0.02s` x2, `0.05s` x2) with `threading.Event` callbacks (`first_checked`, `reaped_event`, `idle_polled`, `touched`) and tightened watchdog test window (`timeout=0.08, check_interval=0.01`); `tests/test_turn_bounds.py` (6 calls -> 4 calls): kept (a/c) all 4 real child-process dummy sleepers under `bound_seconds=0.3` reaper physics; replaced (d) fixed `0.2s` wait in `test_dead_child_not_reaped_twice` with `watch._thread.join(timeout=2.0)` (`max_turn_timeout=0.02`) and removed fixed `0.05s` wait in zero-disable `test_constants_names_defaults_and_zero_disable` asserting `watch_zero._thread is None`; `tests/test_ipd_lifecycle_cli.py` (13 sleep refs -> 12): kept (a) 4 killed child-process dummies (`60s`) and (b) 5 injected `fake_sleep`/`fail_sleep`/`lambda` doubles; removed (d) redundant in-process `_time.sleep(sec)` in `test_finalize_lock_WAITS_for_a_short_lived_live_holder`, tightened 2 real two-process readiness polls (`0.01s`/`0.02s` -> `0.005s`) and capped `_handshake_sleep` yield at `min(sec, 0.01)`; `tests/test_notify_cli.py` (4 calls -> 3 polls, 0 fixed sleeps): replaced (d) both fixed `0.1s` post-`SIGTERM`/pre-`SIGTERM` sleeps with bounded `os.waitpid(WNOHANG)` polling (`0.005s` step) and `select.select` wait for `"Answer recorded"` on `proc1.stdout`, and tightened lock/answer readiness polls (`0.02s`/`0.05s` -> `0.005s`). Fixed non-contract waits dropped from 10 to 0 across the 5 files. (2) Timings (`python3 -m pytest -m "" tests/test_suite_slot_lock.py tests/test_stall_progress_agy.py tests/test_turn_bounds.py tests/test_ipd_lifecycle_cli.py tests/test_notify_cli.py`): BEFORE `116 passed, 5 warnings in 27.26s` (4 unlisted slow tests >2s); AFTER `116 passed, 5 warnings in 20.75s` (1 unlisted slow test >2s, -6.51s / -23.9% wall time, 0 failures).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 23qaj-keg13 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: all resolved (`OQ-01`).
- Scope fence: declared `scope_paths` are `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, `tests/test_legacy_finalize.py`, `tests/test_suite_slot_lock.py`, `tests/test_stall_progress_agy.py`, `tests/test_turn_bounds.py`, `tests/test_ipd_lifecycle_cli.py`, and `tests/test_notify_cli.py`. Any out-of-scope edit must be justified at finalize with `--scope-reason`; any declared path left unmodified must be acknowledged with `--scope-ack`.
- Honesty rule: you MUST paste the actual runner output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/` after `49sem-geh94` merges, commit only your own modified paths through `aw commit 23qaj-keg13 -- <paths>` (verify `git diff --cached --name-only` when troubleshooting), and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker MUST NOT call it; in a standalone session, run `aw ipd finalize 23qaj-keg13 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).

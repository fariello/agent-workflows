---
id: 61juv-poc94
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/61juv-poc94.jsonl; use `aw show 61juv-poc94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff6 Wave 6 thorough-suite speedup for top-10 remaining slow files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate seven child Implementation Plan Documents (IPDs) in plan Set `testeff6` to graduate backlog item `24hat-yih93` and reduce thorough-tier (`make test-all`) wall-clock time measurably from the post-Wave-5 baseline (`251.91s` combined `>= 0.5s` call duration across the 10 Wave 6 target files at `542018224` and `499.21s` overall in `24hat-yih93` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling without weakening defect detection:

- Child `68saj-yaw69` (Order 01) eliminates redundant Linux `ps -p <pid> -o lstart=` subprocess spawns for dead process identifiers (PIDs) in `agent_workflows/worktree_lease.py::_process_start_token` when `/proc/self/stat` exists, prunes non-symlinked `.data` companion directories inside `agent_workflows/check_engine.py::_iter_type_files`, extends the non-symlinked lexical fast path in `agent_workflows/research_contract.py::companion_owner_stem`, and adds behavioral regression tests in `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` (end-to-end (E2E) and engine synth suites) backed by three post-commit `tools/mutation_probe.py` checks.
- Child `67cif-cos34` (Order 02) eliminates `O(N * depth)` quadratic `copy.deepcopy` overhead inside `agent_workflows/synth_state.py::redact_run_view` and `_sanitize_value`, prunes `.data` companion directories in `agent_workflows/research_archive.py::_all_docs` and adds an O(1) log-backed fast path in `agent_workflows/research_archive.py::plan_transition` (replaying `<records_root>/meta/<id6>.jsonl` directly with automatic unlogged fallback), caches the remaining two uncached not-multi-model subcases in `tests/test_synth_finalize.py`, and proves unchanged defect detection via two post-commit `tools/mutation_probe.py` checks.
- Child `79gan-fok54` (Order 03) pre-resolves `records_dir` once inside `agent_workflows/engine.py::_install_into_repo_impl` (threading `records_dir_override` into `_records_member_destination`, README ensurers, and `create_setup_artifacts`), folds the standalone `.aw/.gitignore` status probe in `agent_workflows/engine.py::prompt_and_run_commit` into its single batched `git status` call, scopes a worker-process `versioning.resolve_version` cache for static repository-root `(repo_root, version_file)` pairs across static-source classes in `tests/test_installer.py` (excluding `VersionResolutionTests`, `NestedSourceSiblingVersionTests`, `ResolvedVersionStampTests`, and `ResolvedIndexStampTests`), and proves unchanged defect detection via two post-commit `tools/mutation_probe.py` checks.
- Child `80zub-qub21` (Order 04) adds `_skip_opencode_policy_probe(self)` and `_enable_inproc_pinned_and_skip_baseline(self)` across non-policy/non-sandbox classes in `tests/test_oc_runipd.py`, adds `--no-validate --quiet` to `StallWatchdogTests` while preserving all watchdog timers verbatim, updates the stale `"IPDs only"` assertion in `tests/test_oc_runipd.py::ReviewsSelectorDocumentedTests.test_reviews_selector_documented_in_help` to match commit `c2355928e` (specification `76hik-sih74` 2.4a), and caches fake-host scripts and `copy_function=shutil.copy` template clones in `tests/test_ctrlc_prompt_injection.py` while strictly preserving the 11s turn-1 slow-start sensitivity floor, backed by two post-commit `tools/mutation_probe.py` checks.
- Child `15ved-bug88` (Order 05) patches `observe_opencode_policy`, memoizes real `detect_host_capabilities` once per worker, enables `tests/support.py::inproc_pinned_cli()` and `start_suite_baseline` patching, and caches base repo and fake-agent templates in `tests/test_question_parking.py`; adds `--quiet`, worker-cached real `detect_host_capabilities`, `tests/support.py::register_process_tempdir`, `copy_function=shutil.copy`, and shared per-test host fixture seeds in `tests/test_production_fix_it.py`, backed by two post-commit `tools/mutation_probe.py` checks.
- Child `41nuc-cuk50` (Order 06) enables `tests/support.py::inproc_pinned_cli()`, `start_suite_baseline` patching, and two worker-cached committed templates (`with_planned_release=True/False`) in `tests/test_runner_preflight_fail_gates.py`, and caches `_init_repo`, enables `inproc_pinned_cli()`, `start_suite_baseline` patching, worker-cached real `detect_host_capabilities`, and `--quiet` on `test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes` (`test_5_3a`) in `tests/test_freeze_time_refusal.py`, backed by two post-commit `tools/mutation_probe.py` checks.
- Child `50kiw-pah77` (Order 07) prunes `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 merge and runs whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` under 30.00s on an unloaded `>= 12` central processing unit (CPU) host, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`). If `make test-all` still exceeds 120s, it files a tracked Wave 7 follow-up backlog item via `aw backlog new --apply` (committed with `--scope-reason` before final `mypy` and repository checks).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff6 children

- [ ] E-01 CONFIRM 68saj-yaw69 REACHED executed
  - Depends on: none
  - Expected outcome: Child `68saj-yaw69` eliminates dead-PID Linux `ps` fallbacks in `agent_workflows/worktree_lease.py::_process_start_token`, prunes `.data` companion directories in `agent_workflows/check_engine.py::_iter_type_files`, extends `agent_workflows/research_contract.py::companion_owner_stem`, updates `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py`, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 67cif-cos34 REACHED executed
  - Depends on: none
  - Expected outcome: Child `67cif-cos34` removes quadratic `copy.deepcopy` in `agent_workflows/synth_state.py::redact_run_view`, prunes `.data` dirs in `agent_workflows/research_archive.py::_all_docs` and adds an O(1) log-backed fast path in `agent_workflows/research_archive.py::plan_transition`, caches remaining subcase variants in `tests/test_synth_finalize.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 79gan-fok54 REACHED executed
  - Depends on: none
  - Expected outcome: Child `79gan-fok54` pre-resolves `records_dir` inside `agent_workflows/engine.py::_install_into_repo_impl`, folds the `.aw/.gitignore` status check into the batched `git status` probe in `agent_workflows/engine.py::prompt_and_run_commit`, memoizes static repository-root `versioning.resolve_version` calls across static-source classes in `tests/test_installer.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 80zub-qub21 REACHED executed
  - Depends on: none
  - Expected outcome: Child `80zub-qub21` optimizes policy, in-process Command-Line Interface (CLI), and watchdog fixtures across `tests/test_oc_runipd.py`, updates the stale `reviews` help assertion from commit `c2355928e` to restore 0 failures, optimizes template and fake-host caching in `tests/test_ctrlc_prompt_injection.py` while preserving the 11s turn-1 slow-start sensitivity floor, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 15ved-bug88 REACHED executed
  - Depends on: none
  - Expected outcome: Child `15ved-bug88` patches policy probes, memoizes real host capability probes, enables `inproc_pinned_cli()`, and caches templates in `tests/test_question_parking.py`, and adds `--quiet`, worker-cached capability probes, `register_process_tempdir`, and shared per-test host seeds in `tests/test_production_fix_it.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 41nuc-cuk50 REACHED executed
  - Depends on: none
  - Expected outcome: Child `41nuc-cuk50` enables `inproc_pinned_cli()`, `start_suite_baseline` patching, and cached committed templates in `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py` plus worker-cached capability probes and `--quiet` on `test_5_3a`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 50kiw-pah77 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06
  - Expected outcome: Child `50kiw-pah77` prunes `tests/slow_allowlist.txt` on combined HEAD to 0 nonexistent entries and `0 unlisted slow tests`, verifies whole-Set `make test-all` (measuring the Wave 6 10-file `>= 0.5s` call-duration sum against `251.91s` alongside overall wall time against `499.21s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, files a tracked Wave 7 backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `68saj-yaw69` | `20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md` | Skip Linux `ps` fallback for dead PIDs in `worktree_lease._process_start_token`, prune `.data` companion dirs in `check_engine._iter_type_files`, extend `research_contract.companion_owner_stem`, update `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 02 | `67cif-cos34` | `20261229-testeff6-02-67cif-cos34-eliminate-quadratic-deepcopy-in-synth-state-redact-run-view.ipd.md` | Remove quadratic `copy.deepcopy` in `synth_state.redact_run_view`, prune `.data` dirs in `research_archive._all_docs` and add O(1) log-backed fast path in `research_archive.plan_transition`, cache remaining variants in `tests/test_synth_finalize.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 03 | `79gan-fok54` | `20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md` | Pre-resolve `records_dir` in `engine._install_into_repo_impl`, fold `.aw/.gitignore` into the batched `git status` probe in `engine.prompt_and_run_commit`, memoize static repository-root version resolution in `tests/test_installer.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 04 | `80zub-qub21` | `20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md` | Optimize policy, in-process CLI, and watchdog fixtures in `tests/test_oc_runipd.py`, sync stale `reviews` help assertion to `c2355928e`, optimize base/script caching in `tests/test_ctrlc_prompt_injection.py` (preserving the 11s slow-start floor), and run two post-commit `tools/mutation_probe.py` checks. | none |
| 05 | `15ved-bug88` | `20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md` | Patch policy probes, memoize host capabilities, enable `inproc_pinned_cli()`, and cache templates in `tests/test_question_parking.py`; add `--quiet`, worker-cached capabilities, `register_process_tempdir`, and shared host seeds in `tests/test_production_fix_it.py`; and run two post-commit `tools/mutation_probe.py` checks. | none |
| 06 | `41nuc-cuk50` | `20261229-testeff6-06-41nuc-cuk50-optimize-test-runner-preflight-fail-gates-and-test-freeze-ti.ipd.md` | Enable `inproc_pinned_cli()`, `start_suite_baseline` patching, and cached templates in `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py` plus worker-cached capability probes and `--quiet` on `test_5_3a`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 07 | `50kiw-pah77` | `20261229-testeff6-07-50kiw-pah77-prune-slow-allowlist-and-run-whole-set-wave-6-verification-f.ipd.md` | Prune `tests/slow_allowlist.txt` on combined HEAD and run whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, `aw sanitize --agent --verbose`) completing graduation of backlog item `24hat-yih93` across Orders 01 through 06. | `executed:68saj-yaw69, executed:67cif-cos34, executed:79gan-fok54, executed:80zub-qub21, executed:15ved-bug88, executed:41nuc-cuk50` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 68saj-yaw69 (worktree_lease, check_engine, research_contract, synth engine/E2E)"] --> O7["Order 07: 50kiw-pah77 (slow_allowlist, whole-Set verify)"]
    O2["Order 02: 67cif-cos34 (synth_state, research_archive, test_synth_finalize)"] --> O7
    O3["Order 03: 79gan-fok54 (engine, test_installer)"] --> O7
    O4["Order 04: 80zub-qub21 (test_oc_runipd, test_ctrlc_prompt_injection)"] --> O7
    O5["Order 05: 15ved-bug88 (test_question_parking, test_production_fix_it)"] --> O7
    O6["Order 06: 41nuc-cuk50 (test_runner_preflight_fail_gates, test_freeze_time_refusal)"] --> O7
    O7 --> Done{"All 7 children executed on disk?"}
    Done -- "Yes" --> Retire["Runner retires orchestrator 61juv-poc94 to executed"]
    Done -- "No" --> Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/worktree_lease.py::_process_start_token`, `agent_workflows/check_engine.py::_iter_type_files`, and `agent_workflows/research_contract.py::companion_owner_stem` deliver measurable speedup across `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py` with 0 failures, zero deleted tests, and three post-commit `tools/mutation_probe.py` runs reporting `baseline_failing: 0` and `verdict: "killed"`. Owner: `68saj-yaw69`.
- `agent_workflows/synth_state.py::redact_run_view`, `agent_workflows/research_archive.py::_all_docs`, and `agent_workflows/research_archive.py::plan_transition` eliminate quadratic deepcopy and double-scan bottlenecks, `tests/test_synth_finalize.py` achieves measurable speedup with 0 failures and zero deleted tests across all 4 fault-injection buckets, all 3 backends, and all 5 not-multi-model cases, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `67cif-cos34`.
- `agent_workflows/engine.py::_install_into_repo_impl` pre-resolves `records_dir`, `agent_workflows/engine.py::prompt_and_run_commit` batches `.aw/.gitignore` into its single `git status` probe, `tests/test_installer.py` memoizes static repository-root version resolution (leaving live version tests uncached) with measurable speedup, 0 failures, and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `79gan-fok54`.
- `tests/test_oc_runipd.py` eliminates redundant policy probes and cold CLI/validation overhead across non-policy/non-sandbox classes while keeping watchdog timers intact and syncing the stale `reviews` help assertion to `c2355928e` (0 failures), `tests/test_ctrlc_prompt_injection.py` caches fake-host scripts and `shutil.copy` template clones while preserving the 11s turn-1 slow-start sensitivity floor, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `80zub-qub21`.
- `tests/test_question_parking.py` and `tests/test_production_fix_it.py` eliminate redundant policy probes, repeated operating system (OS) sandbox capability probes, live-statusline bypasses, and duplicate repo commits with measurable speedups, 0 failures, and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `15ved-bug88`.
- `tests/test_runner_preflight_fail_gates.py` and `tests/test_freeze_time_refusal.py` eliminate cold `python3 -P -c` subprocesses, repeated OS sandbox capability probes, live-statusline bypasses, and repeated base repo commits with measurable speedups, 0 failures, and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `41nuc-cuk50`.
- `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 nonexistent node IDs and `0 unlisted slow tests`, and `make test-all` confirms measurable reduction in the Wave 6 10-file `>= 0.5s` call-duration sum (against `251.91s` in `24hat-yih93`) alongside overall wall time (against `499.21s`) with 0 failures and zero deleted test functions across Wave 6's 10 target files (filing a tracked Wave 7 backlog item via `aw backlog new --apply` committed with `--scope-reason` before final `mypy` and repository checks if wall time still exceeds 120s). Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `50kiw-pah77`.

## Cross-IPD validation

- Orders 01 through 06 (`68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, and `41nuc-cuk50`) declare strictly disjoint `scope_paths` so all six run safely in parallel in isolated worktrees. Each child independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 07 (`50kiw-pah77`) runs. Owners: `68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`.
- Child `50kiw-pah77` validates combined HEAD after Orders 01 through 06 have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, confirming 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 6's 10 target files, and measurable reduction in the Wave 6 10-file `>= 0.5s` call-duration sum (against `251.91s` in `24hat-yih93`) and overall wall time (against `499.21s`) under `make test-all`, verifying bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and confirming `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `50kiw-pah77`.

## Deferred / out of scope (with reason)

- Wave 7 speedup for any remaining slow test files outside the 10 files named in backlog `24hat-yih93`: evaluated conditionally by child `50kiw-pah77` (`E-03`) after measuring combined HEAD, which files a tracked Wave 7 follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
  - Carrier-Declined: conditional on child 50kiw-pah77 E-03 combined thorough-tier measurement; 50kiw-pah77 creates a tracked Wave 7 follow-up backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 7 speedup is needed.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff6` children `68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77` and performs no direct code edits.
- Under-scope: none. All 10 slow test files listed in backlog `24hat-yih93`, their measured shared production bottlenecks, post-commit `tools/mutation_probe.py` killed verdicts, `tests/slow_allowlist.txt` pruning, `make test-all` verification, bare `python3 -m pytest` under 30.00s, `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `68saj-yaw69`: `tests/test_lane_owner_record_anchoring.py`, `tests/test_research_companion.py`, `tests/test_check_engine.py`, `tests/test_artifact_id_allocator.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_e2e.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `67cif-cos34`: `tests/test_research_archive.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, `tests/test_record_placement.py`, `tests/test_synth_finalize.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `79gan-fok54`: `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `80zub-qub21`: `tests/test_oc_runipd.py`, `tests/test_ctrlc_prompt_injection.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `15ved-bug88`: `tests/test_question_parking.py`, `tests/test_production_fix_it.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `41nuc-cuk50`: `tests/test_runner_preflight_fail_gates.py`, `tests/test_freeze_time_refusal.py`, targeted `python3 -m unittest` check on `tests/test_freeze_time_refusal.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `50kiw-pah77`: `tests/slow_allowlist.txt` `--collect-only` hygiene, combined `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Set `testeff5` (orchestrator `56mew-few55` and verification child `38wat-yib42`) establish all target files, mutation-probe requirements, non-weakening rules, and Wave 7 follow-up conventions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 68saj-yaw69 --history` output confirming `68saj-yaw69` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 68saj-yaw69`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 67cif-cos34 --history` output confirming `67cif-cos34` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 67cif-cos34`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 79gan-fok54 --history` output confirming `79gan-fok54` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 79gan-fok54`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 80zub-qub21 --history` output confirming `80zub-qub21` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 80zub-qub21`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 15ved-bug88 --history` output confirming `15ved-bug88` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 15ved-bug88`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 41nuc-cuk50 --history` output confirming `41nuc-cuk50` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 41nuc-cuk50`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: Pasted `aw show 50kiw-pah77 --history` output confirming `50kiw-pah77` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 50kiw-pah77`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`, including whole-Set `make test-all` (with the Wave 6 10-file `>= 0.5s` call-duration sum against `251.91s` and overall wall time against `499.21s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 61juv-poc94 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261229-testeff6-00-61juv-poc94-coordinate-set-testeff6-wave-6-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 61juv-poc94 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77`) reaches `executed` on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `61juv-poc94` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 61juv-poc94 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

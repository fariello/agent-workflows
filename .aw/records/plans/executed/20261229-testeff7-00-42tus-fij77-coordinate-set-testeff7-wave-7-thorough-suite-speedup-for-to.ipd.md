---
id: 42tus-fij77
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/42tus-fij77.jsonl; use `aw show 42tus-fij77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff7 Wave 7 thorough-suite speedup for top-10 remaining slow files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate seven child Implementation Plan Documents (IPDs) in plan Set `testeff7` to graduate backlog item `46fuz-mey44` and reduce thorough-tier (`make test-all`) wall-clock time measurably from the post-Wave-6 baseline (`237.17s` combined `>= 0.5s` call duration across the 10 Wave 7 target files at `4a2132d67` and `496.08s` overall in `46fuz-mey44` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling without weakening defect detection:

- Child `16noj-qer52` (Order 01) memoizes `agent_workflows/manifest.py::hash_content`, optimizes `agent_workflows/engine.py::collect_target_framework_files` with `os.walk` and optional `sys_dir_override`, and coalesces sequential optional `git add` batches inside `agent_workflows/engine.py::_install_into_repo_impl`. It also makes `tests/test_installer.py::InstallerEndToEndTests` fresh-repo setup lazy (keeping `test_diff_mode` on an uninstalled repo), adds behavioral regression tests, and runs two post-commit `tools/mutation_probe.py` checks.
- Child `25piv-vox42` (Order 02) wraps `agent_workflows/runner_shared.py::expand_selectors` in `_sel.scan_once()`, `_meta.scan_once()`, and `_meta.ephemeral_if_uninitialized()`. In `tests/test_oc_runipd.py`, it isolates `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6` onto an empty temporary repository, patches `observe_opencode_policy` on the two empirically hitting classes (`StartupAttentionIntegrityReportTests` and `TestIsolatedTurnPromptPointsAtTheLane`), and migrates all three `atexit.register` template cleanups to `register_process_tempdir`. In `tests/test_ctrlc_prompt_injection.py`, it consolidates worker-cached repository template builds across the eight isolated-`tmp_path` tests while preserving the 11s turn-1 slow-start floor, backed by two post-commit `tools/mutation_probe.py` checks.
- Child `79xen-quc97` (Order 03) adds O(1) single-log fast paths to `agent_workflows/research_archive.py::apply_moves` and `agent_workflows/research_archive.py::_resolve_one_research` and eliminates duplicate `dry_run=True` + `dry_run=False` metadata appends inside `agent_workflows/research_cmd.py::run_set_outcome` and `agent_workflows/research_cmd.py::run_set_priority`. It adds behavioral regression tests in `tests/test_synth_finalize.py` and runs two post-commit `tools/mutation_probe.py` checks.
- Child `78yif-jej82` (Order 04) batches the four sequential `git config --get` calls in `agent_workflows/git_commit_helper.py::agent_commit_identity` into one `_REAL_POPEN` `git config --get-regexp --null` call. It enables `tests/support.py::inproc_pinned_cli()`, worker-cached `detect_host_capabilities`, and a worker-cached committed fixture template in `tests/test_hook_and_suite_fix_it.py`, patches `observe_opencode_policy` and adds a batched-identity regression test in `tests/test_production_fix_it.py`, and runs two post-commit `tools/mutation_probe.py` checks.
- Child `88nek-naj78` (Order 05) adds a bounded, coherent process-level cache (keyed by interpreter, normalized `sys.path` entries with `st_mtime_ns` and `st_size`, and `sys.meta_path` identity, with monkeypatch bypass) to `agent_workflows/suite_cache.py::_distributions_digest` and batches the three `git rev-parse` calls inside `agent_workflows/suite_cache.py::_working_tree_id`. It optimizes template cleanup, `shutil.copy`, and dummy `pytest.ini` plugins plus adds behavioral regression tests in `tests/test_suite_cache.py`, backed by two post-commit `tools/mutation_probe.py` checks.
- Child `79xez-nug49` (Order 06) builds worker-cached repo templates and uses `tests/support.py::run_cli_inproc` (preserving real subprocess smoke checks) in `tests/test_research_index_name_fm_mismatch.py` and `tests/test_orchestrator_status_gate.py`. In `tests/test_runfresh_end_to_end.py`, it adds the missing policy/version early-exit guard to `_FAKE_HOST_SCRIPT`, optimizes `_get_prepare_only_options`, compiles missing or stale `.pyc` files in-process (`workers=1`) without multiprocessing pool startup, and caches per-`(setid, orch_id6, child_id6, mutate_active)` committed fixtures while keeping all real `os.execv` and linter-drift subprocess runs intact, backed by three post-commit `tools/mutation_probe.py` checks.
- Child `57vex-wix23` (Order 07) prunes `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 merge and runs whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` under 30.00s on an unloaded `>= 12` central processing unit (CPU) host, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`). If `make test-all` still exceeds 120s, it files a tracked Wave 8 follow-up backlog item via `aw backlog new --apply` (committed with `--scope-reason` before final `mypy` and repository checks).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff7 children

- [ ] E-01 CONFIRM 16noj-qer52 REACHED executed
  - Depends on: none
  - Expected outcome: Child `16noj-qer52` memoizes `agent_workflows/manifest.py::hash_content`, optimizes `agent_workflows/engine.py::collect_target_framework_files` and batches optional `git add` staging inside `agent_workflows/engine.py::_install_into_repo_impl`, updates `tests/test_installer.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 25piv-vox42 REACHED executed
  - Depends on: none
  - Expected outcome: Child `25piv-vox42` wraps `agent_workflows/runner_shared.py::expand_selectors` in `_sel.scan_once()`, `_meta.scan_once()`, and `_meta.ephemeral_if_uninitialized()`, isolates `tests/test_oc_runipd.py::SelectorErrorTests.test_unresolved_selector_identifies_missing_file_or_id6`, optimizes policy-probe fixtures and `register_process_tempdir` cleanup in `tests/test_oc_runipd.py`, consolidates worker-cached repository template builds in `tests/test_ctrlc_prompt_injection.py` (preserving the 11s turn-1 slow-start floor), proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 79xen-quc97 REACHED executed
  - Depends on: none
  - Expected outcome: Child `79xen-quc97` adds O(1) single-log fast paths in `agent_workflows/research_archive.py::apply_moves` and `agent_workflows/research_archive.py::_resolve_one_research`, eliminates duplicate metadata appends in `agent_workflows/research_cmd.py::run_set_outcome` and `run_set_priority`, adds behavioral regression tests in `tests/test_synth_finalize.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 78yif-jej82 REACHED executed
  - Depends on: none
  - Expected outcome: Child `78yif-jej82` batches the four `git config` reads in `agent_workflows/git_commit_helper.py::agent_commit_identity`, enables `inproc_pinned_cli()`, worker-cached `detect_host_capabilities`, and a cached committed template in `tests/test_hook_and_suite_fix_it.py`, patches `observe_opencode_policy` and adds a batched-identity regression test in `tests/test_production_fix_it.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 88nek-naj78 REACHED executed
  - Depends on: none
  - Expected outcome: Child `88nek-naj78` caches `agent_workflows/suite_cache.py::_distributions_digest` with normalized `sys.path` mtime/size and `sys.meta_path` coherence plus bounded eviction, batches `git rev-parse` inside `agent_workflows/suite_cache.py::_working_tree_id`, optimizes `tests/test_suite_cache.py` and adds behavioral regression tests, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 79xez-nug49 REACHED executed
  - Depends on: none
  - Expected outcome: Child `79xez-nug49` optimizes `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py` (preserving subprocess smoke tests and all real `os.execv` restart runs), proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 57vex-wix23 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06
  - Expected outcome: Child `57vex-wix23` prunes `tests/slow_allowlist.txt` on combined HEAD to 0 nonexistent entries and `0 unlisted slow tests`, verifies whole-Set `make test-all` (measuring the Wave 7 10-file `>= 0.5s` call-duration sum against `237.17s` alongside overall wall time against `496.08s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, files a tracked Wave 8 backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `16noj-qer52` | `20261229-testeff7-01-16noj-qer52-memoize-manifest-hash-content-walk-optimize-engine-collect-t.ipd.md` | Memoize `manifest.hash_content`, walk-optimize `engine.collect_target_framework_files` with `sys_dir_override`, batch optional `git add` staging in `engine._install_into_repo_impl`, make `InstallerEndToEndTests` setup lazy in `tests/test_installer.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 02 | `25piv-vox42` | `20261229-testeff7-02-25piv-vox42-wrap-expand-selectors-in-scan-once-and-optimize-test-oc-runi.ipd.md` | Wrap `runner_shared.expand_selectors` in `_sel.scan_once()`, `_meta.scan_once()`, and `_meta.ephemeral_if_uninitialized()`, optimize `SelectorErrorTests`, policy probes, and `register_process_tempdir` cleanup in `tests/test_oc_runipd.py`, consolidate worker-cached repo templates in `tests/test_ctrlc_prompt_injection.py` (preserving 11s slow-start floor), and run two post-commit `tools/mutation_probe.py` checks. | none |
| 03 | `79xen-quc97` | `20261229-testeff7-03-79xen-quc97-fast-path-research-archive-apply-moves-and-resolve-one-resea.ipd.md` | Add O(1) single-log fast paths in `research_archive.apply_moves` and `_resolve_one_research`, eliminate duplicate appends in `research_cmd.run_set_outcome` and `run_set_priority`, add behavioral regression tests in `tests/test_synth_finalize.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 04 | `78yif-jej82` | `20261229-testeff7-04-78yif-jej82-batch-git-config-lookups-in-git-commit-helper-and-optimize-t.ipd.md` | Batch `git config` reads in `git_commit_helper.agent_commit_identity`, optimize `tests/test_hook_and_suite_fix_it.py` (`inproc_pinned_cli`, worker-cached `detect_host_capabilities`, cached template) and `tests/test_production_fix_it.py` (policy patch, regression test), and run two post-commit `tools/mutation_probe.py` checks. | none |
| 05 | `88nek-naj78` | `20261229-testeff7-05-88nek-naj78-cache-suite-cache-distributions-digest-batch-working-tree-id.ipd.md` | Cache `suite_cache._distributions_digest` with normalized `sys.path` mtime/size and `sys.meta_path` invalidation plus bounded eviction, batch `git rev-parse` in `suite_cache._working_tree_id`, optimize `tests/test_suite_cache.py` with regression tests, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 06 | `79xez-nug49` | `20261229-testeff7-06-79xez-nug49-optimize-test-research-index-name-fm-mismatch-test-orchestra.ipd.md` | Cache repo templates and use `run_cli_inproc` (keeping subprocess smoke tests) in `tests/test_research_index_name_fm_mismatch.py` and `tests/test_orchestrator_status_gate.py`, fix `_FAKE_HOST_SCRIPT` probes and optimize `--prepare-only`/templates in `tests/test_runfresh_end_to_end.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 07 | `57vex-wix23` | `20261229-testeff7-07-57vex-wix23-prune-slow-allowlist-and-run-whole-set-wave-7-verification-f.ipd.md` | Prune `tests/slow_allowlist.txt` on combined HEAD and run whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, `aw sanitize --agent --verbose`) completing graduation of backlog item `46fuz-mey44` across Orders 01 through 06. | `executed:16noj-qer52, executed:25piv-vox42, executed:79xen-quc97, executed:78yif-jej82, executed:88nek-naj78, executed:79xez-nug49` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 16noj-qer52 (manifest, engine, test_installer)"] --> O7["Order 07: 57vex-wix23 (slow_allowlist, whole-Set verify)"]
    O2["Order 02: 25piv-vox42 (runner_shared, test_oc_runipd, test_ctrlc_prompt_injection)"] --> O7
    O3["Order 03: 79xen-quc97 (research_archive, research_cmd, test_synth_finalize)"] --> O7
    O4["Order 04: 78yif-jej82 (git_commit_helper, test_hook_and_suite_fix_it, test_production_fix_it)"] --> O7
    O5["Order 05: 88nek-naj78 (suite_cache, test_suite_cache)"] --> O7
    O6["Order 06: 79xez-nug49 (test_research_index_name_fm_mismatch, test_orchestrator_status_gate, test_runfresh_end_to_end)"] --> O7
    O7 --> Done{"All 7 children executed on disk?"}
    Done -- "Yes" --> Retire["Runner retires orchestrator 42tus-fij77 to executed"]
    Done -- "No" --> Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/manifest.py::hash_content`, `agent_workflows/engine.py::collect_target_framework_files`, and optional `git add` batching inside `agent_workflows/engine.py::_install_into_repo_impl` deliver measurable speedup across `tests/test_installer.py` with 0 failures, zero deleted tests, and two post-commit `tools/mutation_probe.py` runs reporting `baseline_failing: 0` and `verdict: "killed"`. Owner: `16noj-qer52`.
- `agent_workflows/runner_shared.py::expand_selectors` coalesces freshness scans via `_sel.scan_once()`, `_meta.scan_once()`, and `_meta.ephemeral_if_uninitialized()`. `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py` deliver measurable reductions without weakening watchdog, policy, sandbox, or 11s slow-start invariants (0 failures, zero deleted tests), and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `25piv-vox42`.
- `agent_workflows/research_archive.py::apply_moves`, `agent_workflows/research_archive.py::_resolve_one_research`, and `agent_workflows/research_cmd.py::run_set_outcome` / `run_set_priority` eliminate full-tree scans and duplicate metadata appends, `tests/test_synth_finalize.py` delivers measurable speedup with 0 failures and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `79xen-quc97`.
- `agent_workflows/git_commit_helper.py::agent_commit_identity` batches its four `git config` reads into one call, `tests/test_hook_and_suite_fix_it.py` and `tests/test_production_fix_it.py` deliver measurable speedup with 0 failures, zero deleted tests, and intact real git hooks, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `78yif-jej82`.
- `agent_workflows/suite_cache.py::_distributions_digest` and `_working_tree_id` eliminate per-call metadata rescans and redundant `git rev-parse` spawns, `tests/test_suite_cache.py` delivers measurable speedup with 0 failures and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `88nek-naj78`.
- `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py` deliver measurable speedups with 0 failures, zero deleted tests, preserved subprocess smoke checks and real `os.execv` restart verification, and three post-commit `tools/mutation_probe.py` runs reporting `baseline_failing: 0` and `verdict: "killed"`. Owner: `79xez-nug49`.
- `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 nonexistent node IDs and `0 unlisted slow tests`. `make test-all` confirms measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum (against `237.17s` in `46fuz-mey44`) and overall wall time (against `496.08s`) with 0 failures and zero deleted test functions across Wave 7's 10 target files. If `make test-all` still exceeds 120s, a tracked Wave 8 backlog item is filed via `aw backlog new --apply` and committed with `--scope-reason` before final `mypy` and repository checks. Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `57vex-wix23`.

## Cross-IPD validation

- Orders 01 through 06 (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, and `79xez-nug49`) declare strictly disjoint `scope_paths` so all six run safely in parallel in isolated worktrees. Each child independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 07 (`57vex-wix23`) runs. Owners: `16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, `79xez-nug49`.
- Child `57vex-wix23` validates combined HEAD after Orders 01 through 06 have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, confirming 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 7's 10 target files, and measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum (against `237.17s` in `46fuz-mey44`) and overall wall time (against `496.08s`) under `make test-all`, verifying bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and confirming `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `57vex-wix23`.

## Deferred / out of scope (with reason)

- Wave 8 speedup for any remaining slow test files outside the 10 files named in backlog `46fuz-mey44`: evaluated conditionally by child `57vex-wix23` (`E-03`) after measuring combined HEAD, which files a tracked Wave 8 follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
  - Carrier-Declined: conditional on child 57vex-wix23 E-03 combined thorough-tier measurement; 57vex-wix23 creates a tracked Wave 8 follow-up backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 8 speedup is needed.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff7` children `16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, `79xez-nug49`, and `57vex-wix23` and performs no direct code edits.
- Under-scope: none. All 10 slow test files listed in backlog `46fuz-mey44`, their measured shared production bottlenecks, post-commit `tools/mutation_probe.py` killed verdicts, `tests/slow_allowlist.txt` pruning, `make test-all` verification, bare `python3 -m pytest` under 30.00s, `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `16noj-qer52`: `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `25piv-vox42`: `tests/test_oc_runipd.py`, `tests/test_ctrlc_prompt_injection.py`, `tests/test_selector_scan_once.py`, `tests/test_unresolved_selector_near_match.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_agy_runipd_cli.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `79xen-quc97`: `tests/test_synth_finalize.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, `tests/test_research_descriptive_safety.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_readers_record_modules.py`, `tests/test_record_placement.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `78yif-jej82`: `tests/test_hook_and_suite_fix_it.py`, `tests/test_production_fix_it.py`, `tests/test_agent_commit_identity.py`, `tests/test_git_commit_helper.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `88nek-naj78`: `tests/test_suite_cache.py`, `tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, `tests/test_suite_exit_code_authority.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `79xez-nug49`: `tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, `tests/test_runfresh_end_to_end.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `57vex-wix23`: `tests/slow_allowlist.txt` `--collect-only` hygiene, combined `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Set `testeff6` (orchestrator `61juv-poc94` and verification child `50kiw-pah77`) establish all target files, mutation-probe requirements, non-weakening rules, and Wave 8 follow-up conventions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 16noj-qer52 --history` output confirming `16noj-qer52` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 16noj-qer52`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 25piv-vox42 --history` output confirming `25piv-vox42` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 25piv-vox42`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 79xen-quc97 --history` output confirming `79xen-quc97` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 79xen-quc97`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 78yif-jej82 --history` output confirming `78yif-jej82` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 78yif-jej82`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 88nek-naj78 --history` output confirming `88nek-naj78` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 88nek-naj78`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 79xez-nug49 --history` output confirming `79xez-nug49` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 79xez-nug49`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: Pasted `aw show 57vex-wix23 --history` output confirming `57vex-wix23` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 57vex-wix23`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`, including whole-Set `make test-all` (with the Wave 7 10-file `>= 0.5s` call-duration sum against `237.17s` and overall wall time against `496.08s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` evidence.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 42tus-fij77 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261229-testeff7-00-42tus-fij77-coordinate-set-testeff7-wave-7-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, `79xez-nug49`, and `57vex-wix23`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 42tus-fij77 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, `79xez-nug49`, and `57vex-wix23`) reaches `executed` on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `42tus-fij77` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 42tus-fij77 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

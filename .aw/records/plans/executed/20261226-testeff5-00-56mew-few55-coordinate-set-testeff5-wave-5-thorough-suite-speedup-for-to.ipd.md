---
id: 56mew-few55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/56mew-few55.jsonl; use `aw show 56mew-few55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff5 Wave 5 thorough-suite speedup for top-10 remaining slow files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate seven child Implementation Plan Documents (IPDs) in plan Set `testeff5` to graduate backlog item `36vip-buv51` and reduce thorough-tier (`make test-all`) wall-clock time measurably from the post-Wave-4 baseline (`324.16s` combined `>= 0.5s` call duration across the 10 Wave 5 target files at `ed4872ff9` and `513.04s` overall in `36vip-buv51` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling without weakening defect detection:

- Child `74sew-dob12` (Order 01) eliminates unnecessary `agent_workflows/artifact_core.py::global_artifact_ids` scans in `agent_workflows/config.py::validate_setid_for_authoring` and adds a symlink- and parent-traversal-safe lexical fast path in `agent_workflows/research_contract.py::companion_owner_stem`. It also guards `agent_workflows/check_engine.py::_type_dirs` with `OSError`-safe `is_dir()` and scan-cache tuple caching, deduplicates Step 2 walks inside `agent_workflows/artifact_adopt.py::repository_id6s` under `agent_workflows/selectors.py::scan_once`, and updates `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` (end-to-end (E2E) and engine synth suites) with post-commit `tools/mutation_probe.py` proof.
- Child `25tod-qab19` (Order 02) caches non-moving brief companion-directory, metadata-context, and `research_root` resolution across the journal step loop of `agent_workflows/synth_finalize.py::run_finalize`, refreshing the brief companion directory unconditionally on `research-promote-brief` or when missing. It also caches remaining repeated subcase fixtures in `tests/test_synth_finalize.py` with post-commit `tools/mutation_probe.py` proof.
- Child `32qur-neq89` (Order 03) precompiles template bytecode once via `compileall.compile_dir` in `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` and includes `defect_report` in `tests/test_runfresh_end_to_end.py::_FAKE_HOST_SCRIPT`. It keeps all 6 real-subprocess `os.execv` restart and pinning checks intact, backed by post-commit `tools/mutation_probe.py` proof.
- Child `91haj-qaq98` (Order 04) enters existing `agent_workflows/versioning.py::cache_scope` around `agent_workflows/engine.py::run` (leaving `agent_workflows/engine.py::_install_into_repo_impl`, `agent_workflows/engine.py::uninstall_repo`, `agent_workflows/engine.py::plan_uninstall`, and `agent_workflows/engine.py::_system_member_destination` untouched, strictly complementary to pending bug plan `63kez-min57`). It also rewrites `tests/repo_template.py::directory_content_digest` with `os.walk` sorted by relative path-parts tuples and optimizes remaining non-uninstall setup loops in `tests/test_installer.py` with post-commit `tools/mutation_probe.py` proof.
- Child `90quv-qem55` (Order 05) removes active-statusline `tests/support.py::inproc_pinned_cli` bypasses (with subcommand-guarded `--quiet` on `tests/test_ipdrunner_runagy_shim.py`) and memoizes real operating system (OS) sandbox capability probes once per worker (returning fresh copies via `HostSandboxCapabilities.from_dict`) across `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`. It also passes `--no-validate` on non-validation `start` subprocess tests in `tests/test_ipdrunner_runagy_shim.py` (never `resume`) and caches git/plan templates while trimming fault-mode retries (`--retry-budget 0 --quiet`) in `tests/test_codex_runipd.py`, backed by post-commit `tools/mutation_probe.py` proof.
- Child `26pew-vop38` (Order 06) patches redundant fake-binary policy and sandbox probes in `tests/test_ctrlc_prompt_injection.py` while preserving the 11s turn-1 slow-start floor from executed plan `62qez-yen27`. It also overlaps the isolated control-child (`_STALL_SECS = 2.5s`) subprocess with the in-process heartbeat-child (`_HB_SECS = 4.0s`) check in `tests/test_suite_slot_lock.py` while keeping all OS timer and lock margins verbatim, backed by post-commit `tools/mutation_probe.py` proof.
- Child `38wat-yib42` (Order 07) prunes `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 merge and runs whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` under 30.00s on an unloaded `>= 12` central processing unit (CPU) host, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`). If `make test-all` still exceeds 120s, it files a tracked Wave 6 follow-up backlog item via `aw backlog new --apply` (committed with `--scope-reason`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff5 children

- [ ] E-01 CONFIRM 74sew-dob12 REACHED executed
  - Depends on: none
  - Expected outcome: Child `74sew-dob12` optimizes `agent_workflows/config.py::validate_setid_for_authoring`, `agent_workflows/research_contract.py::companion_owner_stem`, `agent_workflows/check_engine.py::_type_dirs`, and `agent_workflows/artifact_adopt.py::repository_id6s`, updates `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 25tod-qab19 REACHED executed
  - Depends on: none
  - Expected outcome: Child `25tod-qab19` caches non-moving companion-directory and metadata-context resolution across journal steps in `agent_workflows/synth_finalize.py::run_finalize`, optimizes repeated fixture setups in `tests/test_synth_finalize.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 32qur-neq89 REACHED executed
  - Depends on: none
  - Expected outcome: Child `32qur-neq89` precompiles template bytecode in `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` and adds `defect_report` to `_FAKE_HOST_SCRIPT` while preserving all 6 real-subprocess `os.execv` restart and pinning tests, proves unchanged defect detection via a post-commit `tools/mutation_probe.py` run (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 91haj-qaq98 REACHED executed
  - Depends on: none
  - Expected outcome: Child `91haj-qaq98` wires `agent_workflows/versioning.py::cache_scope` around `agent_workflows/engine.py::run` (leaving `_install_into_repo_impl`, `uninstall_repo`, `plan_uninstall`, and `_system_member_destination` untouched, strictly complementary to pending plan `63kez-min57`), rewrites `tests/repo_template.py::directory_content_digest` using `os.walk` sorted by relative path-parts tuples, optimizes remaining non-uninstall setups in `tests/test_installer.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 90quv-qem55 REACHED executed
  - Depends on: none
  - Expected outcome: Child `90quv-qem55` fixes active-statusline `inproc_pinned_cli` bypasses (with subcommand-guarded `--quiet`), memoizes real OS sandbox capability probes once per worker, passes `--no-validate` on non-validation `start` subprocess shim tests (never `resume`), and caches templates / trims fault-mode retry loops across `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 26pew-vop38 REACHED executed
  - Depends on: none
  - Expected outcome: Child `26pew-vop38` patches redundant fake-binary probes in `tests/test_ctrlc_prompt_injection.py` (preserving the 11s turn-1 slow-start sensitivity floor) and overlaps isolated control-child subprocesses with in-process heartbeat checks in `tests/test_suite_slot_lock.py` (preserving `_HB_SECS` and `_STALL_SECS` verbatim), proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 38wat-yib42 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06
  - Expected outcome: Child `38wat-yib42` prunes `tests/slow_allowlist.txt` on combined HEAD to 0 nonexistent entries and `0 unlisted slow tests`, verifies whole-Set `make test-all` (measuring the Wave 5 10-file `>= 0.5s` call-duration sum against `324.16s` alongside overall wall time against `513.04s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, files a tracked Wave 6 backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `74sew-dob12` | `20261226-testeff5-01-74sew-dob12-optimize-setid-validation-companion-path-checks-repository-i.ipd.md` | Fast-path `config.validate_setid_for_authoring`, `research_contract.companion_owner_stem`, `check_engine._type_dirs`, and `artifact_adopt.repository_id6s`, update `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 02 | `25tod-qab19` | `20261226-testeff5-02-25tod-qab19-cache-journal-companion-resolution-in-synth-finalize-and-opt.ipd.md` | Cache non-moving companion and metadata context across journal steps in `agent_workflows/synth_finalize.py::run_finalize`, optimize repeated fixtures in `tests/test_synth_finalize.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 03 | `32qur-neq89` | `20261226-testeff5-03-32qur-neq89-precompile-template-bytecode-and-include-defect-report-in-te.ipd.md` | Precompile template bytecode via `compileall` and add `defect_report` to `_FAKE_HOST_SCRIPT` in `tests/test_runfresh_end_to_end.py` while keeping all 6 real-subprocess tests intact, and run a post-commit `tools/mutation_probe.py` check. | none |
| 04 | `91haj-qaq98` | `20261226-testeff5-04-91haj-qaq98-wire-versioning-cache-scope-in-engine-speed-up-directory-dig.ipd.md` | Wire `versioning.cache_scope()` around `agent_workflows/engine.py::run`, rewrite `tests/repo_template.py::directory_content_digest` with path-parts-sorted `os.walk`, optimize non-uninstall setups in `tests/test_installer.py` (complementary to `63kez-min57`), and run two post-commit `tools/mutation_probe.py` checks. | none |
| 05 | `90quv-qem55` | `20261226-testeff5-05-90quv-qem55-optimize-test-oc-runipd-test-ipdrunner-runagy-shim-and-test.ipd.md` | Fix statusline `inproc_pinned_cli` bypasses, memoize real OS sandbox probes once per worker, pass `--no-validate` on non-validation `start` shim subprocess tests, cache git/plan templates, and trim fault-mode retries across `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 06 | `26pew-vop38` | `20261226-testeff5-06-26pew-vop38-optimize-test-ctrlc-prompt-injection-probes-and-overlap-hear.ipd.md` | Patch fake-binary probes in `tests/test_ctrlc_prompt_injection.py` (preserving the 11s turn-1 sensitivity floor) and overlap isolated control-child subprocesses with in-process heartbeat checks in `tests/test_suite_slot_lock.py` (preserving `_HB_SECS` and `_STALL_SECS`), and run two post-commit `tools/mutation_probe.py` checks. | none |
| 07 | `38wat-yib42` | `20261226-testeff5-07-38wat-yib42-prune-slow-allowlist-and-run-whole-set-wave-5-verification-f.ipd.md` | Prune `tests/slow_allowlist.txt` on combined HEAD and run whole-Set `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`. | `executed:74sew-dob12, executed:25tod-qab19, executed:32qur-neq89, executed:91haj-qaq98, executed:90quv-qem55, executed:26pew-vop38` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 74sew-dob12 (config, research_contract, check_engine, artifact_adopt, synth E2E/engine)"] --> O7["Order 07: 38wat-yib42 (slow_allowlist, whole-Set verify)"]
    O2["Order 02: 25tod-qab19 (synth_finalize, test_synth_finalize)"] --> O7
    O3["Order 03: 32qur-neq89 (test_runfresh_end_to_end)"] --> O7
    O4["Order 04: 91haj-qaq98 (engine versioning cache, repo_template, test_installer)"] --> O7
    O5["Order 05: 90quv-qem55 (test_oc_runipd, test_ipdrunner_runagy_shim, test_codex_runipd)"] --> O7
    O6["Order 06: 26pew-vop38 (test_ctrlc_prompt_injection, test_suite_slot_lock)"] --> O7
    O7 --> Done{"All 7 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 56mew-few55 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/config.py::validate_setid_for_authoring`, `agent_workflows/research_contract.py::companion_owner_stem`, `agent_workflows/check_engine.py::_type_dirs`, and `agent_workflows/artifact_adopt.py::repository_id6s` deliver measurable speedup across `tests/test_synth_e2e.py` and `tests/test_synth_engine_spec.py` with 0 failures, zero deleted tests, and deterministic tempdir teardown. Three post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `74sew-dob12`.
- `agent_workflows/synth_finalize.py::run_finalize` caches non-moving brief companion-directory, metadata-context, and `research_root` lookups across journal steps while preserving post-move `research-promote-brief` refresh. `tests/test_synth_finalize.py` achieves measurable speedup with 0 failures and zero deleted tests across all 4 fault-injection buckets, all 3 backends, and all 5 not-multi-model cases, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `25tod-qab19`.
- `tests/test_runfresh_end_to_end.py` precompiles worker template bytecode via `compileall` and adds `defect_report` to `_FAKE_HOST_SCRIPT`, achieving large wall-clock reduction while keeping real-subprocess `os.execv` restart, `AW_NO_DRIVER_RESTART=1`, nested-call pinning, and `RUNFRESH_MUTATE_RESTART_DECISION=1` sensitivity intact. A post-commit `tools/mutation_probe.py` run reports `baseline_failing: 0` and `verdict: "killed"`. Owner: `32qur-neq89`.
- `agent_workflows/engine.py::run` enters `agent_workflows/versioning.py::cache_scope` while leaving `_install_into_repo_impl`, `uninstall_repo`, `plan_uninstall`, and `_system_member_destination` untouched (complementary to pending plan `63kez-min57`). `tests/repo_template.py::directory_content_digest` uses `os.walk` sorted by relative path-parts tuples with exact SHA-256 parity, `tests/test_installer.py` achieves measurable speedup with 0 failures and zero deleted tests, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `91haj-qaq98`.
- `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_codex_runipd.py` eliminate statusline `inproc_pinned_cli` bypasses, memoize real OS sandbox probes once per worker, skip validation on non-validation `start` shim runs (never `resume`), and trim redundant fault-mode retry loops while preserving watchdog, pinning, and sandbox boundaries with measurable speedups and 0 failures. Three post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `90quv-qem55`.
- `tests/test_ctrlc_prompt_injection.py` trims fake-binary probes while preserving the 11s turn-1 slow-start sensitivity floor, and `tests/test_suite_slot_lock.py` overlaps isolated control-child subprocesses with in-process heartbeat checks while keeping `_HB_SECS` and `_STALL_SECS` verbatim with ~5s reduction and 0 failures. Two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `26pew-vop38`.
- `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 nonexistent node IDs and `0 unlisted slow tests`, and `make test-all` confirms measurable reduction in the Wave 5 10-file `>= 0.5s` call-duration sum (against `324.16s` in `36vip-buv51`) alongside overall wall time (against `513.04s`) with 0 failures and zero deleted test functions across Wave 5's 10 target files (filing a tracked Wave 6 backlog item via `aw backlog new --apply` committed with `--scope-reason` if wall time still exceeds 120s). Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `38wat-yib42`.

## Cross-IPD validation

- Orders 01 through 06 (`74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, and `26pew-vop38`) declare strictly disjoint `scope_paths` so all six run safely in parallel in isolated worktrees. Each child independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 07 (`38wat-yib42`) runs. Owners: `74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, `26pew-vop38`.
- Child `38wat-yib42` validates combined HEAD after Orders 01 through 06 have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, confirming 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 5's 10 target files, and measurable reduction in the Wave 5 10-file `>= 0.5s` call-duration sum (against `324.16s` in `36vip-buv51`) and overall wall time (against `513.04s`) under `make test-all`, verifying bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and confirming `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `38wat-yib42`.

## Deferred / out of scope (with reason)

- Pre-resolving destination context in `agent_workflows/engine.py::plan_uninstall`, `agent_workflows/engine.py::uninstall_repo`, and `agent_workflows/engine.py::_system_member_destination`: owned by pending bug plan `63kez-min57` (graduating backlog item `42gaw-xak57`), complementary to child `91haj-qaq98`.
  - Carrier: 63kez-min57
  - Carrier-Evidence: .aw/records/plans/executed/20261226-uninstperf-01-63kez-min57-pre-resolve-system-destination-context-in-uninstall-and-enab.ipd.md
- Wave 6 speedup for any remaining slow test files outside the 10 files named in backlog `36vip-buv51`: evaluated conditionally by child `38wat-yib42` (`E-03`) after measuring combined HEAD, which files a tracked Wave 6 follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
  - Carrier-Declined: conditional on child 38wat-yib42 E-03 combined thorough-tier measurement; 38wat-yib42 creates a tracked Wave 6 follow-up backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 6 speedup is needed.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff5` children `74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, `26pew-vop38`, and `38wat-yib42` and performs no direct code edits.
- Under-scope: none. All 10 slow test files listed in backlog `36vip-buv51`, their measured shared production bottlenecks, post-commit `tools/mutation_probe.py` killed verdicts, `tests/slow_allowlist.txt` pruning, `make test-all` verification, bare `python3 -m pytest` under 30.00s, `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `74sew-dob12`: `tests/test_artifact_adopt.py`, `tests/test_artifact_id_allocator.py`, `tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`, `tests/test_check_engine.py`, `tests/test_mnemonic_setids.py`, `tests/test_research_companion.py`, `tests/test_cutover_log_research_writers.py`, `tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `25tod-qab19`: `tests/test_synth_finalize.py` (including all 4 fault-injection buckets, all 3 backends, and all 5 not-multi-model cases), bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `32qur-neq89`: `tests/test_runfresh_end_to_end.py`, `RUNFRESH_MUTATE_RESTART_DECISION=1` sensitivity check, bare `python3 -m pytest`, post-commit `tools/mutation_probe.py` run, and `python3 -m mypy agent_workflows`.
- Child `91haj-qaq98`: `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_repo_template.py`, `tests/test_versioning.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `90quv-qem55`: `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_codex_runipd.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `26pew-vop38`: `tests/test_ctrlc_prompt_injection.py`, `tests/test_suite_slot_lock.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `38wat-yib42`: `tests/slow_allowlist.txt` `--collect-only` hygiene, combined `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`.

## Open questions

No open questions. Backlog `36vip-buv51` and executed Set `testeff4` (orchestrator `98dur-rev21` and verification child `22gij-qiv38`) establish all target files, mutation-probe requirements, non-weakening rules, and Wave 6 follow-up conventions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 74sew-dob12 --history` output confirming `74sew-dob12` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 74sew-dob12`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 25tod-qab19 --history` output confirming `25tod-qab19` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 25tod-qab19`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 32qur-neq89 --history` output confirming `32qur-neq89` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 32qur-neq89`, or the runner's automated retirement check) that `V-01` and `V-02` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 91haj-qaq98 --history` output confirming `91haj-qaq98` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 91haj-qaq98`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 90quv-qem55 --history` output confirming `90quv-qem55` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 90quv-qem55`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 26pew-vop38 --history` output confirming `26pew-vop38` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 26pew-vop38`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: Pasted `aw show 38wat-yib42 --history` output confirming `38wat-yib42` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 38wat-yib42`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`, including whole-Set `make test-all` (with the Wave 5 10-file `>= 0.5s` call-duration sum against `324.16s` and overall wall time against `513.04s`), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 56mew-few55 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261226-testeff5-00-56mew-few55-coordinate-set-testeff5-wave-5-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, `26pew-vop38`, and `38wat-yib42`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 56mew-few55 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, `26pew-vop38`, and `38wat-yib42`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `56mew-few55` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 56mew-few55 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

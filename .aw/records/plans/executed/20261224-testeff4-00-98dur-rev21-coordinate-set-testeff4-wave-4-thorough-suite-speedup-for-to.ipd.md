---
id: 98dur-rev21
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98dur-rev21.jsonl; use `aw show 98dur-rev21`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff4 Wave 4 thorough-suite speedup for top-10 remaining slow files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in plan Set `testeff4` to graduate backlog item `93tuh-kah85` and reduce thorough-tier (`make test-all`) wall-clock time measurably from the post-Wave-3 baseline (`413.78s` combined `>= 0.5s` call duration across the 10 Wave 4 target files and `523.42s` overall in `93tuh-kah85`; `536.59s` on combined HEAD in executed `17fej-puq13` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling without weakening defect detection:

- Child `91xuc-mud68` (Order 01) adds fast-path anchor filtering in `agent_workflows/spec_citations.py::stale_spec_anchors`, eliminates the duplicate `agent_workflows/ipd_lint.py::parse` pass inside `agent_workflows/open_questions.py::unified_open_questions`, caches `agent_workflows/ipd_lint.py::_meta_context_and_state_map` lookups by raw path for absolute paths inside `agent_workflows/selectors.py::scan_once`, and optimizes `tests/test_runfresh_end_to_end.py` and `tests/test_ipd_lint.py` with post-commit `tools/mutation_probe.py` proof.
- Child `11dav-sew67` (Order 02) skips upstream-less `git fetch --quiet` spawns in `agent_workflows/engine.py::run_git_diagnostics`, fixes ambient `AW_HOME`, `AW_CONFIG_DIR`, and `XDG_CONFIG_HOME` host-isolation leaks (which cause slow physical-disk `os.fsync` calls and cross-worker registry lock contention) in `tests/test_installer.py`, and reuses cached installed-repo fixtures across remaining uncached installer tests with post-commit `tools/mutation_probe.py` proof.
- Child `29dob-xef15` (Order 03) wraps `agent_workflows/artifact_adopt.py::repository_id6s` and read-only pre-journal phases in `agent_workflows/synth_finalize.py::run_finalize` with `agent_workflows/artifact_meta.py::scan_once` and introduces worker-cached seeded spec-run templates in `tests/test_synth_finalize.py` with post-commit `tools/mutation_probe.py` proof.
- Child `95wuy-qup78` (Order 04) limits the 11s slow-start delay to turn 1 and caches per-`id6` committed repos in `tests/test_ctrlc_prompt_injection.py` (preserving turn-1 timeout-ceiling sensitivity in `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_survive_slow_host_start_both_hosts` from executed `62qez-yen27`), uses `tests/support.py::clone_template_git_repo` and tightens pure polling sleeps in `tests/test_runner_stop_triggers_e2e.py`, and runs independent slot-lock verification subprocesses concurrently in `tests/test_suite_slot_lock.py` while preserving all operating system (OS) timer, signal, and heartbeat margins, backed by post-commit `tools/mutation_probe.py` proof.
- Child `20zid-kur31` (Order 05) expands `tests/support.py::inproc_pinned_cli`, `agent_workflows/runner_shared.py::start_suite_baseline` patching, `agent_workflows/runners/oc.py::observe_opencode_policy` patching, and worker-cached repository templates across `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py` while keeping all real watchdog, import-pinning, and isolated-worktree boundary tests intact, backed by post-commit `tools/mutation_probe.py` proof.
- Child `22gij-qiv38` (Order 06) prunes `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 05 merge and runs whole-Set verification (`make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` under the 30.00s core-tier budget on an unloaded `>= 12`-CPU host, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`), filing a tracked Wave 5 follow-up backlog item if `make test-all` still exceeds 120s.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff4 children

- [ ] E-01 CONFIRM 91xuc-mud68 REACHED executed
  - Depends on: none
  - Expected outcome: Child `91xuc-mud68` optimizes `agent_workflows/spec_citations.py::stale_spec_anchors`, eliminates duplicate `ipd_lint.parse` calls in `agent_workflows/open_questions.py::unified_open_questions` and `agent_workflows/ipd_lint.py::_lint_file_impl`, optimizes `tests/test_runfresh_end_to_end.py` and `tests/test_ipd_lint.py`, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 11dav-sew67 REACHED executed
  - Depends on: none
  - Expected outcome: Child `11dav-sew67` skips no-upstream `git fetch --quiet` in `agent_workflows/engine.py::run_git_diagnostics`, isolates `AW_HOME`, `AW_CONFIG_DIR`, and `XDG_CONFIG_HOME` and caches remaining uncached setups in `tests/test_installer.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 29dob-xef15 REACHED executed
  - Depends on: none
  - Expected outcome: Child `29dob-xef15` wraps `agent_workflows/artifact_adopt.py::repository_id6s` and read-only pre-journal phases in `agent_workflows/synth_finalize.py::run_finalize` with `agent_workflows/artifact_meta.py::scan_once`, caches seeded spec-run templates in `tests/test_synth_finalize.py`, proves unchanged defect detection via two post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 95wuy-qup78 REACHED executed
  - Depends on: none
  - Expected outcome: Child `95wuy-qup78` limits slow-start sleep to turn 1 and caches per-`id6` repos in `tests/test_ctrlc_prompt_injection.py`, optimizes fixture creation and polling cadence in `tests/test_runner_stop_triggers_e2e.py`, overlaps independent verification subprocesses in `tests/test_suite_slot_lock.py` while keeping all OS timer/lock margins intact, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 20zid-kur31 REACHED executed
  - Depends on: none
  - Expected outcome: Child `20zid-kur31` expands `tests/support.py::inproc_pinned_cli`, `agent_workflows/runner_shared.py::start_suite_baseline` patching, `agent_workflows/runners/oc.py::observe_opencode_policy` patching, and worker-cached repository templates across `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`, proves unchanged defect detection via three post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 22gij-qiv38 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: Child `22gij-qiv38` prunes `tests/slow_allowlist.txt` on combined HEAD to 0 non-existent entries and `0 unlisted slow tests`, verifies whole-Set `make test-all` (measuring the Wave 4 10-file `>= 0.5s` call-duration sum against `413.78s` alongside overall wall time), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, files a tracked Wave 5 backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `91xuc-mud68` | `20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md` | Fast-path `spec_citations.stale_spec_anchors`, eliminate duplicate `ipd_lint.parse` in `open_questions.unified_open_questions`, optimize `tests/test_runfresh_end_to_end.py` and `tests/test_ipd_lint.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 02 | `11dav-sew67` | `20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md` | Skip no-upstream `git fetch --quiet` in `agent_workflows/engine.py::run_git_diagnostics`, isolate `AW_HOME`/`AW_CONFIG_DIR`/`XDG_CONFIG_HOME` and cache remaining setups in `tests/test_installer.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 03 | `29dob-xef15` | `20261224-testeff4-03-29dob-xef15-optimize-repository-id6s-scan-caching-synth-finalize-read-ph.ipd.md` | Wrap `agent_workflows/artifact_adopt.py::repository_id6s` and read-only `agent_workflows/synth_finalize.py::run_finalize` phases in `agent_workflows/artifact_meta.py::scan_once`, cache seeded spec-run templates in `tests/test_synth_finalize.py`, and run two post-commit `tools/mutation_probe.py` checks. | none |
| 04 | `95wuy-qup78` | `20261224-testeff4-04-95wuy-qup78-optimize-test-ctrlc-prompt-injection-slow-start-sleep-test-r.ipd.md` | Limit slow-start sleep to turn 1 and cache per-`id6` repos in `tests/test_ctrlc_prompt_injection.py`, optimize fixture setup and polling in `tests/test_runner_stop_triggers_e2e.py`, parallelize independent slot-lock subprocesses in `tests/test_suite_slot_lock.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 05 | `20zid-kur31` | `20261224-testeff4-05-20zid-kur31-optimize-remaining-runner-suites-test-oc-runipd-test-kiro-ru.ipd.md` | Expand `tests/support.py::inproc_pinned_cli`, `agent_workflows/runner_shared.py::start_suite_baseline` and `agent_workflows/runners/oc.py::observe_opencode_policy` patching, and cached repo templates in `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py`, and run three post-commit `tools/mutation_probe.py` checks. | none |
| 06 | `22gij-qiv38` | `20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md` | Prune `tests/slow_allowlist.txt` on combined HEAD and run whole-Set `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`. | `executed:91xuc-mud68, executed:11dav-sew67, executed:29dob-xef15, executed:95wuy-qup78, executed:20zid-kur31` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 91xuc-mud68 (spec_citations, open_questions, ipd_lint, runfresh, test_ipd_lint)"] --> O6["Order 06: 22gij-qiv38 (slow_allowlist, whole-Set verify)"]
    O2["Order 02: 11dav-sew67 (engine.py, test_installer)"] --> O6
    O3["Order 03: 29dob-xef15 (artifact_adopt, synth_finalize, test_synth_finalize)"] --> O6
    O4["Order 04: 95wuy-qup78 (test_ctrlc_prompt_injection, test_runner_stop_triggers_e2e, test_suite_slot_lock)"] --> O6
    O5["Order 05: 20zid-kur31 (test_oc_runipd, test_kiro_runipd, test_production_correction_turn)"] --> O6
    O6 --> Done{"All 6 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 98dur-rev21 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/spec_citations.py::stale_spec_anchors` adds exact fast-path filtering, `agent_workflows/open_questions.py::unified_open_questions` and `agent_workflows/ipd_lint.py::_lint_file_impl` eliminate duplicate `agent_workflows/ipd_lint.py::parse` calls, `agent_workflows/ipd_lint.py::_meta_context_and_state_map` caches absolute-path lookups inside `agent_workflows/selectors.py::scan_once`, `tests/test_runfresh_end_to_end.py` and `tests/test_ipd_lint.py` achieve measurable wall-time reductions with 0 failures and preserved real-subprocess and live-corpus checks, and three post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `91xuc-mud68`.
- `agent_workflows/engine.py::run_git_diagnostics` skips upstream-less `git fetch --quiet` spawns, `tests/test_installer.py` isolates `AW_HOME`, `AW_CONFIG_DIR`, and `XDG_CONFIG_HOME` and caches remaining uncached install setups with measurable wall-time reduction and 0 failures, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `11dav-sew67`.
- `agent_workflows/artifact_adopt.py::repository_id6s` and read-only pre-journal phases in `agent_workflows/synth_finalize.py::run_finalize` reuse `agent_workflows/artifact_meta.py::scan_once`, `tests/test_synth_finalize.py` caches seeded spec-run templates with measurable wall-time reduction and 0 failures across all spec, research, fault-injection, and backend cases, and two post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `29dob-xef15`.
- `tests/test_ctrlc_prompt_injection.py` restricts the 11s slow-start delay to turn 1 and caches per-`id6` committed repos while preserving sensitivity against reverting `tests/test_ctrlc_prompt_injection.py::_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`, `tests/test_runner_stop_triggers_e2e.py` uses `tests/support.py::clone_template_git_repo` and tightened poll intervals while keeping real Portable Operating System Interface (POSIX) signals intact, `tests/test_suite_slot_lock.py` overlaps independent verification subprocesses while keeping all OS timer and lock margins intact, and three post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `95wuy-qup78`.
- `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, and `tests/test_production_correction_turn.py` expand `tests/support.py::inproc_pinned_cli`, `agent_workflows/runner_shared.py::start_suite_baseline` patching, `agent_workflows/runners/oc.py::observe_opencode_policy` patching, and worker-cached repository templates while preserving all watchdog, pinning, and worktree-isolation boundaries with measurable wall-time reductions and 0 failures, and three post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `20zid-kur31`.
- `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 non-existent node IDs and `0 unlisted slow tests`, `make test-all` confirms measurable reduction in the Wave 4 10-file `>= 0.5s` call-duration sum (against `413.78s` in `93tuh-kah85`) alongside overall wall time with 0 failures and zero deleted test functions across Wave 4's 10 target files (filing a tracked Wave 5 backlog item if wall time still exceeds 120s), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under the 30.00s core-tier budget on an unloaded `>= 12`-CPU host, and `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `22gij-qiv38`.

## Cross-IPD validation

- Orders 01 through 05 (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, and `20zid-kur31`) declare strictly disjoint `scope_paths` so all five run safely in parallel in isolated worktrees. Each child independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 06 (`22gij-qiv38`) runs. Owners: `91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`.
- Child `22gij-qiv38` validates combined HEAD after Orders 01 through 05 have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, confirming 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 4's 10 target files, and measurable reduction in the Wave 4 10-file `>= 0.5s` call-duration sum (against `413.78s` in `93tuh-kah85`) and overall wall time under `make test-all`, verifying bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` stays under 30.00s on an unloaded `>= 12`-CPU host, and confirming `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` pass cleanly. Owner: `22gij-qiv38`.

## Deferred / out of scope (with reason)

- Wave 5 speedup for any remaining slow test files outside the 10 files named in backlog `93tuh-kah85` (such as `tests/test_fixfirst_end_to_end.py` or `tests/test_production_resume_handoff.py`): evaluated conditionally by child `22gij-qiv38` (`E-03`) after measuring combined HEAD, which files a tracked Wave 5 follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
  - Carrier-Declined: conditional on child 22gij-qiv38 E-03 combined thorough-tier measurement; 22gij-qiv38 creates a tracked Wave 5 follow-up backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 5 speedup is needed.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff4` children `91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`, and `22gij-qiv38` and performs no direct code edits.
- Under-scope: none. All 10 slow test files listed in backlog `93tuh-kah85`, their underlying production bottlenecks, post-commit `tools/mutation_probe.py` killed verdicts, `tests/slow_allowlist.txt` pruning, `make test-all` verification, bare `python3 -m pytest` under 30.00s, `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `91xuc-mud68`: `tests/test_spec_citation_anchors.py`, `tests/test_checkup.py`, `tests/test_merge_gate_spec_anchors.py`, `tests/test_open_questions.py`, `tests/test_runfresh_end_to_end.py`, `tests/test_ipd_lint.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `11dav-sew67`: `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_repo_template.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `29dob-xef15`: `tests/test_synth_finalize.py`, `tests/test_artifact_adopt.py`, bare `python3 -m pytest`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `95wuy-qup78`: `tests/test_ctrlc_prompt_injection.py`, `tests/test_runner_stop_triggers_e2e.py`, `tests/test_suite_slot_lock.py`, slow-start turn-1 sensitivity check, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `20zid-kur31`: `tests/test_oc_runipd.py`, `tests/test_kiro_runipd.py`, `tests/test_production_correction_turn.py`, bare `python3 -m pytest`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `22gij-qiv38`: `tests/slow_allowlist.txt` `--collect-only` hygiene, combined `make test-all`, bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Set `testeff3` (`77meg-kiq16`, `17fej-puq13`) establish all target files, mutation-probe requirements, non-weakening rules, and Wave 5 follow-up conventions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 91xuc-mud68 --history` output confirming `91xuc-mud68` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 91xuc-mud68`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 11dav-sew67 --history` output confirming `11dav-sew67` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 11dav-sew67`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 29dob-xef15 --history` output confirming `29dob-xef15` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 29dob-xef15`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 95wuy-qup78 --history` output confirming `95wuy-qup78` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 95wuy-qup78`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 20zid-kur31 --history` output confirming `20zid-kur31` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 20zid-kur31`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 22gij-qiv38 --history` output confirming `22gij-qiv38` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 22gij-qiv38`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`, including whole-Set `make test-all` (with the Wave 4 10-file `>= 0.5s` call-duration sum against `413.78s` and overall wall time), bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 98dur-rev21 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261224-testeff4-00-98dur-rev21-coordinate-set-testeff4-wave-4-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`, and `22gij-qiv38`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 98dur-rev21 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`, and `22gij-qiv38`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `98dur-rev21` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 98dur-rev21 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

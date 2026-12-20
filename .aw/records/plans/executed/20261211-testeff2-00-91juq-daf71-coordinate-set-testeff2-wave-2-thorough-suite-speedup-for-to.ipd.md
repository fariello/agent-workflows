---
id: 91juq-daf71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91juq-daf71.jsonl; use `aw show 91juq-daf71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff2 Wave 2 thorough-suite speedup for top-10 slow test files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four child Implementation Plan Documents (IPDs) in Set `testeff2` to implement graduated backlog item `82tac-foz42` and reduce `make test-all` wall-clock time from the 464.52s to 482.07s baseline toward the 120s thorough-tier ceiling without weakening defect detection.
Child `92naf-nop94` (Order 01) adds `tests/support.py::run_installer_inproc` and opt-in `preserve_stdin` on `tests/support.py::run_cli_inproc`, and migrates `tests/test_installer.py` and `tests/test_cli.py` onto shared in-process and template helpers with post-commit `tools/mutation_probe.py` proof.
Child `88sug-qox37` (Order 02) migrates eligible command-line interface (CLI) subprocesses and git-repository setup fixtures in `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py` onto shared helpers with post-commit `tools/mutation_probe.py` proof.
Child `15but-vix35` (Order 03) switches `run_cli_inproc` imports in `tests/repo_template.py` and `tests/test_placement_switch_companion_execute.py` to `tests/support.py::run_cli_inproc`, routes `CLEAN` (`completely-clean-target`) through existing `tests/repo_template.py::copy_installed_local_only_world`, reduces per-fault-point setup commits, and migrates git-fixture setups across `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py` onto worker-cached template repositories built on `tests/support.py::clone_template_git_repo` with post-commit `tools/mutation_probe.py` proof.
Child `57nig-ven20` (Order 04) optimizes read-only live-corpus parsing overhead in `tests/test_ipd_lint.py` with post-commit `tools/mutation_probe.py` proof, prunes `tests/slow_allowlist.txt` after Orders 01 through 03 merge, and runs whole-Set verification (`make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite` coordinated with backlog `90kuc-tit99`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff2 children

- [ ] E-01 CONFIRM 92naf-nop94 REACHED executed
  - Depends on: none
  - Expected outcome: Child `92naf-nop94` adds `tests/support.py::run_installer_inproc` and opt-in `preserve_stdin` on `tests/support.py::run_cli_inproc`, migrates eligible subprocess and git/install fixtures in `tests/test_installer.py` and `tests/test_cli.py`, proves unchanged defect detection via post-commit `tools/mutation_probe.py` (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 88sug-qox37 REACHED executed
  - Depends on: none
  - Expected outcome: Child `88sug-qox37` migrates eligible CLI subprocesses and git-repository setup fixtures in `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py` while preserving process-boundary tests, proves unchanged defect detection via post-commit `tools/mutation_probe.py` (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 15but-vix35 REACHED executed
  - Depends on: none
  - Expected outcome: Child `15but-vix35` switches `run_cli_inproc` imports in `tests/repo_template.py` and `tests/test_placement_switch_companion_execute.py` to `tests/support.py::run_cli_inproc`, routes `CLEAN` through existing `tests/repo_template.py::copy_installed_local_only_world`, reduces per-fault-point setup commits, migrates git-fixture setups across `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py` onto worker-cached fixtures built on `tests/support.py::clone_template_git_repo`, proves unchanged defect detection via post-commit `tools/mutation_probe.py` (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 57nig-ven20 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child `57nig-ven20` caches read-only live-corpus reads and unpatched default parses in `tests/test_ipd_lint.py` with post-commit `tools/mutation_probe.py` proof (`baseline_failing: 0`, `verdict: "killed"`), prunes `tests/slow_allowlist.txt` to 0 stale entries and `0 unlisted slow tests`, runs whole-Set verification (`make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite`), files a Wave 3 follow-up backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `92naf-nop94` | `20261211-testeff2-01-92naf-nop94-migrate-installer-and-cli-slow-suites-onto-in-process-and-te.ipd.md` | Add `tests/support.py::run_installer_inproc` and `run_cli_inproc(preserve_stdin=...)`, migrate `tests/test_installer.py` and `tests/test_cli.py` onto shared in-process and template helpers, and prove detection via post-commit `tools/mutation_probe.py`. | none |
| 02 | `88sug-qox37` | `20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md` | Migrate eligible CLI subprocesses and git-repository setup fixtures in `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py` onto shared helpers with post-commit `tools/mutation_probe.py` proof. | none |
| 03 | `15but-vix35` | `20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md` | Switch `run_cli_inproc` imports, route `CLEAN` through `copy_installed_local_only_world`, reduce per-fault-point setup commits, and migrate git-fixture setups across `tests/repo_template.py`, `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py` onto worker-cached fixtures with post-commit `tools/mutation_probe.py` proof. | none |
| 04 | `57nig-ven20` | `20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md` | Optimize read-only live-corpus parsing in `tests/test_ipd_lint.py` with post-commit `tools/mutation_probe.py` proof, prune `tests/slow_allowlist.txt`, and execute whole-Set `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite` validation. | `executed:92naf-nop94, executed:88sug-qox37, executed:15but-vix35` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 92naf-nop94 (support.py, test_installer, test_cli)"] --> O4["Order 04: 57nig-ven20 (test_ipd_lint, slow_allowlist, whole-Set verify)"]
    O2["Order 02: 88sug-qox37 (test_oc_runipd, test_suite_cache, test_runfresh_end_to_end)"] --> O4
    O3["Order 03: 15but-vix35 (repo_template, placement_switch, fix_it_global_caps, merge_gate_spec_anchors, production_fix_it)"] --> O4
    O4 --> Done{"All 4 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 91juq-daf71 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `tests/support.py::run_installer_inproc` and opt-in `preserve_stdin` on `tests/support.py::run_cli_inproc` are implemented and tested, eligible subprocess and git/install fixtures in `tests/test_installer.py` and `tests/test_cli.py` are migrated onto shared in-process and template helpers with measurable wall-time reductions, and post-commit `tools/mutation_probe.py` reports `baseline_failing: 0` and `verdict: "killed"` for both `agent_workflows/engine.py` and `agent_workflows/cli.py`. Owner: `92naf-nop94`.
- Eligible CLI subprocesses and git-repository setup fixtures in `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py` are migrated onto `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` (retaining genuine operating system (OS) signal, reaping, `os.execv`, and mutated-`PYTHONPATH` subprocess boundary tests), and post-commit `tools/mutation_probe.py` reports `baseline_failing: 0` and `verdict: "killed"` for all three files. Owner: `88sug-qox37`.
- `tests/repo_template.py` and `tests/test_placement_switch_companion_execute.py` import `tests/support.py::run_cli_inproc` (preserving `get_template_repo`'s `"Test User"` identity for `tests/test_repo_template.py`), `_Scratch.install` routes `CLEAN` through existing `tests/repo_template.py::copy_installed_local_only_world`, per-fault-point setup commits are reduced, git-fixture setups across `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py` use worker-cached committed base fixtures built on `tests/support.py::clone_template_git_repo`, and post-commit `tools/mutation_probe.py` reports `baseline_failing: 0` and `verdict: "killed"` for all four suites. Owner: `15but-vix35`.
- Read-only live-corpus read and unpatched default parse overhead in `tests/test_ipd_lint.py` is reduced with post-commit `tools/mutation_probe.py` `baseline_failing: 0` and `verdict: "killed"` proof, `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 non-existent node IDs and `0 unlisted slow tests`, `make test-all` confirms net wall-time reduction toward the 120s ceiling with 0 failures (filing a tracked Wave 3 backlog item if wall time still exceeds 120s), and `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite` (coordinated with `90kuc-tit99`) pass cleanly. Owner: `57nig-ven20`.

## Cross-IPD validation

- Orders 01, 02, and 03 (`92naf-nop94`, `88sug-qox37`, and `15but-vix35`) declare strictly disjoint `scope_paths` so they execute safely in parallel and each independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 04 (`57nig-ven20`) runs. Owners: `92naf-nop94`, `88sug-qox37`, `15but-vix35`.
- Child `57nig-ven20` validates combined HEAD after `92naf-nop94`, `88sug-qox37`, and `15but-vix35` have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, verifying `0 unlisted slow tests` and 0 failures under `make test-all`, verifying `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite` (coordinated with `90kuc-tit99`), and recording whole-Set net wall-time reduction against the `82tac-foz42` baseline. Owner: `57nig-ven20`.

## Deferred / out of scope (with reason)

- Core-tier 30s wall-time budget gap across out-of-scope `pytest.mark.core` files: tracked in open backlog item `90kuc-tit99`.
  - Carrier: 90kuc-tit99
- Wave 3 speedup for slow test files outside the top-10 list in backlog `82tac-foz42`: evaluated conditionally by child `57nig-ven20` (`E-04`) after measuring combined HEAD, which files a tracked follow-up backlog item via `aw backlog new` if `make test-all` still exceeds 120s.
  - Carrier: 57nig-ven20

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff2` children `92naf-nop94`, `88sug-qox37`, `15but-vix35`, and `57nig-ven20` and performs no direct code edits.
- Under-scope: none. Every file in the `82tac-foz42` top-10 list (`tests/test_installer.py`, `tests/test_oc_runipd.py`, `tests/test_runfresh_end_to_end.py`, `tests/test_suite_cache.py`, `tests/test_ipd_lint.py`, `tests/test_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_placement_switch_companion_execute.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_production_fix_it.py`), plus `tools/mutation_probe.py` proof, `tests/slow_allowlist.txt` pruning, `make test-all` re-measurement, `mypy`, and `aw check`, is owned by a concrete child plan.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `92naf-nop94`: `tests/support.py::run_installer_inproc`, `tests/support.py::run_cli_inproc(preserve_stdin=...)`, `tests/test_installer.py`, `tests/test_cli.py`, two post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `88sug-qox37`: `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_runfresh_end_to_end.py`, three post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `15but-vix35`: `tests/test_repo_template.py`, `tests/test_placement_switch_companion_execute.py`, `tests/test_fix_it_global_caps.py`, `tests/test_merge_gate_spec_anchors.py`, `tests/test_production_fix_it.py`, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `57nig-ven20`: `tests/test_ipd_lint.py`, two post-commit `tools/mutation_probe.py` runs, `tests/slow_allowlist.txt` `--collect-only` hygiene, and whole-Set `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite`.

## Open questions

No open questions. Graduated backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`, `80jiy-yox90`) establish the target files, shared helpers, mutation-probe requirement, 120s measurement protocol, and coordination boundary with `90kuc-tit99`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 92naf-nop94 --history` output confirming `92naf-nop94` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 92naf-nop94`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 88sug-qox37 --history` output confirming `88sug-qox37` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 88sug-qox37`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 15but-vix35 --history` output confirming `15but-vix35` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 15but-vix35`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 57nig-ven20 --history` output confirming `57nig-ven20` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 57nig-ven20`, or the runner's automated retirement check) that `V-01` through `V-04` recorded `Result: pass`, including whole-Set `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite` evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 91juq-daf71 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261211-testeff2-00-91juq-daf71-coordinate-set-testeff2-wave-2-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `92naf-nop94`, `88sug-qox37`, `15but-vix35`, and `57nig-ven20`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 91juq-daf71 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`92naf-nop94`, `88sug-qox37`, `15but-vix35`, `57nig-ven20`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `91juq-daf71` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 91juq-daf71 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

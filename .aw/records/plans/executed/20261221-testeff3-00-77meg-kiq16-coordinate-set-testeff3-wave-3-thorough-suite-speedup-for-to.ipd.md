---
id: 77meg-kiq16
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/77meg-kiq16.jsonl; use `aw show 77meg-kiq16`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set testeff3 Wave 3 thorough-suite speedup for top-20 slow test files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate six child Implementation Plan Documents (IPDs) in plan Set `testeff3` to implement backlog item `38fax-dub38` and reduce `make test-all` wall-clock time measurably from the 485.54s to 494.31s (506.15s in executed `47fes-tid84`) baseline toward the 120s thorough-tier ceiling without weakening defect detection.
Child `45yiv-pej81` (Order 01) batches per-file `git` subprocess calls inside `agent_workflows/engine.py` during uninstall, deep cleanup, and optional staging, fixes the `AW_CONFIG_DIR` live-host isolation leak in `tests/test_cli.py`, and optimizes `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py` with post-commit `tools/mutation_probe.py` proof.
Child `48nes-neh55` (Order 02) adds the opt-in `inproc_pinned_cli` context manager in `tests/support.py`, removes unrelated `mypy` runs in `tests/test_merge_gate_spec_anchors.py`, and optimizes `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py` with post-commit `tools/mutation_probe.py` proof.
Child `30tep-pev34` (Order 03) migrates `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` onto worker-cached committed templates, `tests/support.py::run_cli_inproc`, and `tests/support.py::inproc_pinned_cli` (proposed) with post-commit `tools/mutation_probe.py` proof.
Child `88kaq-zur69` (Order 04) optimizes non-boundary setups across `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` while preserving real operating system (OS) signal, stall-watchdog, `os.execv` restart, import-pinning, and xdist worker-bound tests, with post-commit `tools/mutation_probe.py` proof.
Child `78vih-vim66` (Order 05) memoizes `agent_workflows/ipd_schema.py::e_item_density_advisory`, reduces repeated front-matter parses in `agent_workflows/ipd_lint.py::lint_text`, and safely optimizes `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py` while preserving real timer, `mypy`, and lock margins, with post-commit `tools/mutation_probe.py` proof.
Child `17fej-puq13` (Order 06) prunes `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 05 merge and runs whole-Set verification (`make test-all`, bare `python3 -m pytest` under the 30.00s budget coordinated with completed backlog `90kuc-tit99`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`), filing a tracked Wave 4 backlog item if `make test-all` still exceeds 120s.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set testeff3 children

- [ ] E-01 CONFIRM 45yiv-pej81 REACHED executed
  - Depends on: none
  - Expected outcome: Child `45yiv-pej81` batches `git` queries and removals in `agent_workflows/engine.py`, isolates `AW_CONFIG_DIR` in `tests/test_cli.py`, optimizes `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py`, proves unchanged defect detection via four post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 48nes-neh55 REACHED executed
  - Depends on: none
  - Expected outcome: Child `48nes-neh55` adds opt-in `tests/support.py::inproc_pinned_cli` (proposed) with behavioral tests, patches unrelated `check_lane_type_safety` calls in `tests/test_merge_gate_spec_anchors.py`, optimizes `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`, proves unchanged defect detection via four post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 30tep-pev34 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `30tep-pev34` migrates `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` onto worker-cached committed templates, `run_cli_inproc`, and `inproc_pinned_cli`, proves unchanged defect detection via four post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 88kaq-zur69 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `88kaq-zur69` optimizes non-boundary setups across `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` while keeping all real OS signal, stall-watchdog, `os.execv`, import-pinning, and worker-bound tests intact, proves unchanged defect detection via four post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 78vih-vim66 REACHED executed
  - Depends on: none
  - Expected outcome: Child `78vih-vim66` memoizes `agent_workflows/ipd_schema.py::e_item_density_advisory`, reduces redundant front-matter parsing in `agent_workflows/ipd_lint.py::lint_text`, safely optimizes `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py` while preserving real OS timer and lock margins, proves unchanged defect detection via four post-commit `tools/mutation_probe.py` runs (`baseline_failing: 0`, `verdict: "killed"`), and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 17fej-puq13 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: Child `17fej-puq13` prunes `tests/slow_allowlist.txt` on combined HEAD to 0 non-existent entries and `0 unlisted slow tests`, verifies whole-Set `make test-all`, bare `python3 -m pytest` (`< 30.00s` budget coordinated with completed `90kuc-tit99`), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, files a tracked Wave 4 backlog item if `make test-all` still exceeds 120s, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `45yiv-pej81` | `20261221-testeff3-01-45yiv-pej81-batch-engine-py-uninstall-git-operations-and-optimize-instal.ipd.md` | Batch `git` operations in `agent_workflows/engine.py`, isolate `AW_CONFIG_DIR` in `tests/test_cli.py`, optimize `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py`, and run four post-commit `tools/mutation_probe.py` checks. | none |
| 02 | `48nes-neh55` | `20261221-testeff3-02-48nes-neh55-add-opt-in-inproc-pinned-cli-seam-and-optimize-fix-it-merge.ipd.md` | Add opt-in `tests/support.py::inproc_pinned_cli` (proposed), patch unrelated `mypy` in `tests/test_merge_gate_spec_anchors.py`, optimize `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`, and run four post-commit `tools/mutation_probe.py` checks. | none |
| 03 | `30tep-pev34` | `20261221-testeff3-03-30tep-pev34-optimize-runs-answer-backlog-production-spec-production-and.ipd.md` | Migrate `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` onto cached templates, `run_cli_inproc`, and `inproc_pinned_cli`, and run four post-commit `tools/mutation_probe.py` checks. | `executed:48nes-neh55` |
| 04 | `88kaq-zur69` | `20261221-testeff3-04-88kaq-zur69-optimize-oc-runipd-suite-cache-runagy-shim-and-runfresh-end.ipd.md` | Optimize non-boundary setups across `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` while keeping real subprocess/OS boundaries intact, and run four post-commit `tools/mutation_probe.py` checks. | `executed:48nes-neh55` |
| 05 | `78vih-vim66` | `20261221-testeff3-05-78vih-vim66-optimize-ipd-lint-density-and-front-matter-overhead-and-rema.ipd.md` | Memoize `ipd_schema.e_item_density_advisory`, reduce redundant `ipd_lint.lint_text` front-matter parses, safely optimize `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py`, and run four post-commit `tools/mutation_probe.py` checks. | none |
| 06 | `17fej-puq13` | `20261221-testeff3-06-17fej-puq13-prune-slow-allowlist-and-run-whole-set-wave-3-verification-f.ipd.md` | Prune `tests/slow_allowlist.txt` on combined HEAD and run whole-Set `make test-all`, bare `python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. | `executed:45yiv-pej81, executed:48nes-neh55, executed:30tep-pev34, executed:88kaq-zur69, executed:78vih-vim66` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 45yiv-pej81 (engine.py, installer, cli, placement_switch)"] --> O6["Order 06: 17fej-puq13 (slow_allowlist, whole-Set verify)"]
    O2["Order 02: 48nes-neh55 (support.py, fix_it, merge_gate, lane_detection)"] --> O3["Order 03: 30tep-pev34 (runs_answer, backlog/spec production, correction_turn)"]
    O2 --> O4["Order 04: 88kaq-zur69 (oc_runipd, suite_cache, runagy_shim, runfresh)"]
    O2 --> O6
    O3 --> O6
    O4 --> O6
    O5["Order 05: 78vih-vim66 (ipd_schema, ipd_lint, typecheck, hang_guard, slot_lock)"] --> O6
    O6 --> Done{"All 6 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 77meg-kiq16 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/engine.py` batches `git` tracked-file, status, removal, and optional-add calls, `tests/test_cli.py::CliTestBase` isolates `AW_CONFIG_DIR`, `tests/test_installer.py`, `tests/test_placement_switch_execute.py`, and `tests/test_placement_switch_companion_execute.py` achieve measurable wall-time reductions with 0 failures, and four post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `45yiv-pej81`.
- Opt-in `tests/support.py::inproc_pinned_cli` (proposed) is implemented and behaviorally tested, unrelated `mypy` runs in `tests/test_merge_gate_spec_anchors.py` are eliminated, `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py` achieve measurable wall-time reductions with 0 failures, and four post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `48nes-neh55`.
- `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, and `tests/test_production_correction_turn.py` are migrated onto worker-cached committed templates, `run_cli_inproc`, and `inproc_pinned_cli` with measurable wall-time reductions and 0 failures, and four post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `30tep-pev34`.
- `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, and `tests/test_runfresh_end_to_end.py` reduce non-boundary overhead while preserving real OS signal, stall-watchdog, `os.execv`, import-pinning, and worker-bound tests with 0 failures, and four post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `88kaq-zur69`.
- `agent_workflows/ipd_schema.py::e_item_density_advisory` is memoized, `agent_workflows/ipd_lint.py::lint_text` avoids redundant front-matter re-reads, `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py` pass with 0 failures and preserved OS timer/lock margins, and four post-commit `tools/mutation_probe.py` runs report `baseline_failing: 0` and `verdict: "killed"`. Owner: `78vih-vim66`.
- `tests/slow_allowlist.txt` is pruned on combined HEAD to 0 non-existent node IDs and `0 unlisted slow tests`, `make test-all` confirms measurable thorough-tier wall-time reduction with 0 failures and zero deleted tests (filing a tracked Wave 4 backlog item if wall time still exceeds 120s), bare `python3 -m pytest` stays under the 30.00s budget (coordinating with completed backlog `90kuc-tit99`), and `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` pass cleanly. Owner: `17fej-puq13`.

## Cross-IPD validation

- Orders 01, 02, and 05 (`45yiv-pej81`, `48nes-neh55`, and `78vih-vim66`) declare strictly disjoint `scope_paths` so they run safely in parallel; Orders 03 and 04 (`30tep-pev34` and `88kaq-zur69`) declare strictly disjoint `scope_paths` and depend only on `executed:48nes-neh55` so they run safely in parallel once `tests/support.py::inproc_pinned_cli` (proposed) lands. Each child independently proves unchanged defect detection via post-commit `tools/mutation_probe.py` before Order 06 (`17fej-puq13`) runs. Owners: `45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, `78vih-vim66`.
- Child `17fej-puq13` validates combined HEAD after Orders 01 through 05 have all merged: pruning `tests/slow_allowlist.txt` across the combined suite, confirming 0 failures, `0 unlisted slow tests`, zero deleted tests, and measurable wall-time reduction under `make test-all`, verifying bare `python3 -m pytest` stays under 30.00s (preserving completed `90kuc-tit99`), and confirming `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` pass cleanly. Owner: `17fej-puq13`.

## Deferred / out of scope (with reason)

- Wave 4 speedup for any remaining slow test files outside the 20 files named in backlog `38fax-dub38`: evaluated conditionally by child `17fej-puq13` (`E-03`) after measuring combined HEAD, which files a tracked follow-up backlog item via `aw backlog new` if `make test-all` still exceeds 120s.
  - Carrier: 93tuh-kah85

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `testeff3` children `45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, `78vih-vim66`, and `17fej-puq13` and performs no direct code edits.
- Under-scope: none. All 20 test files listed in backlog `38fax-dub38` (top-10 remaining files #1 through #10 and next-10 files #11 through #20), plus post-commit `tools/mutation_probe.py` killed verdicts, `tests/slow_allowlist.txt` pruning, `make test-all` verification, core-tier coordination with completed `90kuc-tit99`, `mypy`, and `aw check`, are owned by concrete child plans in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `45yiv-pej81`: `tests/test_installer.py`, `tests/test_cli.py`, `tests/test_placement_switch_execute.py`, `tests/test_placement_switch_companion_execute.py`, `tests/test_repo_template.py`, uninstall `git` subprocess count check, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `48nes-neh55`: `tests/support.py::inproc_pinned_cli` (proposed) behavioral tests, `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, `tests/test_lane_rule_break_detection.py`, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `30tep-pev34`: `tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, `tests/test_production_correction_turn.py`, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `88kaq-zur69`: `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_runfresh_end_to_end.py`, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `78vih-vim66`: `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, `tests/test_suite_slot_lock.py`, four post-commit `tools/mutation_probe.py` runs, and `python3 -m mypy agent_workflows`.
- Child `17fej-puq13`: `tests/slow_allowlist.txt` `--collect-only` hygiene and whole-Set `make test-all`, bare `python3 -m pytest` (`< 30.00s` core-tier budget coordinated with `90kuc-tit99`), `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Backlog `38fax-dub38`, completed backlog `90kuc-tit99` (Set `corebudget` `71dum-mag86`), and executed Set `testeff2` (`91juq-daf71`) establish all target files, mutation-probe requirements, non-weakening rules, and follow-up filing conventions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 45yiv-pej81 --history` output confirming `45yiv-pej81` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 45yiv-pej81`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 48nes-neh55 --history` output confirming `48nes-neh55` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 48nes-neh55`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 30tep-pev34 --history` output confirming `30tep-pev34` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 30tep-pev34`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 88kaq-zur69 --history` output confirming `88kaq-zur69` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 88kaq-zur69`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 78vih-vim66 --history` output confirming `78vih-vim66` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 78vih-vim66`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 17fej-puq13 --history` output confirming `17fej-puq13` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 17fej-puq13`, or the runner's automated retirement check) that `V-01` through `V-03` recorded `Result: pass`, including whole-Set `make test-all`, bare `python3 -m pytest`, `aw suite`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 77meg-kiq16 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261221-testeff3-00-77meg-kiq16-coordinate-set-testeff3-wave-3-thorough-suite-speedup-for-to.ipd.md`, and all implementation work is performed by children `45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, `78vih-vim66`, and `17fej-puq13`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 77meg-kiq16 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, `78vih-vim66`, and `17fej-puq13`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `77meg-kiq16` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 77meg-kiq16 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

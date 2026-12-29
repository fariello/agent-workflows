---
id: 85jef-wuq17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/85jef-wuq17.jsonl; use `aw show 85jef-wuq17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce 34yef-mak44 R-10 scope set refusal, harden executed_transition_gate per R-09, and update gate tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enforce approved specification `34yef-mak44` requirements `34yef-mak44 R-10` and `34yef-mak44 R-09` for backlog item `43qug-wox10` (split from superseded plan `34piy-cog36`): refuse new writer `op: set` and `op: unset` appends of `scope_result`, `out_of_scope_paths`, and `widened_paths` in `agent_workflows/artifact_meta.py::validate_new_events` while keeping `agent_workflows/artifact_meta.py::replay` backward-compatible with historical `45xew-rij49`-era logs; harden `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` so staged `transition` to `executed` appends are accepted only with `op: finalize` or orchestrator rollup retirement; migrate the five existing scope-field and gate test modules to `op: finalize`; and add `34yef-mak44 R-09` terminal-log tests in `tests/test_meta_log_append_gate.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Writer R-10 refusal, R-09 gate hardening, and scope/gate test updates

- [ ] E-01 Enforce `34yef-mak44 R-10` writer refusal of new `op: set` and `op: unset` writes to `scope_result`, `out_of_scope_paths`, and `widened_paths` in `agent_workflows/artifact_meta.py::validate_new_events` (and align or remove dead helper `agent_workflows/artifact_meta.py::_check_owned_fields`), preserving historical `agent_workflows/artifact_meta.py::replay` acceptance.
  - Depends on: none
  - Expected outcome: When `migration_import` is `False`, `agent_workflows/artifact_meta.py::validate_new_events` raises `ValueError` referencing `op: finalize` for any `op: set` or `op: unset` touching `scope_result`, `out_of_scope_paths`, or `widened_paths`, even when paired with a `transition` to `executed`. When `migration_import` is `True`, `validate_new_events` continues accepting migration imports. `agent_workflows/artifact_meta.py::replay` continues accepting pre-`34yef-mak44` `checkpoint` and `45xew-rij49`-era `op: set` scope appends (`34yef-mak44 R-10`) without enabling strict bare `transition -> executed` refusal yet (owned by child `87mof-biw64`).
  - Execution state: pending

- [ ] E-02 Harden `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` per `34yef-mak44 R-09` and `34yef-mak44 OQ-29`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` removes the temporary `45xew-rij49` `_SCOPE_FIELDS` `op: set` acceptance branch (and unused `_SCOPE_FIELDS` constant) and accepts a staged `transition` to `executed` only when (a) the same `append` group contains `op: finalize`, or (b) `artifact_meta.is_orchestrator_fields(staged.state.fields)` is `True` (covering both `plan_role == "orchestrator"` and absent `plan_role` with `order == 0`) and `trans.get("path")` is a non-empty string with no `op: finalize`. All other staged `transition` to `executed` appends (including non-orchestrator `transition` carrying `path`, orchestrator `transition` carrying neither `op: finalize` nor non-empty `path`, and `op: set` scope appends without `op: finalize`) return `(False, detail)` naming the missing `op: finalize` or non-orchestrator status. Update the module docstring of `agent_workflows/hooks/executed_transition_gate.py` so the log-format branch description matches this rule.
  - Execution state: pending

- [ ] E-03 Migrate `tests/test_writers_scope_fields.py` to use `op: finalize` for new appends while preserving `34yef-mak44 R-10` historical `replay()` coverage and adding `34yef-mak44 R-10` writer-refusal assertions.
  - Depends on: E-01
  - Expected outcome: New-append tests in `tests/test_writers_scope_fields.py` (including `test_append_read_and_scope_exceptions_store_repo_relative_paths`, `test_symlink_root_separation_between_records_root_and_repo_root`, `test_reason_newlines_allowed_and_log_writer_threads_repo_root`, `test_nongit_layout_resolves_repo_root_without_collapse_or_climb`, and `test_owned_scope_field_and_enum_refusals_on_log`) append `op: finalize` instead of `op: set` of scope fields; historical `replay()` tests retain explicit coverage of pre-`34yef-mak44` `op: set` scope logs (`34yef-mak44 R-10`); and new assertions prove `meta.append` and `meta.validate_new_events` (with `migration_import=False`) raise `ValueError` referencing `op: finalize` on any new `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` (including inside a `transition` to `executed` append) while leaving on-disk logs unchanged.
  - Execution state: pending

- [ ] E-04 Migrate `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, and `tests/test_writers_create_summary.py` to `op: finalize` and add full `34yef-mak44 R-09` gate tests in `tests/test_cutover_log_gates.py`.
  - Depends on: E-02
  - Expected outcome: (1) `tests/test_cutover_log_gates.py::_finalize_payloads` emits `op: finalize`, `tests/test_cutover_log_gates.py::test_executed_rollup_retirement_append_on_log_format_is_accepted` uses an orchestrator plan fixture (covering both `plan_role: "orchestrator"` and absent `plan_role` with `order: 0`), and new gate tests prove `executed_transition_gate.check` accepts `op: finalize` (child and orchestrator) and orchestrator rollup retirement with non-empty `path`, while refusing child `transition -> executed` carrying `path`, orchestrator `transition -> executed` with neither `op: finalize` nor non-empty `path`, and staged `op: set` scope appends without `op: finalize`. (2) `tests/test_companion_doctor_and_carriers.py::TestCompanionHooksStagedGatesAndRunDiscovery.test_executed_transition_gate_companion_raw_finalize_marker_and_target_isolation` simulates the raw log flip by appending a raw JSON Lines (JSONL) event directly to `records/meta/log001.jsonl` (so future Order 07 writer refusal cannot preempt the gate check) and uses `op: finalize` for the accepted finalize append. (3) `tests/test_readers_read_at_gates.py` migrates all three `transition -> executed` append sites (`test_check_engine_lane_carrier_is_executed_plan_and_spec`, `test_hook_ipd_executed_gate_cli_accepts_journal_and_followup_edit`, and `test_read_at_merge_stages_and_predicted_tree`) to include `op: finalize`. (4) `tests/test_writers_create_summary.py::test_describe_log_format_post_cutover_set_and_clear` replaces `op: set` of `scope_result` with `op: finalize`.
  - Execution state: pending

- [ ] E-05 Add `34yef-mak44 R-09` terminal-log tests for `op: finalize` and `turn` in `tests/test_meta_log_append_gate.py`.
  - Depends on: E-02
  - Expected outcome: New tests in `tests/test_meta_log_append_gate.py` prove that `agent_workflows/hooks/meta_log_append_gate.py::check` (1) refuses staging `op: finalize` on an already-terminal `executed` plan log without `allow-terminal-reopen`, (2) accepts a plan reopened via `allow-terminal-reopen` that subsequently appends a new `transition -> executed` paired with `op: finalize`, and (3) keeps `"turn"` in `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` ready for sibling specification `11dih-koc76`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::validate_new_events` is the live writer-side validation entry point invoked by `agent_workflows/artifact_meta.py::append`; `agent_workflows/artifact_meta.py::_check_owned_fields` has zero callers in `agent_workflows/` or `tests/`.
- `agent_workflows/artifact_meta.py::is_orchestrator_fields` already implements the `34yef-mak44 OQ-29` orchestrator rule (`plan_role == "orchestrator"`, or absent/empty `plan_role` with `order` equal to `0`, `"0"`, or `"00"`, rejecting booleans).
- `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` inspects only newly appended staged events (`seq > head_seq`), so removing `_SCOPE_FIELDS` acceptance gates only new staged commits and never rejects already-committed historical `45xew-rij49` logs.
- `tests/test_cutover_log_gates.py::test_executed_rollup_retirement_append_on_log_format_is_accepted` currently builds a child log (`order: 1`, absent `plan_role`) via `_approved_log("cd12ae")` and passes `_rollup_payloads`, which only passed before `is_orchestrator_fields` hardening.
- `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` already equals `frozenset(("note", "review", "review_rebind", "turn"))`, and `agent_workflows/hooks/meta_log_append_gate.py::_terminal_append_refusal` already refuses any other op (including `finalize`) on a terminal `ipd` log unless preceded by an `allow-terminal-reopen` transition.

## Findings

- In `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict`, the branch `if trans.get("path"): return True, "orchestrator rollup-retirement append"` accepted non-orchestrator plans carrying `path`; gating that branch with `artifact_meta.is_orchestrator_fields(staged.state.fields)` and checking `isinstance(trans.get("path"), str) and bool(trans.get("path").strip())` closes that bypass per `34yef-mak44 R-09`.
- `tests/test_companion_doctor_and_carriers.py::TestCompanionHooksStagedGatesAndRunDiscovery.test_executed_transition_gate_companion_raw_finalize_marker_and_target_isolation` currently calls `artifact_meta.append` with a bare `transition -> executed` to stage a raw log flip, and `tests/test_readers_read_at_gates.py` has two bare `transition -> executed` `append` calls alongside its `op: set` scope test. Migrating all of those sites in `E-04` keeps these files clean when child `87mof-biw64` enables strict `34yef-mak44 R-01` bare-transition refusal.

## Proposed changes (ordered, validatable)

### Writer R-10 and staged `executed_transition_gate` R-09 decision flow

```mermaid
flowchart TD
    W["New append reaches validate_new_events"] --> M{"migration_import is True?"}
    M -->|"Yes"| WOk["Allow historical import"]
    M -->|"No"| WS{"op is set or unset touching scope_result, out_of_scope_paths, or widened_paths?"}
    WS -->|"Yes"| WRef["Raise ValueError naming op: finalize (34yef-mak44 R-10)"]
    WS -->|"No"| WPass["Continue writer validation"]

    G["Staged meta/<id>.jsonl appends transition to executed (seq > head_seq)"] --> GF{"Same append contains op: finalize?"}
    GF -->|"Yes"| GA1["ACCEPT: finalize append (child or orchestrator)"]
    GF -->|"No"| GO{"is_orchestrator_fields(staged.state.fields)?"}
    GO -->|"No"| GR1["REFUSE: non-orchestrator transition to executed requires op: finalize"]
    GO -->|"Yes"| GP{"Transition carries non-empty string path?"}
    GP -->|"Yes"| GA2["ACCEPT: orchestrator rollup-retirement append"]
    GP -->|"No"| GR2["REFUSE: orchestrator transition missing op: finalize and rollup path"]
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py`:** In `validate_new_events`, when `not migration_import`, raise `ValueError` referencing `op: finalize` if any event has `op == "set"` with `fields` containing `scope_result`, `out_of_scope_paths`, or `widened_paths`, or `op == "unset"` with `fields` containing any of those three keys (run this check before generic field-value checks, preserving `validate_event` enum checks when `validate_event` runs first or keeping invalid enum refusal intact as tested). Align or remove unused `_check_owned_fields`. Keep `replay()` accepting historical `45xew-rij49` `op: set` scope appends (`34yef-mak44 R-10`).
2. **`agent_workflows/hooks/executed_transition_gate.py`:** In `_log_executed_append_verdict`, remove `_SCOPE_FIELDS` acceptance; accept `op: finalize` in the same append, or accept non-empty string `trans.get("path")` only when `_meta.is_orchestrator_fields(staged.state.fields)` is `True`; refuse all other `transition -> executed` appends with a clear detail string. Update the module docstring log-format branch description.
3. **`tests/test_writers_scope_fields.py`:** Migrate new-append tests to `op: finalize`, retain historical `45xew-rij49` `replay()` tests, and add `34yef-mak44 R-10` writer-refusal tests for `op: set` and `op: unset` of all three scope fields (both standalone and paired with `transition -> executed`, verifying unchanged log bytes).
4. **`tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`:** Migrate all scope-field `op: set` and bare `transition -> executed` appends to `op: finalize` (and raw JSONL write for the raw-flip gate test in `test_companion_doctor_and_carriers.py`), and add full `34yef-mak44 R-09` accept/refuse tests in `tests/test_cutover_log_gates.py`.
5. **`tests/test_meta_log_append_gate.py`:** Add `34yef-mak44 R-09` tests proving `op: finalize` is refused on a terminal log without reopen, accepted after `allow-terminal-reopen` + new `transition -> executed` + `op: finalize`, and that `"turn"` stays allowed in `_TERMINAL_FREE_OPS`.

## Deferred / out of scope (with reason)

- Strict `34yef-mak44 R-01` writer and replay refusal of bare non-orchestrator `transition -> executed` appends without `op: finalize`: enabled after all 29 bare-transition test modules migrate in Orders 02 through 06.
  - Carrier: 87mof-biw64
- Documentation updates for `op: finalize` and `executed_transition_gate` (`34yef-mak44 R-11`, `34yef-mak44 AC-10`): owned by Set `execrecord` child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. All 8 `scope_paths` implement `34yef-mak44 R-10` writer refusal, `34yef-mak44 R-09` gate hardening, and their directly affected tests.
- Under-scope: none. Remaining 29 bare `transition -> executed` test files and final `34yef-mak44 R-01` refusal activation are owned by sibling plans `52kot-tuz32`, `95gab-vaf95`, `73niz-jaf40`, `39beb-jaq80`, `45yow-cim13`, and `87mof-biw64`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py tests/test_artifact_meta_finalize.py`
- Routine core suite: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` (`R-09`, `R-10`, `AC-01`, `AC-08`) governs this plan; no spec edit is needed.
- Documentation updates for `executed_transition_gate` (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29) authorized this 7-child split under Set `execenforce`, and specification `34yef-mak44` is `approved`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py` and `python3 -m mypy agent_workflows/artifact_meta.py` outputs showing 0 failures and proving (`34yef-mak44 AC-08`) `validate_new_events` and `append` refuse new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` while `replay()` still accepts pre-`34yef-mak44` historical logs.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py` and `python3 -m mypy agent_workflows/hooks/executed_transition_gate.py` outputs showing 0 failures and proving (`34yef-mak44 AC-01`) `executed_transition_gate` accepts `op: finalize` and orchestrator rollup retirement with non-empty `path` only, and refuses child `path`-only transitions, missing-path orchestrator transitions, and staged `op: set` scope appends.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py` output showing 0 failures and covering both `op: finalize` appends, historical `replay()` preservation, and `34yef-mak44 R-10` writer refusals (`34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py` output showing 0 failures across all four migrated test modules (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py`, bare `python3 -m pytest`, `aw check --agent`, and `aw check meta --agent` outputs all passing with 0 errors (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 85jef-wuq17 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/executed_transition_gate.py`, `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, and `tests/test_meta_log_append_gate.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 85jef-wuq17 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 85jef-wuq17 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

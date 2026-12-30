---
id: 85jef-wuq17
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/85jef-wuq17.jsonl; use `aw show 85jef-wuq17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce 34yef-mak44 R-10 scope set refusal, harden executed_transition_gate per R-09, and update gate tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enforce approved execution-record specification `34yef-mak44` requirements `34yef-mak44 R-10` and `34yef-mak44 R-09` for backlog item `43qug-wox10` (split from superseded plan `34piy-cog36`). Specifically, this plan delivers four coordinated changes:

1. Refuse new writer `op: set` and `op: unset` appends of `scope_result`, `out_of_scope_paths`, and `widened_paths` in `agent_workflows/artifact_meta.py::validate_new_events` while keeping `agent_workflows/artifact_meta.py::replay` backward-compatible with historical metadata-store (`45xew-rij49`) logs.
2. Harden `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` and `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions` so staged `transition` to `executed` appends are accepted only with `op: finalize` or orchestrator rollup retirement (without scope-field `op: set`/`unset` writes) and corrupt staged plan logs fail closed.
3. Migrate the five existing scope-field and gate test modules to `op: finalize` (preserving historical `replay()` coverage).
4. Add `34yef-mak44 R-09` terminal-log tests in `tests/test_meta_log_append_gate.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Writer R-10 refusal, R-09 gate hardening, and scope/gate test updates

- [x] E-01 Enforce `34yef-mak44 R-10` writer refusal of new `op: set` and `op: unset` writes to `scope_result`, `out_of_scope_paths`, and `widened_paths` in `agent_workflows/artifact_meta.py::validate_new_events` and align legacy helper `agent_workflows/artifact_meta.py::_check_owned_fields`, while preserving historical `agent_workflows/artifact_meta.py::replay` acceptance.
  - Depends on: none
  - Expected outcome: When `migration_import` is `False`, `agent_workflows/artifact_meta.py::validate_new_events` runs after `agent_workflows/artifact_meta.py::validate_event` (preserving invalid `scope_result` enum refusals) and raises `ValueError` referencing `op: finalize` for any `op: set` (dict `fields`) or `op: unset` (list `fields`) touching `scope_result`, `out_of_scope_paths`, or `widened_paths`, even when paired with a `transition` to `executed`. When `migration_import` is `True`, `validate_new_events` continues accepting migration imports. Legacy helper `agent_workflows/artifact_meta.py::_check_owned_fields` remains in place (preserving existing citations) and is aligned to refuse `op: set` and `op: unset` of those three scope fields referencing `op: finalize`. `agent_workflows/artifact_meta.py::replay` continues accepting pre-`34yef-mak44` `checkpoint` and `45xew-rij49`-era `op: set` scope appends (`34yef-mak44 R-10`) without enabling strict bare `transition -> executed` refusal yet (owned by Order 07 child `87mof-biw64`).
  - Execution state: performed

- [x] E-02 Harden `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` and `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions` per `34yef-mak44 R-09` and `34yef-mak44 OQ-29`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` removes the temporary `45xew-rij49` `_SCOPE_FIELDS` acceptance branch and inspects every staged `append` group carrying a `transition` to `executed` (failing closed if any such group is invalid, rather than returning early on the first valid group). It refuses any staged `transition` to `executed` group that includes `op: set` or `op: unset` of `_SCOPE_FIELDS` (`scope_result`, `out_of_scope_paths`, or `widened_paths`) without `op: finalize`, even on an orchestrator carrying `path`. It accepts a staged `transition` to `executed` group only when (a) the same `append` group contains `op: finalize` (and no scope-field `op: set`/`unset`), or (b) `agent_workflows/artifact_meta.py::is_orchestrator_fields(staged.state.fields)` is `True` (covering both `plan_role == "orchestrator"` and absent `plan_role` with `order == 0`), `trans.get("path")` is a non-empty trimmed string (`isinstance(path, str) and bool(path.strip())`), and the group contains neither `op: finalize` nor scope-field `op: set`/`unset`. All other staged `transition` to `executed` appends (including non-orchestrator `transition` carrying `path`, orchestrator `transition` carrying neither `op: finalize` nor non-empty `path`, and `op: set`/`unset` scope appends without `op: finalize`) return `(False, detail)` naming the missing `op: finalize` or non-orchestrator status. In `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions`, when a staged `meta/<id6>.jsonl` log fails replay (`staged.kind == "corrupt"`) for a plan whose `HEAD` log is type `ipd`, emit `(rel, stem, "log transitions to executed")` instead of skipping it so `_log_executed_append_verdict` fails closed (preventing a silent bypass once Order 07 `87mof-biw64` refuses bare `transition -> executed` in `replay()`). Update the module docstring of `agent_workflows/hooks/executed_transition_gate.py` so the log-format branch description matches this rule.
  - Execution state: performed

- [x] E-03 Migrate all new-append and `validate_new_events` tests in `tests/test_writers_scope_fields.py` to `op: finalize`, preserve `34yef-mak44 R-10` historical `replay()` coverage, and add `34yef-mak44 R-10` writer-refusal assertions.
  - Depends on: E-01
  - Expected outcome: All new-append and `validate_new_events` tests in `tests/test_writers_scope_fields.py` are migrated to `op: finalize`: (1) `tests/test_writers_scope_fields.py::test_append_read_and_scope_exceptions_store_repo_relative_paths`, `tests/test_writers_scope_fields.py::test_symlink_root_separation_between_records_root_and_repo_root`, `tests/test_writers_scope_fields.py::test_scope_field_input_safety_refusals`, `tests/test_writers_scope_fields.py::test_reason_newlines_allowed_and_log_writer_threads_repo_root`, `tests/test_writers_scope_fields.py::test_nongit_layout_resolves_repo_root_without_collapse_or_climb`, and `tests/test_writers_scope_fields.py::test_owned_scope_field_and_enum_refusals_on_log` append or validate `op: finalize` (paired with a `transition` to `executed` in the same `append` group as required by `agent_workflows/artifact_meta.py::_validate_finalize_append_group`, and using `{"path": ..., "reason": ...}` dicts for `out_of_scope_paths` and `widened_paths` per `agent_workflows/artifact_meta.py::_validate_finalize_event` so `test_scope_field_input_safety_refusals` continues exercising real path, newline, leak-sanitizer, and shape refusals instead of tripping the `R-10` `op: set` refusal). (2) `tests/test_writers_scope_fields.py::_replay_scope_payload_on_log` (called by `exceeded`, `widened`, `within`, and `tests/test_writers_scope_fields.py::test_phase_b_retire_orchestrator_rollup_and_log_replay`) writes historical `45xew-rij49`-era JSON Lines (JSONL) logs directly on disk and verifies `meta.read()` / `meta.replay()` and `scope_exceptions` projection without calling `meta.append` (preserving `34yef-mak44 R-10` historical replay coverage, and seeding `plan_role: "orchestrator"` with `order: 0` when `scope_fields is None` so Order 07 `87mof-biw64` stays green). (3) `test_owned_scope_field_and_enum_refusals_on_log` updates its writer-refusal assertions to prove `meta.append` and `meta.validate_new_events` (with `migration_import=False`) raise `ValueError` referencing `op: finalize` on any new `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` (both standalone and paired with `transition` to `executed`) while leaving on-disk logs unchanged, and preserves invalid `scope_result` enum refusal checks on `validate_event`, `validate_new_events`, and `append`.
  - Execution state: performed

- [x] E-04 Migrate `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, and `tests/test_writers_create_summary.py` to `op: finalize` and add full `34yef-mak44 R-09` gate tests in `tests/test_cutover_log_gates.py`.
  - Depends on: E-02
  - Expected outcome: All four test modules are migrated and cover `34yef-mak44 R-09`: (1) In `tests/test_cutover_log_gates.py`, `tests/test_cutover_log_gates.py::_finalize_payloads` emits `op: finalize`; `tests/test_cutover_log_gates.py::test_executed_rollup_retirement_append_on_log_format_is_accepted` uses orchestrator plan fixtures (covering both `plan_role: "orchestrator"` and absent `plan_role` with `order: 0`); and new gate tests prove `agent_workflows/hooks/executed_transition_gate.py::check` accepts `op: finalize` (child and orchestrator) and orchestrator rollup retirement with non-empty `path`, while refusing child `transition -> executed` carrying `path`, orchestrator `transition -> executed` with neither `op: finalize` nor non-empty `path`, staged `op: set` scope appends without `op: finalize` (for both child and orchestrator carrying `path`), and corrupt staged log-only `ipd` logs. (2) In `tests/test_companion_doctor_and_carriers.py::TestCompanionHooksStagedGatesAndRunDiscovery.test_executed_transition_gate_companion_raw_finalize_marker_and_target_isolation`, simulate the raw log flip by appending a raw JSONL event directly to `records/meta/log001.jsonl` (so future Order 07 writer refusal cannot preempt the gate check) and use `op: finalize` for the accepted finalize append. (3) In `tests/test_readers_read_at_gates.py`, migrate all three `transition -> executed` append sites (`tests/test_readers_read_at_gates.py::test_check_engine_lane_carrier_is_executed_plan_and_spec`, `tests/test_readers_read_at_gates.py::test_hook_ipd_executed_gate_cli_accepts_journal_and_followup_edit`, and `tests/test_readers_read_at_gates.py::test_read_at_merge_stages_and_predicted_tree`) to include `op: finalize`; in `test_read_at_merge_stages_and_predicted_tree`, omit `"path"` on the `transition` event so `mg0001` stays in `plans/pending/` and preserves the 3-way merge conflict on both log and mirror. (4) In `tests/test_writers_create_summary.py::test_describe_log_format_post_cutover_set_and_clear`, replace `op: set` of `scope_result` with `op: finalize`.
  - Execution state: performed

- [x] E-05 Add `34yef-mak44 R-09` terminal-log tests for `op: finalize` and `turn` in `tests/test_meta_log_append_gate.py`.
  - Depends on: E-02
  - Expected outcome: New behavioral tests in `tests/test_meta_log_append_gate.py` prove that: (1) `agent_workflows/hooks/meta_log_append_gate.py::check` refuses staging `op: finalize` on an already-terminal `executed` plan log without `allow-terminal-reopen` (covering both standalone `op: finalize` and `executed -> executed` paired with `op: finalize`), (2) `agent_workflows/hooks/meta_log_append_gate.py::check` accepts a plan reopened via `allow-terminal-reopen` that subsequently appends a new `transition -> executed` paired with `op: finalize`, and (3) `agent_workflows/hooks/meta_log_append_gate.py::_terminal_append_refusal` returns `None` for a `turn` event on a terminal `executed` plan log (verifying `turn` stays permitted in `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` ready for tracked-turn sibling specification `11dih-koc76`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::validate_new_events` is the live writer-side validation entry point invoked by `agent_workflows/artifact_meta.py::append`; `agent_workflows/artifact_meta.py::_check_owned_fields` has zero callers in `agent_workflows/` or `tests/` and is cited in prior review records, so aligning it in place avoids citation breakage while eliminating policy divergence.
- `agent_workflows/artifact_meta.py::validate_new_events` runs `agent_workflows/artifact_meta.py::_validate_finalize_append_group` at the end of every call (requiring `op: finalize` to be paired with a `transition` to `executed` in the same `append` group), and `agent_workflows/artifact_meta.py::_validate_finalize_event` requires `{"path": ..., "reason": ...}` dicts (never bare strings) in `out_of_scope_paths` and `widened_paths`.
- `agent_workflows/artifact_meta.py::is_orchestrator_fields` already implements the `34yef-mak44 OQ-29` orchestrator rule (`plan_role == "orchestrator"`, or absent/empty `plan_role` with `order` equal to `0`, `"0"`, or `"00"`, rejecting booleans).
- `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` inspects only newly appended staged events (`seq > head_seq`), so removing `_SCOPE_FIELDS` acceptance gates only new staged commits and never rejects already-committed historical `45xew-rij49` logs.
- `tests/test_cutover_log_gates.py::test_executed_rollup_retirement_append_on_log_format_is_accepted` currently builds a child log (`order: 1`, absent `plan_role`) via `_approved_log("cd12ae")` and passes `_rollup_payloads`, which only passed before `is_orchestrator_fields` hardening.
- `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` already equals `frozenset(("note", "review", "review_rebind", "turn"))`, and `agent_workflows/hooks/meta_log_append_gate.py::_terminal_append_refusal` already refuses any other op (including `finalize`) on a terminal `ipd` log unless preceded by an `allow-terminal-reopen` transition.

## Findings

- In `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict`, the branch `if trans.get("path"): return True, "orchestrator rollup-retirement append"` accepted non-orchestrator plans carrying `path`, and removing `_SCOPE_FIELDS` acceptance without rejecting scope-field `op: set`/`unset` would let an orchestrator carrying `path` plus `op: set` of `scope_result` fall through as a rollup retirement. Gating the rollup branch with `artifact_meta.is_orchestrator_fields(staged.state.fields)`, checking `isinstance(trans.get("path"), str) and bool(trans.get("path").strip())`, rejecting scope-field `op: set`/`unset` without `op: finalize`, and checking every `transition -> executed` append group closes all three bypasses per `34yef-mak44 R-09`.
- In `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions`, a staged `meta/<id6>.jsonl` log that fails replay (`staged.kind == "corrupt"`) is currently skipped (`continue`) instead of failing closed like `agent_workflows/hooks/executed_transition_gate.py::_staged_plan_executed_transitions`. Failing closed when `staged.kind == "corrupt"` on an `ipd` log prevents a silent bypass once Order 07 (`87mof-biw64`) rejects bare `transition -> executed` in `replay()`.
- In `tests/test_writers_scope_fields.py`, both `test_scope_field_input_safety_refusals` (20 parametrized cases asserting bare `ValueError` on `op: set`) and `_replay_scope_payload_on_log` (which calls `meta.append` with `op: set` of `scope_fields` for `exceeded`, `widened`, and `within`, and uses `order: 1` for `scope_fields=None`) must be updated alongside the other test functions so security input-safety assertions stay active on `op: finalize` and historical `replay()` coverage uses raw JSONL logs directly.
- `tests/test_companion_doctor_and_carriers.py::TestCompanionHooksStagedGatesAndRunDiscovery.test_executed_transition_gate_companion_raw_finalize_marker_and_target_isolation` currently calls `artifact_meta.append` with a bare `transition -> executed` to stage a raw log flip, and `tests/test_readers_read_at_gates.py` has two bare `transition -> executed` `append` calls alongside its `op: set` scope test (`test_read_at_merge_stages_and_predicted_tree` omits `"path"` deliberately to keep the 3-way merge conflict in `plans/pending/`). Migrating all of those sites in `E-04` keeps these files clean when child `87mof-biw64` enables strict `34yef-mak44 R-01` bare-transition refusal.

## Proposed changes (ordered, validatable)

### Writer R-10 and staged `executed_transition_gate` R-09 decision flow

```mermaid
flowchart TD
    W["New append reaches validate_new_events"] --> M{"migration_import is True?"}
    M -->|"Yes"| WOk["Allow historical import"]
    M -->|"No"| WS{"op is set or unset touching scope_result, out_of_scope_paths, or widened_paths?"}
    WS -->|"Yes"| WRef["Raise ValueError naming op: finalize (34yef-mak44 R-10)"]
    WS -->|"No"| WPass["Continue writer validation"]

    G["Staged meta/<id>.jsonl appends events (seq > head_seq)"] --> GC{"Staged ipd log replays cleanly?"}
    GC -->|"No (corrupt)"| GRC["REFUSE: staged log does not replay"]
    GC -->|"Yes"| GE["Check every append group with transition to executed"]
    GE --> GScope{"Append contains op: set or unset of _SCOPE_FIELDS?"}
    GScope -->|"Yes"| GRS["REFUSE: scope fields require op: finalize"]
    GScope -->|"No"| GF{"Same append contains op: finalize?"}
    GF -->|"Yes"| GA1["ACCEPT group: finalize append (child or orchestrator)"]
    GF -->|"No"| GO{"is_orchestrator_fields(staged.state.fields)?"}
    GO -->|"No"| GR1["REFUSE: non-orchestrator transition to executed requires op: finalize"]
    GO -->|"Yes"| GP{"Transition carries non-empty trimmed string path?"}
    GP -->|"Yes"| GA2["ACCEPT group: orchestrator rollup-retirement append"]
    GP -->|"No"| GR2["REFUSE: orchestrator transition missing op: finalize and rollup path"]
```

### Ordered changes

1. **`agent_workflows/artifact_meta.py`:** In `validate_new_events` (after `validate_event` so invalid `scope_result` enum checks stay intact), when `not migration_import`, raise `ValueError` referencing `op: finalize` if any event has `op == "set"` with `fields` containing `scope_result`, `out_of_scope_paths`, or `widened_paths`, or `op == "unset"` with `fields` containing any of those three keys. Keep `_check_owned_fields` in place (avoiding citation breakage) and align its scope-field branches to refuse `op: set` and `op: unset` referencing `op: finalize`. Keep `replay()` accepting historical `45xew-rij49` `op: set` scope appends (`34yef-mak44 R-10`).
2. **`agent_workflows/hooks/executed_transition_gate.py`:** In `_log_executed_append_verdict`, remove `_SCOPE_FIELDS` acceptance while keeping `_SCOPE_FIELDS` to refuse any staged `transition -> executed` append containing `op: set` or `op: unset` of scope fields; validate every `transition -> executed` append group in the staged commit; accept `op: finalize` (without scope `op: set`/`unset`) or accept non-empty trimmed string `trans.get("path")` only when `_meta.is_orchestrator_fields(staged.state.fields)` is `True`; and refuse all other `transition -> executed` appends with a clear detail string. In `_staged_log_only_executed_transitions`, emit `(rel, stem, "log transitions to executed")` when `staged.kind == "corrupt"` for an `ipd` log at `HEAD` so corrupt staged logs fail closed. Update the module docstring log-format branch description.
3. **`tests/test_writers_scope_fields.py`:** Migrate all new-append and `validate_new_events` tests (including `test_scope_field_input_safety_refusals`, using paired `transition -> executed` + `op: finalize` and `{"path", "reason"}` dicts) to `op: finalize`; update `_replay_scope_payload_on_log` to write historical `45xew-rij49` JSONL logs directly and exercise `meta.read()`/`meta.replay()` (using `plan_role: "orchestrator", order: 0` when `scope_fields is None`); and update `test_owned_scope_field_and_enum_refusals_on_log` to assert `34yef-mak44 R-10` writer refusals referencing `op: finalize` for `op: set` and `op: unset` of all three scope fields (standalone and paired with `transition -> executed`, verifying unchanged log bytes) while keeping invalid `scope_result` enum checks intact.
4. **`tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`:** Migrate all scope-field `op: set` and bare `transition -> executed` appends to `op: finalize` (keeping `"path"` omitted in `test_read_at_merge_stages_and_predicted_tree` and using a raw JSONL write for the raw-flip gate test in `test_companion_doctor_and_carriers.py`), and add full `34yef-mak44 R-09` accept/refuse tests (including orchestrator scope-`op: set` refusal and corrupt log-only fail-closed refusal) in `tests/test_cutover_log_gates.py`.
5. **`tests/test_meta_log_append_gate.py`:** Add `34yef-mak44 R-09` behavioral tests proving `op: finalize` is refused on a terminal log without reopen, accepted after `allow-terminal-reopen` + new `transition -> executed` + `op: finalize`, and that `_terminal_append_refusal` returns `None` for a `turn` event on a terminal `executed` plan log.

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

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py` and `python3 -m mypy agent_workflows/artifact_meta.py` outputs showing 0 failures and proving (`34yef-mak44 AC-08`) `validate_new_events` and `append` refuse new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` while `replay()` still accepts pre-`34yef-mak44` historical logs.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py
    Using --randomly-seed=3552117909
    collected 96 items
    tests/test_writers_scope_fields.py .................................     [ 34%]
    tests/test_artifact_meta_finalize.py ................................... [ 70%]
    ............................                                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 96 passed in 2.85s ==============================

    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py` and `python3 -m mypy agent_workflows/hooks/executed_transition_gate.py` outputs showing 0 failures and proving (`34yef-mak44 AC-01`) `executed_transition_gate` accepts `op: finalize` and orchestrator rollup retirement with non-empty trimmed `path` only, refuses child `path`-only transitions, missing-path orchestrator transitions, staged `op: set` scope appends without `op: finalize` (both child and orchestrator), and corrupt staged log-only `ipd` logs.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py
    Using --randomly-seed=2469501923
    collected 41 items
    tests/test_executed_transition_gate.py ............                      [ 29%]
    tests/test_executed_transition_gate_e2e.py .......                       [ 46%]
    tests/test_cutover_log_gates.py ......................                   [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 41 passed in 7.52s ==============================

    $ python3 -m mypy agent_workflows/hooks/executed_transition_gate.py
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py` output showing 0 failures and covering `op: finalize` appends, `op: finalize` input-safety/symlink/newline validation, historical `replay()` preservation via raw JSONL logs, and `34yef-mak44 R-10` writer refusals (`34yef-mak44 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py
    Using --randomly-seed=3810804094
    collected 33 items
    tests/test_writers_scope_fields.py .................................     [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 33 passed in 2.77s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py` output showing 0 failures across all four migrated test modules (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py
    Using --randomly-seed=2828357616
    collected 139 items
    tests/test_cutover_log_gates.py ......................                   [ 15%]
    tests/test_writers_create_summary.py ................................... [ 41%]
    ............................................                             [ 72%]
    tests/test_readers_read_at_gates.py ..................                   [ 85%]
    tests/test_companion_doctor_and_carriers.py ....................         [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 139 passed in 27.35s =============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py`, bare `python3 -m pytest`, `aw check --agent`, and `aw check meta --agent` outputs all passing with 0 errors (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py
    Using --randomly-seed=1084989336
    collected 27 items
    tests/test_meta_log_append_gate.py ...........................           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 27 passed in 5.71s ==============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 27.39s

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],...,"next":"aw ipd board"}

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}
    ```
  - Result: pass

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

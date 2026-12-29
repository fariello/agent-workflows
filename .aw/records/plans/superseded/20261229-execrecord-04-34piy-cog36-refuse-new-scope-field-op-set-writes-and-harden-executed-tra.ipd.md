---
id: 34piy-cog36
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/34piy-cog36.jsonl; use `aw show 34piy-cog36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refuse new scope-field op: set writes and harden executed_transition_gate for op: finalize

> RETIRED 2026-12-29: Superseded by 7-child Set execenforce carrier 43qug-wox10 per maintainer OQ-01 resolution on 2026-12-29.

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete the enforcement half of approved specification `34yef-mak44` requirements `34yef-mak44 R-01`, `34yef-mak44 R-09`, and `34yef-mak44 R-10` once `aw ipd finalize` emits `op: finalize` (child `40tan-yut50`): refuse any new writer `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` and any new non-orchestrator `transition` to `executed` without `op: finalize` in `agent_workflows/artifact_meta.py` (while keeping historical replay compatibility intact); harden `agent_workflows/hooks/executed_transition_gate.py` (`agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict`) to accept only `op: finalize` or orchestrator rollup retirement; and migrate the affected writer, replay, and gate test suites to `op: finalize` with explicit refusal coverage.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Writer refusal, gate hardening, and test suite migration

- [ ] E-01 Enforce `34yef-mak44 R-10` and `34yef-mak44 R-01` writer and replay refusals in `agent_workflows/artifact_meta.py` (`agent_workflows/artifact_meta.py::validate_new_events`, `agent_workflows/artifact_meta.py::append`, and `agent_workflows/artifact_meta.py::replay`).
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::validate_new_events` (the live writer validation path called by `append`, replacing the dead legacy helper `_check_owned_fields` which has zero callers) unconditionally refuses any NEW `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` when `migration_import` is `False` (even inside a `transition` to `executed` append, referencing `op: finalize` in the error message). `agent_workflows/artifact_meta.py::append` and `agent_workflows/artifact_meta.py::replay` refuse any non-orchestrator `transition` to `executed` (`not is_orchestrator_fields(...)`) that does not include `op: finalize` in the same `append` group (except pre-`34yef-mak44` historical `checkpoint` and `45xew-rij49`-era `op: set` scope appends in `replay()`, preserving `34yef-mak44 R-10`), and require orchestrator rollup retirements without `op: finalize` to carry `path`.
  - Execution state: pending

- [ ] E-02 Harden `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` per `34yef-mak44 R-09`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` accepts a staged `transition` to `executed` ONLY when (a) paired with `op: finalize` in the same `append` group, or (b) the staged plan is an orchestrator (`artifact_meta.is_orchestrator_fields(staged.state.fields)`, covering both `plan_role == "orchestrator"` and absent `plan_role` with `order == 0`) AND the `transition` carries a non-empty `path` with no `op: finalize` (runner rollup retirement). The temporary `45xew-rij49` `_SCOPE_FIELDS` `op: set` acceptance branch is removed; non-orchestrator `transition` to `executed` carrying only `path`, orchestrator `transition` to `executed` with neither `op: finalize` nor `path`, and new `op: set` scope appends without `op: finalize` are all refused with clear refusal detail.
  - Execution state: pending

- [ ] E-03 Update existing writer test suites (`tests/test_writers_scope_fields.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`) to append `op: finalize` and assert `34yef-mak44 R-10` and `34yef-mak44 R-01` writer refusals.
  - Depends on: E-01
  - Expected outcome: All four test modules use `op: finalize` for new finalized-plan appends instead of `op: set` of `scope_result` / `out_of_scope_paths` / `widened_paths`. `tests/test_writers_scope_fields.py` retains explicit historical replay coverage for pre-`34yef-mak44` `op: set` logs and adds assertions proving NEW `meta.append` calls with `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` and NEW non-orchestrator bare `transition -> executed` appends raise `ValueError`.
  - Execution state: pending

- [ ] E-04 Update `tests/test_cutover_log_gates.py` to use `op: finalize` and cover all `34yef-mak44 R-09` `executed_transition_gate` accept and refuse cases.
  - Depends on: E-02
  - Expected outcome: `tests/test_cutover_log_gates.py::_finalize_payloads` emits `op: finalize`, and dedicated gate tests prove `executed_transition_gate.check` accepts `op: finalize` (for both child and orchestrator plans) and orchestrator rollup retirement (`plan_role: orchestrator` as well as absent `plan_role` with `order: 0`), while refusing non-orchestrator `transition -> executed` carrying only `path`, orchestrator `transition -> executed` with neither `op: finalize` nor `path`, and staged `op: set` scope appends without `op: finalize`.
  - Execution state: pending

- [ ] E-05 Add `34yef-mak44 R-09` terminal-log tests for `op: finalize` and `turn` in `tests/test_meta_log_append_gate.py`.
  - Depends on: E-02
  - Expected outcome: `tests/test_meta_log_append_gate.py` proves `meta_log_append_gate` refuses `op: finalize` on an already-terminal plan log without `allow-terminal-reopen`, accepts a reopened plan that subsequently appends a new `transition -> executed` + `op: finalize`, and keeps `"turn"` in `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` ready for sibling specification `11dih-koc76`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::validate_new_events` is the active writer-side validation entry point called by `agent_workflows/artifact_meta.py::append`; `_check_owned_fields` has zero callers in `agent_workflows/` or `tests/`. `agent_workflows/artifact_meta.py::replay` currently allows `op: set` of `scope_result`, `out_of_scope_paths`, and `widened_paths` when `to_executed` is true; `34yef-mak44 R-10` requires refusing NEW `op: set` or `op: unset` of those three fields in `validate_new_events` while keeping `replay()` backward-compatible for historical logs.
- `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` currently inspects only newly appended events (`seq > head_seq`), so removing `_SCOPE_FIELDS` acceptance affects only NEW staged commits and never rejects already-committed historical logs.
- `agent_workflows/hooks/meta_log_append_gate.py::_TERMINAL_FREE_OPS` already contains `frozenset(("note", "review", "review_rebind", "turn"))` and refuses any other non-reopen op (including `finalize`) on a terminal IPD log; `E-05` pins this behavior with behavioral tests per `34yef-mak44 R-09`.
- Empirical scan of `tests/` found five test files calling `meta.append` or staging new commits with `op: set` of `scope_result` (`tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, and `tests/test_writers_create_summary.py`), PLUS 29 additional out-of-scope test files synthesizing bare `transition -> executed` appends (18 writer-append files and 11 raw JSON Lines (JSONL) replay files, 20 of which are in the `core` test tier). See review finding `PR-001` and `OQ-01`.

## Findings

- In `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict`, the pre-existing `if trans.get("path"): return True, "orchestrator rollup-retirement append"` branch did not check whether `staged.state` was actually an orchestrator, so a staged non-orchestrator `transition` to `executed` carrying `path` bypassed the gate. Checking `artifact_meta.is_orchestrator_fields(staged.state.fields)` closes that gap per `34yef-mak44 R-09` and `34yef-mak44 OQ-29`.
- `agent_workflows/artifact_meta.py::append` calls `validate_new_events` (not `_check_owned_fields`, which is unused) and only loads `prior` when `has_oq_event` or a `path` event is present; to check `is_orchestrator_fields(prior.fields)` on a `transition` to `executed`, `append` must also load `prior` whenever `prepared_events` contains a `transition` to `executed` on an `ipd` (or check the state inside the full-log validation pass before commit).
- **Split blocker (`PR-001`, maintainer-authorized via `OQ-01` on 2026-12-29):** Enabling `34yef-mak44 R-01` writer and replay refusal of bare non-orchestrator `transition -> executed` appends (also deferred from child `42buh-dik66` `PR-002`/`D-1`) breaks 29 out-of-scope test modules (18 writer-append modules and 11 raw JSONL replay modules, 20 in `core`), expanding total scope from 8 files to 37 files. On 2026-12-29, the maintainer resolved `OQ-01` to split `34piy-cog36` into the proposed 7-child replacement Set `execenforce` (see `.aw/records/reviews/20261229-execrecord-04-34piy-cog36-refuse-new-scope-field-op-set-writes-and-harden-executed-tra.review.md` `### Step R6`).

## Proposed changes (ordered, validatable)

### Staged `executed` transition gate decision flow

```mermaid
flowchart TD
    S["Staged meta/<id>.jsonl appends transition to executed (seq > head_seq)"] --> F{"Same append contains op: finalize?"}
    F -->|"yes"| A1["ACCEPT: finalize append (child or orchestrator)"]
    F -->|"no"| O{"Plan is orchestrator (is_orchestrator_fields(staged.state.fields))?"}
    O -->|"no"| R1["REFUSE: non-orchestrator transition to executed requires op: finalize"]
    O -->|"yes"| P{"Transition carries non-empty path?"}
    P -->|"yes"| A2["ACCEPT: orchestrator rollup-retirement append"]
    P -->|"no"| R2["REFUSE: missing finalize event and rollup path"]
```

### Ordered changes

1. **Writer and replay enforcement (`agent_workflows/artifact_meta.py`):**
   - In `validate_new_events` (called by `append`; keep unused `_check_owned_fields` aligned or remove it), refuse `op: set` and `op: unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` unconditionally on new appends when `migration_import` is `False` (referencing `op: finalize` in the error message), while preserving `replay()` acceptance of pre-`34yef-mak44` historical `op: set` scope appends (`34yef-mak44 R-10`).
   - In `append` and `replay` (after migrating the 29 affected test files in the replacement split Set), when `art_type == "ipd"` and an append contains a `transition` to `executed` without `op: finalize` (and without historical `45xew-rij49` `op: set` scope fields in `replay()`), verify `is_orchestrator_fields(...)` is true and `trans.get("path")` is non-empty; otherwise raise `ValueError`.
2. **Gate hardening (`agent_workflows/hooks/executed_transition_gate.py`):**
   - Remove `_SCOPE_FIELDS` acceptance in `_log_executed_append_verdict`.
   - Accept `op: finalize` in the same append, or non-empty `trans.get("path")` only when `artifact_meta.is_orchestrator_fields(staged.state.fields)` is true; refuse all other `transition -> executed` appends with a clear reason naming the missing `op: finalize` or non-orchestrator status.
3. **Test updates and additions (`tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, `tests/test_meta_log_append_gate.py`):**
   - Migrate new-append fixtures to `op: finalize` and add all `34yef-mak44 R-01` / `34yef-mak44 R-09` / `34yef-mak44 R-10` / `34yef-mak44 AC-01` / `34yef-mak44 AC-08` refusal and acceptance tests.

## Deferred / out of scope (with reason)

- Post-finalize `evidence-changed-after-finalize` check in `aw check meta`: owned by parallel sibling child `40nex-vig96`.
  - Carrier: 40nex-vig96
- Clone-safe Command-Line Interface (CLI) query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none.
- Under-scope: BLOCKING finding `PR-001` (`REPLAN`, recovery case: `split`). Enabling `34yef-mak44 R-01` bare non-orchestrator `transition -> executed` refusal in `artifact_meta.append` and `artifact_meta.replay` affects 29 additional test files beyond the 8 declared `scope_paths` (37 files total). On 2026-12-29, the maintainer resolved structured question `OQ-01` in `.aw/records/meta/34piy-cog36.jsonl` choosing Option 1: split `34piy-cog36` into the proposed 7-child replacement Set `execenforce` (Orders 01 through 07, 3 to 8 files per child). Keep `34piy-cog36` pending as `NO-GO` (`REJECT - NEEDS REPLAN`) until Set `execenforce` is authored, reviewed, and approved per `.aw/system/workflows/plan-review/rejected-plan-recovery.md`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_cutover_log_gates.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py tests/test_m0001_conversion.py tests/test_review_rebind_repair.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` governs this plan; no spec amendment is needed.
- Documentation updates for `executed_transition_gate` (`34yef-mak44 R-11` / `34yef-mak44 AC-10`) are owned by child `87fux-now67`.

## Open questions

Structured blocking question `OQ-01` in `.aw/records/meta/34piy-cog36.jsonl` (inspect with `aw oq show 34piy-cog36 OQ-01`) was **resolved** by the maintainer on 2026-12-29 (`by: user`, `source: runner`): `Split 34piy-cog36 into the proposed 7-child replacement Set execenforce` (`No reason was given.`). Zero open questions remain; `34piy-cog36` remains `NO-GO` (`REJECT - NEEDS REPLAN`, recovery case: `split`) pending authoring of replacement Set `execenforce`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_artifact_meta_finalize.py` output proving (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`) `artifact_meta.append` (`validate_new_events`) refuses new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and `artifact_meta.append` / `replay` refuse new non-orchestrator bare `transition -> executed`, while `replay()` still accepts pre-`34yef-mak44` historical logs.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py tests/test_executed_transition_gate.py tests/test_executed_transition_gate_e2e.py` output proving (`34yef-mak44 AC-01`) `executed_transition_gate` accepts `op: finalize` and orchestrator rollup retirement (with non-empty `path`) only, and refuses non-orchestrator bare `transition -> executed`, orchestrator `transition -> executed` without `op: finalize` or `path`, and new `op: set` scope appends.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_scope_fields.py tests/test_companion_doctor_and_carriers.py tests/test_readers_read_at_gates.py tests/test_writers_create_summary.py` output showing 0 failures (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_cutover_log_gates.py` output confirming (`34yef-mak44 AC-01`) all `34yef-mak44 R-09` gate cases pass.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_meta_log_append_gate.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/executed_transition_gate.py`, and `aw check --agent` outputs all passing with zero errors (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 34piy-cog36 --by-human --message ...`) are required before execution; this plan is `NO-GO` (`REJECT - NEEDS REPLAN`) and is slated for replacement by the 7-child Set `execenforce` authorized by maintainer resolution of `OQ-01` on 2026-12-29 (do not approve or execute `34piy-cog36` directly; keep it in `pending/` until Set `execenforce` is authored, reviewed, and approved, then supersede it per `.aw/system/workflows/plan-review/rejected-plan-recovery.md`).

Execution contract:
1. Open questions: `OQ-01` in `.aw/records/meta/34piy-cog36.jsonl` was resolved by the maintainer on 2026-12-29 authorizing splitting `34piy-cog36` into replacement Set `execenforce`; split and replace `34piy-cog36` rather than approving or executing it directly.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/executed_transition_gate.py`, `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, `tests/test_writers_create_summary.py`, and `tests/test_meta_log_append_gate.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 34piy-cog36 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 34piy-cog36 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

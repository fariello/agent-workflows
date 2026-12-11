---
id: 57ziq-baz71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/57ziq-baz71.jsonl; use `aw show 57ziq-baz71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate standalone --action validate and top-level aw validate

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate graduated backlog item `51yuf-boh78` across two ordered child Implementation Plan Documents (IPDs) in Set `awvalidate`. Backlog item `51yuf-boh78` was deferred from Set `cliverbs` Order 03 (`28fod-toq58` `OQ-01`) and tracks specification `12com-duv52` `R-15` and `AC-07`.

1. Child `40cuq-xux97` (Order 01) implements standalone `--action validate` (`/verify-execution` on already-executed plans) in the shared runner engine, selection policy, lifecycle activity mapping, and host driver parsers.
2. Child `19goq-bab41` (Order 02) exposes top-level `aw validate <ids|set>` wired through `agent_workflows/run_dispatch.py::dispatch_for_state`, synchronizes command declarations, conformance exemptions, shared-flag Section 1.3 exemptions, shell completions, documentation, and `CHANGELOG.md`, and runs whole-Set verification.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awvalidate children

- [ ] E-01 CONFIRM 40cuq-xux97 REACHED executed
  - Depends on: none
  - Expected outcome: Child `40cuq-xux97` adds `"validate"` to `agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py` (`ACTION_CHOICES`, `ACTION_IMPLEMENTED`, `enforce_requested_action`, `_build_action_preflight_entries`, `_initialize_run_core_once`, `initial_queue_status`, `success_states_for_action`, proposed `build_validate_prompt`, `execute_item_core` standalone `/verify-execution` session launch, run-record preservation, add-only mutation guard protecting code, executed plans, and `.aw/records/meta/<executed-id6>.jsonl`, locked corrective-IPD integration via `integrate_under_repository_lock`, and `format_generated_next_actions_section`), `agent_workflows/lifecycle_style.py::ACTIVITY_FROM_ACTION`, and `--action` parser help across `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py`, with passing `@pytest.mark.core` behavioral tests (including proposed `tests/test_validate_action.py`) and `mypy`.
  - Execution state: pending

- [ ] E-02 CONFIRM 19goq-bab41 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `19goq-bab41` exposes top-level `aw validate <ids|set>` via `agent_workflows/run_dispatch.py` and `agent_workflows/cli.py` using the `"validate"` per-state profile default (`38xan-quv61`), synchronizes `agent_workflows/command_surface.py`, `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, `agent_workflows/completion.py`, `docs/cli-output-contract.md` (including Section 1.3 and preserving the `28jiz-mif11` sentence), and `CHANGELOG.md`, updates `tests/test_cli_verbs.py` and `tests/test_completion.py`, and passes whole-Set validation (`python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and user-facing prose dash check).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `40cuq-xux97` | `20261210-awvalidate-01-40cuq-xux97-implement-standalone-action-validate-verify-execution-in-run.ipd.md` | Implements standalone `--action validate` (`/verify-execution` on already-executed plans) in `agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/lifecycle_style.py`, and the four host drivers (`oc`, `agy`, `kiro`, `codex`) with behavioral tests. | none |
| 02 | `19goq-bab41` | `20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md` | Exposes top-level `aw validate <ids|set>` through `agent_workflows/run_dispatch.py` and `agent_workflows/cli.py`, synchronizes `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `tests/test_shared_flag_honored.py`, `agent_workflows/completion.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md`, updates CLI and completion tests, and runs whole-Set verification. | 01 |

```mermaid
flowchart LR
    B["Backlog 51yuf-boh78: spec 12com-duv52 R-15 and AC-07"] --> C1["01 40cuq-xux97: Standalone --action validate backend"]
    C1 --> C2["02 19goq-bab41: Top-level aw validate CLI, completions, docs, and whole-Set validation"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/runner_shared.py::ACTION_CHOICES` and `ACTION_IMPLEMENTED` include `"validate"`. `--action validate` queues already-executed IPDs for standalone `/verify-execution` with `.aw/workflow-artifacts/verify-execution/` run-record preservation, no-code/no-executed-plan/no-executed-meta-log mutation safety, locked corrective-IPD integration (`integrate_under_repository_lock`), and accurate corrective-IPD report rendering (`format_generated_next_actions_section`). It refuses non-executed IPDs, non-IPDs, and status selectors (`all`, `reviews`, even when zero `to-review` items exist) with exit 2 before creating a run directory. Proposed `tests/test_validate_action.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_agy_runipd_audit.py`, `tests/test_runner_shared.py`, `tests/test_lifecycle_style.py`, `tests/test_typed_queue_entries.py`, bare `python3 -m pytest`, and `mypy` pass. Owner: `40cuq-xux97`.
- Top-level `aw validate <executed-id6|set>` routes through `agent_workflows/run_dispatch.py::dispatch_for_state` (`state="validate"`) across `oc`, `agy`, `kiro`, and `codex` with normalized selectors and per-state profile routing (`38xan-quv61`). It prints route help on leading `--help` without `default_runner`, and refuses bare `aw validate`, status selectors (`all`, `reviews`), and non-executed items at exit 2 before creating a run directory under `.aw/records/runs/`. It synchronizes `agent_workflows/command_surface.py`, `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, `agent_workflows/completion.py`, `docs/cli-output-contract.md` (Section 1.3, normalized-selector list, and verb-first CLI section, preserving the `28jiz-mif11` sentence), and `CHANGELOG.md` (with zero em or en dashes). Child `19goq-bab41`'s 13-file targeted pytest sweep, whole-Set `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and the user-facing prose dash check pass. Owner: `19goq-bab41`.

## Cross-IPD validation

- Child `40cuq-xux97` establishes the shared `--action validate` runner backend, legality refusal contract, `/verify-execution` prompt builder, run-record preservation, add-only mutation guard, locked corrective-IPD integration, corrective-IPD report rendering, and host driver `--action` help parity before `19goq-bab41` exposes top-level `aw validate`. Owner: `40cuq-xux97`.
- Child `19goq-bab41` executes after `40cuq-xux97` reaches `executed`. It wires top-level `aw validate` end to end over `40cuq-xux97`'s `--action validate` backend, verifies command declarations, conformance exemptions, shared-flag Section 1.3 exemptions (`tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`), shell completions, and documentation against the combined tree, and runs the whole-Set `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and user-facing prose dash checks. Owner: `19goq-bab41`.

## Deferred / out of scope (with reason)

- Replacing or altering existing single-plan `aw <host> run audit <id6>` (`agent_workflows/runner_shared.py::handle_audit_command`, executed plans `35zuz-baj30` and `52hoh-kes43`): preserved unchanged for backward compatibility (documented in child `40cuq-xux97`).
  - Carrier-Declined: backward-compatibility boundary; existing `audit` behavior stays intact.
- Adding `"validate"` to `aw partition --action` or adding short aliases (such as `aw val`): not requested by backlog `51yuf-boh78` or spec `12com-duv52` `R-15` (documented in children `40cuq-xux97` and `19goq-bab41`).
  - Carrier-Declined: outside backlog `51yuf-boh78` and spec `12com-duv52` `R-15`.
- Editing terminal specification `12com-duv52` under `.aw/records/specs/implemented/`: already terminal and touched by pending Set `renamerevie` (`62gaz-ver17`); backlog `51yuf-boh78` names `docs/cli-output-contract.md` and `CHANGELOG.md` as the documentation targets (documented in child `19goq-bab41`).
  - Carrier-Declined: terminal specification; avoid unnecessary contention with Set `renamerevie`.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, documentation, or tests.
- Under-scope: none. Every requirement and acceptance criterion of backlog item `51yuf-boh78` and spec `12com-duv52` `R-15`/`AC-07` is assigned to one of the two child rows in `## Child IPDs, sequence, and dependencies` (`40cuq-xux97` and `19goq-bab41`).

## Required tests / validation

This orchestrator runs no tests directly. Child `40cuq-xux97` validates the standalone `--action validate` runner backend (proposed `tests/test_validate_action.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_agy_runipd_audit.py`, `tests/test_runner_shared.py`, `tests/test_lifecycle_style.py`, `tests/test_typed_queue_entries.py`, bare `python3 -m pytest`, and `mypy`). Child `19goq-bab41` performs whole-Set validation across Set `awvalidate` (its 13-file targeted pytest sweep covering verb-first CLI, validate backend, completions, declarations, conformance, shared-flag exemptions, profiles, and docs; bare `python3 -m pytest`; whole-Set `python3 -m mypy`; `aw attention --check`; `aw sanitize --agent`; and the user-facing prose dash check) after `40cuq-xux97` reaches `executed`.

## Open questions

None.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 40cuq-xux97` output (optionally supplemented by `aw ipd board --set awvalidate`) confirming child `40cuq-xux97` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` observed evidence and `pass` results recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 19goq-bab41` output (optionally supplemented by `aw ipd board --set awvalidate`) confirming child `19goq-bab41` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` observed evidence and `pass` results recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required (orchestrator coordinating two ordered child plans in Set `awvalidate`).

Execute only after human approval (status `approved` in `aw show 57ziq-baz71`, recorded with `aw set approved 57ziq-baz71 --by-human`) and after `aw ipd coverage 57ziq-baz71` records that every parent obligation is child-covered. Open questions: none.

Scope fence (declared in `.aw/records/meta/57ziq-baz71.jsonl`): `.aw/records/plans/pending/20261210-awvalidate-00-57ziq-baz71-coordinate-standalone-action-validate-and-top-level-aw-valid.ipd.md`. If a manual retirement edit must touch a file outside declared `scope_paths`, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Honesty rule: paste actual command output verifying child statuses and recorded `V-01` through `V-05` evidence into `V-01` and `V-02`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 57ziq-baz71 -- <paths>`; never push, never tag.

Lifecycle transition: this orchestrator is not agent-executed. Under a managed runner, once children `40cuq-xux97` and `19goq-bab41` reach a terminal status on disk (`executed`, `superseded`, or `not-executed`), the runner retires `57ziq-baz71` to `.aw/records/plans/executed/` automatically after passing the orchestrator coverage gate (`aw ipd coverage 57ziq-baz71`). Outside a managed runner, retire `57ziq-baz71` only through `aw ipd finalize 57ziq-baz71` after `aw ipd lint --phase pre-transition` conforms and `V-01` and `V-02` record `pass` with pasted evidence (never use raw `git mv` to `.aw/records/plans/executed/`).

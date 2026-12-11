---
id: 57ziq-baz71
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/57ziq-baz71.jsonl; use `aw show 57ziq-baz71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate standalone --action validate and top-level aw validate

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `51yuf-boh78` (deferred from Set `cliverbs` Order 03 `28fod-toq58` OQ-01; tracking specification `12com-duv52` `R-15` and `AC-07`) across two ordered child Implementation Plan Documents (IPDs) in Set `awvalidate`: (1) implement standalone `--action validate` (`/verify-execution` on already-executed plans) in the shared runner engine, selection policy, lifecycle activity mapping, and host driver parsers (`40cuq-xux97`), and (2) expose top-level `aw validate <ids|set>` wired through `run_dispatch.dispatch_for_state` with command declarations, conformance exemptions, shell completions, documentation, `CHANGELOG.md`, and whole-Set verification (`19goq-bab41`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awvalidate children

- [ ] E-01 CONFIRM 40cuq-xux97 REACHED executed
  - Depends on: none
  - Expected outcome: Child `40cuq-xux97` adds `"validate"` to `ACTION_CHOICES`, `ACTION_IMPLEMENTED`, `run_selection_policy.py`, `runner_shared.py` (`enforce_requested_action`, `_initialize_run_core_once`, `initial_queue_status`, `success_states_for_action`, `build_validate_prompt`, and `execute_item_core` standalone `/verify-execution` session launch, run-record preservation, mutation guard, and corrective-IPD integration), `lifecycle_style.py`, and `--action` parser help across `runners/oc.py`, `agy.py`, `kiro.py`, and `codex.py`, with passing `@pytest.mark.core` behavioral tests and `mypy`.
  - Execution state: pending

- [ ] E-02 CONFIRM 19goq-bab41 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `19goq-bab41` exposes top-level `aw validate <ids|set>` via `run_dispatch.py` and `cli.py` using the `"validate"` per-state profile default (`38xan-quv61`), syncs `command_surface.py`, `tests/conformance_matrix.py`, `completion.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md`, updates `tests/test_cli_verbs.py` and `tests/test_completion.py`, and passes whole-Set validation (`python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, and `aw sanitize --agent`).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `40cuq-xux97` | `20261210-awvalidate-01-40cuq-xux97-implement-standalone-action-validate-verify-execution-in-run.ipd.md` | Implements standalone `--action validate` (`/verify-execution` on already-executed plans) in `run_selection_policy.py`, `runner_shared.py`, `lifecycle_style.py`, and the four host drivers (`oc`, `agy`, `kiro`, `codex`) with behavioral tests. | none |
| 02 | `19goq-bab41` | `20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md` | Exposes top-level `aw validate <ids|set>` through `run_dispatch.py` and `cli.py`, syncs `command_surface.py`, `conformance_matrix.py`, `completion.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md`, updates CLI and completion tests, and runs whole-Set verification. | 01 |

```mermaid
flowchart LR
    B["Backlog 51yuf-boh78<br/>(spec 12com-duv52 R-15 / AC-07)"] --> C1["01 40cuq-xux97<br/>(Standalone --action validate backend)"]
    C1 --> C2["02 19goq-bab41<br/>(Top-level aw validate CLI, completions, docs, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- `runner_shared.ACTION_CHOICES` and `ACTION_IMPLEMENTED` include `"validate"`, `--action validate` queues already-executed IPDs for standalone `/verify-execution` with run-record preservation, no-code/no-executed-plan mutation safety, and corrective-IPD landing, refuses non-executed IPDs, non-IPDs, and status selectors with exit 2 before creating a run directory, and passes `tests/test_validate_action.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_agy_runipd_audit.py`, `tests/test_lifecycle_style.py`, bare `python3 -m pytest`, and `mypy`. Owner: `40cuq-xux97`.
- Top-level `aw validate <executed-id6|set>` routes through `run_dispatch.dispatch_for_state("validate", ...)` across `oc`, `agy`, `kiro`, and `codex` with normalized selectors and per-state profile routing (`38xan-quv61`), prints route help on leading `--help` without `default_runner`, refuses bare `aw validate` and non-executed items at exit 2 before creating a run directory, syncs `command_surface.py`, `tests/conformance_matrix.py`, `completion.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md` (with zero em or en dashes), and passes `tests/test_cli_verbs.py`, `tests/test_completion.py`, whole-Set `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, and `aw sanitize --agent`. Owner: `19goq-bab41`.

## Cross-IPD validation

- Child `40cuq-xux97` establishes the shared `--action validate` runner backend, legality refusal contract, `/verify-execution` prompt builder, evidence/corrective-IPD execution path, and host driver `--action` help parity before `19goq-bab41` exposes top-level `aw validate`. Owner: `40cuq-xux97`.
- Child `19goq-bab41` executes after `40cuq-xux97` reaches `executed`, wires top-level `aw validate` end to end over `40cuq-xux97`'s `--action validate` backend, verifies command declarations, conformance exemptions, shell completions, and documentation against the combined tree, and runs the whole-Set `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, and `aw sanitize --agent` sweep. Owner: `19goq-bab41`.

## Deferred / out of scope (with reason)

- Replacing or altering existing single-plan `aw <host> run audit <id6>` (`runner_shared.handle_audit_command`, plans `35zuz-baj30` and `52hoh-kes43`): preserved unchanged for backward compatibility (documented in child `40cuq-xux97`).
  - Carrier-Declined: backward-compatibility boundary; existing `audit` behavior stays intact.
- Adding `"validate"` to `aw partition --action` or adding short aliases (such as `aw val`): not requested by backlog `51yuf-boh78` or spec `12com-duv52` `R-15` (documented in children `40cuq-xux97` and `19goq-bab41`).
  - Carrier-Declined: outside backlog `51yuf-boh78` and spec `12com-duv52` `R-15`.
- Editing terminal specification `12com-duv52` under `.aw/records/specs/implemented/`: already terminal and touched by pending Set `renamerevie` (`62gaz-ver17`); backlog `51yuf-boh78` names `docs/cli-output-contract.md` and `CHANGELOG.md` as the documentation targets (documented in child `19goq-bab41`).
  - Carrier-Declined: terminal specification; avoid unnecessary contention with Set `renamerevie`.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, documentation, or tests.
- Under-scope: none. Every requirement and acceptance criterion of backlog item `51yuf-boh78` and spec `12com-duv52` `R-15`/`AC-07` is assigned to one of the two child rows in `## Child IPDs, sequence, and dependencies` (`40cuq-xux97` and `19goq-bab41`).

## Required tests / validation

This orchestrator runs no tests directly. Child `40cuq-xux97` validates the standalone `--action validate` runner backend (`tests/test_validate_action.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_agy_runipd_audit.py`, `tests/test_runner_shared.py`, `tests/test_lifecycle_style.py`, `tests/test_typed_queue_entries.py`, bare `python3 -m pytest`, and `mypy`). Child `19goq-bab41` performs whole-Set validation across Set `awvalidate` (the 13-file targeted pytest sweep, bare `python3 -m pytest`, whole-Set `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and user-facing prose dash check) after `40cuq-xux97` reaches `executed`.

## Open questions

None.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 40cuq-xux97` (or `aw ipd board --set awvalidate`) confirming child `40cuq-xux97` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 19goq-bab41` (or `aw ipd board --set awvalidate`) confirming child `19goq-bab41` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required (orchestrator coordinating two ordered child plans in Set `awvalidate`).

Execute only after human approval (status `approved` in `aw show 57ziq-baz71`, recorded with `aw set approved 57ziq-baz71 --by-human`). Open questions: none.

This orchestrator is not agent-executed. Once children `40cuq-xux97` and `19goq-bab41` reach a terminal status on disk (`executed`, `superseded`, or `not-executed`), the runner retires `57ziq-baz71` to `.aw/records/plans/executed/` automatically after passing the orchestrator coverage gate (`aw ipd coverage 57ziq-baz71`). When retired standalone by hand, run `aw ipd finalize 57ziq-baz71` only after `aw ipd lint --phase pre-transition` conforms and `V-01` and `V-02` record `pass` with pasted evidence.

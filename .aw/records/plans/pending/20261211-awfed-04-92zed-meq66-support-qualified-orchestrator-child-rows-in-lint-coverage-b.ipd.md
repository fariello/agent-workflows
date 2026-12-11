---
id: 92zed-meq66
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/92zed-meq66.jsonl; use `aw show 92zed-meq66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support qualified orchestrator child rows in lint, coverage, board, and execute-set

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enable orchestrator plans to declare and track sibling-repository children via qualified `CONFIRM <name>/<id6> REACHED <status>` rows and qualified Id cells in `## Child IPDs`, update IPD-S408 readiness and coverage checks so qualified children resolve cleanly, and display qualified peer children in `aw ipd board` and `aw ipd execute-set` without ever executing them locally (open backlog item `41gun-meg27`, requirements R5.1, R5.2, R4.6, and decisions D1, D3, D5, and D6). This Implementation Plan Document (IPD) is Order 04 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 03 (`88nir-mam44`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Qualified orchestrator row grammar, IPD-S408, and coverage recognition

- [ ] E-01 Update `agent_workflows/ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `_ORCH_ROW_RE`, and orchestrator child-table ID parsing) to accept an optional `<federation-name>/` qualifier on the child ID in typed orchestrator checklist rows (`- [ ] E-NN CONFIRM <name>/<id6> REACHED <status>`) and in `## Child IPDs` Id cells (for example `` `acelm-website/99mu2h` ``), while keeping both anchors (`^` and `$`) strict and keeping unqualified local rows identical (R5.1). Validate the `<name>` qualifier against `project_schema.validate_federation_name` and recognize qualified child IDs and Order numbers when extracting the orchestrator's declared children for the coverage gate (D3).
  - Depends on: none
  - Expected outcome: An orchestrator containing `- [ ] E-01 CONFIRM alpha/<id6> REACHED executed` and a matching `` `alpha/<id6>` `` row in `## Child IPDs` conforms to `IPD-S407` (no `orchestrator-row-nonconforming`), while trailing prose or malformed qualifiers remain refused.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/orchestrator_readiness.py` (`review_readiness` and IPD-S408 child-table validation) to classify each child table row as local or qualified (`<name>/<id6>`). For qualified rows: (a) check declared membership in tracked `federation.peers` first, failing with an error if `undeclared-peer` (D1); (b) resolve the peer via `federation.resolve_peer` and check the child at the peer's integration ref via `federation.inventory_peer_at_ref` (D6, read-only); (c) report `ambiguous-peer` as an error (D5) and a missing ID inside a resolved peer as `child-unauthored`; (d) report an `unavailable` peer child as an info/note (never `child-unauthored`, R5.1); and (e) treat work assigned in the orchestrator prose by `<name>/<id6>` or by its child-table Order number as covered for the coverage gate, matching the local-child rule (D3).
  - Depends on: E-01
  - Expected outcome: IPD-S408 passes conforming for an orchestrator whose qualified peer child exists at the peer ref, emits an informational note (not `child-unauthored` error) when the declared peer is `unavailable`, fails on `undeclared-peer` or `ambiguous-peer`, and counts work assigned to a qualified child row as covered.
  - Execution state: pending

### Task group 2: `aw ipd board` and `aw ipd execute-set` peer child visibility

- [ ] E-03 Update `agent_workflows/plans.py` and `agent_workflows/cli.py` (`_run_plans` / `aw ipd board`) so that when a Set orchestrator declares qualified child rows (`<name>/<id6>`), `aw ipd board` displays those qualified children under the orchestrator's Set with their peer federation name, status at the peer's integration ref (or `unavailable` with provenance), and a remote/peer indicator in human, `--json`, and `--agent` output, while keeping single-project Sets byte-identical (R5.2).
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd board` displays both local children and qualified peer children with their peer status (including `unavailable` when the peer is absent) and never schedules or mutates the peer repository.
  - Execution state: pending

- [ ] E-04 Update `agent_workflows/ipd_set_plan.py` and `agent_workflows/ipd_set_executor.py` (`aw ipd execute-set`) so that qualified child rows declared in an orchestrator's `## Child IPDs` table are recorded in the execution manifest and displayed with their peer name and ref status (or `unavailable`), are treated as external read-only gates (never compiled into local runnable lanes and never executed in the current repository, R4.6 and R5.2), and block local dependents if unsatisfied at the peer integration ref without ever attempting to open a worktree or run a worker against the peer.
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd execute-set <setid> --plan-only` renders qualified peer children as external peer nodes with their integration-ref status, places zero qualified peer children into executable local lanes, and never touches any peer directory.
  - Execution state: pending

### Task group 3: Behavioral tests and type check

- [ ] E-05 Author `tests/test_federation_orchestrator.py` covering: an orchestrator in `beta` with `- [ ] E-01 CONFIRM alpha/<id6> REACHED executed` and `` `alpha/<id6>` `` in `## Child IPDs` linting conforming when `alpha` is present (acceptance step 4); IPD-S408 reporting `unavailable` as info (not `child-unauthored`) when `alpha` is absent (acceptance step 4); IPD-S408 refusing `undeclared-peer` and `ambiguous-peer`; coverage-gate payload/readiness recognizing work assigned to a qualified child row (D3); `aw ipd board` displaying qualified peer children and their ref status; and `aw ipd execute-set --plan-only` displaying qualified peer children while scheduling zero local execution lanes for them (R5.2). Run `python3 -m pytest tests/test_federation_orchestrator.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_orchestrator.py` pass with 0 failures and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` is the single definition of the typed orchestrator row grammar (`- [ ] E-NN CONFIRM <child-id6> REACHED <status>`), strictly anchored by `orch_row_pattern`.
- `agent_workflows/orchestrator_readiness.py::review_readiness` owns IPD-S408 (`CODE_CHILD_UNAUTHORED`, `CODE_ROW_NONCONFORMING`, and coverage conditions) and `ReviewReadiness.notes` already carries non-blocking informational notes alongside blocking `findings`.
- `agent_workflows/ipd_set_plan.py` parses `## Child IPDs, sequence, and dependencies` via `parse_child_table` and compiles an immutable `execution-plan.json` manifest; local Set membership lives strictly in the current repository (D3).
- `agent_workflows/cli.py::_run_plans` serves `aw ipd board` for human, `--json`, and `--agent` outputs.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Architecture | `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` matches only bare artifact IDs, causing any qualified `CONFIRM <name>/<id6> REACHED <status>` row to fail `IPD-S407` / `orchestrator-row-nonconforming`. |
| F-02 | High | Medium | Correctness | `agent_workflows/orchestrator_readiness.py` looks up `## Child IPDs` rows exclusively in the local repository, reporting sibling-repo children as `child-unauthored` (IPD-S408 error) instead of resolving them through the federated resolver and emitting info on `unavailable` peers. |
| F-03 | Medium | Low | Usability / Safety | `aw ipd board` and `aw ipd execute-set` have no visibility into qualified peer children and must explicitly distinguish read-only remote children from local runnable lanes (R5.2, R4.6). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Row["Orchestrator ## Child IPDs row or CONFIRM line"] --> Kind{"Contains <name>/ qualifier?"}
    Kind -->|No| Local["Existing local-Set check (unchanged)"]
    Kind -->|Yes| Decl{"<name> in tracked federation.peers?"}
    Decl -->|No| ErrUndec["IPD-S408 error: undeclared-peer (D1)"]
    Decl -->|Yes| Res["federation.resolve_peer + inventory_peer_at_ref (D6)"]
    Res --> Status{"Peer status"}
    Status -->|unavailable| Info["IPD-S408 info note (not child-unauthored); board/execute-set show unavailable"]
    Status -->|ambiguous-peer| ErrAmbig["IPD-S408 error: ambiguous-peer (D5)"]
    Status -->|resolved| Exists{"Child ID in peer ref inventory?"}
    Exists -->|No| ErrUnauth["IPD-S408 error: child-unauthored"]
    Exists -->|Yes| Ok["Conforming; coverage gate counts assigned work (D3); board/execute-set show peer status (read-only)"]
```

1. **`agent_workflows/ipd_lint.py` (Remediation Risk: Low):** Extend `ORCH_ROW_GRAMMAR` and child-table ID parsing to accept optional `<name>/` qualifiers while preserving strict anchors.
2. **`agent_workflows/orchestrator_readiness.py` (Remediation Risk: Medium):** Resolve qualified child rows through `federation.py` for IPD-S408, emit info on `unavailable` peers, refuse `undeclared-peer` and `ambiguous-peer`, and count work assigned to qualified rows as covered.
3. **`agent_workflows/plans.py` and `agent_workflows/cli.py` (Remediation Risk: Low):** Render qualified peer children with peer status in `aw ipd board`.
4. **`agent_workflows/ipd_set_plan.py` and `agent_workflows/ipd_set_executor.py` (Remediation Risk: Medium):** Track qualified peer children as read-only external gates in `aw ipd execute-set`, displaying peer status and never scheduling them locally.
5. **`tests/test_federation_orchestrator.py` (Remediation Risk: Low):** Add behavioral tests covering lint, IPD-S408, coverage, board, and execute-set.

## Deferred / out of scope (with reason)

- Runner orchestrator retirement gating (`RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` and `RETIRE_REFUSED_PEER_UNAVAILABLE` in `runner_shared.py::evaluate_set_retirement` and `decide_orchestrator_dispatch`): owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59
- Multi-project `aw attention --federation`: owned by Order 05 (`46gay-suz87`).
  - Carrier: 46gay-suz87
- Shared cross-repository Set namespaces: explicitly rejected by D3 (Sets live in exactly one repository; the only cross-repository link is an explicit qualified row).
  - Carrier-Declined: backlog 41gun-meg27 D3 establishes that Sets are strictly per-repository.

## Scope check

- Over-scope: none. Declared `scope_paths` contain 7 concrete files (within the 8-path `IPD-Z603` bound) dedicated to orchestrator lint, readiness/coverage, board, and execute-set.
- Under-scope: none. Every requirement of R5.1, R5.2, and D3's lint/coverage halves is owned here; runner retirement is owned by Order 06 (`71nib-dif59`).

## Required tests / validation

- `python3 -m pytest tests/test_federation_orchestrator.py` with 0 failures.
- `python3 -m pytest tests/test_ipd_lint.py` confirming zero regression in local orchestrator lint rules.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Orchestrator row syntax documentation in `.aw/records/plans/README.md` and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No open questions. Backlog `41gun-meg27` requirements R5.1, R5.2, and decisions D1, D3, D5, and D6 define the exact row format (`CONFIRM <name>/<id6> REACHED <status>`), `unavailable`-as-info behavior, coverage-gate equivalence, and read-only board/execute-set display.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "row_grammar or child_table"` confirming qualified `CONFIRM alpha/<id6> REACHED executed` rows and `` `alpha/<id6>` `` table cells pass `IPD-S407` while trailing prose or malformed qualifiers fail. Code path: `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "s408 or coverage"` confirming IPD-S408 passes when the peer child exists at the peer ref, emits info (not `child-unauthored`) when the peer is `unavailable`, fails on `undeclared-peer` and `ambiguous-peer`, and counts work assigned to a qualified child row as covered. Code path: `agent_workflows/orchestrator_readiness.py::review_readiness` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "ipd_board"` confirming `aw ipd board` displays qualified peer children with peer name and ref status (and `unavailable` when absent) in human and JSON modes. Code path: `agent_workflows/plans.py` and `agent_workflows/cli.py::_run_plans` (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "execute_set"` confirming `aw ipd execute-set <setid> --plan-only` displays qualified peer children with peer status, emits zero runnable local lanes for them, and leaves the peer repository unmodified. Code path: `agent_workflows/ipd_set_plan.py` and `agent_workflows/ipd_set_executor.py` (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_orchestrator.py tests/test_ipd_lint.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_orchestrator.py` (created by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 92zed-meq66 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/ipd_lint.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`, `agent_workflows/cli.py`, and `tests/test_federation_orchestrator.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 92zed-meq66 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 92zed-meq66 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

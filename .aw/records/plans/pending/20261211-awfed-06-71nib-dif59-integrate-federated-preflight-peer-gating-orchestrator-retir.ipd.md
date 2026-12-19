---
id: 71nib-dif59
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/71nib-dif59.jsonl; use `aw show 71nib-dif59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate federated preflight, peer gating, orchestrator retirement, and run-start report across runners

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Integrate project-qualified dependencies, peer-ref satisfaction gating, the justified `--allow-unavailable-peers` run-scoped override, federated orchestrator retirement refusals, and run-start qualified-dependency reporting into `agent_workflows/runner_shared.py` and all host runners (`oc`, `agy`, `codex`, `kiro`) with identical outcomes across hosts (open backlog item `41gun-meg27`, requirements R4.4, R4.6, R7.1, and decisions D3, D6, D7, and D12). This Implementation Plan Document (IPD) is Order 06 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Orders 04 (`92zed-meq66`) and 05 (`46gay-suz87`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Federated dependency preflight, peer-ref satisfaction, and D7 override

- [ ] E-01 Update `agent_workflows/runner_shared.py` (`_read_item_dependencies`, `parse_dependency_token`, `preflight_dependency_findings`, `enforce_dependency_preflight`, `edge_satisfied`, and `dependency_status_detailed`) to accept project-qualified edges (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, and Set targets per `OQ-02`). At preflight, fail closed before any host session starts on `undeclared-peer` and `ambiguous-peer` (D1, D5), while allowing `unavailable` peers through preflight so per-item dispatch holds only the affected dependent item. At dispatch (`edge_satisfied` / `dependency_status_detailed`), evaluate qualified edges exclusively at the peer's integration ref via `federation.resolve_peer` + `federation.inventory_peer_at_ref` (D6 / `OQ-01`, never the peer's working tree, never mutating the peer per R4.6), leaving unqualified local edges governed by the existing 2026-09-19 on-disk authority ruling. When a peer resolves `unavailable`, block the dependent item with reason `peer-unavailable:<name>` unless the run carries a non-empty `allow_unavailable_peers` justification (D7).
  - Depends on: none
  - Expected outcome: Unqualified local edges behave identically to today; a qualified edge to an absent peer holds only the dependent item with reason `peer-unavailable:<name>`; a qualified edge is satisfied only when the peer target reaches the required bucket/status at the peer integration ref; and zero files change in any peer repository.
  - Execution state: pending

- [ ] E-02 Add the run-scoped `--allow-unavailable-peers '<why>'` flag to the shared runner CLI option registry in `agent_workflows/runner_shared.py` (modeled directly on `--allow-uncovered-orchestrator-work`), requiring a non-empty justification string (refusing empty or whitespace-only values with a clear error before starting any run, D7), persisting the justification in run state (`state["options"]["allow_unavailable_peers"]`) and run records, and updating `agent_workflows/run_viewer.py` so `aw runs` displays the recorded `allow_unavailable_peers` justification visibly (D7).
  - Depends on: E-01
  - Expected outcome: Passing `--allow-unavailable-peers 'contractor mirror offline'` releases items blocked only on `peer-unavailable:<name>` and records the justification in `aw runs`; passing `--allow-unavailable-peers` without a justification or with an empty string fails closed before starting.
  - Execution state: pending

### Task group 2: Federated orchestrator retirement and run-start report

- [ ] E-03 Update `agent_workflows/runner_shared.py` (`evaluate_set_retirement`, `decide_orchestrator_dispatch`, `RETIRE_REFUSED_*`, `ORCH_REASON_*`, and `_ORCH_REASON_TEXT`) so orchestrator retirement checks BOTH every local child (terminal on disk, preserving existing local retirement rules) AND every qualified child row (`CONFIRM <name>/<id6> REACHED <status>` or qualified Id cell in `## Child IPDs`) at the peer's integration ref (D3, D6). Add typed refusal reasons `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED = "peer-children-unfinished"` and `RETIRE_REFUSED_PEER_UNAVAILABLE = "peer-unavailable"` alongside matching `ORCH_REASON_PEER_CHILDREN_UNFINISHED` and `ORCH_REASON_PEER_UNAVAILABLE` entries in `_ORCH_REASON_TEXT`, naming the specific blocking peer row(s). Retire the orchestrator only when every local child is terminal AND every qualified row's target has reached its required status at the peer integration ref.
  - Depends on: E-01
  - Expected outcome: An orchestrator in `beta` with a qualified child row referencing `alpha/<id6>` is refused retirement with `peer-children-unfinished` while the `alpha` child is pending at `alpha`'s integration ref, refused with `peer-unavailable` when `alpha` is absent, and retired once the `alpha` child is `executed` at `alpha`'s integration ref.
  - Execution state: pending

- [ ] E-04 Add the run-start qualified-dependency report in `agent_workflows/runner_shared.py` (R7.1) and verify all host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) invoke the single shared preflight, satisfaction, retirement, override, and run-start report paths with zero duplicated logic (D12). At run start, when queued items declare one or more qualified dependencies, print each qualified dependency with its peer federation name, resolution status (`resolved` | `unavailable` | `ambiguous-peer`), integration ref name, and commit hash (D6, R7.1).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Both `aw oc run` and `aw agy run` (as well as `codex` and `kiro`) print the run-start qualified-dependency report showing peer status, ref name, and commit hash, and execute identical preflight, hold, release, and retirement logic through `runner_shared`.
  - Execution state: pending

### Task group 3: Cross-host behavioral tests and type check

- [ ] E-05 Author `tests/test_federation_runners.py` driving real runner preflight, dispatch, retirement, override, and run-start report paths across BOTH `aw oc run` and `aw agy run` (D12) covering: holding a dependent item with `peer-unavailable:alpha` when `alpha` is absent and releasing it when `alpha`'s plan is executed at the peer integration ref with zero changes to `alpha` (`git -C alpha status --porcelain` empty and `git -C alpha log` unchanged, acceptance steps 6 and 15); identical outcomes across `oc` and `agy` hosts (D12, acceptance step 15); working-tree move in `alpha` leaving the edge unsatisfied until committed at `alpha`'s integration ref with provenance naming ref and commit hash (acceptance step 12); orchestrator retirement refusing with `peer-children-unfinished` and `peer-unavailable`, then retiring once executed at `alpha`'s integration ref (D3, acceptance step 11); `--allow-unavailable-peers '<why>'` releasing a held item and surfacing the justification in `aw runs`, while empty justification is refused (D7, acceptance step 14); and run-start report output (R7.1). Run `python3 -m pytest tests/test_federation_runners.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_runners.py` pass with 0 failures across both `oc` and `agy` host entry points, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` already delegate `enforce_dependency_preflight` and `dependency_status_detailed` to `agent_workflows/runner_shared.py`, satisfying D12's single-implementation goal while still requiring dual-host parity tests (`aw oc run` and `aw agy run`).
- `agent_workflows/runner_shared.py` maintains two distinct orchestrator refusal vocabularies: `RETIRE_REFUSED_*` (from `evaluate_set_retirement`) and `ORCH_REASON_*` + `_ORCH_REASON_TEXT` (translated by `decide_orchestrator_dispatch`). Adding `peer-children-unfinished` and `peer-unavailable` requires updating both vocabularies and `_ORCH_REASON_TEXT` together.
- `agent_workflows/runner_shared.py` registers `--allow-uncovered-orchestrator-work` as a non-empty string override option persisted in `state["options"]`; `--allow-unavailable-peers` follows the exact same precedent (D7).
- Local unqualified `executed:` edges remain governed strictly by the 2026-09-19 on-disk directory authority ruling inside `runner_shared.edge_satisfied`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/runner_shared.py::edge_satisfied` and `dependency_status_detailed` look up every dependency target locally on disk, rejecting or mis-blocking qualified cross-repository edges and lacking `peer-unavailable:<name>` gating. |
| F-02 | High | Medium | Correctness | `agent_workflows/runner_shared.py::evaluate_set_retirement` and `decide_orchestrator_dispatch` ignore qualified remote child rows, risking premature orchestrator retirement while a sibling-repository child is still pending or absent (D3). |
| F-03 | Medium | Low | Operations | Neither `--allow-unavailable-peers '<why>'` (D7) nor the run-start qualified-dependency provenance report (R7.1) exists in `runner_shared.py` or `run_viewer.py`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Start["aw oc|agy|codex|kiro run"] --> Preflight["runner_shared.enforce_dependency_preflight"]
    Preflight --> Bad{"undeclared-peer or ambiguous-peer?"}
    Bad -->|Yes| Abort["Fail closed before any host session starts"]
    Bad -->|No| Report["Print run-start report: qualified deps, peer status, ref, commit (R7.1)"]
    Report --> Dispatch["Per-item dependency_status_detailed / edge_satisfied"]
    Dispatch --> Peer{"Qualified edge?"}
    Peer -->|No| Local["Local 2026-09-19 on-disk check (unchanged)"]
    Peer -->|Yes| RefCheck["Read peer integration ref (D6, read-only)"]
    RefCheck --> PState{"Peer status"}
    PState -->|unavailable| Override{"--allow-unavailable-peers '<why>' set?"}
    Override -->|Yes| Allow["Release item; justification recorded in aw runs (D7)"]
    Override -->|No| Hold["Block item with reason peer-unavailable:<name>"]
    PState -->|resolved| Sat{"Target meets condition at ref?"}
    Sat -->|Yes| Allow
    Sat -->|No| Wait["Block item as unsatisfied"]
```

1. **`agent_workflows/runner_shared.py` (dependency preflight & satisfaction) (Remediation Risk: Medium):** Support qualified edges in preflight, `edge_satisfied`, and `dependency_status_detailed`, reading peers at their integration ref and blocking unavailable peers with `peer-unavailable:<name>`.
2. **`agent_workflows/runner_shared.py` and `agent_workflows/run_viewer.py` (D7 override) (Remediation Risk: Low):** Add `--allow-unavailable-peers '<why>'` with mandatory justification validation, state persistence, and `aw runs` visibility.
3. **`agent_workflows/runner_shared.py` (D3 orchestrator retirement & R7.1 report) (Remediation Risk: Medium):** Add `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` / `RETIRE_REFUSED_PEER_UNAVAILABLE` + `ORCH_REASON_*` translations and print the run-start qualified-dependency report.
4. **`agent_workflows/runners/{oc,agy,codex,kiro}.py` (Remediation Risk: Low):** Ensure all host drivers forward shared runner options and route through the single shared `runner_shared` implementation.
5. **`tests/test_federation_runners.py` (Remediation Risk: Low):** Add dual-host (`aw oc run` and `aw agy run`) behavioral tests covering acceptance steps 6, 11, 12, 14, and 15.

## Deferred / out of scope (with reason)

- Core peer resolver and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
- Orchestrator lint, IPD-S408, coverage gate, `aw ipd board`, and `aw ipd execute-set`: owned by Order 04 (`92zed-meq66`).
  - Carrier: 92zed-meq66
- Whole-Set 16-step live scratch acceptance run, documentation, normative spec, and dual-tier (`pytest` + `make test-all`) verification: owned by Order 07 (`99boc-jij54`).
  - Carrier: 99boc-jij54

## Scope check

- Over-scope: none. Declared `scope_paths` contain 7 concrete files (within the 8-path `IPD-Z603` bound) dedicated to runner integration and dual-host tests.
- Under-scope: none. Every runtime runner requirement of R4.4, R4.6, R7.1, D3 (retirement), D6 (provenance), D7 (`--allow-unavailable-peers`), and D12 (single shared implementation + both-host parity) is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_runners.py` with 0 failures (verifying both `aw oc run` and `aw agy run`).
- `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_runner_shared.py` confirming zero regression in existing local runner and retirement behavior.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Runner flag documentation (`--allow-unavailable-peers`), shell completions (`agent_workflows/completion.py`), and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No independent open questions. Per the 2026-12-19 maintainer resolution of `OQ-01` in Order 01 (`43rup-tad23`): use the refined remote-first ref rule (`federation.ref` > `origin/HEAD` -> `origin/main` with no silent local fallback when a remote exists > zero-remote local `refs/heads/main`/`master` fallback), keep all runner federation paths strictly read-only with no `--fetch-peers` flag in v1, and include a read-only local-ahead hint when a remote-tracking ref is behind local `main`/`master`. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "preflight or peer_unavailable or ref_authority"` confirming `undeclared-peer` and `ambiguous-peer` fail preflight before any host session starts, absent peer blocks with `peer-unavailable:alpha`, working-tree moves in `alpha` do not satisfy the edge, committing at `alpha`'s integration ref releases the item, and `git -C alpha status --porcelain` plus `git -C alpha log` stay unchanged. Code path: `agent_workflows/runner_shared.py::enforce_dependency_preflight`, `edge_satisfied`, and `dependency_status_detailed` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "allow_unavailable_peers"` confirming `--allow-unavailable-peers '<why>'` releases a held item and displays the justification in `aw runs`, while omitting or emptying the justification fails closed. Code path: `agent_workflows/runner_shared.py` option registration and `agent_workflows/run_viewer.py` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "retirement"` confirming orchestrator retirement refuses with `peer-children-unfinished` when the peer child is pending, refuses with `peer-unavailable` when the peer is absent, and retires once the peer child is `executed` at the peer integration ref. Code path: `agent_workflows/runner_shared.py::evaluate_set_retirement` and `decide_orchestrator_dispatch` (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "run_start_report or both_hosts"` confirming run-start output prints each qualified dependency with peer status, ref name, and commit hash, and both `aw oc run` and `aw agy run` produce identical hold/release outcomes. Code path: `agent_workflows/runner_shared.py` and `agent_workflows/runners/{oc,agy,codex,kiro}.py` (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_runners.py tests/test_orchestrator_retirement.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_runners.py` (created by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 71nib-dif59 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none (follows `OQ-01` resolution from Order 01 `43rup-tad23`).
2. Scope fence: declared `scope_paths` are `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/run_viewer.py`, and `tests/test_federation_runners.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 71nib-dif59 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 71nib-dif59 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

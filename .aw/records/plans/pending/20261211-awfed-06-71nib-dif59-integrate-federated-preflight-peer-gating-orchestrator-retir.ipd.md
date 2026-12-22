---
id: 71nib-dif59
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/71nib-dif59.jsonl; use `aw show 71nib-dif59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate federated preflight, peer gating, orchestrator retirement, and run-start report across runners

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Integrate project-qualified dependencies, peer-ref satisfaction gating, the justified `--allow-unavailable-peers` run-scoped override, federated orchestrator retirement refusals, and run-start qualified-dependency reporting into `agent_workflows/runner_shared.py`, `agent_workflows/run_viewer.py`, and all host runners (`oc`, `agy`, `codex`, `kiro`) with identical outcomes across hosts (backlog item `41gun-meg27`, requirements R4.4, R4.6, R7.1, and decisions D1, D2, D3, D5, D6, D7, D9, and D12). This Implementation Plan Document (IPD) is Order 06 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Orders 04 (`92zed-meq66`) and 05 (`46gay-suz87`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Federated dependency preflight, peer-ref satisfaction, and D7 override

- [x] E-01 Update `agent_workflows/runner_shared.py` (`_read_item_dependencies`, `parse_dependency_token`, `preflight_dependency_findings`, `enforce_dependency_preflight`, `edge_satisfied`, `dependency_status_detailed`, `dependency_depth`, and `cascade_dependency_blocked`, keeping every new first-party import function-local per `runner_shared`'s module-level import convention) to accept project-qualified edges (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, and resolved `OQ-02` Set targets `executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`). At preflight (`preflight_dependency_findings` / `enforce_dependency_preflight`), fail closed before any host session starts on `RULE_IPD_DEP_UNDECLARED_PEER` and `RULE_IPD_DEP_AMBIGUOUS_PEER` (alongside existing static errors, D1, D5), while filtering non-blocking `RULE_IPD_DEP_PEER_UNAVAILABLE` and `RULE_IPD_DEP_SELF_QUALIFIED` warnings out of preflight aborts so per-item dispatch holds only the affected dependent item. At dispatch (`edge_satisfied` / `dependency_status_detailed`): (a) normalize self-qualified edges via `ipd_schema.normalize_self_qualified` to the existing local 2026-09-19 on-disk authority branch (D9); (b) evaluate local and peer Set targets per resolved `OQ-02` Option 1 (`executed:` satisfied when the Order-00 orchestrator is in `plans/executed/`, or every child plan when no orchestrator exists; `exists:set:` when at least one plan in `<setid>` exists); (c) evaluate qualified peer edges exclusively at the peer's integration ref via `federation.resolve_peer` + `federation.inventory_peer_at_ref` (D6 / `OQ-01`, never the peer's working tree, never mutating the peer per R4.6, with `executed:` requiring `bucket == "executed"` for execute turns and existing review relaxation for review turns); (d) when a declared peer resolves `unavailable`, block the dependent item with reason prefix `peer-unavailable:<name>` unless `state["options"].get("allow_unavailable_peers")` carries a non-empty justification (D7, never waiving `undeclared-peer` or `ambiguous-peer`); (e) guard local `_findings_block_reason(repo, target)` in `dependency_status_detailed` to local artifact edges only (`edge.project is None and not edge.is_set_target`), preventing colliding peer IDs from triggering false local review-finding blocks (D2); and (f) treat qualified peer edges and Set targets as external to the local queue `by_id` in `dependency_depth` and `cascade_dependency_blocked` so colliding IDs never create phantom local queue dependencies or cascades (D2).
  - Depends on: none
  - Expected outcome: Unqualified local edges behave identically to today; `undeclared-peer` and `ambiguous-peer` fail preflight while `unavailable` passes preflight and holds only the affected dependent item with `peer-unavailable:<name>`; qualified artifact and Set targets evaluate exclusively at the peer integration ref without D2 local-ID bleed; and zero files change in any peer repository.
  - Execution state: performed

- [x] E-02 Register the run-scoped `--allow-unavailable-peers` option as a `RunPolicyFlag(flag="--allow-unavailable-peers", dest="allow_unavailable_peers", kind="str", implemented=True, owner="runner_shared.edge_satisfied", ...)` in `agent_workflows/runner_shared.py` (modeled directly on `--allow-uncovered-orchestrator-work`), validate that any supplied value is non-empty after stripping (failing closed with `DriverError` / exit 2 before starting any run when omitted, empty, or whitespace-only, D7), persist it in `state["options"]["allow_unavailable_peers"]` and record override events when it waives a `peer-unavailable:<name>` hold, and update `agent_workflows/run_viewer.py` (`RunSummary`, `load_run_summary`, `format_run_human`, and JSON/`--agent` serialization) so `aw runs` visibly displays the recorded `allow_unavailable_peers` justification across human, JSON, and `--agent` outputs (D7).
  - Depends on: E-01
  - Expected outcome: Passing `--allow-unavailable-peers 'contractor mirror offline'` releases items blocked only on `peer-unavailable:<name>` and surfaces the justification visibly in `aw runs` (human, JSON, and `--agent`); passing `--allow-unavailable-peers` with an empty or whitespace-only string fails closed before starting.
  - Execution state: performed

### Task group 2: Federated orchestrator retirement and run-start report

- [x] E-03 Update `agent_workflows/runner_shared.py` (`evaluate_set_retirement`, `decide_orchestrator_dispatch`, `RETIRE_REFUSED_*`, `ORCH_REASON_*`, and `_ORCH_REASON_TEXT`) so orchestrator retirement checks BOTH every local child (terminal on disk, preserving existing local retirement rules) AND every qualified child row (`DeclaredChildRow` with `row.project is not None` from Order 04 `92zed-meq66`, passing `ignore_qualified=True` to `find_unauthored_child_rows` and allowing orchestrators whose children include qualified peer rows without falsely failing `no-children`) at the peer's integration ref (D3, D6). Add typed refusal constants `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED = "peer-children-unfinished"` and `RETIRE_REFUSED_PEER_UNAVAILABLE = "peer-unavailable"` alongside `ORCH_REASON_PEER_CHILDREN_UNFINISHED = "peer-children-unfinished"` and `ORCH_REASON_PEER_UNAVAILABLE = "peer-unavailable"` in `_ORCH_REASON_TEXT`, naming the specific blocking peer row(s) and current status/reason. For each qualified row: verify tracked `federation.peers` first; resolve via `federation.resolve_peer` (returning `RETIRE_REFUSED_PEER_UNAVAILABLE` if `unavailable` or `ambiguous-peer`); inspect `federation.inventory_peer_at_ref` (returning `RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS` if the ID is absent at the peer ref, or `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` if not at the required status from the matching `CONFIRM` row, defaulting to `executed`). In `decide_orchestrator_dispatch`, map BOTH `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` and `RETIRE_REFUSED_PEER_UNAVAILABLE` to `ORCH_DISPATCH_TERMINATE` (never `RECONSIDER`, because a local run never mutates peer repos and cannot advance a peer child, preventing spin loops). Retire the orchestrator only when every local child is terminal AND every qualified row's target has reached its required status at the peer integration ref.
  - Depends on: E-01
  - Expected outcome: An orchestrator in `beta` with a qualified child row referencing `alpha/<id6>` terminates retirement cleanly with `peer-children-unfinished` while the `alpha` child is pending at `alpha`'s integration ref, terminates with `peer-unavailable` when `alpha` is absent, and retires once the `alpha` child is `executed` at `alpha`'s integration ref.
  - Execution state: performed

- [x] E-04 Add `format_qualified_dependency_report` (proposed) / `emit_run_start_qualified_dependencies` (proposed) in `agent_workflows/runner_shared.py` (invoked once inside `initialize_run_core` after preflight passes whenever queued items declare one or more qualified dependencies, silent otherwise, R7.1) and wire/verify all four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) so every host forwards `--allow-unavailable-peers` and invokes the single shared preflight, satisfaction, retirement, override, and run-start report paths with zero duplicated logic (D12). At run start, print each qualified dependency with its peer federation name, resolution status (`resolved` | `unavailable` | `ambiguous-peer`), integration ref name, commit hash, and `local_ahead_hint` when present (D6, resolved `OQ-01`, R7.1).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Both `aw oc run` and `aw agy run` (as well as `codex` and `kiro`) print the run-start qualified-dependency report showing peer status, ref name, commit hash, and any `local_ahead_hint`, and execute identical preflight, hold, release, override, and retirement logic through `runner_shared`.
  - Execution state: performed

### Task group 3: Cross-host behavioral tests and type check

- [x] E-05 Author `tests/test_federation_runners.py` driving real runner preflight, dispatch, retirement, override, and run-start report paths across BOTH `aw oc run` and `aw agy run` (D12) covering: preflight failing on `undeclared-peer` and `ambiguous-peer` while letting `unavailable` reach dispatch; holding a dependent item with `peer-unavailable:alpha` when `alpha` is absent and releasing it when `alpha`'s plan is executed at the peer integration ref with zero changes to `alpha` (`git -C alpha status --porcelain` empty and `git -C alpha log` unchanged, acceptance steps 6 and 15); identical outcomes across `oc` and `agy` hosts (D12, acceptance step 15); working-tree move in `alpha` leaving the edge unsatisfied until committed at `alpha`'s integration ref with provenance naming ref, commit hash, and `local_ahead_hint` (acceptance step 12); resolved `OQ-02` Set targets (`executed:<name>/set/<setid>`, `exists:set:<name>/set/<setid>`); D2 `id6` collision between local and peer confirming zero false local review-finding blocks or phantom queue depth/cascades; orchestrator retirement terminating cleanly with `peer-children-unfinished` and `peer-unavailable`, then retiring once executed at `alpha`'s integration ref (D3, acceptance step 11); `--allow-unavailable-peers '<why>'` releasing a held item and surfacing the justification in `aw runs` (human, JSON, `--agent`), while empty/whitespace justification is refused (D7, acceptance step 14); and run-start report output (R7.1). Run `python3 -m pytest tests/test_federation_runners.py tests/test_orchestrator_retirement.py tests/test_orchestrator_refusal_reason_translation.py tests/test_runner_shared.py tests/test_runner_peer_dependency.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_runners.py` and the four runner/retirement regression suites pass with 0 failures across both `oc` and `agy` host entry points, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` already delegate `enforce_dependency_preflight`, `edge_satisfied`, `dependency_status_detailed`, and `decide_orchestrator_dispatch` to `agent_workflows/runner_shared.py`, satisfying D12's single-implementation goal while still requiring dual-host parity tests (`aw oc run` and `aw agy run`).
- `agent_workflows/runner_shared.py` restricts module-level first-party imports to `{render_stream, runner_profiles}` by reviewed convention; all new imports (`federation`, `ipd_schema`, `project_schema`) must remain function-local.
- `agent_workflows/runner_shared.py` maintains two distinct orchestrator refusal vocabularies: `RETIRE_REFUSED_*` (from `evaluate_set_retirement`) and `ORCH_REASON_*` + `_ORCH_REASON_TEXT` (translated by `decide_orchestrator_dispatch`); peer refusals must map to `ORCH_DISPATCH_TERMINATE` (never `RECONSIDER`) because a local run never modifies peer repositories.
- `agent_workflows/runner_shared.py` registers `--allow-uncovered-orchestrator-work` as a `RunPolicyFlag(kind="str")` persisted in `state["options"]`; `--allow-unavailable-peers` follows the exact same precedent (D7), and `agent_workflows/run_viewer.py` (`RunSummary`, `load_run_summary`, `format_run_human`) surfaces it in `aw runs`.
- Local unqualified `executed:` edges remain governed strictly by the 2026-09-19 on-disk directory authority ruling inside `runner_shared.edge_satisfied`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/runner_shared.py::enforce_dependency_preflight`, `edge_satisfied`, `dependency_status_detailed`, `dependency_depth`, and `cascade_dependency_blocked` assume local-only bare `id6` targets, causing preflight to abort on `unavailable` warnings, colliding peer IDs to trigger local review-finding or queue-cascade bugs, and qualified edges to lack `peer-unavailable:<name>` gating. |
| F-02 | High | Medium | Correctness | `agent_workflows/runner_shared.py::evaluate_set_retirement` and `decide_orchestrator_dispatch` have no `peer-children-unfinished` or `peer-unavailable` federated child-row retirement checks (D3). |
| F-03 | Medium | Low | Operations | Neither `--allow-unavailable-peers '<why>'` (D7) nor the run-start qualified-dependency provenance report (R7.1) exists in `agent_workflows/runner_shared.py` or `agent_workflows/run_viewer.py`. |

## Proposed changes (ordered, validatable)

### Federated runner entities and dispatch flow

```mermaid
erDiagram
    HOST_DRIVERS ||--|| RUNNER_SHARED : delegates_to
    RUNNER_SHARED ||--|| RUN_POLICY_FLAG : registers_allow_unavailable_peers
    RUNNER_SHARED ||--|| CHECK_ENGINE : runs_static_preflight
    RUNNER_SHARED ||--|| FEDERATION_RESOLVER : evaluates_peer_edges_and_rows
    FEDERATION_RESOLVER ||--o{ PEER_INVENTORY : reads_at_ref
    RUNNER_SHARED ||--|| ORCHESTRATOR_DISPATCH : translates_peer_refusals
    RUNNER_SHARED ||--|| RUN_STATE : persists_override_and_report
    RUN_VIEWER ||--|| RUN_STATE : displays_override_in_aw_runs
```

```mermaid
flowchart TD
    Start["aw oc|agy|codex|kiro run"] --> FlagCheck{"--allow-unavailable-peers empty?"}
    FlagCheck -->|Yes| AbortFlag["Fail closed exit 2 before run starts (D7)"]
    FlagCheck -->|No| Preflight["runner_shared.enforce_dependency_preflight (filter unavailable/self-qualified warnings)"]
    Preflight --> Bad{"undeclared-peer, ambiguous-peer, or static error?"}
    Bad -->|Yes| Abort["Fail closed before any host session starts"]
    Bad -->|No| Report["initialize_run_core: print run-start report (peer status, ref, commit, local_ahead_hint, R7.1)"]
    Report --> Dispatch["Per-item dependency_status_detailed / edge_satisfied"]
    Dispatch --> Peer{"Qualified edge?"}
    Peer -->|No| Local["Local 2026-09-19 on-disk check + local findings gate (unchanged)"]
    Peer -->|Yes| RefCheck["Read peer integration ref (D6 / OQ-01, read-only; no local findings bleed)"]
    RefCheck --> PState{"Peer status"}
    PState -->|unavailable| Override{"--allow-unavailable-peers '<why>' set?"}
    Override -->|Yes| Allow["Release item; justification recorded in state & aw runs (D7)"]
    Override -->|No| Hold["Block item with reason peer-unavailable:<name>"]
    PState -->|resolved| Sat{"Artifact or OQ-02 Set target meets condition at ref?"}
    Sat -->|Yes| Allow
    Sat -->|No| Wait["Block item as unsatisfied"]
```

1. **`agent_workflows/runner_shared.py` (dependency preflight, satisfaction, and D2 isolation) (Remediation Risk: Medium):** Filter non-blocking `unavailable`/`self-qualified` warnings from preflight aborts while keeping `undeclared-peer`/`ambiguous-peer` fatal, evaluate qualified artifact and resolved `OQ-02` Set edges at the peer integration ref with `peer-unavailable:<name>` holds, and isolate peer/Set edges from local `_findings_block_reason`, `dependency_depth`, and `cascade_dependency_blocked`.
2. **`agent_workflows/runner_shared.py` and `agent_workflows/run_viewer.py` (D7 override) (Remediation Risk: Low):** Register `RunPolicyFlag("--allow-unavailable-peers")` with non-empty justification validation, persist in `state["options"]`, and surface visibly in `aw runs` (`RunSummary`, `load_run_summary`, `format_run_human`, JSON/`--agent`).
3. **`agent_workflows/runner_shared.py` (D3 orchestrator retirement & R7.1 report) (Remediation Risk: Medium):** Check qualified `DeclaredChildRow` entries in `evaluate_set_retirement`, add `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` / `RETIRE_REFUSED_PEER_UNAVAILABLE` + `ORCH_REASON_*` (`_ORCH_REASON_TEXT`, mapped to `ORCH_DISPATCH_TERMINATE`), and emit the run-start report (including `local_ahead_hint`) from `initialize_run_core`.
4. **`agent_workflows/runners/{oc,agy,codex,kiro}.py` (Remediation Risk: Low):** Verify and wire shared runner option forwarding and single `runner_shared` invocation across all four host drivers.
5. **`tests/test_federation_runners.py` (Remediation Risk: Low):** Add dual-host (`aw oc run` and `aw agy run`) behavioral tests covering acceptance steps 6, 11, 12, 14, and 15.

## Deferred / out of scope (with reason)

- Core peer resolver and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
  - Carrier-Evidence: .aw/records/plans/executed/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md
- Orchestrator lint, IPD-S408, coverage gate, `aw ipd board`, and `aw ipd execute-set`: owned by Order 04 (`92zed-meq66`).
  - Carrier: 92zed-meq66
  - Carrier-Evidence: .aw/records/plans/executed/20261211-awfed-04-92zed-meq66-support-qualified-orchestrator-child-rows-in-lint-coverage-b.ipd.md
- Whole-Set 16-step live scratch acceptance run, documentation, normative spec, and dual-tier (`pytest` + `make test-all`) verification: owned by Order 07 (`99boc-jij54`).
  - Carrier: 99boc-jij54

## Scope check

- Over-scope: none. Declared `scope_paths` contain 7 concrete files (within the 8-path `IPD-Z603` bound) dedicated to runner integration, `aw runs` override display, and dual-host tests.
- Under-scope: none. Every runtime runner requirement of R4.4, R4.6, R7.1, D2 (queue/findings isolation), D3 (retirement), D6 (provenance), D7 (`--allow-unavailable-peers`), resolved `OQ-01`/`OQ-02`, and D12 (single shared implementation + both-host parity) is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_runners.py` with 0 failures (verifying both `aw oc run` and `aw agy run`).
- `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_orchestrator_refusal_reason_translation.py tests/test_runner_shared.py tests/test_runner_peer_dependency.py` confirming zero regression in existing local runner and retirement behavior.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Runner flag documentation (`--allow-unavailable-peers`), shell completions (`agent_workflows/completion.py`), and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No independent open questions. Per the 2026-12-19 maintainer resolution of `OQ-01` in Order 01 (`43rup-tad23`): use the refined remote-first ref rule (`federation.ref` > `origin/HEAD` -> `origin/main` with no silent local fallback when a remote exists > zero-remote local `refs/heads/main`/`master` fallback), keep all runner federation paths strictly read-only with no `--fetch-peers` flag in v1, and include a read-only local-ahead hint when a remote-tracking ref is behind local `main`/`master`. Per the 2026-12-21 maintainer resolution of `OQ-02` in Order 03 (`88nir-mam44`): evaluate `executed:[<name>/]set/<setid>` via the Set's Order-00 orchestrator (or every child plan when no orchestrator exists) and `exists:set:[<name>/]set/<setid>` via presence of at least one plan in `<setid>`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "preflight or peer_unavailable or ref_authority or set_target or collision"` confirming `undeclared-peer` and `ambiguous-peer` fail preflight while `unavailable` passes preflight and blocks only the affected item with `peer-unavailable:alpha`, working-tree moves in `alpha` do not satisfy the edge, committing at `alpha`'s integration ref releases the item, resolved `OQ-02` Set targets evaluate accurately, D2 `id6` collisions cause zero false local review-finding blocks or phantom queue depth/cascades, and `git -C alpha status --porcelain` plus `git -C alpha log` stay unchanged. Code path: `agent_workflows/runner_shared.py::enforce_dependency_preflight`, `preflight_dependency_findings`, `edge_satisfied`, `dependency_status_detailed`, `dependency_depth`, and `cascade_dependency_blocked` (updated by E-01).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_runners.py -k "preflight or peer_unavailable or ref_authority or set_target or collision"` (with non-git `TMPDIR` because host `/tmp` tmpfs had 100% inodes used): `..... [100%] / NOTE: 8 tests were deselected by -m/-k and did not run ... / 0 unlisted slow tests / 5 passed in 4.07s` (exit 0).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "allow_unavailable_peers"` confirming `--allow-unavailable-peers '<why>'` releases a held item and displays the justification in `aw runs` across human, JSON, and `--agent` formats, while omitting or passing an empty/whitespace justification fails closed before starting. Code path: `agent_workflows/runner_shared.py` `RunPolicyFlag` registration and `agent_workflows/run_viewer.py::load_run_summary`, `format_run_human` (updated by E-02).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_runners.py -k "allow_unavailable_peers"` (with non-git `TMPDIR` because host `/tmp` tmpfs had 100% inodes used): `.. [100%] / NOTE: 11 tests were deselected by -m/-k and did not run ... / 0 unlisted slow tests / 2 passed in 4.09s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "retirement"` confirming orchestrator retirement terminates cleanly (`ORCH_DISPATCH_TERMINATE`, no spin) with `peer-children-unfinished` when the peer child is pending, terminates with `peer-unavailable` when the peer is absent, and retires once the peer child is `executed` at the peer integration ref (including an orchestrator with only qualified peer children). Code path: `agent_workflows/runner_shared.py::evaluate_set_retirement`, `decide_orchestrator_dispatch`, and `_ORCH_REASON_TEXT` (updated by E-03).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_runners.py -k "retirement"` (with non-git `TMPDIR` because host `/tmp` tmpfs had 100% inodes used): `.. [100%] / NOTE: 11 tests were deselected by -m/-k and did not run ... / 0 unlisted slow tests / 2 passed in 3.66s` (exit 0).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_runners.py -k "run_start_report or both_hosts"` confirming run-start output prints each qualified dependency with peer status, ref name, commit hash, and `local_ahead_hint` when present, and both `aw oc run` and `aw agy run` produce identical hold/release/override outcomes. Code path: `agent_workflows/runner_shared.py::initialize_run_core`, `format_qualified_dependency_report` (proposed), and `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py` (updated by E-04).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_runners.py -k "run_start_report or both_hosts"` (with non-git `TMPDIR` because host `/tmp` tmpfs had 100% inodes used): `.... [100%] / NOTE: 9 tests were deselected by -m/-k and did not run ... / 0 unlisted slow tests / 4 passed in 3.94s` (exit 0). Verified all four host drivers (`oc`, `agy`, `codex`, `kiro`) already register policy flags via `runner_shared.register_run_policy_flags` and invoke `runner_shared.initialize_run_core`, `enforce_dependency_preflight`, `edge_satisfied`, and `run_queue_core` with zero duplicated logic (no edits needed in the four host wrappers).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_runners.py tests/test_orchestrator_retirement.py tests/test_orchestrator_refusal_reason_translation.py tests/test_runner_shared.py tests/test_runner_peer_dependency.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_runners.py` (created by E-05).
  - Observed evidence: (1) `python3 -m pytest tests/test_federation_runners.py tests/test_orchestrator_retirement.py tests/test_orchestrator_refusal_reason_translation.py tests/test_runner_shared.py tests/test_runner_peer_dependency.py` (with non-git `TMPDIR`): `223 passed in 28.55s` (exit 0; 1 test deselected by default marker filter). (2) `python3 -m mypy agent_workflows`: `Success: no issues found in 252 source files` (exit 0). (3) Additional adjacent regression check (`tests/test_run_viewer.py tests/test_federation_core.py tests/test_federation_dependencies.py tests/test_federation_orchestrator.py tests/test_federation_attention.py tests/test_freeze_time_refusal.py`): `138 passed in 20.98s` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 71nib-dif59 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none (follows `OQ-01` resolution from Order 01 `43rup-tad23` and `OQ-02` resolution from Order 03 `88nir-mam44`).
2. Scope fence: declared `scope_paths` are `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/run_viewer.py`, and `tests/test_federation_runners.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 71nib-dif59 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 71nib-dif59 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

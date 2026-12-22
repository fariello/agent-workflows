---
id: 92zed-meq66
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/92zed-meq66.jsonl; use `aw show 92zed-meq66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support qualified orchestrator child rows in lint, coverage, board, and execute-set

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enable orchestrator plans to declare and track sibling-repository children via qualified `CONFIRM <name>/<id6> REACHED <status>` rows and qualified Id cells in `## Child IPDs`, update IPD-S408 readiness and coverage checks so qualified children resolve cleanly, and display qualified peer children in `aw ipd board` and `aw ipd execute-set` without ever executing them locally (backlog item `41gun-meg27`, requirements R5.1, R5.2, R4.6, and decisions D1, D3, D5, and D6). This Implementation Plan Document (IPD) is Order 04 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 03 (`88nir-mam44`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Qualified orchestrator row grammar, IPD-S408, and coverage recognition

- [x] E-01 Update `agent_workflows/ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `_ORCH_ROW_RE`, `_child_id6_index`, and `orchestrator_row_conformance`) and `agent_workflows/runner_shared.py` (`DeclaredChildRow`, `_extract_declared_id6_from_cell`, `parse_declared_child_rows`, `find_unauthored_child_rows`, and `PROBE_PROMPT_TEMPLATE`) to accept an optional `<federation-name>/` qualifier on the child ID in typed orchestrator checklist rows (`- [ ] E-NN CONFIRM <name>/<id6> REACHED <status>`) and in `## Child IPDs` Id cells (for example `` `acelm-website/99mu2h` ``), while keeping strict `^` and `$` anchors via `orch_row_pattern` and keeping unqualified local rows identical (R5.1). Keep `ORCH_ROW_GRAMMAR` as the existing 6-token tuple (preserving index 2 `" CONFIRM "`, index 3 rendered `"<child-id6>"`, and `render_orchestrator_row`) by embedding a non-capturing optional qualifier group inside token 3's regex fragment so `m.group(1)` (`E-NN`), `m.group(2)` (`[<name>/]<id6>`), and `m.group(3)` (`<status>`) stay unchanged. Validate `<name>` with `project_schema.validate_federation_name` and `<id6>` with `artifact_core.is_valid_artifact_id` in both `_child_id6_index` and `_extract_declared_id6_from_cell`, preserving the narrow backticked-token-or-whole-cell rule so prose words never forge an ID. Extend `DeclaredChildRow` with `project: str | None = None` (default `None` for backward compatibility), add `ignore_qualified: bool = False` on `find_unauthored_child_rows` (default `False` so `evaluate_set_retirement` continues failing safe until Order 06 `71nib-dif59` adds federated retirement gating, while `orchestrator_readiness.review_readiness` passes `ignore_qualified=True` and validates every qualified row explicitly), and update `PROBE_PROMPT_TEMPLATE` so work assigned to a qualified child `<name>/<id6>` or its table Order number counts as covered (D3).
  - Depends on: none
  - Expected outcome: An orchestrator containing `- [ ] E-01 CONFIRM alpha/<id6> REACHED executed` and a matching `` `alpha/<id6>` `` row in `## Child IPDs` conforms to `IPD-S407` (no `orchestrator-row-nonconforming`), parses into `DeclaredChildRow(order_token, id6, project="alpha")`, recognizes qualified child assignments in `PROBE_PROMPT_TEMPLATE`, keeps `evaluate_set_retirement` fail-safe until Order 06 lands, and refuses trailing prose or malformed qualifiers.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/orchestrator_readiness.py` (`_ALL_FINDING_CODES`, `REMEDIES`, `review_readiness`, `render_human`, and `run_coverage`) and `agent_workflows/ipd_lint.py` (`_merge_orchestrator_readiness` and `_ALWAYS_VISIBLE_ADVISORY_CODES`) to validate every qualified `DeclaredChildRow` (`row.project is not None`) while passing `ignore_qualified=True` to `runner_shared.find_unauthored_child_rows`. Add typed finding codes `CODE_PEER_UNDECLARED = "undeclared-peer"` and `CODE_PEER_AMBIGUOUS = "ambiguous-peer"` to `_ALL_FINDING_CODES` and `REMEDIES`. For each qualified row: (a) check declared membership in tracked `project.json` `federation.peers` FIRST, emitting `CODE_PEER_UNDECLARED` if undeclared (D1); (b) resolve the peer read-only via `federation.resolve_peer` and `federation.inventory_peer_at_ref` (D6, R4.6); (c) emit `CODE_PEER_AMBIGUOUS` naming candidates and the `local.json` pin remedy on `ambiguous-peer` (D5); (d) when the peer resolves `unavailable`, append an informational note (`peer-unavailable: <name>/<id6> ...`) to `notes` (NEVER `CODE_CHILD_UNAUTHORED`, leaving `ready=True` when no other findings exist, R5.1); and (e) when the peer resolves, look up `row.id6` in the peer's ref inventory (`artifact_type == "plans"`), emitting `CODE_CHILD_UNAUTHORED` if absent, `CODE_CHILD_TERMINAL` if `superseded`/`not-executed`, or `CODE_CHILD_STATUS` if `draft` (never running local `lint_file` against a peer's working tree per D6/R4.6). Pass `notes=tuple(notes)` in the returned `ReviewReadiness`, render `result.notes` in `render_human` even when `result.ready` is `True`, include `"notes": list(r.notes)` in `run_coverage`'s JSON/agent `orch_data`, and update `ipd_lint._merge_orchestrator_readiness` to emit every `ready_res.notes` entry as an always-visible advisory (registered in `_ALWAYS_VISIBLE_ADVISORY_CODES`) regardless of whether `ready_res.ready` is `True` or `False` so `aw ipd lint` prints `unavailable` peer children as info while preserving `DISPOSITION_CONFORMING` (exit 0).
  - Depends on: E-01
  - Expected outcome: IPD-S408 passes conforming for an orchestrator whose qualified peer child exists and is ready at the peer ref, emits a visible informational advisory (exit 0 in `aw ipd lint`, `notes` in `ReviewReadiness`, `render_human`, and `run_coverage`, never `child-unauthored`) when the declared peer is `unavailable`, fails on `undeclared-peer`, `ambiguous-peer`, missing peer child, or retired/draft peer child, and counts work assigned to a qualified child row as covered.
  - Execution state: performed

### Task group 2: `aw ipd board` and `aw ipd execute-set` peer child visibility

- [x] E-03 Update `agent_workflows/plans.py` (adding `PeerChildStatus` (proposed) and `resolve_orchestrator_peer_children(repo_root, orchestrator_path)` (proposed)) and `agent_workflows/cli.py` (`_run_plans` / `aw ipd board`) so that when an orchestrator on the board declares qualified child rows (`<name>/<id6>` via `runner_shared.parse_declared_child_rows`), `aw ipd board` resolves those peer children read-only via `federation.resolve_peer` and `federation.inventory_peer_at_ref` (checking tracked `federation.peers` first, caching per peer during the render, and omitting raw absolute `peer_root` paths from output). In human mode, render indented `[peer:<name>] <name>/<id6>` lines directly beneath that orchestrator's row showing peer status (`resolved`/`unavailable`/`undeclared-peer`/`ambiguous-peer`), target status at the integration ref, and ref/source provenance; in `--json` and `--agent` modes, attach an additive `"peer_children"` list on orchestrator rows that declare qualified children (omitted or empty without changing non-federated rows), keeping single-project boards without qualified rows byte-identical (R5.2).
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd board` displays qualified peer children beneath their orchestrator with peer name, ref status (or `unavailable` with provenance), and zero raw absolute `peer_root` paths across human, `--json`, and `--agent` output, keeps single-project boards byte-identical, and never schedules or mutates any peer repository.
  - Execution state: performed

- [x] E-04 Update `agent_workflows/ipd_set_plan.py` (`_dep_tokens`, `_resolve_set_inner`, `SetInventory`, `ExecutionManifest`, `compile_manifest`, and `render_plan_only_human`) and `agent_workflows/ipd_set_executor.py` (`build_lanes` and `disposition_pass`) so qualified peer child rows declared in an orchestrator's `## Child IPDs` table are represented as additive `PeerChildGate` (proposed) entries in `peer_children: Tuple[PeerChildGate, ...] = ()` on `SetInventory` and `ExecutionManifest` (read-only via `federation.resolve_peer` and `federation.inventory_peer_at_ref`, checking `federation.peers` first, and NEVER added to `inventory.children`, `manifest.nodes`, or `build_lanes` so zero runnable local lanes are ever compiled or scheduled for peer children, R4.6 and R5.2). Update `_dep_tokens` so qualified edges (`edges[0].project is not None`) match by qualified peer key `<name>/<id6>` rather than bare `id6` (preventing D2 local-ID collision misrouting), and update `_resolve_set_inner` so a local child depending on a qualified peer child (by the peer row's Order number in `## Child IPDs` or by qualified edge) does NOT trigger a `legacy-inference` table fallback; instead, if the peer child is not satisfied (`executed`) at the peer integration ref (including `unavailable`, `undeclared-peer`, `ambiguous-peer`, or non-executed status), add that local child to `deferred_gates` with a clear peer-gate entry in `gate_reasons` so `_propagate_blocked` blocks its local descendants while independent local siblings stay runnable. Render a `Peer children (external read-only gates):` section in `render_plan_only_human` when `manifest.peer_children` is non-empty (keeping single-project output unchanged), and surface peer-gate reasons in `ipd_set_executor.disposition_pass`.
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd execute-set <setid> --plan-only` (human and `--agent`) renders qualified peer children as external read-only gates with peer integration-ref status, preserves `cross_edges_source == "orchestrator-table"` when local children depend on peer rows, blocks local dependents of unsatisfied or unavailable peer children via `deferred_gates`/`blocked_children`, emits zero runnable local lanes in `manifest.nodes` or `ipd_set_executor.build_lanes` for peer children, and leaves peer repositories untouched.
  - Execution state: performed

### Task group 3: Behavioral tests and type check

- [x] E-05 Author `tests/test_federation_orchestrator.py` covering: an orchestrator in `beta` with `- [ ] E-01 CONFIRM alpha/<id6> REACHED executed` and `` `alpha/<id6>` `` in `## Child IPDs` linting conforming when `alpha` is present (acceptance step 4); malformed qualifiers, trailing prose, and prose words in `Id` cells failing `IPD-S407`; `DeclaredChildRow` parsing and `find_unauthored_child_rows` default fail-safe behavior vs. `ignore_qualified=True`; IPD-S408 reporting `unavailable` as a visible info advisory in `aw ipd lint` (exit 0), `ReviewReadiness.notes`, `render_human`, and `run_coverage` (not `child-unauthored`) when `alpha` is absent (acceptance step 4); IPD-S408 refusing `undeclared-peer`, `ambiguous-peer`, missing peer child, and retired/draft peer child; coverage-gate prompt (`PROBE_PROMPT_TEMPLATE`) recognizing work assigned to a qualified child row (D3); `aw ipd board` displaying qualified peer children and ref status (and `unavailable` when absent) in human, `--json`, and `--agent` modes with zero raw `peer_root` paths and unchanged single-project output; and `aw ipd execute-set --plan-only` (plus `ipd_set_executor.build_lanes` / `disposition_pass`) displaying qualified peer children as external gates, gating local dependents on unsatisfied/unavailable peer children without `legacy-inference` fallback or D2 ID collision, scheduling zero local lanes for peer children, and leaving peer repositories unmodified (R5.2, R4.6). Run `python3 -m pytest tests/test_federation_orchestrator.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_readiness.py tests/test_ipd_set_plan.py tests/test_plans_board.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_orchestrator.py` and the five orchestrator/board/set-plan regression suites pass with 0 failures and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` is the single 6-token definition of the typed orchestrator row grammar (`- [ ] E-NN CONFIRM <child-id6> REACHED <status>`), strictly anchored by `orch_row_pattern` and verified by `tests/test_orchestrator_row_grammar_source.py` (which indexes `ORCH_ROW_GRAMMAR[2]` and relies on `m.group(1)`..`m.group(3)`).
- `agent_workflows/runner_shared.py::parse_declared_child_rows`, `find_unauthored_child_rows`, and `PROBE_PROMPT_TEMPLATE` are the shared primitives that `agent_workflows/orchestrator_readiness.py::review_readiness` delegates to for Conditions 1, 2, and 4; `agent_workflows/ipd_lint.py::_merge_orchestrator_readiness` merges IPD-S408 findings and must also surface `ReviewReadiness.notes` via `_ALWAYS_VISIBLE_ADVISORY_CODES` when `ready_res.ready` is `True`.
- `agent_workflows/ipd_set_plan.py` parses `## Child IPDs, sequence, and dependencies` via `parse_child_table`, resolves Set members in `_resolve_set_inner`, and compiles an immutable `ExecutionManifest`; local Set membership lives strictly in the current repository (D3), and qualified peer children are external read-only gates never emitted into `manifest.nodes` or `ipd_set_executor.build_lanes`.
- `agent_workflows/cli.py::_run_plans` groups local plans by disposition directory and status for `aw ipd board` across human, `--json`, and `--agent` outputs.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Architecture | `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` and `agent_workflows/runner_shared.py::parse_declared_child_rows` match only bare artifact IDs, causing qualified `CONFIRM <name>/<id6> REACHED <status>` rows and `` `<name>/<id6>` `` table cells to fail `IPD-S407` and `child-unauthored`. |
| F-02 | High | Medium | Correctness | `agent_workflows/orchestrator_readiness.py::review_readiness` and `agent_workflows/ipd_lint.py::_merge_orchestrator_readiness` look up `## Child IPDs` rows exclusively in the local repository and drop `ReviewReadiness.notes` when `ready=True`, preventing IPD-S408 from reporting `unavailable` peer children as visible info notes. |
| F-03 | Medium | Low | Usability / Safety | `aw ipd board` (`agent_workflows/plans.py`, `agent_workflows/cli.py::_run_plans`) and `aw ipd execute-set` (`agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`) have no visibility into qualified peer children and would fall back to `legacy-inference` or risk D2 ID collisions when local children depend on peer rows (R5.2, R4.6). |

## Proposed changes (ordered, validatable)

### Federated orchestrator entities and resolution flow

```mermaid
erDiagram
    ORCHESTRATOR_PLAN ||--o{ DECLARED_CHILD_ROW : declares
    RUNNER_SHARED ||--o{ DECLARED_CHILD_ROW : parses
    IPD_LINT ||--|| ORCH_ROW_GRAMMAR : validates_rows_with
    IPD_LINT ||--|| ORCHESTRATOR_READINESS : merges_s408_and_notes
    ORCHESTRATOR_READINESS ||--|| RUNNER_SHARED : delegates_table_and_probe
    ORCHESTRATOR_READINESS ||--|| FEDERATION_RESOLVER : inspects_peer_children
    PLANS_BOARD ||--|| FEDERATION_RESOLVER : displays_peer_status
    IPD_SET_PLAN ||--o{ PEER_CHILD_GATE : records_external_gates
    IPD_SET_PLAN ||--|| IPD_SET_EXECUTOR : supplies_local_manifest_only
```

```mermaid
flowchart TD
    Row["Orchestrator ## Child IPDs row or CONFIRM line"] --> Kind{"Contains <name>/ qualifier?"}
    Kind -->|No| Local["Existing local-Set check (unchanged)"]
    Kind -->|Yes| Decl{"<name> in tracked federation.peers?"}
    Decl -->|No| ErrUndec["IPD-S408 error: undeclared-peer (D1)"]
    Decl -->|Yes| Res["federation.resolve_peer + inventory_peer_at_ref (D6)"]
    Res --> Status{"Peer status"}
    Status -->|unavailable| Info["IPD-S408 visible info note (not child-unauthored); board/execute-set show unavailable gate"]
    Status -->|ambiguous-peer| ErrAmbig["IPD-S408 error: ambiguous-peer (D5)"]
    Status -->|resolved| Exists{"Child ID in peer ref inventory?"}
    Exists -->|No| ErrUnauth["IPD-S408 error: child-unauthored"]
    Exists -->|Yes| Ready{"Peer ref status draft or retired?"}
    Ready -->|Yes| ErrState["IPD-S408 error: child-status-not-ready or child-terminal-status"]
    Ready -->|No| Ok["Conforming; PROBE_PROMPT_TEMPLATE counts assigned work (D3); board/execute-set show external peer gate (read-only)"]
```

1. **`agent_workflows/ipd_lint.py` and `agent_workflows/runner_shared.py` (Remediation Risk: Low):** Extend `ORCH_ROW_GRAMMAR` (non-capturing qualifier inside token 3), `_child_id6_index`, `DeclaredChildRow`, `parse_declared_child_rows`, `find_unauthored_child_rows` (`ignore_qualified=False` default), and `PROBE_PROMPT_TEMPLATE` for qualified peer children.
2. **`agent_workflows/orchestrator_readiness.py` and `agent_workflows/ipd_lint.py` (Remediation Risk: Medium):** Validate qualified child rows through `federation.py` for IPD-S408, add `CODE_PEER_UNDECLARED`/`CODE_PEER_AMBIGUOUS`, surface `unavailable` peer notes through `ReviewReadiness.notes`, `render_human`, `run_coverage`, and `_merge_orchestrator_readiness` (`_ALWAYS_VISIBLE_ADVISORY_CODES`), and validate resolved peer ref status without reading peer working trees.
3. **`agent_workflows/plans.py` and `agent_workflows/cli.py` (Remediation Risk: Low):** Add `resolve_orchestrator_peer_children` (proposed) and render qualified peer children with peer status and provenance (no raw `peer_root` paths) in `aw ipd board` across human, `--json`, and `--agent` outputs.
4. **`agent_workflows/ipd_set_plan.py` and `agent_workflows/ipd_set_executor.py` (Remediation Risk: Medium):** Record qualified peer children as read-only `PeerChildGate` (proposed) entries in `SetInventory`/`ExecutionManifest` (never in `manifest.nodes` or `build_lanes`), keep `orchestrator-table` active for local-to-peer dependencies, gate local dependents of unsatisfied peer children via `deferred_gates`/`_propagate_blocked`, and display peer gates in `render_plan_only_human` and `disposition_pass`.
5. **`tests/test_federation_orchestrator.py` (Remediation Risk: Low):** Add behavioral tests covering lint, IPD-S408, coverage prompt, board, execute-set, and zero peer mutation.

## Deferred / out of scope (with reason)

- Runner orchestrator retirement gating (`RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` and `RETIRE_REFUSED_PEER_UNAVAILABLE` in `agent_workflows/runner_shared.py::evaluate_set_retirement` and `decide_orchestrator_dispatch`): owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59
- Multi-project `aw attention --federation`: owned by Order 05 (`46gay-suz87`).
  - Carrier: 46gay-suz87
- Shared cross-repository Set namespaces: explicitly rejected by D3 (Sets live in exactly one repository; the only cross-repository link is an explicit qualified row).
  - Carrier-Declined: backlog 41gun-meg27 D3 establishes that Sets are strictly per-repository.

## Scope check

- Over-scope: none. Declared `scope_paths` contain 8 concrete files (`agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`, `agent_workflows/cli.py`, and `tests/test_federation_orchestrator.py`, within the 8-path `IPD-Z603` bound) dedicated to orchestrator row grammar, child-table parsing, IPD-S408/coverage, board, and execute-set.
- Under-scope: none. Every requirement of R5.1, R5.2, and D3's lint/coverage halves is owned here; runner retirement is owned by Order 06 (`71nib-dif59`), which sequences after `executed:92zed-meq66`.

## Required tests / validation

- `python3 -m pytest tests/test_federation_orchestrator.py` with 0 failures.
- `python3 -m pytest tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_readiness.py tests/test_ipd_set_plan.py tests/test_plans_board.py` confirming zero regression in local orchestrator lint, row grammar, readiness, set planning, and board behavior.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Orchestrator row syntax documentation in `.aw/records/plans/README.md` and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No open questions. Backlog `41gun-meg27` requirements R5.1, R5.2, and decisions D1, D3, D5, and D6 define the exact row format (`CONFIRM <name>/<id6> REACHED <status>`), `unavailable`-as-info behavior, coverage-gate equivalence, and read-only board/execute-set display.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "row_grammar or child_table or probe_prompt"` confirming qualified `CONFIRM alpha/<id6> REACHED executed` rows and `` `alpha/<id6>` `` table cells pass `IPD-S407` and parse into `DeclaredChildRow(..., project="alpha")`, trailing prose/malformed qualifiers/prose words fail, `find_unauthored_child_rows` keeps default fail-safe refusal while `ignore_qualified=True` admits qualified rows for `orchestrator_readiness`, and `PROBE_PROMPT_TEMPLATE` recognizes qualified child assignments. Code path: `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR`, `_child_id6_index`, `orchestrator_row_conformance`, and `agent_workflows/runner_shared.py::parse_declared_child_rows`, `find_unauthored_child_rows`, `PROBE_PROMPT_TEMPLATE` (updated by E-01).
  - Observed evidence:
    Ran `python3 -m pytest tests/test_federation_orchestrator.py -k "row_grammar or child_table or probe_prompt"` (exit 0):
    ```text
    ...........                                                              [100%]
    NOTE: 6 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 1.98s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "s408 or coverage"` confirming IPD-S408 passes when the peer child exists and is ready at the peer ref, emits a visible info advisory (exit 0 in `aw ipd lint`, `notes` in `ReviewReadiness`, `render_human`, and `run_coverage`, never `child-unauthored`) when the peer is `unavailable`, fails on `undeclared-peer`, `ambiguous-peer`, missing peer child, and retired/draft peer child, and never mutates the peer checkout. Code path: `agent_workflows/orchestrator_readiness.py::review_readiness`, `render_human`, `run_coverage`, and `agent_workflows/ipd_lint.py::_merge_orchestrator_readiness` (updated by E-02).
  - Observed evidence:
    Ran `python3 -m pytest tests/test_federation_orchestrator.py -k "s408 or coverage"` (exit 0):
    ```text
    ..                                                                       [100%]
    NOTE: 15 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed in 2.65s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "ipd_board"` confirming `aw ipd board` displays qualified peer children beneath their orchestrator with peer name and ref status (and `unavailable` when absent) across human, `--json`, and `--agent` modes, omits raw absolute `peer_root` paths, and leaves single-project boards unchanged. Code path: `agent_workflows/plans.py::resolve_orchestrator_peer_children` (proposed) and `agent_workflows/cli.py::_run_plans` (updated by E-03).
  - Observed evidence:
    Ran `python3 -m pytest tests/test_federation_orchestrator.py -k "ipd_board"` (exit 0):
    ```text
    .                                                                        [100%]
    NOTE: 16 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1 passed in 3.08s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_orchestrator.py -k "execute_set"` confirming `aw ipd execute-set <setid> --plan-only` (human and `--agent`) displays qualified peer children as external gates with peer status, preserves `orchestrator-table` ordering without D2 ID collisions, gates local dependents on unsatisfied/unavailable peer children via `deferred_gates`/`blocked_children`, emits zero runnable local lanes in `manifest.nodes` or `ipd_set_executor.build_lanes` for peer children, and leaves peer repositories unmodified. Code path: `agent_workflows/ipd_set_plan.py::resolve_set`, `compile_manifest`, `render_plan_only_human`, and `agent_workflows/ipd_set_executor.py::build_lanes`, `disposition_pass` (updated by E-04).
  - Observed evidence:
    Ran `python3 -m pytest tests/test_federation_orchestrator.py -k "execute_set"` (exit 0):
    ```text
    ...                                                                      [100%]
    NOTE: 14 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3 passed in 3.83s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_orchestrator.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_readiness.py tests/test_ipd_set_plan.py tests/test_plans_board.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_orchestrator.py` (created by E-05).
  - Observed evidence:
    Ran `python3 -m pytest tests/test_federation_orchestrator.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_readiness.py tests/test_ipd_set_plan.py tests/test_plans_board.py` (exit 0):
    ```text
    ........................................................................ [ 35%]
    ........................................................................ [ 70%]
    ............................................................             [100%]
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    204 passed in 6.36s
    ```
    Ran `python3 -m mypy agent_workflows` (exit 0):
    ```text
    agent_workflows/cli.py:1382: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1484: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1508: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1514: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1574: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 252 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 92zed-meq66 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`, `agent_workflows/cli.py`, and `tests/test_federation_orchestrator.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 92zed-meq66 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 92zed-meq66 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

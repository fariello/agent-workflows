---
subject: 71nib-dif59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/71nib-dif59.jsonl; use `aw show 71nib-dif59`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 71nib-dif59

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Open questions`, `## Approval and execution gate` | Described backlog `41gun-meg27` as "open", omitted `OQ-02` Set-target resolution, and carried a stray `"No reason was given."` sentence under `## Open questions` | Updated to "backlog item `41gun-meg27`" (status is `graduated`), added resolved `OQ-02` Set-target summary, and removed the stray `"No reason was given."` fragment | Matches actual backlog status, records `OQ-02` dependency, and cleans prose (`PR-006`) |
| `E-01`, `V-01`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Left `preflight_dependency_findings` / `enforce_dependency_preflight` warning filtering, D2 isolation in `_findings_block_reason`/`dependency_depth`/`cascade_dependency_blocked`, D9 self-qualification normalization, resolved `OQ-02` Set targets, and `runner_shared`'s function-local import convention unspecified | Specified filtering non-blocking `RULE_IPD_DEP_PEER_UNAVAILABLE` and `RULE_IPD_DEP_SELF_QUALIFIED` warnings out of preflight aborts, guarding `_findings_block_reason` to local artifact edges only, keeping peer/Set edges external to `by_id` in `dependency_depth` and `cascade_dependency_blocked`, normalizing self-qualified edges, evaluating resolved `OQ-02` Set targets, and keeping new `runner_shared` imports function-local | Prevents preflight aborts on `unavailable` peers and prevents D2 colliding-ID review-finding and queue-cascade bugs (`PR-001`, `PR-002`, `PR-005`) |
| `E-02`, `V-02`, `## Proposed changes` | Left exact `RunPolicyFlag` registration, whitespace-only refusal, override event recording, and `run_viewer.py` (`RunSummary`, `load_run_summary`, `format_run_human`, JSON/`--agent`) unspecified | Specified `RunPolicyFlag(flag="--allow-unavailable-peers", kind="str", ...)`, stripped non-empty validation before run start, override event recording, and `run_viewer.py` human/JSON/`--agent` display | Ensures D7 override is enforced consistently and visible across all `aw runs` formats (`PR-004`) |
| `E-03`, `V-03`, `## Project conventions discovered` | Left `ignore_qualified=True` handoff from Order 04, peer-only orchestrator `no-children` guard, and `ORCH_DISPATCH_TERMINATE` (vs. `RECONSIDER`) mapping unspecified | Specified `DeclaredChildRow` (`project is not None`) handling with `ignore_qualified=True`, peer-only orchestrator guard before `no-children`, and explicit `ORCH_DISPATCH_TERMINATE` mapping for both `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` and `RETIRE_REFUSED_PEER_UNAVAILABLE` | Prevents premature retirement, false `no-children` refusals, and dispatch spin loops (`PR-003`) |
| `E-04`, `V-04`, `E-05`, `V-05`, `## Proposed changes`, `## Required tests / validation` | Omitted `initialize_run_core` hook, `local_ahead_hint` in the run-start report, Mermaid `erDiagram`, and `test_orchestrator_refusal_reason_translation.py` / `test_runner_peer_dependency.py` regression suites | Specified `format_qualified_dependency_report` (proposed) / `emit_run_start_qualified_dependencies` (proposed) inside `initialize_run_core` including `local_ahead_hint`, added Mermaid `erDiagram`, and added both regression suites to `E-05`, `V-05`, and `## Required tests / validation` | Aligns with resolved `OQ-01`, satisfies Technical Writing Requirement 12(a), and pins `_ORCH_REASON_TEXT` regressions (`PR-005`, `PR-006`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds public run-scoped CLI option `--allow-unavailable-peers '<why>'` across all four host runners (`oc`, `agy`, `codex`, `kiro`), adds `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` / `RETIRE_REFUSED_PEER_UNAVAILABLE` and `ORCH_REASON_*` vocabularies, changes preflight and dispatch gating for qualified dependencies, adds the R7.1 run-start report, and updates `aw runs` (`run_viewer.py`) output.
2. Yes. Touches `agent_workflows/runner_shared.py` (orchestrator retirement gate, dependency preflight, and `--allow-unavailable-peers` justification override controlling automated execution dispatch) across all four host drivers; touches none of the `quickpipe.excluded_paths` files.
3. Yes. Five execution items across three task groups touching six production modules (`runner_shared.py`, `runners/oc.py`, `runners/agy.py`, `runners/codex.py`, `runners/kiro.py`, `run_viewer.py`) plus dual-host integration tests inside the seven-child Set `awfed`.
4. Yes. `scope_paths` is declared in `.aw/records/meta/71nib-dif59.jsonl` (7 concrete files, unchanged in Round 1).
5. Yes. A bug in `enforce_dependency_preflight` could abort runs on `unavailable` peers; a bug in `evaluate_set_retirement` or `decide_orchestrator_dispatch` could prematurely retire an orchestrator or spin infinitely; and omitting D2 guards in `dependency_status_detailed`, `dependency_depth`, or `cascade_dependency_blocked` could block unrelated local plans.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: backlog `41gun-meg27` (`.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`, requirements R4.4, R4.6, R7.1, decisions D1-D3, D5-D7, D9, D12, acceptance steps 6, 11, 12, 14, 15), `agent_workflows/runner_shared.py` (`_read_item_dependencies` line 18752, `RunPolicyFlag` `--allow-uncovered-orchestrator-work` line 21900, `RETIRE_REFUSED_*` lines 26262-26265, `evaluate_set_retirement` line 26957, `ORCH_REASON_*` lines 33036-33063, `_ORCH_REASON_TEXT` line 33103, `decide_orchestrator_dispatch` line 33933, `initialize_run_core` line 51793, `enforce_dependency_preflight` line 73871, `preflight_dependency_findings` line 74224, `edge_satisfied` line 74297, `dependency_status_detailed` line 74524, `cascade_dependency_blocked` line 74645, `parse_dependency_token` line 75783, `dependency_depth` line 75812), `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/run_viewer.py` (`RunSummary` line 238, `load_run_summary` line 1123, `format_run_human` line 2851), and Set `awfed` orchestrator `18pup-fuc99` plus reviewed predecessors `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, and downstream `99boc-jij54`.
- Pre-edit `aw check citations` reported 0 unresolved citations across 68 checked; manual code audit uncovered preflight warning-abort bug (`PR-001`), D2 collision hazards (`PR-002`), retirement spin/handoff details (`PR-003`), `run_viewer.py` fields (`PR-004`), and `runner_shared` function-local import convention + `local_ahead_hint` (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (7 concrete paths in `.aw/records/meta/71nib-dif59.jsonl`, within the 8-path `IPD-Z603` guideline), `item_dependencies: executed:46gay-suz87, executed:92zed-meq66`, absence of hardcoded test counts or live-artifact counts, runtime-demonstration reachability of all `V-*` items, `## Deferred / out of scope` carrier subfields (`43rup-tad23`, `92zed-meq66`, `99boc-jij54`), `## Approval and execution gate` execution contract (scope fence without STOP directive, honesty rule, path-scoped `aw commit`, conditional runner/executor finalize ownership), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 errors, 0 warnings.

### Step R3

- Checked (full form):
  - Override abuse control: `--allow-unavailable-peers` requires a non-empty stripped justification string (fails closed with exit 2 before run start when empty/whitespace), is persisted in `state["options"]`, is surfaced in `aw runs`, and NEVER waives `undeclared-peer` or `ambiguous-peer` (`PR-001`, `PR-004`).
  - Fail-closed preflight and read-only boundary: `undeclared-peer` and `ambiguous-peer` abort preflight before any host session starts; all peer reads go through `federation.resolve_peer` + `federation.inventory_peer_at_ref` (no working-tree reads, no fetch, zero writes to peer repos, R4.6); local unqualified `executed:` edges retain the 2026-09-19 on-disk authority ruling.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: prevented `enforce_dependency_preflight` from aborting on `unavailable`/`self-qualified` warnings (`PR-001`); guarded `_findings_block_reason`, `dependency_depth`, and `cascade_dependency_blocked` against D2 colliding peer IDs and Set targets (`PR-002`); wired `evaluate_set_retirement` with Order 04's `ignore_qualified=True` and mapped peer retirement refusals to `ORCH_DISPATCH_TERMINATE` to prevent dispatch spin loops (`PR-003`).
  - Architecture and operability: preserved `runner_shared`'s single-implementation delegation across all four host drivers (`oc`, `agy`, `codex`, `kiro`) and its reviewed module-level import convention (function-local imports for `federation`, `ipd_schema`, `project_schema`); placed the R7.1 run-start report once inside `initialize_run_core` (`PR-005`).
  - Anti-regression and domain invariants: unqualified local edges, local orchestrator retirement, and runs with zero qualified dependencies remain unchanged.
  - Testing and verification: dual-host (`aw oc run` and `aw agy run`) behavioral tests in `tests/test_federation_runners.py`, regression runs of `tests/test_orchestrator_retirement.py`, `tests/test_orchestrator_refusal_reason_translation.py`, `tests/test_runner_shared.py`, and `tests/test_runner_peer_dependency.py`, plus `python3 -m mypy agent_workflows`.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 7 work `scope_paths`; docs, shell completions, and normative spec sync are carried by Order 07 (`99boc-jij54`).

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught the `enforce_dependency_preflight` warning-abort bug (`PR-001`), D2 local `_findings_block_reason` / `dependency_depth` / `cascade_dependency_blocked` bleed (`PR-002`), and `evaluate_set_retirement` `no-children` / `RECONSIDER` spin traps (`PR-003`).
  2. **Testing & regression**: expanded `E-05`/`V-01`..`V-05` to pin preflight filtering, `OQ-02` Set targets, D2 collision isolation, peer-only orchestrator retirement, `local_ahead_hint`, `aw runs` human/JSON/`--agent` display, and four existing runner/retirement regression suites (`PR-006`).
  3. **UI / UX**: clear run-start qualified-dependency report including `local_ahead_hint` (`OQ-01`), clear `peer-unavailable:<name>` block reason, and visible override display in `aw runs`.
  4. **Architect**: single shared implementation in `runner_shared.py` reused across all four host drivers (`oc`, `agy`, `codex`, `kiro`) with zero new module-level first-party imports (`PR-005`).
  5. **Software engineer**: exact `RunPolicyFlag` registration, exact `RETIRE_REFUSED_*`/`ORCH_REASON_*`/`_ORCH_REASON_TEXT` constants, and exact `ignore_qualified=True` handoff from Order 04 remove implementation guesswork.
  6. **Power user**: `--allow-unavailable-peers '<why>'` works identically across all host runners and records an auditable trail in `state.json` and `aw runs`.
  7. **Novice**: added Mermaid `erDiagram` alongside the updated `flowchart TD` and cleaned stale `## Goal` and `## Open questions` prose (`PR-006`).
  8. **Stakeholder**: faithfully delivers `41gun-meg27` R4.4, R4.6, R7.1, D3, D6, D7, D12, and resolved `OQ-01`/`OQ-02`.

### Step R6

- Checked: evaluated size, conceptual density, and scope (5 E-items across 3 task groups and 7 work `scope_paths`, within the 8-path `IPD-Z603` guideline). `71nib-dif59` is already Order 06 of the 7-child Set `awfed` and cleanly groups the runner runtime federation work (preflight/dispatch, override, retirement, run-start report, and dual-host tests).
- Split-Recommended: no

### Step R7

- Checked: Set `awfed` orchestrator `18pup-fuc99` (Order 00), reviewed predecessors `43rup-tad23` (Order 01), `70qiz-veg50` (Order 02), `88nir-mam44` (Order 03), `92zed-meq66` (Order 04), and `46gay-suz87` (Order 05), and downstream `99boc-jij54` (Order 07).
- Cross-plan alignment:
  - Consumes `federation.resolve_peer` / `inventory_peer_at_ref` / `local_ahead_hint` (Order 01 `43rup-tad23`), qualified artifact and `OQ-02` Set-target `ItemDependency` + `RULE_IPD_DEP_*` (Order 03 `88nir-mam44`), and `DeclaredChildRow(..., project)` + `find_unauthored_child_rows(..., ignore_qualified=True)` (Order 04 `92zed-meq66`), sequencing cleanly via `item_dependencies: executed:46gay-suz87, executed:92zed-meq66` (zero merge collision on `agent_workflows/runner_shared.py`).
  - Delivers the complete dual-host runner federation runtime ahead of Order 07 (`99boc-jij54`, which depends on `executed:71nib-dif59` and exercises acceptance steps 6, 11, 12, 14, and 15 end-to-end).

### Step S5

- Checked: `## Open questions` (no independent open questions; follows resolved `OQ-01` and `OQ-02`), all six findings raised in Round 1 (`PR-001`..`PR-006`), and whether any decision requires human input.
- All six findings have `Overall: Low` remediation risk and were fixed in place from verified repository evidence and approved backlog `41gun-meg27` decisions. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, introduced zero new findings or ambiguities, and passed `aw ipd lint --phase review-finalize --agent` cleanly. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | `enforce_dependency_preflight` aborts runs on `unavailable` and `self-qualified` warnings (R4) | `agent_workflows/runner_shared.py::enforce_dependency_preflight:73871-73898`, `preflight_dependency_findings:74224-74264` | `enforce_dependency_preflight` raises `DriverError` on ANY finding returned by `check_engine.evaluate_ipd_dependencies`, which would abort the entire run on `RULE_IPD_DEP_PEER_UNAVAILABLE` or `RULE_IPD_DEP_SELF_QUALIFIED` warnings instead of holding only affected items at dispatch (contradicting `E-01` and Acceptance step 6). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, and `## Proposed changes` to filter non-blocking `RULE_IPD_DEP_PEER_UNAVAILABLE` and `RULE_IPD_DEP_SELF_QUALIFIED` warnings out of preflight aborts while keeping `RULE_IPD_DEP_UNDECLARED_PEER` and `RULE_IPD_DEP_AMBIGUOUS_PEER` fatal at preflight. |
| PR-002 | BLOCKER | IN-SCOPE | D2 `id6`-collision bleed in `dependency_status_detailed`, `dependency_depth`, and `cascade_dependency_blocked`, plus missing `OQ-02` Set-target and D9 evaluation details (R4) | `agent_workflows/runner_shared.py::edge_satisfied:74297-74515`, `dependency_status_detailed:74627-74631`, `cascade_dependency_blocked:74665-74735`, `dependency_depth:75812` | `dependency_status_detailed` calls local `_findings_block_reason(repo, edge.id6)` on every satisfied execute edge, and `dependency_depth` / `cascade_dependency_blocked` match bare `edge.id6` against local queue `by_id`, causing colliding peer IDs or Set targets to trigger false local review-finding blocks or phantom queue edges/cascades (D2). `E-01` also omitted D9 self-qualification normalization and resolved `OQ-02` Set-target evaluation rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, and `## Proposed changes` to guard `_findings_block_reason` to local artifact edges (`edge.project is None and not edge.is_set_target`), treat peer/Set edges as external to `by_id` in `dependency_depth` and `cascade_dependency_blocked`, normalize self-qualified edges (D9), and evaluate resolved `OQ-02` Option 1 Set targets. |
| PR-003 | BLOCKER | IN-SCOPE | Orchestrator retirement Order 04 handoff, peer-only `no-children` guard, and `ORCH_DISPATCH_TERMINATE` spin prevention (R4/R7) | `agent_workflows/runner_shared.py::evaluate_set_retirement:26957-27080`, `decide_orchestrator_dispatch:33933-34115` | `evaluate_set_retirement` returns `no-children` before checking the child table (falsely refusing a peer-only orchestrator) and calls `find_unauthored_child_rows` (which defaults `ignore_qualified=False` from Order 04 `92zed-meq66`), and `E-03` did not specify mapping `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` and `RETIRE_REFUSED_PEER_UNAVAILABLE` to `ORCH_DISPATCH_TERMINATE` in `decide_orchestrator_dispatch` (preventing dispatch spin loops since local runs never mutate peer repos). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `V-03`, and `## Project conventions discovered` to pass `ignore_qualified=True` to `find_unauthored_child_rows`, inspect qualified `DeclaredChildRow` entries before failing `no-children`, and map both peer retirement refusals explicitly to `ORCH_DISPATCH_TERMINATE` with `_ORCH_REASON_TEXT` entries. |
| PR-004 | HIGH | IN-SCOPE | Unspecified `RunPolicyFlag` registration, override events, and `run_viewer.py` human/JSON/`--agent` display for `--allow-unavailable-peers` (R4) | `agent_workflows/runner_shared.py:21900` (`RunPolicyFlag`); `agent_workflows/run_viewer.py::RunSummary:238`, `load_run_summary:1123`, `format_run_human:2851` | `E-02` did not name `RunPolicyFlag(kind="str")`, whitespace-only validation before run start, override event recording, or the exact `run_viewer.py` touchpoints (`RunSummary`, `load_run_summary`, `format_run_human`, and JSON/`--agent` serialization). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` with exact `RunPolicyFlag` registration, non-empty stripped validation, override event logging, and `run_viewer.py` display across human, JSON, and `--agent` formats. |
| PR-005 | HIGH | IN-SCOPE | Unspecified `initialize_run_core` hook, missing `local_ahead_hint` in run-start report, and unstated `runner_shared` function-local import convention (R4/R7) | `agent_workflows/runner_shared.py::initialize_run_core:51793`, `edge_satisfied:74450`; `.aw/records/plans/pending/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md` `OQ-01` | `E-04` did not place the R7.1 run-start report inside `initialize_run_core` or include `local_ahead_hint` from resolved `OQ-01`, and `E-01` did not note `runner_shared`'s reviewed convention restricting module-level first-party imports to `{render_stream, runner_profiles}`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, `V-04`, and `## Project conventions discovered` to place `format_qualified_dependency_report` (proposed) / `emit_run_start_qualified_dependencies` (proposed) in `initialize_run_core` with `local_ahead_hint`, and mandate function-local imports in `runner_shared.py`. |
| PR-006 | MEDIUM | IN-SCOPE | Stale backlog status, stray prose in `## Open questions`, missing Mermaid `erDiagram`, and missing runner regression test suites (P/R4) | `.aw/records/plans/pending/20261211-awfed-06-71nib-dif59-integrate-federated-preflight-peer-gating-orchestrator-retir.ipd.md` `## Goal`, `## Proposed changes`, `## Open questions`, `## Required tests / validation`; `tests/test_orchestrator_refusal_reason_translation.py`; `tests/test_runner_peer_dependency.py` | `## Goal` called graduated backlog `41gun-meg27` "open", `## Open questions` ended with a stray `"No reason was given."` and omitted `OQ-02`, `## Proposed changes` lacked an `erDiagram` (Technical Writing Requirement 12(a)), and `## Required tests / validation` omitted `test_orchestrator_refusal_reason_translation.py` and `test_runner_peer_dependency.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, cleaned `## Open questions` (adding `OQ-02`), added Mermaid `erDiagram` in `## Proposed changes`, and added both regression suites to `E-05`, `V-05`, and `## Required tests / validation`. |

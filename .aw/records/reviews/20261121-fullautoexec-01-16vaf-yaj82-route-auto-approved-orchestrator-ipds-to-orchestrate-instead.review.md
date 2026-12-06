---
subject: 16vaf-yaj82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/16vaf-yaj82.jsonl; use aw show 16vaf-yaj82; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 16vaf-yaj82

## Round 1

Reviewed at HEAD `ed34590cd` in a runner review-sweep lane worktree (non-interactive). The plan was committed and unmodified (last plan commit `b7ff07851`), so no pre-review snapshot was taken. Before revisions, `aw ipd lint --phase author` reported 2 info advisories (`IPD-C802`) and no errors or warnings. After revisions, `aw ipd lint --phase review-finalize` reported 3 advisories (`IPD-Z603` for E-03 naming 11 units, plus the same 2 `IPD-C802`) and no errors or warnings. Reviewed against backlog `85guy-hag49`, spec `76hik-sih74` (2.5b, 2.5d, the `--full-auto` dispatch row), spec `52zoy-zeg35`, and `agent_workflows/runner_shared.py` (`execute_item_core`, `action_for`, `plan_kind_from_file`, `set_plan_approved`, `isolation_for_action`, `item_reached_success`, `dispatch_orchestrator_item`, `enforce_orchestrator_probe_gate`), `agent_workflows/status_set.py` (orchestrator readiness gate), `agent_workflows/orchestrator_readiness.py::review_readiness`, both hosts' `execute_item` and `run_queue`, and the test patterns in `tests/test_rereview_reviewed_plan.py` and `tests/test_orchestrator_retirement.py`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter | No Readiness or Review-Depth | `Readiness: go-pending-approval`, `Review-Depth: standard` | s7 output |
| E-01 | Code change and log wording only | Adds the `reached_success` comment update and keeps the `except` branch unchanged | PR-006 |
| E-02 | Called `execute_item_core` directly; no fixture readiness; no isolation setting | Drives `oc_runipd.execute_item` with patched `run_opencode`; `isolate_worktree: False`; ready orchestrator fixtures with `COVERAGE_PASS`; `import pytest`; fail-before expectations per case | PR-002, PR-003, PR-004, PR-005 |
| E-03 | One test for both hosts; "patch the item executor" | One test per host; stub `run_opencode` / `run_agy_turn`; never patch `execute_item`; fail-before expectation; slow-allowlist fallback | PR-001, PR-007 |
| Project conventions | No test model; no note on the readiness gate | Adds the `TestRereviewExecutionTurn` model and the `set_plan_approved` readiness-gate note | PR-001, PR-002 |
| Findings | F-01 to F-05 | Adds F-06 to F-09 | PR-001 to PR-005 |
| Proposed changes 2 and 3, Scope check, Required tests, Spec sync | Generic test wording | Matches the revised E-02 and E-03; adds the review baseline run and the fail-before step; records the spec check | PR-001 to PR-007 |
| V-01, V-02, V-03 | Post-fix output only | Add the fail-before output, the spawn-patch and fixture hunks, and the absence of `Failed to auto-approve` | PR-001, PR-002 |

#### Issues

- `IPD-C802` (the reachability-rule line in the validation section): an em dash in boilerplate the plan inherited; advisory only and left unchanged.
- `IPD-Z603` (E-03 names 11 units): advisory. E-03 is one concern (the per-host end-to-end test), and the names are the symbols the executor must patch or leave real, so it stays as one item.

### Step T

1. Yes: `execute_item_core` is the shared item executor for both runner hosts.
2. Yes: it changes which dispatch path a `--full-auto` orchestrator takes (agent turn versus rollup retirement).
3. No: 4 E-items, two files.
4. Yes: no `.spec.md` path in Scope-Paths.
5. Medium: a wrong fix either keeps spending an agent turn on orchestrators or routes a child plan away from execution.

Tier: standard.

### Step R1

- Checked: the diagnosis holds. In `execute_item_core`, the block `if run_action != "review": item["action"] = "execute"` follows `set_plan_approved`, and the `if auto_approved:` print hardcodes "progressing to execution". A grep finds no other `item["action"] = "execute"` site in `agent_workflows/`. `action_for(kind, "auto-approved")` returns `orchestrate` for an orchestrator and `execute` for `child` or `None`. Both hosts' `run_queue` short-circuit `action == "orchestrate"` to `dispatch_orchestrator_item`.
- Missed: `set_plan_approved` runs `aw set auto-approved`, and `status_set.py` gates that target on `orchestrator_readiness.review_readiness(..., ask=False)` for an orchestrator. An unready fixture is refused, the refusal is caught, and the test sees no auto-approval at all (PR-002).

### Step R2

- Checked: E/V bijection 4/4. Every V-item demands pasted diffs and runner output. `Item-Dependencies: none` is correct for Order 1 of a one-child Set. `From-Backlog: 85guy-hag49` and `Blocks-Release: next` match the backlog item.
- E-03 told the executor to "patch the item executor". `tests/test_orchestrator_retirement.py::DispatchRunCase.drive` patches `execute_item`, which skips `execute_item_core`, so that pattern would pass on unpatched code (PR-001).
- E-02 called `execute_item_core` directly without naming its six injected host bindings (PR-003). `isolation_for_action` defaults to isolation on (PR-004). The test module has no `import pytest` (PR-005).
- Baseline at `ed34590cd`: `tests/test_runner_fullauto_and_sweep_fixes.py` + `tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn` + `tests/test_orchestrator_retirement.py::AnOrchestratorIsRetiredMidRun` gave `9 passed in 5.07s`, `0 unlisted slow tests`.

### Step R3

- Checked: no new subprocess, path, or input surface. The fix routes an already-approved orchestrator to the existing rollup path, which keeps its coverage re-check (`dispatch_orchestrator_item` calls `review_readiness(..., ask=True)`) before retirement. No security finding.

### Step R4

- Checked: the run-start probe gate skips orchestrators whose action is not `orchestrate`, so a newly-`orchestrate` item is covered only by the retirement-time re-check. With a current `- Coverage:` record that costs zero model calls, and with a stale one it probes, which is the documented 2.5b behavior. `item_reached_success({"action": "orchestrate", "status": "reviewed"})` is `False`, the same as the existing `execute` case, so only the comment needs updating (PR-006). Spec sync N/A is correct: the `76hik-sih74` row "Tool-set `auto-approved` ... then execute" read with the `52zoy-zeg35` refinement already means `orchestrate` for an orchestrator.

### Step S5

- Checked: no question needs a human. Test strategy, fixture readiness, and isolation settings are resolved from repository evidence and recorded as decisions D-1 to D-3.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | G executability / test validity | `oc_runipd.execute_item` calls `runner_shared.execute_item_core`; `tests/test_orchestrator_retirement.py::DispatchRunCase.drive` patches `execute_item` | Stubbing the item executor bypasses the code under test, so the E-03 test would pass on unpatched code. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 stubs `run_opencode` / `run_agy_turn`, forbids patching `execute_item`, and requires a fail-before run; V-03 demands it. |
| PR-002 | MEDIUM | IN-SCOPE | C compatibility (gate) | `runner_shared.set_plan_approved` (`aw set auto-approved` via `run_checked`); `status_set.py` `_ready_forward_targets` includes `"auto-approved"` and calls `review_readiness(..., ask=False)` for orchestrators | An unready orchestrator fixture is refused; the `except` prints `Failed to auto-approve` and `auto_approved` stays `False`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and E-03 require a child row, a ready child, a conforming CONFIRM row, and a current `COVERAGE_PASS` record; V-02 checks for no `Failed to auto-approve`. |
| PR-003 | MEDIUM | IN-SCOPE | G executability | `runner_shared.execute_item_core` keyword arguments `host_labels`, `spawn_executor`, `spawn_verifier`, `raw_launcher`, `run_suite_check`, `process_backlog_close` (`oc_runipd.py` passes `raw_launcher=run_opencode`) | A direct call needs six host bindings the plan did not name. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 drives `oc_runipd.execute_item`, following `TestRereviewExecutionTurn`, and allows a direct call only with every binding from `oc_runipd`. |
| PR-004 | MEDIUM | IN-SCOPE | Performance / isolation | `runner_shared.isolation_for_action` falls back to `options.get("isolate_worktree", True)` | Without `isolate_worktree: False` each review turn allocates a real worktree, risking the 2s threshold. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and E-03 set `isolate_worktree: False`. |
| PR-005 | LOW | IN-SCOPE | G executability | `tests/test_runner_fullauto_and_sweep_fixes.py` imports `unittest` only | `@pytest.mark.core` raises `NameError` without `import pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 adds `import pytest`; F-09. |
| PR-006 | LOW | IN-SCOPE | Documentation in code | Comment above `reached_success = item_reached_success(` ("rewritten it from `review` to `execute`") | The comment becomes incomplete once the bridge can write `orchestrate`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 updates the comment; V-01 demands the hunk. |
| PR-007 | LOW | IN-SCOPE | Performance | Real `aw set` subprocess plus real `retire_orchestrator` commit per host; measured `execute_item_core` tests run about 0.6-0.7s each | Two hosts in one test risk crossing the 2s slow threshold. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 splits into one test per host and names the slow-allowlist fallback. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which layer do the tests stub? | The spawn layer (`run_opencode`, `run_agy_turn`) | Stub `execute_item` (rejected: bypasses the fix); call `execute_item_core` directly (allowed only with all host bindings) | `TestRereviewExecutionTurn` precedent; PR-001, PR-003 | yes |
| D-2 | Real or mocked `set_plan_approved`? | Real, with ready orchestrator fixtures | Mock it (rejected: hides the 2.5d gate interaction the fix depends on in production) | `status_set.py` readiness gate; PR-002 | yes |
| D-3 | One cross-host test or one per host? | One per host with a shared helper | One combined test (rejected: slow-threshold risk, and a failure would not name the host) | PR-007 | yes |
| D-4 | Review tier | standard | simple | Step T answers 1 and 2 yes, 5 medium | yes |

## Round 2

This re-review ran at HEAD `39cf0a8a4a31e6c89a5b63ab525adeb2944ece92` in an isolated runner review-sweep lane worktree after `16vaf-yaj82` was demoted from `approved` to `to-review` following metadata-v2 migration and subsequent commits. The target plan at `.aw/records/plans/pending/20261121-fullautoexec-01-16vaf-yaj82-route-auto-approved-orchestrator-ipds-to-orchestrate-instead.ipd.md` was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `error: 0`, `warning: 0`, `info: 3`: 1 `IPD-Z603` on E-03 plus 2 boilerplate `IPD-C802`). Static verification against `agent_workflows/runner_shared.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/coverage_record.py`, `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_rereview_reviewed_plan.py`, `tests/test_orchestrator_retirement.py`, `tests/test_action_table_runner_parity.py`, `tests/test_runner_fallback_bindings.py`, `Makefile`, and `.aw/records/meta/16vaf-yaj82.jsonl` confirmed the bug in `runner_shared.py::execute_item_core` (`item["action"] = "execute"` and hardcoded `"progressing to execution"`) is still live and remains the sole site across `agent_workflows/`. Three metadata-v2 and hygiene findings (`PR-201`..`PR-203`) were fixed in place.

### Proofreading

Checked `.aw/records/plans/pending/20261121-fullautoexec-01-16vaf-yaj82-route-auto-approved-orchestrator-ipds-to-orchestrate-instead.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `E-03`, `Project conventions`, `Proposed changes` diagram, `V-02`, `V-03` | Instructed test fakes to write legacy `- Status: reviewed`, `- Readiness: go-pending-approval`, `## Workflow history`, and assert `- Status: auto-approved` / `- Status: executed`, and omitted committing `.aw/records/meta/<id6>.jsonl` in `E-03` | Updated to post-metadata-v2 `artifact_meta.append` (`op: "review"` with `review_kind: "gate"`, `verdict`, `readiness: "go-pending-approval"` + `op: "transition"` `to-review -> reviewed`), `status: auto-approved` / `status: executed` assertions (`artifact_meta.read` or front-matter mirror), `plan_role` log lookup in `plan_kind_from_file`, and committing `.aw/records/meta/<id6>.jsonl` alongside fixtures | PR-201, metadata-v2 compatibility of test fixtures and assertions. |
| Line 50, `E-03`, `E-04`, `V-04`, `Approval and execution gate` | Leftover `E-NEW` template boilerplate line; E-03 triggered `IPD-Z603`; `E-04`/`V-04` demanded zero repo-wide errors on `aw check all --agent`; gate cited legacy `- Status:`, `- Scope-Paths:`, `- Blocks-Release:` bullets | Removed `E-NEW` boilerplate; tightened E-03 wording; refined `aw check all --agent` to require zero new findings or regressions introduced by this plan; updated gate to cite `.aw/records/meta/16vaf-yaj82.jsonl` (`status: approved`, `scope_paths`, `blocks_release: next`) and `aw backlog set done 85guy-hag49` | PR-202, template hygiene, metadata-v2 alignment, and evidence feasibility. |
| `V-02` | Mentioned zero `inspect`/`ast` checks only in prose | Added concrete `rg -n "^(import|from) (inspect|ast)\b" tests/test_runner_fullauto_and_sweep_fixes.py` check (expecting exit 1) | PR-203, concrete P16 verification evidence. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | | | | | |

### Step T

1. Yes: `agent_workflows/runner_shared.py::execute_item_core` is the shared item executor for both `oc_runipd` and `agy_runipd`.
2. Yes: changes whether a `--full-auto` auto-approved orchestrator enters an isolated worker lane (`execute`) or orchestrator retirement (`orchestrate`).
3. No: 4 `E-*` items in 2 task groups, 2 `scope_paths`.
4. Yes: `scope_paths` in `.aw/records/meta/16vaf-yaj82.jsonl` lists `agent_workflows/runner_shared.py` and `tests/test_runner_fullauto_and_sweep_fixes.py`.
5. Yes: an incorrect action derivation could keep spending agent turns on orchestrators or misroute child/standard plans away from execution.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/16vaf-yaj82.jsonl`, `.aw/records/meta/85guy-hag49.jsonl`, `.aw/records/backlog/graduated/20261121-fullautoexec-01-85guy-hag49-full-auto-orchestrator-dispatched-as-execute.backlog.md`, `agent_workflows/runner_shared.py` (`execute_item_core:56683-56771`, `plan_kind_from_file:17479-17497`, `action_for`, `set_plan_approved:43714`, grep for `item["action"] =` across `agent_workflows/`), `agent_workflows/plan_readiness.py::is_plan_review_approved:541-555`, `agent_workflows/coverage_record.py` (`is_current:219-240`, `write:291-312`), `tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn::test_execute_item_core_rereview_demotes_and_turn_sees_to_review:479-560`, `tests/test_orchestrator_retirement.py::AnOrchestratorIsRetiredMidRun:3713-3757`, `tests/test_runner_fullauto_and_sweep_fixes.py` (confirmed `import pytest` absent, zero `inspect`/`ast` imports), `tests/test_action_table_runner_parity.py`, `tests/test_runner_fallback_bindings.py`, and `Makefile` (`test-all`, `typecheck`).

### Step R2

- Checked: 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`, `highest_e_allocated: "04"`), dependency chain (`E-01 -> E-02, E-03 -> E-04`), `scope_paths` completeness, `item_dependencies: []`, `from_backlog: "85guy-hag49"`, `blocks_release: "next"`, `Carrier-Declined` carrier on `## Deferred / out of scope`, runtime reachability of `V-01..V-04`, and post-metadata-v2 execution contract in `## Approval and execution gate`.

### Step R3

- Checked: Security and privacy full form. Routing an auto-approved orchestrator to `dispatch_orchestrator_item` preserves the retirement-time coverage re-check (`review_readiness(..., ask=True)`) and avoids allocating an unnecessary worker worktree or spending an unauthorized execute turn.

### Step R4

- Checked: Correctness and data integrity (`item["action"] = action_for(kind, "auto-approved")` matches `initialize_run` and `run_selection_policy.runner_action`; `plan_kind_from_file` reads companion log `plan_role` with text fallback; `except Exception` branch untouched; `item_reached_success` verified unchanged), anti-regression and P16 compliance (pre-E-01 fail-before requirement and `rg` `inspect`/`ast` check in `V-02`), right-sizing (4 focused E-items, 2 `scope_paths`), Mermaid diagram alignment with `E-01`, and truthful `## Spec / documentation sync` (`N/A` citing `76hik-sih74` and `52zoy-zeg35`).

### Step S5

- Checked: `## Open questions` is `No open questions.`. Recorded self-resolved decision `D-1` (`Reversible: yes`). Zero human-owned blocking questions remain (`questions: []` written to the lane outcome JSON).

### Pass 2

- Swept the revised plan to verify zero leftover `E-NEW` boilerplate, metadata-v2 alignment across `E-02`, `E-03`, `Project conventions`, `V-02`, `V-03`, and `Approval and execution gate`, `4/4` E/V bijection, and clean `aw ipd lint --phase review-finalize --agent` (`exit: 0`, `error: 0`, `warning: 0`).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R1 / R4 / Metadata v2 Test Fixture & Assertion Drift | tests/test_rereview_reviewed_plan.py:521-541; agent_workflows/plan_readiness.py::is_plan_review_approved:547-555; agent_workflows/runner_shared.py::plan_kind_from_file:17479-17497; agent_workflows/coverage_record.py::write:291-312 | `E-02`, `E-03`, `Project conventions`, `V-02`, and `V-03` instructed test fakes to write legacy `- Status: reviewed`, `- Readiness: go-pending-approval`, and `## Workflow history` lines and assert `- Status: auto-approved` / `- Status: executed`, omitted committing `.aw/records/meta/<id6>.jsonl` after `coverage_record.write` in `E-03`, and stated `plan_kind_from_file` reads only `- Kind:` text instead of companion log `plan_role` with fallback. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `Project conventions`, `Proposed changes` diagram, `V-02`, and `V-03` to use metadata-v2 `artifact_meta.append` (`op: "review"` + `op: "transition"`), `status: auto-approved`/`executed` assertions via `artifact_meta.read` or front-matter mirror, and committed `.aw/records/meta/<id6>.jsonl` companion logs. Recommendation strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R2 / S7 / Template Hygiene, Metadata v2 Gate & `aw check all` Feasibility | .aw/records/plans/pending/20261121-fullautoexec-01-16vaf-yaj82-route-auto-approved-orchestrator-ipds-to-orchestrate-instead.ipd.md:45-50,145,154-162; .aw/records/meta/16vaf-yaj82.jsonl:1 | Plan retained leftover `Add further leaves as - [ ] E-NEW ...` boilerplate at line 50; `E-04`/`V-04` demanded zero repo-wide errors from `aw check all --agent`; `Approval and execution gate` cited retired `- Status:`, `- Scope-Paths:`, and `- Blocks-Release:` bullets; and `E-03` triggered `IPD-Z603` (11 units). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `E-NEW` boilerplate; refined `aw check all --agent` to require zero new findings or regressions introduced by this plan; updated gate to cite `.aw/records/meta/16vaf-yaj82.jsonl` (`status: approved`, `scope_paths`, `blocks_release: next`) and `aw backlog set done 85guy-hag49`; tightened `E-03` phrasing. Recommendation strength: strong. |
| PR-203 | LOW | IN-SCOPE | R4 / P16 Verification Completeness | GUIDING_PRINCIPLES.md#16; .aw/records/plans/pending/20261121-fullautoexec-01-16vaf-yaj82-route-auto-approved-orchestrator-ipds-to-orchestrate-instead.ipd.md:35,137 | `E-02` forbids `inspect`/`ast`/source-regex checks, but `V-02` lacked a concrete verification command confirming zero `inspect`/`ast` imports in `tests/test_runner_fullauto_and_sweep_fixes.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `rg -n "^(import|from) (inspect|ast)\b" tests/test_runner_fullauto_and_sweep_fixes.py` (expecting exit 1) to `V-02`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-02`/`E-03` test fakes write `reviewed` and `go-pending-approval` after metadata-v2 migration? | Append a gate `review` event (`readiness: "go-pending-approval"`) and `transition` event (`to-review -> reviewed`) via `artifact_meta.append`, matching `tests/test_rereview_reviewed_plan.py:521-541`, and commit `.aw/records/meta/<id6>.jsonl` in `E-03`. | Write legacy `- Status:` / `- Readiness:` / `## Workflow history` text lines (fails or drifts against metadata-v2 companion logs). | `tests/test_rereview_reviewed_plan.py:521-541`; `agent_workflows/plan_readiness.py:547-555`; `agent_workflows/coverage_record.py:291-312` | yes |

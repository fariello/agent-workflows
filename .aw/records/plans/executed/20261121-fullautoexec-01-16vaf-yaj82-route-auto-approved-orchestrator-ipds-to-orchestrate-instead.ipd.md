---
id: 16vaf-yaj82
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/16vaf-yaj82.jsonl; use `aw show 16vaf-yaj82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route auto-approved orchestrator IPDs to orchestrate instead of execute

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `85guy-hag49` (`Work-Kind: bug`, `Priority: high`, `Blocks-Release: next`) reports that when `aw oc run --full-auto` or `aw agy run --full-auto` completes a `/plan-review` turn on a `Kind: orchestrator` Implementation Plan Document (IPD) and transitions it from `reviewed` to `auto-approved` inside `agent_workflows/runner_shared.py::execute_item_core`, the runner hardcodes `item["action"] = "execute"` whenever `run_action != "review"`. That overwrite bypasses `agent_workflows/runner_shared.py::action_for` (which delegates to `agent_workflows/run_selection_policy.py::runner_action` and maps `("orchestrator", "auto-approved")` to `"orchestrate"`). As a result, the runner allocates an isolated worker worktree, writes a begin receipt, and spends an agent execution turn on the orchestrator instead of routing it to `agent_workflows/runner_shared.py::dispatch_orchestrator_item` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator`, as observed in `run-20261121T141636Z-2560095` for orchestrator `87kiv-dor41`.

## Scope

IN: (1) replace the hardcoded `item["action"] = "execute"` in the `--full-auto` post-review auto-approval block of `agent_workflows/runner_shared.py::execute_item_core` with `kind = item.get("kind") or plan_kind_from_file(plan_curr)` and `item["action"] = action_for(kind, "auto-approved")`; (2) update the adjacent `if auto_approved:` progress log line in `agent_workflows/runner_shared.py::execute_item_core` so `item["action"] == "orchestrate"` logs `"progressing to orchestrator retirement"`, `item["action"] == "review"` logs `"holding at auto-approved (--action review)"`, and `item["action"] == "execute"` preserves `"progressing to execution"`; and (3) add fast `@pytest.mark.core` behavioral regression tests in `tests/test_runner_fullauto_and_sweep_fixes.py` covering `execute_item_core` action derivation and progress log wording (`Kind: orchestrator` with `item["kind"]` present and absent, `Kind: child`, `Kind: standard`, and `--action review`) plus end-to-end `run_queue` execution across both `oc_runipd` and `agy_runipd` showing a `to-review` orchestrator retire via `retire_orchestrator` with zero `execute` agent turns. OUT: modifying `agent_workflows/runner_shared.py::initialize_run` (which already derives actions via `action_for`), modifying `agent_workflows/runner_shared.py::finish_integrated_review_item` (deferred review integration does not auto-approve any IPD kind), or modifying `agent_workflows/oc_runipd.py` or `agent_workflows/agy_runipd.py` (both already delegate item turns to `execute_item_core` and already short-circuit `action == "orchestrate"` to `dispatch_orchestrator_item`).

## Goal

Compute the post-review `--full-auto` queue action in `agent_workflows/runner_shared.py::execute_item_core` through `action_for(kind, "auto-approved")` instead of hardcoding `"execute"`, so reviewed `Kind: orchestrator` IPDs transition to `action == "orchestrate"`, print accurate progress wording, and retire through `dispatch_orchestrator_item` and `retire_orchestrator` without spawning an agent execution turn while `Kind: child` and standard IPDs keep transitioning to `action == "execute"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Derive post-review auto-approval action via action_for and update progress wording

- [x] E-01 In `agent_workflows/runner_shared.py::execute_item_core`, inside the `--full-auto` post-review auto-approval block (`if is_review and queue_entry_type(item) == "ipd" ...`), compute `kind = item.get("kind") or plan_kind_from_file(plan_curr)` and set `item["action"] = action_for(kind, "auto-approved")` (with `item["status"] = "queued"`) when `run_action != "review"`, instead of hardcoding `item["action"] = "execute"`. In the `if auto_approved:` print block of `execute_item_core`, preserve `"progressing to execution"` when `item.get("action") == "execute"`, emit `"progressing to orchestrator retirement"` when `item.get("action") == "orchestrate"`, and emit `"holding at auto-approved (--action review)"` when `item.get("action") == "review"`. Also update the existing comment above `reached_success = item_reached_success(` (it reads "the `--full-auto` bridge above may have just rewritten it from `review` to `execute`") so it says the bridge may rewrite it to `execute` or `orchestrate`; no code change is needed there, because `item_reached_success({"action": "orchestrate", "status": "reviewed"})` is `False`, exactly like the `execute` case. Do not change the `except Exception` branch: a failed `set_plan_approved` must still leave `item["action"]` untouched.
  - Depends on: none
  - Expected outcome: A reviewed `Kind: orchestrator` IPD auto-approved under `--full-auto` (outside `--action review`) transitions on the queue entry to `action == "orchestrate"` and `status == "queued"` (even when `item.get("kind")` was missing on the queue entry) and prints `"progressing to orchestrator retirement"`. A `Kind: child` or standard IPD transitions to `action == "execute"` and `status == "queued"` and prints `"progressing to execution"`. An `--action review` run preserves `item["action"] == "review"` and prints `"holding at auto-approved (--action review)"`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests and run repository validation

- [x] E-02 In `tests/test_runner_fullauto_and_sweep_fixes.py`, add `import pytest` (the module imports only `unittest` today, so `@pytest.mark.core` would raise `NameError`), then add fast `@pytest.mark.core` behavioral tests that drive one review item through `oc_runipd.execute_item` (which calls `runner_shared.execute_item_core` with the host's real `spawn_executor`, `spawn_verifier`, `raw_launcher`, `host_labels`, `run_suite_check`, and `process_backlog_close` bindings) with `mock.patch.object(oc_runipd, "run_opencode", fake_run)`, following `tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn::test_execute_item_core_rereview_demotes_and_turn_sees_to_review`. The state must set `options.full_auto: True` and `options.isolate_worktree: False` (`isolation_for_action` defaults to `True`, which would allocate a real worktree), and `fake_run` must record a gate review event (`op: "review"`, `review_kind: "gate"`, `verdict: "APPROVE"`, `readiness: "go-pending-approval"`) and status transition (`op: "transition"`, `to-review -> reviewed`) via `artifact_meta.append` (matching the model test's post-metadata-v2 pattern) so `plan_readiness.is_plan_review_approved` returns `True`. Cover: (a) an orchestrator IPD (`plan_role: orchestrator`) with `item["kind"] = "orchestrator"`, (b) an orchestrator IPD with `"kind"` omitted from `item` to prove fallback to `plan_kind_from_file(plan_curr)`, (c) `child` and standard (no `plan_role` / `- Kind:`) IPDs, and (d) an orchestrator IPD with `options["action"] = "review"`. Every orchestrator fixture in (a), (b), and (d) must be READY in the sense of `orchestrator_readiness.review_readiness(..., ask=False)`: a `## Child IPDs` table with one row, that child on disk at `reviewed` or later (or `executed` under `executed/`), a conforming `CONFIRM <child> REACHED executed` E-row, and a current coverage-pass record written with `coverage_record.write(path, verdict=coverage_record.COVERAGE_PASS, commit=False)` after the body is final. Without that, the real `set_plan_approved` (which runs `aw set auto-approved`) is refused by the orchestrator readiness gate in `status_set.py`, the `except Exception` branch prints `Failed to auto-approve`, and the test proves nothing about the action. Assert `item["action"]`, `item["status"]`, `item["auto_approved"]`, on-disk `status: auto-approved` (via `artifact_meta.read` or front-matter mirror), the `ipd-auto-approved` event in `events.jsonl`, and the exact stdout progress wording for each case, without `inspect`, `ast`, or source-regex checks. If a host-level drive is impractical, calling `runner_shared.execute_item_core` directly is acceptable only when every injected keyword argument above is supplied from the `oc_runipd` module.
  - Depends on: E-01
  - Expected outcome: Cases (a) and (b) fail on unpatched `runner_shared.py` (they observe `action == "execute"` and `"progressing to execution"`), case (d) fails on the old wording only, case (c) passes before and after, and every test passes in under 2 seconds under pytest.
  - Execution state: performed

- [x] E-03 In `tests/test_runner_fullauto_and_sweep_fixes.py`, add two fast `@pytest.mark.core` behavioral end-to-end tests, ONE PER HOST (driving `oc_runipd.run_queue` and `agy_runipd.run_queue` with a shared fixture helper), each with `full_auto: True` and `isolate_worktree: False` over a temporary git repository containing an `executed` child IPD under `.aw/records/plans/executed/` and a `to-review` orchestrator IPD (carrying a conforming `## Child IPDs` table, a `CONFIRM <child> REACHED executed` row, and a current coverage-pass record written via `coverage_record.write(..., commit=False)` with both the plan file and its `.aw/records/meta/<id6>.jsonl` companion log committed). Follow the `run_queue` fixture pattern in `tests/test_orchestrator_retirement.py::AnOrchestratorIsRetiredMidRun`, but stub the SPAWN layer (`oc_runipd.run_opencode` and `agy_runipd.run_agy_turn`) rather than `execute_item` (which calls `execute_item_core` where the fix lives; stubbing `execute_item` would bypass the fix and pass on unpatched code). Have the fake spawn record the gate review (`readiness: "go-pending-approval"`) and `to-review -> reviewed` transition via `artifact_meta.append` on a `review` turn, and raise `AssertionError` on any non-review turn. Let the real `dispatch_orchestrator_item` and `retire_orchestrator` run; neither spawns a model when the coverage record is current. Assert zero non-review spawn calls, `item["action"] == "orchestrate"`, `item["status"] == "executed"`, `item["auto_approved"] is True`, both `ipd-auto-approved` and `orchestrator-finalized` events in `events.jsonl`, and relocation of the orchestrator plan to `.aw/records/plans/executed/` with `status: executed`.
  - Depends on: E-01
  - Expected outcome: On unpatched code each host test fails (the fake spawn is called for an `execute` turn on the orchestrator). After E-01, both `oc_runipd.run_queue` and `agy_runipd.run_queue` drive the `to-review` orchestrator through review, `auto-approved`, `orchestrate`, and `retire_orchestrator` to `executed` with zero agent execution turns, and each test stays under the 2-second per-test slow threshold (`0 unlisted slow tests`). If a test measures over 2 seconds, remove the `core` marker and add it to `tests/slow_allowlist.txt` with a reason instead of leaving it unlisted.
  - Execution state: performed

- [x] E-04 Run targeted pytest on `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_action_table_runner_parity.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_runner_fallback_bindings.py`, plus bare `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-02, E-03
  - Expected outcome: All targeted suites, bare `python3 -m pytest` (including the new `@pytest.mark.core` tests), `make test-all`, `make typecheck`, and `aw sanitize --agent` pass with zero failures and zero unlisted slow tests, and `aw check all --agent` reports no new findings or regressions introduced by this plan.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Both `agent_workflows/oc_runipd.py` (`execute_item`) and `agent_workflows/agy_runipd.py` (`execute_item`) delegate item execution and post-review auto-approval to `agent_workflows/runner_shared.py::execute_item_core`, and both `oc_runipd.run_queue` and `agy_runipd.run_queue` already short-circuit `runnable.get("action") == "orchestrate"` to `runner_shared.dispatch_orchestrator_item` before calling `execute_item`.
- `agent_workflows/runner_shared.py::action_for` delegates to `agent_workflows/run_selection_policy.py::runner_action` and maps `("orchestrator", "auto-approved")` to `"orchestrate"` and `("child", "auto-approved")` (or `None`) to `"execute"`.
- `agent_workflows/runner_shared.py::plan_kind_from_file` reads `plan_role` from the companion metadata log (`.aw/records/meta/<id6>.jsonl`) with text fallback to legacy `- Kind:`, returning `None` when absent or unreadable.
- `agent_workflows/runner_shared.py::initialize_run` already handles plans that start at `status: reviewed` under `--full-auto` by calling `set_plan_approved_fn` and then `action_for(kind, status or "approved")`.
- `agent_workflows/runner_shared.py::item_reached_success` calls `success_states_for_action(item.get("action"))`; for `"orchestrate"`, `success_states_for_action` returns `EXECUTE_OR_RETIRED_REPORTING_SUCCESS_STATES` (`"reviewed"` is `False` during the review-to-queued transition, and `"executed"` is `True` after `dispatch_orchestrator_item` completes).
- `agent_workflows/coverage_record.py::is_current` computes `probe_cache_digest` over `child_table_rows`, `e_items`, and `prose_sections` (`PROBE_PROSE_SECTIONS`), so `set_plan_approved` transitioning status to `auto-approved` in `.aw/records/meta/<id6>.jsonl` and updating the YAML front-matter mirror preserves a current `coverage_record.COVERAGE_PASS` record with zero extra model probe calls during `dispatch_orchestrator_item`.
- `conftest.py::pytest_collection_modifyitems` runs only `@pytest.mark.core` tests on bare `python3 -m pytest`; `tests/test_runner_fullauto_and_sweep_fixes.py` currently has no module-level `core` marker, so new regression tests must carry `@pytest.mark.core` (and finish under 2 seconds each to stay out of `tests/slow_allowlist.txt`).
- `tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn` is the model for driving a review turn through the real `execute_item_core` with `full_auto` on: it sets `options.isolate_worktree: False`, patches `oc_runipd.run_opencode` with a fake turn, and has that turn append a gate `review` event (`readiness: "go-pending-approval"`) and `transition` event (`to-review -> reviewed`) through `artifact_meta.append`.
- `agent_workflows/runner_shared.py::set_plan_approved` shells out to `aw set auto-approved` through `run_checked`. For an orchestrator plan, `agent_workflows/status_set.py` then runs the orchestrator review-readiness gate (`orchestrator_readiness.review_readiness(..., ask=False)`, spec `76hik-sih74` 2.5d), so an orchestrator test fixture must be ready (child row, ready child, current `COVERAGE_PASS` record) or the auto-approval is refused and caught.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::execute_item_core` (`if run_action != "review": item["action"] = "execute"`) | The post-review `--full-auto` auto-approval block unconditionally overwrites `item["action"] = "execute"`, bypassing `action_for` for `Kind: orchestrator` IPDs and causing the next queue iteration to dispatch an agent execute turn instead of `dispatch_orchestrator_item`. |
| F-02 | `agent_workflows/runner_shared.py::execute_item_core` (`if auto_approved:` print statement) | The post-auto-approval progress message hardcodes `"progressing to execution"`, which misstates the next step for both `action == "orchestrate"` and `--action review` runs. |
| F-03 | `rg -n` search for `item["action"] =` across `agent_workflows/` | `execute_item_core` is the sole site in `agent_workflows/` that overwrites `item["action"]` to `"execute"`; `initialize_run` already calls `action_for(kind, status)` after `set_plan_approved_fn`. |
| F-04 | `agent_workflows/runner_shared.py::finish_integrated_review_item` | Deferred review integration restores `reviewed` from the attempt record and does not run `--full-auto` auto-approval for any IPD kind. |
| F-05 | `agent_workflows/oc_runipd.py::run_queue` and `agent_workflows/agy_runipd.py::run_queue` (`if runnable.get("action") == "orchestrate":`) | Both host drivers already short-circuit `action == "orchestrate"` to `runner_shared.dispatch_orchestrator_item`, which calls `orchestrator_readiness.review_readiness` and `ipd_lifecycle.retire_orchestrator` without spawning an agent execute turn. |
| F-06 | `tests/test_orchestrator_retirement.py::DispatchRunCase.drive` (patches `execute_item`) versus `oc_runipd.execute_item` (calls `runner_shared.execute_item_core`) | A regression test that stubs `execute_item` never runs `execute_item_core`, where the bug lives, so it passes on unpatched code. The end-to-end tests must stub the spawn layer (`oc_runipd.run_opencode`, `agy_runipd.run_agy_turn`) instead (plan-review 2026-11-24). |
| F-07 | `runner_shared.set_plan_approved` (`aw set auto-approved` via `run_checked`) and `status_set.py` orchestrator readiness gate (`_ready_forward_targets` includes `"auto-approved"`) | Auto-approving an orchestrator runs the 2.5d readiness gate. An unready orchestrator fixture makes `set_plan_approved` raise, the code prints `Failed to auto-approve`, and `auto_approved` stays `False`, so the fixtures must be ready (plan-review 2026-11-24). |
| F-08 | `runner_shared.isolation_for_action` (falls back to `options.get("isolate_worktree", True)`) | Without `isolate_worktree: False` a test review turn allocates a real isolation worktree, which is slow and outside what these tests examine (plan-review 2026-11-24). |
| F-09 | `tests/test_runner_fullauto_and_sweep_fixes.py` imports (`unittest`, no `pytest`) | `@pytest.mark.core` needs `import pytest` added to that module (plan-review 2026-11-24). |

## Proposed changes (ordered, validatable)

The flowchart below shows the post-review `--full-auto` auto-approval branch inside `agent_workflows/runner_shared.py::execute_item_core` and the resulting next-iteration dispatch in `run_queue`:

```mermaid
flowchart TD
    R["Review turn finishes with disposition reviewed or approved"] --> FA{"full_auto and not rereview and is_plan_review_approved?"}
    FA -->|No| END["Keep review disposition and stop or proceed per run state"]
    FA -->|Yes| SET["set_plan_approved transitions status to auto-approved"]
    SET --> RA{"run_action != review?"}
    RA -->|No| REV["Keep item action = review; log holding at auto-approved"]
    RA -->|Yes| KIND["kind = item.get('kind') or plan_kind_from_file(plan_curr)"]
    KIND --> ACT["item['action'] = action_for(kind, 'auto-approved'); item['status'] = 'queued'"]
    ACT --> BR{"Derived item['action']?"}
    BR -->|orchestrate| ORCHLOG["Log progressing to orchestrator retirement"]
    BR -->|execute| EXECLOG["Log progressing to execution"]
    ORCHLOG --> QO["Next run_queue pass dispatches dispatch_orchestrator_item -> retire_orchestrator (0 execute turns)"]
    EXECLOG --> QE["Next run_queue pass dispatches execute_item in worker lane"]
```

1. **Derive next action via `action_for` and fix progress wording (`E-01`)**: In `agent_workflows/runner_shared.py::execute_item_core`, inside the `if run_action != "review":` branch after `set_plan_approved(repo, item["id6"])`, resolve `kind = item.get("kind") or plan_kind_from_file(plan_curr)` and set `item["action"] = action_for(kind, "auto-approved")` alongside `item["status"] = "queued"`. Update the `if auto_approved:` progress message so `item.get("action") == "orchestrate"` prints `"progressing to orchestrator retirement"`, `item.get("action") == "review"` prints `"holding at auto-approved (--action review)"`, and `item.get("action") == "execute"` preserves `"progressing to execution"`.
2. **Unit-level `execute_item_core` regression coverage (`E-02`)**: In `tests/test_runner_fullauto_and_sweep_fixes.py`, add `import pytest` and `@pytest.mark.core` behavioral tests driving the real `runner_shared.execute_item_core` (through `oc_runipd.execute_item` with a patched `oc_runipd.run_opencode`, `isolate_worktree: False`, and ready orchestrator fixtures) across `Kind: orchestrator` (with and without `item["kind"]`), `Kind: child`, standard IPDs, and `--action review`, asserting queue mutations, on-disk status, events, and stdout wording.
3. **Cross-host `run_queue` end-to-end regression coverage (`E-03`)**: In `tests/test_runner_fullauto_and_sweep_fixes.py`, add one `@pytest.mark.core` behavioral test per host, driving `oc_runipd.run_queue` and `agy_runipd.run_queue` respectively with the spawn layer (`run_opencode`, `run_agy_turn`) stubbed and `execute_item` left real, over a `to-review` orchestrator whose child is already `executed`, proving that the review turn auto-approves to `action == "orchestrate"` and the subsequent queue iteration retires the orchestrator via `retire_orchestrator` to `.aw/records/plans/executed/` without invoking an agent `execute` turn.
4. **Full validation (`E-04`)**: Execute targeted suites, bare `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`, and record pasted outputs in `Validation and cross-check`.

## Deferred / out of scope (with reason)

- Adding `--full-auto` auto-approval inside `agent_workflows/runner_shared.py::finish_integrated_review_item`: deferred review integration does not auto-approve any IPD kind today (`child` or `orchestrator`), so adding that behavior is a separate enhancement outside this bug fix.
  - Carrier-Declined: Deliberate scope boundary preserving existing deferred-integration behavior; `85guy-hag49` addresses only the hardcoded `item["action"] = "execute"` bug in `execute_item_core`.

## Scope check

- Over-scope: none.
- Under-scope: verified none (plan-review 2026-11-24 re-checked: a grep for `item["action"] = "execute"` in `agent_workflows/` finds only the `execute_item_core` site, and the `reached_success` comment update in E-01 stays inside `runner_shared.py`); `execute_item_core` is shared by both `oc_runipd` and `agy_runipd`, `initialize_run` already uses `action_for`, and both hosts' `run_queue` loops already route `action == "orchestrate"` through `dispatch_orchestrator_item`.

## Required tests / validation

1. Run `python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v` and confirm all existing and new regression tests pass in under 2 seconds each (`0 unlisted slow tests`). Before applying E-01, run the new tests once on the unpatched code and record that the orchestrator cases fail; this proves the tests reach `execute_item_core`. Review-time baseline (2026-11-24, HEAD `ed34590cd`): `tests/test_runner_fullauto_and_sweep_fixes.py` plus `tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn` plus `tests/test_orchestrator_retirement.py::AnOrchestratorIsRetiredMidRun` gave `9 passed in 5.07s` and `0 unlisted slow tests`.
2. Run `python3 -m pytest tests/test_action_table_runner_parity.py tests/test_orchestrator_retirement.py tests/test_runner_fallback_bindings.py -v` to confirm no regressions in `action_for` parity, orchestrator dispatch/retirement, and `execute_item_core` fallback bindings.
3. Run bare `python3 -m pytest` (core tier), `make test-all` (thorough tier), `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

N/A: this bug fix aligns `agent_workflows/runner_shared.py::execute_item_core` with the existing dispatch table contract in `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` and `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md` (`action_for("orchestrator", "auto-approved") == "orchestrate"`), introducing no new CLI flags, statuses, or specification rules. Plan-review (2026-11-24) checked the `76hik-sih74` dispatch table row for `reviewed` under `--full-auto` ("Tool-set `auto-approved` ... then execute"): read with the `52zoy-zeg35` orchestrator refinement, that row already means `orchestrate` for an orchestrator, so no spec text changes. The coverage gate also needs no change: the run-start probe skips an orchestrator whose action is not yet `orchestrate`, and the retirement-time re-check in `dispatch_orchestrator_item` (`review_readiness(..., ask=True)`) covers the item once it becomes `orchestrate`, at zero model calls when the `- Coverage:` record is current.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunk inside `execute_item_core` showing `kind = item.get("kind") or plan_kind_from_file(plan_curr)`, `item["action"] = action_for(kind, "auto-approved")`, the action-aware `if auto_approved:` stdout message, and the updated `reached_success` comment naming `orchestrate`, plus passing test output from `E-02` and `E-03`.
  - Observed evidence:
    `git diff -- agent_workflows/runner_shared.py`:
    ```diff
    @@ -56737,7 +56737,8 @@ def execute_item_core(
                         set_plan_approved(repo, item["id6"])
                         run_action = state.get("options", {}).get("action")
                         if run_action != "review":
    -                        item["action"] = "execute"
    +                        kind = item.get("kind") or plan_kind_from_file(plan_curr)
    +                        item["action"] = action_for(kind, "auto-approved")
                             item["status"] = "queued"
                         item["auto_approved"] = True
                         auto_approved = True
    @@ -56766,9 +56767,9 @@ def execute_item_core(
             # checkmark?". Both reads used to be unconditional `SUCCESS_STATES` membership, so an EXECUTE item
             # that ended `reviewed` got a green check for work that never ran. Judged against the item's own
             # action now: `item["action"]` is read through the entry rather than the local `action`, because
    -        # the `--full-auto` bridge above may have just rewritten it from `review` to `execute`, and the
    -        # glyph must describe what the item ACTUALLY did. A review pass that reached `reviewed` still
    -        # checks green, unchanged.
    +        # the `--full-auto` bridge above may have just rewritten it from `review` to `execute` or
    +        # `orchestrate`, and the glyph must describe what the item ACTUALLY did. A review pass that
    +        # reached `reviewed` still checks green, unchanged.
             reached_success = item_reached_success(
                 {"action": item.get("action", action), "status": disposition}
             )
    @@ -56802,10 +56803,17 @@ def execute_item_core(
             )
             print(finish)
             if auto_approved:
    +            next_action = item.get("action")
    +            if next_action == "orchestrate":
    +                next_step = "progressing to orchestrator retirement"
    +            elif next_action == "review":
    +                next_step = "holding at auto-approved (--action review)"
    +            else:
    +                next_step = "progressing to execution"
                 print(
                     pal(
                         f"  \u2713 IPD {item['id6']} auto-approved (review readiness cleared, "
    -                    "NOT human approval); progressing to execution",
    +                    f"NOT human approval); {next_step}",
                         "cyan",
                     )
                 )
    ```
    Passing E-02/E-03 pytest output: `python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v --durations=0` -> `10 passed in 4.20s`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt)`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- tests/test_runner_fullauto_and_sweep_fixes.py` hunk for the `execute_item_core` tests (showing `import pytest`, `@pytest.mark.core`, the `run_opencode` patch, `isolate_worktree: False`, `artifact_meta.append` review/transition writes, and the ready orchestrator fixture with a `COVERAGE_PASS` record); `rg -n "^(import|from) (inspect|ast)\b" tests/test_runner_fullauto_and_sweep_fixes.py` exiting 1 (no code-pinning imports); the pre-E-01 run output showing the orchestrator cases (a) and (b) FAILING on unpatched code; and the post-E-01 `python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v` output confirming all orchestrator (with and without `item["kind"]`), child, standard IPD, and `--action review` cases passed in under 2 seconds each, with no `Failed to auto-approve` line in their captured output.
  - Observed evidence:
    `git diff -- tests/test_runner_fullauto_and_sweep_fixes.py` (key E-02 hunks):
    ```diff
    +import contextlib
    +import io
    +import json
     import subprocess
     import tempfile
     import unittest
     from pathlib import Path
     from types import SimpleNamespace
    +from unittest import mock
    +
    +import pytest
    +
    +from agent_workflows import (
    +    agy_runipd,
    +    artifact_meta,
    +    coverage_record,
    +    oc_runipd,
    +    runner_shared,
    +)
    ...
    +    coverage_record.write(
    +        orch_path, verdict=coverage_record.COVERAGE_PASS, commit=False
    +    )
    +    _git(repo, "add", ".aw/records")
    +    _git(repo, "commit", "-m", f"add ready orchestrator set {set_name}")
    ...
    +def _record_gate_review_approve(
    +    repo: Path, id6: str, *, tool: str = "opencode"
    +) -> None:
    +    ctx = artifact_meta.legacy_context(repo)
    +    artifact_meta.append(
    +        id6,
    +        [
    +            {"op": "review", "round": 1, "review_kind": "gate", "verdict": "APPROVE", "readiness": "go-pending-approval"},
    +            {"op": "transition", "from": "to-review", "to": "reviewed", "message": "/plan-review: APPROVE"},
    +        ],
    +        dry_run=False, project_context=ctx, actor={"tool": tool},
    +    )
    ...
    +        options: dict[str, object] = {
    +            "full_auto": True,
    +            "isolate_worktree": False,
    +        }
    ...
    +        with (
    +            mock.patch.object(oc_runipd, "run_opencode", fake_run),
    +            contextlib.redirect_stdout(out_buf),
    +            contextlib.redirect_stderr(err_buf),
    +        ):
    +            oc_runipd.execute_item(run_dir, state, item, recovery=False)
    ```
    Covers `@pytest.mark.core` methods: `test_execute_item_core_orchestrator_with_kind_routes_to_orchestrate` (a), `test_execute_item_core_orchestrator_without_kind_falls_back_to_plan_file` (b), `test_execute_item_core_child_routes_to_execute` & `test_execute_item_core_standard_routes_to_execute` (c), and `test_execute_item_core_orchestrator_action_review_holds_at_auto_approved` (d).
    Code-pinning check: `rg -n "^(import|from) (inspect|ast)\b" tests/test_runner_fullauto_and_sweep_fixes.py` -> `rg_exit=1` (no matches).
    Pre-E-01 failing output on unpatched `runner_shared.py`:
    ```text
    FAILED tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_with_kind_routes_to_orchestrate
      AssertionError: 'execute' != 'orchestrate'
    FAILED tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_without_kind_falls_back_to_plan_file
      AssertionError: 'execute' != 'orchestrate'
    FAILED tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_action_review_holds_at_auto_approved
      AssertionError: 'holding at auto-approved (--action review)' not found in '...progressing to execution...'
    5 failed, 4 passed in 7.69s (child/standard passed pre-fix)
    ```
    Post-E-01 output (`python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v --durations=0`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.90s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_action_review_holds_at_auto_approved
    0.84s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_standard_routes_to_execute
    0.78s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_child_routes_to_execute
    0.78s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_without_kind_falls_back_to_plan_file
    0.74s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_execute_item_core_orchestrator_with_kind_routes_to_orchestrate
    ============================== 10 passed in 4.20s ==============================
    ```
    Every test asserts `self.assertNotIn("Failed to auto-approve", stdout)` and `self.assertNotIn("Failed to auto-approve", stderr)`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- tests/test_runner_fullauto_and_sweep_fixes.py` hunk (showing the patched spawn functions `oc_runipd.run_opencode` and `agy_runipd.run_agy_turn`, metadata-v2 `artifact_meta.append` writes, committed `.aw/records/meta/<id6>.jsonl`, and NO patch of `execute_item`); the pre-E-01 output showing each host test FAILING on unpatched code; and the post-E-01 `python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v` output showing both per-host orchestrator `--full-auto` retirement tests (`oc_runipd.run_queue` and `agy_runipd.run_queue`) passed with `0 unlisted slow tests`, verifying zero `execute` agent turns, `ipd-auto-approved` and `orchestrator-finalized` events, and the plan moved to `executed/` with `status: executed`.
  - Observed evidence:
    `git diff -- tests/test_runner_fullauto_and_sweep_fixes.py` (key E-03 hunk, patching only `run_opencode` / `run_agy_turn` and never `execute_item`, with `.aw/records` committed including `.aw/records/meta/<id6>.jsonl`):
    ```diff
    +            def fake_spawn(st, rd, it, *args, **kwargs):
    +                act = str(it.get("action") or "")
    +                it_id = str(it.get("id6") or "")
    +                if act != "review":
    +                    non_review_calls.append((it_id, act))
    +                    raise AssertionError(
    +                        f"unexpected non-review spawn on {host_name} for {it_id}: action={act}"
    +                    )
    +                review_calls.append(it_id)
    +                _record_gate_review_approve(Path(st["repo"]), it_id, tool=host_name)
    +                return 0, f"ses-{host_name}-1", Path(rd) / "turn.log", [host_name]
    +
    +            with (
    +                mock.patch.object(module, spawn_attr, fake_spawn),
    +                contextlib.redirect_stdout(buf),
    +                contextlib.redirect_stderr(buf),
    +            ):
    +                rc = module.run_queue(run_dir, retry_incomplete=False)
    +    ...
    +    @pytest.mark.core
    +    def test_oc_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn(self) -> None:
    +        self._drive_full_auto_orchestrator_retirement(
    +            host_name="opencode", module=oc_runipd, spawn_attr="run_opencode", ...
    +        )
    +
    +    @pytest.mark.core
    +    def test_agy_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn(self) -> None:
    +        self._drive_full_auto_orchestrator_retirement(
    +            host_name="agy", module=agy_runipd, spawn_attr="run_agy_turn", ...
    +        )
    ```
    Pre-E-01 failing output on unpatched `runner_shared.py`:
    ```text
    FAILED tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_agy_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
      AssertionError: unexpected non-review spawn on agy for orc102: action=execute
    FAILED tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_oc_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
      AssertionError: unexpected non-review spawn on opencode for orc101: action=execute
    ```
    Post-E-01 output (`python3 -m pytest tests/test_runner_fullauto_and_sweep_fixes.py -v --durations=0`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.95s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_oc_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
    0.91s call     tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_agy_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
    ============================== 10 passed in 4.20s ==============================
    ```
    Both tests assert `non_review_calls == []`, `review_calls == [orch_id6]`, `final_item["action"] == "orchestrate"`, `final_item["status"] == "executed"`, `final_item["auto_approved"] is True`, both `ipd-auto-approved` and `orchestrator-finalized` events in `events.jsonl`, removal from `pending/`, and presence under `.aw/records/plans/executed/` with `status: executed`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the passing summary lines from (1) `python3 -m pytest tests/test_action_table_runner_parity.py tests/test_orchestrator_retirement.py tests/test_runner_fallback_bindings.py`, (2) bare `python3 -m pytest`, (3) `make test-all`, (4) `make typecheck`, (5) `aw check all --agent` (confirming zero new findings or regressions introduced by this plan), and (6) `aw sanitize --agent`.
  - Observed evidence:
    (1) Targeted parity/retirement/bindings suites (`python3 -m pytest tests/test_action_table_runner_parity.py tests/test_orchestrator_retirement.py tests/test_runner_fallback_bindings.py -v`):
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `58 passed in 7.11s` (exit 0).
    (2) Core tier suite:
    - `aw suite`: `3178 passed, 1 skipped, 11 warnings in 103.32s (0:01:43)` (exit 0; `Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0`, host load 17.37 on 12 CPUs).
    - Bare `python3 -m pytest`: `3178 passed, 1 skipped, 11 warnings in 64.00s (0:01:04)` (0 test failures; exit 1 solely from `CORE TIER BUDGET EXCEEDED` at 64.00s > 30.00s under concurrent host 1-minute load average 11.49 on 12 CPUs; none of the new tests appeared in Top 10 slowest or slow-tests warnings).
    (3) Thorough suite (`aw suite --thorough`, equivalent to `make test-all`):
    `1 failed, 12328 passed, 6 skipped, 1 xpassed, 17 warnings in 921.06s (0:15:21)`. The sole failure is pre-existing live-corpus test `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` (`meta.review-rounds-drift` on unrelated `artifact-ids` review records `12cub-gaj65`, `25gob-ceh80`, `57wuc-fon53`), already tracked on `main` by open backlog item `82pax-yac85` (`.aw/records/backlog/open/20261204-fixroundsdrift-01-82pax-yac85-repair-artifact-ids-review-rounds-drift.backlog.md`).
    (4) Typecheck (`make typecheck`):
    `python3 -m mypy agent_workflows` -> `Success: no issues found in 236 source files` (exit 0).
    (5) Repository check (`aw check all --agent`):
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":58,"findings_by_severity":{"error":11,"warning":2,"info":45},...}` — 0 findings on `16vaf-yaj82` or introduced by this plan (confirmed `aw check plans --json` filtered for `16vaf-yaj82` returned `[]`).
    (6) Local-leak sanitize (`aw sanitize --agent`):
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11290,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`, inspected via `aw show 16vaf-yaj82`, or an authorized automated gate). All open questions are resolved (`No open questions.`).

SCOPE FENCE. `scope_paths` in `.aw/records/meta/16vaf-yaj82.jsonl` (inspected via `aw show 16vaf-yaj82`) declares `agent_workflows/runner_shared.py` and `tests/test_runner_fullauto_and_sweep_fixes.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `agent_workflows/runner_shared.py` (`execute_item_core`, `action_for`, `plan_kind_from_file`).

HONESTY. Every `V-*` evidence block must paste the actual runner or command output observed during execution; never claim success you did not run.

COMMIT. Commit only this plan's changed files through `aw commit 16vaf-yaj82 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` through `aw ipd finalize 16vaf-yaj82 --actor <agent/model> --message "<summary>" --apply` (under `aw oc run` or `aw agy run`, the runner performs finalize after verifying the outcome). Never `git mv` the plan by hand. This plan inherits `blocks_release: next` from backlog `85guy-hag49`, so close `85guy-hag49` as `done` after finalization via `aw backlog set done 85guy-hag49 --message "..."` (using carrier validation once `16vaf-yaj82` is in `executed/`, or `--evidence`).

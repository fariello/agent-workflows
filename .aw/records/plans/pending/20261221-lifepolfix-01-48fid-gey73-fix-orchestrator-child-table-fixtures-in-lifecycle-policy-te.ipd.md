---
id: 48fid-gey73
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/48fid-gey73.jsonl; use `aw show 48fid-gey73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix orchestrator child-table fixtures in lifecycle policy tests and add fallback regression coverage

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace the stale placeholder child identifier `c0ch01` in the orchestrator fixtures of `tests/test_lifecycle_policy_automated_advances.py` and `tests/test_lifecycle_policy_inventory.py` with each fixture's real child artifact identifier (`orc001` and `spy004`). Add behavioral regression tests covering commit `a6a1d8e85`'s active-order fallback and fail-closed `unauthored-child-rows` boundary (backlog `25kuk-dum55`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align lifecycle policy orchestrator test fixtures with their real child plans

- [x] E-01 Update `OrchestratorRollupPolicyTests` in `tests/test_lifecycle_policy_automated_advances.py` so `orc000` explicitly declares `orc001` in its child table and checklist, place `orc001` in `disposition="executed"`, and add behavioral tests for retired-child resolution, active-order fallback, and fail-closed `unauthored-child-rows` refusal before `runner.retire_orchestrator`.
  1. Add a small local helper (for example `_orchestrator_body_for_child(child_id6: str, child_filename: str = "child.ipd.md") -> str`) in `tests/test_lifecycle_policy_automated_advances.py` that renders a valid orchestrator body whose `E-01` row reads `CONFIRM <child_id6> REACHED executed` and whose `## Child IPDs, sequence, and dependencies` table declares `| 01 | \`<child_id6>\` | \`<child_filename>\` | Child 1. | none |`.
  2. In `OrchestratorRollupPolicyTests.setUp`:
     - Pass `disposition="executed"` when creating `self.child` (`orc001`) so the executed child lives under `.aw/records/plans/executed/` rather than `.aw/records/plans/pending/`.
     - Pass `body=_orchestrator_body_for_child("orc001", self.child.name)` when creating `self.orch` (`orc000`) so `orc000` resolves `orc001` directly by exact six-character artifact identifier (`id6`) instead of relying on the scaffold placeholder `c0ch01` and the `active_orders` fallback.
  3. Add three focused behavioral test methods on `OrchestratorRollupPolicyTests` (using zero source-inspection assertions, and mocking `agent_workflows.orchestrator_readiness.review_readiness` to `mock.Mock(ready=True, findings=())` on tests that reach `ORCH_DISPATCH_RETIRE`, matching the existing methods in `OrchestratorRollupPolicyTests`):
     - `test_explicit_retired_child_id6_still_reaches_retire_orchestrator_policy_site`: create an orchestrator (`oset-ret`) whose `## Child IPDs` table explicitly names its Order 01 child (`orr001`) and create `orr001` with `status="superseded"` and `disposition="superseded"`. Under `conditions={"C-7": "deny"}` (with `review_readiness` mocked ready and `ipd_lifecycle.retire_orchestrator` spied), verify `runner_shared.dispatch_orchestrator_item` reaches `runner.retire_orchestrator` and returns `ORCH_DISPATCH_TERMINATE` with `reason == ORCH_REASON_FINALIZE_REFUSED`, `"policy-closed"`, and `ipd_lifecycle.ROLLUP_REFUSED_POLICY` (not `unauthored-child-rows`). Then pass `policy_override=lp.PolicyOverride(allow=("C-7",))` (with `ipd_lifecycle.retire_orchestrator` mocked to return `FinalizeResult(0, "deadbeef", "retired", {}, ())`) and verify `dispatch_orchestrator_item` calls `ipd_lifecycle.retire_orchestrator` and returns `ORCH_DISPATCH_RETIRE`.
     - `test_absent_placeholder_id6_with_active_same_order_child_uses_fallback_to_reach_policy_site`: create an orchestrator (`oset-fb`) using the default placeholder child ID (`c0ch01`, absent on disk) alongside an `executed` Order 01 child (`orf001`, `disposition="executed"`). Under `conditions={"C-7": "deny"}` (with `review_readiness` mocked ready), verify `runner_shared.dispatch_orchestrator_item` resolves Order 01 via the active-order fallback, reaches `runner.retire_orchestrator`, and refuses with `ORCH_REASON_FINALIZE_REFUSED` and `"policy-closed"` (never `unauthored-child-rows`).
     - `test_absent_declared_id6_with_only_retired_same_order_child_terminates_before_policy_site`: create an orchestrator (`oset-unauth`) whose `## Child IPDs` table declares an absent replacement ID (`gho001`) alongside only a retired Order 01 child (`oru001`, `status="superseded"`, `disposition="superseded"`). Spy on `lp.assert_registered_site` and `ipd_lifecycle.retire_orchestrator` and verify that `runner_shared.dispatch_orchestrator_item` returns `ORCH_DISPATCH_TERMINATE` with `reason == runner_shared.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS` (`"unauthored-child-rows"`), sets `item["status"] = "fail-depend"`, never invokes `lp.assert_registered_site("runner.retire_orchestrator")`, and never calls `ipd_lifecycle.retire_orchestrator`.
  - Depends on: none
  - Expected outcome: All existing and new tests in `tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests` pass, `orc000` explicitly declares `orc001`, and both the active-order fallback and fail-closed `unauthored-child-rows` boundary before `runner.retire_orchestrator` are proven behaviorally.
  - Execution state: performed

- [x] E-02 Update `BehavioralLiveEntrypointSpyTests.test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id` in `tests/test_lifecycle_policy_inventory.py` so `spy003` explicitly declares `spy004` in its child table and checklist, and assert that `runner_shared.dispatch_orchestrator_item` returns `ORCH_DISPATCH_RETIRE`.
  1. In `tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests.test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id`:
     - Create the Order 01 child `spy004` (`set="spyset3"`, `status="executed"`, `disposition="executed"`) before `orch_plan` (or bind its filename) and pass an explicit orchestrator `body=` when creating `orch_plan` (`spy003`) so `E-01` reads `CONFIRM spy004 REACHED executed` and `## Child IPDs, sequence, and dependencies` declares `| 01 | \`spy004\` | \`<spy004 filename>\` | Orch child. | none |` instead of the default `c0ch01` placeholder.
     - Capture the return value of `runner_shared.dispatch_orchestrator_item(...)` for site 3 (`runner.retire_orchestrator`) and assert `self.assertEqual(orch_decision.outcome, runner_shared.ORCH_DISPATCH_RETIRE, orch_decision.detail)` so any future early termination (such as `unauthored-child-rows`) fails immediately with the dispatch detail.
  - Depends on: none
  - Expected outcome: `tests/test_lifecycle_policy_inventory.py` passes with `spy003` resolving `spy004` directly by exact `id6`, `dispatch_orchestrator_item` returning `ORCH_DISPATCH_RETIRE`, and `"runner.retire_orchestrator"` recorded in `observed_sites`.
  - Execution state: performed

### Task group 2: Lock in commit `a6a1d8e85` active-order fallback and fail-closed retirement coverage

- [x] E-03 Add behavioral regression tests in `tests/test_post_split_orchestrator_readiness.py` verifying commit `a6a1d8e85`'s active-order fallback and fail-closed retirement boundary across `runner_shared.find_unauthored_child_rows`, `runner_shared.evaluate_set_retirement`, `runner_shared.dispatch_orchestrator_item`, and `orchestrator_readiness.review_readiness`.
  1. Add `test_absent_declared_id6_falls_back_to_active_same_order_child_in_retirement_and_readiness`:
     - Create an orchestrator (`par002`, `set="fbset"`, `order=0`, `status="to-review"`) whose `## Child IPDs` table declares an absent placeholder ID (`c0ch01`) at Order 01, plus an active same-Set child (`fbch01`, `set="fbset"`, `order=1`, `status="draft"`).
     - Verify `rs.find_unauthored_child_rows(parent.read_text(encoding="utf-8"), rs.read_set_membership(repo, "fbset"), repo=repo)` returns `((), True)`.
     - Verify `readiness.review_readiness(repo, parent, ask=False)` emits zero `CODE_CHILD_UNAUTHORED` findings and still evaluates Condition 2 against the active fallback child `fbch01` by emitting `(CODE_CHILD_STATUS, "fbch01")`.
     - Create a sibling Set (`fbset2`) with an orchestrator (`par003`, `order=0`, `status="approved"`) whose `## Child IPDs` table declares placeholder `c0ch01` alongside an `executed` Order 01 child (`fbch02`, `status="executed"`, `disposition="executed"`), write a passing coverage record on `par003`, and verify `rs.evaluate_set_retirement(repo, "fbset2")` returns `eligible=True` and `readiness.review_readiness(repo, par003, ask=False)` reports `ready=True`.
  2. Add `test_absent_declared_id6_with_only_retired_same_order_child_refuses_retirement_and_dispatch`:
     - Reuse `_setup_split_scenario(repo, parent_status="approved", rewrite_parent_row=True, include_id_col=True)` and replace the declared Order 03 replacement ID (`29bum-zag71`) in the parent orchestrator's `## Child IPDs` table with a nonexistent ID (`gho001`), leaving only the retired (`superseded`) Order 03 child `74tew-mob46` on disk (alongside `executed` Orders 01 and 02).
     - Verify `rs.find_unauthored_child_rows(parent.read_text(encoding="utf-8"), rs.read_set_membership(repo, "clientpaths"), repo=repo)` returns `(("03",), True)`.
     - Verify `rs.evaluate_set_retirement(repo, "clientpaths")` returns `eligible=False`, `reason == rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS`, and `unauthored_rows == ("03",)`.
     - Verify `rs.dispatch_orchestrator_item(...)` returns `ORCH_DISPATCH_TERMINATE` with `reason == rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS` and never invokes `ipd_lifecycle.retire_orchestrator` (verified with a mock spy), leaving the parent orchestrator in `.aw/records/plans/pending/`.
  - Depends on: none
  - Expected outcome: `tests/test_post_split_orchestrator_readiness.py` directly tests both halves of commit `a6a1d8e85` (active same-order fallback and retired-sibling fail-closed refusal) across `find_unauthored_child_rows`, `evaluate_set_retirement`, `dispatch_orchestrator_item`, and `review_readiness`.
  - Execution state: performed

### Task group 3: Full-suite and repository validation

- [x] E-04 Run the targeted orchestrator and lifecycle policy test suites, bare `python3 -m pytest`, and repository hygiene checks, then commit the three test files path-scoped via `aw commit 48fid-gey73 -- <paths>`.
  1. Run `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_post_split_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_orchestrator_child_retired.py`.
  2. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`).
  3. Run `aw check --agent` and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` contains only this plan's scope paths before committing through `aw commit 48fid-gey73 -- tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_post_split_orchestrator_readiness.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Targeted suites, full pytest suite, `aw check --agent`, and `aw sanitize --agent` all exit 0 with zero failures or errors, and changes land cleanly in a path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/record_builder.py::RecordBuilder.plan` builds orchestrator fixtures by calling `agent_workflows/ipd_authoring.py::build_skeleton(kind="orchestrator", ...)`, which emits a default `E-01 CONFIRM c0ch01 REACHED executed` row and a default `## Child IPDs, sequence, and dependencies` row `| 01 | \`c0ch01\` | TODO child plan filename | TODO what it does. | none |` unless the caller supplies an explicit `body=` argument.
- `tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests.setUp` currently creates `self.orch` (`orc000`, `set="oset"`, `order=0`, `plan_role="orchestrator"`) without `body=` and creates `self.child` (`orc001`, `set="oset"`, `order=1`, `status="executed"`) without `disposition="executed"`, so `orc000` still names `c0ch01` instead of `orc001` and `orc001` sits in `.aw/records/plans/pending/`.
- `tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests.test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id` currently creates `orch_plan` (`spy003`, `set="spyset3"`, `order=0`, `plan_role="orchestrator"`) without `body=` alongside child `spy004` (`disposition="executed"`), so `spy003` also names `c0ch01` instead of `spy004`, and the test does not assert the `OrchestratorDispatch` outcome returned by `runner_shared.dispatch_orchestrator_item`.
- `agent_workflows/runner_shared.py::dispatch_orchestrator_item` intentionally calls `decide_orchestrator_dispatch` (which calls `evaluate_set_retirement` and `find_unauthored_child_rows`) before entering the `ORCH_DISPATCH_RETIRE` branch that calls `lifecycle_policy.assert_registered_site("runner.retire_orchestrator")` and `lifecycle_policy.evaluate_transition`. An orchestrator that is not eligible for retirement (for example due to `RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS`) must not evaluate or report a lifecycle policy refusal for `ipd:approved->executed`.
- Commit `b5d9e8007` tightened `agent_workflows/runner_shared.py::find_unauthored_child_rows` so a row declaring an explicit `id6` failed when that `id6` did not exist on disk; that change caused the failure observed on `main` (`f5598aff1`) and filed as backlog item `25kuk-dum55` (`f5df158e7`).
- Commit `a6a1d8e85` (landed 20 minutes after `25kuk-dum55` was filed) restored an `active_orders` fallback in `agent_workflows/runner_shared.py::find_unauthored_child_rows` and `agent_workflows/orchestrator_readiness.py::review_readiness`: when a declared `row.id6` is absent on disk, a non-retired same-Set child at that order still resolves the row, while a retired (`superseded` or `not-executed`) same-order sibling never masks a missing replacement. Commit `a6a1d8e85` added no tests for this fallback (it modified only `tests/test_poll_for_deps.py`).
- All 28 tests in `tests/test_lifecycle_policy_automated_advances.py` and `tests/test_lifecycle_policy_inventory.py` currently pass on `main` (`dde70e2cd`), as do all 61 tests in `tests/test_post_split_orchestrator_readiness.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_orchestrator_child_retired.py`.
- Behavioral test rule (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): tests must assert observable outputs, return values, statuses, and side effects without inspecting Python source files via `inspect`, `ast`, regex, or `read_text` over `agent_workflows/`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `git show b5d9e8007`, `git show f5df158e7`, and `tests/record_builder.py::RecordBuilder.plan` | At `f5598aff1`, `OrchestratorRollupPolicyTests` (`orc000` with child `orc001`) and `BehavioralLiveEntrypointSpyTests` (`spy003` with child `spy004`) failed with `outcome='terminate'` and `reason='unauthored-child-rows'` because `RecordBuilder.plan(..., plan_role="orchestrator")` emitted the default placeholder child ID `c0ch01` instead of `orc001` or `spy004`, and `b5d9e8007` required explicit `row.id6` values to resolve on disk. |
| F-02 | `git show a6a1d8e85` and `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py` on `HEAD` (`dde70e2cd`) | Commit `a6a1d8e85` added an `active_orders` fallback to `runner_shared.find_unauthored_child_rows` and `orchestrator_readiness.review_readiness`, restoring all 28 tests in both files to green on `main`, but added zero regression tests covering the fallback or the fail-closed retired-sibling retirement boundary. |
| F-03 | `tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests.setUp` and `tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests` | Both test suites still construct orchestrator fixtures declaring placeholder `c0ch01` instead of their actual children (`orc001` and `spy004`), `OrchestratorRollupPolicyTests` leaves `orc001` in `plans/pending/` by omitting `disposition="executed"`, and `BehavioralLiveEntrypointSpyTests` does not assert `ORCH_DISPATCH_RETIRE` on the `dispatch_orchestrator_item` return value. As a result, those tests pass only through the `active_orders` fallback and would break again if a child is retired or if placeholder fallback behavior changes. |

## Proposed changes (ordered, validatable)

1. `E-01`: Fix `tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests` so `orc000` declares `orc001` explicitly, place `orc001` in `disposition="executed"`, and add behavioral tests for explicit retired-child resolution, active-order fallback, and fail-closed `unauthored-child-rows` termination before `runner.retire_orchestrator`.
2. `E-02`: Fix `tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests` so `spy003` declares `spy004` explicitly and assert that `dispatch_orchestrator_item` returns `ORCH_DISPATCH_RETIRE`.
3. `E-03`: Add regression tests in `tests/test_post_split_orchestrator_readiness.py` verifying commit `a6a1d8e85`'s active-order fallback and retired-sibling fail-closed behavior across `find_unauthored_child_rows`, `evaluate_set_retirement`, `dispatch_orchestrator_item`, and `review_readiness`.
4. `E-04`: Run targeted pytest suites, bare `python3 -m pytest`, `aw check --agent`, and `aw sanitize --agent`, then commit path-scoped through `aw commit 48fid-gey73`.

### Orchestrator child-row resolution and policy dispatch flow

```mermaid
flowchart TD
    A["dispatch_orchestrator_item"] --> B["decide_orchestrator_dispatch -> evaluate_set_retirement"]
    B --> C["find_unauthored_child_rows(orch_text, membership, repo)"]
    C --> D{"Row declares id6?"}
    D -->|No| E{"Order in present_orders?"}
    D -->|Yes| F{"id6 in membership.children or resolve_plan_member_by_id6?"}
    F -->|Yes| G["Row resolved by exact id6"]
    F -->|No| H{"Order in active_orders (non-retired same-Set child)?"}
    H -->|Yes| I["Row resolved by active-order fallback (a6a1d8e85)"]
    H -->|No| J["Return unauthored-child-rows -> ORCH_DISPATCH_TERMINATE (skip runner.retire_orchestrator)"]
    E -->|Yes| G
    E -->|No| J
    G --> K["All children terminal -> ORCH_DISPATCH_RETIRE"]
    I --> K
    K --> L["review_readiness coverage re-check"]
    L --> M["Evaluate runner.retire_orchestrator lifecycle policy site"]
    M -->|Denied| N["ORCH_DISPATCH_TERMINATE (finalize-refused, policy-closed)"]
    M -->|Permitted| O["Call ipd_lifecycle.retire_orchestrator"]
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared scope path is one of the two test files named by backlog `25kuk-dum55` (`tests/test_lifecycle_policy_automated_advances.py`, `tests/test_lifecycle_policy_inventory.py`) or the post-split orchestrator readiness and retirement regression suite (`tests/test_post_split_orchestrator_readiness.py`) covering commit `a6a1d8e85`.
- Under-scope: none. Production logic in `agent_workflows/runner_shared.py` and `agent_workflows/orchestrator_readiness.py` already implements the `active_orders` fallback (commit `a6a1d8e85`), preserves fail-closed retirement when only retired siblings exist, and intentionally skips `runner.retire_orchestrator` when retirement eligibility fails with `unauthored-child-rows`. Likewise, `tests/record_builder.py::RecordBuilder.plan` is intentionally unchanged because dozens of existing tests and golden baselines in `tests/fixtures/record_builder/ready_plan_text_golden.json` rely on its default orchestrator skeleton matching `ipd_authoring.build_skeleton` verbatim. Fixing the two stale fixtures and locking in the fallback and fail-closed boundaries with behavioral tests resolves `25kuk-dum55` completely.

## Required tests / validation

- Targeted test suites: `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_post_split_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_orchestrator_child_retired.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- Full test suite: bare `python3 -m pytest` (`V-04`).
- Repository checks: `aw check --agent` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- N/A: this plan updates only test fixtures and behavioral regression tests; it introduces no Command-Line Interface (CLI), schema, configuration, or behavioral contract change beyond what commit `a6a1d8e85` and specification `96neb-muh63` already define.

## Open questions

### OQ-01: Should `agent_workflows/runner_shared.py::dispatch_orchestrator_item` evaluate the `runner.retire_orchestrator` lifecycle policy site before checking `unauthored-child-rows`, or should this plan fix the test fixtures and add regression coverage for `a6a1d8e85`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository code and commit history. First, `dispatch_orchestrator_item` must not evaluate `runner.retire_orchestrator` (an `ipd:approved->executed` transition gate) when `evaluate_set_retirement` has already determined that the orchestrator is ineligible to retire (`RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS`), because no retirement transition is being attempted. Second, the failure observed at `f5598aff1` happened because `OrchestratorRollupPolicyTests` and `BehavioralLiveEntrypointSpyTests` left the default `c0ch01` scaffold placeholder in their orchestrator fixtures while commit `b5d9e8007` tightened `row.id6` resolution, and commit `a6a1d8e85` subsequently added the `active_orders` fallback that restored all 28 tests to green on `main`. Fixing the two fixtures to declare their real child IDs (`orc001` and `spy004`) and adding behavioral regression tests for both the active-order fallback and the retired-sibling fail-closed refusal closes the remaining defect without introducing spurious production changes.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste (a) `git diff tests/test_lifecycle_policy_automated_advances.py` hunks showing `orc000` declares `orc001` explicitly and `orc001` uses `disposition="executed"`, and (b) pytest verbose output from `python3 -m pytest -v tests/test_lifecycle_policy_automated_advances.py -k OrchestratorRollupPolicyTests` confirming every test collected at execution time passes with zero failures or skips, covering the existing rollup policy checks plus explicit retired-child resolution, active-order fallback, and fail-closed `unauthored-child-rows` skipping `runner.retire_orchestrator`.
  - Observed evidence:
    (a) `git diff tests/test_lifecycle_policy_automated_advances.py` hunks (committed in `54c91dda05a43e24aeeb1cd0eb12d9bcb93c517e`):
    ```diff
    +def _orchestrator_body_for_child(
    +    child_id6: str,
    +    child_filename: str = "child.ipd.md",
    +) -> str:
    ...
    +            f"- [ ] E-01 CONFIRM {child_id6} REACHED executed",
    ...
    +            "| Order | Id | File | What it does | Depends on |",
    +            "|---|---|---|---|---|",
    +            f"| 01 | `{child_id6}` | `{child_filename}` | Child 1. | none |",
    ...
    +        self.child = Path(
    +            RecordBuilder(self.repo).plan(
    +                title="Child 1",
    +                when="2026-12-10",
    +                id6="orc001",
    +                set="oset",
    +                order=1,
    +                slug="child1",
    +                status="executed",
    +                disposition="executed",
    +                scope_paths="src.txt",
    +            )
    +        )
             self.orch = Path(
                 RecordBuilder(self.repo).plan(
                     title="Orchestrator",
                     when="2026-12-10",
                     id6="orc000",
                     set="oset",
                     order=0,
                     slug="orch",
                     status="approved",
                     plan_role="orchestrator",
                     scope_paths="src.txt",
    +                body=_orchestrator_body_for_child("orc001", self.child.name),
                 )
             )
    ```
    (b) `python3 -m pytest -v tests/test_lifecycle_policy_automated_advances.py -k OrchestratorRollupPolicyTests` (exit 0):
    ```text
    6 workers [6 items]
    ......                                                                   [100%]
    NOTE: 18 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 2.99s ===============================
    ```
    Per-test verbose output (`python3 -m pytest -o addopts="" -v tests/test_lifecycle_policy_automated_advances.py -k OrchestratorRollupPolicyTests`, exit 0):
    ```text
    collected 24 items / 18 deselected / 6 selected
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_absent_declared_id6_with_only_retired_same_order_child_terminates_before_policy_site PASSED [ 16%]
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_default_permissive_and_loosening_override_reach_retire_orchestrator PASSED [ 33%]
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_rollup_refused_policy_from_retire_orchestrator_maps_to_terminate PASSED [ 50%]
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_absent_placeholder_id6_with_active_same_order_child_uses_fallback_to_reach_policy_site PASSED [ 66%]
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_policy_closed_maps_to_terminate_without_calling_retire_orchestrator PASSED [ 83%]
    tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests::test_explicit_retired_child_id6_still_reaches_retire_orchestrator_policy_site PASSED [100%]
    ======================= 6 passed, 18 deselected in 0.93s =======================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste (a) `git diff tests/test_lifecycle_policy_inventory.py` confirming `spy003` explicitly declares `spy004` in `## Child IPDs, sequence, and dependencies` and asserts `orch_decision.outcome == runner_shared.ORCH_DISPATCH_RETIRE`, and (b) pytest verbose output from `python3 -m pytest -v tests/test_lifecycle_policy_inventory.py` confirming all tests pass with `"runner.retire_orchestrator"` observed.
  - Observed evidence:
    (a) `git diff tests/test_lifecycle_policy_inventory.py` hunks (committed in `54c91dda05a43e24aeeb1cd0eb12d9bcb93c517e`):
    ```diff
    +        orch_child = Path(
    +            RecordBuilder(self.repo).plan(
    +                title="Orch child",
    +                when="2026-12-10",
    +                id6="spy004",
    +                set="spyset3",
    +                order=1,
    +                slug="orch-child",
    +                status="executed",
    +                disposition="executed",
    +                scope_paths="src.txt",
    +            )
    +        )
    +        orch_body = "\n".join(
    +            [
    ...
    +                "- [ ] E-01 CONFIRM spy004 REACHED executed",
    ...
    +                "## Child IPDs, sequence, and dependencies",
    +                "",
    +                "| Order | Id | File | What it does | Depends on |",
    +                "|---|---|---|---|---|",
    +                f"| 01 | `spy004` | `{orch_child.name}` | Orch child. | none |",
    ...
             orch_plan = Path(
                 RecordBuilder(self.repo).plan(
                     title="Orch plan",
                     when="2026-12-10",
                     id6="spy003",
                     set="spyset3",
                     order=0,
                     slug="orch-plan",
                     status="approved",
                     plan_role="orchestrator",
                     scope_paths="src.txt",
    +                body=orch_body,
                 )
             )
    ...
    -                runner_shared.dispatch_orchestrator_item(
    +                orch_decision = runner_shared.dispatch_orchestrator_item(
                         self.repo,
                         self.run_dir,
                         orch_state,
                         orch_item,
                         actor="aw oc run model=test",
                         terminal_states={"executed", "fail-depend"},
                         success_states={"executed"},
                     )
    +            self.assertEqual(
    +                orch_decision.outcome,
    +                runner_shared.ORCH_DISPATCH_RETIRE,
    +                orch_decision.detail,
    +            )
    ```
    (b) `python3 -m pytest -v tests/test_lifecycle_policy_inventory.py` (exit 0):
    ```text
    6 workers [7 items]
    .......                                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 3.02s ===============================
    ```
    Per-test verbose output (`python3 -m pytest -o addopts="" -v tests/test_lifecycle_policy_inventory.py`, exit 0):
    ```text
    collected 7 items
    tests/test_lifecycle_policy_inventory.py::InventoryDataContractTests::test_excluded_operations_are_disjoint_callable_and_documented PASSED [ 14%]
    tests/test_lifecycle_policy_inventory.py::InventoryDataContractTests::test_every_inventory_row_has_valid_type_keys_callable_symbol_and_actor PASSED [ 28%]
    tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_perform_policy_transition_refuses_unregistered_site_without_running_command PASSED [ 42%]
    tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_validate_inventory_completeness_passes_on_known_and_fails_on_unlisted_site PASSED [ 57%]
    tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_assert_registered_site_refuses_unregistered_and_empty_ids PASSED [ 71%]
    tests/test_lifecycle_policy_inventory.py::FailClosedPolicingTests::test_validate_inventory_completeness_catches_table_collision_and_duplicates PASSED [ 85%]
    tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests::test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id PASSED [100%]
    ============================== 7 passed in 1.83s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest verbose output from `python3 -m pytest -v tests/test_post_split_orchestrator_readiness.py` confirming every test collected at execution time passes with zero failures or skips, including the new regression tests pinning `a6a1d8e85`'s active-order fallback (in both `find_unauthored_child_rows` and `review_readiness`) and retired-sibling fail-closed refusal (in `find_unauthored_child_rows`, `evaluate_set_retirement`, and `dispatch_orchestrator_item` on Order `03`).
  - Observed evidence:
    `python3 -m pytest -v tests/test_post_split_orchestrator_readiness.py` (exit 0):
    ```text
    6 workers [9 items]
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 4.29s ===============================
    ```
    Per-test verbose output (`python3 -m pytest -o addopts="" -v tests/test_post_split_orchestrator_readiness.py`, exit 0):
    ```text
    collected 9 items
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_before_replacement_ready_draft_replacement_flags_replacement_id6 PASSED [ 11%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_absent_declared_id6_falls_back_to_active_same_order_child_in_retirement_and_readiness PASSED [ 22%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_order_only_table_with_only_retired_child_still_fails_closed PASSED [ 33%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_declared_retired_replacement_id6_fails_closed_with_child_terminal_status PASSED [ 44%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_declared_nonexistent_replacement_id6_flags_unauthored_not_masked_by_retired PASSED [ 55%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_absent_declared_id6_with_only_retired_same_order_child_refuses_retirement_and_dispatch PASSED [ 66%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_after_replacement_executes_coverage_set_and_automatic_retirement_succeed PASSED [ 77%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_retired_child_still_named_by_id6_still_fails_closed PASSED [ 88%]
    tests/test_post_split_orchestrator_readiness.py::TestPostSplitOrchestratorReadiness::test_before_replacement_executes_readiness_coverage_set_pass_and_retirement_waits PASSED [100%]
    ============================== 9 passed in 2.82s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste summary lines of (a) `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_post_split_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_orchestrator_child_retired.py`, (b) bare `python3 -m pytest`, (c) `aw check --agent` (exit 0) and `aw sanitize --agent` (exit 0), and (d) `git diff --cached --name-only` recorded before `aw commit 48fid-gey73`.
  - Observed evidence:
    - (a) `python3 -m pytest tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_post_split_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_orchestrator_child_retired.py` (exit 0): `94 passed in 9.69s` (`0 unlisted slow tests`).
    - (b) bare `python3 -m pytest` (exit 0): `3743 passed, 1 skipped, 7 warnings in 22.55s` (`0 unlisted slow tests`, within the 30.00s core wall-time budget).
    - (c) `aw check --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":55,"findings_by_severity":{"error":0,"warning":0,"info":55},"evidence":["inventory","rules"],...}`.
      `aw sanitize --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12464,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - (d) `git diff --cached --name-only` immediately before `aw commit 48fid-gey73` produced empty output (zero pre-staged paths); `aw commit 48fid-gey73` then committed the 3 scope paths (`tests/test_lifecycle_policy_automated_advances.py`, `tests/test_lifecycle_policy_inventory.py`, `tests/test_post_split_orchestrator_readiness.py`) in commit `54c91dda05a43e24aeeb1cd0eb12d9bcb93c517e`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 48fid-gey73`): `tests/test_lifecycle_policy_automated_advances.py`, `tests/test_lifecycle_policy_inventory.py`, `tests/test_post_split_orchestrator_readiness.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking (`OQ-01` is resolved from repository history and code evidence).
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 48fid-gey73 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-04`, record all `V-01` through `V-04` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 48fid-gey73 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

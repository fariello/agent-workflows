---
id: 34daj-tek48
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34daj-tek48.jsonl; use `aw show 34daj-tek48`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement automated plan split step, graph transfer, and RETIRED header on retirement

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 06 of specification `34var-nim29` (Section 10, Section 12, Section 15, `34var-nim29 MD-2`): when check R6 recommends splitting an over-large plan into a Set and S7 writes `no-go`, run an automated split step that refuses pre-approved or split-born plans, authors a complete review-ready Set, transfers provenance and release gates through `artifact_meta` events, rewrites dependent plans onto the new orchestrator, rolls back cleanly on any authoring or graph failure, writes a `RETIRED YYYY-MM-DD: <reason>` header on retirement through `aw ipd set superseded`, and reports the new plans as next actions without enqueuing them into the current run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Retirement header and split transaction primitives

- [x] E-01 Update `agent_workflows/status_set.py` so retiring a plan through `aw ipd set superseded <id6> -m "<reason>"` inserts a `> RETIRED YYYY-MM-DD: <reason>` banner (falling back to `> RETIRED YYYY-MM-DD: superseded` when `-m` is omitted) immediately below the plan's `# IPD:` H1 heading (preserving the YAML front-matter mirror and `<!-- aw-managed: ... -->` comment) in addition to relocating the file to `.aw/records/plans/superseded/`, appending the transition event, and updating the original Set's orchestrator history (`34var-nim29` Section 10 item 4 and `.aw/records/plans/README.md`). Skip insertion idempotently when `agent_workflows/artifact_audit.py::_RETIRED_BANNER_RE` already matches the file's header.
  - Depends on: none
  - Expected outcome: Running `aw ipd set superseded <id6> -m "split into Set <new-setid>"` writes `> RETIRED YYYY-MM-DD: split into Set <new-setid>` into the retired plan body while preserving the YAML front-matter mirror and metadata log, matching `agent_workflows/artifact_audit.py::_has_retired_banner`.
  - Execution state: performed

- [x] E-02 Create `agent_workflows/review_split.py` implementing split eligibility, R6 split detection, and Set validation for `34var-nim29 R6` (Section 10 items 1, 2, and 7). Register `"split_from": FieldDef("split_from", "reference", "generic")` in `agent_workflows/artifact_meta.py::REGISTRY["ipd"]`. Refuse automatic splitting when: (a) the plan's status before review started (checking both `item.get("initial_status")` captured before any runner demotion to `to-review` and the pre-Prompt-1 metadata log state) was `approved`; or (b) the plan's metadata log carries a non-empty `split_from` field. Provide `validate_split_set(repo_root, new_set_id, new_plan_paths, *, original_set_id=None)` verifying that `new_set_id` is a new valid set id (`<= 24` chars, distinct from `original_set_id` and existing Set orchestrators), exactly one Order-00 orchestrator and at least one child (Order 01+) exist under `new_set_id`, every new plan has status `to-review`, passes `agent_workflows/ipd_lint.py::lint_file(..., checkpoint="author")` with zero errors, passes `agent_workflows/check_engine.py::evaluate_durable_carrier` with zero errors, and the orchestrator passes `agent_workflows/orchestrator_readiness.py::review_readiness` (`aw ipd coverage`).
  - Depends on: none
  - Expected outcome: `agent_workflows/review_split.py::check_split_eligibility` and `agent_workflows/review_split.py::validate_split_set` deterministically enforce all refusal, bound, setid, lint, carrier, status, and coverage rules before any graph mutation occurs.
  - Execution state: performed

- [x] E-03 Implement transactional graph transfer, retirement, and rollback (`apply_split_graph_and_retire`) in `agent_workflows/review_split.py` for `34var-nim29 R6` (Section 10 items 3, 4, and 5; Section 12). Snapshot all affected `.aw/records/meta/*.jsonl` logs (including the original Set's orchestrator log) and the original plan file before mutating. Using `agent_workflows/artifact_meta.py` events (`op="set"` with dict `fields`, and `op="unset"` with list `fields`), copy `from_backlog`, `from_spec`, and `blocks_release` onto the new Set plans while setting `split_from: <original-id6>` on each new plan and unsetting `from_backlog`, `from_spec`, and `blocks_release` on the original (so `agent_workflows/check_engine.py::_carrier_is_executed` closes release gates and backlog items through the new plans). Rewrite every other non-terminal plan whose `item_dependencies` (handling both comma-separated string and parsed-list representations) references `<original-id6>` to reference `<new-orchestrator-id6>` while preserving edge prefixes such as `executed:`, verify the original plan's prerequisites were carried onto the new children that need them, and retire the original via `aw ipd set superseded <original-id6> -m "split into Set <new-setid>"`. On any authoring, validation, graph, or retirement failure, restore every snapshotted `.jsonl` log and the original plan file, delete all newly created plan files, new metadata logs, and any partial `superseded/` copy, and call `artifact_meta.drop_scan_freshness()` so the original remains untouched in `pending/`.
  - Depends on: E-01, E-02
  - Expected outcome: Successful splits transfer provenance and dependencies atomically and retire the original with a `RETIRED` banner; failed splits leave zero orphan files or stale metadata caches and leave the original untouched in `pending/`.
  - Execution state: performed

### Task group 2: Runner wiring, workflow instructions, and tests

- [x] E-04 Wire the post-review split step into `agent_workflows/runner_shared.py` for `34var-nim29 R6` (Section 10 items 1 to 7, Section 17.1 item 5) across both OpenCode and Antigravity hosts. When a steps-mode review ends `completed-negative` with `Readiness: no-go` and an R6 split recommendation: check `agent_workflows/review_split.py::check_split_eligibility` using `item.get("initial_status")` (captured prior to review-start demotion) and the plan's metadata state; if ineligible (pre-approved or prior split), record `review-split-refused` in `events.jsonl` and leave the breakdown for a human; if eligible, prompt the authoring agent in the review lane to write the full new Set, run `validate_split_set` and `apply_split_graph_and_retire`, roll back cleanly on failure (recording `review-split-failed`), pass all split-transaction touched paths (new plans, new meta logs, rewritten dependent meta logs, superseded plan, original orchestrator log) into `classify_review_writes(..., allowed_paths=...)` / review-lane commit scope so the lane commits and integrates the split cleanly, keep all newly created plans out of `state["queue"]` (`76hik-sih74` Section 2.6), and emit them in `next_actions` and `review-split-completed`.
  - Depends on: E-02, E-03
  - Expected outcome: Eligible R6 `no-go` plans are split automatically after review on both hosts, all split-created and updated record paths commit and integrate cleanly from the review lane without joining the active run queue, and ineligible or failed splits leave the original safely in `pending/`.
  - Execution state: performed

- [x] E-05 Update `.aw/system/workflows/plan-review/steps/r6-decomposition.md` to remove the Stage 1 deferral sentence ("Until the automated split step exists") and define the exact split recommendation marker and proposed breakdown fields the runner consumes, and update `.aw/records/plans/README.md` to note that `aw ipd set superseded` writes the `> RETIRED YYYY-MM-DD: <reason>` banner automatically (using plain hyphens, no em or en dashes).
  - Depends on: E-01, E-04
  - Expected outcome: `.aw/system/workflows/plan-review/steps/r6-decomposition.md` and `.aw/records/plans/README.md` accurately describe the shipped automated split step and retirement banner behavior.
  - Execution state: performed

- [x] E-06 Add behavioral unit and scripted-host tests in `tests/test_review_split.py` and `tests/test_status_set.py` (following `GUIDING_PRINCIPLES.md` P16, using table-driven `(case, ..., why)` accumulate tests for eligibility and validation matrices) covering `aw ipd set superseded` `RETIRED` banner writing (including omitted `-m` fallback and idempotence), transactional provenance/release-gate/dependency transfer (both string and structured `item_dependencies` forms), `_carrier_is_executed` closability through the new Set, refusal on pre-approved plans (including plans demoted to `to-review` at review start via `initial_status`), refusal on split-born plans, full rollback on authoring/graph/retirement failure (including restored dependent logs and zero orphan files), review-lane `classify_review_writes` allowlisting of split paths, and non-enqueueing of split plans into `state["queue"]`.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` append-only event-log format (`.aw/records/meta/<id6>.jsonl`). Every graph change (`from_backlog`, `from_spec`, `blocks_release`, `item_dependencies`, `split_from`) MUST be written through `agent_workflows/artifact_meta.py` events (`op="set"` with dict `fields`, `op="unset"` with list `fields`), never by hand-editing markdown bullets or JSONL files directly.
- **Carrier closability invariant**: `agent_workflows/check_engine.py::_carrier_is_executed` requires every plan carrying a `from_backlog` or `blocks_release` link to reach `executed` before the backlog item or release gate can close. Removing those links from the superseded original while placing them on the new Set prevents permanent gate deadlock.
- **Retirement setter and banner regex**: `agent_workflows/status_set.py` already relocates plans to `.aw/records/plans/superseded/`, appends the transition event, and updates the original Set's orchestrator history (under the block commented "When a child plan is retired"). `agent_workflows/artifact_audit.py::_RETIRED_BANNER_RE` matches `^[ \t]*(?:<!--[ \t]*)?(?:>[ \t]*)?\**RETIRED\b` within the first 4096 bytes.
- **Review-lane write scope and pre-review demotion**: `agent_workflows/runner_shared.py::classify_review_writes` allows only paths carrying the reviewed plan's `id6` plus `allowed_paths`, so split-created/rewritten paths must be explicitly added to `allowed_paths` for review-lane commit. Re-reviewed `approved` plans are demoted to `to-review` before Prompt 1 while their pre-review status is preserved in `item["initial_status"]`, which `check_split_eligibility` must inspect.
- **Queue freeze invariant (`76hik-sih74` Section 2.6)**: Newly authored plans must never be appended to `state["queue"]` of an in-progress run; they are surfaced as next actions for the next run.
- **Behavioral tests only**: Tests execute real `aw ipd set superseded`, `review_split`, `check_engine`, and scripted runner calls on temporary git repos and assert real files, metadata logs, exit codes, and queue state.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| `RETIRED` header in `status_set.py` | `aw ipd set superseded` moves the file and updates orchestrator history, but does not write `> RETIRED YYYY-MM-DD: <reason>` into the plan body. | Write the `> RETIRED YYYY-MM-DD: <reason>` banner in `agent_workflows/status_set.py` on `superseded` transitions (idempotent against `_RETIRED_BANNER_RE`). |
| Split engine | No `agent_workflows/review_split.py` exists and `artifact_meta.py::REGISTRY["ipd"]` has no `split_from` field to enforce the one-split bound. | Create `agent_workflows/review_split.py` and register `split_from` in `agent_workflows/artifact_meta.py`. |
| Runner split hook & write scope | `agent_workflows/runner_shared.py::run_review_sequence` takes no split action on R6 `no-go`, and `classify_review_writes` allows only `id6`-matching paths by default. | Trigger post-review split step on eligible R6 `no-go` outcomes (checking `item["initial_status"]`), pass split paths to `allowed_paths`, and emit new plans as next actions. |
| Step file & README | `.aw/system/workflows/plan-review/steps/r6-decomposition.md` says automated splitting is deferred to Stage 2; `.aw/records/plans/README.md` describes the `RETIRED` header as manual ("You may also add"). | Update both docs to match shipped automated behavior. |

## Proposed changes (ordered, validatable)

### Automated split transaction and rollback lifecycle

```mermaid
flowchart TD
    Neg["Review ends completed-negative (no-go) with R6 split recommendation"] --> Elig{"Was initial_status approved at review start OR split_from set?"}
    Elig -->|Yes| Refuse["Refuse auto-split: record review-split-refused; keep no-go and breakdown for human"]
    Elig -->|No| Author["Agent authors new Set (Order 00 orchestrator + Order 01+ children)"]
    Author --> Valid{"All pass ipd lint author, carrier check, status to-review, and ipd coverage?"}
    Valid -->|No| Rollback["Delete new plan files and meta logs; restore modified logs and original; drop meta cache"]
    Valid -->|Yes| Graph["Transaction via artifact_meta: transfer from_backlog, from_spec, blocks_release; set split_from; rewrite dependent item_dependencies to new orchestrator"]
    Graph --> GraphOk{"Graph transfer and aw ipd set superseded succeeded?"}
    GraphOk -->|No| Rollback
    GraphOk -->|Yes| Report["Allowlist split paths in review lane commit; report new Set plans in next_actions (never enqueue in current run)"]
```

### Detailed changes

1. **`agent_workflows/status_set.py`**:
   - When transitioning an IPD to `superseded`, check `agent_workflows/artifact_audit.py::_RETIRED_BANNER_RE` against the file's header (first 4096 bytes). When absent, insert `> RETIRED <YYYY-MM-DD>: <message>` (or `> RETIRED <YYYY-MM-DD>: superseded` if `<message>` is empty) separated by blank lines immediately after the `# IPD:` heading line, preserving the YAML front-matter mirror and `<!-- aw-managed: ... -->` comment, before moving the file to `superseded/`.
2. **`agent_workflows/artifact_meta.py`**:
   - Register optional `"split_from": FieldDef("split_from", "reference", "generic")` in `REGISTRY["ipd"]` so `artifact_meta.validate_event` accepts `set`/`unset` events on `split_from` cleanly without breaking existing records.
3. **`agent_workflows/review_split.py` (new)**:
   - `extract_r6_split_recommendation(review_text)`: detects whether the current round's `### Step R6` / `### Findings` section recommends a split and extracts the proposed Set id and child breakdown.
   - `check_split_eligibility(pre_review_status, plan_state, *, initial_status=None)`: refuses when `initial_status == "approved"`, `pre_review_status == "approved"`, or `plan_state.fields.get("split_from")` is non-empty, returning a typed reason.
   - `validate_split_set(repo_root, new_set_id, plan_paths, *, original_set_id=None)`: validates `new_set_id` (`<= 24` chars, distinct from `original_set_id` and existing Set orchestrators), checks presence of one Order-00 orchestrator and at least one child plan, confirms every plan is `to-review`, conforms to `agent_workflows/ipd_lint.py::lint_file(..., checkpoint="author")` with zero errors, has zero `agent_workflows/check_engine.py::evaluate_durable_carrier` errors, and confirms the orchestrator passes `agent_workflows/orchestrator_readiness.py::review_readiness`.
   - `apply_split_graph_and_retire(repo_root, original_id6, new_set_id, new_plan_paths, orchestrator_id6, *, actor)`: snapshots affected `.aw/records/meta/*.jsonl` files (including the original Set's orchestrator log) and the original plan file in memory before mutating; uses `artifact_meta.append` (`op="set"` with dict `fields`, `op="unset"` with list `fields`) to transfer `from_backlog`, `from_spec`, and `blocks_release` onto the new Set plans and unset them from `original_id6`; sets `split_from: original_id6` on each new plan; scans all non-terminal plans and rewrites `item_dependencies` entries referencing `original_id6` (supporting both comma-separated string and parsed-list formats, preserving edge prefixes such as `executed:`) to reference `orchestrator_id6`; verifies prerequisites carried onto children; invokes `aw ipd set superseded <original_id6> -m "split into Set <new-setid>"`; and returns all touched repo-relative paths. On any exception (including retirement failure), restores every snapshotted `.jsonl` log and the original plan file, deletes all newly created plan files, new metadata logs, and any partial `superseded/` copy, and calls `artifact_meta.drop_scan_freshness()`.
4. **`agent_workflows/runner_shared.py`**:
   - After `run_review_sequence` finishes with `completed-negative` and `no-go`, check for an R6 split recommendation; enforce eligibility against `item.get("initial_status")` (captured before any review-start demotion) and the pre-Prompt-1 status; on refusal, record `review-split-refused` in `events.jsonl`; on eligibility, dispatch the split authoring turn in the review lane, run `validate_split_set` and `apply_split_graph_and_retire`, roll back cleanly on failure (recording `review-split-failed`), pass the returned split touched paths into `classify_review_writes(..., allowed_paths=...)` so the review lane commits and integrates the split cleanly, record `review-split-completed` in `events.jsonl`, and add the new plan paths to `next_actions` without adding them to `state["queue"]`.
5. **`.aw/system/workflows/plan-review/steps/r6-decomposition.md` and `.aw/records/plans/README.md`**:
   - Document the automated split step, exact R6 split marker/breakdown format, and automatic `> RETIRED YYYY-MM-DD: <reason>` banner insertion (using plain hyphens, no em/en dashes).

## Deferred / out of scope (with reason)

- Automatically splitting plans that were already `approved` before review: explicitly prohibited by `34var-nim29` Section 10 item 1 (`34var-nim29 AC-12`).
  - Carrier-Declined: explicit safety refusal in spec `34var-nim29` Section 10 item 1.
- Enqueuing newly created split plans into the currently running runner invocation: explicitly prohibited by `34var-nim29` Section 10 item 6 and `76hik-sih74` Section 2.6.
  - Carrier-Declined: explicit queue-freeze invariant in `76hik-sih74` Section 2.6.
- Multi-level recursive splitting of split-created plans: explicitly prohibited by `34var-nim29` Section 10 item 7.
  - Carrier-Declined: explicit termination bound in spec `34var-nim29` Section 10 item 7.

## Scope check

- Over-scope: none. Every file in `scope_paths` (inspected via `aw show 34daj-tek48`) directly implements the new split module, runner hook, `status_set` retirement banner, `artifact_meta` `split_from` registration, step/README docs, or behavioral tests.
- Under-scope: none. All seven items of `34var-nim29` Section 10, `34var-nim29 AC-11`, and `34var-nim29 AC-12` are covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_review_split.py tests/test_status_set.py` and confirm every split, graph-transfer, retirement-banner, refusal, and rollback scenario passes.
2. Run the full repository test suite with bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Run `aw check all` and `aw ipd lint --phase pre-transition` on this plan before finalization.

## Spec / documentation sync

- Updates `.aw/system/workflows/plan-review/steps/r6-decomposition.md` and `.aw/records/plans/README.md` (`E-05`).
- No spec amendments are required; `34var-nim29` Section 10 and Section 17.1 item 5 already specify this behavior.

## Open questions

### OQ-01: How should `RETIRED` banner formatting interoperate with `agent_workflows/artifact_audit.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Use `> RETIRED YYYY-MM-DD: <reason>` (with fallback `> RETIRED YYYY-MM-DD: superseded` when `-m` is omitted), which directly matches `agent_workflows/artifact_audit.py::_RETIRED_BANNER_RE` (`^[ \t]*(?:<!--[ \t]*)?(?:>[ \t]*)?\**RETIRED\b` within the first 4096 bytes) and `.aw/records/plans/README.md`. Placed directly after the `# IPD:` H1 heading so the YAML front-matter mirror and `aw-managed` comment remain untouched. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_status_set.py` output showing `aw ipd set superseded <id6> -m "split into Set revnew"` writes `> RETIRED <YYYY-MM-DD>: split into Set revnew` into the retired plan body under `.aw/records/plans/superseded/` (and `> RETIRED <YYYY-MM-DD>: superseded` when `-m` is omitted), satisfies `agent_workflows/artifact_audit.py::_has_retired_banner`, and does not duplicate the banner on repeat invocation.
  - Observed evidence:
    `python3 -m pytest -vv tests/test_status_set.py -k RetiredBannerTests`:
    ```text
    [gw3] [ 33%] PASSED tests/test_status_set.py::RetiredBannerTests::test_superseded_without_message_falls_back_to_superseded_reason
    [gw5] [ 66%] PASSED tests/test_status_set.py::RetiredBannerTests::test_superseded_with_message_inserts_retired_banner_and_preserves_mirror
    [gw4] [100%] PASSED tests/test_status_set.py::RetiredBannerTests::test_superseded_banner_insertion_is_idempotent_on_repeat_call
    3 passed in 3.28s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output proving `34var-nim29 AC-12` eligibility and validation: (a) a plan with pre-review `initial_status == "approved"` (including after demotion to `to-review`) is refused; (b) a plan carrying `split_from` is refused; and (c) an incomplete Set missing `to-review`, reusing an existing set id, exceeding 24-char setid length, failing `aw ipd lint --phase author`, failing `evaluate_durable_carrier`, or failing `orchestrator_readiness.review_readiness` is rejected before graph mutation.
  - Observed evidence:
    `python3 -m pytest -vv tests/test_review_split.py`:
    ```text
    [gw5] [  9%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_r6_split_recommendation_detection_matrix
    [gw5] [ 18%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_split_eligibility_matrix
    [gw4] [100%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_matrix
    11 passed in 5.19s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output proving `34var-nim29 AC-11` and `34var-nim29 AC-12`: (a) splitting a plan carrying `from_backlog`, `from_spec`, and `blocks_release` transfers those fields to the new Set via `artifact_meta` `set`/`unset` events, unsets them on the superseded original, leaves the backlog item closable through `agent_workflows/check_engine.py::_carrier_is_executed` once the new plans execute, and rewrites another plan's `executed:<original-id6>` dependency (both string and structured formats) to `executed:<new-orchestrator-id6>`; (b) simulated failure during authoring, graph transfer, or retirement deletes all newly created plan files, metadata logs, and partial `superseded/` copies and restores the original plan, original orchestrator log, and dependent plans untouched in `pending/`. Code path: `agent_workflows/review_split.py::apply_split_graph_and_retire` (created by E-03).
  - Observed evidence:
    `python3 -m pytest -vv tests/test_review_split.py`:
    ```text
    [gw0] [ 27%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_graph_mutation_failure
    [gw1] [ 36%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_retirement_failure
    [gw0] [ 54%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_missing_original_prerequisite
    [gw2] [ 63%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_graph_transfer_dependencies_and_carrier_closability
    11 passed in 5.19s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output running the scripted-host review runner on an R6 `no-go` fixture plan, showing automatic split execution, `RETIRED` header on the superseded original, split paths accepted by `classify_review_writes` for review-lane commit, new Set plans listed in `next_actions`, and `state["queue"]` unchanged (no new plans enqueued in the active run). Code path: `agent_workflows/runner_shared.py` post-review split hook (wired by E-04).
  - Observed evidence:
    `python3 -m pytest -vv tests/test_review_split.py`:
    ```text
    [gw3] [ 45%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_split_born_plan
    [gw3] [ 72%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion
    [gw2] [ 81%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_rolls_back_on_authoring_failure
    [gw4] [ 90%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue
    11 passed in 5.19s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff .aw/system/workflows/plan-review/steps/r6-decomposition.md .aw/records/plans/README.md` confirming removal of the Stage 1 deferral caveat, definition of the R6 split marker/breakdown format, and accurate documentation of automatic `> RETIRED` banner creation with zero em or en dashes introduced.
  - Observed evidence:
    `dash check: clean (0 em/en dashes)`
    `git diff .aw/system/workflows/plan-review/steps/r6-decomposition.md .aw/records/plans/README.md`:
    ```diff
    diff --git a/.aw/records/plans/README.md b/.aw/records/plans/README.md
    --- a/.aw/records/plans/README.md
    +++ b/.aw/records/plans/README.md
    -the file into `superseded/` or `not-executed/`). You may also add a `RETIRED YYYY-MM-DD: <reason>`
    -note in the body for human readers. **Never silently delete a plan** - retiring preserves the record
    +the file into `superseded/` or `not-executed/`). For `superseded` transitions, `aw ipd set superseded`
    +automatically inserts a `> RETIRED YYYY-MM-DD: <reason>` banner directly below the `# IPD:` heading
    +(falling back to `> RETIRED YYYY-MM-DD: superseded` when `-m` is omitted, and skipping insertion if a
    +`RETIRED` banner is already present). **Never silently delete a plan** - retiring preserves the record
    diff --git a/.aw/system/workflows/plan-review/steps/r6-decomposition.md b/.aw/system/workflows/plan-review/steps/r6-decomposition.md
    --- a/.aw/system/workflows/plan-review/steps/r6-decomposition.md
    +++ b/.aw/system/workflows/plan-review/steps/r6-decomposition.md
    -- Until the automated split step exists (Order 06, Stage 2), the split is left for a human maintainer to execute (as spec `34var-nim29` Section 10 item 1 already provides for approved plans).
    +- In the review record's `### Step R6` subsection, record `- Checked: <what was examined>` followed by `- Split-Recommended: yes` or `- Split-Recommended: no`.
    +- When `- Split-Recommended: yes`, include these breakdown fields in `### Step R6` so the automated split step can author the replacement Set:
    +  - `- Proposed-Set: <set-id>` (a new lowercase letter-first mnemonic Set id, 14 characters or fewer preferred, 24 characters maximum, distinct from the current Set and existing Sets)
    +  - `- Orchestrator-Scope: <summary of the Order 00 orchestrator scope>`
    +  - `- Child-Plans:` followed by one indented bullet per child plan describing its Order number and scope boundary
    +- When check S7 writes `no-go` and `### Step R6` records `- Split-Recommended: yes`, the runner executes the automated split step (`agent_workflows/review_split.py`): it authors and validates the new Set, transfers `from_backlog`, `from_spec`, and `blocks_release`, rewrites dependent plans onto the new orchestrator, retires the original through `aw ipd set superseded`, and reports the new plans in `next_actions` without enqueuing them into the active run.
    +- Automatic splitting is refused for plans whose pre-review status was `approved` and for plans already created by a prior split (`split_from` set); in those cases, the `no-go` verdict and proposed breakdown remain for a human maintainer.
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_review_split.py tests/test_status_set.py` confirming behavioral coverage of `status_set` `RETIRED` banner, `review_split.check_split_eligibility`, `apply_split_graph_and_retire` rollback and dependency rewriting, and the scripted-host split hook (`34var-nim29 AC-11`, `34var-nim29 AC-12`), plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence:
    - `python3 -m pytest tests/test_review_split.py tests/test_status_set.py`: `128 passed in 3.95s`
    - `python3 -m pytest tests/test_review_sequence.py tests/test_review_sequence_runner.py`: `34 passed in 3.27s`
    - `aw suite` (full repository test suite): `3944 passed, 1 skipped, 11 warnings in 83.38s (0:01:23)` (exit code 0)
    - `aw check all`: `errors 0, warnings 1 (pre-existing check.system-layout-missing), info 49`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT: stay within declared `scope_paths` (inspected via `aw show 34daj-tek48`), justifying any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`; every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 34daj-tek48 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 34daj-tek48 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

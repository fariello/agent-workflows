---
id: 34daj-tek48
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/34daj-tek48.jsonl; use `aw show 34daj-tek48`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement automated plan split step, graph transfer, and RETIRED header on retirement

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 06 of specification `34var-nim29` (Section 10, Section 12, Section 15, MD-2): when check R6 recommends splitting an over-large plan into a Set and S7 writes `no-go`, run an automated split step that refuses pre-approved or split-born plans, authors a complete review-ready Set, transfers provenance and release gates through `artifact_meta` events, rewrites dependent plans onto the new orchestrator, rolls back cleanly on any authoring or graph failure, writes a `RETIRED YYYY-MM-DD: <reason>` header on retirement through `aw ipd set superseded`, and reports the new plans as next actions without enqueuing them into the current run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Retirement header and split transaction primitives

- [ ] E-01 Update `agent_workflows/status_set.py` so retiring a plan through `aw ipd set superseded <id6> -m "<reason>"` prepends a `RETIRED YYYY-MM-DD: <reason>` banner immediately below the plan's H1 heading in addition to relocating the file to `.aw/records/plans/superseded/`, appending the transition event, and updating the original Set's orchestrator history (spec `34var-nim29` Section 10 item 4 and `.aw/records/plans/README.md`). Make the write idempotent when an identical `RETIRED` banner is already present, and keep `agent_workflows/artifact_audit.py`'s banner check satisfied.
  - Depends on: none
  - Expected outcome: Running `aw ipd set superseded <id6> -m "split into Set <new-setid>"` writes `RETIRED YYYY-MM-DD: split into Set <new-setid>` into the retired plan body while preserving the YAML front-matter mirror and metadata log.
  - Execution state: pending

- [ ] E-02 Create `agent_workflows/review_split.py` implementing split eligibility, R6 split detection, and Set validation for `34var-nim29 R6` (Section 10 items 1, 2, and 7). Refuse automatic splitting when: (a) the plan's status at review start was `approved` (leaving `no-go` and the proposed breakdown for a human); or (b) the plan's metadata log carries `split_from` (register `split_from` in `agent_workflows/artifact_meta.py` so a split-created plan cannot be automatically split again). Provide `validate_split_set(repo_root, new_set_id, new_plan_paths)` verifying that an Order-00 orchestrator and at least one child (Order 01+) exist under the new Set id, every new plan passes `aw ipd lint --phase author` with zero errors and has status `to-review`, and the orchestrator passes `aw ipd coverage`.
  - Depends on: none
  - Expected outcome: `review_split.check_split_eligibility` and `review_split.validate_split_set` deterministically enforce all refusal, bound, lint, status, and coverage rules before any graph mutation occurs.
  - Execution state: pending

- [ ] E-03 Implement transactional graph transfer, retirement, and rollback in `agent_workflows/review_split.py` for `34var-nim29 R6` (Section 10 items 3, 4, and 5; Section 12). Using `agent_workflows/artifact_meta.py` events (`set`/`unset`), in one coordinated transaction: (a) copy the original plan's `from_backlog`, `from_spec`, and `blocks_release` values onto the new Set plans (and set `split_from: <original-id6>` on each new plan) while unsetting `from_backlog`, `from_spec`, and `blocks_release` on the original so `agent_workflows/check_engine.py::_carrier_is_executed` allows release gates and backlog items to close through the new plans; (b) rewrite every other non-terminal plan whose `item_dependencies` names `<original-id6>` (for example `executed:<original-id6>`) to name `<new-orchestrator-id6>`; (c) verify that the original plan's prerequisites were carried onto the child plans that need them; and (d) retire the original through `aw ipd set superseded <original-id6> -m "split into Set <new-setid>"`. If step 2 (authoring/validation) or step 3 (graph transfer) fails, delete every new plan file and its metadata log and restore any modified plan logs so the original remains intact in `.aw/records/plans/pending/`.
  - Depends on: E-01, E-02
  - Expected outcome: Successful splits transfer provenance and dependencies atomically and retire the original with a `RETIRED` banner; failed splits leave zero orphan files and leave the original untouched in `pending/`.
  - Execution state: pending

### Task group 2: Runner wiring, workflow instructions, and tests

- [ ] E-04 Wire the post-review split step into `agent_workflows/runner_shared.py` for `34var-nim29 R6` (Section 10 items 1 to 7, Section 17.1 item 5) across both OpenCode and Antigravity hosts. When a steps-mode review ends `completed-negative` with `Readiness: no-go` and an R6 split recommendation: check `review_split.check_split_eligibility` using the pre-review plan status; if ineligible (pre-approved or prior split), record `split-refused` in `events.jsonl` and leave the breakdown for a human; if eligible, prompt the authoring agent in the review lane to write the full new Set, run `validate_split_set` and the transactional graph transfer plus `aw ipd set superseded`, roll back cleanly on failure, keep all newly created plans out of the current run's queue (`76hik-sih74` Section 2.6), and emit them in `next_actions` and run events.
  - Depends on: E-02, E-03
  - Expected outcome: Eligible R6 `no-go` plans are split automatically after review on both hosts without joining the active run queue, while ineligible or failed splits leave the original safely in `pending/`.
  - Execution state: pending

- [ ] E-05 Update `.aw/system/workflows/plan-review/steps/r6-decomposition.md` to remove the Stage 1 deferral sentence ("Until the automated split step exists") and define the exact split recommendation marker and proposed breakdown fields the runner consumes, and update `.aw/records/plans/README.md` to note that `aw ipd set superseded` writes the `RETIRED YYYY-MM-DD: <reason>` banner automatically.
  - Depends on: E-01, E-04
  - Expected outcome: `r6-decomposition.md` and `.aw/records/plans/README.md` accurately describe the shipped automated split step and retirement banner behavior.
  - Execution state: pending

- [ ] E-06 Add behavioral unit and scripted-host tests in `tests/test_review_split.py` and `tests/test_status_set.py` covering `aw ipd set superseded` `RETIRED` banner writing, transactional provenance/release-gate/dependency transfer, `_carrier_is_executed` closability through the new Set, refusal on pre-approved plans, refusal on split-born plans, full rollback on authoring or graph failure, and non-enqueueing of split plans into the active run.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` append-only event-log format (`.aw/records/meta/<id6>.jsonl`). Every graph change (`from_backlog`, `from_spec`, `blocks_release`, `item_dependencies`, `split_from`) MUST be written through `agent_workflows/artifact_meta.py` events (`set`/`unset`), never by hand-editing markdown bullets or JSONL files directly.
- **Carrier closability invariant**: `agent_workflows/check_engine.py::_carrier_is_executed` requires every plan carrying a `from_backlog` or `blocks_release` link to reach `executed` before the backlog item or release gate can close. Removing those links from the superseded original while placing them on the new Set prevents permanent gate deadlock.
- **Retirement setter**: `agent_workflows/status_set.py` already relocates plans to `.aw/records/plans/superseded/`, appends the transition event, and updates the original Set's orchestrator history (under the block commented "When a child plan is retired"). `agent_workflows/artifact_audit.py` already expects a `RETIRED` banner on retired artifacts.
- **Queue freeze invariant (`76hik-sih74` Section 2.6)**: Newly authored plans must never be appended to `state["queue"]` of an in-progress run; they are surfaced as next actions for the next run.
- **Behavioral tests only**: Tests execute real `aw ipd set superseded`, `review_split`, `check_engine`, and scripted runner calls on temporary git repos and assert real files, metadata logs, exit codes, and queue state.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| `RETIRED` header in `status_set.py` | `aw ipd set superseded` moves the file and updates orchestrator history, but does not write `RETIRED YYYY-MM-DD: <reason>` into the plan body. | Write the `RETIRED YYYY-MM-DD: <reason>` banner in `agent_workflows/status_set.py` on `superseded` transitions. |
| Split engine | No `agent_workflows/review_split.py` exists and `artifact_meta.py` has no `split_from` field to enforce the one-split bound. | Create `agent_workflows/review_split.py` and register `split_from` in `agent_workflows/artifact_meta.py`. |
| Runner split hook | `agent_workflows/runner_shared.py::run_review_sequence` records `completed-negative` on `no-go` and takes no split action. | Trigger post-review split step on eligible R6 `no-go` outcomes and emit new plans as next actions. |
| Step file & README | `.aw/system/workflows/plan-review/steps/r6-decomposition.md` says automated splitting is deferred to Stage 2; `.aw/records/plans/README.md` describes the `RETIRED` header as manual ("You may also add"). | Update both docs to match shipped automated behavior. |

## Proposed changes (ordered, validatable)

### Automated split transaction and rollback lifecycle

```mermaid
flowchart TD
    Neg["Review ends completed-negative (no-go) with R6 split recommendation"] --> Elig{"Was status approved at review start OR split_from set?"}
    Elig -->|Yes| Refuse["Refuse auto-split: keep no-go and breakdown for human"]
    Elig -->|No| Author["Agent authors new Set (Order 00 orchestrator + Order 01+ children)"]
    Author --> Valid{"All pass ipd lint author, status to-review, and ipd coverage?"}
    Valid -->|No| Rollback["Delete new plan files and meta logs; restore modified logs; original stays in pending/"]
    Valid -->|Yes| Graph["Transaction via artifact_meta: transfer From-Backlog, From-Spec, Blocks-Release; set split_from; rewrite dependent Item-Dependencies to new orchestrator"]
    Graph --> GraphOk{"Graph transfer succeeded?"}
    GraphOk -->|No| Rollback
    GraphOk -->|Yes| Retire["aw ipd set superseded <orig-id6> -m 'split into Set <new-setid>' (writes RETIRED header)"]
    Retire --> Report["Report new Set plans as next actions (never enqueue in current run)"]
```

### Detailed changes

1. **`agent_workflows/status_set.py`**:
   - When transitioning an IPD to `superseded`, insert `> RETIRED <YYYY-MM-DD>: <message>` (or `RETIRED <YYYY-MM-DD>: <message>` matching `artifact_audit.py`'s banner matcher) immediately after the `# IPD:` heading line when no `RETIRED ` banner is already present, before moving the file to `superseded/` and committing or returning touched paths.
2. **`agent_workflows/artifact_meta.py`**:
   - Register optional `split_from` field (single `id6` string) on `ipd` records in the field registry so `artifact_meta.validate_event` accepts it cleanly without breaking existing records.
3. **`agent_workflows/review_split.py` (new)**:
   - `extract_r6_split_recommendation(review_text)`: detects whether the current round's `### Step R6` / `### Findings` section recommends a split and extracts the proposed Set id and child breakdown.
   - `check_split_eligibility(pre_review_status, plan_state)`: refuses when `pre_review_status == "approved"` or `plan_state.fields.get("split_from")` is non-empty, returning a typed reason.
   - `validate_split_set(repo_root, new_set_id, plan_paths)`: checks presence of one Order-00 orchestrator and at least one child plan, confirms every plan is `to-review` and conforms to `ipd_lint.lint_file(..., checkpoint="author")`, and confirms the orchestrator passes `orchestrator_readiness` / `aw ipd coverage`.
   - `apply_split_graph_and_retire(repo_root, original_id6, new_set_id, new_plan_paths, orchestrator_id6, *, actor)`: snapshots affected `.aw/records/meta/*.jsonl` files in memory before mutating; transfers `from_backlog`, `from_spec`, and `blocks_release` onto the new Set plans (unsetting them from `original_id6`); records `split_from: original_id6` on each new plan; scans all non-terminal plans and rewrites `item_dependencies` tokens referencing `original_id6` (preserving edge prefix such as `executed:`) to reference `orchestrator_id6`; invokes `aw ipd set superseded <original_id6> -m "split into Set <new_setid>"`; on any exception, restores every snapshotted metadata log and deletes all newly created plan files and metadata logs.
4. **`agent_workflows/runner_shared.py`**:
   - After `run_review_sequence` finishes with `completed-negative` and `no-go`, check for an R6 split recommendation; enforce eligibility against the pre-review status captured before Prompt 1; dispatch the split authoring turn in the review lane; run `validate_split_set` and `apply_split_graph_and_retire`; on failure, execute rollback and keep the original in `pending/`; record `review-split-completed` or `review-split-refused` / `review-split-failed` in `events.jsonl` and add the new plan paths to `next_actions` without adding them to `state["queue"]`.
5. **`.aw/system/workflows/plan-review/steps/r6-decomposition.md` and `.aw/records/plans/README.md`**:
   - Document the automated split step and automatic `RETIRED` banner insertion.

## Deferred / out of scope (with reason)

- Automatically splitting plans that were already `approved` before review: explicitly prohibited by `34var-nim29` Section 10 item 1 (`AC-12`).
  - Carrier-Declined: explicit safety refusal in spec `34var-nim29` Section 10 item 1.
- Enqueuing newly created split plans into the currently running runner invocation: explicitly prohibited by `34var-nim29` Section 10 item 6 and `76hik-sih74` Section 2.6.
  - Carrier-Declined: explicit queue-freeze invariant in `76hik-sih74` Section 2.6.
- Multi-level recursive splitting of split-created plans: explicitly prohibited by `34var-nim29` Section 10 item 7.
  - Carrier-Declined: explicit termination bound in spec `34var-nim29` Section 10 item 7.

## Scope check

- Over-scope: none. Only the new split module, runner hook, `status_set` retirement banner, `artifact_meta` `split_from` registration, step/README docs, and behavioral tests are in scope.
- Under-scope: none. All seven items of `34var-nim29` Section 10, `AC-11`, and `AC-12` are covered.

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
- Resolution or deferral rationale: Use the exact `RETIRED YYYY-MM-DD: <reason>` line format documented in `.aw/records/plans/README.md` and matched by `agent_workflows/artifact_audit.py` (checking the existing banner matcher in `artifact_audit.py` during E-01 so both agree). Placed directly after the H1 `# IPD:` heading so the YAML front-matter mirror and `aw-managed` comment remain untouched. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_status_set.py` output showing `aw ipd set superseded <id6> -m "split into Set revnew"` writes `RETIRED <YYYY-MM-DD>: split into Set revnew` into the retired plan body under `.aw/records/plans/superseded/`, passes `artifact_audit` banner detection, and does not duplicate the banner on repeat invocation.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output proving `34var-nim29 AC-12` eligibility and validation: (a) a plan with pre-review status `approved` is refused; (b) a plan carrying `split_from` is refused; and (c) an incomplete Set missing `to-review`, failing `aw ipd lint --phase author`, or failing `aw ipd coverage` is rejected before graph mutation.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output proving `34var-nim29 AC-11` and `34var-nim29 AC-12`: (a) splitting a plan carrying `From-Backlog`, `From-Spec`, and `Blocks-Release` transfers those fields to the new Set via `artifact_meta` events, unsets them on the superseded original, leaves the backlog item closable through `check_engine._carrier_is_executed` once the new plans execute, and rewrites another plan's `executed:<original-id6>` dependency to `executed:<new-orchestrator-id6>`; (b) a simulated failure during authoring or graph transfer deletes all newly created plan files and metadata logs and leaves the original plan and dependent plans untouched in `pending/`. Code path: `agent_workflows/review_split.py::apply_split_graph_and_retire` (created by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_review_split.py` output running the scripted-host review runner on an R6 `no-go` fixture plan, showing automatic split execution, `RETIRED` header on the superseded original, new Set plans listed in `next_actions`, and `state["queue"]` unchanged (no new plans enqueued in the active run). Code path: `agent_workflows/runner_shared.py` post-review split hook (wired by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git diff .aw/system/workflows/plan-review/steps/r6-decomposition.md .aw/records/plans/README.md` confirming removal of the Stage 1 deferral caveat and accurate documentation of automatic `RETIRED` banner creation.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_review_split.py tests/test_status_set.py` (naming each unit test for `status_set` `RETIRED` banner, `review_split.check_split_eligibility`, `apply_split_graph_and_retire` rollback and dependency rewriting, and scripted-host split hook) plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 34daj-tek48 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 34daj-tek48 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

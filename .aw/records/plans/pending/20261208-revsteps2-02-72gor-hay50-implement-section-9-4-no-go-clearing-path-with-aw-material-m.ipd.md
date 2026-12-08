---
id: 72gor-hay50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/72gor-hay50.jsonl; use `aw show 72gor-hay50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement Section 9.4 no-go clearing path with AW-MATERIAL marker and targeted re-review

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the Stage 2 remainder of Order 05 in specification `34var-nim29` (Section 9.4 and Section 15, MD-15, MD-16): when a human answers a `Blocking: yes` open question on a `reviewed` + `no-go` plan, evaluate both the agent's `AW-MATERIAL: yes|no` marker and the reviewed-contract hash against the last `plan-review:` commit so unchanged-contract answers clear directly to `go-pending-approval` via `aw ipd recheck-readiness --apply` with zero review prompts, while material changes trigger a targeted Section 8.3 re-review rather than a full review.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Marker parsing, contract-hash test, and targeted re-review

- [ ] E-01 Add `parse_material_marker(reply_text)` and `evaluate_nogo_clearing(...)` in `agent_workflows/review_rereview.py` for `34var-nim29 G2` (Section 9.4 items 1 to 5). Parse the last non-empty line (ignoring a trailing code fence line, exact case-sensitive match against `AW-MATERIAL: yes` and `AW-MATERIAL: no`, matching `parse_rereview_marker` rules) and evaluate the two-test clearing rule: compare the reviewed-contract hash (`agent_workflows/ipd_lifecycle.py::frozen_region_digest` plus `scope_paths` via `agent_workflows/plan_readiness.py::review_staleness_from_texts`) at the last `plan-review:` commit against the current plan, returning `clear` only when the hash is unchanged AND the marker is `no`, `reask` on the first missing or malformed marker, and `targeted-rereview` when the hash changed, the marker is `yes`, or a second marker parse fails.
  - Depends on: none
  - Expected outcome: `review_rereview.parse_material_marker` and `review_rereview.evaluate_nogo_clearing` implement every branch of Section 9.4 deterministically without invoking network or host processes.
  - Execution state: pending

- [ ] E-02 Add targeted re-review invocation support in `agent_workflows/review_sequence.py` and `agent_workflows/review_rereview.py` for `34var-nim29 G1` and `34var-nim29 G2` (Section 9.4 item 4, Section 8.3, MD-15). When invoked with `targeted_diff` (diff from the last `plan-review:` commit to the current plan), run a new review invocation whose first pass executes only the tier's review checks (`Q` or `R1` to `R7` previously applicable to the plan's recorded `Review-Depth`, limited to the changed sections and their dependents), followed by `S5`, `S6` (with the standard bounded re-review loop), and `S7` once at loop end.
  - Depends on: E-01
  - Expected outcome: A targeted re-review invocation skips full `P` and `T` re-entry, limits pass 1 checks to the changed sections and dependents using the provided diff, runs `S5` and `S6`, and writes verdict outputs once in `S7`.
  - Execution state: pending

### Task group 2: Runner integration, workflow instructions, and tests

- [ ] E-03 Wire the Section 9.4 clearing path into `agent_workflows/runner_shared.py` for answered `Blocking: yes` questions on `reviewed` + `no-go` plans (`aw runs answer` / `consume_answers` and interactive answer handling) across both OpenCode and Antigravity hosts. Prompt the answer-recording agent to resolve the open question (`Status: resolved` with the user's answer), apply any plan edits the answer requires, and end with a one-sentence reason followed by `AW-MATERIAL: yes` or `AW-MATERIAL: no`. On a missing or malformed marker, re-ask once in the same session; treat a second failure as `AW-MATERIAL: yes`. When `evaluate_nogo_clearing` returns `clear`, run `aw ipd recheck-readiness <id6> --apply` (moving `no-go` to `go-pending-approval` only when all `plan_readiness.recheck_readiness` conditions pass, never writing `go`, and sending zero review prompts). When `evaluate_nogo_clearing` returns `targeted-rereview`, dispatch the targeted re-review invocation of E-02.
  - Depends on: E-01, E-02
  - Expected outcome: Answering the sole blocking question on a `reviewed` + `no-go` plan clears directly to `go-pending-approval` when unchanged and marked `AW-MATERIAL: no`, and dispatches a targeted re-review otherwise.
  - Execution state: pending

- [ ] E-04 Update `.aw/system/workflows/askme/askme.md` to document the Section 9.4 clearing convention: when recording an answer to a `Blocking: yes` question on a `reviewed` + `no-go` plan, end the reply with a one-sentence materiality rationale and `AW-MATERIAL: yes` or `AW-MATERIAL: no`, and note that a human may force either path directly with `aw ipd recheck-readiness <id6> --apply` or `aw <host> review <id6> --yes`.
  - Depends on: E-03
  - Expected outcome: `.aw/system/workflows/askme/askme.md` states the exact `AW-MATERIAL: yes|no` closing-line rule and both manual override commands without altering unrelated `/askme` procedures.
  - Execution state: pending

- [ ] E-05 Add behavioral unit and scripted-host tests in `tests/test_review_rereview.py`, `tests/test_review_sequence.py`, and `tests/test_review_sequence_runner.py` exercising every Section 9.4 branch on fixture plans, including unchanged-contract clearing with zero review prompts, `E-*` action edit triggering targeted re-review, prose-only `AW-MATERIAL: yes` triggering targeted re-review, malformed-marker re-ask and fail-safe `yes` fallback, and `recheck-readiness` refusal when another blocking question, gating finding, or `REJECT - NEEDS REPLAN` verdict remains.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` metadata format (`.aw/records/meta/<id6>.jsonl` via `agent_workflows/artifact_meta.py` and `agent_workflows/open_questions.py`), while preserving compatibility with legacy Markdown `## Open questions` fixtures already used by `agent_workflows/plan_readiness.py::review_staleness_from_texts` and `agent_workflows/runner_shared.py::record_oq_answer`.
- **Existing `recheck-readiness` invariants**: `agent_workflows/readiness_recheck.py` and `agent_workflows/plan_readiness.py::recheck_readiness` already enforce the three clearing conditions (no open blocking question, no open gating finding, newest verdict not `REJECT - NEEDS REPLAN`) and can transition only `no-go` -> `go-pending-approval` (`go` is unreachable by construction). This plan reuses `recheck_readiness` rather than duplicating its predicates.
- **Existing reviewed-contract hash**: `agent_workflows/ipd_lifecycle.py::frozen_region_digest` hashes `- Scope-Paths:` plus every `E-*` and `V-*` action block, and `agent_workflows/plan_readiness.py::review_staleness_from_texts` compares that digest (plus normalized `scope_paths`) between the last `plan-review:` commit and the current plan.
- **Marker parser precedent**: `agent_workflows/review_rereview.py::parse_rereview_marker` already implements the last-non-empty-line, trailing-code-fence-ignoring, exact case-sensitive match pattern; `parse_material_marker` mirrors it exactly.
- **Behavioral tests only**: Tests execute the real clearing pipeline and scripted runner turns against temporary git fixtures and assert observed statuses, prompt counts, and transition events.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| `AW-MATERIAL:` parser | `agent_workflows/review_rereview.py` parses `AW-REVIEW:` only; no `AW-MATERIAL:` parser or clearing evaluator exists. | Add `parse_material_marker` and `evaluate_nogo_clearing`. |
| Targeted re-review entry | `agent_workflows/runner_shared.py::run_review_sequence` always starts from Prompt 1 (`P` + `T`); there is no targeted Section 8.3 first-pass invocation mode. | Add targeted re-review invocation path using diff from last `plan-review:` commit and recorded `Review-Depth`. |
| Answer-consumption hook | `agent_workflows/runner_shared.py::consume_answers` re-queues parked items for a full turn without distinguishing `reviewed` + `no-go` clearing via `recheck-readiness` vs targeted re-review. | Wire the two-test clearing decision, single marker re-ask, `aw ipd recheck-readiness --apply` call, and targeted re-review dispatch. |
| `/askme` documentation | `.aw/system/workflows/askme/askme.md` records resolved questions via `aw oq resolve` or legacy Markdown, but does not instruct emitting `AW-MATERIAL: yes|no` on `reviewed` + `no-go` plans. | Document the `AW-MATERIAL:` marker and manual override commands. |

## Proposed changes (ordered, validatable)

### Section 9.4 `no-go` clearing decision flow

```mermaid
flowchart TD
    Ans["Human answers Blocking: yes question on reviewed + no-go plan"] --> Agent["Agent resolves question, applies edits, emits AW-MATERIAL: yes|no"]
    Agent --> Parse{"Valid AW-MATERIAL marker?"}
    Parse -->|No: 1st fail| ReAsk["Re-ask once in session for AW-MATERIAL line"]
    ReAsk --> Parse2{"Valid on re-ask?"}
    Parse2 -->|No: 2nd fail| TreatYes["Treat as AW-MATERIAL: yes"]
    Parse2 -->|Yes| HashCheck
    Parse -->|Yes| HashCheck["Compare reviewed-contract hash vs last plan-review: commit"]
    TreatYes --> Targeted["Dispatch targeted re-review (Section 8.3 diff pass + S5 + S6 + S7)"]
    HashCheck --> Decision{"Hash unchanged AND AW-MATERIAL: no?"}
    Decision -->|Yes| Recheck["Run aw ipd recheck-readiness <id6> --apply (0 review prompts)"]
    Recheck --> Cleared["Plan moves no-go -> go-pending-approval (if all conditions clear)"]
    Decision -->|No| Targeted
```

### Detailed changes

1. **`agent_workflows/review_rereview.py`**:
   - Add `parse_material_marker(reply_text: str) -> Literal["yes", "no"] | None` using the same last-non-empty-line, trailing-fence-stripping, exact case-sensitive rules as `parse_rereview_marker`.
   - Add `ClearingDecision(NamedTuple)` with fields `action` (`"clear" | "reask" | "targeted-rereview"`), `marker`, `contract_changed`, and `reason`.
   - Add `evaluate_nogo_clearing(reviewed_text, current_text, reply_text, *, reviewed_scope_paths=None, current_scope_paths=None, already_reasked=False)` that inspects `plan_readiness.review_staleness_from_texts` for `"substantive-edit"` and combines it with `parse_material_marker`:
     - If marker is `None` and `not already_reasked`: return `action="reask"`.
     - If marker is `None` and `already_reasked`: treat as `"yes"` and return `action="targeted-rereview"`.
     - If `contract_changed` or marker == `"yes"`: return `action="targeted-rereview"`.
     - Otherwise (hash unchanged AND marker == `"no"`): return `action="clear"`.
2. **`agent_workflows/review_sequence.py` and `agent_workflows/review_rereview.py`**:
   - Add a `targeted_diff: str | None = None` mode to `run_review_sequence` (backed by helper `review_rereview.targeted_rereview_groups(tier, variant, in_set=in_set)`): read the plan's prior `Review-Depth` from `artifact_meta` (falling back to `standard` when absent), skip `P` and `T`, send the Section 8.3 diff-scoped review check prompts followed by `S5` and `S6`, enter the existing bounded re-review loop if `S6` returns `AGAIN` or a Section 8.2 trigger fires, and send `S7` once at loop end (MD-15).
3. **`agent_workflows/runner_shared.py`**:
   - Add a shared helper `run_nogo_answer_clearing(...)` invoked when answering a blocking question on a `reviewed` + `no-go` plan via `aw runs answer` / `consume_answers` or interactive answer resume:
     - Locate the plan's baseline text and `scope_paths` at its newest `plan-review:` commit via `plan_readiness.review_staleness_index` (or git lookup helper in `plan_readiness.py`).
     - Prompt the agent to record the answer (`aw oq resolve` or Markdown update per plan format), apply any required edits, and end with a one-sentence reason plus `AW-MATERIAL: yes|no`.
     - Evaluate with `review_rereview.evaluate_nogo_clearing`; re-ask once on `reask` using `render_reask("AW-MATERIAL", ...)`.
     - On `clear`, invoke `readiness_recheck.run_recheck_readiness` / `aw ipd recheck-readiness <id6> --apply` and record the `nogo-cleared-without-rereview` event in `events.jsonl` with `review_prompts_sent: 0`.
     - On `targeted-rereview`, compute the unified diff between the last `plan-review:` commit and the current plan and dispatch `run_review_sequence(..., targeted_diff=diff_text)`.
4. **`.aw/system/workflows/askme/askme.md`**:
   - Add a short subsection under `## Record project decisions` specifying the `AW-MATERIAL: yes|no` closing-line convention (preceded by a one-sentence reason) when resolving a `Blocking: yes` question on a `reviewed` + `no-go` plan, and naming the direct human overrides `aw ipd recheck-readiness <id6> --apply` and `aw <host> review <id6> --yes`.

## Deferred / out of scope (with reason)

- Changing `aw ipd recheck-readiness` to ever write `Readiness: go`: explicitly prohibited by `34var-nim29` Section 9.4 item 3 and `agent_workflows/readiness_recheck.py`.
  - Carrier-Declined: explicit safety invariant in `34var-nim29` Section 9.4 item 3.
- Spec-review or backlog-item no-go clearing: excluded by `34var-nim29` N1.
  - Carrier-Declined: explicit non-goal N1 of spec `34var-nim29`.

## Scope check

- Over-scope: none. Only the re-review module, review sequence, readiness/recheck helpers, shared runner, `/askme` workflow doc, and their behavioral tests are touched.
- Under-scope: none. Every item of `34var-nim29` Section 9.4 (items 1 through 6) and `AC-10` is covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` and confirm every Section 9.4 case passes.
2. Run the full repository test suite with bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Run `aw check all` and `aw ipd lint --phase pre-transition` on this plan before finalization.

## Spec / documentation sync

- Updates `.aw/system/workflows/askme/askme.md` (`E-04`) to document the `AW-MATERIAL: yes|no` closing marker and manual override commands.
- No spec amendments are required; `34var-nim29` Section 9.4 already specifies this contract completely.

## Open questions

### OQ-01: Default tier when a `reviewed` + `no-go` plan predates `- Review-Depth:` and needs a targeted re-review

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Fall back to `standard` when a `reviewed` + `no-go` plan has no recorded `Review-Depth` field in its metadata log (for example, a plan reviewed in single-turn mode before Stage 1). `standard` runs R1 to R4 on the changed sections and their dependents without forcing a full `complex` sweep on medium plans, while still checking references, executability, security, and engineering. Recommendation strength: medium.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_review_rereview.py` output naming test cases verifying `parse_material_marker` (trailing fence, case sensitivity, non-last-line ignored, missing/malformed returns `None`) and `evaluate_nogo_clearing` (`clear`, `reask`, `targeted-rereview` on hash change, `AW-MATERIAL: yes`, and second malformed fail-safe).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence.py` output showing a targeted re-review invocation receives the unified diff from the last `plan-review:` commit, runs only diff-scoped review checks plus `S5`, `S6`, and a single `S7`, and produces exactly one verdict-bearing history entry. Code path: `agent_workflows/review_sequence.py` and `agent_workflows/review_rereview.py` (created by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence_runner.py` output proving `34var-nim29 AC-10` on scripted-host fixture plans: (a) answering the sole blocking question with no contract edit and `AW-MATERIAL: no` ends at `go-pending-approval` with `0` review prompts sent; (b) answering with an `E-*` action edit dispatches a targeted re-review; (c) answering with `AW-MATERIAL: yes` dispatches a targeted re-review; and (d) a malformed marker triggers one re-ask and on second failure dispatches a targeted re-review. Code path: `agent_workflows/runner_shared.py::run_nogo_answer_clearing` (created by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `git diff .aw/system/workflows/askme/askme.md` showing the `AW-MATERIAL: yes|no` instruction with one-sentence rationale and the manual `aw ipd recheck-readiness` and `aw <host> review <id6> --yes` commands.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` (naming the unit tests for `parse_material_marker`, `evaluate_nogo_clearing`, `recheck_readiness` refusal cases, and `run_nogo_answer_clearing` proving `34var-nim29 AC-10`) plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 72gor-hay50 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 72gor-hay50 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

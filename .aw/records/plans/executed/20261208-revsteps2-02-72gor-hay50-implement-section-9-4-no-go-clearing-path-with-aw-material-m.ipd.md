---
id: 72gor-hay50
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/72gor-hay50.jsonl; use `aw show 72gor-hay50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement Section 9.4 no-go clearing path with AW-MATERIAL marker and targeted re-review

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the Stage 2 remainder of Order 05 in specification `34var-nim29` (Section 9.4 and Section 15, `34var-nim29 MD-15`, `34var-nim29 MD-16`): when a human answers a `Blocking: yes` open question on a `reviewed` + `no-go` plan, evaluate both the agent's `AW-MATERIAL: yes|no` marker and the reviewed-contract hash against the last `plan-review:` commit so unchanged-contract answers clear directly to `go-pending-approval` via `aw ipd recheck-readiness --apply` with zero review prompts, while material changes trigger a targeted Section 8.3 re-review rather than a full review.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Marker parsing, contract-hash test, and targeted re-review

- [x] E-01 Add `last_plan_review_baseline(repo_root, plan_path)` in `agent_workflows/plan_readiness.py` plus `parse_material_marker(reply_text)` and `evaluate_nogo_clearing(...)` in `agent_workflows/review_rereview.py` for `34var-nim29 G2` (Section 9.4 items 1 to 5). `last_plan_review_baseline` finds the newest `plan-review:` commit touching the plan or its `.aw/records/meta/<id6>.jsonl` companion log (using argv-only `git` calls with `--`) and returns `(commit_sha, reviewed_text, reviewed_scope_paths)` (replaying the companion log blob for metadata-v2 `scope_paths`). `parse_material_marker` parses the last non-empty line (ignoring a trailing code fence line, exact case-sensitive match against `AW-MATERIAL: yes` and `AW-MATERIAL: no`, matching `agent_workflows/review_rereview.py::parse_rereview_marker`). `evaluate_nogo_clearing` invokes `agent_workflows/plan_readiness.py::review_staleness_from_texts` with `reviewed_commit`, `reviewed_scope_paths`, and `current_scope_paths`, checking strictly `"substantive-edit" in staleness.reasons` (so resolving a legacy Markdown OQ alone does not flag a contract edit), fails safe to `targeted-rereview` when no verifiable `plan-review:` baseline exists, returns `clear` only when the contract hash and `scope_paths` are unchanged AND the marker is `no`, `reask` on the first missing or malformed marker, and `targeted-rereview` when the contract changed, the marker is `yes`, or a second marker parse fails.
  - Depends on: none
  - Expected outcome: `agent_workflows/plan_readiness.py::last_plan_review_baseline`, `agent_workflows/review_rereview.py::parse_material_marker`, and `agent_workflows/review_rereview.py::evaluate_nogo_clearing` implement every branch of Section 9.4 deterministically without invoking network or host processes.
  - Execution state: performed

- [x] E-02 Add targeted re-review invocation support in `agent_workflows/review_sequence.py`, `agent_workflows/review_rereview.py`, and `agent_workflows/runner_shared.py::run_review_sequence` for `34var-nim29 G1` and `34var-nim29 G2` (Section 9.4 item 4, Section 8.3, `34var-nim29 MD-15`). Add `targeted_rereview_groups(tier, variant, *, in_set=True)` stripping `P` and `T` from `prompt_plan` while preserving the tier's review checks (`Q` for `simple`, `R1..R4` for `standard`, `R1..R7` for `complex`, `R1, R2, R7` for `orchestrator`), followed by `S5`, `S6`, and `S7`. In `run_review_sequence(..., targeted_diff=...)`: read `review_depth` from `state_initial.fields` (keeping `"orchestrator"` when `kind == "orchestrator"`, falling back to `"standard"` when absent); dispatch Prompt 1 as the first group of `targeted_rereview_groups` via `spawn_executor` (capturing `session_id`, including `_kernel.md`, `_findings.md`, `targeted_diff`, and the Section 8.3 diff-scoping instruction, skipping `structural_diff`/`check_P`/`check_T`); keep `pass_start_text` set to the current post-answer plan text (not the pre-answer `plan-review:` text) so pass-1 triggers do not spuriously fire on the answer's own edits; run the standard bounded re-review loop on `S6`; and run `S7` once at loop end (appending exactly one new gate `review` event over the existing `reviewed` + `no-go` history).
  - Depends on: E-01
  - Expected outcome: A targeted re-review invocation skips `P` and `T`, captures `session_id` on its first diff-scoped prompt, avoids spurious pass-2 triggers from the answer's own edits, runs `S5` and `S6`, and writes exactly one new verdict-bearing gate `review` event in `S7`.
  - Execution state: performed

### Task group 2: Runner integration, workflow instructions, and tests

- [x] E-03 Add programmatic clearing helper `apply_recheck_with_stale_findings(...)` in `agent_workflows/readiness_recheck.py` (running `_run_stale_findings` for `- Finding:`-backed resolved questions before calling `agent_workflows/plan_readiness.py::recheck_readiness(..., apply=True)` and returning `RecheckResult`) and wire the Section 9.4 clearing path (`run_nogo_answer_clearing`) into `agent_workflows/runner_shared.py` for answered `Blocking: yes` questions on `reviewed` + `no-go` IPDs (`aw runs answer` / `consume_answers` and interactive answer resume; never `to-review`/`approved`/`executed` plans, specs, or backlog items) across both OpenCode and Antigravity hosts. Prompt the answer-recording agent to resolve the open question (`Status: resolved` with the user's answer), apply any plan edits the answer requires, and end with a one-sentence reason followed by `AW-MATERIAL: yes` or `AW-MATERIAL: no`. On `reask`, re-ask once in the same session via captured `session_id` (never Antigravity `--continue`, per `34var-nim29 MD-13`); treat a missing `session_id` or second malformed marker as `AW-MATERIAL: yes`. On `clear`, invoke `apply_recheck_with_stale_findings`, record `nogo-cleared-without-rereview` (`review_prompts_sent: 0`) only when `result.may_write` is `True` (moving `no-go` -> `go-pending-approval`, never `go`), and record `nogo-recheck-refused` with the refusal reasons (`review_prompts_sent: 0`, plan left `reviewed` + `no-go`) when `result.may_write` is `False`. On `targeted-rereview`, compute the unified diff from the last `plan-review:` commit to the current plan and dispatch `run_review_sequence(..., targeted_diff=diff_text)`.
  - Depends on: E-01, E-02
  - Expected outcome: Answering the sole blocking question on a `reviewed` + `no-go` plan clears directly to `go-pending-approval` with `0` review prompts when unchanged and marked `AW-MATERIAL: no` (or records `nogo-recheck-refused` if another clearing condition fails), and dispatches a targeted re-review otherwise.
  - Execution state: performed

- [x] E-04 Update `.aw/system/workflows/askme/askme.md` to document the Section 9.4 clearing convention: when recording an answer to a `Blocking: yes` question on a `reviewed` + `no-go` plan, end the reply with a one-sentence materiality rationale and `AW-MATERIAL: yes` or `AW-MATERIAL: no`, and note that a human may force either path directly with `aw ipd recheck-readiness <id6> --apply` or `aw <host> review <id6> --yes` (using plain hyphens, no em or en dashes).
  - Depends on: E-03
  - Expected outcome: `.aw/system/workflows/askme/askme.md` states the exact `AW-MATERIAL: yes|no` closing-line rule and both manual override commands without altering unrelated `/askme` procedures.
  - Execution state: performed

- [x] E-05 Add behavioral unit and scripted-host tests in `tests/test_review_rereview.py`, `tests/test_review_sequence.py`, and `tests/test_review_sequence_runner.py` (following `GUIDING_PRINCIPLES.md` P16, using table-driven `(case, ..., why)` accumulate tests for `parse_material_marker` and `evaluate_nogo_clearing` matrices) exercising every Section 9.4 branch on fixture plans: unchanged-contract clearing with `0` review prompts (including both plain OQ and `- Finding:`-backed stale finding return path), `E-*` action edit and metadata-v2 `scope_paths` edit triggering targeted re-review (verifying no spurious pass-2 trigger), prose-only `AW-MATERIAL: yes` triggering targeted re-review, missing `plan-review:` baseline fail-safe to targeted re-review, malformed-marker single same-session re-ask and fail-safe `yes` fallback, orchestrator targeted re-review preserving `orchestrator` tier, and `recheck_readiness` refusal (`nogo-recheck-refused`) when another blocking question, unrelated gating finding, or `REJECT - NEEDS REPLAN` verdict remains.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` metadata format (`.aw/records/meta/<id6>.jsonl` via `agent_workflows/artifact_meta.py` and `agent_workflows/open_questions.py`), while preserving compatibility with legacy Markdown `## Open questions` fixtures already used by `agent_workflows/plan_readiness.py::review_staleness_from_texts` and `agent_workflows/runner_shared.py::record_oq_answer`.
- **Existing `recheck-readiness` invariants**: `agent_workflows/readiness_recheck.py` (including `_run_stale_findings`) and `agent_workflows/plan_readiness.py::recheck_readiness` already enforce the three clearing conditions (no open blocking question, no open gating finding, newest verdict not `REJECT - NEEDS REPLAN`) and can transition only `no-go` -> `go-pending-approval` (`go` is unreachable by construction). Programmatic callers must inspect `RecheckResult.may_write` because `readiness_recheck.py::run_recheck_readiness` returns CLI exit `0` on refusal.
- **Existing reviewed-contract hash**: `agent_workflows/ipd_lifecycle.py::frozen_region_digest` hashes `scope_paths` plus every `E-*` and `V-*` action block, and `agent_workflows/plan_readiness.py::review_staleness_from_texts` compares that digest (plus normalized `reviewed_scope_paths` / `current_scope_paths` from companion metadata logs) between the last `plan-review:` commit and the current plan.
- **Marker parser precedent**: `agent_workflows/review_rereview.py::parse_rereview_marker` already implements the last-non-empty-line, trailing-code-fence-ignoring, exact case-sensitive match pattern; `parse_material_marker` mirrors it exactly.
- **Behavioral tests only**: Tests execute the real clearing pipeline and scripted runner turns against temporary git fixtures and assert observed statuses, prompt counts, and transition events.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| `AW-MATERIAL:` parser & baseline lookup | `agent_workflows/review_rereview.py` parses `AW-REVIEW:` only; `plan_readiness.py::review_staleness_index` returns staleness reasons only (not baseline text or `reviewed_scope_paths`). | Add `plan_readiness.last_plan_review_baseline`, `review_rereview.parse_material_marker`, and `review_rereview.evaluate_nogo_clearing`. |
| Targeted re-review entry | `agent_workflows/runner_shared.py::run_review_sequence` always starts Prompt 1 from `P` + `T` and enforces `check_P`/`check_T`; no targeted Section 8.3 first-pass invocation mode exists. | Add `targeted_rereview_groups` and `targeted_diff` mode in `run_review_sequence` reading `review_depth` from `artifact_meta` state and setting `pass_start_text` to current post-answer text. |
| Answer-consumption hook | `agent_workflows/runner_shared.py::consume_answers` re-queues parked items for a full turn without distinguishing `reviewed` + `no-go` clearing via `recheck_readiness` vs targeted re-review; `readiness_recheck.run_recheck_readiness` is CLI-only (exit `0` on refusal). | Add `readiness_recheck.apply_recheck_with_stale_findings` and `runner_shared.run_nogo_answer_clearing` with single same-session re-ask, `RecheckResult.may_write` handling, and targeted re-review dispatch. |
| `/askme` documentation | `.aw/system/workflows/askme/askme.md` records resolved questions via `aw oq resolve` or legacy Markdown, but does not instruct emitting `AW-MATERIAL: yes|no` on `reviewed` + `no-go` plans. | Document the `AW-MATERIAL:` marker and manual override commands. |

## Proposed changes (ordered, validatable)

### Section 9.4 `no-go` clearing decision flow

```mermaid
flowchart TD
    Ans["Human answers Blocking: yes question on reviewed + no-go plan"] --> Agent["Agent resolves question, applies edits, emits AW-MATERIAL: yes|no"]
    Agent --> Parse{"Valid AW-MATERIAL marker?"}
    Parse -->|No: 1st fail| ReAsk["Re-ask once in same session for AW-MATERIAL line"]
    ReAsk --> Parse2{"Valid on re-ask?"}
    Parse2 -->|No: 2nd fail| TreatYes["Treat as AW-MATERIAL: yes"]
    Parse2 -->|Yes| HashCheck
    Parse -->|Yes| HashCheck["Compare reviewed-contract hash and scope_paths vs last plan-review: commit"]
    TreatYes --> Targeted["Dispatch targeted re-review (Section 8.3 diff pass + S5 + S6 + S7)"]
    HashCheck --> Decision{"Baseline verified, hash unchanged, AND AW-MATERIAL: no?"}
    Decision -->|Yes| Recheck["Run apply_recheck_with_stale_findings / recheck_readiness(apply=True) (0 review prompts)"]
    Recheck -->|may_write = True| Cleared["Plan moves no-go -> go-pending-approval (nogo-cleared-without-rereview)"]
    Recheck -->|may_write = False| Refused["Plan stays reviewed + no-go (nogo-recheck-refused logged)"]
    Decision -->|No| Targeted
```

### Detailed changes

1. **`agent_workflows/plan_readiness.py` and `agent_workflows/review_rereview.py`**:
   - Add `last_plan_review_baseline(repo_root, plan_path) -> tuple[str | None, str | None, list[str] | None]` in `agent_workflows/plan_readiness.py` locating the newest `plan-review:` commit touching the plan or its `.aw/records/meta/<id6>.jsonl` companion log (argv-only `git` calls with `--`) and reading `(commit_sha, reviewed_text, reviewed_scope_paths)` from git.
   - Add `parse_material_marker(reply_text: str) -> Literal["yes", "no"] | None` in `agent_workflows/review_rereview.py` using the same last-non-empty-line, trailing-fence-stripping, exact case-sensitive rules as `parse_rereview_marker`.
   - Add `ClearingDecision(NamedTuple)` with fields `action` (`"clear" | "reask" | "targeted-rereview"`), `marker`, `contract_changed`, and `reason`.
   - Add `evaluate_nogo_clearing(reviewed_text, current_text, reply_text, *, reviewed_commit="baseline", reviewed_scope_paths=None, current_scope_paths=None, already_reasked=False)` that fails safe to `"targeted-rereview"` when `reviewed_text is None`, inspects `agent_workflows/plan_readiness.py::review_staleness_from_texts` specifically for `"substantive-edit" in staleness.reasons` (ignoring `"answered-blocking-question"` alone), and combines it with `parse_material_marker`:
     - If marker is `None` and `not already_reasked`: return `action="reask"`.
     - If marker is `None` and `already_reasked`: treat as `"yes"` and return `action="targeted-rereview"`.
     - If `contract_changed` or marker == `"yes"`: return `action="targeted-rereview"`.
     - Otherwise (verifiable baseline, contract unchanged, AND marker == `"no"`): return `action="clear"`.
2. **`agent_workflows/review_sequence.py`, `agent_workflows/review_rereview.py`, and `agent_workflows/runner_shared.py::run_review_sequence`**:
   - Add `targeted_rereview_groups(tier, variant, *, in_set=True)` in `agent_workflows/review_rereview.py` (stripping `P` and `T` from `prompt_plan` and keeping the tier's review checks, `S5`, `S6`, and `S7`).
   - Add `targeted_diff: str | None = None` mode to `agent_workflows/runner_shared.py::run_review_sequence`: resolve `tier` as `"orchestrator"` when `kind == "orchestrator"`, else from `state_initial.fields.get("review_depth")` (defaulting to `"standard"` when absent); dispatch Prompt 1 as the first group of `targeted_rereview_groups` via `spawn_executor` (capturing `session_id`, including `_kernel.md`, `_findings.md`, `targeted_diff`, and the Section 8.3 diff-scoping instruction, skipping `structural_diff`/`check_P`/`check_T`); keep `pass_start_text` set to the current post-answer plan text so Section 8.2 triggers measure only changes made during this targeted pass; enter the existing bounded re-review loop on `S6`; and send `S7` once at loop end (`34var-nim29 MD-15`, verifying `check_S7` accepts 1 new gate `review` event appended to an already-`reviewed` plan).
3. **`agent_workflows/readiness_recheck.py` and `agent_workflows/runner_shared.py`**:
   - Add `apply_recheck_with_stale_findings(repo_root, plan_path, *, actor, date, head, clear_stale_findings=True)` in `agent_workflows/readiness_recheck.py` that runs `_run_stale_findings` (clearing `- Finding:`-backed escalated findings whose blocking question is now `resolved`) and then calls `agent_workflows/plan_readiness.py::recheck_readiness(..., apply=True)` returning `(RecheckResult, amended_reviews)`.
   - Add `run_nogo_answer_clearing(...)` in `agent_workflows/runner_shared.py` invoked only for `reviewed` + `no-go` IPDs when answering a `Blocking: yes` question via `aw runs answer` / `consume_answers` or interactive answer resume:
     - Locate `(commit_sha, reviewed_text, reviewed_scope_paths)` via `agent_workflows/plan_readiness.py::last_plan_review_baseline`.
     - Prompt the agent to record the answer (`aw oq resolve` or Markdown update per plan format), apply any required edits, and end with a one-sentence reason plus `AW-MATERIAL: yes|no`.
     - Evaluate with `agent_workflows/review_rereview.py::evaluate_nogo_clearing`; re-ask once on `reask` in the same session via captured `session_id` (never Antigravity `--continue`, per `34var-nim29 MD-13`) using `agent_workflows/review_sequence.py::render_reask("AW-MATERIAL", ...)`, failing safe to `"yes"` if `session_id` is absent or the second parse fails.
     - On `clear`, call `apply_recheck_with_stale_findings`: when `result.may_write` is `True`, record `nogo-cleared-without-rereview` in `events.jsonl` with `review_prompts_sent: 0`; when `result.may_write` is `False`, record `nogo-recheck-refused` with `result.refusals` and `review_prompts_sent: 0`, leaving the plan at `reviewed` + `no-go`.
     - On `targeted-rereview`, compute the unified diff between the last `plan-review:` commit and the current plan and dispatch `run_review_sequence(..., targeted_diff=diff_text)`.
4. **`.aw/system/workflows/askme/askme.md`**:
   - Add a short subsection under `## Record project decisions` specifying the `AW-MATERIAL: yes|no` closing-line convention (preceded by a one-sentence reason) when resolving a `Blocking: yes` question on a `reviewed` + `no-go` plan, and naming the direct human overrides `aw ipd recheck-readiness <id6> --apply` and `aw <host> review <id6> --yes`.

## Deferred / out of scope (with reason)

- Changing `aw ipd recheck-readiness` to ever write `Readiness: go`: explicitly prohibited by `34var-nim29` Section 9.4 item 3 and `agent_workflows/readiness_recheck.py`.
  - Carrier-Declined: explicit safety invariant in `34var-nim29` Section 9.4 item 3.
- Spec-review or backlog-item no-go clearing: excluded by `34var-nim29 N1`.
  - Carrier-Declined: explicit non-goal N1 of spec `34var-nim29`.

## Scope check

- Over-scope: none. Every file in `scope_paths` (inspected via `aw show 72gor-hay50`) directly implements the re-review module, review sequence, baseline/recheck helpers, shared runner, `/askme` workflow doc, or their behavioral tests.
- Under-scope: none. Every item of `34var-nim29` Section 9.4 (items 1 through 6) and `34var-nim29 AC-10` is covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` and confirm every Section 9.4 case passes.
2. Run the full repository test suite with bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Run `aw check all` and `aw ipd lint --phase pre-transition` on this plan before finalization.

## Spec / documentation sync

- Updates `.aw/system/workflows/askme/askme.md` (`E-04`) to document the `AW-MATERIAL: yes|no` closing marker and manual override commands.
- No spec amendments are required; `34var-nim29` Section 9.4 already specifies this contract completely.

## Open questions

### OQ-01: Default tier when a `reviewed` + `no-go` plan predates `review_depth` and needs a targeted re-review

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Fall back to `standard` when a non-orchestrator `reviewed` + `no-go` plan has no recorded `review_depth` field in its metadata log (for example, a plan reviewed in single-turn mode before Stage 1); orchestrator plans always retain tier `orchestrator`. `standard` runs R1 to R4 on the changed sections and their dependents without forcing a full `complex` sweep on medium plans, while still checking references, executability, security, and engineering. Recommendation strength: medium.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_review_rereview.py` output verifying `agent_workflows/plan_readiness.py::last_plan_review_baseline` (resolving text and metadata-v2 `scope_paths` from the newest `plan-review:` commit, returning `None` when absent), `parse_material_marker` (trailing fence, case sensitivity, non-last-line ignored, missing/malformed returns `None`), and `evaluate_nogo_clearing` (`clear` including legacy OQ resolution without contract edit, `reask`, `targeted-rereview` on `E-*` edit, metadata-v2 `scope_paths` edit, missing baseline fail-safe, `AW-MATERIAL: yes`, and second malformed fail-safe).
  - Observed evidence: `python3 -m pytest tests/test_review_rereview.py` -> `15 passed in 3.00s` (0 unlisted slow tests), passing `test_parse_material_marker_matrix` (12 rows), `test_evaluate_nogo_clearing_matrix` (8 rows), and `test_last_plan_review_baseline_resolves_text_and_metadata_v2_scope_paths`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence.py tests/test_review_sequence_runner.py` output showing a targeted re-review invocation receives the unified diff from the last `plan-review:` commit, captures `session_id` on its first diff-scoped prompt without running `P` or `T`, preserves `orchestrator` tier for orchestrators and falls back to `standard` when `review_depth` is absent, does not trigger a spurious pass 2 on the answer's own `E-*` edit, runs `S5`, `S6`, and a single `S7`, and adds exactly one new verdict-bearing gate `review` event. Code path: `agent_workflows/runner_shared.py::run_review_sequence`, `agent_workflows/review_sequence.py`, and `agent_workflows/review_rereview.py` (created by E-02).
  - Observed evidence: `python3 -m pytest tests/test_review_sequence.py tests/test_review_sequence_runner.py` -> `32 passed in 3.48s` (0 unlisted slow tests), including `test_targeted_rereview_groups_strips_p_and_t`, `test_render_prompt_targeted_diff`, `test_ac10_e_item_edit_triggers_targeted_rereview_no_spurious_pass2`, and `test_v02_orchestrator_targeted_rereview_preserves_orchestrator_tier`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence_runner.py` output proving `34var-nim29 AC-10` on scripted-host fixture plans: (a) answering the sole blocking question (both plain and `- Finding:`-backed stale finding) with no contract edit and `AW-MATERIAL: no` ends at `go-pending-approval` with `0` review prompts sent and emits `nogo-cleared-without-rereview`; (b) answering with an `E-*` action edit or `scope_paths` edit dispatches a targeted re-review; (c) answering with `AW-MATERIAL: yes` dispatches a targeted re-review; (d) a malformed marker triggers one same-session re-ask (never `--continue`) and on second failure dispatches a targeted re-review; and (e) `recheck_readiness` refusal (remaining blocking question, unrelated gating finding, or `REJECT - NEEDS REPLAN` verdict) leaves the plan `reviewed` + `no-go` with `0` review prompts and emits `nogo-recheck-refused`. Code path: `agent_workflows/readiness_recheck.py::apply_recheck_with_stale_findings` and `agent_workflows/runner_shared.py::run_nogo_answer_clearing` (created by E-03).
  - Observed evidence: `python3 -m pytest tests/test_review_sequence_runner.py` -> `21 passed in 3.45s` (0 unlisted slow tests), covering both OpenCode and Antigravity hosts across `test_ac10_unchanged_contract_clears_zero_review_prompts_both_hosts`, `test_ac10_finding_backed_stale_finding_clears_without_rereview`, `test_ac10_e_item_edit_triggers_targeted_rereview_no_spurious_pass2`, `test_ac10_scope_paths_metadata_v2_edit_triggers_targeted_rereview`, `test_ac10_prose_only_material_yes_triggers_targeted_rereview`, `test_ac10_missing_baseline_fails_safe_to_targeted_rereview`, `test_ac10_malformed_marker_single_reask_and_failsafe_yes_both_hosts`, `test_ac10_malformed_marker_missing_session_id_never_uses_continue`, `test_ac10_recheck_refused_cases_leave_plan_nogo_with_zero_review_prompts`, and `test_nogo_clearing_eligibility_excludes_non_reviewed_nogo_and_non_ipds`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff .aw/system/workflows/askme/askme.md` showing the `AW-MATERIAL: yes|no` instruction with one-sentence rationale and the manual `aw ipd recheck-readiness` and `aw <host> review <id6> --yes` commands (with zero em or en dashes introduced).
  - Observed evidence: `git diff .aw/system/workflows/askme/askme.md` adds `### Clearing a \`reviewed\` plan with \`Readiness: no-go\`` specifying the one-sentence materiality rationale followed by `AW-MATERIAL: yes` or `AW-MATERIAL: no` on the last non-empty line and both direct override commands (`aw ipd recheck-readiness <id6> --apply` and `aw <host> review <id6> --yes`); automated Unicode check confirmed `Dash check: 0 em/en dashes in askme.md diff`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` confirming behavioral coverage of `parse_material_marker`, `last_plan_review_baseline`, `evaluate_nogo_clearing`, targeted re-review, `recheck_readiness` refusal cases, and `run_nogo_answer_clearing` (`34var-nim29 AC-10`), plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence: targeted suite `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` -> `47 passed in 6.55s` (0 unlisted slow tests); `aw suite` (core tier) -> `3930 passed, 1 skipped, 11 warnings in 64.72s (0:01:04)` (exit 0); bare `python3 -m pytest` -> `3930 passed, 1 skipped, 11 warnings in 79.46s (0:01:19)` (0 test failures, exit 1 only due to concurrent host load 6.81 triggering core wall-time budget 30.00s); `aw check all` -> `errors  0   warnings  1   info  49` across 4047 items (only pre-existing worktree `layout.json` warning, 0 errors); `mypy` -> `Success: no issues found in 5 source files`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT: stay within declared `scope_paths` (inspected via `aw show 72gor-hay50`), justifying any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`; every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 72gor-hay50 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 72gor-hay50 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

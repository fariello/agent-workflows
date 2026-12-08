---
id: 57vef-dug56
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/57vef-dug56.jsonl; use `aw show 57vef-dug56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route review, spec, advise, and release-review workflows through askme.md

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements the review, specification, advisory, and release-review workflow integration required by backlog item `34xiw-boc63`. It replaces conflicting batch-questioning rules (`"one to three related questions per prompt"`, `"ask in small batches"`, `"batch a few"`, and `"roughly 3 to 7"` questions at once) and duplicate question-composition summaries across eight core workflows with mandatory references to `.aw/system/workflows/askme/askme.md`, while preserving each workflow's own decision ownership, escalation, non-interactive fallback, and recording rules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route plan-review, plan-review-long, and spec-review through askme.md

- [ ] E-01 Update `.aw/system/workflows/spec-review/spec-review.md` so interactive open-question resolution routes through `../askme/askme.md` instead of batching one to three questions per prompt.
  1. Add an `Interactive human questions and decisions` row to `## What is SHARED and must not be re-stated here` naming `../askme/askme.md` as the single authority.
  2. Replace the batching and duplicate six-part list in `### 3.2 Ask interactively` (`"ask one to three related questions per prompt, presenting the whole question set INSIDE the prompt..."`) with a mandatory instruction to read and follow `../askme/askme.md` (one decision at a time, self-contained context and option consequences, wait for the human's answer, treat explanation requests as non-decisions, and record each answer before asking the next).
  3. Preserve all spec-review-specific rules: Step 3.1 `### Decisions` logging and `Reversible: no` escalation, Step 3.2 post-answer spec edits and rubric re-checks, Step 3.3 non-interactive verdict (`REVIEWED - OPEN QUESTIONS`), Memory kernel item 10 (verdict-free framing), and the three prohibitions.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/spec-review/spec-review.md` routes all interactive questions through `../askme/askme.md` with zero `"one to three"` batching text and all spec-review ownership rules preserved.
  - Execution state: pending

- [ ] E-02 Update `.aw/system/workflows/plan-review/steps/s5-questions.md` and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` in parity so both plan-review variants route interactive questioning through `askme.md` instead of batching one to three questions or repeating a six-part list.
  1. In `.aw/system/workflows/plan-review/steps/s5-questions.md` (`### 3.2 Ask interactively`), remove `"In an interactive run, ask one to three related questions per prompt."` and the duplicate numbered 1-6 question-composition list and P12 restatement; replace them with a mandatory instruction to read and follow `../../askme/askme.md` for every human decision (one decision at a time, wait, record each answer before asking the next, treat explanation requests as non-decisions). Retain the interactive-only notice (runner non-interactive review follows Section 3.3), the post-answer owning-plan edit and rubric re-check steps, Section 3.1 (`### Decisions`, HOW demonstration, `Reversible: no`, finding escalation, carriers), Section 3.3 (`REVIEWED - OPEN QUESTIONS`, `NO-GO`), and the escalation return path.
  2. In `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (`## 1. Resolve open questions`), apply the exact matching replacement pointing to `../askme/askme.md` (removing `"ask one to three related questions at a time"` and the duplicate numbered 1-6 list and P12 restatement) so parity with `plan-review/steps/s5-questions.md` is preserved.
  - Depends on: none
  - Expected outcome: both `s5-questions.md` and `03-resolve-and-finalize.md` route interactive questions through `askme.md` using valid relative paths (`../../askme/askme.md` and `../askme/askme.md`), contain zero `"one to three"` batching instructions, and retain all plan-review ownership and recording rules.
  - Execution state: pending

### Task group 2: Route spec, advise, and release-review workflows through askme.md

- [ ] E-03 Update `.aw/system/workflows/spec/spec.md` and `.aw/system/workflows/advise/advise.md` to route substantive project questions, pickers, and edit-consent prompts through `../askme/askme.md`.
  1. In `.aw/system/workflows/spec/spec.md` (`## Protocol` item 2), replace `"ask in small batches, not all at once; when a question is a picker/decision, put its full question set - context, question, options - inside the interactive prompt itself, per GUIDING_PRINCIPLES P12"` with a mandatory instruction to follow `../askme/askme.md` (one decision at a time, self-contained context and consequences, wait and record before the next question) for interview decisions, location confirmation, and draft confirmations. Keep spec-drafting scope, `aw specs new`, and assumption/open-question recording intact.
  2. In `.aw/system/workflows/advise/advise.md` (`## Selecting the persona` item 4, `## Interaction model` bullet 1, and `## Editing the artifact`), replace the duplicate P12 question-set summary and `"batch a few, go deeper based on answers"` with a mandatory instruction to follow `../askme/askme.md` whenever asking a substantive project question, presenting the persona picker, or requesting per-change artifact edit consent. Preserve `advise`'s persona charter, coaching dialogue purpose, per-change consent ownership, and `session-summary.md` run record.
  - Depends on: none
  - Expected outcome: `spec.md` and `advise.md` both route substantive human questions through `../askme/askme.md` with no duplicate P12 summary or batch-question instruction.
  - Execution state: pending

- [ ] E-04 Update `.aw/system/workflows/release-review/00-run-protocol.md`, `.aw/system/workflows/release-review/07-implementation.md`, and `.aw/system/workflows/release-review/09-release-execution.md` so release-review human questions and release-action confirmations route through `../askme/askme.md`.
  1. In `00-run-protocol.md` (`### Asking for missing intent` and `## Section 1 pre-flight gate`), require following `../askme/askme.md` (asking one decision at a time rather than batching multiple questions in one prompt; for missing intent, keep the bounded cap of roughly 3 to 7 total questions across the pause, asked one at a time via `../askme/askme.md`). Retain verdict-free framing, `05-decisions.md` and `00-run-metadata.md` recording, abort-pre-flight semantics, and the non-interactive fallback.
  2. In `07-implementation.md` (where it references the missing-intent bounded exception in `00-run-protocol.md`), specify that those questions are asked one at a time via `../askme/askme.md` and recorded in `05-decisions.md`.
  3. In `09-release-execution.md` (`### 5. Tag the release`), specify that each separate default-NO external confirmation (tag, push, GitHub Release) and multi-remote disambiguation prompt must follow `../askme/askme.md` (one decision at a time with explicit consequences), while preserving all hard preconditions, `aw releases readiness`, and rung B/C rules.
  - Depends on: none
  - Expected outcome: all three release-review files route interactive human questions and release confirmations through `../askme/askme.md` while keeping release-review decision ownership, default-NO confirmations, and non-interactive fallbacks intact.
  - Execution state: pending

### Task group 3: Validate installed workflow contracts and repository checks

- [ ] E-05 Validate the updated workflow files via `tests/test_plan_review_step_files.py`, a temporary target-repo install check (`aw doctor --json` zero dangling references), bare `python3 -m pytest`, and `aw sanitize --agent`.
  1. Run `python3 -m pytest tests/test_plan_review_step_files.py -v` and confirm all installed plan-review and askme contract checks pass.
  2. Run `python3 -m pytest -o addopts="" tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references -v` to verify that every relative `askme.md` path added across the eight workflows resolves cleanly in an installed target repository with zero `doctor.dangling-doc-reference` findings.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all workflow contract tests, `aw doctor` dangling-reference check, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `.aw/system/workflows/spec-review/spec-review.md` explicitly enforces single-sourcing via its `## What is SHARED and must not be re-stated here` table (stating that duplicated shared procedures are defects to be replaced by references).
- `.aw/system/workflows/plan-review/plan-review.md` and `.aw/system/workflows/plan-review-long/plan-review-long.md` are kept in deliberate parity; `plan-review/steps/s5-questions.md` is two directories below `.aw/system/workflows/` (`../../askme/askme.md`), while `plan-review-long/03-resolve-and-finalize.md`, `spec-review/spec-review.md`, `spec/spec.md`, `advise/advise.md`, and `release-review/*.md` are one directory below (`../askme/askme.md`).
- Installed workflow files are copied verbatim from `.aw/system/workflows/` into target repositories by `agent_workflows/engine.py::install_into_repo`, so every link inside them must be relative and target-neutral (no AW-repo-only assumptions).
- `tests/test_plan_review_step_files.py` validates installed `plan-review` step files and `askme.md`; `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references` checks installed docs for dangling references.
- Cite code and workflows by repository path and heading/symbol, never bare line numbers (`IPD-C801`). Commit only through `aw commit 57vef-dug56 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/system/workflows/spec-review/spec-review.md` (`### 3.2 Ask interactively`) | Instructs `"ask one to three related questions per prompt"` and repeats a shorter 6-item question-composition list instead of requiring `../askme/askme.md`. |
| F-02 | `.aw/system/workflows/plan-review/steps/s5-questions.md` (`### 3.2 Ask interactively`) and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (`## 1. Resolve open questions`) | Both instruct `"ask one to three related questions"` and duplicate a numbered 1-6 question-composition list and P12 summary instead of routing through `askme.md`. |
| F-03 | `.aw/system/workflows/spec/spec.md` (`## Protocol` item 2) and `.aw/system/workflows/advise/advise.md` (`## Selecting the persona` item 4, `## Interaction model`) | Both instruct batching (`"ask in small batches"`, `"batch a few"`) and duplicate P12 self-contained question wording instead of referencing `../askme/askme.md`. |
| F-04 | `.aw/system/workflows/release-review/00-run-protocol.md` (`### Asking for missing intent`, `## Section 1 pre-flight gate`), `07-implementation.md`, and `09-release-execution.md` (`### 5. Tag the release`) | Describe interactive missing-intent questions (`"roughly 3 to 7"`), the Section 1 pre-flight gate, and external release confirmations without routing question composition through `../askme/askme.md`. |

### Entity relationships across routed core workflows and askme.md

The entity-relationship diagram below shows how the eight core workflow documents in this plan delegate interactive question composition to `.aw/system/workflows/askme/askme.md` while keeping their own recording and gate rules. The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    ASKME_MD ||--o{ SPEC_REVIEW : governs_interactive_questions
    ASKME_MD ||--o{ PLAN_REVIEW_S5 : governs_interactive_questions
    ASKME_MD ||--o{ PLAN_REVIEW_LONG_S3 : governs_interactive_questions
    ASKME_MD ||--o{ SPEC_WORKFLOW : governs_interview_and_confirmations
    ASKME_MD ||--o{ ADVISE_WORKFLOW : governs_picker_and_edit_consent
    ASKME_MD ||--o{ RELEASE_REVIEW_PROTOCOL : governs_intent_and_preflight_prompts
    ASKME_MD ||--o{ RELEASE_REVIEW_IMPL : governs_intent_questions
    ASKME_MD ||--o{ RELEASE_REVIEW_EXEC : governs_release_confirmations
```

## Proposed changes (ordered, validatable)

1. `.aw/system/workflows/spec-review/spec-review.md` (`E-01`): add `../askme/askme.md` to the shared-authority table and replace Step 3.2's batching and duplicate six-part composition text.
2. `.aw/system/workflows/plan-review/steps/s5-questions.md` and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (`E-02`): replace `"one to three"` batching and the duplicate 1-6 list with `../../askme/askme.md` and `../askme/askme.md` references in parity.
3. `.aw/system/workflows/spec/spec.md` and `.aw/system/workflows/advise/advise.md` (`E-03`): replace batching and duplicate P12 composition text with `../askme/askme.md` references while preserving workflow-specific drafting, coaching, and consent rules.
4. `.aw/system/workflows/release-review/00-run-protocol.md`, `07-implementation.md`, and `09-release-execution.md` (`E-04`): route missing-intent questions, pre-flight gate prompts, and release confirmations through `../askme/askme.md` (one decision at a time) while keeping release-review ownership and non-interactive fallbacks.
5. Verify installed workflow contracts, zero dangling references, bare `python3 -m pytest`, and `aw sanitize --agent` (`E-05`).

## Deferred / out of scope (with reason)

- Routing discovery, assessment, migration, and next-action workflows (`getting-started`, `assess`, `assess-all`, `assess/lenses/*`, `migrate`, `whatnext`): owned by sibling child plan `65roj-yiy41` (Order 03).
  - Carrier: 65roj-yiy41
- Routing guided wizard/producer workflows (`setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, `handoff`) and adding dedicated installed-workflow routing assertions to `tests/test_plan_review_step_files.py`: owned by child plan `25cix-suh33` (Order 04).
  - Carrier: 25cix-suh33
- Live multi-host conversation trials exercising the updated instructions and workflows: owned by attended child plan `41jud-vog96` (Order 05).
  - Carrier: 41jud-vog96

## Scope check

- Over-scope: none. Only the eight core review, spec, advise, and release-review workflow documents are edited.
- Under-scope: none for Order 02. Remaining workflows are split into `65roj-yiy41` (Order 03) and `25cix-suh33` (Order 04) to keep each child plan focused and within followability guidance (`<= 8` work Scope-Paths).

## Required tests / validation

- `tests/test_plan_review_step_files.py`: verifies installed `plan-review` step files and `askme.md` contracts after installation into a temporary repository.
- `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references`: verifies zero dangling doc references across installed files in both `"aw"` and `"legacy"` layouts.
- Bare `python3 -m pytest` and `aw sanitize --agent`: verify zero regressions and zero local-leak findings.
- Dedicated installed-routing assertions verifying that every routed workflow references `askme.md` and drops conflicting batching text are added in Order 04 (`25cix-suh33`) once Orders 02, 03, and 04 all land.

## Spec / documentation sync

N/A for specifications: these edits align workflow instruction bodies with `.aw/system/workflows/askme/askme.md` and preserve every spec-governed transition, review-record, and approval gate rule (specifications `52put-kuc22`, `76hik-sih74`, `45xew-rij49`, `34var-nim29`, `95cah-bic45`). No user-facing README or CLI flag changes.

## Open questions

None. All target workflow files, relative paths, conflicting passages, and workflow-specific ownership rules to preserve were verified directly against the repository in Step 0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `git diff -- .aw/system/workflows/spec-review/spec-review.md` showing the new shared-table row and updated `### 3.2 Ask interactively` routing through `../askme/askme.md`, plus pasted `rg -n "one to three" .aw/system/workflows/spec-review/spec-review.md` returning no matches.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` confirming parity between both files, valid relative paths (`../../askme/askme.md` and `../askme/askme.md`), retained Section 3.1/3.3 and escalation rules, and pasted `rg -n "one to three" .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` returning no matches.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `git diff -- .aw/system/workflows/spec/spec.md .aw/system/workflows/advise/advise.md` showing `../askme/askme.md` references replacing `"ask in small batches"`, `"batch a few"`, and duplicate P12 question-set summaries, while preserving spec-drafting and advise per-change consent rules.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `git diff -- .aw/system/workflows/release-review/00-run-protocol.md .aw/system/workflows/release-review/07-implementation.md .aw/system/workflows/release-review/09-release-execution.md` showing `../askme/askme.md` routing for missing-intent questions (one at a time), Section 1 pre-flight gate, and Section 9 separate default-NO confirmations, with non-interactive fallbacks and verdict-free framing preserved.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest tests/test_plan_review_step_files.py -v`, pasted output of `python3 -m pytest -o addopts="" tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references -v`, pasted summary line of bare `python3 -m pytest`, and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/57vef-dug56.jsonl`) and after child `11tum-xoy32` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/57vef-dug56.jsonl`): `.aw/system/workflows/spec-review/spec-review.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, `.aw/system/workflows/spec/spec.md`, `.aw/system/workflows/advise/advise.md`, `.aw/system/workflows/release-review/00-run-protocol.md`, `.aw/system/workflows/release-review/07-implementation.md`, `.aw/system/workflows/release-review/09-release-execution.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual diffs and test outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 57vef-dug56 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 57vef-dug56 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

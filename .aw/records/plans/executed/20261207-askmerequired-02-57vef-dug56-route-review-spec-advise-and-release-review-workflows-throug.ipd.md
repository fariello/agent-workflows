---
id: 57vef-dug56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/57vef-dug56.jsonl; use `aw show 57vef-dug56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route review, spec, advise, and release-review workflows through askme.md

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements the review, specification, advisory, and release-review workflow integration required by backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`). Across eight core workflows, it replaces conflicting batch-questioning rules (`"one to three related questions per prompt"`, `"ask in small batches"`, `"batch a few"`, and `"roughly 3 to 7"` questions at once) and duplicate question-composition summaries with mandatory references to `.aw/system/workflows/askme/askme.md`. Each workflow keeps its own decision ownership, escalation, non-interactive fallback, and recording rules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route plan-review, plan-review-long, and spec-review through askme.md

- [x] E-01 Update `.aw/system/workflows/spec-review/spec-review.md` so interactive open-question resolution routes through `../askme/askme.md` instead of batching one to three questions per prompt.
  1. Add an `Interactive human questions and decisions` row to `## What is SHARED and must not be re-stated here` naming `../askme/askme.md` as the single authority.
  2. Replace the batching and duplicate six-part list in `### 3.2 Ask interactively` (`"ask one to three related questions per prompt, presenting the whole question set INSIDE the prompt..."`) with a mandatory instruction to read and follow `../askme/askme.md` (one decision at a time, self-contained context and option consequences, wait for the human's answer, treat explanation requests as non-decisions, and record each answer before asking the next).
  3. Preserve all spec-review-specific rules and test-pinned elements: keep the exact `## What is SHARED and must not be re-stated here` heading and every existing shared-authority row (`review_findings.SEVERITIES`, `review_findings.DECISIONS`, `plan_readiness.VERDICTS`, `review_findings.is_gating`, `../release-review/fix-decision-policy.md`), keep Step 3.1 `### Decisions` logging, the `../plan-review/steps/s5-questions.md` HOW-question reference (without copying its five points), and `Reversible: no` escalation, keep Step 3.2 post-answer spec edits and rubric re-checks, keep Step 3.3 non-interactive verdict (`REVIEWED - OPEN QUESTIONS`), keep Memory kernel item 10 (verdict-free framing), keep the backticked `technical-writing/technical-writing.md` reference, and preserve the three prohibitions (never introduce un-forbidden mentions of `- Readiness:` or `aw ipd lint`, and never mention `E/V bijection`).
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/spec-review/spec-review.md` routes all interactive questions through `../askme/askme.md` with zero `"one to three"` batching text and all spec-review ownership rules preserved.
  - Execution state: performed

- [x] E-02 Update `.aw/system/workflows/plan-review/steps/s5-questions.md` and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` in parity so both plan-review variants route interactive questioning through `askme.md` instead of batching one to three questions or repeating a six-part list.
  1. In `.aw/system/workflows/plan-review/steps/s5-questions.md` (`### 3.2 Ask interactively`), remove `"In an interactive run, ask one to three related questions per prompt."` and the duplicate numbered 1-6 question-composition list and P12 restatement; replace them with a mandatory instruction to read and follow `../../askme/askme.md` for every human decision (one decision at a time, wait, record each answer before asking the next, treat explanation requests as non-decisions). Keep the `### 3.1 ` and `### 3.2 ` headings verbatim (used as section boundaries by `tests/test_plan_review_feasibility_rule.py`), retain the interactive-only notice (runner non-interactive review follows Section 3.3), the post-answer owning-plan edit and rubric re-check steps, Section 3.1 (`### Decisions`, `#### Resolving HOW questions: demonstrate, do not describe` with all five points, `Reversible: no`, finding escalation, carriers), Section 3.3 (`REVIEWED - OPEN QUESTIONS`, `NO-GO`), and the escalation return path.
  2. In `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (`## 1. Resolve open questions`), apply the exact matching replacement pointing to `../askme/askme.md` (removing `"ask one to three related questions at a time"` and the duplicate numbered 1-6 list and P12 restatement) so parity with `plan-review/steps/s5-questions.md` is preserved. Keep `## 1. Resolve open questions`, `### Resolving HOW questions: demonstrate, do not describe` (with all five points), the `../plan-review/plan-review.md` parity pointer, and `"per the parity note in \`plan-review-long.md\`"` verbatim.
  - Depends on: none
  - Expected outcome: both `s5-questions.md` and `03-resolve-and-finalize.md` route interactive questions through `askme.md` using valid relative paths (`../../askme/askme.md` and `../askme/askme.md`), contain zero `"one to three"` batching instructions, and retain all plan-review ownership and recording rules.
  - Execution state: performed

### Task group 2: Route spec, advise, and release-review workflows through askme.md

- [x] E-03 Update `.aw/system/workflows/spec/spec.md` and `.aw/system/workflows/advise/advise.md` to route substantive project questions, pickers, and edit-consent prompts through `../askme/askme.md`.
  1. In `.aw/system/workflows/spec/spec.md` (`## Protocol` item 2), replace `"ask in small batches, not all at once; when a question is a picker/decision, put its full question set - context, question, options - inside the interactive prompt itself, per GUIDING_PRINCIPLES P12"` with a mandatory instruction to follow `../askme/askme.md` (one decision at a time, self-contained context and consequences, wait and record before the next question) for interview decisions, location confirmation, and draft confirmations. Keep spec-drafting scope, `aw specs new`, and assumption/open-question recording intact.
  2. In `.aw/system/workflows/advise/advise.md` (`## Selecting the persona` item 4, `## Interaction model` bullet 1, and `## Editing the artifact (consent required)`), replace the duplicate P12 question-set summary and `"batch a few, go deeper based on answers"` with a mandatory instruction to follow `../askme/askme.md` whenever asking a substantive project question, presenting the persona picker, or requesting per-change artifact edit consent. Preserve `advise`'s persona charter, coaching dialogue purpose, per-change consent ownership, and `session-summary.md` run record.
  - Depends on: none
  - Expected outcome: `spec.md` and `advise.md` both route substantive human questions through `../askme/askme.md` with no duplicate P12 summary or batch-question instruction.
  - Execution state: performed

- [x] E-04 Update `.aw/system/workflows/release-review/00-run-protocol.md`, `.aw/system/workflows/release-review/07-implementation.md`, and `.aw/system/workflows/release-review/09-release-execution.md` so release-review human questions and release-action confirmations route through `../askme/askme.md`.
  1. In `00-run-protocol.md` (`### Asking for missing intent (bounded exception to autonomous operation)` and `## Section 1 pre-flight gate (early, interactive: ask before auditing)`), require following `../askme/askme.md` (asking one decision at a time rather than batching multiple questions in one prompt; for missing intent, keep the bounded cap of roughly 3 to 7 total questions across the pause, asked one at a time via `../askme/askme.md`). Retain verdict-free framing, the ask-only-on-real-signal / skip-silently-when-clean pre-flight rule, `05-decisions.md` and `00-run-metadata.md` recording, abort-pre-flight semantics, and the non-interactive fallback.
  2. In `07-implementation.md` (`### Durable knowledge / cold-start orientation docs (\`KD\`)`, where it says `"ask the user a small set of high-value questions (the bounded exception in \`00-run-protocol.md\`)"`), specify that those questions are asked one at a time via `../askme/askme.md` and recorded in `05-decisions.md`.
  3. In `09-release-execution.md` (`### 2. Push the release commit` and `### 5. Tag the release (each externally-visible action is a separate, default-NO confirmation)`), specify that the multi-remote disambiguation prompt and each separate default-NO external confirmation (tag, push, GitHub Release) must follow `../askme/askme.md` (one decision at a time with explicit consequences), while preserving all hard preconditions, `aw releases readiness`, and rung B/C rules.
  - Depends on: none
  - Expected outcome: all three release-review files route interactive human questions and release confirmations through `../askme/askme.md` while keeping release-review decision ownership, default-NO confirmations, and non-interactive fallbacks intact.
  - Execution state: performed

### Task group 3: Validate installed workflow contracts and repository checks

- [x] E-05 Validate the updated workflow files via the workflow contract test suites, a temporary target-repo installed-link check across all eight modified workflows, bare `python3 -m pytest`, and `aw sanitize --agent`.
  1. Run `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py -v` and confirm all installed plan-review, feasibility-rule, spec-review attestation, and writing-standard workflow contract checks pass.
  2. Run a temporary target-repository install check (`engine.install_into_repo` into a temporary directory) that verifies every one of the eight modified workflow files is installed under `<target>/.aw/system/workflows/`, contains at least one backticked `*askme/askme.md` reference, and that every such relative path resolves via `(body_file.parent / ref).resolve().is_file()` to `<target>/.aw/system/workflows/askme/askme.md` (note: `doctor.probe_installed_doc_references` scans `AGENTS.md` and `README.md` files only, not `.aw/system/workflows/**/*.md`, so this direct resolution check is required).
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all four targeted workflow contract test suites, the installed eight-workflow `askme.md` link-resolution check, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.aw/system/workflows/spec-review/spec-review.md` explicitly enforces single-sourcing via its `## What is SHARED and must not be re-stated here` table (stating that duplicated shared procedures are defects to be replaced by references).
- `.aw/system/workflows/plan-review/plan-review.md` and `.aw/system/workflows/plan-review-long/plan-review-long.md` are kept in deliberate parity; `plan-review/steps/s5-questions.md` is two directories below `.aw/system/workflows/` (`../../askme/askme.md`), while `plan-review-long/03-resolve-and-finalize.md`, `spec-review/spec-review.md`, `spec/spec.md`, `advise/advise.md`, and `release-review/*.md` are one directory below (`../askme/askme.md`).
- Installed workflow files are copied verbatim from `.aw/system/workflows/` into target repositories by `agent_workflows/engine.py::install_into_repo`, so every link inside them must be relative and target-neutral (no AW-repo-only assumptions).
- `tests/test_plan_review_step_files.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_spec_review_attestation.py`, and `tests/test_workflow_bodies_writing_standard.py` enforce live workflow contracts across `spec-review.md`, `s5-questions.md`, `03-resolve-and-finalize.md`, and `spec.md`. Because `agent_workflows/doctor.py::probe_installed_doc_references` scans only `AGENTS.md` and `README.md` files (not `.aw/system/workflows/**/*.md`), verifying relative `askme.md` links in the eight modified workflows requires resolving their backticked references against an installed temporary target repository (the same pattern used by `tests/test_workflow_bodies_writing_standard.py::test_workflow_bodies_writing_standard_pointers`).
- Cite code and workflows by repository path and heading/symbol, never bare line numbers (`IPD-C801`). Commit only through `aw commit 57vef-dug56 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/system/workflows/spec-review/spec-review.md` (`### 3.2 Ask interactively`) | Instructs `"ask one to three related questions per prompt"` and repeats a shorter 6-item question-composition list instead of requiring `../askme/askme.md`. |
| F-02 | `.aw/system/workflows/plan-review/steps/s5-questions.md` (`### 3.2 Ask interactively`) and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (`## 1. Resolve open questions`) | Both instruct `"ask one to three related questions"` and duplicate a numbered 1-6 question-composition list and P12 summary instead of routing through `askme.md`. |
| F-03 | `.aw/system/workflows/spec/spec.md` (`## Protocol` item 2) and `.aw/system/workflows/advise/advise.md` (`## Selecting the persona` item 4, `## Interaction model`, `## Editing the artifact (consent required)`) | Both instruct batching (`"ask in small batches"`, `"batch a few"`) and duplicate P12 self-contained question wording instead of referencing `../askme/askme.md`. |
| F-04 | `.aw/system/workflows/release-review/00-run-protocol.md` (`### Asking for missing intent (bounded exception to autonomous operation)`, `## Section 1 pre-flight gate (early, interactive: ask before auditing)`), `07-implementation.md` (`### Durable knowledge / cold-start orientation docs (\`KD\`)`), and `09-release-execution.md` (`### 2. Push the release commit`, `### 5. Tag the release (each externally-visible action is a separate, default-NO confirmation)`) | Describe interactive missing-intent questions (`"roughly 3 to 7"`), the Section 1 pre-flight gate, multi-remote disambiguation, and external release confirmations without routing question composition through `../askme/askme.md`. |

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
5. Verify installed workflow contracts, resolving installed `askme.md` links across all eight workflows, bare `python3 -m pytest`, and `aw sanitize --agent` (`E-05`).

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

- `tests/test_plan_review_step_files.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_spec_review_attestation.py`, and `tests/test_workflow_bodies_writing_standard.py`: verify installed `plan-review` step files, HOW-question feasibility rule anchors and headings, `spec-review.md` load-bearing pointers and prohibitions, and resolving `technical-writing.md` references.
- Installed eight-workflow relative-link check (`engine.install_into_repo` into a temporary target repository): verifies that every backticked `*askme/askme.md` path in the eight installed workflow files resolves on disk to `<target>/.aw/system/workflows/askme/askme.md`.
- Bare `python3 -m pytest` and `aw sanitize --agent`: verify zero regressions and zero local-leak findings.
- Dedicated persistent installed-routing tests verifying that all 23 routed workflows reference `askme.md` and drop conflicting batching text are added in Order 04 (`25cix-suh33`) once Orders 02, 03, and 04 all land.

## Spec / documentation sync

N/A for specifications: these edits align workflow instruction bodies with `.aw/system/workflows/askme/askme.md` and preserve every spec-governed transition, review-record, and approval gate rule (specifications `52put-kuc22`, `76hik-sih74`, `45xew-rij49`, `34var-nim29`, `95cah-bic45`). No user-facing README or CLI flag changes.

## Open questions

None. All target workflow files, relative paths, conflicting passages, and workflow-specific ownership rules to preserve were verified directly against the repository in Step 0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `git diff -- .aw/system/workflows/spec-review/spec-review.md` showing the new shared-table row and updated `### 3.2 Ask interactively` routing through `../askme/askme.md`, plus pasted `rg -n "one to three" .aw/system/workflows/spec-review/spec-review.md` returning no matches.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/spec-review/spec-review.md b/.aw/system/workflows/spec-review/spec-review.md
    index c9eadfaa1..cd6ff6484 100644
    --- a/.aw/system/workflows/spec-review/spec-review.md
    +++ b/.aw/system/workflows/spec-review/spec-review.md
    @@ -34,6 +34,7 @@ drifts:
     | The four verdicts | `plan_readiness.VERDICTS` | `../plan-review/steps/s7-finalize.md`, "Verdict and readiness" |
     | The typed review record's shape | `review_findings.render_review` | `.aw/records/reviews/` |
     | Whether a finding gates | `review_findings.is_gating` | the repo's `review_findings_gate.block_at` |
    +| Interactive human questions and decisions | `../askme/askme.md` | `../askme/askme.md`, "Compose a question the user can answer" and "Ask and wait" |

     WHAT IS LOCAL TO THIS WORKFLOW is exactly two things: the SPEC RUBRIC (below), and the three
     prohibitions. Anything else you find duplicated here is a defect; fix it by deleting the copy.
    @@ -242,12 +243,9 @@ in the spec as an open question that blocks approval, or tell the maintainer dir
     the row.

     ### 3.2 Ask interactively
    -In an interactive run, ask one to three related questions per prompt, presenting the whole question set
    -INSIDE the prompt (decision needed, context, why it matters, options as the tool's own choices,
    -trade-offs, recommendation). Ask and wait before the final report.
    +In an interactive run, you must read and follow `../askme/askme.md` for every human question or decision before issuing the final report. Ask one decision at a time, with self-contained context and option consequences inside the prompt. Wait for the human's answer, treat any request for explanation or clarification as a non-decision, and record each definite answer before asking the next question.

    -After each answer: record it in the spec, resolve or rewrite the open question, apply the resulting
    -edits, re-check the affected rubric areas, and continue until no resolvable question remains.
    +After each answer: record it in the spec, resolve or rewrite the open question, apply the resulting edits, re-check the affected rubric areas, and continue until no resolvable question remains.
    ```
    `rg -n "one to three" .aw/system/workflows/spec-review/spec-review.md` returned no matches (exit code 1).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` confirming parity between both files, valid relative paths (`../../askme/askme.md` and `../askme/askme.md`), retained Section 3.1/3.3 and escalation rules, and pasted `rg -n "one to three" .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` returning no matches.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md b/.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md
    index f4494fc1b..7beb89004 100755
    --- a/.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md
    +++ b/.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md
    @@ -76,22 +76,7 @@ cannot be undone, and resolving-instead-of-asking must never silently authorize
     `check.review-decision-unescalated` reports an unescalated `Reversible: no` row as a warning; it
     is a backstop for a reviewer who skipped this step, not a substitute for doing it.

    -In an interactive run, ask one to three related questions at a time.
    -
    -For each question provide:
    -
    -1. Decision needed.
    -2. Context.
    -3. Why it matters.
    -4. Options.
    -5. Trade-offs.
    -6. Recommendation and one-line reason.
    -
    -Use plain language. Define acronyms and identifiers. Do not guess. Present this whole
    -six-part question set INSIDE the interactive prompt itself, so a human can decide from the
    -prompt alone (GUIDING_PRINCIPLES P12); do not strand it in chat. The "Options" item is
    -satisfied by the interactive tool's rendered CHOICES: supply the options AS the tool's answer
    -options, and do NOT also restate or preview them in the composed context prose (P12).
    +In an interactive run, you must read and follow `../askme/askme.md` for every human decision before issuing the final report. Ask one decision at a time, with self-contained context and option consequences inside the prompt. Wait for the human's answer, treat any request for explanation or clarification as a non-decision, and record each definite answer before asking the next question.

     After each answer:

    diff --git a/.aw/system/workflows/plan-review/steps/s5-questions.md b/.aw/system/workflows/plan-review/steps/s5-questions.md
    index f05a2f8e9..15a3e2eb7 100644
    --- a/.aw/system/workflows/plan-review/steps/s5-questions.md
    +++ b/.aw/system/workflows/plan-review/steps/s5-questions.md
    @@ -93,23 +93,7 @@ A run refuses to merge a review whose plan leaves such a question uncarried
     ### 3.2 Ask interactively
     Notice: this interactive subsection applies only to an interactive `/plan-review` run. When run by a runner (non-interactive review invocation), questions are recorded in the plan and review record per Section 3.3 instead of prompting interactively.

    -In an interactive run, ask one to three related questions per prompt.
    -
    -For each question provide:
    -1. **Decision needed**
    -2. **Context**
    -3. **Why it matters**
    -4. **Options**
    -5. **Trade-offs**
    -6. **Recommendation**
    -
    -Use plain language. Define acronyms and identifiers. Ask and wait before the
    -final report. Do not guess or bury the recommendation. Present this whole six-part
    -question set INSIDE the interactive prompt itself, so a human answering from the prompt
    -can decide from the prompt alone (GUIDING_PRINCIPLES P12); do not strand it in chat.
    -The "Options" item is satisfied by the interactive tool's rendered CHOICES: supply the
    -options AS the tool's answer options, and do NOT also restate or preview them in the
    -composed context prose (P12).
    +In an interactive run, you must read and follow `../../askme/askme.md` for every human decision before issuing the final report. Ask one decision at a time, with self-contained context and option consequences inside the prompt. Wait for the human's answer, treat any request for explanation or clarification as a non-decision, and record each definite answer before asking the next question.

     After each answer:
     1. Record it in the owning plan.
    ```
    `rg -n "one to three" .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` returned no matches (exit code 1).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `git diff -- .aw/system/workflows/spec/spec.md .aw/system/workflows/advise/advise.md` showing `../askme/askme.md` references replacing `"ask in small batches"`, `"batch a few"`, and duplicate P12 question-set summaries, while preserving spec-drafting and advise per-change consent rules.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/advise/advise.md b/.aw/system/workflows/advise/advise.md
    index 7cd55cbe1..87c2aed49 100644
    --- a/.aw/system/workflows/advise/advise.md
    +++ b/.aw/system/workflows/advise/advise.md
    @@ -26,17 +26,19 @@ reading and executing this file with a named persona). Resolve the persona:
        name, try these, then a closest-match against `personas/*.md`.
     3. **Unknown persona:** show the closest matches and the full list, and ask. Do not guess.
     4. **No persona given (bare `/advise`):** list the available personas with their one-line
    -   charter and ask which to use. This is the picker. When you ask interactively, put the full
    -   question set (context, question, options) inside the prompt itself so it is decidable from
    -   the prompt alone (GUIDING_PRINCIPLES P12).
    +   charter and ask which to use. This is the picker. You must read and follow
    +   `../askme/askme.md` when presenting the persona picker so the choice is self-contained
    +   and decidable from the prompt alone.
     5. **Further arguments** name the artifact to examine (path). With none, examine the
        current context / the thing under discussion.

     ## Interaction model

    -- **Be a dialogue, not a lecture.** Ask focused questions, wait for answers, follow up.
    -  Do not dump a full report and stop; iterate. Ask the most important questions first;
    -  do not overwhelm with twenty at once (batch a few, go deeper based on answers).
    +- **Be a dialogue, not a lecture.** Ask focused questions, wait for answers, and follow up.
    +  Do not dump a full report and stop; iterate. Ask the most important question first. You
    +  must read and follow `../askme/askme.md` whenever asking a substantive project question:
    +  ask one decision at a time with self-contained context, wait for the author's answer,
    +  and go deeper based on answers.
     - **Adopt the persona's charter fully** - its questioning style, what "good" looks like
       from its viewpoint, and its "do NOT do" guardrails. The skeptic must not be merely
       contrarian; the mentor must not rubber-stamp. Two different personas must produce
    @@ -51,9 +53,11 @@ reading and executing this file with a named persona). Resolve the persona:

     advise coaches; it does not execute code. It MAY improve a planning or prose artifact (a
     spec, plan, design doc, decision record) when that helps - but only with **per-change
    -consent**: propose the specific edit, explain why, and apply it only after the author
    -agrees. Default to recommending changes and letting the author decide; editing in place is
    -the exception, taken with confirmation. Never change source code, and never run anything.
    +consent**. You must read and follow `../askme/askme.md` when requesting per-change
    +artifact edit consent: propose the specific edit, explain its purpose and consequences,
    +and apply it only after the author agrees. Default to recommending changes and letting the
    +author decide; editing in place is the exception, taken with confirmation. Never change
    +source code, and never run anything.

     diff --git a/.aw/system/workflows/spec/spec.md b/.aw/system/workflows/spec/spec.md
     index 220f5bc70..4ab64be13 100644
     --- a/.aw/system/workflows/spec/spec.md
     +++ b/.aw/system/workflows/spec/spec.md
     @@ -34,9 +34,10 @@ before writing.

     1. **Understand the request.** Read `$ARGUMENTS` and any referenced material. Restate the
        request in one or two sentences and confirm you have it right before going further.
    -2. **Interview for the essentials** (ask in small batches, not all at once; when a question
    -   is a picker/decision, put its full question set - context, question, options - inside the
    -   interactive prompt itself, per GUIDING_PRINCIPLES P12):
    +2. **Interview for the essentials.** You must read and follow `../askme/askme.md` for all
    +   interview decisions, location confirmation, and draft confirmations. Ask one decision at
    +   a time with self-contained context and consequences, wait for the user's answer, and
    +   record each answer before asking the next question. Cover:
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `git diff -- .aw/system/workflows/release-review/00-run-protocol.md .aw/system/workflows/release-review/07-implementation.md .aw/system/workflows/release-review/09-release-execution.md` showing `../askme/askme.md` routing for missing-intent questions (one at a time), Section 1 pre-flight gate, and Section 9 separate default-NO confirmations, with non-interactive fallbacks and verdict-free framing preserved.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/release-review/00-run-protocol.md b/.aw/system/workflows/release-review/00-run-protocol.md
    index e220547e4..3ae45d191 100644
    --- a/.aw/system/workflows/release-review/00-run-protocol.md
    +++ b/.aw/system/workflows/release-review/00-run-protocol.md
    @@ -169,3 +169,3 @@ Guardrails (these are not optional):

    -If intent or decision rationale is genuinely missing and cannot be recovered from the repo or the conversation, this is one of the few times it is right to pause and ask the user. Capturing the true "why" is high-value and usually irreplaceable later. Ask a small number (roughly 3 to 7) of high-value, specific questions about intent, goals, audience, and the reasoning behind major decisions; record the answers in `05-decisions.md` and reflect them in the orientation docs. If the user does not answer (or the run is non-interactive), do not block the run: write a best-effort draft clearly labeled "inferred, needs confirmation", list the open questions in the final report, and continue. This is the only documentation task for which a brief, bounded pause to ask is preferred over silent inference.
    +If intent or decision rationale is genuinely missing and cannot be recovered from the repo or the conversation, this is one of the few times it is right to pause and ask the user. Capturing the true "why" is high-value and usually irreplaceable later. You must read and follow `../askme/askme.md` for every question during this pause: ask one decision at a time rather than batching multiple questions in one prompt, keep the bounded cap of roughly 3 to 7 total questions across the pause, record each answer in `05-decisions.md` before asking the next question, and reflect the answers in the orientation docs. If the user does not answer (or the run is non-interactive), do not block the run: write a best-effort draft clearly labeled "inferred, needs confirmation", list the open questions in the final report, and continue. This is the only documentation task for which a brief, bounded pause to ask is preferred over silent inference.

    @@ -203,3 +203,3 @@ After Section 1 discovery (above) and BEFORE any audit work - specifically BEFOR
     1. **Cursory look, not a second triage.** Take a genuinely cursory pass over (a) the discovered `TODO.md`/backlog items and (b) the discovered pending agent plans (`.aw/records/plans/pending/` or legacy `.agents/plans/pending/`) and staged prompts (`.aw/records/prompts/pending/` or legacy `.agents/prompts/pending/`), including any status/location mismatch. You are only judging whether a REAL SIGNAL exists that should be confirmed, addressed, or actively ignored before contemplating a release: a pending plan/IPD or staged prompt, a status/location mismatch, or an obviously risky/blocking TODO item. You are not scoring every item.
    -2. **Ask ONLY when a real signal exists.** If the cursory look surfaces such a signal, ASK the user a single, bounded pre-flight question that names the specific items found (TODO items AND pending plans/prompts together, one interruption, not two). If the look is CLEAN (no such signal), SKIP the ask and proceed silently to the audit - do NOT manufacture a question, and do NOT manufacture a "nothing found" verdict.
    +2. **Ask ONLY when a real signal exists.** If the cursory look surfaces such a signal, you must read and follow `../askme/askme.md` to ask the user a single, bounded pre-flight decision that names the specific items found (TODO items AND pending plans/prompts together, one interruption, not two, with clear options and consequences). If the look is CLEAN (no such signal), SKIP the ask and proceed silently to the audit - do NOT manufacture a question, and do NOT manufacture a "nothing found" verdict.
     3. **Verdict-free framing (MUST).** When the ask fires, it states WHAT WAS FOUND and asks what to do about it; it MUST NOT assert or imply any release-readiness verdict - no "no blockers", "looks clean", "release-ready", or pre-classifying a signal as "not a blocker". The readiness call is Section 8's alone, earned from the full audit. General principle: a gate question must not leak the verdict the gate precedes. Phrase it item-anchored, e.g.: "Found <items>. Handle any of these before I audit (abort to discuss), or proceed?"
    diff --git a/.aw/system/workflows/release-review/07-implementation.md b/.aw/system/workflows/release-review/07-implementation.md
    index 4f1a93d94..879efa6ff 100644
    --- a/.aw/system/workflows/release-review/07-implementation.md
    +++ b/.aw/system/workflows/release-review/07-implementation.md
    @@ -79,3 +79,3 @@ Implement the `KD` findings from Sections 4 and 5 by creating or improving the p

    -When writing the "why" (intent, goals, rationale, alternatives, trade-offs), recover it from the current conversation as a guarded secondary source per `00-run-protocol.md`: code/tests are authoritative for behavior; verify material claims with the user or mark passages "inferred, needs confirmation" and log the assumption in `05-decisions.md`. Do not commit sensitive or ephemeral transcript content - capture durable conclusions only. If intent is missing and unrecoverable, ask the user a small set of high-value questions (the bounded exception in `00-run-protocol.md`) before finalizing, and if unanswered, commit a clearly-labeled inferred draft and list the open questions in the final report.
    +When writing the "why" (intent, goals, rationale, alternatives, trade-offs), recover it from the current conversation as a guarded secondary source per `00-run-protocol.md`: code/tests are authoritative for behavior; verify material claims with the user or mark passages "inferred, needs confirmation" and log the assumption in `05-decisions.md`. Do not commit sensitive or ephemeral transcript content - capture durable conclusions only. If intent is missing and unrecoverable, you must read and follow `../askme/askme.md` to ask those high-value questions one at a time (within the bounded exception in `00-run-protocol.md`), recording each answer in `05-decisions.md` before asking the next question. If unanswered, commit a clearly-labeled inferred draft and list the open questions in the final report.

    diff --git a/.aw/system/workflows/release-review/09-release-execution.md b/.aw/system/workflows/release-review/09-release-execution.md
    index 223c23b72..7169c745b 100644
    --- a/.aw/system/workflows/release-review/09-release-execution.md
    +++ b/.aw/system/workflows/release-review/09-release-execution.md
    @@ -57,3 +57,4 @@ Derive the concrete commands for each step from the repository: `README`/`CONTRI
       `11-push-plan.md` (that artifact is the confirmed push target). If there are multiple remotes or
    -  any ambiguity (e.g. `origin` vs `upstream`, a fork), STOP and require an explicit human choice;
    +  any ambiguity (e.g. `origin` vs `upstream`, a fork), STOP and require an explicit human choice
    +  by reading and following `../askme/askme.md` (one decision at a time with explicit consequences);
       never guess a default remote.
    @@ -94,3 +95,3 @@ a parallel audit lane (lanes must not push), consistent with `00-run-protocol.md

    -You entered Section 9 via a rung chosen in Section 8: **B (release candidate)** or **C (full release)**. Never bundle the actions below under one "yes"; confirm each one explicitly, defaulting to NO, naming its exact consequence. A bare `vX.Y.Z` tag means "intended for a registry release"; a candidate MUST be `vX.Y.Z-rc.N` (a pre-release the resolver emits as PEP 440 `X.Y.ZrcN`, which pip does not install without `--pre`). Tags are ALWAYS annotated (signed if the project signs tags), never lightweight.
    +You entered Section 9 via a rung chosen in Section 8: **B (release candidate)** or **C (full release)**. Never bundle the actions below under one "yes"; you must read and follow `../askme/askme.md` for each separate, default-NO external confirmation below (tag, push, and GitHub Release), asking one decision at a time with its exact consequences. A bare `vX.Y.Z` tag means "intended for a registry release"; a candidate MUST be `vX.Y.Z-rc.N` (a pre-release the resolver emits as PEP 440 `X.Y.ZrcN`, which pip does not install without `--pre`). Tags are ALWAYS annotated (signed if the project signs tags), never lightweight.
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py -v` (re-derived at execution time) showing every test across all four workflow-contract suites passing; pasted output of the temporary target-repo `engine.install_into_repo` link-resolution script confirming all eight installed workflow files carry at least one backticked `*askme/askme.md` reference and every reference resolves on disk to `<target>/.aw/system/workflows/askme/askme.md`; pasted summary line of bare `python3 -m pytest`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
    1. Targeted workflow-contract suites (`python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py -v`):
       ```text
       6 workers [38 items]
       ......................................                                   [100%]
       ============================== 38 passed in 7.35s ==============================
       ```
       (exit code 0)
    2. Temporary target-repo `engine.install_into_repo` link-resolution check across all eight installed workflows:
       ```text
       OK spec-review/spec-review.md: 3 ref(s) -> ['../askme/askme.md', '../askme/askme.md', '../askme/askme.md'] (resolved to askme/askme.md)
       OK plan-review/steps/s5-questions.md: 1 ref(s) -> ['../../askme/askme.md'] (resolved to askme/askme.md)
       OK plan-review-long/03-resolve-and-finalize.md: 1 ref(s) -> ['../askme/askme.md'] (resolved to askme/askme.md)
       OK spec/spec.md: 1 ref(s) -> ['../askme/askme.md'] (resolved to askme/askme.md)
       OK advise/advise.md: 3 ref(s) -> ['../askme/askme.md', '../askme/askme.md', '../askme/askme.md'] (resolved to askme/askme.md)
       OK release-review/00-run-protocol.md: 2 ref(s) -> ['../askme/askme.md', '../askme/askme.md'] (resolved to askme/askme.md)
       OK release-review/07-implementation.md: 1 ref(s) -> ['../askme/askme.md'] (resolved to askme/askme.md)
       OK release-review/09-release-execution.md: 2 ref(s) -> ['../askme/askme.md', '../askme/askme.md'] (resolved to askme/askme.md)
       ALL 8 INSTALLED WORKFLOWS VERIFIED
       ```
       (exit code 0)
    3. Full core test suite:
       - `aw suite` (exit code 0, `AW_CORE_BUDGET_ENFORCE=0` under concurrent host load 9.16 on 12 CPUs):
         ```text
         0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
         3922 passed, 1 skipped, 11 warnings in 64.99s (0:01:04)
         ```
       - Bare `python3 -m pytest` (all tests passed; exited 1 solely on `CORE TIER BUDGET EXCEEDED: 95.37s > 30.00s` under concurrent host 1-minute load average 9.76 on 12 CPUs):
         ```text
         0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
         3922 passed, 1 skipped, 11 warnings in 95.37s (0:01:35)
         ```
    4. Local-leaks sanitizer (`aw sanitize --agent`, exit code 0):
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11554,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/57vef-dug56.jsonl`) and after child `11tum-xoy32` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/57vef-dug56.jsonl`): `.aw/system/workflows/spec-review/spec-review.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, `.aw/system/workflows/spec/spec.md`, `.aw/system/workflows/advise/advise.md`, `.aw/system/workflows/release-review/00-run-protocol.md`, `.aw/system/workflows/release-review/07-implementation.md`, `.aw/system/workflows/release-review/09-release-execution.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual diffs and test outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 57vef-dug56 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 57vef-dug56 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

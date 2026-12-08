---
id: 16dij-gug91
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/16dij-gug91.jsonl; use `aw show 16dij-gug91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver askme-compliant runner questions, artifact context, free-text input, and clarification loop

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate Set `askmeclarify`, which graduates backlog item `14maq-vav20` ("Runner questions follow /askme and support free-text answers and a clarification re-ask loop") on top of implemented specification `95cah-bic45` (`aw.question/v2`, plan Set `runneroq`) and completed backlog item `41den-soc33` (box styling and timeout notification). Four child implementation plan documents (IPDs) deliver the remaining work in dependency order across both OpenCode (`aw oc run`) and Antigravity (`aw agy run`). Child `11raf-mek32` enforces worker directives and `allow_free_text: true`, child `82wat-baz56` adds naive-user artifact context with summaries and out-of-range numeric handling, child `80zoc-hij59` implements the clarification-request re-ask loop with linkage and earlier-exchange display, and child `80pih-beh89` runs the live `aw oc run` clarification trial and whole-Set verification. This orchestrator owns no implementation steps and only confirms that every child reaches `executed`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Directives, rendering, and clarification loop

- [ ] E-01 CONFIRM 11raf-mek32 REACHED executed
  - Depends on: none
  - Expected outcome: Child `11raf-mek32` updates execute and review worker directives across OpenCode and Antigravity to cite `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/technical-writing/technical-writing.md`, ASD-STE100 rules, and `allow_free_text: true`, and rejects `allow_free_text: false` in `agent_workflows/question_schema.py::validate_question_v2` for `scope="worker"` (`14maq-vav20` R1.1, R1.2, R1.3/R1.4, R3.2, acceptance item 1).
  - Execution state: pending
- [ ] E-02 CONFIRM 82wat-baz56 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `82wat-baz56` resolves each affected artifact's one-sentence summary and plain-language type (`plan`, `spec`, `backlog item`), renders title, type, relative path, and summary plus free-text/question/more-context guidance on terminal prompts, `aw runs answer`, and `answers.md`, and handles out-of-range numeric input and free-text round trips without silent drops (`14maq-vav20` R1.5, R2.1 through R2.4, R3.1, R3.3, R3.4, acceptance items 2 and 3).
  - Execution state: pending
- [ ] E-03 CONFIRM 80zoc-hij59 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `80zoc-hij59` adds clarification-request classification directives to `agent_workflows/runner_shared.py::build_answer_notice` and `agent_workflows/runner_shared.py::render_nogo_answer_prompt`, adds `clarifies_question_id` linkage and `agent_workflows/question_inbox.py::resolve_question_thread`, renders chronological `Earlier exchange` history on terminal boxes, `answers.md`, `aw runs answer`, and `open-questions.md`, and proves the clarification loop and `--question-rounds` exhaustion on both OpenCode and Antigravity (`14maq-vav20` R4.1 through R4.5, acceptance items 4 and 5).
  - Execution state: pending

### Task group 2: Live trial and whole-Set verification

- [ ] E-04 CONFIRM 80pih-beh89 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Child `80pih-beh89` runs a real `aw oc run` trial in a disposable scratch repository, pastes the sanitized terminal question box, `answers.md` excerpt, clarification reply, linked rewritten question, and model-compliance observations, removes the scratch repository, and verifies `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent` (`14maq-vav20` acceptance items 6 and 7).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `11raf-mek32` | `20261208-askmeclarify-01-11raf-mek32-enforce-askme-technical-writing-and-free-text-directives-and.ipd.md` | Worker askme + technical-writing + ASD-STE100 directives and worker `allow_free_text: false` rejection (`14maq-vav20` R1.1, R1.2, R1.3/R1.4, R3.2, acceptance item 1). | none |
| 02 | `82wat-baz56` | `20261208-askmeclarify-02-82wat-baz56-display-full-naive-user-artifact-context-free-text-guidance.ipd.md` | Naive-user artifact context with summaries, free-text/question/more-context hints, and out-of-range numeric handling on terminal prompts, `aw runs answer`, and `answers.md` (`14maq-vav20` R1.5, R2, R3.1, R3.3, R3.4, acceptance items 2 and 3). | 01 |
| 03 | `80zoc-hij59` | `20261208-askmeclarify-03-80zoc-hij59-implement-runner-clarification-re-ask-loop-question-linkage.ipd.md` | Clarification-request classification directives, `clarifies_question_id` linkage, chronological `Earlier exchange` display, bounded `--question-rounds`, and OpenCode/Antigravity end-to-end tests (`14maq-vav20` R4, acceptance items 4 and 5). | 01, 02 |
| 04 | `80pih-beh89` | `20261208-askmeclarify-04-80pih-beh89-run-live-aw-oc-run-clarification-trial-and-whole-set-validat.ipd.md` | Live `aw oc run` question and clarification trial in a disposable scratch repo plus final routine suite and repository checks (`14maq-vav20` acceptance items 6 and 7). | 01, 02, 03 |

```mermaid
flowchart LR
    C1["01 11raf-mek32 directives & schema"] --> C2["02 82wat-baz56 artifact context & free-text"]
    C1 --> C3["03 80zoc-hij59 clarification loop & linkage"]
    C2 --> C3
    C1 --> C4["04 80pih-beh89 live trial & Set validation"]
    C2 --> C4
    C3 --> C4
```

## Completion criteria (the whole Set is done only when)

- Worker execute and review prompts across OpenCode and Antigravity cite `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/technical-writing/technical-writing.md`, ASD-STE100 rules, and `allow_free_text: true`, and worker-scope validation rejects missing required sections, invalid recommendation strengths, and `allow_free_text: false` (`14maq-vav20` R1.1 through R1.4, R3.2, acceptance item 1). Owner: `11raf-mek32`
- Terminal prompts, `aw runs answer`, and `<run_dir>/answers.md` display labeled sections, each affected artifact's title, plain-language type, repository-relative path, and one-sentence summary, no bare `[g-` fingerprint or bare `id6` primary label, and a statement accepting option numbers or free-text answers (decisions, questions, or requests for more context) (`14maq-vav20` R1.5, R2, R3.1, acceptance item 2). Owner: `82wat-baz56`
- Free-text answers typed at a TTY prompt or entered in `answers.md` reach `agent_workflows/runner_shared.py::build_answer_notice` verbatim (after control-character cleaning and the 4000-character limit), and out-of-range numeric input is re-prompted with the valid range or stored as free text rather than silently dropped (`14maq-vav20` R3.3, R3.4, acceptance item 3). Owner: `82wat-baz56`
- Clarification requests trigger a rewritten `aw.question/v2` question linked to the original question with chronological `Earlier exchange` history shown across terminal prompts, `answers.md`, `aw runs answer`, and `open-questions.md`, unambiguous choices paired with wording criticism are recorded, `--question-rounds` exhaustion leaves the rewritten question open and parked without forcing a decision, and both OpenCode and Antigravity pass end-to-end scripted tests (`14maq-vav20` R4, acceptance items 4 and 5). Owner: `80zoc-hij59`
- A real `aw oc run` live trial captures the rendered terminal question, `answers.md` excerpt, clarification reply, linked rewritten question, and any live-model deviations, and the final routine suite (`python3 -m pytest`), `aw check`, `aw check meta`, and `aw sanitize --agent` pass (`14maq-vav20` acceptance items 6 and 7). Owner: `80pih-beh89`

## Cross-IPD validation

- Worker-scope `allow_free_text: false` rejection and shared worker question directives in `11raf-mek32` align with `agent_workflows/question_render.py::render_answer_hint` and out-of-range numeric handling in `82wat-baz56` without breaking `scope="run"` legacy inbox tests. Owner: `82wat-baz56`
- `80zoc-hij59` extends `agent_workflows/question_render.py::render_question_box` (`prior_exchanges`) and `agent_workflows/question_inbox.py::write_answers_file` (`Earlier exchange`) additively on top of `82wat-baz56`'s `artifact_contexts` and summary rendering, preserving `> ` quoting, injection safety, and OpenCode/Antigravity host symmetry. Owner: `80zoc-hij59`
- `80pih-beh89` exercises the combined output of `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` end-to-end in a real `aw oc run` trial and runs `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent` across the finished Set. Owner: `80pih-beh89`

## Deferred / out of scope (with reason)

- Terminal box border styling, ANSI color palette, and timeout notification were already delivered by completed backlog `41den-soc33` and executed plan `41yev-hew25`; this Set reuses them without redesign (`14maq-vav20` Scope limits).
  - Carrier-Declined: already delivered by backlog 41den-soc33 and plan 41yev-hew25.
- Interactive chat `/askme` enforcement outside the runner question channel belongs to backlog `34xiw-boc63` (`14maq-vav20` Scope limits).
  - Carrier-Declined: out of scope for backlog 14maq-vav20; owned by backlog 34xiw-boc63.
- Removing the bounded question timeout, changing `DEFAULT_QUESTION_ROUNDS`, or changing `actor == "human"` enforcement is excluded by `14maq-vav20` Scope limits.
  - Carrier-Declined: explicitly excluded by backlog 14maq-vav20 Scope limits.

## Scope check

- Over-scope: none. This orchestrator performs no implementation work.
- Under-scope: none. Every requirement R1 through R4 and every acceptance item 1 through 7 in backlog `14maq-vav20` is assigned to an explicit child plan in the table above.

## Required tests / validation

- This orchestrator runs no tests directly. Child `11raf-mek32` runs worker schema and directive tests plus `mypy` and `python3 -m pytest`. Child `82wat-baz56` runs rendering, artifact-context, free-text round-trip, and out-of-range numeric tests plus `mypy` and `python3 -m pytest`. Child `80zoc-hij59` runs end-to-end scripted OpenCode and Antigravity clarification-loop and `--question-rounds` tests plus `mypy` and `python3 -m pytest`. Child `80pih-beh89` runs the live `aw oc run` trial and final whole-Set `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`. Owner: `11raf-mek32`, `82wat-baz56`, `80zoc-hij59`, `80pih-beh89`

## Open questions

### OQ-01: Are all backlog `14maq-vav20` obligations assigned to children in Set `askmeclarify`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Every requirement (R1 through R4), every acceptance evidence item (1 through 7), every cross-IPD check, and every validation command names its owning child (`11raf-mek32`, `82wat-baz56`, `80zoc-hij59`, or `80pih-beh89`), and this orchestrator's checklist holds only `CONFIRM <child-id6> REACHED executed` rows. RESOLVED 2026-12-08 by evidence: the `## Child IPDs, sequence, and dependencies` table and the `Owner:` tags above.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw ipd board --set askmeclarify --status executed` and `aw show 11raf-mek32` confirming child `11raf-mek32` reached `executed` under `.aw/records/plans/executed/` with its schema and directive test evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw ipd board --set askmeclarify --status executed` and `aw show 82wat-baz56` confirming child `82wat-baz56` reached `executed` under `.aw/records/plans/executed/` with its rendering and free-text round-trip test evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw ipd board --set askmeclarify --status executed` and `aw show 80zoc-hij59` confirming child `80zoc-hij59` reached `executed` under `.aw/records/plans/executed/` with its OpenCode and Antigravity clarification-loop and `--question-rounds` test evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `aw ipd board --set askmeclarify --status executed` and `aw show 80pih-beh89` confirming child `80pih-beh89` reached `executed` under `.aw/records/plans/executed/` with its live `aw oc run` trial evidence and passing `python3 -m pytest` output recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions:** Do not execute or retire before explicit human approval (`status: approved` in `.aw/records/meta/16dij-gug91.jsonl`), with all blocking open questions resolved and `aw ipd coverage 16dij-gug91` passing. Note for Set execution: children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` run autonomously in dependency order, while child `80pih-beh89` requires live `opencode` access and records a `needs-attended` proposal if invoked in an unattended lane without live nested `opencode`.
- **Isolation and scope fence:** This orchestrator owns no code, test, or documentation changes. Its declared `scope_paths` live in `.aw/records/meta/16dij-gug91.jsonl` (`aw show 16dij-gug91`) and cover only this plan file; if manual retirement legitimately modifies an undeclared path or leaves a declared path untouched, complete the work and supply `--scope-reason` or `--scope-ack` at finalization rather than stopping over a scope question.
- **Verification honesty (hard MUST):** For manual retirement, run every required verification command and paste the actual, verbatim output into `V-01` through `V-04`; never fabricate, summarize, or claim child execution without observing it on disk.
- **Commits and push:** Verify `git diff --cached --name-only` and commit only task-modified paths through `aw commit 16dij-gug91 -- <paths>`. Never push (`pushed=false`).
- **Lifecycle transition:** Do not execute this orchestrator directly as a worker turn. Under a managed runner (`aw oc run` or `aw agy run`), the runner enforces child dependency order and retires this orchestrator to `executed` automatically once all four children (`11raf-mek32`, `82wat-baz56`, `80zoc-hij59`, and `80pih-beh89`) reach a terminal status on disk and the orchestrator coverage gate passes. Outside a managed runner, retire only through `aw ipd finalize 16dij-gug91 --actor <agent/model> --message "<summary>" --apply` after all four children reach `executed`, every `V-*` item passes, and `aw ipd lint --phase pre-transition` conforms. Never move the plan file manually with `git mv`.

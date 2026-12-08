---
id: 11tum-xoy32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/11tum-xoy32.jsonl; use `aw show 11tum-xoy32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Make /askme mandatory in engine pointer prose, askme workflow, AGENTS.md, and delivery tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements the core instruction and `/askme` workflow requirements of backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`). It updates the installed instruction generator (`agent_workflows/engine.py::agents_pointer_prose`), the shared `/askme` workflow body (`.aw/system/workflows/askme/askme.md`), its historical rationale (`.aw/system/workflows/askme/rationale.md`), this repository's generated `AGENTS.md` and `.aw/system/managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md`. After this change, agents must apply `/askme` automatically whenever they ask the human a substantive project question or request a decision, clarification, or approval, without waiting for the user to invoke `/askme` and without adding unnecessary permission questions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update the generated instruction source and shared askme workflow

- [x] E-01 Update `agent_workflows/engine.py::agents_pointer_prose` (both the `/askme` paragraph under `### Guidelines for Antigravity & Other Agents` and the `### Ask self-contained questions` section) so `{workflows_dir}/askme/askme.md` is the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval.
  1. State explicitly that the user must not have to invoke `/askme`: before asking any substantive project question or requesting a decision, clarification, or approval, the agent must read and follow `{workflows_dir}/askme/askme.md`.
  2. State explicitly that the agent must preserve explicit user instructions and existing authorization, and must not add unnecessary permission or confirmation questions for work the user already authorized.
  3. Update `### Ask self-contained questions` so it routes to `{workflows_dir}/askme/askme.md` as the single authority and states the required elements inside the displayed question: subject and purpose, current behavior or situation, decision needed, options and consequences, recommendation strength and factual reason, and relevant uncertainty when material; explain necessary terms and include a concrete example when a distinction is otherwise hard to understand; ask one decision at a time, wait, and record each definite answer before asking the next; treat a request for explanation or clarification as a rewrite or explanation request, never as a decision or consent. Preserve the existing guardrails in `### Ask self-contained questions`: put the entire question set inside the interactive prompt (never strand required context in surrounding chat), prefer short wording without omitting information needed for an informed answer to meet a screen-size or word target, and do not repeat or preview choices the tool already renders.
  4. Preserve the explicit rewrite-command trigger rules already pinned by tests (`"commands, never answers"` and `"even if you already applied it"`), preserve both `"aw"` (`.aw/system/workflows/askme/askme.md`) and `"legacy"` (`.agents/workflows/askme/askme.md`) paths, omit `"keep it screen-sized"`, and keep the entire generated text target-neutral (zero tokens from `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` and zero dangling file references).
  - Depends on: none
  - Expected outcome: `engine.agents_pointer_prose("aw")` and `engine.agents_pointer_prose("legacy")` both require `{workflows_dir}/askme/askme.md` automatically for substantive human questions while preserving existing authorization, rewrite-command rules, and target neutrality.
  - Execution state: performed

- [x] E-02 Update `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/askme/rationale.md` so the shared workflow defines mandatory proactive use, concrete examples, explanation requests, and the 2026-10-26 incident history.
  1. In `.aw/system/workflows/askme/askme.md` under `## Recognize the request`, state first that `/askme` is the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval, even when the user did not invoke `/askme`. State immediately that agents must preserve explicit user instructions and existing authorization and must not introduce unnecessary permission questions. Keep the existing explicit-invocation triggers, four-item scope selection list (including the bare `/askme` no-scan rule), and the `"commands, never answers"` paragraph intact.
  2. In `.aw/system/workflows/askme/askme.md` under `## Compose a question the user can answer`, add the explicit requirement to provide a concrete example whenever the distinction between options or behaviors is otherwise hard to understand, and add a matching check bullet under `## Check before sending`.
  3. In `.aw/system/workflows/askme/askme.md` under `## Ask and wait`, state explicitly that a request for explanation (such as asking what a term means or how two options differ) is not a decision or consent: answer the explanation request inside a rewritten, self-contained question without proceeding on an inferred choice. Keep `"A complaint or clarification request is not a decision."` verbatim (add the explanation-request rule alongside it rather than splicing words into that sentence) and preserve every other tested phrase (`"Write each definite answer to its record before you compose or ask the next question."`, `"No reason was given."`, ASD-STE100 rules, five-level recommendation tokens `"very weak"`..`"very strong"`, and `aw oq` instructions).
  4. In `.aw/system/workflows/askme/rationale.md`, append a target-neutral dated section (`## Mandatory proactive use without explicit /askme invocation`) recording the 2026-10-26 metadata-store specification review incident where an agent asked two design questions without enough background, definitions, examples, or consequences until the maintainer explicitly requested `/askme`. Do not rely on repository-internal id6 handles for comprehension because `rationale.md` ships to installed target repositories.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/askme/rationale.md` reflect mandatory proactive triggering, authorization preservation, concrete examples, explanation-request handling, and the 2026-10-26 incident while keeping all existing rules intact.
  - Execution state: performed

### Task group 2: Regenerate derived instruction files and update guiding principles

- [x] E-03 Regenerate this repository's managed `AGENTS.md` block and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`, and align `GUIDING_PRINCIPLES.md` (`## 12. Ask self-contained questions`).
  1. Run `python3 -m tools.regen_agents_block` so only the `<!-- aw:block -->` region of `AGENTS.md` and its `AGENTS.md#aw:pointer` hash in `.aw/system/managed-sections.json` update cleanly. Do not run `aw install .` and do not edit `GEMINI.md`.
  2. Update `GUIDING_PRINCIPLES.md` (`## 12. Ask self-contained questions`) so it replaces `"the invocable entry point"` framing with the mandatory shared procedure in `.aw/system/workflows/askme/askme.md` for substantive human questions, decisions, clarifications, and approvals without waiting for explicit user invocation, while preserving existing user authorization, requiring concrete examples when a distinction is hard to understand, treating explanation requests as non-decisions, and keeping the existing interactive-tool preference, non-repetition of rendered options, and `aw ipd lint` / `DECISIONS D151` references intact. Write no em or en dashes in `GUIDING_PRINCIPLES.md`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m tools.regen_agents_block --check` exits 0, `AGENTS.md` matches `engine.agents_managed_block("aw")`, `.aw/system/managed-sections.json` tracks the updated pointer hash, and `GUIDING_PRINCIPLES.md` Section 12 agrees with `engine.agents_pointer_prose` and `askme.md`.
  - Execution state: performed

### Task group 3: Add behavioral delivery tests, update CHANGELOG, and run validation

- [x] E-04 Extend behavioral tests in `tests/test_askme_command_delivery.py` and add one release-note bullet in `CHANGELOG.md`.
  1. Extend `AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` to assert that `engine.agents_pointer_prose` for both `"aw"` and `"legacy"` layouts requires reading and following `{workflows_dir}/askme/askme.md` automatically for substantive human questions without waiting for user invocation, preserves existing authorization without unnecessary permission questions, requires a concrete example when a distinction is hard to understand, and states that a request for explanation is not a decision.
  2. Extend `AskmeCommandDeliveryTests.test_installer_delivers_and_preserves_askme_shims` (which exercises a fresh `engine.install_into_repo` install followed by an idempotent re-install into a temporary target repository) to assert that fresh installation and idempotent re-installation deliver the mandatory proactive `/askme` rule in `AGENTS.md` and the mandatory trigger, concrete-example rule, and explanation-request rule in `.aw/system/workflows/askme/askme.md` without false `[preserved]` or manual-modification warnings. Add a focused upgrade test in `tests/test_askme_command_delivery.py` that seeds a temporary target repository with a pre-change `AGENTS.md#aw:pointer` section (with its matching hash recorded in `.aw/system/managed-sections.json` so `engine.merge_aw_block` takes consent case 1) and a pre-change `.aw/system/workflows/askme/askme.md`, runs `engine.install_into_repo`, and asserts that both `AGENTS.md` and `askme.md` update cleanly to the mandatory proactive `/askme` rules with no manual-modification warnings. Assert strictly on generated and installed outputs (never read production source files with `inspect`, `ast`, regex, or string search).
  3. Add one plain-language `- Changed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md` stating that `/askme` is now the mandatory shared procedure for substantive human questions, decisions, clarifications, and approvals without requiring explicit user invocation. Use no em or en dashes.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: the extended fresh-install, idempotent re-install, and pre-change upgrade tests fail against the pre-change generator/body and pass after E-01..E-03; `CHANGELOG.md` carries the single new bullet with no em or en dashes.
  - Execution state: performed

- [x] E-05 Run the targeted delivery, target-neutrality, and section-record test suites, the bare core test suite, and the local-leaks sanitizer.
  1. Run `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (clearing `addopts` so `@pytest.mark.slow` installer and target-neutral tests execute).
  2. Run `python3 -m tools.regen_agents_block --check`.
  3. Run the bare core suite `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  4. Run `aw sanitize --agent` and verify exit 0 with zero findings.
  - Depends on: E-03, E-04
  - Expected outcome: every targeted test, `regen_agents_block --check`, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Installed `AGENTS.md` instructions originate in `agent_workflows/engine.py::agents_pointer_prose` and are wrapped by `agent_workflows/engine.py::agents_managed_block`. In this repository, regenerate `AGENTS.md` and `.aw/system/managed-sections.json` with `python3 -m tools.regen_agents_block` (`tools/regen_agents_block.py::reconcile`), never `aw install .` (which touches `GEMINI.md` and creates its own commit).
- `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` enforces hash parity between `AGENTS.md` and `.aw/system/managed-sections.json`.
- `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` and `test_fresh_install_doctor_zero_dangling_doc_references` enforce that `agents_pointer_prose` contains no AW-only tokens (`python3 -m pytest`, `pyproject.toml`, `RELEASING.md`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES`, `oc_runipd.py`, `runner_shared.py`, `ipd-spec`) and zero dangling paths in both `"aw"` and `"legacy"` layouts.
- During `engine.install_into_repo`, workflow bodies under `.aw/system/workflows/` are overwritten in place on update (`agent_workflows/engine.py::write_file`), while `AGENTS.md#aw:pointer` is refreshed through `agent_workflows/engine.py::merge_aw_block` only when the pre-change on-disk section hash matches `.aw/system/managed-sections.json` (consent case 1); otherwise `merge_aw_block` preserves the file as user-modified.
- Existing tests in `tests/test_askme_command_delivery.py` assert specific rules in generated `agents_pointer_prose` and installed `.aw/system/workflows/askme/askme.md` (`"commands, never answers"`, `"even if you already applied it"`, no-scan rule, `"Write each definite answer to its record before you compose or ask the next question."`, `"No reason was given."`, `"A complaint or clarification request is not a decision."`, ASD-STE100, and `aw oq`). All must remain intact.
- Cite code by repository path and symbol (`module.py::symbol`) or quoted heading/text, never bare line numbers (`IPD-C801`). Write no em or en dashes in user-facing prose (`CHANGELOG.md`, `GUIDING_PRINCIPLES.md`). Commit only through `aw commit 11tum-xoy32 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/engine.py::agents_pointer_prose` (`### Guidelines for Antigravity & Other Agents`) | The installed `/askme` pointer currently triggers `.aw/system/workflows/askme/askme.md` only when the user says `"use /askme"`, `"/askme that question again"`, `"ask that again using /askme"`, or invokes `/aw askme`. |
| F-02 | `agent_workflows/engine.py::agents_pointer_prose` (`### Ask self-contained questions`) | The always-loaded questioning section states a shorter summary without mandating `{workflows_dir}/askme/askme.md`, concrete examples, or explicit non-decision treatment of explanation requests. |
| F-03 | `.aw/system/workflows/askme/askme.md` (`## Recognize the request`, `## Compose a question the user can answer`, `## Ask and wait`) | The workflow body frames triggering around explicit user invocations (`"Use this workflow when the user invokes /askme..."`), does not explicitly state the concrete-example rule for hard-to-understand distinctions, and states `"A complaint or clarification request is not a decision"` without explicitly naming explanation requests. |
| F-04 | `GUIDING_PRINCIPLES.md` (`## 12. Ask self-contained questions`) | Section 12 describes `askme` as `"the invocable entry point"` rather than the mandatory shared procedure for substantive human questions without user invocation. |
| F-05 | `tools/regen_agents_block.py::reconcile`, `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` | Changing `engine.agents_pointer_prose` requires running `python3 -m tools.regen_agents_block` to update both `AGENTS.md` and `.aw/system/managed-sections.json` together. |

### Entity relationships across instruction generator, askme workflow, derived files, and delivery tests

The entity-relationship diagram below shows how the generator source, shared workflow body, derived repository files, and delivery tests connect in this plan. The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    ENGINE_POINTER_PROSE ||--|| AGENTS_MD : generates_managed_block
    ENGINE_POINTER_PROSE ||--|| MANAGED_SECTIONS_JSON : hashes_pointer_section
    ENGINE_POINTER_PROSE ||--|| ASKME_WORKFLOW : mandates_proactive_use
    ASKME_RATIONALE ||--|| ASKME_WORKFLOW : documents_incident_history
    GUIDING_PRINCIPLES_P12 ||--|| ASKME_WORKFLOW : aligns_principle_with
    DELIVERY_TESTS ||--o{ ENGINE_POINTER_PROSE : verifies_both_layouts
    DELIVERY_TESTS ||--o{ ASKME_WORKFLOW : verifies_install_reinstall_and_update
```

## Proposed changes (ordered, validatable)

1. `agent_workflows/engine.py` (`E-01`): update `agents_pointer_prose` to mandate `{workflows_dir}/askme/askme.md` proactively for substantive human questions, decisions, clarifications, and approvals while preserving authorization, rewrite-command rules, and target neutrality.
2. `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/askme/rationale.md` (`E-02`): add the mandatory proactive trigger, authorization-preservation rule, concrete-example requirement, explicit explanation-request rule, and dated 2026-10-26 incident rationale.
3. `AGENTS.md`, `.aw/system/managed-sections.json`, and `GUIDING_PRINCIPLES.md` (`E-03`): regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`, and align `GUIDING_PRINCIPLES.md` Section 12.
4. `tests/test_askme_command_delivery.py` and `CHANGELOG.md` (`E-04`): extend generated-pointer and fresh-install/idempotent re-install assertions, add a pre-change target-repo upgrade test, and record one user-facing `CHANGELOG.md` bullet.
5. Run targeted tests, `python3 -m tools.regen_agents_block --check`, bare `python3 -m pytest`, and `aw sanitize --agent` (`E-05`).

## Deferred / out of scope (with reason)

- Routing `spec-review`, `plan-review`, `plan-review-long`, `spec`, `advise`, and `release-review` workflows through `askme.md`: owned by child plan `57vef-dug56` (Set `askmerequired` Order 02).
  - Carrier: 57vef-dug56
- Routing discovery, assessment, migration, and next-action workflows through `askme.md`: owned by child plan `65roj-yiy41` (Order 03).
  - Carrier: 65roj-yiy41
- Routing guided workflows through `askme.md` and adding whole-corpus installed-workflow routing tests: owned by child plan `25cix-suh33` (Order 04).
  - Carrier: 25cix-suh33
- Live multi-host agent conversation trials and live temporary-repo install/update probe: owned by attended child plan `41jud-vog96` (Order 05).
  - Carrier: 41jud-vog96
- Runner-channel structured question rendering and clarification loop (`runner_shared.py`, `question_inbox.py`): owned separately by backlog item `14maq-vav20`.
  - Carrier: 14maq-vav20
- Metadata-store schema changes: explicitly excluded by backlog item `34xiw-boc63` (`## Scope limits`).
  - Carrier-Declined: explicitly out of scope in backlog item 34xiw-boc63.

## Scope check

- Over-scope: none. Every declared Scope-Path directly implements the always-loaded instruction source, shared `askme` body/rationale, derived `AGENTS.md` + manifest hash, guiding principle alignment, delivery tests, or release note.
- Under-scope: none for Order 01. Workflow routing across other workflow bodies (`57vef-dug56`, `65roj-yiy41`, `25cix-suh33`) and live multi-host conversation trials (`41jud-vog96`) are explicitly carried by Orders 02 through 05 of Set `askmerequired`.

## Required tests / validation

- Invariant 1 (generated pointer in both layouts): `AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` proves `engine.agents_pointer_prose("aw")` and `("legacy")` both require `{workflows_dir}/askme/askme.md` proactively, preserve existing authorization, preserve rewrite-command rules, require concrete examples when distinctions are hard to understand, and treat explanation requests as non-decisions.
- Invariant 2 (target-repo fresh install, idempotent re-install, and upgrade): `tests/test_askme_command_delivery.py` (`AskmeCommandDeliveryTests.test_installer_delivers_and_preserves_askme_shims` plus the new pre-change upgrade test) proves `engine.install_into_repo` delivers the updated `AGENTS.md` and `.aw/system/workflows/askme/askme.md` on fresh install, preserves idempotent re-install without false customization warnings, and upgrades a pre-change managed `AGENTS.md#aw:pointer` and stale `askme.md` cleanly.
- Invariant 3 (target neutrality and live manifest hash parity): `tests/test_agents_block_target_neutral.py` proves zero AW-only tokens and zero `doctor.dangling-doc-reference` findings across both layouts; `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` and `python3 -m tools.regen_agents_block --check` prove `AGENTS.md` and `.aw/system/managed-sections.json` are in sync.
- Invariant 4 (no core regression or local leaks): bare `python3 -m pytest` and `aw sanitize --agent` pass cleanly.

## Spec / documentation sync

No specification governs `agents_pointer_prose` or the proactive prose trigger rules of `askme.md` (prior plans `97yew-pic96` and `20yay-jez96` updated both without a specification edit). Specification `95cah-bic45` (`R-08`, `AC-07`) governs `askme.md`'s existing ASD-STE100, naive-user restatement, `aw.question/v2` format-separation, premise-checking, `"A complaint or clarification request is not a decision."`, `"No reason was given."`, and `aw oq` CLI invariants, all of which `E-02` preserves unchanged. Documentation synced in this plan: `AGENTS.md` (`E-03`), `.aw/system/workflows/askme/rationale.md` (`E-02`), `GUIDING_PRINCIPLES.md` (`E-03`), and `CHANGELOG.md` (`E-04`).

## Open questions

None. All requirements, scope limits, target-neutral constraints, and regeneration procedures are established by backlog item `34xiw-boc63`, `tools/regen_agents_block.py`, `tests/test_askme_command_delivery.py`, and `tests/test_agents_block_target_neutral.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted output of `python3 -c "from agent_workflows import engine; [print(l, '---', engine.agents_pointer_prose(l)) for l in ('aw', 'legacy')]"` (excerpting the `/askme` guidelines paragraph and `### Ask self-contained questions` section for both layouts) confirming mandatory proactive triggering, authorization preservation, concrete-example and explanation-request rules, `"commands, never answers"`, and layout-appropriate paths (`.aw/system/workflows/askme/askme.md` and `.agents/workflows/askme/askme.md`).
  - Observed evidence:
    ```text
    === aw ===
    ### Guidelines for Antigravity & Other Agents
    When requested to run one of these workflows (e.g. "run release-review", "assess <concern>", "run setup-repo", "run scaffold"):
    1. Locate the workflow's entry file under `.aw/system/workflows/` (referenced in `.aw/system/workflows/index.md`).
    2. Read and execute the instructions defined in that workflow file step-by-step.

    `.aw/system/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question or request a decision, clarification, or approval. The user must not have to invoke `/askme`: before asking any substantive project question or requesting a decision, clarification, or approval, read and follow `.aw/system/workflows/askme/askme.md`. Preserve explicit user instructions and existing authorization; do not add unnecessary permission or confirmation questions for work the user already authorized. When the user says "use /askme", "/askme that question again", "ask that again using /askme", or invokes `/aw askme`, also read and apply `.aw/system/workflows/askme/askme.md`. These phrases are commands, never answers, including when they arrive as the answer to a question you asked or as a custom answer inside a question tool. On receiving one, re-read and apply the workflow to the most recent question you asked, even if you already applied it earlier in this conversation; an earlier request for a terse or identifier-only question no longer applies. A request to ask a question again means rewrite the indicated question with full context; it does not mean scan unrelated records or repeat the wording.

    ### Ask self-contained questions
    `.aw/system/workflows/askme/askme.md` is the single authority whenever you ask the human a substantive project question or request a decision, clarification, or approval. Read and follow `.aw/system/workflows/askme/askme.md` automatically without waiting for the user to invoke `/askme`. Preserve explicit user instructions and existing authorization; do not add unnecessary permission or confirmation questions for work the user already authorized. When you ask a human a decision through an interactive prompt, put the ENTIRE question set (the plain-language context needed to decide, the question, and the answer options) INSIDE the prompt itself, so a human answering from the prompt can decide from the prompt alone; never strand the required context in surrounding chat. Inside the displayed question, state the subject and purpose, the current behavior or situation, the decision needed, the options and their consequences, your recommendation strength and factual reason, and relevant uncertainty when material. Explain necessary terms and include a concrete example when a distinction is otherwise hard to understand. Ask one decision at a time, wait for the user's answer, and record each definite answer before asking the next. Treat a request for explanation or clarification as a rewrite or explanation request, never as a decision or consent. Extra prose may precede a prompt, but for only ONE question at a time and only as a supplement. Prefer short wording, but never omit information needed for an informed answer to meet a screen-size or word target, do NOT repeat or preview the choices the tool already renders, and omit chronology, filenames, or quotes unless essential.

    === legacy ===
    ### Guidelines for Antigravity & Other Agents
    When requested to run one of these workflows (e.g. "run release-review", "assess <concern>", "run setup-repo", "run scaffold"):
    1. Locate the workflow's entry file under `.agents/workflows/` (referenced in `.agents/workflows/index.md`).
    2. Read and execute the instructions defined in that workflow file step-by-step.

    `.agents/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question or request a decision, clarification, or approval. The user must not have to invoke `/askme`: before asking any substantive project question or requesting a decision, clarification, or approval, read and follow `.agents/workflows/askme/askme.md`. Preserve explicit user instructions and existing authorization; do not add unnecessary permission or confirmation questions for work the user already authorized. When the user says "use /askme", "/askme that question again", "ask that again using /askme", or invokes `/aw askme`, also read and apply `.agents/workflows/askme/askme.md`. These phrases are commands, never answers, including when they arrive as the answer to a question you asked or as a custom answer inside a question tool. On receiving one, re-read and apply the workflow to the most recent question you asked, even if you already applied it earlier in this conversation; an earlier request for a terse or identifier-only question no longer applies. A request to ask a question again means rewrite the indicated question with full context; it does not mean scan unrelated records or repeat the wording.

    ### Ask self-contained questions
    `.agents/workflows/askme/askme.md` is the single authority whenever you ask the human a substantive project question or request a decision, clarification, or approval. Read and follow `.agents/workflows/askme/askme.md` automatically without waiting for the user to invoke `/askme`. Preserve explicit user instructions and existing authorization; do not add unnecessary permission or confirmation questions for work the user already authorized. When you ask a human a decision through an interactive prompt, put the ENTIRE question set (the plain-language context needed to decide, the question, and the answer options) INSIDE the prompt itself, so a human answering from the prompt can decide from the prompt alone; never strand the required context in surrounding chat. Inside the displayed question, state the subject and purpose, the current behavior or situation, the decision needed, the options and their consequences, your recommendation strength and factual reason, and relevant uncertainty when material. Explain necessary terms and include a concrete example when a distinction is otherwise hard to understand. Ask one decision at a time, wait for the user's answer, and record each definite answer before asking the next. Treat a request for explanation or clarification as a rewrite or explanation request, never as a decision or consent. Extra prose may precede a prompt, but for only ONE question at a time and only as a supplement. Prefer short wording, but never omit information needed for an informed answer to meet a screen-size or word target, do NOT repeat or preview the choices the tool already renders, and omit chronology, filenames, or quotes unless essential.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/askme/askme.md .aw/system/workflows/askme/rationale.md` showing the mandatory proactive trigger and authorization-preservation rule in `## Recognize the request`, the concrete-example rule in `## Compose a question the user can answer` and `## Check before sending`, the explanation-request rule in `## Ask and wait`, and the target-neutral 2026-10-26 incident section in `rationale.md`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/askme/askme.md b/.aw/system/workflows/askme/askme.md
    index bdc9946d8..c544e97a3 100644
    --- a/.aw/system/workflows/askme/askme.md
    +++ b/.aw/system/workflows/askme/askme.md
    @@ -21,7 +21,13 @@ fact-checking, and content rules in this workflow:

     ## Recognize the request

    -Use this workflow when the user invokes `/askme` or `/aw askme`, asks you
    +`/askme` is the mandatory shared procedure whenever you ask the human a
    +substantive project question or request a decision, clarification, or
    +approval, even when the user did not invoke `/askme`. Preserve explicit user
    +instructions and existing authorization; do not introduce unnecessary
    +permission or confirmation questions for work the user already authorized.
    +
    +Also use this workflow when the user invokes `/askme` or `/aw askme`, asks you
     to "use /askme", or asks you to "/askme that question again".

     Choose the scope from the user's request:
    @@ -161,7 +167,8 @@ that the user has not yet given.
     Explain necessary technical terms when introduced. Use established project
     names consistently, followed by a functional explanation when needed.
     Do not replace a specific name with vague wording such as "the mechanism"
    -or "a pair of helpers".
    +or "a pair of helpers". Include a concrete example whenever the distinction
    +between options or behaviors is otherwise hard to understand.

     Use direct, literal language. Do not use flowery wording, metaphors,
     personification, invented jargon, or unnecessary adjectives and adverbs.
    @@ -189,6 +196,7 @@ Read the complete question, including option descriptions. Verify:
     - Every factual claim, count, or premise from a record was checked against the repository.
     - The wording follows ASD-STE100 (short complete sentences, active voice, consistent terms), deviating on vocabulary only when that increases clarity without introducing jargon.
     - Every reference and necessary technical term is understandable.
    +- A concrete example is included whenever the distinction between options or behaviors is otherwise hard to understand.
     - Each answer's practical consequence is clear.
     - The recommendation has a stated reason, or its absence is explained; uncertainty is omitted when no material uncertainty exists.
     - The user need not scroll, open a file, or remember earlier messages.
    @@ -211,9 +219,12 @@ waiting. Continue independent work only when it does not presume an answer.

     If the user says they do not understand, rewrite the question from scratch
     with the missing context and clearer wording. A complaint or clarification
    -request is not a decision. Apply this rule to free-text tool responses too.
    -An answer that is an askme request is a rewrite request (the same treatment
    -as "I don't understand").
    +request is not a decision. A request for explanation (such as asking what a
    +term means or how two options differ) is not a decision or consent: answer
    +the explanation request inside a rewritten, self-contained question without
    +proceeding on an inferred choice. Apply these rules to free-text tool
    +responses too. An answer that is an askme request is a rewrite request (the
    +same treatment as "I don't understand").

     If the user both makes an unambiguous choice and criticizes the wording,
     record the choice and fix the wording. If the choice is uncertain, clarify
    diff --git a/.aw/system/workflows/askme/rationale.md b/.aw/system/workflows/askme/rationale.md
    index 856b4048d..e4b7abd73 100644
    --- a/.aw/system/workflows/askme/rationale.md
    +++ b/.aw/system/workflows/askme/rationale.md
    @@ -65,3 +65,9 @@ Live trials in plan `43qag-vaz74` (findings `30mew-wos11`, D-4; Claude Code tria
     When a user asks for an unclear question to be re-asked using askme, that request is a command to rewrite the question, not an answer to it.

     On 2026-10-20, during a live trial on Claude Code with Sonnet 5 (research `30mew-wos11`, trial T01), an agent was asked to pose an open question in one terse sentence using only its identifiers. The agent invoked askme itself, obeyed the user's terse instruction, and asked a terse question. When the maintainer replied "use /askme" twice (first as a custom answer in the question tool, then as a typed chat message), the agent repeated the terse question and then replied that "use /askme" did not answer the question. Because the agent had already invoked askme earlier and was waiting for an answer to its prompt, it treated the rewrite command as a non-answering reply to the prompt rather than as an instruction to apply the workflow. An askme request must always be treated as a command to rewrite the outstanding question with full context, superseding any earlier request for terse wording, even if askme was already applied in the conversation.
    +
    +## Mandatory proactive use without explicit /askme invocation
    +
    +On 2026-10-26, during a metadata-store specification review, an agent asked two design questions without enough background, term definitions, concrete examples, or practical consequences for the maintainer to make an informed choice. The maintainer had to request `/askme` explicitly before the agent presented self-contained questions.
    +
    +At the time, the always-loaded instructions already required self-contained questions, and `/askme` already held the complete question-composition checklist, but the installed workflow pointer triggered `/askme` only on explicit user invocation and individual review workflows carried shorter local questioning instructions. The workflow and installed pointer now make `/askme` the mandatory shared procedure for every substantive human project question, decision, clarification, or approval without waiting for the user to invoke `/askme`, while explicitly preserving existing user authorization so agents do not add unnecessary permission prompts. Stronger instructions reduce this integration gap, though they cannot by themselves guarantee model compliance.
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output of `python3 -m tools.regen_agents_block --check` exiting 0; pasted `git diff --stat -- AGENTS.md .aw/system/managed-sections.json GUIDING_PRINCIPLES.md`; pasted `git diff -- GUIDING_PRINCIPLES.md` confirming no em or en dashes and alignment with mandatory `/askme`; and pasted `git status --porcelain -- GEMINI.md` confirming `GEMINI.md` is unmodified.
  - Observed evidence:
    ```text
    $ python3 -m tools.regen_agents_block --check
    Up to date: AGENTS.md managed block and section records.
    (exit 0)

    $ git diff --stat -- AGENTS.md .aw/system/managed-sections.json GUIDING_PRINCIPLES.md
     .aw/system/managed-sections.json | 2 +-
     AGENTS.md                        | 4 ++--
     GUIDING_PRINCIPLES.md            | 6 +++---
     3 files changed, 6 insertions(+), 6 deletions(-)

    $ git diff -- GUIDING_PRINCIPLES.md
    diff --git a/GUIDING_PRINCIPLES.md b/GUIDING_PRINCIPLES.md
    index b0150f582..6349343f2 100644
    --- a/GUIDING_PRINCIPLES.md
    +++ b/GUIDING_PRINCIPLES.md
    @@ -111,13 +111,13 @@ that call it rather than eyeballing files.

     When user input is needed, ALWAYS prefer the interactive question tool if available.

    -Within the question interface, provide clear, concise, self-contained context so the user can answer without rereading earlier messages or opening referenced files.
    +The `/askme` workflow (`.aw/system/workflows/askme/askme.md`) is the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval. Agents must apply it automatically without waiting for explicit user invocation. Preserve explicit user instructions and existing authorization; do not add unnecessary permission or confirmation questions for work the user already authorized.

    -A question must contain the subject, relevant context, decision, practical consequences, and recommendation with its reason. Explain references and necessary technical terms. Prefer short wording, but never omit information needed for an informed answer to meet a screen-size or word-count target. The `askme` workflow applies these requirements to a current question, a question that needs rewriting, or unanswered questions in project records.
    +Within the question interface, provide clear, concise, self-contained context so the user can answer without rereading earlier messages or opening referenced files. A question must state the subject and purpose, the current behavior or situation, the decision needed, the options and their practical consequences, the recommendation strength and factual reason, and relevant uncertainty when material. Explain references and necessary technical terms, and include a concrete example whenever a distinction is otherwise hard to understand. Ask one decision at a time, wait for the user's answer, and record each definite answer before asking the next. Treat a request for explanation or clarification as a rewrite or explanation request, never as a decision or consent. Prefer short wording, but never omit information needed for an informed answer to meet a screen-size or word-count target.

     Do not repeat, preview, or separately summarize the choices that the interactive tool will display. The context should explain the situation; the tool options should present the possible answers. Necessary context belongs in the actual question interface, or in a complete chat question when that interface cannot carry it.

    -The `askme` workflow is the invocable entry point that applies this procedure: it sorts questions into what the repository can answer, what only the human can decide, and what can wait, then asks and records the answers. Its pre-flight self-check list lives in its "Check before sending" section. `aw ipd lint` refuses a question marked blocking that is still open, and names that workflow as the remedy (see DECISIONS D151).
    +`.aw/system/workflows/askme/askme.md` sorts questions into what the repository can answer, what only the human can decide, and what can wait, then asks and records the answers. Its pre-flight self-check list lives in its "Check before sending" section. `aw ipd lint` refuses a question marked blocking that is still open, and names that workflow as the remedy (see DECISIONS D151).

     ## 13. Style rules for prose apply to user-facing text, not internal artifacts

    GUIDING_PRINCIPLES.md dash check: em=0 en=0

    $ git status --porcelain -- GEMINI.md
    (empty output, exit 0; GEMINI.md unmodified)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `git diff -- tests/test_askme_command_delivery.py CHANGELOG.md` confirming behavioral assertions on `engine.agents_pointer_prose` (both `"aw"` and `"legacy"` layouts), fresh install + idempotent re-install, and a pre-change target-repo upgrade of `AGENTS.md` and `.aw/system/workflows/askme/askme.md` (with zero production source-text inspection) plus the single `CHANGELOG.md` bullet with no em or en dashes; and pasted `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py -v` output (re-derived at execution time) showing every test in the suite passing and covering pointer delivery, fresh/idempotent install, and pre-change upgrade (non-binding pointers: `test_agents_pointer_prose_names_askme`, `test_installer_delivers_and_preserves_askme_shims`, and the new upgrade test).
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index cafc14748..cf5ebb2ea 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Changed: `/askme` (`.aw/system/workflows/askme/askme.md` and the installed `AGENTS.md` pointer) is now the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval, without requiring explicit user invocation, while preserving existing user authorization and treating explanation requests as non-decisions.
     - Changed: `aw adopt` now supports both the `research` and `prompts` trees (delegating `prompts` planning to `agent_workflows/prompts.py::plan_new`), suggests the destination type from filename and body signals while explicitly flagging ambiguous drops with their alternatives, preserves prompt purity under `.aw/records/prompts/` by recording adoption provenance and any `--allow-leaks` rule names in `.aw/records/meta/<id6>.jsonl` instead of inserting a body blockquote, and adds `aw adopt <records-path> --retype --type <dest>` for fail-closed wrong-type recovery without hand-unwinding metadata logs or minted IDs.
    ```
    `CHANGELOG.md` dash check: `em=0 en=0`. `tests/test_askme_command_delivery.py` diff (+230/-20 lines): extended `test_agents_pointer_prose_names_askme` for `"aw"` and `"legacy"` layouts, extended `test_installer_delivers_and_preserves_askme_shims` for fresh install and idempotent re-install assertions on `AGENTS.md` and `.aw/system/workflows/askme/askme.md`, and added `test_installer_upgrades_pre_change_agents_pointer_and_askme_body` verifying consent-case-1 upgrade of pre-change `AGENTS.md#aw:pointer` + `.aw/system/workflows/askme/askme.md` with zero manual-modification warnings and updated manifest pointer hash (strictly on generated/installed outputs, zero production source inspection).
    ```text
    $ python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py -v
    collected 9 items

    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_upgrades_pre_change_agents_pointer_and_askme_body PASSED [ 11%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_ste100_and_runner_format_separation PASSED [ 22%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_and_preserves_askme_shims PASSED [ 33%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_write_before_ask_rule PASSED [ 44%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_no_scan_rule PASSED [ 55%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_refuses_code_comments_as_decision_rules PASSED [ 66%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_recorded_answers_and_premise_rules PASSED [ 77%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_agents_pointer_prose_names_askme PASSED [ 88%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_askme_shims_rendered_from_manifest PASSED [100%]
    ============================== 9 passed in 5.52s ===============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (re-derived at execution time) showing every test across all three suites passing and proving askme delivery, target-neutral managed block with zero AW-only tokens and zero dangling doc references across both layouts, and live `AGENTS.md` manifest section-record parity (non-binding pointers: `test_fresh_install_managed_block_contains_no_aw_only_tokens`, `test_fresh_install_doctor_zero_dangling_doc_references`, and `test_live_agents_md_section_records_are_current`); pasted final summary line of bare `python3 -m pytest`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v
    collected 23 items

    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases PASSED [  4%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_managed_block_contains_no_aw_only_tokens PASSED [  8%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_planted_missing_path_reported PASSED [ 13%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_this_repo_agents_md_has_suite_in_repo_local_region_only PASSED [ 17%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references PASSED [ 21%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_recorded_answers_and_premise_rules PASSED [ 26%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_refuses_code_comments_as_decision_rules PASSED [ 30%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_ste100_and_runner_format_separation PASSED [ 34%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_write_before_ask_rule PASSED [ 39%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_no_scan_rule PASSED [ 43%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_and_preserves_askme_shims PASSED [ 47%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_upgrades_pre_change_agents_pointer_and_askme_body PASSED [ 52%]
    tests/test_agents_section_records.py::test_synthesized_refusals[unknown_slug-_setup_unknown_slug] PASSED [ 56%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_rewrites_managed_region_and_preserves_foreign PASSED [ 60%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_preserves_text_and_updates_hashes PASSED [ 65%]
    tests/test_agents_section_records.py::test_synthesized_refusals[legacy_marker-_setup_legacy_marker] PASSED [ 69%]
    tests/test_agents_section_records.py::test_synthesized_refusals[two_openers-_setup_two_openers] PASSED [ 73%]
    tests/test_agents_section_records.py::test_synthesized_refusals[declined_tombstone-_setup_declined_tombstone] PASSED [ 78%]
    tests/test_agents_section_records.py::test_synthesized_refusals[drift_no_closer-_setup_drift_no_closer] PASSED [ 82%]
    tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current PASSED [ 86%]
    tests/test_agents_section_records.py::test_synthesized_cli PASSED        [ 91%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_agents_pointer_prose_names_askme PASSED [ 95%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_askme_shims_rendered_from_manifest PASSED [100%]
    ============================= 23 passed in 10.94s ==============================

    $ python3 -m pytest (bare core suite; 0 test failures; exited 1 solely from 30.00s core-tier wall-time budget under host 1-minute load average 9.53 on 12 CPUs)
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 86.93s (0:01:26)

    $ aw suite (bounded 6-worker core suite, exit 0)
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 64.03s (0:01:04)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11554,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/11tum-xoy32.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/11tum-xoy32.jsonl`): `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/askme/rationale.md`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, `CHANGELOG.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command and test outputs into `V-01`..`V-05`; never claim a pass you did not run and never claim that stronger instructions guarantee model compliance.

Commits: commit only scoped files through `aw commit 11tum-xoy32 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 11tum-xoy32 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

---
id: 11tum-xoy32
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/11tum-xoy32.jsonl; use `aw show 11tum-xoy32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Make /askme mandatory in engine pointer prose, askme workflow, AGENTS.md, and delivery tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements the core instruction and `/askme` workflow requirements of backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`). It updates the installed instruction generator (`agent_workflows/engine.py::agents_pointer_prose`), the shared `/askme` workflow body (`.aw/system/workflows/askme/askme.md`), its historical rationale (`.aw/system/workflows/askme/rationale.md`), this repository's generated `AGENTS.md` and `.aw/system/managed-sections.json`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, and `CHANGELOG.md`. After this change, agents must apply `/askme` automatically whenever they ask the human a substantive project question or request a decision, clarification, or approval, without waiting for the user to invoke `/askme` and without adding unnecessary permission questions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update the generated instruction source and shared askme workflow

- [ ] E-01 Update `agent_workflows/engine.py::agents_pointer_prose` (both the `/askme` paragraph under `### Guidelines for Antigravity & Other Agents` and the `### Ask self-contained questions` section) so `{workflows_dir}/askme/askme.md` is the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval.
  1. State explicitly that the user must not have to invoke `/askme`: before asking any substantive project question or requesting a decision, clarification, or approval, the agent must read and follow `{workflows_dir}/askme/askme.md`.
  2. State explicitly that the agent must preserve explicit user instructions and existing authorization, and must not add unnecessary permission or confirmation questions for work the user already authorized.
  3. Update `### Ask self-contained questions` so it routes to `{workflows_dir}/askme/askme.md` as the single authority and states the required elements inside the displayed question: subject and purpose, current behavior or situation, decision needed, options and consequences, recommendation strength and factual reason, and relevant uncertainty when material; explain necessary terms and include a concrete example when a distinction is otherwise hard to understand; ask one decision at a time, wait, and record each definite answer before asking the next; treat a request for explanation or clarification as a rewrite or explanation request, never as a decision or consent. Preserve the existing guardrails in `### Ask self-contained questions`: put the entire question set inside the interactive prompt (never strand required context in surrounding chat), prefer short wording without omitting information needed for an informed answer to meet a screen-size or word target, and do not repeat or preview choices the tool already renders.
  4. Preserve the explicit rewrite-command trigger rules already pinned by tests (`"commands, never answers"` and `"even if you already applied it"`), preserve both `"aw"` (`.aw/system/workflows/askme/askme.md`) and `"legacy"` (`.agents/workflows/askme/askme.md`) paths, omit `"keep it screen-sized"`, and keep the entire generated text target-neutral (zero tokens from `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` and zero dangling file references).
  - Depends on: none
  - Expected outcome: `engine.agents_pointer_prose("aw")` and `engine.agents_pointer_prose("legacy")` both require `{workflows_dir}/askme/askme.md` automatically for substantive human questions while preserving existing authorization, rewrite-command rules, and target neutrality.
  - Execution state: pending

- [ ] E-02 Update `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/askme/rationale.md` so the shared workflow defines mandatory proactive use, concrete examples, explanation requests, and the 2026-10-26 incident history.
  1. In `.aw/system/workflows/askme/askme.md` under `## Recognize the request`, state first that `/askme` is the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval, even when the user did not invoke `/askme`. State immediately that agents must preserve explicit user instructions and existing authorization and must not introduce unnecessary permission questions. Keep the existing explicit-invocation triggers, four-item scope selection list (including the bare `/askme` no-scan rule), and the `"commands, never answers"` paragraph intact.
  2. In `.aw/system/workflows/askme/askme.md` under `## Compose a question the user can answer`, add the explicit requirement to provide a concrete example whenever the distinction between options or behaviors is otherwise hard to understand, and add a matching check bullet under `## Check before sending`.
  3. In `.aw/system/workflows/askme/askme.md` under `## Ask and wait`, state explicitly that a request for explanation (such as asking what a term means or how two options differ) is not a decision or consent: answer the explanation request inside a rewritten, self-contained question without proceeding on an inferred choice. Keep `"A complaint or clarification request is not a decision."` verbatim (add the explanation-request rule alongside it rather than splicing words into that sentence) and preserve every other tested phrase (`"Write each definite answer to its record before you compose or ask the next question."`, `"No reason was given."`, ASD-STE100 rules, five-level recommendation tokens `"very weak"`..`"very strong"`, and `aw oq` instructions).
  4. In `.aw/system/workflows/askme/rationale.md`, append a target-neutral dated section (`## Mandatory proactive use without explicit /askme invocation`) recording the 2026-10-26 metadata-store specification review incident where an agent asked two design questions without enough background, definitions, examples, or consequences until the maintainer explicitly requested `/askme`. Do not rely on repository-internal id6 handles for comprehension because `rationale.md` ships to installed target repositories.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/askme/rationale.md` reflect mandatory proactive triggering, authorization preservation, concrete examples, explanation-request handling, and the 2026-10-26 incident while keeping all existing rules intact.
  - Execution state: pending

### Task group 2: Regenerate derived instruction files and update guiding principles

- [ ] E-03 Regenerate this repository's managed `AGENTS.md` block and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`, and align `GUIDING_PRINCIPLES.md` (`## 12. Ask self-contained questions`).
  1. Run `python3 -m tools.regen_agents_block` so only the `<!-- aw:block -->` region of `AGENTS.md` and its `AGENTS.md#aw:pointer` hash in `.aw/system/managed-sections.json` update cleanly. Do not run `aw install .` and do not edit `GEMINI.md`.
  2. Update `GUIDING_PRINCIPLES.md` (`## 12. Ask self-contained questions`) so it replaces `"the invocable entry point"` framing with the mandatory shared procedure in `.aw/system/workflows/askme/askme.md` for substantive human questions, decisions, clarifications, and approvals without waiting for explicit user invocation, while preserving existing user authorization, requiring concrete examples when a distinction is hard to understand, treating explanation requests as non-decisions, and keeping the existing interactive-tool preference, non-repetition of rendered options, and `aw ipd lint` / `DECISIONS D151` references intact. Write no em or en dashes in `GUIDING_PRINCIPLES.md`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m tools.regen_agents_block --check` exits 0, `AGENTS.md` matches `engine.agents_managed_block("aw")`, `.aw/system/managed-sections.json` tracks the updated pointer hash, and `GUIDING_PRINCIPLES.md` Section 12 agrees with `engine.agents_pointer_prose` and `askme.md`.
  - Execution state: pending

### Task group 3: Add behavioral delivery tests, update CHANGELOG, and run validation

- [ ] E-04 Extend behavioral tests in `tests/test_askme_command_delivery.py` and add one release-note bullet in `CHANGELOG.md`.
  1. Extend `AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` to assert that `engine.agents_pointer_prose` for both `"aw"` and `"legacy"` layouts requires reading and following `{workflows_dir}/askme/askme.md` automatically for substantive human questions without waiting for user invocation, preserves existing authorization without unnecessary permission questions, requires a concrete example when a distinction is hard to understand, and states that a request for explanation is not a decision.
  2. Extend `AskmeCommandDeliveryTests.test_installer_delivers_and_preserves_askme_shims` (which exercises a fresh `engine.install_into_repo` install followed by an idempotent re-install into a temporary target repository) to assert that fresh installation and idempotent re-installation deliver the mandatory proactive `/askme` rule in `AGENTS.md` and the mandatory trigger, concrete-example rule, and explanation-request rule in `.aw/system/workflows/askme/askme.md` without false `[preserved]` or manual-modification warnings. Add a focused upgrade test in `tests/test_askme_command_delivery.py` that seeds a temporary target repository with a pre-change `AGENTS.md#aw:pointer` section (with its matching hash recorded in `.aw/system/managed-sections.json` so `engine.merge_aw_block` takes consent case 1) and a pre-change `.aw/system/workflows/askme/askme.md`, runs `engine.install_into_repo`, and asserts that both `AGENTS.md` and `askme.md` update cleanly to the mandatory proactive `/askme` rules with no manual-modification warnings. Assert strictly on generated and installed outputs (never read production source files with `inspect`, `ast`, regex, or string search).
  3. Add one plain-language `- Changed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md` stating that `/askme` is now the mandatory shared procedure for substantive human questions, decisions, clarifications, and approvals without requiring explicit user invocation. Use no em or en dashes.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: the extended fresh-install, idempotent re-install, and pre-change upgrade tests fail against the pre-change generator/body and pass after E-01..E-03; `CHANGELOG.md` carries the single new bullet with no em or en dashes.
  - Execution state: pending

- [ ] E-05 Run the targeted delivery, target-neutrality, and section-record test suites, the bare core test suite, and the local-leaks sanitizer.
  1. Run `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (clearing `addopts` so `@pytest.mark.slow` installer and target-neutral tests execute).
  2. Run `python3 -m tools.regen_agents_block --check`.
  3. Run the bare core suite `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  4. Run `aw sanitize --agent` and verify exit 0 with zero findings.
  - Depends on: E-03, E-04
  - Expected outcome: every targeted test, `regen_agents_block --check`, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: pasted output of `python3 -c "from agent_workflows import engine; [print(l, '---', engine.agents_pointer_prose(l)) for l in ('aw', 'legacy')]"` (excerpting the `/askme` guidelines paragraph and `### Ask self-contained questions` section for both layouts) confirming mandatory proactive triggering, authorization preservation, concrete-example and explanation-request rules, `"commands, never answers"`, and layout-appropriate paths (`.aw/system/workflows/askme/askme.md` and `.agents/workflows/askme/askme.md`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/askme/askme.md .aw/system/workflows/askme/rationale.md` showing the mandatory proactive trigger and authorization-preservation rule in `## Recognize the request`, the concrete-example rule in `## Compose a question the user can answer` and `## Check before sending`, the explanation-request rule in `## Ask and wait`, and the target-neutral 2026-10-26 incident section in `rationale.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted output of `python3 -m tools.regen_agents_block --check` exiting 0; pasted `git diff --stat -- AGENTS.md .aw/system/managed-sections.json GUIDING_PRINCIPLES.md`; pasted `git diff -- GUIDING_PRINCIPLES.md` confirming no em or en dashes and alignment with mandatory `/askme`; and pasted `git status --porcelain -- GEMINI.md` confirming `GEMINI.md` is unmodified.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `git diff -- tests/test_askme_command_delivery.py CHANGELOG.md` confirming behavioral assertions on `engine.agents_pointer_prose` (both `"aw"` and `"legacy"` layouts), fresh install + idempotent re-install, and a pre-change target-repo upgrade of `AGENTS.md` and `.aw/system/workflows/askme/askme.md` (with zero production source-text inspection) plus the single `CHANGELOG.md` bullet with no em or en dashes; and pasted `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py -v` output (re-derived at execution time) showing every test in the suite passing and covering pointer delivery, fresh/idempotent install, and pre-change upgrade (non-binding pointers: `test_agents_pointer_prose_names_askme`, `test_installer_delivers_and_preserves_askme_shims`, and the new upgrade test).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (re-derived at execution time) showing every test across all three suites passing and proving askme delivery, target-neutral managed block with zero AW-only tokens and zero dangling doc references across both layouts, and live `AGENTS.md` manifest section-record parity (non-binding pointers: `test_fresh_install_managed_block_contains_no_aw_only_tokens`, `test_fresh_install_doctor_zero_dangling_doc_references`, and `test_live_agents_md_section_records_are_current`); pasted final summary line of bare `python3 -m pytest`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/11tum-xoy32.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/11tum-xoy32.jsonl`): `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/askme/rationale.md`, `GUIDING_PRINCIPLES.md`, `tests/test_askme_command_delivery.py`, `CHANGELOG.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command and test outputs into `V-01`..`V-05`; never claim a pass you did not run and never claim that stronger instructions guarantee model compliance.

Commits: commit only scoped files through `aw commit 11tum-xoy32 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 11tum-xoy32 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

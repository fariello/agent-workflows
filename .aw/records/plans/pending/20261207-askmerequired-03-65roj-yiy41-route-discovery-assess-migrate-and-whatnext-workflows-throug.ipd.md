---
id: 65roj-yiy41
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/65roj-yiy41.jsonl; use `aw show 65roj-yiy41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route discovery, assess, migrate, and whatnext workflows through askme.md

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements the discovery, assessment, migration, and next-action workflow integration required by backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`). Across eight workflows, it routes substantive human questions, interactive pickers, and scope or filing confirmations through `.aw/system/workflows/askme/askme.md`, removing remaining duplicate `GUIDING_PRINCIPLES P12` summaries while retaining each workflow's read-only guardrails, consent ownership, untrusted-payload rules, and output contracts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route getting-started, assess, and assess-all through askme.md

- [ ] E-01 Update `.aw/system/workflows/getting-started/getting-started.md` (`## Step 3: Ask the goal and route`) to replace the duplicate P12 self-contained question summary with a mandatory reference to `../askme/askme.md`.
  1. Replace `"When you pose a choice interactively, put its full question set (context, question, options) inside the prompt itself so it is decidable from the prompt alone (GUIDING_PRINCIPLES P12):"` with an instruction to follow `../askme/askme.md` whenever asking the user to choose a goal, clarify intent, or confirm running another workflow.
  2. Keep the read-only guardrail, routing table, and Step 4 per-tool invocation instructions intact; note in the `askme` routing row that `askme` is also the mandatory shared procedure for human questions.
  - Depends on: none
  - Expected outcome: `getting-started.md` references `../askme/askme.md` with no duplicate P12 summary and all routing and read-only rules preserved.
  - Execution state: pending

- [ ] E-02 Update `.aw/system/workflows/assess/assess.md` (`## Selecting the concern (which lens)`) and `.aw/system/workflows/assess-all/assess-all.md` (`## Confirm scope and cost first (do not silently run everything)`) to route concern pickers and scope/cost confirmations through `../askme/askme.md`.
  1. In `assess/assess.md` (`## Selecting the concern (which lens)` items 3 and 4), specify that unknown-concern disambiguation and the bare `/assess` interactive picker must follow `../askme/askme.md` (one decision at a time with clear options and consequences). Preserve the SUBJECT rule, propose-only / never-execute contract, Fix Bar framing, and IPD/run-record output contract.
  2. In `assess-all/assess-all.md` (`## Confirm scope and cost first (do not silently run everything)`), specify that confirming the resolved concern scope and cost before running (including when `$ARGUMENTS` pre-selects a scope) must follow `../askme/askme.md`. Preserve the single-source-of-truth lens rule and consolidated-IPD contract.
  - Depends on: none
  - Expected outcome: `assess.md` and `assess-all.md` both route their interactive choice and confirmation prompts through `../askme/askme.md` while keeping their assessment and consolidation rules unchanged.
  - Execution state: pending

### Task group 2: Route interactive assess lenses, migrate, and whatnext through askme.md

- [ ] E-03 Update the three interactive assessment lenses (`.aw/system/workflows/assess/lenses/local-leaks.md`, `.aw/system/workflows/assess/lenses/accessibility.md`, and `.aw/system/workflows/assess/lenses/prose.md`) to route human triage, look/feel consults, and mode selection through `../../askme/askme.md`.
  1. In `assess/lenses/local-leaks.md` (`## What to cover`, `"Emails and usernames"` bullet, and `## Triage (human judgment on the parsed records)` item 2), replace `"(per GUIDING_PRINCIPLES P12, put that question and its context in the interactive prompt itself)"` with a mandatory reference to `../../askme/askme.md` for asking which enumerated emails and usernames are intended-public versus leaks and confirming advisory `warn` records.
  2. In `assess/lenses/accessibility.md` (`## Interactive consult before proposing look/feel changes (this lens)`), specify that interactive look/feel consultations must follow `../../askme/askme.md`, preserving the non-interactive fallback and the rule that small non-visual fixes do not need a consult.
  3. In `assess/lenses/prose.md` (`## Two modes (the author chooses; default is assess)`), specify that asking the author to choose between assess mode and interactive mode (when `$ARGUMENTS` does not specify it) and per-passage edit confirmations in interactive mode must follow `../../askme/askme.md`.
  - Depends on: none
  - Expected outcome: all three lenses route their human decisions through `../../askme/askme.md` with valid two-level relative paths and zero duplicate P12 composition wording.
  - Execution state: pending

- [ ] E-04 Update `.aw/system/workflows/migrate/migrate.md` and `.aw/system/workflows/whatnext/whatnext.md` so scope confirmation and opt-in backlog-filing confirmations route through `../askme/askme.md`.
  1. In `migrate/migrate.md` (`## Protocol` item 1 `**Scope the migration.**` and unresolved migration decision points), require following `../askme/askme.md` when confirming the migration scope or asking the human to resolve a blocking migration decision, preserving its assess-and-plan-only guardrail.
  2. In `whatnext/whatnext.md` (`## Step 4: Offer to file uncaptured findings as backlog items (opt-in, confirmed)`), require following `../askme/askme.md` when asking the user to confirm filing uncaptured findings as backlog items, preserving the read-only Steps 1-3 rule, diff-confirmed `aw backlog new --apply` contract, no-`TODO.md` rule, and the prohibition against writing untrusted comms-message payloads verbatim into backlog items.
  - Depends on: none
  - Expected outcome: `migrate.md` and `whatnext.md` route their interactive confirmations through `../askme/askme.md` while keeping their guardrails unchanged.
  - Execution state: pending

### Task group 3: Validate installed references and repository checks

- [ ] E-05 Validate installed `askme.md` relative links across all eight modified workflows, the bare core test suite, and the local-leaks sanitizer.
  1. Run a temporary target-repository install check (`engine.install_into_repo` into a temporary directory) that verifies every one of the eight modified workflow files is installed under `<target>/.aw/system/workflows/`, contains at least one backticked `*askme/askme.md` reference, and that every such relative path (`../askme/askme.md` or `../../askme/askme.md`) resolves via `(body_file.parent / ref).resolve().is_file()` to `<target>/.aw/system/workflows/askme/askme.md` (note: `doctor.probe_installed_doc_references` scans `AGENTS.md` and `README.md` files only, not `.aw/system/workflows/**/*.md`, so this direct resolution check is required).
  2. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: the installed eight-workflow `askme.md` link-resolution check, bare `python3 -m pytest`, and `aw sanitize --agent` all pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Workflow files directly under `.aw/system/workflows/<workflow>/` reference the shared procedure at `../askme/askme.md`; lens files under `.aw/system/workflows/assess/lenses/` sit one level deeper and must use `../../askme/askme.md`.
- Every workflow file in `.aw/system/workflows/` is installed verbatim into target repositories by `agent_workflows/engine.py::install_into_repo`, so references must stay relative and target-neutral (no `GUIDING_PRINCIPLES` dependency in installed workflows).
- Because `agent_workflows/doctor.py::probe_installed_doc_references` scans only `AGENTS.md` and `README.md` files (not `.aw/system/workflows/**/*.md`), verifying relative `askme.md` links in the eight modified workflows requires resolving their backticked references against an installed temporary target repository (the same pattern used by `tests/test_workflow_bodies_writing_standard.py::test_workflow_bodies_writing_standard_pointers`).
- Cite files by repository path and heading/symbol, never bare line numbers (`IPD-C801`). Commit only through `aw commit 65roj-yiy41 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/system/workflows/getting-started/getting-started.md` (`## Step 3: Ask the goal and route`) | Repeats a short `GUIDING_PRINCIPLES P12` question-composition summary instead of pointing to `../askme/askme.md`. |
| F-02 | `.aw/system/workflows/assess/lenses/local-leaks.md` (`## What to cover`, `## Triage (human judgment on the parsed records)`) | Repeats a parenthetical `GUIDING_PRINCIPLES P12` instruction instead of routing email/username public-vs-leak triage and advisory `warn` confirmation through `../../askme/askme.md`. |
| F-03 | `.aw/system/workflows/assess/assess.md` (`## Selecting the concern (which lens)`), `assess-all/assess-all.md` (`## Confirm scope and cost first (do not silently run everything)`), `assess/lenses/accessibility.md` (`## Interactive consult before proposing look/feel changes (this lens)`), `assess/lenses/prose.md` (`## Two modes (the author chooses; default is assess)`), `migrate/migrate.md` (`## Protocol` item 1), and `whatnext/whatnext.md` (`## Step 4: Offer to file uncaptured findings as backlog items (opt-in, confirmed)`) | Each poses substantive human pickers, look/feel consults, mode choices, or opt-in filing confirmations without routing them through `askme.md`. |

### Entity relationships across routed discovery, assessment, and planning workflows

The entity-relationship diagram below shows how these eight workflow documents delegate human question composition to `.aw/system/workflows/askme/askme.md`. The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    ASKME_MD ||--o{ GETTING_STARTED : governs_goal_picker
    ASKME_MD ||--o{ ASSESS_HARNESS : governs_concern_picker
    ASKME_MD ||--o{ ASSESS_ALL : governs_scope_cost_confirm
    ASKME_MD ||--o{ LENS_LOCAL_LEAKS : governs_identity_triage
    ASKME_MD ||--o{ LENS_ACCESSIBILITY : governs_look_feel_consult
    ASKME_MD ||--o{ LENS_PROSE : governs_mode_and_edit_confirm
    ASKME_MD ||--o{ MIGRATE_WORKFLOW : governs_scope_confirm
    ASKME_MD ||--o{ WHATNEXT_WORKFLOW : governs_backlog_filing_confirm
```

## Proposed changes (ordered, validatable)

1. `.aw/system/workflows/getting-started/getting-started.md` (`E-01`): replace the duplicate P12 summary in Step 3 with a reference to `../askme/askme.md`.
2. `.aw/system/workflows/assess/assess.md` and `.aw/system/workflows/assess-all/assess-all.md` (`E-02`): route concern picking and scope/cost confirmation through `../askme/askme.md`.
3. `.aw/system/workflows/assess/lenses/local-leaks.md`, `accessibility.md`, and `prose.md` (`E-03`): route human triage, look/feel consults, and mode/edit confirmations through `../../askme/askme.md`.
4. `.aw/system/workflows/migrate/migrate.md` and `.aw/system/workflows/whatnext/whatnext.md` (`E-04`): route scope and opt-in backlog-filing confirmations through `../askme/askme.md`.
5. Run the installed eight-workflow `askme.md` link-resolution check, bare `python3 -m pytest`, and `aw sanitize --agent` (`E-05`).

## Deferred / out of scope (with reason)

- Core instruction generator, `askme.md`, `AGENTS.md`, and delivery tests: owned by child plan `11tum-xoy32` (Order 01).
  - Carrier: 11tum-xoy32
  - Carrier-Evidence: .aw/records/plans/executed/20261207-askmerequired-01-11tum-xoy32-make-askme-mandatory-in-engine-pointer-prose-askme-workflow.ipd.md
- Core review, spec, advise, and release-review workflows: owned by sibling child plan `57vef-dug56` (Order 02).
  - Carrier: 57vef-dug56
  - Carrier-Evidence: .aw/records/plans/executed/20261207-askmerequired-02-57vef-dug56-route-review-spec-advise-and-release-review-workflows-throug.ipd.md
- Guided wizard/producer workflows and consolidated installed-routing tests: owned by child plan `25cix-suh33` (Order 04).
  - Carrier: 25cix-suh33
- Live multi-host conversation trials and temporary-repo install probe: owned by attended child plan `41jud-vog96` (Order 05).
  - Carrier: 41jud-vog96

## Scope check

- Over-scope: none. Only the eight discovery, assessment, migration, and next-action workflow files are modified.
- Under-scope: none for Order 03. Consolidated installed-workflow routing assertions across Orders 02, 03, and 04 are added in Order 04 (`25cix-suh33`).

## Required tests / validation

- Installed eight-workflow relative-link check (`engine.install_into_repo` into a temporary target repository): confirms every backticked `*askme/askme.md` path in installed copies of all eight modified workflows resolves on disk to `<target>/.aw/system/workflows/askme/askme.md`.
- Bare `python3 -m pytest` and `aw sanitize --agent`: confirm zero regressions and zero local-leak findings.

## Spec / documentation sync

N/A: these workflow edits preserve every existing specification contract and modify no user-facing README or CLI flags.

## Open questions

None. All eight files, their relative paths to `askme.md`, and their workflow-specific guardrails were verified directly in Step 0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `git diff -- .aw/system/workflows/getting-started/getting-started.md` showing `../askme/askme.md` replacing the duplicate P12 summary in Step 3 while preserving the read-only guardrail.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/assess/assess.md .aw/system/workflows/assess-all/assess-all.md` showing `../askme/askme.md` routing for concern picking and scope/cost confirmation.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `git diff -- .aw/system/workflows/assess/lenses/local-leaks.md .aw/system/workflows/assess/lenses/accessibility.md .aw/system/workflows/assess/lenses/prose.md` confirming `../../askme/askme.md` references and removal of the duplicate P12 parenthetical in `local-leaks.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `git diff -- .aw/system/workflows/migrate/migrate.md .aw/system/workflows/whatnext/whatnext.md` confirming `../askme/askme.md` routing for scope and backlog-filing confirmations.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted output of the temporary target-repo `engine.install_into_repo` link-resolution script (re-derived at execution time) confirming all eight installed workflow files carry at least one backticked `*askme/askme.md` reference and every reference resolves on disk to `<target>/.aw/system/workflows/askme/askme.md`; pasted summary line of bare `python3 -m pytest`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/65roj-yiy41.jsonl`) and after child `11tum-xoy32` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/65roj-yiy41.jsonl`): `.aw/system/workflows/getting-started/getting-started.md`, `.aw/system/workflows/assess/assess.md`, `.aw/system/workflows/assess-all/assess-all.md`, `.aw/system/workflows/assess/lenses/local-leaks.md`, `.aw/system/workflows/assess/lenses/accessibility.md`, `.aw/system/workflows/assess/lenses/prose.md`, `.aw/system/workflows/migrate/migrate.md`, `.aw/system/workflows/whatnext/whatnext.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual diffs and command outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 65roj-yiy41 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 65roj-yiy41 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

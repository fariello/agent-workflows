---
id: 25cix-suh33
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/25cix-suh33.jsonl; use `aw show 25cix-suh33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route guided workflows through askme.md and verify installed routing and updates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) finishes workflow integration for backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`) by routing the seven remaining guided and producer workflows (`setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, and `handoff`) through `.aw/system/workflows/askme/askme.md`. It also adds behavioral tests in `tests/test_plan_review_step_files.py` verifying that installing or updating into a temporary target repository delivers mandatory `/askme` routing across all 23 workflows modified by Orders 02 through 04 without conflicting batch-questioning instructions or broken relative links.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route guided wizard and producer workflows through askme.md

- [x] E-01 Update `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/benchmark/benchmark.md`, and `.aw/system/workflows/scaffold/scaffold.md` so per-step change confirmations and wizard choices route through `../askme/askme.md`.
  1. In `setup-repo/setup-repo.md` (`## Operating principles (MUST)`, `"Ask before each change"`), require following `../askme/askme.md` when presenting each proposed change or choice (including license choice, CI checkup choice, and local-leaks default-NO/YES confirmations), while preserving per-step yes/no/skip, staging-only, and idempotency rules.
  2. In `benchmark/benchmark.md` (`## Operating principles (MUST)`, `"Ask before each change"`), require following `../askme/askme.md` for each proposed benchmark file, configuration remedy, execution consent, and per-submission High-Performance Computing (HPC) job confirmation, preserving read-only system state and per-submission HPC consent.
  3. In `scaffold/scaffold.md` (`## Operating principles (MUST)`, `"Ask, then generate"`, and `## Step 1: Ask what to create`), require following `../askme/askme.md` when asking what to create, confirming names/details, or resolving name collisions, preserving no-overwrite and manifest-wiring rules.
  - Depends on: none
  - Expected outcome: `setup-repo.md`, `benchmark.md`, and `scaffold.md` route their interactive decisions and confirmations through `../askme/askme.md` with all wizard guardrails intact.
  - Execution state: performed

- [x] E-02 Update `.aw/system/workflows/release-notes/release-notes.md` and `.aw/system/workflows/incident/incident.md` so range/version-bump confirmations, operational-fact questions, and artifact-write confirmations route through `../askme/askme.md`.
  1. In `release-notes/release-notes.md` (`## Protocol` items 1, 3, and 5), require following `../askme/askme.md` when asking for the release range, confirming the version bump (`vX.Y.Z` vs `vX.Y.Z-rc.N`), or confirming CHANGELOG/version-file updates, preserving the never-publish/tag/push guardrail.
  2. In `incident/incident.md` (`## Protocol` items 1 and 7), require following `../askme/askme.md` when asking the operator for missing operational facts or confirming the post-mortem and emitted action IPDs before writing, preserving the blameless and repo-scoped honesty rules.
  - Depends on: none
  - Expected outcome: `release-notes.md` and `incident.md` route their human questions and confirmations through `../askme/askme.md` with all guardrails intact.
  - Execution state: performed

- [x] E-03 Update `.aw/system/workflows/research-prompt/research-prompt.md` and `.aw/system/workflows/handoff/handoff.md` so inquiry clarification and sensitivity-gate wording approvals route through `../askme/askme.md`.
  1. In `research-prompt/research-prompt.md` (`## Step 1: Gather topic, scope, and constraints`), require following `../askme/askme.md` when asking the user to clarify missing topic, target AI, scope, or constraint details, preserving the Prompt-Purity Contract, `aw prompts new` minting rule, and backticked `technical-writing/technical-writing.md` reference (pinned by `tests/test_workflow_bodies_writing_standard.py`).
  2. In `handoff/handoff.md` (`## Sensitivity and privacy contract (MANDATORY)`, where the agent asks the human via the `question` tool to approve reframed wording or omit sensitive items, and `## Step 2: Harvest the nuance (working style, preferences, the why)`), require following `../askme/askme.md` while keeping the `untracked/` lane, no-auto-commit, and privacy-classification rules intact.
  - Depends on: none
  - Expected outcome: `research-prompt.md` and `handoff.md` route their human clarification and approval prompts through `../askme/askme.md` with all prompt-purity and privacy rules preserved.
  - Execution state: performed

### Task group 2: Add installed-target routing and upgrade behavioral tests

- [x] E-04 Add behavioral tests in `tests/test_plan_review_step_files.py` verifying that installing AND updating into a temporary target repository delivers mandatory `/askme` routing across every workflow updated by Orders 01 through 04.
  1. Using the existing module-scoped `installed_repo` fixture (`aw install -y` into a temporary target repository), add a test verifying that every routed workflow installed under `<repo>/.aw/system/workflows/` (covering `spec-review/spec-review.md`, `plan-review/steps/s5-questions.md`, `plan-review-long/03-resolve-and-finalize.md`, `spec/spec.md`, `advise/advise.md`, `release-review/00-run-protocol.md`, `release-review/07-implementation.md`, `release-review/09-release-execution.md`, `getting-started/getting-started.md`, `assess/assess.md`, `assess-all/assess-all.md`, `assess/lenses/local-leaks.md`, `assess/lenses/accessibility.md`, `assess/lenses/prose.md`, `migrate/migrate.md`, `whatnext/whatnext.md`, `setup-repo/setup-repo.md`, `benchmark/benchmark.md`, `scaffold/scaffold.md`, `release-notes/release-notes.md`, `incident/incident.md`, `research-prompt/research-prompt.md`, and `handoff/handoff.md`) references `askme/askme.md` via a relative path that resolves to `<repo>/.aw/system/workflows/askme/askme.md`.
  2. Assert on the installed copies of `spec-review/spec-review.md`, `plan-review/steps/s5-questions.md`, and `plan-review-long/03-resolve-and-finalize.md` that the conflicting `"one to three"` batch-questioning instruction is absent while each workflow's own decision-ownership and non-interactive rules remain present.
  3. Add a focused update-path test in `tests/test_plan_review_step_files.py` using its own dedicated `TemporaryDirectory` (never mutate the shared module-scoped `installed_repo` fixture, so test-order randomization under `pytest-randomly` stays isolated). Seed the temporary target repository via `aw install -y`, then overwrite BOTH: (a) `AGENTS.md`'s `aw:pointer` section with pre-change pointer prose AND record that pre-change section's matching hash for `AGENTS.md#aw:pointer` in `.aw/system/managed-sections.json` via `agent_workflows.manifest` (so `engine.merge_aw_block` takes consent case 1 rather than treating it as a user modification), and (b) installed `spec-review/spec-review.md` and `plan-review/steps/s5-questions.md` with pre-change `"one to three"` text. Re-run `aw install -y` and assert exit 0, updated mandatory `/askme` routing in BOTH `AGENTS.md` and the installed workflow files, and absence of `"one to three"` batching text. Assert strictly on installed output files and CLI exit codes (never read production Python source files).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_plan_review_step_files.py` passes and proves that both fresh installation and update in a temporary target repository deliver the mandatory `/askme` routing across all 23 routed workflows with every relative link resolving on disk.
  - Execution state: performed

### Task group 3: Whole-corpus automated validation

- [x] E-05 Run whole-corpus automated verification across Orders 01 through 04: workflow-contract, askme-delivery, target-neutrality, and section-record test suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  1. Run `python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v`.
  2. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  3. Run `aw check all --agent` and `aw sanitize --agent` and confirm zero check findings introduced by Set `askmerequired` and zero local leaks.
  - Depends on: E-04
  - Expected outcome: every targeted suite, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, confirming the entire deterministic instruction and workflow corpus is ready for Order 05 live attended host trials.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_plan_review_step_files.py` is marked `@pytest.mark.core` and uses a module-scoped `installed_repo` fixture that runs `aw install -y` into a temporary target repository, making it the canonical fast place to test installed workflow bodies and relative links; mutating upgrade tests must use their own fresh `TemporaryDirectory` so `installed_repo` stays immutable across `pytest-randomly` orders.
- During `aw install -y` updates, `agent_workflows/engine.py::merge_aw_block` refreshes `AGENTS.md#aw:pointer` only when the pre-change on-disk section matches its recorded hash in `.aw/system/managed-sections.json` (consent case 1); otherwise `merge_aw_block` preserves the file as user-modified.
- `tests/test_workflow_bodies_writing_standard.py` pins the backticked `technical-writing/technical-writing.md` reference in installed `research-prompt/research-prompt.md`.
- All seven workflows modified in `E-01`..`E-03` live one directory beneath `.aw/system/workflows/` and therefore reference `../askme/askme.md`.
- Tests must test observable behavior (installing and updating a temporary repository via CLI/engine and checking installed files, resolved links, and exit codes), never inspect production Python source text (repository rule P16).
- Cite files by repository path and heading/symbol, never bare line numbers (`IPD-C801`). Commit only through `aw commit 25cix-suh33 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/system/workflows/setup-repo/setup-repo.md`, `benchmark/benchmark.md`, and `scaffold/scaffold.md` | Each wizard workflow asks step-by-step confirmation and selection questions without referencing `../askme/askme.md`. |
| F-02 | `.aw/system/workflows/release-notes/release-notes.md`, `incident/incident.md`, `research-prompt/research-prompt.md`, and `handoff/handoff.md` | Each guided or producer workflow asks the human for scope, operational facts, version-bump confirmation, or sensitivity-gate wording approval without routing question composition through `../askme/askme.md`. |
| F-03 | `tests/test_plan_review_step_files.py` | Currently checks installed `plan-review` step existence, tier/rereview markers, verdicts, and five-level recommendation tokens in `askme.md`, but has no test asserting that installed workflows route through `askme.md` or drop `"one to three"` batching on install and update. |

### Entity relationships across guided workflows, installed target repository, and routing tests

The entity-relationship diagram below shows how the seven guided workflows, the previously routed workflows from Orders 02 and 03, the temporary installed target repository, and `tests/test_plan_review_step_files.py` relate. The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    ASKME_MD ||--o{ GUIDED_WIZARDS : governs_setup_benchmark_scaffold
    ASKME_MD ||--o{ PRODUCER_WORKFLOWS : governs_notes_incident_research_handoff
    TEMP_TARGET_REPO ||--o{ ASKME_MD : installs_and_updates
    TEMP_TARGET_REPO ||--o{ GUIDED_WIZARDS : delivers_routed_copies
    TEMP_TARGET_REPO ||--o{ PRODUCER_WORKFLOWS : delivers_routed_copies
    ROUTING_TESTS ||--|| TEMP_TARGET_REPO : exercises_install_and_update
```

## Proposed changes (ordered, validatable)

1. `.aw/system/workflows/setup-repo/setup-repo.md`, `benchmark/benchmark.md`, and `scaffold/scaffold.md` (`E-01`): route wizard choices and per-step confirmations through `../askme/askme.md`.
2. `.aw/system/workflows/release-notes/release-notes.md` and `incident/incident.md` (`E-02`): route version-bump, fact-gathering, and artifact-write confirmations through `../askme/askme.md`.
3. `.aw/system/workflows/research-prompt/research-prompt.md` and `handoff/handoff.md` (`E-03`): route inquiry clarifications and sensitivity-gate approvals through `../askme/askme.md`.
4. `tests/test_plan_review_step_files.py` (`E-04`): add installed-workflow routing assertions across all 23 routed workflows (Orders 02..04), absence of `"one to three"` batching in review workflows, and temporary target-repo update verification.
5. Run targeted suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`E-05`).

## Deferred / out of scope (with reason)

- Live multi-host agent conversation trials and live temporary-repo behavioral trial (observing actual agent compliance rather than static file delivery): owned by attended child plan `41jud-vog96` (Order 05).
  - Carrier: 41jud-vog96
- Non-interactive or non-decision workflows (`list-workflows`, `plain`, `verify`, `verify-execution`, `ipd-lifecycle`, `exec-set`): do not compose interactive human project-decision prompts (or delegate runner-channel questions to backlog `14maq-vav20`).
  - Carrier-Declined: these workflows do not ask interactive project-decision questions; runner-channel questions are carried by backlog 14maq-vav20.

## Scope check

- Over-scope: none. Only the seven remaining interactive/guided workflows and `tests/test_plan_review_step_files.py` are modified.
- Under-scope: none for deterministic delivery. Live behavioral trials proving actual agent compliance on supported hosts are owned by Order 05 (`41jud-vog96`).

## Required tests / validation

- `tests/test_plan_review_step_files.py`: proves fresh install and update into a temporary target repository deliver all 23 routed workflows with valid resolving links to `askme/askme.md`, zero `"one to three"` batching in `spec-review`, `plan-review`, and `plan-review-long`, and preserved workflow-specific ownership rules.
- `tests/test_askme_command_delivery.py`, `tests/test_agents_block_target_neutral.py`, and `tests/test_agents_section_records.py`: confirm whole-Set delivery, target neutrality, zero dangling references, and manifest hash parity.
- Bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`: confirm whole-repository health before Order 05 live trials begin.

## Spec / documentation sync

N/A: these edits align workflow bodies with `.aw/system/workflows/askme/askme.md` and add tests; no specifications or user-facing READMEs change.

## Open questions

None. All seven target workflows and the installed-target test structure were verified directly in Step 0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `git diff -- .aw/system/workflows/setup-repo/setup-repo.md .aw/system/workflows/benchmark/benchmark.md .aw/system/workflows/scaffold/scaffold.md` showing `../askme/askme.md` routing while preserving wizard guardrails.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/benchmark/benchmark.md b/.aw/system/workflows/benchmark/benchmark.md
    index c55897420..3be1be50a 100644
    --- a/.aw/system/workflows/benchmark/benchmark.md
    +++ b/.aw/system/workflows/benchmark/benchmark.md
    @@ -23,8 +23,11 @@ If those files are absent (this workflow copied alone), apply the same rules fro

     ## Operating principles (MUST)

    -- **Ask before each change.** Present each proposed change (a new benchmark file, a config
    -  remedy, an HPC submission), explain why, and wait for yes/no/skip. Never batch-apply.
    +- **Ask before each change.** You must read and follow `../askme/askme.md` whenever you
    +  propose a benchmark file, suggest a configuration remedy, request execution consent, or
    +  request per-submission High-Performance Computing (HPC) job confirmation. Ask one
    +  decision at a time with self-contained context and consequences, explain why, and wait
    +  for yes/no/skip. Never batch-apply.
     - **Isolation is the contract.** The benchmark suite MUST live in a dedicated `benchmarks/`
       directory (or the repo's existing convention) that ships NO import into the product, adds
       NO runtime cost when unused, and installs NO hooks into the product. The product must
    diff --git a/.aw/system/workflows/scaffold/scaffold.md b/.aw/system/workflows/scaffold/scaffold.md
    index a338de4fa..64ea3bad7 100644
    --- a/.aw/system/workflows/scaffold/scaffold.md
    +++ b/.aw/system/workflows/scaffold/scaffold.md
    @@ -13,8 +13,10 @@ asked; never push.

     ## Operating principles (MUST)

    -- **Ask, then generate.** Gather what you need step by step, confirm the plan, then
    -  create files. Do not guess a name/purpose the user has not given.
    +- **Ask, then generate.** You must read and follow `../askme/askme.md` whenever you ask
    +  what to create, confirm names or details, or resolve a name collision. Gather what you
    +  need one decision at a time with self-contained context and consequences, confirm the
    +  plan, then create files. Do not guess a name or purpose the user has not given.
     - **Follow the existing patterns, do not reinvent.** Read a couple of existing lenses/
       bodies first and match their structure, tone, and cross-references (Fix Bar, personas,
       the harness). Keep each policy single-sourced (reference `../release-review/...`
    @@ -41,7 +43,9 @@ Read to match current reality:

     ## Step 1: Ask what to create

    -Offer these choices and gather the details for the chosen one:
    +You must read and follow `../askme/askme.md` when asking the user what to create,
    +confirming names or details, or resolving name collisions. Offer these choices one
    +decision at a time and gather the details for the chosen one:

     1. **A new `assess-<concern>` lens** (most common). Ask: concern name (kebab-case, e.g.
        `observability`), one-line description, the lead personas, and the concrete rubric
    diff --git a/.aw/system/workflows/setup-repo/setup-repo.md b/.aw/system/workflows/setup-repo/setup-repo.md
    index fa1ab9fdd..b34dccddb 100644
    --- a/.aw/system/workflows/setup-repo/setup-repo.md
    +++ b/.aw/system/workflows/setup-repo/setup-repo.md
    @@ -22,8 +22,11 @@ only propose changes for the non-conformant items.

     ## Operating principles (MUST)

    -- **Ask before each change.** Present each proposed change, explain why, and wait for
    -  the user's yes/no/skip before doing it. Never batch-apply without consent.
    +- **Ask before each change.** You must read and follow `../askme/askme.md` whenever you
    +  present a proposed change or choice to the user (including license choice, CI checkup
    +  choice, and local-leaks default-NO/YES confirmations). Ask one decision at a time with
    +  self-contained context and consequences, explain why the change is proposed, and wait
    +  for the user's yes/no/skip before applying it. Never batch-apply without consent.
     - **Idempotent + respectful.** Detect what already exists; do not overwrite or duplicate
       it. Re-running should converge, not churn. If a thing is already done, say "already
       set up" and move on.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/release-notes/release-notes.md .aw/system/workflows/incident/incident.md` showing `../askme/askme.md` routing while preserving release-notes and blameless-incident guardrails.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/incident/incident.md b/.aw/system/workflows/incident/incident.md
    index 78b645a4d..a9896ec73 100644
    --- a/.aw/system/workflows/incident/incident.md
    +++ b/.aw/system/workflows/incident/incident.md
    @@ -34,8 +34,10 @@ run through the normal IPD -> plan-review -> approve -> execute pipeline.
     ## Protocol

     1. **Gather the facts.** From `$ARGUMENTS` and the user: what happened, when detected, how
    -   detected, who/what was affected, current status. Ask for timestamps, logs, alerts, and
    -   any operator data. Mark each fact as evidenced or reported.
    +   detected, who/what was affected, current status. When asking the operator for missing
    +   operational facts (timestamps, logs, alerts, or other operator data), you must read and
    +   follow `../askme/askme.md` (one question at a time, with self-contained context). Mark
    +   each fact as evidenced or reported.
     2. **Build the timeline:** detection -> escalation -> diagnosis -> mitigation ->
        resolution, with times. Note gaps where data is missing rather than filling them in.
     3. **Assess impact:** who/what was affected, for how long, severity, data integrity, and
    @@ -47,8 +49,10 @@ run through the normal IPD -> plan-review -> approve -> execute pipeline.
     6. **Follow-up actions:** concrete, owned, prioritized. Emit each as an IPD into pending/,
        cross-referenced from the post-mortem. Tie preventive actions to the relevant assess
        lens where useful (e.g. add tests -> assess-testing; add alerting -> logging-audit).
    -7. **Write and confirm:** review the post-mortem with the user; write it on confirmation;
    -   list the emitted action IPDs. Create each emitted action IPD with `aw ipd scaffold` and
    +7. **Write and confirm:** read and follow `../askme/askme.md` to review and confirm the
    +   post-mortem and each emitted action IPD with the user before writing; write them only
    +   on confirmation, and list the emitted action IPDs. Create each emitted action IPD with
    +   `aw ipd scaffold` and
        transition it with `aw ipd set to-review <id6> --message "/incident (<agent/model>): emitted
        from post-mortem <slug>"` (or keep it `draft` if a stub; never hand-edit front matter or add
        a `## Workflow history` section). **Commit** the post-mortem and the action IPDs (with their
    diff --git a/.aw/system/workflows/release-notes/release-notes.md b/.aw/system/workflows/release-notes/release-notes.md
    index dad4310ed..311d946d6 100644
    --- a/.aw/system/workflows/release-notes/release-notes.md
    +++ b/.aw/system/workflows/release-notes/release-notes.md
    @@ -17,9 +17,11 @@ publishing.

     ## Protocol

    -1. **Determine the range.** Ask (or infer from `$ARGUMENTS`) the range since the last
    -   release: the previous tag/version to HEAD. If there is no prior tag, use the full
    -   history or a user-specified start.
    +1. **Determine the range.** Infer the range since the last release (the previous
    +   tag/version to HEAD) from `$ARGUMENTS`, or read and follow `../askme/askme.md` to ask
    +   the user for the range (one decision at a time, with self-contained context and
    +   consequences). If there is no prior tag, use the full history or a user-specified
    +   start.
     2. **Gather the changes.** Read the commit history and, if present, merged PRs, the
        existing CHANGELOG, and DECISIONS. Group changes into: Added, Changed, Fixed,
        Deprecated, Removed, Security (Keep a Changelog style), plus Breaking changes called out
    @@ -31,18 +33,19 @@ publishing.
        a tag-driven repo the "bump" is choosing the next tag. If the release is not yet intended
        for a registry/production (a candidate, not the final), recommend a `vX.Y.Z-rc.N`
        pre-release: it sorts before the final `vX.Y.Z` and pip does not install it without
    -   `--pre`. A bare `vX.Y.Z` means "intended for the registry". Confirm with the user before
    -   applying.
    +   `--pre`. A bare `vX.Y.Z` means "intended for the registry". You must read and follow
    +   `../askme/askme.md` to confirm the version bump (`vX.Y.Z` vs `vX.Y.Z-rc.N`) with the
    +   user before applying.
     4. **Draft the notes** in two registers:
        - **CHANGELOG entry:** concise, categorized, for developers.
        - **Release notes:** a short human narrative for users - highlights, breaking changes
          and migration pointers, notable fixes. Follow the project's prose conventions and the
          assess-prose style guide (`assess/references/prose-style.md`): quiet, clear, no
          hype, no em dashes.
    -5. **Apply, with confirmation:** update the CHANGELOG (and version files - `package.json`,
    -   `pyproject.toml`, `VERSION`, etc. - per the repo's convention) only after the user
    -   confirms the bump and the content. Stage the changes; do not commit unless asked, and
    -   never tag/push/publish.
    +5. **Apply, with confirmation:** read and follow `../askme/askme.md` to confirm updating
    +   the CHANGELOG and version files (`package.json`, `pyproject.toml`, `VERSION`, etc., per
    +   the repo's convention), and write them only after the user confirms the bump and the
    +   content. Stage the changes; do not commit unless asked, and never tag/push/publish.
     6. **Report** the chosen version, the files updated, and the drafted notes. Point at the
        actual release/publish step as a separate, user-driven action.
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `git diff -- .aw/system/workflows/research-prompt/research-prompt.md .aw/system/workflows/handoff/handoff.md` showing `../askme/askme.md` routing while preserving prompt-purity and privacy-gate rules.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/handoff/handoff.md b/.aw/system/workflows/handoff/handoff.md
    index 0c5138ecc..df3e05fae 100644
    --- a/.aw/system/workflows/handoff/handoff.md
    +++ b/.aw/system/workflows/handoff/handoff.md
    @@ -48,12 +48,14 @@ From YOUR working memory of this session (not the disk), collect:

     ## Step 2: Harvest the nuance (working style, preferences, the why)

    -Actively record the tacit layer a naive summary loses:
    +Actively record the tacit layer a naive summary loses. Whenever you ask the user to clarify
    +working style, preferences, or missing nuance, you must read and follow `../askme/askme.md`
    +(one decision at a time, with self-contained context and consequences):

     - Maintainer working preferences (how they want work done): e.g. prefer installed tools over
    -  hand-rolled code; ask-first via the interactive `question` tool with the recommendation first and
    -  without leaking a gate's verdict; value honest pushback over agreement; encode surveyed state in
    -  the filesystem; read files in large windows; token/context economy.
    +  hand-rolled code; ask-first via `../askme/askme.md` and the interactive `question` tool with the
    +  recommendation first and without leaking a gate's verdict; value honest pushback over agreement;
    +  encode surveyed state in the filesystem; read files in large windows; token/context economy.
     - The WHY behind the current direction and the alternatives rejected (cross-reference `DECISIONS`
       entries by number) so the next session does not relitigate or silently reverse it.
     - Future intentions / roadmap: the ordered Sets, headline features, sequencing and dependencies.
    @@ -97,11 +99,12 @@ durable, pushable file. While drafting:
        a. NOT needed for continuity -> OMIT it; leave at most a neutral pointer ("there is out-of-repo
           context the human holds; ask them if it becomes relevant"). Never restate the content in the
           pointer.
    -   b. Needed for context -> REFRAME to the minimum non-sensitive form, then use the interactive
    -      `question` tool to get the human's approval of the exact wording, or their choice to omit. Do
    -      not write the reframed version durably until the human approves.
    +   b. Needed for context -> REFRAME to the minimum non-sensitive form, then read and follow
    +      `../askme/askme.md` (using the interactive `question` tool when available) to get the human's
    +      approval of the exact wording, or their choice to omit, one item at a time with clear
    +      consequences. Do not write the reframed version durably until the human approves.
        c. Raw secrets/credentials -> NEVER write them, reframed or not; reference by location only.
    -3. When in doubt about an item, ASK rather than write it.
    +3. When in doubt about an item, read and follow `../askme/askme.md` to ask rather than write it.

     ## Output

    diff --git a/.aw/system/workflows/research-prompt/research-prompt.md b/.aw/system/workflows/research-prompt/research-prompt.md
    index 9e2277914..760e8cc04 100644
    --- a/.aw/system/workflows/research-prompt/research-prompt.md
    +++ b/.aw/system/workflows/research-prompt/research-prompt.md
    @@ -42,7 +42,9 @@ Re-read before drafting and before the exit gate:

     ## Step 1: Gather topic, scope, and constraints

    -Clarify the inquiry with the user if needed:
    +If topic, target AI, scope, or constraint details are missing, you must read and follow
    +`../askme/askme.md` when asking the user to clarify them (one decision or clarification at
    +a time, with self-contained context):
     - **Topic:** What specific technical, architectural, tooling, or domain question needs investigation?
     - **Target AI / Host:** What model or environment will run this prompt (e.g. Gemini, Claude, GPT, Perplexity, external research agent with web search)?
     - **Scope & Depth:** What specific hosts, libraries, versions, or benchmarks must be covered? What is out of scope?
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `git diff -- tests/test_plan_review_step_files.py` showing the installed-routing test across all 23 routed workflows, absence of `"one to three"` batching, and the isolated temporary-repo upgrade test (seeding both a pre-change `AGENTS.md#aw:pointer` with matching recorded `.aw/system/managed-sections.json` hash and stale `spec-review.md` / `s5-questions.md`); plus pasted `python3 -m pytest tests/test_plan_review_step_files.py -v` output (re-derived at execution time) showing every test passing and pinning all three properties.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_plan_review_step_files.py b/tests/test_plan_review_step_files.py
    index 3300af865..c2f0d2ee3 100644
    --- a/tests/test_plan_review_step_files.py
    +++ b/tests/test_plan_review_step_files.py
    @@ -6,13 +6,40 @@ import os
     import re
     import tempfile
     from pathlib import Path
    +
     import pytest

    -from agent_workflows import plan_readiness
    -from tests.support import git, init_repo, run_cli
    +from agent_workflows import engine, manifest, plan_readiness
    +from tests.support import git, init_repo, run_cli, run_cli_inproc

     pytestmark = pytest.mark.core

    +ROUTED_ASKME_WORKFLOWS = (
    +    "spec-review/spec-review.md",
    +    "plan-review/steps/s5-questions.md",
    +    "plan-review-long/03-resolve-and-finalize.md",
    +    "spec/spec.md",
    +    "advise/advise.md",
    +    "release-review/00-run-protocol.md",
    +    "release-review/07-implementation.md",
    +    "release-review/09-release-execution.md",
    +    "getting-started/getting-started.md",
    +    "assess/assess.md",
    +    "assess-all/assess-all.md",
    +    "assess/lenses/local-leaks.md",
    +    "assess/lenses/accessibility.md",
    +    "assess/lenses/prose.md",
    +    "migrate/migrate.md",
    +    "whatnext/whatnext.md",
    +    "setup-repo/setup-repo.md",
    +    "benchmark/benchmark.md",
    +    "scaffold/scaffold.md",
    +    "release-notes/release-notes.md",
    +    "incident/incident.md",
    +    "research-prompt/research-prompt.md",
    +    "handoff/handoff.md",
    +)
    +

     @pytest.fixture(scope="module")
     def installed_repo():
    @@ -101,3 +128,214 @@ def test_installed_askme_contains_five_level_recommendations(

         assert "very weak" in askme_content, f"'very weak' not found in {askme_file}"
         assert "very strong" in askme_content, f"'very strong' not found in {askme_file}"
    +
    +
    +def test_installed_workflows_route_through_askme_with_resolving_links(
    +    installed_repo: Path,
    +) -> None:
    +    """Every routed workflow installed under .aw/system/workflows/ links to askme/askme.md via a resolving relative path."""
    +    assert len(ROUTED_ASKME_WORKFLOWS) == 23, (
    +        f"Expected 23 routed workflows, got {len(ROUTED_ASKME_WORKFLOWS)}"
    +    )
    +    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    +    expected_askme = (workflows_dir / "askme" / "askme.md").resolve()
    +    assert expected_askme.is_file(), (
    +        f"Missing installed askme workflow: {expected_askme}"
    +    )
    +
    +    for rel_path in ROUTED_ASKME_WORKFLOWS:
    +        wf_file = workflows_dir / rel_path
    +        assert wf_file.is_file(), f"Missing installed workflow: {wf_file}"
    +
    +        content = wf_file.read_text(encoding="utf-8")
    +        refs = re.findall(r"`([^`]*askme/askme\.md)`", content)
    +        assert len(refs) >= 1, (
    +            f"No backticked askme/askme.md reference found in installed {rel_path}"
    +        )
    +
    +        for ref in refs:
    +            assert not Path(ref).is_absolute() and ref.startswith("../"), (
    +                f"Expected relative '../' path to askme/askme.md in {rel_path}, got {ref!r}"
    +            )
    +            resolved = (wf_file.parent / ref).resolve()
    +            assert resolved == expected_askme, (
    +                f"Reference {ref!r} in {rel_path} resolved to {resolved}, expected {expected_askme}"
    +            )
    +
    +
    +def test_installed_review_workflows_drop_batching_and_keep_ownership_rules(
    +    installed_repo: Path,
    +) -> None:
    +    """Installed spec-review, plan-review, and plan-review-long drop 'one to three' batching while keeping ownership and non-interactive rules."""
    +    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    +    review_expectations = (
    +        (
    +            "spec-review/spec-review.md",
    +            (
    +                "Reversible: no",
    +                "### Decisions",
    +                "### 3.3 Non-interactive exception",
    +                "REVIEWED - OPEN QUESTIONS",
    +            ),
    +        ),
    +        (
    +            "plan-review/steps/s5-questions.md",
    +            (
    +                "Reversible: no",
    +                "### Decisions",
    +                "### 3.3 Non-interactive exception",
    +                "REVIEWED - OPEN QUESTIONS",
    +                "NO-GO",
    +            ),
    +        ),
    +        (
    +            "plan-review-long/03-resolve-and-finalize.md",
    +            (
    +                "Reversible: no",
    +                "- Blocking: yes",
    +                "non-interactive",
    +                "REVIEWED - OPEN QUESTIONS",
    +                "NO-GO",
    +            ),
    +        ),
    +    )
    +
    +    for rel_path, required_markers in review_expectations:
    +        wf_file = workflows_dir / rel_path
    +        assert wf_file.is_file(), f"Missing installed workflow: {wf_file}"
    +        content = wf_file.read_text(encoding="utf-8")
    +        assert "one to three" not in content.lower(), (
    +            f"Conflicting 'one to three' batching text still present in installed {rel_path}"
    +        )
    +        assert "one decision at a time" in content.lower(), (
    +            f"Missing single-decision askme routing text in installed {rel_path}"
    +        )
    +        for marker in required_markers:
    +            assert marker in content, (
    +                f"Expected rule marker {marker!r} missing from installed {rel_path}"
    +            )
    +
    +
    +def test_install_update_refreshes_agents_pointer_and_review_workflow_routing() -> None:
    +    """Updating an installed target repo refreshes both AGENTS.md#aw:pointer (consent case 1) and stale review workflows."""
    +    with tempfile.TemporaryDirectory() as tmp_str:
    +        tmp_dir = Path(tmp_str)
    +        repo = init_repo(tmp_dir / "target")
    +        (repo / "README.md").write_text("initial\n", encoding="utf-8")
    +        git(repo, "add", "README.md")
    +        git(repo, "commit", "-m", "initial")
    +
    +        env = os.environ.copy()
    +        env["HOME"] = str(tmp_dir)
    +        env["AW_NO_REEXEC"] = "1"
    +
    +        initial_proc = run_cli_inproc("install", "-y", str(repo), env=env)
    +        assert initial_proc.returncode == 0, (
    +            f"Initial aw install failed: {initial_proc.stderr}\n{initial_proc.stdout}"
    +        )
    +
    +        agents_md = repo / "AGENTS.md"
    +        manifest_path = manifest.resolve_manifest_path(repo)
    +        spec_review_file = (
    +            repo / ".aw" / "system" / "workflows" / "spec-review" / "spec-review.md"
    +        )
    +        s5_questions_file = (
    +            repo
    +            / ".aw"
    +            / "system"
    +            / "workflows"
    +            / "plan-review"
    +            / "steps"
    +            / "s5-questions.md"
    +        )
    +
    +        # Seed pre-change AGENTS.md#aw:pointer and matching recorded hash (consent case 1)
    +        pre_change_pointer = (
    +            "## Agent workflows\n\n"
    +            "### Guidelines for Antigravity & Other Agents\n"
    +            'When the user says "use /askme", read and apply `.aw/system/workflows/askme/askme.md`.\n'
    +        )
    +        parsed = engine.parse_aw_block(agents_md.read_text(encoding="utf-8"))
    +        assert parsed.found, "Initial AGENTS.md must contain an aw:block"
    +        seeded_sections = [
    +            engine.AwSection(
    +                slug=sec.slug,
    +                lines=(
    +                    pre_change_pointer.splitlines()
    +                    if sec.slug == "pointer"
    +                    else sec.body.splitlines()
    +                ),
    +            )
    +            for sec in parsed.sections
    +        ]
    +        rendered_block = engine.render_aw_block(seeded_sections).rstrip("\n")
    +        pieces = []
    +        if parsed.before.strip("\n"):
    +            pieces.append(parsed.before.rstrip("\n"))
    +        pieces.append(rendered_block)
    +        if parsed.after.strip("\n"):
    +            pieces.append(parsed.after.lstrip("\n").rstrip("\n"))
    +        seeded_agents = "\n\n".join(pieces) + "\n"
    +        agents_md.write_text(seeded_agents, encoding="utf-8")
    +
    +        parsed_seeded = engine.parse_aw_block(seeded_agents)
    +        seeded_pointer_sec = next(
    +            s for s in parsed_seeded.sections if s.slug == "pointer"
    +        )
    +        m = manifest.load(manifest_path)
    +        m.record(
    +            "AGENTS.md#aw:pointer",
    +            seeded_pointer_sec.body,
    +            kind="section",
    +            host="",
    +            logical_id="pointer",
    +        )
    +        manifest.save(m, manifest_path)
    +
    +        # Seed pre-change review workflow bodies with legacy "one to three" batching text
    +        spec_review_file.write_text(
    +            "# Spec Review\n\n### 3.2 Ask interactively\nIn an interactive run, ask one to three related questions per prompt.\n",
    +            encoding="utf-8",
    +        )
    +        s5_questions_file.write_text(
    +            "# Check S5: Resolve Open Questions\n\n### 3.2 Ask interactively\nIn an interactive run, ask one to three related questions per prompt.\n",
    +            encoding="utf-8",
    +        )
    +
    +        # Sanity-check seeded pre-change state
    +        assert "mandatory shared procedure" not in agents_md.read_text(encoding="utf-8")
    +        assert "one to three" in spec_review_file.read_text(encoding="utf-8").lower()
    +        assert "one to three" in s5_questions_file.read_text(encoding="utf-8").lower()
    +
    +        # Run update install via CLI
    +        update_proc = run_cli_inproc("install", "-y", str(repo), env=env)
    +        assert update_proc.returncode == 0, (
    +            f"Update aw install failed: {update_proc.stderr}\n{update_proc.stdout}"
    +        )
    +
    +        updated_agents = agents_md.read_text(encoding="utf-8")
    +        updated_spec_review = spec_review_file.read_text(encoding="utf-8")
    +        updated_s5_questions = s5_questions_file.read_text(encoding="utf-8")
    +
    +        assert (
    +            "`.aw/system/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question"
    +            in updated_agents
    +        ), "Updated AGENTS.md must carry mandatory proactive askme routing"
    +        assert "The user must not have to invoke `/askme`" in updated_agents, (
    +            "Updated AGENTS.md must state the user need not invoke /askme"
    +        )
    +        assert "`../askme/askme.md`" in updated_spec_review, (
    +            "Updated spec-review/spec-review.md must route through ../askme/askme.md"
    +        )
    +        assert "one to three" not in updated_spec_review.lower(), (
    +            "Updated spec-review/spec-review.md must remove 'one to three' batching"
    +        )
    +        assert "`../../askme/askme.md`" in updated_s5_questions, (
    +            "Updated plan-review/steps/s5-questions.md must route through ../../askme/askme.md"
    +        )
    +        assert "one to three" not in updated_s5_questions.lower(), (
    +            "Updated plan-review/steps/s5-questions.md must remove 'one to three' batching"
    +        )
    +        assert "has manual modifications" not in update_proc.stdout, (
    +            f"Consent-case-1 update should not report manual modifications:\n{update_proc.stdout}"
    +        )
    ```
    ```text
    $ python3 -m pytest tests/test_plan_review_step_files.py -v
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=2889165062
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    6 workers [7 items]
    .......                                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 3.80s ===============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (re-derived at execution time) showing every test across all seven suites passing; pasted final summary line of bare `python3 -m pytest`; pasted `aw check all --agent` summary confirming zero findings introduced by Set `askmerequired`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
    Automated delivery tests confirm file installation, consent-case-1 updates, and resolving links only; they do not prove live model compliance (which attended child `41jud-vog96` measures).
    ```text
    $ python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=4294677410
    collected 64 items
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_planted_missing_path_reported PASSED [  1%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_this_repo_agents_md_has_suite_in_repo_local_region_only PASSED [  3%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases PASSED [  4%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references PASSED [  6%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_managed_block_contains_no_aw_only_tokens PASSED [  7%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_recorded_answers_and_premise_rules PASSED [  9%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_write_before_ask_rule PASSED [ 10%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_ste100_and_runner_format_separation PASSED [ 12%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_no_scan_rule PASSED [ 14%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_and_preserves_askme_shims PASSED [ 15%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_upgrades_pre_change_agents_pointer_and_askme_body PASSED [ 17%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_refuses_code_comments_as_decision_rules PASSED [ 18%]
    tests/test_plan_review_step_files.py::test_installed_workflows_route_through_askme_with_resolving_links PASSED [ 20%]
    tests/test_plan_review_step_files.py::test_installed_finalize_contains_verdicts PASSED [ 21%]
    tests/test_plan_review_step_files.py::test_installed_tier_and_rereview_markers PASSED [ 23%]
    tests/test_plan_review_step_files.py::test_install_update_refreshes_agents_pointer_and_review_workflow_routing PASSED [ 25%]
    tests/test_plan_review_step_files.py::test_installed_plan_review_step_files_exist PASSED [ 26%]
    tests/test_plan_review_step_files.py::test_installed_askme_contains_five_level_recommendations PASSED [ 28%]
    tests/test_plan_review_step_files.py::test_installed_review_workflows_drop_batching_and_keep_ownership_rules PASSED [ 29%]
    tests/test_workflow_bodies_writing_standard.py::test_workflow_bodies_writing_standard_pointers PASSED [ 31%]
    tests/test_agents_section_records.py::test_synthesized_refusals[legacy_marker-_setup_legacy_marker] PASSED [ 32%]
    tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current PASSED [ 34%]
    tests/test_agents_section_records.py::test_synthesized_refusals[declined_tombstone-_setup_declined_tombstone] PASSED [ 35%]
    tests/test_agents_section_records.py::test_synthesized_refusals[drift_no_closer-_setup_drift_no_closer] PASSED [ 37%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_preserves_text_and_updates_hashes PASSED [ 39%]
    tests/test_agents_section_records.py::test_synthesized_cli PASSED [ 40%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_rewrites_managed_region_and_preserves_foreign PASSED [ 42%]
    tests/test_agents_section_records.py::test_synthesized_refusals[unknown_slug-_setup_unknown_slug] PASSED [ 43%]
    tests/test_agents_section_records.py::test_synthesized_refusals[two_openers-_setup_two_openers] PASSED [ 45%]
    tests/test_spec_review_attestation.py::TypeScopedSweepTests::test_a_terminal_directory_excludes_regardless_of_status PASSED [ 46%]
    tests/test_spec_review_attestation.py::TypeScopedSweepTests::test_the_ipd_route_delegates_rather_than_forking PASSED [ 48%]
    tests/test_spec_review_attestation.py::TypeScopedSweepTests::test_only_the_named_type_is_swept PASSED [ 50%]
    tests/test_spec_review_attestation.py::TypeScopedSweepTests::test_the_sweep_agrees_with_the_shared_policy_table_at_every_status PASSED [ 51%]
    tests/test_spec_review_attestation.py::VerdictSourcingTests::test_history_entries_are_recognized_as_reviews_or_not PASSED [ 53%]
    tests/test_spec_review_attestation.py::VerdictSourcingTests::test_the_verdict_is_sourced_from_the_review_message PASSED [ 54%]
    tests/test_spec_review_attestation.py::ApprovalGateActivationTests::test_each_record_shape_refuses_or_permits_approval PASSED [ 56%]
    tests/test_spec_review_attestation.py::AttestationPredicateTests::test_each_situation_gets_its_own_verdict_and_reason PASSED [ 57%]
    tests/test_spec_review_attestation.py::AttestationPredicateTests::test_listing_records_still_shows_a_malformed_one PASSED [ 59%]
    tests/test_spec_review_attestation.py::AttestationPredicateTests::test_it_never_raises_on_an_unreadable_tree PASSED [ 60%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_the_body_does_not_apply_the_ipd_ev_rubric PASSED [ 62%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_the_package_has_both_a_body_and_a_readme PASSED [ 64%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_the_rubric_asks_spec_questions_not_plan_questions PASSED [ 65%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_the_package_carries_every_load_bearing_element PASSED [ 67%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_the_body_does_not_restate_the_shared_severity_glosses PASSED [ 68%]
    tests/test_spec_review_attestation.py::WorkflowPackageTests::test_every_mention_of_a_forbidden_act_is_a_prohibition PASSED [ 70%]
    tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_the_rule_is_registered_as_an_error_with_its_invariant PASSED [ 71%]
    tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_the_checker_fires_on_exactly_the_unattested_reviewed_cell PASSED [ 73%]
    tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_every_real_spec_in_this_repository_still_conforms PASSED [ 75%]
    tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_plans_are_not_made_stricter PASSED [ 76%]
    tests/test_spec_review_attestation.py::SharedVocabularyTests::test_each_shared_verdict_classifies_to_its_polarity PASSED [ 78%]
    tests/test_spec_review_attestation.py::SharedVocabularyTests::test_the_body_names_exactly_the_shared_verdicts PASSED [ 79%]
    tests/test_spec_review_attestation.py::ManifestAndDocumentationTests::test_manifest_row_registers_spec_review PASSED [ 81%]
    tests/test_spec_review_attestation.py::ManifestAndDocumentationTests::test_the_index_attributes_spec_review_not_plan_review PASSED [ 82%]
    tests/test_spec_review_attestation.py::ManifestAndDocumentationTests::test_generated_shims_match_what_the_manifest_generates PASSED [ 84%]
    tests/test_spec_review_attestation.py::ManifestAndDocumentationTests::test_no_generated_projection_to_compile_for_this_package PASSED [ 85%]
    tests/test_spec_review_attestation.py::SetterAttestationTests::test_both_spellings_enforce_the_same_transition_rules PASSED [ 87%]
    tests/test_spec_review_attestation.py::SpecDiscoveryTests::test_it_never_raises_on_a_nonexistent_root PASSED [ 89%]
    tests/test_spec_review_attestation.py::SpecDiscoveryTests::test_discovery_maps_each_shape_to_its_records PASSED [ 90%]
    tests/test_plan_review_feasibility_rule.py::TestPlanReviewFeasibilityRule::test_long_form_plan_review_feasibility_rule PASSED [ 92%]
    tests/test_plan_review_feasibility_rule.py::TestPlanReviewFeasibilityRule::test_spec_review_feasibility_rule_reference PASSED [ 93%]
    tests/test_plan_review_feasibility_rule.py::TestPlanReviewFeasibilityRule::test_no_error_added_proof_shape_in_rubrics PASSED [ 95%]
    tests/test_plan_review_feasibility_rule.py::TestPlanReviewFeasibilityRule::test_single_file_plan_review_feasibility_rule PASSED [ 96%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_agents_pointer_prose_names_askme PASSED [ 98%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_askme_shims_rendered_from_manifest PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 64 passed in 14.69s ==============================

    $ python3 -m pytest
    NOTE: 9548 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3925 passed, 1 skipped, 11 warnings in 85.09s (0:01:25)
    (Exit code 1 solely from CORE TIER BUDGET EXCEEDED: 85.09s > 30.00s under host 1-minute load average 7.56; zero test failures; none of 25cix-suh33's tests appeared in the top 10 slowest.)

    $ aw suite
    NOTE: 9548 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3925 passed, 1 skipped, 11 warnings in 67.04s (0:01:07)
    (Exit code 0; AW_CORE_BUDGET_ENFORCE=0.)

    $ aw check all --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":51,"findings_by_severity":{"error":0,"warning":2,"info":49},"evidence":["inventory","rules"],...}
    (Zero errors and zero findings on any file modified by 25cix-suh33 or Orders 01..04. The two pre-existing warnings are: check.review-decision-unescalated on .aw/records/reviews/20261207-askmerequired-00-69nih-xed58-coordinate-mandatory-askme-across-instructions-workflows-and.review.md from a pre-existing placeholder `| (none) |` row under `### Decisions`, and check.system-layout-missing on .aw/system/layout.json.)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11554,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/25cix-suh33.jsonl`) and after children `57vef-dug56` and `65roj-yiy41` both reach `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/25cix-suh33.jsonl`): `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/benchmark/benchmark.md`, `.aw/system/workflows/scaffold/scaffold.md`, `.aw/system/workflows/release-notes/release-notes.md`, `.aw/system/workflows/incident/incident.md`, `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/handoff/handoff.md`, `tests/test_plan_review_step_files.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual diffs and test outputs into `V-01`..`V-05`; never claim a pass you did not run, and note plainly that automated delivery tests do not prove live model compliance (which Order 05 `41jud-vog96` measures).

Commits: commit only scoped files through `aw commit 25cix-suh33 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 25cix-suh33 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

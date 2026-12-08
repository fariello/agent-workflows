---
id: 25cix-suh33
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/25cix-suh33.jsonl; use `aw show 25cix-suh33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route guided workflows through askme.md and verify installed routing and updates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) finishes workflow integration for backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md`) by routing the seven remaining guided and producer workflows (`setup-repo`, `benchmark`, `scaffold`, `release-notes`, `incident`, `research-prompt`, and `handoff`) through `.aw/system/workflows/askme/askme.md`. It also adds behavioral tests in `tests/test_plan_review_step_files.py` verifying that installing or updating into a temporary target repository delivers mandatory `/askme` routing across all 23 workflows modified by Orders 02 through 04 without conflicting batch-questioning instructions or broken relative links.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route guided wizard and producer workflows through askme.md

- [ ] E-01 Update `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/benchmark/benchmark.md`, and `.aw/system/workflows/scaffold/scaffold.md` so per-step change confirmations and wizard choices route through `../askme/askme.md`.
  1. In `setup-repo/setup-repo.md` (`## Operating principles (MUST)`, `"Ask before each change"`), require following `../askme/askme.md` when presenting each proposed change or choice (including license choice, CI checkup choice, and local-leaks default-NO/YES confirmations), while preserving per-step yes/no/skip, staging-only, and idempotency rules.
  2. In `benchmark/benchmark.md` (`## Operating principles (MUST)`, `"Ask before each change"`), require following `../askme/askme.md` for each proposed benchmark file, configuration remedy, execution consent, and per-submission High-Performance Computing (HPC) job confirmation, preserving read-only system state and per-submission HPC consent.
  3. In `scaffold/scaffold.md` (`## Operating principles (MUST)`, `"Ask, then generate"`, and `## Step 1: Ask what to create`), require following `../askme/askme.md` when asking what to create, confirming names/details, or resolving name collisions, preserving no-overwrite and manifest-wiring rules.
  - Depends on: none
  - Expected outcome: `setup-repo.md`, `benchmark.md`, and `scaffold.md` route their interactive decisions and confirmations through `../askme/askme.md` with all wizard guardrails intact.
  - Execution state: pending

- [ ] E-02 Update `.aw/system/workflows/release-notes/release-notes.md` and `.aw/system/workflows/incident/incident.md` so range/version-bump confirmations, operational-fact questions, and artifact-write confirmations route through `../askme/askme.md`.
  1. In `release-notes/release-notes.md` (`## Protocol` items 1, 3, and 5), require following `../askme/askme.md` when asking for the release range, confirming the version bump (`vX.Y.Z` vs `vX.Y.Z-rc.N`), or confirming CHANGELOG/version-file updates, preserving the never-publish/tag/push guardrail.
  2. In `incident/incident.md` (`## Protocol` items 1 and 7), require following `../askme/askme.md` when asking the operator for missing operational facts or confirming the post-mortem and emitted action IPDs before writing, preserving the blameless and repo-scoped honesty rules.
  - Depends on: none
  - Expected outcome: `release-notes.md` and `incident.md` route their human questions and confirmations through `../askme/askme.md` with all guardrails intact.
  - Execution state: pending

- [ ] E-03 Update `.aw/system/workflows/research-prompt/research-prompt.md` and `.aw/system/workflows/handoff/handoff.md` so inquiry clarification and sensitivity-gate wording approvals route through `../askme/askme.md`.
  1. In `research-prompt/research-prompt.md` (`## Step 1: Gather topic, scope, and constraints`), require following `../askme/askme.md` when asking the user to clarify missing topic, target AI, scope, or constraint details, preserving the Prompt-Purity Contract, `aw prompts new` minting rule, and backticked `technical-writing/technical-writing.md` reference (pinned by `tests/test_workflow_bodies_writing_standard.py`).
  2. In `handoff/handoff.md` (`## Sensitivity and privacy contract (MANDATORY)`, where the agent asks the human via the `question` tool to approve reframed wording or omit sensitive items, and `## Step 2: Harvest the nuance (working style, preferences, the why)`), require following `../askme/askme.md` while keeping the `untracked/` lane, no-auto-commit, and privacy-classification rules intact.
  - Depends on: none
  - Expected outcome: `research-prompt.md` and `handoff.md` route their human clarification and approval prompts through `../askme/askme.md` with all prompt-purity and privacy rules preserved.
  - Execution state: pending

### Task group 2: Add installed-target routing and upgrade behavioral tests

- [ ] E-04 Add behavioral tests in `tests/test_plan_review_step_files.py` verifying that installing AND updating into a temporary target repository delivers mandatory `/askme` routing across every workflow updated by Orders 01 through 04.
  1. Using the existing module-scoped `installed_repo` fixture (`aw install -y` into a temporary target repository), add a test verifying that every routed workflow installed under `<repo>/.aw/system/workflows/` (covering `spec-review/spec-review.md`, `plan-review/steps/s5-questions.md`, `plan-review-long/03-resolve-and-finalize.md`, `spec/spec.md`, `advise/advise.md`, `release-review/00-run-protocol.md`, `release-review/07-implementation.md`, `release-review/09-release-execution.md`, `getting-started/getting-started.md`, `assess/assess.md`, `assess-all/assess-all.md`, `assess/lenses/local-leaks.md`, `assess/lenses/accessibility.md`, `assess/lenses/prose.md`, `migrate/migrate.md`, `whatnext/whatnext.md`, `setup-repo/setup-repo.md`, `benchmark/benchmark.md`, `scaffold/scaffold.md`, `release-notes/release-notes.md`, `incident/incident.md`, `research-prompt/research-prompt.md`, and `handoff/handoff.md`) references `askme/askme.md` via a relative path that resolves to `<repo>/.aw/system/workflows/askme/askme.md`.
  2. Assert on the installed copies of `spec-review/spec-review.md`, `plan-review/steps/s5-questions.md`, and `plan-review-long/03-resolve-and-finalize.md` that the conflicting `"one to three"` batch-questioning instruction is absent while each workflow's own decision-ownership and non-interactive rules remain present.
  3. Add a focused update-path test in `tests/test_plan_review_step_files.py` using its own dedicated `TemporaryDirectory` (never mutate the shared module-scoped `installed_repo` fixture, so test-order randomization under `pytest-randomly` stays isolated). Seed the temporary target repository via `aw install -y`, then overwrite BOTH: (a) `AGENTS.md`'s `aw:pointer` section with pre-change pointer prose AND record that pre-change section's matching hash for `AGENTS.md#aw:pointer` in `.aw/system/managed-sections.json` via `agent_workflows.manifest` (so `engine.merge_aw_block` takes consent case 1 rather than treating it as a user modification), and (b) installed `spec-review/spec-review.md` and `plan-review/steps/s5-questions.md` with pre-change `"one to three"` text. Re-run `aw install -y` and assert exit 0, updated mandatory `/askme` routing in BOTH `AGENTS.md` and the installed workflow files, and absence of `"one to three"` batching text. Assert strictly on installed output files and CLI exit codes (never read production Python source files).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_plan_review_step_files.py` passes and proves that both fresh installation and update in a temporary target repository deliver the mandatory `/askme` routing across all 23 routed workflows with every relative link resolving on disk.
  - Execution state: pending

### Task group 3: Whole-corpus automated validation

- [ ] E-05 Run whole-corpus automated verification across Orders 01 through 04: workflow-contract, askme-delivery, target-neutrality, and section-record test suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  1. Run `python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v`.
  2. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  3. Run `aw check all --agent` and `aw sanitize --agent` and confirm zero check findings introduced by Set `askmerequired` and zero local leaks.
  - Depends on: E-04
  - Expected outcome: every targeted suite, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, confirming the entire deterministic instruction and workflow corpus is ready for Order 05 live attended host trials.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: pasted `git diff -- .aw/system/workflows/setup-repo/setup-repo.md .aw/system/workflows/benchmark/benchmark.md .aw/system/workflows/scaffold/scaffold.md` showing `../askme/askme.md` routing while preserving wizard guardrails.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `git diff -- .aw/system/workflows/release-notes/release-notes.md .aw/system/workflows/incident/incident.md` showing `../askme/askme.md` routing while preserving release-notes and blameless-incident guardrails.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `git diff -- .aw/system/workflows/research-prompt/research-prompt.md .aw/system/workflows/handoff/handoff.md` showing `../askme/askme.md` routing while preserving prompt-purity and privacy-gate rules.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `git diff -- tests/test_plan_review_step_files.py` showing the installed-routing test across all 23 routed workflows, absence of `"one to three"` batching, and the isolated temporary-repo upgrade test (seeding both a pre-change `AGENTS.md#aw:pointer` with matching recorded `.aw/system/managed-sections.json` hash and stale `spec-review.md` / `s5-questions.md`); plus pasted `python3 -m pytest tests/test_plan_review_step_files.py -v` output (re-derived at execution time) showing every test passing and pinning all three properties.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_askme_command_delivery.py tests/test_agents_block_target_neutral.py tests/test_agents_section_records.py -v` (re-derived at execution time) showing every test across all seven suites passing; pasted final summary line of bare `python3 -m pytest`; pasted `aw check all --agent` summary confirming zero findings introduced by Set `askmerequired`; and pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/25cix-suh33.jsonl`) and after children `57vef-dug56` and `65roj-yiy41` both reach `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/25cix-suh33.jsonl`): `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/benchmark/benchmark.md`, `.aw/system/workflows/scaffold/scaffold.md`, `.aw/system/workflows/release-notes/release-notes.md`, `.aw/system/workflows/incident/incident.md`, `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/handoff/handoff.md`, `tests/test_plan_review_step_files.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual diffs and test outputs into `V-01`..`V-05`; never claim a pass you did not run, and note plainly that automated delivery tests do not prove live model compliance (which Order 05 `41jud-vog96` measures).

Commits: commit only scoped files through `aw commit 25cix-suh33 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 25cix-suh33 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

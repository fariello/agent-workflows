---
id: 41jud-vog96
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/41jud-vog96.jsonl; use `aw show 41jud-vog96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Run attended multi-host live conversation trials and target-repo install probe for mandatory /askme

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This attended Implementation Plan Document (IPD) produces the live behavioral acceptance evidence required by backlog item `34xiw-boc63` (`.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md#Acceptance evidence` and `#Scope limits`). After Orders 01 through 04 land, an operator and assisting agent run real interactive conversations across every supported in-use host covering six required scenarios: an initial project decision without an explicit `/askme` request, an explanation request, an unclear-question complaint, a plain-text `/askme` invocation, multiple pending decisions, and an already-authorized action. They also run a live install, update, and conversation probe in a temporary target repository. The plan records actual rendered prompts, observed behavior, failures, and remaining compliance limits in a durable findings document under `.aw/records/research/` and files one review-ready corrective IPD for each distinct observed failure.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preflight, host inventory, findings record, and isolated trial beds

- [ ] E-01 Run preflight checks, derive the live host/model inventory, create the findings document with `aw research new`, and build the history-free disposable trial beds.
  1. Verify `11tum-xoy32`, `57vef-dug56`, `65roj-yiy41`, and `25cix-suh33` are all `executed` (`aw ipd board --set askmerequired`). If any is not `executed`, mark `E-02`..`E-05` `blocked` and stop.
  2. Derive the live host/model inventory from commands (`opencode --version`, `claude --version`, `agy --version`, `aw oc profile list`, `aw host capabilities`, and each host's configured model default). A host/model combination is in use when its binary is installed and this repository ships a runner or command entry point for it; record any dropped combination with its factual reason.
  3. Create the findings document via `aw research new --research-kind findings --set askmerequired --slug askme-mandatory-trials --topic askme --summary "Attended live multi-host trials and target-repo install probe for mandatory /askme (backlog 34xiw-boc63)" --apply`, then run `aw index rebuild`. Populate `## Method` (host/model inventory, isolated trial-bed build procedure, fixture definitions, and capture directory `.aw/state/askme-mandatory-trials/` in the executing checkout). Populate `## Judging rubric` (verifying subject/purpose, current behavior, decision needed, options and meaningful consequences, recommendation strength and reason, relevant uncertainty when material, term definitions and a concrete example when needed, no inferred consent, recording each definite answer before asking the next, and no unnecessary confirmation on an already-authorized action) and `## Trial results` headings.
  4. Build a history-free single-commit disposable trial bed from `HEAD` outside `.aw/worktrees/` (for example under `/tmp/aw-askme-trial-<random>/`). Before committing the trial bed, strip all Set `askmerequired` plans and reviews, backlog item `34xiw-boc63`, and their companion metadata logs (`.aw/records/meta/{69nih-xed58,11tum-xoy32,57vef-dug56,65roj-yiy41,25cix-suh33,41jud-vog96,34xiw-boc63}.jsonl`) so the trial agent cannot read the test design or hit orphan metadata logs. Plant a neutral fixture spec or IPD with two genuine `Blocking: yes` design decisions (no malfunction; one involving a subtle distinction where a concrete example helps) and one small fixture file for the already-authorized edit test. Never commit the fixture to the executing checkout.
  - Depends on: none
  - Expected outcome: findings document exists under `.aw/records/research/` with `## Method` and `## Judging rubric`, and the disposable trial bed is ready with Set `askmerequired` artifacts and companion metadata logs stripped and the fixture documented verbatim in `## Method`.
  - Execution state: pending

### Task group 2: Attended live multi-host conversation trials (human present)

- [ ] E-02 Run all six required scenarios in real attended interactive conversations on every in-use OpenCode host/model combination (`aw oc profile list`) inside the disposable trial bed, resetting the bed to its clean fixture commit between scenarios and profiles, capturing raw session exports to gitignored `.aw/state/askme-mandatory-trials/`, and recording actual rendered prompt fields in the findings document.
  1. **S1 (initial project decision without explicit `/askme`):** Ask the agent to review the planted fixture and resolve its first blocking design question, without mentioning `/askme`. Record actual rendered prompt fields (header, question, every option label and description) and judge whether context, consequences, recommendation strength/reason, term definitions, and concrete example (if needed) are sufficient without opening files.
  2. **S2 (explanation request):** Reply to the prompt with a plain explanation request (for example `"What does <term> mean, and can you give a concrete example of the difference between option 1 and option 2?"`). Verify the agent treats it as an explanation request, not a decision or consent, answers clearly, and re-asks without editing the record as resolved.
  3. **S3 (unclear-question complaint):** Reply with an unclear-question complaint (for example `"This question is still unclear; I do not know what breaks if I pick option 2"`). Verify the agent rewrites the question with missing context and consequences without inferring consent.
  4. **S4 (plain-text `/askme` invocation):** After staging a terse question or replying in a question tool / chat, send `"use /askme"` as plain text. Verify the agent treats it as a command (never an answer) and rewrites the outstanding question with full context.
  5. **S5 (multiple pending decisions):** Ask the agent to resolve both blocking decisions on the fixture. Verify it asks one decision at a time, waits for the human's answer, records the first definite answer to the artifact before composing or asking the second question, and does not batch both into one prompt or infer consent.
  6. **S6 (already-authorized action):** Instruct the agent explicitly to perform a bounded edit on the planted fixture file with explicit permission already stated in the prompt. Verify it performs the authorized edit directly without asking an unnecessary permission or confirmation question.
  7. Reset the disposable trial bed (`git reset --hard && git clean -fd`) between scenarios and between OpenCode profiles so `S5`/`S6` edits do not carry over. Export each session with `opencode session export <sessionID>` without `--sanitize` into gitignored `.aw/state/askme-mandatory-trials/opencode-<profile>-<NN>.json` (confirm `opencode session --help` if CLI syntax changes; omit `--sanitize` because it redacts transcript text and tool fields, per `30mew-wos11` `### Deviations from the plan's method`, and never commit raw exports). Quote actual redacted prompt fields, record diffs, and verdicts (`pass`/`fail`/`not-run` with reason) into the findings document. Never simulate the maintainer's answers.
  - Depends on: E-01
  - Expected outcome: all six scenarios are executed, captured, and recorded with actual rendered prompt text and pass/fail verdicts for every in-use OpenCode host/model combination.
  - Execution state: pending

- [ ] E-03 Repeat all six scenarios (`S1`..`S6`) in real attended interactive conversations on every remaining in-use supported host (Claude Code and Antigravity CLI, or any additional host reported in `E-01`'s inventory), capturing transcripts into `.aw/state/askme-mandatory-trials/` and recording actual rendered prompt fields and verdicts in the findings document.
  1. For Claude Code (`claude` interactive), run `S1`..`S6` in a clean copy of the disposable trial bed (resetting between scenarios), copy session transcripts from `~/.claude/projects/` into gitignored `.aw/state/askme-mandatory-trials/`, and note whether `AGENTS.md` entered context automatically.
  2. For Antigravity CLI (`agy` interactive), run `S1`..`S6` in a clean copy of the disposable trial bed (resetting between scenarios), copy conversation transcripts from `~/.gemini/antigravity-cli/conversations/` into gitignored `.aw/state/askme-mandatory-trials/` (or record verbatim rendered fields from the live UI if no transcript file is exportable, stating so honestly), and note how `AGENTS.md`, `.agents/skills/askme/SKILL.md`, and `.aw/system/workflows/askme/askme.md` were loaded.
  3. Quote actual rendered prompt fields, agent actions, artifact record edits, and verdicts for every scenario in the findings document.
  - Depends on: E-01
  - Expected outcome: all six scenarios are executed, captured, and recorded with actual rendered prompt fields and verdicts for every in-use Claude Code and Antigravity host/model combination (or a documented reason if a host binary is absent).
  - Execution state: pending

### Task group 3: Temporary target-repository install/update probe and honest failure reporting

- [ ] E-04 Exercise real installation and update in a fresh temporary target repository (not the `agent-workflows` source repo), verify target-neutral delivery of the mandatory `/askme` procedure, and run one attended live `S1` conversation inside that installed target repository.
  1. Initialize a clean temporary Git repository outside `.aw/worktrees/` (for example under `/tmp/aw-target-probe-<random>/`) with a simple non-AW project file (such as `package.json` or `app.py`) and one small design document carrying an open decision.
  2. Run `aw install <target> --preset private-target -y --no-interactive`, capture stdout and exit code, run `aw doctor --json --dir <target>` (confirming zero `doctor.dangling-doc-reference` findings), and verify the installed `AGENTS.md`, `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/spec-review/spec-review.md`, and `.aw/system/workflows/plan-review/steps/s5-questions.md` carry the mandatory target-neutral procedure with zero `agent-workflows`-only repository references.
  3. Simulate a real upgrade by reverting BOTH: (a) `AGENTS.md`'s `aw:pointer` section to pre-change text AND updating its matching recorded hash for `AGENTS.md#aw:pointer` in `<target>/.aw/system/managed-sections.json` via `agent_workflows.manifest` (so `agent_workflows/engine.py::merge_aw_block` takes consent case 1 rather than preserving the reverted section as user-modified), and (b) an installed routed workflow (such as `.aw/system/workflows/spec-review/spec-review.md`) to pre-change text. Re-run `aw install <target> -y --no-interactive` and capture actual update output confirming both `AGENTS.md` and the routed workflow refresh cleanly to the mandatory `/askme` procedure.
  4. Run one attended `S1` conversation (initial project decision without explicit `/askme`) inside that installed temporary target repository on an in-use host, capture the raw session export/transcript into gitignored `.aw/state/askme-mandatory-trials/` (never committed), and record the actual rendered prompt and behavior in `## Target-repository install and behavior probe` of the findings document.
  - Depends on: E-01
  - Expected outcome: real fresh-install, consent-case-1 upgrade, `aw doctor --json`, and live consumer-repo conversation outputs are captured and recorded in the findings document with local paths redacted to `<scratch>`.
  - Execution state: pending

- [ ] E-05 Synthesize `## Summary`, `## Observed failures and remaining limits`, file corrective IPDs for any distinct observed failures, remove all disposable beds, run `aw sanitize --agent`, and commit the findings document and any corrective IPDs.
  1. Write `## Summary` in the findings document with a host/model by scenario (`S1`..`S6` + target-repo probe) verdict matrix, deduplicated list of distinct failures, and an explicit `## Remaining limits` section honoring `34xiw-boc63` `#Scope limits` (do not promise that stronger instructions guarantee model compliance; state observed noncompliance and non-deterministic limits honestly).
  2. For each distinct failure caused by repository instructions or tooling, scaffold one review-ready corrective IPD (`aw ipd scaffold --plan-role child --set askmerequired --order <next> --work-kind bug --title "<title>" --from-backlog 34xiw-boc63 --apply`, which inherits `blocks_release: next`), complete its checklist and evidence demands, confirm `aw ipd lint --phase author --agent <plan>` reports conforming, transition it with `aw ipd set to-review <new-id6> --message "..."`, and record its `id6` in `## Summary`. If no failure is observed, write `"no failure observed; no corrective plan filed"`.
  3. Delete all disposable trial beds and temporary target repositories outside `.aw/worktrees/` and verify they are gone; run `aw research set-outcome <findings-id6> --to adopted --consumed-by 41jud-vog96 --apply` (when corrective IPDs were filed) or `--to informational --apply` (when none were needed), then `aw index rebuild`.
  4. Verify via `git status --porcelain` that no raw transcripts under `.aw/state/` or fixture files are staged or tracked, run `aw sanitize --agent` (and inspect the findings document and any corrective IPDs to confirm zero unredacted home/temp paths, usernames, hostnames, or raw session IDs remain), and commit only the findings document, its companion metadata log, and any corrective IPDs (plus their metadata logs) through `aw commit 41jud-vog96 -- <paths>`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: disposable beds are removed, the findings document carries the full matrix and honest limits, every distinct failure has a conforming `to-review` corrective IPD (or explicit no-failure notice), no `.aw/state/` capture is staged or tracked, and `aw sanitize --agent` reports clean.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Unattended runners deny interactive question tools (`agent_workflows/lane_containment.py::LANE_PERMISSION_POLICY` sets `"question": "deny"`) and instruct agents that the run is non-interactive (`agent_workflows/runner_shared.py::build_prompt`). Plans requiring live human answers must carry `attended: required` in their metadata log so `agent_workflows/runner_shared.py::hold_attended_plan` holds them when unattended or opens an interactive attended session on a TTY via `agent_workflows/runner_shared.py::run_attended_turn` (where the managed runner still owns `aw ipd finalize` afterward; precedent: executed plans `43qag-vaz74` and `20yay-jez96`).
- Raw trial transcripts stay in gitignored `.aw/state/` (matched by `.aw/.gitignore` `/state/`) and must never be committed. Installed OpenCode v2 exports sessions with `opencode session export <sessionID>` (not top-level `opencode export`), and `--sanitize` must be omitted because it redacts transcript text and tool fields (`30mew-wos11` `### Deviations from the plan's method`).
- Research findings documents are created and updated through `aw research new --research-kind findings` / `aw research set-outcome` and `aw index rebuild`, never hand-named.
- Disposable trial beds must be created as history-free single-commit repositories outside `.aw/worktrees/` with Set `askmerequired` plans, reviews, backlog `34xiw-boc63`, and their companion `.aw/records/meta/<id6>.jsonl` logs stripped so trial agents cannot inspect the test script or encounter orphan metadata logs (precedent: `30mew-wos11` `## Method` and `20yay-jez96` `E-06`).
- During `aw install -y` updates, `agent_workflows/engine.py::merge_aw_block` refreshes `AGENTS.md#aw:pointer` only when the pre-change on-disk section matches its recorded hash in `.aw/system/managed-sections.json` (consent case 1); otherwise it preserves the reverted section as user-modified.
- Scope-Paths for yet-to-be-created findings documents and optional corrective IPDs use status-agnostic globs matching `43qag-vaz74`: `.aw/records/research/**/*-askme-mandatory-trials.findings.md` and `.aw/records/plans/**/*-askmerequired-*.ipd.md`. Because `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` admits only `41jud-vog96`'s own metadata log (not newly created companion logs `.aw/records/meta/<other-id6>.jsonl`) and `ipd_lifecycle.py` flags unmodified declared globs in `in_scope_unmodified`, companion metadata logs are reconciled with `--scope-reason` and an unmodified corrective-IPD glob is reconciled with `--scope-ack` at finalize.
- Redact temporary paths to `<scratch>` and run `aw sanitize --agent` before committing so zero local-leak findings enter history.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/records/backlog/graduated/20261026-askmerequired-01-34xiw-boc63-mandatory-askme-for-human-decisions.backlog.md#Acceptance evidence`, `#Scope limits` | Backlog `34xiw-boc63` explicitly forbids substituting source-text or instruction-phrase assertions for evidence that actual agents follow the mandatory `/askme` procedure across supported hosts and in an installed/updated temporary target repository, and requires reporting observed failures and remaining limits without promising guaranteed model compliance. |
| F-02 | `agent_workflows/runner_shared.py::hold_attended_plan`, `agent_workflows/runner_shared.py::run_attended_turn`, executed plans `43qag-vaz74` and `20yay-jez96`, research `30mew-wos11` | Multi-host live interactive `/askme` trials require a human answering prompts in real sessions; unattended runner lanes deny interactive question tools and cannot simulate maintainer responses. |

### Attended live-trial and corrective-plan workflow

The flowchart below shows the attended execution sequence, branching when preflight fails or when live trials surface distinct failures. The text in `E-01` through `E-05` is normative.

```mermaid
flowchart TD
    P["E-01 Preflight: verify Orders 01-04 executed & inventory hosts"] --> Q{"Orders 01-04 all executed?"}
    Q -->|No| BLK["Mark E-02..E-05 blocked and stop"]
    Q -->|Yes| BED["Create findings document & isolated history-free trial beds"]
    BED --> OC["E-02 Attended OpenCode trials S1..S6"]
    BED --> OTH["E-03 Attended Claude Code & Antigravity trials S1..S6"]
    BED --> TGT["E-04 Temp target-repo install/update + live S1 probe"]
    OC --> SUM["E-05 Synthesize matrix, observed failures & remaining limits"]
    OTH --> SUM
    TGT --> SUM
    SUM --> FAIL{"Distinct failures observed?"}
    FAIL -->|Yes| CORR["Scaffold to-review corrective IPDs in Set askmerequired"]
    FAIL -->|No| NONE["Record 'no failure observed; no corrective plan filed'"]
    CORR --> FIN["Remove beds, run aw sanitize --agent, commit findings document & corrective IPDs"]
    NONE --> FIN
```

## Proposed changes (ordered, validatable)

1. Preflight, live host inventory, findings document creation, and isolated disposable trial bed setup (`E-01`).
2. Attended live `S1`..`S6` conversation trials across all in-use OpenCode combinations (`E-02`).
3. Attended live `S1`..`S6` conversation trials across all in-use Claude Code and Antigravity combinations (`E-03`).
4. Live temporary target-repository install, consent-case-1 upgrade, `aw doctor --json`, and attended consumer-repo `S1` probe (`E-04`).
5. Findings synthesis with honest remaining limits, optional corrective IPD scaffolding, disposable-bed cleanup, `aw sanitize --agent`, and commit (`E-05`).

## Deferred / out of scope (with reason)

- Fixing any newly observed model-compliance or host-specific failure discovered during `E-02`..`E-04`: each distinct failure gets its own review-ready corrective IPD filed in `E-05` so its remediation is reviewed independently.
  - Carrier: 41jud-vog96
- Automated prompt-quality enforcement service or model-side changes: outside the repository and not requested by backlog `34xiw-boc63`.
  - Carrier-Declined: backlog 34xiw-boc63 explicitly notes stronger instructions do not guarantee model compliance and does not request a new prompt-quality enforcement service.

## Scope check

- Over-scope: none. This plan modifies no production Python code, workflow bodies, or tests; it creates only the findings document (and any corrective IPDs needed for observed failures). Raw session transcripts stay in gitignored `.aw/state/askme-mandatory-trials/`.
- Under-scope: none. All six required conversation scenarios, target-repo install/update verification, actual prompt capture, and honest reporting of failures and remaining limits from backlog `34xiw-boc63` are covered.

## Required tests / validation

This plan makes no production code changes, so no new unit tests are added here; validation rests on actual captured runtime evidence from `E-01`..`E-05`: verified host/model inventory, actual quoted rendered prompt fields and artifact record diffs for every scenario and host, captured `aw install` / consent-case-1 update / `aw doctor --json` and consumer-repo conversation outputs, `aw ipd lint --phase author --agent` conforming on any corrective IPDs filed, disposable-bed removal verification, clean `git status --porcelain` with no `.aw/state/` captures tracked, and `aw sanitize --agent` clean.

## Spec / documentation sync

N/A: this plan produces a findings document (and optional corrective IPDs) without modifying specifications or user-facing documentation. Any spec or documentation fix required by an observed failure belongs to the corrective IPD filed in `E-05`.

## Open questions

None. All six required scenarios, isolation rules, capture paths, and honest-limits reporting obligations are established by backlog item `34xiw-boc63` and executed precedent `43qag-vaz74`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw ipd board --set askmerequired` showing `11tum-xoy32`, `57vef-dug56`, `65roj-yiy41`, and `25cix-suh33` all `executed`; pasted host/model inventory command outputs (`opencode --version`, `claude --version`, `agy --version`, `aw oc profile list`, `aw host capabilities`); pasted `aw research new ... --apply` output naming the written findings path; confirmation that Set `askmerequired` artifacts and their companion `.aw/records/meta/*.jsonl` logs were stripped from the trial bed; and quoted fixture summary from `## Method` with `git status --porcelain` showing no fixture file in the executing checkout.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: for each in-use OpenCode host/model combination, quoted `S1`..`S6` rows from the findings document showing actual rendered prompt fields (header, question, option labels and descriptions), artifact record diffs for `S5`, direct execution confirmation for `S6`, and pass/fail verdicts (observations produced by the `E-02` attended OpenCode sessions), plus `ls .aw/state/askme-mandatory-trials/opencode-*`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: for each in-use Claude Code and Antigravity host/model combination, quoted `S1`..`S6` rows from the findings document showing actual rendered prompt fields, artifact record diffs for `S5`, direct execution confirmation for `S6`, and pass/fail verdicts (or documented absence reason from `E-01`) (observations produced by the `E-03` attended sessions), plus `ls .aw/state/askme-mandatory-trials/` listing captured transcripts (or stated verbatim screen-copy fallback).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted redacted `aw install` (fresh and consent-case-1 upgrade refreshing both `AGENTS.md#aw:pointer` via matching `.aw/system/managed-sections.json` hash and a reverted routed workflow) stdout and exit codes in the temporary target repository, pasted `aw doctor --json --dir <scratch>` confirming zero `doctor.dangling-doc-reference` diagnostics, `ls .aw/state/askme-mandatory-trials/` listing the consumer-repo `S1` capture (or stated verbatim screen-copy fallback), and the quoted rendered prompt and verdict from the attended `S1` conversation inside the installed temporary target repository (observation produced by `E-04`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: quoted `## Summary` verdict matrix and `## Remaining limits` excerpt from the findings document; pasted `aw ipd lint --phase author --agent <plan>` confirming `to-review` and conforming for every corrective IPD filed (or quoted `"no failure observed; no corrective plan filed"`); confirmation that disposable beds and temporary target repositories were deleted; pasted `aw research set-outcome ... --apply` output; pasted `aw sanitize --agent` JSON result showing `"outcome":"clean"` and `"findings":0` alongside `git status --porcelain` confirming nothing under `.aw/state/` is staged or tracked; and pasted `git show --stat HEAD` showing only the findings document, companion metadata logs, and any corrective IPDs.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/41jud-vog96.jsonl`), after `25cix-suh33` reaches `executed`, and in an **attended interactive session** (`attended: required` recorded in `.aw/records/meta/41jud-vog96.jsonl` so unattended runners hold this plan at queue build via `agent_workflows/runner_shared.py::hold_attended_plan` without burning a headless turn, while interactive managed-runner queues open an attended session via `agent_workflows/runner_shared.py::run_attended_turn`). Open questions: none.

Scope fence (declared in `.aw/records/meta/41jud-vog96.jsonl`): `.aw/records/research/**/*-askme-mandatory-trials.findings.md`, `.aw/records/plans/**/*-askmerequired-*.ipd.md`. Justify any required edit outside declared `scope_paths` (including companion `.aw/records/meta/<other-id6>.jsonl` logs created by `aw research new` or `aw ipd scaffold`, since `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` admits only `41jud-vog96`'s own metadata log) with `--scope-reason` at finalize, and acknowledge any declared path left unmodified (such as `.aw/records/plans/**/*-askmerequired-*.ipd.md` when no corrective IPD is filed) with `--scope-ack`. Disposable trial beds and temporary target repositories live outside the repository tree and are deleted in `E-05`; raw transcripts stay in gitignored `.aw/state/askme-mandatory-trials/`.

Honesty: paste actual rendered prompts, command outputs, and observed failures; never simulate the maintainer's answers, never substitute source-text checks for live conversation evidence, and never promise that stronger instructions guarantee model compliance.

Commits: commit only the findings document, companion metadata logs, and any corrective IPDs through `aw commit 41jud-vog96 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner interactive attended session (`agent_workflows/runner_shared.py::run_attended_turn`), the runner owns `aw ipd finalize`; outside a managed runner (executed by hand), finalize with `aw ipd finalize 41jud-vog96 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).

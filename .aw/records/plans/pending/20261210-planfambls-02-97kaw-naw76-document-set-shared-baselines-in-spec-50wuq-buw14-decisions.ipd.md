---
id: 97kaw-naw76
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/97kaw-naw76.jsonl; use `aw show 97kaw-naw76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document Set-shared baselines in spec 50wuq-buw14, DECISIONS.md, and plans README

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 2 of graduated backlog item `19doz-tev11` (`.aw/records/backlog/graduated/20261124-planfambls-01-19doz-tev11-plan-family-baselines-kept-under-gitignored-aw-sta.backlog.md`) after prerequisite child `65raf-qok76` lands. Amend specification `50wuq-buw14` Section R5 (`R5.8`), record the architectural decision in `DECISIONS.md`, add author guidance to `.aw/records/plans/README.md`, and run whole-Set validation so plan authors and reviewers adopt `.aw/state/set-baselines/<set_id>/` instead of unshared `.aw/state/<id6>/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Specification, decision record, and author documentation

- [ ] E-01 Amend `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` Section R5 by adding `R5.8` for Set-shared baselines, and record the amendment note via `aw specs note 50wuq-buw14`.
  - Depends on: none
  - Expected outcome: Specification `50wuq-buw14` Section R5 includes `R5.8` accurately describing the implemented Set-shared baselines contract from `65raf-qok76`: lane-relative path `.aw/state/set-baselines/<set_id>/`, repository control-state home via `ipd_lifecycle.control_state_dir`, two-phase read-only `0444` staging with `.aw/state/set-baselines-staged.json` (including retry preservation of worker-modified and worker-created files and manifest/symlink guards), write-once promotion across all three execute integration paths (`execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`) with `.aw/state/set-baselines-promoted.json`, preservation of unpromoted/modified/conflicting baselines in `inventory_lane`, `aw work begin` staging parity, and pure-ASCII R1.1/R1.3 prompt compliance. `aw show 50wuq-buw14 --history` records the `aw specs note` entry and `aw specs check` passes.
  - Execution state: pending

- [ ] E-02 Append the architectural decision entry to `DECISIONS.md` using the next sequential `### D<NNN>.` heading after the current final entry (`D178` at authoring time).
  - Depends on: E-01
  - Expected outcome: `DECISIONS.md` records why Set-shared baselines live in a gitignored lane-shared home under `control_state_dir(repo, "set-baselines", set_id)` rather than git-tracked files (citing `DECISIONS.md` D92 leak containment, `.aw/.gitignore` record-sweep collision avoidance, git history bloat, and specification `50wuq-buw14` R5.1/R5.2/R5.5/R5.8), names the implemented contract from `65raf-qok76`, and uses no em or en dashes in user-facing prose.
  - Execution state: pending

- [ ] E-03 Add a `### Set-shared baselines across isolated lanes` subsection to `.aw/records/plans/README.md` guiding plan authors to store cross-plan family baselines under `.aw/state/set-baselines/<set_id>/`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/plans/README.md` explains how earlier plans write shared baselines under `.aw/state/set-baselines/<set_id>/`, how integration promotes new files write-once to the Set's shared home, how later lanes receive them read-only (`0444`) automatically (in runners and `aw work begin`), when to use Set-shared baselines versus explicit `local_inputs`, and why unshared `.aw/state/<id6>/` paths must not be used for cross-plan comparisons.
  - Execution state: pending

### Task group 2: Whole-Set validation and scoped commit

- [ ] E-04 Run whole-Set validation across the Set's targeted test modules, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, then commit path-scoped through `aw commit 97kaw-naw76 --scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14" -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass, and the commit contains only the three declared `Scope-Paths` plus `.aw/records/meta/50wuq-buw14.jsonl` (justified with `--scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14"`).
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Implemented-spec amendment convention (`44mew-din18`, `76dar-zut26`)**: Amending an `implemented` specification appends a dated requirement or addendum citing the implementing Set and plan IDs, records a metadata note with `aw specs note <spec-id6> --message ...`, and never re-statuses the spec. Under `76hik-sih74` Section 2.5c, unattended execution of a plan that edits an implemented spec may require `--ack-spec-edits <justification>`.
- **Sequential decision numbering (`DECISIONS.md`)**: Decisions end at `### D178.` at authoring time (`2026-12-10`). Because a concurrent plan could append a decision before this child executes, `E-02` allocates the next sequential `### D<NNN>.` number after the final heading present in `DECISIONS.md` at execution time.
- **Technical writing and dash rules (`.aw/system/workflows/technical-writing/technical-writing.md`, `GEMINI.md` Rule 3)**: User-facing documentation (`DECISIONS.md`, `.aw/records/plans/README.md`, and specifications) must use plain hyphens, colons, or parentheses instead of em or en dashes, and must describe only implemented behavior verified against `65raf-qok76` (`GUIDING_PRINCIPLES.md` P2).

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Lane containment spec (`.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`) | Section R5 ends at `R5.7` (covering sealed input manifests, link independence, attachments, clean-base checks, and retention), with no requirement governing Set-shared baselines across isolated lanes. | Add `R5.8` describing the implemented Set-shared baselines staging, write-once integration promotion, retention preservation, and clean-delta routing contract, and log the amendment with `aw specs note 50wuq-buw14`. |
| Decision log (`DECISIONS.md`) | Records `D92` (leak containment for `.aw/state/`) and `D176` addendum (main-checkout opt-in and `local_inputs`), with no decision recording why plan-family baselines use a gitignored Set-shared home rather than git-tracked files. | Append the next sequential `### D<NNN>.` decision entry recording the choice, rationale, rejected alternative (git-tracked baselines), and applied modules. |
| Plan author guide (`.aw/records/plans/README.md`) | Documents `local_inputs` and `main_checkout: required` under `### Transitioning status and updating fields`, with no guidance on where multi-plan Sets store cross-plan comparison baselines. | Add `### Set-shared baselines across isolated lanes` explaining `.aw/state/set-baselines/<set_id>/` and contrasting it with `local_inputs` and unshared `.aw/state/<id6>/`. |

## Proposed changes (ordered, validatable)

### Documentation alignment relationships

The entity-relationship diagram below shows how the three documentation targets align with the implemented behavior delivered by prerequisite child `65raf-qok76`. The detailed changes below and `E-01` through `E-04` are normative.

```mermaid
erDiagram
    PLAN_65RAF_QOK76 ||--|| SPEC_50WUQ_BUW14 : "normatively documented in R5.8 of"
    PLAN_65RAF_QOK76 ||--|| DECISIONS_MD : "architectural rationale recorded in"
    PLAN_65RAF_QOK76 ||--|| PLANS_README : "author workflow documented in"
```

### Detailed changes

1. **`.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` (`E-01`)**:
   - Verify the exact symbol names, manifest paths, refusal codes, and behavior landed by `65raf-qok76` in `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, and `agent_workflows/work_cmd.py`.
   - Add requirement `R5.8` under `### R5. Lane inputs and retention` (dated, citing backlog `19doz-tev11`, Set `planfambls`, and plans `65raf-qok76` and `97kaw-naw76`) specifying:
     - Lane-relative shared directory `.aw/state/set-baselines/<set_id>/` backed by `ipd_lifecycle.control_state_dir(repo, "set-baselines", set_id)`.
     - Two-phase pre-launch copy staging (`stage_set_baselines`, mode `0444`, link-independent per `R5.2`, manifest `.aw/state/set-baselines-staged.json`, strict `.aw/state/set-baselines/<valid_set_id>/` manifest key validation and manifest/ancestor symlink checks, retry-safe preservation of both worker-modified pre-staged files and worker-created files omitted from the staged manifest, fail-closed `set-baselines-stage-failed` with empty-lane teardown on invalid shared-store entries, and `aw work begin` staging parity with empty-worktree cleanup on exit `2`).
     - Pure-ASCII lane-relative prompt guidance (`## Shared Set baselines`) emitted only for isolated turns (`R1.1`, `R1.3`).
     - Post-integration write-once promotion across all three isolated-lane execute integration paths (`execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`, with repo-scoped context and surfaced conflict warnings in `reintegrate_lane`), serialized under a per-Set lock, manifest `.aw/state/set-baselines-promoted.json`, idempotent on identical SHA-256, non-overwriting conflict refusal, and never promoted from failed or unintegrated lanes.
     - Teardown accounting (`driver_written_lane_paths` and `inventory_lane`) allowing clean teardown once promoted while rejecting tampered manifest keys outside `.aw/state/set-baselines/<valid_set_id>/` and preserving unpromoted, modified, or conflicting Set baselines as `unknown_untracked`.
   - Run `aw specs note 50wuq-buw14 --message "Amended Section R5 with R5.8 for Set-shared baselines (backlog 19doz-tev11, Set planfambls, plans 65raf-qok76 and 97kaw-naw76)."` and verify with `aw specs check`.

2. **`DECISIONS.md` (`E-02`)**:
   - Inspect the final `### D<NNN>.` heading in `DECISIONS.md` and append the next sequential entry (`### D<NNN>. Set-shared baselines use a gitignored lane-shared home under control_state_dir`).
   - State the context (historical `metastore` baseline rebuilds in `51pen-dov24`, `60cix-dum52`, and `65fan-nod14` when `87gaf-tes26`'s `.aw/state/65fan-nod14/` baselines were absent from later isolated lanes), the decision (Set-scoped staging and write-once integration promotion under `control_state_dir(repo, "set-baselines", set_id)`), the rejected alternative (committing ephemeral baseline dumps to git history, rejected for D92 leak containment, `.aw/.gitignore` record-sweep collision safety, and permanent git bloat), and the applied files.

3. **`.aw/records/plans/README.md` (`E-03`)**:
   - Add a `### Set-shared baselines across isolated lanes` subsection after `### Transitioning status and updating fields` explaining:
     - Store baselines that later plans in the same Set must compare against under `.aw/state/set-baselines/<set_id>/` (for example `.aw/state/set-baselines/<set_id>/<producer-id6>/...`), never under unshared `.aw/state/<id6>/`.
     - Explain the automatic lifecycle (pre-staged read-only `0444` on launch in runners and `aw work begin`; new files promoted write-once on successful direct, deferred, or reintegrated merge to `main`; failed lanes never promote; conflicting files preserve the lane instead of overwriting prior baselines; plans in main-checkout mode with `main_checkout: required` and `attended: required` skip lane staging).
     - Contrast with `local_inputs` (use `local_inputs` for pre-existing main-checkout files outside the Set baseline store; use `.aw/state/set-baselines/<set_id>/` for producer-to-consumer baselines created within a Set).

4. **Whole-Set validation (`E-04`)**:
   - Run targeted tests (`tests/test_set_baselines.py`, `tests/test_lane_local_inputs.py`, `tests/test_lane_prompt_purity.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_runner_shared.py`), bare `python3 -m pytest`, `aw specs check`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan.
   - Commit via `aw commit 97kaw-naw76 --scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14" -- .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md .aw/records/meta/50wuq-buw14.jsonl DECISIONS.md .aw/records/plans/README.md`.

## Deferred / out of scope (with reason)

- Runtime implementation of Set-shared baseline staging, promotion, retention accounting, runner wiring, `aw work begin` parity, and behavioral tests: owned by prerequisite child `65raf-qok76` (Order 01).
  - Carrier: 65raf-qok76
  - Carrier-Evidence: .aw/records/plans/executed/20261210-planfambls-01-65raf-qok76-implement-set-shared-baselines-staging-integration-promotion.ipd.md
- Retroactively editing historical executed `metastore` plans (`87gaf-tes26`, `51pen-dov24`, `60cix-dum52`, `65fan-nod14`): declined because executed plans are immutable historical records.
  - Carrier-Declined: executed plans are immutable historical records under `.aw/system/workflows/technical-writing/technical-writing.md` ("Preserve the record") and repository lifecycle policy.

## Scope check

- Over-scope: none; edits stay within `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`, `DECISIONS.md`, and `.aw/records/plans/README.md` (plus `.aw/records/meta/50wuq-buw14.jsonl` written by `aw specs note 50wuq-buw14`, reconciled via `--scope-reason`).
- Under-scope: none. Every documentation, specification, decision-log, and whole-Set validation requirement for Set `planfambls` is covered here once `65raf-qok76` executes.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`
2. `python3 -m pytest` (bare core suite)
3. `aw specs check`, `aw check all --agent`, and `aw sanitize --agent`
4. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md`

## Spec / documentation sync

This plan performs the specification and documentation sync for Set `planfambls`, updating `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`, `DECISIONS.md`, and `.aw/records/plans/README.md`.

## Open questions

None. All specification, decision, and author-guide content follows directly from the implemented contract in prerequisite child `65raf-qok76` and existing repository conventions in `DECISIONS.md` and `.aw/records/plans/README.md`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` showing `R5.8`, the tail of `aw show 50wuq-buw14 --history` confirming the `aw specs note` entry, and passing `aw specs check` output.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- DECISIONS.md` showing the new sequential `### D<NNN>.` entry and confirming zero em or en dashes in the added lines.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/records/plans/README.md` showing `### Set-shared baselines across isolated lanes` and confirming zero em or en dashes in the added lines.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md`, and `git show --stat` of the `aw commit 97kaw-naw76` commit.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/97kaw-naw76.jsonl`) and after prerequisite child `65raf-qok76` reaches `executed`. Because this plan edits implemented specification `50wuq-buw14`, unattended runner execution may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Scope fence (declared in `.aw/records/meta/97kaw-naw76.jsonl`): `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`, `DECISIONS.md`, `.aw/records/plans/README.md`. Justify `.aw/records/meta/50wuq-buw14.jsonl` (updated by `aw specs note 50wuq-buw14`) and any other needed path outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output and diffs into `V-01` through `V-04`; never claim a check passed without running it.

Commits: commit only scoped changes through `aw commit 97kaw-naw76 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 97kaw-naw76 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.

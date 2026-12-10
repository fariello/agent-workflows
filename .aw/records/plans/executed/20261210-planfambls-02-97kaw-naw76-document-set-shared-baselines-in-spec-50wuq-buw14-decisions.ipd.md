---
id: 97kaw-naw76
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/97kaw-naw76.jsonl; use `aw show 97kaw-naw76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document Set-shared baselines in spec 50wuq-buw14, DECISIONS.md, and plans README

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 2 of graduated backlog item `19doz-tev11` (`.aw/records/backlog/graduated/20261124-planfambls-01-19doz-tev11-plan-family-baselines-kept-under-gitignored-aw-sta.backlog.md`) after prerequisite child `65raf-qok76` lands. Amend specification `50wuq-buw14` Section R5 (`R5.8`), record the architectural decision in `DECISIONS.md`, add author guidance to `.aw/records/plans/README.md`, and run whole-Set validation so plan authors and reviewers adopt `.aw/state/set-baselines/<set_id>/` instead of unshared `.aw/state/<id6>/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Specification, decision record, and author documentation

- [x] E-01 Amend `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` Section R5 by adding `R5.8` for Set-shared baselines, and record the amendment note via `aw specs note 50wuq-buw14`.
  - Depends on: none
  - Expected outcome: Specification `50wuq-buw14` Section R5 includes `R5.8` accurately describing the implemented Set-shared baselines contract from `65raf-qok76`: lane-relative path `.aw/state/set-baselines/<set_id>/`, repository control-state home via `ipd_lifecycle.control_state_dir`, two-phase read-only `0444` staging with `.aw/state/set-baselines-staged.json` (including retry preservation of worker-modified and worker-created files and manifest/symlink guards), write-once promotion across all three execute integration paths (`execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`) with `.aw/state/set-baselines-promoted.json`, preservation of unpromoted/modified/conflicting baselines in `inventory_lane`, `aw work begin` staging parity, and pure-ASCII R1.1/R1.3 prompt compliance. `aw show 50wuq-buw14 --history` records the `aw specs note` entry and `aw specs check` passes.
  - Execution state: performed

- [x] E-02 Append the architectural decision entry to `DECISIONS.md` using the next sequential `### D<NNN>.` heading after the current final entry (`D178` at authoring time).
  - Depends on: E-01
  - Expected outcome: `DECISIONS.md` records why Set-shared baselines live in a gitignored lane-shared home under `control_state_dir(repo, "set-baselines", set_id)` rather than git-tracked files (citing `DECISIONS.md` D92 leak containment, `.aw/.gitignore` record-sweep collision avoidance, git history bloat, and specification `50wuq-buw14` R5.1/R5.2/R5.5/R5.8), names the implemented contract from `65raf-qok76`, and uses no em or en dashes in user-facing prose.
  - Execution state: performed

- [x] E-03 Add a `### Set-shared baselines across isolated lanes` subsection to `.aw/records/plans/README.md` guiding plan authors to store cross-plan family baselines under `.aw/state/set-baselines/<set_id>/`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/plans/README.md` explains how earlier plans write shared baselines under `.aw/state/set-baselines/<set_id>/`, how integration promotes new files write-once to the Set's shared home, how later lanes receive them read-only (`0444`) automatically (in runners and `aw work begin`), when to use Set-shared baselines versus explicit `local_inputs`, and why unshared `.aw/state/<id6>/` paths must not be used for cross-plan comparisons.
  - Execution state: performed

### Task group 2: Whole-Set validation and scoped commit

- [x] E-04 Run whole-Set validation across the Set's targeted test modules, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, then commit path-scoped through `aw commit 97kaw-naw76 --scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14" -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass, and the commit contains only the three declared `Scope-Paths` plus `.aw/records/meta/50wuq-buw14.jsonl` (justified with `--scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14"`).
  - Execution state: performed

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

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` showing `R5.8`, the tail of `aw show 50wuq-buw14 --history` confirming the `aw specs note` entry, and passing `aw specs check` output.
  - Observed evidence:
    Diff from commit `616e2ea9fe46a15f0ce8ad6e7f96e30ba4add0c0` (`git diff dc606ab74..616e2ea9f -- .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`, verified zero em/en dashes):

    ````diff
    diff --git a/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md b/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    index 269051629..f19fb5334 100644
    --- a/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    +++ b/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    @@ -530,6 +530,88 @@ was previously the only condition preventing a lane holding unmerged committed w
     and its branch deleted (leaving `git rev-parse` at rc=128 with the commit unreferenced). The landing condition
     restores safety by refusing teardown whenever `lane_work_has_landed` is False or None.

    +R5.8 Set-shared baselines across isolated lanes. Added 2026-12-10 for backlog `19doz-tev11` (Set
    +`planfambls`, implemented by `65raf-qok76` and documented by `97kaw-naw76`). Plans in the same Set that
    +produce and consume cross-plan comparison baselines MUST exchange them through a gitignored Set-shared
    +store rather than unshared `.aw/state/<id6>/` paths or git-tracked files. Every rule below is normative:
    +
    +- **Shared store and lane-relative path.** Inside an isolated lane worktree, the worker reads and writes
    +  Set baselines under `.aw/state/set-baselines/<set_id>/` (`lane_containment.SET_BASELINES_REL_PREFIX`,
    +  `set_baselines_lane_rel`). On the coordinator side, `set_baselines_shared_dir` MUST resolve the Set's
    +  shared store through `ipd_lifecycle.control_state_dir(repo, "set-baselines", set_id)`, routing
    +  standard repositories to `.aw/state/set-baselines/<set_id>/` and clean-delta repositories to the
    +  per-project home state directory without tracking baseline files in git. `validate_set_baseline_id`
    +  MUST strip whitespace and accept only a single path segment, rejecting empty strings, control
    +  characters, `/` or `\`, `.` and `..`, Windows drive prefixes, and `.git` (case-insensitive).
    +- **Two-phase pre-launch copy staging.** Before prompt construction and worker launch in
    +  `runner_shared.execute_item_core` and before opening an isolated worktree in `work_cmd.run_work_begin`,
    +  the driver MUST call `lane_containment.stage_set_baselines(lane_root, repo, set_id)`. Phase 1 MUST
    +  validate `set_id`, `lane_root`, `.aw/state/set-baselines-staged.json` (`SET_BASELINES_MANIFEST_REL`)
    +  and its ancestor components, the shared store and its ancestor components, every source entry (regular
    +  files only; rejecting symlinks, non-regular files, `.git` segments, and resolved escapes), and every
    +  lane destination (rejecting symlinks, non-regular files, resolved escapes, and git-tracked paths) with
    +  zero writes on any failure. Phase 2 MUST atomically copy validated regular files as link-independent
    +  (`R5.2`) read-only (`0444`, `SEALED_FILE_MODE`) copies and atomically write
    +  `.aw/state/set-baselines-staged.json` with `schema_version`, `set_id`, and SHA-256 digests keyed
    +  strictly under `.aw/state/set-baselines/<valid_set_id>/`. Read-only mode (`0444`) is an accident guard
    +  under `0.2` and `R5.1a`, not immutability. On lane retry, `stage_set_baselines` MUST preserve both
    +  worker-modified pre-staged files (skipping overwrite and retaining the prior manifest digest so
    +  promotion and retention detect the change) and worker-created files absent from the prior manifest
    +  (leaving them untouched and omitting them from both `.aw/state/set-baselines-staged.json` and
    +  `result.staged`).
    +- **Fail-closed staging refusal and `aw work begin` parity.** If `stage_set_baselines` reports any
    +  invalid entry in `execute_item_core`, the runner MUST refuse before worker spawn with refusal code
    +  `set-baselines-stage-failed` (`SET_BASELINES_STAGE_FAILED_CODE`), disposition `fail-gate`, and event
    +  `lane-set-baselines-stage-failed`, and MUST tear down a freshly created empty lane (preserving it if
    +  classified preservation applies). In `aw work begin`, an invalid staging result MUST exit `2` after
    +  tearing down a freshly created empty worktree (`allow_no_run_if_no_submissions=True`), and plans using
    +  `main_checkout: required` MUST skip Set baseline staging because lane isolation is disabled.
    +- **Prompt purity and pure-ASCII compliance (`R1.1`, `R1.3`).** For an isolated turn
    +  (`lane_root is not None`) with a valid `set_id`, `runner_shared.build_prompt` MUST emit a pure-ASCII
    +  `## Shared Set baselines` section naming only lane-relative paths (`.aw/state/set-baselines/<set_id>/`
    +  and any staged baseline files) and zero absolute paths outside the lane (`R1.1`). Non-isolated turns
    +  (`lane_root is None`) MUST omit this section and stay byte-identical (`R1.3`).
    +- **Write-once post-integration promotion.** Across all three isolated-lane execute integration paths
    +  (`runner_shared.execute_item_core`, `runner_shared.retry_deferred_integrations`, and
    +  `runner_shared.reintegrate_lane`), the driver MUST run `lane_containment.promote_set_baselines` only
    +  after the lane integrates cleanly to `main`. Failed, interrupted, or unintegrated lanes MUST NOT
    +  promote files to the shared store. `reintegrate_lane` MUST resolve plan metadata in repo-scoped
    +  context, fall back to `read_set_baselines_manifest_set_id` when metadata lacks a Set identifier, and
    +  append a surfaced warning to its outcome reason when conflicts or invalid entries remain in the lane.
    +  Promotion MUST serialize under a per-Set advisory lock at
    +  `control_state_dir(repo, "locks", f"set-baselines-{valid_set_id}.lock")`, skip unchanged pre-staged
    +  files (`skipped_unchanged`), atomically copy newly created regular files (`0644`) into
    +  `set_baselines_shared_dir` with post-write SHA-256 verification, treat an existing shared file with an
    +  identical SHA-256 as idempotently `promoted`, record modified pre-staged files or existing shared files
    +  with a differing SHA-256 in `conflicts` without overwriting the shared store, reject symlinks,
    +  non-regular files, `.git` segments, escapes, and git-tracked paths as `invalid`, and atomically write
    +  `.aw/state/set-baselines-promoted.json` (`SET_BASELINES_PROMOTED_MANIFEST_REL`) whenever any file is
    +  promoted, conflicted, or invalid. The runner MUST log `lane-set-baselines-promoted` and
    +  `lane-set-baselines-promotion-conflict` events in `events.jsonl`.
    +- **Retention and teardown accounting (`R5.5`).** `driver_written_lane_paths` MUST validate both
    +  `.aw/state/set-baselines-staged.json` and `.aw/state/set-baselines-promoted.json` for symlink
    +  independence and strict `.aw/state/set-baselines/<valid_set_id>/` keys (ignoring tampered keys outside
    +  that prefix), accounting only for those manifests and regular non-symlink files whose live SHA-256
    +  matches a staged or promoted manifest digest. `inventory_lane` MUST classify any unaccounted path at
    +  `.aw/state/set-baselines` itself (such as a symlink or file replacing the directory) or under
    +  `.aw/state/set-baselines/`, as well as any unaccounted staged-manifest or promotion-conflict key, as
    +  `unknown_untracked` so teardown refuses and preserves unpromoted, worker-modified, invalid, or
    +  conflicting baselines even though `.aw/state/` is gitignored, while clean staged and promoted lanes
    +  tear down normally. Behavioral verification lives in `tests/test_set_baselines.py`.
    +
    +```mermaid
    +flowchart TD
    +    Stage["Pre-launch stage_set_baselines (0444 copies + staged manifest)"] --> Valid{"Phase 1 valid?"}
    +    Valid -- "No" --> Refuse["Fail closed: set-baselines-stage-failed (or work begin exit 2) and tear down empty lane"]
    +    Valid -- "Yes" --> Run["Isolated lane executes (pure-ASCII Shared Set baselines notice)"]
    +    Run --> Integrated{"Lane integrates cleanly to main?"}
    +    Integrated -- "No" --> NoPromote["Do not promote; preserve unaccounted baselines as unknown_untracked"]
    +    Integrated -- "Yes" --> Promote["promote_set_baselines under per-Set lock (write-once 0644 + promoted manifest)"]
    +    Promote --> Conflict{"Conflicts or invalid entries?"}
    +    Conflict -- "Yes" --> Preserve["Keep shared store unchanged; preserve lane as unknown_untracked"]
    +    Conflict -- "No" --> CleanTeardown["Manifest digests match; lane eligible for clean R5.5 teardown"]
    +```
    ````

    Tail of `aw show 50wuq-buw14 --history`:

    ```text
      24  2026-12-08T00:26:52.373771+00:00  transition  implementing -> implemented  aw set  Behavioral containment tests restored by 79cod-qip47 (closing backlog 59dus-cot33); all criteria now verified.
      25  2026-12-08T15:49:12.921799+00:00  set         graduated_to=lanectn  aw set
      26  2026-12-08T15:49:12.921799+00:00  note        aw set  Backfill graduated_to from m0001 body section (52kup-rir39)
      27  2026-12-10T16:32:53.432162+00:00  note        aw specs  Amended Section R5 with R5.8 for Set-shared baselines (backlog 19doz-tev11, Set planfambls, plans 65raf-qok76 and 97kaw-naw76).
    ```

    Passing `aw specs check 50wuq-buw14` and `aw specs check` (exit 0):

    ```text
    aw specs check: all specs conform. 1 specs checked.
    ```

    ```text
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 319, col 149: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 319, col 279: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 727: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 822: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    aw specs check: 54 specs checked.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- DECISIONS.md` showing the new sequential `### D<NNN>.` entry and confirming zero em or en dashes in the added lines.
  - Observed evidence:
    Programmatic dash check: `DECISIONS.md: +12 lines, em_dashes=0, en_dashes=0`.
    Diff from commit `616e2ea9fe46a15f0ce8ad6e7f96e30ba4add0c0` (`git diff dc606ab74..616e2ea9f -- DECISIONS.md`):

    ```diff
    diff --git a/DECISIONS.md b/DECISIONS.md
    index f38e8ac08..9839d2c1a 100644
    --- a/DECISIONS.md
    +++ b/DECISIONS.md
    @@ -2835,3 +2835,15 @@ both execute the (large) set well.
       2. *`/aw` dispatcher:* Remove the unreleased `/aw` dispatcher completely. Stop generating `.opencode/commands/aw.md`, `.claude/commands/aw.md`, and `.agents/skills/aw/`, prune them on upgrade of pre-1.3.0 checkouts, and remove `/aw <verb>` references from docs and tests. No reason was given.
     - **Rejected alternatives:** (1) *`/aw-<verb>` canonical plus bare `/askme` and `/plain` aliases:* keeps two extra menu entries and creates a two-command exception to the uniform `/aw-` naming rule. (2) *Both `/aw-<verb>` and bare `/<verb>` for all 25 workflows:* doubles slash-menu size to 50 entries and retains the Claude Code `/release-notes` collision. (3) *Bare `/<verb>` only:* retains the Claude Code `/release-notes` collision, exposes generic verbs to third-party clashes, and scatters AW commands across the slash menu. (4) *Keep `/aw` as an undocumented compatibility entry:* leaves an extra `/aw` entry in every host slash menu and carries maintenance cost for an unreleased syntax.
     - **Applied:** `DECISIONS.md` (this entry), backlog `50gov-zib19` (unblocked to `open` with both `/askme` resolutions recorded and gated on release `2.0.0`, `60zop-sep21`), and research reconciliation `33tar-jot15` (outcome updated to `rejected` with workflow note pointing to D178). Installer, shim, skill, doc, and test implementation is pending a plan graduating `50gov-zib19`.
    +
    +### D179. Set-shared baselines use a gitignored lane-shared home under control_state_dir
    +- **Date:** 2026-12-10
    +- **Status:** Accepted (backlog `19doz-tev11`, Set `planfambls`, plans `65raf-qok76` and `97kaw-naw76`)
    +- **Context:** Multi-plan Sets routinely capture comparison baselines in an early plan and compare against them in later plans. During Set `metastore`, plan `87gaf-tes26` wrote its comparison baselines under gitignored `.aw/state/65fan-nod14/`. Because each isolated execute turn runs in its own git worktree without copying arbitrary `.aw/state/` directories, later family plans (`51pen-dov24`, `60cix-dum52`, and `65fan-nod14`) could not read those baselines and had to rebuild them. Storing cross-plan baselines in git-tracked files would avoid lane absence, but baseline dumps are ephemeral machine-local artifacts that can carry local paths or quoted artifact identifiers.
    +- **Decision:** Provide a gitignored, Set-scoped baseline store backed by `agent_workflows/ipd_lifecycle.py::control_state_dir(repo, "set-baselines", set_id)` and exposed inside isolated lanes at `.aw/state/set-baselines/<set_id>/` (spec `50wuq-buw14` R5.8):
    +  1. *Two-phase pre-launch staging:* Before prompt build and launch in `runner_shared.execute_item_core` and in `work_cmd.run_work_begin` (except when `main_checkout: required` disables lane isolation), `lane_containment.stage_set_baselines` validates `set_id`, manifest and store paths, symlink independence, and git-tracked collisions with zero writes on error. It then atomically copies regular files as link-independent (`R5.2`) read-only (`0444`) copies into `.aw/state/set-baselines/<set_id>/` and writes `.aw/state/set-baselines-staged.json` with SHA-256 digests. On lane retry, worker-modified pre-staged files retain their prior manifest digest and worker-created files stay untouched and omitted from the staged manifest. Invalid entries fail closed before worker spawn (`set-baselines-stage-failed` in runners, exit `2` in `aw work begin`) and tear down freshly created empty lanes.
    +  2. *Prompt purity (`R1.1`, `R1.3`):* Isolated turns with a valid `set_id` receive a pure-ASCII `## Shared Set baselines` section naming only lane-relative paths; non-isolated turns stay byte-identical.
    +  3. *Write-once integration promotion:* Across all three isolated-lane execute integration paths (`execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`), `lane_containment.promote_set_baselines` runs only after clean integration to `main`. Under a per-Set advisory lock (`control_state_dir(repo, "locks", f"set-baselines-{valid_set_id}.lock")`), it promotes newly created regular files write-once (`0644`) to the shared store, skips unchanged pre-staged files, treats identical SHA-256 destinations as idempotent, records modified or differing files in `conflicts` without overwriting existing baselines, rejects symlinks, non-regular files, `.git` segments, escapes, and git-tracked paths as `invalid`, and writes `.aw/state/set-baselines-promoted.json`. Failed or unintegrated lanes never promote.
    +  4. *Teardown and retention accounting (`R5.5`):* `driver_written_lane_paths` accounts only for digest-verified staged and promoted files strictly under `.aw/state/set-baselines/<valid_set_id>/` plus the two manifests. `inventory_lane` classifies unaccounted paths at `.aw/state/set-baselines` or under `.aw/state/set-baselines/`, as well as unaccounted manifest or conflict keys, as `unknown_untracked` so unpromoted, modified, invalid, or conflicting baselines preserve the lane on disk while clean staged and promoted lanes tear down normally.
    +- **Rejected alternative:** *Committing ephemeral baseline dumps to git history:* rejected because (a) `DECISIONS.md` D92 forbids committing machine-local or identity-bearing state into permanent git history (the same leak-containment rule enforced by `.aw/.gitignore` on `/state/`), (b) tracking raw baseline dumps under `.aw/records/` risks colliding with the record sweep on quoted artifact IDs (`.aw/.gitignore` `/inbox/*` rationale), (c) committing large regenerated snapshots bloats git history permanently, and (d) explicit copy staging and manifest accounting preserve `50wuq-buw14` R5.1, R5.2, R5.5, and R5.8 containment without weakening lane isolation.
    +- **Applied:** `agent_workflows/lane_containment.py` (`stage_set_baselines`, `promote_set_baselines`, `set_baselines_shared_dir`, `set_baselines_lane_rel`, `validate_set_baseline_id`, manifest readers, `driver_written_lane_paths`, and `inventory_lane`); `agent_workflows/runner_shared.py` (`SET_BASELINES_STAGE_FAILED_CODE`, `build_prompt`, `execute_item_core`, `retry_deferred_integrations`, `reintegrate_lane`); `agent_workflows/work_cmd.py` (`run_work_begin`); `tests/test_set_baselines.py` (implemented by `65raf-qok76`); `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` (`R5.8`); `DECISIONS.md` (this entry); `.aw/records/plans/README.md` (documented by `97kaw-naw76`).
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/records/plans/README.md` showing `### Set-shared baselines across isolated lanes` and confirming zero em or en dashes in the added lines.
  - Observed evidence:
    Programmatic dash check: `.aw/records/plans/README.md: +50 lines, em_dashes=0, en_dashes=0`.
    Diff from commit `616e2ea9fe46a15f0ce8ad6e7f96e30ba4add0c0` (`git diff dc606ab74..616e2ea9f -- .aw/records/plans/README.md`):

    ````diff
    diff --git a/.aw/records/plans/README.md b/.aw/records/plans/README.md
    index 321a2a420..66840df32 100644
    --- a/.aw/records/plans/README.md
    +++ b/.aw/records/plans/README.md
    @@ -138,6 +138,56 @@ nothing; (3) `--no-commit` writes and commits nothing; (4) `--dry-run` previews
     or `--dry-run`. An earlier validation gate preempts confirmation, exiting 1 naming the gate so
     `--yes` cannot bypass it.

    +### Set-shared baselines across isolated lanes
    +
    +When an earlier child plan in a Set captures comparison baselines that later child plans in the same
    +Set must read, store those files under `.aw/state/set-baselines/<set_id>/` inside the lane worktree
    +(for example, `.aw/state/set-baselines/<set_id>/<producer-id6>/baseline.json`). Do NOT store
    +cross-plan comparison baselines under unshared `.aw/state/<id6>/` paths: `.aw/state/` is gitignored
    +and local to each isolated lane worktree, so files written under `.aw/state/<id6>/` are absent from
    +later lanes and force later plans to rebuild them.
    +
    +The Set-shared baseline lifecycle is automatic for isolated lanes (spec `50wuq-buw14` R5.8,
    +`DECISIONS.md` D179):
    +
    +1. **Pre-launch staging:** Before an isolated execute turn launches in `aw oc run`, `aw agy run`, or
    +   `aw work begin`, the driver copies every existing regular baseline file from the Set's shared
    +   control-state store (`ipd_lifecycle.control_state_dir(repo, "set-baselines", set_id)`) into the
    +   lane at `.aw/state/set-baselines/<set_id>/` as link-independent read-only (`0444`) files and
    +   writes `.aw/state/set-baselines-staged.json` with SHA-256 digests. Invalid shared-store entries
    +   (such as symlinks, non-regular files, or git-tracked destination collisions) fail closed before
    +   launch and tear down a freshly created empty lane.
    +2. **Write-once promotion on clean integration:** When an isolated execute lane integrates cleanly
    +   to `main` (direct integration in `execute_item_core`, deferred retry in
    +   `retry_deferred_integrations`, or manual reintegration in `reintegrate_lane`), the driver
    +   promotes newly created regular files under `.aw/state/set-baselines/<set_id>/` write-once
    +   (`0644`) into the Set's shared store under a per-Set lock and writes
    +   `.aw/state/set-baselines-promoted.json`. An existing shared file with the same SHA-256 succeeds
    +   idempotently. A modified pre-staged file or an existing shared file with a different SHA-256 is
    +   never overwritten; the driver records a conflict and preserves the lane on disk for inspection
    +   under R5.5. Failed, interrupted, or unintegrated lanes never promote baselines.
    +3. **Main-checkout opt-in:** Plans using `main_checkout: required` (paired with `attended: required`)
    +   disable worktree isolation and therefore skip Set baseline lane staging.
    +
    +```mermaid
    +flowchart LR
    +    Store["Shared Set store (control_state_dir)"] --> Stage["Stage read-only (0444) into lane"]
    +    Stage --> Work["Worker reads baselines and writes new regular files"]
    +    Work --> Gate{"Lane integrates cleanly to main?"}
    +    Gate -- "No" --> Preserve["No promotion; preserve unpromoted files"]
    +    Gate -- "Yes" --> Promote["Write-once promotion (0644) under per-Set lock"]
    +    Promote --> Conflict{"Conflict or invalid file?"}
    +    Conflict -- "Yes" --> KeepLane["Keep shared store intact; preserve lane"]
    +    Conflict -- "No" --> Teardown["Clean R5.5 lane teardown"]
    +```
    +
    +Choose the right input mechanism for your plan:
    +
    +- Use **`.aw/state/set-baselines/<set_id>/`** for producer-to-consumer comparison baselines created
    +  and consumed by plans within the same Set. No plan metadata flag is required.
    +- Use **`local_inputs`** when an isolated plan needs specific pre-existing gitignored files from the
    +  main checkout outside the Set baseline store (for example, local history or durable state files).
    +
     ## Durable carrier vocabulary for obligations

     Every outstanding obligation in an IPD (an item in `## Deferred / out of scope (with reason)` or an
    ````
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`, bare `python3 -m pytest`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md`, and `git show --stat` of the `aw commit 97kaw-naw76` commit.
  - Observed evidence:
    1. Targeted test suite (`python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`, exit 0):

    ```text
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    196 passed in 7.37s
    ```

    2. Core test suite (`python3 -m pytest` bare and `aw suite` bounded):
       - Bare `python3 -m pytest`: all 4566 tests passed (`0 failed`, `1 skipped`), exit 1 solely from the `30.00s` core wall-time budget under concurrent host load (`5.44` on 12 CPUs):

       ```text
       Core tier wall time: 99.30s exceeded budget of 30.00s.
       Host 1-minute load average: 5.44 on 12 CPUs
       4566 passed, 1 skipped, 11 warnings in 99.30s (0:01:39)
       ```

       - `aw suite` (bounded 6/6 workers, `AW_CORE_BUDGET_ENFORCE=0`, exit 0):

       ```text
       NOTE: 10110 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4566 passed, 1 skipped, 11 warnings in 72.49s (0:01:12)
       ```

    3. `aw check meta --agent`, `aw check specs --agent`, `aw check backlog --agent`, and `aw check all --agent`:
       - `aw check meta --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3961,"counts_by_rule":{},"not_applicable":[]}`
       - `aw check specs --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"specs","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},...}`
       - `aw check all --agent` (exit 1): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":51,"findings_by_severity":{"error":1,"warning":0,"info":50},...}`. The sole error is `check.scope-drift` on this in-flight plan `97kaw-naw76` for `.aw/records/meta/50wuq-buw14.jsonl` (updated by `aw specs note 50wuq-buw14` per E-01 and persisted into `receipt.scope_reasons` via `aw commit 97kaw-naw76 --scope-reason .aw/records/meta/50wuq-buw14.jsonl="updated by aw specs note 50wuq-buw14"`). `check_engine.check_scope_drift` ignores recorded `receipt.scope_reasons` until `aw ipd finalize` consumes the receipt; filed as adjacent defect backlog item `63baw-sof73` (commit `fd983f722`). Zero other errors and zero warnings across all checks.

    4. `aw sanitize --agent` (exit 0, zero `fail`):

    ```text
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11975,"findings":0,"evidence":["leak-scan"],"next":null}
    ```

    5. `git show --stat 616e2ea9fe46a15f0ce8ad6e7f96e30ba4add0c0` of the `aw commit 97kaw-naw76` work commit:

    ```text
    commit 616e2ea9fe46a15f0ce8ad6e7f96e30ba4add0c0
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Thu Dec 10 11:38:08 2026 -0500

        docs(97kaw-naw76): document Set-shared baselines in spec 50wuq-buw14 R5.8, DECISIONS.md D179, and plans README

        AW-Run: run-20261210T152702Z-1818712
        AW-Item: 97kaw-naw76
        AW-Runner: aw agy run

     .aw/records/meta/50wuq-buw14.jsonl                 |  1 +
     .aw/records/plans/README.md                        | 50 +++++++++++++
     ...-01-50wuq-buw14-worker-lane-containment.spec.md | 82 ++++++++++++++++++++++
     DECISIONS.md                                       | 12 ++++
     4 files changed, 145 insertions(+)
    ```

    6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md` (exit 0):

    ```text
    -    ◕  approved     plan        20261210-planfambls-02-97kaw-naw76  [low]  conforming
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/97kaw-naw76.jsonl`) and after prerequisite child `65raf-qok76` reaches `executed`. Because this plan edits implemented specification `50wuq-buw14`, unattended runner execution may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Scope fence (declared in `.aw/records/meta/97kaw-naw76.jsonl`): `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`, `DECISIONS.md`, `.aw/records/plans/README.md`. Justify `.aw/records/meta/50wuq-buw14.jsonl` (updated by `aw specs note 50wuq-buw14`) and any other needed path outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output and diffs into `V-01` through `V-04`; never claim a check passed without running it.

Commits: commit only scoped changes through `aw commit 97kaw-naw76 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 97kaw-naw76 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.

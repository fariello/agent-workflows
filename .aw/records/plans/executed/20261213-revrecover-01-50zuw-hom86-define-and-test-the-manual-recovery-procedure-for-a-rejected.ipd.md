---
id: 50zuw-hom86
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/50zuw-hom86.jsonl; use `aw show 50zuw-hom86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Define and test the manual recovery procedure for a rejected plan review

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Give operators and agents one written, tested procedure for a plan whose review returned `REJECT - NEEDS REPLAN` or readiness `no-go` when the automatic split does not apply. The procedure covers how to find the review and its reasons, how to classify the case (bounded revision, redesign, split, blocked, or abandonment), and how to replace or retire the plan without losing a release gate, a backlog or spec link, or a downstream prerequisite. Today `.aw/system/workflows/drain/drain.md` Step 4 item 6 says only "revise the plan ... and re-review", and nothing tells an agent what a hand replacement must carry. This plan graduates backlog `89xag-dey90`, uses findings `78vew-rik42`, and does not change the automatic split, which Set `splitcov` (backlog `27nik-res48`) owns.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Recovery procedure

- [x] E-01 Write the recovery procedure as a new shipped workflow body, `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, following `.aw/system/workflows/technical-writing/technical-writing.md`. Before writing, run `aw show 37juk-joh93`, `aw show 60tay-niz17`, `aw show 80wip-kot49`, `aw show 40bas-ted77`, `aw show 99rup-tof18`, and `aw show 93cak-vah64`. Label each behavior below as implemented if its plan, Set orchestrator, or item has reached `executed` or `done` and as proposed otherwise. The file must contain these sections, in this order:
  1. **Scope and labels.** One paragraph. The procedure applies to a pending plan whose newest review verdict is `REJECT - NEEDS REPLAN` or whose readiness is `no-go`, when the automatic split (spec `34var-nim29` Section 10, `review_split.check_split_eligibility`) did not run or refused. Every claim in the file carries one of two labels. **Implemented** means the claim names the test in `tests/test_rejected_review_recovery.py` that demonstrates it. **Proposed** means the claim names the carrier that would build it: backlog `93cak-vah64`, Set `splitcov`, or plan `99rup-tof18`.
  2. **Find the review and its reasons.** List the read-only commands with what each one shows:
     - `aw show <id6> --history`: the `review` events with verdict and readiness.
     - `aw find -t reviews <id6>`: the review record path. Read its `## Round <n>` findings table and the `REPLAN` explanation required by `steps/_findings.md`.
     - `aw show review-decisions <id6>`: decisions the reviewer made on its own authority.
     - `aw ipd recheck-readiness <id6>`: a preview that names each holding condition.
     - `aw show <id6>`: `from_backlog`, `from_spec`, `blocks_release`, and `item_dependencies`.
     - `aw graduation <source-id6>`: other plans or specs linked to the same source.
     - `aw search <id6> --files-with-matches`: dependents and citations, including `executed:<id6>` edges.
  3. **Unavailable records.** When `aw show <id6>` prints `no artifact matched selector` or a cited review, source, or dependent cannot be read, the reader must do four things:
     - record the identifier, the command, and its output as unavailable;
     - not infer that record's contents;
     - not retire, close, or rewrite anything whose safety depends on that record;
     - report the gap to the human.
     The file states that application records `39yif-yiv88`, `72jej-cuz38`, `55yet-heh55`, and `76xex-tum59` (findings `78vew-rik42`) were unavailable when this procedure was written, so the procedure was exercised on fixtures only.
  4. **What does not repair a rejected plan.** Three implemented facts. First, `aw ipd recheck-readiness` refuses while the newest verdict is negative. Second, `aw ipd set approved --by-human` refuses ("This refusal has NO override"), including after a backward move to `to-review` and forward to `reviewed`. Third, `aw graduation` shows links, not coverage. Only a new gate review recorded with `aw meta log-review` clears the verdict.
  5. **Classify the case.** A table with one row per case: bounded revision, redesign, split, blocked, and abandonment. Columns are: when it applies (decided from the review record's reasons), who decides, the safe next action, and the observable exit condition. The rows must agree with `## Proposed changes` in plan `50zuw-hom86`.
  6. **Decision flowchart.** A Mermaid `flowchart TD` that matches the classification table, using the same case names.
  7. **Replacement checklist.** This checklist applies to redesign and to a hand split. Before the original is retired, account for each of these items:
     - the original review findings and open questions;
     - the source backlog item and spec;
     - a coverage table that maps each original `E-*` item, deferred row, and open question either to a replacement item or to a recorded human decision;
     - overlap with other plans (`aw graduation <source>`, `aw find plans`);
     - release gates;
     - old and new carrier links;
     - prerequisites;
     - downstream dependents;
     - rollback;
     - final closure.

     Give the exact command for each step that has one:
     - `aw ipd scaffold --from-backlog <source>` for a backlog source (so the replacement inherits `priority`, `work_kind`, and `blocks_release`), or `aw ipd scaffold ...` followed by `aw ipd set draft <repl> --from-spec <source>` for a spec source (`aw ipd scaffold` has no `--from-spec` flag);
     - `aw ipd set <status> <repl> --blocks-release <release>` when the original carried a release gate that was not inherited from its source;
     - `aw ipd dependencies set <repl> <edges>`, copying the original's prerequisite edges exactly;
     - `aw ipd dependencies set <dependent> <edges>` to retarget every `executed:<orig>` edge;
     - `aw backlog set graduated <source> --graduated-to <all Sets, comma-separated>`, noting that the flag replaces the list;
     - `aw ipd set superseded <orig> --from-backlog - --from-spec - --message "superseded by <repl>"`, only after the replacement carries the links;
     - the rollback command, `aw ipd set to-review <orig> --allow-terminal-reopen --from-backlog <source> --blocks-release <release> --message ...`, followed by reverting the dependents' edges.

     State that the replacement needs its own review and human approval before execution, and that the original's review record and metadata history stay as they are.
  8. **Retiring a plan that carries a gate or dependents.** Cover all three facts below, so that no retirement silently drops work:
     - Implemented: while a superseded or not-executed plan keeps `from_backlog`, its source cannot close by handoff, and `--evidence <retired plan>` is refused.
     - Implemented: when a graduated item's only carrier is retired and unlinked, `check.graduation-incomplete` reports an error. The fix is `aw backlog set open <source>`, and the item stays a release blocker.
     - Proposed, carrier `93cak-vah64`: a plan that carries only `blocks_release` leaves the release-blocker list when superseded, and an `executed:<retired id6>` edge strands its dependent. No `aw check` rule reports either case, so the operator must check both by hand.
  9. **Uncertain coverage and human-owned scope.** If the coverage table has any obligation that maps to neither a replacement item nor a recorded human decision:
     - keep the original in `pending/`;
     - add a `- Blocking: yes` open question to the replacement that names the uncovered obligations;
     - do not retire anything.

     The answer to `OQ-01` of plan `50zuw-hom86` decides who may abandon a plan or drop scope. Write that answer here verbatim, with its date and owner.
  10. **Relation to the automatic split.** One paragraph:
     - the split runs only after a steps-mode `no-go` with an R6 split recommendation;
     - it refuses plans approved before review (`split-refused-approved`) and split-born plans (`split-refused-already-split`);
     - when it refuses, the hand split in this file applies;
     - Set `splitcov` changes the split itself, and this file does not restate its rules.
  - Depends on: none
  - Expected outcome: the file exists. It contains the ten sections in order, one Mermaid flowchart, and one case table with five rows. Every behavior claim is labeled implemented (naming a test) or proposed (naming a carrier). It contains no em or en dashes.
  - Execution state: performed

### Task group 2: Route the workflows to the procedure

- [x] E-02 Edit `.aw/system/workflows/drain/drain.md` in two places, so drain sends a rejected or retiring plan through the procedure.
  1. In Step 3 verdict 2 ("Obsolete, superseded, or no longer relevant"), under the "Pending plan:" bullet, add a sub-bullet. Before retiring a plan, run `aw show <id>` and `aw search <id> --files-with-matches`. If the plan carries `from_backlog`, `from_spec`, `blocks_release`, or any dependent edge, apply section 8 ("Retiring a plan that carries a gate or dependents") of `.aw/system/workflows/plan-review/rejected-plan-recovery.md` before running `aw ipd set superseded` or `aw ipd set not-executed`.
  2. In Step 4 item 6 ("Pending plan at `to-review`"), replace the sub-bullet that begins "If `aw review` returns `no-go`" with two sub-bullets. (a) When the review returns `no-go` or `REJECT - NEEDS REPLAN`, read `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, classify the case, and follow it. Proceed unattended to author changes only for bounded revision, redesign, and hand split that carry every original requirement forward (keeping the original pending until human approval of each replacement). For blocked work, abandonment of still-wanted work, or any scope reduction, log the case as awaiting a human decision and continue with the next unit; evidence that work is already done or obsolete still justifies retirement under Step 3. (b) Never treat `aw ipd recheck-readiness`, a backward status move, or `aw graduation` as proof that a rejected plan was repaired.
  - Depends on: E-01
  - Expected outcome: `git diff -- .aw/system/workflows/drain/drain.md` shows only these two edits, and both name the procedure path.
  - Execution state: performed

- [x] E-03 Edit the plan-review step files, so a reviewer who writes `REJECT - NEEDS REPLAN` names the recovery case.
  1. In `.aw/system/workflows/plan-review/steps/_findings.md`, extend the paragraph that begins "If the approach is fundamentally unsound". The replacement shape must name one case from the procedure: redesign, split, blocked, or abandonment. Bounded revision is not `REPLAN`. The reviewer must list every original obligation the replacement must carry, and must point to `../rejected-plan-recovery.md`.
  2. In `.aw/system/workflows/plan-review/steps/s7-finalize.md`, under the `REJECT - NEEDS REPLAN` verdict bullet, add one sentence. Recovery from this verdict follows `../rejected-plan-recovery.md`, and only a new review clears it.
  3. In `.aw/system/workflows/plan-review/README.md`, re-measure the "Instruction bytes sent per tier" table with `wc -c` over each tier's listed files, and update every byte count and delta.
  - Depends on: E-01
  - Expected outcome: both step files reference `../rejected-plan-recovery.md`. The README table's numbers equal fresh `wc -c` sums. `tests/test_plan_review_step_files.py` still passes.
  - Execution state: performed

### Task group 3: Behavioral tests, changelog, and verification

- [x] E-04 Add `tests/test_rejected_review_recovery.py` (`pytestmark = pytest.mark.core`). Build each repository with `RecordBuilder`, plus the `_create_plan_record`, `_init_git_repo`, and `_git_commit_all` helpers from `tests/test_review_split.py`. Write `.aw/config/project.json` with `{"metadata_schema": 2, "cutovers": {"graduation_ready": "2026-01-01", "release_gate_at_rest": "2026-01-01"}}`, so that `aw meta log-review` and `check.graduation-incomplete` apply to the fixture. Seed a planned release `rel001` and a graduated backlog item `bkl001` with `blocks_release: next`. Seed an original plan `orig01` in `reviewed` status, with a `REJECT - NEEDS REPLAN` review (`readiness="no-go"`), `from_backlog: bkl001`, and `blocks_release: next`. Drive every step through `tests.support.run_cli_inproc` with `--dir`, and assert on return codes and output. Tests:
  1. `test_only_a_new_review_clears_a_rejected_plan`:
     - `aw ipd recheck-readiness orig01` names `negative-review-verdict`;
     - `aw ipd set approved orig01 --by-human` fails;
     - after `aw ipd set to-review` and then `aw ipd set reviewed`, approval still fails;
     - after `aw meta log-review orig01 --round 2 --kind gate --verdict 'APPROVE WITH REVISIONS APPLIED' --readiness go-pending-approval --review-depth standard`, approval succeeds.
  2. `test_superseding_the_original_does_not_close_its_source`: after `aw ipd set superseded orig01` with links kept, `aw backlog set done bkl001` fails and names `orig01`. `aw backlog set done bkl001 --evidence <superseded orig01 path>` fails.
  3. `test_manual_replacement_stays_traceable_until_it_ships`:
     - add `repl01` with `from_backlog: bkl001` and `blocks_release: next`, and add `dep001` with `executed:orig01`;
     - `aw search executed:orig01 --files-with-matches` lists `dep001`;
     - `runner_shared.dependency_status` reports `executed:orig01` unsatisfied;
     - after `aw ipd dependencies set dep001 executed:repl01` and `aw ipd set superseded orig01 --from-backlog -`, the release-blockers section of `aw attention` lists `bkl001` and `repl01` but not `orig01`;
     - `aw backlog set done bkl001` still fails and names `repl01`.
  4. `test_source_closes_once_the_replacement_is_executed`: with `orig01` superseded and unlinked and `repl01` executed, `aw backlog set done bkl001` succeeds.
  5. `test_rollback_restores_the_original_as_a_release_blocker`: after superseding and unlinking `orig01`, run `aw ipd set to-review orig01 --allow-terminal-reopen --from-backlog bkl001 --blocks-release next`. `orig01` is back in `pending/` and appears in the release-blockers section of `aw attention`.
  6. `test_abandonment_keeps_the_gate_visible`:
     - after `aw ipd set not-executed orig01` with the link kept, `aw backlog set done bkl001` fails;
     - in a fresh fixture, after `aw ipd set not-executed orig01 --from-backlog -`, `aw check all` reports `check.graduation-incomplete`;
     - after `aw backlog set open bkl001`, `aw check all` conforms, `bkl001` stays in the release-blockers section, and `aw backlog set done bkl001` fails.
  7. `test_known_gap_gate_only_plan_leaves_release_blockers` (characterization of proposed behavior, carrier `93cak-vah64`): a plan with only `blocks_release: next` disappears from the release-blockers section once superseded, and `aw check all` conforms. Its docstring says backlog `93cak-vah64` will change this expectation.
  8. `test_unavailable_record_is_reported_not_guessed`: `aw show 39yif-yiv88` exits non-zero and prints `no artifact matched selector`.
  - Depends on: none
  - Expected outcome: all eight behavioral recovery scenarios pass with 0 failures, 0 errors, and 0 skips using in-process `run_cli_inproc` calls (well within the core-tier budget) under default `pytest-randomly` ordering. Each test exercises the CLI or `runner_shared`, and none reads production source text.
  - Execution state: performed

- [x] E-05 Add a CHANGELOG entry and run verification.
  1. Under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md`, add one `- Added:` bullet. It names `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, the drain and plan-review routing, and `tests/test_rejected_review_recovery.py`, and states that the gate-only and stranded-dependent cases remain open under backlog `93cak-vah64`. Use no em or en dashes.
  2. Run `python3 -m pytest -o addopts="" -v tests/test_rejected_review_recovery.py`, then `python3 -m pytest -o addopts="" -q -n auto tests/test_plan_review_step_files.py tests/test_drain_workflow.py tests/test_workflow_bodies_writing_standard.py tests/test_review_sequence.py tests/test_run_scratch_path_guard.py`.
  3. Run bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  4. Check `git diff --cached --name-only`, then commit only the declared scope paths plus this plan with `aw commit 50zuw-hom86 -- <paths>`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: all pytest runs pass with 0 failures and 0 errors, `aw sanitize --agent` reports `outcome: clean`, `aw check all --agent` reports zero errors or warnings on any path or record touched by `50zuw-hom86`, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Shipped workflow bodies live under `.aw/system/workflows/`. `engine.collect_source_members` installs every non-ignored file under that tree, so a new `.md` there ships to target repositories with no manifest edit. `.aw/system/managed-sections.json` lists neither `drain/drain.md` nor the plan-review step files; it contains a historical file entry for `.aw/system/workflows/plan-review/README.md`, but `tests/test_agents_section_records.py` guards only `AGENTS.md` section records, so editing these files needs no `managed-sections.json` change.
- The drain body cites other workflows by full path (for example `.aw/system/workflows/spec-review/spec-review.md`). Plan-review step files cite siblings relatively (for example `../../technical-writing/technical-writing.md` in `steps/_kernel.md`).
- `review_sequence` sends `steps/_findings.md` and `steps/s7-finalize.md` in runner review prompts, so their size counts against every review. Keep each addition to a few sentences, and re-measure the README byte table (E-03).
- Tests must exercise behavior, not source text (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"). `tests/test_review_split.py` provides the fixture helpers this plan reuses. `tests.support.run_cli_inproc` runs the CLI in-process.
- `aw backlog set ... --graduated-to X` replaces the stored list instead of appending to it. Measured: two calls left only the second value, and `--graduated-to "setone,settwo"` stored both.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

All rows were measured on 2026-12-13 at HEAD `632c6d36b`, in throwaway repositories built with the fixture helpers named in E-04. A prototype of tests 1, 2, 3, and 6 passed (`4 passed in 1.24s`).

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `aw ipd recheck-readiness orig01` after a `REJECT - NEEDS REPLAN` review | `HOLDS negative-review-verdict` and `REFUSED`. `aw ipd set approved --by-human` printed "This refusal has NO override", including after `to-review` then `reviewed`. After `aw meta log-review ... APPROVE WITH REVISIONS APPLIED`, approval succeeded. |
| F-02 | `aw ipd set superseded orig01` with `from_backlog` kept, then `aw backlog set done bkl001` | Refused: "gate 'next' is handed off to From-Backlog carrier(s) (...orig01...) but the work has not shipped". `--evidence <superseded plan>` was refused: "names a plan that has not shipped". A `not-executed` original behaves the same. |
| F-03 | Replacement `repl01` with `from_backlog`, dependent `dep001` with `executed:orig01` | `aw attention` release-blockers listed `bkl001`, `orig01`, and `repl01`. After unlinking and superseding `orig01`, it listed `bkl001` and `repl01`. Closing `bkl001` was refused and named `repl01`. With `repl01` executed, `aw backlog set done bkl001` succeeded. |
| F-04 | `runner_shared.dependency_status` on `dep001` | `(False, ['executed:orig01'])` once `orig01` was retired. `aw search executed:orig01 --files-with-matches` found `dep001`. After `aw ipd dependencies set dep001 executed:repl01`, the result was `(True, [])`. No `aw check` rule reports the stranded edge. |
| F-05 | Plan with only `blocks_release: next`, superseded | It left the release-blocker list (`attention.release_blockers` skips `parked` on purpose), and `aw check all` reported `CONFORMS`. The gate is lost silently. |
| F-06 | Graduated item whose only carrier was retired and unlinked, with cutovers set before the fixture date | `check.graduation-incomplete [ERROR]`. After `aw backlog set open bkl001`, `aw check all` conformed, the item stayed a release blocker, and `done` was refused ("would silently drop that release gate"). |
| F-07 | `aw ipd set to-review orig01 --allow-terminal-reopen --from-backlog bkl001 --blocks-release next` | The superseded original returned to `pending/` and reappeared in release-blockers. Rollback is possible with shipped verbs. |
| F-08 | `review_split.TRANSFER_FIELDS`, `artifact_meta.REGISTRY` field `supersedes` | Only the automatic split moves `from_backlog`, `from_spec`, and `blocks_release`, and rewrites dependents. `supersedes` is a registered field, but no `aw ipd set` flag writes it and `check_engine` does not read it. |

## Proposed changes (ordered, validatable)

1. `E-01`: Write `.aw/system/workflows/plan-review/rejected-plan-recovery.md`.
2. `E-02`: Route drain Step 3 retirement and Step 4 `no-go` handling to it.
3. `E-03`: Route the plan-review `REPLAN` rule and the `REJECT` verdict to it, and re-measure the README byte table.
4. `E-04`: Add `tests/test_rejected_review_recovery.py`, demonstrating every claim the procedure labels as implemented.
5. `E-05`: Add the CHANGELOG entry, verify, and commit.

The procedure's case table, which E-01 writes and which `## Open questions` `OQ-01` completes:

| Case | When it applies | Who decides | Safe next action | Exit condition |
|---|---|---|---|---|
| Bounded revision | Findings can be fixed with bounded edits, and the goal and approach stand | Agent or human | `aw ipd set to-review <id6> --message ...`, edit, then `aw review <id6> --yes` | A new gate review with positive readiness, then human approval |
| Redesign | The approach is unsound but the goal and source requirements stand | Agent may author; human approves | Write replacement plan(s) with the replacement checklist; keep the original pending until each replacement is `approved`, then supersede it | Replacement carries every link and gate, coverage table complete, original superseded and unlinked |
| Split | R6 recommends decomposition and the automatic split refused or did not run | Agent may author; human approves | Same as redesign, with a replacement Set and an Order-00 orchestrator | Same as redesign, plus `aw ipd coverage <orch-id6>` passes |
| Blocked | The reasons need a human, external, or unavailable input | Human | Keep the plan pending; add a `- Blocking: yes` open question or a typed backlog gate; report | The input is recorded, then bounded revision or redesign |
| Abandonment | The work should not be done, or scope is dropped | Human only for discarding still-wanted work (`OQ-01`); evidence that work is already done or obsolete still justifies retirement under drain Step 3 | `aw ipd set not-executed <id6> --message ...` only after the human decision (or already-done/obsolete evidence) is recorded; reopen or re-gate the source | Source item reopened, re-graduated, or closed by its own rule; no gate silently dropped |

The replacement keeps the original pending until approval, instead of superseding it as soon as the replacement exists. This keeps both plans traceable while the replacement is unreviewed. F-03 shows the release-blocker list and the close gate then name both plans, and F-07 shows the order can still be undone.

```mermaid
flowchart TD
    A["Review verdict REJECT - NEEDS REPLAN or readiness no-go"] --> B{"Automatic split ran and succeeded?"}
    B -->|Yes| Z["Follow the automatic split (Set splitcov owns it)"]
    B -->|No| C["Find the review and its reasons"]
    C --> D{"All cited records available?"}
    D -->|No| U["Report unavailable records; retire or close nothing"]
    D -->|Yes| E{"Classify the case"}
    E -->|Bounded revision| F["Revise in place, new review, human approval"]
    E -->|Redesign or Split| G["Write replacement with the replacement checklist"]
    E -->|Blocked| H["Keep pending; Blocking: yes question or typed gate"]
    E -->|Abandonment| I{"Human decision recorded (OQ-01)?"}
    I -->|No| H
    I -->|Yes| J["Retire not-executed; reopen or re-gate the source"]
    G --> K{"Every original obligation covered or decided?"}
    K -->|No| H
    K -->|Yes| L{"Replacement approved?"}
    L -->|No| M["Keep original pending"]
    L -->|Yes| N["Move links and dependents, then supersede the original"]
```

## Deferred / out of scope (with reason)

- A static check or refusal for a retired plan that carries only `blocks_release`, and for a live plan with an `executed:` edge to a retired plan (F-04, F-05). A transfer or `--supersedes` setter is also deferred. All of these are new tooling; this plan documents the manual steps and labels them as proposed.
  - Carrier: 93cak-vah64
- Coverage checks inside the automatic split are owned by Set `splitcov` (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`), which graduates backlog `27nik-res48`.
  - Carrier: 37juk-joh93
- Showing review verdicts and findings in `aw attention` is owned by plan `99rup-tof18`.
  - Carrier: 99rup-tof18
- Verifying the application records `39yif-yiv88`, `72jej-cuz38`, `55yet-heh55`, and `76xex-tum59`. They do not exist in this repository (`aw show 39yif-yiv88` printed `FAIL no artifact matched selector`), and their contents are not assumed.
  - Carrier-Declined: the records are outside this repository; the procedure's unavailable-record rule (E-01 section 3, test 8) is the in-repo deliverable.

## Scope check

- Over-scope: none. The paths are the new procedure, the two workflow bodies that route to it (`drain.md`, and the two plan-review step files plus the README byte table they invalidate), its test file, and the changelog.
- Under-scope: none. Spec `34var-nim29` Section 10 describes only the automatic split, which this plan does not change, so no spec amendment is needed.
- Overlap:
  - `CHANGELOG.md` is also in the scope of `40bas-ted77`. The runner's merge-and-revalidate gate reconciles the two independent bullets.
  - `docs/artifact-lifecycles.md` is claimed by several draft plans, so this plan deliberately does not edit it.

## Required tests / validation

- `python3 -m pytest -o addopts="" -v tests/test_rejected_review_recovery.py` (`V-04`, with `pytest-randomly` enabled).
- `python3 -m pytest -o addopts="" -q -n auto tests/test_plan_review_step_files.py tests/test_drain_workflow.py tests/test_workflow_bodies_writing_standard.py tests/test_review_sequence.py tests/test_run_scratch_path_guard.py` (`V-02`, `V-03`, `V-05`).
- Bare `python3 -m pytest`, `aw check all --agent` (zero errors or warnings on paths or records touched by `50zuw-hom86`), and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- The new shipped body `.aw/system/workflows/plan-review/rejected-plan-recovery.md` is the documentation deliverable.
- `.aw/system/workflows/plan-review/README.md`: the instruction-byte table must be re-measured, because E-03 grows two step files.
- `CHANGELOG.md`: one `- Added:` bullet.
- Specs: none. Spec `34var-nim29` Section 10 is unchanged (see `## Scope check`).

## Open questions

### OQ-01: Who may abandon a rejected plan or drop part of its scope?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Backlog `89xag-dey90` asks who may abandon work or change scope. The drain session requires preserving human-owned scope decisions, but that session constraint does not establish a general repository policy. No direct answer to this question had been recorded when the original evidence-based resolution was reopened. The proposed conservative rule is that only a human may abandon a rejected plan whose work is still wanted or drop a source requirement, with the decision recorded before retirement. Agents would retain the existing drain Step 3 authority to retire work shown by evidence to be implemented or obsolete. The alternative is to allow an agent to abandon a plan when a review says the goal is unsound, which could drop release-blocking work on one reviewer's judgment. RESOLVED 2026-12-14 by the user via /askme: An agent may rewrite or split the plan and carry its requirements forward. If the agent proposes to discard still-wanted work, it records the proposal and waits for a human decision. Evidence that work is already done or obsolete can still justify retirement. No reason was given.

### OQ-02: Should this plan build new tooling, or document the manual steps and defer tooling?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Document and defer. Backlog `89xag-dey90` Acceptance asks for a procedure, coverage and scope handling, "behavioral tests or a documented exercise", and implemented-versus-proposed labels; none of these needs new code. F-02, F-03, F-06, and F-07 show that shipped verbs already let an operator do every step of a hand replacement safely. The two gaps without a check (F-04, F-05) are filed as backlog `93cak-vah64`, so they are carried and not lost. Building checks here would also touch `check_engine.py` and the retirement path that `54rus-hug83` and Set `splitcov` are changing.

### OQ-03: When may a hand replacement supersede the original?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Only after every replacement plan is `approved` and carries the original's links and gates. Until then both plans stay pending. F-03 shows the release-blocker list and the close gate stay correct with both plans live, and F-07 shows the order can be undone. Superseding earlier would leave an unreviewed replacement as the only carrier of the work.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `grep -n '^## \|^```mermaid' .aw/system/workflows/plan-review/rejected-plan-recovery.md`, showing the ten sections in order and one Mermaid block. Paste the case table rows. Paste `grep -c -P '[\x{2013}\x{2014}]' .aw/system/workflows/plan-review/rejected-plan-recovery.md` printing `0` (`grep -c` exits 1 on zero matches). Paste the `aw show` status lines for `37juk-joh93`, `60tay-niz17`, `80wip-kot49`, `40bas-ted77`, `99rup-tof18`, and `93cak-vah64` used to choose the labels. Then list each claim labeled implemented, with the test that demonstrates it.
  - Observed evidence:
    `grep -n '^## \|^```mermaid' .aw/system/workflows/plan-review/rejected-plan-recovery.md`:
    ```text
    5:## Scope and labels
    9:## Find the review and its reasons
    23:## Unavailable records
    34:## What does not repair a rejected plan
    44:## Classify the case
    58:## Decision flowchart
    62:```mermaid
    85:## Replacement checklist
    115:## Retiring a plan that carries a gate or dependents
    123:## Uncertain coverage and human-owned scope
    135:## Relation to the automatic split
    ```
    Case table rows from `.aw/system/workflows/plan-review/rejected-plan-recovery.md`:
    ```markdown
    | Bounded revision | Findings can be fixed with bounded edits, and the goal and approach stand | Agent or human | `aw ipd set to-review <id6> --message ...`, edit, then `aw review <id6> --yes` | A new gate review with positive readiness, then human approval |
    | Redesign | The approach is unsound but the goal and source requirements stand | Agent may author; human approves | Write replacement plan(s) with the replacement checklist; keep the original pending until each replacement is `approved`, then supersede it | Replacement carries every link and gate, coverage table complete, original superseded and unlinked |
    | Split | R6 recommends decomposition and the automatic split refused or did not run | Agent may author; human approves | Same as redesign, with a replacement Set and an Order-00 orchestrator | Same as redesign, plus `aw ipd coverage <orch-id6>` passes |
    | Blocked | The reasons need a human, external, or unavailable input | Human | Keep the plan pending; add a `- Blocking: yes` open question or a typed backlog gate; report | The input is recorded, then bounded revision or redesign |
    | Abandonment | The work should not be done, or scope is dropped | Human only for discarding still-wanted work (`OQ-01`); evidence that work is already done or obsolete still justifies retirement under drain Step 3 | `aw ipd set not-executed <id6> --message ...` only after the human decision (or already-done/obsolete evidence) is recorded; reopen or re-gate the source | Source item reopened, re-graduated, or closed by its own rule; no gate silently dropped |
    ```
    `grep -c -P '[\x{2013}\x{2014}]' .aw/system/workflows/plan-review/rejected-plan-recovery.md` (exit 1 on zero matches):
    `0`
    `aw show` status lines used to choose labels (none at `executed` or `done`, so all three carriers remain Proposed):
    ```text
    id: 37juk-joh93  status: approved
    id: 60tay-niz17  status: approved
    id: 80wip-kot49  status: approved
    id: 40bas-ted77  status: reviewed
    id: 99rup-tof18  status: reviewed
    id: 93cak-vah64  status: graduated
    ```
    Implemented claims and their demonstrating tests in `tests/test_rejected_review_recovery.py`:
    - `aw ipd recheck-readiness <id6>` previews holding conditions and refuses while newest verdict is negative (`negative-review-verdict`): `test_only_a_new_review_clears_a_rejected_plan`
    - `aw ipd set approved <id6> --by-human` refuses ("This refusal has NO override"), including after `to-review` -> `reviewed` round-trip: `test_only_a_new_review_clears_a_rejected_plan`
    - Only a new gate review recorded with `aw meta log-review` clears a negative verdict: `test_only_a_new_review_clears_a_rejected_plan`
    - `aw graduation <source-id6>` shows links rather than coverage, and retiring a linked original does not close its source backlog item: `test_superseding_the_original_does_not_close_its_source`, `test_manual_replacement_stays_traceable_until_it_ships`
    - `aw search <id6> --files-with-matches` lists `executed:<id6>` dependents, and `aw ipd dependencies set` retargets them: `test_manual_replacement_stays_traceable_until_it_ships`
    - Keeping the original pending until replacement approval keeps both visible in release-blockers, and superseding+unlinking the original leaves source and replacement blocking release while refusing early source close: `test_manual_replacement_stays_traceable_until_it_ships`
    - Closing the source backlog item succeeds once the replacement is `executed` and the original is superseded and unlinked: `test_source_closes_once_the_replacement_is_executed`
    - Rollback via `aw ipd set to-review <orig> --allow-terminal-reopen --from-backlog <source> --blocks-release <release>` returns the original to `pending/` and release-blockers: `test_rollback_restores_the_original_as_a_release_blocker`
    - While a `superseded` or `not-executed` plan keeps `from_backlog`, its source cannot close by handoff and `--evidence <retired plan>` is refused: `test_superseding_the_original_does_not_close_its_source`, `test_abandonment_keeps_the_gate_visible`
    - Retiring and unlinking a graduated item's only carrier triggers `check.graduation-incomplete`; `aw backlog set open <source>` resolves the check while keeping the release blocker and refusing `done`: `test_abandonment_keeps_the_gate_visible`
    - Characterization of current gap (`93cak-vah64` carrier): a gate-only plan leaves release-blockers on supersede while `aw check all` conforms, and an `executed:<retired id6>` edge remains unsatisfied in `runner_shared.dependency_status`: `test_known_gap_gate_only_plan_leaves_release_blockers`, `test_manual_replacement_stays_traceable_until_it_ships`
    - `aw show <id6>` exits non-zero and prints `no artifact matched selector` for unavailable records: `test_unavailable_record_is_reported_not_guessed`
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git diff -- .aw/system/workflows/drain/drain.md`, showing exactly the Step 3 verdict 2 sub-bullet and the Step 4 item 6 replacement, each naming `.aw/system/workflows/plan-review/rejected-plan-recovery.md`. Paste the pytest result line for `tests/test_drain_workflow.py`.
  - Observed evidence:
    `git diff -- .aw/system/workflows/drain/drain.md`:
    ```diff
    diff --git a/.aw/system/workflows/drain/drain.md b/.aw/system/workflows/drain/drain.md
    index a943baa1a..03c3e1140 100644
    --- a/.aw/system/workflows/drain/drain.md
    +++ b/.aw/system/workflows/drain/drain.md
    @@ -145,6 +145,7 @@ Assign exactly one verdict and act on it:
        - Retire the artifact cleanly with a cited reason; never silently delete tracked records:
          - Backlog item: `aw backlog set done <id> --evidence "<commit/spec/plan citation>" -m "Retired as obsolete: <reason>"` (or `aw backlog set parked <id> -m "<reason>"` only if intentionally deferred rather than retired).
          - Pending plan: `aw ipd set superseded <id> -m "<reason>"` or `aw ipd set not-executed <id> -m "<reason>"`.
    +       - Before retiring a plan, run `aw show <id>` and `aw search <id> --files-with-matches`. If the plan carries `from_backlog`, `from_spec`, `blocks_release`, or any dependent edge, apply section 8 ("Retiring a plan that carries a gate or dependents") of `.aw/system/workflows/plan-review/rejected-plan-recovery.md` before running `aw ipd set superseded` or `aw ipd set not-executed`.
          - Pending prompt (operational or research): `aw prompt set superseded <id> -m "<reason>"` or `aw prompt set not-executed <id> -m "<reason>"`.
          - Spec: `aw specs set superseded <id> -m "<reason>"` or `aw specs set parked <id> -m "<reason>"`.
        - Record the retirement in the Unit Ledger Table and continue to the next unit.
    @@ -178,7 +179,9 @@ Use the `aw` toolset directly so the toolkit runs its full pipeline on every uni
     5. **Pending plan in `draft`.**
        - Finish authoring the plan in an isolated worktree so it satisfies `aw ipd lint`, `aw ipd coverage`, and `aw check`, resolve `Item-Dependencies`, then transition it to `to-review` (`aw ipd set to-review <id>`). Retire abandoned drafts under Step 3.
     6. **Pending plan at `to-review` or `reviewed`.**
    -   - For `to-review`: run `aw review <id|setid>`. If `aw review` returns `no-go` or surfaces technical gaps, resolve factual questions from repository evidence, revise the plan in an isolated worktree, and re-review (`aw review <id> --yes` when re-reviewing).
    +   - For `to-review`: run `aw review <id|setid>`.
    +     - When the review returns `no-go` or `REJECT - NEEDS REPLAN`, read `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, classify the case, and follow it. Proceed unattended to author changes only for bounded revision, redesign, and hand split that carry every original requirement forward (keeping the original pending until human approval of each replacement). For blocked work, abandonment of still-wanted work, or any scope reduction, log the case as awaiting a human decision and continue with the next unit; evidence that work is already done or obsolete still justifies retirement under Step 3.
    +     - Never treat `aw ipd recheck-readiness`, a backward status move, or `aw graduation` as proof that a rejected plan was repaired.
        - For `reviewed` (including a plan that just finished `aw review`): evaluate whether human approval is truly needed. **Approve and proceed automatically** (as if with `--full-auto`, using `aw approve <id>` / `aw ipd set approved <id>` or the repository's configured auto-approval transition, then moving straight to Step 4.7) when **all** of these checks hold:
          1. Every lifecycle step completed without skipping (author lint conforming, resolved `Item-Dependencies`, and `aw ipd coverage` recorded and ready for any orchestrator).
          2. Review completed with a passing verdict (`APPROVE` or `APPROVE WITH REVISIONS APPLIED`) and passing readiness (`go` or `go-pending-approval`).
    ```
    `python3 -m pytest -o addopts="" tests/test_drain_workflow.py` (seed `1193208203`):
    `============================== 5 passed in 1.12s ===============================`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `git diff` for `steps/_findings.md` and `steps/s7-finalize.md`, showing both references to `../rejected-plan-recovery.md`. For each tier in the README table, paste the `wc -c` command and its output next to the updated table row. Paste the pytest result lines for `tests/test_plan_review_step_files.py` and `tests/test_review_sequence.py`.
  - Observed evidence:
    `git diff -- .aw/system/workflows/plan-review/steps/_findings.md .aw/system/workflows/plan-review/steps/s7-finalize.md`:
    ```diff
    diff --git a/.aw/system/workflows/plan-review/steps/_findings.md b/.aw/system/workflows/plan-review/steps/_findings.md
    index f4234991e..3d1d5034b 100644
    --- a/.aw/system/workflows/plan-review/steps/_findings.md
    +++ b/.aw/system/workflows/plan-review/steps/_findings.md
    @@ -94,7 +94,10 @@ which delegates to `aw ipd finalize`) where readers will find it.

     If the approach is fundamentally unsound and cannot be repaired with bounded
     edits, mark `REPLAN`, explain why, and describe the minimum shape of a sound
    -replacement. Do not invent decisions that require the human.
    +replacement. Name one recovery case from `../rejected-plan-recovery.md`:
    +redesign, split, blocked, or abandonment (bounded revision is not `REPLAN`).
    +List every original obligation the replacement must carry, and do not invent
    +decisions that require the human.

     Make sure that every edit you made in this step conforms to the proofreading instructions.

    diff --git a/.aw/system/workflows/plan-review/steps/s7-finalize.md b/.aw/system/workflows/plan-review/steps/s7-finalize.md
    index d53121e60..97f8c82d0 100644
    --- a/.aw/system/workflows/plan-review/steps/s7-finalize.md
    +++ b/.aw/system/workflows/plan-review/steps/s7-finalize.md
    @@ -119,7 +119,8 @@ Use one verdict:
       valid deferrals only.
     - **`REVIEWED - OPEN QUESTIONS`** - review completed but decisions remain.
     - **`REJECT - NEEDS REPLAN`** - approach is unsound and not repairable with
    -  bounded edits.
    +  bounded edits. Recovery from this verdict follows `../rejected-plan-recovery.md`,
    +  and only a new review clears it.

     Readiness (human approval is a SEPARATE step from the review verdict; a reviewed,
     clean plan is `GO - PENDING HUMAN APPROVAL`, never a bare `NO-GO`; reserve `NO-GO`
    ```
    Per-tier `wc -c` commands (run in `.aw/system/workflows/plan-review/steps/`), totals, and updated README rows:
    - `simple` (without R3): `wc -c _kernel.md p-proofread.md t-tier.md q-quick-risk.md _findings.md s5-questions.md s6-rereview.md s7-finalize.md` -> `41559 total`
      Row: `| `simple` (without R3) | `_kernel.md`, `p-proofread.md`, `t-tier.md`, `q-quick-risk.md`, `_findings.md`, `s5-questions.md`, `s6-rereview.md`, `s7-finalize.md` | 41,559 | -6,549 bytes (-13.6%) |`
    - `simple` (with R3 short): `wc -c _kernel.md p-proofread.md t-tier.md q-quick-risk.md r3-security.md _findings.md s5-questions.md s6-rereview.md s7-finalize.md` -> `42758 total`
      Row: `| `simple` (with R3 short) | `_kernel.md`, `p-proofread.md`, `t-tier.md`, `q-quick-risk.md`, `r3-security.md`, `_findings.md`, `s5-questions.md`, `s6-rereview.md`, `s7-finalize.md` | 42,758 | -5,350 bytes (-11.1%) |`
    - `standard`: `wc -c _kernel.md p-proofread.md t-tier.md r1-references.md r2-executability.md r3-security.md r4-engineering.md _findings.md s5-questions.md s6-rereview.md s7-finalize.md` -> `61171 total`
      Row: `| `standard` | `_kernel.md`, `p-proofread.md`, `t-tier.md`, `r1-references.md`, `r2-executability.md`, `r3-security.md`, `r4-engineering.md`, `_findings.md`, `s5-questions.md`, `s6-rereview.md`, `s7-finalize.md` | 61,171 | +13,063 bytes (+27.2%) |`
    - `complex`: `wc -c _kernel.md p-proofread.md t-tier.md r1-references.md r2-executability.md r3-security.md r4-engineering.md r5-personas.md r6-decomposition.md r7-cross-plan.md _findings.md s5-questions.md s6-rereview.md s7-finalize.md` -> `64569 total`
      Row: `| `complex` | `_kernel.md`, `p-proofread.md`, `t-tier.md`, `r1-references.md`, `r2-executability.md`, `r3-security.md`, `r4-engineering.md`, `r5-personas.md`, `r6-decomposition.md`, `r7-cross-plan.md`, `_findings.md`, `s5-questions.md`, `s6-rereview.md`, `s7-finalize.md` | 64,569 | +16,461 bytes (+34.2%) |`
    - `orchestrator`: `wc -c _kernel.md p-proofread.md r1-references.md r2-executability.md r7-cross-plan.md _findings.md s5-questions.md s6-rereview.md s7-finalize.md` -> `55334 total`
      Row: `| `orchestrator` | `_kernel.md`, `p-proofread.md`, `r1-references.md`, `r2-executability.md`, `r7-cross-plan.md`, `_findings.md`, `s5-questions.md`, `s6-rereview.md`, `s7-finalize.md` | 55,334 | +7,226 bytes (+15.0%) |`
    `python3 -m pytest -o addopts="" tests/test_plan_review_step_files.py` (seed `2503827948`):
    `============================== 7 passed in 2.14s ===============================`
    `python3 -m pytest -o addopts="" tests/test_review_sequence.py` (seed `3279976366`):
    `============================== 11 passed in 0.29s ==============================`
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the full `python3 -m pytest -o addopts="" -v tests/test_rejected_review_recovery.py` output (with `pytest-randomly` enabled and seed shown), confirming 0 failures, 0 errors, and 0 skips across all eight behavioral recovery scenarios (`test_only_a_new_review_clears_a_rejected_plan`, `test_superseding_the_original_does_not_close_its_source`, `test_manual_replacement_stays_traceable_until_it_ships`, `test_source_closes_once_the_replacement_is_executed`, `test_rollback_restores_the_original_as_a_release_blocker`, `test_abandonment_keeps_the_gate_visible`, `test_known_gap_gate_only_plan_leaves_release_blockers`, `test_unavailable_record_is_reported_not_guessed`, re-derived as pointers at execution time). Code path: each test drives `agent_workflows.cli.main` through `tests.support.run_cli_inproc` (`aw ipd set`, `aw backlog set`, `aw attention`, `aw check all`, `aw meta log-review`, `aw search`, `aw show`), and test 3 also calls `runner_shared.dependency_status`.
  - Observed evidence:
    ```text
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <python3>
    cachedir: .pytest_cache
    Using --randomly-seed=1487598814
    rootdir: <repo-root>
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collecting ... collected 8 items

    tests/test_rejected_review_recovery.py::test_unavailable_record_is_reported_not_guessed PASSED [ 12%]
    tests/test_rejected_review_recovery.py::test_source_closes_once_the_replacement_is_executed PASSED [ 25%]
    tests/test_rejected_review_recovery.py::test_rollback_restores_the_original_as_a_release_blocker PASSED [ 37%]
    tests/test_rejected_review_recovery.py::test_superseding_the_original_does_not_close_its_source PASSED [ 50%]
    tests/test_rejected_review_recovery.py::test_only_a_new_review_clears_a_rejected_plan PASSED [ 62%]
    tests/test_rejected_review_recovery.py::test_abandonment_keeps_the_gate_visible PASSED [ 75%]
    tests/test_rejected_review_recovery.py::test_known_gap_gate_only_plan_leaves_release_blockers PASSED [ 87%]
    tests/test_rejected_review_recovery.py::test_manual_replacement_stays_traceable_until_it_ships PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 2.51s ===============================
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste the CHANGELOG bullet. Paste the final lines of the targeted pytest run and the bare `python3 -m pytest` summary line (0 failures). Paste the `aw check all --agent` summary record confirming zero errors or warnings on any path or record touched by `50zuw-hom86`, and paste the `aw sanitize --agent` result record (`outcome: clean`). Paste `git diff --cached --name-only` taken before `aw commit 50zuw-hom86` (showing no unrelated staged paths) plus `git show --stat HEAD` after committing (showing only the seven declared `scope_paths`, this plan file, and optionally `.aw/records/meta/50zuw-hom86.jsonl`).
  - Observed evidence:
    CHANGELOG bullet (`CHANGELOG.md`, 0 em/en dashes):
    `- Added: manual recovery procedure for rejected plan reviews outside the automatic split in .aw/system/workflows/plan-review/rejected-plan-recovery.md, routing from .aw/system/workflows/drain/drain.md (Step 3 retirement and Step 4 no-go handling) and .aw/system/workflows/plan-review/steps/ (_findings.md, s7-finalize.md, plus updated README.md tier byte counts), and behavioral tests in tests/test_rejected_review_recovery.py demonstrating review-gate, replacement-traceability, rollback, abandonment, and unavailable-record rules (backlog 89xag-dey90, plan 50zuw-hom86). Automated checks for retiring a gate-only plan (blocks_release without from_backlog) and for a live plan with an executed: edge to a retired plan remain open under backlog 93cak-vah64.`
    Targeted pytest (`python3 -m pytest -o addopts="" -q -n auto tests/test_plan_review_step_files.py tests/test_drain_workflow.py tests/test_workflow_bodies_writing_standard.py tests/test_review_sequence.py tests/test_run_scratch_path_guard.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    38 passed in 4.65s
    ```
    Bare `python3 -m pytest` (exit 0, within 30.00s core budget):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3627 passed, 1 skipped, 7 warnings in 21.85s
    ```
    `aw check all --agent` summary (exit 1 from 3 pre-existing unrelated errors and 54 pre-existing info findings on untouched records `69nih-xed58`, `83giy-nag36`, `80sud-kik75`, `37goj-key25`, `70xoh-mug42`, `18pup-fuc99`, `68jot-noy13`, `96kuv-bif43`, older specs, and untouched source files; zero errors or warnings on any path or record touched by `50zuw-hom86`):
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":57,"findings_by_severity":{"error":3,"warning":0,"info":54},"evidence":["inventory","rules"],...}`
    `aw sanitize --agent`:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12348,"findings":0,"evidence":["leak-scan"],"next":null}`
    `git diff --cached --name-only` taken before `aw commit 50zuw-hom86`: `(empty - zero unrelated staged paths)`
    `git show --stat HEAD` after `aw commit 50zuw-hom86` (`5eb25cfcc02ca65e8e467e103e13782bed9f950b`):
    ```text
    commit 5eb25cfcc02ca65e8e467e103e13782bed9f950b (HEAD -> aw/lane/50zuw-hom86)
        feat(revrecover): define and test manual recovery procedure for rejected plan reviews (50zuw-hom86)

     ...manual-recovery-procedure-for-a-rejected.ipd.md | 205 +++++++-
     .aw/system/workflows/drain/drain.md                |   5 +-
     .aw/system/workflows/plan-review/README.md         |  10 +-
     .../plan-review/rejected-plan-recovery.md          | 137 ++++++
     .../workflows/plan-review/steps/_findings.md       |   5 +-
     .../workflows/plan-review/steps/s7-finalize.md     |   3 +-
     CHANGELOG.md                                       |   2 +
     tests/test_rejected_review_recovery.py             | 537 +++++++++++++++++++++
     8 files changed, 876 insertions(+), 28 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 50zuw-hom86`) and with all blocking open questions resolved. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 50zuw-hom86`, plus this plan file and implicitly `.aw/records/meta/50zuw-hom86.jsonl`):
- `.aw/system/workflows/plan-review/rejected-plan-recovery.md`
- `.aw/system/workflows/plan-review/steps/_findings.md`
- `.aw/system/workflows/plan-review/steps/s7-finalize.md`
- `.aw/system/workflows/plan-review/README.md`
- `.aw/system/workflows/drain/drain.md`
- `tests/test_rejected_review_recovery.py`
- `CHANGELOG.md`
- this plan (and implicitly `.aw/records/meta/50zuw-hom86.jsonl`)

If an out-of-scope edit is ever required, record its justification via `--scope-reason` at finalize rather than stopping over a scope question. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a test passed without running it. Commit exclusively through `aw commit 50zuw-hom86 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` item records `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session, run `aw ipd finalize 50zuw-hom86 --actor <agent/model> --message "<summary>" --apply`; never use raw `git mv` to `executed/`.

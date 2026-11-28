# IPD: Convert unmarked test batch U07 (25 modules, orchestrator-status-gate through readiness-absence-invariant) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` on the metadata-store cutover code patch ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340) sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U07 converts 25 test modules (127 class-(b) failures, `tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) under the shared `ldfefd` conversion rules.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/9zkk8s/scratch` with both cutover patches applied, sequenced after `73tx2x` (Order 336) and ahead of follow-on batch U08 (`q0vo0y`, Order 338). Convert the 25 unmarked test modules assigned to Batch U07 in research report `6wh98r` Section 3 and Section 4 (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules (replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or `m0001` migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in F-02). In `tests/test_plan_priority_required.py`, 4 of the 14 failures are the `rdg0qv` F-29 exact-spelling rows referenced by `x1mmdp` E-03; convert or retire those inline bullet-position pins under conversion rule 4 citing spec `4sd62s` Sections 4.1 through 4.3 in F-02 so `x1mmdp` E-03 verifies them passing cleanly. In `tests/test_plan_transition_gate.py`, the 2 class-(c) replay failures are resolved by prerequisite Order 329 (`3ekfua`, backlog `mquirg`), leaving 3 mechanical inline-text assertions. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 non-live-repo failures and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-337-9zkk8s-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:73tx2x
- Status: to-review
- Review-Depth: standard
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 337
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 9zkk8s

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U07, 25 modules, 127 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U07 (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every non-live-repo unmarked test in these modules passes with 0 failures and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/9zkk8s/scratch HEAD`. Inside `.aw/state/9zkk8s/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/9zkk8s/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: pending

### Task group 2: convert Batch U07 unmarked test modules (scratch worktree only)

- [ ] E-02 Convert the first 13 modules of Batch U07 inside `.aw/state/9zkk8s/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature):
  1. `tests/test_orchestrator_status_gate.py` (7 class-(b) failures at baseline; total 7)
  2. `tests/test_partition_set_cohesion.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_plan_priority_required.py` (14 class-(b) failures at baseline; total 14)
  4. `tests/test_plan_readiness_recheck.py` (8 class-(b) failures at baseline; total 8)
  5. `tests/test_plan_transition_gate.py` (3 class-(b) failures at baseline; total 5)
  6. `tests/test_plans_archive.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_plans_archive_selectors.py` (1 class-(b) failures at baseline; total 1)
  8. `tests/test_plans_group_order_preservation.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_plans_order_grammar.py` (2 class-(b) failures at baseline; total 2)
  10. `tests/test_plans_rename_selectors.py` (7 class-(b) failures at baseline; total 7)
  11. `tests/test_production_baseline_same_commit.py` (3 class-(b) failures at baseline; total 3)
  12. `tests/test_production_checks_trace.py` (15 class-(b) failures at baseline; total 15)
  13. `tests/test_production_correction_turn.py` (6 class-(b) failures at baseline; total 6)
  - Depends on: E-01
  - Expected outcome: all non-live-repo unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: pending

- [ ] E-03 Convert the remaining 12 modules of Batch U07 inside `.aw/state/9zkk8s/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature):
  1. `tests/test_production_fix_it.py` (9 class-(b) failures at baseline; total 9)
  2. `tests/test_production_resume_handoff.py` (8 class-(b) failures at baseline; total 8)
  3. `tests/test_production_set_check.py` (14 class-(b) failures at baseline; total 14)
  4. `tests/test_prompts_attention.py` (1 class-(b) failures at baseline; total 1)
  5. `tests/test_prompts_index.py` (6 class-(b) failures at baseline; total 6)
  6. `tests/test_prompts_new.py` (1 class-(b) failures at baseline; total 1)
  7. `tests/test_question_drain.py` (2 class-(b) failures at baseline; total 2)
  8. `tests/test_question_parking.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_question_preflight.py` (3 class-(b) failures at baseline; total 3)
  10. `tests/test_question_visibility.py` (3 class-(b) failures at baseline; total 3)
  11. `tests/test_read_verb_zero_match_refusal.py` (1 class-(b) failures at baseline; total 1)
  12. `tests/test_readiness_absence_invariant.py` (4 class-(b) failures at baseline; total 4)
  - Depends on: E-02
  - Expected outcome: all non-live-repo unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: pending

- [ ] E-04 Run two verification commands inside `.aw/state/9zkk8s/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U07: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_orchestrator_status_gate.py tests/test_partition_set_cohesion.py tests/test_plan_priority_required.py tests/test_plan_readiness_recheck.py tests/test_plan_transition_gate.py tests/test_plans_archive.py tests/test_plans_archive_selectors.py tests/test_plans_group_order_preservation.py tests/test_plans_order_grammar.py tests/test_plans_rename_selectors.py tests/test_production_baseline_same_commit.py tests/test_production_checks_trace.py tests/test_production_correction_turn.py tests/test_production_fix_it.py tests/test_production_resume_handoff.py tests/test_production_set_check.py tests/test_prompts_attention.py tests/test_prompts_index.py tests/test_prompts_new.py tests/test_question_drain.py tests/test_question_parking.py tests/test_question_preflight.py tests/test_question_visibility.py tests/test_read_verb_zero_match_refusal.py tests/test_readiness_absence_invariant.py` (0 non-live-repo failures; any remaining failure must be an allowed `REPO_ROOT` schema-1 refusal listed in research report `6wh98r` Section 1 and recorded in F-03).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced into `@pytest.mark.core` tests inside mixed-tier modules).
  Record any rule-4 retirements in F-02 (or `none`) and any allowed live-repo refusals in F-03 (or `none`).
  - Depends on: E-03
  - Expected outcome: Batch U07 reaches 0 non-live-repo unmarked failures and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/9zkk8s/scratch add -A`) and write `git -C .aw/state/9zkk8s/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/9zkk8s/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 9zkk8s -- .aw/records/plans/pending/20261128-metastore-337-9zkk8s-convert-unmarked-test-batch-u07-25-modules-orchestrator-stat.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U07; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_plan_priority_required.py`, 4 of the 14 failures are the `rdg0qv` F-29 exact-spelling rows referenced by `x1mmdp` E-03; convert or retire those inline bullet-position pins under conversion rule 4 citing spec `4sd62s` Sections 4.1 through 4.3 in F-02 so `x1mmdp` E-03 verifies them passing cleanly. In `tests/test_plan_transition_gate.py`, the 2 class-(c) replay failures are resolved by prerequisite Order 329 (`3ekfua`, backlog `mquirg`), leaving 3 mechanical inline-text assertions.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/9zkk8s/scratch`. |
| F-02 | (written by E-04) | Conversion rule-4 retirements in Batch U07 with spec `4sd62s` clauses (or `none`). |
| F-03 | (written by E-04) | Allowed live-repository schema-1 refusals remaining in Batch U07 for `x1mmdp` F-03 (or `none`). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U07: 25 modules (`tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py`), 127 class-(b) mechanical failure nodes. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/9zkk8s/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U07.
3. E-03: Convert the remaining 12 modules of Batch U07.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U07 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U07 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
- Remaining unmarked test batches after U07: owned by Orders 338 through 340 (`q0vo0y` through `8ath4d`).
  - Carrier: q0vo0y
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U07 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U07 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/9zkk8s/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/9zkk8s/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/9zkk8s/scratch` showing 0 non-live-repo failures.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-03 modules in `.aw/state/9zkk8s/scratch` showing 0 non-live-repo failures.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output (0 non-live-repo failures), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U07 modules plus cumulative totals, passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py`, `git worktree list` showing `.aw/state/9zkk8s/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 9zkk8s` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:73tx2x` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/9zkk8s/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 9zkk8s -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

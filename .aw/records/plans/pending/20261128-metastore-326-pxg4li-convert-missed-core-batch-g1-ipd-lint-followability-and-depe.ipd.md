# IPD: Convert missed core batch G1 (ipd lint, followability, and dependency check) in the cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Backlog `dx2zh7`: batches A through F (`nv3upa` through `x3mig6`) covered 67 of the 86 core test modules in `89mtbl` F-04, leaving 15 core modules still failing (73 core failures total) on the post-`x3mig6` switched tree (`x1mmdp` F-08). Under the maintainer's Option 3 decision on `x1mmdp` `OQ-02`, the four highest-volume lint and dependency core modules (`tests/test_ipd_lint.py` [33], `tests/test_readers_ipd_lint.py` [8], `tests/test_ipd_followability.py` [5], and `tests/test_ipd_dependency_check.py` [3 core + 2 livecorpus], 49 of the 73 core failures) are converted first in batch G1 ahead of batch G2 (`rvwuqc`), the unmarked triage (`goesob`), and `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/pxg4li/scratch` with both cutover patches applied, sequenced after Order 325 (`0lt393`) and ahead of Order 327 (`rvwuqc`). Convert the 4 missed core batch G1 test modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_ipd_dependency_check.py`) under the shared `ldfefd` conversion rules so every fixture-built test passes on the switched tree (recording any rule-4 retirements in F-02 and the expected `livecorpus` `REPO_ROOT` refusals in F-03), and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:0lt393
- Status: to-review
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 326
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: pxg4li

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (dx2zh7 missed core batch G1)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (backlog dx2zh7, missed core batch G1).

## Goal

Convert the 4 missed core lint and dependency test modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, `tests/test_ipd_dependency_check.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every fixture-built test passes on both tiers while preserving all lint, followability, and dependency-check assertions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/pxg4li/scratch HEAD`; inside `.aw/state/pxg4li/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/pxg4li/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: pending

### Task group 2: convert missed core batch G1 (scratch worktree only)

- [ ] E-02 Convert `tests/test_ipd_lint.py` (33 core failures) and `tests/test_ipd_followability.py` (5 core failures, which imports `_conforming_child` from `tests/test_ipd_lint.py`) inside `.aw/state/pxg4li/scratch` under the shared conversion rules:
  1. Update `_conforming_child` and direct `lint_text` / `lint_file` helpers in `tests/test_ipd_lint.py` so tests exercising log-format plans pass `state=` (and `history_loader=` where `IPD-M107` or history rules are tested) or build log-backed on-disk fixtures through `RecordBuilder(repo).plan(...)` and lint via `lint_file`, while tests whose subject is specifically malformed inline text or missing mirror fields keep explicit literal inputs.
  2. Verify `tests/test_ipd_followability.py` passes with the updated `_conforming_child` (or a dedicated log-backed helper) with every followability rule assertion unweakened.
  3. Record any rule-4 test retirement (with its spec `4sd62s` clause) for F-02; stop and report if any failure indicates an unpatched production bug in `agent_workflows/ipd_lint.py`.
  - Depends on: E-01
  - Expected outcome: `tests/test_ipd_lint.py` and `tests/test_ipd_followability.py` pass on both tiers in `.aw/state/pxg4li/scratch` with zero weakened assertions.
  - Execution state: pending

- [ ] E-03 Convert `tests/test_readers_ipd_lint.py` (8 core failures) and `tests/test_ipd_dependency_check.py` (3 core failures plus 2 `livecorpus` `REPO_ROOT` refusals) inside `.aw/state/pxg4li/scratch` under the shared conversion rules:
  1. Update `_build_plan_text` and on-disk / `lint_text` fixtures in `tests/test_readers_ipd_lint.py` to build log-backed fixtures via `RecordBuilder` or supply `state=`/`history_loader=` directly to `ipd_lint.lint_text` and `ipd_lint.parse`, preserving all reader parity checks.
  2. Update `_plan` and `_spec` fixture helpers in `tests/test_ipd_dependency_check.py` to write log-format records via `RecordBuilder(repo)` instead of writing `text_only=True` files directly to disk, keeping every dependency-check assertion intact and leaving the 2 `livecorpus` tests that read `REPO_ROOT` unedited for F-03.
  - Depends on: E-02
  - Expected outcome: `tests/test_readers_ipd_lint.py` passes completely and `tests/test_ipd_dependency_check.py` passes all fixture-built tests (leaving only the 2 expected `livecorpus` `REPO_ROOT` refusals).
  - Execution state: pending

- [ ] E-04 Run all 4 batch G1 modules in `.aw/state/pxg4li/scratch` on the core tier (`python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`) AND on both tiers (`python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`). Record every rule-4 deletion with its spec `4sd62s` clause in F-02 (or "none") and every remaining refusal in F-03 (every F-03 entry MUST be a `"run aw migrate metadata"` refusal of a test reading this repository's own unmigrated `REPO_ROOT` records). Any other failure stops the plan here and is reported.
  - Depends on: E-03
  - Expected outcome: 0 failures on the core tier across all 4 modules; both-tier run fails ONLY on allowed `livecorpus` `REPO_ROOT` refusals recorded in F-03.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 In `.aw/state/pxg4li/scratch`, run `git add -A` and write `git diff --cached --binary $BASE` over `.aw/system/cutover/metastore-code.cutover.patch` in the executing checkout; remove the scratch worktree (`git worktree remove --force .aw/state/pxg4li/scratch`); run `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` in the executing checkout; verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits); and commit through `aw commit pxg4li -- .aw/records/plans/pending/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus batch G1's conversions; `tests/test_metastore_cutover_code_patch.py` passes; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed plan `2k5t16` (Step 0, OQ-01). The Option-3 serial chain runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257).
- Shared conversion rules (from `nv3upa`..`x3mig6`): (1) replace removed Phase-B API calls with `artifact_meta.create`/`artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field`/`assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder` under the `89mtbl` F-02 `text_only` contract (or pass explicit `state=`/`history_loader=` to pure `lint_text`/`parse` calls); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- Tests exercise code and assert on outcomes (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/pxg4li/scratch`. |
| F-02 | (written by E-04) | Every node id retired under conversion rule 4 with its spec `4sd62s` clause (or "none"). |
| F-03 | (written by E-04) | Every node id still failing across the 4 batch G1 modules on both tiers, each with its `"run aw migrate metadata"` refusal text (expected: the 2 `livecorpus` `REPO_ROOT` tests in `tests/test_ipd_dependency_check.py`). |
| F-04 | `x1mmdp` F-08 (run `run-20261128T034644Z-479405`) | Pre-conversion baseline across batch G1: `tests/test_ipd_lint.py` (33 core failures), `tests/test_readers_ipd_lint.py` (8 core failures), `tests/test_ipd_followability.py` (5 core failures), `tests/test_ipd_dependency_check.py` (3 core failures + 2 `livecorpus` `REPO_ROOT` refusals). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/pxg4li/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert `tests/test_ipd_lint.py` and `tests/test_ipd_followability.py`.
3. E-03: Convert `tests/test_readers_ipd_lint.py` and `tests/test_ipd_dependency_check.py`.
4. E-04: Run all 4 modules on the core tier and both tiers; record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert test_ipd_lint and test_ipd_followability"]
    E02 --> E03["E-03: Convert test_readers_ipd_lint and test_ipd_dependency_check"]
    E03 --> E04["E-04: Run core tier and both tiers; record F-02 and F-03"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing the four verified production/docs-patch defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`): prerequisite Order 325 (`0lt393`).
  - Carrier: 0lt393
- Converting the remaining 11 missed core modules and 2 unconverted slow modules to reach 0 core failures (`dx2zh7`): follow-on Order 327 (`rvwuqc`).
  - Carrier: rvwuqc
- Triaging the 234 unmarked failing modules across `make test-all` (`dx2zh7`): follow-on Order 328 (`goesob`).
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. All 4 batch G1 modules are explicitly converted in E-02/E-03 and run on both tiers in E-04.

## Required tests / validation

- Core-tier and both-tier pytest runs across all 4 batch G1 modules in `.aw/state/pxg4li/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.7 already define log-backed plan metadata and history validation.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/pxg4li/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py` summary line in `.aw/state/pxg4li/scratch` (0 failures).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the `python3 -m pytest -o addopts="" -m '' tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py` output in `.aw/state/pxg4li/scratch` showing 0 failures in `tests/test_readers_ipd_lint.py` and only the allowed `livecorpus` `REPO_ROOT` refusals (if any) in `tests/test_ipd_dependency_check.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste BOTH the core-tier run (`python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`, 0 failures) AND the both-tier run (`python3 -m pytest -o addopts="" -m '' ...`), together with populated F-02 and F-03 tables.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` run with all 3 tests PASSED, `git worktree list` showing `.aw/state/pxg4li/scratch` removed, `git status --short` confirming no live edits outside `- Scope-Paths:`, and the `aw commit pxg4li` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0lt393` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/pxg4li/scratch`. Scope fence: `- Scope-Paths:` names this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or edit production code silently outside scope (if a real production bug appears, stop and report). Honesty rule: paste the ACTUAL output of every command named in V-01 through V-05. Commits: commit only through `aw commit pxg4li -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

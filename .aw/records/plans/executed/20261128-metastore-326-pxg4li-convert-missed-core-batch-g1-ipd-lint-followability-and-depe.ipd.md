# IPD: Convert missed core batch G1 (ipd lint, followability, and dependency check) in the cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks remaining test-suite conversions for the metadata-store cutover. Earlier batches A through F (plans `nv3upa` through `x3mig6`) covered 67 of the 86 core test modules recorded in builder-switch plan `89mtbl` `F-04`, leaving 15 core modules still failing (73 core failures total) on the post-`x3mig6` switched tree (capstone plan `x1mmdp` `F-08`). Under the maintainer's Option 3 decision on `x1mmdp` open question `OQ-02`, the four highest-volume lint and dependency modules (`tests/test_ipd_lint.py` [33 core], `tests/test_readers_ipd_lint.py` [8 core], `tests/test_ipd_followability.py` [5 core], and `tests/test_ipd_dependency_check.py` [3 core plus 2 `livecorpus`], 49 of the 73 core failures) are converted first in batch G1 ahead of batch G2 (`rvwuqc`), the unmarked-tier triage (`goesob`), and capstone plan `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/pxg4li/scratch` with both cutover patches applied, sequenced after defect-fix plan `0lt393` (Order 325) and ahead of missed-core batch G2 plan `rvwuqc` (Order 327). Convert all four batch G1 test modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_ipd_dependency_check.py`) under the shared conversion rules from backlog item `ldfefd` so every fixture-built test (both `core` and unmarked tests in those four files) passes on the switched tree. Record any rule-4 test retirements in F-02 and the expected `livecorpus` `REPO_ROOT` refusals in F-03, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:0lt393
- Status: executed
- Review-Depth: complex
- Readiness: go-pending-approval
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

- 2026-11-28 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: pxg4li verified (set metastore, attempt 1).
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (dx2zh7 missed core batch G1)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (backlog dx2zh7, missed core batch G1).

## Goal

Convert the four missed core lint and dependency test modules (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_ipd_dependency_check.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every fixture-built test passes across all tiers while preserving all lint, followability, and dependency-check assertions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/pxg4li/scratch HEAD`. Inside `.aw/state/pxg4li/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/pxg4li/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: performed

### Task group 2: convert missed core batch G1 (scratch worktree only)

- [x] E-02 Convert `tests/test_ipd_lint.py` (33 core failures at baseline) and `tests/test_ipd_followability.py` (5 core failures at baseline, which imports `_conforming_child` from `tests/test_ipd_lint.py`) inside `.aw/state/pxg4li/scratch` under the shared conversion rules:
  1. Update `_conforming_child` (and the remaining `text_only=True` sites and direct `lint_text` / `lint_file` / `parse` helpers) in `tests/test_ipd_lint.py` so tests exercising log-format plans pass a companion `state=` (and `_history_loader=` on `ipd_lint.lint_text` where `IPD-M107`, `IPD-M112`, or `IPD-S405` history rules are tested; note `ipd_lint.parse` accepts `state=` and `path=` only, not `_history_loader=`) or build log-backed on-disk fixtures through `RecordBuilder(repo).plan(...)` and lint via `ipd_lint.lint_file`. Keep explicit literal inputs for tests whose subject is specifically malformed inline text or missing mirror fields.
  2. Update `tests/test_ipd_followability.py` (`_post_cutover`, `_with_items`, and its `ipd_lint.lint_text` calls) so `when`, `plan_role`, `scope_paths`, and `highest_e_allocated` reach the linter through a companion `artifact_meta.State` passed via `state=` (or through on-disk `RecordBuilder(repo).plan(...)` fixtures linted with `ipd_lint.lint_file`), keeping every `IPD-Z603` followability assertion unweakened.
  3. Record any rule-4 test retirement (with its spec `4sd62s` clause) for F-02. Stop and report if any failure indicates an unpatched production bug in `agent_workflows/ipd_lint.py`.
  - Depends on: E-01
  - Expected outcome: `tests/test_ipd_lint.py` and `tests/test_ipd_followability.py` pass on all tiers (`-o addopts="" -m ''`) in `.aw/state/pxg4li/scratch` with zero weakened assertions.
  - Execution state: performed

- [x] E-03 Convert `tests/test_readers_ipd_lint.py` (8 core failures at baseline) and `tests/test_ipd_dependency_check.py` (3 core failures plus 2 `livecorpus` `REPO_ROOT` refusals at baseline, plus unmarked tests in the same module) inside `.aw/state/pxg4li/scratch` under the shared conversion rules:
  1. Update `_build_plan_text` and `_write_tracked_plan` (and test call sites) in `tests/test_readers_ipd_lint.py` so on-disk fixtures are created via `RecordBuilder(repo).plan(...)` for `ipd_lint.lint_file` and `ipd_lint.run_lint`, and companion `ipd_lint.lint_text` parity calls receive `state=` and `_history_loader=` loaded from the companion `artifact_meta` log (preserving all reader parity checks and the `query_calls <= 2` single-scan assertion).
  2. Convert all five `text_only=True` fixture sites in `tests/test_ipd_dependency_check.py` (`_plan`, `_spec`, `_doc` passing a companion `state=` to `ipd_lint.parse` or linting an on-disk fixture, `_plan_from_spec`, and the inline `RecordBuilder().spec(..., text_only=True)` inside `FromSpecSchemaRecognitionTests`) to log-format records via `RecordBuilder(repo)` (or explicit `state=` on pure `parse` calls), keeping every dependency-check and `From-Spec` assertion intact and leaving the two `@pytest.mark.livecorpus` tests that read `REPO_ROOT` (`test_current_repo_not_mass_failed` and `test_current_repo_has_no_from_spec_findings`) unedited for F-03.
  - Depends on: E-02
  - Expected outcome: `tests/test_readers_ipd_lint.py` passes completely, and `tests/test_ipd_dependency_check.py` passes every fixture-built test (both `core` and unmarked), leaving only the expected `livecorpus` `REPO_ROOT` refusals.
  - Execution state: performed

- [x] E-04 Run all four batch G1 modules in `.aw/state/pxg4li/scratch` on both the default explicit-path suite (all `core` and unmarked non-slow, non-livecorpus tests: `python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`) AND the all-tiers suite including `livecorpus` (`python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`). Record every rule-4 deletion with its spec `4sd62s` clause in F-02 (or "none") and every remaining refusal in F-03 (every F-03 entry MUST be a `"run aw migrate metadata"` refusal of a test reading this repository's own unmigrated `REPO_ROOT` records). Any other failure stops the plan here and is reported.
  - Depends on: E-03
  - Expected outcome: 0 failures on the default explicit-path suite across all four modules; the all-tiers run fails ONLY on allowed `livecorpus` `REPO_ROOT` refusals recorded in F-03.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/pxg4li/scratch add -A`) and write `git -C .aw/state/pxg4li/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/pxg4li/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit pxg4li -- .aw/records/plans/pending/20261128-metastore-326-pxg4li-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus batch G1's conversions; all collected guard tests in `tests/test_metastore_cutover_code_patch.py` pass; the scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed bootstrap plan `2k5t16` (Step 0, OQ-01). The Option-3 serial chain runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`x3mig6`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder` under the `89mtbl` F-02 `text_only` contract (or pass explicit `state=` and `_history_loader=` to `ipd_lint.lint_text`, or `state=` to `ipd_lint.parse`); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git -C .aw/state/pxg4li/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on detached HEAD `43c0bd778` | Base tree id: `1c2543575ebec951cd11bbe3a51b8069800aed74`. |
| F-02 | E-02..E-04 conversion audit across all four batch G1 modules | none (0 tests retired under conversion rule 4; every test and assertion across `tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_ipd_dependency_check.py` is preserved unweakened). |
| F-03 | E-04 all-tiers run (`python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`) in `.aw/state/pxg4li/scratch` | 2 allowed `@pytest.mark.livecorpus` `REPO_ROOT` refusals, both failing with `agent_workflows.migrations.chain.MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.`: (1) `tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed`; (2) `tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings`. |
| F-04 | `x1mmdp` F-08 (run `run-20261128T034644Z-479405`) | Pre-conversion baseline across batch G1: `tests/test_ipd_lint.py` (33 core failures), `tests/test_readers_ipd_lint.py` (8 core failures), `tests/test_ipd_followability.py` (5 core failures), `tests/test_ipd_dependency_check.py` (3 core failures + 2 `livecorpus` `REPO_ROOT` refusals). |
| F-05 | Review static audit of post-patch `agent_workflows/ipd_lint.py::parse`, `agent_workflows/ipd_lint.py::lint_text`, `conftest.py::pytest_collection_modifyitems`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, and `tests/test_ipd_dependency_check.py` | `ipd_lint.lint_text` takes `state=` and `_history_loader=` (leading underscore, not `history_loader=`); `ipd_lint.parse` takes `state=` and `path=` only; `tests/test_readers_ipd_lint.py` calls `lint_file`, `lint_text`, and `run_lint` (not `parse`); `tests/test_ipd_followability.py` mutates `- Highest E allocated: 01` in text before calling `lint_text` without `state=`; `tests/test_ipd_dependency_check.py` has five `text_only=True` sites (`_plan`, `_spec`, `_doc`, `_plan_from_spec`, and inline `FromSpecSchemaRecognitionTests`) and mixes `@pytest.mark.core` with unmarked tests that explicit-path `pytest` executes because `conftest.py` applies the `core` filter only on bare `TESTPATHS` invocations. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/pxg4li/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert `tests/test_ipd_lint.py` and `tests/test_ipd_followability.py`.
3. E-03: Convert `tests/test_readers_ipd_lint.py` and `tests/test_ipd_dependency_check.py`.
4. E-04: Run all four modules on the default explicit-path suite and the all-tiers suite; record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert test_ipd_lint and test_ipd_followability"]
    E02 --> E03["E-03: Convert test_readers_ipd_lint and test_ipd_dependency_check"]
    E03 --> E04["E-04: Run explicit-path and all-tiers suites; record F-02 and F-03"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing the four verified production and documentation-patch defects (backlog items `ysg51c`, `xozued`, `tceuo7`, `do9t8w`): prerequisite Order 325 (`0lt393`).
  - Carrier: 0lt393
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- Converting the remaining 11 missed core modules and 2 unconverted slow modules to reach 0 core failures (backlog item `dx2zh7`): follow-on Order 327 (`rvwuqc`).
  - Carrier: rvwuqc
- Triaging the 234 unmarked failing modules across `make test-all` (backlog item `dx2zh7`): follow-on Order 328 (`goesob`).
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. All four batch G1 modules (including all five `text_only=True` sites in `tests/test_ipd_dependency_check.py`) are explicitly converted in E-02/E-03 and run across all tiers in E-04.

## Required tests / validation

- Default explicit-path (all `core` and unmarked non-slow, non-livecorpus) and all-tiers (`-o addopts="" -m ''`) pytest runs across all four batch G1 modules in `.aw/state/pxg4li/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1, 4.2, 4.3, and 4.4 already define log-backed plan metadata, event logs, `artifact_meta.py`, and linter consumer behavior.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/pxg4li/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
    - Commands run in the lane checkout (all exited 0):
      ```text
      git worktree add --detach .aw/state/pxg4li/scratch HEAD
      git -C .aw/state/pxg4li/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch
      BASE=$(git -C .aw/state/pxg4li/scratch write-tree)
      git -C .aw/state/pxg4li/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch
      ```
    - Output:
      ```text
      Preparing worktree (detached HEAD 43c0bd778)
      HEAD is now at 43c0bd778 closed by aw agy run: IPD 0lt393 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md); evidence .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
      BASE=1c2543575ebec951cd11bbe3a51b8069800aed74
      .aw/system/cutover/metastore-code.cutover.patch:37795: new blank line at EOF.
      +
      warning: 1 line adds whitespace errors.
      APPLY_CODE_EXIT=0
      ```
    - Base tree id recorded in F-01: `1c2543575ebec951cd11bbe3a51b8069800aed74`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py` summary line in `.aw/state/pxg4li/scratch` (all collected tests PASSED, 0 failures).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py` in `.aw/state/pxg4li/scratch` (exit 0):
      ```text
      Using --randomly-seed=1687432362
      collected 84 items

      tests/test_ipd_lint.py ........                                          [  9%]
      tests/test_ipd_followability.py .......                                  [ 17%]
      tests/test_ipd_lint.py ................................................. [ 76%]
      ....................                                                     [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================= 84 passed in 41.77s ==============================
      ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `python3 -m pytest -o addopts="" -m '' tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py` output in `.aw/state/pxg4li/scratch` showing 0 failures in `tests/test_readers_ipd_lint.py` and only the allowed `livecorpus` `REPO_ROOT` refusals (if any) in `tests/test_ipd_dependency_check.py`.
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -m '' tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py` in `.aw/state/pxg4li/scratch` (0 failures in `tests/test_readers_ipd_lint.py`, 0 failures in fixture-built `tests/test_ipd_dependency_check.py`, 2 allowed `livecorpus` `REPO_ROOT` refusals):
      ```text
      Using --randomly-seed=750811267
      collected 23 items

      tests/test_ipd_dependency_check.py FF                                    [  8%]
      tests/test_readers_ipd_lint.py ...........                               [ 56%]
      tests/test_ipd_dependency_check.py ..........                            [100%]

      =========================== short test summary info ============================
      FAILED tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed
      FAILED tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings
      ======================== 2 failed, 21 passed in 11.45s =========================
      ```
    - Both failed `livecorpus` tests raised `agent_workflows.migrations.chain.MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste BOTH the default explicit-path run (`python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`, 0 failures across all `core` and unmarked non-slow/non-livecorpus tests) AND the all-tiers run (`python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`), together with populated F-02 and F-03 tables.
  - Observed evidence:
    - Default explicit-path run (`python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`) in `.aw/state/pxg4li/scratch` (exit 0):
      ```text
      ........................................................................ [ 74%]
      .........................                                                [100%]
      NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      WARNING: 2 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
          2.62s  tests/test_ipd_dependency_check.py::PhasedLintTests::test_lint_file_resolves_the_repo_aware_rules_at_a_blocking_phase
          2.49s  tests/test_ipd_dependency_check.py::EvaluatorRuleMatrixTests::test_every_dependency_shape_produces_its_own_rule
      97 passed in 7.62s
      ```
    - All-tiers run (`python3 -m pytest -o addopts="" -m '' tests/test_ipd_lint.py tests/test_ipd_followability.py tests/test_readers_ipd_lint.py tests/test_ipd_dependency_check.py`) in `.aw/state/pxg4li/scratch`:
      ```text
      Using --randomly-seed=1554035706
      collected 107 items

      tests/test_ipd_lint.py ........                                          [  7%]
      tests/test_ipd_dependency_check.py FF                                    [  9%]
      tests/test_readers_ipd_lint.py ...........                               [ 19%]
      tests/test_ipd_followability.py .......                                  [ 26%]
      tests/test_ipd_lint.py ................................................. [ 71%]
      ....................                                                     [ 90%]
      tests/test_ipd_dependency_check.py ..........                            [100%]

      =========================== short test summary info ============================
      FAILED tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed
      FAILED tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings
      ======================== 2 failed, 105 passed in 52.48s ========================
      ```
    - F-02 populated (`none`); F-03 populated with both allowed `livecorpus` `REPO_ROOT` `"run aw migrate metadata"` refusals.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run with all collected guard tests PASSED (0 failed, 0 skipped, exit 0, confirming the cumulative patch applies cleanly over `HEAD` plus the documentation patch, touches files, and rejects a broken patch), `git worktree list` showing `.aw/state/pxg4li/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit pxg4li` output naming the commit hash.
  - Observed evidence:
    - `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` (four batch G1 files plus cumulative totals):
      ```text
       tests/test_ipd_dependency_check.py                 |  159 +
       tests/test_ipd_followability.py                    |   36
       tests/test_ipd_lint.py                             |  925 ++++-
       tests/test_readers_ipd_lint.py                     |  407 +-
       172 files changed, 32733 insertions(+), 21153 deletions(-)
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in executing checkout (exit 0):
      ```text
      Using --randomly-seed=530643796
      collected 3 items

      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [ 33%]
      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [ 66%]
      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 3 passed in 0.52s ===============================
      ```
    - `git worktree list` after `git worktree remove --force .aw/state/pxg4li/scratch`: only `[main]` and `[aw/lane/pxg4li]` remain (`.aw/state/pxg4li/scratch` removed; `grep -c "pxg4li/scratch"` returned `0`).
    - `git status --short` before committing patch: ` M .aw/system/cutover/metastore-code.cutover.patch` (only declared `- Scope-Paths:` modified; zero live code or test edits).
    - `aw commit pxg4li -m "metastore(pxg4li): convert missed core batch G1 in cutover code patch" -- .aw/system/cutover/metastore-code.cutover.patch` (exit 0):
      ```text
      aw commit: committed 1 path(s): 9c4e1b8feb56d89db56ce93d3eb202f7da1e497c
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0lt393` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/pxg4li/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or edit production code silently outside scope (if a real production bug appears, stop and report), and justify any out-of-scope edit with `--scope-reason` or any declared-but-unmodified path with `--scope-ack` at `aw ipd finalize`. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit pxg4li -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

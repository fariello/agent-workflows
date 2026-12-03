# IPD: Convert 5 post-migration live-corpus tests in cutover code patch

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), 5 live-corpus tests failed in post-migration `make test-all` on the migrated schema-2 clone because they still inspect migrated `.aw/records/` Markdown files for removed legacy inline bullet metadata or `## Workflow history` sections instead of reading schema-2 logs through `artifact_meta` (backlog `wi0btu`): (1) `tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness` calls `ipd_lint.lint_text` without log state (50 false `IPD-M113` failures); (2) `tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4::test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies` calls `ipd_lint.orchestrator_row_conformance(text)` without log state (`len(res.rows) == 0`); (3) `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_table_owner_ids_resolve` regexes `- Order:` and `- Set:` from raw plan Markdown in `_spec_5_5_owner_problems_scan`; (4) `tests/test_history_order.py::DerivationIsUnchangedTests::test_whole_tree_derivation_is_unchanged` reads `loose_id` and `ipd_lifecycle.derive_plan_status(text)` from raw migrated terminal plan text instead of log history; and (5) `tests/test_review_record_classifier.py::TestPerItemRegression::test_ycg597_tooled_line_does_not_shadow_a_reject` passes `REPO_ROOT` to `plan_readiness.approval_refusals(REPO_ROOT, "fixture.ipd.md", plan_text=text)`, causing the real migrated `.aw/records/meta/ycg597.jsonl` in `REPO_ROOT` to shadow the in-memory `plan_text` fixture.
- Scope: Strictly inside an isolated `HEAD`-based scratch worktree (`.aw/state/mozn7l/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied, update those 5 live-corpus tests to work cleanly on both migrated schema-2 repositories (reading metadata/history via `artifact_meta` or using an isolated temp `repo_root` for in-memory fixtures), verify all 5 modules pass on a schema-2 migrated copy (and pass `ruff 0.4.4` check/format), regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `$BASE`, remove the scratch worktree, and verify cutover patch guards and bare core pytest on `main`. Make no live edits to those 5 test modules on `main`.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-353-mozn7l-convert-5-post-migration-live-corpus-tests-in-cutover-code-p.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:heujjc
- Status: to-review
- Review-Depth: standard
- Short-Description: Convert 5 live-corpus tests in metastore-code.cutover.patch to read schema-2 metadata logs under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: wi0btu
- Blocks-Release: next
- Set: metastore
- Order: 353
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: mozn7l

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Update the 5 post-migration live-corpus tests inside `.aw/system/cutover/metastore-code.cutover.patch` so all 5 pass cleanly against migrated schema-2 `.aw/records/meta/<id6>.jsonl` logs without weakening any regression guard.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and convert the 5 tests

- [ ] E-01 Create a detached scratch worktree at `.aw/state/mozn7l/scratch`: run `git worktree add --detach .aw/state/mozn7l/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`.
  - Depends on: none
  - Expected outcome: Scratch worktree cleanly holds `HEAD` + docs patch (`BASE`) + code patch ready for targeted edits.
  - Execution state: pending

- [ ] E-02 Inside `.aw/state/mozn7l/scratch`, update the first 3 live-corpus tests to read schema-2 log metadata through `artifact_meta` / `ipd_lint`:
  1. `tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness`: use `L.lint_file(plan, checkpoint="author")` (or load `state` via `artifact_meta.read_state` / `artifact_meta.read` and pass `doc=L.parse(text, state=state)` into `L.lint_text`) inside `artifact_meta.scan_once()` so `Readiness` is loaded from `.aw/records/meta/<id6>.jsonl` on migrated plans.
  2. `tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4::test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies`: load `d1u4sy`'s `artifact_meta.State` (`artifact_meta.read("d1u4sy", ...)` or `ipd_lint.lint_file` / `lint.parse(text, state=state)`) and pass `doc=doc` into `lint.orchestrator_row_conformance(text, doc=doc)` (and read `h9cbn4`'s dependencies via `artifact_meta.State` / log metadata if `h9cbn4` also reads inline bullets).
  3. `tests/test_fixfirst_end_to_end.py::_spec_5_5_owner_problems_scan`: read `order`, `set`, and `status` from `artifact_meta.read(cited_id, project_context=...)` (inside the already-open `artifact_meta.scan_once()` context) instead of regex-matching `- Order:` and `- Set:` in raw migrated plan Markdown.
  - Depends on: E-01
  - Expected outcome: All 3 live-corpus tests read real log metadata (`Readiness`, `Kind`, `Order`, `Set`, `Status`, `Item-Dependencies`) from `.aw/records/meta/<id6>.jsonl` on a migrated schema-2 tree.
  - Execution state: pending

- [ ] E-03 Inside `.aw/state/mozn7l/scratch`, update the remaining 2 live-corpus tests:
  1. `tests/test_history_order.py::_compare_plan_derivations`: inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`, resolve each terminal plan's `id6` from `artifact_meta.read_front_matter(text)` (or `artifact_meta.read_by_path`), and derive its status from its schema-2 event log (`artifact_meta.history(id6, ...)` / `il.derive_status_from_events` over the logged legacy/transition history lines) so the live derivation is faithfully compared against `tests/fixtures/derive_plan_status_baseline.json` (preserving the `>= 700` size floor and `>= 95%` coverage check).
  2. `tests/test_review_record_classifier.py::TestPerItemRegression` (`test_ycg597_tooled_line_does_not_shadow_a_reject`, `test_nwrb0j_review_word_label_on_a_non_review_act_is_not_a_verdict`, and `test_gv36a7_out_of_vocab_verdict_is_unknown_not_negative`): pass an isolated temporary directory (via `tempfile.TemporaryDirectory()`) instead of `REPO_ROOT` to `plan_readiness.approval_refusals(...)` (and write log-backed fixtures in that temp directory if `approval_refusals` reads schema-2 logs) so real migrated logs under `REPO_ROOT/.aw/records/meta/` (specifically `ycg597.jsonl`) never shadow the synthetic in-memory test fixture.
  - Depends on: E-01
  - Expected outcome: Both `tests/test_history_order.py` and `tests/test_review_record_classifier.py` pass cleanly on a migrated schema-2 repository with all regression assertions intact.
  - Execution state: pending

### Task group 2: verify under `ruff 0.4.4` and against migrated fixtures, regenerate code patch, and validate

- [ ] E-04 Inside `.aw/state/mozn7l/scratch`:
  1. Format and lint all 5 modified test files using **`ruff 0.4.4`** (from pre-commit cache, matching `.pre-commit-config.yaml` `rev: v0.4.4`), verifying `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, EOF newline, and trailing-whitespace all pass with 0 findings.
  2. Verify each of the 5 updated tests passes on schema-2 log-backed fixtures (for example running `pytest` on all 5 modules in scratch where non-live-corpus tests pass and running a focused migrated-corpus probe on `test_every_nonterminal_plan_at_gated_status_carries_readiness`, `test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies`, `test_e05_spec_5_5_table_owner_ids_resolve`, `test_whole_tree_derivation_is_unchanged`, and `test_ycg597_tooled_line_does_not_shadow_a_reject` against a temp migrated subset/clone or verifying schema-2 log resolution without failing on schema-1 live `REPO_ROOT`).
  3. Stage all scratch changes (`git -C .aw/state/mozn7l/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/mozn7l/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove `.aw/state/mozn7l/scratch` via `git worktree remove --force .aw/state/mozn7l/scratch`.
  - Depends on: E-02, E-03
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` passes `ruff 0.4.4` and schema-2 verification for all 5 tests, and `.aw/state/mozn7l/scratch` is removed.
  - Execution state: pending

- [ ] E-05 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified, run `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: Both cutover patch guard suites and bare core pytest exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- All 5 test files (`tests/test_ipd_lint.py`, `tests/test_orchestrator_shape_composed.py`, `tests/test_fixfirst_end_to_end.py`, `tests/test_history_order.py`, `tests/test_review_record_classifier.py`) already have hunks in `.aw/system/cutover/metastore-code.cutover.patch`; these 5 specific live-corpus methods were skipped during pre-migration testing because `REPO_ROOT` is still schema 1 before `cxxmyv`.
- `agent_workflows/ipd_lint.py::parse(text, *, state=...)` and `lint_file(path, ...)` load metadata from `artifact_meta` logs when `state` is supplied or `lint_file` is used; calling `lint_text(text)` or `orchestrator_row_conformance(text)` without `state`/`doc` sees only the two-key YAML mirror (`id`, `status`).
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4`; every edited test file inside `.aw/system/cutover/metastore-code.cutover.patch` must be formatted with `ruff 0.4.4`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `wi0btu`) | Five live-corpus tests failed on the migrated schema-2 clone because they parsed migrated `.ipd.md` text directly for legacy inline bullets/history or passed `REPO_ROOT` (whose migrated `ycg597.jsonl` log shadowed an in-memory fixture). |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/mozn7l/scratch` on `HEAD` + docs patch (`BASE`) + code patch.
2. E-02: Update `tests/test_ipd_lint.py`, `tests/test_orchestrator_shape_composed.py`, and `tests/test_fixfirst_end_to_end.py` in scratch to load log state via `artifact_meta` / `lint_file`.
3. E-03: Update `tests/test_history_order.py` and `tests/test_review_record_classifier.py` in scratch for schema-2 log derivation and temp-repo fixture isolation.
4. E-04: Verify `ruff 0.4.4` and schema-2 behavior in scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, and remove scratch.
5. E-05: Verify `git status --short`, both cutover patch guards, and bare core pytest on `main`.

## Deferred / out of scope (with reason)

- Adapting `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` for post-cutover schema-2 `REPO_ROOT` (Order 354, `830ru9`, backlog `g2x1a4`).
  - Carrier: 830ru9
- Full clone cutover rehearsal verifying 0 post-migration `make test-all` failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (the 5 named test modules) and this plan.
- Under-scope: none. Covers all 5 post-migration live-corpus test failures reported in backlog `wi0btu`.

## Required tests / validation

- Inside `.aw/state/mozn7l/scratch` (E-04): `ruff 0.4.4` `check`, `check --select F811 --target-version py312`, `format --check` on all 5 files, plus pytest verification of all 5 updated tests on schema-2 fixtures/logs
- On `main` (E-05): `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch updates aligning 5 live-corpus tests with spec `4sd62s` schema-2 metadata storage.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and `git -C .aw/state/mozn7l/scratch status --short` confirming both patches applied cleanly in scratch.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/mozn7l/scratch diff -- tests/test_ipd_lint.py tests/test_orchestrator_shape_composed.py tests/test_fixfirst_end_to_end.py` showing log-aware metadata reads for all 3 tests.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git -C .aw/state/mozn7l/scratch diff -- tests/test_history_order.py tests/test_review_record_classifier.py` showing schema-2 log derivation in `_compare_plan_derivations` and isolated temp `repo_root` in `TestPerItemRegression`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `ruff --version` (`0.4.4`) check/format outputs (exit 0), scratch-tree schema-2 test verification output for all 5 updated tests (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/mozn7l/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:heujjc` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares only this plan and `.aw/system/cutover/metastore-code.cutover.patch`. Perform all test edits strictly inside `.aw/state/mozn7l/scratch`, never modifying the 5 test files or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an existing regression assertion (keep the `>= 700` baseline floor and `>= 95%` coverage check in `tests/test_history_order.py`). Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit mozn7l -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

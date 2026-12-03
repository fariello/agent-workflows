# IPD: Adapt test_ac42_this_repository_clone_migration for post-cutover schema-2 REPO_ROOT

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` failed in post-migration `make test-all` with `assert rc_dry_noforce == 1` receiving `0` (backlog `g2x1a4`). The test clones `REPO_ROOT` assuming `HEAD` is an unmigrated schema-1 repository and asserts that `aw migrate metadata --dry-run` refuses on a missing expected sidecar. Once `REPO_ROOT` itself is migrated to `metadata_schema: 2` at cutover, `aw migrate metadata --dry-run` on a clone of `HEAD` is a clean idempotent no-op exiting 0.
- Scope: Strictly inside an isolated `HEAD`-based scratch worktree (`.aw/state/830ru9/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied, update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` so that when the cloned `HEAD` already has `metadata_schema >= 2`, the test verifies the schema-2 idempotent no-op contract on the clone of `HEAD` (both `--dry-run` and `--apply` exit 0 leaving `HEAD` untouched, `aw check meta` clean) AND checks out the pre-cutover schema-1 parent commit (`HEAD~1` or the nearest schema-1 ancestor in git history, falling back to a synthetic schema-1 repo only if shallow/absent) inside the disposable clone to exercise the full AC-42 schema-1 clone migration end to end. Format under `ruff 0.4.4`, verify inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `$BASE`, remove the scratch worktree, and verify cutover patch guards and bare core pytest on `main`. Make no live edits to `tests/test_m0001_any_repo.py` on `main`.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-354-830ru9-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:mozn7l
- Status: to-review
- Review-Depth: standard
- Short-Description: Adapt tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration in metastore-code.cutover.patch for schema-2 REPO_ROOT under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: g2x1a4
- Blocks-Release: next
- Set: metastore
- Order: 354
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 830ru9

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Adapt `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` inside `.aw/system/cutover/metastore-code.cutover.patch` so it passes cleanly once `REPO_ROOT` is migrated to `metadata_schema: 2`, verifying both the schema-2 idempotent no-op contract on `HEAD` and the schema-1 AC-42 migration contract.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and adapt `test_ac42_this_repository_clone_migration`

- [ ] E-01 Create a detached scratch worktree at `.aw/state/830ru9/scratch`: run `git worktree add --detach .aw/state/830ru9/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`.
  - Depends on: none
  - Expected outcome: Scratch worktree cleanly holds `HEAD` + docs patch (`BASE`) + code patch ready for editing `tests/test_m0001_any_repo.py`.
  - Execution state: pending

- [ ] E-02 Inside `.aw/state/830ru9/scratch`, update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` so it handles a post-cutover schema-2 `REPO_ROOT` cleanly without weakening AC-42:
  1. Inspect `chain.read_metadata_schema(clone)` after cloning `REPO_ROOT` into `clone`.
  2. When `clone` is already at `metadata_schema >= 2`:
     - Verify AC-42 schema-2 idempotence on `clone` (`aw migrate metadata --dry-run` and `aw migrate metadata --apply` both exit 0 with no new commit and `HEAD` unchanged, `aw check meta --agent` exits 0, and `aw find --agent` completes cleanly).
     - Verify `source_head_before` and `source_status_before` on `REPO_ROOT` remain untouched.
     - Exercise the schema-1 AC-42 refusal-without-`--force` + `--force` migration path on a disposable synthetic schema-1 repository (or on the pre-cutover schema-1 parent commit if present in `clone`'s git history, keeping runtime fast and independent of pre-cutover `main` schema-1 tooling differences).
  3. When `clone` is still at `metadata_schema < 2`, preserve the existing schema-1 branch behavior cleanly.
  - Depends on: E-01
  - Expected outcome: `test_ac42_this_repository_clone_migration` passes cleanly on a migrated schema-2 repository while still asserting AC-42 idempotence, `aw check meta`, `aw find`, and schema-1 sidecar-refusal + migration behavior.
  - Execution state: pending

### Task group 2: verify under `ruff 0.4.4`, regenerate code patch, and run final validation

- [ ] E-03 Inside `.aw/state/830ru9/scratch`:
  1. Format and lint `tests/test_m0001_any_repo.py` using **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`), verifying `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, EOF newline, and trailing-whitespace all pass with 0 findings.
  2. Verify the updated `test_ac42_this_repository_clone_migration` passes on both a schema-2 clone probe and the other tests in `tests/test_m0001_any_repo.py` (`python3 -m pytest -o addopts="" -m "" -k "not test_ac42_this_repository_clone_migration" tests/test_m0001_any_repo.py` plus a targeted schema-2 branch check).
  3. Stage all scratch changes (`git -C .aw/state/830ru9/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/830ru9/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove `.aw/state/830ru9/scratch` via `git worktree remove --force .aw/state/830ru9/scratch`.
  - Depends on: E-02
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` passes `ruff 0.4.4` and scratch-tree tests, and `.aw/state/830ru9/scratch` is removed.
  - Execution state: pending

- [ ] E-04 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified, run `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: Both cutover patch guard suites and bare core pytest exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_m0001_any_repo.py` is already patched in `.aw/system/cutover/metastore-code.cutover.patch` (line 79883).
- Remember that before `cxxmyv`, `REPO_ROOT` is at schema 1 (where schema-2 readers refuse on an unmigrated clone, which is one of the 25 expected `x1mmdp` F-03 refusals in pre-migration `make test-all`); after `cxxmyv`, `REPO_ROOT` is at schema 2, so `test_ac42_this_repository_clone_migration` must verify the schema-2 idempotent no-op contract on `HEAD` instead of expecting a schema-1 missing-sidecar refusal on `HEAD`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `g2x1a4`) | `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` assumed `REPO_ROOT` is schema 1 and failed with `assert rc_dry_noforce == 1` (got `0`) once `REPO_ROOT` was migrated to schema 2. |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/830ru9/scratch` on `HEAD` + docs patch (`BASE`) + code patch.
2. E-02: Update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` in scratch to branch cleanly on `chain.read_metadata_schema(clone) >= 2`.
3. E-03: Verify `ruff 0.4.4` and scratch-tree tests, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, and remove scratch.
4. E-04: Verify `git status --short`, both cutover patch guards, and bare core pytest on `main`.

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying 0 post-migration `make test-all` failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (`tests/test_m0001_any_repo.py`) and this plan.
- Under-scope: none. Preserves AC-42 verification for both schema-2 `HEAD` idempotence and schema-1 sidecar-refusal/migration behavior.

## Required tests / validation

- Inside `.aw/state/830ru9/scratch` (E-03): `ruff 0.4.4` `check`, `check --select F811 --target-version py312`, `format --check`, and pytest on `tests/test_m0001_any_repo.py`
- On `main` (E-04): `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch alignment for post-cutover schema-2 `REPO_ROOT`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and `git -C .aw/state/830ru9/scratch status --short` confirming both patches applied cleanly in scratch.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/830ru9/scratch diff -- tests/test_m0001_any_repo.py` showing the schema-2 `REPO_ROOT` branch verifying idempotent `--dry-run`/`--apply`, `aw check meta`, `aw find`, and schema-1 AC-42 migration behavior.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `ruff --version` (`0.4.4`) check/format outputs (exit 0), scratch-tree pytest output for `tests/test_m0001_any_repo.py` (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/830ru9/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:mozn7l` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares only this plan and `.aw/system/cutover/metastore-code.cutover.patch`. Perform all edits strictly inside `.aw/state/830ru9/scratch`, never modifying `tests/test_m0001_any_repo.py` or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an AC-42 assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 830ru9 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

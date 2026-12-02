# IPD: Replace retired INDEX.md allowlist fixture in test_agents_block_target_neutral in cutover code patch

- Date: 2026-12-01
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261201T214211Z-960006`) observed 1 test failure in `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` on the patched schema-2 clone during `make test-all` (`AssertionError: Expected exactly 1 finding for .aw/nope/README.md, got 2 findings` including `doctor.dangling-doc-reference` for `INDEX.md`, backlog `owalp5`). Plan `i1gsan` E-02 removed retired `"INDEX.md"` from `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` inside `.aw/system/cutover/metastore-code.cutover.patch`, but `tests/test_agents_block_target_neutral.py` still embeds `"Contains allowlisted `TODO.md` and `INDEX.md`.\n"` as an allowlisted fixture string and is absent from the code patch.
- Scope: Inside an isolated `HEAD`-based scratch worktree (`.aw/state/4xjdl3/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied, update the fixture string in `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` from `` `INDEX.md` `` to `` `CONTRIBUTING.md` `` (an active member of the post-cutover `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`). Verify formatting and linting under pre-commit-cache `ruff 0.4.4`, verify all collected tests in `tests/test_agents_block_target_neutral.py` pass inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `$BASE` (confirming only the 1-line hunk for `tests/test_agents_block_target_neutral.py` was added), remove the scratch worktree, and verify live `tests/test_agents_block_target_neutral.py`, cutover patch guards, and bare core `pytest` on `main`. Make no live edits to `tests/test_agents_block_target_neutral.py` on `main`.
- Scope-Paths: .aw/records/plans/pending/20261201-metastore-348-4xjdl3-replace-retired-index-md-allowlist-fixture-in-test-agents-bl.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:696d5y
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Replace retired INDEX.md allowlist fixture with CONTRIBUTING.md in tests/test_agents_block_target_neutral.py inside metastore-code.cutover.patch
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: owalp5
- Blocks-Release: next
- Set: metastore
- Order: 348
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 4xjdl3

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-02 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 4xjdl3 verified (set metastore, attempt 1).
- 2026-12-02 approved (aw set): status set to approved
- 2026-12-02 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-12-02 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002 FIXED
- 2026-12-02 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 run-20261201T214211Z-960006 findings
- 2026-12-02 draft (antigravity/gemini): created.

## Goal

Bring every test in `tests/test_agents_block_target_neutral.py` (5 collected at authoring) to pass on the post-cutover schema-2 tree inside `.aw/system/cutover/metastore-code.cutover.patch` by replacing the retired `INDEX.md` allowlist fixture with the active allowlist entry `CONTRIBUTING.md`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and update allowlist fixture

- [x] E-01 Create a detached scratch worktree at `.aw/state/4xjdl3/scratch` following the `2k5t16` scratch procedure: run `git worktree add --detach .aw/state/4xjdl3/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`. Confirm `python3 -m pytest -o addopts="" -m "" tests/test_agents_block_target_neutral.py` reproduces the baseline failure in `test_probe_filtering_and_edge_cases` on `INDEX.md` (1 of 5 failing at authoring).
  - Depends on: none
  - Expected outcome: Scratch worktree holds `HEAD` plus docs patch (`BASE`) plus code patch cleanly, and running `tests/test_agents_block_target_neutral.py` reproduces the unexpected `INDEX.md` finding failure in `test_probe_filtering_and_edge_cases`.
  - Execution state: performed

- [x] E-02 Strictly inside `.aw/state/4xjdl3/scratch`, update `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` so the allowlisted-filenames line reads `"Contains allowlisted `TODO.md` and `CONTRIBUTING.md`.\n"` (matching the active post-cutover members of `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`: `TODO.md`, `CONTRIBUTING.md`, `.aw/state/index.db`, `.aw/config/research-models.toml`, and `.aw/inbox/`). Do not change any other assertion in `test_probe_filtering_and_edge_cases` or modify `agent_workflows/doctor.py`.
  - Depends on: E-01
  - Expected outcome: `test_probe_filtering_and_edge_cases` continues to assert that `.aw/nope/README.md` is the sole `doctor.dangling-doc-reference` finding while placeholders, globs, slash commands, and active allowlisted filenames (`TODO.md` and `CONTRIBUTING.md`) are filtered out.
  - Execution state: performed

### Task group 2: verify under `ruff 0.4.4`, regenerate code patch, and run final validation

- [x] E-03 Inside `.aw/state/4xjdl3/scratch`, verify pre-commit-cache **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3`) `check`, `check --select F811 --target-version py312`, `format --check`, end-of-file (EOF) newline, and trailing-whitespace all pass with 0 findings on `tests/test_agents_block_target_neutral.py`, and run `python3 -m pytest -o addopts="" -m "" -v tests/test_agents_block_target_neutral.py` (all collected tests pass, 0 failed). Stage all scratch changes (`git -C .aw/state/4xjdl3/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/4xjdl3/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, verify `git diff -- .aw/system/cutover/metastore-code.cutover.patch` confirms only the 1-line hunk for `tests/test_agents_block_target_neutral.py` was added (no unintended changes to other files in the code patch), and remove the scratch worktree via `git worktree remove --force .aw/state/4xjdl3/scratch`.
  - Depends on: E-02
  - Expected outcome: All collected tests in `tests/test_agents_block_target_neutral.py` pass with 0 failures on the switched tree, pre-commit-cache `ruff 0.4.4` exits 0 with zero rewrites, `.aw/system/cutover/metastore-code.cutover.patch` is regenerated cleanly against `$BASE` with only the target test hunk added, and `.aw/state/4xjdl3/scratch` is removed.
  - Execution state: performed

- [x] E-04 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified (no live edit to `tests/test_agents_block_target_neutral.py`), and run `python3 -m pytest -m "" tests/test_agents_block_target_neutral.py` plus `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` followed by the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: All collected tests in live `tests/test_agents_block_target_neutral.py`, both cutover patch guard suites, and the bare core test suite exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- In `.aw/system/cutover/metastore-code.cutover.patch`, `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` contains exactly five entries: `".aw/state/index.db"`, `"TODO.md"`, `"CONTRIBUTING.md"`, `".aw/config/research-models.toml"`, and `".aw/inbox/"`. Note that `"DECISIONS.md"` is NOT in `_DANGLING_REF_ALLOWLIST`, so `"CONTRIBUTING.md"` is the verified active allowlist entry to pair with `"TODO.md"`.
- `tests/test_agents_block_target_neutral.py` sets `pytestmark = pytest.mark.slow` (not `pytest.mark.core`), so scratch-tree and live runs of that module must pass `-m ""` (and `-o addopts=""` in scratch) to avoid deselection by the default core filter.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached under the local pre-commit cache, distinct from venv `ruff 0.16.3` on `PATH`); verify formatting and linting under pre-commit-cache `ruff 0.4.4` before regenerating `.aw/system/cutover/metastore-code.cutover.patch`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261201T214211Z-960006` (`02-5qyba0.json`, backlog `owalp5`) and `.aw/system/cutover/metastore-code.cutover.patch` (`agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`) | Plan `i1gsan` removed `"INDEX.md"` from `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` inside `.aw/system/cutover/metastore-code.cutover.patch`, leaving `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` failing with an unexpected `doctor.dangling-doc-reference` finding on `INDEX.md`. |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/4xjdl3/scratch` on `HEAD` plus docs patch (`BASE`) plus code patch and confirm the baseline `INDEX.md` failure in `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases`.
2. E-02: Replace `` `INDEX.md` `` with `` `CONTRIBUTING.md` `` in `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` inside scratch.
3. E-03: Verify pre-commit-cache `ruff 0.4.4` and all collected tests in `tests/test_agents_block_target_neutral.py` pass inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE` with only the 1-line target hunk added, and remove scratch.
4. E-04: Verify live `tests/test_agents_block_target_neutral.py`, both cutover patch guard suites, and bare core `pytest` on `main`.

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying all hooks and both test tiers (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (adding the 1-line allowlist-fixture hunk for `tests/test_agents_block_target_neutral.py`) and this plan.
- Under-scope: none. Covers the exact failing test on the switched tree, pre-commit-cache `ruff 0.4.4` hygiene, single-hunk patch-diff scoping, and both live and switched-tree validation.

## Required tests / validation

- Inside `.aw/state/4xjdl3/scratch` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) and `python3 -m pytest -o addopts="" -m "" -v tests/test_agents_block_target_neutral.py` (all collected tests pass, 0 failed)
- On `main` (E-04): `python3 -m pytest -m "" tests/test_agents_block_target_neutral.py`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch alignment with the already-approved retirement of `INDEX.md` in specification `4sd62s`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and the baseline scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_agents_block_target_neutral.py` output reproducing the `INDEX.md` failure in `test_probe_filtering_and_edge_cases` (1 of 5 failing at authoring).
  - Observed evidence:
    ```text
    BASE=be0e2d5bac3936665370e307c0d57a702fcce35c
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=1743906409
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 5 items

    tests/test_agents_block_target_neutral.py ...F.                          [100%]

    =================================== FAILURES ===================================
    ______ AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases _______
    ...
    E           AssertionError: 2 != 1 : Expected exactly 1 finding for .aw/nope/README.md, got findings: [Drift(location='AGENTS.md', rule='doctor.dangling-doc-reference', detail='.aw/nope/README.md', observed='', required='', recovery='', assurance='', determinism='', severity='info'), Drift(location='AGENTS.md', rule='doctor.dangling-doc-reference', detail='INDEX.md', observed='', required='', recovery='', assurance='', determinism='', severity='info')]

    tests/test_agents_block_target_neutral.py:256: AssertionError
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    =========================== short test summary info ============================
    FAILED tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases
    ========================= 1 failed, 4 passed in 6.80s ==========================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/4xjdl3/scratch diff -- tests/test_agents_block_target_neutral.py` (or the matching hunk from `.aw/system/cutover/metastore-code.cutover.patch`) showing `` `INDEX.md` `` replaced by `` `CONTRIBUTING.md` `` in `test_probe_filtering_and_edge_cases`.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_agents_block_target_neutral.py b/tests/test_agents_block_target_neutral.py
    index 43514add1..a4a428e29 100644
    --- a/tests/test_agents_block_target_neutral.py
    +++ b/tests/test_agents_block_target_neutral.py
    @@ -245,7 +245,7 @@ class AgentsBlockTargetNeutralTests(unittest.TestCase):
                     "Refers to missing `.aw/nope/README.md`.\n"
                     "Contains placeholder `<id6>` and glob `*.py`.\n"
                     "Contains slash command `/setup-repo`.\n"
    -                "Contains allowlisted `TODO.md` and `INDEX.md`.\n"
    +                "Contains allowlisted `TODO.md` and `CONTRIBUTING.md`.\n"
                     "<!-- /aw:block -->\n"
                 )
                 (target / "AGENTS.md").write_text(agents_text, encoding="utf-8")
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check` outputs (all exit 0), scratch-tree `python3 -m pytest -o addopts="" -m "" -v tests/test_agents_block_target_neutral.py` output showing all collected tests passing with 0 failures (including target-neutral install, zero dangling references, planted missing path detection, allowlist/noise filtering on `TODO.md` and `CONTRIBUTING.md`, and repo `AGENTS.md` layout), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` confirming only the 1-line `tests/test_agents_block_target_neutral.py` hunk was added, and `git worktree list` confirming `.aw/state/4xjdl3/scratch` was removed.
  - Observed evidence:
    ```text
    ruff 0.4.4
    All checks passed!
    All checks passed!
    1 file already formatted
    EOF newline and trailing-whitespace checks passed

    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    cachedir: .pytest_cache
    Using --randomly-seed=1892409654
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 5 items

    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_this_repo_agents_md_has_suite_in_repo_local_region_only PASSED [ 20%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_managed_block_contains_no_aw_only_tokens PASSED [ 40%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_planted_missing_path_reported PASSED [ 60%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_probe_filtering_and_edge_cases PASSED [ 80%]
    tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 6.35s ===============================

     .aw/system/cutover/metastore-code.cutover.patch | 13 +++++++++++++
     1 file changed, 13 insertions(+)
    +diff --git a/tests/test_agents_block_target_neutral.py b/tests/test_agents_block_target_neutral.py

    git worktree list: only primary checkout [main] (5bb0be36b) and lane [aw/lane/4xjdl3] (5bb0be36b) remain; .aw/state/4xjdl3/scratch removed.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest -m "" tests/test_agents_block_target_neutral.py` output (all collected tests passing, 0 failed), `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (all collected guard tests passing, 0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
    ```text
    # git status --short (before plan evidence update):
     M .aw/system/cutover/metastore-code.cutover.patch

    # Live tests/test_agents_block_target_neutral.py:
    python3 -m pytest -m "" tests/test_agents_block_target_neutral.py
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 5.57s

    # Cutover patch guard tests:
    python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 1.83s

    # Full core suite (aw suite):
    3032 passed, 1 skipped, 11 warnings in 65.50s (0:01:05)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:696d5y` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares only this plan and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform the fixture edit strictly inside `.aw/state/4xjdl3/scratch`, never modifying `tests/test_agents_block_target_neutral.py`, `agent_workflows/doctor.py`, or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an existing assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 4xjdl3 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

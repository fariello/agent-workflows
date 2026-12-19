---
id: 18cuk-kac57
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/18cuk-kac57.jsonl; use `aw show 18cuk-kac57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 57nig-ven20: Fix wheel console_scripts expectation after aw-model-compare

## Goal

Update the expected `console_scripts` mapping in `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` to include `"aw-model-compare": "agent_workflows.model_compare:main"`. This aligns the packaging test with `[project.scripts]` in `pyproject.toml` (added in commit `b0b65d470`), fixes release-blocking backlog bug `15guy-rab31`, and unblocks the `make test-all` validation of approved child plan `57nig-ven20` (Order 04 in Set `testeff2`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item covers one focused concern with a matching `V-*` validation check. Accepted execution states: blocked, failed, pending, performed; terminal gate demands `performed`.

### Task group 1: Update wheel console_scripts expectation

- [x] E-01 In `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts`, add `"aw-model-compare": "agent_workflows.model_compare:main"` to the `expected` dictionary so it matches the five shipped entry points in `pyproject.toml` (`[project.scripts]`). Keep the test method name and all assertions intact so existing test-node references stay valid and the wheel `entry_points.txt` check continues to enforce exact script-to-target parity.
  - Depends on: none
  - Expected outcome: `expected` in `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` matches `[project.scripts]` in `pyproject.toml` (`agent-workflows`, `agentwf`, `aw`, `aw-profile`, and `aw-model-compare`).
  - Execution state: performed

### Task group 2: Verify and commit

- [x] E-02 Run the validation checks in `V-02`, then commit `tests/test_packaging_distribution.py` and this plan via `aw commit 18cuk-kac57 -- tests/test_packaging_distribution.py .aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md`.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest -m "" -v tests/test_packaging_distribution.py` passes with 0 failures, 0 errors, and the console-scripts parity test not skipped; bare `python3 -m pytest` passes with 0 failures; and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Bare `python3 -m pytest` runs only tests marked `@pytest.mark.core` (`conftest.py::pytest_collection_modifyitems`). `tests/test_packaging_distribution.py` carries no `@pytest.mark.core` marker and is deliberately not marked `@pytest.mark.slow` (see the module docstring in `tests/test_packaging_distribution.py`). Bare `python3 -m pytest` therefore deselects it, while `make test-all` (`python3 -m pytest tests/ -m ''`) and explicit-path runs (`python3 -m pytest tests/test_packaging_distribution.py`, with or without `-m ""`) exercise all tests in the file.
- `[project.scripts]` in `pyproject.toml` declares five console scripts (`agent-workflows`, `aw`, `agentwf`, `aw-profile`, `aw-model-compare`), with `aw-model-compare` targeting `agent_workflows.model_compare:main` (`agent_workflows/model_compare.py::main`).
- Commit only through `aw commit <plan> -- <paths>` inside an isolated worktree under `.aw/worktrees/`, never directly on `main`, and never push.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` fails with `AssertionError` because the built wheel contains `'aw-model-compare': 'agent_workflows.model_compare:main'` from commit `b0b65d470`, while `expected` lists only four scripts (`agent-workflows`, `agentwf`, `aw`, `aw-profile`). Tracked by open release-blocking backlog bug `15guy-rab31` (`blocks_release: next`). | Reproduced via `python3 -m pytest tests/test_packaging_distribution.py -m ""` at authoring base `fc49bd523` (ancestor of reviewed `HEAD` `1fc7fb32e`, with only plan-drafting commits since): `FAILED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts` showing diff `- 'aw-model-compare': 'agent_workflows.model_compare:main'`; confirmed statically against `pyproject.toml` (`[project.scripts]`), `agent_workflows/model_compare.py::main`, and `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts`. |

## Proposed changes (ordered, validatable)

1. `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts`: add `"aw-model-compare": "agent_workflows.model_compare:main"` to `expected`. Remediation Risk: Low (Functionality).

## Deferred / out of scope (with reason)

- `tests/test_ipd_scope_cli.py` failures (`test_scope_verbs_and_early_m106_gate_end_to_end` and `test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed`, which call removed `aw reviews record`): already owned by reviewed plan `83xaf-kiw37` (graduating backlog bug `82tad-xar27`), awaiting human approval. Kept separate to avoid duplicate work across plans.
  - Carrier: 83xaf-kiw37
  - Carrier-Evidence: .aw/records/plans/executed/20261212-ipd-scope-cli-01-83xaf-kiw37-switch-ipd-scope-cli-tests-from-removed-aw-reviews-record-to.ipd.md
- Stale three-script prose comments in the `tests/test_packaging_distribution.py` module docstring (item 5) and `pyproject.toml` above `[project.scripts]`: left unchanged to keep `E-01` strictly scoped to the `expected` dictionary and avoid widening `scope_paths` to `pyproject.toml`.
  - Carrier-Declined: Cosmetic comment staleness with no behavioral or test impact; kept out of this minimal release-unblocking fix.

## Scope check

- Over-scope: none. Only the stale `expected` dictionary in `tests/test_packaging_distribution.py` changes (plus this plan file and, implicitly per `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`, `.aw/records/meta/18cuk-kac57.jsonl`).
- Under-scope: none. Exact equality against `entry_points.txt` `[console_scripts]` remains enforced for all five shipped scripts.

## Required tests / validation

- `python3 -m pytest -m "" -v tests/test_packaging_distribution.py` (0 failures, 0 errors, and the wheel console-scripts parity test passes without skipping).
- `python3 -m pytest` (bare core suite, 0 test failures).

## Spec / documentation sync

N/A. `tools/README.md#aw-model-compare (side-by-side model comparison harness)` already documents `aw-model-compare` from commit `b0b65d470`, and no specification changes.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands `pass`.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff -- tests/test_packaging_distribution.py` confirming only the `"aw-model-compare": "agent_workflows.model_compare:main"` entry was added to `expected` inside `tests/test_packaging_distribution.py::WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` and all assertions remain unchanged.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_packaging_distribution.py b/tests/test_packaging_distribution.py
    index 396c9d5d9..3a13620a3 100644
    --- a/tests/test_packaging_distribution.py
    +++ b/tests/test_packaging_distribution.py
    @@ -249,6 +249,7 @@ class WheelPackagingDistributionTests(unittest.TestCase):
                 "agent-workflows": "agent_workflows.cli:main",
                 "agentwf": "agent_workflows.cli:main",
                 "aw": "agent_workflows.cli:main",
    +            "aw-model-compare": "agent_workflows.model_compare:main",
                 "aw-profile": "agent_workflows.aw_profile:main",
             }
             self.assertEqual(
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" -v tests/test_packaging_distribution.py` showing the wheel `entry_points.txt` `[console_scripts]` exact-parity check for all five `pyproject.toml` scripts (currently `WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts`; re-derive at execution time) `PASSED` (not skipped) with 0 failures and 0 errors, (2) bare `python3 -m pytest` pass summary showing 0 test failures, and (3) `aw commit 18cuk-kac57 -- ...` output plus `git show --stat HEAD` showing only `tests/test_packaging_distribution.py`, this plan file, and optionally `.aw/records/meta/18cuk-kac57.jsonl`.
  - Observed evidence:
    1. `python3 -m pytest -m "" -v tests/test_packaging_distribution.py` (exit 0):
       ```text
       6 workers [11 items]
       ...........                                                              [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================== 11 passed in 5.84s ==============================
       ```
       Verbose per-test confirmation (`python3 -m pytest -m "" -vv tests/test_packaging_distribution.py`, exit 0; needed because `pyproject.toml` `addopts` includes `-q`, which cancels a single `-v`):
       ```text
       [gw1] [  9%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_browser_assets_are_non_empty
       [gw4] [ 18%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts
       [gw4] [ 27%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_excludes_extracted_one_time_migrations
       [gw0] [ 36%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_ships_every_browser_asset_by_name
       [gw5] [ 45%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_declared_assets_match_the_module
       [gw5] [ 54%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_ships_protected_analytics_and_layout_modules_by_name
       [gw1] [ 63%] PASSED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_a_gitignored_asset_would_be_detected_rather_than_silently_dropped
       [gw2] [ 72%] PASSED tests/test_packaging_distribution.py::SdistPackagingDistributionTests::test_sdist_ships_every_browser_asset_by_name
       [gw2] [ 81%] PASSED tests/test_packaging_distribution.py::SdistPackagingDistributionTests::test_sdist_ships_analytics_and_layout_modules_by_name
       [gw3] [ 90%] PASSED tests/test_packaging_distribution.py::SdistPackagingDistributionTests::test_sdist_ships_bundled_system_data_tree
       [gw3] [100%] PASSED tests/test_packaging_distribution.py::SdistPackagingDistributionTests::test_sdist_excludes_extracted_one_time_migrations
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================== 11 passed in 6.96s ==============================
       ```
    2. Bare `python3 -m pytest` summary (0 test failures, 0 errors; exit 1 solely due to the tracked 30s core-tier wall-time budget gap `90kuc-tit99`, `88.52s > 30.00s` at host 1-minute load average `5.94 on 12 CPUs`):
       ```text
       4705 passed, 1 skipped, 10 warnings in 88.52s (0:01:28)
       ```
       Managed full core suite `aw suite` (exit 0, bounded 6/6 workers):
       ```text
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4705 passed, 1 skipped, 10 warnings in 65.26s (0:01:05)
       ```
    3. `aw commit 18cuk-kac57 -m "test(packaging): include aw-model-compare in wheel console_scripts expectation (18cuk-kac57)" -- tests/test_packaging_distribution.py .aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md` and `git show --stat HEAD`:
       ```text
       aw commit: committed 2 path(s): f52490d9390a58b06063e16763bcd996f698c2a9
       commit f52490d9390a58b06063e16763bcd996f698c2a9 (HEAD -> aw/lane/18cuk-kac57)
       ...ven20-fix-release-blocking-bug-15guy-rab.ipd.md | 68 +++++++++++++++++++---
       tests/test_packaging_distribution.py               |  1 +
       2 files changed, 60 insertions(+), 9 deletions(-)
       ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 18cuk-kac57`) and with all blocking open questions resolved. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence: declared `scope_paths` (`tests/test_packaging_distribution.py`), this plan file, and (implicitly) `.aw/records/meta/18cuk-kac57.jsonl`; if an out-of-scope edit is ever required, record its justification via `--scope-reason` at finalize rather than stopping over a scope question. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` and `V-02`; never claim a test passed without running it. Commit exclusively through `aw commit 18cuk-kac57 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` item records `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session, run `aw ipd finalize 18cuk-kac57 --actor <agent/model> --message "<summary>" --apply`; never use raw `git mv` to `executed/`.

## Agent Proposal from 57nig-ven20

- Run-Id: run-20261219T061909Z-672157
- Proposing-Item: 57nig-ven20
- Lane-Branch: aw/lane/57nig-ven20
- Blocked-By: FAILED tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end
FAILED tests/test_ipd_scope_cli.py::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed
FAILED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts
- Kind: different-approach
- Size: small

### Why
All three failures are pre-existing bugs on main (from commits b0b65d470 and cd6ad1e0a) in files outside 57nig-ven20's declared scope_paths (tests/test_ipd_lint.py and tests/slow_allowlist.txt). Modifying failing out-of-scope tests violates the scope fence and execution contract.

### Proposed Change
Fix release-blocking bug 15guy-rab31 (update expected console_scripts in tests/test_packaging_distribution.py to include aw-model-compare); `tests/test_ipd_scope_cli.py` is already covered by reviewed plan `83xaf-kiw37` (backlog `82tad-xar27`). Once both land, resume `57nig-ven20` to re-run `make test-all`, pass `V-04`, and finalize Set `testeff2`.

### Affected Paths
- tests/test_packaging_distribution.py

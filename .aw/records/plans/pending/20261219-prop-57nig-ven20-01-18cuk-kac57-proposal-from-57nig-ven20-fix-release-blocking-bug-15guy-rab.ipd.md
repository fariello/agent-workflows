---
id: 18cuk-kac57
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/18cuk-kac57.jsonl; use `aw show 18cuk-kac57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Proposal from 57nig-ven20: Fix wheel console_scripts expectation after aw-model-compare

## Goal

Update the expected `console_scripts` mapping in `tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts` to include `"aw-model-compare": "agent_workflows.model_compare:main"`, matching `[project.scripts]` in `pyproject.toml` (added in commit `b0b65d470`), so `tests/test_packaging_distribution.py` passes under `make test-all` and unblocks `57nig-ven20` (`testeff2-04`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item covers one focused concern with a matching `V-*` validation check. Accepted execution states: blocked, failed, pending, performed; terminal gate demands `performed`.

### Task group 1: Update wheel console_scripts expectation

- [ ] E-01 In `tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts`, add `"aw-model-compare": "agent_workflows.model_compare:main"` to the `expected` `console_scripts` dictionary so it matches the five shipped entry points in `pyproject.toml` (`[project.scripts]`). Keep the test method name and all assertions intact so no existing test-node references break and the wheel `entry_points.txt` check continues to enforce exact script-to-target parity.
  - Depends on: none
  - Expected outcome: `expected` in `WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` matches `[project.scripts]` in `pyproject.toml` (`agent-workflows`, `agentwf`, `aw`, `aw-profile`, and `aw-model-compare`).
  - Execution state: pending

### Task group 2: Verify and commit

- [ ] E-02 Run the validation checks in `V-02` and commit `tests/test_packaging_distribution.py` plus this plan via `aw commit 18cuk-kac57 -- tests/test_packaging_distribution.py .aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md`.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest -m "" tests/test_packaging_distribution.py` passes with 0 failures and 0 errors, and one path-scoped commit lands in the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_packaging_distribution.py` carries `@pytest.mark.slow`, so bare `python3 -m pytest` (core tier) deselects it while `make test-all` and explicit `-m ""` runs exercise it.
- `[project.scripts]` in `pyproject.toml` declares five console scripts (`agent-workflows`, `aw`, `agentwf`, `aw-profile`, `aw-model-compare`).
- Commit exclusively through `aw commit <plan> -- <paths>` inside an isolated worktree under `.aw/worktrees/`, never directly on `main`, and never push.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` fails with `AssertionError` because the built wheel contains `'aw-model-compare': 'agent_workflows.model_compare:main'` from commit `b0b65d470` while `expected` lists only four scripts (`agent-workflows`, `agentwf`, `aw`, `aw-profile`). | Reproduced via `python3 -m pytest tests/test_packaging_distribution.py -m ""` on `main` (`fc49bd523`): `FAILED tests/test_packaging_distribution.py::WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts` showing exact diff `- 'aw-model-compare': 'agent_workflows.model_compare:main'`. |

## Proposed changes (ordered, validatable)

1. `tests/test_packaging_distribution.py` (`WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts`): add `"aw-model-compare": "agent_workflows.model_compare:main"` to `expected`. Remediation Risk: Low (Functionality).

## Deferred / out of scope (with reason)

- `tests/test_ipd_scope_cli.py` failures (`test_scope_verbs_and_early_m106_gate_end_to_end` and `test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed`): already owned by reviewed plan `83xaf-kiw37` (graduating backlog `82tad-xar27`), awaiting human approval. Kept separate to avoid duplicate work across plans.

## Scope check

- Over-scope: none. Only the stale `expected` dictionary in `tests/test_packaging_distribution.py` changes.
- Under-scope: none. Exact equality against `entry_points.txt` `[console_scripts]` remains enforced for all five scripts.

## Required tests / validation

- `python3 -m pytest -m "" tests/test_packaging_distribution.py` (0 failures, 0 errors, `test_wheel_registers_three_console_scripts` passes).
- `python3 -m pytest` (bare core suite, 0 test failures).

## Spec / documentation sync

N/A. `tools/README.md` already documents `aw-model-compare` from commit `b0b65d470`, and no specification changes.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands `pass`.

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff -- tests/test_packaging_distribution.py` confirming only the `"aw-model-compare": "agent_workflows.model_compare:main"` entry was added to `expected` inside `WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` and all assertions remain unchanged.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) `python3 -m pytest -m "" -v tests/test_packaging_distribution.py` showing `WheelPackagingDistributionTests::test_wheel_registers_three_console_scripts` PASSED with 0 failures and 0 errors, (2) bare `python3 -m pytest` pass summary showing 0 test failures, and (3) `aw commit 18cuk-kac57 -- ...` output plus `git show --stat HEAD` showing only `tests/test_packaging_distribution.py` and this plan file.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence: declared `scope_paths` (`tests/test_packaging_distribution.py`) plus this plan file. Commit exclusively through `aw commit 18cuk-kac57 -- <paths>`; never push. Complete lifecycle finalization through `aw ipd finalize` (or managed runner lane finalize) after `aw ipd lint --phase pre-transition` conforms and all `V-*` items record `pass` with pasted evidence.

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

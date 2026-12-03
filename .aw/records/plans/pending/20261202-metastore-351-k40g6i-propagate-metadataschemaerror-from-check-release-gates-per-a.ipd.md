# IPD: Propagate MetadataSchemaError from check_release_gates per AC-11

- Date: 2026-12-02
- Kind: child
- Concern: During `m5z8h9` verification (`run-20261129T001843Z-282884`), `aw check release-gates --json` against an unmigrated schema-1 repository on the post-cutover tree exited 0 with `conforms` instead of failing closed with `MetadataSchemaError` per spec `4sd62s` AC-11 (backlog `j0ld00`). In `agent_workflows/check_engine.py::check_release_gates`, all four sub-check calls (`_releases.check_blocks_release`, `_releases.check_from_backlog`, `check_release_gate_consistency`, and `check_live_bug_gate`) are wrapped in bare `except Exception: pass` blocks that catch and discard `agent_workflows.migrations.chain.MetadataSchemaError`.
- Scope: Re-raise `agent_workflows.migrations.chain.MetadataSchemaError` before `except Exception: pass` in all four `try` blocks inside `agent_workflows/check_engine.py::check_release_gates`; add a dedicated core behavioral test module `tests/test_check_release_gates_schema_error.py` verifying that `check_release_gates` propagates `MetadataSchemaError` from each sub-check while still swallowing non-schema exceptions; commit the two `main` files before reconciling `.aw/system/cutover/metastore-code.cutover.patch` under `ruff 0.4.4`; and verify `aw check release-gates --json` refuses schema-1 repositories on the switched tree inside scratch.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-351-k40g6i-propagate-metadataschemaerror-from-check-release-gates-per-a.ipd.md, agent_workflows/check_engine.py, tests/test_check_release_gates_schema_error.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:4kxuec
- Status: to-review
- Review-Depth: standard
- Short-Description: Re-raise MetadataSchemaError before except Exception in agent_workflows/check_engine.py::check_release_gates per spec 4sd62s AC-11
- Work-Kind: bug
- Priority: medium
- From-Spec: 4sd62s
- From-Backlog: j0ld00
- Blocks-Release: next
- Set: metastore
- Order: 351
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: k40g6i

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Ensure `agent_workflows/check_engine.py::check_release_gates` propagates `MetadataSchemaError` instead of silently swallowing it, so `aw check release-gates` fails closed on unmigrated schema-1 repositories per spec `4sd62s` AC-11.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: propagate `MetadataSchemaError` on `main` and add behavioral tests

- [ ] E-01 Update `agent_workflows/check_engine.py::check_release_gates` to import `MetadataSchemaError` from `agent_workflows.migrations.chain` and insert `except MetadataSchemaError: raise` immediately ahead of `except Exception: pass` in all four `try` blocks (`_releases.check_blocks_release`, `_releases.check_from_backlog`, `check_release_gate_consistency`, and `check_live_bug_gate`). Keep non-schema exception swallowing unchanged.
  - Depends on: none
  - Expected outcome: Any `MetadataSchemaError` raised by any of the four release-gate sub-checks propagates out of `check_release_gates` to `cli._run_check`, while ordinary non-schema errors continue to be ignored as before.
  - Execution state: pending

- [ ] E-02 Add a new core behavioral test module `tests/test_check_release_gates_schema_error.py` (marked `pytestmark = pytest.mark.core`) covering:
  1. Each of the four sub-checks raising `MetadataSchemaError` causes `check_engine.check_release_gates(tmp_path)` to raise `MetadataSchemaError`.
  2. A sub-check raising a non-schema `RuntimeError` is still swallowed while remaining sub-checks still run.
  3. Run `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py` (0 failed), and commit the two `main` files via `aw commit k40g6i -- agent_workflows/check_engine.py tests/test_check_release_gates_schema_error.py` so `HEAD` holds E-01 and E-02 before E-03 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01
  - Expected outcome: All new and existing release-gate tests pass on `main`, and the two `main` files are committed to `HEAD`.
  - Execution state: pending

### Task group 2: reconcile cutover code patch and verify AC-11 on switched tree

- [ ] E-03 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against `HEAD` inside `.aw/state/k40g6i/scratch`:
  1. Run `git worktree add --detach .aw/state/k40g6i/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index` (reconciling any line-offset shift in `agent_workflows/check_engine.py`).
  2. Verify `ruff 0.4.4` `check` and `format --check` pass on `agent_workflows/check_engine.py` and `tests/test_check_release_gates_schema_error.py`.
  3. Inside `.aw/state/k40g6i/scratch`, run `python3 -m pytest -o addopts="" -m "" tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py` (0 failed), and run an end-to-end probe of `aw check release-gates --json --dir <temp-schema-1-repo>` confirming non-zero exit (schema refusal, NOT `conforms` exit 0).
  4. Stage scratch changes (`git -C .aw/state/k40g6i/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/k40g6i/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove `.aw/state/k40g6i/scratch` via `git worktree remove --force .aw/state/k40g6i/scratch`.
  - Depends on: E-02
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on `HEAD` + docs patch, `aw check release-gates --json` refuses schema-1 repos per AC-11 on the switched tree, and scratch is removed.
  - Execution state: pending

- [ ] E-04 Run `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: All targeted tests, both cutover patch guard suites, and bare core pytest exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- In `.aw/system/cutover/metastore-code.cutover.patch`, `agent_workflows/cli.py::_run_check` already wraps `ce.check_release_gates(...)` in a `try` block catching `MetadataSchemaError` (added by `m5z8h9`), so letting `MetadataSchemaError` propagate out of `check_engine.check_release_gates` immediately wires end-to-end AC-11 CLI refusal.
- `agent_workflows/check_engine.py` has hunks in `.aw/system/cutover/metastore-code.cutover.patch`, so committing E-01 and E-02 to `HEAD` before reconciling the code patch in E-03 ensures `tests/test_metastore_cutover_code_patch.py` passes cleanly.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Backlog `j0ld00` and `agent_workflows/check_engine.py::check_release_gates` | Four bare `except Exception: pass` blocks swallow `MetadataSchemaError`, causing `aw check release-gates` to report `conforms` (exit 0) on unmigrated schema-1 repositories on the switched tree. |

## Proposed changes (ordered, validatable)

1. E-01: Add `except MetadataSchemaError: raise` in all four `try` blocks of `agent_workflows/check_engine.py::check_release_gates`.
2. E-02: Add `tests/test_check_release_gates_schema_error.py`, run tests, and commit both `main` files to `HEAD`.
3. E-03: Reconcile `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/k40g6i/scratch`, verify `ruff 0.4.4`, switched-tree tests, and schema-1 CLI refusal, then remove scratch.
4. E-04: Run targeted tests, both cutover patch guards, and bare core pytest.

## Deferred / out of scope (with reason)

- Fixing `check_spec_test_citations_for_text` and 5 dangling spec citations (Order 352, `heujjc`, backlog `lern3a`).
  - Carrier: heujjc

## Scope check

- Over-scope: none. Touches only `check_engine.check_release_gates`, a dedicated unit test module, and the code-patch offset rebase.
- Under-scope: none. Covers all four sub-checks and end-to-end switched-tree CLI refusal per AC-11.

## Required tests / validation

- On `main` (E-02): `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py`
- Inside `.aw/state/k40g6i/scratch` (E-03): `ruff 0.4.4` check/format, `python3 -m pytest -o addopts="" -m "" tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py`, and `aw check release-gates --json` schema-1 refusal probe
- Final validation (E-04): targeted + cutover patch guard tests + bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Implements existing spec `4sd62s` AC-11 fail-closed schema-1 refusal contract.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` showing `except MetadataSchemaError: raise` before `except Exception: pass` in all four `try` blocks of `check_release_gates`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py -v` output (0 failed) plus the intermediate `aw commit k40g6i` output and `git log -1 --stat`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `BASE`, `ruff --version` (`0.4.4`) check/format outputs (exit 0), scratch-tree pytest output (0 failed), the switched-tree `aw check release-gates --json` schema-1 refusal output (non-zero exit), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/k40g6i/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the targeted + cutover patch guard pytest summary (0 failed) and the bare core `python3 -m pytest` (or `aw suite`) summary (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:4kxuec` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/check_engine.py`, `tests/test_check_release_gates_schema_error.py`, and `.aw/system/cutover/metastore-code.cutover.patch`. Never weaken an existing assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit k40g6i -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

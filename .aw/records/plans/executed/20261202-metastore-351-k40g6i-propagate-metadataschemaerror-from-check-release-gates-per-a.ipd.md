# IPD: Propagate MetadataSchemaError from check_release_gates per AC-11

- Date: 2026-12-02
- Kind: child
- Concern: During `m5z8h9` verification (`run-20261129T001843Z-282884`), `aw check release-gates --json` against an unmigrated schema-1 repository on the post-cutover tree exited 0 with `conforms` instead of failing closed with `MetadataSchemaError` per spec `4sd62s` AC-11 (backlog `j0ld00`). In `agent_workflows/check_engine.py::check_release_gates`, all four sub-check calls (`_releases.check_blocks_release`, `_releases.check_from_backlog`, `check_release_gate_consistency`, and `check_live_bug_gate`) are wrapped in bare `except Exception: pass` blocks that catch and discard `agent_workflows.migrations.chain.MetadataSchemaError`.
- Scope: Re-raise `agent_workflows.migrations.chain.MetadataSchemaError` before `except Exception: pass` in all four `try` blocks inside `agent_workflows/check_engine.py::check_release_gates`. Add a dedicated core behavioral test module `tests/test_check_release_gates_schema_error.py` verifying that `check_release_gates` propagates `MetadataSchemaError` from each sub-check while still swallowing non-schema exceptions. Verify pre-commit-cache `ruff 0.4.4` and `mypy`, then commit the two `main` files before reconciling `.aw/system/cutover/metastore-code.cutover.patch` inside `.aw/state/k40g6i/scratch`. Strictly inside scratch (never editing live `tests/test_check_severity_tally.py` on `main`), remove the stale `mock.patch` workaround in `tests/test_check_severity_tally.py::CheckSeverityTallyTests.test_unmigrated_schema1_repo_check_json_refuses_cleanly` so it runs unmocked end-to-end against a schema-1 repository (verifying exit 2, `status == "cannot-run"`, and `next_actions` containing `"aw migrate metadata"` per backlog `j0ld00` and spec `4sd62s` AC-11), regenerate `.aw/system/cutover/metastore-code.cutover.patch`, and run final validation.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-351-k40g6i-propagate-metadataschemaerror-from-check-release-gates-per-a.ipd.md, agent_workflows/check_engine.py, tests/test_check_release_gates_schema_error.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:4kxuec
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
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

- 2026-12-03 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: k40g6i verified (set metastore, attempt 1).
- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Ensure `agent_workflows/check_engine.py::check_release_gates` propagates `MetadataSchemaError` instead of silently swallowing it, so `aw check release-gates` fails closed on unmigrated schema-1 repositories with exit 2 and `status == "cannot-run"` per spec `4sd62s` AC-11, backed by an unmocked switched-tree behavioral test per backlog `j0ld00`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: propagate `MetadataSchemaError` on `main` and add behavioral tests

- [x] E-01 Update `agent_workflows/check_engine.py::check_release_gates` to import `MetadataSchemaError` from `agent_workflows.migrations.chain` and insert `except MetadataSchemaError: raise` immediately ahead of `except Exception: pass` in all four `try` blocks (`_releases.check_blocks_release`, `_releases.check_from_backlog`, `check_release_gate_consistency`, and `check_live_bug_gate`). Keep non-schema exception swallowing unchanged.
  - Depends on: none
  - Expected outcome: Any `MetadataSchemaError` raised by any of the four release-gate sub-checks propagates out of `check_release_gates` to `cli._run_check`, while ordinary non-schema errors continue to be ignored as before.
  - Execution state: performed

- [x] E-02 Add a new core behavioral test module `tests/test_check_release_gates_schema_error.py` (marked `pytestmark = pytest.mark.core`) covering:
  1. Each of the four sub-checks raising `MetadataSchemaError` causes `check_engine.check_release_gates(tmp_path)` to raise `MetadataSchemaError`.
  2. A sub-check raising a non-schema `RuntimeError` is still swallowed while the remaining sub-checks still run.
  3. Verify pre-commit-cache `ruff 0.4.4` (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3` on `PATH`) `check`, `check --select F811 --target-version py312`, and `format --check` on `agent_workflows/check_engine.py` and `tests/test_check_release_gates_schema_error.py`, plus `python3 -m mypy agent_workflows`; run `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py` (0 failed); and commit the two `main` files via `aw commit k40g6i -- agent_workflows/check_engine.py tests/test_check_release_gates_schema_error.py` so `HEAD` holds E-01 and E-02 before E-03 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01
  - Expected outcome: Pre-commit-cache `ruff 0.4.4`, `mypy`, and all new and existing release-gate tests pass on `main`, and the two `main` files are committed to `HEAD`.
  - Execution state: performed

### Task group 2: reconcile cutover code patch and verify AC-11 on switched tree

- [x] E-03 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against `HEAD` and unmock the switched-tree CLI test strictly inside `.aw/state/k40g6i/scratch`:
  1. Run `git worktree add --detach .aw/state/k40g6i/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index` (reconciling any line-offset shift in `agent_workflows/check_engine.py`).
  2. Strictly inside `.aw/state/k40g6i/scratch` (never touching live `tests/test_check_severity_tally.py` on `main`), remove the `with mock.patch("agent_workflows.check_engine.check_release_gates", ...):` wrapper and now-unused `from unittest import mock` import from `tests/test_check_severity_tally.py::CheckSeverityTallyTests.test_unmigrated_schema1_repo_check_json_refuses_cleanly` so `run_cli("check", "release-gates", "--json", cwd=repo)` exercises the real unmocked `check_release_gates` path against the schema-1 fixture repo (verifying exit 2, `status == "cannot-run"`, `data.target == "release-gates"`, and `next_actions` containing `"aw migrate metadata"` per backlog `j0ld00`).
  3. Inside `.aw/state/k40g6i/scratch`, verify pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) passes on `agent_workflows/check_engine.py`, `tests/test_check_release_gates_schema_error.py`, and `tests/test_check_severity_tally.py`.
  4. Inside `.aw/state/k40g6i/scratch`, run `(cd .aw/state/k40g6i/scratch && AW_NO_REEXEC=1 PYTHONPATH=. python3 -m pytest -o addopts="" -m "" -v tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py)` (all collected tests pass, 0 failed), and run an explicit switched-tree CLI probe `(cd .aw/state/k40g6i/scratch && AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check release-gates --json --dir <temp-schema-1-repo>)` on a temporary schema-1 repository confirming exit 2, `status == "cannot-run"`, and `next_actions` containing `"aw migrate metadata"`.
  5. Stage scratch changes (`git -C .aw/state/k40g6i/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/k40g6i/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, confirm `git diff -- .aw/system/cutover/metastore-code.cutover.patch` changes only `agent_workflows/check_engine.py` (line-offset/blob headers) and `tests/test_check_severity_tally.py` (removal of `mock.patch` and unused `mock` import), and remove `.aw/state/k40g6i/scratch` via `git worktree remove --force .aw/state/k40g6i/scratch`.
  - Depends on: E-02
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on `HEAD` plus docs patch with only the expected `check_engine.py` and `test_check_severity_tally.py` diff, `aw check release-gates --json` fails closed unmocked with exit 2 and `cannot-run` on schema-1 repos per AC-11, and `.aw/state/k40g6i/scratch` is removed.
  - Execution state: performed

- [x] E-04 In the executing checkout, confirm `git status --short` shows no live edit to `tests/test_check_severity_tally.py`, and run `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` followed by the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: All targeted tests (including live `tests/test_check_severity_tally.py`), both cutover patch guard suites, and bare core `pytest` exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- In `.aw/system/cutover/metastore-code.cutover.patch`, `agent_workflows/cli.py::_run_check` already wraps `ce.check_release_gates(...)` in `try ... except MetadataSchemaError as exc: return _emit_schema_refusal(exc, norm)` (added by `m5z8h9`), which emits exit 2, `status == "cannot-run"`, and `next_actions: [{"command": "aw migrate metadata"}]` in `--json`/`--agent` mode. Letting `MetadataSchemaError` propagate out of `check_engine.check_release_gates` immediately enables end-to-end AC-11 CLI refusal.
- `agent_workflows/migrations/chain.py::MetadataSchemaError` already exists on `main` (line 21), so `E-01` imports cleanly on both `main` and the switched tree.
- Inside `.aw/system/cutover/metastore-code.cutover.patch`, `tests/test_check_severity_tally.py::CheckSeverityTallyTests.test_unmigrated_schema1_repo_check_json_refuses_cleanly` currently mocks `agent_workflows.check_engine.check_release_gates` (and adds `from unittest import mock` solely for that workaround); removing both inside scratch delivers backlog `j0ld00`'s unmocked switched-tree behavioral test without touching live `tests/test_check_severity_tally.py` on `main`.
- `agent_workflows/check_engine.py` has hunks in `.aw/system/cutover/metastore-code.cutover.patch` (all clear of `check_release_gates` at lines 8323-8368; the nearest hunks are at lines 7718 and 8681), so committing E-01 and E-02 to `HEAD` before reconciling the code patch in E-03 ensures `tests/test_metastore_cutover_code_patch.py` passes cleanly.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached in the local pre-commit cache, distinct from `ruff 0.16.3` on `PATH`) and runs `static-type-gate-commit` (`mypy`) on staged `agent_workflows/*.py`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Backlog `j0ld00` and `agent_workflows/check_engine.py::check_release_gates:8323-8368` | Four bare `except Exception: pass` blocks swallow `MetadataSchemaError`, causing `aw check release-gates` to report `conforms` (exit 0) on unmigrated schema-1 repositories on the switched tree and forcing `m5z8h9` to mock `check_release_gates` in `tests/test_check_severity_tally.py` inside `.aw/system/cutover/metastore-code.cutover.patch`. |

## Proposed changes (ordered, validatable)

1. E-01: Add `except MetadataSchemaError: raise` in all four `try` blocks of `agent_workflows/check_engine.py::check_release_gates`.
2. E-02: Add `tests/test_check_release_gates_schema_error.py`, verify pre-commit-cache `ruff 0.4.4`, `mypy`, and targeted release-gate tests, and commit both `main` files to `HEAD`.
3. E-03: Reconcile `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/k40g6i/scratch`, remove the `mock.patch` workaround in `tests/test_check_severity_tally.py` inside scratch, verify pre-commit-cache `ruff 0.4.4`, unmocked switched-tree tests, and schema-1 CLI refusal (exit 2, `cannot-run`, `aw migrate metadata`), confirm minimal patch diff, and remove scratch.
4. E-04: Run targeted tests, both cutover patch guards, and bare core `pytest`.

```mermaid
flowchart TD
    A["cli._run_check calls check_engine.check_release_gates"] --> B["Run 4 release-gate sub-checks"]
    B --> C{"Sub-check raises exception?"}
    C -->|MetadataSchemaError| D["Re-raise MetadataSchemaError to cli._run_check"]
    C -->|Other Exception| E["Swallow and continue remaining sub-checks"]
    C -->|No| F["Accumulate Drift findings"]
    D --> G["_emit_schema_refusal exits 2 (cannot-run, next: aw migrate metadata)"]
```

## Deferred / out of scope (with reason)

- Fixing `check_spec_test_citations_for_text` and 5 dangling spec citations (Order 352, `heujjc`, backlog `lern3a`).
  - Carrier: heujjc

## Scope check

- Over-scope: none. Touches only `check_engine.check_release_gates`, a dedicated unit test module, and `.aw/system/cutover/metastore-code.cutover.patch` (rebased offsets plus unmocking `tests/test_check_severity_tally.py` inside scratch).
- Under-scope: none. Covers all four sub-checks on `main` and delivers the unmocked switched-tree AC-11 CLI refusal test required by backlog `j0ld00`.

## Required tests / validation

- On `main` (E-02): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`), `python3 -m mypy agent_workflows`, and `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py`
- Inside `.aw/state/k40g6i/scratch` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`), `AW_NO_REEXEC=1 PYTHONPATH=. python3 -m pytest -o addopts="" -m "" -v tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py`, and `AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check release-gates --json --dir <temp-schema-1-repo>` schema-1 refusal probe
- Final validation (E-04): `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Implements existing spec `4sd62s` AC-11 fail-closed schema-1 refusal contract.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` (or `git show HEAD -- agent_workflows/check_engine.py`) showing `except MetadataSchemaError: raise` before `except Exception: pass` in all four `try` blocks of `check_release_gates`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 9b09c151c..9bbcccaa3 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -8344,13 +8344,18 @@ def check_release_gates(
         repo_root = Path(repo_root)
         drift: List[_core.Drift] = []
         from agent_workflows import releases as _releases
    +    from agent_workflows.migrations.chain import MetadataSchemaError

         try:
             drift.extend(_releases.check_blocks_release(repo_root))
    +    except MetadataSchemaError:
    +        raise
         except Exception:
             pass
         try:
             drift.extend(_releases.check_from_backlog(repo_root))
    +    except MetadataSchemaError:
    +        raise
         except Exception:
             pass
         try:
    @@ -8359,10 +8364,14 @@ def check_release_gates(
                     repo_root, at_rest=True, grandfathered=grandfathered
                 )
             )
    +    except MetadataSchemaError:
    +        raise
         except Exception:
             pass
         try:
             drift.extend(check_live_bug_gate(repo_root))
    +    except MetadataSchemaError:
    +        raise
         except Exception:
             pass
         return drift
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (exit 0), `python3 -m mypy agent_workflows` output (exit 0), `python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py -v` output (0 failed), plus the intermediate 2-file `aw commit k40g6i` output and `git log -1 --stat`.
  - Observed evidence:
    ```text
    # Pre-commit-cache ruff 0.4.4 on agent_workflows/check_engine.py tests/test_check_release_gates_schema_error.py (all exit 0):
    ruff 0.4.4
    All checks passed!
    All checks passed!
    2 files already formatted

    # python3 -m mypy agent_workflows (exit 0):
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 234 source files

    # python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py -vv (exit 0):
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    cachedir: .pytest_cache
    Using --randomly-seed=3371017986
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    6 workers [61 items]
    scheduling tests via WorkStealingScheduling
    (all 8 tests in tests/test_check_release_gates_schema_error.py and all 53 tests in tests/test_check_engine_release_gate.py PASSED)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 61 passed in 2.83s ==============================

    # Verbose new test module run (python3 -m pytest tests/test_check_release_gates_schema_error.py -vv, exit 0):
    [gw1] [ 12%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_swallows_non_schema_runtime_error_and_runs_others[releases.check_blocks_release]
    [gw4] [ 25%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_propagates_metadata_schema_error_from_each_subcheck[check_engine.check_release_gate_consistency]
    [gw2] [ 37%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_swallows_non_schema_runtime_error_and_runs_others[check_engine.check_live_bug_gate]
    [gw5] [ 50%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_propagates_metadata_schema_error_from_each_subcheck[check_engine.check_live_bug_gate]
    [gw0] [ 62%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_propagates_metadata_schema_error_from_each_subcheck[releases.check_from_backlog]
    [gw3] [ 75%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_swallows_non_schema_runtime_error_and_runs_others[check_engine.check_release_gate_consistency]
    [gw5] [ 87%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_propagates_metadata_schema_error_from_each_subcheck[releases.check_blocks_release]
    [gw4] [100%] PASSED tests/test_check_release_gates_schema_error.py::test_check_release_gates_swallows_non_schema_runtime_error_and_runs_others[releases.check_from_backlog]
    ============================== 8 passed in 1.41s ===============================

    # Intermediate 2-file aw commit k40g6i and git log -1 --stat:
    aw commit: committed 2 path(s): 6f65e3ae0ca9c0dc607ee21dbc9f23441bee471c
    commit 6f65e3ae0ca9c0dc607ee21dbc9f23441bee471c (HEAD -> aw/lane/k40g6i)
        k40g6i: propagate MetadataSchemaError from check_release_gates per AC-11

        AW-Run: run-20261203T051025Z-3757657
        AW-Item: k40g6i
        AW-Runner: aw agy run

     agent_workflows/check_engine.py                |   9 +++
     tests/test_check_release_gates_schema_error.py | 101 +++++++++++++++++++++++++
     2 files changed, 110 insertions(+)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `BASE`, pre-commit-cache `ruff --version` (`0.4.4`) `check`/`F811`/`format --check` outputs inside scratch (exit 0), scratch-tree pytest output (0 failed, quoting passing unmocked `CheckSeverityTallyTests.test_unmigrated_schema1_repo_check_json_refuses_cleanly`), the switched-tree `python3 -m agent_workflows check release-gates --json` schema-1 refusal output (exit 2, `status == "cannot-run"`, `next_actions` containing `"aw migrate metadata"`), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` confirming only `agent_workflows/check_engine.py` and `tests/test_check_severity_tally.py` hunks changed, and `git worktree list` confirming `.aw/state/k40g6i/scratch` was removed.
  - Observed evidence:
    ```text
    # BASE tree written after applying metastore-docs.cutover.patch in scratch:
    BASE=946efaf54bcb75880ed0ca0e734d09ebb8fd77e8
    CODE_PATCH_APPLIED=OK

    # Pre-commit-cache ruff 0.4.4 inside .aw/state/k40g6i/scratch (all exit 0):
    ruff 0.4.4
    All checks passed!
    All checks passed!
    3 files already formatted

    # Scratch-tree switched-package pytest (AW_NO_REEXEC=1 PYTHONPATH=. python3 -m pytest -o addopts="" -m "" -v tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py, exit 0):
    collected 66 items
    tests/test_check_severity_tally.py::CheckSeverityTallyTests::test_three_way_severity_split PASSED [  1%]
    tests/test_check_severity_tally.py::CheckSeverityTallyTests::test_clean_run_contradiction_resolved PASSED [  3%]
    tests/test_check_severity_tally.py::CheckSeverityTallyTests::test_exit_code_independence PASSED [  4%]
    tests/test_check_severity_tally.py::CheckSeverityTallyTests::test_unmigrated_schema1_repo_check_json_refuses_cleanly PASSED [  6%]
    tests/test_check_severity_tally.py::CheckSeverityTallyTests::test_count_conservation_invariant PASSED [  7%]
    (plus all 8 tests in tests/test_check_release_gates_schema_error.py and all 53 tests in tests/test_check_engine_release_gate.py PASSED)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 66 passed in 8.62s ==============================

    # Explicit switched-tree schema-1 CLI probe (AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check release-gates --json --dir <temp-schema-1-repo>):
    {
      "schema": "aw.agent/v1",
      "command": "check",
      "status": "cannot-run",
      "exit_code": 2,
      "summary": "Repository metadata schema is 1 (current is 2); run `aw migrate metadata` before reading metadata.",
      "verified": true,
      "complete": false,
      "diagnostics": [],
      "changes": [],
      "evidence": [],
      "next_actions": [
        {
          "command": "aw migrate metadata"
        }
      ],
      "data": {
        "target": "release-gates",
        "repo_root": "/tmp/aw-k40g6i-probe.2pW3hP"
      }
    }
    EXIT_CODE=2

    # git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch:
     .aw/system/cutover/metastore-code.cutover.patch | 77 +++++++++++--------------
     1 file changed, 34 insertions(+), 43 deletions(-)
    # Diff inspection: strictly agent_workflows/check_engine.py (blob header + 28 hunk offsets after line 8344, zero code changes) and tests/test_check_severity_tally.py (removal of unused `from unittest import mock` and `with mock.patch(...)` wrapper).

    # Committed patch via aw commit k40g6i:
    aw commit: committed 1 path(s): b979c150810c99158e4f6df8edcac8e0a5900748

    # git worktree list after git worktree remove --force .aw/state/k40g6i/scratch (redacting local mount prefix):
    <repo-root>                      dc875e177 [main]
    <repo-root>/.aw/worktrees/k40g6i 6f65e3ae0 [aw/lane/k40g6i]
    # Confirmed: .aw/state/k40g6i/scratch is removed.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming no live edit to `tests/test_check_severity_tally.py`, the targeted plus cutover patch guard pytest summary (0 failed), and the bare core `python3 -m pytest` (or `aw suite`) summary (0 failed).
  - Observed evidence:
    ```text
    # git status --short (empty; no live edit to tests/test_check_severity_tally.py):
    (clean working tree)

    # python3 -m pytest tests/test_check_release_gates_schema_error.py tests/test_check_engine_release_gate.py tests/test_check_severity_tally.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py (exit 0):
    .......................................................................  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    71 passed in 3.95s

    # aw suite (core tier, exit 0):
    3048 passed, 1 skipped, 11 warnings in 67.21s (0:01:07)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:4kxuec` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/check_engine.py`, `tests/test_check_release_gates_schema_error.py`, and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform the `tests/test_check_severity_tally.py` unmocking strictly inside `.aw/state/k40g6i/scratch` (never modifying live `tests/test_check_severity_tally.py` on `main`). Never weaken an existing assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit k40g6i -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

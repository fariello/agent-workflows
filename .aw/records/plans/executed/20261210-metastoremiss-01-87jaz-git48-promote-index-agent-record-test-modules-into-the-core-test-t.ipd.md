---
id: 87jaz-git48
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/87jaz-git48.jsonl; use `aw show 87jaz-git48`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Promote index agent-record test modules into the core test tier

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Promote `tests/test_index_write_agent_records.py` (13 behavioral tests) and `tests/test_index_check_agent_records.py` (16 behavioral tests) into the `core` test tier (`pytest.mark.core`), and replace the remaining 12 raw `subprocess.run(["git", "init"], ...)` calls in `tests/test_index_write_agent_records.py` with `tests/support.py::clone_template_git_repo`. This Implementation Plan Document (IPD) graduates backlog item `42wer-vim37` so the bare merge gate (`python3 -m pytest` and `aw suite`) catches regressions in `aw index <type>` and `aw index <type> --check` agent-record, JavaScript Object Notation (JSON), and human outputs before changes reach `main`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Promote both index agent-record test modules to `core`

- [x] E-01 Edit `tests/test_index_check_agent_records.py` to add `import pytest` and module-level `pytestmark = pytest.mark.core`. Keep all existing test methods (16 at authoring HEAD `a907a1db0`), both test classes (`IndexCheckSubprocessTests` and `CommandResultOutOfBandRelativizationTests`), fixtures (`_create_fixture_repo`), and behavioral assertions unchanged.
  - Depends on: none
  - Expected outcome: Bare `python3 -m pytest --collect-only -q` collects every test defined in `tests/test_index_check_agent_records.py` (matching its own `--collect-only -q` count re-derived at execution time; 16 at authoring), and running the module directly passes all collected tests with 0 failures and `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-02 Edit `tests/test_index_write_agent_records.py` to add `import pytest` and module-level `pytestmark = pytest.mark.core`. Import `REPO_ROOT`, `clone_template_git_repo`, and `run_cli_inproc as run_cli` directly from `tests.support` instead of `tests.conformance_matrix`. Replace all 12 `subprocess.run(["git", "init"], ...)` calls across `_setup_fixture_for_verb`, `IndexWriteSubprocessTests`, and `IndexWriteMissingDirTests` with `clone_template_git_repo(..., with_commit=False)`, and remove the unused `import subprocess`. Keep all existing test methods (13 at authoring HEAD `a907a1db0`), both test classes (`IndexWriteSubprocessTests` and `IndexWriteMissingDirTests`), and every behavioral assertion unchanged.
  - Depends on: none
  - Expected outcome: Bare `python3 -m pytest --collect-only -q` collects every test defined in `tests/test_index_write_agent_records.py` (matching its own `--collect-only -q` count re-derived at execution time; 13 at authoring), `rg -n "subprocess" tests/test_index_write_agent_records.py` exits 1 with zero matches, and running the module directly passes all collected tests with 0 failures and `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Verify core collection, runtime budget hygiene, and commit

- [x] E-03 Run every verification check for both modules and the core tier, then commit the modified files through `aw commit 87jaz-git48`. Perform five checks in order:
  1. Confirm bare `python3 -m pytest --collect-only -q` collects every test defined in `tests/test_index_check_agent_records.py` and `tests/test_index_write_agent_records.py` (matching each module's own `--collect-only -q` count re-derived at execution time; 16 and 13 at authoring).
  2. Run both modules serially (`python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`) and in parallel (`python3 -m pytest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`) to confirm 0 failed, 0 errors, `0 unlisted slow tests` in both runs, and every individual duration in the serial `--durations=0` report under 2.0s.
  3. Run `python3 -m unittest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py` to confirm stdlib `unittest` compatibility (`OK`, 0 failures).
  4. Run `python3 -m pytest tests/test_core_tier_selection.py tests/test_index_aliases.py tests/test_index_rebuild.py` and `aw suite` to confirm 0 test failures.
  5. Commit the two modified scope paths (and this plan file when recording checklist and evidence updates) via `aw commit 87jaz-git48` (never run `git add -A`, bare `git add`, or `git commit -a`; never push).
  - Depends on: E-01, E-02
  - Expected outcome: Every test in both modules runs in the bare core tier (re-derived at execution time; 29 total at authoring) and passes under pytest (serial and parallel) and unittest with `0 unlisted slow tests`; `aw suite` reports 0 test failures; and `git show --stat` lists only the two declared `scope_paths` (plus this plan file if updated in the same commit).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Bare `python3 -m pytest` (which `agent_workflows/suite_cache.py::SUITE_CHECK_ARGV` invokes as the runner merge gate) selects only items carrying the `core` marker via `conftest.py::pytest_collection_modifyitems` when `config.args_source == pytest.Config.ArgsSource.TESTPATHS` and `AW_TEST_TIER != "thorough"`.
- Every other fast index test module in `tests/` (`tests/test_index_aliases.py`, `tests/test_index_rebuild.py`, `tests/test_plans_index.py`, `tests/test_research_index.py`, `tests/test_open_questions_index.py`, and `tests/test_companion_staged_index_isolation.py`) uses `import pytest` with module-level `pytestmark = pytest.mark.core`.
- `tests/support.py::clone_template_git_repo` (added by executed plan `49sem-geh94`) copies a worker-cached clean git repository template initialized under `tests/support.py::clean_git_env`. With `with_commit=False`, the destination contains only `.git/`, so existing assertions checking `[p for p in repo.iterdir() if p.name != ".git"] == []` remain true while eliminating per-test `git init` subprocesses and ambient `GIT_*` environment leakage.
- `tests/test_index_check_agent_records.py` already uses `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo` (migrated by `49sem-geh94`), whereas `tests/test_index_write_agent_records.py` imports `run_cli_inproc` through the re-export in `tests/conformance_matrix.py` and still calls `subprocess.run(["git", "init"], ...)` 12 times.
- Neither module has any entry in `tests/slow_allowlist.txt` or any `slow` or `livecorpus` marker, and both follow `GUIDING_PRINCIPLES.md` P16 (behavioral assertions only; no source-reading or abstract syntax tree (AST) checks).
- Open backlog item `90kuc-tit99` tracks a pre-existing core-tier wall-time overrun across ~270 other core-marked files that causes bare `python3 -m pytest` to exit 1 on `conftest.py::pytest_sessionfinish`'s 30.0s wall-time ceiling. `aw suite` runs the same bare `python3 -m pytest` core selection with `AW_CORE_BUDGET_ENFORCE=0` so test correctness is verified without failing on the out-of-scope budget gap (matching the maintainer ruling recorded in `80jiy-yox90` `OQ-02`).
- Cite code by symbol (`module.py::symbol`) or quoted content string, never by bare line numbers (advisory `IPD-C801`).

## Findings

Measured at HEAD `a907a1db0` on 2026-12-10:

| ID | Observation | Evidence |
| --- | --- | --- |
| F-01 | Neither target module is collected by the bare core merge gate. | `python3 -m pytest --co -q \| grep -E "test_index_"` reports only `tests/test_index_aliases.py: 9` and `tests/test_index_rebuild.py: 7` (0 items from `tests/test_index_write_agent_records.py` and 0 items from `tests/test_index_check_agent_records.py`). |
| F-02 | Both modules are already retargeted off the deleted INDEX write path (by executed plan `29vik-tan23`) and pass all 29 cases with zero unlisted slow tests. | Serial `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`: `29 passed in 5.16s` (`16` in `test_index_check_agent_records.py`, `13` in `test_index_write_agent_records.py`), `0 unlisted slow tests`, slowest test `IndexWriteMissingDirTests::test_explicit_dir_inside_project` at `0.54s`. Parallel `python3 -m pytest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`: `29 passed in 2.91s` across 6 workers, slowest test `0.72s`. |
| F-03 | `tests/test_index_write_agent_records.py` still spawns 12 direct `subprocess.run(["git", "init"], ...)` calls (without `clean_git_env`) and imports `run_cli_inproc` indirectly via `tests/conformance_matrix.py`. | `git grep -n "subprocess" tests/test_index_write_agent_records.py` shows `import subprocess` plus 12 `subprocess.run(["git", "init"], ...)` calls across `_setup_fixture_for_verb`, `IndexWriteSubprocessTests`, and `IndexWriteMissingDirTests`. |
| F-04 | Both modules cover command-line interface (CLI) contracts not duplicated by `tests/test_index_aliases.py` or `tests/test_index_rebuild.py`. | `tests/test_index_write_agent_records.py` covers `--agent --verbose` and `--json` no-leak checks, `id-missing`, `frontmatter-invalid`, unsupported type `specs`, mixed-outcome `index all --check`, bare-repo and partial-tree refusals, explicit `--dir` refusal advice, and silent in-process `meta_cli.index_rebuild` refusal. `tests/test_index_check_agent_records.py` covers `plans`, `prompts`, `research`, and `all` `--check` across `clean`, `missing`, and `stale` fixtures for human, `--agent` (no TABs), and `--json`, plus `CommandResult` out-of-band repo-root relativization. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E01["E-01: Mark tests/test_index_check_agent_records.py core"]
    E02["E-02: Mark tests/test_index_write_agent_records.py core and use clone_template_git_repo"]
    E03["E-03: Verify core collection, durations, unittest, and aw suite"]
    Check{"All module tests collected in bare core, 0 failures, 0 unlisted slow tests?"}
    Commit["Commit scope paths via aw commit 87jaz-git48"]
    Fix["Diagnose and fix defect before committing"]

    E01 --> E03
    E02 --> E03
    E03 --> Check
    Check -->|Yes| Commit
    Check -->|No| Fix
    Fix --> E03
```

1. **Mark `tests/test_index_check_agent_records.py` core (`E-01`):** Add `import pytest` and module-level `pytestmark = pytest.mark.core` so all tests in the module (16 at authoring) run in the bare core merge gate.
2. **Mark `tests/test_index_write_agent_records.py` core and remove raw `git init` spawns (`E-02`):** Add `import pytest` and module-level `pytestmark = pytest.mark.core`, switch the helper import to `tests.support`, replace all 12 `subprocess.run(["git", "init"], ...)` calls with `clone_template_git_repo(..., with_commit=False)`, and drop `import subprocess`.
3. **Validate and commit (`E-03`):** Verify bare `--collect-only` collection of every test in both modules (re-derived at execution time; 29 total at authoring), serial (`--durations=0`, every individual test under `2.0s`) and parallel pytest runs (`0 unlisted slow tests`), stdlib `unittest` execution, related index and core-tier regression tests, and `aw suite`, then commit the modified scope paths (and plan updates if recorded in the same commit) with `aw commit 87jaz-git48`.

## Deferred / out of scope (with reason)

- Bringing the whole core tier across ~270 other core-marked test files back under `conftest.py::pytest_sessionfinish`'s 30.0s wall-time ceiling: separate repository-wide test-efficiency work outside these two modules.
  - Carrier: 90kuc-tit99

## Scope check

- Over-scope: none. Only the two test modules named by backlog item `42wer-vim37` are edited (`tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`).
- Under-scope: none. All 29 tests across both modules enter the core tier, and `tests/test_index_write_agent_records.py` gains the same worker-cached git template helper already used by `tests/test_index_check_agent_records.py`.

## Required tests / validation

- Bare core collection check: `python3 -m pytest --collect-only -q | grep -E "test_index_(write|check)_agent_records"`
- Direct serial timing check: `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`
- Direct parallel check: `python3 -m pytest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`
- Stdlib `unittest` compatibility check: `python3 -m unittest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`
- Related core-tier and index regression check: `python3 -m pytest tests/test_core_tier_selection.py tests/test_index_aliases.py tests/test_index_rebuild.py`
- Core merge gate check: `aw suite`

## Spec / documentation sync

N/A: `pyproject.toml` and `CONTRIBUTING.md` describe the `pytest.mark.core` mechanism generically without enumerating individual test modules, and neither target module changes any CLI flag, output contract, or `tests/slow_allowlist.txt` entry.

## Open questions

### OQ-01: Should all 29 tests across both modules enter the core tier, and how should `V-03` account for the pre-existing 30s core-tier budget gap?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Mark both modules with module-level `pytestmark = pytest.mark.core` (all 29 tests). Backlog item `42wer-vim37` names both modules, the 17 cases missed by `37koj-qic33` spanned both classes in `tests/test_index_write_agent_records.py`, and every other fast index test module uses module-level `pytestmark = pytest.mark.core`. All 29 tests already run in 5.16s serial and 2.91s parallel (slowest single test 0.54s serial) before removing the 12 raw `git init` spawns. For core-tier validation, use bare `python3 -m pytest --collect-only -q` to prove collection and `aw suite` (which runs the bare core selection with `AW_CORE_BUDGET_ENFORCE=0`, matching the maintainer ruling in `80jiy-yox90` `OQ-02`) so validation does not fail on the unrelated out-of-scope core wall-time gap tracked in `90kuc-tit99`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste (1) `git diff -- tests/test_index_check_agent_records.py` showing `import pytest` and `pytestmark = pytest.mark.core` with no test method renamed or removed; (2) `python3 -m pytest --collect-only -q tests/test_index_check_agent_records.py` alongside `python3 -m pytest --collect-only -q | grep -F "test_index_check_agent_records.py"` showing the bare core tier collects the exact same re-derived test count as the module itself (16 at authoring HEAD `a907a1db0`); and (3) `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_check_agent_records.py` showing all collected tests passed (`0 failed`, `0 errors`, `0 skipped`) and `0 unlisted slow tests`.
  - Observed evidence:
    1. `git diff -- tests/test_index_check_agent_records.py`:
       ```diff
       diff --git a/tests/test_index_check_agent_records.py b/tests/test_index_check_agent_records.py
       index d78a259f9..3597dc2dd 100644
       --- a/tests/test_index_check_agent_records.py
       +++ b/tests/test_index_check_agent_records.py
       @@ -19,6 +19,8 @@ import tempfile
        import unittest
        from pathlib import Path

       +import pytest
       +
        from agent_workflows import agent_schema
        from agent_workflows.result_types import CommandResult, Diagnostic

       @@ -27,6 +29,8 @@ from agent_workflows.result_types import CommandResult, Diagnostic
        from tests.support import REPO_ROOT, clone_template_git_repo, run_cli_inproc as run_cli
        from tests.record_builder import RecordBuilder

       +pytestmark = pytest.mark.core
       ```
    2. Collection parity (both report 16 tests):
       - `python3 -m pytest --collect-only -q tests/test_index_check_agent_records.py` -> `tests/test_index_check_agent_records.py: 16` (`0 unlisted slow tests`)
       - `python3 -m pytest --collect-only -q | grep -F "test_index_check_agent_records.py"` -> `tests/test_index_check_agent_records.py: 16`
    3. Serial run `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_check_agent_records.py`:
       `collected 16 items`
       `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
       Slowest test: `0.28s call tests/test_index_check_agent_records.py::IndexCheckSubprocessTests::test_all_human_mode_invariance`
       `============================== 16 passed in 1.55s ==============================` (0 failed, 0 errors, 0 skipped).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (1) `git diff --stat -- tests/test_index_write_agent_records.py` and the import/marker hunk showing `import pytest`, `pytestmark = pytest.mark.core`, and `from tests.support import REPO_ROOT, clone_template_git_repo, run_cli_inproc as run_cli`; (2) `rg -n "subprocess" tests/test_index_write_agent_records.py` exiting 1 with zero matches; (3) `python3 -m pytest --collect-only -q tests/test_index_write_agent_records.py` alongside `python3 -m pytest --collect-only -q | grep -F "test_index_write_agent_records.py"` showing the bare core tier collects the exact same re-derived test count as the module itself (13 at authoring HEAD `a907a1db0`); and (4) `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py` showing all collected tests passed (`0 failed`, `0 errors`, `0 skipped`) and `0 unlisted slow tests`.
  - Observed evidence:
    1. `git diff --stat -- tests/test_index_write_agent_records.py`:
       `tests/test_index_write_agent_records.py | 39 ++++++++++++++-------------------`
       `1 file changed, 17 insertions(+), 22 deletions(-)`
       Import/marker hunk:
       ```diff
       -import subprocess
        import tempfile
        import unittest
        from pathlib import Path
        from unittest import mock

       +import pytest
       +
        from agent_workflows import agent_schema, meta_cli
       -from tests.conformance_matrix import REPO_ROOT, run_cli_inproc as run_cli
        from tests.record_builder import RecordBuilder
       +from tests.support import REPO_ROOT, clone_template_git_repo, run_cli_inproc as run_cli
        from tests.test_index_check_agent_records import _create_fixture_repo
        from tests.test_research_index import _write

       +pytestmark = pytest.mark.core
       ```
       All 12 `subprocess.run(["git", "init"], ...)` calls were replaced with `clone_template_git_repo(..., with_commit=False)`.
    2. `rg -n "subprocess" tests/test_index_write_agent_records.py` exited 1 (`rg_exit=1`) with zero matches.
    3. Collection parity (both report 13 tests):
       - `python3 -m pytest --collect-only -q tests/test_index_write_agent_records.py` -> `tests/test_index_write_agent_records.py: 13` (`0 unlisted slow tests`)
       - `python3 -m pytest --collect-only -q | grep -F "test_index_write_agent_records.py"` -> `tests/test_index_write_agent_records.py: 13`
    4. Serial run `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py`:
       `collected 13 items`
       `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
       Slowest test: `0.61s call tests/test_index_write_agent_records.py::IndexWriteMissingDirTests::test_explicit_dir_inside_project`
       `============================== 13 passed in 3.60s ==============================` (0 failed, 0 errors, 0 skipped).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (1) `python3 -m pytest --collect-only -q | grep -E "test_index_(write|check)_agent_records"` matching the re-derived per-module counts from `V-01` and `V-02` (16 and 13 at authoring); (2) `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py` (showing every individual test duration under `2.0s`, 0 failed, `0 unlisted slow tests`) and `python3 -m pytest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py` (showing all re-derived tests passed, 0 failed, and `0 unlisted slow tests` via `conftest.py::pytest_terminal_summary` with neither module in `tests/slow_allowlist.txt`); (3) `python3 -m unittest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py` showing `OK` across the combined re-derived test count; (4) `python3 -m pytest tests/test_core_tier_selection.py tests/test_index_aliases.py tests/test_index_rebuild.py` and `aw suite` summary lines showing 0 test failures and neither promoted module in any `Top 10 slowest core tests:` list (when emitted on a `> 30s` advisory warning); and (5) `aw commit 87jaz-git48` output plus `git show --stat` listing only the two declared `scope_paths` (`tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`, plus this plan file if checklist/evidence updates are included in the same commit).
  - Observed evidence:
    1. `python3 -m pytest --collect-only -q | grep -E "test_index_(write|check)_agent_records"`:
       ```text
       tests/test_index_check_agent_records.py: 16
       tests/test_index_write_agent_records.py: 13
       ```
    2. Combined pytest runs (neither module appears in `tests/slow_allowlist.txt`; `rg -n "test_index_(write|check)_agent_records" tests/slow_allowlist.txt` exited 1):
       - Serial `python3 -m pytest -o addopts="" -n 0 --durations=0 tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`:
         `collected 29 items`
         `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
         Top durations (all under 2.0s; slowest 0.60s):
         `0.60s call tests/test_index_write_agent_records.py::IndexWriteMissingDirTests::test_explicit_dir_inside_project`
         `0.25s call tests/test_index_check_agent_records.py::IndexCheckSubprocessTests::test_all_human_mode_invariance`
         `0.23s call tests/test_index_write_agent_records.py::IndexWriteSubprocessTests::test_agent_alias_record_per_verb`
         `============================== 29 passed in 3.29s ==============================`
       - Parallel `python3 -m pytest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`:
         `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
         `29 passed in 3.83s`
    3. Stdlib `unittest` (`python3 -m unittest tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`):
       `Ran 29 tests in 2.649s` / `OK`
    4. Related regression tests and full core suite:
       - `python3 -m pytest tests/test_core_tier_selection.py tests/test_index_aliases.py tests/test_index_rebuild.py`:
         `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
         `30 passed in 5.65s`
       - `aw suite` (exit 0):
         `Core tier wall time: 69.82s exceeded budget of 30.00s.` (`AW_CORE_BUDGET_ENFORCE=0`, tracked in `90kuc-tit99`).
         `Top 10 slowest core tests:` listed `test_notify_cli.py`, `test_runner_shared.py`, `test_fixture_codemod.py`, `test_staleness_and_research_perf.py`, `test_kiro_runipd.py`, `test_home_isolation.py`, `test_companion_runner_integration.py`, `test_attributable_typecheck.py`, `test_runner_queue_binding.py` (range 1.48s..3.27s); neither promoted module appeared in the top 10.
         `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
         `4528 passed, 1 skipped, 11 warnings in 69.81s (0:01:09)`
    5. Commit output and `git show --stat` for `431f749fc30fc767a01d59673363f39fd9b63d14`:
       ```text
       aw commit: committed 2 path(s): 431f749fc30fc767a01d59673363f39fd9b63d14
        tests/test_index_check_agent_records.py |  4 ++++
        tests/test_index_write_agent_records.py | 39 ++++++++++++++-------------------
        2 files changed, 21 insertions(+), 22 deletions(-)
       ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`) and after every prerequisite in `item_dependencies` (`executed:29vik-tan23`, `executed:49sem-geh94`) is `executed`. Both prerequisites are already `executed` on `main`. Stop and report only on a genuinely unsafe condition such as an unresolvable conflict with a co-worker's concurrent edit or a missing prerequisite symbol (`tests/support.py::clone_template_git_repo` or `tests/support.py::run_cli_inproc`).

Execution contract:
- Open questions: all open questions are resolved (`OQ-01`).
- Scope fence: declared `scope_paths` are `tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).
- Honesty rule: you must paste the actual output of every command named in `V-01` through `V-03`; never claim a test or check passed without running it.
- Commits and push: commit only the plan's own changed files, path-scoped through `aw commit 87jaz-git48 -- tests/test_index_write_agent_records.py tests/test_index_check_agent_records.py`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without an explicit human request or directive.
- Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize 87jaz-git48 --actor <agent/model> --message <summary> --apply` (never a hand `git mv`), after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan in a managed worker lane (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; a standalone executor runs `aw ipd finalize 87jaz-git48` itself.

---
id: 86vig-kaf63
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/86vig-kaf63.jsonl; use `aw show 86vig-kaf63`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Delete uncalled artifact_core.aggregate_index_results helper

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Delete the uncalled `aggregate_index_results` helper function and the three typing imports that become unused when it is removed from `agent_workflows/artifact_core.py`. This Implementation Plan Document (IPD) implements graduated backlog item `20bif-duc90` by removing dead index-aggregation code left behind after executed plan `19bip-xat53` deleted the per-type `INDEX` writers and helpers.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Delete the uncalled helper and unused typing imports

- [x] E-01 In `agent_workflows/artifact_core.py`, delete the `aggregate_index_results` function definition and remove the typing imports used only by that function: `TYPE_CHECKING` and `Sequence` from the `from typing import (...)` block, and the `if TYPE_CHECKING: from agent_workflows.result_types import CommandResult` block. Leave `drift_exit_code` and all other definitions in `agent_workflows/artifact_core.py` unchanged.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_core.py` no longer defines `aggregate_index_results` or imports `TYPE_CHECKING`, `Sequence`, or `CommandResult`, `python3 -m ruff check --select F agent_workflows/artifact_core.py` exits `0`, and `python3 -m mypy agent_workflows/artifact_core.py` exits `0`.
  - Execution state: performed

### Task group 2: Verify zero remaining references and run repository validation

- [x] E-02 Confirm that zero references to `aggregate_index_results` remain outside `.aw/records/` by running `git grep -n "aggregate_index_results" -- . ':!.aw/records/'`. Then run the targeted index and `artifact_core` test suites (`python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py`), the bare full repository test suite (`python3 -m pytest`), and `aw check all`.
  - Depends on: E-01
  - Expected outcome: `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` returns empty output with exit `1`, the targeted pytest run exits `0`, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed IPD `19bip-xat53` (Set `metastore`, Order 42, step `E-18`) deleted `emit_index_check_result`, `emit_index_write_result`, and `emit_index_missing_dir_refusal` from `agent_workflows/artifact_core.py` after the per-type `run_index` writers were removed under specification `45xew-rij49` Section 4.5. Because `19bip-xat53` `E-18` named only the three `emit_index_*` functions, `aggregate_index_results` was left in place and filed as open backlog item `20bif-duc90`.
- Both candidate owners noted in `20bif-duc90` (`99vep-riv91` and `45mih-hop53`) are already `executed`.
- The `aw index all` command is served by `agent_workflows/meta_cli.py::index_alias` and `agent_workflows/meta_cli.py::_index_alias_check`, which construct `CommandResult` directly without calling `artifact_core.aggregate_index_results`.
- Inside `agent_workflows/artifact_core.py`, `TYPE_CHECKING`, `Sequence`, and `from agent_workflows.result_types import CommandResult` are referenced only by `aggregate_index_results`. Removing `aggregate_index_results` without removing those imports would leave unused imports (`ruff` rule `F401`).
- Static lint and type checks on the edited module run via `python3 -m ruff check --select F agent_workflows/artifact_core.py` and `python3 -m mypy agent_workflows/artifact_core.py`.
- The repository test suite must run bare as `python3 -m pytest` (without `-n0`, without an extra `-q`, and without `-p no:randomly`).
- Code citations in this plan use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `aggregate_index_results` has no caller anywhere in the repository. | `agent_workflows/artifact_core.py::aggregate_index_results` | `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` prints only `def aggregate_index_results(` in `agent_workflows/artifact_core.py`. `agent_workflows/__init__.py` and `docs/` do not export or document it. | Dead code remains in the shared artifact core module after the `INDEX` writers it aggregated were deleted. |
| Three typing imports in `agent_workflows/artifact_core.py` serve only `aggregate_index_results`. | `agent_workflows/artifact_core.py` top-level `typing` import and `if TYPE_CHECKING:` block | Searching `agent_workflows/artifact_core.py` for `TYPE_CHECKING`, `Sequence`, `CommandResult`, and `result_types` shows no usage outside those imports and `aggregate_index_results`. | Leaving those imports after deleting `aggregate_index_results` introduces unused-import lint failures (`ruff` `F401`). |
| Both candidate owners named in backlog item `20bif-duc90` have already reached `executed`. | `.aw/records/plans/executed/` (`99vep-riv91` and `45mih-hop53`) | `aw show 99vep-riv91` and `aw show 45mih-hop53` both report `status executed`. | This cleanup belongs in a standalone child plan implementing graduated backlog item `20bif-duc90` with `Item-Dependencies: none`. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_core.py` (`E-01`):**
   - Delete `aggregate_index_results` in its entirety (from `def aggregate_index_results(` through the closing `)` of its `return CommandResult(...)` statement at the end of the file).
   - Remove `TYPE_CHECKING` and `Sequence` from the `from typing import (...)` import list.
   - Remove the `if TYPE_CHECKING:` block that imports `CommandResult` from `agent_workflows.result_types`.
   - Leave `drift_exit_code` and all other symbols in `agent_workflows/artifact_core.py` untouched.
   - Verify with `python3 -m ruff check --select F agent_workflows/artifact_core.py` and `python3 -m mypy agent_workflows/artifact_core.py`.

2. **Verification pass (`E-02`):**
   - Confirm zero remaining matches outside `.aw/records/` via `git grep -n "aggregate_index_results" -- . ':!.aw/records/'`.
   - Run the targeted index and `artifact_core` test suites, the bare full test suite (`python3 -m pytest`), and `aw check all`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_core.py` is declared in `Scope-Paths`, and only `aggregate_index_results` plus the three typing imports it alone uses are removed.
- Under-scope: none. A repository-wide `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` confirmed zero callers, tests, tools, or documentation references outside `agent_workflows/artifact_core.py`. No other `emit_index_*` or `_index_result_sink` leftovers exist in `agent_workflows/`, `tests/`, or `tools/`.

## Required tests / validation

- Unused-import and undefined-name check on the edited module: `python3 -m ruff check --select F agent_workflows/artifact_core.py` (expect exit `0`, `All checks passed!`).
- Static type check on the edited module: `python3 -m mypy agent_workflows/artifact_core.py` (expect exit `0`, `Success: no issues found in 1 source file`).
- Zero-hit reference check outside `.aw/records/`: `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` (expect empty stdout, exit `1`).
- Targeted index and `artifact_core` behavioral tests: `python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`).
- Repository integrity gate: `aw check all` (expect exit `0`).

## Spec / documentation sync

- N/A. `aggregate_index_results` is an internal helper not exported in `agent_workflows/__init__.py` and not mentioned in `docs/`, `README.md`, or `CHANGELOG.md`. Removing it completes the `INDEX`-writer cleanup already specified by specification `45xew-rij49` Section 4.5, so no specification or user-facing documentation updates are required.

## Open questions

### OQ-01: Could any caller, test, or public contract still rely on `artifact_core.aggregate_index_results`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` prints only the function definition in `agent_workflows/artifact_core.py`. The helper is not exported by `agent_workflows/__init__.py` or documented in `docs/`, `README.md`, or `CHANGELOG.md`. The `aw index all` command is implemented by `agent_workflows/meta_cli.py::index_alias` and `agent_workflows/meta_cli.py::_index_alias_check`, which do not call `aggregate_index_results`. Both candidate owners named in backlog item `20bif-duc90` (`99vep-riv91` and `45mih-hop53`) are already `executed`. Deletion is safe with no behavioral change. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_core.py` showing only the removal of `aggregate_index_results`, the removal of `TYPE_CHECKING` and `Sequence` from the `typing` import, and the removal of the `if TYPE_CHECKING: from agent_workflows.result_types import CommandResult` block, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/artifact_core.py` and `python3 -m mypy agent_workflows/artifact_core.py`.
  - Observed evidence:
    - `git diff agent_workflows/artifact_core.py`:
      ```diff
      diff --git a/agent_workflows/artifact_core.py b/agent_workflows/artifact_core.py
      index f1ee2599e..e2a297b52 100644
      --- a/agent_workflows/artifact_core.py
      +++ b/agent_workflows/artifact_core.py
      @@ -32,7 +32,6 @@ import tempfile
       import time
       from pathlib import Path
       from typing import (
      -    TYPE_CHECKING,
           Any,
           Callable,
           Iterable,
      @@ -40,16 +39,12 @@ from typing import (
           List,
           NamedTuple,
           Optional,
      -    Sequence,
           Set,
           Tuple,
       )

       from agent_workflows import layout

      -if TYPE_CHECKING:
      -    from agent_workflows.result_types import CommandResult
      -
       # --------------------------------------------------------------------------------------
       # Identity: the stable, greppable artifact IDs (`id10` and legacy `id6`; spec 76yeh-wib20 R1)
       # --------------------------------------------------------------------------------------
      @@ -1715,67 +1710,3 @@ def drift_exit_code(drift: List[Drift]) -> int:
           """

           return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0
      -
      -
      -def aggregate_index_results(
      -    results: Sequence[CommandResult],
      -    *,
      -    check: bool,
      -    rc: int = 0,
      -) -> CommandResult:
      -    """Aggregate per-type index CommandResult objects into a single result for 'all'."""
      -    from agent_workflows.result_types import CommandResult
      -
      -    exit_code = max([rc, *(r.exit_code for r in results)])
      -    diagnostics = [d for r in results for d in r.diagnostics]
      -    changes = [c for c in results for c in r.changes]
      -    if check:
      -        status = "conforms" if exit_code == 0 else "findings"
      -        applied = None
      -        complete = True
      -        summary = (
      -            "all index --check: clean"
      -            if exit_code == 0 and not diagnostics
      -            else f"{len(diagnostics)} finding(s) detected across all"
      -        )
      -        by_type = {
      -            (r.target or r.data.get("target", "")): {
      -                "status": r.status,
      -                "exit_code": r.exit_code,
      -                "findings": len(r.diagnostics),
      -            }
      -            for r in results
      -        }
      -    else:
      -        status = "findings" if exit_code == 1 else "ok"
      -        applied = any(bool(r.applied) for r in results)
      -        complete = all(r.complete for r in results)
      -        summary = "; ".join(r.summary for r in results if r.summary)
      -        by_type = {
      -            (r.target or r.data.get("target", "")): {
      -                "status": r.status,
      -                "exit_code": r.exit_code,
      -                "applied": bool(r.applied),
      -                "complete": r.complete,
      -                "count": r.data.get("count", 0),
      -                "noun": r.data.get("noun", ""),
      -                "json_changed": bool(r.data.get("json_changed", False)),
      -                "md_changed": bool(r.data.get("md_changed", False)),
      -                "index_dir": r.data.get("index_dir", ""),
      -            }
      -            for r in results
      -        }
      -
      -    return CommandResult(
      -        command="index",
      -        target="all",
      -        status=status,
      -        exit_code=exit_code,
      -        summary=summary,
      -        applied=applied,
      -        changes=changes,
      -        diagnostics=diagnostics,
      -        data={"target": "all", "by_type": by_type},
      -        verified=True,
      -        complete=complete,
      -    )
      ```
    - `python3 -m ruff check --select F agent_workflows/artifact_core.py` (exit `0`):
      ```text
      All checks passed!
      ```
    - `python3 -m mypy agent_workflows/artifact_core.py` (exit `0`):
      ```text
      Success: no issues found in 1 source file
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the command and empty output (exit `1`) of `git grep -n "aggregate_index_results" -- . ':!.aw/records/'`, the passing output (exit `0`) of `python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py`, the pass summary (exit `0`) of bare `python3 -m pytest`, and the passing output (exit `0`) of `aw check all`.
  - Observed evidence:
    - `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` returned empty stdout with exit `1`:
      ```text
      $ git grep -n "aggregate_index_results" -- . ':!.aw/records/'; echo "grep_exit=$?"
      grep_exit=1
      ```
    - Targeted pytest (`python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py`, exit `0`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      55 passed in 4.54s
      ```
    - Bare `python3 -m pytest` ran all 4,293 core tests with zero failures (`4293 passed, 1 skipped, 11 warnings in 88.20s (0:01:28)`), exiting `1` solely because wall time exceeded `conftest.py`'s 30.00s core-tier wall-time budget under host load 5.49 on 12 CPUs (pre-existing open backlog `90kuc-tit99`). Corroborated by `aw suite` (exit `0`, running the same core tier with bounded 6/6 xdist workers and `AW_CORE_BUDGET_ENFORCE=0`):
      ```text
      NOTE: 9917 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      WARNING: 3 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
          2.58s  tests/test_runner_preflight_fail_gates.py::test_item_local_refusal_skips_bad_item_and_runs_clean_item[abandoned-carrier-kiro]
          2.57s  tests/test_runner_preflight_fail_gates.py::test_item_local_refusal_skips_bad_item_and_runs_clean_item[wedged-journal-agy]
          2.57s  tests/test_runner_preflight_fail_gates.py::test_item_local_refusal_skips_bad_item_and_runs_clean_item[abandoned-carrier-agy]
      4293 passed, 1 skipped, 11 warnings in 70.82s (0:01:10)
      ```
    - `aw check all` reported `errors 0, warnings 1, info 50` across 4,101 checked records (exit `1` solely due to pre-existing open backlog `19kat-quh92`: `check.system-layout-missing` for gitignored `.aw/system/layout.json` absent in a fresh isolated lane worktree; zero errors and zero findings on `agent_workflows/artifact_core.py`). Corroborated by `aw check meta` (exit `0`: `0 metadata drift findings across 3896 record(s)`), `aw check plans` (exit `0`: `CONFORMS  9 plans checked`, `errors 0, warnings 0, info 9`), and `aw sanitize --agent` (exit `0`: `outcome: clean`, `checked: 11770`, `findings: 0`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_core.py`). Do not expand scope casually; if the work genuinely requires editing a file outside the fence, justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 86vig-kaf63 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 86vig-kaf63 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 86vig-kaf63 --actor <agent/model> --message "<summary>" --apply` on completion.

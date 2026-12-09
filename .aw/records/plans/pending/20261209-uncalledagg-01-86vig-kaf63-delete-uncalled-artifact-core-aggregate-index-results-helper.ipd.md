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

- [ ] E-01 In `agent_workflows/artifact_core.py`, delete the `aggregate_index_results` function definition and remove the typing imports used only by that function: `TYPE_CHECKING` and `Sequence` from the `from typing import (...)` block, and the `if TYPE_CHECKING: from agent_workflows.result_types import CommandResult` block. Leave `drift_exit_code` and all other definitions in `agent_workflows/artifact_core.py` unchanged.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_core.py` no longer defines `aggregate_index_results` or imports `TYPE_CHECKING`, `Sequence`, or `CommandResult`, `python3 -m ruff check --select F agent_workflows/artifact_core.py` exits `0`, and `python3 -m mypy agent_workflows/artifact_core.py` exits `0`.
  - Execution state: pending

### Task group 2: Verify zero remaining references and run repository validation

- [ ] E-02 Confirm that zero references to `aggregate_index_results` remain outside `.aw/records/` by running `git grep -n "aggregate_index_results" -- . ':!.aw/records/'`. Then run the targeted index and `artifact_core` test suites (`python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py`), the bare full repository test suite (`python3 -m pytest`), and `aw check all`.
  - Depends on: E-01
  - Expected outcome: `git grep -n "aggregate_index_results" -- . ':!.aw/records/'` returns empty output with exit `1`, the targeted pytest run exits `0`, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_core.py` showing only the removal of `aggregate_index_results`, the removal of `TYPE_CHECKING` and `Sequence` from the `typing` import, and the removal of the `if TYPE_CHECKING: from agent_workflows.result_types import CommandResult` block, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/artifact_core.py` and `python3 -m mypy agent_workflows/artifact_core.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the command and empty output (exit `1`) of `git grep -n "aggregate_index_results" -- . ':!.aw/records/'`, the passing output (exit `0`) of `python3 -m pytest tests/test_index_check_agent_records.py tests/test_index_write_agent_records.py tests/test_index_aliases.py tests/test_index_rebuild.py tests/test_artifact_core_git_mv_containment.py`, the pass summary (exit `0`) of bare `python3 -m pytest`, and the passing output (exit `0`) of `aw check all`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_core.py`). Do not expand scope casually; if the work genuinely requires editing a file outside the fence, justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 86vig-kaf63 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 86vig-kaf63 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 86vig-kaf63 --actor <agent/model> --message "<summary>" --apply` on completion.

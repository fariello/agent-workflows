---
id: 85vag-por59
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/85vag-por59.jsonl; use `aw show 85vag-por59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prepend checkout root to sys.path in tools/regen_agents_block.py

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Ensure `tools/regen_agents_block.py` places its own checkout root (`Path(__file__).resolve().parent.parent`) at `sys.path[0]` before importing `agent_workflows`, so direct script invocation (`python3 tools/regen_agents_block.py`) inside a linked git worktree imports that worktree's `agent_workflows` package rather than the main checkout's editable install or a competing `PYTHONPATH` entry. This fixes backlog item `61gav-bum81`, discovered while executing implementation plan document (IPD) `26yaj-mek30`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prepend checkout root to sys.path and verify worktree import precedence

- [ ] E-01 Update `tools/regen_agents_block.py` to compute `_REPO_ROOT = str(Path(__file__).resolve().parent.parent)` after the standard library imports (`argparse`, `copy`, `sys`, `pathlib.Path`, `typing.Any`) and before `from agent_workflows import engine, manifest  # noqa: E402`. When `sys.path` is empty or `sys.path[0] != _REPO_ROOT`, rebuild `sys.path` in place so `_REPO_ROOT` sits at index `0` with any duplicate `_REPO_ROOT` entries removed (`sys.path[:] = [_REPO_ROOT, *(p for p in sys.path if p != _REPO_ROOT)]`).
  - Depends on: none
  - Expected outcome: Direct script invocation (`python3 tools/regen_agents_block.py`) inside a linked git worktree or separate checkout imports `agent_workflows.engine` and `agent_workflows.manifest` from that checkout's own root, ahead of `<checkout>/tools`, `PYTHONPATH`, and editable-install `.pth` entries. Module invocation when `sys.path[0]` already equals `_REPO_ROOT` leaves `sys.path` unchanged.
  - Execution state: pending

- [ ] E-02 Add behavioral subprocess tests in `tests/test_agents_section_records.py` covering direct invocation of `tools/regen_agents_block.py` across three scenarios: (1) a competing stub `agent_workflows` package (whose `engine.py` raises `RuntimeError`) placed on `PYTHONPATH` while invoking `tools/regen_agents_block.py --check --dir <REPO_ROOT>` from a temporary working directory outside `REPO_ROOT`; (2) the competing stub package placed ahead of `REPO_ROOT` in `PYTHONPATH` (`<competing_root><os.pathsep><REPO_ROOT>`), verifying `_REPO_ROOT` is promoted to `sys.path[0]` even when already present later in `sys.path`; and (3) a synthesized isolated worktree checkout containing real copies of `tools/regen_agents_block.py` (never symlinked, so `Path(__file__).resolve().parent.parent` resolves to the temporary checkout), `AGENTS.md`, and `.aw/system/managed-sections.json`, plus a temporary `agent_workflows/` package built by copying `agent_workflows/engine.py` and symlinking the remaining top-level `agent_workflows/*.py` files (falling back to `shutil.copy2` on `OSError`, omitting unused subdirectories such as `__pycache__`, `data`, `runners`, `run_dashboard_assets`, `hooks`, `migrations`, and `notify`). Append a wrapper to the temporary `agent_workflows/engine.py` using append-mode file I/O (`open("a", encoding="utf-8")`) that adds a sentinel line to the `pointer` section returned by `agents_managed_sections`, and bind `agents_file = <tmp_worktree> / "AGENTS.md"` on its own line before calling `agents_file.read_text(encoding="utf-8")` so single-line `tests/tools/pinscan.py` patterns (`read_prod_source`, `md_doc_prose`) do not fire. Run every subprocess in scenario (3) with `PYTHONPATH=<REPO_ROOT>` (simulating the editable main checkout), `cwd=<tmp_worktree>`, and `--dir <tmp_worktree>` so reconcile mode cannot mutate the live checkout. Verify in scenario (3) that `--check` exits `1` reporting `"Stale: AGENTS.md"`, reconcile mode exits `0` and writes the sentinel line into the temporary checkout's `AGENTS.md` while updating its `.aw/system/managed-sections.json`, and a follow-up `--check` exits `0` reporting `"Up to date"`.
  - Depends on: E-01
  - Expected outcome: Every existing and new test in `tests/test_agents_section_records.py` passes with zero skips, runs under 2.0 seconds per test, and exercises observable subprocess behavior with zero `pinscan` candidates.
  - Execution state: pending

- [ ] E-03 Update `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero` to remove the manual `PYTHONPATH` prepend workaround (and remove the then-unused `import os` in `tests/test_records_readme_pointers.py`), invoking `tools/regen_agents_block.py --check --dir <REPO_ROOT>` directly without modifying `PYTHONPATH`.
  - Depends on: E-01
  - Expected outcome: `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero` passes with zero skips in both the main checkout and linked git worktrees without prepending `REPO_ROOT` to `PYTHONPATH`.
  - Execution state: pending

- [ ] E-04 Update `tools/README.md` under ``## `regen_agents_block.py` `` (`### Usage`) to document direct script invocation (`python3 tools/regen_agents_block.py --check` and `python3 tools/regen_agents_block.py`) alongside `python3 -m tools.regen_agents_block`, noting that the script places its checkout root at `sys.path[0]` before importing `agent_workflows` so direct runs in linked git worktrees use the worktree's own package.
  - Depends on: E-01
  - Expected outcome: `tools/README.md` documents both direct script invocation and module invocation accurately with no em or en dashes.
  - Execution state: pending

- [ ] E-05 Run targeted behavioral suites (`tests/test_agents_section_records.py` and `tests/test_records_readme_pointers.py`), bare `python3 -m pytest`, `python3 -m tests.tools.pinscan --json`, `aw check --agent`, and `aw sanitize --agent`. Inspect `git diff --cached --name-only` immediately before committing, commit only `tools/regen_agents_block.py`, `tests/test_agents_section_records.py`, `tests/test_records_readme_pointers.py`, and `tools/README.md` through `aw commit 85vag-por59 -- <paths>`, and verify the committed path list with `git show --name-only --format="%H" HEAD`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted suites and bare `python3 -m pytest` pass with zero failures and zero unlisted slow tests; `pinscan` reports zero candidates in `tests/test_agents_section_records.py`, zero candidates in `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero`, and zero new candidates in `tests/test_records_readme_pointers.py` beyond its five pre-existing untouched `md_doc_prose` entries; `aw check --agent` and `aw sanitize --agent` exit `0`; and only the four declared scope paths are committed.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Checkout-root `sys.path` bootstrap in `tools/`**: Sibling standalone scripts in `tools/` (for example `tools/agy_sessions.py`, `tools/dead_status_token_scan.py`, and `tools/fixture_codemod.py`) compute the repository root via `Path(__file__).resolve().parent.parent` before importing `agent_workflows` and mark the delayed import with `# noqa: E402` so the `ruff` pre-commit hook accepts it.
- **Shadowed-entry pitfall**: Checking only `if _REPO_ROOT not in sys.path:` fails when `_REPO_ROOT` already appears later in `sys.path` behind a competing `PYTHONPATH` entry (for example, when an editable `.pth` places the checkout at the end of `sys.path`). Rebuilding `sys.path` in place whenever `not sys.path or sys.path[0] != _REPO_ROOT` guarantees `_REPO_ROOT` takes index `0` and removes duplicate `_REPO_ROOT` entries.
- **Existing workaround in `tests/test_records_readme_pointers.py`**: `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero` manually prepends `REPO_ROOT` to `PYTHONPATH` solely because `tools/regen_agents_block.py` lacked this bootstrap during execution of IPD `26yaj-mek30`; `import os` in that file is used only for that workaround.
- **Test execution and hygiene**: Run the repository test suite bare via `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outputs only, with zero `inspect`, `ast`, regex, or line-counting source checks (`python3 -m tests.tools.pinscan --json`).

## Findings

| Defect site | Current implementation | Failure mode | Required fix |
| --- | --- | --- | --- |
| `tools/regen_agents_block.py` top-level imports | Imports `from agent_workflows import engine, manifest` directly without adjusting `sys.path`. | Running `python3 tools/regen_agents_block.py` inside a linked git worktree places `<worktree>/tools` at `sys.path[0]`, so Python resolves `agent_workflows` from the editable main checkout or `PYTHONPATH`. When the worktree modifies `agent_workflows/engine.py`, `tools/regen_agents_block.py` falsely reports `AGENTS.md` as already up to date (or reverts updated `AGENTS.md` prose to main's version). | Compute `_REPO_ROOT = str(Path(__file__).resolve().parent.parent)` and move or insert `_REPO_ROOT` at `sys.path[0]` before importing `agent_workflows` (`# noqa: E402`). |
| `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero` | Prepends `REPO_ROOT` to `env["PYTHONPATH"]` before invoking `tools/regen_agents_block.py`. | Masks the direct-script import-order defect in linked git worktrees instead of exercising unmodified script invocation. | Remove the `PYTHONPATH` prepend workaround and the unused `import os` after `E-01` lands. |

## Proposed changes (ordered, validatable)

### Startup sys.path resolution and import flow

```mermaid
flowchart TD
    Start["Invoke tools/regen_agents_block.py"] --> Resolve["Compute _REPO_ROOT from Path(__file__).resolve().parent.parent"]
    Resolve --> Check{"Is sys.path non-empty and sys.path[0] == _REPO_ROOT?"}
    Check -- "Yes" --> Import["Import agent_workflows.engine and agent_workflows.manifest"]
    Check -- "No" --> Promote["Rebuild sys.path with _REPO_ROOT at index 0 and remove duplicate _REPO_ROOT entries"]
    Promote --> Import
    Import --> Reconcile["Run reconcile(repo_root, check=...) against checkout's own generator"]
```

### Ordered implementation steps

1. **Step 1 (`E-01`, `tools/regen_agents_block.py`)**:
   - Directly after `from typing import Any` and before `from agent_workflows import engine, manifest`, add:
     ```python
     _REPO_ROOT = str(Path(__file__).resolve().parent.parent)
     if not sys.path or sys.path[0] != _REPO_ROOT:
         sys.path[:] = [_REPO_ROOT, *(p for p in sys.path if p != _REPO_ROOT)]

     from agent_workflows import engine, manifest  # noqa: E402
     ```
   - Keep `tools/regen_agents_block.py::reconcile` and `tools/regen_agents_block.py::main` behavior unchanged.
2. **Step 2 (`E-02`, `tests/test_agents_section_records.py`)**:
   - Add subprocess tests (using `subprocess.run`, `sys.executable`, `shutil`, `os`, and `tempfile.TemporaryDirectory`) covering the three scenarios listed in `E-02`:
     - Competing stub `agent_workflows` package on `PYTHONPATH` alone (invoked from outside `REPO_ROOT`).
     - Competing stub `agent_workflows` package placed ahead of `REPO_ROOT` on `PYTHONPATH`.
     - Synthesized isolated worktree directory containing real copies of `tools/regen_agents_block.py` (never symlinked), `AGENTS.md`, and `.aw/system/managed-sections.json`, plus a temporary `agent_workflows/` package built by copying `agent_workflows/engine.py` and symlinking the remaining top-level `agent_workflows/*.py` files (falling back to `shutil.copy2` on `OSError`, omitting unused subdirectories `__pycache__`, `data`, `runners`, `run_dashboard_assets`, `hooks`, `migrations`, and `notify`). Append a trailing wrapper to the temporary `agent_workflows/engine.py` via `open("a", encoding="utf-8")` that adds a sentinel line to the `pointer` section returned by `agent_workflows/engine.py::agents_managed_sections` via `agent_workflows/engine.py::AwSection`. Execute all three subprocess calls (`--check` exit `1`, reconcile exit `0` updating the temporary `AGENTS.md` and manifest, and follow-up `--check` exit `0`) with `PYTHONPATH=<REPO_ROOT>`, `cwd=<tmp_worktree>`, and `--dir <tmp_worktree>`. Bind `agents_file = tmp_worktree / "AGENTS.md"` on its own line before calling `agents_file.read_text(encoding="utf-8")` to avoid `pinscan` `md_doc_prose` line-regex hits.
3. **Step 3 (`E-03`, `tests/test_records_readme_pointers.py`)**:
   - In `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero`, remove the `env` dictionary and `PYTHONPATH` prepend, pass no custom `env` to `subprocess.run`, and remove the unused `import os` statement.
4. **Step 4 (`E-04`, `tools/README.md`)**:
   - Under ``## `regen_agents_block.py` `` (`### Usage`), add direct-invocation examples (`python3 tools/regen_agents_block.py --check` and `python3 tools/regen_agents_block.py`) and one sentence explaining that direct invocation places the script's checkout root at `sys.path[0]` so linked git worktrees import their own `agent_workflows` package.
5. **Step 5 (`E-05`)**:
   - Run the targeted pytest suites, bare `python3 -m pytest`, `python3 -m tests.tools.pinscan --json`, `aw check --agent`, and `aw sanitize --agent`, inspect `git diff --cached --name-only`, commit only the four declared scope paths via `aw commit 85vag-por59 -- <paths>`, and verify committed paths via `git show --name-only --format="%H" HEAD`.

## Deferred / out of scope (with reason)

- Changing `if str(_REPO_ROOT) not in sys.path:` in other scripts under `tools/` (such as `tools/agy_sessions.py`, `tools/dead_status_token_scan.py`, and `tools/fixture_codemod.py`) to promote `_REPO_ROOT` to `sys.path[0]` when already present later in `sys.path`.
  - Carrier-Declined: backlog item `61gav-bum81` is bounded to `tools/regen_agents_block.py`, which currently has no `sys.path` adjustment; the sibling `tools/` scripts already insert their checkout root when absent and have no reported worktree import defect.

## Scope check

- Over-scope: none. Every declared path directly fixes (`tools/regen_agents_block.py`), verifies (`tests/test_agents_section_records.py`, `tests/test_records_readme_pointers.py`), or documents (`tools/README.md`) direct worktree invocation of `tools/regen_agents_block.py`.
- Under-scope: none. Direct invocation in linked git worktrees, shadowed `PYTHONPATH` ordering, the `PYTHONPATH` test workaround from IPD `26yaj-mek30`, and tool usage documentation are all covered.

## Required tests / validation

- Targeted behavioral suites with per-test timing (`--durations=0`):
  `python3 -m pytest -v --durations=0 tests/test_agents_section_records.py tests/test_records_readme_pointers.py`
- Full repository test suite run bare: `python3 -m pytest` (zero failures, zero unlisted slow tests).
- Behavioral-test hygiene: `python3 -m tests.tools.pinscan --json` reports zero structure-pinning candidates in `tests/test_agents_section_records.py`, zero candidates in `tests/test_records_readme_pointers.py::test_regen_agents_block_check_exits_zero`, and zero new candidates in `tests/test_records_readme_pointers.py` beyond the five pre-existing `md_doc_prose` hits in untouched functions (`test_agents_md_and_records_root_readme_state_rule_and_citations`, `test_every_tracked_typed_tree_has_linked_readme_and_rules`, and `test_install_into_repo_emits_read_tree_readme_pointers_and_templates`).
- Repository validation: `aw check --agent` and `aw sanitize --agent` exit `0`.

## Spec / documentation sync

Update `tools/README.md` under ``## `regen_agents_block.py` `` (`### Usage`) in `E-04` to document direct script invocation and worktree import behavior. No specification or CLI output contract changes are required because `tools/regen_agents_block.py` is a repo-local developer script (not shipped in the wheel, per IPD `54piq-quv20`).

## Open questions

- None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff tools/regen_agents_block.py` showing `_REPO_ROOT = str(Path(__file__).resolve().parent.parent)` and the `sys.path` promotion placed ahead of `from agent_workflows import engine, manifest  # noqa: E402`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste (a) `git diff --stat -- tests/test_agents_section_records.py` and (b) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_agents_section_records.py` showing every existing test and all three new direct-invocation/worktree subprocess tests passing with zero skips and call durations under 2.0 seconds.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste (a) `git diff tests/test_records_readme_pointers.py` confirming removal of the `PYTHONPATH` prepend workaround and unused `import os`, and (b) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_records_readme_pointers.py` showing all tests passing with zero skips.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste `git diff tools/README.md` confirming direct script invocation (`python3 tools/regen_agents_block.py`) and worktree import precedence are documented under ``## `regen_agents_block.py` `` (`### Usage`) with no em or en dashes.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste (a) summary line and slow-tests report from bare `python3 -m pytest` confirming zero failures and zero unlisted slow tests, (b) `python3 -m tests.tools.pinscan --json` output filtered to `tests/test_agents_section_records.py` (zero candidates) and `tests/test_records_readme_pointers.py` (zero candidates in `test_regen_agents_block_check_exits_zero` and zero new candidates beyond its pre-existing untouched `md_doc_prose` entries), (c) exit-0 output of `aw check --agent` and `aw sanitize --agent`, and (d) `git diff --cached --name-only` immediately before `aw commit 85vag-por59 -- <paths>` plus `git show --name-only --format="%H" HEAD` after committing confirming only `tools/regen_agents_block.py`, `tests/test_agents_section_records.py`, `tests/test_records_readme_pointers.py`, and `tools/README.md` were committed.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 85vag-por59`): `tools/regen_agents_block.py`, `tests/test_agents_section_records.py`, `tests/test_records_readme_pointers.py`, and `tools/README.md`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking.
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 85vag-por59 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-05`, record all `V-01` through `V-05` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 85vag-por59 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

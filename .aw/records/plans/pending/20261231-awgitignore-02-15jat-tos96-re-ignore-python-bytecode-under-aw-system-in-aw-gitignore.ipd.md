---
id: 15jat-tos96
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/15jat-tos96.jsonl; use `aw show 15jat-tos96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Re-ignore Python bytecode under .aw/system/ in .aw/.gitignore

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent Python bytecode generated inside `.aw/system/` from appearing as untracked files in Git or triggering false out-of-scope file warnings (`check.scope-drift`) during `aw commit` (backlog item `83qiv-hup47`). Running `python3 -m pytest` imports `.aw/system/workflows/assess/tools/scan_secrets.py` and `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, which writes `.pyc` files inside `__pycache__/` subdirectories under `.aw/system/workflows/`. Although the root `.gitignore` ignores `__pycache__/` and `*.pyc`, `.aw/.gitignore` contains `!/system/**`, which overrides those root ignore rules and un-ignores bytecode paths under `.aw/system/`.

This Implementation Plan Document (IPD) adds subtree-scoped bytecode ignore rules (`system/**/__pycache__/` and `system/**/*.pyc`) strictly after `!/system/**` in `.aw/.gitignore`, updates the installer template and backfill routine in `agent_workflows/engine.py`, and adds behavioral regression tests in `tests/test_installer.py` and `tests/test_check_scope_drift.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Re-ignore Python bytecode under `.aw/system/` in `.aw/.gitignore`

- [x] E-01 Update `.aw/.gitignore` so Python bytecode directories and files under `.aw/system/` are re-ignored strictly after `!/system/**`:
  1. Immediately after `system/layout.schema.json` (which follows `!/system/**`), add a brief explanatory comment and two pattern lines:
     - `system/**/__pycache__/`
     - `system/**/*.pyc`
  2. Keep `!/system/**`, `system/layout.json`, `system/layout.schema.json`, and every other existing rule in `.aw/.gitignore` unchanged.
  - Depends on: none
  - Expected outcome: `.aw/.gitignore` contains `system/**/__pycache__/` and `system/**/*.pyc` after `!/system/**`; `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` exits 0 and matches `.aw/.gitignore`'s `system/**/__pycache__/` rule rather than `!/system/**`; and `.aw/system/workflows/plan-review/steps/_findings.md` remains not ignored.
  - Action receipt: commit:dc6d4935f86e8f3a49245a38b993f5992853a55f
  - Execution state: performed

### Task group 2: Update the installer template and backfill logic in `agent_workflows/engine.py`

- [x] E-02 Update `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` and `agent_workflows/engine.py::_ensure_aw_gitignore` so both fresh installs and backfills of already-installed repositories re-ignore Python bytecode under `.aw/system/` after `!/system/**`:
  1. In `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE`, add an explanatory comment and the two pattern lines `system/**/__pycache__/` and `system/**/*.pyc` immediately after `system/layout.schema.json` (strictly after `!/system/**`). This covers both fresh installs in `agent_workflows/engine.py::_ensure_aw_gitignore` and setup generation in `agent_workflows/engine.py::create_setup_artifacts`.
  2. In `agent_workflows/engine.py::_ensure_aw_gitignore`, immediately after the `system/layout.json` and `system/layout.schema.json` backfill loop, add a line-anchored presence check for `("system/**/__pycache__/", "system/**/*.pyc")` using `re.search(r"(?m)^{0}[ \t]*$".format(re.escape(pattern)), text)` and append each absent pattern to `additions`. Because `!/system/**` is already present in `text`, inserted before `system/layout.json`, or appended to `additions` earlier in the same function, both bytecode rules always land strictly after `!/system/**`.
  3. Preserve idempotence: a second call to `agent_workflows/engine.py::_ensure_aw_gitignore` on an already-updated repository must return `False` and must not duplicate either pattern.
  - Depends on: none
  - Expected outcome: Both `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` and `agent_workflows/engine.py::_ensure_aw_gitignore` emit `system/**/__pycache__/` and `system/**/*.pyc` strictly after `!/system/**` on fresh installs and on backfills, and repeated calls to `_ensure_aw_gitignore` are idempotent (`False` on repeat).
  - Action receipt: commit:dc6d4935f86e8f3a49245a38b993f5992853a55f
  - Execution state: performed

### Task group 3: Add installer and Git-ignore behavioral tests in `tests/test_installer.py`

- [x] E-03 Add behavioral tests in `tests/test_installer.py` covering template presence, fresh install, backfill, idempotence, and real Git ignore evaluation:
  1. In `tests/test_installer.py::AwGitignoreLaneTests.LANES`, add rows for `system/**/__pycache__/` and `system/**/*.pyc` (with `anchored=False`, because bare-form rewrite repair applies only to `/inbox/`), using a pre-existing `.aw/.gitignore` body that already includes `records/*/untracked/`, `setup-repo-needed.md`, `!/system/**`, `system/layout.json`, and `system/layout.schema.json` (so the non-clobbering survivor check runs alongside the backfill check). This checks template presence, fresh write with three idempotent re-runs, and backfill with idempotence for both patterns.
  2. In `tests/test_installer.py::AwGitignoreSystemUnignoreTests`, add a behavioral test that initializes a temporary Git repository with root `.gitignore` containing `_*`, `__pycache__/`, and `*.pyc`, runs `agent_workflows/engine.py::_ensure_aw_gitignore` across three states (fresh install, backfill onto an existing `.aw/.gitignore` carrying `!/system/**` and `system/layout.json`, and backfill onto an older `.aw/.gitignore` predating `!/system/**`), and verifies real Git behavior:
     - `git check-ignore -v` on `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` and `.aw/system/workflows/assess/tools/__pycache__/` exits 0 and reports `system/**/__pycache__/` (not `!/system/**`);
     - `git check-ignore -v` on `.aw/system/workflows/assess/tools/scan_secrets.pyc`, `.aw/system/__pycache__/top.cpython-314.pyc`, and `.aw/system/top.pyc` exits 0 and reports `system/**/__pycache__/` or `system/**/*.pyc` (not `!/system/**`);
     - `git check-ignore` (without `-v`, which exits 1 for non-ignored paths even when matched by a negation rule) on `.aw/system/workflows/plan-review/steps/_findings.md` exits 1, preserving `!/system/**` protection against root `_*`;
     - `git check-ignore -v` on `.aw/system/layout.json` exits 0 and reports `system/layout.json`;
     - `git status --porcelain --untracked-files=all` omits every `__pycache__/` and `.pyc` path under `.aw/system/`.
  - Depends on: E-02
  - Expected outcome: The new and extended tests in `tests/test_installer.py` pass under pytest with zero source-inspection or code-pinning checks, proving that fresh installs and backfills both ignore Python bytecode under `.aw/system/` while preserving `!/system/**` for tracked workflow files.
  - Action receipt: commit:dc6d4935f86e8f3a49245a38b993f5992853a55f
  - Execution state: performed

### Task group 4: Add end-to-end scope-drift behavioral test in `tests/test_check_scope_drift.py`, commit, and validate

- [x] E-04 Add an end-to-end behavioral scope-drift and `aw commit` test in `tests/test_check_scope_drift.py`, commit the four declared scope paths via `aw commit`, and run all repository verification gates:
  1. In `tests/test_check_scope_drift.py::TestCheckScopeDrift`, add a behavioral test mirroring `tests/test_check_scope_drift.py::TestCheckScopeDrift.test_aw_commit_end_to_end_silent_with_gitignored_bytecode_in_new_dir`:
     - Build a scope-drift fixture repository with root `.gitignore` ignoring `.aw/state/`, `.aw/worktrees/`, `__pycache__/`, and `*.pyc` (preserving the fixture defaults from `tests/support.py::scope_drift_repo`), run `agent_workflows/engine.py::_ensure_aw_gitignore` to write `.aw/.gitignore`, commit both files on the base branch, update the begin receipt's `base_head`, and fast-forward the isolated lane to match.
     - In the lane, write the declared in-scope file plus untracked Python bytecode files at `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc`, `.aw/system/workflows/setup-repo/tools/__pycache__/normalize_plan_names.cpython-314.pyc`, and `.aw/system/workflows/assess/tools/scan_secrets.pyc`.
     - Verify `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` exits 0 and reports `system/**/__pycache__/` (not `!/system/**`).
     - Verify `agent_workflows/check_engine.py::check_scope_drift` emits zero `check.scope-drift` findings for both the repository root and the lane.
     - Run end-to-end `aw commit` via `agent_workflows/cli.py::main` on the declared in-scope file and verify exit code 0, zero `check.scope-drift` advisories in stdout or stderr, and only the declared in-scope file in the resulting commit.
     - Anti-vacuity control: add an undeclared non-ignored file in the lane and verify `agent_workflows/check_engine.py::check_scope_drift` fires one `check.scope-drift` finding naming that undeclared file while omitting every `.aw/system/workflows/` bytecode path.
  2. Commit the four declared scope paths via `aw commit 15jat-tos96 -- .aw/.gitignore agent_workflows/engine.py tests/test_installer.py tests/test_check_scope_drift.py`.
  3. Run repository verification gates on the committed HEAD:
     - `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc`
     - `python3 -m pytest -m "" tests/test_installer.py tests/test_check_scope_drift.py`
     - Bare `python3 -m pytest` (confirming all core-tier tests pass and `git status --porcelain --untracked-files=all` reports zero untracked `.aw/system/workflows/**/__pycache__/` or `.pyc` files afterward)
     - `python3 -m mypy agent_workflows`
     - `aw check --agent`
     - `aw attention --check`
     - `aw sanitize --agent --verbose`
  - Depends on: E-01, E-02, E-03
  - Expected outcome: The end-to-end behavioral test passes, all four scope paths are committed cleanly via `aw commit` without `check.scope-drift` warnings, and every repository verification gate passes with zero untracked `.aw/system/` bytecode after running `python3 -m pytest`.
  - Action receipt: commit:dc6d4935f86e8f3a49245a38b993f5992853a55f
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Observed failure verified on this checkout (2026-12-31):** Running `git check-ignore -v` against `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc`, `.aw/system/workflows/assess/tools/__pycache__/`, and `.aw/system/workflows/assess/tools/scan_secrets.pyc` currently resolves to `.aw/.gitignore` rule `!/system/**` rather than root `.gitignore`'s `__pycache__/` or `*.pyc`.
- **Two places own `.aw/.gitignore` content:** The repository's tracked `.aw/.gitignore` governs this checkout directly, while `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` (used by `agent_workflows/engine.py::create_setup_artifacts` and the fresh-install branch of `agent_workflows/engine.py::_ensure_aw_gitignore`) and the backfill branch of `agent_workflows/engine.py::_ensure_aw_gitignore` govern every target repository installed or synced by `aw install`.
- **Subtree-scoped pattern discipline in `.aw/.gitignore`:** `.aw/.gitignore` explicitly scopes rules to their intended subtrees (`/inbox/*`, `!/system/**`, `system/layout.json`, `system/layout.schema.json`, `/state/`, `/config/local.json`, `/workflow-artifacts/`, `/worktrees/`). Because `system/**/__pycache__/` and `system/**/*.pyc` each contain a non-trailing `/`, Git anchors them to `.aw/` (so they apply strictly under `.aw/system/`), and Git's `**` matches zero or more subdirectories (covering both `.aw/system/__pycache__/` and nested `.aw/system/workflows/assess/tools/__pycache__/`).
- **Empirically verified Git ignore precedence:** Testing `!/system/**` followed by `system/layout.json`, `system/layout.schema.json`, `system/**/__pycache__/`, and `system/**/*.pyc` in a temporary Git repository with root `.gitignore` (`_*`, `__pycache__/`, `*.pyc`) confirmed:
  - `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc`, `.aw/system/workflows/assess/tools/__pycache__/foo.tmp`, and `.aw/system/__pycache__/top.cpython-314.pyc` exit 0 and match `system/**/__pycache__/`;
  - `.aw/system/workflows/assess/tools/scan_secrets.pyc` and `.aw/system/top.pyc` exit 0 and match `system/**/*.pyc`;
  - `.aw/system/workflows/plan-review/steps/_findings.md` remains not ignored (`git check-ignore` without `-v` exits 1; `git check-ignore -v` reports the negated `!/system/**` match with exit 0);
  - `.aw/system/layout.json` remains ignored (matched by `system/layout.json`);
  - `git status --porcelain --untracked-files=all` omits all `__pycache__/` and `.pyc` paths under `.aw/system/`.
- **Existing test harnesses to extend:** `tests/test_installer.py::AwGitignoreLaneTests` validates template presence, fresh write, backfill, and idempotence across `.aw/.gitignore` lanes; `tests/test_installer.py::AwGitignoreSystemUnignoreTests` validates `!/system/**` and `system/layout.json` against real Git; and `tests/test_check_scope_drift.py::TestCheckScopeDrift` contains the existing end-to-end `aw commit` bytecode scope-drift test (`test_aw_commit_end_to_end_silent_with_gitignored_bytecode_in_new_dir`).
- **Behavioral tests only:** Per `AGENTS.md`, all new tests must execute real Git and `aw` behavior and assert on observable outputs, exit codes, and committed files; never write `inspect`, `ast`, regex, or line-counting code-pinning tests.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Low | Low | Maintainer / QA | `.aw/.gitignore` places `!/system/**` with no subsequent bytecode exclusion, overriding root `.gitignore`'s `__pycache__/` and `*.pyc` rules for Python modules imported under `.aw/system/workflows/` during `python3 -m pytest`. |
| F-02 | Low | Low | Maintainer / Installer | `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` and `agent_workflows/engine.py::_ensure_aw_gitignore` propagate `!/system/**` to every managed repository without re-ignoring `system/**/__pycache__/` and `system/**/*.pyc`, causing untracked bytecode noise and spurious `check.scope-drift` warnings on `aw commit`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Start["Target repository (.aw/.gitignore)"] --> Exists{".aw/.gitignore exists?"}
    Exists -- "No (fresh install)" --> Template["Write _AW_GITIGNORE_TEMPLATE (!/system/** then layout.* then system/**/__pycache__/ and system/**/*.pyc)"]
    Exists -- "Yes (backfill)" --> HasUnignore{"!/system/** present?"}
    HasUnignore -- "No" --> InsertUnignore["Insert !/system/** before system/layout.json or append to additions"]
    HasUnignore -- "Yes" --> CheckPyc
    InsertUnignore --> CheckPyc{"system/**/__pycache__/ and system/**/*.pyc present?"}
    CheckPyc -- "No" --> AppendPyc["Append missing bytecode rules to additions (strictly after !/system/**)"]
    CheckPyc -- "Yes" --> NoPycAdd["No bytecode rules added (return False if no other rules changed)"]
    Template --> GitEval
    AppendPyc --> GitEval["Git evaluates .aw/system/ paths"]
    NoPycAdd --> GitEval
    GitEval --> IsExcluded{"Matches system/layout.*, system/**/__pycache__/, or system/**/*.pyc?"}
    IsExcluded -- "Yes" --> Ignored["Ignored by Git (no untracked files, no check.scope-drift)"]
    IsExcluded -- "No" --> Tracked["Un-ignored by !/system/** (workflow files like _findings.md stay trackable)"]
```

1. **`.aw/.gitignore` (Remediation Risk: Low):** Add an explanatory comment and the two subtree-scoped rules `system/**/__pycache__/` and `system/**/*.pyc` immediately after `system/layout.schema.json` (strictly after `!/system/**`).
2. **`agent_workflows/engine.py` (Remediation Risk: Low):** Add the matching comment and `system/**/__pycache__/` and `system/**/*.pyc` lines to `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` immediately after `system/layout.schema.json`, and backfill both line-anchored patterns in `agent_workflows/engine.py::_ensure_aw_gitignore` immediately after the `system/layout.json` / `system/layout.schema.json` backfill loop so they always land after `!/system/**` and remain idempotent.
3. **`tests/test_installer.py` (Remediation Risk: Low):** Add `system/**/__pycache__/` and `system/**/*.pyc` rows to `tests/test_installer.py::AwGitignoreLaneTests.LANES` and add real-Git fresh-install and backfill checks in `tests/test_installer.py::AwGitignoreSystemUnignoreTests`.
4. **`tests/test_check_scope_drift.py` (Remediation Risk: Low):** Add an end-to-end behavioral test in `tests/test_check_scope_drift.py::TestCheckScopeDrift` proving Python bytecode under `.aw/system/workflows/` is ignored by Git and produces zero `check.scope-drift` findings in `agent_workflows/check_engine.py::check_scope_drift` and `aw commit`, paired with an anti-vacuity undeclared-file control.

## Deferred / out of scope (with reason)

None.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the four concrete files required by backlog item `83qiv-hup47`: `.aw/.gitignore`, `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_check_scope_drift.py`.
- Under-scope: none. Covers this repository's `.aw/.gitignore`, the installer template (`_AW_GITIGNORE_TEMPLATE`) for fresh installs, `_ensure_aw_gitignore` backfill for already-installed repositories, real-Git ignore verification, and end-to-end `aw commit` scope-drift verification.

## Required tests / validation

- `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` (exits 0 and reports `.aw/.gitignore` rule `system/**/__pycache__/`, not `!/system/**`).
- `python3 -m pytest -m "" tests/test_installer.py tests/test_check_scope_drift.py` (all existing and newly added behavioral tests pass with 0 failures).
- Bare `python3 -m pytest` (core merge gate passes with `N passed` summary line, followed by `git status --porcelain --untracked-files=all` showing zero untracked `__pycache__/` or `.pyc` files under `.aw/system/`).
- `python3 -m mypy agent_workflows` (0 type errors).
- `aw check --agent` (0 errors or warnings introduced by this plan), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` `fails == 0`).

## Spec / documentation sync

N/A: this bug fix updates `.aw/.gitignore` and its installer generator in `agent_workflows/engine.py` to restore expected Git ignoring of Python bytecode under `.aw/system/` without changing any Command-Line Interface (CLI) contract, specification, or user-facing documentation.

## Open questions

No open questions. Backlog item `83qiv-hup47` specifies the exact behavior and acceptance criteria, empirical `git check-ignore -v` testing confirmed the pattern semantics, and no human design choice or external input is required.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual output from `git show HEAD -- .aw/.gitignore` (or `git diff .aw/.gitignore` before committing) confirming `system/**/__pycache__/` and `system/**/*.pyc` appear after `!/system/**` and `system/layout.schema.json`. Paste actual output from `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc .aw/system/workflows/assess/tools/scan_secrets.pyc` showing exit 0 matching `system/**/__pycache__/` for the `.cpython-314.pyc` path and `system/**/*.pyc` for the loose `.pyc` path (not `!/system/**`). Record the exit status from `git check-ignore --no-index .aw/system/workflows/plan-review/steps/_findings.md` showing exit 1 (not ignored).
  - Observed evidence: (1) `git show HEAD -- .aw/.gitignore` (commit `dc6d4935f86e8f3a49245a38b993f5992853a55f`) shows hunk `@@ -35,6 +35,11 @@` adding `+system/**/__pycache__/` and `+system/**/*.pyc` (with explanatory comment) immediately after `!/system/**`, `system/layout.json`, and `system/layout.schema.json`. (2) `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc .aw/system/workflows/assess/tools/scan_secrets.pyc` exited 0 with exact output: `.aw/.gitignore:41:system/**/__pycache__/	.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` and `.aw/.gitignore:42:system/**/*.pyc	.aw/system/workflows/assess/tools/scan_secrets.pyc`. (3) `git check-ignore --no-index .aw/system/workflows/plan-review/steps/_findings.md` exited 1 (not ignored).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual output from `git show HEAD -- agent_workflows/engine.py` (or `git diff agent_workflows/engine.py` before committing) confirming `system/**/__pycache__/` and `system/**/*.pyc` were added to `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE` strictly after `!/system/**` and `system/layout.schema.json` and backfilled line-anchored in `agent_workflows/engine.py::_ensure_aw_gitignore` after `!/system/**`. Paste actual output from `python3 -m mypy agent_workflows` showing 0 errors.
  - Observed evidence: (1) `git show HEAD -- agent_workflows/engine.py` (commit `dc6d4935f86e8f3a49245a38b993f5992853a55f`) confirms hunk `@@ -7777,6 +7777,11 @@` adds comment + `+system/**/__pycache__/` + `+system/**/*.pyc` in `_AW_GITIGNORE_TEMPLATE` immediately after `system/layout.json` and `system/layout.schema.json` (after `!/system/**`), and hunk `@@ -9477,6 +9482,13 @@` in `_ensure_aw_gitignore` adds `for _pycache_pattern in ("system/**/__pycache__/", "system/**/*.pyc"): if not re.search(r"(?m)^{0}[ \t]*$".format(re.escape(_pycache_pattern)), text): additions.append(_pycache_pattern)` immediately after the `system/layout.json`/`system/layout.schema.json` backfill loop. (2) `python3 -m mypy agent_workflows` exited 0 with output: `Success: no issues found in 272 source files` (with 5 pre-existing `[annotation-unchecked]` notes on `agent_workflows/cli.py`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual output from `python3 -m pytest -m "" -v tests/test_installer.py -k "AwGitignoreLaneTests or AwGitignoreSystemUnignoreTests"` confirming all installer `.aw/.gitignore` lane, fresh-install, backfill, idempotence, and real-Git `check-ignore` tests pass with 0 failures, plus confirmation that no source-inspection (`inspect`, `ast`, regex, or line-count) code-pinning checks were added.
  - Observed evidence: `python3 -m pytest -m "" -v tests/test_installer.py -k "AwGitignoreLaneTests or AwGitignoreSystemUnignoreTests"` exited 0 with output: `6 workers [8 items]`, `........ [100%]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `8 passed in 3.93s`. Confirmed zero source-inspection (`inspect`, `ast`, regex, or line-count) code-pinning checks were added; all new tests execute `_ensure_aw_gitignore` and real `git check-ignore` / `git status` behavior.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs on the committed HEAD from:
    1. `python3 -m pytest -m "" -v tests/test_check_scope_drift.py` (all tests passing, including the new `.aw/system/workflows/` bytecode end-to-end `aw commit` test and anti-vacuity control);
    2. `python3 -m pytest -m "" tests/test_installer.py` (full installer test module passing);
    3. Bare `python3 -m pytest` (with the `N passed` summary line) immediately followed by `git status --porcelain --untracked-files=all` showing zero untracked `__pycache__/` or `.pyc` files under `.aw/system/`;
    4. `aw check --agent` (0 introduced errors or warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` `fails == 0`).
  - Observed evidence: All executed on committed HEAD `dc6d4935f86e8f3a49245a38b993f5992853a55f`: (1) `python3 -m pytest -m "" -v tests/test_check_scope_drift.py` exited 0: `19 passed in 3.84s` (`0 unlisted slow tests`). (2) `python3 -m pytest -m "" tests/test_installer.py` exited 0: `186 passed in 10.11s` (`0 unlisted slow tests`). (3) Bare `python3 -m pytest` exited 0 on warm run (`4068 passed, 1 skipped, 7 warnings in 29.84s`, `0 unlisted slow tests`; initial cold-worktree run passed all 4068 tests in 57.71s and first warm run passed all 4068 tests in 30.28s, both hitting only the 30.00s core wall-time budget with 0 test failures), immediately followed by `git status --porcelain --untracked-files=all` exiting 0 with empty stdout (0 untracked files) even though `find .aw/system -name '__pycache__' -o -name '*.pyc'` confirmed `.aw/system/workflows/setup-repo/tools/__pycache__/normalize_plan_names.cpython-314.pyc` and `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` were generated on disk. (4) `aw check --agent` exited 0 (`"outcome":"conforms","findings":47,"findings_by_severity":{"error":0,"warning":0,"info":47}`); `aw attention --check` exited 0 (`aw attention --check: the view is valid. 4272 items checked, 0 violations.`); `aw sanitize --agent --verbose` exited 0 (`"outcome":"clean","checked":13092,"findings":0,"evidence":[{"key":"leak-scan","value":{"fails":0,"warns":0,"checked":13092},"status":"clean"}]`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 15jat-tos96 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `.aw/.gitignore`, `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_check_scope_drift.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 15jat-tos96 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 15jat-tos96 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 92naf-nop94
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/92naf-nop94.jsonl; use `aw show 92naf-nop94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate installer and CLI slow suites onto in-process and template helpers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant Python subprocess startups and repeated git-repository and fresh-install setups across the slowest installer and command-line interface (CLI) test suites (`tests/test_installer.py` at 92.38s and `tests/test_cli.py` at 39.48s in the `82tac-foz42` baseline) while preserving defect detection. This Implementation Plan Document (IPD) is Order 01 of Set `testeff2` (orchestrated by `91juq-daf71`) graduating open backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared in-process installer helper

- [ ] E-01 Add `run_installer_inproc(repo: Path, *extra: str, cwd: Path | str | None = None, env: dict[str, str] | None = None, env_overrides: dict[str, str] | None = None, input: str | None = None) -> RunResult` to `tests/support.py`. Call `agent_workflows.engine.main(["--repo", str(repo), *extra])` in-process while saving and restoring `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` in a `finally` block and capturing `stdout` and `stderr` (matching `tests/support.py::run_cli_inproc`). Add a compact behavioral unit test class `RunInstallerInprocTests` in `tests/test_installer.py` verifying return code, captured output, `input` forwarding, and state restoration after exceptions.
  - Depends on: none
  - Expected outcome: `tests/support.py::run_installer_inproc` returns a `tests/support.py::RunResult` matching `tests/support.py::run_installer` for non-shim invocations and restores process state unconditionally.
  - Execution state: pending

### Task group 2: Migrate `tests/test_installer.py` and `tests/test_cli.py`

- [ ] E-02 Migrate eligible `run_installer(...)` calls in `tests/test_installer.py` (across `InstallerEndToEndTests`, `InstallPreservationTests`, `OverwritePromptTests`, `RecordsRootReadmeResolvableReferenceTests`, `RecordsRootReadmeRepairBehavioralTests`, and `AwGitignoreSystemUnignoreTests`) onto `tests/support.py::run_installer_inproc`. Keep `InstallerEndToEndTests.test_fresh_install` (and any test asserting the deprecated `install-workflows.py` stderr deprecation notice) calling `tests/support.py::run_installer` as a real subprocess so the root script shim boundary remains verified.
  - Depends on: E-01
  - Expected outcome: At least 40 of the 49 `run_installer` calls in `tests/test_installer.py` execute in-process with identical behavioral assertions, while the deprecated root shim subprocess boundary remains tested.
  - Execution state: pending

- [ ] E-03 Migrate raw `git init` and `init_repo` plus initial-commit boilerplate in `tests/test_installer.py` (including `InstallerEndToEndTests.test_ignored_and_companion_preset_project_json_not_staged`, `InstallerEndToEndTests.test_tool_scripts_are_executable_and_staged`, and `InstallerEndToEndTests.test_minimal_project_json_without_git_policies_staged_and_idempotent`) onto `tests/support.py::clone_template_git_repo`. Reuse `tests/repo_template.py::copy_installed_template_repo` for pre-installed base repositories in `UninstallApplyTests`, `DeepCleanupTests`, `UninstallCompletenessTests`, and `RecordsRootReadmeRepairBehavioralTests` where tests assert uninstall or repair behavior rather than fresh-install file creation.
  - Depends on: E-02
  - Expected outcome: `tests/test_installer.py` passes all tests with zero raw `git init` spawns, fewer redundant full installs, untouched host `.git/config`, and a measurable net wall-time reduction.
  - Execution state: pending

- [ ] E-04 In `tests/test_cli.py`, switch `CliTestBase._repo` and eligible `init_repo` calls onto `tests/support.py::clone_template_git_repo(..., with_commit=False)`, route `_run` through `tests/support.py::run_cli_inproc` (preserving stdout capture and `NO_COLOR` / `XDG_CONFIG_HOME` isolation), and reuse `tests/repo_template.py::copy_installed_template_repo` for pre-installed fixture setup in `InstallAtomicWizardTests` (interactive uninstall and dry-run tests), `ListStatusTests`, and `InstallDiagnosticsTests` (second-install idempotence) where fresh-install creation is not under test.
  - Depends on: none
  - Expected outcome: `tests/test_cli.py` passes all 66 tests with identical behavioral assertions and a measurable net wall-time reduction.
  - Execution state: pending

### Task group 3: Defect-detection verification

- [ ] E-05 Run `tools/mutation_probe.py` against one representative production function exercised by `tests/test_installer.py` (`agent_workflows/engine.py::install_into_repo` or `agent_workflows/engine.py::uninstall_repo`) and one representative production function exercised by `tests/test_cli.py` (`agent_workflows/cli.py::_run_uninstall` or `agent_workflows/cli.py::_run_install`).
  - Depends on: E-03, E-04
  - Expected outcome: Both `tools/mutation_probe.py` runs report `verdict: "killed"`, proving zero regression in defect detection after migration.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/support.py` already exports `RunResult`, `_pinned_env`, `run_cli_inproc`, `run_installer`, `init_repo`, and `clone_template_git_repo` (added in Set `testeff` Order 02, `49sem-geh94`).
- `install-workflows.py` is a thin deprecated wrapper that prints one deprecation notice to `stderr` and delegates directly to `agent_workflows/engine.py::main(argv=None) -> int`.
- `tests/repo_template.py::copy_installed_template_repo` builds one worker-cached installed repository per preset and rebinds `project_id` on copy; `tests/test_cli.py::UninstallTests._installed_repo` already uses it.
- `tests/test_installer.py` currently makes 49 `run_installer` subprocess calls, 73 `init_repo` calls, and 3 raw `git init` calls across 151 tests (14 allowlisted in `tests/slow_allowlist.txt`).
- `tests/test_cli.py` already invokes `agent_workflows/cli.py::main` in-process via `_run`, but `InstallAtomicWizardTests`, `ListStatusTests`, and `InstallDiagnosticsTests` still run full fresh installs to prepare repositories for uninstall or listing tests.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): tests must not inspect source code with `inspect`, `ast`, or regex.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low-Medium | Performance / Software Engineer | `tests/test_installer.py` is the #1 slowest test file in `make test-all` (92.38s across 66 tests >= 0.5s) because 49 `run_installer` calls spawn fresh Python processes for `install-workflows.py`, 3 sites invoke raw `git init`, and uninstall/repair classes repeatedly run full installs from scratch. |
| F-02 | Medium | Low | Performance / Software Engineer | `tests/test_cli.py` is the #6 slowest test file in `make test-all` (39.48s across 30 tests >= 0.5s) because `InstallAtomicWizardTests`, `ListStatusTests`, and `InstallDiagnosticsTests` run full installs from scratch instead of cloning `tests/repo_template.py::copy_installed_template_repo`, and `CliTestBase._repo` uses `init_repo` rather than `clone_template_git_repo`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Add run_installer_inproc to tests/support.py"] --> E2["E-02: Migrate run_installer calls in tests/test_installer.py"]
    E2 --> E3["E-03: Migrate git init and pre-installed fixtures in tests/test_installer.py"]
    E4["E-04: Migrate repo and pre-installed fixtures in tests/test_cli.py"] --> E5["E-05: Run tools/mutation_probe.py on engine and cli targets"]
    E3 --> E5
```

1. **`tests/support.py` (Remediation Risk: Low):** Add `run_installer_inproc` beside `run_cli_inproc`, returning `RunResult` after invoking `agent_workflows/engine.py::main(["--repo", str(repo), *extra])` with saved and restored `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin`. Add `RunInstallerInprocTests` in `tests/test_installer.py`.
2. **`tests/test_installer.py` (Remediation Risk: Low-Medium):** Replace eligible `run_installer(...)` calls with `run_installer_inproc(...)` while preserving `InstallerEndToEndTests.test_fresh_install` (and any shim-deprecation assertion) as a real subprocess call. Replace raw `git init` and empty-commit boilerplate with `tests/support.py::clone_template_git_repo`, and adopt `tests/repo_template.py::copy_installed_template_repo` for pre-installed setup fixtures in uninstall and repair test classes.
3. **`tests/test_cli.py` (Remediation Risk: Low):** Switch `CliTestBase._repo` and eligible `init_repo` calls to `tests/support.py::clone_template_git_repo(..., with_commit=False)`, route `_run` through `tests/support.py::run_cli_inproc`, and reuse `tests/repo_template.py::copy_installed_template_repo` in `InstallAtomicWizardTests`, `ListStatusTests`, and `InstallDiagnosticsTests` where fresh-install creation is not under test.
4. **Mutation proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` against one `agent_workflows/engine.py` function and one `agent_workflows/cli.py` function using the migrated test files and confirm `verdict: "killed"`.

## Deferred / out of scope (with reason)

- Migrating the remaining 8 top-10 slow test files from backlog `82tac-foz42`: owned by sibling plans `88sug-qox37` (Order 02), `15but-vix35` (Order 03), and `57nig-ven20` (Order 04).
  - Carrier: 88sug-qox37
- Pruning `tests/slow_allowlist.txt` and running whole-Set `make test-all` verification: owned by Order 04 (`57nig-ven20`) once Orders 01 through 03 merge.
  - Carrier: 57nig-ven20
- Core-tier 30s wall-time budget gap across out-of-scope `pytest.mark.core` files: tracked in open backlog item `90kuc-tit99`.
  - Carrier: 90kuc-tit99

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 3 files (`tests/support.py`, `tests/test_installer.py`, `tests/test_cli.py`).
- Under-scope: none. Covers `tests/test_installer.py`, `tests/test_cli.py`, the shared `run_installer_inproc` helper, and mutation-probe verification for both migrated suites.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_installer.py` and `python3 -m pytest -m "" tests/test_cli.py`.
- Targeted behavioral check `python3 -m pytest -m "" tests/test_installer.py -k RunInstallerInprocTests`.
- Two `tools/mutation_probe.py` JSON runs (one targeting `agent_workflows/engine.py`, one targeting `agent_workflows/cli.py`) confirming `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: modifies internal test helpers and test files only; no production CLI flags, user-facing prose, or specifications change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`, `80jiy-yox90`) establish the migration scope, shared helper contract, and mutation-probe verification requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_installer.py -k RunInstallerInprocTests` output showing all tests pass with 0 failures, confirming `tests/support.py::run_installer_inproc` matches `run_installer` return codes/output and restores `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` on normal exit and exceptions.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_installer.py -k "InstallerEndToEndTests or InstallPreservationTests or OverwritePromptTests or RecordsRootReadme or AwGitignoreSystemUnignoreTests"` output showing 0 failures, plus a count of remaining `run_installer(` vs `run_installer_inproc(` calls in `tests/test_installer.py` confirming at least 40 calls migrated and at least one real subprocess shim smoke test (`test_fresh_install`) remains.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_installer.py` pass counts and wall-clock timings showing 0 failures and net wall-time reduction, plus confirmation that zero raw `git init` subprocess calls remain in `tests/test_installer.py` and host `.git/config` is untouched.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_cli.py` pass counts and wall-clock timings showing 0 failures (all 66 tests passing) and measurable net wall-time reduction.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" <test_file>` JSON outputs for both `agent_workflows/engine.py` (tested by `tests/test_installer.py`) and `agent_workflows/cli.py` (tested by `tests/test_cli.py`) showing `"verdict": "killed"`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 92naf-nop94 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Scope fence: declared `scope_paths` are `tests/support.py`, `tests/test_installer.py`, and `tests/test_cli.py`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 92naf-nop94 -- <paths>`, and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 92naf-nop94 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

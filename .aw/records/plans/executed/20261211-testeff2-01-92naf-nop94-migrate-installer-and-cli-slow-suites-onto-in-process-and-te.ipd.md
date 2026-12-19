---
id: 92naf-nop94
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/92naf-nop94.jsonl; use `aw show 92naf-nop94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate installer and CLI slow suites onto in-process and template helpers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant Python subprocess startups and repeated fresh-install setups across the slowest installer and command-line interface (CLI) test suites (`tests/test_installer.py` at 92.38s and `tests/test_cli.py` at 39.48s in the `82tac-foz42` baseline) while preserving defect detection. This Implementation Plan Document (IPD) is Order 01 of Set `testeff2` (orchestrated by `91juq-daf71`) implementing work from graduated backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared in-process installer helper

- [x] E-01 Add `tests/support.py::run_installer_inproc(repo: Path, *extra: str, cwd: Path | str | None = None, env: dict[str, str] | None = None, env_overrides: dict[str, str] | None = None, input: str | None = None) -> RunResult` beside `tests/support.py::run_cli_inproc`. Call `agent_workflows/engine.py::main(["--repo", str(repo), *extra])` in-process while saving and restoring `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` in a `finally` block. Capture `stdout` and `stderr` via `io.StringIO`, feed `io.StringIO("" if input is None else input)` as `sys.stdin` (matching `subprocess.DEVNULL` when `input` is `None`), and catch `SystemExit` by mapping `None` to `0`, `int` to that integer, and any non-integer message to return code `1` while writing `f"{code}\n"` to captured `stderr`. Also add an opt-in `preserve_stdin: bool = False` keyword parameter to `tests/support.py::run_cli_inproc` (default `False` so existing callers keep `io.StringIO("")` isolation; when `True` and `input is None`, leave the caller's patched `sys.stdin` intact while still restoring `sys.stdin` in `finally`). Add a behavioral unit test class `tests/test_installer.py::RunInstallerInprocTests` verifying return codes, captured `stdout`/`stderr`, `SystemExit` integer and string handling, `input` forwarding, `run_cli_inproc(..., preserve_stdin=True)`, and unconditional process-state restoration after exceptions.
  - Depends on: none
  - Expected outcome: `tests/support.py::run_installer_inproc` returns a `tests/support.py::RunResult` matching `tests/support.py::run_installer` for non-shim invocations (including non-integer `SystemExit` stderr output), `tests/support.py::run_cli_inproc` supports `preserve_stdin=True` without changing default behavior, and both helpers restore process state unconditionally.
  - Execution state: performed

### Task group 2: Migrate `tests/test_installer.py` and `tests/test_cli.py`

- [x] E-02 Migrate eligible `tests/support.py::run_installer` calls in `tests/test_installer.py` (across `InstallerEndToEndTests`, `InstallPreservationTests`, `OverwritePromptTests`, `RecordsRootReadmeResolvableReferenceTests`, `RecordsRootReadmeRepairBehavioralTests`, and `AwGitignoreSystemUnignoreTests`; 48 call sites measured at authoring) onto `tests/support.py::run_installer_inproc`. Keep `tests/test_installer.py::InstallerEndToEndTests.test_fresh_install` calling `tests/support.py::run_installer` as a real subprocess so the deprecated `install-workflows.py` root script shim boundary remains verified.
  - Depends on: E-01
  - Expected outcome: All eligible non-shim `run_installer` calls in `tests/test_installer.py` execute in-process via `tests/support.py::run_installer_inproc` with identical behavioral assertions, while `tests/test_installer.py::InstallerEndToEndTests.test_fresh_install` retains the real subprocess shim boundary check.
  - Execution state: performed

- [x] E-03 Eliminate the raw `git init` and `git config` spawn loop in `tests/test_installer.py::InstallerEndToEndTests.test_ignored_and_companion_preset_project_json_not_staged` by replacing `git(sub_repo, "init", "-q")` and its two `git config` calls with `tests/support.py::clone_template_git_repo(..., with_commit=False)`. Preserve the post-install `git commit` idempotence steps in `tests/test_installer.py::InstallerEndToEndTests.test_tool_scripts_are_executable_and_staged` and `tests/test_installer.py::InstallerEndToEndTests.test_minimal_project_json_without_git_policies_staged_and_idempotent`. Reduce repeated full-install setup overhead in `DeepCleanupTests`, `UninstallApplyTests`, `UninstallCompletenessTests`, and `RecordsRootReadmeRepairBehavioralTests` by reusing `tests/repo_template.py::copy_installed_template_repo` where tests are compatible with an `aw install --preset private-target` committed tree, or a worker-cached `agent_workflows/engine.py::install_into_repo` (staged or committed) template helper in `tests/test_installer.py` where tests depend on exact `install_into_repo` staging, uncommitted state, or `plan.all_recoverable` semantics.
  - Depends on: E-02
  - Expected outcome: `tests/test_installer.py` passes all tests with zero raw `git init` spawns, fewer redundant full installs, untouched host `.git/config`, preserved staging and recoverability assertions, and a measurable net wall-time reduction.
  - Execution state: performed

- [x] E-04 In `tests/test_cli.py`, switch `CliTestBase._repo` and direct `init_repo` calls onto `tests/support.py::clone_template_git_repo(..., with_commit=False)`. Route `tests/test_cli.py::_run` through `tests/support.py::run_cli_inproc(argv, cwd=os.getcwd(), env=dict(os.environ), preserve_stdin=True)` so `os.chdir`, `NO_COLOR`/`XDG_CONFIG_HOME`, and mocked `sys.stdin` tests keep exact behavioral semantics. Lift `_installed_repo` onto `CliTestBase` using `tests/repo_template.py::copy_installed_template_repo(..., preset="private-target")` and reuse it for pre-installed fixture setup in `InstallDiagnosticsTests`, `ListStatusTests`, and `InstallAtomicWizardTests` where fresh-install creation is not under test (exact methods listed in `## Proposed changes` item 3).
  - Depends on: E-01
  - Expected outcome: `tests/test_cli.py` passes all collected tests (66 measured at authoring; re-derived at execution) with 0 failures, identical behavioral assertions, and a measurable net wall-time reduction.
  - Execution state: performed

### Task group 3: Defect-detection verification

- [x] E-05 Commit the completed `E-01` through `E-04` changes first via `aw commit 92naf-nop94 -- tests/support.py tests/test_installer.py tests/test_cli.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Then run `tools/mutation_probe.py` against one representative production function exercised by `tests/test_installer.py` (`agent_workflows/engine.py::install_into_repo` or `agent_workflows/engine.py::uninstall_repo`) and one representative production function exercised by `tests/test_cli.py` (`agent_workflows/cli.py::_run_uninstall` or `agent_workflows/cli.py::_run_install`), plus `python3 -m mypy agent_workflows`.
  - Depends on: E-03, E-04
  - Expected outcome: Both `tools/mutation_probe.py` runs probe the post-migration committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `verdict: "killed"` with `baseline_failing: 0`, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/support.py` already exports `RunResult`, `_pinned_env`, `run_cli_inproc`, `run_installer`, `init_repo`, and `clone_template_git_repo` (added in Set `testeff` Order 02, `49sem-geh94`). `tests/support.py::init_repo` already copies a process-cached `.git` template when `(path / ".git")` does not exist; `clone_template_git_repo` standardizes branch naming (`main`) and optional initial commits.
- `tests/support.py::run_cli_inproc` defaults to `cwd=REPO_ROOT`, strips `NO_COLOR`/`FORCE_COLOR` when `env is None`, and replaces `sys.stdin` with `io.StringIO("")` when `input is None`. Callers that patch `sys.stdin`/`sys.stdin.isatty`, `os.chdir`, or `NO_COLOR` need `cwd=os.getcwd()`, `env=dict(os.environ)`, and `preserve_stdin=True`.
- `install-workflows.py` is a thin deprecated wrapper that prints one deprecation notice to `stderr` and delegates directly to `agent_workflows/engine.py::main(argv=None) -> int`. `agent_workflows/engine.py::main` catches `KeyboardInterrupt` and `EOFError`, but lets `SystemExit` propagate (including string messages on error paths).
- `tests/repo_template.py::copy_installed_template_repo` builds one worker-cached `aw install --preset private-target -y --no-interactive` repository per preset (with committed `README.md`, `project.json`, `local.json`, and `install.json`) and rebinds `project_id` on copy; `tests/test_cli.py::UninstallTests._installed_repo` already uses it.
- `tests/test_installer.py` currently makes 48 `run_installer(...)` subprocess calls, 73 `init_repo` calls, and 1 raw `git init` loop (`test_ignored_and_companion_preset_project_json_not_staged`) across 151 tests (14 allowlisted in `tests/slow_allowlist.txt`). No test currently asserts the `install-workflows.py` stderr deprecation notice directly; `InstallerEndToEndTests.test_fresh_install` serves as the retained root-shim subprocess smoke test.
- `tests/test_cli.py` already invokes `agent_workflows/cli.py::main` in-process via `_run` across 66 tests (7 allowlisted in `tests/slow_allowlist.txt`), but `InstallAtomicWizardTests`, `ListStatusTests`, and `InstallDiagnosticsTests` still run full fresh installs to prepare repositories for uninstall, dry-run, idempotence, or listing tests.
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so migration edits must be committed before running the mutation probe.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): tests must not inspect source code with `inspect`, `ast`, or regex.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low-Medium | Performance / Software Engineer | `tests/test_installer.py` is the #1 slowest test file in `make test-all` (92.38s across 66 tests >= 0.5s) because 48 `run_installer` call sites spawn fresh Python processes for `install-workflows.py` (including looped calls in `InstallPreservationTests` and `OverwritePromptTests`), `test_ignored_and_companion_preset_project_json_not_staged` runs raw `git init`/`git config`, and uninstall/repair classes repeatedly run full installs from scratch. |
| F-02 | Medium | Low | Performance / Software Engineer | `tests/test_cli.py` is the #6 slowest test file in `make test-all` (39.48s across 30 tests >= 0.5s) because `InstallAtomicWizardTests`, `ListStatusTests`, and `InstallDiagnosticsTests` run full installs from scratch instead of reusing `tests/repo_template.py::copy_installed_template_repo`, and `_run` / `_repo` do not yet use the shared `tests/support.py` in-process and template helpers. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Add run_installer_inproc and preserve_stdin in tests/support.py"] --> E2["E-02: Migrate run_installer calls in tests/test_installer.py"]
    E1 --> E4["E-04: Migrate _run, _repo, and pre-installed fixtures in tests/test_cli.py"]
    E2 --> E3["E-03: Replace raw git init and cache pre-installed fixtures in tests/test_installer.py"]
    E3 --> E5["E-05: Commit changes and run tools/mutation_probe.py on engine and cli"]
    E4 --> E5
```

1. **`tests/support.py` and `tests/test_installer.py` (Remediation Risk: Low):** Add `tests/support.py::run_installer_inproc` beside `run_cli_inproc`, returning `RunResult` after invoking `agent_workflows/engine.py::main(["--repo", str(repo), *extra])` with saved and restored `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin`, and subprocess-matching `SystemExit` handling (including non-integer messages written to captured `stderr`). Add opt-in `preserve_stdin: bool = False` to `tests/support.py::run_cli_inproc`. Add `tests/test_installer.py::RunInstallerInprocTests`.
2. **`tests/test_installer.py` (Remediation Risk: Low-Medium):** Replace eligible `run_installer(...)` calls with `run_installer_inproc(...)` while preserving `InstallerEndToEndTests.test_fresh_install` as a real subprocess root-shim smoke test. Replace the raw `git init`/`git config` loop in `test_ignored_and_companion_preset_project_json_not_staged` with `tests/support.py::clone_template_git_repo(..., with_commit=False)`, keep post-install idempotence commits intact, and adopt cached pre-installed fixtures (`tests/repo_template.py::copy_installed_template_repo` or a worker-cached `install_into_repo` template where staging/recoverability state matters) in uninstall and repair test classes.
3. **`tests/test_cli.py` (Remediation Risk: Low):** Switch `CliTestBase._repo` and the three direct `init_repo` calls (`SetupTests.test_setup_skips_submodule`, `PlanNamesVerbTests._plans_repo`, and `AlphabeticalHelpTests`) to `tests/support.py::clone_template_git_repo(..., with_commit=False)`. Route `_run` through `tests/support.py::run_cli_inproc(argv, cwd=os.getcwd(), env=dict(os.environ), preserve_stdin=True)`. Lift `_installed_repo` from `UninstallTests` onto `CliTestBase` using `tests/repo_template.py::copy_installed_template_repo(..., preset="private-target")` and reuse it in `InstallDiagnosticsTests.test_no_change_reinstall_says_already_current`, `ListStatusTests.test_list_shows_states`, and the three pre-installed uninstall/dry-run tests in `InstallAtomicWizardTests` (`test_interactive_deep_cleanup_separate_records_prompt_keep_records`, `test_interactive_deep_cleanup_records_remove_fully_cleans_aw`, and `test_deep_cleanup_announcement_file_vs_dir_label`).
4. **Commit and mutation proof (Remediation Risk: Low):** Commit the `E-01` through `E-04` edits via `aw commit 92naf-nop94 -- tests/support.py tests/test_installer.py tests/test_cli.py`, then run `tools/mutation_probe.py` against one `agent_workflows/engine.py` function and one `agent_workflows/cli.py` function on that committed `HEAD`, confirming `verdict: "killed"`, `baseline_failing: 0`, and `python3 -m mypy agent_workflows` with 0 issues.

## Deferred / out of scope (with reason)

- Migrating the remaining 8 top-10 slow test files from backlog `82tac-foz42`: owned by sibling plans `88sug-qox37` (Order 02), `15but-vix35` (Order 03), and `57nig-ven20` (Order 04).
  - Carrier: 88sug-qox37
- Pruning `tests/slow_allowlist.txt` and running whole-Set `make test-all` verification: owned by Order 04 (`57nig-ven20`) once Orders 01 through 03 merge.
  - Carrier: 57nig-ven20
- Core-tier 30s wall-time budget gap across out-of-scope `pytest.mark.core` files: tracked in open backlog item `90kuc-tit99`.
  - Carrier: 90kuc-tit99

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 3 files (`tests/support.py`, `tests/test_installer.py`, `tests/test_cli.py`).
- Under-scope: none. Covers `tests/support.py::run_installer_inproc` and `run_cli_inproc(preserve_stdin=...)`, `tests/test_installer.py`, `tests/test_cli.py`, and post-commit `tools/mutation_probe.py` verification for both migrated suites.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_installer.py` and `python3 -m pytest -m "" tests/test_cli.py`.
- Targeted behavioral check `python3 -m pytest -m "" tests/test_installer.py -k RunInstallerInprocTests`.
- Two post-commit `tools/mutation_probe.py` JSON runs (one targeting `agent_workflows/engine.py`, one targeting `agent_workflows/cli.py`) confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m mypy agent_workflows` reporting 0 issues.

## Spec / documentation sync

N/A: modifies internal test helpers and test files only; no production CLI flags, user-facing prose, or specifications change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`49sem-geh94`, `80jiy-yox90`) establish the migration scope, shared helper contract, and mutation-probe verification requirement.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_installer.py -k RunInstallerInprocTests` output showing all tests pass with 0 failures, confirming `tests/support.py::run_installer_inproc` matches `run_installer` return codes and output (including non-integer `SystemExit` stderr capture), forwards `input`, supports `run_cli_inproc(..., preserve_stdin=True)`, and restores `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` on normal exit and exceptions.
  - Observed evidence:
    Command: `python3 -m pytest -m "" tests/test_installer.py -k RunInstallerInprocTests`
    Output:
    ```text
    .....                                                                    [100%]
    NOTE: 157 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 1.95s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest -m "" tests/test_installer.py -k "InstallerEndToEndTests or InstallPreservationTests or OverwritePromptTests or RecordsRootReadme or AwGitignoreSystemUnignoreTests"` output showing 0 failures, plus the re-derived count of remaining `run_installer(` vs `run_installer_inproc(` call sites in `tests/test_installer.py` confirming that only the retained root-shim subprocess smoke test (`InstallerEndToEndTests.test_fresh_install`) still calls `run_installer(` and all eligible installer calls execute in-process.
  - Observed evidence:
    Command: `python3 -m pytest -m "" tests/test_installer.py -k "InstallerEndToEndTests or InstallPreservationTests or OverwritePromptTests or RecordsRootReadme or AwGitignoreSystemUnignoreTests"`
    Output:
    ```text
    ...................................................                      [100%]
    NOTE: 111 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    51 passed in 8.60s
    ```
    AST call-site count in `tests/test_installer.py`:
    ```text
    run_installer call sites (1): lines [725]
    run_installer_inproc call sites (51): lines [755, 761, 772, 786, 796, 803, 808, 813, 816, 827, 833, 839, 846, 851, 935, 956, 992, 1024, 1047, 1057, 1067, 1075, 1085, 1104, 1115, 1135, 1142, 1161, 1173, 1318, 1340, 1565, 5813, 5831, 6048, 6067, 6093, 6109, 6124, 6211, 6258, 6714, 6721, 6727, 6738, 6743, 6751, 6767, 6768, 6805, 6834]
    ```
    Line 725 is `InstallerEndToEndTests.test_fresh_install` (the retained deprecated root-shim subprocess smoke test).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_installer.py` pass counts and wall-clock timings showing 0 failures, no lost tests (re-derived pass count equals or exceeds baseline due to `RunInstallerInprocTests`), and measurable net wall-time reduction, plus confirmation that zero raw `git init` spawns remain in `tests/test_installer.py` and host `.git/config` is untouched.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_installer.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    157 passed in 24.53s
    ```
    After (`python3 -m pytest -m "" tests/test_installer.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    162 passed in 18.98s
    ```
    Net wall-time reduction: 24.53s to 18.98s (-5.55s, -22.6%) with +5 new behavioral tests (`RunInstallerInprocTests`), 0 failures.
    Raw `git init` check in `tests/test_installer.py`:
    ```text
    raw git init call sites (0): lines []
    ```
    Local git config (`git config --local --list`) verified byte-identical before and after runs (`core.repositoryformatversion=0`, `core.filemode=true`, `core.bare=false`, `core.logallrefupdates=true`, `core.autocrlf=false`, `branch.main.*`, `diff.renames=true`, `commit.gpgsign=false`, `remote.origin.*`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_cli.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after migration (66 at authoring; re-derive at execution), and measurable net wall-time reduction.
  - Observed evidence:
    Before (`python3 -m pytest -m "" tests/test_cli.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        9.66s  tests/test_cli.py::ListStatusTests::test_status_shows_environment_readout
    66 passed in 13.41s
    ```
    After (`python3 -m pytest -m "" tests/test_cli.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    66 passed in 9.81s
    ```
    Net wall-time reduction: 13.41s to 9.81s (-3.60s, -26.8%), identical 66/66 pass count, 0 failures.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git rev-parse HEAD` for the post-migration commit plus actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" <test_file>` JSON outputs for both `agent_workflows/engine.py` (tested by `tests/test_installer.py`) and `agent_workflows/cli.py` (tested by `tests/test_cli.py`) showing `"head"` equal to that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`, plus `python3 -m mypy agent_workflows` reporting 0 issues.
  - Observed evidence:
    Post-migration commit (`git rev-parse HEAD`):
    ```text
    7f192b4e57e573a6691231814c22962495a1f7dc
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/engine.py::uninstall_repo --op return-none --format json -- -n auto -m "" tests/test_installer.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7f192b4e57e573a6691231814c22962495a1f7dc", "mutant_failing": 9, "newly_failing": ["tests.test_installer.InstallerEndToEndTests::test_native_agent_files_mirroring", "tests.test_installer.UninstallApplyTests::test_changed_out_collects_paths_and_sections_preserved", "tests.test_installer.UninstallApplyTests::test_every_consent_mode_disposes_of_a_drifted_file_correctly", "tests.test_installer.UninstallApplyTests::test_pre_manifest_fallback_removes_namespace", "tests.test_installer.UninstallApplyTests::test_uninstall_removes_framework_and_manifest_while_keeping_user_files", "tests.test_installer.UninstallCompletenessTests::test_deep_cleanup_records_keep_preserves_records_and_removes_other", "tests.test_installer.UninstallCompletenessTests::test_deep_cleanup_records_remove_leaves_no_aw_directory", "tests.test_installer.UninstallCompletenessTests::test_uninstall_removes_config_state_gitignore_and_setup_marker", "tests.test_installer.UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered"], "newly_failing_total": 9, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_installer.py"], "target": "agent_workflows/engine.py::uninstall_repo", "verdict": "killed", "wall_s": 131.54}
    ```
    Command: `python3 tools/mutation_probe.py agent_workflows/cli.py::_run_uninstall --op return-none --format json -- -n auto -m "" tests/test_cli.py`
    ```json
    {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7f192b4e57e573a6691231814c22962495a1f7dc", "mutant_failing": 11, "newly_failing": ["tests.test_cli.InstallAtomicWizardTests::test_deep_cleanup_announcement_file_vs_dir_label", "tests.test_cli.InstallAtomicWizardTests::test_interactive_deep_cleanup_records_remove_fully_cleans_aw", "tests.test_cli.InstallAtomicWizardTests::test_interactive_deep_cleanup_separate_records_prompt_keep_records", "tests.test_cli.InstallAtomicWizardTests::test_uninstall_partial_footprint_detected_and_removed", "tests.test_cli.UninstallTests::test_uninstall_deep_removes_scaffolding", "tests.test_cli.UninstallTests::test_uninstall_dry_run_changes_nothing", "tests.test_cli.UninstallTests::test_uninstall_force_removes_edited_shim", "tests.test_cli.UninstallTests::test_uninstall_not_installed_warns", "tests.test_cli.UninstallTests::test_uninstall_removes_config_entry", "tests.test_cli.UninstallTests::test_uninstall_removes_framework_keeps_user_content", "tests.test_cli.UninstallTests::test_uninstall_yes_removes_manifest_and_leaves_scaffolding"], "newly_failing_total": 11, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_cli.py"], "target": "agent_workflows/cli.py::_run_uninstall", "verdict": "killed", "wall_s": 90.87}
    ```
    Command: `python3 -m mypy agent_workflows`
    ```text
    Success: no issues found in 244 source files
    ```
  - Result: pass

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

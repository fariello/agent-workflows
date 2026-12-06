---
id: 90kur-tir39
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/90kur-tir39.jsonl; use `aw show 90kur-tir39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Handle missing local CI workflow in aw checkup instead of raw HTTP 404 on tests.yml

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`agent_workflows/checkup.py::read_ci_status` queries GitHub Actions for `tests.yml` without checking whether `.github/workflows/<workflow>` exists locally, producing a noisy raw HTTP 404 (`CI UNKNOWN`) on every newly installed repository that has not added `tests.yml`.

## Scope

Detect an absent local workflow file in `agent_workflows/checkup.py::read_ci_status` before invoking `gh`, return a clear actionable `reason` without asking GitHub for a guaranteed 404, add setup guidance in `.aw/system/workflows/setup-repo/setup-repo.md`, add behavioral tests, update the existing `tests/test_checkup.py` fixture so its `gh`-parsing tests keep reaching `gh`, and document the behavior in `README.md` and `CHANGELOG.md`.

## Goal

Stop `aw checkup` from recording a raw GitHub API HTTP 404 reason on every repository that lacks `.github/workflows/tests.yml`. `aw attention` and `aw doctor` display that saved reason, so they show the noise too. Guide operators during `/setup-repo` to either add a test workflow or configure `ci_checkup_workflow`.

The status stays `UNKNOWN`. Only the `reason` text changes, and `gh` is no longer called when the answer is already known to be a 404. `agent_workflows/runner_shared.py::decide_red_ci_gate` treats `UNKNOWN` as warn-only, so the red-CI run-start gate behaves exactly as before.

```mermaid
flowchart TD
    A["checkup.read_ci_status(repo_root)"] --> B["Resolve wf = workflow arg or config.ci_checkup_workflow(root)"]
    B --> C{"wf is a bare .yml/.yaml filename?"}
    C -->|No: numeric ID, display name, or contains a path separator| E
    C -->|Yes| G{".github/workflows/wf is a file in the working tree?"}
    G -->|Yes| E["Invoke gh run list --workflow wf --branch br"]
    G -->|No| D["Return CIRunResult(status=CiHealth.UNKNOWN, reason='no .github/workflows/wf; add a CI test workflow or set ci_checkup_workflow in .aw/config/project.json'). gh is not spawned."]
    E --> F["Return PASSING / FAILING / UNKNOWN from the gh result (unchanged)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Local workflow pre-check in checkup

- [x] E-01 In `agent_workflows/checkup.py::read_ci_status`, after `wf` and `br` are resolved and before the `gh` command is built, add a local pre-check. The pre-check applies only when `wf` is a bare workflow filename: it ends in `.yml` or `.yaml` (case-insensitive) and contains no `/` or `\`. When it applies and `(root / ".github" / "workflows" / wf).is_file()` is False, return `CIRunResult(status=CiHealth.UNKNOWN, reason=f"no .github/workflows/{wf}; add a CI test workflow or set ci_checkup_workflow in .aw/config/project.json")` without spawning `gh`. In every other case run `gh` exactly as today: the file exists, or `wf` is a numeric workflow ID, a display name, or a value containing a path separator (`gh run list --workflow` accepts all three). The check reads the working tree, not git history, and adds no git subprocess. Do not gate on whether `.github/workflows/` exists or whether `root` is a git repository: a fresh repository with no `.github/` at all is the most common case and must also get the actionable reason.
  - Depends on: none
  - Expected outcome: In a repository whose `.github/workflows/` holds only `secret-scan.yml`, and in one with no `.github/` directory, `read_ci_status` spawns no `gh` process and returns `status == "UNKNOWN"` with the reason text above instead of `gh exited 1: HTTP 404 ...`. When `.github/workflows/<wf>` exists, or `wf` is not a bare `.yml`/`.yaml` filename, the `gh` call and the result are unchanged.
  - Execution state: performed

- [x] E-04 Update the shared fixture `tests/test_checkup.py::_init_repo` so every repository it builds contains a committed `.github/workflows/tests.yml` (a one-line placeholder body is enough). Without this, E-01 short-circuits every `gh`-stub test in that file, because none of them creates `.github/workflows/`: `test_ci_shape_passing`, `test_ci_shape_failing_with_prior_pass`, `test_ci_shape_unknown_nonzero_exit`, `test_ci_shape_unknown_malformed_json`, `test_ci_shape_unknown_timeout`, `test_ci_shape_commit_not_in_local_history`, `test_ci_shape_widen_limit_when_no_pass_in_page_1`, `test_commits_since_first_parent`, and `test_record_written_to_primary_checkout_from_linked_worktree` would all stop reaching the stub. `test_ci_shape_unknown_no_gh` would also fail, because it asserts the `command not found` reason. In `test_custom_workflow_and_branch_reach_gh_argv`, also create and commit `.github/workflows/custom-ci.yml`. Do not weaken any existing assertion.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_checkup.py` passes with its original assertions, and the `gh`-stub tests still reach the stub (their argv and parsing assertions still hold).
  - Execution state: performed

### Task group 2: Setup-repo CI workflow configuration guidance

- [x] E-02 Extend section `### 5. CI baseline for the stack` in `.aw/system/workflows/setup-repo/setup-repo.md` with a short paragraph. It tells the setup pass to read `ci_checkup_workflow` from `.aw/config/project.json` (default `tests.yml`) and check whether `.github/workflows/<that file>` exists. If the file is absent, offer two choices and apply only the one the user approves. Choice one: scaffold a minimal, stack-appropriate `.github/workflows/tests.yml` under the existing step 5 rules. Choice two: when an existing workflow already runs the tests, set `ci_checkup_workflow` to that workflow's filename. Say that `aw checkup` reads this workflow, and that without it `aw checkup` reports CI as `UNKNOWN`. Classify the area as conformant when the file exists. Edit only the canonical body: the generated skill pointer `.agents/skills/setup-repo/SKILL.md` and the command shims reference this file by path and need no regeneration.
  - Depends on: E-01
  - Expected outcome: Step 5 of `.aw/system/workflows/setup-repo/setup-repo.md` contains the check, both choices, and the ask-before-change rule, in active voice, with no em or en dashes and no absolute paths.
  - Execution state: performed

- [x] E-05 Document the new behavior for users. In the ``### Periodic CI checkup (`aw checkup`)`` section of `README.md`, extend the `ci_checkup_workflow` bullet with one sentence: when the named `.yml`/`.yaml` file is absent from `.github/workflows/`, `aw checkup` reports CI as `UNKNOWN` with a reason naming the missing file, and does not call `gh`. Add one `- Fixed:` bullet under the `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` heading of `CHANGELOG.md` describing the same change. Use no em or en dashes; both files are user-facing.
  - Depends on: E-01
  - Expected outcome: `README.md` and `CHANGELOG.md` each describe the missing-workflow reason, with no em or en dashes.
  - Execution state: performed

### Task group 3: Behavioral tests

- [x] E-03 Add behavioral tests in `tests/test_checkup_missing_workflow.py`. Each test builds a real git repository in `tmp_path` and puts a logging `gh` stub first on `PATH` (built with `tests/support.py::make_fake_executable`, the same pattern as `tests/test_checkup.py::_create_gh_stub`; copy the helper rather than importing from another test module). Each test asserts on the stub's call log. Cases: (a) `.github/workflows/` holds only `secret-scan.yml`: `read_ci_status` returns `CiHealth.UNKNOWN`, the reason contains `no .github/workflows/tests.yml` and `ci_checkup_workflow`, and the stub log shows zero calls; (b) no `.github/` directory at all (tested for both default `tests.yml` and a `.yaml` or uppercase `.YML` bare filename such as `CI.YAML`): the same result and zero calls; (c) `.github/workflows/tests.yml` exists: the stub is called once or more with `--workflow tests.yml`; (d) `ci_checkup_workflow` in `.aw/config/project.json` names an existing `ci.yml`: the stub is called with `--workflow ci.yml`; (e) `ci_checkup_workflow` names an absent `ci.yml` while `tests.yml` exists: zero calls, and the reason names `ci.yml`; (f) non-bare `workflow=` values bypass the local pre-check and invoke the stub: test a numeric workflow ID (`"12345"`), a display name (`"CI Tests"`), and a path-separator value (`".github/workflows/tests.yml"` or `"../tests.yml"`); (g) through `checkup.perform_checkup` in case (a): the saved record's `ci.reason` holds the new reason and `checkup.format_checkup_line` renders `CI UNKNOWN (no .github/workflows/tests.yml; ...)` with no `HTTP 404` text.
  - Depends on: E-01
  - Expected outcome: All cases (a) through (g) pass, and `tests/test_checkup.py` and `tests/test_red_ci_stop.py` pass with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::ci_checkup_workflow` returns `"tests.yml"` when `ci_checkup_workflow` is unset in `.aw/config/project.json`.
- `agent_workflows/checkup.py::read_ci_status` calls `gh run list --workflow <wf> --branch <br> ...` unconditionally.
- `agent_workflows/checkup.py::CiHealth` defines three status values: `PASSING`, `FAILING`, `UNKNOWN`. Keeping `CiHealth.UNKNOWN` preserves all downstream consumers (`format_checkup_line`, `is_checkup_warning`, `red_ci_stop`, `run_checkup_cli`) without schema churn while eliminating the noisy raw HTTP 404 error.
- `agent_workflows/runner_shared.py::decide_red_ci_gate` treats a missing record or `UNKNOWN` CI status as warn-only ("proceeding because CI status is UNKNOWN"), so the new reason changes no gate decision.
- `tests/test_checkup.py::_init_repo` (lines 40-49) builds a git repository with no `.github/` directory, and ten tests drive the `gh` stub (`_create_gh_stub`, `gh_env`) through it. `test_ci_shape_unknown_no_gh` asserts the `command not found` reason. E-01 short-circuits all of these unless the fixture creates `.github/workflows/tests.yml`, so E-04 updates the fixture. Gating the short-circuit on `.github/workflows/` existing instead was rejected: a fresh repository with no `.github/` is the common case, and it would still get the raw 404.
- `tests/test_red_ci_stop.py` and `tests/test_clean_target_control_state.py` mock `run_start_checkup` / `perform_checkup`, so E-01 does not reach them.
- `.agents/skills/setup-repo/SKILL.md` is a pointer whose digest (`agent_workflows/host_adapters.py::compute_workflow_semantic_digest`) hashes manifest fields and the body PATH, not the body content, so editing `setup-repo.md` needs no shim regeneration.

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-01 | High | `agent_workflows/checkup.py::read_ci_status`, `.aw/system/workflows/setup-repo/setup-repo.md` | `aw install` creates `.github/workflows/secret-scan.yml` (not `tests.yml`), yet `aw checkup` queries GitHub Actions for `tests.yml` and surfaces `CI UNKNOWN (gh exited 1: HTTP 404: Not Found (.../actions/workflows/tests.yml))` in `aw attention` and `aw doctor`. |

## Proposed changes (ordered, validatable)

1. `agent_workflows/checkup.py::read_ci_status` (`E-01`): when `wf` is a bare `.yml`/`.yaml` filename (no `/` or `\`) and `.github/workflows/<wf>` is not a file in the working tree, return `CIRunResult(status=CiHealth.UNKNOWN, reason=f"no .github/workflows/{wf}; add a CI test workflow or set ci_checkup_workflow in .aw/config/project.json")` without calling `gh`. Every other case calls `gh` as today.
2. `tests/test_checkup.py` (`E-04`): `_init_repo` commits `.github/workflows/tests.yml`, and the custom-workflow test also commits `custom-ci.yml`, so existing `gh`-stub tests keep reaching the stub.
3. `.aw/system/workflows/setup-repo/setup-repo.md` (`E-02`): step 5 checks for `.github/workflows/<ci_checkup_workflow>` and offers to scaffold `tests.yml` or set `ci_checkup_workflow`.
4. `README.md`, `CHANGELOG.md` (`E-05`): document the missing-workflow reason.
5. `tests/test_checkup_missing_workflow.py` (`E-03`): behavioral cases (a) through (g), including `.yaml`/case-insensitive matching and non-bare bypasses (numeric ID, display name, path separator), each asserting on the `gh` stub's call log.

## Deferred / out of scope (with reason)

- Introducing a fourth `CiHealth` enum value (`NOT_CONFIGURED`) across all JSON schemas and red-CI gates is out of scope for this bug fix; keeping `CiHealth.UNKNOWN` with a clear actionable `reason` avoids breaking existing consumers.
  - Carrier-Declined: Schema change unnecessary for resolving the raw HTTP 404 UX bug; `CiHealth.UNKNOWN` with an actionable reason preserves backward compatibility across all checkup consumers.

## Scope check

- Over-scope: none. The touched files are `checkup.py`, the `test_checkup.py` fixture, the new test module, `setup-repo.md`, and one README sentence plus one CHANGELOG bullet.
- Under-scope: corrected at review. The original plan omitted the `tests/test_checkup.py` fixture update (E-04), without which ten existing tests regress, and the user-facing documentation (E-05). No other gap remains: the runtime checkup path, the saved record, the rendered line, and the `/setup-repo` onboarding step are all covered.

## Required tests / validation

- Run `python3 -m pytest -o addopts="" -q tests/test_checkup_missing_workflow.py tests/test_checkup.py tests/test_red_ci_stop.py` and paste the summary line.
- Run `make typecheck` and `aw sanitize --agent`.

## Spec / documentation sync

No spec describes `read_ci_status` or `ci_checkup_workflow` (searched `.aw/records/specs` for `read_ci_status` and `ci_checkup_workflow`; no live spec matches). Spec `76hik-sih74` Section 2.5f (`Red-CI gate`) references `checkup.run_start_checkup` and specifies that `UNKNOWN` CI status never refuses a run (`ALLOW-WITH-WARNING`), which this plan preserves unchanged by keeping `CiHealth.UNKNOWN`; no spec amendment is needed. `.aw/system/workflows/setup-repo/setup-repo.md` is updated in `E-02`; `README.md` and `CHANGELOG.md` are updated in `E-05`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff -- agent_workflows/checkup.py`. It must show the pre-check placed before the `gh` command is built, the bare-filename test (`.yml`/`.yaml` suffix, case-insensitive, no `/` or `\`), the `.is_file()` check, and the exact reason string from E-01. Paste the `python3 -m pytest -o addopts="" -v tests/test_checkup_missing_workflow.py` lines covering cases (a), (b) (including `.yaml`/uppercase `.YML`), (e), and (f) (numeric ID, display name, path separator), each `PASSED`; cases (a), (b), and (e) assert zero lines in the `gh` stub log, and case (f) asserts the stub was invoked. Fail if any case is not `PASSED` or the reason string differs.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/checkup.py b/agent_workflows/checkup.py
    index c1cbc391a..e3546180f 100644
    --- a/agent_workflows/checkup.py
    +++ b/agent_workflows/checkup.py
    @@ -210,6 +210,20 @@ def read_ci_status(
         wf = workflow or config.ci_checkup_workflow(root)
         br = branch or config.ci_checkup_branch(root)

    +    is_bare_workflow_file = (
    +        "/" not in wf
    +        and "\\" not in wf
    +        and wf.lower().endswith((".yml", ".yaml"))
    +    )
    +    if is_bare_workflow_file and not (root / ".github" / "workflows" / wf).is_file():
    +        return CIRunResult(
    +            status=CiHealth.UNKNOWN,
    +            reason=(
    +                f"no .github/workflows/{wf}; add a CI test workflow or set "
    +                "ci_checkup_workflow in .aw/config/project.json"
    +            ),
    +        )
    +
         cmd = [
             "gh",
             "run",
    ```
    ```text
    tests/test_checkup_missing_workflow.py::test_case_a_only_secret_scan_workflow_skips_gh PASSED [ 71%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[None-tests.yml] PASSED [ 42%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[CI.YAML-CI.YAML] PASSED [  7%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[TESTS.YML-TESTS.YML] PASSED [ 92%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[unit.yaml-unit.yaml] PASSED [ 21%]
    tests/test_checkup_missing_workflow.py::test_case_e_configured_absent_workflow_skips_gh_even_when_tests_yml_exists PASSED [ 50%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[12345] PASSED [ 78%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[CI Tests] PASSED [ 57%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[.github/workflows/tests.yml] PASSED [ 85%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[../tests.yml] PASSED [ 14%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[sub\\tests.yml] PASSED [ 64%]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `git diff -- .aw/system/workflows/setup-repo/setup-repo.md`. The added lines must sit inside `### 5. CI baseline for the stack` and name `ci_checkup_workflow`, `.github/workflows/`, both choices, and the ask-before-change rule. Paste `grep -nP '[\x{2013}\x{2014}]' .aw/system/workflows/setup-repo/setup-repo.md` output, or state that it printed nothing; any match on an added line fails.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/setup-repo/setup-repo.md b/.aw/system/workflows/setup-repo/setup-repo.md
    index 5b8ea6297..fa1ab9fdd 100644
    --- a/.aw/system/workflows/setup-repo/setup-repo.md
    +++ b/.aw/system/workflows/setup-repo/setup-repo.md
    @@ -189,6 +189,15 @@ the detected stack (e.g. Python: lint + pytest; Node: install + lint + test). Ke
     minimal and use repo-native commands; do not invent tests. Skip if CI already covers it
     or the repo is docs-only.

    +Read `ci_checkup_workflow` from `.aw/config/project.json` (default `tests.yml`) and check
    +whether `.github/workflows/<ci_checkup_workflow>` exists. `aw checkup` reads this workflow
    +to report CI status; without it, `aw checkup` reports CI as `UNKNOWN`. Classify this area
    +as conformant when the file exists. When the file is absent, ask before making any change
    +and offer two choices, applying only the choice the user approves: (1) scaffold a minimal,
    +stack-appropriate `.github/workflows/tests.yml` under the step 5 rules above, or (2) when
    +an existing workflow already runs the tests, set `ci_checkup_workflow` in
    +`.aw/config/project.json` to that workflow's filename.
    +
     ### 6. Pre-commit framework (multi-hook)

     Offer to install `pre-commit` (via the helper) and add a `.pre-commit-config.yaml` with
    ```
    `grep -nP '[\x{2013}\x{2014}]' .aw/system/workflows/setup-repo/setup-repo.md` printed nothing (exit code 1).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the `python3 -m pytest -o addopts="" -v tests/test_checkup_missing_workflow.py` output showing cases (a) through (g) (including `.yaml`/uppercase `.YML` in (b) and numeric ID, display name, and path-separator bypasses in (f)), each `PASSED`. Paste the summary line of `python3 -m pytest -o addopts="" -q tests/test_checkup_missing_workflow.py tests/test_checkup.py tests/test_red_ci_stop.py` with 0 failed and 0 errors. Paste `make typecheck` output with 0 errors and the `aw sanitize --agent` JSONL result record with `"exit": 0` and `"outcome"` not `"fail"` or `"error"`.
  - Observed evidence:
    ```text
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[CI.YAML-CI.YAML] PASSED [  7%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[../tests.yml] PASSED [ 14%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[unit.yaml-unit.yaml] PASSED [ 21%]
    tests/test_checkup_missing_workflow.py::test_case_g_perform_checkup_and_format_line_record_new_reason PASSED [ 28%]
    tests/test_checkup_missing_workflow.py::test_case_c_default_tests_yml_present_invokes_gh PASSED [ 35%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[None-tests.yml] PASSED [ 42%]
    tests/test_checkup_missing_workflow.py::test_case_e_configured_absent_workflow_skips_gh_even_when_tests_yml_exists PASSED [ 50%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[CI Tests] PASSED [ 57%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[sub\\tests.yml] PASSED [ 64%]
    tests/test_checkup_missing_workflow.py::test_case_a_only_secret_scan_workflow_skips_gh PASSED [ 71%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[12345] PASSED [ 78%]
    tests/test_checkup_missing_workflow.py::test_case_f_non_bare_workflow_values_bypass_precheck_and_invoke_gh[.github/workflows/tests.yml] PASSED [ 85%]
    tests/test_checkup_missing_workflow.py::test_case_b_no_github_dir_skips_gh[TESTS.YML-TESTS.YML] PASSED [ 92%]
    tests/test_checkup_missing_workflow.py::test_case_d_configured_existing_workflow_invokes_gh PASSED [100%]
    ============================== 14 passed in 1.07s ==============================

    python3 -m pytest -o addopts="" -q tests/test_checkup_missing_workflow.py tests/test_checkup.py tests/test_red_ci_stop.py
    49 passed in 10.53s

    make typecheck
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1143: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 235 source files

    aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11266,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git diff -- tests/test_checkup.py`. It must add `.github/workflows/tests.yml` to `_init_repo` and `custom-ci.yml` to `test_custom_workflow_and_branch_reach_gh_argv`, and must remove, skip, or loosen no existing test or `assert` line. Paste the summary line of `python3 -m pytest -o addopts="" -q tests/test_checkup.py` showing 0 failed, 0 errors, and 0 skipped.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_checkup.py b/tests/test_checkup.py
    index e2a25b7cb..287d5744f 100644
    --- a/tests/test_checkup.py
    +++ b/tests/test_checkup.py
    @@ -43,8 +43,11 @@ def _init_repo(path: Path) -> Path:
         _run_git(path, "config", "user.email", "test@example.com")
         _run_git(path, "config", "user.name", "Test User")
         (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    +    workflows_dir = path / ".github" / "workflows"
    +    workflows_dir.mkdir(parents=True, exist_ok=True)
    +    (workflows_dir / "tests.yml").write_text("name: tests\n", encoding="utf-8")
         (path / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    -    _run_git(path, "add", "README.md")
    +    _run_git(path, "add", "README.md", ".github/workflows/tests.yml")
         _run_git(path, "commit", "-qm", "Initial commit")
         return path

    @@ -806,6 +809,11 @@ def test_record_written_to_primary_checkout_from_linked_worktree(tmp_path, gh_en

     def test_custom_workflow_and_branch_reach_gh_argv(tmp_path, gh_env):
         repo = _init_repo(tmp_path / "repo")
    +    (repo / ".github" / "workflows" / "custom-ci.yml").write_text(
    +        "name: custom-ci\n", encoding="utf-8"
    +    )
    +    _run_git(repo, "add", ".github/workflows/custom-ci.yml")
    +    _run_git(repo, "commit", "-qm", "Add custom CI workflow")
         head_sha = _run_git(repo, "rev-parse", "HEAD")

         cfg_dir = repo / ".aw" / "config"
    ```
    ```text
    python3 -m pytest -o addopts="" -q tests/test_checkup.py
    18 passed in 2.24s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git diff -- README.md CHANGELOG.md`: one added sentence in the `ci_checkup_workflow` bullet under ``### Periodic CI checkup (`aw checkup`)`` in `README.md` and one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md`, both naming the missing-workflow reason. Paste `git diff -U0 -- README.md CHANGELOG.md | grep -nP '^\+.*[\x{2013}\x{2014}]'` output, or state that it printed nothing; any match fails.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 2c2552abf..113c0903b 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw checkup` (`checkup.read_ci_status`) now checks for a bare `.yml` or `.yaml` workflow file under `.github/workflows/` before invoking `gh`, returning CI `UNKNOWN` with an actionable reason naming the missing file instead of a raw GitHub API HTTP 404 when the file is absent.
     - Fixed: legacy review loading and `aw check meta` now parse only anchored `## Round <n>` headings outside fenced code blocks and preserve sparse round numbers instead of synthesizing intermediate rounds.
     - Fixed: `aw migrate metadata --apply` now detects the git repository that holds the integration lock and excludes its relative `runs/` directory via `info/exclude` when unignored, so companion record repositories without a `.gitignore` entry do not retain an untracked `records/runs/` directory.
     - Fixed: `artifact_meta.check_freshness` now skips `README.md` (via `layout.RECORD_SCAN_SKIP_NAMES`) in the `records_root` walk so repository and migrated `README.md` files are not indexed as id-less artifacts.
    diff --git a/README.md b/README.md
    index 613d45068..2802ba833 100644
    --- a/README.md
    +++ b/README.md
    @@ -271,7 +271,7 @@ aw checkup --agent   # machine-readable aw.agent/v1 result record
     The checkup runs automatically at run start when the branch advances past the configured commit interval. Configure checkup behavior in `.aw/config/project.json`:

     - `ci_checkup_interval_commits`: Interval in commits between periodic run-start checkups and the red-CI run-start gate threshold (default `100`, `0` disables).
    -- `ci_checkup_workflow`: Workflow file to inspect via `gh run list` (default `tests.yml`).
    +- `ci_checkup_workflow`: Workflow file to inspect via `gh run list` (default `tests.yml`). When the named `.yml` or `.yaml` file is absent from `.github/workflows/`, `aw checkup` reports CI as `UNKNOWN` with a reason naming the missing file, and does not call `gh`.
     - `ci_checkup_branch`: Target branch to inspect (default `main`).
     - `ci_red_exempt_sets`: List of plan Set IDs exempt from the red-CI run-start gate (default `[]`).
    ```
    `git diff -U0 -- README.md CHANGELOG.md | grep -nP '^\+.*[\x{2013}\x{2014}]'` printed nothing (exit code 1).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Five E-items and seven Scope-Paths, all serving one user-visible fix.

Execution order: E-01, then E-04 (so `tests/test_checkup.py` is green again before new work), then E-02, E-05, and E-03.

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `Scope-Paths` declares the seven expected files. Justify any out-of-scope edit with `--scope-reason` and acknowledge any unmodified declared path with `--scope-ack` at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual runner and command output into each `V-*` Observed evidence block; never claim a check passed without running it.
- Commits and push: execute inside an isolated worktree, commit path-scoped through `aw commit 90kur-tir39 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: every executed plan must complete the `aw ipd finalize 90kur-tir39` lifecycle transition (never hand-roll `git mv` to `.aw/records/plans/executed/`). When run by a runner (`aw oc run` / `aw agy run`), commit the code changes and updated checklist/evidence and leave `aw ipd finalize 90kur-tir39` to the runner; when executed standalone outside a runner, run `aw ipd finalize 90kur-tir39` after all `E-*` and `V-*` items are complete.

---
id: 71poz-kov41
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/71poz-kov41.jsonl; use `aw show 71poz-kov41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Lock in aw install --no-interactive never prompting on a terminal with regression tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `62tud-wof55` reported that `aw install --no-interactive --dry-run` on a terminal (TTY or pseudo-terminal, PTY) waited forever at `Keep current policy and proceed? [Y/n/review]` until stdin was redirected from `/dev/null`. Executed plan `57yuy-yub77` (commit `90132cb4f`, 2026-11-21) fixed this after this plan was written, so what remains is a regression lock. The existing tests cover the `--dry-run` spellings and the library function. They do not cover `--no-interactive` without `--dry-run`, and none runs `aw install` on a real PTY, the setting the bug was reported in.

## Scope

Add behavioral regression tests in `tests/test_install_no_interactive_tty.py` that run `aw install --no-interactive` (with and without `--dry-run`) on a simulated TTY and on a real PTY, and assert that it never prompts, finishes, and exits 0. Change `agent_workflows/install_wizard.py` or `agent_workflows/cli.py` only if one of those tests fails on unmodified HEAD. Add one CHANGELOG bullet for the user-visible fix.

## Goal

Prove, with tests that run `aw install` the way an operator does, that `--no-interactive` can never again wait for input on a terminal:

1. `aw install <repo> --no-interactive` and `aw install <repo> --no-interactive --dry-run`, run on an already-installed repository with stdin attached to a TTY, never call `input()`, never print `AW Policy Update Checkpoint`, exit 0, and leave the repository unchanged.
2. The same two commands, run as a child process whose stdin, stdout, and stderr are a real PTY, finish within a timeout and exit 0.

`--no-interactive` is documented in `aw install --help` as "Disable interactive prompting (declining confirmations and taking non-interactive defaults)." Declining confirmations means a non-dry-run install on an installed repository prints `aborted; nothing changed.` and exits 0 (observed at review), so "unchanged" is the expected result, not a defect.

The behavior is already correct on HEAD (see Step 0), so this plan adds no production change unless a test it adds fails.

```mermaid
flowchart TD
    A["aw install REPO --no-interactive [--dry-run]"] --> B["cli.py early-flag parse sets interactive_override = False"]
    B --> C["term.set_interactive_override(False)"]
    C --> D["install_wizard.collect_policy_interactive"]
    D --> E{"interactive is False, or get_interactive_override() is False, or AW_NONINTERACTIVE / CI set?"}
    E -->|"Yes (added by 57yuy-yub77, 90132cb4f)"| F["resolve_policy_noninteractive: no input() call"]
    E -->|No| G["AW Policy Update Checkpoint prompt"]
    F --> H["E-01: in-process TTY tests; E-02: real-PTY child-process tests"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Regression tests

- [x] E-01 Create `tests/test_install_no_interactive_tty.py` with `pytestmark = pytest.mark.core` (as in `tests/test_runner_shared.py`), so the bare routine gate runs it. Import `_isolate_env`, `_make_modern_aw_repo`, `_FakeTTYStdin`, `_fail_input`, `_snapshot_tree`, and `_git_status_porcelain` from `tests/test_install_dry_run_noninteractive.py`; importing helpers from a sibling test module is an existing convention (for example `tests/test_agy_runipd_cli.py`). In each test, call `_isolate_env(monkeypatch, tmp_path, clear_ci=True)` so `CI` and `AW_NONINTERACTIVE` cannot make the test pass on their own, set `sys.stdin` to `_FakeTTYStdin()`, and call `cli.main([...])` under `redirect_stdout` and `redirect_stderr` into one buffer. Cases, parametrized where noted: (a) for `extra` in `["--no-interactive"]` and `["--no-interactive", "--dry-run"]`, with `builtins.input` patched to `_fail_input`, `cli.main(["install", str(repo), *extra])` returns 0, the output does not contain `AW Policy Update Checkpoint`, `_snapshot_tree(repo / ".aw")` equals its value before the call, and `_git_status_porcelain(repo)` is empty; (b) a control with no flag: patch `builtins.input` to record each prompt and answer `y` to the first and `n` to every later one, call `cli.main(["install", str(repo)])`, and assert that the first recorded prompt contains `Keep current policy and proceed?`. Case (b) proves that the simulated TTY reaches the checkpoint, so case (a) is not vacuous.
  - Depends on: none
  - Expected outcome: Three test cases exist and pass on unmodified HEAD. The review ran cases (a) without `--dry-run` and (b) by hand at `005bd41ed` and observed exactly these outcomes: (a) returned 0 with no checkpoint, an unchanged `.aw/` tree, and a clean `git status`; (b) recorded `Keep current policy and proceed? [Y/n/review] ` as its first prompt.
  - Execution state: performed

- [x] E-02 In the same file, add a real-PTY test, parametrized over `extra` in `["--no-interactive"]` and `["--no-interactive", "--dry-run"]`. Skip it when `os.name == "nt"`. Build the repository with `_make_modern_aw_repo` and an isolated `HOME`, `AW_HOME`, `XDG_CONFIG_HOME`, and `XDG_DATA_HOME` under `tmp_path`, and copy `os.environ` into the child environment with `CI` and `AW_NONINTERACTIVE` removed and `AW_NO_REEXEC=1` set. Open a PTY with `pty.openpty()` and start `[sys.executable, "-m", "agent_workflows", "install", str(repo), *extra]` with `subprocess.Popen`, with stdin, stdout, and stderr all on the PTY's child end, `cwd` set to the repository root of the test checkout (`Path(__file__).resolve().parents[1]`), and `close_fds=True`. Close the child end in the parent, then drain the parent end with `select` until end of file or a 30-second deadline, as `tests/test_agent_turn_noninteractive_pty.py::AgentChildEnvNonInteractiveTests.test_offer_commit_under_real_pty_does_not_prompt_when_agent_child_env_set` does; the drain matters because macOS PTYs can lose output once the child end closes. If the deadline passes, kill the process and fail with the drained output. Assert that the process exited before the deadline with code 0, and that the output contains neither `Keep current policy and proceed?` nor `AW Policy Update Checkpoint`.
  - Depends on: E-01
  - Expected outcome: Two test cases exist and pass on unmodified HEAD. The review ran both commands by hand on a real PTY at `005bd41ed`: each exited 0 in 0.3 seconds without the checkpoint text. The same harness with no flag reached the checkpoint and was still waiting at a 40-second timeout, which shows the harness reproduces the reported hang.
  - Execution state: performed

### Task group 2: Conditional production fix and release note

- [x] E-03 Run `python3 -m pytest -o addopts="" -v tests/test_install_no_interactive_tty.py` on unmodified `agent_workflows/install_wizard.py` and `agent_workflows/cli.py`. If every case passes, change neither file, and acknowledge both at finalize with `--scope-ack agent_workflows/install_wizard.py --scope-ack agent_workflows/cli.py`. If a case fails, make the smallest change to `agent_workflows/install_wizard.py` or `agent_workflows/cli.py` that makes it pass without weakening the test, and re-run.
  - Depends on: E-01, E-02
  - Expected outcome: All five cases pass. `git diff --stat` for this plan lists a production file only if a case failed first, and that failing output is pasted in V-03.
  - Execution state: performed

- [x] E-04 Add one bullet to `CHANGELOG.md` under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, in the existing `- Fixed:` style and with no em or en dashes: `- Fixed: \`aw install --no-interactive\` (with or without \`--dry-run\`) no longer waits at the \`Keep current policy and proceed?\` prompt when run in a terminal.` First search `CHANGELOG.md` for `Keep current policy`; if an entry for this fix already exists, add nothing and record that in V-04.
  - Depends on: E-03
  - Expected outcome: Exactly one bullet describes the fix, and `git diff -- CHANGELOG.md` shows no other change.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The plan as first written targeted a change that had already landed. Measured at `005bd41ed` and re-verified at `c4af73ebc`:
  - `agent_workflows/install_wizard.py::collect_policy_interactive` already has the keyword-only `interactive: Optional[bool] = None` and `dry_run: bool = False` parameters. It computes `forced_noninteractive` from `interactive is False`, `agent_workflows/term.py::get_interactive_override() is False`, and `agent_workflows/term.py::is_forced_noninteractive()`, and any of them routes the call to `agent_workflows/install_wizard.py::resolve_policy_noninteractive`. `git log -L` attributes this to `90132cb4f` ("57yuy-yub77: preserve dry-run and non-interactive invariants in legacy aw install"), and the executed `57yuy-yub77` plan's E-01 names this plan as the sibling it stays compatible with.
  - `agent_workflows/cli.py` never needs to pass `interactive=` to `collect_policy_interactive`. The CLI's early-flag parser turns `--no-interactive` into `interactive_override = False` and sets it process-wide with `agent_workflows/term.py::set_interactive_override` (saving and restoring the prior override around `main`), which `collect_policy_interactive` reads. `ctx.interactive`, which the original E-02 named, does not exist in `agent_workflows/cli.py`.
- Probes at `005bd41ed`, run with `AW_NO_REEXEC=1`, `CI` and `AW_NONINTERACTIVE` unset, and an isolated `HOME`: on an installed repository with a simulated TTY stdin, `cli.main(["install", repo, "--no-interactive"])` returned 0 with no prompt, an unchanged `.aw/` tree, and a clean `git status`. Without the flag, the first prompt was `Keep current policy and proceed? [Y/n/review] `. On a real PTY, `--no-interactive` and `--no-interactive --dry-run` each exited 0 in 0.3 seconds. The PTY output of the first ended `aborted; nothing changed.`, and the second ended `[DRY RUN] No changes written to filesystem or Git state.`. With no flag, the PTY run was still waiting at the checkpoint after 40 seconds.
- Existing coverage in `tests/test_install_dry_run_noninteractive.py` (10 tests, all passing at review, none marked `core`): the CLI `--dry-run --no-interactive` cases on legacy repositories, an interactive-TTY `--dry-run` case, and the direct `collect_policy_interactive` matrix (lines 301-397, including `interactive=False` and `set_interactive_override(False)` on a TTY). It has no CLI case for `--no-interactive` without `--dry-run` and no real-PTY case. Because it is not `core`-marked, the bare routine gate skips it.
- The original Required tests glob `tests/test_install_wizard*.py` matches no file, and bare `python3 -m pytest <file>` hides per-test lines. Use `-o addopts=""` with explicit files.
- Tests must exercise observable behavior and never read production source code (`inspect`, `ast`, regex).

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-02 | High | `aw install --no-interactive` on a TTY or PTY | Observed during dogfooding before 2026-11-21: `aw install --no-interactive --dry-run` on a PTY waited indefinitely at `Keep current policy and proceed? [Y/n/review]` until stdin was redirected from `/dev/null`. Fixed on HEAD by `57yuy-yub77` (`90132cb4f`); this plan locks the fix in with tests. |

## Proposed changes (ordered, validatable)

1. `tests/test_install_no_interactive_tty.py` (`E-01`): in-process CLI tests on a simulated TTY, plus a control proving the TTY reaches the checkpoint.
2. `tests/test_install_no_interactive_tty.py` (`E-02`): real-PTY child-process tests with a timeout.
3. `agent_workflows/install_wizard.py`, `agent_workflows/cli.py` (`E-03`): no change unless a test from 1 or 2 fails on unmodified HEAD.
4. `CHANGELOG.md` (`E-04`): one `- Fixed:` bullet.

## Deferred / out of scope (with reason)

- Fixing the obsolete `Companion Delta` preview path in `agent_workflows/install_wizard.py::render_pre_write_plan` is owned by sibling plan `83wec-zaf58` (Order 02).
  - Carrier: 83wec-zaf58
- Aligning `.aw/config/project.json` preview parity and target staging in companion mode was tracked by backlog `78jay-rew16` (fixed on `main` in commit `2c0a0fe21`; plan `57kiy-mew14` retired `not-executed`).
  - Carrier: 78jay-rew16
  - Carrier-Evidence: .aw/records/backlog/done/20261117-awinstprojstg-01-78jay-rew16-install-project-json-preview-and-staging.backlog.md
- Marking the existing `tests/test_install_dry_run_noninteractive.py` as `core`. Those tests belong to executed plan `57yuy-yub77`, and changing the core tier's membership and time budget is a separate decision. E-01 and E-02 put the cases this bug needs into the core tier.
  - Carrier-Declined: the new core-marked module covers this bug's regression; tier changes for other plans' tests are outside it.

## Scope check

- Over-scope: none. One test module, one changelog line, and production edits only if a test fails.
- Under-scope: corrected at review. The original E-01 and E-02 added a parameter that already exists and passed a `ctx.interactive` value that does not exist. The original tests did not cover the non-dry-run spelling or a real PTY, and the user-visible fix had no release note (findings F1, F3, F5). Sibling `83wec-zaf58` and orchestrator `54vap-ran14` have already been updated to align with this regression-lock scope and precise test commands.

## Required tests / validation

- Run `python3 -m pytest -o addopts="" -v tests/test_install_no_interactive_tty.py` and paste the per-test lines.
- Run `python3 -m pytest -o addopts="" -q tests/test_install_dry_run_noninteractive.py tests/test_stdin_interactive.py` and paste the summary line.
- Run `aw sanitize --agent`. Run `make typecheck` only if a production file changed.

## Spec / documentation sync

No spec edit: `aw install --help` already documents `--no-interactive`, and the tests pin that documented behavior. User documentation: one CHANGELOG bullet (E-04), because the fix itself (`57yuy-yub77`) added none.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `python3 -m pytest -o addopts="" -v tests/test_install_no_interactive_tty.py` lines for both case (a) parameters and case (b), each `PASSED`. Paste the test source lines that call `_isolate_env(..., clear_ci=True)`, set `sys.stdin` to `_FakeTTYStdin()`, patch `builtins.input` to `_fail_input` in case (a), and assert the checkpoint prompt in case (b). Fail if a case is missing or not `PASSED`, or if `pytestmark = pytest.mark.core` is absent.
  - Observed evidence:
    ```text
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_never_prompts_on_simulated_tty[no-interactive-dry-run] PASSED [ 20%]
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_never_prompts_on_simulated_tty[no-interactive] PASSED [ 40%]
    tests/test_install_no_interactive_tty.py::test_install_without_flag_reaches_policy_checkpoint_on_simulated_tty PASSED [ 80%]
    ```
    Test source lines from `tests/test_install_no_interactive_tty.py`:
    ```python
    pytestmark = pytest.mark.core
    ...
    def test_install_no_interactive_never_prompts_on_simulated_tty(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: list[str]
    ) -> None:
        _isolate_env(monkeypatch, tmp_path, clear_ci=True)
        repo = _make_modern_aw_repo(tmp_path)
        aw_before = _snapshot_tree(repo / ".aw")

        monkeypatch.setattr(sys, "stdin", _FakeTTYStdin())
        monkeypatch.setattr(builtins, "input", _fail_input)
    ...
    def test_install_without_flag_reaches_policy_checkpoint_on_simulated_tty(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _isolate_env(monkeypatch, tmp_path, clear_ci=True)
        repo = _make_modern_aw_repo(tmp_path)
        ...
        monkeypatch.setattr(sys, "stdin", _FakeTTYStdin())
        monkeypatch.setattr(builtins, "input", _record_and_answer)
        ...
        assert prompts, f"Expected at least one prompt; output was:\n{buf.getvalue()}"
        assert "Keep current policy and proceed?" in prompts[0]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the same run's lines for both real-PTY parameters, each `PASSED` and not `SKIPPED`. Paste the test source lines that open the PTY with `pty.openpty()`, enforce the 30-second deadline, assert exit code 0, and assert that both checkpoint strings are absent. Fail if either case is skipped on Linux.
  - Observed evidence:
    ```text
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_finishes_under_real_pty[no-interactive-dry-run] PASSED [ 60%]
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_finishes_under_real_pty[no-interactive] PASSED [100%]
    ```
    Test source lines from `tests/test_install_no_interactive_tty.py`:
    ```python
        master_fd, slave_fd = pty.openpty()
        ...
            deadline = time.monotonic() + 30.0
            while time.monotonic() < deadline:
                remaining = max(0.0, deadline - time.monotonic())
                ready, _, _ = select.select([master_fd], [], [], min(0.1, remaining))
                ...
            remaining = max(0.0, deadline - time.monotonic())
            if proc.poll() is None:
                try:
                    proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    proc.kill()
                    proc.wait(timeout=5.0)
        ...
        assert proc.returncode == 0, output
        assert "Keep current policy and proceed?" not in output
        assert "AW Policy Update Checkpoint" not in output
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git diff --stat -- agent_workflows/install_wizard.py agent_workflows/cli.py`. If it is empty, paste the first passing run of `python3 -m pytest -o addopts="" -v tests/test_install_no_interactive_tty.py`. If it is not empty, paste the failing run before the change, the diff, the passing run after it, and `make typecheck` with 0 errors. Then paste the summary line of `python3 -m pytest -o addopts="" -q tests/test_install_dry_run_noninteractive.py tests/test_stdin_interactive.py` with 0 failed and 0 errors.
  - Observed evidence:
    `git diff --stat -- agent_workflows/install_wizard.py agent_workflows/cli.py` output: empty (0 lines; neither production file modified; both to be acknowledged with `--scope-ack` at finalize).
    First passing run of `python3 -m pytest -o addopts="" -v tests/test_install_no_interactive_tty.py`:
    ```text
    collected 5 items

    tests/test_install_no_interactive_tty.py::test_install_no_interactive_never_prompts_on_simulated_tty[no-interactive-dry-run] PASSED [ 20%]
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_never_prompts_on_simulated_tty[no-interactive] PASSED [ 40%]
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_finishes_under_real_pty[no-interactive-dry-run] PASSED [ 60%]
    tests/test_install_no_interactive_tty.py::test_install_without_flag_reaches_policy_checkpoint_on_simulated_tty PASSED [ 80%]
    tests/test_install_no_interactive_tty.py::test_install_no_interactive_finishes_under_real_pty[no-interactive] PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 1.10s ===============================
    ```
    Summary of `python3 -m pytest -o addopts="" -q tests/test_install_dry_run_noninteractive.py tests/test_stdin_interactive.py`:
    ```text
    ...............                                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 3.49s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git diff -- CHANGELOG.md` showing exactly one added `- Fixed:` line under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dash, or paste the existing entry found by the search. Paste the `aw sanitize --agent` JSONL result record with `"exit": 0` and `"outcome"` not `"fail"` or `"error"`.
  - Observed evidence:
    Search `grep -n "Keep current policy" CHANGELOG.md` before edit returned no matches (`NOT_FOUND`).
    `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 295a38343..73f620245 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw install --no-interactive` (with or without `--dry-run`) no longer waits at the `Keep current policy and proceed?` prompt when run in a terminal.
     - Fixed: `aw oc run` and `aw agy run` now refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector, and print the command to use instead, such as `aw oc review <set>`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.
     - Fixed: `aw checkup` (`checkup.read_ci_status`) now checks for a bare `.yml` or `.yaml` workflow file under `.github/workflows/` before invoking `gh`, returning CI `UNKNOWN` with an actionable reason naming the missing file instead of a raw GitHub API HTTP 404 when the file is absent.
     - Fixed: legacy review loading and `aw check meta` now parse only anchored `## Round <n>` headings outside fenced code blocks and preserve sparse round numbers instead of synthesizing intermediate rounds.
    ```
    `aw sanitize --agent` result record:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11288,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Four E-items: two groups of tests in one new module, a conditional fix, and one changelog line.

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `Scope-Paths` declares `tests/test_install_no_interactive_tty.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, `CHANGELOG.md`, and this plan file. Justify any out-of-scope edit with `--scope-reason` and acknowledge any unmodified declared path (expected: `--scope-ack agent_workflows/install_wizard.py --scope-ack agent_workflows/cli.py` when all five tests pass on unmodified HEAD) at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual runner and command output into each `V-*` Observed evidence block; never claim a check passed without running it.
- Commits and push: execute inside an isolated worktree, commit path-scoped through `aw commit 71poz-kov41 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: every executed plan must complete the `aw ipd finalize 71poz-kov41` lifecycle transition (never hand-roll `git mv` to `.aw/records/plans/executed/`). When run by a runner (`aw oc run` / `aw agy run`), commit the code changes and updated checklist/evidence and leave `aw ipd finalize 71poz-kov41` to the runner; when executed standalone outside a runner, run `aw ipd finalize 71poz-kov41` after all `E-*` and `V-*` items are complete.

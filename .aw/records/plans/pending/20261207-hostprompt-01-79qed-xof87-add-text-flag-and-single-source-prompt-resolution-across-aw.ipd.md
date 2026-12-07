---
id: 79qed-xof87
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/79qed-xof87.jsonl; use `aw show 79qed-xof87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add --text flag and single-source prompt resolution across aw host prompt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the `--text` flag gap from backlog item `26wog-yab82` and specification `76hik-sih74` Sections 1.3 and 2.1 (`aw <host> prompt (--text <text> | --file <path>)`) across all three shipped host prompt verbs (`aw oc prompt`, `aw agy prompt`, and `aw kiro prompt`), enforce single-source mutual exclusion in `agent_workflows/runner_shared.py`, and register `oc prompt` and `agy prompt` tab completion alongside `kiro prompt`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared single-source `--text` resolution

- [x] E-01 Extend `agent_workflows/runner_shared.py::resolve_adhoc_prompt_text` and `agent_workflows/runner_shared.py::validate_adhoc_prompt_options` to support `--text <text>` with single-source mutual exclusion.
  1. Add a backward-compatible keyword-only parameter `text_arg: str | None = None` to `resolve_adhoc_prompt_text(prompt_arg, file_arg, stdin_stream=None, *, text_arg=None)`.
  2. Count non-`None` sources across `(prompt_arg, text_arg, file_arg)`. If two or more sources are provided (positional prompt with `--text`, `--text` with `--file`, positional prompt with `--file`, `"-"` with `--text` or `--file`, or all three sources together), raise `DriverError` preserving the substring `"Conflicting"` and naming the conflicting prompt sources.
  3. When `text_arg is not None`, treat `text_arg` as verbatim literal inline text (including literal `"-"` without reading stdin, and without stripping UTF-8 Byte Order Mark (BOM) or prompt metadata comments, matching positional `prompt_arg`) and apply the existing empty or whitespace-only `DriverError` check (`""` and whitespace-only strings must fail with `"empty"` in the message).
  4. Update the missing-source `DriverError` text in `resolve_adhoc_prompt_text` to list `--text TEXT` alongside inline text, `--file PATH`, and stdin (`-`), preserving the substring `"No prompt provided"`. Update the conflict text in `validate_adhoc_prompt_options` for `--verify-only`/`--audit-only` to mention `--text` while preserving the substring `"cannot be combined with inline prompt"`.
  - Depends on: none
  - Expected outcome: `resolve_adhoc_prompt_text` resolves `--text` as verbatim literal inline text, enforces single-source mutual exclusion across all three input channels while preserving existing error substrings, and keeps all existing positional, `--file`, and stdin callers compatible.
  - Execution state: performed

### Task group 2: Host prompt parsers and tab completion

- [x] E-02 Register `--text` (`dest="text"`, `default=None`, `metavar="TEXT"`) on `build_prompt_parser()` and wire `args.text` in `main_prompt()` across `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`.
  1. In each host's `build_prompt_parser`, add `--text` with help text stating that it provides literal inline prompt text (mutually exclusive with the positional prompt argument and `-f`/`--file`).
  2. In each host's `main_prompt`, set `has_prompt_input = args.prompt is not None or args.file is not None or args.text is not None` before calling `runner_shared.validate_adhoc_prompt_options`.
  3. Pass `text_arg=args.text` to `runner_shared.resolve_adhoc_prompt_text(args.prompt, args.file, text_arg=args.text)`. In `agent_workflows/runners/kiro.py::main_prompt`, run prompt resolution ahead of `resolve_kiro` and `preflight_kiro_qualification` (matching `oc.py::main_prompt` and `agy.py::main_prompt`) so conflicting or missing prompt inputs fail fast with exit `2` before external binary or API-key qualification.
  - Depends on: E-01
  - Expected outcome: `aw oc prompt --text "..."`, `aw agy prompt --text "..."`, and `aw kiro prompt --text "..."` accept `--text`, refuse conflicting source combinations and `--verify-only` + `--text` with exit `2` before host qualification or run-state creation, and show `--text TEXT` in `--help`.
  - Execution state: performed

- [x] E-03 Register `("oc", "prompt")` and `("agy", "prompt")` in `simple_delegates` inside `agent_workflows/completion.py::_attach_delegated_subtrees` alongside `("kiro", "prompt")`, delegating to `agent_workflows.runners.oc.build_prompt_parser` and `agent_workflows.runners.agy.build_prompt_parser`.
  - Depends on: E-02
  - Expected outcome: `completion.complete_query(["aw", host, "prompt", "--"], 3)` includes `--text` and `--file` for `oc`, `agy`, `kiro`, and their host aliases (`opencode`, `antigravity`, `kiro-cli`).
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-04 Add behavioral tests for `--text` resolution, host CLI wiring, mutual exclusion, and tab completion in `tests/test_adhoc_prompt_runner.py` and `tests/test_runner_parity_capabilities.py` (observable behavior only; no source-reading or Abstract Syntax Tree (AST) assertions).
  1. In `tests/test_adhoc_prompt_runner.py`, test `resolve_adhoc_prompt_text` for verbatim `text_arg` (including preserving a leading `<!-- aw-prompt: ... -->` comment), literal `"-"` under `text_arg="-"` against a non-TTY `_FakeStream` asserting `stdin_stream.read_called is False`, empty (`""`) and whitespace-only `text_arg` refusal, missing-source TTY refusal mentioning `--text` and `"No prompt provided"`, all conflicting combinations (`prompt` + `--text`, `--text` + `--file`, `"-"` + `--text`, and all three sources together), and `validate_adhoc_prompt_options` `--verify-only` conflict text containing both `"cannot be combined with inline prompt"` and `"--text"`.
  2. In `tests/test_adhoc_prompt_runner.py`, test `cli.main([host, "prompt", "--repo", ..., ...])` across all three hosts (`oc`, `agy`, and `kiro`, mocking each host's turn launcher plus `kiro.resolve_kiro` and `kiro.preflight_kiro_qualification` for `kiro` happy-path runs) for: `--text "..."` delivery, conflicting `--text` + `--file` (exit `2`, `"Conflicting"` in stderr, no run directory created), conflicting `--text` + positional prompt (exit `2`, `"Conflicting"` in stderr, no run directory created), and `kiro` `--verify-only` + `--session s1` + `--text "inline"` (exit `2`, `"cannot be combined with inline prompt"` and `"--text"` in stderr, no run directory created). Also assert `completion.complete_query(["aw", host, "prompt", "--"], 3)` returns `--text` and `--file` for `("oc", "opencode", "agy", "antigravity", "kiro", "kiro-cli")`.
  3. In `tests/test_runner_parity_capabilities.py::TestSharedTurn2PromptAudit.test_invalid_audit_flag_combinations_fail_closed_exit_2`, add `--verify-only` + `--session s1` + `--text "inline"` for `agy` and `oc` (asserting exit `2`, `"cannot be combined with inline prompt"`, and `"--text"` in stderr).
  - Depends on: E-03
  - Expected outcome: Behavioral tests verify `--text`, single-source mutual exclusion, `--verify-only` refusal, and shell completion across all three hosts and their aliases.
  - Execution state: performed

- [x] E-05 Run static type checking, targeted prompt and completion tests, the bare core pytest suite, and leak scanning, then commit path-scoped via `aw commit 79qed-xof87 -- <changed paths>`.
  - Depends on: E-04
  - Expected outcome: `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runners/oc.py::build_prompt_parser`, `agent_workflows/runners/agy.py::build_prompt_parser`, and `agent_workflows/runners/kiro.py::build_prompt_parser` already implement `aw {oc,agy,kiro} prompt` with positional `prompt` and `-f`/`--file`, delegating input resolution to `agent_workflows/runner_shared.py::resolve_adhoc_prompt_text`.
- `agent_workflows/cli.py::_dispatch` forwards `oc`/`opencode prompt`, `agy`/`antigravity prompt`, and `kiro`/`kiro-cli prompt` argv verbatim to each host's `main_prompt`, so new parser options registered in `build_prompt_parser` work immediately through `aw <host> prompt` without modifying `agent_workflows/cli.py`.
- `agent_workflows/cli.py` already declares `--text` on `aw prompts run` (aliased as `aw prompt run`, implemented by `agent_workflows/prompt_run.py::run_prompt_command`), where `--text` never reads stdin (even for `"-"`), though `prompt_run.py` calls `strip_prompt_record_headers` whereas `runner_shared.py::resolve_adhoc_prompt_text` keeps inline text verbatim and strips UTF-8 BOM and prompt metadata headers only on `--file`.
- `agent_workflows/completion.py::_attach_delegated_subtrees` already delegates `("kiro", "prompt")` to `kiro.build_prompt_parser()` inside `simple_delegates`, while `("oc", "prompt")` and `("agy", "prompt")` lack entries.
- `tests/test_runner_parity_capabilities.py::TestSharedTurn2PromptAudit.test_invalid_audit_flag_combinations_fail_closed_exit_2` asserts the substring `"cannot be combined with inline prompt"` in stderr on `--verify-only` input conflicts (for `agy` and `oc`).
- `agent_workflows/runners/kiro.py::main_prompt` currently runs `resolve_kiro` and `preflight_kiro_qualification` before `resolve_adhoc_prompt_text`, whereas `oc.py::main_prompt` and `agy.py::main_prompt` validate prompt text before host profile or binary resolution.
- `agent_workflows/runner_shared.py` avoids adding new module-level first-party imports (currently importing `artifact_core`, `question_schema`, `runner_profiles`, and `render_stream`, and never importing any host runner).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runners/oc.py::build_prompt_parser`, `agent_workflows/runners/agy.py::build_prompt_parser`, `agent_workflows/runners/kiro.py::build_prompt_parser`, `agent_workflows/runners/kiro.py::main_prompt` | All three host prompt parsers accept positional `prompt` and `-f`/`--file`, but none declares `--text <text>` as required by specification `76hik-sih74` Sections 1.3 and 2.1; additionally, `kiro.py::main_prompt` runs binary and API-key qualification ahead of prompt-source validation. |
| F-02 | `agent_workflows/runner_shared.py::resolve_adhoc_prompt_text` and `agent_workflows/runner_shared.py::validate_adhoc_prompt_options` | The shared resolver accepts only `(prompt_arg, file_arg, stdin_stream)` and has no `text_arg` parameter or three-way single-source mutual-exclusion check. |
| F-03 | `agent_workflows/completion.py::_attach_delegated_subtrees` (`simple_delegates`) | Only `("kiro", "prompt")` delegates tab completion to `build_prompt_parser`; `("oc", "prompt")` and `("agy", "prompt")` are absent from `simple_delegates`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Extend `resolve_adhoc_prompt_text` and `validate_adhoc_prompt_options` in `agent_workflows/runner_shared.py` for `text_arg` with three-way single-source mutual exclusion and preserved error substrings.
2. `E-02`: Add `--text` to `build_prompt_parser` and wire `args.text` in `main_prompt` across `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py` (moving `resolve_adhoc_prompt_text` ahead of `resolve_kiro` and `preflight_kiro_qualification` in `kiro.py::main_prompt`).
3. `E-03`: Register `("oc", "prompt")` and `("agy", "prompt")` in `simple_delegates` inside `agent_workflows/completion.py::_attach_delegated_subtrees`.
4. `E-04`: Add behavioral tests in `tests/test_adhoc_prompt_runner.py` and `tests/test_runner_parity_capabilities.py`.
5. `E-05`: Run type checks, targeted and bare core pytest suites, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    A["Operator invokes aw oc|agy|kiro prompt"] --> B{"audit_only set?"}
    B -->|Yes| C{"prompt, --text, or --file supplied?"}
    C -->|Yes| ERR2["Refuse with DriverError (exit 2)"]
    C -->|No| AUD["Load packaged audit prompt"]
    AUD --> RUN["Dispatch to runner_shared.run_adhoc_prompt_turn"]
    B -->|No| D{"Count non-None in (prompt, --text, --file)"}
    D -->|"> 1"| ERR2
    D -->|1 via --text| TXT["Use verbatim --text value (including '-', never reads stdin)"]
    D -->|1 via --file| FIL["Read file and strip UTF-8 BOM / aw-prompt header"]
    D -->|1 via positional| POS{"Value is '-'?"}
    POS -->|Yes| STDIN["Read stdin stream"]
    POS -->|No| LIT["Use positional prompt text"]
    D -->|0| TTY{"stdin is TTY?"}
    TTY -->|Yes| ERR2
    TTY -->|No| STDIN
    TXT --> EMPTY{"Empty or whitespace-only?"}
    FIL --> EMPTY
    LIT --> EMPTY
    STDIN --> EMPTY
    EMPTY -->|Yes| ERR2
    EMPTY -->|No| RUN
```

## Deferred / out of scope (with reason)

- Changing the transport-success exit code and unverified contract on `aw {oc,agy,kiro} prompt`, and adapting `prompt_run` and `research_run` callers: owned by sibling child `23qup-qot76` (Set `hostprompt`, Order 02).
  - Carrier: 23qup-qot76
- Updating `command_surface.py` exit contracts, host prompt `--help` contract descriptions, `docs/cli-output-contract.md`, and specification `76hik-sih74` preamble alignment: owned by sibling child `32wub-tic83` (Set `hostprompt`, Order 03).
  - Carrier: 32wub-tic83
- Admitting `--type prompt` on `aw <host> run`: tracked separately in graduated backlog item `88wuz-zar83`.
  - Carrier: 88wuz-zar83

## Scope check

- Over-scope: none. Only the shared ad-hoc prompt input resolver, the three host prompt parsers, tab completion delegation, and two behavioral test modules are modified.
- Under-scope: none for the `--text` gap. Positional inline prompts, `-f`/`--file`, and stdin (`-` and piped) remain backward-compatible, while `--text <text>` is added across all three hosts with single-source mutual exclusion and shell completion.

## Required tests / validation

- `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_integration.py tests/test_kiro_runipd.py tests/test_completion.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

This child implements the `--text <text>` input option from specification `76hik-sih74` Sections 1.3 and 2.1 without editing the specification file, `README.md` (which mentions `prompt` without enumerating input flags), or `docs/cli-output-contract.md`. Sibling child `32wub-tic83` owns the `docs/cli-output-contract.md` and specification `76hik-sih74` preamble alignment after both `--text` (`79qed-xof87`) and the distinct transport exit code (`23qup-qot76`) land.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_adhoc_prompt_runner.py` exercising `runner_shared.resolve_adhoc_prompt_text` and `runner_shared.validate_adhoc_prompt_options` (`E-01`), proving: `text_arg` returns verbatim literal inline text (preserving leading `<!-- aw-prompt: ... -->` comments), `text_arg="-"` returns `"-"` with `stdin_stream.read_called is False`, empty (`""`) and whitespace-only `text_arg` raise `DriverError` matching `"empty"`, missing-source TTY refusal mentions `--text` and `"No prompt provided"`, every conflicting combination (`prompt`+`text_arg`, `text_arg`+`file_arg`, `"-"`+`text_arg`, and all three together) raises `DriverError` matching `"Conflicting"`, and `--verify-only` with `has_prompt_input=True` refuses with a message containing `"cannot be combined with inline prompt"` and mentioning `--text`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_adhoc_prompt_runner.py -k "TestResolveAdhocPromptText or test_host_prompt_text_flag_delivery_and_conflicts or test_help_forwarding_both_hosts"
    [gw5] [ 11%] PASSED tests/test_adhoc_prompt_runner.py::TestResolveAdhocPromptText::test_file_strips_bom_and_anchored_metadata_preserves_body_comments
    [gw4] [ 22%] PASSED tests/test_adhoc_prompt_runner.py::TestResolveAdhocPromptText::test_text_arg_verbatim_literal_dash_empty_and_conflicts
    [gw4] [ 33%] PASSED tests/test_adhoc_prompt_runner.py::TestResolveAdhocPromptText::test_inline_text
    [gw5] [ 44%] PASSED tests/test_adhoc_prompt_runner.py::TestResolveAdhocPromptText::test_refusals
    [gw3] [100%] PASSED tests/test_adhoc_prompt_runner.py::TestResolveAdhocPromptText::test_stdin_dash_and_piped
    ============================== 9 passed in 1.67s ===============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste CLI `--help` outputs of `python3 -m agent_workflows oc prompt --help`, `python3 -m agent_workflows agy prompt --help`, and `python3 -m agent_workflows kiro prompt --help` showing `--text TEXT`, plus pytest output from `tests/test_adhoc_prompt_runner.py` and `tests/test_runner_parity_capabilities.py` exercising `oc.main_prompt`, `agy.main_prompt`, and `kiro.main_prompt` (`E-02`) with `--text`, conflicting `--text` + `--file`, conflicting `--text` + positional, and `--verify-only` + `--text` (exit `2`, no run directory created).
  - Observed evidence:
    ```text
    $ python3 -m agent_workflows oc prompt --help
    usage: aw oc prompt [-h] [--text TEXT] [-f PATH] [--session SESSION_ID] [-c]
                        [--isolate-worktree] [--repo PATH] [--as PROFILE]
                        [--model MODEL] [--variant VARIANT] [--oc-agent AGENT]
                        [--opencode PATH] [--timeout DURATION]
                        [--stall-timeout SECONDS] [--add-dir DIR] [--audit]
                        [--verify-only] [--quiet | --raw] [-v]
                        [--title-style {short,medium,long,none}]
                        [prompt]
      --text TEXT           Literal inline prompt text (mutually exclusive with
                            the positional prompt argument and -f/--file).

    $ python3 -m agent_workflows agy prompt --help
    usage: aw agy prompt [-h] [--text TEXT] [-f PATH] [--session SESSION_ID] [-c]
                         [--isolate-worktree] [--repo PATH] [--as PROFILE]
                         [--model MODEL] [--effort EFFORT] [--agy PATH]
                         [--dangerously-skip-permissions]
                         [--no-dangerously-skip-permissions] [--timeout DURATION]
                         [--stall-timeout SECONDS] [--add-dir DIR] [--audit]
                         [--verify-only] [--quiet | --raw] [-v]
                         [--title-style {short,medium,long,none}]
                         [prompt]
      --text TEXT           Literal inline prompt text (mutually exclusive with
                            the positional prompt argument and -f/--file).

    $ python3 -m agent_workflows kiro prompt --help
    usage: aw kiro prompt [-h] [--text TEXT] [-f PATH] [--session SESSION_ID] [-c]
                          [--isolate-worktree] [--repo PATH] [--kiro PATH]
                          [--model MODEL] [--effort EFFORT] [--kiro-agent AGENT]
                          [--mode MODE] [--sandbox] [--timeout DURATION]
                          [--stall-timeout SECONDS] [--add-dir DIR] [--audit]
                          [--verify-only] [--quiet | --raw] [-v]
                          [--title-style {short,medium,long,none}]
                          [prompt]
      --text TEXT           Literal inline prompt text (mutually exclusive with
                            the positional prompt argument and -f/--file).

    $ python3 -m pytest -vv tests/test_adhoc_prompt_runner.py -k "test_host_prompt_text_flag_delivery_and_conflicts or test_help_forwarding_both_hosts"
    [gw0] [ 55%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_help_forwarding_both_hosts
    [gw2] [ 66%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_text_flag_delivery_and_conflicts[oc]
    [gw1] [ 77%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_text_flag_delivery_and_conflicts[kiro]
    [gw3] [ 88%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_text_flag_delivery_and_conflicts[agy]

    $ python3 -m pytest -vv tests/test_runner_parity_capabilities.py -k "test_invalid_audit_flag_combinations_fail_closed_exit_2"
    [gw4] [ 50%] PASSED tests/test_runner_parity_capabilities.py::TestSharedTurn2PromptAudit::test_invalid_audit_flag_combinations_fail_closed_exit_2[agy]
    [gw5] [100%] PASSED tests/test_runner_parity_capabilities.py::TestSharedTurn2PromptAudit::test_invalid_audit_flag_combinations_fail_closed_exit_2[oc]
    ============================== 2 passed in 1.62s ===============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_adhoc_prompt_runner.py` and `tests/test_completion.py` exercising `completion.complete_query(["aw", host, "prompt", "--"], 3)` (`E-03`) for `host` in `("oc", "opencode", "agy", "antigravity", "kiro", "kiro-cli")`, confirming `--text` and `--file` appear in the completion candidates for all three hosts and their aliases.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_adhoc_prompt_runner.py -k "test_host_prompt_tab_completion_includes_text_and_file"
    [gw0] [ 16%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[oc]
    [gw3] [ 33%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[antigravity]
    [gw5] [ 50%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[opencode]
    [gw1] [ 66%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[agy]
    [gw2] [ 83%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[kiro]
    [gw4] [100%] PASSED tests/test_adhoc_prompt_runner.py::TestHostDriversAndCliParity::test_host_prompt_tab_completion_includes_text_and_file[kiro-cli]
    ============================== 6 passed in 1.84s ===============================

    $ python3 -m pytest tests/test_completion.py
    45 passed in 2.75s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_integration.py tests/test_kiro_runipd.py tests/test_completion.py` pass summary showing 0 failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_integration.py tests/test_kiro_runipd.py tests/test_completion.py
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    148 passed in 8.26s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 79qed-xof87` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py
    Success: no issues found in 5 source files

    $ aw suite  # runs bare core python3 -m pytest
    NOTE: 9411 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3919 passed, 1 skipped, 11 warnings in 81.25s (0:01:21)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11476,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 79qed-xof87 -m "Add --text flag, single-source prompt resolution, and tab completion across aw host prompt (79qed-xof87)" -- agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py
    aw commit: committed 7 path(s): fb952d505a40731a71c5be51b111576928b5a706

    $ git status --short  # clean after code commit (only this IPD file updated for V-01..V-05 evidence)
    (clean working tree after code commit fb952d505a40731a71c5be51b111576928b5a706)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/79qed-xof87.jsonl`): only the declared work files plus this plan file; justify any required edit outside `- Scope-Paths:` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 79qed-xof87 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 79qed-xof87 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).

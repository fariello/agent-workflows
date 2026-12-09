---
id: 60yoc-niw80
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/60yoc-niw80.jsonl; use `aw show 60yoc-niw80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop status_set._retry_command from duplicating target --status on flag-spelling refusals

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the duplicate status token emitted by `agent_workflows/status_set.py::_retry_command` when a machine-mode (`--agent` or `--json`) refusal occurs on a flag-spelling `aw specs set`, `aw spec set`, or `aw backlog set` invocation (for example `aw specs set sp0010 --status to-review --message m --json`). This Implementation Plan Document (IPD) implements graduated backlog item `79dow-qek56` by removing `("status", "--status", True)` from `_RETRY_FLAG_ALLOWLIST` so `_retry_command` emits one runnable positional spelling (`<status> <selector>` without `--status`), documenting the rule beside `_RETRY_FLAG_ALLOWLIST` and in `_retry_command`, and adding behavioral regression tests in `tests/test_status_set.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove duplicate target --status from _RETRY_FLAG_ALLOWLIST

- [x] E-01 In `agent_workflows/status_set.py`, remove `("status", "--status", True)` from `_RETRY_FLAG_ALLOWLIST`. Add a brief comment above `_RETRY_FLAG_ALLOWLIST` explaining why target `--status` (`args.status`) is excluded while selector `--status`/`-s` (`args.sel_status`) continues to be emitted by `selectors.selector_cli_args(args, dest_prefix="sel_")`. Update the `_retry_command` docstring to state that target `--status` is omitted because `specs.run_set` and `backlog.run_set` already prepend the target status into `raw_args`.
  - Depends on: none
  - Expected outcome: Flag-spelling `aw specs set`, `aw spec set`, and `aw backlog set` refusals emit positional retry commands (`aw specs set to-review sp0010 --message m --yes`, `aw spec set to-review sp0010 --message m --yes`, `aw backlog set done bk0010 --message m --yes`) with no duplicate `--status` flag. Hand-built `argparse.Namespace` refusals emit `aw set <status> <selector> ... --yes` with no `--status` flag. Untyped `aw set` refusals with selector filter `-s`/`--status` continue to emit `--status <filter>` via `selectors.selector_cli_args`. Both `python3 -m ruff check --select F agent_workflows/status_set.py` and `python3 -m mypy agent_workflows/status_set.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests in tests/test_status_set.py

- [x] E-02 In `tests/test_status_set.py` (`SetterRefusalRetryCommandTests`), add behavioral regression tests that drive `cli.main`, `specs.run_set`, and `backlog.run_set`, parse `next_actions[0]["command"]` (for `--json`) and `next` (for `--agent`), split with `shlex.split`, and re-execute the emitted command through `cli.main` (with `--dir` re-supplied), asserting observable exit codes, file locations, front-matter status, and metadata history without inspecting source code. Cover five scenarios: (a) flag-spelling `aw specs set sp0010 --status to-review --message m --json` and singular alias `aw spec set sp0010 --status to-review --message m --json` omitting `--status` and re-executing with exit `0`; (b) flag-spelling `aw backlog set bk0010 --status done --message m --json` omitting `--status` and re-executing with exit `0`; (c) `--agent` mode for both `aw specs set` and `aw backlog set` flag spellings emitting valid `aw.agent/v1` records whose `next` command omits `--status` and re-executes with exit `0`; (d) no cross-artifact mutation when an unrelated spec is already in `to-review` or an unrelated backlog item is already in `done` (the unrelated artifact's metadata history length does not grow when re-executing the emitted command); and (e) hand-built `argparse.Namespace` calls to `specs.run_set` and `backlog.run_set` with `status=...` emitting `aw set <status> <selector> ... --yes` with no `--status` flag and re-executing with exit `0`.
  - Depends on: E-01
  - Expected outcome: Every new and existing test in `tests/test_status_set.py` (including `test_set_refused_bulk_write_retry_command_keeps_selector_flags` for selector `-s`/`--status`) passes via `python3 -m pytest tests/test_status_set.py`, asserting only on observable CLI output, exit codes, file state, and metadata history (zero source-inspection or code-pinning assertions). `python3 -m ruff check --select F tests/test_status_set.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run static checks (`python3 -m ruff check --select F agent_workflows/status_set.py tests/test_status_set.py` and `python3 -m mypy agent_workflows/status_set.py`), targeted pytest suites (`python3 -m pytest tests/test_status_set.py tests/test_specs_set_adapter.py tests/test_backlog_set_adapter.py tests/test_specs_from_backlog.py tests/test_specs_status_dirs.py`), bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/status_set.py::run_set_command` is the shared status-transition engine for `aw set`, `aw ipd set`, `aw prompts set`, `aw approve`, `aw specs set` / `aw spec set` (via `agent_workflows/specs.py::run_set`), and `aw backlog set` (via `agent_workflows/backlog.py::run_set`).
- `agent_workflows/specs.py::run_set` and `agent_workflows/backlog.py::run_set` are thin adapters (Set `setdisp` Orders 04 and 05, plans `23rag-kut30` and `92viv-cov53`). When `args.status` is not `None`, both adapters normalize the Command-Line Interface (CLI) flag spelling into positional form by constructing `cmd_args = [status] + selectors` and passing `cmd_args` as `raw_args` to `status_set.run_set_command`, leaving `args.status` populated on `args`.
- No other parser that reaches `status_set.run_set_command` declares `dest="status"`. `p_set` and `p_approve` in `agent_workflows/cli.py::_build_parser_impl` register selector flags via `selectors.add_selector_args(..., dest_prefix="sel_", allow_set_alias=False)`, so their selector filter `-s`/`--status` writes to `args.sel_status`, which `_retry_command` emits separately via `selectors.selector_cli_args(args, dest_prefix="sel_")`. `p_ipd_set` and `p_prompts_set` declare no `--status` flag.
- `status_set.py` reads `args.status` in only one location: `_RETRY_FLAG_ALLOWLIST` inside `_retry_command`. Every caller of `run_set_command` and every call site of `_retry_command` already supplies the target status inside `raw_args`.
- Bare `python3 -m pytest` is the required full test invocation (do not pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must verify observable behavior and outcomes and must not inspect source text with `inspect`, `ast`, regex, or line counts.
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_retry_command` duplicates the target status as both positional `raw_args[0]` and `--status <status>` on flag-spelling `aw specs set`, `aw spec set`, and `aw backlog set` refusals. | `agent_workflows/status_set.py::_RETRY_FLAG_ALLOWLIST`, `agent_workflows/status_set.py::_retry_command`, `agent_workflows/specs.py::run_set`, `agent_workflows/backlog.py::run_set` | Reproduced directly at HEAD: `aw specs set sp0010 --status to-review --message m --json` emits `aw specs set to-review sp0010 --message m --status to-review --yes`; `aw spec set sp0010 --status to-review --message m --json` emits `aw spec set to-review sp0010 --message m --status to-review --yes`; `aw backlog set bk0010 --status done --message m --json` emits `aw backlog set done bk0010 --message m --status done --yes`. Re-executing each emitted command exits `2` with `No specs artifact matched 'to-review'.` or `No backlog artifact matched 'done'.` because the adapter prepends `--status` again and treats the positional status token as a selector. | Machine callers that re-execute `next_actions[0]["command"]` or `next` fail with exit `2`. |
| When an unrelated artifact already has the target status, re-executing the duplicated retry command silently mutates that unrelated artifact. | `agent_workflows/status_set.py::match_selector`, `agent_workflows/status_set.py::_retry_command` | Reproduced directly at HEAD on a temporary fixture containing draft `sp0010` and `to-review` `sp0011`: re-executing `aw specs set to-review sp0010 --message m --status to-review --yes` exits `0` and writes an `updated` event onto `sp0011` because `match_selector("to-review", ...)` matches artifacts by exact status token. | Worse than an exit-2 failure: on any repository that already contains a `to-review` spec or a `done` backlog item, re-executing the retry command writes spurious updates onto every unrelated artifact in that status. |
| Hand-built `argparse.Namespace` calls to `specs.run_set` or `backlog.run_set` also fail if `--status` is emitted on the `aw set` fallback verb. | `agent_workflows/status_set.py::_retry_command`, `agent_workflows/cli.py::_build_parser_impl` (`p_set`) | Reproduced directly at HEAD: `specs.run_set(argparse.Namespace(path="sp0010", status="to-review", message="m", json=True, dir=...))` falls back to `verb = "aw set"` (Rule 2) and emits `aw set to-review sp0010 --message m --actor 'aw specs' --status to-review --yes`. On `aw set`, `--status` is a selector filter (`dest="sel_status"`), not a target status flag, so emitting `--status to-review` filters out a `draft` spec. | Removing `("status", "--status", True)` from `_RETRY_FLAG_ALLOWLIST` fixes both CLI flag-spelling calls and hand-built `Namespace` fallback calls uniformly; preserving `--status` while stripping `raw_args[0]` would break the `aw set` fallback. |
| Selector-filter `-s`/`--status` on `aw set` uses `args.sel_status`, not `args.status`. | `agent_workflows/cli.py::_build_parser_impl` (`p_set`), `agent_workflows/status_set.py::_retry_command`, `tests/test_status_set.py::test_set_refused_bulk_write_retry_command_keeps_selector_flags` | `p_set` registers selector flags with `dest_prefix="sel_"`; `_retry_command` emits them through `selectors.selector_cli_args(args, dest_prefix="sel_")`, independent of `_RETRY_FLAG_ALLOWLIST`. | Removing `("status", "--status", True)` from `_RETRY_FLAG_ALLOWLIST` has zero effect on selector-filter `-s`/`--status` retries on `aw set`. |

## Proposed changes (ordered, validatable)

### 1. Remove target `--status` from `_RETRY_FLAG_ALLOWLIST` in `agent_workflows/status_set.py` (`E-01`)

1. Remove the entry `("status", "--status", True),` from `_RETRY_FLAG_ALLOWLIST` in `agent_workflows/status_set.py`.
2. Add a concise comment above `_RETRY_FLAG_ALLOWLIST` noting that target `--status` (`args.status`, used by flag-spelling `aw specs set` and `aw backlog set`) is deliberately excluded because `specs.run_set` and `backlog.run_set` already prepend the target status to `raw_args`, whereas `aw set`'s selector filter `-s`/`--status` (`args.sel_status`) is emitted separately by `selectors.selector_cli_args(args, dest_prefix="sel_")`.
3. Update the `_retry_command` docstring's `Echo-safe flag allow-list` note to state that target `--status` is excluded for the same reason so retry commands always emit one runnable positional `<status> <selector>` spelling.
4. Leave `agent_workflows/specs.py::run_set` and `agent_workflows/backlog.py::run_set` unchanged so neither adapter mutates caller-owned `argparse.Namespace` objects.

```mermaid
flowchart TD
    A["Caller invokes status transition without --yes in --json or --agent mode"] --> B{"Entry point"}
    B -->|aw specs set or aw spec set with --status| C["specs.run_set prepends status to raw_args and leaves args.status set"]
    B -->|aw backlog set with --status| D["backlog.run_set prepends status to raw_args and leaves args.status set"]
    B -->|aw set with -s or --status selector filter| E["p_set stores filter in args.sel_status; raw_args already starts with target status"]
    B -->|Positional aw ipd/specs/backlog/set| F["raw_args already starts with target status; args.status is None or absent"]
    C --> G["status_set.run_set_command calls _retry_command"]
    D --> G
    E --> G
    F --> G
    G --> H["Emit verb + raw_args + _RETRY_FLAG_ALLOWLIST without target status"]
    H --> I["Append selector_cli_args with dest_prefix sel_ and extra tokens such as --yes"]
    I --> J{"Re-execute emitted command"}
    J -->|Specs or backlog flag spelling| K["Runs positional aw specs/spec/backlog set <status> <selector> ... --yes; exits 0"]
    J -->|Hand-built Namespace fallback| L["Runs positional aw set <status> <selector> ... --yes; exits 0"]
    J -->|aw set with selector filter| M["Runs aw set <status> <selector> --status <filter> --yes; exits 0"]
```

### 2. Add behavioral regression tests in `tests/test_status_set.py` (`E-02`)

Extend `SetterRefusalRetryCommandTests` in `tests/test_status_set.py` with focused behavioral test methods (using `RecordBuilder`, `cli.main`, `specs.run_set`, `backlog.run_set`, `shlex.split`, `assert_field`, and `artifact_meta.history`):

1. **Flag-spelling `aw specs set` and `aw spec set` (`--json`)**:
   - Create draft specs `sp0011` and `sp0012`.
   - Drive `cli.main(["specs", "set", "sp0011", "--status", "to-review", "--message", "spec flag note", "--no-commit", "--dir", str(self.repo_root), "--json"])`, assert exit `2`, assert `next_actions[0]["command"]` starts with `"aw specs set to-review sp0011"`, contains `"--message 'spec flag note'"` and `"--yes"`, and does NOT contain `"--status"`.
   - Split `next_actions[0]["command"]` with `shlex.split`, re-execute via `cli.main(tokens[1:] + ["--dir", str(self.repo_root)])`, assert exit `0`, assert the relocated file exists under `.aw/records/specs/to-review/` with `status == "to-review"`, and verify the metadata log records `"spec flag note"`.
   - Repeat with singular alias `["spec", "set", "sp0012", "--status", "to-review", "--message", "alias note", "--no-commit", "--dir", str(self.repo_root), "--json"]`, asserting `aw spec set to-review sp0012`, no `"--status"`, and clean exit-`0` re-execution.
2. **Flag-spelling `aw backlog set` (`--json`)**:
   - Create an open backlog item `bk0011`.
   - Drive `cli.main(["backlog", "set", "bk0011", "--status", "done", "--message", "backlog flag note", "--no-commit", "--dir", str(self.repo_root), "--json"])`, assert exit `2`, assert `next_actions[0]["command"]` starts with `"aw backlog set done bk0011"`, contains `"--message 'backlog flag note'"` and `"--yes"`, and does NOT contain `"--status"`.
   - Re-execute `next_actions[0]["command"]` through `cli.main` with `--dir`, assert exit `0`, assert the file moved to `.aw/records/backlog/done/` with `status == "done"`, and verify the metadata log records `"backlog flag note"`.
3. **Machine `--agent` mode (`aw specs set` and `aw backlog set` flag spellings)**:
   - Drive both flag spellings with `--agent`, assert exit `2`, parse the emitted `aw.agent/v1` JSON Lines (JSONL) record, assert `agent_schema.validate_agent_record(record) == []`, assert `"--status"` is absent from `record["next"]`, and re-execute `record["next"]` through `cli.main` with `--dir`, asserting exit `0` and resulting status.
4. **No cross-artifact mutation when an unrelated record already holds the target status**:
   - Seed a `to-review` spec alongside a `draft` spec (and a `done` backlog item alongside an `open` backlog item), record the unrelated item's `artifact_meta.history(...)` event count before re-executing the emitted flag-spelling retry command, re-execute, and assert the target transitioned while the unrelated item's history event count is unchanged.
5. **Hand-built `argparse.Namespace` fallback (`specs.run_set` and `backlog.run_set`)**:
   - Call `specs.run_set(argparse.Namespace(path="sp0015", status="to-review", message="ns spec", no_commit=True, json=True, dir=str(self.repo_root)))` and `backlog.run_set(argparse.Namespace(path="bk0015", status="done", message="ns backlog", no_commit=True, json=True, dir=str(self.repo_root)))`.
   - Assert exit `2`, assert each emitted `next_actions[0]["command"]` starts with `"aw set "` and does NOT contain `"--status"`, and re-execute each through `cli.main` with `--dir`, asserting exit `0` and the target's transitioned status.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/status_set.py` and `tests/test_status_set.py` are declared in `Scope-Paths`. `agent_workflows/specs.py` and `agent_workflows/backlog.py` require no edits because their existing normalization (`cmd_args = [status] + selectors`) already supplies the positional target status that `_retry_command` echoes.
- Under-scope: none. A repository-wide check of all `set` subparsers in `agent_workflows/cli.py::_build_parser_impl` and all `args.status` readers in `agent_workflows/` confirmed that only `p_specs_set` and `p_backlog_set` declare `dest="status"` on a path reaching `status_set.run_set_command`, all nine `_retry_command` call sites in `agent_workflows/status_set.py` share `_RETRY_FLAG_ALLOWLIST`, and `aw set`'s selector filter `-s`/`--status` uses `args.sel_status` via `selectors.selector_cli_args`.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/status_set.py tests/test_status_set.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/status_set.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_status_set.py tests/test_specs_set_adapter.py tests/test_backlog_set_adapter.py tests/test_specs_from_backlog.py tests/test_specs_status_dirs.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. No specification under `.aw/records/specs/` prescribes the internal contents of `_RETRY_FLAG_ALLOWLIST`. `docs/cli-output-contract.md` and `docs/cli-agent-protocol.md` describe the `next_actions` and `next` carrier contract as ready-to-run commands; removing the duplicate `--status` flag makes emitted flag-spelling retry commands conform to that existing contract without changing any documented interface.

## Open questions

### OQ-01: Should `_retry_command` emit the positional `<status> <selector>` spelling without `--status`, rather than stripping `<status>` from `raw_args` and emitting `<selector> --status <status>`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes, emit positional `<status> <selector>` without `--status` by removing `("status", "--status", True)` from `_RETRY_FLAG_ALLOWLIST`. Backlog item `79dow-qek56` explicitly permits either runnable spelling, and repository evidence makes the positional spelling strictly better: (1) every caller of `status_set.run_set_command` (`aw set`, `aw ipd set`, `aw prompts set`, `aw approve`, `specs.run_set`, `backlog.run_set`) already passes the target status in `raw_args`, so removing one allow-list entry fixes all callers in one place without duplicating normalization logic; (2) when `specs.run_set` or `backlog.run_set` is called with a hand-built `argparse.Namespace` lacking `command`, `_retry_command` falls back to `verb = "aw set"` (Rule 2), where `--status` is a selector filter (`dest="sel_status"`), not a target status flag, so `<selector> --status <status>` would fail on the fallback verb whereas positional `aw set <status> <selector> --yes` succeeds; and (3) `specs.run_set` and `backlog.run_set` do not need to mutate caller-owned `args.status`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/status_set.py` showing `("status", "--status", True)` removed from `_RETRY_FLAG_ALLOWLIST`, the comment above `_RETRY_FLAG_ALLOWLIST`, and the updated `_retry_command` docstring, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/status_set.py` and `python3 -m mypy agent_workflows/status_set.py`.
  - Observed evidence:
    `git diff agent_workflows/status_set.py` (exit `0`):
    ```diff
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index cb55f16b6..0f02a4dad 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -2853,6 +2853,10 @@ def apply_status_change(
     # Mode flags (--agent, --json, --color, --no-color, --interactive, --no-interactive,
     # --dry-run) and --yes are excluded because they are rendering/safety options, not part
     # of the requested mutation.
    +# Target --status (args.status, used by flag-spelling `aw specs set` and `aw backlog set`)
    +# is excluded because `specs.run_set` and `backlog.run_set` already prepend the target
    +# status into `raw_args`. Selector filter `--status`/`-s` on `aw set` (`args.sel_status`)
    +# continues to be emitted separately by `selectors.selector_cli_args(args, dest_prefix="sel_")`.
     _RETRY_FLAG_ALLOWLIST: tuple[tuple[str, str, bool], ...] = (
         # (dest, flag_name, is_value_flag)
         (
    @@ -2877,7 +2881,6 @@ _RETRY_FLAG_ALLOWLIST: tuple[tuple[str, str, bool], ...] = (
         ("allow_unreviewed", "--allow-unreviewed", False),
         ("no_commit", "--no-commit", False),
         ("commit", "--commit", False),
    -    ("status", "--status", True),
         ("history_date", "--history-date", True),
         ("skip_refused", "--skip-refused", False),
     )
    @@ -2915,6 +2918,9 @@ def _retry_command(
           --dry-run) and --yes are not echoed; extra tokens are supplied by the caller.
           The flag --message is always echoed in long form because the -m alias is not declared
           on `aw specs set` or `aw backlog set`.
    +      Target --status (`args.status`) is omitted because `specs.run_set` and `backlog.run_set`
    +      already prepend the target status into `raw_args`, so retry commands always emit one
    +      runnable positional `<status> <selector>` spelling.
         """
         cmd = getattr(args, "command", None) if args is not None else None
         family_dest = (
    ```
    `python3 -m ruff check --select F agent_workflows/status_set.py` (exit `0`): `All checks passed!`
    `python3 -m mypy agent_workflows/status_set.py` (exit `0`): `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_status_set.py` and the passing outputs (exit `0`) of `python3 -m pytest tests/test_status_set.py` and `python3 -m ruff check --select F tests/test_status_set.py`, naming the new test methods covering flag-spelling `aw specs set`, `aw spec set`, `aw backlog set` (`--json` and `--agent`), no cross-artifact mutation when an unrelated record already holds the target status, hand-built `argparse.Namespace` fallback, and confirming `test_set_refused_bulk_write_retry_command_keeps_selector_flags` passes.
  - Observed evidence:
    Added five behavioral test methods to `SetterRefusalRetryCommandTests` in `tests/test_status_set.py`:
    (a) `test_flag_spelling_specs_and_spec_set_json_retry_omits_status_and_reexecutes`;
    (b) `test_flag_spelling_backlog_set_json_retry_omits_status_and_reexecutes`;
    (c) `test_flag_spelling_specs_and_backlog_set_agent_retry_omits_status_and_reexecutes`;
    (d) `test_flag_spelling_retry_does_not_mutate_unrelated_artifact_in_target_status`;
    (e) `test_hand_built_namespace_specs_and_backlog_run_set_omits_status_and_reexecutes`.
    `git diff --stat tests/test_status_set.py`:
    `tests/test_status_set.py | 425 +++++++++++++++++++++++++++++++++++++++++++++++`
    `1 file changed, 425 insertions(+)`
    `python3 -m ruff check --select F tests/test_status_set.py` (exit `0`): `All checks passed!`
    `python3 -m pytest tests/test_status_set.py -k "SetterRefusalRetryCommandTests or test_set_refused_bulk_write_retry_command_keeps_selector_flags" -v` (exit `0`): `14 passed in 3.64s` (confirming all 5 new tests and `test_set_refused_bulk_write_retry_command_keeps_selector_flags` pass).
    `python3 -m pytest tests/test_status_set.py` (exit `0`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 122 passed in 4.54s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/status_set.py tests/test_status_set.py`; (2) `python3 -m mypy agent_workflows/status_set.py`; (3) `python3 -m pytest tests/test_status_set.py tests/test_specs_set_adapter.py tests/test_backlog_set_adapter.py tests/test_specs_from_backlog.py tests/test_specs_status_dirs.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    (1) `python3 -m ruff check --select F agent_workflows/status_set.py tests/test_status_set.py`: exit `0`, `All checks passed!`.
    (2) `python3 -m mypy agent_workflows/status_set.py`: exit `0`, `Success: no issues found in 1 source file`.
    (3) `python3 -m pytest tests/test_status_set.py tests/test_specs_set_adapter.py tests/test_backlog_set_adapter.py tests/test_specs_from_backlog.py tests/test_specs_status_dirs.py`: exit `0`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 155 passed in 7.50s`.
    (4) Bare `python3 -m pytest`: exit `1` solely due to core-tier wall-time budget under host load (`Core tier wall time: 95.85s exceeded budget of 30.00s. Host 1-minute load average: 7.75 on 12 CPUs`), `0 unlisted slow tests`, `4317 passed, 1 skipped, 11 warnings in 95.85s (0:01:35)` (zero test failures). Corroborated with `aw suite`: exit `0`, `0 unlisted slow tests`, `4317 passed, 1 skipped, 11 warnings in 78.10s (0:01:18)`.
    (5) `aw check meta`: exit `0`, `0 metadata drift findings across 3904 record(s)`. `aw check release-gates`: exit `0`, `CONFORMS 81 release-gates checked (backlog 56, specs 14, plans 10, releases 1; errors 0, warnings 0, info 0)`.
    (6) `aw sanitize --agent`: exit `0`, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11794,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/status_set.py`, `tests/test_status_set.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 60yoc-niw80 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 60yoc-niw80 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 60yoc-niw80 --actor <agent/model> --message "<summary>" --apply` on completion.

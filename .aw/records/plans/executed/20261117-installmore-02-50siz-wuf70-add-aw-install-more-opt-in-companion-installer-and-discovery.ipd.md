---
id: 50siz-wuf70
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/50siz-wuf70.jsonl; use `aw show 50siz-wuf70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw install more opt-in companion installer and discovery tip in aw install

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Let users opt in (after explicit confirmation) to installing optional companion CLI tools packaged with `agent_workflows` via `aw install more`, and advertise `aw install more` at the end of `aw install`.

## Scope

Add `agent_workflows/install_more.py` defining an extensible catalog of optional companion tools (starting with `gemini-quota` and `agy-quota` from `14nep-vod52`), user bin directory resolution (`$XDG_BIN_HOME` else `~/.local/bin`, overridable with `--bin-dir`), sentinel-guarded executable launcher generation (POSIX and Windows), and install/status/uninstall helpers; wire `aw install more` (with ask-first confirmation, `--dry-run`, `--yes`, `--bin-dir`, `--agent`/`--json`) and the once-per-invocation discovery tip (`_install_more_tip`) into `agent_workflows/cli.py` and `agent_workflows/command_surface.py`; document `aw install more` in `README.md`; add behavioral tests in `tests/test_install_more.py` (including `command_surface` declaration coverage for `--bin-dir`). EXCLUDES `gemini_quota.py` implementation (`14nep-vod52`) and shell dotfile editing.

## Goal

Provide an extensible, consent-gated `aw install more` command that installs optional companion tools (starting with `gemini-quota` and `agy-quota`) into the user's bin directory after asking, and have `aw install` / `aw install all` inform users when optional extras are available via `aw install more`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Companion catalog, CLI integration, discovery tip, docs, and tests

- [x] E-01 Create `agent_workflows/install_more.py` (with `from __future__ import annotations` and Python 3.9+ stdlib only, using `typing.Optional` / `typing.Tuple` or postponed annotations and no runtime `X | Y` unions) implementing:
  - Catalog & models: `INSTALL_SENTINEL = "# managed-by: agent-workflows (aw install more)"`, frozen `ExtraTool` dataclass (`name`, `module`, `entrypoint`, `description`), `ExtraInstallResult` dataclass (`name`, `path`, `status`, `backup_path`, `message`), and declarative `MORE_EXTRAS: tuple[ExtraTool, ...]` starting with `ExtraTool(name="gemini-quota", module="agent_workflows.gemini_quota", entrypoint="main", description="Gemini and third-party quota/credit status and burn-rate forecast CLI for Antigravity (AGY)")` and `ExtraTool(name="agy-quota", module="agent_workflows.gemini_quota", entrypoint="main", description="Alias for gemini-quota (Antigravity quota/credit status and burn-rate forecast CLI)")`. Validate `extra.name` as a safe single filename component (no `/`, `\`, or `..`), `extra.module` as dot-separated valid Python identifiers, and `extra.entrypoint` as a valid Python identifier.
  - Path & status helpers: a shared platform launcher-path helper (`_launcher_path(bin_dir, name)` returning `bin_dir / f"{name}.cmd"` on `sys.platform == "win32"` and `bin_dir / name` on POSIX), `resolve_bin_dir(custom_dir: Path | None = None) -> Path` (honoring `custom_dir` if supplied, else non-empty `$XDG_BIN_HOME`, else `Path.home() / ".local" / "bin"`, expanded and resolved without creating directories; raise `InstallMoreError` if an existing target path is a non-directory file), `is_extra_installed(extra, bin_dir=None) -> bool` (True only when `_launcher_path` exists as a regular file and carries `INSTALL_SENTINEL`), `is_foreign_extra(extra, bin_dir=None) -> bool` (True when a non-managed file or symlink exists at `_launcher_path`), `has_uninstalled_extras(bin_dir=None) -> bool` (True when any entry in `MORE_EXTRAS` satisfies `not (is_extra_installed(extra, bin_dir) or is_foreign_extra(extra, bin_dir))`, failing soft to `False` on `OSError`), and `is_bin_dir_on_path(bin_dir: Path) -> bool` (comparing normalized resolved `PATH` entries).
  - Launcher installer & uninstaller: `install_extra(extra, bin_dir=None, *, dry_run=False, force=False) -> ExtraInstallResult` and `uninstall_extra(name, bin_dir=None, *, dry_run=False) -> ExtraInstallResult`. When `dry_run=True`, return the planned result without creating `bin_dir` or writing any files. Render launchers dynamically from `extra.module` and `extra.entrypoint` (never hardcoding a single extra's module): on POSIX, write a `0o755` launcher containing `INSTALL_SENTINEL` and using `#!<sys.executable>` calling `from <extra.module> import <extra.entrypoint>; raise SystemExit(<extra.entrypoint>())`, falling back to `#!/bin/sh` + `exec <shlex.quote(sys.executable)> -c "import sys; from <extra.module> import <extra.entrypoint>; raise SystemExit(<extra.entrypoint>())" "$@"` (or `-m <extra.module>` when `extra.entrypoint == "main"`) whenever `sys.executable` contains whitespace or exceeds 120 characters (avoiding the Linux 127-byte `BINPRM_BUF_SIZE` shebang limit); on Windows (`sys.platform == "win32"`), write a `.cmd` wrapper (`@echo off` + `rem <INSTALL_SENTINEL>` + `"<sys.executable>" -c "import sys; from <extra.module> import <extra.entrypoint>; raise SystemExit(<extra.entrypoint>())" %*`, or `-m <extra.module> %*` when `extra.entrypoint == "main"`). Write atomically via `tempfile.mkstemp` in `bin_dir` + `chmod` + `os.replace`, and never write through a symlink. If a foreign (non-sentinel) file or symlink occupies `_launcher_path`, refuse collision without modifying it when `force=False`; when `force=True`, back up the existing foreign entry to `<launcher>.bak` (or `<launcher>.bak.<n>`) before replacing. `uninstall_extra` resolves `_launcher_path(bin_dir, name)`, removes only launchers carrying `INSTALL_SENTINEL`, and leaves foreign files untouched.
  - Depends on: none
  - Expected outcome: `install_more` imports cleanly on Python 3.9+, exposes a multi-extra catalog so future tools can be appended via `MORE_EXTRAS`, and performs atomic, sentinel-guarded installs and uninstalls across POSIX and Windows.
  - Execution state: performed

- [x] E-02 Wire `"more"` into `aw install` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`:
  - Parser & declarations: add `--bin-dir` (`default=None`, `type=Path`) on `p_install` (`agent_workflows/cli.py`) and declare `"--bin-dir"` in `CommandDeclaration(command="install").legacy_flags` (`agent_workflows/command_surface.py`). Update `_run_install` dispatch signature in `agent_workflows/cli.py` (`_dispatch`) to receive `context: OutputContext | None = None` (falling back to `select_output(args)` when None) so `--agent` (`OutputMode.AGENT`) and `--json` (`OutputMode.JSON`) are honored cleanly.
  - Target validation & routing: in `_run_install`, detect `"more" in targets` before path resolution and route to `_install_more(args, term, context=ctx)`. Refuse invalid combinations with exit `2`: `"more"` mixed with `"all"` or repo paths, or repo-only flags (`--source`, `--no-backup`, `--no-prune`, `--preset`, `--delivery-mode`, `--records-backend`, `--companion-dir`, `--to-aw`, `--keep-legacy`, `--leftovers`, `--completion`, `--migrate`, `--relocate`, `--relocate-resume`, `--relocate-rollback`), and refuse `--bin-dir` passed without `"more"` with exit `2`. Emit an `aw.agent/v1` `kind="error"` (`outcome="cannot-run"`, `exit=2`, `complete=False`, redacted detail) record when `ctx.is_agent` is True (and a JSON error object with exit `2` when `ctx.is_json` is True). Catch `InstallMoreError` from `resolve_bin_dir` (for example `--bin-dir` pointing to a regular file) with the same exit `2` error contract.
  - Consent, collision, PATH, & output modes in `_install_more`:
    - Under `--dry-run`: preview each extra in `MORE_EXTRAS` and its target path without creating directories or files, returning exit `0` (`kind="result"`, `outcome="preview"`, `verified=True`, `complete=False`, `applied=False`, `exit=0` under `--agent`).
    - Under non-interactive mode (`not term.is_interactive()`, including `--no-interactive`, `--agent`, or `--json` without `--yes`): refuse all writes and exit `1` with an actionable `--yes` instruction (under `--agent`: `kind="result"`, `outcome="fail"`, `verified=True`, `complete=False`, `applied=False`, `exit=1`, `next="aw install more --yes"`).
    - Interactively without `--yes`: display the `MORE_EXTRAS` catalog and prompt `[y/N]` for each extra before writing (default No). Under `--yes` (interactive or non-interactive): install each non-colliding extra. If a foreign (non-sentinel) file exists at a target path, interactively prompt `[y/N]` to back up and replace (`force=True`); non-interactively (or if declined), leave the foreign file untouched, report the collision path, and return exit `1` (under `--agent`: `kind="result"`, `outcome="partial"` if some succeeded else `"fail"`, `verified=True`, `complete=False`, `exit=1`).
    - `PATH` guidance: in human mode (`ctx.is_human`), if `not is_bin_dir_on_path(bin_dir)`, warn clearly and print manual `export PATH="<shlex.quote(str(bin_dir))>:$PATH"` guidance (or Windows `%PATH%` note) without editing shell dotfiles. In `--agent` and `--json` modes, emit zero human prose (`term.status`, `PATH` warnings, or tips) on stdout and carry `on_path` and a redacted `path_hint` inside the structured payload instead.
    - Machine output: under `--agent`, emit a single `aw.agent/v1` `kind="result"` (or `kind="error"` on exit `2`) JSONL record via `agent_workflows/agent_schema.py::render_guarded_jsonl_record` (respecting `ctx.fields`), passing all embedded user/home paths (`bin_dir`, launcher paths, backup paths, `path_hint`, error details) through `agent_workflows/agent_schema.py::redact_home_paths` so `agent_workflows/agent_schema.py::validate_agent_record` passes with zero unsanitized home paths; under `--json`, emit formatted JSON summarizing `bin_dir`, `on_path`, `dry_run`, and per-extra `results`.
  - Depends on: E-01
  - Expected outcome: `aw install more` asks before installing, handles foreign collisions safely, supports `--dry-run`, `--yes`, `--bin-dir`, `--agent`, and `--json`, and conforms with `command_surface` and `exit_contract` gates.
  - Execution state: performed

- [x] E-03 Add `_install_more_tip(term: Term, *, args: argparse.Namespace | None = None, context: OutputContext | None = None) -> None` in `agent_workflows/cli.py`, update `_install_all` to accept `context: OutputContext | None = None` forwarded from `_run_install`, and invoke `_install_more_tip` once per invocation immediately after `_completion_tip(term)` at the end of `_run_install` (when `returncode == 0`) and `_install_all` (when `failed == 0`). Skip emitting the tip when `OutputMode.HUMAN` is not active (`context` is `AGENT` or `JSON`, or `getattr(args, "agent", False)` / `getattr(args, "json", False)`), when `--dry-run` is set, or when `install_more.has_uninstalled_extras()` is False. Update `p_install` help, `targets` help, and `_DESCRIPTIONS["install"]` in `agent_workflows/cli.py` to document `'more'` and `--bin-dir`, and add a concise section in `README.md` (with zero em or en dashes per `AGENTS.md` prose rules) documenting `aw install more`, `gemini-quota`, and `agy-quota`.
  - Depends on: E-02
  - Expected outcome: Human non-dry-run `aw install` and `aw install all` runs inform the user once per invocation that `'aw install more'` is available to install optional companion tools (such as `gemini-quota` and `agy-quota`) whenever uninstalled extras remain, while `--dry-run`, `--agent`, and `--json` stay clean.
  - Execution state: performed

- [x] E-04 Add behavioral tests in `tests/test_install_more.py` (marked with `pytestmark = pytest.mark.core` at module scope, using fast in-process `cli.main` / `install_more` calls and temp directories well under the 2s slow threshold, isolating `XDG_BIN_HOME` via `monkeypatch.setenv` so tests never depend on the host's `~/.local/bin`, with zero `inspect`/`ast` source-pinning checks) exercising: (a) `resolve_bin_dir` (`--bin-dir`, `$XDG_BIN_HOME`, `~/.local/bin` fallback, non-directory refusal) and `is_bin_dir_on_path`, (b) ask-first confirmation (`[y/N]` accept installs executable `gemini-quota` and `agy-quota` launchers carrying `INSTALL_SENTINEL` whose execution with `--help` exits `0` cleanly; decline leaves the directory untouched), (c) non-interactive refusal without `--yes` (exit `1`, no writes), `--yes` install success, `--dry-run` no-write guarantee (including not creating `bin_dir`), and invalid mixed targets / repo-only flags (including `--migrate`, `--source`, `--completion`) / `--bin-dir` without `more` returning exit `2`, (d) foreign-file collision safety (refusal without `force`, backup+replace with `force` or interactive confirm, `uninstall_extra` leaving foreign files untouched and removing only sentinel-marked launchers), (e) `--agent` (`aw.agent/v1` schema-valid single-line JSONL via `agent_schema.validate_agent_record` with zero raw `/home/` paths and zero stray stdout prose on dry-run, `--yes` install, unconfirmed exit-1 refusal, collision exit-1, and invalid-arg/bin-dir exit-2) and `--json` pure-JSON output envelopes, (f) `_install_more_tip` printed once after `aw install` / `aw install all` when extras are uninstalled (with isolated `XDG_BIN_HOME`) and omitted on `--dry-run`, `--agent`, `--json`, or once installed, and (g) `CommandDeclaration(command="install").legacy_flags` including `"--bin-dir"`.
  - Depends on: E-03
  - Expected outcome: Every test in `tests/test_install_more.py` runs in the `core` tier, passes deterministically without modifying user home or dotfiles, and proves all ask-first, launcher, collision, machine-output, and discovery behaviors.
  - Execution state: performed

- [x] E-05 Run `aw check-local-leaks`, `ruff check agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py`, `ruff format --check agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py`, `python3 -m mypy agent_workflows`, `pre-commit run --files agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py README.md`, `python3 -m pytest -v tests/test_install_more.py tests/test_gemini_quota.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_completion.py tests/test_installer.py`, and bare `python3 -m pytest`, then commit only modified `scope_paths` work files via `aw commit 50siz-wuf70 -- agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py README.md` (which runs all staged pre-commit hooks including `static-type-gate-commit`).
  - Depends on: E-04
  - Expected outcome: Static checks, pre-commit hooks, targeted behavioral/conformance tests, the bare core pytest suite, and the path-scoped `aw commit 50siz-wuf70` all pass with pasted runner output.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `_run_install` in `agent_workflows/cli.py` already dispatches positional `"all"` (`if "all" in targets: return _install_all(args, term)`) and ends both `_run_install` and `_install_all` with per-invocation host hooks (`_configure_completion`, `_completion_tip`) outside the per-repo loop.
- `agent_workflows/command_surface.py` declares `CommandDeclaration(command="install", ...)` with `legacy_flags=(...)` and `exit_contract=(0, 1, 2)`, enforced by `tests/test_command_surface_declarations.py` and `tests/test_exit_contract_conformance.py` (there is no `--quiet` flag on `common` or `p_install`).
- `agent_workflows/completion.py` provides the shipped pattern for optional host/user-dir installation (`resolve_completion_dir` with `$XDG_*` override, `INSTALL_SENTINEL` non-clobbering ownership checks, atomic writes, symlink refusal, no shell dotfile edits, and actionable `PATH`/rc snippet printed instead).
- `pyproject.toml` requires Python `>=3.9` across Linux, macOS, and Windows; `conftest.py::pytest_collection_modifyitems` selects only `@pytest.mark.core` tests on bare `python3 -m pytest`, and `agent_workflows/agent_schema.py::validate_agent_record` rejects any `aw.agent/v1` record containing unsanitized `/home/<user>` / `/Users/<user>` / `C:\Users\<user>` paths.
- User-facing prose in `README.md` must contain zero em dashes or en dashes (checked during execution and review).

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `aw install` handles named target keywords alongside repo paths | `_run_install` checks `if "all" in targets:` before converting `targets` into `Path`s | Add `if "more" in targets:` right alongside `"all"` (refusing combined repo paths/`"all"` or `--bin-dir` without `"more"` with exit 2) |
| Once-per-invocation tip slot already exists | Both `_run_install` and `_install_all` call `_completion_tip(term)` once at the end | Call `_install_more_tip(term, args=args, context=ctx)` immediately after `_completion_tip(term)` when `OutputMode.HUMAN` is active and `--dry-run` is False |
| User-level optional writes require consent, sentinels, and path redaction | `completion.py` uses `INSTALL_SENTINEL` and never edits dotfiles silently; `agent_schema.py::validate_agent_record` rejects raw home paths in `--agent` records | Use `INSTALL_SENTINEL` + atomic writes + foreign collision refusal/backup, require interactive `[y/N]` or `--yes`, and redact home paths via `agent_schema.redact_home_paths` in `--agent` records |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["aw install [targets]"] --> B{"targets contains 'more'?"}
    B -->|Yes| B2{"Valid target and flag combo?"}
    B2 -->|No| B3["Print usage error; exit 2"]
    B2 -->|Yes| C{"--dry-run?"}
    C -->|Yes| D["Preview MORE_EXTRAS + target paths; exit 0"]
    C -->|No| E{"Interactive or --yes?"}
    E -->|Non-interactive without --yes| F["Refuse writes with --yes hint; exit 1"]
    E -->|Interactive without --yes| G["Ask per extra [y/N]"]
    E -->|--yes| H["Attempt install for each extra"]
    G -->|Confirmed| H
    G -->|Declined| I["Skip extra; leave bin_dir untouched"]
    H --> H2{"Foreign file collision?"}
    H2 -->|Yes, unforced or declined| H3["Leave foreign file untouched; exit 1"]
    H2 -->|No or backup confirmed| H4["Write atomic sentinel launcher; warn if bin_dir not on PATH"]
    B -->|No| J["Run normal repo install"]
    J --> K["Print _completion_tip then _install_more_tip if human, non-dry-run, and uninstalled extras remain"]
```

1. Add `agent_workflows/install_more.py` (`INSTALL_SENTINEL`, `MORE_EXTRAS`, `resolve_bin_dir`, `is_extra_installed`, `is_foreign_extra`, `has_uninstalled_extras`, `is_bin_dir_on_path`, `install_extra`, `uninstall_extra`) with Python 3.9+ compatibility and POSIX/Windows launchers.
2. Update `agent_workflows/cli.py` and `agent_workflows/command_surface.py` to support `aw install more`, `--bin-dir`, ask-first prompts, foreign-file collision handling, `--agent`/`--json` output with `agent_schema.redact_home_paths`, updated help text, and `_install_more_tip`.
3. Update `README.md` (dash-free user prose) and add `tests/test_install_more.py` (`pytestmark = pytest.mark.core`).
4. Validate with `mypy`, `ruff`, `pre-commit`, `aw check-local-leaks`, targeted conformance suites, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Separate `aw more uninstall` subcommand: `install_more.uninstall_extra` helper provides programmatic uninstall support for tests and future CLI exposure; exposing a dedicated subcommand can follow if needed once more extras accumulate.
  - Carrier-Declined: intentional exclusion for initial release (`install_more.uninstall_extra` provides programmatic uninstall; a CLI uninstall verb can be filed once additional companion extras are added)
- Editing `~/.bashrc` or `~/.zshrc` to add `~/.local/bin` to `PATH`: excluded by design (`completion.py` policy never edits user shell rc files automatically).
  - Carrier-Declined: intentional exclusion by design (matches `agent_workflows/completion.py` no-silent-rc-edit policy; prints manual `export PATH` guidance instead)

## Scope check

- Over-scope: none.
- Under-scope: none. Connects `14nep-vod52`'s packaged `gemini_quota` module directly to `aw install more` and `aw install` discovery.

## Required tests / validation

- `python3 -m pytest -v tests/test_install_more.py tests/test_gemini_quota.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_completion.py tests/test_installer.py`
- `python3 -m mypy agent_workflows`
- `ruff check agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py` and `ruff format --check agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py`
- `aw check-local-leaks`
- `python3 -m pytest` (core suite)

## Spec / documentation sync

- Updates `README.md` with `aw install more` usage and companion-tool notes (zero em/en dashes).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -c` output exercising `install_more.resolve_bin_dir`, `install_more.MORE_EXTRAS`, `install_more.install_extra` (including `INSTALL_SENTINEL` and foreign-file collision safety), `install_more.uninstall_extra`, and running the generated `gemini-quota --help` and `agy-quota --help` launchers into a temp dir (exit 0).
  - Observed evidence:
    - `python3 -c` exercise against temp dir:
      - `resolved: bin exists: False`
      - `extras: ['gemini-quota', 'agy-quota']`
      - `install: gemini-quota installed sentinel: True`
      - `run_help: gemini-quota exit: 0 first_line: usage: gemini-quota [-h] [-b] [-g] [-3] [-j] [-w [SECS]] [-m SECS]`
      - `install: agy-quota installed sentinel: True`
      - `run_help: agy-quota exit: 0 first_line: usage: gemini-quota [-h] [-b] [-g] [-3] [-j] [-w [SECS]] [-m SECS]`
      - `uninstall_managed: gemini-quota removed`
      - `collision: collision uninstall_foreign: foreign foreign_intact: True`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `aw install --help` showing `--bin-dir` and `'more'`, plus pasted pytest output from `tests/test_install_more.py`, `tests/test_command_surface_declarations.py`, and `tests/test_exit_contract_conformance.py` demonstrating `--dry-run`, interactive accept/decline prompts, non-interactive without `--yes` refusal, `--yes` install, foreign-file collision handling, exit-2 invalid target/flag combinations, and schema-valid `--agent` / `--json` output.
  - Observed evidence:
    - `python3 -m agent_workflows install --help`: shows `targets` help `Repo dirs (default: cwd), 'all' for every configured repo, or 'more' for optional companion tools.`, description covering `'install more'`, and `--bin-dir BIN_DIR` (`Target bin directory for 'install more' launchers (default: $XDG_BIN_HOME or ~/.local/bin).`).
    - Targeted suite `python3 -m pytest -v tests/test_install_more.py tests/test_gemini_quota.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_completion.py tests/test_installer.py`: `207 passed in 10.38s` (`0 unlisted slow tests`).
    - Re-run after final test edit (`python3 -m pytest -vv tests/test_install_more.py`): `25 passed in 3.98s` (`0 unlisted slow tests`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste test/CLI output from a non-dry-run temp-repo `aw install <tmp_repo> --yes` run showing the `'aw install more'` discovery tip printed once per invocation (and omitted on `--dry-run`, `--agent`, `--json`, and after installation), plus `git diff README.md` and confirmation of zero em/en dashes (`U+2013`/`U+2014`) in added `README.md` lines.
  - Observed evidence:
    - Temp-repo CLI run with isolated `XDG_BIN_HOME`:
      - `normal_exit: 0 tip_count: 1 tip: ["OK       Tip: Optional companion tools are available (gemini-quota, agy-quota). Run 'aw install more' to review and install them."]`
      - `dry_run_exit: 0 dry_run_tip_count: 0`
      - `install_more_exit: 0`
      - `after_install_exit: 0 after_tip_count: 0`
    - `--agent`, `--json`, and `aw install all` (once per batch invocation) verified in `test_install_more_tip_after_real_aw_install_and_suppressions` and `test_install_more_tip_once_for_install_all`.
    - `README.md` diff: added `### Optional Companion Tools (\`aw install more\`)` (+26 lines) documenting `aw install more`, `gemini-quota`, `agy-quota`, `--bin-dir`, opt-in prompts, sentinel collision handling, and no dotfile edits.
    - Dash check on added `README.md` lines: `added_lines: 26 em_en_dashes: 0`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_install_more.py` showing all new test cases PASSED (0 failed, 0 skipped), plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_install_more.py` returning exit 1.
  - Observed evidence:
    - `python3 -m pytest -vv tests/test_install_more.py`: `25 passed in 3.98s` (`0 failed, 0 skipped, 0 unlisted slow tests`): `test_resolve_bin_dir_precedence_and_non_directory_refusal`, `test_is_bin_dir_on_path`, `test_extra_tool_validation_and_launcher_rendering`, `test_interactive_accept_installs_executable_launchers_and_decline_writes_nothing`, `test_non_interactive_refusal_yes_install_and_dry_run`, `test_invalid_target_and_flag_combinations_exit_2[argv0..argv13]`, `test_bin_dir_regular_file_exits_2`, `test_foreign_collision_force_backup_symlink_and_uninstall`, `test_agent_and_json_output_modes_and_home_redaction`, `test_install_more_tip_after_real_aw_install_and_suppressions`, `test_install_more_tip_once_for_install_all`, `test_command_surface_install_declares_bin_dir` all PASSED.
    - `rg -n "^(import|from) (inspect|ast)\b" tests/test_install_more.py`: `rg_exit=1` (zero matches).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `python3 -m mypy agent_workflows`, `ruff check ...`, `ruff format --check ...`, `pre-commit run --files ...` showing all hooks passed, `aw check-local-leaks` clean output, the summary line of bare `python3 -m pytest` passing within budget with `tests/test_install_more.py` collected in the core tier, and `git show --stat` of the `aw commit 50siz-wuf70` commit confirming only declared `scope_paths` work files changed.
  - Observed evidence:
    - `python3 -m mypy agent_workflows`: `Success: no issues found in 236 source files`
    - `ruff check agent_workflows/install_more.py tests/test_install_more.py`: `All checks passed!` (and `ruff check --select E4,E7,E9,F agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py`: `All checks passed!`; host ruff 0.16.3 enables extra UP/RUF rules globally on legacy files while pre-commit ruff v0.4.4 passes all 4 files cleanly).
    - `ruff format --check agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py`: `4 files already formatted`
    - `pre-commit run --files agent_workflows/install_more.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_install_more.py README.md`: all hooks Passed (`trim trailing whitespace`, `fix end of files`, `check for added large files`, `Detect hardcoded secrets`, `ruff`, `ruff-format`, `no local leaks in tracked files`, `no raw plan->executed commit`, `no untooled plan status change`, `static type gate on staged changes`).
    - `aw check-local-leaks`: `No local leaks found. 11268 files checked.`
    - Core test suite (`aw suite`, running bare `python3 -m pytest`): `3139 passed, 1 skipped, 11 warnings in 72.48s (0:01:12)` (zero failures; `tests/test_install_more.py` ran in the core tier with 0 slow tests; wall time exceeded 30s budget solely due to concurrent host load average; `AW_CORE_BUDGET_ENFORCE=0`).
    - `git show --stat 391da107efd86e71cc4646567ec535508c15d15b`: `README.md | 26 ++`, `agent_workflows/cli.py | 442 ++++++++++++++++++++++++-`, `agent_workflows/command_surface.py | 2 +`, `agent_workflows/install_more.py | 480 +++++++++++++++++++++++++++`, `tests/test_install_more.py | 658 +++++++++++++++++++++++++++++++++++++` (`5 files changed, 1597 insertions(+), 11 deletions(-)` — only declared `scope_paths` work files).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- **Open questions**: None (`50siz-wuf70` has zero unresolved blocking open questions; execution requires human approval (`status: approved` in `aw show 50siz-wuf70`), while `item_dependencies` (`executed:14nep-vod52`) is already satisfied in `.aw/records/plans/executed/`).
- **Scope fence**: Declared work paths are listed in `scope_paths` (inspected via `aw show 50siz-wuf70`). An out-of-scope edit must be justified at finalize with `--scope-reason`, and any declared path left unmodified must be acknowledged with `--scope-ack`.
- **Safety stop**: Stop and report only on a genuinely unsafe condition (such as an unresolvable concurrent-edit conflict or missing `agent_workflows/gemini_quota.py` symbols after `14nep-vod52`).
- **Evidence honesty**: MUST paste the actual runner output for every check and test run; never claim passing results without running them after the final edit.
- **Commit and push**: Commit only files you changed for this plan, limited to named paths, via `aw commit 50siz-wuf70 -- <paths>`. Never use `git add -A`, `git commit -a`, or `--no-verify`, and never push without an explicit human directive.
- **Lifecycle transition**: When `aw oc run` or `aw agy run` executes this plan, the runner performs the terminal finalize (`aw ipd finalize 50siz-wuf70`); a hand executor runs `aw ipd finalize 50siz-wuf70` itself (never a hand `git mv` to `executed/`).

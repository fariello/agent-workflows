---
id: 76hej-wix53
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/76hej-wix53.jsonl; use `aw show 76hej-wix53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Zsh and Fish completion loader, opt-in flag, and doctor check

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Finish the remaining unimplemented scope of backlog item `95buq-cuk76` by adding Zsh (`$fpath` and `compinit`) and Fish (`$fish_complete_path`) completion-loader detection, shell-specific diagnostic reporting with direct fallback commands, an explicit `--enable-loader` opt-in flag on `aw completion install`, and an `aw doctor` completion-loader health check. Bash loader detection and the interactive `~/.bashrc` offer already shipped in executed plan `26cij-zaw10` (`compinert-01`); this implementation plan document (IPD) extends that design across Zsh, Fish, non-interactive opt-in, and `aw doctor` without breaking Bash behavior or the default no-silent-RC-write guarantee.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Zsh and Fish loader detection and per-shell RC helpers

- [x] E-01 Extend `agent_workflows/completion.py` to detect Zsh and Fish completion-loader prerequisites and generalize run-commands (RC) remediation helpers across Bash, Zsh, and Fish:
  1. Add `probe_zsh_completion_loaded(completion_dir, timeout=_PROBE_TIMEOUT_SECONDS)` running `zsh -ic` (with `stdin=subprocess.DEVNULL`) to inspect `${+_comps}` (`compinit` state) and `$FPATH` (checking normalized/resolved membership of `completion_dir` after splitting on `":"`). Return `(REACHABLE_YES | REACHABLE_NO | REACHABLE_UNKNOWN, detail)`. Map `FileNotFoundError`, `subprocess.TimeoutExpired`, `OSError`, nonzero exit, missing probe marker, or any `${+_comps}` flag outside `("0", "1")` to `REACHABLE_UNKNOWN`.
  2. Add `probe_fish_completion_loaded(completion_dir, timeout=_PROBE_TIMEOUT_SECONDS)` running `fish -ic` (with `stdin=subprocess.DEVNULL`) to inspect `$fish_complete_path` (checking normalized/resolved membership of `completion_dir`), returning `(REACHABLE_YES | REACHABLE_NO | REACHABLE_UNKNOWN, detail)` with the same fail-to-`REACHABLE_UNKNOWN` contract.
  3. Extend `rc_path_for_shell(shell)` so `"zsh"` returns `${ZDOTDIR:-$HOME}/.zshrc` (honoring `ZDOTDIR` when set and non-empty, falling back to `_shell_home() / ".zshrc"`) and `"fish"` returns `${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish`, keeping `"bash"` at `_shell_home() / ".bashrc"` and unsupported shells returning `None`.
  4. Add read-only advisory helpers `rc_sources_zsh_completion(text, completion_dir=None)` and `rc_sources_fish_completion(text, completion_dir=None)`.
  5. Extend `completion_framework_status(shell, *, entry_script_candidates=None, probe=None, rc_path=None, completion_dir=None)` to handle `"zsh"` and `"fish"` using their probes, RC paths, and advisory readers (setting `present=True` because Zsh `compinit` and Fish auto-loading are built into the shells, normalizing `Path(completion_dir).expanduser()` when supplied, and defaulting to `resolve_completion_dir(shell)` when omitted). Keep unsupported shells returning `REACHABLE_UNKNOWN` and preserve all existing Bash behavior and default parameters.
  6. Generalize `remediation_snippet(shell="bash", *, fenced=False, completion_dir=None)`, `install_rc_stanza(rc_path, *, consent, dry_run=False, shell="bash", completion_dir=None)`, and `remove_rc_stanza(rc_path, *, dry_run=False, shell=None)` so Bash, Zsh, and Fish each emit their own shell-valid, guarded, idempotent stanza wrapped in `RC_FENCE_OPEN` / `RC_FENCE_CLOSE` (with `shlex.quote` for Bash/Zsh paths, `_fish_word` and native Fish `set -l` / `set -q XDG_CONFIG_HOME` syntax for Fish, and shell-accurate `"absent"` / `"removed"` detail messages), while defaulting `install_rc_stanza` / `remediation_snippet` to `shell="bash"` and `remove_rc_stanza` to `shell=None` for backward compatibility. Add `fallback_sourcing_command(shell, completion_dir=None)` (using `shlex.quote` for Bash/Zsh paths and Zsh's `fpath=(...) && autoload -Uz compinit && compinit` instead of non-working `source <(aw completion zsh)`) and `manual_check_command(shell)`.
  - Depends on: none
  - Expected outcome: `agent_workflows/completion.py` reports accurate three-way loader reachability (`yes`, `no`, `unknown`) and shell-valid remediation snippets, fallback commands, and fenced RC install/remove operations for Bash, Zsh, and Fish without breaking any existing Bash API or silently modifying dotfiles.
  - Execution state: performed

### Task group 2: CLI reporting, direct fallback lines, and `--enable-loader` opt-in flag

- [x] E-02 Update `agent_workflows/cli.py` to add the explicit `--enable-loader` opt-in flag and shell-aware loader reporting across Bash, Zsh, and Fish:
  1. Register `--enable-loader` (`action="store_true"`, `default=False`) on the `completion` subparser in `agent_workflows/cli.py::_build_parser_impl` (invoked by `_build_parser`), documenting that it opts into appending the fenced shell-loader stanza during `aw completion install` without requiring an interactive terminal (TTY) prompt.
  2. Update `agent_workflows/cli.py::_report_completion_effectiveness` to accept `enable_loader: bool = False`, pass `completion_dir=Path(installed_in)` into `completion.completion_framework_status`, resolve `rc_path = getattr(status, "rc_path", None) or completion.rc_path_for_shell(shell)` before branching, use `completion.manual_check_command(shell)` in the `REACHABLE_UNKNOWN` branch (replacing the Bash-only `complete -p aw`), emit shell-accurate warnings for Zsh and Fish when `reachable == REACHABLE_NO` (never printing "start a new shell to pick it up"), print `completion.remediation_snippet(shell=shell, completion_dir=...)`, and print `completion.fallback_sourcing_command(shell, completion_dir=...)` for immediate standalone use in both `present=False` and `reachable == REACHABLE_NO` states.
  3. Implement `--enable-loader` consent semantics inside `agent_workflows/cli.py::_report_completion_effectiveness` and `_run_completion_install`:
     - When `enable_loader=False` (default), preserve the existing TTY-only `[y/N]` prompt (`_offer_rc_stanza_write`) where `--yes` and non-TTY never write.
     - When `enable_loader=True` and `status.reachable == REACHABLE_YES`, do not edit the RC file and report `ok` that the loader is already active.
     - When `enable_loader=True` and `not status.present` (Bash without an OS `bash-completion` entry script), do not edit the RC file and warn that the OS package must be installed first.
     - When `enable_loader=True` and `status.present` and `status.reachable in (REACHABLE_NO, REACHABLE_UNKNOWN)` and `rc_path is not None`, call `completion.install_rc_stanza(Path(rc_path), consent=True, dry_run=dry_run, shell=shell, completion_dir=Path(installed_in))` directly (working in non-interactive and `--yes` runs, respecting `--dry-run`, reporting `"already"` idempotently, and refusing to create an absent RC file with a warning).
  4. Pass `shell` and `completion_dir` through `agent_workflows/cli.py::_offer_rc_stanza_write` and generalize user-facing messages in `_offer_rc_stanza_write` and `_offer_rc_stanza_removal` so Bash, Zsh, and Fish each name their own shell and RC file. Keep `agent_workflows/cli.py::_configure_completion` passing `offer_rc_write=False` and `enable_loader=False`.
  - Depends on: E-01
  - Expected outcome: `aw completion install` accurately diagnoses Bash, Zsh, and Fish loader states, prints copy-pasteable loader and direct fallback commands, supports explicit opt-in RC wiring via `--enable-loader`, and preserves the default no-silent-RC-write contract on every non-consenting path.
  - Execution state: performed

### Task group 3: `aw doctor` completion-loader health check

- [x] E-03 Integrate completion-loader health verification into `agent_workflows/doctor.py` and `agent_workflows/check_engine.py`:
  1. Register `"doctor.completion-loader-inactive": RuleSpec("warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")` in `agent_workflows/check_engine.py::RULE_REGISTRY`.
  2. Add `probe_completion_loaders(*, shells=None, is_installed_fn=None, status_fn=None)` in `agent_workflows/doctor.py`. For each shell in `shells or completion.SUPPORTED_SHELLS`, check `is_installed_fn(shell)` (default `completion.is_completion_installed`) and skip uninstalled shells without spawning any subprocess. For each installed shell, call `status_fn(shell)` (default `completion.completion_framework_status`), record a structured dict `{"shell", "dropin_dir", "present", "reachable", "detail"}`, and emit a `core.Drift(location="<completion>", rule="doctor.completion-loader-inactive", detail=..., severity="warning", recovery=f"aw completion install --shell {shell}")` only when `status.reachable == completion.REACHABLE_NO`. Emit no drift for `REACHABLE_YES` or `REACHABLE_UNKNOWN`.
  3. Add `completion_checks: List[Dict[str, Any]] = field(default_factory=list)` to `EnvironmentProbeResult` (and its `to_dict()`), and call `probe_completion_loaders()` inside `probe_environment` wrapped in `try/except Exception` so probe errors never break other environment checks. Include `doctor.completion-loader-inactive` in `render_human_report`'s `env_findings` filter, render a `Completion:` summary line (`<shell>: active|inactive|unknown` per checked shell) when `env.completion_checks` is non-empty, and include `"completion_checks": list(report.env.completion_checks)` in `inspect_repo`'s `env` `Evidence` payload for human/JSON/agent fact parity.
  4. Add a `doctor.completion-loader-inactive` branch to `agent_workflows/doctor.py::build_remediation` returning a placeholder-free runnable `command` (`d.recovery` when set, else `"aw completion install"`) and `file_path=None`.
  - Depends on: E-01, E-02
  - Expected outcome: `aw doctor` stays zero-overhead and clean when no drop-in completions are installed, reports active/unknown states without false positives, and emits a structured `warning`-severity `doctor.completion-loader-inactive` finding with actionable remediation when an installed drop-in cannot load.
  - Execution state: performed

### Task group 4: Deterministic tests and documentation sync

- [x] E-04 Add injected unit, CLI, and `aw doctor` test coverage in `tests/test_completion.py` and `tests/test_doctor.py`:
  1. In `tests/test_completion.py`, update `_DropInFixture.setUp` to clear `ZDOTDIR` inside its `mock.patch.dict(os.environ, ...)` scope so ambient `ZDOTDIR` never leaks into fixture runs, and ensure CLI tests (`CompletionInstallCliTests`, `SetupCompletionPromptTests`) do not rely on ambient Zsh/Fish probes. Update `FrameworkStatusTests` to keep the unimplemented-shell `REACHABLE_UNKNOWN` assertion on an unsupported shell (such as `"tcsh"`) and add injected state tables covering Zsh (`in_fpath` + `compinit`, missing `fpath`, missing `compinit`, both missing, malformed flag to `REACHABLE_UNKNOWN`, `ZDOTDIR`, probe failures to `REACHABLE_UNKNOWN`) and Fish (`in fish_complete_path`, absent from `fish_complete_path`, custom `--dir`, probe failures to `REACHABLE_UNKNOWN`).
  2. In `tests/test_completion.py`, extend `RcStanzaTests`, `CompletionEffectivenessMessageTests`, and `RcWriteOfferTests` to verify Zsh and Fish remediation snippets (including Fish's native `set -l` / `set -q XDG_CONFIG_HOME` syntax and custom `--dir` quoting with spaces/metacharacters), fenced install/remove byte-for-byte round trips against fixture `~/.zshrc` and `config.fish`, shell-accurate `"absent"` / `"removed"` detail text, direct fallback sourcing commands for Bash/Zsh/Fish (including Zsh's `fpath=(...) && autoload -Uz compinit && compinit`), shell-specific manual check commands, and every `--enable-loader` branch (non-interactive write on `REACHABLE_NO`, write on `REACHABLE_UNKNOWN` with `present=True`, absent RC warning on `REACHABLE_UNKNOWN` + `--enable-loader`, no-op on `REACHABLE_YES`, refusal on Bash `present=False`, `--dry-run` no-write, idempotent `"already"`, refusal to create absent RC, and default non-consenting `--yes`/non-TTY safety).
  3. In `tests/test_doctor.py`, add tests covering `probe_completion_loaders`, `probe_environment`, `build_remediation` (including the placeholder-free runnable command check), `render_human_report`, and `inspect_repo` (human, `--json`, and `--agent --verbose` severity `"warning"` parity plus `exit_code == 1` on `REACHABLE_NO` vs `exit_code == 0` on `REACHABLE_YES` / `REACHABLE_UNKNOWN` / no drop-in installed) across no-dropin-installed (no subprocess spawned, 0 findings), installed + active (`REACHABLE_YES`, 0 findings), installed + unknown (`REACHABLE_UNKNOWN`, 0 findings), and installed + inactive (`REACHABLE_NO`, 1 `warning` finding with rule `doctor.completion-loader-inactive`). Every test must use isolated fixture directories and injected probes or mocked `subprocess.run` and must never touch real dotfiles or read ambient shell state.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new and existing completion and doctor tests pass deterministically regardless of whether `zsh` or `fish` is installed on the host or what is in the developer's home directory or `ZDOTDIR`.
  - Execution state: performed

- [x] E-05 Update the shell tab-completion documentation in `README.md` to describe Bash, Zsh (`$fpath` and `compinit`), and Fish (`$fish_complete_path`) loader verification during `aw completion install`, the explicit `--enable-loader` opt-in flag (and its no-silent-write default and no-create rule for absent RC files), direct fallback sourcing commands, and the `aw doctor` completion-loader health check. Follow the user-facing prose rule in `AGENTS.md` (no em dashes or en dashes).
  - Depends on: E-02, E-03
  - Expected outcome: `README.md` accurately documents the full Bash/Zsh/Fish loader-check contract, `--enable-loader`, and `aw doctor` integration with zero em or en dashes in the added or edited user-facing prose.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shipped Bash foundation (`26cij-zaw10`, `compinert-01`)**: `agent_workflows/completion.py` already ships `FrameworkStatus`, `REACHABLE_YES`, `REACHABLE_NO`, `REACHABLE_UNKNOWN`, `RC_FENCE_OPEN`, `RC_FENCE_CLOSE`, `find_bash_completion_entry_script`, `probe_bash_completion_loaded`, `rc_path_for_shell`, `_read_rc_text`, `rc_has_our_stanza`, `rc_sources_bash_completion`, `completion_framework_status`, `remediation_snippet`, `install_rc_stanza`, `remove_rc_stanza`, and `_strip_fenced_block`. Non-Bash shells currently short-circuit to `REACHABLE_UNKNOWN` in `agent_workflows/completion.py::completion_framework_status` and return `None` from `rc_path_for_shell`.
- **Single CLI reporter and consent gate**: `agent_workflows/cli.py::_report_completion_effectiveness` is shared by both `agent_workflows/cli.py::_run_completion_install` (`offer_rc_write=True`) and `agent_workflows/cli.py::_configure_completion` (`offer_rc_write=False`). `agent_workflows/cli.py::_offer_rc_stanza_write` and `_offer_rc_stanza_removal` enforce the no-silent-write contract: default-NO TTY prompts, `--yes` never consents, non-TTY never writes, and absent RC files are never created.
- **Parser vocabulary and completion introspection**: `agent_workflows/cli.py::_build_parser_impl` (invoked by `_build_parser`) defines `p_completion` with shared flags (`--shell`, `--dir`, `--dry-run`). Adding `--enable-loader` to `p_completion` automatically propagates it to `agent_workflows/completion.py::introspect_cli_tree`, `complete_query`, and all three generated completion scripts.
- **Doctor architecture and severity contract**:
  - `agent_workflows/doctor.py::probe_environment` aggregates host and workspace environment checks (`doctor.version-*`, `doctor.layout-split-brain`, `doctor.stale-build`, `doctor.pypi-update-available`, `doctor.companion-stray-target-records`, `doctor.setup-needed`).
  - `agent_workflows/check_engine.py::RULE_REGISTRY` registers canonical rule severities (`"error"`, `"warning"`, `"info"`), verified by `tests/test_severity_tier_contract.py`.
  - `agent_workflows/artifact_core.py::drift_exit_code` returns `0` only when every finding has `severity == "info"` and `1` for `"warning"` or `"error"`.
  - `tests/test_doctor.py::DoctorRemediationTests.test_remediation_family_guard` enforces that every non-`None` `Remediation.command` from `doctor.build_remediation` is directly runnable with no `<...>` placeholders.
  - `conftest.py` unconditionally isolates `AW_HOME`, `XDG_CONFIG_HOME`, and `XDG_DATA_HOME` (XDG Base Directory paths) to a fresh empty temp sandbox around every pytest test, so `is_completion_installed` returns `False` by default in existing doctor tests unless a test installs a fixture drop-in.
- **Test policy**: `GEMINI.md` forbids code-pinning tests (`inspect`, `ast`, regex over production source). Tests must assert observable behavior, outputs, exit codes, and filesystem side effects, and must never read ambient shell state (`FrameworkStatusTests` contract in `tests/test_completion.py`).

## Findings

| ID | Area | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/completion.py` | `completion_framework_status` and `rc_path_for_shell` only implement Bash; Zsh and Fish always return `REACHABLE_UNKNOWN` and `None` respectively. | E-01 adds `probe_zsh_completion_loaded`, `probe_fish_completion_loaded`, Zsh/Fish RC paths (`ZDOTDIR/.zshrc`, `config.fish`), advisory RC readers, and per-shell snippets while preserving Bash defaults. |
| F-02 | `agent_workflows/completion.py` | `remediation_snippet`, `install_rc_stanza`, and `remove_rc_stanza` hardcode Bash stanza text and wording (`"bash-completion stanza"`, `"startup files bash reads"`). | E-01 adds `shell="bash"` (and `shell=None` on `remove_rc_stanza`) and `completion_dir=None` optional parameters so Bash callers remain unchanged while Zsh and Fish use shell-native guarded stanzas inside the same `RC_FENCE_OPEN` / `RC_FENCE_CLOSE` markers and shell-accurate detail wording. |
| F-03 | `agent_workflows/cli.py` | `_report_completion_effectiveness` hardcodes Bash messaging (`"the bash-completion framework"`, `complete -p aw`) and omits direct fallback activation commands (Bash `source <dir>/aw` / `source <(aw completion bash)`, Zsh `fpath=(<dir> $fpath) && autoload -Uz compinit && compinit`, Fish `aw completion fish \| source`). | E-02 makes `_report_completion_effectiveness`, `_offer_rc_stanza_write`, and `_offer_rc_stanza_removal` shell-aware and prints the direct fallback command whenever a loader is missing or inactive. |
| F-04 | `agent_workflows/cli.py` | `p_completion` has no explicit opt-in flag (`--enable-loader`) to apply the loader stanza non-interactively; users automating setups cannot opt in without a TTY. | E-02 adds `--enable-loader` to `p_completion` with explicit consent semantics while keeping `--yes` and default runs non-mutating on RC files. |
| F-05 | `agent_workflows/doctor.py` & `check_engine.py` | `aw doctor` performs no completion-loader health check; an installed drop-in whose shell loader is inactive goes unreported. | E-03 adds `probe_completion_loaders` to `probe_environment` (zero subprocesses when no drop-in is installed), registers `doctor.completion-loader-inactive` (`warning`), and updates human/JSON/agent outputs and `build_remediation`. |
| F-06 | `tests/test_completion.py` | `FrameworkStatusTests.test_framework_status_and_predicates` currently asserts `"zsh"` and `"fish"` report `REACHABLE_UNKNOWN` as unimplemented shells. | E-04 updates that assertion to use an unsupported shell (`"tcsh"`) and replaces it with injected Zsh and Fish state tables. |

## Proposed changes (ordered, validatable)

### Architecture and decision flow

The four modified production modules form one pipeline: `agent_workflows/completion.py` owns shell probes, RC path resolution, and fenced stanza operations; `agent_workflows/cli.py` consumes them during `aw completion install|uninstall`; `agent_workflows/doctor.py` consumes them during `probe_environment` and emits rules registered in `agent_workflows/check_engine.py`.

```mermaid
flowchart LR
    C["completion.py (probes, RC paths, snippets, stanzas)"]
    CLI["cli.py (aw completion install/uninstall, --enable-loader)"]
    DOC["doctor.py (probe_completion_loaders, render, remediation)"]
    CHK["check_engine.py (RULE_REGISTRY: doctor.completion-loader-inactive)"]
    CLI --> C
    DOC --> C
    DOC --> CHK
```

During `aw completion install`, after writing the drop-in files, `_report_completion_effectiveness` branches on `FrameworkStatus` and `--enable-loader` as follows:

```mermaid
flowchart TD
    S["Run completion_framework_status(shell, completion_dir)"] --> R{"reachable?"}
    R -->|yes| OK["Print OK and restart-shell tip; no RC edit"]
    R -->|unknown| U0["Print OK + warn could not verify + manual_check_command"]
    U0 --> U1{"--enable-loader and present and rc_path?"}
    U1 -->|no| U2["No RC edit"]
    U1 -->|yes| W["install_rc_stanza(consent=True, dry_run)"]
    R -->|no| P{"present?"}
    P -->|no| PKG["Print WARN install OS package + fallback_sourcing_command; no RC edit"]
    P -->|yes| H{"rc_has_stanza?"}
    H -->|yes| AL["Print OK RC already carries stanza; no RC edit"]
    H -->|no| SN["Print WARN + remediation_snippet + fallback_sourcing_command"]
    SN --> EL{"--enable-loader and rc_path?"}
    EL -->|yes| W
    EL -->|no| TTY{"Interactive TTY and not --yes and not --dry-run?"}
    TTY -->|yes| PR["Prompt [y/N]; write only on y/yes"]
    TTY -->|no| SK["Print SKIP; no RC edit"]
```

### 1. `agent_workflows/completion.py` (E-01)

1. **Path normalization helper**: Add a small internal helper `_norm_dir(path)` that expands `~`, resolves symlinks where possible (`os.path.realpath` after `os.path.expanduser`, falling back to `os.path.normpath`), and strips trailing slashes so `$FPATH` and `$fish_complete_path` membership comparisons do not fail on symlinked homes or trailing slashes.
2. **Zsh loader probe (`probe_zsh_completion_loaded`)**:
   - Signature: `probe_zsh_completion_loaded(completion_dir: Path, timeout: float = _PROBE_TIMEOUT_SECONDS) -> Tuple[str, str]`.
   - Runs `["zsh", "-ic", 'printf "__AW_ZSH_PROBE__=%s|%s\\n" "${+_comps}" "${FPATH-}"']` with `stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout`.
   - Scans `proc.stdout.splitlines()` in reverse for the last line beginning with `"__AW_ZSH_PROBE__="` to ignore any interactive login banner or message-of-the-day output.
   - Splits on `"|"` (maxsplit 1). If `flag` is not `"0"` or `"1"`, return `(REACHABLE_UNKNOWN, <malformed probe output>)` rather than a confident negative. Otherwise compute `compinit_loaded = (flag == "1")` and `fpath_entries = [p for p in raw_fpath.split(":") if p]`.
   - Returns:
     - `(REACHABLE_YES, f"{completion_dir} is in $fpath and compinit is loaded")` when both hold.
     - `(REACHABLE_NO, <specific missing prerequisite>)` when `completion_dir` is absent from `$fpath`, `compinit` is not loaded, or both.
     - `(REACHABLE_UNKNOWN, <reason>)` on `FileNotFoundError`, `subprocess.TimeoutExpired`, `OSError`, nonzero return code, missing probe marker, or unexpected `flag` value.
3. **Fish loader probe (`probe_fish_completion_loaded`)**:
   - Signature: `probe_fish_completion_loaded(completion_dir: Path, timeout: float = _PROBE_TIMEOUT_SECONDS) -> Tuple[str, str]`.
   - Runs `["fish", "-ic", 'printf "__AW_FISH_PROBE__=%s\\n" (string join ":" -- $fish_complete_path)']` with `stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout`.
   - Scans `proc.stdout.splitlines()` in reverse for the last line beginning with `"__AW_FISH_PROBE__="`.
   - Splits paths on `":"`, normalizes each entry and `completion_dir`, and checks membership.
   - Returns `(REACHABLE_YES, ...)` when present, `(REACHABLE_NO, ...)` when absent, and `(REACHABLE_UNKNOWN, ...)` on `FileNotFoundError`, timeout, `OSError`, nonzero exit, or missing probe marker.
4. **RC path resolution (`rc_path_for_shell`)**:
   - `"bash"`: `_shell_home() / ".bashrc"` (unchanged).
   - `"zsh"`: `Path(os.environ["ZDOTDIR"]).expanduser() / ".zshrc"` when `os.environ.get("ZDOTDIR")` is non-empty, else `_shell_home() / ".zshrc"`.
   - `"fish"`: `Path(os.environ["XDG_CONFIG_HOME"]).expanduser() / "fish" / "config.fish"` when `os.environ.get("XDG_CONFIG_HOME")` is non-empty, else `_shell_home() / ".config" / "fish" / "config.fish"`.
   - Any other value: `None`.
5. **Advisory RC readers**:
   - `rc_sources_zsh_completion(text: Optional[str], completion_dir: Optional[Path] = None) -> bool`: True when `text` contains `RC_FENCE_OPEN`, `"zsh/site-functions"`, or `str(completion_dir)` (when supplied).
   - `rc_sources_fish_completion(text: Optional[str], completion_dir: Optional[Path] = None) -> bool`: True when `text` contains `RC_FENCE_OPEN`, `"fish_complete_path"`, `"fish/completions"`, or `str(completion_dir)` (when supplied).
6. **`completion_framework_status` extension**:
   - Add keyword parameter `completion_dir: Optional[Path] = None`.
   - For `"bash"`: unchanged behavior (entry-script lookup, probe when present, RC read).
   - For `"zsh"`: resolve `target_dir = Path(completion_dir).expanduser() if completion_dir is not None else resolve_completion_dir("zsh")`, `resolved_rc = rc_path if rc_path is not None else rc_path_for_shell("zsh")`, read `rc_text`, call `(probe or (lambda: probe_zsh_completion_loaded(target_dir)))()`, and return `FrameworkStatus(shell="zsh", present=True, entry_script=None, reachable=verdict, rc_sources_it=rc_sources_zsh_completion(rc_text, target_dir), rc_path=resolved_rc if rc_text is not None else None, rc_has_stanza=rc_has_our_stanza(rc_text), detail=detail)`.
   - For `"fish"`: same structure using `resolve_completion_dir("fish")`, `probe_fish_completion_loaded`, and `rc_sources_fish_completion`.
   - For any unsupported shell: return `FrameworkStatus(shell=shell, present=True, reachable=REACHABLE_UNKNOWN, detail=f"no {shell} completion-framework check is implemented; {shell} loads completions by its own rules")`.
7. **Per-shell snippets, fallback commands, manual checks, and RC stanza helpers**:
   - `remediation_snippet(shell: str = "bash", *, fenced: bool = False, completion_dir: Optional[Path] = None) -> str`:
     - Treat `completion_dir` as the default XDG location when `completion_dir is None` or `_norm_dir(completion_dir) == _norm_dir(resolve_completion_dir(shell))`; otherwise treat it as an explicit custom directory.
     - `"bash"`: returns existing `_RC_STANZA_BODY` (unchanged).
     - `"zsh"`: emits a guarded, idempotent stanza using `typeset -U fpath`, setting `_aw_zsh_dir="${XDG_DATA_HOME:-$HOME/.local/share}/zsh/site-functions"` for the default directory (or `shlex.quote(str(completion_dir))` for a custom directory), checking `if [ -d "$_aw_zsh_dir" ]; then fpath=("$_aw_zsh_dir" $fpath); fi`, unsetting `_aw_zsh_dir`, and running `autoload -Uz compinit && compinit` so the appended stanza activates even if an earlier `compinit` ran above it in `.zshrc`.
     - `"fish"`: emits valid Fish syntax (never POSIX `${VAR:-default}` or `VAR=val`). For the default directory, sets `set -l _aw_fish_dir "$HOME/.config/fish/completions"` and overrides via `if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"; set _aw_fish_dir "$XDG_CONFIG_HOME/fish/completions"; end`. For a custom directory, sets `set -l _aw_fish_dir {_fish_word(str(completion_dir))}` (reusing `agent_workflows/completion.py::_fish_word`, not `shlex.quote`). Appends via `if test -d "$_aw_fish_dir"; and not contains -- "$_aw_fish_dir" $fish_complete_path; set -gp fish_complete_path "$_aw_fish_dir"; end`.
     - Unsupported shell: raises `CompletionInstallError` (consistent with `resolve_completion_dir` and `generate`).
     - Wraps in `RC_FENCE_OPEN` / `RC_FENCE_CLOSE` when `fenced=True`.
   - `fallback_sourcing_command(shell: str, completion_dir: Optional[Path] = None) -> str`:
     - Resolve `target_dir = Path(completion_dir).expanduser() if completion_dir is not None else resolve_completion_dir(shell)`.
     - `"bash"`: `f"source {shlex.quote(str(target_dir / 'aw'))}  # or: source <(aw completion bash)"`.
     - `"zsh"`: `f"fpath=({shlex.quote(str(target_dir))} $fpath) && autoload -Uz compinit && compinit"` (because `agent_workflows/completion.py::generate_zsh_completion` emits a `#compdef` autoload file that executes `_aw_completion "$@"` at top level, so `source <(aw completion zsh)` does not bind `aw` completion, whereas adding `target_dir` to `$fpath` and running `compinit` loads both `_aw` and `_aw-profile` immediately).
     - `"fish"`: `"aw completion fish | source"`.
     - Unsupported shell: raises `CompletionInstallError`.
   - `manual_check_command(shell: str) -> str`:
     - `"bash"`: `"bash -ic 'complete -p aw'"`.
     - `"zsh"`: `"zsh -ic 'whence -v _aw'"`.
     - `"fish"`: `"fish -ic 'complete -C \"aw \"'"`.
     - Unsupported shell: safe fallback `f"{shell} -ic 'complete -p aw'"` so diagnostics never crash on an unrecognized shell label.
   - `install_rc_stanza(rc_path: Path, *, consent: bool, dry_run: bool = False, shell: str = "bash", completion_dir: Optional[Path] = None)` and `remove_rc_stanza(rc_path: Path, *, dry_run: bool = False, shell: Optional[str] = None)`:
     - `install_rc_stanza` uses `remediation_snippet(shell=shell, fenced=True, completion_dir=completion_dir)`, generalizes the `"absent"` detail message to name `{shell}` (`f"creating it can change which startup files {shell} reads"` instead of hardcoding `"bash"`), and phrases the `"written"` detail for the target shell (`"appended the fenced bash-completion stanza..."` for `"bash"` and `f"appended the fenced {shell} completion stanza..."` for `"zsh"` / `"fish"`).
     - `remove_rc_stanza` keeps `shell: Optional[str] = None` and phrases `"removed"` as `"removed the fenced bash-completion stanza..."` when `shell == "bash"`, `f"removed the fenced {shell} completion stanza..."` when `shell in ("zsh", "fish")`, and `"removed the fenced completion stanza..."` when `shell is None` (preserving `"removed the fenced"` intact so existing assertions pass).
     - Both preserve atomic write-and-replace and never create an absent RC file.

### 2. `agent_workflows/cli.py` (E-02)

1. **`p_completion` flag**: Add `--enable-loader` (`action="store_true"`, `default=False`) to `p_completion` in `agent_workflows/cli.py::_build_parser_impl` (invoked by `_build_parser`), with clear help text explaining that it explicitly opts into appending the fenced loader stanza to the shell's RC file during `aw completion install` (without creating an absent RC file).
2. **`_run_completion_install`**: Read `enable_loader = bool(getattr(args, "enable_loader", False))` and pass it to `_report_completion_effectiveness`.
3. **`_report_completion_effectiveness`**:
   - Pass `completion_dir=Path(installed_in)` to `completion.completion_framework_status(shell, completion_dir=Path(installed_in))`.
   - Resolve `rc_path = getattr(status, "rc_path", None) or _completion.rc_path_for_shell(shell)` before branching on `verdict`, so `--enable-loader` on an absent RC file still reaches `install_rc_stanza` and emits the `"absent"` warning instead of silently skipping.
   - In `REACHABLE_YES`: preserve existing `ok` and restart-shell `Next` line; if `enable_loader` was passed, add a concise `ok` note that the shell loader is already active and no RC edit is needed.
   - In `REACHABLE_UNKNOWN`: print `ok` for the drop-in files and `warn` citing `status.detail` and `completion.manual_check_command(shell)`. If `enable_loader` is True and `getattr(status, "present", False)` is True and `rc_path` is not None, apply `_apply_explicit_rc_stanza_write(term, shell, rc_path=rc_path, dry_run=dry_run, completion_dir=Path(installed_in))` (which calls `install_rc_stanza(..., consent=True, dry_run=dry_run, shell=shell, completion_dir=...)` without prompting).
   - In `REACHABLE_NO` with `not status.present` (Bash OS package missing): preserve existing Bash package-install warning, also print `completion.fallback_sourcing_command(shell, Path(installed_in))`, and do not edit any RC file even if `enable_loader` is True.
   - In `REACHABLE_NO` with `status.present`:
     - Print shell-accurate warning: preserve the existing Bash warning text verbatim; for Zsh explain that `$fpath` / `compinit` is not configured in interactive Zsh (`status.detail`) and restarting Zsh will not load `_aw`; for Fish explain that `$fish_complete_path` does not include `installed_in` (`status.detail`) and restarting Fish will not load `aw.fish`.
     - If `rc_has_stanza`: print `ok` that `rc_path` already carries the agent-workflows completion stanza and return `{"action": "already"}`.
     - Print `completion.remediation_snippet(shell=shell, completion_dir=Path(installed_in))` and the direct fallback line from `completion.fallback_sourcing_command(shell, Path(installed_in))`.
     - If `enable_loader` is True and `rc_path` is not None: call `completion.install_rc_stanza(Path(rc_path), consent=True, dry_run=dry_run, shell=shell, completion_dir=Path(installed_in))` and report the outcome (`written`, `already`, `absent`, or `failed`), respecting `dry_run`.
     - Else if `not dry_run and offer_rc_write and rc_path is not None`: call `_offer_rc_stanza_write(term, shell, rc_path=rc_path, assume_yes=assume_yes, completion_dir=Path(installed_in))`.
4. **`_offer_rc_stanza_write` and `_offer_rc_stanza_removal`**: Pass `shell` and `completion_dir` to `install_rc_stanza` and `shell` to `remove_rc_stanza`; replace Bash-only wording in the removal prompt and skip messages with shell-aware wording so Zsh (`~/.zshrc`) and Fish (`config.fish`) are named accurately.

### 3. `agent_workflows/doctor.py` and `agent_workflows/check_engine.py` (E-03)

1. **`agent_workflows/check_engine.py`**: Add `"doctor.completion-loader-inactive": RuleSpec("warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")` to `RULE_REGISTRY`.
2. **`agent_workflows/doctor.py::probe_completion_loaders`**:
   - Signature: `probe_completion_loaders(*, shells: Optional[Sequence[str]] = None, is_installed_fn: Optional[Callable[[str], bool]] = None, status_fn: Optional[Callable[[str], Any]] = None) -> Tuple[List[Dict[str, Any]], List[core.Drift]]`.
   - For each `shell` in `shells or completion.SUPPORTED_SHELLS`:
     - If not `(is_installed_fn or completion.is_completion_installed)(shell)`: continue (zero subprocess cost).
     - Query `status = (status_fn or completion.completion_framework_status)(shell)`.
     - Record `{"shell": shell, "dropin_dir": str(completion.resolve_completion_dir(shell)), "present": bool(status.present), "reachable": str(status.reachable), "detail": str(status.detail)}`.
     - If `status.reachable == completion.REACHABLE_NO`:
       - Build clear `detail` naming `shell`, the drop-in directory, and the exact reason (`status.detail`).
       - Append `core.Drift(location="<completion>", rule="doctor.completion-loader-inactive", detail=detail, severity="warning", recovery=f"aw completion install --shell {shell}")`.
3. **Wire into `EnvironmentProbeResult`, `probe_environment`, `render_human_report`, `inspect_repo`, and `build_remediation`**:
   - Store `completion_checks` on `EnvironmentProbeResult` and include it in `EnvironmentProbeResult.to_dict()` and `inspect_repo`'s `env` `Evidence`.
   - Call `probe_completion_loaders()` in `probe_environment` inside `try/except Exception`.
   - Include `d.rule == "doctor.completion-loader-inactive"` in `render_human_report`'s `env_findings` count and print a `Completion:` line under `Environment & Framework` whenever `env.completion_checks` is non-empty, summarizing each entry as `<shell>: active` (`yes`), `<shell>: inactive` (`no`), or `<shell>: unknown` (`unknown`) joined by `", "`.
   - In `build_remediation`, handle `rule == "doctor.completion-loader-inactive"` with `command = d.recovery if (d.recovery and "<" not in d.recovery and ">" not in d.recovery) else "aw completion install"`, `file_path = None`, and clear summary/detailed fix text mentioning `--enable-loader`.

### 4. Tests and `README.md` (E-04, E-05)

- Follow `tests/test_completion.py` and `tests/test_doctor.py` conventions: table-driven behavior assertions, isolated temporary `HOME`/`XDG_DATA_HOME`/`XDG_CONFIG_HOME` fixtures with `ZDOTDIR` cleared in `_DropInFixture.setUp`, injected probes or patched `subprocess.run`, byte-level comparisons proving non-consenting paths never alter dotfiles, and zero ambient-shell reads.
- Update `README.md` tab-completion prose with no em dashes or en dashes.

## Deferred / out of scope (with reason)

- **Bash loader detection and interactive `~/.bashrc` stanza**: Already shipped in executed plan `26cij-zaw10` (`compinert-01`); preserved and extended rather than reimplemented.
  - Carrier-Evidence: .aw/records/plans/executed/20260912-compinert-01-26cij-zaw10-report-and-remediate-a-completion-install-that-cannot-take-e.ipd.md
- **Modifying `aw completion status` output schema**: Deliberate non-goal; neither backlog item `95buq-cuk76` nor the operator scope requests changing `aw completion status`, which remains focused on drop-in staleness and notice-stamp state.
  - Carrier-Declined: deliberate non-goal outside `95buq-cuk76` scope; no follow-up work is owed.
- **Creating absent RC files (`~/.bashrc`, `~/.zshrc`, `config.fish`)**: Deliberate safety exclusion; creating a missing startup file can alter which login and interactive files a shell sources (`26cij-zaw10` design invariant).
  - Carrier-Declined: permanent safety invariant, not deferred work.
- **Adding loader RC editing to `aw setup` or `aw install`**: Deliberate safety exclusion; `_configure_completion` keeps `offer_rc_write=False` and `enable_loader=False` so repository setup never edits shell RC files.
  - Carrier-Declined: permanent safety invariant, not deferred work.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements or tests one of the four remaining deliverables of `95buq-cuk76` (Zsh/Fish loader detection, shell-aware diagnostics with fallbacks, `--enable-loader` opt-in flag, `aw doctor` health check, and user docs).
- Under-scope: none. Every unimplemented item in `95buq-cuk76` is covered by `E-01` through `E-05`, and every `E-*` item has a matching `V-*` verification step with concrete evidence demands.

## Required tests / validation

1. Targeted completion and doctor suites:
   - `python3 -m pytest tests/test_completion.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_severity_tier_contract.py`
2. Full routine test suite (run bare per `GEMINI.md`, without `-n0`, extra `-q`, or `-p no:randomly`):
   - `python3 -m pytest`
3. Type check and local leak hygiene:
   - `python3 -m mypy agent_workflows`
   - `aw check-local-leaks . --agent`
4. Prose check on `README.md` diff confirming zero em dashes (`U+2014`) or en dashes (`U+2013`) in edited user-facing lines.

## Spec / documentation sync

- `README.md` (updated in `E-05`): document Zsh and Fish completion-loader checks, direct fallback sourcing commands, `--enable-loader`, and `aw doctor` completion-loader health checks.
- No standalone specification governs `95buq-cuk76`; this plan graduates directly from backlog item `95buq-cuk76`.

## Open questions

### OQ-01: Should `--enable-loader` apply the guarded RC stanza when `status.present` is True and the shell probe returns `REACHABLE_UNKNOWN`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved to YES (only when `status.present` is True and the RC file already exists). When a user explicitly passes `--enable-loader`, they have directly opted into appending the idempotent, guarded stanza (for example in a container or provisioning script where `zsh` is not yet on `PATH` or an interactive probe timed out). When `status.present` is False (Bash with no system `bash-completion` package), `--enable-loader` refuses to write because there is nothing on disk to source, and when the RC file is absent, `install_rc_stanza` still refuses to create it.

### OQ-02: Should `doctor.completion-loader-inactive` use `warning` severity (exit 1 when an installed drop-in is inactive) and skip uninstalled shells?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (`agent_workflows/check_engine.py::RULE_REGISTRY`, `agent_workflows/doctor.py::probe_environment`, `tests/test_severity_tier_contract.py`, and `conftest.py`). Backlog item `95buq-cuk76` explicitly specifies surfacing a warning when installed drop-ins exist but the shell loader is absent. Registering `doctor.completion-loader-inactive` with canonical `"warning"` severity matches `doctor.companion-stray-target-records`, preserves `"warning"` in `--agent --verbose` and `--json` diagnostics, and skips uninstalled shells with zero subprocess calls so repositories without installed drop-ins (including all pytest runs under `conftest.py`'s XDG sandbox) stay clean with exit 0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual command output from `python3 -m pytest tests/test_completion.py -k "FrameworkStatusTests or RcStanzaTests"` demonstrating passing tests for Bash, Zsh (`$fpath` + `compinit`, `ZDOTDIR`, probe failures to `REACHABLE_UNKNOWN`), and Fish (`$fish_complete_path`, probe failures to `REACHABLE_UNKNOWN`), plus per-shell `remediation_snippet`, `fallback_sourcing_command`, `manual_check_command`, and byte-identical `install_rc_stanza` / `remove_rc_stanza` round trips.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_completion.py -k "FrameworkStatusTests or RcStanzaTests"
    .......                                                                  [100%]
    NOTE: 39 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 1.92s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual command output from `python3 -m pytest tests/test_completion.py -k "CompletionEffectivenessMessageTests or RcWriteOfferTests or CompletionInstallCliTests or SetupCompletionPromptTests"` plus an observed CLI `--help` excerpt from `python3 -m agent_workflows completion --help` showing `--enable-loader` registered on `p_completion` (produced by `agent_workflows/cli.py::_build_parser_impl`, invoked by `_build_parser`, modified in E-02) and confirming non-reachable Zsh/Fish warnings, direct fallback commands, `--enable-loader` opt-in behavior (including absent-RC warning on `REACHABLE_UNKNOWN`), and non-consenting safety (`--yes`, non-TTY, `--dry-run`, absent RC).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_completion.py -k "CompletionEffectivenessMessageTests or RcWriteOfferTests or CompletionInstallCliTests or SetupCompletionPromptTests"
    .........                                                                [100%]
    NOTE: 37 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 3.44s

    $ python3 -m agent_workflows completion --help  (excerpt)
      --dry-run             Show the drop-in paths that would be written/removed
                            without touching the filesystem.
      --enable-loader       Explicitly opt into appending the fenced shell-loader
                            stanza to the shell's RC file during `aw completion
                            install` without requiring an interactive TTY prompt
                            (never creates an absent RC file).
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual command output from `python3 -m pytest tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_severity_tier_contract.py` demonstrating that `doctor.completion-loader-inactive` is registered with `"warning"` severity in `agent_workflows/check_engine.py::RULE_REGISTRY`, `doctor.probe_completion_loaders` emits zero findings and spawns zero probes when no drop-in is installed, emits no finding (`exit_code == 0`) for `REACHABLE_YES` / `REACHABLE_UNKNOWN`, emits one `"warning"` finding (`exit_code == 1`) with runnable placeholder-free remediation for `REACHABLE_NO`, renders the `Completion:` status line in `render_human_report`, and preserves fact parity across human, `--json`, and `--agent --verbose` outputs.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_severity_tier_contract.py
    .........................................................                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    57 passed in 3.54s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual command output from the full routine test suite `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check-local-leaks . --agent`, confirming zero new test failures, clean type check, and clean leak scan, and confirm that `_DropInFixture.setUp` clears `ZDOTDIR` and every new test in `tests/test_completion.py` and `tests/test_doctor.py` uses isolated fixture homes and injected/mocked probes (no ambient shell reads or real dotfile touches).
  - Observed evidence:
    Verified `_DropInFixture.setUp` pops `ZDOTDIR` inside its patched environment, `CompletionInstallCliTests` and `SetupCompletionPromptTests` patch `completion.completion_framework_status`, and every new test in `tests/test_completion.py` and `tests/test_doctor.py` uses isolated temp HOME/XDG directories with injected probes or mocked `subprocess.run`.
    ```text
    $ python3 -m pytest tests/test_completion.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_severity_tier_contract.py
    102 passed in 4.63s

    $ aw suite
    NOTE: 9386 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3917 passed, 1 skipped, 11 warnings in 77.99s (0:01:17)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 236 source files

    $ aw check-local-leaks . --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11460,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste `git diff -- README.md` showing accurate documentation of Bash/Zsh/Fish loader checks, `--enable-loader`, direct fallback sourcing commands, and `aw doctor` completion-loader health checks, plus command output confirming zero em dashes (`\u2014`) or en dashes (`\u2013`) in added `README.md` lines.
  - Observed evidence:
    ```diff
    diff --git a/README.md b/README.md
    index 15e19d9a0..cd3108b93 100644
    --- a/README.md
    +++ b/README.md
    @@ -69,15 +69,17 @@ Set ids, run ids, and the status words valid for each artifact type).
     One command installs it:

     ```bash
    -aw completion install          # detects your shell from $SHELL
    +aw completion install                         # detects your shell from $SHELL
     aw completion install --shell zsh --dry-run   # preview the exact paths first
    -aw completion status           # check if installed script is current or stale
    -aw completion uninstall        # remove it again
    +aw completion install --enable-loader         # opt into appending the fenced loader stanza
    +aw completion status                          # check if installed script is current or stale
    +aw completion uninstall                       # remove it again
     ```

    -This writes a single drop-in file into the directory your shell already auto-discovers, so it
    -**never silently edits `~/.bashrc`, `~/.zshrc`, or `config.fish`** (the one exception is described
    -below, and it only ever happens if you answer yes to a prompt):
    +This writes a single drop-in file into the directory your shell auto-discovers, so by default it
    +**never silently edits `~/.bashrc`, `~/.zshrc`, or `config.fish`**. An RC file is edited only if
    +you pass `--enable-loader` explicitly or answer yes to the interactive prompt during
    +`aw completion install`, and `aw` never creates an absent RC file:
    ```
    (Full diff covers Bash/Zsh/Fish loader verification, `--enable-loader`, manual check commands for Bash/Zsh/Fish, `aw doctor` `doctor.completion-loader-inactive` check, and direct fallback commands for Bash/Zsh/Fish.)
    ```text
    $ python3 -c '...check U+2014 and U+2013 in git diff -U0 -- README.md...'
    added_lines=46 em_or_en_dashes=0
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Confirm all blocking open questions are resolved before implementation; work in an isolated git worktree, never directly on `main`.
2. Commit only files changed for this plan, scoped to `Scope-Paths` (justifying any necessary out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` at finalize), using `aw commit 76hej-wix53 -- <paths>` (never raw `git commit`, `git add -A`, or `git push`).
3. Never write to the real `~/.bashrc`, `~/.zshrc`, or `~/.config/fish/config.fish` while building or validating; use temporary fixture directories (with `ZDOTDIR` cleared) and injected probes or mocked `subprocess.run`.
4. Run the routine suite bare (`python3 -m pytest`) without `-n0`, extra `-q`, or `-p no:randomly`, and paste actual runner output into every `V-*` `Observed evidence` block (never claim success not observed).
5. This plan must be finalized via `aw ipd finalize` (never via a hand-rolled `git mv` to `.aw/records/plans/executed/`) once `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item carries concrete pasted evidence. When executing inside a managed runner worker lane (`AW_EXECUTION_ROLE=worker`), leave finalization to the runner/driver; when executing directly outside a managed worker lane, run `aw ipd finalize`.

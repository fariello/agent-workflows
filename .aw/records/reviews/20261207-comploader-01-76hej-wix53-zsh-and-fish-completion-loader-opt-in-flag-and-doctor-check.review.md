---
subject: 76hej-wix53
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/76hej-wix53.jsonl; use `aw show 76hej-wix53`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 76hej-wix53

## Subject-Path

.aw/records/plans/pending/20261207-comploader-01-76hej-wix53-zsh-and-fish-completion-loader-opt-in-flag-and-doctor-check.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`). All cited production modules (`agent_workflows/completion.py`, `agent_workflows/cli.py`, `agent_workflows/doctor.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_core.py`), tests (`tests/test_completion.py`, `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, `tests/test_severity_tier_contract.py`, `tests/test_work_gate_severity.py`, `tests/test_drift_rule_registration.py`, `conftest.py`), documentation (`README.md`), backlog item `95buq-cuk76`, and executed plan `26cij-zaw10` were verified directly from repository files. Six findings (`PR-001`..`PR-006`) were identified—all with `Low` overall remediation risk—and fixed in place across the plan. Zero human open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-01`..`E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Used non-working Zsh fallback `source <(aw completion zsh)`, omitted Fish XDG/quoting syntax and Bash fallback `shlex.quote`, mismatched `remove_rc_stanza` default (`shell=None` vs `shell="bash"`), omitted `ZDOTDIR` cleanup in `_DropInFixture`, omitted `rc_path` resolution before `REACHABLE_UNKNOWN`, omitted `Completion:` line format, omitted class name on `test_remediation_family_guard`, and left `XDG` unexpanded | Fixes Zsh fallback to `fpath=(...) && autoload -Uz compinit && compinit`, specifies valid Fish `set -l`/`set -q`/`_fish_word` syntax and `shlex.quote` quoting, reconciles `remove_rc_stanza(shell=None)` and `install_rc_stanza` absent-RC wording, requires `ZDOTDIR` scrub in `_DropInFixture`, specifies `rc_path` resolution before `REACHABLE_UNKNOWN`, specifies `Completion:` rendering and exit-code checks, fixes symbol citations, and expands `XDG` and `MOTD` | Checks P, R1, R2, R3, R4 (`PR-001`..`PR-006`) and Technical writing standard Requirements 1, 2, 4, 5, 11 |
| `## Proposed changes (ordered, validatable)` Mermaid `flowchart TD` | Branched `REACHABLE_UNKNOWN` directly to `install_rc_stanza` when `--enable-loader and present?` was `yes`, skipping the `OK + warn` message required by the text | Routes `REACHABLE_UNKNOWN` through `Print OK + warn could not verify + manual_check_command` before branching on `--enable-loader and present and rc_path?` | Technical writing standard Requirement 12(d) (`PR-006`) |
| `## Approval and execution gate` | Item 5 forbade finalizing or moving to `executed/` without stating conditional runner/executor ownership or prohibiting hand-rolled `git mv`; lacked resolved-OQ precondition and `--scope-reason`/`--scope-ack` wording | States resolved-OQ precondition, scope-fence justification convention, and unconditional `aw ipd finalize` obligation with conditional runner/executor ownership (`AW_EXECUTION_ROLE=worker`) | Check R2 / S7 execution-contract rule (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/76hej-wix53.jsonl` (`plan_role: child`, `order: 1`, `set: comploader`, `from_backlog: 95buq-cuk76`, `blocks_release: next`, `item_dependencies: none`, 7 `scope_paths`), 5 E-items across 4 task groups, and all 7 target files in the repository.
1. Yes: adds a new public CLI option `--enable-loader` on `aw completion`, adds `doctor.completion-loader-inactive` to `RULE_REGISTRY`, adds `completion_checks` to `EnvironmentProbeResult` / `aw doctor` outputs, and extends public functions in `agent_workflows/completion.py`.
2. No: does not touch leak-sanitizer, commit-helper, commit-lock, worktree-isolation, merge, or sandbox-guard modules (dotfile write safety in `completion.py` and `cli.py` is reviewed in full under Step R3).
3. No: 5 focused E-items across 4 task groups and 7 scope paths covering one cohesive feature (completion loader detection, CLI opt-in flag, `aw doctor` health check, tests, and `README.md`).
4. Yes: `scope_paths` declares all 7 modified files (`agent_workflows/completion.py`, `agent_workflows/cli.py`, `agent_workflows/doctor.py`, `agent_workflows/check_engine.py`, `tests/test_completion.py`, `tests/test_doctor.py`, `README.md`).
5. Yes: an error in `install_rc_stanza` / `remove_rc_stanza` or shell quoting could corrupt or silently modify a user's `~/.zshrc` or `config.fish`, and an error in `doctor.py` could spawn slow interactive shells or trigger false-positive exit-1 findings in `aw doctor`.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/completion.py` (`generate_bash_completion`, `generate_zsh_completion`, `generate_fish_completion`, `_fish_word`, `_shell_home`, `resolve_completion_dir`, `is_completion_installed`, `FrameworkStatus`, `probe_bash_completion_loaded`, `rc_path_for_shell`, `completion_framework_status`, `remediation_snippet`, `install_rc_stanza`, `remove_rc_stanza`), `agent_workflows/cli.py` (`_build_parser_impl`, `_report_completion_effectiveness`, `_offer_rc_stanza_write`, `_offer_rc_stanza_removal`, `_configure_completion`, `_run_completion_install`), `agent_workflows/doctor.py` (`EnvironmentProbeResult`, `probe_environment`, `collect_doctor_report`, `build_remediation`, `render_human_report`, `inspect_repo`), `agent_workflows/check_engine.py` (`RULE_REGISTRY`), `agent_workflows/artifact_core.py` (`drift_exit_code`), `tests/test_completion.py`, `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, `tests/test_severity_tier_contract.py`, `tests/test_work_gate_severity.py`, `tests/test_drift_rule_registration.py`, `conftest.py`, `README.md`, `.aw/records/backlog/graduated/20261023-tabcomp-01-95buq-cuk76-completion-install-verify-shell-loader.backlog.md`, and `.aw/records/plans/executed/20260912-compinert-01-26cij-zaw10-report-and-remediate-a-completion-install-that-cannot-take-e.ipd.md`.
- Verified `generate_zsh_completion` (`agent_workflows/completion.py:936-957`) emits a `#compdef` autoload file ending with `_aw_completion "$@"`, proving `source <(aw completion zsh)` does not bind `aw` completion (`PR-001`).
- Verified `install_rc_stanza` (`agent_workflows/completion.py:2795`) hardcodes `"startup files bash reads"`, and `tests/test_doctor.py:637` defines `DoctorRemediationTests.test_remediation_family_guard` (`PR-005`, `PR-006`).

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` (7 files matching all edits), `item_dependencies` (`none`), concrete evidence demands and runtime reachability in `V-01`..`V-05`, evidence-feasibility contract (`warning` exits 1, clean/uninstalled/active/unknown emit 0 findings and exit 0), and execution contract in `## Approval and execution gate`.
- Found and fixed missing conditional runner/executor finalization ownership and scope-fence justification wording in the execution contract (`PR-004`), and strengthened `V-02`, `V-03`, and `V-04` to cover absent-RC `--enable-loader` on `REACHABLE_UNKNOWN`, `aw doctor` exit-code assertions (`1` vs `0`), and `ZDOTDIR` test isolation.

### Step R3

- Checked: Shell quoting and command-injection surfaces for user-supplied `--dir` (`completion_dir`) across Bash, Zsh, and Fish snippets and fallback commands; interactive shell probe subprocess safety (`shell=False`, fixed argv, timeout, `stdin=subprocess.DEVNULL`); dotfile consent boundary (`--enable-loader` vs default / `--yes` / non-TTY / `aw setup` / `aw install`); absent-RC no-create invariant; and test isolation against ambient `ZDOTDIR`.
- Found and fixed missing `shlex.quote` in Bash fallback command and missing Fish `_fish_word` quoting / native Fish XDG syntax in Fish remediation snippet (`PR-002`), and missing `ZDOTDIR` scrub in `tests/test_completion.py::_DropInFixture.setUp` (`PR-003`).

### Step R4

- Checked: Atomicity and idempotency of RC writes (`os.replace` with temp-file cleanup, `RC_FENCE_OPEN`/`RC_FENCE_CLOSE` round trips), probe fail-closed behavior (malformed `${+_comps}` flag -> `REACHABLE_UNKNOWN`, `:` splitting for `$FPATH`), `doctor.py` zero-overhead guarantee when no drop-in is installed, human/JSON/agent fact parity (`EnvironmentProbeResult.completion_checks`, `render_human_report`, `inspect_repo`), `build_remediation` placeholder-free runnable commands, right-sizing (5 focused E-items across 7 files), and documentation sync (`README.md` only; no `docs/` files reference completion install or doctor completion rules).
- Found and fixed `rc_path` resolution ordering before `REACHABLE_UNKNOWN`, `remove_rc_stanza` signature inconsistency, malformed Zsh probe flag handling, and unspecified `Completion:` human report format (`PR-005`, `PR-006`).

### Step S5

- Checked: `OQ-01` and `OQ-02` (both `Blocking: no`, `Status: resolved`, `Owner: plan author`) against backlog `95buq-cuk76` and repository evidence (`agent_workflows/check_engine.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `tests/test_severity_tier_contract.py`), carrier obligations on `## Deferred / out of scope (with reason)` (all four entries carry typed `Carrier-Evidence` or `Carrier-Declined`), and whether any finding requires human escalation.
- All six findings (`PR-001`..`PR-006`) had `Low` overall remediation risk and were fixed directly in the plan. No open or deferred findings remain, and no human decision is required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R4 Correctness | `agent_workflows/completion.py:936-957` (`generate_zsh_completion`), plan `Proposed changes` 1.7 | `fallback_sourcing_command("zsh")` specified `"source <(aw completion zsh)"`, which does not work in Zsh because `generate_zsh_completion` emits a `#compdef` autoload file that immediately invokes `_aw_completion "$@"` at top level instead of calling `compdef`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced Zsh fallback in `E-01`, `F-03`, and `Proposed changes` 1.7 with `fpath=(<shlex.quote(target_dir)> $fpath) && autoload -Uz compinit && compinit` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R3 Security / R4 Correctness | `agent_workflows/completion.py:567` (`_fish_word`), plan `Proposed changes` 1.7 | Fish remediation snippet omitted valid Fish syntax for resolving `XDG_CONFIG_HOME` and omitted `_fish_word` quoting for custom `completion_dir` (POSIX `${VAR:-default}` and `shlex.quote` are invalid in Fish); Bash fallback command also interpolated `target_dir / 'aw'` without `shlex.quote`, risking breakage or injection on paths with spaces or metacharacters; default-vs-custom `completion_dir` detection was unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified native Fish `set -l` / `set -q XDG_CONFIG_HOME` and `_fish_word(str(completion_dir))`, added `shlex.quote` to Bash/Zsh paths, and specified `_norm_dir(completion_dir) == _norm_dir(resolve_completion_dir(shell))` default detection in `E-01`, `Proposed changes` 1.7, and `E-04` (recommendation strength: very strong). |
| PR-003 | HIGH | UNDER-SCOPE | R3 Isolation / R4 Testing | `tests/test_completion.py:1535-1552` (`_DropInFixture.setUp`), `tests/test_completion.py:2050-2126` (`CompletionInstallCliTests`) | `_DropInFixture.setUp` isolates `HOME`, `XDG_DATA_HOME`, and `XDG_CONFIG_HOME` but does not clear `ZDOTDIR`. Once `rc_path_for_shell("zsh")` honors `ZDOTDIR`, any fixture test on a host with `ZDOTDIR` exported could read or write the developer's real `$ZDOTDIR/.zshrc`; existing Zsh/Fish CLI test rows also lacked isolation from ambient shell probes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit requirement in `E-04`, `Proposed changes` 4, `V-04`, and Execution contract item 3 to clear `ZDOTDIR` in `_DropInFixture.setUp` and keep CLI tests isolated from ambient Zsh/Fish probes (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / S7 Gate | plan `Approval and execution gate` item 5 | Execution contract said `"Do not finalize or move this plan to .aw/records/plans/executed/"` without prohibiting hand-rolled `git mv` or stating conditional runner/executor ownership (`AW_EXECUTION_ROLE=worker`), and omitted the resolved-OQ precondition and `--scope-reason`/`--scope-ack` scope-fence convention. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` Execution contract items 1, 2, and 5 to state the resolved-OQ precondition, scope-fence justification rule, and unconditional `aw ipd finalize` obligation with conditional runner/executor ownership (recommendation strength: very strong). |
| PR-005 | MEDIUM | IN-SCOPE | R4 Correctness / Consistency | `agent_workflows/cli.py:13032-13071` (`_report_completion_effectiveness`), `agent_workflows/completion.py:2795` (`install_rc_stanza`), plan `E-01` & `Proposed changes` 1-2 | Five small contract defects: (a) `rc_path` was not resolved before `REACHABLE_UNKNOWN`, causing `--enable-loader` on an absent RC file to silently skip instead of reporting `"absent"`; (b) `install_rc_stanza`'s `"absent"` branch hardcodes `"startup files bash reads"`; (c) `remove_rc_stanza` defaulted to `shell=None` in E-01 vs `shell="bash"` in Proposed changes; (d) `probe_zsh_completion_loaded` mapped unexpected `${+_comps}` values to `REACHABLE_NO` instead of `REACHABLE_UNKNOWN`, used `os.pathsep` instead of `":"`, and omitted `stdin=subprocess.DEVNULL`; (e) unsupported-shell behavior of `remediation_snippet`, `fallback_sourcing_command`, and `manual_check_command` was unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Resolved all five items consistently across `E-01`, `E-02`, `F-02`, `Proposed changes` 1-2, and `V-02` (recommendation strength: strong). |
| PR-006 | LOW | IN-SCOPE | P Proofreading / R1 Citations / R4 Observability | `tests/test_doctor.py:637` (`DoctorRemediationTests.test_remediation_family_guard`), `agent_workflows/cli.py:1996` (`_build_parser_impl`), plan `Proposed changes` diagram & 3.3 | Mermaid flowchart skipped `OK + warn` on `REACHABLE_UNKNOWN` + `--enable-loader` (disagreeing with text per Technical writing standard Req 12(d)); `test_remediation_family_guard` citation omitted class `DoctorRemediationTests` and `_build_parser` omitted `_build_parser_impl`; `Completion:` human report format and `aw doctor` exit-code assertions (`1` vs `0`) were underspecified; `XDG` and `MOTD` were unexpanded. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Synchronized the Mermaid flowchart with the normative text, corrected symbol citations, specified `Completion:` line formatting and exit-code checks in `E-03`/`E-04`/`V-03`, and expanded `XDG` and `MOTD` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `fallback_sourcing_command("zsh")` activate Zsh completion in the current shell without editing `~/.zshrc`? | Emit `fpath=(<shlex.quote(target_dir)> $fpath) && autoload -Uz compinit && compinit` against the installed drop-in directory. | Keep `source <(aw completion zsh)` (broken because `generate_zsh_completion` emits a `#compdef` autoload file ending with `_aw_completion "$@"`), or rewrite `generate_zsh_completion` (out of scope for `95buq-cuk76` and risks breaking `#compdef` autoloading). | `agent_workflows/completion.py:936-957` (`generate_zsh_completion`); `agent_workflows/completion.py:2047-2056` (`#compdef` line-1 contract); backlog `95buq-cuk76`. | yes |
| D-2 | Should `remove_rc_stanza` default `shell` to `None` (shell-agnostic) or `"bash"`? | Default `shell: Optional[str] = None`, emitting `"removed the fenced completion stanza..."` when `None`, `"removed the fenced bash-completion stanza..."` for `"bash"`, and `f"removed the fenced {shell} completion stanza..."` for `"zsh"`/`"fish"`. | Default `shell="bash"` (contradicts `E-01` item 6 and labels a Zsh/Fish file as `"bash-completion"` if a caller omits `shell`). | `agent_workflows/completion.py:2841-2888` (`remove_rc_stanza`); `tests/test_completion.py:3447` (asserts `"removed the fenced"`). | yes |

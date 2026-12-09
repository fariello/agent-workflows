---
id: 74pig-kuh18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/74pig-kuh18.jsonl; use `aw show 74pig-kuh18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Qualify the Codex CLI host contract, stream classifier, and fake-CLI fixture

## Goal

Establish the verified OpenAI Codex command-line interface (CLI) host contract in `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py`, and build an offline fake Codex CLI fixture in `tests/fake_codex_cli.py`. Downstream Codex runner code and tests will rely on this contract for verified `codex exec` and `codex exec resume` argument vectors (`argv`) and fail-closed JSON Lines (JSONL) stream classification.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Update the stale `codex` host definition in `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py::load_host_matrix`, and add Codex CLI version parsing and offline qualification helpers.
  - Depends on: none
  - Expected outcome: Both `.aw/system/workflows/conformance/tools/host_matrix.json` (`DEFAULT_MATRIX_PATH`) and the missing-file fallback dictionary in `agent_workflows/host_capability_registry.py::load_host_matrix` replace the nonexistent `--repo` flag and `["codex status", "codex inspect-context"]` commands with `-C {target_repo}` and `["codex --version", "codex doctor --json"]`, while preserving matching `t1_policy`, `t2_layout`, and `t3_global` keys with no static `supported` booleans. `agent_workflows/host_capability_registry.py` adds `parse_codex_version` (parsing strings such as `codex-cli 0.166.0` and returning `None` on empty or malformed output) and `qualify_codex_cli`, which verifies the installed binary offline using `[executable, "--version"]`, `[executable, "exec", "--help"]`, and `[executable, "exec", "resume", "--help"]` (`shell=False`, bounded timeout, zero network or paid API calls; optional opt-in `check_doctor: bool = False` that tolerates nonzero `codex doctor --json` exit codes caused by `TERM=dumb` or offline network probes).
  - Execution state: performed
- [x] E-02 Add `build_codex_exec_argv` to `agent_workflows/host_capability_registry.py` covering both fresh `codex exec` and resumed `codex exec resume` invocations.
  - Depends on: E-01
  - Expected outcome: `build_codex_exec_argv` accepts `executable: str = "codex"`, non-empty `prompt` (including `"-"` for stdin), optional `work_dir`, `session_id`, `model`, `reasoning_effort`, `sandbox`, `add_dirs`, `approval_policy`, `approve_for_me`, `dangerously_bypass`, `output_last_message`, `skip_git_repo_check`, `ephemeral`, and `extra_args`, and returns a shell-safe list `argv`. For fresh turns, it emits `[executable, "exec", "--json", ...]` with optional `-C <work_dir>`, `-m <model>`, `-c model_reasoning_effort=<toml_str>`, `-s <sandbox>`, repeatable `--add-dir <dir>`, `-c approval_policy=<toml_str>` (or `--approve-for-me`), explicit opt-in `--dangerously-bypass-approvals-and-sandbox` (never default), `--skip-git-repo-check`, `--ephemeral`, and `-o <last_message_file>`. For resumed turns, it emits `[executable, "exec", "resume", "--json", ...]` with `-c sandbox_mode=<toml_str>`, `-c sandbox_workspace_write.writable_roots=<toml_array>`, `-c approval_policy=<toml_str>`, optional `-m`, `-c model_reasoning_effort=<toml_str>`, `-o`, `<session_id>`, and `<prompt>` (never emitting `-C`, `-s`, `--add-dir`, or `--approve-for-me`). All `-c` string and array values use `json.dumps` for valid TOML escaping. The builder inserts `"--"` before positional arguments whenever `session_id` or a non-`"-"` `prompt` starts with `"-"`, and raises `ValueError` on invalid `sandbox` values, mutually exclusive flag combinations (`approve_for_me` with `sandbox`, `dangerously_bypass`, or `resume`; `dangerously_bypass` with `sandbox`), or forbidden `extra_args` (`--repo`, resume-unsupported flags, or `--dangerously-bypass-approvals-and-sandbox` without explicit `dangerously_bypass=True`).
  - Execution state: performed
- [x] E-03 Add `CodexStreamClassification` and `classify_codex_jsonl_stream` to `agent_workflows/host_capability_registry.py` for fail-closed JSONL event parsing.
  - Depends on: E-02
  - Expected outcome: `CodexStreamClassification` exposes `ok`, `classification`, `exit_code`, `thread_id`, `terminal_event`, `error_message`, `agent_text`, `usage`, `tool_events`, `item_errors`, `malformed_lines`, and `event_count` (with `to_dict()`). `classify_codex_jsonl_stream` parses Codex `exec --json` `ThreadEvent` records: `thread.started` (extracting `thread_id`), `turn.started`, `item.started`, `item.updated`, and `item.completed` (covering `command_execution`, `file_change`, `mcp_tool_call`, `web_search`, `agent_message`, `reasoning`, `todo_list`, `collab_tool_call`, and non-fatal item-level `error` recorded in `item_errors`), `turn.completed` (extracting token `usage`), `turn.failed`, and top-level `error`. Non-object JSON lines and invalid JSON lines are recorded in `malformed_lines`. Classification enforces strict fail-closed precedence (`timed_out`, `interrupted`, `turn.failed`, top-level `error` even with exit code `0`, nonzero exit code, `malformed_lines`, missing `turn.completed`), returning `ok=True` only when exit code is `0`, no failure or malformed line occurred, and a valid `turn.completed` event was observed.
  - Execution state: performed
- [x] E-04 Implement the offline fake Codex CLI fixture in `tests/fake_codex_cli.py` and add behavioral tests in `tests/test_codex_capability_probes.py`.
  - Depends on: E-03
  - Expected outcome: `tests/fake_codex_cli.py` provides `FakeCodexScenario`, `FakeCodexInstall`, and `install_fake_codex_cli` (using `tests/support.py::make_fake_executable`, pure stdlib Python, zero network calls) with JSONL invocation logging and `scripted_turns` support matching `tests/fake_kiro_cli.py`. The executable fake `codex` CLI supports `--version`, `exec --help`, `exec resume --help`, `doctor --json`, `debug models --bundled`, `exec --json`, `exec resume --json`, `-` stdin prompt input, `-C` working root handling, `-o`/`--output-last-message` file output, streaming tool/file/message/usage `ThreadEvent` records, exit-2 rejection of invalid or conflicting flags (`--repo`, resume-unsupported flags, and `--approve-for-me` conflicts), and deterministic fault modes (`turn_failed`, `error_exit_0`, `nonzero_exit`, `malformed_terminal`, `missing_terminal`, `stall`, `model_unavailable`, `secret_echo` using runtime-constructed synthetic `OPENAI_API_KEY` and `CODEX_ACCESS_TOKEN` values). `tests/test_codex_capability_probes.py` verifies shipped and fallback matrix entries, version parsing, offline qualification, fresh and resume `argv` shapes and validation guards, every stream classification outcome and precedence rule, and all fake-CLI subcommands and fault modes offline.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Both `.aw/system/workflows/conformance/tools/host_matrix.json` (`agent_workflows/host_capability_registry.py::DEFAULT_MATRIX_PATH`) and the missing-file fallback dictionary in `agent_workflows/host_capability_registry.py::load_host_matrix` currently store `codex exec --repo {target_repo}` and `["codex status", "codex inspect-context"]`, which do not exist in `codex-cli 0.166.0`.
- `codex-cli 0.166.0` verified CLI contract:
  - `codex exec --help` accepts `--json`, `-C`/`--cd <DIR>`, `-m`/`--model <MODEL>`, `-c`/`--config <key=value>`, `-s`/`--sandbox <read-only|workspace-write|danger-full-access>`, `--approve-for-me`, `--dangerously-bypass-approvals-and-sandbox`, `--add-dir <DIR>`, `--skip-git-repo-check`, `--ephemeral`, `-o`/`--output-last-message <FILE>`, and `[PROMPT]` (`-` reads stdin). `--approve-for-me` conflicts with both `--sandbox` and `--dangerously-bypass-approvals-and-sandbox` (clap exit `2`). Dash-prefixed positional prompts (other than literal `"-"`) require `"--"` or fail with clap exit `2`.
  - `codex exec resume --help` accepts `--json`, `-m`/`--model`, `-c`/`--config`, `--dangerously-bypass-approvals-and-sandbox`, `--skip-git-repo-check`, `--ephemeral`, `-o`/`--output-last-message`, `[SESSION_ID]`, and `[PROMPT]`. It rejects `-C`, `-s`, `--add-dir`, and `--approve-for-me` with clap exit `2`.
  - `codex exec --strict-config` and `codex exec resume --strict-config` accept `-c approval_policy="never"`, `-c sandbox_mode="workspace-write"`, `-c sandbox_workspace_write.writable_roots=["/tmp"]`, and `-c model_reasoning_effort="high"`, and reject unknown keys with `unknown configuration field`.
  - `codex debug models --bundled` is a local offline read-only command. `codex doctor --json` is a read-only operator diagnostic command that includes live HTTP and WebSocket provider reachability checks (`network.provider_reachability`, `network.websocket_reachability`) and exits `1` whenever any check fails (including `terminal.env` under `TERM=dumb`), so default offline qualification uses `--version`, `exec --help`, and `exec resume --help` instead.
- `agent_workflows/host_capability_registry.py::KiroStreamClassification`, `agent_workflows/host_capability_registry.py::classify_kiro_jsonl_stream`, and `agent_workflows/host_capability_registry.py::build_kiro_v3_argv` define the repository's fail-closed JSONL classification and list-argv builder patterns. `tests/fake_kiro_cli.py::install_fake_kiro_cli` and `tests/support.py::make_fake_executable` define the reusable offline fake-CLI pattern. `tests/test_host_capability_registry.py::TestShippedHostMatrixAndFreshnessGate` validates `DEFAULT_MATRIX_PATH`.

## Findings

Inspecting `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py::load_host_matrix` against `codex-cli 0.166.0` revealed three concrete gaps: both the shipped host matrix file and the inline fallback dictionary name nonexistent flags and subcommands; `codex exec` and `codex exec resume` accept different flags (`-C`, `-s`, `--add-dir`, and `--approve-for-me` exist only on `exec`, while `exec resume` uses subprocess `cwd` and `-c` TOML overrides, and clap enforces strict flag conflicts and `--` option separation); and `codex doctor --json` performs network reachability checks and exits nonzero under `TERM=dumb`, so offline qualification must rely on `--version`, `exec --help`, and `exec resume --help`. Capturing this contract in one canonical `argv` builder and fail-closed stream classifier prevents drift across `agent_workflows/runners/codex.py` (`17tux-bos32`) and `agent_workflows/host_sandbox_profile.py`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    M["host_matrix.json + load_host_matrix (codex entry)"] --> Q["parse_codex_version + qualify_codex_cli"]
    Q --> A["build_codex_exec_argv (fresh exec vs exec resume)"]
    A --> C["classify_codex_jsonl_stream (fail-closed ThreadEvent parser)"]
    C --> F["tests/fake_codex_cli.py + tests/test_codex_capability_probes.py"]
```

1. **In `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py` (E-01, E-02, E-03):**
   - Update both the shipped host matrix JSON (`DEFAULT_MATRIX_PATH`) and `load_host_matrix`'s missing-file fallback `codex` entry to use `-C {target_repo}` and `["codex --version", "codex doctor --json"]` with matching `t1_policy`, `t2_layout`, and `t3_global` keys.
   - Add `parse_codex_version` and offline `qualify_codex_cli` (`--version`, `exec --help`, `exec resume --help`; optional opt-in `check_doctor`).
   - Add `build_codex_exec_argv` supporting fresh `exec` and resumed `exec resume` with verified flag mapping, `json.dumps` TOML encoding for `-c` overrides, `--` separation for dash-prefixed positionals, mutual-exclusion and forbidden-flag validation, and no default `--dangerously-bypass-approvals-and-sandbox`.
   - Add `CodexStreamClassification` and `classify_codex_jsonl_stream` failing closed on every failure, malformed JSONL, or missing-completion case.
2. **In `tests/fake_codex_cli.py` and `tests/test_codex_capability_probes.py` (E-04):**
   - Build the reusable offline fake Codex CLI (`FakeCodexScenario`, `FakeCodexInstall`, `install_fake_codex_cli`) and behavioral tests verifying matrix entries, version parsing, offline qualification, `argv` shapes and guards, stream classification precedence, and every fake-CLI subcommand and fault mode.

## Deferred / out of scope (with reason)

- Implementing `agent_workflows/runners/codex.py` and wiring `agent_workflows/host_sandbox_profile.py` probes belong to child `17tux-bos32`.
  - Carrier: 17tux-bos32
- Runner profiles, CLI namespace registration, cross-runner workflows, and observability belong to children `14yif-qoj11` through `24sit-mit41`.
  - Carrier: 14yif-qoj11

## Scope check

- Over-scope: no changes to `agent_workflows/runner_shared.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/cli.py`, or any existing runner.
- Under-scope: none. Declared `scope_paths` covers all 4 work files (`.aw/system/workflows/conformance/tools/host_matrix.json`, `agent_workflows/host_capability_registry.py`, `tests/fake_codex_cli.py`, `tests/test_codex_capability_probes.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_capability_probes.py tests/test_host_capability_registry.py tests/test_kiro_capability_probes.py`
- `python3 -m mypy agent_workflows/host_capability_registry.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. User documentation updates are owned by child `24sit-mit41` after all public Codex surfaces land.

## Open questions

### OQ-01: How should `build_codex_exec_argv` pass sandbox and extra writable directories during `codex exec resume`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Demonstrated offline against `codex-cli 0.166.0` using an isolated empty `CODEX_HOME`, closed stdin, and dead proxy: `codex exec resume -C`, `-s`, `--add-dir`, and `--approve-for-me` each exit `2` (`error: unexpected argument ... found`), whereas `codex exec resume --strict-config --skip-git-repo-check -c approval_policy="never" -c sandbox_mode="workspace-write" -c sandbox_workspace_write.writable_roots=["/tmp"] -c model_reasoning_effort="high" <uuid>` passes strict config validation (reaching `No prompt provided via stdin.`) while an unknown `-c bogus_key=1` fails with `unknown configuration field 'bogus_key' in -c/--config override`. Therefore `build_codex_exec_argv` emits `-C`, `-s`, and `--add-dir` for fresh `exec` and emits TOML-encoded `-c sandbox_mode=...`, `-c sandbox_workspace_write.writable_roots=[...]`, and `-c approval_policy=...` for `exec resume` while relying on subprocess `cwd`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py tests/test_host_capability_registry.py tests/test_kiro_capability_probes.py` output confirming both shipped `.aw/system/workflows/conformance/tools/host_matrix.json` (`load_host_matrix(DEFAULT_MATRIX_PATH)`) and the missing-file fallback (`load_host_matrix(nonexistent_path)`) report `-C {target_repo}` and `["codex --version", "codex doctor --json"]` with matching required keys and zero static `supported` booleans, and confirming `parse_codex_version` and offline `qualify_codex_cli` classify installed, missing, malformed-version, and missing-help-flag binaries accurately without making network calls.
  - Observed evidence: `python3 -m pytest tests/test_codex_capability_probes.py tests/test_host_capability_registry.py tests/test_kiro_capability_probes.py` -> exit 0 (`59 passed in 3.81s`; `0 unlisted slow tests`). Confirmed shipped and fallback `codex` matrix entries match with `-C {target_repo}`, `["codex --version", "codex doctor --json"]`, matching `t1_policy`/`t2_layout`/`t3_global`, and zero `supported` booleans, and `parse_codex_version` + `qualify_codex_cli` classify installed, missing, malformed-version, missing-help-flag, and opt-in `check_doctor` cases offline (plus live offline sanity check against local `codex-cli 0.166.0` returning `True supported 0.166.0 [] []`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py` output confirming `build_codex_exec_argv` produces exact verified list `argv` for fresh `exec` (`--json`, `-C`, `-s`, `-m`, `-c model_reasoning_effort=...`, `-c approval_policy="never"`, repeatable `--add-dir`, `-o`, stdin `"-"`) and `exec resume` (`resume`, `--json`, `-c sandbox_mode=...`, `-c sandbox_workspace_write.writable_roots=[...]` with spaces/quotes properly TOML-escaped, `-c approval_policy="never"`, `<session_id>`, `<prompt>`), inserts `"--"` before dash-prefixed prompts/session IDs, emits no default `--dangerously-bypass-approvals-and-sandbox`, and raises `ValueError` on conflicting or forbidden flags.
  - Observed evidence: `python3 -m pytest tests/test_codex_capability_probes.py` -> exit 0 (`13 passed in 2.73s`; `0 unlisted slow tests`). `CodexExecArgvTests` verified fresh `exec` and `exec resume` exact `argv` lists, `json.dumps` TOML escaping for spaces/quotes/backslashes, `"--"` insertion before dash-prefixed `session_id` and non-`"-"` prompts, absence of default `--dangerously-bypass-approvals-and-sandbox`, and `ValueError` refusal on invalid sandbox modes, conflicting flags, and forbidden `extra_args`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py` output confirming `classify_codex_jsonl_stream` populates `CodexStreamClassification` fields (`thread_id`, `usage`, `tool_events`, `item_errors`, `agent_text`, `malformed_lines`, `event_count`), distinguishes non-fatal `item.completed` (`item.type == "error"`) from fatal errors, returns `ok=True` only when exit code is `0` with a valid `turn.completed` event and zero failures/malformed lines, and returns `ok=False` for `turn.failed`, top-level `error` with exit `0`, nonzero exit, timeout, interruption, malformed or non-object JSONL, and missing `turn.completed`.
  - Observed evidence: `python3 -m pytest tests/test_codex_capability_probes.py` -> exit 0 (`13 passed in 2.73s`; `0 unlisted slow tests`). `CodexStreamClassificationTests` verified all `CodexStreamClassification` fields across every `ThreadEvent` item type, non-fatal `item.completed` (`item.type == "error"`) recorded in `item_errors` without failing `turn.completed`, and strict fail-closed precedence (`timed_out` > `interrupted` > `turn.failed` > top-level `error` > nonzero exit > malformed/non-object JSONL > missing `turn.completed`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_capability_probes.py` output executing `tests/fake_codex_cli.py` across `--version`, `exec --help`, `exec resume --help`, `doctor --json`, `debug models --bundled`, `exec --json`, `exec resume --json`, stdin `"-"`, `-C`, `-o`, invocation logging, `scripted_turns`, exit-2 invalid/conflicting flag rejection, and all fault modes, and (2) `python3 -m mypy agent_workflows/host_capability_registry.py` exiting `0`.
  - Observed evidence: (1) `python3 -m pytest tests/test_codex_capability_probes.py` -> exit 0 (`13 passed in 2.73s`; `0 unlisted slow tests`), exercising `FakeCodexCliFixtureTests` across `--version`, `exec --help`, `exec resume --help`, `doctor --json`, `debug models --bundled`, `exec --json`, `exec resume --json`, stdin `"-"`, `-C`, `-o`, invocation logging, `scripted_turns`, exit-2 rejection of `--repo`/resume-unsupported/conflicting flags, and all 8 fault modes (`turn_failed`, `error_exit_0`, `nonzero_exit`, `malformed_terminal`, `missing_terminal`, `stall`, `model_unavailable`, `secret_echo`). (2) `python3 -m mypy agent_workflows/host_capability_registry.py` -> exit 0 (`Success: no issues found in 1 source file`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Host contract metadata, `argv` builder, fail-closed JSONL classifier, and offline fake CLI belong together so downstream drivers and tests share one verified contract.

Execute only after human approval. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/74pig-kuh18.jsonl`): `.aw/system/workflows/conformance/tools/host_matrix.json`, `agent_workflows/host_capability_registry.py`, `tests/fake_codex_cli.py`, `tests/test_codex_capability_probes.py`, and `.aw/records/plans/pending/20261208-codexrunner-01-74pig-kuh18-qualify-the-codex-cli-host-contract-stream-classifier-and-fa.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 74pig-kuh18 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 74pig-kuh18 --actor <agent/model> --message <summary> --apply` after every validation item passes.

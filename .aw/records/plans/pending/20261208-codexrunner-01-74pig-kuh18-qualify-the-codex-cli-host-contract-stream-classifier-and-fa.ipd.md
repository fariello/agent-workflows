---
id: 74pig-kuh18
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/74pig-kuh18.jsonl; use `aw show 74pig-kuh18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Qualify the Codex CLI host contract, stream classifier, and fake-CLI fixture

## Goal

Establish the verified OpenAI Codex command-line interface (CLI) host contract in `agent_workflows/host_capability_registry.py` and build an offline fake Codex CLI fixture (`tests/fake_codex_cli.py`) so downstream Codex runner implementation and tests rely on verified `codex exec` / `codex exec resume` argument shapes and fail-closed JSON Lines (JSONL) stream classification.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Update the stale `codex` host definition in `agent_workflows/host_capability_registry.py` and add Codex CLI version parsing and contract qualification helpers.
  - Depends on: none
  - Expected outcome: `agent_workflows/host_capability_registry.py` replaces the nonexistent `--repo` flag and `codex status` / `codex inspect-context` commands in the default host matrix with `-C {target_repo}` and `["codex --version", "codex doctor --json"]`, and adds `parse_codex_version` and `qualify_codex_cli` returning structured qualification status without making paid network calls.
  - Execution state: pending
- [ ] E-02 Add `build_codex_exec_argv` to `agent_workflows/host_capability_registry.py` covering both fresh `codex exec` and resumed `codex exec resume` invocations.
  - Depends on: E-01
  - Expected outcome: `build_codex_exec_argv` returns a shell-safe list argv: for fresh turns it emits `["codex", "exec", "--json", "-C", work_dir, ...]` with optional `-m <model>`, `-c model_reasoning_effort=<effort>`, `-s <sandbox>`, `--add-dir <dir>` (repeatable), `-c approval_policy="never"` (or `--approve-for-me`), explicit opt-in `--dangerously-bypass-approvals-and-sandbox` (never default), and `-o <last_message_file>`; for resumed turns it emits `["codex", "exec", "resume", "--json", ... <session_id>, <prompt>]` and translates sandbox and extra writable roots via `-c sandbox_mode=...` and `-c sandbox_workspace_write.writable_roots=[...]` because `codex exec resume` does not accept `-C`, `-s`, or `--add-dir`.
  - Execution state: pending
- [ ] E-03 Add `CodexStreamClassification` and `classify_codex_jsonl_stream` to `agent_workflows/host_capability_registry.py` for fail-closed JSONL event parsing.
  - Depends on: E-02
  - Expected outcome: `classify_codex_jsonl_stream` parses Codex `exec --json` `ThreadEvent` records (`thread.started` extracting `thread_id`, `turn.started`, `item.started`, `item.updated`, `item.completed` covering `command_execution`, `file_change`, `mcp_tool_call`, `web_search`, `agent_message`, `reasoning`, `todo_list`, `collab_tool_call`, and `error`, `turn.completed` extracting token usage, `turn.failed`, and top-level `error`). It returns `ok=False` on `turn.failed`, top-level `error` (even when process exit code is `0`), nonzero exit code, timeout, interruption, malformed JSONL, or missing `turn.completed`.
  - Execution state: pending
- [ ] E-04 Implement the offline fake Codex CLI fixture in `tests/fake_codex_cli.py` and add behavioral tests in `tests/test_codex_capability_probes.py`.
  - Depends on: E-03
  - Expected outcome: `tests/fake_codex_cli.py` provides an executable fake `codex` CLI supporting `--version`, `doctor --json`, `debug models --bundled`, `exec --json`, `exec resume --json`, `-` stdin prompt input, streaming tool/file/message/usage events, and deterministic fault modes (`turn_failed`, `error_exit_0`, `nonzero_exit`, `malformed_terminal`, `missing_terminal`, `stall`, `model_unavailable`, `secret_echo`). `tests/test_codex_capability_probes.py` verifies fresh and resume argv shapes, every stream classification outcome, version parsing, and all fake-CLI fault modes offline.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/host_capability_registry.py::load_host_matrix` currently stores `codex exec --repo {target_repo}` and `["codex status", "codex inspect-context"]`, which do not exist in `codex-cli 0.166.0`.
- `codex-cli 0.166.0` verified CLI contract:
  - `codex exec --help` accepts `--json`, `-C/--cd <DIR>`, `-m/--model <MODEL>`, `-c/--config <key=value>`, `-s/--sandbox <read-only|workspace-write|danger-full-access>`, `--approve-for-me`, `--dangerously-bypass-approvals-and-sandbox`, `--add-dir <DIR>`, `--skip-git-repo-check`, `--ephemeral`, `-o/--output-last-message <FILE>`, and `[PROMPT]` (`-` reads stdin).
  - `codex exec resume --help` accepts `--json`, `-m/--model`, `-c/--config`, `--dangerously-bypass-approvals-and-sandbox`, `--skip-git-repo-check`, `--ephemeral`, `-o/--output-last-message`, `[SESSION_ID]`, and `[PROMPT]`, and does NOT accept `-C`, `-s`, `--add-dir`, or `--approve-for-me`.
  - `codex doctor --json` and `codex debug models --bundled` are local read-only diagnostic commands.
- `agent_workflows/host_capability_registry.py::KiroStreamClassification` and `classify_kiro_jsonl_stream` define the repository's fail-closed JSONL stream-classification pattern; `tests/fake_kiro_cli.py` defines the reusable offline fake-CLI pattern.

## Findings

Inspecting `agent_workflows/host_capability_registry.py` against `codex-cli 0.166.0` revealed two concrete gaps: the existing `codex` matrix entry names nonexistent flags and subcommands, and `codex exec` vs `codex exec resume` differ in which flags they accept (`-C`, `-s`, and `--add-dir` exist only on `exec`, while `exec resume` uses subprocess `cwd` and `-c` TOML overrides). Capturing this contract in one canonical argv builder and fail-closed classifier prevents drift across `runners/codex.py` (`17tux-bos32`) and `host_sandbox_profile.py`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    M["load_host_matrix (codex entry)"] --> Q["qualify_codex_cli + parse_codex_version"]
    Q --> A["build_codex_exec_argv (fresh exec vs exec resume)"]
    A --> C["classify_codex_jsonl_stream (fail-closed ThreadEvent parser)"]
    C --> F["tests/fake_codex_cli.py + tests/test_codex_capability_probes.py"]
```

1. **In `agent_workflows/host_capability_registry.py` (E-01, E-02, E-03):**
   - Fix `load_host_matrix`'s `codex` entry to use `-C {target_repo}` and `["codex --version", "codex doctor --json"]`.
   - Add `parse_codex_version` and `qualify_codex_cli`.
   - Add `build_codex_exec_argv` supporting fresh `exec` and resumed `exec resume` with exact verified flag mapping and no default `--dangerously-bypass-approvals-and-sandbox`.
   - Add `CodexStreamClassification` and `classify_codex_jsonl_stream` failing closed on every error, malformed, or missing-completion case.
2. **In `tests/fake_codex_cli.py` and `tests/test_codex_capability_probes.py` (E-04):**
   - Build the reusable offline fake Codex CLI and comprehensive behavioral tests covering all argv shapes, stream classifications, and fault modes.

## Deferred / out of scope (with reason)

- Implementing `agent_workflows/runners/codex.py` and wiring `agent_workflows/host_sandbox_profile.py` probes belong to child `17tux-bos32`.
  - Carrier: 17tux-bos32
- Runner profiles, CLI namespace registration, cross-runner workflows, and observability belong to children `14yif-qoj11` through `24sit-mit41`.
  - Carrier: 14yif-qoj11

## Scope check

- Over-scope: no changes to `runner_shared.py`, `host_sandbox_profile.py`, `cli.py`, or any existing runner.
- Under-scope: none. Declared `scope_paths` covers all 3 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_capability_probes.py tests/test_host_capability_extension.py`
- `python3 -m mypy agent_workflows/host_capability_registry.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; user documentation updates are owned by child `24sit-mit41` after all public Codex surfaces land.

## Open questions

### OQ-01: How should `build_codex_exec_argv` pass sandbox and extra writable directories during `codex exec resume`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Verified against `codex-cli 0.166.0` `codex exec resume --help`: `exec resume` omits `-C`, `-s`, and `--add-dir`, but accepts `-c <key=value>` TOML overrides and inherits working directory from subprocess `cwd`. Therefore `build_codex_exec_argv` emits `-C`, `-s`, and `--add-dir` for fresh `exec` and emits `-c sandbox_mode=...` and `-c sandbox_workspace_write.writable_roots=[...]` for `exec resume`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py tests/test_host_capability_extension.py` output confirming `load_host_matrix` reports `-C {target_repo}` and `codex doctor --json` for `codex`, and `parse_codex_version` / `qualify_codex_cli` classify installed, missing, and malformed version responses accurately.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py` output confirming `build_codex_exec_argv` produces exact verified list argv for fresh `exec` (`--json`, `-C`, `-s`, `-m`, `-c model_reasoning_effort=...`, repeatable `--add-dir`, `-o`) and `exec resume` (`resume`, `--json`, `-c sandbox_mode=...`, `-c sandbox_workspace_write.writable_roots=[...]`, `<session_id>`, `<prompt>`) with no default `--dangerously-bypass-approvals-and-sandbox`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_capability_probes.py` output confirming `classify_codex_jsonl_stream` returns `ok=True` only when exit code is `0` with a valid `turn.completed` event and returns `ok=False` for `turn.failed`, top-level `error` with exit `0`, nonzero exit, timeout, interruption, malformed JSONL, and missing `turn.completed`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_capability_probes.py` output executing `tests/fake_codex_cli.py` across `--version`, `doctor --json`, `debug models --bundled`, `exec --json`, `exec resume --json`, stdin `-`, and all fault modes, and (2) `python3 -m mypy agent_workflows/host_capability_registry.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Host contract metadata, argv builder, fail-closed JSONL classifier, and offline fake CLI belong together so downstream drivers and tests share one verified contract.

Execute only after human approval. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/74pig-kuh18.jsonl`): `agent_workflows/host_capability_registry.py`, `tests/fake_codex_cli.py`, `tests/test_codex_capability_probes.py`, and `.aw/records/plans/pending/20261208-codexrunner-01-74pig-kuh18-qualify-the-codex-cli-host-contract-stream-classifier-and-fa.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 74pig-kuh18 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 74pig-kuh18 --actor <agent/model> --message <summary> --apply` after every validation item passes.

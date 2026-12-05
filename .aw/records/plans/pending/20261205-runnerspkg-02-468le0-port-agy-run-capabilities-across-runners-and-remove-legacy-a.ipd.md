---
id: 468le0
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/468le0.jsonl; use `aw show 468le0`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Port agy_run capabilities across runners and remove legacy agy_run

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Port the three remaining capabilities of `agent_workflows/agy_run.py` into the unified runner architecture for cross-host runner parity (repeatable `--add-dir <DIR>`, shared same-session Turn-2 prompt audit `--audit`/`--verify-only`, and Antigravity's benign `write_to_file` rejection downgrade), then delete `agent_workflows/agy_run.py`, the `aw agy exec` command-line interface (CLI) subcommand, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files with an explicit `STATUS_REMOVED` update in `agent_workflows/compat_migration.py` and matching command-surface cleanup (per the maintainer ruling in Set `runnerspkg` orchestrator `a1piov` open question `OQ-02`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Repeatable --add-dir across runners

- [ ] E-01 Add repeatable `--add-dir <DIR>` to shared runner argument registration and normalization (`agent_workflows/runner_shared.py`), Antigravity (`agent_workflows/runners/agy.py`), and OpenCode (`agent_workflows/runners/oc.py` + `agent_workflows/lane_containment.py`).
  - Depends on: none
  - Expected outcome:
    - A shared helper pair in `agent_workflows/runner_shared.py` (for example `add_add_dir_flag(parser)` and `normalize_add_dirs(raw_dirs)`) registers repeatable `--add-dir <DIR>` on `agent_workflows/runners/oc.py::build_parser` (`start`), `agent_workflows/runners/agy.py::build_parser` (`start`), `agent_workflows/runners/oc.py::build_prompt_parser`, and `agent_workflows/runners/agy.py::build_prompt_parser`. `normalize_add_dirs` resolves, deduplicates, and validates each directory fail-closed before launch (refusing non-existent or non-directory paths with `DriverError`), and `agent_workflows/runner_shared.py::initialize_run_core` freezes `options["add_dirs"]` into `state.json` so resumed runs inherit the validated directory list.
    - `agent_workflows/runners/agy.py::run_agy_turn` forwards repeatable `--add-dir <resolved-dir>` into the `agy` argument vector (argv) for both queue runs and ad-hoc prompt turns.
    - `agent_workflows/lane_containment.py` widens permission-policy typing (`PermissionPolicyRequest.policy`, `build_permission_policy_env`, `HostPostureRecord.requested`, and `evaluate_policy_observation`, plus `agent_workflows/runners/oc.py::observe_opencode_policy`) from `dict[str, str]` to accept nested path-glob maps (`dict[str, Any]` or `dict[str, str | dict[str, str]]`), so isolated OpenCode turns (`agent_workflows/runners/oc.py::run_opencode`) translate `options["add_dirs"]` into `permission.external_directory = {"*": "deny", "<dir>": "allow", "<dir>/*": "allow"}` inside `OPENCODE_CONFIG_CONTENT` while preserving wildcard denial for all other external directories and `permission.question = "deny"` on all unattended turns; non-isolated OpenCode turns preserve `NON_ISOLATED_PERMISSION_POLICY` (`permission.question = "deny"` without injecting `"*": "deny"`).
    - `agent_workflows/runners/oc.py::_apply_execution_profile` refuses fail-closed (`SandboxProfileError`) whenever `profile == "hardened"` and `options.get("add_dirs")` is non-empty rather than silently dropping `--add-dir`, and `agent_workflows/runners/oc.py::main_prompt` propagates `resolved.execution_profile` into `options` when set so ad-hoc hardened prompt turns enforce the same refusal.
  - Execution state: pending

### Task group 2: Shared Turn-2 same-session prompt audit

- [ ] E-02 Package a host-neutral, project-agnostic prompt-audit template under `agent_workflows/data/` and add shared same-session Turn-2 audit controls (`--audit` / `--verify` and `--verify-only` / `--audit-only`) to `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` for both `aw agy prompt` and `aw oc prompt`.
  - Depends on: E-01
  - Expected outcome:
    - A host-neutral, project-agnostic audit prompt template (`agent_workflows/data/prompt-audit.md`, derived from `tools/awphysical/agy-general-audit-prompt.md` with both the Antigravity-specific `write_to_file`/brain-directory rule and the repository-specific `make test` / `~40s` hardcoding removed per `GUIDING_PRINCIPLES.md` P7, loaded via `Path(__file__).resolve().parent / "data" / "prompt-audit.md"` so wheel installs resolve it identically to source checkouts) is packaged under `agent_workflows/data/`.
    - `aw agy prompt` and `aw oc prompt` accept `--audit` / `--verify` (run Turn 1, then run a Turn-2 skeptical verification audit in the exact `session_id` returned by Turn 1, sharing the same `work_dir` when `--isolate-worktree` is active) and `--verify-only` / `--audit-only` (skip Turn 1 and run only the Turn-2 skeptical audit against an existing `--session <ID>` or `--continue`).
    - Flag validation in `agent_workflows/runner_shared.py::validate_adhoc_prompt_options` and both hosts' `main_prompt` fails closed (exit 2) when: (a) `--verify-only`/`--audit-only` is passed without `--session` or `--continue`; (b) `--verify-only`/`--audit-only` is combined with `--isolate-worktree`, with `--audit`/`--verify`, or with inline prompt text / `--file` (conversely, `--verify-only`/`--audit-only` does not require prompt text, skipping `resolve_adhoc_prompt_text`); (c) Turn 1 returns a non-zero exit code under `--audit` (Turn 2 must NOT run; return Turn 1's exit code directly); or (d) Turn 1 exits 0 under `--audit` without returning any `session_id` and without `--session`/`--continue` (refuse Turn 2 fail-closed with a non-zero exit and diagnostic rather than launching an unrelated fresh session).
    - When neither `--audit` nor `--verify-only` is passed, `aw agy prompt` and `aw oc prompt` preserve existing single-turn behavior without regression.
    - `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` owns the Turn-2 orchestration, session handoff, and state/report recording once so `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, and future `agent_workflows/runners/kiro.py` share identical behavior.
  - Execution state: pending

### Task group 3: Antigravity write_to_file rejection downgrade

- [ ] E-03 Port `agent_workflows/agy_run.py::_SANDBOXED_WRITE_REJECTION_RE` and `_is_sandboxed_repo_write_rejection` into `agent_workflows/runners/agy.py` and classify exit-0 Antigravity terminal `result` events in `agent_workflows/runners/agy.py::run_agy_turn` so benign `cortex tool write_to_file` brain-directory rejections downgrade to success only when the rejected target path lies strictly inside the active turn workspace and exists on disk, while non-benign exit-0 terminal errors fail closed.
  - Depends on: E-01
  - Expected outcome:
    - `agent_workflows/runners/agy.py::run_agy_turn` tracks the last parsed `{"event": "result", "result": {...}}` payload from the Antigravity JSON Lines stream. When `returncode == 0` and a terminal `result` payload has a non-empty `status` that is not `"SUCCESS"`:
      - If `_is_sandboxed_repo_write_rejection(error, Path(agent_dir))` matches the exact `cortex tool write_to_file: <path> is not a valid artifact path; artifacts must be in <brain_dir>` pattern AND the resolved target path lies strictly within `agent_dir` (`work_dir` when isolated, or repo root when non-isolated) AND exists on disk, `run_agy_turn` logs a clear warning to stderr and keeps `rc = 0`.
      - Otherwise (out-of-workspace path, file missing on disk, or any non-matching terminal `result` error), `run_agy_turn` fails closed by returning `rc = 1` and logging the terminal error to stderr.
    - Turns exiting 0 with `status == "SUCCESS"` or with no terminal `result` event preserve `rc = 0` so existing unit-test stubs do not regress.
    - OpenCode (`agent_workflows/runners/oc.py`) does not duplicate this Antigravity-specific regex because OpenCode never emits Antigravity Cortex brain-directory errors.
  - Execution state: pending

### Task group 4: Remove legacy agy_run.py, wrappers, and update compatibility contract

- [ ] E-04 Remove `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files, and update `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/command_surface.py`, `agent_workflows/compat_migration.py`, `tools/README.md`, `docs/cli-output-contract.md`, and `CHANGELOG.md`.
  - Depends on: E-02, E-03
  - Expected outcome:
    - `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and `tools/awphysical/agy-{execution-preamble,general-audit-prompt,general-preamble,self-audit-prompt,spec-audit-prompt,spec-preamble}.md` are deleted via `git rm` with no shims or aliases left behind.
    - `agent_workflows/cli.py` and `agent_workflows/completion.py` remove the `aw agy exec` subcommand, its parser/completion forwarding, and stale `aw agy exec` help text while keeping top-level verb-first `aw exec` and all `aw agy` commands (`run`, `prompt`, `review`, `sessions`, `view`, `integrate`, `profile`) intact.
    - `agent_workflows/command_surface.py` removes `CommandDeclaration(command="agy exec", ...)` (preserving top-level `CommandDeclaration(command="exec", ...)`), keeping the fail-closed CLI output-conformance declarations aligned with the live parser.
    - `agent_workflows/compat_migration.py` transitions the `"agy-run-entry-points"` `CompatSurface` row to `status=STATUS_REMOVED` with an explicit migration note pointing operators to `aw agy run` and `aw agy prompt` and referencing `test_surface_agy_run_entry_points_removed` (satisfying `agent_workflows/compat_migration.py::check_contract` and `detect_unspecified_break` with zero unspecified breaks).
    - `tools/README.md`, `docs/cli-output-contract.md`, and `CHANGELOG.md` (adding `- Added:` and `- Removed:` bullets under `## 2.0.0 (pending)` without rewriting historical entries) are updated accurately with zero em or en dashes in user-facing prose (`GUIDING_PRINCIPLES.md` P13).
  - Execution state: pending

### Task group 5: Behavioral tests and whole-Set validation

- [ ] E-05 Remove obsolete `agy_run.py` test files, update every affected test and conformance matrix entry, add behavioral parity tests for `--add-dir`, Turn-2 prompt audit, and `write_to_file` rejection downgrade, and run whole-Set validation per orchestrator `a1piov`.
  - Depends on: E-04
  - Expected outcome:
    - Obsolete test files `tests/test_agy_run.py`, `tests/test_agy_run_resolve_ipd_recursive.py`, and `tests/test_agy_run_resolve_spec_recursive.py` are removed via `git rm`.
    - All remaining test and conformance files referencing `agent_workflows.agy_run` or `aw agy exec` are updated cleanly: `tests/conformance_matrix.py` (remove `"agy exec"` exemption), `tests/test_flag_surface_uniformity.py` (remove `["agy", "exec"]`), `tests/test_shared_flag_honored.py` (remove `"agy exec"` exemption), `tests/test_agy_tool_name_precedence.py` (remove retired `agy_run._progress_messages` reader while keeping the remaining four live readers tested), `tests/test_artifact_id_runner_companions.py` (remove `agy_run` import and `TestE01AgyRunDualFormat` while keeping `work_cmd`/`partition`/`review_sequence` tests intact), `tests/test_completion.py` (remove `agy_run` import and `aw agy exec` completion assertions), `tests/test_agy_tools_graduation.py` (remove `agy_run`/`aw agy exec` tests while keeping `sessions`/`view`/`pwatch`/`run` routing tests), `tests/test_compat_migration_rollback.py` (`test_surface_agy_run_entry_points_removed`), and `tests/test_agent_turn_noninteractive_pty.py` (re-targeted to `agent_workflows.runners.agy` / `git_commit_helper` / `term` rather than deleted `agy_run`).
    - New behavioral tests in `tests/test_runner_parity_capabilities.py` (conforming to `GUIDING_PRINCIPLES.md` P16 with zero abstract syntax tree (AST) or source-text pins against production code) prove: (1) repeatable `--add-dir` validation/deduplication/freezing across `start`/`resume`/`prompt`, argv forwarding in `agent_workflows/runners/agy.py::run_agy_turn`, `OPENCODE_CONFIG_CONTENT` `permission.external_directory` merging in `agent_workflows/runners/oc.py`/`agent_workflows/lane_containment.py` (isolated and non-isolated), and fail-closed refusal for invalid dirs or hardened OS sandbox (`SandboxProfileError`); (2) shared Turn-2 `--audit`/`--verify` and `--verify-only`/`--audit-only` orchestration in `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` for both `aw agy prompt` and `aw oc prompt`, including session-ID continuity, same isolated `work_dir` reuse, non-zero Turn-1 skip of Turn 2, missing Turn-1 session fail-closed refusal, invalid flag combinations, and preserved single-turn default; (3) exit-0 terminal `result` classification in `agent_workflows/runners/agy.py::run_agy_turn` (in-workspace existing file downgrades to `rc = 0`, out-of-workspace / missing file / non-matching error fails closed with `rc != 0`, no-result-event exit-0 stays `rc = 0`); and (4) out-of-checkout wheel import smoke check confirms `agent_workflows/data/prompt-audit.md` and `agent_workflows/runners/{oc,agy}.py` load directly from the wheel.
    - Full-Set gates (`python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`) all pass with exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` already backs both `aw agy prompt` and `aw oc prompt` with session continuation (`--session`, `--continue`), worktree isolation (`--isolate-worktree`), and lightweight `aw runs` logging. Extending it once gives all current and future hosts identical Turn-2 audit semantics.
- `agent_workflows/runner_shared.py` does not define a monolithic `build_parser_core`; instead, `agent_workflows/runners/oc.py::build_parser` and `agent_workflows/runners/agy.py::build_parser` call shared flag-registration helpers such as `agent_workflows/runner_shared.py::register_run_policy_flags` and `add_output_mode_flags`. Adding `--add-dir` through a shared registration + normalization helper matches this pattern cleanly.
- `agent_workflows/lane_containment.py::build_permission_policy_env` constructs `OPENCODE_CONFIG_CONTENT` JavaScript Object Notation (JSON) with `{"permission": ...}` while merging operator-supplied config per worker lane containment spec `7ckptx` R4.3. Currently `PermissionPolicyRequest.policy`, `build_permission_policy_env`, `HostPostureRecord.requested`, `evaluate_policy_observation`, and `agent_workflows/runners/oc.py::observe_opencode_policy` are annotated as `dict[str, str]`; widening those value types to allow OpenCode's path-glob dict (`{"*": "deny", "<dir>": "allow", "<dir>/*": "allow"}`) keeps `mypy` and R4.2 policy observation clean.
- `agent_workflows/runners/agy.py::run_agy_turn` currently returns `process.wait()` without inspecting terminal `{"event": "result", "result": {...}}` payloads; classifying exit-0 `status != "SUCCESS"` payloads in `run_agy_turn` makes the benign `write_to_file` downgrade and non-benign fail-closed refusal real rather than vacuous.
- `agent_workflows/data/` already stores packaged non-Python resources (`research-models.toml`, `short-description-prompt.md`) automatically included in the wheel by `pyproject.toml` (`packages = ["agent_workflows"]`).
- `agent_workflows/command_surface.py` declares every CLI leaf for the fail-closed CI `output-conformance` gate (`tests/test_command_surface_declarations.py`, `tests/conformance_matrix.py`), and `agent_workflows/compat_migration.py` defines `STATUS_REMOVED = "removed"` for an explicit, maintainer-approved surface removal (`check_contract` requires the row to stay present with `status=STATUS_REMOVED`, non-empty `migration`, and a matching golden test name in `tests/test_compat_migration_rollback.py`).
- `tools/awphysical/` contains layout-migration scripts (`aw_layout_compare.py`, `aw_layout_inventory.py`, `aw_layout_postcheck.py`, `migration-scenarios.json`, `scenario-token-bindings.json`) that remain active and tested by `tests/test_awphysical_tools.py`. Only the six `tools/awphysical/agy-*.md` files belong to `agy_run.py` and are deleted here.

## Findings

Comparing `agent_workflows/agy_run.py` against `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` on 2026-12-05 established:
1. Repeatable `--add-dir <DIR>` was present only in `agent_workflows/agy_run.py`; neither `agent_workflows/runners/agy.py` nor `agent_workflows/runners/oc.py` accepted it.
2. Same-session Turn-2 audit (`--verify-only`/`--audit-only` and automatic Turn-2 follow-up on ad-hoc prompts/files) existed only in `agent_workflows/agy_run.py` (reading six files under `tools/awphysical/agy-*.md`, where `agy-general-audit-prompt.md` contained Antigravity-specific `write_to_file` and repo-specific `make test` instructions), while `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` ran a single turn.
3. `_is_sandboxed_repo_write_rejection` existed only in `agent_workflows/agy_run.py` to recover from Antigravity's benign `cortex tool write_to_file` artifact-path rejection when the file had already been written inside the repo via `run_command`, while `agent_workflows/runners/agy.py::run_agy_turn` did not yet classify exit-0 terminal `result` payloads with `status != "SUCCESS"`.
4. `--list-sessions` was merely a duplicate wrapper over `aw agy sessions` (`agent_workflows/agy_sessions.py`) and needs no porting.
5. Removing `agent_workflows/agy_run.py` and `aw agy exec` affects `agent_workflows/command_surface.py` (`CommandDeclaration(command="agy exec", ...)`), `tests/conformance_matrix.py`, `tests/test_flag_surface_uniformity.py`, `tests/test_shared_flag_honored.py`, `tests/test_agy_tool_name_precedence.py`, `tests/test_artifact_id_runner_companions.py`, `tests/test_completion.py`, `tests/test_agy_tools_graduation.py`, `tests/test_compat_migration_rollback.py`, and `tests/test_agent_turn_noninteractive_pty.py`, while top-level verb-first `aw exec` remains intact.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    PROMPT["aw <host> prompt / aw <host> run<br/>(--add-dir, --audit, --verify-only)"] --> SHARED["agent_workflows/runner_shared.py<br/>(add_dirs validation + run_adhoc_prompt_turn Turn-2)"]
    DATA["agent_workflows/data/prompt-audit.md<br/>(host-neutral, project-agnostic)"] --> SHARED
    SHARED --> AGY["agent_workflows/runners/agy.py<br/>(agy --add-dir + exit-0 result / write_to_file classifier)"]
    SHARED --> OC["agent_workflows/runners/oc.py + lane_containment.py<br/>(external_directory allowlist + hardened sandbox refusal)"]
    SHARED --> KIRO["Future agent_workflows/runners/kiro.py<br/>(Set kirorunner: dir allowlist + prompt Turn-2)"]
    REMOVE["Remove agy_run.py, aw agy exec, wrappers,<br/>and 6 tools/awphysical/agy-*.md"] --> CONTRACT["command_surface.py + compat_migration.py<br/>(STATUS_REMOVED) + CLI/test sync"]
```

1. **Repeatable `--add-dir <DIR>` (E-01):**
   - Add shared `--add-dir` registration and `normalize_add_dirs` validation helper in `agent_workflows/runner_shared.py`, wire it into `agent_workflows/runners/oc.py::build_parser`/`build_prompt_parser`, `agent_workflows/runners/agy.py::build_parser`/`build_prompt_parser`, and `agent_workflows/runner_shared.py::initialize_run_core` (freezing `options["add_dirs"]`).
   - Forward `--add-dir <dir>` in `agent_workflows/runners/agy.py::run_agy_turn`.
   - Widen permission-policy typing in `agent_workflows/lane_containment.py` (`PermissionPolicyRequest`, `build_permission_policy_env`, `HostPostureRecord`, `evaluate_policy_observation`) and `agent_workflows/runners/oc.py::observe_opencode_policy`; merge explicit `--add-dir` path-glob allow entries into `permission.external_directory` on isolated OpenCode turns while preserving default-deny for all other external paths and `permission.question = "deny"`, keep non-isolated OpenCode turns un-denied on `external_directory`, propagate `resolved.execution_profile` in `agent_workflows/runners/oc.py::main_prompt`, and raise `SandboxProfileError` in `agent_workflows/runners/oc.py::_apply_execution_profile` when hardened OS sandboxing is combined with `--add-dir`.
2. **Shared Turn-2 same-session prompt audit (E-02):**
   - Create host-neutral, project-agnostic `agent_workflows/data/prompt-audit.md` and a package-relative loader helper in `agent_workflows/runner_shared.py`.
   - Extend `agent_workflows/runner_shared.py::validate_adhoc_prompt_options` and `run_adhoc_prompt_turn` with `audit: bool = False` and `audit_only: bool = False` (rejecting `--audit-only` without `--session`/`--continue`, with `--isolate-worktree`, with `--audit`, or with prompt text/`--file`; skipping `resolve_adhoc_prompt_text` under `--audit-only`; skipping Turn 2 on non-zero Turn 1; failing closed if Turn 1 returns no `session_id` under `--audit`), and wire `--audit`/`--verify` and `--verify-only`/`--audit-only` on `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` prompt parsers.
3. **Antigravity exit-0 terminal result and `write_to_file` downgrade (E-03):**
   - Port `_SANDBOXED_WRITE_REJECTION_RE` and `_is_sandboxed_repo_write_rejection` into `agent_workflows/runners/agy.py` and inspect the terminal `result` event in `agent_workflows/runners/agy.py::run_agy_turn` when `returncode == 0` and `status` is non-empty and not `"SUCCESS"`: downgrade to `rc = 0` with a warning only when the rejected target resolves inside `agent_dir` and exists on disk, and fail closed (`rc = 1` with stderr error) otherwise while keeping no-`result`-event exit-0 stubs at `rc = 0`.
4. **Delete `agy_run.py` and coupled legacy surfaces (E-04):**
   - Delete `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` files via `git rm`.
   - Remove `aw agy exec` from `agent_workflows/cli.py`, `agent_workflows/completion.py`, and `agent_workflows/command_surface.py` (keeping top-level verb-first `aw exec` intact).
   - Update `agent_workflows/compat_migration.py` (`"agy-run-entry-points"` -> `STATUS_REMOVED`), `tools/README.md`, `docs/cli-output-contract.md`, and `CHANGELOG.md` (`## 2.0.0 (pending)`).
5. **Update tests and run whole-Set validation (E-05):**
   - Delete obsolete `tests/test_agy_run*.py`, update `tests/conformance_matrix.py`, `tests/test_flag_surface_uniformity.py`, `tests/test_shared_flag_honored.py`, `tests/test_agy_tool_name_precedence.py`, `tests/test_artifact_id_runner_companions.py`, `tests/test_completion.py`, `tests/test_agy_tools_graduation.py`, `tests/test_compat_migration_rollback.py`, and `tests/test_agent_turn_noninteractive_pty.py`, add `tests/test_runner_parity_capabilities.py`, and run full validation gates.

## Deferred / out of scope (with reason)

- Wiring `--add-dir` and `aw kiro prompt` Turn-2 audit into `agent_workflows/runners/kiro.py` is owned by downstream Set `kirorunner` (child plans `j3qvfz` and `gct15n`), which depends on `executed:468le0` and consumes `agent_workflows/runner_shared.py`'s shared helpers.
  - Carrier: j3qvfz
- Deleting non-`agy_run` layout-migration tools under `tools/awphysical/` (`aw_layout_*.py`, `migration-scenarios.json`, `scenario-token-bindings.json`) is excluded because they remain live and tested by `tests/test_awphysical_tools.py`.
  - Carrier-Declined: those files are unrelated to `agy_run.py`.

## Scope check

- Over-scope: no changes to non-`agy_run` files in `tools/awphysical/`, no removal of top-level verb-first `aw exec`, no Kiro implementation code (`kirorunner` owns Kiro), and no new external dependencies.
- Under-scope: none. All three maintainer-selected capabilities (`--add-dir`, Turn-2 prompt audit, `write_to_file` downgrade with fail-closed exit-0 result classification), full removal of `agy_run.py` and legacy wrappers, `command_surface.py`/`compat_migration.py` updates, all affected tests and conformance matrices, behavioral parity tests, out-of-checkout wheel verification, and whole-Set validation are included.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_adhoc_prompt_runner.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_tools_graduation.py tests/test_compat_migration_rollback.py tests/test_agent_turn_noninteractive_pty.py tests/test_completion.py tests/test_awphysical_tools.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_flag_surface_uniformity.py tests/test_shared_flag_honored.py tests/test_agy_tool_name_precedence.py tests/test_artifact_id_runner_companions.py`.
- Residual-reference check: `git grep -n -E '\bagy_run\b|aw agy exec|"agy exec"|antigravity_execute_ipd|agy-(execution|general|self|spec)-(preamble|audit-prompt)\.md' -- agent_workflows/ tools/ tests/` returns zero live references outside the explicit `STATUS_REMOVED` contract row and its test in `agent_workflows/compat_migration.py`/`tests/test_compat_migration_rollback.py` (and benign historical prose/fixture strings such as `tests/test_runwire_state_translation.py` `tmp_path / "agy_run"` or `tests/test_ipd_schema.py` prose fixture).
- Out-of-checkout wheel check: build a wheel into `<tmp>` (`python3 -m pip wheel --no-deps --no-build-isolation -w <tmp> .` or `python3 -m build --wheel --outdir <tmp>`), verify `agent_workflows/data/prompt-audit.md` and `agent_workflows/runners/{__init__,oc,agy}.py` appear in the wheel archive, and run from `<tmp>` outside the repository checkout (`cd <tmp> && PYTHONPATH=<wheel> python3 -c "import agent_workflows.runners.oc as oc, agent_workflows.runners.agy as agy, agent_workflows.runner_shared as rs; ..."` printing `oc.__file__`, `agy.__file__`, and asserting both load from `<wheel>` and the packaged `prompt-audit.md` loads cleanly).
- Whole-Set gates (per orchestrator `a1piov`): `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `tools/README.md` (remove `aw agy exec`, `tools/agy_run.py`, and `tools/antigravity_execute_ipd.py` sections and document `--add-dir` and `aw <host> prompt --audit` / `--verify-only`), `docs/cli-output-contract.md` (remove or mark removed the `- aw agy exec:` bullet at line 706), and `CHANGELOG.md` (add `- Added:` and `- Removed:` bullets under `## 2.0.0 (pending)` without rewriting historical entries), with zero em or en dashes in user-facing prose (`GUIDING_PRINCIPLES.md` P13).

## Open questions

### OQ-01: Should `aw <host> prompt` default to single-turn execution when `--audit` / `--verify-only` is not passed?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Existing `aw oc prompt` and `aw agy prompt` callers (and `tests/test_adhoc_prompt_runner.py`) expect single-turn execution by default; `--audit` / `--verify` opts into the same-session Turn-2 audit and `--verify-only` / `--audit-only` runs only Turn 2 on an existing session.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` output proving repeatable `--add-dir` validates/deduplicates/freezes `options["add_dirs"]`, forwards `--add-dir` to `agy`, merges explicit directory allow entries into `OPENCODE_CONFIG_CONTENT` `permission.external_directory` while keeping other external dirs denied on isolated lanes (and preserving `NON_ISOLATED_PERMISSION_POLICY` on non-isolated lanes), and refuses non-existent/non-directory paths or hardened OS sandboxes (`SandboxProfileError`) fail-closed.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_adhoc_prompt_runner.py` output proving `aw agy prompt` and `aw oc prompt` run Turn-2 same-session audit via host-neutral `agent_workflows/data/prompt-audit.md` on `--audit`/`--verify` (preserving isolated `work_dir`), skip Turn 2 on non-zero Turn 1, fail closed when Turn 1 returns no `session_id`, run audit-only on `--verify-only`/`--audit-only` with `--session`/`--continue` without requiring prompt text, refuse invalid flag combinations fail-closed (exit 2), and preserve single-turn default behavior.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_agy_runipd_cli.py` output proving `agent_workflows/runners/agy.py::run_agy_turn` downgrades exit-0 `cortex tool write_to_file` brain-directory rejections to `rc = 0` with a warning when the target file lies strictly inside `agent_dir` and exists on disk, fails closed (`rc != 0`) when the target is outside the workspace, missing on disk, or a non-matching terminal `result` error, and keeps exit-0 turns with no `result` event at `rc = 0`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `git status --short` / `git grep` output confirming `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, the six `tools/awphysical/agy-*.md` files, and `aw agy exec` (including `command_surface.py` and `conformance_matrix.py`) are removed while top-level `aw exec` remains intact, and (2) `python3 -m pytest tests/test_compat_migration_rollback.py tests/test_agy_tools_graduation.py tests/test_completion.py tests/test_awphysical_tools.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_flag_surface_uniformity.py tests/test_shared_flag_honored.py tests/test_agy_tool_name_precedence.py tests/test_artifact_id_runner_companions.py` passing with `"agy-run-entry-points"` explicitly at `STATUS_REMOVED`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner output from (1) wheel build into `<tmp>` and out-of-checkout (`cd <tmp>`) isolated import/resource check proving `agent_workflows/data/prompt-audit.md` and `agent_workflows.runners.{oc,agy}` load from `<wheel>` (pasting `.__file__` paths), (2) `python3 -m pytest`, (3) `make test-all`, (4) `make typecheck`, and (5) `aw check all --agent` and `aw sanitize --agent` returning exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Porting `--add-dir`, shared Turn-2 prompt audit, and Antigravity's `write_to_file` rejection downgrade must land in the same Implementation Plan Document (IPD) that removes `agent_workflows/agy_run.py`, `aw agy exec`, and the `tools/agy_run.py` wrappers so no capability is lost between commits and the compatibility and command-surface contracts transition cleanly to `STATUS_REMOVED`.

Execute only after human approval and after child `4y1cs3` reaches `executed` (`item_dependencies: executed:4y1cs3`). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/468le0.jsonl`): `agent_workflows/data/prompt-audit.md`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/lane_containment.py`, `agent_workflows/agy_run.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/command_surface.py`, `agent_workflows/compat_migration.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, `tools/awphysical/agy-execution-preamble.md`, `tools/awphysical/agy-general-audit-prompt.md`, `tools/awphysical/agy-general-preamble.md`, `tools/awphysical/agy-self-audit-prompt.md`, `tools/awphysical/agy-spec-audit-prompt.md`, `tools/awphysical/agy-spec-preamble.md`, `tools/README.md`, `CHANGELOG.md`, `docs/`, `tests/conformance_matrix.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_adhoc_prompt_runner.py`, `tests/test_agy_run.py`, `tests/test_agy_run_resolve_ipd_recursive.py`, `tests/test_agy_run_resolve_spec_recursive.py`, `tests/test_agy_tools_graduation.py`, `tests/test_agy_tool_name_precedence.py`, `tests/test_artifact_id_runner_companions.py`, `tests/test_compat_migration_rollback.py`, `tests/test_agent_turn_noninteractive_pty.py`, `tests/test_completion.py`, `tests/test_flag_surface_uniformity.py`, `tests/test_shared_flag_honored.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, and `.aw/records/plans/pending/20261205-runnerspkg-02-468le0-port-agy-run-capabilities-across-runners-and-remove-legacy-a.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste actual runner output for every check claimed in `V-01`..`V-05`; never claim success you did not run. Commit only scoped changes with `aw commit 468le0 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 468le0 --actor <agent/model> --message <summary> --apply` after every validation item passes.

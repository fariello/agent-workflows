---
id: 468le0
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/468le0.jsonl; use `aw show 468le0`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Port agy_run capabilities across runners and remove legacy agy_run

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Port the three remaining capabilities of `agent_workflows/agy_run.py` into the unified runner architecture for cross-host runner parity (repeatable `--add-dir <DIR>`, shared same-session Turn-2 prompt audit `--audit`/`--verify-only`, and Antigravity's benign `write_to_file` rejection downgrade), then delete `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files with an explicit `STATUS_REMOVED` update in `agent_workflows/compat_migration.py` (per maintainer ruling `a1piov` `OQ-02`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Repeatable --add-dir across runners

- [ ] E-01 Add repeatable `--add-dir <DIR>` to shared runner argument parsing and options (`agent_workflows/runner_shared.py`), Antigravity (`agent_workflows/runners/agy.py`), and OpenCode (`agent_workflows/runners/oc.py` + `agent_workflows/lane_containment.py`).
  - Depends on: none
  - Expected outcome:
    - Both `aw <host> run` (`runner_shared.py::build_parser_core` and `initialize_run_core`) and `aw <host> prompt` (`runners/agy.py::build_prompt_parser` and `runners/oc.py::build_prompt_parser`) accept repeatable `--add-dir <DIR>`, normalizing each directory path and storing `options["add_dirs"]` (deduplicated resolved paths, refusing non-existent or non-directory paths fail-closed before launch).
    - `agent_workflows/runners/agy.py::run_agy_turn` forwards `--add-dir <resolved-dir>` (repeatable) into the `agy` argv for both queue runs and ad-hoc prompt turns.
    - `agent_workflows/runners/oc.py::run_opencode` and `agent_workflows/lane_containment.py::build_permission_policy_env` translate `options["add_dirs"]` into explicit per-directory `permission.external_directory` allow entries inside `OPENCODE_CONFIG_CONTENT` (preserving wildcard denial for all other external directories on isolated lanes and preserving `permission.question = "deny"` on all unattended turns); if a hardened OS sandbox `execution_profile` is requested alongside `--add-dir` and cannot expose those directories cleanly, launch refuses fail-closed rather than silently dropping `--add-dir`.
  - Execution state: pending

### Task group 2: Shared Turn-2 same-session prompt audit

- [ ] E-02 Package the general prompt-audit template under `agent_workflows/data/` and add shared same-session Turn-2 audit controls (`--audit` / `--verify` and `--verify-only` / `--audit-only`) to `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` for both `aw agy prompt` and `aw oc prompt`.
  - Depends on: E-01
  - Expected outcome:
    - A host-neutral audit prompt template (e.g. `agent_workflows/data/prompt-audit.md`, derived from `tools/awphysical/agy-general-audit-prompt.md` with host-neutral wording and loaded via `Path(__file__).resolve().parent / "data" / ...` so wheel installs resolve it identically to source checkouts) is packaged under `agent_workflows/data/`.
    - `aw agy prompt` and `aw oc prompt` accept `--audit` / `--verify` (run Turn 1, then run a Turn-2 skeptical verification audit in the exact `session_id` returned by Turn 1) and `--verify-only` / `--audit-only` (skip Turn 1 and run only the Turn-2 skeptical audit against an existing `--session <ID>` or `--continue`, refusing fail-closed if neither `--session` nor `--continue` is supplied, and refusing incompatible combinations such as `--audit-only` with `--isolate-worktree` or with conflicting prompt text).
    - When neither `--audit` nor `--verify-only` is passed, `aw agy prompt` and `aw oc prompt` preserve existing single-turn behavior without regression.
    - `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` owns the Turn-2 orchestration, session handoff, and state/report recording once so `runners/agy.py`, `runners/oc.py`, and future `runners/kiro.py` share identical behavior.
  - Execution state: pending

### Task group 3: Antigravity write_to_file rejection downgrade

- [ ] E-03 Port `_is_sandboxed_repo_write_rejection` from `agent_workflows/agy_run.py` into `agent_workflows/runners/agy.py` so benign exit-0 `cortex tool write_to_file` brain-directory rejections are downgraded to success only when the rejected target path is inside the active turn workspace and exists on disk.
  - Depends on: E-01
  - Expected outcome:
    - `agent_workflows/runners/agy.py` classifies an Antigravity terminal `result` event with `returncode == 0`, `status != "SUCCESS"`, and error matching the exact `cortex tool write_to_file: <path> is not a valid artifact path; artifacts must be in <brain_dir>` pattern as benign ONLY when the resolved target path lies strictly within the active turn `work_dir` (or repo root when non-isolated) and exists on disk, logging a clear warning and treating the turn as successful.
    - Paths outside the active workspace or files that do not exist on disk remain hard failures (never downgraded).
    - OpenCode (`runners/oc.py`) does not duplicate this Antigravity-specific regex because OpenCode never emits Antigravity Cortex brain-directory errors.
  - Execution state: pending

### Task group 4: Remove legacy agy_run.py, wrappers, and update compatibility contract

- [ ] E-04 Remove `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files, and update `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/compat_migration.py`, `tools/README.md`, and `docs/` / `CHANGELOG.md`.
  - Depends on: E-02, E-03
  - Expected outcome:
    - `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and `tools/awphysical/agy-{execution-preamble,general-audit-prompt,general-preamble,self-audit-prompt,spec-audit-prompt,spec-preamble}.md` are deleted via `git rm` with no shims or aliases left behind.
    - `agent_workflows/cli.py` and `agent_workflows/completion.py` remove the `aw agy exec` subcommand and its parser/completion forwarding while keeping `aw agy run`, `aw agy prompt`, `aw agy review`, `aw agy sessions`, `aw agy view`, `aw agy integrate`, and `aw agy profile` intact.
    - `agent_workflows/compat_migration.py` transitions the `"agy-run-entry-points"` `CompatSurface` row to `status=STATUS_REMOVED` with an explicit migration note pointing operators to `aw agy run` and `aw agy prompt` and referencing `test_surface_agy_run_entry_points_removed` (satisfying `check_contract` and `detect_unspecified_break` with zero unspecified breaks).
    - `tools/README.md`, `CHANGELOG.md`, and any docs referencing `aw agy exec` or `tools/agy_run.py` are updated accurately with zero em or en dashes in user-facing prose (`GUIDING_PRINCIPLES.md` P13).
  - Execution state: pending

### Task group 5: Behavioral tests and whole-Set validation

- [ ] E-05 Remove obsolete `agy_run.py` test files, update affected tests, add behavioral parity tests for `--add-dir`, Turn-2 prompt audit, and `write_to_file` rejection downgrade, and run whole-Set validation per orchestrator `a1piov`.
  - Depends on: E-04
  - Expected outcome:
    - Obsolete test files `tests/test_agy_run.py`, `tests/test_agy_run_resolve_ipd_recursive.py`, and `tests/test_agy_run_resolve_spec_recursive.py` are removed; `tests/test_agy_tools_graduation.py`, `tests/test_compat_migration_rollback.py` (`test_surface_agy_run_entry_points_removed`), and `tests/test_agent_turn_noninteractive_pty.py` (re-targeted to `agent_workflows.runners.agy` / `git_commit_helper` / `term` rather than deleted `agy_run`) are updated.
    - New behavioral tests (e.g. `tests/test_runner_parity_capabilities.py`, conforming to `GUIDING_PRINCIPLES.md` P16 with zero AST/source-text pins) prove: (1) repeatable `--add-dir` validation, argv forwarding in `runners/agy.py`, `OPENCODE_CONFIG_CONTENT` `permission.external_directory` merging in `runners/oc.py`/`lane_containment.py`, and fail-closed refusal for invalid dirs or incompatible hardened sandbox; (2) shared Turn-2 `--audit` and `--verify-only` orchestration in `run_adhoc_prompt_turn` for both `aw agy prompt` and `aw oc prompt`, including session-ID continuity and fail-closed flag validation; (3) benign `write_to_file` rejection downgrade in `runners/agy.py` (in-workspace existing file downgrades, out-of-workspace or missing file still fails); and (4) wheel import smoke check confirms `agent_workflows/data/prompt-audit.md` and `agent_workflows/runners/{oc,agy}.py` ship cleanly.
    - Full-Set gates (`python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`) all pass with exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` already backs both `aw agy prompt` and `aw oc prompt` with session continuation (`--session`, `--continue`), worktree isolation (`--isolate-worktree`), and lightweight `aw runs` logging. Extending it once gives all current and future hosts identical Turn-2 audit semantics.
- `agent_workflows/lane_containment.py::build_permission_policy_env` constructs `OPENCODE_CONFIG_CONTENT` JSON with `{"permission": ...}` while merging operator-supplied config per spec `7ckptx` R4.3. In OpenCode, `permission.external_directory` accepts a path-glob map (for example `{"*": "deny", "<dir>": "allow", "<dir>/*": "allow"}` on isolated lanes) so explicit `--add-dir` paths can be permitted without opening unrelated external directories.
- `agent_workflows/data/` already stores packaged non-Python resources (`research-models.toml`, `short-description-prompt.md`) automatically included in the wheel by `pyproject.toml` (`packages = ["agent_workflows"]`).
- `agent_workflows/compat_migration.py` defines `STATUS_REMOVED = "removed"` specifically for an explicit, maintainer-approved surface removal; `check_contract` requires the row to stay present with `status=STATUS_REMOVED`, non-empty `migration`, and a matching golden test name in `tests/test_compat_migration_rollback.py`.
- `tools/awphysical/` contains layout-migration scripts (`aw_layout_compare.py`, `aw_layout_inventory.py`, `aw_layout_postcheck.py`, `migration-scenarios.json`, `scenario-token-bindings.json`) that remain active and tested by `tests/test_awphysical_tools.py`. Only the six `tools/awphysical/agy-*.md` files belong to `agy_run.py` and are deleted here.

## Findings

Comparing `agent_workflows/agy_run.py` against `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` on 2026-12-05 established four exact gaps:
1. Repeatable `--add-dir <DIR>` was present only in `agy_run.py`; neither `runners/agy.py` nor `runners/oc.py` accepted it.
2. Same-session Turn-2 audit (`--verify-only`/`--audit-only` and automatic Turn-2 follow-up on ad-hoc prompts/files) existed only in `agy_run.py` (reading six files under `tools/awphysical/agy-*.md`), while `run_adhoc_prompt_turn` ran a single turn.
3. `_is_sandboxed_repo_write_rejection` existed only in `agy_run.py` to recover from Antigravity's benign `cortex tool write_to_file` artifact-path rejection when the file had already been written inside the repo via `run_command`.
4. `--list-sessions` was merely a duplicate wrapper over `aw agy sessions` (`agent_workflows/agy_sessions.py`) and needs no porting.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    PROMPT["aw <host> prompt / aw <host> run<br/>(--add-dir, --audit, --verify-only)"] --> SHARED["runner_shared.py<br/>(add_dirs validation + run_adhoc_prompt_turn Turn-2)"]
    DATA["agent_workflows/data/prompt-audit.md"] --> SHARED
    SHARED --> AGY["runners/agy.py<br/>(agy --add-dir + write_to_file downgrade)"]
    SHARED --> OC["runners/oc.py + lane_containment.py<br/>(OPENCODE_CONFIG_CONTENT external_directory allowlist)"]
    SHARED --> KIRO["Future runners/kiro.py (Set kirorunner)<br/>(lane-local custom-agent dir allowlist + prompt Turn-2)"]
```

1. **Repeatable `--add-dir <DIR>` (E-01):**
   - Add `--add-dir` (action `append`, validated as existing directories, resolved and deduplicated) to `runner_shared.py::build_parser_core`, `initialize_run_core`, and both hosts' `build_prompt_parser`/`main_prompt`.
   - Forward `--add-dir <dir>` in `runners/agy.py::run_agy_turn`.
   - Extend `lane_containment.py::build_permission_policy_env` and `runners/oc.py::run_opencode` to allow listed `--add-dir` paths in `permission.external_directory` while retaining default-deny for all other external paths on isolated turns and failing closed if a hardened OS sandbox cannot honor `--add-dir`.
2. **Shared Turn-2 same-session prompt audit (E-02):**
   - Create `agent_workflows/data/prompt-audit.md` and helper loader in `runner_shared.py`.
   - Extend `runner_shared.py::run_adhoc_prompt_turn` with `audit: bool = False` and `audit_only: bool = False` (rejecting `--audit-only` without `--session`/`--continue` or with `--isolate-worktree`), and wire `--audit`/`--verify` and `--verify-only`/`--audit-only` on `runners/agy.py` and `runners/oc.py` prompt parsers.
3. **Antigravity `write_to_file` downgrade (E-03):**
   - Port `_SANDBOXED_WRITE_REJECTION_RE` and `_is_sandboxed_repo_write_rejection` into `agent_workflows/runners/agy.py` and apply it in `run_agy_turn` only when `returncode == 0`, `status != "SUCCESS"`, the path resolves inside the active turn workspace, and the file exists on disk.
4. **Delete `agy_run.py` and coupled legacy surfaces (E-04):**
   - Delete `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` files.
   - Remove `aw agy exec` from `agent_workflows/cli.py` and `agent_workflows/completion.py`.
   - Update `agent_workflows/compat_migration.py` (`"agy-run-entry-points"` -> `STATUS_REMOVED`), `tools/README.md`, and `CHANGELOG.md`.
5. **Update tests and run whole-Set validation (E-05):**
   - Delete obsolete `tests/test_agy_run*.py`, update `tests/test_agy_tools_graduation.py`, `tests/test_compat_migration_rollback.py`, and `tests/test_agent_turn_noninteractive_pty.py`, add `tests/test_runner_parity_capabilities.py`, and run full validation gates.

## Deferred / out of scope (with reason)

- Wiring `--add-dir` and `aw kiro prompt` Turn-2 audit into `agent_workflows/runners/kiro.py` is owned by Set `kirorunner` (`j3qvfz` and `gct15n`), which depends on `executed:468le0` and consumes `runner_shared.py`'s shared helpers.
  - Carrier: j3qvfz
- Deleting non-`agy_run` layout-migration tools under `tools/awphysical/` (`aw_layout_*.py`, `migration-scenarios.json`, `scenario-token-bindings.json`) is excluded because they remain live and tested by `tests/test_awphysical_tools.py`.
  - Carrier-Declined: those files are unrelated to `agy_run.py`.

## Scope check

- Over-scope: no changes to non-`agy_run` files in `tools/awphysical/`, no Kiro implementation code (`kirorunner` owns Kiro), and no new external dependencies.
- Under-scope: none. All three maintainer-selected capabilities (`--add-dir`, Turn-2 prompt audit, `write_to_file` downgrade), full removal of `agy_run.py` and legacy wrappers, `compat_migration.py` `STATUS_REMOVED` update, behavioral tests, and whole-Set validation are included.

## Required tests / validation

- Focused suites: `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_adhoc_prompt_runner.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_tools_graduation.py tests/test_compat_migration_rollback.py tests/test_agent_turn_noninteractive_pty.py tests/test_completion.py tests/test_awphysical_tools.py`.
- Residual-reference check: `git grep -n -E '\bagy_run\b|aw agy exec|antigravity_execute_ipd|agy-(execution|general|self|spec)-(preamble|audit-prompt)\.md' -- agent_workflows/ tools/ tests/` returns zero live references outside the explicit `STATUS_REMOVED` contract row and its test in `compat_migration.py`/`test_compat_migration_rollback.py`.
- Wheel check: build wheel into a temp directory and verify `agent_workflows/data/prompt-audit.md` and `agent_workflows/runners/{oc,agy}.py` ship and load cleanly outside the checkout.
- Whole-Set gates (per orchestrator `a1piov`): `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `tools/README.md` and `CHANGELOG.md` (documenting the removal of `aw agy exec`, `tools/agy_run.py`, and `tools/antigravity_execute_ipd.py` and the cross-host `--add-dir` and `aw <host> prompt --audit` / `--verify-only` features, with zero em or en dashes per `GUIDING_PRINCIPLES.md` P13). Check `docs/` for any stale `aw agy exec` or `tools/agy_run.py` references and update them if present.

## Open questions

### OQ-01: Should `aw <host> prompt` default to single-turn execution when `--audit` / `--verify-only` is not passed?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Existing `aw oc prompt` and `aw agy prompt` callers (and `tests/test_adhoc_prompt_runner.py`) expect single-turn execution by default; `--audit` / `--verify` opts into the same-session Turn-2 audit and `--verify-only` / `--audit-only` runs only Turn 2 on an existing session.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` output proving repeatable `--add-dir` forwards `--add-dir` to `agy`, merges explicit directory allow entries into `OPENCODE_CONFIG_CONTENT` `permission.external_directory` while keeping other external dirs denied on isolated lanes, and refuses non-existent dirs or incompatible hardened sandboxes fail-closed.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_adhoc_prompt_runner.py` output proving `aw agy prompt` and `aw oc prompt` run Turn-2 same-session audit via `agent_workflows/data/prompt-audit.md` on `--audit`/`--verify`, run audit-only on `--verify-only`/`--audit-only` with `--session`/`--continue`, refuse invalid flag combinations fail-closed, and preserve single-turn default behavior.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual `python3 -m pytest tests/test_runner_parity_capabilities.py tests/test_agy_runipd_cli.py` output proving `runners/agy.py` downgrades exit-0 `cortex tool write_to_file` brain-dir rejections to success when the target file lies inside the active workspace and exists on disk, and fails closed when the target is outside the workspace or missing on disk.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `git status --short` / `git grep` output confirming `agent_workflows/agy_run.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, the six `tools/awphysical/agy-*.md` files, and `aw agy exec` are removed, and (2) `python3 -m pytest tests/test_compat_migration_rollback.py tests/test_agy_tools_graduation.py tests/test_completion.py tests/test_awphysical_tools.py` passing with `"agy-run-entry-points"` explicitly at `STATUS_REMOVED`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner output from (1) wheel build and isolated import/resource check (`agent_workflows/data/prompt-audit.md`, `agent_workflows.runners.oc`, `agent_workflows.runners.agy`), (2) `python3 -m pytest`, (3) `make test-all`, (4) `make typecheck`, and (5) `aw check all --agent` and `aw sanitize --agent` returning exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Porting `--add-dir`, shared Turn-2 prompt audit, and Antigravity's `write_to_file` rejection downgrade must land in the same plan that removes `agent_workflows/agy_run.py`, `aw agy exec`, and the `tools/agy_run.py` wrappers so no capability is lost between commits and the compatibility contract transitions cleanly to `STATUS_REMOVED`.

Execute only after human approval and after child `4y1cs3` reaches `executed` (`item_dependencies: executed:4y1cs3`). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/468le0.jsonl`): `agent_workflows/data/prompt-audit.md`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/lane_containment.py`, `agent_workflows/agy_run.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/compat_migration.py`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, `tools/awphysical/agy-execution-preamble.md`, `tools/awphysical/agy-general-audit-prompt.md`, `tools/awphysical/agy-general-preamble.md`, `tools/awphysical/agy-self-audit-prompt.md`, `tools/awphysical/agy-spec-audit-prompt.md`, `tools/awphysical/agy-spec-preamble.md`, `tools/README.md`, `CHANGELOG.md`, `docs/`, `tests/test_runner_parity_capabilities.py`, `tests/test_adhoc_prompt_runner.py`, `tests/test_agy_run.py`, `tests/test_agy_run_resolve_ipd_recursive.py`, `tests/test_agy_run_resolve_spec_recursive.py`, `tests/test_agy_tools_graduation.py`, `tests/test_compat_migration_rollback.py`, `tests/test_agent_turn_noninteractive_pty.py`, `tests/test_completion.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, and `.aw/records/plans/pending/20261205-runnerspkg-02-468le0-port-agy-run-capabilities-across-runners-and-remove-legacy-a.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste actual runner output for every check claimed in `V-01`..`V-05`; never claim success you did not run. Commit only scoped changes with `aw commit 468le0 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 468le0 --actor <agent/model> --message <summary> --apply` after every validation item passes.

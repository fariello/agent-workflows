---
id: 24miw-ken50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/24miw-ken50.jsonl; use `aw show 24miw-ken50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire deterministic auto-closeout into direct aw ipd finalize, retire_orchestrator, and retirement setters

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `agent_workflows/autoclose.py::run_autoclose_for_plan` into every direct `aw ipd` terminal-transition path: manual `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py::finalize`), direct Set orchestrator retirement (`agent_workflows/ipd_lifecycle.py::retire_orchestrator`), and manual plan retirement (`aw ipd set superseded` / `aw ipd set not-executed` in `agent_workflows/status_set.py::run_set_command`), with an opt-out `--no-auto-close` command-line interface (CLI) flag registered in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (backlog `24nub-wum69`). Verify every direct closeout path, dry-run/commit behavior, fail-closed refusal, and zero-agent guarantee in `tests/test_autoclose_lifecycle_hooks.py`.

```mermaid
flowchart TD
    A["Direct aw ipd terminal command"] --> B{"Which path?"}
    B -->|aw ipd finalize --apply| C["ipd_lifecycle.finalize lands executed plan commit and releases finalize lock"]
    B -->|retire_orchestrator apply=True| D["ipd_lifecycle.retire_orchestrator lands orchestrator commit and releases finalize lock"]
    B -->|aw ipd set superseded or not-executed| E["status_set.run_set_command writes retirement move and closes _meta_scan"]
    C --> F{"auto_close enabled and not companion-lane-staged?"}
    D --> F
    E --> G{"not dry_run and not no_auto_close?"}
    F -->|Yes| H["autoclose.run_autoclose_for_plan(commit_mode=worktree if git-backed else defer)"]
    F -->|No| I["Skip auto-closeout (caller owns split-tree closeout)"]
    G -->|Yes| J["autoclose.run_autoclose_for_plan(commit_mode=defer); fold touched_paths into _offer_self_commit"]
    G -->|No| K["Skip auto-closeout"]
    H --> L["Record structured evidence and concise diagnostics; never fail committed plan"]
    J --> L
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator`

- [x] E-01 Add `auto_close: bool = True` to `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator` and run deterministic closeout after a committed `EXIT_OK` transition.
  1. Add keyword-only parameter `auto_close: bool = True` to `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator`, and pass `auto_close=not bool(getattr(args, "no_auto_close", False))` from `agent_workflows/ipd_lifecycle.py::_run_finalize_impl` (invoked by `run_finalize`).
  2. Run the closeout hook ONLY AFTER the `try ... finally: release_finalize_lock(...)` block has released all finalize locks (never while the finalize lock is held, avoiding lock-ordering contention with `land_worktree_commit`), and ONLY when `apply=True`, `auto_close=True`, `result.exit_code == EXIT_OK`, and `storage_ctx.mode != "companion-lane-staged"`. Select `commit_mode="worktree"` when `storage_ctx.git_root is not None` and `storage_ctx.mode != "external-unversioned"`, else `commit_mode="defer"` (supporting non-git and unversioned external-records checkouts).
  3. Invoke `agent_workflows/autoclose.py::run_autoclose_for_plan(repo_root, plan_id, plan_path=dest_path, actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR, run_id=run_id, commit_mode=..., policy_allow=policy_allow, policy_deny=policy_deny, env=env)`. Always use `autoclose.DEFAULT_AUTOCLOSE_ACTOR` (never forward an arbitrary human-looking caller `actor` into automated `lifecycle_policy` evaluation, which refuses human-looking automated actors under spec `96neb-muh63` Section 8.3).
  4. Never invoke `autoclose` when `apply=False` (dry run), when `_finalize_transaction` returned non-OK (`EXIT_FINDINGS` or `EXIT_CANNOT_RUN`), or when `storage_ctx.mode == "companion-lane-staged"` (staged external-records lanes close at coordinator integration).
  5. Attach the structured summary (`backlog_results`, `spec_results`, `diagnostics`) to `result.evidence["autoclose"]`, append concise human-readable lines in `_run_finalize_impl` for closed parents (with cited evidence and commit SHA) and refused parents (naming what remains), and catch unexpected errors fail-closed so an already-committed plan finalize still returns `EXIT_OK`.
  - Depends on: none
  - Expected outcome: Manual `aw ipd finalize --apply` (including with a human `--actor`) and direct `ipd_lifecycle.retire_orchestrator(..., apply=True)` automatically close eligible parent backlog items and specs after releasing finalize locks with zero agent turns, leave ineligible parents untouched with concise diagnostics, and perform zero mutations on dry runs or when `auto_close=False`.
  - Execution state: performed

### Task group 2: Wire `status_set` retirement hook and CLI `--no-auto-close` option

- [x] E-02 Wire deterministic auto-closeout into `agent_workflows/status_set.py::run_set_command` for plan retirements (`superseded` and `not-executed`).
  1. Inside `agent_workflows/status_set.py::run_set_command`, place the auto-closeout pass AFTER `finally: _meta_scan.close()` (so `autoclose` never reads the stale pre-retirement `artifact_meta.scan_once()` cache where the retired plan still appears `pending`) and BEFORE the `if ctx.is_agent or ctx.is_json:` / `_offer_self_commit` branches. When `not is_dry_run` and `not getattr(args, "no_auto_close", False)` and `_has_retired_plans`, iterate over each retired plan result (`rec.record_type == "plans" and norm_stat in ("superseded", "not-executed") and changed`).
  2. Call `agent_workflows/autoclose.py::run_autoclose_for_plan(repo_root, plan_id6, plan_path=dest_path, actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR, commit_mode="defer", policy_allow=..., policy_deny=...)` (using `autoclose.DEFAULT_AUTOCLOSE_ACTOR` rather than `args.actor` / `"aw set"`, so `lifecycle_policy` evaluates the closeout honestly as automated under `C-7`).
  3. Fold every returned path in `autoclose_res.touched_paths` (moved backlog/spec files and updated `.aw/records/meta/<id6>.jsonl` logs) into `touched_paths` and JSON/agent `changes` BEFORE `_offer_self_commit` runs, so `--no-commit`, `--commit`, and interactive self-commit all include the auto-closed records atomically without making a surprise separate commit under `--no-commit`.
  4. Surface closed parents in human output and `CommandResult.data["autoclose"]` (for `--agent` and `--json`), and emit concise diagnostics for refused parents without changing the retirement command's exit code.
  5. Ensure `agent_workflows/status_set.py::_delegate_plan_executed_to_finalize` forwards `auto_close=not bool(getattr(args, "no_auto_close", False))` into `ipd_lifecycle.finalize` when `aw set executed` / `aw ipd set executed` delegates into finalize.
  - Depends on: E-01
  - Expected outcome: Running `aw ipd set superseded <plan>` or `aw ipd set not-executed <plan>` evaluates parent backlog items and specs deterministically against freshly updated metadata, closes eligible parents whose retired carrier has an executed replacement, respects `--no-commit` and `--dry-run`, and emits concise diagnostics when a parent cannot close.
  - Execution state: performed

- [x] E-03 Add `--no-auto-close` CLI flag in `agent_workflows/cli.py` and synchronize `agent_workflows/command_surface.py` for `aw ipd finalize`, `aw ipd set`, and `aw set`.
  1. Register `--no-auto-close` (`action="store_true"`, `default=False`) on the `ipd finalize`, `ipd set`, and top-level `set` parsers in `agent_workflows/cli.py`, with concise help text explaining that it skips the post-transition deterministic backlog/spec auto-closeout pass.
  2. Add `"--no-auto-close"` to `legacy_flags` on the `"ipd finalize"`, `"ipd set"`, and `"set"` entries in `agent_workflows/command_surface.py::COMMAND_INVENTORY` so declaration-parity tests (`tests/test_command_surface_declarations.py`) remain synchronized with `cli.py`.
  3. Verify command-surface help and existing CLI declaration tests remain green.
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd finalize --help`, `aw ipd set --help`, and `aw set --help` document `--no-auto-close`, `command_surface.COMMAND_INVENTORY` declares `--no-auto-close` on all three commands, and passing `--no-auto-close` suppresses auto-closeout cleanly on all three commands.
  - Execution state: performed

### Task group 3: Add end-to-end behavioral tests for direct lifecycle hooks

- [x] E-04 Create `tests/test_autoclose_lifecycle_hooks.py` proving deterministic zero-agent backlog and spec auto-closeout across all direct `aw ipd` lifecycle paths.
  1. Manual `aw ipd finalize --apply` tests:
     - Finalizing the last linked plan of a `graduated` backlog item (including with a human-looking `--actor`) transitions the backlog item to `done` with cited executed Implementation Plan Document (IPD) path and commit SHA; finalizing the first of two plans leaves the backlog item `graduated` with a diagnostic naming the pending sibling.
     - Finalizing the last linked plan of an `approved` spec advances it `approved -> implementing -> implemented` with the executed plan as `--evidence`; finalizing the last linked plan of an `implementing` spec advances it `implementing -> implemented`.
     - Finalizing a plan for a spec with `[Deferred]` IDs leaves the spec untouched and emits a concise diagnostic while `aw ipd finalize` still exits `0`.
     - Dry-run `aw ipd finalize` (without `--apply`) and `--no-auto-close` (on both `aw ipd finalize` and `aw set executed`) leave parent backlog items and specs untouched.
  2. Direct `ipd_lifecycle.retire_orchestrator(..., apply=True)` tests:
     - Retiring an Order-00 orchestrator whose Set implements an `approved` or `implementing` spec (and/or `graduated` backlog item) advances the spec to `implemented` citing the executed orchestrator path as `--evidence` and closes the backlog item to `done` with commit SHA.
     - `apply=False` and `auto_close=False` leave parent artifacts untouched.
  3. Hand retirement `aw ipd set superseded` and `aw ipd set not-executed` tests:
     - Retiring a pending sibling plan to `superseded` when its replacement (`supersedes: <old>`) is already `executed` closes the parent backlog item to `done` (and spec to `implemented`), respecting `--no-commit` vs `--commit` and verifying `touched_paths` folding.
     - Retiring a sibling plan to `not-executed` without a live replacement leaves the parent backlog item `graduated` and parent spec `implementing` with a concise refusal diagnostic.
  4. Zero-Large-Language-Model (LLM) / zero-agent / zero-network assertion: guard `socket.create_connection` and external agent subprocesses during all direct hook tests to prove zero LLM, agent-subprocess, or network calls occur.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_autoclose_lifecycle_hooks.py`, `tests/test_command_surface_declarations.py`, existing finalize/orchestrator/status_set tests, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and scoped `aw check plans 24miw-ken50` plus `aw sanitize --agent` all pass with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; use `-o addopts=""` only for narrowed runs.
- Tests drive real CLI/Python entrypoints and inspect files, metadata logs, exit codes, and git commits; never use source-inspection tests (`GEMINI.md` rule 6).
- Commit through `aw commit 24miw-ken50 -- <paths>`; never push.
- `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator` hold exclusive finalize locks across `_finalize_transaction`; post-commit hooks that invoke `land_worktree_commit` must run AFTER `finally: release_finalize_lock(...)` completes.
- `agent_workflows/status_set.py::run_set_command` holds a frozen `artifact_meta.scan_once()` cache inside its `try ... finally: _meta_scan.close()` block and owns commit behavior via `_offer_self_commit(args, repo_root, touched_paths, ...)`, so the retirement closeout hook must run AFTER `_meta_scan.close()` with `commit_mode="defer"` and fold its `touched_paths` before `_offer_self_commit`.
- `agent_workflows/lifecycle_policy.py::evaluate_transition` refuses human-looking actors on automated transitions (`spec 96neb-muh63` Section 8.3), so direct hooks must pass `autoclose.DEFAULT_AUTOCLOSE_ACTOR` (never the caller's human `--actor` or `"aw set"`).

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator` finalize the plan via `_finalize_transaction` inside `try ... finally: release_finalize_lock(...)`, then return `FinalizeResult(EXIT_OK, ...)` without checking parent backlog items or specs. | `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/ipd_lifecycle.py::retire_orchestrator` | Adding an `auto_close: bool = True` post-commit hook AFTER `release_finalize_lock(...)` (selecting `commit_mode="worktree"` for git-backed repos and `"defer"` for non-git/unversioned repos) closes manual finalize and direct orchestrator retirement gaps cleanly without lock contention. |
| F-02 | `agent_workflows/status_set.py::run_set_command` detects `_has_retired_plans` inside a `try ... finally: _meta_scan.close()` block and commits via `_offer_self_commit` afterward. | `agent_workflows/status_set.py::run_set_command` | Invoking `autoclose.run_autoclose_for_plan(..., commit_mode="defer")` AFTER `_meta_scan.close()` and BEFORE `_offer_self_commit` avoids stale `scan_once()` cache reads while integrating cleanly with `--no-commit`, `--commit`, `--dry-run`, and JSON/agent `changes`. |
| F-03 | `agent_workflows/status_set.py::_delegate_plan_executed_to_finalize` forwards `aw set executed` / `aw ipd set executed` directly into `ipd_lifecycle.finalize`, and `agent_workflows/command_surface.py::COMMAND_INVENTORY` tracks `legacy_flags` for `ipd finalize`, `ipd set`, and `set`. | `agent_workflows/status_set.py::_delegate_plan_executed_to_finalize`, `agent_workflows/command_surface.py::COMMAND_INVENTORY` | Threading `auto_close` keeps `aw set executed` and `aw ipd finalize` aligned, and adding `--no-auto-close` to `COMMAND_INVENTORY` keeps CLI declarations in sync. |
| F-04 | `agent_workflows/lifecycle_policy.py::evaluate_transition` refuses automated transitions whose `actor` triggers `actor_is_human_looking` (`spec 96neb-muh63` Section 8.3), while `"aw set"` is classified non-automated by `status_set.policy_caller_is_automated`. | `agent_workflows/lifecycle_policy.py::evaluate_transition`, `agent_workflows/status_set.py::policy_caller_is_automated` | Direct hooks must always invoke `autoclose.run_autoclose_for_plan` with `actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR` rather than forwarding the CLI caller's `--actor`. |

## Proposed changes (ordered, validatable)

1. Wire `autoclose.run_autoclose_for_plan` (after `release_finalize_lock(...)`, with `actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR`) into `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator` behind `auto_close: bool = True` (E-01).
2. Wire `autoclose.run_autoclose_for_plan(..., commit_mode="defer", actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR)` into `agent_workflows/status_set.py::run_set_command` after `_meta_scan.close()` for retired plans and forward `auto_close` in `_delegate_plan_executed_to_finalize` (E-02).
3. Add `--no-auto-close` CLI flag on `ipd finalize`, `ipd set`, and `set` in `agent_workflows/cli.py` and declare it in `agent_workflows/command_surface.py::COMMAND_INVENTORY` (E-03).
4. Add end-to-end behavioral tests in `tests/test_autoclose_lifecycle_hooks.py` (E-04).

## Deferred / out of scope (with reason)

- Integrating deterministic auto-closeout into `runner_shared.py` (passing `--no-auto-close` / `auto_close=False` from runner lanes and running split-tree/coordinator backlog + spec auto-closeout across runner merge and retirement paths) plus updating `AGENTS.md` and docs is owned by Set `autoclose` Order 04 (`35qif-yar39`).
  - Carrier: 35qif-yar39

## Scope check

- Over-scope: none. Only the three direct lifecycle/CLI modules, `agent_workflows/command_surface.py` (for CLI declaration parity), and the dedicated behavioral test file are modified.
- Under-scope: none for direct `aw ipd` lifecycle hooks. Managed runner hooks depend on the `--no-auto-close` / `auto_close=False` opt-out introduced here and are completed in child `35qif-yar39`.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_engine.py tests/test_orchestrator_retirement.py tests/test_lifecycle_holder_gate.py tests/test_command_surface_declarations.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Scoped repo checks (aligned with orchestrator `43nas-taz50`): `aw check plans 24miw-ken50` and `aw sanitize --agent`

## Spec / documentation sync

- N/A for this child: user-facing docs (`AGENTS.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/specs/README.md`) are updated in child `35qif-yar39` once managed runner integration also lands.

## Open questions

None open on this child. All policy and replacement-graph semantics are settled in children `62gey-hos57` and `17kad-cid50`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/ipd_lifecycle.py` and re-derived execution-time pytest output from `tests/test_autoclose_lifecycle_hooks.py` covering manual `aw ipd finalize --apply` (including human `--actor`), dry-run no-op, direct `retire_orchestrator`, and `auto_close=False`.
  - Observed evidence:
    ```text
    git diff --stat -- agent_workflows/ipd_lifecycle.py
     agent_workflows/ipd_lifecycle.py | 212 ++++++++++++++++++++++++++++++++++++++-
     1 file changed, 209 insertions(+), 3 deletions(-)

    git diff -- agent_workflows/ipd_lifecycle.py (key hunks)
    @@ -6528,0 +6529,159 @@ def _policy_attestation_note(verdict: Any) -> str:
    +def _serialize_autoclose_item(item: Any) -> Dict[str, Any]:
    +def _serialize_autoclose_pass(ac_res: Any) -> Dict[str, Any]:
    +def format_autoclose_lines(ac_summary: Optional[Mapping[str, Any]]) -> List[str]:
    +def _run_post_finalize_autoclose(
    @@ -6538,0 +6698 @@ def retire_orchestrator(
    +    auto_close: bool = True,
    @@ -6898,0 +7059,19 @@ def retire_orchestrator(
    +    if (apply and auto_close and result.exit_code == EXIT_OK and storage_ctx.mode != "companion-lane-staged"):
    +        _run_post_finalize_autoclose(...)
    @@ -6906,0 +7086 @@ def finalize(
    +    auto_close: bool = True,
    @@ -7282,0 +7463,19 @@ def finalize(
    +    if (apply and auto_close and result.exit_code == EXIT_OK and storage_ctx.mode != "companion-lane-staged"):
    +        _run_post_finalize_autoclose(...)
    @@ -8370,0 +8570 @@ def _run_finalize_impl(args) -> int:
    +        auto_close=not bool(getattr(args, "no_auto_close", False)),
    @@ -8413,0 +8614,6 @@ def _run_finalize_impl(args) -> int:
    +        if not (ctx.is_agent or ctx.is_json):
    +            for ac_line in format_autoclose_lines((result.evidence or {}).get("autoclose")):
    +                print(ac_line)

    python3 -m pytest -o addopts="" -v tests/test_autoclose_lifecycle_hooks.py tests/test_command_surface_declarations.py
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_apply_closes_last_backlog_carrier_with_human_actor_and_leaves_multi_carrier_open PASSED [ 21%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_apply_leaves_spec_with_deferred_ids_open_and_exits_zero PASSED [ 28%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_apply_advances_approved_and_implementing_specs PASSED [ 35%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_dry_run_and_no_auto_close_leave_parents_untouched PASSED [ 42%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_python_api_auto_close_false_and_lock_released_before_hook PASSED [ 57%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_unexpected_autoclose_exception_preserves_exit_ok PASSED [ 64%]
    tests/test_autoclose_lifecycle_hooks.py::TestOrchestratorRetirementAutocloseHooks::test_retire_orchestrator_dry_run_and_auto_close_false_leave_parents_untouched PASSED [ 71%]
    tests/test_autoclose_lifecycle_hooks.py::TestOrchestratorRetirementAutocloseHooks::test_retire_orchestrator_apply_closes_spec_and_backlog_with_orchestrator_evidence PASSED [ 78%]
    14 passed in 6.74s (exit code 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/status_set.py` and re-derived execution-time pytest output from `tests/test_autoclose_lifecycle_hooks.py` covering `aw ipd set superseded` (replaced -> closes) and `aw ipd set not-executed` (unreplaced -> refuses fail-closed), `--no-commit` path-folding behavior, and `aw set executed --no-auto-close` forwarding.
  - Observed evidence:
    ```text
    git diff --stat -- agent_workflows/status_set.py
     agent_workflows/status_set.py | 211 ++++++++++++++++++++++++++++++++++--------
     1 file changed, 172 insertions(+), 39 deletions(-)

    git diff -- agent_workflows/status_set.py (key hunks)
    @@ -3773,0 +3774 @@ def _delegate_plan_executed_to_finalize(
    +            auto_close=not bool(getattr(args, "no_auto_close", False)),
    @@ -6349,0 +6358 @@ def run_set_command(
    +    _has_retired_plans = False
    @@ -6769,0 +6779,75 @@ def run_set_command(
    +    if (not is_dry_run and not bool(getattr(args, "no_auto_close", False)) and _has_retired_plans):
    +        ac_res = _autoclose.run_autoclose_for_plan(..., actor=_autoclose.DEFAULT_AUTOCLOSE_ACTOR, commit_mode="defer", ...)
    @@ -6792,0 +6877,9 @@ def run_set_command(
    +        for tp in autoclose_touched_paths:
    +            changes.append(Change(path=str(tp), kind="update", applied=True, detail="auto-closeout"))
    @@ -6920,0 +7049,2 @@ def run_set_command(
    +        if autoclose_payload is not None:
    +            res_data["autoclose"] = autoclose_payload
    @@ -6965,0 +7096,3 @@ def run_set_command(
    +    for ac_line in autoclose_human_lines:
    +        term.line(f"aw set: {ac_line}")

    python3 -m pytest -o addopts="" -v tests/test_autoclose_lifecycle_hooks.py tests/test_command_surface_declarations.py
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_aw_set_executed_forwards_no_auto_close_and_default_auto_close PASSED [ 50%]
    tests/test_autoclose_lifecycle_hooks.py::TestStatusSetRetirementAutocloseHooks::test_ipd_set_superseded_closes_replaced_parents_with_no_commit_and_commit_folding PASSED [ 85%]
    tests/test_autoclose_lifecycle_hooks.py::TestStatusSetRetirementAutocloseHooks::test_ipd_set_superseded_respects_no_auto_close_and_dry_run PASSED [ 92%]
    tests/test_autoclose_lifecycle_hooks.py::TestStatusSetRetirementAutocloseHooks::test_ipd_set_not_executed_unreplaced_refuses_fail_closed PASSED [100%]
    14 passed in 6.74s (exit code 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `aw ipd finalize --help`, `aw ipd set --help`, and `aw set --help` excerpts showing `--no-auto-close`, `git diff -- agent_workflows/command_surface.py`, and re-derived execution-time pytest output from `tests/test_command_surface_declarations.py` and `tests/test_autoclose_lifecycle_hooks.py` confirming `--no-auto-close` suppresses auto-closeout.
  - Observed evidence:
    ```text
    aw ipd finalize --help | grep -A1 -- "--no-auto-close"
      --no-auto-close       Skip deterministic post-transition backlog and
                            specification auto-closeout.

    aw ipd set --help | grep -A1 -- "--no-auto-close"
      --no-auto-close       Skip deterministic post-transition backlog and
                            specification auto-closeout.

    aw set --help | grep -A1 -- "--no-auto-close"
      --no-auto-close       Skip deterministic post-transition backlog and
                            specification auto-closeout.

    git diff -- agent_workflows/command_surface.py
    @@ -862,6 +862,7 @@ COMMAND_INVENTORY: Tuple[CommandDeclaration, ...] = (
                 "--main-checkout",
                 "--local-inputs",
    +            "--no-auto-close",
                 "--dry-run",
    @@ -1329,6 +1330,7 @@ COMMAND_INVENTORY: Tuple[CommandDeclaration, ...] = (
                 "--scope-ack",
                 "--dir",
    +            "--no-auto-close",
                 "--agent",
    @@ -1363,6 +1365,7 @@ COMMAND_INVENTORY: Tuple[CommandDeclaration, ...] = (
                 "--main-checkout",
                 "--local-inputs",
    +            "--no-auto-close",
                 "--dry-run",

    python3 -m pytest -o addopts="" -v tests/test_autoclose_lifecycle_hooks.py tests/test_command_surface_declarations.py
    tests/test_command_surface_declarations.py::CommandSurfaceDeclarationsTests::test_zero_unreachable_command_declarations PASSED [  7%]
    tests/test_command_surface_declarations.py::CommandSurfaceDeclarationsTests::test_zero_undeclared_parser_leaves PASSED [ 14%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_finalize_dry_run_and_no_auto_close_leave_parents_untouched PASSED [ 42%]
    tests/test_autoclose_lifecycle_hooks.py::TestFinalizeAutocloseHooks::test_aw_set_executed_forwards_no_auto_close_and_default_auto_close PASSED [ 50%]
    tests/test_autoclose_lifecycle_hooks.py::TestStatusSetRetirementAutocloseHooks::test_ipd_set_superseded_respects_no_auto_close_and_dry_run PASSED [ 92%]
    14 passed in 6.74s (exit code 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing re-derived execution-time output of the targeted pytest command (`tests/test_autoclose_lifecycle_hooks.py`, `tests/test_autoclose_engine.py`, `tests/test_orchestrator_retirement.py`, `tests/test_lifecycle_holder_gate.py`, `tests/test_command_surface_declarations.py`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and exit code `0` for `aw check plans 24miw-ken50` and `aw sanitize --agent`.
  - Observed evidence:
    ```text
    python3 -m pytest -o addopts="" tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_engine.py tests/test_orchestrator_retirement.py tests/test_lifecycle_holder_gate.py tests/test_command_surface_declarations.py
    collected 95 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    95 passed in 29.46s (exit code 0)

    python3 -m mypy agent_workflows
    Success: no issues found in 249 source files (exit code 0)

    python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3768 passed, 1 skipped, 7 warnings in 22.99s (exit code 0)

    aw check plans 24miw-ken50
    CONFORMS  64 plans checked (errors 0, warnings 0, info 12; exit code 0)

    aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12484,"findings":0,"evidence":["leak-scan"],"next":null} (exit code 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 24miw-ken50`): `agent_workflows/ipd_lifecycle.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `tests/test_autoclose_lifecycle_hooks.py`. Any out-of-scope modification must be justified via `--scope-reason` and any unmodified declared path acknowledged via `--scope-ack` at finalize time.
- Prerequisites and open questions: depends on `executed:17kad-cid50`; zero open questions; execute only after approval (`status: approved` or `auto-approved`).
- Honesty rule: every `V-*` item MUST carry pasted, actually observed command and test output produced during execution; never mark a `V-*` item `pass` from memory or without running the stated validation.
- Commit and push rule: commit only paths modified for this plan through `aw commit 24miw-ken50 -- <paths>` (never raw `git commit`), and never push.
- Lifecycle transition: when executing inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave all `E-*` items `performed` and all `V-*` items `pass` with pasted evidence and commit your work so the runner coordinator runs `aw ipd finalize 24miw-ken50` (do not invoke `aw ipd finalize` or `git mv` inside a worker lane). When executing standalone outside a managed runner lane, finalize through `aw ipd finalize 24miw-ken50 --apply` rather than moving the plan file by hand.

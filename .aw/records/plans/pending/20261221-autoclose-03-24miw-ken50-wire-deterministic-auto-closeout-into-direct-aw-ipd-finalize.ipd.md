---
id: 24miw-ken50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/24miw-ken50.jsonl; use `aw show 24miw-ken50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire deterministic auto-closeout into direct aw ipd finalize, retire_orchestrator, and retirement setters

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire `agent_workflows/autoclose.py::run_autoclose_for_plan` into every direct `aw ipd` terminal-transition path: manual `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py::finalize`), direct Set orchestrator retirement (`agent_workflows/ipd_lifecycle.py::retire_orchestrator`), and manual plan retirement (`aw ipd set superseded` / `aw ipd set not-executed` in `agent_workflows/status_set.py::run_set_command`) with an opt-out `--no-auto-close` CLI flag in `agent_workflows/cli.py` (backlog `24nub-wum69`). Prove every direct closeout path, dry-run/commit behavior, fail-closed refusal, and zero-agent guarantee in `tests/test_autoclose_lifecycle_hooks.py`.

```mermaid
flowchart TD
    A["Direct aw ipd terminal command"] --> B{"Which path?"}
    B -->|aw ipd finalize --apply| C["ipd_lifecycle.finalize lands executed plan commit"]
    B -->|retire_orchestrator apply=True| D["ipd_lifecycle.retire_orchestrator lands orchestrator commit"]
    B -->|aw ipd set superseded or not-executed| E["status_set.run_set_command writes retirement move"]
    C --> F{"auto_close enabled?"}
    D --> F
    E --> G{"not dry_run and not no_auto_close?"}
    F -->|Yes| H["autoclose.run_autoclose_for_plan(commit_mode=worktree)"]
    F -->|No| I["Skip auto-closeout (caller owns split-tree closeout)"]
    G -->|Yes| J["autoclose.run_autoclose_for_plan(commit_mode=defer); fold touched_paths into _offer_self_commit"]
    G -->|No| K["Skip auto-closeout"]
    H --> L["Record structured evidence and concise diagnostics; never fail committed plan"]
    J --> L
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator`

- [ ] E-01 Add `auto_close: bool = True` to `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/ipd_lifecycle.py::retire_orchestrator` and run deterministic closeout after a committed `EXIT_OK` transition.
  1. Add keyword-only parameter `auto_close: bool = True` to `finalize` and `retire_orchestrator` (and pass `auto_close=not bool(getattr(args, "no_auto_close", False))` from `run_finalize` / `_run_finalize_impl`).
  2. When `apply=True`, `auto_close=True`, and `_finalize_transaction` returns `FinalizeResult` with `exit_code == EXIT_OK`, invoke `autoclose.run_autoclose_for_plan(repo_root, plan_id, plan_path=dest_path, actor=actor, run_id=run_id, commit_mode="worktree", policy_allow=policy_allow, policy_deny=policy_deny, env=env)`.
  3. Never invoke `autoclose` when `apply=False` (dry run), when `_finalize_transaction` returned non-OK (`EXIT_FINDINGS` or `EXIT_CANNOT_RUN`), or when `storage_ctx.mode == "companion-lane-staged"` (staged external-records lanes close at coordinator integration).
  4. Attach the structured summary (`backlog_results`, `spec_results`, `diagnostics`) to `result.evidence["autoclose"]`, append concise human-readable lines in `run_finalize` for closed parents (with cited evidence and commit SHA) and refused parents (naming what remains), and catch unexpected errors fail-closed so an already-committed plan finalize still returns `EXIT_OK`.
  - Depends on: none
  - Expected outcome: Manual `aw ipd finalize --apply` and direct `ipd_lifecycle.retire_orchestrator(..., apply=True)` automatically close eligible parent backlog items and specs with zero agent turns, leave ineligible parents untouched with concise diagnostics, and perform zero mutations on dry runs or when `auto_close=False`.
  - Execution state: pending

### Task group 2: Wire `status_set` retirement hook and CLI `--no-auto-close` option

- [ ] E-02 Wire deterministic auto-closeout into `agent_workflows/status_set.py::run_set_command` for plan retirements (`superseded` and `not-executed`).
  1. Inside `status_set.run_set_command`, immediately after the existing `_has_retired_plans` orchestrator-history update block (when `not is_dry_run` and `not getattr(args, "no_auto_close", False)`), iterate over each retired plan result (`rec.record_type == "plans" and norm_stat in ("superseded", "not-executed") and changed`).
  2. Call `autoclose.run_autoclose_for_plan(repo_root, plan_id6, plan_path=dest_path, actor=actor, commit_mode="defer", policy_allow=..., policy_deny=...)`.
  3. Fold every returned path in `autoclose_res.touched_paths` (moved backlog/spec files and updated `.aw/records/meta/<id6>.jsonl` logs) into `touched_paths` and JSON/agent `changes` BEFORE `_offer_self_commit` runs, so `--no-commit`, `--commit`, and interactive self-commit all include the auto-closed records atomically without making a surprise separate commit under `--no-commit`.
  4. Surface closed parents in human output and `CommandResult.data["autoclose"]` (for `--agent` and `--json`), and emit concise diagnostics for refused parents without changing the retirement command's exit code.
  5. Ensure `status_set._delegate_plan_executed_to_finalize` forwards `no_auto_close` when `aw set executed` / `aw ipd set executed` delegates into `ipd_lifecycle.finalize`.
  - Depends on: E-01
  - Expected outcome: Running `aw ipd set superseded <plan>` or `aw ipd set not-executed <plan>` evaluates parent backlog items and specs deterministically, closes eligible parents whose retired carrier has an executed replacement, respects `--no-commit` and `--dry-run`, and emits concise diagnostics when a parent cannot close.
  - Execution state: pending

- [ ] E-03 Add `--no-auto-close` CLI flag in `agent_workflows/cli.py` for `aw ipd finalize`, `aw ipd set`, and `aw set`.
  1. Register `--no-auto-close` (`action="store_true"`, `default=False`) on the `ipd finalize`, `ipd set`, and top-level `set` parsers in `agent_workflows/cli.py`, with concise help text explaining that it skips the post-transition deterministic backlog/spec auto-closeout pass.
  2. Verify command-surface help and existing CLI tests remain green.
  - Depends on: E-01, E-02
  - Expected outcome: `aw ipd finalize --help`, `aw ipd set --help`, and `aw set --help` document `--no-auto-close`, and passing `--no-auto-close` suppresses auto-closeout cleanly on all three commands.
  - Execution state: pending

### Task group 3: Add end-to-end behavioral tests for direct lifecycle hooks

- [ ] E-04 Create `tests/test_autoclose_lifecycle_hooks.py` proving deterministic zero-agent backlog and spec auto-closeout across all direct `aw ipd` lifecycle paths.
  1. Manual `aw ipd finalize --apply` tests:
     - Finalizing the last linked plan of a `graduated` backlog item transitions the backlog item to `done` with cited executed IPD path and commit SHA; finalizing the first of two plans leaves the backlog item `graduated` with a diagnostic naming the pending sibling.
     - Finalizing the last linked plan of an `approved` spec advances it `approved -> implementing -> implemented` with the executed plan as `--evidence`; finalizing the last linked plan of an `implementing` spec advances it `implementing -> implemented`.
     - Finalizing a plan for a spec with `[Deferred]` IDs leaves the spec untouched and emits a concise diagnostic while `aw ipd finalize` still exits 0.
     - Dry-run `aw ipd finalize` (without `--apply`) and `--no-auto-close` leave parent backlog items and specs untouched.
  2. Direct `ipd_lifecycle.retire_orchestrator(..., apply=True)` tests:
     - Retiring an Order-00 orchestrator whose Set implements an `approved` or `implementing` spec (and/or `graduated` backlog item) advances the spec to `implemented` citing the executed orchestrator path as `--evidence` and closes the backlog item to `done` with commit SHA.
     - `apply=False` and `auto_close=False` leave parent artifacts untouched.
  3. Hand retirement `aw ipd set superseded` and `aw ipd set not-executed` tests:
     - Retiring a pending sibling plan to `superseded` when its replacement (`supersedes: <old>`) is already `executed` closes the parent backlog item to `done` (and spec to `implemented`), respecting `--no-commit` vs `--commit`.
     - Retiring a sibling plan to `not-executed` without a live replacement leaves the parent backlog item `graduated` and parent spec `implementing` with a concise refusal diagnostic.
  4. Zero-LLM / zero-agent / zero-network assertion: guard `socket.create_connection` and external agent subprocesses during all direct hook tests to prove zero LLM, agent-subprocess, or network calls occur.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_autoclose_lifecycle_hooks.py`, existing finalize/orchestrator/status_set tests, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check` all pass with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; use `-o addopts=""` only for narrowed runs.
- Tests drive real CLI/Python entrypoints and inspect files, metadata logs, exit codes, and git commits; never use source-inspection tests (`GEMINI.md` rule 6).
- Commit through `aw commit 24miw-ken50 -- <paths>`; never push.
- `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator` use `commit_lock.coordinator_worktree` + `land_worktree_commit` so the shared checkout is never left mid-move.
- `status_set.run_set_command` owns commit behavior via `_offer_self_commit(args, repo_root, touched_paths, ...)`, so hooks inside `run_set_command` must use `commit_mode="defer"` and extend `touched_paths` instead of committing behind `--no-commit`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator` finalize the plan via `_finalize_transaction` -> `_complete_after_commit`, then return `FinalizeResult(EXIT_OK, ...)` without checking parent backlog items or specs. | `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/ipd_lifecycle.py::retire_orchestrator` | Adding an `auto_close: bool = True` post-commit hook immediately after `EXIT_OK` closes manual finalize and direct orchestrator retirement gaps while allowing managed runners to pass `auto_close=False` / `--no-auto-close`. |
| F-02 | `status_set.run_set_command` already detects `_has_retired_plans` (`norm_stat in ("superseded", "not-executed") and changed`) and extends `touched_paths` before `_offer_self_commit`. | `agent_workflows/status_set.py::run_set_command` | Invoking `autoclose.run_autoclose_for_plan(..., commit_mode="defer")` at the same hook point integrates seamlessly with `--no-commit`, `--commit`, `--dry-run`, and JSON/agent `changes`. |
| F-03 | `status_set._delegate_plan_executed_to_finalize` forwards `aw set executed` / `aw ipd set executed` directly into `ipd_lifecycle.finalize`. | `agent_workflows/status_set.py::_delegate_plan_executed_to_finalize` | Threading `no_auto_close` keeps `aw set executed` and `aw ipd finalize` behavior identical. |

## Proposed changes (ordered, validatable)

1. Wire `autoclose.run_autoclose_for_plan(..., commit_mode="worktree")` into `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator` behind `auto_close: bool = True` (E-01).
2. Wire `autoclose.run_autoclose_for_plan(..., commit_mode="defer")` into `status_set.run_set_command` for retired plans and forward `no_auto_close` in `_delegate_plan_executed_to_finalize` (E-02).
3. Add `--no-auto-close` CLI flag on `ipd finalize`, `ipd set`, and `set` in `agent_workflows/cli.py` (E-03).
4. Add end-to-end behavioral tests in `tests/test_autoclose_lifecycle_hooks.py` (E-04).

## Deferred / out of scope (with reason)

- Integrating deterministic auto-closeout into `runner_shared.py` (passing `--no-auto-close` / `auto_close=False` from runner lanes and running split-tree/coordinator backlog + spec auto-closeout across runner merge and retirement paths) plus updating `AGENTS.md` and docs is owned by Set `autoclose` Order 04 (`35qif-yar39`).
  - Carrier: 35qif-yar39

## Scope check

- Over-scope: none. Only the three direct lifecycle/CLI modules and their dedicated behavioral test file are modified.
- Under-scope: none for direct `aw ipd` lifecycle hooks. Managed runner hooks depend on the `--no-auto-close` / `auto_close=False` opt-out introduced here and are completed in child `35qif-yar39`.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_engine.py tests/test_orchestrator_retirement.py tests/test_lifecycle_holder_gate.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

- N/A for this child: user-facing docs (`AGENTS.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/specs/README.md`) are updated in child `35qif-yar39` once managed runner integration also lands.

## Open questions

None open on this child. All policy and replacement-graph semantics are settled in children `62gey-hos57` and `17kad-cid50`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/ipd_lifecycle.py` and pytest output from `tests/test_autoclose_lifecycle_hooks.py` covering manual `aw ipd finalize --apply`, dry-run no-op, direct `retire_orchestrator`, and `auto_close=False`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/status_set.py` and pytest output from `tests/test_autoclose_lifecycle_hooks.py` covering `aw ipd set superseded` (replaced -> closes) and `aw ipd set not-executed` (unreplaced -> refuses fail-closed), plus `--no-commit` path-folding behavior.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw ipd finalize --help`, `aw ipd set --help`, and `aw set --help` excerpts showing `--no-auto-close`, plus pytest output confirming `--no-auto-close` suppresses auto-closeout.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_autoclose_lifecycle_hooks.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution and depends on `executed:17kad-cid50`. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 24miw-ken50 -- <paths>` and finalize via `aw ipd finalize 24miw-ken50`.

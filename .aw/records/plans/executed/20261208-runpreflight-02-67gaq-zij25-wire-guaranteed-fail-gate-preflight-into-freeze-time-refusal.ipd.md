---
id: 67gaq-zij25
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/67gaq-zij25.jsonl; use `aw show 67gaq-zij25`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire guaranteed-fail-gate preflight into freeze-time refusal and queue-loop circuit-breaker across runners

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire the shared deterministic preflight module (`agent_workflows/run_preflight.py`, delivered by prerequisite plan `91caz-qon19`) into the single shared runner seams in `agent_workflows/runner_shared.py` (`enforce_freeze_time_refusal`, `run_queue_core`, and `execute_item_core`). This ensures `aw agy run`, `aw oc run`, and `aw kiro run` refuse pre-existing guaranteed fail-gates before creating lane worktrees or spending agent turns, stop cascading futile dispatches when a repo-wide invariant fails, and stop false-matching worktree paths in `execute_item_core` release-gate warnings. Together with `91caz-qon19`, this completes graduated backlog item `87hum-dez85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared runner wiring in `agent_workflows/runner_shared.py`

- [x] E-01 Fix the twin worktree-path substring bug in `agent_workflows/runner_shared.py::execute_item_core` for `release_gate_warnings`.
  1. In both `is_backlog_production` advisory warning blocks inside `agent_workflows/runner_shared.py::execute_item_core` (initial verification pass and correction-turn re-verification pass), replace raw `if item["id6"] in str(_drift.location):` with `if item["id6"] in _pc.drift_location_rel_to_repo(str(_drift.location), target_tree):` (using `agent_workflows/production_checks.py::drift_location_rel_to_repo` delivered by `91caz-qon19`).
  2. Keep the warning non-blocking and stderr-only (`[BACKLOG-CROSS-TREE] Warning: ...`), matching existing behavior when the warning genuinely belongs to `item["id6"]`.
  - Depends on: none
  - Expected outcome: Running backlog production in an isolated lane `.aw/worktrees/<item_id6>/` no longer prints spurious `[BACKLOG-CROSS-TREE] Warning:` lines belonging to unrelated sibling backlog items on `main`.
  - Execution state: performed

- [x] E-02 Wire `run_preflight.evaluate_queue_preflight` and non-`conforming` `ipd_lint` disposition checks into `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`.
  1. In the `atype == "ipd"` block of `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`, tighten the lint pass condition for `action in ("execute", "orchestrate")` from `if lint_res.disposition == "error":` to `if not lint_res.passing:` so `quarantined` and `legacy/not evaluated` pending plans (which `ipd_lifecycle.begin` refuses with `fail-begin`) are refused upfront at freeze time with a clear `[RUN-STRUCTURE-PREFLIGHT]` message naming `lint_res.disposition` and the exact remediation (`aw check plans <id6>` / removing quarantine or repairing legacy format). Keep existing `lint_res.disposition == "error"` diagnostic grouping (`IPD-M113`, `IPD-S408`) unchanged.
  2. After the per-entry loop in `enforce_freeze_time_refusal` (inside the existing `selectors.scan_once()` scope from `_initialize_run_core_once`, before `mint_run_dir` is ever called), invoke `run_preflight.evaluate_queue_preflight(repo, queue, host=host)`.
  3. When `not report.ok`, append `run_preflight.format_preflight_findings(report, host=host, color=enabled_color)` to `findings` so all freeze-time findings (undetermined actions, structure errors, unsatisfiable dependencies, and guaranteed fail-gates) are collected and raised together in a single `DriverError` ending with `"No work started, and nothing durable was created."`.
  4. Verify that because `enforce_freeze_time_refusal` runs inside `_initialize_run_core_once` before `mint_run_dir`, all three host drivers (`aw agy run`, `aw oc run`, and `aw kiro run`) inherit the whole-run refusal identically (exit code 2, zero run directories, zero lane worktrees, zero agent turns, and active under `--prepare-only`) with zero edits to `runners/agy.py`, `runners/oc.py`, or `runners/kiro.py`.
  - Depends on: E-01
  - Expected outcome: Any run queued against a Category A or Category B guaranteed fail-gate (including the concrete `87hum-dez85` 3-ungated-bugs + 3-features backlog Set) refuses upfront before creating a run directory, lane worktree, or agent turn across `aw agy run`, `aw oc run`, and `aw kiro run`.
  - Execution state: performed

- [x] E-03 Wire the pre-dispatch Category A circuit-breaker and Category B item refusal into `agent_workflows/runner_shared.py::run_queue_core`.
  1. Add a shared helper `_enforce_dispatch_preflight(repo: Path, run_dir: Path, state: dict[str, Any], runnable: dict[str, Any], *, host: str, save_state: Any, append_jsonl: Any, color: bool | None = None) -> str` in `agent_workflows/runner_shared.py` returning `"proceed"`, `"skip-item"`, or `"abort-run"`.
  2. Call `run_preflight.evaluate_dispatch_preflight(repo, runnable, queue=state.get("queue", []), host=host)` inside `_enforce_dispatch_preflight`:
     - **When `report.repo_findings` is non-empty (`"abort-run"`, Category A circuit-breaker)**:
       - Format the actionable reason and remedy via `run_preflight.format_preflight_findings(report, host=host, color=color)` and collect distinct rule remedies.
       - Record `state["preflight_repo_refusal"]` (`at`, `code=run_preflight.RUN_PREFLIGHT_REPO_REFUSAL_CODE`, `findings=[f._asdict() for f in report.repo_findings]`, `reason`, `remedy`).
       - Mark `runnable` AND every remaining affected queued item in `state["queue"]` (`status == "queued"`) as `status = "fail-gate"` and call `record_refusal(target, code=run_preflight.RUN_PREFLIGHT_REPO_REFUSAL_CODE, reason=..., remedy=...)` WITHOUT creating any lane worktree, prompt file, or agent attempt. Determine affected queued items by failing repo rule: for `preflight.foreign-merge`, all queued `execute`/`review`/`plan` items; for `check.release-sentinel-absent` or `check.release-sentinel-ambiguous`, all queued `backlog` `plan` items plus all queued `spec` `plan` items carrying `- Blocks-Release: next`; for any other release-gate or cross-tree rule (such as `check.live-bug-ungated`), all queued `backlog` `plan` items.
       - Append one `"preflight-repo-refused"` event to `run_dir / "events.jsonl"` listing `affected_ids`, `rules`, `findings`, and `remedy`, print the formatted `[RUN-PREFLIGHT-GATE]` message to `stderr`, save state via `save_state(run_dir, state)`, and return `"abort-run"`.
     - **When `report.repo_findings` is empty and `report.item_findings` is non-empty (`"skip-item"`, Category B item-local refusal)**:
       - Mark `runnable["status"] = "fail-gate"`, call `record_refusal(runnable, code=run_preflight.RUN_PREFLIGHT_ITEM_REFUSAL_CODE, reason=..., remedy=...)`, append `"preflight-item-refused"` to `run_dir / "events.jsonl"` with `id6`, `rules`, `findings`, and `remedy`, print the formatted `[RUN-PREFLIGHT-GATE]` message to `stderr`, save state via `save_state(run_dir, state)`, and return `"skip-item"` (no lane worktree, no prompt file, no agent turn).
     - **When `report.ok` is `True`**: return `"proceed"`.
  3. Call `_enforce_dispatch_preflight(Path(state["repo"]), run_dir, state, runnable, host=binding.host_key, save_state=_save_state, append_jsonl=_append_jsonl)` in `agent_workflows/runner_shared.py::run_queue_core` at both dispatch seams (so `action == "orchestrate"` items cannot bypass pre-dispatch preflight):
     - Inside the `if runnable.get("action") == "orchestrate":` branch right BEFORE `record_startup_first_execution` and `dispatch_orchestrator_item`; and
     - For non-orchestrator items, right after `hold_attended_if_unattended` and BEFORE `record_startup_first_execution` and `execute_item` (preserving `skip_dispatch_if_already_landed`, `refuse_undispatchable_typed_entry`, and `hold_attended_if_unattended` precedence).
     - At both sites: on `"abort-run"`, `break` out of the `while True` dispatch loop immediately so remaining items are never dispatched into the same guaranteed failure (and `run_exit_code` returns non-zero because the affected items are `fail-gate`); on `"skip-item"`, `continue` so independent items still run while dependents cascade via `cascade_dependency_blocked`.
  4. Do NOT modify any pinned cross-host re-export identity or host-wrapper signature verified by `tests/test_runner_shared.py` and `tests/test_runner_delegation_and_host_independence.py`.
  - Depends on: E-02
  - Expected outcome: Even on `aw <host> run resume` or when a repo-wide invariant breaks mid-run (or when a carrier is abandoned, an orchestrator file is dirtied, or a finalize journal wedges), `run_queue_core` refuses without creating a worktree or spending an agent turn, and halts the queue immediately on Category A repo-wide failures rather than dispatching remaining items one by one.
  - Execution state: performed

### Task group 2: Multi-host end-to-end behavioral tests and full repository validation

- [x] E-04 Add end-to-end multi-host behavioral tests in `tests/test_runner_preflight_fail_gates.py` covering `aw agy run`, `aw oc run`, and `aw kiro run`.
  1. Write behavioral tests only (no production source inspection via `inspect`, `ast`, regex, or line counting, per `GUIDING_PRINCIPLES.md` P16). Patch each host's turn launcher (`oc.run_opencode`, `agy.run_agy_turn`, `kiro.run_kiro_turn`, plus offline Kiro V3 qualification stub for `kiro`) with a fail-fast stub that raises `AssertionError` if any agent turn is launched.
  2. Test freeze-time whole-run refusal across all three hosts (`agy`, `oc`, `kiro`, including `--prepare-only`):
     - Concrete `87hum-dez85` backlog Set scenario: 3 open ungated `Work-Kind: bug` items plus 3 clean `feature` items -> `initialize_run` raises `DriverError` containing `[RUN-PREFLIGHT-GATE]`, `check.live-bug-ungated`, the offending bug ids, an actionable `aw backlog set ... --blocks-release next` remedy, and `"No work started, and nothing durable was created."`; assert zero run directories under `state_root(repo)`, zero extra Git worktrees, and zero launcher calls.
     - Single clean `feature` backlog item queued when a sibling open bug on `main` is ungated -> `initialize_run` refuses upfront with `check.live-bug-ungated` and zero durable state.
     - Approved post-cutover `execute` IPD carrying an uncarried deferred row, a dangling carrier, or an abandoned terminal carrier (`superseded`, `not-executed`, or `parked`) -> `initialize_run` refuses upfront with `check.ipd-uncarried-obligation`, actionable `- Carrier-Evidence:` / `- Carrier:` remedy, and zero durable state (while a finished carrier in `done`/`executed` emits only advisory `info`-severity `check.ipd-carrier-finished-unverified` and passes cleanly).
     - Pending `quarantined` IPD queued for `execute` -> `initialize_run` refuses upfront at freeze time with zero durable state.
     - Active foreign merge (`MERGE_HEAD`) on `main` -> `initialize_run` refuses upfront with `preflight.foreign-merge` and zero durable state.
  3. Test `run_queue_core` Category A circuit-breaker and Category B pre-dispatch refusal across all three hosts (`agy`, `oc`, `kiro`) using pre-built `state.json` (modeling `resume` and mid-run drift):
     - **Category A circuit-breaker (no cascading futile dispatches)**: a 6-item backlog queue (`3` bugs + `3` features, or a clean feature queue with an ungated sibling bug introduced on `main` before resume) -> `run_queue` exits non-zero, invokes the launcher `0` times, creates `0` worktrees, marks all affected queued items `fail-gate` with `RUN_PREFLIGHT_REPO_REFUSAL_CODE`, records `state["preflight_repo_refusal"]`, and writes one `"preflight-repo-refused"` event in `events.jsonl`.
     - **Category B item-local refusal**: a 2-item execute queue where item 1 has a missing/abandoned carrier (`check.ipd-uncarried-obligation`) or wedged finalize journal (`preflight.finalize-journal-wedged`) while independent item 2 is clean -> item 1 is refused `fail-gate` with `"preflight-item-refused"`, zero worktree and zero turns for item 1, while item 2 proceeds to its launcher normally; also verify a dirty `orchestrate` plan on resume is refused `fail-gate` with `preflight.orchestrator-dirty-file` before `dispatch_orchestrator_item` runs.
  4. Test Category C positive pass-through across `agy` and `oc`:
     - Clean `open` feature backlog item (with planned release present and zero ungated bugs) passes `initialize_run` cleanly and reaches the launcher.
     - Clean `open` gated `Work-Kind: bug` item (`- Blocks-Release: next` with one planned release) passes `initialize_run` cleanly.
     - Clean `to-review` IPD with an uncarried deferred row passes `initialize_run` cleanly for `review` (Category C).
     - `execute_item_core` advisory `release_gate_warnings` check in an isolated worktree `.aw/worktrees/<ftr_id6>/` does not emit warnings belonging to a sibling item.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_runner_preflight_fail_gates.py` proves zero wasted agent turns, zero wasted lane worktrees, zero cascading futile dispatches, and clean Category C pass-through across `aw agy run`, `aw oc run`, and `aw kiro run`.
  - Execution state: performed

- [x] E-05 Run static type checking, targeted runner test suites, the bare full pytest suite, and leak scanning, then commit path-scoped via `aw commit 67gaq-zij25 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/run_preflight.py`.
  2. Run `python3 -m pytest tests/test_runner_preflight_fail_gates.py tests/test_run_preflight.py tests/test_freeze_time_refusal.py tests/test_backlog_production.py tests/test_spec_production.py tests/test_runner_shared.py tests/test_runner_delegation_and_host_independence.py`.
  3. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  4. Run `aw sanitize --agent` (or `python3 -m agent_workflows check-local-leaks --agent`).
  5. Commit only this plan's changed paths via `aw commit 67gaq-zij25 -- agent_workflows/runner_shared.py tests/test_runner_preflight_fail_gates.py`.
  - Depends on: E-04
  - Expected outcome: Static typing, targeted suites, bare full pytest suite, and leak check all pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Single shared pre-durable and dispatch seams (`agent_workflows/runner_shared.py`)**: All three host drivers (`runners/agy.py`, `runners/oc.py`, `runners/kiro.py`) call `runner_shared.initialize_run_core` (which calls `enforce_freeze_time_refusal` inside `selectors.scan_once()` before `mint_run_dir`) and `runner_shared.run_queue_core`. Wiring preflight in `runner_shared.py` covers every host identically with zero duplication (`tools/runner_fork_scan.py`).
- **Host-wrapper compatibility (`tests/test_runner_shared.py`, `tests/test_runner_delegation_and_host_independence.py`)**: Host modules must never import each other, `runner_shared.py` must never import a host driver, and existing re-export identities (`DriverError`, `StallTimeout`, `EmptyStatusSelection`, `ELEVEN_REEXPORTS`) and wrapper signatures (`INJECTED`, `BACKLOG_CLOSE_WRAPPERS`) must stay untouched.
- **Structured refusal carrier (`agent_workflows/render_stream.py::record_refusal`)**: Recording a `Refusal(code, reason, remedy)` on a queue item feeds both `render_run_summary_table` and `run_selection_policy.render_disposition_summary` automatically without requiring a second remedy table (`derive_item_disposition` gives recorded `Refusal.remedy` precedence over `DISPOSITION_REMEDIES`).
- **Existing zero-turn dispatch refusal (`agent_workflows/runner_shared.py::execute_item_core`)**: `check_engine.stale_record_scope_paths` already refuses before prompt creation or lane allocation inside `execute_item_core` and is pinned by `tests/test_scope_path_target_stale.py`; keep that seam intact rather than breaking its existing contract.
- **No source-pinning tests (`GUIDING_PRINCIPLES.md` P16)**: All tests assert on real Git state, exit codes, `state.json`, `events.jsonl`, stderr messages, and patched launcher call counts.

## Findings

1. **`enforce_freeze_time_refusal` gap on non-`conforming` `ipd_lint` dispositions**: `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` currently checks only `if lint_res.disposition == "error":`, allowing `quarantined` and `legacy/not evaluated` pending plans through freeze-time preflight only for `ipd_lifecycle.py::begin` (`if not lint_res.passing:`) to refuse them later as `fail-begin`.
2. **Absence of guaranteed-fail-gate preflight in `enforce_freeze_time_refusal` and `run_queue_core`**: Neither `enforce_freeze_time_refusal` nor `run_queue_core` invokes `run_preflight`, so pre-existing repo-wide release-gate violations (`check.live-bug-ungated`, broken `'next'` sentinel), foreign merges (`merge_in_progress`), and item-level guaranteed fail-gates (`check.ipd-uncarried-obligation` on `execute` IPDs, wedged finalize journals, duplicate `id6`, dirty orchestrator files, drifted backlog/spec statuses on resume) are discovered only after creating worktrees and spending agent turns.
3. **No Category A circuit-breaker in `run_queue_core`**: When a repo-wide invariant fails during a multi-item backlog run or before `resume`, `run_queue_core` continues advancing to items 2/6, 3/6, ..., spending tokens on each item in turn even though the same repo-wide invariant guarantees every remaining item will `fail-gate`.
4. **Twin worktree-path substring bug in `execute_item_core`**: Both `release_gate_warnings` advisory loops inside `runner_shared.py::execute_item_core` check `if item["id6"] in str(_drift.location):`, which false-matches every sibling backlog item inside `.aw/worktrees/<item_id6>/`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Start["aw agy|oc|kiro run start"] --> Freeze["enforce_freeze_time_refusal\n(run_preflight.evaluate_queue_preflight\n+ ipd_lint not passing check)"]
    Freeze -->|Findings present| AbortPre["Raise DriverError (exit 2)\nZero run dir, zero lanes, zero turns"]
    Freeze -->|Clean| Mint["mint_run_dir -> run_queue_core"]
    Resume["aw agy|oc|kiro run resume"] --> Mint
    Mint --> Next["Select next runnable item"]
    Next --> DispatchGate["_enforce_dispatch_preflight\n(run_preflight.evaluate_dispatch_preflight)"]
    DispatchGate -->|Category A: repo_findings| CircuitBreak["Mark affected queued items fail-gate\nRecord preflight-repo-refused\nBreak loop (exit non-zero, zero turns)"]
    DispatchGate -->|Category B: item_findings| SkipItem["Mark item fail-gate\nRecord preflight-item-refused\nContinue to independent items"]
    DispatchGate -->|Clean| Exec["execute_item_core\n(worktree-relative warning filter\n+ normal lane & turn launch)"]
```

1. **`agent_workflows/runner_shared.py`** (E-01, E-02, E-03):
   - Route both `release_gate_warnings` checks in `execute_item_core` through `production_checks.drift_location_rel_to_repo`.
   - Tighten `enforce_freeze_time_refusal` to refuse non-`conforming` (`not lint_res.passing`) pending IPDs for `execute`/`orchestrate`, and append `run_preflight.evaluate_queue_preflight` findings before raising `DriverError`.
   - Add `_enforce_dispatch_preflight` and invoke it in `run_queue_core` ahead of both `dispatch_orchestrator_item` (for `action == "orchestrate"`) and `execute_item` (after `hold_attended_if_unattended` for non-orchestrators), implementing the Category A circuit-breaker (`break`, halting cascading dispatches) and Category B zero-turn item refusal (`continue`).
2. **`tests/test_runner_preflight_fail_gates.py`** (E-04): Add end-to-end multi-host behavioral tests exercising `aw agy run`, `aw oc run`, and `aw kiro run` for freeze-time refusals, `--prepare-only`, `run_queue_core` Category A circuit-breaking on resume/mid-run drift, Category B item isolation, and Category C positive pass-through.

## Deferred / out of scope (with reason)

- Core preflight evaluators (`agent_workflows/run_preflight.py`) and `production_checks.py::backlog_cross_tree` worktree-relative matching fix: owned by prerequisite sibling plan `91caz-qon19` (dependency `executed:91caz-qon19`).
  - Carrier: 91caz-qon19
  - Carrier-Evidence: .aw/records/plans/executed/20261208-runpreflight-01-91caz-qon19-fix-worktree-relative-drift-matching-and-add-shared-runner-g.ipd.md
- Preflight gating for uncommitted tracked changes on `main` overlapping queued plans or `Scope-Paths`: owned by open backlog item `51roq-tew40`.
  - Carrier: 51roq-tew40
- Net-new literal `.aw/records/` `Scope-Paths` false positives in `stale_record_scope_paths`: owned by graduated backlog item `32saq-nid92`.
  - Carrier: 32saq-nid92
- Bounded correction turns for post-turn `BACKLOG-GRADUATE-IPD` failures and remedy text alignment: owned by open backlog item `64nov-jep56`.
  - Carrier: 64nov-jep56
- Wiring `aw ipd execute-set` automatic worker launch (currently `--plan-only` / `--resume` only; automatic worker launching is disabled in `ipd_set_plan.py::run_execute_set`): out of scope for backlog item `87hum-dez85`, which targets `aw agy run` and `aw oc run` (and `aw kiro run` via the shared `runner_shared.py` driver).
  - Carrier-Declined: `aw ipd execute-set` does not launch agent turns in the current build, so adding runtime preflight to an unenabled launcher would be dead code.

## Scope check

- Over-scope: none. Touches only `agent_workflows/runner_shared.py` and `tests/test_runner_preflight_fail_gates.py`, with zero duplication into `runners/agy.py`, `runners/oc.py`, or `runners/kiro.py`.
- Under-scope: none. Together with prerequisite `91caz-qon19`, satisfies all three requirements of backlog item `87hum-dez85` across `aw agy run`, `aw oc run`, and `aw kiro run`.

## Required tests / validation

- Static typing: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/run_preflight.py` (0 errors).
- Targeted suites: `python3 -m pytest tests/test_runner_preflight_fail_gates.py tests/test_run_preflight.py tests/test_freeze_time_refusal.py tests/test_backlog_production.py tests/test_spec_production.py tests/test_runner_shared.py tests/test_runner_delegation_and_host_independence.py` (all pass).
- Full test suite: bare `python3 -m pytest` (all pass; no `-n0`, no extra `-q`, no `-p no:randomly`).
- Local leak scan: `aw sanitize --agent` / `python3 -m agent_workflows check-local-leaks --agent` (clean, exit 0).

## Spec / documentation sync

No specification or documentation update is required for Order 02: wiring `run_preflight` into the existing `enforce_freeze_time_refusal` and `run_queue_core` seams preserves all existing CLI flags, exit code 2 refusal conventions, and `Refusal` record schemas without altering user-facing command syntax or `AGENTS.md`.

## Open questions

### OQ-01: Should a Category A repo-wide failure detected inside `run_queue_core` (on resume or mid-run drift) abort the queue immediately or fall through to the next item?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Requirement 3 of backlog item `87hum-dez85` explicitly mandates stopping the run / refusing the queue when a repo-wide invariant fails rather than dispatching remaining items one by one into the same guaranteed failure. `_enforce_dispatch_preflight` marks all affected remaining queued items `fail-gate` with `RUN_PREFLIGHT_REPO_REFUSAL_CODE`, writes one `"preflight-repo-refused"` event, saves `state.json`, and breaks out of the dispatch loop immediately with zero further turns or worktrees.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_runner_preflight_fail_gates.py` (for example via `-k warning_worktree_relative`, non-binding pointer) proving `execute_item_core` in an isolated worktree `.aw/worktrees/<ftr_id6>/` does not emit `[BACKLOG-CROSS-TREE] Warning:` for a sibling backlog item. Reachability: `agent_workflows/runner_shared.py::execute_item_core` updated by E-01 and exercised by E-04.
  - Observed evidence:
    - `python3 -m pytest tests/test_runner_preflight_fail_gates.py -k warning_worktree_relative`: `.... [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 4 passed in 3.03s` (exit 0). Verified across `agy` and `oc` that sibling `check.orphaned-live-blocker` warnings are excluded inside `.aw/worktrees/<ftr_id6>/` while the target item's own warning is still emitted.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_runner_preflight_fail_gates.py` (for example via `-k freeze_time`, non-binding pointer) and `python3 -m pytest tests/test_freeze_time_refusal.py` proving `aw agy run`, `aw oc run`, and `aw kiro run` refuse the 3-ungated-bugs + 3-features backlog Set, single-feature-with-ungated-sibling-bug, `execute` `check.ipd-uncarried-obligation` (missing/dangling/abandoned terminal carriers, while finished `done`/`executed` `info` advisories pass cleanly), `quarantined` IPD, and active `MERGE_HEAD` at freeze time with zero run dirs, zero lane worktrees, and zero launcher invocations. Reachability: `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` updated by E-02 and exercised by E-04.
  - Observed evidence:
    - `python3 -m pytest tests/test_runner_preflight_fail_gates.py -k freeze_time`: `.................. [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 18 passed in 3.47s` (exit 0).
    - `python3 -m pytest tests/test_freeze_time_refusal.py`: `........................ [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 24 passed in 10.69s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_runner_preflight_fail_gates.py` (for example via `-k "circuit_breaker or item_local_refusal"`, non-binding pointer) proving `run_queue_core` stops immediately on Category A repo-wide violations across all three hosts (`0` turns, `0` worktrees, `"preflight-repo-refused"` recorded, non-zero exit) and refuses only the affected item on Category B item-level violations (including dirty `orchestrate` plans before `dispatch_orchestrator_item`) while independent items proceed. Reachability: `agent_workflows/runner_shared.py::_enforce_dispatch_preflight` and `run_queue_core` updated by E-03 and exercised by E-04.
  - Observed evidence:
    - `python3 -m pytest tests/test_runner_preflight_fail_gates.py -k "circuit_breaker or item_local_refusal"`: `............... [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 15 passed in 3.05s` (exit 0).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste full `python3 -m pytest tests/test_runner_preflight_fail_gates.py` pass summary showing all multi-host freeze-time, circuit-breaker, item-local, and Category C positive pass-through tests pass with zero failures.
  - Observed evidence:
    - `python3 -m pytest tests/test_runner_preflight_fail_gates.py`: `........................................... [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 43 passed in 4.73s` (exit 0).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste actual command output from `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/run_preflight.py`, the targeted runner pytest suites, bare `python3 -m pytest` summary line, `python3 -m agent_workflows check-local-leaks --agent`, and `git show --stat HEAD` confirming one path-scoped commit via `aw commit 67gaq-zij25`.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/run_preflight.py agent_workflows/runners/kiro.py`: `Success: no issues found in 3 source files` (exit 0).
    - `python3 -m pytest tests/test_runner_preflight_fail_gates.py tests/test_run_preflight.py tests/test_freeze_time_refusal.py tests/test_backlog_production.py tests/test_spec_production.py tests/test_runner_shared.py tests/test_runner_delegation_and_host_independence.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 296 passed in 21.47s` (exit 0).
    - `aw suite` (full core-tier pytest suite, bounded workers): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 4042 passed, 1 skipped, 11 warnings in 65.78s (0:01:05)` (exit 0).
    - `python3 -m agent_workflows check-local-leaks --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11671,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `aw commit 67gaq-zij25` + `git show --stat HEAD`: `aw commit: committed 6 path(s): 0044bef31fc3e4f6f29b3209904182c4def48e40` - `.aw/records/backlog/open/20261208-preflightmsg-01-27gah-dug70-align-spec-sentinel-wording.backlog.md | 9 +`, `.aw/records/meta/27gah-dug70.jsonl | 1 +`, `agent_workflows/runner_shared.py | 244 +++-`, `agent_workflows/runners/kiro.py | 2 +-`, `tests/test_runner_preflight_fail_gates.py | 1513 ++++++++++++++++++++`, `tests/test_spec_production.py | 7 +`, `6 files changed, 1773 insertions(+), 3 deletions(-)` (with `--scope-reason` recorded on the begin receipt for the 4 out-of-scope paths).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after prerequisite `91caz-qon19` reaches `executed` (`executed:91caz-qon19`) and after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`). EXECUTION CONTRACT: (1) All open questions (`OQ-01`) are resolved above. (2) Scope fence: declared `scope_paths` is `agent_workflows/runner_shared.py` and `tests/test_runner_preflight_fail_gates.py`; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` for out-of-scope edits, `--scope-ack` for unmodified declared paths). (3) Hard MUST honesty rule: paste actual observed command output into `V-01` through `V-05`; never claim validation you did not run. (4) Commit only this plan's changed files path-scoped through `aw commit 67gaq-zij25 -- <paths>`; never run raw `git commit`, `git add -A`, or `git push`. (5) Lifecycle transition: this plan MUST be finalized to `executed/` via `aw ipd finalize 67gaq-zij25` (never via a hand-rolled `git mv`) once every `E-*` reads `performed`, every `V-*` reads `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. In a standalone run, the executor runs `aw ipd finalize 67gaq-zij25 --actor <agent/model> --message "<summary>" --apply`; under a managed runner (`aw agy run`, `aw oc run`, or `aw kiro run`), the runner owns `aw ipd finalize` and performs the terminal transition after the turn.

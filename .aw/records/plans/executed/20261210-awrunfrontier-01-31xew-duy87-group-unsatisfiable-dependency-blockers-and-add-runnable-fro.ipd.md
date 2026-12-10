---
id: 31xew-duy87
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/31xew-duy87.jsonl; use `aw show 31xew-duy87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Group unsatisfiable dependency blockers and add runnable-frontier UX to aw oc/agy run

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `97cux-jud43` (`.aw/records/backlog/graduated/20261126-awrunfrontier-01-97cux-jud43-runner-unsatisfiable-dep-runnable-frontier-ux.backlog.md`) by updating freeze-time dependency analysis in `agent_workflows/runner_shared.py` for `aw oc run`, `aw agy run`, and sibling runners sharing `RUN_POLICY_FLAGS` and `initialize_run_core`. By default, the runner preserves whole-run fail-closed refusal while grouping `[RUN-DEPENDENCY-UNSATISFIABLE]` dependents under their root blockers and reporting the runnable frontier with a copyable next command. When the operator passes the explicit `--skip-unsatisfiable` (alias `--runnable`) flag, the runner narrows execution to the runnable frontier and logs skipped items by root blocker.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Fixed-point dependency analysis, root-blocker grouping, and opt-in frontier narrowing

- [x] E-01 Implement fixed-point freeze-time dependency analysis, root-blocker grouping, and runnable-frontier refusal formatting in `agent_workflows/runner_shared.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines typed containers `RootBlockerGroup` and `FreezeDependencyAnalysis`, dispatchability helper `_is_dispatchable_entry`, pure analyzer `analyze_freeze_dependencies`, and formatting helpers `format_unsatisfiable_dependency_findings` and `format_runnable_frontier_hint`. `analyze_freeze_dependencies` computes the fixed-point runnable frontier and excludes any `action == "orchestrate"` entry whose Set has non-runnable members in the queue so unretirable orchestrators are never advertised as runnable. `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` (accepting optional keyword argument `selectors: Sequence[str] | None = None` while keeping return type `None`) preserves whole-run fail-closed refusal by default. When a root blocker has exactly one direct dependent and zero transitive dependents, it preserves the exact single-item `[RUN-DEPENDENCY-UNSATISFIABLE]` line format. When a root blocker has two or more total dependents, it collapses them into one grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` block naming direct and transitive dependents plus a root recovery command. It preserves `WaitableExternalDependencies` for chained dependents of waitable external root blockers under `--poll-for-deps`, and appends the runnable frontier (excluding items with undetermined-action, non-deferred structural, or Category A/B `run_preflight` findings and their downstream dependents) plus a copyable next command before `"No work started, and nothing durable was created."`.
  - Execution state: performed

- [x] E-02 Register `--skip-unsatisfiable` (with alias `--runnable`) in `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` and `register_run_policy_flags`, implement `narrow_queue_to_runnable_frontier`, and wire opt-in narrowing and run-output recording into `initialize_run_core`, `_initialize_run_core_once`, and `write_report`.
  - Depends on: E-01
  - Expected outcome: All four runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) accept `--skip-unsatisfiable`, `--no-skip-unsatisfiable`, `--runnable`, and `--no-runnable` on `start`, freeze `options["skip_unsatisfiable"]` in `state.json`, and refuse all four spellings on `resume` via `refuse_frozen_flags_on_resume`. Passing both `--skip-unsatisfiable` (or `--runnable`) and `--poll-for-deps` raises `RunFlagRefusal` before any durable state is created. When `--skip-unsatisfiable` is active and unsatisfiable dependencies exist, `_initialize_run_core_once` narrows `queue`, `queue_ids`, and `set_sessions` to the fixed-point runnable frontier (re-indexing `position` `1..N`), refuses cleanly with `DriverError` and zero durable state if the runnable frontier is empty, and enforces every remaining freeze-time and orchestrator-shape gate on the narrowed queue. After those gates pass, it prints a grouped skipped-items summary to `sys.stderr`, persists `state["skipped_unsatisfiable"]`, appends a `"runnable-frontier-narrowed"` event to `events.jsonl`, and renders a `## Skipped Unsatisfiable Items (--skip-unsatisfiable)` section in `execution-report.md` via `runner_shared.write_report`.
  - Execution state: performed

### Task group 2: Behavioral tests, changelog update, and validation

- [x] E-03 Add behavioral tests in `tests/test_runner_runnable_frontier.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) exercising both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`.
  - Depends on: E-02
  - Expected outcome: `tests/test_runner_runnable_frontier.py` verifies: (1) parser registration on `oc.build_parser()` and `agy.build_parser()`, `resume` refusal, and `--skip-unsatisfiable` plus `--poll-for-deps` `RunFlagRefusal`; (2) default fail-closed refusal on a multi-step serial chain with a blocked upstream node (`reviewed` in queue and `to-review` without `--full-auto`) plus a multi-step runnable sibling branch (`ind1` -> `ind2`) on both `oc` and `agy`, checking zero durable state, one grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` block per root blocker, runnable-frontier reporting, copyable next command, plain text without American National Standards Institute (ANSI) escape codes when `color=False`, and styled IDs when `color=True`; (3) diamond multi-root attribution; (4) opt-in narrowed execution via `--skip-unsatisfiable` and `--runnable` on both `oc` and `agy` (with mocked host launchers) verifying only frontier items are dispatched, `stderr` reports skipped items by root blocker, `state.json` records `skipped_unsatisfiable` and `options["skip_unsatisfiable"]`, `events.jsonl` records `"runnable-frontier-narrowed"`, and `execution-report.md` lists the skipped items and root blockers; (5) empty runnable frontier clean refusal with zero durable state (including a Set whose only unblocked item is an Order 00 orchestrator with blocked children); and (6) fail-closed structural lint refusal on a runnable frontier item under `--skip-unsatisfiable` (with zero misleading narrowed-run `stderr` notice) plus preserved `--poll-for-deps` waiting on chained dependents of an external `approved` plan. All tests pass with `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-04 Add one user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (with zero em or en dashes), run targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, and commit only declared `Scope-Paths` via `aw commit 31xew-duy87 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: `CHANGELOG.md` documents grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` root blockers, runnable-frontier reporting, and `--skip-unsatisfiable` (alias `--runnable`) under `## 2.0.0 (pending)` with zero em or en dashes; all targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass; and `aw commit 31xew-duy87` commits only the declared `Scope-Paths` without pushing or tagging.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Consolidated runner modules**: The former `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` paths named in backlog item `97cux-jud43` now live at `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (alongside sibling runners `agent_workflows/runners/codex.py` and `agent_workflows/runners/kiro.py`). Existing tests import `from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd`.
- **Single shared policy-flag registry**: All four runners register policy flags from `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` through `runner_shared.register_run_policy_flags` on both `start` and `resume` subparsers, refuse `RESUME_REFUSE` flags on `resume` via `runner_shared.refuse_frozen_flags_on_resume`, initialize runs via `runner_shared.initialize_run_core`, and render `execution-report.md` via `runner_shared.write_report`.
- **Skip-flag naming family and alias pattern**: Repository commands use `--skip-<reason>` for opt-in partial-batch narrowing (`aw set --skip-refused` in `agent_workflows/status_set.py` and `aw partition --skip-ineligible` in `agent_workflows/partition.py`). `runner_shared.register_run_policy_flags` registers secondary aliases directly on the canonical flag (for example `--prompt` on `--post-prompt` and `--conflict` on `--on-conflict`), so registering `--skip-unsatisfiable` as canonical with `--runnable` as an alias honors both spellings in backlog item `97cux-jud43`.
- **Single-item refusal compatibility**: Existing tests in `tests/test_freeze_time_refusal.py` (`TestFreezeTimeRefusal`, `TestFreezeRefusalColorStyling`, and review-relaxation tests) and `tests/test_dep_recovery_and_orch_approval_warning.py` assert exact single-item `[RUN-DEPENDENCY-UNSATISFIABLE]` substrings, bold yellow (`\033[1;33m`) consumer ID styling, bold cyan (`\033[1;36m`) target ID styling, plain-text absence of `\033[`, and status-specific recovery hints. Preserving the single-item format when a root blocker has exactly one direct dependent and zero transitive dependents keeps those tests green.
- **Behavioral tests only (`GEMINI.md` Rule 6)**: Tests must construct synthetic repositories via `tests/record_builder.py::RecordBuilder`, execute the real runner functions, and assert on observable outputs, exit codes, and durable files without `inspect`, `ast`, or source-text assertions.
- **Technical writing and dash rule (`GEMINI.md` Rule 3, `.aw/system/workflows/technical-writing/technical-writing.md`)**: User-facing prose (`CHANGELOG.md`, CLI help, error text) must use plain hyphens, colons, or parentheses instead of em or en dashes.
- **Symbol citations (`IPD-C801`)**: Cite code by path and symbol (`path::symbol` or `module.symbol`), never bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Freeze-time dependency check (`agent_workflows/runner_shared.py::enforce_freeze_time_refusal`) | Evaluates dependencies one hop at a time and emits one flat `[RUN-DEPENDENCY-UNSATISFIABLE]` line per failing edge. Does not propagate unsatisfiability across a multi-step serial chain, does not group dependents by root blocker, and does not report the runnable frontier or a copyable next command. | Extract fixed-point dependency analysis (`analyze_freeze_dependencies`) that computes the runnable frontier, traces transitive dependents to their root blocker(s), collapses multi-dependent root blockers into one grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` block, and appends the runnable frontier with a copyable next command. |
| F-02 | Shared runner initialization and report rendering (`agent_workflows/runner_shared.py::initialize_run_core`, `_initialize_run_core_once`, `write_report`) | All four runner drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) delegate initialization and report writing to `runner_shared.py`. No opt-in flag currently narrows a queue with unsatisfiable dependencies to its runnable frontier. | Add `--skip-unsatisfiable` (alias `--runnable`) to `RUN_POLICY_FLAGS` and `register_run_policy_flags` (`RESUME_REFUSE`), refuse combination with `--poll-for-deps` via `RunFlagRefusal`, add `narrow_queue_to_runnable_frontier`, and record skipped items and root blockers to `stderr`, `state.json`, `events.jsonl`, and `execution-report.md`. |
| F-03 | Driver module paths in backlog item `97cux-jud43` | Backlog item `97cux-jud43` names `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`. Those files do not exist at the top level; the active driver modules are `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`. | Target `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` in `tests/test_runner_runnable_frontier.py` (while implementation in `agent_workflows/runner_shared.py` covers all four runners). |
| F-04 | `--poll-for-deps` interaction (`agent_workflows/runner_shared.py::enforce_freeze_time_refusal`, `initialize_run_core`) | When `--poll-for-deps` is active and all unmet dependencies are actionable external artifacts (`_is_waitable_external_dep`), `enforce_freeze_time_refusal` raises `WaitableExternalDependencies` so `initialize_run_core` polls until they complete. | Preserve `WaitableExternalDependencies` when every root blocker (including root blockers of transitive in-queue dependents) is a waitable external dependency; refuse combining `--skip-unsatisfiable` with `--poll-for-deps` up front via `RunFlagRefusal`. |

## Proposed changes (ordered, validatable)

### Freeze-time dependency analysis and narrowing flow

The flowchart below shows the decision flow across `initialize_run_core`, `narrow_queue_to_runnable_frontier`, and `enforce_freeze_time_refusal`. The numbered steps and `E-01` through `E-04` are normative.

```mermaid
flowchart TD
    A["Operator invokes aw oc/agy run <selectors>"] --> B{"Both --skip-unsatisfiable and --poll-for-deps passed?"}
    B -->|Yes| C["Raise RunFlagRefusal before durable state"]
    B -->|No| D["Build queue in _initialize_run_core_once"]
    D --> E["analyze_freeze_dependencies: fixed-point runnable frontier and root blockers"]
    E --> F{"Any unsatisfiable dependencies?"}
    F -->|No| G["Run enforce_freeze_time_refusal and proceed with full queue"]
    F -->|Yes| H{"--skip-unsatisfiable / --runnable passed?"}
    H -->|No| I{"All root blockers waitable external and --poll-for-deps active?"}
    I -->|Yes| J["Raise WaitableExternalDependencies and poll"]
    I -->|No| K["Fail closed: emit grouped root blockers + runnable frontier + next command"]
    H -->|Yes| L{"Runnable frontier non-empty?"}
    L -->|No| M["Fail closed: emit grouped root blockers + empty frontier error"]
    L -->|Yes| N["Narrow queue to runnable frontier"]
    N --> O["Run enforce_freeze_time_refusal and remaining gates on narrowed queue"]
    O --> P["Log skipped items to stderr, persist state.json, events.jsonl, execution-report.md, and run"]
```

### Detailed changes

1. **Fixed-point dependency analysis and grouped refusal formatting in `agent_workflows/runner_shared.py` (`E-01`)**:
   - Add `_is_dispatchable_entry(entry: Mapping[str, Any]) -> bool`: returns `False` if either `entry.get(NEEDS_INPUT_KEY, False)` or `entry.get("needs_input", False)` is truthy, or if `action = str(entry.get("action") or "").strip().lower()` is not in `("review", "execute", "plan", "orchestrate")`; otherwise checks `entry.get("status") == "queued"` when `"initial_status"` is present in `entry` (all queues built by `_initialize_run_core_once`), and falls back to `initial_queue_status(entry.get("status"), action=action) == "queued"` when `"initial_status"` is absent (preserving compatibility with hand-constructed unit-test entries such as `{"status": "approved", "action": "execute"}` while keeping frozen `"reviewed"` and terminal entries non-dispatchable).
   - Add typed dataclasses or `NamedTuple` definitions:
     - `RootBlockerGroup`: `root_id6`, `edge_tok`, `target_status`, `target_artifact_type`, `in_queue`, `why`, `direct_dependents` (ordered tuple of consumer `id6`s plus per-consumer metadata for single-item rendering), `transitive_dependents` (ordered tuple of downstream `id6`s excluding any already in `direct_dependents`), and `waitable_external: bool`.
     - `FreezeDependencyAnalysis`: `runnable_frontier_ids: tuple[str, ...]`, `blocked_item_ids: tuple[str, ...]`, `non_dispatchable_ids: tuple[str, ...]`, `orchestrator_blocked_ids: tuple[str, ...]`, `root_blocker_groups: tuple[RootBlockerGroup, ...]`, `item_root_blockers: dict[str, tuple[str, ...]]`, and `waitable_external_deps: tuple[tuple[str, str, str, str], ...]`.
   - Implement `analyze_freeze_dependencies(queue, *, repo, full_auto=False, review_unreviewed_deps=False, allow_waitable_external_deps=False) -> FreezeDependencyAnalysis`:
     - Build `queue_by_id` preserving input queue order.
     - Initialize `runnable_ids = {id6 for id6, e in queue_by_id.items() if _is_dispatchable_entry(e)}`.
     - Run a fixed-point pruning loop: in each pass, remove any `id6` in `runnable_ids` that has at least one parsed dependency edge neither satisfied by `edge_satisfied(edge, consumer_item, state, queue_by_id)` nor satisfiable by an entry still in `runnable_ids` under the existing `executed` (review-consumer relaxation, execute/orchestrate, or `full_auto` review) and `exists`/`state` (`action_can_satisfy_edge`) rules. Repeat until no ID is removed.
     - After the dependency fixed-point loop settles, exclude any `action == "orchestrate"` entry in `runnable_ids` whose non-empty `setid` has at least one other member in `queue` that is not in `runnable_ids`, recording it in `orchestrator_blocked_ids` (never emitting a spurious `[RUN-DEPENDENCY-UNSATISFIABLE]` finding on the orchestrator itself, because its children's root blockers already explain why the Set cannot retire).
     - Preserve original queue order for `runnable_frontier_ids = tuple(id6 for id6 in queue_order if id6 in runnable_ids)`.
     - For every item in `queue` (preserving existing checks on all queued items, including non-dispatchable items that declare broken edges), inspect every edge not satisfied on disk/queue and not satisfiable within `runnable_ids`:
       - If the edge target is not itself a blocked-by-dependency queue item (for example it is absent from the queue, frozen awaiting approval or attended hold, queued for `review` without `--full-auto`, or has an action that cannot satisfy the edge), record a direct root-blocker hit keyed by `(target_id6, edge_tok, target_status, why)` and compute `waitable_external = bool(allow_waitable_external_deps and target_id6 and target_id6 not in queue_by_id and _is_waitable_external_dep(edge, target_status))`.
       - If the edge target IS in `queue_by_id` and was pruned due to its own unsatisfied dependencies, walk upstream through the blocked-item graph with a cycle-safe `visited` set to collect all upstream root-blocker keys and attach this consumer as a transitive dependent on each root blocker (falling back to a direct finding only if no external/non-dispatchable root exists, such as a synthetic cycle passed directly to `enforce_freeze_time_refusal`).
   - Implement formatting helpers:
     - `format_unsatisfiable_dependency_findings(analysis, *, queue_by_id, host, pal)`:
       - For any `RootBlockerGroup` with `len(direct_dependents) == 1 and len(transitive_dependents) == 0`, render the exact existing single-line `[RUN-DEPENDENCY-UNSATISFIABLE]` format with consumer `pal(id6, "bold", "yellow")`, target `pal(root_id6, "bold", "cyan")`, `[<atype> <styled_id6> at <rel_path>, status: <status>]`, and the exact existing status- and queue-aware recovery hint.
       - For any `RootBlockerGroup` with `len(direct_dependents) + len(transitive_dependents) >= 2`, render one grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` block naming the root blocker (`pal(root_id6, "bold", "cyan")`), its status and `why`, total blocked count, `Direct:` dependent IDs (`pal(..., "bold", "yellow")`), optional `Transitive:` dependent IDs (omitted when empty), and `Next:` root-blocker recovery guidance.
       - Partition rendered findings into `blocking_findings` (groups where `not group.waitable_external`) and `waitable_findings` (groups where `group.waitable_external`).
     - `format_runnable_frontier_hint(frontier_ids, *, total_count, host, pal, selectors=None)`:
       - When `frontier_ids` is non-empty, return lines naming the runnable frontier count and IDs plus a copyable next command: `aw {host} run --skip-unsatisfiable {shlex.join(selectors)}` when `selectors` is provided (and explicit `aw {host} run {frontier_ids_str}` when `selectors` is omitted or as an alternate line).
       - When `frontier_ids` is empty, return a single line stating `Runnable frontier: none (0 of {total_count} item(s) ready now).` with no runnable command.
   - Update `enforce_freeze_time_refusal`:
     - Add optional keyword parameter `selectors: Sequence[str] | None = None`.
     - Track `direct_failing_ids` across undetermined-action findings, missing-file/unknown-type/prompt/spec/backlog structural findings, non-deferred IPD diagnostics (`direct_failing_ipd_ids | {r.id6 for r in remaining_ipd_diags} | set(collapsed_s408_by_orch)`, excluding `deferred_stale_orchs`), and Category B item findings (`{f.item_id for f in preflight_report.item_findings if f.item_id}`). Exclude `direct_failing_ids` and any queued item that transitively depends on them (plus any orchestrator whose Set loses a member) from the advertised runnable frontier; if Category A `preflight_report.repo_findings` is non-empty, treat the advertised runnable frontier as empty.
     - Replace the flat per-edge `[RUN-DEPENDENCY-UNSATISFIABLE]` loop with `analyze_freeze_dependencies` and `format_unsatisfiable_dependency_findings`.
     - Append `format_runnable_frontier_hint(...)` to the `DriverError` message whenever dependency-unsatisfiable findings are present in `findings`, directly ahead of `"No work started, and nothing durable was created."`.

2. **Opt-in `--skip-unsatisfiable` / `--runnable` flag, queue narrowing, and run-output recording in `agent_workflows/runner_shared.py` (`E-02`)**:
   - Add a `RunPolicyFlag` entry to `RUN_POLICY_FLAGS`:
     - `flag="--skip-unsatisfiable"`, `dest="skip_unsatisfiable"`, `kind="bool"`, `implemented=True`, `owner="runner_shared.narrow_queue_to_runnable_frontier"`, `resume_rule=RESUME_REFUSE`, with clear `--help` text naming `--runnable` as an alias and stating that structural and other freeze-time gates still fail closed.
   - In `register_run_policy_flags`, when `row.dest == "skip_unsatisfiable"`, pass both `row.flag` and `"--runnable"` to `parser.add_argument(..., action=_argparse.BooleanOptionalAction, default=None if resume else False, ...)`.
   - In `initialize_run_core` (ahead of `_initialize_run_core_once` and before any durable state), check if both `bool(getattr(args, "skip_unsatisfiable", False))` and `poll_interval is not None` are set; if so, raise `RunFlagRefusal` explaining that `--skip-unsatisfiable` and `--poll-for-deps` cannot be combined.
   - Implement `narrow_queue_to_runnable_frontier(queue, *, repo, full_auto=False, host="oc", color=None, review_unreviewed_deps=False, selectors=None) -> tuple[list[dict[str, Any]], dict[str, Any] | None]`:
     - Run `analyze_freeze_dependencies(queue, repo=repo, full_auto=full_auto, review_unreviewed_deps=review_unreviewed_deps, allow_waitable_external_deps=False)`.
     - If `not analysis.root_blocker_groups`, return `(list(queue), None)` so clean queues are completely untouched.
     - If `not analysis.runnable_frontier_ids`, format the grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` findings and raise `DriverError` stating that `--skip-unsatisfiable` left an empty runnable frontier (`0 of N selected item(s) runnable`) followed by `"No work started, and nothing durable was created."`.
     - Otherwise, build the narrowed queue containing only entries with `id6 in set(analysis.runnable_frontier_ids)` (in original queue order, with `"position"` re-indexed `1..len(narrowed)`). Note that a dispatchable root blocker (such as a `to-review` plan queued for `review` without `--full-auto`) remains in `runnable_frontier_ids` so it can be reviewed now while its blocked `execute` dependents are skipped. Construct a JSON-serializable skip record:
       - `"runnable_ids"`: `list(analysis.runnable_frontier_ids)`
       - `"skipped"`: list of skipped entries not in `runnable_frontier_ids` (blocked items with `reason="unsatisfiable-dependency"` and their `root_blockers`, excluded orchestrators with `reason="orchestrator-with-blocked-children"` and their Set's root blockers, and dropped non-dispatchable entries such as frozen `reviewed` blockers with `reason="non-dispatchable-blocker"` or `"non-dispatchable"`).
       - `"root_blockers"`: list of grouped blocker dictionaries (`id6`, `edge`, `status`, `why`, `direct_dependents`, `transitive_dependents`).
   - Wire into `_initialize_run_core_once`:
     - Immediately before calling `enforce_freeze_time_refusal`, if `bool(getattr(args, "skip_unsatisfiable", False))`:
       - Call `narrow_queue_to_runnable_frontier(...)`.
       - When a skip record is returned, replace `queue`, recompute `queue_ids`, and prune `set_sessions` to surviving Set IDs.
     - Pass `selectors=args.selectors` into `enforce_freeze_time_refusal(...)`, then run `enforce_orchestrator_shape_gate({"queue": queue}, repo=repo)`.
     - After both `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` pass, if a skip record is present, print a concise grouped notice to `sys.stderr` naming each root blocker, the skipped dependents, and the surviving runnable frontier (so a structural or shape refusal on the narrowed queue never emits a misleading narrowed-run notice).
     - When persisting run state:
       - If the skip record is present, store `state["skipped_unsatisfiable"] = frontier_narrow_record` and append `{"at": utc_now(), "event": "runnable-frontier-narrowed", **frontier_narrow_record}` to `events.jsonl`.
   - Update `runner_shared.write_report`:
     - When `state.get("skipped_unsatisfiable")` is a non-empty mapping with skipped entries, append a `## Skipped Unsatisfiable Items (--skip-unsatisfiable)` section listing each root blocker (ID, status, reason) and its direct and transitive skipped items without altering the main queue table columns.

3. **Behavioral tests in `tests/test_runner_runnable_frontier.py` (`E-03`)**:
   - Mark module with `pytestmark = pytest.mark.core`.
   - Build synthetic Git repositories with `tests/record_builder.py::RecordBuilder` and commit records before running `oc` and `agy` drivers.
   - Exercise both `agent_workflows.runners.oc` and `agent_workflows.runners.agy` across all six test scenarios listed in `E-03`, including mocked host execution (`oc.run_opencode` / `agy.run_agy_turn` or `oc.run_queue` / `agy.run_queue` dispatch assertions) proving that blocked items are never launched while runnable frontier items are dispatched cleanly.

4. **Changelog update, validation gates, and scoped commit (`E-04`)**:
   - Add one user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (zero em or en dashes).
   - Run targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition`, then commit only declared `Scope-Paths` via `aw commit 31xew-duy87 -- <paths>`.

## Deferred / out of scope (with reason)

- Amending specification `76hik-sih74` Section 2.1 grammar table: deferred to a separate documentation sync if the maintainer wants Section 2.1 updated, matching the precedent of `60guf-cah10` (`--poll-for-deps`) and `--pre-prompt`/`--post-prompt`, and avoiding unnecessary edits to an approved specification file during unattended execution.
  - Carrier-Declined: specification `76hik-sih74` preamble already documents Section 2.1's grammar snapshot as point-in-time, and recent policy flags (`--poll-for-deps`, `--pre-prompt`, `--post-prompt`) shipped without touching `76hik-sih74`.
- Adding mid-run dynamic re-admission of skipped items after an operator unblocks a root blocker in another terminal: out of scope because queue membership is frozen at run initialization (`spec 76hik-sih74` Section 2.1); operators re-run the selection after resolving the root blocker (or use `--poll-for-deps` when waiting on actionable external prerequisites).
  - Carrier-Declined: violates the frozen-queue contract of `aw <host> run`.
- Re-creating legacy top-level shims `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`: out of scope because runners were intentionally consolidated under `agent_workflows/runners/`.
  - Carrier-Declined: pre-release architecture forbids restoring deprecated module shims.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py`, `tests/test_runner_runnable_frontier.py`, and `CHANGELOG.md` are modified.
- Under-scope: none. `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` all inherit `RUN_POLICY_FLAGS`, `register_run_policy_flags`, `refuse_frozen_flags_on_resume`, `initialize_run_core`, and `write_report` directly from `agent_workflows/runner_shared.py`.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_runner_runnable_frontier.py` (all tests pass, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_freeze_time_refusal.py tests/test_dep_recovery_and_orch_approval_warning.py tests/test_poll_for_deps.py` (existing freeze-time refusal, recovery-hint, and poll-for-deps suites remain green)
3. `python3 -m pytest` (bare core suite, 0 failures)
4. `make typecheck` (0 mypy errors)
5. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md`

## Spec / documentation sync

Adds one user-facing `CHANGELOG.md` bullet under `## 2.0.0 (pending)` describing grouped `[RUN-DEPENDENCY-UNSATISFIABLE]` root-blocker output, runnable-frontier reporting, and `--skip-unsatisfiable` (alias `--runnable`). Updates `--help` text via `RUN_POLICY_FLAGS`. No specification edit is required (see Deferred / out of scope).

## Open questions

None. Default fail-closed refusal, root-blocker grouping, runnable-frontier reporting, and opt-in narrowed execution are specified directly by backlog item `97cux-jud43`; using `--skip-unsatisfiable` as canonical with `--runnable` as an alias follows existing repository conventions (`--skip-refused`, `--skip-ineligible`, and alias registration in `runner_shared.register_run_policy_flags`) so both spellings named in the backlog item work without requiring a pre-execution choice.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_runner_runnable_frontier.py tests/test_freeze_time_refusal.py tests/test_dep_recovery_and_orch_approval_warning.py` output confirming fixed-point root-blocker grouping, single-item backward compatibility, ANSI color/plain formatting, runnable-frontier listing with copyable next command, and zero regressions on existing freeze-time refusal tests.
  - Observed evidence: `python3 -m pytest -v tests/test_runner_runnable_frontier.py tests/test_freeze_time_refusal.py tests/test_dep_recovery_and_orch_approval_warning.py` -> `6 workers [58 items]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `58 passed in 11.76s` (exit 0).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_runner_runnable_frontier.py tests/test_poll_for_deps.py` output confirming `--skip-unsatisfiable` and `--runnable` parser registration on both `oc` and `agy`, `resume` refusal, `--skip-unsatisfiable` plus `--poll-for-deps` `RunFlagRefusal`, narrowed queue creation and execution on both hosts, `stderr` skip summary (emitted only after freeze-time and shape gates pass), `state.json` `skipped_unsatisfiable` and `options["skip_unsatisfiable"]`, `events.jsonl` `"runnable-frontier-narrowed"`, `execution-report.md` skipped section, empty-frontier clean refusal (including an orchestrator-only Set with blocked children), and preserved structural-gate and `--poll-for-deps` behavior.
  - Observed evidence: `python3 -m pytest -v tests/test_runner_runnable_frontier.py tests/test_poll_for_deps.py` -> `6 workers [32 items]`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `32 passed in 3.83s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_runner_runnable_frontier.py` output showing 100% pass across both `oc` and `agy` drivers and `0 unlisted slow tests`, plus `git diff --stat -- tests/test_runner_runnable_frontier.py`.
  - Observed evidence: `python3 -m pytest tests/test_runner_runnable_frontier.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `26 passed in 3.26s` (exit 0); commit `da665bcaf9b5af736f8c4fd57a53e8fbe26e9a9c` stat: `tests/test_runner_runnable_frontier.py | 982 ++++++++++++++++++++++`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff -- CHANGELOG.md` (verifying zero em or en dashes), bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md` output, and `git show --stat` of the `aw commit 31xew-duy87` commit confirming only declared `Scope-Paths`.
  - Observed evidence: `CHANGELOG.md` bullet added under `## 2.0.0 (pending)` with zero em or en dashes (`git show HEAD -- CHANGELOG.md` verified); `aw suite` (bare core suite) -> `0 unlisted slow tests`, `4565 passed, 1 skipped, 11 warnings in 93.50s (0:01:33)` (exit 0); `make typecheck` -> `Success: no issues found in 241 source files` (exit 0); `aw check all --agent` -> `outcome: "conforms"`, `exit: 0`, `findings_by_severity: {"error":0,"warning":0,"info":50}`; `aw sanitize --agent` -> `outcome: "clean"`, `exit: 0`, `checked: 11972`, `findings: 0`; `aw commit 31xew-duy87` commit `da665bcaf9b5af736f8c4fd57a53e8fbe26e9a9c` stat: `CHANGELOG.md | 2 +`, `agent_workflows/runner_shared.py | 1433 +++---`, `tests/test_runner_runnable_frontier.py | 982 +++` (3 files, only declared `Scope-Paths`); `aw ipd lint --phase pre-transition` confirmed conforming (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/31xew-duy87.jsonl`).

Scope fence (declared in `.aw/records/meta/31xew-duy87.jsonl`): `agent_workflows/runner_shared.py`, `tests/test_runner_runnable_frontier.py`, `CHANGELOG.md`. Justify any needed path outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs and diffs into `V-01` through `V-04`; never claim a check passed without running it.

Commits: commit only scoped changes through `aw commit 31xew-duy87 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 31xew-duy87 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.

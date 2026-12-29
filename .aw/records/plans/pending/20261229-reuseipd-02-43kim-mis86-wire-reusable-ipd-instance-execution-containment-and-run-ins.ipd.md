---
id: 43kim-mis86
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/43kim-mis86.jsonl; use `aw show 43kim-mis86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire reusable IPD instance execution, containment, and run inspection into runner_shared and run_cli

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire standing reusable Implementation Plan Document (IPD) execution into the shared runner execution path (`agent_workflows/runner_shared.py`) and run inspection views (`agent_workflows/run_cli.py`, `agent_workflows/run_viewer.py`) after child plan `62yub-xeq40` reaches `executed`:

1. Instruct execution and verification turns for `reusable` plans to keep the standing file under `.aw/records/plans/reusable/` untouched and emit structured E/V results and evidence bindings in the run outcome JavaScript Object Notation (JSON).
2. Route reusable IPD completion in `agent_workflows/runner_shared.py::execute_item_core` through a dedicated non-finalizing instance verification and persistence path (`complete_reusable_ipd_instance`, proposed) instead of `driver_finalize`, enforcing containment on `IPD-REUSE-SOURCE-STABLE` / `IPD-REUSE-NO-TERMINAL-MOVE` failures and bounded retries on `IPD-REUSE-INSTANCE` failures while making all three `reusable_ipd` verification predicates statically reachable from runner entrypoints.
3. Surface recorded reusable instance summaries in `aw runs show` (`agent_workflows/run_cli.py` and `agent_workflows/run_viewer.py`) and validate end-to-end multi-run reusable execution in `tests/test_reusable_ipd_runner.py` (proposed).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reusable worker and verifier prompts and shared runner completion path

- [ ] E-01 Update `agent_workflows/runner_shared.py::build_prompt` and `agent_workflows/runner_shared.py::build_verifier_prompt` for standing reusable IPDs
  - Depends on: none
  - Expected outcome: When `item.get("initial_status") == "reusable"` (or `plan_bucket(plan_path) == "reusable"`):
    1. `build_prompt` emits a dedicated `## Reusable IPD execution rules` notice stating that the standing plan under `.aw/records/plans/reusable/` must remain untouched (no edits, no status transitions, no move to `executed/`) and specifies the required `reusable_instance` object in the outcome JSON (`e_items` mapping each `E-*` ID to `{"execution_state": "performed"}` and `v_items` mapping each `V-*` ID to `{"result": "pass", "observed_evidence": "...", "evidence_bindings": [{"kind": "...", "ref": "...", "sha256": "..."}]}`).
    2. `build_prompt` includes a `build_reusable_instance_retry_notice(item, recovery)` helper so retryable `IPD-REUSE-INSTANCE` failures supply an actionable correction packet naming the missing or failing V-items, missing evidence bindings, or scope-delta gaps.
    3. `build_verifier_prompt` tells the independent verifier to validate the standing source plan's requirements against the candidate repo diff, test output, and the worker's `reusable_instance` outcome JSON, and to fail verification if the standing source file in `reusable/` was edited or moved.
    One-off `approved` and `auto-approved` prompts remain byte-identical.
  - Execution state: pending

- [ ] E-02 Implement `complete_reusable_ipd_instance` (proposed) and wire it into `agent_workflows/runner_shared.py::execute_item_core`
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py` defines `complete_reusable_ipd_instance(...)` and routes both isolated-lane and non-isolated execute completion arms in `execute_item_core` to it whenever `item.get("initial_status") == "reusable"` (never calling `driver_finalize` for a reusable plan):
    1. Reads the frozen begin receipt (`ipd_lifecycle.read_receipt`) and calls `reusable_ipd.verify_reusable_no_terminal_move(...)` first: on failure, emits the exact `[IPD-REUSE-NO-TERMINAL-MOVE]` refusal via `record_refusal`, preserves/quarantines the lane without integrating to `main`, marks `disposition = "fail-gate"` and `item["status"] = "fail-gate"` (non-retryable `FAIL ITEM after containment`), and cascades dependents.
    2. Calls `reusable_ipd.verify_reusable_source_stable(...)`: on failure, emits the exact `[IPD-REUSE-SOURCE-STABLE]` refusal via `record_refusal`, preserves/quarantines the lane without integrating to `main`, marks `disposition = "fail-gate"` and `item["status"] = "fail-gate"` (non-retryable `FAIL ITEM after containment`), and cascades dependents.
    3. Builds the frozen instance record via `reusable_ipd.build_reusable_instance_record(...)` (from begin receipt, outcome `reusable_instance` payload, verifier verdict, reconciled scope delta, and run-owned commits), writes it atomically to `<run_dir>/instances/<id6>.json` via `reusable_ipd.write_reusable_instance_record(...)`, and validates it via `reusable_ipd.verify_reusable_instance_record(...)`: on failure, records `[IPD-REUSE-INSTANCE]` refusal and retries within `frozen_retry_budget(state)` (re-queuing with `recovery_next = True` and correction packet); when budget is exhausted, marks `FINALIZE_RETRY_EXHAUSTED_STATUS` and preserves the lane without integration (`RETRY, then FAIL ITEM`).
    4. When all three predicates pass: calls `ipd_lifecycle.consume_begin_receipt(repo, id6)` (and lane copy if isolated) so subsequent run instances can begin cleanly; integrates lane commits onto `main` under `integrate_under_repository_lock` / `integrate_lane_branch` when the instance produced commits (or tears down the clean zero-commit lane without requiring a merge for read-only audit runbooks); records `reusable_instance_path`, `reusable_instance_digest`, and `reusable_instance_verified = True` on `attempt` and `item`; appends a `reusable-instance-verified` event to `events.jsonl`; marks the queue item `executed` (matching `agent_workflows/artifact_audit.py`'s existing `("reusable", "reusable")` rule for completed `execute` items); and explicitly skips `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items`.
    5. Guards `dependency_status_detailed` so an in-run queue item whose `initial_status == "reusable"` does not falsely satisfy an `executed:<id6>` dependency edge.
  - Execution state: pending

### Task group 2: Run inspection surface and end-to-end runner integration tests

- [ ] E-03 Surface reusable instance records in `agent_workflows/run_cli.py` and `agent_workflows/run_viewer.py`
  - Depends on: E-02
  - Expected outcome: `agent_workflows/run_cli.py::_run_show` and `agent_workflows/run_viewer.py` detect `<run_dir>/instances/*.json` via `reusable_ipd.list_reusable_instance_records(run_dir)` when inspecting a run. Machine outputs (`--json` and `--agent`) include a `reusable_instances` list (containing `plan_id`, `run_id`, `source_path`, `source_bytes_sha256`, `v_passed`, `v_total`, `scope_result`, `commits`, and `instance_path` relative to the run dir) when non-empty, and human output renders a compact reusable-instances summary block without altering existing output for runs that executed no reusable IPDs.
  - Execution state: pending

- [ ] E-04 Add end-to-end runner integration tests in `tests/test_reusable_ipd_runner.py` (proposed) and run validation
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_reusable_ipd_runner.py` executes real `execute_item_core` / runner scenarios against temporary git repositories with standing `reusable/` plans (zero source-inspection code-pinning):
    - Clean mutating reusable run: modifies only an in-scope product file, commits with run/item trailers, writes `reusable_instance` in outcome JSON, leaves `.aw/records/plans/reusable/<fname>` byte-identical with status `reusable`, writes `<run_dir>/instances/<id6>.json`, integrates the product commit to `main`, consumes the begin receipt, and succeeds on a second consecutive run under a distinct `run_id` (producing two distinct frozen instance files).
    - Clean read-only reusable run: makes zero product commits, writes complete `reusable_instance` with passing V results and evidence bindings, passes all three predicates, leaves `reusable/` untouched, and tears down its clean lane.
    - Source-mutation failure: worker edits one byte of the standing plan -> `IPD-REUSE-SOURCE-STABLE` fails item after containment, no merge to `main`, standing source on `main` stays unchanged.
    - Terminal-move failure: worker runs `git mv` into `executed/` or flips status to `executed` -> `IPD-REUSE-NO-TERMINAL-MOVE` fails item after containment, no merge to `main`, standing source stays in `reusable/`.
    - Incomplete instance record: worker omits a V-item or evidence binding -> `IPD-REUSE-INSTANCE` triggers bounded retry with correction packet, then fails item on budget exhaustion.
    - `aw runs show` (`run_cli` / `run_viewer`) displays the recorded reusable instance summary.
    - `agent_workflows/run_evidence.py::prove_predicate_reachability` returns `reachable` for `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.verify_reusable_instance_record`, `reusable_ipd.verify_reusable_no_terminal_move`, `reusable_ipd.write_reusable_instance_record`, and `runner_shared.complete_reusable_ipd_instance`.
    All targeted tests, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` pass.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/run_selection_policy.py::_IPD_ACTIONS["reusable"]` is already `ACTION_EXECUTE`, and `agent_workflows/runner_shared.py::skip_dispatch_if_already_landed` already skips the already-landed shortcut when `item.get("initial_status") == "reusable"`.
- `agent_workflows/artifact_audit.py` already treats on-disk `("reusable", "reusable")` as matching a completed `execute` queue item with `status == "executed"`. Reusing `item["status"] = "executed"` alongside `item["reusable_instance_verified"] = True` and `item["reusable_instance_path"]` avoids introducing a new status across ten unrelated dashboard, analytics, watch, attention, and shutdown vocabularies, while keeping `dependency_status_detailed` guarded so an in-run reusable item never satisfies an `executed:<id6>` edge.
- `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES` consists of `("runners.oc", "runners.agy", "runner_shared")`. Calling `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.verify_reusable_instance_record`, and `reusable_ipd.verify_reusable_no_terminal_move` inside `complete_reusable_ipd_instance` (proposed in `agent_workflows/runner_shared.py`, called from `execute_item_core`) makes all three predicates genuinely executed at runtime and statically `reachable` for Order 03 (`92pig-ser24`).
- `DECISIONS.md` D138 / `agent_workflows/check_engine.py` forbid standing `reusable/` plans from discharging backlog or spec gates; reusable execution completion must therefore bypass `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items`.

### Reusable IPD runner execution, containment, and retry flow

```mermaid
flowchart TD
    Dispatch["execute_item_core: item.initial_status == reusable"] --> Begin["driver_begin freezes source_bytes_sha256 + base_head + deps"]
    Begin --> Prompt["build_prompt with Reusable IPD rules (do not edit standing file)"]
    Prompt --> Turn["Worker executes and writes outcome JSON with reusable_instance"]
    Turn --> Verify["Optional verifier / suite check earns integration"]
    Verify --> NoTerm{"verify_reusable_no_terminal_move passes?"}
    NoTerm -->|No| ContainTerm["Record IPD-REUSE-NO-TERMINAL-MOVE; contain lane; fail-gate; no merge"]
    NoTerm -->|Yes| Stable{"verify_reusable_source_stable passes?"}
    Stable -->|No| ContainStable["Record IPD-REUSE-SOURCE-STABLE; contain lane; fail-gate; no merge"]
    Stable -->|Yes| WriteInst["Write <run_dir>/instances/<id6>.json and verify_reusable_instance_record"]
    WriteInst -->|Fail & budget left| Retry["Record IPD-REUSE-INSTANCE; re-queue with correction packet"]
    WriteInst -->|Fail & budget spent| FailInst["Record IPD-REUSE-INSTANCE; preserve lane; fail; no merge"]
    WriteInst -->|Pass| Consume["Consume begin receipt; integrate product commits (if any); skip autoclose; mark item executed"]
```

## Findings

- `agent_workflows/runner_shared.py::execute_item_core` routes every execute item through `driver_finalize` (`aw ipd finalize`), which assumes one-off `pending/ -> executed/` terminalization and calls `process_backlog_close` / `process_autoclose`.
- `agent_workflows/runner_shared.py::build_prompt` instructs workers to mutate the plan file in place (`E-*` / `V-*` bookkeeping), which violates `IPD-REUSE-SOURCE-STABLE` for standing plans.
- `agent_workflows/run_cli.py::_run_show` and `agent_workflows/run_viewer.py` do not inspect `<run_dir>/instances/*.json`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/runner_shared.py`**:
   - Add reusable IPD prompt instructions in `build_prompt` and `build_verifier_prompt`, plus `build_reusable_instance_retry_notice`.
   - Implement `complete_reusable_ipd_instance` invoking `reusable_ipd.verify_reusable_no_terminal_move`, `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.build_reusable_instance_record`, `reusable_ipd.write_reusable_instance_record`, and `reusable_ipd.verify_reusable_instance_record`.
   - Route `initial_status == "reusable"` items in `execute_item_core` (both lane and non-lane arms) through `complete_reusable_ipd_instance`, handling containment on `IPD-REUSE-NO-TERMINAL-MOVE` / `IPD-REUSE-SOURCE-STABLE`, bounded retry on `IPD-REUSE-INSTANCE`, begin-receipt consumption, product-commit integration or clean zero-commit teardown, and skipping backlog/spec autoclose.
   - Prevent in-run reusable items from satisfying `executed:<id6>` edges in `dependency_status_detailed`.
2. **`agent_workflows/run_cli.py` and `agent_workflows/run_viewer.py`**:
   - Load and display `<run_dir>/instances/*.json` summaries in `aw runs show` (human, `--json`, and `--agent`).
3. **`tests/test_reusable_ipd_runner.py` (proposed)**:
   - Add end-to-end runner integration tests covering clean mutating runs, clean read-only runs, consecutive multi-run execution, source-mutation containment, terminal-move containment, bounded instance retries, `aw runs show` rendering, and `prove_predicate_reachability` assertions.

## Deferred / out of scope (with reason)

- Promoting `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` to `BOUND`, amending specification `76hik-sih74` Section 4.7, updating reusable-plan documentation, and updating `tests/test_all_finding_codes_registry.py`: owned by sibling child plan `92pig-ser24` (Order 03).
  - Carrier: 92pig-ser24

## Scope check

- Over-scope: none. Touches only `runner_shared.py`, `run_cli.py`, `run_viewer.py`, and `tests/test_reusable_ipd_runner.py` (4 declared `scope_paths`).
- Under-scope: none. Covers prompt generation, verifier alignment, isolated and non-isolated execution paths, containment and retry actions, dependency-edge safety, operator inspection, and static reachability proof.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_reusable_ipd_records.py tests/test_finidem_reusable_not_finalized.py tests/test_already_landed_dispatch.py tests/test_action_table_runner_parity.py tests/test_artifact_audit.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

N/A in this child plan: specification `76hik-sih74` Section 4.7 and documentation updates are owned by child plan `92pig-ser24` (Order 03) immediately following this plan.

## Open questions

No open questions. Prompt structure, retry budget (`frozen_retry_budget`), containment semantics (`FAIL ITEM after containment` vs `RETRY, then FAIL ITEM`), queue-item status alignment (`agent_workflows/artifact_audit.py`), and autoclose exclusion (`DECISIONS.md` D138) are established by specification `76hik-sih74` Sections 3.2 and 4.7 and existing repository contracts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py` tests asserting that reusable execute/verifier prompts forbid standing-file edits and declare `reusable_instance`, that retry prompts render `IPD-REUSE-INSTANCE` correction packets, and that one-off `approved` prompts stay unchanged.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_already_landed_dispatch.py tests/test_artifact_audit.py` confirming end-to-end execution of mutating and read-only reusable IPDs, consecutive multi-run execution, containment on `IPD-REUSE-SOURCE-STABLE` and `IPD-REUSE-NO-TERMINAL-MOVE`, bounded retry on `IPD-REUSE-INSTANCE`, autoclose skipping, and `executed:<id6>` dependency-edge protection.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py` confirming `aw runs show` (human, `--json`, and `--agent`) renders recorded reusable instance summaries from `<run_dir>/instances/<id6>.json` and does not regress runs without reusable instances.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence as re; print({p: re.prove_predicate_reachability(p) for p in ('reusable_ipd.verify_reusable_source_stable', 'reusable_ipd.verify_reusable_instance_record', 'reusable_ipd.verify_reusable_no_terminal_move', 'reusable_ipd.write_reusable_instance_record', 'runner_shared.complete_reusable_ipd_instance')})"` confirming every predicate reports `'reachable'`, plus pasted output of bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 43kim-mis86 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `scope_paths` are `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `agent_workflows/run_viewer.py`, and `tests/test_reusable_ipd_runner.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 43kim-mis86 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing and validating all `E-*` and `V-*` items, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and a worker must not call it; in a standalone session, run `aw ipd finalize 43kim-mis86 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

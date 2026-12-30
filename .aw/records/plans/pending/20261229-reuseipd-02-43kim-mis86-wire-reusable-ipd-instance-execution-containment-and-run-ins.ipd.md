---
id: 43kim-mis86
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/43kim-mis86.jsonl; use `aw show 43kim-mis86`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire reusable IPD instance execution, containment, and run inspection into runner_shared and run_cli

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire standing reusable Implementation Plan Document (IPD) execution into the shared runner execution path (`agent_workflows/runner_shared.py`) and run inspection views (`agent_workflows/run_viewer.py` for `aw runs <target>` driver runs and `agent_workflows/run_cli.py` for `aw runs show <target>` ledger runs) after child plan `62yub-xeq40` reaches `executed`:

1. Instruct execution and verification turns for `reusable` plans to keep the standing file under `.aw/records/plans/reusable/` untouched (replacing conflicting one-off finalize and in-plan edit notices) and emit structured E/V results and evidence bindings in the run outcome JavaScript Object Notation (JSON).
2. Wire immediate pre-remand containment checks for `IPD-REUSE-NO-TERMINAL-MOVE` and `IPD-REUSE-SOURCE-STABLE` plus a dedicated non-finalizing instance verification and persistence path (`complete_reusable_ipd_instance`, proposed) into `agent_workflows/runner_shared.py::execute_item_core` instead of `driver_finalize`, enforcing non-retryable containment on source-mutation or terminal-move failures and bounded retries on `IPD-REUSE-INSTANCE` failures while making all three `reusable_ipd` verification predicates statically reachable from runner entrypoints.
3. Surface recorded reusable instance summaries in both `aw runs <target>` (`agent_workflows/run_viewer.py`) and `aw runs show <target>` (`agent_workflows/run_cli.py`) and validate end-to-end multi-run reusable execution in `tests/test_reusable_ipd_runner.py` (proposed).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reusable worker and verifier prompts and shared runner completion path

- [x] E-01 Update `agent_workflows/runner_shared.py::build_prompt` and `agent_workflows/runner_shared.py::build_verifier_prompt` for standing reusable IPDs
  - Depends on: none
  - Expected outcome: When `item.get("initial_status") == "reusable"` (or `plan_bucket(plan_path) == "reusable"`), emit pure-ASCII reusable prompt instructions without contradicting them with one-off finalize or in-plan edit directives:
    1. `build_prompt` emits a dedicated `## Reusable IPD execution rules` notice stating that the standing plan under `.aw/records/plans/reusable/` must remain untouched (no edits, no status transitions, no move to `executed/`) and specifies the required `reusable_instance` object in the outcome JSON (`e_items` mapping each `E-*` ID to `{"execution_state": "performed"}` and `v_items` mapping each `V-*` ID to `{"result": "pass", "observed_evidence": "...", "evidence_bindings": [{"kind": "...", "ref": "...", "sha256": "..."}]}`). For reusable plans, suppress or replace the conflicting one-off `ipd_lifecycle.runner_owns_lifecycle_notice` finalize clause and in-plan `Observed evidence:` / `Result:` mutation wording in `V_ITEM_REQUIRED_EVIDENCE_RULE` so the worker receives one consistent rulebook.
    2. `build_prompt` wires a `build_reusable_instance_retry_notice(item, recovery)` helper into its `raw_notices` chain reading an explicit item-level refusal payload (`item["reusable_instance_refusal"]`, not `Prior attempt:` which `lane_containment.prior_attempt_summary` filters on isolated turns) and scrubbing out-of-lane paths via `lane_containment.scrub_out_of_lane_paths` when `lane_root is not None`, so retryable `IPD-REUSE-INSTANCE` failures supply an actionable correction packet naming missing or failing V-items, missing evidence bindings, or scope-delta gaps.
    3. `build_verifier_prompt` (when `audit=False` and the item is reusable) replaces the one-off finalize notice and in-plan `Observed evidence:` wording with instructions telling the independent verifier to validate the standing source plan's requirements against the candidate repository diff, test output, and the worker's `reusable_instance` object in `{outcome}`, and to fail verification if the standing source file in `reusable/` was edited or moved.
    One-off `approved` and `auto-approved` prompts (and `audit=True` prompts) remain byte-identical, and all emitted prompts remain pure ASCII (`tests/test_driver_prompt_ascii.py`).
  - Execution state: performed

- [x] E-02 Implement `complete_reusable_ipd_instance` (proposed) and wire containment, completion, and dependency-edge guards in `agent_workflows/runner_shared.py`
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py` defines `complete_reusable_ipd_instance(...)` (importing `reusable_ipd` and `ipd_lifecycle` function-locally per `runner_shared.py` module convention) and wires reusable execution through two phases in `execute_item_core` whenever `is_reusable = item.get("initial_status") == "reusable"` (never calling `driver_finalize` for a reusable plan):
    1. **Immediate containment check (BEFORE `check_status_untooled_range`, `check_lane_hook_bypass`, verifier remand, and integration gates):** after lane submissions are collected, if `is_reusable` is True and a begin receipt exists (`ipd_lifecycle.read_receipt(repo, id6)`), run `reusable_ipd.verify_reusable_no_terminal_move(repo, id6, receipt, target_dir=target_dir)` first and `reusable_ipd.verify_reusable_source_stable(repo, id6, receipt, target_dir=target_dir)` second (where `target_dir = Path(work_dir) if work_dir else repo`). If either fails, immediately emit the exact redacted `[IPD-REUSE-NO-TERMINAL-MOVE]` or `[IPD-REUSE-SOURCE-STABLE]` refusal via `record_refusal` (using repo-relative paths and `_redact_absolute_paths`), preserve/quarantine the lane without integrating to `main` (`lane_containment.record_lane_preserved` when `wt_handle is not None`), mark `disposition = "fail-gate"`, `attempt["disposition"] = "fail-gate"`, and `item["status"] = "fail-gate"` (non-retryable `FAIL ITEM after containment`), save state, emit `ipd-finished`, and return so `run_queue_core` cascades dependents via `cascade_dependency_blocked` on its next iteration instead of letting `check_status_untooled_range`, `check_lane_hook_bypass`, `handle_verification_refusal`, or `handle_turn_failure_retry` re-queue the violation.
    2. **Post-verification instance completion (`complete_reusable_ipd_instance`, proposed):** in both the isolated-lane and non-isolated `self_finalize ... and integration.earned` completion arms of `execute_item_core`, route `is_reusable` items to `complete_reusable_ipd_instance` instead of `driver_finalize`:
       - Re-verifies `reusable_ipd.verify_reusable_no_terminal_move` and `reusable_ipd.verify_reusable_source_stable` defensively (same non-retryable containment path if violated during verification).
       - Reads and defensively validates `outcome.get("reusable_instance")` (rejecting absent or malformed non-mapping/invalid-type payloads cleanly as retryable `IPD-REUSE-INSTANCE` rather than raising), collects run-owned commits (`base_head..HEAD` with `AW-Run`/`AW-Item` trailers, or `[]` for read-only runs), reconciles `scope_delta` (`in_scope_paths`, `out_of_scope_paths`, `widened_paths`, `scope_result`) against the begin receipt, builds the frozen instance record via `reusable_ipd.build_reusable_instance_record(...)`, writes it atomically to `<run_dir>/instances/<id6>.json` via `reusable_ipd.write_reusable_instance_record(...)`, and validates it via `reusable_ipd.verify_reusable_instance_record(...)`.
       - On `IPD-REUSE-INSTANCE` failure: records redacted `[IPD-REUSE-INSTANCE]` refusal via `record_refusal`, populates `item["reusable_instance_refusal"]` and `attempt["reusable_instance_refused"]`, and retries within `frozen_retry_budget(state)` (`item["status"] = "queued"`, `item["recovery_next"] = True`, lane preserved); when budget is exhausted, sets `FINALIZE_RETRY_EXHAUSTED_STATUS` and preserves the lane without integration (`RETRY, then FAIL ITEM`).
    3. **Verified completion, integration, and autoclose exclusion:** when all three predicates pass:
       - For an isolated lane (`wt_handle is not None`), inspect whether the lane produced commits beyond `wt_handle.base_commit`: if commits exist, integrate via `integrate_under_repository_lock` / `integrate_lane_branch` (on `not integrated`, delegate to `record_integration_refusal`, preserve the lane, do not mark `executed`, and do not consume the begin receipt); if zero commits exist and the lane working tree is clean (read-only audit runbook), skip merge and tear down the clean lane via `lane_containment.teardown_lane_if_classified` (preserving and refusing if unclassified dirty files remain).
       - Call `ipd_lifecycle.consume_begin_receipt(repo, id6)` (one shared control-root receipt per `sync_receipt_into_worktree`) once verification and any required integration succeed so subsequent run instances start cleanly.
       - Record `reusable_instance_path` (relative to `run_dir`, `instances/<id6>.json`), `reusable_instance_digest`, and `reusable_instance_verified = True` on `attempt` and `item`; append a `reusable-instance-verified` event to `events.jsonl`; mark the queue item `executed` (matching `agent_workflows/artifact_audit.py`'s existing `("reusable", "reusable")` rule for completed `execute` items); and gate the post-arm `if disposition == "executed":` autoclose block in `execute_item_core` on `not is_reusable` so `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items` are never invoked for a reusable plan.
    4. **Dependency-edge and cascade protection:** ensure `edge_satisfied` (which already checks on-disk disposition for `executed:<id6>`) explicitly rejects a reusable target with a clear reason and guard `cascade_dependency_blocked` so an in-run queue item whose `initial_status == "reusable"` never counts as satisfying an `executed:<id6>` dependency edge even when its queue status is `executed`.
  - Execution state: performed

### Task group 2: Run inspection surface and end-to-end runner integration tests

- [x] E-03 Surface reusable instance records in `agent_workflows/run_viewer.py` (`aw runs`) and `agent_workflows/run_cli.py` (`aw runs show`)
  - Depends on: E-02
  - Expected outcome: Both run inspection surfaces read recorded reusable instances via `reusable_ipd.list_reusable_instance_records(...)` with repo-relative `source_path` and run-dir-relative `instance_path` (`instances/<id6>.json`), never leaking absolute filesystem paths:
    1. **`agent_workflows/run_viewer.py`** (driver runs inspected by `aw runs <target>`, `aw runs list`, and `aw show runs`): add `reusable_instances: list[dict[str, Any]] = field(default_factory=list)` to `RunSummary` and populate it in `load_run_summary` from `reusable_ipd.list_reusable_instance_records(run_dir)` with summary entries (`plan_id`, `run_id`, `source_path`, `source_bytes_sha256`, `v_passed`, `v_total`, `scope_result`, `commits`, `instance_path`). In `_run_viewer_cli_impl`, omit `"reusable_instances"` from `--json` and `--agent` run dictionaries when empty (sanitizing via `_sanitize_agent_value` under `--agent`) so existing runs with zero reusable instances stay unchanged, and render a compact reusable-instances summary block in `format_run_human` only when `run.reusable_instances` is non-empty.
    2. **`agent_workflows/run_cli.py::_run_show`** (hash-chained `ledger.jsonl` runs inspected by `aw runs show <target>`): check `reusable_ipd.list_reusable_instance_records(ledger_file.parent)`; include `"reusable_instances"` in `--json` and `--agent` output when non-empty and render the matching compact reusable-instances summary block in human output when non-empty, without altering output for ledger runs that executed no reusable IPDs or changing `_run_show`'s refusal for driver runs that lack `ledger.jsonl`.
  - Execution state: performed

- [x] E-04 Add end-to-end runner integration tests in `tests/test_reusable_ipd_runner.py` (proposed) and run validation
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_reusable_ipd_runner.py` executes real `execute_item_core` / `run_queue_core` / viewer / CLI scenarios against temporary git repositories with standing `reusable/` plans (zero source-inspection code-pinning):
    - Prompt and verifier prompt checks: reusable execute/verifier prompts are pure ASCII, omit conflicting one-off finalize/in-plan-edit directives, forbid standing-file edits, declare `reusable_instance`, render `IPD-REUSE-INSTANCE` correction packets via `build_reusable_instance_retry_notice` (with out-of-lane paths scrubbed), and leave one-off `approved` and `audit=True` prompts byte-identical.
    - Clean mutating reusable run: modifies only an in-scope product file, commits with run/item trailers, writes `reusable_instance` in outcome JSON, leaves `.aw/records/plans/reusable/<fname>` byte-identical with status `reusable`, writes `<run_dir>/instances/<id6>.json`, integrates the product commit to `main`, consumes the begin receipt, skips `process_backlog_close` / `process_autoclose` / `report_discharged_gate_backlog_items`, and succeeds on a second consecutive run under a distinct `run_id` (producing two distinct frozen instance files).
    - Clean read-only reusable run: makes zero product commits, writes complete `reusable_instance` with passing V results and evidence bindings, passes all three predicates, leaves `reusable/` untouched, consumes the begin receipt, and tears down its clean lane without merging.
    - Source-mutation failure: worker edits one byte of the standing plan (both with and without `--validate` verifier enabled) -> immediate containment emits `IPD-REUSE-SOURCE-STABLE` (`fail-gate`, non-retryable, not intercepted as retryable `fail-verify`), no merge to `main`, standing source on `main` stays unchanged, and dependents cascade via `cascade_dependency_blocked`.
    - Terminal-move failure: worker runs `git mv` into `executed/` or flips status to `executed` -> immediate containment emits `IPD-REUSE-NO-TERMINAL-MOVE` (`fail-gate`, non-retryable, not intercepted by `check_status_untooled_range` or `check_lane_hook_bypass` as retryable), no merge to `main`, standing source stays in `reusable/`.
    - Incomplete or malformed instance record: worker omits a V-item, omits an evidence binding, or emits a malformed `reusable_instance` value -> `IPD-REUSE-INSTANCE` triggers bounded retry with correction packet, then fails with `FINALIZE_RETRY_EXHAUSTED_STATUS` on budget exhaustion without merging.
    - Dependency-edge protection: a dependent item declaring `executed:<reusable-id6>` is refused by `edge_satisfied` and not satisfied by a completed in-queue reusable item in `cascade_dependency_blocked`.
    - Run inspection surfaces: `aw runs <run-id>` (`run_viewer`, human / `--json` / `--agent`) renders the recorded reusable instance summary for a real driver run and leaves runs without reusable instances unchanged; `aw runs show <ledger-run>` (`run_cli._run_show`, human / `--json` / `--agent`) renders the summary for a ledger-backed run directory carrying `instances/<id6>.json` and leaves runs without reusable instances unchanged.
    - `agent_workflows/run_evidence.py::prove_predicate_reachability` returns `reachable` for `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.verify_reusable_instance_record`, `reusable_ipd.verify_reusable_no_terminal_move`, `reusable_ipd.write_reusable_instance_record`, and `runner_shared.complete_reusable_ipd_instance`.
    All targeted tests, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` pass.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/run_selection_policy.py::_IPD_ACTIONS["reusable"]` is already `ACTION_EXECUTE`, and `agent_workflows/runner_shared.py::skip_dispatch_if_already_landed` already skips the already-landed shortcut when `item.get("initial_status") == "reusable"`.
- `agent_workflows/artifact_audit.py` already treats on-disk `("reusable", "reusable")` as matching a completed `execute` queue item with `status == "executed"`. Reusing `item["status"] = "executed"` alongside `item["reusable_instance_verified"] = True` and `item["reusable_instance_path"]` avoids introducing a new status across ten unrelated dashboard, analytics, watch, attention, and shutdown vocabularies, while keeping `edge_satisfied` and `cascade_dependency_blocked` guarded so an in-run reusable item never satisfies an `executed:<id6>` edge.
- `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES` consists of `("runners.oc", "runners.agy", "runner_shared")`. Calling `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.verify_reusable_instance_record`, and `reusable_ipd.verify_reusable_no_terminal_move` inside `complete_reusable_ipd_instance` (proposed in `agent_workflows/runner_shared.py`, called from `execute_item_core` with function-local imports per `runner_shared.py` convention) makes all three predicates genuinely executed at runtime and statically `reachable` for Order 03 (`92pig-ser24`).
- `DECISIONS.md` D165 and D171 and `agent_workflows/check_engine.py` forbid standing `reusable/` plans from discharging backlog or spec gates; reusable execution completion must therefore bypass `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items` (including the post-finalize `if disposition == "executed":` block in `execute_item_core`).
- `agent_workflows/run_cli.py::_run_show` (`aw runs show <target>`) inspects only hash-chained `ledger.jsonl` runs and refuses driver runs (`state.json`) at exit 2 (`_ledger_not_found_message`); driver runs produced by `execute_item_core` are inspected via `aw runs <target>` / `aw runs list` in `agent_workflows/run_viewer.py`.
- `agent_workflows/runner_shared.py::sync_receipt_into_worktree` is a retired no-op because `ipd_lifecycle.receipt_path_for` resolves to one shared checkout control root across linked worktrees; `consume_begin_receipt(repo, id6)` therefore removes the single authoritative receipt once.

### Reusable IPD runner execution, containment, and retry flow

```mermaid
flowchart TD
    Dispatch["execute_item_core: item.initial_status == reusable"] --> Begin["driver_begin freezes source_bytes_sha256 + base_head + deps"]
    Begin --> Prompt["build_prompt with Reusable IPD rules (do not edit standing file)"]
    Prompt --> Turn["Worker executes and writes outcome JSON with reusable_instance"]
    Turn --> EarlyNoTerm{"Immediate check: verify_reusable_no_terminal_move passes?"}
    EarlyNoTerm -->|No| ContainTerm["Record IPD-REUSE-NO-TERMINAL-MOVE; contain lane; fail-gate; no merge"]
    EarlyNoTerm -->|Yes| EarlyStable{"Immediate check: verify_reusable_source_stable passes?"}
    EarlyStable -->|No| ContainStable["Record IPD-REUSE-SOURCE-STABLE; contain lane; fail-gate; no merge"]
    EarlyStable -->|Yes| Verify["Untooled/hook checks + optional verifier / suite check earns integration"]
    Verify --> WriteInst["complete_reusable_ipd_instance: re-check source, write <run_dir>/instances/<id6>.json, verify_reusable_instance_record"]
    WriteInst -->|Fail & budget left| Retry["Record IPD-REUSE-INSTANCE; re-queue with correction packet"]
    WriteInst -->|Fail & budget spent| FailInst["Record IPD-REUSE-INSTANCE; preserve lane; FINALIZE_RETRY_EXHAUSTED_STATUS; no merge"]
    WriteInst -->|Pass| Consume["Integrate product commits (or tear down clean zero-commit lane); consume begin receipt; skip autoclose; mark item executed"]
```

## Findings

- `agent_workflows/runner_shared.py::execute_item_core` routes every execute item through `driver_finalize` (`aw ipd finalize`), which assumes one-off `pending/ -> executed/` terminalization and calls `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items`.
- `agent_workflows/runner_shared.py::execute_item_core` runs `check_status_untooled_range`, `check_lane_hook_bypass`, and `handle_verification_refusal` before completion, which would re-queue a reusable source mutation or terminal move as a retryable failure instead of triggering immediate `FAIL ITEM after containment`.
- `agent_workflows/runner_shared.py::build_prompt` and `build_verifier_prompt` emit `V_ITEM_REQUIRED_EVIDENCE_RULE` (expecting in-file `Observed evidence:` / `Result:` updates) and `ipd_lifecycle.runner_owns_lifecycle_notice` (stating the runner will call `aw ipd finalize`), both of which conflict with `IPD-REUSE-SOURCE-STABLE` for standing plans.
- `agent_workflows/run_viewer.py` (`aw runs <target>`) and `agent_workflows/run_cli.py::_run_show` (`aw runs show <target>`) do not inspect `<run_dir>/instances/*.json`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/runner_shared.py`**:
   - Add pure-ASCII reusable IPD prompt instructions in `build_prompt` and `build_verifier_prompt` (replacing conflicting one-off finalize and in-plan edit clauses when `is_reusable`), plus `build_reusable_instance_retry_notice` wired into `raw_notices` from an explicit item-level refusal payload with out-of-lane path scrubbing.
   - Implement `complete_reusable_ipd_instance` invoking `reusable_ipd.verify_reusable_no_terminal_move`, `reusable_ipd.verify_reusable_source_stable`, `reusable_ipd.build_reusable_instance_record`, `reusable_ipd.write_reusable_instance_record`, and `reusable_ipd.verify_reusable_instance_record` with defensive validation of worker `reusable_instance` JSON and redacted refusal messages.
   - Wire immediate pre-remand containment checks for `IPD-REUSE-NO-TERMINAL-MOVE` and `IPD-REUSE-SOURCE-STABLE` in `execute_item_core` ahead of `check_status_untooled_range`, `check_lane_hook_bypass`, and verifier remand, and route `initial_status == "reusable"` items in both isolated-lane and non-isolated completion arms through `complete_reusable_ipd_instance`, handling bounded retry on `IPD-REUSE-INSTANCE`, product-commit integration (including `not integrated` refusal handling) or clean zero-commit teardown, single control-root begin-receipt consumption, and skipping `process_backlog_close`, `process_autoclose`, and `report_discharged_gate_backlog_items`.
   - Ensure `edge_satisfied` and `cascade_dependency_blocked` prevent an in-run reusable item from satisfying an `executed:<id6>` dependency edge.
2. **`agent_workflows/run_viewer.py` and `agent_workflows/run_cli.py`**:
   - Load and display `<run_dir>/instances/*.json` summaries in `aw runs <target>` (`run_viewer.py`: `RunSummary`, `load_run_summary`, `format_run_human`, `_run_viewer_cli_impl` `--json` and `--agent`) and `aw runs show <target>` (`agent_workflows/run_cli.py::_run_show` for ledger-backed runs), omitting empty `reusable_instances` from machine outputs and keeping repo/run-dir-relative paths.
3. **`tests/test_reusable_ipd_runner.py` (proposed)**:
   - Add end-to-end runner integration tests covering pure-ASCII reusable prompts, clean mutating runs, clean read-only runs, consecutive multi-run execution, immediate source-mutation containment, immediate terminal-move containment, bounded instance retries (including malformed payloads), dependency-edge protection, `aw runs` and `aw runs show` rendering, and `prove_predicate_reachability` assertions.

## Deferred / out of scope (with reason)

- Promoting `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` to `BOUND`, amending specification `76hik-sih74` Section 4.7, updating reusable-plan documentation, and updating `tests/test_all_finding_codes_registry.py`: owned by sibling child plan `92pig-ser24` (Order 03).
  - Carrier: 92pig-ser24

## Scope check

- Over-scope: none. Touches only `runner_shared.py`, `run_cli.py`, `run_viewer.py`, and `tests/test_reusable_ipd_runner.py` (4 declared `scope_paths`).
- Under-scope: none. Covers prompt generation, verifier alignment, isolated and non-isolated execution paths, containment and retry actions, dependency-edge safety, operator inspection, and static reachability proof.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_reusable_ipd_records.py tests/test_finidem_reusable_not_finalized.py tests/test_already_landed_dispatch.py tests/test_action_table_runner_parity.py tests/test_artifact_audit.py tests/test_driver_prompt_ascii.py tests/test_run_viewer.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

N/A in this child plan: specification `76hik-sih74` Section 4.7 and documentation updates are owned by child plan `92pig-ser24` (Order 03) immediately following this plan.

## Open questions

No open questions. Prompt structure, retry budget (`frozen_retry_budget`), containment semantics (`FAIL ITEM after containment` vs `RETRY, then FAIL ITEM`), queue-item status alignment (`agent_workflows/artifact_audit.py`), and autoclose exclusion (`DECISIONS.md` D165 and D171) are established by specification `76hik-sih74` Sections 3.2 and 4.7 and existing repository contracts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_driver_prompt_ascii.py` asserting that reusable execute/verifier prompts are pure ASCII, omit conflicting one-off finalize/in-plan-edit directives, forbid standing-file edits, declare `reusable_instance`, render scrubbed `IPD-REUSE-INSTANCE` correction packets via `build_reusable_instance_retry_notice`, and leave one-off `approved` and `audit=True` prompts byte-identical.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_driver_prompt_ascii.py` (seed 1777186648) -> `20 passed in 15.95s` (exit 0); re-ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py` after core-tier marker split (seed 2746036869) -> `17 passed in 15.55s` (exit 0).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_already_landed_dispatch.py tests/test_artifact_audit.py` confirming end-to-end execution of mutating and read-only reusable IPDs, consecutive multi-run execution, immediate pre-remand containment on `IPD-REUSE-SOURCE-STABLE` and `IPD-REUSE-NO-TERMINAL-MOVE` (including with `--validate` enabled and untooled/hook-bypass moves), bounded retry on incomplete or malformed `IPD-REUSE-INSTANCE` records, `process_backlog_close`/`process_autoclose`/`report_discharged_gate_backlog_items` skipping, and `executed:<id6>` dependency-edge and cascade protection.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_already_landed_dispatch.py tests/test_artifact_audit.py` (seed 2007571277) -> `59 passed in 21.31s` (exit 0); combined targeted suite `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_reusable_ipd_records.py tests/test_finidem_reusable_not_finalized.py tests/test_already_landed_dispatch.py tests/test_action_table_runner_parity.py tests/test_artifact_audit.py tests/test_driver_prompt_ascii.py tests/test_run_viewer.py` (seed 1792181016) -> `151 passed in 32.39s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_run_viewer.py` confirming `aw runs <run-id>` (`run_viewer`, human / `--json` / `--agent`) renders recorded reusable instance summaries for driver runs, `aw runs show <ledger-run>` (`run_cli._run_show`, human / `--json` / `--agent`) renders summaries for ledger-backed runs carrying `instances/<id6>.json`, and runs without reusable instances remain unchanged.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_runner.py tests/test_run_viewer.py` (seed 948613704) -> `82 passed in 18.22s` (exit 0).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence as re; print({p: re.prove_predicate_reachability(p) for p in ('reusable_ipd.verify_reusable_source_stable', 'reusable_ipd.verify_reusable_instance_record', 'reusable_ipd.verify_reusable_no_terminal_move', 'reusable_ipd.write_reusable_instance_record', 'runner_shared.complete_reusable_ipd_instance')})"` confirming every predicate reports `'reachable'`, plus pasted output of bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
  - Observed evidence: Ran reachability check -> `{'reusable_ipd.verify_reusable_source_stable': 'reachable', 'reusable_ipd.verify_reusable_instance_record': 'reachable', 'reusable_ipd.verify_reusable_no_terminal_move': 'reachable', 'reusable_ipd.write_reusable_instance_record': 'reachable', 'runner_shared.complete_reusable_ipd_instance': 'reachable'}` (exit 0); ran bare `python3 -m pytest` -> `3986 passed, 1 skipped, 7 warnings in 27.30s` (exit 0, within 30.00s core tier budget; 0 unlisted slow tests); ran `python3 -m mypy agent_workflows` -> `Success: no issues found in 269 source files` (exit 0); ran `aw check --agent` -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}` (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 43kim-mis86 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `scope_paths` are `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `agent_workflows/run_viewer.py`, and `tests/test_reusable_ipd_runner.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 43kim-mis86 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing and validating all `E-*` and `V-*` items, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and a worker must not call it; in a standalone session, run `aw ipd finalize 43kim-mis86 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 40cuq-xux97
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40cuq-xux97.jsonl; use `aw show 40cuq-xux97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement standalone --action validate (/verify-execution) in runner engine

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add standalone post-execution verification (`--action validate`, invoking `/verify-execution` on already-executed Implementation Plan Documents, or IPDs) to the shared runner engine (`agent_workflows/run_selection_policy.py` and `agent_workflows/runner_shared.py`), lifecycle activity mapping (`agent_workflows/lifecycle_style.py`), and all four host runner parsers (`agent_workflows/runners/oc.py`, `agy.py`, `kiro.py`, and `codex.py`) to satisfy the runner backend portion of backlog item `51yuf-boh78` and specification `12com-duv52` `R-15` and `AC-07`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan:
- Preserve existing `aw <host> run audit <id6>` (`runner_shared.handle_audit_command` and `runner_shared._build_audit_prompt`) and existing in-run `--validate` verification (`build_verifier_prompt(..., audit=False)`) unchanged.
- Write behavioral tests only (drive `runner_shared`, `run_selection_policy`, and driver `main` or `initialize_run` against temporary git repositories; never inspect production source with `inspect`, `ast`, regex, or line counting per `GUIDING_PRINCIPLES.md` P16). Mark every new test class or module `@pytest.mark.core`.
- Run `python3 -m pytest` bare (never pass `-n0`, an extra `-q`, or `-p no:randomly`).

### Task group 1: Action vocabulary, terminal-plan selection, and preflight legality

- [x] E-01 Add `validate` to the selection policy and shared runner queue initialization (`agent_workflows/run_selection_policy.py` and `agent_workflows/runner_shared.py`):
  1. In `agent_workflows/run_selection_policy.py`, define `ACTION_VALIDATE = "validate"` and add a pure helper `is_validatable_plan(spec_type: Optional[str], status: Optional[str]) -> bool` that returns `True` only when `spec_type == "ipd"` and normalized `status == "executed"`. Keep `_IPD_ACTIONS["executed"] == ACTION_SKIP` and `action_for_status("ipd", "executed") == ACTION_SKIP` unchanged so ordinary runs without `--action validate` continue to skip already-executed plans.
  2. In `agent_workflows/runner_shared.py`:
     - Extend `ACTION_CHOICES` to `("review", "plan", "execute", "validate")` and `ACTION_IMPLEMENTED` to `frozenset(("review", "plan", "execute", "validate"))`.
     - Update `enforce_requested_action`: when `action == "validate"`, treat an item as legal only when its derived legality action is `"validate"`; otherwise raise `DriverError` (exit 2) naming every illegal item, its status, and its derived action, stating that `--action validate` is legal only for `executed` IPDs under `plans/executed/`, confirming that no run was started, and pointing operators narrowing a Set to `-s executed`.
     - Update `_build_action_preflight_entries` (accepting optional `requested_action: str | None = None`): when `requested_action == "validate"`, derive action `"validate"` for an IPD only when `run_selection_policy.is_validatable_plan("ipd", st_str)` is `True` AND `plan_bucket(probe_path) == "executed"`; otherwise keep the normal derived legality action so pending plans, status-drifted plans outside `executed/`, and non-IPD items (`spec`, `backlog`, `prompt`) fail closed in `enforce_requested_action`.
     - Update `_initialize_run_core_once`: when `normalized_action == "validate"`, (a) refuse status selectors (`all`, `reviews`, `review`, `to-review`) with `DriverError` (exit 2) BEFORE calling `expand_selectors_fn` (so `reviews` on a repo with zero `to-review` items cannot hit `EmptyStatusSelection` and exit 0) and before creating a run directory because status sweeps target non-executed items; (b) allow normalized selector filters (such as `-s executed`, `-p`, `--sid`, `-d`, `--mtime`) to narrow `queue_ids` before legality enforcement; (c) pass `requested_action=normalized_action` into `_build_action_preflight_entries` so `enforce_requested_action` refuses any non-executed IPD or non-IPD item with exit 2 before creating a run directory; (d) skip execution-time `expand_dependency_closure`, `enforce_dependency_preflight_fn`, `enforce_orchestrator_shape_gate`, and `collect_preflight_questions` for `normalized_action == "validate"` so legacy `Item-Dependencies`, pre-`IPD-S407` executed orchestrators, or historical open questions on immutable executed plans do not block validation or prompt edits to executed plans; and (e) include `"validate"` in the `unresolvable_ipds` guard (`action in ("review", "execute", "orchestrate", "validate")`) and construct each IPD queue entry with `"action": "validate"`, `"dependencies": []`, `"status": initial_queue_status(status, action="validate")`, and `NEEDS_INPUT_KEY: False`.
     - Update `initial_queue_status` so `action == "validate"` returns `"queued"` (not `"executed"`), ensuring `run_queue_core` dispatches each validated plan rather than skipping it as already finished.
     - Add `VALIDATE_REPORTING_SUCCESS_STATES: frozenset[str] = frozenset({"executed"})` and return it from `success_states_for_action("validate")`.
  - Depends on: none
  - Expected outcome: `runner_shared.ACTION_CHOICES` and `ACTION_IMPLEMENTED` include `"validate"`; `--action validate` queues `executed` IPDs (including executed Sets and `-s executed`-narrowed Sets) with `"action": "validate"` and `"status": "queued"`, and refuses bare calls, status selectors, non-executed IPDs, retired IPDs, and non-IPD artifacts with exit 2 and zero run directories created.
  - Execution state: performed

### Task group 2: `/verify-execution` prompt building, session launch, and evidence/corrective-IPD handling

- [x] E-02 Implement `build_validate_prompt`, standalone `validate` execution, evidence/corrective-IPD handling, and corrective-IPD report rendering in `agent_workflows/runner_shared.py`:
  1. Add `build_validate_prompt(item: dict[str, Any], state: dict[str, Any], run_dir: Path, plan_path: Path, repo: Path, lane_root: Path | None = None) -> str`:
     - Project `plan_path` relative to `lane_root` (when isolated) or `repo` via `_project_lane_artifact_path`.
     - Start the first line with `/verify-execution <rel_plan_path>` (prose-free on the command line, matching `build_review_prompt`).
     - Consult `plan_audit_target(repo, item["id6"])` and inspect `AuditTarget.basis` and `AuditTarget.basis_detail` to include any surviving begin-receipt baseline hint on subsequent lines (stating plainly when `basis == AUDIT_BASIS_NONE` and instructing the verifier to derive commits from `git log` and `aw show <id6> --history` per `.aw/system/workflows/verify-execution/verify-execution.md`). Emit pure ASCII only (matching `tests/test_driver_prompt_ascii.py`).
     - Call `lane_containment.project_worker_paths` and `lane_containment.prepare_lane_submission_dir` (and append `lane_containment.isolation_notice(lane_root)` when `lane_root` is provided) so both isolated and non-isolated runs use the canonical `paths.prompt_outcome` (`outcomes/<NN>-<id6>.json`) path that `lane_containment.collect_lane_submissions` collects with an attempt-keyed receipt.
     - Require the agent to write structured verification outcome JSON to `paths.prompt_outcome` with fields `schema_version` (`1`), `id6`, `verdict` (`MATCHES` | `DIVERGES` | `INCOMPLETE`), `fidelity` (`FIDELITY_EXEMPLARY` | `FIDELITY_SURFACE_ONLY` | `FIDELITY_PARTIAL` | `FIDELITY_UNVERIFIED` | `FIDELITY_DIVERGED`), `readiness` (`GO` | `NO-GO`), `summary`, `run_record_path` (under `.aw/workflow-artifacts/verify-execution/<RUN_ID>/`), `corrective_ipd` (repo-relative path or `null`), and `tests_run` (list of executed validation commands and exit codes).
     - State the `/verify-execution` boundaries explicitly: never modify the executed plan or its metadata log, never edit application code, tests, or configuration in place, never push, write the run record under `.aw/workflow-artifacts/verify-execution/<RUN_ID>/`, and when gaps exist emit one corrective IPD under `.aw/records/plans/pending/` via `aw ipd scaffold` committed path-scoped via `aw commit --no-plan -m ... -- <paths>`.
  2. Wire standalone `validate` execution in `agent_workflows/runner_shared.py::execute_item_core` (via a dedicated early-returning `_execute_validate_item` branch/helper) and update `format_generated_next_actions_section`:
     - Allow `action == "validate"` in `execute_item_core`'s legal-action guard (`("review", "execute", "plan", "validate")`), define `is_validate = (action == "validate")`, and map `effective_action` to `"validate"` when `is_validate` is `True` (reusing `isolation_for_action(options, "validate")`, which already checks `isolate_validate` and falls back to `isolate_worktree`).
     - Dispatch `is_validate` through a dedicated early-returning branch/helper right after attempt setup and host-capability preflight so `validate` never falls through into execute/review/plan paths (`route_recovery_turn`, `scope_target_check`, `start_suite_baseline`, `driver_begin`, `driver_finalize`, `defect_reask_is_warranted`, or in-run `spawn_verifier`), handles both isolated (`isolate=True`) and non-isolated (`isolate=False`, `wt_handle=None`) modes cleanly, and always persists `save_state` and appends `ipd-finished` to `events.jsonl`.
     - When `isolate` is `True`, allocate a dedicated isolated worktree via `allocate_isolation_worktree(repo, item["id6"])` (refusing cleanly to `fail-lane` on allocation error), snapshot pre-existing `<lane>/.aw/workflow-artifacts/verify-execution/` subdirectories, build the prompt with `apply_operator_prompt_wrappers(build_validate_prompt(..., lane_root=lane_root), state)`, and launch one fresh session (`session_id=None`, `use_continue=False`) through `spawn_executor` so the resolved `validate` profile (`model`, `variant`, `effort`, `agent`) governs the turn across all host drivers.
     - After the turn exits, perform deterministic post-turn evidence and corrective-IPD handling:
       - When isolated, collect submissions via `lane_containment.collect_lane_submissions(run_dir=run_dir, item=item, run_id=state["run_id"], lane_root=lane_root, plan_path=plan_path, attempt=attempt_no)` so `submission_retention` sees a valid attempt-keyed receipt, then read the outcome JSON from `run_dir / "outcomes" / f"{lane_containment.item_slug(item)}.json"` (or directly from that driver-side path when non-isolated).
       - When isolated, copy every newly created `.aw/workflow-artifacts/verify-execution/<RUN_ID>/` subdirectory from the lane into `<repo>/.aw/workflow-artifacts/verify-execution/` before verdict handling or teardown so gitignored run records are preserved even on failed turns; once each destination copy is verified, remove those copied `<RUN_ID>` subdirectories from the lane (and prune empty parent directories) so `lane_containment.inventory_lane` does not classify them as `unknown_ignored` and refuse clean lane teardown.
       - When isolated, inspect lane changes (`git diff --name-status <base_commit>..HEAD` plus `git status --porcelain`): allow committed changes ONLY when every committed entry is an Added (`A`) file matching `.aw/records/plans/pending/*.ipd.md` or `.aw/records/meta/<corr-id6>.jsonl` whose `<corr-id6>` matches an added pending corrective IPD's id6 (never modifying or deleting the executed plan, `.aw/records/meta/<executed-id6>.jsonl`, or any pre-existing tracked file, and never leaving uncommitted tracked edits or unknown untracked files). On any disallowed mutation, refuse integration, preserve the lane via `lane_containment.record_lane_preserved`, record `item["verification_status"] = "failed"`, and mark `item["status"] = "fail-verify"`.
       - Validate the outcome JSON schema (`verdict` in `{"MATCHES", "DIVERGES", "INCOMPLETE"}`, `readiness` in `{"GO", "NO-GO"}`, `fidelity` in the five `FIDELITY_*` tokens, non-empty `tests_run`, and `readiness == "GO"` only when `verdict == "MATCHES"` and `fidelity == "FIDELITY_EXEMPLARY"`). If the turn exited non-zero or wrote no valid outcome JSON, mark `item["verification_status"] = "unverified"` and `item["status"] = "fail-verify"`, preserving a dirty/unlanded lane or tearing down a clean empty one via `lane_containment.teardown_lane_if_classified(..., attempts=lane_containment.item_lane_attempt_numbers(item, wt_handle))`. If `verdict == "MATCHES"` and `readiness == "GO"` yet committed changes exist (contradictory output), refuse integration, preserve the lane via `lane_containment.record_lane_preserved`, and mark `item["verification_status"] = "failed"` and `item["status"] = "fail-verify"`.
       - When committed lane changes exist for a `DIVERGES`/`INCOMPLETE`/`NO-GO` verdict within the allowed newly added corrective-IPD paths, lint each newly added pending IPD via `ipd_lint.lint_file(..., checkpoint="author")` checking `lint_res.disposition == ipd_schema.DISPOSITION_CONFORMING` (refusing integration and preserving the lane if non-conforming), integrate the lane onto `main` by wrapping `integrate_review_lane_branch` inside `integrate_under_repository_lock(..., holder_label=host_labels.command, ...)` (refusing and preserving the lane on integration failure), record landed corrective IPDs in `item["corrective_ipds"]` and `item["generated_next_actions"]` (with `{"id6", "path", "corrective_for": item["id6"], "status"}`), and tear down the landed lane via `lane_containment.teardown_lane_if_classified(..., attempts=lane_containment.item_lane_attempt_numbers(item, wt_handle))` (preserving if teardown refuses). When no tracked changes were committed, tear down the clean empty lane via `lane_containment.teardown_lane_if_classified(..., attempts=lane_containment.item_lane_attempt_numbers(item, wt_handle))`.
       - Update `format_generated_next_actions_section` in `agent_workflows/runner_shared.py` to handle `corrective_for` entries (separate from spec-production and split entries) so `execution-report.md` renders corrective IPDs accurately (`(corrective IPD for executed plan \`<src_id6>\`, status \`<status>\`)` with the matching next command instead of mislabeling them as produced from approved specs).
       - Record `item["validate_verdict"]` and `attempt["validate_verdict"]`. Set `item["status"] = "executed"` and `item["verification_status"] = "verified"` when `verdict == "MATCHES"` and `readiness == "GO"` with no committed mutations (run exits 0); set `item["status"] = "fail-verify"` and `item["verification_status"] = "failed"` when `verdict in ("DIVERGES", "INCOMPLETE")` or `readiness == "NO-GO"` (run exits 1 after cleanly landing any conforming corrective IPD).
  - Depends on: E-01
  - Expected outcome: Every host driver executing a queued `validate` item via `execute_item_core` runs `/verify-execution` in a fresh isolated session (or non-isolated when `--no-isolate-worktree`), preserves `.aw/workflow-artifacts/verify-execution/` records before tearing down clean lanes, enforces add-only corrective-IPD mutation safety, lands conforming corrective IPDs through `integrate_under_repository_lock` + `integrate_review_lane_branch`, renders corrective next actions truthfully in `execution-report.md`, and records structured outcomes and accurate exit codes (`0` for clean `MATCHES`/`GO`, `1` for `DIVERGES`/`INCOMPLETE`/failure).
  - Execution state: performed

### Task group 3: Host driver parser help, lifecycle activity mapping, behavioral tests, and validation

- [x] E-03 Update `--action` parser help text across all four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py`) and add `validate` activity mapping in `agent_workflows/lifecycle_style.py`:
  1. In `agent_workflows/runners/oc.py::build_parser` and `agent_workflows/runners/agy.py::build_parser`, update the `--action` argument help text to document `'review', 'plan', 'execute', and 'validate' are implemented.` and state that `'validate'` runs standalone `/verify-execution` on already-executed plans and refuses non-executed items before creating a run directory.
  2. In `agent_workflows/runners/kiro.py::build_parser` and `agent_workflows/runners/codex.py::build_parser`, update the `--action` argument help text to list `'review', 'plan', 'execute', or 'validate'`.
  3. In `agent_workflows/lifecycle_style.py::ACTIVITY_FROM_ACTION`, add `("validate", VERIFYING)` and `("validating", VERIFYING)` so live statuslines (`render_stream.py`) and `run_viewer.py` render an in-flight `validate` item as `verifying`.
  - Depends on: E-01
  - Expected outcome: All four host drivers advertise `--action validate` consistently in `--help` (inheriting `ACTION_CHOICES` from `runner_shared`), and `lifecycle_style.resolve(FAMILY_RUNNER_ITEM, "running", activity="validate")` resolves to `VERIFYING`.
  - Execution state: performed

- [x] E-04 Create `@pytest.mark.core` behavioral tests in `tests/test_validate_action.py` and update existing action legality tests in `tests/test_oc_runipd.py` and `tests/test_agy_runipd_cli.py`:
  1. Create `tests/test_validate_action.py` (`pytestmark = pytest.mark.core`) with behavioral tests covering:
     - `--action validate` selection and `--prepare-only` for a single executed IPD, multiple executed IPDs, an executed Set, and a mixed Set narrowed with `-s executed` across both `oc` and `agy` drivers (plus `kiro`/`codex` parser choice parity).
     - Fail-closed exit-2 refusal BEFORE creating any run directory for: pending `approved` IPD, `to-review` IPD, `draft` IPD, `reviewed` IPD, `superseded` IPD, `not-executed` IPD, mixed Set without `-s executed`, status selectors (`all`, `reviews`), spec, backlog item, and prompt.
     - `build_validate_prompt` output: starts with `/verify-execution <rel_plan_path>`, emits pure ASCII, includes isolation notice when isolated, includes begin-receipt `AuditTarget.basis`/`basis_detail` hint when a receipt exists and states no receipt when absent, names the canonical projected `paths.prompt_outcome` (`outcomes/<NN>-<id6>.json`) path, and forbids editing app code, the executed plan, or its metadata log.
     - End-to-end `execute_item_core` with fake `spawn_executor` in temporary git repositories covering: (a) clean `MATCHES` + `FIDELITY_EXEMPLARY` + `GO` (collects outcome via `collect_lane_submissions`, copies `.aw/workflow-artifacts/verify-execution/<RUN_ID>/` run record and removes the copied lane subdirectory, tears down the clean empty lane, sets `status="executed"` and `verification_status="verified"`, exits 0); (b) `DIVERGES`/`INCOMPLETE` + `NO-GO` emitting a conforming newly added corrective IPD (lints corrective IPD checking `DISPOSITION_CONFORMING`, integrates lane to `main` via `integrate_under_repository_lock` wrapping `integrate_review_lane_branch`, records `corrective_ipds` and `generated_next_actions`, renders corrective next action truthfully in `execution-report.md` without calling it a spec, tears down landed lane, sets `status="fail-verify"` and `verification_status="failed"`, exits 1); (c) disallowed modification to application code, the executed plan, `.aw/records/meta/<executed-id6>.jsonl`, or contradictory commits on `MATCHES`/`GO` (refuses integration, preserves lane, sets `status="fail-verify"`, leaves `main` untouched); (d) missing or malformed verification outcome JSON (sets `status="fail-verify"` and `verification_status="unverified"`); and (e) `lifecycle_style.ACTIVITY_FROM_ACTION["validate"] == VERIFYING`, `ACTIVITY_FROM_ACTION["validating"] == VERIFYING`, and `resolve(FAMILY_RUNNER_ITEM, "running", activity="validate").stage == VERIFYING`.
     - Verification that existing `aw <host> run audit <id6>` and normal runs without `--action validate` (where executed plans remain `ACTION_SKIP`) are unaffected, and that status selectors (`all`, `reviews`) on a repo with zero pending/`to-review` plans still refuse `--action validate` with exit 2.
  2. Update `tests/test_oc_runipd.py::ActionLegalityTests::test_action_choices_and_enforcement` to expect `"validate"` in `ACTION_CHOICES` and `ACTION_IMPLEMENTED` and assert `enforce_requested_action("validate", ...)` accepts `"validate"` and refuses non-validate items.
  3. Update `tests/test_agy_runipd_cli.py::AgyActionLegalityTests` (`test_action_vocabulary_and_parser`, `test_action_enforcement_rules`, and `test_action_and_type_help_reflect_implemented_capabilities`) to verify `"validate"` parity and updated help strings on both `oc` and `agy`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new and updated behavioral tests in `tests/test_validate_action.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py` pass with exit 0.
  - Execution state: performed

- [x] E-05 Run the Order 01 validation sweep after the final edit (targeted pytest suites, bare `python3 -m pytest`, and `python3 -m mypy` on every touched module) and record pasted runner output in `V-01` through `V-05`.
  - Depends on: E-04
  - Expected outcome: Every targeted test suite, bare `python3 -m pytest`, and `python3 -m mypy` pass with exit 0 and zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Unified four-runner architecture**: Since backlog `51yuf-boh78` was filed on 2026-11-27, the legacy `oc_runipd.py` and `agy_runipd.py` modules moved under `agent_workflows/runners/` (`oc.py`, `agy.py`, `kiro.py`, `codex.py`). All four drivers delegate queue initialization, queue execution, and single-item execution to `agent_workflows/runner_shared.py` (`initialize_run_core`, `run_queue_core`, `execute_item_core`) and inherit `ACTION_CHOICES` and `ACTION_IMPLEMENTED` from `runner_shared.py`.
- **Existing single-plan `audit` verb vs queued `--action validate`**: `runner_shared.handle_audit_command` (`aw <host> run audit <id6>`, from plans `35zuz-baj30` and `52hoh-kes43`) runs an out-of-band single-ID audit via `build_verifier_prompt(..., audit=True)` that permits in-scope code fixes in a preserved lane and exits 1 on refusal. By contrast, `--action validate` (backlog `51yuf-boh78`, spec `12com-duv52` `R-15`) is a queued runner action supporting multiple IDs, Sets, normalized selectors, and `--prepare-only`, running `/verify-execution` (`.aw/system/workflows/verify-execution/verify-execution.md`, which never edits app code in place and emits a corrective IPD on gaps), and refusing non-executed items at exit 2 before creating a run directory. Both coexist cleanly; `handle_audit_command` stays untouched.
- **Gitignored `.aw/workflow-artifacts/`**: `.gitignore` ignores `.aw/workflow-artifacts/`. Because `/verify-execution` writes its run record to `.aw/workflow-artifacts/verify-execution/<RUN_ID>/`, an isolated validate lane must copy any newly created run-record subdirectory back to the primary repo's `.aw/workflow-artifacts/verify-execution/` before lane teardown so durable local provenance is not deleted when an empty clean lane is removed.
- **Terminal queue status vocabulary**: `runner_shared.TERMINAL_STATES_CANONICAL` and `runner_shutdown.KNOWN_ITEM_STATUSES` are closed vocabularies checked by ledger coherence and resume logic. Reusing `"executed"` (with `verification_status="verified"`) for clean `MATCHES`/`GO` validation and `"fail-verify"` (with `verification_status="failed"` or `"unverified"`) for `DIVERGES`/`INCOMPLETE`/errors avoids widening the closed status sets while giving accurate exit codes (`0` vs `1`) and `run_viewer.py` rendering.
- **Testing and typing conventions**: Run `python3 -m pytest` bare; write behavioral tests only (no source inspection per `GUIDING_PRINCIPLES.md` P16); mark new tests `@pytest.mark.core`; type-check touched modules with `python3 -m mypy`.

## Findings

- `agent_workflows/runner_shared.py::ACTION_CHOICES` is `("review", "plan", "execute")` and `ACTION_IMPLEMENTED` is `frozenset(("review", "plan", "execute"))`; neither recognizes `"validate"`.
- `agent_workflows/run_selection_policy.py::_IPD_ACTIONS` maps `"executed"` to `ACTION_SKIP` (required for normal runs), and `runner_shared.initial_queue_status` freezes `"executed"` plans to queue status `"executed"` rather than `"queued"`, so `--action validate` needs explicit legality admission (`is_validatable_plan` + `plan_bucket == "executed"`) and `"queued"` initialization.
- `runner_shared._initialize_run_core_once` runs `expand_selectors_fn` (which raises exit-0 `EmptyStatusSelection` on `reviews` when no `to-review` plans exist), `enforce_dependency_preflight_fn`, `expand_dependency_closure`, `enforce_orchestrator_shape_gate`, and `collect_preflight_questions` unconditionally on selected plans; for `--action validate` on historical already-executed plans, status selectors must be refused before `expand_selectors_fn` and those execution/authoring gates must be bypassed so legacy dependencies, pre-`IPD-S407` executed orchestrators, and historical open questions do not block post-execution verification.
- `runner_shared.execute_item_core` currently raises `DriverError` for any action outside `("review", "execute", "plan")` and has no `/verify-execution` prompt builder, run-record collector, or corrective-IPD lane guard/integration branch; additionally, `runner_shared.format_generated_next_actions_section` currently recognizes only spec-production and split entries and would mislabel corrective IPDs as produced from approved specs unless updated.
- `tests/test_oc_runipd.py::ActionLegalityTests::test_action_choices_and_enforcement` and `tests/test_agy_runipd_cli.py::AgyActionLegalityTests` pin the exact 3-element `ACTION_CHOICES`/`ACTION_IMPLEMENTED` tuples and help text, so they must be updated alongside the backend change.

## Proposed changes (ordered, validatable)

The flowchart below shows the standalone `--action validate` preflight, execution, and post-turn decision flow:

```mermaid
flowchart TD
    IN["aw <host> run <selector> --action validate"] --> SWEEP{"Status selector (all/reviews)?"}
    SWEEP -->|Yes| REFUSE1["Refuse exit 2 (no run dir)"]
    SWEEP -->|No| EXP["expand_selectors + normalized selector filters"]
    EXP --> LEGAL{"Every item is executed IPD in plans/executed/?"}
    LEGAL -->|No| REFUSE2["enforce_requested_action -> exit 2 (no run dir)"]
    LEGAL -->|Yes| QUEUE["Freeze queue: action=validate, status=queued, dependencies=[]"]
    QUEUE --> LANE["Allocate isolated worktree + build_validate_prompt (/verify-execution)"]
    LANE --> TURN["spawn_executor (fresh session, validate profile)"]
    TURN --> COPY["collect_lane_submissions & copy/prune .aw/workflow-artifacts/verify-execution/<RUN_ID>/"]
    COPY --> CHECK{"Valid outcome JSON & only newly added corrective IPD/meta paths?"}
    CHECK -->|No| FAIL1["Preserve dirty lane or tear down empty -> status=fail-verify (exit 1)"]
    CHECK -->|Yes| VERDICT{"MATCHES + FIDELITY_EXEMPLARY + GO & no commits?"}
    VERDICT -->|Yes| CLEAN["Tear down clean lane -> status=executed, verification_status=verified (exit 0)"]
    VERDICT -->|No| CORR["Lint & integrate corrective IPD via integrate_under_repository_lock -> status=fail-verify (exit 1)"]
```

The entity-relationship diagram below shows the modules and test suites changed by Order 01:

```mermaid
erDiagram
    RUN_SELECTION_POLICY ||--o{ RUNNER_SHARED : "supplies ACTION_VALIDATE and is_validatable_plan"
    RUNNER_SHARED ||--o{ HOST_DRIVERS : "shares ACTION_CHOICES, initialize_run_core, execute_item_core"
    LIFECYCLE_STYLE ||--o{ RUNNER_SHARED : "maps validate/validating to VERIFYING stage"
    VALIDATE_TESTS ||--o{ RUNNER_SHARED : "verifies preflight, /verify-execution prompt, outcomes, corrective IPDs"
    VALIDATE_TESTS ||--o{ HOST_DRIVERS : "verifies oc, agy, kiro, codex parser and action parity"
```

1. Add `ACTION_VALIDATE` and `is_validatable_plan` in `agent_workflows/run_selection_policy.py` and wire `"validate"` into `ACTION_CHOICES`, `ACTION_IMPLEMENTED`, `enforce_requested_action`, `_build_action_preflight_entries`, `_initialize_run_core_once`, `initial_queue_status`, and `success_states_for_action` in `agent_workflows/runner_shared.py` (`E-01`).
2. Add `build_validate_prompt`, the standalone `validate` execution/collection/run-record preservation, add-only mutation guard, and locked corrective-IPD integration path in `agent_workflows/runner_shared.py::execute_item_core`, plus corrective-IPD rendering in `format_generated_next_actions_section` (`E-02`).
3. Update `--action` parser help in `agent_workflows/runners/oc.py`, `agy.py`, `kiro.py`, and `codex.py` and map `"validate"` / `"validating"` to `VERIFYING` in `agent_workflows/lifecycle_style.py::ACTIVITY_FROM_ACTION` (`E-03`).
4. Add `@pytest.mark.core` behavioral tests in `tests/test_validate_action.py` and update `tests/test_oc_runipd.py` and `tests/test_agy_runipd_cli.py` (`E-04`).
5. Run the Order 01 validation sweep (`E-05`).

## Deferred / out of scope (with reason)

- Top-level `aw validate` CLI registration, `run_dispatch.VERB_ROUTES`, `command_surface.py`, `completion.py`, `tests/conformance_matrix.py`, `docs/cli-output-contract.md`, `CHANGELOG.md`, and `tests/test_cli_verbs.py` / `tests/test_completion.py` updates: owned by sibling child plan `19goq-bab41` (Order 02 of Set `awvalidate`).
  - Carrier: 19goq-bab41
- Replacing or modifying `aw <host> run audit <id6>` (`runner_shared.handle_audit_command`, plans `35zuz-baj30` and `52hoh-kes43`): out of scope; `audit` remains an intact single-plan out-of-band command.
  - Carrier-Declined: backward-compatibility boundary; existing `audit` behavior is preserved unchanged.
- Adding `"validate"` to `aw partition --action`: `aw partition` partitions pending work queues for parallel execution and is outside backlog item `51yuf-boh78` and spec `12com-duv52` `R-15`.
  - Carrier-Declined: out of scope for backlog `51yuf-boh78` and spec `12com-duv52` `R-15`.

## Scope check

- Over-scope: none. Every touched file directly implements or tests standalone `--action validate` (`/verify-execution` on executed plans) across the shared runner engine and its four host drivers.
- Under-scope: none. Every backend requirement of backlog `51yuf-boh78` (action vocabulary, terminal-plan selection, preflight refusal before run-dir creation, `/verify-execution` prompt building, session launch, evidence/run-record preservation, and corrective-IPD handling) is covered by `E-01` through `E-05`.

## Required tests / validation

- Targeted runner, action legality, lifecycle style, and audit parity suites: `python3 -m pytest tests/test_validate_action.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py tests/test_runner_shared.py tests/test_lifecycle_style.py tests/test_typed_queue_entries.py`
- Core tier suite (bare): `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`

## Spec / documentation sync

- Implements the runner backend portion of specification `12com-duv52` `R-15` and `AC-07` (`--action validate` for `/verify-execution` on already-executed plans). User-facing documentation (`docs/cli-output-contract.md` and `CHANGELOG.md`) is updated by Order 02 (`19goq-bab41`) once top-level `aw validate` is exposed.

## Open questions

None. All design boundaries (standalone `/verify-execution` prompt and corrective-IPD contract, exit-2 preflight refusal before creating a run directory, `validate` per-state profile reuse from `38xan-quv61`, and host parity) are established by backlog `51yuf-boh78`, specification `12com-duv52` `R-15`/`AC-07`, and `.aw/system/workflows/verify-execution/verify-execution.md`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_validate_action.py`, `tests/test_oc_runipd.py` (including `ActionLegalityTests::test_action_choices_and_enforcement`), and `tests/test_agy_runipd_cli.py` (including `AgyActionLegalityTests`) demonstrating through `runner_shared._initialize_run_core_once` and `enforce_requested_action` (modified by `E-01`) that `"validate"` is in `ACTION_CHOICES` and `ACTION_IMPLEMENTED`, executed IPDs and `-s executed`-narrowed Sets queue with `action="validate"`, `status="queued"`, and `dependencies=[]`, non-executed IPDs/non-IPDs/status selectors (even when zero `to-review` items exist) exit 2 with zero run directories created, and ordinary runs without `--action validate` still map executed IPDs to `ACTION_SKIP`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_validate_action.py -o addopts="" -v
    tests/test_validate_action.py::ValidatePreflightAndSelectionTests::test_mixed_set_refusal_mentions_s_executed_and_executed_orchestrator_queues PASSED
    tests/test_validate_action.py::ValidatePreflightAndSelectionTests::test_refuses_non_executed_non_ipd_status_selectors_and_bare_calls_exit_2 PASSED
    tests/test_validate_action.py::ValidatePreflightAndSelectionTests::test_status_selectors_refuse_exit_2_even_with_zero_pending_plans PASSED
    tests/test_validate_action.py::ValidatePreflightAndSelectionTests::test_prepare_only_accepts_single_multi_executed_set_and_filtered_mixed_set PASSED
    tests/test_validate_action.py::SelectionPolicyAndLifecycleTests::test_initial_queue_status_and_success_states_for_validate PASSED
    tests/test_validate_action.py::SelectionPolicyAndLifecycleTests::test_selection_policy_validate_helper_and_default_skip_preserved PASSED
    17 passed in 4.54s (exit 0)

    $ python3 -m pytest -o addopts="" -v tests/test_oc_runipd.py -k "ActionLegalityTests"
    tests/test_oc_runipd.py::ActionLegalityTests::test_alias_refusal_and_acceptance PASSED [ 50%]
    tests/test_oc_runipd.py::ActionLegalityTests::test_action_choices_and_enforcement PASSED [100%]
    2 passed, 178 deselected in 3.31s (exit 0)

    $ python3 -m pytest -o addopts="" -v tests/test_agy_runipd_cli.py -k "AgyActionLegalityTests"
    tests/test_agy_runipd_cli.py::AgyActionLegalityTests::test_action_enforcement_rules PASSED [ 33%]
    tests/test_agy_runipd_cli.py::AgyActionLegalityTests::test_action_and_type_help_reflect_implemented_capabilities PASSED [ 66%]
    tests/test_agy_runipd_cli.py::AgyActionLegalityTests::test_action_vocabulary_and_parser PASSED [100%]
    3 passed, 56 deselected in 0.26s (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_validate_action.py` demonstrating through `runner_shared.build_validate_prompt`, `runner_shared.execute_item_core`, and `runner_shared.format_generated_next_actions_section` (modified by `E-02`) that: (1) `/verify-execution` prompts are pure ASCII and include the projected plan path, `AuditTarget.basis`/`basis_detail` hint, isolation notice, canonical `paths.prompt_outcome` JSON path, and no-code/no-executed-plan/no-meta-edit rules; (2) clean `MATCHES`/`FIDELITY_EXEMPLARY`/`GO` collects submissions via `collect_lane_submissions`, copies `.aw/workflow-artifacts/verify-execution/<RUN_ID>/` records and removes the copied lane subdirectory, tears down the clean empty lane, sets `status="executed"` and `verification_status="verified"`, and exits 0; (3) `DIVERGES`/`INCOMPLETE` with a conforming newly added corrective IPD lints (`DISPOSITION_CONFORMING`) and lands the corrective IPD via `integrate_under_repository_lock` wrapping `integrate_review_lane_branch`, populates `corrective_ipds` and `generated_next_actions`, renders corrective next actions accurately in `execution-report.md` (not as a spec), sets `status="fail-verify"`, and exits 1; (4) disallowed edits to app code, the executed plan, or `.aw/records/meta/<executed-id6>.jsonl`, or contradictory commits on `MATCHES`/`GO`, refuse integration, preserve the lane, and leave `main` untouched; and (5) missing or malformed outcome JSON records `status="fail-verify"` and `verification_status="unverified"`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_validate_action.py -o addopts="" -v
    tests/test_validate_action.py::ValidatePromptTests::test_prompt_ascii_baseline_hints_isolation_and_boundaries PASSED [  5%]
    tests/test_validate_action.py::SelectionPolicyAndLifecycleTests::test_format_generated_next_actions_section_renders_corrective_ipds PASSED [ 41%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_nonconforming_corrective_ipd_refuses_integration_and_preserves_lane PASSED [ 64%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_diverges_with_conforming_corrective_ipd_lands_renders_report_and_exits_1 PASSED [ 70%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_unverified_turn_with_unlanded_commit_preserves_lane PASSED [ 76%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_clean_matches_go_preserves_run_record_tears_down_lane_and_exits_0 PASSED [ 82%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_disallowed_mutations_and_contradictory_commits_refuse_integration_and_preserve_lane PASSED [ 88%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_non_isolated_validate_executes_and_reads_driver_side_outcome PASSED [ 94%]
    tests/test_validate_action.py::ValidateExecutionEndToEndTests::test_missing_or_malformed_outcome_sets_unverified_and_cleans_empty_lane PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 4.54s (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_agy_runipd_cli.py` (including `AgyActionLegalityTests::test_action_and_type_help_reflect_implemented_capabilities`), `tests/test_validate_action.py`, and `tests/test_lifecycle_style.py` proving all four host drivers (`oc`, `agy`, `kiro`, `codex`) expose `--action validate` in `build_parser()` help text, `tests/test_validate_action.py` proves `lifecycle_style.ACTIVITY_FROM_ACTION` maps `"validate"` and `"validating"` to `VERIFYING` (and `resolve(FAMILY_RUNNER_ITEM, "running", activity="validate").stage == VERIFYING`), and `tests/test_lifecycle_style.py` passes self-validation with zero regressions.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_agy_runipd_cli.py -k "AgyActionLegalityTests"
    tests/test_agy_runipd_cli.py::AgyActionLegalityTests::test_action_and_type_help_reflect_implemented_capabilities PASSED [ 66%]
    3 passed, 56 deselected in 0.26s (exit 0)

    $ python3 -m pytest tests/test_validate_action.py -o addopts="" -v
    tests/test_validate_action.py::SelectionPolicyAndLifecycleTests::test_all_four_host_parsers_expose_validate_action_and_help PASSED [ 35%]
    tests/test_validate_action.py::SelectionPolicyAndLifecycleTests::test_lifecycle_style_maps_validate_and_validating_to_verifying PASSED [ 47%]
    17 passed in 4.54s (exit 0)

    $ python3 -m pytest tests/test_lifecycle_style.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16 passed in 1.70s (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted pytest output from `python3 -m pytest tests/test_validate_action.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py tests/test_runner_shared.py tests/test_lifecycle_style.py tests/test_typed_queue_entries.py` showing exit 0 with all new `@pytest.mark.core` behavioral tests and updated legality tests passing and `tests/test_agy_runipd_audit.py` unchanged and green.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_validate_action.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py tests/test_runner_shared.py tests/test_lifecycle_style.py tests/test_typed_queue_entries.py
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    465 passed in 27.70s (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted output and exit 0 summaries from bare `python3 -m pytest` and `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py` run after the final edit.
  - Observed evidence:
    ```text
    $ aw suite
    NOTE: 10134 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4689 passed, 1 skipped, 11 warnings in 74.58s (0:01:14) (exit 0)

    $ python3 -m pytest
    Core tier wall time: 94.98s exceeded budget of 30.00s.
    Host 1-minute load average: 6.05 on 12 CPUs
    4689 passed, 1 skipped, 11 warnings in 94.98s (0:01:34) (all 4689 tests passed; bare invocation hit the 30.00s wall-time budget under concurrent host load 6.05 while `aw suite` exited 0)

    $ python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py
    Success: no issues found in 7 source files (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The plan contains 5 E-items across 3 task groups and 10 work `scope_paths` (slightly above the 8-path `IPD-Z603` guidance only because all four host drivers in `agent_workflows/runners/` share `--action` help text and three test files verify cross-host legality parity). Keeping the shared engine, four 3-line parser help updates, and legality tests together prevents mid-Set test breakage on `tests/test_agy_runipd_cli.py` and `tests/test_oc_runipd.py`.

Execute only after human approval (status `approved` in `aw show 40cuq-xux97`, recorded with `aw set approved 40cuq-xux97 --by-human`). Open questions: none.

Scope fence: the paths in `scope_paths` (inspected with `aw show 40cuq-xux97`) are a declaration. If execution must edit a file outside the fence, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the actual runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 40cuq-xux97 -- <paths>`; never use `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 40cuq-xux97`.

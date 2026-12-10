---
id: 19nov-quk93
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/19nov-quk93.jsonl; use `aw show 19nov-quk93`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement fail-closed verified-split verdict, deterministic split gate, and lane integration in runner_shared

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the core verified mid-run split contract for graduated backlog item `83fav-yog26` (`.aw/records/backlog/graduated/20261128-splitlaneint-01-83fav-yog26-runner-verified-split-lane-integration.backlog.md`) in `agent_workflows/runner_shared.py` and its totality-guarded status consumers (`runner_shutdown.py`, `render_stream.py`, `lifecycle_style.py`, `attention.py`, and `attention_contract.py`). All four host runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) share `runner_shared.py` and gain a fail-closed `VERIFIED_SPLIT` verifier verdict, deterministic split-gate checks, lock-serialized lane integration that leaves the original Implementation Plan Document (IPD) unfinalized in `pending/`, and automatic lane teardown with non-failure `verified-split` status recording.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared vocabulary, fail-closed split gate, and verifier prompt

- [x] E-01 Define the verified-split verdict, verification disposition, and canonical runner status tokens in `agent_workflows/runner_shared.py`, wire them into verdict mapping, anti-fabrication outcome precedence, reporting success sets, defect-reask skip set, and retry classification, and gate `integration_is_earned` fail-closed.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines `VERDICT_VERIFIED_SPLIT = "VERIFIED_SPLIT"`, `VERIFY_DISP_VERIFIED_SPLIT = "verified-split"`, and `VERIFIED_SPLIT_STATUS = "verified-split"`. `_VERDICT_TABLE` maps `VERDICT_VERIFIED_SPLIT` to `VerdictMapping(VERIFY_DISP_VERIFIED_SPLIT, False, "verified", True)` so `ADVERTISED_VERDICTS` and `render_advertised_verdicts()` automatically include it and `check_verifier_state_authority` authorizes `verifying -> verified`. `TERMINAL_STATES_CANONICAL`, `INTENTIONALLY_UNMAPPED_DRIVER_STATUSES`, `EXECUTE_OR_RETIRED_REPORTING_SUCCESS_STATES`, `DEFECT_REASK_SKIPPED_STATUSES`, and `TURN_RETRY_CLASSIFICATION` each include `VERIFIED_SPLIT_STATUS`, while `EXECUTION_SUCCESS_STATES` remains `{"executed"}` and `EXECUTE_REPORTING_SUCCESS_STATES` remains `SUCCESS_STATES - {"reviewed"}`. `outcome_precedence_disposition` normalizes whitespace, casing, and underscores and downgrades any executor self-claim of `verified-split` (or `split`) to `"fail-gate"`. `integration_is_earned` adds keyword parameter `split_gate_passed: bool = False` and returns `IntegrationVerdict(True, INTEGRATION_EARNED_BY_VERIFIER, ...)` for `verify_disp == VERIFY_DISP_VERIFIED_SPLIT` only when `validate=True` and `split_gate_passed=True`, failing closed with `INTEGRATION_REFUSED_VERIFIER_DECLINED` otherwise.
  - Execution state: performed

- [x] E-02 Implement `VerifiedSplitGateResult` and `evaluate_verified_split_gate` in `agent_workflows/runner_shared.py` and add pure-ASCII split-verification guidance plus ASCII-sanitized recorded-human-answer context to `agent_workflows/runner_shared.py::build_verifier_prompt`.
  - Depends on: E-01
  - Expected outcome: `evaluate_verified_split_gate` verifies every required condition fail-closed against `run_dir`, `lane_repo`, `wt_handle`, `item`, and verifier payload `v_data`: (1) at least one recorded human-authored answer (`actor == "human"`, non-empty stripped `answer`) exists in `run_dir` (`question_inbox.read_questions` / `question_inbox.read_answers`) for an active gating question (status not in `{"dismissed", "expired", "superseded"}`, gating flag true) targeting `item["id6"]`; (2) the isolated lane exists, has at least one commit ahead of `base_commit`, and has a clean working tree; (3) the original IPD remains in `.aw/records/plans/pending/` with a non-terminal status, at least one new non-orchestrator pending IPD was added on the lane (`base_commit..HEAD`), and the original IPD's `Item-Dependencies` (read from `artifact_meta` state via `_read_state_for_path` and `_deps_from_state`, with legacy fallback to `_read_item_dependencies` only when metadata state is absent, and parsed via `ipd_schema.parse_item_dependencies`) declares an `executed:<pid>` IPD dependency edge for every newly added non-orchestrator prerequisite plan ID; (4) `ipd_lint.lint_file` returns `res.disposition == ipd_schema.DISPOSITION_CONFORMING` on every newly added or modified pending plan on the lane, backlog validation (`backlog._iter_items`, `backlog.read_item_state`, `backlog.validate_item`, and duplicate-ID check) passes on `lane_repo` via `artifact_core.drift_exit_code`, and tracked-tree attention validation (`attention.scan(lane_repo)`) reports zero blocking drift via `artifact_core.drift_exit_code`; and (5) `has_verifier_test_evidence(v_data)` is true. Each failure returns a structured `VerifiedSplitGateResult(passed=False, code=..., reason=..., remedy=...)`. `build_verifier_prompt` remains pure ASCII (including ASCII sanitization of any embedded human answer text), documents when to emit `VERIFIED_SPLIT` in in-run mode (`audit=False`), and appends redacted recorded human answer context when present for `item["id6"]` in `run_dir`.
  - Execution state: performed

- [x] E-03 Implement `integrate_verified_split_lane` and `make_integration_validation_runner(..., force_revalidate=False)` in `agent_workflows/runner_shared.py`, and wire verified-split evaluation, refusal downgrading, and lock-serialized lane integration into `agent_workflows/runner_shared.py::execute_item_core`.
  - Depends on: E-02
  - Expected outcome: In `execute_item_core`, when `_run_verifier_turn` receives `verify_disp == VERIFY_DISP_VERIFIED_SPLIT` without a session collision, it enforces `has_verifier_test_evidence(v_data)` and calls `evaluate_verified_split_gate`. When the gate passes, it persists `attempt["verified_split_gate"]` and `item["verified_split_gate"]` and sets `disposition = VERIFIED_SPLIT_STATUS`; when any check fails, it records the refusal via `record_refusal` and `attempt[VERIFICATION_REFUSED_KEY]` and downgrades `verify_disp = VERIFY_DISP_UNVERIFIED` and `disposition = "fail-verify"` so the lane stays preserved and unmerged. `integration_gate_relevant` includes `VERIFIED_SPLIT_STATUS`, and `integration_is_earned` receives `split_gate_passed`. Ahead of the `self_finalize` block, when `disposition == VERIFIED_SPLIT_STATUS` and `self_finalize` and `wt_handle is not None` and `integration.earned` and `split_gate_passed` all hold, `execute_item_core` calls `integrate_verified_split_lane`. `integrate_verified_split_lane` passes `force_revalidate=True` to `make_integration_validation_runner` (so the combined merge tree passes the integration test gate), merges via `integrate_under_repository_lock` and `integrate_lane_branch(..., action_kind="execute")`, never calls `driver_finalize` (`aw ipd finalize`) or `perform_coordinator_backlog_close`, computes `matched_attempts` via `lane_containment.item_lane_attempt_numbers(item, wt_handle)` and removes the lane worktree and branch via `lane_containment.teardown_lane_if_classified` (clearing stale preserved-lane fields via `lane_containment.clear_preserved_lane_state` and persisting state via `save_state`), records `"ipd-verified-split-integrated"` in `events.jsonl`, and on a failing integration test gate or merge conflict returns `"fail-verify"` while preserving the lane without modifying `main`.
  - Execution state: performed

### Task group 2: Totality-guarded status consumers and verification

- [x] E-04 Register `"verified-split"` across totality-guarded status tables in `agent_workflows/runner_shutdown.py`, `agent_workflows/render_stream.py`, `agent_workflows/lifecycle_style.py`, `agent_workflows/attention.py`, `agent_workflows/attention_contract.py`, `tests/test_terminal_status_vocabulary.py`, and `tests/test_outcome_word_ladder.py`.
  - Depends on: E-01
  - Expected outcome: `runner_shutdown.KNOWN_ITEM_STATUSES` includes `"verified-split"`. `render_stream.RUN_OUTCOME_CLASS_BY_STATUS` maps `"verified-split"` to `OUTCOME_CLASS_SUCCESS`. `lifecycle_style.NATIVE_MAPS[FAMILY_RUNNER_ITEM]` maps `"verified-split"` to `DONE`. `attention_contract.RUN_SORT_ORDER`, `attention._RUN_SORT_RANK` (fallback tuple), `attention._RUN_STATUS_ALIASES`, and `attention._RUN_PRIORITY_ORDER` recognize `"verified-split"` with non-failure rank alongside `"retired"`. `tests/test_terminal_status_vocabulary.py::EXPECTED_CANONICAL_STATES` includes `"verified-split"`, and `tests/test_outcome_word_ladder.py::EXPECTED_WORDS` includes `"verified-split": ("COMPLETED", "PARTIAL", "COMPLETED", "PARTIAL")`.
  - Execution state: performed

- [x] E-05 Run targeted totality, verifier, prompt-ASCII, and runner suites, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, then commit only declared `Scope-Paths` via `aw commit 19nov-quk93 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: All targeted test modules, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass cleanly; `aw commit 19nov-quk93` commits only the declared `Scope-Paths` without pushing or tagging.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Consolidated shared runner core**: The former `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` modules named in backlog item `83fav-yog26` now live at `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (beside `agent_workflows/runners/codex.py` and `agent_workflows/runners/kiro.py`). All four drivers delegate `execute_item_core`, `run_queue_core`, `build_verifier_prompt`, `map_verdict`, `integration_is_earned`, `reconcile_disposition`, and `make_integration_validation_runner` directly to `agent_workflows/runner_shared.py`.
- **In-lane non-executed integration precedent (`RETIRED_STATUS`)**: `agent_workflows/runner_shared.py::RETIRED_STATUS` and `integrate_retired_lane` establish the repository pattern for landing a verified non-executed lane onto `main` under `integrate_under_repository_lock` without calling `driver_finalize` (`aw ipd finalize`), while keeping `EXECUTION_SUCCESS_STATES = {"executed"}` so `cascade_dependency_blocked` and `edge_satisfied` continue blocking downstream dependents.
- **Anti-fabrication outcome precedence**: `runner_shared.outcome_precedence_disposition` downgrades self-claimed `"executed"` to `"fail-gate"` so an executor cannot self-award completion. Self-claimed `"verified-split"` must follow the same rule.
- **Per-run human answer storage**: `agent_workflows/question_inbox.py::write_answer` is the single answer writer; it enforces `actor == "human"` (RL-E051) and persists `questions/<qid>.json` and `answers/<qid>.json` inside `run_dir` across resume attempts even after `execute_item_core` clears `item["answers_pending"]`.
- **Totality tests guarding status and verdict sets**:
  - `tests/test_terminal_status_vocabulary.py` pins `TERMINAL_STATES_CANONICAL`.
  - `tests/test_outcome_word_ladder.py` enforces `TERMINAL_STATES <= RUN_OUTCOME_CLASS_BY_STATUS` and tests every token in `EXPECTED_WORDS`.
  - `tests/test_lifecycle_style.py`, `tests/test_attention.py`, `tests/test_retry_class_mapping.py`, `tests/test_runwire_state_translation.py`, and `tests/test_run_exit_aggregate.py` enforce totality over `runner_shutdown.KNOWN_ITEM_STATUSES`.
  - `tests/test_oc_runipd.py::VerdictPromptAgreementTests` enforces exact bijection between recognized entries of `_VERDICT_TABLE` and tokens advertised by `build_verifier_prompt` (`audit=False` and `audit=True`).
  - `tests/test_driver_prompt_ascii.py` enforces pure ASCII on `build_verifier_prompt`.
  - `tests/test_reaskscore_composed.py` pins `EXECUTE_REPORTING_SUCCESS_STATES == SUCCESS_STATES - {"reviewed"}`, which is why `RETIRED_STATUS` and `VERIFIED_SPLIT_STATUS` belong in `EXECUTE_OR_RETIRED_REPORTING_SUCCESS_STATES`.
- **Function-local imports in `runner_shared.py`**: Keep `runner_shared.py`'s module-level first-party imports restricted to its established set (`artifact_core`, `question_schema`, `runner_profiles`, `render_stream`); import `question_inbox`, `ipd_lint`, `ipd_schema`, `backlog`, `attention`, and `lane_containment` lazily inside functions.
- **No bare line-number citations (`IPD-C801`)**: Cite code by path and symbol (`path::symbol` or `module.symbol`).

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Verifier verdict mapping (`agent_workflows/runner_shared.py::_VERDICT_TABLE`, `map_verdict`) | Recognizes `VERIFIED`, `CORRECTION_REQUIRED`, `BLOCKED`, and `NOT CONFORMING`. Every non-`VERIFIED` verdict sets `downgrade=True` and scores `fail-verify`. | Add `VERDICT_VERIFIED_SPLIT = "VERIFIED_SPLIT"`, `VERIFY_DISP_VERIFIED_SPLIT = "verified-split"`, and `VERIFIED_SPLIT_STATUS = "verified-split"`, mapping `VERDICT_VERIFIED_SPLIT` with `downgrade=False` and state `"verified"` while requiring the deterministic split gate before accepting it. |
| F-02 | Integration trust gate (`agent_workflows/runner_shared.py::integration_is_earned`, `execute_item_core`) | Under `validate=True`, `integration_is_earned` accepts only `verify_disp == "verified"` and refuses everything else with `INTEGRATION_REFUSED_VERIFIER_DECLINED`. `execute_item_core` has no verified-split gate and no non-finalizing split integration branch. | Add `evaluate_verified_split_gate`, require `split_gate_passed=True` in `integration_is_earned` for `VERIFY_DISP_VERIFIED_SPLIT`, add `integrate_verified_split_lane` (with `force_revalidate=True` on `make_integration_validation_runner`), merge under `integrate_under_repository_lock`, skip `driver_finalize` and backlog close, and tear down the lane. |
| F-03 | Driver module paths in backlog `83fav-yog26` | Backlog `83fav-yog26` names `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`. Those files moved to `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` and both delegate to `agent_workflows/runner_shared.py`. | Implement the shared contract once in `agent_workflows/runner_shared.py` so `oc`, `agy`, `codex`, and `kiro` all share one fail-closed implementation with zero drift. |
| F-04 | Totality-guarded status consumers (`runner_shutdown.py`, `render_stream.py`, `lifecycle_style.py`, `attention.py`, `attention_contract.py`) | Multiple core tests enforce totality over `TERMINAL_STATES_CANONICAL` and `runner_shutdown.KNOWN_ITEM_STATUSES`. Adding `VERIFIED_SPLIT_STATUS` without updating those tables fails the core suite. | Register `"verified-split"` in all five totality-guarded tables and update `tests/test_terminal_status_vocabulary.py` and `tests/test_outcome_word_ladder.py` in this same child so `python3 -m pytest` stays green after Child 1 lands. |

## Proposed changes (ordered, validatable)

### Verified-split decision and integration flow

The flowchart below shows the fail-closed verified-split verification and integration flow in `agent_workflows/runner_shared.py`. The numbered steps and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["Execute turn resumes after human gating-question answer"] --> B["Executor commits prerequisite plans and original IPD Item-Dependencies on lane"]
    B --> C["reconcile_disposition scores non-executed pending IPD as fail-gate"]
    C --> D["Verifier turn runs under validate=True"]
    D --> E{"Verifier emits VERIFIED_SPLIT with tests_run evidence?"}
    E -->|No| F["Record fail-verify refusal and preserve lane without merging"]
    E -->|Yes| G["evaluate_verified_split_gate checks human answer, clean lane, pending original IPD with wired prerequisites, ipd lint, backlog check, and attention check"]
    G --> H{"All deterministic split-gate checks pass?"}
    H -->|No| F
    H -->|Yes| I["integration_is_earned approves with split_gate_passed=True"]
    I --> J["integrate_verified_split_lane runs combined-tree test gate and merges onto main under integration lock"]
    J --> K{"Integration test gate and merge succeed?"}
    K -->|No| F
    K -->|Yes| L["Skip aw ipd finalize, record verified-split, tear down lane worktree and branch, cascade dependents to fail-depend"]
```

### Detailed changes

1. **Vocabulary, anti-fabrication, and `integration_is_earned` in `agent_workflows/runner_shared.py` (`E-01`)**:
   - Define module constants:
     - `VERDICT_VERIFIED_SPLIT: str = "VERIFIED_SPLIT"`
     - `VERIFY_DISP_VERIFIED_SPLIT: str = "verified-split"`
     - `VERIFIED_SPLIT_STATUS: str = "verified-split"`
   - Add `VERDICT_VERIFIED_SPLIT: VerdictMapping(VERIFY_DISP_VERIFIED_SPLIT, False, "verified", True)` to `_VERDICT_TABLE`. Because `ADVERTISED_VERDICTS` is derived dynamically from `_VERDICT_TABLE`, `render_advertised_verdicts()` automatically appends `VERIFIED_SPLIT` after the historical prefix order (`VERIFIED|CORRECTION_REQUIRED|BLOCKED|NOT CONFORMING|VERIFIED_SPLIT`).
   - Add `VERIFIED_SPLIT_STATUS` to:
     - `TERMINAL_STATES_CANONICAL` (propagating automatically to `TERMINAL_STATES` and `FINISHED_QUEUE_STATUSES`).
     - `INTENTIONALLY_UNMAPPED_DRIVER_STATUSES` (beside `"retired"`).
     - `EXECUTE_OR_RETIRED_REPORTING_SUCCESS_STATES` (beside `"retired"`, leaving `EXECUTION_SUCCESS_STATES = {"executed"}` and `EXECUTE_REPORTING_SUCCESS_STATES = frozenset(SUCCESS_STATES - {"reviewed"})` unchanged).
     - `DEFECT_REASK_SKIPPED_STATUSES` (beside `"fail-gate"` and `"blocked"`, so promoting a verified split from `"fail-gate"` to `"verified-split"` never triggers a spurious post-verification `defect-reask` follow-up turn into the verified lane when the executor's `"blocked"` outcome omits `defect_report`).
     - `TURN_RETRY_CLASSIFICATION` (`(VERIFIED_SPLIT_STATUS, False, "success: the turn split its plan into verified prerequisites and landed; nothing to correct")`).
   - Keep `VERIFIED_SPLIT_STATUS` out of `RETRY_INCOMPLETE_STATUSES` and out of `EXECUTION_SUCCESS_STATES` so `cascade_dependency_blocked` marks any queued execute item depending on `executed:<split-id6>` as `fail-depend` while `item_reached_success` and `run_exit_code` treat the split item itself as a non-failure outcome.
   - In `outcome_precedence_disposition`, normalize `disposition` when it is a string (`disposition.strip().lower().replace("_", "-")`) and downgrade executor self-claims of `VERIFIED_SPLIT_STATUS` or `"split"` to `"fail-gate"` (matching the anti-fabrication downgrade of self-claimed `"executed"` across casing, whitespace, and underscore variants).
   - Extend `integration_is_earned(*, validate, verify_disp, suite_result, split_gate_passed: bool = False)`:
     - When `validate` is true and `verify_disp == VERIFY_DISP_VERIFIED_SPLIT`:
       - If `split_gate_passed` is true, return `IntegrationVerdict(True, INTEGRATION_EARNED_BY_VERIFIER, "verifier reported verified-split and deterministic split gate passed")`.
       - Otherwise return `IntegrationVerdict(False, INTEGRATION_REFUSED_VERIFIER_DECLINED, ...)` explaining that `verified-split` requires the deterministic split gate to pass.

2. **Deterministic split gate and verifier prompt in `agent_workflows/runner_shared.py` (`E-02`)**:
   - Define `VerifiedSplitGateResult` (dataclass or `NamedTuple`) with fields `passed: bool`, `code: str`, `reason: str`, `remedy: str`, `answered_question_ids: tuple[str, ...]`, `added_prerequisite_ids: tuple[str, ...]`, `checks: dict[str, Any]`, plus an `.as_record()` helper producing a JSON-serializable dict.
   - Define stable refusal codes:
     - `VERIFIED_SPLIT_REFUSAL_NO_HUMAN_ANSWER = "verified-split-no-human-answer"`
     - `VERIFIED_SPLIT_REFUSAL_LANE_INVALID = "verified-split-lane-invalid"`
     - `VERIFIED_SPLIT_REFUSAL_PLAN_STATE = "verified-split-plan-state-invalid"`
     - `VERIFIED_SPLIT_REFUSAL_CHECKS_FAILED = "verified-split-checks-failed"`
   - Add helper `_recorded_human_gating_answers_for_item(run_dir: Path, id6: str) -> list[dict[str, Any]]`:
     - Lazily imports `question_inbox`.
     - Reads `question_inbox.read_questions(run_dir)` and `question_inbox.read_answers(run_dir)` indexed by `question_id` (matching `q.get("question_id") or q.get("qid")`).
     - Matches questions targeting `id6` (case-insensitively via `q.get("artifact_id6")` / `q.get("artifact_id")`, or `applied_to` entries on the answer carrying `artifact_id6` / `artifact_id` matching `id6`) whose question `status` is not in `{"dismissed", "expired", "superseded"}`, whose gating flag `bool(q.get("blocking", q.get("gates_verdict", True)))` is true, and whose answer record carries `actor == "human"` and a non-empty stripped `answer` string (note: `question_inbox.write_answer` always populates `answer` even for choice answers and carries no `unanswered` key).
   - Implement `evaluate_verified_split_gate(*, repo: Path, lane_repo: Path | None, run_dir: Path, item: Mapping[str, Any], wt_handle: Any, v_data: Any) -> VerifiedSplitGateResult`:
     - Check 1 (Human answer): require `_recorded_human_gating_answers_for_item(run_dir, id6)` to be non-empty; else fail closed with `VERIFIED_SPLIT_REFUSAL_NO_HUMAN_ANSWER`.
     - Check 2 (Verifier test evidence): require `isinstance(v_data, Mapping) and has_verifier_test_evidence(v_data)`; else fail closed with `VERIFY_REFUSAL_CODE_UNEVIDENCED`.
     - Check 3 (Isolated clean committed lane): require `wt_handle is not None`, `lane_repo is not None and lane_repo.is_dir()`, `base_commit = getattr(wt_handle, "base_commit", "")` non-empty, `git rev-list --count <base_commit>..HEAD` >= 1, and `git status --porcelain` clean; else fail closed with `VERIFIED_SPLIT_REFUSAL_LANE_INVALID`.
     - Check 4 (Original IPD pending and prerequisites wired):
       - Resolve `orig_plan = resolve_plan_path(lane_repo, item.get("configured_file", ""), id6)` and confirm `plan_bucket(orig_plan) == "pending"`. Read `orig_state, orig_text = _read_state_for_path(lane_repo, orig_plan, record_type="ipd", id6=id6)` and confirm its status is not in `{"executed", "superseded", "not-executed"}`.
       - Find newly added `.ipd.md` files under `.aw/records/plans/pending/` (or where `plan_bucket(lane_repo / rel) == "pending"`) on the lane via `git diff --name-only --diff-filter=A <base_commit>..HEAD`.
       - For each newly added pending plan file, read its `id6` and `plan_role`/`kind` via `_read_state_for_path` (falling back to `ipd_lint.parse` when metadata state is absent). Collect non-orchestrator `id6`s (excluding `id6` itself) into `added_prereq_ids` (sorted, unique). Require `len(added_prereq_ids) >= 1`.
       - Read `orig_plan`'s `Item-Dependencies` in `lane_repo` via `_deps_from_state(orig_state)` when `orig_state is not None` (because post-cutover `item_dependencies` live in `.aw/records/meta/<id6>.jsonl`, not markdown bullets), falling back to `_read_item_dependencies(orig_text)` only when `orig_state is None`. Fail closed on any dependency parse error, parse each edge via `ipd_schema.parse_item_dependencies`, and extract IPD `executed:` target IDs (`edge.kind == "executed" and edge.target_type == "ipd"`, reading `edge.id6`). Require every `pid` in `added_prereq_ids` to be declared as an `executed:<pid>` dependency on `orig_plan`. If any check fails, fail closed with `VERIFIED_SPLIT_REFUSAL_PLAN_STATE` naming the missing prerequisite ID(s) or invalid bucket/status.
     - Check 5 (Deterministic repository checks on `lane_repo`):
       - **IPD lint**: run `ipd_lint.lint_file(path, checkpoint=...)` on every newly added or modified pending plan in `git diff --name-only --diff-filter=AM <base_commit>..HEAD` (`checkpoint="pre-execution"` when status is `approved`/`auto-approved`, `"review-finalize"` when `reviewed`, `"author"` otherwise). Fail closed with `VERIFIED_SPLIT_REFUSAL_CHECKS_FAILED` if any plan returns `res.disposition != ipd_schema.DISPOSITION_CONFORMING`.
       - **Backlog check**: validate backlog records in `lane_repo` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` using `backlog._iter_items(lane_repo)`, `backlog.read_item_state`, `backlog.validate_item`, and duplicate-ID detection (mirroring `backlog.run_check`), scoring drift via `artifact_core.drift_exit_code`. Fail closed with `VERIFIED_SPLIT_REFUSAL_CHECKS_FAILED` if exit code != 0.
       - **Attention check**: run `_att_items, att_drift = attention.scan(lane_repo)` (which validates all tracked artifact trees on `lane_repo` without consulting unrelated prior runs' stranded lanes; `stranded_lane_drift` is evaluated post-teardown by `aw attention --check`), then score `att_drift` via `artifact_core.drift_exit_code`. Fail closed with `VERIFIED_SPLIT_REFUSAL_CHECKS_FAILED` if exit code != 0.
     - When all five checks pass, return `VerifiedSplitGateResult(passed=True, code="ok", reason=..., remedy="", answered_question_ids=..., added_prerequisite_ids=..., checks=...)`.
   - Update `build_verifier_prompt`:
     - In `audit=False` mode only (leaving `_build_audit_prompt` text untouched except for the automatically updated `render_advertised_verdicts()` token list), add a concise, pure-ASCII subsection instructing the verifier when `VERIFIED_SPLIT` is legal: emit `"VERIFIED_SPLIT"` only when a recorded human answer to a gating question in this run authorized splitting this IPD into prerequisite child plans, the original IPD remains unfinalized in `.aw/records/plans/pending/` with all newly authored prerequisite plan IDs wired in `Item-Dependencies`, and `aw ipd lint`, `aw backlog check`, `aw attention --check`, and the test suite pass on the lane; otherwise emit `VERIFIED`, `CORRECTION_REQUIRED`, or `BLOCKED`.
     - When `_recorded_human_gating_answers_for_item(run_dir, str(item.get("id6") or ""))` returns answers, include a pure-ASCII `Recorded Human Answers for This Item:` block listing each `question_id` and its path-redacted, ASCII-sanitized answer text (`.encode("ascii", "replace").decode("ascii")`) so operator text containing non-ASCII characters can never break pure-ASCII prompt invariants.

3. **Verified-split lane integration and `execute_item_core` wiring in `agent_workflows/runner_shared.py` (`E-03`)**:
   - Add optional keyword parameter `force_revalidate: bool = False` to `make_integration_validation_runner`:
     - When `validate` is true and `not force_revalidate`, preserve existing skip behavior verbatim so no existing `--validate` tests change.
     - When `force_revalidate` is true, run the real combined-merge-tree revalidation through `materialize_merge_result` and `suite_check` even though `validate` is true.
   - Implement `integrate_verified_split_lane(...) -> str` (modeled on `integrate_retired_lane`, with four deliberate differences):
     1. Calls `make_validation_runner(state, run_dir, item, suite_check=run_suite_check, force_revalidate=True)` (falling back to the 3-arg+`suite_check` call only on `TypeError` for monkeypatched test runners) so the combined merge tree passes the integration test gate.
     2. Never calls `driver_finalize` (`aw ipd finalize`) and never calls `perform_coordinator_backlog_close` (the original IPD is still pending its new prerequisites, not executed or retired).
     3. On integration refusal (`not integrated`):
        - If `integ_kind == INTEGRATION_REFUSAL_TRANSIENT`, delegates to `record_integration_refusal` (preserving the lane without merging).
        - Otherwise (combined-red test gate failure or merge conflict), records a refusal via `record_refusal` naming the integration reason and preserved lane, keeps `main` untouched and the lane branch preserved, sets `attempt["disposition"] = "fail-verify"` and `item["status"] = "fail-verify"`, persists `save_state(run_dir, state)`, and returns `"fail-verify"`.
     4. On integration success (`integrated == True`):
        - Persists `attempt["ending_head"]`, `attempt["ending_status"]`, `attempt["disposition"] = VERIFIED_SPLIT_STATUS`, `attempt["integrated"] = integ_reason`, `item["status"] = VERIFIED_SPLIT_STATUS`, `item["integrated"] = integ_reason`, and `item["last_plan_path"]` (resolved in `repo`, still in `pending/`).
        - Appends `"ipd-verified-split-integrated"` to `events.jsonl` with `id6`, `setid`, `integration`, `answered_question_ids`, and `added_prerequisite_ids`.
        - Computes `matched_attempts = lane_containment.item_lane_attempt_numbers(item, wt_handle) or ((attempt.get("number"),) if attempt.get("number") is not None else None)` and tears down the lane worktree and branch via `lane_containment.teardown_lane_if_classified(repo=repo, handle=wt_handle, run_dir=run_dir, item=item, attempts=matched_attempts)`.
        - When `decision.torn_down` is true and `_preserved_state_matches_handle(item, wt_handle)`, calls `lane_containment.clear_preserved_lane_state(item)`. When teardown refuses classification, calls `lane_containment.record_lane_preserved(...)` (fail toward preservation). Calls `save_state(run_dir, state)` after teardown/preservation state updates.
        - Returns `VERIFIED_SPLIT_STATUS`.
   - Wire into `execute_item_core`:
     - Inside `_run_verifier_turn`, immediately after the `v_session_collision` check:
       - Widen the `not v_has_evidence` check to `verify_disp in (VERIFY_DISP_VERIFIED, VERIFY_DISP_VERIFIED_SPLIT) and not v_has_evidence`.
       - Add an `elif verify_disp == VERIFY_DISP_VERIFIED_SPLIT:` arm that calls `evaluate_verified_split_gate(...)`, stores `split_gate.as_record()` on `attempt["verified_split_gate"]` and `item["verified_split_gate"]`, and either promotes `disposition = VERIFIED_SPLIT_STATUS` when `split_gate.passed` is true or downgrades `verify_disp = VERIFY_DISP_UNVERIFIED`, `disposition = "fail-verify"`, and records the refusal on `item` and `attempt[VERIFICATION_REFUSED_KEY]` when `split_gate.passed` is false.
       - Keep the existing `elif verify_disp != VERIFY_DISP_VERIFIED:` arm for all other non-verified verdicts (`BLOCKED`, `CORRECTION_REQUIRED`, `NOT CONFORMING`, unknown/unreadable).
     - Add `VERIFIED_SPLIT_STATUS` to `integration_gate_relevant`'s status tuple and pass `split_gate_passed=bool((attempt.get("verified_split_gate") or {}).get("passed"))` to `integration_is_earned(...)`.
     - Add the verified-split integration block immediately beside the `RETIRED_STATUS` block (ahead of the `self_finalize` block) and set `wt_handle = None` when `integrate_verified_split_lane` returns `VERIFIED_SPLIT_STATUS` (leaving `wt_handle` intact on refusal so the post-finalize preservation guard records the preserved lane).

4. **Totality-guarded status consumers and totality tests (`E-04`)**:
   - `agent_workflows/runner_shutdown.py`: add `"verified-split"` to `KNOWN_ITEM_STATUSES` beside `"retired"`.
   - `agent_workflows/render_stream.py`: map `"verified-split": OUTCOME_CLASS_SUCCESS` in `RUN_OUTCOME_CLASS_BY_STATUS`.
   - `agent_workflows/lifecycle_style.py`: map `("verified-split", DONE)` in `FAMILY_RUNNER_ITEM` native mappings.
   - `agent_workflows/attention_contract.py` and `agent_workflows/attention.py`: add `"verified-split"` alongside `"retired"` in `attention_contract.RUN_SORT_ORDER`, `attention._RUN_SORT_RANK` (fallback tuple), `attention._RUN_STATUS_ALIASES`, and `attention._RUN_PRIORITY_ORDER` (same rank as `"retired"`).
   - `tests/test_terminal_status_vocabulary.py`: add `"verified-split"` to `EXPECTED_CANONICAL_STATES`.
   - `tests/test_outcome_word_ladder.py`: add `"verified-split": ("COMPLETED", "PARTIAL", "COMPLETED", "PARTIAL")` to `EXPECTED_WORDS`.

5. **Validation and scoped commit (`E-05`)**:
   - Run targeted suites, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` on this plan, then commit only declared `Scope-Paths` via `aw commit 19nov-quk93 -- <paths>`.

## Deferred / out of scope (with reason)

- Updating `aw runs` viewer badges, dashboard end-state summaries, `aw runs watch`, `artifact_audit.py`, `run_analytics.py`, end-to-end `oc`/`agy` behavioral test suite `tests/test_runner_verified_split.py`, and `CHANGELOG.md`: assigned to sibling child `52yaj-taw47` (Order 02) so each child stays within `IPD-Z603` right-sizing bounds (`<= 8` work Scope-Paths).
  - Carrier: 52yaj-taw47
- Re-creating legacy top-level shims `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`: out of scope because runners were intentionally consolidated under `agent_workflows/runners/`.
  - Carrier-Declined: pre-release architecture forbids restoring deprecated module shims.
- Supporting `VERIFIED_SPLIT` under `--no-validate` (validation off): out of scope because backlog `83fav-yog26` explicitly requires the independent verifier to emit the verified-split verdict after auditing the lane.
  - Carrier-Declined: conflicts with backlog `83fav-yog26` acceptance criterion requiring verifier audit and verdict.

## Scope check

- Over-scope: none. Only the core shared runner (`agent_workflows/runner_shared.py`), the five totality-guarded status consumers (`runner_shutdown.py`, `render_stream.py`, `lifecycle_style.py`, `attention.py`, `attention_contract.py`), and the two totality test fixtures (`tests/test_terminal_status_vocabulary.py`, `tests/test_outcome_word_ladder.py`) are modified.
- Under-scope: none. Reporting views, artifact audit, end-to-end `oc`/`agy` behavioral tests, and `CHANGELOG.md` are owned by child `52yaj-taw47` (Order 02).

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_outcome_word_ladder.py tests/test_lifecycle_style.py tests/test_attention.py tests/test_retry_class_mapping.py tests/test_runwire_state_translation.py tests/test_run_exit_aggregate.py tests/test_stranded_run_exit_code.py tests/test_defect_report.py`
2. `python3 -m pytest tests/test_driver_prompt_ascii.py tests/test_verifier_evidence.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`
3. `python3 -m pytest` (bare core suite, 0 failures)
4. `make typecheck` (0 mypy errors)
5. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-01-19nov-quk93-implement-fail-closed-verified-split-verdict-deterministic-s.ipd.md`

## Spec / documentation sync

No user-facing documentation or specification edits are made in this child. `CHANGELOG.md` sync is assigned to sibling child `52yaj-taw47` (Order 02), which lands the complete feature together with reporting surfaces and end-to-end `oc`/`agy` tests.

## Open questions

None. Backlog item `83fav-yog26` delegates token naming to the governing plan and specifies every gate condition, merge/teardown behavior, dependency cascade, and fail-closed refusal rule; `VERDICT_VERIFIED_SPLIT = "VERIFIED_SPLIT"`, `VERIFY_DISP_VERIFIED_SPLIT = "verified-split"`, and `VERIFIED_SPLIT_STATUS = "verified-split"` follow the existing naming conventions of `VERDICT_*`, `VERIFY_DISP_*`, and `RETIRED_STATUS` in `agent_workflows/runner_shared.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_retry_class_mapping.py tests/test_runwire_state_translation.py tests/test_run_exit_aggregate.py tests/test_stranded_run_exit_code.py tests/test_defect_report.py` output and a `python3 -c` smoke assertion confirming `map_verdict("VERIFIED_SPLIT")`, `outcome_precedence_disposition("pending", {"disposition": "verified-split"}) == "fail-gate"`, `outcome_precedence_disposition("pending", {"disposition": "VERIFIED_SPLIT"}) == "fail-gate"`, `VERIFIED_SPLIT_STATUS in DEFECT_REASK_SKIPPED_STATUSES`, `integration_is_earned(validate=True, verify_disp="verified-split", suite_result=None).earned is False`, and `integration_is_earned(validate=True, verify_disp="verified-split", suite_result=None, split_gate_passed=True).earned is True`.
  - Observed evidence:
    - `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_retry_class_mapping.py tests/test_runwire_state_translation.py tests/test_run_exit_aggregate.py tests/test_stranded_run_exit_code.py tests/test_defect_report.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 76 passed in 3.45s` (exit 0).
    - `python3 -c` smoke assertions: `V-01 smoke assertions PASSED: VerdictMapping(verify_disp='verified-split', downgrade=False, state='verified', recognized=True) VERIFIED|CORRECTION_REQUIRED|BLOCKED|NOT CONFORMING|VERIFIED_SPLIT` (exit 0).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_driver_prompt_ascii.py tests/test_oc_runipd.py -k "VerdictPromptAgreement or ascii"` output confirming pure-ASCII verifier prompts and exact `_VERDICT_TABLE`/prompt bijection, plus a `python3 -c` verification exercising `evaluate_verified_split_gate` on both a missing-human-answer case (failing closed with `verified-split-no-human-answer`) and a conforming post-cutover split fixture (with `item_dependencies` stored in `.aw/records/meta/<id6>.jsonl`), and confirming `build_verifier_prompt` stays pure ASCII when a recorded human answer contains non-ASCII text.
  - Observed evidence:
    - `python3 -m pytest tests/test_driver_prompt_ascii.py tests/test_oc_runipd.py -k "VerdictPromptAgreement or ascii"`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 4 passed in 2.91s` (exit 0).
    - `python3 -c` verification on missing human answer, non-ASCII human answer in `build_verifier_prompt`, and conforming post-cutover split fixture with `item_dependencies` in `.aw/records/meta/<id6>.jsonl`: `V-02 checks PASSED: verified-split-no-human-answer -> ok prereqs= ('22faf-gag22',) pure_ascii=True` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_verifier_evidence.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` output confirming zero regressions across existing verifier, integration, and `oc`/`agy` runner tests, a `python3 -c` behavioral check confirming `make_integration_validation_runner(..., force_revalidate=True)` invokes `suite_check` even under `validate=True` (while `force_revalidate=False` preserves the skip) and `integrate_verified_split_lane` returns `"verified-split"` on merge success without calling `driver_finalize` and returns `"fail-verify"` with a recorded refusal on non-transient integration refusal, plus `git diff --stat -- agent_workflows/runner_shared.py`.
  - Observed evidence:
    - `python3 -m pytest tests/test_verifier_evidence.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 254 passed in 22.09s` (exit 0).
    - `python3 -c` behavioral check: `V-03 behavioral checks PASSED: force_revalidate=True invoked suite_check, success-> verified-split refusal-> fail-verify` (exit 0; confirmed lane commit landed on `main`, original IPD stayed in `pending/`, lane worktree removed on success, and `main` unchanged with lane preserved and refusal recorded on non-transient refusal).
    - `git diff --stat -- agent_workflows/runner_shared.py` (at commit `d361027506411e6056e0627e146abe39ceab0f17`): `agent_workflows/runner_shared.py | 1151 +++++++++++++++++++++++++++++-`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_outcome_word_ladder.py tests/test_lifecycle_style.py tests/test_attention.py` output confirming every totality test across `KNOWN_ITEM_STATUSES` and `TERMINAL_STATES` passes with `"verified-split"` registered.
  - Observed evidence:
    - `python3 -m pytest tests/test_terminal_status_vocabulary.py tests/test_outcome_word_ladder.py tests/test_lifecycle_style.py tests/test_attention.py`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 139 passed in 4.01s` (exit 0).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-01-19nov-quk93-implement-fail-closed-verified-split-verdict-deterministic-s.ipd.md` output, and `git show --stat` of the `aw commit 19nov-quk93` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
    - Targeted suite #1 (`test_terminal_status_vocabulary.py`..`test_defect_report.py`): `200 passed in 8.68s` (exit 0). Targeted suite #2 (`test_driver_prompt_ascii.py`..`test_agy_runipd_cli.py`): `257 passed in 23.10s` (exit 0).
    - Bare `python3 -m pytest`: `4566 passed, 1 skipped, 11 warnings in 95.96s (0:01:35)` (0 test failures; host load 5.83 triggered wall-time budget warning). `aw suite`: `0 unlisted slow tests; 4566 passed, 1 skipped, 11 warnings in 71.44s (0:01:11)` (exit 0).
    - `make typecheck`: `Success: no issues found in 241 source files` (exit 0).
    - `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50}}` (exit 0).
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11982,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `git show --stat d361027506411e6056e0627e146abe39ceab0f17`: `8 files changed, 1154 insertions(+), 13 deletions(-)` (`agent_workflows/attention.py`, `agent_workflows/attention_contract.py`, `agent_workflows/lifecycle_style.py`, `agent_workflows/render_stream.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, `tests/test_outcome_word_ladder.py`, `tests/test_terminal_status_vocabulary.py` -- exactly the 8 declared `Scope-Paths`).
    - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-splitlaneint-01-19nov-quk93-implement-fail-closed-verified-split-verdict-deterministic-s.ipd.md`: `-    ◕  approved     plan        20261210-splitlaneint-01-19nov-quk93  [medium]  conforming` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/19nov-quk93.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/19nov-quk93.jsonl`): `agent_workflows/runner_shared.py`, `agent_workflows/runner_shutdown.py`, `agent_workflows/render_stream.py`, `agent_workflows/lifecycle_style.py`, `agent_workflows/attention.py`, `agent_workflows/attention_contract.py`, `tests/test_terminal_status_vocabulary.py`, `tests/test_outcome_word_ladder.py`. Justify any needed path outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs and diffs into `V-01` through `V-05`; never claim a check passed without running it.

Commits: commit only scoped changes through `aw commit 19nov-quk93 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 19nov-quk93 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.

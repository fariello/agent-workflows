---
id: 73sov-niy55
status: not-executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/73sov-niy55.jsonl; use `aw show 73sov-niy55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix stale orchestrator coverage after review sweeps and add aw attention plan-kind filtering

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Resolve the stale orchestrator coverage defects tracked in graduated backlog item `72keg-cuc75`. This Implementation Plan Document (IPD) reconciles stale parent orchestrator coverage records after review sweeps (by refreshing them automatically when a model host is reachable, or reporting one deduplicated `aw ipd coverage <id6>` next step), updates `agent_workflows/orchestrator_readiness.py` and `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` so stale coverage continues to gate orchestrator retirement and status advancement while unblocking approved executable children of unfinished Sets, and adds `--kind`/`--not-kind` plan-role filtering to `aw attention` (canonical command `aw next`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Orchestrator stale-coverage classification and freeze-time preflight distinction

- [ ] E-01 In `agent_workflows/orchestrator_readiness.py`, add proposed helpers `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets`, and update `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` to defer `CODE_COVERAGE_STALE` only when an unfinished Set has at least one lint-passing executable child in the run queue.
  - Depends on: none
  - Expected outcome: `orchestrator_readiness.diagnostic_finding_code` extracts the canonical finding code prefix from an `IPD-S408` diagnostic message, `orchestrator_readiness.is_coverage_stale_diagnostic` returns `True` only for `CODE_COVERAGE_STALE` (`coverage-record-stale`), and `orchestrator_readiness.find_stale_orchestrators_in_sets` returns non-terminal orchestrators in the named Sets whose existing coverage record has a mismatched fingerprint (`CODE_COVERAGE_STALE`, excluding `CODE_COVERAGE_ABSENT` and current records). In `runner_shared.enforce_freeze_time_refusal`, an `IPD-S408` diagnostic whose code is `CODE_COVERAGE_STALE` on an `action == "orchestrate"` entry is deferred (with one stderr notice naming the orchestrator `id6`, the Set ID, and `aw ipd coverage <id6>`) if and only if (a) the Set has at least one child in `queue` with `action == "execute"` and `id6 not in failing_ipd_ids`, and (b) `runner_shared.evaluate_set_retirement(repo, setid).eligible` is `False` (unfinished children remain on disk). Direct orchestrator targeting (no lint-passing executable child of that Set in `queue`), ready-to-retire Sets (`evaluate_set_retirement(...).eligible is True`), status advancement via `status_set`, direct `aw ipd lint`, retirement-time re-check in `dispatch_orchestrator_item`, and all non-stale `IPD-S408` codes (`CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_CHILD_UNAUTHORED`, `CODE_CHILD_OPEN_ENDED`, `CODE_TABLE_UNUSABLE`, `CODE_ROW_NONCONFORMING`) continue to hard-refuse. `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` exit `0`.
  - Execution state: pending

### Task group 2: Post-review-sweep orchestrator coverage reconciliation and summary reporting

- [ ] E-02 In `agent_workflows/runner_shared.py`, add proposed helper `reconcile_post_sweep_orchestrator_coverage` and call it in `run_queue_core` after `retire_review_sweep_lane`, and in `agent_workflows/render_stream.py`, add proposed formatter `format_stale_orchestrator_coverage_block` and wire it into `render_run_summary_table`.
  - Depends on: E-01
  - Expected outcome: After a run with at least one landed review turn retires its review sweep lane, `reconcile_post_sweep_orchestrator_coverage` inspects the distinct Sets touched by landed review items via `orchestrator_readiness.find_stale_orchestrators_in_sets`. When no orchestrator's coverage-relevant text changed (fingerprint still current), zero model probes run and zero warnings are emitted. When a parent orchestrator's coverage record became stale (`CODE_COVERAGE_STALE`), `reconcile_post_sweep_orchestrator_coverage` calls `orchestrator_readiness.review_readiness(..., ask=True)` using the run's resolved host and retry budget: if coverage passes and is written cleanly (and committed unless commit is suppressed), it records the refresh in `state["post_sweep_refreshed_orchestrators"]` and `events.jsonl` (`event: "post-sweep-orchestrator-coverage"`, `outcome: "refreshed"`); if refresh fails, returns uncovered findings, cannot write or commit, or cannot reach a model host, it never aborts the completed sweep and instead records a deduplicated entry in `state["post_sweep_stale_orchestrators"]` (`id6`, `setid`, `codes`, `reason`, `command`) and `events.jsonl` (`outcome: "needs-coverage"`). `render_stream.format_stale_orchestrator_coverage_block` returns `[]` when `post_sweep_stale_orchestrators` is absent or empty (keeping unaffected run summaries byte-identical) and otherwise renders one deduplicated post-sweep next-step block in `render_run_summary_table` naming `aw ipd coverage <id6>` (plus one combined `aw ipd coverage <id1> <id2> ...` command when multiple orchestrators remain stale). `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py` exit `0`.
  - Execution state: pending

### Task group 3: Plan-kind filtering on `aw attention` and documentation sync

- [ ] E-03 In `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `docs/cli-output-contract.md`, expose `plan_role` on `attention.Item` (bumping `attention.SCHEMA_VERSION` from `6` to `7`) and implement `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` filtering on `aw next` / `aw attention`.
  - Depends on: none
  - Expected outcome: `attention.Item` carries trailing optional field `plan_role: Optional[str] = None` populated in both `_item_from_state` and `_plans_record` (normalized to `ipd_schema.KIND_CHILD` or `ipd_schema.KIND_ORCHESTRATOR` for `plans`, falling back to `order == 0` -> `orchestrator` else `child` for legacy plans without `plan_role`; `None` for non-plan trees), emitted in `_item_dict` under `SCHEMA_VERSION = 7`. `aw next` / `aw attention` / `aw att` / `aw todo` accept repeatable comma-separated `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` flags validated against `ipd_schema.KINDS` (`child`, `orchestrator`). Unrecognized values fail closed with exit code `2` (`EXIT_CANNOT_RUN`, stderr error and empty stdout in human/list modes; `cannot-run` `CommandResult` in `--agent`/`--json` modes). `--kind child` returns only executable child plans (excluding Order-0 orchestrators and non-plan trees), `--kind orchestrator` returns only orchestrator plans, and `--not-kind orchestrator` excludes orchestrator plans across human board/table, `--id6-only`, `--paths`, `--filenames`, `--format json`, and `--agent` outputs. SQLite DB-first path loads terminal fields when `--kind` or `--not-kind` is active. `command_surface.py` (`next` declaration), `cli.py::_DESCRIPTIONS["next"]`, and `docs/cli-output-contract.md` document `--kind`/`--plan-role`, `--not-kind`/`--not-plan-role`, and `plan_role` in JSON schema version `7`. `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py` and `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py` exit `0`.
  - Execution state: pending

### Task group 4: Behavioral tests for stale orchestrator coverage preflight and post-sweep reconciliation

- [ ] E-04 Add behavioral tests in `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, and `tests/test_orchestrator_stale_coverage_sweep.py` covering stale-coverage gating, unfinished-set child unblocking, and post-review-sweep refresh or next-step reporting.
  - Depends on: E-01, E-02
  - Expected outcome: Behavioral tests verify (a) `CODE_COVERAGE_STALE` continues to hard-refuse direct orchestrator targeting in `enforce_freeze_time_refusal`, ready-to-retire Sets where all children are terminal, orchestrator retirement in `dispatch_orchestrator_item`, orchestrator status advancement in `aw ipd set to-review|reviewed|approved`, and direct `aw ipd lint --phase pre-execution`; (b) `enforce_freeze_time_refusal` defers `CODE_COVERAGE_STALE` (emitting the stderr notice) when an unfinished Set has at least one lint-passing approved child in the queue, while still hard-refusing on `CODE_COVERAGE_FAIL`, `CODE_COVERAGE_ABSENT`, `CODE_CHILD_LINT`, and `CODE_ROW_NONCONFORMING`; and (c) `reconcile_post_sweep_orchestrator_coverage` performs zero probes when coverage-relevant orchestrator text did not change, automatically refreshes and writes a fresh coverage record when an injected `asker` returns `PROBE_SENTINEL_NO_EXECUTIONS`, and records `post_sweep_stale_orchestrators` plus renders one deduplicated `aw ipd coverage <id6>` next-step block in `render_run_summary_table` when the model host is unavailable or refresh fails. All assertions test observable behavior only (zero source-code inspection). `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py` exits `0`.
  - Execution state: pending

### Task group 5: Behavioral tests for `aw attention` plan-kind filtering and full repository validation

- [ ] E-05 Add behavioral CLI and unit tests for `--kind`/`--not-kind` in `tests/test_attention.py`, update `schema_version` assertions to `7` in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py`, and run all required static checks, targeted tests, full suite, and repository integrity gates.
  - Depends on: E-03, E-04
  - Expected outcome: Behavioral CLI tests in `tests/test_attention.py` verify `aw attention -s approved --kind child --id6-only` returns only approved child plans, `--kind orchestrator` returns only orchestrator plans, `--not-kind orchestrator` excludes orchestrators, `--plan-role` and `--not-plan-role` aliases match `--kind` and `--not-kind`, `--format json` and `--agent` emit `schema_version == 7` and `plan_role` (`"child"`, `"orchestrator"`, or `None` for non-plans), invalid `--kind bogus` fails closed with exit code `2` and empty `stdout` in human/`--id6-only` mode and `cannot-run` in `--agent`/`--json` mode, and both DB-first and disk-scan paths agree. Existing `schema_version` assertions in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py` pass at version `7`. Static checks (`ruff`, `mypy`), targeted `pytest`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` all exit `0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Shared runner execution across all four hosts**: All four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) delegate queue startup to `agent_workflows/runner_shared.py::initialize_run_core` (which calls `enforce_freeze_time_refusal`, `enforce_orchestrator_shape_gate`, and `enforce_orchestrator_probe_gate`) and queue execution to `agent_workflows/runner_shared.py::run_queue_core` (which calls `retire_review_sweep_lane`, `_write_report`, and `render_run_summary_table`). Implementing the freeze-time distinction and post-sweep reconciliation in `runner_shared.py` covers every host identically.
- **Governing orchestrator coverage contract (`76hik-sih74` Sections 2.5b, 2.5d, 2.5e)**:
  - `agent_workflows/runner_shared.py::probe_cache_digest` hashes only `child_table_rows`, sorted `e_items` action blocks, and unattached prose from `PROBE_PROSE_SECTIONS`. Editing a child plan without changing those orchestrator regions keeps `coverage_record.is_current` `True`.
  - `agent_workflows/ipd_lint.py::_merge_s408` formats each `orchestrator_readiness.Finding` as `f"{f.code} ({f.subject}): ..."` under rule `IPD-S408` (`C_ORCH_NOT_READY`) at checkpoints `review-finalize` and `pre-execution`.
  - `agent_workflows/runner_shared.py::enforce_orchestrator_probe_gate` runs after `enforce_freeze_time_refusal` (before any agent turn) and calls `probe_orchestrator` (`ask=True`) on queued `orchestrate` targets, refreshing clean stale records, blocking on uncovered work (`PROBE_ANSWER_EXECUTIONS`), and warning loudly on transport outage (`PROBE_ANSWER_COULD_NOT_ASK`).
  - `agent_workflows/runner_shared.py::dispatch_orchestrator_item` calls `orchestrator_readiness.review_readiness(..., ask=True)` immediately before `ipd_lifecycle.retire_orchestrator` and refuses retirement with `ORCH_REASON_FINALIZE_REFUSED` if any `CONDITION_4_CODES` finding remains.
  - `agent_workflows/status_set.py` calls `orchestrator_readiness.review_readiness(..., ask=False)` on forward transitions (`to-review`, `reviewed`, `approved`, `auto-approved`) for orchestrators and refuses advancement when `ready` is `False`.
- **Existing freeze-time preflight test invariants**: `tests/test_freeze_time_refusal.py::test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy` (queue containing only an orchestrator) and `test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child` (queue containing an orchestrator plus a lint-failing child missing `- Readiness:`) both expect standalone `coverage-record-stale` refusals. Requiring at least one lint-passing executable child (`id6 not in failing_ipd_ids`) in the Set preserves both tests without weakening them.
- **`aw attention` schema versioning and concurrent pending work**: `agent_workflows/attention.py::SCHEMA_VERSION` is currently `6` and is bumped additively whenever `Item` gains a field emitted by `_item_dict` (precedents: versions `3`, `4`, `5`, and `6`). Pending plan `52peq-maz16` (`status: to-review`) also touches `agent_workflows/attention.py`, `agent_workflows/cli.py`, `docs/cli-output-contract.md`, and `tests/test_attention.py` for status validation and table width; this plan's `--kind`/`--not-kind` additions are orthogonal and have no dependency on `52peq-maz16`, and the executor must reconcile against current `main` if `52peq-maz16` lands first.
- **Behavioral testing rule**: Tests must assert on observable outcomes (exit codes, `stdout`, `stderr`, parsed JavaScript Object Notation (JSON) payloads, durable state/events, and file mutations) and must never inspect source code via `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Location | Observation | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness` and `check_review_lane_artifacts` | During a child review turn (`kind != "orchestrator"`), `handle_review_orchestrator_readiness` returns early (`evaluated=False`) and `check_review_lane_artifacts` runs text-only `ipd_lint.lint_text(..., checkpoint="author")` without `_merge_s408`. When the reviewer updates the parent orchestrator's `## Child IPDs` table (or allowlisted prose), the edit integrates cleanly onto `main` with a stale `coverage_fingerprint`, and nothing refreshes coverage or notifies the operator at sweep end. | Completed review sweeps leave parent orchestrators in `CODE_COVERAGE_STALE` silently, causing the next execution run to fail unexpectedly. |
| F-02 | `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` | Freeze-time preflight runs `ipd_lint.lint_file(abs_path, checkpoint="pre-execution")` (which calls `orchestrator_readiness.review_readiness(..., ask=False)`) on every queued `orchestrate` item and aborts the whole run on `IPD-S408: coverage-record-stale`, even when the Set has unfinished children on disk, approved executable children are queued, and `enforce_orchestrator_probe_gate` plus retirement-time `review_readiness(..., ask=True)` already guard coverage before any retirement. | `aw oc run <set>`, `aw agy run <set>`, and piped `aw attention -s approved --id6-only` runs abort before any approved child can execute. |
| F-03 | `agent_workflows/attention.py::Item`, `agent_workflows/cli.py` (`p_attention`), `agent_workflows/command_surface.py` (`next`) | `attention.Item` does not expose `plan_role`, and `aw attention` / `aw next` provides no `--kind` / `--plan-role` or `--not-kind` / `--not-plan-role` flag. | Operators filtering approved plans (`aw attention -s approved --id6-only`) receive Order-0 orchestrators mixed with executable child plans and cannot isolate executable children without manual inspection. |

## Proposed changes (ordered, validatable)

The two flowcharts below specify the exact branching behavior for freeze-time preflight versus retirement/status gating and for post-review-sweep orchestrator coverage reconciliation. The entity-relationship diagram shows how the touched components interact.

```mermaid
erDiagram
    BACKLOG_ITEM ||--o{ IPD_PLAN : "graduates to"
    IPD_PLAN ||--o| COVERAGE_RECORD : "records fingerprint in"
    REVIEW_SWEEP_RUN ||--o{ IPD_PLAN : "integrates review edits"
    REVIEW_SWEEP_RUN ||--o| RUN_SUMMARY : "renders post-sweep next steps"
    ATTENTION_VIEW ||--o{ IPD_PLAN : "filters by plan_role"
```

```mermaid
flowchart TD
    A["Review sweep integrates review turn(s) in run_queue_core"] --> B["After retire_review_sweep_lane, collect distinct Set IDs from landed reviews"]
    B --> C["orchestrator_readiness.find_stale_orchestrators_in_sets(repo, setids)"]
    C --> D{"Any parent orchestrator has CODE_COVERAGE_STALE?"}
    D -->|No| E["Zero model calls; render unchanged run summary"]
    D -->|Yes| F["Call orchestrator_readiness.review_readiness(..., ask=True)"]
    F --> G{"Coverage passes and record written cleanly?"}
    G -->|Yes| H["Record in state.post_sweep_refreshed_orchestrators and events.jsonl"]
    G -->|No| I["Record deduplicated entry in state.post_sweep_stale_orchestrators and events.jsonl"]
    I --> J["render_run_summary_table prints one next-step block naming aw ipd coverage <id6>"]
```

```mermaid
flowchart TD
    A["enforce_freeze_time_refusal receives IPD-S408 diagnostic for queued orchestrator O"] --> B{"Diagnostic finding code is CODE_COVERAGE_STALE and O.action == orchestrate?"}
    B -->|No| C["Hard freeze-time refusal (IPD-S408)"]
    B -->|Yes| D{"O's Set has >= 1 lint-passing execute child in queue AND evaluate_set_retirement(repo, setid).eligible is False?"}
    D -->|No| C
    D -->|Yes| E["Defer CODE_COVERAGE_STALE with stderr notice; allow queue to reach enforce_orchestrator_probe_gate"]
    E --> F["Approved children execute; dispatch_orchestrator_item still enforces review_readiness(ask=True) before retire_orchestrator"]
```

### 1. Stale-coverage helpers and freeze-time preflight distinction (`E-01`)

1. In `agent_workflows/orchestrator_readiness.py`:
   - Build a private constant tuple `_ALL_FINDING_CODES` listing every `CODE_*` constant defined at module scope (`CODE_TABLE_UNUSABLE` through `CODE_COVERAGE_NOT_WRITTEN`).
   - Add proposed helper `diagnostic_finding_code(message: str) -> str | None`:
     - Inspect the leading token before `" ("` or `":"` in `message.strip()` (accounting for optional ANSI escape sequences stripped via `re.sub(r"\x1b\[[0-9;]*m", "", message)`).
     - Return the matched code string if it is in `_ALL_FINDING_CODES`, else `None`.
   - Add proposed helper `is_coverage_stale_diagnostic(message: str) -> bool`:
     - Return `diagnostic_finding_code(message) == CODE_COVERAGE_STALE`.
   - Add proposed helper `find_stale_orchestrators_in_sets(repo: Path | str, setids: Iterable[str]) -> list[tuple[str, str, Path, ReviewReadiness]]`:
     - Normalize and deduplicate non-empty `setids` in deterministic sorted order.
     - Resolve memberships once via `resolve_all_set_memberships(repo)`.
     - For each `setid` whose membership has a non-None `orchestrator` whose path exists on disk and is not in a terminal directory (`run_selection_policy.is_in_terminal_directory(orch.path)`):
       - Read the orchestrator file text and call `coverage_record.read(...)` and `coverage_record.is_current(...)`.
       - Skip unless `rec.verdict in (coverage_record.COVERAGE_PASS, coverage_record.COVERAGE_FAIL)` and `bool(rec.fingerprint)` and `not is_current` (specifically stale records, never absent records or already-current records).
       - Evaluate `res = review_readiness(repo, orch.path, ask=False, membership=membership)` and append `(orch.id6, setid, orch.path, res)` when `any(f.code == CODE_COVERAGE_STALE for f in res.findings)`.
     - Return the collected list.
2. In `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`:
   - In the `if ipd_diags:` block, compute `failing_ipd_ids = {rec.id6 for rec in ipd_diags if rec.code != "IPD-S408"}` (existing behavior).
   - Lazily resolve `memberships = orchestrator_readiness.resolve_all_set_memberships(repo)` only when at least one `rec` in `ipd_diags` has `rec.code == "IPD-S408"` and `orchestrator_readiness.is_coverage_stale_diagnostic(rec.message)` (zero extra I/O on clean queues).
   - Build a helper lookup mapping each orchestrator `id6` in `memberships` to its `(setid, membership)`.
   - For each `rec` in `ipd_diags` with `rec.code == "IPD-S408"` and `orchestrator_readiness.is_coverage_stale_diagnostic(rec.message)`:
     - Look up `entry = queue_by_id.get(rec.id6)`.
     - Verify `entry is not None` and `str(entry.get("action") or "") == "orchestrate"`.
     - Resolve `(setid, membership)` for `rec.id6` (checking `entry.get("setid") or entry.get("set")` first, falling back to the `memberships` lookup by `orchestrator.id6 == rec.id6`).
     - Verify `membership is not None`, at least one child `c` in `membership.children` exists in `queue_by_id` with `str(queue_by_id[c.id6].get("action") or "") == "execute"` and `c.id6 not in failing_ipd_ids`, and `not evaluate_set_retirement(repo, setid).eligible`.
     - When all conditions hold, skip appending `rec` to `remaining_ipd_diags` and record `(rec.id6, rec.styled_id6, setid)` in a deduplicated `deferred_stale_orchs` list.
   - If `not findings` (after evaluating all remaining `ipd_diags` and `run_preflight.evaluate_queue_preflight`), emit one stderr notice per entry in `deferred_stale_orchs`:
     `note: orchestrator <styled_id6> (set <setid>) has a stale coverage record; deferring coverage refresh to run-start probe / retirement gate so approved children can execute (run 'aw ipd coverage <id6>' to refresh now)`
     and return without raising `DriverError`.
   - When `findings` is non-empty (other hard preflight errors exist) or when any condition above fails (direct orchestrator targeting, ready-to-retire Set, or non-stale `IPD-S408` finding), keep `IPD-S408` hard-refusing unchanged.

### 2. Post-review-sweep orchestrator coverage reconciliation and summary block (`E-02`)

1. In `agent_workflows/runner_shared.py`:
   - Add proposed helper `reconcile_post_sweep_orchestrator_coverage(repo: Path, run_dir: Path, state: dict[str, Any], *, host: str, save_state: Callable[[Path, dict[str, Any]], None], append_jsonl: Callable[..., Any], asker: Any = None, runner: Any = None, suppress_commit: bool = False) -> dict[str, list[dict[str, Any]]]`:
     - Identify landed review items in `state.get("queue") or []`: entries where `item.get("review_integrated") is True`, or entries with `item.get("action") == "review"` and `item.get("status") in ("reviewed", "approved", "auto-approved")` (covers shared-checkout reviews where no worktree merge flag is set) and `not item.get("review_integration_refusal")`.
     - Collect distinct non-empty Set IDs from those items (`item.get("setid") or item.get("set")`), falling back to reading the plan's set ID via `resolve_all_set_memberships(repo)` when a landed review item has `id6` without `setid`.
     - If no Set IDs were collected, clear any stale transient keys only if absent and return `{"refreshed": [], "stale": []}`.
     - Call `orchestrator_readiness.find_stale_orchestrators_in_sets(repo, touched_setids)`.
     - If no stale orchestrators are found, return `{"refreshed": [], "stale": []}` without invoking any model host.
     - For each `(orch_id6, setid, orch_path, _initial_res)`:
       - Call `orchestrator_readiness.review_readiness(repo, orch_path, ask=True, state=state, host=host, retry_budget=frozen_retry_budget(state), asker=asker, runner=runner, suppress_commit=suppress_commit)` inside a `try ... except Exception` block so a probe error never crashes a completed sweep.
       - Compute `cond4_findings = [f for f in res.findings if f.code in orchestrator_readiness.CONDITION_4_CODES]`.
       - Determine `saved_ok = bool(res.cached or (res.written and (res.committed or suppress_commit)))`.
       - If `not cond4_findings and saved_ok`:
         - Append `{"id6": orch_id6, "setid": setid, "committed": bool(res.committed), "cached": bool(res.cached)}` to `refreshed`.
         - Emit `events.jsonl` event `"post-sweep-orchestrator-coverage"` with `"outcome": "refreshed"`, `"id6": orch_id6`, `"setid": setid`, `"committed": bool(res.committed)`.
       - Else:
         - Extract finding codes (`[f.code for f in cond4_findings]` or `["coverage-record-not-written"]` if `not saved_ok`) and a concise single-line reason (`res.write_detail` or first finding detail).
         - Append `{"id6": orch_id6, "setid": setid, "codes": codes, "reason": reason, "command": f"aw ipd coverage {orch_id6}"}` to `stale` (deduplicated by `orch_id6`).
         - Emit `events.jsonl` event `"post-sweep-orchestrator-coverage"` with `"outcome": "needs-coverage"`, `"id6": orch_id6`, `"setid": setid`, `"codes": codes`, `"detail": reason`.
     - Store `state["post_sweep_refreshed_orchestrators"] = refreshed` (when non-empty) and `state["post_sweep_stale_orchestrators"] = stale` (when non-empty, else pop any prior value so retries clear it) and call `save_state(run_dir, state)`.
     - Return `{"refreshed": refreshed, "stale": stale}`.
   - In `runner_shared.py::run_queue_core`, immediately after `retire_review_sweep_lane(...)` and before `_write_report(run_dir, state)`, invoke `reconcile_post_sweep_orchestrator_coverage(Path(state["repo"]), run_dir, state, host=binding.host_key, save_state=_save_state, append_jsonl=_append_jsonl)` wrapped in `with contextlib.suppress(Exception):` and reload `state = _load_state(run_dir)`.
2. In `agent_workflows/render_stream.py`:
   - Add proposed pure helper `format_stale_orchestrator_coverage_block(state: Mapping[str, Any], *, bold: str = "", yellow: str = "", reset: str = "") -> list[str]`:
     - Read `entries = state.get("post_sweep_stale_orchestrators") or []`.
     - Deduplicate by `id6` preserving order; if empty, return `[]`.
     - Render header: `""`, `f"{bold}Post-sweep orchestrator coverage refresh required:{reset}"`.
     - For each entry, render one concise bullet naming `id6`, `setid`, reason, and ``aw ipd coverage <id6>`` (redacting any absolute paths via `_redact_absolute_paths`).
     - When two or more unique orchestrators appear, append one combined line: `f"  Next: {yellow}aw ipd coverage {' '.join(unique_ids)}{reset}"`; when exactly one appears, append `f"  Next: {yellow}aw ipd coverage {unique_ids[0]}{reset}"`.
   - Call `lines.extend(format_stale_orchestrator_coverage_block(state, bold=c_bold, yellow=c_yellow, reset=c_reset))` inside `render_run_summary_table` immediately after `format_generated_next_actions_summary_block(...)`.

### 3. Plan-kind filtering on `aw attention` and documentation sync (`E-03`)

1. In `agent_workflows/attention.py`:
   - Bump `SCHEMA_VERSION` from `6` to `7` with an explanatory comment matching versions `3` through `6`.
   - Add trailing optional field `plan_role: Optional[str] = None` to `Item(NamedTuple)`.
   - Add proposed helper `_plan_role_from_fields(fields: Optional[Mapping[str, Any]], rel: str) -> Optional[str]`:
     - Read `raw = fields.get("plan_role")` when `fields` is non-empty; normalize with `str(raw).strip().lower()`.
     - If normalized value is in `_schema.KINDS` (`{"child", "orchestrator"}`), return it.
     - Otherwise extract `(_, order_int) = _plan_set_and_order(rel)` and return `_schema.KIND_ORCHESTRATOR` if `order_int == 0` else `_schema.KIND_CHILD`.
   - Pass `plan_role=_plan_role_from_fields(fields, rel)` when constructing `Item` for `tree == "plans"` in both `_item_from_state` and `_plans_record`. Leave non-plan trees at default `plan_role=None`.
   - Add proposed helper `parse_plan_kind_filters(raw_values: Optional[Sequence[str]], *, flag: str = "--kind") -> FrozenSet[str]`:
     - Parse repeatable and comma-separated tokens (strip and lowercase, ignoring empty segments).
     - Reject any token not in `_schema.KINDS` by raising `ValueError(f"{flag}: unrecognized plan kind {tok!r}. Valid kinds: child, orchestrator.")`.
     - Return `frozenset` of normalized valid tokens.
   - In `run(...)` (inside the existing `try ... except ValueError` block alongside `parse_selector_namespace`) and in `_run_with_scan_once(...)` (wrapping `parse_plan_kind_filters` in a matching `try ... except ValueError` handler that emits the same exit-code `2` / `cannot-run` diagnostic so direct callers of `_run_with_scan_once` also fail closed):
     - Parse `kind_filters = parse_plan_kind_filters(getattr(args, "plan_kind", None), flag="--kind")` and `not_kind_filters = parse_plan_kind_filters(getattr(args, "not_plan_kind", None), flag="--not-kind")`.
     - Include `bool(kind_filters or not_kind_filters)` in `early_need_terminal_fields` so `_scan_db_first` loads `fields["plan_role"]` even under `--all` or selector pushdown, and require `not kind_filters and not not_kind_filters` inside `is_unfiltered_full_json_audit` so `--all --format json --kind ...` stays on the filtered path.
     - Apply filtering in `_run_with_scan_once`:
       - If `kind_filters`: `items = [it for it in items if it.tree == "plans" and it.plan_role in kind_filters]`.
       - If `not_kind_filters`: `items = [it for it in items if not (it.tree == "plans" and it.plan_role in not_kind_filters)]`.
       - When either filter is active and `drift` is non-empty, prune `drift` via `prune_drift_to_selection(drift, items, repo_root, selected_trees=type_filters or None)`.
2. In `agent_workflows/cli.py`:
   - On `p_attention` (`next`, aliases `attention`, `att`, `todo`), add:
     - `--kind`, `--plan-role` (`dest="plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`, help describing `child` and `orchestrator`, repeatable and comma-separated, selecting only matching plans).
     - `--not-kind`, `--not-plan-role` (`dest="not_plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`, help describing excluding matching plans by plan role).
   - Update `_DESCRIPTIONS["next"]` to document `--kind child` / `--kind orchestrator` and `--not-kind orchestrator` (including piping `aw attention -s approved --kind child --id6-only` into a runner).
3. In `agent_workflows/command_surface.py`:
   - Add `"--kind"` and `"--not-kind"` to `legacy_flags` on the `"next"` `CommandDeclaration` (and `"--kind"` on `"attention"` if appropriate for alias parity).
4. In `docs/cli-output-contract.md` (Section `16. Artifact Selector Flags`, specifically `16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions`):
   - Document `--kind` / `--plan-role` and `--not-kind` / `--not-plan-role` on `aw next` / `aw attention` (valid values `child`, `orchestrator`; exit code `2` on invalid token; JSON `schema_version` `7` adding `plan_role`).

### 4. Behavioral tests for orchestrator coverage preflight and post-sweep reconciliation (`E-04`)

1. **`tests/test_orchestrator_readiness.py`**:
   - Add tests for `diagnostic_finding_code`, `is_coverage_stale_diagnostic` (including ANSI-colored messages, `CODE_COVERAGE_STALE` vs `CODE_COVERAGE_ABSENT` / `CODE_COVERAGE_FAIL` / `CODE_CHILD_LINT`), and `find_stale_orchestrators_in_sets` (current record skipped, absent record skipped, terminal orchestrator skipped, stale record returned).
2. **`tests/test_freeze_time_refusal.py`**:
   - Add behavioral tests confirming:
     - `enforce_freeze_time_refusal` allows a queue containing a stale orchestrator (`action="orchestrate"`, `CODE_COVERAGE_STALE`) plus a lint-passing approved child (`action="execute"`) of that unfinished Set to pass preflight, emitting the stderr notice naming `aw ipd coverage <id6>`.
     - `enforce_freeze_time_refusal` still hard-refuses with `IPD-S408` when: (i) the stale orchestrator is targeted alone (`queue = [orch]`), (ii) all children of the Set are already `executed` on disk (`evaluate_set_retirement(...).eligible is True`), (iii) the orchestrator has `CODE_COVERAGE_FAIL` or `CODE_COVERAGE_ABSENT` or `CODE_ROW_NONCONFORMING` alongside an executable child, or (iv) the only queued child fails lint (existing `test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child` remains passing unchanged).
3. **`tests/test_orchestrator_stale_coverage_sweep.py`** (new behavioral test module):
   - Verify end-to-end that:
     - `dispatch_orchestrator_item` still refuses retirement (`ORCH_REASON_FINALIZE_REFUSED`) when an orchestrator's coverage is stale and the retirement-time probe fails or cannot ask.
     - `aw ipd set reviewed` / `aw ipd set approved` on an orchestrator with stale coverage still refuses with non-zero exit code.
     - `reconcile_post_sweep_orchestrator_coverage` performs zero model calls and writes no `post_sweep_stale_orchestrators` when a child review sweep did not alter coverage-relevant orchestrator text.
     - `reconcile_post_sweep_orchestrator_coverage` automatically refreshes and writes a current `Coverage: pass` record (with updated `coverage_fingerprint`) when a child review edited the orchestrator's `## Child IPDs` table and an injected `asker` returns `PROBE_SENTINEL_NO_EXECUTIONS`, leaving `post_sweep_stale_orchestrators` empty and `render_run_summary_table` free of stale warnings.
     - `reconcile_post_sweep_orchestrator_coverage` records a deduplicated entry in `state["post_sweep_stale_orchestrators"]` and `render_run_summary_table` prints a single explicit next-step block naming `aw ipd coverage <id6>` when the injected `asker` simulates an unavailable model host (`_PROBE_SPAWN_FAIL_EXIT`) or returns uncovered obligations (`PROBE_SENTINEL_EXECUTIONS`).

### 5. Behavioral tests for `aw attention` plan-kind filtering and full validation (`E-05`)

1. **`tests/test_attention.py`**:
   - Add behavioral CLI tests creating an Order-0 orchestrator (`plan_role: orchestrator`, `status: approved`), two Order-01/02 child plans (`plan_role: child`, `status: approved`), and an approved spec, then invoking `aw attention` / `aw next`:
     - `-s approved --kind child --id6-only` returns only the two child IDs (excluding the orchestrator and the spec).
     - `-s approved --kind orchestrator --id6-only` returns only the orchestrator ID.
     - `-s approved --not-kind orchestrator --id6-only` excludes the orchestrator while retaining the children and spec.
     - `--plan-role child` and `--not-plan-role orchestrator` match `--kind` and `--not-kind`.
     - `--format json` and `--agent` emit `schema_version == 7` and accurate `plan_role` values (`"child"`, `"orchestrator"`, `None` for spec).
     - `--kind bogus` and `--not-kind invalid` exit `2`, emit empty `stdout` and diagnostic text on `stderr` in human/`--id6-only` mode, and emit `status: "cannot-run"` / `exit: 2` in `--agent` and `--json` modes.
     - Verify identical filtering on both metadata-v2 DB-first and disk-scan paths (`scan()` / legacy format).
   - Update existing `schema_version` assertions in `tests/test_attention.py` from `6` to `7`.
2. **`tests/test_attended_first_class_and_drain_fixes.py`** and **`tests/test_review_staleness_advisory.py`**:
   - Update pinned `schema_version == 6` assertions to `7`.
3. Run all commands in `## Required tests / validation` and record pasted evidence in `## Validation and cross-check`.

## Deferred / out of scope (with reason)

- None. All four acceptance criteria of backlog item `72keg-cuc75` are covered in this plan. Rejected alternatives (weakening `runner_shared.probe_cache_digest` to exclude `child_table_rows`, which spec `76hik-sih74` Section 2.5e forbids, and adding a separate runner CLI opt-out flag instead of automatic unfinished-set deferral paired with `aw attention --kind child`) are recorded in `OQ-02` and `## Spec / documentation sync`.

## Scope check

- Over-scope: none. Every work path in `Scope-Paths` (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `docs/cli-output-contract.md`) and every test path directly implements, documents, or verifies the four acceptance criteria of `72keg-cuc75`.
- Under-scope: none. Because all four host drivers (`oc`, `agy`, `codex`, `kiro`) execute through `runner_shared.initialize_run_core` and `runner_shared.run_queue_core`, no per-host runner edits are required.

## Required tests / validation

- Static lint on all modified and new files:
  `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py agent_workflows/render_stream.py agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py tests/test_attention.py tests/test_attended_first_class_and_drain_fixes.py tests/test_review_staleness_advisory.py` (expect exit `0`, `All checks passed!`).
- Static type check on all modified source modules:
  `python3 -m mypy agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py agent_workflows/render_stream.py agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py` (expect exit `0`, `Success: no issues found in 6 source files`).
- Targeted behavioral test suites:
  `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py tests/test_attention.py tests/test_attended_first_class_and_drain_fixes.py tests/test_review_staleness_advisory.py tests/test_command_surface_declarations.py` (expect exit `0`).
- Full repository test suite (bare invocation):
  `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository integrity gates:
  `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- Update `docs/cli-output-contract.md` (Section `16. Artifact Selector Flags` / `16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions`) and `agent_workflows/cli.py::_DESCRIPTIONS["next"]` to document `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` on `aw next` / `aw attention` and the `plan_role` field in JSON schema version `7`.
- Update `agent_workflows/command_surface.py` (`next` declaration) with `--kind` and `--not-kind`.
- No amendment to spec `76hik-sih74` Sections 2.5b, 2.5d, or 2.5e is required: `IPD-S408` remains unchanged on `aw ipd lint`, `aw check plans`, `aw ipd set`, direct orchestrator runs, ready-to-retire Sets, and the retirement-time re-check before `retire_orchestrator`, while `enforce_orchestrator_probe_gate` continues to run before any agent turn.

## Open questions

### OQ-01: Should post-review-sweep coverage reconciliation auto-refresh stale parent orchestrators or only print a recovery hint?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Attempt automatic refresh via `orchestrator_readiness.review_readiness(..., ask=True)` first after `retire_review_sweep_lane`, and fall back to recording one deduplicated post-sweep next-step block naming `aw ipd coverage <id6>` in `render_run_summary_table` whenever a model host is unavailable, refresh fails, commit cannot land cleanly, or uncovered work is reported. Backlog item `72keg-cuc75` acceptance criterion 1 permits either automatic refresh or a single explicit post-sweep next step; combining automatic refresh with a clean fallback handles both online sweeps (zero manual follow-up) and offline/dirty/uncovered cases (explicit single recovery command) without ever crashing a completed review sweep. Recommendation strength: strong.

### OQ-02: Should `enforce_freeze_time_refusal` unblock unfinished-set child execution automatically or require a new runner CLI opt-out flag?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Automatically defer `CODE_COVERAGE_STALE` (and only `CODE_COVERAGE_STALE`) in `runner_shared.enforce_freeze_time_refusal` when an `action == "orchestrate"` item belongs to a Set that has at least one lint-passing `action == "execute"` child in the queue and `evaluate_set_retirement(repo, setid).eligible` is `False`, emitting a stderr notice naming `aw ipd coverage <id6>`. This preserves hard `IPD-S408` gating on direct orchestrator runs, ready-to-retire Sets, `aw ipd set`, `aw ipd lint`, retirement-time re-checks (`dispatch_orchestrator_item`), and all non-stale findings (`CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_ROW_NONCONFORMING`), keeps existing `tests/test_freeze_time_refusal.py` cases passing unchanged, and pairs with `aw attention --kind child` / `--not-kind orchestrator` for operators who prefer child-only queues. Rejected alternative: adding a new runner flag such as `--ignore-stale-orchestrator-coverage`, which would leave bare `aw oc run <set>` broken by default and add surface complexity across four hosts. Recommendation strength: strong.

### OQ-03: Which flag names and JSON schema contract should `aw attention` use for plan-kind filtering?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add `--kind` (alias `--plan-role`) and `--not-kind` (alias `--not-plan-role`) on `aw next` / `aw attention` accepting repeatable comma-separated values from `ipd_schema.KINDS` (`child`, `orchestrator`), failing closed with exit `2` on invalid values, and expose `plan_role` on `attention.Item` with an additive bump of `attention.SCHEMA_VERSION` from `6` to `7`. This matches the existing `--plan-role` / `--kind` pairing on `aw ipd scaffold` and follows the documented additive `SCHEMA_VERSION` bump precedent in `agent_workflows/attention.py` (versions `3` through `6`) so machine consumers can distinguish `plan_role: null` from older payloads. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` showing `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, `find_stale_orchestrators_in_sets`, and the unfinished-set `CODE_COVERAGE_STALE` deferral logic in `enforce_freeze_time_refusal`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py`, plus `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py` exit `0` naming the new stale-coverage deferral and hard-refusal tests.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/runner_shared.py agent_workflows/render_stream.py` showing `reconcile_post_sweep_orchestrator_coverage`, its `run_queue_core` hook after `retire_review_sweep_lane`, and `format_stale_orchestrator_coverage_block` wired into `render_run_summary_table`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py`, plus a pasted rendered summary block from `tests/test_orchestrator_stale_coverage_sweep.py` showing the deduplicated `aw ipd coverage <id6>` next step when refresh cannot complete.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py docs/cli-output-contract.md` showing `SCHEMA_VERSION = 7`, `Item.plan_role`, `parse_plan_kind_filters`, `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` CLI wiring, and docs sync, together with pasted CLI output (exit `0`) against a temporary fixture repository containing approved child and orchestrator plans (via `--dir <tmp-repo>` or the behavioral CLI test) demonstrating `aw attention -s approved --kind child --id6-only`, `aw attention -s approved --kind orchestrator --id6-only`, `aw attention -s approved --not-kind orchestrator --id6-only`, and exit `2` for `aw attention --kind bogus`, plus passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py` and `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the names of all added behavioral test functions in `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, and `tests/test_orchestrator_stale_coverage_sweep.py`, together with the exit `0` output of `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py` confirming stale coverage still gates retirement, status advancement, direct orchestrator preflight, and ready-to-retire sets while unblocking unfinished-set child execution and handling both post-sweep auto-refresh and fallback next-step reporting.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the names of all added and updated test functions in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py`, together with the exit code and summary output of every command in `## Required tests / validation`: (1) `ruff check --select F` over all 12 modified/new files; (2) `mypy` over all 6 modified source modules; (3) targeted `pytest` over all 7 test modules; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`, `OQ-03`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, `tests/test_orchestrator_stale_coverage_sweep.py`, `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`). Do not expand scope casually; if the work genuinely requires editing another file, justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 73sov-niy55 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 73sov-niy55 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 73sov-niy55 --actor <agent/model> --message "<summary>" --apply` on completion.

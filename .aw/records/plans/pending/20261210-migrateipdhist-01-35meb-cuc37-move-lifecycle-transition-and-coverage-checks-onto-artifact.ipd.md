---
id: 35meb-cuc37
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/35meb-cuc37.jsonl; use `aw show 35meb-cuc37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move lifecycle transition and coverage checks onto artifact_meta.history

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) graduates backlog item `74joy-med21` (`.aw/records/backlog/graduated/20261121-migrateipdhist-01-74joy-med21-migrate-ipd-lifecycle-plan-status-event-groups-and.backlog.md`). It moves the working-tree plan lifecycle checks (`agent_workflows/check_engine.py::check_lifecycle_transitions` and `check_lifecycle_transition_coverage`) and `agent_workflows/ipd_lifecycle.py` status-event grouping onto `artifact_meta.history`, while preserving the legacy inline fallback for unmigrated plans that have no metadata log. The second gap recorded in `74joy-med21` (deleting `attention_contract.HISTORY_RECORD_RE` and retargeting its five callers before Order 11 `52xoq-bah65` and `99vep-riv91`) is already complete at `HEAD` (F-04).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add event-log status grouping in ipd_lifecycle

- [ ] E-01 Extract `_group_inline_history_blocks`, add `_plan_status_event_groups_from_history` in `agent_workflows/ipd_lifecycle.py`, and add unit tests in `tests/test_history_order.py`.
  1. In `agent_workflows/ipd_lifecycle.py`, extract the block-direction and date-grouping body of `_plan_status_event_groups` into a shared internal helper `_group_inline_history_blocks(blocks: Sequence[Sequence[str]]) -> List[Tuple[str, List[Tuple[str, str]], bool]]`, and keep `_plan_status_event_groups(text: str)` as a thin wrapper calling `_group_inline_history_blocks(_meta.history_record_blocks(text))`.
  2. Add two pure helper functions beside `_group_inline_history_blocks`:
     - `_history_event_actor_label(actor: Any) -> str`: when `actor` is a `Mapping`, return `str(actor.get("tool") or actor.get("model") or actor.get("host") or "").strip()`; when `actor` is a `str`, return `actor.strip()`; otherwise return `""`.
     - `_history_event_day(ev: Mapping[str, Any]) -> str`: return the leading 10-character `YYYY-MM-DD` date string from `ev.get("observed_day")` when it is a non-empty string, else from `ev.get("at")` when it is a string of length 10 or greater, else `""`.
  3. Add `_plan_status_event_groups_from_history(events: Sequence[Mapping[str, Any]]) -> List[Tuple[str, List[Tuple[str, str]], bool]]`:
     - Collect legacy inline history record lines from events where `ev.get("op") == "legacy"` and `ev.get("source") in (None, "", "history")` (ignoring `source == "sidecar"`). Read the line string from `ev.get("line")`, or when absent and `ev.get("payload")` is a `Mapping`, from `ev["payload"].get("line")`. Keep only string lines for which `artifact_meta.is_history_record(line)` returns `True`.
     - Compute `legacy_groups = _group_inline_history_blocks([legacy_lines])` when `legacy_lines` is non-empty, else `[]`.
     - Iterate `events` in caller-supplied `seq` ascending order to build `structured_groups`:
       - When `ev.get("op") == "create"`: read `status = str((ev.get("fields") or {}).get("status") or "").strip()`. If `status in _PLAN_STATUS_VOCAB`, append `(_history_event_day(ev), [(status, _history_event_actor_label(ev.get("actor")))], True)`.
       - When `ev.get("op") == "checkpoint"` and `not legacy_groups`: read `status = str((ev.get("fields") or {}).get("status") or "").strip()`. If `status in _PLAN_STATUS_VOCAB`, append `(_history_event_day(ev), [(status, _history_event_actor_label(ev.get("actor")))], True)`.
       - When `ev.get("op") == "transition"`: read `to_status = str(ev.get("to") or "").strip()` and `from_status = str(ev.get("from") or "").strip()`. If `to_status in _PLAN_STATUS_VOCAB`: when `not structured_groups and from_status in _PLAN_STATUS_VOCAB and (not legacy_groups or not legacy_groups[-1][2])`, append `(_history_event_day(ev), [(from_status, "")], True)` first (seeding the explicit pre-transition status both when no legacy groups exist and when `legacy_groups` ends in an `ordered=False` collapsed date group, so `_walk_plan_lifecycle_history` validates the first post-cutover transition instead of skipping it under `unvalidated=True`); then append `(_history_event_day(ev), [(to_status, _history_event_actor_label(ev.get("actor")))], True)`.
       - Ignore all other event operations (`note`, `set`, `review`, `coverage`, `rename`, `oq_open`, `oq_revise`, `oq_resolve`).
     - Return `legacy_groups + structured_groups`.
  4. In `tests/test_history_order.py` (inside `ArtifactMetaHistoryMigrationTests`), add unit tests covering `_plan_status_event_groups_from_history` for:
     - Same-day schema-2 `create` plus multiple `transition` events (`draft`, `to-review`, `reviewed`, `approved`) returning `ordered=True` groups in `seq` order, including a clock-skew case where a later `seq` carries an earlier date.
     - Migrated `checkpoint` plus newest-first `legacy` (`source="history"`) plus post-cutover `transition`, confirming `checkpoint` does not duplicate status and transitions connect cleanly across the cutover boundary.
     - `legacy` events with `source="sidecar"` ignored.
     - `checkpoint` with no `legacy` history lines followed by a post-cutover `transition`, seeding the pre-cutover status.
     - `legacy` event carrying `payload.line` (the `tests/test_metadata_single_owner.py` sentinel shape).
     - Same-date collapsed `legacy` events returning `ordered=False`, plus a migrated plan whose same-date collapsed `legacy` group is followed by a single post-cutover `transition` (confirming `from_status` is seeded before `to_status` so an unauthorized post-cutover terminal transition is caught rather than skipped).
     - Non-status operations (`note`, `set`, `review`, `coverage`) ignored.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lifecycle.py::_plan_status_event_groups_from_history` produces chronological status-event groups from `artifact_meta.history` events without duplicating inline block-grouping logic, existing `_plan_status_event_groups(text)` behavior is unchanged, and all tests in `tests/test_history_order.py` pass.
  - Execution state: pending

### Task group 2: Route check_engine lifecycle checks through artifact_meta.history

- [ ] E-02 Update `_walk_plan_lifecycle_history`, `check_lifecycle_transitions`, and `check_lifecycle_transition_coverage` in `agent_workflows/check_engine.py` to read `artifact_meta.history` for log-backed plans with legacy inline fallback.
  1. Decorate both `check_lifecycle_transitions` and `check_lifecycle_transition_coverage` with `@_with_scan_once` so metadata cache freshness runs once per check pass and uninitialized temporary directories stay ephemeral.
  2. Resolve `ctx = _meta_context_for_repo(repo_root)` once at the top of `check_lifecycle_transitions` and `check_lifecycle_transition_coverage`, and pass `repo_root=repo_root, project_context=ctx` to `_walk_plan_lifecycle_history`.
  3. Extend `_walk_plan_lifecycle_history(plan_path: Path, text: str, *, repo_root: Optional[Path] = None, project_context: Any = None) -> _PlanLifecycleWalk`:
     - Resolve `id6` from `_meta.read_mirror_id6(text)`, falling back to `_meta.read_text(text, record_type="ipd").id6` (or `.loose_id`) when the mirror has no `id`.
     - When `id6` is non-empty and either `project_context is not None` or `repo_root is not None`:
       - Resolve `ctx = project_context if project_context is not None else _meta_context_for_repo(repo_root)`.
       - Call `_meta.history(id6, project_context=ctx)`.
       - If `_meta.history` raises `ValueError` and the message contains `"illegal-transition:"` or `"transition-from-mismatch:"`, return `_PlanLifecycleWalk` containing one enriched `_LIFECYCLE_INVALID_RULE` (`check.lifecycle-transition-invalid`) drift on `str(plan_path)` with `observed` set to the exception text, `required="a valid forward transition authored by the correct actor"`, and `recovery="correct the plan history via `aw set <status> <id6>` (or `aw ipd finalize` for the terminal transition)"`.
       - For any other `ValueError` (such as an unmigrated record absent from the log store or a non-transition log defect reported by `aw check meta`), treat `events` as `[]`.
       - Check `has_log_events = any(isinstance(ev, dict) and ev.get("source") != "review-file" for ev in events)`.
       - When `has_log_events` is `True`, compute `groups = _life._plan_status_event_groups_from_history(events)` and do not parse inline `## Workflow history`.
       - When `has_log_events` is `False`, fall back to `groups = _life._plan_status_event_groups(text)`.
     - When `id6` is absent or neither `project_context` nor `repo_root` is provided, compute `groups = _life._plan_status_event_groups(text)`.
  4. Update the docstrings of `_walk_plan_lifecycle_history`, `check_lifecycle_transitions`, and `check_lifecycle_transition_coverage` to reflect `artifact_meta.history` as the primary reader with inline fallback for unmigrated plans. Update the `recovery` text in `check_lifecycle_transition_coverage` from `"order history entries across distinct dates or wait for spec 45xew-rij49 4.2 per-artifact seq"` to `"order legacy history entries across distinct dates or record transitions via aw set (which assigns monotonic per-artifact seq)"`.
  - Depends on: E-01
  - Expected outcome: `check_lifecycle_transitions` and `check_lifecycle_transition_coverage` evaluate schema-2 pending plans from `artifact_meta.history`, report `check.lifecycle-transition-invalid` on unauthorized terminal transitions and replay-rejected illegal transitions in `.aw/records/meta/<id6>.jsonl`, keep legacy inline fixtures working unchanged, and return zero false positives on the current repository via `aw check plans`.
  - Execution state: pending

### Task group 3: Add schema-2 outcome tests and update backward-edge fixture

- [ ] E-03 Add schema-2 log-backed tests in `tests/test_history_order.py` and `tests/test_lifecycle_gate_coverage.py`, and migrate the Case 4 fixture in `tests/test_ipd_lifecycle_backward_edges.py` onto `.aw/records/meta/wk0001.jsonl`.
  1. In `tests/test_history_order.py` (inside `ArtifactMetaHistoryMigrationTests`), add end-to-end schema-2 tests for `check_lifecycle_transitions` covering:
     - A valid same-Coordinated Universal Time (UTC)-date schema-2 pending plan (`create(draft)` plus `to-review`, `reviewed`, and `approved` transitions in `.aw/records/meta/<id6>.jsonl`, with no inline `## Workflow history`) returning `[]`.
     - An unauthorized terminal transition in a schema-2 meta log (`approved -> executed` with `actor={"tool": "aw set"}`) yielding `check.lifecycle-transition-invalid` naming `unauthorized terminal transition`.
     - A tampered schema-2 meta log whose replay rejects an illegal transition (`executed -> approved` or `draft -> executed`) yielding `check.lifecycle-transition-invalid`.
     - A migrated schema-2 meta log (`checkpoint` plus cross-day illegal `legacy` history `reviewed -> executed -> draft`) yielding `check.lifecycle-transition-invalid` naming `'executed' -> 'draft'`.
     - Single-owner authority (`spec 45xew-rij49` AC-1): monkeypatching `artifact_meta.history` on a schema-2 pending plan causes `check_lifecycle_transitions` to follow the monkeypatched event stream, and appending a bogus inline `## Workflow history` section to a valid log-backed schema-2 plan is ignored.
  2. In `tests/test_lifecycle_gate_coverage.py`, keep all six existing legacy inline tests unchanged and add two schema-2 log-backed tests:
     - Same-UTC-date structured schema-2 transitions (`draft -> to-review -> reviewed -> approved` via `create` plus `transition` events in `.aw/records/meta/<id6>.jsonl`) produce `[]` from both `check_lifecycle_transition_coverage` and `check_lifecycle_transitions`.
     - Migrated schema-2 plan whose `.aw/records/meta/<id6>.jsonl` contains `checkpoint` plus same-date collapsed `legacy` (`source="history"`) entries (`draft`, `to-review`, `reviewed`, `approved` on `2026-09-02`) and no post-cutover transitions produces one advisory `check.lifecycle-transition-unvalidated` (`info`) finding naming all four statuses and `2026-09-02`, while `check_lifecycle_transitions` returns `[]`.
  3. In `tests/test_ipd_lifecycle_backward_edges.py` (`test_case_4_controls_unenumerated_backward_edges_still_refused`), replace the legacy inline `## Workflow history` append on `self.plan_path` with a schema-2 `.aw/records/meta/wk0001.jsonl` log preserving all existing `RecordBuilder` `checkpoint` fields (including `scope_paths`, with `status: "approved"`) plus `legacy` `source: "history"` lines recording `2026-08-30 approved`, `2026-08-29 executed`, and `2026-08-28 reviewed` (for example by rebuilding `wk0001` via `RecordBuilder` or updating the existing `checkpoint` record) and matching mirror `status: approved` in `self.plan_path`, commit both files in the temporary repository, and assert that `aw commit wk0001` exits `1` naming `check.lifecycle-transition-invalid`.
  - Depends on: E-01, E-02
  - Expected outcome: All targeted lifecycle, coverage, backward-edge, scaffold clock, and single-owner test modules pass with `0` failures.
  - Execution state: pending

### Task group 4: Repository verification, leak scan, and path-scoped commit

- [ ] E-04 Run targeted tests, repository checks, corpus lint, bare full test suite, leak scan, and commit the five declared `Scope-Paths` via `aw commit 35meb-cuc37`.
  1. Run targeted pytest modules: `python3 -m pytest tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py tests/test_scaffold_history_clock.py tests/test_metadata_single_owner.py -vv`.
  2. Run `aw check plans` and `aw ipd lint --all`, and verify both exit `0`.
  3. Run the bare repository test suite: `python3 -m pytest` (must not pass `-n0`, must not pass an extra `-q`, and must not pass `-p no:randomly`).
  4. Run `aw sanitize --agent` and verify `"outcome": "clean"` and `"findings": 0`.
  5. Commit only the five declared `scope_paths` via `aw commit 35meb-cuc37 -- agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py`, verify `git show --stat --oneline -1` lists only those five files, and verify `git status --short -- agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py` is empty (without touching the in-progress plan file or any un-owned edits in a shared checkout).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Targeted and full bare pytest runs pass with `0` failures, `aw check plans` and `aw ipd lint --all` exit `0`, `aw sanitize --agent` reports clean, and only the five declared files are committed via `aw commit 35meb-cuc37`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Specification `45xew-rij49` AC-1 and C5 make `agent_workflows/artifact_meta.py` the sole metadata and history reader; post-cutover schema-2 records store history in `.aw/records/meta/<id6>.jsonl` and have no inline `## Workflow history` section.
- `agent_workflows/artifact_meta.py::history` returns log events ordered by `seq ASC`, raises `ValueError("invalid record <id6>: <defect>")` when replay marks a log invalid (such as `illegal-transition:` or `transition-from-mismatch:`), and returns `[]` (or `source == "review-file"` review rows only) for unmigrated legacy records without a metadata log.
- `agent_workflows/check_engine.py` decorates metadata-backed checks with `@_with_scan_once` (combining `artifact_meta.scan_once()`, `artifact_meta.ephemeral_if_uninitialized()`, and `selectors.scan_once()`) and resolves the per-repo context with `_meta_context_for_repo(repo_root)` (see `check_engine._item_close_date`).
- Behavioral tests must verify observable outputs, exit codes, and side effects, and must not inspect source code with `inspect`, `ast`, regex, or line counting.
- Run the full repository test suite bare via `python3 -m pytest` (never `-n0`, never an extra `-q`, and never `-p no:randomly`), and commit exclusively through `aw commit`.

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `agent_workflows/check_engine.py::check_lifecycle_transitions` and `check_lifecycle_transition_coverage` read raw file text via `p.read_text()` and call `_walk_plan_lifecycle_history(p, text)` -> `ipd_lifecycle._plan_status_event_groups(text)` -> `artifact_meta.history_record_blocks(text)`. On every schema-2 pending plan (which has no inline `## Workflow history` section), `_plan_status_event_groups(text)` returns `[]`, so both checks silently validate `0` transitions at `HEAD`. | `agent_workflows/check_engine.py::_walk_plan_lifecycle_history`, `check_lifecycle_transitions`, `check_lifecycle_transition_coverage`, and `agent_workflows/ipd_lifecycle.py::_plan_status_event_groups`. |
| F-02 | Post-cutover schema-2 plan logs (`.aw/records/meta/<id6>.jsonl`) contain `create` and `transition` events with monotonic `seq` ordering and structured `actor` mappings (such as `{"tool": "aw set"}`), whereas migrated logs contain `checkpoint` plus `legacy` events with `source == "history"` (in original file order, often newest-first) and `source == "sidecar"` (which must be ignored by inline-history grouping). | Inspection of `.aw/records/meta/57gus-has81.jsonl`, `.aw/records/meta/69nih-xed58.jsonl`, `.aw/records/meta/24rin-mum75.jsonl`, and distinct `(source, has_line, ordering_confidence)` tuples across `.aw/records/meta/*.jsonl`. |
| F-03 | `agent_workflows/artifact_meta.py::replay` validates `transition` edges via `validate_transition_edge` without passing `actor`. As a result: (a) an unauthorized terminal `transition` (`approved -> executed` with `actor={"tool": "aw set"}`) passes replay and is returned by `artifact_meta.history`, where `_walk_plan_lifecycle_history` must reject it via `validate_transition(..., actor=...)`; and (b) a tampered `transition` rejected by replay (`illegal-transition:` or `transition-from-mismatch:`) causes `artifact_meta.history` to raise `ValueError("invalid record <id6>: ...")`, which `_walk_plan_lifecycle_history` must surface as `check.lifecycle-transition-invalid`. | `agent_workflows/artifact_meta.py::validate_transition_edge`, `replay`, `_load_sources`, and `history`. |
| F-04 | Gap 1a and Gap 2 of backlog item `74joy-med21` are already resolved at `HEAD`: executed plan `52xoq-bah65` (Order 248, commit `05aac536d`, 2026-11-24) deleted `attention_contract.HISTORY_RECORD_RE` and retargeted all active callers (`ipd_lifecycle.py`, `plan_readiness.py`, `record_history.py`, `specs.py`; `migrations/m0001_convert.py` had no surviving reference) onto `artifact_meta.is_history_record` and `artifact_meta.history_record_date`; executed commit `9c39ef513` (2026-11-25) moved `ipd_lifecycle._plan_status_event_groups` onto `artifact_meta.history_record_blocks`; and executed plans `99vep-riv91` (2026-11-25) and `45mih-hop53` (cutover, 2026-12-03) have completed. | `git show --stat 05aac536d`, `git show --stat 9c39ef513`, `aw show 52xoq-bah65 --format json`, `aw show 99vep-riv91 --format json`, and `git grep -n "HISTORY_RECORD_RE" -- agent_workflows/ tests/` (matching only `artifact_meta._HISTORY_RECORD_RE`). |
| F-05 | `tests/test_ipd_lifecycle_backward_edges.py::IpdLifecycleBackwardEdgesTest::test_case_4_controls_unenumerated_backward_edges_still_refused` creates a schema-2 plan `wk0001` via `RecordBuilder` and then appends a legacy `## Workflow history` section to `self.plan_path` because `check_lifecycle_transitions` still parsed inline text. Once `check_lifecycle_transitions` reads `artifact_meta.history` for log-backed plans, Case 4 must record the illegal `reviewed -> executed -> approved` history in `.aw/records/meta/wk0001.jsonl` instead of inline markdown. | `tests/test_ipd_lifecycle_backward_edges.py::IpdLifecycleBackwardEdgesTest::test_case_4_controls_unenumerated_backward_edges_still_refused`. |

## Proposed changes (ordered, validatable)

### Lifecycle history resolution flow across check_engine, artifact_meta, and ipd_lifecycle

```mermaid
flowchart TD
    CALLERS["check_engine.check_lifecycle_transitions / check_lifecycle_transition_coverage"]
    WALK["check_engine._walk_plan_lifecycle_history(plan_path, text, repo_root, project_context)"]
    HAS_ID{"Resolved id6 and repo or context present?"}
    HIST["artifact_meta.history(id6, project_context=ctx)"]
    REPLAY_ERR{"ValueError with illegal-transition or transition-from-mismatch?"}
    DRIFT_ERR["Emit check.lifecycle-transition-invalid drift"]
    HAS_LOG{"Events contain non-review-file log entry?"}
    FROM_HIST["ipd_lifecycle._plan_status_event_groups_from_history(events)"]
    INLINE["ipd_lifecycle._plan_status_event_groups(text)"]
    GROUP_BLOCKS["ipd_lifecycle._group_inline_history_blocks(blocks)"]
    VALIDATE["Walk groups via ipd_lifecycle.validate_transition(prev, status, actor=actor)"]

    CALLERS --> WALK --> HAS_ID
    HAS_ID -->|"Yes"| HIST
    HAS_ID -->|"No"| INLINE
    HIST -->|"Raises ValueError"| REPLAY_ERR
    REPLAY_ERR -->|"Yes"| DRIFT_ERR
    REPLAY_ERR -->|"No"| INLINE
    HIST -->|"Returns events"| HAS_LOG
    HAS_LOG -->|"Yes"| FROM_HIST
    HAS_LOG -->|"No"| INLINE
    FROM_HIST -.->|"reuses for legacy history lines"| GROUP_BLOCKS
    INLINE -.->|"reuses for inline blocks"| GROUP_BLOCKS
    FROM_HIST -->|"legacy_groups + seq-ordered structured_groups"| VALIDATE
    INLINE -->|"inline date groups"| VALIDATE
```

### Ordered changes

1. `E-01` (`agent_workflows/ipd_lifecycle.py`, `tests/test_history_order.py`): Refactor inline block-direction and date grouping into `_group_inline_history_blocks`, add `_history_event_actor_label`, `_history_event_day`, and `_plan_status_event_groups_from_history` to convert `artifact_meta.history` event streams into ordered status-event groups, and cover all event shapes in `tests/test_history_order.py`.
2. `E-02` (`agent_workflows/check_engine.py`): Decorate `check_lifecycle_transitions` and `check_lifecycle_transition_coverage` with `@_with_scan_once`, pass `_meta_context_for_repo(repo_root)` into `_walk_plan_lifecycle_history`, route log-backed plans through `artifact_meta.history` and `_plan_status_event_groups_from_history` (surfacing replay-rejected `illegal-transition:` / `transition-from-mismatch:` errors as `check.lifecycle-transition-invalid`), and keep the inline fallback strictly for unmigrated plans without log events.
3. `E-03` (`tests/test_history_order.py`, `tests/test_lifecycle_gate_coverage.py`, `tests/test_ipd_lifecycle_backward_edges.py`): Add end-to-end schema-2 tests for `check_lifecycle_transitions` and `check_lifecycle_transition_coverage` (including AC-1 monkeypatch authority, unauthorized terminal actor, replay-rejected illegal transition, migrated collapsed legacy coverage, and same-day `seq`-ordered transitions), and update Case 4 in `tests/test_ipd_lifecycle_backward_edges.py` to write its illegal history into `.aw/records/meta/wk0001.jsonl`.
4. `E-04` (verification and commit): Run targeted pytest modules (including `tests/test_scaffold_history_clock.py` and `tests/test_metadata_single_owner.py`), `aw check plans`, `aw ipd lint --all`, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit only the five declared `Scope-Paths` via `aw commit 35meb-cuc37`.

## Deferred / out of scope (with reason)

- Updating Order 11 Set `metastore` plans (`52xoq-bah65`, `99vep-riv91`) or deleting `attention_contract.HISTORY_RECORD_RE` and retargeting its five callers (`ipd_lifecycle.py`, `plan_readiness.py`, `record_history.py`, `specs.py`, `migrations/m0001_convert.py`): already completed in executed commits `05aac536d` and `9c39ef513` before this plan was authored (F-04).
  - Carrier-Declined: zero `HISTORY_RECORD_RE` references survive outside `agent_workflows/artifact_meta.py` at `HEAD`, and Set `metastore` is fully executed.
- Modifying `agent_workflows/ipd_lifecycle.py::_plan_status_events` or `derive_plan_status`: neither function is called by `check_engine`, `tests/test_history_order.py::DerivationIsUnchangedTests` already reads schema-2 logs via `_derive_plan_from_log`, and backlog item `74joy-med21` scopes specifically to `_plan_status_event_groups`, `check_lifecycle_transitions`, and `check_lifecycle_transition_coverage`.
  - Carrier-Declined: out of scope for `74joy-med21` and already covered by the existing derivation regression guard.
- Widening `agent_workflows/ipd_lifecycle.py::_FINALIZE_ACTORS`: `check_lifecycle_transitions` is scoped to `pending/` plans, and changing terminal actor authorization policy is outside the history-source migration requested by `74joy-med21`.
  - Carrier-Declined: preserves the existing `validate_transition` authority contract without policy drift.

## Scope check

- Over-scope: none. Only the two directly affected production modules (`agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`) and three directly relevant test modules (`tests/test_history_order.py`, `tests/test_lifecycle_gate_coverage.py`, `tests/test_ipd_lifecycle_backward_edges.py`) are modified.
- Under-scope: none. Every active part of `74joy-med21` not already completed by executed Set `metastore` commits (`05aac536d`, `9c39ef513`) is covered by `E-01` through `E-04`.

## Required tests / validation

- Unit and end-to-end history ordering tests: `python3 -m pytest tests/test_history_order.py -vv` (`V-01`, `V-03`).
- Lifecycle coverage and backward-edge regression tests: `python3 -m pytest tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py -vv` (`V-02`, `V-03`).
- Combined targeted suite including scaffold clock parity and single-owner metadata proof: `python3 -m pytest tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py tests/test_scaffold_history_clock.py tests/test_metadata_single_owner.py -vv` (`V-04`).
- Live repository plan check (`aw check plans`), corpus lint (`aw ipd lint --all`), bare repository test suite (`python3 -m pytest`, without `-n0`, extra `-q`, or `-p no:randomly`), and leak scan (`aw sanitize --agent`) (`V-04`).

## Spec / documentation sync

Not applicable. Specification `45xew-rij49` AC-1 and Section 4.2 already establish `artifact_meta.history` and per-artifact monotonic `seq` as the authoritative history store; this plan aligns two existing working-tree checkers with that specification without changing user-facing Command-Line Interface (CLI) flags, rule identifiers, or record formats.

## Open questions

None. Backlog item `74joy-med21` and specification `45xew-rij49` AC-1 / Section 4.2 settle every requirement: move `check_lifecycle_transitions`, `check_lifecycle_transition_coverage`, and `ipd_lifecycle` status-event grouping onto `artifact_meta.history` while keeping the legacy inline fallback for unmigrated plans. All `HISTORY_RECORD_RE` callers and Set `metastore` Order 11 plans (`52xoq-bah65`, `99vep-riv91`) are already complete at `HEAD` (F-04). No unresolved scope, contract, or human decision remains.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `git diff agent_workflows/ipd_lifecycle.py tests/test_history_order.py` confirming `_group_inline_history_blocks`, `_history_event_actor_label`, `_history_event_day`, and `_plan_status_event_groups_from_history` are implemented as specified (ignoring `source == "sidecar"`, respecting `seq` order for structured `create`/`transition` events, handling `checkpoint` without duplicating legacy status, seeding `from_status` after an `ordered=False` legacy group, and supporting `payload.line`), plus pasted `python3 -m pytest tests/test_history_order.py -vv` summary showing every collected test passes (re-derived at execution time, `0` failures, `0` errors).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `git diff agent_workflows/check_engine.py` confirming `@_with_scan_once` decorates both `check_lifecycle_transitions` and `check_lifecycle_transition_coverage`, `_walk_plan_lifecycle_history` reads `artifact_meta.history` via `_meta_context_for_repo(repo_root)`, replay-rejected `illegal-transition:` / `transition-from-mismatch:` `ValueError` exceptions emit `check.lifecycle-transition-invalid`, log-backed plans never fall back to inline `## Workflow history`, and unmigrated plans retain inline fallback; plus pasted output of `aw check plans` exiting `0` on the repository.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `git diff tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py` confirming all required schema-2 transition, coverage, AC-1 monkeypatch, unauthorized-terminal, replay-rejection, and backward-edge meta-log tests are present, plus pasted `python3 -m pytest tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py -vv` summary showing every collected test passes (re-derived at execution time, `0` failures, `0` errors).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted outputs of: (1) `python3 -m pytest tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py tests/test_scaffold_history_clock.py tests/test_metadata_single_owner.py -vv` showing every collected test passes (re-derived at execution time, `0` failures, `0` errors); (2) `aw check plans` and `aw ipd lint --all` exiting `0`; (3) the final summary line of bare `python3 -m pytest` showing `0` failures and `0` errors; (4) `aw sanitize --agent` showing `"outcome": "clean"` and `"findings": 0`; and (5) `aw commit 35meb-cuc37 -- agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py` commit hash, `git show --stat --oneline -1` confirming only the five declared `scope_paths` were committed, and empty `git status --short -- agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py tests/test_history_order.py tests/test_lifecycle_gate_coverage.py tests/test_ipd_lifecycle_backward_edges.py`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/35meb-cuc37.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/35meb-cuc37.jsonl`): `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_history_order.py`, `tests/test_lifecycle_gate_coverage.py`, and `tests/test_ipd_lifecycle_backward_edges.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying every diff, pytest run, `aw check plans`, corpus lint, leak scan, and commit into `V-01` through `V-04`; never claim passing tests or clean checks from memory.

Commits: commit only scoped changes through `aw commit 35meb-cuc37 -- <paths>`; never push, never tag.

Lifecycle: run `aw ipd begin 35meb-cuc37 --actor <actor>` before editing any scoped file when executing outside a managed runner. Under a managed runner, the runner owns the terminal `aw ipd finalize` transaction; outside a managed runner, complete the terminal transition as a post-gate step via `aw ipd finalize 35meb-cuc37 --actor <actor> --message <summary> --apply` after `E-01` through `E-04` are `performed`, `V-01` through `V-04` are `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `.aw/records/plans/executed/`).

---
id: 87qas-dah17
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/87qas-dah17.jsonl; use `aw show 87qas-dah17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Surface discharged artifact gates in aw attention and runner reports

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete graduated backlog item `20voc-xoc18` (`.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md`) by surfacing discharged artifact gates in `aw attention` (`agent_workflows/attention.py`) across human, table, JSON, and `--agent` outputs without mutating repository files, adding report-only runner follow-up notices in `agent_workflows/runner_shared.py` when an executed plan (identified by its six-character or ten-character artifact identifier, `id6`/`id10`) discharges `Gate-Kind: artifact` backlog items (preserving the rule that `blocked` items require explicit human disposition and evidence before closing), adding the consolidated `CHANGELOG.md` entry for Set `multifrombk`, and performing whole-Set validation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Discharged artifact gate visibility in `aw attention`

- [x] E-01 Add read-only discharged artifact gate detection (`Item.gate_discharged`, `_annotate_discharged_gates`, `SCHEMA_VERSION = 8`) in `agent_workflows/attention.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/attention.py` appends optional `gate_discharged: Optional[Dict[str, str]] = None` to `Item`, bumps `SCHEMA_VERSION` from `7` to `8` (keeping `MAPPING_VERSION = 1` unchanged), emits `"gate_discharged"` in `_item_dict` (used by `--check --json` and `CommandResult.data["items"]`) and `render_json` (used by `--format json` and `--json`), emits scalar `Evidence(key="discharged-gates", value=discharged_count)` in `_run_with_scan_once`'s `if ctx.is_agent:` branch when `discharged_count > 0`, and invokes `_annotate_discharged_gates(items, repo_root=..., meta_ctx=...)` inside both `scan()` and `_scan_db_first()` (ensuring parity across direct callers and the CLI `use_db_first` path). For every `blocked` backlog item or `deferred` specification whose `gate` carries `kind == "artifact"`, `_annotate_discharged_gates` extracts the target artifact ID (`_extract_gate_target_id`), resolves it (preferring the already-scanned item map, falling back to O(1) `artifact_meta.read(target_id, project_context=ctx)`, and falling back to `check_engine.resolve_gate_ref(repo_root, "artifact", target_id, index=dep_index)` with a lazily built index when metadata logs are absent), checks `attention_contract.class_of(target_tree, target_status) == attention_contract.DONE` (covering `executed` plans, `implemented` specs, `done` backlog items, `shipped` releases, and `reference` research), and populates `gate_discharged = {"target_id": <id>, "target_type": <tree>, "target_status": <status>}` without modifying any file or emitting a blocking `aw attention --check` drift violation.
  - Execution state: performed

- [x] E-02 Render discharged artifact gates distinctly from active blockers across compact row, uncolored board, and table views in `agent_workflows/attention.py`.
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/attention.py`, `_render_item_row` (both `colored=True` and `colored=False`), `_render_table_row`, `render_table`, and `render_board` distinguish items carrying `it.gate_discharged` from active blockers: each discharged item displays `[gate-discharged: <target_id> (<target_status>)]` (styled in bold amber `214` when colored, plain text when uncolored, and never suppressed by `_shared_gate_ref` / `gate_in_header` hoisting), preserves `[gate artifact: <ref>]` on uncolored output for existing machine readers, and appends a legend entry explaining `[gate-discharged: ...]` with the explicit remediation verbs (`aw backlog set <id> --status open` or `--status done --evidence <path>`) in `render_table` whenever `legend` is enabled and any visible item has `gate_discharged` (and in uncolored `render_board` when `legend=True` is explicitly passed, preserving the default `legend=False` on `--no-color` CLI output).
  - Execution state: performed

### Task group 2: Runner discharged-gate reporting, tests, changelog, and whole-Set validation

- [x] E-03 Add read-only discharged `Gate-Ref` backlog-item detection and reporting on plan execution in `agent_workflows/runner_shared.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines `find_discharged_gate_backlog_items(repo: Path, plan_id6: str) -> list[dict[str, str]]`, `report_discharged_gate_backlog_items(run_dir: Path, state: dict[str, Any], item: dict[str, Any], repo: Path, *, executed_plan_path: str | None = None) -> list[dict[str, str]]`, and `render_discharged_gate_notes(state: Mapping[str, Any]) -> list[str]`. Strictly AFTER a plan lands as `executed` on `main` (in `execute_item_core` at the post-land `if disposition == "executed":` site covering isolated merged, non-isolated finalized, and self-executed plans, and in `dispatch_orchestrator_item` after `retire_orchestrator` succeeds, regardless of whether `From-Backlog` is set, and never pre-merge inside `process_backlog_close`), the runner checks for `blocked` backlog items carrying `Gate-Kind: artifact` whose `Gate-Ref` targets that executed plan's ID, records them under `item["discharged_gate_backlog_items"]` (persisted via `save_state` and idempotent per item), appends a `"discharged-gate-backlog-items"` event via `append_jsonl` to `events.jsonl`, prints a concise console notice naming both explicit remediation commands using a repo-relative or logical `.aw/records/...` evidence path (`_to_logical_record_evidence`, never leaking absolute host paths), and renders an optional `## Discharged Artifact Gates` section in `execution-report.md` via `write_report` (returning `[]` when none exist so unaffected reports remain byte-identical). Blocked backlog items are never mutated automatically.
  - Execution state: performed

- [x] E-04 Update `SCHEMA_VERSION` test pins (`tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`) and add behavioral tests in `tests/test_discharged_gate_visibility_and_runner.py`.
  - Depends on: E-02, E-03
  - Expected outcome: The `schema_version` assertions in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py` are updated from `7` to `8`. `tests/test_discharged_gate_visibility_and_runner.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) verifies: (1) a `blocked` backlog item with `Gate-Kind: artifact` pointing to an `executed` plan (and a `deferred` spec pointing to an `implemented` spec or `done` backlog item) produces identical `Item.gate_discharged` on `scan()` and `_scan_db_first()`, renders `[gate-discharged: ...]` across `_render_item_row` (colored and uncolored), uncolored `render_board`, and `render_table` (with legend on `render_table` and explicit `legend=True` on `render_board`), emits `"gate_discharged"` and `"schema_version": 8` on `--format json` and `--json`, emits `"gate_discharged"` in `data["items"]` on `--check --json`, emits `"schema": "aw.agent/v1"` with `"discharged-gates"` evidence on `--agent` / `--agent --verbose`, passes `aw attention --check` with exit 0, and leaves repository files completely unmodified (working tree clean); (2) an active blocker pointing to a `pending` plan or `open` backlog item (or a `parked`/`superseded` target) is NOT marked `gate_discharged`; (3) shared-gate groups of two or more discharged items still show `[gate-discharged: ...]` despite header hoisting; and (4) executing a plan in the runner detects and reports `blocked` backlog items pointing at that plan in `events.jsonl`, console output, and `execution-report.md` (using repo-relative/logical evidence paths with zero absolute host paths and zero mutation of the `blocked` item) across both `oc` and `agy` drivers, while failed/unmerged executions and unaffected runs emit no `"discharged-gate-backlog-items"` event and keep `execution-report.md` free of the section.
  - Execution state: performed

- [x] E-05 Add one consolidated user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (zero em or en dashes), run whole-Set validation across all three Set `multifrombk` test suites and full repository gates, and commit scoped paths via `aw commit 87qas-dah17`.
  - Depends on: E-04
  - Expected outcome: `CHANGELOG.md` documents multi-ID `- From-Backlog:` support across plans, CLI verbs, checkers, and runner backlog close, plus discharged artifact gate visibility in `aw attention` and runner reports under `## 2.0.0 (pending)` with zero em or en dashes. Whole-Set targeted tests (`tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_gate_ref_resolution.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`), bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass, and `aw commit 87qas-dah17` commits only declared `Scope-Paths`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Additive `SCHEMA_VERSION` bump precedent (`agent_workflows/attention.py`)**: Every prior additive `Item` field (`review_stale` at v5, `attended`/`attended_waiting_on` at v6, `plan_role` at v7) bumped `attention.SCHEMA_VERSION` while leaving `MAPPING_VERSION = 1` unchanged so machine consumers can distinguish an absent condition from a pre-feature producer. Existing tests pinning `7` live in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py`.
- **Two scan paths in `agent_workflows/attention.py`**: `attention.py` constructs `Item` lists in both `scan()` and `_scan_db_first()` (invoked by `_run_with_scan_once` when `use_db_first` is true). Running `_annotate_discharged_gates` inside both `scan()` and `_scan_db_first()` guarantees direct-caller and CLI parity, and reading target metadata via `artifact_meta.read` when a terminal target is absent from the narrowed item list avoids a second full-tree walk.
- **Discharged gate definition aligned with `attention_contract.class_of`**: `attention_contract.class_of` maps `plans/executed`, `specs/implemented`, `backlog/done`, `releases/shipped`, `prompts/executed`, and `research/reference` to `attention_contract.DONE`, while `superseded`, `not-executed`, and `parked` map to `attention_contract.PARKED`. Checking `class_of(...) == A.DONE` matches backlog item `20voc-xoc18` Desired Outcome #2 ("terminal done state (`executed`, `implemented`, or `done`)") exactly.
- **Fail-closed disposition of `blocked` backlog items (`agent_workflows/check_engine.py`, `DECISIONS.md`)**: `check_engine.check_gate_ref_discharged` documents that a discharged gate needs explicit human disposition (unblock, repoint, or close with evidence). Auto-unblocking `blocked -> open` when a sibling plan executes risks queueing already-fixed work for re-planning on the next autonomous run, whereas report-only notices surface both explicit remedies (`--status open` and `--status done --evidence <path>`) without silent mutation.
- **Optional `execution-report.md` sections (`agent_workflows/runner_shared.py::write_report`)**: Shared helpers such as `render_transient_dependency_waits` and `render_zero_work_notes` return `[]` when nothing applies so unaffected reports stay byte-identical across all hosts.
- **Technical writing and dash rule (`GEMINI.md` Rule 3)**, **Behavioral tests only (`GEMINI.md` Rule 6)**, and **Symbol citations (`IPD-C801`)**: Use plain hyphens in `CHANGELOG.md` and UI strings, use `RecordBuilder` with zero `inspect`/`ast`, and cite symbols rather than bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Attention item model and schema (`agent_workflows/attention.py::Item`, `SCHEMA_VERSION`, `scan`, `_scan_db_first`, `_run_with_scan_once`, `render_json`) | `Item` carries `gate: Optional[Dict[str, str]]` only; neither `scan()` nor `_scan_db_first()` resolves whether a `Gate-Kind: artifact` target has already reached a terminal `DONE` status. | Append `gate_discharged: Optional[Dict[str, str]] = None` to `Item`, bump `SCHEMA_VERSION` to `8`, populate via `_annotate_discharged_gates` in both `scan()` and `_scan_db_first()`, emit `"gate_discharged"` in `_item_dict`/`render_json`, and emit `Evidence(key="discharged-gates", value=...)` on `--agent`. |
| F-02 | Attention human and table renderers (`agent_workflows/attention.py::_render_item_row`, `_render_table_row`, `render_table`, `render_board`) | Renders `[gate artifact: <ref>]` identically whether the target plan is `pending` or `executed`, `_shared_gate_ref` hoists repeated refs into the header, and `render_board`'s legend block sits behind an unreachable `if colored and legend:` guard. | Render `[gate-discharged: <target_id> (<target_status>)]` on `_render_item_row` (colored and uncolored) and `_render_table_row` without allowing `gate_in_header` hoisting to hide the discharged marker, and append a legend line in `render_table` (and uncolored `render_board` when `legend=True` is explicitly passed). |
| F-03 | Runner discharged-gate follow-up (`agent_workflows/runner_shared.py::execute_item_core`, `dispatch_orchestrator_item`, `write_report`) | When a plan finishes `executed`, the runner evaluates only `From-Backlog` links and never surfaces `blocked` backlog items whose `Gate-Kind: artifact` / `Gate-Ref` targets that executed plan. | Add `find_discharged_gate_backlog_items`, `report_discharged_gate_backlog_items`, and `render_discharged_gate_notes` and invoke them post-land in `execute_item_core` and `dispatch_orchestrator_item` (never pre-merge inside `process_backlog_close`) to report discharged `Gate-Ref` backlog items in `events.jsonl`, console output, and `execution-report.md` with repo-relative/logical evidence paths and without mutating blocked records. |
| F-04 | Pinned `SCHEMA_VERSION = 7` tests (`tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`) | Three test files hardcode `schema_version == 7`. | Update those assertions to `8` and add behavioral tests in `tests/test_discharged_gate_visibility_and_runner.py`. |

## Proposed changes (ordered, validatable)

### Discharged artifact gate detection and rendering flow

The flowchart below shows how `aw attention` and `runner_shared` detect and surface discharged artifact gates without mutating repository records. The numbered sections and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["Item with native_status blocked (backlog) or deferred (spec)"] --> B{"gate.kind == 'artifact'?"}
    B -->|No| C["Render as ordinary active gate"]
    B -->|Yes| D["Resolve gate.ref target via in-memory items, artifact_meta.read, or resolve_gate_ref"]
    D --> E{"Target resolves with class_of(type, status) == DONE?"}
    E -->|No| C
    E -->|Yes| F["Annotate Item.gate_discharged = {target_id, target_type, target_status} (read-only)"]
    F --> G["aw attention: show [gate-discharged: id (status)] in compact/table/JSON v8 and discharged-gates evidence on --agent"]
    H["Runner lands executed plan P on main (execute_item_core or dispatch_orchestrator_item)"] --> I["find_discharged_gate_backlog_items(repo, P.id6)"]
    I --> J{"Any blocked backlog items target P?"}
    J -->|No| K["No discharged-gate section in execution-report.md"]
    J -->|Yes| L["Emit discharged-gate-backlog-items event, print open/done commands, add report section (no file mutation)"]
```

### Detailed changes

1. **Read-only discharged gate annotation in `agent_workflows/attention.py` (`E-01`)**:
   - Bump `SCHEMA_VERSION = 8` with a comment documenting the additive `gate_discharged` field; leave `MAPPING_VERSION = 1`.
   - Append `gate_discharged: Optional[Dict[str, str]] = None` as the last field on `Item`.
   - Emit `"gate_discharged": it.gate_discharged` in `_item_dict` (used by `--check --json` and `CommandResult.data["items"]`) and `render_json` (used by `--format json` and `--json`).
   - In `_run_with_scan_once`'s `if ctx.is_agent:` branch (beside `attended-plans` and `attended-waiting-on`), compute `discharged_count = sum(1 for it in items if it.gate_discharged)` and append `Evidence(key="discharged-gates", value=discharged_count)` when `discharged_count > 0` so compact `--agent` and `--agent --verbose` `aw.agent/v1` records surface discharged gates without inflating findings or altering exit code.
   - Implement `_extract_gate_target_id(ref: str) -> Optional[str]` (reusing `core.is_valid_artifact_id`, `_naming.identity_parts`, and `_ID6_IN_NAME_RE`, matching `_extract_dependency_id6s`).
   - Implement `_annotate_discharged_gates(items: List[Item], *, repo_root: Path, meta_ctx: Any = None) -> List[Item]`:
     - Build `by_id: Dict[str, Tuple[str, str]]` mapping `it.id -> (it.tree, it.native_status)` from `items` (skipping empty IDs).
     - Cache additional `artifact_meta.read(target_id, project_context=ctx)` lookups in a local dict so repeated references to the same target read at most once, and build `dep_index = _ce.build_dependency_index(repo_root)` lazily at most once only when a lookup must fall back to `check_engine.resolve_gate_ref`.
     - For each item `it` where `it.gate` is a dict with `it.gate.get("kind") == "artifact"` and `((it.tree == "backlog" and it.native_status == "blocked") or (it.tree == "specs" and it.native_status == "deferred"))`:
       - Extract `target_id` from `it.gate.get("ref", "")`. If `target_id` is None, leave `gate_discharged=None`.
       - Look up `(target_tree, target_status)` in `by_id`; if absent, look up via `artifact_meta.read(target_id, project_context=ctx)` (deriving `target_tree` via `{v: k for k, v in _TREE_TO_META_TYPE.items()}` and normalizing `st.status` for plans/research/prompts if needed), falling back to `_ce.resolve_gate_ref(repo_root, "artifact", target_id, index=dep_index)` (passing extracted `target_id`, never a raw path, so `resolve_gate_ref` takes `route="id6"` and populates `record_type` and `status`) if the repo has no metadata logs yet.
       - Call `A.class_of(target_tree, target_status)` inside a `try/except`; when it equals `A.DONE`, replace `it` with `it._replace(gate_discharged={"target_id": target_id, "target_type": target_tree, "target_status": target_status})`.
     - Call `_annotate_discharged_gates` inside BOTH `scan()` (alongside `_annotate_attended_orchestrators`) and `_scan_db_first()` (right before `sort_items(items)`, passing `meta_ctx`) so direct callers and the CLI `use_db_first` path always agree.

2. **Distinct rendering across `aw attention` views (`E-02`)**:
   - Add helper `_format_discharged_gate_badge(it: Item, term: T.Term, colored: bool) -> str`:
     - Returns `""` when `not it.gate_discharged`.
     - Formats `f"[gate-discharged: {A.escape_detail(gd['target_id'])} ({A.escape_detail(gd['target_status'])})]"` (styled with `term.color256(badge, 214, bold=True)` when `colored=True`, plain text when `colored=False`).
   - In `_render_item_row`:
     - Colored branch: always append `"  " + badge` when `it.gate_discharged` is set (even if `gate_in_header=True`), so header hoisting never hides discharged status.
     - Uncolored branch: append `"  " + badge` alongside the existing `[gate <kind>: <ref>]` suffix so both existing parsers and new discharged-gate consumers see complete information.
   - In `_render_table_row`: append `"  " + badge` whenever `it.gate_discharged` is set (even if `gate_in_header=True`).
   - In `render_table`: when `legend` is enabled and `any(it.gate_discharged for it in visible)`, append a concise legend line right after the `waits-attended` legend check:
     `legend: [gate-discharged: ...] artifact gate target is done (aw backlog set <id> --status open | --status done --evidence <path>)`.
   - In `render_board` (the uncolored path when `not colored and columns is None`): preserve `legend=False` default on uncolored CLI (`--no-color`) so machine readers stay unchanged, and when `legend` is explicitly `True` and `any(it.gate_discharged for it in visible)`, append that same discharged-gate legend line outside the unreachable `if colored and legend:` guard.

3. **Report-only runner discharged-gate follow-up (`E-03`)**:
   - In `agent_workflows/runner_shared.py`:
     - Implement `find_discharged_gate_backlog_items(repo: Path, plan_id6: str) -> list[dict[str, str]]`:
       - Normalize `plan_id6` via `artifact_core.normalize_artifact_id_lookup`. Query `backlog` records via `check_engine._meta_records_with_fields(repo, "backlog", suffix=".md", parent_dirs=frozenset(backlog.STATUS_DIRS))` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`, filtering to `st.status == "blocked"` and `gate_kind == "artifact"` (matching `check_engine._iter_live_gate_carriers`).
       - Match any item whose `gate_ref` equals `plan_id6` (after `normalize_artifact_id_lookup`) or whose `gate_ref` path carries `plan_id6` in its artifact identity slot (`naming.identity_parts` / `_ID6_IN_NAME_RE`).
       - Return sorted list of `{"id6": item_id6, "path": rel_path, "gate_ref": raw_ref}` dicts (with repo-relative POSIX `path`); never raise on unreadable trees (fail safe to `[]`).
     - Implement `report_discharged_gate_backlog_items(run_dir: Path, state: dict[str, Any], item: dict[str, Any], repo: Path, *, executed_plan_path: str | None = None) -> list[dict[str, str]]`:
       - If `"discharged_gate_backlog_items"` is already recorded on `item`, return the existing list without emitting duplicate events or console notices.
       - Call `find_discharged_gate_backlog_items(repo, str(item.get("id6") or ""))`.
       - If empty, return `[]` without mutating `item` or writing events.
       - Convert `executed_plan_path` (or `item.get("last_plan_path")`) to a safe repo-relative or logical `.aw/records/...` path using `_to_logical_record_evidence(repo, raw_path)` (falling back to `Path(raw_path).resolve().relative_to(repo.resolve()).as_posix()`, or `<executed-plan-path>` if outside `repo`) so no absolute host filesystem path can leak into `events.jsonl`, console output, or `execution-report.md`.
       - Store the list (including sanitized `"evidence_path"` if useful or deriving from item) on `item["discharged_gate_backlog_items"]`, append `{"at": utc_now(), "event": "discharged-gate-backlog-items", "id6": item.get("id6"), "backlog_items": [...]}` to `run_dir / "events.jsonl"` via `append_jsonl`, and print a concise notice per matched item naming both `aw backlog set <bid> --status open` and `aw backlog set <bid> --status done --evidence <evidence_path>` (without mutating the blocked item).
     - Wire `report_discharged_gate_backlog_items` strictly POST-LAND (never inside `process_backlog_close`, which runs pre-merge in isolated lanes and inside `perform_coordinator_backlog_close` retries):
       - In `execute_item_core` inside the post-land `if disposition == "executed":` block (after `process_backlog_close`, covering isolated merged, non-isolated finalized, and self-executed plans, regardless of whether `From-Backlog` is set), followed by `save_state(run_dir, state)` when matches were recorded.
       - In `dispatch_orchestrator_item` after `retire_orchestrator` succeeds (`item["status"] = "executed"`, regardless of whether `item.get("from_backlog")` is set), followed by `save_state` / persisted item state when matches were recorded.
     - Implement `render_discharged_gate_notes(state: Mapping[str, Any]) -> list[str]` and call it from `write_report`: returns `[]` when no queue item recorded `discharged_gate_backlog_items`, otherwise renders `## Discharged Artifact Gates` listing each executed plan, the blocked backlog item ID(s) whose artifact gate it discharged, and both explicit remediation commands using sanitized repo-relative/logical evidence paths.

4. **Tests, changelog, and whole-Set validation (`E-04`, `E-05`)**:
   - Update `schema_version` assertions from `7` to `8` in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py`.
   - Create `tests/test_discharged_gate_visibility_and_runner.py` exercising all `aw attention` views (`_render_item_row` colored and uncolored, uncolored `render_board`, `render_table`, `--format json`, `--json`, `--check --json`, `--agent`, `--check`, read-only clean-tree invariant) and runner discharged-gate reporting across `oc` and `agy` (including failed/unmerged execution non-emission and zero absolute host paths).
   - Add one user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` summarizing Set `multifrombk` with zero em or en dashes.
   - Run all targeted Set `multifrombk` tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition`.

## Deferred / out of scope (with reason)

- Multi-ID `From-Backlog` schema, lineage, checkers, and carrier indexing: implemented in upstream child `34yew-cit60` (Order 01).
  - Carrier-Declined: prerequisite work implemented upstream in child `34yew-cit60` (required before `54may-zog54` and this plan execute), not a post-plan obligation.
- Multi-ID `From-Backlog` CLI authoring, setters, production checks, and runner multi-item backlog close: implemented in upstream child `54may-zog54` (Order 02).
  - Carrier-Declined: prerequisite work implemented upstream in child `54may-zog54` (`Item-Dependencies: executed:54may-zog54`), not a post-plan obligation.
- Automatic runner mutation of `blocked` backlog items to `open` or `done`: declined in favor of report-only follow-up (see `OQ-01`) to preserve explicit human disposition and prevent an autonomous runner from re-planning already-fixed sibling items.
  - Carrier-Declined: report-only default avoids duplicate re-planning of already-fixed siblings and preserves fail-closed evidence rules; opt-in auto-unblock can be added later if requested.

## Scope check

- Over-scope: none. Only `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `CHANGELOG.md` are modified.
- Under-scope: none. All four runner hosts (`oc.py`, `agy.py`, `codex.py`, `kiro.py`) inherit post-execution reporting and `write_report` directly from `agent_workflows/runner_shared.py`.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_discharged_gate_visibility_and_runner.py tests/test_gate_ref_resolution.py tests/test_attention.py tests/test_review_staleness_advisory.py tests/test_attended_first_class_and_drain_fixes.py` (all tests pass, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_from_backlog_cardinality.py tests/test_multi_from_backlog_core.py tests/test_multi_from_backlog_cli_and_runner.py` (whole-Set `multifrombk` regression check)
3. `python3 -m pytest` (bare core suite, 0 failures)
4. `make typecheck` (0 mypy errors)
5. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-03-87qas-dah17-surface-discharged-artifact-gates-in-aw-attention-and-runner.ipd.md`

## Spec / documentation sync

Adds one consolidated user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` describing multi-ID `- From-Backlog:` support across plans, CLI verbs, checkers, and runner backlog close, plus discharged artifact gate visibility in `aw attention` (schema v8) and runner execution reports. Uses plain hyphens only (zero em or en dashes). No specification amendment is required.

## Open questions

### OQ-01: Report-only vs auto-unblock (`blocked -> open`) for discharged `Gate-Ref` backlog items on plan execution

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: Backlog item `20voc-xoc18` Desired Outcome #3 asks to decide whether the runner should auto-unblock (`blocked -> open`) or only report discharged `Gate-Ref` backlog items when a referenced plan executes. This plan defaults to **report-only** (surfacing discharged `Gate-Ref` items in `events.jsonl`, console output, and `execution-report.md` with both explicit `aw backlog set <id> --status open` and `--status done --evidence <path>` commands) because: (1) `agent_workflows/check_engine.py::check_gate_ref_discharged` defines a discharged gate as requiring human disposition (unblock, repoint, or close); and (2) automatically moving a sibling item that was parked on a plan that fixed it from `blocked` to `open` would expose already-resolved work to autonomous re-planning on the next `aw drain` or `aw oc/agy run`. Recommendation strength: strong. If the maintainer prefers automatic `blocked -> open` transitions instead of report-only notices, adjust `E-03` before approving this plan or file a follow-up item.
- Carrier-Declined: report-only follow-up is implemented directly in E-03 of this plan and preserves fail-closed human disposition; no separate follow-up carrier is required unless the maintainer requests automatic blocked-to-open mutation before approval.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming `Item.gate_discharged` is populated identically on both `scan()` and `_scan_db_first()` (and CLI `use_db_first`) paths for `blocked` backlog items and `deferred` specs targeting terminal `DONE` artifacts (`executed` plans, `implemented` specs, `done` backlog items), `--format json` and `--json` emit `"schema_version": 8` and `"gate_discharged"`, `--check --json` and `_item_dict` emit `"gate_discharged"`, `--agent` / `--agent --verbose` emit valid `aw.agent/v1` records with `"discharged-gates"` evidence, `MAPPING_VERSION == 1`, active blockers and `parked`/`superseded` targets yield `gate_discharged=None`, `aw attention --check` exits 0, and repository files are untouched.
  - Observed evidence: `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` (seed 783731590, 6 workers): `14 passed in 4.39s` (`0 unlisted slow tests`). `test_discharged_gates_scan_db_first_json_agent_and_readonly` and `test_discharged_gates_legacy_fallback_without_meta_logs` verified identical `Item.gate_discharged` on `scan()`, `_scan_db_first()`, narrowed `-t backlog` CLI `use_db_first`, and `check_engine.resolve_gate_ref` fallback; `"schema_version": 8` and `"mapping_version": 1` on `--format json` and `--json`; `"gate_discharged"` in `data["items"]` on `--check --json`; valid `aw.agent/v1` with `discharged-gates:4` evidence on `--agent` and `--agent --verbose`; `gate_discharged=None` for active blockers, `superseded`/`parked` targets, and `todo` gates; `aw attention --check` exit 0; and clean working tree with untouched tracked files.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming `[gate-discharged: <target_id> (<target_status>)]` renders cleanly across `_render_item_row` (colored and uncolored), uncolored `render_board`, and `render_table` (including groups where multiple items share one discharged `Gate-Ref`), and that the discharged-gate legend renders in `render_table` (and in uncolored `render_board(..., legend=True)` while default `--no-color` omits the legend).
  - Observed evidence: `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` (seed 783731590, 6 workers): `14 passed in 4.39s` (`0 unlisted slow tests`). `test_discharged_gate_rendering_rows_board_table_and_shared_gate` verified `[gate-discharged: 41bap-kuz11 (executed)]` across `_render_item_row` (colored with ANSI styling and `gate_in_header=True`, and uncolored preserving `[gate artifact: 41bap-kuz11]`), uncolored `render_board` (omitting legend by default and on `--no-color`, emitting legend when `legend=True` in both grouped and explicit `order_by` modes), and `render_table` (colored and uncolored, including 2-item shared-gate `all 2 gated by` hoisting where both rows keep the badge and the legend prints `aw backlog set <id> --status open | --status done --evidence <path>`), with zero badge or legend on active-only blockers.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming landed `executed` plans detect `blocked` backlog items with matching `Gate-Kind: artifact` / `Gate-Ref`, emit `"discharged-gate-backlog-items"` to `events.jsonl`, print explicit `--status open` and `--status done --evidence` remediation commands using repo-relative or logical `.aw/records/...` paths (zero absolute host paths), render `## Discharged Artifact Gates` in `execution-report.md`, leave `blocked` backlog items unmodified on disk, and emit no discharged-gate event or report section on failed/unmerged executions or unaffected runs across both `oc` and `agy`.
  - Observed evidence: `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` (seed 783731590, 6 workers): `14 passed in 4.39s` (`0 unlisted slow tests`). `test_runner_find_report_and_render_discharged_gates_sanitizes_paths`, `test_write_report_omits_discharged_section_when_unaffected[oc|agy]`, `test_orchestrator_retirement_reports_discharged_gates_across_oc_and_agy[oc|agy]`, and `test_execute_item_core_discharged_gate_post_land_only[executed|failed-unmerged|unaffected x oc|agy]` verified post-land detection, idempotent persistence, `"discharged-gate-backlog-items"` events in `events.jsonl`, stderr remediation commands with repo-relative/logical `.aw/records/...` evidence paths (and `<executed-plan-path>` fallback for out-of-repo paths; zero host paths leaked), `## Discharged Artifact Gates` in `execution-report.md`, unmodified `blocked` backlog files and metadata logs, and zero emission on `fail-merge` unmerged lanes or unaffected runs across both `oc` and `agy`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_discharged_gate_visibility_and_runner.py tests/test_attention.py tests/test_review_staleness_advisory.py tests/test_attended_first_class_and_drain_fixes.py` output showing 100% pass and `0 unlisted slow tests`.
  - Observed evidence: `python3 -m pytest tests/test_discharged_gate_visibility_and_runner.py tests/test_attention.py tests/test_review_staleness_advisory.py tests/test_attended_first_class_and_drain_fixes.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 149 passed in 7.65s`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff -- CHANGELOG.md` (verifying zero em or en dashes), whole-Set targeted `pytest` output across `tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_gate_ref_resolution.py`, bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-03-87qas-dah17-surface-discharged-artifact-gates-in-aw-attention-and-runner.ipd.md` output, and `git show --stat` of the `aw commit 87qas-dah17` commit confirming only declared `Scope-Paths`.
  - Observed evidence: `CHANGELOG.md` bullet added under `## 2.0.0 (pending)` covering Set `multifrombk` (`em/en dash count: 0` verified over `git diff -- CHANGELOG.md`). Whole-Set targeted pytest (`tests/test_from_backlog_cardinality.py tests/test_multi_from_backlog_core.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_discharged_gate_visibility_and_runner.py tests/test_gate_ref_resolution.py`): `0 unlisted slow tests`, `101 passed in 6.78s`. Full core suite (`aw suite` / bare `python3 -m pytest`): `0 unlisted slow tests`, `4670 passed, 1 skipped, 11 warnings in 98.21s (0:01:38)`. `make typecheck`: `Success: no issues found in 241 source files` (exit 0). `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50}}`. `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11989,"findings":0}`. `git show --stat c7f4362fa09459e07768ab0a1d76e6547dcb862a`: 7 files changed (`CHANGELOG.md`, `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_attention.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_review_staleness_advisory.py`), strictly matching declared `Scope-Paths`. Pre-transition lint (`aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-03-87qas-dah17-surface-discharged-artifact-gates-in-aw-attention-and-runner.ipd.md`): exit 0 (`- ◕ approved plan 20261210-multifrombk-03-87qas-dah17 [medium] conforming`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/87qas-dah17.jsonl`) and after upstream child `54may-zog54` has reached `executed`. Open questions: `OQ-01` (non-blocking; report-only default). When executing standalone outside a managed runner, run `aw ipd begin 87qas-dah17 --actor <agent/model>` to freeze the scope and baseline commit; under a managed runner (`aw oc run` or `aw agy run`), the runner manages `aw ipd begin` automatically.

Scope fence (declared in `.aw/records/meta/87qas-dah17.jsonl`): `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `CHANGELOG.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste real command output into `V-01` through `V-05`; never mark a `V-*` item `pass` from memory.

Commits: commit only scoped paths through `aw commit 87qas-dah17 -- <paths>`; never push, never tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 87qas-dah17 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after all `E-*` items are `performed`, all `V-*` items are `pass`, and `aw ipd lint --phase pre-transition` reports `conforming`. Under a managed runner (`aw oc run` or `aw agy run`), the runner performs finalize automatically.

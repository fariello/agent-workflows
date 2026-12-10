---
id: 87qas-dah17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/87qas-dah17.jsonl; use `aw show 87qas-dah17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Surface discharged artifact gates in aw attention and runner reports

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete open backlog item `20voc-xoc18` (`.aw/records/backlog/open/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md`) by surfacing discharged artifact gates in `aw attention` (`agent_workflows/attention.py`) across human, table, JSON, and `--agent` outputs without mutating repository files, adding report-only runner follow-up notices in `agent_workflows/runner_shared.py` when an executed plan discharges `Gate-Kind: artifact` backlog items (preserving the rule that `blocked` items require explicit human disposition and evidence before closing), adding the consolidated `CHANGELOG.md` entry for Set `multifrombk`, and performing whole-Set validation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Discharged artifact gate visibility in `aw attention`

- [ ] E-01 Add read-only discharged artifact gate detection (`Item.gate_discharged`, `_annotate_discharged_gates`, `SCHEMA_VERSION = 8`) in `agent_workflows/attention.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/attention.py` appends optional `gate_discharged: Optional[Dict[str, str]] = None` to `Item`, bumps `SCHEMA_VERSION` from `7` to `8` (keeping `MAPPING_VERSION = 1` unchanged), emits `"gate_discharged"` in `_item_dict` and `render_json`, and invokes `_annotate_discharged_gates(items, repo_root=..., meta_ctx=...)` on both the direct `scan()` path and the database-first (`use_db_first`) path. For every `blocked` backlog item or `deferred` specification whose `gate` carries `kind == "artifact"`, `_annotate_discharged_gates` resolves the target artifact ID (preferring the already-scanned item map and falling back to O(1) `artifact_meta.read` or `check_engine.resolve_gate_ref` so terminal targets excluded from default non-`--all` views are still detected), checks `attention_contract.class_of(target_tree, target_status) == attention_contract.DONE` (covering `executed` plans, `implemented` specs, `done` backlog items, `shipped` releases, and `reference` research), and populates `gate_discharged = {"target_id": <id>, "target_type": <tree>, "target_status": <status>}` without modifying any file or emitting a blocking `aw attention --check` drift violation.
  - Execution state: pending

- [ ] E-02 Render discharged artifact gates distinctly from active blockers across compact colored, compact uncolored, and table views in `agent_workflows/attention.py`.
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/attention.py`, `_render_item_row` (both colored and uncolored), `_render_table_row`, `_shared_gate_ref`, `render_table`, and `render_board` distinguish items carrying `it.gate_discharged` from active blockers: each discharged item displays `[gate-discharged: <target_id> (<target_status>)]` (styled in bold amber `214` when colored, plain text when uncolored, and never suppressed by `_shared_gate_ref` header hoisting), preserves `[gate artifact: <ref>]` on uncolored output for existing machine readers, and appends a legend entry explaining `[gate-discharged: ...]` with the explicit remediation verbs (`aw backlog set <id> --status open` or `--status done --evidence <path>`) whenever any visible item has `gate_discharged`.
  - Execution state: pending

### Task group 2: Runner discharged-gate reporting, tests, changelog, and whole-Set validation

- [ ] E-03 Add read-only discharged `Gate-Ref` backlog-item detection and reporting on plan execution in `agent_workflows/runner_shared.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` defines `find_discharged_gate_backlog_items(repo: Path, plan_id6: str) -> list[dict[str, str]]`, `report_discharged_gate_backlog_items(run_dir: Path, state: dict[str, Any], item: dict[str, Any], repo: Path, *, executed_plan_path: str | None = None) -> list[dict[str, str]]`, and `render_discharged_gate_notes(state: Mapping[str, Any]) -> list[str]`. Whenever a plan completes `executed` (both inside `process_backlog_close` and for executed plans carrying no `From-Backlog` at all), the runner checks for `blocked` backlog items carrying `Gate-Kind: artifact` whose `Gate-Ref` targets that executed plan's `id6`, records them under `item["discharged_gate_backlog_items"]`, appends a `"discharged-gate-backlog-items"` event to `events.jsonl`, prints a concise console notice naming both explicit remediation commands (`aw backlog set <id6> --status open` to unblock, or `aw backlog set <id6> --status done --evidence <executed-plan-path>` to close if resolved), and renders an optional `## Discharged Artifact Gates` section in `execution-report.md` via `write_report` (returning `[]` when none exist so unaffected reports remain byte-identical). Blocked backlog items are never mutated automatically.
  - Execution state: pending

- [ ] E-04 Update `SCHEMA_VERSION` test pins (`tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`) and add behavioral tests in `tests/test_discharged_gate_visibility_and_runner.py`.
  - Depends on: E-02, E-03
  - Expected outcome: The `schema_version` assertions in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py` are updated from `7` to `8`. `tests/test_discharged_gate_visibility_and_runner.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) verifies: (1) a `blocked` backlog item with `Gate-Kind: artifact` pointing to an `executed` plan (and a `deferred` spec pointing to an `implemented` spec or `done` backlog item) renders `[gate-discharged: ...]` across compact colored, compact uncolored, and table `aw attention` views, emits `"gate_discharged"` and `"schema_version": 8` on `--format json` and `--agent`, passes `aw attention --check` with exit 0, and leaves repository files completely unmodified (working tree clean); (2) an active blocker pointing to a `pending` plan or `open` backlog item (or a `parked`/`superseded` target) is NOT marked `gate_discharged`; (3) shared-gate groups of two or more discharged items still show `[gate-discharged: ...]`; and (4) executing a plan in the runner detects and reports `blocked` backlog items pointing at that plan in `events.jsonl`, console output, and `execution-report.md` (with zero mutation of the `blocked` item) across both `oc` and `agy` drivers, while unaffected runs keep `execution-report.md` free of the section.
  - Execution state: pending

- [ ] E-05 Add one consolidated user-facing bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (zero em or en dashes), run whole-Set validation across all three Set `multifrombk` test suites and full repository gates, and commit scoped paths via `aw commit 87qas-dah17`.
  - Depends on: E-04
  - Expected outcome: `CHANGELOG.md` documents multi-ID `- From-Backlog:` support across plans, CLI verbs, checkers, and runner backlog close, plus discharged artifact gate visibility in `aw attention` and runner reports under `## 2.0.0 (pending)` with zero em or en dashes. Whole-Set targeted tests (`tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_gate_ref_resolution.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`), bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent` (zero `fail`), and `aw ipd lint --phase pre-transition` pass, and `aw commit 87qas-dah17` commits only declared `Scope-Paths`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Additive `SCHEMA_VERSION` bump precedent (`agent_workflows/attention.py`)**: Every prior additive `Item` field (`review_stale` at v5, `attended`/`attended_waiting_on` at v6, `plan_role` at v7) bumped `attention.SCHEMA_VERSION` while leaving `MAPPING_VERSION = 1` unchanged so machine consumers can distinguish an absent condition from a pre-feature producer. Existing tests pinning `7` live in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py`.
- **Two scan paths in `agent_workflows/attention.py`**: `attention.py` constructs `Item` lists in both `scan()` and the database-first path (`use_db_first` in `main`). Following `_annotate_attended_orchestrators`, running `_annotate_discharged_gates` on both paths prevents CLI/library divergence, and reading target metadata via `artifact_meta.read` when a terminal target is absent from the default non-`--all` view avoids a second full-tree walk.
- **Discharged gate definition aligned with `attention_contract.class_of`**: `attention_contract.class_of` maps `plans/executed`, `specs/implemented`, `backlog/done`, `releases/shipped`, `prompts/executed`, and `research/reference` to `attention_contract.DONE`, while `superseded`, `not-executed`, and `parked` map to `attention_contract.PARKED`. Checking `class_of(...) == A.DONE` matches backlog item `20voc-xoc18` Desired Outcome #2 ("terminal done state (`executed`, `implemented`, or `done`)") exactly.
- **Fail-closed disposition of `blocked` backlog items (`agent_workflows/check_engine.py`, `DECISIONS.md`)**: `check_engine.check_gate_ref_discharged` documents that a discharged gate needs explicit human disposition (unblock, repoint, or close with evidence). Auto-unblocking `blocked -> open` when a sibling plan executes risks queueing already-fixed work for re-planning on the next autonomous run, whereas report-only notices surface both explicit remedies (`--status open` and `--status done --evidence <path>`) without silent mutation.
- **Optional `execution-report.md` sections (`agent_workflows/runner_shared.py::write_report`)**: Shared helpers such as `render_transient_dependency_waits` and `render_zero_work_notes` return `[]` when nothing applies so unaffected reports stay byte-identical across all hosts.
- **Technical writing and dash rule (`GEMINI.md` Rule 3)**, **Behavioral tests only (`GEMINI.md` Rule 6)**, and **Symbol citations (`IPD-C801`)**: Use plain hyphens in `CHANGELOG.md` and UI strings, use `RecordBuilder` with zero `inspect`/`ast`, and cite symbols rather than bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Attention item model and schema (`agent_workflows/attention.py::Item`, `SCHEMA_VERSION`, `scan`, `main`, `render_json`) | `Item` carries `gate: Optional[Dict[str, str]]` only; neither `scan()` nor `use_db_first` resolves whether a `Gate-Kind: artifact` target has already reached a terminal `DONE` status. | Append `gate_discharged: Optional[Dict[str, str]] = None` to `Item`, bump `SCHEMA_VERSION` to `8`, populate via `_annotate_discharged_gates` on both scan paths, and emit in JSON/`--agent` output. |
| F-02 | Attention human and table renderers (`agent_workflows/attention.py::_render_item_row`, `_render_table_row`, `_shared_gate_ref`, `render_table`, `render_board`) | Renders `[gate artifact: <ref>]` identically whether the target plan is `pending` or `executed`, and `_shared_gate_ref` hoists repeated refs into the section header. | Render `[gate-discharged: <target_id> (<target_status>)]` on colored, uncolored, and table rows without allowing header hoisting to hide the discharged marker, and add a legend line when present. |
| F-03 | Runner discharged-gate follow-up (`agent_workflows/runner_shared.py::process_backlog_close`, `write_report`) | When a plan finishes `executed`, the runner evaluates only `From-Backlog` links and never surfaces `blocked` backlog items whose `Gate-Kind: artifact` / `Gate-Ref` targets that executed plan. | Add `find_discharged_gate_backlog_items`, `report_discharged_gate_backlog_items`, and `render_discharged_gate_notes` to report discharged `Gate-Ref` backlog items in `events.jsonl`, console output, and `execution-report.md` without mutating blocked records. |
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
    F --> G["aw attention: show [gate-discharged: id (status)] in compact, table, and JSON/agent v8"]
    H["Runner finishes executing plan P"] --> I["find_discharged_gate_backlog_items(repo, P.id6)"]
    I --> J{"Any blocked backlog items target P?"}
    J -->|No| K["No discharged-gate section in execution-report.md"]
    J -->|Yes| L["Emit discharged-gate-backlog-items event, print open/done commands, add report section (no file mutation)"]
```

### Detailed changes

1. **Read-only discharged gate annotation in `agent_workflows/attention.py` (`E-01`)**:
   - Bump `SCHEMA_VERSION = 8` with a comment documenting the additive `gate_discharged` field; leave `MAPPING_VERSION = 1`.
   - Append `gate_discharged: Optional[Dict[str, str]] = None` as the last field on `Item`.
   - Emit `"gate_discharged": it.gate_discharged` in `_item_dict` and `render_json`.
   - Implement `_extract_gate_target_id(ref: str) -> Optional[str]` (reusing `core.is_valid_artifact_id`, `_naming.identity_parts`, and `_ID6_IN_NAME_RE`, matching `_extract_dependency_id6s`).
   - Implement `_annotate_discharged_gates(items: List[Item], *, repo_root: Path, meta_ctx: Any = None) -> List[Item]`:
     - Build `by_id: Dict[str, Tuple[str, str]]` mapping `it.id -> (it.tree, it.native_status)` from `items` (skipping empty IDs).
     - Cache additional `artifact_meta.read(target_id, project_context=ctx)` lookups in a local dict so repeated references to the same target read at most once.
     - For each item `it` where `it.gate` is a dict with `it.gate.get("kind") == "artifact"` and `((it.tree == "backlog" and it.native_status == "blocked") or (it.tree == "specs" and it.native_status == "deferred"))`:
       - Extract `target_id` from `it.gate.get("ref", "")`. If `target_id` is None, leave `gate_discharged=None`.
       - Look up `(target_tree, target_status)` in `by_id`; if absent, look up via `artifact_meta.read(target_id, project_context=ctx)` (mapping `meta_type` `"ipd" -> "plans"`, `"spec" -> "specs"`, `"backlog" -> "backlog"`, `"release" -> "releases"`, `"prompt" -> "prompts"`, `"research" -> "research"`), falling back to `check_engine.resolve_gate_ref` if the repo has no metadata logs yet.
       - Call `A.class_of(target_tree, target_status)` inside a `try/except`; when it equals `A.DONE`, replace `it` with `it._replace(gate_discharged={"target_id": target_id, "target_type": target_tree, "target_status": target_status})`.
     - Call `_annotate_discharged_gates` in both `scan()` (alongside `_annotate_attended_orchestrators`) and `main()` (on the `use_db_first` path, using the already-constructed `meta_ctx`).

2. **Distinct rendering across `aw attention` views (`E-02`)**:
   - Add helper `_format_discharged_gate_badge(it: Item, term: T.Term, colored: bool) -> str`:
     - Returns `""` when `not it.gate_discharged`.
     - Formats `f"[gate-discharged: {A.escape_detail(gd['target_id'])} ({A.escape_detail(gd['target_status'])})]"` (styled with `term.color256(badge, 214, bold=True)` when `colored=True`, plain text when `colored=False`).
   - In `_render_item_row`:
     - Colored branch: always append `"  " + badge` when `it.gate_discharged` is set (even if `gate_in_header=True`), so header hoisting never hides discharged status.
     - Uncolored branch: append `"  " + badge` alongside the existing `[gate <kind>: <ref>]` suffix so both existing parsers and new discharged-gate consumers see complete information.
   - In `_render_table_row`: append `"  " + badge` whenever `it.gate_discharged` is set (even if `gate_in_header=True`).
   - In `render_table` and `render_board`: when `legend` is enabled and `any(it.gate_discharged for it in visible)`, append a concise legend line:
     `legend: [gate-discharged: ...] artifact gate target is done (aw backlog set <id> --status open | --status done --evidence <path>)`.

3. **Report-only runner discharged-gate follow-up (`E-03`)**:
   - In `agent_workflows/runner_shared.py`:
     - Implement `find_discharged_gate_backlog_items(repo: Path, plan_id6: str) -> list[dict[str, str]]`:
       - Query `backlog` records at status `"blocked"` (via `artifact_meta` / `check_engine._iter_live_gate_carriers`) carrying `gate_kind == "artifact"`.
       - Match any item whose `gate_ref` equals `plan_id6` (case-insensitive) or whose `gate_ref` path carries `plan_id6` in its artifact identity slot.
       - Return sorted list of `{"id6": item_id6, "path": rel_path, "gate_ref": raw_ref}` dicts; never raise on unreadable trees (fail safe to `[]`).
     - Implement `report_discharged_gate_backlog_items(run_dir: Path, state: dict[str, Any], item: dict[str, Any], repo: Path, *, executed_plan_path: str | None = None) -> list[dict[str, str]]`:
       - Call `find_discharged_gate_backlog_items(repo, str(item.get("id6") or ""))`.
       - If empty, return `[]` without mutating `item` or writing events.
       - Otherwise store the list on `item["discharged_gate_backlog_items"]`, append `{"at": utc_now(), "event": "discharged-gate-backlog-items", "id6": item.get("id6"), "backlog_items": [...]}` to `run_dir / "events.jsonl"`, and print a concise notice per matched item naming both `aw backlog set <bid> --status open` and `aw backlog set <bid> --status done --evidence <evidence_path>` (without mutating the blocked item).
     - Wire `report_discharged_gate_backlog_items` into the post-execution path after a plan reaches `executed` (covering both plans with `From-Backlog` and plans without `From-Backlog`, and deduplicating per plan item so re-attempts do not emit duplicate events).
     - Implement `render_discharged_gate_notes(state: Mapping[str, Any]) -> list[str]` and call it from `write_report`: returns `[]` when no queue item recorded `discharged_gate_backlog_items`, otherwise renders `## Discharged Artifact Gates` listing each executed plan, the blocked backlog item ID(s) whose artifact gate it discharged, and both explicit remediation commands.

4. **Tests, changelog, and whole-Set validation (`E-04`, `E-05`)**:
   - Update `schema_version` assertions from `7` to `8` in `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, and `tests/test_attended_first_class_and_drain_fixes.py`.
   - Create `tests/test_discharged_gate_visibility_and_runner.py` exercising all `aw attention` views (compact colored, compact uncolored, table, `--format json`, `--agent`, `--check`, read-only clean-tree invariant) and runner discharged-gate reporting across `oc` and `agy`.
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
- Resolution or deferral rationale: Backlog item `20voc-xoc18` Desired Outcome #3 asks to decide whether the runner should auto-unblock (`blocked -> open`) or only report discharged `Gate-Ref` backlog items when a referenced plan executes. This plan defaults to **report-only** (surfacing discharged `Gate-Ref` items in `events.jsonl`, console output, and `execution-report.md` with both explicit `aw backlog set <id> --status open` and `--status done --evidence <path>` commands) because: (1) `agent_workflows/check_engine.py::check_gate_ref_discharged` defines a discharged gate as requiring human disposition (unblock, repoint, or close); and (2) automatically moving a sibling item that was parked on a plan that fixed it from `blocked` to `open` would expose already-resolved work to autonomous re-planning on the next `aw drain` or `aw oc/agy run`. If the maintainer prefers automatic `blocked -> open` transitions instead of report-only notices, adjust `E-03` before approving this plan or file a follow-up item.
- Carrier-Declined: report-only follow-up is implemented directly in E-03 of this plan and preserves fail-closed human disposition; no separate follow-up carrier is required unless the maintainer requests automatic blocked-to-open mutation before approval.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming `Item.gate_discharged` is populated on both `scan()` and `use_db_first` paths for `blocked` backlog items and `deferred` specs targeting terminal `DONE` artifacts (`executed` plans, `implemented` specs, `done` backlog items), `SCHEMA_VERSION == 8`, `MAPPING_VERSION == 1`, active blockers and `parked`/`superseded` targets yield `gate_discharged=None`, `aw attention --check` exits 0, and repository files are untouched.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming `[gate-discharged: <target_id> (<target_status>)]` and the discharged-gate legend render cleanly across compact colored, compact uncolored, and table views (including groups where multiple items share one discharged `Gate-Ref`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_discharged_gate_visibility_and_runner.py` output confirming executed plans detect `blocked` backlog items with matching `Gate-Kind: artifact` / `Gate-Ref`, emit `"discharged-gate-backlog-items"` to `events.jsonl`, print explicit `--status open` and `--status done --evidence` remediation commands, render `## Discharged Artifact Gates` in `execution-report.md`, leave `blocked` backlog items unmodified on disk, and omit the report section when no discharged gates exist across both `oc` and `agy`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_discharged_gate_visibility_and_runner.py tests/test_attention.py tests/test_review_staleness_advisory.py tests/test_attended_first_class_and_drain_fixes.py` output showing 100% pass and `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git diff -- CHANGELOG.md` (verifying zero em or en dashes), whole-Set targeted `pytest` output across `tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_gate_ref_resolution.py`, bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-03-87qas-dah17-surface-discharged-artifact-gates-in-aw-attention-and-runner.ipd.md` output, and `git show --stat` of the `aw commit 87qas-dah17` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/87qas-dah17.jsonl`), after upstream child `54may-zog54` has reached `executed`, and after running `aw ipd begin 87qas-dah17 --actor <agent/model>` to freeze the scope and baseline commit.

Scope fence (declared in `.aw/records/meta/87qas-dah17.jsonl`): `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, `tests/test_attention.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `CHANGELOG.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste real command output into `V-01` through `V-05`; never mark a `V-*` item `pass` from memory.

Commits: commit only scoped paths through `aw commit 87qas-dah17 -- <paths>`; never push, never tag.

Lifecycle: finalize only through `aw ipd finalize 87qas-dah17 --actor <agent/model> --message <summary> --apply` after all `E-*` items are `performed`, all `V-*` items are `pass`, and `aw ipd lint --phase pre-transition` reports `conforming` (never use raw `git mv` to `executed/`).

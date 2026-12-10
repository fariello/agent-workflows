---
id: 54may-zog54
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/54may-zog54.jsonl; use `aw show 54may-zog54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support multi-ID From-Backlog in CLI authoring, setters, production checks, and runner backlog close

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Build on child `34yew-cit60` (Order 01) to complete multi-ID `- From-Backlog:` support across the Command Line Interface (CLI) authoring verbs (`aw ipd scaffold`, `aw ipd set`, `aw specs set`, and `aw set`), runner production checks (`agent_workflows/production_checks.py`), and the runner backlog-close pipeline (`agent_workflows/runner_shared.py`), so authors can link one Implementation Plan Document (IPD) to multiple backlog items and executing that plan evaluates and closes every eligible graduated backlog carrier while leaving carriers with unexecuted sibling plans open with `waiting-on-carriers`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-ID `--from-backlog` CLI authoring, setters, and production checks

- [ ] E-01 Update `agent_workflows/ipd_authoring.py` and `agent_workflows/cli.py` so `aw ipd scaffold --from-backlog` accepts comma-separated backlog IDs with deterministic inheritance and fail-closed conflict refusal.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_authoring.py` parses `--from-backlog` via `ipd_schema.classify_from_backlog`, refuses malformed tokens, empty segments, duplicates, or unresolvable backlog IDs before allocating a plan ID or writing files, passes all parsed IDs into `forbidden_ids` of `_setid_length_guard`, inherits the highest priority (`high > medium > low`) when `--priority` is omitted, inherits `work_kind` when all items carrying one agree (refusing with an explicit prompt to pass `--work-kind` on disagreement), inherits `blocks_release` when all gated items resolve to the same release via `check_engine._same_release` (refusing on conflicting release gates across items), and stores canonical `", ".join(ids)` in `fields["from_backlog"]`. `agent_workflows/cli.py` updates `--from-backlog` help text on `aw ipd scaffold`, `aw ipd set`, and `aw specs set` with plain hyphens and no em or en dashes.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/status_set.py` so `aw ipd set`, `aw specs set`, and `aw set` accept comma-separated `--from-backlog` lists, validate every ID before writing, and inherit non-conflicting release gates.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/status_set.py` adds a multi-ID normalization and validation helper for `--from-backlog` (keeping `_normalize_id_flag` unchanged for single-ID flags such as `--from-spec`), accepts `-` to clear `from_backlog`, refuses exit 2 before any mutation on malformed tokens, empty segments, duplicates, or any ID absent from `backlog.existing_backlog_ids` (when non-empty), stores canonical `", ".join(ids)`, and updates `inherited_backlog_release_gate` to inspect every listed backlog ID (inheriting a shared release gate when no explicit `--blocks-release` or existing carrier gate is set, and refusing exit 2 when two listed backlog items carry conflicting release gates without an explicit `--blocks-release`).
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/production_checks.py` and `tests/test_readers_review_modules.py` so production checks test backlog ID membership on multi-ID `From-Backlog` plans.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/production_checks.py` adds `_from_backlog_ids_from_state(st) -> tuple[str, ...]` (delegating to `ipd_schema.parse_from_backlog_ids`), updates `_from_backlog_from_state` and `_read_from_backlog` to return canonical `", ".join(ids)` or `None`, and updates `existing_handoff_plans`, `plan_conformance`, and `backlog_graduate_count` (`BACKLOG-GRADUATE-COUNT`) to check `item_id6 in ids` (case-insensitive where existing code lowercases) rather than string equality. `tests/test_readers_review_modules.py` updates its `_read_from_backlog` comma-list assertion to expect `"bk1001, bk1002"` and verifies malformed tokens still return `None`.
  - Execution state: pending

### Task group 2: Multi-item runner backlog close and behavioral tests

- [ ] E-04 Update `agent_workflows/runner_shared.py` to evaluate, close, land, and report every backlog ID carried on a multi-ID `From-Backlog` plan.
  - Depends on: E-02, E-03
  - Expected outcome: `agent_workflows/runner_shared.py` adds `_from_backlog_ids(raw) -> tuple[str, ...]` (delegating to `ipd_schema.parse_from_backlog_ids`), updates `_read_from_backlog` and `_from_backlog_from_state` to preserve canonical `", ".join(ids)` (or `None` when absent/malformed), updates `process_backlog_close` to evaluate and close every eligible `item_id6` independently (skipping items already closed on a prior pass, preserving exact single-ID `item["backlog_close"]` dict shape when `len(ids) == 1`, and recording per-item results in `item["backlog_closes"]` plus an aggregate summary in `item["backlog_close"]` when `len(ids) > 1`), updates `perform_coordinator_backlog_close` to land coordinator commits whenever at least one item in a multi-ID plan closed (even if a sibling remains `waiting-on-carriers`) and propagate landing status to the affected per-item records, and updates `collect_unclosed_items` to evaluate each individual `item_id6` so closed items are excluded while unclosed siblings report their exact cause (`waiting-on-carriers` or refusal).
  - Execution state: pending

- [ ] E-05 Add behavioral tests in `tests/test_multi_from_backlog_cli_and_runner.py`, run full validation, and commit scoped paths via `aw commit 54may-zog54`.
  - Depends on: E-04
  - Expected outcome: `tests/test_multi_from_backlog_cli_and_runner.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) verifies: (1) `aw ipd scaffold --from-backlog id1,id2` inheritance (priority, work kind, release gate) and refusal on conflicting work kinds, conflicting release gates, duplicates, malformed tokens, or dangling IDs; (2) `aw ipd set --from-backlog id1,id2`, `aw specs set --from-backlog id1,id2`, clearing with `-`, and `aw backlog set graduated` for every linked backlog item; (3) `production_checks` (`existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) and `review_split` provenance transfer on multi-ID plans; (4) `runner_shared.process_backlog_close`, `perform_coordinator_backlog_close`, and `collect_unclosed_items` across both single-ID backward compatibility and multi-ID partial/complete close (item A closes `done` while item B with an unexecuted sibling stays `graduated` with `waiting-on-carriers`, then B closes `done` once the sibling executes without re-closing A) through both `oc` and `agy` runner entrypoints. Targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` pass, and `aw commit 54may-zog54` commits only declared `Scope-Paths`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Shared runner delegation**: All four runner modules (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) delegate `_read_from_backlog`, `process_backlog_close`, `perform_coordinator_backlog_close`, and `collect_unclosed_items` to `agent_workflows/runner_shared.py`, so implementing multi-ID close in `runner_shared.py` covers all hosts without modifying per-host driver files.
- **Provenance transfer on plan split already preserves strings and lists**: `agent_workflows/review_split.py::TRANSFER_FIELDS` copies `from_backlog` verbatim when non-empty and not `"-"`, so multi-ID `from_backlog` transfers automatically when a plan splits; `E-05` verifies this behavior without editing `review_split.py`.
- **Single-ID `backlog_close` backward compatibility**: Existing tests in `tests/test_runner_backlog_close_behavior.py`, `tests/test_orchestrator_retire_closes_backlog.py`, and `tests/test_backlog_close_host_label.py` read `item["backlog_close"]["item"]`, `item["backlog_close"]["closed"]`, `item["backlog_close"]["reason"]`, and `item["backlog_close"]["commit"]` on single-ID plans. Keeping the exact single-ID `item["backlog_close"]` structure when `len(ids) == 1` preserves 100% compatibility while `item["backlog_closes"]` plus the summary `item["backlog_close"]` handles `len(ids) > 1`.
- **Pre-write refusal parity**: Both `agent_workflows/ipd_authoring.py` (`aw ipd scaffold`) and `agent_workflows/status_set.py` (`aw set` / `aw ipd set` / `aw specs set`) validate `--from-backlog` before allocating IDs or mutating any file, exiting 2 on invalid or unresolvable input.
- **Existing reader test pin**: `tests/test_readers_review_modules.py::TestProductionChecksReaders.test_production_checks_handoff_and_helper_readers` currently asserts `production_checks._read_from_backlog` returns `None` for `"bk1001, bk1002"`; `E-03` updates that assertion for the new multi-ID contract.
- **Behavioral tests only (`GEMINI.md` Rule 6)** and **Symbol citations (`IPD-C801`)**: Use `RecordBuilder`, execute real functions/CLIs, avoid `inspect`/`ast`, and cite symbols rather than bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Plan scaffolding (`agent_workflows/ipd_authoring.py::cmd_scaffold`, `agent_workflows/cli.py`) | Treats `--from-backlog` as one raw ID passed directly to `backlog.find_item` and `_setid_length_guard`. | Parse comma-separated `--from-backlog` via `ipd_schema.classify_from_backlog`, validate every ID, inherit priority, work kind, and release gate deterministically across all items, and refuse conflicts or invalid IDs before allocation. |
| F-02 | Status setters (`agent_workflows/status_set.py::inherited_backlog_release_gate`, `_apply_metadata_fields`, `main`) | Normalizes `--from-backlog` as one token via `_normalize_id_flag` and checks `fb_val not in known_backlog`, refusing comma-separated lists. | Parse and validate comma-separated `--from-backlog` lists, store canonical `", ".join(ids)`, and evaluate release-gate inheritance across every listed ID (refusing conflicting release gates). |
| F-03 | Production checks (`agent_workflows/production_checks.py::_from_backlog_from_state`, `existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) | Reads a single `From-Backlog` ID and tests `== item_id6`, rejecting any multi-ID plan as unlinked. | Extract `tuple[str, ...]` via `_from_backlog_ids_from_state` and test `item_id6 in ids`; update `tests/test_readers_review_modules.py`. |
| F-04 | Runner backlog close (`agent_workflows/runner_shared.py::_read_from_backlog`, `_from_backlog_from_state`, `process_backlog_close`, `perform_coordinator_backlog_close`, `collect_unclosed_items`) | Reads only one ID via `classify_source_link`, closes only that one item, stores one `item["backlog_close"]` dict, and assumes `closed == True` iff a single commit should land. | Parse all IDs via `_from_backlog_ids`, evaluate and close each item independently in `process_backlog_close`, store per-item results in `item["backlog_closes"]` plus backward-compatible `item["backlog_close"]`, land coordinator commits whenever at least one item closed, and classify each item individually in `collect_unclosed_items`. |

## Proposed changes (ordered, validatable)

### Multi-ID runner backlog close and coordinator landing flow

The flowchart below shows how `process_backlog_close`, `perform_coordinator_backlog_close`, and `collect_unclosed_items` evaluate a plan carrying one or more `From-Backlog` IDs. The numbered sections and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["Plan executes in lane or coordinator"] --> B["Parse ids = _from_backlog_ids(item['from_backlog'])"]
    B --> C{"Any ids?"}
    C -->|No| D["Return without close"]
    C -->|Yes| E["Loop over each item_id6 in ids"]
    E --> F{"Already closed in item['backlog_closes']?"}
    F -->|Yes| E
    F -->|No| G["evaluate_backlog_close(repo, item_id6, earned_paths, overrides)"]
    G -->|close=False| H["Record waiting-on-carriers or refusal; emit backlog-item-left-open"]
    G -->|close=True| I["Move item to done/ via close_backlog_item and commit_backlog_close"]
    I --> J["Record per-item result; emit backlog-item-closed"]
    H --> K{"More ids?"}
    J --> K
    K -->|Yes| E
    K -->|No| L["Write item['backlog_close'] (single-ID shape or multi-ID summary)"]
    L --> M{"Coordinator worktree and >=1 commit created?"}
    M -->|Yes| N["land_worktree_commit(repo, last_commit_sha, expected_base)"]
    M -->|No| O["collect_unclosed_items reports only remaining open ids"]
    N --> O
```

### Detailed changes

1. **Multi-ID `--from-backlog` in `agent_workflows/ipd_authoring.py` and `agent_workflows/cli.py` (`E-01`)**:
   - When `args.from_backlog` is supplied, classify it with `ipd_schema.classify_from_backlog(args.from_backlog)`.
   - If verdict is not `SOURCE_LINK_USABLE` (for example malformed token, empty segment, duplicate ID, or absent sentinel passed to scaffold), refuse via `_refuse_scaffold` before allocating any plan ID.
   - Pass `forbidden_ids=set(fb_ids)` into `_setid_length_guard`.
   - Look up every `bid` in `fb_ids` via `backlog.find_item(repo_root, bid)`. Refuse if any `bid` does not resolve.
   - Inheritance across all resolved items `[item_1, ..., item_k]`:
     - `priority`: if `--priority` is omitted, rank present item priorities using `{"low": 1, "medium": 2, "high": 3}` and select the highest; if none carry a priority, refuse with the existing missing-`--priority` message.
     - `work_kind`: if `--work-kind` is omitted, collect distinct non-empty `item.kind` values. If exactly one distinct value exists, inherit it; if multiple distinct values exist, refuse naming the conflicting values and instructing the caller to pass `--work-kind`; if none exist, refuse with the existing missing-`--work-kind` message.
     - `blocks_release`: collect non-empty `item.blocks_release` values. If none exist, `blocks_release = None`. If all present gates represent the same release according to `check_engine._same_release(repo_root, first_gate, gate)`, inherit `first_gate`. If any two gates differ, refuse naming the conflicting backlog IDs and release gates.
   - Store `fields["from_backlog"] = ", ".join(fb_ids)`.
   - Update `--from-backlog` help strings in `agent_workflows/cli.py` (`aw ipd scaffold`, `aw ipd set`, `aw specs set`) to document comma-separated backlog IDs (zero em or en dashes).

2. **Multi-ID `--from-backlog` in `agent_workflows/status_set.py` (`E-02`)**:
   - Add `_normalize_from_backlog_flag(value: str | None) -> tuple[str | None, str | None]` returning `(canonical_or_sentinel, error_or_None)`:
     - Returns `(None, None)` when `value is None`.
     - Returns `("-", None)` when `value.strip() == "-"`.
     - Otherwise classifies via `ipd_schema.classify_from_backlog(value)`: returns `(", ".join(cls.ids), None)` on `SOURCE_LINK_USABLE`, or `(None, <clear error naming malformed or duplicate tokens>)` otherwise.
   - In pre-write validation (`main`) and `_apply_metadata_fields`: validate every ID in the parsed tuple against `backlog.existing_backlog_ids(repo_root)` (preserving the existing non-empty corpus guard) and refuse exit 2 naming any unresolvable ID before mutating any artifact.
   - Update `inherited_backlog_release_gate(carrier_blocks_release, repo_root, from_backlog, blocks_release, ...)`:
     - Parse all IDs with `ipd_schema.parse_from_backlog_ids(from_backlog)`.
     - Skip when `blocks_release is not None` or `carrier_blocks_release is not None` or no IDs exist.
     - Look up `_backlog.blocks_release_of_item(Path(repo_root), bid)` for each `bid`. Collect `(bid, gate)` pairs where `gate` is non-empty.
     - If zero gated items exist, return `None`.
     - If all gated items agree via `check_engine._same_release(Path(repo_root), first_gate, gate)`, print the inheritance note naming the source item(s) and return `first_gate`.
     - If two gated items disagree, raise `ValueError` naming the conflicting items and gates so `status_set` refuses cleanly with exit 2 unless the operator resolves the mismatch explicitly.

3. **Production checks membership in `agent_workflows/production_checks.py` (`E-03`)**:
   - Add `_from_backlog_ids_from_state(st: Any) -> tuple[str, ...]` delegating to `_lint.S.parse_from_backlog_ids((getattr(st, "fields", None) or {}).get("from_backlog"))`.
   - Update `_from_backlog_from_state(st: Any) -> str | None` to return `", ".join(ids)` when `ids` is non-empty, else `None`.
   - Update `existing_handoff_plans`: match `source_id6.lower() in {x.lower() for x in _from_backlog_ids_from_state(st)}`.
   - Update `plan_conformance`: match `expected_origin_id6 in _from_backlog_ids_from_state(st)` when `expected_origin_field == "From-Backlog"`.
   - Update `backlog_graduate_count`: treat a newly created plan as linked when `item_id6 in _from_backlog_ids_from_state(st)`.
   - Update `tests/test_readers_review_modules.py` to expect `"bk1001, bk1002"` for valid multi-ID input and `None` for invalid tokens (for example `"bk1001, not-valid"`).

4. **Multi-item runner backlog close in `agent_workflows/runner_shared.py` (`E-04`)**:
   - Add `_from_backlog_ids(raw: Any) -> tuple[str, ...]` delegating to `ipd_schema.parse_from_backlog_ids(raw)`.
   - Update `_read_from_backlog` and `_from_backlog_from_state` to use `ipd_schema.parse_from_backlog_ids` and return `", ".join(ids)` when non-empty, else `None`.
   - In `process_backlog_close`:
     - Extract `item_ids = _from_backlog_ids(item.get("from_backlog"))`. Return early if empty.
     - Compute `earned_paths`, `overrides`, `isolated`, `staged_ext_lane`, and `is_ext_records` once for the executed plan.
     - Maintain `prior_closes = dict(item.get("backlog_closes") or {})`. For single-ID re-entry, preserve existing behavior.
     - For each `item_id6` in `item_ids`:
       - If `prior_closes.get(item_id6, {}).get("closed")` is already `True`, keep that record without re-closing.
       - Otherwise run the existing per-item evaluation (`evaluate_backlog_close`), staging/external-records deferral check, `close_backlog_item`, `commit_backlog_close`, integrity self-check, event emission (`backlog-item-closed`, `backlog-item-left-open`, `backlog-close-refused`, or `backlog-close-deferred-post-integration`), and console print.
     - When `len(item_ids) == 1`: set `item["backlog_close"] = per_item_records[item_ids[0]]` (exact legacy schema).
     - When `len(item_ids) > 1`: store `item["backlog_closes"] = per_item_records` and set `item["backlog_close"]` to:
       - `"items"`: `list(item_ids)`
       - `"closed"`: `all(r.get("closed") for r in per_item_records.values())`
       - `"any_closed"`: `any(r.get("closed") for r in per_item_records.values())`
       - `"closed_items"`: `[bid for bid in item_ids if per_item_records[bid].get("closed")]`
       - `"open_items"`: `[bid for bid in item_ids if not per_item_records[bid].get("closed")]`
       - `"commits"`: `[r["commit"] for r in per_item_records.values() if r.get("commit")]`
       - `"commit"`: last non-empty commit SHA in `"commits"`, or `None`
       - `"wrote_in"`: `"lane" if isolated else "main"` (or explicit `wrote_in`)
       - `"reason"`: concise summary of closed and open item counts.
   - In `perform_coordinator_backlog_close`:
     - Extract `item_ids = _from_backlog_ids(item.get("from_backlog"))`; return early if empty.
     - Inside `_try_raced_close`, after `process_backlog_close(..., lane_repo=coord.path)`:
       - For multi-ID records, check `has_closed = bool(record.get("any_closed") or record.get("closed"))` and `commit_sha = record.get("commit")`.
       - If `not has_closed`, return `(True, "not-closed")`.
       - If `commit_sha` is present, land `commit_sha` via `ipd_lifecycle.land_worktree_commit(repo, commit_sha, expected_base=cur_base)`. On `RECONCILED_OK`, preserve individual `closed` states (so an item that stayed `waiting-on-carriers` remains `closed=False` while closed items stay `closed=True` and carry the landing record). On `RECONCILED_REFUSED` or `RECONCILED_RACED` exhaustion, flip only the newly-attempted closed items back to `closed=False` with the landing failure detail and emit `backlog-close-refused`.
   - In `collect_unclosed_items`:
     - Build `closed_in_run` by checking every `bid` in `_from_backlog_ids(item.get("from_backlog"))` against per-item records in `item.get("backlog_closes")` (falling back to `item.get("backlog_close")` when single-ID).
     - Iterate every `bid` in `_from_backlog_ids(item.get("from_backlog"))` per queue entry, skipping any `bid` in `closed_in_run` or done on disk, and classify each remaining open `bid` using its own per-item close record (`backlog_closes.get(bid)` or single-ID `backlog_close`).

5. **Behavioral tests and validation (`E-05`)**:
   - Create `tests/test_multi_from_backlog_cli_and_runner.py` covering every CLI authoring, setter, graduation, production-check, split-transfer, and runner multi-item close scenario listed in `E-05`.

## Deferred / out of scope (with reason)

- Core schema, metadata lineage projection, `releases.check_from_backlog`, and `check_engine` carrier indexing: implemented in upstream child `34yew-cit60` (Order 01).
  - Carrier-Declined: prerequisite work implemented upstream in child `34yew-cit60` (`Item-Dependencies: executed:34yew-cit60`), not a post-plan obligation.
- Discharged artifact gate visibility in `aw attention`, runner discharged-gate follow-up reporting, and consolidated `CHANGELOG.md` entry: assigned to downstream child `87qas-dah17` (Order 03).
  - Carrier: 87qas-dah17

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/production_checks.py`, `agent_workflows/runner_shared.py`, `tests/test_readers_review_modules.py`, and `tests/test_multi_from_backlog_cli_and_runner.py` are modified.
- Under-scope: none. Per-host drivers (`oc.py`, `agy.py`, `codex.py`, `kiro.py`) delegate backlog close to `runner_shared.py`, and `review_split.py` already transfers `from_backlog` verbatim.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_multi_from_backlog_cli_and_runner.py tests/test_readers_review_modules.py` (all tests pass, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py tests/test_backlog_close_host_label.py tests/test_from_backlog_cardinality.py tests/test_multi_from_backlog_core.py` (existing and Order 01 suites remain green)
3. `python3 -m pytest` (bare core suite, 0 failures)
4. `make typecheck` (0 mypy errors)
5. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-02-54may-zog54-support-multi-id-from-backlog-in-cli-authoring-setters-produ.ipd.md`

## Spec / documentation sync

Updates `--from-backlog` CLI `--help` text in `agent_workflows/cli.py`. Downstream child `87qas-dah17` (Order 03) adds the consolidated `CHANGELOG.md` entry once the full Set lands.

## Open questions

None. Multi-ID CLI inheritance rules (highest priority, unanimous work kind or explicit `--work-kind`, unanimous release gate or fail-closed conflict refusal) and independent per-item runner close evaluation follow directly from backlog item `20voc-xoc18` and existing fail-closed release-gate invariants in `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, and `agent_workflows/runner_shared.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py` output confirming `aw ipd scaffold --from-backlog id1,id2` inherits highest priority, agreeing work kind, and agreeing release gate, refuses conflicting work kinds, conflicting release gates, duplicates, malformed tokens, or unknown IDs before allocation, and updates `--from-backlog` help text cleanly.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py` output confirming `aw ipd set --from-backlog id1,id2` and `aw specs set --from-backlog id1,id2` validate all IDs before mutation, clear on `-`, inherit matching release gates, refuse conflicting release gates with exit 2, and allow `aw backlog set graduated` for every linked backlog item.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_readers_review_modules.py tests/test_multi_from_backlog_cli_and_runner.py` output confirming `production_checks` (`_read_from_backlog`, `existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) accepts multi-ID `From-Backlog` plans and rejects malformed values.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py` output confirming multi-ID `process_backlog_close`, `perform_coordinator_backlog_close`, and `collect_unclosed_items` close every eligible backlog carrier, keep siblings with unexecuted carriers open with `waiting-on-carriers`, close deferred siblings on subsequent execution without double-closing, and preserve single-ID backward compatibility across `oc` and `agy`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_multi_from_backlog_cli_and_runner.py` output (100% pass, `0 unlisted slow tests`), bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-02-54may-zog54-support-multi-id-from-backlog-in-cli-authoring-setters-produ.ipd.md` output, and `git show --stat` of the `aw commit 54may-zog54` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/54may-zog54.jsonl`), after upstream child `34yew-cit60` has reached `executed`, and after running `aw ipd begin 54may-zog54 --actor <agent/model>` to freeze the scope and baseline commit.

Scope fence (declared in `.aw/records/meta/54may-zog54.jsonl`): `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/production_checks.py`, `agent_workflows/runner_shared.py`, `tests/test_readers_review_modules.py`, and `tests/test_multi_from_backlog_cli_and_runner.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste real command output into `V-01` through `V-05`; never mark a `V-*` item `pass` from memory.

Commits: commit only scoped paths through `aw commit 54may-zog54 -- <paths>`; never push, never tag.

Lifecycle: finalize only through `aw ipd finalize 54may-zog54 --actor <agent/model> --message <summary> --apply` after all `E-*` items are `performed`, all `V-*` items are `pass`, and `aw ipd lint --phase pre-transition` reports `conforming` (never use raw `git mv` to `executed/`).

---
id: 54may-zog54
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/54may-zog54.jsonl; use `aw show 54may-zog54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support multi-ID From-Backlog in CLI authoring, setters, production checks, and runner backlog close

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Build on child `34yew-cit60` (Order 01) to complete multi-ID `- From-Backlog:` support across the Command Line Interface (CLI) authoring verbs (`aw ipd scaffold`, `aw ipd set`, and `aw specs set`, plus programmatic `status_set.run_set_command`), runner production checks (`agent_workflows/production_checks.py`), and the runner backlog-close pipeline (`agent_workflows/runner_shared.py`). This lets authors link one Implementation Plan Document (IPD) to multiple backlog artifact identifiers (`id6` or `id10`), and lets executing that plan evaluate and close every eligible graduated backlog carrier while leaving carriers with unexecuted sibling plans open with `waiting-on-carriers`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-ID `--from-backlog` CLI authoring, setters, and production checks

- [x] E-01 Update `agent_workflows/ipd_authoring.py` and `agent_workflows/cli.py` so `aw ipd scaffold --from-backlog` accepts comma-separated backlog IDs with deterministic inheritance and fail-closed conflict refusal.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_authoring.py::run_scaffold` inspects `--from-backlog` whenever `from_backlog is not None`, normalizes each comma-separated token via `artifact_core.normalize_artifact_id_lookup` and classifies via `ipd_schema.classify_from_backlog` before `_setid_length_guard` and before allocating a plan ID, refuses empty strings, absent sentinels, malformed tokens, empty segments, duplicates (including case/compact duplicates), or unresolvable backlog IDs before writing any file, passes all canonical IDs into `forbidden_ids` of `_setid_length_guard`, inherits the highest priority (`high > medium > low`) when `--priority` is omitted, inherits `work_kind` when all items carrying one agree (refusing with an explicit prompt to pass `--work-kind` on disagreement), inherits `blocks_release` when all gated items resolve to the same release via `check_engine._same_release` (refusing on conflicting release gates across items), and stores canonical `", ".join(fb_ids)` in `fields["from_backlog"]` and `build_skeleton`. `agent_workflows/cli.py` updates `--from-backlog` help text on `aw ipd scaffold`, `aw ipd set`, and `aw specs set` with plain hyphens and no em or en dashes.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/status_set.py` so `aw ipd set`, `aw specs set`, and programmatic `status_set.run_set_command` accept comma-separated `--from-backlog` lists, validate every ID and release-gate inheritance conflict atomically before writing, and preserve descriptive-safety and compact-ID compatibility.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/status_set.py` adds `_normalize_from_backlog_flag` for `--from-backlog` (keeping `_normalize_id_flag` unchanged for single-ID flags such as `--from-spec`), runs `refuse_unsafe_descriptive("aw set", "--from-backlog", raw_fb, bound_length=False)` before token parsing (and sets `bound_length=False` for `--from-backlog` in the descriptive-safety check loop so newlines/control characters fail with the exact `--from-backlog`/`newline` message while long multi-ID lists are not capped at 300 characters), accepts `-` to clear `from_backlog`, normalizes each comma-separated token via `artifact_core.normalize_artifact_id_lookup` before `ipd_schema.classify_from_backlog`, refuses exit 2 before any mutation on empty segments, malformed tokens, duplicates, or any ID absent from `backlog.existing_backlog_ids` (preserving the non-empty corpus guard), stores canonical `", ".join(ids)`, updates `inherited_backlog_release_gate` to inspect every listed backlog ID (inheriting a shared release gate when no explicit `--blocks-release` or existing carrier gate is set, and raising `ValueError` naming conflicting items and gates on disagreement), and runs a pre-flight release-gate conflict check across resolved `matched_records` in `run_set_command` before the write loop so conflicting gates exit 2 atomically without mutating any record or raising an unhandled traceback.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/production_checks.py` and `tests/test_readers_review_modules.py` so production checks test backlog ID membership on multi-ID `From-Backlog` plans.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/production_checks.py` adds `_from_backlog_ids_from_state(st) -> tuple[str, ...]` (delegating to `_lint.S.parse_from_backlog_ids`), updates `_from_backlog_from_state` and `_read_from_backlog` to return canonical `", ".join(ids)` or `None`, and updates `existing_handoff_plans`, `plan_conformance`, and `backlog_graduate_count` (`BACKLOG-GRADUATE-COUNT`) to check `item_id6 in ids` (case-insensitive where existing code lowercases) rather than string equality. `tests/test_readers_review_modules.py` updates its `_read_from_backlog` comma-list assertion to expect `"bk1001, bk1002"` and verifies malformed tokens still return `None`.
  - Execution state: performed

### Task group 2: Multi-item runner backlog close and behavioral tests

- [x] E-04 Update `agent_workflows/runner_shared.py` to evaluate, close, land, and report every backlog ID carried on a multi-ID `From-Backlog` plan.
  - Depends on: E-02, E-03
  - Expected outcome: `agent_workflows/runner_shared.py` adds `_from_backlog_ids(raw) -> tuple[str, ...]` (delegating to `ipd_schema.parse_from_backlog_ids`), updates `_read_from_backlog` and `_from_backlog_from_state` to preserve canonical `", ".join(ids)` (or `None` when absent/malformed), updates `process_backlog_close` to resolve `wrote_in` once before the per-ID loop (avoiding popping `item["_wrote_in"]` only on the first ID), evaluate and close every eligible `item_id6` independently (skipping items already closed on a prior pass, preserving exact single-ID `item["backlog_close"]` dict shape when `len(ids) == 1`, and recording per-item results in `item["backlog_closes"]` plus an aggregate summary in `item["backlog_close"]` when `len(ids) > 1`), updates `perform_coordinator_backlog_close` to snapshot/restore `item["backlog_close"]` and `item["backlog_closes"]` across `RECONCILED_RACED` retries, land ONLY commits newly created during the current coordinator attempt (never re-landing an ancestor commit from an earlier lane pass, which `land_worktree_commit` would classify as `RECONCILED_RACED`), propagate landing status only to newly closed items plus the aggregate summary, and roll back only newly attempted items on `RECONCILED_REFUSED` or `RECONCILED_RACED` exhaustion while recomputing summary fields; and updates `classify_unclosed` (which backs `unclosed_backlog_items`, `render_unclosed_report`, and `record_unclosed_backlog_items`) to evaluate each individual `item_id6` so closed items are excluded while unclosed siblings report their exact cause (`waiting-on-carriers` or refusal).
  - Execution state: performed

- [x] E-05 Update `tests/test_from_backlog_cardinality.py`, add behavioral tests in `tests/test_multi_from_backlog_cli_and_runner.py`, run full validation, and commit scoped paths via `aw commit 54may-zog54`.
  - Depends on: E-04
  - Expected outcome: `tests/test_from_backlog_cardinality.py::test_cross_reader_parity_matrix` restores full three-way multi-ID parity across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog`. `tests/test_multi_from_backlog_cli_and_runner.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` and zero source-code inspection) verifies: (1) `aw ipd scaffold --from-backlog id1,id2` inheritance (priority, work kind, release gate, compact `id10` normalization) and refusal on conflicting work kinds, conflicting release gates, empty strings, duplicates, malformed tokens, or dangling IDs; (2) `aw ipd set --from-backlog id1,id2`, `aw specs set --from-backlog id1,id2`, clearing with `-`, atomic exit-2 refusal on conflicting release gates across multi-target batches without partial writes, newline injection refusal preserving `--from-backlog`/`newline` output, and `aw backlog set graduated` for every linked backlog item; (3) `production_checks` (`existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) and `review_split` provenance transfer on multi-ID plans; (4) `runner_shared.process_backlog_close`, `perform_coordinator_backlog_close` (including `RECONCILED_RACED` retry recovery, post-integration partial-close non-re-landing of prior lane commits, and consistent `wrote_in` across all items), and `classify_unclosed` / `unclosed_backlog_items` across both single-ID backward compatibility and multi-ID partial/complete close (item A closes `done` while item B with an unexecuted sibling stays `graduated` with `waiting-on-carriers`, then B closes `done` once the sibling executes without re-closing A) through both `oc` and `agy` runner entrypoints. Targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` pass, and `aw commit 54may-zog54` commits only declared `Scope-Paths`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared runner delegation**: All four runner modules (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) delegate `_read_from_backlog`, `process_backlog_close`, `perform_coordinator_backlog_close`, and `collect_unclosed_items` to `agent_workflows/runner_shared.py`, so implementing multi-ID close in `runner_shared.py` covers all hosts without modifying per-host driver files.
- **Provenance transfer on plan split already preserves strings and lists**: `agent_workflows/review_split.py::TRANSFER_FIELDS` copies `from_backlog` verbatim when non-empty and not `"-"`, so multi-ID `from_backlog` transfers automatically when a plan splits; `E-05` verifies this behavior without editing `review_split.py`.
- **Single-ID `backlog_close` backward compatibility**: Existing tests in `tests/test_runner_backlog_close_behavior.py`, `tests/test_orchestrator_retire_closes_backlog.py`, and `tests/test_backlog_close_host_label.py` read `item["backlog_close"]["item"]`, `item["backlog_close"]["closed"]`, `item["backlog_close"]["reason"]`, and `item["backlog_close"]["commit"]` on single-ID plans. Keeping the exact single-ID `item["backlog_close"]` structure when `len(ids) == 1` preserves 100% compatibility while `item["backlog_closes"]` plus the summary `item["backlog_close"]` handles `len(ids) > 1`.
- **Pre-write refusal parity**: Both `agent_workflows/ipd_authoring.py::run_scaffold` (`aw ipd scaffold`) and `agent_workflows/status_set.py::run_set_command` (`aw ipd set` and `aw specs set`; untyped `aw set` in `agent_workflows/cli.py` does not declare `--from-backlog`) validate `--from-backlog` before allocating IDs or mutating any file, exiting 2 on invalid or unresolvable input. Descriptive-safety validation (`refuse_unsafe_descriptive` for newlines/control characters) runs before token classification so `tests/test_specs_releases_descriptive_safety.py::test_specs_set_from_backlog_injection_refused` keeps its exact `--from-backlog`/`newline` refusal contract, and per-token normalization via `artifact_core.normalize_artifact_id_lookup` preserves compact `id10` support tested in `tests/test_artifact_id_tree_readers.py`.
- **Existing reader test pins**: `tests/test_readers_review_modules.py::TestProductionChecksReaders.test_production_checks_handoff_and_helper_readers` currently asserts `production_checks._read_from_backlog` returns `None` for `"bk1001, bk1002"` (`E-03` updates it), and Order 01 (`34yew-cit60`) left `tests/test_from_backlog_cardinality.py::test_cross_reader_parity_matrix` awaiting Order 02 to restore three-way multi-ID parity across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog` (`E-05` completes that parity).
- **Behavioral tests only (`GEMINI.md` Rule 6)** and **Symbol citations (`IPD-C801`)**: Use `RecordBuilder`, execute real functions/CLIs, avoid `inspect`/`ast`, and cite symbols rather than bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Plan scaffolding (`agent_workflows/ipd_authoring.py::run_scaffold`, `agent_workflows/cli.py`) | Treats `--from-backlog` as one raw ID passed directly to `backlog.find_item` and `_setid_length_guard`, and skips empty string `""`. | Normalize comma-separated `--from-backlog` tokens via `artifact_core.normalize_artifact_id_lookup` and classify via `ipd_schema.classify_from_backlog` before `_setid_length_guard`, validate every ID, inherit priority, work kind, and release gate deterministically across all items, and refuse conflicts or invalid IDs before allocation. |
| F-02 | Status setters (`agent_workflows/status_set.py::inherited_backlog_release_gate`, `_prepare_status_change`, `run_set_command`) | Normalizes `--from-backlog` as one token via `_normalize_id_flag`, checks `fb_val not in known_backlog`, bounds `--from-backlog` at 300 chars, and lacks a `ValueError` catch around `_prepare_status_change` / `apply_status_change`. | Run `refuse_unsafe_descriptive(..., bound_length=False)` first, parse and normalize comma-separated `--from-backlog` lists, validate every ID, store canonical `", ".join(ids)`, evaluate release-gate inheritance across every listed ID, and catch conflicting release gates in `run_set_command` pre-flight so exit 2 fires atomically with zero writes. |
| F-03 | Production checks (`agent_workflows/production_checks.py::_from_backlog_from_state`, `existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) | Reads a single `From-Backlog` ID and tests `== item_id6`, rejecting any multi-ID plan as unlinked. | Extract `tuple[str, ...]` via `_from_backlog_ids_from_state` and test `item_id6 in ids`; update `tests/test_readers_review_modules.py`. |
| F-04 | Runner backlog close (`agent_workflows/runner_shared.py::_read_from_backlog`, `_from_backlog_from_state`, `process_backlog_close`, `perform_coordinator_backlog_close`, `classify_unclosed`, `unclosed_backlog_items`) | Reads only one ID via `classify_source_link`, pops `item["_wrote_in"]` inside close logic, closes only one item, stores one `item["backlog_close"]` dict, assumes `closed == True` iff a single commit should land, and iterates one `from_backlog` ID in `classify_unclosed`. | Parse all IDs via `_from_backlog_ids`, resolve `wrote_in` once per call, evaluate and close each item independently in `process_backlog_close`, store per-item results in `item["backlog_closes"]` plus backward-compatible `item["backlog_close"]`, snapshot/restore across `RECONCILED_RACED` retries and land only commits newly created in the current coordinator attempt in `perform_coordinator_backlog_close`, and classify each item individually in `classify_unclosed`. |

## Proposed changes (ordered, validatable)

### Multi-ID runner backlog close and coordinator landing flow

The flowchart below shows how `process_backlog_close`, `perform_coordinator_backlog_close`, and `classify_unclosed` evaluate a plan carrying one or more `From-Backlog` IDs. The numbered sections and `E-01` through `E-05` are normative.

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
    L --> M{"Coordinator worktree and >=1 newly closed commit?"}
    M -->|Yes| N["land_worktree_commit(repo, new_tip_sha, expected_base); restore snapshot on RACED"]
    M -->|No| O["classify_unclosed reports only remaining open ids"]
    N --> O
```

### Detailed changes

1. **Multi-ID `--from-backlog` in `agent_workflows/ipd_authoring.py::run_scaffold` and `agent_workflows/cli.py` (`E-01`)**:
   - When `from_backlog is not None` (so `--from-backlog ""` is also caught and refused), split raw input on commas, reject any empty segment, normalize each token with `_core.normalize_artifact_id_lookup` (preserving compact `id10` and uppercase inputs and rejecting any unnormalizable token), and classify the normalized comma-joined string with `ipd_schema.classify_from_backlog`.
   - If verdict is not `SOURCE_LINK_USABLE` (for example empty string, absent sentinel passed to scaffold, malformed token, empty segment, or duplicate ID including case/compact duplicates), refuse via `_refuse_scaffold` before `_setid_length_guard` and before allocating any plan ID.
   - Set `canonical_from_backlog = ", ".join(fb_ids)` and pass `forbidden_ids=set(fb_ids)` into `_setid_length_guard`.
   - Look up every `bid` in `fb_ids` via `backlog.find_item(repo_root, bid)`. Refuse via `_refuse_scaffold` if any `bid` does not resolve.
   - Inheritance across all resolved items `[item_1, ..., item_k]`:
     - `priority`: if `--priority` is omitted, rank present item priorities using `{"low": 1, "medium": 2, "high": 3}` and select the highest; if none carry a priority, refuse with the existing missing-`--priority` message.
     - `work_kind`: if `--work-kind` is omitted, collect distinct non-empty `item.kind` values. If exactly one distinct value exists, inherit it; if multiple distinct values exist, refuse naming the conflicting values and instructing the caller to pass `--work-kind`; if none exist, refuse with the existing missing-`--work-kind` message.
     - `blocks_release`: collect non-empty `item.blocks_release` values. If none exist, `blocks_release = None`. If all present gates represent the same release according to `check_engine._same_release(repo_root, first_gate, gate)`, inherit `first_gate`. If any two gates differ, refuse naming the conflicting backlog IDs and release gates.
   - Store `fields["from_backlog"] = canonical_from_backlog` and pass `from_backlog=canonical_from_backlog` to `build_skeleton`.
   - Update `--from-backlog` help strings in `agent_workflows/cli.py` (`aw ipd scaffold`, `aw ipd set`, `aw specs set`) to document comma-separated backlog IDs (zero em or en dashes).

2. **Multi-ID `--from-backlog` in `agent_workflows/status_set.py` (`E-02`)**:
   - Add `_normalize_from_backlog_flag(value: str | None) -> tuple[str | None, str | None]` returning `(canonical_or_sentinel, error_or_None)`:
     - Returns `(None, None)` when `value is None`.
     - Returns `("-", None)` when `value.strip() == "-"`.
     - Splits `value` on commas, rejects empty segments, normalizes each token via `_core.normalize_artifact_id_lookup` (preserving compact `id10` and uppercase inputs tested in `tests/test_artifact_id_tree_readers.py`), and classifies via `_ipd_schema.classify_from_backlog`: returns `(", ".join(cls.ids), None)` on `SOURCE_LINK_USABLE`, or `(None, <clear error naming --from-backlog and the malformed or duplicate token>)` otherwise.
   - In `run_set_command` pre-write validation:
     - First run `_refuse_unsafe_descriptive("aw set", "--from-backlog", raw_fb, bound_length=False)` when `raw_fb` is a string (and change `--from-backlog`'s entry in the descriptive-safety loop to `bound_length=False`), so newline/control-character injections fail at exit 2 with `--from-backlog` and `newline` (preserving `tests/test_specs_releases_descriptive_safety.py::test_specs_set_from_backlog_injection_refused`) while long multi-ID lists are not rejected by the 300-char scalar cap.
     - Next run `_normalize_from_backlog_flag(raw_fb)`: on error, report via `term.status("fail", ...)` (or `_emit_exit2` under `--agent`/`--json`) and return exit 2 before resolving or mutating any target.
     - When canonical `fb_val` is not `None` and not `"-"`, validate every ID in `_ipd_schema.parse_from_backlog_ids(fb_val)` against `backlog.existing_backlog_ids(repo_root)` (preserving the existing non-empty corpus guard) and refuse exit 2 naming any unresolvable ID before mutating any artifact.
   - Update `inherited_backlog_release_gate(carrier_blocks_release, repo_root, from_backlog, blocks_release, ...)`:
     - Parse all IDs with `_ipd_schema.parse_from_backlog_ids(from_backlog)`.
     - Skip when `blocks_release is not None` or `carrier_blocks_release is not None` or no IDs exist.
     - Look up `_backlog.blocks_release_of_item(Path(repo_root), bid)` for each `bid`. Collect `(bid, gate)` pairs where `gate` is non-empty.
     - If zero gated items exist, return `None`.
     - If all gated items agree via `check_engine._same_release(Path(repo_root), first_gate, gate)`, print the inheritance note naming the source item(s) and return `first_gate`.
     - If two gated items disagree, raise `ValueError` naming the conflicting items and gates.
   - In `run_set_command` pre-flight (after resolving `matched_records` and BEFORE the spec preview / write loop): when `fb_val` is set (not `None`, not `"-"`) and `args.blocks_release` is `None`, check every target record whose current `blocks_release` is `None` via `inherited_backlog_release_gate(..., quiet=True)`, catching `ValueError` and refusing atomically with exit 2 (using `_emit_exit2` / `term.status("fail", ...)`) so zero records are mutated and no unhandled traceback can escape `_prepare_status_change` or `apply_status_change`.
   - In `_prepare_status_change`: validate via `_normalize_from_backlog_flag` (raising `ValueError` for direct programmatic callers on invalid/unresolvable IDs) and call the updated `inherited_backlog_release_gate`.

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
     - Compute `earned_paths`, `overrides`, `isolated`, `staged_ext_lane`, `is_ext_records`, and `resolved_wrote_in = wrote_in if wrote_in is not None else (item.pop("_wrote_in", None) or ("lane" if isolated else "main"))` ONCE before the per-ID loop so every item in a multi-ID plan records the same `wrote_in` value (preventing `item.pop("_wrote_in", None)` from clearing the value after the first ID).
     - Maintain `prior_closes = dict(item.get("backlog_closes") or {})`. For single-ID re-entry, preserve existing behavior.
     - For each `item_id6` in `item_ids`:
       - If `prior_closes.get(item_id6, {}).get("closed")` is already `True`, keep that record without re-closing.
       - Otherwise run the existing per-item evaluation (`evaluate_backlog_close`), staging/external-records deferral check, `close_backlog_item`, `commit_backlog_close`, integrity self-check, event emission (`backlog-item-closed`, `backlog-item-left-open`, `backlog-close-refused`, or `backlog-close-deferred-post-integration`), and console print, using `resolved_wrote_in`.
     - Add a small helper `_summarize_backlog_closes(item_ids, per_item_records, wrote_in)` so both `process_backlog_close` and `perform_coordinator_backlog_close` compute identical aggregate summaries:
       - When `len(item_ids) == 1`: set `item["backlog_close"] = per_item_records[item_ids[0]]` (exact legacy schema).
       - When `len(item_ids) > 1`: store `item["backlog_closes"] = per_item_records` and set `item["backlog_close"]` to:
         - `"items"`: `list(item_ids)`
         - `"closed"`: `all(r.get("closed") for r in per_item_records.values())`
         - `"any_closed"`: `any(r.get("closed") for r in per_item_records.values())`
         - `"closed_items"`: `[bid for bid in item_ids if per_item_records[bid].get("closed")]`
         - `"open_items"`: `[bid for bid in item_ids if not per_item_records[bid].get("closed")]`
         - `"commits"`: `[r["commit"] for r in per_item_records.values() if r.get("commit")]`
         - `"commit"`: last non-empty commit SHA in `"commits"`, or `None`
         - `"wrote_in"`: `resolved_wrote_in`
         - `"reason"`: concise summary of closed and open item counts.
   - In `perform_coordinator_backlog_close`:
     - Extract `item_ids = _from_backlog_ids(item.get("from_backlog"))`; return early if empty.
     - Before entering `_try_raced_close`, snapshot `pre_close = copy.deepcopy(item.get("backlog_close"))` and `pre_closes = copy.deepcopy(item.get("backlog_closes"))` (and capture `already_closed_ids`: for multi-ID, `{bid for bid, r in (pre_closes or {}).items() if r.get("closed")}`; for single-ID, `{item_ids[0]}` if `(pre_close or {}).get("closed")` else `set()`).
     - At the start of each `_try_raced_close` attempt (before calling `process_backlog_close(..., lane_repo=coord.path)`), restore `item["backlog_close"]` and `item["backlog_closes"]` from `(pre_close, pre_closes)` so a `RECONCILED_RACED` retry in a fresh worktree re-closes every item that was NOT yet landed on `main` rather than skipping items marked closed in the discarded raced worktree.
     - After `process_backlog_close(..., lane_repo=coord.path)`:
       - Identify `newly_closed_ids = [bid for bid in item_ids if bid not in already_closed_ids and per_item_record(bid).get("closed")]` and `new_commits = [per_item_record(bid).get("commit") for bid in newly_closed_ids if per_item_record(bid).get("commit")]`.
       - If `not newly_closed_ids`, return `(True, "not-closed")` immediately (never calling `land_worktree_commit` on a stale commit SHA left over from an earlier lane pass).
       - Require a non-empty tip commit SHA (`commit_sha = new_commits[-1]` when `new_commits` is non-empty, else mark `newly_closed_ids` refused with `"rejected"` landing and recompute the aggregate summary).
       - Land `commit_sha` via `ipd_lifecycle.land_worktree_commit(repo, commit_sha, expected_base=cur_base)`.
       - On `RECONCILED_OK`: attach `"landing"` to each `newly_closed_ids` record (and to `item["backlog_close"]`), keeping previously closed items intact and previously open items `closed=False`.
       - On `RECONCILED_REFUSED` or unexpected landing status: flip ONLY `newly_closed_ids` back to `closed=False` with the landing failure detail, recompute `item["backlog_close"]` via `_summarize_backlog_closes` (so any item already closed on an earlier pass stays `closed=True`), and emit `backlog-close-refused` per refused item (preserving `"backlog_item": item_ids[0]` for single-ID).
       - On `RECONCILED_RACED`: if retrying (`rebuild_on_race and raced_attempts < max_raced_attempts`), return `(False, landing)` (the next attempt restores `(pre_close, pre_closes)` before running in the fresh worktree). On exhaustion, flip ONLY `newly_closed_ids` back to `closed=False` with the raced detail, recompute `item["backlog_close"]`, and emit `backlog-close-refused`.
   - In `classify_unclosed` (which backs `unclosed_backlog_items`, `render_unclosed_report`, and `record_unclosed_backlog_items`):
     - Build `closed_in_run` by checking every `bid` in `_from_backlog_ids(item.get("from_backlog"))` against per-item records in `item.get("backlog_closes")` (falling back to `item.get("backlog_close")` when single-ID).
     - Iterate every `bid` in `_from_backlog_ids(item.get("from_backlog"))` per queue entry, skipping any `bid` in `closed_in_run` or done on disk, and classify each remaining open `bid` using its own per-item close record (`backlog_closes.get(bid)` or single-ID `backlog_close`).

5. **Behavioral tests and validation (`E-05`)**:
   - Update `tests/test_from_backlog_cardinality.py::test_cross_reader_parity_matrix` to assert three-way multi-ID parity across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog`.
   - Create `tests/test_multi_from_backlog_cli_and_runner.py` covering every CLI authoring, setter, graduation, production-check, split-transfer, and runner multi-item close scenario listed in `E-05`.

## Deferred / out of scope (with reason)

- Core schema, metadata lineage projection, `releases.check_from_backlog`, and `check_engine` carrier indexing: implemented in upstream child `34yew-cit60` (Order 01).
  - Carrier-Declined: prerequisite work implemented upstream in child `34yew-cit60` (`Item-Dependencies: executed:34yew-cit60`), not a post-plan obligation.
- Discharged artifact gate visibility in `aw attention`, runner discharged-gate follow-up reporting, and consolidated `CHANGELOG.md` entry: assigned to downstream child `87qas-dah17` (Order 03).
  - Carrier: 87qas-dah17

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/production_checks.py`, `agent_workflows/runner_shared.py`, `tests/test_readers_review_modules.py`, `tests/test_from_backlog_cardinality.py`, and `tests/test_multi_from_backlog_cli_and_runner.py` are modified (8 files, within `IPD-Z603`).
- Under-scope: none. Per-host drivers (`oc.py`, `agy.py`, `codex.py`, `kiro.py`) delegate backlog close to `runner_shared.py`, and `review_split.py` already transfers `from_backlog` verbatim.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_multi_from_backlog_cli_and_runner.py tests/test_readers_review_modules.py tests/test_from_backlog_cardinality.py` (all tests pass, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py tests/test_backlog_close_host_label.py tests/test_unclosed_report_grouping.py tests/test_specs_releases_descriptive_safety.py tests/test_artifact_id_tree_readers.py tests/test_multi_from_backlog_core.py` (existing and Order 01 suites remain green)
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

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py` output confirming `aw ipd scaffold --from-backlog id1,id2` inherits highest priority, agreeing work kind, and agreeing release gate, normalizes compact `id10` inputs, refuses empty strings, conflicting work kinds, conflicting release gates, duplicates, malformed tokens, or unknown IDs before allocation, and updates `--from-backlog` help text cleanly.
  - Observed evidence: `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py` -> `6 workers [14 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 14 passed in 4.22s` (verified `TestMultiFromBacklogScaffold`: `test_scaffold_inherits_priority_kind_release_and_normalizes_compact_id10`, `test_scaffold_refuses_conflicts_and_invalid_tokens_before_allocation`, and `test_cli_help_documents_comma_separated_from_backlog_without_em_or_en_dashes`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py tests/test_specs_releases_descriptive_safety.py tests/test_artifact_id_tree_readers.py` output confirming `aw ipd set --from-backlog id1,id2` and `aw specs set --from-backlog id1,id2` validate all IDs before mutation, clear on `-`, normalize compact `id10` inputs, preserve `--from-backlog`/`newline` descriptive-safety refusals, inherit matching release gates, refuse conflicting release gates atomically with exit 2 and zero mutations across multi-target batches, and allow `aw backlog set graduated` for every linked backlog item.
  - Observed evidence: `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py tests/test_specs_releases_descriptive_safety.py tests/test_artifact_id_tree_readers.py` -> `6 workers [44 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 44 passed in 4.46s` (verified `TestMultiFromBacklogStatusSet`, `test_specs_set_from_backlog_injection_refused`, and compact `id10` normalization in `test_artifact_id_tree_readers.py`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_readers_review_modules.py tests/test_multi_from_backlog_cli_and_runner.py` output confirming `production_checks` (`_read_from_backlog`, `existing_handoff_plans`, `plan_conformance`, `backlog_graduate_count`) accepts multi-ID `From-Backlog` plans and rejects malformed values.
  - Observed evidence: `python3 -m pytest -v tests/test_readers_review_modules.py tests/test_multi_from_backlog_cli_and_runner.py` -> `6 workers [43 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 43 passed in 5.43s` (verified `TestProductionChecksReaders.test_production_checks_handoff_and_helper_readers` and `TestMultiFromBacklogProductionChecksAndSplit` covering `_read_from_backlog`, `existing_handoff_plans`, `_check_ipd_conformance` / `backlog_graduate_ipd`, `backlog_graduate_count`, and `review_split.apply_split_graph_and_retire`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py tests/test_unclosed_report_grouping.py` output confirming multi-ID `process_backlog_close`, `perform_coordinator_backlog_close` (including `RECONCILED_RACED` retry recovery, non-re-landing of prior lane commits, and uniform `wrote_in`), and `classify_unclosed` / `unclosed_backlog_items` close every eligible backlog carrier, keep siblings with unexecuted carriers open with `waiting-on-carriers`, close deferred siblings on subsequent execution without double-closing, and preserve single-ID backward compatibility across `oc` and `agy`.
  - Observed evidence: `python3 -m pytest -v tests/test_multi_from_backlog_cli_and_runner.py tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py tests/test_unclosed_report_grouping.py` -> `6 workers [68 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 68 passed in 7.22s` (verified `TestMultiFromBacklogRunnerClose` across both `oc` and `agy`, plus existing runner backlog-close, orchestrator-retirement, and unclosed-report suites).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_multi_from_backlog_cli_and_runner.py tests/test_readers_review_modules.py tests/test_from_backlog_cardinality.py` output (100% pass, `0 unlisted slow tests`, confirming three-way multi-ID parity), bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-02-54may-zog54-support-multi-id-from-backlog-in-cli-authoring-setters-produ.ipd.md` output, and `git show --stat` of the `aw commit 54may-zog54` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
    - Targeted parity and new suite (`python3 -m pytest tests/test_multi_from_backlog_cli_and_runner.py tests/test_readers_review_modules.py tests/test_from_backlog_cardinality.py`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 50 passed in 4.69s`.
    - Existing and Order 01 regression suites (`python3 -m pytest tests/test_runner_backlog_close_behavior.py tests/test_orchestrator_retire_closes_backlog.py tests/test_backlog_close_host_label.py tests/test_unclosed_report_grouping.py tests/test_specs_releases_descriptive_safety.py tests/test_artifact_id_tree_readers.py tests/test_multi_from_backlog_core.py`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 138 passed in 9.11s`.
    - Full core suite (`aw suite` running bare `python3 -m pytest`): `4656 passed, 1 skipped, 11 warnings in 101.05s (0:01:41)` (exit 0).
    - `make typecheck`: `Success: no issues found in 241 source files` (exit 0).
    - `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50}}`.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11988,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `git show --stat --format="%H %s" c1dcd9eb1f44c1d16f21332d71e65f62dc5d1c4b`: `8 files changed, 2240 insertions(+), 493 deletions(-)` (`agent_workflows/cli.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/production_checks.py`, `agent_workflows/runner_shared.py`, `agent_workflows/status_set.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_readers_review_modules.py` - exact declared `Scope-Paths`).
    - Pre-transition lint (`aw ipd lint --phase pre-transition`): `-    ◕  approved     plan        20261210-multifrombk-02-54may-zog54  [medium]  conforming` (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Open questions: none.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/54may-zog54.jsonl`) and after upstream child `34yew-cit60` has reached `executed`.

Scope fence (declared in `.aw/records/meta/54may-zog54.jsonl`): `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/production_checks.py`, `agent_workflows/runner_shared.py`, `tests/test_readers_review_modules.py`, `tests/test_from_backlog_cardinality.py`, and `tests/test_multi_from_backlog_cli_and_runner.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste real command output into `V-01` through `V-05`; never mark a `V-*` item `pass` from memory.

Commits: commit only scoped paths through `aw commit 54may-zog54 -- <paths>`; never push, never tag.

Lifecycle:
- When executing directly (standalone session, not invoked by `aw oc run` or `aw agy run`): run `aw ipd begin 54may-zog54 --actor <agent/model>` before editing, and finalize through `aw ipd finalize 54may-zog54 --actor <agent/model> --message <summary> --apply` after all `E-*` items are `performed`, all `V-*` items are `pass`, and `aw ipd lint --phase pre-transition` reports `conforming` (never use raw `git mv` to `executed/`).
- When executing inside a managed runner (`aw oc run` or `aw agy run`): the runner owns `aw ipd begin` and `aw ipd finalize`; do NOT run them. Mark every `E-*` item `performed`, paste real evidence and mark every `V-*` item `pass`, commit code and plan updates through `aw commit 54may-zog54`, and stop cleanly for the runner's integration and finalization gate.

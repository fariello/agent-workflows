---
id: 34yew-cit60
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34yew-cit60.jsonl; use `aw show 34yew-cit60`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support multi-ID From-Backlog in schema, metadata lineage, checkers, and carrier indexing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Graduate the core schema, metadata lineage, validation, and carrier-indexing half of graduated backlog item `20voc-xoc18` (`.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md`) so an Implementation Plan Document (IPD) or specification can declare two or more comma-separated backlog artifact identifiers (`id6` or canonical 10-character IDs) in `- From-Backlog:` and its companion metadata log, pass `aw ipd lint`, `aw check`, and `aw attention --check`, project one `from_backlog` lineage row per identifier, and index as a carrier under every listed backlog item.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-ID `From-Backlog` schema and metadata lineage projection

- [x] E-01 Add multi-ID `From-Backlog` parsing and classification in `agent_workflows/ipd_schema.py` while keeping `classify_source_link` single-valued for `From-Spec`.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_schema.py` defines `FromBacklogClassification`, `classify_from_backlog(value: object) -> FromBacklogClassification`, and `parse_from_backlog_ids(value: object) -> Tuple[str, ...]` built strictly on `source_link_is_absent` and `artifact_core.is_valid_artifact_id`. Absent inputs (`None`, empty string, empty list, or one of `SOURCE_LINK_ABSENT_SENTINELS`) classify as `SOURCE_LINK_ABSENT` with `ids=()`. Comma-separated strings (`"id1, id2"` or `"id1,id2"`) and sequences of strings (`["id1", "id2"]`) containing one or more unique valid artifact IDs classify as `SOURCE_LINK_USABLE` with `ids` in declaration order. Any empty comma segment (leading, trailing, or double comma), invalid artifact ID token, or duplicate ID within the declaration classifies as `SOURCE_LINK_MALFORMED` with `ids=()` and populates `malformed_tokens` and `duplicate_tokens`. `classify_source_link` remains single-valued for `From-Spec`, and comments on `META_FROM_BACKLOG` document the multi-valued contract.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/artifact_meta.py` to project one `from_backlog` lineage row per valid token fail-closed and exempt `from_backlog` from the 300-character scalar length cap.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/artifact_meta.py` adds `"from_backlog"` to `_PROSE_FIELDS` so multi-ID declarations are not rejected by the 300-character single-line descriptive bound. For `rel_field == "from_backlog"`, `_project_lineage_rows` classifies scalar strings via `ipd_schema.classify_from_backlog`: usable multi-ID strings (`"id1, id2"`) emit one sorted `lineage` row per ID (`relation="from_backlog"`, `parent_raw=id`, `parent_id6=id`), matching JSON list storage (`["id1", "id2"]`), while absent or malformed strings (including empty segments, invalid tokens such as `"id1, bad"`, or duplicates such as `"id1, id1"`) fail closed to one unsplit row with `parent_id6=None`. For list/tuple inputs, any malformed token fails closed (`parent_id6=None` on every entry), while legacy repeated-bullet or YAML-flow-list inputs containing only valid IDs remain deduplicated with resolved `parent_id6`. `artifact_meta.query(from_backlog_ids=...)` and `artifact_meta.read(id6).lineage` match a valid multi-ID plan under every listed backlog ID and match a malformed declaration under zero IDs.
  - Execution state: performed

### Task group 2: Multi-ID `From-Backlog` checkers, carrier indexing, and behavioral tests

- [x] E-03 Update `agent_workflows/releases.py::check_from_backlog` and all `From-Backlog` readers and carrier indexers in `agent_workflows/check_engine.py` to evaluate every listed backlog ID.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/releases.py::check_from_backlog` classifies each plan, specification, or backlog item's `from_backlog` value with `ipd_schema.classify_from_backlog`: absent values emit zero findings; `SOURCE_LINK_MALFORMED` emits `check.from-backlog-malformed` without consulting `known` (preserving corpus independence and naming malformed or duplicate tokens); `SOURCE_LINK_USABLE` checks every `id6` in `cls.ids` against `known` and emits one `check.from-backlog-dangling` finding per unresolved ID. `agent_workflows/check_engine.py` adds `_meta_from_backlog_ids(st) -> Tuple[str, ...]` and `_from_backlog_values(text) -> Tuple[str, ...]`, updates `_meta_from_backlog` and `_from_backlog_value` to return canonical `", ".join(ids)` (or `None` when absent/malformed), and updates `_meta_records_with_fields`, `find_from_backlog_plans`, `find_from_backlog_specs`, `_from_backlog_carrier_records`, and `build_graduation_reverse_index` so every listed ID indexes the plan across `_from_backlog_carrier_index`, `check_release_gate_consistency`, `check_live_bug_gate`, `orphaned_live_blocker_warnings`, `graduated_closable_warnings`, `evaluate_blocking_close`, and `evaluate_handoff_ready`.
  - Execution state: performed

- [x] E-04 Update `tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, and `tests/test_cutover_log_checkers.py`, add behavioral tests in `tests/test_multi_from_backlog_core.py`, run full validation, and commit scoped paths via `aw commit 34yew-cit60`.
  - Depends on: E-03
  - Expected outcome: `tests/test_from_backlog_cardinality.py` keeps single-ID, sentinel, and malformed parity assertions across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog` (whose multi-ID reader updates land in Order 02 `54may-zog54`), while asserting multi-ID acceptance on `check_engine`, `releases.check_from_backlog`, and `artifact_meta` and fail-closed rejection (with zero carrier links) on malformed tokens, empty comma segments, and duplicate IDs. `tests/test_artifact_meta_legacy.py` updates its comma-bearing `from_backlog` replay case to assert two resolved lineage rows while keeping `from_spec` single-valued (`parent_id6=None`) and asserting malformed `from_backlog` fails closed (`parent_id6=None`). `tests/test_cutover_log_checkers.py` updates `pl1003` to a genuinely malformed value (such as `"bk1001, not-an-id"`) so `check.from-backlog-malformed` remains exercised. `tests/test_multi_from_backlog_core.py` (`pytestmark = pytest.mark.core`, using `tests/record_builder.py::RecordBuilder` with zero source-code inspection) verifies that a plan carrying two or more valid IDs in `from_backlog` passes `aw ipd lint`, `aw check`, and `aw attention --check`, indexes under every listed ID in `find_from_backlog_artifacts`, `_from_backlog_carrier_index`, `build_graduation_reverse_index`, `evaluate_handoff_ready`, `evaluate_blocking_close`, `check_release_gate_consistency` (including mixed gated/ungated sibling items and conflicting release gates), `check_live_bug_gate`, and `graduated_closable_warnings`. Targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check all --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition` pass, and `aw commit 34yew-cit60` commits only declared `Scope-Paths`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Prior single-valued ruling superseded by backlog `20voc-xoc18`**: IPD `88raj-fiy50` (Set `fbcardinal`) previously enforced single-valued `From-Backlog` through `agent_workflows/ipd_schema.py::classify_source_link` and pinned that behavior in `tests/test_from_backlog_cardinality.py`. Backlog item `20voc-xoc18` explicitly changes `From-Backlog` to allow comma-separated multi-ID lists while leaving `From-Spec` single-valued.
- **Lineage table already supports multiple `from_backlog` rows**: `agent_workflows/artifact_meta.py::_project_lineage_rows` and `artifact_meta.query(from_backlog_ids=...)` already support multiple `relation='from_backlog'` rows per child when `from_backlog` is stored as a list (verified by `tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality.test_multi_entry_lineage_preservation`). Splitting comma-separated strings during projection makes both storage forms (`"id1, id2"` and `["id1", "id2"]`) index identically.
- **Single-authority carrier index**: `agent_workflows/check_engine.py::_from_backlog_carrier_records` and `_from_backlog_carrier_index` are the single owners consumed by `check_release_gate_consistency`, `check_live_bug_gate`, `orphaned_live_blocker_warnings`, and `graduated_closable_warnings`. Updating `_meta_from_backlog_ids`, `_meta_records_with_fields`, `find_from_backlog_plans`, `find_from_backlog_specs`, and `_from_backlog_carrier_records` propagates multi-ID support without duplicating scanners.
- **Existing lint formatting already handles lists and strings**: `agent_workflows/ipd_lint.py::_format_state_meta_value` already renders both strings and lists as comma-separated values for `S.META_FROM_BACKLOG`, and `agent_workflows/ipd_schema.py::META_FROM_BACKLOG` is recognized as optional so `aw ipd lint` accepts multi-ID `From-Backlog` without modifying `ipd_lint.py`.
- **Behavioral tests only (`GEMINI.md` Rule 6)**: Build synthetic repositories with `tests/record_builder.py::RecordBuilder`, run the real Python functions and CLI entrypoints, and assert on real outputs and exit codes without `inspect`, `ast`, or source-code inspection.
- **Symbol citations (`IPD-C801`)**: Cite code by path and symbol, never bare line numbers.

## Findings

| Id | Area | Verified current state | Required change |
|---|---|---|---|
| F-01 | Schema classification (`agent_workflows/ipd_schema.py::classify_source_link`) | Rejects every comma-bearing string as `SOURCE_LINK_MALFORMED` for both `From-Backlog` and `From-Spec`. | Add `FromBacklogClassification`, `classify_from_backlog`, and `parse_from_backlog_ids` accepting comma-separated strings and string lists of unique valid artifact IDs while keeping `classify_source_link` single-valued for `From-Spec`. |
| F-02 | Metadata lineage projection (`agent_workflows/artifact_meta.py::_project_lineage_rows`, `_PROSE_FIELDS`) | Projects multiple `from_backlog` lineage rows only when the field is a JSON list; treats a comma-separated string as one entry and resolves `parent_id6=None`. Excludes `from_backlog` from `_PROSE_FIELDS`, capping strings at 300 characters. | Add `"from_backlog"` to `_PROSE_FIELDS` and split usable comma-separated `from_backlog` strings (failing closed to `parent_id6=None` on malformed declarations) during `_project_lineage_rows` so every valid ID gets its own `lineage` row and matches `artifact_meta.query(from_backlog_ids=...)`. |
| F-03 | Cross-tree checker (`agent_workflows/releases.py::check_from_backlog`) | Joins list values with `", "` and passes the result to single-valued `classify_source_link`, causing any multi-ID `From-Backlog` value to fail with `check.from-backlog-malformed`. | Switch `check_from_backlog` to `ipd_schema.classify_from_backlog`; emit `check.from-backlog-malformed` (corpus-independent) on malformed tokens, empty segments, or duplicates, and emit `check.from-backlog-dangling` per unresolved valid ID. |
| F-04 | Carrier lookups and reverse index (`agent_workflows/check_engine.py::_meta_from_backlog`, `_meta_records_with_fields`, `find_from_backlog_plans`, `find_from_backlog_specs`, `_from_backlog_carrier_records`, `build_graduation_reverse_index`) | Extracts at most one ID via single-valued `_meta_from_backlog(st)`, dropping multi-ID carriers from `find_from_backlog_artifacts`, `_from_backlog_carrier_index`, `evaluate_handoff_ready`, `evaluate_blocking_close`, and release-gate checks. | Add `_meta_from_backlog_ids(st)` and `_from_backlog_values(text)` and index every valid ID in `_meta_records_with_fields`, `find_from_backlog_plans`, `find_from_backlog_specs`, `_from_backlog_carrier_records`, and `build_graduation_reverse_index`. |
| F-05 | Single-valued cardinality and legacy test pins (`tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`) | Explicitly assert that valid comma-separated IDs (`"47ruj-zec73, 10der-fur58"`, `"bk1001, bk1002"`) stay unsplit with `parent_id6=None`, yield `None`, and trigger `check.from-backlog-malformed`. | Update those three test files for multi-ID `From-Backlog` acceptance and fail-closed malformed rejection, and add `tests/test_multi_from_backlog_core.py` covering end-to-end lint, check, attention, handoff, and release-gate behavior. |

## Proposed changes (ordered, validatable)

### Multi-ID `From-Backlog` entity relationships and processing flow

The diagrams below show the data relationships and classification pipeline across `ipd_schema.py`, `artifact_meta.py`, `releases.py`, and `check_engine.py`. The numbered sections and `E-01` through `E-04` are normative.

```mermaid
erDiagram
    PLAN_OR_SPEC }o--o{ BACKLOG_ITEM : "From-Backlog (0..N IDs)"
    PLAN_OR_SPEC ||--o{ LINEAGE_ROW : "artifact_meta projects"
    BACKLOG_ITEM ||--o{ LINEAGE_ROW : "parent_id6 matches"
```

```mermaid
flowchart TD
    A["Raw from_backlog value (str or list)"] --> B["ipd_schema.classify_from_backlog"]
    B --> C{"Verdict"}
    C -->|absent| D["No lineage parent_id6; 0 check findings"]
    C -->|malformed| E["check.from-backlog-malformed (corpus-independent); 0 carrier links"]
    C -->|usable ids=(id1, id2, ...)| F["artifact_meta._project_lineage_rows emits 1 row per id"]
    F --> G["releases.check_from_backlog checks each id in known"]
    G -->|missing id| H["check.from-backlog-dangling per missing id"]
    G -->|all exist| I["check_engine carrier index maps each id to plan/spec"]
```

### Detailed changes

1. **Multi-ID schema parser in `agent_workflows/ipd_schema.py` (`E-01`)**:
   - Define `class FromBacklogClassification(NamedTuple)` with fields:
     - `verdict: str` (`SOURCE_LINK_ABSENT`, `SOURCE_LINK_USABLE`, or `SOURCE_LINK_MALFORMED`)
     - `ids: Tuple[str, ...] = ()`
     - `malformed_tokens: Tuple[str, ...] = ()`
     - `duplicate_tokens: Tuple[str, ...] = ()`
     - Convenience properties `is_absent`, `is_usable`, and `is_malformed`.
   - Implement `classify_from_backlog(value: object) -> FromBacklogClassification`:
     - Handle `None`: return `FromBacklogClassification(SOURCE_LINK_ABSENT)`.
     - Handle `str`: if `source_link_is_absent(value)`, return `SOURCE_LINK_ABSENT`. Split on `,`: for each raw segment, strip whitespace and surrounding single or double quotes. If any segment is empty (for example `", id1"`, `"id1,"`, `"id1,,id2"`), record it in `malformed_tokens`.
     - Handle `(list, tuple)`: if empty, return `SOURCE_LINK_ABSENT`. If length is 1 and `source_link_is_absent(str(value[0]))`, return `SOURCE_LINK_ABSENT`. Flatten any element containing `,` by splitting on `,` with the same empty-segment rule so mixed lists and legacy strings behave identically.
     - Handle any other type: treat `str(value)` as a malformed token.
     - Validate every non-empty cleaned token with `_core.is_valid_artifact_id(tok)` (normalizing case via `_core.normalize_artifact_id_lookup(tok) or tok`): collect non-valid tokens in `malformed_tokens` and repeated valid tokens in `duplicate_tokens` (preserving first-seen order in `valid_ids`).
     - If `malformed_tokens` or `duplicate_tokens` is non-empty, or `not valid_ids`, return `FromBacklogClassification(SOURCE_LINK_MALFORMED, (), tuple(malformed_tokens), tuple(duplicate_tokens))`.
     - Otherwise return `FromBacklogClassification(SOURCE_LINK_USABLE, tuple(valid_ids))`.
   - Implement `parse_from_backlog_ids(value: object) -> Tuple[str, ...]`: returns `cls.ids` when `cls.verdict == SOURCE_LINK_USABLE`, else `()`.
   - Leave `classify_source_link(value)` unchanged so single-valued `From-Spec` behavior is preserved.

2. **Metadata lineage projection in `agent_workflows/artifact_meta.py` (`E-02`)**:
   - Add `"from_backlog"` to `_PROSE_FIELDS`.
   - In `_project_lineage_rows(child_id6, values_by_relation)` when `rel_field == "from_backlog"`:
     - For a scalar string `rel_raw`: classify with `_ipd_schema.classify_from_backlog(rel_raw)`. If `cls.verdict == _ipd_schema.SOURCE_LINK_USABLE`, emit one row per `bid` in `cls.ids` (`parent_raw=bid`, `parent_id6=bid`) so `"id1, id2"` matches `["id1", "id2"]`. Otherwise (absent or malformed, including empty segments, invalid tokens such as `"id1, bad"`, or duplicates such as `"id1, id1"`), keep the single trimmed raw string with `parent_id6=None` (fail-closed so malformed declarations never index under any ID in `artifact_meta.query(from_backlog_ids=...)` or `build_graduation_reverse_index`).
     - For a list or tuple `rel_raw`: classify with `_ipd_schema.classify_from_backlog(rel_raw)`. If `cls.malformed_tokens` is non-empty, fail closed by emitting the trimmed raw entries with `parent_id6=None`. Otherwise (usable, or legacy repeated-bullet/YAML-flow-list inputs containing only valid IDs as pinned by `tests/test_artifact_meta_legacy.py::test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list`), expand any comma-bearing element via `classify_from_backlog` and deduplicate `seen_raws` with resolved `parent_id6`.
   - Keep `_resolve_lineage_parent_id("from_backlog", raw_s)` delegating to `classify_source_link(raw_s)` for single-token lookups, while malformed multi-token values fail closed to `parent_id6=None`.

3. **Checker and carrier index updates in `agent_workflows/releases.py` and `agent_workflows/check_engine.py` (`E-03`)**:
   - In `agent_workflows/releases.py::check_from_backlog`:
     - Pass the raw `from_backlog` value (list or string) to `_schema.classify_from_backlog(raw_link)`.
     - If `cls.verdict == _schema.SOURCE_LINK_MALFORMED`: emit one `FROM_BACKLOG_MALFORMED_RULE` drift finding naming the malformed or duplicate tokens, without checking `known`.
     - If `cls.verdict == _schema.SOURCE_LINK_USABLE`: for each `bid` in `cls.ids`, if `bid not in known`, emit `FROM_BACKLOG_DANGLING_RULE` naming `bid`.
   - In `agent_workflows/check_engine.py`:
     - Add `_meta_from_backlog_ids(st: Any) -> Tuple[str, ...]` returning `_S.parse_from_backlog_ids((getattr(st, "fields", None) or {}).get("from_backlog"))`.
     - Update `_meta_from_backlog(st: Any) -> Optional[str]` to return `", ".join(ids)` when `ids` is non-empty, else `None`.
     - Add `_from_backlog_values(text: str) -> Tuple[str, ...]` and keep `_from_backlog_value(text: str) -> Optional[str]` delegating to `_meta_from_backlog(_meta.read_text(text))`.
     - Update `_meta_records_with_fields` (both SQLite and staged overlay paths) to test `not (set(_meta_from_backlog_ids(st)) & norm_from_backlog_ids)`.
     - Update `find_from_backlog_plans` and `find_from_backlog_specs` to test `item_id6 in _meta_from_backlog_ids(st)`.
     - Update `_from_backlog_carrier_records` to iterate `for val in _meta_from_backlog_ids(st):` and append `(p, st)` under every matching `val`.
     - Update `build_graduation_reverse_index` so `from_backlog` lineage rows use `row.get("parent_id6")` when present (and resolve legacy unsplit `parent_raw` via `_S.parse_from_backlog_ids(parent_raw)` only when `parent_id6` is absent, ensuring malformed declarations never resolve to any backlog key, while deduplicating per `(source_key, sort_key)`).

4. **Tests and validation (`E-04`)**:
   - Update `tests/test_from_backlog_cardinality.py`:
     - In `test_cross_reader_parity_matrix`, keep exact three-way parity assertions across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog` for single-ID, absent sentinel, and malformed inputs (`"not-an-id"`, `"47ruj-zec73, bad"`, `"47ruj-zec73,"`, `"47ruj-zec73, 47ruj-zec73"`), and assert multi-ID acceptance (`"47ruj-zec73, 10der-fur58"` and `"47ruj-zec73,10der-fur58"`) on `check_engine._from_backlog_value`, `check_engine._from_backlog_values`, and `check_engine.build_graduation_reverse_index` (Order 02 `54may-zog54` extends multi-ID parity to `runner_shared` and `production_checks`).
     - Update `test_operator_surface_graduation_cluster`, `test_malformed_rule_reachability_and_separation`, `test_malformed_rule_corpus_independence`, and `test_regression_reproduction_f1` so valid comma-separated IDs resolve and index under both backlog IDs while malformed values (`"not-an-id"`, `"47ruj-zec73, bad"`, `"47ruj-zec73,"`, `"47ruj-zec73, 47ruj-zec73"`) trigger `check.from-backlog-malformed` corpus-independently and yield zero carrier links.
   - Update `tests/test_artifact_meta_legacy.py`: update the `par002` replay test (`from_backlog: "47ruj-zec73, 10der-fur58"`) to expect two resolved `from_backlog` lineage rows while keeping `from_spec: "10pev-diw99,45xew-rij49"` unsplit with `parent_id6=None`, and add a malformed `from_backlog` replay assertion (`"47ruj-zec73, not-an-id"`) verifying `parent_id6=None`.
   - Update `tests/test_cutover_log_checkers.py`: change `pl1003`'s `from_backlog` fixture from `"bk1001, bk1002"` to a genuinely malformed declaration (for example `"bk1001, not-an-id"`) so `check.from-backlog-malformed` remains covered alongside `check.from-backlog-dangling`.
   - Create `tests/test_multi_from_backlog_core.py` (`pytestmark = pytest.mark.core`, using `RecordBuilder`) testing:
     1. A plan carrying two and three backlog IDs passes `aw ipd lint`, `aw check`, and `aw attention --check`.
     2. `check_from_backlog` catches malformed tokens, trailing/empty commas, duplicate IDs (corpus-independent), and dangling IDs (including partial dangling where one ID exists and one does not).
     3. `artifact_meta.query(from_backlog_ids=...)`, `find_from_backlog_artifacts`, `_from_backlog_carrier_index`, `build_graduation_reverse_index`, `evaluate_handoff_ready`, `evaluate_blocking_close`, `check_release_gate_consistency` (same release gate, mixed gated plus ungated sibling items, and conflicting release gates), `check_live_bug_gate`, and `graduated_closable_warnings` all handle multi-ID carriers accurately and ignore malformed multi-ID declarations.

## Deferred / out of scope (with reason)

- CLI authoring (`aw ipd scaffold --from-backlog`), setter (`aw ipd set` / `aw specs set --from-backlog`), `production_checks`, and runner multi-item `process_backlog_close` support: assigned to sibling child `54may-zog54` (Order 02) so each child stays within the right-sizing limit.
  - Carrier: 54may-zog54
- Discharged artifact gate visibility in `aw attention` and runner discharged-gate follow-up reporting: assigned to sibling child `87qas-dah17` (Order 03).
  - Carrier: 87qas-dah17
- Multi-ID `From-Spec` support: out of scope for backlog item `20voc-xoc18`, which scopes multi-ID support to `From-Backlog` only.
  - Carrier-Declined: out of scope for backlog `20voc-xoc18`; `From-Spec` remains single-valued.

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_schema.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/releases.py`, `agent_workflows/check_engine.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, and `tests/test_multi_from_backlog_core.py` are modified.
- Under-scope: none. `agent_workflows/ipd_lint.py` already recognizes `S.META_FROM_BACKLOG` and formats both strings and lists in `_format_state_meta_value`, and `agent_workflows/selectors.py::_value_references_id6` already splits comma-separated IDs and iterates lists.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_from_backlog_cardinality.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_checkers.py tests/test_multi_from_backlog_core.py` (all tests pass, `0 unlisted slow tests`)
2. `python3 -m pytest tests/test_check_engine.py tests/test_artifact_id_checks_and_lint.py` (existing checker and lint suites remain green)
3. `python3 -m pytest` (bare core suite, 0 failures)
4. `make typecheck` (0 mypy errors)
5. `aw check all --agent` and `aw sanitize --agent` (zero `fail`)
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md`

## Spec / documentation sync

No user-facing documentation or `CHANGELOG.md` update is performed in this child; sibling child `87qas-dah17` (Order 03) adds the consolidated `CHANGELOG.md` bullet once the full Set lands. Internal comments in `agent_workflows/ipd_schema.py` and `agent_workflows/releases.py` are updated alongside the code changes.

## Open questions

None. Multi-ID `From-Backlog` schema acceptance, malformed/duplicate rejection, lineage projection, and carrier indexing semantics are established directly from backlog item `20voc-xoc18` and existing repository contracts (`agent_workflows/ipd_schema.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/releases.py`, and `agent_workflows/check_engine.py`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_multi_from_backlog_core.py` output confirming `ipd_schema.classify_from_backlog` and `parse_from_backlog_ids` accept multi-ID strings and lists, treat sentinels as absent, reject empty segments, invalid tokens, and duplicates as malformed, and leave `classify_source_link` single-valued for `From-Spec`.
  - Observed evidence: `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_multi_from_backlog_core.py` -> `6 workers [58 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 58 passed in 3.46s` (verified `TestClassifyFromBacklogSchema` across absent inputs, usable multi-ID strings/lists, malformed/duplicate fail-closed rejection, and single-valued `classify_source_link` for `From-Spec`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_artifact_meta_legacy.py tests/test_multi_from_backlog_core.py` output confirming `artifact_meta._project_lineage_rows` emits one `from_backlog` lineage row per ID for valid comma-separated strings and JSON lists, fails closed (`parent_id6=None`) on malformed strings (`"id1, bad"`, `"id1,"`, `"id1, id1"`), preserves legacy repeated-bullet/YAML-flow-list deduplication, `artifact_meta.query(from_backlog_ids=...)` finds valid plans under every listed ID and never matches malformed declarations, and long multi-ID lists are not rejected by the 300-character scalar bound.
  - Observed evidence: `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_artifact_meta_legacy.py tests/test_multi_from_backlog_core.py` -> `6 workers [155 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 155 passed in 2.53s` (verified `TestArtifactMetaMultiFromBacklogLineage`, `test_replay_read_and_read_text_lineage_parity_markdown_prose_scalar_and_cache`, and `test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_cutover_log_checkers.py tests/test_multi_from_backlog_core.py tests/test_check_engine.py` output confirming `releases.check_from_backlog` emits `check.from-backlog-malformed` corpus-independently and `check.from-backlog-dangling` per unresolved ID, and confirming `find_from_backlog_artifacts`, `_from_backlog_carrier_index`, `build_graduation_reverse_index`, `evaluate_handoff_ready`, `evaluate_blocking_close`, `check_release_gate_consistency`, `check_live_bug_gate`, and `graduated_closable_warnings` recognize every listed backlog ID and reject malformed declarations.
  - Observed evidence: `python3 -m pytest -v tests/test_from_backlog_cardinality.py tests/test_cutover_log_checkers.py tests/test_multi_from_backlog_core.py tests/test_check_engine.py` -> `6 workers [129 items]; 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 129 passed in 7.14s`; plus `python3 -m pytest tests/test_check_engine.py tests/test_artifact_id_checks_and_lint.py` -> `0 unlisted slow tests; 154 passed in 3.98s`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_from_backlog_cardinality.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_checkers.py tests/test_multi_from_backlog_core.py` output (100% pass, `0 unlisted slow tests`), bare `python3 -m pytest` summary line, `make typecheck` summary, `aw check all --agent` and `aw sanitize --agent` outcomes (zero `fail`), `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md` output, and `git show --stat` of the `aw commit 34yew-cit60` commit confirming only declared `Scope-Paths`.
  - Observed evidence:
    - Targeted suite (`python3 -m pytest tests/test_from_backlog_cardinality.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_checkers.py tests/test_multi_from_backlog_core.py`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 164 passed in 4.23s`.
    - Core suite (`aw suite` running `python3 -m pytest`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 4617 passed, 1 skipped, 11 warnings in 95.00s (0:01:35)`.
    - `make typecheck`: `Success: no issues found in 241 source files` (exit 0).
    - `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50}}`.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11984,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `git show --stat --format="%H %s" 5a0b4f1a321980e1e65e5909ceee9abc7d46cb85`: `8 files changed, 1529 insertions(+), 184 deletions(-)` (`agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/releases.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_multi_from_backlog_core.py` — exact declared `Scope-Paths`).
    - Pre-transition lint (`aw ipd lint --phase pre-transition`): `-    ◕  approved     plan        20261210-multifrombk-01-34yew-cit60  [medium]  conforming` (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/34yew-cit60.jsonl`). Open questions: none. Outside a managed runner, run `aw ipd begin 34yew-cit60 --actor <agent/model>` before editing to freeze the scope and baseline commit; under a managed runner, the runner handles begin automatically.

Scope fence (declared in `.aw/records/meta/34yew-cit60.jsonl`): `agent_workflows/ipd_schema.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/releases.py`, `agent_workflows/check_engine.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, and `tests/test_multi_from_backlog_core.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste real command output into `V-01` through `V-04`; never mark a `V-*` item `pass` from memory.

Commits: commit only scoped paths through `aw commit 34yew-cit60 -- <paths>`; never push, never tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 34yew-cit60 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after all `E-*` items are `performed`, all `V-*` items are `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` reports `conforming`. Under a managed runner, the runner performs finalize automatically.

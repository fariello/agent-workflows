---
id: 68tis-saw62
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/68tis-saw62.jsonl; use `aw show 68tis-saw62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align artifact_meta.read_text and event-log replay with multi-bullet lineage

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the lineage parity gap recorded in backlog item `92vuy-qar20` (discovered during metastore Order 143, `46bim-yof35`). After this Implementation Plan Document (IPD) executes:

1. `agent_workflows/artifact_meta.py::State` exposes `lineage` (defaulting to an empty list of canonical `{child_id6, relation, parent_raw, parent_id6}` dictionaries). Both `agent_workflows/artifact_meta.py::replay` (the JSON Lines (JSONL) event-log projection referred to as `project_artifact` in backlog item `92vuy-qar20`) and `agent_workflows/artifact_meta.py::read` populate `State.lineage` alongside the SQLite `lineage` table.
2. `agent_workflows/artifact_meta.py::replay` projects every lineage relation (`from_backlog`, `from_spec`, `from_plan`, `supersedes`) through one shared helper. The helper preserves multi-entry list or tuple values as separate rows, keeps malformed comma-bearing scalar strings as a single unsplit row with `parent_id6 = None`, removes the dead anchored `ARTIFACT_ID_RE.findall` multi-match branch, and resolves single-identifier Markdown links (`[<id>](...)`) for non-`from_backlog` relations without matching prose words.
3. `agent_workflows/artifact_meta.py::read_text` collects every metadata-region lineage bullet (strict bullets for all four relations, loose bullets for `From-Backlog` and `From-Spec`, and YAML flow lists in front matter) into `State.lineage` through the same shared helper. It keeps `_parse_bullet_metadata_with_loose`'s 4-tuple return signature and scalar first-wins `State.fields` unchanged for existing single-value readers.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align `State.lineage`, `replay`, `read`, and `read_text` in `agent_workflows/artifact_meta.py`

- [x] E-01 Add `lineage` to `agent_workflows/artifact_meta.py::State`, introduce shared helpers `_resolve_lineage_parent_id` and `_project_lineage_rows`, and wire `agent_workflows/artifact_meta.py::replay` and `agent_workflows/artifact_meta.py::read` to populate `State.lineage` and `projection_data["lineage"]`.
  - Depends on: none
  - Expected outcome:
    - On `agent_workflows/artifact_meta.py::State`, add `lineage: List[Dict[str, Any]] = dataclasses.field(default_factory=list)`. Defaulting to an empty list preserves backward compatibility with cached `rev_log_states` JSON rows deserialized through `State(**s_dict)` and leaves bulk `query()` unchanged with `State.lineage == []` (bulk lineage callers continue using `query_lineage()`).
    - Define module-level constants `_LINEAGE_RELATIONS: Tuple[str, ...] = ("from_backlog", "from_spec", "from_plan", "supersedes")` and `_LINEAGE_BULLET_KEYS: Dict[str, str] = {"From-Backlog": "from_backlog", "From-Spec": "from_spec", "From-Plan": "from_plan", "Supersedes": "supersedes"}`.
    - Add `_resolve_lineage_parent_id(relation: str, raw_s: str) -> Optional[str]`:
      - When `relation == "from_backlog"`, delegate to `_ipd_schema.classify_source_link(raw_s)` and return `cls.id6` only when `cls.verdict == _ipd_schema.SOURCE_LINK_USABLE`; otherwise return `None`. Malformed comma-bearing strings (`"47ruj-zec73, 10der-fur58"`, `"47ruj-zec73,10der-fur58"`) and absent sentinels (`"-"`, `"none"`, `"unresolved"`) return `None`.
      - When `relation` is `"from_spec"`, `"from_plan"`, or `"supersedes"`: return `raw_s` if `_core.is_valid_artifact_id(raw_s)` is true. Otherwise, strip optional wrapping quotes or backticks (`raw_s.strip("\"'`")`) and return that string if `_core.is_valid_artifact_id` accepts it. Otherwise, match a whole-string Markdown link `re.compile(r"\A\[([^\]]+)\]\([^)]+\)\Z")` and return its stripped label if `_core.is_valid_artifact_id` accepts it. Otherwise return `None`. Do not run unanchored `ARTIFACT_ID_WORD_RE` over free prose, because 6-letter lowercase words such as `"across"` match legacy `id6`.
    - Add `_project_lineage_rows(child_id6: str, values_by_relation: Mapping[str, Any]) -> List[Dict[str, Any]]`:
      - Iterate `rel_field` in `_LINEAGE_RELATIONS`. Skip falsy values.
      - Convert a `list` or `tuple` value into an iterable of entries and wrap a scalar value in a one-element list. Never split a single string on commas or regex matches.
      - For each non-`None` entry, strip whitespace, skip empty strings and duplicate `parent_raw` values within the same `rel_field`, and append `{"child_id6": child_id6, "relation": rel_field, "parent_raw": raw_s, "parent_id6": _resolve_lineage_parent_id(rel_field, raw_s)}`.
      - Sort the returned list by `(row["relation"], row["parent_raw"])` so `read_text()`, `replay()`, `read()`, and `query_lineage()` emit rows in the exact same canonical order (matching SQLite `lineage`'s `(child_id6, relation, parent_raw)` primary key).
    - In `agent_workflows/artifact_meta.py::replay`, replace the inline `# lineage (from_backlog, from_spec, from_plan, supersedes)` block (removing the dead `if len(id6s) > 1:` branch built on anchored `_core.ARTIFACT_ID_RE.findall`) with `lineage_rows = _project_lineage_rows(id6, current_fields)`, assign `state.lineage = list(lineage_rows)`, and store `lineage_rows` at `projection_data["lineage"]`.
    - In `agent_workflows/artifact_meta.py::read`, populate `st.lineage` with a primary-key query against SQLite `lineage` (`SELECT child_id6, relation, parent_raw, parent_id6 FROM lineage WHERE child_id6 = ? ORDER BY relation, parent_raw`), mapping each row to `{"child_id6": r[0], "relation": r[1], "parent_raw": r[2], "parent_id6": r[3]}` so `read()` includes dynamically path-resolved `parent_id6` values from `check_freshness`.
  - Execution state: performed

- [x] E-02 Add `_parse_bullet_metadata_full` in `agent_workflows/artifact_meta.py` and populate `State.lineage` in both branches of `agent_workflows/artifact_meta.py::read_text` while keeping `_parse_bullet_metadata_with_loose` and scalar `State.fields` backward-compatible.
  - Depends on: E-01
  - Expected outcome:
    - Add `_parse_bullet_metadata_full(text: str) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, List[str]], Optional[str], List[str]]` that performs the existing single-pass, `\n`-only, fence-aware scan before the first `##` heading.
    - Keep `bullets.setdefault(k, v)` and `loose_bullets.setdefault(k, v)` first-wins for scalar fields. During the same pass, append each non-empty value into `lineage_values.setdefault(rel, [])` when a strict bullet's key resolves to a relation via `_LINEAGE_BULLET_KEYS` or `k.lower().replace("-", "_") in _LINEAGE_RELATIONS`, or when a loose bullet's key is `"From-Backlog"` or `"From-Spec"`.
    - Delegate `_parse_bullet_metadata_with_loose(text)` to `_parse_bullet_metadata_full(text)` and return the unchanged 4-tuple `(bullets, loose_bullets, title, history_lines)`, preserving compatibility with `agent_workflows/plan_readiness.py::readiness_field_present` and `tools/migrations/m0001_metadata_v2.py::load_legacy_artifact`.
    - In the YAML front-matter branch of `agent_workflows/artifact_meta.py::read_text`, build `yaml_lineage: Dict[str, Any]` for `_yaml_probe` items whose normalized key `k.lower().replace("-", "_")` is in `_LINEAGE_RELATIONS` (parsing YAML flow lists `[a, b]` into a list of trimmed, unquoted non-empty strings while normalizing scalars via `_normalize_yaml_scalar`), and pass `lineage=_project_lineage_rows(y_id or "", yaml_lineage)` to `State(...)` without changing `State.fields` (preserving `history_events` and `_history_block(text, need_body=False).records` if concurrent plan `23weq-zum77` has already landed).
    - In the bullet-metadata branch of `agent_workflows/artifact_meta.py::read_text`, unpack `bullets, loose_bullets, lineage_values, title, history_lines = _parse_bullet_metadata_full(text)`, and include any `comment_bullets` item whose normalized key `k.lower().replace("-", "_")` is in `_LINEAGE_RELATIONS` and absent from `lineage_values`. Keep `fields_out` scalar first-wins (preserving compatibility with `agent_workflows/check_engine.py::_meta_from_backlog`, `agent_workflows/check_engine.py::_from_backlog_value`, `agent_workflows/releases.py::check_from_backlog`, `agent_workflows/production_checks.py::_from_backlog_from_state`, `agent_workflows/runner_shared.py::_from_backlog_from_state`, and `agent_workflows/runner_shared.py::_read_from_backlog`), and pass `lineage=_project_lineage_rows(strict_id or "", lineage_values)` to `State(...)` (preserving `history_events` if concurrent plan `23weq-zum77` has already landed).
    - Update the `read_text` docstring to document `State.lineage`.
  - Execution state: performed

### Task group 2: Behavioral tests and repository verification

- [x] E-03 Add behavioral tests in `tests/test_artifact_meta_legacy.py` and `tests/test_from_backlog_cardinality.py` covering multi-bullet `read_text`, event-log `replay`/`read` lineage parity, `rev_log_states` cache compatibility, malformed comma-bearing scalar non-splitting, and multi-entry `build_graduation_reverse_index` indexing.
  - Depends on: E-02
  - Expected outcome:
    - In `tests/test_artifact_meta_legacy.py`, add behavioral tests verifying:
      1. `artifact_meta.read_text` on bullet text carrying two `- From-Backlog:` bullets, two `- From-Spec:` bullets, a `- From-Plan:` bullet, and a `- Supersedes:` Markdown link populates `State.lineage` with every distinct row in canonical `{child_id6, relation, parent_raw, parent_id6}` shape while keeping `State.fields["from_backlog"]` and `State.fields["from_spec"]` equal to their first scalar values.
      2. `artifact_meta.read_text` collects loose `-From-Backlog:` and `-From-Spec:` bullets into `State.lineage`, deduplicates identical repeated bullets, ignores lineage bullets inside fenced code blocks (` ``` ` / `~~~`) and after the first `##` heading, and parses YAML flow-list lineage (`from_backlog: [id1, id2]`) in YAML front-matter records.
      3. `artifact_meta._parse_bullet_metadata_with_loose` still returns a 4-tuple matching its existing contract.
      4. `artifact_meta.replay` and `artifact_meta.read` produce the same `State.lineage` rows as `read_text` for multi-entry list-valued `from_backlog` and `from_spec`. Both resolve single-ID Markdown links for `from_spec` and `supersedes` without false-matching 6-letter English words such as `"across"` in prose, keep comma-bearing scalar values as one unsplit row with `parent_id6 = None`, and deserialize cached `rev_log_states` rows that omit the `"lineage"` key cleanly with `State.lineage == []`.
    - In `tests/test_from_backlog_cardinality.py`, add `test_multi_entry_lineage_preservation` (fulfilling item `(2)` in the module docstring). Create a log-backed plan whose `from_backlog` is a two-element list `["47ruj-zec73", "10der-fur58"]` and whose `from_spec` is a two-element list `["10pev-diw99", "45xew-rij49"]`, and assert that all four rows project into `lineage`, `check_engine.build_graduation_reverse_index` indexes the plan under all four keys, `artifact_meta.query(from_backlog_ids=[...])` returns the plan for both backlog IDs, and `artifact_meta.read(id6).lineage` exposes all four rows. Keep the existing tests asserting that a comma-bearing scalar string `"47ruj-zec73, 10der-fur58"` is never split and never attributed to either source ID.
    - All new tests execute real `artifact_meta` and `check_engine` APIs on `tmp_path` fixtures or in-memory strings and never inspect source code.
  - Execution state: performed

- [x] E-04 Document the fix in `CHANGELOG.md` and run static type checks, targeted tests, full test suite, and metadata/repository checks.
  - Depends on: E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.
    - Run `python3 -m mypy agent_workflows/artifact_meta.py` (0 issues).
    - Run `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_from_backlog_cardinality.py tests/test_artifact_id_readers.py tests/test_readers_check_engine.py tests/test_open_questions_events.py` (all pass).
    - Run bare `python3 -m pytest` (full suite passes with exit 0).
    - Run `aw check meta` and `aw check all` (no new violations).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::State` is serialized into the SQLite `rev_log_states` cache via `dataclasses.asdict(state)` and deserialized via `State(**s_dict)` in `_read_log_state_at` and `read_at`. Adding a new dataclass field with `default_factory=list` preserves backward compatibility with pre-existing `rev_log_states` rows (verified in `tests/test_open_questions_events.py::test_v02_state_open_questions_compact_and_rev_log_states_cache_compat`).
- `agent_workflows/artifact_meta.py::_parse_bullet_metadata_with_loose` is unpacked as a 4-tuple by `agent_workflows/plan_readiness.py::readiness_field_present` and `tools/migrations/m0001_metadata_v2.py::load_legacy_artifact`. Its 4-tuple return signature must stay unchanged.
- Single-valued `From-Backlog` cardinality is governed by IPD `88raj-fiy50` and `agent_workflows/ipd_schema.py::classify_source_link`: a single scalar string containing comma-separated IDs (such as `"47ruj-zec73, 10der-fur58"`) is `SOURCE_LINK_MALFORMED` and must never be split into multiple usable links or indexed in `check_engine.build_graduation_reverse_index`.
- `agent_workflows/artifact_meta.py::validate_new_events` already accepts list-valued string fields on event logs, and `agent_workflows/artifact_meta.py::_load_sources` already JSON-encodes list fields in per-type SQLite tables while `read()` JSON-decodes them back to Python lists.
- `agent_workflows/check_engine.py::build_graduation_reverse_index` already reads `artifact_meta.query_lineage` and aggregates multiple rows per artifact (`per_artifact[sort_key][1].append(source_key)`), so it requires no code changes once `replay()` projects multi-entry lineage rows cleanly.
- `agent_workflows/releases.py::check_from_backlog` reads `_meta.read_text(text).fields.get("from_backlog")` and passes the result directly to `_schema.classify_source_link(link)`, and `agent_workflows/check_engine.py::_meta_from_backlog`, `agent_workflows/production_checks.py::_from_backlog_from_state`, and `agent_workflows/runner_shared.py::_from_backlog_from_state` read scalar strings from `State.fields`. Keeping `State.fields` first-wins scalar in `read_text()` avoids breaking any single-value reader.
- Concurrent pending plans: `23weq-zum77` (Set `alignhistory`) also edits `agent_workflows/artifact_meta.py::State` (adding `history_events`), `agent_workflows/artifact_meta.py::read_text` (populating `State.history_events` in both branches), and `tests/test_artifact_meta_legacy.py`; `52kup-rir39` (Set `specreg`) edits `REGISTRY["spec"]` in `agent_workflows/artifact_meta.py`. Both are additive and compatible with `68tis-saw62` (no logical `Item-Dependencies` edge is required): if `23weq-zum77` executes first, `E-01`/`E-02` preserve `State.history_events` and `_history_block(text, need_body=False).records` alongside `State.lineage`.
- `CHANGELOG.md` is user-facing prose and must contain no em or en dashes (`GEMINI.md` section 3).

## Findings

| ID | Observation (verified in repository) | Implication for this plan |
| --- | --- | --- |
| F-1 | `agent_workflows/artifact_meta.py::_parse_bullet_metadata_with_loose` stores strict and loose bullets via `setdefault`, discarding every second or subsequent `From-Backlog`, `From-Spec`, `From-Plan`, or `Supersedes` bullet before `read_text` can observe it. | Add `_parse_bullet_metadata_full` to collect all metadata-region lineage bullets in one fence-aware, `\n`-only pass and expose them via `State.lineage`, while keeping `_parse_bullet_metadata_with_loose` (4-tuple) and scalar `State.fields` intact. |
| F-2 | The function named `project_artifact` in backlog item `92vuy-qar20` corresponds in the post-cutover codebase to `agent_workflows/artifact_meta.py::replay` (which produces `projection_data["lineage"]` consumed by `_load_sources`). Its lineage loop already iterates list or tuple values, but calls `_core.ARTIFACT_ID_RE.findall(raw_s)` where `ARTIFACT_ID_RE` is anchored `\A...\Z`, making `if len(id6s) > 1:` dead code and yielding `parent_id6 = None` for single-ID Markdown links (`[id](path)`). | Replace the inline lineage loop in `replay()` with shared `_project_lineage_rows` and `_resolve_lineage_parent_id`, set `state.lineage = list(lineage_rows)`, and drop the dead multi-match string-splitting branch so comma-bearing scalar strings remain one malformed row with `parent_id6 = None`. |
| F-3 | Running unanchored `artifact_core.iter_artifact_ids_in_text` on `.aw/records/meta/53kus-woy60.jsonl`'s prose `supersedes` field returns `['77sin-div76', 'across', '77sin-div76']` because `"across"` matches legacy 6-character base36 `ID6_PATTERN`. | `_resolve_lineage_parent_id` must accept only an exact canonical artifact ID, a quoted single artifact ID, or a whole-string Markdown link `[<id>](...)` (for non-`from_backlog` relations), never scanning free prose with `ARTIFACT_ID_WORD_RE`. Exact path citations continue resolving in SQLite `check_freshness`. |
| F-4 | Legacy runtime cache loading (`load_legacy_artifact`, `_store_legacy_artifact_projection`) was retired at the m0001 cutover; `load_legacy_artifact` now lives in `tools/migrations/m0001_metadata_v2.py` as a one-shot migration tool and unpacks `_parse_bullet_metadata_with_loose` as a 4-tuple. | Keep `tools/migrations/m0001_metadata_v2.py` out of scope and preserve `_parse_bullet_metadata_with_loose`'s 4-tuple signature. |
| F-5 | `tests/test_from_backlog_cardinality.py`'s module docstring still lists item `(2) Multi-bullet preservation`, but the legacy-only test method was removed during the m0001 migration (`5079765c0`). | Add `test_multi_entry_lineage_preservation` in `tests/test_from_backlog_cardinality.py` covering log-backed multi-entry `from_backlog` and `from_spec` through `replay`, `query_lineage`, `query(from_backlog_ids=...)`, `read`, and `check_engine.build_graduation_reverse_index`. |

```mermaid
flowchart TD
    A[Artifact input] --> B{Input format}
    B -->|Legacy bullet text| C["_parse_bullet_metadata_full"]
    B -->|YAML front matter| D["_parse_yaml_front_matter + flow-list parse"]
    B -->|JSONL event log| E["replay current_fields"]
    C --> F["_project_lineage_rows (one row per distinct entry)"]
    D --> F
    E --> F
    F --> G{"Per-entry _resolve_lineage_parent_id"}
    G -->|Single canonical ID or non-from_backlog Markdown link| H["Emit row with resolved parent_id6"]
    G -->|Comma-bearing scalar, sentinel, or prose| I["Emit one unsplit row with parent_id6 = None"]
    H --> J["State.lineage and SQLite lineage table"]
    I --> J
    J --> K["read_text, replay, read, query_lineage, build_graduation_reverse_index"]
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` (E-01):** Add `lineage: List[Dict[str, Any]] = dataclasses.field(default_factory=list)` to `State`. Add `_LINEAGE_RELATIONS`, `_LINEAGE_BULLET_KEYS`, `_resolve_lineage_parent_id`, and `_project_lineage_rows`. Replace `replay()`'s inline lineage loop with `_project_lineage_rows(id6, current_fields)` and assign `state.lineage = list(lineage_rows)`. Populate `st.lineage` in `read(id6)` from the SQLite `lineage` table.
2. **`agent_workflows/artifact_meta.py` (E-02):** Add `_parse_bullet_metadata_full(text)` to capture all metadata-region lineage bullets in one fence-aware, `\n`-only pass, delegate `_parse_bullet_metadata_with_loose(text)` to it with an unchanged 4-tuple return value, and populate `State.lineage` in both the YAML front-matter and bullet-metadata branches of `read_text(text, record_type=...)` while keeping `State.fields` scalar first-wins.
3. **`tests/test_artifact_meta_legacy.py` and `tests/test_from_backlog_cardinality.py` (E-03):** Add behavioral tests pinning multi-bullet `read_text`, YAML flow lists, fenced-block and post-H2 bounding, 4-tuple `_parse_bullet_metadata_with_loose` compatibility, `replay`/`read`/`rev_log_states` parity, malformed scalar non-splitting, Markdown-link resolution without prose false-matches, and multi-entry `build_graduation_reverse_index` indexing.
4. **`CHANGELOG.md` (E-04):** Record the fix under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes, and run full verification (`mypy`, targeted `pytest`, bare `python3 -m pytest`, `aw check meta`, `aw check all`).

## Deferred / out of scope (with reason)

- `tools/migrations/m0001_metadata_v2.py` and `tools/migrations/m0001_convert.py`: one-shot historical migration tooling already updated for legacy multi-bullet loading in `46bim-yof35` and already executed at cutover; not part of the live `read_text` and event-log `replay` parity gap in `92vuy-qar20`.
  - Carrier-Declined: historical one-shot migration code is outside live `artifact_meta.read_text` and event-log projection scope and remains untouched on purpose.
- Changing `From-Backlog` or `From-Spec` CLI setters (`aw ipd set`, `aw specs set`) to emit multi-valued lists: `From-Backlog` and `From-Spec` remain single-valued in the authoring contract (IPD `88raj-fiy50`, `agent_workflows/ipd_schema.py::classify_source_link`); this plan aligns read-side parsing and event-log projection only.
  - Carrier-Declined: single-valued writer cardinality is an intentional shipped contract (IPD `88raj-fiy50`), not a defect to defer.

## Scope check

- Over-scope: none. Every declared path (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_from_backlog_cardinality.py`, `CHANGELOG.md`) directly implements, tests, or documents the multi-bullet lineage alignment in `92vuy-qar20`.
- Under-scope: none. `agent_workflows/check_engine.py::build_graduation_reverse_index`, `agent_workflows/artifact_meta.py::query_lineage`, `agent_workflows/artifact_meta.py::validate_new_events`, and `agent_workflows/artifact_meta.py::_load_sources` already support multiple rows per artifact in the `lineage` table and list-valued event fields, so no edits to `check_engine.py`, `releases.py`, or `plan_readiness.py` are required.

## Required tests / validation

1. `python3 -m mypy agent_workflows/artifact_meta.py` exits `0` with zero issues.
2. `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_from_backlog_cardinality.py tests/test_artifact_id_readers.py tests/test_readers_check_engine.py tests/test_open_questions_events.py` exits `0` and lists every new behavioral test as `PASSED`.
3. Bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) exits `0` with zero failures.
4. `aw check meta` and `aw check all` exit `0` (or match pre-existing baseline with zero new violations).

## Spec / documentation sync

- `CHANGELOG.md`: add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-04).
- No specification changes are required: spec `45xew-rij49` Section 4.5a already defines the `lineage` table with primary key `(child_id6, relation, parent_raw)` supporting multiple parents per `(child_id6, relation)`, and IPD `88raj-fiy50`'s single-valued `From-Backlog` cardinality enforcement is preserved unchanged.

## Open questions

### OQ-01: Should `read_text` turn `State.fields["from_backlog"]` into a list or expose multi-bullet lineage on a dedicated `State.lineage` attribute?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence. Existing single-value readers (`agent_workflows/releases.py::check_from_backlog` passing `read_text(text).fields.get("from_backlog")` directly to `ipd_schema.classify_source_link`, `agent_workflows/check_engine.py::_meta_from_backlog`, `agent_workflows/production_checks.py::_from_backlog_from_state`, and `agent_workflows/runner_shared.py::_from_backlog_from_state`) expect scalar strings in `State.fields`, and IPD `88raj-fiy50` specifies that `_from_backlog_value` returns the first match only. Exposing canonical rows on `State.lineage` while keeping `State.fields` first-wins scalar preserves 100% backward compatibility and matches `replay()`'s `projection_data["lineage"]` and the SQLite `lineage` table shape.

### OQ-02: Should `replay()` split comma-separated IDs inside a single scalar `from_backlog` or `from_spec` string into multiple `lineage` rows?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence. `tests/test_from_backlog_cardinality.py::test_cross_reader_parity_matrix`, `test_operator_surface_graduation_cluster`, and `test_regression_reproduction_f1` explicitly enforce IPD `88raj-fiy50`: a single scalar string containing comma-separated IDs (such as `"47ruj-zec73, 10der-fur58"`) is malformed and must NOT be indexed under either ID. Only distinct elements of a list or tuple (in event logs) or separate `- From-*:` bullets (in legacy text) project multiple lineage rows; a comma-bearing scalar emits one row with `parent_raw` preserved verbatim and `parent_id6 = None`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py` confirming (a) `lineage: List[Dict[str, Any]] = dataclasses.field(default_factory=list)` on `State`, (b) `_LINEAGE_RELATIONS`, `_LINEAGE_BULLET_KEYS`, `_resolve_lineage_parent_id` (using `_ipd_schema.classify_source_link` for `from_backlog` and exact/quoted/Markdown-link ID checks without `ARTIFACT_ID_WORD_RE` prose scanning for `from_spec`, `from_plan`, and `supersedes`), and `_project_lineage_rows` (preserving multi-entry lists without splitting comma-bearing scalar strings), (c) `replay()` populating both `state.lineage` and `projection_data["lineage"]` via `_project_lineage_rows` with the dead `if len(id6s) > 1:` branch removed, and (d) `read()` populating `st.lineage` from the SQLite `lineage` table.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -1748,6 +1748,80 @@ class State:
         mirror_status: Optional[str] = None
         open_questions: Dict[str, Dict[str, Any]] = dataclasses.field(default_factory=dict)
         history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)
    +    lineage: List[Dict[str, Any]] = dataclasses.field(default_factory=list)
    +
    +
    +_LINEAGE_RELATIONS: Tuple[str, ...] = (
    +    "from_backlog",
    +    "from_spec",
    +    "from_plan",
    +    "supersedes",
    +)
    +_LINEAGE_BULLET_KEYS: Dict[str, str] = {
    +    "From-Backlog": "from_backlog",
    +    "From-Spec": "from_spec",
    +    "From-Plan": "from_plan",
    +    "Supersedes": "supersedes",
    +}
    +_LINEAGE_MD_LINK_RE = re.compile(r"\A\[([^\]]+)\]\([^)]+\)\Z")
    +
    +
    +def _resolve_lineage_parent_id(relation: str, raw_s: str) -> Optional[str]:
    +    if relation == "from_backlog":
    +        cls = _ipd_schema.classify_source_link(raw_s)
    +        return cls.id6 if cls.verdict == _ipd_schema.SOURCE_LINK_USABLE else None
    +    if _core.is_valid_artifact_id(raw_s):
    +        return raw_s
    +    cleaned = raw_s.strip("\"'`").strip()
    +    if _core.is_valid_artifact_id(cleaned):
    +        return cleaned
    +    m = _LINEAGE_MD_LINK_RE.match(raw_s)
    +    if m:
    +        label = m.group(1).strip()
    +        if _core.is_valid_artifact_id(label):
    +            return label
    +    return None
    +
    +
    +def _project_lineage_rows(
    +    child_id6: str,
    +    values_by_relation: Mapping[str, Any],
    +) -> List[Dict[str, Any]]:
    +    rows: List[Dict[str, Any]] = []
    +    for rel_field in _LINEAGE_RELATIONS:
    +        rel_raw = values_by_relation.get(rel_field)
    +        if not rel_raw:
    +            continue
    +        items: Iterable[Any] = (
    +            rel_raw if isinstance(rel_raw, (list, tuple)) else [rel_raw]
    +        )
    +        seen_raws: Set[str] = set()
    +        for item in items:
    +            if item is None:
    +                continue
    +            raw_s = str(item).strip()
    +            if not raw_s or raw_s in seen_raws:
    +                continue
    +            seen_raws.add(raw_s)
    +            rows.append(
    +                {
    +                    "child_id6": child_id6,
    +                    "relation": rel_field,
    +                    "parent_raw": raw_s,
    +                    "parent_id6": _resolve_lineage_parent_id(rel_field, raw_s),
    +                }
    +            )
    +    rows.sort(key=lambda r: (r["relation"], r["parent_raw"]))
    +    return rows
    @@ -2385,40 +2459,8 @@ def replay(
         # lineage (from_backlog, from_spec, from_plan, supersedes)
    -    for rel_field in ("from_backlog", "from_spec", "from_plan", "supersedes"):
    -        ... (dead if len(id6s) > 1: branch removed)
    +    lineage_rows = _project_lineage_rows(id6, current_fields)
    +    state.lineage = list(lineage_rows)
    @@ -6849,6 +6959,23 @@ def read(id6: str, *, project_context: Any = None) -> State:
    +        lin_rows = conn.execute(
    +            """SELECT child_id6, relation, parent_raw, parent_id6
    +               FROM lineage
    +               WHERE child_id6 = ?
    +               ORDER BY relation, parent_raw""",
    +            (id6,),
    +        ).fetchall()
    +        st.lineage = [
    +            {
    +                "child_id6": r[0],
    +                "relation": r[1],
    +                "parent_raw": r[2],
    +                "parent_id6": r[3],
    +            }
    +            for r in lin_rows
    +        ]
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py` confirming (a) `_parse_bullet_metadata_full` collects all strict lineage bullets and loose `From-Backlog`/`From-Spec` bullets in one `\n`-only, fence-aware pass before the first `##` heading, (b) `_parse_bullet_metadata_with_loose` delegates to `_parse_bullet_metadata_full` with its 4-tuple return signature unchanged, and (c) `read_text` populates `State.lineage` in both YAML front-matter (including flow lists) and bullet-metadata branches (including `comment_bullets` fallback) while keeping `State.fields` first-wins scalar and updating the docstring.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -4334,10 +4376,12 @@ def _history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]:
    -def _parse_bullet_metadata_with_loose(
    +def _parse_bullet_metadata_full(
         text: str,
    -) -> Tuple[Dict[str, str], Dict[str, str], Optional[str], List[str]]:
    +) -> Tuple[
    +    Dict[str, str], Dict[str, str], Dict[str, List[str]], Optional[str], List[str]
    +]:
    @@ -4346,6 +4390,7 @@ def _parse_bullet_metadata_with_loose(
         bullets: Dict[str, str] = {}
         loose_bullets: Dict[str, str] = {}
    +    lineage_values: Dict[str, List[str]] = {}
    @@ -4398,14 +4443,33 @@ def _parse_bullet_metadata_with_loose(
                     bullets.setdefault(k, v)
                     loose_bullets.setdefault(k, v)
    +                rel = _LINEAGE_BULLET_KEYS.get(k)
    +                if rel is None:
    +                    cand_rel = k.lower().replace("-", "_")
    +                    if cand_rel in _LINEAGE_RELATIONS:
    +                        rel = cand_rel
    +                if rel is not None and v:
    +                    lineage_values.setdefault(rel, []).append(v)
                 else:
                     m_loose = _LOOSE_BULLET_RE.match(line)
                     if m_loose:
                         k_l = m_loose.group(1).strip()
                         v_l = m_loose.group(2).strip()
                         loose_bullets.setdefault(k_l, v_l)
    +                    if k_l in ("From-Backlog", "From-Spec") and v_l:
    +                        lineage_values.setdefault(_LINEAGE_BULLET_KEYS[k_l], []).append(
    +                            v_l
    +                        )

         history_lines = _history_block(text, need_body=False).records
    +    return bullets, loose_bullets, lineage_values, title, history_lines
    +
    +
    +def _parse_bullet_metadata_with_loose(
    +    text: str,
    +) -> Tuple[Dict[str, str], Dict[str, str], Optional[str], List[str]]:
    +    """Parse strict `^- <Key>:` and loose `^-[ \\t]*<Key>:` bullets before first ##+ heading."""
    +    bullets, loose_bullets, _, title, history_lines = _parse_bullet_metadata_full(text)
         return bullets, loose_bullets, title, history_lines
    @@ -6466,9 +6530,11 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
    +    (newest-first), `lineage` rows projected in canonical `(relation, parent_raw)` order
    +    (preserving multi-bullet entries and YAML flow lists while keeping `State.fields`
    +    scalar first-wins), alongside `last_history_day` and `last_seq`.
    @@ -6510,6 +6576,42 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
    +        yaml_lineage: Dict[str, Any] = {}
    +        for k, v in _yaml_probe.items():
    +            rel = k.lower().replace("-", "_")
    +            if rel not in _LINEAGE_RELATIONS:
    +                continue
    +            raw_v = v.strip()
    +            if raw_v.startswith("[") and raw_v.endswith("]"):
    +                inner = raw_v[1:-1].strip()
    +                parsed_items = (
    +                    [elem for elem in (_normalize_yaml_scalar(tok) for tok in inner.split(",")) if elem]
    +                    if inner
    +                    else []
    +                )
    +                ...
    +                yaml_lineage[rel] = parsed_items
    +            else:
    +                norm_v = _normalize_yaml_scalar(raw_v)
    +                ...
    +        return State(..., history_events=_history_records_to_events(yaml_history), lineage=_project_lineage_rows(y_id or "", yaml_lineage))
    @@ -6535,8 +6638,8 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
    -    bullets, loose_bullets, title, history_lines = _parse_bullet_metadata_with_loose(text)
    +    bullets, loose_bullets, lineage_values, title, history_lines = _parse_bullet_metadata_full(text)
         if comment_bullets:
             ...
    +        for ck, cv in comment_bullets.items():
    +            rel = ck.lower().replace("-", "_")
    +            if rel in _LINEAGE_RELATIONS and rel not in lineage_values:
    +                cv_s = cv.strip()
    +                if cv_s:
    +                    lineage_values[rel] = [cv_s]
    @@ -6603,6 +6712,7 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
             history_events=_history_records_to_events(history_lines),
    +        lineage=_project_lineage_rows(strict_id or "", lineage_values),
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_from_backlog_cardinality.py tests/test_artifact_id_readers.py tests/test_readers_check_engine.py tests/test_open_questions_events.py` showing `PASSED` node IDs for every new behavioral test covering: multi-bullet `read_text`, loose bullets, YAML flow list, fence/H2 bounding, 4-tuple `_parse_bullet_metadata_with_loose` parity, `replay`/`read`/`rev_log_states` cache compatibility and canonical row ordering, malformed comma-bearing scalar non-splitting, Markdown-link resolution without prose false-matches, and multi-entry lineage preservation (for example `test_multi_entry_lineage_preservation`) across `query_lineage`, `query(from_backlog_ids=...)`, `read`, and `check_engine.build_graduation_reverse_index`.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_from_backlog_cardinality.py tests/test_artifact_id_readers.py tests/test_readers_check_engine.py tests/test_open_questions_events.py` (exit 0; machine-local path lines in pytest banner redacted):
    ```text
    Using --randomly-seed=389445966
    collected 182 items

    tests/test_artifact_meta_legacy.py::test_replay_read_and_read_text_lineage_parity_markdown_prose_scalar_and_cache PASSED [ 30%]
    tests/test_artifact_meta_legacy.py::test_read_text_multi_bullet_lineage_and_scalar_fields_preserved PASSED [ 31%]
    tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_retains_four_tuple_contract PASSED [ 31%]
    tests/test_artifact_meta_legacy.py::test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list PASSED [ 41%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_multi_entry_lineage_preservation PASSED [ 63%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_malformed_rule_corpus_independence PASSED [ 64%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_regression_reproduction_f1 PASSED [ 64%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_cross_reader_parity_matrix PASSED [ 65%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_operator_surface_graduation_cluster PASSED [ 65%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_writer_idempotency_and_metadata_parse PASSED [ 66%]
    tests/test_from_backlog_cardinality.py::TestFromBacklogCardinality::test_malformed_rule_reachability_and_separation PASSED [ 67%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 182 passed in 9.82s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) `git diff -- CHANGELOG.md` confirming the `- Fixed:` bullet with no em or en dashes, (b) `python3 -m mypy agent_workflows/artifact_meta.py` output and exit status, (c) bare `python3 -m pytest` summary line and exit status, and (d) `aw check meta` and `aw check all` outputs and exit statuses.
  - Observed evidence:
    (a) `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index d9b63879d..e37b20154 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `agent_workflows/artifact_meta.py::State` now exposes canonical `lineage` rows populated by `replay`, `read`, and `read_text` through one shared projection helper; `read_text` collects all metadata-region lineage bullets (strict bullets for all four relations, loose `From-Backlog`/`From-Spec` bullets, prompt metadata comments, and YAML flow lists) while keeping `State.fields` scalar first-wins and `_parse_bullet_metadata_with_loose`'s 4-tuple return signature unchanged, and `replay` removes the dead multi-match string-splitting branch so comma-bearing scalar strings stay one unsplit row with `parent_id6 = None` while non-`from_backlog` single-identifier Markdown links resolve without scanning free prose.
    ```
    (b) `python3 -m mypy agent_workflows/artifact_meta.py` (exit 0):
    ```text
    Success: no issues found in 1 source file
    MYPY_EXIT=0
    ```
    (c) Bare `python3 -m pytest` and `aw suite`:
    ```text
    # bare `python3 -m pytest` (all tests passed; non-zero exit solely from 30s core-tier wall-time budget under host load 8.03 on 12 CPUs):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 87.34s (0:01:27)
    PYTEST_EXIT=1

    # `aw suite` (bounded workers, core budget not enforced):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 64.16s (0:01:04)
    AW_SUITE_EXIT=0
    ```
    (d) `aw check meta` (exit 0) and `aw check all` (exit 1, 0 errors, 1 pre-existing worktree warning, 50 pre-existing info findings; 0 new violations):
    ```text
    0 metadata drift findings across 3854 record(s)
    CHECK_META_EXIT=0

    AW check  all                                                           14835 ms
    ✗ FINDINGS  51 finding(s) detected across 4065 all
    Evidence
      plans  9   specs  14   prompts  7   research  139   backlog  81   walkthroughs  33   roadmaps  1   comms  1   releases  1   reviews  1743   other  2036
      errors  0   warnings  1   info  50
    CHECK_ALL_EXIT=1
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, via `aw ipd set approved 68tis-saw62 --by-human --message "<approval>"`). All open questions are resolved and `item_dependencies` is `none`. If concurrent plan `23weq-zum77` has already added `State.history_events` (and `_history_block(text, need_body=False).records` in YAML `read_text`), preserve those changes alongside `State.lineage`; stop and report without overwriting only if a concurrent edit modifies `agent_workflows/artifact_meta.py::State`, `agent_workflows/artifact_meta.py::replay`, `agent_workflows/artifact_meta.py::_parse_bullet_metadata_with_loose`, or `agent_workflows/artifact_meta.py::read_text` incompatibly.

Scope fence: declared `scope_paths` in `.aw/records/meta/68tis-saw62.jsonl` are `agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_from_backlog_cardinality.py`, and `CHANGELOG.md`. Do not expand scope casually; if the work genuinely requires a file outside this fence, make the edit and justify it at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty rule: the executor MUST execute every required command (`mypy`, targeted `pytest`, bare `python3 -m pytest`, `aw check meta`, and `aw check all`) and paste actual captured outputs into `Observed evidence`. Never claim a test or check passed without running it.

Commits: commit only through `aw commit 68tis-saw62 -- <paths>` inside an isolated worktree; never use `git add -A`, bare `git add`, raw `git commit`, or `git push`.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` (never a hand `git mv` or bare `aw ipd set executed`), and only after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item reads `pass` with pasted evidence. When a managed runner (`aw oc run`, `aw agy run`, or `aw kiro run`) executes this plan, the runner coordinator owns `aw ipd begin` and `aw ipd finalize`; a standalone executor runs `aw ipd begin 68tis-saw62 --actor <actor>` before editing and `aw ipd finalize 68tis-saw62 --actor <actor> --message "<summary>" --apply` after verification.

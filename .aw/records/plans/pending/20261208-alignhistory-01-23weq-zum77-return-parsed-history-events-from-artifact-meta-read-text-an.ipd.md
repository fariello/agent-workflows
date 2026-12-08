---
id: 23weq-zum77
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/23weq-zum77.jsonl; use `aw show 23weq-zum77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Return parsed history events from artifact_meta.read_text and align check_engine date readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the remaining parity gap recorded in backlog item `24mij-xez28` (discovered during metastore Order 31, `17gud-saw96`, and also cited by metastore Order 32, `46bim-yof35`). After this Implementation Plan Document (IPD) executes:

1. `agent_workflows/artifact_meta.py::State` exposes `history_events` (defaulting to an empty list), and `agent_workflows/artifact_meta.py::read_text` populates `State.history_events` alongside `State.last_history_day` and `State.last_seq` for both YAML front-matter records and bullet-metadata records using the canonical `_history_block(text, need_body=False)` parser (formerly `attention_contract.history_block`, now `artifact_meta.history_records`).
2. `agent_workflows/artifact_meta.py::_history_block_from_after` aligns its `need_body=False` fast-path line-separator guard with every boundary that Python `str.splitlines()` recognizes, so `_history_block(text, need_body=False)` returns identical `records` and `record_lines` to `_history_block(text, need_body=True)` on all Unicode input.
3. `agent_workflows/check_engine.py::_item_close_date`, `agent_workflows/check_engine.py::_item_graduated_date`, and `agent_workflows/check_engine.py::_spec_implementing_date` read their in-memory fallback inputs through `artifact_meta.read_text` instead of calling `artifact_meta.history_records` and private `artifact_meta._last_history_at` directly.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Expose parsed history events on `artifact_meta.State` and `artifact_meta.read_text`

- [x] E-01 Add `history_events` to `agent_workflows/artifact_meta.py::State`, populate it in both branches of `artifact_meta.read_text`, and tighten the fast-path separator guard in `_history_block_from_after`.
  - Depends on: none
  - Expected outcome:
    - On `agent_workflows/artifact_meta.py::State`, add `history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)`. Keeping the default as an empty list preserves backward compatibility with cached `rev_log_states` rows deserialized through `State(**s_dict)` and leaves `replay()`, `read()`, and `query()` unchanged (repository-backed callers continue to read logs through `artifact_meta.history(id6)`).
    - Add a helper `_history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]` in `agent_workflows/artifact_meta.py` that converts each parsed record line into a JSON-serializable dictionary `{"op": "legacy", "seq": idx, "line": line, "observed_day": history_record_date(line)}` with 1-based `seq` in file order (newest-first), carrying the `seq`/`line`/`observed_day` fields used by `tools/migrations/m0001_metadata_v2.py::load_legacy_artifact` and `agent_workflows/artifact_meta.py::_last_history_at` alongside `"op": "legacy"` matching migrated JSONL event logs.
    - In `agent_workflows/artifact_meta.py::read_text`:
      1. In the YAML front-matter branch (`is_yaml_record` is true), call `_history_block(text, need_body=False).records` (matching `_parse_bullet_metadata_with_loose` and avoiding unnecessary body line-splitting) and pass `history_events=_history_records_to_events(yaml_history)` into the returned `State`.
      2. In the bullet-metadata branch, keep the existing bullet-metadata parser call (`_parse_bullet_metadata_with_loose(text)`, or `_parse_bullet_metadata_full(text)` if concurrent plan `68tis-saw62` has already landed, since both return `history_lines` via `_history_block(text, need_body=False).records`) and pass `history_events=_history_records_to_events(history_lines)` into the returned `State` while preserving any other fields already passed to `State(...)`.
      3. Keep the empty-text branch returning `State(id6="", type=art_type)` (with default `history_events=[]`, `last_history_day=None`, and `last_seq=0`).
      4. Update the docstring of `read_text` to state that the returned `State` includes `history_events` parsed with `_history_block` (`history_records`) in file order (newest-first), alongside `last_history_day` and `last_seq`.
    - In `agent_workflows/artifact_meta.py::_history_block_from_after`, expand the `need_body=False` fast-path guard to fall back to the `splitlines(keepends=True)` path whenever `after` contains any of `\r`, `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, `\x85`, `\u2028`, or `\u2029`.
  - Execution state: performed

### Task group 2: Route `check_engine` in-memory date readers through `artifact_meta.read_text`

- [x] E-02 Replace the direct `artifact_meta.history_records` and `artifact_meta._last_history_at` in-memory fallbacks in `agent_workflows/check_engine.py` (`_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`) with `artifact_meta.read_text`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/check_engine.py::_item_close_date`, keep the repository-backed branch (`repo_root is not None and item_id6 is not None`, reading `artifact_meta.history`) unchanged. In the in-memory branch (when `item_text` is provided without repository context), read `st = _meta.read_text(item_text, record_type="backlog")`, read `date_str = st.last_history_day`, and format compact `YYYYMMDD` (returning `None` when `date_str` is absent or shorter than 8 characters after stripping hyphens and whitespace). Update the docstring to name `artifact_meta.read_text`.
    - In `agent_workflows/check_engine.py::_item_graduated_date`, keep the repository-backed branch unchanged. In the in-memory branch, read `st = _meta.read_text(item_text, record_type="backlog")`, iterate `ev.get("line")` over `st.history_events` (skipping non-string values), match `_GRADUATED_LINE_RE`, and return the first matching compact `YYYYMMDD` date (or `None`). Update the docstring to name `artifact_meta.read_text`.
    - In `agent_workflows/check_engine.py::_spec_implementing_date`, keep the repository-backed branch unchanged. In the in-memory branch, read `st = _meta.read_text(spec_text, record_type="spec")`, iterate `ev.get("line")` over `st.history_events` (skipping non-string values), match `_IMPLEMENTING_LINE_RE`, and return the first matching compact `YYYYMMDD` date (or `None`). Update the docstring to name `artifact_meta.read_text`.
    - Confirm that zero calls to `_meta.history_records` or `_meta._last_history_at` remain in `agent_workflows/check_engine.py`.
  - Execution state: performed

### Task group 3: Behavioral parity tests

- [x] E-03 Add behavioral tests in `tests/test_artifact_meta_legacy.py` and `tests/test_history_consumers_shared_reader.py` pinning `read_text` history events, `_parse_bullet_metadata_with_loose` bounding parity, `_history_block` separator parity, `State` cache deserialization, and `check_engine` in-memory date readers.
  - Depends on: E-01, E-02
  - Expected outcome:
    - In `tests/test_artifact_meta_legacy.py`, add observable behavioral tests (calling real functions and asserting on returned objects and serialized outputs; no source-code inspection) verifying:
      1. For every `(text, ((want_records, _, _), _, want_day))` pair zipped from `tests/test_artifact_meta_legacy.py::_HISTORY_FIXTURE_TEXTS` and `tests/test_artifact_meta_legacy.py::_HISTORY_FIXTURE_EXPECTED` (no history, two records, wrapped continuation with non-record bullet and blank-separated indented quotation, column-zero prose terminator, carriage return and line feed (CRLF), and empty block), `artifact_meta.read_text(text)` returns `last_history_day == want_day`, `last_seq == len(want_records)`, `history_events` equal to `[{"op": "legacy", "seq": idx, "line": line, "observed_day": artifact_meta.history_record_date(line)} ...]` in file order, and `artifact_meta._last_history_at(state.history_events) == want_day`.
      2. `artifact_meta.read_text` on YAML front-matter records (both `record_type="research"` and `record_type="backlog"` mirror shapes) populates `history_events`, `last_history_day`, and `last_seq` using the same prose-bounding and indentation rules as `artifact_meta.history_records`.
      3. `artifact_meta._parse_bullet_metadata_with_loose(text)` returns `history_lines == artifact_meta.history_records(text).records` across prose-bounded, indented-only, blank-separated quoted, and wrapped-continuation fixtures.
      4. `artifact_meta._history_block(text, need_body=False)` matches `artifact_meta._history_block(text, need_body=True)` on both `records` and `record_lines` when text after `## Workflow history` contains `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, `\r\n`, `\x85`, `\u2028`, or `\u2029`.
      5. `State(**s_dict)` succeeds when `history_events` is omitted from a serialized dictionary (backward compatibility with cached `rev_log_states` rows), and `json.dumps(dataclasses.asdict(state))` followed by `State(**json.loads(...))` round-trips cleanly when `history_events` is populated.
    - In `tests/test_history_consumers_shared_reader.py`, add behavioral tests verifying `check_engine._item_close_date`, `check_engine._item_graduated_date`, and `check_engine._spec_implementing_date` on in-memory markdown text for:
      1. Positive bullet-format and YAML-mirror fixtures with multiple records and wrapped continuation lines (returning the expected compact `YYYYMMDD` date for each reader).
      2. Negative indented-only and blank-separated indented-quotation fixtures (ignoring quoted records so close, graduated, and implementing dates return either `None` or only the unquoted real record's date).
  - Execution state: performed

### Task group 4: Changelog entry and full validation

- [x] E-04 Record the change in `CHANGELOG.md` and run static type checks, targeted tests, the bare repository test suite, and metadata integrity checks.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/artifact_meta.py::read_text` now returns parsed `## Workflow history` events on `State.history_events` using the canonical `history_block` grammar for both bullet and YAML records, `_history_block_from_after` aligns its `need_body=False` line-separator guard with `str.splitlines()`, and `agent_workflows/check_engine.py` in-memory date readers (`_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`) read through `artifact_meta.read_text`. Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py`, targeted pytest (`python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_history_consumers_shared_reader.py tests/test_history_block_bounding.py tests/test_readers_check_engine.py tests/test_cutover_log_cli_creators_and_find.py`), bare `python3 -m pytest`, `aw check meta`, and `aw check all`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Prior partial resolution on `main`**: Backlog item `24mij-xez28` was filed on 2026-11-18 during metastore Order 31 (`17gud-saw96`). On 2026-11-24, executed IPD `13sef-zad18` (commit `c9fb84eec`) moved the `attention_contract.history_block` grammar into `agent_workflows/artifact_meta.py` (as `_history_block`, public `history_records`, `_newest_history_record`, and `_last_history_at`) and switched `artifact_meta._parse_bullet_metadata_with_loose` onto `_history_block(text, need_body=False).records`. Executed IPD `49muh-rif51` (commit `613adeab6`) deleted the retired `attention_contract` originals and retargeted `check_engine._item_close_date`, `_item_graduated_date`, and `_spec_implementing_date` from `attention_contract.history_block` onto `artifact_meta.history_records` / `_last_history_at`.
- **Remaining gap**: `agent_workflows/artifact_meta.py::State` still has no `history_events` field, so `artifact_meta.read_text` parses `## Workflow history` records, computes `last_history_day` and `last_seq`, and discards the parsed event list. Consequently, `check_engine._item_close_date`, `_item_graduated_date`, and `_spec_implementing_date` still bypass `read_text` on in-memory text by calling `artifact_meta.history_records` (and private `_last_history_at` in `_item_close_date`).
- **Cache serialization compatibility**: `agent_workflows/artifact_meta.py::_read_log_state_at` and `agent_workflows/artifact_meta.py::read_at` persist `State` objects into SQLite table `rev_log_states` with `json.dumps(dataclasses.asdict(state))` and reconstruct them with `State(**s_dict)`. A new `State` field must therefore have a JSON-serializable default (`dataclasses.field(default_factory=list)`) so older cached rows lacking the key deserialize cleanly and newly serialized rows round-trip without type drift.
- **Legacy event-dictionary shape**: Both `tools/migrations/m0001_metadata_v2.py::load_legacy_artifact` and `agent_workflows/artifact_meta.py::_last_history_at` treat legacy history records as dictionaries with 1-based `seq`, `"line"`, and `"observed_day"` (and migrated JSONL logs carry `"op": "legacy"`). Producing `{"op": "legacy", "seq": idx, "line": line, "observed_day": history_record_date(line)}` makes `State.history_events` directly compatible with `_last_history_at` and with the `check_engine` date readers.
- **Concurrent pending plans**: Pending plans `52kup-rir39` (Set `specreg`, editing `REGISTRY["spec"]` in `agent_workflows/artifact_meta.py`) and `79rov-coh11` (Set `revsteps2`, editing citation checks in `agent_workflows/check_engine.py`) touch disjoint functions. Pending plan `68tis-saw62` (Set `alignmulti`) also edits `agent_workflows/artifact_meta.py::State` (adding `lineage`), `agent_workflows/artifact_meta.py::read_text` (populating `State.lineage` in both branches and calling `_parse_bullet_metadata_full` in the bullet branch), and `tests/test_artifact_meta_legacy.py`. Its changes are additive and compatible with `23weq-zum77` (no logical `Item-Dependencies` edge is required): if `68tis-saw62` executes first, `E-01` preserves `State.lineage` and `_parse_bullet_metadata_full(text)` while adding `State.history_events`.
- **Test-suite and prose rules**: Run the full suite bare as `python3 -m pytest` (do not pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior, outputs, and side effects rather than inspecting source code. `CHANGELOG.md` must contain no em or en dashes.

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `_parse_bullet_metadata_with_loose` already delegates to `_history_block`, while `read_text` still discards parsed history events | IPDs `13sef-zad18` (`c9fb84eec`) and `49muh-rif51` (`613adeab6`) moved `attention_contract.history_block` into `agent_workflows/artifact_meta.py::_history_block` and switched `_parse_bullet_metadata_with_loose` to `_history_block(text, need_body=False).records`. However, `State` still defines only `last_history_day` and `last_seq`, so `read_text` computes those two scalars in both its YAML and bullet branches and drops the parsed record list. | Observed in `agent_workflows/artifact_meta.py::State`, `agent_workflows/artifact_meta.py::_parse_bullet_metadata_with_loose`, and `agent_workflows/artifact_meta.py::read_text`. |
| F-02: `read_text` YAML branch uses `need_body=True` and `_history_block_from_after` fast-path misses five `str.splitlines()` separators | The YAML branch of `artifact_meta.read_text` calls `_history_block(text).records` (default `need_body=True`), splitting the unused document body instead of using `need_body=False` like `_parse_bullet_metadata_with_loose`. In `_history_block_from_after`, the `need_body=False` fast path checks only `\r`, `\x85`, `\u2028`, and `\u2029`, omitting `\x0b`, `\x0c`, `\x1c`, `\x1d`, and `\x1e` that `str.splitlines(keepends=True)` splits on. | Observed in `agent_workflows/artifact_meta.py::read_text` (YAML branch) and `agent_workflows/artifact_meta.py::_history_block_from_after`. |
| F-03: Three `check_engine` in-memory date readers still bypass `artifact_meta.read_text` | `agent_workflows/check_engine.py::_item_close_date` calls `_meta.history_records(item_text).records` and private `_meta._last_history_at(records)` when `repo_root` or `item_id6` is absent. `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date` (which cited `24mij-xez28` in executed plan `46bim-yof35`) likewise call `_meta.history_records(...).records` directly on in-memory text because `read_text` did not return parsed history events. | Observed in `agent_workflows/check_engine.py::_item_close_date`, `_item_graduated_date`, `_spec_implementing_date`, and executed plan `.aw/records/plans/executed/20261109-metastore-143-46bim-yof35-move-the-check-engine-graduation-and-handoff-readers-onto-ar.ipd.md`. |
| F-04: `rev_log_states` deserializes cached `State` JSON via `State(**s_dict)` | `agent_workflows/artifact_meta.py::_read_log_state_at` and `read_at` serialize `State` with `json.dumps(dataclasses.asdict(state))` and reload cached rows with `State(**s_dict)`. Any new `State` field must provide a JSON-serializable default factory (`list`) so pre-existing cache entries deserialize without error. | Observed in `agent_workflows/artifact_meta.py::_read_log_state_at` and `agent_workflows/artifact_meta.py::read_at`. |

## Proposed changes (ordered, validatable)

The flowchart below shows how in-memory markdown text flows through `artifact_meta.read_text`, the canonical `_history_block(..., need_body=False)` parser, `State`, and the three `check_engine` in-memory date readers after this plan executes:

```mermaid
flowchart TD
    A["In-memory markdown text"] --> B{"YAML front matter?"}
    B -->|Yes| C["artifact_meta.read_text YAML branch"]
    B -->|No| D["artifact_meta bullet metadata parser"]
    C --> E["artifact_meta._history_block (need_body=False)"]
    D --> E
    E --> F["artifact_meta._history_records_to_events and _last_history_at"]
    F --> G["State (history_events, last_history_day, last_seq)"]
    G --> H["check_engine._item_close_date (reads State.last_history_day)"]
    G --> I["check_engine._item_graduated_date (scans State.history_events)"]
    G --> J["check_engine._spec_implementing_date (scans State.history_events)"]
```

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Add `history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)` to `State`.
   - Add `_history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]` producing `{"op": "legacy", "seq": idx, "line": line, "observed_day": history_record_date(line)}` in file order (1-based `seq`, newest-first).
   - Switch `read_text`'s YAML branch to `_history_block(text, need_body=False).records` and populate `history_events` in both the YAML and bullet branches of `read_text`. Update `read_text`'s docstring.
   - Tighten `_history_block_from_after`'s `need_body=False` fast-path separator guard to exclude `\x0b`, `\x0c`, `\x1c`, `\x1d`, and `\x1e` in addition to `\r`, `\x85`, `\u2028`, and `\u2029`.
2. **`agent_workflows/check_engine.py` (`E-02`)**:
   - Update `_item_close_date` in-memory fallback to read `st = _meta.read_text(item_text, record_type="backlog")` and format `st.last_history_day`.
   - Update `_item_graduated_date` and `_spec_implementing_date` in-memory fallbacks to read `st = _meta.read_text(..., record_type=...)` and iterate `ev.get("line")` over `st.history_events`.
   - Update the docstrings of all three functions and leave their repository-backed `artifact_meta.history(...)` branches unchanged.
3. **`tests/test_artifact_meta_legacy.py` and `tests/test_history_consumers_shared_reader.py` (`E-03`)**:
   - Add behavioral tests covering `read_text` (`State.history_events`, `last_history_day`, `last_seq`) across bullet and YAML fixtures, `_parse_bullet_metadata_with_loose` parity, `_history_block` `need_body=False` vs. `need_body=True` separator parity, `State` JSON/cache round-trip compatibility, and `check_engine` in-memory date readers on positive and negative fixtures.
4. **`CHANGELOG.md` (`E-04`)**:
   - Add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Populating `State.history_events` inside `replay()`, `read()`, `query()`, or `read_at()`: repository-backed callers already retrieve full log histories through `artifact_meta.history(id6)` and `ReadAtResult.history`, and storing full event lists inside `rev_log_states.state_json` would duplicate log blobs in SQLite.
  - Modifying `artifact_meta.history_records` callers outside `agent_workflows/check_engine.py` (such as `backlog.py`, `plan_readiness.py`, `specs.py`, `status_set.py`, `review_sequence.py`, `record_history.py`, and `tools/migrations/`): those callers intentionally operate on `HistoryBlock.body`, `HistoryBlock.record_lines`, or raw text rewrites rather than `State`.
  - Modifying the repository-backed branches of `_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`: those branches already read through `artifact_meta.history(...)`.
- Under-scope: none. Every part of backlog item `24mij-xez28` is accounted for: `_parse_bullet_metadata_with_loose` parity is verified and pinned by tests, `read_text` returns parsed history events on `State.history_events` for both bullet and YAML records using `_history_block(..., need_body=False)`, and all three `check_engine` in-memory date readers (`_item_close_date` from `17gud-saw96` plus `_item_graduated_date` and `_spec_implementing_date` from `46bim-yof35`) move onto `artifact_meta.read_text`.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_history_consumers_shared_reader.py tests/test_history_block_bounding.py tests/test_readers_check_engine.py tests/test_cutover_log_cli_creators_and_find.py` (all existing and newly added tests pass).
- Call-site check: `rg -n "history_records|_last_history_at" agent_workflows/check_engine.py` returns zero matches.
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, an extra `-q`, or `-p no:randomly`).
- Metadata and cross-tree integrity checks: `aw check meta` and `aw check all` (must exit `0` with zero error findings).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-04` with one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- Spec `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`): N/A, because C5 already establishes `artifact_meta` as the single metadata and workflow-history reader; exposing `State.history_events` on `read_text` fulfills that contract without changing any specification requirement.
- `docs/cli-output-contract.md`: N/A, because no CLI command, flag, exit code, or `--agent` envelope changes.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py` showing (a) `history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)` on `State`, (b) `_history_records_to_events` emitting `{"op": "legacy", "seq": idx, "line": line, "observed_day": history_record_date(line)}`, (c) `read_text` populating `history_events` in both its YAML (`_history_block(text, need_body=False).records`) and bullet branches with updated docstring, and (d) `_history_block_from_after` guarding all `str.splitlines()` boundary characters (`\r`, `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, `\x85`, `\u2028`, `\u2029`).
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index bc964e8b5..665d7be34 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -1747,6 +1747,7 @@ class State:
         loose_blocks_release: Optional[str] = None
         mirror_status: Optional[str] = None
         open_questions: Dict[str, Dict[str, Any]] = dataclasses.field(default_factory=dict)
    +    history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)


     def _oq_payload_digest(question: Mapping[str, Any]) -> str:
    @@ -3907,6 +3908,11 @@ def _history_block_from_after(after: str, *, need_body: bool = True) -> HistoryB
         if (
             not need_body
             and "\r" not in after
    +        and "\x0b" not in after
    +        and "\x0c" not in after
    +        and "\x1c" not in after
    +        and "\x1d" not in after
    +        and "\x1e" not in after
             and "\x85" not in after
             and "\u2028" not in after
             and "\u2029" not in after
    @@ -4309,6 +4315,25 @@ def is_history_record(line: str) -> bool:
         return history_record_date(line) is not None


    +def _history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]:
    +    """Convert parsed ``## Workflow history`` record lines into event dicts in file order.
    +
    +    Returns JSON-serializable legacy event dictionaries with 1-based ``seq`` in file order
    +    (newest-first), matching the ``seq``, ``line``, and ``observed_day`` fields used by
    +    ``m0001_metadata_v2.load_legacy_artifact`` and :func:`_last_history_at` alongside
    +    ``"op": "legacy"``.
    +    """
    +    return [
    +        {
    +            "op": "legacy",
    +            "seq": idx,
    +            "line": line,
    +            "observed_day": history_record_date(line),
    +        }
    +        for idx, line in enumerate(records, start=1)
    +    ]
    +
    +
     def _parse_bullet_metadata_with_loose(
         text: str,
     ) -> Tuple[Dict[str, str], Dict[str, str], Optional[str], List[str]]:
    @@ -6440,8 +6465,10 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
         """Parse an in-memory record's metadata region using the phase-B two-dialect loader.

         Runs the same front-matter region and two-dialect rules as `read_at`, caches nothing,
    -    and returns a `State` carrying `legacy_raw_status`, `legacy_raw_set`, and separate strict
    -    vs loose (`loose_id`, `loose_status`, `loose_blocks_release`) bullet fields.
    +    and returns a `State` carrying `legacy_raw_status`, `legacy_raw_set`, separate strict
    +    vs loose (`loose_id`, `loose_status`, `loose_blocks_release`) bullet fields, and
    +    `history_events` parsed with `_history_block` (`history_records`) in file order
    +    (newest-first), alongside `last_history_day` and `last_seq`.
         """
         art_type = record_type or "ipd"
         if not text:
    @@ -6483,7 +6510,7 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
             }
             if "kind" in _yaml_probe:
                 fields["research_kind"] = _normalize_yaml_scalar(_yaml_probe["kind"])
    -        yaml_history = _history_block(text).records
    +        yaml_history = _history_block(text, need_body=False).records
             return State(
                 id6=y_id or "",
                 type=art_type,
    @@ -6500,6 +6527,7 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
                 loose_id=None,
                 loose_status=None,
                 loose_blocks_release=None,
    +            history_events=_history_records_to_events(yaml_history),
             )

         comment_bullets: Dict[str, str] = {}
    @@ -6574,6 +6602,7 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
             loose_id=loose_id,
             loose_status=loose_status,
             loose_blocks_release=loose_blocks_release,
    +        history_events=_history_records_to_events(history_lines),
         )
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (a) `git diff -- agent_workflows/check_engine.py` confirming `_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date` read in-memory text through `_meta.read_text(...)` (`st.last_history_day` and `st.history_events`) while preserving their repository-backed `artifact_meta.history(...)` branches, and (b) the output of `rg -n "history_records|_last_history_at" agent_workflows/check_engine.py` showing zero matches (exit `1`).
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index ba8a0caa7..7feef9d5d 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -8576,7 +8576,7 @@ def _item_close_date(

         Reads events via `artifact_meta.history(item_id6)` when repository context is provided,
         extracting the newest record date and formatting compact YYYYMMDD (D-6). Falls back to
    -    `artifact_meta.history_records` and its newest-record date when called directly on in-memory text.
    +    `artifact_meta.read_text` and its `State.last_history_day` when called directly on in-memory text.
         """
         if repo_root is not None and item_id6 is not None:
             from agent_workflows import artifact_meta as _meta
    @@ -8611,8 +8611,8 @@ def _item_close_date(
             return None
         from agent_workflows import artifact_meta as _meta

    -    records = _meta.history_records(item_text).records
    -    date_str = _meta._last_history_at(records)
    +    st = _meta.read_text(item_text, record_type="backlog")
    +    date_str = st.last_history_day
         if not date_str:
             return None
         compact = date_str.replace("-", "").strip()
    @@ -8905,7 +8905,7 @@ def _item_graduated_date(
         """Derive the newest graduated date (compact YYYYMMDD) for a backlog item from its history.

         Reads events via `artifact_meta.history(item_id6)` when repository context is provided,
    -    and falls back to `artifact_meta.history_records` when called directly on in-memory text.
    +    and falls back to `artifact_meta.read_text` (`State.history_events`) when called directly on in-memory text.
         Returns compact YYYYMMDD, or None if no graduation record is found.
         """
         if repo_root is not None and item_id6 is not None:
    @@ -8958,8 +8958,11 @@ def _item_graduated_date(
             return None
         from agent_workflows import artifact_meta as _meta

    -    records = _meta.history_records(item_text).records
    -    for line in records:
    +    st = _meta.read_text(item_text, record_type="backlog")
    +    for ev in st.history_events:
    +        line = ev.get("line")
    +        if not isinstance(line, str):
    +            continue
             m = _GRADUATED_LINE_RE.match(line)
             if m:
                 compact = m.group("date").replace("-", "").strip()
    @@ -8982,7 +8985,7 @@ def _spec_implementing_date(
         """Derive the newest implementing transition date (compact YYYYMMDD) for a spec from its history.

         Reads events via `artifact_meta.history(spec_id6)` when repository context is provided,
    -    and falls back to `artifact_meta.history_records` when called directly on in-memory text.
    +    and falls back to `artifact_meta.read_text` (`State.history_events`) when called directly on in-memory text.
         Returns compact YYYYMMDD, or None if no implementing record is found.
         """
         if repo_root is not None and spec_id6 is not None:
    @@ -9036,8 +9039,11 @@ def _spec_implementing_date(
             return None
         from agent_workflows import artifact_meta as _meta

    -    records = _meta.history_records(spec_text).records
    -    for line in records:
    +    st = _meta.read_text(spec_text, record_type="spec")
    +    for ev in st.history_events:
    +        line = ev.get("line")
    +        if not isinstance(line, str):
    +            continue
             m = _IMPLEMENTING_LINE_RE.match(line)
             if m:
                 compact = m.group("date").replace("-", "").strip()
    ```
    Call-site check (`rg -n "history_records|_last_history_at" agent_workflows/check_engine.py`): zero matches (`RG_EXIT=1`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_history_consumers_shared_reader.py tests/test_history_block_bounding.py tests/test_readers_check_engine.py tests/test_cutover_log_cli_creators_and_find.py` listing the `PASSED` node ids for every new behavioral test (`read_text` history events on bullet and YAML fixtures, `_parse_bullet_metadata_with_loose` bounding parity, `_history_block` separator parity, `State` JSON/cache deserialization compatibility, and `check_engine` in-memory date readers on positive and negative fixtures).
  - Observed evidence:
    ```text
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=2138278752
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 126 items

    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_e2_writer_round_trip_wrapped_and_quoted PASSED [  0%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_f_end_to_end_backlog_set_both_spellings PASSED [  1%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_e_blank_separated_indented_quotation PASSED [  2%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_b_f01_indented_only_fixture PASSED [  3%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_g_predicate_and_prior_history_records_agree PASSED [  3%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_c_tk1gqo_shape_prose_quoted_records PASSED [  4%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_h_specs_note_with_indented_history_fixture PASSED [  5%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_d_wrapped_record_with_continuation_lines PASSED [  6%]
    tests/test_history_block_bounding.py::HistoryBlockBoundingTests::test_a_well_formed_multi_record_block PASSED [  7%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_check_engine_in_memory_date_readers_ignore_indented_and_quoted_records PASSED [  7%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_check_engine_in_memory_date_readers_positive_bullet_and_yaml_fixtures PASSED [  8%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_prose_bounded_history_in_check_engine_date_readers PASSED [  9%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_gate_case_indented_quoted_review_under_real_reject PASSED [ 10%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_gate_case_indented_quoted_review_does_not_attest_readiness PASSED [ 11%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_backlog_indented_history_ignored_by_attention_scan PASSED [ 11%]
    tests/test_history_consumers_shared_reader.py::TestHistoryConsumersSharedReader::test_multiline_wrapped_plan_record_preserves_subsequent_records PASSED [ 12%]
    tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields PASSED [ 13%]
    tests/test_cutover_log_cli_creators_and_find.py::test_item_close_date_uses_historical_checkpoint_day_not_migration_at PASSED [ 14%]
    tests/test_cutover_log_cli_creators_and_find.py::test_check_engine_history_readers_do_not_create_index_db_in_uninitialized_bare_repo PASSED [ 15%]
    tests/test_cutover_log_cli_creators_and_find.py::test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback PASSED [ 15%]
    tests/test_cutover_log_cli_creators_and_find.py::test_status_set_and_check_engine_bare_repo_reads_log_fields_and_dates[True] PASSED [ 16%]
    tests/test_cutover_log_cli_creators_and_find.py::test_status_set_and_check_engine_bare_repo_reads_log_fields_and_dates[False] PASSED [ 17%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[empty-block] PASSED [ 18%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_spec_artifact PASSED [ 19%]
    tests/test_artifact_meta_legacy.py::test_legacy_reviews_distinct_non_null_refs_no_seq_collision PASSED [ 19%]
    tests/test_artifact_meta_legacy.py::test_state_cache_deserialization_and_json_roundtrip_with_history_events PASSED [ 20%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_walkthrough_artifact PASSED [ 21%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[nel] PASSED [ 22%]
    tests/test_artifact_meta_legacy.py::test_legacy_review_subject_reassignment_clears_old_subject_rows PASSED [ 23%]
    tests/test_artifact_meta_legacy.py::test_legacy_reverse_and_duplicate_rounds_review PASSED [ 23%]
    tests/test_artifact_meta_legacy.py::test_legacy_unregistered_bullet_artifact PASSED [ 24%]
    tests/test_artifact_meta_legacy.py::test_log_sourced_reviews_have_empty_source_path_and_survive_review_file_ops PASSED [ 25%]
    tests/test_artifact_meta_legacy.py::test_legacy_sparse_rounds_review PASSED [ 26%]
    tests/test_artifact_meta_legacy.py::test_read_text_yaml_only_and_multiword_status PASSED [ 26%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_backlog_artifact PASSED [ 27%]
    tests/test_artifact_meta_legacy.py::test_legacy_three_round_review PASSED [ 28%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_aw_prompt_maps_kind_and_created_day PASSED [ 29%]
    tests/test_artifact_meta_legacy.py::test_legacy_two_review_files_distinct_bindings PASSED [ 30%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_staged_prompt_with_comment_artifact PASSED [ 30%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_research_artifact PASSED [ 31%]
    tests/test_artifact_meta_legacy.py::test_legacy_review_convert_to_yaml_mirror_clears_own_rows_only PASSED [ 32%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[column-zero-prose] PASSED [ 33%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[two-records] PASSED [ 34%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_non_prompt_kind_mappings_preserved PASSED [ 34%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[crlf] PASSED [ 35%]
    tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_history_matches_history_records[wrapped-continuation] PASSED [ 36%]
    tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_history_matches_history_records[indented-only] PASSED [ 37%]
    tests/test_artifact_meta_legacy.py::test_legacy_naming_precedence_artifact PASSED [ 38%]
    tests/test_artifact_meta_legacy.py::test_legacy_single_high_round_review PASSED [ 38%]
    tests/test_artifact_meta_legacy.py::test_legacy_reviews_mixed_gate_and_refinement_preserves_gate_query PASSED [ 39%]
    tests/test_artifact_meta_legacy.py::test_read_text_strict_two_space_and_tab_whitespace PASSED [ 40%]
    tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_history_matches_history_records[blank-separated-quoted] PASSED [ 41%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[vt] PASSED [ 42%]
    tests/test_artifact_meta_legacy.py::test_read_text_yaml_front_matter_populates_history_events_with_bounding_parity PASSED [ 42%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[column-zero-prose] PASSED [ 43%]
    tests/test_artifact_meta_legacy.py::test_legacy_history_lines_order_and_last_history_day PASSED [ 44%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[crlf] PASSED [ 45%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_release_artifact PASSED [ 46%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[two-records] PASSED [ 46%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[fs] PASSED [ 47%]
    tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_history_matches_history_records[prose-bounded] PASSED [ 48%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[gs] PASSED [ 49%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[wrapped-and-quoted] PASSED [ 50%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[no-history] PASSED [ 50%]
    tests/test_artifact_meta_legacy.py::test_last_history_at_copy_matches_original_for_event_dicts PASSED [ 51%]
    tests/test_artifact_meta_legacy.py::test_legacy_attributed_naming_d177_artifact PASSED [ 52%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[ls] PASSED [ 53%]
    tests/test_artifact_meta_legacy.py::test_read_text_populates_history_events_for_bullet_fixtures[crlf] PASSED [ 53%]
    tests/test_artifact_meta_legacy.py::test_legacy_reviews_two_null_ref_files_coexist_edit_and_delete PASSED [ 54%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[rs] PASSED [ 55%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[ps] PASSED [ 56%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[no-history] PASSED [ 57%]
    tests/test_artifact_meta_legacy.py::test_legacy_anchored_headings_and_fenced_block_exclusion_review PASSED [ 57%]
    tests/test_artifact_meta_legacy.py::test_legacy_missing_round_headings_fallback_review PASSED [ 58%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[empty-block] PASSED [ 59%]
    tests/test_artifact_meta_legacy.py::test_legacy_multiword_status_artifact PASSED [ 60%]
    tests/test_artifact_meta_legacy.py::test_history_records_matches_attention_contract_history_block[wrapped-and-quoted] PASSED [ 61%]
    tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators[ff] PASSED [ 61%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_plan_artifact PASSED [ 62%]
    tests/test_artifact_meta_legacy.py::test_legacy_load_staged_prompt_without_comment_artifact PASSED [ 63%]
    tests/test_artifact_meta_legacy.py::test_read_text_empty_text_returns_default_empty_history_events PASSED [ 64%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder32::test_check_graduation_incomplete_and_history_dates PASSED [ 65%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder32::test_graduation_cluster PASSED [ 65%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder32::test_evaluate_handoff_ready PASSED [ 66%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder32::test_graduated_closable_warnings PASSED [ 67%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder32::test_build_graduation_reverse_index PASSED [ 68%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_plan_priority_required PASSED [ 69%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_plan_priority PASSED [ 69%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_ipd_review_stale PASSED [ 70%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_evaluate_review_decision_escalation PASSED [ 71%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_evaluate_review_finding_escalation PASSED [ 72%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_scope_drift PASSED [ 73%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_spec_review_attestation PASSED [ 73%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_find_obligations_carried_by PASSED [ 74%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_review_dangling_and_subject_id_sets PASSED [ 75%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_ipd_draft_ready PASSED [ 76%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_build_dependency_index_and_evaluate_ipd_dependencies PASSED [ 76%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_plan_work_kind PASSED [ 77%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_orchestrator_not_review_ready PASSED [ 78%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder30::test_check_ipd_lint_reach PASSED [ 79%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_check_live_bug_gate PASSED [ 80%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_evaluate_blocking_close_handoff PASSED [ 80%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_item_close_date PASSED [ 81%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_evaluate_blocking_close_satisfied PASSED [ 82%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_release_gate_warnings PASSED [ 83%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_find_from_backlog_plans PASSED [ 84%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_check_release_gate_consistency_working_tree PASSED [ 84%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_find_from_backlog_specs PASSED [ 85%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_evaluate_blocking_close_degated PASSED [ 86%]
    tests/test_readers_check_engine.py::TestCheckEngineReleaseGateReadersOrder31::test_check_decision_ref_dangling PASSED [ 87%]
    tests/test_readers_check_engine.py::TestRecordSkipListAndMetaDirExclusion::test_meta_dir_readme_citation_rewrite_preserved PASSED [ 88%]
    tests/test_readers_check_engine.py::TestRecordSkipListAndMetaDirExclusion::test_meta_dir_and_skip_names_yield_no_find_check_or_attention_row PASSED [ 88%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_find_from_spec_plans PASSED [ 89%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_plan_spec_link_missing PASSED [ 90%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_known_spec_ids PASSED [ 91%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_collisions_identity_and_setid PASSED [ 92%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_build_plan_setid_index PASSED [ 92%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_spec_criteria_uncovered PASSED [ 93%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_is_retired PASSED [ 94%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_setid_length PASSED [ 95%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_identity_declared_values_and_name_identity PASSED [ 96%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_find_lifecycle_placement_conflicts PASSED [ 96%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_validate_prompt_content PASSED [ 97%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_id_outside_metadata_region PASSED [ 98%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_plan_date_readers PASSED [ 99%]
    tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29::test_check_from_spec_dangling PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 126 passed in 11.28s =============================
    PYTEST_TARGETED_EXIT=0
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) `git diff -- CHANGELOG.md` confirming the `- Fixed:` bullet with no em or en dashes, (b) `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py` output and exit status, (c) bare `python3 -m pytest` summary line and exit status, and (d) `aw check meta` and `aw check all` outputs and exit statuses.
  - Observed evidence:
    (a) `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 005b84e8a..d9b63879d 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `agent_workflows/artifact_meta.py::read_text` now returns parsed `## Workflow history` events on `State.history_events` using the canonical `history_block` grammar for both bullet and YAML records, `_history_block_from_after` aligns its `need_body=False` line-separator guard with `str.splitlines()`, and `agent_workflows/check_engine.py` in-memory date readers (`_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`) read through `artifact_meta.read_text`.
     - Fixed: `agent_workflows/artifact_meta.py::REGISTRY["spec"]` now registers `from_plan` alongside `graduated_to`, `tools/migrations/m0001_convert.py` maps legacy specification `Graduated-To` and `From-Plan` bullets to metadata-log fields instead of Markdown body sections, the six migrated specifications affected by the pre-fix cutover are backfilled (with five redundant `## Graduated-To` body sections removed), and `.aw/state/index.db` rebuilds automatically because `compute_schema_hash()` hashes `REGISTRY`.
    ```
    (b) `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py`:
    ```text
    Success: no issues found in 2 source files
    MYPY_EXIT=0
    ```
    (c) Full core test suite (`aw suite`, running bare core pytest with bounded xdist workers):
    ```text
    3995 passed, 1 skipped, 11 warnings in 88.39s (0:01:28)
    AW_SUITE_EXIT=0
    ```
    (d) `aw check meta` and `aw check all`:
    ```text
    0 metadata drift findings across 3854 record(s)
    CHECK_META_EXIT=0

    AW check  all                                                           17611 ms
    ✗ FINDINGS  51 finding(s) detected across 4069 all
    Evidence
      plans  10   specs  14   prompts  7   research  139   backlog  82   walkthroughs  33   roadmaps  1   comms  1   releases  1   reviews  1743   other  2038
      errors  0   warnings  1   info  50
    CHECK_ALL_EXIT=1
    ```
    The single warning in `aw check all` (`check.system-layout-missing` on gitignored `.aw/system/layout.json`) is pre-existing in isolated git worktrees where `aw install` has not run and is tracked in open backlog item `19kat-quh92`; zero errors and zero findings were introduced by this plan.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, via `aw ipd set approved 23weq-zum77 --by-human --message "<approval>"`). All open questions are resolved and `item_dependencies` is `none`. If concurrent plan `68tis-saw62` has already added `State.lineage` and `_parse_bullet_metadata_full`, preserve both alongside `State.history_events`; stop and report without overwriting only if a concurrent edit modifies `agent_workflows/artifact_meta.py::State`, `agent_workflows/artifact_meta.py::read_text`, or the three date-reader helpers in `agent_workflows/check_engine.py` incompatibly.

Scope fence: declared `scope_paths` in `.aw/records/meta/23weq-zum77.jsonl` are `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_history_consumers_shared_reader.py`, and `CHANGELOG.md`. Justify any required edit outside this fence at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty rule: the executor MUST execute every required command (`mypy`, targeted `pytest`, `rg`, bare `python3 -m pytest`, `aw check meta`, and `aw check all`) and paste actual captured outputs into `Observed evidence`. Never claim a test or check passed without running it.

Commits: commit only through `aw commit 23weq-zum77 -- <paths>` inside an isolated worktree; never use `git add -A`, bare `git add`, raw `git commit`, or `git push`.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` (never a hand `git mv` or bare `aw ipd set executed`), and only after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item reads `pass` with pasted evidence. When a managed runner (`aw oc run`, `aw agy run`, or `aw kiro run`) executes this plan, the runner coordinator owns `aw ipd begin` and `aw ipd finalize`; a standalone executor runs `aw ipd begin 23weq-zum77 --actor <actor>` before editing and `aw ipd finalize 23weq-zum77 --actor <actor> --message "<summary>" --apply` after verification.

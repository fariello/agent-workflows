---
id: 23weq-zum77
status: reviewed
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

- [ ] E-01 Add `history_events` to `agent_workflows/artifact_meta.py::State`, populate it in both branches of `artifact_meta.read_text`, and tighten the fast-path separator guard in `_history_block_from_after`.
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
  - Execution state: pending

### Task group 2: Route `check_engine` in-memory date readers through `artifact_meta.read_text`

- [ ] E-02 Replace the direct `artifact_meta.history_records` and `artifact_meta._last_history_at` in-memory fallbacks in `agent_workflows/check_engine.py` (`_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`) with `artifact_meta.read_text`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/check_engine.py::_item_close_date`, keep the repository-backed branch (`repo_root is not None and item_id6 is not None`, reading `artifact_meta.history`) unchanged. In the in-memory branch (when `item_text` is provided without repository context), read `st = _meta.read_text(item_text, record_type="backlog")`, read `date_str = st.last_history_day`, and format compact `YYYYMMDD` (returning `None` when `date_str` is absent or shorter than 8 characters after stripping hyphens and whitespace). Update the docstring to name `artifact_meta.read_text`.
    - In `agent_workflows/check_engine.py::_item_graduated_date`, keep the repository-backed branch unchanged. In the in-memory branch, read `st = _meta.read_text(item_text, record_type="backlog")`, iterate `ev.get("line")` over `st.history_events` (skipping non-string values), match `_GRADUATED_LINE_RE`, and return the first matching compact `YYYYMMDD` date (or `None`). Update the docstring to name `artifact_meta.read_text`.
    - In `agent_workflows/check_engine.py::_spec_implementing_date`, keep the repository-backed branch unchanged. In the in-memory branch, read `st = _meta.read_text(spec_text, record_type="spec")`, iterate `ev.get("line")` over `st.history_events` (skipping non-string values), match `_IMPLEMENTING_LINE_RE`, and return the first matching compact `YYYYMMDD` date (or `None`). Update the docstring to name `artifact_meta.read_text`.
    - Confirm that zero calls to `_meta.history_records` or `_meta._last_history_at` remain in `agent_workflows/check_engine.py`.
  - Execution state: pending

### Task group 3: Behavioral parity tests

- [ ] E-03 Add behavioral tests in `tests/test_artifact_meta_legacy.py` and `tests/test_history_consumers_shared_reader.py` pinning `read_text` history events, `_parse_bullet_metadata_with_loose` bounding parity, `_history_block` separator parity, `State` cache deserialization, and `check_engine` in-memory date readers.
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
  - Execution state: pending

### Task group 4: Changelog entry and full validation

- [ ] E-04 Record the change in `CHANGELOG.md` and run static type checks, targeted tests, the bare repository test suite, and metadata integrity checks.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/artifact_meta.py::read_text` now returns parsed `## Workflow history` events on `State.history_events` using the canonical `history_block` grammar for both bullet and YAML records, `_history_block_from_after` aligns its `need_body=False` line-separator guard with `str.splitlines()`, and `agent_workflows/check_engine.py` in-memory date readers (`_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date`) read through `artifact_meta.read_text`. Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py`, targeted pytest (`python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_history_consumers_shared_reader.py tests/test_history_block_bounding.py tests/test_readers_check_engine.py tests/test_cutover_log_cli_creators_and_find.py`), bare `python3 -m pytest`, `aw check meta`, and `aw check all`; confirm zero errors and zero test failures.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py` showing (a) `history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)` on `State`, (b) `_history_records_to_events` emitting `{"op": "legacy", "seq": idx, "line": line, "observed_day": history_record_date(line)}`, (c) `read_text` populating `history_events` in both its YAML (`_history_block(text, need_body=False).records`) and bullet branches with updated docstring, and (d) `_history_block_from_after` guarding all `str.splitlines()` boundary characters (`\r`, `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, `\x85`, `\u2028`, `\u2029`).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste (a) `git diff -- agent_workflows/check_engine.py` confirming `_item_close_date`, `_item_graduated_date`, and `_spec_implementing_date` read in-memory text through `_meta.read_text(...)` (`st.last_history_day` and `st.history_events`) while preserving their repository-backed `artifact_meta.history(...)` branches, and (b) the output of `rg -n "history_records|_last_history_at" agent_workflows/check_engine.py` showing zero matches (exit `1`).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_artifact_meta_legacy.py tests/test_history_consumers_shared_reader.py tests/test_history_block_bounding.py tests/test_readers_check_engine.py tests/test_cutover_log_cli_creators_and_find.py` listing the `PASSED` node ids for every new behavioral test (`read_text` history events on bullet and YAML fixtures, `_parse_bullet_metadata_with_loose` bounding parity, `_history_block` separator parity, `State` JSON/cache deserialization compatibility, and `check_engine` in-memory date readers on positive and negative fixtures).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste (a) `git diff -- CHANGELOG.md` confirming the `- Fixed:` bullet with no em or en dashes, (b) `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/check_engine.py` output and exit status, (c) bare `python3 -m pytest` summary line and exit status, and (d) `aw check meta` and `aw check all` outputs and exit statuses.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, via `aw ipd set approved 23weq-zum77 --by-human --message "<approval>"`). All open questions are resolved and `item_dependencies` is `none`. If concurrent plan `68tis-saw62` has already added `State.lineage` and `_parse_bullet_metadata_full`, preserve both alongside `State.history_events`; stop and report without overwriting only if a concurrent edit modifies `agent_workflows/artifact_meta.py::State`, `agent_workflows/artifact_meta.py::read_text`, or the three date-reader helpers in `agent_workflows/check_engine.py` incompatibly.

Scope fence: declared `scope_paths` in `.aw/records/meta/23weq-zum77.jsonl` are `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_history_consumers_shared_reader.py`, and `CHANGELOG.md`. Justify any required edit outside this fence at finalize with `--scope-reason`, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty rule: the executor MUST execute every required command (`mypy`, targeted `pytest`, `rg`, bare `python3 -m pytest`, `aw check meta`, and `aw check all`) and paste actual captured outputs into `Observed evidence`. Never claim a test or check passed without running it.

Commits: commit only through `aw commit 23weq-zum77 -- <paths>` inside an isolated worktree; never use `git add -A`, bare `git add`, raw `git commit`, or `git push`.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` (never a hand `git mv` or bare `aw ipd set executed`), and only after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` item reads `pass` with pasted evidence. When a managed runner (`aw oc run`, `aw agy run`, or `aw kiro run`) executes this plan, the runner coordinator owns `aw ipd begin` and `aw ipd finalize`; a standalone executor runs `aw ipd begin 23weq-zum77 --actor <actor>` before editing and `aw ipd finalize 23weq-zum77 --actor <actor> --message "<summary>" --apply` after verification.

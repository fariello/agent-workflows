---
id: 67gep-jox31
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/67gep-jox31.jsonl; use `aw show 67gep-jox31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add public single-pass metadata-block scanner in artifact_meta and migrate runner_shared._region_bullet_keys

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add a public, single-pass metadata-block scanner (`artifact_meta.scan_metadata_block` returning `artifact_meta.MetadataBlockScan`) in `agent_workflows/artifact_meta.py` that parses every metadata bullet matching `_IPD_META_LINE_RE` with its original key spelling, every duplicate value in file order, and every non-bullet line. Back `artifact_meta.parse_metadata_block` with `scan_metadata_block` so `_IPD_META_LINE_RE` is matched in one place, and migrate `agent_workflows/runner_shared.py::_region_bullet_keys` off its line-by-line `parse_metadata_block([line])` loop. This Implementation Plan Document (IPD) graduates backlog item `63yod-six85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Public single-pass metadata-block scanner in `agent_workflows/artifact_meta.py`

- [x] E-01 In `agent_workflows/artifact_meta.py`, define `MetadataBlockScan(NamedTuple)` (with `bullets: Tuple[Tuple[str, str], ...]` and `other_lines: Tuple[str, ...]`) and public `scan_metadata_block(source: Union[str, Sequence[str]]) -> MetadataBlockScan` immediately beside `parse_metadata_block`, then refactor `_parse_metadata_block` to consume `scan_metadata_block(lines).bullets`.
  - Depends on: none
  - Expected outcome: `artifact_meta.scan_metadata_block` accepts either a `str` or a `Sequence[str]`. For `str`, it splits with `_split_lf_lines` (Line Feed (LF) and Carriage Return plus Line Feed (CRLF) only, never splitting on bare Carriage Return (CR) `\r`, C1 Next Line `\x85`, Unicode Line Separator U+2028, Unicode Paragraph Separator U+2029, or C0 vertical separators). For `Sequence[str]`, it strips at most one trailing CRLF or LF per element via `_strip_lf_eol`. Lines matching `_IPD_META_LINE_RE` append `(m.group("field").strip(" \t"), m.group("value").strip(" \t"))` to `bullets` in file order without collapsing duplicates, and non-matching lines (including blank lines, headings, YAML Ain't Markup Language (YAML) fences `---`, and prose) append verbatim to `other_lines`. `_parse_metadata_block` iterates `scan_metadata_block(lines).bullets` and preserves identical `(fields, errors)` output on valid LF/CRLF inputs (first-occurrence-wins `fields` plus `duplicate field` and `unknown field` `MetaError` records) while preserving non-LF characters inside values via `.strip(" \t")`. `list_metadata_bullets` and `_TOP_BULLET_KEY_RE` remain unchanged for existing `specs.py` and `backlog.py` callers, and docstrings on `scan_metadata_block` and `list_metadata_bullets` state the contract boundary between them.
  - Execution state: performed

### Task group 2: Migrate `runner_shared._region_bullet_keys` off line-by-line `parse_metadata_block`

- [x] E-02 In `agent_workflows/runner_shared.py`, refactor `_region_bullet_keys` to call `artifact_meta.scan_metadata_block(region)` once instead of looping `artifact_meta.parse_metadata_block([line])` over `region.splitlines()`, and update its docstring to name `artifact_meta.scan_metadata_block`.
  - Depends on: E-01
  - Expected outcome: `runner_shared._region_bullet_keys(region)` calls `_meta.scan_metadata_block(region)` once, builds `keys: dict[str, list[str]]` preserving every original key spelling and every duplicate value in order, returns `(keys, scanned.other_lines)`, contains no `parse_metadata_block` loop or `region.splitlines()` call, and keeps `classify_records_only_front_matter_conflict` and `apply_records_only_rederivation` behavior identical on valid inputs while preventing crafted non-LF separators (such as bare `\r` or U+2028) from forging synthetic bullets.
  - Execution state: performed

### Task group 3: Behavioral unit tests for `scan_metadata_block` and `_region_bullet_keys`

- [x] E-03 Add behavioral unit tests in `tests/test_ipd_schema.py` (for `artifact_meta.scan_metadata_block` and its parity with `parse_metadata_block`) and in `tests/test_records_only_lane_rederive.py` (new standalone functions marked `@pytest.mark.core`, leaving existing real-git tests unmarked, for `runner_shared._region_bullet_keys` and `classify_records_only_front_matter_conflict`), asserting only observable outputs and never inspecting source code. Then run every validation gate under `## Required tests / validation` (`pytest`, `mypy`, `aw check meta`, `aw check plans`, and `aw sanitize --agent`) and commit all modified files via `aw commit 67gep-jox31`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_ipd_schema.py` verifies `scan_metadata_block` on `str` and `Sequence[str]` inputs, original key spelling including hyphenated/space-bearing/slash-bearing keys (`Highest E allocated`, `Quarantine owner`, `Quarantine follow-up`, `From-Backlog`, and a slash-bearing key), duplicate key order and values, `other_lines` preservation (level-1 Markdown headings, blank lines, YAML fences `---`, prose), empty input (`""` and `[]`), CRLF normalization, non-LF separator resistance (bare `\r`, `\x85`, U+2028, U+2029), and parity with `parse_metadata_block`. `tests/test_records_only_lane_rederive.py` verifies `_region_bullet_keys` and `classify_records_only_front_matter_conflict` on duplicate keys, space-bearing keys (`Highest E allocated`), non-bullet metadata line changes, and crafted U+2028 / bare `\r` values that must not forge synthetic bullets. All targeted tests, `mypy`, core suite (`aw suite` or bare `python3 -m pytest`), and repository hygiene gates pass with 0 failures, and changes land in a path-scoped `aw commit 67gep-jox31`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata-block line grammar**: `agent_workflows/artifact_meta.py::_IPD_META_LINE_RE` (`r"^- (?P<field>[A-Za-z][A-Za-z /-]*?):\s?(?P<value>.*)$"`) owns the IPD metadata-block line grammar. Recognized IPD fields in `agent_workflows/ipd_schema.py::META_RECOGNIZED` include space-bearing names (`Highest E allocated`, `Quarantine owner`, `Quarantine follow-up`), pinned by `tests/test_ipd_schema.py::MetadataBlockParseTests`.
- **Shared LF/CRLF line-splitting helpers**: Executed IPD `50roj-gif33` added pure LF/CRLF helpers in `agent_workflows/artifact_meta.py` (`_strip_lf_eol` and `_split_lf_lines`) so parsers never split on bare `\r`, `\x85`, U+2028, U+2029, or C0 vertical separators.
- **Sibling spec/backlog bullet reader**: Commit `fabc31dfe` (`metastore(fkvrc7)`) added `agent_workflows/artifact_meta.py::list_metadata_bullets` using `_TOP_BULLET_KEY_RE` (`r"^- ([A-Za-z0-9_-]+):(?:\s*(.*))?$"`) for `agent_workflows/specs.py` and `agent_workflows/backlog.py`, pinned by `tests/test_backlog_metadata_duplicate_and_gate_summary.py::test_list_metadata_bullets_preserves_spelling_duplicates_and_crlf` and `test_list_metadata_bullets_boundary_modes`.
- **NamedTuple return convention**: `agent_workflows/artifact_meta.py` uses immutable `NamedTuple` types for structured single-pass parser results (`HistoryBlock`, `HistorySection`, `FieldDef`, `BodyMetrics`).
- **Python compatibility and tests**: Standard library only, Python 3.9+ compatible, `python3 -m mypy` clean, bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`), and behavioral tests only (no source-code inspection with `inspect`, `ast`, regex, or line counting).

## Findings

| ID | Location / Source | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::_region_bullet_keys` | Still loops `artifact_meta.parse_metadata_block([line])` one line at a time over `region.splitlines()` to collect every duplicate key value and separate non-bullet lines (`other`). Using `region.splitlines()` also splits on bare `\r` and Unicode line separators such as U+2028. |
| F-02 | `agent_workflows/plans_refs.py` (commit `8bc6939cd`) | `plans_refs._check_order_lines`, named in backlog item `63yod-six85` on 2026-11-24, was removed during the metadata-v2 cutover (`8bc6939cd`) when `plans_refs` switched to writing `Set` and `Order` through `artifact_meta.append` (`plans_refs._set_order_events`). No `_check_order_lines` or `parse_metadata_block` call remains in `agent_workflows/plans_refs.py`. |
| F-03 | `agent_workflows/artifact_meta.py::list_metadata_bullets`, `tests/test_records_only_lane_rederive.py::test_a_gate_or_attestation_key_is_never_this_shape` | `list_metadata_bullets` (added in `fabc31dfe` for `specs.py` and `backlog.py`) cannot replace `_region_bullet_keys` because: (1) `_TOP_BULLET_KEY_RE` rejects space- and slash-bearing IPD keys such as `Highest E allocated`, which `test_a_gate_or_attestation_key_is_never_this_shape` asserts must be recognized as a non-allow-listed key; (2) `list_metadata_bullets` discards non-bullet lines (`other_lines`), which `classify_records_only_front_matter_conflict` needs to prove `base_other == incoming_other`; and (3) `list_metadata_bullets` preserves non-right-stripped raw values and stops at `## ` or leading-block boundaries required by `specs.py` and `backlog.py`. |
| F-04 | `agent_workflows/artifact_meta.py::_parse_metadata_block` | Currently owns the only `_IPD_META_LINE_RE` loop and collapses duplicate keys to first-occurrence-wins while discarding non-bullet lines. Factoring a public `scan_metadata_block` returning `MetadataBlockScan(bullets, other_lines)` lets both `_parse_metadata_block` and `runner_shared._region_bullet_keys` share one single-pass parser with no duplicated regex logic. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Define `class MetadataBlockScan(NamedTuple)` with `bullets: Tuple[Tuple[str, str], ...]` and `other_lines: Tuple[str, ...]`.
   - Add `def scan_metadata_block(source: Union[str, Sequence[str]]) -> MetadataBlockScan`:
     - Normalize input to lines via `_split_lf_lines(source)` when `isinstance(source, str)` or `(_strip_lf_eol(raw) for raw in source)` for any `Sequence[str]`.
     - Match each line against `_IPD_META_LINE_RE`. On match, append `(m.group("field").strip(" \t"), m.group("value").strip(" \t"))` to `bullets` without collapsing duplicates; on non-match (including blank lines, headings, YAML fences `---`, and prose), append `line` verbatim to `other_lines`.
     - Return `MetadataBlockScan(bullets=tuple(bullets), other_lines=tuple(other_lines))`.
   - Refactor `_parse_metadata_block(lines)` to iterate `scan_metadata_block(lines).bullets`, keeping the exact first-occurrence-wins `fields` map and `MetaError` diagnostics (`duplicate field`, `unknown field`).
   - Leave `list_metadata_bullets` and `_TOP_BULLET_KEY_RE` unchanged; add brief cross-referencing docstring notes distinguishing `scan_metadata_block` (bounded IPD metadata-block grammar with space/slash keys and `other_lines`) from `list_metadata_bullets` (document-level single-token `- Key:` bullets for specs and backlog items).
2. **`agent_workflows/runner_shared.py` (`E-02`)**:
   - Replace the per-line `parse_metadata_block([line])` loop and `region.splitlines()` call inside `_region_bullet_keys(region)` with a single call to `_meta.scan_metadata_block(region)`.
   - Populate `keys: dict[str, list[str]]` from `scanned.bullets` and return `(keys, scanned.other_lines)`.
   - Update `_region_bullet_keys`'s docstring to describe the single-pass `artifact_meta.scan_metadata_block` call.
3. **`tests/test_ipd_schema.py` and `tests/test_records_only_lane_rederive.py` (`E-03`)**:
   - Add behavioral unit tests covering `scan_metadata_block`, its parity with `parse_metadata_block`, and `_region_bullet_keys` / `classify_records_only_front_matter_conflict` across normal, duplicate, space/slash-key, non-bullet-line, CRLF, and non-LF separator inputs.

The diagram below shows the line-classification branch inside `artifact_meta.scan_metadata_block` and how `artifact_meta.parse_metadata_block`, `runner_shared._region_bullet_keys`, and the unchanged sibling `artifact_meta.list_metadata_bullets` relate:

```mermaid
flowchart TD
    SRC["Input: str or Sequence[str]"] --> TYPE{"isinstance(source, str)?"}
    TYPE -->|Yes| SPLIT["_split_lf_lines(source)"]
    TYPE -->|No| STRIP["_strip_lf_eol(raw) per line"]
    SPLIT --> MATCH{"Matches _IPD_META_LINE_RE?"}
    STRIP --> MATCH
    MATCH -->|Yes| BULLETS["Append (field, value) to MetadataBlockScan.bullets"]
    MATCH -->|No| OTHER["Append line to MetadataBlockScan.other_lines"]
    BULLETS --> SCAN["artifact_meta.scan_metadata_block"]
    OTHER --> SCAN
    SCAN -->|"bullets (first-wins + MetaError)"| PMB["artifact_meta.parse_metadata_block"]
    SCAN -->|"bullets + other_lines"| RBK["runner_shared._region_bullet_keys"]
    SPEC["specs.py and backlog.py"] -->|"unchanged _TOP_BULLET_KEY_RE contract"| LMB["artifact_meta.list_metadata_bullets"]
```

## Deferred / out of scope (with reason)

- **`agent_workflows/plans_refs.py::_check_order_lines`**: Already removed during the metadata-v2 cutover (`8bc6939cd`); no work remains in `agent_workflows/plans_refs.py`.
  - Carrier-Declined: `plans_refs._check_order_lines` was removed during the metadata-v2 cutover (commit `8bc6939cd`), and `agent_workflows/plans_refs.py` now writes `Set` and `Order` through `artifact_meta.append` with no remaining `parse_metadata_block` call.
- **`agent_workflows/artifact_meta.py::list_metadata_bullets` and its callers (`agent_workflows/specs.py`, `agent_workflows/backlog.py`)**: Intentionally unchanged because `_TOP_BULLET_KEY_RE` rejects space-bearing prose bullets before `## ` headings in specs and preserves raw unstripped values pinned by `tests/test_backlog_metadata_duplicate_and_gate_summary.py`.
  - Carrier-Declined: `list_metadata_bullets` serves a distinct spec/backlog contract (`_TOP_BULLET_KEY_RE`, raw values, heading/leading-block stopping) that must remain unchanged; no follow-up migration is wanted.
- **`agent_workflows/artifact_rename.py::_metadata_bullets`**: Already makes a single whole-region call to `artifact_meta.parse_metadata_block` (not a per-line loop) and only inspects first-occurrence `Set`, `Order`, and `Id`; outside backlog item `63yod-six85`.
  - Carrier-Declined: `artifact_rename._metadata_bullets` already calls `parse_metadata_block` once per region rather than looping per line and needs only first-occurrence values, so no refactor is required.

## Scope check

- Over-scope: none. Every file in `scope_paths` (`aw show 67gep-jox31`: `agent_workflows/artifact_meta.py`, `agent_workflows/runner_shared.py`, `tests/test_ipd_schema.py`, `tests/test_records_only_lane_rederive.py`) directly implements or tests `scan_metadata_block` and the `_region_bullet_keys` migration.
- Under-scope: none. All surviving callers named in backlog item `63yod-six85` (`runner_shared._region_bullet_keys`) are migrated, `plans_refs._check_order_lines` is verified absent in commit `8bc6939cd`, and `parse_metadata_block` shares the single-pass scanner so `_IPD_META_LINE_RE` is not duplicated.

## Required tests / validation

- Targeted unit tests:
  - `python3 -m pytest tests/test_ipd_schema.py tests/test_records_only_lane_rederive.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_specs_metadata_duplicate_bullet.py`
- Static type checking:
  - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py`
- Full core test suite:
  - `aw suite` (runs bare `python3 -m pytest` with `AW_CORE_BUDGET_ENFORCE=0` per maintainer ruling `80jiy-yox90` `OQ-02`, avoiding unrelated failure on the pre-existing 30s core wall-time gap tracked in `90kuc-tit99`) or bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; verify 0 test failures)
- Repository hygiene checks:
  - `aw check meta`, `aw check plans`, and `aw sanitize --agent`

## Spec / documentation sync

N/A: `agent_workflows/artifact_meta.py::scan_metadata_block` and `MetadataBlockScan` are internal Python library APIs within the existing `artifact_meta` module under spec `45xew-rij49`; no Command-Line Interface (CLI) surface, user-facing guide, or specification section names `parse_metadata_block` or `_region_bullet_keys` as a public user contract. Docstrings in `agent_workflows/artifact_meta.py` and `agent_workflows/runner_shared.py` are updated in place under `E-01` and `E-02`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/artifact_meta.py` hunk showing `MetadataBlockScan`, `scan_metadata_block`, and `_parse_metadata_block` delegating to `scan_metadata_block(lines).bullets` while leaving `list_metadata_bullets` behavior unchanged; paste `python3 -m mypy agent_workflows/artifact_meta.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_ipd_schema.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_specs_metadata_duplicate_bullet.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 4d897e531..e34cd8486 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3675,6 +3675,58 @@ def _first_set_token(value: Optional[str]) -> Optional[str]:
     _IPD_META_LINE_RE = re.compile(r"^- (?P<field>[A-Za-z][A-Za-z /-]*?):\s?(?P<value>.*)$")


    +class MetadataBlockScan(NamedTuple):
    +    """Structured result from scanning a bounded Implementation Plan Document (IPD) metadata block.
    +
    +    ``bullets`` holds every ``(field, value)`` pair matching ``_IPD_META_LINE_RE`` in file order,
    +    preserving original key spelling and duplicate keys. ``other_lines`` holds every non-matching
    +    line verbatim after stripping a single trailing Line Feed (LF) or Carriage Return plus Line
    +    Feed (CRLF) line ending.
    +    """
    +
    +    bullets: Tuple[Tuple[str, str], ...]
    +    other_lines: Tuple[str, ...]
    +
    +
    +def scan_metadata_block(source: Union[str, Sequence[str]]) -> MetadataBlockScan:
    +    """Scan a bounded IPD metadata block in one pass into bullets and non-bullet lines.
    +    ...
    +    """
    +    lines: Iterable[str]
    +    if isinstance(source, str):
    +        lines = _split_lf_lines(source)
    +    else:
    +        lines = (_strip_lf_eol(raw) for raw in source)
    +    bullets: List[Tuple[str, str]] = []
    +    other_lines: List[str] = []
    +    for line in lines:
    +        m = _IPD_META_LINE_RE.match(line)
    +        if m:
    +            bullets.append(
    +                (m.group("field").strip(" \t"), m.group("value").strip(" \t"))
    +            )
    +        else:
    +            other_lines.append(line)
    +    return MetadataBlockScan(bullets=tuple(bullets), other_lines=tuple(other_lines))
    +
    +
     def _parse_metadata_block(
         lines: Sequence[str],
     ) -> Tuple[Dict[str, str], List[_ipd_schema.MetaError]]:
    @@ -3686,16 +3738,7 @@ def _parse_metadata_block(
         fields: Dict[str, str] = {}
         errors: List[_ipd_schema.MetaError] = []
         seen: Dict[str, int] = {}
    -    for raw in lines:
    -        line = raw.rstrip("\n")
    -        if not line.strip():
    -            continue
    -        m = _IPD_META_LINE_RE.match(line)
    -        if not m:
    -            # A non-bullet, non-blank line inside the metadata run ends the block for our purposes.
    -            continue
    -        field = m.group("field").strip()
    -        value = m.group("value").strip()
    +    for field, value in scan_metadata_block(lines).bullets:
             seen[field] = seen.get(field, 0) + 1
    @@ -3736,6 +3779,12 @@ def list_metadata_bullets(
         When ``leading_block_only`` is ``True`` (for backlog items), stops at the first ``## ``
         heading or the first non-blank line that does not start with ``"- "`` (including indented
         sub-bullets).
    +
    +    Contract boundary with ``scan_metadata_block``: ``list_metadata_bullets`` serves document-level
    +    spec and backlog reads using ``_TOP_BULLET_KEY_RE`` (single-token keys, raw unstripped values,
    +    heading and leading-block stopping). For bounded IPD metadata blocks that allow space- or
    +    slash-bearing keys (``_IPD_META_LINE_RE``) and need non-bullet ``other_lines`` preserved, use
    +    ``scan_metadata_block``.
         """
    ```
    ```text
    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file

    $ python3 -m pytest tests/test_ipd_schema.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_specs_metadata_duplicate_bullet.py
    ....................................................                     [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    52 passed in 4.46s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunk showing `_region_bullet_keys` calling `artifact_meta.scan_metadata_block(region)` once with no `parse_metadata_block` loop or `region.splitlines()` call and an updated docstring; paste `rg -n "parse_metadata_block" agent_workflows/runner_shared.py` output confirming zero matches (exit `1`); paste `python3 -m mypy agent_workflows/runner_shared.py` output (`Success: no issues found`); and paste `python3 -m pytest tests/test_records_only_lane_rederive.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 0cfb6926d..0e0754417 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -7023,28 +7023,23 @@ def _split_metadata_region(text: str) -> tuple[str, str]:


     def _region_bullet_keys(region: str) -> tuple[dict[str, list[str]], tuple[str, ...]]:
    -    """Every `- Key: value` bullet in a metadata region, plus every line that is NOT one.
    +    """Return every `- Key: value` bullet in a metadata region and every non-bullet line.

    -    Each line is read through `artifact_meta.parse_metadata_block`, one line at a time, so every
    -    occurrence of a duplicated key is kept (the block parser alone keeps only the first). This
    -    classifier must enumerate EVERY key present to prove that only allow-listed ones were added.
    +    Reads ``region`` in one pass through ``artifact_meta.scan_metadata_block`` so original key
    +    spelling and every duplicate value are kept in file order without splitting on bare ``\\r``
    +    or Unicode line separators. This classifier must enumerate every key present to prove that
    +    only allow-listed keys were added.

    -    The NON-bullet lines are returned because they must be UNCHANGED for this shape to hold: a
    -    difference there is prose or structure, not a field addition, and the classifier must not
    -    generalize past what it measured.
    +    The non-bullet lines are returned in order because they must be unchanged for this conflict
    +    shape to hold: a difference there is prose or structure, not a pure field addition.
         """
         from agent_workflows import artifact_meta as _meta

    +    scanned = _meta.scan_metadata_block(region)
         keys: dict[str, list[str]] = {}
    -    other: list[str] = []
    -    for line in region.splitlines():
    -        fields, _errors = _meta.parse_metadata_block([line])
    -        if fields:
    -            for key, value in fields.items():
    -                keys.setdefault(key, []).append(value)
    -        else:
    -            other.append(line)
    -    return keys, tuple(other)
    +    for key, value in scanned.bullets:
    +        keys.setdefault(key, []).append(value)
    +    return keys, scanned.other_lines
    ```
    ```text
    $ rg -n "parse_metadata_block" agent_workflows/runner_shared.py; echo "exit=$?"
    exit=1

    $ python3 -m mypy agent_workflows/runner_shared.py
    Success: no issues found in 1 source file

    $ python3 -m pytest tests/test_records_only_lane_rederive.py
    .....................................                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    37 passed in 2.03s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_ipd_schema.py tests/test_records_only_lane_rederive.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_specs_metadata_duplicate_bullet.py` output showing 0 failures across the new behavioral tests (including `str` vs `Sequence[str]`, space/slash keys, duplicate values, `other_lines`, CRLF, and non-LF separator cases); paste `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` output (`Success: no issues found`); paste `aw suite` (or bare `python3 -m pytest`) pass summary showing 0 test failures; and paste `aw check meta --agent` (`outcome: clean`, `exit: 0`), `aw check plans --agent` (`outcome: conforms`, `exit: 0`, 0 error/warning findings), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`) outputs plus `git status --short` and the `aw commit 67gep-jox31` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_ipd_schema.py tests/test_records_only_lane_rederive.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_specs_metadata_duplicate_bullet.py
    ........................................................................ [ 80%]
    .................                                                        [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    89 passed in 5.06s

    $ python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py
    Success: no issues found in 2 source files

    $ aw suite
    NOTE: 10074 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    4536 passed, 1 skipped, 11 warnings in 100.75s (0:01:40)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3950,"counts_by_rule":{},"not_applicable":[]}

    $ aw check plans --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":9,"findings_by_severity":{"error":0,"warning":0,"info":9},"evidence":["inventory","rules"],...,"next":"aw ipd board"}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11945,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 67gep-jox31 -m "Add artifact_meta.scan_metadata_block and migrate runner_shared._region_bullet_keys" -- agent_workflows/artifact_meta.py agent_workflows/runner_shared.py tests/test_ipd_schema.py tests/test_records_only_lane_rederive.py
    aw commit: committed 4 path(s): 2264fa40276b7bcc084c5c41e7eb46055d18b77f

    $ git status --short
    (empty output; clean working tree)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/67gep-jox31.jsonl`). EXECUTION CONTRACT:
1. Open questions: none.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/runner_shared.py`, `tests/test_ipd_schema.py`, `tests/test_records_only_lane_rederive.py`). If execution genuinely requires an additional file, justify it during two-way scope reconciliation at finalization.
3. Honesty rule: perform every `E-*` item and validate every `V-*` item with pasted command output from real test and tool runs before finalization. Never claim a check passed without running it and pasting its output.
4. Commit discipline: commit changes inside an isolated worktree through `aw commit 67gep-jox31 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without explicit human authorization.
5. Lifecycle transition: never run a raw `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence because the runner owns the begin receipt and finalization. Under standalone execution, run `aw ipd begin 67gep-jox31` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 67gep-jox31 --actor <agent/model> --message "<summary>" --apply` on completion.

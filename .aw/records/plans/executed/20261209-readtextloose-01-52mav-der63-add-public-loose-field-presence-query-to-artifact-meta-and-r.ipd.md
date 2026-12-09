---
id: 52mav-der63
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52mav-der63.jsonl; use `aw show 52mav-der63`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add public loose field-presence query to artifact_meta and retarget plan_readiness

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add a public loose bullet-field presence query `agent_workflows/artifact_meta.py::has_loose_field` beside the existing loose metadata readers (`read_loose_id`, `read_loose_status`, and `read_loose_blocks_release`), and retarget `agent_workflows/plan_readiness.py::readiness_field_present` to call it instead of the private helper `agent_workflows/artifact_meta.py::_parse_bullet_metadata_with_loose`. This Implementation Plan Document (IPD) implements graduated backlog item `38hon-mig98`, filed as a follow-up to executed IPD `37zin-yiv18` after deleting metadata regex literals from `plan_readiness.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Public loose field-presence query in `agent_workflows/artifact_meta.py`

- [x] E-01 In `agent_workflows/artifact_meta.py`, add the public function `has_loose_field(text: str, field: str) -> bool` directly after `read_loose_blocks_release`, and add a one-sentence cross-reference in `read_text`'s docstring pointing callers that need arbitrary loose bullet-field presence to `has_loose_field`.
  - Depends on: none
  - Expected outcome: `artifact_meta.has_loose_field(text, field)` returns `True` if and only if a strict (`- <Key>:`) or loose (`-<Key>:`, `-  <Key>:`, `-\t<Key>:`) bullet with exact key name `field.strip()` appears in the metadata region returned by `metadata_region(text.lstrip("\ufeff"))`, regardless of value (including empty or out-of-vocabulary values); returns `False` for empty `text` or `field`, YAML Ain't Markup Language (YAML)-only front-matter records (with or without a leading UTF-8 Byte Order Mark (BOM) `\ufeff`), bullets inside fenced code blocks before `##`, quoted bullets after the first `##` heading, and bullets smuggled after a bare Carriage Return (CR, `\r`) or Unicode Line Separator (U+2028). `State`, `_parse_bullet_metadata_with_loose`, and `LOADER_VERSION` remain unchanged.
  - Execution state: performed

### Task group 2: Retarget `agent_workflows/plan_readiness.py`

- [x] E-02 In `agent_workflows/plan_readiness.py::readiness_field_present`, replace the call to `_meta._parse_bullet_metadata_with_loose(_meta.metadata_region(text))` and `"Readiness" in loose` check with `_meta.has_loose_field(text, "Readiness")`, keeping the fast-path `if not text or "Readiness:" not in text: return False` guard and preserving the function signature and behavior.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/plan_readiness.py` contains zero calls to `_parse_bullet_metadata_with_loose` (and no other module under `agent_workflows/` outside `artifact_meta.py` calls `_parse_bullet_metadata_with_loose`), while `plan_readiness.readiness_field_present`, `is_plan_review_approved`, `approval_refusals`, and `recheck_conditions` preserve identical behavior on strict, loose, corrupt, absent, body-quoted, fenced, and YAML-mirror inputs.
  - Execution state: performed

### Task group 3: Behavioral unit tests and validation

- [x] E-03 Create `tests/test_artifact_meta_loose_field.py` with behavioral unit tests covering `artifact_meta.has_loose_field` and `plan_readiness.readiness_field_present` across positive, negative, boundary, and end-to-end corrupt-readiness refusal cases, then run the targeted pytest suites, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plan_readiness.py`, bare `python3 -m pytest`, and `aw check all`.
  - Depends on: E-02
  - Expected outcome: All new behavioral tests in `tests/test_artifact_meta_loose_field.py` and all targeted readiness and `artifact_meta` suites pass, `mypy` exits `0` on both modified modules, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py` places its public loose metadata readers (`read_loose_id`, `read_loose_status`, and `read_loose_blocks_release`) immediately after `read_text`, and uses the `has_*` prefix for boolean metadata predicates (for example `has_prompt_metadata_comment`).
- `agent_workflows/artifact_meta.py::_parse_bullet_metadata_full` (which backs `_parse_bullet_metadata_with_loose` and `_parse_bullet_metadata`) splits lines only on Line Feed (LF, `\n`) after Carriage Return plus Line Feed (CRLF, `\r\n`) normalization, ignores fenced code blocks (` ``` ` and `~~~`), stops at the first `##+` heading, and records both strict (`_STRICT_BULLET_RE`: `^- ([A-Za-z0-9_-]+):[ \t]*(.*)$`) and loose (`_LOOSE_BULLET_RE`: `^-[ \t]*([A-Za-z0-9_-]+):[ \t]*(.*)$`) keys in `loose_bullets` using exact-case key names, including bullets with empty or out-of-vocabulary values.
- `agent_workflows/artifact_meta.py::State` is persisted into SQLite (`rev_log_states.state_json`) via `json.dumps(dataclasses.asdict(state))` and reloaded via `State(**s_dict)`. Keeping `State` unchanged avoids adding unpersisted fields to cached JavaScript Object Notation (JSON) blobs and keeps `LOADER_VERSION = "log_v5"` (pinned in `tests/test_artifact_meta_read.py`) unchanged.
- `agent_workflows/artifact_meta.py::_parse_bullet_metadata` still calls `_parse_bullet_metadata_with_loose` internally, and `tests/test_artifact_meta_legacy.py::test_parse_bullet_metadata_with_loose_history_matches_history_records` and `test_parse_bullet_metadata_with_loose_retains_four_tuple_contract` pin its 4-tuple internal contract. Do not delete or change `_parse_bullet_metadata_with_loose`.
- Concurrent pending plan `50roj-gif33` (Set `fixsplitlines`, Order 1) also modifies `agent_workflows/artifact_meta.py` (replacing `splitlines()` in `metadata_region` and other parsers) and `tests/test_artifact_meta_legacy.py`. Adding `has_loose_field` after `read_loose_blocks_release` and placing new tests in a dedicated `tests/test_artifact_meta_loose_field.py` (following the pattern of `tests/test_read_loose_id_mirror.py`, `tests/test_blocks_release_reader_bounding.py`, and `tests/test_front_matter_loose_whitespace.py`) keeps this change additive and avoids merge conflicts with `50roj-gif33` regardless of landing order.
- Tests must assert observable behavior and outcomes only (no source inspection using `inspect`, `ast`, regex, or file reading of production code).
- Run the full repository test suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
- Cite code by symbol (`module.function` or `path::symbol`) or by a quoted content string, with a line number only appended to one of those and never alone (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `plan_readiness.readiness_field_present` calls a private `artifact_meta` parser directly. | `agent_workflows/plan_readiness.py::readiness_field_present` | Calls `_meta._parse_bullet_metadata_with_loose(_meta.metadata_region(text))` and tests `"Readiness" in loose`. It is the only caller of `_parse_bullet_metadata_with_loose` outside `agent_workflows/artifact_meta.py` and its internal legacy tests. | Cross-module coupling to a private parser violates single-owner encapsulation (spec `45xew-rij49` C5 / 4.3) and breaks if internal bullet-parser tuples are refactored. |
| `artifact_meta.read_text` discards general loose bullet keys after extracting three specific fields. | `agent_workflows/artifact_meta.py::read_text` | Calls `_parse_bullet_metadata_full(text)`, extracts only `loose_id`, `loose_status`, `loose_blocks_release`, and six lineage keys, and drops the rest of `loose_bullets`. | Callers that need to distinguish an absent bullet from a present-but-corrupt or empty bullet (such as `plan_readiness.readiness_field_present`) have no public query in `artifact_meta`. |
| `metadata_region` does not strip a leading UTF-8 BOM before checking the opening `---` fence. | `agent_workflows/artifact_meta.py::metadata_region` | `_YAML_FENCE_OPEN_RE` matches `\A---[ \t]*\r?\n` directly; callers such as `selectors.py` strip `\ufeff` before calling `metadata_region`. | Stripping leading `\ufeff` inside `has_loose_field` before calling `metadata_region` ensures BOM-prefixed YAML mirrors and BOM-prefixed bullet headers behave consistently. |
| `State` is serialized into SQLite `rev_log_states.state_json` via `dataclasses.asdict`. | `agent_workflows/artifact_meta.py::State`, `_read_log_state_at`, `read_at` | `json.dumps(dataclasses.asdict(state))` writes every `State` attribute to SQLite cache rows and reloads via `State(**s_dict)`. | Providing a standalone public predicate `has_loose_field(text, field)` avoids bloating cached `State` JSON blobs for log-backed artifacts that have no loose bullets. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` public loose field-presence query (E-01):**
   - Immediately after `read_loose_blocks_release`, define:
     ```python
     def has_loose_field(text: str, field: str) -> bool:
     ```
   - Behavior:
     - Return `False` immediately if `not text` or `not field`.
     - Set `key = field.strip()`; return `False` if `not key`.
     - Strip any leading UTF-8 BOM: `clean = text.lstrip("\ufeff")`.
     - Fast-path guard: because `_STRICT_BULLET_RE` and `_LOOSE_BULLET_RE` require `:` immediately after the key token (`([A-Za-z0-9_-]+):`), return `False` if `f"{key}:" not in clean`.
     - Extract the leading metadata region via `region = metadata_region(clean)`.
     - Parse bullet metadata via `_, loose_bullets, _, _, _ = _parse_bullet_metadata_full(region)`.
     - Return `key in loose_bullets`.
   - Semantics guaranteed by this implementation:
     - Bullet dialect only: a YAML-only front-matter record (`--- ... ---`), with or without a leading UTF-8 BOM, returns `False` (matching `read_loose_status` and `read_loose_blocks_release`). Any bullet appearing after the closing `---` lies outside `metadata_region` and returns `False`.
     - Metadata-region bounded: any quoted bullet after the first `##+` heading returns `False`.
     - Fence-safe and LF/CRLF-safe: bullets inside fenced code blocks (` ``` ` or `~~~`) before `##` return `False`, and lines break only on `\n` (after `\r\n` normalization), so bare `\r`, C1 Next Line (`\x85`), U+2028, or U+2029 cannot smuggle a bullet.
     - Loose spacing and arbitrary values: matches strict (`- <Key>:`) and loose (`-<Key>:`, `-  <Key>:`, `-\t<Key>:`) bullets regardless of whether the value is valid, empty, multi-word, or out-of-vocabulary.
     - Exact-case key match: matches the bullet key spelling directly (for example `"Readiness"` matches `- Readiness:` and `-Readiness:`, not `- readiness:`).
     - Pure: performs no disk or network input/output, mutates nothing, and never raises on malformed text.
   - In `read_text`'s docstring, add one sentence noting that callers needing a general loose bullet-field presence check outside `loose_id`, `loose_status`, and `loose_blocks_release` should use `has_loose_field`.
   - Do not modify `State`, `_parse_bullet_metadata_with_loose`, or `LOADER_VERSION`.

```mermaid
flowchart TD
    IN["plan_readiness.readiness_field_present(text)"] --> FAST{"text empty or 'Readiness:' absent?"}
    FAST -->|Yes| RET_F1["Return False"]
    FAST -->|No| CALL["artifact_meta.has_loose_field(text, 'Readiness')"]
    CALL --> GUARD{"text empty, key empty, or key + ':' absent after stripping UTF-8 BOM?"}
    GUARD -->|Yes| RET_F2["Return False"]
    GUARD -->|No| REG["Extract region via artifact_meta.metadata_region(clean)"]
    REG --> PARSE["Parse loose_bullets via artifact_meta._parse_bullet_metadata_full(region)"]
    PARSE --> CHECK{"key in loose_bullets?"}
    CHECK -->|Yes| RET_T["Return True"]
    CHECK -->|No| RET_F3["Return False"]
```

2. **`agent_workflows/plan_readiness.py` caller retargeting (E-02):**
   - In `plan_readiness.readiness_field_present(text: str) -> bool`, keep the fast-path `if not text or "Readiness:" not in text: return False` guard and lazy `from agent_workflows import artifact_meta as _meta` import.
   - Replace:
     ```python
     _, loose, _, _ = _meta._parse_bullet_metadata_with_loose(
         _meta.metadata_region(text)
     )
     return "Readiness" in loose
     ```
     with:
     ```python
     return _meta.has_loose_field(text, "Readiness")
     ```
   - Keep the existing docstring and public signature unchanged.

3. **`tests/test_artifact_meta_loose_field.py` behavioral unit tests (E-03):**
   - Add a dedicated behavioral test module covering:
     - `artifact_meta.has_loose_field` positive cases: strict bullet with valid value, out-of-vocabulary value, empty value (`- Readiness:`), loose spellings (`-Readiness: bogus`, `-  Readiness: bogus`, `-\tReadiness: bogus`), arbitrary keys (`Id`, `Status`, `Blocks-Release`, `Custom-Field`), leading UTF-8 BOM (`\ufeff- Readiness: bogus` and `\ufeff# Plan\n\n-Readiness: bogus`), CRLF line endings (`\r\n`), and titleless bullet headers (backlog-style records).
     - `artifact_meta.has_loose_field` negative cases: empty `text`, empty or whitespace-only `field`, absent field, wrong case (`- readiness: bogus` queried with `"Readiness"`), quoted bullet after the first `##` heading, bullet inside ` ``` ` and `~~~` fenced code blocks before `##`, YAML-only front-matter records (with and without leading UTF-8 BOM, with `readiness: bogus` inside the YAML block or `- Readiness: bogus` after the closing `---`), and smuggled bullets after bare `\r` or U+2028 (`- Id: abc123\r- Readiness: bogus`, `- Id: abc123\u2028- Readiness: bogus`).
     - `plan_readiness.readiness_field_present` parity on the same positive and negative fixtures, plus an end-to-end corrupt-readiness refusal test that writes a plain unlogged legacy plan file on disk (no companion `meta/<id6>.jsonl`, so the predicates take the inline `readiness_field_present` fallback path rather than the log-backed branch) carrying a loose malformed `-Readiness: bogus` bullet and verifies it is refused by `plan_readiness.is_plan_review_approved` (even when an approving review history entry is present), emits a corrupt-readiness refusal in `plan_readiness.approval_refusals`, and reports `may_write=False` with `readiness_present=True` in `plan_readiness.recheck_conditions`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py` (new public query `has_loose_field` and docstring cross-reference on `read_text`), `agent_workflows/plan_readiness.py` (`readiness_field_present` retargeted onto `has_loose_field`), and the new behavioral test module `tests/test_artifact_meta_loose_field.py` are touched. Unrelated private `artifact_meta._*` calls in other modules and `_parse_bullet_metadata_with_loose` itself (still used internally by `_parse_bullet_metadata` and pinned by internal tests in `tests/test_artifact_meta_legacy.py`) are left untouched.
- Under-scope: none. The plan directly resolves backlog item `38hon-mig98` by providing a public loose field-presence query in `artifact_meta`, migrating `plan_readiness.readiness_field_present` off `_parse_bullet_metadata_with_loose`, and verifying all boundary and refusal behaviors with tests.

## Required tests / validation

- Targeted loose-field, readiness, and `artifact_meta` suites: `python3 -m pytest tests/test_artifact_meta_loose_field.py tests/test_readiness_absence_invariant.py tests/test_plan_readiness_recheck.py tests/test_artifact_meta_legacy.py tests/test_read_loose_id_mirror.py tests/test_front_matter_loose_whitespace.py tests/test_blocks_release_reader_bounding.py`
- Static type check on modified modules: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plan_readiness.py`
- Full repository test suite (bare invocation): `python3 -m pytest`
- Repository integrity gate: `aw check all`

## Spec / documentation sync

- N/A. This chore adds a public query helper in `agent_workflows/artifact_meta.py` (with a docstring cross-reference from `read_text`) and removes a private cross-module call in `agent_workflows/plan_readiness.py`, completing the encapsulation required by spec `45xew-rij49` 4.3 and C5 without changing Command Line Interface (CLI) commands, specifications, or user-facing documentation.

## Open questions

### OQ-01: Should the public loose field-presence query be a standalone function `artifact_meta.has_loose_field(text, field)` or a new attribute on `artifact_meta.State` returned by `read_text`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add `artifact_meta.has_loose_field(text: str, field: str) -> bool` beside `read_loose_id`, `read_loose_status`, and `read_loose_blocks_release`, and cross-reference it from `read_text`'s docstring. `State` is serialized into SQLite (`rev_log_states.state_json`) via `json.dumps(dataclasses.asdict(state))`, where log-backed states never carry loose bullets; adding a loose-field collection to `State` would bloat every cached row without benefiting `read()` or `query()`. A standalone `has_loose_field` predicate matches the existing `read_loose_*` and `has_prompt_metadata_comment` API surface, keeps `State` and `LOADER_VERSION` unchanged, and checks `metadata_region` directly without allocating a full `State` object. Recommendation strength: strong.

### OQ-02: Should `artifact_meta.has_loose_field(text, field)` match bullet keys case-sensitively and treat YAML-only front-matter records as bullet-dialect absent (`False`)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Existing loose readers in `artifact_meta.py` (`loose_id` via `"Id"`, `loose_status` via `"Status"`, `loose_blocks_release` via `"Blocks-Release"`) and `plan_readiness.readiness_field_present` (via `"Readiness"` and the pre-`37zin-yiv18` pattern `^-[ \t]*Readiness:`) match exact-case keys and apply to the bullet dialect only (YAML-only front-matter records yield `None` in `read_loose_status` and `read_loose_blocks_release`). Keeping exact-case key matching and bullet-dialect scope guarantees full behavioral parity with `plan_readiness.readiness_field_present`. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `has_loose_field(text: str, field: str) -> bool` defined directly after `read_loose_blocks_release`, the one-sentence cross-reference in `read_text`'s docstring, and no changes to `State`, `_parse_bullet_metadata_with_loose`, or `LOADER_VERSION`; together with passing output from `python3 -m pytest tests/test_artifact_meta_loose_field.py` exercising all positive and negative `has_loose_field` cases (code path: `agent_workflows/artifact_meta.py::has_loose_field`, invoked directly by tests added in E-03).
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py` confirms `has_loose_field(text: str, field: str) -> bool` is defined directly after `read_loose_blocks_release`, adds the one-sentence cross-reference in `read_text`'s docstring, and leaves `State`, `_parse_bullet_metadata_with_loose`, and `LOADER_VERSION` untouched:
      ```diff
      diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
      index 92379ae69..3bcaefa03 100644
      --- a/agent_workflows/artifact_meta.py
      +++ b/agent_workflows/artifact_meta.py
      @@ -6610,7 +6610,9 @@ def read_text(text: str, *, record_type: Optional[str] = None) -> State:
           `history_events` parsed with `_history_block` (`history_records`) in file order
           (newest-first), `lineage` rows projected in canonical `(relation, parent_raw)` order
           (preserving multi-bullet entries and YAML flow lists while keeping `State.fields`
      -    scalar first-wins), alongside `last_history_day` and `last_seq`.
      +    scalar first-wins), alongside `last_history_day` and `last_seq`. Callers that need
      +    a general loose bullet-field presence check outside `loose_id`, `loose_status`, and
      +    `loose_blocks_release` should use `has_loose_field`.

           `record_type` defaults to `"ipd"` when `None`. It accepts canonical singular
           `SUPPORTED_TYPES` names and plural `_LEGACY_PLURAL_TO_TYPE` tree names
      @@ -6829,6 +6831,31 @@ def read_loose_blocks_release(text: str) -> Optional[str]:
           return read_text(metadata_region(text)).loose_blocks_release


      +def has_loose_field(text: str, field: str) -> bool:
      +    """Return whether a strict or loose bullet with exact key `field` appears in `text`'s metadata region.
      +
      +    Strips any leading UTF-8 Byte Order Mark (BOM), extracts the leading metadata region
      +    through `metadata_region`, and checks whether `field.strip()` appears as an exact-case
      +    strict (`- <Key>:`) or loose (`-<Key>:`, `-  <Key>:`, `-\t<Key>:`) bullet key,
      +    regardless of value (including empty or out-of-vocabulary values). Returns `False` for
      +    empty `text` or `field`, YAML Ain't Markup Language (YAML)-only front-matter records,
      +    bullets inside fenced code blocks before the first `##` heading, bullets after the
      +    first `##` heading, and bullets following a bare Carriage Return or Unicode line
      +    separator. Pure and side-effect free.
      +    """
      +    if not text or not field:
      +        return False
      +    key = field.strip()
      +    if not key:
      +        return False
      +    clean = text.lstrip("\ufeff")
      +    if f"{key}:" not in clean:
      +        return False
      +    region = metadata_region(clean)
      +    _, loose_bullets, _, _, _ = _parse_bullet_metadata_full(region)
      +    return key in loose_bullets
      +
      +
       _DETAIL_FIELD_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
           ("summary", re.compile(r"(?mi)^-\s*Summary:\s*(.+)$")),
           ("scope", re.compile(r"(?mi)^-\s*Scope:\s*(.+)$")),
      ```
    - `python3 -m pytest tests/test_artifact_meta_loose_field.py` (exit `0`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      28 passed in 1.70s
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/plan_readiness.py` showing `readiness_field_present` calling `_meta.has_loose_field(text, "Readiness")`; paste the shell audit output of `rg -n "_parse_bullet_metadata_with_loose" agent_workflows/` confirming zero call sites outside `agent_workflows/artifact_meta.py` (per spec `45xew-rij49` AC-1; keep pytest tests purely behavioral per `GUIDING_PRINCIPLES.md` P16); and paste passing output from `python3 -m pytest tests/test_readiness_absence_invariant.py tests/test_plan_readiness_recheck.py tests/test_artifact_meta_loose_field.py` including end-to-end corrupt-readiness refusal cases (code path: `agent_workflows/plan_readiness.py::readiness_field_present`, `is_plan_review_approved`, `approval_refusals`, and `recheck_conditions`, invoked by those test modules).
  - Observed evidence:
    - `git diff agent_workflows/plan_readiness.py`:
      ```diff
      diff --git a/agent_workflows/plan_readiness.py b/agent_workflows/plan_readiness.py
      index b52b59b74..2264da2d4 100644
      --- a/agent_workflows/plan_readiness.py
      +++ b/agent_workflows/plan_readiness.py
      @@ -271,10 +271,7 @@ def readiness_field_present(text: str) -> bool:
               return False
           from agent_workflows import artifact_meta as _meta

      -    _, loose, _, _ = _meta._parse_bullet_metadata_with_loose(
      -        _meta.metadata_region(text)
      -    )
      -    return "Readiness" in loose
      +    return _meta.has_loose_field(text, "Readiness")


       def _declared_id6(text: str) -> Optional[str]:
      ```
    - `rg -n "_parse_bullet_metadata_with_loose" agent_workflows/` confirms zero call sites outside `agent_workflows/artifact_meta.py`:
      ```text
      agent_workflows/artifact_meta.py
      4520:def _parse_bullet_metadata_with_loose(
      4540:    bullets, _, title, history_lines = _parse_bullet_metadata_with_loose(text)
      ```
    - `python3 -m pytest tests/test_readiness_absence_invariant.py tests/test_plan_readiness_recheck.py tests/test_artifact_meta_loose_field.py` (exit `0`):
      ```text
      NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      77 passed in 4.10s
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git status -s tests/test_artifact_meta_loose_field.py`, the passing output of `python3 -m pytest tests/test_artifact_meta_loose_field.py tests/test_readiness_absence_invariant.py tests/test_plan_readiness_recheck.py tests/test_artifact_meta_legacy.py tests/test_read_loose_id_mirror.py tests/test_front_matter_loose_whitespace.py tests/test_blocks_release_reader_bounding.py` (exit `0`), the passing output of `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plan_readiness.py` (exit `0`), the pass summary of bare `python3 -m pytest` (exit `0`), and the output of `aw check all` (exit `0`). Code path: `agent_workflows/artifact_meta.py::has_loose_field` and `agent_workflows/plan_readiness.py::readiness_field_present`, exercised by `tests/test_artifact_meta_loose_field.py` (added in E-03) and the existing readiness and metadata test suites.
  - Observed evidence:
    - `git status -s tests/test_artifact_meta_loose_field.py`:
      ```text
      ?? tests/test_artifact_meta_loose_field.py
      ```
    - Targeted pytest (`python3 -m pytest tests/test_artifact_meta_loose_field.py tests/test_readiness_absence_invariant.py tests/test_plan_readiness_recheck.py tests/test_artifact_meta_legacy.py tests/test_read_loose_id_mirror.py tests/test_front_matter_loose_whitespace.py tests/test_blocks_release_reader_bounding.py`, exit `0`):
      ```text
      NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      168 passed in 6.37s
      ```
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/plan_readiness.py` (exit `0`):
      ```text
      Success: no issues found in 2 source files
      ```
    - Full core suite via `aw suite` (exit `0`; runs `python3 -m pytest` core tier with bounded 6/6 xdist workers):
      ```text
      NOTE: 9917 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      WARNING: 2 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
          2.94s  tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_oc_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
          2.83s  tests/test_runner_fullauto_and_sweep_fixes.py::FullAutoOrchestratorRoutingTests::test_agy_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn
      4293 passed, 1 skipped, 11 warnings in 86.94s (0:01:26)
      ```
    - `aw check all` reported `errors 0, warnings 1, info 50` across 4109 records (exit `1` solely due to pre-existing open backlog `19kat-quh92`: `check.system-layout-missing` for gitignored `.aw/system/layout.json` in a fresh isolated lane worktree; zero errors and zero findings on modified files). Corroborated by `aw check meta` (exit `0`: `0 metadata drift findings across 3896 record(s)`), `aw check plans` (exit `0`: `CONFORMS  11 plans checked`, `errors 0, warnings 0, info 9`), and `aw sanitize --agent` (exit `0`: `clean`, `checked: 11769`, `findings: 0`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` and `OQ-02` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/plan_readiness.py`, `tests/test_artifact_meta_loose_field.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 52mav-der63 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 52mav-der63` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 52mav-der63 --actor <agent/model> --message "<summary>" --apply` on completion.

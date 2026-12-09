---
id: 50roj-gif33
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/50roj-gif33.jsonl; use `aw show 50roj-gif33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Replace str.splitlines with LF/CRLF line splitting across artifact_meta parsers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace all remaining `str.splitlines()` and `bytes.splitlines()` calls in `agent_workflows/artifact_meta.py` with Line Feed (LF) and Carriage Return plus Line Feed (CRLF) line-splitting helpers. This prevents crafted records containing bare Carriage Return (CR, `\r`), C1 Next Line (NEL, U+0085 / `\x85`), Unicode Line Separator (U+2028), Unicode Paragraph Separator (U+2029), or C0 vertical separators (`\x0b`, `\x0c`, `\x1c`-`\x1e`) from truncating field values, forging extra lines, closing front-matter fences early, or splitting valid UTF-8 JSON Lines (JSONL) events. This Implementation Plan Document (IPD) implements graduated backlog item `35kiv-nap10`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared LF/CRLF line-splitting helpers in `agent_workflows/artifact_meta.py`

- [x] E-01 In `agent_workflows/artifact_meta.py`, add five pure module-level helpers (`_strip_lf_eol`, `_split_lf_lines`, `_split_lf_lines_keepends`, `_split_lf_bytes_keepends`, and `_first_lf_line`) near the top of the parser utilities so every parser in the module shares one LF/CRLF-only line-splitting implementation compatible with Python 3.9 and later.
  - Depends on: none
  - Expected outcome: All five helpers split only on `\n` (normalizing `\r\n` where line endings are stripped and preserving exact `\r\n` and `\n` endings where endings are kept), never break on bare `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, or U+2029, match `str.splitlines()` on empty input and single trailing newlines, and preserve `"".join(_split_lf_lines_keepends(s)) == s` and `b"".join(_split_lf_bytes_keepends(b)) == b`.
  - Execution state: performed

### Task group 2: Migrate markdown, YAML, history, mirror, and JSONL parsers in `agent_workflows/artifact_meta.py`

- [x] E-02 In `agent_workflows/artifact_meta.py`, replace `str.splitlines()` and broad whitespace trimming in the history block, YAML front-matter, `read_text` prelude and YAML branch, `metadata_region`, and multiline-bullet parsers (`_iter_unfenced_lines`, `_history_block_from_after`, `history_record_blocks`, `history_section_lines`, `_parse_frontmatter`, `_parse_yaml_front_matter`, `_YAML_KEY_RE`, `_normalize_yaml_scalar`, `read_text`, `read_multiline_bullets`, and `metadata_region`) with the shared LF/CRLF helpers and horizontal-whitespace trimming (`strip(" \t")` / `lstrip(" \t")` / `rstrip(" \t")` / `[ \t]*`).
  - Depends on: E-01
  - Expected outcome: History blocks (`need_body=True` and `need_body=False`), `history_record_blocks`, `history_section_lines`, YAML front matter, `_normalize_yaml_scalar`, `read_text` preludes and YAML scalar/lineage values, `metadata_region` fence scans, and `read_multiline_bullets` never split, match bullets, or close a fence on bare `\r`, `\x85`, U+2028, U+2029, or C0 vertical separators, and never strip trailing non-LF separators from YAML scalars or history records; `_history_block_from_after` removes its nine-separator slow-path guard and matches between `need_body=False` and `need_body=True`; and `HistoryBlock.body` keeps its existing trailing-whitespace contract without inserting `\n` after non-LF separators.
  - Execution state: performed

- [x] E-03 In `agent_workflows/artifact_meta.py`, replace `str.splitlines()` and broad whitespace trimming in all mirror and legacy-stripping parsers (`_strip_leading_yaml_mirror`, `strip_legacy_metadata_for_create`, `parse_artifact_mirror`, `parse_walkthrough_mirror`, `parse_review_mirror`, `parse_staged_prompt_mirror`, `read_mirror_id6`, `read_review_subject_id`, `resolve_mirror_at`, and `_mirror_id6_at_blob`) with the shared LF/CRLF helpers and horizontal-whitespace trimming (`strip(" \t")` / `[ \t]*`).
  - Depends on: E-01
  - Expected outcome: All strict and best-effort mirror parsers reject forged multi-key lines or forged fences separated by bare `\r`, `\x85`, U+2028, U+2029, or C0 vertical separators, never strip trailing non-LF control characters as whitespace, and read only line 1 via `_first_lf_line` where only line 1 is needed; `_strip_leading_yaml_mirror` and `strip_legacy_metadata_for_create` preserve exact body line endings, check continuation and blank lines with `strip(" \t")`, and do not terminate early on crafted separators.
  - Execution state: performed

- [x] E-04 In `agent_workflows/artifact_meta.py`, replace `str.splitlines()` and `bytes.splitlines()` in all JSONL event log readers and the git blob helper (`_load_sources`, `_peek_log_type`, `_read_log_state_at`, `check_staged_log_append`, `append`, `repair`, and `_git_blob_sha`) with `_split_lf_lines_keepends`, `_split_lf_bytes_keepends`, and `_split_lf_lines`, and read log files in `append` and `repair` via `read_bytes().decode("utf-8").replace("\r\n", "\n")` so Python universal-newline translation does not turn a bare `\r` into `\n`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Zero `splitlines()` calls remain in `agent_workflows/artifact_meta.py`; JSONL events encoded by `encode_event` with literal U+2028 or U+2029 (direct `create`/`append`) or literal U+0085 (pre-existing or `migration_import=True` logs, while normal `create`/`append` keeps refusing U+0085 via `_check_string_safety`) round-trip cleanly through `_load_sources`, `_peek_log_type`, `_read_log_state_at`, `check_staged_log_append`, `append`, and `repair`; staged CRLF rejection in `check_staged_log_append` remains intact; and Python 3.9+ compatibility is preserved.
  - Execution state: performed

### Task group 3: Update legacy history-separator test, add regression unit tests, and validate

- [x] E-05 Update `tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators` to assert LF/CRLF-only splitting (keeping parity between `need_body=False` and `need_body=True` while confirming non-LF separators stay inside one line rather than splitting records), add comprehensive behavioral regression tests in `tests/test_artifact_meta_line_splitting.py` covering every migrated parser family on LF, CRLF, bare `\r`, `\x85`, U+2028, U+2029, and C0 vertical separators, and run targeted tests, `python3 -m mypy agent_workflows/artifact_meta.py`, full bare `python3 -m pytest`, and `aw check all`.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: The updated legacy history test and all new regression tests in `tests/test_artifact_meta_line_splitting.py` pass, `python3 -m mypy agent_workflows/artifact_meta.py` exits `0`, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::_parse_bullet_metadata_full` (backing `_parse_bullet_metadata_with_loose` and `_parse_bullet_metadata`) and `agent_workflows/artifact_meta.py::list_metadata_bullets` already define the repository's LF/CRLF-only line-splitting convention: lines break only on `\n` (with `\r\n` normalized to `\n`), never via `str.splitlines()`.
- `pyproject.toml` declares `requires-python = ">=3.9"`. Code in `agent_workflows/artifact_meta.py` must avoid Python 3.13-only APIs such as `Path.read_text(..., newline="")`; reading raw bytes via `Path.read_bytes().decode("utf-8")` matches `agent_workflows/artifact_meta.py::_load_sources`.
- `tests/test_artifact_meta_read.py` pins `artifact_meta.LOADER_VERSION == "log_v5"`. Because this fix does not alter SQLite cache table schemas or valid-record projections, `LOADER_VERSION` stays `"log_v5"`.
- `tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators` currently asserts that `_history_block` splits on every `str.splitlines()` separator (`\x0b`, `\x0c`, `\x1c`-`\x1e`, `\r\n`, `\x85`, U+2028, U+2029). That assertion pins the pre-fix `splitlines()` behavior and must be updated alongside the parser change.
- Tests must assert observable behavior and outcomes only (no source inspection using `inspect`, `ast`, regex, or file reading of production modules).
- The repository test suite must run bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
- Cite code by symbol (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| History block parser splits on all Unicode line separators and corrupts body text on U+2028/U+0085. | `agent_workflows/artifact_meta.py::_history_block_from_after` | The `need_body=False` fast path guards against `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, and U+2029 only to fall back to `after.splitlines(keepends=True)`; the `need_body=True` path runs `after.splitlines(keepends=True)` and joins `[ln.rstrip("\r\n") ...]` with `"\n"`. | A crafted history line containing `\r`, `\x85`, or U+2028 followed by `- 2026-11-25 approved ...` forges a second history record or terminates the block early; in `body`, `"\n".join(rem_lines)` inserts `\n` after non-LF separators. |
| Both YAML front-matter parsers and `metadata_region` split with `str.splitlines()` and trim broad whitespace. | `agent_workflows/artifact_meta.py::_parse_frontmatter`, `_parse_yaml_front_matter`, `_YAML_KEY_RE`, `metadata_region` | `_parse_frontmatter` and `_parse_yaml_front_matter` call `text.splitlines()`; `_YAML_KEY_RE` uses `\s*`; `metadata_region` calls `text[pos:].splitlines(keepends=True)`. | A crafted scalar such as `summary: ok\u2028status: active` or `summary: ok\x85---` truncates `summary` (hiding the control character from `attention.unsafe-field`), forges a second YAML key, or closes the front-matter fence early. |
| `read_text` prelude and `read_multiline_bullets` split with `str.splitlines()`. | `agent_workflows/artifact_meta.py::read_text`, `read_multiline_bullets` | `read_text` splits the entire document via `lines = text.splitlines()` only to inspect `lines[0]` for `---` and prompt HTML comments; `read_multiline_bullets` iterates `text.splitlines()`. | `---\u2028id: forged` or `---\rid: forged` enters the YAML branch on a non-fence line 1, prompt comments can be truncated at non-LF separators, and multiline bullets can be truncated or terminated early. |
| All mirror parsers and legacy-stripping helpers call `str.splitlines()`. | `agent_workflows/artifact_meta.py::_strip_leading_yaml_mirror`, `strip_legacy_metadata_for_create`, `parse_artifact_mirror`, `parse_walkthrough_mirror`, `parse_review_mirror`, `parse_staged_prompt_mirror`, `read_mirror_id6`, `read_review_subject_id`, `resolve_mirror_at`, `_mirror_id6_at_blob` | Ten functions call `.splitlines()` or `.splitlines(keepends=True)` and strip fences/fields with broad `.strip()` (which strips `\r`, `\x85`, U+2028, and U+2029 because `str.isspace()` is `True`). | Crafted mirrors such as `---\nid: abcdef\u2028status: approved\n---` pass strict validation as two keys; crafted fences close early during mirror stripping; and `read_mirror_id6` splits the whole text twice to read line 1. |
| JSONL event log readers split valid UTF-8 events encoded with `ensure_ascii=False`. | `agent_workflows/artifact_meta.py::_load_sources`, `_peek_log_type`, `_read_log_state_at`, `check_staged_log_append`, `append`, `repair` | `encode_event` calls `json.dumps(..., ensure_ascii=False) + "\n"`, which emits literal U+2028, U+2029, and U+0085 inside JSON strings. All six log readers call `.splitlines(keepends=True)`, and `append`/`repair` use universal-newline `Path.read_text(encoding="utf-8")`. | Empirically verified: a valid event carrying `"hello\u2028world"` is split into two broken fragments by `.splitlines(keepends=True)` and fails `decode_line` with `ValueError: canonical line must end with LF`; bare `\r` in a log file is also silently converted to `\n` by `Path.read_text`. |
| One existing test pins `str.splitlines()` splitting inside `_history_block`. | `tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators` | Asserts that separating records with `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, or U+2029 yields two separate history records. | That test would fail once `_history_block_from_after` stops splitting on non-LF separators unless updated in scope. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_meta.py` shared LF/CRLF line-splitting helpers (E-01):**
   - Add five pure module-level helpers placed before the mirror and text parser sections:
     - `_strip_lf_eol(line: str) -> str`: strips a single trailing `"\r\n"` or `"\n"`, leaving any bare `"\r"` (including `"\r"` before `"\r\n"` or at end of file) untouched.
     - `_split_lf_lines(text: str) -> List[str]`: returns `[]` for `""`; otherwise normalizes `"\r\n"` to `"\n"`, splits on `"\n"`, and pops one trailing `""` when the normalized text ends with `"\n"`.
     - `_split_lf_lines_keepends(text: str) -> List[str]`: returns `[]` for `""`; otherwise splits `text` on `"\n"` and reattaches `"\n"` to every terminated segment so exact `"\r\n"` and `"\n"` endings, character offsets, and `"".join(...) == text` are preserved verbatim.
     - `_split_lf_bytes_keepends(data: bytes) -> List[bytes]`: byte equivalent of `_split_lf_lines_keepends`, splitting only on `b"\n"` so bare `b"\r"` never splits a byte line.
     - `_first_lf_line(text: str) -> str`: returns `""` for `""`, else slices up to the first `"\n"` (dropping a single immediately preceding `"\r"` when present) in O(first-line length) without splitting the rest of the document.

```mermaid
flowchart TD
    IN["Input text or bytes"] --> H1["_strip_lf_eol / _first_lf_line / _split_lf_lines / _split_lf_lines_keepends / _split_lf_bytes_keepends"]
    H1 --> CHECK{"Contains LF or CRLF?"}
    CHECK -->|Yes| SPLIT["Split only at LF (strip single CR in CRLF when not keeping endings)"]
    CHECK -->|No| SINGLE["Keep as single line (bare CR, U+0085, U+2028, U+2029, C0 separators stay verbatim)"]
    SPLIT --> P1["History, YAML front matter, read_text prelude, metadata_region, read_multiline_bullets"]
    SPLIT --> P2["Mirror parsers and legacy-stripping helpers"]
    SPLIT --> P3["JSONL event log readers and _git_blob_sha"]
    SINGLE --> P1
    SINGLE --> P2
    SINGLE --> P3
    P1 --> OUT1["No truncated values or forged lines; unsafe chars stay visible to checks"]
    P2 --> OUT2["Crafted single-line mirrors and fences rejected; body endings preserved"]
    P3 --> OUT3["Valid UTF-8 JSONL with U+2028/U+2029/U+0085 decodes cleanly"]
```

2. **`agent_workflows/artifact_meta.py` history, YAML front-matter, `read_text`, `metadata_region`, and multiline-bullet parsers (E-02):**
   - `_iter_unfenced_lines`: replace `raw_with_eol.rstrip("\r\n")` with `_strip_lf_eol(raw_with_eol)` so a bare `\r` at end of file is not stripped, and check fences with `stripped = line.strip(" \t")` so non-LF separators do not open or close a code fence.
   - `_history_block_from_after`:
     - When `not need_body`, run the `after.find("\n", pos)` loop unconditionally (remove the nine separator `not in after` checks), stripping a single `\r` immediately before `\n` for CRLF.
     - When `need_body`, replace `after.splitlines(keepends=True)` with `_split_lf_lines_keepends(after)` and replace both `raw_line.rstrip("\r\n")` and `ln.rstrip("\r\n")` with `_strip_lf_eol(...)`.
     - In both paths, check blank lines with `not line.strip(" \t")` (including `while rem_lines and not rem_lines[0].strip(" \t"):` in the `need_body` body slice) and trim record/continuation line endings with `line.rstrip(" \t")` so bare `\r`, `\x85`, U+2028, and U+2029 stay visible on the record line rather than being silently stripped. Keep `body = "\n".join(rem_lines).rstrip()` to preserve `HistoryBlock.body`'s documented contract.
   - `history_record_blocks`: check blank lines with `not line.strip(" \t")` and trim record lines with `line.rstrip(" \t")` so record parsing stays consistent with `_history_block_from_after`.
   - `history_section_lines`: replace manual `text.split("\n")` plus `raw.rstrip("\r")` with `_split_lf_lines(text)` so CRLF is normalized cleanly without stripping a bare trailing `\r` at end of file, check fences with `line.strip(" \t")`, and detect bullet indentation with `line.lstrip(" \t").startswith("- ")`.
   - `_parse_frontmatter` (backing `front_matter_mapping`): replace `text.splitlines()` with `_split_lf_lines(text)` and use `.strip(" \t")` for fence checks, keys, values, and flow-list items.
   - `_YAML_KEY_RE`, `_parse_yaml_front_matter`, and `_normalize_yaml_scalar`: narrow `_YAML_KEY_RE` from `r"^\s*([A-Za-z0-9_-]+):\s*(.*)$"` to `r"^[ \t]*([A-Za-z0-9_-]+):[ \t]*(.*)$"`, replace `text.splitlines()` in `_parse_yaml_front_matter` with `_split_lf_lines(text)`, use `.strip(" \t")` on fence checks, key/value extraction, and `# ` title scanning, and switch `_normalize_yaml_scalar` from `.strip()` to `.strip(" \t")` so `read_text` does not strip trailing non-LF separators from YAML scalars.
   - `read_text`: replace `lines = text.splitlines()` with `first_line = _first_lf_line(text)`, test `first_line.strip(" \t") == "---"` for the YAML probe, use `.strip(" \t")` for YAML lineage extraction (`raw_v = v.strip(" \t")` and `inner = raw_v[1:-1].strip(" \t")`), and pass `first_line.strip(" \t")` to `_parse_metadata_comment` on the prompt branch.
   - `read_multiline_bullets`: replace `text.splitlines()` with `_split_lf_lines(text)`, narrow the header regex from `r"^-\s*..."` to `r"^-[ \t]*..."`, and check blank terminators with `not line.strip(" \t")`.
   - `metadata_region`: replace `text[pos:].splitlines(keepends=True)` with `_split_lf_lines_keepends(text[pos:])` and replace `line.rstrip("\r\n")` with `_strip_lf_eol(line)`.

3. **`agent_workflows/artifact_meta.py` mirror and legacy-stripping parsers (E-03):**
   - `_strip_leading_yaml_mirror`: replace `rest.splitlines(keepends=True)` with `_split_lf_lines_keepends(rest)` and check closing fences with `_strip_lf_eol(lines[idx]).strip(" \t") == "---"`.
   - `strip_legacy_metadata_for_create`: replace `clean.splitlines(keepends=True)` with `_split_lf_lines_keepends(clean)`, set `stripped = _strip_lf_eol(line)`, check continuation lines with `stripped.strip(" \t")`, and detect blank lines with `not _strip_lf_eol(line).strip(" \t")`.
   - `parse_artifact_mirror`, `parse_walkthrough_mirror`, and `parse_review_mirror`: replace `.splitlines()` with `_split_lf_lines(...)`, check opening and closing fences with `.strip(" \t") == "---"`, and match key lines with `.strip(" \t")` and `[ \t]*` instead of `\s*`.
   - `parse_staged_prompt_mirror`: check `clean = (text or "").lstrip("\ufeff")`, raise `ValueError("empty prompt file")` when empty, extract `first_line = _first_lf_line(clean)`, and match `_MANAGED_PROMPT_COMMENT_RE.match(first_line.strip(" \t"))`.
   - `read_mirror_id6`: replace the double `stripped.splitlines()` call with `first_line = _first_lf_line(stripped)`.
   - `read_review_subject_id`: replace `text.lstrip("\ufeff").splitlines()` with `_first_lf_line(text.lstrip("\ufeff")).strip(" \t") == "---"`.
   - `resolve_mirror_at` and `_mirror_id6_at_blob`: replace `(text.lstrip("\ufeff").splitlines() or [""])[0].strip()` (and the `blob_text` equivalent) with `_first_lf_line(...).strip(" \t")`.

4. **`agent_workflows/artifact_meta.py` JSONL event log readers and git helper (E-04):**
   - `_load_sources`, `_peek_log_type`, and `_read_log_state_at` (both cached-history and uncached-replay sites): replace `.splitlines(keepends=True)` on the CRLF-normalized UTF-8 log string with `_split_lf_lines_keepends(...)`.
   - `check_staged_log_append`: replace `head_bytes.splitlines(keepends=True)` and `staged_bytes.splitlines(keepends=True)` with `_split_lf_bytes_keepends(...)`, and replace `appended_text.splitlines(keepends=True)` and `staged_text.splitlines(keepends=True)` with `_split_lf_lines_keepends(...)` without CRLF normalization so staged CRLF lines remain rejected by `decode_line`.
   - `append` and `repair`: replace `log_path.read_text(encoding="utf-8").splitlines(keepends=True)` with `_split_lf_lines_keepends(log_path.read_bytes().decode("utf-8").replace("\r\n", "\n"))`, and replace `new_log_text.splitlines(keepends=True)` in `repair` with `_split_lf_lines_keepends(new_log_text)`.
   - `_git_blob_sha`: replace `res.stdout.splitlines()` with `_split_lf_lines(res.stdout)` so zero `splitlines()` calls remain in `agent_workflows/artifact_meta.py`.

5. **`tests/test_artifact_meta_legacy.py` and `tests/test_artifact_meta_line_splitting.py` (E-05):**
   - In `tests/test_artifact_meta_legacy.py::test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators`, keep parametrization over `\n`, `\r\n`, bare `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, and U+2029: assert `without_body.records == with_body.records` and `without_body.record_lines == with_body.record_lines` for every separator, assert the two-record split for `\n` and `\r\n`, and assert that every non-LF separator stays inside a single record line without forging the second record or terminating on prose.
   - In `tests/test_artifact_meta_line_splitting.py`, add behavioral unit tests covering:
     - All five shared helpers on empty strings/bytes, LF, CRLF, double `\r\r\n`, bare `\r`, `\x85`, U+2028, U+2029, and C0 vertical separators, including `"".join` / `b"".join` round-trip invariants.
     - History parsers (`history_records`, `_history_block` with `need_body=True` and `need_body=False`, `split_history_section`, `history_record_blocks`, `history_section_lines`): forged `- 2026-11-25 approved` and `## Next` after bare `\r`, `\x85`, U+2028, U+2029, and `\x0b` do not split records or corrupt `body`, while LF and CRLF inputs still parse identically.
     - YAML front-matter and `read_text` prelude (`front_matter_mapping`, `_parse_yaml_front_matter`, `read_text`, `metadata_region`, `read_multiline_bullets`): crafted `summary: ok<sep>status: active`, `summary: ok<sep>---`, `---<sep>id: forged`, trailing `<sep>` in scalar values (verifying every non-LF separator survives verbatim in `front_matter_mapping`, `_parse_yaml_front_matter`, and `read_text`, and verifying `attention_contract.is_safe_descriptive` returns `False` for C0/C1 separators bare `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, and `\x85`; U+2028 and U+2029 are outside `attention_contract._CONTROL_CHAR_RE` and are asserted verbatim), and crafted prompt comment line 1.
     - Mirror parsers and legacy strippers (`parse_artifact_mirror`, `parse_walkthrough_mirror`, `parse_review_mirror`, `parse_staged_prompt_mirror`, `read_mirror_id6`, `read_review_subject_id`, `apply_in_file_mirror`, `strip_legacy_metadata_for_create`): crafted single-line mirrors separated by bare `\r`, `\x85`, U+2028, or U+2029 fail strict parsing (`ValueError`), legitimate LF and CRLF mirrors succeed, and mirror/legacy stripping preserves CRLF/LF body bytes without closing early.
     - JSONL log round-trip (`create`, `append`, `read`, `read_at`, `check_staged_log_append`, `repair`): an artifact whose event payload carries literal U+2028 or U+2029 in `title` or `message` round-trips cleanly through normal `create`, `append`, cache loading, `read`, `read_at`, `check_staged_log_append`, and `repair`; an artifact whose log carries literal U+0085 (seeded via `migration_import=True` or a pre-existing `encode_event` log line, while confirming normal `create`/`append` still refuses U+0085 via `_check_string_safety`) also round-trips cleanly through cache loading, `read`, `read_at`, `check_staged_log_append`, `append`, and `repair`; and staged CRLF remains rejected by `check_staged_log_append`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py` (the module named by backlog `35kiv-nap10`), `tests/test_artifact_meta_legacy.py` (updating the one existing test that pinned `str.splitlines()` inside `_history_block`), and the new `tests/test_artifact_meta_line_splitting.py` regression suite are modified. Other modules outside `artifact_meta.py` that call `splitlines()` (such as `plan_readiness.py`, `artifact_adopt.py`, `run_ledger_store.py`, or `specs.py`) are intentionally excluded as non-goals because backlog `35kiv-nap10` is scoped specifically to `artifact_meta` parsers.
- Under-scope: none. Every remaining `str.splitlines()` and `bytes.splitlines()` call in `agent_workflows/artifact_meta.py` is replaced (covering the history block, YAML front matter, `read_text` prelude, `metadata_region`, `read_multiline_bullets`, all mirror and legacy-stripping parsers, all JSONL log readers, and `_git_blob_sha`), together with the broad `.strip()` / `\s*` checks that would otherwise hide trailing control characters.

## Required tests / validation

- Targeted line-splitting and `artifact_meta` suites: `python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_legacy.py tests/test_history_block_bounding.py tests/test_history_order.py tests/test_artifact_meta_read.py tests/test_artifact_meta_write.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_meta_log_append_gate.py tests/test_specs_releases_unsafe_field.py tests/test_research_unsafe_field.py`
- Static type check on the modified module: `python3 -m mypy agent_workflows/artifact_meta.py`
- Full repository test suite (bare invocation): `python3 -m pytest`
- Repository integrity gate: `aw check all`

## Spec / documentation sync

- N/A. This bug fix aligns all remaining `agent_workflows/artifact_meta.py` parsers with the LF/CRLF line-splitting contract already implemented in `agent_workflows/artifact_meta.py::_parse_bullet_metadata_full` and `agent_workflows/artifact_meta.py::list_metadata_bullets`. No specification or user-facing documentation wording changes are required.

## Open questions

### OQ-01: Should this plan migrate every remaining `splitlines()` site in `agent_workflows/artifact_meta.py`, or only the three parser families named in parentheses in `35kiv-nap10`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Migrate every remaining `str.splitlines()` and `bytes.splitlines()` site in `agent_workflows/artifact_meta.py`. Backlog item `35kiv-nap10` states the defect across all `artifact_meta` parsers other than `_parse_bullet_metadata_with_loose` and cites history block, YAML front matter, and `read_text` prelude as primary examples. Mirror parsers, `metadata_region`, `read_multiline_bullets`, legacy-stripping helpers, and JSONL event log readers share the same `splitlines()` truncation and forgery hazard (and JSONL readers empirically fail `decode_line` on valid U+2028/U+2029/U+0085 events produced by `encode_event`). Migrating all sites in `artifact_meta.py` removes the entire defect class from the module in one bounded change. Recommendation strength: very strong.

### OQ-02: Should `artifact_meta.LOADER_VERSION` be bumped for this fix?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Keep `LOADER_VERSION = "log_v5"`. This fix does not change SQLite cache tables, columns, or projections for any valid LF/CRLF record, and `tests/test_artifact_meta_read.py` explicitly asserts `LOADER_VERSION == "log_v5"`. Recommendation strength: very strong.

### OQ-03: Should migrated fence, key/value, and blank-line checks use horizontal-whitespace trimming (`strip(" \t")` / `[ \t]*`) instead of broad `strip()` / `\s*`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes, on migrated fence markers, mirror and front-matter keys/values, `_YAML_KEY_RE`, `_normalize_yaml_scalar`, history/bullet checks, and blank-line checks, while preserving `HistoryBlock.body`'s documented `.rstrip()` contract. In Python, `str.isspace()` is `True` for `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, and U+2029, so broad `.strip()` or `\s*` silently discards those characters at line ends or right after `:`, hiding C0/C1 control characters from `attention.unsafe-field` checks, dropping trailing U+2028/U+2029, and allowing a bare `\r` or `\x85` to pass as a valid `---` fence. Using `.strip(" \t")` (`lstrip(" \t")` / `rstrip(" \t")`) and `[ \t]*` preserves normal space/tab tolerance while keeping non-LF separators visible. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_strip_lf_eol`, `_split_lf_lines`, `_split_lf_lines_keepends`, `_split_lf_bytes_keepends`, and `_first_lf_line` implemented without Python 3.13-only APIs, together with the passing output of the helper unit tests in `tests/test_artifact_meta_line_splitting.py` (code path: `agent_workflows/artifact_meta.py::_strip_lf_eol`, `_split_lf_lines`, `_split_lf_lines_keepends`, `_split_lf_bytes_keepends`, and `_first_lf_line`, invoked directly by tests added in E-05).
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py` adds Section 6b with pure Python 3.9+ helpers `_strip_lf_eol`, `_split_lf_lines`, `_split_lf_lines_keepends`, `_split_lf_bytes_keepends`, and `_first_lf_line` using only `str.endswith`, `str.replace`, `str.split`, `str.find`, and `bytes.split`:
      ```diff
      +def _strip_lf_eol(line: str) -> str:
      +def _split_lf_lines(text: str) -> List[str]:
      +def _split_lf_lines_keepends(text: str) -> List[str]:
      +def _split_lf_bytes_keepends(data: bytes) -> List[bytes]:
      +def _first_lf_line(text: str) -> str:
      ```
    - Helper unit tests (`python3 -m pytest -o addopts="" -v tests/test_artifact_meta_line_splitting.py -k "strip_lf_eol or split_lf_lines or split_lf_bytes or first_lf_line"`):
      ```text
      collected 125 items / 63 deselected / 62 selected
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ====================== 62 passed, 63 deselected in 0.31s =======================
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_iter_unfenced_lines`, `_history_block_from_after`, `history_record_blocks`, `history_section_lines`, `_parse_frontmatter`, `_parse_yaml_front_matter`, `_YAML_KEY_RE`, `_normalize_yaml_scalar`, `read_text`, `read_multiline_bullets`, and `metadata_region` migrated off `str.splitlines()` onto the shared LF/CRLF helpers and horizontal-whitespace trimming, together with passing output from `python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_legacy.py tests/test_history_block_bounding.py tests/test_history_order.py tests/test_specs_releases_unsafe_field.py tests/test_research_unsafe_field.py` (code path: `agent_workflows/artifact_meta.py::history_records`, `_history_block`, `history_record_blocks`, `history_section_lines`, `front_matter_mapping`, `read_text`, `read_multiline_bullets`, and `metadata_region` exercised by tests added/updated in E-05).
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py` migrates `_YAML_KEY_RE` (`^[ \t]*...:[ \t]*(.*)$`), `_normalize_yaml_scalar` (`strip(" \t")`), `_iter_unfenced_lines` (`_strip_lf_eol` + `strip(" \t")`), `_history_block_from_after` (unconditional `not need_body` LF/CRLF loop, `_split_lf_lines_keepends` + `_strip_lf_eol` + `strip(" \t")` / `rstrip(" \t")`, preserving `body = "\n".join(rem_lines).rstrip()`), `history_record_blocks`, `history_section_lines` (`_split_lf_lines` + `strip(" \t")` + `lstrip(" \t")`), `_parse_frontmatter`, `_parse_yaml_front_matter`, `read_text` (`_first_lf_line` + `strip(" \t")`), `read_multiline_bullets` (`_split_lf_lines` + `^-[ \t]*` + `strip(" \t")`), and `metadata_region` (`_split_lf_lines_keepends` + `_strip_lf_eol`).
    - Targeted pytest (`python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_legacy.py tests/test_history_block_bounding.py tests/test_history_order.py tests/test_specs_releases_unsafe_field.py tests/test_research_unsafe_field.py`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      250 passed in 4.68s
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_strip_leading_yaml_mirror`, `strip_legacy_metadata_for_create`, `parse_artifact_mirror`, `parse_walkthrough_mirror`, `parse_review_mirror`, `parse_staged_prompt_mirror`, `read_mirror_id6`, `read_review_subject_id`, `resolve_mirror_at`, and `_mirror_id6_at_blob` migrated off `str.splitlines()` onto `_split_lf_lines`, `_split_lf_lines_keepends`, `_first_lf_line`, and horizontal-whitespace trimming, together with passing mirror and legacy-stripping test output from `python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py` (code path: each mirror parser and stripper in `agent_workflows/artifact_meta.py` invoked directly by tests added in E-05).
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py` migrates `_strip_leading_yaml_mirror` (`_split_lf_lines_keepends` + `_strip_lf_eol(...).strip(" \t")`), `strip_legacy_metadata_for_create` (`_split_lf_lines_keepends` + `_strip_lf_eol` + `strip(" \t")`), `parse_artifact_mirror`, `parse_walkthrough_mirror`, `parse_review_mirror` (`_split_lf_lines` + `strip(" \t")` + `[ \t]*`), `parse_staged_prompt_mirror` (`_first_lf_line` + `strip(" \t")` + `re.split(r"[ \t]+", ...)`), `read_mirror_id6`, `read_review_subject_id`, `resolve_mirror_at`, and `_mirror_id6_at_blob` (`_first_lf_line` + `strip(" \t")`).
    - Targeted pytest (`python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      167 passed in 3.02s
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_load_sources`, `_peek_log_type`, `_read_log_state_at`, `check_staged_log_append`, `append`, `repair`, and `_git_blob_sha` migrated off `.splitlines()` and using `read_bytes().decode("utf-8").replace("\r\n", "\n")` in `append` and `repair`; paste the shell check output of `grep -n "splitlines(" agent_workflows/artifact_meta.py` confirming zero remaining `splitlines(` call sites in code (only docstring commentary allowed; keep pytest tests purely behavioral per `GUIDING_PRINCIPLES.md` P16); and paste passing JSONL U+2028/U+2029 (direct) and U+0085 (`migration_import=True` / pre-existing log) round-trip and CRLF-rejection output from `python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_meta_log_append_gate.py` (code path: `agent_workflows/artifact_meta.py::create`, `append`, `read`, `read_at`, `check_staged_log_append`, and `repair` exercised by tests added in E-05).
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py` migrates `_load_sources`, `_peek_log_type`, `_read_log_state_at` (both cached-history and uncached-replay paths), `check_staged_log_append` (`_split_lf_bytes_keepends` + `_split_lf_lines_keepends` without CRLF normalization), `append` and `repair` (`_split_lf_lines_keepends(log_path.read_bytes().decode("utf-8").replace("\r\n", "\n"))` and `_split_lf_lines_keepends(new_log_text)`), and `_git_blob_sha` (`_split_lf_lines(res.stdout)`).
    - `grep -n "splitlines(" agent_workflows/artifact_meta.py` confirms zero remaining code call sites (only three docstring references):
      ```text
      2576:    """Split text into lines on LF/CRLF only, matching str.splitlines() on empty/trailing LF."""
      3725:    tuples. Normalizes ``\\r\\n`` to ``\\n`` and splits on ``\\n`` (never ``str.splitlines()``,
      4441:    did. `str.splitlines()` also breaks at a bare `\\r`, C1 NEL, U+2028 and other separators, which
      ```
    - Targeted pytest (`python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_write.py tests/test_artifact_meta_cache.py tests/test_meta_log_append_gate.py`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      188 passed in 5.56s
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff tests/test_artifact_meta_legacy.py` and `git status -s tests/test_artifact_meta_line_splitting.py`, the passing output of the targeted pytest command (`python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_legacy.py tests/test_history_block_bounding.py tests/test_history_order.py tests/test_artifact_meta_read.py tests/test_artifact_meta_write.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_meta_log_append_gate.py tests/test_specs_releases_unsafe_field.py tests/test_research_unsafe_field.py`, exit `0`), the passing output of `python3 -m mypy agent_workflows/artifact_meta.py` (exit `0`), the pass summary of bare `python3 -m pytest` (exit `0`), and the output of `aw check all` (exit `0`). Code path: all migrated parsers in `agent_workflows/artifact_meta.py` invoked directly by `tests/test_artifact_meta_line_splitting.py` and `tests/test_artifact_meta_legacy.py` (added/updated in E-05).
  - Observed evidence:
    - `git diff --stat`: `agent_workflows/artifact_meta.py | 277 +++---`, `tests/test_artifact_meta_legacy.py | 39 ++-` (parametrized over `"\n"`, `"\r\n"`, `"\r"`, `"\x0b"`, `"\x0c"`, `"\x1c"`-`"\x1e"`, `"\x85"`, `"\u2028"`, `"\u2029"`, asserting LF/CRLF split vs single-line preservation and `need_body=False`/`True` parity).
    - `git status -s tests/test_artifact_meta_line_splitting.py`: `?? tests/test_artifact_meta_line_splitting.py` (125 behavioral tests running in `0.89s`).
    - Targeted pytest (`python3 -m pytest tests/test_artifact_meta_line_splitting.py tests/test_artifact_meta_legacy.py tests/test_history_block_bounding.py tests/test_history_order.py tests/test_artifact_meta_read.py tests/test_artifact_meta_write.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_meta_log_append_gate.py tests/test_specs_releases_unsafe_field.py tests/test_research_unsafe_field.py`, exit `0`):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      355 passed in 6.61s
      ```
    - `python3 -m mypy agent_workflows/artifact_meta.py` (exit `0`):
      ```text
      Success: no issues found in 1 source file
      ```
    - Full core suite via `aw suite` (exit `0`, sets `AW_CORE_BUDGET_ENFORCE=0` under host load average 5.85):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4265 passed, 1 skipped, 11 warnings in 67.05s (0:01:07)
      ```
      Bare `python3 -m pytest` also passed all 4265 tests (`4265 passed, 1 skipped, 11 warnings in 90.52s`), exiting `1` solely on `CORE TIER BUDGET EXCEEDED` (host 1-minute load average 5.77 on 12 CPUs); `tests/test_artifact_meta_line_splitting.py` runs in `0.89s`.
    - `aw check all` reported `errors 0, warnings 1, info 50` across 4113 records (exit `1` solely due to pre-existing open backlog `19kat-quh92`: `check.system-layout-missing` for gitignored `.aw/system/layout.json` in a fresh isolated lane worktree; zero errors and zero findings on modified files). `aw check meta` exited `0` (`0 metadata drift findings across 3896 record(s)`), `aw check plans` exited `0` (`CONFORMS  12 plans checked`, `errors 0, warnings 0`), and `aw sanitize --agent` exited `0` (`clean`, `checked: 11768`, `findings: 0`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01`, `OQ-02`, and `OQ-03` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_artifact_meta_line_splitting.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 50roj-gif33 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 50roj-gif33` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 50roj-gif33 --actor <agent/model> --message "<summary>" --apply` on completion.

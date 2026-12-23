---
id: 18zoj-dum33
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/18zoj-dum33.jsonl; use `aw show 18zoj-dum33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Parse CommonMark multi-backtick inline code spans in doc reference extractors

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace the single-backtick inline-code regular expressions in `agent_workflows/doctor.py::_extract_dangling_references` and `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` with a shared CommonMark 0.31.2 multi-backtick inline code span extractor. This fixes backlog item `20tez-wod47`, where a double-backtick span containing inner backticks (such as the quoted-text citation form in specification `34var-nim29` Section 11.1) leaves an unpaired trailing backtick and inverts every subsequent inline code span on the line or in the file.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared CommonMark inline code span extractor and caller updates

- [x] E-01 Add `extract_inline_code_spans(content: str) -> List[str]` (with private `_FENCE_RE` and `_fence_step` helpers) in `agent_workflows/doctor.py`, and switch `agent_workflows/doctor.py::_extract_dangling_references` from ``re.findall(r"`([^`\n]+)`", content)`` to `extract_inline_code_spans(content)`. Implement the CommonMark 0.31.2 behavior specified in `## Proposed changes (ordered, validatable)`: skip fenced code blocks per Section 4.5 (treating lines that start with three or more backticks and contain another backtick in the info string as inline prose, not fence openers) and split prose into paragraphs on blank lines. Inside each paragraph, honor `\\` and `` \` `` backslash escapes outside code spans per Section 2.4, match opening and closing backtick runs of exact equal length with no backslash escaping inside candidate spans per Section 6.1, and record unmatched run lengths per paragraph so unmatched runs remain literal text in linear time without inverting subsequent spans. For each matched span, convert embedded line endings (`\r\n`, `\n`, `\r`) to single spaces, and strip one leading and one trailing ASCII space when the span has length at least 2, begins and ends with `" "`, and is not all spaces.
  - Depends on: none
  - Expected outcome: `agent_workflows/doctor.py::extract_inline_code_spans` (proposed) extracts single- and multi-backtick CommonMark inline code spans without parity inversion or fenced-block contamination, and `agent_workflows/doctor.py::_extract_dangling_references` uses it while preserving deduplication (`seen_tokens`), `_is_path_candidate`, `_DANGLING_REF_ALLOWLIST`, `records_root` containment resolution, and legacy layout mapping.
  - Execution state: performed

- [x] E-02 Update `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` to extract inline code spans via `agent_workflows/doctor.py::extract_inline_code_spans` (proposed) instead of ``re.findall(r"`([^`]+)`", content)``. Add behavioral regression tests on `RecordsRootReadmeResolvableReferenceTests` verifying that a records-root README containing a CommonMark double-backtick span with inner backticks (including `` `` `path` "text" `` `` from specification `34var-nim29` Section 11.1) resolves subsequent valid paths on the same line and on later lines, flags a missing path on the same line or on a later line, and strips CommonMark single-space padding on double-backtick path tokens (both valid and missing).
  - Depends on: E-01
  - Expected outcome: `RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` shares `doctor.extract_inline_code_spans`, all existing installer tests pass, and the new regression tests pass for valid, missing, and space-padded double-backtick README cases.
  - Execution state: performed

- [x] E-03 Add a behavioral `unittest.TestCase` class `InlineCodeSpanExtractionAndDocReferenceTests` in `tests/test_doctor.py` covering `doctor.extract_inline_code_spans`, `doctor._extract_dangling_references`, and `doctor.probe_installed_doc_references` across seven cases: (1) single-, double-, and triple-backtick spans, including `` `` `path` "text" `` `` and a line beginning with an inline triple-backtick span containing inner backticks; (2) valid and dangling path tokens appearing on the same line and on subsequent lines after a double-backtick span with inner single backticks; (3) CommonMark Section 6.1 space stripping (single padding space removed, double padding space reduced by one space per side, all-spaces preserved, single-sided space preserved); (4) soft-wrapped multi-line double-backtick spans inside one paragraph and blank-line paragraph isolation after an unmatched backtick; (5) unmatched multi-backtick openers leaving subsequent single-backtick spans intact; (6) backtick and tilde fenced code blocks (including list-indented fences) skipped cleanly; and (7) backslash-escaped backticks outside spans versus literal backslashes inside spans.
  - Depends on: E-01
  - Expected outcome: Every new test in `tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests` (proposed) passes with zero skips and exercises observable extractor and doctor outputs with no code-pinning checks.
  - Execution state: performed

- [x] E-04 Run targeted behavioral test suites (`python3 -m pytest -m "" -v --durations=0 tests/test_doctor.py tests/test_installer.py tests/test_agents_block_target_neutral.py tests/test_companion_doctor_and_carriers.py tests/test_records_readme_pointers.py tests/test_cutover_log_defects_unmarked_h1.py`), bare `python3 -m pytest`, `python3 -m tests.tools.pinscan --json`, `aw check --agent`, and `aw sanitize --agent`. Inspect `git diff --cached --name-only` and commit only `agent_workflows/doctor.py`, `tests/test_doctor.py`, and `tests/test_installer.py` through `aw commit 18zoj-dum33`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted suites (including `slow`-marked `tests/test_installer.py` and `tests/test_agents_block_target_neutral.py`) and bare `python3 -m pytest` pass with zero failures and zero unlisted slow tests, `pinscan` reports zero candidates in `tests/test_doctor.py`, zero candidates in `RecordsRootReadmeResolvableReferenceTests`, and zero new candidates added in `tests/test_installer.py`, `aw check --agent` and `aw sanitize --agent` exit `0`, and only the three declared scope paths are committed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared `doctor` import in installer tests**: `tests/test_installer.py` already imports `agent_workflows/doctor.py` (for example `from agent_workflows import doctor as DOC` in `tests/test_installer.py::AwGitignoreSystemUnignoreTests.test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme`), so calling `doctor.extract_inline_code_spans` from `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` avoids duplicating Markdown span parsing across production and test code.
- **CommonMark fenced code block step rule**: `agent_workflows/citation_resolver.py::_fence_step` and `agent_workflows/ipd_lint.py::_fence_step` both recognize list-indented fences via ``^([ \t]*)(`{3,}|~{3,})(.*)$``, refuse to open a backtick fence when the info string contains another backtick (CommonMark 0.31.2 Section 4.5), and close only on a matching fence of length at least `fence_len` followed solely by whitespace. Defining the same small local helper in `agent_workflows/doctor.py` avoids importing the heavier `citation_resolver` module into `aw doctor`.
- **No regressions on shipped documentation**: Existing installed documentation (`AGENTS.md`, `.aw/records/README.md`, `.aw/records/*/README.md`, and `.aw/system/workflows/templates/*README*.md`) contains no path references inside fenced code blocks; every reference verified by `doctor.probe_installed_doc_references` and `RecordsRootReadmeResolvableReferenceTests` sits in prose inline code spans.
- **Test execution and hygiene**: Run the full suite with bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outputs only, with zero `inspect`, `ast`, regex, or line-counting source checks (`python3 -m tests.tools.pinscan --json`).

## Findings

| Defect site | Current implementation | Failure mode | Required fix |
| --- | --- | --- | --- |
| `agent_workflows/doctor.py::_extract_dangling_references` | ``re.findall(r"`([^`\n]+)`", content)`` | Splits a double-backtick span containing inner backticks (such as `` `` `path` "text" `` `` from specification `34var-nim29` Section 11.1) into bogus tokens and leaves an unpaired trailing backtick that inverts every subsequent inline code span on the same line, masking real dangling references or emitting false tokens. | Extract spans through `agent_workflows/doctor.py::extract_inline_code_spans` (proposed). |
| `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` | ``re.findall(r"`([^`]+)`", content)`` | Same single-backtick split, compounded by crossing newlines: one unpaired trailing backtick inverts every subsequent inline code span in the entire README file, breaking valid reference resolution across the rest of the document. | Extract spans through `agent_workflows/doctor.py::extract_inline_code_spans` (proposed). |

## Proposed changes (ordered, validatable)

### CommonMark inline code span extraction flow

```mermaid
flowchart TD
    Start["Input Markdown content"] --> LineLoop["Read next line"]
    LineLoop --> FenceCheck{"Fenced code block open or toggled?"}
    FenceCheck -- "Yes" --> FlushFence["Flush active paragraph and skip line"]
    FlushFence --> MoreLines{"More lines?"}
    FenceCheck -- "No" --> BlankCheck{"Line is blank?"}
    BlankCheck -- "Yes" --> FlushBlank["Flush active paragraph"]
    FlushBlank --> MoreLines
    BlankCheck -- "No" --> AppendLine["Append line to active paragraph"]
    AppendLine --> MoreLines
    MoreLines -- "Yes" --> LineLoop
    MoreLines -- "No" --> ParaLoop["For each paragraph, scan index i"]
    ParaLoop --> EscapeCheck{"Escaped backslash or escaped backtick outside span?"}
    EscapeCheck -- "Yes" --> SkipEscape["Advance i by 2"]
    SkipEscape --> MoreChars{"More chars in paragraph?"}
    EscapeCheck -- "No" --> TickCheck{"Backtick run of length n at i?"}
    TickCheck -- "No" --> AdvanceOne["Advance i by 1"]
    AdvanceOne --> MoreChars
    TickCheck -- "Yes" --> UnmatchedCheck{"Length n in unmatched_lengths?"}
    UnmatchedCheck -- "Yes" --> SkipRun["Advance i past opening run"]
    SkipRun --> MoreChars
    UnmatchedCheck -- "No" --> FindCloser{"Next exact run of length n exists?"}
    FindCloser -- "No" --> MarkUnmatched["Add n to unmatched_lengths and advance i past opening run"]
    MarkUnmatched --> MoreChars
    FindCloser -- "Yes" --> Normalize["Replace line endings with space; strip one leading and trailing space if non-blank"]
    Normalize --> EmitSpan["Append normalized span and advance i past closing run"]
    EmitSpan --> MoreChars
    MoreChars -- "Yes" --> ParaLoop
    MoreChars -- "No" --> Done["Return extracted inline code spans"]
```

### Ordered implementation steps

1. **Step 1 (`E-01`, `agent_workflows/doctor.py`)**:
   - Add ``_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")`` and `_fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]` directly above the installed doc reference probe helpers in `agent_workflows/doctor.py`.
   - Add `extract_inline_code_spans(content: str) -> List[str]`:
     - Partition `content.splitlines()` into paragraphs outside fenced code blocks. Any line that toggles or sits inside a fence, or any blank line (`line.strip() == ""`), flushes the current paragraph buffer into the paragraph list (joined by `"\n"`).
     - For each paragraph string `para`, initialize `i = 0`, `n = len(para)`, and `unmatched_lengths: Set[int] = set()`.
     - While `i < n`:
       - If `para[i] == "\\"` and `i + 1 < n` and ``para[i + 1] in ("\\", "`")``, advance `i += 2` and continue.
       - If ``para[i] != "`"``, advance `i += 1` and continue.
       - Count the opening backtick run `[i, j)` of length `run_len = j - i`.
       - If `run_len in unmatched_lengths`, set `i = j` and continue.
       - Search forward from `k = j` using ``para.find("`", k)`` for the first contiguous backtick run `[idx, m)` with `m - idx == run_len` (without treating backslashes as escapes inside the candidate span).
       - If no matching closing run exists, add `run_len` to `unmatched_lengths`, set `i = j`, and continue.
       - Otherwise extract `raw = para[j:idx]`, normalize line endings (`raw.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")`), strip one leading and one trailing ASCII space when `len(raw) >= 2 and raw[0] == " " and raw[-1] == " " and raw.strip(" ") != ""`, append `raw` to the output list, and set `i = m`.
   - Replace ``for tok in re.findall(r"`([^`\n]+)`", content):`` in `agent_workflows/doctor.py::_extract_dangling_references` with `for tok in extract_inline_code_spans(content):`.
2. **Step 2 (`E-02`, `tests/test_installer.py`)**:
   - In `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references`, import `agent_workflows.doctor` (for example `from agent_workflows import doctor as DOC`) and replace ``raw_tokens = re.findall(r"`([^`]+)`", content)`` with `raw_tokens = DOC.extract_inline_code_spans(content)`.
   - Add regression test methods on `RecordsRootReadmeResolvableReferenceTests` verifying: (a) a README containing `` `` `path` "text" `` `` followed on the same line and on later lines by valid paths resolves every path cleanly; (b) the same README with a missing path after `` `` `path` "text" `` `` (both same-line and later-line cases) raises `AssertionError` naming the missing path; and (c) double-backtick spans with single-space CommonMark padding (`` `` plans/README.md `` `` and `` `` missing/README.md `` ``) resolve or fail accurately.
3. **Step 3 (`E-03`, `tests/test_doctor.py`)**:
   - Add `InlineCodeSpanExtractionAndDocReferenceTests(unittest.TestCase)` in `tests/test_doctor.py` covering `extract_inline_code_spans`, `_extract_dangling_references`, and `probe_installed_doc_references` across all seven test categories listed in `E-03`, using temporary repositories cleaned up in `tearDown`.
4. **Step 4 (`E-04`)**:
   - Execute the targeted pytest suites, bare `python3 -m pytest`, `python3 -m tests.tools.pinscan --json`, `aw check --agent`, and `aw sanitize --agent`, then commit only the three declared scope paths with `aw commit 18zoj-dum33`.

## Deferred / out of scope (with reason)

- Updating sibling Markdown backtick regular expressions in other modules (such as `agent_workflows/docs_check.py::_CODE_SPAN_RE`, `agent_workflows/prose_dash.py::_CODE_SPAN_RE`, `agent_workflows/citation_resolver.py::_BACKTICK_SPAN_RE`, `agent_workflows/ipd_lint.py::_INLINE_CODE_RE`, and `agent_workflows/ipd_schema.py::_CODE_SPAN_RE`).
  - Carrier-Declined: backlog item `20tez-wod47` is bounded to the two observed defect sites (`agent_workflows/doctor.py::_extract_dangling_references` and `tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references`); `agent_workflows/citation_resolver.py::_BACKTICK_SPAN_RE` intentionally rejects double-backtick meta-examples by design, and no defect has been reported in the remaining scanners.
- Rewriting `AGENTS.md`, `.aw/records/README.md`, or `.aw/system/workflows/templates/*-README.md` to re-wrap `` `path` "text" `` in double backticks (and rotating the four retired README hash sets in `agent_workflows/engine.py`).
  - Carrier-Declined: backlog item `20tez-wod47` requests fixing the two reference extractors, not reformatting documentation shipped and finalized under `26yaj-mek30`.

## Scope check

- Over-scope: none. Only `agent_workflows/doctor.py` (the shared extractor and `_extract_dangling_references`), `tests/test_doctor.py` (unit and doctor probe regression tests), and `tests/test_installer.py` (the second defect site and its regression tests) are declared.
- Under-scope: none. Both defect sites named in backlog item `20tez-wod47` are fixed through one shared CommonMark 0.31.2 inline code span extractor and verified across unit, `_extract_dangling_references`, `probe_installed_doc_references`, and `RecordsRootReadmeResolvableReferenceTests` surfaces.

## Required tests / validation

- Targeted behavioral suites with per-test timing (`--durations=0`) and `-m ""` so `slow`-marked `tests/test_installer.py` and `tests/test_agents_block_target_neutral.py` run:
  `python3 -m pytest -m "" -v --durations=0 tests/test_doctor.py tests/test_installer.py tests/test_agents_block_target_neutral.py tests/test_companion_doctor_and_carriers.py tests/test_records_readme_pointers.py tests/test_cutover_log_defects_unmarked_h1.py`
- Full repository test suite run bare: `python3 -m pytest` (zero failures, zero unlisted slow tests).
- Behavioral-test hygiene: `python3 -m tests.tools.pinscan --json` reports zero candidates in `tests/test_doctor.py`, zero candidates in `RecordsRootReadmeResolvableReferenceTests`, and zero new candidates added in `tests/test_installer.py` relative to the pre-edit baseline.
- Repository validation: `aw check --agent` and `aw sanitize --agent` exit `0`.

## Spec / documentation sync

N/A: this bug fix aligns the two existing doc-reference extractors with standard CommonMark 0.31.2 inline code span syntax and adds no CLI flags, config keys, or user-facing contract changes.

## Open questions

- None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/doctor.py` showing `_FENCE_RE`, `_fence_step`, `extract_inline_code_spans(content: str) -> List[str]` implementing CommonMark 0.31.2 fenced-block skipping, blank-line paragraph isolation, outside-span backslash escapes, exact-length backtick run matching with per-paragraph `unmatched_lengths` tracking, line-ending-to-space normalization, and single leading/trailing space stripping, and `_extract_dangling_references` calling `extract_inline_code_spans(content)` in place of ``re.findall(r"`([^`\n]+)`", content)``.
  - Observed evidence:
    ~~~~diff
    diff --git a/agent_workflows/doctor.py b/agent_workflows/doctor.py
    index f885389df..4639c1fe3 100644
    --- a/agent_workflows/doctor.py
    +++ b/agent_workflows/doctor.py
    @@ -824,6 +824,130 @@ def probe_sanitizer(repo_root: Path) -> SanitizerProbeResult:
     # Installed doc reference probe (25buy-sen69 E-04)
     # --------------------------------------------------------------------------------------

    +_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
    +
    +
    +def _fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]:
    +    """Advance fenced code block state by one line, supporting list-indented fences.
    +
    +    Matches ``agent_workflows/citation_resolver.py::_fence_step``: recognizes fenced
    +    code blocks at any leading indentation, refuses to open a backtick fence when
    +    the info string contains another backtick (CommonMark 0.31.2 Section 4.5), and
    +    closes only on a matching fence of at least ``fence_len`` characters followed
    +    solely by whitespace.
    +    """
    +    m = _FENCE_RE.match(raw)
    +    if not m:
    +        return fence_char, fence_len, False
    +    run = m.group(2)
    +    rest = m.group(3)
    +    if not fence_char:
    +        if run[0] == "`" and "`" in rest:
    +            return "", 0, False
    +        return run[0], len(run), True
    +    if run[0] == fence_char and len(run) >= fence_len and rest.strip() == "":
    +        return "", 0, True
    +    return fence_char, fence_len, False
    +
    +
    +def extract_inline_code_spans(content: str) -> List[str]:
    +    """Extract CommonMark 0.31.2 inline code spans from Markdown text.
    +
    +    Skips fenced code blocks (Section 4.5, including list-indented fences) and
    +    splits prose into paragraphs on blank lines. Inside each paragraph, honors
    +    ``\\\\`` and ``\\``` backslash escapes outside code spans (Section 2.4),
    +    matches opening and closing backtick runs of exact equal length with no
    +    backslash escaping inside candidate spans (Section 6.1), and records
    +    unmatched run lengths per paragraph so unmatched openers stay literal text
    +    in linear time without inverting subsequent spans. For each matched span,
    +    converts embedded line endings to single spaces and strips one leading and
    +    one trailing ASCII space when the span has length at least 2, begins and
    +    ends with ``" "``, and is not all spaces.
    +    """
    +    paragraphs: List[str] = []
    +    para_lines: List[str] = []
    +    fence_char = ""
    +    fence_len = 0
    +
    +    for line in content.splitlines():
    +        if "`" in line or "~" in line:
    +            fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
    +            if is_delim:
    +                if para_lines:
    +                    paragraphs.append("\n".join(para_lines))
    +                    para_lines = []
    +                continue
    +        if fence_char:
    +            continue
    +        if line.strip() == "":
    +            if para_lines:
    +                paragraphs.append("\n".join(para_lines))
    +                para_lines = []
    +            continue
    +        para_lines.append(line)
    +
    +    if para_lines:
    +        paragraphs.append("\n".join(para_lines))
    +
    +    spans: List[str] = []
    +    for para in paragraphs:
    +        i = 0
    +        n = len(para)
    +        unmatched_lengths: Set[int] = set()
    +        while i < n:
    +            ch = para[i]
    +            if ch == "\\" and i + 1 < n and para[i + 1] in ("\\", "`"):
    +                i += 2
    +                continue
    +            if ch != "`":
    +                i += 1
    +                continue
    +
    +            j = i + 1
    +            while j < n and para[j] == "`":
    +                j += 1
    +            run_len = j - i
    +
    +            if run_len in unmatched_lengths:
    +                i = j
    +                continue
    +
    +            k = j
    +            close_start = -1
    +            close_end = -1
    +            while k < n:
    +                idx = para.find("`", k)
    +                if idx == -1:
    +                    break
    +                m = idx + 1
    +                while m < n and para[m] == "`":
    +                    m += 1
    +                if m - idx == run_len:
    +                    close_start = idx
    +                    close_end = m
    +                    break
    +                k = m
    +
    +            if close_start == -1:
    +                unmatched_lengths.add(run_len)
    +                i = j
    +                continue
    +
    +            raw = para[j:close_start]
    +            raw = raw.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    +            if (
    +                len(raw) >= 2
    +                and raw[0] == " "
    +                and raw[-1] == " "
    +                and raw.strip(" ") != ""
    +            ):
    +                raw = raw[1:-1]
    +            spans.append(raw)
    +            i = close_end
    +
    +    return spans
    +
    +
     _KNOWN_ROOTS = (".aw/", ".agents/", ".opencode/", ".claude/")
     _KNOWN_EXTENSIONS = (".md", ".py", ".toml", ".json", ".yaml", ".yml")
     _DANGLING_REF_ALLOWLIST = {
    @@ -932,7 +1056,7 @@ def _extract_dangling_references(
             if not rel_loc:
                 rel_loc = core.repo_relative_posix(file_path, repo_root)

    -    for tok in re.findall(r"`([^`\n]+)`", content):
    +    for tok in extract_inline_code_spans(content):
             if tok in seen_tokens:
                 continue
             seen_tokens.add(tok)
    ~~~~
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (a) `git diff tests/test_installer.py` showing `RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references` calling `doctor.extract_inline_code_spans(content)` in place of ``re.findall(r"`([^`]+)`", content)`` plus the new regression tests on `RecordsRootReadmeResolvableReferenceTests`, and (b) verbose pytest output from `python3 -m pytest -m "" -v --durations=0 tests/test_installer.py -k RecordsRootReadmeResolvableReferenceTests` showing every existing and new test passing with zero skips and call durations under 2.0 seconds.
  - Observed evidence:
    (a) `git diff tests/test_installer.py`:
    ~~~~diff
    diff --git a/tests/test_installer.py b/tests/test_installer.py
    index c8c5c0206..4c0d366e0 100644
    --- a/tests/test_installer.py
    +++ b/tests/test_installer.py
    @@ -5751,8 +5751,10 @@ class RecordsRootReadmeResolvableReferenceTests(unittest.TestCase):
             layout: str,
             required_pointer: str,
         ) -> list[dict[str, object]]:
    +        from agent_workflows import doctor as DOC
    +
             content = readme_path.read_text(encoding="utf-8")
    -        raw_tokens = re.findall(r"`([^`]+)`", content)
    +        raw_tokens = DOC.extract_inline_code_spans(content)
             path_tokens = [
                 tok.strip() for tok in raw_tokens if "/" in tok and " " not in tok
             ]
    @@ -5841,6 +5843,121 @@ class RecordsRootReadmeResolvableReferenceTests(unittest.TestCase):
                 required_pointer="workflows/index.md",
             )

    +    def _make_synthetic_aw_readme_repo(
    +        self, name: str, readme_text: str
    +    ) -> tuple[Path, Path]:
    +        repo = self.base / name
    +        (repo / ".aw" / "system" / "workflows").mkdir(parents=True, exist_ok=True)
    +        (repo / ".aw" / "system" / "workflows" / "index.md").write_text(
    +            "# Index\n", encoding="utf-8"
    +        )
    +        (repo / ".aw" / "records" / "plans").mkdir(parents=True, exist_ok=True)
    +        (repo / ".aw" / "records" / "plans" / "README.md").write_text(
    +            "# Plans\n", encoding="utf-8"
    +        )
    +        (repo / ".aw" / "records" / "specs").mkdir(parents=True, exist_ok=True)
    +        (repo / ".aw" / "records" / "specs" / "README.md").write_text(
    +            "# Specs\n", encoding="utf-8"
    +        )
    +        readme_path = repo / ".aw" / "records" / "README.md"
    +        readme_path.write_text(readme_text, encoding="utf-8")
    +        return repo, readme_path
    +
    +    def test_double_backtick_span_with_inner_backticks_resolves_following_paths(self):
    +        """Double-backtick span with inner backticks does not invert same-line or later-line paths."""
    +        readme_text = (
    +            "# Records\n\n"
    +            'Use `` `path` "text" `` when citing prose, then see `plans/README.md`.\n'
    +            "See `specs/README.md` and `.aw/system/workflows/index.md`.\n"
    +        )
    +        repo, readme_path = self._make_synthetic_aw_readme_repo(
    +            "double-bt-valid", readme_text
    +        )
    +        records = self._extract_and_resolve_references(
    +            repo,
    +            readme_path,
    +            layout="aw",
    +            required_pointer=".aw/system/workflows/index.md",
    +        )
    +        self.assertEqual(
    +            [rec["token"] for rec in records],
    +            ["plans/README.md", "specs/README.md", ".aw/system/workflows/index.md"],
    +        )
    +        self.assertTrue(all(rec["exists"] for rec in records))
    +
    +    def test_double_backtick_span_with_inner_backticks_flags_missing_paths(self):
    +        """Missing paths on the same line or later lines after a double-backtick span are flagged."""
    +        same_line_text = (
    +            "# Records\n\n"
    +            'Use `` `path` "text" `` then see `plans/README.md` and `missing/same-line.md`.\n'
    +            "See `.aw/system/workflows/index.md`.\n"
    +        )
    +        repo_same, readme_same = self._make_synthetic_aw_readme_repo(
    +            "double-bt-missing-same", same_line_text
    +        )
    +        with self.assertRaises(AssertionError) as ctx_same:
    +            self._extract_and_resolve_references(
    +                repo_same,
    +                readme_same,
    +                layout="aw",
    +                required_pointer=".aw/system/workflows/index.md",
    +            )
    +        self.assertIn("missing/same-line.md", str(ctx_same.exception))
    +
    +        later_line_text = (
    +            "# Records\n\n"
    +            'Use `` `path` "text" `` then see `plans/README.md`.\n'
    +            "See `missing/later-line.md` and `.aw/system/workflows/index.md`.\n"
    +        )
    +        repo_later, readme_later = self._make_synthetic_aw_readme_repo(
    +            "double-bt-missing-later", later_line_text
    +        )
    +        with self.assertRaises(AssertionError) as ctx_later:
    +            self._extract_and_resolve_references(
    +                repo_later,
    +                readme_later,
    +                layout="aw",
    +                required_pointer=".aw/system/workflows/index.md",
    +            )
    +        self.assertIn("missing/later-line.md", str(ctx_later.exception))
    +
    +    def test_double_backtick_single_space_padding_resolves_valid_and_flags_missing(
    +        self,
    +    ):
    +        """CommonMark single-space padding on double-backtick paths resolves valid and flags missing."""
    +        valid_padded = (
    +            "# Records\n\n"
    +            "See `` plans/README.md `` and `specs/README.md`.\n"
    +            "Catalog: `.aw/system/workflows/index.md`.\n"
    +        )
    +        repo_ok, readme_ok = self._make_synthetic_aw_readme_repo(
    +            "double-bt-padded-valid", valid_padded
    +        )
    +        records = self._extract_and_resolve_references(
    +            repo_ok,
    +            readme_ok,
    +            layout="aw",
    +            required_pointer=".aw/system/workflows/index.md",
    +        )
    +        self.assertIn("plans/README.md", [rec["token"] for rec in records])
    +
    +        missing_padded = (
    +            "# Records\n\n"
    +            "See `` missing/README.md `` and `plans/README.md`.\n"
    +            "Catalog: `.aw/system/workflows/index.md`.\n"
    +        )
    +        repo_bad, readme_bad = self._make_synthetic_aw_readme_repo(
    +            "double-bt-padded-missing", missing_padded
    +        )
    +        with self.assertRaises(AssertionError) as ctx_bad:
    +            self._extract_and_resolve_references(
    +                repo_bad,
    +                readme_bad,
    +                layout="aw",
    +                required_pointer=".aw/system/workflows/index.md",
    +            )
    +        self.assertIn("missing/README.md", str(ctx_bad.exception))
    +
    ~~~~
    (b) `python3 -m pytest -m "" -v --durations=0 tests/test_installer.py -k RecordsRootReadmeResolvableReferenceTests`:
    ~~~~text
    6 workers [5 items]
    .....                                                                    [100%]
    NOTE: 160 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.60s call     tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_records_root_readme_references_resolve_aw
    0.60s call     tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_records_root_readme_references_resolve_legacy
    0.07s call     tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_span_with_inner_backticks_resolves_following_paths
    0.07s call     tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_single_space_padding_resolves_valid_and_flags_missing
    0.06s call     tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_span_with_inner_backticks_flags_missing_paths
    0.02s setup    tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_records_root_readme_references_resolve_aw
    0.01s setup    tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_records_root_readme_references_resolve_legacy
    0.01s setup    tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_span_with_inner_backticks_resolves_following_paths
    0.01s setup    tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_single_space_padding_resolves_valid_and_flags_missing
    0.01s setup    tests/test_installer.py::RecordsRootReadmeResolvableReferenceTests::test_double_backtick_span_with_inner_backticks_flags_missing_paths

    (5 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 5 passed in 3.52s ===============================
    ~~~~
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (a) `git diff --stat -- tests/test_doctor.py` and (b) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_doctor.py -k InlineCodeSpanExtractionAndDocReferenceTests` confirming every test across all seven CommonMark and doctor probe categories passes with zero skips and call durations under 2.0 seconds.
  - Observed evidence:
    (a) `git diff --stat -- tests/test_doctor.py`:
    ~~~~text
     tests/test_doctor.py | 262 +++++++++++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 262 insertions(+)
    ~~~~
    (b) `python3 -m pytest -v --durations=0 tests/test_doctor.py -k InlineCodeSpanExtractionAndDocReferenceTests`:
    ~~~~text
    6 workers [7 items]
    .......                                                                  [100%]
    NOTE: 46 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.08s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_commonmark_section_6_1_space_stripping
    0.06s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_single_double_and_triple_backtick_spans_including_line_start_triple
    0.05s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_multiline_soft_wrapped_span_and_blank_line_paragraph_isolation
    0.04s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_unmatched_multi_backtick_openers_leave_single_backtick_spans_intact
    0.04s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_backslash_escapes_outside_vs_literal_backslashes_inside_spans
    0.03s setup    tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_fenced_code_blocks_skipped_including_tilde_and_list_indented
    0.01s call     tests/test_doctor.py::InlineCodeSpanExtractionAndDocReferenceTests::test_double_backtick_with_inner_backticks_preserves_following_doc_references

    (14 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 7 passed in 2.70s ===============================
    ~~~~
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) pass summary from `python3 -m pytest -m "" -v --durations=0 tests/test_doctor.py tests/test_installer.py tests/test_agents_block_target_neutral.py tests/test_companion_doctor_and_carriers.py tests/test_records_readme_pointers.py tests/test_cutover_log_defects_unmarked_h1.py`, (b) summary line and slow-tests report from bare `python3 -m pytest` confirming zero failures and zero unlisted slow tests, (c) `python3 -m tests.tools.pinscan --json` output filtered to `tests/test_doctor.py` (showing zero candidates) and `tests/test_installer.py` (showing zero candidates in `RecordsRootReadmeResolvableReferenceTests` and zero new candidates added relative to the pre-edit baseline), (d) exit-0 output of `aw check --agent` and `aw sanitize --agent`, and (e) `git diff --cached --name-only` immediately before `aw commit 18zoj-dum33` plus the resulting commit hash confirming only `agent_workflows/doctor.py`, `tests/test_doctor.py`, and `tests/test_installer.py` were committed.
  - Observed evidence:
    (a) Targeted behavioral suites (`python3 -m pytest -m "" -v --durations=0 tests/test_doctor.py tests/test_installer.py tests/test_agents_block_target_neutral.py tests/test_companion_doctor_and_carriers.py tests/test_records_readme_pointers.py tests/test_cutover_log_defects_unmarked_h1.py`):
    ~~~~text
    6 workers [255 items]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 255 passed in 23.50s =============================
    ~~~~
    (b) Bare `python3 -m pytest` (exit 0):
    ~~~~text
    NOTE: 11976 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3981 passed, 1 skipped, 7 warnings in 28.58s
    ~~~~
    (c) `python3 -m tests.tools.pinscan --json` filtered to `tests/test_doctor.py` and `tests/test_installer.py` (pre-edit baseline: `0` in `tests/test_doctor.py`, `0` in `RecordsRootReadmeResolvableReferenceTests`, `14` in `tests/test_installer.py`; post-edit: identical):
    ~~~~text
    test_doctor.py candidates: 0
    RecordsRootReadmeResolvableReferenceTests candidates: 0
    test_installer.py total candidates: 14
    ~~~~
    (d) `aw check --agent` (exit 0; 0 errors, 0 warnings, 49 pre-existing `info`-severity diagnostics on unrelated artifacts) and `aw sanitize --agent` (exit 0):
    ~~~~json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12619,"findings":0,"evidence":["leak-scan"],"next":null}
    ~~~~
    (The `diagnostics` array from `aw check --agent` held only 49 pre-existing `info`-severity diagnostics on unrelated artifacts and zero findings on `18zoj-dum33` or any modified file.)
    (e) `git diff --cached --name-only` immediately before `aw commit 18zoj-dum33` returned empty (no pre-staged unrelated changes), and `aw commit 18zoj-dum33 -- agent_workflows/doctor.py tests/test_doctor.py tests/test_installer.py` committed only the three declared scope paths in commit `e7a02e82b2d681dac12d12a03a7ecd5108d8bbbf`:
    ~~~~text
    aw commit: committed 3 path(s): e7a02e82b2d681dac12d12a03a7ecd5108d8bbbf
     agent_workflows/doctor.py | 126 +++++++++++++++++++++-
     tests/test_doctor.py      | 262 ++++++++++++++++++++++++++++++++++++++++++++++
     tests/test_installer.py   | 119 ++++++++++++++++++++-
     3 files changed, 505 insertions(+), 2 deletions(-)
    ~~~~
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 18zoj-dum33`): `agent_workflows/doctor.py`, `tests/test_doctor.py`, and `tests/test_installer.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking.
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 18zoj-dum33 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-04`, record all `V-01` through `V-04` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 18zoj-dum33 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

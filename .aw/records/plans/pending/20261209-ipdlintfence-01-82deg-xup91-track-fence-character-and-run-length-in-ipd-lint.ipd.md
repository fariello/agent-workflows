---
id: 82deg-xup91
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/82deg-xup91.jsonl; use `aw show 82deg-xup91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Track fence character and run length in ipd_lint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the fenced code block parser in `agent_workflows/ipd_lint.py` so it tracks both the fence character (backtick or tilde) and the opening fence run length, and closes a fenced block only on a line using the same character with a run length greater than or equal to the opening fence length and no trailing info string. Route all five fence-tracking call sites in `agent_workflows/ipd_lint.py` and the single external caller of `ipd_lint._FENCE_RE` (`agent_workflows/check_engine.py::_fenced_line_numbers`) through one shared helper, and add behavioral regression tests in `tests/test_ipd_lint.py` and `tests/test_readers_check_engine.py`. This Implementation Plan Document (IPD) implements graduated backlog item `84con-guv78`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement shared CommonMark fence state helper in ipd_lint

- [x] E-01 Update `_FENCE_RE`, add `_fence_step`, and route all five fence-tracking call sites in `agent_workflows/ipd_lint.py` through `_fence_step`.
  1. Update `agent_workflows/ipd_lint.py::_FENCE_RE` from ````re.compile(r"^(\s*)(```|~~~)")```` to ``re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")`` so group 1 preserves arbitrary leading whitespace (required for indented fences under `Observed evidence` and `Execution note`), group 2 captures the full run of three or more backticks or tildes, and group 3 captures the remainder of the line.
  2. Add a pure helper `agent_workflows/ipd_lint.py::_fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]` returning `(new_char, new_len, is_delimiter)`:
     - When `raw` does not match `_FENCE_RE`, return `(fence_char, fence_len, False)`.
     - When currently outside a fence (`OutsideFence`, meaning `not fence_char`): let `run = m.group(2)` and `rest = m.group(3)`. If ``run[0] == "`"`` and ``"`"`` is present in `rest` (a CommonMark backtick info string cannot contain backticks, such as inline triple-backtick code on one line), return `("", 0, False)`. Otherwise open a fence (`InsideFence`) and return `(run[0], len(run), True)`.
     - When currently inside a fence (`InsideFence`, meaning `fence_char` is nonempty): close the fence (`OutsideFence`) only if `run[0] == fence_char`, `len(run) >= fence_len`, and `rest.strip() == ""` (no trailing info string, optional whitespace only), returning `("", 0, True)`. Otherwise stay inside the fence (`InsideFence`) and return `(fence_char, fence_len, False)`.
  3. Route all five fence-tracking loops in `agent_workflows/ipd_lint.py` through `_fence_step` (guarding calls with ``if "`" in raw or "~" in raw:`` where lines are scanned one by one):
     - `agent_workflows/ipd_lint.py::_structural_lines`: replace `in_fence`/`fence_marker` with `fence_char`/`fence_len` driven by `_fence_step`, keeping the existing ````has_fences = ("```" in text) or ("~~~" in text)```` fast path (which remains exact because any run of four or more characters contains a run of three).
     - `agent_workflows/ipd_lint.py::parse_meta_fields`: replace `in_fence`/`fence_marker` with `fence_char`/`fence_len` driven by `_fence_step` so `parse_meta_fields(text)` remains identical to `parse(text).meta_fields`.
     - `agent_workflows/ipd_lint.py::parse` (the continuation loop over `raw_lines[lineno:]` for `_CONTINUATION_SUBFIELDS`): replace `in_fence`/`fence_marker` with `fence_char`/`fence_len` driven by `_fence_step`. Skip lines where `is_delimiter` is `True` (so opening and closing delimiters are never counted as evidence content), and preserve non-delimiter lines while `fence_char` is nonempty (so inner three-backtick lines inside a four-backtick evidence block stay inside the absorbed evidence value).
     - `agent_workflows/ipd_lint.py::_strip_fences_and_inline_code`: replace the toggle `in_fence = not in_fence` with `fence_char`/`fence_len` driven by `_fence_step`.
     - `agent_workflows/ipd_lint.py::_extract_disguised_oq_sections`: replace the toggle `in_fence = not in_fence` with `fence_char`/`fence_len` driven by `_fence_step`, appending delimiter lines and fenced body lines to `cur_buf` when `cur_name is not None` and matching `_H2_RE` only when `not fence_char`.
  - Depends on: none
  - Expected outcome: All five fence-tracking paths in `agent_workflows/ipd_lint.py` apply identical CommonMark fence-character, run-length, and closing-info-string rules; four-backtick blocks containing literal three-backtick lines no longer close early or hide subsequent `V-*` rows and `##` headings.
  - Execution state: performed

### Task group 2: Keep check_engine fence helper in lockstep with ipd_lint

- [x] E-02 Update `agent_workflows/check_engine.py::_fenced_line_numbers` to call `agent_workflows/ipd_lint.py::_fence_step`.
  1. Replace the direct `ipd_lint._FENCE_RE.match(raw)` and `marker == m.group(2)` tracking in `agent_workflows/check_engine.py::_fenced_line_numbers` with `fence_char`/`fence_len` updated via `_lint._fence_step(raw, fence_char, fence_len)`.
  2. Record line `i` in the returned `set` when `is_delimiter` is `True` or when `fence_char` is nonempty after stepping, preserving the function's contract (1-based line numbers of every opening delimiter, body line, and closing delimiter of each fenced block).
  3. Update the docstring of `agent_workflows/check_engine.py::_fenced_line_numbers` to reference `ipd_lint._fence_step` and state the same-character, length greater-than-or-equal-to-opening, and no-trailing-info-string closing rule.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/check_engine.py::_fenced_line_numbers` (used by `check_id_outside_metadata_region`) agrees exactly with `agent_workflows/ipd_lint.py::_structural_lines` on multi-character fences, closing lengths, trailing info strings, and inline backtick spans.
  - Execution state: performed

### Task group 3: Add behavioral tests and run full verification

- [x] E-03 Add behavioral tests in `tests/test_ipd_lint.py` and `tests/test_readers_check_engine.py` covering CommonMark fence parsing and the `86yuv-bon73` regression.
  1. In `tests/test_ipd_lint.py`, add behavioral tests (executing real `parse`, `parse_meta_fields`, `lint_text`, and `check_disguised_open_questions` calls without inspecting production source code per `GUIDING_PRINCIPLES.md` P16) verifying:
     - **Four-backtick diff regression (`86yuv-bon73`)**: a multi-item IPD whose `V-01` `Observed evidence:` wraps a pasted `git diff` in a four-backtick fence containing a literal three-backtick line parses `V-01`'s evidence intact (including the inner three-backtick line), keeps subsequent `V-02` and `## Approval and execution gate` visible to `parse` and `lint_text`, and yields disposition `conforming` at checkpoint `pre-transition`.
     - **Longer closing fence**: a four-backtick opening fence closes cleanly on a five-backtick closing fence with optional trailing whitespace, leaving a following `##` heading visible.
     - **Closing fence rejects trailing info string**: a four-backtick line followed by an info string inside an open four-backtick fence does not close the fence, so a fake `##` heading after it remains excluded until the real info-string-less closing fence.
     - **Mismatched fence character and tilde symmetry**: a four-tilde line inside a four-backtick fence does not close the backtick fence, and a four-tilde fence containing an inner three-tilde line stays open until a four-or-more-tilde closing line.
     - **Inline backtick span exclusion**: a line starting with three backticks whose trailing text contains another backtick (for example an inline code span) does not open a fence and does not hide subsequent `##` headings.
     - **Empty four-backtick evidence rejection**: an empty four-backtick fenced block under `Observed evidence:` with `Result: pass` still fails with `IPD-S402` and `IPD-S404` at `pre-transition` (fence delimiters are not counted as evidence).
     - **Internal call-site parity**: `parse_meta_fields(text)` equals `parse(text).meta_fields` when a four-backtick fence containing an inner three-backtick line and fake `- Status:` / `##` lines appears in the metadata region, and `check_disguised_open_questions` (`IPD-Q502`) ignores stop-if-missing-human-input prose inside a four-backtick block containing an inner three-backtick line while still flagging real unfenced prose placed after the closing four-backtick fence.
  2. In `tests/test_readers_check_engine.py`, extend `test_check_id_outside_metadata_region` (or add an adjacent test method in the same test class) verifying that a four-backtick fenced block containing an inner three-backtick line and a quoted `- Id:` bullet is excluded from `check.id6-outside-metadata-region`, while a real unfenced `- Id:` bullet placed after the closing four-backtick fence is still reported.
  - Depends on: E-01, E-02
  - Expected outcome: Both test modules verify every CommonMark fence rule and the exact `86yuv-bon73` regression through real parser, linter, and checker execution.
  - Execution state: performed

- [x] E-04 Run static analysis, targeted suites (including live-corpus tests), bare full pytest, and repository integrity checks, then commit path-scoped via `aw commit 82deg-xup91`.
  1. Run `python3 -m ruff check --select F agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py`.
  2. Run `python3 -m mypy agent_workflows/ipd_lint.py agent_workflows/check_engine.py`.
  3. Run `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_check_engine.py tests/test_startup_preflight_perf_behavior.py tests/test_check_engine.py tests/test_artifact_id_checks_and_lint.py`.
  4. Run bare `python3 -m pytest` (without `-n0`, without an extra `-q`, and without `-p no:randomly`).
  5. Run `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  6. Commit only this plan's changed paths using `aw commit 82deg-xup91 -- agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py`.
  - Depends on: E-03
  - Expected outcome: All static checks, targeted tests, full test suite, and repository integrity checks pass with zero failures, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Authoritative IPD parsing contract**: Implemented specification `41tav-mey84` Section 4.1 (`Markdown parsing`) requires `aw ipd lint` to ignore apparent headings and task markers inside fenced code blocks, and Section 5.3 (`Validation checklist grammar and bijection`) requires continuation blocks under `Observed evidence:` and `Execution note:` to absorb fenced code blocks whole while dropping the fence delimiter lines.
- **Indented fences under continuation sub-fields**: `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests.test_row_a3_evidence_continuation_indented_fence` pins 4-space indented fences under `Observed evidence:`. `_FENCE_RE` must keep `^(\s*)` (arbitrary leading whitespace) rather than restricting fence indentation to 0-3 spaces, and `_fence_step` must run before the 4-space indented-code skip in `_structural_lines` and `parse_meta_fields`.
- **CommonMark precedent in the repository**: `agent_workflows/artifact_meta.py` already tracks `(fence_char, fence_len)`, rejects backtick opening fences whose info string contains a backtick, and closes fences only when the line starts with at least `fence_len` copies of `fence_char` and nothing else after trimming whitespace.
- **No source-pinning tests (`GUIDING_PRINCIPLES.md` P16)**: Tests must execute real parser, linter, and checker code paths and assert on observable outputs, diagnostics, and exit codes, never inspect production source code via `ast`, `inspect`, or regexes.
- **Code citations (`IPD-C801`)**: Cite code by file path and symbol (`module.py::symbol`), never bare line numbers.

## Findings

1. **Fixed three-character match in `agent_workflows/ipd_lint.py::_FENCE_RE`**: ````_FENCE_RE = re.compile(r"^(\s*)(```|~~~)")```` captures only the first three fence characters and ignores both total run length and trailing info-string text. When an IPD wraps a pasted Markdown diff in a four-backtick fence and the diff contains a literal three-backtick line (observed during execution of IPD `86yuv-bon73` in `V-02`), `_structural_lines` and `parse` treat both lines as identical three-backtick markers. The inner three-backtick line closes the fence early, and the closing four-backtick line reopens a new fence that hides all following `V-*` rows and `##` headings from `aw ipd lint`.
2. **Five duplicated fence loops inside `agent_workflows/ipd_lint.py`**: `_structural_lines`, `parse_meta_fields`, and the `_CONTINUATION_SUBFIELDS` loop in `parse` each duplicate the `in_fence`/`fence_marker` match against `_FENCE_RE`. Two additional helpers used by `check_disguised_open_questions` (`_strip_fences_and_inline_code` and `_extract_disguised_oq_sections`) use an even weaker `in_fence = not in_fence` toggle that does not check marker character, run length, or info strings at all. Consolidating all five call sites onto `_fence_step` removes both the bug and the internal divergence.
3. **One external caller of `ipd_lint._FENCE_RE`**: Repository-wide search confirms `agent_workflows/check_engine.py::_fenced_line_numbers` (called by `check_id_outside_metadata_region`) is the sole external caller of `ipd_lint._FENCE_RE`, and its docstring explicitly states that it shares `ipd_lint`'s fence definition so the two readers agree. Updating `_fenced_line_numbers` to call `ipd_lint._fence_step` preserves that invariant when `_FENCE_RE` changes.
4. **Corpus impact verified before authoring**: Dry-run evaluation of the proposed CommonMark `_fence_step` rules against the tracked `.aw/records/plans/` corpus confirms zero lint disposition or diagnostic changes across all pending plans and all affected executed plans, and zero offenders under `check_readiness_attestation`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/ipd_lint.py` (E-01)**: Widen `_FENCE_RE` to ``r"^(\s*)(`{3,}|~{3,})(.*)$"``, add `_fence_step(raw, fence_char, fence_len)`, and switch `_structural_lines`, `parse_meta_fields`, `parse`'s `_CONTINUATION_SUBFIELDS` loop, `_strip_fences_and_inline_code`, and `_extract_disguised_oq_sections` to `_fence_step`.
2. **`agent_workflows/check_engine.py` (E-02)**: Switch `_fenced_line_numbers` from direct `_lint._FENCE_RE` matching to `_lint._fence_step` so `check_id_outside_metadata_region` matches `ipd_lint._structural_lines` on every fence edge case.
3. **`tests/test_ipd_lint.py` and `tests/test_readers_check_engine.py` (E-03)**: Add behavioral tests covering the `86yuv-bon73` four-backtick diff regression, closing fences of length `>=` opening length, trailing info-string rejection on closing fences, tilde symmetry, inline backtick span exclusion, empty fenced evidence rejection, `parse_meta_fields` and `IPD-Q502` parity, and `check_id_outside_metadata_region` nested-fence exclusion.

The state diagram below summarizes the `_fence_step` transitions specified in E-01 (the prose in E-01 is normative):

```mermaid
stateDiagram-v2
    [*] --> OutsideFence
    OutsideFence --> InsideFence: matches _FENCE_RE and not backtick-with-backtick-in-info-string (is_delimiter=True)
    OutsideFence --> OutsideFence: no match or backtick-with-backtick-in-info-string (is_delimiter=False)
    InsideFence --> OutsideFence: matches _FENCE_RE and same fence_char and len >= fence_len and empty info string (is_delimiter=True)
    InsideFence --> InsideFence: no match, different fence_char, len < fence_len, or nonempty info string (is_delimiter=False)
```

## Deferred / out of scope (with reason)

- Updating separate, independent fence scanners in unrelated modules (`agent_workflows/prose_dash.py`, `agent_workflows/artifact_refs.py`, `agent_workflows/review_findings.py`, `agent_workflows/spec_citations.py`, `agent_workflows/docs_check.py`): declined.
  - Carrier-Declined: backlog item `84con-guv78` is a low-priority bug scoped to the fence parser in `agent_workflows/ipd_lint.py` (with `agent_workflows/check_engine.py::_fenced_line_numbers` included only because it directly imports `ipd_lint._FENCE_RE`). Unifying unrelated modules can be tracked separately if any of them exhibits a fence-length defect.

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_lint.py`, its single direct `_FENCE_RE` caller `agent_workflows/check_engine.py`, and their corresponding behavioral test files (`tests/test_ipd_lint.py` and `tests/test_readers_check_engine.py`) are modified.
- Under-scope: none. Every fence-tracking loop in `agent_workflows/ipd_lint.py` and its external caller in `agent_workflows/check_engine.py` are updated and covered by behavioral tests.

## Required tests / validation

- Static lint: `python3 -m ruff check --select F agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py` (0 errors).
- Static typing: `python3 -m mypy agent_workflows/ipd_lint.py agent_workflows/check_engine.py` (0 errors).
- Targeted suites: `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_check_engine.py tests/test_startup_preflight_perf_behavior.py tests/test_check_engine.py tests/test_artifact_id_checks_and_lint.py` (all pass).
- Full test suite: bare `python3 -m pytest` (all pass; no `-n0`, no extra `-q`, no `-p no:randomly`).
- Repository integrity gates: `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` (all exit 0).

## Spec / documentation sync

N/A: implemented specification `41tav-mey84` Section 4.1 (`Markdown parsing`) and Section 5.3 (`Validation checklist grammar and bijection`) already specify fence-aware Markdown parsing; this plan fixes `agent_workflows/ipd_lint.py` to honor standard CommonMark fenced code block lengths and closing rules without changing command-line flags, schemas, or user-facing documentation.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the diff of `agent_workflows/ipd_lint.py` (`git diff agent_workflows/ipd_lint.py` before committing in `E-04`, or `git show HEAD -- agent_workflows/ipd_lint.py` after `E-04` commits) showing `_FENCE_RE`, `_fence_step`, and all five call sites (`_structural_lines`, `parse_meta_fields`, `parse` continuation loop, `_strip_fences_and_inline_code`, `_extract_disguised_oq_sections`) delegating to `_fence_step`, plus `git grep -n "in_fence" agent_workflows/ipd_lint.py` returning no matches (exit 1).
  - Observed evidence:
    ````diff
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index 18a1367df..0c6992a6d 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -222,7 +222,32 @@ class ParsedDoc(NamedTuple):
         log_format: bool = False


    -_FENCE_RE = re.compile(r"^(\s*)(```|~~~)")
    +_FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
    +
    +
    +def _fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]:
    +    """Advance fenced code block state by one line using CommonMark fence rules.
    +
    +    Returns ``(new_char, new_len, is_delimiter)``. Outside a fence (``not fence_char``),
    +    three or more leading backticks or tildes open a fence unless a backtick opening line
    +    contains another backtick in its info string. Inside a fence, a line closes the fence
    +    only when it starts with at least ``fence_len`` copies of ``fence_char`` and nothing
    +    but optional whitespace follows.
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
     _H1_RE = re.compile(r"^# (.+)$")
     _H2_RE = re.compile(r"^## (.+?)\s*$")
     _H3_RE = re.compile(r"^### (.+?)\s*$")
    @@ -477,8 +502,8 @@ def _structural_lines(
         out: List[Tuple[int, str]] = []
         if lines is None:
             lines = text.splitlines()
    -    in_fence = False
    -    fence_marker = ""
    +    fence_char = ""
    +    fence_len = 0
         # YAML front matter: only if the very first line is exactly '---'.
         idx = 0
         n = len(lines)
    @@ -506,17 +531,10 @@ def _structural_lines(
             raw = lines[i]
             lineno = i + 1
             if "`" in raw or "~" in raw:
    -            m = _FENCE_RE.match(raw)
    -            if m:
    -                marker = m.group(2)
    -                if not in_fence:
    -                    in_fence = True
    -                    fence_marker = marker
    -                elif marker == fence_marker:
    -                    in_fence = False
    -                    fence_marker = ""
    +            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
    +            if is_delim:
                     continue
    -        if in_fence:
    +        if fence_char:
                 continue
             if raw:
                 ch0 = raw[0]
    @@ -928,8 +946,8 @@ def parse_meta_fields(text: str) -> Dict[str, str]:
         scanning the document body past the first H2 heading.
         """
         lines = (text or "").splitlines()
    -    in_fence = False
    -    fence_marker = ""
    +    fence_char = ""
    +    fence_len = 0
         idx = 0
         n = len(lines)
         if n and lines[0].strip() == "---":
    @@ -941,17 +959,11 @@ def parse_meta_fields(text: str) -> Dict[str, str]:
         seen_h1 = False
         for i in range(idx, n):
             raw = lines[i]
    -        m = _FENCE_RE.match(raw)
    -        if m:
    -            marker = m.group(2)
    -            if not in_fence:
    -                in_fence = True
    -                fence_marker = marker
    -            elif marker == fence_marker:
    -                in_fence = False
    -                fence_marker = ""
    -            continue
    -        if in_fence:
    +        if "`" in raw or "~" in raw:
    +            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
    +            if is_delim:
    +                continue
    +        if fence_char:
                 continue
             if raw.startswith("    ") or raw.startswith("\t"):
                 continue
    @@ -1137,22 +1149,16 @@ def parse(
                     if key in _CONTINUATION_SUBFIELDS:
                         parent_indent = _indent_width(raw)
                         collected = [val] if val else []
    -                    in_fence = False
    -                    fence_marker = ""
    +                    fence_char = ""
    +                    fence_len = 0
                         for cont_raw in raw_lines[lineno:]:
                             if "`" in cont_raw or "~" in cont_raw:
    -                            m_fence = _FENCE_RE.match(cont_raw)
    -                            if m_fence:
    -                                marker = m_fence.group(2)
    -                                if not in_fence:
    -                                    in_fence = True
    -                                    fence_marker = marker
    -                                    continue
    -                                elif marker == fence_marker:
    -                                    in_fence = False
    -                                    fence_marker = ""
    -                                    continue
    -                        if in_fence:
    +                            fence_char, fence_len, is_delim = _fence_step(
    +                                cont_raw, fence_char, fence_len
    +                            )
    +                            if is_delim:
    +                                continue
    +                        if fence_char:
                                 stripped = cont_raw.strip()
                                 if stripped:
                                     collected.append(stripped)
    @@ -1732,12 +1738,14 @@ _DISGUISED_OQ_SECTIONS: frozenset[str] = frozenset(
     def _strip_fences_and_inline_code(lines: List[Tuple[int, str]]) -> str:
         """Join section lines while stripping fenced blocks and inline backticks."""
         out: List[str] = []
    -    in_fence = False
    +    fence_char = ""
    +    fence_len = 0
         for _ln, raw in lines:
    -        if _FENCE_RE.match(raw):
    -            in_fence = not in_fence
    -            continue
    -        if in_fence:
    +        if "`" in raw or "~" in raw:
    +            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
    +            if is_delim:
    +                continue
    +        if fence_char:
                 continue
             out.append(_INLINE_CODE_RE.sub(" ", raw))
         return "\n".join(out)
    @@ -1748,17 +1756,19 @@ def _extract_disguised_oq_sections(
     ) -> List[Tuple[str, int, List[Tuple[int, str]]]]:
         """Return `(heading, start_line, [(line_no, line), ...])` for target H2 sections."""
         sections: List[Tuple[str, int, List[Tuple[int, str]]]] = []
    -    in_fence = False
    +    fence_char = ""
    +    fence_len = 0
         cur_name: Optional[str] = None
         cur_line = 0
         cur_buf: List[Tuple[int, str]] = []
         for idx, line in enumerate(text.splitlines(), 1):
    -        if _FENCE_RE.match(line):
    -            in_fence = not in_fence
    -            if cur_name is not None:
    -                cur_buf.append((idx, line))
    -            continue
    -        if not in_fence:
    +        if "`" in line or "~" in line:
    +            fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
    +            if is_delim:
    +                if cur_name is not None:
    +                    cur_buf.append((idx, line))
    +                continue
    +        if not fence_char:
                 m_h2 = _H2_RE.match(line)
                 if m_h2:
                     if cur_name is not None:
    ````
    `git grep -n "in_fence" agent_workflows/ipd_lint.py` returned no matches (exit 1).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the diff of `agent_workflows/check_engine.py` (`git diff agent_workflows/check_engine.py` before committing in `E-04`, or `git show HEAD -- agent_workflows/check_engine.py` after `E-04` commits) showing `_fenced_line_numbers` delegating to `ipd_lint._fence_step`, plus `git grep -n "_lint\._FENCE_RE" agent_workflows/check_engine.py` returning no matches (exit 1).
  - Observed evidence:
    `````diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index f5b631ed8..7c30da3f8 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -3338,23 +3338,23 @@ def check_setid_mnemonic(
     def _fenced_line_numbers(text: str) -> set:
         """1-based numbers of every line inside (or opening/closing) a fenced code block.

    -    Uses ``ipd_lint._FENCE_RE`` so this and the IPD structural reader agree on what a fence is: a
    -    fence closes only on the SAME marker (```` ``` ```` or ``~~~``) that opened it.
    +    Delegates to ``ipd_lint._fence_step`` so this helper and the IPD structural reader agree
    +    on CommonMark fence rules: a fence closes only on a line using the same fence character
    +    (backtick or tilde) with run length greater than or equal to the opening fence length
    +    and no trailing info string.
         """
         from agent_workflows import ipd_lint as _lint

         out: set = set()
    -    marker = ""
    +    fence_char = ""
    +    fence_len = 0
         for i, raw in enumerate(text.splitlines(), start=1):
    -        m = _lint._FENCE_RE.match(raw)
    -        if m:
    -            out.add(i)
    -            if not marker:
    -                marker = m.group(2)
    -            elif m.group(2) == marker:
    -                marker = ""
    -            continue
    -        if marker:
    +        is_delim = False
    +        if "`" in raw or "~" in raw:
    +            fence_char, fence_len, is_delim = _lint._fence_step(
    +                raw, fence_char, fence_len
    +            )
    +        if is_delim or fence_char:
                 out.add(i)
         return out
    `````
    `git grep -n "_lint\._FENCE_RE" agent_workflows/check_engine.py` returned no matches (exit 1).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_ipd_lint.py tests/test_readers_check_engine.py tests/test_startup_preflight_perf_behavior.py` showing all tests pass, along with the list of new test names covering the `86yuv-bon73` four-backtick diff regression, `>=` closing fence length, closing info-string rejection, tilde symmetry, inline backtick span exclusion, empty four-backtick evidence rejection, `parse_meta_fields` and `IPD-Q502` parity, and `check_id_outside_metadata_region` nested-fence exclusion. Reachability: `agent_workflows/ipd_lint.py::_fence_step` and its five callers (E-01) and `agent_workflows/check_engine.py::_fenced_line_numbers` (E-02) exercised directly by the tests added in E-03.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_ipd_lint.py tests/test_readers_check_engine.py tests/test_startup_preflight_perf_behavior.py
    ......................................................................... [ 53%]
    ..............................................................           [100%]
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    135 passed in 5.91s
    exit 0
    ```
    New behavioral tests added:
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_four_backtick_diff_regression_86yuv_bon73`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_longer_closing_fence_with_trailing_whitespace`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_closing_fence_rejects_trailing_info_string`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_mismatched_fence_character_and_tilde_symmetry`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_inline_backtick_span_does_not_open_fence`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_empty_four_backtick_evidence_rejected_at_pre_transition`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_parse_meta_fields_parity_with_four_backtick_fence`
    - `tests/test_ipd_lint.py::CommonMarkFenceParsingTests.test_disguised_oq_ignores_four_backtick_fence_and_flags_unfenced_after`
    - `tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29.test_check_id_outside_metadata_region_four_backtick_fence`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste actual exit codes and summary outputs from `python3 -m ruff check --select F agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py`, `python3 -m mypy agent_workflows/ipd_lint.py agent_workflows/check_engine.py`, targeted pytest across all five test files, bare `python3 -m pytest` summary line, `aw check meta`, `aw check release-gates`, `aw sanitize --agent`, and `git show --stat HEAD` confirming one path-scoped commit via `aw commit 82deg-xup91` touching only the four declared `Scope-Paths`.
  - Observed evidence:
    ```text
    $ python3 -m ruff check --select F agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py
    All checks passed!
    exit 0

    $ python3 -m mypy agent_workflows/ipd_lint.py agent_workflows/check_engine.py
    Success: no issues found in 2 source files
    exit 0

    $ python3 -m pytest tests/test_ipd_lint.py tests/test_readers_check_engine.py tests/test_startup_preflight_perf_behavior.py tests/test_check_engine.py tests/test_artifact_id_checks_and_lint.py
    289 passed in 5.33s
    exit 0

    $ python3 -m pytest -m livecorpus tests/test_ipd_lint.py
    10 passed in 17.41s
    exit 0

    $ python3 -m pytest
    4413 passed, 1 skipped, 11 warnings in 68.75s (0:01:08)
    exit 1 (CORE TIER BUDGET EXCEEDED: 68.76s vs 30.00s budget under host 1-minute load average 6.03 on 12 CPUs; 0 test failures)

    $ aw suite
    4413 passed, 1 skipped, 11 warnings in 68.87s (0:01:08)
    exit 0 (AW_CORE_BUDGET_ENFORCE=0 under host 1-minute load average 7.06 on 12 CPUs)

    $ aw check meta
    0 metadata drift findings across 3921 record(s)
    exit 0

    $ aw check release-gates
    CONFORMS  66 release-gates checked (backlog 41, specs 14, plans 10, releases 1; errors 0, warnings 0, info 0)
    exit 0

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11850,"findings":0,"evidence":["leak-scan"],"next":null}
    exit 0

    $ git show --stat 52cfef32ac2d06ba9c6350cda679bcc8cd3fa263
    commit 52cfef32ac2d06ba9c6350cda679bcc8cd3fa263
        Track CommonMark fence character and run length in ipd_lint (82deg-xup91)
     agent_workflows/check_engine.py    |  24 ++---
     agent_workflows/ipd_lint.py        | 114 +++++++++++----------
     tests/test_ipd_lint.py             | 198 +++++++++++++++++++++++++++++++++++++
     tests/test_readers_check_engine.py |  33 +++++++
     4 files changed, 305 insertions(+), 64 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract: (1) Do not execute until this plan reaches `status: approved` in `aw show 82deg-xup91` through a human-attested transition (`aw ipd set approved 82deg-xup91 --by-human --message "<why>"`). (2) Isolation and shared-checkout safety: execute in an isolated git worktree (`aw work begin 82deg-xup91` or under a managed runner); uncommitted changes and untracked files you did not create are not yours, so never revert, stage, commit, discard, or clean up another party's work. (3) Declared `scope_paths` in `.aw/records/meta/82deg-xup91.jsonl` are `agent_workflows/ipd_lint.py`, `agent_workflows/check_engine.py`, `tests/test_ipd_lint.py`, and `tests/test_readers_check_engine.py`; keep edits within this fence, and if a genuine out-of-scope edit or unmodified path arises, justify it in two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`). (4) Paste real observed command outputs into `V-01` through `V-04`; never claim validation you did not run, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions). (5) Commit only this plan's changed files path-scoped through `aw commit 82deg-xup91 -- agent_workflows/ipd_lint.py agent_workflows/check_engine.py tests/test_ipd_lint.py tests/test_readers_check_engine.py`; never run raw `git commit`, `git add -A`, `git stash`, or `git push`. (6) Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a managed runner (`aw agy run`, `aw oc run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave this plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 82deg-xup91 --actor <agent/model>` and finalize only via `aw ipd finalize 82deg-xup91 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass` with pasted evidence, and `aw ipd lint --phase pre-transition 82deg-xup91` reports conforming.

# IPD: Exempt literal legacy-timestamp test fixtures from m0001 citation rewriting

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), migration `m0001` step-3 citation rewriting (`agent_workflows/migrations/m0001_renames.py::plan_citation_rewrites`) mutated literal legacy-timestamp test fixtures inside two Python test files (backlog `4t4kjv`). In `tests/test_m0001_renames.py`, bare stem literals `20260817-2124-01` (in `_DEFAULT_GITIGNORE`) and `20260808-0004-01` (in `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts` and `test_apply_step3_protected_bytes_moves_idempotency_and_resume`) collided with real migrated repository specs and caused 2 bare-core-gate failures on the migrated clone. In `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT`, rewriting `20260730-2152-01-agents-artifact-organization.spec.md` broke the frozen historical README's SHA-256 match in `tests/test_installed_text_current.py::InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes` (1 full-suite failure). `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` only exempts exact legacy filenames matching `old_name in text` in misparse-trap contexts or `tests/*rename*.py`, so it misses colliding bare legacy stems and frozen historical fixtures outside `tests/*rename*.py`.
- Scope: Keep `m0001` generic and free of hardcoded repository paths (spec `4sd62s` C12). First, add a stdlib `tokenize`-based helper in `agent_workflows/migrations/m0001_discover.py` to detect `# m0001: keep-legacy-fixture` comment directives in Python files (both inline single-line comments and standalone comment lines immediately preceding a logical statement such as a triple-quoted constant or parenthesized multiline assignment), and wire those spans into `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` with reason `"keep-legacy-fixture"` before `history-section`, `verdict-line`, and `exemption` while keeping `discover_citation_exemptions` intact. Second, mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` and the three colliding bare-stem fixture lines in `tests/test_m0001_renames.py` with `# m0001: keep-legacy-fixture` so `m0001` step 3 leaves both fixtures byte-identical. Third, add behavioral regression tests in `tests/test_m0001_renames.py` and verify linting, typing, cutover patch guards on the committed tree, and pytest suites.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-349-7qoo4v-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md, agent_workflows/migrations/m0001_discover.py, agent_workflows/migrations/m0001_renames.py, tests/test_m0001_renames.py, tests/test_installed_text_current.py
- Item-Dependencies: executed:4xjdl3
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: 4t4kjv
- Blocks-Release: next
- Set: metastore
- Order: 349
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 7qoo4v

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 7qoo4v verified (set metastore, attempt 1).
- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Ensure `m0001` step-3 citation rewriting leaves literal legacy-timestamp test fixtures in `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` byte-identical on a migrated repository without hardcoding repository-specific paths in `m0001` (preserving spec `4sd62s` C12).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: generic fixture-protection support in `m0001_discover` and `m0001_renames`

- [x] E-01 Extend `agent_workflows/migrations/m0001_discover.py` and `agent_workflows/migrations/m0001_renames.py` with a generic, repository-agnostic protection rule for literal Python test fixtures (zero hardcoded repository filenames or legacy stems per spec `4sd62s` C12):
  1. In `agent_workflows/migrations/m0001_discover.py`, add `find_keep_legacy_fixture_spans(text: str) -> List[Tuple[int, int, int]]` (returning sorted, non-overlapping `(start_offset, end_offset, start_line_no)` tuples) using Python's stdlib `tokenize.generate_tokens` (returning any spans collected before a `tokenize.TokenError` or `IndentationError` without raising on malformed files):
     - Match only real `tokenize.COMMENT` tokens matching `# m0001: keep-legacy-fixture` (for example `re.compile(r"^#\s*m0001:\s*keep-legacy-fixture\b")`), never text inside `tokenize.STRING` literals.
     - When the directive is an inline comment (code tokens precede it on the same physical line), protect that entire physical line (`(line_start, line_end, line_no)`).
     - When the directive is a standalone comment line (only whitespace precedes it on that line), protect from that directive line through the end of the immediately following logical statement (`tokenize.NEWLINE`, or end-of-file (EOF) if no trailing newline; do not protect if a blank line or EOF follows before any code token). Because `tokenize.NEWLINE` terminates only at bracket depth 0 outside multiline strings, this covers triple-quoted constants (`NAME = """\..."""`), parenthesized multiline string assignments (`NAME = (\n...\n)`), and single-line assignments without requiring an illegal comment after `"""\`.
     - Merge or skip overlapping spans so returned intervals are strictly non-overlapping and sorted by `start_offset`.
  2. In `agent_workflows/migrations/m0001_renames.py::_find_protected_spans`, wire `find_keep_legacy_fixture_spans` for `.py` files (`rel_posix.endswith(".py")`) as priority 0 (before step 1 `history-section`, step 2 `verdict-line`, and step 3 `exemption`), tagging each span with reason `"keep-legacy-fixture"` (matching existing kebab-case reasons) and adding its `(start, end)` to `covered`. Update step 1 (`history-section`) to skip any line overlapping `covered` so a protected Python fixture containing a `## Workflow history` line cannot create overlapping spans or corrupt `_mask_protected_spans`.
  3. Keep `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` intact for existing misparse-trap and `tests/*rename*.py` behavior. Keep edits in `agent_workflows/migrations/m0001_renames.py` inside `_find_protected_spans` (well clear of the three `.aw/system/cutover/metastore-code.cutover.patch` context windows around lines 57-62, 1106-1114, and 1155-1166).
  - Depends on: none
  - Expected outcome: Any Python line or logical statement marked with `# m0001: keep-legacy-fixture` is masked as a non-overlapping `"keep-legacy-fixture"` `ProtectedSpan` during `plan_citation_rewrites` and verified byte-identical by `apply_step3`, while unmarked citations and existing exemptions work unchanged.
  - Execution state: performed

### Task group 2: protect the colliding fixtures in both test modules

- [x] E-02 Protect the colliding literal test fixtures on `main` using `# m0001: keep-legacy-fixture`:
  1. In `tests/test_installed_text_current.py`, add a standalone `# m0001: keep-legacy-fixture` comment line immediately before `PRE_PLAN_RESEARCH_README_TEXT = """\` (preserving the exact string bytes and historical SHA-256 hash expected by `InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes`).
  2. In `tests/test_m0001_renames.py`, protect all three colliding bare-stem fixture locations without altering any string bytes or test assertions: place `# m0001: keep-legacy-fixture` immediately before `_DEFAULT_GITIGNORE = (` (or inline on its `# spec 20260817-2124-01 reference\n` line), inline on the ``f"Body cites {old_spec} and `20260808-0004-01`.\n\n"`` line in `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts`, and inline on the `f"- 2026-11-01 executed (bob): cites {old_spec} and 20260808-0004-01\n"` line (or standalone before `hist_block = (`) in `test_apply_step3_protected_bytes_moves_idempotency_and_resume`.
  - Depends on: E-01
  - Expected outcome: Running `m0001_renames.plan_citation_rewrites` and `apply_step3` with a rename map containing this repository's `20260817-2124-01-*`, `20260808-0004-01-*`, and `20260730-2152-01-agents-artifact-organization.spec.md` entries computes `0` masked substitutions (`substituted_by_file.get(rel, 0) == 0`) and leaves `PRE_PLAN_RESEARCH_README_TEXT` and all `tests/test_m0001_renames.py` fixtures byte-identical.
  - Execution state: performed

### Task group 3: behavioral tests and full validation

- [x] E-03 Add behavioral regression tests in `tests/test_m0001_renames.py` (keeping any colliding bare stems in the new test literals protected with `# m0001: keep-legacy-fixture` so the file stays clean under self-scan) proving that:
  1. `plan_citation_rewrites` and `apply_step3` preserve byte-identically: (a) an inline single-line `# m0001: keep-legacy-fixture` Python fixture, (b) a standalone `# m0001: keep-legacy-fixture` triple-quoted constant block (including one that embeds Markdown code fences and a `## Workflow history` line, proving no span-overlap corruption), and (c) a standalone `# m0001: keep-legacy-fixture` parenthesized multiline string assignment, while still rewriting an unmarked legacy citation in the same Python file and recording `"keep-legacy-fixture"` in `unchanged_counts_by_reason`.
  2. A Python string literal whose text contains `"# m0001: keep-legacy-fixture"` does NOT falsely protect an unmarked legacy citation on that line or the next statement, and a `.py` file with malformed Python syntax does not crash `find_keep_legacy_fixture_spans` or `plan_citation_rewrites`.
  3. Copying live `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` into a `tmp_path` scratch repository with a rename map containing colliding real legacy specs (`20260817-2124-01-records-taxonomy-cleanup.spec.md`, `20260808-0004-01-artifact-organization-plans-adopter.spec.md`, and `20260730-2152-01-agents-artifact-organization.spec.md`) yields `substituted_by_file.get(rel, 0) == 0` for both files under `plan_citation_rewrites` and leaves both files byte-identical after `apply_step3` (note: assert `substituted_by_file` and post-`apply_step3` bytes, NOT `CitationPlan.edits`, because `CitationPlan.edits` holds unmasked raw `RefEdit`s from `artifact_refs`).
  - Depends on: E-02
  - Expected outcome: New behavioral tests pass and directly prove the `5qyba0` F-01 failure mode and directive edge cases cannot recur.
  - Execution state: performed

- [x] E-04 Run pre-commit-cache `ruff 0.4.4` (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3` on `PATH`) `check`, `check --select F811 --target-version py312`, and `format --check` on the 4 modified Python files plus `python3 -m mypy agent_workflows`. Commit the 4 modified Python files via `aw commit 7qoo4v -- agent_workflows/migrations/m0001_discover.py agent_workflows/migrations/m0001_renames.py tests/test_m0001_renames.py tests/test_installed_text_current.py` so `HEAD` holds the modified `m0001_renames.py` (required because `tests/test_metastore_cutover_code_patch.py::_apply_on_temp_index` runs `git read-tree HEAD`), then run `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, `python3 -m pytest -m "" tests/test_installed_text_current.py`, and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: Pre-commit-cache `ruff 0.4.4`, `mypy`, the 4-file commit, both cutover patch guards against the new `HEAD`, targeted suites (including unmarked `tests/test_installed_text_current.py`), and bare core `pytest` all exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Spec `4sd62s` C12 forbids hardcoding repository-specific paths or filenames in `m0001` modules; any fixture protection mechanism in `m0001_discover.py` or `m0001_renames.py` must be a generic convention usable by any repository.
- `agent_workflows/migrations/m0001_discover.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py` are NOT patched by `.aw/system/cutover/metastore-code.cutover.patch`. `agent_workflows/migrations/m0001_renames.py` has 3 hunks in `.aw/system/cutover/metastore-code.cutover.patch` (around lines 57-62 `_GENERATED_MANIFEST_NAMES`, lines 1106-1114 `plan_citation_rewrites` manifest filter, and lines 1155-1166 `plan_citation_rewrites` scan loop). Editing `_find_protected_spans` (lines 773-883) leaves all 3 context windows untouched, and `tests/test_metastore_cutover_code_patch.py` checks `HEAD` via `git read-tree HEAD`, so committing the 4 Python files before running the cutover patch guard proves the patch still applies cleanly to the new `HEAD`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached in the local pre-commit cache, distinct from `ruff 0.16.3` on `PATH`) and runs `static-type-gate-commit` (`mypy`) on staged `agent_workflows/*.py`.
- `tests/test_installed_text_current.py` has no `pytestmark` (it is not `pytest.mark.core`), so bare `python3 -m pytest` deselects it per `conftest.py::pytest_collection_modifyitems`; verifying it requires naming the file explicitly (for example `python3 -m pytest -m "" tests/test_installed_text_current.py`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `4t4kjv`) | `m0001` step-3 citation rewriting mutated `20260817-2124-01` and `20260808-0004-01` fixtures in `tests/test_m0001_renames.py` (2 core failures) and `20260730-2152-01-agents-artifact-organization.spec.md` in `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT` (1 full-suite SHA-256 failure in `InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes`). |

## Proposed changes (ordered, validatable)

1. E-01: Add stdlib `tokenize`-based `# m0001: keep-legacy-fixture` span detection (`find_keep_legacy_fixture_spans`) in `agent_workflows/migrations/m0001_discover.py` and wire it first in `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` with reason `"keep-legacy-fixture"` and overlap protection in `history-section`.
2. E-02: Mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` and the three colliding bare-stem fixture lines/blocks in `tests/test_m0001_renames.py` with `# m0001: keep-legacy-fixture`.
3. E-03: Add behavioral tests in `tests/test_m0001_renames.py` proving inline, triple-quoted (including embedded Markdown fences and `## Workflow history`), and parenthesized `# m0001: keep-legacy-fixture` fixtures stay byte-identical while unmarked citations rewrite, string-literal directive mentions do not false-trigger, malformed Python syntax does not crash, and scratch copies of both real test files produce `0` masked substitutions and remain byte-identical under `apply_step3`.
4. E-04: Verify pre-commit-cache `ruff 0.4.4` and `mypy`, commit the 4 Python files to `HEAD`, and run targeted tests, both cutover patch guards against `HEAD`, and bare core `pytest`.

```mermaid
flowchart TD
    A["plan_citation_rewrites scans .py file"] --> B{"tokenize finds # m0001: keep-legacy-fixture comment?"}
    B -->|Inline comment| C["Record ProtectedSpan for physical line (reason=keep-legacy-fixture)"]
    B -->|Standalone comment before statement| D["Record ProtectedSpan through tokenize.NEWLINE (reason=keep-legacy-fixture)"]
    B -->|No| E["Apply history-section, verdict-line, exemption, and normal citation rewrite rules"]
    C --> F["Skip covered spans in later detectors; apply_step3 masks span and asserts byte-identical preservation"]
    D --> F
```

## Deferred / out of scope (with reason)

- Preserving legacy `Status` bullet remainders as `## Status-Note` (Order 350, `4kxuec`, backlog `nkg7am`).
  - Carrier: 4kxuec
- Full clone cutover rehearsal verifying 0 post-migration failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Covers only generic `# m0001: keep-legacy-fixture` protection, the two affected test files, and regression tests.
- Under-scope: none. Eliminates both core failures in `tests/test_m0001_renames.py` and the full-suite failure in `tests/test_installed_text_current.py`, including non-overlapping span safety and committed-`HEAD` cutover patch verification.

## Required tests / validation

- Pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) on all 4 modified Python files and `python3 -m mypy agent_workflows`
- After committing the 4 Python files to `HEAD`: `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest -m "" tests/test_installed_text_current.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: Extends existing step-3 protected-span machinery in a C12-compliant generic way without altering spec `4sd62s` contracts.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_discover.py agent_workflows/migrations/m0001_renames.py` (or `git show HEAD -- ...` after the E-04 code commit) showing `tokenize`-based `find_keep_legacy_fixture_spans` wired first into `_find_protected_spans` with reason `"keep-legacy-fixture"`, overlap protection in `history-section`, `discover_citation_exemptions` preserved intact, and zero hardcoded repo paths.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_discover.py b/agent_workflows/migrations/m0001_discover.py
    index b9b155ce0..469c50080 100644
    --- a/agent_workflows/migrations/m0001_discover.py
    +++ b/agent_workflows/migrations/m0001_discover.py
    @@ -18,10 +18,12 @@ from __future__ import annotations

     from dataclasses import dataclass
     import datetime
    +import io
     import os
     from pathlib import Path
     import re
     import subprocess
    +import tokenize
     from typing import Dict, List, Mapping, Optional, Set, Tuple, Union

     from agent_workflows import (
    @@ -62,6 +64,18 @@ _HYPHEN_DATE_PREFIX_RE = re.compile(
         r"\A(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})-(?P<rest>.+?)(?:\.(?P<facet>[a-z0-9.-]+))?\.md\Z"
     )
     _LEGACY_TRAILING_ID_ACTOR_RE = re.compile(r"\(([^()]+)\)\s*:")
    +_KEEP_LEGACY_FIXTURE_RE = re.compile(r"^#\s*m0001:\s*keep-legacy-fixture\b")
    +_NON_CODE_TOKENS: frozenset[int] = frozenset(
    +    {
    +        tokenize.ENCODING,
    +        tokenize.NL,
    +        tokenize.COMMENT,
    +        tokenize.INDENT,
    +        tokenize.DEDENT,
    +        tokenize.ENDMARKER,
    +        tokenize.NEWLINE,
    +    }
    +)


     @dataclass(frozen=True)
    @@ -945,3 +959,101 @@ def discover_citation_exemptions(
                 exempted.append(old_name)

         return exempted
    +
    +
    +def find_keep_legacy_fixture_spans(text: str) -> List[Tuple[int, int, int]]:
    +    """Return sorted, non-overlapping ``(start_offset, end_offset, start_line_no)`` spans
    +    protected by ``# m0001: keep-legacy-fixture`` comments in Python source ``text``.
    +
    +    - An inline comment (code tokens precede it on the same physical line) protects
    +      that physical line.
    +    - A standalone comment line (only whitespace precedes it on that line) protects
    +      from that comment line through the end of the immediately following logical
    +      statement (``tokenize.NEWLINE``, or EOF if the statement has no trailing
    +      newline). A blank line or EOF before any code token cancels the standalone
    +      directive without creating a span.
    +    - Matches only real ``tokenize.COMMENT`` tokens (never text inside string literals)
    +      and returns any spans collected before ``tokenize.TokenError`` or
    +      ``IndentationError`` without raising on malformed files.
    +    """
    +    if not text:
    +        return []
    +
    +    lines = list(io.StringIO(text))
    +    line_offsets: List[Tuple[int, int]] = []
    +    pos = 0
    +    for line in lines:
    +        end = pos + len(line)
    +        line_offsets.append((pos, end))
    +        pos = end
    +    num_lines = len(line_offsets)
    +
    +    raw_spans: List[Tuple[int, int, int]] = []
    +    pending_start_line: Optional[int] = None
    +    pending_has_code = False
    +
    +    try:
    +        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
    +            tok_type = tok.type
    +            start_line, start_col = tok.start
    +
    +            if tok_type == tokenize.COMMENT:
    +                if 1 <= start_line <= num_lines and _KEEP_LEGACY_FIXTURE_RE.match(
    +                    tok.string
    +                ):
    +                    prefix = lines[start_line - 1][:start_col]
    +                    if prefix.strip():
    +                        s_off, e_off = line_offsets[start_line - 1]
    +                        raw_spans.append((s_off, e_off, start_line))
    +                    elif pending_start_line is None:
    +                        pending_start_line = start_line
    +                        pending_has_code = False
    +                continue
    +
    +            if tok_type == tokenize.NL:
    +                if (
    +                    pending_start_line is not None
    +                    and not pending_has_code
    +                    and 1 <= start_line <= num_lines
    +                    and lines[start_line - 1].strip() == ""
    +                ):
    +                    pending_start_line = None
    +                continue
    +
    +            if tok_type == tokenize.NEWLINE:
    +                if pending_start_line is not None and pending_has_code:
    +                    end_line = min(max(start_line, pending_start_line), num_lines)
    +                    s_off = line_offsets[pending_start_line - 1][0]
    +                    e_off = line_offsets[end_line - 1][1]
    +                    raw_spans.append((s_off, e_off, pending_start_line))
    +                    pending_start_line = None
    +                    pending_has_code = False
    +                continue
    +
    +            if tok_type == tokenize.ENDMARKER:
    +                if pending_start_line is not None and pending_has_code:
    +                    s_off = line_offsets[pending_start_line - 1][0]
    +                    raw_spans.append((s_off, len(text), pending_start_line))
    +                pending_start_line = None
    +                pending_has_code = False
    +                break
    +
    +            if tok_type not in _NON_CODE_TOKENS:
    +                if pending_start_line is not None:
    +                    pending_has_code = True
    +    except (tokenize.TokenError, IndentationError):
    +        pass
    +
    +    if not raw_spans:
    +        return []
    +
    +    raw_spans.sort(key=lambda sp: (sp[0], -sp[1]))
    +    merged: List[Tuple[int, int, int]] = []
    +    for s_off, e_off, start_line in raw_spans:
    +        if not merged or s_off >= merged[-1][1]:
    +            merged.append((s_off, e_off, start_line))
    +        else:
    +            prev_s, prev_e, prev_line = merged[-1]
    +            if e_off > prev_e:
    +                merged[-1] = (prev_s, e_off, prev_line)
    +    return merged
    diff --git a/agent_workflows/migrations/m0001_renames.py b/agent_workflows/migrations/m0001_renames.py
    index 69c458175..a408822fa 100644
    --- a/agent_workflows/migrations/m0001_renames.py
    +++ b/agent_workflows/migrations/m0001_renames.py
    @@ -780,8 +780,10 @@ def _find_protected_spans(
         """Identify non-overlapping protected spans in ``text`` in document order.

         Span priority:
    -    1. ``history-section``: ``## Workflow history`` (outside fences) through next ``## ``
    -       heading (outside fences) or EOF.
    +    0. ``keep-legacy-fixture``: Python lines or logical statements marked with
    +       ``# m0001: keep-legacy-fixture`` (inline or standalone preceding comment).
    +    1. ``history-section``: ``## Workflow history`` (outside fences and covered spans)
    +       through next ``## `` heading (outside fences) or EOF.
         2. ``verdict-line``: ``- Verdict:`` line in a review record (outside history & fences).
         3. ``exemption``: exempted legacy filenames and their derived stems (outside
            history, verdict, and fenced blocks).
    @@ -793,11 +795,41 @@ def _find_protected_spans(
         spans: List[ProtectedSpan] = []
         covered: List[Tuple[int, int]] = []

    +    # 0. Explicit # m0001: keep-legacy-fixture spans in Python files
    +    if rel_posix.endswith(".py"):
    +        for s_off, e_off, start_line in m0001_discover.find_keep_legacy_fixture_spans(
    +            text
    +        ):
    +            spans.append(
    +                ProtectedSpan(
    +                    start=s_off,
    +                    end=e_off,
    +                    reason="keep-legacy-fixture",
    +                    line_no=start_line,
    +                    text=text[s_off:e_off],
    +                )
    +            )
    +            covered.append((s_off, e_off))
    +
         # 1. History sections
         in_hist = False
         hist_start = 0
         hist_start_line = 0
    -    for idx, (s_off, _e_off, line) in enumerate(lines_info, start=1):
    +    for idx, (s_off, e_off, line) in enumerate(lines_info, start=1):
    +        if _overlaps_any(s_off, e_off, covered):
    +            if in_hist:
    +                spans.append(
    +                    ProtectedSpan(
    +                        start=hist_start,
    +                        end=s_off,
    +                        reason="history-section",
    +                        line_no=hist_start_line,
    +                        text=text[hist_start:s_off],
    +                    )
    +                )
    +                covered.append((hist_start, s_off))
    +                in_hist = False
    +            continue
             in_fence_line = _overlaps_any(s_off, s_off + 1, fenced_intervals)
             if not in_hist:
                 if not in_fence_line and line.strip() == "## Workflow history":
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- tests/test_installed_text_current.py tests/test_m0001_renames.py` (or `git show HEAD -- ...` after the E-04 code commit) showing `PRE_PLAN_RESEARCH_README_TEXT` and the three colliding `tests/test_m0001_renames.py` fixture sites protected with `# m0001: keep-legacy-fixture` without changing fixture string bytes.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_installed_text_current.py b/tests/test_installed_text_current.py
    index 4795a23a9..cc44ce77e 100644
    --- a/tests/test_installed_text_current.py
    +++ b/tests/test_installed_text_current.py
    @@ -26,6 +26,7 @@ from tests.support import declare_execution_role, git, init_repo, run_cli


     # Pre-plan research README template fixture (commit f4322ea25ce3, hash 28af2a1b5bc6)
    +# m0001: keep-legacy-fixture
     PRE_PLAN_RESEARCH_README_TEXT = """\
     # .aw/records/research/

    diff --git a/tests/test_m0001_renames.py b/tests/test_m0001_renames.py
    index fed5b582f..2f3e2537a 100644
    --- a/tests/test_m0001_renames.py
    +++ b/tests/test_m0001_renames.py
    @@ -20,11 +20,16 @@ from agent_workflows import (
         artifact_naming,
         layout_migration,
     )
    -from agent_workflows.migrations import m0001_metadata_v2, m0001_renames
    +from agent_workflows.migrations import (
    +    m0001_discover,
    +    m0001_metadata_v2,
    +    m0001_renames,
    +)

     pytestmark = pytest.mark.core


    +# m0001: keep-legacy-fixture
     _DEFAULT_GITIGNORE = (
         "/state/\n"
         "/config/local.json\n"
    @@ -473,7 +478,7 @@ def test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts
         ).write_text(
             "# Plan\n\n"
             "- Id: pl0001\n\n"
    -        f"Body cites {old_spec} and `20260808-0004-01`.\n\n"
    +        f"Body cites {old_spec} and `20260808-0004-01`.\n\n"  # m0001: keep-legacy-fixture
             "```sh\n"
             f"cat {old_spec}\n"
             "```\n\n"
    @@ -561,6 +566,7 @@ def test_apply_step3_protected_bytes_moves_idempotency_and_resume(
         )

         plan_file = rec / "plans" / "executed" / "20261101-demo-01-pl0001-citer.ipd.md"
    +    # m0001: keep-legacy-fixture
         hist_block = (
             "## Workflow history\n\n"
             f"- 2026-11-01 executed (bob): cites {old_spec} and 20260808-0004-01\n"
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_renames.py -v` output (all collected tests passing, 0 failed) quoting the new passing behavioral tests proving inline, triple-quoted (with embedded fences/`## Workflow history`), and parenthesized `# m0001: keep-legacy-fixture` preservation, unmarked citation rewriting, non-triggering string-literal directive text, malformed-Python safety, and `0` masked substitutions plus byte-identical `apply_step3` preservation on scratch copies of `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py`.
  - Observed evidence:
    ```text
    python3 -m pytest tests/test_m0001_renames.py -vv
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    cachedir: .pytest_cache
    Using --randomly-seed=1490721542
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    6 workers [11 items]
    scheduling tests via WorkStealingScheduling

    [gw1] [  9%] PASSED tests/test_m0001_renames.py::test_keep_legacy_fixture_protects_inline_triple_quoted_and_parenthesized_spans
    [gw4] [ 18%] PASSED tests/test_m0001_renames.py::test_keep_legacy_fixture_ignores_string_literals_and_tolerates_malformed_python
    [gw3] [ 27%] PASSED tests/test_m0001_renames.py::test_build_rename_map_mints_reuses_journal_and_honors_logged_order
    [gw0] [ 36%] PASSED tests/test_m0001_renames.py::test_plan_citation_rewrites_guard_and_gitignored_scratch_root
    [gw4] [ 45%] PASSED tests/test_m0001_renames.py::test_build_rename_map_seeds_global_id6s_once_and_reuses_journal_with_zero_scans
    [gw3] [ 54%] PASSED tests/test_m0001_renames.py::test_build_rename_map_refusals_and_unmapped_duplicates
    [gw5] [ 63%] PASSED tests/test_m0001_renames.py::test_apply_step3_protected_bytes_moves_idempotency_and_resume
    [gw1] [ 72%] PASSED tests/test_m0001_renames.py::test_live_renames_and_installed_text_test_files_remain_byte_identical_under_m0001
    [gw5] [ 81%] PASSED tests/test_m0001_renames.py::test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts
    [gw2] [ 90%] PASSED tests/test_m0001_renames.py::test_m0001_metadata_v2_step3_wiring_dry_run_apply_rollback_and_missing_root
    [gw2] [100%] PASSED tests/test_m0001_renames.py::test_classify_name_legacy_6letter_slug_vs_clustered_4digit_set
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 11 passed in 2.41s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (all exit 0), `python3 -m mypy agent_workflows` output (exit 0), the 4-file `aw commit 7qoo4v` output and `git log -1 --stat`, `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output against the new `HEAD` (0 failed), `python3 -m pytest -m "" tests/test_installed_text_current.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
    ```text
    # Pre-commit-cache ruff 0.4.4 (all exit 0):
    ruff 0.4.4
    All checks passed!
    All checks passed!
    4 files already formatted

    # python3 -m mypy agent_workflows (exit 0):
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 234 source files

    # 4-file aw commit 7qoo4v and git log -1 --stat:
    aw commit: committed 4 path(s): e60d9883f29bb7681a63b531d4de41d994ca14b4

    commit e60d9883f29bb7681a63b531d4de41d994ca14b4 (HEAD -> aw/lane/7qoo4v)
        7qoo4v: protect # m0001: keep-legacy-fixture Python test fixtures from step-3 rewriting

        AW-Run: run-20261203T051025Z-3757657
        AW-Item: 7qoo4v
        AW-Runner: aw agy run

     agent_workflows/migrations/m0001_discover.py | 112 ++++++++++++++
     agent_workflows/migrations/m0001_renames.py  |  38 ++++-
     tests/test_installed_text_current.py         |   1 +
     tests/test_m0001_renames.py                  | 220 ++++++++++++++++++++++++++-
     4 files changed, 366 insertions(+), 5 deletions(-)

    # python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py (exit 0):
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 3.47s

    # python3 -m pytest -m "" tests/test_installed_text_current.py (exit 0):
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 3.20s

    # aw suite (core tier, exit 0):
    3035 passed, 1 skipped, 11 warnings in 51.96s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:4xjdl3` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/migrations/m0001_discover.py`, `agent_workflows/migrations/m0001_renames.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Never hardcode repository filenames in `m0001` modules (spec `4sd62s` C12) and never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 7qoo4v -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

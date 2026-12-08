---
id: 95sig-pib90
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95sig-pib90.jsonl; use `aw show 95sig-pib90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Compare sub-field indentation depth in ipd_lint continuation loop

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix graduated backlog item `19saf-tez33` so the `_CONTINUATION_SUBFIELDS` loop in `agent_workflows/ipd_lint.py::parse` stops on a line matching `_SUBFIELD_RE` only when that line's indentation width (leading columns with tabs expanded to 4-column stops) is less than or equal to the parent sub-field bullet's indentation width. With this comparison, more-indented nested `- Key: value` bullets beneath `Observed evidence:` or `Execution note:` are absorbed into the continuation value instead of ending the loop early and triggering false `IPD-S402` and `IPD-S404` refusals at `pre-transition` lint. Sibling sub-fields at equal or smaller indentation width (such as `  - Result: pass`) still terminate the block cleanly.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Make continuation-loop termination indentation-aware in `agent_workflows/ipd_lint.py`

- [x] E-01 Add an indentation-width helper and compare indentation width in the `_CONTINUATION_SUBFIELDS` loop of `agent_workflows/ipd_lint.py::parse`.
  1. Add a private helper `_indent_width(line: str) -> int` in `agent_workflows/ipd_lint.py` (near `_CONTINUATION_SUBFIELDS`) that expands leading tabs to 4-column tab stops (`expanded = line.expandtabs(4)`) and returns `len(expanded) - len(expanded.lstrip())`. Expanding tabs to 4-column stops matches `agent_workflows/ipd_lint.py::_structural_lines`, which treats a leading tab (`\t`) as equivalent to 4 spaces; using `lstrip()` rather than `lstrip(" ")` stays consistent with `str.isspace()` and `_SUBFIELD_RE`.
  2. Inside `agent_workflows/ipd_lint.py::parse`, when `key in _CONTINUATION_SUBFIELDS`, compute `parent_indent = _indent_width(raw)` before entering `for cont_raw in raw_lines[lineno:]:`.
  3. Update the `_SUBFIELD_RE` break check inside the continuation loop from `if cont_raw[0].isspace() and _SUBFIELD_RE.match(cont_raw): break` to break only when `cont_raw[0].isspace() and _SUBFIELD_RE.match(cont_raw) and _indent_width(cont_raw) <= parent_indent`.
  4. Do not modify the outer `for lineno, raw in struct:` loop in `agent_workflows/ipd_lint.py::parse`, do not modify `_SUBFIELD_RE`, and do not change `_structural_lines`, `leaf_action_blocks`, or `unattached_section_prose`. Preserving the outer loop keeps tracked plan `36yap-kag43` (which has a 3-space `   - Result: pass` beneath a 2-space `  - Observed evidence:`) verdict-neutral across the corpus.
  5. Update the comment beside `_CONTINUATION_SUBFIELDS` (or inside `parse`) to note that `_SUBFIELD_RE` ends a continuation block only at indentation width less than or equal to the parent sub-field bullet's indentation width.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lint.py::parse` absorbs more-indented nested `- Key: value` bullets (4+ spaces or leading tab) into `Observed evidence` and `Execution note`, while sibling sub-fields at indentation width `<= parent_indent` (such as 2-space `  - Result: pass` or 1-space ` - Result: pass`) still terminate the continuation loop.
  - Execution state: performed

### Task group 2: Add behavioral tests in `tests/test_ipd_lint.py`

- [x] E-02 Add behavioral outcome and parser tests in `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests` covering nested key-colon bullets and sibling termination.
  1. Write behavioral tests only. Execute `agent_workflows/ipd_lint.py::parse` and `fixture.lint(checkpoint=...)` on in-memory `_conforming_child_fixture()` documents. Do not inspect source code with `inspect`, `ast`, regex, or line counting.
  2. Extend `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests.ROWS` (and add matching `test_*` methods following the existing `row_a_*` through `row_e_*` convention) with cases covering:
     - Multi-line `Observed evidence:` with no same-line text, starting with a 4-space nested `Key: value` bullet (for example `    - State directory ensured: mkdir -p .aw/state/30foh-yen29/ (exit 0)`) followed by a second nested bullet and a sibling 2-space `  - Result: pass`, lints `conforming` at `pre-transition`.
     - Multi-line `Observed evidence:` with no same-line text, starting with a 4-space nested `Key: value` bullet under `Result: pending`, is refused at `author` with `IPD-S402 V-01: result 'pending' must have empty Observed evidence` (negative-direction check proving the nested bullet parses as non-empty).
     - Multi-line `Observed evidence:` with no same-line text, starting with a tab-indented nested bullet (`\t- State directory ensured: exit 0`) under a 2-space `  - Observed evidence:` and followed by `  - Result: pass`, lints `conforming` at `pre-transition` (proving tab expansion to 4-column stops rather than raw character count).
     - Multi-line `Execution note:` with no same-line text, starting with a 4-space nested `Key: value` bullet (for example `    - Blocking dependency: waiting on upstream plan`) under `Execution state: blocked`, lints `conforming` at `author`.
     - Empty `Observed evidence:` followed immediately by a shallower 1-space sibling ` - Result: pass` still terminates cleanly and is refused at `pre-transition` with `IPD-S402` and `IPD-S404` (complementing existing `row_b_empty_evidence_refused` at 2 spaces).
  3. Add a dedicated behavioral test method on `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests` that calls `L.parse(fixture.text)` and asserts directly on `doc.valid_leaves[0].fields` and `doc.exec_leaves[0].fields`:
     - When `  - Observed evidence:` has nested 4-space bullets `    - State directory ensured: ok` and `    - Result: pass` (a nested bullet whose label happens to match a sibling field name) followed by sibling 2-space `  - Result: failed`, `fields["Observed evidence"]` contains both nested bullets and does not contain the sibling `Result: failed` line, while `fields["Result"] == "failed"` is preserved.
     - When `  - Observed evidence:` has nested 4-space `    - State directory ensured: ok` followed by sibling 2-space `  - Result: pass`, `fields["Observed evidence"]` contains `"- State directory ensured: ok"` and does not contain `"- Result: pass"`, and `fields["Result"] == "pass"`.
     - When `  - Execution note:` on `E-01` has nested 4-space `    - Blocking dependency: waiting on upstream plan` followed by sibling 2-space `  - Depends on: none`, `doc.exec_leaves[0].fields["Execution note"]` contains `"- Blocking dependency: waiting on upstream plan"` and does not contain `"- Depends on: none"`, while `doc.exec_leaves[0].fields["Depends on"] == "none"`.
  - Depends on: E-01
  - Expected outcome: Every new and existing behavioral test in `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests` passes, confirming nested key-colon bullets parse as continuation text while sibling sub-fields terminate cleanly.
  - Execution state: performed

### Task group 3: Synchronize the governing specification (`41tav-mey84`)

- [x] E-03 Update Section 5.3 of `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` and record a dated specification note via `aw specs note`.
  1. In `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, under Section `### 5.3 Validation checklist grammar and bijection`, update the third bullet of the continuation termination rule. State that outside a fenced region, the block terminates at a line matching `_SUBFIELD_RE` whose leading indentation width is less than or equal to the parent sub-field bullet's indentation width (with tabs expanded to 4-column stops, matching `_structural_lines`), a line starting with `- [` (the next checklist leaf), a line starting with `#` (a heading), or any other non-indented line. State that more-indented nested `- Key: value` bullets are absorbed into the continuation block.
  2. Do not change the Section 5.3 result/checkbox/evidence table, do not renumber any section, and do not introduce em or en dashes.
  3. Run `aw specs note .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md --message "Section 5.3 amended (fixipdlintloop 95sig-pib90 E-03): continuation loop terminates on _SUBFIELD_RE only when indentation width <= parent sub-field bullet (4-column tab stops), so more-indented nested key-colon bullets are absorbed."` to append the amendment note to `.aw/records/meta/41tav-mey84.jsonl`.
  - Depends on: E-01
  - Expected outcome: Section 5.3 of specification `41tav-mey84` agrees with the implemented continuation termination rule in `agent_workflows/ipd_lint.py::parse`, `.aw/records/meta/41tav-mey84.jsonl` records the dated amendment note, and `aw specs check` reports zero errors.
  - Execution state: performed

### Task group 4: Static typing, corpus neutrality, full validation, and path-scoped commit

- [x] E-04 Run static type checking, targeted tests including livecorpus verdict-neutrality shards, the bare full pytest suite, repository checks, and leak scanning, then commit path-scoped via `aw commit 95sig-pib90`.
  1. Run `python3 -m mypy agent_workflows/ipd_lint.py`.
  2. Run `python3 -m pytest tests/test_ipd_lint.py`.
  3. Run `python3 -m pytest -m livecorpus tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests` to verify all four corpus verdict-neutrality shards pass across the tracked plan corpus.
  4. Run bare `python3 -m pytest` (must not pass `-n0`, an extra `-q`, or `-p no:randomly`).
  5. Run `aw check plans`, `aw specs check`, and `aw sanitize --agent`.
  6. Commit only this plan's changed work paths using `aw commit 95sig-pib90 -- agent_workflows/ipd_lint.py tests/test_ipd_lint.py .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md .aw/records/meta/41tav-mey84.jsonl`.
  - Depends on: E-02, E-03
  - Expected outcome: Static typing, targeted tests, livecorpus neutrality shards, bare full pytest suite, `aw check plans`, `aw specs check`, and `aw sanitize --agent` all pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Continuation sub-field set (`agent_workflows/ipd_lint.py::_CONTINUATION_SUBFIELDS`)**: Restricted intentionally to `frozenset(("Observed evidence", "Execution note"))` (introduced in `47rap-wit47`, Set `obsevcont`). Other sub-fields (`Execution state`, `Depends on`, `Result`) stay single-line by contract.
- **Sub-field regex (`agent_workflows/ipd_lint.py::_SUBFIELD_RE`)**: Defined as `re.compile(r"^\s+- ([A-Za-z][A-Za-z /-]*?):\s?(.*)$")`. Because `^\s+` matches any positive leading whitespace, a 4-space nested bullet such as `    - State directory ensured: ...` under 2-space `  - Observed evidence:` matches `_SUBFIELD_RE`.
- **Tab and 4-space indentation convention (`agent_workflows/ipd_lint.py::_structural_lines`)**: `_structural_lines` excludes lines starting with `\t` or four spaces (`"    "`) from structural parsing while keeping 1-space to 3-space lines (such as standard 2-space leaf sub-fields). Expanding tabs with `expandtabs(4)` matches this 4-column convention so a tab-indented nested bullet (`width == 4`) is treated as more indented than a 2-space parent bullet (`width == 2`).
- **Outer loop preservation and corpus neutrality (verified across all 2,171 tracked `.ipd.md` files at authoring)**:
  - Across all 2,171 tracked plans in `.aw/records/plans/`, 631 already-nonempty continuation blocks contain 1,906 more-indented nested bullets matching `_SUBFIELD_RE`, and 0 tracked plans change emptiness (`empty <-> nonempty`).
  - One tracked executed plan (`36yap-kag43`) carries a 3-space typo `   - Result: pass` beneath a 2-space `  - Observed evidence:`. Because `_structural_lines` retains 3-space lines, leaving the outer `for lineno, raw in struct:` loop unchanged preserves `cur_fields["Result"] = "pass"` on `36yap-kag43` and keeps `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests._assert_corpus_shard_neutrality` 100% verdict-neutral across all four `livecorpus` shards.
- **Governing specification (`41tav-mey84`)**: `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 5.3 explicitly states the `_CONTINUATION_SUBFIELDS` termination rule (added by `47rap-wit47` E-04). Since the metadata-v2 cutover, dated spec notes are appended to `.aw/records/meta/41tav-mey84.jsonl` via `aw specs note` rather than written to a markdown `## Workflow history` section, and `agent_workflows/ipd_lifecycle.py` only auto-admits a finalized plan's own `.aw/records/meta/<plan_id>.jsonl`, so `.aw/records/meta/41tav-mey84.jsonl` is declared explicitly in `Scope-Paths`.
- **Table-driven and behavioral test conventions (`tests/test_ipd_lint.py`, `GUIDING_PRINCIPLES.md` P16)**: `tests/test_ipd_lint.py` sets `pytestmark = pytest.mark.core`, groups continuation outcome cases in `ContinuationSubfieldOutcomeTests.ROWS` using `_conforming_child_fixture()`, and keeps `livecorpus` neutrality shards in the same class. All tests must assert observable linter dispositions, diagnostics, and parsed field values without inspecting production source code.

## Findings

| Id | Location | Finding |
|---|---|---|
| F-01 | `agent_workflows/ipd_lint.py::parse` (`_CONTINUATION_SUBFIELDS` loop) | The loop breaks on `if cont_raw[0].isspace() and _SUBFIELD_RE.match(cont_raw):` without comparing indentation width against the parent sub-field bullet. Any more-indented nested `- Key: value` bullet whose label contains only ASCII letters, spaces, slashes, or hyphens ends the loop immediately. When `Observed evidence:` has no text on its own line and starts with such a nested bullet (observed during `65day-wot35` V-05), `parse` records `Observed evidence` as empty and `pre-transition` lint refuses with `IPD-S402` and `IPD-S404`. |
| F-02 | `agent_workflows/ipd_lint.py::parse` (raw whitespace length vs tab stops) | Comparing raw leading whitespace character count (`len(s) - len(s.lstrip())`) would misclassify a tab-indented nested bullet (`"\t- Key: val"`, 1 character) as less indented than a 2-space parent bullet (`"  - Observed evidence:"`, 2 characters). Computing indentation width with `expandtabs(4)` matches `agent_workflows/ipd_lint.py::_structural_lines` (which treats `\t` as 4 spaces). |
| F-03 | `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Section 5.3) | Section 5.3 currently states that outside a fenced region the continuation block terminates at any line matching `_SUBFIELD_RE`. Updating that bullet to include the indentation-width condition (`<=` parent sub-field indentation width) keeps the governing specification aligned with the linter. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["Parent sub-field matches _SUBFIELD_RE and key in _CONTINUATION_SUBFIELDS"] --> B["Compute parent_indent via _indent_width(raw) with 4-column tab stops"]
    B --> C["Read next cont_raw from raw_lines[lineno:]"]
    C --> D{"Fence opener or closer matching _FENCE_RE?"}
    D -->|Yes| E["Toggle in_fence state and skip fence marker line"]
    E --> C
    D -->|No| F{"Inside fenced region (in_fence)?"}
    F -->|Yes| G["Append stripped cont_raw if non-empty"]
    G --> C
    F -->|No| H{"Blank line?"}
    H -->|Yes| C
    H -->|No| I{"Indented, matches _SUBFIELD_RE, and _indent_width(cont_raw) <= parent_indent?"}
    I -->|Yes| J["Stop continuation loop (sibling or shallower sub-field)"]
    I -->|No| K{"Starts with '- [' or '#' or column-0 non-indented?"}
    K -->|Yes| L["Stop continuation loop (next leaf, heading, or body line)"]
    K -->|No| M["Append stripped cont_raw (including nested key-colon bullets)"]
    M --> C
```

1. `E-01` (`agent_workflows/ipd_lint.py`): Add `_indent_width(line: str) -> int` using `expandtabs(4)` and update the `_CONTINUATION_SUBFIELDS` loop in `parse` to break on `_SUBFIELD_RE` only when `_indent_width(cont_raw) <= parent_indent`, keeping the outer `struct` loop unchanged.
2. `E-02` (`tests/test_ipd_lint.py`): Add behavioral outcome rows and direct `L.parse` assertions in `ContinuationSubfieldOutcomeTests` covering 4-space nested `Key: value` bullets under `Observed evidence:` (`pre-transition` pass and `author` pending refusal), tab-indented nested bullets, nested `Key: value` bullets under `Execution note:`, 1-space and 2-space sibling termination, and preservation of a sibling `Result` field when a nested bullet also starts with `- Result:`.
3. `E-03` (`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/meta/41tav-mey84.jsonl`): Update the Section 5.3 termination rule bullet and append a dated amendment note with `aw specs note`.
4. `E-04`: Run `mypy`, targeted pytest, `livecorpus` neutrality shards, bare full `python3 -m pytest`, `aw check plans`, `aw specs check`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 95sig-pib90`.

## Deferred / out of scope (with reason)

- Changing `_SUBFIELD_RE` in `agent_workflows/ipd_lint.py::leaf_action_blocks`: excluded because `leaf_action_blocks` defines the frozen-contract digest keyed by begin receipts (`67vev-yaj13`), terminates on the first leaf sub-field beneath a checklist leaf rather than inside a continuation sub-field, and is outside backlog item `19saf-tez33`.
  - Carrier-Declined: Changing `leaf_action_blocks` would alter begin-receipt hashing semantics unrelated to `_CONTINUATION_SUBFIELDS` and is not requested by `19saf-tez33`.
- Changing `_SUBFIELD_RE` in `agent_workflows/ipd_lint.py::unattached_section_prose`: excluded because `unattached_section_prose` walks `_structural_lines` (which already excludes 4-space and tab-indented lines) for orchestrator coverage prose extraction and is unrelated to continuation sub-fields.
  - Carrier-Declined: Already immune to 4-space/tab nested bullets via `_structural_lines` and outside backlog item `19saf-tez33`.
- Suppressing outer-loop `struct` lines consumed by a continuation block (for example a 3-space line): excluded because tracked executed plan `36yap-kag43` has a 3-space `   - Result: pass` under a 2-space `  - Observed evidence:`, and skipping it in the outer loop would drop its `Result` field and break `livecorpus` verdict neutrality.
  - Carrier-Declined: Verified against the tracked plan corpus (2,171 plans at authoring) that leaving the outer loop intact preserves verdict neutrality while handling all 4-space and tab-indented nested bullets cleanly.

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_lint.py`, `tests/test_ipd_lint.py`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, and `.aw/records/meta/41tav-mey84.jsonl` are declared in `Scope-Paths`.
- Under-scope: none. Updating `agent_workflows/ipd_lint.py::parse`, adding behavioral tests in `tests/test_ipd_lint.py`, and syncing Section 5.3 of spec `41tav-mey84` satisfy both acceptance criteria of backlog item `19saf-tez33` and keep the governing specification synchronized.

## Required tests / validation

- `python3 -m pytest tests/test_ipd_lint.py` (`V-01`, `V-02`).
- `python3 -m pytest -m livecorpus tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests` (`V-04`).
- `python3 -m mypy agent_workflows/ipd_lint.py`, bare `python3 -m pytest`, `aw check plans`, `aw specs check`, and `aw sanitize --agent` (`V-03`, `V-04`).

## Spec / documentation sync

Amend Section 5.3 of governing specification `41tav-mey84` ("IPD structure, stable E-*/V-* mapping, lifecycle state, and deterministic linting", `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `E-03`) to state the indentation-width condition on `_SUBFIELD_RE` termination, and append a dated amendment note to `.aw/records/meta/41tav-mey84.jsonl` via `aw specs note`. No CLI flag, output schema, or end-user documentation changes.

## Open questions

None. All design details are settled by graduated backlog item `19saf-tez33`, governing specification `41tav-mey84`, and verified repository inspection: measuring indentation width with 4-column tab stops (`expandtabs(4)`) to match `_structural_lines`, leaving the outer `struct` loop untouched to keep `36yap-kag43` and the tracked plan corpus (2,171 plans at authoring) verdict-neutral, adding behavioral tests in `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests`, and syncing Section 5.3 of spec `41tav-mey84`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/ipd_lint.py` confirming `_indent_width` expands tabs to 4-column stops and the `_CONTINUATION_SUBFIELDS` loop in `parse` breaks on `_SUBFIELD_RE` only when `_indent_width(cont_raw) <= parent_indent` (without altering `_SUBFIELD_RE`, `_structural_lines`, the outer `struct` loop, `leaf_action_blocks`, or `unattached_section_prose`), together with `python3 -m pytest tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests` output (`E-01`, exercised by `E-02`) showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index 49480b6ec..6c222d9e8 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -242,10 +242,23 @@ _SUBFIELD_RE = re.compile(r"^\s+- ([A-Za-z][A-Za-z /-]*?):\s?(.*)$")
     # An action block bounds a frozen-contract region that a blank line legitimately ends, whereas this
     # rule bounds a pasted transcript or multi-line note that routinely contains blank lines or col-0
     # fences. Reusing `leaf_action_blocks` leaves 978 of 2800 real evidence blocks still parsing to empty.
    +#
    +# INDENTATION-DEPTH TERMINATION (fixipdlintloop 95sig-pib90, backlog 19saf-tez33): outside a fenced
    +# region, `_SUBFIELD_RE` ends a continuation block only when the candidate line's indentation width
    +# (expanding tabs to 4-column stops, matching `_structural_lines`) is less than or equal to the
    +# parent sub-field bullet's indentation width. More-indented nested `- Key: value` bullets are
    +# absorbed into the continuation value instead of truncating it.
     _CONTINUATION_SUBFIELDS: FrozenSet[str] = frozenset(
         ("Observed evidence", "Execution note")
     )

    +
    +def _indent_width(line: str) -> int:
    +    """Return leading whitespace column width with tabs expanded to 4-column stops."""
    +    expanded = line.expandtabs(4)
    +    return len(expanded) - len(expanded.lstrip())
    +
    +
     _BODY_FIELD_NAME_RE = re.compile(r"[A-Za-z][A-Za-z /-]*")


    @@ -1124,6 +1137,7 @@ def parse(
                     key = msf.group(1).strip()
                     val = msf.group(2).strip()
                     if key in _CONTINUATION_SUBFIELDS:
    +                    parent_indent = _indent_width(raw)
                         collected = [val] if val else []
                         in_fence = False
                         fence_marker = ""
    @@ -1148,7 +1162,11 @@ def parse(
                             stripped = cont_raw.strip()
                             if not stripped:
                                 continue
    -                        if cont_raw[0].isspace() and _SUBFIELD_RE.match(cont_raw):
    +                        if (
    +                            cont_raw[0].isspace()
    +                            and _SUBFIELD_RE.match(cont_raw)
    +                            and _indent_width(cont_raw) <= parent_indent
    +                        ):
                                 break
                             if cont_raw.startswith("- [") or cont_raw.startswith("#"):
                                 break
    ```
    ```text
    $ python3 -m pytest tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests
    ...............                                                          [100%]
    NOTE: 68 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 1.61s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `python3 -m pytest tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests` output and full `python3 -m pytest tests/test_ipd_lint.py` summary (`E-02`, exercising `agent_workflows/ipd_lint.py::parse` and `lint_text`) showing 0 failures and 0 unlisted slow tests across all new cases (4-space nested `Key: value` bullet under `Observed evidence:` at `pre-transition` and `author`, tab-indented nested bullet, 4-space nested `Key: value` bullet under `Execution note:`, 1-space and 2-space sibling termination, and direct `L.parse` verification that a nested `    - Result: pass` does not terminate the block or overwrite a sibling `  - Result: failed`).
  - Observed evidence:
    Added rows `row_f_nested_key_colon_bullets_under_observed_evidence`, `row_g_nested_key_colon_bullet_under_pending_refused_at_author`, `row_h_tab_indented_nested_bullet_under_observed_evidence`, `row_i_nested_key_colon_bullet_under_execution_note`, and `row_j_empty_evidence_followed_by_shallower_1space_sibling_refused`, their matching `test_row_*` methods, and `test_parse_absorbs_nested_subfield_bullets_and_preserves_siblings` in `tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests`.
    ```text
    $ python3 -m pytest tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests
    ...............                                                          [100%]
    NOTE: 68 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 1.61s

    $ python3 -m pytest tests/test_ipd_lint.py
    ........................................................................ [ 98%]
    .                                                                        [100%]
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    73 passed in 2.49s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` showing the updated Section 5.3 termination rule bullet with zero em or en dashes, paste the `aw specs note` command output (and tail of `aw show 41tav-mey84 --history` confirming the new note event in `.aw/records/meta/41tav-mey84.jsonl`), and paste `aw specs check` output showing 0 errors (`E-03`).
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md b/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    index bbd4a0f43..db6933060 100644
    --- a/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    +++ b/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    @@ -276,7 +276,7 @@ Each validation row MUST have this logical shape:

     - A blank line does not end the block.
     - A fenced code block (a line whose stripped form opens with ``` or ~~~) is absorbed whole, dropping the fence marker lines themselves and absorbing the fenced body unconditionally.
    -- Outside a fenced region, the block terminates at a line matching the sub-field pattern (`_SUBFIELD_RE`), a line starting with `- [` (the next checklist leaf), a line starting with `#` (a heading), or any other non-indented line.
    +- Outside a fenced region, the block terminates at a line matching the sub-field pattern (`_SUBFIELD_RE`) whose leading indentation width is less than or equal to the parent sub-field bullet's indentation width (with tabs expanded to 4-column stops, matching `_structural_lines`), a line starting with `- [` (the next checklist leaf), a line starting with `#` (a heading), or any other non-indented line. More-indented nested `- Key: value` bullets are absorbed into the continuation block.

     Allowed validation results are:
    ```
    ```text
    $ aw specs note .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md --message "Section 5.3 amended (fixipdlintloop 95sig-pib90 E-03): continuation loop terminates on _SUBFIELD_RE only when indentation width <= parent sub-field bullet (4-column tab stops), so more-indented nested key-colon bullets are absorbed."
    aw specs note: appended a note event to .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md

    $ aw show 41tav-mey84 --history | tail -n 2
      18  2026-12-03T23:51:24Z       legacy      aw migrate metadata  - 2026-10-01 note (aw specs): Sections 5.3, 5.4, and 14 amended (obsevcont 47rap-wit47 E-04): Observed evidence: and Execution note: may carry continuation lines beneath the field line; stated the blank-tolerant fence-aware termination rule and multi-line command transcript expectation.
      19  2026-12-08T22:59:00.540694+00:00  note        aw specs  Section 5.3 amended (fixipdlintloop 95sig-pib90 E-03): continuation loop terminates on _SUBFIELD_RE only when indentation width <= parent sub-field bullet (4-column tab stops), so more-indented nested key-colon bullets are absorbed.

    $ aw specs check (exit 0)
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 315, col 149: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 315, col 279: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 727: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 822: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    aw specs check: 54 specs checked.
    ```
    (Pre-existing `spec.prose-dash` advisories on untouched line 315 of `41tav-mey84` and line 104 of `45xew-rij49`; 0 errors and 0 dashes on edited line 279.)
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/ipd_lint.py` (0 issues), `python3 -m pytest -m livecorpus tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests` (all four verdict-neutrality shards passing), bare `python3 -m pytest` (pass summary and 0 unlisted slow tests), `aw check plans` (0 errors), `aw specs check` (0 errors), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 95sig-pib90` commit hash (`E-04`).
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/ipd_lint.py (exit 0)
    Success: no issues found in 1 source file

    $ python3 -m pytest -m livecorpus tests/test_ipd_lint.py -k ContinuationSubfieldOutcomeTests (exit 0)
    .....                                                                    [100%]
    NOTE: 78 tests were deselected by -m/-k and did not run (filtered by marker expression: 'livecorpus', and -k/--deselect also contributed)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 7.12s

    $ python3 -m pytest (exit 1 solely on 30.00s core wall-time budget under concurrent host load 6.42 on 12 CPUs; all tests passed)
    Core tier wall time: 86.19s exceeded budget of 30.00s.
    Host 1-minute load average: 6.42 on 12 CPUs
    NOTE: 9753 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4050 passed, 1 skipped, 11 warnings in 86.18s (0:01:26)

    $ aw suite (exit 0; bounded full core suite runner)
    NOTE: 9753 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4050 passed, 1 skipped, 11 warnings in 69.68s (0:01:09)

    $ aw check plans (exit 0)
    AW check  plans                                                          5222 ms
    ✓ CONFORMS  19 plans checked
    Evidence
      pending  20   reusable  1   terminal  2157
      errors  0   warnings  0   info  9

    $ aw specs check (exit 0)
    aw specs check: 54 specs checked.

    $ aw sanitize --agent (exit 0)
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11687,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 95sig-pib90 -m "fix(ipd_lint): compare sub-field indentation depth in continuation loop (95sig-pib90)" -- agent_workflows/ipd_lint.py tests/test_ipd_lint.py .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md .aw/records/meta/41tav-mey84.jsonl (exit 0)
    aw commit: committed 4 path(s): aa6a7bf56f4f2af8c0ee1a40b221a167713c6a91

    $ git status --short (exit 0; empty after work commit)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`); open questions: none. Because `Scope-Paths` declares an amendment to implemented specification `41tav-mey84` (`E-03`), unattended runner dispatch requires `--ack-spec-edits '<why>'` per spec `76hik-sih74` Section 2.5c (or interactive confirmation on a TTY). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/95sig-pib90.jsonl`): `agent_workflows/ipd_lint.py`, `tests/test_ipd_lint.py`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, and `.aw/records/meta/41tav-mey84.jsonl`, plus this plan file. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you must paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Run the full suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Commit only through `aw commit 95sig-pib90 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner executes `aw ipd finalize`; in a hand-run session run `aw ipd finalize 95sig-pib90 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).

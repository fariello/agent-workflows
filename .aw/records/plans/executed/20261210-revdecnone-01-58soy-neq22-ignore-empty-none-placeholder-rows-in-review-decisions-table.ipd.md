---
id: 58soy-neq22
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/58soy-neq22.jsonl; use `aw show 58soy-neq22`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Ignore empty (none) placeholder rows in review Decisions tables

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) implements backlog item `40yeh-zaw12` (`.aw/records/backlog/graduated/20261209-revdecnone-01-40yeh-zaw12-treat-none-placeholder-rows-in-review-decisions-ta.backlog.md`) so `agent_workflows/review_findings.py::parse_review_text` ignores `| (none) | | | | | |` placeholder rows (where the first cell is `(none)` case-insensitively and all five remaining columns are empty) under `### Decisions` instead of parsing them as real `Decision` records with an empty `Reversible` cell. It also aligns `.aw/system/workflows/plan-review/steps/s5-questions.md` and `.aw/records/reviews/README.md` so reviewers omit `### Decisions` when no questions were self-resolved rather than emitting placeholder rows, preventing false-positive `check.review-decision-unescalated` warnings and phantom `UNJUDGED` rows in `aw show review-decisions`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Ignore empty `(none)` placeholder rows in `review_findings`

- [x] E-01 Ignore empty `(none)` placeholder rows under `### Decisions` in `agent_workflows/review_findings.py`.
  1. Add a helper function `_is_empty_decisions_placeholder(cells: Sequence[str]) -> bool` beside `agent_workflows/review_findings.py::_is_header`. Return `True` only when `len(cells) == len(DECISION_COLUMNS)`, `cells[0].strip().lower() == "(none)"`, and every remaining cell in `cells[1:]` is empty after `.strip()`.
  2. In `agent_workflows/review_findings.py::parse_review_text`, inside the `if cur_section.startswith(H_DECISIONS.lower()):` branch, call `_is_empty_decisions_placeholder(cells)` immediately after the `len(cells) != len(DECISION_COLUMNS)` check and before appending a `Decision`. When it returns `True`, skip the row with `continue` without appending a `Decision` and without emitting any `Diagnostic`.
  3. Preserve all existing parser guarantees:
     - Run the `len(cells) != len(DECISION_COLUMNS)` check before `_is_empty_decisions_placeholder(cells)` so a malformed row with the wrong column count (such as `| (none) | |`) still emits `D_MALFORMED_ROW` (`REV-P001`).
     - Keep any row whose first cell is `(none)` when at least one remaining column contains non-whitespace text (for example `.aw/records/reviews/20261125-metastore-309-66fan-tew74-convert-test-batch-b-backlog-handoff-close-through-ipd-depen.review.md` Round 3), so real decisions recorded under an irregular ID are never dropped silently.
     - Keep any row whose first cell is not `(none)` (such as `| D-4 | | | | | |`) so `agent_workflows/check_engine.py::evaluate_review_decision_escalation` still reports unjudged real decisions under `check.review-decision-unescalated`.
     - Keep real `Decision` rows in the same table or in other rounds intact alongside an ignored placeholder row.
     - Keep `agent_workflows/review_findings.py::parse_review_file` delegating through `_parse_review_file_cached` to `parse_review_text`, so both `check_engine.py::evaluate_review_decision_escalation` and `reviews.py::collect_decisions` inherit the fix from one parser.
  - Depends on: none
  - Expected outcome: `agent_workflows/review_findings.py::parse_review_text` and `parse_review_file` return zero `Decision` rows and zero `Diagnostic` items for a `### Decisions` table containing only `| (none) | | | | | |` (case-insensitively with blank remaining cells), while preserving real rows, populated `(none)` rows, unjudged non-`(none)` rows, and `REV-P001` diagnostics for wrong column counts.
  - Execution state: performed

### Task group 2: Align plan-review instructions and reviews documentation

- [x] E-02 Align `### Decisions` empty-round guidance in `.aw/system/workflows/plan-review/steps/s5-questions.md` and `.aw/records/reviews/README.md`.
  1. In `.aw/system/workflows/plan-review/steps/s5-questions.md`, under `### 3.1 Build the question set` immediately after the `- **Reversible:**` bullet and before `This is why the rule "resolve from evidence rather than asking" is safe:`, add a direct paragraph stating: when a review round resolves zero questions from evidence, omit the `### Decisions` section rather than writing a placeholder row such as `| (none) | | | | | |`; note that `agent_workflows/review_findings.py::parse_review_text` ignores empty `(none)` placeholder rows only for compatibility with existing review records. Preserve all existing headings and contract phrases checked by `tests/test_plan_review_step_files.py` and `tests/test_plan_review_feasibility_rule.py`.
  2. In `.aw/records/reviews/README.md`, under `## Sections` beside the sentence stating that a review with no autonomous decisions omits the `Decisions` section, add one sentence stating that `agent_workflows/review_findings.py::parse_review_text` also ignores a `| (none) | | | | | |` placeholder row (first cell `(none)`, case-insensitive, with all five remaining columns empty) under `### Decisions` for backward compatibility with existing records, while omitting `### Decisions` remains canonical.
  3. Confirm `.aw/system/workflows/spec-review/spec-review.md` continues to delegate its `### Decisions` rule to `../plan-review/steps/s5-questions.md` ("3.1 Build the question set") with no change needed to `spec-review.md`.
  4. Proofread all added prose against `.aw/system/workflows/technical-writing/technical-writing.md` and keep user-facing prose free of em dashes and en dashes.
  - Depends on: E-01
  - Expected outcome: `.aw/system/workflows/plan-review/steps/s5-questions.md` explicitly instructs reviewers to omit `### Decisions` when no questions were self-resolved instead of emitting a `| (none) | | | | | |` placeholder row, `.aw/records/reviews/README.md` documents the parser's backward-compatibility rule accurately, and both `tests/test_plan_review_step_files.py` and `tests/test_plan_review_feasibility_rule.py` pass without modification.
  - Execution state: performed

### Task group 3: Behavioral tests and repository validation

- [x] E-03 Add behavioral parser, audit-verb, and escalation-check tests for `(none)` placeholder rows in `tests/test_review_decisions.py`.
  1. Write behavioral tests only using `review_findings.parse_review_text`, `review_findings.parse_review_file`, `reviews.collect_decisions`, `reviews.run_decisions`, and `check_engine.check_review_decision_unescalated` against isolated temporary fixture repositories. Do not read this checkout's live `.aw/records/` tree from tests, and do not write source-inspection tests (`inspect`, `ast`, regex over source files, or line counting, per `GUIDING_PRINCIPLES.md` P16).
  2. Cover all six cases:
     - **Empty placeholder ignored on parse**: a `### Decisions` table with `| (none) | | | | | |` and a case/whitespace variant `| (None) |   |   |   |   |   |` yield `doc.current_decisions() == ()` and `doc.diagnostics == ()` via both `parse_review_text` and `parse_review_file`.
     - **Mixed table preserves real decisions**: a `### Decisions` table containing both `| (none) | | | | | |` and a real `D-1` row returns only `D-1` with zero diagnostics.
     - **Populated `(none)` row preserved**: a row whose first cell is `(none)` with non-empty text in any remaining column is parsed as a `Decision` row; when its `Reversible` cell is `yes` it passes escalation quietly, and when its `Reversible` cell is empty `check_review_decision_unescalated` reports `check.review-decision-unescalated`.
     - **Non-`(none)` blank row still flagged**: a row such as `| D-4 | | | | | |` is not ignored and causes `check_review_decision_unescalated` to report ``no `Reversible` judgement``.
     - **Malformed `(none)` row still diagnosed**: a row with the wrong column count such as `| (none) | |` emits `review_findings.D_MALFORMED_ROW` (`REV-P001`) and causes `check_review_decision_unescalated` to report a malformed review artifact.
     - **End-to-end pending-plan check and audit verb**: in an isolated temporary repository containing a pending plan whose `.review.md` carries `| (none) | | | | | |` under `### Decisions`, `check_engine.check_review_decision_unescalated(repo.root)` returns `[]` (`artifact_core.drift_exit_code(drift) == 0`), `reviews.collect_decisions(repo.root)` returns `([], [])`, and `reviews.run_decisions` exits `0` reporting `no decisions recorded` with zero `UNJUDGED` rows.
  - Depends on: E-01
  - Expected outcome: All existing and new behavioral tests in `tests/test_review_decisions.py` pass with zero failures, proving both positive suppression of empty `(none)` placeholder rows and negative preservation of populated, non-`(none)`, and malformed rows.
  - Execution state: performed

- [x] E-04 Run static type checking, targeted tests, the bare repository test suite, corpus parse verification, and leak scanning, then commit scoped changes via `aw commit 58soy-neq22 -- <paths>`.
  1. Run `python3 -m mypy agent_workflows/review_findings.py`.
  2. Run targeted tests: `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v`.
  3. Run the bare repository test suite: `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`).
  4. Verify via a read-only Python invocation of `agent_workflows/review_findings.py::parse_review_file` and `agent_workflows/check_engine.py::check_review_decision_unescalated` that the four tracked review files with `| (none) | | | | | |` (`54hiv-was43`, `16dij-gug91`, `80pih-beh89`, `44mew-din18`) parse with `current_decisions() == ()` and `diagnostics == ()`, that `66fan-tew74` Round 3 retains its populated `Decision` row, and that `check_review_decision_unescalated(Path("."))` emits zero findings mentioning `recorded decision (none)`.
  5. Run `aw sanitize --agent`.
  6. Commit only the four declared `Scope-Paths` via `aw commit 58soy-neq22 -- agent_workflows/review_findings.py .aw/system/workflows/plan-review/steps/s5-questions.md .aw/records/reviews/README.md tests/test_review_decisions.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Type checking reports zero issues, targeted tests and bare `python3 -m pytest` pass with zero failures, live corpus parse and escalation verification confirm zero false-positive `check.review-decision-unescalated` warnings, `aw sanitize --agent` reports clean, and changes are committed path-scoped via `aw commit 58soy-neq22`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/review_findings.py::parse_review_text` is the single parser for `### Decisions` tables across the codebase. `parse_review_file` calls `_parse_review_file_cached`, which calls `parse_review_text`; both `agent_workflows/check_engine.py::evaluate_review_decision_escalation` and `agent_workflows/reviews.py::collect_decisions` read decisions through `parse_review_file`.
- `agent_workflows/review_findings.py::_split_row` splits GitHub Flavored Markdown (GFM) table rows via `_split_row_escaped` and `_split_row_backtick_aware`, stripping each cell before returning `cells`. For `| (none) | | | | | |`, `_split_row` returns `['(none)', '', '', '', '', '']` (length `6`, matching `len(DECISION_COLUMNS)`).
- `agent_workflows/reviews.py::classify_reversible` deliberately classifies an empty `Reversible` cell as `"unknown"` rather than `"yes"` so a missing judgement on a real decision is never hidden. Fixing placeholder handling belongs in `review_findings.py::parse_review_text` (not in `classify_reversible`), so real decisions with blank `Reversible` cells stay flagged.
- `agent_workflows/check_engine.py::check_review_decision_unescalated` sweeps pending-lane plans only and registers rule `check.review-decision-unescalated` at `warning` severity, which drives exit code `1` in `agent_workflows/artifact_core.py::drift_exit_code`.
- `.aw/records/reviews/README.md#Sections` already documents that a review with no autonomous decisions omits the `### Decisions` section, and `agent_workflows/review_findings.py::render_review` omits `### Decisions` when `rnd.decisions` is empty. However, `.aw/system/workflows/plan-review/steps/s5-questions.md#3.1 Build the question set` never states what to do when zero questions were self-resolved, causing reviewers to imitate the `### Proofreading` `#### Issues` placeholder row `| (none) | | | | | |`.
- `.aw/system/workflows/spec-review/spec-review.md#3.1 Build the question set` delegates its `### Decisions` rules directly to `../plan-review/steps/s5-questions.md` ("3.1 Build the question set"), so updating `s5-questions.md` covers both plan reviews and spec reviews without duplicating text.
- `agent_workflows/host_adapters.py::compute_workflow_semantic_digest` hashes only manifest metadata (`id`, `body`, `description`, `lens`) and does not hash step files under `.aw/system/workflows/plan-review/steps/`, so editing `s5-questions.md` requires no skill shim regeneration.
- `tests/test_plan_review_step_files.py` installs workflows into a temporary repository via `aw install -y` and asserts key markers in `.aw/system/workflows/plan-review/steps/s5-questions.md`, and `tests/test_plan_review_feasibility_rule.py` asserts section `### 3.1` anchor phrases; both must continue to pass.
- Historical tracked `.review.md` files must not be edited in place (preserving recorded review history per `.aw/system/workflows/technical-writing/technical-writing.md#How it combines with other rules` and `.aw/system/workflows/plan-review/steps/s5-questions.md#The escalation RETURN PATH`).
- Test suite discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`), isolate tests in temporary directories (never read live `.aw/records/`), and write behavioral tests only (no source-code inspection).

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `parse_review_text` parses a `| (none) | | | | | |` placeholder row under `### Decisions` as `Decision(id='(none)', question='', chosen='', alternatives='', basis='', reversible='')` instead of ignoring it. | `agent_workflows/review_findings.py::parse_review_text` (`if cur_section.startswith(H_DECISIONS.lower()):` block). |
| F-02 | Because `reviews.classify_reversible("")` returns `"unknown"`, `evaluate_review_decision_escalation` flags that phantom `(none)` row under `check.review-decision-unescalated` (severity `warning`), causing `aw check plans --agent` and `aw check all --agent` to exit `1` while the subject plan is in `pending/`, and `aw show review-decisions` lists phantom `UNJUDGED` rows. | `agent_workflows/check_engine.py::evaluate_review_decision_escalation`, `agent_workflows/reviews.py::classify_reversible`, `agent_workflows/reviews.py::collect_decisions`, and backlog item `40yeh-zaw12`. |
| F-03 | Four tracked review files on disk currently contain `| (none) | | | | | |` with all five remaining columns empty (`54hiv-was43`, `16dij-gug91`, `80pih-beh89`, and `44mew-din18`), and one tracked review file (`66fan-tew74`, Round 3) contains `id='(none)'` with populated `Question`, `Chosen`, `Alternatives considered`, `Basis`, and `Reversible: yes` columns that must remain parsed. | `.aw/records/reviews/20261121-skiplegacy-01-54hiv-was43-skip-legacy-agents-non-record-directories-in-attention-fallb.review.md`, `.aw/records/reviews/20261208-askmeclarify-00-16dij-gug91-deliver-askme-compliant-runner-questions-artifact-context-fr.review.md`, `.aw/records/reviews/20261208-askmeclarify-04-80pih-beh89-run-live-aw-oc-run-clarification-trial-and-whole-set-validat.review.md`, `.aw/records/reviews/20261209-fixisolrunner-00-44mew-din18-coordinate-set-fixisolrunner-for-main-checkout-execution-and.review.md`, and `.aw/records/reviews/20261125-metastore-309-66fan-tew74-convert-test-batch-b-backlog-handoff-close-through-ipd-depen.review.md`. |
| F-04 | `.aw/system/workflows/plan-review/steps/s5-questions.md` instructs reviewers to add a row to `### Decisions` for each self-resolved question but never tells them to omit `### Decisions` when zero questions were self-resolved, leaving a gap relative to `.aw/records/reviews/README.md#Sections`. | `.aw/system/workflows/plan-review/steps/s5-questions.md#3.1 Build the question set` and `.aw/records/reviews/README.md#Sections`. |

## Proposed changes (ordered, validatable)

### Decision-row parsing flow and component relationships

```mermaid
flowchart TD
    Row["Markdown table row under ### Decisions"] --> Sep{"Separator or header row?"}
    Sep -->|"Yes"| Skip["Skip row with no Decision and no Diagnostic"]
    Sep -->|"No"| Cols{"len(cells) == len(DECISION_COLUMNS)?"}
    Cols -->|"No"| Diag["Append D_MALFORMED_ROW (REV-P001) Diagnostic"]
    Cols -->|"Yes"| Placeholder{"_is_empty_decisions_placeholder(cells)?"}
    Placeholder -->|"Yes: id is (none) and cells 1..5 are blank"| Skip
    Placeholder -->|"No"| Append["Append Decision to Round.decisions"]
    Append --> Consumers["Consumed by check_engine.evaluate_review_decision_escalation and reviews.collect_decisions"]
```

```mermaid
classDiagram
    class review_findings {
        +_is_empty_decisions_placeholder(cells)
        +parse_review_text(text, path)
        +parse_review_file(path)
    }
    class check_engine {
        +evaluate_review_decision_escalation()
        +check_review_decision_unescalated()
    }
    class reviews {
        +classify_reversible(value)
        +collect_decisions()
        +run_decisions()
    }
    class workflow_and_docs {
        +plan-review/steps/s5-questions.md
        +reviews/README.md
    }
    class test_review_decisions {
        +placeholder_parse_tests()
        +escalation_and_verb_tests()
    }
    check_engine --> review_findings : parses review files
    check_engine --> reviews : calls classify_reversible
    reviews --> review_findings : parses review files
    workflow_and_docs ..> review_findings : documents empty Decisions convention
    test_review_decisions --> review_findings : tests parse_review_text and parse_review_file
    test_review_decisions --> check_engine : tests check_review_decision_unescalated
    test_review_decisions --> reviews : tests collect_decisions and run_decisions
```

### Ordered changes

1. `E-01` (`agent_workflows/review_findings.py`): Add `_is_empty_decisions_placeholder(cells)` and skip matching empty `(none)` placeholder rows inside `parse_review_text` under `### Decisions` after the header and column-count checks.
2. `E-02` (`.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/records/reviews/README.md`): Update `plan-review` Step S5 instructions to state that rounds with zero self-resolved decisions omit `### Decisions` instead of writing `| (none) | | | | | |`, and note the parser's backward-compatibility handling in `.aw/records/reviews/README.md`.
3. `E-03` (`tests/test_review_decisions.py`): Add isolated behavioral tests covering empty `(none)` placeholder suppression, case/whitespace variants, mixed tables, populated `(none)` rows, non-`(none)` blank rows, malformed `(none)` rows, `check_review_decision_unescalated`, `collect_decisions`, and `run_decisions`.
4. `E-04` (validation and commit): Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, live corpus parse and escalation verification, and `aw sanitize --agent`, then commit path-scoped via `aw commit 58soy-neq22`.

## Deferred / out of scope (with reason)

- Rewriting historical `.aw/records/reviews/*.review.md` files to delete existing `| (none) | | | | | |` rows: historical review records are preserved intact as an audit trail, and ignoring empty `(none)` placeholder rows in `agent_workflows/review_findings.py::parse_review_text` eliminates false-positive escalation warnings and phantom audit rows without altering past records.
  - Carrier-Declined: backlog item `40yeh-zaw12` explicitly requests ignoring empty `(none)` placeholder rows in `review_findings.py` and aligning `plan-review` instructions rather than mutating historical review records.
- Ignoring placeholder rows in `### Findings` tables or relaxing `reviews.classify_reversible` for non-`(none)` rows: `### Findings` has a required table contract with closed `SEVERITIES` and `DECISIONS` enums, and keeping `classify_reversible("") == "unknown"` ensures unjudged real decisions remain visible.
  - Carrier-Declined: out of scope for backlog item `40yeh-zaw12`; widening placeholder suppression beyond empty `(none)` rows in `### Decisions` would weaken fail-closed validation.

## Scope check

- Over-scope: none. Only `agent_workflows/review_findings.py`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/records/reviews/README.md`, and `tests/test_review_decisions.py` are modified.
- Under-scope: none. `review_findings.py::parse_review_text` is the sole `### Decisions` parser feeding both `check_engine.py::evaluate_review_decision_escalation` and `reviews.py::collect_decisions`, `s5-questions.md` is the shared source for both `plan-review` and `spec-review`, and `.aw/records/reviews/README.md` stays synchronized.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/review_findings.py` (`V-04`).
- Targeted tests: `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v` (`V-01`, `V-02`, `V-03`, `V-04`).
- Full repository test suite run bare: `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) (`V-04`).
- Live corpus verification: read-only Python check calling `review_findings.parse_review_file` on the five tracked review files carrying `id='(none)'` and calling `check_engine.check_review_decision_unescalated(Path("."))` (`V-04`).
- Leak check: `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- `.aw/system/workflows/plan-review/steps/s5-questions.md` (`E-02`): add explicit guidance to omit `### Decisions` when zero questions were self-resolved rather than emitting a `| (none) | | | | | |` placeholder row.
- `.aw/records/reviews/README.md` (`E-02`): document that `review_findings.parse_review_text` ignores empty `(none)` placeholder rows under `### Decisions` for backward compatibility while omitting `### Decisions` remains canonical.
- No specification edits are required: no specification defines a `| (none) | | | | | |` row as a valid `Decision` record.

## Open questions

None. The placeholder matching rule (first cell `(none)` with all five remaining columns empty), the preservation of populated `(none)` rows and unjudged real decision rows, and the `plan-review` documentation alignment are all settled by backlog item `40yeh-zaw12` and existing repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff --stat agent_workflows/review_findings.py` and pasted `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py -v` output exercising `agent_workflows/review_findings.py::_is_empty_decisions_placeholder`, `parse_review_text`, and `parse_review_file` (created in `E-01`, tested in `E-03`), proving: (1) `| (none) | | | | | |` and `| (None) |   |   |   |   |   |` yield zero `Decision` rows and zero diagnostics; (2) a mixed table keeps real `Decision` rows; (3) a `(none)` row with non-empty remaining columns is retained as a `Decision`; (4) a non-`(none)` blank row such as `| D-4 | | | | | |` is retained; and (5) a wrong-column-count row such as `| (none) | |` still emits `REV-P001`.
  - Observed evidence:
    - `git diff --stat agent_workflows/review_findings.py`:
      ```text
       agent_workflows/review_findings.py | 17 +++++++++++++++++
       1 file changed, 17 insertions(+)
      ```
    - `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py -v`:
      ```text
      Using --randomly-seed=2699123875
      6 workers [63 items]
      ...............................................................          [100%]
      ============================= 63 passed in 45.04s ==============================
      ```
    - All seven tests in `DecisionsPlaceholderTests` (`test_empty_decisions_placeholder_helper_predicate`, `test_empty_none_placeholder_ignored_on_parse`, `test_mixed_decisions_table_preserves_real_decisions`, `test_populated_none_row_preserved_and_checked_for_escalation`, `test_non_none_blank_row_is_preserved_and_flagged`, `test_malformed_none_row_still_emits_rev_p001_and_triggers_check`, `test_pending_plan_with_empty_none_placeholder_passes_check_and_audit_verb`) passed.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff .aw/system/workflows/plan-review/steps/s5-questions.md .aw/records/reviews/README.md` showing the empty-round omission rule in `s5-questions.md` and the parser compatibility note in `README.md`, plus pasted `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v` output with `0` failures confirming installed workflow parity and preserved section `### 3.1` anchors.
  - Observed evidence:
    - `git diff .aw/system/workflows/plan-review/steps/s5-questions.md .aw/records/reviews/README.md`:
      ```diff
      diff --git a/.aw/records/reviews/README.md b/.aw/records/reviews/README.md
      index a5c2fc8ae..979b7a599 100644
      --- a/.aw/records/reviews/README.md
      +++ b/.aw/records/reviews/README.md
      @@ -76,7 +76,11 @@ Each `## Round <n>` contains:

       `review_findings.parse_review_text` reads finding rows only under a heading starting with
       `Findings`, so the new subsections do not change gating. A review with no autonomous decisions is
      -valid and simply omits the `Decisions` section.
      +valid and simply omits the `Decisions` section. For backward compatibility with existing review
      +records, `agent_workflows/review_findings.py::parse_review_text` also ignores a
      +`| (none) | | | | | |` placeholder row under `### Decisions` (first cell `(none)`,
      +case-insensitive, with all five remaining columns empty), while omitting `### Decisions` remains
      +canonical.

       ## Decisions: the audit trail for resolving instead of asking

      diff --git a/.aw/system/workflows/plan-review/steps/s5-questions.md b/.aw/system/workflows/plan-review/steps/s5-questions.md
      index 98850b703..04cb3ab93 100644
      --- a/.aw/system/workflows/plan-review/steps/s5-questions.md
      +++ b/.aw/system/workflows/plan-review/steps/s5-questions.md
      @@ -49,6 +49,8 @@ ID | Question | Chosen | Alternatives considered | Basis | Reversible
         paragraph above already requires; the row is where it becomes checkable.
       - **Reversible:** `yes` or `no`, judged as below.

      +When a review round resolves zero questions from evidence, omit the `### Decisions` section instead of writing a placeholder row such as `| (none) | | | | | |`. `agent_workflows/review_findings.py::parse_review_text` ignores empty `(none)` placeholder rows only for compatibility with existing review records.
      +
       This is why the rule "resolve from evidence rather than asking" is safe: it converts a question
       into a decision, not into silence. A reviewer who resolves ten questions and records none has
       taken ten unreviewable turns, and a wrong one is then discoverable only by reading the code it
      ```
    - `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v`:
      ```text
      Using --randomly-seed=470647385
      6 workers [10 items]
      ..........                                                               [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 10 passed in 9.18s ==============================
      ```
    - Confirmed `.aw/system/workflows/spec-review/spec-review.md` (`### 3.1 Build the question set`) delegates its `### Decisions` rules directly to `../plan-review/steps/s5-questions.md` with no change needed.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted full `python3 -m pytest tests/test_review_decisions.py -v` output showing every existing and new behavioral test passing with `0` failures, proving that in an isolated temporary repository a pending plan with `| (none) | | | | | |` under `### Decisions` yields `check_review_decision_unescalated == []` (`drift_exit_code == 0`), `collect_decisions == ([], [])`, and `run_decisions` exit `0` (`no decisions recorded`), while populated `(none)` rows with empty `Reversible`, non-`(none)` blank rows, and malformed `(none)` rows still fire `check.review-decision-unescalated`; confirm zero source-code inspection (`inspect`, `ast`, or regex over source files) is used in `tests/test_review_decisions.py`.
  - Observed evidence:
    - `python3 -m pytest tests/test_review_decisions.py -vv` (using `-vv` to cancel `pyproject.toml`'s `-q` and list every test item):
      ```text
      Using --randomly-seed=1105583231
      6 workers [34 items]
      [gw5] [  2%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_registered_as_an_advisory_warning_not_an_error
      [gw4] [  5%] PASSED tests/test_review_decisions.py::ReversibleClassificationTests::test_reversible_values
      [gw4] [  8%] PASSED tests/test_review_decisions.py::ReversibleClassificationTests::test_irreversible_values
      [gw4] [ 11%] PASSED tests/test_review_decisions.py::ReversibleClassificationTests::test_blank_and_typo_are_unknown_not_reversible
      [gw3] [ 14%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_empty_decisions_placeholder_helper_predicate
      [gw4] [ 17%] PASSED tests/test_review_decisions.py::ResidualKeyTests::test_blocking_escalated_finding_ids
      [gw1] [ 20%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_agent_mode_is_ansi_free_and_parses_as_json
      [gw5] [ 23%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_terminal_lane_plans_are_grandfathered
      [gw2] [ 26%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_prints_a_recorded_decision_and_exits_zero
      [gw2] [ 29%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_retired_reviews_decisions_exits_2_while_reviews_record_stays_registered
      [gw4] [ 32%] PASSED tests/test_review_decisions.py::DecisionRoundTripTests::test_audit_includes_every_round_unlike_the_gate
      [gw0] [ 35%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_quiet_when_maintainer_was_told
      [gw3] [ 38%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_non_none_blank_row_is_preserved_and_flagged
      [gw4] [ 41%] PASSED tests/test_review_decisions.py::DecisionRoundTripTests::test_decision_row_round_trips
      [gw1] [ 44%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_unmatched_selector_is_refused_with_exit_two
      [gw5] [ 47%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_warning_severity_still_drives_a_nonzero_findings_exit
      [gw3] [ 50%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_mixed_decisions_table_preserves_real_decisions
      [gw0] [ 52%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_malformed_artifact_is_reported_and_does_not_raise
      [gw2] [ 55%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_selector_resolves_through_the_shared_resolver
      [gw2] [ 58%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_empty_tree_is_a_clean_empty_state_at_exit_zero
      [gw1] [ 61%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_irreversible_filter
      [gw5] [ 64%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_the_finding_carries_the_registered_warning_severity
      [gw3] [ 67%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_pending_plan_with_empty_none_placeholder_passes_check_and_audit_verb
      [gw4] [ 70%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_reached_by_both_check_plans_and_check_all
      [gw0] [ 73%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_fires_on_unescalated_irreversible_decision
      [gw2] [ 76%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_quiet_on_reversible_decision
      [gw1] [ 79%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_only_the_current_round_carries_an_obligation
      [gw0] [ 82%] PASSED tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_unknown_reversible_is_not_in_the_irreversible_filter_but_is_counted
      [gw5] [ 85%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_quiet_when_escalated_via_blocking_open_question
      [gw4] [ 88%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_reports_a_decision_with_no_reversible_judgement
      [gw5] [ 91%] PASSED tests/test_review_decisions.py::ReviewDecisionCheckRuleTests::test_absent_artifact_is_silent
      [gw1] [ 94%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_malformed_none_row_still_emits_rev_p001_and_triggers_check
      [gw2] [ 97%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_empty_none_placeholder_ignored_on_parse
      [gw3] [100%] PASSED tests/test_review_decisions.py::DecisionsPlaceholderTests::test_populated_none_row_preserved_and_checked_for_escalation
      ============================= 34 passed in 13.12s ==============================
      ```
    - Verified `tests/test_review_decisions.py` uses zero source-code inspection (`inspect`, `ast`, or regex over source files); `ANSI_RE` is used solely to verify CLI stdout is ANSI-free.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted outputs of: (1) `python3 -m mypy agent_workflows/review_findings.py` (`Success: no issues found`); (2) `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v` (`0` failures); (3) the pass summary line of bare `python3 -m pytest`; (4) the read-only Python parse verification output showing `current_decisions() == ()` and `diagnostics == ()` for `54hiv-was43`, `16dij-gug91`, `80pih-beh89`, and `44mew-din18`, one populated Round 3 `Decision` retained for `66fan-tew74`, and zero `check.review-decision-unescalated` findings mentioning `recorded decision (none)` from `check_engine.check_review_decision_unescalated(Path("."))`; (5) `aw sanitize --agent` (`outcome: clean`, `findings: 0`); and (6) `git status --short` and the path-scoped `aw commit 58soy-neq22` commit hash.
  - Observed evidence:
    1. `python3 -m mypy agent_workflows/review_findings.py`:
       ```text
       Success: no issues found in 1 source file
       ```
    2. `python3 -m pytest tests/test_review_decisions.py tests/test_readers_review_modules.py tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py -v`:
       ```text
       Using --randomly-seed=3104629344
       6 workers [73 items]
       ........................................................................ [ 98%]
       .                                                                        [100%]
       ============================= 73 passed in 40.48s ==============================
       ```
    3. Full core test suite via `aw suite` (wraps bare `python3 -m pytest`; run with `TMPDIR` pointed at `/var/tmp` because `/tmp` tmpfs was at 100% inode utilization with 14 free inodes):
       ```text
       4466 passed, 1 skipped, 11 warnings in 179.84s (0:02:59)
       ```
    4. Read-only Python corpus parse and escalation verification:
       ```text
       54hiv-was43: current_decisions=() diagnostics=()
       16dij-gug91: current_decisions=() diagnostics=()
       80pih-beh89: current_decisions=() diagnostics=()
       44mew-din18: current_decisions=() diagnostics=()
       66fan-tew74 Round 3: decisions_count=1 ids=['(none)'] reversible=['yes'] diagnostics=()
       check_review_decision_unescalated: total=0 none_hits=0
       ```
    5. `aw sanitize --agent`:
       ```json
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11913,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
    6. Path-scoped commit via `aw commit 58soy-neq22`:
       ```text
       aw commit: committed 4 path(s): 934d2998675667c0f642b4115e75dc7dc9b65735
       ```
       `git status --short` after commit: clean (empty output).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/58soy-neq22.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/58soy-neq22.jsonl`): `agent_workflows/review_findings.py`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/records/reviews/README.md`, and `tests/test_review_decisions.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying every test, check, and parse result into `V-01` through `V-04`; never claim passing tests or clean checks from memory.

Commits: commit only scoped changes through `aw commit 58soy-neq22 -- <paths>`; never push, never tag.

Lifecycle: run `aw ipd begin 58soy-neq22 --actor <actor>` before editing any scoped file when executing outside a managed runner. Under a managed runner, the runner owns the terminal `aw ipd finalize` transaction; outside a managed runner, complete the terminal transition as a post-gate step via `aw ipd finalize 58soy-neq22 --actor <actor> --message <summary> --apply` after `E-01` through `E-04` are `performed`, `V-01` through `V-04` are `pass`, and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `.aw/records/plans/executed/`).

---
id: 51quk-nog40
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/51quk-nog40.jsonl; use `aw show 51quk-nog40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Scan secrets history line offset tracking refactor

## Concern

feature/correctness

## Scope

`.agents/workflows/assess/tools/scan_secrets.py`

## Goal

Refactor `.agents/workflows/assess/tools/scan_secrets.py` to parse diff hunk headers (`@@`) in order to report the exact line numbers of findings in history scans, instead of defaulting to line 1.

## Proposed Changes

### assess/tools

#### [MODIFY] [scan_secrets.py](file:///.agents/workflows/assess/tools/scan_secrets.py)
* Refactor `scan_history()` to parse the diff hunk headers (`@@` lines) using the pattern `r"^@@ -\d+(?:\,\d+)? \+(\d+)(?:\,\d+)? @@"`.
* Track the exact target file line number offset using the parsed start line.
* Pass `start_line` offset to `scan_text()`.
* Add `start_line` parameter to `scan_text()` (defaulting to 1).
* Inside `scan_text()`, calculate line number as `line_no = text.count("\n", 0, m.start()) + start_line`.

## Acceptance criteria (added by plan-review)

- A secret introduced in git history at a KNOWN line offset (not line 1) is reported at that exact
  `path:line` by `--history-only` scanning; the prior behavior reported `:1`.
- Working-tree scanning behavior is unchanged (regression: the existing tree/history tests still
  pass).
- No new dependency; stdlib only. `scan_text`'s `start_line` defaults to 1 so all existing callers
  are unaffected.

## Scope / risk (added by plan-review)

- IN-SCOPE, single file (`scan_secrets.py`) + one test. Remediation Risk: Low (bounded, well-tested,
  additive parameter with a safe default). No over-scope: this is exactly the feature split out of the
  earlier over-scoped execution, nothing more.

## Verification Plan

### Automated Tests
* Add `test_scan_history_reports_correct_offset` to `tests/test_scan_secrets.py`: plant a secret at a
  KNOWN offset in a committed-then-removed file and assert the reported line number matches exactly
  (not `:1`).
* Existing tree + history tests must still pass (no regression).
* Run `python3 -m unittest discover tests` and verify the full suite is green (currently 205 OK; this
  adds 1 test).

## Approval and execution gate

`reviewed`. Awaiting human approval to execute. Then: implement the `scan_history`/`scan_text`
offset tracking + the regression test, validate (full suite green), commit (never push), `git mv`
to executed/. Small mechanical change; does not self-approve.

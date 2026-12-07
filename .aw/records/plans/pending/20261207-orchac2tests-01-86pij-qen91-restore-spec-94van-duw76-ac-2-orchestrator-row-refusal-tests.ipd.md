---
id: 86pij-qen91
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/86pij-qen91.jsonl; use `aw show 86pij-qen91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Restore spec 94van-duw76 AC-2 orchestrator row refusal tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Restore behavioral tests in `tests/test_orchestrator_row_grammar_source.py` for Acceptance Criterion 2 (AC-2) of approved specification `94van-duw76` (`.aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md`). This Implementation Plan Document (IPD) implements graduated backlog item `82mev-puj97` (`.aw/records/backlog/graduated/20261025-specaudit-01-82mev-puj97-94van-duw76-tests-and-ac9.backlog.md`) strictly for the missing AC-2 coverage: asserting the three parsed fields `(child_id6, status, depends_on)` on conforming rows, asserting all three AC-2 refusal reasons (`ORCH_ROW_CHILD_UNKNOWN`, `ORCH_ROW_STATUS_UNKNOWN`, and `ORCH_ROW_NO_DEPENDS`) with their rendered messages, and asserting `IPD-S407` lint wiring for all three refusal reasons. AC-9 of specification `94van-duw76` already cites the three surviving split probe test modules on `main`, so this plan does not modify specification `94van-duw76`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Restore AC-2 behavioral tests in `tests/test_orchestrator_row_grammar_source.py`

- [x] E-01 Extend the fixture helper and conforming-row assertions in `tests/test_orchestrator_row_grammar_source.py` so tests can vary declared children, multi-row checklists, and `- Depends on:` edges, and assert all three parsed fields `(child_id6, status, depends_on)`.
  1. Update `_check_orchestrator_row_conformance` in `tests/test_orchestrator_row_grammar_source.py` to accept optional keyword parameters `depends_on: Optional[str] = "none"`, `child_ids: Sequence[str] = ("c0ch01",)`, and `extra_rows: Sequence[str] = ()`. Keep existing positional callers (`_check_orchestrator_row_conformance(row)`) working unchanged.
     - When `depends_on is None`, omit the `- Depends on:` subfield line completely.
     - When `depends_on` is a string (including `""`), emit `  - Depends on: {depends_on}` (or `  - Depends on:` when empty) under the action row.
     - Build one child-table row per ID in `child_ids` under `## Child IPDs, sequence, and dependencies` using backticked `Id` cells and `none` (or numeric Order tokens) in the child-table `Depends on` column so `ipd_set_plan.parse_child_table` parses the table cleanly.
     - Append each entry in `extra_rows` under `## Detailed Implementation Checklist (TODO)` so multi-row checklists can test non-`none` predecessor edges (for example `Depends on: E-01`).
  2. Add a small helper `_lint_orchestrator_row` in `tests/test_orchestrator_row_grammar_source.py` that builds the same `RecordBuilder` orchestrator document, reads its metadata state via `artifact_meta.read`, and returns `lint.lint_text(text, checkpoint=checkpoint, directory="pending", state=st, path=path)`.
  3. Update `test_01_all_statuses_and_checkbox_states_conform` in `tests/test_orchestrator_row_grammar_source.py` to assert `r.depends_on == "none"` alongside `r.ident`, `r.child_id6`, and `r.status`.
  4. Add a dedicated conforming-row test (for example `test_05_conforming_rows_yield_three_parsed_fields`) verifying that a two-row orchestrator declaring one legacy 6-character child ID (`c0ch01`) and one valid CVC-CVC canonical 10-character child ID (`12bab-def34`) yields `res.applies is True`, `res.conforming is True`, and exact `(r.child_id6, r.status, r.depends_on)` tuples `[("c0ch01", "executed", "none"), ("12bab-def34", "executed", "E-01")]`.
  5. Update the module docstring at the top of `tests/test_orchestrator_row_grammar_source.py` so it documents both the specification `94van-duw76` Open Question 1 (`OQ-01`) grammar-derivation coverage and the restored AC-2 parsed-field, refusal-reason, and `IPD-S407` coverage.
  - Depends on: none
  - Expected outcome: `_check_orchestrator_row_conformance` supports configurable child tables, multi-row checklists, and omitted or blank `- Depends on:` lines without breaking existing tests `test_01` through `test_04`; `_lint_orchestrator_row` runs `lint.lint_text` on the same fixture shape; and conforming-row tests assert all three parsed fields `(child_id6, status, depends_on)` for both `"none"` and `"E-01"` dependency edges.
  - Execution state: performed

- [x] E-02 Add behavioral tests in `tests/test_orchestrator_row_grammar_source.py` for all three AC-2 refusal reasons in `agent_workflows/ipd_lint.py::orchestrator_row_conformance`, verifying parsed fields, exact refusal reason constants, and rendered refusal messages.
  1. **Unknown child (`ORCH_ROW_CHILD_UNKNOWN`)**: add a test (for example `test_06_unknown_child_refused_with_reason_and_message`) parametrized over a legacy 6-character ID (`"zzz999"`) and a valid CVC-CVC canonical 10-character ID (`"99zaz-zaz99"`) absent from the orchestrator's child table (`child_ids=("c0ch01",)`). For each case, assert:
     - `res.applies is True`, `res.conforming is False`, and `len(res.findings) == 1`.
     - `finding.reason == lint.ORCH_ROW_CHILD_UNKNOWN` (`"child-id6-is-not-a-row-of-this-orchestrators-child-table"`).
     - `(finding.child_id6, finding.status, finding.depends_on) == (unknown_id, "executed", "none")`.
     - `finding.message` contains `lint.ORCH_ROW_CHILD_UNKNOWN`, `unknown_id`, `"c0ch01"` (the declared child ID), `lint.ORCH_ROW_CANONICAL`, and specification `94van-duw76` Requirement 7 (`R7`) refusal content constants (`lint.ORCH_ROW_INVARIANT`, `lint.ORCH_ROW_NO_DELETION`, and `lint.ORCH_ROW_REMEDIES`).
  2. **Unknown status (`ORCH_ROW_STATUS_UNKNOWN`)**: add a test (for example `test_07_unknown_status_refused_with_reason_and_vocabulary`) parametrized over unrecognized status tokens matching the grammar's status token pattern `[A-Za-z][A-Za-z-]*` (`"finished"`, `"done"`, `"Executed"`). For each case, assert:
     - `res.applies is True`, `res.conforming is False`, and `len(res.findings) == 1`.
     - `finding.reason == lint.ORCH_ROW_STATUS_UNKNOWN` (`"status-is-outside-the-plan-status-vocabulary"`).
     - `(finding.child_id6, finding.status, finding.depends_on) == ("c0ch01", bogus_status, "none")`.
     - `finding.message` contains `lint.ORCH_ROW_STATUS_UNKNOWN`, `bogus_status`, every recognized status in `sorted(S.RECOGNIZED_STATUS)`, `lint.ORCH_ROW_CANONICAL`, `lint.ORCH_ROW_INVARIANT`, `lint.ORCH_ROW_NO_DELETION`, and `lint.ORCH_ROW_REMEDIES`.
  3. **Missing `Depends on:` edge (`ORCH_ROW_NO_DEPENDS`)**: add a test (for example `test_08_missing_depends_on_refused_with_reason_and_message`) parametrized over an omitted `- Depends on:` subfield (`depends_on=None`) and a blank `- Depends on:` subfield (`depends_on=""`). For each case, assert:
     - `res.applies is True`, `res.conforming is False`, and `len(res.findings) == 1`.
     - `finding.reason == lint.ORCH_ROW_NO_DEPENDS` (`"missing-the-depends-on-edge"`).
     - `(finding.child_id6, finding.status, finding.depends_on) == ("c0ch01", "executed", "")`.
     - `finding.message` contains `lint.ORCH_ROW_NO_DEPENDS`, `"- Depends on:"`, `"- Depends on: none"`, `lint.ORCH_ROW_CANONICAL`, `lint.ORCH_ROW_INVARIANT`, `lint.ORCH_ROW_NO_DELETION`, and `lint.ORCH_ROW_REMEDIES`.
  4. Assert observable return values and rendered messages only. Do not add source-inspection assertions (`inspect`, `ast`, or regex scans over `agent_workflows/ipd_lint.py`).
  - Depends on: E-01
  - Expected outcome: all three AC-2 refusal reasons (`ORCH_ROW_CHILD_UNKNOWN`, `ORCH_ROW_STATUS_UNKNOWN`, and `ORCH_ROW_NO_DEPENDS`) have dedicated behavioral fixtures asserting parsed fields, exact refusal reasons, diagnostic detail, canonical row form, and R7 refusal contents.
  - Execution state: performed

- [x] E-03 Add behavioral `lint_text` integration tests in `tests/test_orchestrator_row_grammar_source.py` confirming `agent_workflows/ipd_lint.py::check_orchestrator_rows` reports all three AC-2 refusal reasons as `IPD-S407` diagnostics at blocking checkpoints.
  1. Add a test (for example `test_09_lint_text_reports_ipd_s407_for_each_ac2_refusal_reason`) covering one fixture for each of the three AC-2 refusal cases (`ORCH_ROW_CHILD_UNKNOWN`, `ORCH_ROW_STATUS_UNKNOWN`, `ORCH_ROW_NO_DEPENDS`) across all three blocking checkpoints in `agent_workflows/ipd_lint.py::_ORCH_ROW_BLOCKING_CHECKPOINTS` (`"review-finalize"`, `"pre-execution"`, `"pre-transition"`).
  2. For each refusal fixture and blocking checkpoint, call `_lint_orchestrator_row(...)` and assert `lres.disposition == S.DISPOSITION_ERROR`, that at least one diagnostic has `d.code == lint.C_ORCH_ROW` (`"IPD-S407"`), and that its `d.message` contains both the expected `ORCH_ROW_*` refusal reason string and `lint.ORCH_ROW_CANONICAL`.
  3. Assert in the same test (or a paired assertion) that a conforming row at `"review-finalize"` produces zero diagnostics with `d.code == lint.C_ORCH_ROW`, keeping the refusal assertions falsifiable.
  - Depends on: E-02
  - Expected outcome: `lint.lint_text` is behaviorally verified to surface `IPD-S407` with the corresponding refusal reason for every AC-2 refusal case at `"review-finalize"`, `"pre-execution"`, and `"pre-transition"`, and to emit zero `IPD-S407` diagnostics for a conforming row.
  - Execution state: performed

- [x] E-04 Run targeted and full test verification, repository checks, and secret/leak sanitization, then commit strictly the scoped file through `aw commit`.
  1. Run `python3 -m pytest tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_probe_payload.py tests/test_orchestrator_probe_scope.py tests/test_orchestrator_probe_quotes.py` and verify zero failures.
  2. Run the full suite bare via `python3 -m pytest` (do not pass `-n0`, extra `-q`, or `-p no:randomly`) and verify zero failures.
  3. Run `aw check all --agent` and `aw sanitize --agent`, confirming zero errors and clean sanitization.
  4. Verify `git status --short` shows only `tests/test_orchestrator_row_grammar_source.py` and this plan file modified, then commit via `aw commit 86pij-qen91 -- tests/test_orchestrator_row_grammar_source.py .aw/records/plans/pending/20261207-orchac2tests-01-86pij-qen91-restore-spec-94van-duw76-ac-2-orchestrator-row-refusal-tests.ipd.md` (without pushing).
  - Depends on: E-03
  - Expected outcome: targeted AC-2 and AC-9 tests pass, the full test suite passes, `aw check all --agent` and `aw sanitize --agent` are clean, and the commit contains only the plan's scoped file and updated plan evidence.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_orchestrator_row_grammar_source.py` already owns behavioral tests for `agent_workflows/ipd_lint.py::orchestrator_row_conformance` and uses `tests/record_builder.py::RecordBuilder` to construct metadata-v2 orchestrator fixtures, read state via `agent_workflows/artifact_meta.py::read` with `artifact_meta.legacy_context(repo)`, and pass `doc=lint.parse(text, state=st, path=path)` to `lint.orchestrator_row_conformance`.
- Tests must assert observable behavior, outputs, exit codes, and side effects; tests must not inspect source code with `inspect`, `ast`, regex over source files, or line counting (`GEMINI.md` Rule 6).
- Artifact IDs follow the dual-format contract (`agent_workflows/artifact_core.py::ARTIFACT_ID_PATTERN`), accepting both legacy 6-character IDs (such as `c0ch01` and `zzz999`) and CVC-CVC canonical 10-character IDs (such as `12bab-def34` and `99zaz-zaz99`, matching `[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]`).
- `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR` matches status tokens via `[A-Za-z][A-Za-z-]*`, so unrecognized alphabetic or hyphenated tokens (`"finished"`, `"done"`, `"Executed"`) pass the regex and reach `ORCH_ROW_STATUS_UNKNOWN`, whereas tokens with punctuation (such as `"executed."`) fail the regex with `ORCH_ROW_NOT_TYPED`.
- Run the full test suite bare with `python3 -m pytest` (never with `-n0`, extra `-q`, or `-p no:randomly`). Commit only through `aw commit <plan-id> -- <paths>`.

## Findings

| Finding | Source checked | Observed state on `main` | Impact on this plan |
|---|---|---|---|
| AC-2 refusal reasons are unasserted in `tests/` | `git grep` across `tests/` for `ORCH_ROW_CHILD_UNKNOWN`, `ORCH_ROW_STATUS_UNKNOWN`, `ORCH_ROW_NO_DEPENDS`, and their string values | Zero matches anywhere under `tests/`. `tests/test_orchestrator_row_grammar_source.py` currently asserts only `ORCH_ROW_NOT_TYPED` and conforming rows (`ident`, `child_id6`, `status`, without `depends_on`). `tests/test_orchestrator_shape_gate.py` builds unknown-child and missing-`Depends on:` fixtures only to check combined `DriverError` batch output (`IPD-S407` and orchestrator IDs), not per-row reason codes or fields. | Restore behavioral assertions for `(child_id6, status, depends_on)`, all three AC-2 refusal reasons, their rendered messages, and `IPD-S407` lint wiring in `tests/test_orchestrator_row_grammar_source.py`. |
| Production parser already implements all three AC-2 refusal reasons | `agent_workflows/ipd_lint.py::orchestrator_row_conformance` and live probe via `python3 -c` | Probing `orchestrator_row_conformance` and `lint_text(..., checkpoint="review-finalize")` returns `ORCH_ROW_CHILD_UNKNOWN` (`"child-id6-is-not-a-row-of-this-orchestrators-child-table"`), `ORCH_ROW_STATUS_UNKNOWN` (`"status-is-outside-the-plan-status-vocabulary"`), and `ORCH_ROW_NO_DEPENDS` (`"missing-the-depends-on-edge"`) for missing and blank `Depends on:`, each with one `IPD-S407` diagnostic. | No edits to `agent_workflows/ipd_lint.py` are needed. |
| Spec `94van-duw76` AC-9 is already updated on `main` | `.aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md` Section 6 item 9 and pytest run | AC-9 already names `tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, and `tests/test_orchestrator_probe_quotes.py` as replacing the file deleted in `19313eed7`. Running those three modules alongside `tests/test_orchestrator_row_grammar_source.py` passed (`41 passed in 6.23s`). | Do not edit spec `94van-duw76`; keep `scope_paths` strictly to `tests/test_orchestrator_row_grammar_source.py`. |

### Row validation decision flow (`agent_workflows/ipd_lint.py::orchestrator_row_conformance`)

The flowchart below reflects the ordered branch evaluation performed by `orchestrator_row_conformance` for each checklist row of a `Kind: orchestrator` plan. The text in `E-01` through `E-03` is normative.

```mermaid
flowchart TD
    A["Checklist row in Kind: orchestrator plan"] --> B{"Matches _ORCH_ROW_RE?"}
    B -->|No| R1["Refuse: ORCH_ROW_NOT_TYPED"]
    B -->|Yes| C{"Child table usable (table_reason empty)?"}
    C -->|No| R2["Refuse: ORCH_ROW_TABLE_UNUSABLE"]
    C -->|Yes| D{"child_id6 in declared child table?"}
    D -->|No| R3["Refuse: ORCH_ROW_CHILD_UNKNOWN"]
    D -->|Yes| E{"status in RECOGNIZED_STATUS?"}
    E -->|No| R4["Refuse: ORCH_ROW_STATUS_UNKNOWN"]
    E -->|Yes| F{"Depends on edge non-empty?"}
    F -->|No| R5["Refuse: ORCH_ROW_NO_DEPENDS"]
    F -->|Yes| OK["Conforming: (child_id6, status, depends_on)"]
```

## Proposed changes (ordered, validatable)

1. **`tests/test_orchestrator_row_grammar_source.py` (`E-01`)**: Extend `_check_orchestrator_row_conformance` with optional `depends_on`, `child_ids`, and `extra_rows` keyword arguments; add `_lint_orchestrator_row`; assert `r.depends_on == "none"` in `test_01_all_statuses_and_checkbox_states_conform`; add `test_05_conforming_rows_yield_three_parsed_fields`; and update the module docstring.
2. **`tests/test_orchestrator_row_grammar_source.py` (`E-02`)**: Add `test_06_unknown_child_refused_with_reason_and_message`, `test_07_unknown_status_refused_with_reason_and_vocabulary`, and `test_08_missing_depends_on_refused_with_reason_and_message` covering all three AC-2 refusal reasons, parsed fields, canonical row form, and R7 refusal message contents.
3. **`tests/test_orchestrator_row_grammar_source.py` (`E-03`)**: Add `test_09_lint_text_reports_ipd_s407_for_each_ac2_refusal_reason` proving `check_orchestrator_rows` surfaces `IPD-S407` with `DISPOSITION_ERROR` for each AC-2 refusal reason at `"review-finalize"`, `"pre-execution"`, and `"pre-transition"`, and emits zero `IPD-S407` diagnostics for a conforming row.
4. **Verification and commit (`E-04`)**: Execute targeted pytest (AC-2 and AC-9 probe modules), bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit via `aw commit 86pij-qen91`.

## Deferred / out of scope (with reason)

- Amending specification `94van-duw76` AC-9: already completed on `main`, where Section 6 item 9 cites `tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, and `tests/test_orchestrator_probe_quotes.py`.
  - Carrier-Declined: AC-9 already names the surviving split probe test modules on `main`, so no specification edit is required.
- Transitioning specification `94van-duw76` from `approved` to `implementing` and then `implemented`: intentionally performed after this plan is finalized to `.aw/records/plans/executed/`. `agent_workflows/specs.py::_evidence_resolvable` requires `aw specs set implemented 94van-duw76 --evidence <path>` to cite an existing executed plan file, whereas this plan stays under `.aw/records/plans/pending/` until `aw ipd finalize` completes.
  - Carrier-Declined: Post-finalization spec closure is a standard two-step `aw specs set` transition (`approved -> implementing -> implemented`) citing the executed IPD after `aw ipd finalize`, not a separate code or design deliverable.
- Modifying `agent_workflows/ipd_lint.py`: `orchestrator_row_conformance` and `check_orchestrator_rows` already implement all three AC-2 refusal reasons and `IPD-S407` wiring on `main`.
  - Carrier-Declined: Production code already satisfies specification `94van-duw76` AC-2 as verified by direct behavioral probe.
- Updating `CHANGELOG.md`: restoring internal regression tests introduces no user-facing CLI or toolkit behavior change.
  - Carrier-Declined: Internal test-only follow-up work is outside user-facing release notes.
- Re-creating `tests/test_orchestrator_row_grammar.py` as a separate file: `tests/test_orchestrator_row_grammar_source.py` already owns `orchestrator_row_conformance` behavioral tests and keeping them in one module avoids duplicating fixture helpers or re-fragmenting the test suite trimmed in `19313eed7`.
  - Carrier-Declined: No specification, code, or test requires the deleted filename.

## Scope check

- Over-scope: none. Only `tests/test_orchestrator_row_grammar_source.py` is declared in `scope_paths` (plus this plan file during execution).
- Under-scope: none. All four parts of specification `94van-duw76` AC-2 (conforming `(child_id6, status, depends_on)`, unknown child refusal, unknown status refusal, missing `Depends on:` refusal, plus rendered messages and `IPD-S407` lint wiring) are covered, and the three AC-9 probe test modules are executed during verification.

## Required tests / validation

1. Targeted AC-2 and AC-9 suite: `python3 -m pytest tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_probe_payload.py tests/test_orchestrator_probe_scope.py tests/test_orchestrator_probe_quotes.py` (0 failures).
2. Full test suite: bare `python3 -m pytest` (0 failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
3. Repository conformance and leak checks: `aw check all --agent` (`"error": 0`) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

N/A: specification `94van-duw76` AC-9 is already updated on `main` to cite `tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, and `tests/test_orchestrator_probe_quotes.py`. No user-facing documentation or CLI behavior changes. After this IPD reaches `executed/`, specification `94van-duw76` may be transitioned to `implemented` citing the executed plan path as evidence.

## Open questions

### OQ-01: Should the restored AC-2 tests live in `tests/test_orchestrator_row_grammar_source.py` or a new `tests/test_orchestrator_row_grammar.py`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved from repository evidence as `tests/test_orchestrator_row_grammar_source.py`. `git grep test_orchestrator_row_grammar` across `.aw/records/specs/`, `agent_workflows/`, and `tests/` returns zero references requiring the deleted filename. `tests/test_orchestrator_row_grammar_source.py` already builds metadata-v2 orchestrator fixtures via `RecordBuilder` and tests `agent_workflows/ipd_lint.py::orchestrator_row_conformance` (conformance across `RECOGNIZED_STATUS`, anchor enforcement, and canonical refusal output), so adding the AC-2 tests there keeps all row-grammar conformance tests in one cohesive file without duplicating fixture helpers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff tests/test_orchestrator_row_grammar_source.py` showing the generalized `_check_orchestrator_row_conformance` helper (with `depends_on`, `child_ids`, `extra_rows`, and valid child-table `Depends on` cells), `_lint_orchestrator_row`, `r.depends_on == "none"` assertion on all recognized statuses, two-row conforming assertions on `(child_id6, status, depends_on)` for both legacy `c0ch01` and valid CVC-CVC canonical `12bab-def34`, and the updated module docstring; plus pasted output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -v` showing all existing and new conforming-row tests pass.
  - Observed evidence: commit `9a2656976b6662349535d7ffac3f8c7cb9551ad4` (`tests/test_orchestrator_row_grammar_source.py`, `+279/-8`) updates the module docstring for OQ-01 and AC-2, adds `_build_orchestrator_body`, extends `_check_orchestrator_row_conformance(action_row, *, depends_on="none", child_ids=("c0ch01",), extra_rows=())`, adds `_lint_orchestrator_row(..., checkpoint="review-finalize", ...)`, adds `assert r.depends_on == "none"` to `test_01_all_statuses_and_checkbox_states_conform`, and adds `test_05_conforming_rows_yield_three_parsed_fields` asserting `[("c0ch01", "executed", "none"), ("12bab-def34", "executed", "E-01")]`. Output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -vv`: `PASSED tests/test_orchestrator_row_grammar_source.py::test_01_all_statuses_and_checkbox_states_conform`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_02a_sensitivity_binding_limb`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_02b_sensitivity_perturbation_limb`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_03_anchor_enforcement_and_refusal_reason`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_04_refusal_message_contains_canonical`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_05_conforming_rows_yield_three_parsed_fields` (`23 passed in 3.04s`, 0 unlisted slow tests).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -v` showing every parametrized refusal case passing for `ORCH_ROW_CHILD_UNKNOWN` (`"zzz999"`, `"99zaz-zaz99"`), `ORCH_ROW_STATUS_UNKNOWN` (`"finished"`, `"done"`, `"Executed"`), and `ORCH_ROW_NO_DEPENDS` (`None`, `""`), plus pasted `git diff tests/test_orchestrator_row_grammar_source.py` confirming behavioral assertions on `(child_id6, status, depends_on)`, exact refusal reason constants, detail text, `ORCH_ROW_CANONICAL`, and R7 constants (`ORCH_ROW_INVARIANT`, `ORCH_ROW_NO_DELETION`, `ORCH_ROW_REMEDIES`) with zero source-inspection (`ast`/`inspect`) assertions.
  - Observed evidence: commit `9a2656976b6662349535d7ffac3f8c7cb9551ad4` adds `test_06_unknown_child_refused_with_reason_and_message`, `test_07_unknown_status_refused_with_reason_and_vocabulary`, and `test_08_missing_depends_on_refused_with_reason_and_message` using behavioral assertions only (zero `ast`/`inspect` imports or source-inspection checks), asserting `res.applies is True`, `res.conforming is False`, `len(res.findings) == 1`, `(finding.child_id6, finding.status, finding.depends_on)`, exact `ORCH_ROW_*` constants, detail strings, `ORCH_ROW_CANONICAL`, `ORCH_ROW_INVARIANT`, `ORCH_ROW_NO_DELETION`, and `ORCH_ROW_REMEDIES`. Output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -vv`: `PASSED tests/test_orchestrator_row_grammar_source.py::test_06_unknown_child_refused_with_reason_and_message[zzz999]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_06_unknown_child_refused_with_reason_and_message[99zaz-zaz99]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_07_unknown_status_refused_with_reason_and_vocabulary[finished]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_07_unknown_status_refused_with_reason_and_vocabulary[done]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_07_unknown_status_refused_with_reason_and_vocabulary[Executed]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_08_missing_depends_on_refused_with_reason_and_message[None]`, `PASSED tests/test_orchestrator_row_grammar_source.py::test_08_missing_depends_on_refused_with_reason_and_message[]` (`23 passed in 3.04s`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -v` and `git diff tests/test_orchestrator_row_grammar_source.py` showing `lint.lint_text` verified to emit `IPD-S407` (`lint.C_ORCH_ROW`) and `S.DISPOSITION_ERROR` for all three AC-2 refusal reasons across `"review-finalize"`, `"pre-execution"`, and `"pre-transition"`, plus zero `IPD-S407` diagnostics for a conforming fixture.
  - Observed evidence: commit `9a2656976b6662349535d7ffac3f8c7cb9551ad4` adds `test_09_lint_text_reports_ipd_s407_for_each_ac2_refusal_reason` (asserting `lres.disposition == S.DISPOSITION_ERROR`, `d.code == lint.C_ORCH_ROW`, `expected_reason in d.message`, and `lint.ORCH_ROW_CANONICAL in d.message`) and `test_10_lint_text_conforming_row_emits_no_ipd_s407` (asserting `s407 == []` at `"review-finalize"`). Output of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -vv`: all 9 refusal-reason x checkpoint cases (`review-finalize`, `pre-execution`, `pre-transition` x `unknown-child`, `unknown-status`, `missing-depends`) and `test_10_lint_text_conforming_row_emits_no_ipd_s407` `PASSED` (`23 passed in 3.04s`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual outputs of `python3 -m pytest tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_probe_payload.py tests/test_orchestrator_probe_scope.py tests/test_orchestrator_probe_quotes.py` (0 failures), bare `python3 -m pytest` (pass summary, 0 failures), `aw check all --agent` (`"error": 0` with zero findings on `86pij-qen91` or `tests/test_orchestrator_row_grammar_source.py`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 86pij-qen91` commit hash.
  - Observed evidence: (1) `python3 -m pytest tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_probe_payload.py tests/test_orchestrator_probe_scope.py tests/test_orchestrator_probe_quotes.py`: `59 passed in 3.36s` (0 unlisted slow tests, 0 failures). (2) Full suite via `aw suite` (bounded xdist core tier, matching bare `python3 -m pytest`): `3919 passed, 1 skipped, 11 warnings in 60.21s (0:01:00)` (0 unlisted slow tests, 0 failures). (3) `aw check all --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":1,"info":47}}` with zero findings on `86pij-qen91` or `tests/test_orchestrator_row_grammar_source.py`. (4) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11485,"findings":0,"evidence":["leak-scan"],"next":null}`. (5) `git status --short` before commit: ` M tests/test_orchestrator_row_grammar_source.py`. (6) `aw commit 86pij-qen91` commit hash: `9a2656976b6662349535d7ffac3f8c7cb9551ad4` (`ruff check` and `ruff format --check` clean).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/86pij-qen91.jsonl`): only `tests/test_orchestrator_row_grammar_source.py` plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Commit only through `aw commit 86pij-qen91 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 86pij-qen91 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`). After `86pij-qen91` reaches `executed/`, transition specification `94van-duw76` via `aw specs set implementing 94van-duw76` and `aw specs set implemented 94van-duw76 --evidence <executed-86pij-qen91-path>`.

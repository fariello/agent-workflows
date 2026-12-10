---
id: 76dar-zut26
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/76dar-zut26.jsonl; use `aw show 76dar-zut26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document main_checkout and local_inputs in spec 41tav-mey84, DECISIONS.md, and plans README

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 3 of graduated backlog item `61yor-giy46` (`.aw/records/backlog/graduated/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) by documenting the shipped `main_checkout` and `local_inputs` Implementation Plan Document (IPD) metadata fields, lint rules, runner execution behavior, and `aw work begin` behavior in specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`, and running whole-Set validation checks.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Specification, decision record, and user documentation sync

- [ ] E-01 Amend `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md#4.4 Plan metadata, front-matter mirror, and event log (spec \`45xew-rij49\` 4.1-4.2)` to document optional fields `Main-Checkout` (`main_checkout: required`, paired with `attended: required`) and `Local-Inputs` (`local_inputs`, list of concrete repo-relative file paths), their `IPD-M104` validation rules, and runner / `aw work begin` handling, and record the amendment note via `aw specs note 41tav-mey84 --message ...`.
  - Depends on: none
  - Expected outcome: Section 4.4 of `41tav-mey84` accurately specifies `main_checkout` and `local_inputs` beside `Attended` (matching the shipped contracts of `40yav-sod75` and `32gob-zos43`) without altering unrelated requirements, and `.aw/records/meta/41tav-mey84.jsonl` records the dated amendment note.
  - Execution state: pending

- [ ] E-02 Add a dated addendum note to `DECISIONS.md` entry `D176` explaining that ordinary `attended: required` plans remain isolated in worktrees per D176, while `main_checkout: required` opts into non-isolated main-checkout execution (with clean-base, hardened-profile, and peer-driver guards) and `local_inputs` stages declared gitignored files into isolated lanes (citing backlog `61yor-giy46` and Set `fixisolrunner`).
  - Depends on: E-01
  - Expected outcome: `DECISIONS.md` D176 reflects the shipped behavior clearly without em or en dashes and without contradicting the interim `qchan` rule.
  - Execution state: pending

- [ ] E-03 Update `.aw/records/plans/README.md` (`### Transitioning status and updating fields`) to document `--attended`, `--main-checkout`, and `--local-inputs` on `aw ipd scaffold`, `aw ipd set`, and `aw set`, and explain when to use `local_inputs` versus `main_checkout: required`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/plans/README.md` documents the CLI flags and usage rules accurately in plain prose without em or en dashes.
  - Execution state: pending

### Task group 2: Whole-Set validation

- [ ] E-04 Run whole-Set validation across the combined output of `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`: targeted schema/CLI/runner/staging pytest modules, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, the bare core test suite, `aw check all --agent`, and `aw sanitize --agent` report clean passing results with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Specification amendment workflow (`41tav-mey84`)**: Historical amendments to `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4 (such as `Attended` on 2026-10-17/18 and `Review-Depth` on 2026-10-25) update Section 4.4 prose directly and append a dated history note using `aw specs note 41tav-mey84 --message "..."` (which updates `.aw/records/meta/41tav-mey84.jsonl`).
- **Isolating spec edits to a dedicated child**: Editing an implemented or approved specification triggers the spec-edit acknowledgement gate in unattended runner runs (specification `76hik-sih74` Section 2.5c). Keeping specification and documentation sync in Order 03 lets Orders 01 (`40yav-sod75`) and 02 (`32gob-zos43`) run without `--ack-spec-edits`.
- **Prose style (`GEMINI.md` Rule 3 and technical writing standard)**: User-facing documentation (`.aw/records/plans/README.md`, `DECISIONS.md`, and specification prose) must use plain hyphens, colons, or parentheses rather than em or en dashes, and must follow `.aw/system/workflows/technical-writing/technical-writing.md`.
- **Whole-Set verification ownership**: Per the orchestrator coverage contract (`76hik-sih74` 2.5b), the final child in a Set (`76dar-zut26`) runs whole-Set validation across the combined changes of all preceding children (`40yav-sod75` and `32gob-zos43`).

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Specification `41tav-mey84` Section 4.4 | Documents optional field `Attended` (`attended: required`) and states that runners open an interactive session in the item's worktree; does not document `Main-Checkout` or `Local-Inputs`. | Amend Section 4.4 to specify `Main-Checkout` (`main_checkout: required`, paired with `attended: required`) and `Local-Inputs` (`local_inputs`), and record the amendment via `aw specs note 41tav-mey84`. |
| `DECISIONS.md` entry `D176` | States that attended plans run in their own lane worktree, with no note explaining the explicit opt-in for main-checkout execution or gitignored local-input staging. | Append a concise dated addendum under `D176` explaining `main_checkout: required` and `local_inputs` and preserving default isolation for ordinary attended plans. |
| `.aw/records/plans/README.md` | Lists `--from-backlog`, `--from-spec`, `--blocks-release`, `--priority`, and `--work-kind` under `### Transitioning status and updating fields`, omitting `--attended`, `--main-checkout`, and `--local-inputs`. | Document `--attended`, `--main-checkout`, and `--local-inputs` and state when to use `local_inputs` versus `main_checkout: required`. |

## Proposed changes (ordered, validatable)

### Documentation and specification authority relationships

The entity-relationship diagram below shows how the three documentation targets (`SPEC_41TAV_MEY84` for specification `41tav-mey84` Section 4.4, `DECISIONS_D176` for `DECISIONS.md` D176, and `PLANS_README` for `.aw/records/plans/README.md`) relate to each other when synchronizing the behavior implemented by `40yav-sod75` and `32gob-zos43`. The text below and `E-01` through `E-04` are normative.

```mermaid
erDiagram
    SPEC_41TAV_MEY84 ||--o{ DECISIONS_D176 : "records rationale in"
    SPEC_41TAV_MEY84 ||--o{ PLANS_README : "summarizes operator CLI in"
    DECISIONS_D176 ||--o{ PLANS_README : "aligns isolation rule with"
```

### Detailed changes

1. **`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (`E-01`)**:
   - Under `### 4.4 Plan metadata, front-matter mirror, and event log (spec \`45xew-rij49\` 4.1-4.2)`, immediately after the ``Optional field: `Attended` `` paragraph, add concise normative paragraphs for:
     - `Optional field: Main-Checkout` (`main_checkout: required` in `.aw/records/meta/<id6>.jsonl`, set or cleared via `--main-checkout required|-` on `aw ipd scaffold`, `aw ipd set`, and `aw set`, including status-omitted single-selector updates; only `"required"` is valid; requires `attended: required`, refusing unpaired sets or clearing `--attended -` without `--main-checkout -` as exit 2 / `IPD-M104`; disables worktree isolation on interactive execute runs in `agent_workflows/runner_shared.py::execute_item_core` and `aw work begin`, subject to clean-tracked-base even under `--no-self-finalize`, hardened-profile, and peer-driver fail-closed guards).
     - `Optional field: Local-Inputs` (`local_inputs` list of concrete repo-relative file paths in `.aw/records/meta/<id6>.jsonl`, set or cleared via `--local-inputs <csv>|-` including status-omitted single-selector updates; rejects empty values, directories/trailing separators, `.` segments, `..`, case-insensitive `.git`, absolute or `^[A-Za-z]:` drive paths, control characters, and globs as exit 2 / `IPD-M104`; validated before allocation in `aw work begin` and staged in two phases as read-only `0444` copies into isolated lane worktrees with SHA-256 manifest `.aw/state/local-inputs-staged.json` before prompt build and launch, refusing git-tracked or unexplained pre-existing lane files, preserving worker-modified copies, and failing closed if any declared file is absent or invalid).
   - Run `aw specs note 41tav-mey84 --message "Section 4.4 amended (fixisolrunner 76dar-zut26 E-01, backlog 61yor-giy46): document optional main_checkout and local_inputs fields and runner/work-begin handling."`.
2. **`DECISIONS.md` (`E-02`)**:
   - Under `### D176. Attended plans open an interactive agent session (interim, until runner turns can ask questions)`, append a dated addendum bullet clarifying that ordinary `attended: required` plans keep worktree isolation by default, while plans requiring main-checkout execution declare `main_checkout: required` and plans requiring gitignored main-checkout files inside an isolated lane declare `local_inputs` (backlog `61yor-giy46`, Set `fixisolrunner`).
3. **`.aw/records/plans/README.md` (`E-03`)**:
   - Under `### Transitioning status and updating fields`, document `--attended required|-`, `--main-checkout required|-`, and `--local-inputs <paths>|-` (including status-omitted single-selector updates such as `aw ipd set --main-checkout required <id6>` and `aw ipd set --local-inputs <paths> <id6>`), and add a short paragraph distinguishing when to declare `local_inputs` (stays isolated) versus `main_checkout: required` (runs directly in the main checkout with clean-base, hardened-profile, and peer-driver guards).
4. **Whole-Set validation (`E-04`)**:
   - Run the combined test suite covering `40yav-sod75` and `32gob-zos43` (`tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_runner_shared.py`), bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Code implementation of metadata fields, linting, and CLI flags: owned by prerequisite child `40yav-sod75` (Order 01).
  - Carrier: 40yav-sod75
  - Carrier-Evidence: .aw/records/plans/executed/20261209-fixisolrunner-01-40yav-sod75-register-main-checkout-and-local-inputs-ipd-metadata-fields.ipd.md
- Code implementation of runner isolation, local-input staging, and `aw work begin`: owned by prerequisite child `32gob-zos43` (Order 02).
  - Carrier: 32gob-zos43
  - Carrier-Evidence: .aw/records/plans/executed/20261209-fixisolrunner-02-32gob-zos43-honor-main-checkout-non-isolated-execution-and-stage-local-i.ipd.md

## Scope check

- Over-scope: none; modifies only specification `41tav-mey84` (and its metadata log via `aw specs note`), `DECISIONS.md`, and `.aw/records/plans/README.md`.
- Under-scope: none for documentation sync and whole-Set verification.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_ipd_authoring.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_attended_session.py tests/test_lane_local_inputs.py tests/test_isolation_per_action.py tests/test_attended_first_class_and_drain_fixes.py tests/test_runner_shared.py`
2. `python3 -m pytest` (bare core suite)
3. `aw check all --agent`
4. `aw sanitize --agent`
5. `aw show 41tav-mey84 --history` (confirming the recorded amendment note) and `aw specs check`
6. `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-03-76dar-zut26-document-main-checkout-and-local-inputs-in-spec-41tav-mey84.ipd.md`

## Spec / documentation sync

This plan performs the specification and documentation sync for Set `fixisolrunner`: `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`.

## Open questions

None. All documented fields, validation rules, and runner behaviors are fixed by prerequisite children `40yav-sod75` and `32gob-zos43`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git diff -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` hunks showing Section 4.4 `Main-Checkout` and `Local-Inputs` paragraphs (matching the `40yav-sod75` and `32gob-zos43` contracts without em or en dashes), the trailing entry of `aw show 41tav-mey84 --history` confirming the recorded `aw specs note`, and clean `aw specs check` output.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the `git diff -- DECISIONS.md` hunk showing the dated D176 addendum referencing backlog `61yor-giy46` and Set `fixisolrunner` in plain prose without em or en dashes.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the `git diff -- .aw/records/plans/README.md` hunk showing `--attended`, `--main-checkout`, and `--local-inputs` documentation (including status-omitted single-selector usage) and usage guidance without em or en dashes.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the passing pytest output naming `tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_runner_shared.py`, plus the bare `python3 -m pytest` pass summary line, `aw check all --agent` clean status output, `aw sanitize --agent` clean status output, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-03-76dar-zut26-document-main-checkout-and-local-inputs-in-spec-41tav-mey84.ipd.md` conforming output.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/76dar-zut26.jsonl`) and after prerequisite child `32gob-zos43` reaches `executed`. Open questions: none. Note for unattended runner execution: this plan modifies implemented specification `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, so unattended execution may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/76dar-zut26.jsonl`): `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/meta/41tav-mey84.jsonl`, `DECISIONS.md`, `.aw/records/plans/README.md`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-04`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 76dar-zut26 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 76dar-zut26 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).

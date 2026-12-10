---
id: 76dar-zut26
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/76dar-zut26.jsonl; use `aw show 76dar-zut26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document main_checkout and local_inputs in spec 41tav-mey84, DECISIONS.md, and plans README

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 3 of graduated backlog item `61yor-giy46` (`.aw/records/backlog/graduated/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) by documenting the shipped `main_checkout` and `local_inputs` Implementation Plan Document (IPD) metadata fields, lint rules, runner execution behavior, and `aw work begin` behavior in specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`, and running whole-Set validation checks.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Specification, decision record, and user documentation sync

- [x] E-01 Amend `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md#4.4 Plan metadata, front-matter mirror, and event log (spec \`45xew-rij49\` 4.1-4.2)` to document optional fields `Main-Checkout` (`main_checkout: required`, paired with `attended: required`) and `Local-Inputs` (`local_inputs`, list of concrete repo-relative file paths), their `IPD-M104` validation rules, and runner / `aw work begin` handling, and record the amendment note via `aw specs note 41tav-mey84 --message ...`.
  - Depends on: none
  - Expected outcome: Section 4.4 of `41tav-mey84` accurately specifies `main_checkout` and `local_inputs` beside `Attended` (matching the shipped contracts of `40yav-sod75` and `32gob-zos43`) without altering unrelated requirements, and `.aw/records/meta/41tav-mey84.jsonl` records the dated amendment note.
  - Execution state: performed

- [x] E-02 Add a dated addendum note to `DECISIONS.md` entry `D176` explaining that ordinary `attended: required` plans remain isolated in worktrees per D176, while `main_checkout: required` opts into non-isolated main-checkout execution (with clean-base, hardened-profile, and peer-driver guards) and `local_inputs` stages declared gitignored files into isolated lanes (citing backlog `61yor-giy46` and Set `fixisolrunner`).
  - Depends on: E-01
  - Expected outcome: `DECISIONS.md` D176 reflects the shipped behavior clearly without em or en dashes and without contradicting the interim `qchan` rule.
  - Execution state: performed

- [x] E-03 Update `.aw/records/plans/README.md` (`### Transitioning status and updating fields`) to document `--attended`, `--main-checkout`, and `--local-inputs` on `aw ipd scaffold`, `aw ipd set`, and `aw set`, and explain when to use `local_inputs` versus `main_checkout: required`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/plans/README.md` documents the CLI flags and usage rules accurately in plain prose without em or en dashes.
  - Execution state: performed

### Task group 2: Whole-Set validation

- [x] E-04 Run whole-Set validation across the combined output of `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`: targeted schema/CLI/runner/staging pytest modules, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All targeted tests, the bare core test suite, `aw check all --agent`, and `aw sanitize --agent` report clean passing results with zero regressions.
  - Execution state: performed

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

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` hunks showing Section 4.4 `Main-Checkout` and `Local-Inputs` paragraphs (matching the `40yav-sod75` and `32gob-zos43` contracts without em or en dashes), the trailing entry of `aw show 41tav-mey84 --history` confirming the recorded `aw specs note`, and clean `aw specs check` output.
  - Observed evidence:
    `git diff -U1 -- .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (exit 0; 0 em or en dashes verified):
    ```diff
    diff --git a/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md b/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    index db6933060..2176c79aa 100644
    --- a/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    +++ b/.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    @@ -161,2 +161,6 @@ Optional field: `Attended` (amended 2026-10-17, direct fix, no plan; CLI flag ad

    +Optional field: `Main-Checkout` (amended 2026-12-09, Set `fixisolrunner`, plans `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`, backlog `61yor-giy46`). `main_checkout: required` in `.aw/records/meta/<id6>.jsonl` declares that an attended plan MUST execute directly in the main checkout without worktree isolation. Operators set it on `aw ipd scaffold --attended required --main-checkout required`, or set and clear it with `--main-checkout required|-` on `aw ipd set` (including status-omitted single-selector updates such as `aw ipd set --main-checkout required <id6>`) and `aw set` when targeting plans. Only `"required"` (case-insensitive) is accepted; any other value is a metadata error (`IPD-M104`). `Main-Checkout: required` MUST be paired with `Attended: required`: `aw ipd scaffold`, `aw ipd set`, and `aw set` MUST refuse an unpaired `--main-checkout required`, a non-plan target, or clearing `--attended -` while `main_checkout: required` remains active (unless `--main-checkout -` is passed in the same call) at exit 2 before writing any record, and `aw ipd lint` MUST emit `IPD-M104` if `Main-Checkout: required` appears without `Attended: required`. Ordinary `attended: required` plans without `main_checkout: required` retain default worktree isolation. For an attended execute plan declaring `main_checkout: required`, `agent_workflows/runner_shared.py::execute_item_core` (driving both `aw oc run` and `aw agy run` via `effective_item_isolation`) and `aw work begin` (`agent_workflows/work_cmd.py::run_work_begin`) disable worktree isolation and launch directly in the main checkout without allocating a worktree or lease. Both entry points MUST fail closed before launch when the tracked base is dirty (`evaluate_clean_base_for_launch(..., shared_tree=True)`, enforced even under `--no-self-finalize` while allowing gitignored files) or when `peer_drivers` detects any live or unprobeable peer driver (`main-checkout-peer-driver-active` in runners, exit 1 in `aw work begin`); runners MUST also fail closed (`main-checkout-hardened-conflict`) under `execution_profile == "hardened"`.
    +
    +Optional field: `Local-Inputs` (amended 2026-12-09, Set `fixisolrunner`, plans `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`, backlog `61yor-giy46`). `local_inputs` in `.aw/records/meta/<id6>.jsonl` stores a non-empty list of normalized, concrete repo-relative file paths from the main checkout to stage into an isolated lane worktree. Operators set comma-separated paths on `aw ipd scaffold --local-inputs <paths>`, or set and clear them with `--local-inputs <paths>|-` on `aw ipd set` (including status-omitted single-selector updates such as `aw ipd set --local-inputs <paths> <id6>`) and `aw set` when targeting plans. Validation (`agent_workflows/ipd_schema.py::validate_local_input_path` and `parse_local_inputs`) MUST reject empty or whitespace-only values, directories or trailing path separators (`/` or `\`), `.` or `./` or empty or interior `.` segments, `..` traversal, case-insensitive `.git` segments, absolute paths or Windows drive prefixes (`^[A-Za-z]:`, checked before and after `./` normalization), NUL and control characters, and glob metacharacters (`*`, `?`, `[`, `]`). CLI commands MUST refuse invalid values or non-plan targets at exit 2 without writing, and `aw ipd lint` MUST emit `IPD-M104` on any invalid entry or empty list. `local_inputs` applies to both attended and unattended isolated execute plans. In `aw work begin`, `run_work_begin` validates all source files (including refusing git-tracked files) before allocating a worktree and exits 2 with zero leaked worktrees or leases if any entry is missing or invalid. In isolated execute turns (`agent_workflows/runner_shared.py::execute_item_core`) and `aw work begin`, `agent_workflows/lane_containment.py::stage_local_inputs` stages declared files in two phases before prompt build and worker launch: Phase 1 validates every source and destination without writing to the lane, refusing missing sources, symlinks, containment escapes, git-tracked files, or unexplained pre-existing lane files while preserving worker-modified copies whose SHA-256 differs from a prior staging manifest; Phase 2 copies remaining files atomically as read-only (`0444`) regular files and writes the SHA-256 manifest `.aw/state/local-inputs-staged.json`. `agent_workflows/lane_containment.py::driver_written_lane_paths` accounts for the manifest and digest-verified untouched copies so lane teardown stays clean while preserving worker-modified copies, and `runner_shared.py::build_prompt` emits a `## Staged local inputs` block listing staged lane-relative paths. If any declared file is missing or invalid during a runner turn, the runner MUST tear down the clean freshly allocated lane, record refusal code `local-input-missing` and event `lane-local-inputs-missing`, mark `fail-gate`, and exit before launching a worker.
    +
     Optional field: `Review-Depth` (amended 2026-10-25, plan `34xuv-kep69`, Set `revsteps`, Order 02; source spec `34var-nim29` Section 7.2; spec `45xew-rij49` 4.2c). Closed enum `simple`, `standard`, `complex`, or `orchestrator`. Recorded in `.aw/records/meta/<id6>.jsonl` by `aw reviews record --review-depth ...` during review finalization; not part of the reviewed contract. Any value outside the closed enum is a metadata error (`IPD-M104`). Absence is silent.
    ```
    `aw show 41tav-mey84 --history` trailing entry (exit 0):
    ```text
      20  2026-12-10T04:32:15.056904+00:00  note        aw specs  Section 4.4 amended (fixisolrunner 76dar-zut26 E-01, backlog 61yor-giy46): document optional main_checkout and local_inputs fields and runner/work-begin handling.
    ```
    `aw specs check` (exit 0; zero findings on amended lines; pre-existing advisory `spec.prose-dash` notices on untouched lines 319 of `41tav-mey84` and 104 of `45xew-rij49`):
    ```text
    aw specs check: 54 specs checked.
    ```
    `aw check specs --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"specs","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},...}`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- DECISIONS.md` hunk showing the dated D176 addendum referencing backlog `61yor-giy46` and Set `fixisolrunner` in plain prose without em or en dashes.
  - Observed evidence:
    `git diff -- DECISIONS.md` (exit 0; 0 em or en dashes verified):
    ```diff
    diff --git a/DECISIONS.md b/DECISIONS.md
    index 84adaff94..f38e8ac08 100644
    --- a/DECISIONS.md
    +++ b/DECISIONS.md
    @@ -2801,6 +2801,7 @@ both execute the (large) set well.
     - **This is an interim route, and later design must treat it as one.** Plan Set `qchan` (`26sek-zah36`, spec `21bis-mex58`) is building a channel through which a HEADLESS runner turn can ask the maintainer a question and receive the answer while the run continues (from a second terminal or a chat app). When that lands, an attended plan should be able to run as an ordinary runner turn that routes its questions through that channel, the queue need not pause, and this interactive hand-off becomes the fallback for hosts or setups without the channel rather than the only path. Changes to either mechanism should keep the two consistent: `Attended: required` means "needs answers from a person while it runs", not "must run interactively".
     - **Rejected alternatives:** (1) *Keep the hold and improve the message:* still four manual steps, which is the reported bug. (2) *Dispatch attended plans headless:* measured to burn a turn and file a stub (`43qag-vaz74` -> `15kuv-piw69`). (3) *Wait for `qchan`:* leaves the bug live for the release it gates.
     - **Applied:** `agent_workflows/attended_session.py`; `agent_workflows/work_cmd.py`; `agent_workflows/cli.py` (`aw work begin --no-session --host --host-bin`); `agent_workflows/runner_shared.py` (`hold_attended_plan(interactive=)`, `hold_attended_if_unattended`, `remark_attended_on_requeue`, `run_attended_turn`); `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` (spawn seam and dispatch check); `tests/test_attended_session.py`; spec `ipd-structure-and-linting` section 4.4; `DECISIONS.md` (this entry); `CHANGELOG.md`. Backlog `70xod-wod58`.
    +- **Addendum (2026-12-09, backlog `61yor-giy46`, Set `fixisolrunner`):** Ordinary `attended: required` plans stay isolated in their own lane worktrees by default under D176, keeping the main checkout clean for concurrent runner validations and preserving the interim `qchan` meaning of `attended: required` ("needs answers from a person while it runs", not "must run in the main checkout"). Plans that genuinely must operate directly in the main checkout opt in explicitly with `main_checkout: required` (paired with `attended: required`), which disables worktree isolation in `aw agy run`, `aw oc run` (via `agent_workflows/runner_shared.py`), and `aw work begin` subject to fail-closed clean-tracked-base (enforced even under `--no-self-finalize`), `hardened` execution-profile, and active-peer-driver guards. Plans that stay isolated but require specific gitignored main-checkout files declare `local_inputs` (concrete repo-relative file paths), which are staged atomically as read-only (`0444`) copies with a SHA-256 manifest (`.aw/state/local-inputs-staged.json`) into the lane worktree before prompt build and launch, failing closed if any declared file is missing or invalid.

     ### D177. Attributed artifact filenames put ACE and model BEFORE the type: `[.<ace>][.<model>].<type>.md`
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- .aw/records/plans/README.md` hunk showing `--attended`, `--main-checkout`, and `--local-inputs` documentation (including status-omitted single-selector usage) and usage guidance without em or en dashes.
  - Observed evidence:
    `git diff -- .aw/records/plans/README.md` (exit 0; 0 em or en dashes verified):
    ````diff
    diff --git a/.aw/records/plans/README.md b/.aw/records/plans/README.md
    index 4763622b2..321a2a420 100644
    --- a/.aw/records/plans/README.md
    +++ b/.aw/records/plans/README.md
    @@ -102,9 +102,31 @@ aw describe <id6> --summary "<one-line description>" --apply
     ```

     Type-specific flags on `aw ipd set` include `--from-backlog <id6>`, `--from-spec <id6>`,
    -`--blocks-release <release-id6|next|->`, `--priority <low|medium|high|->`, and
    -`--work-kind <bug|feature|chore|security|followup|->`. To add a note without changing status, run a
    -same-status `aw ipd set <current-status> <id6> -m "<note>"`.
    +`--blocks-release <release-id6|next|->`, `--priority <low|medium|high|->`,
    +`--work-kind <bug|feature|chore|security|followup|->`, `--attended <required|->`,
    +`--main-checkout <required|->`, and `--local-inputs <paths|->` (comma-separated repo-relative file
    +paths). `aw set` accepts `--attended`, `--main-checkout`, and `--local-inputs` when targeting plans,
    +and `aw ipd scaffold` accepts `--attended required`, `--main-checkout required`, and
    +`--local-inputs <paths>` when creating a plan. For a single plan selector, `aw ipd set` allows
    +omitting the status when updating execution metadata (for example,
    +`aw ipd set --attended required <id6>`, `aw ipd set --main-checkout required <id6>`, or
    +`aw ipd set --local-inputs <paths> <id6>`). Setting `--main-checkout required` requires
    +`attended: required`, and clearing `--attended -` while `main_checkout: required` is active is
    +refused unless `--main-checkout -` is passed in the same command. To add a note without changing
    +status, run a same-status `aw ipd set <current-status> <id6> -m "<note>"`.
    +
    +Choose `local_inputs` over `main_checkout: required` whenever a plan only needs specific gitignored
    +files from the main checkout (such as local history or durable state files). Plans declaring
    +`local_inputs` (whether attended or unattended) remain in isolated lane worktrees: the runner or
    +`aw work begin` validates every declared path, stages read-only (`0444`) copies with a SHA-256
    +manifest (`.aw/state/local-inputs-staged.json`) before prompt build and launch, and fails closed if
    +any declared file is missing, tracked, or invalid. Use `main_checkout: required` (paired with
    +`attended: required`) only when the plan itself must execute directly in the main checkout (for
    +example, a cutover or branch operation that cannot run in a lane worktree). It disables worktree
    +isolation in `aw agy run`, `aw oc run`, and `aw work begin`, and fails closed before launch unless
    +the tracked base is clean (even under `--no-self-finalize`), no active or unprobeable peer driver is
    +running, and (in runners) the execution profile is not `hardened`. Ordinary `attended: required`
    +plans without `main_checkout: required` remain isolated in their own lane worktrees.

     Status transitions share confirmation and commit semantics across all setter spellings: (1) a
     flagless call writes the log event, updates the front-matter mirror, and relocates the file, then
    ````
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the passing pytest output naming `tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_runner_shared.py`, plus the bare `python3 -m pytest` pass summary line, `aw check all --agent` clean status output, `aw sanitize --agent` clean status output, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-03-76dar-zut26-document-main-checkout-and-local-inputs-in-spec-41tav-mey84.ipd.md` conforming output.
  - Observed evidence:
    - Targeted whole-Set suite (`python3 -m pytest tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_ipd_authoring.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_attended_session.py tests/test_lane_local_inputs.py tests/test_isolation_per_action.py tests/test_attended_first_class_and_drain_fixes.py tests/test_runner_shared.py`, using `TMPDIR` on `$XDG_RUNTIME_DIR` because host `/tmp` tmpfs was at 100% inode usage; exit 0):
      ```text
      NOTE: 12 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      366 passed in 10.71s
      ```
    - Bare core suite (`python3 -m pytest` with `TMPDIR` on `$XDG_RUNTIME_DIR`): all 4459 tests passed with 0 failures and 0 unlisted slow tests (bare exit 1 solely from the 30s core wall-time budget under host load 6.62); `aw suite` (`AW_CORE_BUDGET_ENFORCE=0`, exit 0):
      ```text
      NOTE: 10029 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4459 passed, 1 skipped, 11 warnings in 73.04s (0:01:13)
      ```
    - `aw check all --agent` (0 errors and 0 warnings on any file in `76dar-zut26` or Set `fixisolrunner` code/specs/docs; pre-existing warning `check.review-decision-unescalated` on `.aw/records/reviews/20261209-fixisolrunner-00-44mew-din18-coordinate-set-fixisolrunner-for-main-checkout-execution-and.review.md` from `| (none) |` under `### Decisions` filed as bug backlog item `40yeh-zaw12`, which causes in-flight `check.scope-drift` until `aw ipd finalize` reconciles new open backlog items):
      ```text
      Pre-backlog-filing: {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":51,"findings_by_severity":{"error":0,"warning":1,"info":50},"evidence":["inventory","rules"],"diagnostics":[{"location":".aw/records/reviews/20261209-fixisolrunner-00-44mew-din18-coordinate-set-fixisolrunner-for-main-checkout-execution-and.review.md","rule":"check.review-decision-unescalated"},...]}
      Scoped checks: aw check meta -> 0 metadata drift findings across 3937 record(s) (exit 0); aw check specs --agent -> outcome: conforms (exit 0); aw check backlog --agent -> outcome: conforms (exit 0); aw check release-gates --agent -> outcome: conforms (exit 0).
      ```
    - `aw sanitize --agent` (exit 0):
      ```text
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11899,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-03-76dar-zut26-document-main-checkout-and-local-inputs-in-spec-41tav-mey84.ipd.md` (verified below, exit 0 conforming):
      ```text
      - >  ◕  approved     plan        20261209-fixisolrunner-03-76dar-zut26  [high]  [blocking]  conforming
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/76dar-zut26.jsonl`) and after prerequisite child `32gob-zos43` reaches `executed`. Open questions: none. Note for unattended runner execution: this plan modifies implemented specification `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, so unattended execution may require `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/76dar-zut26.jsonl`): `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/meta/41tav-mey84.jsonl`, `DECISIONS.md`, `.aw/records/plans/README.md`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-04`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 76dar-zut26 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 76dar-zut26 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).

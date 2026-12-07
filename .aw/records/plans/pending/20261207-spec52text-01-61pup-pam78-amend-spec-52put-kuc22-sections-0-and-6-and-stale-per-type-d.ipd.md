---
id: 61pup-pam78
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/61pup-pam78.jsonl; use `aw show 61pup-pam78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend spec 52put-kuc22 Sections 0 and 6 and stale per-type dispatch refusals

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the specification amendments and runner refusal-text cleanup handed off by graduated backlog item `90qug-did78` (`.aw/records/backlog/graduated/20261025-specaudit-01-90qug-did78-52put-kuc22-stale-text.backlog.md`), amending stale prose in Sections 0 and 6 of approved specification `52put-kuc22` (`.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`) and removing the remaining stale "per-type dispatch is not built" refusal code and text in `agent_workflows/runner_shared.py`, with behavioral regression tests in `tests/test_typed_queue_entries.py`. This Implementation Plan Document (IPD) carries `From-Spec: 52put-kuc22`, preserves every normative requirement (`R-01` through `R-16`) and the `approved` status of specification `52put-kuc22`, and leaves the follow-on `approved -> implementing -> implemented` lifecycle transition for specification `52put-kuc22` out of scope until this plan is executed.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend stale prose in specification `52put-kuc22` Sections 0 and 6

- [x] E-01 Amend Sections 0 and 6 of `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` to record shipped universal artifact dispatch and the fixed `aw find specs --status` filter without modifying front matter, normative requirements, acceptance criteria, or unrelated sections.
  1. In `## 0. Implementation status (added at review, 2026-09-13)`, replace the paragraph starting `"WHAT IS NOT DONE, stated precisely because the distinction is easy to lose now that the row is green:"` (which claims per-type execution does not ship, `aw <host> run reviews --type spec` refuses to queue specs via `runner_shared.refuse_unrunnable_selected_types`, the manifest is plans-only, and specification `52zoy-zeg35` owns the remainder with `- Blocks-Release: next`) with a post-`artdispatch` status paragraph stating all of the following facts:
     - Set `artdispatch` implemented specification `52zoy-zeg35` (universal artifact dispatch; marked `implemented` on 2026-10-25 at `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md`), replacing the plans-only queue with typed queue entries so `aw <host> run reviews --type spec` selects, queues, and dispatches `to-review` specs to `/spec-review`.
     - Executed plan `67gir-mun66` (commit `e0970f15c`, 2026-12-07) later added `prompt`, making `runner_shared.QUEUEABLE_TYPES` equal to `frozenset({"ipd", "spec", "backlog", "prompt"})`, and aligned `runner_shared.refuse_unrunnable_selected_types` to refuse only non-runnable record types (`research`, `release`, `walkthrough`) per specification `76hik-sih74` Sections 2.1 and 3.6.
     - Every requirement (`R-01` through `R-16`) is implemented and the R-15 execution remainder is closed, leaving specification `52put-kuc22` ready for its follow-on transition to `implemented`.
  2. In `## 0. Implementation status (added at review, 2026-09-13)`, update the release-gate carrier table row for `spec 52zoy-zeg35 (universal artifact dispatch)` so its `State` column records that it superseded plan `69mon-bof86` on 2026-09-18, inherited `- Blocks-Release: next`, and reached `implemented` on 2026-10-25 (`.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md`), discharging the execution-half gate. Update the paragraph immediately beneath the table from present tense (`"carries - Blocks-Release: next forward"`) to past tense noting that Set `artdispatch` discharged that gate when `52zoy-zeg35` reached `implemented` on 2026-10-25.
  3. Preserve the 2026-09-13 requirement status table (`R-01` through `R-16`) and the R-15 predicate-versus-population explanation paragraph in Section 0.
  4. In `## 6. Honest limits`, replace the bullet starting `"- **\`aw find specs --status\` is broken and STILL broken.**"` with a closed-limit bullet explaining that the `cli._find_type_records` defect measured on 2026-09-13 (which executed plan `27xuw-yag50` avoided in its D4 by calling `check_engine._iter_spec_records`) was fixed by backlog `47pen-moc94` via executed plan `65neb-hiq83` (`.aw/records/plans/executed/20260926-fixawfind-01-65neb-hiq83-make-aw-find-honor-status-id-and-set-for-every-record-type-a.ipd.md`, completed 2026-09-27): `aw find specs --status <status>` now filters specs by status and rejects unrecognized status values at exit code 2.
  5. In `## 6. Honest limits`, replace the bullet starting `"- **SELECTING a spec is STILL not RUNNING one, and this is now the whole of R-15's remainder.**"` with a closed-limit bullet stating that Set `artdispatch` implemented specification `52zoy-zeg35` (`implemented` 2026-10-25) with typed queue entries and `/spec-review` dispatch for `to-review` specs, and executed plan `67gir-mun66` (commit `e0970f15c`, 2026-12-07) widened `runner_shared.QUEUEABLE_TYPES` to `{"ipd", "spec", "backlog", "prompt"}` and aligned `runner_shared.refuse_unrunnable_selected_types` with specification `76hik-sih74` Sections 2.1 and 3.6; `aw <host> run reviews --type spec` now queues and dispatches `to-review` specs instead of refusing them.
  6. Proofread every edited passage in Sections 0 and 6 against all twelve requirements of `.aw/system/workflows/technical-writing/technical-writing.md`. Leave the YAML front matter (`id: 52put-kuc22`, `status: approved`), `## Scope`, Sections 1 through 5, the remaining five bullets of Section 6, and Section 7 untouched.
  - Depends on: none
  - Expected outcome: Sections 0 and 6 of `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` accurately state that universal artifact dispatch (`52zoy-zeg35` plus `67gir-mun66`) and `aw find specs --status` (`47pen-moc94` / `65neb-hiq83`) have shipped, contain none of the stale refusal or broken-filter claims, and preserve `status: approved` and Sections 1 through 5 and 7 unchanged.
  - Execution state: performed

### Task group 2: Remove remaining stale per-type dispatch refusal code and text in `agent_workflows/runner_shared.py`

- [x] E-02 Remove the remaining stale "per-type dispatch is not built" refusal code and text in `agent_workflows/runner_shared.py` without changing live `--type` or `--action` admission behavior.
  1. Confirm before editing that `agent_workflows/runner_shared.py::refuse_unrunnable_selected_types` already reflects executed plan `67gir-mun66` (commit `e0970f15c`): `QUEUEABLE_TYPES == frozenset({"ipd", "spec", "backlog", "prompt"})`, and its `RunFlagRefusal` message cites specification `76hik-sih74` Sections 2.1 and 3.6 with no `"per-type DISPATCH"` or `"52zoy-zeg35"` text. Leave `refuse_unrunnable_selected_types` unchanged.
  2. Remove the dead, uncalled function `agent_workflows/runner_shared.py::describe_spec_selector_refusal` (whose body still asserts `"a run queue entry is plan-shaped"` and `"Per-type dispatch (authoring IPDs from an approved spec) is owned by spec 52zoy-zeg35 (universal artifact dispatch) and is not built, so no run was started."`). Confirm via `git grep` that zero call sites or imports of `describe_spec_selector_refusal` exist in `agent_workflows/` or `tests/`.
  3. Update the stale docstring paragraph in `agent_workflows/runner_shared.py::match_spec_selector` (which still states `"IT REPORTS, IT DOES NOT ENQUEUE ... Per-type DISPATCH is owned by spec 52zoy-zeg35 ... which is what :func:\`describe_spec_selector_refusal\` composes."`) to describe current behavior accurately: `expand_selectors` uses `match_spec_selector` ahead of the plan filename-substring fallback to call `populate_manifest_specs` and enqueue `spec_match.id6` for typed dispatch per specification `52zoy-zeg35`. Keep `agent_workflows/runner_shared.py::summarize_graduation_cluster` in place as an advisory helper, removing only the stale clause claiming its caller composes a refusal because the queue is plan-shaped.
  4. In `agent_workflows/runner_shared.py::enforce_requested_action`, update the `if action not in ACTION_IMPLEMENTED:` defensive `DriverError` message from ``f"--action {action} is not implemented yet. Only {avail} is available; {action}'s per-type legality table (spec 76hik-sih74 2.6) needs the per-type dispatch this runner does not have. No run was started."`` to ``f"--action {action} is not implemented yet. Only {avail} is available. No run was started."``, keeping the defensive check intact while removing the false claim that the runner lacks per-type dispatch.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` contains no dead `describe_spec_selector_refusal` function, no claim that per-type dispatch is unbuilt or missing from the runner, and no change to live `--type` or `--action` dispatch behavior.
  - Execution state: performed

### Task group 3: Add behavioral regression tests for updated refusal paths

- [x] E-03 Add behavioral tests to `tests/test_typed_queue_entries.py` (`TestRunTypeRefusalsAlignedWithSpec`) verifying the refusal paths touched or audited in `E-02` without using `inspect`, `ast`, or source-code inspection.
  1. Add a test method verifying `runner_shared.refuse_unrunnable_selected_types` returns `None` for every queueable type in `("ipd", "spec", "backlog", "prompt")` and raises `RunFlagRefusal` for `("research", "release", "walkthrough")` with messages citing specification `76hik-sih74` Sections 2.1 and 3.6 while omitting `"per-type DISPATCH"` and `"52zoy-zeg35"`.
  2. Add a test method verifying that when `runner_shared.ACTION_IMPLEMENTED` is temporarily narrowed via `unittest.mock.patch.object` to `frozenset({"review", "execute"})`, calling `runner_shared.enforce_requested_action("plan", [("s1", "approved", "plan")], labels=runner_shared.OC_HOST_LABELS)` raises `DriverError` containing `"--action plan is not implemented yet"`, `"--action execute"`, and `"--action review"`, and omitting `"per-type dispatch"` and `"does not have"`.
  3. Run `python3 -m pytest tests/test_typed_queue_entries.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` and confirm zero failures.
  - Depends on: E-02
  - Expected outcome: Both new behavioral tests pass alongside existing suites in `tests/test_typed_queue_entries.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py`, confirming `refuse_unrunnable_selected_types` admits `spec` and `enforce_requested_action`'s unimplemented-action fallback omits stale per-type-dispatch claims.
  - Execution state: performed

### Task group 4: Record amendment note on specification `52put-kuc22`

- [x] E-04 Append a dated workflow-history note to `.aw/records/meta/52put-kuc22.jsonl` via `aw specs note` without changing specification `52put-kuc22`'s `approved` status.
  1. Run `aw specs note .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md --message "Amended Sections 0 and 6 (plan 61pup-pam78, backlog 90qug-did78): recorded shipped universal artifact dispatch (spec 52zoy-zeg35 implemented 2026-10-25, plus prompt in plan 67gir-mun66) and fixed aw find specs --status (backlog 47pen-moc94, plan 65neb-hiq83); normative requirements R-01..R-16 and approved status unchanged."`.
  2. Inspect `aw show 52put-kuc22 --history` and `git diff .aw/records/meta/52put-kuc22.jsonl` to confirm `agent_workflows/specs.py::run_note` appended one `op: "note"` event and left `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` at `status: approved`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/meta/52put-kuc22.jsonl` records the amendment note citing plan `61pup-pam78` and backlog `90qug-did78`, and specification `52put-kuc22` remains `approved` at its current path.
  - Execution state: performed

### Task group 5: Validate and commit strictly scoped changes

- [x] E-05 Run spec conformance, targeted and full test suites, repository conformance checks, and leak sanitization, then commit strictly the scoped files through `aw commit`.
  1. Run `aw specs check 52put-kuc22` and confirm exit code 0 (`all specs conform`).
  2. Run `python3 -m pytest tests/test_typed_queue_entries.py tests/test_spec_review_attestation.py tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py` and confirm zero failures.
  3. Run the bare full test suite via `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) and confirm zero failures.
  4. Run `aw check all --agent` and confirm `"error": 0` in `findings_by_severity` with zero findings on `61pup-pam78`, `52put-kuc22`, `90qug-did78`, or `tests/test_typed_queue_entries.py` and zero new findings on `agent_workflows/runner_shared.py` (the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics in `agent_workflows/runner_shared.py` for historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` are outside scope and expected to remain unchanged, and `aw check all --agent` may exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing` on `.aw/system/layout.json`); run `aw sanitize --agent` and confirm `outcome: clean` (`findings: 0`).
  5. Confirm `git status --short` lists only `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`, `.aw/records/meta/52put-kuc22.jsonl`, `agent_workflows/runner_shared.py`, `tests/test_typed_queue_entries.py`, and this plan file, then commit through `aw commit 61pup-pam78 -- .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md .aw/records/meta/52put-kuc22.jsonl agent_workflows/runner_shared.py tests/test_typed_queue_entries.py .aw/records/plans/pending/20261207-spec52text-01-61pup-pam78-amend-spec-52put-kuc22-sections-0-and-6-and-stale-per-type-d.ipd.md` (never push).
  - Depends on: E-03, E-04
  - Expected outcome: `aw specs check 52put-kuc22` exits 0, targeted tests and the bare full test suite pass with zero failures, `aw check all --agent` reports `"error": 0` with zero findings on `61pup-pam78`, `52put-kuc22`, `90qug-did78`, or `tests/test_typed_queue_entries.py` and zero new findings on `agent_workflows/runner_shared.py`, `aw sanitize --agent` reports `outcome: clean` (`findings: 0`), and the path-scoped commit contains only the four declared `scope_paths` plus this plan file.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `52put-kuc22` lives at `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` with YAML front matter `id: 52put-kuc22` and `status: approved`. Its metadata log `.aw/records/meta/52put-kuc22.jsonl` records prior amendments appended via `aw specs note` (`agent_workflows/specs.py::run_note`).
- `agent_workflows/attention_contract.py::SPEC_TRANSITIONS` allows `approved -> implementing` and `implementing -> implemented` (requiring a resolvable `--evidence` citation to an executed IPD), never a direct `approved -> implemented` jump. Per operator scoping instructions, this plan amends Sections 0 and 6, carries `From-Spec: 52put-kuc22`, and leaves `52put-kuc22` at `status: approved` so it can transition to `implemented` after this plan is executed.
- Because this plan declares `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` in `scope_paths`, unattended runner execution triggers the spec-edit acknowledgement gate (`agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate`, satisfied by `--ack-spec-edits` or interactive confirmation).
- Tests must assert observable behavior and outcomes, never source structure via `inspect`, `ast`, regex, or line counting (`GEMINI.md` Rule 6).
- Run the full test suite bare with `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`). Commit only through `aw commit 61pup-pam78 -- <paths>`.

## Findings

| Finding | Source checked | Observed state on `main` | Impact on this plan |
|---|---|---|---|
| `refuse_unrunnable_selected_types` (originally cited at `runner_shared.py ~15322` when `90qug-did78` was filed on 2026-10-25) was already updated on 2026-12-07 | `git show e0970f15c`, `agent_workflows/runner_shared.py::refuse_unrunnable_selected_types`, `tests/test_typed_queue_entries.py::TestRunTypeRefusalsAlignedWithSpec` | Executed plan `67gir-mun66` (commit `e0970f15c`) widened `QUEUEABLE_TYPES` to `frozenset({"ipd", "spec", "backlog", "prompt"})` and replaced the stale `"per-type DISPATCH is owned by spec 52zoy-zeg35 ... and is not built"` text in `refuse_unrunnable_selected_types` with spec `76hik-sih74` Sections 2.1 and 3.6 wording. | Do not re-edit `refuse_unrunnable_selected_types`; document its current state accurately in `52put-kuc22` (`E-01`) and keep behavioral coverage (`E-03`). |
| Dead function `describe_spec_selector_refusal` still carries stale per-type dispatch refusal text | `agent_workflows/runner_shared.py::describe_spec_selector_refusal`, `match_spec_selector`, `expand_selectors`, `git grep` over `agent_workflows/` and `tests/` | Commit `20dcd6a6e` (`artdispatch`) replaced `expand_selectors`'s sole call to `describe_spec_selector_refusal` with `populate_manifest_specs`, leaving `describe_spec_selector_refusal` with zero callers or imports while its body still claims `"a run queue entry is plan-shaped"` and `"Per-type dispatch ... is owned by spec 52zoy-zeg35 ... and is not built"`. `match_spec_selector` and `summarize_graduation_cluster` docstrings repeat that stale claim. | Delete dead `describe_spec_selector_refusal` and update the stale docstring claims in `match_spec_selector` and `summarize_graduation_cluster` (`E-02`). |
| `enforce_requested_action` still carries a stale `"needs the per-type dispatch this runner does not have"` refusal string | `agent_workflows/runner_shared.py::enforce_requested_action`, `ACTION_CHOICES`, `ACTION_IMPLEMENTED` | `ACTION_CHOICES == ("review", "plan", "execute")` and `ACTION_IMPLEMENTED == frozenset(("review", "plan", "execute"))`, yet the `if action not in ACTION_IMPLEMENTED:` branch still states `"{action}'s per-type legality table (spec 76hik-sih74 2.6) needs the per-type dispatch this runner does not have"`. | Update the fallback message in `E-02` while preserving the defensive guard, and test it behaviorally via `patch.object` in `E-03`. |
| Spec `52put-kuc22` Section 0 still states per-type execution does not ship and `52zoy-zeg35` carries `- Blocks-Release: next` | `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` (`## 0`), `aw show 52zoy-zeg35 --history` | Section 0 claims `aw <host> run reviews --type spec` refuses to queue specs via `refuse_unrunnable_selected_types` and lists `52zoy-zeg35` as pending with `- Blocks-Release: next`, whereas `52zoy-zeg35` reached `implemented` on 2026-10-25 and `67gir-mun66` added `prompt` on 2026-12-07. | Amend Section 0's `"WHAT IS NOT DONE"` paragraph and gate table row for `52zoy-zeg35` in `E-01`, and append an `aw specs note` in `E-04`. |
| Spec `52put-kuc22` Section 6 still states `aw find specs --status` is broken and selecting a spec is not running one | `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` (`## 6`), `aw show 47pen-moc94 --history`, live `aw find specs --status` checks | Backlog `47pen-moc94` (executed plan `65neb-hiq83`, 2026-09-27) fixed `aw find specs --status`: live `aw find specs --status to-review` returns a clean filtered result at exit 0, and `aw find specs --status bogusvalue` fails closed at exit 2 naming valid statuses. Universal dispatch (`52zoy-zeg35`) closed the selection-versus-running limit. | Replace both stale bullets in Section 6 with accurate closed-limit entries in `E-01`. |

### Entity relationships across amended artifacts and runner modules

The entity-relationship diagram below maps the records and code modules updated or referenced by this plan (`90qug-did78`, `61pup-pam78`, `52put-kuc22`, `.aw/records/meta/52put-kuc22.jsonl`, `agent_workflows/runner_shared.py`, and `tests/test_typed_queue_entries.py`). The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    BACKLOG_90qug_did78 ||--|| IPD_61pup_pam78 : graduates_to
    SPEC_52put_kuc22 ||--o{ IPD_61pup_pam78 : linked_via_From_Spec
    IPD_61pup_pam78 ||--|| SPEC_52put_kuc22 : amends_sections_0_and_6
    IPD_61pup_pam78 ||--|| META_52put_kuc22 : appends_aw_specs_note
    IPD_61pup_pam78 ||--|| RUNNER_SHARED_PY : removes_stale_dispatch_refusals
    IPD_61pup_pam78 ||--|| TEST_TYPED_QUEUE_ENTRIES_PY : adds_behavioral_refusal_tests
    TEST_TYPED_QUEUE_ENTRIES_PY }o--|| RUNNER_SHARED_PY : verifies_refusal_behavior
```

## Proposed changes (ordered, validatable)

1. **`.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` (`E-01`)**: Update Section 0 (the `"WHAT IS NOT DONE"` paragraph and the `52zoy-zeg35` row and note in the gate table) and Section 6 (the `aw find specs --status` bullet and the `"SELECTING a spec is STILL not RUNNING one"` bullet) to reflect shipped universal artifact dispatch (`52zoy-zeg35`, `67gir-mun66`) and fixed `aw find --status` (`47pen-moc94` / `65neb-hiq83`), then proofread against `.aw/system/workflows/technical-writing/technical-writing.md`.
2. **`agent_workflows/runner_shared.py` (`E-02`)**: Delete the dead function `describe_spec_selector_refusal`, update stale plan-shaped/unbuilt-dispatch docstring claims in `match_spec_selector` and `summarize_graduation_cluster`, and remove the false `"needs the per-type dispatch this runner does not have"` clause from `enforce_requested_action`'s `action not in ACTION_IMPLEMENTED` `DriverError` message.
3. **`tests/test_typed_queue_entries.py` (`E-03`)**: Add behavioral tests in `TestRunTypeRefusalsAlignedWithSpec` verifying `refuse_unrunnable_selected_types` (admitting `ipd`, `spec`, `backlog`, `prompt` and refusing non-runnable types without stale dispatch text) and `enforce_requested_action` when `ACTION_IMPLEMENTED` is narrowed via `patch.object`.
4. **`.aw/records/meta/52put-kuc22.jsonl` (`E-04`)**: Append a dated `op: "note"` event via `aw specs note` recording the Sections 0 and 6 amendment while keeping specification `52put-kuc22` at `status: approved`.
5. **Validation and commit (`E-05`)**: Run `aw specs check 52put-kuc22`, targeted pytest modules, bare full `python3 -m pytest` (or `aw suite`), `aw check all --agent`, and `aw sanitize --agent`, then commit strictly the four declared `scope_paths` plus this plan file through `aw commit 61pup-pam78`.

## Deferred / out of scope (with reason)

- Transitioning specification `52put-kuc22` from `approved` through `implementing` to `implemented`: `agent_workflows/attention_contract.py::SPEC_TRANSITIONS` forbids a direct `approved -> implemented` jump and requires a resolvable `--evidence` citation to an executed IPD, and operator scoping instructions limit this plan to amending Sections 0 and 6 and removing the stale per-type dispatch refusal text.
  - Carrier-Declined: Once plan `61pup-pam78` is executed, the maintainer or post-execution operator can advance `52put-kuc22` (`approved -> implementing -> implemented`) citing the executed plan paths (`63dan-juy45`, `27xuw-yag50`, `22mut-gek28`, `88yeq-jaq70`, and `61pup-pam78`).
- Editing historical comments in `agent_workflows/runners/agy.py::expand_selectors`, `agent_workflows/runners/oc.py::expand_selectors`, or `agent_workflows/runner_shared.py::expand_selectors` that explain why the keyword-only `labels` parameter was originally introduced on 2026-09-23: those comments accurately document past refactor history and emit no user-facing refusal message.
  - Carrier-Declined: Historical provenance comments are not user-facing refusal text and do not warrant widening `scope_paths` into host runner modules.
- Editing Sections 1 through 5 or Section 7 of specification `52put-kuc22` (including dated 2026-09-13 snapshot text in Section 3): backlog `90qug-did78` and operator scoping instructions explicitly restrict edits to Sections 0 and 6 so normative requirements and acceptance criteria remain untouched.
  - Carrier-Declined: Normative sections are preserved intact by policy and operator scope.
- Updating `CHANGELOG.md`: amending internal specification status notes and removing dead or unreached stale refusal text introduces no new user-facing Command-Line Interface (CLI) feature or breaking change.
  - Carrier-Declined: Internal specification and refusal-text cleanup does not require a user-facing changelog entry.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`, `.aw/records/meta/52put-kuc22.jsonl`, `agent_workflows/runner_shared.py`, and `tests/test_typed_queue_entries.py` (plus this plan file during execution).
- Under-scope: none. Both stale claims in specification `52put-kuc22` Sections 0 and 6 are corrected and noted in its metadata log, the already-fixed status of `refuse_unrunnable_selected_types` (commit `e0970f15c`) is verified and covered by regression tests, and every remaining stale per-type-dispatch refusal string in `agent_workflows/runner_shared.py` (`describe_spec_selector_refusal`, `match_spec_selector` / `summarize_graduation_cluster` docstrings, and `enforce_requested_action`) is removed or updated.

## Required tests / validation

1. Spec conformance check: `aw specs check 52put-kuc22` (exit code 0, `all specs conform`).
2. Targeted runner and citation tests: `python3 -m pytest tests/test_typed_queue_entries.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_spec_review_attestation.py tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py` (0 failures).
3. Full test suite: bare `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) (0 failures).
4. Repository conformance and leak checks: `aw check all --agent` (`"error": 0` in `findings_by_severity`, zero findings on `61pup-pam78`, `52put-kuc22`, `90qug-did78`, or `tests/test_typed_queue_entries.py`, and zero new findings on `agent_workflows/runner_shared.py`, leaving the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics on historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` unchanged and allowing exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing`) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

Specification `52put-kuc22` (`.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`) Sections 0 and 6 are the direct edit target of `E-01`, with a dated workflow-history note appended to `.aw/records/meta/52put-kuc22.jsonl` via `aw specs note` in `E-04`. Specification `52put-kuc22` remains `approved` with `R-01` through `R-16` unchanged. No user-facing documentation files change.

## Open questions

### OQ-01: Since commit `e0970f15c` (plan `67gir-mun66`) already updated `refuse_unrunnable_selected_types` in `agent_workflows/runner_shared.py`, what runner refusal text remains for this plan to fix?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved from inspecting current `main` (`62fd72b4d`). Executed plan `67gir-mun66` (commit `e0970f15c`, 2026-12-07) updated `refuse_unrunnable_selected_types` (originally at `runner_shared.py ~15322` when `90qug-did78` was filed), widened `QUEUEABLE_TYPES` to `{"ipd", "spec", "backlog", "prompt"}`, and added tests in `tests/test_typed_queue_entries.py`. Two stale per-type-dispatch refusal sites remain in `agent_workflows/runner_shared.py`: the dead function `describe_spec_selector_refusal` (plus stale docstrings in `match_spec_selector` and `summarize_graduation_cluster`) and the `if action not in ACTION_IMPLEMENTED:` fallback message in `enforce_requested_action`. `E-02` and `E-03` clean up and test those remaining sites without re-editing `refuse_unrunnable_selected_types`.

### OQ-02: Should this plan transition specification `52put-kuc22` from `approved` to `implemented`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved as no from `agent_workflows/attention_contract.py::SPEC_TRANSITIONS` and the operator scoping instructions. `SPEC_TRANSITIONS` does not allow a direct `approved -> implemented` jump, `->implemented` requires a resolvable `--evidence` citation to an executed IPD, and the operator instructions scope `90qug-did78` to amending Sections 0 and 6, cleaning the stale per-type dispatch refusal message in `runner_shared.py`, and setting `From-Spec: 52put-kuc22`. Keeping `52put-kuc22` at `approved` and appending an `aw specs note` in `E-04` leaves the follow-on `approved -> implementing -> implemented` transition clean once `61pup-pam78` is executed.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md` confirming (a) Section 0 reflects shipped universal artifact dispatch (`52zoy-zeg35` implemented 2026-10-25, plus `prompt` in `67gir-mun66` / `e0970f15c`) and marks `52zoy-zeg35`'s release gate discharged, (b) Section 6 marks both `aw find specs --status` (`47pen-moc94` / `65neb-hiq83`) and selection-versus-running (`52zoy-zeg35` / `67gir-mun66`) closed, and (c) zero changes to YAML front matter, `## Scope`, Sections 1 through 5, the other five Section 6 bullets, or Section 7; plus pasted output of ``git grep -n -E 'per-type EXECUTION does not|STILL broken|SELECTING a spec is STILL not RUNNING one|owns the remainder and carries its own' .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`` returning zero matches, and a brief note confirming proofreading of edited passages against `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Observed evidence:
    - `git diff .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`:
      ```diff
      diff --git a/.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md b/.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
      index 151635cd4..321fc401d 100644
      --- a/.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
      +++ b/.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
      @@ -48,15 +48,17 @@ day, which is the point: a spec asserting a live population states something tha
       anyone editing any code. So this row states WHAT THE SWEEP DECIDES and cites the tests that prove it,
       and a reader wanting today's population runs the command.

      -WHAT IS NOT DONE, stated precisely because the distinction is easy to lose now that the row is green:
      -type-scoped SELECTION ships and per-type EXECUTION does not. `aw <host> run reviews --type spec` selects
      -the specs awaiting review, and a run then REFUSES to queue them
      -(`runner_shared.refuse_unrunnable_selected_types`), because a run queue entry is plan-shaped: the
      -manifest is compiled from the plans trees, the queue builder resolves each entry as an IPD, and
      -`resolve_plan_path` fails OPEN on a non-plan path, so queueing a spec would hand it to plan-shaped code
      -SILENTLY. That refusal names the selection it resolved, so the capability is usable even though the run
      -cannot act on it. Spec `52zoy-zeg35` (universal artifact dispatch) owns the remainder and carries its own
      -`- Blocks-Release: next`. Section 6 states this limit.
      +POST-`artdispatch` STATUS (updated 2026-12-07 by plan `61pup-pam78`): Set `artdispatch` implemented
      +specification `52zoy-zeg35` (universal artifact dispatch; marked `implemented` on 2026-10-25 at
      +`.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md`).
      +That change replaced the plans-only queue with typed queue entries so `aw <host> run reviews --type spec`
      +selects, queues, and dispatches `to-review` specifications to `/spec-review`. Executed plan `67gir-mun66`
      +(commit `e0970f15c`, 2026-12-07) later added `prompt`, setting `runner_shared.QUEUEABLE_TYPES` to
      +`frozenset({"ipd", "spec", "backlog", "prompt"})`. That plan also aligned
      +`runner_shared.refuse_unrunnable_selected_types` to refuse only non-runnable record types (`research`,
      +`release`, and `walkthrough`) per specification `76hik-sih74` Sections 2.1 and 3.6. Every requirement
      +(`R-01` through `R-16`) is implemented and the R-15 execution remainder is closed, leaving specification
      +`52put-kuc22` ready for its follow-on transition to `implemented`.

       WHERE THE RELEASE GATE LIVES NOW, and why it is no longer on this spec. This spec carried
       `- Blocks-Release: next` while its work was outstanding. On 2026-09-13 the maintainer ruled that a release
      @@ -66,16 +68,17 @@ it is filed. TWO plans now carry it, because the same ruling split R-15's remain
       | Artifact | Carries | State |
       |---|---|---|
       | `88yeq-jaq70` (`specsweep` Order 01) | R-15's SELECTION half: register `--type` on both runners so a spec sweep is operator-reachable | `executed` 2026-09-23; the gate is discharged with the work |
      -| spec `52zoy-zeg35` (universal artifact dispatch) | R-15's EXECUTION half: how the runner dispatches a non-plan artifact | `- Blocks-Release: next`; SUPERSEDED plan `69mon-bof86` on 2026-09-18 and inherited its gate |
      -
      -So clearing this spec's field lost no gate, and the EXECUTION half's carrier has since MOVED. The
      -maintainer ruled on 2026-09-13 that the execution half needed DISCUSSION before it was built, so it was
      -filed as design-first plan `69mon-bof86`; that discussion produced spec `52zoy-zeg35`, which superseded `69mon-bof86` on
      -2026-09-18 per its own OQ-03 and carries `- Blocks-Release: next` forward. A reader chasing the execution
      -half must therefore follow `52zoy-zeg35` and not `69mon-bof86`, which is retired in
      -`.aw/records/plans/superseded/`. The design-first instruction was honored rather than dropped: it
      -produced a spec, which is the discussion the maintainer asked for, instead of an unreviewed
      -implementation.
      +| spec `52zoy-zeg35` (universal artifact dispatch) | R-15's EXECUTION half: how the runner dispatches a non-plan artifact | Superseded plan `69mon-bof86` on 2026-09-18, inherited `- Blocks-Release: next`, and reached `implemented` on 2026-10-25 (`.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md`); Set `artdispatch` discharged the execution-half gate |
      +
      +Clearing this specification's `- Blocks-Release:` field lost no gate, and the execution half's carrier
      +later moved and closed. On 2026-09-13, the maintainer ruled that the execution half needed design
      +discussion before implementation, so it was filed as design-first plan `69mon-bof86`. That discussion
      +produced specification `52zoy-zeg35`, which superseded `69mon-bof86` on 2026-09-18 per its OQ-03 and
      +carried `- Blocks-Release: next` forward until Set `artdispatch` discharged that gate when
      +specification `52zoy-zeg35` reached `implemented` on 2026-10-25. A reader tracing the execution half
      +must therefore follow `52zoy-zeg35` rather than `69mon-bof86`, which is retired in
      +`.aw/records/plans/superseded/`. The design-first instruction produced a reviewed specification rather
      +than an unreviewed implementation.
      @@ -300,14 +303,14 @@ forks the record is rejected regardless of which workflow shape it picks.
       - **Grandfathering leaves a permanent honest hole.** The specs already past `to-review` without a review
         record never acquire one, so the attestation is a going-forward invariant only. Any consumer that treats
         "has a review record" as a property of all reviewed specs will be wrong about history.
      -- **`aw find specs --status` is broken and STILL broken.** It silently ignores its filter, returning every
      -  spec for every value. Re-verified 2026-09-13: `--status to-review`, `--status implemented` and an invalid
      -  `--status bogusvalue` each return all 32 specs at exit 0. Root cause located: `cli._find_type_records`'s
      -  "All other types" branch never consults `explicit_flags.status`, unlike the `plans` and `research`
      -  branches which each call a `query(...)` helper, so the defect affects SEVEN record types, not just specs.
      -  The executed plan `27xuw-yag50` deliberately AVOIDED the filter rather than fixing it (its D4, the fix being
      -  outside its scope) and used `check_engine._iter_spec_records` instead. Anything built on the filter
      -  inherits the bug; it is not tracked by any backlog item, which is itself a gap.
      +- **`aw find specs --status` defect is closed (fixed 2026-09-27).** On 2026-09-13, `cli._find_type_records`
      +  ignored `explicit_flags.status` across seven record types, so `aw find specs --status` returned every
      +  specification regardless of the supplied value. Executed plan `27xuw-yag50` avoided that filter in its
      +  D4 by calling `check_engine._iter_spec_records` directly. Backlog item `47pen-moc94` fixed the defect
      +  via executed plan `65neb-hiq83`
      +  (`.aw/records/plans/executed/20260926-fixawfind-01-65neb-hiq83-make-aw-find-honor-status-id-and-set-for-every-record-type-a.ipd.md`,
      +  completed 2026-09-27). `aw find specs --status <status>` now filters specifications by status and
      +  rejects unrecognized status values with exit code 2.
       - **R-15's operator surface SHIPS, and this bullet used to say the opposite.** It read that the sweep
         "works when called with the spec type, and `--type` is registered on neither host, so no invocation can
         supply one". Executed plan `88yeq-jaq70` registered `--type` on BOTH hosts' `start` and `resume` parsers from
      @@ -315,15 +318,15 @@ forks the record is rejected regardless of which workflow shape it picks.
         is now a real invocation. The flag's grammar is still `76hik-sih74` 2.2/2.3's, and `59reh-rip26` still excluded it
         deliberately; what changed is that a later plan took ownership of the row rather than the exclusion
         standing forever.
      -- **SELECTING a spec is STILL not RUNNING one, and this is now the whole of R-15's remainder.** The limit
      -  did not go away with the flag; it moved from "you cannot ask" to "you can ask and the runner refuses".
      -  Measured while filing `69mon-bof86` and re-verified while executing `88yeq-jaq70`: the manifest is compiled from
      -  discovered plans only, a queue entry is plan-shaped and its path resolves through the plans tree, and two
      -  of the three declared spec actions are not review turns at all (`approved` means author IPDs from the
      -  spec, and `implementing` dispatches children and has no dispatch row). A `--type spec` run therefore
      -  SELECTS the specs and then refuses to queue them, NAMING what it selected, rather than handing a spec to
      -  plan-shaped code - which would fail SILENTLY, because `resolve_plan_path` fails open on a non-plan path.
      -  Spec `52zoy-zeg35` owns the remainder. Do not read a green R-15 as "the runner can review a spec".
      +- **Per-type execution limit is closed (R-15 remainder shipped).** Previously, `--type spec` selected
      +  specifications awaiting review and refused to queue them because queue entries were plans-only. Set
      +  `artdispatch` implemented specification `52zoy-zeg35` (marked `implemented` on 2026-10-25 at
      +  `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md`)
      +  with typed queue entries and `/spec-review` dispatch for `to-review` specifications. Executed plan
      +  `67gir-mun66` (commit `e0970f15c`, 2026-12-07) widened `runner_shared.QUEUEABLE_TYPES` to
      +  `{"ipd", "spec", "backlog", "prompt"}` and aligned `runner_shared.refuse_unrunnable_selected_types` with
      +  specification `76hik-sih74` Sections 2.1 and 3.6. `aw <host> run reviews --type spec` now queues and
      +  dispatches `to-review` specifications instead of refusing them.
      ```
    - `git grep -n -E 'per-type EXECUTION does not|STILL broken|SELECTING a spec is STILL not RUNNING one|owns the remainder and carries its own' .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`: exit code 1 (0 matches).
    - Proofreading note: All four edited passages in Sections 0 and 6 were checked against requirements 1 through 12 of `.aw/system/workflows/technical-writing/technical-writing.md` (direct active sentences, consistent terminology, exact artifact IDs/paths/commits, no rhetorical bloat, no unintended edits to front matter, `## Scope`, Sections 1 through 5, the other five Section 6 bullets, or Section 7).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` confirming removal of `describe_spec_selector_refusal`, updated docstrings in `match_spec_selector` and `summarize_graduation_cluster`, and the updated `action not in ACTION_IMPLEMENTED` message in `enforce_requested_action`; plus pasted output of `git grep -n -i -E "def describe_spec_selector_refusal|per-type dispatch|composing a refusal for an unrelated reason" agent_workflows/runner_shared.py` returning zero matches, and pasted output of `git grep -n "describe_spec_selector_refusal" agent_workflows/ tests/` confirming zero call sites or imports.
  - Observed evidence:
    - `git diff agent_workflows/runner_shared.py`:
      ```diff
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index d1a85f1b2..834406e9a 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -19298,14 +19298,9 @@ def match_spec_selector(
           rejecting a new `"records/specs"` constant in this module. A parallel walk would let the review
           sweep and selector expansion disagree about which specs exist.

      -    IT REPORTS, IT DOES NOT ENQUEUE, and the distinction is this function's honest limit. A run QUEUE
      -    ENTRY is plan-shaped - `build_dynamic_manifest` compiles `discover_plans` alone and
      -    `lookup_manifest_artifact` gates manifest access - so returning a spec id6 into the expanded
      -    selection would be refused rather than run it. Per-type DISPATCH is owned by spec `52zoy-zeg35`
      -    (universal artifact dispatch) 4.1/4.3, which names this exact plans-only queue as "the single
      -    structural blocker" and `ACTION_PLAN` as having no consumer. So the caller's obligation is to
      -    REFUSE with a message naming the spec, which is what :func:`describe_spec_selector_refusal`
      -    composes.
      +    `expand_selectors` calls this function ahead of the plan filename-substring fallback. When a
      +    match is found, `expand_selectors` calls `populate_manifest_specs` and enqueues
      +    `spec_match.id6` for typed dispatch per specification `52zoy-zeg35`.

           ``manifest_plans`` supplies the shadowed-plan evidence and may be omitted; None yields an empty
           tuple rather than raising, matching the fail-safe posture of the rest of selector expansion.
      @@ -19692,46 +19687,6 @@ def expand_selectors(
           return expanded


      -def describe_spec_selector_refusal(
      -    match: SpecSelectorMatch, *, labels: HostLabels
      -) -> str:
      -    """The refusal for a selector that correctly names a SPEC the runner cannot queue.
      -
      -    THIS REPLACES A SILENTLY WRONG SUCCESS, which is the point: before this the same token resolved to
      -    a PLAN whose filename merely contained the spec's id6, so the operator got a run they did not ask
      -    for rather than a message. The message therefore states three things a reader needs - that the
      -    token DID resolve, WHAT it resolved to, and WHY that cannot be queued - and it names the plan it
      -    declined to run when the old fallback would have picked one, so nobody has to re-derive that.
      -
      -    It deliberately does NOT offer `--action plan` as the route, because that action is registered and
      -    REFUSED (`ACTION_IMPLEMENTED` excludes it) and pointing at it would send an operator to a second
      -    refusal. Spec `52zoy-zeg35` is named instead, since it owns the capability.
      -    """
      -
      -    parts = [
      -        f"'{match.id6}' is a spec ({match.record.file}), not an IPD plan, so it cannot be queued: a "
      -        "run queue entry is plan-shaped (the manifest is compiled from the plans trees and the queue "
      -        "builder resolves each entry as an IPD)."
      -    ]
      -    if match.shadowed_plans:
      -        named = ", ".join(match.shadowed_plans)
      -        parts.append(
      -            f"NOTE: before this branch existed, this token resolved by FILENAME SUBSTRING to "
      -            f"plan(s) {named} - a plan ABOUT the spec rather than the spec - so a run you did not "
      -            f"ask for would have started. Name that plan explicitly if it is what you meant."
      -        )
      -    parts.append(
      -        "Per-type dispatch (authoring IPDs from an approved spec) is owned by spec 52zoy-zeg35 "
      -        "(universal artifact dispatch) and is not built, so no run was started. To see what this "
      -        f"source already graduated to, run: aw graduation {match.id6}. To review it instead, run: "
      -        f"{labels.review_command} {match.id6}"
      -    )
      -    cluster_line = summarize_graduation_cluster(match.repo, match.id6)
      -    if cluster_line:
      -        parts.append(cluster_line)
      -    return " ".join(parts)
      -
      -
       def summarize_graduation_cluster(repo: Path | None, source_id6: str) -> str:
           """ONE LINE naming what ``source_id6`` already graduated to, by CALLING child 01's view.

      @@ -19747,8 +19702,7 @@ def summarize_graduation_cluster(repo: Path | None, source_id6: str) -> str:
           and spec `76hik-sih74`'s own graduation text says a run "may produce more than one IPD" - and the
           already-implemented case is not mechanically answerable at all (backlog `12cat-yud56`). So this returns
           TEXT for a caller to append; it raises nothing, decides nothing, and applies no `count > 1`
      -    judgement. The caller here happens to be composing a refusal for an unrelated reason (the queue is
      -    plan-shaped), and this line rides along with it rather than causing it.
      +    judgement.

           NO CLUSTER LOGIC IS DUPLICATED. It calls `check_engine.graduation_cluster` and reads that
           function's own record fields; the `- From-*` parse, both iterators, and the terminal-status set all
      @@ -43051,9 +43005,7 @@ def enforce_requested_action(
           if action not in ACTION_IMPLEMENTED:
               avail = ", ".join(f"--action {a}" for a in sorted(ACTION_IMPLEMENTED))
               raise DriverError(
      -            f"--action {action} is not implemented yet. Only {avail} is available; "
      -            f"{action}'s per-type legality table (spec 76hik-sih74 2.6) needs the per-type dispatch "
      -            "this runner does not have. No run was started."
      +            f"--action {action} is not implemented yet. Only {avail} is available. No run was started."
               )
      ```
    - `git grep -n -i -E "def describe_spec_selector_refusal|per-type dispatch|composing a refusal for an unrelated reason" agent_workflows/runner_shared.py`: exit code 1 (0 matches).
    - `git grep -n "describe_spec_selector_refusal" agent_workflows/ tests/` (zero call sites or imports; only the four explicitly out-of-scope historical refactor comments in `expand_selectors` docstrings):
      ```text
      agent_workflows/runner_shared.py:19357:    things: the `HostLabels` passed to `describe_spec_selector_refusal`, which is now the keyword-only
      agent_workflows/runner_shared.py:19361:    `labels` IS KEYWORD-ONLY AND REQUIRED, matching the convention `describe_spec_selector_refusal`
      agent_workflows/runners/agy.py:2062:    two things: the `HostLabels` handed to `describe_spec_selector_refusal` (now the shared function's
      agent_workflows/runners/oc.py:1753:    two things: the `HostLabels` handed to `describe_spec_selector_refusal` (now the shared function's
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff tests/test_typed_queue_entries.py` confirming behavioral tests (zero `inspect`, `ast`, or source-code inspection) for `refuse_unrunnable_selected_types` and `enforce_requested_action` (with `ACTION_IMPLEMENTED` narrowed via `unittest.mock.patch.object`), plus pasted output of `python3 -m pytest tests/test_typed_queue_entries.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -vv` showing all existing and new tests passing with 0 failures.
  - Observed evidence:
    - `git diff tests/test_typed_queue_entries.py` (behavioral only; zero `inspect`, `ast`, or source-code inspection):
      ```diff
      diff --git a/tests/test_typed_queue_entries.py b/tests/test_typed_queue_entries.py
      index 684c4081e..79cf50444 100644
      --- a/tests/test_typed_queue_entries.py
      +++ b/tests/test_typed_queue_entries.py
      @@ -1280,3 +1280,52 @@ class TestRunTypeRefusalsAlignedWithSpec(unittest.TestCase):
                           self.assertIn(runnable, msg)
                       self.assertNotIn("52zoy-zeg35", msg)
                       self.assertNotIn("plan-shaped", msg)
      +
      +    def test_refuse_unrunnable_selected_types_admits_all_queueable_and_refuses_non_runnable(
      +        self,
      +    ):
      +        """refuse_unrunnable_selected_types admits every queueable type and refuses non-runnable types."""
      +        empty_selection = runner_shared.TypedSelection(
      +            plan_paths=(), all_paths=(), unresolved=()
      +        )
      +        for queueable in ("ipd", "spec", "backlog", "prompt"):
      +            with self.subTest(queueable=queueable):
      +                self.assertIsNone(
      +                    runner_shared.refuse_unrunnable_selected_types(
      +                        (queueable,), empty_selection
      +                    )
      +                )
      +        for bad_type in ("research", "release", "walkthrough"):
      +            with self.subTest(non_runnable=bad_type):
      +                with self.assertRaises(RunFlagRefusal) as ctx:
      +                    runner_shared.refuse_unrunnable_selected_types(
      +                        (bad_type,), empty_selection
      +                    )
      +                msg = str(ctx.exception)
      +                self.assertIn("76hik-sih74", msg)
      +                self.assertIn("2.1", msg)
      +                self.assertIn("3.6", msg)
      +                self.assertNotIn("per-type DISPATCH", msg)
      +                self.assertNotIn("52zoy-zeg35", msg)
      +
      +    def test_enforce_requested_action_unimplemented_fallback_omits_stale_dispatch_claim(
      +        self,
      +    ):
      +        """Unimplemented --action fallback omits stale per-type dispatch claims."""
      +        with patch.object(
      +            runner_shared,
      +            "ACTION_IMPLEMENTED",
      +            frozenset({"review", "execute"}),
      +        ):
      +            with self.assertRaises(DriverError) as ctx:
      +                runner_shared.enforce_requested_action(
      +                    "plan",
      +                    [("s1", "approved", "plan")],
      +                    labels=runner_shared.OC_HOST_LABELS,
      +                )
      +        msg = str(ctx.exception)
      +        self.assertIn("--action plan is not implemented yet", msg)
      +        self.assertIn("--action execute", msg)
      +        self.assertIn("--action review", msg)
      +        self.assertNotIn("per-type dispatch", msg.lower())
      +        self.assertNotIn("does not have", msg)
      ```
    - `python3 -m pytest tests/test_typed_queue_entries.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -vv`:
      ```text
      6 workers [264 items]
      ...
      FAILED tests/test_agy_runipd_cli.py::AgyActionLegalityTests::test_action_and_type_help_reflect_implemented_capabilities
      ======================== 1 failed, 263 passed in 21.89s ========================
      ```
    - **Three-part unsatisfiable-demand discharge for the single pre-existing failure in `tests/test_agy_runipd_cli.py`:**
      1. *Why 0 failures across `tests/test_agy_runipd_cli.py` cannot be achieved inside approved scope:* `tests/test_agy_runipd_cli.py` is outside declared `scope_paths`, and editing a failing out-of-scope test to make a run pass violates the scope fence and the non-modification rule.
      2. *Empirical proof the failure predates this turn on starting HEAD `fc8607c8c`:* Commit `e0970f15c` (executed plan `67gir-mun66`, 2026-12-07) updated `RUN_POLICY_FLAGS` `--type` help text in `agent_workflows/runner_shared.py` without updating the non-core test at `tests/test_agy_runipd_cli.py:1935`:
         ```text
         $ git show fc8607c8c:agent_workflows/runner_shared.py | grep -n -A 12 'flag="--type"'
         20487:        flag="--type",
         ...
         20495-            "only: a type never joins 'reviews' or 'all' implicitly. 'all' and named "
         20496-            "selectors accept 'ipd', 'spec', 'backlog', and 'prompt'. 'reviews' enumerates "

         $ git show fc8607c8c:tests/test_agy_runipd_cli.py | sed -n '1933,1938p'
                         self.assertNotIn("'plan' and 'execute' are accepted", rendered)
                         self.assertIn(
                             "'all' and named selectors accept 'ipd', 'spec', and 'backlog'.",
                             rendered,
                         )
                         self.assertNotIn("Honored by the review sweep ONLY", rendered)
         ```
         This turn's `agent_workflows/runner_shared.py` diff touches neither `RUN_POLICY_FLAGS` nor `tests/test_agy_runipd_cli.py`. The pre-existing test bug is logged in decision `D-01` (`decisions-and-questions.md`) and reported in `defect_report` with open backlog carrier `34diq-duc46` (`.aw/records/backlog/open/20261207-agyhelptest-01-34diq-duc46-update-type-help-assertion-for-prompt.backlog.md`).
      3. *Satisfiable counterparts passed with 0 failures:*
         - `python3 -m pytest tests/test_typed_queue_entries.py -vv`: `27 passed` (0 failures), including both new tests:
           ```text
           [gw1] [  3%] PASSED tests/test_typed_queue_entries.py::TestRunTypeRefusalsAlignedWithSpec::test_enforce_requested_action_unimplemented_fallback_omits_stale_dispatch_claim
           [gw1] [  7%] PASSED tests/test_typed_queue_entries.py::TestRunTypeRefusalsAlignedWithSpec::test_refuse_unrunnable_selected_types_admits_all_queueable_and_refuses_non_runnable
           ```
         - `python3 -m pytest tests/test_typed_queue_entries.py tests/test_oc_runipd.py -vv`: `206 passed in 20.19s` (0 failures).
         - `python3 -m pytest tests/test_agy_runipd_cli.py -k "not test_action_and_type_help_reflect_implemented_capabilities" -vv`: `57 passed in 7.81s` (0 failures; 1 deselected).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual output of `aw specs note .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md --message ...` (exercising `agent_workflows/specs.py::run_note` in `E-04`), `git diff .aw/records/meta/52put-kuc22.jsonl` showing the appended `op: "note"` event citing `61pup-pam78` and `90qug-did78`, and `aw show 52put-kuc22 --history` confirming status remains `approved` with zero new `transition` events.
  - Observed evidence:
    - `aw specs note .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md --message "Amended Sections 0 and 6 (plan 61pup-pam78, backlog 90qug-did78): recorded shipped universal artifact dispatch (spec 52zoy-zeg35 implemented 2026-10-25, plus prompt in plan 67gir-mun66) and fixed aw find specs --status (backlog 47pen-moc94, plan 65neb-hiq83); normative requirements R-01..R-16 and approved status unchanged."`:
      ```text
      aw specs note: appended a note event to .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
      ```
    - `git diff -U0 .aw/records/meta/52put-kuc22.jsonl`:
      ```diff
      diff --git a/.aw/records/meta/52put-kuc22.jsonl b/.aw/records/meta/52put-kuc22.jsonl
      index 7e7252032..af532d57d 100644
      --- a/.aw/records/meta/52put-kuc22.jsonl
      +++ b/.aw/records/meta/52put-kuc22.jsonl
      @@ -8,0 +9 @@
      +{"actor":{"tool":"aw specs"},"append":8,"at":"2026-12-07T20:59:41.251162+00:00","message":"Amended Sections 0 and 6 (plan 61pup-pam78, backlog 90qug-did78): recorded shipped universal artifact dispatch (spec 52zoy-zeg35 implemented 2026-10-25, plus prompt in plan 67gir-mun66) and fixed aw find specs --status (backlog 47pen-moc94, plan 65neb-hiq83); normative requirements R-01..R-16 and approved status unchanged.","op":"note","seq":8,"v":1}
      ```
    - `aw show 52put-kuc22 --history` (header and trailing events confirming status `approved` and zero new `transition` events):
      ```text
      == specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md (52put-kuc22, status approved)
       seq  at                         op          detail
         0  2026-12-03T23:51:24Z       checkpoint  ... status=approved ...
         ...
         7  2026-12-03T23:51:24Z       review      gate round 1 APPROVE WITH REVISIONS APPLIED  aw migrate metadata
         8  2026-12-07T20:59:41.251162+00:00  note        aw specs  Amended Sections 0 and 6 (plan 61pup-pam78, backlog 90qug-did78): recorded shipped universal artifact dispatch (spec 52zoy-zeg35 implemented 2026-10-25, plus prompt in plan 67gir-mun66) and fixed aw find specs --status (backlog 47pen-moc94, plan 65neb-hiq83); normative requirements R-01..R-16 and approved status unchanged.
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the actual outputs of `aw specs check 52put-kuc22` (exit 0, `all specs conform`), `python3 -m pytest tests/test_typed_queue_entries.py tests/test_spec_review_attestation.py tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py` (0 failures), bare `python3 -m pytest` or `aw suite` (pass summary, 0 failures), `aw check all --agent` (`"error": 0` in `findings_by_severity`, zero findings on `61pup-pam78`, `52put-kuc22`, `90qug-did78`, or `tests/test_typed_queue_entries.py`, and zero new findings on `agent_workflows/runner_shared.py`, with only the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics on historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` unchanged and allowing exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short` before commit, and the `aw commit 61pup-pam78` commit hash.
  - Observed evidence:
    - `aw specs check 52put-kuc22`:
      ```text
      aw specs check: all specs conform. 1 specs checked.
      exit=0
      ```
    - `python3 -m pytest tests/test_typed_queue_entries.py tests/test_spec_review_attestation.py tests/test_check_engine_test_citation.py tests/test_spec_path_citations.py`:
      ```text
      64 passed in 4.11s
      ```
    - `aw suite`:
      ```text
      NOTE: 9444 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3919 passed, 1 skipped, 11 warnings in 79.76s (0:01:19)
      ```
    - `aw check all --agent` (exit 1 solely on pre-existing warning `check.system-layout-missing`; `"error": 0`; zero findings on `61pup-pam78`, `52put-kuc22`, `90qug-did78`, or `tests/test_typed_queue_entries.py`; only the two pre-existing `info` `check.source-test-citation-dangling` diagnostics on `agent_workflows/runner_shared.py:18742` and `:39046`):
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":1,"info":47},"evidence":["inventory","rules"]}
      ```
    - `aw sanitize --agent`:
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11494,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - `git status --short` before commit:
      ```text
       M .aw/records/meta/52put-kuc22.jsonl
       M .aw/records/plans/pending/20261207-spec52text-01-61pup-pam78-amend-spec-52put-kuc22-sections-0-and-6-and-stale-per-type-d.ipd.md
       M .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
       M agent_workflows/runner_shared.py
       M tests/test_typed_queue_entries.py
      ```
    - `aw commit 61pup-pam78` commit hash: `ec9686d784b06a5e65c959069035e3cc6082be0c` (`aw commit: committed 5 path(s): ec9686d784b06a5e65c959069035e3cc6082be0c`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/61pup-pam78.jsonl`): only `.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md`, `.aw/records/meta/52put-kuc22.jsonl`, `agent_workflows/runner_shared.py`, and `tests/test_typed_queue_entries.py`, plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Never change specification `52put-kuc22`'s `approved` status and never pass `--by-human`. Commit only through `aw commit 61pup-pam78 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 61pup-pam78 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).

---
id: 79mab-keg49
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/79mab-keg49.jsonl; use `aw show 79mab-keg49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document aw oq v2 commands across authoring surfaces within block budget

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the real structured Open Question (OQ) Command-Line Interface (CLI) verbs (`aw oq add <id6> --from-json <FILE|->`, `revise`, `list`, `show`, `resolve`, `defer`, `check`, schema `aw.question/v2`, per `/aw-askme`) across all four agent authoring surfaces (`agent_workflows/engine.py` managed `AGENTS.md` block while staying at or below 8,192 UTF-8 bytes, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md`) and synchronize their tracked repository mirrors and manifest hashes.

```mermaid
flowchart LR
    Engine["agent_workflows/engine.py"] --> Agents["AGENTS.md and GEMINI.md (<= 8192 B)"]
    Engine --> Quick[".aw/AGENT_QUICKSTART.md"]
    PlansTmpl[".aw/system/workflows/templates/plans-README.md"] --> PlansRepo[".aw/records/plans/README.md"]
    PlansTmpl --> Retired["engine.py::RETIRED_SCAFFOLD_README_HASHES"]
    Assess[".aw/system/workflows/assess/assess.md"] --> Manifest[".aw/system/managed-sections.json"]
    Agents --> Manifest
    PlansTmpl --> Manifest
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update `engine.py` managed block and quickstart template

- [ ] E-01 Update `agent_workflows/engine.py::agents_pointer_prose` to direct IPD authors to manage open questions with `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, never legacy Markdown `### OQ-*` blocks), tightening adjacent phrasing if needed so `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` both remain strictly at or below 8,192 UTF-8 bytes (current `aw` measurement: 8,134 bytes, leaving 58 bytes of headroom) and preserve every rule checked by `tests/test_walktest_offline.py` and `tests/test_records_readme_pointers.py`. Also update `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` (`## Which command writes which field`) to add a row for structured `aw.question/v2` open questions documenting `aw oq add <id6> --from-json <FILE|->`, `aw oq revise`, `aw oq list`, `aw oq show`, `aw oq resolve`, `aw oq defer`, and `aw oq check` (per `/aw-askme`).
  - Depends on: none
  - Expected outcome: `engine.agents_managed_block(target_layout="aw")` and `target_layout="legacy"` both document `aw oq add` (`aw.question/v2`), measure `<= 8192` UTF-8 bytes, and pass `tests/test_walktest_offline.py`; `engine._AGENT_QUICKSTART_TEMPLATE` documents the `aw oq` verb family.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Sync `AGENTS.md`, `GEMINI.md`, and `.aw/AGENT_QUICKSTART.md` so the managed `aw:pointer` section in `AGENTS.md` and `GEMINI.md` matches `engine.agents_pointer_prose(target_layout="aw")` and `.aw/AGENT_QUICKSTART.md` matches `engine._AGENT_QUICKSTART_TEMPLATE` byte-for-byte.
  - Depends on: E-01
  - Expected outcome: `AGENTS.md`, `GEMINI.md`, and `.aw/AGENT_QUICKSTART.md` are in exact sync with `agent_workflows/engine.py`, and `AGENTS.md` stays below the 32,768-byte cutoff verified in `tests/test_walktest_offline.py::test_representative_projects_stay_visible_under_32768_byte_codex_cutoff`.
  - Action receipt:
  - Execution state: pending

### Task group 2: Update plans README template, repo mirror, assess workflow, and manifest hashes

- [ ] E-03 Record the pre-edit SHA-256 of `.aw/system/workflows/templates/plans-README.md` (currently `c0a3406ced4e8af567e13d33f5ff7a94ce26d1d18b5612d45f1d1ebf351c63b2`; recompute before editing in case an earlier commit changed it) in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]`. Then update `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md` to document structured `aw.question/v2` open questions (`aw oq add <id6> --from-json <FILE|->`, `revise`, `list`, `show`, `resolve`, `defer`, `check`, authored per `/aw-askme`) and state that post-cutover plans must leave `## Open questions` as `None.` when there are no human decisions and must not write legacy Markdown `### OQ-*` blocks or non-human (`Owner: executor` / `Owner: agent`) items.
  - Depends on: E-01
  - Expected outcome: Both `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md` clearly document the `aw oq` command family (`aw.question/v2`) with no em or en dashes in user-facing prose, and `tests/test_retired_scaffold_readme_hashes.py` and `tests/test_doctor_doc_parity.py` pass.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Update `.aw/system/workflows/assess/assess.md` (under `## Operating mode (assess, then propose)` and `## The IPD you produce`) to direct authors to record any unresolved human decisions with `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, per `/aw-askme`) rather than legacy Markdown `### OQ-*` stubs, leaving `## Open questions` as `None.` when no human decisions remain.
  - Depends on: E-03
  - Expected outcome: `.aw/system/workflows/assess/assess.md` explicitly names `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) and `/aw-askme` without em or en dashes.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Refresh the SHA-256 digests in `.aw/system/managed-sections.json` for the `pointer` section entries of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md` to match the edited files on disk.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: Every updated managed file and section in `.aw/system/managed-sections.json` matches its on-disk content hash with zero drift.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/engine.py::agents_managed_block(target_layout="aw")` currently measures 8,134 UTF-8 bytes against the hard 8,192-byte budget enforced by `tests/test_walktest_offline.py` and `tests/test_instrdiscovery_install_upgrade.py` (58 bytes of headroom; `legacy` layout measures 7,961 bytes with 231 bytes of headroom). Any wording added to `agents_pointer_prose` must fit within 8,192 bytes for both layouts without dropping any link or rule tested by `tests/test_walktest_offline.py` or `tests/test_records_readme_pointers.py`.
- `tests/test_walktest_offline.py` asserts that `.aw/AGENT_QUICKSTART.md` equals `engine._AGENT_QUICKSTART_TEMPLATE` byte-for-byte.
- Editing `.aw/system/workflows/templates/plans-README.md` requires adding its pre-edit SHA-256 to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]` so `tests/test_retired_scaffold_readme_hashes.py` and `tests/test_doctor_doc_parity.py` pass (same pattern as commit `0cafb4263`).
- The `pointer` managed sections of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md` are tracked in `.aw/system/managed-sections.json`.
- User-facing prose (READMEs, quickstarts, and workflow guides) must contain zero em dashes or en dashes.
- The real `aw oq` CLI verbs implemented in `agent_workflows/oq_cli.py` are `add` (`aw oq add <id6> --from-json <FILE|->`), `revise`, `list`, `show`, `resolve`, `defer`, and `check` (never `aw oq open`).

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/engine.py::agents_pointer_prose`, `AGENTS.md`, `GEMINI.md` | The always-loaded managed pointer block never mentions `aw oq` or `aw.question/v2`. | Authors have no prompt-time pointer to the structured `aw oq add` command. |
| F-02 | High | `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, `.aw/AGENT_QUICKSTART.md` | The `## Which command writes which field` table omits `aw oq` completely. | Agents consulting the command-to-field reference find no CLI verb for open questions and fall back to hand-writing Markdown. |
| F-03 | High | `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md` | Neither the plans README template/mirror nor the assess workflow mentions `aw oq add <id6> --from-json <FILE|->` or `aw.question/v2`. | Plans drafted via `/aw-assess` or backlog graduation rely on legacy Markdown `### OQ-*` conventions. |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/engine.py::agents_pointer_prose` under `### Authoring and executing IPDs` (or `### Acting on a backlog item`) to cite `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) while staying `<= 8192` UTF-8 bytes in both `aw` and `legacy` layouts; add the `aw oq` row to `_AGENT_QUICKSTART_TEMPLATE`.
2. Sync `AGENTS.md`, `GEMINI.md`, and `.aw/AGENT_QUICKSTART.md` from `engine.py`.
3. Add the pre-edit SHA-256 of `.aw/system/workflows/templates/plans-README.md` to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]`, and document `aw oq add|revise|list|show|resolve|defer|check` (`aw.question/v2`, per `/aw-askme`) in `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md`.
4. Document `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) in `.aw/system/workflows/assess/assess.md`.
5. Update the SHA-256 digests in `.aw/system/managed-sections.json` for all modified managed sections and workflow templates.

## Deferred / out of scope (with reason)

- Updating IPD scaffold skeletons and assess IPD templates (owned by prerequisite plan `86zaq-fez18`).
  - Carrier: 86zaq-fez18
- Updating runner preflight behavior and production prompt lines in `agent_workflows/runner_shared.py` (owned by sibling plan `22ses-kos92`).
  - Carrier: 22ses-kos92

## Scope check

- Over-scope: none. Every file in `Scope-Paths` is one of the four authoring surfaces requested in backlog item `28wet-toy35` or its required repository mirror/manifest hash file.
- Under-scope: none. All four requested documentation surfaces, both `AGENTS.md` and `GEMINI.md`, `.aw/records/plans/README.md`, `RETIRED_SCAFFOLD_README_HASHES`, and `.aw/system/managed-sections.json` are covered.

## Required tests / validation

- Measure exact UTF-8 byte lengths of `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` and confirm both are `<= 8192`.
- Run targeted suites: `python3 -m pytest tests/test_walktest_offline.py tests/test_instrdiscovery_install_upgrade.py tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py tests/test_engine_restored_behavior.py`.
- Run the core test suite bare: `python3 -m pytest`, plus `aw check citations`.

## Spec / documentation sync

- Updates `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md`, and `.aw/system/managed-sections.json`. No `.spec.md` edits are needed in this plan.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste Python output printing the exact UTF-8 byte lengths of `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` (both `<= 8192`), confirming both contain `aw oq add` and `aw.question/v2`, and confirming `engine._AGENT_QUICKSTART_TEMPLATE` contains `aw oq add`, `revise`, `resolve`, and `defer`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste Python verification output confirming `.aw/AGENT_QUICKSTART.md == engine._AGENT_QUICKSTART_TEMPLATE` and that the `aw:pointer` section of both `AGENTS.md` and `GEMINI.md` equals `engine.agents_pointer_prose(target_layout="aw")`, plus pytest output from `tests/test_walktest_offline.py` and `tests/test_instrdiscovery_install_upgrade.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py` showing all tests pass, plus grep confirmation that `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md` document `aw oq add <id6> --from-json <FILE|->` and `aw.question/v2` with zero em or en dashes.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff .aw/system/workflows/assess/assess.md` confirming `aw oq add <id6> --from-json <FILE|->`, `aw.question/v2`, and `/aw-askme` guidance with zero em or en dashes.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste Python SHA-256 verification showing `.aw/system/managed-sections.json` entries for the `pointer` sections of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md` match on-disk content, plus actual runner output of bare `python3 -m pytest` and `aw check citations`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, and `.aw/system/workflows/assess/assess.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 79mab-keg49 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 79mab-keg49 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.

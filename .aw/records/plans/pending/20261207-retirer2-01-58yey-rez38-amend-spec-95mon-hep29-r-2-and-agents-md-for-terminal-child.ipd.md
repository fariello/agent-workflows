---
id: 58yey-rez38
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/58yey-rez38.jsonl; use `aw show 58yey-rez38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend spec 95mon-hep29 R-2 and AGENTS.md for terminal-child orchestrator retirement

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align specification `95mon-hep29` (`R-2` and its Section 3 decision flowchart), the managed `AGENTS.md` pointer generator (`agent_workflows/engine.py::agents_pointer_prose`), this repository's derived `AGENTS.md` managed block, and its managed-section hash manifest (`.aw/system/managed-sections.json`) with the terminal-child orchestrator retirement behavior shipped by backlog item `69sig-vom95` (commit `65e51ec0`, 2026-09-24). This closes graduated backlog item `24jay-sis70`, stops agents relying on `AGENTS.md` from giving false advice about which Sets retire, and removes the remaining spec-vs-code drift blocking `95mon-hep29` from moving to `implemented` once this Implementation Plan Document (IPD) is finalized.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend specification `95mon-hep29` `R-2` and record the amendment note

- [x] E-01 Amend `- R-2` and the matching Section 3 Mermaid flowchart in `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, and log the amendment in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`.
  1. In `## 3. Requirements` of `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, amend `- R-2` citing backlog `69sig-vom95` (commit `65e51ec0`, 2026-09-24). State that orchestrator retirement is gated on every child having reached a terminal on-disk IPD status from the allowlist `ipd_schema.TERMINAL` (`executed`, `superseded`, or `not-executed`), evaluated by `runner_shared.set_retirement_terminal_statuses()`.
  2. State in `- R-2` that no non-terminal on-disk IPD status from `ipd_schema.RECOGNIZED_STATUS` (`draft`, `to-review`, `reviewed`, `approved`, `auto-approved`, `reusable`) and no non-success run status (`fail-gate` [legacy `substantially-complete`, `blocked`, `failed-safely`], `fail-depend` [legacy `dependency-blocked`], `fail-merge` [legacy `merge-needs-human`, `merge-refused`, `integration-blocked`, `merge-conflict`], `fail-verify` [legacy `partial`], `fail-begin`, `fail-lane`, `not-run` [legacy `not-attempted`], `interrupted`) qualifies.
  3. State in `- R-2` the two invariants shipped by `65e51ec0`: (a) an `executed:` dependency edge keeps a separate success-only bar (`runner_shared.EXECUTION_SUCCESS_STATES` and `runner_shared.SET_RETIREMENT_DONE_STATUS == "executed"`) and continues to refuse `superseded` and `not-executed` prerequisites; and (b) `runner_shared.evaluate_set_retirement`'s `RetirementDecision.detail` (logged in run `events.jsonl` and `evidence["eligibility"]["detail"]`) names each child's actual disposition (`executed` versus deliberately retired `superseded` or `not-executed`) rather than asserting every child executed, aligning with `R-4`'s honesty principle.
  4. In the Section 3 Mermaid `flowchart TD` of `95mon-hep29`, update decision node `B` from `All children executed on disk? (R-1, R-2)` to `All children terminal on disk (executed, superseded, or not-executed)? (R-1, R-2)`, and clarify the `R-8` edge label from `No: non-success terminal child` to `No: child in non-success terminal run state` so on-disk IPD terminal status and run-queue terminal status stay distinct and the diagram matches the normative `R-2` text per technical writing standard requirement 12(d).
  5. Leave `status: approved` in the front-matter mirror and historical Section 2 (`## 2. Measured current state`, snapshot at HEAD `844d195c`, 2026-09-06) unchanged.
  6. Append a dated amendment note to `.aw/records/meta/95mon-hep29.jsonl` by running: `aw specs note .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md --message "AMENDED (plan 58yey-rez38, backlog 24jay-sis70): R-2 and Section 3 diagram updated for terminal-child orchestrator retirement (executed, superseded, not-executed) shipped by backlog 69sig-vom95 (commit 65e51ec0, 2026-09-24); evaluate_set_retirement disposition detail honesty and executed: dependency-edge separation preserved."`.
  - Depends on: none
  - Expected outcome: Specification `95mon-hep29` `R-2` and its Section 3 diagram match `runner_shared.evaluate_set_retirement` (commit `65e51ec0`), cite backlog `69sig-vom95`, preserve `status: approved`, pass `aw specs check`, and carry the dated amendment note in `.aw/records/meta/95mon-hep29.jsonl`.
  - Execution state: performed

### Task group 2: Update `engine.py` managed-block prose, reconcile `AGENTS.md` and section records, and update `CHANGELOG.md`

- [x] E-02 Update all three orchestrator-retirement statements in `agent_workflows/engine.py::agents_pointer_prose` to match terminal-child retirement while remaining target-neutral and free of em or en dashes.
  1. In the `"WHAT THE RUNNER DOES FOR YOU"` paragraph of `agent_workflows/engine.py::agents_pointer_prose`, replace `"and once every child of its Set is \`executed\` ON DISK the runner retires it to \`executed\` in that same run"` with `"and once every child of its Set has reached a TERMINAL status ON DISK (\`executed\`, \`superseded\`, or \`not-executed\`) the runner retires it to \`executed\` in that same run"`.
  2. In the `"WHAT RETIREMENT DELIBERATELY REFUSES"` paragraph of `agent_workflows/engine.py::agents_pointer_prose`, replace `"Retirement is gated on EVERY child being \`executed\` and on nothing else qualifying, so the runner REFUSES to retire an orchestrator whose child table declares an unauthored row, whose Set has no children, whose children this run cannot finish, or whose own transition refuses; and it names WHICH of those it hit."` with `"Retirement is gated on EVERY child having reached a TERMINAL status (\`executed\`, \`superseded\`, or \`not-executed\`) and on no non-terminal status qualifying (a deliberately retired \`superseded\` or \`not-executed\` child ends its participation in the Set and is named by its actual disposition, while an \`executed:\` dependency edge still requires \`executed\`), so the runner REFUSES to retire an orchestrator whose child table declares an unauthored row, whose Set has no children, whose children are not all terminal (or fail to finish in this run), or whose own transition refuses; and it names WHICH of those it hit."`.
  3. In the `"AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN"` paragraph of `agent_workflows/engine.py::agents_pointer_prose`, replace `"the runner RETIRES an orchestrator once every child is \`executed\` and deliberately SKIPS the pre-transition E/V checkpoint"` with `"the runner RETIRES an orchestrator once every child has reached a terminal status (\`executed\`, \`superseded\`, or \`not-executed\`) and deliberately SKIPS the pre-transition E/V checkpoint"`.
  4. Keep the updated prose target-neutral (include none of the repository-only tokens pinned by `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` and no dangling file paths) and write zero em or en dashes.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose(target_layout="aw")` and `engine.agents_pointer_prose(target_layout="legacy")` state terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`) consistently across all three retirement paragraphs, preserve the distinction from `executed:` dependency edges, omit all three stale `executed`-only claims (`"once every child of its Set is \`executed\`"`, `"EVERY child being \`executed\` and on nothing else qualifying"`, and `"once every child is \`executed\`"`), and remain target-neutral with zero em or en dashes.
  - Execution state: performed

- [x] E-03 Reconcile this repository's `AGENTS.md` managed block and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`, and record the user-perceptible fix in `CHANGELOG.md`.
  1. Run `python3 -m tools.regen_agents_block` to rewrite only the `<!-- aw:block -->...<!-- /aw:block -->` region of `AGENTS.md` from `engine.agents_managed_sections("aw")` and update the `AGENTS.md#aw:pointer` section hash in `.aw/system/managed-sections.json` without touching `GEMINI.md`, unrelated manifest entries, or any bytes outside the markers; then run `python3 -m tools.regen_agents_block --check` to confirm exit 0. Do not run `aw install .` (which writes files outside this plan's scope, such as `GEMINI.md`).
  2. Add one `- Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (plain language, zero em or en dashes) stating that the managed `AGENTS.md` pointer (`agent_workflows/engine.py::agents_pointer_prose`) and specification `95mon-hep29` `R-2` now document terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`, shipped in `69sig-vom95`) instead of claiming only `executed` qualifies.
  - Depends on: E-02
  - Expected outcome: `AGENTS.md` contains `engine.agents_managed_block(target_layout="aw").strip()` with only the three retirement paragraphs changed inside `<!-- aw:block -->...<!-- /aw:block -->`, `.aw/system/managed-sections.json` records the updated `AGENTS.md#aw:pointer` hash cleanly (`python3 -m tools.regen_agents_block --check` exits 0), every byte outside the managed block and all unrelated manifest entries are untouched, and `CHANGELOG.md` documents the fix under `## 2.0.0 (pending)`.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-04 Add behavioral tests in `tests/test_orchestrator_retirement.py` verifying that `engine.agents_pointer_prose`, this repository's `AGENTS.md`, and fresh `aw install` output match terminal-child orchestrator retirement (`95mon-hep29` `R-2` and `R-11`).
  1. Add a behavioral test class (for example `RetirementDocumentationMatchesCodeTests`, testing observable outputs only and never inspecting source text or Abstract Syntax Trees (ASTs)) in `tests/test_orchestrator_retirement.py` that asserts:
     - for both `target_layout="aw"` and `target_layout="legacy"`, `engine.agents_pointer_prose(target_layout=layout)` states that every child reaching a terminal status (`executed`, `superseded`, or `not-executed`) qualifies for orchestrator retirement, states that an `executed:` dependency edge still requires `executed`, contains none of the three stale `executed`-only claims (`"once every child of its Set is \`executed\`"`, `"EVERY child being \`executed\` and on nothing else qualifying"`, or `"once every child is \`executed\`"`), and contains no em or en dashes (`\u2014`, `\u2013`) in the retirement paragraphs;
     - this repository's `AGENTS.md` contains `engine.agents_managed_block(target_layout="aw").strip()`;
     - a fresh `aw install` into a temporary git repository (via `tests.support.init_repo` and `tests.support.run_installer`) writes an `AGENTS.md` managed block containing the terminal-child retirement guidance and none of the three stale `executed`-only claims.
  - Depends on: E-03
  - Expected outcome: Behavioral tests pass for both layouts, for this repository's synchronized `AGENTS.md`, and for a fresh `aw install` target without triggering the 2-second slow-test allowlist check.
  - Execution state: performed

- [x] E-05 Run static type checking, targeted pytest suites, `aw specs check`, the bare core pytest suite, repository checks, and leak scanning, then commit path-scoped via `aw commit 58yey-rez38 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/engine.py`.
  2. Run targeted tests: `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""`.
  3. Run `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  4. Commit all seven modified files through `aw commit 58yey-rez38 -- .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md .aw/records/meta/95mon-hep29.jsonl agent_workflows/engine.py AGENTS.md .aw/system/managed-sections.json tests/test_orchestrator_retirement.py CHANGELOG.md`.
  - Depends on: E-04
  - Expected outcome: Static type checks, targeted tests (including `test_agents_section_records.py` live section-hash guard and target-neutral install checks), `aw specs check`, bare core pytest suite, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::evaluate_set_retirement` already accepts any terminal on-disk IPD status from `runner_shared.set_retirement_terminal_statuses()` (derived from `ipd_schema.TERMINAL`: `executed`, `superseded`, `not-executed`, shipped by backlog `69sig-vom95`, commit `65e51ec0`, 2026-09-24). It keeps `runner_shared.SET_RETIREMENT_DONE_STATUS = "executed"` and `runner_shared.EXECUTION_SUCCESS_STATES` separate for `executed:` dependency edges, and its eligible `RetirementDecision.detail` names each child's actual disposition (`executed` versus `deliberately retired and will never run (<id6>: <status>)`). Recognized non-terminal IPD statuses in `agent_workflows/ipd_schema.py` are `PRE_TERMINAL` (`draft`, `to-review`, `reviewed`, `approved`, `auto-approved`) plus `reusable`.
- `tests/test_orchestrator_retirement.py::TypedRefusalReasons.test_a_deliberately_retired_child_does_not_wedge_its_set` already pins both directions of `evaluate_set_retirement` (`superseded` and `not-executed` retire with honest disposition detail; non-terminal `approved` still refuses).
- `agent_workflows/engine.py::agents_pointer_prose` generates the `aw:pointer` section rendered by `engine.agents_managed_block(target_layout="aw")`. This repository's `AGENTS.md` matches `engine.agents_managed_block(target_layout="aw").strip()`, and `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` (marked `pytest.mark.core`) enforces that `.aw/system/managed-sections.json` hashes stay synchronized with `AGENTS.md`. The canonical repo-local developer tool `tools/regen_agents_block.py` (`python3 -m tools.regen_agents_block`) rewrites only `<!-- aw:block -->...<!-- /aw:block -->` in `AGENTS.md` and updates section hashes in `.aw/system/managed-sections.json` while leaving `GEMINI.md` and unrelated manifest entries untouched.
- `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` pins that the installed `AGENTS.md` managed block contains no repository-only tokens (`python3 -m pytest`, `pyproject.toml`, `RELEASING.md`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES`, `oc_runipd.py`, `runner_shared.py`, `ipd-spec`) and zero dangling doc references.
- `tests/test_authoring_coverage_guidance.py::FreshInstallManagedBlockTests.test_fresh_install_writes_agents_md_with_precondition` uses `tests.support.init_repo` and `tests.support.run_installer` to test installed `AGENTS.md` output in ~0.6s (well below the 2-second slow-test threshold).
- `AGENTS.md` execution contract prohibits em or en dashes in user-facing prose (`AGENTS.md`, `CHANGELOG.md`, and the managed pointer text in `engine.py::agents_pointer_prose`).
- Prior amendments to specification `95mon-hep29` recorded dated notes in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note` while leaving `status: approved` intact. Because `agent_workflows/ipd_lifecycle.py::_is_own_meta_log_path` auto-exempts only the executing plan's own metadata log, `.aw/records/meta/95mon-hep29.jsonl` is declared explicitly in `scope_paths`.
- Editing an approved specification declared in `scope_paths` triggers the runner's spec-edit acknowledgement gate (`--ack-spec-edits <justification>`, specification `76hik-sih74` Section 2.5c).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`## 3. Requirements`, `- R-2` and Section 3 Mermaid flowchart) | `- R-2` still states `"RETIREMENT IS GATED ON EVERY CHILD BEING \`executed\`. No other state qualifies."` and the Section 3 flowchart node `B` still asks `"All children executed on disk? (R-1, R-2)"`, contradicting `runner_shared.evaluate_set_retirement` since backlog `69sig-vom95` (commit `65e51ec0`, 2026-09-24). |
| F-02 | `agent_workflows/engine.py::agents_pointer_prose` (`"WHAT THE RUNNER DOES FOR YOU"`, `"WHAT RETIREMENT DELIBERATELY REFUSES"`, and `"AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN"` paragraphs) and derived `AGENTS.md` | All three paragraphs still claim that retirement occurs `"once every child of its Set is \`executed\` ON DISK"`, `"Retirement is gated on EVERY child being \`executed\` and on nothing else qualifying"`, and `"the runner RETIRES an orchestrator once every child is \`executed\`"`, misinforming agents in this repository and in every installed target repository about which Sets retire. |
| F-03 | `tests/test_orchestrator_retirement.py` | The suite pins `evaluate_set_retirement` for `superseded` and `not-executed` children, but no behavioral test checks that `engine.agents_pointer_prose`, this repository's `AGENTS.md`, and fresh `aw install` output match the shipped terminal-child retirement rule (`95mon-hep29` `R-11`). |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend `- R-2` and the Section 3 Mermaid flowchart in `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` citing backlog `69sig-vom95` (commit `65e51ec0`), and append a dated amendment note to `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`.
2. `E-02`: Update all three orchestrator-retirement paragraphs in `agent_workflows/engine.py::agents_pointer_prose` to describe terminal-child retirement (`executed`, `superseded`, or `not-executed`), preserve the `executed:` dependency-edge distinction, keep the prose target-neutral, and use zero em or en dashes.
3. `E-03`: Reconcile `AGENTS.md` (`<!-- aw:block -->...<!-- /aw:block -->`) and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`, and add a `- Fixed:` bullet to `CHANGELOG.md` under `## 2.0.0 (pending)`.
4. `E-04`: Add behavioral tests in `tests/test_orchestrator_retirement.py` verifying `engine.agents_pointer_prose` (both layouts), `AGENTS.md` generator synchronization, and fresh `aw install` output.
5. `E-05`: Run `mypy`, targeted pytest suites (including `test_agents_section_records.py` and target-neutral install tests), `aw specs check`, bare core `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit all seven modified files path-scoped.

```mermaid
flowchart TD
    START["evaluate_set_retirement(repo, setid) reads Set on disk"] --> TABLE{"Child table fully authored? (R-3)"}
    TABLE -->|No| REF_ROW["Refuse: RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS"]
    TABLE -->|Yes| TERM{"All children in ipd_schema.TERMINAL on disk (executed, superseded, not-executed)? (R-1, R-2)"}
    TERM -->|"No: child in non-success terminal run state"| TERM_RUN["Terminate Set in runner (R-8)"]
    TERM -->|"No: non-terminal IPD child remains"| DEFER["Refuse: RETIRE_REFUSED_UNFINISHED_CHILDREN / defer (R-7)"]
    TERM -->|Yes| COV{"Orchestrator carries uncovered work? (R-12)"}
    COV -->|Yes| REF_COV["Refuse unattended or prompt (R-12)"]
    COV -->|No| RETIRE["Retire orchestrator as runner rollup; record each child's actual disposition in eligibility detail (R-4, R-5)"]
```

## Deferred / out of scope (with reason)

- Transitioning specification `95mon-hep29` from `approved` to `implementing` and then `implemented`: intentionally performed after this plan is finalized to `.aw/records/plans/executed/`. `agent_workflows/specs.py::_evidence_resolvable` requires `aw specs set implemented 95mon-hep29 --evidence <path>` to cite an existing file under `.aw/records/plans/executed/`, whereas this plan stays in `.aw/records/plans/pending/` until `aw ipd finalize` completes. Once `58yey-rez38` reaches `executed/`, `95mon-hep29` can move `approved -> implementing -> implemented` citing the finalized `58yey-rez38` IPD alongside `37sah-piw87`.
  - Carrier-Declined: Post-finalization spec closure is a standard two-step `aw specs set` transition (`approved -> implementing -> implemented`) citing the executed IPD after `aw ipd finalize`, not a separate code or design deliverable.
- Modifying `agent_workflows/runner_shared.py::evaluate_set_retirement` or `set_retirement_terminal_statuses`: already implements terminal-child orchestrator retirement (`ipd_schema.TERMINAL`), honest per-child disposition detail, and `executed:` dependency-edge separation since commit `65e51ec0` (backlog `69sig-vom95`).
  - Carrier-Declined: Shipped behavior in `agent_workflows/runner_shared.py` already satisfies the amended `95mon-hep29` `R-2` and is covered by `tests/test_orchestrator_retirement.py`.
- Updating residual `"every child ... executed"` wording in `agent_workflows/ipd_lifecycle.py::rollup_history_message` (which still renders `"every child of Set {setid} reached executed"` on rollup history lines), `agent_workflows/runner_shared.py::_ORCH_REASON_TEXT`, and secondary summaries in specs `76hik-sih74` (Section 2.5b) and `96neb-muh63` (Section 3.6): outside backlog `24jay-sis70`, which is scoped to amending spec `95mon-hep29` `R-2`, fixing `engine.py::agents_pointer_prose`, and regenerating `AGENTS.md`.
  - Carrier-Declined: Separate runtime-wording and cross-spec follow-up outside `24jay-sis70`'s bounded scope; `E-01` avoids falsely claiming `rollup_history_message` already names per-child dispositions.

## Scope check

- Over-scope: none. Only specification `95mon-hep29`, its metadata log (`.aw/records/meta/95mon-hep29.jsonl`), `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_orchestrator_retirement.py`, and `CHANGELOG.md` are modified. No runner logic in `agent_workflows/runner_shared.py` or `agent_workflows/ipd_lifecycle.py` is altered.
- Under-scope: none for backlog item `24jay-sis70`. Every stale claim in specification `95mon-hep29` (`R-2` and its Section 3 diagram), all three retirement paragraphs in `agent_workflows/engine.py::agents_pointer_prose`, `AGENTS.md`, and `.aw/system/managed-sections.json` are updated, the user-perceptible fix is recorded in `CHANGELOG.md`, and behavioral tests pin both layouts, repo synchronization, and fresh target installs.

## Required tests / validation

- `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`V-01`, `V-05`).
- `python3 -m tools.regen_agents_block --check` (`V-03`).
- `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""` (`V-02`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/engine.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- **Approved spec edit (declared in `scope_paths`)**: `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`R-2` and the matching Section 3 Mermaid flowchart) plus its amendment note in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`. Status stays `approved` during execution so the post-finalization `approved -> implementing -> implemented` transition can cite this finalized IPD in `.aw/records/plans/executed/`. Incidental `executed`-only mentions in sibling specs `76hik-sih74` (Section 2.5b) and `96neb-muh63` (Section 3.6) are noted as deferred out of `24jay-sis70`'s scope.
- **Documentation sync**: `agent_workflows/engine.py::agents_pointer_prose` (generator source, all three retirement paragraphs), `AGENTS.md` (derived `<!-- aw:block -->...<!-- /aw:block -->` region reconciled via `python3 -m tools.regen_agents_block`), `.aw/system/managed-sections.json` (`AGENTS.md#aw:pointer` hash updated by `tools.regen_agents_block`), and `CHANGELOG.md` (one `- Fixed:` bullet under `## 2.0.0 (pending)`), all with zero em or en dashes.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` showing amended `- R-2` (citing `69sig-vom95` / `65e51ec0`, `ipd_schema.TERMINAL` (`executed`, `superseded`, `not-executed`), non-terminal IPD statuses (`draft`, `to-review`, `reviewed`, `approved`, `auto-approved`, `reusable`) and non-success run-status exclusions, `executed:` dependency-edge separation, and `evaluate_set_retirement` disposition detail honesty), updated Section 3 Mermaid flowchart node `B` and `R-8` edge label, and unchanged `status: approved` and Section 2; plus pasted output of `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`all specs conform`) and `aw show 95mon-hep29 --history` showing the new amendment note.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md b/.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    index eba9df990..577382aaf 100644
    --- a/.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    +++ b/.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    @@ -161,8 +161,8 @@ so the asymmetry is known in passing but unfixed.
     flowchart TD
         Start["Evaluate Set on disk"] --> A{"Child table fully authored? (R-3)"}
         A -->|No| R1["Refuse: unauthored rows"]
    -    A -->|Yes| B{"All children executed on disk? (R-1, R-2)"}
    -    B -->|No: non-success terminal child| T1["Terminate set (R-8)"]
    +    A -->|Yes| B{"All children terminal on disk (executed, superseded, or not-executed)? (R-1, R-2)"}
    +    B -->|No: child in non-success terminal run state| T1["Terminate set (R-8)"]
         B -->|No: children unfinished| D1["Defer: reconsiderable within run (R-7)"]
         B -->|Yes| C{"Carries work no child covers? (R-12)"}
         C -->|Yes| R2["Refuse unattended or prompt (R-12)"]
    @@ -173,9 +173,25 @@ flowchart TD
       every member of the Set as it exists in the plans tree, so a run that completes only the Set's LAST
       outstanding child still retires the orchestrator. The queue remains the source of what to DISPATCH; it
       is not the source of Set membership.
    -- R-2 RETIREMENT IS GATED ON EVERY CHILD BEING `executed`. No other state qualifies. In particular
    -  `substantially-complete` does NOT (it means finalize refused, see `49niq-guv71`), nor do `fail-gate` (legacy `blocked`, `failed-safely`),
    -  `fail-depend` (legacy `dependency-blocked`), `fail-merge` (legacy `merge-needs-human`, `merge-refused`), `fail-verify` (legacy `partial`), `reviewed`, or `approved`.
    +- R-2 RETIREMENT IS GATED ON EVERY CHILD HAVING REACHED A TERMINAL ON-DISK IPD STATUS. Amended
    +  for terminal-child orchestrator retirement shipped by backlog `69sig-vom95` (commit `65e51ec0`,
    +  2026-09-24). A child qualifies for Set retirement only when its on-disk Implementation Plan
    +  Document (IPD) status is in the allowlist `ipd_schema.TERMINAL` (`executed`, `superseded`, or
    +  `not-executed`), evaluated by `runner_shared.set_retirement_terminal_statuses()`. No non-terminal
    +  on-disk IPD status from `ipd_schema.RECOGNIZED_STATUS` (`draft`, `to-review`, `reviewed`,
    +  `approved`, `auto-approved`, `reusable`) and no non-success run status (`fail-gate` [legacy
    +  `substantially-complete` (meaning finalize refused; see `49niq-guv71`), `blocked`,
    +  `failed-safely`], `fail-depend` [legacy `dependency-blocked`], `fail-merge` [legacy
    +  `merge-needs-human`, `merge-refused`, `integration-blocked`, `merge-conflict`], `fail-verify`
    +  [legacy `partial`], `fail-begin`, `fail-lane`, `not-run` [legacy `not-attempted`], `interrupted`)
    +  qualifies. Two invariants shipped by `65e51ec0` MUST hold: (a) an `executed:` dependency edge
    +  keeps a separate success-only bar (`runner_shared.EXECUTION_SUCCESS_STATES` and
    +  `runner_shared.SET_RETIREMENT_DONE_STATUS == "executed"`) and continues to refuse `superseded` and
    +  `not-executed` prerequisites; and (b) `runner_shared.evaluate_set_retirement`'s
    +  `RetirementDecision.detail` (logged in run `events.jsonl` and `evidence["eligibility"]["detail"]`)
    +  names each child's actual disposition (`executed` versus deliberately retired `superseded` or
    +  `not-executed`) rather than asserting every child executed, aligning with `R-4`'s honesty
    +  principle.
    ```
    Front-matter `status: approved` and Section 2 (`## 2. Measured current state`) remained unchanged.
    `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`:
    ```text
    aw specs check: all specs conform. 1 specs checked.
    ```
    `aw show 95mon-hep29 --history` tail:
    ```text
      13  2026-12-07T18:51:42.111682+00:00  note        aw specs  AMENDED (plan 58yey-rez38, backlog 24jay-sis70): R-2 and Section 3 diagram updated for terminal-child orchestrator retirement (executed, superseded, not-executed) shipped by backlog 69sig-vom95 (commit 65e51ec0, 2026-09-24); evaluate_set_retirement disposition detail honesty and executed: dependency-edge separation preserved.
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/engine.py` confirming all three retirement paragraphs in `engine.agents_pointer_prose` reflect terminal-child retirement (`executed`, `superseded`, or `not-executed`) and `executed:` dependency-edge separation with zero em or en dashes, plus pasted output of `python3 -c 'from agent_workflows import engine; stale = ("once every child of its Set is `executed`", "EVERY child being `executed` and on nothing else qualifying", "once every child is `executed`"); [print(l, "ok") for l in ("aw", "legacy") for p in (engine.agents_pointer_prose(l),) if all(s not in p for s in stale) and all(k in p for k in ("superseded", "not-executed", "`executed:`")) and "\u2014" not in p and "\u2013" not in p]'` printing `aw ok` and `legacy ok`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/engine.py b/agent_workflows/engine.py
    index 33bc72fde..f802901a2 100755
    --- a/agent_workflows/engine.py
    +++ b/agent_workflows/engine.py
    @@ -1662,17 +1662,22 @@ def agents_pointer_prose(
             "a dependent never precedes its dependency; dependencies are RE-CHECKED AT DISPATCH, not only "
             "at queue build, and an unmet edge marks that one item `dependency-blocked` and continues "
             "instead of failing the run; an ORCHESTRATOR is not agent-executed, and once every child of "
    -        "its Set is `executed` ON DISK the runner retires it to `executed` in that same run, on BOTH "
    +        "its Set has reached a TERMINAL status ON DISK (`executed`, `superseded`, or `not-executed`) "
    +        "the runner retires it to `executed` in that same run, on BOTH "
             "hosts, spending no agent turn, so an Order-0 parent in the queue is correct and needs no "
             "human step; and each execute item gets its own "
             "ISOLATED WORKTREE by default (`isolate_worktree`, opt out with `--no-isolate-worktree`) whose "
             "changes return through the merge-and-revalidate gate, which is why two plans naming the same "
             "file is not a hazard even in PARALLEL, let alone serially.\n"
             "WHAT RETIREMENT DELIBERATELY REFUSES, stated because the opposite claim was once made here "
    -        "and was false. Retirement is gated on EVERY child being `executed` and on nothing else "
    -        "qualifying, so the runner REFUSES to retire an orchestrator whose child table declares an "
    -        "unauthored row, whose Set has no children, whose children this run cannot finish, or whose "
    -        "own transition refuses; and it names WHICH of those it hit. A refusal leaves the plan in "
    +        "and was false. Retirement is gated on EVERY child having reached a TERMINAL status "
    +        "(`executed`, `superseded`, or `not-executed`) and on no non-terminal status qualifying "
    +        "(a deliberately retired `superseded` or `not-executed` child ends its participation in the "
    +        "Set and is named by its actual disposition, while an `executed:` dependency edge still "
    +        "requires `executed`), so the runner REFUSES to retire an orchestrator whose child table "
    +        "declares an unauthored row, whose Set has no children, whose children are not all terminal "
    +        "(or fail to finish in this run), or whose own transition refuses; and it names WHICH of "
    +        "those it hit. A refusal leaves the plan in "
             "`pending/` and is not a failure of the run. Those refusals ARE worth reporting to a human, "
             "because each needs a human act (author the missing child, run the remaining children, or "
             "resolve whatever the transition refused on).\n"
    @@ -1871,7 +1876,8 @@ def agents_pointer_prose(
             "causes exactly the lost or partial work it exists to prevent. What must NOT be there is work "
             "that exists ONLY on the parent and is covered by no child: producing a deliverable, "
             "establishing a baseline before any child runs, reconciling records afterwards. The reason is "
    -        "mechanical: the runner RETIRES an orchestrator once every child is `executed` and deliberately "
    +        "mechanical: the runner RETIRES an orchestrator once every child has reached a terminal "
    +        "status (`executed`, `superseded`, or `not-executed`) and deliberately "
             "SKIPS the pre-transition E/V checkpoint, on the premise that the parent's items are performed "
             "by nobody. Work parked on the parent is therefore marked complete having never been performed "
             "OR verified. So if you are authoring a Set and find yourself writing a STEP on the Order-0 "
    ```
    Verification snippet output:
    ```text
    aw ok
    legacy ok
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff AGENTS.md` confirming only the three retirement paragraphs inside `<!-- aw:block -->...<!-- /aw:block -->` changed (with zero em or en dashes and zero edits outside the markers), `git diff .aw/system/managed-sections.json` confirming only the `AGENTS.md#aw:pointer` hash updated, pasted output of `python3 -m tools.regen_agents_block --check` printing `Up to date: AGENTS.md managed block and section records.`, pasted output of `python3 -c "from pathlib import Path; from agent_workflows import engine; print(engine.agents_managed_block(target_layout='aw').strip() in Path('AGENTS.md').read_text(encoding='utf-8'))"` printing `True`, and pasted `git diff CHANGELOG.md` showing the new `- Fixed:` bullet under `## 2.0.0 (pending)` with zero em or en dashes.
  - Observed evidence:
    `AGENTS.md` diff summary (`git diff --stat AGENTS.md` -> `AGENTS.md | 6 +++---`, only lines 47, 48, and 102 inside `<!-- aw:block -->...<!-- /aw:block -->` updated: `"once every child of its Set has reached a TERMINAL status ON DISK (`executed`, `superseded`, or `not-executed`)"`, `"Retirement is gated on EVERY child having reached a TERMINAL status (`executed`, `superseded`, or `not-executed`) ... while an `executed:` dependency edge still requires `executed`"`, and `"the runner RETIRES an orchestrator once every child has reached a terminal status (`executed`, `superseded`, or `not-executed`)"`; dash check `AGENTS.md: em=0 en=0`).
    ```diff
    diff --git a/.aw/system/managed-sections.json b/.aw/system/managed-sections.json
    index d7f9e10b8..5a8230782 100644
    --- a/.aw/system/managed-sections.json
    +++ b/.aw/system/managed-sections.json
    @@ -1210,7 +1210,7 @@
           "host": "",
           "kind": "section",
           "logical_id": "pointer",
    -      "sha256": "d3495fc270ddb4feb929c290de8733a0a060f95624e770f42510fb9de09957df"
    +      "sha256": "b7fc08eb4336e7a1f208a662028d06167101096fe35452931925ad80505df08b"
         },
         "AGENTS.md#aw:reporting": {
           "host": "",
    ```
    `python3 -m tools.regen_agents_block --check` and managed-block membership check:
    ```text
    Up to date: AGENTS.md managed block and section records.
    True
    ```
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index fb3be4291..1f7fc367b 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: the managed `AGENTS.md` pointer (`agent_workflows/engine.py::agents_pointer_prose`) and specification `95mon-hep29` `R-2` now document terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`, shipped in `69sig-vom95`) instead of claiming only `executed` qualifies, while preserving that an `executed:` dependency edge still requires `executed`.
     - Added: unified `aw.question/v2` structured open-question schema (`agent_workflows/question_schema.py`) shared across artifact open questions and autonomous runner worker/inbox prompts (retaining read compatibility for existing `aw.question/v1` run directories), append-only `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events in `.aw/records/meta/<artifact-id>.jsonl` with terminal artifact immutability refusal in both the writer and `check.meta-log-append` (spec `95cah-bic45`).
    ```
    Dash check: `CHANGELOG.md: em=0 en=0`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the pass summary of `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` (0 failures, 0 unlisted slow tests) and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""` (0 failures), proving the new behavioral tests in `tests/test_orchestrator_retirement.py` pass for both layouts, repository `AGENTS.md` sync (including live section-hash verification in `test_agents_section_records.py`), and fresh `aw install` output while keeping the managed block target-neutral.
  - Observed evidence:
    `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py`:
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    87 passed in 7.26s
    ```
    `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""`:
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 4.73s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/engine.py` (0 issues), `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`all specs conform`), bare `python3 -m pytest` (pass summary), `aw check all --agent` (`"error": 0` and zero findings on `58yey-rez38`, `95mon-hep29`, `agent_workflows/engine.py`, or `AGENTS.md`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 58yey-rez38` commit hash.
  - Observed evidence:
    `python3 -m mypy agent_workflows/engine.py`:
    ```text
    Success: no issues found in 1 source file
    ```
    `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`:
    ```text
    aw specs check: all specs conform. 1 specs checked.
    ```
    Bare `python3 -m pytest` (all 3919 tests passed, 0 failures, 0 unlisted slow tests; core tier wall-time budget 77.78s > 30.00s at 1-min host load 5.37 on 12 CPUs) and `aw suite` (exit 0, bounded 6 workers):
    ```text
    # bare python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3919 passed, 1 skipped, 11 warnings in 77.78s (0:01:17)

    # aw suite (exit 0)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3919 passed, 1 skipped, 11 warnings in 59.45s
    ```
    `aw check all --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":1,"info":47}}
    ```
    Zero findings on `58yey-rez38`, `95mon-hep29`, `agent_workflows/engine.py`, or `AGENTS.md` (pre-existing 1 warning and 47 info findings are on unrelated files).
    `aw sanitize --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11485,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    `aw commit 58yey-rez38`:
    ```text
    aw commit: committed 7 path(s): bdc76fa25103efa1c305ca18e47284b58501289a
    ```
    `git status --short`: clean (empty output after committing the 7 work files).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Note for unattended runner execution: this plan declares approved specification `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (and `.aw/records/meta/95mon-hep29.jsonl`) in `scope_paths` for the `R-2` amendment and metadata note, so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/58yey-rez38.jsonl`): only the declared work files (`.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, `.aw/records/meta/95mon-hep29.jsonl`, `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_orchestrator_retirement.py`, `CHANGELOG.md`) plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 58yey-rez38 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 58yey-rez38 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`). After `58yey-rez38` reaches `executed/`, transition `95mon-hep29` via `aw specs set implementing 95mon-hep29` and `aw specs set implemented 95mon-hep29 --evidence <executed-58yey-rez38-path>`.

---
id: 58yey-rez38
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/58yey-rez38.jsonl; use `aw show 58yey-rez38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend spec 95mon-hep29 R-2 and AGENTS.md for terminal-child orchestrator retirement

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align specification `95mon-hep29` (`R-2` and its Section 3 decision flowchart), the managed `AGENTS.md` pointer generator (`agent_workflows/engine.py::agents_pointer_prose`), and this repository's derived `AGENTS.md` managed block with the terminal-child orchestrator retirement behavior shipped by backlog item `69sig-vom95` (commit `65e51ec0`, 2026-09-24). This closes open backlog item `24jay-sis70`, stops agents relying on `AGENTS.md` from giving false advice about which Sets retire, and removes the remaining spec-vs-code drift blocking `95mon-hep29` from moving to `implemented` once this Implementation Plan Document (IPD) is finalized.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend specification `95mon-hep29` `R-2` and record the amendment note

- [ ] E-01 Amend `- R-2` and the matching Section 3 Mermaid flowchart in `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, and log the amendment in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`.
  1. In `## 3. Requirements` of `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, amend `- R-2` citing backlog `69sig-vom95` (commit `65e51ec0`, 2026-09-24). State that orchestrator retirement is gated on every child having reached a terminal on-disk IPD status from the allowlist `ipd_schema.TERMINAL` (`executed`, `superseded`, or `not-executed`), evaluated by `runner_shared.set_retirement_terminal_statuses()`.
  2. State in `- R-2` that no non-terminal on-disk IPD status (`draft`, `to-review`, `reviewed`, `approved`, `blocked`, `deferred`) and no non-success run status (`substantially-complete`, `fail-gate` [legacy `blocked`, `failed-safely`], `fail-depend` [legacy `dependency-blocked`], `fail-merge` [legacy `merge-needs-human`, `merge-refused`], `fail-verify` [legacy `partial`]) qualifies.
  3. State in `- R-2` the two invariants preserved by `65e51ec0`: (a) an `executed:` dependency edge keeps a separate success-only bar (`runner_shared.EXECUTION_SUCCESS_STATES` and `runner_shared.SET_RETIREMENT_DONE_STATUS == "executed"`) and continues to refuse `superseded` and `not-executed` prerequisites; and (b) per `R-4`, the rollup detail and history name each child's actual disposition (`executed` versus deliberately retired `superseded` or `not-executed`) rather than asserting every child executed.
  4. In the Section 3 Mermaid `flowchart TD` of `95mon-hep29`, update decision node `B` from `All children executed on disk? (R-1, R-2)` to `All children terminal on disk (executed, superseded, or not-executed)? (R-1, R-2)`, and clarify the `R-8` edge label from `No: non-success terminal child` to `No: child in non-success terminal run state` so on-disk IPD terminal status and run-queue terminal status stay distinct and the diagram matches the normative `R-2` text per technical writing standard requirement 12(d).
  5. Leave `status: approved` in the front-matter mirror and historical Section 2 (`## 2. Measured current state`, snapshot at HEAD `844d195c`, 2026-09-06) unchanged.
  6. Append a dated amendment note to `.aw/records/meta/95mon-hep29.jsonl` by running: `aw specs note .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md --message "AMENDED (plan 58yey-rez38, backlog 24jay-sis70): R-2 and Section 3 diagram updated for terminal-child orchestrator retirement (executed, superseded, not-executed) shipped by backlog 69sig-vom95 (commit 65e51ec0, 2026-09-24); R-4 honest disposition reporting and executed: dependency-edge separation preserved."`.
  - Depends on: none
  - Expected outcome: Specification `95mon-hep29` `R-2` and its Section 3 diagram match `runner_shared.evaluate_set_retirement` (commit `65e51ec0`), cite backlog `69sig-vom95`, preserve `status: approved`, pass `aw specs check`, and carry the dated amendment note in `.aw/records/meta/95mon-hep29.jsonl`.
  - Execution state: pending

### Task group 2: Update `engine.py` managed-block prose, regenerate `AGENTS.md`, and update `CHANGELOG.md`

- [ ] E-02 Update both orchestrator-retirement statements in `agent_workflows/engine.py::agents_pointer_prose` to match terminal-child retirement while remaining target-neutral and free of em or en dashes.
  1. In the `"WHAT THE RUNNER DOES FOR YOU"` paragraph of `agent_workflows/engine.py::agents_pointer_prose`, replace `"and once every child of its Set is \`executed\` ON DISK the runner retires it to \`executed\` in that same run"` with `"and once every child of its Set has reached a TERMINAL status ON DISK (\`executed\`, \`superseded\`, or \`not-executed\`) the runner retires it to \`executed\` in that same run"`.
  2. In the `"WHAT RETIREMENT DELIBERATELY REFUSES"` paragraph of `agent_workflows/engine.py::agents_pointer_prose`, replace `"Retirement is gated on EVERY child being \`executed\` and on nothing else qualifying, so the runner REFUSES to retire an orchestrator whose child table declares an unauthored row, whose Set has no children, whose children this run cannot finish, or whose own transition refuses; and it names WHICH of those it hit."` with `"Retirement is gated on EVERY child having reached a TERMINAL status (\`executed\`, \`superseded\`, or \`not-executed\`) and on no non-terminal status qualifying (a deliberately retired \`superseded\` or \`not-executed\` child ends its participation in the Set and is named by its actual disposition, while an \`executed:\` dependency edge still requires \`executed\`), so the runner REFUSES to retire an orchestrator whose child table declares an unauthored row, whose Set has no children, whose children are not all terminal (or fail to finish in this run), or whose own transition refuses; and it names WHICH of those it hit."`.
  3. Keep the updated prose target-neutral (include none of the repository-only tokens pinned by `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` and no dangling file paths) and write zero em or en dashes.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose(target_layout="aw")` and `engine.agents_pointer_prose(target_layout="legacy")` both state terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`), preserve the distinction from `executed:` dependency edges, omit the false `"EVERY child being \`executed\` and on nothing else qualifying"` claim, and remain target-neutral with zero em or en dashes.
  - Execution state: pending

- [ ] E-03 Regenerate this repository's `AGENTS.md` managed block from `engine.agents_managed_block(target_layout="aw")` and record the user-perceptible fix in `CHANGELOG.md`.
  1. Replace only the region from `<!-- aw:block -->` through `<!-- /aw:block -->` in `AGENTS.md` with `engine.agents_managed_block(target_layout="aw").rstrip("\n")` via a short `python3 -c` script, leaving every byte outside the markers unchanged. Do not run `aw install .` (which writes files outside this plan's scope, such as `GEMINI.md` and `.aw/system/managed-sections.json`).
  2. Add one `- Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` (plain language, zero em or en dashes) stating that the managed `AGENTS.md` pointer (`agent_workflows/engine.py::agents_pointer_prose`) and specification `95mon-hep29` `R-2` now document terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`, shipped in `69sig-vom95`) instead of claiming only `executed` qualifies.
  - Depends on: E-02
  - Expected outcome: `AGENTS.md` contains `engine.agents_managed_block(target_layout="aw").strip()` with only the two retirement paragraphs changed inside `<!-- aw:block -->...<!-- /aw:block -->`, every byte outside the block is untouched, and `CHANGELOG.md` documents the fix under `## 2.0.0 (pending)`.
  - Execution state: pending

### Task group 3: Behavioral tests and validation

- [ ] E-04 Add behavioral tests in `tests/test_orchestrator_retirement.py` verifying that `engine.agents_pointer_prose`, this repository's `AGENTS.md`, and fresh `aw install` output match terminal-child orchestrator retirement (`95mon-hep29` `R-2` and `R-11`).
  1. Add a behavioral test class (for example `RetirementDocumentationMatchesCodeTests`, testing observable outputs only and never inspecting source text or Abstract Syntax Trees (ASTs)) in `tests/test_orchestrator_retirement.py` that asserts:
     - for both `target_layout="aw"` and `target_layout="legacy"`, `engine.agents_pointer_prose(target_layout=layout)` states that every child reaching a terminal status (`executed`, `superseded`, or `not-executed`) qualifies for orchestrator retirement, states that an `executed:` dependency edge still requires `executed`, does not contain `"EVERY child being \`executed\` and on nothing else qualifying"`, and contains no em or en dashes in the retirement paragraphs;
     - this repository's `AGENTS.md` contains `engine.agents_managed_block(target_layout="aw").strip()`;
     - a fresh `aw install` into a temporary git repository (via `tests.support.init_repo` and `tests.support.run_installer`) writes an `AGENTS.md` managed block containing the terminal-child retirement guidance and not the false `"EVERY child being \`executed\` and on nothing else qualifying"` claim.
  - Depends on: E-03
  - Expected outcome: Behavioral tests pass for both layouts, for this repository's synchronized `AGENTS.md`, and for a fresh `aw install` target without triggering the 2-second slow-test allowlist check.
  - Execution state: pending

- [ ] E-05 Run static type checking, targeted pytest suites, `aw specs check`, the bare core pytest suite, repository checks, and leak scanning, then commit path-scoped via `aw commit 58yey-rez38 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/engine.py`.
  2. Run targeted tests: `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""`.
  3. Run `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  4. Commit all six modified files through `aw commit 58yey-rez38 -- .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md .aw/records/meta/95mon-hep29.jsonl agent_workflows/engine.py AGENTS.md tests/test_orchestrator_retirement.py CHANGELOG.md`.
  - Depends on: E-04
  - Expected outcome: Static type checks, targeted tests (including target-neutral install checks), `aw specs check`, bare core pytest suite, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::evaluate_set_retirement` already accepts any terminal on-disk IPD status from `runner_shared.set_retirement_terminal_statuses()` (derived from `ipd_schema.TERMINAL`: `executed`, `superseded`, `not-executed`, shipped by backlog `69sig-vom95`, commit `65e51ec0`, 2026-09-24). It keeps `runner_shared.SET_RETIREMENT_DONE_STATUS = "executed"` and `runner_shared.EXECUTION_SUCCESS_STATES` separate for `executed:` dependency edges, and its eligible detail names each child's actual disposition (`executed` versus `deliberately retired and will never run (<id6>: <status>)`).
- `tests/test_orchestrator_retirement.py::TypedRefusalReasons.test_a_deliberately_retired_child_does_not_wedge_its_set` already pins both directions of `evaluate_set_retirement` (`superseded` and `not-executed` retire with honest disposition detail; non-terminal `approved` still refuses).
- `agent_workflows/engine.py::agents_pointer_prose` generates the `aw:pointer` section rendered by `engine.agents_managed_block(target_layout="aw")`. This repository's `AGENTS.md` currently matches `engine.agents_managed_block(target_layout="aw").strip()` exactly, and updates to `AGENTS.md` replace only the `<!-- aw:block -->...<!-- /aw:block -->` slice so `GEMINI.md` and `.aw/system/managed-sections.json` stay untouched.
- `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_managed_block_contains_no_aw_only_tokens` pins that the installed `AGENTS.md` managed block contains no repository-only tokens (`python3 -m pytest`, `pyproject.toml`, `RELEASING.md`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES`, `oc_runipd.py`, `runner_shared.py`, `ipd-spec`) and zero dangling doc references.
- `tests/test_authoring_coverage_guidance.py::FreshInstallManagedBlockTests.test_fresh_install_writes_agents_md_with_precondition` uses `tests.support.init_repo` and `tests.support.run_installer` to test installed `AGENTS.md` output in ~0.6s (well below the 2-second slow-test threshold).
- `AGENTS.md` execution contract prohibits em or en dashes in user-facing prose (`AGENTS.md`, `CHANGELOG.md`, and the managed pointer text in `engine.py::agents_pointer_prose`).
- Prior amendments to specification `95mon-hep29` recorded dated notes in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note` while leaving `status: approved` intact. Because `agent_workflows/ipd_lifecycle.py` auto-exempts only the executing plan's own metadata log, `.aw/records/meta/95mon-hep29.jsonl` is declared explicitly in `- Scope-Paths:`.
- Editing an approved specification declared in `- Scope-Paths:` triggers the runner's spec-edit acknowledgement gate (`--ack-spec-edits <justification>`, specification `76hik-sih74` Section 2.5c).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`## 3. Requirements`, `- R-2` and Section 3 Mermaid flowchart) | `- R-2` still states `"RETIREMENT IS GATED ON EVERY CHILD BEING \`executed\`. No other state qualifies."` and the Section 3 flowchart node `B` still asks `"All children executed on disk? (R-1, R-2)"`, contradicting `runner_shared.evaluate_set_retirement` since backlog `69sig-vom95` (commit `65e51ec0`, 2026-09-24). |
| F-02 | `agent_workflows/engine.py::agents_pointer_prose` (`"WHAT THE RUNNER DOES FOR YOU"` and `"WHAT RETIREMENT DELIBERATELY REFUSES"` paragraphs) and derived `AGENTS.md` | Both paragraphs still state that retirement occurs `"once every child of its Set is \`executed\` ON DISK"` and `"Retirement is gated on EVERY child being \`executed\` and on nothing else qualifying"`, misinforming agents in this repository and in every installed target repository about which Sets retire. |
| F-03 | `tests/test_orchestrator_retirement.py` | The suite pins `evaluate_set_retirement` for `superseded` and `not-executed` children, but no behavioral test checks that `engine.agents_pointer_prose`, this repository's `AGENTS.md`, and fresh `aw install` output match the shipped terminal-child retirement rule (`95mon-hep29` `R-11`). |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend `- R-2` and the Section 3 Mermaid flowchart in `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` citing backlog `69sig-vom95` (commit `65e51ec0`), and append a dated amendment note to `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`.
2. `E-02`: Update both orchestrator-retirement paragraphs in `agent_workflows/engine.py::agents_pointer_prose` to describe terminal-child retirement (`executed`, `superseded`, or `not-executed`), preserve the `executed:` dependency-edge distinction, keep the prose target-neutral, and use zero em or en dashes.
3. `E-03`: Regenerate the `<!-- aw:block -->...<!-- /aw:block -->` region of `AGENTS.md` from `engine.agents_managed_block(target_layout="aw")` and add a `- Fixed:` bullet to `CHANGELOG.md` under `## 2.0.0 (pending)`.
4. `E-04`: Add behavioral tests in `tests/test_orchestrator_retirement.py` verifying `engine.agents_pointer_prose` (both layouts), `AGENTS.md` generator synchronization, and fresh `aw install` output.
5. `E-05`: Run `mypy`, targeted pytest suites (including target-neutral install tests), `aw specs check`, bare core `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    START["evaluate_set_retirement(repo, setid) reads Set on disk"] --> TABLE{"Child table fully authored? (R-3)"}
    TABLE -->|No| REF_ROW["Refuse: RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS"]
    TABLE -->|Yes| TERM{"All children in ipd_schema.TERMINAL on disk (executed, superseded, not-executed)? (R-1, R-2)"}
    TERM -->|"No: child in non-success terminal run state"| TERM_RUN["Terminate Set in runner (R-8)"]
    TERM -->|"No: non-terminal IPD child remains"| DEFER["Refuse: RETIRE_REFUSED_UNFINISHED_CHILDREN / defer (R-7)"]
    TERM -->|Yes| COV{"Orchestrator carries uncovered work? (R-12)"}
    COV -->|Yes| REF_COV["Refuse unattended or prompt (R-12)"]
    COV -->|No| RETIRE["Retire orchestrator as runner rollup; record each child's actual disposition (R-4, R-5)"]
```

## Deferred / out of scope (with reason)

- Transitioning specification `95mon-hep29` from `approved` to `implementing` and then `implemented`: intentionally performed after this plan is finalized to `.aw/records/plans/executed/`. `agent_workflows/specs.py::_evidence_resolvable` requires `aw specs set implemented 95mon-hep29 --evidence <path>` to cite an existing file under `.aw/records/plans/executed/`, whereas this plan stays in `.aw/records/plans/pending/` until `aw ipd finalize` completes. Once `58yey-rez38` reaches `executed/`, `95mon-hep29` can move `approved -> implementing -> implemented` citing the finalized `58yey-rez38` IPD alongside `37sah-piw87`.
  - Carrier-Declined: Post-finalization spec closure is a standard two-step `aw specs set` transition (`approved -> implementing -> implemented`) citing the executed IPD after `aw ipd finalize`, not a separate code or design deliverable.
- Modifying `agent_workflows/runner_shared.py::evaluate_set_retirement` or `set_retirement_terminal_statuses`: already implements terminal-child orchestrator retirement (`ipd_schema.TERMINAL`), honest per-child disposition reporting, and `executed:` dependency-edge separation since commit `65e51ec0` (backlog `69sig-vom95`).
  - Carrier-Declined: Shipped behavior in `agent_workflows/runner_shared.py` already satisfies the amended `95mon-hep29` `R-2` and is covered by `tests/test_orchestrator_retirement.py`.

## Scope check

- Over-scope: none. Only specification `95mon-hep29`, its metadata log (`.aw/records/meta/95mon-hep29.jsonl`), `agent_workflows/engine.py`, `AGENTS.md`, `tests/test_orchestrator_retirement.py`, and `CHANGELOG.md` are modified. No runner logic in `agent_workflows/runner_shared.py` or `agent_workflows/ipd_lifecycle.py` is altered.
- Under-scope: none for backlog item `24jay-sis70`. Every stale claim in specification `95mon-hep29` (`R-2` and its Section 3 diagram), `agent_workflows/engine.py::agents_pointer_prose`, and `AGENTS.md` is updated, the user-perceptible fix is recorded in `CHANGELOG.md`, and behavioral tests pin both layouts, repo synchronization, and fresh target installs.

## Required tests / validation

- `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`V-01`, `V-05`).
- `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""` (`V-02`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/engine.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- **Approved spec edit (declared in `- Scope-Paths:`)**: `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`R-2` and the matching Section 3 Mermaid flowchart) plus its amendment note in `.aw/records/meta/95mon-hep29.jsonl` via `aw specs note`. Status stays `approved` during execution so the post-finalization `approved -> implementing -> implemented` transition can cite this finalized IPD in `.aw/records/plans/executed/`.
- **Documentation sync**: `agent_workflows/engine.py::agents_pointer_prose` (generator source), `AGENTS.md` (derived `<!-- aw:block -->...<!-- /aw:block -->` region only), and `CHANGELOG.md` (one `- Fixed:` bullet under `## 2.0.0 (pending)`), all with zero em or en dashes.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` showing amended `- R-2` (citing `69sig-vom95` / `65e51ec0`, `ipd_schema.TERMINAL` (`executed`, `superseded`, `not-executed`), non-terminal/non-success exclusions, `executed:` dependency-edge separation, and `R-4` disposition honesty), updated Section 3 Mermaid flowchart node `B` and `R-8` edge label, and unchanged `status: approved` and Section 2; plus pasted output of `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`all specs conform`) and `aw show 95mon-hep29 --history` showing the new amendment note.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/engine.py` confirming both retirement paragraphs in `engine.agents_pointer_prose` reflect terminal-child retirement (`executed`, `superseded`, or `not-executed`) and `executed:` dependency-edge separation with zero em or en dashes, plus pasted output of `python3 -c "from agent_workflows import engine; [print(l, 'ok') for l in ('aw', 'legacy') if 'EVERY child being \`executed\` and on nothing else qualifying' not in engine.agents_pointer_prose(l) and 'superseded' in engine.agents_pointer_prose(l) and 'not-executed' in engine.agents_pointer_prose(l)]"` printing `aw ok` and `legacy ok`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff AGENTS.md` confirming only the two retirement paragraphs inside `<!-- aw:block -->...<!-- /aw:block -->` changed (with zero em or en dashes and zero edits outside the markers), pasted output of `python3 -c "from pathlib import Path; from agent_workflows import engine; print(engine.agents_managed_block(target_layout='aw').strip() in Path('AGENTS.md').read_text(encoding='utf-8'))"` printing `True`, and pasted `git diff CHANGELOG.md` showing the new `- Fixed:` bullet under `## 2.0.0 (pending)` with zero em or en dashes.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the pass summary of `python3 -m pytest tests/test_orchestrator_retirement.py tests/test_authoring_coverage_guidance.py tests/test_engine_restored_behavior.py tests/test_agents_section_records.py` (0 failures, 0 unlisted slow tests) and `python3 -m pytest tests/test_agents_block_target_neutral.py -m ""` (0 failures), proving the new behavioral tests in `tests/test_orchestrator_retirement.py` pass for both layouts, repository `AGENTS.md` sync, and fresh `aw install` output while keeping the managed block target-neutral.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/engine.py` (0 issues), `aw specs check .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (`all specs conform`), bare `python3 -m pytest` (pass summary), `aw check all --agent` (`"error": 0` and zero findings on `58yey-rez38`, `95mon-hep29`, `agent_workflows/engine.py`, or `AGENTS.md`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 58yey-rez38` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Note for unattended runner execution: this plan declares approved specification `.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md` (and `.aw/records/meta/95mon-hep29.jsonl`) in `- Scope-Paths:` for the `R-2` amendment and metadata note, so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/58yey-rez38.jsonl`): only the declared work files (`.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md`, `.aw/records/meta/95mon-hep29.jsonl`, `agent_workflows/engine.py`, `AGENTS.md`, `tests/test_orchestrator_retirement.py`, `CHANGELOG.md`) plus this plan file; justify any required edit outside `- Scope-Paths:` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 58yey-rez38 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 58yey-rez38 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`). After `58yey-rez38` reaches `executed/`, transition `95mon-hep29` via `aw specs set implementing 95mon-hep29` and `aw specs set implemented 95mon-hep29 --evidence <executed-58yey-rez38-path>`.

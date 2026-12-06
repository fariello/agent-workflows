---
id: 54vap-ran14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/54vap-ran14.jsonl; use `aw show 54vap-ran14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate six dogfooding bug fixes across install, checkup, check, doctor, and runner selectors

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Six user-facing CLI and companion-mode bugs discovered while dogfooding the `polyopen` repository (backlog items `62tud-wof55`, `84keg-bir99`, `34sij-tet24`, `42fod-maf68`, `85baj-jac23`, `88xoh-dug39`) need coordinated fixes and regression locks across install, checkup, check engine, doctor, and runner selector handling.

## Scope

Coordinate child plans `71poz-kov41` (Order 01), `83wec-zaf58` (Order 02), `90kur-tir39` (Order 03), `20hes-yep53` (Order 04), `98xev-jot55` (Order 05), and `90rar-toj28` (Order 06), retiring this orchestrator once all six children reach `executed`.

## Goal

Coordinate six bounded child plans addressing user-facing bugs found while dogfooding `agent-workflows` against a companion-mode target repository (`polyopen`), with each child implementing one graduated, release-blocking backlog item cleanly. Four children (`83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, `90rar-toj28`) deliver code fixes and tests, and two children (`71poz-kov41`, `98xev-jot55`) lock in fixes that already landed on HEAD (`57yuy-yub77`; `40bic-mav34`, `33wof-bop69`, `72jan-waw55`) with regression tests and conditional production edits only if a test fails.

```mermaid
flowchart TD
    O["54vap-ran14 (Order 00) Orchestrator"] --> C1["71poz-kov41 (Order 01): --no-interactive TTY/PTY regression lock"]
    C1 --> C2["83wec-zaf58 (Order 02): Companion Delta preview"]
    O --> C3["90kur-tir39 (Order 03): checkup missing tests.yml"]
    O --> C4["20hes-yep53 (Order 04): companion Scope-Paths stale check"]
    O --> C5["98xev-jot55 (Order 05): doctor companion paths and no-bare-index lock"]
    O --> C6["90rar-toj28 (Order 06): runner multi-selector status-token refusal"]
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child plan completion tracking

- [ ] E-01 CONFIRM 71poz-kov41 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `71poz-kov41` (Order 01, backlog `62tud-wof55`) is in `.aw/records/plans/executed/` with `core`-marked TTY and real-PTY regression tests (`tests/test_install_no_interactive_tty.py`) locking in the `57yuy-yub77` fix so `aw install --no-interactive` never prompts on a terminal, a conditional production edit only if a test fails, and one `CHANGELOG.md` bullet.
  - Execution state: pending

- [ ] E-02 CONFIRM 83wec-zaf58 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `83wec-zaf58` (Order 02, backlog `84keg-bir99`) is in `.aw/records/plans/executed/` with `agent_workflows/install_wizard.py::render_pre_write_plan` printing the resolved companion `records/` directory (`resolved_roots.get("records")` with `f"{comp_path.rstrip('/')}/records/"` fallback) without `/.aw/records` or `"and config"`, `core`-marked tests (`tests/test_install_wizard_companion_preview.py`), and one `CHANGELOG.md` bullet.
  - Execution state: pending

- [ ] E-03 CONFIRM 90kur-tir39 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `90kur-tir39` (Order 03, backlog `34sij-tet24`) is in `.aw/records/plans/executed/` with the bare-filename local CI workflow pre-check in `agent_workflows/checkup.py::read_ci_status`, updated `tests/test_checkup.py` fixtures, `/setup-repo` guidance in `.aw/system/workflows/setup-repo/setup-repo.md`, tests (`tests/test_checkup_missing_workflow.py`), and `README.md` / `CHANGELOG.md` updates.
  - Execution state: pending

- [ ] E-04 CONFIRM 20hes-yep53 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `20hes-yep53` (Order 04, backlog `42fod-maf68`) is in `.aw/records/plans/executed/` with companion-aware `agent_workflows/check_engine.py::stale_record_scope_paths` and a new helper `agent_workflows/check_engine.py::_logical_scope_rel` resolving `.aw/records/` entries and declared move pairs against `agent_workflows/project_context.py::project_records_dir`, emitting portable `.aw/records/` paths only, plus tests (`tests/test_scope_path_stale_companion.py`) and one `CHANGELOG.md` bullet.
  - Execution state: pending

- [ ] E-05 CONFIRM 98xev-jot55 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `98xev-jot55` (Order 05, backlog `85baj-jac23`) is in `.aw/records/plans/executed/` with function-level and end-to-end regression tests (`tests/test_doctor_companion_paths.py`) locking in that `aw doctor` preserves logical `.aw/records/<type>/...` companion directories (never `- .` or absolute companion paths) and never emits bare `aw index`, with a conditional edit to `agent_workflows/doctor.py` only if a test fails.
  - Execution state: pending

- [ ] E-06 CONFIRM 90rar-toj28 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `90rar-toj28` (Order 06, backlog `88xoh-dug39`) is in `.aw/records/plans/executed/` with a multi-selector status-token guard at the top of `agent_workflows/runner_shared.py::expand_selectors` (exempting exact Set IDs) refusing combined status selectors with `DriverError` and host-specific `aw <host> review` / `--action review` (or `aw <host> run`) commands, `core`-marked function and CLI tests (`tests/test_runner_reviews_selector_hint.py`), and one `CHANGELOG.md` bullet.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `71poz-kov41` | `20261121-dogfood-bugs-01-71poz-kov41-honor-no-interactive-in-aw-install-policy-update-checkpoint.ipd.md` | Add `core`-marked simulated-TTY and real-PTY regression tests (`tests/test_install_no_interactive_tty.py`) locking in the `57yuy-yub77` fix so `aw install --no-interactive` never prompts on a terminal, conditionally editing `agent_workflows/install_wizard.py` or `agent_workflows/cli.py` only if a test fails, plus one `CHANGELOG.md` bullet (backlog `62tud-wof55`). | none |
| 02 | `83wec-zaf58` | `20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md` | Update `agent_workflows/install_wizard.py::render_pre_write_plan` to print the resolved companion `records/` directory (`resolved_roots.get("records")` with `<companion>/records/` fallback) and drop `"and config"`, plus `core`-marked tests and one `CHANGELOG.md` bullet (backlog `84keg-bir99`). | Order 01 |
| 03 | `90kur-tir39` | `20261121-dogfood-bugs-03-90kur-tir39-handle-missing-local-ci-workflow-in-aw-checkup-instead-of-ra.ipd.md` | Detect absent local `.github/workflows/<wf>` bare filenames in `agent_workflows/checkup.py::read_ci_status` before invoking `gh`, update `tests/test_checkup.py` fixtures, add `/setup-repo` step 5 guidance, add behavioral tests, and update `README.md` and `CHANGELOG.md` (backlog `34sij-tet24`). | none |
| 04 | `20hes-yep53` | `20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md` | Resolve `.aw/records/` `Scope-Paths` entries and declared move pairs against `agent_workflows/project_context.py::project_records_dir` in `agent_workflows/check_engine.py::stale_record_scope_paths` via a new helper `agent_workflows/check_engine.py::_logical_scope_rel`, never emit absolute paths, add tests, and add one `CHANGELOG.md` bullet (backlog `42fod-maf68`). | none |
| 05 | `98xev-jot55` | `20261121-dogfood-bugs-05-98xev-jot55-fix-aw-doctor-stale-index-remediation-command-and-companion.ipd.md` | Add function-level and end-to-end regression tests (`tests/test_doctor_companion_paths.py`) proving `aw doctor` on a companion install preserves logical `.aw/records/<type>/...` directories and never emits bare `aw index`, conditionally editing `agent_workflows/doctor.py` only if a test fails (backlog `85baj-jac23`). | none |
| 06 | `90rar-toj28` | `20261121-dogfood-bugs-06-90rar-toj28-emit-actionable-action-review-hint-when-reviews-is-combined.ipd.md` | Add a guard at the top of `agent_workflows/runner_shared.py::expand_selectors` refusing status selectors (`reviews`, `review`, `to-review`, `all`) combined with another selector (exempting exact Set IDs) and naming the host's `aw <host> review` / `--action review` (or `aw <host> run`) command, plus `core`-marked tests and one `CHANGELOG.md` bullet (backlog `88xoh-dug39`). | none |

## Completion criteria (the whole Set is done only when)

- `aw install --no-interactive` (with and without `--dry-run`) never prompts on a simulated TTY or real PTY, locked in by `core`-marked regression tests and a `CHANGELOG.md` entry. Owner: `71poz-kov41`
- `aw install --dry-run` Companion Delta prints the resolved companion `<companion>/records/` directory matching the `records` row, without the obsolete `/.aw/records` decoy or `"and config"`. Owner: `83wec-zaf58`
- `aw checkup` reports an actionable missing-workflow reason instead of a raw GitHub API HTTP 404 when a bare-filename `.github/workflows/<wf>` file is absent, `/setup-repo` checks for it, and `README.md` / `CHANGELOG.md` document it. Owner: `90kur-tir39`
- `check.scope-path-target-stale` resolves `.aw/records/` paths and declared move pairs against companion records storage and never recommends absolute filesystem paths. Owner: `20hes-yep53`
- `aw doctor` on a companion install preserves logical `.aw/records/<type>/...` directories (never `- .` or absolute companion paths) and never emits a bare `aw index` command, locked in by regression tests. Owner: `98xev-jot55`
- `aw agy run` and `aw oc run` refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector (unless it is an exact Set ID) with exit 2 and print the host's `aw <host> review <others>` / `--action review` (or `aw <host> run`) command. Owner: `90rar-toj28`

## Cross-IPD validation

- Order 01 (`71poz-kov41`) conditionally scopes `agent_workflows/install_wizard.py` and creates `tests/test_install_no_interactive_tty.py`; Order 02 (`83wec-zaf58`) edits `agent_workflows/install_wizard.py` and depends on `executed:71poz-kov41`, validating the combined preview and install test modules (`tests/test_install_wizard_companion_preview.py`, `tests/test_install_consent_truth.py`, `tests/test_records_untracked_backend.py`, `tests/test_companion_containment_and_storage.py`, and `tests/test_install_no_interactive_tty.py`), bare `python3 -m pytest`, `make typecheck`, and `aw sanitize --agent`. Performed by `83wec-zaf58` (`V-02`).
- Orders 03 (`90kur-tir39`), 04 (`20hes-yep53`), 05 (`98xev-jot55`), and 06 (`90rar-toj28`) touch disjoint production and test modules (`agent_workflows/checkup.py`, `agent_workflows/check_engine.py`, `agent_workflows/doctor.py` conditionally, and `agent_workflows/runner_shared.py`). Each validates its targeted pytest suites and `aw sanitize --agent`, with `make typecheck` run unconditionally by `90kur-tir39` (`V-03`), `20hes-yep53` (`V-03`), and `90rar-toj28` (`V-04`), and conditionally by `98xev-jot55` (`V-03`) if `agent_workflows/doctor.py` changes. Performed by `90kur-tir39` (`V-03`), `20hes-yep53` (`V-03`), `98xev-jot55` (`V-03`), and `90rar-toj28` (`V-02`, `V-03`, `V-04`).

## Deferred / out of scope (with reason)

- `.aw/config/project.json` untracked target status and preview parity in `public-target-private-companion` mode was tracked by backlog `78jay-rew16` (fixed on `main` in commit `2c0a0fe21`; plan `57kiy-mew14` retired `not-executed`).
  - Carrier: 78jay-rew16
  - Carrier-Evidence: .aw/records/backlog/done/20261117-awinstprojstg-01-78jay-rew16-install-project-json-preview-and-staging.backlog.md

## Scope check

- Over-scope: none. Each child addresses one bounded bug with disjoint production and test modules (except `agent_workflows/install_wizard.py`, shared by `71poz-kov41` conditionally and `83wec-zaf58`, with `83wec-zaf58` serialized after `71poz-kov41`). Five children (`71poz-kov41`, `83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, `90rar-toj28`) each append one `- Fixed:` bullet to `CHANGELOG.md`, which per-lane worktree isolation and the runner merge gate serialize safely.
- Under-scope: none. All six backlog items (`62tud-wof55`, `84keg-bir99`, `34sij-tet24`, `42fod-maf68`, `85baj-jac23`, `88xoh-dug39`) are mapped 1:1 to child plans `71poz-kov41`, `83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, `98xev-jot55`, and `90rar-toj28`.

## Required tests / validation

This orchestrator runs no tests directly. Each child plan (`71poz-kov41`, `83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, `98xev-jot55`, `90rar-toj28`) runs its targeted pytest suites and `aw sanitize --agent` before finalizing; `83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, and `90rar-toj28` run `make typecheck` unconditionally, while `71poz-kov41` and `98xev-jot55` run `make typecheck` if a production file changes. The runner merge gate runs the core pytest suite on every child integration.

## Open questions

None.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `71poz-kov41` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: `83wec-zaf58` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: `90kur-tir39` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: `20hes-yep53` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: `98xev-jot55` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: `90rar-toj28` is present in `.aw/records/plans/executed/` with all `E-*`/`V-*` complete and passed.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Approval and open questions: this orchestrator must reach `approved` (inspected via `aw show 54vap-ran14`) with all blocking open questions resolved before execution or retirement.
- Scope fence: `scope_paths` (inspected via `aw show 54vap-ran14`) declares only this orchestrator plan file. Any out-of-scope edit must be justified with `--scope-reason` and any unmodified declared path acknowledged with `--scope-ack` at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite state), not for a scope-boundary question.
- Honesty and evidence: paste actual command or check output into every `V-*` Observed evidence block when retiring standalone; never claim a child reached `executed` without verifying it on disk.
- Commits and push: commit path-scoped through `aw commit 54vap-ran14 -- <paths>` (or let the runner write the retirement commit); never push without an explicit human request.
- Lifecycle transition: this orchestrator is not agent-executed directly. When run by a runner (`aw oc run` / `aw agy run`), the runner retires `54vap-ran14` to `.aw/records/plans/executed/` automatically once all six child plans (`71poz-kov41`, `83wec-zaf58`, `90kur-tir39`, `20hes-yep53`, `98xev-jot55`, `90rar-toj28`) reach `executed` on disk. If finalized standalone outside a runner, run `aw ipd finalize 54vap-ran14` after verifying all `V-01`..`V-06` evidence; never hand-roll `git mv` to `.aw/records/plans/executed/`.

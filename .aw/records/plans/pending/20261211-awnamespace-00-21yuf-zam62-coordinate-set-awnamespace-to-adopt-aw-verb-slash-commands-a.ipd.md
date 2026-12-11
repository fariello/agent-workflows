---
id: 21yuf-zam62
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/21yuf-zam62.jsonl; use `aw show 21yuf-zam62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set awnamespace to adopt /aw-<verb> slash commands and remove /aw

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate three child Implementation Plan Documents (IPDs) in Set `awnamespace` to graduate open backlog item `50gov-zib19` and implement `DECISIONS.md` D178 (gating release `2.0.0`, `60zop-sep21`).
Child `77pim-zab17` switches the shim generator, skill adapters, clean-delta manifest, `AGENTS.md` pointer, and upgrade-pruning logic to `/aw-<verb>` and removes the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`).
Child `99yeq-guw46` switches runner prompt dispatch (`build_review_prompt`, `build_validate_prompt`), review-history classifiers, and CLI/doctor/attention/partition hints to `/aw-<verb>` while atomically synchronizing this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` so `main` never has a broken runner-dispatch window.
Child `33neb-cev11` updates the workflow manifest, workflow bodies/READMEs/templates, and active repository documentation, resynchronizes generated shims and skills with the updated manifest descriptions, and executes whole-Set validation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awnamespace children

- [ ] E-01 CONFIRM 77pim-zab17 REACHED executed
  - Depends on: none
  - Expected outcome: Child `77pim-zab17` switches `agent_workflows/engine.py`, `agent_workflows/host_adapters.py`, `agent_workflows/clean_delta.py`, `agent_workflows/reporting_contract.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, and `.aw/system/workflows/askme/askme.md` to `/aw-<verb>` (removing `aw.md`, `.agents/skills/aw/`, and deprecation/alias notices), adds non-destructive tracked and non-git upgrade pruning, updates all 19 generator/installer/skill/clean-delta/compat test modules, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 99yeq-guw46 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `99yeq-guw46` updates `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, and `agent_workflows/review_rereview.py`, atomically syncs this repository's `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` to `/aw-<verb>`, updates all 15 runtime/classifier/diagnostic test modules, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 33neb-cev11 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `33neb-cev11` updates `.aw/system/workflows/index.md`, all workflow bodies/READMEs/lenses/templates, and all active docs (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`), resyncs `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json`, completes whole-Set validation, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `77pim-zab17` | `20261211-awnamespace-01-77pim-zab17-switch-shim-generator-skill-adapters-clean-delta-and-upgrade.ipd.md` | Switch shim generator, skill adapters, clean-delta, `AGENTS.md` pointer, and upgrade pruning to `/aw-<verb>`; remove `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`) and deprecation notices; update and expand installer/generator tests. | none |
| 02 | `99yeq-guw46` | `20261211-awnamespace-02-99yeq-guw46-update-runner-dispatch-classifiers-cli-hints-and-repo-shims.ipd.md` | Switch runner review/validate prompt dispatch, review-history classifiers, and CLI/doctor/attention/partition hints to `/aw-<verb>`, atomically sync this repository's live shims and skills, and update runtime/classifier tests. | `executed:77pim-zab17` |
| 03 | `33neb-cev11` | `20261211-awnamespace-03-33neb-cev11-update-workflow-bodies-and-docs-resync-repo-shims-and-skills.ipd.md` | Update workflow manifest, workflow bodies/READMEs/templates, and active repository docs to `/aw-<verb>`, resync repo shims and skills with final manifest descriptions, verify `33tar-jot15` reversal note, and run whole-Set validation. | `executed:99yeq-guw46` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 77pim-zab17 (Generator, skill adapters, clean-delta, upgrade pruning, AGENTS.md)"] --> O2["Order 02: 99yeq-guw46 (Runner prompts, classifiers, CLI hints, atomic repo shim/skill sync)"]
    O2 --> O3["Order 03: 33neb-cev11 (Workflow bodies, active docs, shim/skill resync, whole-Set validation)"]
    O3 --> Done{"All 3 children terminal (executed)?"}
    Done -->|Yes| Retire["Runner retires orchestrator 21yuf-zam62 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- The installer and shim/skill generators emit prefixed `/aw-<verb>` shims for all 26 non-catalog workflows with zero deprecation or alias comments, stop emitting `.opencode/commands/aw.md`, `.claude/commands/aw.md`, and `.agents/skills/aw/`, add `/aw-<verb>` triggers to non-catalog skill packages, prune legacy `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/` (including empty directories) on upgrade without harming user-modified files, update `clean_delta` and `AGENTS.md` pointer prose, and pass all generator/installer/upgrade tests (`DECISIONS.md` D178). Owner: `77pim-zab17`.
- Runner prompt dispatch (`build_review_prompt`, `build_validate_prompt`), review-history classifiers (`plan_readiness.py`, `ipd_lint.py` preserving backward compatibility for legacy records), CLI/doctor/attention/partition/specs/review hints, and this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` are switched atomically to `/aw-<verb>` with all runtime/classifier/diagnostic tests passing. Owner: `99yeq-guw46`.
- `.aw/system/workflows/index.md`, all workflow bodies/READMEs/lenses/templates, and all active docs (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `docs/`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) match `/aw-<verb>` with zero em or en dashes in user-facing prose; generated repo shims and skills are resynced with updated manifest descriptions; `33tar-jot15` reversal metadata is verified; and whole-Set validation (`pytest`, `mypy`, `aw check all --agent`, `aw attention --check`, `aw sanitize --agent`, residual `/aw` sweep) passes cleanly. Owner: `33neb-cev11`.

## Cross-IPD validation

- Child `77pim-zab17` establishes `engine.SHIM_COMMAND_PREFIX` / `engine.shim_command_name`, prefixed `generate_shim_members`, router-free `host_adapters.generate_adapter_bundle`, `clean_delta` `aw-*.md` paths, non-destructive upgrade pruning, and synchronized `AGENTS.md` pointer before child `99yeq-guw46` switches runner dispatch and regenerates this repository's live shims and skills. Owner: `77pim-zab17`.
- Child `99yeq-guw46` proves atomic lockstep between `runner_shared.py` (`/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`), additive review classifiers (`plan_readiness.py`, `ipd_lint.py`), CLI/doctor/attention hints, and this repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` before child `33neb-cev11` updates workflow bodies and active docs. Owner: `99yeq-guw46`.
- Child `33neb-cev11` verifies byte-for-byte parity between final `.aw/system/workflows/index.md` descriptions and committed repo shims/skills, runs the residual `/aw <verb>` / `aw.md` / `.agents/skills/aw` sweep across the whole combined tree, verifies `33tar-jot15` reversal provenance, and runs whole-Set validation across all three children. Owner: `33neb-cev11`.

## Deferred / out of scope (with reason)

- Renaming the 64 per-workflow `.agents/skills/<name>/` directories themselves to `aw-<name>`: not part of `DECISIONS.md` D178 (which scoped `.agents/skills/` removal to `.agents/skills/aw/`; non-catalog skill trigger descriptions recognize `/aw-<verb>` without breaking skill package identity or `migration_compact` digest parity).
  - Carrier-Declined: out of scope per `DECISIONS.md` D178.
- Rewriting historical release notes in `CHANGELOG.md`, historical entries in `DECISIONS.md`, historical fixtures in `tests/fixtures/review-pilot/`, or historical records under `.aw/records/`: immutable provenance.
  - Carrier-Declined: historical records must remain unchanged per the technical writing standard (`Preserve the record`).

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `awnamespace` children `77pim-zab17`, `99yeq-guw46`, and `33neb-cev11` and performs no direct code edits.
- Under-scope: none. Every requirement of backlog `50gov-zib19` and `DECISIONS.md` D178 (generator, skill router removal, upgrade pruning, runner dispatch, classifiers, CLI hints, live repo shims/skills, workflow bodies, active docs, `CHANGELOG.md`, `33tar-jot15` verification, and whole-Set validation) is owned by a concrete child plan.

## Required tests / validation

- This orchestrator runs no tests directly. Child `77pim-zab17` runs the generator, skill adapter, clean-delta, `AGENTS.md`, and upgrade-pruning suites; child `99yeq-guw46` runs the runner dispatch, review classifier, CLI/doctor/attention/partition suites and shim-grammar verification; and child `33neb-cev11` runs the whole-Set combined validation (targeted `-m ""` suites, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `python3 -m tools.regen_agents_block --check`, `aw check all --agent`, `aw attention --check`, `aw sanitize --agent`, residual `/aw` sweep, and `aw show 33tar-jot15 --history`). Owners: `77pim-zab17`, `99yeq-guw46`, `33neb-cev11`.

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 77pim-zab17 --history` output confirming `77pim-zab17` reached `executed` with all `V-01`..`V-05` passing.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 99yeq-guw46 --history` output confirming `99yeq-guw46` reached `executed` with all `V-01`..`V-05` passing.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 33neb-cev11 --history` output confirming `33neb-cev11` reached `executed` with all `V-01`..`V-05` passing, including whole-Set validation evidence.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. All open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: this orchestrator owns no source files; its sole declared path is its own plan file, and all implementation work is performed by children `77pim-zab17`, `99yeq-guw46`, and `33neb-cev11`. Do not expand scope casually; if anything outside the fence is ever touched, justify it in two-way scope reconciliation at finalize.
3. Honesty rule: paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit only path-scoped changes via `aw commit 21yuf-zam62 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: once every child (`77pim-zab17`, `99yeq-guw46`, `33neb-cev11`) reaches a terminal status on disk, the runner retires `21yuf-zam62` to `executed` automatically (or finalize via `aw ipd finalize 21yuf-zam62 --actor <agent/model> --message "<summary>" --apply`).

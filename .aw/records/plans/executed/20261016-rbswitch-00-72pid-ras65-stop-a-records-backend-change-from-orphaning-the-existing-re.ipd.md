---
id: 72pid-ras65
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/72pid-ras65.jsonl; use `aw show 72pid-ras65`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop a records-backend change from orphaning the existing records tree

## Concern

Backlog `70kik-fez56`: `aw install <repo> --records-backend home -y --no-interactive` on an installed `private-target` repo exits `0`, rewrites `project.json` to `records_backend: home`, and `project_context.resolve_project_context` then resolves `<AW_HOME>/projects/<id>/records` while every existing record stays in `<repo>/.aw/records/`, unseen by any reader (authoring probe reproduced it at HEAD). The config directory does not move, so the Set `cfgreloc` guards and relocation (which key on config placement) never engage. Spec `20260810-22moq-row81-01` Section 8 requires that a placement change invoke migration planning rather than silently switching.

## Scope

Orchestration only: sequence the three children below and confirm each reaches `executed`. No code, test, spec or record work of its own.

## Goal

A records-backend change on an installed repository can never silently orphan records: by default it refuses before writing, and `aw install --records-backend <new> --relocate` moves the records as a journaled, previewable, resumable and reversible transaction that reuses the Set `cfgreloc` placement-switch machinery.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 79yej-qug83 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 79yej-qug83` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 52fan-cit98 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 52fan-cit98` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 90kex-pep28 REACHED executed
  - Depends on: E-02
  - Expected outcome: `aw find plans 90kex-pep28` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `79yej-qug83` | `20261016-rbswitch-01-79yej-qug83-refuse-a-records-root-switch-at-every-install-entry-point-an.ipd.md` | Pure `install_wizard.records_root_switch` detector; refusal in `resolve_policy_noninteractive`, `persist_project_policy` and `cli._run_install` before any write; spec Section 8.2 records-root switch contract. | `executed:52nov-rew44` |
| 02 | `52fan-cit98` | `20261016-rbswitch-02-52fan-cit98-records-only-relocation-in-the-placement-switch-planner-and.ipd.md` | `plan_records_root_switch` and `execute_records_root_switch` in `placement_switch.py`, reusing the `cfgreloc` census, blockers, journal, lock, copy-verify, and mode-aware resume/rollback/status. | `executed:79yej-qug83`, `executed:71zaw-voj12` |
| 03 | `90kex-pep28` | `20261016-rbswitch-03-90kex-pep28-wire-records-only-relocation-into-aw-install-relocate-with-e.ipd.md` | Routes a records-only switch through the `79yor-yub53` `--relocate`/`--dry-run`/recovery flags; end-to-end subprocess tests in both directions; CHANGELOG, README, spec 8.2 status. | `executed:52fan-cit98`, `executed:79yor-yub53` |

Orders run strictly in sequence, and each also waits on the `cfgreloc` child whose surface it extends (`52nov-rew44`, `71zaw-voj12`, `79yor-yub53`).

## Completion criteria (the whole Set is done only when)

1. No install entry point (noninteractive `--records-backend`, interactive wizard, `persist_project_policy`) changes the resolved records root of a repository whose current root holds records unless a relocation was requested. Owner: 79yej-qug83 (E-02, E-03).
2. The records-root switch contract is written into spec `20260810-22moq-row81-01` Section 8.2. Owner: 79yej-qug83 (E-04).
3. A journaled records-only move ends with every record at the new root, `project.json` changed only in its records keys, the resolver agreeing, and resumes or rolls back after an injected crash. Owner: 52fan-cit98 (E-01..E-05).
4. `aw install --records-backend <new> --relocate` performs the move end-to-end in both directions, `--dry-run` previews it, the recovery flags finish or undo it, and every user-facing surface describes it. Owner: 90kex-pep28 (E-01..E-05).

## Cross-IPD validation

- Order 01's detector yields to `cfgreloc`'s `config_placement_switch` (a full placement switch is never also reported as a records switch), so exactly one refusal or one relocation path fires per request. Owner: 79yej-qug83 (V-02).
- Order 02's planner calls Order 01's `records_root_switch` for detection, so the refusal and the planner cannot disagree about what is a records switch. Owner: 52fan-cit98 (V-01).
- Order 02's journal shares the `cfgreloc` control dir and is dispatched by `mode`, so a records journal and a placement journal block each other. Owner: 52fan-cit98 (E-05 case 8, V-05).
- Order 03's end-to-end tests assert the same invariants Order 02's unit tests do, through the real CLI. Owner: 90kex-pep28 (V-05).

## Deferred / out of scope (with reason)

- Moving records to or from a companion records backend (a second git repository is involved); such a switch keeps refusing whenever the current records root holds records (`79yej-qug83` E-02 `reason="companion"`), and proceeds as a plain policy update only when there is nothing to orphan.
  - Carrier: 70woz-cij24
- Config placement switches, which already move records as part of a full relocation.
  - Carrier: 21waf-jic34

## Scope check

- Over-scope: none. This plan contributes no code, test or record of its own.
- Under-scope: none; refusal and contract (01), transaction (02) and user surface (03) together are the fix the backlog item names (a backend change that "repoints the records resolver without moving the existing records tree" must either move it or not repoint).

## Required tests / validation

This plan runs no tests. Each child runs its own module and the bare suite; Order 03 (`90kex-pep28`) runs the end-to-end subprocess tests and `make test-all` that exercise the whole Set.

## Open questions

### OQ-01: A new Set, or new children in Set cfgreloc?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: A new Set. The `cfgreloc` orchestrator `21waf-jic34` and its five children are already `approved`, and its child table and coverage fingerprint would have to change, reopening an approved review; `21waf-jic34` itself lists `70kik-fez56` as a separately carried deferral ("distinct root cause"). Cross-Set `Item-Dependencies` (`executed:52nov-rew44`, `executed:71zaw-voj12`, `executed:79yor-yub53`) give the same ordering, and the runner re-checks them at dispatch.

### OQ-02: Why three children?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The refusal (01) is valuable alone and closes the silent data-loss path even if the move stalls; the transaction (02) is the only code that deletes records and stays reviewable in isolation; the CLI (03) depends on `79yor-yub53`, the last `cfgreloc` child, so splitting it lets 01 and 02 ship earlier.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw find plans 79yej-qug83` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw find plans 52fan-cit98` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw find plans 90kex-pep28` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) of this plan and each child. EXECUTION CONTRACT: all open questions are resolved. This plan performs no work of its own; each child carries its own scope fence, test evidence and path-scoped `aw commit`. Paste ACTUAL output for every confirmation; never claim a child executed that `aw find plans` does not show under `executed/`. Never push. Under `aw oc run` / `aw agy run` the runner retires this orchestrator once every child is `executed`; by hand, finalize it through `aw ipd finalize` after every `V-*` is `pass`.

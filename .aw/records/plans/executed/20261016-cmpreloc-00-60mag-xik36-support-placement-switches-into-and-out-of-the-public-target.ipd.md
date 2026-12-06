---
id: 60mag-xik36
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/60mag-xik36.jsonl; use `aw show 60mag-xik36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Support placement switches into and out of the public-target-private-companion preset

## Concern

Backlog `70woz-cij24`, deferred from Set `cfgreloc` (backlog `22sar-xod68`): the cfgreloc placement switch relocates config, durable state and records between the target and `AW_HOME`, but a switch into or out of `public-target-private-companion` also has to stage into or out of a second git repository (the companion) and attach or detach a companion identity (`storage.attach_companion`/`storage.detach_companion`). Those switches keep refusing (cfgreloc planner blocker `companion-unsupported`, plan `35hud-taq76` E-02; refusal message naming `70woz-cij24`, plan `79yor-yub53` E-01). This Set adds them on top of the cfgreloc planner, executor and CLI.

## Scope

Orchestration only: sequence the three children below and confirm each reaches `executed`. No code, test, spec or record work of its own.

## Goal

`aw install --relocate` switches a repository into or out of `public-target-private-companion` from or to every other preset, with the same preview, transaction, recovery and documentation guarantees the cfgreloc Set gives target and home placements.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 15wok-fut56 REACHED executed
  - Depends on: none
  - Expected outcome: `15wok-fut56` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 60vuf-gew81 REACHED executed
  - Depends on: E-01
  - Expected outcome: `60vuf-gew81` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 35tuq-bez99 REACHED executed
  - Depends on: E-02
  - Expected outcome: `35tuq-bez99` is under `.aw/records/plans/executed/` with `- Status: executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `15wok-fut56` | `20261016-cmpreloc-01-15wok-fut56-extend-the-placement-switch-planner-to-companion-pairs.ipd.md` | Read-only companion census for the six pairs, per-repository source/destination, attach/detach, companion blockers and warnings, with purity tests (also needs cfgreloc `35hud-taq76`, declared in its `- Item-Dependencies:`). | none |
| 02 | `60vuf-gew81` | `20261016-cmpreloc-02-60vuf-gew81-execute-companion-placement-switches-with-companion-staging.ipd.md` | Executes companion plans inside the cfgreloc journal: companion creation, per-repository staging with an ignore filter, attach/detach, config retracking, resume, rollback, fault points and tests, and adds a library opt-in (`allow_companion=True`) past the interim `companion-unsupported` planner blocker Order 01 keeps (also needs cfgreloc `71zaw-voj12`). | 01 |
| 03 | `35tuq-bez99` | `20261016-cmpreloc-03-35tuq-bez99-make-companion-placement-switches-reachable-from-aw-install.ipd.md` | Makes companion switches reachable from `aw install --relocate` (removing the interim `companion-unsupported` blocker and the `allow_companion` opt-in) with preview lines, updates the cfgreloc CLI test, adds end-to-end tests, CHANGELOG, README and the spec Section 8.1 item 3 amendment (also needs cfgreloc `79yor-yub53`). | 02 |

## Completion criteria (the whole Set is done only when)

- The planner computes a fully populated plan for every pair into or out of `public-target-private-companion` and blocks unsafe companion states, while still carrying `companion-unsupported` as an ordinary interim blocker so the cfgreloc executor and CLI keep refusing until execution support exists (`15wok-fut56` OQ-03). Owner: 15wok-fut56
- A companion switch completes, resumes or rolls back with both repositories byte-checked, staged and never committed, when opted in past the interim `companion-unsupported` blocker (`allow_companion=True`, `60vuf-gew81` E-06). Owner: 60vuf-gew81
- `aw install --relocate` reaches companion switches (the planner no longer emits `companion-unsupported` on the default path and the `allow_companion` keyword is gone), previews them, and the CHANGELOG, README and spec Section 8.1 describe the shipped behavior. Owner: 35tuq-bez99

## Cross-IPD validation

- The plan fields Order 01 adds (`companion_action`, `companion_dir`, `source_git`, `dest_git`, `companion_create`, `config_retrack`, `direction="in-place"`, `retire_side=None`) are exactly the fields Order 02 consumes; Order 02's tests drive real plans from `plan_placement_switch`, never hand-built ones. Owner: 60vuf-gew81
- The preview Order 03 renders shows the warnings Order 01 computes. Owner: 35tuq-bez99
- The full placement-switch suite (cfgreloc and cmpreloc modules) passes together under `make test-all`. Owner: 35tuq-bez99

## Deferred / out of scope (with reason)

- Moving a binding between two companion directories: `aw storage move` (`storage.move_companion`) already does it; Order 01 blocks it with `companion-to-companion` naming that command.
  - Carrier-Declined: deliberate non-goal; an existing verb owns it.
- Deleting a detached companion repository or purging target history: destructive and outside an install.
  - Carrier-Declined: deliberate non-goal; recorded in `60vuf-gew81`.

## Scope check

- Over-scope: none.
- Under-scope: none; planning, execution and CLI reachability each have a child, and every completion criterion names its owner.

## Required tests / validation

This plan runs no tests. Planner tests: 15wok-fut56. Executor tests including every fault point: 60vuf-gew81. End-to-end CLI tests, bare `python3 -m pytest`, `make test-all` and `aw sanitize --agent` for the whole Set: 35tuq-bez99.

## Open questions

### OQ-01: Must this Set wait for the whole cfgreloc Set?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Each child depends on exactly the cfgreloc plan it extends (`15wok-fut56` on `35hud-taq76`, `60vuf-gew81` on `71zaw-voj12`, `35tuq-bez99` on `79yor-yub53`), declared in their `- Item-Dependencies:` so the runner re-checks them at dispatch. No other cfgreloc ordering is needed.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `ls .aw/records/plans/executed/ | grep 15wok-fut56` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `ls .aw/records/plans/executed/ | grep 60vuf-gew81` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `ls .aw/records/plans/executed/ | grep 35tuq-bez99` output and its `- Status: executed` line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: all open questions are resolved. This orchestrator performs no work of its own: under `aw oc run` / `aw agy run` it is retired once every child is `executed`. By hand, execute the children in Order (each under its own gate), then confirm each row above, pasting the ACTUAL command output each `V-*` demands (never claim a child executed without it). Scope fence: `- Scope-Paths:` (this plan file only); justify any other edit at finalize. Commit through `aw commit 60mag-xik36 -- <paths>`; never `git add -A`, never push. Under a runner the runner retires this plan; by hand, `aw ipd finalize 60mag-xik36` once every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms.

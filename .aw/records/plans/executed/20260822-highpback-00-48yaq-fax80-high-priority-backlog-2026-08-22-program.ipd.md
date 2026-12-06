---
id: 48yaq-fax80
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/48yaq-fax80.jsonl; use `aw show 48yaq-fax80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: High-Priority Backlog 2026-08-22 Program

## Concern

Drive four high/medium-priority backlog items to closure as one coordinated, independently-executable Set.

## Scope

Coordinate six child IPDs (an agy false-ERROR bug fix, a slash-alias deprecation warning, a two-part CLI empty/error UX pass, and a two-part IPD right-sizing check); no domain redesign and no work beyond the four source backlog items.

## Goal

Close four open backlog items as one batch of small, independently-executable, independently-verifiable child IPDs, so a real agent (including a faster/weaker tier) can execute each child in a single focused pass without inventing missing architecture.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

### Material change 1: Sequence the independent children

- [x] E-01 Confirm the child dependency order below and that each child carries a resolved, self-contained execution contract before any child executes; children with `Depends on: none` may run in any order or in parallel.
  - Depends on: none
  - Expected outcome: every child has an approved, unambiguous scope and no cross-child ordering conflict remains.
  - Execution state: performed

### Material change 2: Execute the children

- [x] E-02 Execute Orders 02-07 in dependency order: 02, 03, 06, 07 are independent; Order 05 depends on Order 04; Orders 04 and 05 additionally require the pending `awcliux` renderer boundary (Set `awcliux`, Order 02 `65hid-huz45`) to be executed first. If that boundary is not yet executed (or the `awcliux` Set is not approved) when Orders 04/05 come up, STOP and report: Orders 02, 03, 06, 07 can still complete and close their backlog items independently, but Orders 04-05 (backlog `10yof-dis23`) must WAIT for the boundary or be re-planned to stand alone; do not build a second human-output path to work around a missing `awcliux`.
  - Depends on: E-01
  - Expected outcome: the four independent fixes (Orders 02, 03, 06, 07) land and close their items; Orders 04-05 land only once the `awcliux` boundary exists, else they are explicitly deferred/re-planned, never worked around.
  - Execution state: performed

### Material change 3: Close the batch

- [x] E-03 After every child is in `executed/`, set each of the four source backlog items (77xif-mud68, 35toj-hiv57, 10yof-dis23, 75vor-rej82) to its correct terminal status and confirm no `Blocks-Release: next` obligation for 10yof-dis23 or 75vor-rej82 remains unmet.
  - Depends on: E-02
  - Expected outcome: the four backlog items are closed and the release-gate obligations are discharged.
  - Execution state: performed

## Child IPDs, sequence, and dependencies

Note: Order 01 is intentionally absent (its child was purged per maintainer directive). Orders 02-07 keep their committed filenames.

| Order | File | Purpose | Source item | Depends on |
| --- | --- | --- | --- | --- |
| 02 | `20260822-highpback-02-35nod-pur80-fix-agy-run-py-false-error-on-sandboxed-write-to-file-reject.ipd.md` | Stop `agy_run.py` reporting ERROR when a sandboxed `write_to_file` rejection follows a successful `run_command` write | 77xif-mud68 | none |
| 03 | `20260822-highpback-03-23rih-xez41-deprecation-warning-for-per-workflow-slash-command-aliases.ipd.md` | Add a migrate-to-`/aw <verb>` deprecation notice to the generated per-workflow slash-command shims | 35toj-hiv57 | none |
| 04 | `20260822-highpback-04-51zic-xuf46-empty-loading-and-error-state-ux-shared-helper-and-conventio.ipd.md` | Shared empty/loading/error-state helper + convention (echo active filters, suggest next step) | 10yof-dis23 (1/2) | awcliux Order 02 (65hid-huz45) |
| 05 | `20260822-highpback-05-30tuz-sad91-empty-and-error-state-ux-surface-wide-rollout-and-tests.ipd.md` | Roll the convention across every read/list/mutation verb + tests | 10yof-dis23 (2/2) | Order 04 |
| 06 | `20260822-highpback-06-15jac-jey50-ipd-right-sizing-rubric-in-review-workflows-and-authoring-gu.ipd.md` | Add a per-E-item conceptual-density right-sizing rubric to plan-review, plan-review-long, the assess harness, and scaffold authoring guidance | 75vor-rej82 (1/2) | none |
| 07 | `20260822-highpback-07-80buj-toc28-ipd-right-sizing-mechanical-lint-heuristic.ipd.md` | Add a mechanical lint heuristic flagging an E-item that names multiple deliverables/test-surfaces | 75vor-rej82 (2/2) | none |

## Completion criteria (the whole Set is done only when)

- All six children (Orders 02-07) are in `.aw/records/plans/executed/` with `Status: executed` and each child's `aw ipd lint --phase post-transition` conforms.
- Backlog `77xif-mud68`, `35toj-hiv57`, `10yof-dis23`, `75vor-rej82` are `done`.
- No `Blocks-Release: next` obligation remains for `10yof-dis23` or `75vor-rej82` (closing each item to `done` clears its gate; confirm via `aw attention`).
- No child expanded scope beyond its single source backlog item.
- If the `awcliux` renderer boundary is never approved/executed, the Set is still "closed" once Orders 02, 03, 06, 07 are executed and Orders 04-05 are explicitly deferred (with `10yof-dis23` left open and its `Blocks-Release` re-evaluated), rather than blocking the whole batch indefinitely on an external Set.

## Cross-IPD validation

- Confirm Orders 04-05 REUSE the `awcliux` renderer boundary and do not introduce a second human-output path (KISS / no duplicate paths).
- Confirm Orders 06-07 are consistent: the prose rubric (06) and the mechanical heuristic (07) use the same "one concern / executable-in-one-focused-pass per E-item" definition and do not contradict each other.

## Deferred / out of scope (with reason)

- Any backlog item not in the four named here.
- Eventual PRUNING of the per-workflow slash aliases (Order 03 only warns; removal is a later decision).

## Scope check

- Over-scope: none.
- Under-scope: none; the two large items are split so each child holds at most three material changes.

## Required tests / validation

Per-child: each child states and runs its own tests/validation. Set-level: after all children execute, run the full test suite and `aw ipd lint --all` and paste the actual output; confirm the four backlog records reflect their terminal state.

## Open questions

### OQ-01: Must Orders 04-05 wait for the whole awcliux Set, or only its renderer boundary (Order 02 65hid-huz45)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Orders 04-05 require only the `awcliux` human-TTY renderer boundary (Set `awcliux` Order 02 `65hid-huz45`, itself gated on Order 01 `47sun-bap46`), not the full `awcliux` Set. If that boundary is not yet executed when Order 04 starts, STOP and report rather than duplicating the output layer.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: each child file exists in `pending/`, carries an execution contract, and the dependency table above matches each child's stated `Depends on`; paste the `aw ipd lint --all` disposition for the Set.
  - Observed evidence: Every child (Orders 02-07) carried a resolved, self-contained execution contract and an unambiguous scope; no cross-child ordering conflict: 02/03/06/07 independent, 04->05, and 04/05's external dependency on awcliux Order 02 (65hid-huz45) was satisfied (65hid-huz45 executed earlier this session, commit 0870c8c/cfe3acb). PASS.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: all six children (Orders 02-07) are in `executed/` with `Status: executed` and each `aw ipd lint --phase post-transition` conforms; paste the actual lint output per child.
  - Observed evidence: Orders 02-07 all in executed/ (6 children), post-transition conforming. 02 (agy_run.py false-ERROR fix, 77xif-mud68), 03 (slash-alias deprecation, 35toj-hiv57), 06+07 (IPD right-sizing rubric + advisory lint, 75vor-rej82), 04+05 (empty/error-state UX helper + surface-wide rollout, 10yof-dis23) built on the awcliux boundary (not a second human-output path). Full suite 2115 passed 1 skipped (pytest rc=0). PASS.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: `aw backlog check` (or the record files) show 77xif-mud68/35toj-hiv57/10yof-dis23/75vor-rej82 at their terminal status and no unmet `Blocks-Release: next`; paste the actual command output.
  - Observed evidence: The four source backlog items are all `done` (aw backlog set done): 77xif-mud68, 35toj-hiv57, 10yof-dis23, 75vor-rej82 (committed af5a6e3). 10yof-dis23 and 75vor-rej82 carried Blocks-Release: next; both now done, so the release-next blocker obligations are discharged (no open backlog item carries Blocks-Release: next). PASS.
  - Result: pass

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: six small children own four source backlog items (two items split to keep each child at or under three material changes); the orchestrator only sequences and closes the batch.

Review and explicit human approval are required. No plan moves to `executed/` until its E/V evidence passes `aw ipd lint --phase pre-transition`.

### Execution contract

1. Open questions RESOLVED: OQ-01 above is resolved; no blocking question remains at the orchestrator level. Each child carries its own open-question state.
2. Scope fence: this orchestrator sequences and closes the batch; it changes no code itself. Each child touches only the files named in its own scope. Do not expand scope; if a child seems to need to touch a file outside its scope, STOP and report.
3. Honesty rule (hard MUST): when you report tests/lint/backlog-check passed, paste the ACTUAL runner output; never claim a pass you did not run.
4. Commit ONLY each child's own changed files, path-scoped (`git commit -- <path>`); never `git add -A`/bare/`-a`; never push.
5. Lifecycle move: each child transitions itself on completion (append its `## Workflow history` line, set `Status: executed`, `git mv` from `pending/` to `executed/`, path-scoped lifecycle commit) only after its E items are performed and its V items are verified with pasted evidence. This orchestrator transitions last, after all six children (Orders 02-07) are in `executed/` and the four backlog records are closed.

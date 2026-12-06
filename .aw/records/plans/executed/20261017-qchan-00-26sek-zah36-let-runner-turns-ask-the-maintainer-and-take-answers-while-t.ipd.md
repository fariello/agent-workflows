---
id: 26sek-zah36
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/26sek-zah36.jsonl; use `aw show 26sek-zah36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Let runner turns ask the maintainer and take answers while the run is live (spec 21bis-mex58)

## Concern

Spec `21bis-mex58` (approved 2026-09-12, amended 2026-10-17 with R9 and R10) designs how a runner turn hands the maintainer a question and how the answer comes back while the run is still live, from a second terminal or a chat app; none of it is implemented. Measured 2026-10-17: the worker's question tool is denied, deferred questions are unread prose, no runner writes a question file, there is no answer command, and no notification exists (findings `44tiw-pid47`; reports `80gep-xeq73`, `58yax-dur38`, `35rut-buz51`, `48feq-dar73`).

## Scope

Orchestration only: sequence the eleven children below and confirm each reaches `executed`. No code, test or record of its own.

## Goal

Implement spec `21bis-mex58` in full, including its 2026-10-17 amendment, as eleven independently executable children: a worker can hand the human a question, the item parks without stopping the queue, the human is told and can answer from a terminal or Telegram while the run is live, and the parked item resumes in its own session.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Children

- [ ] E-01 CONFIRM 68qag-qum61 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 68qag-qum61` shows it under `executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 57xaf-ruv70 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 57xaf-ruv70` shows it under `executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 19niq-dom55 REACHED executed
  - Depends on: E-02
  - Expected outcome: `aw find plans 19niq-dom55` shows it under `executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 86das-vup34 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 86das-vup34` shows it under `executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 69nak-wat53 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 69nak-wat53` shows it under `executed/`.
  - Execution state: pending

- [ ] E-06 CONFIRM 90gug-dit65 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 90gug-dit65` shows it under `executed/`.
  - Execution state: pending

- [ ] E-07 CONFIRM 21deb-ney65 REACHED executed
  - Depends on: E-03
  - Expected outcome: `aw find plans 21deb-ney65` shows it under `executed/`.
  - Execution state: pending

- [ ] E-08 CONFIRM 51mex-qej74 REACHED executed
  - Depends on: E-04, E-07
  - Expected outcome: `aw find plans 51mex-qej74` shows it under `executed/`.
  - Execution state: pending

- [ ] E-09 CONFIRM 47qut-giz22 REACHED executed
  - Depends on: E-04
  - Expected outcome: `aw find plans 47qut-giz22` shows it under `executed/`.
  - Execution state: pending

- [ ] E-10 CONFIRM 48jup-fez64 REACHED executed
  - Depends on: E-09
  - Expected outcome: `aw find plans 48jup-fez64` shows it under `executed/`.
  - Execution state: pending

- [ ] E-11 CONFIRM 34cun-fux65 REACHED executed
  - Depends on: E-10
  - Expected outcome: `aw find plans 34cun-fux65` shows it under `executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `68qag-qum61` | `20261017-qchan-01-68qag-qum61-carry-emergent-questions-in-the-worker-outcome-file-with-dri.ipd.md` | `questions[]` outcome field, validator, driver-computed fingerprint, execute and review prompts (R2, R4.1a). | none |
| 02 | `57xaf-ruv70` | `20261017-qchan-02-57xaf-ruv70-park-a-questioning-item-non-terminally-and-keep-the-queue-mo.ipd.md` | Non-terminal `awaiting-human` status; park with preserved lane; dependents wait; drain exits 3, not fail (R3, R6.1, R7.3). | `executed:68qag-qum61` |
| 03 | `19niq-dom55` | `20261017-qchan-03-19niq-dom55-write-a-per-run-question-and-answer-inbox-through-one-shared.ipd.md` | `question_inbox`: `questions/` and `answers/` files, the one shared answer writer, `open-questions.md` at park time (R9.1, R9.2, R4a.1). | `executed:57xaf-ruv70` |
| 04 | `86das-vup34` | `20261017-qchan-04-86das-vup34-consume-answers-at-dispatch-checkpoints-and-resume-the-parke.ipd.md` | Consume answers at every checkpoint, answered items first, same-session resume with fresh-turn fallback, staleness (R9.3, R9.4, R5.5, R5.6). | `executed:19niq-dom55` |
| 05 | `69nak-wat53` | `20261017-qchan-05-69nak-wat53-add-aw-runs-answer-to-answer-a-live-or-finished-run-s-questi.ipd.md` | `aw runs answer` (interactive, flags, `--agent`) and `aw runs questions` for live runner runs (R9.5, R4a.2). | `executed:19niq-dom55` |
| 06 | `90gug-dit65` | `20261017-qchan-06-90gug-dit65-make-parked-questions-visible-mid-run-in-the-statusline-a-be.ipd.md` | Statusline count and answer hint, one bell, `aw attention` label and count (R4a.3-R4a.6, R9.6). | `executed:19niq-dom55` |
| 07 | `21deb-ney65` | `20261017-qchan-07-21deb-ney65-sweep-pre-existing-open-questions-before-dispatch.ipd.md` | Pre-flight sweep of existing open questions, bounded free-text prompt, answers written into the artifact, unattended route to the inbox (R1). | `executed:19niq-dom55` |
| 08 | `51mex-qej74` | `20261017-qchan-08-51mex-qej74-deduplicate-and-order-questions-ask-at-the-drain-bound-round.ipd.md` | Fingerprint dedup and ordering, one answer for a group, drain-time ask with bounded rounds, `answers.md`, runaway bound (R4, R4b, R5.1-R5.3a). | `executed:86das-vup34`, `executed:21deb-ney65` |
| 09 | `47qut-giz22` | `20261017-qchan-09-47qut-giz22-add-the-notification-channel-core-with-user-level-config-san.ipd.md` | Notification core: channel interface, user-level config and policy, sanitized terse output, registry, once-per-park, webhook and command channels (R10.1-R10.4, R10.7, R10.8b). | `executed:86das-vup34` |
| 10 | `48jup-fez64` | `20261017-qchan-10-48jup-fez64-add-a-standard-library-two-way-telegram-channel.ipd.md` | Standard-library two-way Telegram channel and its single per-bot receiver (R10.5, R10.6, R10.8a). | `executed:47qut-giz22` |
| 11 | `34cun-fux65` | `20261017-qchan-11-34cun-fux65-add-aw-notify-setup-test-status-and-listen.ipd.md` | `aw notify` setup, test, status, listen and disable, docs and per-OS hand-test checklist (R10.9, R10.6). | `executed:48jup-fez64` |

Order 01 has no prerequisite. Orders 05, 06 and 07 depend only on 03 and can run in any order after it; 09 depends on 04; 10 on 09; 11 on 10. The runner orders by dependency depth and isolates each child in its own worktree, so children touching the same files is not a hazard.

## Completion criteria (the whole Set is done only when)

- A worker can return `questions[]` and the driver validates and fingerprints it. Owner: `68qag-qum61`.
- A questioning item parks non-terminally, keeps its lane, holds its dependents and lets the rest of the queue finish; a parked-only drain exits 3. Owner: `57xaf-ruv70`.
- Every parked question has a file in `questions/`, and every answer goes through the one shared writer. Owner: `19niq-dom55`.
- An answer written while the run is live is consumed at the next checkpoint and the item resumes in its own session. Owner: `86das-vup34`.
- `aw runs answer` answers a live run's question. Owner: `69nak-wat53`.
- The statusline, bell and `aw attention` show waiting questions. Owner: `90gug-dit65`.
- Existing open questions are swept before dispatch and answers land in the artifact. Owner: `21deb-ney65`.
- Duplicate questions are asked once, the drain asks and re-dispatches within bounds, and runaway escalation stops dispatch. Owner: `51mex-qej74`.
- A parked question triggers one sanitized, terse-by-default off-machine notification through a webhook or command hook. Owner: `47qut-giz22`.
- A Telegram button press or threaded reply from the paired user answers a live run's question. Owner: `48jup-fez64`.
- `aw notify setup telegram` pairs and tests a bot, and the per-OS hand-test checklist is documented. Owner: `34cun-fux65`.

## Cross-IPD validation

- Every acceptance criterion A1-A55 of spec `21bis-mex58` is asserted by a test in exactly the child whose requirements it maps to (A1-A2, A14, A16, A18, A27-A28, A40-A41 in `21deb-ney65`; A3-A5, A7-A8, A13, A32, A39 in `57xaf-ruv70`; A6, A12, A43-A44 in `86das-vup34`; A9-A10, A17, A20-A26, A33-A35 in `51mex-qej74`; A10a-A10b, A19, A29-A31 in `68qag-qum61` (A30, the missing-input versus question carrier separation, in its E-05); A10c, A45 in `69nak-wat53`; A10d-A10h, A46 in `90gug-dit65`; A11, A42 in `19niq-dom55` (its E-04); A15 (host parity) is asserted on both hosts by `57xaf-ruv70`, `86das-vup34`, `21deb-ney65` and `51mex-qej74`, each of whose test modules runs every case against `aw oc run` and `aw agy run`; A36-A37 in `86das-vup34`; A38 in `57xaf-ruv70`; A47 in `21deb-ney65`; A48-A49, A53, A55 in `47qut-giz22`; A50-A52 in `48jup-fez64`; A54 in `34cun-fux65`). Each child's V-items require the test output of its own module and of the routine gate. `34cun-fux65` has the greatest dependency depth (7) and so dispatches last in a runner queue and in table order, but no child is guaranteed to run after every other child's merge (Orders 05, 06 and 08 are shallower and may finish later under parallel lanes); post-merge revalidation is the runner's merge-and-revalidate gate on each child, not work of this plan.

## Deferred / out of scope (with reason)

- Signal as a channel: deferred by spec `21bis-mex58` R10.10; carried by parked backlog `51sen-mak53`.
  - Carrier-Declined: not shipped by decision (spec `21bis-mex58` R10.10); a possible later channel is recorded as parked backlog `51sen-mak53`, which is a maybe, not committed work
- An in-run hotkey that opens a prompt inside the streaming terminal: excluded by R9.6 (it would sit beside the SIGINT menu, the most wedge-prone code in the runners).
  - Carrier-Declined: excluded by spec `21bis-mex58` as a design decision, not deferred work
- An installed background OS service for receiving answers: excluded by R10.6.
  - Carrier-Declined: excluded by spec `21bis-mex58` as a design decision, not deferred work

## Scope check

- Over-scope: none.
- Under-scope: none. Every requirement R1-R10 maps to a child in the table above.

## Required tests / validation

This plan runs no tests. Each child runs its own module and the routine gate, and the runner revalidates after each merge (see Cross-IPD validation).

## Open questions

None.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw find plans 68qag-qum61` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw find plans 57xaf-ruv70` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw find plans 19niq-dom55` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted `aw find plans 86das-vup34` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: pasted `aw find plans 69nak-wat53` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: pasted `aw find plans 90gug-dit65` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: pasted `aw find plans 21deb-ney65` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: pasted `aw find plans 51mex-qej74` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: pasted `aw find plans 47qut-giz22` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: pasted `aw find plans 48jup-fez64` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: pasted `aw find plans 34cun-fux65` output showing an `executed/` path.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) of this plan and each child. EXECUTION CONTRACT: all open questions are resolved. This plan performs no work of its own; each child carries its own scope fence, test evidence and path-scoped `aw commit`. Under `aw oc run` / `aw agy run` the runner retires this plan once every child is `executed`. When executing by hand, run the children in table order, then confirm each and run `aw ipd lint --phase pre-transition` and `aw ipd finalize` on this plan. Never push.

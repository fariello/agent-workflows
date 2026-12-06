---
id: 44mep-nir54
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44mep-nir54.jsonl; use `aw show 44mep-nir54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix first: send agent-caused run failures back to the agent instead of failing the item or the run

## Concern

Unattended `aw oc run` / `aw agy run` runs stop on failures an agent fixes in one turn when told what went wrong, and the maintainer loses hours to it ("99% of the time the intervention is telling an agent to investigate and fix"). Measured 2026-10-07 at HEAD `03ddbcb83`: the turn retry can never fire (`runner_shared.TURN_RETRYABLE_DISPOSITIONS` admits only `failed-safely`, which nothing reaching `handle_turn_failure_retry` carries); a crash, stall, spawn failure, hook refusal or red merged suite fails the item with no fix-it turn; spec `76hik-sih74` 4.1/5.5/5.7 promises run aborts the code never performs; out-of-scope edits are auto-justified by the runner; and an agent's "the gate or tool must change" has no durable channel.

## Scope

Orchestrate eight children that together make the runner FIX FIRST: every agent-caused failure gets a bounded fix-it turn naming what failed; the agent may propose a gate, tool or approach change and that proposal lands durably while the item stops `needs-human`; only runner-state failures and human gates stop an item without a fix-it turn; only the abort set amended spec `76hik-sih74` 4.1 names aborts the run: a corrupt ledger ONLY (maintainer ruling 2026-10-08, `87ric-cus70` OQ-02 Option B). The shipped run abort on a runner tool-identity mismatch is NOT removed by this Set; backlog `20cab-ger68` carries that code change. This plan holds ORCHESTRATION ONLY: every deliverable belongs to a child. EXCLUDES, in every child: push detection (Set `denypush`, `34fak-xiv71`), global fix-it caps across kinds (backlog `99het-sut27`), changing the per-kind retry budget default, and converting the tool-identity abort to an item failure (backlog `20cab-ger68`).

## Goal

When an unattended run hits a failure the agent caused, the agent is told what went wrong and fixes it, instead of the run stopping and waiting for a human to say "investigate and fix". A human is needed only when a gate, tool or approach genuinely has to change, and then the agent's proposal is waiting for them as a tracked record.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: sequence the children

- [ ] E-01 CONFIRM 87ric-cus70 REACHED executed
  - Depends on: none
  - Expected outcome: `87ric-cus70` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 01 rewrites spec `76hik-sih74`'s failure policy first, so every code child is reviewed and executed against the contract it implements rather than against the never-retry list it removes.

- [ ] E-02 CONFIRM 81vik-han78 REACHED executed
  - Depends on: E-01
  - Expected outcome: `81vik-han78` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 02 builds the proposal channel and the `needs-human` stop. It precedes the message (Order 03) because the message must tell the agent how to propose.

- [ ] E-03 CONFIRM 25meb-fun28 REACHED executed
  - Depends on: E-02
  - Expected outcome: `25meb-fun28` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 03 builds the one shared fix-it message every later child sends.

- [ ] E-04 CONFIRM 70sez-qaf21 REACHED executed
  - Depends on: E-03
  - Expected outcome: `70sez-qaf21` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 04 makes crashed, stalled and unstarted turns retryable and resumes the turn's own session. It replaces plan `72mix-xaq71`.

- [ ] E-05 CONFIRM 12bej-zeq39 REACHED executed
  - Depends on: E-03
  - Expected outcome: `12bej-zeq39` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 05 makes hook refusals and a red merged suite retryable.

- [ ] E-06 CONFIRM 61jex-fod77 REACHED executed
  - Depends on: E-03
  - Expected outcome: `61jex-fod77` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 06 stops the runner writing scope reasons for the agent and adds the `- Scope-Exceeded:` record.

- [ ] E-07 CONFIRM 18fuk-faj77 REACHED executed
  - Depends on: E-03
  - Expected outcome: `18fuk-faj77` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 07 adds detection of untooled status changes and hook-skipping commits.

- [ ] E-08 CONFIRM 81puc-kac21 REACHED executed
  - Depends on: E-04, E-05, E-06, E-07
  - Expected outcome: `81puc-kac21` reads `- Status: executed` on disk.
  - Execution state: pending
  Order 08 proves the whole Set end to end and owns every Set-level criterion below.

## Child IPDs, sequence, and dependencies

| Order | Id | What it does | Depends on |
|---|---|---|---|
| 01 | `87ric-cus70` | Rewrite spec `76hik-sih74` 4.1, 5.5, 5.7 (and the `run_evidence` transcription the spec pins) as fix first; the abort set shrinks to a corrupt ledger only (its OQ-02 ruled Option B; the code change for tool identity is backlog `20cab-ger68`) | none |
| 02 | `81vik-han78` | Outcome-file `proposal` field; runner files a plan or backlog item onto main through a coordinator worktree; item stops `needs-human`, run continues | `executed:87ric-cus70` |
| 03 | `25meb-fun28` | One shared fix-it message: what failed, fix the cause not the gate, when a small gate/tool fix is acceptable, how to propose | `executed:81vik-han78` |
| 04 | `70sez-qaf21` | Fix-it turns for nonzero exit / no outcome file, stall or turn limit, spawn failure; resume the turn's own session; supersedes `72mix-xaq71` | `executed:25meb-fun28` |
| 05 | `12bej-zeq39` | Fix-it turns for a hook refusal of the finalize commit, a hook refusal of an integration commit, and a red combined suite after merge | `executed:25meb-fun28` |
| 06 | `61jex-fod77` | Out-of-scope edits sent back as revert-or-justify; the agent writes the reason; kept ones recorded as `- Scope-Exceeded:` | `executed:25meb-fun28` |
| 07 | `18fuk-faj77` | Detect untooled plan status changes / moves and `--no-verify`-style commits in the lane; send them back for correction | `executed:25meb-fun28` |
| 08 | `81puc-kac21` | One scripted run per failure kind proving fix first end to end; owns the Set-level checks | `executed:70sez-qaf21`, `executed:12bej-zeq39`, `executed:61jex-fod77`, `executed:18fuk-faj77` |

Orders 04 to 07 are mutually independent once 03 has executed. They all edit `agent_workflows/runner_shared.py`, which is not a hazard: the runner gives each its own worktree and merges through the revalidate gate.

## Completion criteria (the whole Set is done only when)

1. Every failure class the amended spec calls agent-caused gets a fix-it turn naming what failed, within the existing per-kind `--retry-budget`. [Owner: 81puc-kac21 E-01]
2. A fix-it turn's message says to fix the cause, not the gate, and tells the agent how to propose a gate, tool or approach change. [Owner: 81puc-kac21 E-02]
3. A proposal lands on main as a plan or backlog item even when the lane does not merge, and the item stops `needs-human` while independent items continue. [Owner: 81puc-kac21 E-03]
4. No failure class THIS SET touches aborts a run: a corrupt ledger aborts, and every former abort class the Set reclassifies (hook bypass, push recorded, and the fix-it kinds of Orders 04 to 07) does not. The ruled abort set is a corrupt ledger only (`87ric-cus70` OQ-02 Option B), but a runner tool-identity mismatch STILL aborts in shipped code (`oc_runipd.run_queue` and `agy_runipd.run_queue`, `except ToolIdentityError: ... raise`, comment "RUN-FATAL") until backlog `20cab-ger68` (open, `Blocks-Release: next`) lands, so this criterion must NOT be reported as "only a corrupt ledger aborts" while that item is open. [Owner: 81puc-kac21 E-04]
5. The spec text, the `run_evidence` transcription and the shipped behavior agree, with exactly one NAMED divergence permitted: the tool-identity abort carried by `20cab-ger68`. `run_evidence.ABORT_CLASSES` already reads `("Corrupt run ledger",)`, so the transcription matches the spec while the code does not; E-05 must record that divergence explicitly (its "row with no exercising case" clause) and must not count it as agreement. [Owner: 81puc-kac21 E-05]
6. The bare suite is green apart from failures reproduced at the Set's baseline. [Owner: 81puc-kac21 E-06]

## Cross-IPD validation

- The spec (Order 01) is the contract every code child implements. Measured at review 2026-10-08: no V-item in Orders 02 to 07 quotes a `76hik-sih74` row, so this is NOT carried per child; the row-to-behavior mapping is owned solely by 81puc-kac21 E-05 (each amended 5.5 row mapped to an exercising test case, `run_evidence.ABORT_CLASSES` compared to 4.1). [Owner: 81puc-kac21 E-05]
- The message (Order 03) is the ONLY fix-it text: Orders 04 to 07 call `build_fix_it_notice` rather than writing their own. Re-measured 2026-10-11: Orders 04, 05 and 06 now name `build_fix_it_notice` (05 and 06 are executed); Order 07 (`18fuk-faj77`, still `to-review`) does not, so its reviewer should make that explicit. The Set-level check stays here. [Owner: 81puc-kac21 E-02]
- The proposal path (Order 02) is the only way an item reaches `needs-human` from a fix-it turn. [Owner: 81puc-kac21 E-03]

## Deferred / out of scope (with reason)

- Push detection. Measured: nothing detects a push today, and Set `denypush` (`34fak-xiv71`) owns the enforcement question. Order 01 rewrites the spec response to "record and continue" so that work lands against the right contract.
  - Carrier: 30qiw-baw41
- Global fix-it caps per artifact, per Set and per run. Maintainer request 2026-10-07, low priority, not release-blocking.
  - Carrier: 99het-sut27
- Converting the run abort on a runner tool-identity mismatch (`ToolIdentityError`) to an item failure, as the maintainer ruled in `87ric-cus70` OQ-02 (Option B). The ruling filed it outside this Set, so no child changes `run_queue`; criteria 4 and 5 name it as the one permitted divergence.
  - Carrier: 20cab-ger68
- Mid-run human questions (spec `21bis-mex58` R2 to R5, approved, unbuilt). Order 02's `needs-human` stop is narrower: it records a proposal and stops one item; it does not pause a run for an answer.
  - Carrier-Declined: spec `21bis-mex58` is itself the durable carrier of that work; this Set does not change it.

## Scope check

- Over-scope: none. This plan contributes no code, test or record of its own.
- Under-scope: push detection, global caps and the tool-identity abort conversion are deferred above with carriers.

## Required tests / validation

This plan runs no tests. `81puc-kac21` (Order 08) performs the whole-Set measurement, including the bare suite.

## Open questions

### OQ-01: Should the proposal record land on main directly, or only travel with the lane?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Resolved 2026-10-07 in session. The maintainer asked whether the lane could be used but only the record merged. That is what Order 02 does: the record is committed in a coordinator worktree cut from main (the `perform_coordinator_backlog_close` pattern) and fast-forwarded under the integration lock, so main moves atomically or not at all and the lane's other changes do not come with it. See `81vik-han78` F-02.

### OQ-02: Which classes abort a run: corrupt ledger only, or also a runner tool-identity mismatch?

- Blocking: yes
- Finding: PR-001
- Status: resolved
- Owner: maintainer
- Carrier: 20cab-ger68
- Context: this was child `87ric-cus70` OQ-02 (blocking; resolved 2026-10-08, and `87ric-cus70` is now `executed`), raised to the Set because the answer changes this plan's Scope and criterion 4 and child `81puc-kac21` E-04's assertion. Shipped code aborts on `runner_shared.ToolIdentityError` as well as a corrupt ledger (plan `22dup-cut82` OQ-02 ruled it run-fatal). `aw ipd coverage 44mep-nir54` reports `child-lint-failing` for `87ric-cus70` (`IPD-Q501 OQ-02`), so this orchestrator could not reach `reviewed` until it was answered (re-checked 2026-10-11: `aw ipd coverage 44mep-nir54` reports "ready for review").
- Options and recommendation: see `87ric-cus70` OQ-02 (A: both abort, code unchanged, recommended; B: ledger only, tool identity becomes stop-item with a carrier; C: treat tool identity as a form of corrupt ledger). Answer it THERE, then resolve this question citing that answer.
- Resolution or deferral rationale: Resolved by maintainer 2026-10-08 via child `87ric-cus70` OQ-02: Option B chosen. The abort set is strictly "Corrupt run ledger" only. An item must not fail at all unless the specific item cannot complete, and if unable to complete, fail ONLY that one item. Aborting the entire run for a tool identity mismatch prevents modifying the tool codebase itself and disrupts unattended runs. Tool identity error is handled as an item failure (stopping the item and letting independent items continue); carrier backlog item `20cab-ger68` is filed to update `run_queue` accordingly.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 87ric-cus70` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 81vik-han78` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 25meb-fun28` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 70sez-qaf21` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 12bej-zeq39` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw find plans 61jex-fod77` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `aw find plans 18fuk-faj77` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `aw find plans 81puc-kac21` showing it under `executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Requires explicit human approval of each child before execution. OQ-02 is resolved (maintainer, 2026-10-08, via `87ric-cus70` OQ-02 Option B). Children `18fuk-faj77` and `81puc-kac21` are still `to-review` and need review and approval before the runner can dispatch them. The runner retires this orchestrator once every child is `executed`; executing by hand, confirm each child in Order and finish with `aw ipd finalize`, never a hand `git mv`. This plan writes no code; any record it touches is committed path-scoped through `aw commit`, never pushed, and every `V-*` carries the real pasted `aw find` output. Backlog `91poy-sob50` is set `graduated` when the Set is authored and closes through the normal backlog close once every carrier has executed.

---
id: 27zuw-hot45
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/27zuw-hot45.jsonl; use `aw show 27zuw-hot45`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Make graduation hand off only orchestrator plans that are ready for review

## Concern

Graduating a backlog item (or producing plans from an approved spec) through `aw oc run` / `aw agy run` routinely hands off an orchestrator plan that the next run refuses. Measured 2026-10-03: three `--action review` runs over 53 queued plans were refused before any agent turn because the orchestrator coverage probe judged 13 of the 16 pending orchestrator plans (`78nug-xiw26`, `90pez-tac26`, `43ruc-vep99`, `96fub-git25`, `84toq-seh68`, `89sop-hok11`, `30rox-yaw82`, `90bud-cuz36`, `27cix-xan48`, `30dak-qeb87`, `42dim-sih70`, `60tuh-rat89`, `92xef-fiz79`) to "carry work no child covers"; 11 of their 13 source backlog items already read `graduated`. Four separate defects combine: (1) the production prompt (`runner_shared.build_backlog_production_prompt`, and its spec twin) says nothing about orchestrator plans or coverage; (2) the orchestrator skeleton `aw ipd scaffold --kind orchestrator` writes `- TODO: whole-Set completion criteria.`, `- TODO: cross-IPD consistency / no-drift / dependency checks.` and `TODO: how the executed plan is verified.`, which are exactly the sections the probe reads and its prompt calls uncovered work; (3) production verification (`production_checks._check_ipd_conformance`, reached through `backlog_graduate_ipd` and `spec_plan_conformance`) checks each produced plan alone and never the Set, so it sets the source `graduated` / `implementing` with a refused orchestrator; (4) the probe itself gates every queued orchestrator regardless of whether the run can retire it, answers with a bare verdict line that names nothing, and does not credit work the orchestrator explicitly assigns to a named child (`42dim-sih70` states in its `Required tests / validation` that Order 04, which its own child table resolves to `63fig-tik40`, carries the final cross-child measurement, and was still refused). Nothing checks orchestrator readiness when `- Status:` is set, so `to-review` currently asserts something no tool verified.

## Scope

ORCHESTRATION ONLY. This plan sequences thirteen child plans and contributes no implementation, no test and no deliverable of its own. Every artifact is owned by exactly one child and named in the child table. IN: the dependency order, the Set-level completion criteria with the child that owns each, and the cross-child consistency checks. OUT: everything the children do, namely the amendments to five specs (Order 01), the probe's answer format and named-owner rule (Order 02), the shared review-readiness check and the `aw ipd coverage` verb (Order 03), the probe's scoping and its retirement-time re-check (Order 04), the `aw ipd set` refusal, the loud backward moves and the pinned scaffold default (Order 05), the production action's Set-level check (Order 06), the bounded correction turns (Order 07), resuming an unfinished handoff (Order 08), re-checking the 13 refused orchestrators (Order 09), the `aw backlog set graduated` / `aw specs set implementing` refusal (Order 10), the authoring instructions (Order 11), the end-to-end proof (Order 12), and the `From-Spec` nudge fix (Order 13). This Set does NOT redesign record handling into an object model (a separate discussion), and does NOT add any `C-*`/`Owner:` requirement-ownership syntax (deliberately deferred, see Deferred).

## Goal

After this Set, graduating a backlog item or producing plans from a spec either hands off a Set the next run accepts, or fails visibly with the backlog item still `open` and the exact sentence that needs an owner. An orchestrator plan cannot reach `to-review`, `reviewed` or `approved` while its children are missing, unready, or while it carries work no child covers, and the coverage probe only runs where its answer can change what a run does.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: sequence the Set

- [ ] E-01 CONFIRM 10sob-wiq40 REACHED executed
  - Depends on: none
  - Expected outcome: 10sob-wiq40 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-02 CONFIRM 66zag-kat16 REACHED executed
  - Depends on: E-01
  - Expected outcome: 66zag-kat16 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-03 CONFIRM 24fod-sut42 REACHED executed
  - Depends on: E-02
  - Expected outcome: 24fod-sut42 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-04 CONFIRM 58qop-muj91 REACHED executed
  - Depends on: E-03
  - Expected outcome: 58qop-muj91 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-05 CONFIRM 38tuz-foh82 REACHED executed
  - Depends on: E-03
  - Expected outcome: 38tuz-foh82 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-06 CONFIRM 38zij-cin49 REACHED executed
  - Depends on: E-03
  - Expected outcome: 38zij-cin49 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-07 CONFIRM 11wiv-nen26 REACHED executed
  - Depends on: E-06
  - Expected outcome: 11wiv-nen26 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-08 CONFIRM 27kob-kox26 REACHED executed
  - Depends on: E-05, E-07
  - Expected outcome: 27kob-kox26 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-09 CONFIRM 78wah-suc91 REACHED executed
  - Depends on: E-05, E-08
  - Expected outcome: 78wah-suc91 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-10 CONFIRM 61faj-cof29 REACHED executed
  - Depends on: E-05, E-06, E-09
  - Expected outcome: 61faj-cof29 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-11 CONFIRM 81qib-foj41 REACHED executed
  - Depends on: E-04, E-05, E-06, E-10
  - Expected outcome: 81qib-foj41 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-12 CONFIRM 82dag-feq78 REACHED executed
  - Depends on: E-02, E-03, E-04, E-05, E-06, E-07, E-08, E-10, E-11
  - Expected outcome: 82dag-feq78 reads `- Status: executed` on disk.
  - Execution state: pending

- [ ] E-13 CONFIRM 42tuz-wuf50 REACHED executed
  - Depends on: none
  - Expected outcome: 42tuz-wuf50 reads `- Status: executed` on disk.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | Plan | Purpose | Depends on |
| --- | --- | --- | --- | --- |
| 01 | 10sob-wiq40 | `.aw/records/plans/pending/20261004-gradcover-01-10sob-wiq40-amend-the-run-retirement-conformance-and-ipd-specs-for-orche.ipd.md` | Amend specs `76hik-sih74` (2.5b, 3.2, 3.3, 3.4, 4.4, 4.8, 4.9, 5.5), `95mon-hep29` (R-12 and a new R-13), `94van-duw76` (R9, Section 3a limits 1 and 5), `ipd-structure-and-linting` (the linter's orchestrator review-readiness rule and the coverage-record attestation rule) and `ipd-spec` (loud, loop-free demotion), and add `76hik-sih74` 2.5e (the coverage answer is stored in the plan) so every later child implements an approved contract rather than inventing one. Edits specs only. | none |
| 02 | 66zag-kat16 | `.aw/records/plans/pending/20261004-gradcover-02-66zag-kat16-make-the-coverage-probe-quote-the-work-it-found-and-credit-w.ipd.md` | Change the probe's answer to a verdict line plus a verbatim quote of each uncovered passage, credit work the orchestrator explicitly assigns to a child in its own `## Child IPDs` table, record the answer and its quotes IN THE PLAN (`- Coverage:`, `- Coverage-Fingerprint:`, `- Coverage-Checked:`, `## Coverage findings`) instead of the gitignored 30-day cache, and surface them in the refusal and in `aw runs`. | `executed:10sob-wiq40` |
| 03 | 24fod-sut42 | `.aw/records/plans/pending/20261004-gradcover-03-24fod-sut42-add-one-shared-orchestrator-review-readiness-check-and-the-a.ipd.md` | Add ONE function that decides whether an orchestrator plan is ready for review (children exist, children ready, rows conform, coverage passes), an `aw ipd coverage` verb that runs the probe on demand and records the answer in the plan, an attestation lint rule for that record (`IPD-M112`), an `aw ipd lint` rule, and an `aw check` rule; every later gate calls this one function. | `executed:66zag-kat16` |
| 04 | 58qop-muj91 | `.aw/records/plans/pending/20261004-gradcover-04-58qop-muj91-run-the-coverage-probe-only-where-a-run-can-retire-an-orches.ipd.md` | Probe at run start only the orchestrators whose action in this run is `orchestrate`, and re-run the check inside `dispatch_orchestrator_item` immediately before retirement, so a `--action review` run is never blocked and a retirement is never unchecked. | `executed:24fod-sut42` |
| 05 | 38tuz-foh82 | `.aw/records/plans/pending/20261004-gradcover-05-38tuz-foh82-refuse-aw-ipd-set-to-review-reviewed-and-approved-for-an-orc.ipd.md` | Make `aw ipd set to-review|reviewed|approved` refuse an orchestrator plan the shared check rejects, with a precise human and `aw.agent/v1` refusal; order a Set-wide transition children-first; make every backward move legal, reasoned and loud; pin with a test that `aw ipd scaffold --kind orchestrator` writes `- Status: draft` (it already does, `ipd_authoring` writes `"- Status: draft"`). | `executed:24fod-sut42` |
| 06 | 38zij-cin49 | `.aw/records/plans/pending/20261004-gradcover-06-38zij-cin49-check-the-whole-set-before-a-production-action-hands-off-a-b.ipd.md` | Add the `BACKLOG-GRADUATE-SET` and `SPEC-PLAN-SET` verification codes to the production path so a produced orchestrator that fails the shared check fails the item, leaves the source `open`/`approved`, preserves the lane, and records the passing answer in the orchestrator when it succeeds. | `executed:24fod-sut42` |
| 07 | 11wiv-nen26 | `.aw/records/plans/pending/20261004-gradcover-07-11wiv-nen26-send-a-refused-production-or-review-action-back-for-bounded.ipd.md` | When the Set-level check (or the shared check after an orchestrator review) refuses, resume the same agent session with a correction packet naming each quoted passage, up to the run's `--retry-budget`, then fail honestly. | `executed:38zij-cin49` |
| 08 | 27kob-kox26 | `.aw/records/plans/pending/20261004-gradcover-08-27kob-kox26-let-a-production-action-resume-an-unfinished-handoff-instead.ipd.md` | Let a production action over an `open` backlog item (or `approved` spec) whose existing plans are unfinished CONTINUE them instead of refusing with `BACKLOG-GRADUATE-COUNT`'s duplicate-active branch, hand the agent the list of existing plans with their failures, and commit the agent's edits to those plans. | `executed:11wiv-nen26`, `executed:38tuz-foh82` |
| 09 | 78wah-suc91 | `.aw/records/plans/pending/20261004-gradcover-09-78wah-suc91-re-check-every-pending-orchestrator-and-send-the-failing-one.ipd.md` | Run `aw ipd coverage` over every pending orchestrator plan, record the answer in each plan, return each failing orchestrator and its children to `draft`, reopen its backlog item to `open`, and write the measured results into this plan's evidence so the per-Set fixes can be done by resumed graduation. Measures but never demotes this Set's own plans. | `executed:27kob-kox26`, `executed:38tuz-foh82` |
| 10 | 61faj-cof29 | `.aw/records/plans/pending/20261004-gradcover-10-61faj-cof29-refuse-aw-backlog-set-graduated-and-aw-specs-set-implementin.ipd.md` | Make `aw backlog set graduated` (both spellings) and `aw specs set implementing` refuse while any plan naming the source in `- From-Backlog:` / `- From-Spec:` is not ready, and add `check.graduation-incomplete` for the reverse drift, grandfathered by a stamped cutover. Ordered after Order 09 so the existing graduated items are reopened before the check would flag them. | `executed:78wah-suc91`, `executed:38tuz-foh82`, `executed:38zij-cin49` |
| 11 | 81qib-foj41 | `.aw/records/plans/pending/20261004-gradcover-11-81qib-foj41-state-the-orchestrator-coverage-rule-in-the-production-promp.ipd.md` | State the coverage rule where authors read it: both production prompts, the orchestrator skeleton's placeholders, the managed `AGENTS.md` block in `engine.py` and the installed `AGENTS.md`, and the `/plan-review` workflow. | `executed:38tuz-foh82`, `executed:58qop-muj91`, `executed:38zij-cin49`, `executed:61faj-cof29` |
| 12 | 82dag-feq78 | `.aw/records/plans/pending/20261004-gradcover-12-82dag-feq78-prove-end-to-end-that-a-graduation-yields-an-orchestrator-th.ipd.md` | The Set's final cross-child measurement: drive a real graduation of a fixture backlog item through the runner with a scripted host, then a review run and an orchestrate run over the result, proving both the refusal path and the success path end to end; own the cross-surface ONE PREDICATE parity check (its E-05); run the bare suite. | `executed:61faj-cof29`, `executed:81qib-foj41`, `executed:58qop-muj91`, `executed:11wiv-nen26`, `executed:27kob-kox26`, `executed:38tuz-foh82`, `executed:38zij-cin49`, `executed:24fod-sut42`, `executed:66zag-kat16` |
| 13 | 42tuz-wuf50 | `.aw/records/plans/pending/20261004-gradcover-13-42tuz-wuf50-stop-the-from-spec-nudge-for-a-plan-that-declares-no-spec-so.ipd.md` | Make `check.plan-spec-link-missing` treat a written `- From-Spec: none` / `-` and a declared edit of the cited spec as answers, so it fires only when the relationship is undeclared. Independent of every other child. | none |

## Completion criteria (the whole Set is done only when)

1. A production action that writes an orchestrator plan the shared review-readiness check rejects ends `fail-gate` with the source backlog item still `open` (or the source spec still `approved`), names each uncovered passage verbatim, and preserves its lane. Owner: `38zij-cin49` implements it, `82dag-feq78` measures it end to end.
2. After the bounded correction turns are spent, the item fails honestly rather than passing; when a correction succeeds, the source reaches `graduated` / `implementing` and a coverage pass matching the orchestrator's current text is recorded in the orchestrator plan itself, so the next run makes no probe call for it. Owner: `11wiv-nen26` implements it, `82dag-feq78` measures it.
3. `aw ipd set to-review`, `reviewed` and `approved` refuse an orchestrator plan whose children are missing, below `to-review`, failing lint, whose rows do not conform, or whose coverage record is absent, out of date or a fail, and each refusal line names the child or passage and the exact fix. Owner: `38tuz-foh82`.
4. `aw ipd lint --phase review-finalize` and `aw check plans` report the same orchestrator readiness findings as the setter, because all three call the one function. Owner: `24fod-sut42` implements it; `82dag-feq78` E-05 measures parity across every surface.
5. `aw backlog set graduated` and `aw specs set implementing` refuse while a plan naming the source is not ready, on both setter spellings, and `check.graduation-incomplete` reports an already-`graduated` item (graduated on or after its stamped cutover) whose plan has fallen back. Owner: `61faj-cof29`.
6. A `--action review` run over a queue containing orchestrator plans makes no coverage probe call and is not refused by the coverage gate; an orchestrate run still probes, and a retirement re-checks immediately before it happens. Owner: `58qop-muj91`.
7. Every refusal and every `aw runs` row the probe produces quotes the passage it judged uncovered, and work explicitly assigned to a child in the orchestrator's own child table is not reported as uncovered. Owner: `66zag-kat16`.
8. Every pending orchestrator plan in the repository carries a committed coverage record; each one that fails is `draft` with its backlog item `open`, including any that were `approved`, whose withdrawn approvals are named. Owner: `78wah-suc91`.
9. The production prompts, the orchestrator skeleton, the managed `AGENTS.md` block and `/plan-review` state the rule that every whole-Set obligation names the child that performs it. Owner: `81qib-foj41`.
10. The amendments to the five specs Order 01 edits are in place and each child cites the amended section it implements. Owner: `10sob-wiq40`.
11. `check.plan-spec-link-missing` stays silent for a plan declaring `- From-Spec: none` or editing the cited spec, and still fires when the link is undeclared. Owner: `42tuz-wuf50`.
12. Every backward plan status move requires a reason, warns, and records `APPROVAL WITHDRAWN` when it leaves `approved`; a second move on unchanged text is refused. Owner: `38tuz-foh82`.
13. The bare suite shows no new failing node id at any child boundary. Owner: each child for its own boundary; `82dag-feq78` for the final run.

## Cross-IPD validation

- ONE PREDICATE. After Order 05, Order 06, Order 04 and Order 10, every place that decides orchestrator readiness calls the single function Order 03 adds. Owner: `82dag-feq78` E-05/V-05, which drives each surface (`aw ipd set`, `aw ipd lint --phase review-finalize`, `aw check plans`, a production run, a retirement) against the SAME fixture orchestrator and asserts the same finding code and quote on each. This is checked by outcome, never by reading source.
- NO CHILD MAY DELETE AN ORCHESTRATOR'S CHECKLIST to make a check pass, and no remedy text added by any child may suggest it. `94van-duw76` R2 and R7 bind every message this Set adds.
- NO CHILD MAY WEAKEN THE CHECK AT RETIREMENT. Order 04 moves the probe's run-start call; it must ADD the retirement-time call in the same change, so there is no commit in which an orchestrate run retires an orchestrator without a check.
- THE COULD-NOT-ASK RULE IS PRESERVED EXACTLY WHERE IT EXISTS TODAY (`76hik-sih74` 2.5b, a run-time availability failure warns and proceeds), and Order 01 records the new and DIFFERENT rule for the setter and production paths (an unavailable probe leaves the plan or source where it is, because nothing has started and refusing costs nothing).
- DEMOTION IS LOUD AND CANNOT LOOP. After Order 05 every backward plan move requires a reason and warns, and Order 09's demotions use it; confirm by outcome that a promote, demote, promote sequence on unchanged text refuses the second promotion (Order 05 OQ-03).
- ORDER 05 PRECEDES ORDER 09, DECLARED. Order 09's demotions need the backward `aw ipd set draft --message` edge Order 05 adds; Order 09 declares `executed:38tuz-foh82` directly (Order 08 now also declares it, since its continue prompt uses the same edge). Likewise Order 12 asserts Order 04's behavior and declares `executed:58qop-muj91`.
- ORDER 09 NEVER DEMOTES THIS SET. This Set's own orchestrator and unexecuted children are pending while Order 09 runs; Order 09 measures them and stops and reports if `27zuw-hot45` is not ready, rather than returning a mid-execution Set to `draft`.
- ORDER 09 PRECEDES ORDER 10. Order 10 makes `check.graduation-incomplete` an `aw check` error; if it landed first, the 11 already-`graduated` items whose orchestrators fail would turn `aw check` red in CI before they were reopened.
- EACH CHILD RE-MEASURES ITS OWN SUITE BASELINE. No child trusts a baseline written at authoring.
- THIS SET BECOMES SUBJECT TO ITS OWN GATE MID-EXECUTION. From the moment Order 03 (`24fod-sut42`) lands, this orchestrator is a pending `Kind: orchestrator` plan with no coverage record, so `check.orchestrator-not-review-ready` reports it, and if it is `approved` a NEW run (a resume or a second `aw oc run gradcover`) is refused whole at freeze time by `IPD-S408` at `pre-execution` (`runner_shared.enforce_freeze_time_refusal` lints approved IPDs at that checkpoint). That refusal is loud and names its own remedy, `aw ipd coverage 27zuw-hot45`, an ordinary operator act and not work of this plan; Order 09 (`78wah-suc91`) records this plan's answer durably; and the retirement-time re-check (Order 04, `58qop-muj91`) asks if no current record exists. A run already in progress is unaffected, because the freeze gate runs once at run start.

## Deferred / out of scope (with reason)

- THE `C-*` REQUIREMENT IDS WITH `Owner:` / `Covers:` FIELDS discussed with the maintainer 2026-10-04, which would make coverage a deterministic two-sided check. Deferred deliberately: it changes the IPD format, it overlaps the record-model redesign the maintainer asked to discuss next, and Order 02's named-owner rule plus Order 03's shared check close the false refusals and the missing gate without a format change.
  - Carrier-Declined: maintainer sequencing on 2026-10-04 ("address the issue with uncovered children being generated when graduating ... THEN let's talk about re-architecting"); to be reconsidered in that design discussion
- THE RECORD-MODEL REDESIGN (base record object, `Plan` / `PlanSet` classes, one parser) and whether it ships as a fork or a separate command set. Out of scope by the maintainer's explicit ordering.
  - Carrier-Declined: maintainer ordering on 2026-10-04; the next conversation, not this Set
- FIXING EACH OF THE 13 REFUSED ORCHESTRATORS' CONTENT. Order 09 measures and reopens them; the actual per-Set fix (a new child, or an owner sentence) is done by re-running graduation on each reopened backlog item after this Set lands, which Order 08 makes possible. Writing 13 Set-specific fixes inside this Set would be 13 unrelated scopes.
  - Carrier-Declined: each reopened backlog item carries its own fix through a resumed graduation; Order 09 records which ones
- A GENERAL DETECTOR THAT DEMOTES ANY APPROVED PLAN WHOSE SPEC, SCOPE, DEPENDENCIES OR CITED CODE CHANGED MATERIALLY SINCE APPROVAL. The maintainer ruled on 2026-10-04 that such a plan MUST be demoted loudly. This Set makes that demotion legal, loud and loop-free (Orders 01 and 05) and applies it to orchestrators that fail readiness (Order 09); detecting material change for ANY plan is a separate mechanism (what counts as material, which inputs to fingerprint at approval) with its own design questions.
  - Carrier-Declined: to be specified separately at the maintainer's direction; this Set supplies the legal, loud, loop-free demotion it will use

## Scope check

- Over-scope: none. This plan's `- Scope-Paths:` lists only the thirteen child plan files it sequences. It declares no source file, no test file and no spec, because it changes none.
- Under-scope: nothing is parked on this plan. The end-to-end measurement is Order 12, the existing-corpus re-check is Order 09, and the spec amendments are Order 01. The checklist contains only typed child-tracking rows.
- IF A REVIEWER FINDS UNCOVERED WORK, the remedy is to ADD A CHILD and a row to the table, not to add an item here and not to delete the checklist.

## Required tests / validation

This plan runs no tests of its own and ships no code. Each child validates itself with pasted evidence. The Set-level proof is Order 12 (`82dag-feq78`): a scripted-host graduation driven through the real runner showing the refusal path, the correction path and the success path, followed by a review run and an orchestrate run over the produced Set, and a bare `python3 -m pytest` with its `N passed` line reconciled against a baseline that child measures itself.

## Open questions

### OQ-01: Should the Set be thirteen children, or fewer?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED: thirteen (Order 13 was added 2026-10-04 at the maintainer's request). Each child touches one surface that can be reviewed and reverted alone: the specs (01), the probe's prompt and parser (02), a new shared function and verb (03), the run-start gate (04), the plan setter and scaffold (05), the production verifier (06), the correction loop (07), duplicate detection (08), a records-only sweep (09), the backlog and spec setters (10), authoring text (11), the end-to-end proof (12), and the `From-Spec` nudge (13). Merging 02 and 03 was considered and rejected because 02 changes a cached model contract (every verdict digest moves) while 03 adds new code paths; reviewing them together hides which change caused a regression.

### OQ-02: Should production failure leave the lane's plans on `main` as drafts, or keep them only in the preserved lane?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED from repository evidence: KEEP THEM IN THE PRESERVED LANE, which is what the shipped production path already does on any finding (`lane_containment.record_lane_preserved` is called and nothing integrates), and what `76hik-sih74` 4.9 specifies ("FAIL ITEM after containment"). Order 08 makes a later production action find and continue that work. Integrating drafts onto `main` on failure would be a new behavior with no spec authority and would put unreviewed text into tracked history.

### OQ-03: Condition 4 (a recorded coverage verdict) is machine-local, so how should the model-free consumers treat a missing verdict?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Finding: PR-006
- Resolution or deferral rationale: RESOLVED 2026-10-04 by the maintainer, in session: STORE THE ANSWER IN THE PLAN ITSELF, so it is no longer machine-local. Specified in `76hik-sih74` 2.5e (Order 01 `10sob-wiq40`), implemented by Order 02 `66zag-kat16` (`coverage_record`, the probe reading and writing the record, the cache retired) and Order 03 `24fod-sut42` (`IPD-M112`, which refuses a hand-written or incomplete record). Because every clone and CI read the same record, an absent or out-of-date record is an error in `aw ipd lint` and `aw check` without any CI or freeze-gate breakage. The fingerprint is stored beside the answer so an edit after a pass is reported as "plan changed since the check" instead of being silently trusted.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `grep -m1 -n '^- Status:' <10sob-wiq40 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `grep -m1 -n '^- Status:' <66zag-kat16 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `grep -m1 -n '^- Status:' <24fod-sut42 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `grep -m1 -n '^- Status:' <58qop-muj91 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `grep -m1 -n '^- Status:' <38tuz-foh82 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `grep -m1 -n '^- Status:' <38zij-cin49 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `grep -m1 -n '^- Status:' <11wiv-nen26 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `grep -m1 -n '^- Status:' <27kob-kox26 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste `grep -m1 -n '^- Status:' <78wah-suc91 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: paste `grep -m1 -n '^- Status:' <61faj-cof29 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: paste `grep -m1 -n '^- Status:' <81qib-foj41 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: paste `grep -m1 -n '^- Status:' <82dag-feq78 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: paste `grep -m1 -n '^- Status:' <42tuz-wuf50 plan path>` showing `- Status: executed`, and the path showing it under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: The orchestrator carries 13 typed child-tracking rows, one per child, which is within the 18-leaf threshold but exceeds the usual Set width; every row is a status confirmation and none carries work. The breadth reflects twelve independently reviewable surfaces, not one large change, and splitting the Set into two Sets would sever the Order 09 before Order 10 ordering that keeps `aw check` green.

This plan requires explicit human approval before execution. It performs no work itself: under `aw oc run` / `aw agy run` the runner retires it once every child is `executed`; run by hand, the executor confirms each child in order and stops at the first that did not reach `executed`. The terminal transition is owned by the runner under a runner and by `aw ipd finalize` by hand; never hand-edit `- Status: executed` and never `git mv` it. Every `V-*` above demands the ACTUAL pasted command output, never a paraphrase. A hand executor commits only this plan's file through `aw commit <this plan> -- <path>`, and never pushes.

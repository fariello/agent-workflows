---
id: 40von-vez38
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40von-vez38.jsonl; use `aw show 40von-vez38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Detect and surface orchestrator-only work that the runner would retire unverified

## Concern

The runner retires an Order-0 orchestrator once every child is `executed`, deliberately omitting the pre-transition E/V checkpoint (`ipd_lifecycle.ROLLUP_OMITTED_GATES['pre-transition-ev-checkpoint']`) on the premise that the parent's items are "performed by NOBODY" (`ipd_lifecycle.py:1825`). When a parent carries work no child covers, that premise is false and the work is marked complete having never been performed OR verified. THE SCALE, RE-COUNTED AT ROUND 2 (2026-09-08, HEAD `d2e76917`): ALL 48 plans carrying `- Kind: orchestrator` carry checklist items, i.e. 100 percent, not the 35 percent that "46 of 130" suggests. Round 1 measured 46 of 47 at `b8acf979`; both the population and the ratio grew within one day, and the ratio has only ever moved toward 100 percent. The 130-ish denominator (132 at round 2) is the filename-`-00-` population, most of which are pre-`Kind` legacy plans carrying ZERO E-items, so they dilute a ratio they are not members of. This matters to sizing in one direction only: the probe will run against essentially every orchestrator it meets, so its FALSE-POSITIVE rate, not its coverage, is the dominant cost. DO NOT TRUST THESE NUMBERS AT EXECUTION TIME; re-count them, because the corpus demonstrably moves and CID-2's fixture already went stale once. The premise was never enforced, never in the IPD spec, never in AGENTS.md, and unchecked anywhere. Durable-fix ticket: backlog `66gec-bod12` (`open`), which named this Set's shape as its options (c) and (d).

## Scope

Three children: the SURFACING gap (01), the CACHE (02), the PROBE and its gate (03). IN: making a refusal reason and its remedy reach both `aw oc|agy run`'s summary and `aw runs`; a digest-keyed verdict cache; a bounded pre-run probe over queued orchestrators with an interactive prompt, a non-interactive failure, and an override. OUT: any `ipd_lint` rule (see the Rejected shapes below), any change to what the rollup transition itself does, and the retirement predicate (`95mon-hep29` owns it).

## Goal

Stop a Set from being reported complete while work parked on its orchestrator was never performed or verified, and make every refusal this adds tell the reader WHAT to do about it. Detection is semantic, so it is an LLM probe rather than a pattern match; the probe is cached so an unmodified orchestrator is never re-probed.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

THIS PARENT CARRIES ORCHESTRATION AND NOTHING BEYOND IT, which is NOT the same as carrying no items, and the difference is the rule this Set exists to enforce. `AGENTS.md` states that an Order-0 orchestrator SHOULD carry a checklist of its children, because most Sets are executed by a human telling an agent "execute `<setid>`" with no runner involved, and that checklist is what makes such an execution ordered and complete; deleting it causes exactly the lost work the rule protects against. An earlier revision of this plan declared no `E-*` items at all and described that as compliance. It was not: it was the destructive reading of the rule, applied to the plan whose job is to prevent that reading. E-01 below is orchestration (the runner performs the sequencing itself, which is precisely why the rollup may skip its checkpoint honestly). What must NOT appear here is work no child covers: a deliverable, a baseline established before any child runs, or a records reconciliation afterwards. If such a step is needed, ADD A CHILD.

### Task group 1: sequence the Set

- [ ] E-01 CONFIRM 47sav-zer94 REACHED executed
  - Depends on: none
  - Expected outcome: 47sav-zer94 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 01 surfaces per-item refusal reason and remedy in run summary and aw runs.

- [ ] E-02 CONFIRM 69qiw-huk95 REACHED executed
  - Depends on: none
  - Expected outcome: 69qiw-huk95 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 02 caches orchestrator probe verdict against content digest.

- [ ] E-03 CONFIRM 53heq-pic48 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: 53heq-pic48 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 03 probes queued orchestrators for uncovered work before run starts.

## Child IPDs, sequence, and dependencies

All three children are AUTHORED and `aw ipd lint` conforming. There are NO placeholder rows: an orchestrator whose table declares a row resolving to no plan refuses retirement (`unauthored-child-rows`).

| Order | Id | Child plan | Depends on |
| --- | --- | --- | --- |
| 01 | 47sav-zer94 | Surface a per-item refusal reason and its remedy in the run summary and `aw runs` | none |
| 02 | 69qiw-huk95 | Cache an orchestrator probe verdict against a content digest that ignores execution state | none |
| 03 | 53heq-pic48 | Probe every queued orchestrator for uncovered work before the run starts in earnest | executed:47sav-zer94, executed:69qiw-huk95 |

Order 01 is first and independent because it is a DEFECT TODAY, with or without this Set: the summary's diagnostics block reports only a hardcoded allowlist of statuses, so any new refusal kind is invisible. Shipping the probe before the surfacing would produce a gate whose refusals nobody sees.

Order 02 is independent of 01 and could run in parallel; it is sequenced second only because 03 needs both.

THE 01-BEFORE-03 RATIONALE PRESUMES A DURABLE REFUSAL, so it is only sound under criterion 3 below. Child 01's surfacing reads run state; a refusal recorded nowhere is invisible to it no matter what order the children land in. See F-7.

## Completion criteria (the whole Set is done only when)

1. A run whose queue contains an orchestrator carrying work no child covers REFUSES (non-interactive) or PROMPTS (interactive) before spending an agent turn, creating a lane worktree, or opening a session for that Set.
2. The refusal names the orchestrator, states that the uncovered work belongs in a child, and tells the reader to ADD A CHILD rather than delete the items.
3. That reason is DURABLE: it is visible in BOTH `aw oc|agy run`'s end-of-run summary and in `aw runs`, not only in stdout at the moment it happened. This CONSTRAINS WHERE THE GATE MAY BE SITED and is not merely a rendering requirement. Today's pre-queue gates refuse BEFORE the run directory exists (`oc_runipd.initialize_run` raises at `:2791` and `:2871`, while `run_dir.mkdir` is at `:2880`), so their refusals are stdout-only and `aw runs` has nothing to read. The probe must therefore refuse at a point where a durable record EXISTS, recording the refusal against the item exactly as the draft-admission and mixed-type verdicts are recorded into state (`oc_runipd.py:3054-3075`). Criterion 1 still holds: no agent turn, no worktree and no session, which is what "costs nothing" has to mean here. Resolved decision D-1 of this review; child 03's E-04 as currently written says the opposite ("a refusal creates no run directory") and must be corrected at its own review.
4. Re-running against an UNMODIFIED orchestrator spends no probe tokens, and modifying the orchestrator's requirement text DOES re-probe.
5. Ticking a checkbox, filling evidence, or appending workflow history does NOT re-probe (the `91dud-zak19` trap).
6. An override flag exists for a maintainer who accepts the risk deliberately, and using it is recorded.
7. The probe's verdict is correct PER ITEM, not per plan, demonstrated against the measured live corpus in CID-2. A probe that clears an orchestrator because most of its items are orchestration has failed, and so has one that flags an orchestration item.

## Cross-IPD validation

- CID-1: `ipd_lint.py` still contains ZERO occurrences of "orchestrator" after all three children, so `95mon-hep29` R-5's chosen shape is intact (`tests/test_orchestrator_retirement.py::TheRejectedShapeWasNotTaken` must pass unmodified).
- CID-2: THE PROBE IS CORRECT PER ITEM AGAINST THE MEASURED LIVE CORPUS, and this fixture replaces an earlier CID-2 that would have pinned the probe to a false negative. RE-CLASSIFIED AT ROUND 2 (2026-09-08, HEAD `d2e76917`) over the SEVEN pending `Kind: orchestrator` plans carrying items, up from five; round 1's list had two gaps, one of them a member of the hazard class it was built to pin.
  MUST BE FLAGGED (parent-only work no child covers): `25fuk-xir76` E-01 (produce the inventory research artifact, a deliverable), E-02 (establish the characterization baseline BEFORE any child runs, which writes tests), and **E-03 (verify the whole Set after the children execute: single-implementation checks, class (c)/(d) reconciliation, and a no-behavior-change claim). E-03 WAS MISSING FROM ROUND 1's FIXTURE and is the single clearest instance of the hazard in the corpus, because it is a whole-Set VERIFICATION parked on a parent, which is precisely the item class `37sah-piw87` demonstrated being discharged unperformed and unverified.** `10rub-kiy41` E-02 (run the whole-Set spec verification and write a walkthrough record) and E-03 (reconcile the records the Set closes, setting a backlog item `done`); `60vaf-qeb84` E-02 (run the repo-wide suite and leak sanitization); `17yar-jow69` E-02 (perform the final CID-1..CID-8 cross-IPD audit).
  MUST NOT BE FLAGGED (orchestration): `17yar-jow69` E-01, `10rub-kiy41` E-01, `60vaf-qeb84` E-01, `73rur-yux63` E-01 and E-02, this plan's own E-01, and **`97kar-sop54` E-01 (the `runanalytics` orchestrator, authored 2026-09-08 and therefore ABSENT from round 1's fixture; its single item is pure ten-child sequencing and it explicitly forbids the parent performing a child's work).**
  `73rur-yux63` and `97kar-sop54` are the only orchestration-only members. `73rur-yux63` is so only because a maintainer ruling on its OQ-04 already moved its verification into child `85zop-yaj88`, which is the very remedy this Set's refusal must recommend.
  THE FIXTURE IS A SNAPSHOT OF A MOVING CORPUS, and round 2 proves it moves: two members changed in one day. So child 03 MUST RE-CLASSIFY at execution time rather than hardcoding these ids, and its test must pin the CLASSIFICATION RULE against a frozen copy of the corpus (or synthetic fixtures of each shape) instead of asserting against live plan files, or the test will rot exactly as this list did. Pinning to live files is also what broke `test_orchestrator_retirement.py::RealRepositorySets` (the one baseline failure below, caused by a plan's status changing under it), so the precedent for the wrong choice is already in the tree.
  NO orchestrator may be EDITED by this Set to make the fixture pass: a Set that "fixes" the problem by deleting orchestration checklists has failed.
- CID-3: both hosts share one definition of every symbol this Set adds, asserted by object identity rather than by grep (the anti-re-fork discipline from `86vog-wib51`/`46fix-faq80`). ONE CARVE-OUT, measured rather than assumed: HOST-PARAMETERIZED TEXT is legitimately not one object. `DEPENDENCY_BLOCK_RECOVERY_HINT` is defined separately in each runner (`oc_runipd.py:345`, `agy_runipd.py:399`) and the two strings differ by design, because each names its own host's recovery command; a probe REMEDY naming a `resume` invocation is the same shape. So the rule is that the FUNCTION composing a message is one shared object taking the host as an argument; it is NOT that every resulting string is identical. A child that satisfies CID-3 by emitting one remedy naming the wrong host has failed it.
- CID-4: the full suite's failing NODE IDS are unchanged from the executing worktree's own baseline, except for tests this Set adds. Measure the baseline in the executing worktree; do NOT trust the numbers in this plan, which were true only at review time.
- CID-5: THE REFUSAL SURVIVES THE REFUSAL. Paste `aw runs` output for a run that the probe refused, read AFTER the process exited, showing the reason and the remedy. This is the check that criterion 3 was honored rather than asserted; a refusal that exists only in the terminal scrollback fails it even if the wording is perfect.
- CID-6: the spec amendment child 03 owes is DECLARED where the runner can announce it. Child 03's `Scope-Paths` must list the `.spec.md` file it amends; as authored it lists none while its own E-06 and spec-sync section require the declaration. Paste the pre-run spec-impact announcement naming the file.

## Project conventions discovered (Step 0)

- The parent's checklist is LOAD-BEARING and must not be deleted. Most Sets are executed by a human telling an agent "execute `<setid>`" with no runner involved, and the parent's list of children is what makes that complete and ordered. So the rule is NOT "a parent has no checklist"; it is "a parent's checklist is its orchestration and nothing beyond it". A blunt no-items rule was built and REVERTED on 2026-09-07 for exactly this reason.
- Wording decides behavior. A gate that says "an orchestrator cannot have executions" invites the agent to DELETE the items, destroying the orchestration checklist. Every message this Set adds must name the destination: the work belongs in a child, so ADD A CHILD.
- There is a proven digest precedent, including the trap. `ipd_lifecycle.plan_content_digest` hashes whole bytes; `frozen_region_digest` exists BECAUSE that was wrong (backlog `91dud-zak19`: a conforming executor must tick boxes, fill evidence, and append history, so a byte digest went stale on every correct execution). Child 02 must key on requirement text, not bytes.
- `aw ipd lint` must stay Kind-unaware. Spec `95mon-hep29` R-5 chose shape (b) and rejected the linter route; `tests/test_orchestrator_retirement.py::TheRejectedShapeWasNotTaken` asserts `ipd_lint.py` contains zero occurrences of "orchestrator".
- THE SUITE BASELINE, RE-MEASURED AT ROUND 2 AND STILL THE SAME SHAPE. Measured bare (`python3 -m pytest`) at HEAD `d2e76917`: `1 failed, 5648 passed, 3 skipped, 2 xfailed in 81.04s`. Round 1 recorded `1 failed, 5632 passed, 3 skipped, 2 xfailed` at `b8acf979`, so the pass TOTAL moved by 16 in one day while the failure set did not change at all, which is the whole argument for comparing node ids rather than totals. `tests/test_run_viewer.py` is still `46 passed` on its own, so the long-ago claim of "~14 known `test_run_viewer` failures from the `75cuj-jun21` live-repo fixture" remains FALSE; an executor trusting it would dismiss real failures as known. The ONE failure is still `tests/test_orchestrator_retirement.py::RealRepositorySets::test_runprofile_refuses_for_R2_and_NOT_for_unauthored_rows`, which asserts `{"82zeg-mic81": "reviewed"}` while `82zeg-mic81` reads `- Status: approved`: a test coupled to this live repository's mutable plan statuses, not a defect this Set introduces. It sits in the SAME module CID-1 depends on, so do not read a red `test_orchestrator_retirement.py` as evidence about `TheRejectedShapeWasNotTaken`, which was run in isolation at round 2 and is `3 passed`. TREAT THAT FAILURE AS A WARNING ABOUT THIS SET'S OWN TESTS, not just as noise: it is a test pinned to live plan statuses, which is exactly the mistake CID-2 now forbids child 03 from repeating. Re-measure in the executing worktree and compare failing NODE IDS, never totals.
- Suite bare (`python3 -m pytest`); prefer an isolated worktree.
- `aw check plans` REPORTS `check.lifecycle-transition-invalid` FOR THIS PLAN, AND IT IS A CHECKER GAP RATHER THAN A DEFECT HERE. Do not "fix" it by editing the history. The recorded stream is `draft -> to-review -> reviewed -> to-review -> reviewed`, and the `reviewed -> to-review` step is a REAL, deliberate maintainer act (commit `df26ff6e`, "chore(plans): set status to-review", performed via `aw set`) that sent a reviewed plan back for another critique round. `ipd_lifecycle.validate_transition` treats any rank decrease as a backwards transition and `check_lifecycle_transitions` only exempts targets off the forward sequence (`_status_rank < 0`), so a legitimate re-review demotion has no representation and is reported invalid. The flag pre-dates this review round (verified by re-running the checker against the pre-edit tree). Rewriting or deleting that line to silence the checker would erase evidence of a maintainer decision and forge a cleaner history than the one that happened; the honest options are to leave it or to fix the predicate, and the predicate is not in this Set's scope (`95mon-hep29` and the check engine own it). Worth a separate backlog item.

## Findings

| Id | Severity | Location (HEAD 2026-09-07) | Finding | Evidence |
| --- | --- | --- | --- | --- |
| F-1 | HIGH | `render_stream.py:2152-2178` (re-measured at round 2; was `:2124-2150`) | The summary's diagnostics block keys on a hardcoded status allowlist (`dependency-blocked`, `failed-safely`, `integration-blocked`, `merge-conflict`, `interrupted`). A new refusal reason produces NO diagnostic line. RE-VERIFIED UNCHANGED IN SUBSTANCE at round 2: the allowlist is still exactly those five and still has no default branch. (NOTE 2026-09-21, `22yeh-vuq95`: these statuses were RENAMED - `integration-blocked` -> `merge-needs-human`, `merge-conflict` -> `merge-refused` - and the allowlists now carry BOTH spellings so durable run directories still render; expect to see four entries where this text names two.) | source re-read at round 2; the block sits inside `render_run_summary_table` (now `:1656-2180`, was `:1628-2152`) |
| F-2 | HIGH | `run_viewer.py:1497` | `aw runs`' `Issue` column is computed only from `missing_entirely`/`location_mismatch`/`status_mismatch`, all about a plan being in the wrong directory. A semantic refusal sets none, so the column reads `no`. | source read |
| F-3 | HIGH | both surfaces | Neither carries a REMEDY field. They report what happened, never what to do, so advice has nowhere to go. | source read |
| F-4 | HIGH | corpus | RE-COUNTED AT ROUND 2 (2026-09-08, HEAD `d2e76917`): ALL 48 plans carrying `- Kind: orchestrator` carry checklist items, i.e. 100 percent, up from 47/46 at round 1. The "46 of 130" framing was and remains a diluted ratio: the denominator is the filename-`-00-` population (now 132), and the surplus are pre-`Kind` legacy plans with ZERO E-items, so they dilute a ratio they are not members of. THE DIRECTION OF DRIFT IS THE POINT, and it is why this figure must be re-measured at execution rather than read here: the population grows as Sets are authored, and the ratio has only ever moved toward 100 percent, which confirms the probe's FALSE-POSITIVE rate rather than its coverage is the dominant cost. On the LIVE pending ones the items split into legitimate orchestration and parent-only work, and only the second is the hazard; the per-item split is enumerated in CID-2, which round 2 also had to extend. | re-counted at round 2 by parsing `- Kind:` and `- [ ] E-` across `.aw/records/plans/**`: 48 of 48; filename-`-00-` population 132 |
| F-5 | MED | `ipd_lifecycle.py:457,461` | The naive whole-file digest is a known dead end (`91dud-zak19`), so the cache key must exclude execution state, checkbox marks, and history. | docstring records the measured failure |
| F-6 | MED | probe design | A false "no work here" verdict is worse than no probe, because it launders a bad state with apparent authority. The prompt must be biased toward suspicion. | design reasoning, to be validated in child 03 |
| F-7 | BLOCKER | `oc_runipd.py:2833` (draft gate), `:2913` (mixed-type gate), `:2926` (run-dir creation), `:3095`/`:3112` (durable verdict events). ALL FOUR RE-MEASURED AT ROUND 2; the round-1 citations `:2791`/`:2871`/`:2880`/`:3054-3075` have DRIFTED and must not be trusted. | DURABILITY CONSTRAINS SITING, and the two were in contradiction. `initialize_run` invokes the draft-admission gate (`:2833`) and the mixed-type gate (`:2913`) BEFORE it creates the run directory (`:2926`), so a pre-queue refusal leaves NOTHING for `aw runs` or the end-of-run summary to read; the durable verdict records those gates do keep are written afterward, at `:3095` and `:3112`. So criterion 3 (durable in both surfaces) and child 03's E-04 (`a refusal creates no run directory`) could not both hold, and the 01-before-03 sequencing rationale silently assumed the first. Resolved as D-1 toward durability, on this plan's own recorded intent ("not only in stdout at the moment it happened"). THE ORDERING IS UNCHANGED AT ROUND 2, so the finding stands; only the coordinates moved. Note the module carries a comment at `:2770-2773` stating the ordering is DELIBERATE (no durable write may precede a refusal), so child 03 is changing a documented invariant and must say so rather than appear to fix an oversight. | source re-read at round 2: both gate call sites and the run-dir creation line compared directly |
| F-8 | HIGH | `.aw/records/plans/pending/` | THE FIRST LIVE EFFECT OF THIS SET IS TO BLOCK FOUR APPROVED SETS. `25fuk-xir76`, `10rub-kiy41`, `60vaf-qeb84` and `17yar-jow69` all carry `- Status: approved` and all carry parent-only work per CID-2, so the day child 03 lands, each refuses or prompts on every run that queues it, and the documented remedy is authoring four new children. The plan deferred "backfilling the 46" but never stated this bounded, immediate, four-item blast radius. RE-VERIFIED AT ROUND 2: all four still read `- Status: approved` and all four still carry the same uncovered items, so OQ-02's resolution (clear them FIRST) is UNMET and child 03's precondition is unsatisfied today. This is now stated as a hard precondition in the gate rather than left implicit in a resolved question. | `- Status:` re-read from each of the seven pending orchestrators at round 2; per-item classification in CID-2 |
| F-11 | HIGH | this plan's gate (round 1 text) | THE GATE ASSERTED ITS OWN BLOCKER WRONGLY, in the direction that wastes a maintainer's time. It said execution "IS BLOCKED ON OQ-02" and that "OQ-02 is `Blocking: yes`, so the pre-execution checkpoint refuses while it is open", while OQ-02's own record carries `- Blocking: no` and `- Status: resolved` with a recorded 2026-09-07 maintainer ruling. Measured: `plan_readiness.has_unresolved_blocking_question` returns False and `approval_refusals` names ONLY the stale `- Readiness: no-go`, so no gate reads that sentence and a reader would have waited for an answer that already exists. The REAL constraint is a sequencing precondition (child 03 after the four are cleared) that no code can express. | `plan_readiness.has_unresolved_blocking_question` and `approval_refusals` called on this plan at round 2; OQ-02's own `- Blocking:`/`- Status:` lines read |
| F-9 | MED | `oc_runipd.py:345`, `agy_runipd.py:400` (the agy line was `:399` at round 1) | An absolute one-shared-object rule is refuted in this exact area: `DEPENDENCY_BLOCK_RECOVERY_HINT` is deliberately per-host, differing only in the recovery command it names, and a probe remedy is that same shape. CID-3 needed the carve-out or it would have forced a remedy naming the wrong host. RE-VERIFIED at round 2: both definitions still exist, one per runner. | identity check: the two constants compare unequal and are not the same object |
| F-10 | HIGH | suite baseline | The plan's baseline convention was stale and would mislead in both directions: `test_run_viewer` is 46 passed / 0 failed (not ~14 known failures), and the one real failure is a live-repo status coupling in `test_orchestrator_retirement.py`, the module CID-1 reads. | `python3 -m pytest` bare at HEAD `b8acf979`: `1 failed, 5632 passed, 3 skipped, 2 xfailed`; `python3 -m pytest tests/test_run_viewer.py`: `46 passed` |

## Proposed changes (ordered, validatable)

1. `47sav-zer94` makes refusals visible and actionable in both surfaces, fixing F-1/F-2/F-3 as standalone defects.
2. `69qiw-huk95` adds the digest-keyed verdict store, so 03 can be cheap without being stale.
3. `53heq-pic48` adds the probe and its gate, consuming both, sited per criterion 3 so its refusals are durable.

## Deferred / out of scope (with reason)

- Any `ipd_lint` rule. REJECTED SHAPE, recorded so it is not retried: a syntactic rule cannot separate legitimate orchestration from parent-only work, and its false positives push an agent to DELETE the orchestration checklist, which is the lost-work failure this Set exists to prevent. It also collides with `95mon-hep29` R-5's chosen shape.
- Requiring a parent to POSITIVELY assert it holds no work. Considered and deferred by the maintainer 2026-09-07: it would need backfilling across every existing orchestrator, and an un-backfilled parent would be indistinguishable from an unsafe one, which is the same trade-off `95mon-hep29` OQ-2 already rejected.
- Changing the rollup transition or the retirement predicate: `95mon-hep29` owns both.
- Backfilling the 46 existing orchestrators: this Set makes the problem visible and refusable; triaging historical plans is separate work. NOT DEFERRED, and distinguished deliberately from that backfill: the FOUR approved orchestrators of F-8 are the live blast radius, and what to do about them is OQ-02.
- Correcting the "46 of 130" figure in the generated `AGENTS.md` managed block (`engine.py:1349`). This plan declares `Scope-Paths: none` and must not edit it. Child 03's E-06 already edits that block via `engine.py`, so the corrected denominator belongs in that edit rather than in a separate change. USE A RE-COUNT, NOT A COPY: round 2 measured 48 of 48 `Kind: orchestrator` plans carrying items (round 1 said 46 of 47), so child 03 must count at execution time and phrase the block so it does not rot again, e.g. by stating the invariant (essentially every orchestrator carries items, so false positives dominate) rather than a frozen pair of integers.

Note on `Scope-Paths: none`, kept deliberately rather than changed at round 2. It is CORRECT for the runner-retired path and misleading for a hand-finalized one, and the difference is worth knowing before someone "fixes" it. Verified: `_scope_match` matches `none` against nothing, so this plan's own lifecycle move is a declared-but-unmodified path and `aw ipd finalize` would demand a `--scope-ack none`. That never happens on the intended path, because the rollup omits scope reconciliation entirely (`ipd_lifecycle.ROLLUP_OMITTED_GATES['scope-delta-reconciliation']`: no begin receipt means no frozen base, hence no delta) and instead VERIFIES via `_assert_rollup_touched_only_owned_paths` that only lifecycle artifacts changed, which is a stronger check than the declaration. So `none` is the honest declaration for a parent that edits nothing, and anyone who finalizes this plan BY HAND should expect to pass `--scope-ack none` rather than treat it as a defect.

## Scope check

- Over-scope: none.
- Under-scope: the prose-work hole is only CLOSED for orchestrators in a run's queue. A Set executed by a bare agent with no runner never reaches the probe, and this Set does not claim otherwise. Also under-scope by decision rather than oversight: authoring the children that would clear the four approved orchestrators of F-8. This Set makes them refusable; clearing them is the work OQ-02 asks the maintainer to schedule.

## Required tests / validation

Each child carries its own. Set-level: after all three, a run over a Set whose orchestrator carries uncovered work must refuse (or prompt) BEFORE spending an agent turn, name the offending orchestrator, tell the reader to add a child, and have that reason readable in both the summary and `aw runs` AFTER the process exits (CID-5). Baselines are measured in the executing worktree, comparing failing node ids, never the totals recorded in this plan.

## Spec / documentation sync

The AGENTS.md paragraph stating the corrected rule (parent keeps its orchestration checklist; parent-only work goes in a NEW child) is already generated from `engine.py`.

THE SPEC AMENDMENT IS OWED AND ITS TARGET IS NAMED HERE, because "amend the spec that governs the run gates" is not a resolvable instruction. The controlling spec is `95mon-hep29` (`- Status: approved`, runner orchestrator retirement), whose R-5 resolution CREATED the omission this Set compensates for: a compensating control that is not recorded in the spec that authorized the omission leaves the spec still asserting an unguarded premise. If the gate is additionally specified as a run gate, `76hik-sih74` Section 2.5/2.5a is where the sibling admission gates live and is the second candidate. Child 03 owns the amendment and must list the chosen file in its own `Scope-Paths` so the pre-run spec-impact announcement names it; CID-6 checks that it did. Backlog `66gec-bod12` is the ticket this Set graduates from and should move to `graduated` when the Set is approved, not to `done`, since the code will not yet be written.

## Open questions

### OQ-01: Is a `CONTAINS EXECUTIONS` verdict cached, or only a pass?

- Blocking: no
- Status: resolved
- Owner: child 02 (`69qiw-huk95`) executor
- Resolution or deferral rationale: RESOLVED HERE AS A DUPLICATE, not as a design answer. The question is child 02's, is recorded verbatim as its own OQ-01, and is decided by its E-04 from the real digest function. Keeping a second copy on a plan that no agent executes means one copy goes stale and neither owner is accountable, which is the same class of defect as parking work on a parent. Read the live version in `69qiw-huk95`; the substance (caching a pass is the money saver; caching a fail is probably safe because a genuine fix edits the E-item text and self-invalidates the digest, but must be CONFIRMED on the implemented digest rather than assumed) is unchanged.

### OQ-02: What happens to the four APPROVED orchestrators this gate will immediately block?

- Blocking: no
- Status: resolved
- Owner: none
- Finding: PR-005
- Resolution or deferral rationale: RESOLVED 2026-09-07 by the maintainer: option (b), CLEAR FIRST. Author the missing children for `25fuk-xir76`, `10rub-kiy41`, `60vaf-qeb84` and `17yar-jow69` BEFORE child 03 lands, so the gate arrives on a clean corpus and its first firing is a real defect rather than known debt. The allowlist option (c) was REJECTED for the reason the review named: an allowlist is a place entries go and never leave, and an operator who meets the same prompt four times learns to reach for the override, which is how a gate stops protecting anything. CONSEQUENCE ACCEPTED DELIBERATELY: this Set's delivery now depends on four child plans belonging to OTHER Sets, each needing its own authoring, review and approval. Those four are NOT in this Set's scope and must not be authored by it. Child 03 MUST NOT execute until all four are authored and their parents no longer carry uncovered work.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste `47sav-zer94`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `69qiw-huk95`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `53heq-pic48`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`. Paste git log --oneline over plans tree showing 53heq-pic48 last, and git diff --stat showing no files touched under agent_workflows/.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

CORRECTED AT ROUND 2, BECAUSE THIS PARAGRAPH CONTRADICTED THE PLAN'S OWN RECORD AND WOULD HAVE MISLED BOTH A HUMAN AND THE GATE. It read "EXECUTION IS BLOCKED ON OQ-02 ... OQ-02 is `Blocking: yes`, so the pre-execution checkpoint refuses while it is open". OQ-02 is NOT open and NOT blocking: the maintainer resolved it on 2026-09-07 (option (b), clear first) and its own record carries `- Blocking: no` and `- Status: resolved`. Measured at review: `plan_readiness.has_unresolved_blocking_question` returns False, so the pre-execution checkpoint does NOT refuse on it and no gate anywhere reads this sentence. Believing it would have left a reader waiting for a maintainer answer that already exists.

WHAT ACTUALLY GATES THIS PLAN, stated so the real constraint is not lost with the false one. TWO things, and only the second is a refusal:

1. A SEQUENCING PRECONDITION inherited from OQ-02's resolution, which is a scheduling obligation rather than a status: CHILD 03 (`53heq-pic48`) MUST NOT EXECUTE until the four approved orchestrators of F-8 (`25fuk-xir76`, `10rub-kiy41`, `60vaf-qeb84`, `17yar-jow69`) have been cleared by authoring their missing children. All four still read `- Status: approved` at round 2 and all four still carry parent-only work, so the condition is UNMET today. Those four children belong to other Sets and must not be authored by this one. Nothing in code enforces this: `Item-Dependencies` cannot express "another Set's parent no longer carries uncovered work", so it rests on this paragraph and on child 03's own gate. Children 01 and 02 are unaffected and may execute as soon as they are approved.
2. Ordinary human approval (`- Status: approved`), which this plan does not have.

At round 2 the plan's readiness is `go-pending-approval`: findings are fixed, no blocking question remains, and `approval_refusals` returns empty. That is NOT permission to run child 03 ahead of precondition 1.

Execution contract: commit ONLY the files a child changed, path-scoped; never `git add -A`, never `-a`, never push. Verify the staged set before every commit and RE-VERIFY after any failed or hook-interrupted commit. Paste ACTUAL runner output when reporting tests passed.

Post-gate lifecycle: each child requires explicit human approval before execution. Do NOT hand-write a `Readiness:` field. This orchestrator is retired by the runner once all three children are `executed`. That retirement is honest because its ONLY item, E-01, is orchestration the runner performs itself by enforcing the order; it is NOT honest merely because the parent is short. If a later revision adds a step here that no child covers, the rollup will discharge it unperformed and unverified, which is the exact defect this Set exists to detect: add a child instead.

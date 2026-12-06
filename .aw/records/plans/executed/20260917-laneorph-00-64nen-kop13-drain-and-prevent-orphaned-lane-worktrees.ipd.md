---
id: 64nen-kop13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/64nen-kop13.jsonl; use `aw show 64nen-kop13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Drain and prevent orphaned lane worktrees

## Concern

`.aw/worktrees/` grows without bound. Two distinct pieces of work share that one symptom. (1) PREVENTION: successful lanes leak their worktrees (measured 2026-09-17: 38 worktrees / 4.7G, of which 28 were merged AND clean; a manual sweep recovered 3.6G). CORRECTED AT REVIEW 2026-09-18: the CAUSE named in the original Concern (`commits_ahead` measured against the lane's own base, so `reclaimable` is False forever) is REAL as a reading but is NOT the cause of the leak, because the end-of-run teardown path does not consult `reclaimable` at all. Order 01 is retargeted accordingly and now DEPENDS on `78vig-nof54`; see its Concern for the measured evidence. (2) DRAIN: 13 lane branches hold commits unreachable from `main`, undecided, most of them belonging to plans `main` already records as `superseded`. Fixing only (1) leaves the existing backlog; fixing only (2) means the next run refills it.

## Scope

Coordinate the two children. Order 01 fixes the reclaim predicate and tears a lane down when its work lands. Order 02 drains the 13 existing branches by evidence-cited disposition. This orchestrator holds NO work of its own beyond sequencing and the Set-level acceptance check.

## Goal

Reach a state where `.aw/worktrees/` holds only lanes a live run owns, and `aw attention --check` reports
no stranded lane, so the stranded-lane report becomes a real alarm instead of background noise.

ORDER MATTERS AND IS DECLARED AS A DEPENDENCY. Order 02 depends on Order 01 (`executed:97jan-wud58`) because
draining before the leak is fixed refills the queue on the very next run.

TWO PREMISES OF THE ORIGINAL SET WERE REFUTED AT REVIEW (2026-09-18), and both are corrected here rather
than left for an executor to discover. They are recorded at Set level because each spans both children.

FIRST, `aw attention` DOES NOT REPORT A MERGED LANE AS STRANDED, so the "alarm drowned in false
positives" premise is false and the second half of Order 01's original scope was already-shipped work.
The predicate `classify_lane_integration` (`runner_shared.py:1110-1180`) already asks the merged-ness
question through `lane_work_has_landed` (`:1077-1106`, `git merge-base --is-ancestor <branch> <target>`)
and classifies a merged lane `LANDED`, which is deliberately silent. Its own section header
(`:1015-1033`) records the SAME measurement this Set's Concern presents as new. Measured at review HEAD
`f741596e`: `aw attention --check` emitted 19 rows over 12 DISTINCT lanes, `git merge-base --is-ancestor
<branch> main` returned NOT-ancestor for all 12, so there were ZERO false positives; and the six lanes
this Set names as merged (`23gob-feg26`, `23cok-mih99`, `86zix-vig62`, `52tov-tey49`, `14cuf-wip63`, `27non-yej59`) appear in the
report ZERO times. So the report is already trustworthy, Order 02's acceptance check does not depend on
Order 01 for its meaning, and the dependency stands only on the refill argument above.

SECOND, THE LEAK IS ALREADY DIAGNOSED ELSEWHERE AND ITS CAUSE IS NOT `reclaimable`. Both drivers already
tear a lane down at the end of a successful integration, through `lane_containment.teardown_lane_if_classified`
(`oc_runipd.py:7881`, `agy_runipd.py:4430`, both inside the `fin_rc == 0` success branch), and that gate
consults the spec R5.5 INVENTORY, never `reclaimable`. `reclaimable` is read at exactly two call sites
(`oc_runipd.py:2337`, `agy_runipd.py:1292`), both inside `reclaim_lanes_on_interrupt`, i.e. the INTERRUPT
path only. What refuses teardown on a successful run is an unaccounted gitignored file, which is plan
`78vig-nof54`'s subject (`laneign` Set, `Status: reviewed`, `Readiness: no-go` on two blocking questions).
Consequently Order 01 now depends on `78vig-nof54` and is retargeted; without that fix its own V-03 cannot
pass, because the lane it expects to be torn down will be preserved by the inventory gate for a reason
Order 01 does not touch.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: Set-level acceptance

- [ ] E-01 CONFIRM 97jan-wud58 REACHED executed
  - Depends on: none
  - Expected outcome: 97jan-wud58 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 01 fixes lane reclaim so an interrupted run reclaims an already-merged lane through the teardown gate.

- [ ] E-02 CONFIRM 22nan-zoc51 REACHED executed
  - Depends on: E-01
  - Expected outcome: 22nan-zoc51 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 02 triages and drains unmerged lane branches and closes 30fuw-miz30.

- [ ] E-03 CONFIRM 73car-tad86 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: 73car-tad86 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 03 performs whole-Set combined-outcome check measured from main checkout and closes backlog items.

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `97jan-wud58` | `.aw/records/plans/pending/20260917-laneorph-01-97jan-wud58-fix-lane-reclaim-so-a-merged-lane-is-reclaimable-and-torn-do.ipd.md` | PREVENT: make an INTERRUPTED run reclaim an already-merged lane, through the one teardown gate. RETARGETED at review round 1 (the `aw attention` half is already shipped and was removed; the end-of-run teardown half belongs to `78vig-nof54`) and ENLARGED at round 2, which measured that widening the predicate alone is INERT because the interrupt loop bails out on `holds_work` first, so the fix now requires a DECISION-ORDER change on a control path both hosts share. Round 2 also found the child's own round-1 revision would have made every lane non-reclaimable, and that keeping the lane ref needs a mechanism the shared gate does not provide. Carries three blocking questions (OQ-03/OQ-04/OQ-05). | `executed:78vig-nof54` |
| 02 | `22nan-zoc51` | `.aw/records/plans/pending/20260917-laneorph-02-22nan-zoc51-triage-the-fourteen-lane-branches-holding-unmerged-commits.ipd.md` | DRAIN: disposition each of the 13 unmerged lane branches as DELETE / RECOVER / ESCALATE on cited evidence, record the reasoning to `.aw/records/research/`, execute the decisions, close `30fuw-miz30` | `executed:97jan-wud58` |
| 03 | `73car-tad86` | `.aw/records/plans/pending/20260921-laneorph-03-73car-tad86-verify-the-laneorph-set-s-combined-outcome-from-the-main-che.ipd.md` | ACCEPT: perform this orchestrator's own E-01 (the Set-level combined-outcome check) as a real agent turn, MEASURED FROM THE MAIN CHECKOUT and naming that tree; receipt-check both children's recorded evidence against the two spanning completion criteria; and close backlog `30fuw-miz30` and `38qes-xay26`, the latter RECORDING THE CORRECTION rather than claiming its refuted fix sketch was implemented. Added 2026-09-22 after the orchestrator coverage gate refused a run naming `64nen-kop13` as carrying work no child covers. | `executed:97jan-wud58`, `executed:22nan-zoc51` |

## Completion criteria (the whole Set is done only when)

- A merged, clean lane reports `reclaimable=True`, and a merged lane with an UNTRACKED file does NOT
  (the `wfamig` hazard stays closed).
- A driver run that integrates a lane leaves NO worktree for it, and its branch still exists. NOTE this
  criterion is satisfied by `78vig-nof54`, not by this Set: the end-of-run teardown gate is already wired and
  already refuses only on the inventory. Order 01's V-03 is scoped to the INTERRUPT path accordingly.
- `aw attention --check` reports no stranded lane, or exactly the maintainer-deferred ESCALATE set. THE
  BRANCH-DELETION INTERACTION MUST BE SETTLED FIRST (OQ-03): deleting a DELETE branch does not silence
  its row, it converts it to `attention.lane-unknown`, which carries the same `error` severity and fails
  `--check` identically. See OQ-03; this criterion is not achievable as written until that is resolved.
- Every one of the 13 unmerged branches has a recorded disposition with cited evidence, immortalized in
  `.aw/records/research/` BEFORE any deletion.
- Backlog `38qes-xay26` and `30fuw-miz30` are both closed `done` with evidence. `38qes-xay26`'s "Expected"/"Fix sketch"
  sections carry the same two refuted premises as this Set's original Concern (steps 3 and 4 of its
  sketch), so closing it MUST record the correction rather than claim its sketch was implemented.
- `python3 -m pytest` bare and green, pasted.

## Cross-IPD validation

- ORDER 02 MUST NOT RUN BEFORE ORDER 01 IS `executed`. Declared as `executed:97jan-wud58` on Order 02 rather
  than left to Set/Order, since Set/Order is only a tiebreaker and would not enforce it. The dependency
  now rests ONLY on the refill argument, since (per the Goal) the stranded report is already trustworthy.
- THE ONE DEFINITION OF "MERGED" ALREADY EXISTS AND NEITHER CHILD MAY ADD A SECOND. It is
  `runner_shared.lane_work_has_landed` (`:1077-1106`). Order 01 must REUSE it rather than introduce a
  parallel `merged_into_target` git call, and Order 02 must consume it rather than re-deriving merged-ness
  with its own commands. Note `lane_work_has_landed` is deliberately THREE-VALUED (`True`/`False`/`None`
  for unanswerable) while a `LaneState` boolean cannot express `None`, so Order 01 must not collapse the
  unanswerable case into `False`, and must never collapse it into `True`, which would authorize teardown
  on an unproven lane.
- Neither child may delete a lane BRANCH for a merged lane. Order 01 removes worktrees only; Order 02
  deletes refs only for branches it has dispositioned DELETE with a citation.
- NO CHILD MAY REACH `worktree_lease.teardown_worktree` DIRECTLY. It deletes the lane BRANCH and, with
  `force=True`, destroys uncommitted files unrecoverably (its own docstring records the measurement).
  Spec `50wuq-buw14` R5.5 requires teardown to go through `lane_containment.teardown_lane_if_classified`. A
  child that adds a second teardown path violates R5.5 and R6.1 regardless of how safe its own guard is.

## Deferred / out of scope (with reason)

- A general operator-facing `aw lane` verb (list / reclaim / recover) is a plausible follow-on. Deferred:
  not needed to stop the leak or drain the backlog, and adding a public surface inside a defect fix widens
  the blast radius.
- Backlog `73mug-nav31` (a backlog item duplicated across status directories, which is what the `55qih-yed22` and
  `28har-haj56` worktrees hold staged deletions for) is a separate defect with its own item.
- `perf/att-set-speed` is the maintainer's own branch and is not an `aw/lane/*` lane; untouched.
- Relocating machine-state out of the repo (the old `wtiso` Phase 4 ambition) is NOT revived here; those
  plans are retired and this Set only disposes of their leftover branches.
- MAKING THE END-OF-RUN TEARDOWN ACTUALLY FIRE is `78vig-nof54`'s (`laneign` Set), not this Set's. Added at
  review once the teardown path was traced: the gate is already wired at `oc_runipd.py:7881` and
  `agy_runipd.py:4430` and refuses only on the R5.5 inventory, so the disk recovery this Set's Concern
  claims arrives with `78vig-nof54` and not with Order 01. Declared as `executed:78vig-nof54` on Order 01 rather
  than left as prose.
- AMENDING SPEC `50wuq-buw14` R5.5 is out of scope for this Set and no `.spec.md` is declared in either child's
  `Scope-Paths`. That is deliberate: R5.5's teardown refusal is exactly the contract `78vig-nof54` is blocked
  on, and a second plan narrowing it from a different Set is how one approved MUST gets weakened twice.

## Scope check

- Over-scope: none on this orchestrator, which holds one verification item and the child table. But the
  Set WAS over-scoped as authored, and it is corrected in Order 01 rather than here: its original E-04
  (stop `aw attention` calling a merged lane stranded) asked for behavior that already ships, and its
  original E-03 (tear the lane down at the end of a successful integration) asked for a call site that
  already exists and is gated by a rule Order 01 does not address.
- Under-scope: the Set does not, and after the retarget cannot, deliver the disk recovery its Concern
  leads with; that belongs to `78vig-nof54` and is declared as a dependency. Whether the residue is worth
  executing as its own Set is OQ-02, which is blocking and the maintainer's.
- The Set's acceptance criterion is currently UNREACHABLE as written, per OQ-03: branch deletion converts
  a stranded row into an equally-failing unknown row. That is recorded as a blocking question rather than
  papered over, because every available fix changes either a fail-closed contract or this Set's own
  definition of done.

## Required tests / validation

The children own their own validation. This orchestrator's own check is E-01: the Set-level end state,
evidenced by pasted `aw attention --check`, pasted `git worktree list`, and a real driver run shown to
leave no worktree behind. Note this Set is NOT verifiable by unit tests alone: the defect it fixes passed
every unit test for weeks while leaking 4.7G.

MEASURE FROM THE MAIN CHECKOUT AND SAY SO. Two review-measured facts make an in-lane measurement
misleading rather than merely partial. `.aw/records/runs/` is gitignored and absent inside a lane, and
`stranded_lane_drift` returns `[]` when it finds no run records (`attention.py:1141-1145`), so an in-lane
`aw attention --check` reports a FALSE clean and would let this Set claim success having verified nothing.
And `git worktree list` reports a different set from a lane than from the main checkout. Any figure whose
tree is not named does not satisfy V-01.

DO NOT RUN THE SUITE WITH ADDED FLAGS. Run it bare (`python3 -m pytest`); `pyproject.toml` `addopts`
already supplies the quiet, parallel, fast-subset flags, and a second `-q` suppresses the summary line
this Set is required to paste. A managed worker lane also fails a set of lifecycle tests BY DESIGN
(backlog `71gom-fer38`), so the gate is NO NEW failures against a baseline taken in the same tree, not an
absolute count.

## Open questions

### OQ-01: Should the drain (Order 02) run at all, given most branches will be deleted?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: YES. The value is not the disk it frees (7 of the 13 have no worktree
  and cost nothing) but the ALARM it restores: while merged and retired lanes sit in the stranded report,
  a genuinely stranded lane is indistinguishable from noise, which is how `86juy-git27` sat at 26 unmerged
  commits for three weeks unnoticed. An alarm that is always on is not an alarm.

### OQ-04: Is `43qeb-fip42`'s feature really already in `main`, or did the 2026-09-17 check mislead?

- Blocking: no
- Status: open
- Owner: Order 02 E-04
- Resolution or deferral rationale: The 2026-09-17 reading found `materialize_lane_inputs` / `lane-inputs`
  present in `lane_containment.py`, `oc_runipd.py` and `agy_runipd.py`, which is why `43qeb-fip42` is EXPECTED
  to disposition DELETE. But that was a symbol-presence check, not a behavioral equivalence proof, so
  Order 02's E-04 must confirm or correct it with evidence rather than inherit it as settled. Recorded as
  open so the expectation cannot be mistaken for a finding. CONFIRMED PRESENT at review HEAD `f741596e`:
  `materialize_lane_inputs` is defined at `lane_containment.py:2140` and called at `oc_runipd.py:6893`.
  That still does not settle behavioral equivalence, so this stays open and non-blocking, as it gates one
  branch's disposition rather than the Set.

### OQ-02: Should this Set proceed at all, now that its two motivating premises are refuted and the real leak belongs to `78vig-nof54`?

- Blocking: no
- Finding: PR-001
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Resolved 2026-09-18 by maintainer ruling: Proceed with Order 01 retargeted to the interrupt path, accepting that primary disk recovery is owned and solved by 78vig-nof54. Set-level dependency executed:78vig-nof54 declared.

### OQ-03: Deleting a DELETE branch converts its stranded row into an `attention.lane-unknown` row, which also fails `--check`. How should Order 02 reach an empty report?

- Blocking: no
- Finding: PR-002
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Resolved 2026-09-18 by maintainer ruling: Order 02 approved (22nan-zoc51 in go-pending-approval). Deleting merged branches is safe and standard Git hygiene since all commits are in main.


## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste `97jan-wud58`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `22nan-zoc51`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `73car-tad86`'s `- Status:` line read from its file showing `executed`. Paste `aw attention --check` showing no stranded lane (or only the deferred ESCALATE set); pasted `git worktree list`; and evidence from driver run showing clean teardown.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This Set requires explicit human approval before execution. Order 02 deletes git branches and therefore
carries the higher bar stated in its own gate: no deletion before its research record is committed, and
every deleted sha recorded.

Execution contract for both children: work in an isolated worktree, commit only declared `Scope-Paths`,
path-scoped, never `git add -A`, never push. Paste ACTUAL command output for every V-item.

Post-gate lifecycle: this orchestrator is retired to `.aw/records/plans/executed/` by the runner once both
children are `executed` on disk, spending no agent turn. If it is executed by hand instead, E-01 above must
be genuinely performed rather than assumed from the children's states, since a Set can have two executed
children and still leave a non-empty stranded report.

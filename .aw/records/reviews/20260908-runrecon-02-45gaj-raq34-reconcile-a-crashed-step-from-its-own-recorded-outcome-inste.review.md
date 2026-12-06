---
subject: 45gaj-raq34
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/45gaj-raq34.jsonl; use aw show 45gaj-raq34; agents read .aw/AGENT_QUICKSTART.md -->
# Review: reconcile a crashed step from its own recorded outcome, child 45gaj-raq34 (Set runrecon)

## Readiness

go-pending-approval

## Round 1

Reviewed at HEAD `b550bc16`. Structural preflight `aw ipd lint --phase author` conformed CLEAN with no
advisory before semantic review, and `--phase review-finalize` conforms clean after the revisions.

DISCLOSURE: authored in the same session as its sibling `72jeg-zot19`, so this is a self-review and worth
less than an independent one. What that cost is visible in PR-701: the plan's central instruction was
verifiable as unbuildable by CALLING the function it named, and neither authoring nor its own Step 0
did so.

THE PREMISE HOLDS AND EVERY LOAD-BEARING CLAIM WAS RE-MEASURED rather than accepted from the narrative.
`outcomes/02-62haf-ser76.json` still records `"disposition": "substantially-complete"` with
`"commits": ["209227d5..."]`, and that sha resolves to a real commit object in this repository.
`state.json` still records `62haf-ser76` as `interrupted` with `last_outcome: None`, while its sibling
`13bit-nig43` carries a full `last_outcome` payload, so the asymmetry the item reported is visible in one
file. `reconcile_interrupted`'s live source contains neither `outcomes` nor `reconcile_disposition`.
Neither pair is a shared object (`is` -> `False` for both). `reconcile_disposition` does read the
outcome file and does apply the documented precedence including the anti-fabrication downgrade.
`reconcile_interrupted` does carry its own R22 refusal for the indeterminate case. So the plan's
diagnosis is correct, its refusal to undo anything is correct, and its extract-before-extending
sequencing is right.

WHAT ROUND 1 CHANGED. Nine findings FIXED in place; ONE (PR-702) left OPEN by design and escalated to a
`- Blocking: yes` open question owned by the maintainer, which is why readiness is
`go-pending-approval` with an execution gate rather than a clean GO. No E-item was added: the six were
the right decomposition, and every repair went into their bodies, the findings table, the conventions,
the V-items, and the gate.

THE ONE FINDING THAT WOULD HAVE BROKEN THE BUILD IS PR-701, and it is worth stating plainly because it
shows the difference between reading a function and running it. E-02 said "REUSE `reconcile_disposition`'s
PRECEDENCE, DO NOT WRITE A SECOND ONE", naming the four precedence rules accurately. But the function's
FINAL line is `return ("partial" if exit_code == 0 else "failed-safely"), outcome`, so calling it from the
interrupted path returns `partial` or `failed-safely` in exactly the four cases E-05 requires to keep
returning `interrupted`. An executor following E-02 literally would have watched E-05 fail and had two
choices: relax E-05, shipping a regression that flips crashed steps to `failed-safely`, or discover the
contradiction mid-execution. Two further blockers sit behind it: the function REQUIRES an `exit_code` that
a crashed process never produced, and its review and orchestrate branches never read the outcome file at
all. E-02 is rewritten to extract the four-line precedence core as a helper returning a value or `None`,
which preserves the one-definition goal the original instruction was protecting while being safe on both
callers, and this also RESOLVES OQ-02 from measurement instead of leaving it to the executor.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-701 | BLOCKER | IN-SCOPE | A. correctness; G. executability | `oc_runipd.py:5951` final line; all eight combinations executed | **E-02's central instruction is unbuildable, and following it would ship a regression its own tests would have caught.** `reconcile_disposition` cannot serve the interrupted path: (1) its fallback returns `partial`/`failed-safely`, never `interrupted`, so all four of E-05's fallback branches would flip a crashed step's status; (2) it REQUIRES an `exit_code` that a crashed process never produced, and inventing one feeds a fabricated input into a disposition, which R22 forbids; (3) its review branch returns `reviewed`/`failed-safely` without ever reading the outcome file and an `orchestrate` item falls to `failed-safely`, yet a crashed queue holds all three action kinds; (4) its deliberate-stop branch already returns `interrupted` for the indeterminate case, so routing through it would put two R22 gates on one path | C:Medium; U:Low; S:Low; F:High; Overall:Medium | FIXED | E-02 rewritten: extract the four-line outcome-precedence core into ONE shared helper returning a value or `None`, with no `exit_code` and no fallback; both `reconcile_disposition` and the interrupted path call it, preserving one definition; consultation gated to execute-action items. New F-10, F-11, F-12 record each measurement. V-02 now demands the helper's signature and body, proof `reconcile_disposition` calls the same helper, and proof the interrupted path does NOT call `reconcile_disposition`. E-05 gains the note that a fallback reporting `partial`/`failed-safely` means the rejected route was taken, and the gate forbids "fixing" that test |
| PR-702 | HIGH | UNDER-SCOPE | A. correctness; C. operability | `oc_runipd.py:7209-7210`; `requeue_interrupted` at `:7066`; `edge_satisfied` `:3377`; the sweep at `:4265-4283` | **The plan traced one consequence of a recovered status and missed the one that changes what work RUNS.** It correctly noted `reconcile_interrupted` runs inside `run_queue` and that `substantially-complete` is in `EXECUTION_SUCCESS_STATES`. But `requeue_interrupted` is called on the VERY NEXT LINE and flips every still-`interrupted` item back to `queued` with `recovery_next = True`; a step recovered to `substantially-complete` is therefore no longer requeued, so a resumed run silently stops retrying it. That is probably the desired behavior, and it is still a change to what a resume DOES rather than to what a record says, which is outside the plan's stated scope. Dependency satisfaction reads the same set, so dependents can be unblocked or re-blocked too | C:Low; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | OPEN | ESCALATED, not fixed. OQ-03 rewritten with all three readers traced and cited, flipped to `- Blocking: yes` with `Owner: maintainer` and `- Finding: PR-702`, and the gate now refuses execution until it is answered. Left open deliberately: the alternative (record the disposition but leave the item `interrupted` for requeue purposes) trades a behavior change for a status/provenance disagreement, and choosing between them is a risk-appetite call about whether a resume may stop retrying recovered work. The Deferred section records it as a gate rather than a deferral |
| PR-703 | HIGH | IN-SCOPE | Evidence accuracy; A. correctness | comment-stripped `difflib` on both pairs | **The two copies differ BEHAVIORALLY, and the plan only asked the executor to "check for a difference".** Measured: exactly one code line differs in `reconcile_interrupted` (two sites in `reconcile_disposition`), oc using `item["configured_file"]` where agy uses `item.get("configured_file", "")`. That is not cosmetic: on an item missing the key oc raises `KeyError`, which the surrounding `except DriverError` does NOT catch, so the whole reconciliation aborts before `save_state` and an entire crashed queue is left unreconciled; agy proceeds. Leaving this to be discovered mid-extraction risks the executor picking the raising form by defaulting to "oc is the original" | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | E-01 now states the measured diff, names the failure mode including the uncaught-exception path, directs the tolerant agy form with a reason, requires a test proving a missing-key item does not raise, and demands a justification if the executor disagrees. New F-13. V-01 requires the CODE-ONLY diff (since prose differs widely) and the chosen form stated |
| PR-704 | MEDIUM | UNDER-SCOPE | E. testing; G. executability | `tests/test_runner_refork_guard.py:12-20` and its deliberately-absent list | **E-06's `REFORK_TABLE` row may be impossible to add, and the plan does not say so.** The table asserts BOTH no top-level AST definition AND that the runner attribute IS the owner's object, and its own comment records eight WRAPPED symbols as deliberately absent because a one-line local `def` fails both halves by construction, with their guarantee enforced in `tests/test_runner_shared.py::SingleDefinitionTests` instead. If E-01 produces a wrapper in either host (plausible, since the eight existing wrappers exist to bind host-specific dependencies), the mandated row FAILS rather than guards, and an executor would either fight the test or weaken it | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | E-06 now states the table's two-part contract, the wrapped-symbol exception with its citation, and requires the guard to go where it actually holds with the shape stated. V-06 accepts either the table row or the `SingleDefinitionTests` pin with a reason |
| PR-705 | MEDIUM | IN-SCOPE | Evidence accuracy | `ast.walk` over `agy_runipd.py` | The import count is wrong and its expected outcome is unsatisfiable as written: measured 43 top-level names and 48 counting five that arrive through function-local imports, across 8 `ImportFrom` sites. The plan says 47 and asks the executor to prove it "unchanged at 47 or lower", a bar neither measurement meets | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 states both counts and names the five nested-only imports; new F-14; E-06's expected outcome and V-06 re-baselined to report before and after against 43/48 rather than a single wrong number |
| PR-706 | MEDIUM | IN-SCOPE | Evidence accuracy; E. testing | `python3 -m pytest tests/test_run_viewer.py -o addopts="" -q` -> `69 passed` | The evidence offered for the fixture rule is stale in a way that could mislead in EITHER direction: the plan says "roughly 32 tests fail inside a lane worktree" and names `tests/test_run_viewer.py`, but that module passes 69 of 69 at HEAD and its header now carries the fixture rule as a standing instruction rather than a live failure. An executor who checks and finds no failures might conclude live-corpus tests are safe now | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | E-05 rewritten to rest the fixture requirement on the gitignore alone, states the measured 69/69, and explicitly warns against concluding live-corpus tests became safe. New F-15. V-05 forbids citing the stale figure as evidence |
| PR-707 | MEDIUM | UNDER-SCOPE | E. testing | E-02's new action gate | **The gate that keeps E-02 from mislabeling non-execute items would have been unpinned.** E-05 mandated two control tests (the `executed` downgrade, the indeterminate refusal), both of which predate this change. The action gate added by the PR-701 fix is new behavior with no test, so a later refactor removing it would pass everything | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | E-05 now mandates FOUR control tests, adding a `review`-action and an `orchestrate`-action item each left `interrupted` with no outcome consulted. E-02's expected outcome and V-02 updated to four |
| PR-708 | MEDIUM | UNDER-SCOPE | G. executability; scope fence | `tests/test_runner_refork_guard.py`; `tests/test_runner_stop_level4.py:1235`, `:1373` | Two test files the plan MUST edit were absent from `- Scope-Paths:`: the refork guard (where E-06 adds its row) and the level-4 stop tests (where the existing indeterminate control tests live, beside which E-02's R22 control belongs). Under the declared fence both would have required a `--scope-reason` at finalize for files the plan always intended to touch, which trains an executor to treat scope justification as paperwork | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both paths added to `- Scope-Paths:` (now nine), declared in the scope check with the reason, and the gate's count corrected from seven to nine |
| PR-709 | MEDIUM | IN-SCOPE | Evidence accuracy | measured bare suite; `tests/test_runner_backlog_close.py` alone -> 47 passed | The suite baseline is wrong in both halves: the plan says `1 failed, 5648 passed` with the `test_orchestrator_retirement` failure, but re-measured the suite reports `2 failed, 5864 passed, 3 skipped, 2 xfailed` and that test PASSES. The two current failures are an environmental `rglob` walking a gitignored directory (backlog `88mih-zor94`) and a `TimeoutExpired` under parallel load. An executor told to expect a different failure might try to fix one, and the first tempts deleting another party's untracked files | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | Validation section rewritten with the re-measured baseline, both failures named with mechanisms, the flaky one characterized, the deletion prohibited, and a focused command list added with its measured-green counts so a new failure there is attributable |
| PR-710 | LOW | IN-SCOPE | Evidence accuracy; documentation | all citations re-resolved; `run_viewer.py:29`, `:2448`, `:2608`, `:877`, `:879`; measured `--help` | Four accuracy items. The `oc_runipd` and `run_viewer` line citations had ALL drifted (the reconcilers by ~200 lines, `REPAIR_HELP` by ~120, and the `abandoned?` branch AGAIN after the item's own citation had already drifted once). The `run_viewer` coupling is THREE references, not one: a call plus two prose statements naming the old owner. The `REPAIR_HELP` correction is obliged by E-02 rather than conditional on E-04's label decision, since `repair_run` delegates to the changed reconciler. And F-8 asserted a live discoverability defect that shipped FIXED in `1273806c` before this plan was authored | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Every citation re-resolved at HEAD. New F-16 (three references) and F-17 (the branch already preserves `persisted_status`, and `counts` is keyed on the label). E-01 must correct all three references; E-04's help-text obligation made unconditional and re-cited; F-8 rewritten as STALE with the measured `--help` evidence and the Deferred entry corrected to "already fixed, do not re-implement" |

PR-702 is the one finding left OPEN, and it is at HIGH severity with Medium-High Remediation Risk, so per
the escalation rule it is raised in the plan as an open question carrying `- Blocking: yes` and
`- Finding: PR-702`, which the existing pre-execution gate will enforce. Every other finding was FIXED in
place; none was DEFERRED or marked REPLAN.

OQ-01 was already `resolved` at authoring on shipped precedent and was verified rather than re-litigated.
OQ-02 was RESOLVED at review from measurement (it had been left to the executor as a size trade-off; the
answer turned out to be forced by correctness). OQ-03 was rewritten and escalated.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | PR-701: `reconcile_disposition` cannot be called from the interrupted path. How is the precedence reused without duplicating it? | EXTRACT the four-line outcome-precedence core into one shared helper in `runner_shared.py` returning a value or `None`, with no `exit_code` parameter and no fallback; have BOTH `reconcile_disposition` and the interrupted path call it. | (a) Call `reconcile_disposition` as the plan said, rejected on four measured grounds (wrong fallback, missing exit code, wrong branches for review/orchestrate, double R22 gate). (b) Write a second precedence in the interrupted path, rejected because it recreates the exact two-functions-one-question defect this plan exists to close. (c) Refactor `reconcile_disposition` so its fallback is caller-supplied, rejected as a larger change to a function three other pending Sets are editing, for no gain over the helper. | executed all eight fallback combinations plus the review, orchestrate, level-3 and indeterminate cases at `b550bc16`; `oc_runipd.py:5951` | yes |
| D-2 | PR-703: the two copies differ. Which `configured_file` form does the shared version take? | AGY'S TOLERANT `item.get("configured_file", "")`, stated in the plan with the reason, plus a test proving a missing-key item does not raise. | (a) oc's `item["configured_file"]`, rejected because the `KeyError` it raises is NOT caught by the surrounding `except DriverError`, so one malformed item aborts reconciliation of the entire crashed queue before `save_state`. (b) Leave the choice to the executor as the plan did, rejected because the default assumption ("oc is the original, take oc") selects the harmful form. The executor may still disagree, but must now justify it. | comment-stripped `difflib` on both pairs; reading the `except DriverError` scope | yes |
| D-3 | PR-702: the recovered status changes requeue and dependency behavior. Decide it or escalate? | ESCALATE as a blocking open question owned by the maintainer, and gate execution on it. | (a) Resolve it myself toward "change the record and the behavior", rejected because it silently stops a resumed run from retrying recovered work; that is a change to what work RUNS and a risk-appetite call, not a repository-answerable question. (b) Resolve toward "record only, leave `interrupted`", rejected for the same reason in reverse: it makes the status field and the provenance field disagree, which is its own honesty cost. (c) Leave it non-blocking as authored, rejected because the requeue reader the plan missed means an executor could change retry behavior without anyone having decided to. | `oc_runipd.py:7209-7210` (the adjacent calls), `requeue_interrupted`'s unconditional flip, `edge_satisfied` `:3377`, the dependency-blocked sweep `:4265-4283`; measured `EXECUTION_SUCCESS_STATES` membership | no |
| D-4 | PR-704: E-06 mandates a `REFORK_TABLE` row, which a wrapped symbol cannot satisfy. Mandate the row anyway? | Require the guard to go where it HOLDS: the table row for a clean re-export, or `SingleDefinitionTests` for a wrapper, with the shape stated. | (a) Mandate the table row unconditionally as authored, rejected because the table's own contract makes it fail for a wrapper, and a mandated failing test invites weakening the guard. (b) Drop the guard requirement, rejected outright: the re-fork guard is why this symmetry is enforceable at all, and `render_stream`'s re-fork is the measured precedent for what happens without it. | `tests/test_runner_refork_guard.py:12-20` and its eight-symbol deliberately-absent list; `tests/test_runner_shared.py::SingleDefinitionTests` | yes |

D-3 is `Reversible: no` and is escalated accordingly, both as a `- Blocking: yes` question in the plan and
here: once a resumed run stops retrying recovered steps, any run that took that path has already skipped
work, and the alternative cannot be applied retroactively to it.

Nothing in the plan's core reasoning was rejected. Its diagnosis, its extract-before-extending sequencing,
its refusal to weaken either anti-fabrication gate, its rejection of read-time mutation on shipped P10
precedent, and its refusal to validate or merge the recovered lane are all sound and were preserved. What
review supplied was a buildable mechanism for its central instruction, a consequence it had half-traced,
the behavioral difference between the two copies it asked someone to look for, a guard placed where it
holds, two missing scope paths, four control tests instead of two, and a current map of the code, the
citations, and the suite.

## Round 2

Opened 2026-09-12 to close PR-702, whose escalated question the maintainer ANSWERED ON 2026-09-10. Round
1 is left exactly as written: the findings gate reads only the CURRENT round, and the reviews README
states rounds are appended rather than edited, so flipping round 1's `OPEN` cell would erase the fact
that the question was escalated at all. NO PLAN CONTENT WAS RE-CRITIQUED and no new finding was derived.
No product code was modified by this round.

THIS IS STALE BOOKKEEPING, NOT AN OUTSTANDING RISK, and the evidence is entirely in artifacts that
already existed before this round: the plan's OQ-03 carries `- Status: resolved` with the maintainer's
answer dated 2026-09-10, `plan_readiness.has_unresolved_blocking_question` returns False for the plan,
and its `- Readiness:` already reads `go-pending-approval`. The ONLY thing still refusing approval was
the finding ROW in this record, because nothing wrote the answer back to it.

THE ANSWER THAT SETTLED IT, restated plainly since round 1's wording is dense: a run crashes mid-step;
on resume the runner finds that step marked `interrupted` but evidence on disk proves it FINISHED, so it
corrects the record to `substantially-complete`. Because the step now reads complete, the immediately
following `requeue_interrupted` no longer puts it back in the queue, so the work is not redone, and
dependents waiting on it may proceed. The maintainer authorized exactly that, including the scope
widening it implies (the plan moves from fixing what a RECORD SAYS to changing what a RESUME DOES), and
OQ-03 records the two executor obligations that follow.

WHY THIS RECURRED, WHICH IS THE PART WORTH KEEPING: the escalation contract (`plan-review.md:335-341`)
defines a path INTO a plan for an unfixed finding and NO path back. So every answered escalation leaves
its finding reading `OPEN` until a human notices. The maintainer performed this cleanup by hand twice on
2026-09-10, and `39vic-bis53` E-07 is the durable fix.

`45gaj-raq34` IS A SIXTH INSTANCE THAT E-07 WOULD NOT HAVE CAUGHT, and that is worth recording for whoever
executes it. E-07 names five measured plans (`60baj-rag88` PR-002, `99gid-nim11` PR-801, `97kar-sop54` PR-002,
`52qoz-biz65` PR-904, `20bon-pen51` PR-401). Verified 2026-09-12: all five now return ZERO gating findings, having
been cleaned by those manual passes, so E-07's enumerated population is already empty while this plan was
still refusing. The executor should RE-DERIVE the population at execution time rather than trusting that
list, which is the same instruction the plan already gives for its readiness half.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-702 | HIGH | UNDER-SCOPE | C. Architecture and operability / D. Anti-regression | round 1's measurement, unchanged: `reconcile_interrupted` and `requeue_interrupted` are called on consecutive lines in `run_queue`, and `edge_satisfied` is a third reader | Carried forward from round 1: A RECOVERED STATUS CHANGES WHAT WORK RUNS, not merely what a record says, because a step recovered to `substantially-complete` is no longer requeued on resume. Re-recorded here only to carry its disposition; the measurement is not re-derived. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | ANSWERED BY THE MAINTAINER 2026-09-10 and recorded in the plan's OQ-03 as `resolved`: YES, a recovered step stops being retried and dependents reschedule, with the scope widening from record to run behavior explicitly authorized. The conservative alternative (record the recovered provenance but leave the item `interrupted` so requeue still fires) was DECLINED, because it would trade a behavior change for a permanent status/provenance disagreement. Nothing about PR-702 was outstanding at the time this round was written; the row was stale, which is the one-directional escalation defect `39vic-bis53` E-07 exists to fix. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | The maintainer asked whether to run `39vic-bis53` first so its E-07 would close this automatically. | NO. Close PR-702 here, and approve `39vic-bis53` in the same batch. | Run `39vic-bis53` first (rejected on two measured grounds: it is itself only `reviewed`, so it cannot execute until approved, and its E-07 enumerates five plans that ALL return zero gating findings today, so it would not have touched `45gaj-raq34` at all); use `--allow-open-questions` (rejected: that override exists for a question that is genuinely unresolved, and this one is resolved, so it would paper over stale bookkeeping instead of recording the truth). | `approval_refusals` on `39vic-bis53` (none) and its `- Status: reviewed`; `subject_gating_blocks` returning 0 for all five of E-07's named plans. | yes |

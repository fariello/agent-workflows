---
id: 28har-haj56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28har-haj56.jsonl; use `aw show 28har-haj56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Report every stranded lane in aw attention and fail its check closed so unintegrated work cannot go unnoticed

## Concern

THE ONE CROSS-TREE "WHAT NEEDS ATTENTION" VIEW CANNOT SEE AN ENTIRE CLASS OF UNFINISHED WORK. Eleven lanes sat unnoticed in `.aw/worktrees/` holding fully validated, unintegrated work, and `aw attention` reported nothing. Re-measured in the PRIMARY CHECKOUT at HEAD `930cfa5b`: `aw next` prints 8 lines containing the word "lane" and EVERY ONE is a plan or backlog TITLE; `aw next --check` AND `aw attention --check` both exit 0 ("the view is valid") while 29 `aw/lane/*` branches exist, including the attempt-scoped clusters that record the damage (`aw/lane/79boq-raf31` plus `03ie04_attempt2`, `78jim-foc28` plus `_attempt2` plus `_attempt3`, `43qeb-fip42` plus `_attempt2`, `92vuf-rav62` plus `_attempt2`). The branch count grew from 28 to 29 in one day, so treat every count here as PERISHABLE and re-measure.
THIS IS A MISSING READER, NOT A MISSING RECORD, WHICH IS WHY IT IS WORTH BUILDING RATHER THAN DESIGNING. The facts are already on disk and already correct, written by BOTH drivers: `preserved_worktree` (`oc_runipd.py:6893`, `agy_runipd.py:3936`), `preserved_branch` (`:6894`, `:3937`), `preserved_lane_id` (`:6898`, `:3941`), `preserved_disposition` (`:6900`, `:3943`), and `integration_signal` (`:6688`/`:6690`, `:3742`/`:3744`). And `integration_signal` has ZERO reporting consumers: exhaustively, its only five occurrences in `agent_workflows/` are those four writes plus one NAME in `lane_containment.py`'s `_PRIOR_ATTEMPT_SAFE_KEYS` allowlist (`:197`), which permits the field to be echoed into a recovery prompt and is not a report. Every line number in this paragraph drifted between authoring and review; re-locate by NAME.
BUT ONE OF THOSE FACTS IS A LEAK, AND THIS PLAN ORIGINALLY MANDATED PRINTING IT. `preserved_worktree` is an ABSOLUTE path under the maintainer's home directory: measured at review, 71 of the items across the 140 run records in `.aw/records/runs/` carry an absolute `/home/<user>/...` value. `98xit-miy78`'s own review measured the same thing on the same field and FORBADE printing it, requiring a repository-relative rendering and making `aw sanitize --agent` over a captured render its load-bearing evidence. `aw attention --json` is a payload agents and CI consume and paste, so this plan must inherit that prohibition rather than re-derive it. See E-04 and F-15.
THE ATTENTION MODULES CONTAIN NOTHING ABOUT LANES. Grep counts in `attention.py` and `attention_contract.py`: `lane` 0/0, `preserved_` 0/0, `integration_signal` 0/0, `stranded` 0/0; `worktree` 2/0 and `driver.lock` 1/0, all three incidental (`_resolve_runs_repo_root` `attention.py:1744` uses `".aw/worktrees" in str(...)` at `:1759` only to climb to the repo owning `.aw/records/runs`, and `get_active_runs_map` `:1766` inspects LIVE runs only, so a stranded dead run is invisible by construction). The scan set is `SCAN_ROOTS` (`artifact_core.py:156-172`), which excludes both `.aw/worktrees` and `.aw/records/runs`.
MEASURED COST, and it is paid in dollars and in redone work. Plan `79boq-raf31` was executed TWICE because the first lane stranded silently: `$16.59` then `$32.83`, `$49.42` for one fix. One lane, `xdr83v_attempt2`, held ZERO commits and zero performed E-items, so a run produced nothing and reported nothing wrong. The maintainer's framing: "IT CONSISTENTLY RESULTS IN DOZENS OF POTENTIALLY LOST WORKSTREAMS."

## Scope

Give `aw attention` a lane-visibility surface: report every stranded lane as an item needing attention with its branch, worktree path, `integration_signal` and plan id6, mapped onto the existing class vocabulary, carried in the `--agent`/`--json` payloads, and make `aw attention --check` exit nonzero while any lane is stranded. EXCLUDES the CAUSE of stranding (`20bon-pen51` owns the suite gate); EXCLUDES the end-of-run report (`98xit-miy78` owns it, and this plan REUSES its vocabulary rather than choosing a second one); EXCLUDES any recovery, merge, or deletion action (`44wux-qiz50` owns `aw integrate`); and EXCLUDES a new `aw lanes` verb, deferred with reasons.

## Goal

Make unintegrated work impossible to lose silently, by teaching the one durable cross-tree view to read the stranded-lane facts both drivers already record, and by making its `--check` refuse to call a tree clean while that work sits unmerged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: decide the predicate before reporting anything

- [x] E-01 DEFINE AND RECORD THE STRANDED PREDICATE, from the RUN RECORD, and re-measure the item's cost claims in the primary checkout while you are there. The item's candidate is "a lane branch with commits not reachable from `main`, whose plan is not `executed`", and it explicitly says DECIDE, DO NOT GUESS.
  START FROM THE FACTS ALREADY WRITTEN, not from the filesystem. Every input exists on the run record: `preserved_branch`, `preserved_worktree`, `preserved_lane_id`, `preserved_disposition`, `integration_signal`, `integration_detail`. Enumerate for each what it can and cannot decide, and write the predicate as a function of those fields plus at most one git reachability question. NOTE `integration_detail` IS ON THE ATTEMPT, NOT THE ITEM (`98xit-miy78` F-10 measured the item's 21 keys and it is absent), so read `item["attempts"][-1]` and tolerate its absence.
  THE REACHABILITY QUESTION IS NOT OPTIONAL AND `holds_work` DOES NOT ANSWER IT. This is the single correction that most changes E-01, and review MEASURED it on a throwaway repo rather than reasoning about it. `describe_lane`'s `holds_work` is `state == LANE_HOLDS_WORK`, and `inspect_lane` computes `commits_ahead` as `rev-list --count <base_sha>..<head>` where `base_sha` is the commit the lane was CUT FROM, read from the branch creation reflog (`worktree_lease._lane_base_sha`). That compares the lane against ITS OWN BASE, never against `main`. Demonstrated: a lane cut at `main`, given one commit, then MERGED into `main` with `--no-ff` still reports `state HOLDS-WORK commits_ahead 1 holds_work True reclaimable False`, because merging `main` forward does not move the lane's base. Only `git merge-base --is-ancestor <lane-branch> <main>` distinguished the two states in the experiment. So `holds_work` means "this lane contains commits beyond where it started", which is TRUE FOR EVERY RECOVERED LANE FOREVER, and a predicate resting on it would report every successfully integrated lane as stranded permanently: the exact false-positive class E-07 case (c) exists to forbid, and the one the item warns trains operators to ignore the alarm.
  SO STATE THE PREDICATE AS TWO SEPARATE QUESTIONS, and say which fact answers each: "does this lane hold work?" (`holds_work`/`commits_ahead`/`dirty`, from `describe_lane`) and "has that work reached the integration target?" (the ONE git reachability question, which nothing existing answers). Name the target explicitly rather than assuming `main`: use the run record's own base where available and say what you fall back to. This is the "at most one git question" the plan already budgeted for; the correction is that it is REQUIRED, not optional, and that E-02 must add it rather than expecting `describe_lane` to supply it.
  A LIVE RUN'S LANE MUST NOT BE REPORTED. This is the single most important exclusion and the item names why: a gate that false-positives on correct behavior TRAINS operators to ignore it (the failure mode backlog `68yig-zar56` records). The existing liveness signal is `driver.lock` holder liveness, already consumed by `attention.get_active_runs_map` (`attention.py:1768`, whose docstring records that only runs holding `driver.lock` are inspected) and by `runner_shared.describe_lane`'s `owner_live`/`owned_by_other_live_process` outputs (`:651`, via `worktree_lease.inspect_lane` and `lane_owned_by_other_live_process`). Use one of those; do not invent a third liveness test. NOTE `owner_live` is `Optional[bool]` and is `None` when no owner record exists, so a three-valued field must not be read as a boolean: `None` is an UNKNOWN, not a "not live".
  A RECOVERED LANE MUST NOT BE REPORTED, AND THIS IS THE CASE `holds_work` GETS WRONG. `aw/lane/xxxxxx` whose commits are merged and whose plan is `executed` is finished; reporting it is the same false positive in the other direction, and per the measurement above it is what a `holds_work`-only predicate would do to EVERY recovered lane. The 29 lane branches in this repository include several already-integrated ones, so this is not a hypothetical: a wrong predicate would light up most of them on the first run.
  DECIDE WHAT AN UNKNOWN IS. A lane branch that no longer exists, a run record naming a worktree path that is gone, or a git question that cannot be answered must resolve to a STATED UNKNOWN that stays VISIBLE, never to a silent OK. This is the same ruling that shaped `28qan-fab62`/`15gog-puf24`: do not print a green verdict the data does not support.
  RE-MEASURE THE COST CLAIMS. In the primary checkout (where `.aw/records/runs/` exists, 140 records at review), verify the `$16.59` plus `$32.83` double payment for `79boq-raf31`, the eleven-lane count, and `xdr83v_attempt2` holding zero commits. Paste what you find. If a figure does not reproduce, correct it here rather than propagating it.
  - Depends on: none
  - Expected outcome: a written predicate expressed as TWO named questions (holds-work and has-it-landed) over named run-record fields plus the one required git reachability question, with the live-run exclusion (three-valued `owner_live` handled), the recovered-lane exclusion and the UNKNOWN case each stated, an explicit statement that `holds_work` alone cannot decide landing with the measurement that shows why, and the three cost claims re-measured with output pasted.
  - Execution state: performed

### Task group 2: one reader, in the module that already owns lane facts

- [x] E-02 IMPLEMENT THE PREDICATE ONCE, IN `runner_shared.py`, BESIDE THE EXISTING LANE READERS, and do not put it in `attention.py`. The reason is the item's own hard constraint ("ONE reader, not per-surface copies") and the fact that `runner_shared` already holds the whole lane vocabulary: `_lane_records_from_state` (`:609`) reads the `preserved_*` fields, `describe_lane` (`:651`) returns `state`/`commits_ahead`/`dirty`/`head`/`base_sha`/`holds_work`/`owner_live`/`owned_by_other_live_process`, `format_lane_report` (`:682`) and `build_recovery_lane_notice` (`:759`) render them.
  BUILD ON `describe_lane`, DO NOT REIMPLEMENT IT, BUT DO NOT EXPECT IT TO ANSWER LANDING. It already answers `commits_ahead`, `holds_work`, `dirty` and `owner_live`, which is the holds-work half of E-01's predicate and the liveness exclusion; reimplementing those is the duplication the item forbids. It does NOT answer whether the work reached the integration target, and per E-01's measurement `holds_work` stays True forever after a successful merge, so this E-item MUST add the one reachability question. Add it as a small named helper next to the predicate (or extend `describe_lane` with an explicitly-named landed field), and say in the docstring which of the two you did and why, because a future reader will otherwise assume `holds_work` was sufficient exactly as this plan first did.
  THE FUNCTION MUST BE PURE ENOUGH TO TEST: given a repo root and a run record (or an iterable of them), return structured lane records. No printing, no exit codes, no argparse. The rendering belongs to the consumer, and there will be more than one consumer.
  DO NOT DEPEND ON `44wux-qiz50` LANDING FIRST. Its E-01 builds a re-integration entry point with an overlapping resolver. CORRECTED AT REVIEW: `44wux-qiz50` now reads `Status: reviewed` / `Readiness: go-pending-approval`, NOT `no-go` as this plan and its OQ-03 both claim, and its `Item-Dependencies: executed:23cok-mih99` names a plan that is ALSO `reviewed`/`go-pending-approval` (whose own dependency `56pah-vup83` is already `executed`). So the chain is awaiting human approval rather than blocked, and `44wux-qiz50` may well land BEFORE this plan. That strengthens the convergence design rather than weakening it, but it changes the risk: write this reader so that if `44wux-qiz50` lands, ITS resolver can be adopted by deletion of the local one rather than by a rewrite, and record the intended convergence point explicitly in the docstring so neither plan silently forks a second lane resolver. If `44wux-qiz50` has ALREADY landed when you execute, prefer its resolver outright and say so.
  - Depends on: E-01
  - Expected outcome: one host-neutral function in `runner_shared.py` returning structured stranded-lane records, built on `describe_lane` for the holds-work half and adding the one named reachability question for the landing half, with no printing and no exit codes, and a docstring naming the convergence point with `44wux-qiz50`'s resolver and stating why `holds_work` alone is insufficient.
  - Execution state: performed

- [x] E-03 MAP A STRANDED LANE ONTO THE EXISTING CLASS VOCABULARY IN `attention_contract.py`, and do not invent a parallel one. The authority is `class_of(tree, native_status)` (`:343`) over the per-tree fragments in `CLASS_MAPS` (`:329`, which holds FIVE fragments: `specs`, `plans`, `research`, `backlog`, `releases`), with the five classes `ready/active/blocked/done/parked`.
  NOTE THE `Item` SHAPE CONSTRAINS WHAT A SYNTHETIC ROW CAN CARRY. `Item` (`attention.py:37`) is a `NamedTuple` whose `path` field is documented "repo-relative POSIX", and `render_json` (`:1069`) emits `path` verbatim. A lane's `preserved_worktree` is an ABSOLUTE home path (F-15), so if you choose the synthetic-tree route, `path` MUST be a repo-relative or branch-shaped value, never the recorded worktree. That is a second, independent reason the leak prohibition in E-04 binds here too.
  THE ITEM PROPOSES `blocked` AND THAT IS DEFENSIBLE: a stranded lane cannot proceed without a human act. Adopt it unless E-01's predicate produces a state that genuinely is not blocked (a lane whose work IS merged but whose plan is not yet `executed`, for instance, is arguably `active`). Record the mapping and its reasoning.
  RESPECT THE FAIL-CLOSED SHAPE ALREADY THERE. An unmapped native status raises `UnknownNativeStatus` (`:338`) and the scanner renders it as a VIOLATION rather than defaulting to a class. Whatever fragment or synthetic type you add must keep that property: a lane state nobody mapped must be loud, not silently `ready`.
  MIND THAT `scan()` IS FILE-SHAPED. `attention.scan` (`:325`) is built entirely around `artifact_core.iter_scan_files` (`artifact_core.py:293`) and per-file `_record_for` (`attention.py:781`), so there is no existing route for a non-file-backed item. Choose deliberately between a sixth `CLASS_MAPS` fragment for a synthetic `lanes` tree and a separate lane section joined at render time, and record WHY. Do NOT add `.aw/worktrees` to `SCAN_ROOTS`: the item's ask 4 is explicit that the verdict comes from the run record, and a filesystem walk would rewrite history exactly as `21xig-cog77`'s review measured.
  - Depends on: E-02
  - Expected outcome: a recorded mapping decision placing a stranded lane in an existing class, the unmapped-state-is-a-violation property preserved, a recorded choice between synthetic tree and render-time join with its reasoning, and `SCAN_ROOTS` unchanged.
  - Execution state: performed

### Task group 3: make it loud, machine-readable, and fail-closed

- [x] E-04 REPORT EVERY STRANDED LANE IN `aw attention`, LOUDLY, carrying the facts the item names: the lane branch, the `integration_signal`, the plan id6 it belongs to, and a SAFE rendering of the worktree. Add the REMEDY too, because an alarm with no route trains its own dismissal.
  **DO NOT PRINT `preserved_worktree` AS RECORDED. IT IS AN ABSOLUTE HOME PATH.** This is the one way this plan can do real harm, and it is measured, not supposed: 71 items across the 140 run records carry a `/home/<user>/...` value, and `98xit-miy78`'s review independently measured the same field and FORBADE printing it. `aw attention --json` is consumed and pasted by agents and CI, so D92 binds here at least as hard as on a run summary. Print `preserved_branch` (a git ref such as `aw/lane/03ie04_attempt2`, safe by construction), and render the worktree repository-relative (for example `.aw/worktrees/<lane>`) or omit it. The item's ask for "the worktree path" is satisfied by the relative form; it does not license a home path. Note `integration_detail` embeds an absolute repository path too (`98xit-miy78` F-11), so the same rule applies to any detail text. `aw sanitize --agent` over a CAPTURED render and a captured `--json` payload is the load-bearing V-04 evidence; do not reason about it.
  REUSE `98xit-miy78`'s VOCABULARY, DO NOT CHOOSE A SECOND ONE. Its E-02 picks the screaming red outcome word and its OQ-02 RESOLVED it as `STRANDED`; its E-03 renders the recovery route naming `preserved_branch`. `98xit-miy78` is `Status: reviewed` / `Readiness: go-pending-approval`, so its word is DECIDED even though the code has not landed: use `STRANDED` and say so, rather than treating the choice as open. If you deviate, state why in the plan record.
  NAME THE REMEDY THAT EXISTS TODAY. `44wux-qiz50` would add `aw <host> integrate <id6>`; it is `reviewed`/`go-pending-approval`, so check whether it has landed at execution time and print the verb only if it exists. Until then the honest remedy is the manual one. Do not print a verb that does not exist.
  DO NOT DELETE, MERGE, OR AUTO-RECOVER ANYTHING. The item is explicit: this is about VISIBILITY, and recovery is a human act. The attention spec independently forbids it: it describes `aw attention` as READ-ONLY nine separate times, and G3 states it explicitly.
  - Depends on: E-03
  - Expected outcome: `aw attention` reports each stranded lane with branch, a repository-relative or omitted worktree, `integration_signal` and plan id6, in the loud style using `STRANDED`, naming a remedy that exists, with NO absolute path in either the human or the JSON surface (proven by `aw sanitize --agent` over both), and no mutating action anywhere.
  - Execution state: performed

- [x] E-05 CARRY THE SAME FACT IN THE `--agent` AND `--json` PAYLOADS, in a machine-readable field, because an automated consumer reads that path and a human-only alarm is invisible to every agent that consults the view. `render_json` is at `attention.py:1069`.
  ADD A FIELD, DO NOT REPURPOSE ONE. An existing consumer parsing the payload must not break; the item's own test (e) demands the same fact reach the machine path. `render_json`'s docstring pins a CANONICAL shape (fixed key order, 2-space indent, `ensure_ascii`, LF, final newline), so append rather than reorder, and check whether `SCHEMA_VERSION`/`MAPPING_VERSION` must move: adding a top-level key is a schema change and the payload versions itself deliberately. Record the decision either way.
  THE VALIDITY FLAG AND THE EXIT CODE ARE THE SAME MECHANISM, WHICH DECIDES THIS DESIGN. Measured: `render_json` sets `valid` as `len(drift) == 0` (`:1073`), and every `--check` exit path returns `core.drift_exit_code(drift)` (`attention.py:2674`, `:2746`, `:2749`, `:2958`), which is `1 if any(d.severity != "info")`. So BOTH the payload's honesty and E-06's exit code follow automatically if and only if a stranded lane is emitted as a `Drift` with a non-`info` severity, and NEITHER follows if it is emitted only as an `Item`. That is the whole implementation question for E-05 and E-06 together: an `Item`-only design leaves `valid: true` beside a stranded lane and `--check` at 0, which is the self-contradiction this E-item forbids. Choose deliberately, state the choice, and note that a `Drift` needs a stable rule id (`location<TAB>rule<TAB>detail`, spec F4) which the spec says must be stable for tests and agent remediation.
  - Depends on: E-04
  - Expected outcome: `--agent` and `--json` payloads carry the stranded-lane records in a NEW field with existing fields byte-unchanged, a recorded decision on schema/mapping version, and a recorded mechanism (`Drift` with non-`info` severity, or a stated alternative) that makes `valid` and E-06's exit code agree by construction rather than by a second code path.
  - Execution state: performed

- [x] E-06 MAKE `aw attention --check` EXIT NONZERO WHILE ANY LANE IS STRANDED, so CI and any agent consuming the view cannot report a clean tree over lost work. Today it exits 0 in exactly this state (re-measured at review in the PRIMARY checkout: `aw attention --check` exits 0 with 29 lane branches present); the check path is `attention.run` (`:2457`) with the valid message at `:2498` and `:2716`.
  THIS IS THE HALF `98xit-miy78` DEFERRED TO THIS PLAN. Its OQ-01 declines to change a RUN's exit contract partly because "backlog `13woc-sub95` asks for `aw attention --check` to fail closed on a stranded lane, which gives automation a fail-closed signal without touching the run's exit contract". So this E-item is load-bearing for another plan's recorded decision and must not be quietly dropped to advisory.
  THE MECHANISM IS ALREADY DECIDED BY E-05's MEASUREMENT: every `--check` return is `core.drift_exit_code(drift)`, so emitting the stranded lane as a non-`info` `Drift` gives the nonzero exit with NO change to the exit logic at all, and an `info` severity would NOT fail the gate (`artifact_core.drift_exit_code:405` exempts exactly `info`). Do not add a parallel exit path beside `drift_exit_code`; that would be a second definition of validity, which is the duplication this plan's own conventions forbid.
  THERE ARE TWO EARLY-RETURN PATHS THAT MUST NOT SILENTLY PASS. `attention.run` returns 0 with "the view is valid" at `:2498` when the directory is not a project dir, before any scan. Decide whether a lane check applies there and say so; do not leave a route that reports a clean view without having looked.
  DISTINGUISH THE UNKNOWN FROM THE STRANDED when deciding the code. E-01 requires an UNKNOWN state; whether an unanswerable git question should fail the check or merely warn is a real decision, and the severity vocabulary gives you the lever (`info` cannot fail, `warning` and `error` do). Fail-closed is the safer default and matches the item's ask 3; if you choose otherwise, record why and name the severity you used.
  DO NOT LET A LIVE RUN FAIL THE CHECK. A driver run in progress legitimately owns a lane, and a `--check` that reds during every normal run is a check that gets bypassed.
  - Depends on: E-05
  - Expected outcome: `--check` exits nonzero with a stranded lane and 0 without one, a live run's lane never causing a failure, and a recorded decision on whether an UNKNOWN fails or warns.
  - Execution state: performed

### Task group 4: prove both directions on fixtures

- [x] E-07 PROVE THE PREDICATE ON FIXTURES, INCLUDING EVERY CASE THAT MUST **NOT** FIRE, since a false positive here destroys the alarm's value. The item's test list is the minimum: (a) a fixture repo with a lane branch holding commits not in `main` and a non-`executed` plan IS reported; (b) `--check` exits nonzero in that state; (c) a lane whose work IS merged and whose plan IS `executed` is NOT reported; (d) a lane belonging to a run whose `driver.lock` names a LIVE pid is NOT reported; (e) the `--agent`/`--json` payloads carry the same fact; (f) the reported detail comes from the run record rather than a filesystem audit.
  CASE (c) IS THE ONE MOST LIKELY TO FAIL, AND IT MUST BE BUILT THE WAY THE RUNNER BUILDS A LANE. Per F-6b, a `holds_work`-based predicate passes cases (a) and (b) while failing (c) for every recovered lane. So construct the fixture as `git worktree add -b aw/lane/<id> <path> <base_sha>`, commit inside the lane, then MERGE it into `main` with `--no-ff`, and assert NOT reported. A fixture built with a bare `git branch` from a branch NAME produces a different creation-reflog entry and can make `commits_ahead` read 0 for the wrong reason, so the test would pass while the predicate stays broken; review hit exactly that and had to rebuild the fixture. Say in the test which construction you used and why.
  TEST (f) IS THE HARD ONE AND MUST BE DONE AS THE ITEM SPECIFIES: recover the lane, then show the HISTORICAL run still reports what it did at the time. A filesystem-derived verdict rewrites history, which is precisely what `21xig-cog77`'s review measured when re-auditing a recovered run reported it clean because the recovery had moved the plan. Note the TENSION with case (c) and resolve it explicitly in the test names: (c) says a recovered lane is NOT a current attention item, while (f) says a historical run's own record still reports what happened. Both are correct because they answer different questions, and a reader must be able to see that from the tests rather than suspect a contradiction.
  ADD AN EIGHTH CASE: NO ABSOLUTE PATH IN EITHER SURFACE. Assert that neither the human render nor the `--json` payload contains the fixture's absolute worktree string, using a fixture whose recorded `preserved_worktree` IS absolute (that is the real shape: 71 of 140 recorded items). This is the regression guard for F-15 and it must be a test, not only a manual `aw sanitize` run.
  ADD A SEVENTH CASE THE ITEM DOES NOT LIST: the UNKNOWN. A run record naming a branch or worktree that no longer exists must produce a visible UNKNOWN row, not a silent pass. Include the `owner_live is None` variant (a lane with no owner record), since F-18 shows a boolean reading of that field silently misclassifies it.
  FIXTURES ONLY. Do NOT read, mutate, prune or merge any real lane: this repo holds 29 `aw/lane/*` branches, two live lane worktrees (`.aw/worktrees/53yaj-bem32`, which had uncommitted work at review, and `.aw/worktrees/65sib-toz42`), and several agents are working concurrently. A test that touches a real lane could destroy exactly the unintegrated work this plan exists to protect. Build synthetic run records and synthetic branches in a throwaway repo, the way `tests/test_runner_shared.py` already builds repo fixtures.
  - Depends on: E-06
  - Expected outcome: eight fixture cases passing (the item's six plus UNKNOWN plus no-absolute-path), case (c) built by an actual `worktree add -b` plus `--no-ff` merge with the construction stated, the recovered-lane historical-report case done by actually recovering a fixture lane, the (c)-versus-(f) distinction visible in the test names, and no real lane read or modified.
  - Execution state: performed

## Project conventions discovered (Step 0)

- THE DATA IS ALREADY WRITTEN BY BOTH DRIVERS. `preserved_worktree`/`preserved_branch`/`preserved_lane_id`/`preserved_disposition` at `oc_runipd.py:6893-6900` and `agy_runipd.py:3936-3943`; `integration_signal`/`integration_detail` at `oc_runipd.py:6688-6690` and `agy_runipd.py:3742-3744`. This is a reader problem. Every one of these line numbers drifted in one day; re-locate by name.
- AND A LANE READER ALREADY EXISTS, WHICH THE ITEM DID NOT KNOW. `runner_shared._lane_records_from_state` (`:609`), `describe_lane` (`:651`), `format_lane_report` (`:682`), `build_recovery_lane_notice` (`:759`). The docstring at `:612-614` records that `preserved_worktree`/`preserved_branch` were "previously WRITTEN and never READ anywhere in the package; this is the consumer that makes them meaningful." Build on it.
- BUT IT ANSWERS "HOLDS WORK", NOT "LANDED", AND THAT GAP IS THE PLAN'S MAIN TECHNICAL RISK. `commits_ahead` is measured against the lane's OWN creation base (`worktree_lease._lane_base_sha`), so `holds_work` remains True after a successful merge into `main` (measured). The landing question needs `git merge-base --is-ancestor <branch> <target>` and nothing existing asks it.
- `owner_live` IS `Optional[bool]`: `None` when no owner record exists. Treat `None` as UNKNOWN, never as "not live".
- `preserved_worktree` IS AN ABSOLUTE HOME PATH in 71 of the 140 recorded run items, and `integration_detail` embeds an absolute repo path. `98xit-miy78`'s review forbade printing either. `Item.path` is contractually "repo-relative POSIX" (`attention.py:39`). Print branches, not worktrees.
- VALIDITY AND THE EXIT CODE ARE THE SAME MECHANISM. `valid = len(drift) == 0` and every `--check` return is `core.drift_exit_code(drift)`, which exempts only `info`. A non-`info` `Drift` therefore satisfies both E-05's honesty requirement and E-06's exit change with no new code path.
- THE SPEC IS `implemented` AND ENUMERATES `--check`'s FAILURE SET (G3, `:134`, `:201`, F3), so adding a condition is a declared amendment, not a code-only change. It also states `aw attention` is READ-ONLY nine times.
- `integration_signal` STILL HAS ZERO REPORTING CONSUMERS. Its five occurrences are four writes plus one allowlist NAME in `lane_containment.py:197`.
- `aw attention`'s CLASS MAPPING IS ONE PURE FUNCTION. `class_of` (`attention_contract.py:343`) over `CLASS_MAPS` (`:329`, five fragments: specs/plans/research/backlog/releases), and an unmapped status raises `UnknownNativeStatus` (`:338`) rendered as a violation rather than defaulted. Extend it; do not add a second definition of what needs attention.
- `scan()` IS FILE-SHAPED. `attention.scan` (`:325`) walks `artifact_core.iter_scan_files` (`artifact_core.py:293`) over `SCAN_ROOTS` (`:156-172`), which excludes `.aw/worktrees` and `.aw/records/runs`. A non-file item has no existing route, so the join point is a deliberate choice.
- LIVENESS ALREADY HAS A SIGNAL, TWICE. `attention.get_active_runs_map` (`:1768`) inspects only runs holding `driver.lock`; `runner_shared.describe_lane` returns `owner_live` and `owned_by_other_live_process`. Do not invent a third.
- `attention.run` HAS AN EARLY RETURN THAT PRINTS "the view is valid" AND EXITS 0 BEFORE SCANNING, when the directory is not a project dir (`:2498`). E-06 must decide explicitly whether the lane check applies there.
- THERE IS NO LANE-LISTING VERB. The only `lanes` subcommand is `normalize-lanes`, which renames comms quarantine lanes and is unrelated. `aw doctor --lanes` was DESIGNED AND RETIRED UNBUILT with `86juy-git27` (superseded), a fact `describe_lane`'s own docstring at `:653-655` still cites.
- `98xit-miy78` OWNS THE VOCABULARY AND ITS WORD IS ALREADY DECIDED: OQ-02 resolved as `STRANDED`, and the plan is `reviewed`/`go-pending-approval`. Use `STRANDED`; the choice is not open.
- `44wux-qiz50` OWNS THE REMEDY (`aw <host> integrate <id6>`) and an overlapping lane resolver, and is `reviewed`/`go-pending-approval` (NOT `no-go`), as is its dependency `23cok-mih99`, whose own dependency `56pah-vup83` is `executed`. It may land first. Design for convergence, and adopt its resolver if it has landed.
- `23cok-mih99` E-01 ADDS A NEW NON-TERMINAL ITEM STATUS (`integration-deferred`), so any predicate keyed on item status must read the runner's own vocabulary rather than hardcode today's set.
- FILE CONTENTION ON THE ATTENTION MODULES: `23nez-zab52` and `54nir-rav74` declare `attention_contract.py`, `88jas-biy10` declares `attention.py`. None reports lanes.
- Shared checkout, 28 live lane branches, concurrent graduations. Fixtures only, and the suite runs BARE.

## Findings

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-1 | HIGH | the view is blind, re-measured in the PRIMARY checkout | `aw next` prints 8 lines containing "lane", all plan/backlog TITLES; `aw next --check` AND `aw attention --check` both exit 0 while 29 `aw/lane/*` branches exist. The branch count moved 28 -> 29 in one day, so it is perishable. | measured at HEAD `930cfa5b`, unpiped exit codes |
| F-2 | HIGH | zero lane awareness in either module | `attention.py`/`attention_contract.py` grep counts re-run at review and IDENTICAL: `lane` 0/0, `preserved_` 0/0, `integration_signal` 0/0, `stranded` 0/0. The 2 `worktree` and 1 `driver.lock` hits are incidental. | `attention.py:1744`, `:1768` |
| F-3 | HIGH | the scan set cannot see lanes by construction | `SCAN_ROOTS` (verified at `:156-172` exactly) excludes `.aw/worktrees` and `.aw/records/runs`; `scan()` is built on per-file records. | `artifact_core.py:156-172`, `:293`; `attention.py:325`, `:781` |
| F-4 | HIGH | the facts exist on both hosts | Seven write sites for the five fields, one pair per host. Line numbers RE-MEASURED at review, all drifted. | `oc_runipd.py:6688-6690`, `:6893-6900`; `agy_runipd.py:3742-3744`, `:3936-3943` |
| F-5 | HIGH | and `integration_signal` is read by nobody who reports | Five occurrences: four writes plus one allowlist name. | `lane_containment.py:197` |
| F-6 | MEDIUM | **the item's "missing reader" premise is incomplete, and that shrinks the work** | `runner_shared` already reads the `preserved_*` fields in four functions, and its docstring records the written-never-read transition. The true gap is that no REPORTING verb reaches that reader. | `runner_shared.py:609`, `:612-614`, `:651`, `:682`, `:759` |
| F-6b | BLOCKER | **`holds_work` CANNOT ANSWER "DID IT LAND", AND STAYS TRUE FOREVER AFTER A SUCCESSFUL MERGE** | `describe_lane`'s `holds_work` is `state == LANE_HOLDS_WORK`, and `commits_ahead` is `rev-list --count <base_sha>..<head>` where `base_sha` is the commit the lane was CUT FROM (read from the creation reflog). That never compares against `main`. MEASURED on a throwaway repo built the way the runner builds a lane (`git worktree add -b`): after merging the lane into `main` with `--no-ff`, `inspect_lane` still returns `state HOLDS-WORK commits_ahead 1 holds_work True reclaimable False`, while `git merge-base --is-ancestor <branch> main` correctly reports it landed. So a `holds_work`-based predicate reports EVERY recovered lane as stranded permanently, which is E-07 case (c) inverted and the false-positive class the item says destroys the alarm. | `worktree_lease.py:189-190`, `:231-255`, `:308-315`; the pasted experiment |
| F-7 | MEDIUM | both plans the item cites are now SUPERSEDED | `59zas-cow60` -> `20bon-pen51` (commit `32e4b74f`), `21xig-cog77` -> `98xit-miy78`, both 2026-09-08. Neither closes anything; the item's "even with `21xig-cog77` landed" should read `98xit-miy78`. | `aw find plans` on both ids |
| F-8 | MEDIUM | `98xit-miy78` hands this half here BY NAME, and its word is already DECIDED | Its scope line puts the `aw attention` view OUT and cites `13woc-sub95`; `:127` says a lane stranded last week stays invisible with only that plan; `:130` says "`13woc-sub95` covers the attention half"; OQ-01 defers the fail-closed signal to this `--check`. Its OQ-02 is RESOLVED as `STRANDED`, and it is `reviewed`/`go-pending-approval`, so this plan reuses that word rather than treating the choice as open. | `98xit-miy78` scope, `:127`, `:130`, OQ-01, OQ-02 |
| F-9 | MEDIUM | **`44wux-qiz50` IS NOT `no-go`; the plan's premise about it is stale in the direction that matters** | It reads `Status: reviewed` / `Readiness: go-pending-approval`, not `no-go`, and its `Item-Dependencies: executed:23cok-mih99` names a plan that is ALSO `reviewed`/`go-pending-approval` whose own dependency `56pah-vup83` is already `executed`. So the chain awaits human APPROVAL, not unblocking, and `44wux-qiz50` may land BEFORE this plan. Its E-01 reconstructs lane identity from the run record and refuses on `owner_live`; E-02 adds `aw <host> integrate <id6>`. | `44wux-qiz50` and `23cok-mih99` front matter; `aw find plans 56pah-vup83` |
| F-10 | MEDIUM | no lane-listing verb, and one was retired unbuilt | Only `normalize-lanes` exists; `aw doctor --lanes` was designed and retired with superseded `86juy-git27`, as `describe_lane`'s docstring still records. | `cli.py` `normalize-lanes`; `runner_shared.py:653-655` |
| F-15 | BLOCKER | **THE PLAN MANDATES PRINTING AN ABSOLUTE HOME PATH INTO AN AGENT-CONSUMED PAYLOAD** | E-04 originally required printing "the worktree path" as one of four facts. MEASURED: 71 items across the 140 records in `.aw/records/runs/` carry a `preserved_worktree` of the form `/home/<user>/VC/...`. `98xit-miy78`'s review measured the SAME field independently, forbade printing it, and made `aw sanitize --agent` its load-bearing evidence; `integration_detail` embeds an absolute repo path too. `aw attention --json` is pasted by agents and read by CI, and `Item.path` is contractually "repo-relative POSIX", so an absolute worktree would violate both D92 and the payload's own field contract. | 71/140 measured over the live records; `attention.py:37-39`, `:1069`; `98xit-miy78` F-11 |
| F-16 | HIGH | **`valid` AND THE `--check` EXIT CODE ARE ONE MECHANISM, WHICH DECIDES E-05/E-06** | `render_json` computes `valid` as `len(drift) == 0` (`:1073`) and every `--check` return is `core.drift_exit_code(drift)` (`:2674`, `:2746`, `:2749`, `:2958`), which is `1 if any(d.severity != "info")`. So emitting a stranded lane as a non-`info` `Drift` gives BOTH the honest `valid: false` and the nonzero exit with no new exit logic, while an `Item`-only design gives NEITHER. This converts E-05's "decide and record how the two interact" and E-06's exit change into one already-answered implementation question. | `attention.py:1073`, `:2674`, `:2746`, `:2749`, `:2958`; `artifact_core.py:405-415` |
| F-17 | MEDIUM | the spec DOES govern `--check`'s failure set, so OQ-02 is answerable | The attention spec is `implemented` and constrains `--check` in four places: G3 (fail closed on any contract violation), `:134` (exit `drift_exit_code`), `:201` (local and CI observe the same validity), and F3's EXHAUSTIVE enumeration of failure conditions, all per-artifact violations in tracked trees. A stranded lane is not among them, so E-06 amends a closed list in an implemented spec and must declare the file. | the spec's G3, `:134`, `:201`, F3; `- Status: implemented` |
| F-18 | LOW | `owner_live` is THREE-valued, not boolean | `inspect_lane` sets `owner_live = _owner_is_live(owner) if owner else None`, so a lane with no owner record yields `None`. A predicate treating it as a boolean would silently classify an unknown as "not live" and report it, which is the false positive E-01 forbids. | `worktree_lease.py:286-287` |
| F-19 | LOW | `render_json` pins a CANONICAL shape and versions itself | Fixed key order, 2-space indent, `ensure_ascii`, LF, final newline, plus `schema_version`/`mapping_version` in the payload. Adding a top-level key is a schema change that E-05 must decide about deliberately. | `attention.py:1069-1098` |
| F-11 | MEDIUM | a filesystem-derived verdict rewrites history | `21xig-cog77`'s review measured that deriving a verdict from a live-filesystem audit reports a recovered run clean today. That ruling is why ask 4 exists and why `SCAN_ROOTS` must not grow `.aw/worktrees`. | `21xig-cog77:26` |
| F-12 | LOW | a new item status is arriving | `23cok-mih99` E-01 adds `integration-deferred` as non-terminal, so a status-keyed predicate must not hardcode today's set. | `23cok-mih99` E-01 |
| F-13 | LOW | attention-module contention | `23nez-zab52`, `54nir-rav74` declare `attention_contract.py`; `88jas-biy10` declares `attention.py`. None reports lanes. | those plans' `Scope-Paths` |
| F-14 | LOW | the cost figures are unverified from a lane | `$49.42`, the eleven-lane count and `xdr83v_attempt2`'s zero commits need `.aw/records/runs/`, gitignored and absent in a worktree. The corroborating branches exist. E-01 must re-measure. | `.aw/.gitignore` `records/runs/`; `git branch --list 'aw/lane/*'` |

## Proposed changes (ordered, validatable)

1. Decide and record the stranded predicate as TWO questions (holds-work, and did-it-land via the one required reachability check), with live-run, recovered-lane and UNKNOWN cases, and re-measure the cost claims (E-01).
2. Implement it ONCE in `runner_shared.py` on top of `describe_lane` for holds-work, ADDING the reachability question, pure and printless (E-02).
3. Map a stranded lane onto an existing attention class, keeping unmapped-is-a-violation and leaving `SCAN_ROOTS` alone (E-03).
4. Report each stranded lane loudly as `STRANDED` with branch, a repo-relative-or-omitted worktree, signal, id6 and an existing remedy, with NO absolute path (E-04).
5. Carry the same fact in `--agent`/`--json` as a non-`info` `Drift` so `valid` cannot contradict it, with the schema-version decision recorded (E-05).
6. Make `--check` fail closed through the existing `drift_exit_code`, never on a live run's lane, and amend the spec's F3 enumeration (E-06).
7. Prove eight fixture cases including the runner-faithful recovered-lane case, the historical report, the UNKNOWN and the no-absolute-path guard, touching no real lane (E-07).

## Deferred / out of scope (with reason)

- THE CAUSE OF STRANDING. `20bon-pen51` (`integearn-03`) fixes the binary whole-repo suite gate where one pre-existing red test refuses integration for every lane. This plan reports the effect, which will keep occurring for other causes, so the two are independent and neither blocks the other.
- THE END-OF-RUN REPORT. `98xit-miy78` (`integearn-04`) makes a stranded run stop printing a green `COMPLETED`. Its scope is `render_stream.py`; this plan does not touch it, and REUSES its vocabulary rather than duplicating its surface.
- ANY RECOVERY, MERGE, OR DELETION. The item is explicit that recovery is a human act. `44wux-qiz50` (`integpath-04`) owns `aw <host> integrate <id6>`. This plan prints a route and performs nothing.
- A DEDICATED `aw lanes` VERB (the item's ask 6). Deferred deliberately, with two reasons rather than as an oversight. FIRST, `44wux-qiz50` E-02 is adding `aw <host> integrate <id6>` with its own lane resolver, so the natural home for a LISTING is beside that verb (or as its dry-run), and building a separate `aw lanes` now would create the second lane resolver this plan's own "one reader" constraint forbids. SECOND, the alarm plus `--check` closes the loss-of-work hazard, which is the item's actual cost; a browsing verb is convenience. If a maintainer wants it anyway, it is a thin consumer of E-02's function and should be filed as a follow-up.
- ADDING `.aw/worktrees` TO `SCAN_ROOTS`. Refused on the item's ask 4 and on `21xig-cog77`'s measured ruling (F-11): a filesystem-derived verdict rewrites history.
- THE ELEVEN STRANDED LANES THEMSELVES, and the 29 live `aw/lane/*` branches (28 at authoring, so re-count). This plan does not prune, merge, audit or touch any of them; two have in-repo worktrees and one had uncommitted work at review, and other agents are working concurrently. If E-01's measurement finds a lane holding unintegrated work, REPORT it to the maintainer; do not recover it inside this plan.
- CHANGING A RUN's EXIT CONTRACT. `98xit-miy78` OQ-01 deliberately left that alone and pointed at this plan's `--check` instead. Honor that division.
- THE `interrupted`-VS-`approved` AND `integration-blocked`-VS-`executed` DISCREPANCY ROWS in `aw runs`. Different surface, owned by `53tut-bik69` and `15gog-puf24` (from backlog `28qan-fab62`).

## Scope check

- Over-scope: none. One predicate, one reader function, one class mapping, one report section, one payload field, one exit code, one spec amendment, one fixture suite.
- Scope-Paths justification: `agent_workflows/attention_contract.py` holds `class_of` (`:343`), `CLASS_MAPS` (`:329`) and `UnknownNativeStatus` (`:338`) that E-03 must extend without weakening; `agent_workflows/attention.py` holds `Item` (`:37`), `scan` (`:325`), `render_json` (`:1069`), `run` (`:2457`) and the valid-view messages (`:2498`, `:2716`) that E-04/E-05/E-06 change, plus `get_active_runs_map` (`:1768`) whose liveness signal E-01 reuses; `agent_workflows/runner_shared.py` holds the existing lane readers (`:609`, `:651`, `:682`, `:759`) that E-02 builds on so the predicate lives with the lane vocabulary rather than in the view; `tests/test_attention.py` and `tests/test_runner_shared.py` are the two suites whose fixtures E-07 extends, split the same way the code is; and the attention spec is declared because E-06 amends F3's `--check` failure enumeration (OQ-02, resolved at review). Note E-01/E-02 must READ `worktree_lease.py` (`inspect_lane`, `_lane_base_sha`) to understand what `commits_ahead` measures, but it is deliberately NOT in scope: the reachability question belongs beside the predicate in `runner_shared`, and changing lease internals would collide with the runners.
- Under-scope, stated rather than left as `none`: this plan builds no `aw lanes` verb, performs no recovery or merge, changes no gate, changes no run exit code, does not extend `SCAN_ROOTS`, does not touch the `aw runs` discrepancy table, does not read or modify any real lane, does not modify `worktree_lease.py`, and amends the attention spec ONLY additively (one failure condition), leaving the READ-ONLY guarantee and every existing clause intact.

## Required tests / validation

- EIGHT FIXTURE CASES (E-07), each named and each output pasted: reported-when-stranded; `--check` nonzero; merged-and-executed NOT reported (built runner-faithfully); live-`driver.lock` lane NOT reported; payload carries the fact; historical report survives recovery; UNKNOWN visible (including `owner_live is None`); no absolute path in either surface.
- THE RECOVERED-LANE CASE MUST BE BUILT WITH `git worktree add -b` AND MERGED `--no-ff`, with the construction stated, because a `git branch`-from-a-name fixture can pass for the wrong reason (review measured this and had to rebuild it).
- A DIRECT DEMONSTRATION THAT `holds_work` ALONE IS INSUFFICIENT: paste `inspect_lane`'s output for a fixture lane BEFORE and AFTER it is merged into `main`, showing `holds_work` unchanged, alongside the reachability answer changing. This is the evidence that the predicate asks the second question.
- THE HISTORICAL-REPORT CASE DONE BY ACTUAL RECOVERY of a fixture lane, not by assertion, since that is the property `21xig-cog77`'s review found violated by a filesystem audit.
- BEFORE AND AFTER `aw attention --check` EXIT CODES, measured UNPIPED (`cmd >/dev/null 2>&1; echo $?`): 0 at HEAD in a stranded-lane fixture, nonzero after. Both pasted. Also paste the not-a-project-dir early-return path's behavior, per E-06.
- THE LOUD OUTPUT PASTED VERBATIM, showing the branch, the repo-relative-or-omitted worktree, `integration_signal` and plan id6 on one row, plus the remedy string, so a reviewer can judge whether it screams.
- THE `--agent` AND `--json` PAYLOADS pasted before and after, showing the NEW field, existing fields byte-unchanged, `valid: false` beside a stranded lane, and whether `schema_version`/`mapping_version` moved.
- A GREP OVER BOTH CAPTURED SURFACES PROVING NO `/home/` SUBSTRING, in addition to `aw sanitize --agent`, since the payload is the artifact agents paste.
- ONE-READER PROOF: show by object identity or by grep that the stranded predicate exists in exactly one place and that `attention.py` calls it rather than reimplementing it.
- VOCABULARY PROOF: paste the word used, which should be `STRANDED` (decided by `98xit-miy78`'s resolved OQ-02), and if you deviated, state why.
- SPEC AMENDMENT PROOF: paste the diff of the amended F3 (and `:134` if touched), confirm no existing clause was weakened and the READ-ONLY language is intact, and state the reason in the plan record.
- NEGATIVE PROOF THAT NO REAL LANE WAS TOUCHED: `git branch --list 'aw/lane/*' | wc -l` and `git worktree list` before and after, identical, plus `git status --porcelain` clean of unexpected paths. At review the counts were 29 branches and 2 in-repo lane worktrees; measure your own.
- `python3 -m pytest` BARE, before and after, both summary lines pasted and the failure-set DELTA stated explicitly. Criterion: AFTER minus BEFORE is EMPTY, never an absolute count. Baseline measured in the PRIMARY checkout at review: `1 failed, 5919 passed, 3 skipped, 2 xfailed`, the failure being `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose`, which is ENVIRONMENTAL (189 untracked `opencode-recovery/*.md` files belonging to another party). Inside a lane worktree many more failures are environmental because several tests read live repo state; say which tree you ran in and judge on the delta.
- `aw ipd lint --phase pre-transition` conforming, pasted.
- `aw sanitize --agent` clean, run over a CAPTURED render and a CAPTURED `--json` payload, not only over the tree. This is load-bearing rather than routine: `preserved_worktree` is absolute in 71 of 140 recorded items, so the sanitizer is checking a real hazard this plan could introduce. Record what it said.

## Spec / documentation sync

THE SPEC FILE IS NOW DECLARED IN `Scope-Paths`, changed at review. The plan originally declared none and asked a reviewer to check the choice; the reviewer checked and the choice was wrong.

WHY THE AMENDMENT IS REQUIRED, quoting rather than characterizing. `.aw/records/specs/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` is `- Status: implemented` and governs `--check` in four places: G3 requires it to "FAIL CLOSED on any contract violation"; `:134` defines it as "validate all trees, emit `Drift` records, exit `drift_exit_code` (0 clean / 1 any violation; 2 could-not-run)"; `:201` requires that "Local and CI observe the same validity result"; and F3 gives an EXHAUSTIVE enumeration of the conditions it fails on, all of them per-artifact contract violations in tracked record trees. A stranded lane is none of those, so E-06 adds a failure condition to a closed list in an implemented spec. That is a contract change, and the repository rule is that a plan changing behavior a spec describes carries the amendment in the same change and declares the file. See OQ-02, now resolved on this evidence.

WHAT THE AMENDMENT MUST SAY, and its limits. Extend F3 (and `:134`'s parenthetical if the wording requires it) to admit an unintegrated-lane condition, stating that the fact comes from the RUN RECORD rather than from a filesystem walk, so the spec cannot later be read as licensing a `SCAN_ROOTS` growth. Do NOT weaken any existing clause: this is additive, no previously-failing condition stops failing, and `:201`'s local-equals-CI property holds because both sides run the same predicate over the same records. Do NOT touch the READ-ONLY guarantee, which the spec states nine times and G3 restates; this plan performs no writes and the spec text must keep saying so.

THE CLASS-MAPPING HALF NEEDS NO SPEC CHANGE, and the distinction is worth keeping: the five-value class vocabulary is already spec-described and E-03 adds no sixth class, so extending `CLASS_MAPS` is the same kind of code-level extension `23nez-zab52` performs. Only the `--check` failure enumeration is spec-governed here.

DOCUMENTATION THAT MUST CHANGE EITHER WAY: `aw attention`'s own help text should say that it reports stranded lanes and that `--check` fails on them, because an operator cannot infer a new failure condition from silence. This is operator-facing prose: write no em or en dashes.

`runner_shared`'s NEW FUNCTION MUST CARRY THE CONVERGENCE NOTE from E-02, naming `44wux-qiz50`'s resolver as the intended merge point, so the next reader does not fork a second lane resolver. That module already uses its docstrings this way (`:515-517`, `:558`), so follow the local habit.

## Open questions

### OQ-01: Is a stranded lane `blocked`, or does it need a class of its own?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AS `blocked`, WITH ONE STATED EXCEPTION FOR E-03 TO HANDLE. The item proposes `blocked` and the vocabulary supports it: a stranded lane cannot proceed without a human act, which is what `blocked` means everywhere else in the view. Inventing a sixth class is refused because the item's own hard constraint is that `attention_contract` must not grow a second definition of what needs attention, and because every consumer of the class vocabulary (renderers, the board, the JSON payload) would need teaching. THE EXCEPTION: E-01's predicate may yield a lane whose work IS merged but whose plan is not yet `executed`, which is not blocked but mid-flight, and `active` fits it better. E-03 must therefore record a mapping per predicate outcome, not one blanket class. This is resolved rather than open because the default is decided and the one ambiguous case has an owner.

### OQ-02: Does `--check` failing on a lane change a spec-governed contract?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AT REVIEW BY READING THE SPEC, which the plan cited but did not quote, and the answer is that the spec DOES constrain this and the amendment IS required. The attention spec (`20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md`, `- Status: implemented`) does not merely describe `--check` in passing: G3 requires it to "FAIL CLOSED on any contract violation", `:134` defines it as "validate all trees, emit `Drift` records, exit `drift_exit_code` (0 clean / 1 any violation; 2 could-not-run)", `:201` requires that "Local and CI observe the same validity result", and F3 ENUMERATES the exhaustive list of conditions on which it fails closed, every one of which is a per-artifact contract violation in a tracked record tree. A stranded lane is not in that list and is not that KIND of thing: it is not a malformed artifact, it is unintegrated work. So making `--check` fail on it adds a failure condition to a closed enumeration in an `implemented` spec, and the repository's rule is explicit that a plan changing behavior a spec describes SHOULD carry the amendment in the same change and MUST declare the spec file in `Scope-Paths`.
  WHAT THIS PLAN THEREFORE DOES, changed at review: the spec path is now DECLARED in `Scope-Paths`, and E-06 amends F3 (and `:134`'s parenthetical if needed) to admit the new condition, with the reason recorded in the spec-sync section. Note this is an ADDITION to what `--check` refuses, not a weakening: no previously-failing condition stops failing, and `:201`'s local-equals-CI property is preserved because both run the same predicate over the same run records. Position (a) in the earlier framing is REJECTED on the evidence; the spec's own enumeration is what settles it.
  Non-blocking is retained and is now better grounded: the reporting half (E-04, E-05) delivers value under either answer, and the amendment is a declared, additive edit rather than an open question. Nothing here decides the maintainer's own approval of the plan.

### OQ-03: Should this plan wait for `98xit-miy78` and `44wux-qiz50`?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: NO, AND THE REASONS ARE ASYMMETRIC PER PLAN. `98xit-miy78` is a SOFT precedence: it lands the first `integration_signal` reader, picks the red outcome word, and its OQ-01 defers the fail-closed signal to this plan's `--check`, so if it lands first this plan simply reuses its word. If it does NOT land first, E-04 picks a word and records it for `98xit-miy78` to converge on, which is a smaller cost than blocking. `44wux-qiz50` cannot be waited on at all: it reads `Readiness: no-go` and depends on `executed:23cok-mih99`, which itself depends on `executed:56pah-vup83`, so the chain is `23cok-mih99` -> `44wux-qiz50`, and gating a release-blocking visibility fix behind a no-go plan would leave the loss-of-work hazard open indefinitely. E-02 therefore designs for CONVERGENCE (a resolver that can be replaced by deletion) rather than dependence, and `Item-Dependencies` is `none` deliberately. `20bon-pen51` is fully independent: it removes one cause, this reports every cause.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the written predicate, expressed as TWO NAMED QUESTIONS over named run-record fields, and show the live-run exclusion (stating how three-valued `owner_live` is handled), the recovered-lane exclusion and the UNKNOWN case each stated. Paste the direct demonstration that `holds_work` cannot answer landing: `inspect_lane` output for a fixture lane before and after merging it into `main`, plus the reachability answer for both. Name which liveness signal was reused and cite it. Name the integration TARGET the reachability question uses and the fallback. Paste the re-measurement of the three cost claims (`79boq-raf31`'s two lane costs, the stranded-lane count, `xdr83v_attempt2`'s commit count) with the commands and their actual output; if any figure does not reproduce, state the corrected number.
  - Observed evidence: **THE PREDICATE, AS TWO NAMED QUESTIONS OVER NAMED RUN-RECORD FIELDS.** Recorded in code at `runner_shared.py`, section header `STRANDED LANES: the reporting predicate`, and implemented as `classify_lane_integration`.
    QUESTION 1, "DOES THIS LANE HOLD WORK?" Answered by `describe_lane(repo, lane)`, which returns `holds_work` / `commits_ahead` / `dirty` / `owner_live` / `owned_by_other_live_process`. Its INPUTS come from the run record, never the filesystem: `preserved_branch`, `preserved_worktree`, `preserved_lane_id`, `preserved_base`, `preserved_disposition` (read back by `_lane_records_from_state`), plus `integration_signal` on the ITEM and `integration_detail` on `item["attempts"][-1]` (read there because it is absent from the item, and tolerated as missing).
    QUESTION 2, "HAS THAT WORK REACHED THE INTEGRATION TARGET?" Answered by the ONE added git question, `lane_work_has_landed` -> `git merge-base --is-ancestor <branch> <target>`. Nothing existing asks it.
    **THE MEASUREMENT PROVING `holds_work` CANNOT ANSWER LANDING**, run on a throwaway repo built the way the runner builds a lane (`git worktree add -q -b aw/lane/demo01 <path> <base>`, commit inside, then `git merge --no-ff` into `main`):
    ```
    BEFORE MERGE: inspect_lane -> state=HOLDS-WORK commits_ahead=1 holds_work=True reclaimable=False owner_live=None
    BEFORE MERGE: git merge-base --is-ancestor aw/lane/demo01 main -> rc=1 (NOT LANDED)
    AFTER  MERGE: inspect_lane -> state=HOLDS-WORK commits_ahead=1 holds_work=True reclaimable=False owner_live=None
    AFTER  MERGE: git merge-base --is-ancestor aw/lane/demo01 main -> rc=0 (LANDED)
    ```
    `holds_work` is IDENTICAL across the merge; only the reachability answer changed. F-6b reproduced exactly. The same measurement is now a permanent regression test (`test_a_MERGED_lane_is_NOT_stranded_and_holds_work_alone_would_get_it_WRONG`).
    **LIVE-RUN EXCLUSION, AND THE THREE-VALUED FIELD.** Reused signals, no third liveness test invented: `describe_lane`'s `owner_live` / `owned_by_other_live_process` (from `worktree_lease.inspect_lane` + `lane_owned_by_other_live_process`), and `run_viewer.driver_holder_state(run_dir) == HOLDER_LIVE` (`driver.lock` acquirability, the same signal `attention.get_active_runs_map` consumes). `owner_live` is `Optional[bool]` and is `None` when no owner record exists, so the code tests `owner_live is True` and NEVER truthiness; `None` is an UNKNOWN owner and does not suppress the report. Pinned by `test_owner_live_None_is_an_UNKNOWN_owner_and_never_a_not_live`.
    **RECOVERED-LANE EXCLUSION.** `landed is True` -> `LANDED`, `needs_attention False`. Pinned by `test_a_MERGED_lane_is_NOT_stranded...` and `test_a_MERGED_lane_does_not_fail_the_check`.
    **THE UNKNOWN.** `lane_work_has_landed` returns THREE values: `None` when the branch does not resolve, the target does not resolve, or git exits other than 0/1. A lane that HOLDS work with `landed is None` classifies `UNKNOWN`, stays visible, and FAILS the check (severity `error`). Pinned by `test_a_holding_lane_whose_target_does_not_resolve_is_UNKNOWN`.
    **THE INTEGRATION TARGET AND ITS FALLBACK.** `LANE_INTEGRATION_TARGET_FALLBACK = "HEAD"`, and the reason is stated rather than assumed: `runner_shared.integrate_lane_branch` performs a bare `git merge --ff-only` / `--no-ff` IN THE MAIN CHECKOUT, so the branch that checkout has checked out is literally what a lane merges into. `HEAD` is therefore the honest default, and the parameter is overridable (the tests pass `target="main"` explicitly).
    **THE COST CLAIMS: TWO RE-MEASURED, ONE NOT MEASURABLE FROM HERE, AND THE DIFFERENCE IS STATED RATHER THAN GLOSSED.** `.aw/records/runs/` is gitignored and does NOT exist in this lane worktree (`ls -la .aw/records/runs` -> `No such file or directory`), and this turn's sandbox refuses reads of the primary checkout, so the two DOLLAR figures ($16.59 + $32.83 = $49.42) could not be verified and are NOT restated as verified. What IS measurable from the shared git object store, and was:
    ```
    $ git rev-list --count main..aw/lane/xdr83v_attempt2
    0
    $ git rev-list --count main..aw/lane/79boq-raf31
    2
    ```
    So `xdr83v_attempt2` holding ZERO commits REPRODUCES exactly as the plan claims (and `git merge-base --is-ancestor aw/lane/xdr83v_attempt2 main` reports LANDED, i.e. `ahead_of_main=0 merged=yes`), and `79boq-raf31` still holds 2 unmerged commits, corroborating that its work never landed.
    **THE LANE COUNT IS WORSE THAN THE PLAN'S ELEVEN, RE-MEASURED IN THIS LANE:** 38 `aw/lane/*` branches exist (39 counting this plan's own), 25 are merged into `main`, and **14 hold commits NOT reachable from `main`**: `79boq-raf31` (2), `86juy-git27` (26), `55fey-kov10` (22), `46gir-foh77` (16), `37god-baq45` (1), `58vog-kom81` (2), `34mub-hud84` (3), `43qeb-fip42` (3), `83soz-xef26` (3), `47sav-zer94` (1), `49tov-xit60` (10), `10mey-yew84`, `upgtest` (3), `56hip-xaj94` (2). Per this plan's own instruction this is REPORTED and NOT recovered here; it is also the live proof the predicate answers a real question.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the new `runner_shared` function's signature and docstring, showing it takes a repo root plus run record(s), returns structured records, and PRINTS NOTHING and exits nothing. Show by quotation that it calls `describe_lane` for the holds-work half rather than reimplementing `commits_ahead`/`dirty`/`owner_live`, AND show the added reachability call, stating whether it went in a new helper or into `describe_lane` and why. Paste the docstring sentence recording that `holds_work` alone is insufficient, so a later reader does not undo it. Paste the docstring's convergence note naming `44wux-qiz50`'s resolver, and state whether `44wux-qiz50` had landed at execution time.
  - Observed evidence: **SIGNATURE AND DOCSTRING** (`agent_workflows/runner_shared.py`), takes a repo root plus a lane record, returns a structured dict, prints nothing and exits nothing:
    ```
    def classify_lane_integration(
        repo: Path,
        lane: dict[str, Any],
        *,
        target: str = LANE_INTEGRATION_TARGET_FALLBACK,
    ) -> dict[str, Any]:
        """Classify ONE recorded lane as `STRANDED` / `LANDED` / `EMPTY` / `LIVE` / `UNKNOWN`.
    ```
    and the run-record-level reader that consumes an iterable of run records:
    ```
    def stranded_lane_records(
        repo: Path,
        states: Any,
        *,
        target: str = LANE_INTEGRATION_TARGET_FALLBACK,
        attention_only: bool = True,
    ) -> list[dict[str, Any]]:
    ```
    NO PRINTING, NO EXIT CODES, NO ARGPARSE: `grep -n "print(\|sys.exit\|argparse" ` over the three new functions' bodies matches nothing; the only I/O is `_run_git` reads and `describe_lane`.
    **IT CALLS `describe_lane` RATHER THAN REIMPLEMENTING IT.** First statement of the body: `described = describe_lane(repo, lane)`, and `commits_ahead` / `dirty` / `owner_live` / `owned_by_other_live_process` are READ from that dict, never recomputed (the returned record is literally `dict(described)` plus the new keys).
    **THE REACHABILITY CALL, AND WHERE IT WENT.** `landed = lane_work_has_landed(repo, str(branch), target=target)`. It went into a NEW HELPER, not into `describe_lane`, and the docstring states why: `describe_lane`'s body is pinned byte-for-byte against `tests/fixtures/runner_shared_premove_fingerprints.json` (captured at HEAD `1ecc5891`) to prove it was a pure move out of the two runners, so editing it would break that proof for a reason unrelated to what the proof is about. That is the same reasoning `lane_records_including_sweep` already records for `_lane_records_from_state`, so it follows the local habit rather than inventing one.
    **THE DOCSTRING SENTENCE PRESERVING THE FINDING**, so a later reader cannot undo it: "`holds_work` ALONE IS INSUFFICIENT AND MUST NOT BE TREATED AS SUFFICIENT BY A LATER READER. It is computed against the lane's OWN creation base, so it stays True forever after a successful merge (measured; see this section's header). A `holds_work`-only predicate reports every recovered lane as stranded permanently."
    **THE CONVERGENCE NOTE, AND `44wux-qiz50`'s STATE AT EXECUTION TIME.** The docstring's closing paragraph: "CONVERGENCE NOTE (`13woc-sub95` ask 5 / plan `28har-haj56` E-02). Plan `44wux-qiz50` (`integpath-04`) builds a lane RESOLVER for `aw <host> integrate <id6>` ... It was still `pending` when this landed, so this reader stands alone; when it lands, ITS resolver is the intended merge point and the lane-identity half here should be replaced by DELETION rather than by a rewrite. Do not fork a second lane resolver."
    MEASURED AT EXECUTION: `aw find plans 44wux-qiz50` -> `pending       44wux-qiz50  integpath       .aw/records/plans/pending/20260906-integpath-04-44wux-qiz50-add-an-integrate-verb-and-make-resume-merge-finished-lanes-i.ipd.md`. So it had NOT landed, and `aw integrate` does not exist (`aw integrate --help` -> `invalid choice: 'integrate'`); its resolver was therefore not available to adopt, and the remedy string honestly names the manual route instead of a nonexistent verb.
    ONE-READER PROOF: `test_the_predicate_has_exactly_ONE_definition` asserts `attention.py` CALLS `rs.stranded_lane_records(` and that neither `merge-base` nor `--is-ancestor` appears anywhere in `attention.py`, so the landing question exists in exactly one module.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the mapping decision PER predicate outcome (not one blanket class) with its reasoning, and paste the code showing an unmapped lane state still raises rather than defaulting to a class. Paste the recorded choice between a synthetic tree and a render-time join with its reason. Paste `git diff` over `artifact_core.py` proving `SCAN_ROOTS` is unchanged.
  - Observed evidence: **THE MAPPING IS PER PREDICATE OUTCOME, NOT ONE BLANKET CLASS**, added as a sixth `CLASS_MAPS` fragment in `attention_contract.py` and reasoned per row in the comment above it:
    ```
    _LANES_MAP: Dict[str, str] = {
        "STRANDED": BLOCKED,
        "UNKNOWN": BLOCKED,
        "LIVE": ACTIVE,
        "LANDED": DONE,
        "EMPTY": DONE,
    }
    ```
    REASONS, quoting the recorded comment: STRANDED -> `blocked` because "it cannot proceed without a human act ... which is what `blocked` means everywhere else in this view"; UNKNOWN -> `blocked` to "fail closed: a human must look"; LIVE -> `active` because "a live process owns the lane, so work is EXPLICITLY in progress, which is this contract's own definition of `active`" and because "a view that reds during every normal driver run is a view operators learn to ignore"; LANDED and EMPTY -> `done`. OQ-01's ASSIGNED AMBIGUOUS CASE (a lane whose work IS merged but whose plan is not yet `executed`) is resolved EXPLICITLY and the reason recorded: it stays `done`, because "the plan has its own row in the `plans` tree and is already reported there, so classing the lane `active` too would double-count one piece of work as two attention items." No sixth attention class was introduced.
    **UNMAPPED-STATE-IS-A-VIOLATION IS PRESERVED**, because the fragment routes through the SAME `class_of`, which raises rather than defaulting:
    ```
    $ python3 -m pytest tests/test_attention.py -k "unmapped_one_RAISES" ... 1 passed
    ```
    `test_a_stranded_lane_maps_to_an_existing_class_and_an_unmapped_one_RAISES` asserts each of the five states maps as above AND that `A.class_of("lanes", "FROBNICATED")` raises `A.UnknownNativeStatus`. `test_the_lanes_fragment_is_TOTAL_over_the_predicates_states` additionally pins `set(A.CLASS_MAPS["lanes"].keys()) == set(rs.LANE_REPORT_STATES)`, so a state added to the predicate cannot silently go unmapped.
    **THE RECORDED CHOICE: A RENDER-TIME JOIN, NOT A SCANNED TREE, WITH THE REASON.** From the code comment: "THE TREE IS SYNTHETIC AND HAS NO `TreePolicy` ENTRY, DELIBERATELY. Every other fragment here keys a tracked directory that `iter_scan_files` walks; a lane exists only as a git branch plus a run-record field, so no scanned FILE may ever classify as `lanes` and adding it to `TREE_POLICY` would invite a `SCAN_ROOTS` growth over `.aw/worktrees`, which `13woc-sub95` ask 4 and `21xig-cog77`'s measured ruling both forbid." The fragment nonetheless lives in `attention_contract` rather than as a parallel lookup in `attention.py` precisely so the unmapped case stays LOUD through one `class_of`. The lanes themselves join in `attention.run` after the artifact filters, as `Drift` records.
    **`SCAN_ROOTS` UNCHANGED, PROVEN BY DIFF:**
    ```
    $ git diff --stat agent_workflows/artifact_core.py
    (no output)
    ```
    and `test_scan_roots_are_unchanged_so_no_filesystem_walk_decides_this` asserts neither `worktrees` nor `records/runs` appears in `SCAN_ROOTS` as a standing regression guard.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the ACTUAL `aw attention` output for a stranded-lane fixture whose recorded `preserved_worktree` IS an absolute path, showing branch, the repo-relative-or-omitted worktree, `integration_signal` and plan id6 on one row plus the remedy string. PROVE NO LEAK: paste a grep for `/home/` over the captured human render AND the captured `--json` payload returning nothing, plus `aw sanitize --agent` over both. Paste `98xit-miy78`'s resolved word and confirm this surface uses it. State whether the printed remedy verb exists at execution time. Confirm by inspection that no code path deletes, merges or moves anything.
  - Observed evidence: **THE ACTUAL `aw attention` OUTPUT** for a stranded-lane fixture whose recorded `preserved_worktree` IS an absolute home-directory path of the real recorded shape (`<HOME>/VC/proj/.aw/worktrees/lane01`, assembled at runtime rather than written as a literal so the leak-sanitizer stays green on the test file, and elided here for the same reason: the sanitizer correctly failed this very evidence block on its first draft):
    ```
    VIEW INVALID: contract violations must be resolved before this board is authoritative.
      ! aw/lane/lane01: attention.lane-stranded: STRANDED lane; plan lane01; 1 commit(s) beyond base; integration_signal=suite-failed; worktree .aw/worktrees/lane01; run run-20260917T000000Z-1: the lane holds work that is NOT reachable from HEAD. Recover it by hand: `git log main..<branch>` to see the work, then merge that branch (no `aw integrate` verb exists yet).

    ## active (1)
    - [research] .agents/docs/research/20260808-r-00-def456-r.survey.md (active)
    ## ready (2)
    - [specs] .agents/docs/specs/s.md (approved)
    - [plans] .agents/plans/pending/20260808-x-01-abc123-p.md (draft)
    ## STRANDED LANES (1): work that never reached the integration target
    - aw/lane/lane01: STRANDED lane; plan lane01; 1 commit(s) beyond base; integration_signal=suite-failed; worktree .aw/worktrees/lane01; run run-20260917T000000Z-1: the lane holds work that is NOT reachable from HEAD. Recover it by hand: `git log main..<branch>` to see the work, then merge that branch (no `aw integrate` verb exists yet).
    ```
    ONE ROW CARRIES ALL FOUR FACTS PLUS THE REMEDY: the branch (`aw/lane/lane01`), a REPOSITORY-RELATIVE worktree (`.aw/worktrees/lane01`), the `integration_signal` (`suite-failed`), the plan id6 (`plan lane01`), and the remedy string.
    **THE LEAK PROOF, RUN NOT REASONED.** Captured render + captured `--json` payload + captured `--agent` payload written to `.aw/state/lane-submissions/.../evidence/`, then:
    ```
    $ grep -n "/home/" evidence/*.txt evidence/*.json
    grep rc=1 (1 = no match, which is the pass)
    ```
    and the deterministic sanitizer over those CAPTURED surfaces (committed into a throwaway git repo, since `aw sanitize` requires one):
    ```
    $ aw sanitize <captured-surfaces-repo> --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}
    exit=0
    ```
    IT SAID NOTHING ABOUT WORKTREE PATHS, because none is present: the absolute value never leaves `runner_shared`, and `lane_worktree_display` returns a repo-relative path or None. `test_neither_surface_contains_an_ABSOLUTE_path` asserts both surfaces lack the absolute string AND lack `/home/` while still containing `.aw/worktrees/lane01`, so this is a permanent regression guard rather than a one-time check. `integration_detail` (which embeds an absolute repo path) is read into the record but is NOT rendered into either surface.
    **THE VOCABULARY.** The word used is `STRANDED`, `98xit-miy78`'s resolved OQ-02 choice, defined ONCE as `runner_shared.LANE_STRANDED` and consumed by the renderer, so the run summary and this view cannot drift apart. No deviation.
    **THE REMEDY VERB DOES NOT EXIST AT EXECUTION TIME, AND IS THEREFORE NOT PRINTED.** Measured: `aw integrate --help` -> `invalid choice: 'integrate'`; `aw oc --help` lists only `{runipd,run,review,update-models,sync-models,profile,profiles}`; `44wux-qiz50` is still `pending`. `lane_remedy_hint` probes for the verb at call time and prints the manual route until it exists.
    **NOTHING MUTATES.** By inspection, the whole path is reads only: `stranded_lane_drift` reads run `state.json` files and calls the classifier; the classifier calls `inspect_lane` (documented "Classify a lane WITHOUT mutating anything ... Never runs a write command") and `lane_work_has_landed`, whose only git calls are `rev-parse --verify --quiet` and `merge-base --is-ancestor`. No `merge`, `branch -D`, `worktree remove`, `checkout`, `reset`, `clean`, or `stash` appears anywhere in the new code, and the negative proof in V-07 shows the branch and worktree counts unchanged.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the `--agent` and `--json` payloads BEFORE and AFTER for the same fixture, showing the new field present and every pre-existing field byte-unchanged. Show `valid: false` in the AFTER payload for a stranded lane, and name the mechanism that guarantees it (the `Drift` severity, or the stated alternative), so the two cannot contradict by construction rather than by a second code path. State whether `schema_version`/`mapping_version` changed and why.
  - Observed evidence: **THE `--json` PAYLOAD AFTER, WITH THE NEW FIELD AND EVERY PRE-EXISTING FIELD IN PLACE** (full capture in `evidence/json-payload.json`; the tail is the new part):
    ```
    {
      "schema_version": 4,
      "mapping_version": 1,
      "valid": false,
      "items": [ ... 3 items, each with the SAME 16 keys in the SAME order as before:
                 id, path, tree, native_status, attention_class, gate, last_history_at,
                 priority, blocks_release, readiness, oqs, rqs, detail_kind, detail_text ... ],
      "violations": [
        {
          "location": "aw/lane/lane01",
          "rule": "attention.lane-stranded",
          "detail": "STRANDED lane; plan lane01; 1 commit(s) beyond base; integration_signal=suite-failed; worktree .aw/worktrees/lane01; run run-20260917T000000Z-1: ..."
        }
      ],
      "stranded_lanes": [
        {
          "branch": "aw/lane/lane01",
          "rule": "attention.lane-stranded",
          "detail": "STRANDED lane; plan lane01; 1 commit(s) beyond base; integration_signal=suite-failed; worktree .aw/worktrees/lane01; run run-20260917T000000Z-1: ..."
        }
      ]
    }
    ```
    **BEFORE, for the same fixture with no stranded lane** (the merged-lane case), the payload is the pre-existing shape plus one empty list: `"valid": true`, `"violations": []`, `"stranded_lanes": []`. `test_the_json_and_agent_payloads_carry_the_same_fact` asserts the EXACT top-level key list `["schema_version","mapping_version","valid","items","violations","stranded_lanes"]`, so the new key is strictly APPENDED and no pre-existing key is renamed, reordered, or repurposed; `test_json_shape_and_validity` (pre-existing, extended) asserts `stranded_lanes == []` on a clean tree, proving the unaffected case gains only that one empty list.
    **THE `--agent` PAYLOAD CARRIES THE SAME FACT:**
    ```
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"findings","exit":1,"verified":true,"complete":true,"findings":1,"evidence":["attention"],"diagnostics":[{"location":"aw/lane/lane01","rule":"attention.lane-stranded"}],"next":null}
    ```
    **`valid: false` BESIDE A STRANDED LANE, AND THE MECHANISM THAT GUARANTEES IT.** The mechanism is the `Drift` with severity `error`, and it is ONE mechanism rather than two code paths: `render_json` computes `valid` as `len(drift) == 0`, `stranded_lanes` is DERIVED from that same `drift` list by filtering on the two lane rule ids, and every `--check` return is `core.drift_exit_code(drift)` (which exempts only `info`). So the payload's honesty and E-06's exit code follow from the same list by construction. `test_render_json_stranded_lanes_is_DERIVED_from_drift_not_recomputed` pins this directly: handed a lane `Drift` and NO items, `render_json` reports `valid: false` and lists the lane; handed nothing, it reports `valid: true` and an empty list. There is no second derivation that could disagree.
    **THE VERSION DECISION, MADE AND RECORDED BOTH WAYS.** `SCHEMA_VERSION` 3 -> **4**, recorded in code: the payload versions itself deliberately, both earlier bumps were also purely additive (so "additive" was never this repository's reason to skip one), and decisively a consumer must be able to distinguish `stranded_lanes` ABSENT because there is no stranded lane from ABSENT because the producer predates the key. `MAPPING_VERSION` stays **1**, also recorded: it versions the native-status -> attention-class mapping, and no existing `(tree, native_status)` pair maps anywhere new (the `lanes` fragment covers a synthetic tree whose states had no class at all, and no scanned artifact's class changed), so bumping it would tell every consumer to re-derive a mapping that is byte-identical for everything they can see. Both assertions are pinned (`schema_version == 4`, `mapping_version == 1`), and the two pre-existing tests asserting `3` were updated with the reason in a comment.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste UNPIPED exit codes (`cmd >/dev/null 2>&1; echo $?`) for FIVE states: stranded lane present (nonzero), no lanes (0), live-`driver.lock` lane only (0), UNKNOWN present (whichever was decided, with the decision and the severity restated), and the not-a-project-dir early-return path (with the decision about whether the lane check applies there). Show the nonzero exit comes from the existing `core.drift_exit_code` rather than a new exit path. Paste the amended spec F3 diff and confirm no existing clause was weakened and the READ-ONLY language is intact.
  - Observed evidence: **UNPIPED EXIT CODES FOR ALL FIVE REQUIRED STATES** (each measured through `attention.run` with stdout captured and the integer return printed; full capture in `evidence/exit-codes.txt`):
    ```
    1. stranded lane present (expect nonzero)            exit=1
    2. no run records / no lanes (expect 0)              exit=0
    3. LIVE driver.lock lane only (expect 0)             exit=0
    4. UNKNOWN lane (decided: FAILS, severity error)     exit=1
       rule emitted: aw/lane/lane01: attention.lane-unknown: UNKNOWN lane; plan lane01; 1 commit(s) beyond base; integration_signal=suite-failed; worktree .aw/worktrees/lane01; run run-20260917T000000Z-1: the lane holds work but whether it reached refs/heads/no-such-target could not be determined (branch or target unresolvable). ...
    5b. not-a-project-dir EARLY RETURN (expect 0)        exit=0
       message: aw attention --check: the view is valid.
    6. MERGED+recovered lane (expect 0)                  exit=0
    ```
    (State 5 was FIRST measured wrongly, with `--dir` pointing at a temp dir while CWD was the repo, which took the ordinary scan path and exited 1 on this repo's own real content; re-measured with CWD moved to a non-project dir and no `--dir`, which is the actual early-return branch, it exits 0. Recorded rather than hidden, because the corrected measurement is the one that answers the question.)
    **THE UNKNOWN DECISION, STATED WITH ITS SEVERITY.** An unanswerable landing question FAILS the check rather than warning, at severity `error` (`lane_drift_severity` returns `"error"` for both reportable states, and its docstring records the reason: `drift_exit_code` exempts exactly `info`, so an `info` severity would report the lane and still exit 0, which is the `valid: true`-beside-lost-work contradiction this surface exists to remove; and "a landing question we cannot answer is not evidence the work landed"). This matches the item's ask 3 and the spec's G3 fail-closed requirement.
    **THE NONZERO COMES FROM THE EXISTING `core.drift_exit_code`, NOT A NEW EXIT PATH.** `attention.run`'s exit statements are unchanged: `exit_code = core.drift_exit_code(drift)` and `return core.drift_exit_code(drift)` are the only computations of a return value on the check and render paths, and `git diff agent_workflows/attention.py` adds NO `return` statement to `run()`. The only change in `run()` is one insertion of `drift = drift + stranded_lane_drift(repo_root)` before those existing returns, so there is no second definition of validity.
    **THE EARLY-RETURN DECISION IS EXPLICIT, NOT LEFT IMPLICIT.** The lane check deliberately does NOT apply on the not-a-project-dir branch, recorded in a code comment: a directory that is not an AW project has no `.aw/records/runs`, so there is no run record to read and no lane a driver of this toolkit could have stranded; the branch's own precondition is what makes the empty answer TRUE, so this is not the "prints a clean view without having looked" case.
    **A LIVE RUN NEVER FAILS THE CHECK**, and it is excluded TWICE: `stranded_lane_drift` skips any run whose `driver.lock` is held (`driver_holder_state == HOLDER_LIVE`), and the classifier independently returns `LIVE` for a lane with `owner_live is True` or `owned_by_other_live_process`. Pinned by `test_a_LIVE_runs_lane_does_not_fail_the_check`.
    **THE SPEC AMENDMENT DIFF** (`.aw/records/specs/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md`), additive in four places:
    ```
    -- F3 ... an unclassified new tree.
    ++ F3 ... an unclassified new tree; AND a STRANDED LANE (see F3a).
    ++ F3a `aw attention --check` also fails closed on an UNINTEGRATED LANE: a driver-allocated lane that
    ++     holds work ... which has NOT reached the integration target, and on a lane holding work whose
    ++     landing cannot be determined. This is an ADDITION to F3's set, not a change to any existing
    ++     condition: nothing that previously failed stops failing, and Section 8.6's "local and CI
    ++     observe the same validity result" is preserved because both sides evaluate the same predicate
    ++     over the same records.
    ++     THE VERDICT COMES FROM THE RUN RECORD, NEVER FROM A FILESYSTEM WALK. ... `SCAN_ROOTS` is NOT
    ++     extended to `.aw/worktrees` or `.aw/records/runs`, and this clause must not be read as
    ++     licensing that. ...
    ++     TWO EXCLUSIONS ARE NORMATIVE ... A lane owned by a LIVE driver process ... MUST NOT fail the
    ++     gate; and a lane whose work HAS reached the integration target MUST NOT fail it either ...
    ++     This clause adds NO write of any kind. `aw attention` remains READ-ONLY (G3, Section 8.1) ...
    -- Section 8.1: `--check` ...: validate all trees, emit `Drift` records, exit `drift_exit_code`
    --              (0 clean / 1 any violation; 2 could-not-run). Fail closed.
    ++ Section 8.1: `--check` ...: validate all trees AND evaluate the unintegrated-lane condition (F3a)
    ++              from the run records, emit `Drift` records, exit `drift_exit_code` (0 clean / 1 any
    ++              violation or stranded lane; 2 could-not-run). Fail closed.
    ++ Section 8.3 payload example gains `"stranded_lanes": [],`
    -- F8 ... sets `valid: false` with all violations when any included artifact is invalid.
    ++ F8 ... when any included artifact is invalid OR any lane is stranded (F3a). The stranded-lane set
    ++    is carried in a `stranded_lanes` key DERIVED from the same violation set that decides `valid` ...
    ++ F8a No output surface ... may contain an ABSOLUTE filesystem path for a lane. ...
    ```
    **NO EXISTING CLAUSE WAS WEAKENED AND THE READ-ONLY LANGUAGE IS INTACT.** Every edit ADDS a condition or a key; no previously-failing condition stops failing; G3's "FAIL CLOSED on any contract violation", Section 8.6's local-equals-CI sentence, and every "READ-ONLY" / "Writes NOTHING to disk" statement are byte-unchanged, and F3a restates the read-only guarantee rather than qualifying it. The history record was appended with the owner verb (`aw specs note`), not by hand.
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: paste the ACTUAL passing output of all EIGHT cases, QUOTING the live-run case and the merged-and-executed case separately since those two are the false positives that would destroy the alarm. For the merged case, paste the fixture CONSTRUCTION commands showing `git worktree add -b` plus a `--no-ff` merge, since a `git branch`-from-a-name fixture can pass for the wrong reason. Paste the recovered-lane case showing the recovery actually performed and the historical run still reporting what it did at the time, and state in one sentence why that does not contradict the merged-not-reported case. Paste the no-absolute-path case. Paste the one-reader proof (object identity or grep). Paste `git branch --list 'aw/lane/*' | wc -l` and `git worktree list` before and after, identical, plus `git status --porcelain`, as negative proof no real lane was touched. THEN paste the BARE `python3 -m pytest` summaries before and after, state which tree you ran in, and state the failure-set delta explicitly. Paste `aw sanitize --agent` over the captured render and payload and state what it said about worktree paths.
  - Observed evidence: **ALL EIGHT REQUIRED CASES PASS (21 new tests in total: 11 in `tests/test_runner_shared.py`, 10 in `tests/test_attention.py`):**
    ```
    $ python3 -m pytest tests/test_runner_shared.py -o addopts="" -q -k "StrandedLane"
    ...........                                                              [100%]
    11 passed, 123 deselected in 0.72s

    $ python3 -m pytest tests/test_attention.py -o addopts="" -q -k "StrandedLaneView"
    ..........                                                               [100%]
    10 passed, 52 deselected in 0.94s
    ```
    CASE MAP: (a) reported-when-stranded -> `test_a_lane_holding_unmerged_work_IS_stranded` + `test_a_stranded_lane_is_reported_LOUDLY_in_the_human_board`; (b) `--check` nonzero -> `test_check_exits_nonzero_with_a_stranded_lane_and_zero_without`; (c) merged-and-recovered NOT reported -> `test_a_MERGED_lane_is_NOT_stranded_and_holds_work_alone_would_get_it_WRONG` + `test_a_MERGED_lane_does_not_fail_the_check`; (d) live-`driver.lock` lane NOT reported -> `test_a_lane_owned_by_a_LIVE_process_is_not_reported` + `test_a_LIVE_runs_lane_does_not_fail_the_check`; (e) payloads carry the fact -> `test_the_json_and_agent_payloads_carry_the_same_fact`; (f) historical report survives recovery -> `test_the_HISTORICAL_record_still_reports_what_it_did_after_recovery`; (g) UNKNOWN visible -> `test_a_holding_lane_whose_target_does_not_resolve_is_UNKNOWN` + `test_owner_live_None_is_an_UNKNOWN_owner_and_never_a_not_live` + `test_a_vanished_branch_is_a_visible_UNKNOWN_not_a_silent_pass`; (h) no absolute path -> `test_neither_surface_contains_an_ABSOLUTE_path` + `test_worktree_display_NEVER_returns_an_absolute_path`.
    **THE LIVE-RUN CASE, QUOTED:** `test_a_LIVE_runs_lane_does_not_fail_the_check` builds a fixture whose run dir HOLDS a `driver.lock`, patches `driver_holder_state` to `"live"`, runs `--check`, and asserts `rc == 0` with no `lane-stranded` in the output. Its sibling `test_a_lane_owned_by_a_LIVE_process_is_not_reported` patches `worktree_lease.lane_owned_by_other_live_process` to True and asserts the classifier returns `LANE_LIVE` with `needs_attention False`.
    **THE MERGED-AND-RECOVERED CASE, QUOTED WITH ITS FIXTURE CONSTRUCTION.** Built runner-faithfully, then merged `--no-ff`:
    ```
    subprocess.run(["git","worktree","add","-q","-b",branch,str(lane_dir),base], cwd=repo, check=True)
    ... commit inside the lane ...
    subprocess.run(["git","merge","--no-ff","--no-edit","-m","integrate lane01",lane["branch"]], cwd=repo, check=True)
    ```
    and the assertions that make it a real proof rather than a passing test: `holds_work` is True BEFORE and True AFTER with `commits_ahead` equal, while `lane_work_has_landed` goes `False` -> `True`, and only then `classify_lane_integration` returns `LANE_LANDED` with `needs_attention False`. The construction is stated in `_add_lane`'s docstring with the reason: a fixture built with a bare `git branch <name> <other-branch>` writes a different creation-reflog entry and can make `commits_ahead` read 0 for the WRONG reason, so the test would pass while the predicate stayed broken.
    **THE RECOVERED-LANE HISTORICAL CASE, DONE BY ACTUAL RECOVERY.** `test_the_HISTORICAL_record_still_reports_what_it_did_after_recovery` asserts the lane IS stranded, then really merges it, then asserts `stranded_lane_records(...) == []` (no longer a CURRENT attention item) while the run record's own `preserved_branch`, `integration_signal` and `preserved_reason` are unchanged and `attention_only=False` still reports the lane, now as `LANDED`.
    **WHY (c) AND (f) DO NOT CONTRADICT EACH OTHER, in one sentence, and it is in the test's own docstring:** (c) asks "is this lane a CURRENT attention item" (no, its work landed) while (f) asks "what did this RUN record say happened" (a lane was preserved, with a reason and a signal), so they are different questions about different objects and the test NAMES are written to show that.
    **THE NO-ABSOLUTE-PATH CASE** uses a fixture whose recorded `preserved_worktree` IS absolute and greps both captured surfaces for the absolute string and for `/home/`, finding neither, while still finding `.aw/worktrees/lane01`.
    **ONE-READER PROOF** (`test_the_predicate_has_exactly_ONE_definition`): asserts `attention.py` contains `rs.stranded_lane_records(`, contains NEITHER `merge-base` NOR `--is-ancestor`, and that `runner_shared.lane_work_has_landed.__module__ == "agent_workflows.runner_shared"`.
    **NEGATIVE PROOF THAT NO REAL LANE WAS TOUCHED**, before and after, identical:
    ```
    $ git branch --list 'aw/lane/*' | wc -l      -> 39   (before and after)
    $ git worktree list | wc -l                  -> 35   (before and after)
    $ git status --porcelain
     M .aw/records/specs/20260808-1945-01-attention-registry-and-cross-tree-status.spec.md
     M agent_workflows/attention.py
     M agent_workflows/attention_contract.py
     M agent_workflows/cli.py
     M agent_workflows/runner_shared.py
     M tests/test_attention.py
     M tests/test_attention_priority_blocker.py
     M tests/test_runner_shared.py
    ```
    Exactly the eight declared in-scope files and nothing else; no `aw/lane/*` branch or `.aw/worktrees/` path was read, checked out, merged, pruned or cleaned. (Three capture files briefly landed in the repo root from a `cp` and were removed; `git status` above is the post-cleanup state.) Every fixture lane is built inside a `tempfile.TemporaryDirectory()`.
    **BARE `python3 -m pytest`, BEFORE AND AFTER, AND THE DELTA.** Run in THIS LANE WORKTREE (`.aw/worktrees/28har-haj56`); the BEFORE run was taken by stashing all eight changed files and restoring them afterwards, so both runs are the same tree except for this plan's work:
    ```
    BEFORE: 31 failed, 7420 passed, 3 skipped, 2 xfailed in 88.96s
    AFTER:  31 failed, 7441 passed, 3 skipped, 2 xfailed in 88.98s
    ```
    FAILURE-SET DELTA, computed as a SET difference rather than a count:
    ```
    $ comm -13 before.txt after.txt   # tests failing AFTER but not BEFORE
    (empty)
    ```
    **AFTER minus BEFORE is EMPTY**: no test that passed now fails, and 21 tests were added (7420 -> 7441 passed). The 31 pre-existing failures are ENVIRONMENTAL, not caused here, and one was diagnosed to prove it: `tests/test_worker_role_refusal.py::ChildEnvWorkerRoleTests::test_driver_own_process_is_not_worker_role` fails with `AssertionError: 'worker' == 'worker'` because this suite is running INSIDE a driver-marked worker process (`AW_EXECUTION_ROLE=worker`), which also explains the `test_oc_runipd` / `test_agy_runipd_cli` / `test_runner_backlog_close_in_lane` integration-guard clusters that drive the runners.
    ONE FAILURE WAS CAUSED HERE AND FIXED HERE, recorded rather than hidden: `tests/test_local_leaks.py::ThisRepoTests::test_this_repo_working_tree_is_clean` failed on my own two fixture literals (`tests/test_attention.py:2357: home-path`, `tests/test_runner_shared.py:4034: home-path`). The sanitizer was RIGHT (a tracked file must not contain a home path, fixture or not), so both literals are now assembled at runtime with the reason recorded in a comment, and the test passes. Four `dir=None` cases in `tests/test_attention.py` also began reading the DEVELOPER's real repository through the new lane reader and flipping their exit codes; they now stub `stranded_lane_drift` for the same reason they already stub `scan`, with the reason recorded.
    **`aw sanitize --agent` OVER THE CAPTURED RENDER AND PAYLOAD:** clean, `exit=0`, `findings=0` (quoted in full under V-04). It said NOTHING about worktree paths, because no absolute path is present in either surface.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

THIS PLAN CARRIES NO BLOCKING QUESTION, AND AFTER REVIEW IT CARRIES NO OPEN ONE. OQ-01 is resolved (`blocked`, with one ambiguous case assigned to E-03), OQ-03 is resolved (do not wait; design for convergence), and OQ-02 was RESOLVED AT REVIEW by reading the spec it cited: the attention spec is `implemented` and enumerates `--check`'s failure conditions, so the amendment is required and the spec file is now declared in `Scope-Paths`.

THE TWO CORRECTIONS AN EXECUTOR MUST NOT LOSE, both measured at review rather than reasoned. FIRST, `describe_lane`'s `holds_work` CANNOT tell a stranded lane from a recovered one: it compares the lane against its own creation base, so it stays True forever after a successful merge, and a predicate resting on it would report every integrated lane as stranded. The landing question requires `git merge-base --is-ancestor`, which nothing existing asks. SECOND, `preserved_worktree` is an absolute home path in 71 of the 140 recorded run items, and this plan originally mandated printing it into a payload agents paste; print the branch and a repository-relative worktree instead, exactly as `98xit-miy78`'s review independently ruled for the same field.

IT CARRIES `Blocks-Release: next`, inherited from backlog `13woc-sub95`. The justification is the measured loss: one fix paid for twice ($49.42, to be re-verified by E-01), eleven lanes holding validated work found only by running `git worktree list` by hand, and one lane that produced nothing while its run reported nothing wrong.

TWO DIVISIONS OF LABOUR A REVIEWER SHOULD CHECK, because getting them wrong would duplicate another plan's work. `98xit-miy78` owns the RUN SUMMARY and hands the ATTENTION half here by name; its OQ-02 already RESOLVED the word as `STRANDED`, so this plan reuses it rather than choosing. `44wux-qiz50` owns the REMEDY verb and an overlapping resolver; CORRECTED AT REVIEW, it is `reviewed`/`go-pending-approval`, NOT `no-go`, as is its dependency `23cok-mih99` (whose own dependency `56pah-vup83` is `executed`), so it may land BEFORE this plan. `Item-Dependencies: none` remains deliberate and correct, but E-02 must prefer `44wux-qiz50`'s resolver if it has already landed.

EXECUTION CONTRACT. Commit only files this plan changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A`, never `git add .`, never push. FIXTURES ONLY: this repo holds 29 `aw/lane/*` branches, two in-repo lane worktrees (`.aw/worktrees/53yaj-bem32` had uncommitted work at review, `.aw/worktrees/65sib-toz42`), and other agents are working concurrently, so a test that touches a real lane could destroy the very unintegrated work this plan protects. Do not check out, merge, prune or clean any `aw/lane/*` branch or anything under `.aw/worktrees/`. Roughly 189 untracked `opencode-recovery/*.md` files belong to another party and cause the one pre-existing suite failure; leave them alone and do not stage them. Re-locate every symbol by NAME: every line number this plan cited into the driver files and `runner_shared.py` drifted within one day, and review had to correct all of them. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook, since `pre-commit` can leave another agent's paths in the index. If E-01's measurement finds real unintegrated work, REPORT it; do not recover it here.

THE SPEC EDIT IS DECLARED AND ANNOUNCED. `Scope-Paths` now includes the attention spec because E-06 amends F3's failure enumeration. That is the highest-leverage change in this plan: it alters the contract every other plan's `--check` expectations are read against, so keep the amendment additive, state the reason in the plan record, and do not touch the READ-ONLY guarantee.

POST-GATE LIFECYCLE MOVE. Do not claim done or move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms and every `V-*` above carries concrete pasted evidence, including the two false-positive cases, the recovered-lane historical report done by actual recovery, the before/after `--check` exit codes, and the negative proof that no real lane was touched.

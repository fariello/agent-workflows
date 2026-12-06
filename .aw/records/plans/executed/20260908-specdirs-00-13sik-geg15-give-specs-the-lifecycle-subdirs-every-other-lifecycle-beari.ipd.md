---
id: 13sik-geg15
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/13sik-geg15.jsonl; use `aw show 13sik-geg15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Give specs the lifecycle subdirs every other lifecycle-bearing type already has

## Concern

SPECS ARE THE ONLY RECORD TYPE THAT CARRIES A REAL LIFECYCLE AND DOES NOT PARTITION ON IT, so the directory hierarchy, which is how a human sees what needs attention, tells you nothing about a spec. MEASURED at HEAD across every records tree: `plans` 5 subdirs, `backlog` 5, `prompts` 5, `research` 5 (ad hoc groupings), `comms` 1, and `specs` ZERO. The types that are flat are flat for a good reason: `roadmaps` has 0 of 1 files carrying a `- Status:`, `reviews` 1 of 81, `walkthroughs` 2 of 17, and `releases` is a single record. Specs carry `- Status:` on all 28 with a genuine six-state lifecycle (`draft` -> `to-review` -> `reviewed` -> `approved` -> `implementing` -> `implemented`, plus `deferred`/`parked`/`superseded`) owned by `aw specs set`. So the flatness is an inconsistency, not a design.
THE COST IS CONCRETE AND WAS MEASURED, NOT ARGUED. `ls .aw/records/specs/` prints 28 date-prefixed filenames and reveals NOTHING about state. Finding what needs attention required a scripted loop over all 28 files, which returned TWELVE live specs: 6 `approved`, 2 `draft`, 1 `implementing`, 1 `to-review` (plus 2 `deferred`). A maintainer browsing the tree cannot see those twelve without opening files or running a tool, while the same question about plans or backlog is answered by reading a directory name.
THE DISTRIBUTION HAS MOVED IN THE DIRECTION THAT ARGUES FOR THIS, which is the opposite of what a stale-item check might assume. Backlog `53yib-fod89` measured 24 specs with 16 terminal (8 live). At HEAD there are 28 specs with 16 terminal, so terminal held flat while the LIVE set grew from 8 to 12. The signal-to-noise of the flat tree is getting worse, not better.
THERE IS A DIRECT MIGRATION PRECEDENT rather than a novel design. `plans` gained its status subdirs through the executed `plans-adopter` Set (`15mib-bew20` orchestrator, `96tar-fud41` "migrate existing plans", `40ser-xig43`), and `records-taxonomy-cleanup` (`36pus-tec43`) did the same class of work for the wider tree. The machinery specs need already exists too: `aw specs set` owns transitions and `aw archive` owns deep-shelving.
ONE REAL BLOCKER EXISTS AND MUST BE FIXED FIRST, and it is a latent bug independent of this Set. `specs._spec_files` (`specs.py:70`) enumerates with NON-recursive `glob("*.md")` (`:89`), while `check_engine._iter_type_files` uses `rglob`. PROVEN in a throwaway repo: a spec placed in `.aw/records/specs/approved/` made `aw specs check` print "all specs conform" while `specs._spec_files` found ZERO files and `check_engine` found ONE. So the two surfaces already disagree about what a spec is, and moving specs into subdirs before fixing that would silently remove every spec from its own checker. That is why Order 01 exists and why Order 02 depends on it.
THE ITEM'S OWN COUNTER-ARGUMENT IS REAL AND IS ACCEPTED AS A COST, not dismissed: subdirs promote "location must agree with status" from NOT APPLICABLE to LOAD-BEARING for this tree, which is the invariant that generates the artifact/status discrepancy class for plans. The maintainer's ruling (2026-09-08) is that the browse affordance is worth that cost, because it is what the hierarchy is FOR and because the same trade was already accepted for plans, backlog and prompts.
REVIEW ADDED A SECOND BLOCKER OF THE SAME SHAPE AS THE FIRST, AND THE SET WAS UNDER-SCOPED FOR IT. Order 01's reader problem has an exact mirror on the WRITE side: THREE writers can place a spec, and the Set as authored teaches only ONE of them where files belong. MEASURED at HEAD (`c0ec047a`), each in a throwaway repo. (1) `aw specs set` HAS TWO SPELLINGS that route to two different functions: with `--status` ABSENT it goes to `status_set.run_set_command` (`cli.py:11271-11279`), with `--status` PRESENT to the forked `specs.run_set` (`cli.py:11280-11287`). `status_set`'s relocation logic (`status_set.py:840-864`) branches on `plans` and `backlog` ONLY and has NO `specs` branch, so a spec never receives a `dest_path`. PROVEN: `aw specs set to-review aa1111` reported `draft -> to-review` and left the file in `.aw/records/specs/draft/`. Order 02 names only `specs.run_set` (`specs.py:498`) and declares only `agent_workflows/specs.py`, so the OTHER spelling would silently strand every spec it touches. This is the dual-spelling bypass class this repository has already been bitten by TWICE and documented in the code at `status_set.py:517-525` and `:549-556`: "a gate installed in only one of them is bypassed by choosing the other." (2) `aw specs new` writes to the FLAT root (`specs.run_new` -> `_specs_root(repo_root) / filename`, `specs.py:945`, `:894-902`) with `- Status: draft` (`:878`), so the FIRST `aw specs new` after the migration re-violates the invariant at CREATION, not at transition. PROVEN: `would write .../.aw/records/specs/20260910-wo8n2x-01-wo8n2x-probe-two.spec.md`, at the root. So OQ-01's ruling that the setter must move the file is necessary and NOT sufficient: the invariant needs EVERY writer, and CID-6/CID-7 now pin all three.
REVIEW ALSO FOUND THE SET'S CENTRAL VALIDATION CRITERION IS NOT OBSERVABLE IN THE FAILURE CASE IT EXISTS TO CATCH. This Set's load-bearing check is "`aw specs check` examined a count equal to the on-disk count, and a conform verdict over ZERO files is a FAILURE". MEASURED: the human branch prints only `aw specs check: all specs conform.` with NO count (`specs.py:490-493`), and the `--agent` record OMITS the `checked` key ENTIRELY when the count is ZERO, because `result_types.py:388` reads `self.data.get("checked") or self.data.get("total_checked")` and a falsy `0` fails the `or`, leaving `checked_count` None and skipping the emit. Verified side by side: the zero-spec repo emits `{"schema":...,"outcome":"clean","exit":0,...,"findings":0,...}` with no `checked` key, while this repo emits `"checked":29`. Only `--json` shows it (`data: {'checked': 0}`). So the two surfaces an executor would reach report NOTHING in exactly the dangerous case, and E-03/V-03 now name `--json` as the count source.

## Scope

Coordinate a THREE-child Set that makes specs partition by status like every other lifecycle-bearing type: first make every spec READER recursive so a subdir cannot hide a spec, then make every spec WRITER place a spec in its status directory, then migrate the 29 specs and make location agree with status. This orchestrator changes NO product code; it sequences the children and verifies the whole-Set outcome. EXCLUDES the reviews-location question (`13kew-diq64`, deliberately not bundled per that item's instruction) and excludes giving subdirs to types with no lifecycle.

## Goal

Make the spec tree answer "what needs attention" by being read, the way the plans and backlog trees already do, without letting a subdir hide a spec from its own checker.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: sequence the Set and hold its one hard precondition

- [ ] E-01 CONFIRM 46vec-hon61 REACHED executed
  - Depends on: none
  - Expected outcome: 46vec-hon61 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 01 makes every spec reader recursive; proves spec in subdir visible to checker.

- [ ] E-02 CONFIRM 12jut-voy45 REACHED executed
  - Depends on: E-01
  - Expected outcome: 12jut-voy45 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 03 builds one shared record placement library agent_workflows/record_placement.py.

- [ ] E-03 CONFIRM 13qud-bej32 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: 13qud-bej32 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 02 migrates the 28 specs into status subdirs and makes location agree with status.

- [ ] E-04 CONFIRM 21dow-pik21 REACHED executed
  - Depends on: E-01, E-02, E-03
  - Expected outcome: 21dow-pik21 reads `- Status: executed` on disk.
  - Execution state: pending
  Child 04 performs whole-Set verification across browse affordance, reading surfaces, and writers.

## Child IPDs, sequence, and dependencies

| Order | Id | What it delivers | Depends on | Why it sits here |
|---|---|---|---|---|
| 01 | `46vec-hon61` | Make every spec READER recursive; prove a spec in a subdir is visible to `aw specs check` | none | MUST be first. `specs._spec_files` uses non-recursive `glob("*.md")` (`specs.py:89`), so a spec in a subdir is invisible to its own checker TODAY. Migrating first would silently remove all 29 specs from validation. |
| 03 | `12jut-voy45` | Build ONE shared record placement library and adopt it in every spec writer (`status_set.run_set_command`, the forked `specs.run_set`, `specs.run_new`), replacing the existing `plans`/`prompts`/`backlog` branches with calls to it; give `specs` its `lifecycle_subdirs` and AMEND the `69pev-qin86` spec in the same change (AUTHORED 2026-09-20, filling the row review left unauthored) | `executed:46vec-hon61` | ADDED BY REVIEW (PR-001, escalated as OQ-04) and authored to the SHAPE THE MAINTAINER RULED FOR on 2026-09-10: not "add a writer child" but one shared library adopted per type. MUST precede the migration. `status_set.run_set_command` has NO `specs` relocation branch (now at `status_set.py:1027-1069`, and its branch set includes `prompts`) and `specs.run_new` writes to the flat root (now `specs.py:976`), both RE-PROVEN behaviorally 2026-09-20, so the migration alone would decay on its first write. |
| 02 | `13qud-bej32` | Migrate the specs into status subdirs; make location agree with status; update literal path citations (authored as Order 02 before the placement row existed; runs THIRD) | `executed:46vec-hon61`, `executed:12jut-voy45` | Depends on the reader child AND the placement child. Only safe once no reader can miss a subdir and no writer can strand one. |
| 04 | `21dow-pik21` | THE WHOLE-SET VERIFICATION, owning THIS PARENT'S E-01 through E-04: confirms the children landed in dependency order by commit evidence, proves the browse affordance by directory listing, proves every spec-reading surface still works with the count read from `--json`, and proves the invariant survives a write from all three writers (AUTHORED 2026-09-20) | `executed:46vec-hon61`, `executed:12jut-voy45`, `executed:13qud-bej32` | Depends on all three implementation children. Runs last by construction. |

THE ORDER DIGITS IN THIS SET DO NOT MATCH ITS DEPENDENCY SHAPE, and the table above is sorted by DEPENDENCY rather than by digit so the real sequence is readable. The reason is historical: the migration was authored as Order 02 before review discovered the writer problem, so the placement child that must PRECEDE it took the next free digit, 03. Renumbering an already-`approved` sibling was judged worse than documenting the mismatch. THE EXECUTION ORDER IS: `46vec-hon61` (01, readers) -> `12jut-voy45` (03, placement) -> `13qud-bej32` (02, migration) -> `21dow-pik21` (04, verification).

ONE INTEGRATION GAP MUST BE CLOSED BEFORE THIS SET RUNS, and it is the single most important thing to check: `13qud-bej32` declares only `- Item-Dependencies: executed:46vec-hon61`. It does NOT declare `executed:12jut-voy45`, so nothing mechanically stops the migration executing before placement is fixed, which would produce exactly the decaying tree the placement child exists to prevent. That edit belongs to `13qud-bej32` (which is already `approved`, so a later child must not edit it), and `21dow-pik21`'s E-01 DETECTS the consequence if it is not made. Close it deliberately before running the Set.

ORDER 04 WAS ADDED BECAUSE THIS PARENT'S ITEMS WERE COVERED BY NO CHILD. On 2026-09-21 the ORCHESTRATOR COVERAGE GATE refused `aw oc run` naming this parent: `retire_orchestrator` deliberately skips the pre-transition E/V checkpoint, so E-01 through E-04 would have been marked complete having never been performed or verified. A SECOND, INDEPENDENT REFUSAL ALSO APPLIED: the Order 02 row above previously read `UNAUTHORED, must be written before this Set runs`, and an orchestrator whose child table declares a row resolving to no plan refuses retirement (`unauthored-child-rows`). Authoring `12jut-voy45` cleared that one. AGENTS.md prescribes adding a child rather than deleting a parent's items, so THIS PARENT'S CHECKLIST IS UNCHANGED and remains what makes `execute specdirs` complete when a human drives the Set with no runner involved; E-01 through E-04 are now DISCHARGED BY CITING `21dow-pik21`'s pasted evidence.

THREE FIGURES IN THIS PARENT ARE STALE, re-measured 2026-09-20 at HEAD `41f6a45b`, recorded here so no executor quotes them: the tree now holds THIRTY-SIX specs (not 28 authored, not 29 at review), distributed 13 `approved`, 15 `implemented`, 2 `draft`, 2 `deferred`, 2 `superseded`, 1 `to-review`, 1 `implementing`, i.e. SEVENTEEN live and 19 terminal. The CID-8 retired-filter trap reproduces with new numbers: `specs._spec_files` 36 versus `_iter_type_files` default NINETEEN, equal at 36 with `include_retired=True`. And the two cited writer line numbers have moved (`status_set.py:840-864` -> `:1027-1069`; `specs.py:945` -> `:976`).

THE READER DEPENDENCY IS A CORRECTNESS EDGE, NOT A PREFERENCE. RE-PROVEN AT REVIEW in a throwaway repo at HEAD `c0ec047a`: a spec placed in `.aw/records/specs/approved/` produced `aw specs check: all specs conform` while `specs._spec_files` returned ZERO files and `check_engine._iter_type_files` returned ONE. So before the reader child, the migration would produce a tree whose checker reports success having read nothing, which is the most dangerous possible outcome of a records migration.

THE WRITER DEPENDENCY IS THE SAME CLASS OF EDGE AND WAS MISSING. The migration child as authored names only `specs.run_set` and declares only `agent_workflows/specs.py`, but THREE writers place a spec and two of them were measured wrong at review. `aw specs set to-review aa1111` (the `--status`-absent spelling) reported `draft -> to-review` and LEFT THE FILE in `draft/`; `aw specs new` previewed a write to the FLAT root. Either one silently re-violates the invariant, so a plan that establishes the invariant without them delivers the maintainer's accepted COST (location becomes load-bearing) while the BENEFIT decays on the next transition. Splitting this out rather than widening the migration child keeps the migration's diff reviewable and gives the writer change its own test surface, which is the right-sizing rule this repository applies.

ORDER 01 IS ALSO VALUABLE ALONE, and so is the writer child. Even if the migration were never executed, making the readers agree fixes a latent bug: any subdir anyone creates for any reason (an `archive/`, a grouping) already hides specs from `aw specs check`. The writer child is NOT independently valuable in the same way: with no status directories in existence there is nothing for a writer to place a spec into, which is why it sits after the reader and before the migration rather than first.

## Completion criteria (the whole Set is done only when)

1. All THREE children are `executed` on disk, with the reader child AND the writer child demonstrably finalized before the migration child moved any file.
2. `ls .aw/records/specs/` shows status directories, and listing one answers "what is in this state" with no tool and no file open.
3. Every spec's directory agrees with its `- Status:`, verified mechanically over all specs, not sampled.
4. `aw specs check --json` reports an examined count equal to the on-disk `*.spec.md` count and never zero (read from `--json`, since `--agent` omits `checked` at zero and the human branch prints no count at all), and `aw check specs`/`aw check all` per-rule counts are unchanged apart from anything the migration legitimately fixes.
5. Every literal spec path citation in the tree still resolves, including `54tub-yas34`'s `- Scope-Paths:` entry.
6. `aw doctor` and `aw check` agree on the spec set.
7. ALL THREE WRITERS place a spec in its status directory, each proven separately: `aw specs set <status> <selector>`, `aw specs set <path> --status <enum>`, and `aw specs new`.
8. The bare suite's AFTER failure set minus its BEFORE set is EMPTY, judged against a baseline the executor measured itself rather than the figure this plan cites.

## Cross-IPD validation

- CID-1 THE READER AND WRITER CHILDREN MUST BOTH PRECEDE ANY FILE MOVE. Verify by comparing the children's finalize commits, not by trusting Order digits. A migration that ran before the reader fix produced a tree whose checker read nothing; one that runs before the writer fix produces a tree that decays on its first transition.
- CID-2 THE READER FIX MUST BE PROVEN BY BEHAVIOR, NOT BY DIFF. The reader child's evidence must include a throwaway repo where a spec in a subdir is SEEN by `aw specs check`. An edit that looks recursive but leaves another reader non-recursive is the failure mode.
- CID-3 NO SPEC MAY BECOME INVISIBLE AT ANY POINT. After the migration, `aw specs check --json`'s examined count must equal the number of `*.spec.md` files on disk. READ IT FROM `--json`: the `--agent` record omits `checked` entirely when the count is ZERO (`result_types.py:388`, falsy-`0`-fails-`or`, measured), and the human branch prints no count at all (`specs.py:490-493`), so neither can distinguish "examined 29" from "examined 0" in the exact case this check exists for.
- CID-4 LOCATION MUST AGREE WITH STATUS FOR EVERY SPEC, checked over the whole tree. This invariant is NEW for this type and is the cost the maintainer accepted; shipping it half-enforced would deliver the cost without the benefit.
- CID-5 LITERAL PATH CITATIONS MUST SURVIVE. `54tub-yas34` declares `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` in `- Scope-Paths:` (verified at review), and `76hik-sih74` is cited across the tree. The migration child must update or preserve every one, and E-03 verifies it.
- CID-6 EVERY SPEC WRITER MUST PLACE THE FILE, not merely rewrite the status line, once directories are load-bearing. THERE ARE THREE, and each must be proven separately: the `--status`-absent `aw specs set` spelling routing to `status_set.run_set_command` (which has NO `specs` relocation branch, `status_set.py:840-864`, measured leaving the file in place), the `--status` spelling routing to the forked `specs.run_set` (`specs.py:498`), and `aw specs new` (which writes to the flat root, `specs.py:945`, measured). Teaching only one leaves the invariant decorative and reproduces the dual-spelling bypass this codebase documents twice (`status_set.py:517-525`, `:549-556`).
- CID-7 A NEWLY CREATED SPEC MUST LAND IN `draft/`, NOT AT THE TREE ROOT. This is CID-6's creation case and is called out separately because it is the one a reviewer is most likely to miss: `specs.run_new` renders `- Status: draft` (`specs.py:878`) and writes to `_specs_root(repo_root) / filename` (`:945`, `:894-902`), so the FIRST `aw specs new` after the migration re-violates the invariant even if every setter is fixed.
- CID-8 THE RETIRED-FILTER CROSS-CHECK MUST USE `include_retired=True`. Any child asserting set equality between `specs._spec_files` and `check_engine._iter_type_files` must pass `include_retired=True`, because the default drops terminal records (`check_engine.py:482-500`) and 16 of 29 specs are terminal. MEASURED at HEAD on the live FLAT tree: 29 versus 13 by default, 29 versus 29 with the flag, sets equal. An equality asserted against the default is guaranteed to fail for a reason unrelated to this Set and would be misdiagnosed as its bug.

## Deferred / out of scope (with reason)

- THE REVIEWS-LOCATION QUESTION (`13kew-diq64`). Deliberately NOT bundled: that item explicitly says "DO NOT bundle this with the reviews-location question ... entangling a specs migration with a new artifact tree would make both harder to review." Its own premise is separately falsified (80 of 81 reviews are `Subject-Type: ipd`), so it is being parked rather than graduated.
- SUBDIRS FOR TYPES WITH NO LIFECYCLE. `roadmaps` (0 of 1 files carry a Status), `reviews` (1 of 81), `walkthroughs` (2 of 17) and `releases` (1 record) are correctly flat, and the item already decided NO for releases and roadmaps. Flatness there is a design, not an oversight.
- CHANGING THE SIX-STATE SPEC VOCABULARY. The lifecycle is owned by `aw specs set` and specified elsewhere; this Set partitions on the states that exist and adds none.
- ARCHIVING OR SHELVING TERMINAL SPECS. `aw archive` owns deep-shelving and the plans tree shards by `<disposition>/YYYYMM/`. Whether 16 terminal specs should also shard is a follow-on question once subdirs exist; doing both at once would make the migration unreviewable.
- THE `research` TREE's AD HOC SUBDIRS. Its 5 subdirs are groupings, not statuses, which the item notes makes a `reviews/` dir there unremarkable. Not this Set's business.
- RETROFITTING `location must agree with status` AS A HARD `aw check` RULE FOR SPECS. Order 02 must make the invariant TRUE and checkable, but promoting it to a fail-closed CI error is a severity decision with its own blast radius, and the plans tree's equivalent rule already exists as precedent to follow later.

## Scope check

- Over-scope: none. This orchestrator writes no product code; it sequences two children and verifies the whole-Set outcome.
- Scope-Paths justification: `.aw/records/plans/pending` only, because an orchestrator's deliverable is coordination plus the whole-Set verification record. Every product-code and records path is declared by the child that touches it, which is what makes the runners' pre-run announcement and the finalize scope gate meaningful per child.
- Under-scope, stated rather than left as `none`: this orchestrator does not itself fix a reader, does not move a spec, does not touch the reviews question, does not change the spec status vocabulary, and does not archive terminal specs. Each is a child's job or is excluded above.

## Required tests / validation

- `python3 -m pytest` BARE after the last child, with the summary line pasted. RE-MEASURED AT REVIEW on main (HEAD `c0ec047a`): `1 failed, 5958 passed, 3 skipped, 2 xfailed in 56.54s`, the failure being the ENVIRONMENTAL `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose` (it walks the repo and trips over another party's untracked `opencode-recovery/`). The authored baseline `1 failed, 5648 passed` and its named `test_orchestrator_retirement.py` failure are both WRONG; that file passes (`112 passed in 2.67s`). Measure your OWN before-baseline. Criterion: AFTER minus BEFORE is EMPTY, never an absolute count. Do NOT delete the untracked directory to make the suite green.
- BEFORE AND AFTER `ls .aw/records/specs/` listings, pasted side by side, as the primary evidence that the browse affordance arrived.
- `aw specs check --json` EXAMINED COUNT equal to the on-disk `*.spec.md` count, proving no spec became invisible. A "conform" verdict over zero files is a FAILURE, not a pass. MUST come from `--json`: `--agent` omits the `checked` key entirely at zero and the human branch prints no count, so neither surface can tell 29 from 0.
- A MECHANICAL LOCATION-VERSUS-STATUS CHECK over every spec, not a sample.
- ALL THREE WRITERS demonstrated placing a spec in its status directory, proven SEPARATELY (the two `aw specs set` spellings and `aw specs new`).
- `aw check specs` and `aw check all --agent` PER-RULE counts before and after, with any change explained.
- `aw find specs <id6>` for a spec in EACH status directory.
- `aw attention` still listing live specs, and `aw doctor` agreeing with `aw check` on the spec set.
- EVERY LITERAL SPEC PATH CITATION in the tree shown resolving, including `54tub-yas34`'s `Scope-Paths` entry.
- A THROWAWAY-REPO DEMONSTRATION that a spec in a subdir is seen by `aw specs check` (CID-2).
- ANY READER SET-EQUALITY ASSERTION made with `include_retired=True`, with the default-versus-flag counts stated (CID-8).
- MEASURE EXIT CODES UNPIPED (`cmd >/dev/null 2>&1; echo $?`).
- `aw sanitize --agent` clean.

## Spec / documentation sync

`.aw/records/specs/README.md` documents the spec tree and MUST describe the new layout, including which directory each of the nine statuses maps to and the rule that location agrees with status. The migration child owns that edit and must declare the README in its own `Scope-Paths`. Note the README ALSO carries a stale naming claim (`Named YYYYMMDD-HHMM-NN-<slug>.md`, line 6) that predates the id6 cutover; correcting it is optional and adjacent, not required by this Set.

A SPEC AMENDMENT IS REQUIRED, AND THE AUTHORED CLAIM THAT NONE IS EXPECTED IS FALSE. Review located the exact text: the `69pev-qin86` spec (`.aw/records/specs/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md`, `- Status: approved`) is the canonical record-class table, and its `specs` row reads `Single directory; frontmatter status tracking` (line 104) in the column headed `Lifecycle States / Subdirectories`, while the emitted layout document in the same spec gives `specs` no `lifecycle_subdirs` key (around line 256) where `plans` has one. That is precisely the "spec text asserting the specs tree is FLAT" case this section anticipated, so the contingency is a certainty and must be planned rather than discovered. The migration child MUST declare that spec path in its `- Scope-Paths:` (which is what makes the runners announce the edit and the finalize gate reconcile it) and amend the row plus the emitted-document example. The CODE side of the same claim is `layout.py:168-173`, where the `specs` `RecordClassDefinition` carries no `lifecycle_subdirs` while `plans` (`:158`) and `backlog` (`:203`) do; that is a code change, and `tests/test_layout.py:182-192` asserts the modeled subdirs against the live status dirs for `backlog` and `plans` only, so adding `specs` there is the matching test work. Whichever child makes the model change must declare `agent_workflows/layout.py` and that test.

THE AGENTS.md MANAGED BLOCK describes `aw specs` and the spec lifecycle to every agent. It is installed from `engine.py`, so it must NOT be hand-edited; if it needs to state the new layout, that is a change to `engine.py`'s installed text plus a re-install, which is a separate decision. The migration child must RECORD that as a finding rather than editing the block. Related and worth the same treatment: `engine.py`'s scaffolder creates lifecycle subdirs from `PLAN_LIFECYCLE_SUBDIRS` and `PROMPT_LIFECYCLE_SUBDIRS` (`:5294`, `:5314`) and gives `specs` a single `.gitkeep` (`:5301-5311`), so a FRESH install would not create the new spec directories. Report it; do not silently widen a child to fix it.

Write no em or en dashes in user-facing prose any child authors.

## Open questions

### OQ-01: Should `aw specs set` move the file, or only rewrite the status line?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: IT MUST MOVE THE FILE, because otherwise the invariant is decorative and the tree drifts on its very next transition. The precedent is exact and already shipped: `aw backlog set` "transitions status (moves the file between the disposition dirs)" (`backlog.py:534`, dest computed at `:597-605`) and the plans lifecycle setters move the file as the authoritative act, which is why `check_engine` reads a plan's disposition from its PATH rather than its status text (`_plan_disposition`, `check_engine.py:1244-1263`). A specs setter that wrote `- Status: approved` while leaving the file in `draft/` would create the artifact/status discrepancy class immediately, which is the cost the maintainer accepted only in exchange for the browse benefit.
  REVIEW CORRECTION (PR-001, escalated as OQ-04): THIS ANSWER IS NECESSARY BUT NOT SUFFICIENT, AND AS WRITTEN IT NAMED THE WRONG SINGLE TARGET. There is no one "`aw specs set`". `aw specs set` with NO `--status` flag routes to `status_set.run_set_command` (`cli.py:11271-11279`), whose relocation block branches on `plans` and `backlog` only (`status_set.py:840-864`) and gives a spec no `dest_path` at all; PROVEN at HEAD, it reported `draft -> to-review` and left the file in `draft/`. `aw specs set --status` routes to the forked `specs.run_set` (`cli.py:11280-11287`, `specs.py:498`). And `aw specs new` is a THIRD writer that creates a spec at the flat root with `- Status: draft` (`specs.py:945`, `:878`), so the invariant breaks at CREATION even with both setters fixed. All three are now pinned by CID-6 and CID-7 and owned by the review-added writer child, not by the migration child. Note also that no status setter in this repository uses `git mv`: `status_set` and `backlog` both `atomic_write` then `unlink` (`status_set.py:901-907`, `backlog.py:603-605`), and measured, `git log --follow` still traverses such a move, so the migration child's own OQ-02 preference for `git mv` is a reasonable choice but its stated justification (that `--follow` would otherwise stop) does not hold.

### OQ-02: Should the 16 terminal specs also shard by month, as archived plans do?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: DEFERRED DELIBERATELY, and it is the right shape of question to leave open because it only becomes answerable once subdirs exist. The plans tree shards archived plans as `<disposition>/YYYYMM/` via `aw archive`, and 16 of 28 specs are terminal, so an `implemented/` directory would hold 15 files today, which is browsable without sharding. Sharding now would add a second structural change to a migration whose whole value is legibility, and would make Order 02's diff harder to review for no present benefit. Revisit when `implemented/` becomes large enough that listing it stops answering a question, which is the same trigger the plans tree used.

### OQ-03: Does making location load-bearing for specs warrant a fail-closed check rule immediately?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: OPEN, because the item's counter-argument lands exactly here and the maintainer accepted the cost without specifying the severity. Making location agree with status introduces a new class of possible inconsistency for this type, and the honest question is whether `aw check` should ERROR on a mismatch (as the plans equivalent effectively does) or report it advisorily first. The argument for erroring immediately is that a decorative invariant is worse than none. The argument for advisory-first is the one `check_engine`'s own review-escalation rule records: a fail-closed rule introduced against an unswept corpus "would mass-fail the entire corpus on day one". Since the migration child makes the tree correct BY CONSTRUCTION, the corpus should be clean at introduction and the mass-fail risk is low, which favors erroring. Left open because it is a severity decision the maintainer should make with the migration's measured result in hand. NOTE this question presumes the writers maintain the invariant; if OQ-04's writer child is not built, an advisory rule would fire on the tree's own tooling within a day.

### OQ-04: The Set as authored teaches only ONE of three spec writers where a file belongs. Add the writer child, or accept a decaying tree?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-001
- Resolution or deferral rationale: RESOLVED BY THE MAINTAINER 2026-09-10 (`/askme`): WIDEN THE SET, AND WIDEN IT FURTHER THAN THIS QUESTION PROPOSED. The answer is not "add the writer child" but BUILD ONE SHARED PLACEMENT LIBRARY AND ADOPT IT PER TYPE, then have every status-changing and creation verb call it instead of constructing a path itself. Adopting it replaces the EXISTING plans and backlog branches too, so the duplicated knowledge disappears rather than growing by one.
  THE MAINTAINER'S OWN QUESTIONS FORCED THE WIDER SHAPE, and they were right on every count. They asked (1) whether the three writers share a library, (2) whether the types that use status subdirs share one, and (3) what else should be revisited while standardizing. MEASURED at HEAD `cf922221`: (1) NO, there is no relocation module at all; the only real relocation code is an `if/elif` chain at `status_set.py:842-864` with a `plans` branch and a `backlog` branch, so "add a `specs` branch" means extending exactly the pattern that produced this defect. (2) NO, and worse: each type keeps its status-to-directory knowledge in a different place and shape (`backlog.STATUS_DIRS` is a tuple at `backlog.py:67`; plans' dispositions are derived inline in `status_set.py` from a hardcoded 5-tuple; specs have none; `specs.py:945` places a new file with a bare `_specs_root(repo_root) / filename`), and nothing anywhere answers "which types have status subdirs and what are they".
  THE PATTERN HAS ALREADY FAILED ONCE IN THIS EXACT WAY, which is the strongest argument against a third branch: the comment at `status_set.py:856-860` records that the backlog branch was repaired because a HARDCODED LIST silently DECLINED TO MOVE a file whose source dir was the new status, "leaving the record's directory and its `- Status:` line disagreeing". That is precisely the defect this Set would introduce for specs.
  THREE FURTHER DESIGN POINTS WERE SURFACED AND MUST BE CARRIED, not lost with this answer. (a) ENFORCEMENT IS SCOPED TO PLANS: `attention.disposition-mismatch` is documented as "plans dir vs terminal status" (`attention_contract.py:571`), so specs would get subdirs with NO checker covering them; note separately that this check was measured DEAD in the `.aw` layout earlier the same day (tracked as backlog `50kad-quh99`), so the enforcement half needs settling regardless of this Set. (b) CREATION VERBS ARE A DISTINCT CLASS that nobody had considered, which is why `aw specs new` lands in the flat root; the library must define where a NEW artifact goes, not only where a transitioning one moves. (c) WHETHER SPECS SHOULD HAVE STATUS SUBDIRS AT ALL was put to the maintainer explicitly, on the ground that status is already authoritative in the file and copying it into the path creates a second source of truth every writer must maintain. They chose to proceed, so the cost is ACCEPTED knowingly rather than by omission.
  WHAT THIS MEANS FOR THIS ORCHESTRATOR: it must be RE-SCOPED before execution, and the new shape is one library plan plus per-type adoption rather than three per-writer children. The maintainer explicitly authorized breaking the work into multiple plans. ADOPTION TOUCHES WORKING CODE for plans and backlog, so the re-scoped Set must carry regression evidence that their existing behavior is unchanged; that is new risk this Set did not previously have and it must not be waved through.
  DELIBERATELY NOT DONE HERE: the re-scope itself, and no child has been authored. This answer records the decision; it does not perform it.

### OQ-05: The `69pev-qin86` spec says the specs tree is a single directory. Amend it in this Set, or stop?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-002
- Resolution or deferral rationale: RESOLVED BY THE MAINTAINER 2026-09-10 (`/askme`): YES, AMEND `69pev-qin86` IN THE SAME CHANGE, AND DECLARE IT IN `- Scope-Paths:` UP FRONT. The contract and the tree move together in one reviewable step, which is the route the repository's own rules prescribe. Three alternatives were declined: amending the spec FIRST as its own change (rejected as aspirational documentation, an approved spec describing subdirs that do not exist), abandoning the subdir change (rejected, though offered explicitly since it would have made OQ-04 moot), and shipping now with the contradiction filed as a follow-up (rejected as knowingly leaving an approved spec stating the opposite of the code).
  WHAT MUST BE AMENDED, re-verified at HEAD `5f73910b` rather than trusted from review. The spec `.aw/records/specs/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` is `- Status: approved`, and its record-class row for `specs` reads `Single directory; frontmatter status tracking` (line 104), which this Set falsifies. The code agrees with the spec today and must change with it: the `specs` `RecordClassDefinition` in `layout.py` carries NO `lifecycle_subdirs` key where `plans` does (`:158-175`). The test `tests/test_layout.py:182-192` asserts modeled subdirs against live status dirs for `backlog` and `plans` ONLY, so it will not catch a specs mismatch until it is extended; extending it is part of the amendment, not optional.
  THE DECLARATION IS THE POINT, NOT A FORMALITY. `- Scope-Paths:` on whichever plan performs the edit MUST list that `.spec.md`, because that declaration is what makes `aw oc run`/`aw agy run` ANNOUNCE the spec edit before the run starts and what lets the finalize scope gate reconcile what was actually changed against what was declared. This orchestrator's spec-sync section previously asserted "No spec amendment is expected", which review falsified; that assertion must be corrected in the re-scope so a reader is not told the opposite of the plan's own scope.
  COUPLED TO OQ-04's ANSWER: the maintainer chose to build one shared placement library and adopt it per type, so the amendment should describe the SHARED model (which types have status subdirs, and that placement is owned in one place) rather than only adding a subdir list to the `specs` row. Amending the row to match a three-branch chain would document the pattern the same ruling rejected.
  DELIBERATELY NOT DONE HERE: no spec text was edited and no `Scope-Paths` was widened. This answer authorizes the amendment and states its required shape; the re-scope performs it.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste `46vec-hon61`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `12jut-voy45`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `13qud-bej32`'s `- Status:` line read from its file, showing `executed`, and its path under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `21dow-pik21`'s `- Status:` line read from its file showing `executed`. Paste before/after directory listings, aw specs check --json examined count, and throwaway-repo writer proofs.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

THIS SET IS NOT APPROVABLE AS IT STANDS, and the refusal is mechanical rather than a matter of opinion. Two open questions carry `- Blocking: yes` (OQ-04 and OQ-05), so `plan_readiness.has_unresolved_blocking_question` returns True and `aw set approved` will refuse, at every lint checkpoint from `author` onward. Both need a maintainer decision, both are stated with costed options and a recommendation, and neither is something a reviewer should settle: OQ-04 is a scope call on the maintainer's own accepted trade, and OQ-05 asks permission to amend an APPROVED spec. Answer those two and the Set is executable.

THE PRECONDITIONS ARE NOT NEGOTIABLE, AND THERE ARE NOW TWO. FIRST, the reader child must land before any file moves, because `specs._spec_files` is non-recursive today (`specs.py:89`) and a spec in a subdir is invisible to `aw specs check` while that holds. PROVEN, not inferred, and RE-PROVEN at review: a subdir spec yielded "all specs conform" over zero files read. SECOND, the writer child (OQ-04) must land before any file moves, because THREE code paths place a spec and the Set as authored teaches one; the `--status`-absent `aw specs set` spelling was measured leaving a transitioned spec in its old directory, and `aw specs new` was measured writing to the flat root. A migration performed before either would produce, respectively, a validated-looking tree validated against nothing, or a correct tree that is wrong again after one transition.

FOUR MEASUREMENT CORRECTIONS AN EXECUTOR MUST NOT INHERIT FROM THIS PLAN'S EARLIER TEXT. (1) The suite baseline is `1 failed, 5958 passed, 3 skipped, 2 xfailed`, and the failing test is the environmental `test_reporting_contract.py` case, NOT `test_orchestrator_retirement.py`, which passes; measure your own baseline anyway. (2) There are 29 specs, not 28, distributed 13 live / 16 terminal, not 12 / 16; re-measure. (3) `aw specs check`'s examined count is readable ONLY from `--json`: the `--agent` record omits `checked` at zero and the human branch prints no count, which defeats this Set's own "never zero" criterion on the two surfaces an executor would reach. (4) `specs._spec_files` and `check_engine._iter_type_files` differ on the live FLAT tree today (29 versus 13) purely because the latter filters retired records by default; use `include_retired=True` or you will chase a non-defect.

EXECUTION CONTRACT for every child. Commit only files that child changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A` and never push. Do NOT hand-edit the AGENTS.md managed block; record a finding if it needs the new layout. Do NOT delete or "clean up" the untracked `opencode-recovery/` directory that makes one suite test fail; it belongs to another party in this shared checkout. Do NOT move a spec another agent is concurrently editing without checking `git status` first. Re-locate every symbol by NAME rather than by the line numbers cited here. Paste ACTUAL command output; a "conform" verdict over zero files is a FAILURE and must never be reported as a pass. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook.

POST-GATE LIFECYCLE MOVE. This orchestrator retires only when ALL THREE children are `executed` on disk. Do not claim done or move it to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms and V-01..V-04 carry concrete pasted evidence. NOTE the runner rollup deliberately SKIPS an orchestrator's own E/V checkpoint (backlog `66gec-bod12`, graduated into the `orchprobe` Set), so E-02's browse-affordance proof, E-03's surface sweep and E-04's three-writer proof are exactly the class of parent-only work a runner retirement discharges unperformed. If this Set is run by `aw oc run` or `aw agy run`, E-02 through E-04 must be performed BY HAND before the parent is retired. The runner will also REFUSE to retire this orchestrator while its child table declares an unauthored row (OQ-04's writer child), which is the correct behavior and is a human action item, not a run failure.
